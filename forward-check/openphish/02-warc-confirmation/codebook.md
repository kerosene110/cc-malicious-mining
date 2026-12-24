# Codebook: WARC confirmation

**Version 0.1** (23 December 2026). A starting list, not a finished one: codes are revised from the pages observed. While a batch is being labelled the version is frozen, so both labellers use the same rules. Codes are never renamed or reused; a changed meaning gets a new code.

## Labels

Judge **what the captured page shows**, not the URL's reputation. The feed listing is not evidence.

| Label | When |
|---|---|
| malicious | The page itself shows phishing: it deceives the visitor about who runs it, or collects their data under false pretences |
| benign | Something else is shown: a takedown notice, a parked, empty or error page, a legitimate site |
| unsure | The capture does not hold enough to decide, for example only a loader for a script that was not archived |

Confidence: 0 (guess), 1 (likely), 2 (clear from the evidence lines).

## Evidence codes

Codes name **what is seen, not the verdict**: a login form also occurs on legitimate sites. The label is a separate judgement over all the evidence. A page can have several codes, and needs at least one.

| Code | Seen in the page |
|---|---|
| `form_creds` | Asks for a password, PIN or one-time code |
| `form_payment` | Asks for card or bank details |
| `form_identity` | Asks for an identity document number or other personal data |
| `brand_mismatch` | Presents itself as a brand that does not match the host |
| `exfil_endpoint` | Sends visitor input to an unrelated host, a messaging bot or a mailer |
| `script_obfuscated` | Code is deliberately hidden (encoded or packed to conceal it; ordinary minification does not count) |
| `loader_only` | The content comes from a script or frame that was not captured |
| `notice_takedown` | Suspension, seizure or removal notice |
| `page_parked` | Parked or for-sale page |
| `page_empty_error` | Empty or error page |
| `content_legit` | Ordinary content, no deception seen |
| `other` | None of the codes fits; the note says what was seen |

## Record format

The AI labels are stored as `ai-labels.jsonl`: one JSON object per page, with its evidence nested inside. [`label.schema.json`](label.schema.json) defines the fields and is enforced by `ai_labels.py`. Shown here on several lines, with invented values:

```json
{"page_id": "p000", "warc_record_id": "<urn:uuid:...>", "capture_sha256": "...",
 "codebook_version": "0.1", "labeler": "ai:claude-opus-5-6", "labeled_at": "2026-12-24T10:00:00Z",
 "label": "malicious", "confidence": 2, "brand_shown": ["examplebank"], "injection_attempt": false,
 "evidence": [
   {"code": "form_creds", "line_start": 41, "line_end": 44, "snippet": "<input type=password name=pin>"},
   {"code": "brand_mismatch", "line_start": 7, "line_end": 7, "snippet": "<title>ExampleBank login</title>"}],
 "note": "Login form under a bank's name on an unrelated host."}
```

- `labeler`: `ai:<model id>` or `human:<initials>`, so human labels can use the same format.
- `brand_shown`: the brands the page presents itself as, lower case, whether or not they match the host; `[]` if none.
- `injection_attempt`: true if the page addresses instructions to an AI or a reviewer.
- `line_start`, `line_end`: LF-separated lines in the `.capture` file, counted from 1.
- `snippet`: copied from those lines, at most 300 characters. Empty if it would contain a secret.
- `note`: which evidence decided the label, and where the rules did not fit.

`ai-labels.jsonl` is the source of record and a finished file is not edited; corrections go in a new batch file. Tables, such as one row per page with a 0/1 column per code, are generated from it.
