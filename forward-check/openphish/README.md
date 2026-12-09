# How many OpenPhish URLs did Common Crawl capture?

## Datasets, Preprocessing and the Definition of exact URL overlap

This analysis compares two datasets: 
- the **OpenPhish** community feed, using all 56 snapshots of openphish/public_feed/feed.txt committed from September 21 through October 18, 2026, 

- and the **Common Crawl CC-MAIN-2026-43** index, covering captures from October 5 through October 18, 2026. The union of the OpenPhish snapshots contained 12,727 distinct URLs as listed in the feed.

We want to know how many confirmed phishing URLs in Openphish are in Common Crawl. This is done by running scripts to count URL matches.

An exact URL match means the full feed URL matched a URL in the crawl index after lowercasing the hostname and removing any leading www. from both URLs. The scheme, port, path, query string, and fragment still had to match. A match on the hostname or private domain alone did not count. See `./scripts-and-run-log/match.py` for the normalization applied to the two dataset.


## Primary Result

In CC-MAIN-2026-43, at least **176 of 2,169,426,757 page captures (0.00000811%, or about 81 per billion)** were associated with URLs listed in the OpenPhish cohort. The numerator counts distinct WARC captures, so multiple captures of the same URL can contribute more than once. The denominator comes from [Common Crawl’s published crawl statistics](https://raw.githubusercontent.com/commoncrawl/cc-crawl-statistics/master/plots/crawlsize/monthly.csv). This is an index-based measure of overlap with a phishing feed. Because we did not inspect the archived responses, it does not establish a positive lower bound on the share of URLs that actually served phishing content when crawled.

Of the 12,727 OpenPhish URLs, 78 (0.61%; 95% Wilson CI: 0.49%–0.76%) had an exact match in the WARC subset from Common Crawl. Another 63 matched only in crawl diagnostics, and 12,586 had no exact match in either subset. These figures measure how often URLs in this OpenPhish cohort appeared in the crawl index. 

## More results: Capture rates by match level

Apart from exact URL match, there are matches in other levels:

| Match level | OpenPhish URLs counted | Capture | Capture rate (95% Wilson CI) | WARC | Diagnostics only |
|---|---:|---:|---:|---:|---:|
| Exact URL | 12,727 | 141 | 1.11% (0.94%–1.31%) | 78 | 63 |
| Hostname | 12,727 | 1,469 | 11.54% (11.00%–12.11%) | 1,123 | 346 |
| Private domain | 12,715 | 2,372 | 18.66% (17.99%–19.34%) | 1,952 | 420 |

Each row counts **OpenPhish URLs**, not Common Crawl records. **Capture** is the number of feed URLs with at least one match at that level. A match counts under **WARC** if any matching record is in WARC, and under **Diagnostics only** if all matching records are in crawl diagnostics. The private-domain denominator excludes 12 feed URLs whose hostnames had no registrable private domain.

For example, take the feed URL `hxxps://login[.]example[.]com/verify?step=1`:

| Match level | This is a match | This is not a match |
|---|---|---|
| **Exact URL:** same full URL after normalizing the hostname | `hxxps://www.login[.]example[.]com/verify?step=1` | `hxxps://login[.]example[.]com/verify?step=2` (different query string) |
| **Hostname:** same normalized hostname, even if the page differs | `hxxps://login[.]example[.]com/about` | `hxxps://support[.]example[.]com/about` (different hostname) |
| **Private domain:** same registrable domain under the Public Suffix List, including its private section | `hxxps://support[.]example[.com/about` (same private domain: `example[.]com`) | `hxxps://login[.]example[.]net/about` (different private domain) |

A hostname or private-domain match can come from a different page. The three match levels overlap, so their counts should not be added together.

### Capture rates among distinct hostnames and private domains

The first table counts each feed URL separately, even when several URLs share a hostname or private domain. This table counts each **distinct hostname or private domain once**. The exact-URL result is unchanged and is not repeated here.

| Match level | Distinct OpenPhish hostnames or domains counted | Capture | Capture rate (95% Wilson CI) | WARC | Diagnostics only |
|---|---:|---:|---:|---:|---:|
| Hostname | 9,023 | 354 | 3.92% (3.54%–4.34%) | 269 | 85 |
| Private domain | 8,059 | 467 | 5.79% (5.31%–6.33%) | 371 | 96 |

**Reproducibility:** `./scripts-and-run-log/report_results.py` calculated the match counts, capture rates, and Wilson intervals using the CDX index records extracted by `./scripts-and-run-log/scan_cached.py`.

## Feed and capture audit [TO BE REVIEWED]

- Sensitivity to deduplication: collapsing exact normalization aliases gives 119/12,192 exact normalized URLs with any indexed capture, 0.98% (0.82% to 1.17%) (95% Wilson).
- 56 commits, 2026-09-21T00:00:05Z to 2026-10-18T12:00:06Z; every snapshot included. 16,800 URL appearances summed across snapshots.
- 12,727 distinct original URLs; 12,192 distinct normalized URLs; 9,023 hosts (including IP literals); 8,059 private domains; 0 bare-IP URLs.
- 3,794,940 distinct eligible CDXJ records at any level. Capture dates in the exported records: 2026-10-05 to 2026-10-18.
- Archive identity was verified against every exported WARC filename. Status and redirect targets came from CDX metadata only; no WARC payloads or live page responses were fetched.
- Exact WARC timing vs. first and last observed feed snapshot: before: 5 feed URLs / 7 URL–capture pairs; within: 2 feed URLs / 2 URL–capture pairs; after: 72 feed URLs / 177 URL–capture pairs. There were 176 distinct exact WARC records. URLs may occur in multiple timing bins; first/last snapshot exposure is not the true time a site began or stopped serving phishing.
- Route B, no AWS or CDX API: 4118/886601 index blocks, 1211.4 MB; one cluster index was downloaded; the lookup retrieved only selected CDX shard ranges. A separate 0.25 MB range probe verified the archive format and was not counted. No Athena cost was incurred. No live indicator host was visited.

## Methods and limitations [TO BE REVIEWED]

- UTC GitHub committer timestamps, inclusive September 21–October 18. The feed denominator is the union of original lines, with first/last observations tied to commit hashes. Exact comparisons retain scheme, port, path, case outside the host, query and fragment; only the host is lowercased and a leading `www.` is removed. Non-exact host or domain hits do not establish that the listed URL was fetched.
- The [Public Suffix List](https://publicsuffix.org/list/) includes the private section (so platform tenants are distinct). Bare IPs are looked up at URL/host level. The run uses the bundled PSL snapshot (VERSION: 2026-12-06_16-51-08_UTC; COMMIT: 52b56c3b80bff0fceb64cf36bd4686c793cf0ad7; SHA-256 `3fcbea07894186f923366cce7a7097ada780e2151db7e1a061104c9abe602cc9`).
- CDXJ keys were used to select byte ranges, not as the exact-match key. The archived original URL was parsed for match tests. Only `warc` and `crawldiagnostics` file paths were included; robotstxt and uncaptured attempts do not count. A WARC hit says where the record is stored, not what the page showed. Some shared services use parent domains that the PSL does not split into tenants, so a private-domain hit can point only to an unrelated page at that provider. Archived redirect targets are metadata and were never followed.
- Hosting labels are heuristics independent of crawl outcomes: known shared services or PSL private suffixes are grouped as free platform (tenant price not verified); the cheap-TLD category uses a fixed promotional-suffix proxy; restricted academic/government namespaces are treated as likely compromised legitimate sites but compromise is not verified; other dedicated is the residual, not a server-ownership claim.
- No URL met the narrow likely-compromise proxy. This does not imply the remaining URLs were served from attacker-owned sites.
- Wilson intervals are descriptive. Feed URLs and redirects can cluster by site or campaign, so the intervals do not account for dependence and do not imply a representative sample of phishing. OpenPhish is itself a selected feed.
- In `hits.csv`, the representative capture is from the strongest match level, WARC preferred within that level, then earliest. The exact-URL classification is independent of this representative record. Read it alongside the three per-level match flags and per-subset counts. `captures.jsonl.gz` stores all distinct matching captures and preserves the raw archived URL/redirect strings; untrusted CSV field values with spreadsheet formula triggers are apostrophe-prefixed. Treat all IOCs as data.

Sources: [OpenPhish feed history](https://github.com/openphish/public_feed), [October crawl release](https://www.commoncrawl.org/blog/october-2026-crawl-archive-now-available), [CDXJ format](https://www.commoncrawl.org/cdxj-index).
