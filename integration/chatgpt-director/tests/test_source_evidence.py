import copy
import hashlib
import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

from source_evidence import SourceEvidence, SourceEvidenceError
import case_director


class SourceEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        self.sources = base / "sources"
        self.core = base / "core"
        self.sources.mkdir()
        (self.core / "references").mkdir(parents=True)
        self.s = SourceEvidence(self.sources, self.core)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, name, data):
        path = self.sources / name
        path.write_bytes(data)
        return path

    def test_snapshot_preserves_crlf_raw_bytes(self):
        data = b"alpha\r\nbeta\r\n"
        self.put("crlf.md", data)
        snap = self.s.snapshot("crlf.md")
        self.assertEqual(snap["source_sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(snap["byte_length"], len(data))
        self.assertEqual(snap["text"], "alpha\r\nbeta\r\n")
        self.assertTrue(snap["text_complete"])

    def test_lf_and_crlf_have_distinct_snapshots(self):
        self.put("lf.md", b"alpha\nbeta\n")
        self.put("crlf.md", b"alpha\r\nbeta\r\n")
        a = self.s.snapshot("lf.md")
        b = self.s.snapshot("crlf.md")
        self.assertNotEqual(a["source_sha256"], b["source_sha256"])
        self.assertNotEqual(a["source_snapshot_id"], b["source_snapshot_id"])

    def test_persian_span_uses_raw_byte_offsets(self):
        prefix = "عنوان: ".encode("utf-8")
        needle = "قانون ایران"
        data = prefix + needle.encode("utf-8") + b"\r\nend"
        self.put("fa.md", data)
        result = self.s.find("fa.md", needle)
        self.assertEqual(result["occurrence_count"], 1)
        span = result["spans"][0]
        self.assertEqual(span["byte_start"], len(prefix))
        self.assertEqual(span["byte_end"], len(prefix) + len(needle.encode("utf-8")))
        self.assertTrue(self.s.verify(span)["valid"])

    def test_utf8_bom_is_part_of_raw_identity(self):
        data = b"\xef\xbb\xbf" + "قانون".encode("utf-8")
        self.put("bom.md", data)
        snap = self.s.snapshot("bom.md")
        self.assertEqual(snap["byte_length"], len(data))
        self.assertEqual(snap["source_sha256"], hashlib.sha256(data).hexdigest())
        found = self.s.find("bom.md", "قانون")
        self.assertEqual(found["spans"][0]["byte_start"], 3)

    def test_duplicate_text_is_explicitly_ambiguous(self):
        self.put("dup.md", "اصل X\nاصل X\n".encode("utf-8"))
        found = self.s.find("dup.md", "اصل X")
        self.assertEqual(found["occurrence_count"], 2)
        self.assertTrue(found["ambiguous"])
        self.assertNotEqual(found["spans"][0]["span_id"], found["spans"][1]["span_id"])

    def test_source_tamper_invalidates_existing_span(self):
        path = self.put("tamper.md", b"alpha beta")
        span = self.s.find("tamper.md", "beta")["spans"][0]
        path.write_bytes(b"alpha BETA")
        with self.assertRaisesRegex(SourceEvidenceError, "SOURCE_SPAN_SNAPSHOT_STALE_OR_REPLAYED"):
            self.s.verify(span)

    def test_forged_span_id_is_rejected(self):
        self.put("forge.md", b"alpha beta")
        span = self.s.find("forge.md", "beta")["spans"][0]
        span["span_id"] = "0" * 64
        with self.assertRaisesRegex(SourceEvidenceError, "SOURCE_SPAN_TOKEN_MISMATCH:span_id"):
            self.s.verify(span)

    def test_cross_source_replay_is_rejected(self):
        self.put("a.md", b"same text")
        self.put("b.md", b"same text")
        span = self.s.find("a.md", "same")["spans"][0]
        replay = copy.deepcopy(span)
        replay["reference"] = "b.md"
        with self.assertRaisesRegex(SourceEvidenceError, "SOURCE_SPAN_SNAPSHOT_STALE_OR_REPLAYED"):
            self.s.verify(replay)

    def test_currentness_capability_cannot_be_promoted(self):
        self.put("current.md", b"text")
        span = self.s.find("current.md", "text")["spans"][0]
        self.assertIs(span["supports_verified_current"], False)
        span["supports_verified_current"] = True
        with self.assertRaisesRegex(SourceEvidenceError, "SOURCE_SPAN_CURRENTNESS_CAPABILITY_FORGED"):
            self.s.verify(span)

    def test_malformed_request_types_fail_closed(self):
        self.put("types.md", b"text")
        with self.assertRaisesRegex(SourceEvidenceError, "SOURCE_NEEDLE_NONEMPTY_STRING_REQUIRED"):
            self.s.find("types.md", ["text"])
        with self.assertRaisesRegex(SourceEvidenceError, "SOURCE_SPAN_TOKEN_OBJECT_REQUIRED"):
            self.s.verify(["not", "a", "token"])
        with self.assertRaisesRegex(SourceEvidenceError, "SOURCE_INCLUDE_TEXT_BOOL_REQUIRED"):
            self.s.snapshot("types.md", "yes")

    def test_traversal_cannot_escape_legal_core(self):
        outside = pathlib.Path(self.tmp.name) / "outside.txt"
        outside.write_text("outside-data", encoding="utf-8")
        with self.assertRaisesRegex(SourceEvidenceError, "SOURCE_REFERENCE_CANONICAL_REQUIRED"):
            self.s.snapshot("references/../../outside.txt")

    def test_invalid_utf8_is_not_claimed_text_complete(self):
        self.put("bad.md", b"ok\xffbad")
        snap = self.s.snapshot("bad.md")
        self.assertEqual(snap["utf8_status"], "INVALID_UTF8")
        self.assertFalse(snap["text_complete"])
        self.assertNotIn("text", snap)
        with self.assertRaisesRegex(SourceEvidenceError, "SOURCE_TEXT_NOT_VALID_UTF8"):
            self.s.find("bad.md", "ok")

    def test_real_director_exposes_source_evidence_boundary(self):
        old = os.environ.get("IRAN_LEGAL_CASES_ROOT")
        try:
            os.environ["IRAN_LEGAL_CASES_ROOT"] = str(pathlib.Path(self.tmp.name) / "cases")
            director = case_director.CaseDirector(ROOT)
            reference = "12-CRIMINAL-PERSONS-PROPERTY-ECONOMIC-OFFENCES.md"
            snap = director.source_evidence_snapshot({"reference": reference, "include_text": False})
            self.assertEqual(snap["source_class"], "PROJECT_SOURCE")
            self.assertIs(snap["supports_verified_current"], False)
            self.assertTrue(snap["byte_length"] > 0)
            found = director.source_evidence_find({"reference": reference, "needle": "#"})
            self.assertTrue(found["occurrence_count"] > 0)
            self.assertTrue(director.source_evidence_verify({"span": found["spans"][0]})["valid"])
        finally:
            if old is None:
                os.environ.pop("IRAN_LEGAL_CASES_ROOT", None)
            else:
                os.environ["IRAN_LEGAL_CASES_ROOT"] = old


if __name__ == "__main__":
    unittest.main()


class SourceEvidenceEdgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        self.sources = base / "sources"
        self.core = base / "core"
        self.sources.mkdir()
        self.core.mkdir()
        self.s = SourceEvidence(self.sources, self.core)

    def tearDown(self):
        self.tmp.cleanup()

    def test_utf8_with_nul_is_binary_fail_closed(self):
        (self.sources / "nul.md").write_bytes(b"alpha\x00beta")
        snap = self.s.snapshot("nul.md")
        self.assertEqual(snap["utf8_status"], "UNSUPPORTED_BINARY_TEXT")
        self.assertFalse(snap["text_complete"])
        with self.assertRaisesRegex(SourceEvidenceError, "SOURCE_TEXT_UNSUPPORTED_BINARY"):
            self.s.find("nul.md", "alpha")

    def test_overlapping_occurrences_are_not_silently_collapsed(self):
        (self.sources / "overlap.md").write_bytes(b"aaa")
        found = self.s.find("overlap.md", "aa")
        self.assertEqual(found["occurrence_count"], 2)
        self.assertTrue(found["ambiguous"])
        self.assertEqual([x["byte_start"] for x in found["spans"]], [0, 1])


class SourceEvidenceCanonicalReferenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        self.sources = base / "sources"
        self.core = base / "core"
        self.sources.mkdir()
        (self.core / "references").mkdir(parents=True)
        (self.sources / "Real.md").write_text("project", encoding="utf-8")
        (self.core / "references" / "Law.md").write_text("legal-core", encoding="utf-8")
        self.s = SourceEvidence(self.sources, self.core)

    def tearDown(self):
        self.tmp.cleanup()

    def assertCanonicalRejected(self, reference):
        with self.assertRaisesRegex(SourceEvidenceError, "SOURCE_REFERENCE_CANONICAL_REQUIRED"):
            self.s.snapshot(reference)

    def test_project_path_alias_is_rejected(self):
        self.assertCanonicalRejected("fake/Real.md")
        self.assertCanonicalRejected("./Real.md")

    def test_project_backslash_alias_is_rejected(self):
        self.assertCanonicalRejected(r"fake\Real.md")

    def test_project_case_alias_is_not_accepted_on_windows(self):
        with self.assertRaisesRegex(SourceEvidenceError, "UNRESOLVED_OR_UNAUTHORIZED"):
            self.s.snapshot("real.md")

    def test_project_canonical_basename_passes(self):
        snap = self.s.snapshot("Real.md")
        self.assertEqual(snap["reference"], "Real.md")
        self.assertEqual(snap["source_class"], "PROJECT_SOURCE")

    def test_legal_core_exact_reference_passes(self):
        snap = self.s.snapshot("references/Law.md")
        self.assertEqual(snap["reference"], "references/Law.md")
        self.assertEqual(snap["source_class"], "LEGAL_CORE_REFERENCE")

    def test_legal_core_normalized_aliases_are_rejected(self):
        self.assertCanonicalRejected("references//Law.md")
        self.assertCanonicalRejected("references/./Law.md")
        self.assertCanonicalRejected(r"references\Law.md")

    def test_legal_core_traversal_is_rejected(self):
        self.assertCanonicalRejected("references/../Law.md")
        self.assertCanonicalRejected("references/../../outside.md")

    def test_legal_core_case_alias_is_not_accepted_on_windows(self):
        with self.assertRaisesRegex(SourceEvidenceError, "UNRESOLVED_OR_UNAUTHORIZED"):
            self.s.snapshot("references/law.md")
