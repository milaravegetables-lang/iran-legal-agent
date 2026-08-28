import copy
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))
from case_director import (
    CANONICAL_WORKFLOW_COUNT,
    CANONICAL_WORKFLOW_REL,
    CANONICAL_WORKFLOW_SCHEMA,
    CANONICAL_WORKFLOW_SHA256,
    CaseDirector,
    DirectorError,
)

MAP_REL = Path("workspace/runtime/workflow-evidence-map.json")

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def expect_fail(root: Path, code: str):
    try:
        CaseDirector(root)
    except DirectorError as e:
        assert code in str(e), (code, str(e))
        return
    raise AssertionError(f"expected fail: {code}")
def minimal_copy() -> Path:
    td = Path(tempfile.mkdtemp(prefix="workflow-binding-cs1-"))
    for rel in [
        CANONICAL_WORKFLOW_REL,
        MAP_REL,
        Path("stages/iran-legal-gate0-position-recomposition-candidate/runtime/vendor/legal-core/v2.0.0-rc2/iran-legal-system-director/manifests/coverage-registry.json"),
        Path("workspace/project-sources"),
        Path("integration/chatgpt-director/source-family-overlay.json"),
    ]:
        src = ROOT / rel
        dst = td / rel
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    return td

def main() -> int:
    canonical = ROOT / CANONICAL_WORKFLOW_REL
    assert canonical.is_file()
    assert sha256(canonical) == CANONICAL_WORKFLOW_SHA256
    data = json.loads(canonical.read_text(encoding="utf-8"))
    assert data["schemaVersion"] == CANONICAL_WORKFLOW_SCHEMA
    assert data["workflowCount"] == CANONICAL_WORKFLOW_COUNT
    assert len(data["workflows"]) == CANONICAL_WORKFLOW_COUNT
    ids = [x["WORKFLOW-ID"] for x in data["workflows"]]
    assert len(set(ids)) == CANONICAL_WORKFLOW_COUNT
    CaseDirector(ROOT)
    roots = []
    try:
        r = minimal_copy(); roots.append(r)
        m = json.loads((r / MAP_REL).read_text(encoding="utf-8"))
        m["canonical_registry"]["path"] = "workspace/runtime/workflow-evidence-map.json"
        (r / MAP_REL).write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
        expect_fail(r, "BINDING_CANONICAL_PATH_MISMATCH")

        r = minimal_copy(); roots.append(r)
        p = r / CANONICAL_WORKFLOW_REL
        p.write_bytes(p.read_bytes() + b"\n")
        expect_fail(r, "CANONICAL_REGISTRY_SHA_MISMATCH")

        r = minimal_copy(); roots.append(r)
        m = json.loads((r / MAP_REL).read_text(encoding="utf-8"))
        m["canonical_registry"]["sha256"] = "0" * 64
        (r / MAP_REL).write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
        expect_fail(r, "BINDING_CANONICAL_SHA_MISMATCH")
    finally:
        for r in roots:
            shutil.rmtree(r, ignore_errors=True)

    print("WORKFLOW_BINDING_CS1_PASS")
    print("NEGATIVE_OPERATIONAL_MUTATIONS_PASS=3")
    print(f"CANONICAL_PATH={CANONICAL_WORKFLOW_REL.as_posix()}")
    print(f"REGISTRY_SHA256={CANONICAL_WORKFLOW_SHA256}")
    print(f"WORKFLOW_COUNT={CANONICAL_WORKFLOW_COUNT}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())