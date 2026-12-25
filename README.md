# Is Common Crawl a Clean Benign Dataset?

Code and analysis for a master's thesis in data science: *Measuring Phishing Contamination in the Negative Class of Phishing Detection Research*.

## The question

Phishing-detection studies often take their benign (negative) examples from [Common Crawl](https://commoncrawl.org) (CC), a free monthly crawl of the web. CC is a snapshot of the web, so it can contain phishing pages. If a study's CC negatives include phishing, a model that correctly flags those pages is charged with false positives.

Let **c** be the share of a study's CC negative set that is actually phishing. The false-positive rate measured under CC labels is

FPR_CC = FPR_correct × (1 − c) + TPR_correct × c

so it overstates the true FPR by c × (TPR_correct − FPR_correct), which is at most c. Contamination matters only when c approaches the FPRs that studies report, typically 0.1% to 1%. The thesis asks whether it does.

**Research questions**

- **RQ1:** What is the phishing contamination rate c of a recent CC snapshot, per host and per URL, and how does it compare with the FPRs reported by studies that use CC negatives?
- **RQ2:** What kinds of phishing pages get into the crawl, by hosting type, phishing-kit pattern, language and survival time?
- **RQ3:** How much does that contamination change the FPR and precision measured for a phishing classifier?
- **RQ4:** Can a risk-scoring model over URL-index features find phishing hosts in a crawl more efficiently than rule-based or uniform sampling, and at what cost per confirmed host?

## How the analyses fit together

Each analysis in this repository is one step of the measurement. The forward check comes first. It shows whether known phishing reaches the crawl and supplies the positive examples for the later steps.

| Step | Analysis | What it measures | Feeds into | Status |
|---|---|---|---|---|
| 1 | [Forward check](forward-check/) | Share of a phishing feed's URLs that CC captured, P(in CC \| listed); candidate hits | RQ1 (lower bound on c), RQ2 | OpenPhish: index match done. PhishTank, URLhaus: planned |
| 2 | WARC confirmation | Whether each captured record served phishing, judged against a fixed rubric (credential form, brand that does not match the host, exfiltration endpoint) | Confirmed lower bound on c; the 20-host decision rule | Planned |
| 3 | Reverse check | Stratified random sample of CC hosts checked against Safe Browsing, weighted back to the crawl | RQ1 (estimate of c with CI) | Planned |
| 4 | Risk-scoring model | Hits per 1,000 checks for the model vs. rule-based strata vs. uniform sampling | RQ4 | Planned |
| 5 | Impact experiments | FPR and precision of a fixed classifier on raw vs. verified CC negatives; injection at c, 10c, 100c | RQ3 | Optional |

**Decision rule (fixed in advance):** with 20 or more confirmed phishing hosts in one crawl, the study proceeds as framed. With fewer, the upper bound on c is reported as the finding and the focus shifts to RQ2.

## Findings so far

The OpenPhish forward check found 78 listed phishing URLs captured in CC-MAIN-2026-43 on 68 distinct hosts. That is enough candidates for the decision rule, once WARC confirmation shows they served phishing. Even if all are confirmed, they amount to about 81 per billion page captures, so the forward check alone cannot show that c matters. Details: [forward-check/README.md](forward-check/README.md#openphish-cc-main-2026-43).

## Repository map

```
README.md                         this overview
forward-check/
  README.md                       the forward check: task, method, results, limitations
  openphish/
    01-index-match/                 step 1: which feed URLs CC captured
      hits.csv                      one row per feed URL (12,727), defanged
      scripts-and-run-log/
        RUN.md                      how to rerun the code
        01_ … 06_, common.py, run.sh  the pipeline
        commits.json, public_suffix_list.dat, input-checksums.txt   pinned inputs
        chat-log-with-dot.md        the task as given to the agent, and the exchange
    02-warc-confirmation/           step 2: did each captured page show phishing? (in progress)
      experiment-logs.md            log of every step: who, when, result, and the commands
      CLOUD-TASK-FOR-AGENT.md       the task given to the cloud agent
      codebook.md                   labels and evidence codes, versioned
      label.schema.json             the format of one label record
      captured_pages.py             downloads the captured pages, extracts their text, zips them
      ai_labels.py                  the AI agent's labels: check, bring back, write as plain text
      prepare_upload.sh             builds the folder uploaded to the cloud session
      human-labelling-setup.md      editor and Label Studio set-up for labelling by hand
      review.sh                     opens one page read-only in Vim, from its Label Studio task
```

## Conventions

- **Safety:** live phishing sites are never visited. Indicators are defanged (`hxxps`, `[.]`) and secrets found in phishing kits, such as bot tokens, are redacted.
- **Cost:** CC data is read through its indexes and by byte range only. Whole WARC or index files are never bulk-downloaded.
- **Reproducibility and provenance:** every analysis has a `run.sh` that reruns it from scratch against pinned inputs. Only the latest scripts are maintained and documented, and they must reproduce the committed results; original versions are not kept separately. Where an AI agent wrote the first version of the code, its task and the exchange are in the repository.
