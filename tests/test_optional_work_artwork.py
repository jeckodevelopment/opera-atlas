"""Editorial validation and promotion remain independent of authentic artwork."""
import copy
import json
import unittest
from datetime import date
from unittest.mock import patch
from scripts.auto_catalogue import official_identity_candidates, promote_new_works, SOURCE_ALLOWLIST
from scripts.auto_work_research import OUT as RESEARCH
from scripts.build_verified_catalog import MANIFEST
from scripts.collect_candidate_details import OUTPUT as DETAILS
from scripts.discover_season_indexes import OUTPUT as INDEX
from scripts.publish_catalog_v2 import REGISTRY, normalized
from scripts.publish_work_editorial import EDITORIAL, HISTORY

URLS={
    "https://www.liricocagliari.it/evento/figlie-di-maggio/":
        ("Figlie di maggio","Cristian Carrara"),
    "https://www.operaroma.it/spettacoli/hans-werner-henze-100/":
        ("La piccola Cubana","Hans Werner Henze"),
}

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

class OptionalWorkArtwork(unittest.TestCase):
    def test_verified_candidates_publish_without_images_but_not_without_history(self):
        facts,registry=read(MANIFEST),read(REGISTRY)
        evidence,candidates=read(DETAILS),read(INDEX)
        editorial,history=read(EDITORIAL),read(HISTORY)
        already={(normalized(w["title"]),normalized(w["composer"])) for w in registry["works"].values()}
        pending={url for url,(title,composer) in URLS.items()
                 if (normalized(title),normalized(composer)) not in already}
        if not pending:
            for url in URLS:
                self.assertEqual(sum(len(p["dates"]) for p in facts["productions"] if p["source_url"]==url),2)
            return
        intelligence=official_identity_candidates(evidence,candidates,read(RESEARCH))
        selected={"schema_version":1,"works":[x for x in intelligence["works"] if x.get("source_url") in pending]}
        self.assertEqual({x["source_url"] for x in selected["works"]},pending)
        approved=read(SOURCE_ALLOWLIST)["urls"]
        with patch("scripts.auto_catalogue.verified_candidate_image",return_value=None), \
             patch("scripts.publish_work_posters.load_archival_art",return_value={}):
            blocked=copy.deepcopy(selected)
            for x in blocked["works"]:x.pop("history",None)
            result=promote_new_works(facts,registry,evidence,candidates,blocked,editorial,approved,
                today=date(2026,12,7),history=history,require_editorial=True)
            self.assertEqual(result[-1]["new_works"],0)
            self.assertTrue(all(x["reason"]=="incomplete_work_editorial" for x in result[-1]["auto_skipped"]))
            result=promote_new_works(facts,registry,evidence,candidates,selected,editorial,approved,
                today=date(2026,12,7),history=history,require_editorial=True)
            self.assertEqual(result[-1]["new_works"],len(pending),result[-1])
            self.assertEqual(result[-1]["new_recite"],2*len(pending))
            nf,nr,nu,ne,nh,_=result
            replay=promote_new_works(nf,nr,evidence,candidates,selected,ne,nu,
                today=date(2026,12,7),history=nh,require_editorial=True)
            self.assertEqual(replay[-1]["new_recite"],0)
