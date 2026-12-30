"""Contract tests for the editorial-first Atlas governance dashboard."""
import unittest
from pathlib import Path
from html.parser import HTMLParser

PAGE = Path(__file__).resolve().parents[1] / "diagnostics/index.html"

class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.tabs = []
        self.buttons = []

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        if "id" in props:
            self.ids.add(props["id"])
        if props.get("data-tab"):
            self.tabs.append(props["data-tab"])
        if props.get("data-goto"):
            self.buttons.append(props["data-goto"])

class DiagnosticsLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = PAGE.read_text(encoding="utf-8")
        cls.dom = Markup()
        cls.dom.feed(cls.source)

    def test_six_focus_areas_are_navigable(self):
        expected = {"overview", "venues", "catalog", "activity", "media", "tech"}
        self.assertEqual(set(self.dom.tabs), expected)
        self.assertTrue({"view-" + x for x in expected}.issubset(self.dom.ids))
        self.assertTrue(set(self.dom.buttons).issubset(expected))
        self.assertIn('aria-selected="true"', self.source)
        self.assertIn("function tab(name)", self.source)

    def test_sources_are_canonical_and_separately_validated(self):
        for feed in (
            "source-automation.json", "recite-coverage.json",
            "catalogation-diagnostics.json", "candidate-publication-evidence.json",
            "live-publication-health.json", "pipeline-operations-health.json",
        ):
            self.assertIn(feed, self.source)
        self.assertIn("Promise.allSettled", self.source)
        self.assertIn("Caricamento incompleto", self.source)
        self.assertIn("catalog_release_sha256", self.source)

    def test_editorial_and_technical_states_are_not_conflated(self):
        for label in (
            "Candidate in revisione", "Recite individuate non ancora pubblicate",
            "Workflow che richiedono attenzione", "Copertura assoluta della stagione",
            "non certifica la completezza", "Escluse non pertinenti",
        ):
            self.assertIn(label, self.source)
        self.assertIn('type:"editorial"', self.source)
        self.assertIn('type:"technical"', self.source)
        self.assertIn('type:"publication"', self.source)

    def test_verified_alternative_does_not_claim_direct_official_access(self):
        import subprocess
        script = self.source[self.source.index("function verifiedAlternative(v)"):self.source.index("function venueFailures(v)")]
        assertions = r"""
const assert=require('node:assert/strict');
const programmeAwaiting=()=>false;
const v={status:'operational',sources:[{type:'season_index',requires_technical_attention:true},{type:'secondary_cross_source_canonical',recent_success:true,last_status:'published_verified'}]};
assert.equal(venueCause(v),'Fonte alternativa verificata; accesso diretto al sito ufficiale non verificato');
assert.equal(verifiedAlternative({...v,sources:[v.sources[0]]}),undefined);
"""
        subprocess.run(["node", "-e", script + assertions], check=True)
        self.assertIn("recite verificate nel catalogo", self.source)

    def test_venue_details_and_filters_exist(self):
        for item in ("venue-search", "venue-filter", "venue-rows", "catalog-venues", "activity-list", "workflow-rows"):
            self.assertIn(item, self.dom.ids)
        self.assertIn('aria-expanded', self.source)
        self.assertIn("last_attempt_at", self.source)
        self.assertIn("failure_reason", self.source)

    def test_null_city_and_venue_labels_are_safe_for_sorting(self):
        # Directory and recite records may legitimately omit these labels.
        self.assertIn('String(a.city??"").localeCompare(String(b.city??""),"it")', self.source)
        self.assertIn('String(a.venue??"").localeCompare(String(b.venue??""),"it")', self.source)
        self.assertNotIn('a.city.localeCompare(b.city', self.source)

    def test_venue_inventory_distinguishes_missing_registry_from_absent_connector(self):
        self.assertIn('"torino|teatro regio":"torino|teatro regio di torino"', self.source)
        self.assertIn('"savona|teatro chiabrera":"savona|teatro gabriello chiabrera"', self.source)
        self.assertIn("canonicalVenueKey", self.source)
        self.assertIn('status:"not_in_inventory"', self.source)
        self.assertIn('if(v.status==="not_in_inventory")return "Fuori inventario"', self.source)
        self.assertIn('if(v.status==="not_automated")return "Senza connettore"', self.source)
        self.assertIn("Sedi pubblicate assenti dall’inventario tecnico", self.source)

    def test_unknown_city_observations_are_not_fake_venues(self):
        self.assertIn('if(!x.city||!x.venue)continue;', self.source)
        self.assertIn('Date con sede da identificare', self.source)
        self.assertIn('Non sono recite mancanti accertate', self.source)

    def test_unassigned_dates_excluded_from_publication_gap(self):
        import shutil, subprocess
        if not shutil.which("node"):
            self.skipTest("Node not installed")
        script=self.source[self.source.index("function reciteCoverage("):self.source.index("function renderQuality()")]
        subprocess.run(["node","-e", "const num=x=>Number(x)||0; const nf=x=>String(x);"+script+"""
const assert=require('node:assert/strict');
assert.deepEqual(reciteCoverage([{city:'Verona',venue:'Filarmonico',found:5,published:4,missing:1},{city:null,venue:'Unknown',found:30,published:0,missing:30}]),{found:5,published:4,missing:1,unassigned:30});
"""],check=True)

    def test_three_layers_are_independent_and_auditable(self):
        for label in (
            "Tre livelli di verifica", "1 · Fonti configurate",
            "2 · Catalogazione", "3 · Pubblicazione sul sito",
            "function auditSummary()", "catalog_release_sha256",
            "Snapshot precedente o non confrontabile",
            "Non sono conteggi di opere distinte.",
            "il campione non certifica la completezza",
        ):
            self.assertIn(label, self.source)
        self.assertIn("Number.isInteger(total)", self.source)
        self.assertIn("Number.isInteger(verified)", self.source)
        self.assertIn("audit.same", self.source)

    def test_live_audit_uses_canonical_manifest_not_editorial_linkage_feed(self):
        self.assertIn('manifest:"public/catalog/v2/manifest.json"', self.source)
        self.assertIn('const currentSha=data.manifest?.files?.stagings?.sha256;',self.source)
        self.assertIn('audit.catalog_release_sha256===currentSha',self.source)
        self.assertIn('catalog.catalog_release_sha256===currentSha',self.source)
        self.assertIn("Evidenze editoriali da aggiornare", self.source)
        self.assertIn("total>0",self.source)
        self.assertNotIn('audit.catalog_release_sha256===catalog.catalog_release_sha256',self.source)

    def test_local_media_diagnostics_distinguish_archive_from_live_site(self):
        self.assertIn("media-health", self.dom.ids)
        self.assertIn("function renderMediaHealth()", self.source)
        self.assertIn("verified_archive_not_live_deployment", self.source)
        self.assertIn("pending_rights", self.source)
        self.assertIn("non immagini uniche né prova di pubblicazione online", self.source)
        self.assertIn("Non equivalgono a immagini mancanti sul sito", self.source)

    def test_composer_coverage_uses_public_association_snapshot_not_reusable_portrait_registry(self):
        self.assertIn('public/catalog/composer-media-publication.json', self.source)
        self.assertIn('Compositori con immagine', self.source)
        self.assertIn('public_composer_manifest_associations', self.source)
        for label in ('Fotografie documentarie', 'Documenti storici', 'Copertine editoriali'):
            self.assertIn(label, self.source)
        self.assertNotIn('read("data/composer-portraits.json")', self.source)
        self.assertIn('snapshot.status!=="observed"', self.source)

    def test_workflow_live_status_and_log_reference_the_same_run(self):
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest("Node not installed")
        script = self.source[self.source.index("const WORKFLOW_FILES="):self.source.index("async function refreshWorkflowRuns(")]
        assertions = r"""
const assert=require('node:assert/strict');
const base='https://github.com/jeckodevelopment/opera-atlas/actions/runs/';
const checked='2026-12-28T21:00:00Z';
const row={last_conclusion:'cancelled',last_run_url:base+'42',last_success_at:'2026-12-28T17:44:00Z',status:'attention'};
const done={html_url:base+'42',status:'completed',conclusion:'success',updated_at:'2026-12-28T17:54:58Z'};
const live=observedWorkflow(row,[done],checked);
assert.equal(live.last_run_status,'completed');assert.equal(live.last_run_conclusion,'success');assert.equal(live.last_run_url,done.html_url);assert.equal(live.status,'ok');assert.equal(live.last_success_at,done.updated_at);
const running=observedWorkflow(row,[{...done,status:'in_progress',conclusion:null}],checked);
assert.equal(running.status,'running');assert.equal(running.last_run_conclusion,null);assert.equal(workflowResultLabel(running),'In corso');
const old=snapshotWorkflow(row,'2026-12-28T17:51:36Z');assert.equal(old.last_run_url,null);assert.equal(old.last_run_conclusion,null);assert.equal(old.status,'unknown');
assert.throws(()=>observedWorkflow(row,[{...done,html_url:'https://example.invalid/'}],checked));
"""
        subprocess.run(["node", "-e", script + assertions], check=True)
        self.assertIn('credentials:"omit"', self.source)
        self.assertIn('Conteggi delle 24 ore dal riepilogo', self.source)

    def test_operational_home_and_drilldown_are_separate(self):
        for element_id in ("overview-metrics", "overview-attention", "coverage-overview",
                           "quality-metrics", "venue-chips", "venue-count", "activity-badge",
                           "snapshot-warning", "portrait-coverage", "media-health"):
            self.assertIn(element_id, self.dom.ids)
        self.assertIn("Situazione operativa", self.source)
        self.assertIn("Priorità di oggi", self.source)
        self.assertIn('source_attention==="awaiting_official_programme"', self.source)
        self.assertIn('["persistent","transient"].includes(v.outage_state)', self.source)
        self.assertIn("sources.map(s=>s.source_key).sort().join", self.source)
        self.assertIn("I programmi non ancora pubblicati non sono errori", self.source)

    def test_feed_failures_do_not_present_stale_values_as_current(self):
        self.assertIn("Ultimi dati caricati ancora visibili", self.source)
        self.assertIn("aggiornamento non è riuscito", self.source)
        self.assertIn("verifiche da aggiornare", self.source)

    def test_no_false_global_completion_percentage(self):
        self.assertIn("non garantisce", self.source)
        self.assertIn("Non misurato", self.source)
        self.assertIn("Non equivale", self.source)
        self.assertNotIn("100% copertura nazionale", self.source)

if __name__ == "__main__":
    unittest.main()
