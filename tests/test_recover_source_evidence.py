"""Deferred review evidence is merged independently, never overwriting main."""
import copy
import hashlib
import json
import unittest
from scripts import recover_source_evidence as recovery


class RecoverSourceEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.config=json.loads(recovery.CONFIG.read_text())
        self.key="scala-season-2026-27"
        self.urls=["https://www.teatroallascala.org/it/stagione/2026-2027/opera/otello.html",
                   "https://www.teatroallascala.org/it/stagione/2026-2027/opera/don-giovanni.html"]
        self.rows=[{"id":"oa-index-"+hashlib.sha256((self.key+"|"+url).encode()).hexdigest()[:20],
                    "source_key":self.key,"official_url":url,"status":"already_catalogued"}
                   for url in self.urls]
        self.evidence=[{"candidate_id":r["id"],"source_key":self.key,"source_url":r["official_url"],
                        "status":"needs_editorial_review","event_facts":[{"date":"2027-01-01"}]}
                       for r in self.rows]
        self.empty_c={"schema_version":1,"candidates":[]}
        self.empty_e={"schema_version":1,"evidence":[]}
        self.bundle={"schema_version":1,"config":copy.deepcopy(self.config),"changes":{
            "candidates":recovery.delta(self.empty_c,{"schema_version":1,"candidates":self.rows},
                                         "candidates","id"),
            "evidence":recovery.delta(self.empty_e,{"schema_version":1,"evidence":self.evidence},
                                       "evidence","candidate_id")}}

    def test_import_independent_new_rows_and_reclassify(self):
        c,e,r=recovery.recover(self.bundle,self.config,self.empty_c,self.empty_e,reviewed=set())
        self.assertEqual(r,{"imported_candidates":2,"imported_evidence":2,"withheld":0})
        self.assertTrue(all(x["status"]=="needs_review" for x in c["candidates"]))
        self.assertCountEqual(e["evidence"],self.evidence)

    def test_concurrent_evidence_never_overwritten_other_candidate_recovers(self):
        newer={**self.evidence[0],"event_facts":[{"date":"2027-02-01"}]}
        current={"schema_version":1,"evidence":[newer]}
        c,e,r=recovery.recover(self.bundle,self.config,self.empty_c,current,reviewed=set())
        self.assertEqual(r["imported_evidence"],1)
        self.assertEqual(r["withheld"],1)
        self.assertIn(newer,e["evidence"])
        self.assertIn(self.evidence[1],e["evidence"])

    def test_changed_policy_or_code_withholds_observations(self):
        changed=copy.deepcopy(self.config)
        next(x for x in changed["sources"] if x["key"]==self.key)["min_links"]+=1
        for config,compatible in [(changed,True),(self.config,False)]:
            c,e,r=recovery.recover(self.bundle,config,self.empty_c,self.empty_e,
                                   reviewed=set(),compatible=compatible)
            self.assertEqual((c,e),(self.empty_c,self.empty_e))
            self.assertEqual(r["withheld"],4)

    def test_historical_config_may_precede_new_source(self):
        historical=copy.deepcopy(self.config)
        removed=next(x for x in historical["sources"] if x["key"]!=self.key)
        historical["sources"].remove(removed)
        self.bundle["config"]=historical
        c,e,r=recovery.recover(self.bundle,self.config,self.empty_c,self.empty_e,reviewed=set())
        self.assertEqual(r["imported_candidates"],2)
        self.assertEqual(r["imported_evidence"],2)
        with self.assertRaises(ValueError):
            recovery.validate_config(historical)

    def test_deletions_not_replayed(self):
        before={"schema_version":1,"candidates":self.rows}
        self.assertEqual(recovery.delta(before,self.empty_c,"candidates","id"),[])

    def test_handoff_precedes_offline_validation(self):
        workflow=(recovery.ROOT/".github/workflows/refresh-catalog.yml").read_text()
        acquisition,offline=workflow.split("\n  recover_from_checkpoint:",1)
        self.assertIn("retention-days: 30",acquisition)
        self.assertIn("actions/upload-artifact@",acquisition)
        self.assertIn("actions/download-artifact@",offline)
        self.assertLess(offline.index("scripts.recover_source_evidence import"),
                        offline.index("scripts.catalog_finalize --profile recovery-prepare"))
        self.assertNotIn("--allow-network",offline)


if __name__=="__main__":
    unittest.main()
