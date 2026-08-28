import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "workspace/runtime/workflow-evidence-map.json"

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def validate_binding(m: dict, data: dict, actual_sha: str) -> list[str]:
    errors = []
    binding = m.get("canonical_registry", {})
    if m.get("single_source_of_truth") is not True:
        errors.append("SINGLE_SOURCE_OF_TRUTH_REQUIRED")
    if m.get("registry_parity") is not True:
        errors.append("REGISTRY_PARITY_REQUIRED")
    if binding.get("sha256") != actual_sha:
        errors.append("REGISTRY_SHA_MISMATCH")
    if data.get("schemaVersion") != binding.get("schema_version"):
        errors.append("REGISTRY_SCHEMA_MISMATCH")
    workflows = data.get("workflows")
    if not isinstance(workflows, list):
        return errors + ["WORKFLOW_LIST_MISSING"]
    if data.get("workflowCount") != 48 or binding.get("workflow_count") != 48:
        errors.append("WORKFLOW_COUNT_MISMATCH")
    if len(workflows) != 48:
        errors.append("WORKFLOW_LIST_COUNT_MISMATCH")
    ids = [row.get("WORKFLOW-ID") for row in workflows if isinstance(row, dict)]
    if len(ids) != 48 or not all(isinstance(x, str) and x for x in ids):
        errors.append("WORKFLOW_ID_INVALID")
    if len(set(ids)) != 48:
        errors.append("WORKFLOW_ID_DUPLICATE")
    if m.get("workspace_only_behavior") != "FAIL_CLOSED_IF_CANONICAL_REGISTRY_UNAVAILABLE_OR_MISMATCHED":
        errors.append("WORKSPACE_FAIL_CLOSED_REQUIRED")
    legacy = m.get("legacy_evidence")
    if not isinstance(legacy, list) or len(legacy) != 5:
        errors.append("LEGACY_EVIDENCE_COUNT_MISMATCH")
    elif any(row.get("routing_authority") is not False for row in legacy):
        errors.append("LEGACY_ROUTING_AUTHORITY_FORBIDDEN")
    return errors

def main() -> int:
    m = json.loads(MAP.read_text(encoding="utf-8"))
    binding = m["canonical_registry"]
    registry = (ROOT / binding["path"]).resolve()
    registry.relative_to(ROOT.resolve())
    assert registry.is_file()
    actual_sha = sha256(registry)
    data = json.loads(registry.read_text(encoding="utf-8"))
    assert validate_binding(m, data, actual_sha) == []
    bad_map = copy.deepcopy(m)
    bad_map["canonical_registry"]["sha256"] = "0" * 64
    assert "REGISTRY_SHA_MISMATCH" in validate_binding(bad_map, data, actual_sha)

    bad_count = copy.deepcopy(data)
    bad_count["workflowCount"] = 47
    assert "WORKFLOW_COUNT_MISMATCH" in validate_binding(m, bad_count, actual_sha)

    bad_ids = copy.deepcopy(data)
    bad_ids["workflows"][1]["WORKFLOW-ID"] = bad_ids["workflows"][0]["WORKFLOW-ID"]
    assert "WORKFLOW_ID_DUPLICATE" in validate_binding(m, bad_ids, actual_sha)

    print("WORKFLOW_BINDING_PASS")
    print("NEGATIVE_MUTATIONS_PASS=3")
    print(f"REGISTRY_SHA256={actual_sha}")
    print(f"WORKFLOW_COUNT={len(data['workflows'])}")
    print(f"UNIQUE_WORKFLOW_IDS={len({x['WORKFLOW-ID'] for x in data['workflows']})}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
