import json
import tempfile
import unittest
from pathlib import Path
from scripts.merge_verified_composer_media import merge
from scripts.local_joomla_index import build

ROOT = Path(__file__).resolve().parents[1]


class MediaLifecycleTests(unittest.TestCase):
    def test_new_verified_composer_and_local_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = "/atlas/assets/images/media/" + "a" * 64 + ".webp"
            file = folder / path.removeprefix("/atlas/")
            file.parent.mkdir(parents=True)
            file.write_bytes(b"fixture")
            image = {"url": "https://upload.wikimedia.org/portrait.jpg",
                     "source_url": "https://commons.wikimedia.org/wiki/File:Portrait.jpg",
                     "alt": "Portrait", "media_kind": "portrait"}
            record = {"path": path, "license": "CC-BY-4.0", "credit": "Author",
                      "author": "Author", "source_url": image["source_url"],
                      "license_url": "https://creativecommons.org/licenses/by/4.0/"}
            registry = {"commons": {"Portrait.jpg": record}, "external": {}}
            (folder / "media-local-resolutions.json").write_text(json.dumps(registry))
            original = {"url": "/atlas/reviewed.webp"}
            initial = {"schema_version": 1, "portraits": {"oa-c-000002": original}}
            (folder / "composer-local-media.json").write_text(json.dumps(initial))
            index = {"schema_version": 1, "entities": [
                {"type": "composer", "id": "oa-c-000001", "image": image},
                {"type": "composer", "id": "oa-c-000002", "image": image},
                {"type": "composer", "id": "oa-c-000003", "image": {**image, "media_kind": "archival_document"}},
                {"type": "opera", "id": "oa-w-000001", "image": None}]}
            result = merge(folder, index)["portraits"]
            self.assertEqual(result["oa-c-000001"]["url"], path)
            self.assertEqual(result["oa-c-000001"]["credit"], "Author")
            self.assertEqual(result["oa-c-000002"], original)
            self.assertNotIn("oa-c-000003", result)
            build(folder, index)
            items = json.loads((folder / "entities-local.json").read_text())["entities"]
            self.assertEqual(items[0]["image"]["url"], "https://opera.plus" + path)
            self.assertIsNone(items[-1]["image"])
            # Missing bytes must never result in an external browser fallback.
            file.unlink()
            (folder / "composer-local-media.json").write_text(json.dumps(initial))
            self.assertNotIn("oa-c-000001", merge(folder, index)["portraits"])
            build(folder, index)
            self.assertIsNone(json.loads((folder / "entities-local.json").read_text())["entities"][0]["image"])

    def test_workflow_chain_is_acyclic_and_checks_success(self):
        def read(name):
            return (ROOT / ".github/workflows" / name).read_text()
        index = read("publish-integration-index.yml")
        prepare = read("prepare-atlas-media.yml")
        deploy = read("deploy-atlas.yml")
        self.assertIn("Publish cached verified Opera Atlas recite", index)
        self.assertIn('workflows: ["Publish cached verified Opera Atlas recite", "Refresh public Opera Atlas catalog", "Refresh Atlas work artwork", "Refresh composer portraits"]', prepare)
        self.assertIn("ref: ${{ github.event_name == 'pull_request' && github.sha || 'main' }}", prepare)
        self.assertIn("revision: ${{ steps.snapshot.outputs.sha }}", prepare)
        self.assertIn('echo "sha=$(git rev-parse HEAD)" >> "$GITHUB_OUTPUT"', prepare)
        self.assertIn("ref: ${{ needs.prepare.outputs.revision }}", prepare)
        self.assertIn('workflows: ["Prepare Atlas media library"]', deploy)
        # Index export is an independent output, not a second media/deploy
        # trigger. Direct UI/composer input changes still publish the site.
        self.assertNotIn('"Publish Atlas integration index"',prepare)
        self.assertNotIn('"Publish Atlas integration index"',deploy)
        self.assertIn("'data/composer-registry.json'",deploy)
        self.assertIn("'data/composer-source-references.json'",deploy)
        for workflow in (index, prepare, deploy):
            self.assertIn("github.event.workflow_run.conclusion == 'success'", workflow)
        self.assertIn('python -m scripts.publish_integration_index --revision', deploy)
        self.assertNotIn("workflow_run:", read("refresh-catalog.yml").split("jobs:")[0])
