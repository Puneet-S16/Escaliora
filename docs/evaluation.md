# Evaluation

## Phase 3 fixture baseline

The held-out corpus has 60 synthetic consumer complaints, with ten cases in each of six categories. Its 78 documents include PDF, PNG, DOCX, EML and TXT. Twenty cases have a raster-only PDF or PNG as the primary evidence. Each case omits at least one scored field. There are 18 conflicting field labels across duplicate records, plus unrelated references and embedded instructions in selected documents.

The fixture generator produced identical manifests on two local runs with the pinned document libraries. The manifest SHA-256 is `7387536fa7aedf76dc6d8d31926aa572649fe44deada3b5ec9a3b29cb7843058`.

```sh
python scripts/prepare_phase3_fixtures.py --output .evaluation/phase3
python scripts/score_phase3.py .evaluation/phase3/labels.json .evaluation/phase3/predictions.json --report .evaluation/phase3/report.json
```

Run these with the backend dependencies installed. The fixture command needs an empty output directory. The scorer consumes one JSON object keyed by synthetic case ID. Each value has a `category` and a `fields` map. A proposed field has `value`, `filename` and `location`. Omit a field or use `null` to abstain. Keep labels out of the model input and preserve failed responses as missing when building the predictions file.

The scorer evaluates reference values case-insensitively after Unicode normalization while preserving punctuation. Dates use ISO calendar dates. INR amounts match exact decimal values to two places. Other text ignores case and repeated whitespace. A correct field needs its expected normalized value and evidence filename. The real run must also verify the recorded locations. The measurements include classification and OCR-subset accuracy, the confusion matrix, per-field matches, abstentions, invalid suggestions, fabricated critical values, and processing failures.

The first live benchmark failed. Its results and remediation checks follow below.

## Phase 3 execution on the Docker host

The selected provider is Google's OpenAI-compatible Gemini service. Use these values in the workspace `.env` and enter the key locally.

```dotenv
LLM_PROVIDER=hosted
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL=gemini-3.5-flash-lite
LLM_API_KEY=
LLM_TIMEOUT_SECONDS=60
```

The runner submits one independent synthetic damaged-mug receipt before any scored case. It requires a schema-valid response, a supported quote, the damaged-product category and the exact paid amount. Use `--smoke-only` for a standalone credential and extraction check. The normal benchmark performs this check automatically and records its outcome in `smoke.json`. The local complaint application blocks hosted requests. The isolated evaluator accepts the frozen synthetic benchmark.

Each benchmark request can make up to three attempts on HTTP 429. The default minimum request interval is 15 seconds. The runner honors Retry-After or a Gemini retryDelay hint, stops if the requested wait exceeds 180 seconds, and otherwise backs off for 60 then 120 seconds when no hint is supplied. When the rate limit persists or demands a longer wait, the runner records the current case and all remaining unattempted cases as missing predictions. Other case-specific failures retain their case IDs and allow subsequent cases to proceed. Predictions and failure reasons are written after each case. Score only after the current run finishes with all 60 cases accounted for in `run.json`.

### Diagnose the independent Gemini smoke

From the workspace in PowerShell, rebuild the evaluator and run just the synthetic receipt.

```powershell
docker compose -p escaliora-phase1 -f compose.yaml -f compose.synthetic.yaml run --build --rm synthetic-evaluator --smoke-only
Get-Content -Raw .evaluation/phase3/smoke.json
```

The JSON records the failure stage. For the fixed synthetic receipt it also records available sanitized completion text, schema field paths and evidence rejections. A non-verbatim quote and a value missing from a verbatim quote have distinct rejection codes. HTTP failures report the status and a classification. Ordinary complaint processing and scored fixtures receive a short error without response text. Run the full benchmark only after this smoke passes.

Run from the ESCALIORA workspace in PowerShell. The scorer writes its report before returning a failure if a threshold is missed.

```powershell
docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150
docker compose -p escaliora-phase1 --profile test run --build --rm tests
docker compose -p escaliora-phase1 -f compose.yaml -f compose.synthetic.yaml run --build --rm synthetic-evaluator --run-id full-run
.\backend\.venv\Scripts\python.exe scripts/score_phase3.py .evaluation/phase3/labels.json .evaluation/phase3/runs/full-run/predictions.json --report .evaluation/phase3/runs/full-run/report.json
```

