# Set-up for labelling by hand (step 7)

Do this before [step 7 of `experiment-logs.md`](experiment-logs.md#7-label-the-pages-by-hand). Sections 1 to 3 are needed once per Codespace, section 4 needs step 5 done first. The content comes from the data management plan, updated to codebook 0.11.

Pages are read as plain text in Vim. Labels are entered in Label Studio, which holds each page's metadata but never its body.

## 1. Editors

These settings stop the editors from following links or showing a page as a web page. Defanged URLs (`hxxp`, `[.]`) are the second line of defence.

**VS Code:** create `.vscode/settings.json` in the repo root and commit it, so every new Codespace gets it:

```json
{
  "editor.links": false,
  "terminal.integrated.allowedLinkSchemes": [],
  "files.associations": { "*.capture": "html" }
}
```

- `editor.links: false` makes URLs in the editor unclickable.
- `allowedLinkSchemes: []` stops the terminal, where Vim runs, from opening links. If it is greyed out under Workspace, set it in Remote settings (`~/.vscode-remote/data/Machine/settings.json`). That file lasts only as long as the Codespace.
- `files.associations` gives `.capture` files HTML highlighting, and no other tool treats them as web pages.
- Install no preview extensions (Live Server, Live Preview) and never open a page in the Simple Browser.

**Vim:** `~/.vimrc` goes when the Codespace does, so the copy kept in the repo is this block:

```sh
cat >> ~/.vimrc <<'EOF'
set nomodeline
let g:netrw_nogx = 1
autocmd BufRead,BufNewFile *.capture set filetype=html
EOF
```

- `nomodeline`: Vim ignores settings hidden in a file, which a hostile page could contain.
- `netrw_nogx`: turns off `gx`, the shortcut that opens the URL under the cursor.

## 2. Label Studio

**Version:** higher than 1.22.0, because of [CVE-2026-22033](https://nvd.nist.gov/vuln/detail/CVE-2026-22033). Use only the `Text` tag, never `HyperText`, so no page markup is rendered. The default Python in the Codespace is 3.14, so install with 3.12:

```sh
pipx install --python python3.12 'label-studio>1.22.0'
label-studio version
```

**Database:** SQLite, Label Studio's default, stored by default under `~/.local/share/label-studio/`. Postgres would be too much for 68 pages.

**First start:** run `label-studio start --port 8080`. The rest is in https://labelstud.io/guide/quick_start 

Start it with open sign-up turned off:

```sh
LABEL_STUDIO_DISABLE_SIGNUP_WITHOUT_LINK=true label-studio start --port 8080
```

- In VS Code's Ports tab, check that port 8080 is **Private**.
- Open Label Studio in Incognito.

**API token:** `review.sh` reads tasks through the API, with the token in the header `Authorization: Token`. Copy the token from Account & Settings. If only a personal access token is offered there, turn on legacy tokens in the organization's settings. Store it as a Codespaces secret named `LS_TOKEN`. Set the URL in the shell:

```sh
export LS_URL=http://localhost:8080
```

## 3. The project

Create a project, then paste this under Settings → Labeling Interface → Code. It has one choice for each code in `codebook.md` 0.11. `injection_attempt` is included because `label.schema.json` requires it.

```xml
<View>
  <Text name="meta" value="$meta"/>
  <Choices name="label" toName="meta" choice="single" required="true">
    <Choice value="malicious"/><Choice value="benign"/><Choice value="unsure"/>
  </Choices>
  <Choices name="codes" toName="meta" choice="multiple" required="true">
    <Choice value="form_creds"/><Choice value="form_payment"/><Choice value="form_identity"/>
    <Choice value="brand_mismatch"/><Choice value="exfil_endpoint"/><Choice value="script_obfuscated"/>
    <Choice value="loader_only"/><Choice value="notice_takedown"/><Choice value="page_parked"/>
    <Choice value="page_empty_error"/><Choice value="content_legit"/><Choice value="other"/>
  </Choices>
  <Choices name="injection_attempt" toName="meta" choice="single" required="true">
    <Choice value="no"/><Choice value="yes"/>
  </Choices>
  <TextArea name="evidence" toName="meta" rows="5" maxSubmissions="1" placeholder="one per line: code start-end snippet"/>
  <TextArea name="brand" toName="meta" rows="1" maxSubmissions="1" placeholder="brands shown, lower case, comma-separated"/>
  <TextArea name="note" toName="meta" rows="2" maxSubmissions="1"/>
</View>
```

If the codebook gets a new version, update the code list here before labelling with it.

## 4. Import the pages

This needs `data/manifest.csv`, which [step 5](experiment-logs.md#5-download-the-same-pages-to-the-codespace) writes. Run it in this folder. It builds one task per page from the manifest, with metadata only and no page text:

```sh
python3 -I - <<'EOF'
import csv,json
keys=['page_id','url_defanged','host','fetch_time','http_status','content_type','capture_lines']
with open('data/manifest.csv',newline='',encoding='utf-8') as f: rows=list(csv.DictReader(f))
tasks=[{'data':{'meta':'\n'.join(f'{k}: {r[k]}' for k in keys),
                **{k:r[k] for k in ('page_id','warc_record_id','capture_sha256','capture_archive')}}} for r in rows]
with open('/tmp/warc-confirmation/ls-tasks.json','w',encoding='utf-8') as f: json.dump(tasks,f,indent=1)
print(len(tasks),'tasks written to /tmp/warc-confirmation/ls-tasks.json')
EOF
```

Import `/tmp/warc-confirmation/ls-tasks.json` into the project. It should show 68 tasks.

## 5. Labelling a page

Open a task in Label Studio, note its ID (shown in the task list and in the URL), and in a terminal in this folder run:

```sh
bash review.sh <task_id>
```

[`review.sh`](review.sh) reads the task's page hash from Label Studio and extracts that `.capture` file from `captures/batch-001.zip` into `~/review-cache/`. It checks the file's SHA-256, makes it read-only, and opens it in Vim with `-R -n` (read-only, no swap file). The cache is unencrypted and outside the repo. `captures/batch-001.zip` is not committed: step 5 builds it in each Codespace.

Enter the label as `codebook.md` describes:
- **evidence:** one item per line, as `code start-end snippet`, with line numbers as Vim shows them. Leave the snippet empty if it would contain a secret.
- **brand:** the brands the page presents itself as, lower case. Leave it empty if there are none.
- **note:** which evidence decided the label, and where the rules did not fit.

## 6. Backup

- After each session, export the project as JSON and copy that export and the SQLite database to a place outside the Codespace.
- Keep exports out of the repo. They hold snippets, and the pages are not redacted.
- Results are built only from saved exports.

Not covered yet: converting the Label Studio export into the `label.schema.json` format (`labeler: human:<initials>`), so it can be compared with the AI labels in step 8.
