#!/usr/bin/env python3
"""Download the captured pages from Common Crawl, extract their text, and zip them.

Input: ../01-index-match/hits.csv, which lists the phishing-feed URLs that Common Crawl
captured. 78 of them have a stored page. Some are the same address with and without "www.",
so there are 68 distinct pages. If a page was captured several times, the first is used.

  python3 -I captured_pages.py download-pages        download the 68 records, one byte range each (needs network)
  python3 -I captured_pages.py extract-page-text     check each record and write its text as a .capture file (offline)
  python3 -I captured_pages.py zip-pages             write the encrypted zips and data/manifest.csv (offline)

Safety: the pages come from a phishing feed. Only data.commoncrawl.org is contacted, never a
listed site, and page content is handled as text: never rendered, run or imported. URLs in the
.capture files are defanged (hxxp, [.]). Secrets found in pages are NOT redacted.

Unencrypted files go to /tmp/warc-confirmation, or to $WORK if it is set. Needs only the
Python standard library, and 7z for zip-pages.
"""
import base64,collections,csv,hashlib,json,os,re,shutil,subprocess,sys,time,urllib.error,urllib.request,zlib
from pathlib import Path

HERE=Path(__file__).resolve().parent
HITS=HERE.parent/'01-index-match'/'hits.csv'
WORK=Path(os.environ.get('WORK','/tmp/warc-confirmation'))
BASE='https://data.commoncrawl.org/'
BATCH='batch-001'
EXPECTED=(78,68)                 # feed URLs, distinct captures
MAX_BYTES=50_000_000             # stop unpacking a record beyond this
FIELDS=['page_id','warc_record_id','capture_sha256','capture_archive','capture_archive_sha256','raw_sha256','raw_archive','raw_archive_sha256',
        'url_defanged','host','feed_urls','fetch_time','http_status','content_type','charset','body_bytes','capture_lines','payload_digest_ok','warc_truncated',
        'warc_filename','warc_offset','warc_length']

def sha256(b): return hashlib.sha256(b).hexdigest()

def defang_url(s):
    """Same rule as common.defang in step 1, so URLs compare equal to hits.csv."""
    return re.sub(r'(?<=\w)\.(?=\w)','[.]',s.replace('https:','hxxps:').replace('http:','hxxp:'))

def defang_text(s):
    """Defang URLs inside a page. Never adds or removes a line break."""
    # http:// , http:\/\/ and http%3A%2F%2F, then the dots of the host that follows
    sep=r'(?::(?:\\?/){2}|%3A(?:%2F){2})'
    dots=lambda h: h.replace('.','[.]')
    s=re.sub(r'\bh(tt)(ps?)(?='+sep+')',lambda m:('H' if m[0][0]=='H' else 'h')+('XX' if m[1].isupper() else 'xx')+m[2],s,flags=re.I)
    s=re.sub(r'((?:'+sep+r'|(?<=["\'(=\s])(?:\\?/){2})(?:[^\s/"\'<>@\\]*@)?)([\w-]+(?:\.[\w-]+)+)',lambda m:m[1]+dots(m[2]),s,flags=re.I)
    # control characters could drive a terminal; tab, LF and CR stay
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u2028\u2029]','\ufffd',s)

def pages():
    groups=collections.OrderedDict(); n=0
    with open(HITS,newline='',encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if int(r['exact_url_warc_records'])==0: continue
            n+=1
            groups.setdefault((r['representative_warc_filename'],int(r['representative_warc_offset'])),[]).append(r)
    if (n,len(groups))!=EXPECTED: raise SystemExit(f'expected {EXPECTED} URLs and captures, got {(n,len(groups))}')
    for i,((name,off),rows) in enumerate(groups.items(),1):
        r=rows[0]
        if not re.fullmatch(r'crawl-data/CC-MAIN-2026-43/segments/[\w.]+/warc/[\w.-]+\.warc\.gz',name): raise SystemExit(f'unexpected file name: {name}')
        yield {'page_id':f'p{i:03}','url_defanged':r['representative_url'],'host':r['representative_host'],'feed_urls':' '.join(x['feed_url'] for x in rows),
               'fetch_time':r['representative_fetch_time_utc'],'warc_filename':name,'warc_offset':off,'warc_length':int(r['representative_warc_length'])}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k): return None

