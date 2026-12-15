# OpenPhish forward check: the code

How to rerun the OpenPhish / Common Crawl match, and how the original run went. The task, the results and how Common Crawl's index is read are in [`forward-check/README.md`](../../README.md). The scripts use the Python 3.12 standard library only.

## Reproduce the results

```sh
bash run.sh            # works in ./work, which git ignores; about 4 GB of disk
```

`run.sh` runs the six steps below in order. At the end it compares the reproduced `hits.csv` with the committed one, and the reproduced `report.md` with the one in the tagged as-run version. Every step can be rerun: downloads and parsed blocks are cached in `work/`. If Common Crawl answers HTTP 403 or 429, step 3 stops; wait a while and run `run.sh` again.

| Step | Script | What it does | Writes (in `work/`) |
|---|---|---|---|
| 1 | `01_fetch_feed.py` | Downloads the 56 OpenPhish `feed.txt` snapshots by the commit hashes pinned in `commits.json`, and checks each one's URL count. | `feed/<sha>.txt`, `feed/commits.json` |
| 2 | `02_plan.py` | Downloads the crawl's `cluster.idx` and checks it against the pinned SHA-256. Builds the feed table: distinct URLs, first and last sighting, normalised URL, host, private domain and hosting type. Then binary-searches `cluster.idx` for the index blocks that can contain each feed domain. | `cluster.idx`. Prints `56 commits, 12727 URLs, 4118/886601 index blocks, 1211.4 MB` |
| 3 | `03_download_blocks.py` | Downloads the selected blocks of Common Crawl's URL index (index metadata only, no page bodies; see [Reading the Common Crawl index](../../README.md#reading-the-common-crawl-index-what-is-downloaded)) by HTTP byte range, merging adjacent blocks into ranges of up to 4 MB. One probe request goes first; then 9 workers share a minimum gap of 0.42 s between requests. Any 403 or 429 stops everything. | `blocks/` |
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

**Tested on 15 December 2026.** Steps 1 and 2 were rerun from scratch. They gave 56 snapshots and 16,800 URL lines, both checksums matched, and the plan selected the same 4,118 of 886,601 blocks (1,211.4 MB). Steps 3 to 6 have not yet been rerun.

## How these scripts relate to the original run

The original run was done by an AI agent (Dot) from the task in [`chat-log-with-dot.md`](chat-log-with-dot.md). Its scripts and outputs, exactly as delivered, are in commit `b94723f`, tagged **`openphish-as-run`**:

```sh
git show openphish-as-run --stat                     # list the files
git worktree add ../as-run openphish-as-run         # a separate copy, leaves this one untouched
```

The agent's run was interrupted twice, so it used ten scripts. On 15 December 2026 they were reduced to the six above. The matching logic was not changed.

| As run (tag `openphish-as-run`) | Now | Change |
|---|---|---|
| `fetch_feed.py` | `01_fetch_feed.py` | Downloads the pinned commit list instead of re-querying the GitHub API, and checks its checksum |
| `match.py --plan-only` | `02_plan.py` + `common.py` | Shared functions moved to `common.py` unchanged; uses the pinned PSL and checks `cluster.idx` |
| `match.py` (full run), `prefetch.py`, `resume_ranges_initial.py`, `resume_ranges.py` | `03_download_blocks.py` | Four downloaders became one: `resume_ranges.py`, plus creating `blocks/` |
| `scan_stream.py` | (removed) | Its output was overwritten by `scan_cached.py` |
| `scan_cached.py` | `04_scan_cached.py` | Stops on missing blocks instead of writing partial results |
| `report_results.py` | `05_report_results.py` | Partial-report mode removed; the plan line in `report.md` is computed instead of read from `cached-full.log` |
| `validate.py` | `06_validate.py` | Partial mode and the `all_commits.json` check removed |
| `package.sh` | `run.sh` | Runs the whole pipeline; no longer copies logs into a zip |

### The order of the original run

Reconstructed from the agent's own notes (`RUN.md` in the tag) and the chat log. The run logs are not in this repository. `package.sh` put them in `scripts-and-run-log.zip`, but only part of that zip was committed.

| # | Command (as-run names) | Log | Result |
|---|---|---|---|
| 1 | `python fetch_feed.py` | | 56 snapshots, 16,800 URL lines |
| 2 | `python match.py --plan-only` | | 12,727 distinct URLs; 4,118 index blocks (1,211.4 MB) selected |
| 3 | `match.py --workers 24`, `prefetch.py` and `scan_stream.py`, all at once | `ranges.log`, `prefetch.log`, `stream.log` | Filled part of `blocks/`. All three stopped after the archive (CloudFront) returned HTTP 403. |
| 4 | `python scan_cached.py` | `cached-first.log` | First offline checkpoint |
| 5 | `resume_ranges_initial.py`, after a cool-down | `resume.log` | More blocks downloaded |
| 6 | The author asked the agent to stop. It stopped all downloads, re-ran `scan_cached.py` and ran `bash package.sh partial`. | | Partial report: 2,616 of 4,118 blocks, 2,667,019 records |
| 7 | The author clarified that only fetching page responses was off limits. The agent resumed with `resume_ranges_initial.py`, then `resume_ranges.py` with more workers. | `resume-first.log`, `resume-second.log`, `resume.log` | 3,626 blocks, then all 4,118 |
| 8 | `python scan_cached.py` | `cached-full.log` | All blocks read; no incomplete feed URLs |
| 9 | `bash package.sh` (runs `report_results.py` and `validate.py`) | `deliver-report.log`, `validate.log` | 3,794,940 distinct matching records; `hits.csv`, `report.md` |

The agent's notes don't say clearly which resume log belongs to which run. It makes no difference to the results: any script that downloaded a block wrote the same bytes into the same cache.


The agent's own run notes, including the manual `curl` probes it used to check the inputs, are kept in the tag:

```sh
git show openphish-as-run:forward-check/openphish/scripts-and-run-log/RUN.md
```
