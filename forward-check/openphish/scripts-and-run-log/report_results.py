#!/usr/bin/env python3
"""Generate the analysis outputs from the completed Route B scan."""
import csv, gzip, hashlib, json, math, sys
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter, defaultdict
from match import SuffixList, snapshots, LEVELS, SUBSETS

CATS=('free platform','cheap TLD','other dedicated','likely compromised legit site','bare IP')
UNIT={'exact_url':('feed_url','Feed URLs'),'hostname':('host','Feed hosts'),'private_domain':('private_domain','Feed private domains')}
STRICT=('gov','edu','gov.uk','ac.uk','gov.au','edu.au','gc.ca','gouv.fr','gov.nz','ac.nz','gov.sg','gov.hk','govt.nz','gov.ie')
def wilson(x,n):
    if not n: return 'n/a'
    z=1.959963984540054; p=x/n
    a=1+z*z/n
    c=(p+z*z/(2*n))/a
    w=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/a
    return f'{p:.2%} ({max(0,c-w):.2%} to {min(1,c+w):.2%})'

def ts(raw):
    if len(raw)!=14 or not raw.isdigit(): raise ValueError(f'Bad CDX timestamp: {raw!r}')
    return f'{raw[:4]}-{raw[4:6]}-{raw[6:8]}T{raw[8:10]}:{raw[10:12]}:{raw[12:14]}Z'


def esc(v):
    # Spreadsheet protection for any field starting with a formula trigger.
    return "'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v

