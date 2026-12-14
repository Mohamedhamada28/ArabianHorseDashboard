# Final validation of pedigree anomaly review

**Keep the existing deterministic registry checks in production.** In the 317-identity evaluation panel, four coding conflicts were supported by documentary evidence. All four were already flagged by the full rules. The hybrid preserved the 17 rule alerts and found no further confirmed conflict. The 267 unresolved cases prevent a reliable claim that the methods are equivalent or that AI saves work. No fitted model can update a pedigree, approve an identity or make a clinical prediction.

## Scope and controls

The frozen run started from commit 7ffaa2a8c4e24c95e6158b1624ec965a8c61309b. The original 6,031-identity benchmark was rerun first. Its historical threshold partition was 184 kNN-only, 83 narrow-rules-only, 150 joint alerts and 5,614 unflagged. Its comparator flags 233, historical kNN flags 334, and 150 overlap. That analysis and the earlier 417-alert pilot are historical. The primary run here scores the complete 6,031-identity population through held-out predictions. Every row has one score per method. We report performance for the separately frozen 317-identity fold. Other folds are for coverage and reproducibility, not additional independent validation sets.

* Inputs are the SHA-pinned P5 workbook, 47,537 original positions and the horses sheet. Exclude all 100 derived positions. No corrected P7 or P10 edges, dispositions, source decisions or final labels enter fit. The final run accepts numeric candidate registrations under the original EAHS URL namespace. No verification-status field is required. Screenshot-only numbers and other namespaces are excluded from this feature. No transformations were fit across the full population. Shared key counts describe raw collisions. Identical candidate registration numbers cannot occur on opposite sides of a scored split.
* The full comparator preserves original parent, role, registration and name conflicts. It includes ancestor-level P1 queue flags, reused numeric keys, repeated identity paths, parents occupying both roles and sex or birth-year conflicts where a numeric registry match exists. The 387 original events include 254 parent, 116 role, eight registration, five cycle and four missing-position events. Root-only events remain with the root instead of being assigned to an arbitrary ancestor. Checks generated 244 distinct ancestor alerts. Identity resolution based on later evidence is excluded. Only 198 keys had candidate birth years. Missing years are not evidence of agreement.
* The fold is the SHA-256 integer of AH-independent-v3/ followed by the ID, modulo 20. Fold zero is held out of all development. For each fold purge overlapping roots, identities, immediate parent or child families, normalized aliases and numeric registrations. Family includes shared direct parents. Hidden relatives, homonyms and unrecorded paths remain possible. Training sizes span 382–904, with 821 for the primary fold. Other development folds may reuse observations across fits. The evaluation fold has no training role.
* No threshold or hyperparameter was tuned on the panel. Use fixed review budgets, original binary rule priority and a deterministic independent hash for ties. The 17 rule positives tie at K=10. Beyond 17, remaining baseline slots are hash ordered. Hybrid uses exactly the same explicit queue and ranks only other records by kNN. These are additional review slots, not extra production alerts. The hybrid component was fixed before evaluation. No data-driven model was selected for deployment.
* Standardize on training rows only. Rarity is reciprocal tree count. kNN is mean Euclidean distance to five neighbors. Isolation Forest has 300 trees, seed 42. LOF is novelty scoring with 20 neighbors. One-Class SVM uses the RBF kernel, scaled gamma and nu 0.05. Scores increase with unusualness and are not probabilities. Full input lists and measured run times are in the configuration and split files.

## Documentary evaluation

Panel SHA-256 `5633c733e4b15b64e3bba67b120c62dbdd86ba3364ecaebf22dcb979941dd464`. Across the seven methods, 251 distinct identities occurred in at least one panel top 100. These included four supported conflicts, 36 supported parent pairs and 211 unresolved identities. The entire fold was screened using names and family context without a score or rank column. This includes every method's top 100 and 40 hash-random controls sampled within the panel. Controls overlap candidate lists and are not independent negatives. Five controls had a supported direct pair, 35 remained open and none had a confirmed conflict. Sources and field-specific findings are in [adjudication.csv](adjudication.csv). Search excerpts were used for triage. A name hit alone never supplied a label.

