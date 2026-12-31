"""Generalized multi-work billing and a single ticket per showtime."""
import copy
import json
import unittest
from pathlib import Path

from opera_atlas.programs import credited_components,program_from_evidence
from scripts.publish_catalog_v2 import ROOT
from scripts.publish_programs import load_reviewed_work_editorials, assemble_programs

class MultiWorkProgramTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry=json.loads((ROOT/"data/identity-registry.json").read_text())
        cls.evidence=json.loads((ROOT/"data/candidate-detail-evidence.json").read_text())
        cls.candidates=json.loads((ROOT/"data/season-index-candidates.json").read_text())
        cls.details=next(x for x in cls.evidence["evidence"]
                         if x.get("status")=="needs_program_review"
                         and x.get("source_key")=="petruzzelli-opera-2027")
        cls.candidate=next(x for x in cls.candidates["candidates"]
                           if x["id"]==cls.details["candidate_id"])
        cls.heading="L’ARLÉSIENNE di Georges Bizet | PAGLIACCI di Ruggero Leoncavallo | 13-20 OTTOBRE"

    def build(self,detail=None,candidate=None,heading=None):
        detail=detail or self.details
        candidate=candidate or self.candidate
        return program_from_evidence(
            heading=heading or self.heading,
            source_key="petruzzelli-opera-2027",
            source_url=detail["source_url"],
            candidate=candidate,detail=detail,registry=self.registry,
            venue="Teatro Petruzzelli",city="Bari",region="Puglia")

    def test_one_program_with_two_independent_works_and_seven_recite(self):
        bill=self.build()
        self.assertEqual(bill["title"],"L’Arlésienne / Pagliacci")
        self.assertEqual([x["title"] for x in bill["components"]],
                         ["L’Arlésienne","Pagliacci"])
        self.assertEqual(len(bill["components"]),2)
        self.assertEqual(bill["components"][0]["composer"],"Georges Bizet")
        self.assertIsNone(bill["components"][0]["work_id"])
        self.assertEqual(bill["components"][1]["composer"],"Ruggero Leoncavallo")
        self.assertEqual(bill["components"][1]["work_id"],"oa-w-000006")
        self.assertEqual(len(bill["performances"]),7)
        self.assertEqual(len({p["id"] for p in bill["performances"]}),7)
        self.assertEqual(self.build(),bill)

    def test_reobserved_program_url_preserves_previous_edition(self):
        from opera_atlas.reobservations import observation_id
        from scripts.build_verified_catalog import MANIFEST
        from scripts.discover_season_indexes import CONFIG
        from scripts.publish_programs import REVIEWED_WORKS
        manifest=json.loads(MANIFEST.read_text())
        config=json.loads(CONFIG.read_text())
        reviewed=json.loads(REVIEWED_WORKS.read_text())
        base=assemble_programs(self.candidates,self.evidence,self.registry,manifest,config,reviewed)
        old=next(p for p in base["programs"] if p["source_url"]==self.details["source_url"])
        key=self.details["source_key"]
        url=self.details["source_url"]
        index=next(s["url"] for s in config["sources"] if s["key"]==key)
        cid=observation_id(key,url,index,"2029-01")
        candidate={**self.candidate,"id":cid,"reobserves":self.candidate["id"],
                   "status":"needs_review","first_seen":"2029-01-01T00:00:00+00:00",
                   "observation_index_url":index,"observation_month":"2029-01"}
        detail=copy.deepcopy(self.details)
        detail["candidate_id"]=cid
        for row in detail["event_facts"]:
            row["date"]="2029"+row["date"][4:]
            row["starts_at"]="2029"+row["starts_at"][4:]
        candidates={**self.candidates,"candidates":[*self.candidates["candidates"],candidate]}
        evidence={**self.evidence,"evidence":[*self.evidence["evidence"],detail]}
        result=assemble_programs(candidates,evidence,self.registry,manifest,config,reviewed)
        self.assertIn(old,result["programs"])
        other=next(p for p in result["programs"] if p["source_url"]==url and p["id"]!=old["id"])
        self.assertEqual(len(other["performances"]),len(old["performances"]))
        self.assertTrue(all(r["local_date"].startswith("2029") for r in other["performances"]))
        self.assertEqual(result,assemble_programs(candidates,evidence,self.registry,manifest,config,reviewed))
        # Unchanged observation of the original programme is not a duplicate.
        repeated={**self.details,"candidate_id":cid}
        identical=assemble_programs(candidates,{**self.evidence,"evidence":[*self.evidence["evidence"],repeated]},
                                    self.registry,manifest,config,reviewed)
        self.assertEqual(base,identical)

    def test_generic_shared_schedule_no_duplicate_tickets(self):
        detail=copy.deepcopy(self.details)
        detail["source_key"]="teatro-grande-opera-2026"
        detail["source_url"]="https://teatrogrande.it/it/stagioni/2026/cavalleria-rusticana-pagliacci"
        detail["program_heading"]="Cavalleria Rusticana/Pagliacci di Pietro Mascagni/Ruggero Leoncavallo"
        detail["program_components"]=[
            {"title":"Cavalleria rusticana","composer":"Pietro Mascagni"},
            {"title":"Pagliacci","composer":"Ruggero Leoncavallo"}]
        detail["event_facts"]=[
            {"event_title":part["title"],"composer":part["composer"],
             "date":day,"starts_at":stamp,"venue":"Teatro Grande"}
            for day,stamp in (("2026-12-11","2026-12-11T20:00:00+01:00"),
                              ("2026-12-13","2026-12-13T15:30:00+01:00"))
            for part in detail["program_components"]]
        candidate={"source_key":detail["source_key"],"official_url":detail["source_url"]}
        def build(d):
            return program_from_evidence(
                heading=d["program_heading"],source_key=d["source_key"],
                source_url=d["source_url"],candidate=candidate,detail=d,
                registry=self.registry,venue="Teatro Grande",
                city="Brescia",region="Lombardia")
        bill=build(detail)
        self.assertEqual(len(bill["components"]),2)
        self.assertEqual(len(bill["performances"]),2)
        bad=copy.deepcopy(detail)
        bad["event_facts"][-1]["starts_at"]="2026-12-13T16:00:00+01:00"
        with self.assertRaises(ValueError):build(bad)

    def test_trapani_independently_credited_duo_is_one_ticket(self):
        detail=next(x for x in self.evidence["evidence"]
                    if x.get("candidate_id")=="oa-index-dd7baa45131b35e450b1")
        candidate=next(x for x in self.candidates["candidates"]
                       if x["id"]==detail["candidate_id"])
        self.assertEqual(detail["status"],"needs_program_review")
        def construct(row):
            return program_from_evidence(
                heading=row["program_heading"],source_key=row["source_key"],
                source_url=row["source_url"],candidate=candidate,
                detail=row,registry=self.registry,
                venue="Teatro M° Tonino Pardo",city="Trapani",region="Sicilia")
        program=construct(detail)
        self.assertEqual(len(program["performances"]),1)
        self.assertEqual(len(program["components"]),2)
        self.assertEqual({(p["title"],p["composer"]) for p in program["components"]},
                         {("L'opera (forse)","Francesco Filidei"),
                          ("Infinito nero","Salvatore Sciarrino")})
        self.assertEqual(program["performances"][0]["local_date"],"2026-10-31")
        self.assertTrue(all(p["work_id"] is None for p in program["components"]))
        read=lambda name:json.loads((ROOT/name).read_text(encoding="utf-8"))
        public=assemble_programs(
            read("data/season-index-candidates.json"),
            read("data/candidate-detail-evidence.json"),
            self.registry,read("data/verified-launch-catalog.json"),
            read("data/season-index-config.json"),
            read("data/reviewed-program-work-editorials.json"))
        matches=[p for p in public["programs"]
                 if p["source_url"]==detail["source_url"]]
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0]["venue"],"Teatro M° Tonino Pardo")
        self.assertEqual(matches[0]["region"],"Sicilia")
        self.assertEqual(len(matches[0]["performances"]),1)
        for variant in (
            detail["program_heading"].replace("Salvatore Sciarrino","Francesco Filidei"),
            detail["program_heading"].replace("Infinito nero","Ghost Cafè"),
            detail["program_heading"].replace(" / "," e "),
        ):
            with self.subTest(variant=variant),self.assertRaisesRegex(
                    ValueError,"contradicts"):
                bad=copy.deepcopy(detail)
                bad["program_heading"]=variant
                construct(bad)

    def test_reviewed_editorials_are_complete_and_unambiguous(self):
        file=ROOT/"data"/"reviewed-program-work-editorials.json"
        entries=json.loads(file.read_text(encoding="utf-8"))
        reviewed=load_reviewed_work_editorials(entries)
        expected={
            ("l’ammalato immaginario","leonardo vinci"),
            ("don pasquale","gaetano donizetti"),
            ("il tabarro","giacomo puccini"),
            ("suor angelica","giacomo puccini"),
            ("la serva padrona","giovanni battista pergolesi"),
            ("la serva ladrona","alessandro meacci"),
            ("gianni schicchi","giacomo puccini"),
            ("jeanne d’arc au bûcher","arthur honegger"),
            ("jeanne dark","fabio vacchi"),
            ("aroldo","giuseppe verdi"),
            ("stiffelio","giuseppe verdi"),
            ("l’azzardo per un figlio","claudio scannavini"),
            ("un mari à la porte","jacques offenbach"),
            ("la chatte métamorphosée en femme","jacques offenbach"),
            ("the telephone","gian carlo menotti"),
            ("trouble in tahiti","leonard bernstein"),
            ("il segreto di susanna","ermanno wolf-ferrari"),
            ("la notte di un nevrastenico","nino rota"),
        }
        self.assertEqual(set(reviewed),expected)
        for profile in reviewed.values():
            self.assertTrue(profile["synopsis"])
            self.assertGreaterEqual(len(profile["history"]["sources"]),2)
        with self.assertRaises(ValueError):
            load_reviewed_work_editorials({
                "schema_version":1,"works":entries["works"]*2})
        broken=copy.deepcopy(entries)
        broken["works"][0]["history"]["sources"]=[]
        with self.assertRaises(ValueError):
            load_reviewed_work_editorials(broken)

    def test_jeanne_components_have_distinct_canonical_ids_and_one_ticket_per_date(self):
        from scripts.publish_catalog_v2 import normalized
        read=lambda name:json.loads((ROOT/name).read_text(encoding="utf-8"))
        reserved=self.registry["reserved_works"]
        self.assertEqual(reserved["jeanne d’arc au bûcher|arthur honegger"]["id"],
                         "oa-w-000099")
        self.assertEqual(reserved["jeanne dark|fabio vacchi"]["id"],
                         "oa-w-000100")
        result=assemble_programs(
            read("data/season-index-candidates.json"),
            read("data/candidate-detail-evidence.json"),
            self.registry,read("data/verified-launch-catalog.json"),
            read("data/season-index-config.json"),
            read("data/reviewed-program-work-editorials.json"))
        jeanne=[p for p in result["programs"]
                if p["source_key"]=="verdi-trieste-season-2026-27"
                and "Jeanne Dark" in p["title"]]
        self.assertEqual(len(jeanne),1)
        self.assertEqual(len(jeanne[0]["performances"]),6)
        self.assertEqual({c["work_id"] for c in jeanne[0]["components"]},
                         {"oa-w-000099","oa-w-000100"})
        self.assertTrue(all("editorial" in c for c in jeanne[0]["components"]))

    def test_jesi_trittico_is_one_program_with_two_tickets_and_three_editorials(self):
        read=lambda name:json.loads((ROOT/name).read_text(encoding="utf-8"))
        catalog=assemble_programs(
            read("data/season-index-candidates.json"),
            read("data/candidate-detail-evidence.json"),
            self.registry,
            read("data/verified-launch-catalog.json"),
            read("data/season-index-config.json"),
            read("data/reviewed-program-work-editorials.json"))
        matches=[p for p in catalog["programs"]
                 if p["source_key"]=="jesi-trittico-opera-2026"]
        self.assertEqual(len(matches),1)
        program=matches[0]
        self.assertEqual(len(program["performances"]),2)
        self.assertEqual(len(program["components"]),3)
        self.assertEqual({p["title"] for p in program["components"]},
                         {"Il tabarro","Suor Angelica","Gianni Schicchi"})
        self.assertTrue(all("editorial" in p for p in program["components"]))

    def test_four_canonical_reserved_ids_and_jesi_component_references(self):
        reserved=self.registry.get("reserved_works",{})
        expected={
            ("don pasquale","gaetano donizetti"):"oa-w-000090",
            ("il tabarro","giacomo puccini"):"oa-w-000091",
            ("suor angelica","giacomo puccini"):"oa-w-000092",
            ("gianni schicchi","giacomo puccini"):"oa-w-000093",
        }
        identities=list(reserved.values())+list(self.registry["works"].values())
        self.assertTrue(all(any((w["title"].casefold(),w["composer"].casefold(),w["id"])
                                ==(*identity,wid) for w in identities)
                            for identity,wid in expected.items()))
        all_ids=[w["id"] for w in self.registry["works"].values()]
        self.assertFalse(set(all_ids) & {w["id"] for w in reserved.values()})
        detail=next(x for x in self.evidence["evidence"]
                    if x.get("source_key")=="jesi-trittico-opera-2026")
        candidate=next(x for x in self.candidates["candidates"]
                       if x["id"]==detail["candidate_id"])
        p=program_from_evidence(
            heading=detail["program_heading"],source_key=detail["source_key"],
            source_url=detail["source_url"],candidate=candidate,detail=detail,
            registry=self.registry,venue="Teatro Giovan Battista Pergolesi",
            city="Jesi",region="Marche")
        self.assertEqual({x["work_id"] for x in p["components"]},
                         {"oa-w-000091","oa-w-000092","oa-w-000093"})
        self.assertEqual(len(p["performances"]),2)
        self.assertEqual(len({x["id"] for x in p["performances"]}),2)

    def test_reject_incomplete_or_ambiguous_credits(self):
        for heading in ("Pagliacci di Ruggero Leoncavallo",
                        "Pagliacci di Ruggero Leoncavallo | Pagliacci di Ruggero Leoncavallo",
                        "L’Arlésienne | Pagliacci di Ruggero Leoncavallo",
                        "Pagliacci di Ruggero Leoncavallo | 13-20 OTTOBRE"):
            with self.subTest(heading=heading),self.assertRaises(ValueError):
                credited_components(heading)

    def test_different_source_or_duplicate_ticket_is_blocked(self):
        candidate=copy.deepcopy(self.candidate)
        candidate["official_url"]="https://example.org/fake/"
        with self.assertRaises(ValueError):
            self.build(candidate=candidate)
        detail=copy.deepcopy(self.details)
        detail["event_facts"].append(copy.deepcopy(detail["event_facts"][0]))
        with self.assertRaises(ValueError):
            self.build(detail=detail)
        detail=copy.deepcopy(self.details)
        detail["event_facts"][0]["venue"]="Another Theatre"
        with self.assertRaises(ValueError):
            self.build(detail=detail)

if __name__=="__main__":
    unittest.main()