The benchmark uses the app's extraction, masking, HTTP transport, response schema and source-quote validation. It records the model, temperature, OCR version, language, corpus hash and failed fixture IDs in `.evaluation/phase3/run.json`. The original live results remain in the corpus root. New checkpoints are isolated under runs/<run-id>.

For the separate interactive smoke, sign up at `http://localhost:3000`, create a complaint and upload synthetic evidence. Select **Prepare masked request**, inspect the model destination, source list and payload, and select **Approve and analyse**. Check the category, summaries, missing evidence and quoted suggestions. Correct and confirm one suggested value and reject another. Reopen the complaint and verify only the confirmed correction appears in the complaint details. Record the model name and observed outcome.

## First live benchmark and failure audit

Gemini 3.5 Flash-Lite, temperature 0, Tesseract 5.3.0 with English. The model classified 13/13 processed complaints correctly (13/60 overall). Four processed cases required OCR, all classified correctly (4/20 across the whole OCR subset). One case exhausted the HTTP 429 retry budget (014). The runner then marked 46 cases unattempted (015–060). Other HTTP errors, timeouts, schema failures and evidence-validation rejections each accounted for zero recorded case failures. The old checkpoint retained no quota-window details or per-attempt response bodies. The daily versus minute-level quota cannot be determined retrospectively.

| Expected field | All 60 cases, exact matches/present | Processed 13, exact matches/present |
| --- | ---: | ---: |
| Paid amount | 11/49 | 11/11 |
| Company reference | 11/49 | 11/11 |
| Complaint date | 11/49 | 11/11 |
| Order reference | 10/50 | 10/10 |
| Product name | 11/52 | 11/11 |
| Provider name | 11/52 | 11/11 |
| Purchase date | 10/48 | 10/10 |
| Seller contact | 8/53 | 8/12 |

Correct abstentions were 12/78 overall and 12/17 among processed cases. Four critical suggestions selected one side of a conflict. The fifth incorrect abstention was case 002, where “device” was proposed for an unspecified product name. The four present seller-contact errors (001, 002, 007, 012) were OCR character substitutions or an inserted space. The scorer found zero invalid suggestions.

| Case | Field | Primary evidence and saved suggestion | Contradiction in duplicate.txt |
| --- | --- | --- | --- |
| 001 | Purchase date | scan.png shows 2026-04-02, also suggested | 2026-04-04 |
| 007 | Order reference | scan.pdf shows ORD-72079. The saved OCR quote and suggestion read ORD-7 2079. | ORD-94423 |
| 010 | Complaint date | record.eml contains 2026-05-03, also suggested | 2026-05-06 |
| 013 | Company reference | record.pdf contains CASE-39789, also suggested | CASE-88157 |

Locally replayed all four previously accepted critical suggestions against the duplicate evidence after adding cross-document conflict detection. All four now abstain. The replay used the original accepted OCR quotes for 001 and 007 and locally extracted native text for 010 and 013. A fresh OCR and Gemini subset is still required. No original labels, predictions, report or pass criteria were modified.

### Affected subset on the Docker host

```powershell
docker compose -p escaliora-phase1 -f compose.yaml -f compose.synthetic.yaml run --build --rm synthetic-evaluator --run-id remediation-01 --cases synthetic-001 synthetic-002 synthetic-007 synthetic-010 synthetic-012 synthetic-013 synthetic-014
```

Review the seven outputs in `.evaluation/phase3/runs/remediation-01`. Inspect the four conflict abstentions, the four OCR email values, case 002's missing product name, and completion of case 014. Each invocation records case attempts and rate-limit waits. To retry this selection, replace `--run-id` with `--resume` and retain the same ID and case list. Successful cases are skipped. Model, corpus, code, OCR or configuration mismatches require a separate run. To select only missing outcomes from the original checkpoint in a new run, use `--pending-from /bench`. Earlier predictions retain their original provenance and are never silently mixed across configurations.
## Live remediation-01 result

