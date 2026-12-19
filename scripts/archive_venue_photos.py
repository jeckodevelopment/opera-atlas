"""Download the explicitly reviewed venue photos and encode them for Atlas."""
import json
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote
from urllib.error import URLError
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]

def main():
    rows = json.loads((ROOT / "data/venue-photo-sources.json").read_text())
    target = ROOT / "site/assets/images/venues"
    target.mkdir(parents=True, exist_ok=True)
    for row in rows:
        urls = [row["source"]]
        if "teatrorosminirovereto.it" in row["source"]:
            urls += [row["source"].replace("www.", ""), "https://wsrv.nl/?url=" + quote(row["source"], safe="")]
        for url in urls:
            try:
                req = Request(url, headers={"User-Agent": "Mozilla/5.0 OperaAtlas/1.0"})
                with urlopen(req, timeout=20) as response:
                    data = response.read(25_000_001)
                break
            except (URLError, TimeoutError, OSError) as exc:
                print(row["id"], "source unavailable:", exc, flush=True)
        else:
            raise RuntimeError("All sources unavailable: " + row["id"])
        if len(data) > 25_000_000:
            raise ValueError("Photo exceeds size limit: " + row["id"])
        with Image.open(BytesIO(data)) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
            image.thumbnail((1400, 1400), Image.Resampling.LANCZOS)
            image.save(target / (row["id"] + ".webp"), "WEBP", quality=82, method=6)
        print(row["id"], (target / (row["id"] + ".webp")).stat().st_size)

if __name__ == "__main__":
    main()
