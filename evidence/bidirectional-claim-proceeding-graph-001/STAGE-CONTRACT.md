# Stage Contract — IRAN-LEGAL-BIDIRECTIONAL-CLAIM-PROCEEDING-GRAPH-001

Attempt: Original
Mode: Apply
Repository: milaravegetables-lang/iran-legal-agent
Accepted parent: `dc8fea0e1881b315f9d7f6ca36ab184fdd44c3b2`
Accepted parent tree: `38523beb2f1057f2de1d3f00efbdd788674480fa`
Branch: `stage/bidirectional-claim-proceeding-graph-001`
Worktree: `C:\Users\milad\Desktop\q\iran-legal-bidirectional-claims-001`
Owner authority: user explicitly requested all confirmed shortcomings be added, Skill Authoring Director be used, and the hard bilateral cases be retested.

## One blocker
The accepted Director can return `complete=true` when a case expressly contains a reciprocal complaint but ChatGPT omits that reciprocal complaint as an independently traceable claim/proceeding and supplies only a generic counter-position.

## Authoring discipline
The mother `skill-authoring-director` was used as the Improve/review discipline. Canonical selected `SKILL.md` SHA-256: `5B7C4B824D998A0BEAA47C262BBED236BDE8A78E9B34109DEAE28D19137CED7E`.
A pre-implementation external Design Record was created at `C:\Users\milad\AppData\Local\IranLegalProject\authoring\IRAN-LEGAL-BIDIRECTIONAL-CLAIM-PROCEEDING-GRAPH-001\DESIGN-RECORD.md`, SHA-256 `BDC04ECAF5BC99DCAC6ACA152C7B9D96A7E4F81B97F21FFA5F16E89A4EE0C960`. This repository mirror is written pre-freeze and does not rewrite that chronology.

## Selected architecture
A — preserve/repair the accepted ChatGPT-as-brain Director with a bounded orchestration extension. No Legal Core rewrite and no model/provider inside the Director.
Maturity target: T3 deterministic control-plane candidate; live official-law/human acceptance remains outside this Stage.
Complexity budget: one bounded graph helper, one source-family overlay, limited integration wiring/contract/test changes, zero Legal Core/Project Source/Position/runtime semantic changes, zero new network/model dependency.

## Invariants
- ChatGPT ordinary chat remains the reasoning engine.
- Local Director is deterministic control-plane only: zero model/provider calls and zero network calls.
- Existing 80 Coverage / 48 Workflow / 40 Lens / ten-field matrix / exact source-hash enforcement is preserved.
- Reciprocal complaint/claim is an independent claim direction, never merely a generic counter-position.
- Party, proceeding, claim and defense registries are traceable and internally bound.
- Main and required reciprocal claims each have claim-specific defenses.
- Cross-proceeding contradictions, shared evidence, admissions/self-incrimination, duplicate/parallel proceeding, remedy, jurisdiction, timeline, burden, enforcement, sequencing, decision-effect and settlement interactions are explicit.
- Pending/missing/unverified institutional source families cannot be promoted to live/current authority by declaration.
- Protected Legal Core, Project Sources and accepted Position/runtime bytes remain unchanged.

## Scope
- `integration/chatgpt-director/case_graph.py`
- `integration/chatgpt-director/source-family-overlay.json`
- bounded edits to `case_director.py`, `CHATGPT-ORCHESTRATION-CONTRACT.md`, and focused tests
- Stage evidence only

## Prohibited
No mutation of protected Legal Core, 20 Project Sources, Position Kernel/runtime semantics, official-law corpus, external services, deployment/main before PASS, or AI provider/runtime dependency. No filing/sending/external action. No false `VERIFIED_LIVE` source-family state.

## Acceptance
- old reciprocal-omission reproducer fails with `RECIPROCAL_CLAIM_MISSING`;
- positive, paraphrased, negative and near-negative reciprocal cases behave correctly;
- role reversal and defenses to main/reciprocal claims are enforced;
- all cross-proceeding dimensions and graph edges are enforced;
- source-family missing/pending/unverified states are enforced;
- prior exhaustive controls remain effective;
- focused regressions PASS;
- all seven hard bilateral stress cases PASS and adversarial mutations FAIL as expected;
- PowerShell runner E2E PASS;
- Skill Authoring Director validation/integrity gates PASS at their claimed levels;
- protected differential = zero; static/security/hygiene gates PASS subject to explicitly unavailable tools;
- exact commit is hermetically verified, remote-bound, and independently reviewed.

## Rollback / stop
Rollback by abandoning branch/worktree or normal Git revert; never force-push. Stop on protected-surface drift, model/network introduction, false source-currentness, bypassable reciprocal graph, test failure, hermetic identity failure, or material reviewer defect. Original permits at most one Corrective Successor; no third attempt.

## Reviewer
Exactly one independent read-only final reviewer that did not author the mutation.