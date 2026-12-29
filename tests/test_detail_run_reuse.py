"""Only successful, unchanged evidence can skip a same-run detail request."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from opera_atlas.controlled_fetch import FetchUnavailable
from scripts import collect_candidate_details as details


class DetailRunReuseTests(unittest.TestCase):
    def setUp(self):
        self.source=next(row for row in json.loads(details.CONFIG.read_text())["sources"]
                         if row["key"]=="scala-season-2026-27")
        self.item={"id":"test-detail","source_key":self.source["key"],
                   "official_url":"https://www.teatroallascala.org/it/stagione/2026-2027/opera/otello.html",
                   "status":"needs_review"}
        self.candidates={"schema_version":1,"candidates":[self.item]}
        self.evidence={"candidate_id":self.item["id"],"source_key":self.item["source_key"],
                       "source_url":self.item["official_url"],"content_sha256":"a"*64,
                       "checked_at":"2026-12-02T18:00:00+00:00","status":"needs_editorial_review",
                       "event_facts":[{"event_title":"Otello","date":"2027-01-01"}]}
        self.previous={"schema_version":1,"evidence":[self.evidence]}
        self.outcome={"candidate_id":self.item["id"],"outcome":"facts_found","rows":1}
        self.record={"source":copy.deepcopy(self.source),"evidence":copy.deepcopy(self.evidence),
                     "outcome":copy.deepcopy(self.outcome)}
        self.records={self.item["id"]:self.record}

    def test_exact_verified_evidence_skips_http_and_retains_observation(self):
        fetcher=Mock(side_effect=AssertionError("duplicate request"))
        with patch.object(details,"selected_candidates",return_value=[self.item]):
            result,health=details.collect(self.candidates,self.previous,network_enabled=True,
                                         fetcher=fetcher,reusable=self.records)
        fetcher.assert_not_called()
        self.assertEqual(result,self.previous)
        self.assertEqual(health,[{**self.outcome,"reused_in_run":True,
                                 "observed_at":self.evidence["checked_at"]}])
        self.assertEqual(details.update_detail_run_state(
            self.records,self.candidates,{self.source["key"]:self.source},result,health)["records"],
            self.records)

    def test_changed_evidence_source_or_candidate_requires_retry(self):
        for what in ("evidence","source","candidate","failure","zero_rows"):
            with self.subTest(what=what):
                record=copy.deepcopy(self.record)
                if what=="evidence":
                    record["evidence"]["content_sha256"]="b"*64
                elif what=="source":
                    record["source"]["min_links"]+=1
                elif what=="candidate":
                    record["evidence"]["source_url"]+="?changed"
                elif what=="failure":
                    record["outcome"]["outcome"]="unavailable_or_unstructured"
                else:
                    record["outcome"]["rows"]=0
                fetcher=Mock(side_effect=FetchUnavailable("test failure"))
                with patch.object(details,"selected_candidates",return_value=[self.item]):
                    result,health=details.collect(self.candidates,self.previous,
                        network_enabled=True,fetcher=fetcher,
                        reusable={self.item["id"]:record})
                fetcher.assert_called_once()
                self.assertEqual(health[0]["outcome"],"unavailable_or_unstructured")
                self.assertEqual(details.update_detail_run_state(
                    self.records,self.candidates,{self.source["key"]:self.source},
                    result,health)["records"],{})

    def test_state_records_only_current_positive_observations(self):
        sources={self.source["key"]:self.source}
        state=details.update_detail_run_state({},self.candidates,sources,self.previous,
                                             [self.outcome])
        self.assertEqual(state["records"],self.records)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"run.json"
            self.assertEqual(details.load_detail_run_state(path),{})
            path.write_text("invalid json")
            self.assertEqual(details.load_detail_run_state(path),{})
            path.write_text(json.dumps(state))
            self.assertEqual(details.load_detail_run_state(path),self.records)

    def test_only_national_workflow_shares_state_across_two_generic_passes(self):
        root=details.ROOT/".github/workflows"
        workflow=(root/"refresh-catalog.yml").read_text()
        token='--run-state "$RUNNER_TEMP/atlas-detail-scan.json"'
        calls=[line for line in workflow.splitlines()
               if "python -m scripts.collect_candidate_details --allow-network" in line]
        self.assertEqual(len(calls),2)
        self.assertTrue(all("--source-key" not in line for line in calls))
        self.assertTrue(all(token in line for line in calls))
        self.assertNotIn("--run-state",(root/"collect-candidate-details-fast.yml").read_text())


if __name__=="__main__":
    unittest.main()
