import unittest
from scripts.refresh_composer_portraits import commons_portrait

class ReviewedCommonsTests(unittest.TestCase):
    def test_exact_author_release(self):
        def api(endpoint, **params):
            return {"query":{"pages":{"1":{"categories":[{"title":"Category:PD-user"}],
                       "imageinfo":[{"mime":"image/jpeg","url":"https://upload.wikimedia.org/wikipedia/commons/2/23/Antonio_Cericola_dirige_l%27orchestra.jpg",
                       "descriptionurl":"https://commons.wikimedia.org/wiki/File:Antonio_Cericola_dirige_l%27orchestra.jpg",
                       "extmetadata":{k:{"value":v} for k,v in {"LicenseShortName":"Public domain","License":"pd","Copyrighted":"False","Artist":"Antonio Cericola"}.items()}}]}}}}
        rights, reason = commons_portrait({"name":"Antonio Cericola"},"Q1","Antonio Cericola dirige l'orchestra.jpg",api,atlas=True)
        self.assertIsNone(reason)
        self.assertEqual(rights["rights_evidence"],"editorial_verified_pd_user")
        self.assertIsNone(commons_portrait({"name":"Other"},"Q1","Other.jpg",api,atlas=True)[0])
        self.assertIsNone(commons_portrait({"name":"Antonio Cericola"},"Q1","Antonio Cericola dirige l'orchestra.jpg",api)[0])
