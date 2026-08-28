"""Auditable deterministic Rule -> Elements -> Evidence -> Burden -> Position kernel."""
from __future__ import annotations
import hashlib, json, uuid
from iran_legal_agent.repository import CaseRepository, sha_json
from .contracts import ElementAssessment, PositionAssessment, PositionRequest
from .state import BurdenStatus, ElementStatus, EvidenceSufficiency, PositionStatus

class PositionKernel:
    VERSION = "1.0.0"
    def __init__(self, repository: CaseRepository, *, actor_class: str = "LEGAL_OPERATOR"):
        self.repository, self.actor_class = repository, actor_class

    def assess(self, request: PositionRequest) -> PositionAssessment:
        self.repository.get_case(request.case_id)
        task_hash = sha_json({"kind":"POSITION_KERNEL","case_id":request.case_id,"rule":request.rule_statement,"position_id":request.position_id})
        run_id = self.repository.create_run(request.case_id, task_hash, {"kind":"POSITION_KERNEL","version":self.VERSION})
        try:
            result = self._assess(request, run_id)
            aid = self.repository.record_audit(case_id=request.case_id, run_id=run_id, actor_class=self.actor_class, event_type="POSITION_KERNEL_ASSESSED", subject_id=result.position_id, details={"status":result.status.value,"authority_status":result.authority_status,"element_count":len(result.elements),"blocker_codes":[b["code"] for b in result.blockers],"external_action":False})
            result.audit_correlation_id = [aid]
            self.repository.update_run(run_id, request.case_id, "COMPLETED", {"position_status":result.status.value,"authority_status":result.authority_status,"blocker_codes":[b["code"] for b in result.blockers]})
            return result
        except Exception as exc:
            self.repository.record_audit(case_id=request.case_id, run_id=run_id, actor_class=self.actor_class, event_type="POSITION_KERNEL_FAILED_CLOSED", subject_id=request.position_id or None, details={"status":"FAIL_CLOSED","error_code":getattr(exc,"code",exc.__class__.__name__),"external_action":False})
            self.repository.update_run(run_id, request.case_id, "FAILED_CLOSED", {"error_code":getattr(exc,"code",exc.__class__.__name__)})
            raise

    def _assess(self, request: PositionRequest, run_id: str) -> PositionAssessment:
        blockers=[]
        if not request.rule_statement: blockers.append(self._b("RULE_STATEMENT_MISSING","rule statement is required"))
        if not request.elements: blockers.append(self._b("NO_REQUIRED_ELEMENTS","at least one legal element is required"))
        authority = self._authority_status(request, blockers)
        amap = {e.element_id:e for e in request.elements}
        assessed=[self._element(request.case_id,e) for e in request.elements]
        contradictions=self._contradictions(request, amap, assessed, blockers)
        counters=self._counterpositions(request, amap, assessed, blockers)
        status=self._position_status(authority, assessed, blockers)
        return PositionAssessment(request.position_id or "position_"+uuid.uuid4().hex, request.case_id, status, authority, assessed, contradictions, counters, blockers, self.repository.planner_state_version(request.case_id), self._fingerprint(request.case_id, request), run_id, [])

    def _authority_status(self, request, blockers):
        if request.rule_origin == "NOT_ASSESSED" or not request.authority_refs:
            blockers.append(self._b("RULE_PROVENANCE_MISSING","rule provenance and authority refs are required")); return "NOT_ASSESSED"
        records=[]
        for ref in request.authority_refs:
            r=self._record(request.case_id, ref, {"AUTHORITY","SOURCE_SNAPSHOT","CITATOR_RESULT"}, blockers, "AUTHORITY_REF_INVALID")
            if r: records.append(r)
        if len(records) != len(request.authority_refs): return "NOT_SUPPORTED"
        if request.currentness_required:
            citators=[r for r in records if self._rtype(r)=="CITATOR_RESULT" and str((r.payload or {}).get("status","")).upper() in {"VERIFIED_CURRENT","GOOD_LAW","COMPLETE"}]
            snapshots=[r for r in records if self._rtype(r)=="SOURCE_SNAPSHOT" and self._state(r)=="CURRENT"]
            authorities=[r for r in records if self._rtype(r)=="AUTHORITY" and self._state(r)=="CURRENT"]
            if not (citators and snapshots and authorities):
                blockers.append(self._b("CURRENTNESS_VERIFICATION_REQUIRED","current-law position requires current authority, snapshot and Citator evidence")); return "NOT_ASSESSED"
            return "VERIFIED_CURRENT"
        return "SOURCE_SUPPORTED"

    def _element(self, case_id, spec):
        if not spec.applicable:
            return ElementAssessment(spec.element_id,spec.requirement,ElementStatus.NOT_APPLICABLE,spec.burden_owner,BurdenStatus.NOT_ASSESSED,EvidenceSufficiency.NOT_ASSESSED,list(spec.fact_refs),list(spec.evidence_refs),list(spec.inference_run_ids))
        blockers=[]
        facts=[self._record(case_id,r,{"FACT"},blockers,"FACT_REF_INVALID") for r in spec.fact_refs]
        evidence=[self._record(case_id,r,{"EVIDENCE"},blockers,"EVIDENCE_REF_INVALID") for r in spec.evidence_refs]
        for run_id in spec.inference_run_ids:
            try:
                run=self.repository.get_run(run_id,case_id)
                result=run.get("result") or {}
                if str(run.get("status"))!="COMPLETED" or result.get("label")!="INFERENCE" or result.get("policy_decision")!="ALLOW":
                    blockers.append(self._b("INFERENCE_REF_NOT_GOVERNED","inference reference is not a completed governed INFERENCE"))
            except Exception:
                blockers.append(self._b("INFERENCE_REF_INVALID","inference run is unavailable in this case"))
        if blockers:
            return ElementAssessment(spec.element_id,spec.requirement,ElementStatus.BLOCKED,spec.burden_owner,BurdenStatus.NOT_ASSESSED,EvidenceSufficiency.NOT_ASSESSED,list(spec.fact_refs),list(spec.evidence_refs),list(spec.inference_run_ids),blockers)
        if not facts or not evidence:
            return ElementAssessment(spec.element_id,spec.requirement,ElementStatus.MISSING,spec.burden_owner,BurdenStatus.NOT_SATISFIED,EvidenceSufficiency.INSUFFICIENT,list(spec.fact_refs),list(spec.evidence_refs),list(spec.inference_run_ids))
        return ElementAssessment(spec.element_id,spec.requirement,ElementStatus.SUPPORTED,spec.burden_owner,BurdenStatus.SATISFIED,EvidenceSufficiency.SUFFICIENT,list(spec.fact_refs),list(spec.evidence_refs),list(spec.inference_run_ids))

    def _contradictions(self, request, element_map, assessments, blockers):
        out=[]; by_id={a.element_id:a for a in assessments}
        for c in request.contradictions:
            local=[]
            self._record(request.case_id,c.left_ref,{"FACT","EVIDENCE"},local,"CONTRADICTION_REF_INVALID")
            self._record(request.case_id,c.right_ref,{"FACT","EVIDENCE"},local,"CONTRADICTION_REF_INVALID")
            unknown=[eid for eid in c.contested_element_ids if eid not in element_map]
            if unknown: local.append(self._b("CONTRADICTION_ELEMENT_UNKNOWN","contradiction targets an unknown element"))
            if local: blockers.extend(local)
            elif not c.resolved:
                for eid in c.contested_element_ids:
                    a=by_id[eid]
                    if a.status not in {ElementStatus.BLOCKED,ElementStatus.NOT_APPLICABLE}:
                        a.status=ElementStatus.DISPUTED; a.burden_status=BurdenStatus.DISPUTED; a.disputes.append(self._b("UNRESOLVED_CONTRADICTION","contradiction disputes support but proves no falsity or liability"))
            out.append({"contradiction_id":c.contradiction_id,"resolved":c.resolved,"contested_element_ids":list(c.contested_element_ids),"blockers":local})
        return out

    def _counterpositions(self, request, element_map, assessments, blockers):
        out=[]; by_id={a.element_id:a for a in assessments}
        for c in request.counterpositions:
            local=[]; valid_evidence=0; valid_inference=0
            for ref in c.evidence_refs:
                if self._record(request.case_id,ref,{"EVIDENCE"},local,"COUNTERPOSITION_EVIDENCE_INVALID"): valid_evidence+=1
            for rid in c.inference_run_ids:
                try:
                    run=self.repository.get_run(rid,request.case_id); res=run.get("result") or {}
                    if run.get("status")=="COMPLETED" and res.get("label")=="INFERENCE" and res.get("policy_decision")=="ALLOW": valid_inference+=1
                    else: local.append(self._b("COUNTERPOSITION_INFERENCE_NOT_GOVERNED","counterposition inference is not governed"))
                except Exception: local.append(self._b("COUNTERPOSITION_INFERENCE_INVALID","counterposition inference run unavailable"))
            unknown=[eid for eid in c.contested_element_ids if eid not in element_map]
            if unknown: local.append(self._b("COUNTERPOSITION_ELEMENT_UNKNOWN","counterposition targets an unknown element"))
            status="BLOCKED" if local else ("SUPPORTED" if valid_evidence else ("INFERENCE_ONLY" if valid_inference else "NOT_SUPPORTED"))
            if status=="SUPPORTED":
                for eid in c.contested_element_ids:
                    a=by_id[eid]
                    if a.status not in {ElementStatus.BLOCKED,ElementStatus.NOT_APPLICABLE}:
                        a.status=ElementStatus.DISPUTED; a.burden_status=BurdenStatus.DISPUTED; a.disputes.append(self._b("SUPPORTED_COUNTERPOSITION","supported counterposition disputes this element"))
            if local: blockers.extend(local)
            out.append({"counterposition_id":c.counterposition_id,"status":status,"contested_element_ids":list(c.contested_element_ids),"evidence_refs":list(c.evidence_refs),"inference_run_ids":list(c.inference_run_ids),"blockers":local})
        return out

    def _position_status(self, authority, assessments, blockers):
        if blockers or authority in {"NOT_ASSESSED","NOT_SUPPORTED"}: return PositionStatus.BLOCKED
        applicable=[a for a in assessments if a.status!=ElementStatus.NOT_APPLICABLE]
        if not applicable: return PositionStatus.BLOCKED
        if any(a.status==ElementStatus.BLOCKED for a in applicable): return PositionStatus.BLOCKED
        supported=sum(a.status==ElementStatus.SUPPORTED for a in applicable)
        if supported==len(applicable): return PositionStatus.SUPPORTED
        if supported: return PositionStatus.PARTIALLY_SUPPORTED
        return PositionStatus.NOT_SUPPORTED

    def _record(self, case_id, ref, allowed, blockers, code):
        try:
            record=self.repository.get_record(case_id,ref)
            if self._rtype(record) not in allowed or self._state(record) in {"BLOCKED","INVALID","STALE","SUPERSEDED"}:
                blockers.append(self._b(code,"reference has an invalid type or state")); return None
            return record
        except Exception:
            blockers.append(self._b(code,"reference is unavailable in the requested case scope")); return None

    def _fingerprint(self, case_id, request):
        parts=[]
        refs=set(request.authority_refs)
        for e in request.elements: refs.update(e.fact_refs); refs.update(e.evidence_refs)
        for c in request.contradictions: refs.add(c.left_ref); refs.add(c.right_ref)
        for c in request.counterpositions: refs.update(c.evidence_refs)
        for ref in sorted(refs):
            try: parts.append(ref+":"+self.repository.get_record(case_id,ref).content_hash)
            except Exception: parts.append(ref+":UNRESOLVED")
        for rid in sorted({r for e in request.elements for r in e.inference_run_ids} | {r for c in request.counterpositions for r in c.inference_run_ids}):
            try: parts.append(rid+":"+sha_json(self.repository.get_run(rid,case_id)))
            except Exception: parts.append(rid+":UNRESOLVED")
        return hashlib.sha256("\n".join(parts).encode()).hexdigest()

    @staticmethod
    def _rtype(record): return str(getattr(record.record_type,"value",record.record_type))
    @staticmethod
    def _state(record): return str(getattr(record.state,"value",record.state))
    @staticmethod
    def _b(code,message): return {"code":code,"message":message}
