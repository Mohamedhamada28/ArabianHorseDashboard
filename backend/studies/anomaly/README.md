# Pedigree anomaly study

Starting commit `910df090bcc1039591dc0f236246234f289f07a1`. Research only. **No incremental benefit has been established.** Leave clinical, registry, COI and dashboard decisions unchanged.

## What ran

The original scoring routine was replayed using the SHA-pinned P5 workbook and historical comparison exclusions. Of 6,031 identities, 334 passed the original kNN threshold (0.010127 rounded), 233 triggered rules and 150 triggered both. The 12 historical positives were all in the intersection. The union contains 417 keys. The Python extraction saved six-decimal scores before the workstation disconnected. The rounded comparison reproduced the exact flag count. Rounding to the nearest six decimals could only add ties at this boundary, so equality of counts also verifies membership. The six-method full-cohort job did not complete. No full-cohort model performance is reported.

| Historical group | Count | Documentary log entries | Anomaly | Normal pair | Unresolved among logged |
|---|---:|---:|---:|---:|---:|
| kNN only | 184 | 184 | 1 | 6 | 177 |
| Rules only | 83 | 9 | 0 | 0 | 9 |
| Both | 150 | 7 | 2 | 0 | 5 |
| Neither | 5,614 | 4 | 0 | 1 | 3 |

The small comparison samples are purposive and include difficult cases. Unsampled identities have unknown outcomes. Three of the four unflagged controls were unresolved, including two known number disputes. AF Al Watan's recorded parent pair is supported in the Emirates Racing Authority pedigree of AF Jameea. These controls cannot estimate specificity.

[Evidence ledger](evidence.csv) is keyed by original ID. All 184 kNN-only candidates had a focal search. A second pass used available child context. Lexical hits are triage leads from indexed text, including excerpts, not labels. A term can occur elsewhere in a chart. Absence of a match is not evidence of an error. Some queries produced no relevant URL. No owner information or raw workbook is included.

The outcome is a documented conflict or agreement for a focal direct family or registration claim. Normal requires both recorded parents supported in the relevant family. It does not verify every occurrence, distant generation or alias. Competing dam IDs contradicted by a child-linked pedigree count as transcription or identity coding anomalies. Spacing variants alone stay open. No records were changed. A second human adjudicator and source-blinded review remain necessary. Public records may republish the same studbook.

### Confirmed conflicts in this screen

