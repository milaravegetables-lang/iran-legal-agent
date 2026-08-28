# ChatGPT-Orchestrated Iran Legal Review Contract

## Authority split
- ChatGPT is the reasoning engine and writes the legal analysis.
- The local Director is deterministic control-plane only. It MUST NOT call an AI model/provider.
- Project Sources and Skill remain authoritative for their declared playbook/governance scope; current-law claims remain subject to Live/official-source status.

## Mandatory protocol for every Iranian-law case
1. Send the full case text to `case_review_plan`.
2. Screen all 80 Coverage IDs: `APPLICABLE`, `UNCERTAIN`, or `NOT_APPLICABLE`, each with a reason.
3. For every APPLICABLE/UNCERTAIN Coverage ID complete all ten matrix fields: facts, elements, evidence, burden, procedure, jurisdiction, remedies, defenses, currentness, source_gaps.
4. Screen all 48 Workflow IDs with a disposition and reason.
5. Call `source_packet` for all APPLICABLE/UNCERTAIN coverage and APPLICABLE workflows.
6. Read every returned existing source file and record exact SHA-256 in `source_usage`.
7. Address all 40 universal lenses. Silence is prohibited; use `PENDING` or `NOT_APPLICABLE` explicitly.
8. Fill all mandatory final fields including strongest position, strongest counter-position, blocker and next safe step.
9. Submit the structured analysis to `analysis_validate`.
10. Only when `complete=true` may ChatGPT compose the user-facing final legal answer.

## Failure semantics
- Any missing Coverage ID, Workflow ID, universal lens, applicable-domain matrix field, required source hash, counter-position, currentness/source-gap statement, blocker or next step makes the analysis incomplete.
- An unavailable/uncertain source never means the law is absent. Mark the proposition Pending/Blocked as appropriate.
- A model response is never accepted merely because it is fluent or because a subprocess exits successfully.

## Final answer requirements
The final answer must preserve fact/allegation/inference separation, identify the strongest position and strongest counter-position, expose unresolved source/currentness gaps, distinguish civil/criminal/administrative/special routes, and state one highest-priority blocker before the next safe step.