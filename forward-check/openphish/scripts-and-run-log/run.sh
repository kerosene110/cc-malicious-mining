#!/usr/bin/env bash
# Reproduce the OpenPhish / Common Crawl forward check from scratch.
#
#   bash run.sh [WORKDIR]      default WORKDIR: ./work next to this script (git-ignored)
#
# Needs Python 3.12 (standard library only) and about 4 GB of disk. Every step
# can be rerun: downloads and parsed blocks are cached in WORKDIR. If Common
# Crawl answers 403/429, step 3 stops; wait a while and run this script again.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${1:-"$HERE/work"}
mkdir -p "$WORK"
cd "$WORK"

python3 "$HERE/01_fetch_feed.py"       # feed/: the 56 pinned feed snapshots
python3 "$HERE/02_plan.py"             # cluster.idx; prints the 4,118 blocks to read
python3 "$HERE/03_download_blocks.py"  # blocks/: the selected index blocks
python3 "$HERE/04_scan_cached.py"      # range_records.jsonl.gz: records matching the feed
python3 "$HERE/05_report_results.py"   # deliver/: hits.csv, report.md, captures.jsonl.gz
python3 "$HERE/06_validate.py"         # cross-checks deliver/ against the records

# Compare with the committed results.
for pair in "deliver/hits.csv:$HERE/../hits.csv"; do
  new=${pair%%:*}; old=${pair#*:}
  if cmp -s "$new" "$old"; then echo "OK: $new is identical to the committed $(basename "$old")"
  else echo "DIFFERS: $new and $old"; fi
done
if git -C "$HERE" show openphish-as-run:forward-check/openphish/report.md > report.as-run.md 2>/dev/null; then
  if cmp -s deliver/report.md report.as-run.md; then echo "OK: deliver/report.md is identical to the as-run report.md"
  else echo "DIFFERS: deliver/report.md and the as-run report.md"; fi
fi
