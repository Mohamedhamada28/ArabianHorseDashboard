# P10 evidence presentation

## Problem

The research UI showed raw `UNKNOWN` codes and the PDF still repeated four
empty clinical distributions plus model abstention. Those values describe a
lack of evidence; their display did not tell the user what was needed. Arabic
PDF numeric ranges shared bidirectional text lines with labels, reversing
the apparent lower-to-upper order.

## Behavior

Presentation helpers describe the missing evidence in each context. The
optional conditional offspring COI remains labelled as an unverified identity
scenario and leads the summary when requested and calculable. Pedigree
coefficients without accepted identity evidence show the documentary
requirement. Clinical status without variant-specific evidence shows the
laboratory-evidence requirement. Hypothetical input controls request a
genotype; synthetic results remain benchmark demonstrations.

The PDF uses a single evidence statement instead of repeated empty real-record
clinical cards. It retains available conditional results, independent matrix
checks, assumption details, identifiers under review, pedigree completeness,
research genotype ranges, reference URLs and the dataset fingerprint. Arabic
labels and numeric values occupy separate cells; numeric cells explicitly use
LTR shaping. Optional independence estimates remain opt-in.

## Data invariants

- API/DB `UNKNOWN`, NULL and the technical JSON export are unchanged.
- Missing values never become zero or laboratory results.
- Finite computed zero remains distinguishable from missing data.
- Raw graphs, identity decisions, genetic distributions and model artifacts
  are not edited. Identity and independence assumptions are not enabled by
  this patch.
- This patch does not install a generative AI provider or add a clinical ML
  classifier. The existing explanation is rule-based.
- Registration-number search remains available. No registration-source
  search filter is added.

## Release mechanics

This patch requires the exact files after `P10_Assessment_UX_Patch`. The
installer checks every source and payload hash before writing, saves an
external backup, verifies the result, and supports guarded rollback. No data,
credentials, runtime dependencies or model artifacts are included.

Restart the existing FastAPI process after installation because its report
module may already be loaded. Refresh Vite, run the assessment again and
export fresh reports. Existing downloaded PDFs remain historical outputs.

## Verification scope

Frontend tests cover missing/nonfinite values versus finite zero, contextual
status labels, nonclinical simulation wording, and immutable input data.
Report tests use explicitly identified presentation fixtures based on the
submitted example. They verify output text, evidence distinctions, preserved
inputs, numeric-cell direction and mode behavior. These checks do not
constitute an independent recalculation of the P10 scientific results.

The user runs Windows with Arial. PDF rendering is checked locally with the
available Unicode font and HarfBuzz; automatic wrapping remains enabled for
platform font differences. Live Windows/PostgreSQL testing is not claimed.

### Recorded local results

- 10 frontend tests passed; TypeScript and the Vite production build passed.
- 9 PDF presentation tests passed, without a database or model.
- Both language fixtures rendered to two pages and were visually inspected.
  Numeric ranges use explicit LTR cells; Arabic text is joined and unclipped.
- API, dataset loading, pedigree/identity science, genetic calculations and
  training source files match their pre-patch bytes.
- Local validation used fpdf2 2.9.0 / HarfBuzz 0.57.0, Vitest 5.1.2 and
  Vite 8.4.0. Package manifests and lock files were not changed.
- Browser smoke testing was blocked: no installed Chromium executable, and
  its download endpoint returned HTTP 403. No browser assertions or mobile
  screenshots are claimed. The temporary server was stopped.
