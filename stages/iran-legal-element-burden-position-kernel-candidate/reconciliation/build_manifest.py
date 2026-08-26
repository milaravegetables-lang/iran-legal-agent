"""Finalize the Position Kernel CS1 manifest from the governed candidate tree."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

CANDIDATE_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_ROOT = CANDIDATE_ROOT / "runtime"
RECON_ROOT = CANDIDATE_ROOT / "reconciliation"
MANIFEST_PATH = CANDIDATE_ROOT / "RECONCILIATION-MANIFEST.json"
sys.path.insert(0, str(RECON_ROOT / "src"))

from iran_legal_reconciliation.binding import sha256_file  # noqa: E402
from iran_legal_reconciliation.governed_tree import COUNTING_RULE, tree_hash  # noqa: E402

STAGE = "IRAN-LEGAL-ELEMENT-BURDEN-POSITION-KERNEL-001"
CS1_STAGE = "IRAN-LEGAL-ELEMENT-BURDEN-POSITION-KERNEL-001-CS1"
ORIGINAL_COMMIT = "2de1dcba78e2607e1c2a5fde00f7b8437da201da"
EXPECTED_RUNTIME_HASH = "8d0c9a17a8e67eb4d4d868d2237be0456670b031a68489048323f73f92da14fc"
EXPECTED_RUNTIME_COUNT = 256


def load_manifest() -> dict:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if manifest.get("STAGE") != STAGE:
        raise RuntimeError(f"unexpected stage identity: {manifest.get('STAGE')!r}")
    if manifest.get("POSITION_KERNEL", {}).get("operation") != "position_assess":
        raise RuntimeError("position kernel identity is missing or unexpected")
    return manifest


def governance_hashes() -> dict[str, str]:
    names = ("STAGE-CONTRACT.md", "DONOR-DISPOSITION.md", "ACCEPTANCE-CONTRACT.md")
    result: dict[str, str] = {}
    for name in names:
        path = CANDIDATE_ROOT / name
        if not path.is_file():
            raise RuntimeError(f"missing governance artifact: {name}")
        result[name] = sha256_file(path)
    return result


def main() -> int:
    manifest = load_manifest()
    runtime_hash, runtime_count = tree_hash(RUNTIME_ROOT)
    if (runtime_hash, runtime_count) != (EXPECTED_RUNTIME_HASH, EXPECTED_RUNTIME_COUNT):
        raise RuntimeError(
            "runtime preservation drift: "
            f"actual={runtime_hash}/{runtime_count} "
            f"expected={EXPECTED_RUNTIME_HASH}/{EXPECTED_RUNTIME_COUNT}"
        )

    candidate_hash, candidate_count = tree_hash(CANDIDATE_ROOT)
    manifest["STAGE"] = STAGE
    manifest["CORRECTIVE_SUCCESSOR"] = CS1_STAGE
    manifest["ATTEMPT"] = "Corrective Successor"
    manifest["ORIGINAL_CANDIDATE_COMMIT"] = ORIGINAL_COMMIT
    manifest["ORIGINAL_FAILURE"] = "STALE_MANIFEST_HASH_AND_NON_REPRODUCIBLE_ROUTING_BUILDER"
    manifest["generated_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    candidate = manifest.setdefault("CANDIDATE", {})
    candidate["tree_sha256"] = candidate_hash
    candidate["file_count"] = candidate_count
    candidate["file_count_rule"] = COUNTING_RULE
    candidate["isolated"] = True
    candidate["mutations_applied"] = 1
    candidate["mutation_input"] = f"Position Kernel Original@{ORIGINAL_COMMIT}"

    manifest["RUNTIME_PRESERVATION"] = {
        "file_count": runtime_count,
        "tree_sha256": runtime_hash,
        "status": "BYTE_IDENTICAL",
    }
    manifest["GOVERNANCE_ARTIFACTS"] = governance_hashes()
    manifest["CS1_SCOPE"] = {
        "blocker": "candidate manifest identity was stale and its builder targeted an older Routing stage",
        "mutation": "reproducible Position Kernel manifest builder plus regenerated manifest identity only",
        "runtime_logic_delta": 0,
        "schema_delta": 0,
        "routing_delta": 0,
        "tool_registry_delta": 0,
        "workflow_registry_delta": 0,
        "test_delta": 0,
    }

    # Write exact UTF-8/LF bytes so the frozen manifest is reproducible on Windows.
    MANIFEST_PATH.write_bytes(
        (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    )

    verify_hash, verify_count = tree_hash(CANDIDATE_ROOT)
    verify_runtime_hash, verify_runtime_count = tree_hash(RUNTIME_ROOT)
    if (verify_hash, verify_count) != (candidate_hash, candidate_count):
        raise RuntimeError(
            "manifest self-check failed: "
            f"declared={candidate_hash}/{candidate_count} "
            f"actual={verify_hash}/{verify_count}"
        )
    if (verify_runtime_hash, verify_runtime_count) != (EXPECTED_RUNTIME_HASH, EXPECTED_RUNTIME_COUNT):
        raise RuntimeError("runtime changed while finalizing the manifest")

    print(f"MANIFEST_SELF_CHECK: PASS {verify_hash}/{verify_count}")
    print(f"RUNTIME_PRESERVATION: PASS {verify_runtime_hash}/{verify_runtime_count}")
    print(f"STAGE: {STAGE}")
    print(f"ATTEMPT: {CS1_STAGE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
