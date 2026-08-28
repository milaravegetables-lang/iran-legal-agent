# ADR-002: source freshness is an evidence gate, not an auto-update engine

Date: 2026-08-21  
Status: accepted for v0.3.0-rc1 staging

## Decision

Add a case-scoped, bounded source-freshness layer that records immutable source
observations, detects changed bytes, binds a watch to existing dependent case
records, and invalidates those records on change.  Do not add a model-exposed
refresh tool, a network poller, an embedded scheduler, automatic legal-effect
promotion, or automatic draft rewrite.

## Context

The runtime already had immutable snapshots and Citator gates, but no explicit
freshness window, source-change record, or automatic stale propagation from a
changed source rendition.  In legal work, silently keeping an old conclusion
after a source changes is unsafe; treating a newer page as automatically
effective is also unsafe.

## Consequences

Positive:

- a changed input becomes visible and auditable;
- old work is preserved with a stale state;
- current-law Citator output is more demanding than source retrieval alone;
- scheduler design cannot create an unbounded agent loop in the runtime.

Costs:

- `VALID_CURRENT` becomes unavailable until source qualification and a current
  watch exist;
- operators must maintain source-specific adapters and a review queue outside
  this release;
- a deployment needs an external bounded scheduler, monitoring, and ownership
  model before it can claim continuous operation.

## Rejected alternatives

1. **Automatic scrape and replace:** rejected because a diff cannot prove
   legal effect, scope, publication, or temporal application.
2. **Use one portal as the universal source of truth:** rejected because
   publication, consolidated text, judicial material, and history have
   different evidentiary roles.
3. **Allow the model to call refresh tools:** rejected because it expands
   authority, introduces prompt-driven loops, and confuses research with
   authorized source operations.
4. **Only warn instead of stale:** rejected because prior drafts could still
   be presented as current.
