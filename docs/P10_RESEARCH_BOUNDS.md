# P10 research bounds and identity review patch

## Scope

No database, data release, ML model, credential, or migration changes. Real clinical genotype results remain UNKNOWN; pair COI and ML predictions remain withheld where unsupported. P5 and synthetic workflows retain their original behavior. The new cross-root candidate list does not merge identities or approve relationships. Same IDs and names are only a review lead, not identity evidence. The comparison currently covers repeated ancestor slots, not root-to-ancestor identity links or spelling variants.

## Mathematical method

Let X and Y be parental mutation transmission probabilities in {0, 1/2, 1}, with distributions supplied by the P10 research scenarios. With standard Mendelian transmission conditional on genotypes, the affected probability is E[XY], carrier probability is E[X]+E[Y]-2E[XY], and clear probability is 1-E[X]-E[Y]+E[XY]. Given only the two marginal distributions, the minimum of E[XY] is obtained by countermonotone coupling and the maximum by comonotone coupling (rearrangement inequality). The implementation greedily pairs probability masses in opposite or equal order, respectively. Bounds are exact over arbitrary joint distributions with the supplied marginals, up to floating-point error. This is not a confidence interval, a biological posterior, or a clinical risk estimate. Bounds are conditional on the assumptions and identity quality of the source distributions and do not address uncertainty in the marginals themselves. Extremes across different outcomes need not occur together. An optional point estimate explicitly assumes independence, which shared ancestry may invalidate.

## Interface

The mating assessment displays separate clinical and conditional research information, possible shared ancestor IDs awaiting review, and an opt-in independence scenario. JSON and report code preserve this distinction. The report generator includes a separate research-bounds section. No registry-location filters were added.

## Validation in the review environment

- 26 focused Python tests passed: prior pedigree/science tests and new bounds, candidate and guest assessment tests (mock dataset, no live PostgreSQL).
- 6,556 smoke checks paired each stored P10 marginal with a different stored marginal of the same disease; independence points within bounds and normalized. This is not testing all real mating pairs.
- 100 independent linear-programming comparisons of the affected bound endpoints passed.
- TypeScript project type-check passed with the original archive's identical package lock.
- The live Windows PostgreSQL/Vite/FastAPI integration, full frontend browser suite, and actual Arabic/English PDF visual rendering remain to be tested locally. Do not claim these have passed.

## Next work

Review cross-root candidate evidence using registry records, validate mappings and parent roles, add a documented approval lifecycle, and then enable scientifically justified cross-root calculations. Do not automatically merge same-name or same-ID occurrences. Review recommendation ranking and richer explanations after this is complete.
