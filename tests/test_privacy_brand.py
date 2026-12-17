"""Privacy-by-default, association identity, logo and editorial ordering."""
import hashlib
import json
import re
import unittest
from pathlib import Path
from html.parser import HTMLParser

ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/"site"

class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images=[]
        self.links=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=="img":self.images.append(attrs)
        if tag=="a":self.links.append(attrs.get("href",""))

class AtlasLegalBrandTests(unittest.TestCase):
    def test_logo_in_every_public_page(self):
        from xml.etree import ElementTree
        from PIL import Image
        from scripts.deploy_atlas import FILES

        official=SITE/"operaplus-official-wordmark.png"
        self.assertEqual(hashlib.sha256(official.read_bytes()).hexdigest(),
                         "45977404177f681db0f42f9d86a56c31b9a23713982bc28be96c246205e5c334")
        with Image.open(official) as image:
            self.assertEqual((image.format,image.mode,image.size),("PNG","RGBA",(788,410)))

        wordmark="atlas-editorial-wordmark.svg"
        root=ElementTree.parse(SITE/wordmark).getroot()
        self.assertEqual(root.tag,"{http://www.w3.org/2000/svg}svg")
        self.assertEqual(root.get("viewBox"),"0 0 105 44")
        self.assertFalse(root.findall(".//{http://www.w3.org/2000/svg}image"))
        paths=root.findall("{http://www.w3.org/2000/svg}path")
        self.assertEqual(len(paths),2)
        self.assertEqual(paths[0].get("stroke"),"#a87d55")
        self.assertEqual(paths[1].get("fill"),"#fff8ea")
        self.assertTrue({official.name,wordmark,"atlas-logo.svg"}.issubset(FILES))

        css=(SITE/"styles.css").read_text()
        for rule in (".brand-opera-logo{height:62px}",".brand-atlas-label{height:38px}",
                     ".brand-opera-logo{height:51px}",".brand-atlas-label{height:32px}"):
            self.assertIn(rule,css)

        for file in ("index.html","detail.html","directory.html","in-scena.html","credits.html","privacy.html"):
            html=(SITE/file).read_text()
            parsed=Parser()
            parsed.feed(html)
            self.assertIn('<a href="./" class="brand" aria-label="Opera+ Atlas — homepage">',html,file)
            self.assertIn('<span class="brand-lockup" aria-hidden="true">',html,file)
            for asset,width,height in ((official.name,"788","410"),(wordmark,"105","44")):
                images=[x for x in parsed.images if x.get("src")==f"./{asset}"]
                self.assertEqual(len(images),1,file)
                self.assertEqual((images[0].get("width"),images[0].get("height"),images[0].get("alt")),
                                 (width,height,""),file)
            if file!="in-scena.html":
                self.assertIn("Associazione Opera+",html)
                self.assertIn("97925160018",html)
                self.assertIn("./privacy.html",parsed.links)

    def test_home_theatre_order_and_single_opera_theatre_heading(self):
        app=(SITE/"app.js").read_text()
        css=(SITE/"styles.css").read_text()
        self.assertIn('"torino/teatro-regio"',app)
        self.assertIn('"venezia/teatro-la-fenice"',app)
        self.assertIn('"napoli/teatro-di-san-carlo"',app)
        self.assertIn(".staging-group:not(.theatre-production) h3 a{font:inherit!important",css)
    def test_specific_licensed_images(self):
        js=(SITE/"image-client.js").read_text()
        self.assertIn('"verona":"Arena di Verona esterno.jpg"',js)
        self.assertIn('Georges Antoine Rochegrosse.jpg',js)
        self.assertIn("Arena_di_Verona_esterno.jpg",(SITE/"credits.html").read_text())
    def test_no_first_party_tracking_scripts(self):
        code="\n".join((SITE/f).read_text() for f in
           ("app.js","detail.js","directory.js","image-client.js","catalog-client.js",
            "festival-client.js","composer-client.js","composer-credits.js","in-scena.js"))
        for pattern in ("document.cookie","localStorage","sessionStorage","indexedDB","sendBeacon(","gtag(","googletagmanager","facebook.net","fbq("):
            self.assertNotIn(pattern,code)
        self.assertIn("navigator.geolocation.getCurrentPosition",code)
        policy=(SITE/"privacy.html").read_text()
        for mandatory in ("Titolare del trattamento","Cookie e strumenti di tracciamento","Diritti",
                          "raw.githubusercontent.com","Wikimedia Commons","info@opera.plus"):
            self.assertIn(mandatory,policy)
        htaccess=(SITE/".htaccess").read_text()
        self.assertIn('Referrer-Policy "no-referrer"',htaccess)
        self.assertIn('Permissions-Policy "geolocation=(self)"',htaccess)

    def test_privacy_discloses_media_and_public_data_processing(self):
        policy=(SITE/"privacy.html").read_text()
        for mandatory in ("Immagini, risorse esterne e collegamenti","opera.plus",
                          "Wikimedia Commons","upload.wikimedia.org","www.arteinvitapinerolo.it",
                          "raw.githubusercontent.com","cdn.jsdelivr.net","Google Maps",
                          "Dati personali presenti nel catalogo","persone viventi",
                          "fonti pubblicamente accessibili","legittimo interesse",
                          "OVHcloud","Conservazione, destinatari e trasferimenti","capo V"):
            self.assertIn(mandatory,policy)
        self.assertIn('href="./credits.html"',policy)
        self.assertIn("coordinate rilevate dal dispositivo",policy)
        self.assertIn("oggetto di verifica",policy)
        self.assertNotIn("OpenStreetMap",policy)
        detail=(SITE/"detail.js").read_text()
        self.assertIn("https://www.google.com/maps/search/",detail)
        audit=(ROOT/"docs/PRIVACY_COOKIE_AUDIT.md").read_text()
        for mandatory in ("media-local-resolutions.json","composer-local-media.json",
                          "www.arteinvitapinerolo.it","upload.wikimedia.org","In scena",
                          "art. 14","DPA"):
            self.assertIn(mandatory,audit)
        # Publication and contractual verification are not implied by a static test.
        self.assertIn("- [ ] **Browser e rete pubblicata**",audit)
        self.assertIn("- [ ] **Hosting e responsabili del trattamento:**",audit)

if __name__=="__main__":
    unittest.main()
