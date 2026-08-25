"""Deterministic state vocabulary for the Position Kernel."""
from enum import StrEnum

class PositionStatus(StrEnum):
    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    NOT_ASSESSED = "NOT_ASSESSED"
    BLOCKED = "BLOCKED"

class ElementStatus(StrEnum):
    SUPPORTED = "SUPPORTED"
    DISPUTED = "DISPUTED"
    MISSING = "MISSING"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    BLOCKED = "BLOCKED"

class BurdenStatus(StrEnum):
    SATISFIED = "SATISFIED"
    NOT_SATISFIED = "NOT_SATISFIED"
    DISPUTED = "DISPUTED"
    NOT_ASSESSED = "NOT_ASSESSED"

class EvidenceSufficiency(StrEnum):
    SUFFICIENT = "SUFFICIENT"
    INSUFFICIENT = "INSUFFICIENT"
    NOT_ASSESSED = "NOT_ASSESSED"
