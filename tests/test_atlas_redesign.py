"""Atlas redesign 2.0: public navigation, upcoming national inventory and responsive hero."""

import hashlib
import json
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
                self.assertNotIn(">Spettacoli</a>",menu,page)
                for label in ("Home","In scena","Opere","Teatri","Festival"):
                    self.assertIn(">"+label+"</a>",menu,page)

    def test_responsive_identity_preserves_logo_and_controls(self):
        css=(SITE/"styles.css").read_text()
        self.assertIn("--atlas-bordeaux:#400e19",css)
        self.assertIn(".atlas-home .atlas-home-hero",css)
        self.assertIn("grid-template-columns:repeat(5,minmax(0,1fr))",css)
        self.assertIn(".brand-lockup{display:inline-flex;align-items:center",css)
        self.assertIn(".brand-opera-logo,.brand-atlas-label{display:block;width:auto",css)

    def test_home_editorial_type_and_stable_results_heading(self):
        from scripts.deploy_atlas import FILES

        css=(SITE/"styles.css").read_text()
        html=(SITE/"index.html").read_text()
        js=(SITE/"app.js").read_text()
        self.assertIn('font-family:"Atlas P052";src:url("./p052-roman-20200910.otf")',css)
        self.assertIn('.atlas-search-copy h2{font:400',css)
        self.assertIn('.atlas-home #results-title,.atlas-home .section-heading h2{font:400',css)
        self.assertIn('.atlas-home .atlas-discovery-note h2{font:400',css)
        self.assertIn('.atlas-home #count{font-family:Inter,system-ui',css)
        self.assertIn('id="results-title">In scena vicino a te</h2>',html)
        self.assertIn('id="count" role="status" aria-live="polite"',html)
        self.assertNotIn('resultTitle.textContent',js)
        self.assertTrue({"p052-roman-20200910.otf","p052-license.txt"} <= FILES)
        self.assertEqual(hashlib.sha256((SITE/"p052-roman-20200910.otf").read_bytes()).hexdigest(),
                         "f054a7389d8d0e9f4c5f7b4c21feb7e2b14bec8004a1e92778a78d149524eea9")
        self.assertIn("AFFERO GENERAL PUBLIC LICENSE",(SITE/"p052-license.txt").read_text())

    @unittest.skipUnless(shutil.which("node"),"Node.js unavailable")
    def test_home_results_distinguish_works_from_performances(self):
        js=(SITE/"app.js").read_text()
        start=js.index("function addCatalogWorkKeys(")
        end=js.index("function renderFutureCatalogCounts(",start)
        program=js[start:end]+"""
const assert=require("node:assert/strict");
const urls=e=>({work:e.route});
const a={work_id:"a",staging_id:"first"};
const b={...a,staging_id:"second"};
const program={program_id:"pair",program_components:[{work_id:"a"},{work_id:"b"}]};
assert.equal(filteredResultsLabel([],urls),"0 opere in scena · 0 rappresentazioni");
assert.equal(filteredResultsLabel([a],urls),"1 opera in scena · 1 rappresentazione");
assert.equal(filteredResultsLabel([a,b],urls),"1 opera in scena · 2 rappresentazioni");
assert.equal(filteredResultsLabel([a,b,program,program],urls),"2 opere in scena · 4 rappresentazioni");
assert.equal(filteredResultsLabel([{route:"/opere/c"},{route:"/opere/c"}],urls),"1 opera in scena · 2 rappresentazioni");
"""
        result=subprocess.run(["node","-e",program],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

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

    def test_work_detail_editorial_layout_and_composer_identity(self):
        js=(SITE/"detail.js").read_text()
        css=(SITE/"styles.css").read_text()
        self.assertIn('copy.prepend(intro)',js)
        self.assertIn('body[data-atlas-detail="work"] .work-overview-figure{grid-column:1',css)
        self.assertIn('body[data-atlas-detail="work"] .work-overview-copy{grid-column:2',css)
        self.assertIn('e.type==="opera" && e.id===event.work_id',js)
        self.assertIn('e.composer_ids.includes(id)',js)
        self.assertIn('canonicalWorks.has(e.id)',js)
        self.assertIn('u.origin===window.location.origin',js)
        self.assertIn('u.pathname.startsWith(root+"assets/")',js)
        self.assertIn('if(section.childElementCount)',js)
        self.assertIn('detailFragment("produzioni-opera")',js)
        self.assertIn('window.location.pathname+window.location.search+"#"+id',js)
        self.assertIn('image.addEventListener("error",()=>figure.remove()',js)

    def test_composer_and_venue_profiles_preserve_canonical_relationships(self):
        js=(SITE/"detail.js").read_text()
        directory=(SITE/"directory.js").read_text()
        css=(SITE/"styles.css").read_text()
        self.assertIn('root+"compositori/"+encodeURIComponent(id)+"/"',js)
        self.assertIn('await renderComposerDetail(composerRoute[1],data,events)',js)
        self.assertIn('await renderComposerDetail(query.get("key")||"",data,events)',js)
        self.assertIn('e.type==="composer" && e.id===id',js)
        self.assertIn('e.composer_ids.includes(id)',js)
        self.assertIn('(e.program_work_ids||[]).some(w=>ids.has(w))',js)
        self.assertIn('src.origin===window.location.origin && src.pathname.startsWith(root+"assets/")',js)
        self.assertIn('stagingGroup(group,"composer")',js)
        self.assertIn('detailFragment("programma-teatro")',js)
        self.assertIn('detailFragment("date-produzione")',js)
        self.assertIn('map.cloneNode(true)',js)
        self.assertIn('location.replace(canonical.href)',directory)
        self.assertIn('for(const event of found.future)',directory)
        self.assertIn('intro.before(cover)',directory)
        self.assertIn('["announced","confirmed"].includes(e.status)',directory)
        self.assertIn('.atlas-composer-profile',css)
        self.assertIn('body[data-atlas-directory="festival-detail"]',css)

    @unittest.skipUnless(shutil.which("node"),"Node.js unavailable")
    def test_composer_index_fallback_and_validation(self):
        js=(SITE/"composer-client.js").read_text()
        program= """
const assert=require("node:assert/strict");
global.document={baseURI:"https://example.org/atlas/"};
global.window={};
const source="""+json.dumps(js)+""";
(async()=>{
  const valid={schema_version:1,entities:[{type:"composer",id:"oa-c-000001"}]};
  let requests=[];
  global.fetch=async url=>{
    requests.push(String(url));
    if(requests.length===1)return {ok:true,json:async()=>({schema_version:99,entities:[]})};
    if(requests.length===2)return {ok:true,json:async()=>valid};
    return {ok:true,json:async()=>({schema_version:1,slugs:{"oa-c-000001":"alberto-franchetti"},profiles:{}})};
  };
  eval(source);
  const index=await window.OperaAtlasComposers.load();
  assert.equal(index.entities[0].slug,"alberto-franchetti");
  assert.equal(window.OperaAtlasComposers.url(index.entities[0]),"/atlas/compositori/alberto-franchetti/");
  assert.equal(requests[0],"https://example.org/atlas/integrations/v1/entities.json");
  assert.equal(requests.length,4);
  assert.ok(requests[1].endsWith("/public/integrations/v1/entities.json"));
  assert.equal(await window.OperaAtlasComposers.load(),index);
  global.fetch=async()=>({ok:false});
  eval(source);
  await assert.rejects(window.OperaAtlasComposers.load(),/Composer index unavailable/);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        result=subprocess.run(["node","-e",program],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_directory_controls_and_daily_playbill(self):
        html=(SITE/"directory.html").read_text()
        js=(SITE/"directory.js").read_text()
        for field in ("directory-search","directory-facet","directory-sort","directory-view"):
            self.assertIn(f'id="{field}"',html)
        self.assertIn('facet.addEventListener("change",render)',js)
        self.assertIn('sort.addEventListener("change",render)',js)
        self.assertIn('grid.classList.toggle("atlas-directory-list",view==="list")',js)
        self.assertIn('!facet.value||x.facet===facet.value',js)
        self.assertIn('e.local_date<todayItaly()',js)
        self.assertIn('e.program_work_ids||[]',js)
        self.assertIn('document.getElementById("directory-toolbar").hidden=true',js)
        css=(SITE/"in-scena.css").read_text()
        self.assertIn('#in-scena .today-intro.hero',css)
        self.assertIn('background:var(--atlas-ruby)',css)
        self.assertIn('grid-template-columns:repeat(5,minmax(0,1fr))',css)
        day=(SITE/"in-scena.html").read_text()
        for field in ("day-input","today-query","today-region","today-city","today-time","today-quick-days"):
            self.assertIn(f'id="{field}"',day)

    def test_composer_static_routes_and_sitemap(self):
        import tempfile
        from scripts.atlas_seo import published_composers, composer_slugs, sitemap
        from scripts.prerender_atlas import generate
        catalog=ROOT/"public/catalog/v2"
        composers=published_composers(catalog)
        self.assertTrue(composers)
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            (out/"detail.html").write_text((SITE/"detail.html").read_text())
            (out/".htaccess").write_text((SITE/".htaccess").read_text())
            routes=generate(out,catalog)
            sitemap(out/"sitemap.xml",catalog)
            xml=(out/"sitemap.xml").read_text()
            for c in composers:
                route="compositori/"+composer_slugs()[c["id"]]+"/"
                self.assertIn(f"RewriteRule ^compositori/{c['id']}/?$ /atlas/{route} [R=301,L,NE]", (out/".htaccess").read_text())
                self.assertNotIn("https://opera.plus/atlas/compositori/"+c["id"]+"/",xml)
                self.assertIn(route+"index.html",routes)
                self.assertIn("https://opera.plus/atlas/"+route,xml)
                page=(out/route/"index.html").read_text()
                self.assertIn('id="atlas-prerender"',page)
                self.assertIn('rel="canonical" href="https://opera.plus/atlas/'+route+'"',page)

if __name__=="__main__":
    unittest.main()
