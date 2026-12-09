#!/usr/bin/env python3
"""Retrieve all GitHub feed-change snapshots in the inclusive UTC range."""
import concurrent.futures as cf
import json, pathlib, re, time, urllib.request, urllib.parse
START='2026-09-21T00:00:00Z'
END='2026-10-18T23:59:59Z'
API='https://api.github.com/repos/openphish/public_feed/commits'
RAW='https://raw.githubusercontent.com/openphish/public_feed'
def get(url):
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'OpenPhish-CommonCrawl-research/1.0'}),timeout=45) as r:
                return r.read(),r.headers
        except (OSError,ValueError):
            if attempt==4: raise
            time.sleep(2**attempt)
def main():
    directory=pathlib.Path('feed')
    directory.mkdir(exist_ok=True)
    url=API+'?'+urllib.parse.urlencode(dict(path='feed.txt',since=START,until=END,per_page=100))
    commits={}
    while url:
        data, headers=get(url)
        for obj in json.loads(data):
            sha=obj['sha']
            ts=obj['commit']['committer']['date']
            if not re.fullmatch('[a-f0-9]{40}',sha) or not START<=ts<=END: raise ValueError('Unexpected commit metadata')
            commits[sha]=ts
        m=re.search(r'<(https://api\.github\.com/[^>]+)>; rel="next"',headers.get('Link',''))
        url=m[1] if m else None
    if not commits: raise ValueError('No commits returned')
    def snap(sha):
        data,_=get(f'{RAW}/{sha}/feed.txt')
        decoded=data.decode('utf-8-sig')
        urls=set(x.strip() for x in decoded.splitlines() if x.strip())
        if not urls or any(not x.startswith(('https://','http://')) for x in urls): raise ValueError('Invalid snapshot '+sha)
        (directory/(sha+'.txt')).write_bytes(data)
        return len(urls)
    keys=sorted(commits,key=lambda x:(commits[x],x))
    with cf.ThreadPoolExecutor(12) as pool:
        counts=list(pool.map(snap,keys))
    (directory/'commits.json').write_text(json.dumps([dict(sha=s,utc=commits[s],urls=n) for s,n in zip(keys,counts)],indent=2)+'\n')
    print('snapshots:',len(keys),'rows before union:',sum(counts))
if __name__=='__main__': main()
