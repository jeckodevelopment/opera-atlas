import json
import unittest
from opera_atlas import donizetti_preview_2027 as preview
from scripts.discover_season_indexes import extract,eligible,CONFIG,validate_config
from scripts.collect_candidate_details import parse_source_credited_opera_detail
from scripts.auto_catalogue import promote,official_identity_candidates,promote_new_works,SOURCE_ALLOWLIST
from scripts.build_verified_catalog import MANIFEST
from scripts.publish_catalog_v2 import REGISTRY
from scripts.publish_work_editorial import EDITORIAL,HISTORY
from datetime import date

HTML=("<h1>Opere 2027</h1><h3>Festival internazionale dedicato al celebre compositore bergamasco "
      "che anima i teatri della “Città di Gaetano Donizetti” dal 12 al 29 novembre 2027</h3>"
      "<p>Teatro Donizetti</p><p>venerdì 12 novembre ore 20.00</p>"
      "<p>sabato 20 novembre ore 20.00</p><p>domenica 28 novembre ore 15.30</p><h3>POLIUTO</h3>"
      "<p>Direttore Riccardo Frizza</p><p>Teatro Sociale</p><p>sabato 13 novembre ore 20.00</p>"
      "<p>domenica 21 novembre ore 15.30</p><p>venerdì 26 novembre ore 20.00</p><h3>OTTO MESI IN DUE ORE</h3>"
      "<p>Direttore Aram Khacheh</p><p>Teatro Donizetti</p><p>domenica 14 novembre ore 15.30</p>"
      "<p>venerdì 19 novembre ore 20.00</p><p>sabato 27 novembre ore 20.00</p><h3>LA FILLE DU RÉGIMENT</h3>")

def read(p):return json.loads(p.read_text(encoding="utf-8"))

class DonizettiPreview(unittest.TestCase):
    def test_exact_three_cards_and_distinct_source_identity(self):
        found=preview.parse_preview(HTML,url=preview.URL)
        self.assertEqual(len(found),3)
        self.assertEqual(sum(len(x[3]) for x in found.values()),9)
        self.assertEqual(found[preview.KEY][2],"Teatro Sociale")
        configured={x["key"] for x in validate_config(read(CONFIG))}
        for key in preview.KEYS:
            self.assertIn(key,configured)
            self.assertTrue(eligible(key,preview.URL))
            self.assertFalse(eligible(key,preview.URL+"?tracking=1"))
            self.assertEqual(extract(key,preview.URL,HTML,1),[preview.URL])
            self.assertEqual(len(parse_source_credited_opera_detail(key,preview.URL,HTML)),3)
        for bad in (HTML.replace("28 novembre ore 15.30","28 novembre ore 16.30"),
                    HTML.replace("Teatro Sociale","Teatro Donizetti"),
                    HTML.replace("domenica 21","sabato 21"),
                    HTML.replace("dal 12 al 29 novembre 2027","dal 12 al 29 novembre 2028"),
                    HTML.replace("LA FILLE DU RÉGIMENT","GALA")):
            with self.assertRaises(ValueError):preview.parse_preview(bad,url=preview.URL)

    def test_official_preview_heading(self):
        official = HTML.replace("Opere 2027", "Anteprima Festival 2027")
        self.assertEqual(preview.parse_preview(official, url=preview.URL),
                         preview.parse_preview(HTML, url=preview.URL))
        for key in preview.KEYS:
            self.assertEqual(extract(key, preview.URL, official, 1), [preview.URL])

    def test_scoped_sources_cannot_lose_their_rolling_parent(self):
        from scripts.season_lifecycle_health import build,POLICY,SUCCESSORS
        from scripts.rollover_season_indexes import next_index
        config,policy,successors=read(CONFIG),read(POLICY),read(SUCCESSORS)
        parent=next(x for x in config["sources"] if x["key"]==preview.KEY)
        self.assertEqual(next_index(dict(parent,url=preview.URL),today=date(2027,9,1)),
                         preview.URL.replace("2027","2028"))
        for child in preview.DELEGATED_SCOPES:
            broken={**successors,"mappings":[x for x in successors["mappings"] if x["legacy_source_key"]!=child]}
            with self.assertRaises(ValueError):
                build(config,policy,{"sources":[]},{"outcomes":[]},broken)

    def test_publication_all_three_identities_without_duplicate_stagings(self):
        manifest,registry=read(MANIFEST),read(REGISTRY)
        candidates={"schema_version":1,"candidates":[]}
        evidence={"schema_version":1,"evidence":[]}
        for key in sorted(preview.KEYS):
            candidates["candidates"].append({"id":key,"source_key":key,"official_url":preview.URL,"status":"needs_review"})
            evidence["evidence"].append({"candidate_id":key,"source_key":key,"source_url":preview.URL,
                "status":"needs_editorial_review","content_sha256":"a"*64,
                "event_facts":parse_source_credited_opera_detail(key,preview.URL,HTML)})
        before=[x for x in manifest["productions"] if x["source_url"]==preview.URL]
        facts,ids,urls,known=promote(manifest,registry,evidence,candidates,read(SOURCE_ALLOWLIST)["urls"],today=date(2026,12,7))
        intelligence=official_identity_candidates(evidence,candidates,{"schema_version":1,"works":[]})
        facts,ids,urls,ed,history,new=promote_new_works(facts,ids,evidence,candidates,intelligence,read(EDITORIAL),urls,
            today=date(2026,12,7),history=read(HISTORY),require_editorial=True)
        results=[x for x in facts["productions"] if x["source_url"]==preview.URL]
        self.assertEqual(len(results),3,{"known":known,"new":new})
        self.assertEqual(sum(len(x["dates"]) for x in results),9)
        self.assertEqual(known["new_recite"]+new["new_recite"],9-sum(len(x["dates"]) for x in before))
        replay=promote(facts,ids,evidence,candidates,urls,today=date(2026,12,7))
        self.assertEqual(replay[-1]["new_recite"],0)
