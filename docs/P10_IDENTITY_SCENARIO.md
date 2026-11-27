# P10 conditional cross-root identity scenario

This patch adds an explicitly opt-in research scenario, not a verified cross-root identity registry. It never changes confirmed COI, clinical genotype, model classification, partner ranking or P10 database records. P5 is not modified. Real-mode API requests without the flag behave as before.

## Evidence audit
Read-only SQLite and Excel inspection: 3,079 node IDs occur across multiple roots; 117 of these have Review_Disposition entries. Across the stored local graphs no child-ID/role pair has multiple known parent IDs, no parent ID appears in both sire and dam roles, and no node ID has differing names using SQLite upper(trim(name)). These structural observations do not establish identity: the normalized P10 tables already contain provisional selections and root-scoped graphs. Original registry evidence has not been independently checked.

## Calculation semantics
Only shared ANC IDs with identical normalized names are hypothetically matched, all other nodes remain root-scoped. Compatible edges are combined, and absent founders are unrelated and non-inbred. The combined graph may extend individual paths beyond the original four-generation view. Reject conflicting links, roles, invalid/cyclic graphs, special certificate or blocked roots, and pairs without repeated IDs. Compare Wright with tabular A diagonal. Existing review IDs are disclosed, including unresolved reviews. No source identities are approved by this operation. The number is neither a lower bound nor a clinically verified estimate.

## Validation performed
34 targeted Python tests passed (new scenario tests, pedigree/science, prior probability tests). One existing API integration test could not execute because pwdlib is absent from the review environment; it was excluded from the successful run. TypeScript source check passed with type dependencies recovered from the uploaded baseline. A seeded sample of 1,000 stallion/mare draws with replacement from P10 gave 489 conditional calculations and 511 withheld; maximum difference between methods was zero. Not an estimate of overall coverage. Live PostgreSQL, live browser, API integration and PDF visual checks remain to be performed on the user's machine.

Examples:
- AHF-00031 x AHF-00009: 0.031494140625, 3 matched IDs, 8 paths.
- AHF-00031 x AHF-00017: 0.0419921875, 7 matched IDs, 4 paths.
Both examples contain reviewed ancestor IDs ANC-00039 and ANC-00071. No clinical result changed.

## Usage
In Real evidence mode, select both parents, explicitly enable Optional research COI, and calculate. The separate Conditional offspring COI panel and PDF identify assumptions. The original Insufficient Data status remains. Uncheck to remove the scenario. This does not introduce a verified mapping or solve the outstanding identity verification work.
