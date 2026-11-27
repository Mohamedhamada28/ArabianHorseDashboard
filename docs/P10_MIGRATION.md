# P10 staging migration

P5 remains published by the unchanged public.research_release_rows view at production-schema revision 0008_research_release on local development PostgreSQL. Only the private loopback cluster's p10_stage database was upgraded to 0009_p10_stage. No frontend or model changes.

## Recovery

The restricted local backup is at %LOCALAPPDATA%/ArabianHorseRecovery/P5-20261127-112857. Keep the entire directory private. application/ is the pre-change application copy including dependencies, configuration, private files and models. p5.dump is the PostgreSQL 18 custom-format backup. pgdata/ holds the isolated SCRAM cluster; port and cluster.secret are private local connection settings. The latter is a credential: never print or commit it. This backup is on the same machine and does not cover machine loss.

Restoration was tested with pg_restore --exit-on-error into p5_restore after creating the original migration and runtime role names. The 30 public tables matched the live database on row counts and aggregate row-content fingerprints. The restored publication has 134,042 rows. The restored application loaded 1,639 primary horses using the runtime account against p5_restore, as did the live application. The restored database and application copy remain available. For a repeat restore, use a fresh local database owned by the migration role, restore the dump with the roles present, and override DATABASE_URL and MIGRATION_DATABASE_URL to point at the isolated database before starting the copied application. Never launch a recovery copy with unmodified live connection settings.

## Mapping

| P5 | P10 | Key, unit or evidence |
|---|---|---|
| Horses.Horse_ID | Horses_Import.Horse_ID -> horses.horse_id | Same primary IDs. Name_English -> name. Full workbook rows retain Arabic names, registry, source and parent claims. |
| Pedigree_Position / P1_Analysis_Ancestor_ID / P1_Graph_Status | Pedigree_Import.Position / Ancestor_ID / Status | Key (Horse_ID,Position). Four ancestor generations, 30 slots. UNKNOWN ancestor ID maps to SQL NULL; original cell preserved. |
| P1_Ancestor_Registry / P1_Parent_Edges | Local_Nodes / Local_Edges | Node key (Root_ID,Node_ID); both edge endpoints reference nodes in that root. No cross-root identity inference. |
| COI_Value / Pedigree_Completeness | COI_tabular_fraction / COI_recursive_fraction / Completeness_fraction | Fractions 0..1. Convert to percent only for presentation. Preserve known_positions, status and raw caution. |
| Disease_Classification and health source rows | Clinical_Import.Test_Status / Evidence_Status; Genetic_Scenarios.Actual_DNA_Status / P_Clear / P_Carrier / P_Affected | Compound horse/disease keys. Clinical, public ancestor evidence, founder priors and hypothetical probabilities remain distinct. No DNA promotion. |
| P5 review and simulated cohorts | Review_Queue, Review_Disposition, Synthetic_* and ML_* | Original source rows keyed by sheet and Excel row. Synthetic and benchmark rows stored in a separate relation, outside primary horses. |

Status semantics: PROVISIONAL_4GEN is provisional, partial pedigrees retain their founder assumption, CERT_LOCAL_IDENTITY_SCENARIO is conditional, and BLOCKED_PARENT_OR_DUPLICATE has NULL coefficients. Preserve original source labels for finer evidence distinctions. Clinical evidence remains unknown.

## Repeat import and validation

Use PostgreSQL 18, the backend virtual environment and the approved private input copies. Set MIGRATION_DATABASE_URL explicitly to the isolated local p10_stage clone, then run alembic upgrade head from backend. Set P10_STAGE_DSN to the same local database using a private connection environment. Never use the live database for these staging commands.

    python scripts/load_research_release.py ../data/private-files/Arabian_Horse_P10_Final_Academic_Dataset.xlsx --sqlite ../data/private-files/Arabian_Horse_P10_Prototype.sqlite --apply
    python -B -m pytest -q -p no:cacheprovider

Input fingerprints select the approved version. P5 uses its existing loader. P10 uses a transaction and advisory lock. Normalized tables are populated from pinned SQLite. All 31 workbook sheets are retained as source values. Before commit, the independent validator reads Excel and compares the seven normalized relations by keys and shared fields, compares SQLite values, and checks raw workbook values and scientific invariants. Excel floating-point roundoff is tolerated only at rel_tol 1e-14 / abs_tol 1e-15. A second import verified the existing release without inserting rows.

## Verified outcome

1,639 primary horses including all 76 with an Egyptian registry label; no P5 primary ID missing. 49,170 positions; 44,850 local nodes; 44,628 edges. 6,556 genetic scenarios and 6,556 UNKNOWN clinical records. Synthetic: 2,160 horses, 2,880 pedigree edges, 1,200 mating scenarios. AHF-00328 retains conditional 0.25 in both columns. AHF-00382, AHF-00396, AHF-00403 and AHF-00427 retain NULL in both. 86 backend tests passed, including three live migration-specific tests. One existing Starlette deprecation warning. Publication, authentication, UI and ML training were outside this step.
