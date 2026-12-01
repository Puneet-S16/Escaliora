# ESCALIORA progress

## Current phase

**Rebuilt Docker showcase passed.** The owner confirmed Docker build and startup. Inspected the 1280 × 2613 dashboard screenshot: the footer follows the content and ends at the page bottom. Updated only the showcase layout test to compare footer and main bounds in document coordinates, with a one-pixel rounding tolerance. Ran `npm.cmd --prefix e2e run showcase` against the already-running rebuilt app. The empty, one-complaint and three-complaint dashboards passed at both 1280 px and 390 px widths. Fresh signup, TXT upload, INR 417 confirmation, worker overdue, cited draft approval, Mailpit send and approved 142,348-byte ZIP download passed (exit 0). The independent README-only teammate walkthrough remains pending.

Dashboard hydration and reduced-motion repair: removed the three reported synchronous effect state updates. The server and hydration render share neutral greeting/name/checklist defaults. Client initialization restores the existing per-account name and checklist keys and calculates the India-time greeting. Reduced-motion CSS shows all guide cards without a reveal animation; step jumps respect the preference. ESLint remains enabled. In the isolated Next.js 16.2.6 frontend copy, npm lint, typecheck, all 7 tests and the webpack production build passed. The requested Docker frontend build was blocked by buildx access denial. The rebuilt Docker showcase has not run; run it only after a successful host rebuild and startup. Phase 9 remains open.

### Final frontend refinement · 1 December 2026

Inspected the running localhost landing view at 1280 and 390 px, DESIGN.md, the prior verification record, workflow code and six reference images. The ALTITUDE GitHub page and requested raw TSX files were unavailable through the browser lookup. Used the supplied behavior description and PNGs. Added a section-bound sticky introduction and measured scroll rail, accessible paragraph text, a final signup CTA, mobile header navigation and a full-height workspace shell. Removed the dashboard heading's guide link. The compact footer links to the signed-in-accessible guide route. Added an empty-state create action and complaint-specific draft/package navigation.

The isolated frontend production build used cached Next.js 16.2.6 with local Inter from the running frontend. Ran npm lint, typecheck, test (7 passed) and build with webpack; corrected the new empty-state callback wiring after the first typecheck. Chromium loaded the new pages and assets from that build; API calls went directly to the existing localhost Docker services. The signup-to-ZIP showcase passed, including actual TXT upload, INR 417 confirmation, worker overdue, approved cited draft, Mailpit send, private preview and 142,345-byte ZIP download. Also checked zero, one and three complaints, direct package navigation, signed-in footer guide navigation, keyboard focus, reduced motion and section switching. The one-complaint footer bottom measured exactly 900 px at the 900 px viewport height. The separate scroll check verified reversible word emphasis and rail fill, desktop columns, and release of the guide heading before the CTA.

Full-page desktop and mobile screenshots: `.evaluation/redesign/78bfc07b-4264-46b5-8bc8-fc931044fcaf/`. Landing scroll recording: `.evaluation/final-refinement/landing-scroll.webm`. Browser runners used: `node frontend/.venv/redesign-check/check-timeline.cjs` and `node frontend/.venv/redesign-check/record-final.cjs`.

Host build verification remains open. Docker engine access was denied to this session. Run `docker compose -p escaliora-phase1 up --build --wait --wait-timeout 300`, then from e2e run `npm ci`, `npx playwright install chromium` and `npm run showcase`. Expect the declared Next.js 16.4.6 production build and the local signup-to-ZIP rehearsal to pass. The independent README-only teammate walkthrough remains pending.

Phases 1–8 are closed under the final local Docker scope. The redesigned Phase 9 frontend passed a local desktop browser rehearsal and mobile layout checks. Verification with the declared Docker dependencies and the final independent README-only setup remain open.

## 1 December 2026 · landing page, live milestones and deadline review

Read DESIGN.md and inspected all six numbered PNG references before editing. Added the signed-out landing page with a labelled sample case, scroll-linked introduction, four-step guide, public footer and sign-in/signup actions. Added workspace guide links, a compact footer, current overdue work under Needs attention, and separate reminder history. The complaint overview connects recorded milestones, the active IST deadline and the next workflow action. The package screen explains preview, approval, ZIP download and manual submission. No backend or API changes were required.

| Command or check | Observed result |
| --- | --- |
| `npm.cmd test --prefix frontend` | 7/7 passed, including deadline activity, optional stages and absence of invented timestamps. |
| `npm.cmd run lint`, `npm.cmd run typecheck`, `npm.cmd run build -- --webpack` in the isolated frontend copy | All passed. The cached Next.js 16.2.6 production build generated the home, guide, health and private upload routes. It bundled the Latin Inter file retrieved from the running app's static assets. The release source imports the Fontsource package. |
| `node --check e2e/showcase.cjs` and `node frontend/.venv/redesign-check/check-timeline.cjs` | The latter runs the showcase script in Chromium, loading the new frontend pages/assets from the isolated production build and leaving all API requests on the running localhost Docker stack. Fresh signup, TXT upload, manual INR 417 confirmation, overdue worker transition, cited draft approval, Mailpit demonstration send, private preview and approved ZIP download passed. The final ZIP was 142,352 bytes. |
| Desktop and mobile checks | Checked 1280 and 390 px widths, keyboard skip navigation and visible focus, bundled Inter loading, guide navigation, scroll-linked highlighting and static reduced-motion text. The new complaint had no deadline. Awaiting reply showed an exact IST date and “Due in 2 days”. Changing the deadline to yesterday led to overdue and escalation. After sending, the past deadline and reminder appeared as history. Earlier citations and evidence remained accessible. |
| `docker compose --progress plain -p escaliora-phase1 build frontend` | Denied access to Docker buildx. The new source still needs the host image build with Next.js 16.4.6 and the declared Fontsource dependency. |

Saved 32 synthetic screenshots in `.evaluation/redesign/1fff6b98-1732-4c41-aa45-6e6228ce979c/`, including the full landing page, empty and populated dashboards and isolated milestone tracks at both widths.

**Next action.** From the project root run `docker compose -p escaliora-phase1 up --build --wait --wait-timeout 300`. From e2e run `npm ci`, `npx playwright install chromium` and `npm run showcase` on the default localhost URL. The final Phase 9 gate remains an independent teammate setup and signup-to-download walkthrough using only README.md.

## 1 December 2026 · local dashboard redesign

