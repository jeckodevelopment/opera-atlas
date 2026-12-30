"""Positive dated decisions override stale published calendars, not future repertoire."""
import unittest
from scripts.reviewed_dated_exclusions import decisions,excludes_fact,excluded_observations,retire
from scripts.reconcile_published_candidates import reconcile

class ReviewExclusionTests(unittest.TestCase):
    def setUp(self):
        self.row=decisions()[0]
        self.item={"candidate_id":"case","source_key":self.row["source_key"],
                   "source_url":self.row["source_url"],"status":"needs_editorial_review"}
        self.facts=[{"event_title":self.row["title"],"composer":self.row["composer"],
                     "venue":self.row["venue"],"date":day,"starts_at":day+"T"+clock+":00+01:00"}
                    for day,clock in self.row["slots"]]
    def test_exact_prior_dates_never_exclude_reused_url(self):
        self.assertTrue(all(excludes_fact(self.item,fact) for fact in self.facts))
        later={**self.facts[0],"date":"2028-11-20","starts_at":"2028-11-20T20:00:00+01:00"}
        self.assertFalse(excludes_fact(self.item,later))
        self.assertFalse(excludes_fact(self.item,{**self.facts[0],"venue":"Teatro Altro"}))
        evidence={"evidence":[{**self.item,"event_facts":self.facts}]}
        excluded=excluded_observations(evidence)
        self.assertEqual(excluded,{"case"})
        data={"schema_version":1,"candidates":[{"id":"case","source_key":self.row["source_key"],
             "official_url":self.row["source_url"],"status":"already_catalogued"}]}
        result,_=reconcile(data,{self.row["source_url"]},dated_excluded=excluded)
        self.assertEqual(result["candidates"][0]["status"],"excluded_nonopera")
        self.assertEqual(excluded_observations({"evidence":[{**self.item,"event_facts":[*self.facts,later]}]}),set())
    def test_retirement_keeps_all_identity_history_and_future_date(self):
        product={"key":"fixture","source_url":self.row["source_url"],"title":self.row["title"],
                 "composer":self.row["composer"],"municipality":self.row["city"],
                 "venue":self.row["venue"],"dates":self.row["slots"]+[["2028-11-20","20:00"]]}
        stage={"id":"oa-s-999999","work_id":"oa-w-001","venue_id":"oa-v-001"}
        registry={"stagings":{"fixture":stage},"performances":{
            "fixture|"+day:{"id":f"oa-r-{n+900000:06d}","staging_id":stage["id"],"original_date":day}
            for n,(day,clock) in enumerate(product["dates"])}}
        facts={"productions":[product]}
        after,ids,removed=retire(facts,registry)
        self.assertEqual(removed,4)
        self.assertEqual(after["productions"][0]["dates"],[["2028-11-20","20:00"]])
        self.assertEqual(len(ids["retired_performances"]),4)
        self.assertEqual(ids["stagings"]["fixture"],stage)
        self.assertEqual(retire(after,ids),(after,ids,0))
