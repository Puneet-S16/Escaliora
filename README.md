# ESCALIORA local showcase

ESCALIORA keeps complaints and uploaded evidence on the computer running Docker. A new installation starts with an empty customer database and a public reference catalog. Each account reviews and approves the sources it uses. The normal workflow costs INR 0 and requires no Gemini key, hosting account, domain or billing setup.

## Start on Windows

Install Python 3.12+ and start a local Docker engine with the Compose v2 plugin and Linux containers. In PowerShell, open the directory containing compose.yaml and run:

```powershell
if (!(Test-Path -LiteralPath '.env')) { python scripts/init_env.py }
docker compose -p escaliora-phase1 up --build --wait --wait-timeout 300
docker compose -p escaliora-phase1 ps -a
```

The first build downloads images and dependencies. The migration should exit with code 0. Open [ESCALIORA](http://localhost:3000) and [Mailpit](http://localhost:8025). Both bind to loopback. Keep the same Compose project name across restarts to reuse the database and private files. For a clean teammate check, use the same instructions on a fresh checkout and Docker installation. No source staging, indexing, fixture import or account seed is required.

To stop and retain your data:

```powershell
docker compose -p escaliora-phase1 down
```

## Five-minute demonstration

1. Choose **Start a complaint**, create your account, then choose **New complaint**. Describe the issue and company. Save the complaint, open **Evidence**, upload a supported document such as a TXT receipt, PNG or PDF, and open its private preview.
2. Return to **Overview** and choose **Edit complaint**. Compare the amount, order reference and other values against the uploaded document. Enter only the facts you can confirm, then **Save complaint**. Keep an uncertain identifier blank.
3. Choose **Mark registered** followed by **Start awaiting response**. For a genuine rejection, choose **Rejected** under **Company response outcome** and **Record response**. For a rehearsal of missed deadlines, set a past deadline on the demo complaint and reopen it after the worker's next 15-second scan. Choose **Start company escalation**.
4. In **Escalation draft**, open **Review source set 7e3702abe814**. Check the source titles, locations and passages, then **Approve these sources for my drafts**. Choose **Prepare local draft**. Select relevant facts and applicable quoted passages, choose the requested outcome and **Save new version**. Read the displayed wording and citations, then choose **Approve saved version** for that version.
5. Enter a demonstration grievance-officer email, **Preview email**, review the recipient and text, then **Approve and send this email**. Open Mailpit to inspect the captured message. Everyone with access to the local Mailpit UI can see its contents. Use a trusted computer.
6. In **Case packages**, select **e-Jagriti** and the evidence to include. Choose **Prepare package for review** and open the complaint and annexure previews. Confirm the wording and readability, **Approve this package**, then **Download approved ZIP**. Open the complaint PDF and annexure and compare them to your saved facts and original document.
7. For **National Consumer Helpline**, open the unresolved-complaint kit and confirm its fields first. If an option is missing, enter the exact text WhatsApp displays. Confirm the kit, select the evidence, preview and approve the NCH package and download it. Follow the enclosed checklist manually. Record handoff or a docket only after it actually occurs.

Account controls include an export of the account and original evidence and a password-confirmed deletion flow. Downloads and backups are private copies under the operator's control.

## Optional browser rehearsal and verification

With the app running, these commands create a fresh demonstration account and receipt through the normal UI. The rehearsal is optional and makes no model requests. It leaves the demonstration data in the local database. Install Node.js with npm for this check.

```powershell
Push-Location e2e
npm ci
npx playwright install chromium
npm run showcase
Pop-Location
```

For the full PostgreSQL suite, create the separate test database once on a fresh installation and run the test profile. Skip the create command if the test database already exists. The vector-retrieval regression downloads its model on first use. The app's manual draft path needs only the bundled passages.

```powershell
docker compose -p escaliora-phase1 exec -T db createdb -U escaliora escaliora_test
docker compose -p escaliora-phase1 --profile test run --build --rm tests
```

## Data flow and limits

```mermaid
flowchart LR
  Browser --> Next[Next.js on localhost]
  Next --> API[FastAPI]
  API --> DB[(PostgreSQL with pgvector)]
  API --> Files[(Private evidence volume)]
  Catalog[Bundled public excerpts] --> API
  Worker[Deadline worker] --> DB
  Worker --> Mailpit
  API --> Mailpit
  API --> ZIP[Reviewed filing copies]
```

```mermaid
erDiagram
  USER ||--o{ COMPLAINT : owns
  USER ||--o| SOURCE_APPROVAL : makes
  SOURCE_CORPUS ||--o{ SOURCE_APPROVAL : identifies
  COMPLAINT ||--o{ EVIDENCE : contains
  COMPLAINT ||--o{ DRAFT_VERSION : versions
  COMPLAINT ||--o{ SUBMISSION : records
  COMPLAINT ||--o{ PACKAGE : prepares
```

- The 40 public excerpts are a dated source set. Review applicability and the original official source when selecting citations. Facts, citation selection and final wording require human review.
- The web API blocks hosted extraction and generation. Only the optional synthetic evaluation command can receive Gemini credentials. It checks the frozen label manifest and fixture hashes. The separate runner has no complaint database credentials or private evidence mount. Use only an unpaid key if you choose to run it. See [evaluation instructions](docs/evaluation.md).
- Reminders run while Docker and the worker are running. Company and demonstration NCH emails terminate in Mailpit. Portal submissions, signatures, notarisation and any actual filing are manual.
- The PDF conversion limits are 200 pages and 80 MB of source evidence per package. The default upload limit is 20 MiB per file. If an illustrated Word document or email with attachments cannot be faithfully converted, upload and review a PDF copy.
- For local backup and isolated restore verification, run the following from the project root. Backup briefly stops the API and worker. Store the resulting private directory securely.

```powershell
$backupDir = "private-backups/check-" + (Get-Date -Format yyyyMMdd-HHmmss)
python scripts/backup_restore.py backup $backupDir --project escaliora-phase1
python scripts/backup_restore.py verify-restore $backupDir --project escaliora-phase1
```

See [PROGRESS.md](PROGRESS.md) for check results and the remaining teammate sign-off.
