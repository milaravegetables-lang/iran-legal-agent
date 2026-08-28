# STAGE CONTRACT — IRAN-LEGAL-CANONICAL-BYTE-INTEGRITY-001

Mode: Apply
Stage family: IRAN-LEGAL-CANONICAL-BYTE-INTEGRITY-001
Attempt: Original
Baseline commit: c23832d6d5077dad1c734ea38fa0ab3ee9987c8b
Target: Windows checkout byte identity for `stages/**`

## Single blocker
`stages/**` is not protected from Git text conversion, so a Windows checkout with `core.autocrlf=true` can change frozen candidate bytes and break SHA-bound registry identity without semantic text changes.

## Authority / scope
Authorized by owner request to repair the discovered deployment-integrity defects and test them without requiring manual user steps.
Allowed mutation: `.gitattributes` plus this Stage evidence only.
Prohibited: Legal Core semantics, workflow/coverage content, runtime behavior, Project Sources, archive data, provider/model behavior, deployment promotion before review.

## Invariants / acceptance
- Add an explicit byte-preservation rule for `stages/**`.
- Fresh Windows checkout of the exact candidate must be clean under ordinary Git status.
- Coverage/workflow registry working-tree bytes must equal Git blob bytes.
- Existing accepted/workspace/evidence protections remain unchanged.
- No protected legal content changes.

## Checks / rollback / stop
Checks: diff scope, fresh-checkout E2, selected + full stages blob parity, existing director regression, independent read-only review.
Rollback: revert the single Stage commit or redeploy baseline `c23832d...`.
Stop: any semantic diff under `stages/**`, any registry byte mismatch after fresh checkout, or reviewer FAIL.
Reviewer: one independent read-only coding agent on the frozen commit.