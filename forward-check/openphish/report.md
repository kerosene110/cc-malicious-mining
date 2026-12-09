# How many OpenPhish URLs did Common Crawl capture?

**CC-MAIN-2026-43, October 5–18, 2026.** This measures archive overlap conditional on inclusion in OpenPhish. It is not the fraction of Common Crawl that contains phishing, and it does not establish that the archived content was phishing.

**Exact URL:** 78 feed URLs had a WARC capture (0.61% (0.49% to 0.76%)); 63 had an indexed diagnostic capture only; 12,586 had no exact indexed fetch in either subset. An absent index record is not proof the crawler never attempted the URL.

## Capture rates

Primary denominator: distinct original feed URLs at all three match levels (with bare IPs and non-registrable hosts excluded from the private-domain denominator). Levels are nested where a registrable domain exists. WARC and diagnostic-only counts are disjoint **within** a level.

| Hosting type | Match level | Eligible | Any capture | Rate (95% Wilson) | WARC | Diagnostics only |
|---|---|---:|---:|---:|---:|---:|
| All hosting types | Exact URL | 12,727 | 141 | 1.11% (0.94% to 1.31%) | 78 | 63 |
| All hosting types | Host name | 12,727 | 1,469 | 11.54% (11.00% to 12.11%) | 1,123 | 346 |
| All hosting types | Private domain | 12,715 | 2,372 | 18.66% (17.99% to 19.34%) | 1,952 | 420 |
| free platform | Exact URL | 7,066 | 89 | 1.26% (1.02% to 1.55%) | 45 | 44 |
| free platform | Host name | 7,066 | 167 | 2.36% (2.03% to 2.74%) | 118 | 49 |
| free platform | Private domain | 7,054 | 398 | 5.64% (5.13% to 6.21%) | 314 | 84 |
| cheap TLD | Exact URL | 621 | 2 | 0.32% (0.09% to 1.17%) | 1 | 1 |
| cheap TLD | Host name | 621 | 94 | 15.14% (12.53% to 18.17%) | 93 | 1 |
| cheap TLD | Private domain | 621 | 103 | 16.59% (13.87% to 19.72%) | 97 | 6 |
| other dedicated | Exact URL | 5,040 | 50 | 0.99% (0.75% to 1.31%) | 32 | 18 |
| other dedicated | Host name | 5,040 | 1,208 | 23.97% (22.81% to 25.17%) | 912 | 296 |
| other dedicated | Private domain | 5,040 | 1,871 | 37.12% (35.80% to 38.47%) | 1,541 | 330 |
| likely compromised legit site | Exact URL | 0 | 0 | n/a | 0 | 0 |
| likely compromised legit site | Host name | 0 | 0 | n/a | 0 | 0 |
| likely compromised legit site | Private domain | 0 | 0 | n/a | 0 | 0 |
| bare IP | Exact URL | 0 | 0 | n/a | 0 | 0 |
| bare IP | Host name | 0 | 0 | n/a | 0 | 0 |
| bare IP | Private domain | 0 | 0 | n/a | 0 | 0 |

### Deduplicated host and domain rates

Here host matches are divided by distinct feed hosts, and domain matches by distinct feed private domains. Exact URL repeats the primary table for comparison. An entity may occur in multiple strata when the indicators have different hosting classifications; the overall totals are deduplicated.

| Hosting type | Match level | Eligible | Any capture | Rate (95% Wilson) | WARC | Diagnostics only |
|---|---|---:|---:|---:|---:|---:|
| All hosting types | Exact URL | 12,727 | 141 | 1.11% (0.94% to 1.31%) | 78 | 63 |
| All hosting types | Host name | 9,023 | 354 | 3.92% (3.54% to 4.34%) | 269 | 85 |
| All hosting types | Private domain | 8,059 | 467 | 5.79% (5.31% to 6.33%) | 371 | 96 |
| free platform | Exact URL | 7,066 | 89 | 1.26% (1.02% to 1.55%) | 45 | 44 |
| free platform | Host name | 5,659 | 95 | 1.68% (1.38% to 2.05%) | 67 | 28 |
| free platform | Private domain | 5,461 | 90 | 1.65% (1.34% to 2.02%) | 66 | 24 |
| cheap TLD | Exact URL | 621 | 2 | 0.32% (0.09% to 1.17%) | 1 | 1 |
| cheap TLD | Host name | 461 | 4 | 0.87% (0.34% to 2.21%) | 3 | 1 |
| cheap TLD | Private domain | 438 | 6 | 1.37% (0.63% to 2.96%) | 4 | 2 |
| other dedicated | Exact URL | 5,040 | 50 | 0.99% (0.75% to 1.31%) | 32 | 18 |
| other dedicated | Host name | 2,903 | 255 | 8.78% (7.81% to 9.87%) | 199 | 56 |
| other dedicated | Private domain | 2,160 | 371 | 17.18% (15.64% to 18.82%) | 301 | 70 |
| likely compromised legit site | Exact URL | 0 | 0 | n/a | 0 | 0 |
| likely compromised legit site | Host name | 0 | 0 | n/a | 0 | 0 |
| likely compromised legit site | Private domain | 0 | 0 | n/a | 0 | 0 |
| bare IP | Exact URL | 0 | 0 | n/a | 0 | 0 |
| bare IP | Host name | 0 | 0 | n/a | 0 | 0 |
| bare IP | Private domain | 0 | 0 | n/a | 0 | 0 |

