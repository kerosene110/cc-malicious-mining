#!/usr/bin/env python3
"""Route B: offline indicator matching against Common Crawl CDXJ byte ranges."""
from bisect import bisect_left,bisect_right
from concurrent.futures import ThreadPoolExecutor,as_completed
from functools import lru_cache
from urllib.parse import urlsplit
from urllib.request import Request,urlopen,build_opener,HTTPRedirectHandler
from collections import defaultdict,Counter
from pathlib import Path
import argparse,csv,gzip,hashlib,ipaddress,json,math,re,time

CRAWL='CC-MAIN-2026-43'
BASE=f'https://data.commoncrawl.org/cc-index/collections/{CRAWL}/indexes/'
PSL='https://publicsuffix.org/list/public_suffix_list.dat'
SUBSETS=('warc','crawldiagnostics')
LEVELS=('exact_url','hostname','private_domain')
CACHE=Path('blocks')
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
def get(url, bounds=None, target=None):
    for attempt in range(5):
        try:
            headers={'User-Agent':'OpenPhish-CommonCrawl-research/1.0','Accept-Encoding':'identity'}
            if bounds: headers['Range']=f'bytes={bounds[0]}-{bounds[1]}'
            with build_opener(NoRedirect).open(Request(url,headers=headers),timeout=45) as r:
                if bounds:
                    if r.status!=206 or not re.fullmatch(fr'bytes {bounds[0]}-{bounds[1]}/\d+',r.headers.get('Content-Range','')):
                        raise ValueError(f'Origin did not honor requested range: {r.status} {r.headers.get("Content-Range")}')
                    size=bounds[1]-bounds[0]+1
                    data=r.read(size+1)
                    if len(data)!=size: raise ValueError('Wrong range body size')
                    return data
                import shutil
                tmp=target.with_suffix('.partial')
                with tmp.open('wb') as f: shutil.copyfileobj(r,f)
                if r.headers.get('Content-Length') and tmp.stat().st_size!=int(r.headers['Content-Length']):
                    raise ValueError('Short download')
                tmp.replace(target)
                return
        except (OSError,ValueError) as e:
            if attempt==4: raise
            time.sleep(2**attempt)

class SuffixList:
    def __init__(self,path):
        self.rules={}
        section=False
        for line in path.read_text().splitlines():
            if 'BEGIN PRIVATE DOMAINS' in line: section=True
            if line and not line.startswith('//'):
                rule=line.split()[0].encode('idna').decode().lower()
                self.rules[rule]=section
    @lru_cache(maxsize=250000)
    def domain(self,host):
        labels=host.rstrip('.').split('.')
        best=(1,False)
        for i in range(len(labels)):
            tail='.'.join(labels[i:])
            if '!'+tail in self.rules:
                best=(len(labels)-i-1,self.rules['!'+tail]); break
            if tail in self.rules and len(labels)-i>=best[0]:
                best=(len(labels)-i,self.rules[tail])
            if i>0 and '*.'+tail in self.rules and len(labels)-i+1>=best[0]:
                best=(len(labels)-i+1,self.rules['*.'+tail])
        n,private=best
        return ('.'.join(labels[-(n+1):]) if len(labels)>n else '',private)

@lru_cache(maxsize=250000)
def parse(url):
    p=urlsplit(url)
    if not p.hostname or p.scheme not in ('http','https'): raise ValueError('invalid URL')
    host=p.hostname.lower()
    if host.startswith('www.'): host=host[4:]
    try: ip=ipaddress.ip_address(host.rstrip('.')).compressed
    except ValueError: ip=''
    # Match exactly after only lowercasing hostname and dropping one literal
    # leading www.; do not normalize scheme, path, port, queries or fragments.
    m=re.match(r'^([^:]+://)([^/?#]*)(.*)$',url,re.S)
    if not m: raise ValueError('invalid URL')
    scheme,authority,rest=m.groups()
    user,sep,hostport=authority.rpartition('@')
    if hostport.startswith('['):
        i=hostport.index(']')
        norm=f'[{host}]'+hostport[i+1:]
    else:
        _,sep_port,port=hostport.partition(':')
        norm=host+sep_port+port
    return scheme+user+sep+norm+rest,host,ip

def classify(h,d,is_private,ip):
    if ip: return 'bare IP','IP literal'
    if is_private or any(h==x or h.endswith('.'+x) for x in ('sites.google.com','docs.google.com','forms.gle','forms.office.com','forms.office365.com','sharepoint.com','weebly.com','wixsite.com','wordpress.com','blogspot.com','github.io','vercel.app','pages.dev','netlify.app','web.app','firebaseapp.com','glitch.me','onrender.com','notion.site','carrd.co','canva.site','jimdofree.com','tilda.ws','webflow.io','telegra.ph','blogspotusercontent.com','storage.googleapis.com')):
        return 'free platform','PSL private suffix or known shared platform; free tier not verified'
    if d.rsplit('.',1)[-1] in {'xyz','top','shop','site','online','click','icu','cyou','buzz','cfd','sbs','quest','live','space','fun','monster','work','website','one','tk','ml','ga','cf','gq'}:
        return 'cheap TLD','heuristic based on commonly low-cost/promotional suffixes'
    return 'other dedicated','residual; ownership/compromise not established'

