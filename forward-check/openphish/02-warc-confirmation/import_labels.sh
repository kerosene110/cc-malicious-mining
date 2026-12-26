#!/usr/bin/env bash
# Restore the human labels into an empty Label Studio project, on a new machine.
#   bash import_labels.sh PROJECT_ID
# Needs LS_URL and LS_TOKEN (a personal access token); see human-labelling-setup.md, section 7.
# Reads human-labels/batch-001.zip, the committed export made by export_labels.sh, and imports
# all its tasks with their submitted annotations. Label Studio gives them new task IDs.
# The plain export is unpacked only into a temporary folder, which is removed afterwards.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); zip=$HERE/human-labels/batch-001.zip
[[ ${1:-} =~ ^[0-9]+$ ]] || { echo "usage: bash import_labels.sh PROJECT_ID"; exit 1; }
project=$1
: "${LS_URL:?set LS_URL, for example http://localhost:8080}" "${LS_TOKEN:?set LS_TOKEN, the Label Studio personal access token}"
[[ $LS_TOKEN =~ ^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$ ]] \
  || { echo "LS_TOKEN is not a personal access token: copy one from Account & Settings"; exit 1; }
[ -f "$zip" ] || { echo "$zip is missing"; exit 1; }
access=$(jq -n --arg r "$LS_TOKEN" '{refresh:$r}' \
  | curl -sSf -X POST -H 'Content-Type: application/json' --data @- "$LS_URL/api/token/refresh" | jq -er .access) \
  || { echo "Label Studio rejected LS_TOKEN: it may be revoked or expired"; exit 1; }
n=$(curl -sSf -H "Authorization: Bearer $access" "$LS_URL/api/projects/$project" | jq -er .task_number)
[ "$n" = 0 ] || { echo "project $project already has $n tasks: create a new, empty project"; exit 1; }
tmp=$(mktemp -d); chmod 700 "$tmp"; trap 'rm -rf "$tmp"' EXIT
7z e -pinfected -so -bsp0 "$zip" human-labels.json > "$tmp/export.json"
# Keep the task data and the answers; drop what Label Studio assigns itself, such as task IDs
# and completed_by, a user ID that does not exist in a new instance and makes the import fail.
jq '[.[]|{data, annotations:[.annotations[]|select(.was_cancelled|not)|{result, lead_time, created_at, updated_at}]}]' \
  "$tmp/export.json" > "$tmp/restore.json"
echo "in the zip: $(jq length "$tmp/restore.json") tasks, $(jq '[.[].annotations[]]|length' "$tmp/restore.json") annotations"
curl -sSf -X POST -H "Authorization: Bearer $access" -F "file=@$tmp/restore.json" \
  "$LS_URL/api/projects/$project/import?commit_to_project=true" | jq -r '"imported: \(.task_count) tasks, \(.annotation_count) annotations"'