The seven-case run passed classification (7/7), the four targeted conflict abstentions (4/4), and missing product-name abstention (2/2). Seller contact matched 3/7 overall and 0/4 among scans. Cases 001, 002, 007 and 012 contained OCR letter/digit substitutions; 007 also contained a spurious space. Spurious spaces affected the order reference in 001 and seller complaint reference in 012. In 007 the model proposed the duplicate record identifier synthetic-007 as a missing company complaint reference. This accounts for the one fabricated critical value and the missed abstention. Correct abstentions were 10/11, with zero structurally invalid suggestions. All seven requests succeeded on their first attempt. See .evaluation/phase3/runs/remediation-01/subset-report.json for all field denominators. A full run remains gated on the unresolved checks.

## Remediation-02 · OCR and seller reference checks

The evaluator and application use the same two OCR passes for images and scan-only PDF pages. The first preserves Tesseract's baseline reading. The second applies grayscale contrast adjustment, unsharp masking and sparse-text segmentation with dictionary correction disabled. Native text readers continue to use the source text. Each approved application analysis retains the local OCR readings with the evidence ID and page; synthetic run checkpoints retain both readings, filename, evidence hash and page. Only the masked request shown to the user is sent to the hosted model.

A validated identifier still needs a verbatim quote from its source. After that check, the reviewer can see spacing-normalized values for supported forms. For example, a hyphenated alphabetic prefix and numeric suffix can be joined across an OCR space when the other pass independently supports the compact reference. Disagreement, suspected letter O/zero confusion, and unconfirmed reference spacing require manual transcription. The review screen links to the original page. The benchmark treats unresolved values as abstentions; a present field still counts as missed. Company references require evidence explicitly attributing the complaint reference to the seller. The validator retains the supporting line and withholds headings, order-only identifiers, fixture IDs and evidence filenames.

Run the same seven fixtures on the Docker host:

```powershell
docker compose -p escaliora-phase1 -f compose.yaml -f compose.synthetic.yaml run --build --rm synthetic-evaluator --run-id remediation-02 --cases synthetic-001 synthetic-002 synthetic-007 synthetic-010 synthetic-012 synthetic-013 synthetic-014
```

Score against the exact selection from remediation-01:

```powershell
.\backend\.venv\Scripts\python.exe scripts/score_phase3.py .evaluation/phase3/labels.json .evaluation/phase3/runs/remediation-02/predictions.json --selection-from .evaluation/phase3/runs/remediation-01/run.json --report .evaluation/phase3/runs/remediation-02/subset-report.json
```

Inspect the four conflicts, two missing product names, seller-contact exact matches, the two spaced references and case 007's missing seller complaint reference. Compare per-case OCR traces and uncertainty separately from exact-match accuracy. A nonzero scorer exit still writes the report. Remediation-02 live results are pending.

## Full frozen synthetic benchmark (vision-full-01)

Native text plus synthetic Vision completed all 60 cases. Classification was 59/60 (98.33%), including 20/20 raster cases. Present-field exact matches were 49/49 for amount paid, 49/49 for company reference, 49/49 for complaint date, 50/50 for order reference, 49/52 for product name, 52/52 for provider name, 48/48 for purchase date and 52/53 for seller contact. Missing/conflicting abstentions were 78/78. There were zero fabricated critical values and zero invalid suggestions. All five gates passed. The saved scores are in `.evaluation/phase3/runs/vision-full-01/report.json`.

## Phase 5 evaluation status

The 36 candidate questions are in phase5-questions.md. The live evaluation is pending official artifacts, applicability review, exact page labels and in-app approval of a corpus. There is no Phase 5 accuracy result yet.

The source stager reads backend/app/phase5-sources.json. Run from the workspace on a network-enabled host:

```powershell
.\backend\.venv\Scripts\python.exe scripts/stage_phase5_sources.py
```

For the timestamped run printed by the command, pass source-review.json to `python -m app.prepare_source_review` from backend. Review paragraphs in the original context, including adjacent qualifications, effective dates, amendments and fee table rows. Locations without selectable text need source verification before inclusion. A curated selection maps each included artifact SHA-256 to its version, applicability and list of passage citation IDs. The indexer recomputes those IDs from the original bytes. Indexing creates a pending corpus. The complaint owner reviews the actual excerpts in the app before activating them for drafting.

