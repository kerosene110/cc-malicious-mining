#!/usr/bin/env python3
"""Step 1: download the 56 pinned OpenPhish feed snapshots by commit hash.

The commit list was built from the GitHub API (every commit of feed.txt from
2026-09-21T00:00:00Z to 2026-10-18T23:59:59Z) and is pinned in commits.json, so
a rerun fetches the same snapshots even if the feed repository changes later.
Writes feed/<sha>.txt and feed/commits.json in the working directory.
"""
import concurrent.futures as cf
import json, pathlib, shutil, time, urllib.request
from common import PINNED_COMMITS, check_pinned
RAW='https://raw.githubusercontent.com/openphish/public_feed'
def get(url):
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'OpenPhish-CommonCrawl-research/1.0'}),timeout=45) as r:
                return r.read()
        except (OSError,ValueError):
            if attempt==4: raise
            time.sleep(2**attempt)
def main():
    directory=pathlib.Path('feed')
    directory.mkdir(exist_ok=True)
    manifest=json.loads(PINNED_COMMITS.read_text())
    def snap(c):
        data=get(f'{RAW}/{c["sha"]}/feed.txt')
        urls=set(x.strip() for x in data.decode('utf-8-sig').splitlines() if x.strip())
        if len(urls)!=c['urls'] or any(not x.startswith(('https://','http://')) for x in urls):
            raise ValueError(f'Snapshot {c["sha"]} does not match the pinned manifest')
        (directory/(c['sha']+'.txt')).write_bytes(data)
        return len(urls)
    with cf.ThreadPoolExecutor(12) as pool:
        counts=list(pool.map(snap,manifest))
    shutil.copyfile(PINNED_COMMITS,directory/'commits.json')
    check_pinned(directory/'commits.json','feed/commits.json')
    print('snapshots:',len(manifest),'rows before union:',sum(counts))
if __name__=='__main__': main()
