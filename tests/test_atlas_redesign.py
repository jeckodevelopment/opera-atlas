"""Atlas redesign 2.0: public navigation, upcoming national inventory and responsive hero."""
from pathlib import Path
import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser

ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/"site"

class AtlasRedesignTests(unittest.TestCase):
    def test_home_has_editorial_hero_and_live_placeholders(self):
        html=(SITE/"index.html").read_text()
        self.assertIn("L’atlante dell’opera in Italia",html)
        self.assertIn("Opera vicino a te",html)
        self.assertEqual(set(re.findall(r'data-atlas-count="([^"]+)"',html)),
                         {"productions","performances","works","venues","cities"})
        for id in ("location","locate-me","radius","period","search","from","to","time-filter","sort","events","calendar-view"):
            self.assertIn(f'id="{id}"',html)
        self.assertEqual(html.count('id="filters"'),1)

    def test_public_navigation_keeps_catalog_and_hides_observatory(self):
        for page in ("index.html","detail.html","directory.html","in-scena.html","privacy.html","credits.html"):
            html=(SITE/page).read_text()
            menus=re.findall(r'<nav[^>]*class="(?:primary-nav|mobile-nav)"[^>]*>(.*?)</nav>',html,re.S)
            self.assertEqual(len(menus),2,page)
            for menu in menus:
                self.assertNotIn("osservatorio",menu.lower(),page)
                for label in ("Home","In scena","Spettacoli","Opere","Teatri","Festival"):
                    self.assertIn(">"+label+"</a>",menu,page)

    def test_responsive_identity_preserves_logo_and_controls(self):
        css=(SITE/"styles.css").read_text()
        self.assertIn("--atlas-bordeaux:#400e19",css)
        self.assertIn(".atlas-home .atlas-home-hero",css)
        self.assertIn("grid-template-columns:repeat(6,minmax(0,1fr))",css)
        self.assertIn("width:auto;height:52px",css)
        self.assertIn("width:auto;height:42px",css)

    @unittest.skipUnless(shutil.which("node"),"Node.js unavailable")
    def test_future_inventory_counts_dates_statuses_coproductions_and_programs(self):
        js=(SITE/"app.js").read_text()
        start=js.index("function futureCatalogCounts(")
        end=js.index("function renderFutureCatalogCounts(",start)
        program=js[start:end]+"""
const assert=require("node:assert/strict");
const urls=e=>({staging:e.staging_id,venue:e.venue_id,work:e.work_id});
const a={id:"a",local_date:"2026-11-29",status:"announced",staging_id:"s1",production_group_id:"g1",work_id:"w1",venue_id:"v1",municipality:"Torino"};
const b={...a,id:"b",local_date:"2026-12-01",status:"confirmed",staging_id:"s2",venue_id:"v2",municipality:"Milano"};
const c={...a,id:"c",staging_id:"s3",production_group_id:null,program_id:"p1",program_components:[{work_id:"w1"},{work_id:"w2"}]};
const events=[a,a,b,c,{...a,id:"old",local_date:"2026-11-28"},{...a,id:"cancel",status:"cancelled"},{...a,id:"postponed",status:"postponed"}];
assert.deepEqual(futureCatalogCounts(events,"2026-11-29",urls),{productions:2,performances:3,works:2,venues:2,cities:2});
assert.deepEqual(futureCatalogCounts(events,"2027-01-01",urls),{productions:0,performances:0,works:0,venues:0,cities:0});
"""
        result=subprocess.run(["node","-e",program],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

if __name__=="__main__":
    unittest.main()
