#!/usr/bin/env bash
# Build the folder uploaded to the cloud session: a new git repo with no remote,
# holding only the task, the codebook, the scripts and hits.csv.
#   bash prepare_upload.sh [FOLDER]      default FOLDER: /tmp/warc-cloud
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${1:-/tmp/warc-cloud}
[ ! -e "$OUT" ] || { echo "$OUT exists; remove it first"; exit 1; }
mkdir -p "$OUT/01-index-match" "$OUT/02-warc-confirmation"
cp "$HERE/../01-index-match/hits.csv" "$OUT/01-index-match/"
cp "$HERE"/{CLOUD-TASK-FOR-AGENT.md,codebook.md,label.schema.json,captured_pages.py,ai_labels.py} "$OUT/02-warc-confirmation/"
cd "$OUT"
git init -q -b main
git add -A
git -c user.name=warc -c user.email=warc@localhost -c commit.gpgsign=false commit -qm "Input for the cloud session"
echo "ready: $OUT ($(git ls-files | wc -l) files, $(git remote | wc -l) remotes)"
