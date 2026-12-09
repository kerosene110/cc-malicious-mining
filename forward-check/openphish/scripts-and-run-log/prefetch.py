#!/usr/bin/env python3
"""Prefetch selected tail blocks in contiguous HTTPS ranges, for match.py cache."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from match import SuffixList,snapshots,plan,CACHE,get,BASE
def groups(items):
    g=[]
    for item in items:
        name,off,n=item
        if g and (name!=g[-1][0] or off!=g[-1][1]+g[-1][2] or off+n-g[0][1]>4_000_000):
            yield g
            g=[]
        g.append(item)
    if g: yield g

def group_download(g):
    g=[x for x in g if not (CACHE/f'{x[0]}-{x[1]}-{x[2]}').exists()]
    count=0
    for sub in groups(g):
        name,start,_=sub[0]
        stop=sub[-1][1]+sub[-1][2]
        data=get(BASE+name,(start,stop-1))
        for _,off,n in sub:
            path=CACHE/f'{name}-{off}-{n}'
            if not path.exists():
                tmp=Path(str(path)+'.prefetch')
                tmp.write_bytes(data[off-start:off-start+n]);tmp.replace(path)
                count+=1
    return count

def main():
    rows,_=snapshots(SuffixList(Path('public_suffix_list.dat')))
    items,_=plan(rows)
    jobs=list(groups(items[len(items)//3:]))[::-1]
    n=0
    with ThreadPoolExecutor(12) as pool:
        for i,future in enumerate(as_completed([pool.submit(group_download,g) for g in jobs]),1):
            try: n+=future.result()
            except Exception as e: print('prefetch failed; primary scanner retries:',e,flush=True)
            if i%100==0 or i==len(jobs): print(f'{i}/{len(jobs)} groups, {n} cached blocks',flush=True)
if __name__=='__main__': main()
