# Validation Evidence — IRAN-LEGAL-BIDIRECTIONAL-CLAIM-PROCEEDING-GRAPH-001

## Baseline and defect
- Parent: `dc8fea0e1881b315f9d7f6ca36ab184fdd44c3b2`.
- Confirmed pre-change reproducer: case expressly contained a reciprocal complaint; reciprocal claim was omitted; old validator returned `complete=true`, `errors=[]`, `warnings=[]`.
- New regression requires the same omission to return incomplete with `RECIPROCAL_CLAIM_MISSING`.

## Skill Authoring Director evidence
- Mother Skill `SKILL.md` SHA-256: `5B7C4B824D998A0BEAA47C262BBED236BDE8A78E9B34109DEAE28D19137CED7E`.
- References applied: specification/domain isolation, invariant integrity, evaluation design, evidence/release, security/authority.
- Protected Iran Legal Skill `SKILL.md` SHA-256 remained `423FB66179E627E90AD0A94C957826F529A9B26DE7537D26308A48D8C6596726`.
- `validate_skill.py --profile openai`: initial generic Python run was environment-blocked because PyYAML was unavailable; no PASS claimed for that run.
- Rerun using existing Hermes Python with PyYAML 6.0.3: `19 PASS / 0 FAIL / 0 WARNING`.
- Skill Authoring pre-draft integrity: first record attempt exposed two source-role trace defects and failed; record was corrected before freeze.
- Final pre-draft integrity snapshot: `sha256:2e576d8c67a51ad80894d82e9149225d033928dd2bbda4c2333d56e88f0ed0b2`; `23 PASS / 0 FAIL / 0 WARNING`.
- Authoring record: `C:\Users\milad\AppData\Local\IranLegalProject\authoring\IRAN-LEGAL-BIDIRECTIONAL-CLAIM-PROCEEDING-GRAPH-001\AUTHORING-INTEGRITY.json`.

## Deterministic regressions
Final focused run with `PYTHONDONTWRITEBYTECODE=1`: **32/32 PASS**.
Regressions include old omission reproducer, role reversal, defense-to-main, defense-to-reciprocal, defense-role mismatch, claim/proceeding binding, claim inventory, 12 cross dimensions, graph edges, source-family usage/currentness, 80/48/40 bypass controls, prompt-injection resistance, positive/paraphrased reciprocal detection, negated near-negative detection, and valid single-sided case behavior.

## Seven hard bilateral stress cases
Final stress result: **7/7 PASS, 0 FAIL**.
- C01 serious criminal + civil liability + diyat + forensic + CCTV + insurance: 11 coverage, 11 workflows, 10 source files, 5 source families.
- C02 contract + property + forgery + fraud + digital evidence + urgent relief: 12 coverage, 11 workflows, 11 source files, 2 source families.
- C03 company + CEO + bank + economic crime + breach-of-trust/insolvency: 13 coverage, 12 workflows, 9 source files, 3 source families.
- C04 medical malpractice + criminal + civil + diyat/arsh + expert + insurance: 10 coverage, 11 workflows, 10 source files, 5 source families.
- C05 military + administrative + forensic + diyat + causation + jurisdiction: 13 coverage, 11 workflows, 11 source files, 6 source families.
- C06 cyber fraud + multi-province + bank + operator + FATA + attachment: 11 coverage, 11 workflows, 10 source files, 5 source families.
- C07 Mega multi-domain: 22 coverage, 18 workflows, 13 source files, 7 source families.
Every case produced `complete=true`, `errors=0`, `warnings=0`; each reciprocal-claim removal, reciprocal-defense removal and cross-dimension removal mutation produced `complete=false` with the expected error. Missing-adapter false-live mutations were also rejected where applicable.
Result artifact SHA is recorded externally in the authoring evidence directory and will be rechecked before final freeze.

## PowerShell runner E2E
Representative bilateral military case through `run-director.ps1`:
- plan: 80 coverage / 48 workflows / 40 lenses; reciprocal signal detected;
- direct-plan and launcher-plan hash equal;
- positive validation: `complete=true`, errors 0, warnings 0;
- `SF-ARMED-FORCES-JUDICIAL` surfaced as `MISSING_ADAPTER`;
- negative omission through launcher: `complete=false` with `RECIPROCAL_CLAIM_MISSING`.

## Preservation / static / security
- Protected Position/runtime subtree diff vs parent: 0 lines.
- `workspace/project-sources` diff vs parent: 0 lines.
- Python compile: PASS; source-family JSON parse: PASS; PowerShell parser errors: 0.
- Banned model/network execution surface in Director/helper: 0 hits.
- Control bytes: 0; delta secret-pattern hits: 0.
- `git diff --check`: exit 0.
- Final test execution used no-bytecode mode and cache items after tests: 0.
- `gitleaks`: unavailable; no PASS claim. Fallback pattern scan only.

## Source-family semantics
Existing adapter records remain Pending unless separately implemented/live-validated. Explicit overlay families include mapped pending judicial decisions/registration/bank/insurance/medical/FATA/CRA and missing-adapter Ministry of Health, Armed Forces Judicial Organization, Tazirat and FARAJA-general families. The Director validates status declarations but does not retrieve current law or declare an adapter implemented.

## Pending freeze gates
This document is pre-freeze evidence. Remaining gates: final payload/scope check, Git commit/freeze, hermetic exact-candidate verification, exact remote branch binding, one independent final read-only review, reviewed-commit deployment, and post-deploy regression/stress replay.