* **SALYMAH, ANC-00086.** Two original numeric values, 20528 and 20628. EAHS pedigrees for [KA Nameer](https://eahs.ae/horseDetails?horseId=12f1f289-ab68-4e76-bda8-56f450d8590f) and [Maha Al Thahab](https://eahs.ae/horseDetails?horseId=a1b9dad2-97ee-4062-93cc-effa48ef86bf) use 20628 behind Shanghai EA. The second number's origin is undetermined. The legacy kNN caught this key while the narrow parent/name/role rules missed it. It is already covered by the deployed registry's REG mapping. A deterministic multiple-number check catches this case directly. The original kNN did not take registration as input.
* **KHIDAR, ANC-00091.** Competing Elizia and Elizja keys. [ANICA XIV p173](https://anicahorse.org/wp-content/uploads/ANICA-StudBook-Volume-XIV-Birth-year-1991-2013-N.IT-17.501-19.000.pdf#page=173) and the EAHS pedigree support Ansata Sinan and Elizja. Both methods flagged it.
* **THE ELIXIR, ANC-00385.** Competing Jaliva and Jaliya keys. [AECCA p857](https://aecca.es/wp-content/uploads/2024/06/ilovepdf_merged-2_compressed.pdf#page=857) identifies the latter behind Alixir with Hi-Fashion MreeKh. Both methods flagged it.

## Equal-budget pilot on previously alerted identities

The original hash split selected 298 of 6,031 identities where SHA256 of UTF-8 `horse-blind-v1/<ID>`, interpreted as a big-endian integer, is divisible by 20. Only 22 of those 298 are in the recovered alert union. The pilot ranks those 22 alone. None are from the original 12. The other 276 test identities were unavailable for modeling. Selection on prior alerts enriches conflicts and introduces selection bias. Do not extrapolate these results to a prospective queue.

The pilot reference has 321 identities. Another 74 were purged for overlap of normalized subject names, parent names or numeric registrations with the test panel. Normalization lowercases and removes non-letter and non-number characters. A stricter sensitivity run additionally drops shared child context and capped development child lists, retaining 208. Some child lists in the holdout are truncated. Unseen relationships and distant kin may cross this pilot split. Full co-tree separation is pending. Historical exclusions affect selection into the union, but no dispositions, reviewed targets, corrections, or documentary outcomes are inputs to the newly fitted scores. There was no parameter search. This is exploratory and lacks a fresh blinded validation sample.

Only 4 of 22 test outcomes were adjudicated (18.2%). The two normals were Essence of Marwan EA and Rosa La Valentina. Only two conflicts are established, both already flagged by the rules. **No method adds a confirmed conflict beyond the rule set in the panel.**

| Method | Hits at 5 | Unresolved at 5 | Precision bounds at 5 | Reviews per hit at 5 | Hits at 10 | Unresolved at 10 | Precision bounds at 10 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rules | 1 | 4 | 20–100% | 5 | 1 | 9 | 10–100% |
| Rare tree count | 0 | 5 | 0–100% | — | 0 | 10 | 0–100% |
| 5-NN | 2 | 3 | 40–100% | 2.5 | 2 | 8 | 20–100% |
| Isolation Forest | 0 | 5 | 0–100% | — | 2 | 8 | 20–100% |
| Local Outlier Factor | 1 | 4 | 20–100% | 5 | 2 | 8 | 20–100% |
| One-Class SVM | 0 | 5 | 0–100% | — | 1 | 9 | 10–100% |

The bounds are confirmed/K through (confirmed + unresolved)/K. They are identification bounds, not confidence intervals. No confirmed normal fell in any top ten. This cannot estimate a false-positive rate. Different methods retrieve different numbers of unverified entries. Reviews per confirmed hit measures observed yield only. Precision, recall, F1, PR-AUC, population error rates and workload savings cannot be inferred. Fourteen rule positives tie, so the rule top five can contain zero, one or two of the known conflicts. At K=5 stricter purging moves Isolation Forest from zero to one and LOF from one to zero. No winner is justified.

### Reproduction and interpretation

Run `node backend/studies/anomaly/pilot.cjs` to print both budgets, score rankings, kNN neighbors and exact per-feature distance contributions. The file contains the 417 de-identified alert keys with rule and kNN flags and derived counts. Unflagged keys are the complement within P5. The JavaScript functions and checks ran in V8. Numeric flags are for historical comparison. The pilot refits kNN, so its scores are distinct from those flags.

All fitted pilot methods see development-standardized log1p tree, sire and dam counts, registration excess and a same-name-parent indicator. Rules use the original binary output. Rarity is inverse tree count. Ties use a fixed multiplicative hash of the accession suffix. Forest uses 300 random isolation trees of up to 256 samples. LOF uses 20 neighbors and a density floor. The RBF one-class SVM solves the capped dual with nu 0.05, gamma 1/5 and gap below 1e-7. Higher scores mean more unusual within that method only. For both confirmed pilot conflicts, differences in tree frequency account for the entire 5-NN distance. The closest reference cases already have matching parent counts. The largest score, ANC-04568, chiefly reflects missing sire information. It remains unresolved.

## Pending full-cohort run

From backend with the project environment and HORSE_ARCHIVE_DIR set to the private P5 directory, run `python -m studies.anomaly.benchmark PATH_TO_P10_XLSX NEW_PRIVATE_OUTPUT_FOLDER`. [benchmark.py](benchmark.py) checks the workbook hashes. It uses P10 only for the historical comparison exclusions. Original P5 features include conflict counts, role and registration reuse, parent concentration, missingness, repeated nodes, child frequency and alias variation. Sex and years are available indirectly from numeric EAHS root candidates only. A candidate match is not a verified identity. A zero year-conflict flag can mean no year information. Reference fitting excludes shared trees, direct parent/offspring, shared immediate parents and common numeric keys across test and development.

The script writes Identities.csv, Ranks.csv, Explanations.csv and Review.json outside source control. Standardized deviations are descriptive, not causal explanations for forest or SVM scores. The full script and application tests still need the workstation. It uses more features and different estimators than the restricted V8 pilot. Do not substitute the pilot results for that run. Before deployment, freeze a new family-disjoint prospective panel and adjudicate the complete union of top-K lists plus probability-sampled controls without score disclosure. Measure review time and include the existing registration checks as a comparator. No dashboard, clinical prediction, registry, COI, hosting, book or presentation change is part of this study.
