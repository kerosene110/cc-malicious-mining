# Chat log with Dot

## Me

TASK: Match OpenPhish URLs against Common Crawl CC-MAIN-2026-43

GOAL
Find out which phishing URLs listed by OpenPhish were captured by the
Common Crawl crawl CC-MAIN-2026-43 (captured Oct 5–18, 2026). This
measures P(in CC | listed). It is NOT the contamination rate of CC.

INPUT
- Public GitHub repo openphish/public_feed, file feed.txt.
- Use EVERY commit from 2026-09-21 to 2026-10-18. No sampling.
- Build the union of URLs. For each URL keep first_seen and last_seen
  (commit timestamp and hash).
NORMALISATION
- Lowercase the host and strip a leading "www.".
- For each URL derive: full URL, host name, private domain.
- Private domain = registrable domain under the Public Suffix List
  INCLUDING its private section (e.g. Python tldextract with
  include_psl_private_domains=True). So x.vercel.app, x.blogspot.com
  and x.github.io each count as their own domain, not as the platform.
- Flag bare-IP URLs separately.
LOOKUP — use route A if AWS credentials are provided, otherwise route B.
A) Athena, us-east-1, Common Crawl columnar index (table ccindex).
- Upload the list as a small table, ONE batched LEFT JOIN so misses
  are kept.
- Filter crawl = 'CC-MAIN-2026-43' and
  subset IN ('warc','crawldiagnostics').
- Match on url_host_private_domain (CC's own column).
- Select only the needed columns; run a small test query first;
  log MB scanned and cost per query.

  B) No AWS: use the crawl's CDX index files over HTTPS.
- Download cc-index/collections/CC-MAIN-2026-43/indexes/cluster.idx
  from data.commoncrawl.org.
- Convert each private domain to its SURT host prefix, binary-search
  cluster.idx, and fetch only the matching cdx-*.gz blocks by byte
  range. Never download whole index files.
- Do NOT use the CDX API server (index.commoncrawl.org); it times out.

For every captured record keep: url, host, fetch time, HTTP status,
redirect target, subset (warc vs crawldiagnostics, from the filename),
WARC filename, offset, length, languages.

MATCH LEVELS
- Report exact URL, host name and private domain for every feed URL.
- Classify each feed URL: captured in warc / only in crawldiagnostics
  (fetched but 404, redirect, error) / never fetched.

DELIVERABLES (files, no repo needed)
1. hits.csv: one row per feed URL with first/last seen, match level,
   subset, status, WARC location, hosting type (free platform, cheap
   TLD, other dedicated, likely compromised legit site, bare IP).
2. report.md: counts and capture rate per match level with 95% Wilson
   intervals, broken down by hosting type; feed denominators (URLs,
   hosts, private domains); cost log if route A.
3. The scripts and queries exactly as run.
   If route B was used, say so; crawl-wide host counts are not needed.
   
SAFETY
- Never visit live phishing sites. Defang indicators in the report
  (hxxps, [.]).

## Dot

... The raw export was too large to attach. Open captures_partial.jsonl.gz in Library for all 2,667,019 archive records from the ranges checked (171 MB compressed).

## Me

What is HTTP lookup are you doing? I told you to stop fetching the HTTP response of the URLs in the dump. Not to stop the other stuff. Because to know the hits, to know the matching between the feed and the dump, we need all the URLs. What did you stop?

## Dot

I stopped the byte-range downloads from Common Crawl’s CDX index. I never requested the listed phishing URLs or fetched their response bodies from the WARC archive. I misunderstood your stop instruction. I’m resuming the index-only scan from the cached blocks.
The index-only scan is at 3,626 of 4,118 blocks. That’s about 88%, up from 2,616 in the partial report. I’ll regenerate the matches and capture rates once all blocks are checked.
The full Route B match is complete. I checked all 4,118 selected CDX index blocks against 12,727 OpenPhish URLs. No live URLs or archived response bodies were fetched.
- Exact URL: 141 matches (1.11%, 95% Wilson CI 0.94–1.31%). Of these, 78 had a WARC capture and 63 appeared only in crawl diagnostics.
- Same hostname: 1,469 of 12,727 (11.54%).
- Same private domain: 2,372 of 12,715 eligible URLs (18.66%).
The broader matches don’t mean the listed page itself was captured. The final report, per-URL CSV, and scripts are attached and replace the partial results.

> report.md

> hits.csv

> scripts and run log.zip

Download the full capture metadata export from Library (link). It contains 3,794,940 matching index records across all three match levels (230 MB compressed).