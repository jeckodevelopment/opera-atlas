import unittest
from opera_atlas.roma_detail_parser import parse_roma_credited_detail,HENZE_CUBA_URL
from scripts.collect_candidate_details import parse_source_credited_opera_detail
from scripts.discover_season_indexes import excluded_nonopera

HTML=("<p>Stagione 2025/2026</p><h1>Hans Werner Henze 100</h1>"
      "<p>LA PICCOLA CUBANA</p><p>Vaudeville in 5 scene di Hans Magnus Enzensberger</p>"
      "<p>EL CIMARRÓN</p><p>Recital per quattro musicisti</p>"
      "<h3>Dove</h3><h3>Teatro Nazionale</h3><h3>Le date</h3>"
      "<h4>La piccola cubana</h4><p>venerdì 15 Mag ORE 20:00</p>"
      "<h4>El Cimarrón</h4><p>domenica 17 Mag ORE 20:00</p>"
      "<h4>El Cimarrón</h4><p>mercoledì 20 Mag ORE 20:00</p>"
      "<h4>La piccola cubana</h4><p>giovedì 21 Mag ORE 20:00</p>"
      "<h3>Ti può interessare anche</h3>")

class RomeHenzeCuba(unittest.TestCase):
    def test_two_independent_operatic_recitals_only(self):
        self.assertEqual(parse_roma_credited_detail(HTML,url=HENZE_CUBA_URL),
            ("La piccola Cubana","Hans Werner Henze","Teatro Nazionale",
             [("2026-05-15","20:00"),("2026-05-21","20:00")]))
        facts=parse_source_credited_opera_detail("opera-roma-season-2026-27",HENZE_CUBA_URL,HTML)
        self.assertEqual(len(facts),2)
        self.assertEqual({x["event_title"] for x in facts},{"La piccola Cubana"})
    def test_ambiguous_genre_clock_or_venue_fail_closed(self):
        for bad in (HTML.replace("Teatro Nazionale","Teatro Costanzi"),
                    HTML.replace("Recital per quattro musicisti","Opera in due atti"),
                    HTML.replace("giovedì 21","venerdì 21"),
                    HTML.replace("giovedì 21 Mag ORE 20:00","giovedì 21 Mag ORE 19:00"),
                    HTML.replace("2025/2026","2026/2027"),
                    HTML.replace("mercoledì 20 Mag ORE 20:00","")):
            with self.assertRaises(ValueError):
                parse_roma_credited_detail(bad,url=HENZE_CUBA_URL)
    def test_exact_cagliari_ballet_not_opera(self):
        self.assertTrue(excluded_nonopera("lirico-cagliari-opera-2027",
            "https://www.liricocagliari.it/evento/lo-schiaccianoci-2/"))
        self.assertFalse(excluded_nonopera("lirico-cagliari-opera-2027",
            "https://www.liricocagliari.it/evento/figlie-di-maggio/"))
