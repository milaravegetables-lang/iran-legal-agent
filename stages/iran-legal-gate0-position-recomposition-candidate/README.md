# Iran Legal Workflow Routing Candidate

**Stage:** `IRAN-LEGAL-WORKFLOW-ROUTING-COMPLETENESS-001`
**Frozen input baseline:** `iran-legal-reconciled-candidate-cs1` (`b65c87607ce556ed7b39b24eec25797c5abf329aaaeb67905d172968d2335e3b`)
**Execution baseline:** FULL Iran Legal Agent Runtime **v0.3.0-rc2** (preserved byte-identical)

This isolated candidate adds a deterministic routing layer over the exact 48
workflow registry records. It does not create workflows, rename IDs, or modify
the frozen 58-tool surface. Automatic selection never uses the baseline keyword
matcher; validated IDs are submitted to `select_workflows` as explicit requests.

## Routing

```
reconciliation/src/iran_legal_reconciliation/routing/
  features.py    structured intake + supplemental bilingual lexicon
  overlay.py     48/48 routing dispositions (AUTO / EXPLICIT_ONLY / NOT_AUTO / DISABLED)
  index.py       join overlay with the frozen registry + CS1 source-support classes
  policy.py      eligibility, domain isolation, specificity ranking, explicit validation
  router.py      audited routing path (run_id + policy version + registry hash)
reconciliation/routing-index.json
```

---

# Iran Legal Reconciled Candidate (preserved CS1 layer)

**Stage:** `IRAN-LEGAL-BASELINE-RECONCILIATION-001`
**Corrective successor:** `IRAN-LEGAL-BASELINE-RECONCILIATION-001-CS1`
**Strategy:** B — incremental reconciliation
**Execution baseline:** FULL Iran Legal Agent Runtime **v0.3.0-rc2** (preserved byte-identical)

This candidate is an isolated reconciliation of two previously separate layers:

1. the **FULL v0.3.0-rc2 runtime** — 58 guarded tool contracts, 48-workflow protected
   registry, 38 source-adapter records, SQLite case store, Model Provider,
   Orchestrator, source freshness, Citator, and the existing validation suite;
2. the **current Cursor-native rc2 legal layer** — Project Instructions
   v2.0.0-rc2, the 20-source manifest, the Cursor Skill, the Cursor subagent,
   and the validated Controlled Legal Inference contract.

The small `runtime/engine` prototype in the Cursor workspace is **not** the
execution baseline. It remains only a historical prototype and defect source.

## Layout

```
runtime/                     FULL v0.3.0-rc2 baseline — 256 files, byte-identical, unmodified
reconciliation/
  src/iran_legal_reconciliation/
    binding.py               PI + 20-source hash binding verifier
    consequentiality.py      server-side consequentiality policy (caller cannot weaken)
    calibration.py           server-side qualitative confidence calibration
    controlled_inference.py  inference preconditions; reachable only via the governed path
    governed_inference.py    proposal → policy → audited execution → audit → run_id
    governed_tree.py         the governed file-count/hash rule used by the manifest
    runtime_entry.py         Cursor Agent → full runtime JSON boundary
  tests/                     off-nominal, corrective, behavioural, binding/preservation suites
  binding/                   generated binding evidence
  build_evidence.py          deterministic evidence generator
  workflow-classification.json
  preservation-record.json
RECONCILIATION-MANIFEST.json
```

## What was added, and why only this

The full runtime already provides stronger mechanisms than the prototype for
case isolation, evidence provenance, dependency edges, pre-draft gating, Citator
state, persistence, and expert-overreach detection. The only material gap was an
explicit material-inference contract with a counter-hypothesis requirement and
calibrated confidence, so that is the only thing transplanted.

The transplant is a **validator**, not a new tool: it resolves every evidence
reference against the real case-scoped SQLite repository, refuses cross-case or
nonexistent references, requires a counter-hypothesis for consequential
inference, and never promotes an inference to `FACT`. The frozen 58-tool
contract surface is unchanged.

## CS1 corrections

The first reconciliation attempt failed independent review. CS1 closes those
defects and changes nothing else:

- **Consequentiality is a runtime decision.** A caller-supplied `consequential`
  value is a hint that can escalate but never de-escalate. Structural case state
  outranks wording, legal-effect categories are matched in English and Persian,
  and anything the policy cannot positively exclude is treated as consequential.
- **Confidence is runtime-calibrated.** `confidence` from the caller becomes
  `requested_confidence` and is never authoritative; it can only lower the
  result. The ceiling is computed from persisted case state — verified support
  count, disqualified records, declared missing evidence, unresolved
  contradictions, current-law verification, and counter-hypothesis strength.
  Calibration is qualitative (`HIGH`/`MEDIUM`/`LOW`) with auditable reasons; no
  quantitative confidence model is claimed because none is implemented.
- **Every inference assessment is governed and audited.** Assessment runs
  proposal → policy → audited execution → audit event → result, returns a
  `run_id`, and writes an audit event for success, denial, and controlled
  failure. The gate requires an execution token that only the orchestrator can
  mint, so the entrypoint cannot reach it directly. Audit details carry hashes
  and decision codes only — never document text or reasoning.
- **The Cursor Agent contract is internally consistent.** The obsolete
  prototype-era "no 58 tools" claim was removed; registry availability is stated
  not to imply live authorization.
- **The manifest count rule is explicit and self-consistent.** See
  `governed_tree.py`; the manifest self-excludes so its declared hash and count
  converge, and `build_manifest.py` re-verifies after writing.

Two previously vacuous tests were rebuilt as differentials in
`tests/test_behavioral_domain_and_injection.py`: each proves an absence next to
a demonstrated presence, so it cannot pass against a stub.

## Verification

```bash
# baseline suite (155 tests)
cd runtime
PYTHONPATH="src;chatgpt_bridge/src" python -m unittest discover -s tests -t .

# reconciliation suites
cd ..
python -m unittest discover -s reconciliation/tests -t .

# regenerate evidence
python reconciliation/build_evidence.py <cursor-workspace-root>
```

## Boundaries

- No adapter is live (`live_adapter_count: 0`). An adapter record is not
  authorization and not live acceptance.
- No external action, filing, court contact, or evidence alteration is reachable.
- Model Provider defaults to `none`; model availability is not authorization.
- Actual-model, official-source live access, and human legal acceptance remain
  **Pending**, exactly as the baseline declares.
- Project Instructions, the 20 project sources, the source manifest, the workflow
  evidence map, and the historical governance artifacts are read-only inputs and
  were not modified.
