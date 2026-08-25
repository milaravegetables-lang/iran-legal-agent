"""Reconciliation layer for IRAN-LEGAL-BASELINE-RECONCILIATION-001.

Binds the preserved FULL Iran Legal Agent Runtime v0.3.0-rc2 execution
architecture to the current Cursor-native rc2 legal baseline.

This layer never replaces, weakens, or re-implements the full runtime. It adds
only the reconciliation contracts that the full runtime does not already
provide at equal or greater strength.
"""

from __future__ import annotations

RECONCILIATION_STAGE = "IRAN-LEGAL-BASELINE-RECONCILIATION-001"
RECONCILIATION_VERSION = "0.1.0-rc1"
BOUND_RUNTIME_VERSION = "0.3.0-rc2"
BOUND_LEGAL_BASELINE_VERSION = "2.0.0-rc2"

__all__ = [
    "RECONCILIATION_STAGE",
    "RECONCILIATION_VERSION",
    "BOUND_RUNTIME_VERSION",
    "BOUND_LEGAL_BASELINE_VERSION",
]
