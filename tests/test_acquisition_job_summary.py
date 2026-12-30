"""Job notes reflect real deltas, source errors and publication separately."""
import copy
from datetime import datetime, timezone
from pathlib import Path
import unittest

from scripts import acquisition_job_summary as summary


class AcquisitionJobSummaryTests(unittest.TestCase):
    def setUp(self):
        self.before = {
            summary.INDEX_HEALTH: {"checked_at": "old", "sources": [
                {"key":"ok", "status":"success", "last_attempt_at":"old"},
                {"key":"future", "last_attempt_at":"old"},
                {"key":"bad", "last_attempt_at":"old"},
            ]},
            summary.CANDIDATES: {"candidates":[{"id":"known", "status":"already_catalogued"}]},
            summary.EVIDENCE: {"evidence":[{"candidate_id":"known","event_facts":[{"date":"1"}]}]},
            summary.REGISTRY: {"works":{}, "stagings":{}, "performances":{"old":{"id":"r1"}}},
            summary.DISCOVERY: {"candidates":[]},
        }
        self.after = copy.deepcopy(self.before)
        self.after[summary.INDEX_HEALTH]["sources"] = [
            {"key":"ok","status":"success","last_attempt_at":"new","duration_ms":1000},
            {"key":"future","status":"unavailable_or_invalid","last_attempt_at":"new",
             "diagnostic":"future_official_programme_unverified"},
            {"key":"bad","status":"unavailable_or_invalid","last_attempt_at":"new",
             "diagnostic":"connector_execution_error","duration_ms":8000},
        ]
        self.after[summary.CANDIDATES]["candidates"].append({"id":"new","status":"needs_review","reobserves":"known"})
        self.after[summary.EVIDENCE]["evidence"][0]["checked_at"]="new"
        self.after[summary.EVIDENCE]["evidence"].append({"candidate_id":"new","event_facts":[{"date":"2"}]})
        self.after[summary.REGISTRY]["performances"]["new"]={"id":"r2"}

    def render(self, **kwargs):
        return summary.report(self.before,self.after,job="catalog",status="failure",
                    publish="Differito",started="2027-01-01T10:00:00Z",
                    now=datetime(2027,1,1,10,1,5,tzinfo=timezone.utc),**kwargs)

    def test_source_error_and_unpublished_future_are_distinguished(self):
        text = self.render()
        for value in ("Fallito","1m 05s","Differito","**Riuscite:** 1",
                      "**Programma futuro non verificato:** 1","**Anomalie:** 1",
                      "connector_execution_error","bad: 8.0s"):
            self.assertIn(value,text)

    def test_shared_pages_and_robots_are_counted_separately(self):
        rows=self.after[summary.INDEX_HEALTH]["sources"]
        rows[0]["shared_fetch_reuses"]=2
        rows[0]["robots_policy_reuses"]=8
        rows[2]["robots_policy_reuses"]=1
        self.assertIn("pagine 2 · robots già verificati/assenti 9",self.render())

    def test_delta_is_not_a_fixed_catalogue_count_or_publication_claim(self):
        text=self.render()
        self.assertIn("**Nuove identità candidate:** 1",text)
        self.assertIn("riletture di URL già noti: 1",text)
        self.assertIn("**Nuove evidenze strutturate:** 1",text)
        self.assertIn("**Evidenze con fatti modificati:** 0",text)
        self.assertIn("| Recite | 1 | 0 | 2 |",text)
        self.assertIn("non è ancora pubblicato",text)

    def test_no_scan_never_reports_old_health_as_new(self):
        self.after=copy.deepcopy(self.before)
        text=self.render()
        self.assertIn("Nessuna nuova osservazione registrata",text)
        self.assertNotIn("**Riuscite:**",text)

    def test_original_scan_survives_reset_for_replay(self):
        observed=copy.deepcopy(self.after)
        self.after=copy.deepcopy(self.before)
        text=self.render(observed=observed)
        self.assertIn("**Anomalie:** 1",text)
        self.assertIn("**Nuove identità candidate:** 1",text)
        self.assertIn("**Candidate da verificare a fine job (locale):** 0",text)

    def test_supplemental_failure_appears_even_if_national_job_succeeds(self):
        observed=copy.deepcopy(self.after)
        observed["supplemental"]={"results":{"adapter-example":
            {"outcome":"failed","duration_ms":900,"reason":"exit_1"}}}
        text=self.render(observed=observed)
        self.assertIn("| adapter-example | failed | 0.9s | exit_1 |",text)

    def test_every_acquisition_and_recovery_job_emits_notes_on_failure(self):
        workflows=Path(__file__).resolve().parents[1]/".github/workflows"
        for name,count in (("refresh-catalog.yml",2),("refresh-source-health.yml",1),
                           ("collect-candidate-details-fast.yml",1)):
            text=(workflows/name).read_text()
            self.assertEqual(text.count("name: Write acquisition job summary"),count)
            self.assertEqual(text.count("if: ${{ always() }}\n        env:\n          SUMMARY_BASE:"),count)
            self.assertIn("steps.",text)
            self.assertIn("scripts.acquisition_job_summary",text)

if __name__=="__main__":
    unittest.main()
