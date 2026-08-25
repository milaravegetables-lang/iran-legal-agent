"""Build the canonical 48-row routing index artifact."""

from __future__ import annotations

import json
import sys
from pathlib import Path

CANDIDATE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CANDIDATE_ROOT / "reconciliation" / "src"))

from iran_legal_reconciliation.governed_tree import sha256_file  # noqa: E402
from iran_legal_reconciliation.routing import ROUTING_POLICY_VERSION, ROUTING_STAGE  # noqa: E402
from iran_legal_reconciliation.routing.index import load_routing_index  # noqa: E402
from iran_legal_reconciliation.routing.overlay import overlay_counts  # noqa: E402

ROUTING_SRC = CANDIDATE_ROOT / "reconciliation" / "src" / "iran_legal_reconciliation" / "routing"
POLICY_FILES = (
    ROUTING_SRC / "__init__.py",
    ROUTING_SRC / "features.py",
    ROUTING_SRC / "policy.py",
    ROUTING_SRC / "overlay.py",
    ROUTING_SRC / "router.py",
    ROUTING_SRC / "index.py",
)


def _policy_sha256() -> str:
    import hashlib

    digest = hashlib.sha256()
    for path in POLICY_FILES:
        digest.update(path.name.encode("utf-8"))
        digest.update(b":")
        digest.update(sha256_file(path).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def main() -> int:
    index = load_routing_index()
    counts = index.counts()
    overlay_counts_check = overlay_counts()
    if counts != overlay_counts_check:
        raise SystemExit(f"count drift overlay={overlay_counts_check} index={counts}")
    if sum(counts.values()) != 48:
        raise SystemExit(f"disposition totals {counts} do not sum to 48")
    payload = {
        "stage": ROUTING_STAGE,
        "routing_policy_version": ROUTING_POLICY_VERSION,
        "routing_policy_sha256": _policy_sha256(),
        "registry_sha256": index.registry_sha256,
        "classification_sha256": index.classification_sha256,
        "registry_workflow_count": 48,
        "disposition_totals": counts,
        "workflows": [rec.to_index_row() for rec in index.records],
    }
    dest = CANDIDATE_ROOT / "reconciliation" / "routing-index.json"
    dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("ROUTING_INDEX", dest)
    print("TOTALS", counts)
    print("REGISTRY", index.registry_sha256)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
