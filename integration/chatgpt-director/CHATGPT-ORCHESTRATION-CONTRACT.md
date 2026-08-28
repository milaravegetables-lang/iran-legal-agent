# ChatGPT-Orchestrated Iran Legal Review Contract

## Authority split
- ChatGPT is the reasoning engine and writes the legal analysis.
- The local Director is deterministic control-plane only. It does not call an AI model/provider or the network.
- Project Sources and the protected Iran Legal Skill remain authoritative for their declared playbook/governance scope; current-law claims remain subject to official/Live status.

## Mandatory protocol for every Iranian-law case
1. Send the complete case text to `case_review_plan`.
2. Screen all 80 Coverage IDs with `APPLICABLE`, `UNCERTAIN`, or `NOT_APPLICABLE`, each with a reason.
3. For every APPLICABLE/UNCERTAIN Coverage ID complete all ten matrix fields: facts, elements, evidence, burden, procedure, jurisdiction, remedies, defenses, currentness, source_gaps.
4. Screen all 48 Workflow IDs; no workflow may be silently omitted.
5. Build `party_registry`, `proceeding_registry`, `claim_registry`, `defense_registry`, `case_relationships`, `cross_proceeding_matrix`, and `proceeding_graph_edges` when more than one proceeding exists.
6. Treat every complaint, counter-complaint, civil claim, criminal complaint, administrative/special path, enforcement path, and parallel claim as an independently traceable claim/proceeding relation. A generic counter-position never substitutes for a reciprocal claim.
7. If the case contains a reciprocal signal, `ABSENT` is invalid. `PRESENT` or signal-backed `UNCERTAIN` requires at least one reciprocal claim placeholder, role reversal against a main claim, and a defense to that reciprocal claim.
8. Every main claim requires a claim-specific defense. Every reciprocal claim that is required requires its own claim-specific defense.
9. Address all cross-proceeding dimensions: contradictions, shared evidence, admissions/self-incrimination, duplicate/parallel proceeding risk, remedy conflicts, jurisdiction interaction, timeline interaction, burden/standard interaction, enforcement interaction, sequencing dependency, decision-effect interaction, and settlement/ADR interaction.
10. Call `source_packet` for all APPLICABLE/UNCERTAIN coverage and selected workflows; read every returned existing source file and record exact SHA-256 in `source_usage`.
11. For every required institutional source family, record `source_family_usage`. Pending or missing adapters stay Pending/Missing/Unverified and never become current-law evidence by declaration.
12. Address all 40 universal lenses. Silence is prohibited; Core Lens records cannot be marked `NOT_APPLICABLE`.
13. Fill every mandatory final field, including main and reciprocal claim summaries, defenses to each direction, cross-proceeding risks, claim/proceeding map, and source-family status.
14. Submit the structured analysis to `analysis_validate`.
15. Only when `complete=true` may ChatGPT compose the user-facing final legal answer.

## Source-family rules
- Existing adapter records may be mapped while implementation/live validation remains Pending.
- Missing-adapter families are explicit blockers or limitations for dependent current-law claims.
- The National Judicial Decisions surface is the current mapped family for judicial decisions, Supreme Court unification/insistence decisions, and advisory opinions; this avoids redundant adapter proliferation while live validation remains Pending.
- Ministry of Health, Armed Forces Judicial Organization, Tazirat, and general FARAJA source families are tracked explicitly when relevant. Missing or unverified identity is reported, never silently substituted by another institution.

## Failure semantics
- Missing Coverage, Workflow, graph node, claim, defense, source hash, source-family state, cross-proceeding dimension, reciprocal direction, currentness statement, blocker, or next step makes analysis incomplete.
- A reciprocal signal cannot be neutralized by relabeling the matter as a generic counter-position.
- An unavailable/uncertain source never means the law is absent.
- A fluent answer, subprocess exit 0, or self-declared completeness never overrides deterministic validation.

## Final answer requirements
The user-facing answer preserves fact/allegation/inference separation; identifies each proceeding and claim direction; gives strongest position and strongest counter-position; states defenses to the main and reciprocal claims; exposes cross-proceeding contradictions, evidence reuse and procedural interactions; exposes unresolved official-source/currentness gaps; distinguishes civil/criminal/administrative/special/enforcement routes; and states exactly one highest-priority blocker before the next safe step.