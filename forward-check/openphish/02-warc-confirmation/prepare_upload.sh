#!/usr/bin/env bash
# Build the folder uploaded to the cloud session: a new git repo with no remote,
# holding only the task, the codebook, the scripts and hits.csv.
#   bash prepare_upload.sh [FOLDER]      default FOLDER: /tmp/warc-cloud
# Refuses, and writes nothing, if the codebook and label.schema.json disagree or if any
# uploaded file differs from the last commit. Prints the commit to put in the log.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${1:-/tmp/warc-cloud}
FILES=(CLOUD-TASK-FOR-AGENT.md codebook.md label.schema.json captured_pages.py ai_labels.py)
[ ! -e "$OUT" ] || { echo "$OUT exists; remove it first"; exit 1; }

# 1. Codebook and schema agree: loading ai_labels.py runs its own check (codes and version).
python3 -I -c 'import importlib.util as u,sys; s=u.spec_from_file_location("ai_labels",sys.argv[1]); s.loader.exec_module(u.module_from_spec(s))' "$HERE/ai_labels.py" \
  || { echo "stopped: fix codebook.md or label.schema.json first; nothing was written"; exit 1; }

# 2. Frozen means committed: every uploaded file must match HEAD.
DIRTY=$(git -C "$HERE" status --porcelain -- "${FILES[@]}" ../01-index-match/hits.csv)
[ -z "$DIRTY" ] || { echo "stopped: uncommitted changes; commit them first, nothing was written:"; echo "$DIRTY"; exit 1; }
COMMIT=$(git -C "$HERE" rev-parse --short HEAD)
VERSION=$(sed -n 's/^\*\*Version \([0-9.]*\)\*\*.*/\1/p' "$HERE/codebook.md")

mkdir -p "$OUT/01-index-match" "$OUT/02-warc-confirmation"
cp "$HERE/../01-index-match/hits.csv" "$OUT/01-index-match/"
for f in "${FILES[@]}"; do cp "$HERE/$f" "$OUT/02-warc-confirmation/"; done
cd "$OUT"
git init -q -b main
git add -A
git -c user.name=warc -c user.email=warc@localhost -c commit.gpgsign=false commit -qm "Input for the cloud session (source commit $COMMIT, codebook $VERSION)"
echo "ready: $OUT ($(git ls-files | wc -l) files, $(git remote | wc -l) remotes)"
echo "for the step 2 log: codebook version $VERSION, commit $COMMIT"