def download_pages():
    out=WORK/'raw'; out.mkdir(parents=True,exist_ok=True)
    opener=urllib.request.build_opener(NoRedirect)
    for p in pages():
        path=out/(p['page_id']+'.warc.gz'); n=p['warc_length']; a=p['warc_offset']
        if path.exists() and path.stat().st_size==n: continue
        req=urllib.request.Request(BASE+p['warc_filename'],headers={'Range':f'bytes={a}-{a+n-1}','User-Agent':'warc-range-reader/1.0'})
        for attempt in range(4):
            try:
                with opener.open(req,timeout=60) as r:
                    if r.status!=206: raise SystemExit(f"{p['page_id']}: HTTP {r.status} instead of 206; stopped so no whole WARC is read")
                    data=r.read(n+1)
                break
            except urllib.error.HTTPError as e:
                if e.code<500 or attempt==3: raise SystemExit(f"{p['page_id']}: HTTP {e.code}; stopped. If 403 or 429, check the network allowlist or wait") from None
            except OSError as e:
                if attempt==3: raise SystemExit(f"{p['page_id']}: {e}") from None
            time.sleep(2**(attempt+1))
        if len(data)!=n: raise SystemExit(f"{p['page_id']}: got {len(data)} bytes, expected {n}")
        path.write_bytes(data); time.sleep(0.4)
    print('downloaded',len(list(out.glob('*.warc.gz'))),'records')

def headers(block):
    lines=block.decode('utf-8','replace').split('\r\n'); h={}
    for x in lines[1:]:
        k,_,v=x.partition(':'); h.setdefault(k.strip().lower(),v.strip())
    return lines[0],h

def parse(data):
    d=zlib.decompressobj(31); rec=d.decompress(data,MAX_BYTES)
    if d.unconsumed_tail or not d.eof: raise ValueError('record is too large or incomplete')
    head,_,rest=rec.partition(b'\r\n\r\n'); version,w=headers(head)
    if not version.startswith('WARC/') or w.get('warc-type')!='response': raise ValueError('not a WARC response record')
    n=int(w['content-length'])
    if len(rest)<n: raise ValueError('record is shorter than its Content-Length')
    http,_,body=rest[:n].partition(b'\r\n\r\n'); status,h=headers(http)
    return w,status,h,http,body

def decode(body,ctype):
    """Decode like a browser would, roughly: BOM, HTTP charset, <meta>, UTF-8, then Windows-1252."""
    if body.startswith(b'\xef\xbb\xbf'): return body.decode('utf-8-sig','replace'),'utf-8'
    if body[:2] in (b'\xff\xfe',b'\xfe\xff'): return body.decode('utf-16','replace'),'utf-16'
    m=re.search(r'charset=["\']?([\w-]+)',ctype,re.I); t=re.search(rb'<meta[^>]{0,200}?charset=["\']?([\w-]+)',body[:4096],re.I)
    for c in [m and m[1],t and t[1].decode('ascii','replace'),'utf-8']:
        try:
            if c and c.lower() in ('iso-8859-1','latin1','us-ascii','ascii'): c='windows-1252'  # as browsers do
            if c: return body.decode(c),c.lower()
        except (LookupError,UnicodeError): pass
    return body.decode('cp1252','replace'),'cp1252 (fallback)'

