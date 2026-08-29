# STAGE CONTRACT — IRAN-LEGAL-PROJECT-STRUCTURE-ARCHIVE-COMPAT-001

Mode: Apply
Attempt: Corrective Successor 1 (final allowed attempt)
Failed Original: `459190f9d29b9b9bed3d59fa522fad4f41d4d1dd`
Original parent: `b7f10b3c07d41da681cf4d6c310d76c7bbf6f803`
Branch: `stage/project-structure-archive-compat-001-cs1`

## Single blocker
The Original failed independent review on privacy/path-safety defects: tracked fixture metadata was too realistic; legacy write protection could fail open; source paths lacked strict vault containment; case discovery could follow reparse points; snapshot selection was not authenticated before observation.

## Corrective construction
CS1 is developed against the failed Original for diagnosis, but the final candidate will be squashed onto the Original parent so the privacy-defective commit is not an ancestor of the accepted branch.
The failed remote branch is removed before CS1 publication; local failed-candidate evidence remains available for audit.

## Scope
- Keep all legacy IDs read-only regardless of embedded schema version.
- Require legacy source files to resolve inside canonical INBOX and reject reparse-path escapes.
- Reject case-ID directories implemented as symlink/junction/reparse points.
- Authenticate snapshot bytes, size and hash before observation/retrieval.
- Reject snapshot paths that escape the snapshot store through reparse points.
- Replace all Stage-owned realistic fixture identities/metadata with synthetic fixtures only.

## Prohibitions
- No Protected Legal Core mutation.
- No Project Source/legal-law content mutation.
- No private case data, real party names, real case numbers, court identifiers, or absolute user-profile paths in tracked Stage files.
- No Criminal Enforcement mutation.
- No destructive migration of private legacy records.
- No third attempt after CS1.

## Invariants
- Existing private CASE.json/CASE.md/document bytes are not rewritten by this Stage.
- Legacy IDs are readable/searchable/verifiable but never writable without a separate migration Stage.
- Reparse points cannot widen Case Vault, INBOX, document, or snapshot trust boundaries.
- Snapshot observations/retrievals bind to authenticated bytes matching the recorded SHA-256.
- New-format archive behavior and accepted Semantic/Civil behavior remain regression-safe.

## Acceptance
- Security-focused CS1 tests cover each independent-review defect.
- Full Director suite passes five consecutive runs on the final tree and five on the exact candidate.
- Real private-vault E3 passes without logging private identifiers or content into Git.
- Stage privacy scan finds no Stage-introduced real identities/absolute user paths.
- Exact candidate has no Protected Legal Core, Project Source, or private-case tracked diff.
- Independent read-only review of the exact candidate returns PASS.

## Rollback / stop
Rollback is deletion of the CS1 branch/worktree and restoration to the Original parent; private data is not part of Git rollback. Stop on any hash mismatch, privacy leak, reparse escape, regression, or reviewer FAIL.
