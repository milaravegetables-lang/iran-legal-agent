from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path
from case_graph import graph_contract, reciprocal_signal, required_source_families, validate_case_graph, validate_source_family_usage
from case_archive import CaseArchive, OBSERVATION_COMPLETE
from source_handle_evidence import SourceHandleEvidence
from semantic_graph_v2 import semantic_graph_v2_contract, validate_semantic_graph_v2
from civil_enforcement import civil_enforcement_contract, validate_civil_enforcement
from case_ingest import case_ingest_contract
from matter_topology import matter_topology_contract

ALLOWED_DISPOSITIONS = {"APPLICABLE", "UNCERTAIN", "NOT_APPLICABLE"}
MATRIX_FIELDS = ["facts", "elements", "evidence", "burden", "procedure", "jurisdiction", "remedies", "defenses", "currentness", "source_gaps"]
CORE_LENS_IDS = {*(f"L{i:02d}" for i in range(1,12)), "L26", "L27", "L28", "L31", "L32", "L33", "L34", "L37", "L38", "L39", "L40"}
UNIVERSAL_LENSES = [
    ("L01", "question_scope"), ("L02", "actors_entities_identity"), ("L03", "standing_capacity_representation"),
    ("L04", "chronology"), ("L05", "undisputed_vs_disputed_facts"), ("L06", "facts_vs_allegations_vs_inferences"),
    ("L07", "evidence_inventory"), ("L08", "authenticity_integrity_chain_of_custody"), ("L09", "digital_evidence"),
    ("L10", "burden_and_standard_of_proof"), ("L11", "alternative_legal_characterizations"), ("L12", "civil_private_law"),
    ("L13", "criminal_law"), ("L14", "administrative_public_law"), ("L15", "military_special_jurisdiction"),
    ("L16", "commercial_company_banking_insolvency"), ("L17", "family_personal_status"), ("L18", "labor_social_tax_customs"),
    ("L19", "medical_forensic_diyat"), ("L20", "cyber_privacy_ip_media"), ("L21", "property_registration"),
    ("L22", "expert_evidence_methodology"), ("L23", "causation"), ("L24", "damages_compensation_remedies"),
    ("L25", "insurance_third_party_liability"), ("L26", "jurisdiction_venue_competence"), ("L27", "procedural_posture"),
    ("L28", "deadlines_limitation_service"), ("L29", "urgent_interim_protective_measures"), ("L30", "enforcement_collectability_asset_tracing"),
    ("L31", "counterclaims_defenses_counterposition"), ("L32", "counter_authority_exceptions"), ("L33", "temporal_validity_currentness"),
    ("L34", "source_authority_provenance"), ("L35", "cross_border_conflicts"), ("L36", "settlement_adr"),
    ("L37", "strategy_sequence_dependencies"), ("L38", "risks_unknowns_missing_documents"), ("L39", "human_live_gates"),
    ("L40", "single_blocker_and_next_safe_step"),
]

class DirectorError(RuntimeError): pass

CANONICAL_WORKFLOW_REL = Path("stages/iran-legal-gate0-position-recomposition-candidate/runtime/vendor/legal-core/v2.0.0-rc2/iran-legal-system-director/manifests/workflow-registry.json")
CANONICAL_WORKFLOW_SHA256 = "39402c8b806d03449cf900d5cdd5ba072e902665b06d9c4c1e0c091fb719c41b"
CANONICAL_WORKFLOW_SCHEMA = "2.0.0-rc2"
CANONICAL_WORKFLOW_COUNT = 48
WORKFLOW_BINDING_REL = Path("workspace/runtime/workflow-evidence-map.json")

def _sha_bytes(data: bytes) -> str: return hashlib.sha256(data).hexdigest()
def _json_bytes(obj) -> bytes: return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
def _nonempty(v) -> bool: return isinstance(v, str) and bool(v.strip())

