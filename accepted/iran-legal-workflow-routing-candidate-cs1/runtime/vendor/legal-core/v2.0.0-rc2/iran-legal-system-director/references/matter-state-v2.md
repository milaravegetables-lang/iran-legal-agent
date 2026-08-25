# Matter graph and state/persistence contract

`OWNER: COMP-MATTER-GRAPH`

The graph connects Case → Matter → Question/Workflow → Fact/Evidence/Document → Authority/Procedure/Expert → Draft/Human Review. Every node has an identifier, case scope, owner and status. A material upstream change invalidates affected descendants and marks the draft `Stale` until targeted and full revalidation pass.

Standalone Skill state exists only in the current invocation unless the host provides storage. Project state may use current Project chats/sources as context, but this package does not claim durable cross-chat memory or authoritative database semantics. Summaries are not proof that a gate, source or attachment is loaded. If state cannot be re-established, set `STATE-INTEGRITY: Unverified`.

Cross-chat persistence is `Pending`; the runtime must ask for or reconstruct the minimum case-scoped record rather than assume memory.
