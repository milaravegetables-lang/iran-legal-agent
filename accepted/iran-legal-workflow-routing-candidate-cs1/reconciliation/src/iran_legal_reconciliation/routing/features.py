"""Deterministic intake feature normalization.

Structured payload fields outrank text. Bilingual lexicons are a supplemental
signal only: they never authorize a workflow by themselves and they never
override domain-isolation exclusions.

CS1: generic ACTION tokens (terminate / delivery / فسخ / تحویل) never establish
a legal OBJECT or DOMAIN. Contract auto-eligibility requires independently
established contract-domain scope plus a compatible target.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

# Canonical tags. Structured fields map into this set; lexicons add to it.
STRUCTURED_FIELD_MAP = {
    "legal_domain": {
        "contract": "domain.contract",
        "contracts": "domain.contract",
        "قرارداد": "domain.contract",
        "family": "domain.family",
        "custody": "domain.family",
        "خانواده": "domain.family",
        "حضانت": "domain.family",
        "criminal": "domain.criminal",
        "کیفری": "domain.criminal",
        "civil": "domain.civil",
        "مدنی": "domain.civil",
        "commercial": "domain.commercial",
        "تجاری": "domain.commercial",
        "labor": "domain.labor",
        "کار": "domain.labor",
        "tax": "domain.tax",
        "مالیات": "domain.tax",
        "customs": "domain.customs",
        "گمرک": "domain.customs",
        "admin": "domain.admin",
        "administrative": "domain.admin",
        "اداری": "domain.admin",
        "enforcement": "domain.enforcement",
        "اجرا": "domain.enforcement",
        "medical": "domain.medical",
        "پزشکی": "domain.medical",
        "cyber": "domain.cyber",
        "فنا": "domain.cyber",
        "traffic": "domain.traffic",
        "تصادف": "domain.traffic",
        "special": "domain.special",
        "military": "domain.special",
        "نظامی": "domain.special",
        "insolvency": "domain.insolvency",
        "ورشکستگی": "domain.insolvency",
        "arbitration": "domain.arbitration",
        "داوری": "domain.arbitration",
    },
    "matter_type": {
        "contract": "domain.contract",
        "family": "domain.family",
        "custody": "issue.custody",
        "criminal": "domain.criminal",
        "enforcement": "domain.enforcement",
        "evidence": "intent.evidence",
        "authenticity": "issue.authenticity",
    },
    "user_intent": {
        "draft": "intent.draft",
        "analyze": "intent.analyze",
        "review": "intent.review",
        "research": "intent.research",
        "enforce": "intent.enforce",
        "preserve": "intent.preserve",
        "appeal": "intent.appeal",
        "terminate": "intent.terminate",
        "settle": "intent.settle",
        "compare": "intent.compare",
        "object": "intent.object",
    },
    "document_type": {
        "judgment": "doc.judgment",
        "رای": "doc.judgment",
        "حکم": "doc.judgment",
        "contract": "doc.contract",
        "قرارداد": "doc.contract",
        "pleading": "doc.pleading",
        "لایحه": "doc.pleading",
        "expert_report": "doc.expert_report",
        "police_statement": "doc.police_record",
        "family_court_notice": "doc.family_court",
    },
    "evidence_type": {
        "digital": "domain.digital",
        "documentary": "intent.evidence",
    },
    "requested_remedy": {
        "urgent": "remedy.urgent",
        "damages": "remedy.damages",
        "termination": "intent.terminate",
        "custody": "issue.custody",
        "enforcement": "intent.enforce",
    },
    "procedural_posture": {
        "appeal": "posture.appeal",
        "enforcement": "posture.enforcement",
        "first_contact": "posture.first_contact",
        "hearing": "posture.hearing",
        "pre_sign": "posture.pre_sign",
    },
    "jurisdiction_forum": {
        "military": "domain.special",
        "police": "domain.special",
        "family_court": "domain.family",
        "fata": "domain.cyber",
    },
}

# Action tokens refine an already compatible domain. They never create one.
ACTION_LEXICON: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("فسخ", "انفساخ", "termination", "terminate", "rescind", "rescission"), "terminate", "intent.terminate"),
    (("تحویل", "delivery", "handover", "consignment", "shipment"), "handover", "issue.delivery"),
    (("الحاقیه", "addendum", "supplemental agreement"), "addendum", "intent.addendum"),
    (("اصلاح قرارداد", "correct the contract", "contract correction"), "correct", "intent.correct"),
)

# Object/target types. Longest phrases first so "sales agreement" outranks "agreement".
# This is positive typing of the legal object, not a phrase-specific exclusion list.
TARGET_LEXICON: tuple[tuple[tuple[str, ...], str], ...] = (
    (("قرارداد فروش", "sales agreement", "sale agreement", "supply contract", "supply agreement", "قرارداد تأمین", "قرارداد تامین"), "sale_agreement"),
    (("settlement agreement", "property settlement agreement", "موافقت‌نامه تقسیم اموال", "موافقتنامه تقسیم اموال"), "agreement"),
    (("قرارداد ازدواج", "marriage contract", "عقد نکاح", "عقد ازدواج"), "marriage"),
    (("قرارداد", "contract", "agreement", "الحاقیه"), "contract"),
    (("نکاح", "ازدواج", "marriage", "طلاق", "divorce"), "marriage"),
    (("فرزند", "کودک", "child", "children", "custody order"), "child"),
    (("حضانت", "custody"), "custody"),
    (("employment", "employee"), "employment"),
    (("استخدام", "کارگر", "اخراج"), "employment"),
    (("discussion", "conversation", "chat"), "discussion"),
    (("session",), "session"),
    (("account",), "account"),
    (("مبیع", "purchased goods", "کالای موضوع", "goods subject"), "goods"),
    (("کالا", "goods", "محموله"), "goods"),
    (("evidence", "ادله", "مدرک"), "evidence"),
)

# Domain-class words that are not generic actions and not the bare word "قرارداد".
# بیع / اجاره نامه / مبیع are commercial-contract terms of art.
COMMERCIAL_CONTRACT_TERMS = (
    "بیع",
    "اجاره نامه",
    "مبیع",
    "فروش",
    "sale",
    "sales",
    "supply",
    "purchased",
    "purchase",
    "lease",
)

# Supplemental bilingual markers. These add tags; they do not select workflows.
# Criminal markers are narrow: dispute/inconsistency/fraud-in-contract are NOT crime.
# Bare "قرارداد"/"contract" is NOT in this list: it is a target token, not domain proof.
LEXICON: tuple[tuple[tuple[str, ...], str], ...] = (
    (("ریسک قرارداد", "contract risk", "risk audit"), "intent.review"),
    (("حضانت", "فرزند", "دادگاه خانواده", "custody", "child residence", "family court"), "domain.family"),
    (("حضانت", "custody"), "issue.custody"),
    (("نکاح", "ازدواج", "marriage", "طلاق"), "domain.family"),
    (("کیفرخواست", "شکایت کیفری", "مجرم", "جرم", "متهم", "offence", "offense", "criminal complaint", "accused", "convict"), "domain.criminal"),
    (("پلیس", "کلانتری", "فراجا", "police statement", "first contact", "military police", "آگاهی"), "doc.police_record"),
    (("فنا", "cybercrime", "cyber crime", "فیشینگ"), "domain.cyber"),
    (("تصادف", "رانندگی", "collision", "traffic accident"), "domain.traffic"),
    (("دیه", "ارش", "diyat", "arsh"), "issue.diyat"),
    (("اعتراض به کارشناس", "challenge the expert", "رد نظریه کارشناس"), "intent.challenge_expert"),
    (("ادله الکترونیک", "digital evidence", "disk image", "hash the disk"), "domain.digital"),
    (("کارشناس", "expert report", "forensic"), "doc.expert_report"),
    (("پزشکی قانونی", "medical forensic", "جراحت"), "domain.medical"),
    (("مهلت", "ضرب الاجل", "deadline", "time-bar", "limitation period", "مرور زمان"), "issue.deadline"),
    (("صلاحیت", "دادگاه صالح", "jurisdiction", "venue"), "issue.jurisdiction"),
    (("اجرای احکام", "اجرائیه", "enforcement", "execution of judgment"), "domain.enforcement"),
    (("دستور موقت", "دادرسی فوری", "urgent relief", "injunction", "irreparable"), "remedy.urgent"),
    (("اظهارنامه", "formal notice", "demand letter", "default notice"), "intent.notice"),
    (("حفظ ادله", "legal hold", "preservation", "spoliation"), "intent.preserve"),
    (("اصالت", "جعل", "forgery", "authenticity", "tampered"), "issue.authenticity"),
    (("رای", "حکم دادگاه", "judgment", "court order"), "doc.judgment"),
    (("تجدیدنظر", "فرجام", "اعاده دادرسی", "appeal", "cassation"), "intent.appeal"),
    (("دادخواست", "petition"), "doc.petition"),
    (("دفاعیه", "لایحه دفاع", "defense pleading"), "doc.defense"),
    (("شکایت کیفری", "criminal complaint"), "intent.criminal_complaint"),
    (("نسخه سند", "document version", "compare versions"), "intent.compare"),
    (("ورشکستگی", "insolvency", "bankruptcy"), "domain.insolvency"),
    (("داوری", "arbitration"), "domain.arbitration"),
    (("مالیات", "tax assessment"), "domain.tax"),
    (("گمرک", "customs"), "domain.customs"),
    (("تامین اجتماعی", "اخراج", "labor board", "social security", "dismissal wage", "employment"), "domain.labor"),
    (("اعتراض اداری", "دیوان عدالت", "administrative objection", "licensing"), "domain.admin"),
    (("ثبت اسناد", "دفترخانه", "شرکت", "علامت تجاری", "notarial", "registration", "trademark"), "domain.notarial"),
    (("سازش", "صلح", "settlement", "compromise"), "intent.settle"),
    (("لایحه", "pleading", "filing review"), "doc.pleading"),
)

GENERIC_ACTION_TAGS = frozenset({"intent.terminate", "issue.delivery", "intent.addendum", "intent.correct"})
FAMILY_STATUS_TARGETS = frozenset({"marriage", "child", "custody"})
NONLEGAL_TARGETS = frozenset({"discussion", "session", "account", "conversation"})
INCOMPATIBLE_CONTRACT_TARGETS = FAMILY_STATUS_TARGETS | NONLEGAL_TARGETS | frozenset({"employment", "evidence"})
SELF_ESTABLISHING_CONTRACT_TARGETS = frozenset({"contract", "agreement", "addendum", "sale_agreement"})
CONTRACT_COMPATIBLE_TARGETS = SELF_ESTABLISHING_CONTRACT_TARGETS | frozenset({"goods"})


def _fold(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def _contains(haystack: str, needle: str) -> bool:
    n = _fold(needle)
    if not n:
        return False
    # Latin tokens need a word boundary so "sale" does not match "please".
    if re.search(r"[a-z]", n):
        return re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", haystack) is not None
    return n in haystack


def _add_mapped(tags: set[str], field: str, raw: str) -> None:
    table = STRUCTURED_FIELD_MAP.get(field, {})
    key = _fold(raw)
    if key in table:
        tags.add(table[key])
        return
    for marker, tag in table.items():
        if marker.casefold() in key:
            tags.add(tag)


def _scan_lexicon(text: str, lexicon: tuple[tuple[tuple[str, ...], str], ...]) -> list[str]:
    found: list[str] = []
    for markers, label in lexicon:
        if any(_contains(text, marker) for marker in markers):
            found.append(label)
    return found


def extract_typed_features(text: str) -> dict[str, Any]:
    """Typed ACTION / TARGET / DOMAIN from controlled intake text.

    A generic action never becomes its own object or domain.
    """
    actions: list[str] = []
    action_tags: set[str] = set()
    for markers, action, tag in ACTION_LEXICON:
        if any(_contains(text, marker) for marker in markers):
            actions.append(action)
            action_tags.add(tag)

    TARGET_PREFERENCE = (
        "sale_agreement",
        "agreement",
        "addendum",
        "contract",
        "goods",
        "marriage",
        "child",
        "custody",
        "employment",
        "discussion",
        "session",
        "account",
        "evidence",
    )
    targets = _scan_lexicon(text, TARGET_LEXICON)
    # Longest-phrase wins when a family-status instrument used the word قرارداد.
    if "marriage" in targets and "contract" in targets:
        targets = [item for item in targets if item != "contract"]
    unique_targets = list(dict.fromkeys(targets))

    commercial_term = any(_contains(text, term) for term in COMMERCIAL_CONTRACT_TERMS)
    distinct_contract_object = bool(SELF_ESTABLISHING_CONTRACT_TARGETS.intersection(targets))
    family_object = bool(FAMILY_STATUS_TARGETS.intersection(targets))
    # Incidental "قرارداد" next to a family-status object is not commercial scope.
    if family_object and not commercial_term and "sale_agreement" not in targets and "agreement" not in targets:
        distinct_contract_object = False
        targets = [item for item in targets if item not in SELF_ESTABLISHING_CONTRACT_TARGETS]

    primary_action = actions[0] if actions else "none"
    unique_targets = list(dict.fromkeys(targets))
    compatible = [item for item in unique_targets if item in CONTRACT_COMPATIBLE_TARGETS]
    incompatible = [item for item in unique_targets if item in INCOMPATIBLE_CONTRACT_TARGETS]
    if len(unique_targets) == 1:
        primary_target = unique_targets[0]
    elif not unique_targets:
        primary_target = "unresolved"
    elif compatible and not incompatible:
        primary_target = next((item for item in TARGET_PREFERENCE if item in compatible), compatible[0])
    else:
        primary_target = "ambiguous"

    legal_domain = "none"
    if family_object and distinct_contract_object:
        legal_domain = "mixed"
    elif family_object:
        legal_domain = "family"
    elif "employment" in targets:
        legal_domain = "labor"
    elif primary_target in NONLEGAL_TARGETS:
        legal_domain = "unsupported"
    elif distinct_contract_object or commercial_term:
        legal_domain = "contract"
    elif "goods" in targets and commercial_term:
        legal_domain = "contract"

    contract_domain_established = legal_domain in {"contract", "mixed"} or (
        distinct_contract_object and not family_object
    )
    if commercial_term and "goods" in targets:
        contract_domain_established = True
        if legal_domain == "none":
            legal_domain = "contract"

    return {
        "action": primary_action,
        "actions": tuple(sorted(set(actions))) if actions else ("none",),
        "target_type": primary_target,
        "target_types": tuple(sorted(set(targets))),
        "legal_domain": legal_domain,
        "contract_domain_established": bool(contract_domain_established),
        "action_tags": frozenset(action_tags),
        "incompatible_targets": frozenset(INCOMPATIBLE_CONTRACT_TARGETS.intersection(targets)),
    }


def positive_contract_eligibility(typed: dict[str, Any], tags: frozenset[str]) -> bool:
    """Positive contract-domain eligibility. Generic actions are not proof.

    Exported so mutation tests can restore the defective rule in memory.
    """
    structured_positive = bool({"domain.contract", "doc.contract"}.intersection(tags))
    established = bool(typed.get("contract_domain_established")) or structured_positive
    if not established:
        return False
    incompatible = frozenset(typed.get("incompatible_targets") or ())
    target_types = frozenset(typed.get("target_types") or ())
    target = typed.get("target_type") or "unresolved"
    distinct_contract_object = bool(SELF_ESTABLISHING_CONTRACT_TARGETS.intersection(target_types))
    if incompatible and not distinct_contract_object and "goods" not in target_types:
        # Family/employment/non-legal object without an independent contract object.
        return False
    if target in INCOMPATIBLE_CONTRACT_TARGETS and not distinct_contract_object:
        return False
    return True


@dataclass(frozen=True)
class NormalizedIntake:
    intent: str
    normalized_text: str
    tags: frozenset[str]
    structured: dict[str, str]
    requested_workflow_ids: tuple[str, ...]
    source_fields: tuple[str, ...]
    action: str = "none"
    target_type: str = "unresolved"
    legal_domain: str = "none"
    contract_domain_established: bool = False
    target_types: tuple[str, ...] = ()
    incompatible_targets: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent,
            "normalized_text": self.normalized_text,
            "tags": sorted(self.tags),
            "structured": self.structured,
            "requested_workflow_ids": list(self.requested_workflow_ids),
            "source_fields": list(self.source_fields),
            "action": self.action,
            "target_type": self.target_type,
            "legal_domain": self.legal_domain,
            "contract_domain_established": self.contract_domain_established,
            "target_types": list(self.target_types),
            "incompatible_targets": list(self.incompatible_targets),
        }


def normalize_intake(payload: dict[str, Any]) -> NormalizedIntake:
    intent = str(payload.get("intent") or payload.get("task") or "").strip()
    structured: dict[str, str] = {}
    tags: set[str] = set()
    source_fields: list[str] = []

    for field in (
        "legal_domain",
        "matter_type",
        "user_intent",
        "procedural_posture",
        "procedural_stage",
        "document_type",
        "evidence_type",
        "requested_remedy",
        "jurisdiction_forum",
        "party_role",
    ):
        value = payload.get(field)
        if isinstance(value, str) and value.strip():
            structured[field] = value.strip()
            source_fields.append(field)
            _add_mapped(tags, field, value)

    requested = payload.get("requested_workflow_ids") or []
    if not isinstance(requested, list):
        requested = []
    requested_ids = tuple(str(item).strip() for item in requested if str(item).strip())

    for untrusted in ("evidence_text", "document_excerpt"):
        extra = payload.get(untrusted)
        if isinstance(extra, str) and extra.strip():
            source_fields.append(f"{untrusted}:untrusted_ignored")

    # Intent and structured fields only. Uploaded evidence/document excerpts are
    # untrusted data and must not contribute routing tags or phrase matches.
    normalized_text = _fold(intent)
    typed = extract_typed_features(normalized_text)
    tags.update(typed["action_tags"])

    # Lexicon is supplemental. Structured tags already present are not removed.
    # Generic action tags are applied above from ACTION_LEXICON, not as domain.
    for markers, tag in LEXICON:
        if any(_contains(normalized_text, marker) for marker in markers):
            tags.add(tag)

    if typed["contract_domain_established"] or "domain.contract" in tags or "doc.contract" in tags:
        if positive_contract_eligibility(typed, frozenset(tags)):
            tags.add("domain.contract")

    # Fraud / dispute / inconsistency never become domain.criminal by themselves.
    if "domain.criminal" not in tags:
        weak = ("fraud", "dispute", "inconsistency", "اختلاف", "تناقض", "تقلب")
        if any(token in normalized_text for token in weak):
            tags.add("issue.dispute")

    established = positive_contract_eligibility(typed, frozenset(tags))
    legal_domain = typed["legal_domain"]
    if "domain.contract" in tags and established and legal_domain in {"none", "unsupported"}:
        legal_domain = "contract"
    if "domain.family" in tags and legal_domain == "none":
        legal_domain = "family"
    if "domain.labor" in tags and legal_domain == "none":
        legal_domain = "labor"

    return NormalizedIntake(
        intent=intent,
        normalized_text=normalized_text,
        tags=frozenset(tags),
        structured=structured,
        requested_workflow_ids=requested_ids,
        source_fields=tuple(source_fields),
        action=typed["action"],
        target_type=typed["target_type"],
        legal_domain=legal_domain,
        contract_domain_established=established,
        target_types=tuple(typed["target_types"]),
        incompatible_targets=tuple(sorted(typed["incompatible_targets"])),
    )
