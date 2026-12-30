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

    def test_mantova_postponement_preserves_replacement(self):
        row=next(x for x in decisions() if x["reason"]=="official_postponement")
        item={"source_key":row["source_key"],"source_url":row["source_url"]}
        old={"event_title":row["title"],"composer":row["composer"],
             "venue":row["source_venue"],"date":"2026-12-20",
             "starts_at":"2026-12-20T17:30:00+01:00"}
        new={**old,"date":"2027-02-06","starts_at":"2027-02-06T20:00:00+01:00"}
        self.assertTrue(excludes_fact(item,old))
        self.assertFalse(excludes_fact(item,new))
        from scripts.build_verified_catalog import MANIFEST
        from scripts.publish_catalog_v2 import REGISTRY
        import json
        facts=json.loads(MANIFEST.read_text())
        registry=json.loads(REGISTRY.read_text())
        after,ids,_=retire(facts,registry)
        self.assertNotIn("historical-2026-mantova-la-traviata",ids["stagings"])
        self.assertEqual(ids["retired_performances"]["oa-r-001308"]["reason"],"official_postponement")
        self.assertEqual(ids["stagings"]["auto-mantova-traviata-2027"]["id"],"oa-s-000448")
        self.assertEqual(ids["performances"]["auto-mantova-traviata-2027|2027-02-06"]["id"],"oa-r-001629")
        self.assertEqual(retire(after,ids),(after,ids,0))

    def test_mantova_two_official_pages_do_not_duplicate_replacement(self):
        import json
        from datetime import date
        from scripts.build_verified_catalog import MANIFEST
        from scripts.publish_catalog_v2 import REGISTRY,assemble
        from scripts.auto_catalogue import SOURCE_ALLOWLIST,promote
        from opera_atlas.mantova_sociale_opera import matches_published_slots
        load=lambda p:json.loads(p.read_text())
        original,ids,_=retire(load(MANIFEST),load(REGISTRY))
        url="https://www.teatrosocialemantova.it/it-it/la-traviata-v3.aspx"
        key="mantova-sociale-rolling-opera"
        observation={"candidate_id":"case","source_key":key,"source_url":url,
                     "status":"needs_editorial_review","event_facts":[{"event_title":"La traviata",
                     "composer":"Giuseppe Verdi","venue":"Teatro Sociale","date":"2027-02-06",
                     "starts_at":"2027-02-06T20:00:00+01:00"}]}
        candidate={"id":"case","source_key":key,"official_url":url,"status":"needs_review"}
        self.assertTrue(matches_published_slots(observation,original))
        a,b,c,report=promote(original,ids,{"evidence":[observation]},{"candidates":[candidate]},
                            load(SOURCE_ALLOWLIST)["urls"],today=date(2026,12,30))
        self.assertEqual((report["new_recite"],report["new_stagings"]),(0,0),report)
        self.assertEqual(b["performances"],ids["performances"])
        assemble(a,b,approved_extra=set(c))
