import unittest
from unittest.mock import patch

from scripts import publish_catalog_v2, publish_work_editorial


class TransactionTimeEvidenceTests(unittest.TestCase):
    def test_catalog_uses_transaction_evidence(self):
        facts, registry, times = {}, {}, {"schema_version": 1, "times": {}}
        with patch.object(publish_catalog_v2, "legacy_build", return_value={}) as build, \
             patch.object(publish_catalog_v2, "_assemble_from_legacy", return_value={}):
            publish_catalog_v2.assemble(facts, registry, time_evidence=times)
        build.assert_called_once_with(facts, evidence=times, approved_extra=None)

    def test_editorial_uses_same_transaction_evidence(self):
        times = {"schema_version": 1, "times": {}}
        with patch.object(publish_work_editorial, "assemble", return_value={}) as assemble, \
             patch.object(publish_work_editorial, "_build_editorial_from_graph", return_value={}):
            publish_work_editorial.build_editorial({}, {}, {}, time_evidence=times)
        assemble.assert_called_once_with({}, {}, approved_extra=None, time_evidence=times)


if __name__ == "__main__":
    unittest.main()
