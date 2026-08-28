# Stage Contract — IRAN-LEGAL-LOCAL-AGENT-DESKTOP-COMMANDER-001

Attempt: Original
Mode: Apply
Repository: milaravegetables-lang/iran-legal-agent
Exact accepted parent: 51ec4e84203d943d3a5027433e3712a87ad6a7d0
Parent status: Gate0 Position CS1 independently reviewed PASS/frozen; remote branch exact SHA.
Owner authority: explicit request to finish the local Iran Legal Agent and Desktop Commander integration.

## One blocker
The reviewed legal runtime has no stable, hash-bound Desktop Commander entrypoint. The Cursor agent still points at an older Routing candidate path, so ordinary ChatGPT/DC invocation cannot reliably target the reviewed Position-capable runtime.

## Objective / invariant
Create one stable local execution contract for ChatGPT/Desktop Commander that invokes only the existing bounded runtime entrypoint, verifies exact Git/baseline identity before execution, uses an isolated persistent data root, and fails closed on identity/configuration drift. No legal reasoning, Source, workflow, schema, model, adapter, network, filing, payment, signing, contact or evidence semantics may be added by this Stage.

## In scope
- Source-controlled Desktop Commander launcher and routing contract/docs.
- Retarget the existing Cursor legal-agent integration away from the stale Routing candidate to the stable launcher contract.
- Dedicated local Python environment for the runtime dependency declared by runtime/pyproject.toml.
- Stable local deployment worktree under AppData/Local/IranLegalProject and external binding record to the exact frozen commit.
- E2E operations: identity/verify/binding plus bounded case lifecycle/routing smoke in isolated test data.

## Prohibited
- No change to project-sources 00–19, standalone legal-core Skill bytes, workflow registry, schemas, runtime guarded tools, Position Kernel semantics, source adapters, model provider behavior, MCP external publishing, HTTPS exposure, live filing, credentials, accounts or external actions.
- No dependency on unrelated Hermes/Cursor Python environments in the final launcher.
- No dynamic branch-tip trust; exact deployment commit must match external binding metadata.

## NFR / acceptance
- Entrypoint startup <= 10s locally for verify/binding smoke; evidence measured, not assumed.
- Exact Git commit + candidate manifest/baseline hash binding before any requested runtime operation.
- Invalid/missing binding, wrong commit, wrong manifest, malformed JSON or unsupported operation fails closed and returns machine-readable JSON.
- Dedicated venv satisfies runtime declared Python >=3.11 and pydantic >=2.10,<3.
- Existing legal runtime tests relevant to binding/entrypoint remain passing; no runtime subtree semantic drift except integration-facing Cursor agent text if required.
- E2E through stable AppData path succeeds for verify and binding_check; bounded case smoke uses disposable isolated test data and leaves no production-case mutation.
- Exactly one independent read-only final reviewer on exact candidate + deployment evidence.

## Rollback / stop
Rollback by deleting the stable worktree/binding/venv and leaving main at its prior SHA; source rollback by normal Git revert/reset of the unpromoted branch. Stop on identity bypass, new external capability, runtime/source semantic drift, required test failure, unsafe permissions, or material reviewer defect. Original allows at most one Corrective Successor.

## Release/promotion
If all checks and the independent reviewer PASS, push the exact reviewed commit to main by fast-forward only and keep the AppData stable worktree pinned to that exact commit. No post-review byte changes.
