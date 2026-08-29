# CS1 Stage Contract — IRAN-LEGAL-PERSISTENCE-TRUST-ANCHOR-001

Mode: Apply
Attempt: Corrective Successor 1 (final permitted attempt)
Parent / Original candidate: `2b57b2c57b4de2483f348a309dcb04487998c6ea`
Reference persistence candidate: `b69b22a8f519b437d04cd1af278dc22f3084e290`
Maturity target: T2 → T3
Complexity: High

## One blocker
`PERSISTENCE_TRUST_ANCHOR_ORIGINAL_REVIEW_FAIL`

## Corrective scope
- Move anti-downgrade authority outside the Case root into a sibling trust control-plane.
- Bind the external anchor to a stable archive identity plus exact policy SHA.
- Preserve genuine pre-durable committed receipts through one-time allowlisting.
- Fail closed if case-local policy/journal/receipt markers are deleted after activation.
- Preserve Case Vault relocation while rejecting simultaneous live clones of one archive identity.
- Keep operation-level Windows control-root pinning from the Original candidate.

## Prohibitions
No Matter/Proceeding production code, legal feature, private case content, model/provider/network runtime dependency, deployment, or unrelated mutation.

Rollback: discard this isolated worktree/branch; accepted main remains unchanged.
Reviewer: independent read-only exact-diff reviewer with documented fallback chain.
Stop: substantive CS1 review FAIL exhausts this Stage family.