class CaseDirector:
    def __init__(self, repo_root: Path):
        self.root = repo_root.resolve()
        self.candidate = self.root / "stages/iran-legal-gate0-position-recomposition-candidate"
        self.skill = self.candidate / "runtime/vendor/legal-core/v2.0.0-rc2/iran-legal-system-director"
        self.manifests = self.skill / "manifests"
        self.sources_root = self.root / "workspace/project-sources"
        self.coverage_path = self.manifests / "coverage-registry.json"
        self.workflow_path = self.manifests / "workflow-registry.json"
        self.workflow_binding_path = self.root / WORKFLOW_BINDING_REL
        self._validate_workflow_binding()
        self._case_archive = None
        self._source_handle_evidence = None
        self.source_family_path = Path(__file__).with_name("source-family-overlay.json")
        self.coverage = json.loads(self.coverage_path.read_text(encoding="utf-8"))["coverageRecords"]
        self.workflows = json.loads(self.workflow_path.read_text(encoding="utf-8"))["workflows"]
        self.source_family_overlay = json.loads(self.source_family_path.read_text(encoding="utf-8"))
        if len(self.coverage) != 80 or len(self.workflows) != 48:
            raise DirectorError(f"REGISTRY_IDENTITY_MISMATCH coverage={len(self.coverage)} workflows={len(self.workflows)}")
        self.coverage_by_id = {x["COVERAGE-ID"]: x for x in self.coverage}
        self.workflow_by_id = {x["WORKFLOW-ID"]: x for x in self.workflows}


    def _validate_workflow_binding(self):
        errors = []
        expected = (self.root / CANONICAL_WORKFLOW_REL).resolve()
        if self.workflow_path.resolve() != expected:
            errors.append("CANONICAL_PATH_INTERNAL_MISMATCH")
        if not expected.is_file():
            errors.append("CANONICAL_REGISTRY_MISSING")
        if not self.workflow_binding_path.is_file():
            errors.append("WORKFLOW_BINDING_MANIFEST_MISSING")
        if errors:
            raise DirectorError("WORKFLOW_REGISTRY_BINDING_FAILED:" + ",".join(errors))
        actual_sha = _sha_bytes(expected.read_bytes())
        if actual_sha != CANONICAL_WORKFLOW_SHA256:
            errors.append("CANONICAL_REGISTRY_SHA_MISMATCH")
        data = json.loads(expected.read_text(encoding="utf-8"))
        workflows = data.get("workflows")
        if data.get("schemaVersion") != CANONICAL_WORKFLOW_SCHEMA:
            errors.append("CANONICAL_REGISTRY_SCHEMA_MISMATCH")
        if data.get("workflowCount") != CANONICAL_WORKFLOW_COUNT or not isinstance(workflows, list) or len(workflows) != CANONICAL_WORKFLOW_COUNT:
            errors.append("CANONICAL_REGISTRY_COUNT_MISMATCH")
        ids = [x.get("WORKFLOW-ID") for x in workflows or [] if isinstance(x, dict)]
        if len(ids) != CANONICAL_WORKFLOW_COUNT or len(set(ids)) != CANONICAL_WORKFLOW_COUNT or not all(isinstance(x, str) and x for x in ids):
            errors.append("CANONICAL_WORKFLOW_IDS_INVALID")
        binding = json.loads(self.workflow_binding_path.read_text(encoding="utf-8"))
        declared = binding.get("canonical_registry", {})
        if declared.get("path") != CANONICAL_WORKFLOW_REL.as_posix():
            errors.append("BINDING_CANONICAL_PATH_MISMATCH")
        if declared.get("sha256") != CANONICAL_WORKFLOW_SHA256:
            errors.append("BINDING_CANONICAL_SHA_MISMATCH")
        if declared.get("schema_version") != CANONICAL_WORKFLOW_SCHEMA or declared.get("workflow_count") != CANONICAL_WORKFLOW_COUNT:
            errors.append("BINDING_CANONICAL_IDENTITY_MISMATCH")
        if binding.get("single_source_of_truth") is not True or binding.get("workspace_only_behavior") != "FAIL_CLOSED_IF_CANONICAL_REGISTRY_UNAVAILABLE_OR_MISMATCHED":
            errors.append("BINDING_FAIL_CLOSED_CONTRACT_MISMATCH")
        if errors:
            raise DirectorError("WORKFLOW_REGISTRY_BINDING_FAILED:" + ",".join(errors))

    def _archive(self):
        if self._case_archive is None:
            self._case_archive = CaseArchive(self.root)
        return self._case_archive

    def local_case_inventory(self):
        return self._archive().inventory()

    def _source_handles(self):
        if self._source_handle_evidence is None:
            self._source_handle_evidence = SourceHandleEvidence(self.sources_root, self.skill)
        return self._source_handle_evidence

    def _source_handle_packet(self, request):
        if not isinstance(request, dict): raise DirectorError('SOURCE_HANDLE_REQUEST_OBJECT_REQUIRED')
        forbidden = {'reference','path','source_reference','canonical_source_path','absolute_path'}
        if any(key in request for key in forbidden): raise DirectorError('SOURCE_HANDLE_RAW_SOURCE_IDENTITY_FORBIDDEN')
        coverage_ids=request.get('coverage_ids'); workflow_ids=request.get('workflow_ids')
        if not isinstance(coverage_ids,list) or not all(isinstance(x,str) and x for x in coverage_ids): raise DirectorError('SOURCE_HANDLE_COVERAGE_IDS_INVALID')
        if not isinstance(workflow_ids,list) or not all(isinstance(x,str) and x for x in workflow_ids): raise DirectorError('SOURCE_HANDLE_WORKFLOW_IDS_INVALID')
        if len(coverage_ids)!=len(set(coverage_ids)): raise DirectorError('SOURCE_HANDLE_COVERAGE_IDS_DUPLICATE')
        if len(workflow_ids)!=len(set(workflow_ids)): raise DirectorError('SOURCE_HANDLE_WORKFLOW_IDS_DUPLICATE')
        packet=self.source_packet(coverage_ids,workflow_ids)
        return coverage_ids,workflow_ids,packet['source_files']

    def source_handle_catalog(self, request):
        c,w,records=self._source_handle_packet(request)
        return self._source_handles().catalog(c,w,records)

    def source_handle_snapshot(self, request):
        c,w,records=self._source_handle_packet(request)
        return self._source_handles().snapshot(c,w,records,request.get('source_handle_id'),request.get('include_text',True))

    def source_handle_find(self, request):
        c,w,records=self._source_handle_packet(request)
        return self._source_handles().find(c,w,records,request.get('source_handle_id'),request.get('needle'))

    def source_handle_verify(self, request):
        c,w,records=self._source_handle_packet(request)
        return self._source_handles().verify(c,w,records,request.get('span'))

    def registry_identity(self):
        return {
            "coverage_count": len(self.coverage), "workflow_count": len(self.workflows),
            "coverage_sha256": _sha_bytes(self.coverage_path.read_bytes()),
            "workflow_sha256": _sha_bytes(self.workflow_path.read_bytes()),
            "source_family_count": len(self.source_family_overlay.get("source_families", [])),
            "source_family_sha256": _sha_bytes(self.source_family_path.read_bytes()),
        }

    def case_review_plan(self, case_text: str):
        if not _nonempty(case_text): raise DirectorError("CASE_TEXT_REQUIRED")
        coverage_catalog = [{
            "coverage_id": x["COVERAGE-ID"], "domain": x["DOMAIN"], "subdomain": x["SUBDOMAIN"],
            "status": x["STATUS"], "depth": x["DEPTH"], "live_source_dependency": x["LIVE-SOURCE-DEPENDENCY"],
            "sources": x["CURRENT-SOURCE/REFERENCE"], "known_gaps": x["KNOWN-GAPS"],
            "risk_if_misclassified": x["RISK-IF-MISCLASSIFIED"],
        } for x in self.coverage]
        workflow_catalog = [{
            "workflow_id": x["WORKFLOW-ID"], "title": x["TITLE"], "trigger": x["TRIGGER"],
            "supported_domains": x["SUPPORTED-DOMAINS"], "required_inputs": x["REQUIRED-INPUTS"],
            "required_source_classes": x["REQUIRED-SOURCE-CLASSES"], "completion_contract": x["COMPLETION-CONTRACT"],
            "fail_closed_rule": x["FAIL-CLOSED-RULE"],
        } for x in self.workflows]
        inventory = self._archive().prepare_inbox()
        base = {
            "protocol_version": "1.3.0", "case_sha256": _sha_bytes(case_text.encode("utf-8")),
            "registry_identity": self.registry_identity(),
            "local_case_inventory": inventory,
            "local_evidence_contract": {
                "archive_search_required": True,
                "all_inbox_evidence_files_must_be_screened": True,
                "filename_only_classification_forbidden": True,
                "every_inbox_screen_requires_immutable_snapshot": True,
                "every_inbox_screen_requires_snapshot_observation": True,
                "text_snapshot_requires_recorded_retrieval": True,
                "text_snapshot_requires_full_unit_assessment": True,
                "unit_assessment_identity_binds_plan_retrieval_hash_and_range": True,
                "live_file_receipt_authority_forbidden": True,
                "unreadable_or_unresolved_material_blocks_final": True,
                "relevant_archive_case_state_must_be_sha_bound": True,
                "raw_intake_bytes_must_remain_preserved": True,
                "processed_raw_intake_may_move_only_via_hash_bound_ingest_receipt": True,
                "unresolved_assignment_must_not_mutate_case": True,
            },
            "universal_lenses": [{"lens_id": i, "name": n, "required": True} for i,n in UNIVERSAL_LENSES],
            "coverage_catalog": coverage_catalog, "workflow_catalog": workflow_catalog,
            "coverage_matrix_fields": MATRIX_FIELDS,
            "reciprocal_signal": reciprocal_signal(case_text),
            "case_graph_contract": graph_contract(),
            "semantic_graph_v2_contract": semantic_graph_v2_contract(),
            "civil_enforcement_contract": civil_enforcement_contract(),
            "intelligent_case_ingest_contract": case_ingest_contract(),
            "matter_topology_contract": matter_topology_contract(),
            "source_family_catalog": self.source_family_overlay.get("source_families", []),
            "required_final_fields": ["facts_vs_allegations", "strongest_position", "strongest_counterposition", "burden_and_evidence", "procedure_and_jurisdiction", "remedies_and_enforcement", "currentness", "source_gaps", "single_blocker", "next_safe_step", "main_claim_summary", "reciprocal_claim_summary", "defense_to_main", "defense_to_reciprocal", "cross_proceeding_risks", "claim_proceeding_map", "source_family_status"],
            "execution_protocol": [
                "Before substantive analysis, search the private case archive and screen every active evidence file in INBOX. Do not classify by filename alone.",
                "After content review, use the Intelligent Case Ingest contract for deterministic assignment, archive numbering, categorized immutable storage and attributed-statement capture. Ambiguous assignment remains UNRESOLVED and must not mutate a case.",
                "Every case disposition must bind to one proceeding under one Matter. Person/entity identity is stable while party role is proceeding-scoped; related criminal, civil, appeal, enforcement and judge-discipline paths remain separate proceedings connected by explicit relations.",
                "Before this plan is emitted, the Director captures every INBOX file into a private immutable snapshot and observes that snapshot. Screen only the snapshot/observation IDs bound in this plan; live-file receipts are forbidden.",
                "For every text-complete snapshot call archive_retrieve_snapshot_text. The Director records a Plan-bound retrieval receipt and returns content-bound review units covering 100% of characters. Each assessment key binds Plan hash, retrieval ID, unit hash and range; assess every returned unit. Missing/replayed units or inconsistent file disposition fail validation.",
                "For each relevant archived case, bind the exact CASE.json and CASE.md SHA-256 values from this plan. Any later archive/INBOX mutation makes this plan stale.",
                "Screen all 80 coverage records; none may be omitted.",
                "For each APPLICABLE or UNCERTAIN coverage record complete all 10 matrix fields.",
                "Screen all 48 workflows; none may be omitted.",
                "Build party, proceeding, claim and defense registries. A reciprocal complaint/claim is a separate claim direction, not a generic counter-position.",
                "When reciprocal status is PRESENT, include MAIN and RECIPROCAL claims, role reversal, defenses to each, and all cross-proceeding interaction dimensions.",
                "Build semantic_graph_v2 for every registered claim. Trace each claim through elements, facts, evidence/counterevidence and authority; unsupported/unresolved is explicit and does not mean proven.",
                "Local legal-source authority must use a Director-issued Source Handle span token and remains pending current official-law verification.",
                "Call source_packet for every APPLICABLE/UNCERTAIN coverage and workflow selection, then read every returned existing source file before substantive conclusions.",
                "Address all 40 universal lenses; use NOT_APPLICABLE/PENDING explicitly instead of silence.",
                "Submit the structured analysis to analysis_validate. Do not present a final case conclusion unless complete=true.",
            ],
        }
        base["plan_hash"] = _sha_bytes(_json_bytes(base))
        return base

    def _resolve_source(self, ref: str):
        candidates = []
        if ref.startswith("references/"):
            candidates.append(self.skill / ref)
        else:
            candidates.append(self.sources_root / Path(ref).name)
            candidates.append(self.skill / ref)
        for p in candidates:
            if p.exists() and p.is_file():
                return {"reference": ref, "exists": True, "path": str(p.resolve()), "sha256": _sha_bytes(p.read_bytes())}
        return {"reference": ref, "exists": False, "path": None, "sha256": None}

    def source_packet(self, coverage_ids, workflow_ids):
        unknown_c = sorted(set(coverage_ids) - self.coverage_by_id.keys())
        unknown_w = sorted(set(workflow_ids) - self.workflow_by_id.keys())
        if unknown_c or unknown_w: raise DirectorError(f"UNKNOWN_IDS coverage={unknown_c} workflows={unknown_w}")
        refs, gaps, wf_classes = [], [], []
        for cid in coverage_ids:
            rec = self.coverage_by_id[cid]
            refs.extend(rec["CURRENT-SOURCE/REFERENCE"])
            gaps.append({"coverage_id": cid, "known_gaps": rec["KNOWN-GAPS"], "live_source_dependency": rec["LIVE-SOURCE-DEPENDENCY"], "status": rec["STATUS"]})
        for wid in workflow_ids:
            wf = self.workflow_by_id[wid]
            wf_classes.append({"workflow_id": wid, "required_source_classes": wf["REQUIRED-SOURCE-CLASSES"], "completion_contract": wf["COMPLETION-CONTRACT"], "fail_closed_rule": wf["FAIL-CLOSED-RULE"]})
        unique = []
        for r in refs:
            if r not in unique: unique.append(r)
        files = [self._resolve_source(r) for r in unique]
        families = required_source_families(self.source_family_overlay, coverage_ids)
        return {"coverage_ids": coverage_ids, "workflow_ids": workflow_ids, "source_files": files, "coverage_gaps": gaps, "workflow_requirements": wf_classes, "source_family_requirements": families, "all_sources_exist": all(x["exists"] for x in files)}

    def analysis_validate(self, plan, analysis):
        expected = self.case_review_plan(analysis.get("case_text", ""))
        errors, warnings = [], []
        if plan.get("plan_hash") != expected["plan_hash"]: errors.append("PLAN_HASH_MISMATCH")
        inventory = expected.get("local_case_inventory", {})
        pre = analysis.get("local_case_preflight")
        if not isinstance(pre, dict):
            errors.append("LOCAL_CASE_PREFLIGHT_MISSING")
        else:
            if pre.get("inventory_sha256") != inventory.get("inventory_sha256"):
                errors.append("LOCAL_CASE_INVENTORY_HASH_MISMATCH")
            if pre.get("archive_search_performed") is not True:
                errors.append("LOCAL_ARCHIVE_NOT_SEARCHED")
            queries = pre.get("archive_search_queries")
            if not isinstance(queries, list):
                errors.append("LOCAL_ARCHIVE_SEARCH_QUERIES_MISSING")
            elif inventory.get("case_archives") and not any(_nonempty(x) for x in queries):
                errors.append("LOCAL_ARCHIVE_SEARCH_QUERY_REQUIRED")
            relevant_case_ids = pre.get("relevant_case_ids")
            archive_reads = pre.get("archive_case_reads")
            if not isinstance(relevant_case_ids, list):
                errors.append("LOCAL_RELEVANT_CASE_IDS_MISSING"); relevant_case_ids = []
            if not isinstance(archive_reads, dict):
                errors.append("LOCAL_ARCHIVE_CASE_READS_MISSING"); archive_reads = {}
            case_map = {x.get("case_id"): x for x in inventory.get("case_archives", []) if isinstance(x, dict)}
            for cid in relevant_case_ids:
                rec = case_map.get(cid); read = archive_reads.get(cid)
                if not rec:
                    errors.append(f"LOCAL_ARCHIVE_UNKNOWN_CASE:{cid}"); continue
                if not isinstance(read, dict):
                    errors.append(f"LOCAL_ARCHIVE_MATCH_NOT_READ:{cid}"); continue
                if read.get("case_json_sha256") != rec.get("case_json", {}).get("sha256") or read.get("case_md_sha256") != rec.get("case_md", {}).get("sha256"):
                    errors.append(f"LOCAL_ARCHIVE_CASE_HASH_MISMATCH:{cid}")
            screens = pre.get("inbox_screen")
            if not isinstance(screens, dict):
                errors.append("LOCAL_INBOX_SCREEN_MISSING"); screens = {}
            inbox = {x.get("relative_path"): x for x in inventory.get("inbox_files", []) if isinstance(x, dict)}
            if set(screens) != set(inbox):
                for rp in sorted(set(inbox) - set(screens)): errors.append(f"LOCAL_INBOX_FILE_UNSCREENED:{rp}")
                for rp in sorted(set(screens) - set(inbox)): errors.append(f"LOCAL_INBOX_SCREEN_UNKNOWN_FILE:{rp}")
            for rp, frec in inbox.items():
                item = screens.get(rp)
                if not isinstance(item, dict): continue
                disp = item.get("disposition")
                if disp not in {"RELEVANT", "NOT_RELEVANT", "UNRESOLVED"}: errors.append(f"LOCAL_INBOX_BAD_DISPOSITION:{rp}")
                if not _nonempty(item.get("reason")): errors.append(f"LOCAL_INBOX_REASON_MISSING:{rp}")
                if frec.get("snapshot_current") is not True:
                    errors.append(f"LOCAL_INBOX_SNAPSHOT_NOT_CURRENT:{rp}")
                sid=item.get("snapshot_id"); oid=item.get("observation_id")
                if sid != frec.get("snapshot_id"):
                    errors.append(f"LOCAL_INBOX_SNAPSHOT_BINDING_MISMATCH:{rp}")
                if oid != frec.get("observation_id"):
                    errors.append(f"LOCAL_INBOX_OBSERVATION_BINDING_MISMATCH:{rp}")
                if frec.get("snapshot_sha256") != frec.get("sha256"):
                    errors.append(f"LOCAL_INBOX_SNAPSHOT_HASH_MISMATCH:{rp}")
                if frec.get("observation_status") != OBSERVATION_COMPLETE:
                    errors.append(f"LOCAL_INBOX_CONTENT_NOT_FULLY_READ:{rp}:{frec.get('observation_status')}")
                else:
                    retrieval_id=item.get("retrieval_id")
                    if not _nonempty(retrieval_id):
                        errors.append(f"LOCAL_INBOX_TEXT_RETRIEVAL_MISSING:{rp}")
                    else:
                        vr=self._archive().verify_text_retrieval(retrieval_id, expected.get("plan_hash"))
                        if not vr.get("ok"):
                            errors.append(f"LOCAL_INBOX_TEXT_RETRIEVAL_INVALID:{rp}:{vr.get('error')}")
                        else:
                            ret=vr.get("retrieval",{})
                            if ret.get("snapshot_id")!=frec.get("snapshot_id") or ret.get("observation_id")!=frec.get("observation_id") or ret.get("snapshot_sha256")!=frec.get("snapshot_sha256") or ret.get("text_sha256")!=frec.get("text_sha256"):
                                errors.append(f"LOCAL_INBOX_TEXT_RETRIEVAL_BINDING_MISMATCH:{rp}")
                            required=vr.get("required_assessments",{})
                            assessments=item.get("unit_assessments")
                            if not isinstance(assessments,dict):
                                errors.append(f"LOCAL_INBOX_UNIT_ASSESSMENTS_MISSING:{rp}"); assessments={}
                            if set(assessments)!=set(required):
                                for key in sorted(set(required)-set(assessments)): errors.append(f"LOCAL_INBOX_UNIT_UNREVIEWED:{rp}:{key}")
                                for key in sorted(set(assessments)-set(required)): errors.append(f"LOCAL_INBOX_UNIT_UNKNOWN:{rp}:{key}")
                            unit_disps=[]
                            for key,meta in required.items():
                                a=assessments.get(key)
                                if not isinstance(a,dict):
                                    errors.append(f"LOCAL_INBOX_UNIT_ASSESSMENT_TYPE_INVALID:{rp}:{key}")
                                    continue
                                if a.get("plan_hash")!=expected.get("plan_hash") or a.get("retrieval_id")!=retrieval_id or a.get("unit_id")!=meta.get("unit_id") or a.get("unit_sha256")!=meta.get("sha256") or a.get("start")!=meta.get("start") or a.get("end")!=meta.get("end"):
                                    errors.append(f"LOCAL_INBOX_UNIT_BINDING_MISMATCH:{rp}:{key}")
                                ud=a.get("disposition")
                                if ud not in {"RELEVANT","NOT_RELEVANT","UNRESOLVED"}: errors.append(f"LOCAL_INBOX_UNIT_BAD_DISPOSITION:{rp}:{key}")
                                else: unit_disps.append(ud)
                                if not _nonempty(a.get("analysis")): errors.append(f"LOCAL_INBOX_UNIT_ANALYSIS_MISSING:{rp}:{key}")
                            if len(unit_disps)==len(required):
                                expected_disp="UNRESOLVED" if "UNRESOLVED" in unit_disps else ("RELEVANT" if "RELEVANT" in unit_disps else "NOT_RELEVANT")
                                if disp!=expected_disp: errors.append(f"LOCAL_INBOX_DISPOSITION_UNIT_MISMATCH:{rp}:{expected_disp}")
                if disp == "UNRESOLVED": errors.append(f"LOCAL_INBOX_UNRESOLVED:{rp}")
                if disp == "RELEVANT" and item.get("case_relation") not in {"CURRENT_CASE", "OTHER_CASE", "NEW_CASE"}:
                    errors.append(f"LOCAL_INBOX_ASSIGNMENT_MISSING:{rp}")
                if disp == "OTHER_CASE" and not _nonempty(item.get("assigned_case_id")):
                    errors.append(f"LOCAL_INBOX_OTHER_CASE_ID_MISSING:{rp}")
            if not _nonempty(pre.get("notes")): errors.append("LOCAL_PREFLIGHT_NOTES_MISSING")
        cs = analysis.get("coverage_screen", {})
        for cid in self.coverage_by_id:
            item = cs.get(cid)
            if not isinstance(item, dict): errors.append(f"COVERAGE_MISSING:{cid}"); continue
            disp = item.get("disposition")
            if disp not in ALLOWED_DISPOSITIONS: errors.append(f"COVERAGE_BAD_DISPOSITION:{cid}")
            if not _nonempty(item.get("reason")): errors.append(f"COVERAGE_REASON_MISSING:{cid}")
            if disp in {"APPLICABLE", "UNCERTAIN"}:
                matrix = item.get("matrix", {})
                for field in MATRIX_FIELDS:
                    if not _nonempty(matrix.get(field)): errors.append(f"COVERAGE_MATRIX_MISSING:{cid}:{field}")
        ws = analysis.get("workflow_screen", {})
        for wid in self.workflow_by_id:
            item = ws.get(wid)
            if not isinstance(item, dict): errors.append(f"WORKFLOW_MISSING:{wid}"); continue
            if item.get("disposition") not in ALLOWED_DISPOSITIONS: errors.append(f"WORKFLOW_BAD_DISPOSITION:{wid}")
            if not _nonempty(item.get("reason")): errors.append(f"WORKFLOW_REASON_MISSING:{wid}")
        lr = analysis.get("lens_results", {})
        for lid,_ in UNIVERSAL_LENSES:
            item = lr.get(lid)
            if not isinstance(item, dict): errors.append(f"LENS_MISSING:{lid}"); continue
            status = item.get("status")
            if status not in {"ADDRESSED", "PENDING", "NOT_APPLICABLE"}: errors.append(f"LENS_BAD_STATUS:{lid}")
            if lid in CORE_LENS_IDS and status == "NOT_APPLICABLE": errors.append(f"CORE_LENS_NOT_APPLICABLE:{lid}")
            if not _nonempty(item.get("analysis")): errors.append(f"LENS_ANALYSIS_MISSING:{lid}")
        final = analysis.get("final_fields", {})
        for field in expected["required_final_fields"]:
            if not _nonempty(final.get(field)): errors.append(f"FINAL_FIELD_MISSING:{field}")
        errors.extend(validate_case_graph(analysis, expected["reciprocal_signal"]))
        applicable = [cid for cid,v in cs.items() if isinstance(v,dict) and v.get("disposition") in {"APPLICABLE","UNCERTAIN"}]
        selected_wf = [wid for wid,v in ws.items() if isinstance(v,dict) and v.get("disposition") in {"APPLICABLE", "UNCERTAIN"}]
        if not applicable: errors.append("NO_APPLICABLE_OR_UNCERTAIN_COVERAGE")
        if not selected_wf: errors.append("NO_APPLICABLE_OR_UNCERTAIN_WORKFLOW")
        packet = self.source_packet([x for x in applicable if x in self.coverage_by_id], [x for x in selected_wf if x in self.workflow_by_id])
        def _verify_sem2_span(token):
            return self._source_handles().verify([x for x in applicable if x in self.coverage_by_id], [x for x in selected_wf if x in self.workflow_by_id], packet.get("source_files", []), token)
        errors.extend(validate_semantic_graph_v2(analysis, expected, _verify_sem2_span))
        errors.extend(validate_civil_enforcement(analysis, expected))
        usage = analysis.get("source_usage", {})
        errors.extend(validate_source_family_usage(packet.get("source_family_requirements", []), analysis.get("source_family_usage")))
        for f in packet["source_files"]:
            if f["exists"]:
                u = usage.get(f["reference"])
                if not isinstance(u, dict) or u.get("status") != "READ":
                    errors.append(f"SOURCE_USAGE_MISSING:{f['reference']}")
                elif u.get("status") == "READ" and u.get("sha256") != f["sha256"]:
                    errors.append(f"SOURCE_HASH_MISMATCH:{f['reference']}")
            else:
                warnings.append(f"SOURCE_REFERENCE_UNRESOLVED:{f['reference']}")
        return {"complete": not errors, "error_count": len(errors), "errors": errors, "warnings": warnings, "applicable_coverage_count": len(applicable), "selected_workflow_count": len(selected_wf), "source_packet": packet}

    def archive_create(self, request):
        return self._archive().create(request.get("display_name", ""), request.get("aliases"), request.get("parties"), request.get("summary", ""), request.get("status", "OPEN"))

    def archive_ingest_contract(self, request):
        return case_ingest_contract()

    def archive_commit_ingest(self, request):
        decision = request.get("decision") if isinstance(request, dict) else None
        return self._archive().commit_ingest(decision)

    def topology_bind_case(self, request): return self._archive().topology_bind_case(request.get("case_id", ""), request.get("binding"), request.get("current_document_id"))
    def matter_search(self, request): return self._archive().matter_search(request.get("query", ""))
    def matter_get(self, request): return self._archive().matter_get(request.get("matter_id", ""))
    def matter_verify(self, request): return self._archive().matter_verify(request.get("matter_id", ""))
    def entity_search(self, request): return self._archive().entity_search(request.get("query", ""))
    def archive_search(self, request): return self._archive().search(request.get("query", ""), request.get("limit", 50))
    def archive_get(self, request): return self._archive().get(request.get("case_id", ""))
    def archive_append(self, request): return self._archive().append(request.get("case_id", ""), request.get("entry_type", ""), request.get("payload", {}))
    def archive_add_document(self, request): return self._archive().add_document(request.get("case_id", ""), request.get("source_path", ""), request.get("title"), request.get("description", ""), request.get("tags"))
    def archive_register_document(self, request): return self._archive().register_document(request.get("case_id", ""), request.get("title", ""), request.get("external_reference", ""), request.get("sha256"), request.get("notes", ""))
    def archive_verify(self, request): return self._archive().verify(request.get("case_id", ""))
    def archive_prepare_inbox(self, request): return self._archive().prepare_inbox()
    def archive_capture_inbox_file(self, request): return self._archive().capture_inbox_file(request.get("relative_path", ""))
    def archive_observe_snapshot(self, request): return self._archive().observe_snapshot(request.get("snapshot_id", ""))
    def archive_retrieve_snapshot_text(self, request):
        case_text=request.get("case_text",""); supplied=request.get("plan_hash",""); snapshot_id=request.get("snapshot_id","")
        expected=self.case_review_plan(case_text)
        if supplied!=expected.get("plan_hash"): raise DirectorError("TEXT_RETRIEVAL_PLAN_HASH_MISMATCH")
        rows={x.get("snapshot_id"):x for x in expected.get("local_case_inventory",{}).get("inbox_files",[]) if isinstance(x,dict)}
        if snapshot_id not in rows: raise DirectorError("TEXT_RETRIEVAL_SNAPSHOT_NOT_IN_PLAN")
        return self._archive().retrieve_snapshot_text(snapshot_id,supplied)
    def archive_verify_text_retrieval(self, request): return self._archive().verify_text_retrieval(request.get("retrieval_id", ""), request.get("plan_hash"))

