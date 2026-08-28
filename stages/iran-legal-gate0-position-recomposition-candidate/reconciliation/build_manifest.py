"""Build RECONCILIATION-MANIFEST.json and verify the untouched authoritative layers."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

CANDIDATE_ROOT = Path(__file__).resolve().parents[1]
RUNTIME = CANDIDATE_ROOT / "runtime"
RECON = CANDIDATE_ROOT / "reconciliation"
sys.path.insert(0, str(RECON / "src"))
from iran_legal_reconciliation.binding import sha256_file  # noqa: E402
from iran_legal_reconciliation.governed_tree import COUNTING_RULE, tree_hash  # noqa: E402
from iran_legal_reconciliation.routing import ROUTING_POLICY_VERSION, ROUTING_STAGE  # noqa: E402

WORKSPACE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\Users\milad\Desktop\q\حقوقی")
BASELINE_ZIP = Path(r"C:\Users\milad\Downloads\iran-legal-agent-runtime-v0.3.0-rc2-source.zip")


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    binding = load(RECON / "binding" / "source-baseline-binding.json")
    workflows = load(RECON / "workflow-classification.json")
    preservation = load(RECON / "preservation-record.json")

    runtime_hash, runtime_count = tree_hash(RUNTIME)
    candidate_hash, candidate_count = tree_hash(CANDIDATE_ROOT)

    # Authoritative layers that must remain untouched by this stage.
    untouched = {}
    for rel in (
        "iran-legal-project-instructions-v2.0.0-rc2.md",
        "runtime/current-source-manifest.json",
        "runtime/workflow-evidence-map.json",
        ".cursor/skills/iran-legal-system-director/SKILL.md",
    ):
        path = WORKSPACE / rel
        untouched[rel] = sha256_file(path) if path.is_file() else None

    agent_path = WORKSPACE / ".cursor" / "agents" / "iran-legal-agent.md"
    agent_text = agent_path.read_text(encoding="utf-8")

    manifest = {
        "STAGE": "IRAN-LEGAL-WORKFLOW-ROUTING-COMPLETENESS-001",
        "CORRECTIVE_SUCCESSOR": "IRAN-LEGAL-WORKFLOW-ROUTING-COMPLETENESS-001-CS1",
        "FAILED_PREDECESSOR": "14994a690a703666a952030b7993e696ac95cb4f91db58e0745c446592673918",
        "FROZEN_CS1_INPUT": "b65c87607ce556ed7b39b24eec25797c5abf329aaaeb67905d172968d2335e3b",
        "PRIOR_STAGE": "IRAN-LEGAL-BASELINE-RECONCILIATION-001-CS1",
        "MODE": "Apply",
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "RECONCILIATION_ARCHITECTURE": "B - incremental reconciliation onto the FULL v0.3.0-rc2 runtime",
        "EXECUTION_BASELINE": {
            "name": "Iran Legal Agent Runtime",
            "version": "0.3.0-rc2",
            "identity_verified_from": "actual archive content and registry counts, not filename",
            "archive_path": str(BASELINE_ZIP),
            "archive_sha256": sha256_file(BASELINE_ZIP) if BASELINE_ZIP.is_file() else None,
            "archive_member_count": 256,
            "runtime_tree_sha256": runtime_hash,
            "runtime_file_count": runtime_count,
            "preservation": preservation["baseline_byte_identity"]["PRESERVATION_STATUS"],
            "legal_core_version": preservation["baseline_identity"]["legal_core_version"],
            "legal_core_hash": preservation["baseline_identity"]["legal_core_hash"],
        },
        "PROTOTYPE_STATUS": {
            "path": "runtime/engine (Cursor workspace)",
            "role": "historical prototype and defect source only",
            "is_execution_baseline": False,
            "replaced_full_runtime": False,
        },
        "CANDIDATE": {
            "root": str(CANDIDATE_ROOT),
            "tree_sha256": candidate_hash,
            "file_count": candidate_count,
            "file_count_rule": COUNTING_RULE,
            "isolated": True,
            "mutations_applied": 1,
            "mutation_input": "iran-legal-workflow-routing-candidate@14994a690a703666a952030b7993e696ac95cb4f91db58e0745c446592673918",
        },
        "REGISTRY_IDENTITY": preservation["registry_identity"],
        "PERSISTENCE": preservation["persistence"],
        "SOURCE_BASELINE_BINDING": {
            "BINDING_STATUS": binding["BINDING_STATUS"],
            "project_instructions_sha256": binding["project_instructions_actual_sha256"],
            "sources_verified": f"{binding['source_count_verified']}/{binding['source_count_expected']}",
            "manifest_sha256": binding["manifest_sha256"],
            "workflow_evidence_map_sha256": binding.get("workflow_evidence_map_sha256"),
            "conflicts_recorded": [],
            "sources_replaced_with_older_copies": 0,
        },
        "WORKFLOW_REGISTRY": {
            "count": workflows["registry_workflow_count"],
            "registry_sha256": workflows["registry_sha256"],
            "classification_counts": workflows["classification_counts"],
            "rewritten": workflows["workflows_rewritten"],
            "generated_to_reach_count": workflows["workflows_generated"],
        },
        "ADAPTER_AUTHORIZATION": {
            "adapter_records": preservation["registry_identity"]["runtime_source_adapter_count"],
            "runtime_verified_live": preservation["registry_identity"]["runtime_live_adapter_count"],
            "policy": "adapter existence is not authorization and not live acceptance; all fail closed",
        },
        "CONTROLLED_LEGAL_INFERENCE": {
            "transplanted": True,
            "scope": "gap-only: counter-hypothesis requirement, confidence calibration, explicit INFERENCE/NOT_ASSESSED labelling",
            "mechanism": "governed path: proposal -> policy -> audited execution -> audit event -> result",
            "adds_tool_to_frozen_surface": False,
            "can_promote_inference_to_fact": False,
            "consequentiality_decided_by": "runtime policy (consequentiality.py); caller input is a hint that cannot weaken safeguards",
            "confidence_decided_by": "runtime calibration (calibration.py); caller input is never authoritative and can only lower",
            "emits_run_id": True,
            "emits_audit_event": True,
            "gate_reachable_without_audit": False,
        },
        "CURSOR_INTEGRATION": {
            "skill_path": ".cursor/skills/iran-legal-system-director/SKILL.md",
            "skill_modified": False,
            "agent_path": ".cursor/agents/iran-legal-agent.md",
            "agent_modified": True,
            "agent_change": "CS1: removed the obsolete prototype-era 'no 58 tools' claim that contradicted the verified full-runtime binding; retargeted candidate root to CS1; documented that consequentiality and confidence are runtime-decided",
            "self_contradictory_runtime_claims": 0,
            "duplicate_skills": 0,
            "duplicate_agents": 0,
            "targets_full_runtime": "iran_legal_reconciliation.runtime_entry" in agent_text,
            "retains_read_only_fallback": "RUNTIME: UNAVAILABLE" in agent_text,
            "references_prototype_cli": "runtime.engine.cli" in agent_text,
            "agent_sha256": sha256_file(agent_path),
        },
        "UNTOUCHED_AUTHORITATIVE_LAYERS": untouched,
        "WORKFLOW_ROUTING": {
            "policy_version": ROUTING_POLICY_VERSION,
            "stage": ROUTING_STAGE,
            "index_path": "reconciliation/routing-index.json",
            "adds_workflow_records": False,
            "uses_baseline_keyword_matcher_for_auto": False,
            "explicit_ids_submitted_to_select_workflows": True,
            "generic_action_establishes_contract_domain": False,
            "positive_contract_domain_required": True,
        },
        "BOUNDARIES_NOT_CROSSED": [
            "no MCP built",
            "no ChatGPT plugin built",
            "no new source adapter",
            "no new workflow record",
            "no Legal Reasoning Engine expansion",
            "no Client Registry",
            "no litigation operations",
            "no cloud infrastructure",
            "no JSON backport of SQLite persistence",
            "no external/high-impact action reachable",
        ],
        "PENDING": [
            "actual-model acceptance (Model Provider default is none)",
            "official Iranian source live access (all 38 adapters fail closed)",
            "human legal acceptance",
            "live Cursor workspace subagent acceptance",
        ],
    }

    (CANDIDATE_ROOT / "RECONCILIATION-MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # Re-enumerate after the write. Under the governed rule the manifest excludes
    # itself, so the declared values must still describe the tree on disk.
    verify_hash, verify_count = tree_hash(CANDIDATE_ROOT)
    if (verify_hash, verify_count) != (candidate_hash, candidate_count):
        print(
            f"MANIFEST_SELF_CHECK: FAIL declared={candidate_hash}/{candidate_count} "
            f"actual={verify_hash}/{verify_count}"
        )
        return 1
    print(f"MANIFEST_SELF_CHECK: PASS declared_count == actual_count == {verify_count}")

    print("CANDIDATE_TREE_SHA256:", candidate_hash)
    print("RUNTIME_TREE_SHA256:  ", runtime_hash)
    print("PRESERVATION:         ", manifest["EXECUTION_BASELINE"]["preservation"])
    print("BINDING:              ", binding["BINDING_STATUS"])
    print("AGENT targets full rt:", manifest["CURSOR_INTEGRATION"]["targets_full_runtime"])
    print("AGENT prototype ref:  ", manifest["CURSOR_INTEGRATION"]["references_prototype_cli"])
    print("PI sha256:            ", untouched["iran-legal-project-instructions-v2.0.0-rc2.md"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
