import concurrent.futures
import pathlib
import tempfile
import unittest
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

from case_archive import CaseArchive, sha256_file

class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / "cases"
        self.archive = CaseArchive(ROOT, self.root)

    def tearDown(self): self.tmp.cleanup()

    def create_case(self):
        return self.archive.create("پرونده شرکت آفتاب علیه رضایی", aliases=["پرونده رضایی", "اختلاف آفتاب"], parties=[{"name":"علی رضایی","role":"خوانده/متهم","aliases":["رضایی"]},{"name":"شرکت آفتاب","role":"خواهان/شاکی","aliases":[]}], summary="اختلاف ساختگی برای تست بایگانی.")

    def test_archive_is_outside_repository(self):
        with self.assertRaises(RuntimeError): CaseArchive(ROOT, ROOT / "private-cases-test")

    def test_create_search_persian_alias_and_reopen(self):
        made=self.create_case(); self.assertEqual(self.archive.search("رضايي")[0]["case_id"],made["case_id"]); self.assertEqual(CaseArchive(ROOT,self.root).search("آفتاب")[0]["case_id"],made["case_id"])

    def test_statement_regenerates_case_md(self):
        cid=self.create_case()["case_id"]; self.archive.append(cid,"statement",{"speaker_name":"علی رضایی","role":"متهم","text":"من این سند را امضا نکرده‌ام.","source_anchor":"جلسه اول"}); self.assertIn("من این سند را امضا نکرده‌ام",self.archive.get(cid)["case_md"]); self.assertTrue(self.archive.verify(cid)["ok"])

    def test_pdf_copy_hash_dedup_and_verify(self):
        cid=self.create_case()["case_id"]; src=pathlib.Path(self.tmp.name)/"رأی.pdf"; src.write_bytes(b"%PDF-1.4\nsynthetic\n%%EOF\n"); first=self.archive.add_document(cid,str(src),title="رأی نمونه"); second=self.archive.add_document(cid,str(src),title="دوباره"); self.assertEqual(first["sha256"],sha256_file(pathlib.Path(first["path"]))); self.assertTrue(second["deduplicated"]); self.assertTrue(self.archive.verify(cid)["ok"])

    def test_chat_only_never_claims_local_copy(self):
        cid=self.create_case()["case_id"]; self.archive.register_document(cid,"PDF چت","chat-upload:test"); doc=self.archive.get(cid)["case"]["documents"][0]; self.assertEqual(doc["storage_status"],"CHAT_ONLY_REFERENCE"); self.assertNotIn("local_path",doc)

    def test_executable_rejected(self):
        cid=self.create_case()["case_id"]; src=pathlib.Path(self.tmp.name)/"bad.exe"; src.write_bytes(b"MZ");
        with self.assertRaises(ValueError): self.archive.add_document(cid,str(src))

    def test_case_md_tamper_detected(self):
        cid=self.create_case()["case_id"]; md=self.root/cid/"CASE.md"; md.write_text("tampered",encoding="utf-8"); self.assertIn("CASE_MD_STALE_OR_MISSING",self.archive.verify(cid)["errors"])

    def test_concurrent_appends_lossless(self):
        cid=self.create_case()["case_id"]
        def add(i): return self.archive.append(cid,"note",{"text":f"note-{i}","seq":i})
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex: list(ex.map(add,range(50)))
        self.assertEqual(sorted(x["seq"] for x in self.archive.get(cid)["case"]["notes"]),list(range(50)))

    def test_inventory_hash_changes_when_case_changes(self):
        cid=self.create_case()["case_id"]; a=self.archive.inventory()["inventory_sha256"]; self.archive.append(cid,"note",{"text":"changed"}); b=self.archive.inventory()["inventory_sha256"]; self.assertNotEqual(a,b)

    def test_snapshot_text_is_bound_to_immutable_bytes(self):
        f=self.archive.inbox_root/"سند.txt"; f.write_text("محتوای واقعی",encoding="utf-8"); snap=self.archive.capture_inbox_file("سند.txt"); obs=self.archive.observe_snapshot(snap["snapshot_id"]); self.assertEqual(obs["observation_status"],"DIRECTOR_TEXT_READ_COMPLETE"); self.assertEqual(obs["observed_text"],"محتوای واقعی"); self.assertEqual(snap["source_sha256"],snap["snapshot_sha256"]); f.write_text("محتوای تغییرکرده",encoding="utf-8"); ret=self.archive.retrieve_snapshot_text(snap["snapshot_id"],"a"*64); self.assertEqual(ret["observed_text"],"محتوای واقعی"); self.assertTrue(self.archive.verify_text_retrieval(ret["retrieval_id"],"a"*64)["ok"]); self.assertEqual(ret["unit_count"],1); new_snap=self.archive.capture_inbox_file("سند.txt"); self.assertNotEqual(new_snap["snapshot_id"],snap["snapshot_id"])

    def test_pdf_snapshot_cannot_claim_text_complete(self):
        f=self.archive.inbox_root/"سند.pdf"; f.write_bytes(b"%PDF-1.4\n%%EOF\n"); snap=self.archive.capture_inbox_file("سند.pdf"); obs=self.archive.observe_snapshot(snap["snapshot_id"]); self.assertEqual(obs["observation_status"],"DIRECTOR_BINARY_OBSERVED_REQUIRES_SPECIALIZED_AUDIT"); self.assertNotIn("observed_text",obs)

    def test_underscore_prefixed_file_is_not_exempt(self):
        f=self.archive.inbox_root/"_hidden-evidence.txt"; f.write_text("evidence",encoding="utf-8"); inv=self.archive.prepare_inbox(); row=next(x for x in inv["inbox_files"] if x["relative_path"]=="_hidden-evidence.txt"); self.assertTrue(row["snapshot_current"]); self.assertEqual(inv["control_files"],[])

    def test_source_mutation_during_capture_never_binds_old_bytes(self):
        import case_archive as mod
        f=self.archive.inbox_root/"race.txt"; f.write_text("A"*4096,encoding="utf-8"); real=mod.sha256_file; calls={"n":0}
        def hooked(path):
            if pathlib.Path(path).resolve()==f.resolve():
                calls["n"]+=1
                if calls["n"]==2: f.write_text("B"*4096,encoding="utf-8")
            return real(path)
        mod.sha256_file=hooked
        try: snap=self.archive.capture_inbox_file("race.txt")
        finally: mod.sha256_file=real
        self.assertEqual(snap["snapshot_sha256"],real(f)); self.assertEqual(pathlib.Path(snap["snapshot_path"]).read_bytes(),f.read_bytes())

    def test_text_retrieval_units_cover_all_characters(self):
        f=self.archive.inbox_root/"long.txt"; text="A"*2505; f.write_text(text,encoding="utf-8")
        snap=self.archive.capture_inbox_file("long.txt"); self.archive.observe_snapshot(snap["snapshot_id"]); ret=self.archive.retrieve_snapshot_text(snap["snapshot_id"],"a"*64)
        self.assertEqual("".join(x["text"] for x in ret["review_units"]),text)
        self.assertEqual([(x["start"],x["end"]) for x in ret["review_units"]],[(0,1000),(1000,2000),(2000,2505)])
        self.assertTrue(self.archive.verify_text_retrieval(ret["retrieval_id"],"a"*64)["ok"])

    def test_snapshot_tamper_invalidates_retrieval(self):
        f=self.archive.inbox_root/"tamper.txt"; f.write_text("اصل",encoding="utf-8")
        snap=self.archive.capture_inbox_file("tamper.txt"); self.archive.observe_snapshot(snap["snapshot_id"]); ret=self.archive.retrieve_snapshot_text(snap["snapshot_id"],"a"*64)
        pathlib.Path(snap["snapshot_path"]).write_text("دستکاری",encoding="utf-8")
        self.assertEqual(self.archive.verify_text_retrieval(ret["retrieval_id"])["error"],"TEXT_RETRIEVAL_SNAPSHOT_HASH_MISMATCH")

    def test_assessment_keys_bind_plan_retrieval_and_unit_hash(self):
        f=self.archive.inbox_root/"bind.txt"; f.write_text("same content",encoding="utf-8")
        snap=self.archive.capture_inbox_file("bind.txt"); self.archive.observe_snapshot(snap["snapshot_id"])
        a=self.archive.retrieve_snapshot_text(snap["snapshot_id"],"a"*64); b=self.archive.retrieve_snapshot_text(snap["snapshot_id"],"a"*64); c=self.archive.retrieve_snapshot_text(snap["snapshot_id"],"b"*64)
        self.assertNotEqual(a["review_units"][0]["assessment_key"],b["review_units"][0]["assessment_key"])
        self.assertNotEqual(a["review_units"][0]["assessment_key"],c["review_units"][0]["assessment_key"])
        self.assertEqual(self.archive.verify_text_retrieval(a["retrieval_id"],"b"*64)["error"],"TEXT_RETRIEVAL_PLAN_HASH_MISMATCH")

if __name__ == "__main__": unittest.main()
