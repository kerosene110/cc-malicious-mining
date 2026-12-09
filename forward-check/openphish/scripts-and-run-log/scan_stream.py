#!/usr/bin/env python3
"""Stream all selected archive records, reusing verified Route B range cache."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
import gzip,json,time
from match import SuffixList,snapshots,plan,CACHE,extract

def main():
    psl=SuffixList(Path('public_suffix_list.dat'))
    rows,manifest=snapshots(psl)
    items,total=plan(rows)
    print(f'{len(manifest)} commits, {len(rows)} URLs, {len(items)}/{total} index blocks, {sum(x[2] for x in items)/1e6:.1f} MB',flush=True)
    domains={r['private_domain'] for r in rows.values()}-{''}
    ips={r['bare_ip'] for r in rows.values()}-{''}
    hosts={r['host'] for r in rows.values()}
    def one(item):
        name,o,n=item
        p=CACHE/f'{name}-{o}-{n}'
        for _ in range(25):
            if p.exists(): break
            time.sleep(1)
        if p.exists() and p.stat().st_size!=n: raise ValueError(f'Corrupt cached length: {p.name}')
        return extract(item,psl,domains,ips,hosts)
    n=0
    with gzip.open('range_records.partial.gz','wt',encoding='utf-8',compresslevel=2) as f, ThreadPoolExecutor(12) as pool:
        for i in range(0,len(items),48):
            stop=min(i+48,len(items))
            for r in chain.from_iterable(pool.map(one,items[i:stop])):
                f.write(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n')
                n+=1
            if (i//48)%3==0 or stop==len(items): print(f'{stop}/{len(items)}; {n} records',flush=True)
    Path('range_records.partial.gz').replace('range_records.jsonl.gz')
if __name__=='__main__': main()
