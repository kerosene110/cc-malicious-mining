# Is Common Crawl a Clean Benign Dataset?

Code and analysis for a master's thesis in data science: *Measuring Phishing Contamination in the Negative Class of Phishing Detection Research*.

## The question

Phishing-detection studies often take their benign (negative) examples from [Common Crawl](https://commoncrawl.org) (CC), a free monthly crawl of the web. CC is a snapshot of the web, so it can contain phishing pages. If a study's CC negatives include phishing, a model that correctly flags those pages is charged with false positives.

That CC contains some phishing is trivially true. The question is how much, and whether it matters. Let **c** be the share of a study's CC negative set that is actually phishing. The false-positive rate the study reports is

FPR_report = FPR_true × (1 − c) + TPR_true × c

- **FPR_report** counts every CC negative as benign.
- **FPR_true** is the rate on the truly benign negatives only.
- **TPR_true** is the detector's recall on the phishing hidden in the set.

The reported rate therefore overstates the true one by c × (TPR_true − FPR_true), which is at most c. For example, with c = 0.1%, FPR_true = 0.5% and TPR_true = 90%, the study reports 0.59%. Contamination therefore matters only when c is not small next to the FPR a study reports. The literature audit has so far found one usable source among nine uses of CC negatives: PhishSim (2022), with 0.58% and about 0.09% in two settings. Two of the nine are datasets only.

**TODO (literature audit):** extract the FPR from the five remaining papers, if they report one, and confirm the 0% in Electronics 14(6).

**How much does c matter?** Some of a study's reported "false positives" are really phishing that the detector caught correctly. Their share is c × TPR_true / FPR_report, which is at most c / FPR_report. The thesis estimates c once, on a recent crawl, and shows this share for a range of FPRs. For example, if c were 0.01%, the share would be at most 2% at an FPR of 0.5%, but up to 20% at an FPR of 0.05%. This assumes c is similar in the crawls and samples that other studies used.

**Research questions**

- **RQ1:** What is the phishing contamination rate c of a recent CC snapshot, per host and per URL, and how does it compare with the FPRs reported by studies that use CC negatives?
- **RQ2:** What kinds of phishing pages get into the crawl, by hosting type, phishing-kit pattern, language and survival time?
- **RQ3:** How much does that contamination change the FPR and precision measured for a phishing classifier?
- **RQ4:** Can a risk-scoring model over URL-index features find phishing hosts in a crawl more efficiently than rule-based or uniform sampling, and at what cost per confirmed host?

The primary unit is the host, meaning the private domain (`url_host_private_domain` in CC's index); per-URL rates are secondary, because a few large sites dominate a URL sample. Language describes the confirmed hits and does not filter the sample.

**Contributions**

1. **The measurement:** an estimate of c for Common Crawl, with its effect on reported FPRs.
2. **The pipeline:** a reusable, low-cost audit tool that takes a crawl ID, samples the crawl's hosts by risk, checks them against a blocklist, confirms hits in the WARC record, and returns the confirmed hosts with an estimate of c.

## How the analyses fit together

The literature audit sets the unit of measurement and supplies the reported FPRs that c is compared with. The forward check then shows whether known phishing reaches the crawl, and the reverse check estimates c.

| Step | Analysis | What it measures | Feeds into | Status |
|---|---|---|---|---|
| 0 | Literature audit | Studies that use CC as benign negatives: sampling unit, sample size, blocklist filtering, reported FPR and precision | RQ1 (FPRs to compare c with) | Not in this repository |
| 1 | [Forward check](forward-check/) | Share of a phishing feed's URLs that CC captured, P(in CC \| listed); candidate hits | RQ1 (lower bound on c), RQ2 | OpenPhish: index match done. PhishTank, URLhaus: planned |
| 2 | [WARC confirmation](forward-check/openphish/02-warc-confirmation/experiment-logs.md) | Whether each captured page shows phishing, judged against a versioned [codebook](forward-check/openphish/02-warc-confirmation/codebook.md) | Confirmed lower bound on c; the 20-host decision rule | OpenPhish: AI and human labelling done; comparison pending |
| 3 | Reverse check | Stratified random sample of CC hosts checked against Safe Browsing, confirmed in the WARC record and weighted back to the crawl | RQ1 (estimate of c with CI) | Planned; design not final |
| 4 | Risk-scoring model | Confirmed hits per 1,000 checks for the model vs. rule-based strata vs. uniform sampling | RQ4; sampling for the reverse check | Planned |
| 5 | Impact experiments | FPR and precision of a fixed classifier on raw vs. verified CC negatives; phishing injected at c, 10c and 100c; hand-labelling of the top-scoring "false positives" | RQ3 | Planned |

**Why both checks.** The forward check gives a floor for c: it is biased low, because a feed lists only some phishing. Its confirmed hits are known positives, so they also measure the reverse check's recall. A reverse estimate below the floor means the reverse check misses phishing.

**Case study (planned).** The forward check will be repeated on the crawl month that a published study reports using, to estimate how much phishing to expect in its negatives (c × its sample size).

**Reverse check design.** Hosts are split into strata by index features (free hosting, brand token in the host name, cheap TLD, everything else). Risky strata are oversampled, and each result is weighted back by its stratum's size. The rule-based strata come first and remain the baseline and fallback for the risk-scoring model. Safe Browsing reports a URL's status today, not on its crawl date, so this check underestimates c. An alternative is also under consideration: a fast filter over about 1 billion captured URLs, followed by a stronger model on the archived pages of the high scorers. It would give only a lower bound on c unless a random sample of low scorers is checked too.

**Decision rule (proposed, set before the reverse check runs):** with 20 or more confirmed phishing hosts in one crawl, the study proceeds as framed. With fewer, the upper bound on c is reported as the finding and the focus shifts to RQ2.

## Findings so far

- **Index match:** the OpenPhish forward check found 78 listed phishing URLs captured in CC-MAIN-2026-43, on 68 distinct hostnames. That is enough candidates for the decision rule, if WARC confirmation shows that enough of them served phishing.
- **Scale:** the 78 URLs account for 176 page captures. Even if all are confirmed, that is about 81 per billion page captures, so the forward check alone cannot show that c matters.
- **Existence proof:** a pilot lookup of five hand-picked URLs found one in the same crawl, a working phishing kit: a fake Facebook login that sends credentials to a Telegram bot. It shows that phishing is present, not how common it is.
- **WARC confirmation:** the 68 captured pages have been labelled by an AI agent and, separately, by the author. The two sets of labels have not been compared yet, so no confirmed count is reported here.

Details: [forward-check/README.md](forward-check/README.md#openphish-vs-cc-main-2026-43).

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
      export_labels.sh, import_labels.sh   back up and restore the human labels
      data/manifest.csv             one row per captured page: source, hashes, WARC location
      ai-labels/, human-labels/     the two sets of labels, as encrypted zips
```

## Conventions

- **Safety:** live phishing sites are never visited. Indicators are defanged (`hxxps`, `[.]`) and secrets found in phishing kits, such as bot tokens, are redacted.
- **Cost:** CC data is read through its indexes and by byte range only. Whole WARC or index files are never bulk-downloaded.
- **Reproducibility and provenance:** every analysis has a `run.sh` that reruns it from scratch against pinned inputs. Only the latest scripts are maintained and documented, and they must reproduce the committed results; original versions are not kept separately. Where an AI agent wrote the first version of the code, its task and the exchange are in the repository.
