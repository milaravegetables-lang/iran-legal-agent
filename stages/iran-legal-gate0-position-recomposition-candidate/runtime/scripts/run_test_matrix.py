#!/usr/bin/env python3
"""Run each evidence class separately and emit machine-readable counts."""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "chatgpt_bridge" / "src"))
sys.path.insert(0, str(ROOT))

from iran_legal_agent.version import RUNTIME_VERSION


def safe_write(path: Path, text: str) -> None:
    target = path.resolve(strict=False)
    if path.is_symlink() or target.parent.is_symlink():
        raise RuntimeError("test evidence output must not use a symlink")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp-" + os.urandom(6).hex())
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        if temporary.exists():
            temporary.unlink()


def run_group(name: str) -> dict[str, object]:
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests" / name), top_level_dir=str(ROOT))
    stream = io.StringIO()
    started = time.monotonic()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    duration = round(time.monotonic() - started, 4)
    return {
        "group": name,
        "status": "pass" if result.wasSuccessful() else "fail",
        "tests_run": result.testsRun,
        "pass": result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped),
        "fail": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "duration_seconds": duration,
        "details": stream.getvalue(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    groups = [run_group(name) for name in ("unit", "integration", "regression", "adversarial", "actual_agent")]
    totals = {
        key: sum(int(group[key]) for group in groups)
        for key in ("tests_run", "pass", "fail", "errors", "skipped")
    }
    output = {
        "runner": "scripts/run_test_matrix.py",
        "runtime_version": RUNTIME_VERSION,
        "actual_agent_rule": "Skipped/mock/fixture tests are never Actual-Agent Pass evidence.",
        "status": "pass" if totals["fail"] == 0 and totals["errors"] == 0 else "fail",
        "totals": totals,
        "groups": groups,
    }
    rendered = json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        safe_write(args.output, rendered)
    print(rendered, end="")
    return 0 if output["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
