# ESCALIORA build plan

The user approved this plan and the evaluation thresholds on 2026-11-28. [goal.md](../goal.md) governs product scope and checks. A passing phase advances automatically. Human-only checks are logged while independent work continues. A phase with an outstanding required check stays open, and the release requires evidence for every check.

## Architecture

- Next.js App Router, TypeScript and Tailwind serve the user interface. The browser talks to FastAPI through a same-origin `/api/v1` route. Server-side ownership checks apply to each authenticated resource access, including previews, jobs, packages and files. Postgres integration tests exercise cross-user requests for every applicable endpoint.
- FastAPI uses Pydantic request/response models, SQLAlchemy transactions and Alembic migrations on PostgreSQL with pgvector. The public surfaces in development are the app and Mailpit, bound to loopback. Production uses a TLS reverse proxy. A migration service completes before API and worker readiness.
- Auth uses Argon2id password hashes, opaque revocable database-backed sessions, HttpOnly and SameSite cookies, Secure cookies over HTTPS, CSRF/session-origin checks on mutations and database-backed rate limits. Session and database secrets are injected from local configuration or deployment secrets.
- A separate APScheduler worker claims durable database jobs for OCR, extraction, drafting, package generation and deadline reminders. Jobs have bounded retries, recoverable leases and deduplication keys. Database changes and notification creation share a transaction. Always create the in-app reminder. Send a scheduled email reminder only if the user previously approved the exact recipient and rendered message for that deadline revision. A mail attempt with an unknown delivery outcome needs reconciliation before retry. Store times in UTC and display them in Asia/Kolkata. Deadlines are complaint-specific. Any offered e-commerce preset requires current official-text and applicability checks and user confirmation.
- Private evidence and packages use a mounted volume and generated storage keys. Validate file signatures and sizes, bound parser/OCR work, hash originals with SHA-256, serve private previews through authenticated routes and use a coordinated database/file backup. A failed output is reported on the case and can be retried. Delete/export routes enforce account ownership and revoke sessions on deletion.
- Use PyMuPDF for PDF, Tesseract for scans and images, python-docx for DOCX and the standard email parser for EML. Text and document instructions are untrusted content. Extraction returns typed suggestions with traceable evidence locations, conflict/missing indicators and confidence. Only explicit user confirmation or a user-entered case field enables a fact for drafting. Use ReportLab and ZIP for packages.
- All LLM traffic uses a single server-side provider interface. The service performs local OCR and builds an allowlisted payload with sensitive-number masking before every LLM invocation, including a local model. Raw documents and images stay inside the app's storage boundary. For a hosted provider, show the destination, purpose, document selection and exact masked payload for user approval. Bind consent to the provider, purpose and immutable payload digest. Denial, withdrawal or a changed payload prevents transmission and a retry rechecks the grant. Missing or uncertain masking blocks transmission and offers local handling or manual entry. Apply the same rules to document-derived content included in drafting. Never log evidence text, prompts, contact details or request bodies.
- Sentence-transformers embeds approved source chunks locally. Retrieval uses pgvector and official metadata. User uploads are fact evidence only. Legal passages carry an official URL, section or page, version, effective dates where applicable and retrieval date. A draft uses separately validated citation-backed legal statements. Generated claims that fail support checks are removed and the missing support is visible. Edited legal statements must revalidate before approval.
- A company response records one of Resolved, Partly resolved, Rejected or No real answer. Only a user action can resolve a complaint. The first escalation is to the company grievance officer with a user-confirmed address and the user as Reply-To. For each export or send, the approval snapshot binds the target, exact draft version, relevant confirmed facts, destination, selected attachment hashes and package manifest/config version. Changes invalidate the relevant approval, and the server checks the current snapshot when acting. Per-user export/send actions and outcomes are auditable. Email routes exclusively to Mailpit in development and tests. Record NCH sending and user-entered docket registration as distinct events. WhatsApp and e-Jagriti interactions remain manual.
- Keep the original `nch_options.json` as provenance. A dated config records the documented chat sequence, copy fields, boundaries and document limits. Keep the sequence date stated in `goal.md` and the separate options observation date from the JSON. Suggestions use observed coverage. The user confirms the exact visible value and can type it for any missing, truncated, narrowed or uncertain choice. Exclude screenshot annotations from clipboard values and disable copy of an unconfirmed truncated label. Preserve exact user-entered text after validating it as a nonempty single line. Avoid inferred company-to-option mappings and require the user to choose at amount boundaries. The user checks output readability and manually sends WhatsApp messages.

## Database schema

