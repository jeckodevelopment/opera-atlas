import unittest
from scripts.discover_season_indexes import _teatro_grande_links

URL = "https://teatrogrande.it/it/stagione"

def card(category):
    return ('<article class="card"><div class="card-category">' + category +
            '</div><a class="card-link" href="/it/stagioni/2026/example">Dettaglio</a></article>')

class BresciaCalendarTests(unittest.TestCase):
    def test_explicit_non_opera_calendar(self):
        html = "".join(card(c) for c in ("concerti", "danza", "educational"))
        self.assertEqual(_teatro_grande_links(URL, html, 1), [])

    def test_unknown_or_missing_structure_is_not_empty(self):
        for html in ("", card("concerti"), "".join(card(c) for c in ("concerti", "danza", "categoria sconosciuta"))):
            with self.assertRaises(ValueError):
                _teatro_grande_links(URL, html, 1)

    def test_opera_and_balletto_link_is_retained(self):
        self.assertEqual(_teatro_grande_links(URL, card("opera e balletto"), 1),
                         ["https://teatrogrande.it/it/stagioni/2026/example"])

    def test_opera_link_is_retained(self):
        self.assertEqual(_teatro_grande_links(URL, card("opera"), 1),
                         ["https://teatrogrande.it/it/stagioni/2026/example"])
