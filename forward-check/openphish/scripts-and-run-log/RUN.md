# Reproduce the OpenPhish / Common Crawl match

Python 3.12 standard library only. Run in an empty working directory with the bundled scripts and pinned `public_suffix_list.dat`. Outputs are written to `deliver/`. Allow at least 4 GB of storage for the cluster index, byte-range blocks and results. The HTTP-only route has no Athena queries, billing or credentials.

## Command sequence

```sh
python fetch_feed.py
python match.py --plan-only
python match.py --workers 24 > ranges.log 2>&1 &
python prefetch.py > prefetch.log 2>&1 &
python scan_stream.py > stream.log 2>&1 &
```

These three workers populated or consumed the same range cache. The workers were stopped after CloudFront returned HTTP 403. The subsequent bounded-memory scan processes cached blocks without contacting the archive, and a resumed download requests only missing byte ranges. See the bundled logs for which processes ran to completion.

```sh
python scan_cached.py > cached-first.log 2>&1
# After cooling down, make one missing-range probe before starting a
# low-rate resume. A 403/429 stops the process immediately.
python resume_ranges.py > resume.log 2>&1
```

For incomplete results: `bash package.sh partial`. For full results after every selected range is available: `python scan_cached.py > cached-full.log 2>&1`, then `bash package.sh`. The latter runs `report_results.py` and `validate.py`, and bundles scripts and run logs. The archived records export is separate from the scripts ZIP. The full report is never written when range coverage is incomplete.

The same bundle includes `commits.json`, the exact selected feed snapshot manifest with counts. The GitHub commits request was paginated; a separate repo-wide commit check returned exactly the same SHA set. The raw feed snapshots are fetched by SHA. The crawl identifier is pinned; the PSL snapshot is provided because it changes over time. Do not refresh it if reproducing this exact run. The downloaded cluster index is reusable; its checksum and size are recorded in `input-checksums.txt`. Existing range-cache files are expected to contain original bytes for this crawl and are checked for length. No WARC bodies are needed for the match as requested. Query parameters and redirect targets in the archive can contain untrusted strings; do not open them.

## HTTP probes and cross-checks used in this run

The planner and matcher construct the individual byte-range queries programmatically. Aside from the two command lines for selecting and fetching those ranges, these were the manually checked inputs and tests:

```sh
curl -fLsS --max-time 120 -D commits.json.headers 'https://api.github.com/repos/openphish/public_feed/commits?path=feed.txt&since=2026-09-21T00:00:00Z&until=2026-10-18T23:59:59Z&per_page=100' -o commits.json
curl -fLsS --max-time 120 -D cluster.idx.headers 'https://data.commoncrawl.org/cc-index/collections/CC-MAIN-2026-43/indexes/cluster.idx' -o cluster.idx
curl -fLsS --max-time 180 'https://publicsuffix.org/list/public_suffix_list.dat' -o public_suffix_list.dat
curl -fLsS --max-time 180 --range 0-250266 -D range.headers 'https://data.commoncrawl.org/cc-index/collections/CC-MAIN-2026-43/indexes/cdx-00000.gz' -o test.gz
curl -fLsS --max-time 60 'https://api.github.com/repos/openphish/public_feed/commits?since=2026-09-21T00:00:00Z&until=2026-10-18T23:59:59Z&per_page=100' -D all_commits.headers -o all_commits.json
```

The pilot produced HTTP 206 with a matching Content-Range and demonstrated that the CDXJ index contains crawldiagnostics records and redirect targets. All subsequent requests for CDX shard data required a verified 206 response. No full CDX shard was downloaded.

After the first offline checkpoint and the resumed HTTP scan, the user asked to stop. All HTTP workers were stopped, then only the already saved ranges were reprocessed using `python scan_cached.py > cached-first.log 2>&1` and packaged with `bash package.sh partial`. The report checks crawl identity from the WARC filenames, not just the requested name.

The user then clarified that only fetching the actual page responses should stop, not the CDX index lookup. No page responses had been fetched at any stage. The final job resumed the outstanding index ranges from the saved cache:

```sh
cp resume.log resume-first.log
python resume_ranges.py > resume.log 2>&1
python scan_cached.py > cached-full.log 2>&1
bash package.sh
```

The `resume_ranges.py` command reads only the Common Crawl `cdx-*.gz` objects listed in `cluster.idx`. The WARC filenames, offsets, response status and redirect targets in the exports come from CDX metadata; no WARC payloads were retrieved, listed URLs requested, or redirects followed.

The first low-rate continuation was checkpointed in `resume-second.log`; `resume_ranges_initial.py` is the exact version used for that run. It was then restarted from the remaining cache using `resume_ranges.py` with more waiting workers but the same shared minimum inter-request interval and the same stop-on-403/429 behavior.
