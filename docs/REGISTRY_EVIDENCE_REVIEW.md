# Registry evidence review, 14 December 2026

Baseline `9db3318bea485e93d1f4bd90cb60452501b4bbe5`. Six of 269 decisions closed with scoped evidence. The remaining 263 include 140 parent conflicts, 115 sex or role conflicts, three cycles, three blocked calculations and two registration conflicts.

| Registry statistic | Baseline | Rebuilt | Change |
|---|---:|---:|---:|
| Unresolved audit rows | 269 | 263 | −6 |
| Canonical identities | 6,009 | 6,009 | 0 |
| Verified canonical identities | 368 | 368 | 0 |
| Supported cross-root identities | 1,782 | 1,784 | +2 |
| Corrected parental claims | 105 | 110 | +5 |
| Global parent edges | 2,347 | 2,353 | +6 |
| Potential matings | 618,916 | 618,916 | 0 |
| Calculable | 301,418 | 301,428 | +10 |
| Fully documented shared identities, pairs | 1,034 | 1,034 | 0 |
| Unavailable | 317,498 | 317,488 | −10 |

Three published family profiles replace unsplit keys for ten occurrences. Two profiles span multiple trees. The third has a single eligible occurrence. These scoped profiles do not increase the count of verified canonical registrations. Five parent decisions cover six graph edges because one side of Jamil's family was already undisputed.

The census covered 718 stallions × 862 mares. Pairs with neither overlapping keys nor a direct link remain unavailable under the existing method. Documented pairs require all shared identities to be supported. All ten new results are provisional, with expected offspring COI from 12.5% to 14.2578125%. No previously calculable value changed or became unavailable. Nine horses had partner-order changes affecting 2,611 list positions, including shifts caused by insertion. No individual COI change was required. The study does not establish safety for any mating.

## Reconciliation and tests

A prior scratch export contained 301,144 rows. It was excluded from the comparison. Replaying the pinned code across all 17,824 pairings involving the 24 review subjects yielded 6,701 calculable before and 6,711 after, with 12 fully documented in each subset. Applying this delta to the new full enumeration reproduces the committed baseline. The original scratch discrepancy remains unexplained. The original code was rerun for the affected subset only.

Database checks matched all 49,170 P5 and P10 position payloads and isolated the ten changed analysis positions. The private release check covered graph cycles, duplicate isolation and known pair calculations. The backend suite passed 35 tests with one deployment-only skip. Its release checks ran separately against the populated data and the new boundary assertions ran against persisted mappings. All 16 frontend tests passed with a Vite optional import warning. Live smoke tests checked the summary, audit search, assessment and partner pages. Rankings were recomputed across the full eligible census and checked against the first page from the application for 21 subjects retained in the analysis graphs.

## Evidence boundaries

The starting set contained 145 parent conflicts, 115 sex or role conflicts, four cycles, three blocked calculations and two registration disputes. The investigation grouped the 269 decisions under 149 subject keys, in descending order of affected trees. Separate decisions for sire, dam and role remain separately traceable. Each key had an external search. The source log distinguishes screened excerpts, inherited workbook references and supporting documents. Name variants were search aids only.

- **78, Jamil.** [ANICA VI, page 106](https://anicahorse.org/wp-content/uploads/ANICA-StudBook-Volume-VI-Birth-year-1978-98-N.IT-5.501-7.000.pdf#page=106) places Hadban Enzahi and Kamel together as alternate names in the Madkour I line, resolving the apparent contradiction with [Tutto Arabi](https://www.tuttoarabi.com/articoli/bloodline/jamil.pdf#page=3). Accept Madkour I and Hanan only where the ZT Jamara child and full archived trio agree. Five assignments. [All Breed](https://www.allbreedpedigree.com/zt%2Bjamara) was supplementary.
- **220 and 221, Bar Sama Halim.** [Tamima](https://www.arabianessence.tv/horses/tamima-albadeia/11102/) and [the sire profile](https://www.arabianessence.tv/horses/bar-sama-halim/10843/) support Ansata Ibn Halima and Bint Albadeia. The two profiles share a publisher. [Desert Heritage, page 14](https://www.desertheritagemagazine.com/articles/heritage/22_simeon%20sharav.pdf#page=14) and certificate 29 place Naderat opposite Bar Sama as the other parent of Sahlalah. Only one archived Tamima occurrence has the required parent pair. Do not extrapolate from the child name to more distant positions.
- **251 and 252, Mabrouka.** [Qatar II, entry 309](https://storage.googleapis.com/bkt-qrec-qa-dev-web-mob-app/Stub-books/PDF/Qatar-Studbook-Vol-2-EN.pdf#page=192) references the Egyptian registration E 599, EAO VI page 146. This is a studbook cross-reference. The original Egyptian volume was not independently obtained. Four occurrences agree on Talal El Thani, local registration 873, Ibn Akhtal and the Ikhnatoon × Lamia family. [Another Mabrouka profile](https://www.arabianessence.tv/horses/mabrouka/4296/) associates Azeezah Kareem with a different family again. The Adawy × Akeela claim stays isolated.
- **255, Elhafez Omar.** Certificate 1 contradicts the repeated ancestor at SS and SSSS. Confirm the P10 exclusion. No inferred replacement ID. This resolves a cycle decision without certifying a complete pedigree.

## Open registration conflicts

**386, PISTORIA.** Two occurrences of 12784 via Ajwan Al Zobair and two of 14686 via Enor and Muhran. [ECAHO](https://www.ecaho.org/shows-and-results/detail/polish-national-championships-pl-08-43) and [Arabian Essence](https://www.arabianessence.tv/events/dubai-international-arabian-horse-championship/116/mares-10-years-old-class-7/2415/) support a 24 February 2004 mare bred by Michałów, Gazal Al Shaqab × Palmira. Three digits differ. A single keystroke or adjacent transposition does not explain the discrepancy. Re-registration, an erroneous copied number and a namesake remain possible. Request both EAHS entries and the PASB export reference with the relevant foal records.

**387, GHAJARIY.** [ANICA X, page 112](https://anicahorse.org/wp-content/uploads/ANICA-StudBook-Volume-X-Birth-year-1983-2008-N.It-11.501-13.000.pdf#page=112) identifies a grey male foaled 14 June 2002, IT-12047 and AVS A 11695, Khidar × Esta-Passada. [ECAHO](https://www.ecaho.org/uploads/81955a1fc18837e8eb6243e8fb43ad08_menton_2017_qualifications.pdf#page=2) supports AJ Methael as offspring. Both paths pass through that same child. Removing the second digit from 53178 produces 5178. This supports a transcription hypothesis without establishing the correct number. Request an EAHS foreign-key crosswalk and AJ Methael's registration.

## Limits and reproduction

The review used publicly accessible pages, indexed excerpts, published pedigrees, studbooks, archived registry entries and the 52 supplied certificate images. Live EAHS detail requests did not return a usable crosswalk. AHA DataSource access was limited to public information. No private register search or verification by a registrar is claimed. Some searches returned only unrelated hits. Scans varied in legibility. Workbook dates were available at year precision for the comparison. Pages 48 and 52 are candidate mappings only. No DNA flag was used as a disease result.

Use the pinned private inputs and the existing HORSE_RECOUNT=1 path to regenerate the census. The frozen file's before field is the older pre-registry control. The report compares against the specified registry commit. Keep all provisional estimates conditional on the recorded four generations. A missing calculation is never a zero. Rankings include unavailable candidates at the end using the application's existing ordering. The public repository omits private row-level exports.
