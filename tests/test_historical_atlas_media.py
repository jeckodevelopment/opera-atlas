import unittest
from scripts.reviewed_historical_atlas_media import reviewed_pd, normalized_sha1, PINS


class HistoricalReviewTests(unittest.TestCase):
    def test_exact_sha_and_current_rights(self):
        name = "Ariadne Auf Naxos.jpg"
        pin = PINS[name]
        source = "https://commons.wikimedia.org/wiki/File:Ariadne_Auf_Naxos.jpg"
        url = "https://upload.wikimedia.org/wikipedia/commons/a/a0/Ariadne_Auf_Naxos.jpg"
        image = {"mime":"image/jpeg","sha1":pin["sha1"]}
        fields = {"Artist":pin["author"],"Copyrighted":"False","License":"pd","LicenseShortName":"Public domain"}
        field = lambda k: fields.get(k,"")
        self.assertEqual(reviewed_pd(name,source,url,image,field,set())["sha1"],pin["sha1"])
        self.assertIsNone(reviewed_pd(name,source,url,{**image,"sha1":"0"*40},field,set()))
        self.assertIsNone(reviewed_pd(name,source,url,image,field,{"Category:Deletion requests"}))
        fields["Restrictions"] = "permission required"
        self.assertIsNone(reviewed_pd(name,source,url,image,field,set()))
        self.assertIsNone(reviewed_pd("Other.jpg",source,url,image,field,set()))

    def test_base36_sha1_and_revision(self):
        self.assertEqual(normalized_sha1("z"),"0"*38+"23")
        name = "Jenufa.jpg"
        pin = PINS[name]
        source = "https://commons.wikimedia.org/wiki/File:Jenufa.jpg"
        url = "https://upload.wikimedia.org/wikipedia/commons/a/aa/Jenufa.jpg"
        image = {"mime":"image/jpeg","sha1":"a"*40,"timestamp":"2007-04-07T09:17:00Z"}
        fields = {"Artist":pin["author"],"Copyrighted":"False","License":"pd","LicenseShortName":"Public domain"}
        field = lambda k:fields.get(k,"")
        self.assertIsNotNone(reviewed_pd(name,source,url,image,field,{"Category:Template Unknown (author)"}))
        self.assertIsNone(reviewed_pd(name,source,url,{**image,"timestamp":"2026-11-29T00:00:00Z"},field,set()))


    def test_exact_scanned_score_not_generic_flickr_permission(self):
        name = "Siberia - dramma in tre atti (1903) (14763476032).jpg"
        pin = PINS[name]
        from urllib.parse import quote
        file = quote(name.replace(" ","_"))
        source = "https://commons.wikimedia.org/wiki/File:" + file
        url = "https://upload.wikimedia.org/wikipedia/commons/b/b1/" + file
        fields = {"Artist":pin["author"],"Copyrighted":"True","LicenseShortName":"No restrictions",
                  "LicenseUrl":"https://www.flickr.com/commons/usage/"}
        field = lambda k:fields.get(k,"")
        image = {"mime":"image/jpeg","sha1":pin["sha1"]}
        self.assertIsNotNone(reviewed_pd(name,source,url,image,field,set()))
        self.assertIsNone(reviewed_pd(name,source,url,{**image,"sha1":"a"*40},field,set()))
        self.assertIsNone(reviewed_pd("Unreviewed.jpg",source,url,image,field,set()))
        fields["LicenseShortName"] = "All rights reserved"
        self.assertIsNone(reviewed_pd(name,source,url,image,field,set()))

    def test_reviewed_callas_png_only(self):
        name = "Pescucci Callas 1969.png"
        source = "https://commons.wikimedia.org/wiki/File:Pescucci_Callas_1969.png"
        url = "https://upload.wikimedia.org/wikipedia/commons/a/aa/Pescucci_Callas_1969.png"
        image = {"mime":"image/png","sha1":"a"*40,"timestamp":"2025-11-24T14:41:00Z"}
        fields = {"Artist":PINS[name]["author"],"Copyrighted":"False","License":"pd","LicenseShortName":"Public domain"}
        field = lambda k: fields.get(k,"")
        self.assertIsNotNone(reviewed_pd(name,source,url,image,field,set()))
        self.assertIsNone(reviewed_pd(name,source,url,{**image,"mime":"image/jpeg"},field,set()))
        self.assertIsNone(reviewed_pd(name,source,url,{**image,"timestamp":"2026-11-29T00:00:00Z"},field,set()))
        fields["Restrictions"] = "permission required"
        self.assertIsNone(reviewed_pd(name,source,url,image,field,set()))

    def test_akutagawa_historical_portrait_exact_checksum(self):
        name = "Ryunosuke Akutagawa 01.jpg"
        source = "https://commons.wikimedia.org/wiki/File:Ryunosuke_Akutagawa_01.jpg"
        url = "https://upload.wikimedia.org/wikipedia/commons/a/aa/Ryunosuke_Akutagawa_01.jpg"
        fields = {"Artist":PINS[name]["author"],"Copyrighted":"False","License":"pd","LicenseShortName":"Public domain"}
        field = lambda k: fields.get(k,"")
        image = {"mime":"image/jpeg","sha1":PINS[name]["sha1"]}
        self.assertIsNotNone(reviewed_pd(name,source,url,image,field,{"Category:Template Unknown (author)"}))
        self.assertIsNone(reviewed_pd(name,source,url,{**image,"sha1":"0"*40},field,set()))
