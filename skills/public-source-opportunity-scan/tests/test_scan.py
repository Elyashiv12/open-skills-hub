from datetime import date
import contextlib
from email.message import Message
from urllib.error import HTTPError
import io
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from scan import (MAX_BYTES, clean, cutoff_for, endpoint, main, parser,
                  publication_date, query_search, read_import, run, triage)
from sources import candidate, plan

class SourceTests(unittest.TestCase):
    def test_facebook_canonical_posts(self):
        first = candidate("https://m.facebook.com/groups/100/permalink/200/?ref=share")
        self.assertEqual(first, ("facebook", "https://www.facebook.com/groups/100/posts/200"))
        self.assertEqual(first, candidate("https://facebook.com/groups/100/posts/200"))
    def test_facebook_page_posts(self):
        self.assertEqual(candidate("https://www.facebook.com/ExamplePage/posts/pfbidExample")[0], "facebook")
    def test_facebook_story_keeps_only_identity(self):
        self.assertEqual(candidate("https://m.facebook.com/story.php?id=123&story_fbid=999&ref=lost")[1],
                         "https://www.facebook.com/permalink.php?story_fbid=999&id=123")
    def test_facebook_landing_auth_and_redirect_rejected(self):
        for p in ("/groups/100", "/groups/100/members", "/login.php", "/share/111",
                  "/l.php?u=https://example.org", "/story.php?id=123", "/reel/123"):
            with self.subTest(p=p):
                self.assertIsNone(candidate("https://facebook.com"+p))
    def test_tampered_urls(self):
        for u in ("https://facebook.com.example.org/groups/1/posts/2",
                  "https://facebook.com@else.example/groups/1/posts/2",
                  "https://user:@facebook.com/groups/1/posts/2",
                  "https://facebook.com:444/groups/1/posts/2",
                  "https://facebook.com/groups/1/posts/2\n",
                  "https://facebook.com/groups/%2e%2e/posts/2",
                  "https://facebook.com/groups//posts/2",
                  "file:///tmp/groups/1/posts/2", "", None):
            with self.subTest(u=u): self.assertIsNone(candidate(u))
    def test_other_source_profiles(self):
        pairs = {
          "https://reddit.com/r/example/comments/abc123/synthetic_title/another": "reddit",
          "https://quora.com/How-do-synthetic-examples-work": "quora",
          "https://news.ycombinator.com/item?id=100": "forums",
          "https://workplace.stackexchange.com/questions/123/demo": "forums",
          "https://linkedin.com/posts/example_activity-123": "linkedin",
          "https://twitter.com/example/status/123": "x",
          "https://instagram.com/reel/Synthetic": "instagram",
          "https://tiktok.com/@example/video/123": "tiktok",
          "https://youtube.com/watch?v=AbC123xYz_0&t=10": "youtube",
          "https://g2.com/products/example/reviews": "g2",
          "https://capterra.com/p/123/example": "capterra",
          "https://trustpilot.com/review/example.org": "trustpilot",
          "https://yelp.com/biz/example": "yelp",
          "https://apps.apple.com/us/app/example/id123": "app-stores",
          "https://play.google.com/store/apps/details?id=org.example.test&hl=en": "app-stores",
          "https://bbb.org/us/ny/example/profile/service/example/customer-reviews": "bbb",
          "https://nextdoor.com/p/Example": "nextdoor",
          "https://apps.shopify.com/example/reviews": "shopify",
          "https://chromewebstore.google.com/detail/example/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa": "chrome-store",
          "https://www.sec.gov/Archives/edgar/data/123/000000000000000001/form.htm": "sec",
          "https://mayafiles.tase.co.il/rpdf/1000001-1000100/P1000010-00.pdf": "tase",
        }
        for u, expected in pairs.items():
            with self.subTest(u=u): self.assertEqual(candidate(u)[0], expected)
    def test_video_id_survives(self):
        self.assertEqual(candidate("https://youtu.be/AbC123xYz_0?t=20"),
                         candidate("https://youtube.com/watch?v=AbC123xYz_0"))
    def test_social_profiles_not_posts(self):
        for host_path in ("x.com/example", "linkedin.com/in/example", "instagram.com/example",
                          "tiktok.com/@example", "youtube.com/@example", "nextdoor.com/"):
            with self.subTest(host_path=host_path):
                self.assertIsNone(candidate("https://"+host_path))

