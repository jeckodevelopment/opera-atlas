import unittest
from opera_atlas.camogli_opera import INDEX, REVIEWED_ARCHIVE, eligible_detail, extract_index, parse_detail

class CamogliTests(unittest.TestCase):
    def test_index_filters_and_allows_empty(self):
        html = '<h1>Spazio Musica</h1><a href="/evento/rigoletto/">Giuseppe Verdi Opera “Rigoletto”</a><a href="/evento/concerto/">Concerto</a>'
        self.assertEqual(len(set(extract_index(html, url=INDEX, min_links=1)) - REVIEWED_ARCHIVE), 1)
        self.assertEqual(set(extract_index('<h1>Spazio Musica</h1>', url=INDEX, min_links=1)), REVIEWED_ARCHIVE)
    def test_wrong_venue_and_host(self):
        self.assertFalse(eligible_detail("https://example.org/evento/rigoletto/"))
        html = '<h1>Giuseppe Verdi Opera “Rigoletto”</h1><p>Scheda Evento</p><p>Data giovedì, 27 Agosto 2026</p><p>Ora 20:00</p><p>Categoria</p><p>Sede Teatro delle Clarisse</p>'
        with self.assertRaises(ValueError):
            parse_detail(html, url="https://www.teatrosocialecamogli.it/evento/rigoletto/", registry={"works":{}})
    def test_verified_ticket(self):
        html = '<h1>Giuseppe Verdi Opera “Rigoletto”</h1><p>Scheda Evento</p><p>Data giovedì, 27 Agosto 2026</p><p>Ora 20:00</p><p>Categoria</p><p>Sede Teatro Sociale di Camogli</p>'
        registry = {"works":{"rigoletto":{"title":"Rigoletto","composer":"Giuseppe Verdi"}}}
        row = parse_detail(html, url="https://www.teatrosocialecamogli.it/evento/rigoletto/", registry=registry)
        self.assertEqual(row, ("Rigoletto","Giuseppe Verdi","Teatro Sociale di Camogli","2026-08-27","20:00"))

if __name__ == "__main__":
    unittest.main()
