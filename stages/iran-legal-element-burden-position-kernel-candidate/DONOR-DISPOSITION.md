# Donor Disposition — Formal Reasoning CS1

## Donor identity and boundary
- Donor candidate: `a7c6daeff352b16a9862d065e6c9bc0fa38e295c25a99844be9ed49f682ca51a` / 305 governed files.
- Donor family status: failed/closed for promotion; read-only evidence donor only.
- No donor file is copied wholesale into the active candidate.
- Accepted execution baseline remains Routing CS1, not the donor.

## File-level disposition
| Donor artifact | SHA-256 | Disposition |
|---|---|---|
| `formal_reasoning/state.py` | `08bb8c91b82b1f6a8ad9f1cb6631175c4133369145961f894599116e45f479d4` | Concepts re-expressed with narrower `SUPPORTED/DISPUTED/MISSING/BLOCKED` vocabulary; no file transplant. |
| `formal_reasoning/contracts.py` | `433382ba6b9ca2f89e88c914e7585d5c1c48d744479e55957fc5f6671505696d` | Minimal request/element/position contracts re-authored; caller-computed state explicitly rejected. |
| `formal_reasoning/engine.py` | `6d5e83136f2075a3303d6794eb8da6fe81f5a2a8b18dfad8e7ba98da3e07f112` | Code rejected as transplant; only bounded element/burden/counterposition ideas retained. |
| `formal_reasoning/provenance.py` | `6d1feede5c1e3bf0722321916e216f2eb253c46e256376be7b1dc93c24a926a0` | Not transplanted; accepted runtime records/Citator state remain provenance authority. |
| `formal_reasoning/schema.py` | `bf71980d6a8a930b8f92368b63ae9324f65f3ed51d1e56aa840273d01c313ec2` | Not transplanted; no migration and no new runtime record/tool type. |
| `formal_reasoning/__init__.py` | `27d759429c5bea7b2de62d8e287258b42340fad80283bebccc4aea29cf07135d` | Not transplanted. |

## Fixture disposition
Donor scenarios were treated as read-only failure-analysis ideas. The candidate re-authors only the bounded invariants needed for this Stage as focused tests; donor fixture files are not copied into the candidate.
