import unittest
from opera_atlas.cagliari_detail_parser import parse_detail
from scripts.reconcile_published_candidates import reconcile

class StandaloneOperaEligibility(unittest.TestCase):
    def test_explicit_dates_without_brochure(self):
        url="https://www.liricocagliari.it/evento/tosca/"
        html=("<h1>Tosca</h1><h2>Giacomo Puccini</h2><h3>Date</h3>"
              "<p>ore 20:00 ven 08/01/2027</p><h3>Cast</h3>")
        self.assertEqual(parse_detail(html,url=url)[-1],[("2027-01-08","20:00")])
        with self.assertRaises(ValueError):
            parse_detail(html.replace("/2027",""),url=url)
    def test_absence_from_brochure_reopens_candidate(self):
        row={"id":"standalone","source_key":"lirico-cagliari-opera-2027",
             "official_url":"https://www.liricocagliari.it/evento/tosca/",
             "status":"not_in_official_season"}
        result,_=reconcile({"schema_version":1,"candidates":[row]},set(),
                           cagliari_season_urls=set())
        self.assertEqual(result["candidates"][0]["status"],"needs_review")
