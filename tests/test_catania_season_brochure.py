"""Bellini's rolling brochure complements dedicated event pages."""
import json
from datetime import date
import unittest
from scripts.discover_season_indexes import extract, eligible
from scripts.collect_candidate_details import parse_source_credited_opera_detail
from opera_atlas.catania_season_brochure import KEY, parse_brochure, matches_published_slots
from scripts.publish_cached_known import promote_cached_brochure_works
from scripts.publish_work_editorial import EDITORIAL,HISTORY
from scripts.auto_catalogue import promote, SOURCE_ALLOWLIST
from scripts.build_verified_catalog import MANIFEST
from scripts.publish_catalog_v2 import REGISTRY

INDEX="https://www.teatromassimobellini.it/opere-e-balletto/"
URL="https://www.teatromassimobellini.it/media/2026/12/programma_stagioneconcerti20262027lirica.pdf"
FUTURE="https://www.teatromassimobellini.it/media/2027/11/nuova-stagione-2028.pdf"
# Factual excerpt, frozen independently of the live registry; no fixture relies
# on the current catalogue size or on the theatre retaining these productions.
SHOWS=[("Nabucco","Giuseppe Verdi","Dramma lirico in quattro parti", "6-14 marzo 2027",[(6,"sab","20.30"),(7,"dom","17.30"),(9,"mar","20.30"),(10,"mer","17.30"),(12,"ven","17.30"),(13,"sab","17.30"),(14,"dom","17.30")]),
 ("Das Rheingold","Richard Wagner","Prologo in un atto", "9-16 aprile 2027",[(9,"ven","20.30"),(10,"sab","17.30"),(11,"dom","17.30"),(13,"mar","17.30"),(14,"mer","20.30"),(15,"gio","17.30"),(16,"ven","17.30")]),
 ("Le convenienze e inconvenienze teatrali","Gaetano Donizetti","Dramma giocoso in due atti", "19-26 maggio 2027",[(19,"mer","20.30"),(20,"gio","17.30"),(21,"ven","20.30"),(22,"sab","17.30"),(23,"dom","17.30"),(25,"mar","17.30"),(26,"mer","17.30")]),
 ("La sonnambula","Vincenzo Bellini","Melodramma in due atti", "23 settembre-1 ottobre 2027",[(23,"gio","20.30"),(24,"ven","17.30"),(26,"dom","17.30"),(28,"mar","17.30"),(29,"mer","20.30"),(30,"gio","17.30"),(1,"ven","17.30")]),
 ("Tosca","Giacomo Puccini","Melodramma in tre atti", "19-27 novembre 2027",[(19,"ven","20.30"),(20,"sab","17.30"),(21,"dom","17.30"),(23,"mar","17.30"),(24,"mer","20.30"),(25,"gio","17.30"),(27,"sab","17.30")]),
 ("Coppélia","Léo Delibes","Balletto in tre atti", "14-19 dicembre 2027",[(14,"mar","20.30"),(15,"mer","17.30"),(16,"gio","17.30"),(17,"ven","16.30"),(17,"ven","20.30"),(18,"sab","17.30"),(19,"dom","17.30")])]


def fixture(shows=SHOWS):
    raw="Orchestra e Coro del Teatro Massimo Bellini\n"
    table="TURNI STAGIONE DI OPERE E BALLETTI\nGiorno Turno Orario\n"
    for title,composer,genre,period,slots in shows:
        raw+=f"{period}\n{title.upper()}\n{genre}\nMusica di {composer}\n"
        for day,week,clock in slots:
            table+=f"{day} {week}   {title}    A    {clock}\n"
    return json.dumps({"raw":raw+"\f"+table,"layout":raw+"\f"+table})


