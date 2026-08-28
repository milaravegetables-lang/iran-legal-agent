# Diagnostics, observability and performance

`OWNER: COMP-DIAGNOSTICS`

Every run logs run/case/matter/workflow/question/route/gate/edge/source/citator/retrieval/expert/calculation/blocker/invalidation/handoff/recovery/final-status identifiers. Logs minimize sensitive data and use hashes/references where possible.

Component failures have explicit error codes, owner, timeout, retry count and degraded behavior. Only one bounded recovery is allowed. A reproducible failure creates an Incident and Regression; runtime references are not silently edited.

Budgets are internal architecture controls, not product token or platform limits. Exceeding fan-out, concurrent workflow/domain, retrieval, snapshot, document or timeout budgets yields partial/degraded/blocked output with a stop reason.
