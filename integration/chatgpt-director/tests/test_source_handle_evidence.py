import copy
import hashlib
import json
import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

from source_handle_evidence import SourceHandleEvidence, SourceHandleError
import case_director


class SourceHandleEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        self.sources = base / "sources"
        self.core = base / "core"
        self.sources.mkdir()
        (self.core / "references").mkdir(parents=True)
        self.s = SourceHandleEvidence(self.sources, self.core)
        self.coverage = ["CR-X"]
        self.workflows = ["WF-X"]

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, name, data, core=False):
        root = self.core / "references" if core else self.sources
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        ref = f"references/{name}" if core else name
        return path, {
            "reference": ref,
            "exists": True,
            "path": str(path.resolve()),
            "sha256": hashlib.sha256(data).hexdigest(),
        }

    def catalog_one(self, name="a.md", data=b"alpha beta"):
        path, record = self.put(name, data)
        cat = self.s.catalog(self.coverage, self.workflows, [record])
        self.assertEqual(len(cat["handles"]), 1)
        return path, record, cat, cat["handles"][0]

    def test_catalog_hides_absolute_path_and_binds_context(self):
        _, _, cat, handle = self.catalog_one()
        self.assertNotIn("absolute_path", handle)
        self.assertEqual(handle["source_class"], "PROJECT_SOURCE")
        self.assertIs(handle["supports_verified_current"], False)
        self.assertEqual(cat["context"], {"coverage_ids":["CR-X"],"workflow_ids":["WF-X"]})

    def test_snapshot_preserves_crlf_raw_identity(self):
        data = b"alpha\r\nbeta\r\n"
        _, record, cat, handle = self.catalog_one("crlf.md", data)
        snap = self.s.snapshot(self.coverage, self.workflows, [record], handle["source_handle_id"])
        self.assertEqual(snap["source_sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(snap["byte_length"], len(data))
        self.assertEqual(snap["text"], "alpha\r\nbeta\r\n")
        self.assertEqual(snap["catalog_id"], cat["catalog_id"])

    def test_persian_span_uses_raw_byte_offsets(self):
        prefix = "عنوان: ".encode("utf-8")
        needle = "قانون ایران"
        data = prefix + needle.encode("utf-8") + b"\r\nend"
        _, record, _, handle = self.catalog_one("fa.md", data)
        found = self.s.find(self.coverage, self.workflows, [record], handle["source_handle_id"], needle)
        span = found["spans"][0]
        self.assertEqual(span["byte_start"], len(prefix))
        self.assertEqual(span["byte_end"], len(prefix) + len(needle.encode("utf-8")))
        self.assertTrue(self.s.verify(self.coverage, self.workflows, [record], span)["valid"])

    def test_utf8_bom_remains_in_byte_offsets(self):
        data = b"\xef\xbb\xbf" + "قانون".encode("utf-8")
        _, record, _, handle = self.catalog_one("bom.md", data)
        found = self.s.find(self.coverage, self.workflows, [record], handle["source_handle_id"], "قانون")
        self.assertEqual(found["spans"][0]["byte_start"], 3)

    def test_duplicate_text_is_explicitly_ambiguous(self):
        data = "اصل X\nاصل X\n".encode("utf-8")
        _, record, _, handle = self.catalog_one("dup.md", data)
        found = self.s.find(self.coverage, self.workflows, [record], handle["source_handle_id"], "اصل X")
        self.assertEqual(found["occurrence_count"], 2)
        self.assertTrue(found["ambiguous"])
        self.assertNotEqual(found["spans"][0]["span_id"], found["spans"][1]["span_id"])

    def test_unknown_handle_fails_closed(self):
        _, record, _, _ = self.catalog_one()
        with self.assertRaisesRegex(SourceHandleError, "SOURCE_HANDLE_UNKNOWN_OR_STALE"):
            self.s.snapshot(self.coverage, self.workflows, [record], "0" * 64)

    def test_cross_context_handle_replay_fails(self):
        _, record, _, handle = self.catalog_one()
        with self.assertRaisesRegex(SourceHandleError, "SOURCE_HANDLE_UNKNOWN_OR_STALE"):
            self.s.snapshot(["CR-Y"], self.workflows, [record], handle["source_handle_id"])

    def test_source_tamper_invalidates_old_handle(self):
        path, record, _, handle = self.catalog_one("tamper.md", b"alpha beta")
        path.write_bytes(b"alpha BETA")
        with self.assertRaisesRegex(SourceHandleError, "SOURCE_HANDLE_PACKET_SHA_MISMATCH"):
            self.s.snapshot(self.coverage, self.workflows, [record], handle["source_handle_id"])

    def test_forged_span_id_is_rejected(self):
        _, record, _, handle = self.catalog_one()
        span = self.s.find(self.coverage, self.workflows, [record], handle["source_handle_id"], "beta")["spans"][0]
        span["span_id"] = "0" * 64
        with self.assertRaisesRegex(SourceHandleError, "SOURCE_HANDLE_SPAN_TOKEN_MISMATCH:span_id"):
            self.s.verify(self.coverage, self.workflows, [record], span)

    def test_currentness_capability_cannot_be_promoted(self):
        _, record, _, handle = self.catalog_one()
        span = self.s.find(self.coverage, self.workflows, [record], handle["source_handle_id"], "beta")["spans"][0]
        span["supports_verified_current"] = True
        with self.assertRaisesRegex(SourceHandleError, "SOURCE_HANDLE_CURRENTNESS_CAPABILITY_FORGED"):
            self.s.verify(self.coverage, self.workflows, [record], span)

    def test_cross_packet_span_token_is_rejected(self):
        _, record, cat_a, _ = self.catalog_one("same.md", b"same text")
        cat_b = self.s.catalog(["CR-Y"], self.workflows, [record])
        handle_b = cat_b["handles"][0]
        span = self.s.find(["CR-Y"], self.workflows, [record], handle_b["source_handle_id"], "same")["spans"][0]
        span["catalog_id"] = cat_a["catalog_id"]
        with self.assertRaisesRegex(SourceHandleError, "SOURCE_HANDLE_CROSS_PACKET_REPLAY"):
            self.s.verify(["CR-Y"], self.workflows, [record], span)

    def test_invalid_utf8_and_nul_fail_closed_for_find(self):
        for name, data, code in [
            ("bad.md", b"ok\xffbad", "INVALID_UTF8"),
            ("nul.md", b"ok\x00bad", "UNSUPPORTED_BINARY_TEXT"),
        ]:
            with self.subTest(name=name):
                _, record, _, handle = self.catalog_one(name, data)
                snap = self.s.snapshot(self.coverage, self.workflows, [record], handle["source_handle_id"])
                self.assertFalse(snap["text_complete"])
                self.assertEqual(snap["utf8_status"], code)
                with self.assertRaisesRegex(SourceHandleError, "SOURCE_HANDLE_TEXT_UNAVAILABLE"):
                    self.s.find(self.coverage, self.workflows, [record], handle["source_handle_id"], "ok")

    def test_untrusted_packet_path_is_rejected(self):
        outside = pathlib.Path(self.tmp.name) / "outside.md"
        outside.write_bytes(b"outside")
        record = {"reference":"trusted-name.md","exists":True,"path":str(outside),"sha256":hashlib.sha256(b"outside").hexdigest()}
        with self.assertRaisesRegex(SourceHandleError, "SOURCE_HANDLE_UNTRUSTED_PATH"):
            self.s.catalog(self.coverage, self.workflows, [record])

    def test_packet_sha_mismatch_is_rejected(self):
        path, record = self.put("sha.md", b"bytes")
        record["sha256"] = "0" * 64
        with self.assertRaisesRegex(SourceHandleError, "SOURCE_HANDLE_PACKET_SHA_MISMATCH"):
            self.s.catalog(self.coverage, self.workflows, [record])

    def test_legal_core_path_is_classified_from_actual_root(self):
        path, record = self.put("Law.md", b"core-law", core=True)
        cat = self.s.catalog(self.coverage, self.workflows, [record])
        handle = cat["handles"][0]
        self.assertEqual(handle["source_class"], "LEGAL_CORE_REFERENCE")
        self.assertEqual(handle["canonical_source_path"], "references/Law.md")
        self.assertNotIn(str(path.parent), json.dumps(handle))

    def test_context_type_confusion_fails_closed(self):
        _, record = self.put("types.md", b"x")
        bad_values = [None, "CR-X", [object()]]
        for bad in bad_values:
            with self.subTest(bad=repr(bad)):
                with self.assertRaises(SourceHandleError):
                    self.s.catalog(bad, self.workflows, [record])
        with self.assertRaisesRegex(SourceHandleError, "SOURCE_HANDLE_COVERAGE_IDS_DUPLICATE"):
            self.s.catalog(["CR-X","CR-X"], self.workflows, [record])


class DirectorSourceHandleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("IRAN_LEGAL_CASES_ROOT")
        os.environ["IRAN_LEGAL_CASES_ROOT"] = str(pathlib.Path(self.tmp.name) / "cases")
        self.d = case_director.CaseDirector(ROOT)
        self.coverage = ["CR-003"]
        self.workflows = ["WF-RESEARCH-CURRENT-LAW"]

    def tearDown(self):
        if self.old is None:
            os.environ.pop("IRAN_LEGAL_CASES_ROOT", None)
        else:
            os.environ["IRAN_LEGAL_CASES_ROOT"] = self.old
        self.tmp.cleanup()

    def req(self, **extra):
        out = {"coverage_ids": list(self.coverage), "workflow_ids": list(self.workflows)}
        out.update(extra)
        return out

    def test_real_catalog_is_packet_derived_and_path_private(self):
        cat = self.d.source_handle_catalog(self.req())
        self.assertEqual(len(cat["handles"]), 2)
        self.assertEqual(cat["context"]["coverage_ids"], self.coverage)
        for handle in cat["handles"]:
            self.assertNotIn("absolute_path", handle)
            self.assertEqual(handle["source_class"], "PROJECT_SOURCE")
            self.assertIs(handle["supports_verified_current"], False)

    def test_real_director_handle_flow(self):
        cat = self.d.source_handle_catalog(self.req())
        handle = next(x for x in cat["handles"] if x["canonical_source_path"].startswith("12-CRIMINAL"))
        snap = self.d.source_handle_snapshot(self.req(source_handle_id=handle["source_handle_id"], include_text=False))
        self.assertEqual(snap["source_handle_id"], handle["source_handle_id"])
        found = self.d.source_handle_find(self.req(source_handle_id=handle["source_handle_id"], needle="#"))
        self.assertGreater(found["occurrence_count"], 0)
        verified = self.d.source_handle_verify(self.req(span=found["spans"][0]))
        self.assertTrue(verified["valid"])

    def test_raw_reference_identity_is_explicitly_forbidden(self):
        for key in ("reference","path","source_reference","canonical_source_path","absolute_path"):
            with self.subTest(key=key):
                req = self.req(**{key:" 12-CRIMINAL-PERSONS-PROPERTY-ECONOMIC-OFFENCES.md "})
                with self.assertRaisesRegex(case_director.DirectorError, "SOURCE_HANDLE_RAW_SOURCE_IDENTITY_FORBIDDEN"):
                    self.d.source_handle_catalog(req)

    def test_handle_cannot_be_replayed_into_different_packet(self):
        cat = self.d.source_handle_catalog(self.req())
        handle = cat["handles"][0]
        other = {"coverage_ids":["CR-004"],"workflow_ids":list(self.workflows),"source_handle_id":handle["source_handle_id"],"include_text":False}
        with self.assertRaisesRegex(SourceHandleError, "SOURCE_HANDLE_UNKNOWN_OR_STALE"):
            self.d.source_handle_snapshot(other)

    def test_unknown_handle_is_rejected(self):
        with self.assertRaisesRegex(SourceHandleError, "SOURCE_HANDLE_UNKNOWN_OR_STALE"):
            self.d.source_handle_snapshot(self.req(source_handle_id="0"*64,include_text=False))

    def test_malformed_packet_selection_fails_closed(self):
        bad = {"coverage_ids":[{}],"workflow_ids":list(self.workflows)}
        with self.assertRaisesRegex(case_director.DirectorError, "SOURCE_HANDLE_COVERAGE_IDS_INVALID"):
            self.d.source_handle_catalog(bad)
        dup = {"coverage_ids":["CR-003","CR-003"],"workflow_ids":list(self.workflows)}
        with self.assertRaisesRegex(case_director.DirectorError, "SOURCE_HANDLE_COVERAGE_IDS_DUPLICATE"):
            self.d.source_handle_catalog(dup)


if __name__ == "__main__":
    unittest.main()
