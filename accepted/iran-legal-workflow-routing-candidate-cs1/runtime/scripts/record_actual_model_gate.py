#!/usr/bin/env python3
"""Record the Actual-Model gate without exposing credentials or faking a run."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    target = args.output.resolve(strict=False)
    if target.exists() or target.is_symlink() or target.parent.is_symlink():
        raise SystemExit("output must be a new file below a non-symlink parent")
    target.parent.mkdir(parents=True, exist_ok=True)
    configured = {
        "provider_selected": os.environ.get("IRAN_LEGAL_MODEL_PROVIDER", "none") == "openai-responses",
        "model_id_configured": bool(os.environ.get("IRAN_LEGAL_MODEL_ID")),
        "credential_configured": bool(os.environ.get("OPENAI_API_KEY")),
        "official_sdk_installed": importlib.util.find_spec("openai") is not None,
    }
    ready = all(configured.values())
    record = {
        "record_type": "actual-model-release-gate",
        "runtime_version": "v0.2.0-rc1",
        "status": "PENDING",
        "reason": "A real configured provider is not available for this staging run." if not ready else "A configured provider exists but no held-out actual-model run has been executed by this gate recorder.",
        "availability": configured,
        "actual_model_execution": False,
        "credentials_exposed": False,
        "required_for_pass": ["configured provider", "exact model ID", "timestamp", "sanitized held-out test ID", "structured proposals", "policy decisions", "tool calls", "final result", "grader assertion"],
        "platform_compliance": "verified documentation record only; no live provider behavior asserted",
    }
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(record, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