def extract_page_text():
    for d in ('captures','raw-by-hash'):
        shutil.rmtree(WORK/d,ignore_errors=True); (WORK/d).mkdir(parents=True)
    rows=[]; bad=[]
    for p in pages():
        try:
            data=(WORK/'raw'/(p['page_id']+'.warc.gz')).read_bytes()
            w,status,h,http,body=parse(data)
            if defang_url(w['warc-target-uri'])!=p['url_defanged']: raise ValueError('record URL differs from hits.csv')
            if w['warc-date']!=p['fetch_time']: raise ValueError('record date differs from hits.csv')
        except (OSError,ValueError,KeyError,zlib.error) as e:
            bad.append(f"{p['page_id']}: {type(e).__name__}: {e}"); continue
        want=w.get('warc-payload-digest','').removeprefix('sha1:')
        text,charset=decode(body,h.get('content-type',''))
        # HTTP headers first, a blank line, then the page. LF, CR and CRLF are kept as captured.
        out=defang_text(http.decode('utf-8','replace').replace('\r\n','\n')+'\n\n'+text).encode('utf-8')
        cap,raw=sha256(out),sha256(data)
        (WORK/'captures'/(cap+'.capture')).write_bytes(out); (WORK/'raw-by-hash'/(raw+'.warc.gz')).write_bytes(data)
        rows.append({**p,'warc_record_id':w['warc-record-id'],'capture_sha256':cap,'raw_sha256':raw,'http_status':status.split(' ')[1] if ' ' in status else '',
            'content_type':h.get('content-type',''),'charset':charset,'body_bytes':len(body),'capture_lines':out.count(b'\n')+1,
            'payload_digest_ok':(base64.b32encode(hashlib.sha1(body).digest()).decode()==want) if want else '','warc_truncated':w.get('warc-truncated','')})
    if bad: raise SystemExit('extract-page-text failed:\n'+'\n'.join(bad))
    if len({r['raw_sha256'] for r in rows})!=len(rows): raise SystemExit('two pages have the same raw record')
    (WORK/'rows.json').write_text(json.dumps(rows))
    print('extracted',len(rows),'pages; payload digest matches:',sum(r['payload_digest_ok'] is True for r in rows),'; truncated:',sum(bool(r['warc_truncated']) for r in rows))

def zip_files(target,folder,pattern):
    """AES-256 zip, password "infected". A finished archive is never rewritten."""
    if target.exists(): raise SystemExit(f'{target} exists; a committed archive is never rewritten')
    target.parent.mkdir(parents=True,exist_ok=True)
    names=sorted(x.name for x in folder.glob(pattern)); listing=WORK/'names.txt'; listing.write_text('\n'.join(names)+'\n')
    subprocess.run(['7z','a','-tzip','-mem=AES256','-pinfected','-bso0','-bsp0',str(target),f'@{listing}'],cwd=folder,check=True)
    subprocess.run(['7z','t','-pinfected','-bso0','-bsp0',str(target)],check=True)
    if target.stat().st_size>=50_000_000: raise SystemExit(f'{target} is over 50 MB')
    return sha256(target.read_bytes())

def zip_pages():
    if not shutil.which('7z'): raise SystemExit('7z is missing: apt-get install p7zip-full')
    rows=json.loads((WORK/'rows.json').read_text())
    caps,raws=f'captures/{BATCH}.zip',f'raw/{BATCH}.zip'
    for t in (caps,raws,'data/manifest.csv'):
        if (HERE/t).exists(): raise SystemExit(f'{t} exists; nothing was written')
    c=zip_files(HERE/caps,WORK/'captures','*.capture'); r=zip_files(HERE/raws,WORK/'raw-by-hash','*.warc.gz')
    (HERE/'data').mkdir(exist_ok=True)
    with open(HERE/'data'/'manifest.csv','w',newline='',encoding='utf-8') as f:
        o=csv.DictWriter(f,FIELDS,lineterminator='\n'); o.writeheader()
        for x in rows:
            x.update(capture_archive=caps,capture_archive_sha256=c,raw_archive=raws,raw_archive_sha256=r)
            # page-controlled values: no spreadsheet formulas
            o.writerow({k:("'"+v if isinstance(v,str) and v[:1] in ('=','+','-','@') else v) for k,v in ((k,x[k]) for k in FIELDS)})
    print('zipped',len(rows),'pages into',caps,'and',raws)

if __name__=='__main__':
    steps={'download-pages':download_pages,'extract-page-text':extract_page_text,'zip-pages':zip_pages}
    if len(sys.argv)!=2 or sys.argv[1] not in steps: raise SystemExit(__doc__)
    steps[sys.argv[1]]()
