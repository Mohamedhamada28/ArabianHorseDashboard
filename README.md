# Arabian Horse Breeding Decision Support

> **Term 1 release (P10):** This repository contains source, migrations, tests and project documentation. The approved P10 workbook, SQLite input and version-matched trained model artifacts are distributed privately to authorized team members, not committed to Git. PostgreSQL contents and personal accounts are not included. For the final P10 demonstration and setup, read [Term 1 handover](docs/TERM1_HANDOVER.md) and [P10 migration](docs/P10_MIGRATION.md). The earlier prototype/P5 import commands below are historical; do not use them to replace the final P10 release. Provision fresh local credentials using the documented configuration examples.

This academic research workspace uses React, TypeScript, FastAPI and PostgreSQL. The dashboard has four modules backed exclusively by the Final Research Prototype workbook. Browse the [local workspace](http://127.0.0.1:5173/).

| Module | Workflow |
| --- | --- |
| Pedigree Engine | Search the studbook by ID, Arabic or English name, or registration. Select an ancestor, inspect position-level evidence, compare two horses and consult the review queue. |
| COI Engine | Examine individual Wright paths and the independent relationship matrix. Select prospective parents to see offspring F, parental kinship and additive relationship. |
| Genetic Risk Engine | Inspect the four real clinical status records per horse or enter hypothetical parental genotypes to explore a Punnett square. |
| AI Breeding Risk Assessment | Select real or fictional parents, review pedigree and variant results, inspect deterministic and Random Forest outputs, and download the full assessment as JSON. |

## Run the existing installation

Start the API in one PowerShell terminal.

```powershell
Set-Location D:\ArabianHorseDashboard
npm run dev:fastapi
```

Start the frontend in a second terminal. Choose Continue as guest for read-only research access or sign in with an existing account. Guest mode lasts for the browser tab and supports calculations and report downloads.

```powershell
Set-Location D:\ArabianHorseDashboard
npm run dev
```

The Vite server proxies requests to the API on port 8002. Check PostgreSQL connectivity at [readiness](http://127.0.0.1:8002/api/v1/health/ready). Browse the [development API documentation](http://127.0.0.1:8002/docs).

## New local installation

Use PostgreSQL 18, Python 3.12 and Node 24. On a fresh PostgreSQL installation the provisioning script creates local migration and runtime roles and prompts for the administrative password. Keep credentials in the ignored backend environment file. Existing provisioned installations can start at the dependency or migration step.

```powershell
Set-Location D:\ArabianHorseDashboard
powershell -ExecutionPolicy Bypass -File backend/scripts/bootstrap-postgres.ps1
npm ci
py -3.12 -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -c backend/research-constraints.txt -e 'backend[dev]'
Set-Location backend
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe -m app.bootstrap_admin
```

Use the administrator bootstrap only when provisioning the first administrator. Credentials are entered locally at its prompts.

## Import, verify and train

Run from the backend directory. The archive filename and SHA-256 identify this research release. A concurrent or repeated import reuses its source batch. Import and publication use one database transaction. The verifier compares all non-empty worksheet records and their field values with the imported PostgreSQL rows, then checks the Stage 2 and P5 reference calculations.

```powershell
Set-Location D:\ArabianHorseDashboard\backend
$book = Join-Path $env:USERPROFILE 'Downloads/Arabian_Horse_Master_Dataset_FINAL_Research_Prototype.xlsx'
.venv/Scripts/python.exe -m scripts.import_research_prototype $book --dry-run
.venv/Scripts/python.exe -m scripts.import_research_prototype $book --apply
.venv/Scripts/python.exe -m scripts.verify_research_release $book --report ../docs/RESEARCH_DATA_DICTIONARY.json
.venv/Scripts/python.exe -m app.research.training
```

Keep the original workbook and the private model directory with PostgreSQL backups. The trainer writes the fitted pipeline and versioned evaluation manifest under the configured storage directory. A model trained with a different scikit-learn version requires retraining.

## Test

Back-end release tests require the published workbook and its trained P5 model. Browser tests use the built frontend, the real FastAPI routes and local PostgreSQL. A generated viewer, login sessions and audit entries live in an outer transaction rolled back when the QA process exits. Test runs use a separate signing key and an ephemeral loopback port.

```powershell
Set-Location D:\ArabianHorseDashboard\backend
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/ruff.exe check app tests scripts alembic/versions/0008_research_release.py
Set-Location ..
npm test
npm run lint
npm run build
npm run test:browser
```

The browser suite uses installed Chrome on this Windows setup. On another system install the Playwright browser with `npx playwright install chromium`.

## Evidence and limitations

All 6,556 canonical clinical statuses are UNKNOWN. Clinical decisions require independently verified parental identities and variant-specific laboratory evidence. The model imitates an illustrative synthetic policy. It has no measured clinical sensitivity, specificity or safety guarantee.

See the [implementation and acceptance report](docs/BREEDING_RELEASE.md), [field dictionary](docs/RESEARCH_DATA_DICTIONARY.json), [fold-level model evaluation](docs/P5_EVALUATION.json) and [browser checks](docs/release-browser/results.json).
