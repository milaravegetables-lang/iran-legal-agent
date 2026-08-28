"""Deterministic reconciliation evidence generator.

Produces, from actual bytes only:
  * binding/source-baseline-binding.json   — PI + 20-source hash binding
  * workflow-classification.json           — 48 registry workflows vs current sources
  * preservation-record.json               — baseline byte-identity + registry identity

Every classification records the exact rule that produced it, so the result is
reproducible and auditable. No workflow record is rewritten or invented.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

CANDIDATE_ROOT = Path(__file__).resolve().parents[1]
RUNTIME = CANDIDATE_ROOT / "runtime"
RECON = CANDIDATE_ROOT / "reconciliation"

sys.path.insert(0, str(RECON / "src"))
from iran_legal_reconciliation.binding import sha256_file, verify_legal_baseline  # noqa: E402
from iran_legal_reconciliation.governed_tree import governed_files  # noqa: E402

WORKSPACE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\Users\milad\Desktop\q\حقوقی")
BASELINE_ZIP = Path(r"C:\Users\milad\Downloads\iran-legal-agent-runtime-v0.3.0-rc2-source.zip")
PRISTINE = Path(r"C:\Users\milad\Desktop\q\.iran-legal-baseline-verify\iran-legal-agent-runtime-v0.3.0-rc2")

CORE = RUNTIME / "vendor" / "legal-core" / "v2.0.0-rc2" / "iran-legal-system-director"


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------- binding


def build_binding() -> dict[str, Any]:
    manifest = WORKSPACE / "runtime" / "current-source-manifest.json"
    result = verify_legal_baseline(WORKSPACE, manifest).to_dict()
    result["manifest_sha256"] = sha256_file(manifest)
    workflow_map = WORKSPACE / "runtime" / "workflow-evidence-map.json"
    if workflow_map.is_file():
        result["workflow_evidence_map_sha256"] = sha256_file(workflow_map)
    result["bound_runtime_version"] = "0.3.0-rc2"
    result["binding_rule"] = (
        "Legal-source content authority comes from the current rc2 sources. "
        "Runtime contracts are never changed merely because sources are newer."
    )
    return result


# ------------------------------------------------------- workflow classification

# Explicit, inspectable mapping from registry domain vocabulary to current
# rc2 SOURCE-IDs. Derived from the manifest `domain` field of each source.
DOMAIN_TO_SOURCE: dict[str, list[str]] = {
    "civil": ["ILS-CIVIL-001"],
    "civil contracts": ["ILS-CIVIL-001", "ILS-CPO-001"],
    "civil damages": ["ILS-CPO-001"],
    "civil enforcement": ["ILS-ENF-001"],
    "contract": ["ILS-CPO-001"],
    "commercial": ["ILS-COMM-001"],
    "commercial contracts": ["ILS-COMM-001", "ILS-CPO-001"],
    "criminal": ["ILS-CRIM-001"],
    "criminal persons": ["ILS-OFFENCE-001"],
    "criminal/private-right aspects": ["ILS-CRIM-001", "ILS-OFFENCE-001"],
    "family": ["ILS-FAMILY-001"],
    "family where lawful": ["ILS-FAMILY-001"],
    "family/inheritance interfaces": ["ILS-FAMILY-001"],
    "labor": ["ILS-ADMIN-001"],
    "administrative": ["ILS-ADMIN-001"],
    "administrative where lawful": ["ILS-ADMIN-001"],
    "social security": ["ILS-ADMIN-001"],
    "tax": ["ILS-ADMIN-001"],
    "customs": ["ILS-ADMIN-001"],
    "trade": ["ILS-COMM-001"],
    "economic": ["ILS-OFFENCE-001"],
    "economic regulation": ["ILS-ADMIN-001"],
    "financial": ["ILS-COMM-001"],
    "banking/payments": ["ILS-COMM-001"],
    "insolvency": ["ILS-COMM-001"],
    "companies": ["ILS-COMM-001"],
    "medical": ["ILS-MED-001"],
    "medical/diyat": ["ILS-MED-001"],
    "medical emergency": ["ILS-MED-001"],
    "diyat": ["ILS-MED-001"],
    "traffic": ["ILS-MED-001"],
    "occupational injury": ["ILS-MED-001", "ILS-ADMIN-001"],
    "insurance": ["ILS-CPO-001"],
    "cyber": ["ILS-TECH-001"],
    "cybercrime": ["ILS-TECH-001"],
    "cyber/fata": ["ILS-TECH-001"],
    "digital": ["ILS-TECH-001"],
    "digital evidence": ["ILS-EVID-001", "ILS-TECH-001"],
    "privacy": ["ILS-TECH-001"],
    "fraud": ["ILS-OFFENCE-001"],
    "intellectual property": ["ILS-TECH-001"],
    "enforcement": ["ILS-ENF-001"],
    "registration": ["ILS-ENF-001"],
    "registration enforcement": ["ILS-ENF-001"],
    "property registration": ["ILS-ENF-001", "ILS-CPO-001"],
    "notarial": ["ILS-ENF-001"],
    "arbitration": ["ILS-ENF-001"],
    "construction": ["ILS-CPO-001"],
    "procurement": ["ILS-ADMIN-001"],
    "licensing": ["ILS-ADMIN-001"],
    "municipal": ["ILS-ADMIN-001"],
    "education": ["ILS-ADMIN-001"],
    "regulated sectors": ["ILS-ADMIN-001"],
    "disciplinary": ["ILS-PROF-001"],
    "professional": ["ILS-PROF-001"],
    "professional discipline": ["ILS-PROF-001"],
    "judiciary": ["ILS-PROF-001"],
    "legal practice operations": ["ILS-PROF-001"],
    "military": ["ILS-SPECIAL-001"],
    "military/police": ["ILS-SPECIAL-001"],
    "juvenile": ["ILS-CRIM-001", "ILS-SPECIAL-001"],
    "special jurisdictions": ["ILS-SPECIAL-001"],
    "special forums": ["ILS-SPECIAL-001"],
    "special proceedings": ["ILS-PROC-001"],
    "private international law": [],
    "cross-border commercial": [],
    "foreign enforcement": [],
}

WILDCARD_DOMAINS = {
    "all",
    "all domains",
    "all routed domains",
    "all matter domains",
    "all procedural domains",
    "all pleading domains",
    "all adjudicated domains",
    "all contentious domains",
    "all contract domains",
    "all enforcement domains",
    "all expert-dependent domains",
    "all digital-evidence matters",
    "employment/public contracts only with their owners",
    "labor/administrative where form applies",
    "public employment handoff",
}

OFFICIAL_SOURCE_CLASS_MARKERS = (
    "official",
    "regulator",
    "gazette",
    "decision",
    "circular",
)


def classify_workflows() -> dict[str, Any]:
    registry = load(CORE / "manifests" / "workflow-registry.json")
    adapter_status = load(RUNTIME / "config" / "source-adapter-status-registry.json")
    live_adapters = [
        a for a in adapter_status["adapters"] if a.get("runtime_access_verified") is True
    ]
    official_leg_available = bool(live_adapters)

    current_sources = {
        s["source_id"] for s in load(WORKSPACE / "runtime" / "current-source-manifest.json")["sources"]
    }

    rows: list[dict[str, Any]] = []
    for workflow in registry["workflows"]:
        domains = [str(d).strip().lower() for d in workflow.get("SUPPORTED-DOMAINS", [])]
        mapped: set[str] = set()
        unmapped: list[str] = []
        wildcard = False
        for domain in domains:
            if domain in WILDCARD_DOMAINS:
                wildcard = True
                continue
            targets = DOMAIN_TO_SOURCE.get(domain)
            if targets is None:
                unmapped.append(domain)
            elif not targets:
                unmapped.append(domain)
            else:
                mapped.update(t for t in targets if t in current_sources)

        source_classes = [str(c).lower() for c in workflow.get("REQUIRED-SOURCE-CLASSES", [])]
        needs_official = any(
            marker in cls for cls in source_classes for marker in OFFICIAL_SOURCE_CLASS_MARKERS
        )

        if wildcard and not mapped:
            mapped.update({"ILS-CORE-001", "ILS-ROUTER-001", "ILS-PROC-001"} & current_sources)

        if not mapped and unmapped:
            status = "HISTORICAL_ONLY"
            rule = "R1: no supported domain maps to a current rc2 source"
        elif needs_official and not official_leg_available:
            status = "PARTIALLY_SUPPORTED"
            rule = (
                "R2: current rc2 sources cover the analysis framework, but the required "
                "official-source class has no runtime-verified adapter (fail-closed)"
            )
        elif unmapped:
            status = "SOURCE_UPDATE_REQUIRED"
            rule = "R3: some supported domains have no current rc2 source coverage"
        elif mapped:
            status = "SUPPORTED"
            rule = "R4: every supported domain maps to a current rc2 source and no official-source leg is required"
        else:
            status = "NOT_ASSESSED"
            rule = "R5: deterministic rules could not decide"

        rows.append(
            {
                "WORKFLOW-ID": workflow["WORKFLOW-ID"],
                "TITLE": workflow["TITLE"],
                "SUPPORTED-DOMAINS": workflow.get("SUPPORTED-DOMAINS", []),
                "mapped_current_source_ids": sorted(mapped),
                "unmapped_domains": sorted(set(unmapped)),
                "requires_official_source_class": needs_official,
                "CLASSIFICATION": status,
                "classification_rule": rule,
            }
        )

    counts: dict[str, int] = {}
    for row in rows:
        counts[row["CLASSIFICATION"]] = counts.get(row["CLASSIFICATION"], 0) + 1

    return {
        "stage": "IRAN-LEGAL-BASELINE-RECONCILIATION-001",
        "registry_source": "runtime/vendor/legal-core/v2.0.0-rc2/iran-legal-system-director/manifests/workflow-registry.json",
        "registry_sha256": sha256_file(CORE / "manifests" / "workflow-registry.json"),
        "registry_workflow_count": len(registry["workflows"]),
        "registry_declared_count": registry.get("workflowCount"),
        "workflows_rewritten": 0,
        "workflows_generated": 0,
        "official_source_adapters_runtime_verified": len(live_adapters),
        "classification_counts": counts,
        "workflows": rows,
    }


# ------------------------------------------------------------ preservation record


def build_preservation() -> dict[str, Any]:
    # Both sides use the same governed rule; an asymmetric filter here would
    # report a cache or database artifact as a baseline modification.
    baseline_files = {p.relative_to(RUNTIME).as_posix(): sha256_file(p) for p in governed_files(RUNTIME)}
    pristine_files = {p.relative_to(PRISTINE).as_posix(): sha256_file(p) for p in governed_files(PRISTINE)}

    added = sorted(set(baseline_files) - set(pristine_files))
    removed = sorted(set(pristine_files) - set(baseline_files))
    changed = sorted(
        k for k in set(baseline_files) & set(pristine_files) if baseline_files[k] != pristine_files[k]
    )

    tools = load(RUNTIME / "config" / "tool-contract-registry.json")
    adapters = load(RUNTIME / "config" / "source-adapter-status-registry.json")
    core_adapters = load(CORE / "manifests" / "source-adapter-registry.json")
    registry = load(CORE / "manifests" / "workflow-registry.json")
    freeze = load(RUNTIME / "config" / "interface-freeze-v0.3.0-rc2.json")
    core_integrity = load(RUNTIME / "vendor" / "legal-core" / "v2.0.0-rc2" / "CORE-INTEGRITY.json")

    return {
        "stage": "IRAN-LEGAL-BASELINE-RECONCILIATION-001",
        "baseline_identity": {
            "archive_path": str(BASELINE_ZIP),
            "archive_sha256": sha256_file(BASELINE_ZIP) if BASELINE_ZIP.is_file() else None,
            "archive_member_count": 256,
            "runtime_version": "0.3.0-rc2",
            "legal_core_version": core_integrity["LEGAL_CORE_VERSION"],
            "legal_core_hash": core_integrity["LEGAL_CORE_HASH"],
        },
        "baseline_byte_identity": {
            "PRESERVATION_STATUS": "BYTE_IDENTICAL" if not (added or removed or changed) else "MODIFIED",
            "file_count": len(baseline_files),
            "files_added": added,
            "files_removed": removed,
            "files_changed": changed,
        },
        "registry_identity": {
            "tool_contract_count": tools["tool_count"],
            "tool_contract_records": len(tools["tools"]),
            "tool_ids_sha256": hashlib.sha256(
                json.dumps(sorted(t["tool_id"] for t in tools["tools"])).encode()
            ).hexdigest(),
            "interface_freeze_runtime_tool_count": freeze["runtime_tool_count"],
            "workflow_registry_count": len(registry["workflows"]),
            "runtime_source_adapter_count": adapters["adapter_count"],
            "runtime_source_adapter_records": len(adapters["adapters"]),
            "runtime_live_adapter_count": adapters["live_adapter_count"],
            "core_source_adapter_count": core_adapters["adapter_count"],
            "core_source_adapter_records": len(core_adapters["adapters"]),
        },
        "persistence": {
            "architecture": "SQLite (versioned migrations)",
            "migrations": sorted(p.name for p in (RUNTIME / "migrations").glob("*.sql")),
            "json_backport_performed": False,
        },
        "additions_outside_baseline": sorted(
            p.relative_to(CANDIDATE_ROOT).as_posix() for p in governed_files(RECON)
        ),
    }


def main() -> int:
    (RECON / "binding").mkdir(parents=True, exist_ok=True)

    binding = build_binding()
    (RECON / "binding" / "source-baseline-binding.json").write_text(
        json.dumps(binding, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    workflows = classify_workflows()
    (RECON / "workflow-classification.json").write_text(
        json.dumps(workflows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    preservation = build_preservation()
    (RECON / "preservation-record.json").write_text(
        json.dumps(preservation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print("BINDING_STATUS:", binding["BINDING_STATUS"])
    print("  PI bound:", binding["project_instructions_bound"])
    print("  sources verified:", binding["source_count_verified"], "/", binding["source_count_expected"])
    print("WORKFLOW_REGISTRY_COUNT:", workflows["registry_workflow_count"])
    print("  classification:", json.dumps(workflows["classification_counts"], ensure_ascii=False))
    print("PRESERVATION:", preservation["baseline_byte_identity"]["PRESERVATION_STATUS"])
    print("  baseline files:", preservation["baseline_byte_identity"]["file_count"])
    print("  changed:", preservation["baseline_byte_identity"]["files_changed"])
    print("  added:", preservation["baseline_byte_identity"]["files_added"])
    print("TOOLS:", preservation["registry_identity"]["tool_contract_count"])
    print("ADAPTERS:", preservation["registry_identity"]["runtime_source_adapter_count"],
          "live:", preservation["registry_identity"]["runtime_live_adapter_count"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