The private run includes Screen.csv with searches and discovery leads. A lead records a search result and does not establish that its content was verified. Use the adjudication log for accepted evidence.

The endpoint is a supported data-quality conflict or a corroborated direct parental relationship. A normal label is local to that relationship. It does not prove every occurrence, registry attribute or remote generation correct. A coding conflict may be two identifiers for the same parent. It does not establish two biological parents. Review was score-masked, with no separate human adjudicator. Some identities appeared in earlier investigations. Public pages may copy the same register. Only 50 of 317 outcomes were resolved (15.8%). Source availability is uneven, particularly across languages.

| Key | Documentary finding | Rule rank | Hybrid rank |
|---|---|---:|---:|
| ANC-00131 | DF Halifa 6791 has competing Al Lahab and Al Lahas sire keys. EAHS via SG Labib and the SG Rowadah pedigree support Al Lahab with Asra Handama. [Source 1](https://eahs.ae/horseDetails?horseId=12f8d4c4-c350-4808-8fb3-b383e1662cd4) [Source 2](https://www.arabianessence.tv/events/the-1st-sharjah-kalba-arabian-horse-festival/224/horses/sg-rowadah/74283/) [Source 3](https://www.arabianessence.tv/horses/sg-labib-ae/73792/) | 6 | 6 |
| ANC-00803 | AB Nastrapsy has two dam keys within the Strastya OS line. Saudi volume 98 p191 via Nastya OS and Exagon OS via Strastya OS show Psytadel and Nastrada. Coding conflict only. [Source 1](https://kaahc.gov.sa/sites/default/files/2024-04/VOL.%2098_compressed.pdf#page=191) [Source 2](https://www.arabianessence.tv/events/the-arabian-horse-show-for-local-breeders-2026/1064/horses/exagon-os/34432/) [Source 3](https://arabigan.com/wp-content/uploads/2013/09/anc1b-1.pdf#page=2) | 2 | 2 |
| ANC-01521 | JJ Salina 5852 split between ANC-01521 and ANC-04151. EAHS confirms registration, progeny and JJ Senor Magnum x JJ Miss Sharello. Published profile concurs. [Source 1](https://eahs.ae/horseDetails?horseId=26ab390c-04fc-413d-86fa-5b39d7cae46d&title=JJ+SALINA) [Source 2](https://www.arabianessence.tv/horses/jj-salina/1646/) | 12 | 12 |
| ANC-03309 | El Nabila B has separate numbered and unnumbered dam IDs. Published Kubinec x 218 Elf Layla Walayla B pedigree matches Titan AS and Atticus lines. Identifier fragmentation only. [Source 1](https://arablo.hu/wp-content/uploads/2011/10/el-nabila-b-ahw-07-2009-pedigree.pdf#page=2) [Source 2](https://www.rosecityarabians.com/breeding-program/titan-as) [Source 3](https://thebestin.show/animals/atticus-enb/) | 4 | 4 |

## Equal-budget results

The lower bound is confirmed conflicts divided by K. The upper bound includes all unresolved slots as possible conflicts. These are identification bounds. They do not quantify sampling uncertainty. Normal rows are reviewed non-conflicts for this scope. They are a measure of review burden, not a population false-positive rate. “Cost” is observed reviews per confirmed conflict. A dash means there were no confirmed hits. No method yielded a confirmed finding outside the rule flags at any budget.

| K | Method | Hits | Normal | Open | Coverage | Precision@K bounds | Cost |
|---:|---|---:|---:|---:|---:|---:|---:|
| 10 | Complete rules | 3 | 0 | 7 | 30% | 30%–100% | 3.33 |
| 10 | Frequency | 0 | 0 | 10 | 0% | 0%–100% | — |
| 10 | 5-NN | 0 | 0 | 10 | 0% | 0%–100% | — |
| 10 | Isolation Forest | 2 | 1 | 7 | 30% | 20%–90% | 5 |
| 10 | Local Outlier Factor | 0 | 0 | 10 | 0% | 0%–100% | — |
| 10 | One-Class SVM | 2 | 4 | 4 | 60% | 20%–60% | 5 |
| 10 | Rules + 5-NN | 3 | 0 | 7 | 30% | 30%–100% | 3.33 |
| 25 | Complete rules | 4 | 3 | 18 | 28% | 16%–88% | 6.25 |
| 25 | Frequency | 0 | 1 | 24 | 4% | 0%–96% | — |
| 25 | 5-NN | 2 | 7 | 16 | 36% | 8%–72% | 12.5 |
| 25 | Isolation Forest | 2 | 7 | 16 | 36% | 8%–72% | 12.5 |
| 25 | Local Outlier Factor | 0 | 0 | 25 | 0% | 0%–100% | — |
| 25 | One-Class SVM | 2 | 7 | 16 | 36% | 8%–72% | 12.5 |
| 25 | Rules + 5-NN | 4 | 5 | 16 | 36% | 16%–80% | 6.25 |
| 50 | Complete rules | 4 | 7 | 39 | 22% | 8%–86% | 12.5 |
| 50 | Frequency | 0 | 2 | 48 | 4% | 0%–96% | — |
| 50 | 5-NN | 3 | 14 | 33 | 34% | 6%–72% | 16.67 |
| 50 | Isolation Forest | 3 | 13 | 34 | 32% | 6%–74% | 16.67 |
| 50 | Local Outlier Factor | 1 | 3 | 46 | 8% | 2%–94% | 50 |
| 50 | One-Class SVM | 3 | 15 | 32 | 36% | 6%–70% | 16.67 |
| 50 | Rules + 5-NN | 4 | 13 | 33 | 34% | 8%–74% | 12.5 |
| 100 | Complete rules | 4 | 14 | 82 | 18% | 4%–86% | 25 |
| 100 | Frequency | 0 | 7 | 93 | 7% | 0%–93% | — |
| 100 | 5-NN | 4 | 25 | 71 | 29% | 4%–75% | 25 |
| 100 | Isolation Forest | 4 | 26 | 70 | 30% | 4%–74% | 25 |
| 100 | Local Outlier Factor | 3 | 15 | 82 | 18% | 3%–85% | 33.33 |
| 100 | One-Class SVM | 4 | 23 | 73 | 27% | 4%–77% | 25 |
| 100 | Rules + 5-NN | 4 | 25 | 71 | 29% | 4%–75% | 25 |

The 17 explicit alerts comprised four confirmed conflicts and 13 unresolved cases. None had a corroborated normal pair. The other 300 comprised 46 corroborated pairs and 254 unresolved cases. It would take 4.25 reviews per confirmed result to review just the explicit alerts. At 25 reviews the hybrid added eight non-alerts, including five supported pairs and three unresolved cases. The baseline's eight additional slots included three supported pairs and five unresolved cases. We cannot infer which queue would ultimately yield more discoveries. The three and five supported pairs are non-hits in the review queues, not false registration decisions.

At 25 reviews the baseline and hybrid each required 6.25 reviews per confirmed case. At 10 both found three. The first ten are identical by construction. The equal-budget data provide no demonstrated reduction in manual work. Normal-pair counts do not justify a population error estimate. We withhold point precision, recall, F1 and PR-AUC because unresolved outcomes are common and cannot be assumed missing at random.

## Sensitivity to prior screening

The historical P5 extractor conditioned registration intake on verification status. As a leakage safeguard, the final fit dropped that condition after screening, without changing the sample, feature set, labels, tuning or thresholds. This was a methodological correction. The panel hash, flags, and every panel metric were unchanged. Across 6,031 identities, 388 kNN scores differed by more than 0.0000001. All reported model times and saved validation estimators come from the status-free fit.

A secondary comparison excludes all 10 identities that also occurred in the pilot evidence log. The remaining 307 have no overlap with that log. Models were not refitted. Both rules and hybrid surfaced the same four conflicts at all four budgets, including 10. At 25 both had 18 unresolved and three corroborated normal pairs. The change at 10 shows why rankings tied on the rule indicator are sensitive to panel membership. This comparison is descriptive, not a second independent experiment.

## Feature ablation and cost

The following entries count confirmed findings for each fixed kNN feature set. No variant was promoted after seeing the labels.

| Features | 10 | 25 | 50 | 100 |
|---|---:|---:|---:|---:|
| All | 0 | 2 | 3 | 4 |
| Tree context, coverage, missingness and concentration only | 1 | 1 | 4 | 4 |
| Remove tree count, child count and repeated position count | 0 | 3 | 4 | 4 |
| Remove registration, names, aliases, sex and year features | 0 | 2 | 3 | 4 |

The context-only comparison tests whether the result relies on reproducing explicit conflicts. Omitting frequency features increased confirmed hits from two to three at 25, still below the four found by rules. Rare patterns can dominate distance. For ANC-02326 the minority parent share contributed 31.59 of 33.57 units. This case remains unresolved. Each kNN contribution averages squared feature differences divided by neighbor distance, with zero for exact matches. Contributions sum to the displayed distance.

Wall-clock fit and score times summed over 20 folds were Isolation Forest 48.45 seconds, 5-NN 0.21 seconds, Local Outlier Factor 0.74 seconds, One-Class SVM 0.49 seconds. These single-run measurements exclude loading, scaling, ablations and serialization. Frequency and rules use counts. The hybrid reuses kNN. Variable family coverage and low adjudication rates limit generalization.

## Validation and application safeguards

The five validation tests exercised the input filter, fold separation, scaler statistics and prediction replay, registration coverage and hybrid ordering, and precision intervals. The replay checked all 6,031 records against saved estimators, including the nearest-neighbor distance decomposition. Across 20 splits the measured maxima for overlapping IDs, direct families, aliases, numeric EAHS keys and pedigree roots were all zero. Each scaler's mean and variance matched its training matrix. These checks cover recorded links. A deeper, unrecorded relationship could still cross a split. Full-cohort scores come from different reference samples. Use the within-panel ranks for comparisons.

The backend suite passed 143 tests with one deprecation warning. All 18 frontend unit tests passed. TypeScript and the Vite production build succeeded. A Chromium check confirmed all four budget selections, seven rows, citations and viewport fit at 1440, 768 and 390 pixels. Guest entry, sign-in, all four modules, synthetic model agreement and JSON download passed at all three sizes on the local P10 test server. Tests exercised the existing searchable selectors and offline fallback fonts. The authenticated test server used an isolated local P10 staging database populated from the original files. The dashboard is a read-only snapshot. Rerunning the study does not change the app or its registry.

A two-way row comparison matched all six registry tables. The stored census still covered 618,916 pairs, 301,428 calculable and 1,034 with documented matches. Twenty-one Partner Discovery first pages matched in totals and order. Three assessment probes retained the expected conditional offspring COI, kinship, additive relationship and four-condition outputs. These checks supplement the scientific tests. They do not constitute a new calculation of all mating pairs.

## Reproduction

The [evaluation scripts](https://github.com/Mohamedhamada28/ArabianHorseDashboard/tree/research/p10-supervisor-feedback/backend/studies/anomaly) live in the project. Run from the backend directory using the existing environment. The saved estimators used scikit-learn 1.9.1 and NumPy 2.5.5. Set HORSE_ARCHIVE_DIR to the private P5 directory. Keep outputs private. Use a new output folder and only load trusted model files.

```sh
python -m studies.anomaly.benchmark PATH_TO_P10_XLSX HISTORICAL_RUN
python -m studies.anomaly.validation PRIVATE_RUN
python -m studies.anomaly.measure PRIVATE_RUN
python -m studies.anomaly.sensitivity PRIVATE_RUN
```

Set ANOMALY_ARTIFACTS to the absolute run directory before running pytest. The run stores per-fold preprocessing and estimators, three additional fold-zero ablations, per-key rankings and explanations, masked review inputs, random controls, configuration, testable overlap counts and equal-budget results. Random Forest remains a historical synthetic rule benchmark outside this analysis.