class CataniaBrochureTests(unittest.TestCase):
    def test_index_follows_new_pdf_not_filename_or_title(self):
        html=(f'<a href="{FUTURE}">Scarica il programma LIRICA E BALLETT0 2028</a>'
              '<a href="/media/2027/11/concerti.pdf">Programma concerti</a>'
              '<a href="https://example.com/media/2027/11/x.pdf">Programma lirica e balletto</a>'
              '<a href="/eventi/opera-nuova/">Opera nuova</a>')
        self.assertEqual(set(extract(KEY,INDEX,html,1)),{FUTURE,INDEX.replace('opere-e-balletto/','eventi/opera-nuova/')})
        self.assertTrue(eligible(KEY,FUTURE))
        self.assertFalse(eligible(KEY,FUTURE+'?other=1'))

    def test_current_35_exact_recitals_and_no_ballet(self):
        rows=parse_brochure(fixture(),url=URL)
        self.assertEqual(len(rows),35)
        self.assertEqual(len({(r[3],r[4]) for r in rows}),35)
        self.assertNotIn('Coppélia',{r[0] for r in rows})
        self.assertIn(('La sonnambula','Vincenzo Bellini','Teatro Massimo Bellini','2027-10-01','17:30'),rows)
        self.assertIn(('Le convenienze ed inconvenienze teatrali','Gaetano Donizetti','Teatro Massimo Bellini','2027-05-19','20:30'),rows)
        facts=parse_source_credited_opera_detail(KEY,URL,fixture())
        self.assertEqual(len(facts),35)
        sept=next(r for r in facts if r['date']=='2027-09-23')
        self.assertEqual(sept['starts_at'],'2027-09-23T20:30:00+02:00')

    def test_new_unknown_work_and_year_without_fixed_count(self):
        new=[("Nuova opera mai censita","Ada Sperimentale","Opera in due atti", "4-8 marzo 2028",[(4,"sab","19.00"),(8,"mer","18.15")])]
        facts=parse_source_credited_opera_detail(KEY,FUTURE,fixture(new))
        self.assertEqual(len(facts),2)
        self.assertEqual({(r['event_title'],r['composer']) for r in facts},{('Nuova opera mai censita','Ada Sperimentale')})
        self.assertEqual(facts[-1]['starts_at'],'2028-03-08T18:15:00+01:00')

    def test_conflicts_incomplete_and_other_venue_fail_closed(self):
        d=json.loads(fixture())
        for replacement in (
            ('Musica di Vincenzo Bellini','Direttore Vincenzo Bellini'),
            ('LA SONNAMBULA','LA SONNAMBULA\nTeatro Metropolitan'),
            ('23 gio   La sonnambula','23 ven   La sonnambula'),
            ('1 ven   La sonnambula    A    17.30',''),
        ):
            with self.subTest(replacement=replacement):
                bad={k:v.replace(*replacement) for k,v in d.items()}
                with self.assertRaises(ValueError):
                    parse_brochure(json.dumps(bad),url=URL)

    def test_known_and_seeded_work_publish_idempotently_without_duplicate_slots(self):
        facts=json.loads(MANIFEST.read_text());registry=json.loads(REGISTRY.read_text())
        urls=json.loads(SOURCE_ALLOWLIST.read_text())['urls']
        candidate={"id":"fixture-bellini-brochure","source_key":KEY,"official_url":URL,"status":"needs_review"}
        detail={"candidate_id":candidate['id'],"source_key":KEY,"source_url":URL,
                "status":"needs_editorial_review","event_facts":parse_source_credited_opera_detail(KEY,URL,fixture())}
        evidence={"schema_version":1,"evidence":[detail]};candidates={"schema_version":1,"candidates":[candidate]}
        after,ids,approved,report=promote(facts,registry,evidence,candidates,urls,today=date(2026,12,30))
        after,ids,approved,ed,hist,news=promote_cached_brochure_works(after,ids,evidence,candidates,approved,today=date(2026,12,30),
            editorial_snapshot=json.loads(EDITORIAL.read_text()),history_snapshot=json.loads(HISTORY.read_text()))
        self.assertTrue(matches_published_slots(detail,after))
        from scripts.publish_catalog_v2 import assemble
        from scripts.candidate_publication_evidence import evidence as publication_evidence
        graph=assemble(after,ids,approved_extra=set(approved))
        pub=publication_evidence({"venues":[]},{"schema_version":1,"candidates":[{**candidate,"status":"already_catalogued"}]},
            {"schema_version":2,"files":{"stagings":{"sha256":"test"}}},
            {"works":graph["works"]},{"stagings":graph["stagings"]},{"performances":graph["performances"]},{"programs":[]},
            details=evidence,venues={"venues":graph["venues"]})
        row=pub["candidates"][0]
        self.assertEqual(row["evidence_status"],"linked_solo_in_repository")
        self.assertEqual(len(row["catalog_evidence"]),5)
        self.assertEqual(sum(x["performance_count"] for x in row["catalog_evidence"]),35)

        self.assertTrue(any(x['title']=='La sonnambula' and x['composer']=='Vincenzo Bellini' for x in ids['works'].values()))
        self.assertFalse(matches_published_slots(detail,{"productions":[x for x in after['productions'] if x['title']!='Tosca']}))
        again,again_ids,again_urls,report2=promote(after,ids,evidence,candidates,approved,today=date(2026,12,30))
        self.assertEqual(report2['new_recite'],0,report2)
        self.assertEqual(again,after)
        self.assertEqual(again_ids,ids)
