"""The Donizetti Opera 2026 programme covers both real Bergamo venues."""
import json
import unittest

from scripts.build_verified_catalog import MANIFEST
from scripts.source_automation import build, INDEX_VENUES, DIRECTORY, DAILY, INDEX

class BergamoSocialeSourceCoverageTests(unittest.TestCase):
    def test_approved_programme_links_two_real_venues(self):
        self.assertEqual(set(INDEX_VENUES["donizetti-opera-2026"]),
                         {"Bergamo|Teatro Donizetti","Bergamo|Teatro Sociale"})
        catalog=json.loads(MANIFEST.read_text(encoding="utf-8"))
        productions=[p for p in catalog["productions"]
                     if p["municipality"]=="Bergamo" and
                     p["title"]=="Alahor in Granata" and
                     p["venue"]=="Teatro Sociale"]
        self.assertEqual(len(productions),1)
        production=productions[0]
        self.assertEqual(production["dates"],
                         [["2026-11-14","20:00"],["2026-11-22","15:30"],
                          ["2026-11-27","20:00"]])
        self.assertTrue(production["source_url"].startswith(
            "https://www.donizettiopera.org/it/evento/alahor-in-granata/"))

    def _report_for_donizetti_scan(self, scan):
        # Source configuration and venue mappings are real, but a live scan
        # can fail independently of the correctness of the software.
        def read(path):
            return json.loads(path.read_text(encoding="utf-8"))

        return build(read(DIRECTORY), read(DAILY), {"sources": []},
                     read(INDEX), {"sources": [scan]})

    def test_scanned_donizetti_index_counts_for_both_venues(self):
        key = "donizetti-opera-2026"
        result = self._report_for_donizetti_scan({
            "key": key, "status": "success", "current_scan_verified": True,
        })
        bergamo = {x["venue"]: x for x in result["venues"]
                   if x["city"] == "Bergamo"}
        for venue in ("Teatro Donizetti", "Teatro Sociale"):
            with self.subTest(venue=venue):
                self.assertEqual(bergamo[venue]["status"], "operational")
                self.assertTrue(any(x["source_key"] == key and x["recent_success"]
                                    for x in bergamo[venue]["sources"]))

    def test_unavailable_donizetti_index_is_reported_for_both_venues(self):
        key = "donizetti-opera-2026"
        diagnostic = "official_html_unavailable_or_invalid"
        result = self._report_for_donizetti_scan({
            "key": key, "status": "unavailable_or_invalid",
            "current_scan_verified": False, "diagnostic": diagnostic,
            "last_success_at": "2026-12-01T10:00:00+00:00",
            "last_attempt_at": "2026-12-02T10:00:00+00:00",
        })
        bergamo = {x["venue"]: x for x in result["venues"]
                   if x["city"] == "Bergamo"}
        for venue in ("Teatro Donizetti", "Teatro Sociale"):
            with self.subTest(venue=venue):
                row = bergamo[venue]
                self.assertEqual(row["status"], "configured_not_operational")
                source = next(x for x in row["sources"] if x["source_key"] == key)
                self.assertTrue(source["configured"])
                self.assertFalse(source["recent_success"])
                self.assertEqual(source["last_status"], "unavailable_or_invalid")
                self.assertEqual(source["failure_reason"], diagnostic)
        attention = next(x for x in result["index_scan_attention"]["sources"]
                         if x["source_key"] == key)
        self.assertEqual(attention["scan_classification"], "fetch_unavailable")


if __name__=="__main__":
    unittest.main()
