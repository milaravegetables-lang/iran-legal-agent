# Question compiler and workflow router

`OWNERS: COMP-QUESTION-COMPILER, COMP-WORKFLOW-ROUTER`

Compile the user's request into atomic legal, procedural, evidentiary, expert, calculation and enforcement questions. Preserve parent-child links, owner, materiality and unresolved unknowns. Internal fan-out is capped by the performance manifest; exceeding it blocks silent expansion.

Select workflows from `manifests/workflow-registry.json`. The registry has 33 inherited architecture workflows, `WF-POLICE-STATEMENT-FIRST-CONTACT-001`, and 14 operational workflows with distinct completion contracts. Do not create ad-hoc workflows during a case. A need covered by an existing parameterized workflow is mapped and logged, not duplicated.

For each selected workflow derive a case-scoped gate set and edge set. Unknown workflow, owner gap, missing required gate/edge or budget exhaustion is fail-closed. Parallel workflows may share verified source snapshots but may not share case evidence across isolation keys.
