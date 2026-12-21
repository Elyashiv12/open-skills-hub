from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from local_extract import extract_file

class ExtractTest(unittest.TestCase):
    def test_ranks_topic_and_problem_language(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"authorized.txt"
            p.write_text("Unrelated weather note.\nWe had to track equipment return credits manually.\nTopic about equipment returns.",encoding="utf-8")
            with patch("socket.create_connection",side_effect=AssertionError):
                out=extract_file(p,"equipment return credits","en",2)
            best=out["excerpt_candidates"][0]
            self.assertEqual(best["line"],2)
            self.assertIn("equipment",best["matched_terms"])
            self.assertEqual(best["evidence_status"],"unverified_draft")
            self.assertEqual(len(out["excerpt_candidates"]),2)
    def test_hebrew_input(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"authorized.txt"
            p.write_text("\u05dc\u05e7\u05d7 \u05dc\u05d9 \u05e9\u05e2\u05d5\u05ea \u05dc\u05d1\u05d3\u05d5\u05e7 \u05db\u05dc \u05d6\u05d9\u05db\u05d5\u05d9 \u05d9\u05d3\u05e0\u05d9\u05ea.",encoding="utf-8")
            out=extract_file(p,"\u05d6\u05d9\u05db\u05d5\u05d9","he",2)
            self.assertEqual(out["excerpt_candidates"][0]["review_hint"],"possible-incident")
    def test_does_not_read_despite_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"unknown.txt"
            p.write_bytes(b"\xff\x00")
            with self.assertRaises(UnicodeError): extract_file(p,"return","en",3)

if __name__=="__main__":
    unittest.main()
