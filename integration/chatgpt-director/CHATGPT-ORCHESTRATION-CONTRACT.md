# ChatGPT Orchestration Contract

## Authority split
- ChatGPT is the user-facing reasoning engine and writes the legal analysis.
- The local Director is deterministic control-plane and user-authorized private case-archive controller; it does not call an AI model/provider or the network.
- Private case records, snapshots, retrieval logs and evidence stay outside Git under `%LOCALAPPDATA%\IranLegalProject\cases` by default.
- Project Sources and the protected Iran Legal Skill remain authoritative only for their declared playbook/governance scope; current-law claims require separate official/current evidence.

## Mandatory protocol for every Iranian-law case
1. Search the private case archive before asking the user to repeat known case history.
2. Build `case_review_plan`; before it is emitted the Director captures every INBOX file into a stable immutable content-addressed snapshot and observes that snapshot.
3. Never classify INBOX evidence from a filename. `_`-prefixed names have no exemption.
4. For each text-complete snapshot call `archive_retrieve_snapshot_text` with the exact case text, Plan hash and snapshot ID.
5. Use only the returned Plan-bound retrieval and content-bound assessment keys. Review every returned unit; unit coverage is 100% of snapshot characters.
6. Each unit assessment must echo exact Plan hash, retrieval ID, unit ID, unit SHA-256 and start/end range; missing, extra, forged or replayed units fail validation.
7. File-level `RELEVANT` / `NOT_RELEVANT` / `UNRESOLVED` must agree with all unit dispositions. Any unresolved unit blocks final analysis.
8. Binary/PDF snapshot observation alone is never content completion; specialized document audit is required.
9. For every relevant archived case read `CASE.json` and deterministic `CASE.md` and bind their exact hashes from the Plan.
10. Screen all 80 Coverage IDs; for every APPLICABLE/UNCERTAIN record complete all ten matrix fields.
11. Screen all 48 Workflow IDs; no workflow may be omitted.
12. Build party, proceeding, claim, defense, relationship, cross-proceeding and graph-edge registries.13. Treat every complaint, reciprocal complaint, civil/criminal/administrative/special/enforcement path as an independently traceable claim/proceeding direction; generic counter-position is not a reciprocal claim.
14. Every main claim and every required reciprocal claim must have its own claim-specific defense and role-correct parties.
15. Address all cross-proceeding dimensions, including contradiction, shared evidence, admissions/self-incrimination, duplicate/parallel risk, remedy conflict, jurisdiction, timeline, burden, enforcement, sequencing, decision effect and ADR interaction.
16. Call `source_packet` for every APPLICABLE/UNCERTAIN coverage/workflow selection; read every returned existing source and record its exact SHA-256.
17. Record required institutional source-family status honestly. Pending/missing/unverified adapters never become current-law evidence by declaration.
18. Address all 40 universal lenses and every mandatory final field.
19. Submit to `analysis_validate`; only `complete=true` permits a user-facing final legal conclusion.

## Local evidence failure semantics
- Live-file read receipts are forbidden authority.
- Source mutation rotates the snapshot and Plan; an old Plan becomes stale.
- Missing retrieval, retrieval from another Plan, replayed assessment keys, missing/extra units, unit hash/range mismatch, unresolved evidence, binary-only evidence without specialized audit, or stale CASE state makes analysis incomplete.
- INBOX originals are never deleted, renamed or overwritten without explicit owner authority.
- Case data, snapshots, retrievals, observations and copied evidence are never committed or pushed.

## Source and final-answer rules
- An unavailable source never means the law is absent.
- Current-law claims must expose unresolved source/currentness gaps.
- A fluent answer, subprocess exit 0, model assertion or self-declared completeness never overrides deterministic validation.
- The final answer must preserve fact/allegation/inference separation; identify each proceeding and claim direction; give strongest position and counter-position; state defenses; expose cross-proceeding risks; distinguish available procedural routes; and identify exactly one highest-priority blocker before the next safe step.