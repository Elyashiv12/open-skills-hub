from pathlib import Path
from datetime import date
import io
import tempfile
import contextlib
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from adaptive_queries import compose, stats, topic_terms, hint_label
from adaptive_scan import add_round, execute_public_round, main
from adaptive_state import import_hits, locked, new_state, read, report, review, review_batch

CASE="https://facebook.com/groups/100000000000000/posts/123400000000000"
SECOND="https://facebook.com/groups/100000000000000/posts/123400000000001"
BASE=dict(topic="tracking equipment return credits",audience="repair shops",market="",
          terms=[],sources=["facebook"],language="en",mode="focused",as_of="2026-06-01",years=2)

def ready():
    s=new_state(BASE)
    queries=add_round(s,8)
    q=next(x for x in queries if x["angle"]=="incident")
    import_hits(s,q["id"],[{"url":CASE,"title":"We had to track it manually",
                           "content":"Spent hours tracking the credits."}],"test")
    row=dict(query_id=q["id"],url=CASE,label="firsthand",independence_group="incident-a",
             original_checked=True,event_date="2026-05-20",observation="They kept a shared returns spreadsheet.")
    return s,q,row

class AdaptiveTest(unittest.TestCase):
    def test_topic_is_translated_to_shorter_variants(self):
        self.assertIn("equipment return credits",topic_terms("how can we track equipment return credits","en"))
    def test_plan_has_facebook_group_and_page_queries(self):
        q=compose(BASE,new_state(BASE),8)
        self.assertTrue(any(x["query"].startswith("site:facebook.com/groups ") for x in q))
        self.assertTrue(any(x["query"].startswith("site:facebook.com ") for x in q))
        self.assertTrue(any(x["angle"]=="counter" for x in q))
    def test_hebrew_terms_and_custom_topics(self):
        cfg={**BASE,"topic":"ניהול זיכויים","language":"he","terms":["זיכוי אחרי החזרה"]}
        q=compose(cfg,new_state(cfg),8)
        self.assertTrue(any("זיכוי אחרי החזרה" in x["query"] for x in q))
        self.assertTrue(any("כבר פתרנו" in x["query"] for x in q if x["angle"]=="counter"))
    def test_different_sources_and_modes(self):
        cfg={**BASE,"mode":"product","sources":["facebook","reddit","sec"]}
        rows=compose(cfg,new_state(cfg),9)
        self.assertEqual(set(x["source"] for x in rows),set(cfg["sources"]))
        self.assertEqual(next(x["angle"] for x in rows if x["source"]=="facebook"),"tool")
        self.assertTrue(any("sec.gov/Archives/edgar/data" in x["query"] for x in rows))
    def test_promotion_is_only_a_hint(self):
        self.assertEqual(hint_label("Book a demo with us now","en"),"possible-promotion")
        s,_,_=ready()
        self.assertEqual(s["candidates"][0]["evidence_status"],"candidate_only")
        self.assertIn("review_hint",s["candidates"][0])
    def test_round_requires_measured_attempt(self):
        s=new_state(BASE);add_round(s,8)
        with self.assertRaises(ValueError): add_round(s,8)
    def test_feedback_changes_next_round_and_preserves_challenge(self):
        s,q,row=ready()
        control=compose(BASE,s,8)
        phrase="shared returns spreadsheet"
        review(s,dict(row,approved_phrase=phrase))
        learned=add_round(s,8)
        self.assertFalse(any(phrase in x["query"] for x in control))
        self.assertTrue(any(phrase in x["query"] and x["basis"]=="approved-vocabulary" for x in learned))
        self.assertTrue(any(x["angle"]=="counter" for x in learned))
        self.assertGreater(next(x["rank"] for x in learned if x["angle"]==q["angle"]),
                           next(x["rank"] for x in control if x["angle"]==q["angle"]))
    def test_duplicates_never_inflate_or_reuse_query(self):
        s,q,row=ready(); review(s,row)
        import_hits(s,q["id"],[{"url":SECOND}],"test")
        review(s,dict(row,url=SECOND))
        self.assertEqual(stats(s)[("facebook","incident")]["reviewed"],1)
        self.assertEqual(len(report(s)["incidence_groups"]),1)
        old={x["query"] for x in s["queries"]}
        self.assertTrue(old.isdisjoint(x["query"] for x in add_round(s,8)))
    def test_private_note_stays_out_of_plan_and_public_report(self):
        s,_,_=ready()
        review(s,dict(origin="authorized-local",local_ref="interview-1",label="firsthand",
                      original_checked=True,event_date="2026-04-01",independence_group="internal-1",
                      observation="Confidential local phrase."))
        self.assertFalse(stats(s))
        self.assertNotIn("Confidential",str(compose(BASE,s,8)))
        self.assertEqual(len(report(s)["observations"]),1)
        self.assertFalse(report(s,True)["observations"])
    def test_private_phrase_cannot_be_approved(self):
        s,_,_=ready()
        with self.assertRaises(ValueError):
            review(s,dict(origin="authorized-local",local_ref="x",label="firsthand",independence_group="g",
                          approved_phrase="secret details"))
    def test_phrase_needs_review_and_in_scope_event_date(self):
        for updates in (dict(original_checked=False),dict(event_date=None),dict(label="promotion"),
                        dict(event_date="2020-05-01"),dict(observation="Nothing matching.")):
            s,_,row=ready()
            with self.subTest(updates=updates),self.assertRaises(ValueError):
                review(s,{**row,"approved_phrase":"shared returns spreadsheet",**updates})
    def test_unavailable_is_not_negative_demand(self):
        s,_,row=ready()
        review(s,dict(row,label="unavailable",original_checked=False,event_date=None))
        self.assertEqual(stats(s)[("facebook","incident")]["reviewed"],0)
        self.assertEqual(stats(s)[("facebook","incident")]["coverage_errors"],1)
    def test_public_reviews_must_match_real_candidates(self):
        s,_,row=ready()
        with self.assertRaises(ValueError): review(s,dict(row,url=SECOND))
    def test_batch_is_atomic_on_bad_row(self):
        s,_,row=ready()
        with self.assertRaises(ValueError): review_batch(s,[row,dict(row,label=" invented ")])
        self.assertEqual(s["reviews"],[])
    def test_live_fetch_needs_opt_in_and_only_sends_queries(self):
        s=new_state(BASE);add_round(s,4)
        def mock(url,query,timeout,limit):
            self.assertTrue(query.startswith("site:facebook.com"))
            return [{"url":CASE}]
        with self.assertRaises(ValueError): execute_public_round(s,"https://search.example.org",False,2,2,mock)
        self.assertEqual(len(execute_public_round(s,"https://search.example.org",True,2,2,mock)),4)
        with self.assertRaises(ValueError): execute_public_round(s,"https://search.example.org",True,2,2,mock)
    def test_failures_logged_and_never_mean_zero_demand(self):
        s=new_state(BASE);add_round(s,3)
        def mock(*_): raise OSError("synthetic failure")
        result=execute_public_round(s,"https://search.example.org",True,2,2,mock)
        self.assertTrue(all(x["status"]=="provider_error" for x in result))
        self.assertFalse(report(s)["incidence_groups"])
    def test_campaign_isolation_and_persistence(self):
        with tempfile.TemporaryDirectory() as folder:
            a=Path(folder)/"a.json"; b=Path(folder)/"b.json"
            with contextlib.redirect_stdout(io.StringIO()):
                main(["--state",str(a),"init","--topic","shop credits"])
                main(["--state",str(b),"init","--topic","course scheduling"])
                main(["--state",str(a),"plan","--budget","4"])
            self.assertEqual(read(a)["round"],1)
            self.assertEqual(read(b)["round"],0)
    def test_lock_rejects_concurrent_campaign_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"x.json"
            with locked(path):
                with self.assertRaises(ValueError),locked(path):
                    pass

if __name__=="__main__":
    unittest.main()
