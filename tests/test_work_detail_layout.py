"""Privacy contact and the approved work/theatre detail layout."""
import unittest
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

SITE=Path(__file__).resolve().parents[1]/"site"

class DetailPolishTests(unittest.TestCase):
    def test_privacy_contact_without_street_address(self):
        privacy=(SITE/"privacy.html").read_text(encoding="utf-8")
        self.assertIn("Associazione Opera+",privacy)
        self.assertIn("97925160018",privacy)
        self.assertIn("operaplus@pec.it",privacy)
        self.assertIn("mailto:info@opera.plus",privacy)
        self.assertNotIn("via Federico Patetta",privacy)
        self.assertNotIn("10155",privacy)

    def test_work_overview_uses_vertical_poster_and_side_by_side_intro(self):
        js=(SITE/"detail.js").read_text(encoding="utf-8")
        css=(SITE/"styles.css").read_text(encoding="utf-8")
        self.assertIn('function arrangeWorkOverview(event)',js)
        self.assertIn('layout.append(copy,figure)',js)
        self.assertIn('if(selected.kind==="work")arrangeWorkOverview(first)',js)
        self.assertIn('poster.className="work-cover-image"',js)
        self.assertIn('.work-overview{display:grid;grid-template-columns:',css)
        self.assertIn('.work-cover-image{display:block;',css)
        self.assertIn('object-fit:contain',css)
        self.assertIn('.work-overview{grid-template-columns:minmax(0,1fr)',css)

    def test_production_and_touring_posters_are_portrait_uncropped(self):
        js=(SITE/"detail.js").read_text(encoding="utf-8")
        css=(SITE/"styles.css").read_text(encoding="utf-8")
        self.assertIn('selected.kind==="staging" || selected.kind==="group"',js)
        self.assertIn('poster.className="production-cover-image"',js)
        self.assertIn('content.classList.add("production-detail")',js)
        self.assertIn('.production-cover-image{display:block;',css)
        self.assertIn('aspect-ratio:3/4;object-fit:contain;',css)
        self.assertIn('.production-cover-figure{float:none;',css)
        self.assertIn('if(selected.kind==="work")arrangeWorkOverview(first)',js)
        self.assertIn('results.append(dateSelector(future))',js)

    def test_theatre_calendar_action_bottom_with_separator(self):
        js=(SITE/"detail.js").read_text(encoding="utf-8")
        css=(SITE/"styles.css").read_text(encoding="utf-8")
        self.assertIn('section.append(dateSelector(events))',js)
        self.assertIn('link("Scopri la produzione"',js)
        self.assertIn('.detail-related .theatre-production{display:flex;flex-direction:column;',css)
        self.assertIn('.detail-related .theatre-production .date-picker-section{display:flex;flex-direction:column;flex:0 0 auto}',css)
        self.assertIn('align-self:stretch;min-height:0;height:auto;',css)
        self.assertNotIn('align-self:stretch;min-height:100%;height:100%',css)
        self.assertIn('.detail-related .theatre-production .selected-replica{margin-top:10px}',css)
        self.assertIn('.detail-related .theatre-production > .detail-link{display:inline-flex;',css)
        self.assertIn('border-top:1px solid #dfd9cd;margin-top:auto;',css)
        self.assertIn('.detail-related .theatre-production .mini-calendar{min-height:68px',css)

    def test_public_captions_do_not_render_raw_media_modifications(self):
        js=(SITE/"detail.js").read_text(encoding="utf-8")
        for name in ("imageInfo", "portrait", "info", "verifiedImage", "fallback"):
            self.assertIn(f"appendImageModificationNotice(caption,{name})",js)
        self.assertNotRegex(js,r"caption\.append\([^\n]*\.modifications")

    @unittest.skipUnless(shutil.which("node"),"Node.js not installed")
    def test_public_media_modification_notice(self):
        script=r"""
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const js=fs.readFileSync(process.argv[1],"utf8");
const start=js.indexOf("function publicImageModificationNotice(");
const end=js.indexOf("function normalize(",start);
assert.ok(start>=0 && end>start);
const notice=vm.runInNewContext(js.slice(start,end)+";publicImageModificationNotice");
const modifications="Commons rendition; EXIF orientation applied; resized if needed and encoded as WebP; metadata removed.";
for(const license of ["Public Domain","CC0","Public Domain Mark","Institutional photograph",""]) {
    assert.equal(notice({license,modifications}),"");
}
for(const license of ["CC-BY-4.0","CC-BY-SA-3.0","CC BY 4.0","CC BY-NC-SA 4.0"]) {
    assert.equal(notice({license,modifications}),"Immagine adattata");
}
assert.equal(notice({license:"CC-BY-4.0",modifications:"Original bytes preserved; no modification."}),"");
assert.equal(notice({license:"CC-BY-4.0",modifications:""}),"");
assert.equal(notice(null),"");
"""
        r=subprocess.run(["node","-e",script,str(SITE/"detail.js")],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stderr)

    @unittest.skipUnless(shutil.which("node"),"Node.js not installed")
    def test_detail_js_syntax(self):
        r=subprocess.run(["node","--check",str(SITE/"detail.js")],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stderr)

if __name__=="__main__":
    unittest.main()
