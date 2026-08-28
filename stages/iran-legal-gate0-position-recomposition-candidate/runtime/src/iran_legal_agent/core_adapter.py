"""Read-only, byte-verifying adapter for the protected RC2 Legal Core."""
from __future__ import annotations

import hashlib
import json
import threading
from pathlib import Path
from typing import Any

from .errors import CoreIntegrityError, ValidationError
from .schema_validation import validate_json_schema


LEGAL_CORE_ID = "IRAN-LEGAL-SYSTEM-DIRECTOR"
LEGAL_CORE_VERSION = "2.0.0-rc2"
LEGAL_CORE_HASH = "2db96ab460d14944b1f05e4c07e4290a1fe62bc36d8d559a1ef07254b1ad2053"
LOADER_VERSION = "1.0.0"


def _sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class LegalCoreAdapter:
    """Expose RC2 contracts only after exact custody verification."""

    def __init__(self, core_root: Path) -> None:
        self.core_root = core_root.resolve()
        self.integrity_path = self.core_root / "CORE-INTEGRITY.json"
        self.core_path = self.core_root / "iran-legal-system-director"
        self._lock = threading.RLock()
        self._loaded = False
        self._integrity: dict[str, Any] = {}
        self._manifests: dict[str, Any] = {}

    @property
    def identity(self) -> dict[str, Any]:
        self.load_core()
        return self._identity_dict()

    def _identity_dict(self) -> dict[str, Any]:
        return {
            "LEGAL_CORE_ID": LEGAL_CORE_ID,
            "LEGAL_CORE_VERSION": LEGAL_CORE_VERSION,
            "LEGAL_CORE_HASH": LEGAL_CORE_HASH,
            "CORE_PATH": str(self.core_path),
            "LOADER_VERSION": LOADER_VERSION,
            "SUPPORTED_WORKFLOW_REGISTRY_VERSION": self._integrity.get("SUPPORTED_WORKFLOW_REGISTRY_VERSION"),
            "SUPPORTED_SCHEMA_VERSION": self._integrity.get("SUPPORTED_SCHEMA_VERSION"),
            "COMPATIBILITY_STATUS": "VERIFIED_COMPATIBLE",
        }

    def load_core(self) -> dict[str, Any]:
        with self._lock:
            if self._loaded:
                return self._identity_dict()
            if not self.integrity_path.is_file() or self.integrity_path.is_symlink():
                raise CoreIntegrityError("CORE_INTEGRITY_MISSING", "CORE-INTEGRITY.json is unavailable")
            try:
                integrity = json.loads(self.integrity_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                raise CoreIntegrityError("CORE_INTEGRITY_UNREADABLE", "core integrity record is unreadable") from exc
            expected = {
                "LEGAL_CORE_ID": LEGAL_CORE_ID,
                "LEGAL_CORE_VERSION": LEGAL_CORE_VERSION,
                "LEGAL_CORE_HASH": LEGAL_CORE_HASH,
                "LOADER_VERSION": LOADER_VERSION,
            }
            mismatches = {key: {"expected": value, "actual": integrity.get(key)} for key, value in expected.items() if integrity.get(key) != value}
            if mismatches:
                raise CoreIntegrityError("CORE_IDENTITY_MISMATCH", "protected Legal Core identity mismatch", mismatches)
            zip_record = integrity.get("nested_skill_zip", {})
            zip_path = self.core_root / str(zip_record.get("path", ""))
            if not zip_path.is_file() or _sha_file(zip_path) != LEGAL_CORE_HASH:
                raise CoreIntegrityError("CORE_ARCHIVE_HASH_MISMATCH", "protected Legal Core skill ZIP changed")
            errors: list[str] = []
            files = integrity.get("files")
            if not isinstance(files, list) or not files:
                errors.append("file manifest is absent")
            else:
                declared_paths: set[str] = set()
                for entry in files:
                    raw = entry.get("path") if isinstance(entry, dict) else None
                    if not isinstance(raw, str) or not raw or raw.startswith(("/", "\\")) or ".." in Path(raw).parts or "\\" in raw:
                        errors.append(f"unsafe file entry: {raw!r}")
                        continue
                    if raw in declared_paths:
                        errors.append(f"duplicate file entry: {raw}")
                        continue
                    declared_paths.add(raw)
                    path = (self.core_path / raw).resolve()
                    try:
                        path.relative_to(self.core_path)
                    except ValueError:
                        errors.append(f"file escapes core root: {raw}")
                        continue
                    if path.is_symlink() or not path.is_file():
                        errors.append(f"missing or non-regular core file: {raw}")
                        continue
                    if path.stat().st_size != entry.get("bytes") or _sha_file(path) != entry.get("sha256"):
                        errors.append(f"core file mismatch: {raw}")
                actual_paths = {
                    path.relative_to(self.core_path).as_posix()
                    for path in self.core_path.rglob("*")
                    if path.is_file() and not path.is_symlink()
                }
                if actual_paths != declared_paths:
                    errors.append("expanded core file set differs from integrity manifest")
            if errors:
                raise CoreIntegrityError("CORE_FILESET_MISMATCH", "protected Legal Core bytes are incompatible", {"errors": errors[:20]})
            manifest_names = (
                "runtime-manifest.json",
                "workflow-registry.json",
                "schema-registry.json",
                "coverage-registry.json",
                "interface-registry.json",
                "source-adapter-registry.json",
                "performance-budgets.json",
                "state-persistence-contract.json",
                "observability-contract.json",
            )
            manifests: dict[str, Any] = {}
            for name in manifest_names:
                path = self.core_path / "manifests" / name
                try:
                    manifests[name] = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                    raise CoreIntegrityError("CORE_MANIFEST_INVALID", f"required manifest is unreadable: {name}") from exc
            workflows = manifests["workflow-registry.json"].get("workflows", [])
            schemas = manifests["schema-registry.json"].get("schemas", [])
            if len(workflows) != 48 or len(schemas) != 32:
                raise CoreIntegrityError(
                    "CORE_REGISTRY_INCOMPATIBLE",
                    "RC2 registry counts are incompatible",
                    {"workflows": len(workflows), "schemas": len(schemas)},
                )
            self._integrity = integrity
            self._manifests = manifests
            self._loaded = True
            return self._identity_dict()

    def _manifest(self, name: str) -> dict[str, Any]:
        self.load_core()
        return self._manifests[name]

    def get_kernel_contract(self) -> dict[str, Any]:
        self.load_core()
        path = self.core_path / "references" / "kernel-v2.md"
        return {"path": "references/kernel-v2.md", "sha256": _sha_file(path), "text": path.read_text(encoding="utf-8")}

    def list_workflows(self) -> list[dict[str, Any]]:
        return list(self._manifest("workflow-registry.json")["workflows"])

    def get_workflow(self, workflow_id: str) -> dict[str, Any]:
        for workflow in self.list_workflows():
            if workflow.get("WORKFLOW-ID") == workflow_id:
                return dict(workflow)
        raise ValidationError("CORE_WORKFLOW_UNKNOWN", f"unknown protected-core workflow: {workflow_id}")

    def get_domain_owner(self, domain_id: str) -> dict[str, Any]:
        needle = domain_id.casefold().strip()
        records = self._manifest("coverage-registry.json").get("coverageRecords", [])
        for record in records:
            candidates = (record.get("COVERAGE-ID"), record.get("DOMAIN"), record.get("SUBDOMAIN"))
            if any(isinstance(value, str) and value.casefold() == needle for value in candidates):
                return dict(record)
        raise ValidationError("CORE_DOMAIN_UNKNOWN", f"unknown protected-core domain: {domain_id}")

    def get_required_gates(self, workflow_ids: list[str]) -> list[str]:
        gates: set[str] = set()
        for workflow_id in workflow_ids:
            gates.update(self.get_workflow(workflow_id).get("REQUIRED-GATES", []))
        return sorted(gates)

    def get_required_edges(self, workflow_ids: list[str]) -> list[str]:
        edges: set[str] = set()
        for workflow_id in workflow_ids:
            edges.update(self.get_workflow(workflow_id).get("REQUIRED-EDGES", []))
        return sorted(edges)

    def get_schema(self, schema_id: str) -> dict[str, Any]:
        registry = self._manifest("schema-registry.json")
        for item in registry.get("schemas", []):
            if item.get("schema_id") != schema_id:
                continue
            path = self.core_path / item["path"]
            if _sha_file(path) != item.get("sha256"):
                raise CoreIntegrityError("CORE_SCHEMA_HASH_MISMATCH", f"schema changed: {schema_id}")
            return json.loads(path.read_text(encoding="utf-8"))
        raise ValidationError("CORE_SCHEMA_UNKNOWN", f"unknown protected-core schema: {schema_id}")

    def validate_contract(self, schema_id: str, value: dict[str, Any]) -> dict[str, Any]:
        """Validate a runtime projection against the exact protected schema bytes."""
        validate_json_schema(value, self.get_schema(schema_id), path=f"$.core_contract.{schema_id}")
        return value

    def get_police_first_contact_contract(self) -> dict[str, Any]:
        workflow = self.get_workflow("WF-POLICE-STATEMENT-FIRST-CONTACT-001")
        path = self.core_path / "references" / "police-statement-first-contact-v2.md"
        return {"workflow": workflow, "reference_sha256": _sha_file(path), "reference": path.read_text(encoding="utf-8")}

    def validate_pre_draft_state(
        self,
        workflow_ids: list[str],
        completed_gates: list[str],
        completed_edges: list[str],
    ) -> dict[str, Any]:
        required_gates = set(self.get_required_gates(workflow_ids))
        required_edges = set(self.get_required_edges(workflow_ids))
        missing_gates = sorted(required_gates - set(completed_gates))
        missing_edges = sorted(required_edges - set(completed_edges))
        return {
            "valid": not missing_gates and not missing_edges,
            "required_gates": sorted(required_gates),
            "required_edges": sorted(required_edges),
            "missing_gates": missing_gates,
            "missing_edges": missing_edges,
        }

    def get_diagnostics_contract(self) -> dict[str, Any]:
        self.load_core()
        paths = [
            self.core_path / "references" / "diagnostics.md",
            self.core_path / "references" / "diagnostics-observability-performance-v2.md",
        ]
        return {
            "references": [
                {"path": path.relative_to(self.core_path).as_posix(), "sha256": _sha_file(path), "text": path.read_text(encoding="utf-8")}
                for path in paths
            ],
            "observability": self._manifest("observability-contract.json"),
            "performance_budgets": self._manifest("performance-budgets.json"),
        }

    def list_source_adapters(self) -> list[dict[str, Any]]:
        return list(self._manifest("source-adapter-registry.json").get("adapters", []))
