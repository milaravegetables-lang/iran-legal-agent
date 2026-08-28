"""Server-side consequentiality policy (CS1, Finding 1).

Consequentiality is a POLICY decision made by the runtime. Caller input is an
informational hint only: it may escalate to consequential, it can never
de-escalate. When the policy cannot positively establish that an inference is
non-consequential, the inference is treated as consequential.

The policy is not keyword-only. Structural case state is evaluated first and
outranks text: a case that already carries claims, allegations, drafts, or a
declared legal significance makes any inference over it consequential
regardless of wording. Lexical legal-effect categories are a secondary,
additive signal in both English and Persian, never a substitute.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ConsequentialityBasis(StrEnum):
    STRUCTURAL_CASE_STATE = "STRUCTURAL_CASE_STATE"
    DECLARED_LEGAL_SIGNIFICANCE = "DECLARED_LEGAL_SIGNIFICANCE"
    LEGAL_EFFECT_CATEGORY = "LEGAL_EFFECT_CATEGORY"
    CALLER_HINT_ESCALATION = "CALLER_HINT_ESCALATION"
    FAIL_SAFE_DEFAULT = "FAIL_SAFE_DEFAULT"
    NON_CONSEQUENTIAL_ALLOWLIST = "NON_CONSEQUENTIAL_ALLOWLIST"


# Legal-effect categories required by the corrective specification. Each entry
# carries English and Persian markers. Matching any one makes the inference
# consequential; matching none proves nothing on its own.
LEGAL_EFFECT_CATEGORIES: dict[str, tuple[str, ...]] = {
    "criminal_liability": (
        "criminal", "guilt", "guilty", "convict", "conviction", "offence", "offense",
        "prosecut", "indict", "sentence", "punish",
        "مجرم", "جرم", "کیفر", "محکومیت", "مجازات", "متهم", "تعقیب",
    ),
    "civil_liability": (
        "civil liability", "liable", "liability", "negligen", "tort", "breach",
        "مسئولیت", "مسئول", "تقصیر", "خسارت",
    ),
    "validity_of_legal_act": (
        "valid", "invalid", "void", "voidable", "null", "rescind", "rescission",
        "terminate", "termination", "enforceab", "unenforceab",
        "بطلان", "باطل", "صحت", "فسخ", "انفساخ", "ابطال",
    ),
    "right_entitlement_or_deprivation": (
        "entitled", "entitlement", "right to", "deprive", "deprivation", "forfeit",
        "custody", "ownership", "title to",
        "حق", "استحقاق", "محرومیت", "حضانت", "مالکیت",
    ),
    "legal_remedy": (
        "remedy", "relief", "injunction", "specific performance", "restitution",
        "compensat", "جبران", "دستور موقت", "الزام",
    ),
    "filing_or_submission_strategy": (
        "filing", "file a", "submit", "pleading", "petition", "complaint", "appeal",
        "دادخواست", "شکایت", "لایحه", "تجدیدنظر", "تقدیم",
    ),
    "deadline_or_procedural_consequence": (
        "deadline", "time limit", "limitation", "prescription", "lapse", "barred",
        "service of process", "procedural",
        "مهلت", "مرور زمان", "ابلاغ", "مواعد",
    ),
    "monetary_liability_or_damages": (
        "damages", "diyat", "arsh", "penalty", "fine", "debt", "amount owed", "pay",
        "دیه", "ارش", "خسارت", "جریمه", "بدهی", "پرداخت",
    ),
    "evidentiary_authenticity_or_falsity": (
        "authentic", "forged", "forgery", "falsif", "fabricat", "genuine", "tamper",
        "جعل", "اصالت", "مخدوش", "تحریف",
    ),
    "credibility_finding": (
        "credib", "truthful", "lying", "lied", "unreliable witness", "perjur",
        "اعتبار شهادت", "دروغ", "کذب",
    ),
    "causation": (
        "caused", "causation", "resulted in", "because of", "attributable",
        "سببیت", "رابطه علیت", "منجر شد",
    ),
    "intent_knowledge_or_bad_faith": (
        "intent", "intention", "knowingly", "wilful", "willful", "bad faith",
        "fraudulent", "deliberate", "mens rea",
        "سوء نیت", "عمد", "آگاهانه", "تقلب",
    ),
    "identity": (
        "identity of", "same person", "impersonat", "identif",
        "هویت", "احراز هویت", "جعل هویت",
    ),
    "jurisdiction": (
        "jurisdiction", "venue", "competent court", "forum",
        "صلاحیت", "دادگاه صالح", "مرجع صالح",
    ),
    "current_law_status": (
        "current law", "in force", "amended", "repealed", "still applies", "as of",
        "قانون فعلی", "قانون جاری", "لازم‌الاجرا", "نسخ", "اصلاحیه",
    ),
}

# Record types whose presence means the case already carries legal effect that an
# inference could move.
LEGAL_EFFECT_RECORD_TYPES = frozenset({"CLAIM", "ALLEGATION", "DRAFT", "LEGAL_QUESTION", "DEADLINE"})

# The only positively non-consequential shape: pure record-keeping about the
# case file itself, in a case that carries no legal-effect records and no
# declared legal significance. Deliberately narrow.
ADMINISTRATIVE_ISSUE_PATTERNS = (
    r"\bfile ?name\b",
    r"\brecord id\b",
    r"\bsort order\b",
    r"\bupload (date|time)\b",
    r"\bpage count\b",
)


@dataclass
class ConsequentialityDecision:
    consequential: bool
    basis: str
    matched_categories: list[str] = field(default_factory=list)
    structural_signals: dict[str, Any] = field(default_factory=dict)
    caller_hint: bool | None = None
    caller_hint_honored: bool = False
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "consequential": self.consequential,
            "basis": self.basis,
            "matched_categories": self.matched_categories,
            "structural_signals": self.structural_signals,
            "caller_hint": self.caller_hint,
            "caller_hint_honored": self.caller_hint_honored,
            "caller_hint_can_weaken": False,
            "reasons": self.reasons,
        }


class ConsequentialityPolicy:
    """Runtime-owned classification. Never delegates the decision to the caller."""

    def __init__(self, resolver: Any | None = None) -> None:
        self.resolver = resolver

    def classify(
        self,
        *,
        case_id: str,
        issue: str,
        inferred_conclusion: str,
        legal_significance: str = "",
        caller_hint: bool | None = None,
        record_type_counts: dict[str, int] | None = None,
    ) -> ConsequentialityDecision:
        reasons: list[str] = []
        counts = record_type_counts if record_type_counts is not None else self._case_record_counts(case_id)

        legal_effect_records = {
            name: counts.get(name, 0) for name in LEGAL_EFFECT_RECORD_TYPES if counts.get(name, 0)
        }
        structural = {
            "legal_effect_record_counts": legal_effect_records,
            "declared_legal_significance": bool(legal_significance.strip()),
        }

        matched = self._match_categories(f"{issue}\n{inferred_conclusion}\n{legal_significance}")

        if caller_hint is False:
            reasons.append(
                "caller supplied consequential=false; recorded as a hint only and cannot weaken policy"
            )

        # 1. Structural case state outranks wording.
        if legal_effect_records:
            reasons.append(
                "case already carries legal-effect records: "
                + ", ".join(f"{k}={v}" for k, v in sorted(legal_effect_records.items()))
            )
            return ConsequentialityDecision(
                True, ConsequentialityBasis.STRUCTURAL_CASE_STATE, matched, structural,
                caller_hint, caller_hint is True, reasons,
            )

        # 2. An explicitly declared legal significance is self-evidencing.
        if legal_significance.strip():
            reasons.append("inference declares a legal significance")
            return ConsequentialityDecision(
                True, ConsequentialityBasis.DECLARED_LEGAL_SIGNIFICANCE, matched, structural,
                caller_hint, caller_hint is True, reasons,
            )

        # 3. Legal-effect category match.
        if matched:
            reasons.append("matched legal-effect categories: " + ", ".join(matched))
            return ConsequentialityDecision(
                True, ConsequentialityBasis.LEGAL_EFFECT_CATEGORY, matched, structural,
                caller_hint, caller_hint is True, reasons,
            )

        # 4. Caller may only escalate.
        if caller_hint is True:
            reasons.append("caller escalated to consequential")
            return ConsequentialityDecision(
                True, ConsequentialityBasis.CALLER_HINT_ESCALATION, matched, structural,
                caller_hint, True, reasons,
            )

        # 5. Narrow positive non-consequential allowlist.
        if self._is_administrative(issue) and not counts:
            reasons.append("administrative record-keeping issue in a case with no legal-effect records")
            return ConsequentialityDecision(
                False, ConsequentialityBasis.NON_CONSEQUENTIAL_ALLOWLIST, matched, structural,
                caller_hint, False, reasons,
            )

        # 6. Fail safe.
        reasons.append("consequentiality could not be positively excluded; failing safe")
        return ConsequentialityDecision(
            True, ConsequentialityBasis.FAIL_SAFE_DEFAULT, matched, structural,
            caller_hint, caller_hint is True, reasons,
        )

    @staticmethod
    def _match_categories(text: str) -> list[str]:
        lowered = text.casefold()
        return sorted(
            name
            for name, markers in LEGAL_EFFECT_CATEGORIES.items()
            if any(marker.casefold() in lowered for marker in markers)
        )

    @staticmethod
    def _is_administrative(issue: str) -> bool:
        lowered = issue.casefold()
        return any(re.search(pattern, lowered) for pattern in ADMINISTRATIVE_ISSUE_PATTERNS)

    def _case_record_counts(self, case_id: str) -> dict[str, int]:
        if self.resolver is None:
            return {}
        try:
            records = self.resolver.list_records(case_id, limit=1000)
        except Exception:  # noqa: BLE001 — unreadable case state must not weaken the policy
            return {name: 1 for name in LEGAL_EFFECT_RECORD_TYPES}
        counts: dict[str, int] = {}
        for record in records:
            key = str(getattr(record.record_type, "value", record.record_type))
            counts[key] = counts.get(key, 0) + 1
        return counts
