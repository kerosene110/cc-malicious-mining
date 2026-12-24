#!/usr/bin/env python3
"""Check, transfer and print the labels that an AI agent gave to the captured pages.

Background: the 68 captured pages are labelled twice, once by an AI agent and once by a
human. This script handles only the AI agent's labels.

The agent works in a cloud session that has no connection to this repository, so it cannot
save files here. Its labels are transferred as text instead: the cloud session prints them,
and the printed text is pasted into a file on the machine that holds this repository. The
text is encrypted so that the human labeller does not see the AI labels while pasting them.

In the cloud session, after ai-labels.jsonl has been written:
  python3 -I ai_labels.py check-ai-labels             check that every record is complete and valid
  python3 -I ai_labels.py encrypt-ai-labels           check, encrypt, and split into numbered text parts
  python3 -I ai_labels.py print-encrypted-part N      print part N

On the machine that holds this repository:
  python3 -I ai_labels.py save-encrypted-parts FILE   rebuild ai-labels/batch-001.zip from the parts pasted
                                                      into FILE, and check that nothing was damaged
  python3 -I ai_labels.py write-ai-labels-txt         decrypt the zip and write ai-labels.txt, a plain text
                                                      file with the label, evidence and note of each page

Working files are in /tmp/warc-confirmation, or in $WORK if it is set. The format of a record
is defined in label.schema.json, and the meaning of the labels in codebook.md.
"""
import base64,csv,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
WORK=Path(os.environ.get('WORK','/tmp/warc-confirmation'))
ZIP='ai-labels/batch-001.zip'; PART=8000
SCHEMA=json.loads((HERE/'label.schema.json').read_text(encoding='utf-8'))
BOOK=(HERE/'codebook.md').read_text(encoding='utf-8')
if (set(re.findall(r'^\| `(\w+)` \|',BOOK,re.M))!=set(SCHEMA['properties']['evidence']['items']['properties']['code']['enum'])
    or re.findall(r'\*\*Version ([\d.]+)\*\*',BOOK)!=SCHEMA['properties']['codebook_version']['enum']): raise SystemExit('codebook.md and label.schema.json disagree')
TYPES={'object':dict,'array':list,'string':str,'integer':int,'boolean':bool}
sha=lambda b:hashlib.sha256(b).hexdigest()
squash=lambda s:re.sub(r'\s+',' ',s).strip()

def invalid(v,s,at=''):
    """The parts of JSON Schema that label.schema.json uses. Yields field paths, never values."""
    if type(v) is not TYPES[s['type']]: yield at or 'record'; return
    if 'enum' in s and v not in s['enum'] or 'pattern' in s and not re.search(s['pattern'],v) or len(v if isinstance(v,(str,list)) else '')>s.get('maxLength',10**9) \
        or isinstance(v,list) and len(v)<s.get('minItems',0) or s['type']=='integer' and v<s.get('minimum',v): yield at
    if s['type']=='object':
        for k in sorted(set(s['required'])-set(v)|set(v)-set(s['properties'])): yield f'{at}.{k}'.strip('.')
        for k in v.keys()&s['properties'].keys(): yield from invalid(v[k],s['properties'][k],f'{at}.{k}'.strip('.'))
    if s['type']=='array':
        for i,x in enumerate(v): yield from invalid(x,s['items'],f'{at}[{i}]')

def problems(text,pages,captures=None):
    """pages: page_id -> (warc_record_id, capture_sha256). Names pages and fields, never values."""
    bad=[]; ids=[]
    for n,line in enumerate(text.splitlines(),1):
        try: r=json.loads(line)
        except ValueError: bad.append(f'line {n}: not valid JSON'); continue
        wrong=list(invalid(r,SCHEMA)); p=r.get('page_id') if isinstance(r,dict) else None
        if wrong: bad.append(f'{p if p in pages else f"line {n}"}: {", ".join(wrong)}'); continue
        ids.append(p)
        if pages.get(p)!=(r['warc_record_id'],r['capture_sha256']): bad.append(f'{p}: record ID or page hash differs'); continue
        codes={e['code'] for e in r['evidence']}
        if 'brand_mismatch' in codes and not r['brand_shown']: bad.append(f'{p}: brand_shown is empty')
        if 'other' in codes and not r['note'].strip(): bad.append(f'{p}: note is empty')
        lines=(captures/(r['capture_sha256']+'.capture')).read_bytes().decode('utf-8').split('\n') if captures else None
        for i,e in enumerate(r['evidence']):
            if e['line_end']<e['line_start'] or lines and e['line_end']>len(lines): bad.append(f'{p}: evidence[{i}] line numbers')
            elif lines and squash(e['snippet']) not in squash('\n'.join(lines[e['line_start']-1:e['line_end']])): bad.append(f'{p}: evidence[{i}] snippet is not in those lines')
    if sorted(ids)!=sorted(pages): bad.append('there must be exactly one valid record per page')
    return bad

def check_ai_labels():
    pages={r['page_id']:(r['warc_record_id'],r['capture_sha256']) for r in json.loads((WORK/'rows.json').read_text())}
    bad=problems((WORK/'ai-labels.jsonl').read_text(encoding='utf-8'),pages,WORK/'captures')
    if bad: raise SystemExit('\n'.join(bad))
    print('OK:',len(pages),'pages labelled, every record checked against its page')

