# Arabian Horse Breeding System acceptance report

This report records the release before workspace cleanup. Historical file paths and test counts below refer to that snapshot. The retired code, tests and intermediate data now reside outside the active project.

## Release decision

The local installation is suitable for demonstrating the four research workflows using the identified workbook. Real-world clinical performance and deeper pedigree relationships remain unvalidated. Deployment to an external production environment and disaster recovery certification are outside this local acceptance run.

## Architecture and cutover

The previous React/Vite application used a mixture of Node/SQLite services, a much smaller PostgreSQL operational horse table, and a larger set of imported source batches. Its previous horse selector could address only 78 operational entries. The release uses the existing React shell styles, FastAPI authentication, PostgreSQL, Alembic, and the existing tabular relationship routine. Login and token refresh continue through the original authentication API.

Alembic revision `0008_research_release` creates a read-only, security-invoker view joining the original file, batch and source row IDs. Its publication predicate checks the full release digest, file name and import state. The research repository reads exclusively from that view. Its single in-process cache is keyed by the approved release version. Source row queries use the existing batch, worksheet and row index. Search scans the small in-memory cohort and returns 40 records per page.

The database contains three historical/source batches. Exactly one batch and 134,042 rows appear in the published view. The 78 legacy operational horses and their private original history remain outside the published view. The database retained one existing user and eight roles. Obsolete navigation, Node proxy, seed scripts and background analysis worker were detached from the active entry points. The SQLite database, old frontend and Node harness were moved into a reversible local archive. The supplied workbooks retain their original locations. No user account or historical source row was permanently erased.

## Published dataset

| Workbook contents | Checked count |
| --- | ---: |
| Worksheets / non-empty data rows | 28 / 134,042 |
| Studbook horses | 1,639 |
| Recorded pedigree positions | 47,637 |
| Ancestor identities / parent-role decision records | 6,031 / 12,062 |
| External ancestry review items | 387 |
| Genetic health rows | 9,854 |
| Canonical horse and condition pairs | 6,556 |
| Verified real genotypes | 0 |
| Fictional horses / fictional pedigree edges | 2,160 / 2,880 |
| P5 benchmark matings / family groups | 1,200 / 30 |

Imported keys preserve the original worksheet/column spellings, row numbers and available values. The verifier compared each non-empty data row to its PostgreSQL record and generated field type and missing-value counts. The preserved source workbook carries the original spreadsheet formatting and formulas. The database captures the workbook's saved values. The full [data dictionary and release digest](RESEARCH_DATA_DICTIONARY.json) identify this exact version.

The Horses sheet includes geldings and missing sex values. All 1,639 horses are searchable. The mating selectors admit the 718 recorded stallions and 862 recorded mares. Selection by a missing identifier or by two incompatible parental roles fails validation.

## Scientific workflow

**Pedigree.** Each horse has 30 possible ancestor positions across four generations. Positions use ordered S/D paths. Repeated ancestor identifiers share an underlying graph identity. Visual links retain the sire and dam branches. Node details expose the source, graph status, review flags and applicable parent decision. Eligible and internally derived positions use the P1 analysis identifier. Blocked relationships remain visible for review. Derived links and provisional consensus retain their evidence labels. The graph does not merge horses on a shared name. For matching a studbook horse to an ancestor namespace in a prospective mating, 187 records met the unique EAHS registration and corroborating name rule.

**COI.** Wright's path calculation sums `(1/2)^(n1+n2+1) × (1+F_A)` over sire and dam paths that intersect only at their common ancestor. Each contributing ancestor's coefficient is evaluated recursively. The independent numerator relationship matrix supplies `A[x,x]−1` for the same bounded graph. Both methods assume unrelated, non-inbred founders outside the available scope. They agree at absolute tolerance `1e-10` for all 1,635 calculable Stage 2 subjects and every P5 benchmark mating. Unrelated parents, first cousins, half siblings, full siblings and parent–offspring pairs have expected offspring coefficients of 0%, 6.25%, 12.5%, 25% and 25% respectively in the closed test pedigrees. Tests also cover an inbred common ancestor.

