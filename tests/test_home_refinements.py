"""Approved Atlas homepage counts, small dates, and festival visual hierarchy."""
import unittest
from pathlib import Path
import subprocess
import shutil

SITE=Path(__file__).resolve().parents[1]/"site"
class AtlasHomeRefinementTests(unittest.TestCase):
    def test_mobile_nearby_results_use_full_width_and_wrap_titles(self):
        css=(SITE/"styles.css").read_text()
        mobile=css.split("/* Mobile search results:",1)[1].split("/* Atlas redesign",1)[0]
        self.assertIn(".atlas-home #events.events{grid-template-columns:minmax(0,1fr)",mobile)
        self.assertIn(".atlas-home #events.events>.event{width:100%;max-width:none",mobile)
        self.assertIn("overflow-wrap:anywhere",mobile)
        self.assertIn("max-height:260px",mobile)
        self.assertIn("flex-wrap:wrap",mobile)
        self.assertIn("@media(max-width:350px)",mobile)
        self.assertIn("grid-column:1;grid-row:2",mobile)
        self.assertNotIn("scroll-snap",mobile)
    def test_mobile_advanced_filters_fit_safari_viewport(self):
        css=(SITE/"styles.css").read_text()
        html=(SITE/"index.html").read_text()
        mobile=css.split("/* iOS Safari: advanced filters",1)[1]
        self.assertIn("@media(max-width:700px)",mobile)
        self.assertIn(".atlas-home #advanced-filters .advanced-grid{display:grid;grid-template-columns:minmax(0,1fr)",mobile)
        self.assertIn("grid-column:auto;gap:6px;min-width:0;width:100%;max-width:100%",mobile)
        self.assertIn("box-sizing:border-box;min-width:0;width:100%;max-width:100%;height:44px",mobile)
        self.assertIn("font-size:16px",mobile)
        self.assertIn('input[type="date"]::-webkit-date-and-time-value',mobile)
        self.assertIn('input[type="date"]::-webkit-datetime-edit',mobile)
        self.assertNotIn(".form-grid.advanced-grid{grid-template-columns:repeat(2",css)
        self.assertIn('<details class="advanced-filters" id="advanced-filters">',html)
        for field in ("search","city","region","from","to","time-filter","sort"):
            self.assertIn('id="'+field+'"',html)

    def test_opera_ecosystem_banners_are_local_responsive_and_linked(self):
        import hashlib
        from scripts.deploy_atlas import FILES
        html=(SITE/"index.html").read_text()
        css=(SITE/"styles.css").read_text()
        section=html.split('<section class="atlas-ecosystem-banners"',1)[1].split("</section>",1)[0]
        self.assertIn('href="https://opera.plus/"',section)
        self.assertIn('href="https://opera.plus/magazine/"',section)
        self.assertEqual(section.count('loading="lazy"'),2)
        self.assertEqual(section.count('class="atlas-banner-cta"'),2)
        self.assertNotIn("target=",section)
        self.assertIn(".atlas-ecosystem-banners{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))",css)
        self.assertIn(".atlas-ecosystem-banners{grid-template-columns:minmax(0,1fr)",css)
        self.assertIn(".atlas-banner-copy{position:relative",css)
        self.assertIn("overflow-wrap:anywhere",css)
        for name,digest in (
            ("banner-opera.webp","921f331f45d9de7a53d6226cc2e68ef3682488bb890c85648fe905a171f53935"),
            ("banner-magazine.webp","a5f004d8b3ccb65521aa89004035198094ae1b60793f3496f9496fe4acf2e4e6"),
        ):
            self.assertIn('src="./'+name+'"',section)
            self.assertIn(name,FILES)
            self.assertIn("'site/"+name+"'",(SITE.parent/".github/workflows/deploy-atlas.yml").read_text())
            data=(SITE/name).read_bytes()
            self.assertEqual(data[:4],b"RIFF")
            self.assertEqual(data[8:12],b"WEBP")
            self.assertEqual(hashlib.sha256(data).hexdigest(),digest)
        self.assertLess(html.index('class="atlas-ecosystem-banners"'),html.index("</main>"))

    def test_small_calendars_and_dynamic_count(self):
        js=(SITE/"app.js").read_text()
        css=(SITE/"styles.css").read_text()
        self.assertIn("function compactDate(event)",js)
        self.assertIn('node("div","home-calendar-list")',js)
        self.assertIn('count.textContent=filteredResultsLabel(filtered,window.OperaAtlasCatalog.urls);',js)
        self.assertIn('<h2 id="results-title">In scena vicino a te</h2>',(SITE/"index.html").read_text())
        self.assertIn(".home-calendar{width:53px",css)
        self.assertIn(".home-calendar-more",css)
    def test_festival_band_and_theatre_titles(self):
        css=(SITE/"styles.css").read_text()
        self.assertIn("#festival::before",css)
        self.assertIn("background:linear-gradient(115deg,#18242a",css)
        self.assertIn(".detail-related .theatre-production h3 a{font:inherit!important",css)
        self.assertIn(".detail-related .theatre-production .mini-calendar{min-height:68px",css)
        self.assertIn(".mini-calendar{appearance:none",css) # original production sizing intact
    def test_summary_fallback_and_home_discovery(self):
        home=(SITE/"app.js").read_text()
        directory=(SITE/"directory.js").read_text()
        self.assertIn("loadWorkDescriptions()",home)
        self.assertIn('workDescriptions[event.work_slug]||""',home)
        self.assertIn('node("span","discovery-description",description)',home)
        self.assertIn('https://raw.githubusercontent.com/jeckodevelopment/opera-atlas/main/site/',directory)
    def test_curated_repertoire_is_in_requested_order(self):
        import re
        home=(SITE/"app.js").read_text(encoding="utf-8")
        block=home.split("const HOME_REPERTOIRE_IDS=Object.freeze([",1)[1].split("]);",1)[0]
        ids=re.findall(r'"(oa-w-\d{6})"',block)
        self.assertEqual(ids,[
            "oa-w-000026", # Rigoletto
            "oa-w-000038", # Aida
            "oa-w-000023", # Don Giovanni
            "oa-w-000031", # Norma
            "oa-w-000022", # Tosca
            "oa-w-000021"  # Lucia di Lammermoor
        ])
        self.assertIn("for(const id of HOME_REPERTOIRE_IDS)",home)
        self.assertNotIn("[...works].sort",home)

    def test_home_theatre_images_use_verified_venue_photos(self):
        import json
        home=(SITE/"app.js").read_text(encoding="utf-8")
        images=(SITE/"image-client.js").read_text(encoding="utf-8")
        registry=json.loads((SITE.parent/"data/venue-directory.json").read_text(encoding="utf-8"))
        carlo=next(v for v in registry["venues"] if v["city"]=="Genova" and v["slug"]=="teatro-carlo-felice")
        self.assertEqual(carlo["photo_file"],"Genova - Teatro Carlo Felice.jpg")
        self.assertIn("const homeVenueProfiles=new Map()",home)
        self.assertIn("const entries=await window.OperaAtlasCatalog.venues()",home)
        self.assertIn('const path of HOME_THEATRE_ROUTES',home)
        self.assertIn("photo_file:profile?.photo_file",home)
        self.assertIn("loadHomeVenueProfiles().catch",home)
        self.assertIn('city==="genova" && title==="Teatro Carlo Felice"',images)
        self.assertIn('"Genova - Teatro Carlo Felice.jpg"',images)
        self.assertIn("const verified=event?.photo_file || knownVenueFile;",images)

    def test_curated_home_theatres_have_requested_six_venues(self):
        import re,json
        home=(SITE/"app.js").read_text(encoding="utf-8")
        raw=home.split("const HOME_THEATRE_ROUTES=Object.freeze([",1)[1].split("]);",1)[0]
        routes=re.findall(r'"([a-z-]+/[a-z-]+)"',raw)
        self.assertEqual(routes,[
            "torino/teatro-regio","verona/arena-di-verona",
            "milano/teatro-alla-scala","genova/teatro-carlo-felice",
            "venezia/teatro-la-fenice","napoli/teatro-di-san-carlo"])
        self.assertNotIn("novara/teatro-coccia",routes)
        self.assertNotIn("ravenna/teatro-dante-alighieri",routes)
        self.assertIn("for(const path of HOME_THEATRE_ROUTES)",home)
        self.assertIn("const matching=[...venues].find",home)
        self.assertIn("const event=matching?.[1] || (profile ?",home)
        self.assertIn("window.OperaAtlasCatalog.urls(event).venue",home)
        directory=json.loads((SITE.parent/"data/venue-directory.json").read_text(encoding="utf-8"))
        records={v["city_slug"]+"/"+v["slug"]:v for v in directory["venues"]}
        for route in routes:
            self.assertIn(route,records)
            self.assertTrue(records[route].get("photo_file"),route)
            self.assertTrue(records[route].get("photo_source_url","").startswith("https://commons.wikimedia.org/"),route)

    def test_single_editorial_tile_layout_matches_mockup(self):
        html=(SITE/"index.html").read_text()
        css=(SITE/"styles.css").read_text()
        js=(SITE/"app.js").read_text()
        self.assertIn('Tutto il repertorio →',html)
        self.assertIn('class="atlas-discovery-masks"',html)
        self.assertIn('grid-template-columns:minmax(0,55%) minmax(0,1fr) 25px',css)
        self.assertIn('.atlas-home .atlas-discovery-grid .discovery-links{display:block',css)
        self.assertNotIn('scroll-snap-type:x mandatory',css[css.index('/* Homepage editorial grid'):])
        self.assertIn('const work=dailyDiscovery(workChoices,todayInItaly())',js)
        self.assertIn('const venue=dailyDiscovery(venueChoices,todayInItaly())',js)
        self.assertIn('const selected=nextFestival(festivals,catalog,todayInItaly())',js)
        self.assertIn('["book","Scheda opera"]',js)
        self.assertIn('["building","Scheda teatro"]',js)
        self.assertIn('["calendar",festivalDateRange(dates)]',js)
        self.assertIn('node("span","discovery-chevron","›")',js)

    def test_full_width_tiles_and_original_mockup_hero(self):
        from scripts.deploy_atlas import FILES
        html=(SITE/"index.html").read_text()
        css=(SITE/"styles.css").read_text()
        import re
        self.assertNotIn("#discover-works,#discover-venues,#discover-festivals{",css)
        grid=css[css.index("/* Homepage editorial grid"):]
        for selector in (".discovery-links",".discovery-card"):
            rule=re.search(r"\.atlas-home \.atlas-discovery-grid "+re.escape(selector)+r"\{([^}]+)\}",grid).group(1)
            self.assertIn("width:100%",rule)
            self.assertIn("max-width:none",rule)
        self.assertIn("overflow-wrap:anywhere",grid)
        self.assertIn("border-top:0;min-width:0;width:100%",grid)
        self.assertIn("html{background:var(--atlas-bordeaux);margin:0;padding:0;border:0}",css)
        self.assertIn('src="./atlas-hero-mockup.webp"',html)
        self.assertIn("atlas-hero-mockup.webp",FILES)
        image=(SITE/"atlas-hero-mockup.webp").read_bytes()
        self.assertEqual(image[:4],b"RIFF")
        self.assertEqual(image[8:12],b"WEBP")
        self.assertGreater(len(image),40000)
        import hashlib
        self.assertEqual(hashlib.sha256(image).hexdigest(),"318c5011d4844f7ff3d8303b60e0ed0d1003e5315de4575d45b769186712e9c7")
        credits=(SITE/"credits.html").read_text()
        self.assertIn("Illustrazione originale di Opera+ Atlas",credits)
        self.assertNotIn("mockup grafico approvato",credits)
        self.assertIn("'site/atlas-hero-mockup.webp'",(SITE.parent/".github/workflows/deploy-atlas.yml").read_text())

    @unittest.skipUnless(shutil.which("node"),"Node.js unavailable")
    def test_daily_selection_and_future_festival_dates(self):
        js=(SITE/"app.js").read_text()
        daily=js[js.index("function dailyDiscovery("):js.index("function renderDiscoveries()")]
        festival=js[js.index("function nextFestival("):js.index("async function renderFestivals()")]
        script=daily+festival+"""
const assert=require("node:assert/strict");
const choices=["a","b","c"];
assert.notEqual(dailyDiscovery(choices,"2026-11-29"),dailyDiscovery(choices,"2026-11-30"));
assert.equal(dailyDiscovery(choices,"2026-11-29"),dailyDiscovery(choices,"2026-11-29"));
assert.equal(dailyDiscovery([],"2026-11-29"),null);
const festivals=[{name:"Later",staging_ids:["l"]},{name:"Next",staging_ids:["n"]},{name:"Cancelled",staging_ids:["c"]}];
const e=(staging_id,local_date,status)=>({staging_id,local_date,status});
const performances=[e("l","2027-01-01","confirmed"),e("n","2026-12-01","announced"),e("n","2026-12-02","confirmed"),e("n","2026-12-02","confirmed"),e("n","2026-11-28","confirmed"),e("c","2026-11-29","cancelled"),e("c","2026-11-30","postponed")];
const result=nextFestival(festivals,performances,"2026-11-29");
assert.equal(result.festival.name,"Next");
assert.deepEqual(result.dates,["2026-12-01","2026-12-02"]);
assert.equal(nextFestival(festivals,performances,"2028-01-01"),null);
assert.ok(festivalDateRange(result.dates).includes("–"));
"""
        result=subprocess.run(["node","-e",script],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    @unittest.skipUnless(shutil.which("node"),"Node.js unavailable")
    def test_distinct_archival_works_not_fictional_primary_poster(self):
        result=subprocess.run(["node",str(SITE.parent/"tests/image_client_smoke.cjs")],
          capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+"\n"+result.stderr)
if __name__=="__main__":
    unittest.main()
