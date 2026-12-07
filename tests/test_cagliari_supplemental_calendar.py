import unittest
from opera_atlas.cagliari_detail_parser import parse_detail
from scripts.reconcile_published_candidates import verified_cagliari_archive_aliases

URL="https://www.liricocagliari.it/evento/figlie-di-maggio/"
class SupplementalCalendar(unittest.TestCase):
    def test_premiere_not_in_ordinary_brochure(self):
        html=("<h1>Figlie di maggio</h1><h2>(Fillas de màju)</h2>"
              "<p>opera lirica in due atti</p><p>musica Cristian Carrara</p>"
              "<h3>Date</h3><p>ore 20:00 merc 24/06</p>"
              "<p>ore 20:00 ven 11/12 Teatro Lirico di Cagliari</p>"
              "<p>ore 19:00 sab 12/12 Teatro Lirico di Cagliari</p><h3>Cast</h3>")
        self.assertEqual(parse_detail(html,url=URL),
            ("Figlie di maggio","Cristian Carrara","Teatro Lirico di Cagliari",
             [("2026-12-11","20:00"),("2026-12-12","19:00")]))
        for bad in (html.replace("Cristian Carrara","Altra persona"),
                    html.replace("19:00 sab","18:00 sab"),
                    html.replace("opera lirica","concerto")):
            with self.assertRaises(ValueError):parse_detail(bad,url=URL)
    def test_archive_alias_requires_full_work_venue_and_showtimes(self):
        import json
        from opera_atlas.cagliari_detail_parser import SUPPLEMENTAL
        w=next(x for x in json.loads(SUPPLEMENTAL.read_text())["works"] if x["slug"]=="norma")
        url="https://www.liricocagliari.it/evento/norma/"
        p={"title":w["title"],"composer":w["composer"],"municipality":"Cagliari",
           "venue":"Teatro Lirico di Cagliari","source_url":w["source_url"],"dates":w["dates"]}
        from scripts.collect_candidate_details import official_local_time
        facts=[{"event_title":w["title"],"composer":w["composer"],"venue":p["venue"],
                "date":day,"starts_at":official_local_time(day,clock)} for day,clock in w["dates"]]
        row={"source_key":"lirico-cagliari-opera-2027","source_url":url,
             "status":"needs_editorial_review","content_sha256":"a"*64,"event_facts":facts}
        self.assertEqual(verified_cagliari_archive_aliases({"productions":[p]},{"evidence":[row]}),{url})
        self.assertEqual(verified_cagliari_archive_aliases({"productions":[p]},{"evidence":[{**row,"event_facts":facts[:-1]}]}),set())

    def test_otello_requires_current_hashed_archive_corroboration(self):
        from scripts.reconcile_published_candidates import verified_other_season_evidence
        key="lirico-cagliari-opera-2027"
        url="https://www.liricocagliari.it/evento/otello/"
        row={"source_key":key,"source_url":url,"status":"out_of_monitored_season",
             "official_season":"2025","content_sha256":"a"*64}
        self.assertEqual(verified_other_season_evidence({"evidence":[row]}),{(key,url)})
        self.assertEqual(verified_other_season_evidence({"evidence":[{**row,"content_sha256":""}]}),set())
        self.assertEqual(verified_other_season_evidence({"evidence":[{**row,"official_season":"2026"}]}),set())
