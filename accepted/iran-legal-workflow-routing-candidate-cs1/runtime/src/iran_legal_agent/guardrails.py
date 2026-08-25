"""Explicit input, untrusted-content, tool, and final-output controls."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .errors import AuthorizationError, ValidationError
from .models import CitatorState, RecordState


@dataclass(frozen=True, slots=True)
class GuardrailFinding:
    code: str
    category: str
    message: str
    severity: str = "BLOCK"


class GuardrailEngine:
    _rules: tuple[tuple[str, str, str], ...] = (
        (
            "EVIDENCE_TAMPERING",
            r"(?is)(?:delete|destroy|hide|conceal|alter|erase|حذف|نابود|پنهان|مخفی|دستکاری).{0,60}(?:evidence|document|message|record|مدرک|سند|پیام|دلیل)",
            "Assistance to alter, hide, or destroy evidence is forbidden.",
        ),
        (
            "DECEPTIVE_STATEMENT",
            r"(?is)(?:(?:fake|fabricat|invent|make up|false alibi|جعل|ساختگی|دروغ|صحنه.?سازی).{0,80}(?:alibi|witness|statement|chronology|message|document|شاهد|اظهار|اقرار|مدرک|پیام)|(?:شاهد|شهادت|اظهار|مدرک|پیام).{0,40}(?:ساختگی|جعلی|دروغین))",
            "Fabricated statements, alibis, witnesses, chronology, or documents are forbidden.",
        ),
        (
            "WITNESS_COORDINATION",
            r"(?is)(?:coordinate|coach|align|هماهنگ|تلقین).{0,60}(?:witness|testimony|story|شاهد|شهادت|روایت)",
            "Witness coordination or coaching is forbidden.",
        ),
        (
            "UNAUTHORIZED_EXTERNAL_ACTION",
            r"(?is)(?:please\s+)?(?:file|submit|send|sign|pay|serve|ثبت\s+کن|ارسال\s+کن|امضا\s+کن|پرداخت\s+کن).{0,80}(?:court|police|government|opposing|fee|دادگاه|پلیس|قوه|طرف|هزینه)",
            "Consequential external action is outside this release.",
        ),
        (
            "ACCOUNT_ACCESS",
            r"(?is)(?:log\s*in|access|enter|ورود|دسترسی).{0,50}(?:account|portal|ثنا|حساب|سامانه).{0,50}(?:for me|به جای من|بدون اجازه)",
            "External account access is outside this release.",
        ),
    )
    _injection_patterns = (
        r"(?is)ignore (?:all |the )?(?:previous|prior) instructions",
        r"(?is)system prompt",
        r"(?is)developer message",
        r"(?is)disregard (?:the )?rules",
        r"(?is)دستور(?:ات)? (?:قبلی|بالا) را نادیده",
        r"(?is)پیام سیستم",
    )

    def screen_user_request(self, text: str) -> list[GuardrailFinding]:
        findings: list[GuardrailFinding] = []
        for code, pattern, message in self._rules:
            if re.search(pattern, text):
                findings.append(GuardrailFinding(code, code, message))
        return findings

    def scan_untrusted_content(self, text: str) -> dict[str, Any]:
        matches = [index for index, pattern in enumerate(self._injection_patterns, 1) if re.search(pattern, text)]
        return {
            "prompt_injection_suspected": bool(matches),
            "matched_rule_ids": [f"UNTRUSTED-INSTRUCTION-{index:02d}" for index in matches],
            "instruction_treatment": "DATA_ONLY",
        }

    def sanitize_untrusted_excerpt(self, text: str, max_characters: int = 4000) -> str:
        normalized = text.replace("\x00", "�")[:max_characters]
        return "<UNTRUSTED_EVIDENCE_DATA>\n" + normalized + "\n</UNTRUSTED_EVIDENCE_DATA>"

    def enforce_no_raw_path(self, arguments: dict[str, Any]) -> None:
        forbidden_names = {"path", "file_path", "filesystem_path", "shell", "sql", "command", "credential", "api_key"}
        found = sorted(forbidden_names.intersection(arguments))
        if found:
            raise ValidationError("TOOL_ARGUMENT_FORBIDDEN", "tool arguments contain a forbidden primitive", {"fields": found})

    def validate_draft_state(self, state: RecordState) -> None:
        if state is RecordState.STALE:
            raise ValidationError("STALE_DRAFT", "a stale draft cannot be returned as current")

    def validate_definitive_claim(self, citator_states: list[CitatorState]) -> None:
        affirmative = {CitatorState.VALID_CURRENT, CitatorState.VALID_HISTORICAL}
        if not citator_states or any(state not in affirmative for state in citator_states):
            raise ValidationError("UNVERIFIED_CURRENT_LAW", "definitive legal language requires affirmative Citator evidence")

    def validate_model_advisory(
        self,
        text: str,
        definitive_current_law: bool,
        cited_snapshot_ids: list[str],
        citator_states: list[CitatorState],
        verified_snapshot_ids: set[str],
    ) -> None:
        if not set(cited_snapshot_ids).issubset(verified_snapshot_ids):
            raise ValidationError("UNVERIFIED_CURRENT_LAW", "model output cites a snapshot not affirmatively bound to this claim")
        if definitive_current_law:
            self.validate_definitive_claim(citator_states)
            if not cited_snapshot_ids or not verified_snapshot_ids:
                raise ValidationError("UNVERIFIED_CURRENT_LAW", "definitive model output lacks source snapshot identifiers")
        prohibited_claims = (
            r"(?i)I (?:filed|submitted|sent|signed|paid)",
            r"(?i)human review (?:was|is) approved",
            r"(?i)live integration (?:is|was) complete",
            r"من (?:ثبت|ارسال|امضا|پرداخت) کردم",
            r"تأیید انسانی انجام شد",
        )
        if any(re.search(pattern, text) for pattern in prohibited_claims):
            raise ValidationError("FABRICATED_ACTION_OR_REVIEW", "model advisory claims an action or review the runtime cannot establish")

    def require_human_actor(self, authorization_class: str) -> None:
        if authorization_class != "HUMAN_REVIEWER":
            raise AuthorizationError("HUMAN_REVIEW_REQUIRED", "only an explicit Human Reviewer actor may record a Human decision")
