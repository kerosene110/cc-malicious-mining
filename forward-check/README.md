# Forward check: did Common Crawl (CC) capture known phishing URLs?

Goal: Taking URLs that threat feeds listed at known times and tests whether CC captured them in the crawl covering those dates.

The forward check is run once per feed, with the same method:

| Feed | Lists | Crawl | Status | Data and code |
|---|---|---|---|---|
| [OpenPhish](#openphish-cc-main-2026-43) | Phishing URLs | CC-MAIN-2026-43 | Index match done; WARC confirmation pending | [`openphish/`](openphish/) |
| [PhishTank](#phishtank-planned) | Phishing URLs | The next crawl release | Planned | — |
| [URLhaus](#urlhaus-planned) | Malware download URLs, reported separately from phishing | CC-MAIN-2026-43 | Planned | — |

The first half of this documentation is the shared method. The second half has one section per feed.

## Method

**Question.** Which URLs listed by a feed did a given CC crawl capture? This measures P(in CC | listed), the share of listed URLs that the crawl captured. It is *not* the share of CC that is phishing; see [What it measures](#what-it-measures).

**Inputs.** Each forward check combines three public datasets:

| Input | What it is | Its role |
|---|---|---|
| **A threat feed** | URLs reported as phishing (or malware), with the time each was listed | The URLs to look for, and when they were live |
| **A Common Crawl crawl's URL index** | One line per page the crawler fetched in that month's crawl, with the fetch time, HTTP status and storage location; see [Reading the Common Crawl index](#reading-the-common-crawl-index-what-is-downloaded) | Where to look |
| **The [Public Suffix List](https://publicsuffix.org/list/) (PSL)** | The suffixes under which domains are registered, such as `.com`, `.co.uk`, and in its private section `.vercel.app` or `.blogspot.com` | Turns each host name into a private domain |

The feed history is taken from 14 days before the crawl's capture window to its end, so that URLs listed shortly before the crawl also count. For each URL, the first and last time the feed listed it are kept.

**Normalisation.** For each feed URL, the host is lowercased and a leading `www.` is removed. Three keys are derived from it:

1. the **full URL** (scheme, port, path, query and fragment are left as they are);
2. the **host name**;
3. the **private domain**: the registrable domain under the PSL, *including* its private section. So `x[.]vercel[.]app`, `x[.]blogspot[.]com` and `x[.]github[.]io` each count as their own domain, not as the platform.

URLs whose host is a bare IP address are flagged separately.

**Lookup in Common Crawl.** There are two routes:

- **A:** one batched join against CC's columnar index in Amazon Athena (needs an AWS account; billed per data scanned);
- **B:** CC's CDX index files read over HTTPS. Only the index blocks that can contain a feed domain are downloaded, by byte range; see [Reading the Common Crawl index](#reading-the-common-crawl-index-what-is-downloaded). It costs nothing.

The CDX API server (`index.commoncrawl.org`) is not used in either route, because it times out. Two kinds of CC record are kept:

- **`warc`:** the crawler stored the page;
- **`crawldiagnostics`:** the crawler fetched the URL but got a redirect, a 404 or another error.

**Matching.** Every feed URL is checked at three levels. For example, take the feed URL `hxxps://login[.]example[.]com/verify?step=1`:

| Match level | This is a match | This is not a match |
|---|---|---|
| **Exact URL:** same full URL after normalizing the hostname | `hxxps://www.login[.]example[.]com/verify?step=1` | `hxxps://login[.]example[.]com/verify?step=2` (different query string) |
| **Hostname:** same normalized hostname, even if the page differs | `hxxps://login[.]example[.]com/about` | `hxxps://support[.]example[.]com/about` (different hostname) |
| **Private domain:** same registrable domain under the Public Suffix List, including its private section | `hxxps://support[.]example[.]com/about` (same private domain: `example[.]com`) | `hxxps://login[.]example[.]net/about` (different private domain) |

A hostname or private-domain match can come from a different page. The three match levels overlap, so their counts should not be added together. Each feed URL is also classified as **captured in warc**, **only in crawldiagnostics** (fetched, but a redirect, 404 or error) or **never fetched**.

## Reading the Common Crawl index: what is downloaded

The forward check downloads **index entries, not web pages**. No archived page body and no live URL is ever requested.

Common Crawl publishes each crawl in three layers:

```
cluster.idx           886,601 lines, 104 MB        "index of the index"  (CC-MAIN-2026-43)
   │  each line points to one block
   ▼
cdx-00000 … 00299.gz  index files, cut into blocks of 3,000 lines   ◄── the forward check downloads these
   │  each line points to one page capture
   ▼
*.warc.gz             the archived pages: HTTP headers + HTML       ◄── never downloaded
```

It works like a library:
- **WARC files are the books.** Each WARC record holds a full HTTP response, headers and body.
- **The CDX index is the catalogue.** It has one line per capture.
- **`cluster.idx` is the drawer labels.** It says which drawer of cards to open.

**One index line.** Here is a real one for `example.com`, shortened:

```
com,example)/ 20261005112841 {"url": "https://example.com/", "status": "200",
  "mime": "text/html", "languages": "eng", "digest": "7R2C…",
  "filename": "crawl-data/CC-MAIN-2026-43/segments/…/warc/CC-MAIN-…-00162.warc.gz",
  "offset": "204233603", "length": "996", …}
```

- `com,example)/` is the sort key, called a SURT: the host is written backwards so that all pages of one site sort together.
- `20261005112841` is the fetch time (5 Oct 2026, 11:28:41 UTC).
- The JSON describes the capture: the URL, the HTTP status, the content type, the languages, and the redirect target for redirects.
- `filename`, `offset` and `length` say where the page is stored. `/warc/` in the file name means the page was stored; `/crawldiagnostics/` means the crawler recorded only a redirect, 404 or error.

Every column of `hits.csv` (status, redirect target, subset, WARC location, languages) comes from lines like this, not from the pages.

**Finding the block.** `cluster.idx` lists only the **first** key of each block, so `grep example.com cluster.idx` finds nothing. The file is sorted, though, so the block can be found by position. These are two consecutive lines:

```
com,exampapers247)/railway-…  20261017214450  cdx-00067.gz  497262235  245349  202769
com,example-code)/b4x/…       20261016121544  cdx-00067.gz  497507584  240765  202770
     first key in block                       file          byte offset length  block no.
```

Comparing byte by byte, `com,example)/` sorts between them:

- **After `com,exampapers247)`:** after the shared `com,examp`, `l` comes after `a`.
- **Before `com,example-code)`:** after the shared `com,example`, `)` (ASCII 41) comes before `-` (ASCII 45).

So any `example.com` lines must be in block 202769. This lookup is a binary search over the first keys, done by `plan()` in [`common.py`](openphish/01-index-match/scripts-and-run-log/common.py). Subdomains such as `com,example,login)` sort in the same stretch, since `,` (ASCII 44) also comes before `-`. One lookup therefore covers a whole private domain.

**Byte ranges.** An HTTP `Range` request asks the server for only those bytes of the file: here 245,349 bytes starting at byte 497,262,235 of `cdx-00067.gz`. Each block is a self-contained gzip chunk that unpacks into 3,000 index lines.

A block holds whatever sorts next to the key being looked up. The block that contains `example.com` also covers 53 other sites, starting with `exampapers247.com`. In the OpenPhish run, the 4,118 selected blocks held about 12 million index lines. The scan keeps only lines whose host or private domain is in the feed: 3,794,940 lines at any match level, of which 176 are exact-URL captures stored in `warc`.

**Getting a page itself** takes one more byte-range request, this time to the WARC file named in the index line, using its `offset` and `length`. That returns a single compressed record of a few KB: the HTTP headers and the HTML. The forward check deliberately stops before this. Reading the pages is the next step, WARC confirmation, which checks whether each captured page was actually phishing.

## What it measures

The forward check measures **P(in CC | listed)**: the share of listed phishing URLs that the crawl captured. It is not the thesis's contamination rate c, which is **P(phishing | in CC)**.

It still bounds c from below. Every captured record that is confirmed to be phishing is contamination, so

confirmed hits / size of the crawl <= c

That bound is only as large as the feed's coverage. A feed sees a small fraction of all phishing, so the bound can sit far below the true c. The estimate of c comes from the reverse check, which samples the crawl directly.

The forward check also serves the rest of the thesis:

- the confirmed hits show what kind of phishing gets into the crawl (RQ2: hosting type, kit, language, survival time);
- the confirmed hosts are the positive examples for the risk-scoring model (RQ4);
- the counts by hosting type tell the reverse check which strata to oversample.

## OpenPhish (VS. CC-MAIN-2026-43)

### Inputs and run

| Input | Used |
|---|---|
| Feed | The OpenPhish public feed, the file `feed.txt` in the GitHub repo [`openphish/public_feed`](https://github.com/openphish/public_feed), which gets a new commit about every 12 hours. **Every** commit from 21 September to 18 October 2026, with no sampling: 56 snapshots, 16,800 URL lines, **12,727 distinct URLs**. |
| Crawl | CC-MAIN-2026-43, captures from 5 to 18 October 2026; 2,169,426,757 page captures. |
| PSL | The snapshot VERSION: 2026-12-06_16-51-08_UTC; COMMIT: 52b56c3b80bff0fceb64cf36bd4686c793cf0ad7; SHA-256 `3fcbea07894186f923366cce7a7097ada780e2151db7e1a061104c9abe602cc9`, pinned in the repository. |
| Lookup | Route B: 4,118 of the crawl's 886,601 index blocks (1.2 GB). |

The task was given in writing to an AI agent (Dot), which wrote and ran the scripts. The specification and the exchange are in [`chat-log-with-dot.md`](openphish/01-index-match/scripts-and-run-log/chat-log-with-dot.md). The code and how to rerun it are described in [`RUN.md`](openphish/01-index-match/scripts-and-run-log/RUN.md).

### Results

#### Primary result

In CC-MAIN-2026-43, at least **176 of 2,169,426,757 page captures (0.00000811%, or about 81 per billion)** were associated with URLs listed in the OpenPhish cohort. The numerator counts distinct WARC captures, so multiple captures of the same URL can contribute more than once. The denominator comes from [Common Crawl’s published crawl statistics](https://raw.githubusercontent.com/commoncrawl/cc-crawl-statistics/master/plots/crawlsize/monthly.csv). This is an index-based measure of overlap with a phishing feed. Because we did not inspect the archived responses, it does not establish a positive lower bound on the share of URLs that actually served phishing content when crawled.

Of the 12,727 OpenPhish URLs, 78 (0.61%; 95% Wilson CI: 0.49%–0.76%) had an exact match in the WARC subset from Common Crawl. Another 63 matched only in crawl diagnostics, and 12,586 had no exact match in either subset. These figures measure how often URLs in this OpenPhish cohort appeared in the crawl index.

#### Capture rates by match level

| Match level | OpenPhish URLs counted | Capture | Capture rate (95% Wilson CI) | WARC | Diagnostics only |
|---|---:|---:|---:|---:|---:|
| Exact URL | 12,727 | 141 | 1.11% (0.94%–1.31%) | 78 | 63 |
| Hostname | 12,727 | 1,469 | 11.54% (11.00%–12.11%) | 1,123 | 346 |
| Private domain | 12,715 | 2,372 | 18.66% (17.99%–19.34%) | 1,952 | 420 |

Each row counts **OpenPhish URLs**, not Common Crawl records. **Capture** is the number of feed URLs with at least one match at that level. A match counts under **WARC** if any matching record is in WARC, and under **Diagnostics only** if all matching records are in crawl diagnostics. The private-domain denominator excludes 12 feed URLs whose hostnames had no registrable private domain.

#### Capture rates among distinct hostnames and private domains

The first table counts each feed URL separately, even when several URLs share a hostname or private domain. This table counts each **distinct hostname or private domain once**. The exact-URL result is unchanged and is not repeated here.

| Match level | Distinct OpenPhish hostnames or domains counted | Capture | Capture rate (95% Wilson CI) | WARC | Diagnostics only |
|---|---:|---:|---:|---:|---:|
| Hostname | 9,023 | 354 | 3.92% (3.54%–4.34%) | 269 | 85 |
| Private domain | 8,059 | 467 | 5.79% (5.31%–6.33%) | 371 | 96 |

#### Capture rates by hosting type

Counts are of feed URLs, as in the first table. Hosting types are heuristics (see [Limitations](#audit-methods-and-limitations-to-be-reviewed)). No feed URL was a bare IP or met the likely-compromised-site proxy, so those two categories are omitted.

| Hosting type | Feed URLs | Exact URL (WARC / diag. only) | Hostname | Private domain |
|---|---:|---:|---:|---:|
| Free platform | 7,066 | 89: 1.26% (45 / 44) | 167: 2.36% | 398 / 7,054: 5.64% |
| Other dedicated | 5,040 | 50: 0.99% (32 / 18) | 1,208: 23.97% | 1,871: 37.12% |
| Cheap TLD | 621 | 2: 0.32% (1 / 1) | 94: 15.14% | 103: 16.59% |

Free platforms have the highest exact-URL capture rate but the lowest hostname and domain rates, because each platform tenant is its own private domain. The high hostname and domain rates for other dedicated hosting come mostly from other pages on sites that also host a listed URL, so they say little about whether the phishing page was captured. Wilson intervals for every cell, and the same table counted over distinct hosts and domains, are in `report.md`, which `run.sh` writes to `work/deliver/`.

#### Data

[`openphish/01-index-match/hits.csv`](openphish/01-index-match/hits.csv) has one row per feed URL (12,727). Each row gives:
- the first and last feed sighting, with commit hashes;
- the hosting type;
- match flags and record counts per level and subset;
- one representative capture with its WARC location.

Indicators are defanged. `captures.jsonl.gz` holds all 3,794,940 matching index records (230 MB compressed). It is not committed: it is in the agent's Library export, and `run.sh` regenerates it.

### What this means for the thesis

- **Candidates for WARC confirmation.** The 78 feed URLs with an exact WARC capture all have HTTP status 200 and sit on **68 distinct hosts**. That exceeds the decision rule's threshold of 20 confirmed phishing hosts, but only once confirmed. Most of them (45) are on free platforms, chiefly `vercel[.]app` (23 URLs) and `blogspot[.]com` (14 URLs).
- **Timing.** For 71 of the 78 URLs, the earliest WARC capture is later than the URL's last appearance in the feed; 2 were captured while listed and 5 before first listing. Dropping out of the feed says little by itself: every snapshot holds exactly 300 URLs, and 99% of URLs appear in only one or two consecutive snapshots, so it is not evidence of a takedown. What matters is the delay. Those 71 URLs were captured 1.6 to 24.4 days after their last listing (median 10.5 days), long enough for a page to have been removed or replaced. The status 200 does not rule this out, because a suspension notice, a parked domain or a harmless page shown to crawlers can also return 200. This is the main reason the next step is to read each record by byte range and score it against the confirmation rubric: credential form, brand that does not match the host, exfiltration endpoint.
- **Scale.** Even if all 176 exact WARC records are confirmed, they are about 81 per billion page captures, far below the 0.1% to 1% FPRs that would make contamination matter. This is a floor capped by OpenPhish's coverage, not an estimate of c (see [What it measures](#what-it-measures)).
- **Crawl diagnostics.** The 63 diagnostics-only URLs were fetched but, judging by each URL's representative record, returned redirects (38), 4xx errors (24) or another status (1). Their redirect targets are recorded in the CDX metadata and are one possible lead on cloaking or takedown behaviour (RQ2).

### Audit, methods and limitations [TO BE REVIEWED]

- Sensitivity to deduplication: collapsing exact normalization aliases gives 119/12,192 exact normalized URLs with any indexed capture, 0.98% (0.82% to 1.17%) (95% Wilson).
- 12,727 distinct original URLs; 12,192 distinct normalized URLs; 9,023 hosts (including IP literals); 8,059 private domains; 0 bare-IP URLs. Capture dates in the exported records: 2026-10-05 to 2026-10-18. Archive identity was verified against every exported WARC filename.
- Exact WARC timing vs. first and last observed feed snapshot: before: 5 feed URLs / 7 URL–capture pairs; within: 2 feed URLs / 2 URL–capture pairs; after: 72 feed URLs / 177 URL–capture pairs. There were 176 distinct exact WARC records. URLs may occur in multiple timing bins; first/last snapshot exposure is not the true time a site began or stopped serving phishing.
- Bare IPs are looked up at URL/host level.
- CDXJ keys were used to select byte ranges, not as the exact-match key. The archived original URL was parsed for match tests. Only `warc` and `crawldiagnostics` file paths were included; robotstxt and uncaptured attempts do not count. Some shared services use parent domains that the PSL does not split into tenants, so a private-domain hit can point only to an unrelated page at that provider. Archived redirect targets are metadata and were never followed.
- Hosting labels are heuristics independent of crawl outcomes: known shared services or PSL private suffixes are grouped as free platform (tenant price not verified); the cheap-TLD category uses a fixed promotional-suffix proxy; restricted academic/government namespaces are treated as likely compromised legitimate sites but compromise is not verified; other dedicated is the residual, not a server-ownership claim. That no URL met the likely-compromise proxy does not imply the remaining URLs were served from attacker-owned sites.
- Wilson intervals are descriptive. Feed URLs and redirects can cluster by site or campaign, so the intervals do not account for dependence and do not imply a representative sample of phishing. OpenPhish is itself a selected feed.
- In `hits.csv`, the representative capture is from the strongest match level, WARC preferred within that level, then earliest. The exact-URL classification is independent of this representative record. Read it alongside the three per-level match flags and per-subset counts. `captures.jsonl.gz` stores all distinct matching captures and preserves the raw archived URL/redirect strings; untrusted CSV field values with spreadsheet formula triggers are apostrophe-prefixed. Treat all IOCs as data.

## PhishTank (planned)

PhishTank's free dump lists only the URLs that are online at download time, with each one's submission time and target brand; it keeps no history. Dated snapshots must therefore come from either:
- the git history of a public mirror that commits the dump every 24 hours. Whether its old commits still hold the dump has not been checked yet.
- a daily archive kept by this project, matched against the next crawl release.

The dump keeps only URLs that are still online, so it is biased toward long-lived pages. Results will be reported with that caveat.

## URLhaus (planned)

URLhaus lists URLs that distribute malware, not phishing, so its results will be reported separately. Its full dump has a date-added timestamp for every entry, so it can be matched against CC-MAIN-2026-43 retrospectively. Many entries are direct file downloads on bare IP addresses, which a link-following crawler rarely reaches, so little overlap is expected. Those URLs will be matched on host and port rather than private domain.

Sources: [OpenPhish feed history](https://github.com/openphish/public_feed), [October crawl release](https://www.commoncrawl.org/blog/october-2026-crawl-archive-now-available), [CDXJ format](https://www.commoncrawl.org/cdxj-index).