def find_repo_root(script: Path) -> Path:
    p = script.resolve()
    for parent in [p.parent, *p.parents]:
        if (parent / ".git").exists() or (parent / "workspace").exists() and (parent / "stages").exists(): return parent
    raise DirectorError("REPO_ROOT_NOT_FOUND")

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--input-file", required=True); ap.add_argument("--output-file", required=True); args=ap.parse_args()
    request=json.loads(Path(args.input_file).read_text(encoding="utf-8")); d=CaseDirector(find_repo_root(Path(__file__)))
    op=request.get("operation")
    if op=="case_review_plan": result=d.case_review_plan(request.get("case_text",""))
    elif op=="local_case_inventory": result=d.local_case_inventory()
    elif op=="source_packet": result=d.source_packet(request.get("coverage_ids",[]), request.get("workflow_ids",[]))
    elif op=="source_handle_catalog": result=d.source_handle_catalog(request)
    elif op=="source_handle_snapshot": result=d.source_handle_snapshot(request)
    elif op=="source_handle_find": result=d.source_handle_find(request)
    elif op=="source_handle_verify": result=d.source_handle_verify(request)
    elif op=="analysis_validate": result=d.analysis_validate(request.get("plan",{}), request.get("analysis",{}))
    elif op=="archive_create": result=d.archive_create(request)
    elif op=="archive_ingest_contract": result=d.archive_ingest_contract(request)
    elif op=="archive_commit_ingest": result=d.archive_commit_ingest(request)
    elif op=="topology_bind_case": result=d.topology_bind_case(request)
    elif op=="matter_search": result=d.matter_search(request)
    elif op=="matter_get": result=d.matter_get(request)
    elif op=="matter_verify": result=d.matter_verify(request)
    elif op=="entity_search": result=d.entity_search(request)
    elif op=="archive_search": result=d.archive_search(request)
    elif op=="archive_get": result=d.archive_get(request)
    elif op=="archive_append": result=d.archive_append(request)
    elif op=="archive_add_document": result=d.archive_add_document(request)
    elif op=="archive_register_document": result=d.archive_register_document(request)
    elif op=="archive_verify": result=d.archive_verify(request)
    elif op=="archive_prepare_inbox": result=d.archive_prepare_inbox(request)
    elif op=="archive_capture_inbox_file": result=d.archive_capture_inbox_file(request)
    elif op=="archive_observe_snapshot": result=d.archive_observe_snapshot(request)
    elif op=="archive_retrieve_snapshot_text": result=d.archive_retrieve_snapshot_text(request)
    elif op=="archive_verify_text_retrieval": result=d.archive_verify_text_retrieval(request)
    elif op=="verify": result={"ok":True,"registry_identity":d.registry_identity(),"model_provider_calls":0,"network_calls":0,"archive_default_root":"%LOCALAPPDATA%\\IranLegalProject\\cases"}
    else: raise DirectorError("UNSUPPORTED_OPERATION")
    Path(args.output_file).write_text(json.dumps({"ok":True,"operation":op,"result":result},ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
if __name__=="__main__":
    try: main()
    except Exception as e:
        out = {"ok":False,"error":type(e).__name__,"message":str(e)}
        try:
            a=sys.argv; i=a.index("--output-file"); Path(a[i+1]).write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
        except Exception: print(json.dumps(out,ensure_ascii=False))
        raise SystemExit(1)