# OpenPhish forward check: the code

How to rerun the OpenPhish / Common Crawl match. The task, the results and how Common Crawl's index is read are in [`forward-check/README.md`](../../../README.md). The scripts use the Python 3.12 standard library only.

## Reproduce the results

```sh
bash run.sh            # works in ./work, which git ignores; about 4 GB of disk
```

`run.sh` runs the six steps below in order. At the end it compares the reproduced `hits.csv` with the committed one. Every step can be rerun: downloads and parsed blocks are cached in `work/`. If Common Crawl answers HTTP 403 or 429, step 3 stops; wait a while and run `run.sh` again.

| Step | Script | What it does | Writes (in `work/`) |
|---|---|---|---|
| 1 | `01_fetch_feed.py` | Downloads the 56 OpenPhish `feed.txt` snapshots by the commit hashes pinned in `commits.json`, and checks each one's URL count. | `feed/<sha>.txt`, `feed/commits.json` |
| 2 | `02_plan.py` | Downloads the crawl's `cluster.idx` and checks it against the pinned SHA-256. Builds the feed table: distinct URLs, first and last sighting, normalised URL, host, private domain and hosting type. Then binary-searches `cluster.idx` for the index blocks that can contain each feed domain. | `cluster.idx`. Prints `56 commits, 12727 URLs, 4118/886601 index blocks, 1211.4 MB` |
| 3 | `03_download_blocks.py` | Downloads the selected blocks of Common Crawl's URL index (index metadata only, no page bodies; see [Reading the Common Crawl index](../../../README.md#reading-the-common-crawl-index-what-is-downloaded)) by HTTP byte range, merging adjacent blocks into ranges of up to 4 MB. One probe request goes first; then 9 workers share a minimum gap of 0.42 s between requests. Any 403 or 429 stops everything. | `blocks/` |
| 4 | `04_scan_cached.py` | Offline: reads every block and keeps the records whose host, private domain or IP occurs in the feed. Stops if any block is missing. | `parsed_blocks/`, `range_records.jsonl.gz` |
| 5 | `05_report_results.py` | Removes duplicate records and decides each feed URL's matches (exact URL, host name, private domain) in each subset (`warc`, `crawldiagnostics`). Computes rates with Wilson intervals, the hosting-type breakdown and the capture timing. | `deliver/hits.csv`, `deliver/report.md`, `deliver/captures.jsonl.gz` |
| 6 | `06_validate.py` | Checks the PSL on known cases, the block coverage and the capture dates. Re-derives every per-URL count in `hits.csv` from `captures.jsonl.gz`. | nothing; stops on any failure |

`common.py` is not a step. It holds the code the steps share: URL normalisation (`parse`), the Public Suffix List (`SuffixList`), hosting types (`classify`), feed loading (`snapshots`), block planning (`plan`), record filtering (`extract`) and checksum checks.

**Pinned inputs.**

| File | What it pins |
|---|---|
| `commits.json` | The 56 feed commits and their URL counts |
| `public_suffix_list.dat` | The PSL snapshot, version 2026-12-06 |
| `input-checksums.txt` | SHA-256 of `cluster.idx`, the PSL and `commits.json` |

Don't refresh these when reproducing: a newer PSL would split domains differently.

**Tested on 23 December 2026** (Python 3.14.2, GitHub Codespace). All six steps were rerun from scratch, with the feed snapshots, `cluster.idx` and index blocks downloaded again. The run read all 4,118 selected index blocks and found 3,794,940 distinct matching records. Step 6 passed, and the reproduced `hits.csv` is byte-identical to the committed one.

**Keep `work/` until WARC confirmation is done.** Git ignores it (about 2 GB), so it exists only on the machine that ran the pipeline. `work/deliver/captures.jsonl.gz` has the WARC locations of all 176 exact captures, with raw (not defanged) URLs; `hits.csv` has only one representative capture per feed URL. If `work/` is lost, `run.sh` regenerates it.

## Where the code came from

An AI agent (Dot) wrote and ran the first version from the task in [`chat-log-with-dot.md`](chat-log-with-dot.md), and the committed `hits.csv` comes from that run. On 15 December 2026 the scripts were reduced to the six above, without changing the matching logic. On 23 December 2026 the defanging of `hits.csv` was added to step 5 and its format cleaned up (`hxxps://` instead of `hxxps//`, WARC filenames no longer defanged); no result changed.
