#!/usr/bin/env bash
# Open one captured page for labelling by hand: read-only, in Vim.
#   bash review.sh TASK_ID      needs LS_URL and LS_TOKEN (a personal access token);
#                               see human-labelling-setup.md
# Reads the task's page hash from Label Studio, extracts that .capture file from the
# encrypted zip into ~/review-cache (unencrypted, outside the repo) and checks its SHA-256.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
[[ ${1:-} =~ ^[0-9]+$ ]] || { echo "usage: bash review.sh TASK_ID"; exit 1; }
: "${LS_URL:?set LS_URL, for example http://localhost:8080}" "${LS_TOKEN:?set LS_TOKEN, the Label Studio API token}"
# LS_TOKEN is a personal access token (a JWT: three dot-separated parts). It is exchanged
# for a short-lived access token, which is sent as a Bearer token.
[[ $LS_TOKEN =~ ^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$ ]] \
  || { echo "LS_TOKEN is not a personal access token: copy one from Account & Settings"; exit 1; }
access=$(jq -n --arg r "$LS_TOKEN" '{refresh:$r}' \
  | curl -sSf -X POST -H 'Content-Type: application/json' --data @- "$LS_URL/api/token/refresh" | jq -er .access) \
  || { echo "Label Studio rejected LS_TOKEN: it may be revoked or expired"; exit 1; }
task=$(curl -sSf -H "Authorization: Bearer $access" "$LS_URL/api/tasks/$1")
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
