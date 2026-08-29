# Validation Evidence — PROJECT-STRUCTURE-ARCHIVE-COMPAT-001 CS1

Attempt: Corrective Successor 1
Failed Original: `459190f9d29b9b9bed3d59fa522fad4f41d4d1dd`
Corrective parent target: `b7f10b3c07d41da681cf4d6c310d76c7bbf6f803`

## Original review disposition
Independent exact-diff review: `FAIL`.
Defect classes: tracked fixture privacy, legacy read-only fail-open, legacy source containment, case-directory reparse traversal, snapshot pre-observation authentication/reparse handling.
The failed remote branch was deleted before CS1 publication.

## CS1 implementation
- Legacy-ID records remain read-only regardless of any embedded schema version.
- Case-ID directories that are symlink/junction/reparse points fail closed.
- Legacy source/archive paths must resolve to regular files inside their canonical allowed roots.
- INBOX relative paths reject in-root reparse components before capture.
- Snapshot candidates are containment-checked, reparse-checked, size-checked and SHA-256-authenticated before observation or retrieval.
- Tampered snapshot behavior preserves the prior explicit hash-mismatch error class.
- Stage-owned tests use synthetic identifiers and metadata only.

## Behavioral evidence
Focused Archive/security suite: `30/30 PASS`.
Full Director suite: `159/159 PASS`.
Final pre-candidate stability: five consecutive runs, each `159/159 PASS`.

Private-vault E3 was executed locally with aggregate-only output:
- legacy case count: `2`
- archived document count: `10`
- INBOX file count: `11`
- all snapshots current: `true`
- all case verifications: `true`
- exact case-number ranking: `true`
No private identifier, party name, authority name, document name, or case content is recorded in this evidence file.

Evidence levels: focused/static E2; real private-vault behavior E3.

## Scope/security
- Protected Legal Core mutation: prohibited; exact diff check required before candidate.
- Project Source/legal-law mutation: prohibited; exact diff check required before candidate.
- Private case/INBOX content in Git: prohibited.
- New network/model/provider dependency: prohibited.
- `gitleaks`: availability must be reported honestly; unavailable is not PASS.
- Stage privacy scan must cover all Stage-introduced tracked files before commit.

## Pre-candidate scope results
- Stage-owned privacy scan: `PASS`.
- Cached Protected Legal Core / Project Source path count: `0`.
- Cached private Case/INBOX path count: `0`.
- New network/model/provider imports in candidate diff: `0`.
- Limited staged-diff secret scan: `PASS`.
- Python compile checks: `PASS`.
- `git diff --cached --check`: `PASS`.
- `gitleaks`: `UNAVAILABLE`; no PASS claim is made.
- Failed Original remote branch lookup after deletion: empty.