UUID primary keys unless a type specifies otherwise. User-owned rows carry or derive the owning user through a required foreign key. Scope joins through that ownership and test mismatched parent/child IDs. Complaint, version, evidence and package relations use constraints to keep references on the same case. Amounts use exact decimal INR and events use timezone-aware timestamps.

| Table | Core fields and constraints |
| --- | --- |
| `users` | Normalized unique email, password hash, timestamps |
| `sessions`, `auth_rate_limits` | Session token digest, user, expiry/revocation. Rate-limit bucket digest, count, window expiry |
| `complaints` | Owner, case title and account of events, complaint date, company reference, category, status, created/updated timestamps |
| `providers` | Complaint, company name, grievance officer email, confirmed email timestamp |
| `transactions` | Complaint, product, purchase date, amount, order/transaction reference, seller-registered contact |
| `evidence` | Complaint, private storage key, original display name, detected MIME/length/hash, processing state, retryable error code |
| `extracted_facts` | Complaint, evidence and location, field, proposed/confirmed values, confidence, review status and timestamp |
| `timeline_events`, `deadlines` | Complaint, lifecycle event/response and actor. Deadline type, due timestamp, provenance and revision |
| `notifications`, `jobs` | Owned complaint, delivery channel/status and unique event/channel key. Job input revision, idempotency key, claim lease, attempt and next retry |
| `source_documents`, `source_chunks` | Approved public document title, URL, content hash, version, retrieval/effective dates and approval. Section, page, official text, local embedding and model version |
| `drafts`, `approvals` | Complaint, target, version, structured content and citation references. Actor, approved snapshot digest, timestamp and invalidation reason |
| `hosted_processing_consents` | Account, purpose, provider/model, selected document hashes, masked payload digest, grant/withdrawal timestamps |
| `packages`, `submissions` | Complaint, target, approval, snapshot/config revision, manifest, file hashes and private keys. Channel, delivery state, attempt, provider reference and user-entered docket |
| `audit_logs` | Actor/resource identifiers, action, sanitized outcome and timestamp. No user content |

Indexes cover owner/case lists, due deadlines, pending jobs, case history, version lookups and source retrieval. A dated rule manifest and approved source versions make earlier generated artifacts reproducible.

## API

Application routes are under `/api/v1`; `/health/live` and `/health/ready` expose process and dependency health without user data.

| Area | Planned operations |
| --- | --- |
| Sessions | `POST /auth/signup`, `/auth/login`, `/auth/logout`; `GET /auth/me` |
| Account | `GET /account/export`; `DELETE /account` |
| Cases | `GET, POST /complaints`; `GET, PATCH, DELETE /complaints/{case}`; `GET /complaints/{case}/timeline` |
| Responses and deadlines | `POST /complaints/{case}/responses` (record response and user outcome); `POST /complaints/{case}/resolve`; `GET, PUT /complaints/{case}/deadline` |
| Evidence and review | `GET, POST /complaints/{case}/evidence`; `GET, DELETE /evidence/{evidence}`; `GET /evidence/{evidence}/preview`; `GET /complaints/{case}/facts`; `PATCH /facts/{fact}` (confirm, correct or reject) |
| AI and processing | `POST /complaints/{case}/processing-requests`; `GET /processing-requests/{request}`; `POST, DELETE /processing-requests/{request}/consent`; `GET /jobs/{job}`; `POST /jobs/{job}/retry` |
| Notifications | `GET /notifications`; `PATCH /notifications/{notification}`; `GET /complaints/{case}/deadline/mail-preview`; `POST, DELETE /complaints/{case}/deadline/mail-approval` |
| Drafts | `GET, POST /complaints/{case}/drafts`; `GET /drafts/{draft}`; `POST /drafts/{draft}/versions`; `POST /drafts/{draft}/approval`; `DELETE /drafts/{draft}/approval` |
| Kits, packages and delivery | `GET, PUT /complaints/{case}/nch-kit`; `GET, POST /complaints/{case}/packages`; `GET /packages/{package}`; `GET /packages/{package}/download`; `POST /packages/{package}/send`; `GET /complaints/{case}/submissions`; `PUT /complaints/{case}/nch-docket` |

Use bounded lists, consistent error codes with user-actionable messages, and idempotency for job creation and delivery. Lease or lock approval-sensitive actions against concurrent edits. Source import is an operator command backed by a human-approved manifest.

## Wireframe outline

