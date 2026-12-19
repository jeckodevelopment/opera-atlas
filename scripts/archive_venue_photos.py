"""Download the explicitly reviewed venue photos and encode them for Atlas."""
import json
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]

def main():
    rows = json.loads((ROOT / "data/venue-photo-sources.json").read_text())
    target = ROOT / "site/assets/images/venues"
    target.mkdir(parents=True, exist_ok=True)
    for row in rows:
        req = Request(row["source"], headers={"User-Agent": "OperaAtlas/1.0 (venue photo archival; opera.plus)"})
        with urlopen(req, timeout=90) as response:
            data = response.read(25_000_001)
        if len(data) > 25_000_000:
            raise ValueError("Photo exceeds size limit: " + row["id"])
        with Image.open(BytesIO(data)) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
            image.thumbnail((1400, 1400), Image.Resampling.LANCZOS)
            image.save(target / (row["id"] + ".webp"), "WEBP", quality=82, method=6)
        print(row["id"], (target / (row["id"] + ".webp")).stat().st_size)

if __name__ == "__main__":
    main()
