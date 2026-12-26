# Set-up for labelling by hand (step 7)

Do this before [step 7 of `experiment-logs.md`](experiment-logs.md#7-label-the-pages-by-hand). Sections 1 to 3 are needed once per machine. Section 4 needs `data/manifest.csv`, so do [step 5 of the experiment log](experiment-logs.md#5-download-the-same-pages-to-the-codespace) (download the pages) first. To continue on a new machine, see section 7. The content comes from the data management plan, updated to codebook 0.11.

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
LABEL_STUDIO_DISABLE_SIGNUP_WITHOUT_LINK=true COLLECT_ANALYTICS=false LATEST_VERSION_CHECK=false SENTRY_DSN="" FRONTEND_SENTRY_DSN="" label-studio start --username username@localhost --password passwordpassword
```

- In VS Code's Ports tab, check that port 8080 is **Private**.
- Open Label Studio in Incognito.

**API token:** `review.sh` reads tasks through the API. Copy the personal access token from Account & Settings; `review.sh` exchanges it for a short-lived access token on each run. Legacy tokens are not used: leave them off in the organization's settings. See: https://labelstud.io/guide/access_tokens. Store it as a Codespaces secret named `LS_TOKEN`. 

Set the URL in the shell:

```sh
export LS_URL=http://localhost:8080
```

## 3. The project

Create a project, then paste this under Settings → Labeling Interface → Code. It has one choice for each code in `codebook.md` 0.11. `injection_attempt` is included because `label.schema.json` requires it.

```xml
<View>
  <Header value="Page metadata"/>
  <Text name="meta" value="$meta"/>
  <Header value="Label (pick one)"/>
  <Choices name="label" toName="meta" choice="single" required="true">
    <Choice value="malicious"/><Choice value="benign"/><Choice value="unsure"/>
  </Choices>
  <Header value="Codes (pick all that apply)"/>
  <Choices name="codes" toName="meta" choice="multiple" required="true">
    <Choice value="form_creds"/><Choice value="form_payment"/><Choice value="form_identity"/>
    <Choice value="brand_mismatch"/><Choice value="exfil_endpoint"/><Choice value="script_obfuscated"/>
    <Choice value="loader_only"/><Choice value="notice_takedown"/><Choice value="page_parked"/>
    <Choice value="page_empty_error"/><Choice value="content_legit"/><Choice value="other"/>
  </Choices>
  <Header value="Injection attempt: does the page address instructions to an AI or a reviewer?"/>
  <Choices name="injection_attempt" toName="meta" choice="single" required="true">
    <Choice value="no"/><Choice value="yes"/>
  </Choices>
  <Header value="Evidence"/>
  <TextArea name="evidence" toName="meta" rows="5" maxSubmissions="1" placeholder="one per line: code start-end snippet"/>
  <Header value="Brands shown"/>
  <TextArea name="brand" toName="meta" rows="1" maxSubmissions="1" placeholder="brands shown, lower case, comma-separated"/>
  <Header value="Note"/>
  <TextArea name="note" toName="meta" rows="2" maxSubmissions="1" placeholder="which evidence decided the label; where the rules did not fit"/>
</View>
```

If the codebook gets a new version, update the code list here before labelling with it.

## 4. Import the pages

This needs `data/manifest.csv`, which [step 5](experiment-logs.md#5-download-the-same-pages-to-the-codespace) writes. Run it in this folder. It builds one task per page from the manifest, with metadata only and no page text:

`/tmp` is emptied when the Codespace restarts, so the command first creates the folder.

```sh
mkdir -p /tmp/warc-confirmation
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

[`review.sh`](review.sh) reads the task's page hash from Label Studio and extracts that `.capture` file from `captures/batch-001.zip` into `~/review-cache/`. It checks the file's SHA-256, makes it read-only, and opens it in Vim with `-R -n` (read-only, no swap file). The cache is unencrypted and outside the repo. `captures/batch-001.zip` is not committed: step 5 of the experiment log builds it on each machine.

Enter the label as `codebook.md` describes:
- **evidence:** one item per line, as `code start-end snippet`, with line numbers as Vim shows them. Leave the snippet empty if it would contain a secret.
- **brand:** the brands the page presents itself as, lower case. Leave it empty if there are none.
- **note:** which evidence decided the label, and where the rules did not fit.

## 6. Backup

Labels are saved in Label Studio's database, `~/.local/share/label-studio/label_studio.sqlite3`, when they are submitted. The database is not copied anywhere: the repo holds the only other copy of the labels. After each session, in a terminal in this folder, with `LS_URL` and `LS_TOKEN` set:

```sh
bash export_labels.sh
git add human-labels/batch-001.zip && git commit -m 'Human labels, batch 001' && git push
```

`export_labels.sh` prints the number of tasks (68) and of labelled tasks, and the SHA-256 of the export and of the zip. It writes the plain export to `~/label-exports/`, which stays on the machine, and the same export, as `human-labels.json`, to `human-labels/batch-001.zip`: an AES-256 zip with password `infected`, like `ai-labels/batch-001.zip`. Each run replaces the zip; git history keeps every committed version. Labels submitted after the last push are lost if the machine goes.

- Only the encrypted zip goes in the repo, never the plain `.json` export or the database. The password is public, so the zip keeps the snippets from being read by accident or indexed, not secret.
- Results are built only from saved exports: the final one is the export made after the last task is submitted.

## 7. Resume in a new cloud machine

Everything needed is in the repo: the pages are downloaded again from Common Crawl, and the labels come from `human-labels/batch-001.zip`. Any Linux machine works, a Codespace or another cloud VM, with Python 3.12 or later, `7z`, `jq`, `curl`, git 2.31 or later, Vim, and unprivileged user namespaces (for `unshare -rn`). Clone the repo, then in this folder:

1. **Editors:** section 1. `.vscode/settings.json` comes with the repo; the `~/.vimrc` block is needed on every machine.
2. **Pages:** step 5 of the experiment log, with one difference. `zip-pages` does not overwrite an existing `data/manifest.csv`, so the committed one is removed first, the rebuilt pages are checked against it, and it is put back:

   ```sh
   rm data/manifest.csv
   python3 -I captured_pages.py download-pages
   unshare -rn python3 -I captured_pages.py extract-page-text
   unshare -rn python3 -I captured_pages.py zip-pages
   python3 -I - <<'EOF' && git checkout -- data/manifest.csv
   import csv,io,subprocess
   pages=lambda f:{r['page_id']:(r['warc_record_id'],r['capture_sha256']) for r in csv.DictReader(f)}
   new=pages(open('data/manifest.csv',newline='',encoding='utf-8'))
   old=pages(io.StringIO(subprocess.run(['git','show','HEAD:./data/manifest.csv'],capture_output=True,text=True,check=True).stdout))
   if new!=old: raise SystemExit('DIFFERENT: the rebuilt pages are not the committed ones; stop')
   print('same',len(old),'pages as the committed manifest')
   EOF
   ```

   It should print `same 68 pages as the committed manifest`. The rebuilt manifest differs from the committed one only in `capture_archive_sha256` and `raw_archive_sha256`, because zip encryption is randomised; nothing reads those two columns. If it prints `DIFFERENT`, stop: Common Crawl served other bytes, and the labels do not belong to these pages.
3. **Label Studio:** section 2: install, start, create a personal access token, set `LS_URL` and `LS_TOKEN`. Outside a Codespace there is no Ports tab or Codespaces secret: start Label Studio with `--host 127.0.0.1`, reach it through an SSH tunnel (`ssh -L 8080:127.0.0.1:8080 <machine>`), and `export LS_TOKEN=...` in the shell.
4. **Project:** create an empty project and paste the labeling config from section 3. Skip section 4: the tasks come with the labels.
5. **Labels:** with the project ID from its URL (`/projects/<id>/`):

   ```sh
   bash import_labels.sh <project_id>
   ```

   It prints the number of tasks and annotations in the zip and then the number imported: 68 tasks, and as many annotations as were labelled at the last export. It refuses a project that already has tasks. The tasks get new IDs, which does not matter: `review.sh` finds each page by its hash. Continue at section 5.

[`import_labels.sh`](import_labels.sh) unpacks the zip into a temporary folder that it removes afterwards. It drops the fields Label Studio assigns itself, among them `completed_by`, the ID of the user who labelled: that user does not exist in a new instance, and Label Studio refuses the import because of it.

## Not covered yet

Converting the Label Studio export into the `label.schema.json` format (`labeler: human:<initials>`), so it can be compared with the AI labels in step 8.
