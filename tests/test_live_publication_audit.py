"""Public URL verification must require rendered content, not HTTP 200 alone."""
import unittest
from copy import deepcopy
from datetime import datetime, timezone
from scripts.audit_public_atlas import audit_needed, audit_scope_sha256, classify, targets


class LivePublicationAuditTests(unittest.TestCase):
    def test_live_audit_runs_after_successful_public_deploy(self):
        from scripts.publish_catalog_v2 import ROOT
        workflow=(ROOT/".github/workflows/audit-public-atlas.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_run:",workflow)
        self.assertIn("workflows: ['Publish Opera Atlas to opera.plus/atlas']",workflow)
        self.assertIn("types: [completed]",workflow)
        self.assertIn("github.event.workflow_run.conclusion == 'success'",workflow)
        self.assertIn("cancel-in-progress: false",workflow)
        self.assertIn("git add public/catalog/live-publication-health.json",workflow)
        self.assertIn("python -m scripts.push_live_publication_audit",workflow)

    def test_composite_only_and_performance_only_changes_require_public_audit(self):
        manifest = {"files": {key: {"sha256": key}
                              for key in ("works", "venues", "stagings", "performances")}}
        programs = {"programs": [{"id": "p1", "performances": [{"date": "2026-02-07"}]}]}
        scope = audit_scope_sha256(manifest, programs)
        now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
        audit = {"checked_at": now.isoformat(), "catalog_release_sha256": "stagings",
                 "audit_scope_sha256": scope, "total_checked": 5,
                 "totals": {"verified_live": 5}}
        self.assertFalse(audit_needed("workflow_run", audit, scope, 5, now))
        self.assertTrue(audit_needed("workflow_dispatch", audit, scope, 5, now))
        for key in manifest["files"]:
            changed = deepcopy(manifest)
            changed["files"][key]["sha256"] += "-new"
            self.assertTrue(audit_needed("workflow_run", audit,
                                         audit_scope_sha256(changed, programs), 5, now))
        changed = deepcopy(programs)
        changed["programs"][0]["performances"][0]["date"] = "2026-02-08"
        self.assertTrue(audit_needed("workflow_run", audit,
                                     audit_scope_sha256(manifest, changed), 5, now))
        changed["programs"].append({"id": "p2", "performances": [{"date": "2026-02-09"}]})
        self.assertTrue(audit_needed("workflow_run", audit,
                                     audit_scope_sha256(manifest, changed), 6, now))
        self.assertTrue(audit_needed("workflow_run", audit, scope, 6, now))
        legacy = dict(audit)
        legacy.pop("audit_scope_sha256")
        self.assertTrue(audit_needed("workflow_run", legacy, scope, 5, now))

    def test_composer_media_manifest_distinguishes_portraits_alternatives_and_invalid(self):
        from scripts.audit_public_atlas import composer_media_snapshot
        path = '/atlas/assets/images/media/' + 'a' * 64 + '.webp'
        manifest = {"schema_version": 1, "portraits": {
            "oa-c-000001": {"url": path, "path": path, "media_kind": "portrait"},
            "oa-c-000002": {"url": path, "path": path, "media_kind": "editorial_cover"},
            "oa-c-000003": {"url": "https://example.invalid/photo.jpg"},
            "oa-c-000004": {"url": path, "path": path, "media_kind": "documentary_photo"},
            "oa-c-000005": {"url": path, "path": path, "media_kind": "archival_document"},
        }}
        snapshot = composer_media_snapshot(manifest, "2026-12-28T20:58:00+00:00")
        self.assertEqual(snapshot["status"], "observed")
        self.assertEqual(snapshot["records"], {"oa-c-000001": "portrait", "oa-c-000002": "editorial_cover", "oa-c-000003": "invalid_association", "oa-c-000004": "documentary_photo", "oa-c-000005": "archival_document"})
        with self.assertRaises(ValueError):
            composer_media_snapshot({"schema_version": 1}, "2026-12-28")

    def test_static_shell_is_not_verified(self):
        self.assertEqual(classify(200, None, None, "", "La traviata", "Produzione"), "unverified")
        self.assertEqual(classify(200, "Scheda non disponibile", "Scheda", "", "La traviata", "Produzione"), "unverified")
        self.assertEqual(classify(200, "La traviata", "Produzione", "",
                                  "La traviata", "Produzione"), "verified_live")
        self.assertEqual(classify(200, "La traviata", "PRODUZIONE", "",
                                  "La traviata", "Produzione"), "verified_live")
        self.assertEqual(classify(200, "Aida", "Produzione", "",
                                  "La traviata", "Produzione"), "content_mismatch")
        self.assertEqual(classify(200, "La traviata", "Produzione",
                                  "Alcuni aggiornamenti non sono momentaneamente disponibili.",
                                  "La traviata", "Produzione"), "fallback_catalog")
        self.assertEqual(classify(404, None, None, "",
                                  "La traviata", "Produzione"), "missing_route")
        self.assertEqual(classify(403, None, None, "",
                                  "La traviata", "Produzione"), "unverified")
        self.assertEqual(classify(None, None, None, "",
                                  "La traviata", "Produzione", error="TimeoutError"), "unverified")

    def test_targets_include_solo_and_program_without_duplicate_dates(self):
        man = {"schema_version": 2}
        works = {"works": [{"id": "w1", "title": "Opera"}]}
        stagings = {"stagings": [{"id": "s1", "work_id": "w1",
                                 "venue_id": "v1", "url": "/town/theatre/opera/"}]}
        performances = {"performances": [{"staging_id": "s1"}, {"staging_id": "s1"}]}
        programs = {"programs": [{"id": "oa-p-abcd", "title": "Dittico",
                                 "performances": [{"id": "r1"}]}]}
        result = targets(man, works, {"venues": [{"id":"v1","name":"Teatro Regio","display_name":"Teatro Regio di Torino","city_slug":"torino","slug":"teatro-regio"}]}, stagings, performances, programs)
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0]["route"], "/programmi/oa-p-abcd/")
        self.assertEqual(result[1]["expected_recite"], 2)
        self.assertEqual(result[2]["title"], "Teatro Regio di Torino")

    def test_rewrite_covers_program_route(self):
        from scripts.publish_catalog_v2 import ROOT
        htaccess = (ROOT / "site/.htaccess").read_text(encoding="utf-8")
        self.assertIn("programmi/oa-p-[a-z0-9-]+", htaccess)


if __name__ == "__main__":
    unittest.main()
