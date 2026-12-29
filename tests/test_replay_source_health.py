"""Reconcile actual scanner observations without a second HTTP scan."""
import copy
import json
import unittest
from scripts import replay_source_health as replay
from opera_atlas.reobservations import base_id, observation_id


class SourceHealthReplayTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(replay.CONFIG.read_text())
        self.keys = [x["key"] for x in self.config["sources"]]
        self.key = "scala-season-2026-27"
        self.other = "arena-festival-2027"
        self.t0 = "2026-12-29T20:00:00+00:00"
        self.t1 = "2026-12-29T20:15:00+00:00"
        self.t2 = "2026-12-29T20:30:00+00:00"
        self.url = "https://www.teatroallascala.org/it/stagione/2026-2027/opera/otello.html"
        self.newurl = "https://www.teatroallascala.org/it/stagione/2026-2027/opera/don-giovanni.html"

    def health(self, time):
        return {"schema_version": 1, "checked_at": time, "sources": [
            {"key": k, "status": "success", "links": 5,
             "last_attempt_at": time, "last_success_at": time,
             "last_successful_links": 5, "current_scan_verified": True,
             "consecutive_failures": 0, "first_failure_at": None}
            for k in self.keys
        ]}

    def row(self, url, status="needs_review", **kw):
        return {"id": base_id(self.key, url), "source_key": self.key,
                "official_url": url, "status": status, "first_seen": self.t0,
                "last_seen": self.t0, **kw}

    def candidates(self, *rows):
        return {"schema_version": 1, "candidates": list(rows)}

    def test_concurrent_terminal_decisions_preserved_and_new_url_imported(self):
        base = self.candidates(self.row(self.url))
        local = self.candidates({**self.row(self.url), "last_seen":self.t1},
                                self.row(self.newurl, "already_catalogued"))
        current = self.candidates(self.row(self.url, "already_catalogued"))
        h,c,r = replay.replay(self.config, self.health(self.t0), self.health(self.t1),
                              current, local, base, reviewed=set())
        rows = {x["official_url"]:x for x in c["candidates"]}
        self.assertEqual(rows[self.url]["status"],"already_catalogued")
        self.assertEqual(rows[self.newurl]["status"],"needs_review")
        self.assertEqual(r["new_candidates"],1)
        self.assertEqual(h["checked_at"],self.t1)
        # Second replay is idempotent and preserves previous decision.
        hh,cc,rr = replay.replay(self.config,h,self.health(self.t1),c,local,base,reviewed=set())
        self.assertEqual((hh,cc),(h,c))
        self.assertEqual(rr,{"source_observations_replayed":0,"new_candidates":0})

    def test_newer_source_wins_and_failure_does_not_create_success(self):
        current = self.health(self.t0)
        local = self.health(self.t1)
        old = next(x for x in current["sources"] if x["key"]==self.other)
        old.update(last_attempt_at=self.t2,last_success_at=self.t2)
        current["checked_at"]=self.t2
        fail = next(x for x in local["sources"] if x["key"]==self.key)
        fail.update(status="unavailable_or_invalid",links=0,current_scan_verified=False)
        h,_,_ = replay.replay(self.config,current,local,self.candidates(),self.candidates(),
                               self.candidates(),reviewed=set())
        rows={x["key"]:x for x in h["sources"]}
        self.assertEqual(rows[self.other],old)
        self.assertEqual(rows[self.key]["last_success_at"],self.t0)
        self.assertEqual(rows[self.key]["consecutive_failures"],1)
        self.assertFalse(rows[self.key]["current_scan_verified"])
        self.assertEqual(h["checked_at"],self.t2)

    def test_removed_legacy_row_not_resurrected(self):
        base=self.candidates(self.row(self.url))
        local=self.candidates({**self.row(self.url),"last_seen":self.t1})
        _,c,_=replay.replay(self.config,self.health(self.t0),self.health(self.t1),
                            self.candidates(),local,base,reviewed=set())
        self.assertEqual(c,self.candidates())

    def test_independent_observation_replayed_by_id_not_just_url(self):
        parent=self.row(self.url,"already_catalogued")
        index="https://www.teatroallascala.org/it/stagione/2026-2027/index.html"
        obs={**self.row(self.url), "id":observation_id(self.key,self.url,index,"2026-12"),
             "reobserves":parent["id"],"observation_index_url":index,
             "observation_month":"2026-12"}
        base=self.candidates(parent)
        _,c,r=replay.replay(self.config,self.health(self.t0),self.health(self.t1),
                             base,self.candidates(parent,obs),base,reviewed=set())
        self.assertEqual({x["id"] for x in c["candidates"]},{parent["id"],obs["id"]})
        self.assertEqual(r["new_candidates"],1)

    def test_config_and_policy_changes_do_not_replay_stale_network_data(self):
        self.assertFalse(replay.compatible_inputs(["scripts/discover_season_indexes.py"]))
        self.assertFalse(replay.compatible_inputs(["data/season-index-config.json"]))
        self.assertFalse(replay.compatible_inputs(["data/evergreen-reusability-audit.json"]))
        self.assertTrue(replay.compatible_inputs(["data/candidate-detail-evidence.json"]))
        for unrelated in ("scripts/acquisition_job_summary.py","scripts/run_supplemental_connectors.py",
                          "scripts/reviewed_migrations.py","opera_atlas/supplemental/napoli.py"):
            self.assertTrue(replay.compatible_inputs([unrelated]),unrelated)
        self.assertFalse(replay.compatible_inputs(["opera_atlas/napoli_san_carlo.py"]))
        wrong=self.health(self.t1);wrong["sources"].pop()
        with self.assertRaises(ValueError):
            replay.replay(self.config,self.health(self.t0),wrong,self.candidates(),
                          self.candidates(),self.candidates(),reviewed=set())


if __name__ == "__main__":
    unittest.main()
