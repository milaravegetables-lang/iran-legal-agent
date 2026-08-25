"""Source-baseline binding: verify the exact current rc2 legal baseline bytes.

The reconciled runtime is bound to the current Cursor workspace Project
Instructions and 20-source manifest. Binding is hash-based; filenames and
timestamps are never treated as authority.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class BindingError(RuntimeError):
    """Raised when the legal baseline cannot be bound to exact bytes."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass
class BindingResult:
    manifest_path: str
    project_instructions_bound: bool
    project_instructions_expected: str
    project_instructions_actual: str | None
    source_count_expected: int
    source_count_verified: int
    mismatches: list[dict[str, Any]] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)

    @property
    def bound(self) -> bool:
        return (
            self.project_instructions_bound
            and not self.mismatches
            and not self.missing
            and self.source_count_verified == self.source_count_expected
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "BINDING_STATUS": "BOUND" if self.bound else "NOT_BOUND",
            "manifest_path": self.manifest_path,
            "project_instructions_bound": self.project_instructions_bound,
            "project_instructions_expected_sha256": self.project_instructions_expected,
            "project_instructions_actual_sha256": self.project_instructions_actual,
            "source_count_expected": self.source_count_expected,
            "source_count_verified": self.source_count_verified,
            "mismatches": self.mismatches,
            "missing": self.missing,
        }


def verify_legal_baseline(baseline_root: Path, manifest_path: Path) -> BindingResult:
    """Verify Project Instructions and every manifest source against exact bytes."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    instructions = manifest["project_instructions"]
    expected_pi = str(instructions["sha256"]).lower()
    pi_path = baseline_root / instructions["relative_path"]

    actual_pi: str | None = None
    if pi_path.is_file():
        actual_pi = sha256_file(pi_path)

    sources = manifest.get("sources") or []
    result = BindingResult(
        manifest_path=str(manifest_path),
        project_instructions_bound=(actual_pi == expected_pi),
        project_instructions_expected=expected_pi,
        project_instructions_actual=actual_pi,
        source_count_expected=len(sources),
        source_count_verified=0,
    )
    if actual_pi is None:
        result.missing.append(instructions["relative_path"])

    for entry in sources:
        rel = entry["relative_path"]
        expected = str(entry["sha256"]).lower()
        path = baseline_root / rel
        if not path.is_file():
            result.missing.append(rel)
            continue
        actual = sha256_file(path)
        if actual != expected:
            result.mismatches.append(
                {
                    "relative_path": rel,
                    "source_id": entry.get("source_id"),
                    "expected_sha256": expected,
                    "actual_sha256": actual,
                }
            )
            continue
        result.source_count_verified += 1

    return result


def require_bound(baseline_root: Path, manifest_path: Path) -> BindingResult:
    result = verify_legal_baseline(baseline_root, manifest_path)
    if not result.bound:
        raise BindingError(json.dumps(result.to_dict(), ensure_ascii=False))
    return result
