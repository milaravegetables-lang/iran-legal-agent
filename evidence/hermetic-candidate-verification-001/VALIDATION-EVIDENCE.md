# Validation Evidence — IRAN-LEGAL-HERMETIC-CANDIDATE-VERIFICATION-001

## Identity
- Attempt: Original; pre-freeze validation.
- Baseline: `a650f21b5c2b3efcf633147db6afa726c5074073`.
- Branch: `stage/hermetic-candidate-verification-001`.
- Worktree: `C:\Users\milad\Desktop\q\iran-legal-hermetic-verification-001`.
- Git: `2.54.0.windows.1`; explicit binary `C:\Program Files\Git\cmd\git.exe`.
- Git binary SHA-256: `81ef35ae005ca9318018d18e3327578ce939fb99feaad6b2d7c8ab15f3de8db5`.

## Test history
- Initial implementation run: 13/15 passed; two failures were test-fixture defects (poisoned helper lookup and Windows read-only loose-object unlink), not verifier acceptance failures.
- After fixture repair, prior implementation: 15/15 PASS.
- Advisory pre-freeze inspector then identified material gaps: ambient PATH executable substitution; raw object type/OID confusion; empty-directory path omission; reparse/junction object-store boundary; NFKC separator re-tokenization; weak evidence assertions.
- Original remained mutable and was hardened before freeze; no corrective-successor family was opened.
- `py -3 -m py_compile verify.py test_verify.py`: PASS.
- Hardened adversarial suite: 22/22 PASS, exit 0, runtime 9.143 s.
- Added coverage includes explicit Git binary vs poisoned PATH/PATHEXT, relative Git binary rejection, independent Git object OID recomputation, tag-as-blob confusion, raw recursive tree parsing, unsafe empty directory, NFKC separator alias, symlink/junction rejection, and promisor whole-gitdir no-write snapshot.

## Real repository behavior
- Accepted main object store: `C:\Users\milad\Desktop\q\_github_publish_iran_legal\.git`.
- Independent bare clone: `C:\Users\milad\AppData\Local\IranLegalProject\hermetic-evidence\a650-bare.git`.
- Exact accepted commit verified: `a650f21b5c2b3efcf633147db6afa726c5074073`.
- Git tree: `97471e3d58615c897b814f3cc46e6278c97fae98`.
- Canonical file count: 317; directory count: 51.
- Recursive structure SHA-256: `acfb1b491aa2adc8741bcd16bb32f02fd92dd4c493c07fd1c95c3416756abf0c`.
- Canonical output SHA-256 on accepted-main store: `5d3bceba69327d9de9ba9818a7611cacf3c7fc3fd2abd7835b86a92a2f062edc`.
- Canonical output SHA-256 on independent bare store: `5d3bceba69327d9de9ba9818a7611cacf3c7fc3fd2abd7835b86a92a2f062edc`; parity TRUE.
- Main git-dir snapshot before/after: `021c82a5958df6b0fb3a5e7e251d917dd93d38e80bbbefca0afabeb80a778ab1` / identical.
- Bare git-dir snapshot before/after: `16006f55d40d7e50393de7a42b864b3d2926624a6927c57cf15d1840065563a6` / identical.
- CLI invocation against accepted-main store with explicit `--git-bin`: exit 0.

## Scope / hygiene
- Pre-freeze `git status --short`: only `?? governance/` and `?? evidence/hermetic-candidate-verification-001/`.
- `git diff --check`: exit 0.
- Protected path diff for `accepted workspace README.md .gitattributes .gitignore`: zero; exit 0.
- `gitleaks`: NOT RUN because executable is unavailable in PATH; no PASS claim is made for gitleaks.
- Fallback high-confidence secret-pattern scan over verifier, tests and Stage contract: 0 hits.
- Production-source guard confirms no `ls-tree`, ambient `shutil.which`, mutating Git commands, filters/textconv, or direct filesystem write primitives.

## Pre-freeze disposition
All required local pre-freeze behavioral checks currently pass. This document does not freeze or approve a candidate. Freeze requires a commit containing only the allowed Stage files, post-commit exact-candidate verification, remote branch identity, and one independent read-only final review.
