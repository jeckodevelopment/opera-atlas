"""The complete verified main-stage Regio opera set for season 2026/27.

The official season includes ballets and an oratorio; they are not added as
operas. Paired Cavalleria/Pagliacci retain different work IDs and one ticket per date.
"""
import json
import unittest
from scripts.build_verified_catalog import MANIFEST, build
from scripts.publish_catalog_v2 import REGISTRY, assemble

EXPECT = {
    "regio-boheme-leoncavallo-2026":6,
    "regio-iris-2026":7,
    "regio-edgar-2027":7,
    "regio-traviata-2027":11,
    "regio-salome-2027":6,
    "regio-carmen-2027":11,
    "regio-evgenij-onegin-2027":7,
}


class RegioSeasonCompletenessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts=json.loads(MANIFEST.read_text(encoding="utf-8"))
        cls.ids=json.loads(REGISTRY.read_text(encoding="utf-8"))

    def test_mainstage_opera_productions_have_explicit_dates(self):
        found={p["key"]:p for p in self.facts["productions"]
               if p["key"].startswith("regio-")}
        expected = dict(EXPECT)
        from scripts.reviewed_double_bills import CASES, is_migrated
        if not is_migrated(self.ids, CASES[0]):
            expected.update({"regio-cavalleria-rusticana-2026": 9, "regio-pagliacci-2026": 9})
        self.assertEqual({k:len(p["dates"]) for k,p in found.items()},expected)
        self.assertTrue(all(p["composer"] and p["dates"] and
                         all(hour is not None for _,hour in p["dates"])
                         for p in found.values()))
        self.assertFalse(any("schiaccianoci" in k or "ballet" in k or
                             "juditha" in k for k in found))

    def test_double_bill_replica_dates_belong_to_distinct_works(self):
        from scripts.reviewed_double_bills import migrate, programs
        facts, ids, _ = migrate(self.facts, self.ids)
        bill = next(p for p in programs(ids, facts) if p["municipality"] == "Torino")
        self.assertEqual(len(bill["performances"]), 9)
        self.assertEqual({c["work_id"] for c in bill["components"]}, {"oa-w-000005", "oa-w-000006"})
        self.assertEqual(bill["performances"][0]["audience_note"], "Anteprima Giovani")
        self.assertTrue(all(len(r["legacy_performance_ids"]) == 2 for r in bill["performances"]))

    def test_real_local_offsets_across_dst_october_2026(self):
        events={e["id"]:e for e in build(self.facts)["performances"]}
        self.assertEqual(events["curated:regio-boheme-leoncavallo-2026:2026-10-23"]["starts_at"],
                         "2026-10-23T20:00:00+02:00")
        self.assertEqual(events["curated:regio-boheme-leoncavallo-2026:2026-10-31"]["starts_at"],
                         "2026-10-31T15:00:00+01:00")

    def test_catalog_ids_and_all_nine_routes(self):
        graph=assemble(self.facts,self.ids)
        self.assertEqual(len(graph["performances"]),sum(len(p["dates"]) for p in self.facts["productions"]))
        self.assertGreaterEqual(len(graph["works"]),19)
        self.assertGreaterEqual(len(graph["venues"]),10)
        self.assertGreaterEqual(len(graph["stagings"]),24)
        routes={x["url"] for x in graph["stagings"]}
        for p in self.facts["productions"]:
            if p["key"] in EXPECT:
                self.assertIn("/torino/teatro-regio/"+
                              self.ids["works"][
                                p["title"].casefold()+"|"+p["composer"].casefold()
                              ]["slug"]+"/",routes)

if __name__=="__main__":
    unittest.main()