def out_csv(path,rows):
    with open(path,'w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows({k:esc(v) for k,v in r.items()} for r in rows)

def main():
    partial='--partial' in sys.argv
    coverage=json.loads(Path('range_coverage.json').read_text())
    incomplete=set(coverage['incomplete'])
    if incomplete and not partial: raise ValueError('Incomplete scan cannot be reported as final')
    directory=Path('deliver_partial' if partial else 'deliver'); directory.mkdir(exist_ok=True)
    psl=SuffixList(Path('public_suffix_list.dat'))
    raw,manifest=snapshots(psl)
    keys=('normalized_url','host','private_domain')
    allowed={key:{r[key] for r in raw.values()}-{''} for key in keys}
    by_url=defaultdict(list)
    for r in raw.values(): by_url[r['normalized_url']].append(r)
    count=defaultdict(Counter)
    representative={}
    locations=defaultdict(set)
    dates=set()
    timing_records=Counter()
    timing_urls=defaultdict(set)
    unique_exact_warc=0
    capture_count=0
    crawl_ids=set()
    def repkey(rec):
        return rec['subset']!='warc',rec['fetch_time_utc'],rec['warc_filename'],int(rec['warc_offset'])
    with gzip.open('range_records.partial.jsonl.gz' if partial else 'range_records.jsonl.gz','rt',encoding='utf-8') as src, gzip.open(directory/'captures.jsonl.gz','wt',encoding='utf-8',compresslevel=5) as f:
        for line in src:
            r=json.loads(line)
            loc=(int(r['warc_offset'])<<32)|int(r['warc_length'])
            stored=locations[r['warc_filename']]
            if loc in stored: continue
            stored.add(loc)
            capture_count+=1
            crawl_id=r['warc_filename'].split('/')[1]
            if crawl_id!='CC-MAIN-2026-43': raise ValueError(f'Unexpected archive ID: {crawl_id}')
            crawl_ids.add(crawl_id)
            r['fetch_time_utc']=ts(r['fetch_time_utc'])
            t=r['fetch_time_utc']
            dates.add(t[:10])
            f.write(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n')
            for key in keys:
                if r[key] in allowed[key]:
                    k=(key,r[key])
                    count[k][r['subset']]+=1
                    if k not in representative or repkey(r)<repkey(representative[k]):
                        representative[k]=r
            if r['subset']=='warc' and r['normalized_url'] in by_url:
                unique_exact_warc+=1
                for item in by_url[r['normalized_url']]:
                    relation='before' if t<item['first_seen_utc'] else 'after' if t>item['last_seen_utc'] else 'within'
                    timing_records[relation]+=1
                    timing_urls[relation].add(item['feed_url'])
    rows=[]
    for u,r in sorted(raw.items()):
        host=r['host'].rstrip('.')
        if r['hosting_type']=='other dedicated' and any(host.endswith('.'+s) for s in STRICT):
            r['hosting_type']='likely compromised legit site'
            r['hosting_basis']='flagged URL under restricted government/academic namespace; compromise not verified'
        best='none'
        rep={}
        for lvl,key in zip(LEVELS,keys):
            hits=count[(key,r[key])]
            for subset in SUBSETS:
                r[f'{lvl}_{subset}_records']=hits[subset]
            r[lvl+'_match']=int(bool(hits)) if lvl!='private_domain' or r['private_domain'] else ''
            if best=='none' and hits:
                best=lvl
                rep=representative[(key,r[key])]
        exact_warc=r['exact_url_warc_records']
        exact_diag=r['exact_url_crawldiagnostics_records']
        r['exact_url_class']='captured in warc' if exact_warc else 'only in crawldiagnostics' if exact_diag else 'no indexed exact fetch'
        r['range_coverage']='incomplete' if u in incomplete else 'complete'
        if u in incomplete and not exact_warc:
            r['exact_url_class']='diagnostic observed; WARC unknown' if exact_diag else 'unknown; ranges missing'
        r['match_level']=best if (best!='none' or u not in incomplete) else 'unknown'
        for field in ('url','host','fetch_time_utc','status','redirect_target','subset','warc_filename','warc_offset','warc_length','languages'):
            r['representative_'+field]=rep.get(field,'')
        rows.append(r)
    out_csv(directory/'hits.csv',rows)
    assert len(rows)==len(raw)==len({r['feed_url'] for r in rows})
    assert all(not r['exact_url_match'] or r['hostname_match'] for r in rows)
    assert all(not r['private_domain'] or not r['hostname_match'] or r['private_domain_match'] for r in rows)
    assert sum(Counter(r['exact_url_class'] for r in rows).values())==len(rows)
    def summarize(rs,lvl,unit):
        keys={r[unit] for r in rs if r[unit]}
        matches={r[unit] for r in rs if r[unit] and r[lvl+'_match']}
        warc={r[unit] for r in rs if r[unit] and r[lvl+'_warc_records']}
        return len(keys),len(matches),len(warc),len(matches-warc)
    cls=Counter(r['exact_url_class'] for r in rows)
    groups=[('All hosting types',rows)]+[(cat,[r for r in rows if r['hosting_type']==cat]) for cat in CATS]
    log=Path('cached-first.log' if partial else 'cached-full.log').read_text().splitlines()
    sha=hashlib.sha256(Path('public_suffix_list.dat').read_bytes()).hexdigest()
    psl_metadata='; '.join(l.strip('/ ') for l in Path('public_suffix_list.dat').read_text().splitlines() if l.startswith(('// VERSION:', '// COMMIT:')))
    with (directory/'report.md').open('w',encoding='utf-8') as f:
        def say(*a): print(*a,file=f)
        say('# How many OpenPhish URLs did Common Crawl capture?\n')
        say('**CC-MAIN-2026-43, October 5–18, 2026.** This measures archive overlap conditional on inclusion in OpenPhish. It is not the fraction of Common Crawl that contains phishing, and it does not establish that the archived content was phishing.\n')
        if partial:
            say(f'**INCOMPLETE: {coverage["present"]:,}/{coverage["total"]:,} selected CDX blocks were available.** The server initially returned HTTP 403; the lookup was later stopped at the user’s request. {len(incomplete):,} feed URLs had at least one unexamined block in their lookup scope. This is not a sample and cannot be used to estimate the full-feed capture rate. Unobserved hits in incomplete scopes are not negatives.\n')
            say(f'{len(rows):,} feed URLs, {len({r["host"] for r in rows}):,} hosts, {len({r["private_domain"] for r in rows}-{""}):,} private domains, {len(manifest)} commits.\n')
            say('## Exact evidence and unresolved classifications\n')
            for k,v in sorted(cls.items()): say(f'- {k}: {v:,}')
            say('\n## Observed matches (lower-bound counts, not rates)\n')
            say('| Hosting type | Feed URLs | Exact URL | Host name | Private domain |')
            say('|---|---:|---:|---:|---:|')
            for g,rs in groups:
                n=[sum(bool(r[l+"_match"]) for r in rs) for l in LEVELS]
                say(f'| {g} | {len(rs):,} | {n[0]:,} | {n[1]:,} | {n[2]:,} |')
            say(f'\nExport contains {capture_count:,} distinct observed archive records. The match flags and per-subset counts are observations from available blocks only. Incomplete scopes may contain stronger matches or additional records. No Wilson intervals are reported for this non-random incomplete run.\n')
            say(f'Archive identity was checked against every exported WARC filename: {', '.join(sorted(crawl_ids))}. Exported fetch dates: {min(dates)} to {max(dates)} UTC. Pinned PSL snapshot: {psl_metadata}.\n')
            say('Route B only. Exact URL matching normalizes host case and a leading `www.`; the version-pinned Public Suffix List includes private rules. No live indicator host was visited. No Athena or CDX API calls were used.\n')
            say('Sources: [OpenPhish feed history](https://github.com/openphish/public_feed), [October crawl release](https://www.commoncrawl.org/blog/october-2026-crawl-archive-now-available), [CDXJ format](https://www.commoncrawl.org/cdxj-index).')
            return
        say(f'**Exact URL:** {cls["captured in warc"]:,} feed URLs had a WARC capture ({wilson(cls["captured in warc"],len(rows))}); {cls["only in crawldiagnostics"]:,} had an indexed diagnostic capture only; {cls["no indexed exact fetch"]:,} had no exact indexed fetch in either subset. An absent index record is not proof the crawler never attempted the URL.\n')
        say('## Capture rates\n')
        say('Primary denominator: distinct original feed URLs at all three match levels (with bare IPs and non-registrable hosts excluded from the private-domain denominator). Levels are nested where a registrable domain exists. WARC and diagnostic-only counts are disjoint **within** a level.\n')
        label={'exact_url':'Exact URL','hostname':'Host name','private_domain':'Private domain'}
        def tab(natural):
            say('| Hosting type | Match level | Eligible | Any capture | Rate (95% Wilson) | WARC | Diagnostics only |')
            say('|---|---|---:|---:|---:|---:|---:|')
            for g,rs in groups:
                for lvl in LEVELS:
                    unit=UNIT[lvl][0] if natural else 'feed_url'
                    eligible=[r for r in rs if r['private_domain']] if lvl=='private_domain' else rs
                    n,k,w,d=summarize(eligible,lvl,unit)
                    say(f'| {g} | {label[lvl]} | {n:,} | {k:,} | {wilson(k,n)} | {w:,} | {d:,} |')
            say()
        tab(False)
        say('### Deduplicated host and domain rates\n')
        say('Here host matches are divided by distinct feed hosts, and domain matches by distinct feed private domains. Exact URL repeats the primary table for comparison. An entity may occur in multiple strata when the indicators have different hosting classifications; the overall totals are deduplicated.\n')
        tab(True)
        say('## Feed and capture audit\n')
        n_norm=len({r['normalized_url'] for r in rows})
        k_norm=len({r['normalized_url'] for r in rows if r['exact_url_match']})
        say(f'- Sensitivity to deduplication: collapsing exact normalization aliases gives {k_norm:,}/{n_norm:,} exact normalized URLs with any indexed capture, {wilson(k_norm,n_norm)} (95% Wilson).')
        say(f'- {len(manifest)} commits, {manifest[0]["utc"]} to {manifest[-1]["utc"]}; every snapshot included. {sum(c["urls"] for c in manifest):,} URL appearances summed across snapshots.')
        say(f'- {len(rows):,} distinct original URLs; {len({r["normalized_url"] for r in rows}):,} distinct normalized URLs; {len({r["host"] for r in rows}):,} hosts (including IP literals); {len({r["private_domain"] for r in rows}-{""}):,} private domains; {sum(bool(r["bare_ip"]) for r in rows):,} bare-IP URLs.')
        say(f'- {capture_count:,} distinct eligible CDXJ records at any level. Capture dates in the exported records: {min(dates) if dates else "n/a"} to {max(dates) if dates else "n/a"}.')
        say('- Archive identity was verified against every exported WARC filename. Status and redirect targets came from CDX metadata only; no WARC payloads or live page responses were fetched.')
        say(f'- Exact WARC timing vs. first and last observed feed snapshot: '+ '; '.join(f'{k}: {len(timing_urls[k]):,} feed URLs / {timing_records[k]:,} URL–capture pairs' for k in ('before','within','after'))+f'. There were {unique_exact_warc:,} distinct exact WARC records. URLs may occur in multiple timing bins; first/last snapshot exposure is not the true time a site began or stopped serving phishing.')
        say(f'- Route B, no AWS or CDX API: {log[0].split(", ",2)[2]}; one cluster index was downloaded; the lookup retrieved only selected CDX shard ranges. A separate 0.25 MB range probe verified the archive format and was not counted. No Athena cost was incurred. No live indicator host was visited.\n')
        say('## Methods and limitations\n')
        say('- UTC GitHub committer timestamps, inclusive September 21–October 18. The feed denominator is the union of original lines, with first/last observations tied to commit hashes. Exact comparisons retain scheme, port, path, case outside the host, query and fragment; only the host is lowercased and a leading `www.` is removed. Non-exact host or domain hits do not establish that the listed URL was fetched.')
        say(f'- The [Public Suffix List](https://publicsuffix.org/list/) includes the private section (so platform tenants are distinct). Bare IPs are looked up at URL/host level. The run uses the bundled PSL snapshot ({psl_metadata}; SHA-256 `{sha}`).')
        say('- CDXJ keys were used to select byte ranges, not as the exact-match key. The archived original URL was parsed for match tests. Only `warc` and `crawldiagnostics` file paths were included; robotstxt and uncaptured attempts do not count. A WARC hit says where the record is stored, not what the page showed. Some shared services use parent domains that the PSL does not split into tenants, so a private-domain hit can point only to an unrelated page at that provider. Archived redirect targets are metadata and were never followed.')
        say('- Hosting labels are heuristics independent of crawl outcomes: known shared services or PSL private suffixes are grouped as free platform (tenant price not verified); the cheap-TLD category uses a fixed promotional-suffix proxy; restricted academic/government namespaces are treated as likely compromised legitimate sites but compromise is not verified; other dedicated is the residual, not a server-ownership claim.')
        if not groups[-2][1]:
            say('- No URL met the narrow likely-compromise proxy. This does not imply the remaining URLs were served from attacker-owned sites.')
        say('- Wilson intervals are descriptive. Feed URLs and redirects can cluster by site or campaign, so the intervals do not account for dependence and do not imply a representative sample of phishing. OpenPhish is itself a selected feed.')
        say('- In `hits.csv`, the representative capture is from the strongest match level, WARC preferred within that level, then earliest. The exact-URL classification is independent of this representative record. Read it alongside the three per-level match flags and per-subset counts. `captures.jsonl.gz` stores all distinct matching captures and preserves the raw archived URL/redirect strings; untrusted CSV field values with spreadsheet formula triggers are apostrophe-prefixed. Treat all IOCs as data.\n')
        say('Sources: [OpenPhish feed history](https://github.com/openphish/public_feed), [October crawl release](https://www.commoncrawl.org/blog/october-2026-crawl-archive-now-available), [CDXJ format](https://www.commoncrawl.org/cdxj-index).')
    print('Exact classifications:',dict(cls))
    print('Match counts:',{l:sum(bool(r[l+'_match']) for r in rows) for l in LEVELS})
    print('Unique captures:',capture_count)

if __name__=='__main__': main()
