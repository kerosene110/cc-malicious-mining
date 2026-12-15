#!/usr/bin/env python3
"""Step 3: download the selected index blocks into blocks/, politely.

Only blocks not yet in blocks/ are requested, so the script can be rerun after
an interruption. Adjacent blocks are merged into byte ranges of at most 4 MB.
One probe request goes first; then 9 workers share a minimum interval of 0.42 s
between requests, and any HTTP 403 or 429 stops all of them at once.
Only index metadata is downloaded: no archived pages, no live URLs.
"""
from urllib.error import HTTPError
from urllib.request import build_opener,Request
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import re,time,threading
from common import PSL_FILE,SuffixList,snapshots,plan,groups,CACHE,BASE,NoRedirect

def main():
    rows,_=snapshots(SuffixList(PSL_FILE))
    items,_=plan(rows)
    CACHE.mkdir(exist_ok=True)
    pending=[(n,o,s) for n,o,s in items if not (CACHE/f'{n}-{o}-{s}').is_file()]
    chunks=list(groups(pending))
    print(f'{len(pending)} missing blocks in {len(chunks)} adjacent ranges',flush=True)
    if not chunks: return
    lock=threading.Lock()
    stopped=threading.Event()
    last=0.0
    def retrieve(g):
        nonlocal last
        if stopped.is_set(): return 0
        name,start,_=g[0]
        stop=g[-1][1]+g[-1][2]
        req=Request(BASE+name,headers={'Accept-Encoding':'identity','Range':f'bytes={start}-{stop-1}','User-Agent':'OpenPhish-CommonCrawl-research/1.0'})
        for attempt in range(3):
            if stopped.is_set(): return 0
            with lock:
                if stopped.is_set(): return 0
                time.sleep(max(0,0.42-(time.monotonic()-last)))
                last=time.monotonic()
            try:
                with build_opener(NoRedirect).open(req,timeout=45) as r:
                    if r.status!=206 or not re.fullmatch(fr'bytes {start}-{stop-1}/\d+',r.headers.get('Content-Range','')):
                        raise ValueError(f'Origin did not honor range: {r.status} {r.headers.get("Content-Range")}')
                    data=r.read(stop-start+1)
                    if len(data)!=stop-start: raise ValueError('Incorrect range body size')
                break
            except HTTPError as e:
                if e.code in (403,429):
                    stopped.set()
                    print(f'Archive returned {e.code}; stopped immediately. Retry-After: {e.headers.get("Retry-After","not provided")}.',flush=True)
                    return 0
                if attempt==2: raise
                time.sleep(2**attempt)
            except OSError:
                if attempt==2: raise
                time.sleep(2**attempt)
        for _,o,s in g:
            path=CACHE/f'{name}-{o}-{s}'
            tmp=Path(str(path)+'.resume')
            tmp.write_bytes(data[o-start:o-start+s]);tmp.replace(path)
        return len(g)
    processed=0
    # Probe one missing range before starting the bounded parallel loop.
    processed+=retrieve(chunks[0])
    if not stopped.is_set():
        with ThreadPoolExecutor(9) as pool:
            futures=[pool.submit(retrieve,g) for g in chunks[1:]]
            for i,future in enumerate(as_completed(futures),1):
                processed+=future.result()
                if i%80==0: print(f'{processed}/{len(pending)} missing blocks recovered ({i}/{len(chunks)-1} ranges completed)',flush=True)
    print(f'Recovered {processed}/{len(pending)} missing blocks',flush=True)
    if processed!=len(pending): raise SystemExit('Some blocks are still missing; wait, then run this step again.')
if __name__=='__main__': main()
