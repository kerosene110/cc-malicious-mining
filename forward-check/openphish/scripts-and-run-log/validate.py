#!/usr/bin/env python3
"""Check manifest scope, all planned byte ranges, and emitted result consistency."""
import csv,gzip,json,collections,re,sys
from pathlib import Path
from match import SuffixList,snapshots,plan,CACHE,SUBSETS
def main():
    partial='--partial' in sys.argv
    directory=Path('deliver_partial' if partial else 'deliver')
    coverage=json.loads(Path('range_coverage.json').read_text())
    psl=SuffixList(Path('public_suffix_list.dat'))
    for src,want in [('x.vercel.app','x.vercel.app'),('a.b.blogspot.com','b.blogspot.com'),('x.github.io','x.github.io'),('a.example.co.uk','example.co.uk'),('www.ck','www.ck'),('b.a.ck','b.a.ck')]:
        assert psl.domain(src)[0]==want
    rows,manifest=snapshots(psl)
    if Path('all_commits.json').exists():
        assert {r['sha'] for r in json.loads(Path('all_commits.json').read_text())}=={r['sha'] for r in manifest}
    items,n=plan(rows)
    present=sum((p:=CACHE/f'{name}-{off}-{length}').is_file() and p.stat().st_size==length for name,off,length in items)
    assert present>=coverage['present'] and (partial or present==coverage['total']==len(items))
    with open(directory/'hits.csv',newline='',encoding='utf-8') as f: hits=list(csv.DictReader(f))
    assert set(r['feed_url'] for r in hits)==set(rows) and len(hits)==len(rows)
    truth=collections.Counter()
    keymap={'normalized_url':'exact_url','host':'hostname','private_domain':'private_domain'}
    known={key:{h[key] for h in hits}-{''} for key in keymap}
    expected_locations={(h['representative_warc_filename'],h['representative_warc_offset'],h['representative_warc_length'])
                        for h in hits if h['representative_warc_filename']}
    recs=0
    with gzip.open(directory/'captures.jsonl.gz','rt',encoding='utf-8') as f:
        for line in f:
            r=json.loads(line)
            recs+=1
            assert '2026-10-05'<=r['fetch_time_utc'][:10]<='2026-10-18'
            assert r['subset'] in SUBSETS and r['warc_filename'].split('/')[4]==r['subset']
            assert int(r['warc_offset'])>=0 and int(r['warc_length'])>0
            loc=(r['warc_filename'],str(r['warc_offset']),str(r['warc_length']))
            expected_locations.discard(loc)
            for key,level in keymap.items():
                if r[key] in known[key]:
                    truth[level,r[key],r['subset']]+=1
    assert not expected_locations
    unknown=set(coverage['incomplete'])
    for hit in hits:
        assert (hit['range_coverage']=='incomplete')==(hit['feed_url'] in unknown)
        for key,level in keymap.items():
            for subset in SUBSETS:
                assert truth[level,hit[key],subset]==int(hit[f'{level}_{subset}_records'])
    print(f'Validated {len(manifest)} commits, {coverage['present']}/{len(items)} selected blocks, {len(hits)} feed rows and {recs} capture records.')
if __name__=='__main__': main()
