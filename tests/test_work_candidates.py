import copy
import unittest
from scripts.work_candidates import expand_work_candidates
from scripts.auto_work_research import official_title_hint, official_identity_evidence


class WorkCandidateTests(unittest.TestCase):
    def setUp(self):
        self.c={"candidates":[{"id":"season-1","source_key":"rho-rolling-opera",
            "official_url":"https://www.teatrocivicorho.com/glispettacoli/lalirica",
            "status":"needs_review"}]}
        self.e={"evidence":[{"candidate_id":"season-1","source_key":"rho-rolling-opera",
            "source_url":self.c["candidates"][0]["official_url"],
            "status":"needs_editorial_review","event_facts":[
                {"event_title":title,"composer":composer,"venue":"Teatro Civico Roberto de Silva",
                 "date":day,"starts_at":day+"T20:00:00+01:00"}
                for title,composer,day in (
                    ("La rondine","Giacomo Puccini","2027-01-10"),
                    ("Iolanta","Pëtr Čajkovskij","2027-01-12"))]}]}

    def test_scoped_research_has_independent_identity_and_provenance(self):
        original=copy.deepcopy((self.c,self.e))
        c,e=expand_work_candidates(self.c,self.e)
        self.assertEqual(len(c["candidates"]),2)
        self.assertEqual((self.c,self.e),original)
        self.assertEqual({official_title_hint(x,e) for x in c["candidates"]},
                         {"La rondine","Iolanta"})
        for child in c["candidates"]:
            self.assertEqual(child["parent_candidate_id"],"season-1")
            self.assertTrue(official_identity_evidence(child,e))
        self.assertEqual(expand_work_candidates(c,e),(c,e))
        self.e["evidence"][0]["event_facts"].reverse()
        c2,_=expand_work_candidates(self.c,self.e)
        self.assertEqual(c,c2)

    def test_shared_ticket_or_duplicate_is_not_split(self):
        rows=self.e["evidence"][0]["event_facts"]
        rows[1].update(date=rows[0]["date"],starts_at=rows[0]["starts_at"])
        self.assertEqual(expand_work_candidates(self.c,self.e),(self.c,self.e))
        rows[1]=rows[0].copy()
        self.assertEqual(expand_work_candidates(self.c,self.e),(self.c,self.e))


if __name__=="__main__":
    unittest.main()
