import json
import shutil
import tempfile
import unittest
from pathlib import Path
from scripts.finalize_atlas_release_media import rewrite_metadata, credit_list, finalize, DEFAULT


class FinalizeMediaTests(unittest.TestCase):
    def test_metadata_and_credits(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = "/atlas/assets/images/media/" + "a"*64 + ".webp"
            file = folder / path.removeprefix("/atlas/")
            file.parent.mkdir(parents=True)
            file.write_bytes(b"fixture")
            record = {"path": path, "alt": "Document <historic>", "source_url": "https://example.org/source", "license_url": "https://creativecommons.org/licenses/by/4.0/", "license": "CC BY 4.0", "credit": "Author", "modifications": "Resized"}
            registry = {"commons": {"Test file.jpg": record}, "external": {}}
            remote = "https://commons.wikimedia.org/wiki/Special:Redirect/file/Test_file.jpg?width=720"
            html = '<meta property="og:image" content="'+remote+'"><meta property="og:image:alt" content="Old"><meta name="twitter:image" content="'+remote+'">'
            updated = rewrite_metadata(html, registry, folder)
            self.assertEqual(updated.count("https://opera.plus"+path), 2)
            self.assertIn("Document &lt;historic&gt;", updated)
            self.assertNotIn(remote, updated)
            credits = credit_list(registry, {})
            self.assertIn("Immagine adattata", credits)
            self.assertIn("Author", credits)
            self.assertIn("https://example.org/source", credits)
            self.assertIn("CC BY 4.0", credits)
            self.assertIn("https://creativecommons.org/licenses/by/4.0/", credits)
            self.assertNotIn("Resized", credits)
            record["modifications"] = "Commons rendition; EXIF orientation applied; resized if needed and encoded as WebP; metadata removed."
            self.assertNotIn("EXIF", credit_list(registry, {}))
            record["modifications"] = "Original bytes preserved; no modification."
            self.assertNotIn("Immagine adattata", credit_list(registry, {}))
            file.unlink()
            self.assertEqual(rewrite_metadata(html, registry, folder).count(DEFAULT), 2)

    def test_release_preserves_theatre_orfeo_credit(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, value in {
                "media-local-resolutions.json": {"commons": {}, "external": {}},
                "composer-local-media.json": {"portraits": {}},
                "seo-routes.json": {"files": []},
                "composer-profiles.json": {"profiles": {}},
            }.items():
                (folder / name).write_text(json.dumps(value), encoding="utf-8")
            shutil.copyfile(Path(__file__).resolve().parents[1] / "site" / "credits.html", folder / "credits.html")
            finalize(folder)
            html = (folder / "credits.html").read_text(encoding="utf-8")
            self.assertEqual(html.count('id="orfeo-photo-credit"'), 1)
            self.assertIn('href="https://www.tarantoperafestival.it/">fotografia dell’interno pubblicata dal Taranto Opera Festival', html)
