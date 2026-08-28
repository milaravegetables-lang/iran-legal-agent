# STAGE CONTRACT — IRAN-LEGAL-RAW-BYTE-SOURCE-EVIDENCE-001-CS1

Mode: Apply
Attempt: Corrective Successor
Parent candidate: `ea55549dfdb1d79bc288e89fab6643d23f7a803f`
Accepted baseline before family: `bc9c5052e209124c127a462abcb0d64d230e741a`

## One blocker
Independent review found provenance aliasing: Project Source resolution used `Path(reference).name`, so pathful/fabricated references could resolve a trusted basename while creating a distinct claimed reference/token identity.

## Bounded corrective objective
- Project Source references must be exact canonical basenames; `/`, `\\`, `.`, `..`, absolute/pathful aliases are rejected.
- Legal Core references must be exact canonical POSIX `references/...` paths with no `.`/`..`, backslash, repeated/normalized aliasing, or root escape.
- Snapshot/span identity uses only the validated canonical reference returned by the resolver.
- Preserve all Original raw-byte/span/tamper/currentness guarantees.

## Scope
Allowed: `source_evidence.py`, focused source-evidence tests, CS1 evidence.
Prohibited: `case_director.py` behavior expansion, exhausted Semantic family, Protected Legal Core, registries, Project Sources, network/model/deploy changes.

## Acceptance
- Add regressions for fabricated project path alias, slash/backslash alias, `.`/`..`, legal-core normalized alias and traversal.
- Existing 80/80 suite remains green plus new regressions.
- Five consecutive full-suite replays and runner E2E pass.
- Protected diff remains zero; compile/diff/security scans pass.
- One independent read-only reviewer PASSes exact CS1 commit.

Stop: any material CS1 review defect ends this Stage family; no third attempt.
