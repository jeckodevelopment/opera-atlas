"""Build embedded PDF assets. Requires fonttools[woff] and Pillow.
Usage: python scripts/build_observatory_pdf_assets.py assets/observatory-pdf/manrope-variable.woff2 assets/observatory-pdf/opera-plus-dark.webp
The logo must be the transparent dark Opera+ brand mark.
"""
import base64
import io
import json
import sys
import zlib
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools import subset
from PIL import Image

def b64(data):
    return base64.b64encode(data).decode("ascii")

font_path, logo_path = sys.argv[1:]
fonts = {}
for weight in (400, 600, 700, 800):
    font = instantiateVariableFont(TTFont(font_path), {"wght": weight}, inplace=True)
    font.flavor = None
    opts = subset.Options()
    opts.name_IDs = ["*"]
    sub = subset.Subsetter(options=opts)
    sub.populate(unicodes=list(range(32, 256)) + list(range(0x2000, 0x2070)) + [0x20ac])
    sub.subset(font)
    name = f"Manrope-{weight}"
    for rec in font["name"].names:
        if rec.nameID == 6:
            rec.string = name.encode(rec.getEncoding())
    cmap = font.getBestCmap()
    units = font["head"].unitsPerEm
    scale = lambda v: round(v * 1000 / units)
    widths = []
    for code in range(32, 256):
        try:
            char = bytes([code]).decode("cp1252")
        except UnicodeDecodeError:
            char = " "
        glyph = cmap.get(ord(char), ".notdef")
        widths.append(scale(font["hmtx"].metrics[glyph][0]))
    head, hhea = font["head"], font["hhea"]
    data = io.BytesIO()
    font.save(data)
    fonts[str(weight)] = {"name": name, "data": b64(data.getvalue()), "widths": widths,
        "bbox": [scale(v) for v in (head.xMin, head.yMin, head.xMax, head.yMax)],
        "ascent": scale(hhea.ascent), "descent": scale(hhea.descent),
        "cap": scale(getattr(font["OS/2"], "sCapHeight", hhea.ascent))}
im = Image.open(logo_path).convert("RGBA")
# Trim transparent padding while preserving the original pixels.
im = im.crop(im.getbbox())
rgb = im.convert("RGB")
alpha = im.getchannel("A")
logo = {"width": im.width, "height": im.height,
        "rgb": b64(zlib.compress(rgb.tobytes(), 9)),
        "alpha": b64(zlib.compress(alpha.tobytes(), 9))}
assets = json.dumps({"fonts": fonts, "logo": logo}, separators=(",", ":"))
out = Path(__file__).resolve().parents[1] / "observatory/pdf-assets-manrope-v2.js"
out.write_text("(function(root){const assets=" + assets +
               ";if(typeof module==='object'&&module.exports)module.exports=assets;"
               "if(root)root.OperaPlusPdfAssets=assets;})(typeof window!=='undefined'?window:null);\n")
