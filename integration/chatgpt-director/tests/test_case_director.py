import importlib.util, json, pathlib, sys, unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
MOD_PATH = ROOT / "integration/chatgpt-director/case_director.py"
spec = importlib.util.spec_from_file_location("case_director", MOD_PATH)
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

class DirectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = mod.CaseDirector(ROOT)
        cls.case_text = "پرونده ساختگی: مدیر شرکت متهم به جعل اسناد، انتقال وجه و عدم ایفای تعهد قراردادی است."
        cls.plan = cls.d.case_review_plan(cls.case_text)

    def complete_analysis(self):
        cs = {}
        for cid in self.d.coverage_by_id:
            if cid == "CR-003":
                cs[cid] = {"disposition":"APPLICABLE","reason":"جرم اقتصادی و مرز مدنی/کیفری مطرح است.","matrix":{f:"بررسی شد" for f in mod.MATRIX_FIELDS}}
            else:
                cs[cid] = {"disposition":"NOT_APPLICABLE","reason":"در سناریوی آزمون، این حوزه پس از screening مادی تشخیص داده نشد."}
        ws = {}
        for wid in self.d.workflow_by_id:
            if wid == "WF-RESEARCH-CURRENT-LAW": ws[wid] = {"disposition":"APPLICABLE","reason":"currentness باید بررسی شود."}
            else: ws[wid] = {"disposition":"NOT_APPLICABLE","reason":"workflow برای این تست مادی نیست."}
        lr = {lid:{"status":"ADDRESSED","analysis":"بررسی و ثبت شد."} for lid,_ in mod.UNIVERSAL_LENSES}
        packet = self.d.source_packet(["CR-003"],["WF-RESEARCH-CURRENT-LAW"])
        usage = {f["reference"]:{"status":"READ","sha256":f["sha256"],"notes":"read in test"} for f in packet["source_files"] if f["exists"]}
        final = {k:"بررسی تکمیل شد." for k in self.plan["required_final_fields"]}
        return {"case_text":self.case_text,"coverage_screen":cs,"workflow_screen":ws,"lens_results":lr,"source_usage":usage,"final_fields":final}

    def test_registry_identity(self):
        self.assertEqual(len(self.d.coverage), 80); self.assertEqual(len(self.d.workflows), 48)

    def test_plan_forces_all_catalogs_and_lenses(self):
        self.assertEqual(len(self.plan["coverage_catalog"]), 80)
        self.assertEqual(len(self.plan["workflow_catalog"]), 48)
        self.assertEqual(len(self.plan["universal_lenses"]), 40)
        self.assertEqual(len(self.plan["coverage_matrix_fields"]), 10)

    def test_persian_case_hash_and_plan_are_deterministic(self):
        p2 = self.d.case_review_plan(self.case_text)
        self.assertEqual(self.plan["plan_hash"], p2["plan_hash"])
        self.assertEqual(self.plan["case_sha256"], p2["case_sha256"])

    def test_source_packet_resolves_relevant_sources(self):
        p = self.d.source_packet(["CR-003"],["WF-RESEARCH-CURRENT-LAW"])
        self.assertTrue(p["source_files"]); self.assertTrue(p["all_sources_exist"])
        for f in p["source_files"]: self.assertTrue(f["sha256"])

    def test_missing_single_coverage_record_fails(self):
        a=self.complete_analysis(); a["coverage_screen"].pop("CR-004")
        r=self.d.analysis_validate(self.plan,a)
        self.assertFalse(r["complete"]); self.assertIn("COVERAGE_MISSING:CR-004",r["errors"])

    def test_missing_one_matrix_field_fails(self):
        a=self.complete_analysis(); a["coverage_screen"]["CR-003"]["matrix"].pop("defenses")
        r=self.d.analysis_validate(self.plan,a)
        self.assertFalse(r["complete"]); self.assertIn("COVERAGE_MATRIX_MISSING:CR-003:defenses",r["errors"])

    def test_missing_one_workflow_fails(self):
        a=self.complete_analysis(); a["workflow_screen"].pop("WF-RESEARCH-CURRENT-LAW")
        r=self.d.analysis_validate(self.plan,a)
        self.assertFalse(r["complete"]); self.assertIn("WORKFLOW_MISSING:WF-RESEARCH-CURRENT-LAW",r["errors"])

    def test_wrong_source_hash_fails(self):
        a=self.complete_analysis(); key=next(iter(a["source_usage"])); a["source_usage"][key]["sha256"]="0"*64
        r=self.d.analysis_validate(self.plan,a)
        self.assertFalse(r["complete"]); self.assertTrue(any(x.startswith("SOURCE_HASH_MISMATCH:") for x in r["errors"]))

    def test_complete_structured_analysis_passes(self):
        r=self.d.analysis_validate(self.plan,self.complete_analysis())
        self.assertTrue(r["complete"],r["errors"]); self.assertEqual(r["error_count"],0)

    def test_all_coverage_not_applicable_fails(self):
        a=self.complete_analysis()
        a["coverage_screen"]={cid:{"disposition":"NOT_APPLICABLE","reason":"screened"} for cid in self.d.coverage_by_id}
        r=self.d.analysis_validate(self.plan,a)
        self.assertFalse(r["complete"]); self.assertIn("NO_APPLICABLE_OR_UNCERTAIN_COVERAGE",r["errors"])

    def test_all_workflows_not_applicable_fails(self):
        a=self.complete_analysis()
        a["workflow_screen"]={wid:{"disposition":"NOT_APPLICABLE","reason":"screened"} for wid in self.d.workflow_by_id}
        r=self.d.analysis_validate(self.plan,a)
        self.assertFalse(r["complete"]); self.assertIn("NO_APPLICABLE_OR_UNCERTAIN_WORKFLOW",r["errors"])

    def test_core_lens_cannot_be_not_applicable(self):
        a=self.complete_analysis(); a["lens_results"]["L01"]={"status":"NOT_APPLICABLE","analysis":"attempted bypass"}
        r=self.d.analysis_validate(self.plan,a)
        self.assertFalse(r["complete"]); self.assertIn("CORE_LENS_NOT_APPLICABLE:L01",r["errors"])
    def test_no_network_or_model_imports(self):
        text=MOD_PATH.read_text(encoding="utf-8")
        for banned in ["requests", "urllib", "socket", "subprocess", "openai", "anthropic", "opencode", "cursor-agent", "codex"]:
            self.assertNotIn(banned,text.lower())

if __name__ == "__main__": unittest.main()