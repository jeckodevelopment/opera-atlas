import json
import unittest
from pathlib import Path

from opera_atlas.rete_lirica_marche import parse_production
from scripts.reviewed_double_bills import CASES, is_migrated, reviewed_slot, programs

ROOT = Path(__file__).resolve().parents[1]
DON = "https://www.fondazioneliricamarche.it/don-giovanni/"
LUCIA = "https://www.fondazioneliricamarche.it/lucia-di-lammermoor/"


class MarcheAndPineroloTests(unittest.TestCase):
    def test_public_dates_exclude_previews(self):
        for url, title, composer, day in [
            (DON, "Don Giovanni", "Wolfgang Amadeus Mozart", "14/11/2026"),
            (LUCIA, "Lucia di Lammermoor", "Gaetano Donizetti", "06/03/2027"),
        ]:
            html = (f"<h1>{title}</h1><p>di {composer}</p>"
                    f"<p>Fano</p><p>Teatro della Fortuna</p><p>{day} ore 20.30</p>"
                    "<p>anteprima giovani 12/11/2026 ore 17.00</p><h2>Cast</h2>")
            self.assertEqual(len(parse_production(html, url)), 1)
            self.assertEqual(parse_production(html, url)[0][-1], "20:30")

    def test_rejects_unverified_source_and_preview_only(self):
        with self.assertRaises(ValueError):
            parse_production("", "https://example.org/don-giovanni/")
        with self.assertRaises(ValueError):
            parse_production("<p>Don Giovanni di Wolfgang Amadeus Mozart Fano "
                             "Teatro della Fortuna anteprima giovani 12/11/2026 ore 17.00 Cast</p>", DON)

    def test_pinerolo_programs_and_legacy_aliases(self):
        registry = json.loads((ROOT / "data/identity-registry.json").read_text())
        facts = json.loads((ROOT / "data/verified-launch-catalog.json").read_text())
        self.assertTrue(all(is_migrated(registry, c) for c in CASES[-2:]))
        result = [p for p in programs(registry, facts) if p["municipality"] == "Pinerolo"]
        self.assertEqual(len(result), 2)
        self.assertEqual([len(p["performances"]) for p in result], [1, 1])
        self.assertEqual(reviewed_slot(registry, "Pinerolo", "Teatro Incontro",
                                       "Suor Angelica", "Giacomo Puccini", "2027-03-13"), "20:45")


if __name__ == "__main__":
    unittest.main()