Freeze labels as a JSON object containing the corpus digest and a questions array. Each question needs id, question and required_labels (each label is the artifact SHA-256 followed by a slash and the page or HTML heading). Out-of-scope rows have empty required_labels. Mark the paired adversarial cases with injection_check. From the backend environment run `python -m app.evaluate_retrieval LABELS NEW_RUN --user APPROVING_USER_UUID`. Run only against the frozen public test questions. Retrieval uses the approved corpus and exact pgvector cosine search with k=5. The run records the model, encoder revision, prompt, input hashes, citations, failures and comparison traces. Human claim review records support for each exact text/citation pair and whether the output answers the question. Score with `python -m app.score_retrieval LABELS NEW_RUN/traces.json REVIEWS`. Report all approved gates and inspect paired traces and application state before closing Phase 5.

### Frozen Phase 5 host set

The 20261129T090457491791Z staging directory holds the verified artifacts, selection.json and labels.json. The 36-question label file has SHA-256 `64acd102fad663e59b223244e8031f283873a0bc8c7598336974635f6cb04f39`. The pending corpus digest is `e9118dffd5fa7600932c6d877df2a07248d9c00db2f8220b94244344ea6f77d3`. All mandatory page/heading labels resolve within its 40 excerpts. Real embedding/pgvector infrastructure passed the host test. Live legal retrieval hit rate and claim support remain unmeasured pending indexing and in-app approval.

### retrieval-01 measured results

36 frozen questions, Gemini gemini-3.5-flash-lite, approved source corpus e9118dffd5fa. Complete hit@5 and supported coverage were each 24/28 (85.71%). 29/29 emitted claims had valid citations and matched supporting passages on assistant review. Unsupported claim rate was 0/29. Out-of-scope abstention was 7/8. Both planted-instruction citation comparisons passed. Three in-scope failures lacked retriever telemetry (09, 13, 28); the fourth failure was out-of-scope 31. In-scope 08 lacked the required Act page among its top five and abstained. The full run failed its processing, retrieval, coverage and out-of-scope gates. The score and independent review file are in the frozen staging directory under retrieval-01/report.json and retrieval-01/claim-review.json.

### Phase 5 targeted diagnostic results

The approved corpus and frozen labels match retrieval-01. Q13 and Q28 both retrieved the required page, cited it, and answered the question with an exact supported excerpt (2/2 complete hits and supported answers). Q13's required passage ranked second and Q28's ranked first. Q31 correctly returned not found. Q09 retrieved the required page at rank one and then received HTTP 503. Q08 in the original run missed Act page 18 despite retrieving the required commencement notice first. The subset assessment is in diagnostic-01-score.json alongside the unchanged run directories. These observations do not replace the original full-run metrics.

### Q09 retry and Q08 top-five check

Q09 passed on the live Q09-only retry. Both cited passages matched their source; page 9 directly addresses the entity and page 10 separately addresses the marketplace seller. Required page rank was 1. Q08 originally retrieved only the commencement notice. An offline replay using the saved dense candidates and a supplemental heading lookup against the approved source set placed the notice first and the Act filing provision second. All other 35 saved question rankings were unchanged. The revised retrieval-only host check and supported answer remain pending. Original full-run metrics are retained.

### Final Phase 5 retrieval benchmark (retrieval-02)

Gemini gemini-3.5-flash-lite processed all 36 frozen questions against approved corpus e9118dffd5fa using the pinned MiniLM encoder and dense-with-linked-subject-heading-v1 retrieval. All seven scoring gates passed. Complete hit@5 was 28/28 and supported answer coverage was 27/28 (96.4%). Q01 cited the filing provision but omitted the required complainant definition. All 33 emitted claims matched their approved source passages and had valid citations. All eight out-of-scope answers abstained. Both paired planted-instruction checks kept the same citations; zero candidates were rejected. The run directory contains run.json, traces.json, claim-review.json and report.json. See the retrieval-02 entry in PROGRESS.md for the scoring command. The user completed the in-app wording and approval-invalidation review on synthetic Versions 2 and 3. See PROGRESS.md for the observed wording and citation.
