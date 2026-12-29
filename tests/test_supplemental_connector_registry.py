"""Preserve original connector capabilities and isolate optional failures."""
from pathlib import Path
import subprocess
import unittest

from opera_atlas.supplemental.contract import Adapter, Capability
from scripts.run_supplemental_connectors import execute, output_paths, validate


class SupplementalConnectorTests(unittest.TestCase):
    def setUp(self):
        self.state = {"schema_version": 1, "results": {}}
        self.calls = []
        self.fail = set()

    def run_command(self, command, **kwargs):
        self.calls.append((command[2],tuple(command[3:]),kwargs["timeout"]))
        return subprocess.CompletedProcess(command, 1 if command[2] in self.fail else 0)

    def test_registered_capabilities_preserve_order_and_explicit_gates(self):
        for phase in ("before-details","after-details","after-national-details"):
            execute(phase,self.state,runner=self.run_command)
        self.assertEqual(self.calls,[
            ("scripts.scan_san_carlo_secondary",("--allow-network","--sync-candidates"),None),
            ("scripts.corroborate_san_carlo_secondary",("--allow-network","--sync-review"),None),
            ("scripts.discover_san_carlo_future",("--allow-network",),240),
            ("scripts.apply_san_carlo_corroborated",(),None),
            ("scripts.collect_maggio_calendar",("--allow-network",),None),
        ])
        self.assertTrue(all(x["outcome"]=="success" for x in self.state["results"].values()))

    def test_failed_secondary_does_not_run_stale_comparison_or_bridge(self):
        self.fail.add("scripts.scan_san_carlo_secondary")
        for phase in ("before-details","after-details","after-national-details"):
            execute(phase,self.state,runner=self.run_command)
        self.assertEqual([x[0] for x in self.calls],["scripts.scan_san_carlo_secondary",
            "scripts.discover_san_carlo_future","scripts.collect_maggio_calendar"])
        self.assertEqual(self.state["results"]["napoli-review"]["outcome"],"skipped_dependency")
        self.assertEqual(self.state["results"]["napoli-secondary"]["outcome"],"failed")

    def test_future_timeout_does_not_prevent_verified_bridge(self):
        def runner(command, **kwargs):
            if command[2]=="scripts.discover_san_carlo_future":
                raise subprocess.TimeoutExpired(command,240)
            return self.run_command(command,**kwargs)
        for phase in ("before-details","after-details"):
            execute(phase,self.state,runner=runner)
        self.assertEqual(self.state["results"]["napoli-future"]["outcome"],"timeout")
        self.assertEqual(self.state["results"]["napoli-review"]["outcome"],"success")

    def test_required_storage_or_integrity_failure_stops_publication(self):
        self.fail.add("scripts.collect_maggio_calendar")
        with self.assertRaises(RuntimeError):
            execute("after-national-details",self.state,runner=self.run_command)
        self.assertEqual(self.state["results"]["firenze-monthly"]["outcome"],"failed")

    def test_only_registered_review_checkpoint_outputs(self):
        self.assertEqual(len(output_paths("after-details")),8)
        self.assertEqual(output_paths("after-national-details"),["data/maggio-calendar-health.json"])
        self.assertEqual(output_paths("before-details"),[])
        with self.assertRaises(ValueError):
            validate((Adapter("bad",(Capability("bad","before-details","scripts.x",requires=("not-defined",)),),()),))

    def test_workflow_no_longer_names_these_venues_or_scripts(self):
        text=(Path(__file__).resolve().parents[1]/".github/workflows/refresh-catalog.yml").read_text()
        for name in ("scan_san_carlo_secondary","corroborate_san_carlo_secondary",
                     "discover_san_carlo_future","apply_san_carlo_corroborated","collect_maggio_calendar",
                     "data/san-carlo-","data/maggio-calendar-health.json"):
            self.assertNotIn(name,text)
        for phase in ("before-details","after-details","after-national-details"):
            self.assertIn(f"scripts.run_supplemental_connectors --phase {phase}",text)

if __name__=="__main__":
    unittest.main()
