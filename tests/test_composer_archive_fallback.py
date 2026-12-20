import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import stage_composer_media as media


class ComposerArchiveFallbackTest(unittest.TestCase):
    def test_validated_atlas_archive_used_for_new_reviewed_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "data").mkdir()
            payload = b"reviewed asset"
            digest = hashlib.sha256(payload).hexdigest()
            relative = f"assets/images/media/{digest}.webp"
            (root / "data/composer-local-media.json").write_text(json.dumps({
                "portraits": {"oa-c-000082": {"url": "/atlas/" + relative}}
            }))
            archive = root / "atlas"
            (archive / relative).parent.mkdir(parents=True)
            (archive / relative).write_bytes(payload)
            destination = root / "output"
            destination.mkdir()
            with patch.object(media, "ROOT", root), patch.dict(os.environ, {"ATLAS_MEDIA_ARCHIVE": str(archive)}), \
                 patch.object(media, "stage_local_pergolesi"), patch.object(media, "stage_historical"), \
                 patch.object(media, "stage_institutional"), patch.object(media, "stage_piscitello_cover"), \
                 patch.object(media, "stage_damico_portrait"), patch.object(media, "REVIEWED_PROFILE_MEDIA", {}):
                media.stage(destination, root / "old")
                self.assertEqual((destination / relative).read_bytes(), payload)
                (archive / relative).write_bytes(b"corrupt")
                with self.assertRaisesRegex(ValueError, "checksum"):
                    media.stage(destination, root / "old")