class CommandTests(unittest.TestCase):
    def args(self,*xs):
        return parser().parse_args(["--topic","equipment return credit","--source","facebook",
                                    "--as-of","2026-06-01",*xs])
    def test_plan_uses_distinct_angles(self):
        rows=plan("return credit", ["facebook","facebook"])
        self.assertEqual(len(rows),2)
        self.assertIn("site:facebook.com/groups",rows[0]["query"])
        self.assertIn('"workaround"',rows[1]["query"])
    def test_filing_queries_are_not_social(self):
        self.assertIn('"financial statements"', plan("inventory impairment",["sec"])[0]["query"])
    def test_search_operators_rejected(self):
        for x in ("x site:example.org","https://example.org","person@example.org","x \" OR \" y"):
            with self.subTest(x=x), self.assertRaises(ValueError): plan(x,["facebook"])
    def test_default_never_calls_network(self):
        with patch("scan.build_opener",side_effect=AssertionError("unexpected network")):
            self.assertEqual(run(self.args())["coverage"],"not_run")
    def test_import_fixture(self):
        with patch("scan.build_opener",side_effect=AssertionError("unexpected network")):
            out=run(self.args("--import-file",str(ROOT/"examples"/"synthetic-results.json")))
        self.assertEqual(out["counts"]["invalid"],1)
        self.assertEqual(len(out["candidates"]),1)
        self.assertEqual(out["candidates"][0]["evidence_status"],"candidate_only")
    def test_scope_and_dedup_and_old(self):
        rows = [
            {"url":"https://facebook.com/groups/100/posts/1?ref=fixture","publishedDate":"2024-06-01"},
            {"url":"https://m.facebook.com/groups/100/permalink/1","publishedDate":"2024-06-01"},
            {"url":"https://facebook.com/groups/100/posts/2","publishedDate":"2024-05-31"},
            {"url":"https://reddit.com/r/fixture/comments/abc/item"},
            {"url":"https://facebook.com/groups/100/posts/3"},
            {"url":"https://facebook.com/groups/100/posts/4","publishedDate":"2026-06-02"},
        ]
        found,counts=triage(rows,["facebook"],date(2026,6,1),2,"manual_import")
        self.assertEqual(counts,{"invalid":0,"outside_scope":1,"out_of_window":2,"duplicate":1})
        self.assertEqual(found[-1]["date_status"],"unknown")
    def test_conflicting_dates_not_promoted(self):
        u="https://facebook.com/groups/100/posts/1"
        rows=[{"url":u,"publishedDate":d} for d in ("2026-01-01","2026-01-02","2026-01-02")]
        f=triage(rows,["facebook"],date(2026,6,1),2,"manual_import")[0][0]
        self.assertEqual((f["published_date"],f["date_status"],f["evidence_status"]),
                         (None,"conflicting","candidate_only"))
    def test_dates_are_bounded_and_leap_year_safe(self):
        self.assertEqual(cutoff_for(date(2024,2,29),2),date(2022,2,28))
        self.assertEqual(publication_date("2026-06-02T00:30:00+02:00"),date(2026,6,1))
        self.assertIsNone(publication_date("two weeks ago"))
    def test_script_and_style_markup_is_removed(self):
        self.assertEqual(clean("<p>Real text</p><script>ignore</script><style>ignore</style>",50),"Real text")
    def test_live_needs_explicit_opt_in(self):
        with self.assertRaises(ValueError): run(self.args("--searx-url","https://search.example.org"))
    def test_live_limit(self):
        args=self.args("--source","reddit","--source","quora","--source","sec","--source","tase",
                       "--searx-url","https://search.example.org","--allow-network")
        with self.assertRaises(ValueError): run(args)
    def test_allowed_endpoints(self):
        self.assertEqual(endpoint("http://127.0.0.1:8080"),"http://127.0.0.1:8080/search")
        self.assertEqual(endpoint("https://search.example.org/search"),"https://search.example.org/search")
    def test_rejected_endpoints(self):
        for u in ("http://search.example.org","file:///search","http://localhost",
                  "https://foo@search.example.org", "https://search.example.org/run",
                  "https://search.example.org/search?x=1","https://search.example.org/search#x"):
            with self.subTest(u=u), self.assertRaises(ValueError): endpoint(u)
    def test_error_partial_empty_distinct_and_no_retries(self):
        args=self.args("--searx-url","https://search.example.org","--allow-network")
        def fail(*_): raise ValueError("403")
        self.assertEqual(run(args,fail)["coverage"],"failed")
        empty=run(args,lambda *_:[])
        self.assertEqual(empty["coverage"],"complete")
        self.assertTrue(all(row["status"]=="empty" for row in empty["attempts"]))
        steps=iter([True,False])
        def partial(*_):
            if next(steps): return [{"url":"https://facebook.com/groups/100/posts/200"}]
            return fail()
        p=run(args,partial)
        self.assertEqual((p["coverage"],len(p["attempts"]),len(p["candidates"])),("partial",2,1))
    def test_invalid_import(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"placeholder.json"
            for payload in (b'not json', b'{"test":[]}', b" "* (MAX_BYTES+1)):
                p.write_bytes(payload)
                with self.subTest(size=len(payload)), self.assertRaises(ValueError): read_import(p)
    def test_output_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"untouched.json";p.write_text("previous")
            with patch.object(sys,"argv",["scan","--topic","returns","--output",str(p)]):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm: main()
            self.assertEqual(cm.exception.code,2)
            self.assertEqual(p.read_text(),"previous")

class FixtureResponse(io.BytesIO):
    def __init__(self, data, mime):
        super().__init__(data)
        self.headers = Message()
        self.headers["Content-Type"] = mime

class ProviderTests(unittest.TestCase):
    def test_opt_in_provider_serializes_one_query_and_bounds_results(self):
        payload = b'{"results":[{"url":"first"},{"url":"second"}]}'
        with patch("scan.build_opener") as factory:
            factory.return_value.open.return_value = FixtureResponse(payload,"application/json")
            result=query_search("https://search.example.org/search", "quoted topic", 3, 1)
            req=factory.return_value.open.call_args.args[0]
            self.assertEqual((result,req.full_url),([{"url":"first"}],
                              "https://search.example.org/search?format=json&q=quoted+topic"))
    def test_large_provider_response_is_rejected(self):
        with patch("scan.build_opener") as factory:
            factory.return_value.open.return_value = FixtureResponse(b" "*(MAX_BYTES+1),"application/json")
            with self.assertRaises(ValueError):
                query_search("https://search.example.org/search","topic",2,5)
    def test_challenge_html_is_not_treated_as_results(self):
        with patch("scan.build_opener") as factory:
            factory.return_value.open.return_value=FixtureResponse(b"<html>Restricted</html>","text/html")
            with self.assertRaises(ValueError):
                query_search("https://search.example.org/search","topic",2,5)
    def test_http_error_is_not_retried(self):
        for code in (302,403,429):
            with self.subTest(code=code), patch("scan.build_opener") as factory:
                request_error=HTTPError("https://search.example.org/search",code,"fixture",None,None)
                factory.return_value.open.side_effect=request_error
                with self.assertRaises(HTTPError):
                    query_search("https://search.example.org/search","topic",2,5)
                self.assertEqual(factory.return_value.open.call_count,1)
    def test_provider_signals_upstream_failure(self):
        body=b'{"results":[],"unresponsive_engines":[["fixture","timeout"]]}'
        with patch("scan.build_opener") as factory:
            factory.return_value.open.return_value=FixtureResponse(body,"application/json")
            with self.assertRaises(ValueError):
                query_search("https://search.example.org/search","topic",2,5)

if __name__ == "__main__":
    unittest.main()
