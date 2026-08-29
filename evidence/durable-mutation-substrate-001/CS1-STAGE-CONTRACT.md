# CS1 Stage Contract — IRAN-LEGAL-DURABLE-MUTATION-SUBSTRATE-001

Mode: Apply
Attempt: Corrective Successor 1 (final permitted attempt)
Parent / Original candidate: `551dd017bb19653f0148bd96570457208fa7e84b`
Original baseline: `23cbbf576dc21be4ce492b2994049d5488d5ef3e`
Maturity target: T2 → T3
Complexity: High

## One blocker
`DURABLE_MUTATION_SUBSTRATE_ORIGINAL_REVIEW_FAIL`

## Authorized corrective scope
Close only the material Original-review defects and directly related replay/path-integrity defects:
- strict journal directory durability before effect materialization;
- concurrent same-transaction journal safety and monotonic state transitions;
- Windows reparse/junction TOCTOU resistance for journal/destination parents;
- receipt anti-downgrade binding;
- configured root path+filesystem identity binding, including live root replacement;
- destination exclusion from control/source roots;
- Windows drive-relative path escape rejection.

No Matter/Proceeding production code, no legal feature, no private case data, no model/provider/network runtime dependency.