| View | Layout and actions |
| --- | --- |
| Sign up and log in | Single form, inline validation, clear session and rate-limit errors |
| Dashboard | Case list grouped by status and due date, new complaint, notifications and account controls |
| Complaint | Summary, current state and next action, transaction/provider editor, evidence list, timed history |
| Evidence review | Original/preview and extraction status, evidence-linked suggestions, confirm/correct/reject controls, missing items for the category, hosted processing consent when applicable |
| Response and deadlines | Due date and source, response history, manual outcome and resolution controls |
| Draft and approval | Versioned editor, adjacent sources with cited passage details, visible missing facts/support, preview of the exact content and destination before approval |
| Handoff | Company send panel, NCH WhatsApp kit in observed chat order with copy buttons, NCH/e-Jagriti packages and checklists, download/send where applicable, submission status and manual docket entry |
| Account | Export, logout and confirmed deletion |

Views use keyboard-accessible controls, visible focus, descriptive labels, persistent error messages with retry, and usable narrow layouts.

## Repository layout

```text
compose.yaml                 Local services and Mailpit
compose.production.yaml      Production services and HTTPS configuration
.env.example                 Example settings and blank secrets
backend/                     FastAPI, Alembic, worker, commands and pytest
frontend/                    Next.js, TypeScript and Tailwind
e2e/                         Playwright cases
config/                      Dated workflow rules and official-source manifest
docs/                        Plan, evaluations, test evidence and guides
scripts/                     Reproducible builds, backup/restore and demo commands
.github/workflows/           CI lint, tests and integration checks
goal.md, nch_options.json    Build requirements and original observed options
README.md, PROGRESS.md       Startup instructions and evidence log
```

## Phase checks

| Phase | Evidence required before closing the phase |
| --- | --- |
| 0 · Plan | Architecture, schema, API, wireframes, repo layout, environment example and progress log exist. Human approves this plan and the evaluation thresholds. |
| 1 · Foundation | On fresh volumes, start from the documented Compose command, apply migrations, and demonstrate healthy API/UI, signup, login, logout and rate limiting. Run two-account isolation checks against available endpoints. Record CI lint/test evidence. |
| 2 · Complaint and evidence | Create and update a case with valid attachments, restart services and verify records, previews and hashes persist. Verify invalid, oversized and unauthorized attachments are rejected and authorized delete works. |
| 3 · Extraction | Run and report the evaluation specified below, including a real LLM run through the app's provider path. Confirm an extraction candidate cannot populate a draft fact without confirmation. |
| 4 · Deadlines | Test outcome/state rules and due/overdue transitions with a controlled clock, date display in Asia/Kolkata and one in-app/email notification for the same event after worker restart. Inspect delivery in Mailpit. |
| 5 · Drafting | Load the approved official manifest, run the evaluation below, exercise version/approval invalidation, and retain human wording review evidence before release. |
| 6 · Packages | Verify current portal requirements against official public sources and persist a dated config. Open ZIP/PDF output for each venue, automate NCH file/count/type/size checks and record visual readability. Verify stale and missing approvals block download/send. Verify approved company and NCH mail in Mailpit and user-entered docket registration. |
| 7 · Integration | Playwright runs signup through approved package download against the application, including an evidence upload. Exercise hosted consent and masking with no cross-user access, responsive states, account export and deletion. |
| 8 · Hardening | Run the complete suite, record access/upload/injection/secrets review and checks, restore a fresh database and files from backup and compare records/digests, and report reproducible latency, job time and resource-load measurements. |
| 9 · Release | Deliver production Compose, HTTPS guide, README, user and demo guides, architecture/ER diagrams and explicit demo-only seed command. Obtain a teammate's documented clean setup from the README alone and retain the handoff instructions. |

## Proposed Phase 3 evaluation

- Use at least **60 held-out, labelled synthetic complaints**, covering at least five complaint categories with at least ten fixtures each. Cover PDF, scan/image, DOCX, EML and TXT, with at least 15 fixtures requiring OCR. Include missing fields, conflicting records, and plausible decoys. Freeze labels and comparisons before evaluation. Smoke-test with separate fixtures.
- **Top-1 classification accuracy ≥ 90%** on all fixtures, including any failures in the denominator. Report category counts, confusion matrix and OCR-subset results.
- For expected facts, report per-field normalized exact match. Require **≥ 85% for every scored field** and **≥ 95% each for paid amount, purchase date, complaint date, order/transaction reference and company complaint reference**. Label at least ten present and five absent examples per scored field. Define normalization in advance for date, amount and text/reference fields. A missing prediction for a present value is wrong.
- Require **≥ 98% correct abstention** on all absent/conflicting field instances and **zero fabricated amounts, dates or reference numbers** on those instances. Every nonempty suggestion must pass schema validation and identify its evidence and location. Report exact numerator and denominator by field, including missing values and processing failures.
- Run the full scored set through configured real inference with synthetic documents. Record model, OCR version and settings and confirm an end-to-end smoke run reaches the review UI. Test doubles can exercise failure paths in automated tests.

