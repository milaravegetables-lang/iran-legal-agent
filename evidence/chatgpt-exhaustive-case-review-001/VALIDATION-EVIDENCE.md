# Validation Evidence — IRAN-LEGAL-CHATGPT-EXHAUSTIVE-CASE-REVIEW-001

## Identity and scope
- Attempt: Original.
- Exact parent: `51ec4e84203d943d3a5027433e3712a87ad6a7d0`.
- Branch: `stage/chatgpt-exhaustive-case-review-001`.
- Mutation surface: `integration/chatgpt-director/**` plus this Stage evidence only.
- Protected Position candidate diff: `0` lines.
- Project Sources diff: `0` lines.
- Skill/Legal Core diff: `0` lines.
- Local Director makes `0` model-provider calls and `0` network calls.

## Exact registry identity
- Coverage records: `80`.
- Workflow records: `48`.
- Coverage registry SHA-256: `0d9f44323e0416c00382cc1d99f8038d33c318c9969112b6a82b077a65970880`.
- Workflow registry SHA-256: `39402c8b806d03449cf900d5cdd5ba072e902665b06d9c4c1e0c091fb719c41b`.
- Universal mandatory lenses: `40`.
- Matrix fields per APPLICABLE/UNCERTAIN coverage: `10`.

## Focused tests
- `test_case_director.py`: `13/13 PASS` in `0.020s`.
- Tests prove exact 80/48/40/10 counts, deterministic Persian plan identity, relevant source resolution, complete-analysis acceptance, fail-closed rejection for one missing coverage record, one missing matrix field, one missing workflow, one wrong source hash, all-coverage-N/A bypass, all-workflow-N/A bypass, and a Core-Lens-N/A bypass.
- A first test invocation using `python -m unittest <Windows absolute path>` failed before test import because cwd was a WSL UNC mount; rerun as `python test_case_director.py -v` passed 10/10. No candidate mutation was required for that harness-only issue.

## ChatGPT-brain Mega-case E2E
- Input: synthetic multi-domain company/property/forgery/economic-crime/death/medical/digital/insurance/jurisdiction/urgent-relief case in Persian.
- Launcher Persian case SHA matched direct UTF-8 SHA exactly.
- Plan hash: `e7b729ed9012d3a4b6fba49c2f5f464c8f17a9bfc08be88feaa3e276a5a87a00`.
- ChatGPT screened `80/80` coverage records and `48/48` workflows and addressed `40/40` universal lenses.
- `22` coverage records were APPLICABLE/UNCERTAIN, requiring `220` non-empty domain-matrix cells.
- `17` workflows were selected as applicable.
- Local Director supplied `14` exact Source/reference files; all `14/14` existed and were read before validation.
- `analysis_validate`: `complete=true`, `error_count=0`, `warnings=[]`; this remained true after the final anti-bypass hardening.
- No live/current-law conclusion was claimed; currentness remained `NOT_ASSESSED` where official live snapshots were absent.

## Source readback packet
- `07-CONTRACTS-PROPERTY-OBLIGATIONS-DAMAGES.md` — `5becaa6a2472207f2a1ffb60ad4913dae14d96ca9d186d5b0760870b12d29767`
- `06-CIVIL-ROUTER-AND-PROCEDURE.md` — `4067f8bcd447ebb2d136eb5f456210b88131de2de26e32d89dda75f5f0f34825`
- `references/contracts-operations.md` — `019b99cf8e292f720f9a2f9fd0f764646a1bc0d39e994af679aebe79472fb778`
- `17-ENFORCEMENT-REGISTRATION-ADR-URGENT-RELIEF.md` — `4c954832b4acafbb7418be63465cdfcfc72665a75a9db3971a11db0b64cface1`
- `16-MEDICAL-FORENSIC-DIYAT-TRAFFIC-EXPERTISE.md` — `9a23ee4d1d1e15992e939425b388f49cb322451a084bcf5bd27ab7cd9dbcffc5`
- `09-COMMERCIAL-COMPANY-CHECK-BANKING-INSOLVENCY.md` — `cc841572a347bbe61b56c6a19ab5a5485ce320846bb14538509e687b796cb909`
- `04-CASE-FACT-EVIDENCE-DIGITAL.md` — `04425065632c146ae49471e8452ddc7ca4ab8ff20edd3407ee667007ad06c356`
- `13-FORGERY-CYBER-DOCUMENT-PRIVACY-MEDIA-IP.md` — `a955c2f65fad887c25bbdf505f1ab4e7bafc5b653bc88a3df90d205eed26c5b9`
- `11-CRIMINAL-ROUTER-AND-PROCEDURE.md` — `6cd06f6e84cc86cf39f1bab55b28b2ba5e02323400990da9fbec82a21429240c`
- `03-STAGE-JURISDICTION-DEADLINES-REMEDIES.md` — `5de10af9e33701657fa40c47b61b6819e40fd08464a0eacb80ba4e4a691b0596`
- `12-CRIMINAL-PERSONS-PROPERTY-ECONOMIC-OFFENCES.md` — `8ff384613a3978d9ea052fe3dc49ecd5cb398b38a59351a659a096d9f41ee2ad`
- `references/expert-medical-traffic.md` — `ee9b4fb3dda6ae021ce7e52fde66ff80895a015c78aa899678d39c95c1bcaba1`
- `05-LEGAL-DRAFTING-OUTPUT-CITATION-AUDIT.md` — `63c1a6cca0189d4c25be36b6236f2f345ed9d2254829970f65f3988e02dafa0a`
- `18-LEGAL-COVERAGE-SOURCE-MANIFEST.md` — `4be09adf92c71b212946c76c4123600b5b2ba69f21cd1d27053101ccbd809627`

## Fail-closed and performance evidence
- E2E analysis with only `CR-004` removed: `complete=false`, exactly includes `COVERAGE_MISSING:CR-004`.
- 30 direct local runs after final hardening: plan max `1.221 ms`, median `0.838 ms`; validate max `4.380 ms`, median `3.733 ms`.
- PowerShell parser errors: `0`; Python compile exit: `0`; transient cache items after cleanup: `0`.
- Control characters: `0`; secret-pattern hits: `0`.
- `gitleaks` was unavailable on this machine and was NOT claimed PASS; the bounded fallback pattern scan above is the only secret-scan evidence.
- Static banned-surface scan found one literal hit only inside the negative unit test list used to assert forbidden provider/network words are absent from executable Director code; no executable model/network surface was found.

## Acceptance limitation
This Stage proves deterministic ChatGPT orchestration/completeness, not live official-law completeness. The existing Coverage Registry still labels all 80 domains Partial/Route-Only/Unknown and the 38 official-source adapters remain Pending. The Stage therefore does not upgrade current-law, Human, or Live acceptance.