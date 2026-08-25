# Iran Legal Agent

Curated repository for the accepted Iran Legal Agent workspace and runtime baseline.

## Accepted foundation
- Routing CS1: `2fc1662d928c5d248025ea409a9e135da8251b2556808188f625bd5f0d43cd13` (287 governed files)
- Runtime subtree: `8d0c9a17a8e67eb4d4d868d2237be0456670b031a68489048323f73f92da14fc` (256 governed files)
- Routing policy: `1.1.0`
- Active agent SHA-256: `120a83c521191e6c13613782595dc5e655b55ac6c31a094bda2177dc981d1b3f`

## Repository layout
- `workspace/` — active Cursor agent, project skill, 20 legal Project Sources, Project Instructions, source/workflow manifests.
- `accepted/iran-legal-workflow-routing-candidate-cs1/` — exact accepted Routing CS1 candidate.
- `evidence/routing-cs1/CANDIDATE-FREEZE.json` — accepted freeze evidence.

## Intentionally excluded
Historical/failed candidates, incident and scratch directories, old delivery archives, workspace prototype runtime engine, private runtime data, caches, databases, and Freebuff-local configuration are not published here.

The agent file intentionally preserves the accepted local runtime binding. A clone to a different filesystem path requires a separately reviewed binding/promotion change; do not silently rewrite the accepted agent.
