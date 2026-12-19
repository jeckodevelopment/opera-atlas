import unittest
from opera_atlas.rho_lirica import parse as parse_rho, URL
from opera_atlas.brescia_detail_parser import parse_brescia_double_bill
from scripts.auto_catalogue import split_verified_season
from tests.test_brescia_double_bill import fixture, URL as BRESCIA


class SourceIndependentCreditsTests(unittest.TestCase):
    def test_rho_unknown_work(self):
        html=("<p>Teatro Civico Roberto de Silva</p>"
              "<p>10 GEN 2028 ore 20.30 12 GEN 2028 ore 15.30</p>"
              "<h2>La rondine</h2><p>Opera in tre atti</p>"
              "<p>Musica di Giacomo Puccini</p><p>Libretto</p>")
        rows=parse_rho(html,URL,{})
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0][:2],("La rondine","Giacomo Puccini"))

    def test_brescia_double_bill_without_catalogue(self):
        rows=parse_brescia_double_bill(fixture(),url=BRESCIA,works={})
        self.assertEqual(len(rows),4)
        self.assertEqual({x["composer"] for x in rows},
                         {"Pietro Mascagni","Ruggero Leoncavallo"})
        with self.assertRaises(ValueError):
            parse_brescia_double_bill(fixture().replace("Musica di Pietro Mascagni",""),
                                      url=BRESCIA,works={})

    def test_independent_season_and_shared_ticket(self):
        rows=[{"event_title":title,"composer":composer,"venue":"Teatro Grande",
               "date":day,"starts_at":day+"T20:00:00+01:00"}
              for title,composer,day in (
                  ("La rondine","Giacomo Puccini","2027-01-10"),
                  ("Iolanta","Pëtr Čajkovskij","2027-01-12"))]
        item={"source_key":"new-season","status":"needs_editorial_review",
              "event_facts":rows}
        self.assertEqual(len(split_verified_season(item)),2)
        rows[1].update(date=rows[0]["date"],starts_at=rows[0]["starts_at"])
        self.assertEqual(split_verified_season(item),[item])
        item["status"]="needs_program_review"
        self.assertEqual(split_verified_season(item),[item])


if __name__=="__main__":
    unittest.main()
