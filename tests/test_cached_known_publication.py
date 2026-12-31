"""Fast cached acquisition must publish known verified Genova dates offline."""
import json
import unittest
from datetime import date
from scripts.publish_cached_known import prepare
from scripts.build_verified_catalog import MANIFEST,TIME_EVIDENCE
from scripts.publish_catalog_v2 import REGISTRY,assemble
from scripts.discover_season_indexes import OUTPUT as INDEX
from scripts.collect_candidate_details import OUTPUT as DETAILS
from scripts.auto_catalogue import SOURCE_ALLOWLIST

class CachedKnownPublicationTests(unittest.TestCase):
    def test_all_11_source_verified_lucca_and_sassari_recite_publish_offline(self):
        from scripts.auto_catalogue import promote
        facts=json.loads(MANIFEST.read_text(encoding="utf-8"))
        registry=json.loads(REGISTRY.read_text(encoding="utf-8"))
        from pathlib import Path
        snapshot=json.loads((Path(__file__).parent/"fixtures/historical_lucca_sassari.json").read_text())
        chosen=[{**x,"status":"needs_review"} for x in snapshot["candidates"]]
        details=snapshot["evidence"]
        self.assertEqual(len(chosen),6)
        self.assertEqual({x["candidate_id"] for x in details},{x["id"] for x in chosen})
        result,ids,urls,report=promote(
            facts,registry,{"schema_version":1,"evidence":details},
            {"schema_version":1,"candidates":chosen},[],today=date(2026,11,22))
        expected={(e["source_url"],f["event_title"],f["composer"],f["date"],f["starts_at"][11:16])
                  for e in details for f in e["event_facts"]}
        self.assertEqual(len(expected),11)
        staged=[p for p in result["productions"] if p["municipality"] in {"Lucca","Sassari"}]
        observed={(p["source_url"],p["title"],p["composer"],day,clock)
                  for p in staged for day,clock in p["dates"]}
        self.assertTrue(expected <= observed,report)
        for e in details:
            self.assertTrue(any(p["source_url"]==e["source_url"]
                and p["municipality"]==("Lucca" if e["source_key"].startswith("giglio-") else "Sassari")
                for p in staged),report)
        self.assertIn("https://www.marialisadecarolis.it/opera-lirica.aspx?id=373",urls)
        again,again_ids,_,second=promote(result,ids,
            {"schema_version":1,"evidence":details},
            {"schema_version":1,"candidates":chosen},urls,today=date(2026,11,22))
        self.assertEqual(second["new_recite"],0)
        self.assertEqual(again,result)
        self.assertEqual(again_ids,ids)

    def test_four_genova_productions_publish_offline_without_new_work_id(self):
        facts=json.loads(MANIFEST.read_text(encoding="utf-8"))
        registry=json.loads(REGISTRY.read_text(encoding="utf-8"))
        candidates=json.loads(INDEX.read_text(encoding="utf-8"))
        evidence=json.loads(DETAILS.read_text(encoding="utf-8"))
        urls=json.loads(SOURCE_ALLOWLIST.read_text(encoding="utf-8"))["urls"]
        times=json.loads(TIME_EVIDENCE.read_text(encoding="utf-8"))
        # Identify the exact offending source when approved index URL rules
        # evolve independently of a previously verified cached feed.
        from scripts.build_verified_catalog import validate_auto_sources
        for source_url in urls:
            with self.subTest(source_url=source_url):
                validate_auto_sources([source_url])
        result,ids,approved,new_times,report=prepare(
            facts,registry,evidence,candidates,urls,times,today=date(2026,11,21))
        # Other officially verified backlog items (such as Don Pasquale at
        # Jesi) can promote a pre-reserved identity in this same offline pass.
        # No *new* identity may be allocated by the cached-known path.
        old={v["id"] for name in ("works","reserved_works")
             for v in registry.get(name,{}).values()}
        new={v["id"] for name in ("works","reserved_works")
             for v in ids.get(name,{}).values()}
        self.assertEqual(old,new)
        self.assertEqual({k:v for k,v in ids["works"].items()
                          if k in registry["works"]},registry["works"])
        genova=[p for p in result["productions"] if p["municipality"]=="Genova"]
        self.assertGreaterEqual(len(genova),4,report)
        self.assertGreaterEqual(sum(len(p["dates"]) for p in genova),24,report)
        self.assertTrue(all(p["venue"]=="Teatro Carlo Felice" for p in genova))
        # Exact archived historical productions are authorized separately from
        # the automatic rolling index URLs; both must retain verified provenance.
        from scripts.build_verified_catalog import approved_regional_archive
        self.assertTrue(all(p["source_url"] in set(approved) | set(approved_regional_archive()) for p in genova))
        public=assemble(result,ids,approved_extra=set(approved))
        self.assertTrue(public["performances"])
        again,again_ids,again_urls,again_times,second=prepare(
            result,ids,evidence,candidates,approved,new_times,today=date(2026,11,21))
        self.assertEqual(second["new_recite"],0,second)
        self.assertEqual(second["enriched_recite_times"],0,second)
        self.assertEqual(again,result)
        self.assertEqual(again_ids,ids)
        self.assertEqual(again_urls,approved)
        self.assertEqual(again_times,new_times)

if __name__=="__main__":
    unittest.main()
