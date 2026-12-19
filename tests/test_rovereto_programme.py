import unittest
from opera_atlas.new_regional_opera import extract_index, parse_detail, rovereto_composite

class RoveretoProgrammeTests(unittest.TestCase):
    def test_numeric_article_and_double_bill(self):
        key="rovereto-rosmini-rolling-opera"
        url="https://www.euritmus.com/2756-2/"
        index="https://www.euritmus.com/progetto-opera/"
        self.assertIn(url,extract_index(key,'<a href="'+url+'">Dittico</a>',url=index))
        html="""<p>Rovereto, Teatro Rosmini, giovedì 3 dicembre 2026, ore 20.30</p>
        <p>DITTICO</p><p>PROGRAMMA</p><p>Giovan Battista Pergolesi</p>
        <p>LA SERVA PADRONA</p><p>Libretto di Gennaro Antonio Federico</p>
        <p>intervallo</p><p>Alessandro Meacci</p><p>LA SERVA LADRONA</p>
        <p>Libretto di Giacomo Fornari</p>"""
        rows=parse_detail(key,url,html,{})
        self.assertEqual(len(rows),2)
        self.assertEqual({r[2:] for r in rows},{("Teatro Rosmini","2026-12-03","20:30")})
        self.assertIsNone(rovereto_composite(html.replace("DITTICO","Concerto")))
        with self.assertRaises(ValueError):
            parse_detail("rovereto-zandonai-rolling-opera",url,html,{})
