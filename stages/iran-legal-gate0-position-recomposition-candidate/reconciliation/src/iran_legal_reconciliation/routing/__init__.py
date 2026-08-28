"""Workflow routing package for IRAN-LEGAL-WORKFLOW-ROUTING-COMPLETENESS-001.

Deterministic, auditable routing over the exact 48 protected-core workflow
records. This package does not create workflows, rename IDs, or modify the
frozen 58-tool surface. Automatic selection never calls the baseline keyword
matcher; validated IDs are passed to `select_workflows` as explicit requests.
"""

from __future__ import annotations

ROUTING_STAGE = "IRAN-LEGAL-WORKFLOW-ROUTING-COMPLETENESS-001-CS1"
ROUTING_POLICY_VERSION = "1.1.0"
MAX_AUTO_CANDIDATES = 3
MAX_MULTI_DOMAIN_CANDIDATES = 4

__all__ = [
    "ROUTING_STAGE",
    "ROUTING_POLICY_VERSION",
    "MAX_AUTO_CANDIDATES",
    "MAX_MULTI_DOMAIN_CANDIDATES",
]
