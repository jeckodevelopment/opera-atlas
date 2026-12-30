"""Reviewed fixes retain scope, sequence and canonical integrity gates."""
from pathlib import Path
from unittest.mock import patch
import unittest

from scripts import reviewed_migrations as migrations


class ReviewedMigrationsTests(unittest.TestCase):
    def test_registered_original_operations_and_phase_order(self):
        actual={k: [fn.__module__ for fn in calls] for k,calls in migrations.PHASES.items()}
        self.assertEqual(actual,{
            "cached-preflight":["scripts.repair_livorno_mascagni_staging","scripts.reviewed_dated_exclusions"],
            "acquisition-review":["scripts.apply_rovigo_additional_reviewed","scripts.apply_rovigo_public_reviewed"],
            "canonical-repair":["scripts.repair_petruzzelli_mixed_program","scripts.reconcile_fenice_malibran","scripts.reconcile_catania_metropolitan","scripts.reviewed_dated_exclusions"],
            "cached-review":["scripts.apply_rovigo_public_reviewed"],
        })

    def test_global_migration_failure_is_a_publication_gate(self):
        calls=[]
        def first():
            calls.append("first")
            raise ValueError("integrity")
        def second():
            calls.append("second")
        with patch.object(migrations,"PHASES",{"test":(first,second)}):
            with self.assertRaises(ValueError):
                migrations.run("test")
        self.assertEqual(calls,["first"])

    def test_workflows_do_not_execute_venue_specific_edits_directly(self):
        root=Path(__file__).resolve().parents[1]/".github/workflows"
        for workflow in ("refresh-catalog.yml","publish-cached-catalog.yml"):
            text=(root/workflow).read_text()
            for calls in migrations.PHASES.values():
                for fn in calls:
                    self.assertNotIn("python -m "+fn.__module__,text)
            self.assertLess(text.index("scripts.reviewed_migrations --phase canonical-repair"),
                            text.index("scripts.publish_cached_known"))

if __name__=="__main__":
    unittest.main()
