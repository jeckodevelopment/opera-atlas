"""F1 registry audit tests are isolated and never request network or change data."""
import unittest

from scripts.audit_source_registry import audit
from scripts.source_automation import INDEX_VENUES, DAILY_VENUES, ROOT
import json


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class SourceRegistryAuditTests(unittest.TestCase):
    def setUp(self):
        self.directory = load("data/venue-directory.json")
        self.index = load("data/season-index-config.json")
        self.daily = load("data/daily-source-config.json")
        self.health = load("data/season-index-health.json")

    def test_real_registry_invariants_and_complete_reporting(self):
        result = audit(self.directory, self.index, self.daily, self.health)
        self.assertEqual(result["venues"], len(self.directory["venues"]))
        self.assertEqual(result["index_sources"], len(self.index["sources"]))
        self.assertEqual(result["detail_sources"], len(self.daily["sources"]))
        for key in (
            "duplicate_venue_ids", "duplicate_venue_profiles",
            "duplicate_index_keys", "duplicate_detail_keys",
            "index_unknown_venue_targets", "daily_unmapped_adapters",
            "daily_unknown_venue_targets", "index_invalid_urls",
        ):
            self.assertFalse(result[key], (key, result[key]))
        # Deliberately report unmapped new season indexes; never auto-link them
        # by a shared city or festival name.
        self.assertEqual(
            result["index_missing_explicit_mapping"],
            sorted(set(s["key"] for s in self.index["sources"]) - set(INDEX_VENUES)),
        )
        self.assertEqual(
            result["index_missing_health"],
            sorted(set(s["key"] for s in self.index["sources"]) -
                   set(s["key"] for s in self.health["sources"])),
        )

    def test_unmapped_index_is_reported_not_silently_assigned(self):
        sample = {
            "sources": [{"key": "new-season-future",
                         "url": "https://example.org/calendar",
                         "official_url": "https://example.org/"}]
        }
        report = audit(
            self.directory, sample, {"sources": []}, {"sources": []},
            index_venues={}, daily_venues={},
        )
        self.assertEqual(report["index_missing_explicit_mapping"],
                         ["new-season-future"])
        self.assertEqual(report["index_missing_health"], ["new-season-future"])
        self.assertEqual(report["index_unknown_venue_targets"], [])

    def test_unknown_explicit_target_is_detected(self):
        report = audit(
            self.directory,
            {"sources": [{"key": "fake", "url": "https://example.org/",
                          "official_url": "https://example.org/"}]},
            {"sources": []},
            {"sources": [{"key": "fake"}]},
            index_venues={"fake": ("Unknown City|Unknown Theatre",)},
            daily_venues={},
        )
        self.assertEqual(report["index_unknown_venue_targets"],
                         [("fake", "Unknown City|Unknown Theatre")])

    def test_two_verified_rolling_sources_preserve_physical_venue_identity(self):
        from scripts.source_automation import INDEX_VENUES, build
        expected = {
            "macerata-festival-rolling": "Macerata|Arena Sferisterio",
            "filarmonico-verona-rolling-opera": "Verona|Teatro Filarmonico",
        }
        configured = {row["key"] for row in self.index["sources"]}
        for source, target in expected.items():
            self.assertIn(source, configured)
            self.assertEqual(INDEX_VENUES[source], (target,))

        # Only the exact mapped venue may become operational from these scans.
        checks = {"sources": [
            {"key": key, "status": "success", "current_scan_verified": True}
            for key in expected
        ]}
        report = build(self.directory, self.daily, {"sources": []},
                       self.index, checks)
        rows = {row["city"] + "|" + row["venue"]: row
                for row in report["venues"]}
        for source, venue in expected.items():
            self.assertEqual(rows[venue]["status"], "operational")
            self.assertIn(source, [item["source_key"] for item in rows[venue]["sources"]])
        self.assertNotEqual(rows["Verona|Arena di Verona"]["status"], "operational")

    def test_unmapped_index_evidence_keeps_failure_distinct_from_success(self):
        indexes = {"sources": [
            {"key": "future", "official_url": "https://example.org/",
             "url": "https://example.org/2028", "access_status": "approved"},
            {"key": "existing", "official_url": "https://example.org/",
             "url": "https://example.org/2027", "access_status": "approved"},
        ]}
        health = {"sources": [
            {"key": "future", "status": "unavailable_or_invalid",
             "diagnostic": "future_official_programme_unverified"},
            {"key": "existing", "status": "success",
             "current_scan_verified": True},
        ]}
        result = audit(self.directory, indexes, {"sources": []}, health,
                       index_venues={}, daily_venues={})
        evidence = {row["source_key"]: row
                    for row in result["unmapped_index_evidence"]}
        self.assertEqual(len(evidence), 2)
        self.assertFalse(evidence["future"]["verified_success"])
        self.assertEqual(evidence["future"]["diagnostic"],
                         "future_official_programme_unverified")
        self.assertTrue(evidence["existing"]["verified_success"])
        self.assertEqual(evidence["existing"]["mapping_action"],
                         "requires_verified_physical_venue_evidence")

    def test_duplicate_source_identity_is_detected(self):
        config = {"sources": [{"key": "duplicated",
                               "url": "https://example.org/",
                               "official_url": "https://example.org/"}] * 2}
        result = audit(
            self.directory, config, {"sources": []}, {"sources": []},
            index_venues={}, daily_venues={},
        )
        self.assertEqual(result["duplicate_index_keys"], ["duplicated"])

    def test_source_inventory_includes_all_configured_sources(self):
        daily_health = load("data/catalog-source-health.json")
        report = audit(self.directory, self.index, self.daily, self.health,
                       daily_health=daily_health)
        rows = report["source_evidence"]
        self.assertEqual(len(rows), len(self.index["sources"]) + len(self.daily["sources"]))
        expected = {(kind, source["key"]) for kind, config in
                    (("season_index", self.index), ("detail_or_calendar", self.daily))
                    for source in config["sources"]}
        self.assertEqual({(r["source_type"], r["source_key"]) for r in rows}, expected)
        self.assertEqual(report["source_evidence_summary"]["configured_sources"], len(rows))
        self.assertTrue(all(r["terms_review"] == "not_attested_by_this_audit" for r in rows))
        self.assertEqual(report["daily_missing_health"],
                         sorted({s["key"] for s in self.daily["sources"]} -
                                {s["key"] for s in daily_health["sources"]}))

    def test_inventory_does_not_confuse_approval_scan_and_mapping(self):
        source = {"key": "future", "url": "https://example.org/calendar",
                  "official_url": "https://example.org/", "access_status": "approved"}
        detail = dict(source, key="detail", adapter="fixture")
        report = audit(self.directory, {"sources": [source]}, {"sources": [detail]},
                       {"sources": [{"key": "future", "status": "success",
                                     "current_scan_verified": False}]},
                       index_venues={}, daily_venues={},
                       daily_health={"sources": [{"key": "detail", "outcome": "success",
                                                   "last_attempt_at": "2026-12-04T09:00:00Z"}]})
        rows = {r["source_key"]: r for r in report["source_evidence"]}
        self.assertEqual(rows["future"]["access_status"], "approved")
        self.assertFalse(rows["future"]["verified_scan_success"])
        self.assertEqual(rows["future"]["mapped_venues"], [])
        self.assertEqual(rows["future"]["mapping_status"], "unverified")
        self.assertTrue(rows["detail"]["verified_scan_success"])
        self.assertEqual(rows["detail"]["mapping_scope"], "adapter")
        self.assertEqual(rows["detail"]["terms_review"], "not_attested_by_this_audit")
        self.assertEqual(report["source_evidence_summary"]["unverified_mapping"], 2)

    def test_unmapped_review_dispositions_do_not_promote_sources(self):
        keys = ("future", "verified", "technical", "unchecked")
        indexes = {"sources": [
            {"key": key, "official_url": "https://example.org/",
             "url": "https://example.org/" + key, "access_status": "approved"}
            for key in keys
        ]}
        health = {"sources": [
            {"key": "future", "status": "unavailable_or_invalid",
             "diagnostic": "future_official_programme_unverified"},
            {"key": "verified", "status": "success", "current_scan_verified": True},
            {"key": "technical", "status": "unavailable_or_invalid",
             "diagnostic": "official_html_unavailable_or_invalid"},
        ]}
        report = audit(self.directory, indexes, {"sources": []}, health,
                       index_venues={}, daily_venues={})
        rows = {r["source_key"]: r for r in report["unmapped_index_evidence"]}
        expected = {"future": "await_official_programme",
                    "verified": "review_physical_venue_evidence",
                    "technical": "technical_diagnostic_review",
                    "unchecked": "await_verified_scan"}
        self.assertEqual({key: row["review_disposition"] for key, row in rows.items()},
                         expected)
        self.assertEqual(report["unmapped_index_review_summary"],
                         {value: 1 for value in expected.values()})
        self.assertEqual(report["index_missing_explicit_mapping"], sorted(keys))
        self.assertTrue(all(not row["mapped_venues"] for row in report["source_evidence"]))


if __name__ == "__main__":
    unittest.main()
