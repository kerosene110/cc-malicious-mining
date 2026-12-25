#!/usr/bin/env bash
# Open one captured page for labelling by hand: read-only, in Vim.
#   bash review.sh TASK_ID      needs LS_URL and LS_TOKEN; see human-labelling-setup.md
# Reads the task's page hash from Label Studio, extracts that .capture file from the
# encrypted zip into ~/review-cache (unencrypted, outside the repo) and checks its SHA-256.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
[[ ${1:-} =~ ^[0-9]+$ ]] || { echo "usage: bash review.sh TASK_ID"; exit 1; }
: "${LS_URL:?set LS_URL, for example http://localhost:8080}" "${LS_TOKEN:?set LS_TOKEN, the Label Studio API token}"
task=$(curl -sSf -H "Authorization: Token $LS_TOKEN" "$LS_URL/api/tasks/$1")
sha=$(jq -r .data.capture_sha256 <<<"$task"); archive=$(jq -r .data.capture_archive <<<"$task")
[[ $sha =~ ^[0-9a-f]{64}$ && $archive =~ ^captures/batch-[0-9]{3}\.zip$ ]] || { echo "task $1 has no valid page hash or archive name"; exit 1; }
mkdir -p ~/review-cache; f=~/review-cache/$sha.capture
if [ ! -f "$f" ]; then
  7z e -pinfected -so -bsp0 "$HERE/$archive" "$sha.capture" > "$f.part"
  mv "$f.part" "$f"
fi
echo "$sha  $f" | sha256sum -c --quiet
chmod 444 "$f"
exec vim -R -n "$f"
