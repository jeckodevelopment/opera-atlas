"""A grouped snapshot produces exactly the independent generator outputs."""
import json
import unittest
from unittest.mock import patch

from scripts import build_verified_catalog as legacy
from scripts import publish_catalog_v2 as v2
from scripts import publish_work_editorial as editorial
from scripts.publish_core_snapshot import publish_core


class CoreSnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts=json.loads(legacy.MANIFEST.read_text(encoding="utf-8"))
        cls.registry=json.loads(v2.REGISTRY.read_text(encoding="utf-8"))
        from scripts.reviewed_double_bills import migrate
        cls.facts,cls.registry,_=migrate(cls.facts,cls.registry)
        cls.legacy=legacy.build(cls.facts)
        cls.blobs,cls.manifest=v2.release_parts(cls.facts,cls.registry)
        cls.editorial=editorial.build_editorial(
            cls.facts,cls.registry,json.loads(editorial.EDITORIAL.read_text(encoding="utf-8")),
            history=json.loads(editorial.HISTORY.read_text(encoding="utf-8")))

    def test_grouped_publication_matches_separate_generators_and_builds_once(self):
        with patch("scripts.daily_ingest._write_atomic"), \
             patch.object(legacy,"build",wraps=legacy.build) as build, \
             patch.object(v2,"legacy_build",side_effect=AssertionError("redundant legacy build")), \
             patch.object(editorial,"assemble",side_effect=AssertionError("redundant graph build")), \
             patch.object(legacy,"write_catalog") as write_legacy, \
             patch.object(v2,"_publish_release") as write_v2, \
             patch.object(editorial,"_publish_result") as write_editorial:
            publish_core(include_editorial=True)
        build.assert_called_once_with(self.facts)
        write_legacy.assert_called_once_with(self.legacy)
        write_v2.assert_called_once_with(self.registry,self.blobs,self.manifest)
        write_editorial.assert_called_once_with(self.editorial)

    def test_without_editorial_does_not_run_its_publication(self):
        with patch("scripts.daily_ingest._write_atomic"), \
             patch.object(legacy,"write_catalog"), patch.object(v2,"_publish_release"), \
             patch.object(editorial,"_publish_result") as write_editorial:
            publish_core(include_editorial=False)
        write_editorial.assert_not_called()

    def test_failure_in_canonical_graph_never_publishes_v2_or_editorial(self):
        with patch.object(legacy,"write_catalog"), \
             patch.object(v2,"_assemble_from_legacy",side_effect=ValueError("invalid graph")), \
             patch.object(v2,"_publish_release") as write_v2, \
             patch.object(editorial,"_publish_result") as write_editorial:
            with self.assertRaisesRegex(ValueError,"invalid graph"):
                publish_core(include_editorial=True)
        write_v2.assert_not_called()
        write_editorial.assert_not_called()


if __name__=="__main__":
    unittest.main()
