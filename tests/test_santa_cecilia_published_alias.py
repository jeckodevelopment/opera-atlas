import unittest

from opera_atlas.santa_cecilia_opera import VENUE, published_detail_alias
from scripts.discover_season_indexes import classify


class PublishedAliasTests(unittest.TestCase):
    def setUp(self):
        self.production = {
            "source_url": "https://santacecilia.it/en/concerto/daniel-harding-leoncavallo-pagliacci/",
            "venue": VENUE,
            "municipality": "Roma",
            "title": "Pagliacci",
            "composer": "Ruggero Leoncavallo",
            "dates": [["2027-05-13", "19:30"]],
        }

    def test_published_italian_calendar_url(self):
        url = published_detail_alias(self.production)
        self.assertEqual(url, "https://santacecilia.it/concerto/daniel-harding-leoncavallo-pagliacci/")
        self.assertEqual(classify("roma-santa-cecilia-rolling-opera", url, {url}), "already_catalogued")

    def test_unrelated_or_incomplete_productions(self):
        for field, value in (("venue", "Other"), ("municipality", "Milano"),
                             ("dates", []), ("composer", ""), ("title", ""),
                             ("source_url", "https://example.org/en/concerto/test/"),
                             ("source_url", "https://santacecilia.it/en/other/")):
            with self.subTest(field=field, value=value):
                self.assertIsNone(published_detail_alias({**self.production, field: value}))


if __name__ == "__main__":
    unittest.main()
