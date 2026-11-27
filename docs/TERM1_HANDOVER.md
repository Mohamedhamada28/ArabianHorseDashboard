# Term 1 academic demonstration

From D:\ArabianHorseDashboard use two PowerShell terminals. Run npm run dev:fastapi in the first, then npm run dev -- --port 5173 --strictPort in the second. The local PostgreSQL application database and P10 read cluster must be running, with backend/.env configured. Open http://localhost:5173 and the API documentation at http://127.0.0.1:8002/docs. Confirm the dashboard coverage heading reads P10; see P10_MIGRATION.md for recovery.

1. Enter as guest or sign in. Review 1,639 primary horses, 49,170 pedigree positions, and the clinical evidence count. The 6,556 research scenarios and synthetic families are separate populations of records.
2. In Pedigree Engine search for registration 27115. Inspect the profile and four ancestral generations. In COI Engine look up AHF-00328 for its conditional 25% calculation; AHF-00403 is blocked.
3. In AI Breeding Risk Assessment choose a stallion and mare, then assess. Accepted identity evidence, optional hypothetical identity matching, and genotype research ranges have separate interpretations. Change a parent before resubmitting; the old assessment must disappear.
4. Export the current result as JSON or an English/Arabic PDF. In Genetic Risk Engine use a hypothetical carrier-by-carrier pairing to demonstrate 25% clear, 50% carrier, 25% affected for one specified recessive variant. OAAM1 covers the studied variant only.
5. For model evaluation select synthetic mode and a benchmark pair. Class-specific explanations sum probability changes along forest decision paths. Five family-held-out folds measure recovery of synthetic rule labels. The mathematical rule remains the reference.

React/Vite proxies /api/v1 to FastAPI on 8002. Authentication and operational data use the original PostgreSQL database. The research adapter reads the selected release, with P10 using its dedicated read account. See P10_IDENTITY_SCENARIO.md and P10_RESEARCH_BOUNDS.md for calculation assumptions.
Genetic Risk Engine: select Horse record and research scenario. Clinical evidence is separate from the individual Clear, Carrier and Affected scenario estimates. Expand assumptions for founder q. Live browser QA compared all three values to the profile API for all four conditions while switching AHF-00018 → AHF-00001 → AHF-00018. Clinical UNKNOWN labels, the OAAM1 limitation and the hypothetical carrier cross were verified. Six focused rendering cases and the frontend build passed.

## Add Your Horse

Horse Management is a standalone Super Admin page. Added Horses opens by default and lists all team submissions. Add Your Horse opens the creation form on the same page. All team profile API operations require the super_admin role. Public studbook browsing stays in Pedigree Engine.

A submission writes one TEAM-prefixed UUID profile and its supplied parent claims to the operational PostgreSQL database in one transaction. Both selected and manually named parents remain unverified. Selected studbook references retain the release fingerprint and source ID. Unknown parents produce no claims. Team submissions are outside the scientific dataset and do not receive generated DNA results or pedigree calculations.

The optional JPEG/PNG upload is limited to 5 MiB and 12 megapixels. Only a resized JPEG preview (at most 800 pixels on either side) is retained with the submission. Team profiles can be searched by name or internal ID and reopened in Added Horses. Editing, deletion and approvals are deferred to Term 2.

Verified with a rolled-back PostgreSQL fixture and an authenticated Chrome session: form submission, existing sire and manually named dam, photo display and profile retrieval after reload. API tests cover anonymous and viewer denial, invalid parents, dates, names and image content, linking a team parent, persistence across requests, and exclusion from research profiles.

## Six-member team registration

The operational database uses migration 0012_team_invitations. From the backend folder run `.\.venv\Scripts\python.exe -m scripts.invite_teammate` once per recipient. The CLI authenticates the issuing Super Admin, prompts for one recipient email, and copies the invitation directly to the Windows clipboard. Share it privately before issuing the next one. A repeat issuance for the same unregistered email replaces its previous code. Invites expire after seven days; pending invitations reserve team seats. The recipient uses Accept team invitation on the login screen. Registration grants super_admin and consumes the code in the same transaction. No public role selection is available.
