#!/usr/bin/env python3
"""Parse locally cached byte ranges without any network requests."""
import gzip,json,shutil,sys
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
from pathlib import Path
from match import SuffixList,snapshots,plan,CACHE,extract,prefixes

def main():
    psl=SuffixList(Path('public_suffix_list.dat'))
    rows,manifest=snapshots(psl)
    items,total=plan(rows)
    present={(n,o,s) for n,o,s in items if (CACHE/f'{n}-{o}-{s}').is_file() and (CACHE/f'{n}-{o}-{s}').stat().st_size==s}
    if not present: raise ValueError('No verified-length cached blocks')
    prefix_ranges={}
    with open('cluster.idx','rb') as f:
        keys=[line.partition(b'\t')[0] for line in f]
    if len(present)!=len(items):
        # Map each private-domain lookup scope to its missing blocks; a
        # complete domain scan proves coverage of its constituent host/URL.
        for prefix in set().union(*(prefixes(r) for r in rows.values())):
            end=prefix[:-1]+bytes([prefix[-1]+1])
            prefix_ranges[prefix]=max(0,bisect_left(keys,prefix)-1),bisect_left(keys,end)
        # Re-read descriptor order to track cache presence for each cluster row.
        flags=[0]
        with open('cluster.idx','rb') as f:
            for line in f:
                _,n,o,s,*_=line.rstrip(b'\r\n').split(b'\t')
                flags.append(flags[-1]+((n.decode(),int(o),int(s)) not in present))
        incomplete=[r['feed_url'] for r in rows.values() if any(flags[b]>flags[a] for a,b in (prefix_ranges[p] for p in prefixes(r)))]
    else:
        incomplete=[]
    Path('range_coverage.json').write_text(json.dumps(dict(total=len(items),present=len(present),incomplete=incomplete)))
    print(f'{len(manifest)} commits, {len(rows)} URLs, {len(items)}/{total} index blocks, {sum(x[2] for x in items)/1e6:.1f} MB',flush=True)
    print(f'Processing {len(present)}/{len(items)} cached blocks ({sum(x[2] for x in present)/1e6:.1f} MB); {len(incomplete)} feed URL domain scopes incomplete.',flush=True)
    domains={r['private_domain'] for r in rows.values()}-{''}
    ips={r['bare_ip'] for r in rows.values()}-{''}
    hosts={r['host'] for r in rows.values()}
    dir=Path('parsed_blocks'); dir.mkdir(exist_ok=True)
    def one(item):
        n,o,s=item
        out=dir/f'{n}-{o}-{s}.jsonl.gz'
        if not out.exists():
            if not (CACHE/f'{n}-{o}-{s}').is_file(): raise ValueError('Missing cache file; cannot scan offline')
            recs=extract(item,psl,domains,ips,hosts)
            tmp=Path(str(out)+'.partial')
            with gzip.open(tmp,'wt',encoding='utf-8',compresslevel=2) as f:
                for r in recs: f.write(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n')
            tmp.replace(out)
        return out
    ordered=[x for x in items if x in present]
    with open('range_records.local.tmp','wb') as f, ThreadPoolExecutor(12) as pool:
        for i in range(0,len(ordered),48):
            stop=min(i+48,len(ordered))
            for path in pool.map(one,ordered[i:stop]):
                with open(path,'rb') as p: shutil.copyfileobj(p,f)
            if (i//48)%3==0 or stop==len(ordered): print(f'{stop}/{len(ordered)} cached blocks parsed',flush=True)
    Path('range_records.local.tmp').replace('range_records.jsonl.gz' if not incomplete else 'range_records.partial.jsonl.gz')
if __name__=='__main__': main()
