#!/usr/bin/env bash
set -euo pipefail
mode="${1:-}"
dir=deliver
opts=()
if [ "$mode" = partial ]; then dir=deliver_partial; opts=(--partial); fi
python report_results.py "${opts[@]}" > "$dir-report.log" 2>&1 || { cat "$dir-report.log"; exit 1; }
python validate.py "${opts[@]}" > "$dir/validate.log" 2>&1 || { cat "$dir/validate.log"; exit 1; }
cp fetch_feed.py match.py scan_stream.py prefetch.py resume_ranges.py resume_ranges_initial.py scan_cached.py report_results.py validate.py package.sh RUN.md public_suffix_list.dat input-checksums.txt feed/commits.json ranges.log stream.log prefetch.log cached-first.log "$dir/"
for f in cached-full.log resume-first.log resume-second.log resume.log; do if [ -f "$f" ]; then cp "$f" "$dir/"; fi; done
(
 cd "$dir"
 python - <<'PY'
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
skip={'hits.csv','report.md','captures.jsonl.gz','hits_partial.csv','report_partial.md','captures_partial.jsonl.gz','scripts-and-run-log.zip'}
with ZipFile('scripts-and-run-log.zip','w',compression=ZIP_DEFLATED) as z:
    for p in sorted(Path('.').iterdir()):
        if p.is_file() and p.name not in skip: z.write(p)
with ZipFile('scripts-and-run-log.zip') as z: assert z.testzip() is None
PY
 ls -lh hits.csv report.md captures.jsonl.gz scripts-and-run-log.zip
 cat validate.log
)
cat "$dir-report.log"
