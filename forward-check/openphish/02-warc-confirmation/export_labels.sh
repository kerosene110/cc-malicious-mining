#!/usr/bin/env bash
# Export the human labels from Label Studio as JSON, outside the repo.
#   bash export_labels.sh [PROJECT_ID]     default PROJECT_ID: 1
# Needs LS_URL and LS_TOKEN (a personal access token); see human-labelling-setup.md.
# Writes ~/label-exports/human-labels-<UTC time>.json and prints its task counts and SHA-256,
# then puts the same export, encrypted, in human-labels/batch-001.zip for committing.
# The export holds snippets from unredacted pages: only the encrypted zip goes in the repo.
set -euo pipefail
project=${1:-1}
[[ $project =~ ^[0-9]+$ ]] || { echo "usage: bash export_labels.sh [PROJECT_ID]"; exit 1; }
: "${LS_URL:?set LS_URL, for example http://localhost:8080}" "${LS_TOKEN:?set LS_TOKEN, the Label Studio personal access token}"
[[ $LS_TOKEN =~ ^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$ ]] \
  || { echo "LS_TOKEN is not a personal access token: copy one from Account & Settings"; exit 1; }
access=$(jq -n --arg r "$LS_TOKEN" '{refresh:$r}' \
  | curl -sSf -X POST -H 'Content-Type: application/json' --data @- "$LS_URL/api/token/refresh" | jq -er .access) \
  || { echo "Label Studio rejected LS_TOKEN: it may be revoked or expired"; exit 1; }
mkdir -p ~/label-exports; chmod 700 ~/label-exports
f=~/label-exports/human-labels-$(date -u +%Y%m%dT%H%M%SZ).json
curl -sSf -H "Authorization: Bearer $access" -o "$f.part" \
  "$LS_URL/api/projects/$project/export?exportType=JSON&download_all_tasks=true"
jq -e 'type=="array"' "$f.part" >/dev/null || { echo "the export is not a JSON list of tasks"; rm -f "$f.part"; exit 1; }
mv "$f.part" "$f"; chmod 400 "$f"
echo "tasks: $(jq length "$f"), labelled: $(jq '[.[]|select(any(.annotations[]?; .was_cancelled|not))]|length' "$f")"
sha256sum "$f"
# The copy for the repo: AES-256 zip, password "infected", as for ai-labels/batch-001.zip.
# It replaces the previous one; git history keeps every committed version.
HERE=$(cd "$(dirname "$0")" && pwd); zip=$HERE/human-labels/batch-001.zip
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
cp "$f" "$tmp/human-labels.json"
(cd "$tmp" && 7z a -tzip -mem=AES256 -mx=9 -pinfected -bso0 -bsp0 out.zip human-labels.json)
7z t -pinfected -bso0 -bsp0 "$tmp/out.zip"
mkdir -p "$HERE/human-labels"; mv "$tmp/out.zip" "$zip"
sha256sum "$zip"
echo "commit it: git add human-labels/batch-001.zip"