Prospective offspring F equals the kinship of its two parents. Their additive relationship is twice that kinship. Within a partial pedigree, a computed zero means the eligible graph and frontier assumptions produced zero. Unrecorded relationships can change the result. The project screening bands start at 3.125% for MEDIUM and 12.5% for HIGH.

**Inheritance.** Each parent contributes one allele. For known mutant dosages the transmission probabilities are `p = sire_dosage/2` and `q = dam_dosage/2`. The three offspring probabilities are `pq` for two mutant alleles, `p(1−q)+(1−p)q` for one, and `(1−p)(1−q)` for none. All nine dosage combinations were tested for all four conditions. A missing dosage yields unavailable probabilities. Hypothetical selections and fictional families never write to a clinical record.

The disease descriptions and variant references are read from the workbook. The four laboratory references are [UC Davis CA](https://vgl.ucdavis.edu/test/ca), [LFS](https://vgl.ucdavis.edu/test/lfs), [SCID](https://vgl.ucdavis.edu/test/scid) and [OAAM](https://vgl.ucdavis.edu/test/oaam). The OAAM1 assay addresses one molecular form. The project has no verified real genetic test results.

**Integrated assessment.** The exported JSON identifies the release, both parents, eligible shared ancestry, coverage, kinship, individual path contributions, assumptions, four variant scopes and sources, simulated distributions, clinical evidence state, deterministic tier, model output and next step. A missing input causes model abstention. A missing or unverifiable model artifact leaves the deterministic calculation available. Model disagreement is explicitly flagged and the deterministic result retains priority.

## P5 training and evaluation

The target is the workbook's synthetic `Combined_Demo_Risk`. The combined tier is the higher of the illustrative COI band and the variant band. For the supported diploid dosages every positive affected probability is at least 25%, which triggers HIGH. Zero affected probability is possible with documented simulated genotypes. Real missing values do not enter these rules as zeros.

Inputs are the eight variant dosages, four shared-variant flags, their sum and the independently calculated offspring COI. IDs, fold assignments, saved predictions and target-derived tiers are excluded. Five outer GroupKFold splits each used 960 training cases from 24 families and 240 held-out cases from six different families. Three inner group-disjoint folds selected Random Forest depth. Tree ensembles use raw numeric inputs and require no scaling. The final forest used 120 trees, depth 6 and seed 20261117. Decision Tree was used only for evaluation. The earlier P4 results remain historical workbook evidence.

| Metric | Random Forest | Decision Tree baseline |
| --- | ---: | ---: |
| Accuracy | 100% | 100% |
| Balanced accuracy | 100% | 100% |
| Macro F1 | 1.000 | 1.000 |
| LOW precision / recall | 1.000 / 1.000 | 1.000 / 1.000 |
| MEDIUM precision / recall | 1.000 / 1.000 | 1.000 / 1.000 |
| HIGH precision / recall | 1.000 / 1.000 | 1.000 / 1.000 |

The pooled confusion matrix was diagonal for both models with 554 LOW, 239 MEDIUM and 407 HIGH. Family overlap was zero in every outer fold. Repeating training reproduced the fold scores, selected parameters, class counts and feature importance. This measures imitation of the synthetic rules on held-out families. It supplies no estimate of disease prevalence or clinical predictive accuracy. [Full evaluation, confusion matrices and fold membership](P5_EVALUATION.json).

## Active API

Account routes under `/research` require `registry.read`. The explicitly published read-only endpoints are also available under `/guest/research`. Guests can run stateless simulations and download their reports. Account and administration endpoints do not accept a guest identity. Offsets and categorical fields are validated. Dosages must be integers from 0 through 2 or unknown. Private model files and source documents are outside the deployed frontend.

| Method | Path under /api/v1 | Result |
| --- | --- | --- |
| GET | /health, /health/ready | Service and database readiness |
| POST | /auth/login, /auth/refresh, /auth/logout | Authenticated session lifecycle |
| GET | /auth/me | Account and permissions |
| POST | /auth/register | Existing registration policy |
| GET | /research/summary | Coverage, release digest, conditions and open evidence |
| GET | /research/horses | Search and pagination within the selected cohort and role |
| GET | /research/horses/{uid} | Profile, four-generation positions, comparison, COI and clinical record |
| GET | /research/reviews | Searchable original evidence review entries |
| POST | /research/genetics | Variant-specific hypothetical cross and Punnett square |
| GET | /research/benchmark | Lookup of synthetic scenarios and parental IDs |
| GET | /research/evaluation | Actual training metadata and historical workbook evaluations |
| POST | /research/assessment | Complete downloadable mating report payload |

## Verification

- Backend suite passed 140 tests, including 48 release tests and historical regressions. Six additional archived SNP analytics tests passed.
- Vitest passed 51 tests. The production TypeScript and Vite build succeeded. Ruff passed on the application, scripts, tests and release migration. The active frontend lint check passed. Historical code can still emit style warnings during a repository-wide lint. Pytest reported one dependency deprecation warning from the Starlette HTTP test client.
- Chrome exercised the built application at 1440×900, 820×1180 and 390×844 with genuine viewer login, PostgreSQL source data, React navigation, search, empty results, four-generation graph interaction, an unresolved COI, prospective offspring COI, an OAAM1 carrier cross, model evaluation and a parsed downloaded JSON report. A mobile table overflow found during the first run was fixed. See the [screenshot directory and measured viewport results](release-browser/results.json).
- Authorization checks exercised unauthenticated and unauthorized requests. The previously mounted dataset endpoint returned 404. Browser QA rolls its test identity and associated sessions back. All three viewports also exercised a real pair with model abstention, a hypothetical CA carrier cross and a fully fictional P5 pairing. The normal authenticated in-app browser showed 1,639 selector matches and the selected DANAT AL ARAB profile with 30 eligible positions.
- The file comparer verified 134,042 worksheet rows. A subsequent import recognized the same digest and existing batch. Local PostgreSQL readiness was also checked through the normal Vite proxy.

## Open evidence and operational boundaries

Individual COI remains withheld for AHF-00328, AHF-00382, AHF-00396 and AHF-00427. COI-0047, COI-0077 and COI-0078 retain their disputed mating status. The 387 review items require external evidence. A traceable source label and a confirmed clinical laboratory assay have different evidentiary roles. Conditional four-generation estimates cannot establish deeper ancestry or guarantee a healthy foal.

UI tests used desktop Chrome at three viewport sizes. Physical phone hardware, other browser engines and external deployment were outside this run. The local research release uses English interface copy with bilingual horse search. Authentication secrets and private storage require ordinary restricted operational backups.

## File inventory

| Change | Locations |
| --- | --- |
| Added backend release | `backend/app/research/{__init__,api,dataset,science,training}.py`, `backend/alembic/versions/0008_research_release.py`, `backend/research-constraints.txt` |
| Added verification | `backend/scripts/verify_research_release.py`, `backend/scripts/browser_test_server.py`, `backend/tests/test_breeding_release.py`, `tests/browser/research.mjs`, `src/research/research.test.tsx` |
| Added frontend | `src/research/{Workspace,Pedigree,Assessment}.tsx`, `src/research/{data,session}.ts`, `src/research/workspace.css` |
| Updated active wiring and import | `backend/app/main.py`, `backend/scripts/import_research_prototype.py`, `backend/pyproject.toml`, `src/App.tsx`, `index.html`, `vite.config.ts`, `package*.json`, `Dockerfile`, `docker-compose.yml` |
| Archived application | `archive/previous-release/` contains earlier SQLite/Node code, migrations, seed data, unused React pages, API client, historical tests and prior runbooks. `backend/app/legacy_app.py` supports historical backend regressions. Historical API tests use that entry point. |
| Documentation and evidence | Root and backend READMEs, this report, the field dictionary, P5 evaluation JSON and browser screenshots and results. |

See [installation, import, training and exact run commands](../README.md).

