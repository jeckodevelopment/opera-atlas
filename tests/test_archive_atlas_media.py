import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from scripts.archive_atlas_media import promote

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipUnless(Image is not None, "Pillow required")
class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.archive = self.root/"archive"
        self.now = 1800000000

    def bundle(self, name, records, statuses):
        root = self.root/name
        assets = root/"assets/images/media"
        assets.mkdir(parents=True)
        entries = {}
        reviews = {}
        for key, color in records.items():
            buffer = io.BytesIO()
            Image.new("RGB",(16,16),color).save(buffer,"WEBP")
            data = buffer.getvalue()
            digest = hashlib.sha256(data).hexdigest()
            (assets/(digest+".webp")).write_bytes(data)
            record = {"path":"/atlas/assets/images/media/"+digest+".webp","sha256":digest,
                      "bytes":len(data),"width":16,"height":16,"original_sha256":digest,
                      "author":"A","credit":"A","license":"CC-BY-4.0",
                      "license_url":"https://creativecommons.org/licenses/by/4.0/",
                      "source_url":"https://commons.wikimedia.org/wiki/File:A.jpg",
                      "original_url":"https://upload.wikimedia.org/A.jpg","modifications":"WebP"}
            entries[key] = record
            reviews[key] = {**record,"sha256":digest,"status":"staged","checked_at":self.now}
        for key,status in statuses.items():
            reviews[key] = {"status":status}
        (root/"media-manifest.json").write_text(json.dumps({"schema_version":1,"entries":entries}))
        (root/"rights-review.json").write_text(json.dumps({"entries":reviews}))
        return root

    def test_partial_retained_explicit_rejection_removed(self):
        first = self.bundle("first",{"A":"red","B":"blue"}, {})
        self.assertEqual(promote(first,self.archive,now=self.now)["ready"],2)
        second = self.bundle("second",{"A":"red"},{"B":"unavailable"})
        result = promote(second,self.archive,now=self.now+1)
        self.assertEqual(result["retained"],["B"])
        third = self.bundle("third",{"A":"red"},{"B":"rights_review"})
        result = promote(third,self.archive,now=self.now+2)
        self.assertEqual(result["withdrawn"],["B"])
        self.assertEqual(result["removed_assets"],1)

    def test_bad_bytes_leave_manifest_unchanged(self):
        first = self.bundle("first",{"A":"red"}, {})
        promote(first,self.archive,now=self.now)
        before = (self.archive/"media-manifest.json").read_bytes()
        second = self.bundle("second",{"A":"blue"}, {})
        next((second/"assets/images/media").glob("*.webp")).write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            promote(second,self.archive,now=self.now)
        self.assertEqual((self.archive/"media-manifest.json").read_bytes(),before)
