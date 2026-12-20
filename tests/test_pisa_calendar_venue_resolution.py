import unittest
from scripts.auto_catalogue import verified_venue

class PisaCalendarVenueResolutionTest(unittest.TestCase):
    def test_explicit_venue(self):
        venue = {"city": "Pisa", "name": "Teatro Verdi", "id": "test-pisa"}
        registry = {"venues": {"Pisa|Teatro Verdi": venue}}
        self.assertEqual(verified_venue("pisa-future-calendar", [{"venue": "Teatro Verdi"}], registry), ("Pisa", "Teatro Verdi", venue))

    def test_unidentified_venue(self):
        for venue in (None, "Ridotto", "Teatro Verdi di Padova"):
            self.assertIsNone(verified_venue("pisa-future-calendar", [{"venue": venue}], {"venues": {}}))