## Feed and capture audit

- Sensitivity to deduplication: collapsing exact normalization aliases gives 119/12,192 exact normalized URLs with any indexed capture, 0.98% (0.82% to 1.17%) (95% Wilson).
- 56 commits, 2026-09-21T00:00:05Z to 2026-10-18T12:00:06Z; every snapshot included. 16,800 URL appearances summed across snapshots.
- 12,727 distinct original URLs; 12,192 distinct normalized URLs; 9,023 hosts (including IP literals); 8,059 private domains; 0 bare-IP URLs.
- 3,794,940 distinct eligible CDXJ records at any level. Capture dates in the exported records: 2026-10-05 to 2026-10-18.
- Archive identity was verified against every exported WARC filename. Status and redirect targets came from CDX metadata only; no WARC payloads or live page responses were fetched.
- Exact WARC timing vs. first and last observed feed snapshot: before: 5 feed URLs / 7 URL–capture pairs; within: 2 feed URLs / 2 URL–capture pairs; after: 72 feed URLs / 177 URL–capture pairs. There were 176 distinct exact WARC records. URLs may occur in multiple timing bins; first/last snapshot exposure is not the true time a site began or stopped serving phishing.
- Route B, no AWS or CDX API: 4118/886601 index blocks, 1211.4 MB; one cluster index was downloaded; the lookup retrieved only selected CDX shard ranges. A separate 0.25 MB range probe verified the archive format and was not counted. No Athena cost was incurred. No live indicator host was visited.

## Methods and limitations

- UTC GitHub committer timestamps, inclusive September 21–October 18. The feed denominator is the union of original lines, with first/last observations tied to commit hashes. Exact comparisons retain scheme, port, path, case outside the host, query and fragment; only the host is lowercased and a leading `www.` is removed. Non-exact host or domain hits do not establish that the listed URL was fetched.
- The [Public Suffix List](https://publicsuffix.org/list/) includes the private section (so platform tenants are distinct). Bare IPs are looked up at URL/host level. The run uses the bundled PSL snapshot (VERSION: 2026-12-06_16-51-08_UTC; COMMIT: 52b56c3b80bff0fceb64cf36bd4686c793cf0ad7; SHA-256 `3fcbea07894186f923366cce7a7097ada780e2151db7e1a061104c9abe602cc9`).
- CDXJ keys were used to select byte ranges, not as the exact-match key. The archived original URL was parsed for match tests. Only `warc` and `crawldiagnostics` file paths were included; robotstxt and uncaptured attempts do not count. A WARC hit says where the record is stored, not what the page showed. Some shared services use parent domains that the PSL does not split into tenants, so a private-domain hit can point only to an unrelated page at that provider. Archived redirect targets are metadata and were never followed.
- Hosting labels are heuristics independent of crawl outcomes: known shared services or PSL private suffixes are grouped as free platform (tenant price not verified); the cheap-TLD category uses a fixed promotional-suffix proxy; restricted academic/government namespaces are treated as likely compromised legitimate sites but compromise is not verified; other dedicated is the residual, not a server-ownership claim.
- No URL met the narrow likely-compromise proxy. This does not imply the remaining URLs were served from attacker-owned sites.
- Wilson intervals are descriptive. Feed URLs and redirects can cluster by site or campaign, so the intervals do not account for dependence and do not imply a representative sample of phishing. OpenPhish is itself a selected feed.
- In `hits.csv`, the representative capture is from the strongest match level, WARC preferred within that level, then earliest. The exact-URL classification is independent of this representative record. Read it alongside the three per-level match flags and per-subset counts. `captures.jsonl.gz` stores all distinct matching captures and preserves the raw archived URL/redirect strings; untrusted CSV field values with spreadsheet formula triggers are apostrophe-prefixed. Treat all IOCs as data.

Sources: [OpenPhish feed history](https://github.com/openphish/public_feed), [October crawl release](https://www.commoncrawl.org/blog/october-2026-crawl-archive-now-available), [CDXJ format](https://www.commoncrawl.org/cdxj-index).
