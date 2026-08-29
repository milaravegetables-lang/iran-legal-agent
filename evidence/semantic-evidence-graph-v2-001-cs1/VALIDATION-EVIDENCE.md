# VALIDATION EVIDENCE — SEMANTIC-EVIDENCE-GRAPH-V2-001-CS1

Mode: Apply
Attempt: Corrective Successor
Baseline: `0f52889a8941a7b4be8448c1f671de096d4e306a`
Reviewer defect addressed: internally-consistent malformed Element/Fact/Evidence/Authority IDs could previously pass.

## Identity gate implemented
- Canonical namespaces: `S2-EL-*`, `S2-FT-*`, `S2-EV-*`, `S2-AU-*`.
- IDs are bounded, printable ASCII, NFKC-stable, whitespace-free, namespace-correct strings.
- Semantic registry keys and every semantic reference list are namespace validated.
- Exact and representation-normalized collisions fail closed.
- Edge relation endpoint types/IDs are canonicality checked.
- Claim references remain exact-bound to the existing `claim_registry`; no fuzzy normalization is introduced.
## Focused/adversarial evidence
- Final focused CS1 mutation suite: `13/13 PASS`.
- Internally-consistent fake semantic ID: REJECTED.
- Leading/trailing whitespace, control form, lowercase/noncanonical, full-width Unicode, wrong separator, empty suffix, overlength: REJECTED.
- Object/list/int/bool/null reference type confusion: REJECTED.
- Cross-namespace substitution: REJECTED.
- Duplicate semantic references: REJECTED.
- Exact cross-registry collision: REJECTED.
- Unicode/normalization representation collision: REJECTED.
- Wrong edge endpoint type and control-character endpoint ID: REJECTED.
- Empty ID and canonical-but-unregistered reference: REJECTED.
- Claim-ID whitespace variant does not alias the canonical claim registry.

## Regression / runner evidence
- Full Director suite after final test additions: `118/118 PASS`.
- Five consecutive final full-suite replays: `FINAL_RUN1..FINAL_RUN5=PASS`.
- Real `run-director.ps1` E2E: `SEMANTIC_V2_CS1_RUNNER_E2E_PASS=True`.
- E2E positive: PASS.
- E2E internally-consistent fake ID / cross-namespace / Unicode representation collision / duplicate ID: REJECTED.
- Existing forged Source Handle span: REJECTED.
- Existing cross-claim reuse bypass: REJECTED.
- Existing explicit `UNSUPPORTED` path: PASS.

## Integrity / scope evidence
- Compile: PASS.
- `git diff --check`: PASS.
- Protected Legal Core / Project Sources / canonical Workflow Registry diff: `0`.
- Private case data tracked by CS1 diff: `0`.
- Secret-pattern hits in CS1 files: `0`.
- Runtime model/provider/network dependency hits in `semantic_graph_v2.py`: `0`.
- `gitleaks`: UNAVAILABLE; no PASS is claimed for gitleaks.
- No deployment or live official-law/currentness acceptance is claimed in this Stage.

Independent review gate: PENDING until exact CS1 candidate commit/tree is frozen and reviewed read-only.
