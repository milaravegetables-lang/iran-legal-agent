"""Deterministic calculations over verified inputs; legal interpretation remains separate."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from .errors import ValidationError
from .models import RecordState, RecordType
from .repository import CaseRepository, sha_json


class CalculationEngine:
    FORMULAS = {"sum", "difference", "percentage_of", "ratio"}

    def __init__(self, repository: CaseRepository) -> None:
        self.repository = repository

    def run_verified(
        self,
        case_id: str,
        formula: str,
        inputs: list[dict[str, Any]],
        *,
        units: str,
        precision: int,
        dependencies: list[str] | None = None,
    ) -> dict[str, Any]:
        if formula not in self.FORMULAS:
            raise ValidationError("CALCULATION_FORMULA_DENIED", "formula is not in the verified registry")
        if not 1 <= len(inputs) <= 32 or not 0 <= precision <= 8:
            raise ValidationError("CALCULATION_INPUT_INVALID", "input count or precision is outside bounds")
        if any(item.get("provenance_verified") is not True or not item.get("source_record_id") for item in inputs):
            raise ValidationError("CALCULATION_PROVENANCE_REQUIRED", "every numeric input requires verified record provenance")
        verified_sources = []
        for item in inputs:
            source = self.repository.get_record(case_id, str(item["source_record_id"]))
            if source.state is not RecordState.CURRENT:
                raise ValidationError("CALCULATION_PROVENANCE_REQUIRED", "numeric source record is not current")
            if source.payload.get("verification_status") != "VERIFIED" or "verified_numeric_value" not in source.payload:
                raise ValidationError("CALCULATION_PROVENANCE_REQUIRED", "numeric source lacks an explicit verified value")
            try:
                if Decimal(str(source.payload["verified_numeric_value"])) != Decimal(str(item["value"])):
                    raise ValidationError("CALCULATION_PROVENANCE_REQUIRED", "numeric input differs from its verified source record")
            except InvalidOperation as exc:
                raise ValidationError("CALCULATION_PROVENANCE_REQUIRED", "verified numeric source is invalid") from exc
            if source.payload.get("units") not in {None, units}:
                raise ValidationError("CALCULATION_PROVENANCE_REQUIRED", "numeric input units differ from its verified source record")
            verified_sources.append(source.record_id)
        try:
            values = [Decimal(str(item["value"])) for item in inputs]
        except (KeyError, InvalidOperation) as exc:
            raise ValidationError("CALCULATION_INPUT_INVALID", "numeric inputs are invalid") from exc
        if formula == "sum":
            result = sum(values, Decimal(0))
        elif formula == "difference":
            if len(values) != 2:
                raise ValidationError("CALCULATION_INPUT_INVALID", "difference requires exactly two values")
            result = values[0] - values[1]
        elif formula == "percentage_of":
            if len(values) != 2:
                raise ValidationError("CALCULATION_INPUT_INVALID", "percentage_of requires exactly two values")
            result = values[0] * values[1] / Decimal(100)
        else:
            if len(values) != 2 or values[1] == 0:
                raise ValidationError("CALCULATION_INPUT_INVALID", "ratio requires two values and a non-zero divisor")
            result = values[0] / values[1]
        quantum = Decimal(1).scaleb(-precision)
        rounded = result.quantize(quantum, rounding=ROUND_HALF_UP)
        parent_ids = dependencies or verified_sources
        if not set(verified_sources).issubset(set(parent_ids)):
            raise ValidationError("CALCULATION_PROVENANCE_REQUIRED", "dependency_ids omit a verified numeric source")
        record = self.repository.create_record(
            case_id,
            RecordType.CALCULATION,
            {
                "formula": formula,
                "inputs": inputs,
                "units": units,
                "precision": precision,
                "rounding": "ROUND_HALF_UP",
                "result": format(rounded, "f"),
                "input_hash": sha_json(inputs),
                "legal_interpretation": "PENDING",
            },
            {"source": "deterministic-calculation-engine"},
            status="CALCULATED_REQUIRES_LEGAL_INTERPRETATION",
            state=RecordState.PENDING,
            dependencies=[(parent_id, "VERIFIED-INPUT->CALCULATION") for parent_id in parent_ids],
        )
        return record.model_dump(mode="json")

    def calculate_deadline(
        self,
        case_id: str,
        trigger_date: str,
        days: int,
        *,
        method: str,
        trigger_record_id: str,
    ) -> dict[str, Any]:
        if method != "calendar_days":
            raise ValidationError("DEADLINE_METHOD_UNVERIFIED", "only calendar-day arithmetic is implemented; legal rule verification remains required")
        if not 0 <= days <= 3650:
            raise ValidationError("DEADLINE_INPUT_INVALID", "days must be between 0 and 3650")
        try:
            trigger = date.fromisoformat(trigger_date)
        except ValueError as exc:
            raise ValidationError("DEADLINE_INPUT_INVALID", "trigger_date must be an ISO date") from exc
        trigger_record = self.repository.get_record(case_id, trigger_record_id)
        if trigger_record.record_type is not RecordType.EVENT or trigger_record.payload.get("event_type") != "SERVICE_TRIGGER":
            raise ValidationError("DEADLINE_TRIGGER_UNVERIFIED", "deadline arithmetic requires an explicit service-trigger EVENT record")
        calculated = trigger + timedelta(days=days)
        record = self.repository.create_record(
            case_id,
            RecordType.DEADLINE,
            {
                "trigger_date": trigger_date,
                "days": days,
                "method": method,
                "calculated_date": calculated.isoformat(),
                "holiday_adjustment": "NOT_APPLIED",
                "service_rule_verification": "PENDING",
                "current_law_verification": "PENDING",
                "definitive": False,
            },
            {"source": "deterministic-calendar-arithmetic", "trigger_record_id": trigger_record_id},
            status="CALCULATED_REQUIRES_LEGAL_VERIFICATION",
            state=RecordState.PENDING,
            dependencies=[(trigger_record_id, "SERVICE-TRIGGER->DEADLINE")],
        )
        return record.model_dump(mode="json")
