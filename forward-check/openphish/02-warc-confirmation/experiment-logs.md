# Experiment: WARC confirmation

The 68 captured pages behind the 78 matched OpenPhish URLs are labelled twice: first by an AI agent in a cloud session, then by a human, the thesis author, who does not see the AI labels before finishing. "Labelling" means deciding whether the stored page shows phishing, using [`codebook.md`](codebook.md). The log comes first; the commands for each step are below it.

## Steps (TO DO)

| Step | Who | Date and time (UTC) | Result |
|---|---|---|---|
| [1. Set up the cloud environment](#1-set-up-the-cloud-environment) | Human | 2026-12-24 | Environment created; settings to be checked before step 3 |
| [2. Freeze the codebook, build the upload folder](#2-freeze-the-codebook-build-the-upload-folder) | Human | 2026-12-24 | Codebook version: 0.11. Commit: 77c31b8 |
| [3. Start the cloud session](#3-start-the-cloud-session) | Human | 2026-12-24 | Session id: session_01FKBy9hwAXyMQv5VFTzaLMZ |
| [4. Label the pages in the cloud](#4-label-the-pages-in-the-cloud) | AI agent | 2026-12-24 | Model: Opus 5.5 High. 68 Pages read. SHA-256 of the label zip: 0d99f242bb1cd878e7969f374e393a575e14ee3c75c916cf53cdb42edc25bc0b|
| [5. Download the same pages to the Codespace](#5-download-the-same-pages-to-the-codespace) | Human | 2026-12-25 | done |
| [6. Transfer the AI labels to the Codespace](#6-transfer-the-ai-labels-to-the-codespace) | Human | 2026-12-25 | done |
| [7. Label the pages by hand](#7-label-the-pages-by-hand) | Human | 2026-12-26 | human-labels-20261226T195304Z.json; Zip sha256: dc05564a134679ed27e22e2fac79564e2cf9a6a4f728b272a0146809fe41fc78 |
| [8. Read the AI labels and compare](#8-read-the-ai-labels-and-compare) | Human | | |

Problems, and what was done about them:

- None so far.

Prepared on 23 December 2026 with Claude Code 2.1.357. The scripts were tested offline on 68 made-up records.

## Commands

Run them in this folder, in the Codespace, unless stated otherwise. Needed: Python 3.12 or later, `7z` (`sudo apt-get install -y p7zip-full`), git 2.31 or later, and Claude Code signed in to a claude.ai account.

### 1. Set up the cloud environment

At [claude.ai/code](https://claude.ai/code), in the environment settings ([docs](https://code.claude.com/docs/en/cloud-environments)):

- Network access: **Limited**, with `data.commoncrawl.org` under Allowed domains. **Allow package managers** stays checked, so the agent can install `7z`.
- Connectors: off. Their traffic does not pass the network limit.
- Optional: disconnect GitHub in the claude.ai settings. The upload has no GitHub remote either way.

### 2. Freeze the codebook, build the upload folder

Finish any edits to `codebook.md` and commit them first, so the version used is on record.

```sh
rm -rf /tmp/warc-cloud        # only if it exists from an earlier try
bash prepare_upload.sh        # writes /tmp/warc-cloud: 6 files, no git remote
```

It stops, writing nothing, if `codebook.md` and `label.schema.json` disagree or if an uploaded file has uncommitted changes. Its last line gives the codebook version and commit for the log.

### 3. Start the cloud session

In Claude Code, run `/remote-env` and pick the environment from step 1. Then, in a normal terminal:

```sh
cd /tmp/warc-cloud
CCR_FORCE_BUNDLE=1 claude --cloud "Read 02-warc-confirmation/CLOUD-TASK-FOR-AGENT.md and carry it out exactly."
```

`CCR_FORCE_BUNDLE=1` uploads the folder directly instead of cloning from GitHub ([docs](https://code.claude.com/docs/en/claude-code-on-the-web#send-local-repositories-without-github)).

### 4. Label the pages in the cloud

The agent follows [`CLOUD-TASK-FOR-AGENT.md`](CLOUD-TASK-FOR-AGENT.md). If it stops with an error, fix the cause (often the network setting) and tell it to continue. **Do not read its work:** the session shows the labels as they are made.

### 5. Download the same pages to the Codespace

The cloud session does not send its page files back. The same 68 records are downloaded again from Common Crawl, and step 6 checks by SHA-256 that both sets are identical.

`unshare -rn` runs a command without network.

```sh
python3 -I captured_pages.py download-pages
unshare -rn python3 -I captured_pages.py extract-page-text
unshare -rn python3 -I captured_pages.py zip-pages     # raw/, captures/ and data/manifest.csv
```

### 6. Transfer the AI labels to the Codespace

The cloud session has no connection to this repository, so it cannot save files in it. Instead, it prints the labels as encrypted text at the end of the session, split into numbered parts. The encryption keeps the labels hidden from the human labeller during the transfer.

Copy every part, from `=====PART` to `=====END`, from the cloud session into one text file in the Codespace, for example `/tmp/parts.txt`. Then rebuild the label file from it:

```sh
python3 -I ai_labels.py save-encrypted-parts /tmp/parts.txt
```

The command checks that no part is missing or damaged and that the labels belong to the pages from step 5. It then saves them, still encrypted, as `ai-labels/batch-001.zip`. Commit that file: it is the only copy of the AI labels.

### 7. Label the pages by hand

First set up the editors and Label Studio, and import the pages: [`human-labelling-setup.md`](human-labelling-setup.md).

Use the same codebook version, and read the `.capture` files as plain text in Vim.

After the last of the 68 tasks is submitted, export the labels and download them, as in [section 6 of the set-up](human-labelling-setup.md#6-backup):

```sh
bash export_labels.sh      # should print: tasks: 68, labelled: 68
git add human-labels/batch-001.zip && git commit -m 'Human labels, batch 001' && git push
```

Record the export's file name and the SHA-256 of `human-labels/batch-001.zip` in the log table. That export is the human result used in step 8. Do not change labels in Label Studio after it is made; if one has to change, make a new export and record it with the reason under Problems.

### 8. Read the AI labels and compare

Only after step 7 is finished:

```sh
python3 -I ai_labels.py write-ai-labels-txt      # writes /tmp/warc-confirmation/ai-labels.txt
```

## Where things are kept

- `/tmp/warc-cloud` and `/tmp/warc-confirmation` are temporary. Steps 2 and 5 rebuild them.
- `raw/` and `captures/` hold the page archives: AES-256 zips, password `infected`. Git ignores them, because this repository is public and the pages are not redacted. Step 5 rebuilds them from Common Crawl.
- `ai-labels/batch-001.zip` is committed, encrypted with the same password. **The labels cannot be rebuilt**, so the commit is their copy outside the Codespace. By the codebook's rules, their snippets leave out secrets.
- `human-labels/batch-001.zip` is committed, encrypted with the same password. It holds the Label Studio export of the human labels, made by `export_labels.sh`.
- Pages are not redacted. They can contain secrets such as bot tokens.