def encrypt_ai_labels():
    check_ai_labels()
    z=WORK/'labels.zip'; z.unlink(missing_ok=True)
    subprocess.run(['7z','a','-tzip','-mem=AES256','-mx=9','-pinfected','-bso0','-bsp0',str(z),'ai-labels.jsonl'],cwd=WORK,check=True)
    text=base64.b64encode(z.read_bytes()).decode(); parts=[text[i:i+PART] for i in range(0,len(text),PART)]
    for old in WORK.glob('part-*.txt'): old.unlink()
    for i,x in enumerate(parts,1):
        body='\n'.join(x[j:j+100] for j in range(0,len(x),100))
        (WORK/f'part-{i}.txt').write_text(f'=====PART {i}/{len(parts)} part={sha(x.encode())[:16]} zip={sha(z.read_bytes())}=====\n{body}\n=====END {i}=====\n')
    print(len(parts),'parts; zip SHA-256',sha(z.read_bytes()))

def save_encrypted_parts(path):
    if (HERE/ZIP).exists(): raise SystemExit(f'{ZIP} exists; nothing was written')
    got={}; heads=set()
    for i,n,h,z,body in re.findall(r'=====PART (\d+)/(\d+) part=(\w+) zip=(\w+)=====(.*?)=====END \1=====',Path(path).read_text(),re.S):
        x=re.sub(r'\s+','',body); heads.add((int(n),z))
        if sha(x.encode())[:16]!=h: raise SystemExit(f'part {i} was damaged in copying; copy it again from the cloud session')
        got[int(i)]=x
    if len(heads)!=1: raise SystemExit('no parts found, or parts from different runs')
    n,want=heads.pop(); missing=sorted(set(range(1,n+1))-set(got))
    if missing: raise SystemExit(f'missing parts: {missing}')
    data=base64.b64decode(''.join(got[i] for i in range(1,n+1)),validate=True)
    if sha(data)!=want: raise SystemExit('the rebuilt zip does not match its SHA-256')
    tmp=WORK/'received.zip'; WORK.mkdir(parents=True,exist_ok=True); tmp.write_bytes(data)
    text=subprocess.run(['7z','e','-pinfected','-so','-bsp0',str(tmp),'ai-labels.jsonl'],check=True,capture_output=True).stdout.decode('utf-8')
    with open(HERE/'data'/'manifest.csv',newline='',encoding='utf-8') as f: pages={r['page_id']:(r['warc_record_id'],r['capture_sha256']) for r in csv.DictReader(f)}
    bad=problems(text,pages)
    if bad: raise SystemExit(f'{len(bad)} problems; the first concerns {bad[0].split(":")[0]}. Not saved')
    (HERE/ZIP).parent.mkdir(exist_ok=True); shutil.move(tmp,HERE/ZIP)
    print('OK: same',len(pages),'pages as in data/manifest.csv; saved',ZIP,'(still encrypted)')

def write_ai_labels_txt():
    """One block of text per page. To keep the two label sets independent, use it only after the human labels are finished."""
    text=subprocess.run(['7z','e','-pinfected','-so','-bsp0',str(HERE/ZIP),'ai-labels.jsonl'],check=True,capture_output=True).stdout.decode('utf-8')
    with open(HERE/'data'/'manifest.csv',newline='',encoding='utf-8') as f: urls={r['page_id']:r['url_defanged'] for r in csv.DictReader(f)}
    clean=lambda s:re.sub(r'[\x00-\x1f\x7f-\x9f]',' ',s); out=[]
    for r in sorted(map(json.loads,text.splitlines()),key=lambda r:r['page_id']):
        out+=[f"{r['page_id']}  {r['label'].upper()}  confidence {r['confidence']}  {urls[r['page_id']]}",f"  file   {r['capture_sha256']}.capture",
              f"  brand  {clean(', '.join(r['brand_shown'])) or '-'}"+('   INJECTION ATTEMPT' if r['injection_attempt'] else '')]
        out+=[f"  {e['code']:<18} lines {e['line_start']}-{e['line_end']}  {clean(e['snippet'])}" for e in r['evidence']]+[f"  note   {clean(r['note'])}",'']
    WORK.mkdir(parents=True,exist_ok=True); (WORK/'ai-labels.txt').write_text('\n'.join(out),encoding='utf-8'); print('wrote',WORK/'ai-labels.txt')

if __name__=='__main__':
    a=sys.argv[1:]
    if a==['check-ai-labels']: check_ai_labels()
    elif a==['encrypt-ai-labels']: encrypt_ai_labels()
    elif len(a)==2 and a[0]=='print-encrypted-part' and a[1].isdigit(): print((WORK/f'part-{a[1]}.txt').read_text(),end='')
    elif len(a)==2 and a[0]=='save-encrypted-parts': save_encrypted_parts(a[1])
    elif a==['write-ai-labels-txt']: write_ai_labels_txt()
    else: raise SystemExit(__doc__)
