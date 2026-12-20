import json
from pathlib import Path
import unittest

from opera_atlas.national_rolling_venues import SOURCES, eligible_detail, extract_index, parse_detail
from opera_atlas.camogli_opera import INDEX, extract_index as camogli_index

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = json.loads((ROOT / "data/identity-registry.json").read_text())


class RollingVenueTests(unittest.TestCase):
    def test_exact_origins(self):
        for key, (index, *_rest) in SOURCES.items():
            self.assertFalse(eligible_detail(key, index + "?other=1"))
            self.assertFalse(eligible_detail(key, "https://example.org/event/"))

    def test_pinerolo_double_bill(self):
        key = "pinerolo-incontro-rolling"
        url = "https://teatro.arteinvitapinerolo.it/eventi/2028-03-13-suor-angelica-e-cavalleria-rusticana"
        html = ("<h1>Suor Angelica e Cavalleria rusticana</h1>"
                "<p>Mettiamoci all’Opera. Suor Angelica di Puccini e "
                "Cavalleria rusticana di Mascagni.</p>"
                "<p>Data 13 marzo 2028 Orario Ore 20:45 Luogo Teatro Incontro</p>")
        rows = parse_detail(html, key=key, url=url, registry=REGISTRY)
        self.assertEqual(len(rows), 2)
        self.assertEqual({r["composer"] for r in rows}, {"Giacomo Puccini", "Pietro Mascagni"})
        with self.assertRaises(ValueError):
            parse_detail(html.replace("di Mascagni", "senza credito"), key=key, url=url, registry=REGISTRY)

    def test_pinerolo_discovery_filters_mixed_calendar(self):
        key = "pinerolo-incontro-rolling"
        index = SOURCES[key][0]
        html = ('<a href="/eventi/2028-01-01-concerto">Concerto</a>'
                '<a href="/eventi/2028-02-01-opera">Mettiamoci all’Opera</a>')
        self.assertEqual(len(extract_index(html, key=key, url=index, min_links=1)), 1)

    def test_udine_excludes_school_matinee(self):
        key = "udine-nuovo-rolling"
        url = "https://www.teatroudine.it/evento/aida/2028-05-21/"
        html = ("<h1>Aida</h1><p>Aida 21 maggio 2028 ore 10:00 "
                "22 maggio 2028 ore 20:00 Opera Aida musica di Giuseppe Verdi "
                "libretto di Ghislanzoni Luogo Teatro Nuovo Giovanni da Udine</p>")
        rows = parse_detail(html, key=key, url=url, registry=REGISTRY)
        self.assertEqual([(r["date"], r["starts_at"]) for r in rows], [("2028-05-22", "20:00")])

    def test_camogli_mixed_index_does_not_require_fixed_titles(self):
        html = ('<h1>Stagione</h1><a href="/evento/nuova-opera/">Titolo futuro</a>'
                '<a href="/evento/musical/">Musical</a>')
        links = camogli_index(html, url=INDEX, min_links=1)
        self.assertIn("https://www.teatrosocialecamogli.it/evento/nuova-opera/", links)
        self.assertNotIn("https://www.teatrosocialecamogli.it/evento/musical/", links)


if __name__ == "__main__":
    unittest.main()
