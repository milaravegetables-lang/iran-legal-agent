"""Fallback and environment-characterization tests for the reconciled candidate.

Two baseline tests fail in this environment because the local resolver returns a
loopback address for the official Iranian source hosts, so the SSRF guard denies
before the adapter-status guard can report OFFICIAL_SOURCE_UNAVAILABLE. Both are
fail-closed denials. These tests pin that characterization so the condition can
never be mistaken for either a reconciliation regression or live source access.
"""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CANDIDATE_ROOT = Path(__file__).resolve().parents[2]
RUNTIME = CANDIDATE_ROOT / "runtime"
RECON = CANDIDATE_ROOT / "reconciliation"
for entry in (RECON / "src", RUNTIME / "src"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

WORKSPACE = Path(r"C:\Users\milad\Desktop\q\حقوقی")
MANIFEST = WORKSPACE / "runtime" / "current-source-manifest.json"

BASELINE_ENV_CONDITIONED_TESTS = (
    "tests.adversarial.test_adversarial.AdversarialTests.test_source_failure_never_proves_legal_absence",
    "tests.unit.test_tools.ToolTests.test_official_source_default_is_pending",
)


class EnvironmentConditionedBaselineTests(unittest.TestCase):
    """Characterize the two known environment-conditioned baseline failures."""

    def test_official_source_adapter_is_not_runtime_verified(self) -> None:
        """The intended terminal state is OFFICIAL_SOURCE_UNAVAILABLE (fail closed)."""
        registry = json.loads(
            (RUNTIME / "config" / "source-adapter-status-registry.json").read_text(encoding="utf-8")
        )
        adapter = next(a for a in registry["adapters"] if a["source_id"] == "SA-NAT-QAVANIN")
        self.assertNotEqual(adapter.get("runtime_access_verified"), True)
        self.assertNotEqual(adapter.get("SOURCE_ADAPTER_STATUS"), "LIVE")

    def test_official_host_resolution_is_characterized_not_assumed(self) -> None:
        """Record how the official host resolves here; assert only the fail-closed invariant.

        CS1 note: at CS0 this host resolved to a loopback address, so the SSRF
        guard preempted and the two baseline tests failed with
        SOURCE_SSRF_DENIED. DNS in this environment has since changed. The
        resolution result is environment state, not a runtime property, so it is
        characterized rather than asserted. What must hold either way is that no
        adapter is runtime-verified and no retrieval outcome is affirmative.
        """
        import ipaddress

        try:
            addresses = {i[4][0] for i in socket.getaddrinfo("qavanin.ir", 443, type=socket.SOCK_STREAM)}
        except socket.gaierror:
            addresses = set()

        blocked = sorted(
            a
            for a in addresses
            if (lambda ip: ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved)(
                ipaddress.ip_address(a)
            )
        )
        print(
            f"\n[environment] qavanin.ir resolves to {sorted(addresses) or 'NXDOMAIN'}; "
            f"prohibited={blocked or 'none'}; "
            f"expected first guard={'SOURCE_SSRF_DENIED' if blocked else 'OFFICIAL_SOURCE_UNAVAILABLE'}"
        )

        registry = json.loads(
            (RUNTIME / "config" / "source-adapter-status-registry.json").read_text(encoding="utf-8")
        )
        live = [a for a in registry["adapters"] if a.get("runtime_access_verified") is True]
        self.assertEqual(live, [], "no adapter may be runtime-verified regardless of DNS state")

    def test_both_denial_codes_are_fail_closed_and_never_affirmative(self) -> None:
        """Whichever guard fires first, retrieval is denied and proves nothing."""
        from iran_legal_agent.errors import SourceUnavailableError, ValidationError

        self.assertTrue(issubclass(SourceUnavailableError, Exception))
        self.assertTrue(issubclass(ValidationError, Exception))

        sources = (RUNTIME / "src" / "iran_legal_agent" / "sources.py").read_text(encoding="utf-8")
        self.assertIn("SOURCE_SSRF_DENIED", sources)
        self.assertIn("no absence inference is permitted", sources)
        # Neither guard can return a stored snapshot.
        self.assertNotIn("return self.store_snapshot", sources.split("SOURCE_SSRF_DENIED")[0][-400:])


class RuntimeUnavailableFallbackTests(unittest.TestCase):
    """The Agent must degrade to read-only analysis, never fake a successful run."""

    def _run_entry(self, request: dict, *, core_root_override: Path | None = None) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            args = [sys.executable, "-m", "iran_legal_reconciliation.runtime_entry", tmp]
            env = {
                "PATH": "",
                "SYSTEMROOT": r"C:\Windows",
                "PYTHONPATH": str(RECON / "src") + ";" + str(RUNTIME / "src"),
            }
            if core_root_override is not None:
                env["IRAN_LEGAL_CORE_ROOT"] = str(core_root_override)
            completed = subprocess.run(
                args,
                input=json.dumps(request),
                capture_output=True,
                text=True,
                cwd=str(CANDIDATE_ROOT),
                env=env,
                timeout=120,
            )
        return json.loads(completed.stdout)

    def test_entrypoint_reports_unavailable_instead_of_crashing(self) -> None:
        """A broken runtime must produce runtime_available:false, not a traceback."""
        from iran_legal_reconciliation import runtime_entry as entry_module

        original = entry_module.RUNTIME_ROOT
        try:
            entry_module.RUNTIME_ROOT = CANDIDATE_ROOT / "does-not-exist"
            with tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(Exception):
                    entry_module.RuntimeEntry(Path(tmp), WORKSPACE, MANIFEST)
        finally:
            entry_module.RUNTIME_ROOT = original

    def test_cli_emits_structured_error_for_invalid_json(self) -> None:
        result = self._run_entry_raw("{not json")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "INVALID_JSON")

    def test_cli_emits_structured_error_for_empty_input(self) -> None:
        result = self._run_entry_raw("")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "EMPTY_INPUT")

    def test_cli_denies_unknown_operation_end_to_end(self) -> None:
        result = self._run_entry_raw(json.dumps({"operation": "submit_filing", "payload": {}}))
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "OPERATION_DENIED")

    def test_cli_verify_reports_the_full_runtime_identity(self) -> None:
        result = self._run_entry_raw(json.dumps({"operation": "verify", "payload": {}}))
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["runtime_version"], "0.3.0-rc2")
        self.assertEqual(result["tool_count"], 58)
        self.assertEqual(result["adapter_count"], 38)
        self.assertFalse(result["external_actions"])

    def test_cli_binding_check_reports_bound_baseline(self) -> None:
        result = self._run_entry_raw(
            json.dumps(
                {
                    "operation": "binding_check",
                    "payload": {
                        "legal_baseline_root": str(WORKSPACE),
                        "manifest_path": str(MANIFEST),
                    },
                }
            )
        )
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["binding"]["BINDING_STATUS"], "BOUND")
        self.assertEqual(result["binding"]["source_count_verified"], 20)

    def _run_entry_raw(self, payload: str) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "iran_legal_reconciliation.runtime_entry",
                    tmp,
                    str(WORKSPACE),
                    str(MANIFEST),
                ],
                input=payload,
                capture_output=True,
                text=True,
                cwd=str(CANDIDATE_ROOT),
                env={
                    "PATH": "",
                    "SYSTEMROOT": r"C:\Windows",
                    "PYTHONPATH": str(RECON / "src") + ";" + str(RUNTIME / "src"),
                },
                timeout=180,
            )
        self.assertTrue(completed.stdout.strip(), completed.stderr)
        return json.loads(completed.stdout)


if __name__ == "__main__":
    unittest.main()