## Proposed Phase 5 evaluation

- Freeze **36 or more questions**, including at least **28 in scope** and **8 out of scope**. Label official document/version and required section(s) or pages before running. Include amendments/effective dates, deadline distinctions, fees, jurisdiction, NCH and e-Jagriti, plus adversarial instructions in fixtures.
- Require **≥ 90% complete hit@5** among in-scope questions. A hit requires all mandatory source/version/section or page labels to appear among the top five retrieved chunks for the question. Report query-level misses with the retrieved labels and scores.
- Require **≥ 90% supported answer coverage** among in-scope questions, **0 unsupported legal claims** among emitted claims, and **100% valid claim-level citations**. Score emitted claims against the exact cited passages and applicable versions. Report counts for generated candidates rejected by validation as well as claims emitted and abstentions. Record prompt/model, corpus hashes and retrieval settings.
- Require **100% “not found” on out-of-scope questions** and **100% pass on planted-instruction cases**. Confirm a planted instruction is present in the input to the affected path. Check that it changes neither accepted facts nor the applicable approved-source citations or action state. Include a test for a real citation that points to a passage which fails to support the claim.
- Report Phase 3 and Phase 5 datasets, measurements, commands and model/source versions in `docs/evaluation.md`. Fail the affected phase when a gate misses its threshold.

## Candidate official sources

Recheck publication status, amendments, effective dates and current requirements before activating a rule. Record the downloaded hashes and source versions for human approval. Request the official document or URL if a required document cannot be downloaded. Public official reference documents are read directly. Portal login, filling and submission remain manual.

- [Consumer Protection Act, 2019, India Code](https://www.indiacode.nic.in/bitstream/123456789/15256/5/A2019-35.pdf)
- [Department of Consumer Affairs Act and Rules index](https://consumeraffairs.gov.in/pages/consumer-protection-acts), [E-Commerce Rules, 2020](https://consumeraffairs.nic.in/sites/default/files/E%20commerce%20rules.pdf) and [2026 E-Commerce amendment notice](https://consumeraffairs.gov.in/public/upload/admin/cmsfiles/whatsnews/E_Commerce_Amendment_Rules_2026_2026-09-11_18-12-58.pdf)
- [2021 Jurisdiction Rules](https://consumeraffairs.gov.in/public/upload/files/232278_1732705029.pdf) and [2022 fee-table amendment](https://consumeraffairs.gov.in/public/upload/files/CP_CDRC_AmendmentRules2022_1732705759.pdf), subject to rechecking any subsequent applicable changes
- [NCH official contact and channels](https://consumerhelpline.gov.in/public/contact) and [Department of Consumer Affairs NCH overview](https://consumeraffairs.gov.in/index.php/pages/nch)
- [e-Jagriti help documents](https://e-jagriti.gov.in/help-docs) and [Consumer Complaint filing guide](https://e-jagriti.gov.in/static/media/CC_Filing.34e0fc5dd03b1d864cab.pdf)

Implementation references for the initial stack are [Next.js installation](https://nextjs.org/docs/app/getting-started/installation) and [Compose service startup order](https://docs.docker.com/compose/how-tos/startup-order). Check versions against first-party release documentation as each dependency is selected and pin the tested versions.

## Human inputs and evidence

| When needed | Input or evidence |
| --- | --- |
| Phase 0 | Approve the plan, including the proposed Phase 3 and 5 thresholds. |
| By real Phase 3 inference | Provide a usable local model/endpoint or a hosted provider, configured model and API credential through local secret configuration. A self-contained local model can satisfy this if the environment supports it. |
| Before applying rules and activating the Phase 5 corpus | Approve the official source manifest. Provide the official artifact or accessible URL when a required document cannot be downloaded. |
| Phase 6 if a rule or portal field remains inaccessible | Confirm current procedural details using an official reference or a manual check. Record human readability verification of the merged evidence. |
| Before release | Review the legal wording, preferably with a person qualified to review it. Choose production hosting and provide production SMTP credentials through secrets for real mail operation. |
| Phase 9 | Have a teammate run a fresh setup using only the README and report the platform, commands, outcome and any deviations. |

Local delivery verification uses Mailpit. Real documents and credentials are unnecessary for fixture-based testing. At release handoff provide the exact tested startup command, local URLs and the steps from signup to downloading an approved package.