def snapshots(psl):
    feed=Path('feed')
    manifest=json.loads((feed/'commits.json').read_text())
    rows={}
    for c in manifest:
        stamp=(c['utc'],c['sha'])
        items=set(x.strip() for x in (feed/(c['sha']+'.txt')).read_text(encoding='utf-8-sig').splitlines() if x.strip())
        if len(items)!=c['urls']: raise ValueError('Snapshot does not match manifest')
        for u in items:
            if u in rows: rows[u]['last_seen_utc'],rows[u]['last_seen_commit']=stamp; continue
            key,host,ip=parse(u)
            dns=host.rstrip('.').encode('idna').decode().lower()
            dom,private=('',False) if ip else psl.domain(dns)
            cat,why=classify(host,dom,private,ip)
            rows[u]=dict(feed_url=u,normalized_url=key,host=host,private_domain=dom,
                         bare_ip=ip,hosting_type=cat,hosting_basis=why,
                         first_seen_utc=stamp[0],first_seen_commit=stamp[1],
                         last_seen_utc=stamp[0],last_seen_commit=stamp[1])
    return rows,manifest

def prefixes(row):
    d=row['private_domain']
    h=row['host'].rstrip('.').encode('idna').decode().lower()
    ip=row['bare_ip']
    if ip and ':' in ip:
        # Keep both bracketed/unbracketed IPv6 key forms; match parsed IP below.
        return {p.encode() for x in {ip,h} for p in (x+')',x+':','['+x+']' + ')','['+x+']'+':')}
    def forms(s,children):
        host=','.join(reversed(s.split('.')))
        return { (host+c).encode() for c in ((')',',',':') if children else (')',':'))}
    vals=forms(d or ip or h,bool(d))
    if d and re.match(r'^www\d*\.',d):
        vals |= forms(d.split('.',1)[1],False)
    return vals

def plan(rows):
    keys=[]; descriptors=[]
    with open('cluster.idx','rb') as f:
        for line in f:
            k,name,offset,length,*_=line.rstrip(b'\r\n').split(b'\t')
            if keys and k<keys[-1]: raise ValueError('cluster.idx not sorted')
            if not re.fullmatch(rb'cdx-\d+\.gz',name): raise ValueError('Invalid index shard')
            keys.append(k); descriptors.append((name.decode(),int(offset),int(length)))
    ranges=set()
    for prefix in set().union(*(prefixes(r) for r in rows.values())):
        end=prefix[:-1]+bytes([prefix[-1]+1])
        a=max(0,bisect_left(keys,prefix)-1)
        b=bisect_left(keys,end)
        ranges.update(range(a,b))
    return [descriptors[i] for i in sorted(ranges)],len(keys)

def extract(item,psl,domains,ips,hosts):
    name,offset,length=item
    p=CACHE/f'{name}-{offset}-{length}'
    cached=p.exists()
    if cached: data=p.read_bytes()
    else: data=get(BASE+name,(offset,offset+length-1))
    records=[]
    raw=gzip.decompress(data)
    for line in raw.splitlines():
        _,stamp,raw_obj=line.split(b' ',2)
        r=json.loads(raw_obj)
        filename=r['filename']
        subset=filename.split('/')[4]
        if subset not in SUBSETS: continue
        try:
            key,h,ip=parse(r['url'])
            dh=h.rstrip('.').encode('idna').decode().lower()
            dom='' if ip else psl.domain(dh)[0]
        except (ValueError,UnicodeError): continue
        if not (dom in domains or h in hosts or ip in ips): continue
        records.append(dict(url=r['url'],host=h,private_domain=dom,bare_ip=ip,
            normalized_url=key,fetch_time_utc=stamp.decode(),status=r.get('status',''),
            redirect_target=r.get('redirect',''),subset=subset,warc_filename=filename,
            warc_offset=r['offset'],warc_length=r['length'],languages=r.get('languages','')))
    if not cached:
        tmp=Path(str(p)+'.partial');tmp.write_bytes(data);tmp.replace(p)
    return records

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--plan-only',action='store_true')
    parser.add_argument('--workers',type=int,default=10)
    args=parser.parse_args()
    for url,path in ((PSL,Path('public_suffix_list.dat')),(BASE+'cluster.idx',Path('cluster.idx'))):
        if not path.exists(): get(url,target=path)
    psl=SuffixList(Path('public_suffix_list.dat'))
    rows,manifest=snapshots(psl)
    items,total=plan(rows)
    print(f'{len(manifest)} commits, {len(rows)} URLs, {len(items)}/{total} index blocks, {sum(x[2] for x in items)/1e6:.1f} MB',flush=True)
    if args.plan_only: return
    CACHE.mkdir(exist_ok=True)
    domains={r['private_domain'] for r in rows.values()}-{''}
    ips={r['bare_ip'] for r in rows.values()}-{''}
    hosts={r['host'] for r in rows.values()}
    results=[]
    errors=[]
    with ThreadPoolExecutor(args.workers) as pool:
        futures={pool.submit(extract,x,psl,domains,ips,hosts):x for x in items}
        for i,future in enumerate(as_completed(futures),1):
            try: results.extend(future.result())
            except Exception as e:
                errors.append((futures[future],str(e)));print('range failed:',errors[-1],flush=True)
            if i%100==0 or i==len(items): print(f'{i}/{len(items)}; {len(results)} records',flush=True)
    if errors: raise SystemExit(f'{len(errors)} blocks failed; no misses or rates published')
    finish(rows,manifest,items,total,results)
def finish(rows,manifest,items,total,results):
    Path('pending_results.json').write_text(json.dumps(results))
    print('Saved range results',len(results))
if __name__=='__main__': main()
