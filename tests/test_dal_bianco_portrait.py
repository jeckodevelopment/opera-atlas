import unittest
from scripts.stage_composer_media import dal_bianco_image

class DalBiancoPortraitTests(unittest.TestCase):
    def test_exact_alt(self):
        self.assertEqual(dal_bianco_image('<img src="/wp-content/uploads/2026/11/photo.jpg" alt="Arturo Dal Bianco">'), "https://www.sevenpress.com/wp-content/uploads/2026/11/photo.jpg")

    def test_exact_caption(self):
        self.assertEqual(dal_bianco_image('<figure><img src="/wp-content/uploads/portrait.jpg"><figcaption>Arturo Dal Bianco</figcaption></figure>'), "https://www.sevenpress.com/wp-content/uploads/portrait.jpg")

    def test_reject_ambiguous_or_wrong_host(self):
        for html in ('<img src="https://other.example/photo.jpg" alt="Arturo Dal Bianco">', '<img src="/wp-content/uploads/a.jpg" alt="Arturo Dal Bianco"><img src="/wp-content/uploads/b.jpg" alt="Arturo Dal Bianco">', '<img src="/wp-content/uploads/a.jpg" alt="OperaLand">'):
            with self.assertRaises(ValueError):
                dal_bianco_image(html)
