#!/usr/bin/env python3
"""Step 4: parse the cached index blocks offline and keep the matching records.

Makes no network requests. Stops if any selected block is missing or truncated.
A record is kept if its host, private domain or IP occurs in the feed; the
match levels are decided in step 5. Writes range_records.jsonl.gz.
"""
import gzip,json,shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from common import PSL_FILE,SuffixList,snapshots,plan,CACHE,extract

def main():
    psl=SuffixList(PSL_FILE)
    rows,manifest=snapshots(psl)
    items,total=plan(rows)
    missing=[x for x in items if not ((CACHE/f'{x[0]}-{x[1]}-{x[2]}').is_file() and (CACHE/f'{x[0]}-{x[1]}-{x[2]}').stat().st_size==x[2])]
    if missing: raise SystemExit(f'{len(missing)}/{len(items)} index blocks missing or truncated; run 03_download_blocks.py again.')
    print(f'{len(manifest)} commits, {len(rows)} URLs, {len(items)}/{total} index blocks, {sum(x[2] for x in items)/1e6:.1f} MB',flush=True)
    domains={r['private_domain'] for r in rows.values()}-{''}
    ips={r['bare_ip'] for r in rows.values()}-{''}
    hosts={r['host'] for r in rows.values()}
    dir=Path('parsed_blocks'); dir.mkdir(exist_ok=True)
    def one(item):
        n,o,s=item
        out=dir/f'{n}-{o}-{s}.jsonl.gz'
        if not out.exists():
            recs=extract(item,psl,domains,ips,hosts)
            tmp=Path(str(out)+'.partial')
            with gzip.open(tmp,'wt',encoding='utf-8',compresslevel=2) as f:
                for r in recs: f.write(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n')
            tmp.replace(out)
        return out
    with open('range_records.local.tmp','wb') as f, ThreadPoolExecutor(12) as pool:
        for i in range(0,len(items),48):
            stop=min(i+48,len(items))
            for path in pool.map(one,items[i:stop]):
                with open(path,'rb') as p: shutil.copyfileobj(p,f)
            if (i//48)%3==0 or stop==len(items): print(f'{stop}/{len(items)} cached blocks parsed',flush=True)
    Path('range_records.local.tmp').replace('range_records.jsonl.gz')
if __name__=='__main__': main()