**Host build follow-up.** The owner reported lint, TypeScript and all four frontend tests passed in Docker. Next.js 16.4.6 then failed to resolve the layout import `@fontsource-variable/inter/latin.css`. Replaced it with the variable-weight entry `@fontsource-variable/inter/wght.css` documented in the [published Inter package](https://www.npmjs.com/package/@fontsource-variable/inter). The body already requests Inter Variable. The frontend build context contains package.json with Next.js 16.4.6 and Fontsource ^5.2.0. There is no frontend package-lock.json, so the Dockerfile uses npm install. The e2e lockfile is outside the image build context. The failed log did not identify the installed Fontsource patch version. The next image build prints both installed versions and the resolved CSS file before compiling. The browser rehearsal now checks that a Latin Inter Variable face actually loads.

After the edit, `npm.cmd test` passed 4/4 and `node --check e2e/showcase.cjs` passed. `docker compose --progress plain -p escaliora-phase1 build frontend` was blocked by denied access to Docker buildx. The engine pipe also denied `docker compose -p escaliora-phase1 ps`. Fontsource was absent from the local npm cache and the local npm registry request returned EACCES. The corrected Next.js 16.4.6 build and showcase remain pending on the host. Run the frontend build command above, then `docker compose -p escaliora-phase1 up --wait --wait-timeout 300`, followed by `npm run showcase` from e2e. Keep Phase 9 open through the rebuilt showcase and the subsequent README-only teammate check.

Read DESIGN.md, the existing Next.js routes, shared styles and workflow components. Updated signup and login, the account menu, complaint register and reminders, create/edit form, status and deadline display, evidence upload feedback, source/draft review, Mailpit review and package preparation. The complaint detail now has Overview, Evidence, Escalation draft and Case packages. The latest saved citations can be read after sending. Leaving the evidence, draft or package section keeps the mounted review available when returning. The overview retains timeline history and the existing state-dependent actions. Source selection, version approvals and the local manual workflow still use the existing API. Deadline dates come from the private detail endpoint because the paginated list returns summaries.

The browser rehearsal now checks the populated overdue register, source citations after sending, earlier evidence and the approved download after switching sections. It saves synthetic screenshots at 1280 × 900 and 390 × 900. Updated the README walkthrough and added explicit TypeScript verification to the frontend Docker build.

| Check actually run | Result |
| --- | --- |
| `npm.cmd test` in frontend | 4 upload tests passed. |
| `npm.cmd run lint`, `npm.cmd run typecheck`, `npm.cmd run build -- --webpack` in the isolated frontend copy | Lint and TypeScript passed. Production build compiled and generated the app, health and evidence routes. The first build hit a byte-order mark in the temporary manifest; rewriting that manifest fixed it. |
| `npm.cmd run showcase` in e2e with SHOWCASE_URL set to the isolated local server | Passed signup, manual entry, upload, INR 417 confirmation, overdue transition, cited Version 2 approval, Mailpit capture and retrieval, evidence preview, and approved 142,347-byte ZIP download. Fixed an exact-match selector for the back button and reran from a new account. |
| Playwright viewport and keyboard checks | Seven screens at both widths had no horizontal page overflow. Inspected the populated desktop register and mobile screenshots. Mobile keyboard check passed for the visible skip-link focus, workspace target and next focus on the email field. Screenshots: `.evaluation/redesign/73356260-4268-4bb9-ab9e-5bde8a829bf5/`. |

**Verification environment.** Docker engine access was denied (`docker compose ls --quiet`). The existing localhost image returned 404 for the manual draft route. The npm registry connection was denied during `npm.cmd install`. Used cached Next.js 16.2.6 and its ESLint integration for the temporary build, with the system font fallback. The release declares Next.js 16.4.6 and bundles Inter via Fontsource. The browser used the current FastAPI code, a fresh isolated SQLite database, private file storage, the bundled reviewed corpus and the deadline worker scan. A test-only adapter delivered the approved demonstration email to the local Mailpit HTTP API and checked the captured message, since container SMTP is private. No Gemini calls or customer data were needed.

**Next host check.** From the project root run `docker compose -p escaliora-phase1 up --build --wait --wait-timeout 300`. The frontend build runs lint, typecheck, tests and the production build. Run `npm ci`, `npx playwright install chromium` and `npm run showcase` from e2e against the rebuilt default localhost URL. Confirm the bundled Inter face and normal PostgreSQL/Mailpit SMTP path. Then have a teammate follow only the README from a fresh checkout and report whether the downloaded complaint PDF and annexure match the entered facts and uploaded file. Phase 9 remains open.

## 1 December 2026 · final local release scope and verification

- The owner chose a strictly ₹0 showcase on the computer running Docker. This supersedes all hosting, Netlify, publication and desktop-off work below. Mail is captured locally. Government handoff is manual. Real complaints use manual fact confirmation, user-selected official passages and versioned draft and package approvals.
- Reused the Phase 7 browser result (fresh signup, actual TXT receipt, overdue worker transition, cited escalation, Mailpit and 142,540-byte ZIP) and local Phase 8 evidence (90/90 Docker tests, valid and invalid uploads, authorized deletion, session and evidence persistence after restart, isolated backup restore including all evidence hashes). These are host results for the earlier image.
- Removed model settings from the normal Compose services and blocked the analysis preview/run and draft preview/generate routes at the web API. The synthetic-only Compose evaluator has its own entry point and benchmark mount. The frozen manifest and per-document hashes gate benchmark inputs. No Gemini call or paid service was used for this release check.
- Migration 0010 installs a public reference manifest only. Customer tables start empty. Independently regenerated the selected passages from the hash-checked Phase 5 source report and selection using app.index_sources.select_passages: 40/40 passages and metadata match across 14 documents. The original vector corpus is e9118dffd5fa. The offline catalog checksum begins 7e3702abe814 and covers the excerpt text as well as the manifest. Activation is per user. Normal startup needs neither source staging nor a downloaded embedding model.
- The new normal-input regression signs up, uploads an actual TXT receipt outside the benchmark, confirms INR 683.50 and LOCAL-784 by editing the complaint, records rejection, selects and approves the sources, and saves a cited refund draft. An unknown citation was rejected, all four hosted-model routes returned HTTP 403, and pre-approval downloads were blocked. Opened both downloaded ZIPs in the test and checked PDF text for the reference, amount, requested refund, cited passage and receipt contents. This ran on an isolated SQLite test database with SMTP delivery replaced in-process. Live PostgreSQL/Mailpit evidence is recorded separately above.
- Added the local PowerShell startup, signup-to-download guide, architecture/ER diagrams, backup commands and optional browser rehearsal to README.md. Updated e2e/showcase.cjs to exercise manual entry and citation selection. Both ZIPs include the approved draft and a handoff checklist. In the NCH ZIP the supporting evidence PDFs remain under attachments/.

| Command run in this session | Evidence |
| --- | --- |
| `.\backend\.venv\Scripts\python.exe -m pytest backend/tests/test_manual_showcase.py -q -p no:cacheprovider` | 1 passed, including both filing packages. |
| `.\backend\.venv\Scripts\python.exe -m pytest backend/tests -q -rs -p no:cacheprovider` | 88 passed, 3 environment skips in 20.63 s. Skips cover Compose PostgreSQL/Mailpit, pgvector and container Tesseract. |
| `ruff check --config backend/pyproject.toml backend scripts` and `ruff format --check --config backend/pyproject.toml backend scripts` | Passed. 61 files formatted. |
| `node --test frontend/tests/evidence-upload.test.mjs` and `node --check e2e/showcase.cjs` | 4/4 upload checks passed. Browser script parsed. |
| `node frontend/.venv/frontend-types/node_modules/typescript/lib/tsc.js --project frontend/.venv/frontend-types/tsconfig.json --pretty false` | Passed against the updated app and library files in the cached frontend type-check directory. |
| `.\.venv\Scripts\alembic.exe heads` from backend | 0010_manual_catalog is the single head. |
| `docker compose -p escaliora-phase1 config --quiet` and the same check with `-f compose.yaml -f compose.synthetic.yaml` | Both resolved. A separate Python check of resolved configuration confirmed zero LLM variables on normal services and only the benchmark mount with no database credentials on the evaluator. Credentials were never printed. |
| `docker compose ls --quiet` | Docker engine pipe access denied in this session. The revised image and browser rehearsal still need host execution. |

**Next action.** A teammate should start a fresh checkout using only the README on a Docker host, complete the five-minute demonstration and report whether the downloaded complaint PDF and annexure matched their inputs. Run the documented test profile and optional browser rehearsal there to verify the final rebuilt image. Keep existing project volumes intact. Record those results here before closing Phase 9. No hosting account, publication approval, API key or personal evidence is needed for that check.

## 2026-11-28 · Phase 0

### Completed work

- Read `goal.md` and `nch_options.json`. Recorded the two distinct observation dates, partial WhatsApp option coverage, exact manual fallback and copy-value rules.
- Wrote `docs/build-plan.md` with architecture, schema, routes, wireframes, repo layout, phase evidence, human inputs and proposed Phase 3/5 thresholds.
- Added `.env.example` with blank credentials and Mailpit defaults, plus initial ignore rules. Planned hosted consent and masking at the provider boundary starting in Phase 3.
- Identified candidate official publications from India Code, the Department of Consumer Affairs, NCH and e-Jagriti. The corpus is pending verification, download and human approval. Identified a 2026 e-commerce amendment notice whose commencement and applicability must be verified before enabling presets.

### Commands and results

| Command | Observed result |
| --- | --- |
| `rg --files --hidden -g '!.git' -g '!.venv' -g '!node_modules'` | Initially found only `goal.md` and `nch_options.json`. |
| `Get-Content -Raw -LiteralPath goal.md`, `Get-Content -Raw -LiteralPath nch_options.json` | Read both inputs. |
| `Get-Content -Raw -LiteralPath 'C:/Users/spune/.codex/plugins/cache/openai-curated-remote/sites/1.1.7/skills/sites/SKILL.md'` | Checked local repository workflow. |
| `Get-ChildItem -Force` and `Get-Command git,docker,node,npm,python,py,wsl -ErrorAction SilentlyContinue` | Confirmed initial workspace contents and located each command. |
| `git status --short`, `git version` | No repository initialized. Git 2.54.0.windows.1 is installed. |
| `node --version`, `python --version` | Node v24.15.0 and Python 3.12.10. |
| `docker compose version` | Compose v5.7.1. Docker config read returned access denied. |
| `docker info --format '{{.ServerVersion}} {{.OSType}}'` | Docker engine pipe permissions denied. |
| `docker --host 'npipe:////./pipe/dockerDesktopLinuxEngine' info --format '{{.ServerVersion}} {{.OSType}}'` | Docker Desktop Linux engine pipe permissions denied. |
| `wsl --list --verbose` | WSL enumeration denied by the service in this session. |
| `git init -b main` | Initialized the repository on `main`. |
| `python -` (inline artifact check) | Passed plan-section, all 10 phase rows, proposed thresholds, 26 unique environment entries, blank credentials, Mailpit/demo defaults and observed NCH data checks. |
| `git add -- goal.md nch_options.json docs/build-plan.md .env.example .gitignore PROGRESS.md` | Failed to create `.git/index.lock` because of workspace permissions. Files remain available on disk. |

### Blockers and next action

- Phase 0 is closed with the user's approval. Phase 1 starts with the foundation and checks below.
- Git staging and commits require write access to `.git`. Keep changes and verification evidence on disk while access is restricted.
- The real LLM run, official-corpus approval, release wording review, production hosting/SMTP configuration, human readability and teammate clean setup are pending at their respective phases.

## 2026-11-28 · Phase 1

### Completed work

- Implemented FastAPI signup, login, logout and current-account routes, with Argon2id, keyed session-token digests, isolated account lookups, origin validation, and database-backed credential and peer rate limits.
- Implemented the Next.js account screens, same-origin API rewrite and frontend readiness endpoint. Added pgvector PostgreSQL, Alembic migration, API/frontend health checks, local Mailpit and the PostgreSQL test service to Compose.
- Added the README startup, the HTTP smoke check, the backend test suite and a CI workflow for a fresh Compose build, Python/frontend lint and the real PostgreSQL and HTTP checks. No CI run is available in this workspace.
- Checked first-party release references for [Next.js](https://github.com/vercel/next.js/releases/tag/v16.4.6), [React](https://github.com/react/react/releases/tag/v19.3.1), [Alembic](https://pypi.org/project/alembic/1.18.5/), [pytest](https://pypi.org/project/pytest/9.2.0/), [pgvector](https://github.com/pgvector/pgvector#docker) and [Mailpit](https://mailpit.axllent.org/docs/install/docker/).

### Commands and results

| Command | Observed result |
| --- | --- |
| `docker version`, `docker compose ls`, `docker compose up --build --wait --wait-timeout 150` | Docker client is present. Every runtime check returned permission denied for the Docker engine pipe. No services started. |
| `python scripts/init_env.py` and `git check-ignore .env` | Created local credentials without printing them. Confirmed `.env` is ignored. |
| `docker compose config --quiet`, `docker compose --profile test config --quiet`, `docker compose config --services` | Compose parsed development and test definitions and listed the expected development services. Docker config access warning remains. |
| `npm.cmd view next version --fetch-retries=0 --fetch-timeout=8000`, `python -m pip index versions fastapi --retries 0 --timeout 7` | This session could not reach package registries. |
| `npm.cmd install --package-lock-only --no-audit --no-fund --fetch-retries=0 --fetch-timeout=7000` and `npm.cmd install --offline --package-lock-only --no-audit --no-fund` | Online registry request was denied. The offline install lacked matching package metadata. No production lockfile was generated. |
| `python -m unittest discover -s tests -v` in `backend` | Initially 4 passed and 1 errored in a fixture that passed a string where SQLAlchemy expected a UUID. Fixed the fixture and reran all 5 successfully. Added two more checks below. |
| `.venv\Scripts\python.exe -m pip install --no-index --find-links .venv/wheels alembic==1.18.5 pytest==9.2.0` from `backend` | Installed pinned Alembic and pytest from the existing pip cache after correcting the cached Colorama wheel's platform tag in the scratch copy. |
| `.venv\Scripts\python.exe -m pytest -p no:cacheprovider` from `backend` | 7 passed on an isolated SQLite test engine. Covered password hashes, readiness, cross-account reads and logout, cookie flags and expiry, CSRF, mailbox limits and untrusted forwarding headers. The runtime and CI integration use PostgreSQL. |
| `.venv\Scripts\python.exe -m alembic upgrade head --sql` from `backend` | Produced PostgreSQL SQL for the pgvector extension, tables, constraints, indexes and migration revision. SQL was generated offline. |
| `python -m ruff check --config backend/pyproject.toml backend scripts`, `python -m ruff format --check --config backend/pyproject.toml backend scripts`, `python -m compileall -q backend scripts` | Passed after correcting formatter and first-party import configuration. |
| `node .venv/frontend-types/node_modules/typescript/lib/tsc.js --project .venv/frontend-types/tsconfig.json --pretty false` from `frontend` | Passed source type checking in an ignored scratch directory using cached Next 16.2.6 declarations. Patched Next 16.4.6 production build and ESLint remain unverified. |
| `python scripts/smoke_foundation.py` | Connection refused at the frontend health endpoint because Compose could not start. |
| `git add -- .env.example .gitignore PROGRESS.md README.md backend compose.yaml docs frontend scripts .github` | Git still cannot create the index lock. Changes saved on disk. |

### Host verification

The user confirmed all four requested commands passed in the isolated `escaliora-phase1` Compose project. This is user-reported host evidence. The referenced terminal attachment was not available in the conversation or workspace view.

| Command reported by the user | Reported result |
| --- | --- |
| `docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150` | Fresh named project built and started successfully. |
| `python scripts/smoke_foundation.py` | Browser-facing HTTP startup and account-isolation smoke check passed. |
| `docker compose -p escaliora-phase1 exec -T db createdb -U escaliora escaliora_test` | Dedicated PostgreSQL test database created successfully. |
| `docker compose -p escaliora-phase1 --profile test run --build --rm tests` | Tests ran successfully against PostgreSQL. |

Phase 1 is closed. The earlier Docker access failure in the agent session no longer blocks this phase.

The agent also reran `python scripts/smoke_foundation.py` against the running host project and observed a passing frontend health, signup, isolation, logout and login check. The Compose engine API still denied access from the agent session.

### Follow-up

- Produce the frontend lockfile once the pinned release and its transitive dependencies are reachable. Local cache contains the older Next.js declarations used for the supplemental check.
- The Git index remains read-only in this session.

## 2026-11-28 · Phase 2

### Completed work

- Implemented owned complaint create/list/read/update/delete with provider, exact decimal transaction data, complaint and purchase dates, references, optional purchase location and configurable response deadline. Stored deadlines in UTC and displayed them in India time. Added an evidence index and paginated timeline.
- Added bounded raw-byte upload, signature and parser validation, SHA-256, private original-file storage with a named Compose volume, PDF/image raster previews and EML/TXT/DOCX text previews. File reservation and cleanup state is durable. Browser responses use ownership checks and disable caching. Requests never send documents to external services.
- Added the Phase 2 migration, backend regression tests, the browser-facing Compose smoke script, corresponding CI coverage and README steps.
- Checked the first-party references for [PyMuPDF](https://pypi.org/project/PyMuPDF/1.28.2/), [Pillow](https://pypi.org/project/Pillow/13.0.0/), [python-docx](https://pypi.org/project/python-docx/1.2.0/) and [lxml](https://pypi.org/project/lxml/6.1.3/).

### Commands and results

| Command | Observed result |
| --- | --- |
| `docker compose -p escaliora-phase1 ps -a` and `python scripts/smoke_foundation.py` | Docker API permission denied. The independent HTTP auth smoke check passed on the user's running Phase 1 build. |
| `.venv\Scripts\python.exe -m pip install --no-index --find-links .venv/wheels pymupdf==1.28.2 python-docx==1.2.0 lxml==6.1.3` from `backend` | Installed the pinned document libraries from cached wheels. |
| `.venv\Scripts\python.exe -m pytest -p no:cacheprovider` from `backend` | 14 passed, including 7 Phase 2 checks with the real parsers, private filesystem and persistent SQLite test database. Covered complaint CRUD, denied reads and writes across all Phase 2 routes, five formats and safe previews, hashing, invalid and oversized streamed uploads, failed-write retry and simulated application restart and cleanup. |
| `.venv\Scripts\python.exe -m alembic upgrade head --sql` from `backend` | Generated PostgreSQL SQL through `0002_cases_evidence`. Live PostgreSQL application remains to be verified on the updated stack. |
| `python -m ruff check --config backend/pyproject.toml backend scripts`, `python -m ruff format --check --config backend/pyproject.toml backend scripts`, `python -m compileall -q backend scripts` | All passed. |
| `node .venv/frontend-types/node_modules/typescript/lib/tsc.js --project .venv/frontend-types/tsconfig.json --pretty false` from `frontend` | Passed using cached Next.js type declarations in the ignored scratch directory. The actual Phase 2 image build remains pending. |
| `docker compose --profile test config --quiet` | Compose parsed the test profile and private volume definitions successfully. |
| `docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150` | Docker engine pipe permission denied. Agent-side HTTP check of `/api/v1/complaints` returned 404, consistent with the host still serving Phase 1. |
| `python scripts/smoke_evidence.py --help` | The host verification script starts and documents the available options. The full Compose restart check needs an upgraded stack. |
| `git add -- .github README.md PROGRESS.md backend compose.yaml frontend scripts` | Git index lock creation denied again. Files are saved on disk. |

### Blockers and next action

- Fix the oversized-upload failure through the public HTTP entry point. Rebuild the affected services and rerun the Compose smoke test through its restart and deletion assertions before closing Phase 2.

### Docker host transcript

| Command shown in the transcript | Observed result |
| --- | --- |
| `docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150` | Build finished successfully, including frontend ESLint and Next.js build. PostgreSQL, Mailpit, API and frontend became healthy. The migration service exited and the private evidence volume was created. |
| `docker compose -p escaliora-phase1 --profile test run --build --rm tests` | `14 passed, 1 warning in 4.10s` against PostgreSQL on Linux. The warning concerned Starlette TestClient's HTTPX dependency. |
| `python scripts/smoke_evidence.py --project escaliora-phase1` | An oversized evidence POST returned HTTP 500 where the check expected 413. The smoke test exited before restarting the stack. |

### Upload fix and verification

- Reproduced that the running pre-fix frontend accepted 32 bytes and timed out on a valid 11 MiB request. Reviewed the pinned [Next.js request-body implementation](https://raw.githubusercontent.com/vercel/next.js/v16.4.6/packages/next/src/server/body-streams.ts). The ordinary external rewrite uses the cloneable body path, whose default cap is 10 MiB.
- Routed the evidence upload through a dedicated Next.js handler that streams to the private API. It returns 413 before forwarding a declared oversize and enforces the same cap as the API when reading chunked requests. The API retains authentication, complaint ownership, format, size and SHA-256 checks. Evidence listing keeps its ordinary URL and cookie validation.
- `npm.cmd test` passed 4 tests with real loopback HTTP upstreams for the 413 preflight, chunked caps, full bytes and digest for an 11 MiB upload, cookie/origin forwarding and 415 propagation. The tests now run in the frontend image build.
- A supplementary local Next.js App Router test with cached 16.2.6 and a test HTTP upstream passed the 413 response, full 11 MiB digest, list pagination and auth fallback rewrite. TypeScript checked the source with the same cached Next.js declarations. The pinned Docker build remains the end-to-end check.
- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider` from `backend` passed all 14 tests. `docker compose --profile test config --quiet` passed. Retried `docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150` and still received permission denied on the Docker engine pipe.

### Independent Phase 3 preparation

- Added `scripts/prepare_phase3_fixtures.py`, `scripts/score_phase3.py` and `docs/evaluation.md` while the Docker rerun was pending. Phase 2 remains open and the Phase 3 application work stays gated on the Compose check.
- Ran `backend\.venv\Scripts\python.exe scripts/prepare_phase3_fixtures.py --output .evaluation/phase3` and again with `--output .evaluation/phase3-repro`. The two manifests matched. An inline audit checked all 78 document digests, real format parsing, 60 labels, six categories, 20 OCR-required fixtures, 18 conflicting labels and eight scored fields. The generated files are ignored by Git.
- An inline scorer test exercised expected success, missing output, invalid evidence, fabricated amounts and incorrect categories using synthetic test responses. The real OCR and LLM evaluation is pending.

## 2026-11-28 · Phase 2 closure and Phase 3 start

The user verified the rebuilt application on the Docker host. The earlier smoke run returned HTTP 500 for an oversized upload and failed. The subsequent rebuilt run passed the full evidence smoke test. Invalid and oversized uploads were rejected. The complaint, deadline, session, evidence hash and private preview survived a Compose restart. Authorized deletion passed. The final result is user-reported. The earlier transcript supplies the build and pytest output.

| Host command | Evidence |
| --- | --- |
| `docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150` | Build completed, migration exited and Mailpit, database, API and frontend reported healthy. |
| `docker compose -p escaliora-phase1 --profile test run --build --rm tests` | 14 passed, one Starlette TestClient deprecation warning, 4.10 s. |
| `python scripts/smoke_evidence.py --project escaliora-phase1` | Rebuilt host run passed per user confirmation above. |

Phase 2 verification blocker resolved. Phase 3 started under existing approval. Next action is to connect local evidence extraction and verify it against synthetic fixtures.

## 2026-11-28 · Phase 3 implementation and verification

Implemented page-local PDF, email, DOCX and text extraction and Tesseract OCR for images and scan-only PDF pages. Added English Tesseract to the Docker runtime. Implemented the OpenAI-compatible inference path, source and quote checks, redaction, exact-request preview, single-use consent and cancellation, schema-validated category and field suggestions, document summaries and a missing-evidence checklist. The owner can reopen pending suggestions, correct, confirm or reject them. Only confirmation writes the value to the complaint. Added the consent and extracted fact migration and a frozen-corpus evaluator with a local destination restriction.

| Command run | Result |
| --- | --- |
| `docker compose -p escaliora-phase1 ps` | This session cannot access the Docker engine named pipe. |
| `docker compose -p escaliora-phase1 config --quiet` | Compose validation exited 0. Docker config read warning. |
| `ruff check backend` | Passed. |
| `backend/.venv/Scripts/python.exe -m pytest backend/tests -q -p no:cacheprovider` | An intermediate run caught masking that merged a paid amount with a card on the following line. Corrected the masking order. Final local run: 18 passed, 1 skipped in 5.30 s. Skip is the real Tesseract test because the local Windows executable is unavailable. Tests exercise ownership, changed/cancelled/replayed consent, private extraction, review isolation and provider transport using a local test server. |
| `node frontend/.venv/frontend-types/node_modules/typescript/lib/tsc.js --project frontend/.venv/frontend-types/tsconfig.json --pretty false` | Exit 0 after copying the updated components into the existing scratch type-check project. Production frontend build remains a Docker-host check. |
| `.\.venv\Scripts\python.exe -m alembic upgrade head --sql` (backend) | Generated PostgreSQL DDL through 0003, including analysis requests and extracted facts. Live PostgreSQL migration remains a host check. |
| Inline Python fixture audit via `backend/.venv/Scripts/python.exe -` with `PYTHONPATH=backend` | Verified all 78 evidence hashes, inspected the formats and extracted text from all 58 native-text documents. The 20 scan/image documents await the real OCR run. |
| `backend/.venv/Scripts/python.exe -m app.evaluate .evaluation/phase3` with `PYTHONPATH=backend` | Stopped before inference because LLM_BASE_URL and LLM_MODEL were unconfigured. No accuracy measurements or real-model success claimed. |

**Next action.** Configure a Docker-reachable local model endpoint and installed model name in the workspace .env. Run the host checks in docs/evaluation.md and record the real metrics and review-screen smoke. Phase 3 remains open. Later phases and the package-download handoff remain pending.

## 2026-11-28 · Gemini configuration and benchmark

Checked the provider switch in backend/app/inference.py and Compose environment wiring. The supported values are local and hosted. Configured the workspace .env for hosted Gemini 3.5 Flash-Lite at Google's exact OpenAI-compatible URL, leaving the API key for the user to enter. Confirmed .env is git-ignored. Google's public model and pricing pages list this model. Authenticated access, live output quality and project quota remain unverified.

Updated the frozen-corpus evaluator with an independent one-request synthetic smoke gate, Gemini JSON mode through the app's inference interface, bounded rate-limit retries and per-case result checkpoints. Persistent rate limits stop further sends and retain every remaining fixture in the evaluation denominator. Interactive processing still requires approval of the masked request. Updated docs/evaluation.md with configuration and Docker execution instructions.

| Command run | Result |
| --- | --- |
| `ruff check backend` | Passed. |
| `backend/.venv/Scripts/python.exe -m pytest backend/tests -q -p no:cacheprovider` | 20 passed, 1 skipped in 6.10 s. The skip is the local Tesseract check. Simulated-provider tests covered the smoke gate, retries and all 60 outcome slots. |
| `docker compose -p escaliora-phase1 config --quiet` | Exit 0 with Docker config read warnings. |
| `git check-ignore .env` | Returned .env. |
| `backend/.venv/Scripts/python.exe -m app.evaluate .evaluation/phase3 --smoke-only` with Gemini settings and an empty key | Exited before network access with the instruction to set LLM_API_KEY locally. |

Next action is to enter LLM_API_KEY in the local .env, then run the authenticated synthetic smoke and, if successful, the 60-case evaluation with Docker OCR. Phase 3 is open.

## Phase 3 · Gemini smoke after local key entry

Loaded the LLM settings from the workspace .env into the smoke process without displaying credentials. Ran `backend/.venv/Scripts/python.exe -m app.evaluate .evaluation/phase3 --smoke-only`. The key-presence check passed. The process failed before receiving a provider response. A credential-free Python socket probe to generativelanguage.googleapis.com:443 returned Windows error 10013 (socket access denied). `docker compose -p escaliora-phase1 ps` also reported access denied on the Docker engine named pipe.

Separated transport errors from invalid model output in the inference interface, then repeated the smoke command. It returned the provider connectivity error and wrote the failed smoke outcome. `ruff check backend` passed. `backend/.venv/Scripts/python.exe -m pytest backend/tests -q -p no:cacheprovider` returned 20 passed, 1 skipped in 5.70 s (local Tesseract check).

Next action is to run the evaluator on the Docker host with network access. The default evaluation command runs the independent receipt first and continues only on success. No scored cases ran in this session. Phase 3 remains open.

## Phase 3 · Diagnosing the Gemini synthetic smoke rejection

The user reported a successful Docker build and a failed smoke. Inspected .evaluation/phase3/smoke.json. The previous runner kept only its generic error, with no completion or rejected field. The exact cause of that host response is undetermined.

Replaced the shared catch-all with separate transport, HTTP/authentication/model, response envelope, content JSON, schema, evidence, and smoke assertion diagnostics. Only the fixed synthetic receipt captures sanitized response text and exact validation details. Provider headers and free-form HTTP errors are excluded. Gemini requests now include an explicit structured response schema with the allowed fact and source keys. The instructions specify numeric amount text, exact quotes and missing-value handling. Existing server-side evidence checks still apply.

Ran `ruff check backend` (passed), `backend/.venv/Scripts/python.exe -m pytest backend/tests -q -p no:cacheprovider` (30 passed, one local Tesseract skip in 6.28 s) and `Get-FileHash .evaluation/phase3/labels.json -Algorithm SHA256` (matched the pinned manifest). Regression cases distinguish malformed envelopes, invalid completion JSON, schema errors, unsupported quotes, invalid amounts, and HTTP statuses. Tests used simulated responses. No live success is claimed.

Next action is the Docker-host --smoke-only command in docs/evaluation.md. The previous live failure artifact has been preserved for the rerun. The 60-case run remains pending.

## Phase 3 · Live Gemini smoke passed; full benchmark pending

The user ran the independent synthetic smoke on the Docker host. Inspected the resulting `.evaluation/phase3/smoke.json` with `Get-Content -Raw` and `ConvertFrom-Json`: passed=true, model=gemini-3.5-flash-lite. The live result passed category, amount and source-evidence validation. `Get-FileHash .evaluation/phase3/labels.json` matched the frozen SHA-256 (7387536fa7aedf76dc6d8d31926aa572649fe44deada3b5ec9a3b29cb7843058).

`Get-ChildItem .evaluation/phase3 -File -Name` showed labels.json and smoke.json only. `docker compose -p escaliora-phase1 ps` returned access denied on the Docker engine pipe, so this session could not launch the batch. Next host commands, in order, from the workspace:

```powershell
docker compose -p escaliora-phase1 run --rm --no-deps -v "./.evaluation/phase3:/bench" api python -m app.evaluate /bench
.\backend\.venv\Scripts\python.exe scripts/score_phase3.py .evaluation/phase3/labels.json .evaluation/phase3/predictions.json --report .evaluation/phase3/report.json
```

Run the scorer after the evaluator accounts for all 60 cases. Phase 3 remains open pending measured threshold results, real OCR verification and the interactive review-screen check.

## Phase 3 · First 60-case failure audit and targeted verification

Inspected run.json, predictions.json, report.json and all four primary/duplicate document pairs. The original checkpoint has 13 valid responses, one exhausted 429 on synthetic-014 and 46 subsequent unattempted cases. No other case-level HTTP, timeout, schema or evidence rejection was recorded. Recorded all field denominators, OCR errors, four conflicting values and the noncritical false product suggestion in docs/evaluation.md.

Implemented conflict abstention after quote validation, clarified product-name instructions, and separated OCR raster resolution from the preview. Added paced rate-limit handling, named checkpoints, per-case attempt histories, selective retries and configuration-checked resume. Existing successes and the original baseline are preserved. The scorer now adds conditional field accuracy while retaining the full-corpus gates.

Commands and results:
- Inspected JSON using PowerShell and inline Python. Compared native EML/PDF text and duplicate TXT files; viewed the original PNG and a local render of the scanned PDF.
- Ran the unchanged baseline predictions through `backend/.venv/Scripts/python.exe scripts/score_phase3.py .evaluation/phase3/labels.json .evaluation/phase3/predictions.json --report .evaluation/phase3/audit-report.json`; the baseline fails. Manifest SHA-256 matched the original.
- Ran an inline Python replay through parse_analysis using the four saved critical predictions. Cases 001, 007, 010 and 013 all abstained. This did not make provider calls or rerun OCR.
- `ruff check backend scripts/score_phase3.py` passed. `backend/.venv/Scripts/python.exe -m pytest backend/tests -q -p no:cacheprovider`: 31 passed, one local Tesseract skip, 6.65 s.
- `docker compose -p escaliora-phase1 ps` reported Docker named-pipe access denied. Next action is the seven-case real OCR/Gemini subset in docs/evaluation.md. Inspect those results before any new full benchmark. Phase 3 remains open, including interactive review verification.

## Phase 3 · Live remediation-01 subset

Inspected the run checkpoint, smoke and predictions. Ran an inline Python audit with `backend/.venv/Scripts/python.exe -` calling `scripts.score_phase3.score` on precisely the seven selected frozen fixtures. Verified the manifest SHA-256 and the checkpoint/prediction match. Wrote .evaluation/phase3/runs/remediation-01/subset-report.json. Gemini 3.5 Flash-Lite and Tesseract 5.3.0 processed all seven on the first attempt. The smoke passed.

Classification 7/7, OCR classification 4/4. All four critical conflict abstentions passed (001 purchase date, 007 order reference, 010 complaint date, 013 company reference). Product-name abstention passed in 002 and 010. Seller contact matched 0/4 OCR documents and 3/7 overall. Other errors: 001 order reference has an extra space, 012 company reference has an extra space, and 007 incorrectly uses the duplicate document's case identifier for an absent seller complaint reference. Overall correct abstentions 10/11, fabricated critical values 1, invalid suggestions 0. The subset fails. Phase 3 stays open. Next action is to verify OCR identifier transcription and require evidence of a seller complaint reference before accepting that field, then repeat affected checks before a full run.

## Phase 3 · Remediation-02 implementation ready for host subset

Added two-pass local OCR, private OCR snapshots with evidence/page provenance, field-specific spacing checks and conservative abstention for uncertain identifiers. Updated the reviewer to require explicit transcription and provide a source-page link. Added seller-issued complaint-reference validation in the shared app/benchmark path. Added selection-matched scoring for an exact comparison with remediation-01. Benchmark labels, original results and acceptance gates were preserved.

- Ran `ruff check backend scripts/score_phase3.py` successfully.
- Ran `backend/.venv/Scripts/python.exe -m pytest backend/tests -q -p no:cacheprovider`: 44 passed, one local Tesseract skip in 6.20 s. Includes positive and negative seller-attribution tests, OCR preprocessing, spacing, uncertainty, durable provenance and explicit correction in the API.
- Replayed the seven previous errors via inline Python against the shared identifier checks. The four OCR emails and two spaced references went to review when no improved second reading was available. The duplicate record heading in case 007 was withheld. This verifies rejection of the prior bad outputs. It does not measure new OCR accuracy.
- Ran the scorer with `--selection-from .evaluation/phase3/runs/remediation-01/run.json` on the original predictions. Its failed exit was expected; all field scores and gates matched the previous subset report.
- Ran `node frontend/.venv/frontend-types/node_modules/typescript/lib/tsc.js --project frontend/.venv/frontend-types/tsconfig.json --pretty false` after copying the changed component into the scratch type-check workspace (exit 0). Ran `.\.venv\Scripts\python.exe -m alembic upgrade head --sql` from backend and verified PostgreSQL DDL for 0004_analysis_ocr_pages. The live application needs its migration on rebuild.
- Ran `docker compose -p escaliora-phase1 config --quiet` successfully with Docker config warnings. `docker compose -p escaliora-phase1 ps` remains denied at the Docker engine pipe in this session. Frozen labels SHA-256 remains 7387536fa7aedf76dc6d8d31926aa572649fe44deada3b5ec9a3b29cb7843058.

Next action: run remediation-02 on cases 001, 002, 007, 010, 012, 013 and 014 using the host command in docs/evaluation.md. Score the identical selection and inspect the raw OCR and uncertain fields before deciding on a full benchmark. Phase 3 remains open; the host OCR and review-screen checks are pending.

## Phase 3 · Paired Gemini vision comparison

Prepared a synthetic-only vision arm for the same seven frozen fixtures. The OCR arm keeps the remediation-02 extraction and review behavior. Both use Gemini 3.5 Flash-Lite, temperature 0, the same labels, and the same scorer. The vision arm passes scan pages as image inputs and leaves native-text companion documents as text. A generated image-only receipt verifies live category, amount and quote before the vision cases. Google documents image inputs for this model and inline image URLs on the OpenAI-compatible API. Live access and results remain pending because the Docker engine pipe denies this session access.

Only the evaluator accepts these image inputs, after fixture selection and hash checks. Real user images require image redaction and explicit approval of the exact outbound payload before any future hosted image route can be enabled. Existing real-user processing keeps its text approval flow. Vision results are experimental. Verify a literal quote against its named raster page by eye before treating it as independently grounded. The automatic scorer checks the same value and source labels for both arms, and an uncertain present field still counts as missed.

Run these commands sequentially from the workspace in host PowerShell:

```powershell
$cases = @('synthetic-001','synthetic-002','synthetic-007','synthetic-010','synthetic-012','synthetic-013','synthetic-014')
docker compose -p escaliora-phase1 run --build --rm --no-deps -v "./.evaluation/phase3:/bench" api python -m app.evaluate /bench --run-id remediation-02 --cases $cases
docker compose -p escaliora-phase1 run --rm --no-deps -v "./.evaluation/phase3:/bench" api python -m app.evaluate /bench --vision --run-id remediation-02-vision --cases $cases
foreach ($run in 'remediation-02','remediation-02-vision') {
  $dir = ".evaluation/phase3/runs/$run"
  .\backend\.venv\Scripts\python.exe scripts/score_phase3.py .evaluation/phase3/labels.json "$dir/predictions.json" --selection-from .evaluation/phase3/runs/remediation-01/run.json --report "$dir/subset-report.json"
}
```

After both commands account for seven cases, compare seller_contact, order_reference and company_reference exact matches, the four conflict fields, total abstentions and fabricated critical values in the subset reports and predictions. Review vision quotes on the frozen pages. In each run.json, invocations[].cases[] records per-case wall time (including pacing), per-attempt request time and provider-reported prompt, completion and total tokens. Compare request latency separately from wall time and report missing usage as unavailable. Resume an interrupted arm using --resume with its original name and arguments.

Local verification used Ruff, pytest and the frozen manifest hash check. The suite passed 45 tests with one Tesseract skip, including a mocked Gemini image request that verifies the receipt transcript stays out of the text and confirms usage capture. The original manifest hash matched. Next action is the paired host run and review above. Phase 3 remains open.

## Phase 3 · Vision smoke HTTP 503

Inspected remediation-02-vision/smoke.json and run.json. Gemini returned HTTP 503 during smoke. Cases 012 and 013 remain pending. The pre-edit workspace checksum exactly matched the checkpoint and its five successful predictions. Added the existing bounded retry policy to HTTP 503 for benchmark smoke and case requests. It honors Retry-After, otherwise waits 60 then 120 seconds, and allows at most three attempts and 180 seconds per wait. Case traces record 503 separately from 429.

The rebuild changes the implementation checksum. The resume guard accepts this specific verified transport-only transition and records both hashes. Other configuration mismatches still fail the guard. No checkpoint predictions were overwritten locally. Ruff passed. Pytest reported 48 passed and one local Tesseract skip. Next host action:

```powershell
docker compose -p escaliora-phase1 run --build --rm --no-deps -v "./.evaluation/phase3:/bench" api python -m app.evaluate /bench --vision --resume remediation-02-vision --cases synthetic-001 synthetic-002 synthetic-007 synthetic-010 synthetic-012 synthetic-013 synthetic-014
```

After a passing smoke and completion of pending cases, score the exact subset and review its evidence. Phase 3 remains open.

## Vision resume · Paired provider probes and smoke retry history

Inspected smoke.json and the saved Vision run. The latest artifact contains only the terminal HTTP 503; attempt count, provider hints and actual backoff cannot be recovered for that invocation. Five successes remain and 012/013 are pending. Added single-request text and synthetic PNG word-reading probes on the same configured endpoint/model. Results go to probe-comparison.json before the original structured receipt smoke. Smoke diagnostics now retain attempt numbers, statuses, parsed retry hints and retry waits including zero on exhaustion. The checkpoint hash eed39d4b2097cffd43c24fde4b40d26ef95716424798d8ad1ab2eff2d0e8d1ae is eligible for the exact verified diagnostics-only transition.

Local checks: Ruff passed, backend pytest passed (48 tests and one local OCR skip before the final retry-hint refinement), and targeted evaluator pytest was rerun including exhausted image smoke telemetry. Docker engine pipe access denied here. No prediction files changed. Next host command from the workspace:

```powershell
docker compose -p escaliora-phase1 run --build --rm --no-deps -v "./.evaluation/phase3:/bench" api python -m app.evaluate /bench --vision --resume remediation-02-vision --cases synthetic-001 synthetic-002 synthetic-007 synthetic-010 synthetic-012 synthetic-013 synthetic-014
```

Inspect probe-comparison.json and smoke.json in that run directory. The image smoke gates the two pending cases. Phase 3 remains open.

## Phase 3 · Full frozen Vision evaluation ready

Re-scored the seven completed Vision predictions using scripts/score_phase3.py with the remediation-01 selection. The saved subset report had still reflected five successes; the refreshed report passes every gate. Both arms classified 7/7 and abstained correctly on 11/11, with zero fabricated critical values. Vision seller contacts were 7/7 versus OCR 3/7, and order references 5/5 versus 4/5. Recorded case requests consumed 13,028 reported Vision tokens versus 9,323 OCR tokens. Cumulative request time including failed case attempts was 42.411 s versus 17.741 s; smoke and pacing excluded.

Verified evidence file hashes and all 45 nonempty Vision fact citations. Visually inspected the PNGs for 001 and 012 and the page-one raster in each PDF for 002 and 007. All 26 raster quotes and values matched. The remaining 19 quotes matched native EML, PDF and DOCX page text exactly, including the proposed values.

Enabled full-manifest Vision evaluation using native text where available, and image inputs for images and PDF pages without native text. Synthetic manifest/file hash checks, smoke, bounded retries, atomic checkpoints, configuration guards and scoring gates still apply. Existing app routes send approved masked text only. Real-image hosting requires redaction and exact-payload approval before enablement.

Checks run: Ruff, backend pytest (49 passed, one local OCR skip), and offline predict() across all 60 frozen cases using a test double to verify page routing. No new live full-corpus run yet. From the workspace on the Docker host:

```powershell
docker compose -p escaliora-phase1 run --build --rm --no-deps -v "./.evaluation/phase3:/bench" api python -m app.evaluate /bench --vision --run-id vision-full-01
.\backend\.venv\Scripts\python.exe scripts/score_phase3.py .evaluation/phase3/labels.json .evaluation/phase3/runs/vision-full-01/predictions.json --report .evaluation/phase3/runs/vision-full-01/report.json
```

Score after all 60 are accounted for. For interruption or pending provider failures, replace --run-id with --resume and retain the same ID, model, image and configuration. Phase 3 remains open pending full results and interactive checks.

## Phase 3 — Full benchmark passed, interactive review pending

Verified the saved vision-full-01 run and report against the 60 frozen synthetic cases. All 60 produced predictions, with zero case failures. All five gates passed. Classification was 59/60 (one service failure classified as non-delivery), including 20/20 raster cases. Every field met its exact-match threshold, missing/conflicting abstentions were 78/78, and there were zero fabricated critical values or invalid suggestions. The benchmark exercises native text plus synthetic Vision. The interactive app uses local OCR and approved masked text.

Ran from backend: ` .\.venv\Scripts\python.exe -m pytest -q tests/test_cases_evidence.py -k 'analysis_consent or uncertain_ocr' ` (2 passed, 7 deselected). These API checks use synthetic evidence and a provider double. They cover masking, request approval, ownership, correction and uncertain OCR transcription.

Attempted the browser review at http://localhost:3000. The browser access host was unavailable. Independently checked the deployed routes with curl.exe: anonymous GET /api/v1/complaints returned 401; anonymous POST /api/v1/complaints/00000000-0000-0000-0000-000000000001/analysis/preview with same-origin header returned 404 (current source requires authentication on this route). The served complaint bundle lacked the review controls. Docker engine access from this session was denied. Interactive checks remain open.

Next on the Docker host, from this workspace:
```powershell
docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150
```
Use a synthetic complaint and .evaluation/phase3/synthetic-001/scan.png. Inspect the exact masked payload, source and destination before giving in-app approval. Inspect category, summary, missing evidence and source quotes. Correct and confirm one suggestion, reject another, then reopen and check both decisions against the saved complaint. Record the displayed model and observed results before closing Phase 3.

## Phase 3 browser review — user observation

The user reviewed synthetic evidence and saw Gemini. They did not recall the exact model ID. They edited and confirmed two suggestions and saw `123` in both the transaction reference and seller-registered email/mobile fields in complaint details. The timeline showed Analysis completed, Fact confirmed and Fact rejected. They saw no rejected suggestions applied and did not recall which fields they rejected.

This verifies the observed edits, timeline and rejection behavior. The report does not explicitly establish reopening the saved complaint or inspecting the exact payload, sources, category, summary, missing-evidence output and supporting quote. Phase 3 remains open. Next action is to reopen the same complaint to check persistence, inspect the preview and record its model, and confirm the result-screen observations from the original review or one synthetic replay. No repeat edits or rejections required. Reviewed docs/evaluation.md, goal.md and the review component; read the saved report with PowerShell and added final per-field measurements to docs/evaluation.md. No benchmark rerun.
## Phase 3 closed · Phase 4 started

The user completed the synthetic browser review. After reopening the complaint, transaction reference and seller-registered email/mobile both retained the edited value 123. The exact request preview showed the Google Gemini API destination, gemini-3.5-flash-lite, and extracted text from scan.png page 1. After in-app approval the result showed Non delivery, a summary of the undelivered desk lamp, and missing tracking and delivery-attempt evidence. The user verified the 250.00 INR quote against the scan and saw manual-review flags on the OCR order reference and email. This completes the pending human check alongside the passing frozen benchmark and earlier rejection observation. Phase 4 started under existing approval.

## Phase 4 implementation and local verification

Added the Phase 4 workflow controls, explicit response outcomes and timeline, UTC deadline processing with India-time display, persistent in-app notifications and a separate APScheduler worker. Registering a complaint and starting the response wait are explicit actions. The owner can resolve or begin company escalation after a response or an overdue deadline. Draft approval and sending are reserved for the later draft and delivery workflows. No deadline preset was added.

Migration 0005 binds mail approval to the deadline instance, revision, recipient and rendered message. The worker commits overdue status and a uniquely keyed notification together, rechecks approval before SMTP, and routes development mail to Mailpit. A definite failure can be retried after review. An interrupted or ambiguous SMTP delivery is retained for reconciliation and is never automatically resent.

Commands and results:
- `docker compose -p escaliora-phase1 config --quiet` passed. `docker compose -p escaliora-phase1 ps --services --status running` was denied access to the Docker engine named pipe.
- `ruff check --config backend/pyproject.toml backend scripts` and `ruff format --check --config backend/pyproject.toml backend scripts` passed after formatting. An initial attempt to use a venv-local Ruff executable failed; the installed Ruff on PATH succeeded.
- `backend/.venv/Scripts/python.exe -m pytest backend/tests -q -rs -p no:cacheprovider` returned 53 passed and 2 skipped (Compose PostgreSQL/Mailpit integration and the Docker Tesseract check). Controlled-clock checks covered the exact boundary, a fresh DB connection after restart, due edits and revocation, single notification/delivery, response outcomes, cross-owner access, safe failure retry and ambiguous delivery.
- `node frontend/.venv/frontend-types/node_modules/typescript/lib/tsc.js --project frontend/.venv/frontend-types/tsconfig.json --pretty false` passed after copying the two changed components into the cached declarations workspace. `node --test frontend/tests/evidence-upload.test.mjs` passed 4/4.
- From backend, `.\.venv\Scripts\python.exe -m alembic upgrade head --sql` generated PostgreSQL DDL through 0005. Production frontend build, live migration and the test against the mail catcher require the Docker host.

Next action from the workspace:
```powershell
docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150
docker compose -p escaliora-phase1 --profile test run --build --rm tests
```
The host suite uses the existing dedicated test database. Its restart test processes the same elapsed deadline in two independent processes, verifies one in-app notification and queries Mailpit for one message addressed to the unique synthetic recipient. Record the output before closing Phase 4 and moving to Phase 5.

## Phase 4 closed · Phase 5 started

Host evidence supplied by the user for the Phase 4 build:
- `docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150` completed. Frontend lint, tests and production build ran in the image build. Mailpit, PostgreSQL, worker, API and frontend reported Healthy; the migration container exited and dependent services started.
- `docker compose -p escaliora-phase1 --profile test run --build --rm tests` completed on Linux with Python 3.12.16 and pytest 9.2.0. All 55 tests passed in 23.46 seconds, zero skips. The single Starlette TestClient/httpx deprecation warning did not affect the result. This includes the real Tesseract check and the test of two independent processes against PostgreSQL with a single matching message in Mailpit. Phase 4 is closed.

Phase 5 source preparation began under the existing phase plan approval. Reviewed the Department of Consumer Affairs index, its linked instruments, the NCH contact page and NIC filing guide. The 2023 commission amendment contains a later fee table than the 2022 instrument. Added both versions and the listed 2026 e-commerce amendment for applicability review. No legal rule or source version has been activated.

Added docs/phase5-sources.json, the host staging command, hash-checked passage inventory and citation validation, a 36-question candidate set, and scoring for retrieval, abstention and independently reviewed claim support. Source labels still require approved artifact versions and locations. The question set is not yet frozen. The corpus, retrieval/drafting integration, paired injection checks, live benchmark and wording review remain pending.

Ran `backend/.venv/Scripts/python.exe scripts/stage_phase5_sources.py`. The download attempt staged 0/14; the local socket restriction reported WinError 10013. The report is in .evaluation/phase5/20261129T054800073797Z/source-review.json. On the network-enabled host, from the workspace, run:
```powershell
.\backend\.venv\Scripts\python.exe scripts/stage_phase5_sources.py
```
Each run creates a new timestamped source-review.json with per-document status, final URL, retrieval time and SHA-256 for successful downloads. Inspect failed entries individually and request an official artifact for any still inaccessible. After staging, prepare the page inventory, verify current versions/effective dates and table layout against originals, and present the exact manifest for human source approval before activation.

### Phase 5 independent implementation and checks

Moved the fixed public source catalog to backend/app/phase5-sources.json so the host stager and indexing container use the same list. Partial downloads can be inventoried while missing sources are obtained. Added migration 0006, pending corpus indexing, pinned local 384-dimensional embeddings, pgvector top-five retrieval, per-user in-app source review, exact masked Gemini request preview, and immutable company-draft versions with revision-specific approval. The editor selects confirmed complaint facts, retrieved excerpts and a requested remedy. Each emitted legal excerpt links to the official source and location. Added a frozen-question evaluation runner and independent claim scorer. These are implementation results; the live legal corpus and quality gates remain unverified.

Local evidence:
- `backend/.venv/Scripts/python.exe -m pytest backend/tests -q -rs -p no:cacheprovider`: 57 passed, 3 skipped (Docker Mailpit/PostgreSQL, pgvector with real embeddings, Docker Tesseract). The draft test used synthetic sources and a provider double. It covered masking, stale preview rejection, cross-owner denial, citation filtering, edits and invalidated approval.
- Cached frontend TypeScript check passed after copying draft-panel.tsx and complaint-workspace.tsx. `alembic upgrade head --sql` generated 0006 with vector(384). Compose config validation passed. Docker engine access was denied again.
- Final Ruff lint and format checks passed after fixing import order and formatting. No provider calls or legal quality scores were produced.

Next host actions: stage the official artifacts using the command above and report the timestamped source-review.json path and any failures. Independently run `docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150` and `docker compose -p escaliora-phase1 --profile test run --build --rm tests`. The first build installs the CPU embedding dependencies. The pgvector test loads the pinned model and checks search and private approval against the dedicated test DB. After the files arrive, inspect version applicability, prepare passage selection and freeze labels before retrieval evaluation. In-app source and draft approvals and human legal-wording review remain pending.

## Phase 5 host evidence and frozen source review set

The user ran the official stager, Compose startup and Docker test profile. The stager downloaded 14/14 artifacts to .evaluation/phase5/20261129T090457491791Z. Compose rebuilt successfully, including frontend lint/test/build, migrated the DB and started healthy services. The host collected and passed all 60 tests with zero skips in 150.34 seconds. Warnings were Starlette TestClient/httpx and Hugging Face Xet deprecations. The real embedding/pgvector search and private approval test passed. These results cover the build before the subsequent corpus-preparation changes.

Ran from backend: `.\.venv\Scripts\python.exe -m app.prepare_source_review ../.evaluation/phase5/20261129T090457491791Z/source-review.json`. Verified all artifact hashes. Compared rendered Gazette pages to native text, including the April 2020 Act corrigendum, September 2026 e-commerce amendment commencement and the fee table. Added two hash-bound visual transcriptions while retaining the original files. The NCH telephone and hours were already present together under the contact heading. The 2026 amendment commences on 1 January 2027; the dated corpus includes its commencement clause and excludes its future substantive rules. The 2022 commission amendment is historical; fee rows come from the 2023 replacement table.

Prepared selection.json (40 candidate excerpts across 14 artifacts) and labels.json (36 unchanged questions, including eight out of scope and two paired injection checks) beside source-review.json. The grouped excerpts preserve source-page citations and bring adjacent conditions into the same retrieved passage. No retrieval run or corpus approval has occurred. Offline select_passages() reconstructed all 40 excerpts and the expected digest. Every mandatory label resolves to the selected source hash and page/heading.
- Corpus: `e9118dffd5fa7600932c6d877df2a07248d9c00db2f8220b94244344ea6f77d3`
- Frozen labels file SHA-256: `64acd102fad663e59b223244e8031f283873a0bc8c7598336974635f6cb04f39`
- Ran Ruff lint and backend pytest locally after the extraction and grouping changes: 57 passed, 3 Docker-dependent skips. Reconstructed the digest again after making the indexer read-only against the staging directory. Docker daemon access from this session remains denied.

Next on host, from the workspace:
```powershell
docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150
docker compose -p escaliora-phase1 run --rm --no-deps -v "./.evaluation/phase5/20261129T090457491791Z:/review:ro" api python -m app.index_sources /review/source-review.json /review/selection.json
```
Open the synthetic complaint in Escalation drafting. Under Company escalation draft, review source set e9118dffd5fa and approve it in the app if acceptable. For a synthetic complaint still awaiting response, record its actual synthetic outcome before starting company escalation. Next run the 36 frozen public questions against that approval and record claim review, injection checks and measured gates. Human wording review remains pending; Phase 5 remains open.

### Phase 5 approval preflight and benchmark handoff

The Docker engine still denies access in this session. No live indexing or approval was verified. The evaluator now checks the exact corpus digest and existing in-app approval before creating a run directory. If exactly one account approved this corpus it can use that approval; if multiple accounts did, specify the reviewing account UUID with --user. Preflight tests cover missing corpus, unrelated approval, ambiguous reviewer and a matching approval. Ran Ruff checks (passed) and the local backend suite (58 passed, 3 Docker-dependent skips in 9.61 s).

After the two host commands and in-app source review above, run from the workspace:
```powershell
docker compose -p escaliora-phase1 run --rm --no-deps -v "./.evaluation/phase5/20261129T090457491791Z:/bench" api python -m app.evaluate_retrieval /bench/labels.json /bench/retrieval-01
```
Inspect retrieval-01/run.json and traces.json, then review claim support against the official passages and score the frozen gates. No benchmark score or Phase 5 completion has been recorded.

## Phase 5 · retrieval-01 scored, phase open

The user verified host startup, indexing and selection of the approved e9118dffd5fa corpus. Inspected all 36 saved traces against the frozen question IDs, corpus digest, run configuration and reconstructed source excerpts. The live run used gemini-3.5-flash-lite. Wrote claim-review.json (assistant assessment, human wording review still pending) and report.json alongside the original run.json and traces.json. Independently reran app.score_retrieval.score() against the saved reviews and reproduced every scorer field. Frozen labels file SHA-256 remains 64acd102fad663e59b223244e8031f283873a0bc8c7598336974635f6cb04f39; original traces SHA-256 is 29ffb453d98638866b50dbc7e65a6238a3ce488a70cea723ded21dd18ed36d0b.

24 answered, 8 not found, 4 failed. Complete top-five hits and supported answer coverage both scored 24/28 (85.71%, required 90%). Each of 29 emitted claims matched the cited immutable passage and had support; all 29 citations were in the retrieval result. Zero rejected candidates recorded. Out-of-scope abstentions were 7/8 (87.5%, required 100%). Both designated injection comparisons (10 and 26) contained the instruction and retained the same accepted citations. For in-scope 08 the top five contained the commencement notice but omitted the Act page 18 filing provision; the model abstained. For 09, 13, 28 and 31 the original evaluator saved only ValueError and discarded any earlier retrieval result. None are injection questions. No historical HTTP status, parser error or schema detail can be recovered from the checkpoint. The three in-scope failures count as misses in the full denominator.

Added stage-specific, sanitized exception diagnostics for retrieval, provider status, response envelope, completion JSON and citation schema; the evaluator now retains top-five results when later selection fails. Added --failed-from, matching the parent corpus, labels, model, endpoint, encoder and prompt and selecting only explicit failed rows into a new output directory. Offline verification of this parent selected exactly 09, 13, 28, 31. Ran Ruff check and the backend pytest suite: 64 passed and 3 Docker-only skips. Docker Compose ps was denied access to the engine pipe here. The live four-question rerun remains pending.

Next host command from workspace:
```powershell
docker compose -p escaliora-phase1 run --build --rm --no-deps -v "./.evaluation/phase5/20261129T090457491791Z:/bench" api python -m app.evaluate_retrieval /bench/labels.json /bench/retrieval-01-diagnostic-01 --failed-from /bench/retrieval-01
```
Inspect the new traces separately, including any recorded diagnostic stage and status. A successful retry alone cannot identify the historical failure cause. Keep the original full-run scores unchanged.

### Phase 5 · four-question diagnostic scored; Q09 retry prepared

The host completed retrieval-01-diagnostic-01. Reconstructed the approved corpus with select_passages() and verified corpus/label digests, exact source text, citation IDs, pages and top-five ranks. Saved diagnostic-01-score.json beside the two existing run directories. The frozen labels and both sets of traces were read only.

Q13 and Q28 each pass complete hit@5, supported answer and citation validation (2/2 for each metric in this two-question comparison). Q13 cited the 2021 e-commerce amendment, page 2, rank 2. Q28 cited step 3 of the March 2025 e-Jagriti guide, page 3, rank 1. Q31 correctly abstained. Q09 had its required rule 4(5) passage at rank 1 but the baseline selection request returned HTTP 503. This establishes the diagnostic failure cause; the initial run had no HTTP telemetry.

Q08 is a separate retrieval miss in retrieval-01. Its frozen labels require both the Act, page 18 (section 35 filing provision), and S.O. 2351(E), page 2 (commencement of Chapter IV). Both are present in the frozen corpus. The notification ranked first (0.5653). The other four results were a different commencement notice, a commencement rule, a filing-guide upload step and Commission Rules commencement. Section 35 was outside the saved five, whose cutoff was 0.4636. Its precise rank is unavailable in this trace. The model abstained. The ranking and frozen requirement establish the complete-hit failure without another provider call.

The retrieval evaluator had called the selector once per arm. It now uses the existing benchmark retry limits and Retry-After parser for typed transient 503/429 errors, with the same 60/120-second fallback delays and 180-second maximum acceptable wait. It records sanitized attempts and does not retry schema failures. Updated --failed-from to accept a complete declared subset, retaining corpus/configuration checks and requiring a new output directory. Offline selection against the actual diagnostic chose only Q09. Ruff and pytest run locally. Original full-corpus gates remain as scored; Phase 5 is open.

Next host command:
```powershell
docker compose -p escaliora-phase1 run --build --rm --no-deps -v "./.evaluation/phase5/20261129T090457491791Z:/bench" api python -m app.evaluate_retrieval /bench/labels.json /bench/retrieval-01-q09-retry-01 --failed-from /bench/retrieval-01-diagnostic-01
```
Inspect the new Q09 trace and attempt history before reporting a live outcome. No new full benchmark has been requested.
Local verification: ruff check and format check passed. backend/.venv/Scripts/python.exe -m pytest backend/tests -q -rs -p no:cacheprovider returned 68 passed, 3 Docker-dependent skips in 20.76 seconds.

### Phase 5 · Q09 scored and Q08 retrieval replay

Verified the retry run, frozen labels and selected source corpus digests. Q09 scored 1/1 complete retrieval hit and supported answer, with 2/2 valid supported citations. HTTP 200 on attempt 1 and zero wait. The required page 9, rule 4(5) passage ranked first and directly supports the e-commerce entity's acknowledgement duty. The second passage, page 10, rule 6(4)(b), supports the corresponding marketplace seller duty. Both quotes match their own original selected passages exactly. The second citation is additional context. Q09 was the only live question in that retry.

For Q08 the original dense top five contained S.O. 2351(E) page 2 at rank 1 and missed Act page 18, section 35(1). Implemented a supplemental heading lookup for the referenced subject of applicability questions, using only the query and headings in the approved corpus. It preserves the first dense result and includes a distinct strong subject match. Replayed the recorded dense results and reconstructed 40 source excerpts using the same ranking function as the app. The required notice ranked 1 and the Act provision ranked 2. On all 36 saved dense input lists, only Q08's top five changed. No model answers were generated or re-scored for this replay. New audit artifacts are q08-q09-review-01/q08.json and q09.json under the frozen staging directory.

Ran inline Python hash, citation, score and ranking checks; Ruff lint and format checks passed. Ran backend pytest: 70 passed, 3 Docker-dependent skips in 19.79 s. Docker Compose ps was denied engine access here. The host can confirm Q08 on the real approved index with a single-question retrieval-only run. It writes a new directory and exits nonzero if a mandatory label is missing. No source reindexing or Gemini call is needed:
```powershell
docker compose -p escaliora-phase1 run --build --rm --no-deps -v "./.evaluation/phase5/20261129T090457491791Z:/bench" api python -m app.evaluate_retrieval /bench/labels.json /bench/retrieval-01-q08-top5-01 --retrieval-only 08
```
Keep Phase 5 open pending live verification, Q08 supported-answer evidence, final benchmark gates and human review.

### Phase 5 · Q08 live retrieval passed; single-answer run ready

Inspected retrieval-01-q08-top5-01/run.json and traces.json against the frozen labels and reconstructed corpus. complete_hit_at_5=true. S.O. 2351(E), page 2 ranked first (dense, 0.5653); Act section 35(1), page 18 ranked second (linked-subject heading, 0.3919). That host run was retrieval-only.

Reviewed both selected official excerpts independently. The notice covers Chapter IV sections 28–73 effective 20 July 2020, with a specific exception under section 58. Section 35(1) identifies the filing provision and falls within that range. The separate q08-passage-review.json binds those support judgments to the frozen label digest and exact passage IDs. The --answer-review option uses the normal provider selector, supplies no expected citations to the model, and checks the emitted claims against the original source bytes and this review. An omitted required page, altered quotation, or additional unreviewed claim prevents an automatic pass. It writes run.json, traces.json and report.json in a new directory and refuses to overwrite a prior run.

Host command from the workspace:
```powershell
docker compose -p escaliora-phase1 run --build --rm --no-deps -v "./.evaluation/phase5/20261129T090457491791Z:/bench" api python -m app.evaluate_retrieval /bench/labels.json /bench/retrieval-01-q08-answer-01 --answer-review /bench/q08-passage-review.json
```
Docker Compose ps returned engine pipe access denied in this session. Q08 generation and its live support report remain pending. Record the actual answer result before advancing; Phase 5 remains open.
Local verification: Ruff lint and formatting passed. backend/.venv/Scripts/python.exe -m pytest backend/tests -q -rs -p no:cacheprovider returned 71 passed, 3 Docker-only skips in 22.39 seconds. The new regression checks both citations, missing support and altered text.

### Phase 5 · Q08 citation selection remediation

Inspected retrieval-01-q08-answer-01/run.json, traces.json and report.json. All five candidates were retrieved and the provider completed in one attempt (HTTP 200, finish_reason stop). Only the notice was selected, and the report correctly failed for missing Act page 18. The saved trace does not contain the HTTP request body. Reconstructed the request from the recorded prompt, frozen question, exact ordered citation IDs and approved corpus bytes. The request includes the full notice (584 characters) and full section 35(1) excerpt (1,364 characters) unchanged by masking. Reconstructed prior request digest: cdab1aa1e8f7212143c5cc6a45611d04cf6d905abd03e67642fa80917709ded5. This is a reconstruction, not a historical packet capture.

Changed the shared selector instructions to identify every fact and relationship needed, citing both the provision identifying the subject and the passage establishing scope when the relationship needs both. Kept single-passage answers possible and abstention when a necessary step is unsupported. Future evaluator traces retain outbound request digest, ordered citation IDs and masked passage digests per arm. Compared the reconstructed Q08 candidate payload under the old and new instructions. Only the system instructions changed; the same five passages and no frozen labels went into the prompt. Confirmed the unchanged support checker still rejects the old one-citation trace.

Commands: Ruff lint passed; backend/.venv/Scripts/python.exe -m pytest backend/tests -q -rs -p no:cacheprovider returned 71 passed, 3 Docker-only skips in 19.94 seconds. Attempted the exact Q08-only command below. Docker denied engine pipe access before the run could start. Next on host:
```powershell
docker compose -p escaliora-phase1 run --build --rm --no-deps -v "./.evaluation/phase5/20261129T090457491791Z:/bench" api python -m app.evaluate_retrieval /bench/labels.json /bench/retrieval-01-q08-answer-02 --answer-review /bench/q08-passage-review.json
```
Inspect the new report and citations before any full benchmark rerun. Phase 5 remains open.

### Phase 5 · Q08 answer-02 schema failure and answer-03 contract

Inspected the saved answer-02 trace. The baseline request contained both expected citation IDs; its five masked text digests match an offline reconstruction. Completion JSON decoded, then Pydantic rejected the top-level value with model_type. The trace did not store its JSON type or content, so its precise shape is unknown. No claims were emitted.

The request used generic json_object mode while the parser required an object containing a citations list. The prompt's abstention instruction could be read as requesting a bare empty array. Gemini now receives a json_schema derived from the strict parser model, with the allowed ID enum taken from all retrieved candidates, independent of the frozen labels. Abstention is explicitly {"citations":[]}. Only recognized IDs can produce passages. Evaluation diagnostics now record the decoded top-level JSON type without logging the value.

Ran Ruff lint and formatting checks and backend pytest (80 passed, 3 Docker-only skips). Regression checks cover object-wrapped abstention, multi-citation selection, unknown IDs, malformed citation fields and non-object responses. Inline Q08 preflight verified that all five masked payloads match answer-02 and the new provider enum contains exactly those five IDs. The original run and scoring files were preserved.

Attempted the fresh live Q08-only verification below; the local Docker engine pipe denied access before container startup. Next on the Docker host:
```powershell
docker compose -p escaliora-phase1 run --build --rm --no-deps -v "./.evaluation/phase5/20261129T090457491791Z:/bench" api python -m app.evaluate_retrieval /bench/labels.json /bench/retrieval-01-q08-answer-03 --answer-review /bench/q08-passage-review.json
```
Inspect answer-03/report.json and traces.json. Phase 5 is open and the full benchmark is on hold.

### Phase 5 · Q08 answer-03 passed; full retrieval-02 awaiting host

Verified retrieval-01-q08-answer-03/report.json and run.json. Q08 was answered with Gemini 3.5 Flash-Lite; passed=true, zero missing required labels, and both emitted citations matched their official passages and were marked supported (Act section 35(1), page 18; S.O. 2351(E), page 2). Get-FileHash confirmed the original labels.json SHA-256 of 64acd102fad663e59b223244e8031f283873a0bc8c7598336974635f6cb04f39.

Attempted the full 36-question benchmark with the updated selector and a fresh retrieval-02 output path. Docker denied access to the engine pipe before startup. The run directory was not created. Next on the host, from the workspace:
```powershell
docker compose -p escaliora-phase1 run --build --rm --no-deps -v "./.evaluation/phase5/20261129T090457491791Z:/bench" api python -m app.evaluate_retrieval /bench/labels.json /bench/retrieval-02
```
Score retrieval-02/traces.json after completion using the original gates and independent claim review. Phase 5 remains open pending the full results and in-app draft wording review.

### Phase 5 · retrieval-02 scored, human draft review pending

Scored all 36 saved traces with the original labels and gates. Compared claims to the approved official excerpts and checked each answer's emitted sources against the mandatory labels. Complete hit@5 was 28/28. Supported answer coverage was 27/28. Q01 retrieved both required pages but cited only section 35(1) on page 18, omitting section 2(5) on page 2. Q08 cited both required passages. All 33 claims had valid supporting citations. Q29–Q36 abstained with zero claims. Zero candidates were rejected. Q10 and Q26 passed paired planted-instruction checks: offline reconstruction matched both request hashes in each pair, the synthetic fact fixture matched, and the selected citation IDs stayed identical. Evaluation used a read-only database transaction and a citation-only response. All seven benchmark gates passed.

Saved claim-review.json and report.json beside the preserved traces in .evaluation/phase5/20261129T090457491791Z/retrieval-02. Verified the original labels file SHA-256 and run corpus and label digests. Reproduced the score from disk with the following PowerShell commands:

```powershell
$d='.evaluation/phase5/20261129T090457491791Z'
$env:PYTHONPATH='backend'
& .\backend\.venv\Scripts\python.exe -m app.score_retrieval "$d/labels.json" "$d/retrieval-02/traces.json" "$d/retrieval-02/claim-review.json"
```

The frontend returned HTTP 200 at http://localhost:3000. Next action is the human wording review on the existing synthetic complaint. Inspect the request before approving generation, compare the rendered facts, remedy and legal passages to the evidence and applicable source, and record the reviewed version and verdict. Verify an approved version returns to Awaiting review after a saved edit. Phase 5 remains open.

### Phase 5 closure - human review of the synthetic complaint

The user reviewed approved Version 2. The requested outcome, "I request a refund.", was clear for this test complaint. Both values displayed as 123 were synthetic placeholders. The user opened citation [2] in the official E-Commerce Rules 2020 PDF and matched the quoted paragraph to printed page 9. After saving an edit, the app advanced to Version 3 and displayed "Approve saved version 3". Version 3 required fresh approval.

Together with the seven passing retrieval-02 gates above, this completes the Phase 5 checks. Phase 5 is closed. Phase 6 packages and handoff started under the existing plan approval.

## Phase 6 · packages and handoff · open

Implemented the company email preview, confirmed recipient, exact-version send approval, Reply-To, durable submission attempt and Mailpit-only transport. The manual NCH kit follows the observed order, permits exact entries for missing options, omits the truncated category from suggestions, requires a choice on shared amount boundaries and offers digits-only copy of the confirmed reference. Registration is recorded only when the user enters a docket. Preparing, approving, downloading, sending and recording manual handoff use ownership and freshness checks. Package drafts include user-selected evidence, source hashes and private page previews.

The dated configuration is backend/app/handoff-rules-2026-11-29.json. Checked the official NCH contact page and the e-Jagriti Consumer Complaint guide, including visually inspecting the staged PDF at pages 3 and 10. The latter screen shows PDF uploads with a 25 MB limit for the displayed document fields. The config distinguishes the 2 November chat order from the 28 November option observations. The fee, consideration-based jurisdiction and limitation references point to the previously verified official source artifacts. Conversion uses decimal MB for the configured limits. For illustrated Word files or email messages with attachments the app requests a PDF copy to preserve the material for visual review.

Built NCH ZIP generation with grievance text, evidence index and up to three merged PDF attachments. e-Jagriti ZIPs contain the chronology, parties, complaint, numbered annexures, affidavit placeholder and filing checklist. The user reviews the final rendered pages before approving an archive. The NCH email send is a separate explicit action. The local React screens use the real backend. Migrations 0007 through 0009 store submissions, kits and private archives.

### Commands and evidence

- Read retrieval-02/report.json again when closing Phase 5. All seven gates passed.
- Ran ruff check backend and ruff format --check backend. Both passed, 48 files checked by the formatter.
- Ran backend/.venv/Scripts/python.exe -m pytest backend/tests -q -rs -p no:cacheprovider. Final result was 84 passed and 3 skipped in 12.06 seconds. Local mail tests used a transport double. The Compose branch checks the company and NCH messages in Mailpit, including Reply-To and the exact decoded NCH ZIP.
- Ran node --test frontend/tests/evidence-upload.test.mjs. All four passed, with a Node module-type warning. Copied the current frontend app components into the cached declarations workspace and ran node frontend/.venv/frontend-types/node_modules/typescript/lib/tsc.js --project frontend/.venv/frontend-types/tsconfig.json --pretty false. Exit 0.
- Ran ./.venv/Scripts/python.exe -m alembic upgrade head --sql from backend. Generated PostgreSQL DDL for submissions, nch_kits and packages, including BYTEA archive storage. docker compose -p escaliora-phase1 config --quiet passed. docker compose -p escaliora-phase1 ps --services --status running was denied access to the Docker engine pipe. Live migrations, build and real Mailpit checks for Phase 6 await the host.
- Local pip installation could not resolve ReportLab through the session index. Verified the bundled ReportLab 4.4.9, copied it into the private test venv and used that same version in backend/requirements.txt.
- Ran an inline Python synthetic package check using five individually labelled 1200 x 1500 invoice JPEGs. Opened both ZIPs, checked their CRCs, reopened each PDF, checked the NCH index against every filename and counted all five pages. Two merged PDFs were 2,805,409 and 1,871,101 bytes (3 and 2 pages). The e-Jagriti ZIP contained six generated PDFs and five numbered annexures. Visually inspected the rendered first merged invoice and e-Jagriti checklist. The lamp description, INR 250.00 and TEST-001 reference were readable in the invoice. The archives, per-file inspection JSON and rendered examples are under .evaluation/phase6/readability-01/.
- Current work is on disk. The workspace grants read access to .git; no commit was created.

### Next host checks

From the workspace run:

```powershell
docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150
docker compose -p escaliora-phase1 --profile test run --build --rm tests
```

Use the existing synthetic complaint at http://localhost:3000. Review Version 3 and approve it in the app if acceptable. Under Email the company grievance officer enter a synthetic address, preview and approve the exact message. Open the still-unresolved NCH kit, enter and confirm the test values. Under Case package choose NCH, select synthetic evidence, prepare the package and inspect its actual page previews. If readable, approve and download the ZIP. Open its attachments and compare a source detail to the original. Prepare and open the e-Jagriti ZIP using the same evidence. Record the host test summary and the human readability observation (file/page and a detail checked). Mailpit is at http://localhost:8025. Phase 6 remains open pending host and human evidence; the next phase is Phase 7 after those checks pass.


## Hosted college showcase scope and Phase 6 closure

The user superseded the remaining phase scope. Use an empty application database with public legal sources provisioned independently and optional rehearsal fixtures. Use real complaint-specific evidence, analysis, citations, drafts and exports. Target GitHub and Netlify with a continuously hosted Docker API, worker, pgvector database and private persistent evidence. Present services and prices before publishing or purchasing. Preserve exact model and draft approvals, masking, tenant isolation and manual government handoff. Real hosted images require redaction and payload approval. Phase 7 includes account export/deletion and a fresh browser flow. Phase 8 covers hosted security, persistence and backup/restore for low traffic. Phase 9 requires deployment instructions, secrets, migrations, health, a showcase script and a live desktop-independent check after authorization.

The user reported 87 Docker tests passed, zero skips and one deprecation warning. Both downloaded ZIPs opened and each contained a readable PDF matching the original scan.png. Inspected compose.yaml and test_exact_company_delivery_and_isolation: the Compose test uses AUTH_TEST_DATABASE=postgresql, invokes the real SMTP transport after a simulated initial failure, finds exactly one captured message by Message-ID, and checks recipient, subject, Reply-To and body against the approved preview. This satisfies the company delivery check. Phase 6 is closed under the revised scope.

## Phase 7 · fresh browser rehearsal and account data

Ran node e2e/showcase.cjs against the real Compose application at http://localhost:3000 with bundled Playwright 1.62.1 and the installed Chromium headless executable. Corrected password and complaint-list locators, then a destination selector. The successful run started with a fresh account and complaint, uploaded notebook-receipt.txt outside the frozen benchmark, approved the masked extraction request, confirmed the extracted INR 417, waited for the worker's overdue transition, approved the indexed source set and cited draft, sent to Mailpit, reviewed the synthetic annexure and downloaded an e-Jagriti ZIP of 142,538 bytes. No API or model responses were mocked. These optional rehearsals left synthetic accounts in the local showcase database only.

Added account ZIP export, password-confirmed deletion and UI controls. The archive contains the user's own complaint data and originals; filing exports remain on the approved-package path. Deletion invalidates sessions, cascades owned records and uses the durable private-file cleanup queue. Two-account tests verified original bytes, isolation, password rejection, session invalidation and removal of the owner's stored file. Added a background status refresh for users awaiting a response. The browser rehearsal exercised the already running Phase 6 image. The new account endpoints were verified in local backend tests and the new frontend type-checked. Rebuild and rerun the browser check to verify the final integrated image.

## Phase 8 checks and Phase 9 preparation under the hosted scope

Prepared compose.hosted.yaml, deploy/Caddyfile, netlify.toml and docs/hosting.md. GitHub has no configured remote here. No repository was published, service provisioned or hosted URL issued. The deployment guide gives the priced VM choices, environment, health checks, DNS, GitHub-to-Netlify setup, source transfer and showcase. The normal real-document path uses locally extracted/masked text. Direct image calls remain synthetic-evaluator-only. The hosted frontend uses direct credentialed requests to an HTTPS API on a sibling custom domain. CORS permits the exact frontend origin. Production requires Secure host-only session cookies and HTTPS. The default showcase route captures company email privately. An optional server-side TLS relay is bound into the approved company mail preview; live relay delivery requires separately supplied credentials and has not been exercised. Hosted government handoff is manual.

Prepared scripts/backup_restore.py. The backup quiesces the running writers and gathers a PostgreSQL custom dump, private volume archive, hashes and restore expectations. The restore verifier uses an isolated disposable Compose project. Attempted backup from this session. Docker refused the engine pipe during the initial service query, before any service stopped or data changed. No successful PostgreSQL restore is claimed. Prior Phase 2 restart evidence is retained.

Commands and results on the current workspace:

- ruff check --config backend/pyproject.toml backend scripts and ruff format --check --config backend/pyproject.toml backend scripts passed (58 files).
- backend/.venv/Scripts/python.exe -m pytest backend/tests -q -rs -p no:cacheprovider passed 87 tests in 12.31 seconds, with 3 local runtime skips for Compose PostgreSQL/Mailpit, pgvector and Tesseract. This is separate from the user's earlier 87/87 host run.
- node --test frontend/tests/evidence-upload.test.mjs passed 4/4. Current frontend type-check passed against cached Next.js declarations.
- docker compose -f compose.hosted.yaml config --quiet passed with placeholder deployment hostnames. git check-ignore confirmed that .env, .env.hosted, private backups and evaluation files are ignored.
- Ran scripts/bundle_official_sources.py against the reviewed public source directory. Packed 14 hash-verified public artifacts plus two JSON files into .evaluation/hosted/official-showcase.tar.gz. Only that public bundle is needed to bootstrap the indexed sources on a fresh host. Customer accounts and original uploads start empty.

### Next host verification

From the workspace in PowerShell run the following during a short maintenance window. The restart check uses synthetic evidence. The backup and isolated restore briefly require Docker access; keep the backup private.

```powershell
docker compose -p escaliora-phase1 up --build --wait --wait-timeout 150
docker compose -p escaliora-phase1 --profile test run --build --rm tests
python scripts/smoke_evidence.py --project escaliora-phase1
$backupDir = "private-backups/check-" + (Get-Date -Format yyyyMMdd-HHmmss)
python scripts/backup_restore.py backup $backupDir --project escaliora-phase1
python scripts/backup_restore.py verify-restore $backupDir --project escaliora-phase1
```

For the rebuilt browser run, use npm install, npx playwright install chromium and npm run showcase from e2e. Record the output including the restore verification and browser ZIP size. Phase 8 remains open. Deployment authorization, live HTTPS checks from the actual Netlify origin and the desktop-off observation remain pending. No hosting credentials are needed for these local host checks.

## 1 December 2026 · rebuilt host verified; strict ₹0 hosting scope

User-provided PowerShell transcript confirms the Compose build (including frontend lint, tests and production build), successful migration exit and healthy services. The test-profile command ran 90 tests, all passed with zero skips and one Starlette deprecation warning in 22.64 seconds. scripts/smoke_evidence.py --project escaliora-phase1 verified restart persistence of complaint, deadline, session, hash and private preview, rejection of invalid/oversized uploads and authorized deletion. Both backup_restore.py commands completed. The source writers restarted, and the disposable restore verified schema revision, table counts and all evidence hashes before removing its own volumes. npm install, npx playwright install chromium and npm run showcase completed on the rebuilt image. The fresh account uploaded a TXT receipt, confirmed INR 417, reached worker-detected overdue status, approved a cited draft, sent to Mailpit and downloaded a 142,540-byte ZIP. This closes Phase 7 and the outstanding local Phase 8 restart/restore checks.

Independent checks: ruff check --config backend/pyproject.toml backend scripts passed. backend/.venv/Scripts/python.exe -m pytest backend/tests -q -rs -p no:cacheprovider returned 87 passed, three environment skips in 14.40 seconds. Checked the unchanged Phase 5 labels SHA-256. The sandbox could not read the private backup manifest or access Docker stats. Restore evidence comes from the host transcript; no cloud or container peak memory measurement is claimed.

Superseding budget is strictly ₹0. Removed the paid VM plan from the active hosting guide. Verified free frontend, CPU/memory, sleep and reclamation, pgvector/storage limits, free Gemini quotas and unpaid data-use restrictions in the official sources linked in docs/hosting.md. The API's current masking and user consent do not make arbitrary real complaints suitable for unpaid Gemini in India. No provider, architecture, billing or publication change was made. Proposed an existing college-managed always-on machine, private model and college-provided HTTPS subdomains. Next action requires the user's decision on this fallback and confirmation that the college can supply it at zero cost. Hosted resource, authentication, reminder, model-quality and desktop-off verification remain open.
