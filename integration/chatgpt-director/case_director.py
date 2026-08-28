from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path
from case_graph import graph_contract, reciprocal_signal, required_source_families, validate_case_graph, validate_source_family_usage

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
        base = {
            "protocol_version": "1.0.0", "case_sha256": _sha_bytes(case_text.encode("utf-8")),
            "registry_identity": self.registry_identity(),
            "universal_lenses": [{"lens_id": i, "name": n, "required": True} for i,n in UNIVERSAL_LENSES],
            "coverage_catalog": coverage_catalog, "workflow_catalog": workflow_catalog,
            "coverage_matrix_fields": MATRIX_FIELDS,
            "reciprocal_signal": reciprocal_signal(case_text),
            "case_graph_contract": graph_contract(),
            "source_family_catalog": self.source_family_overlay.get("source_families", []),
            "required_final_fields": ["facts_vs_allegations", "strongest_position", "strongest_counterposition", "burden_and_evidence", "procedure_and_jurisdiction", "remedies_and_enforcement", "currentness", "source_gaps", "single_blocker", "next_safe_step", "main_claim_summary", "reciprocal_claim_summary", "defense_to_main", "defense_to_reciprocal", "cross_proceeding_risks", "claim_proceeding_map", "source_family_status"],
            "execution_protocol": [
                "Screen all 80 coverage records; none may be omitted.",
                "For each APPLICABLE or UNCERTAIN coverage record complete all 10 matrix fields.",
                "Screen all 48 workflows; none may be omitted.",
                "Build party, proceeding, claim and defense registries. A reciprocal complaint/claim is a separate claim direction, not a generic counter-position.",
                "When reciprocal status is PRESENT, include MAIN and RECIPROCAL claims, role reversal, defenses to each, and all cross-proceeding interaction dimensions.",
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
    elif op=="source_packet": result=d.source_packet(request.get("coverage_ids",[]), request.get("workflow_ids",[]))
    elif op=="analysis_validate": result=d.analysis_validate(request.get("plan",{}), request.get("analysis",{}))
    elif op=="verify": result={"ok":True,"registry_identity":d.registry_identity(),"model_provider_calls":0,"network_calls":0}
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