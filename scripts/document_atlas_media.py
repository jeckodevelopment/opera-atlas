"""Recover only explicitly reviewed public-domain PDF title pages, not arbitrary PDFs."""
from __future__ import annotations
import hashlib
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.parse import quote, unquote, urlsplit

from scripts.stage_atlas_media import COMMONS, MAX_BYTES, commons_api, split_batch, image_metadata, read_remote, raster_extension, error_details, throttled, retry_delay
from scripts.refresh_composer_portraits import REVIEW_CATEGORIES, plain
from scripts.reviewed_historical_atlas_media import normalized_sha1

PINS = {
    "Piccinni - La buona figliuola - libretto, Rome 1760.pdf": {
        "directory":"9/9b", "minute":"2021-07-09T14:05", "sha1":"e1993007eaeb2ecb7f5781c7e83ebd06fa5449e4",
        "pages":60, "page":1, "author":"Niccolò Piccinni / Carlo Goldoni (Polisseno Fegejo)",
        "institution":"Biblioteca digitale di Bologna / Corago",
        "old":"Piccinni - La buona figliuola - title page of the libretto, Rome 1760.png",
    },
    "Vivaldi - La costanza trionfante - libretto, Venice 1716.pdf": {
        "directory":"0/07", "minute":"2021-07-06T20:57", "pages":62, "page":1,
        "author":"Antonio Vivaldi / Antonio Marchi", "institution":"Library of Congress, musschatz.19133",
        "old":"Vivaldi - La costanza trionfante - title page of the libretto, Venice 1716.png",
    },
}
PD_URL = "https://creativecommons.org/publicdomain/mark/1.0/"
EVIDENCE = "reviewed_pd_document_page"
NOTICE = "Page 1 rendered from the verified public-domain PDF; encoded as WebP."


def endpoints(name, pin):
    file = quote(name.replace(" ","_"))
    return ("https://commons.wikimedia.org/wiki/File:"+file,
            "https://upload.wikimedia.org/wikipedia/commons/"+pin["directory"]+"/"+file)


def exact_url(value, expected):
    return isinstance(value,str) and urlsplit(value).scheme=="https" and urlsplit(value).netloc==urlsplit(expected).netloc and not urlsplit(value).query and not urlsplit(value).fragment and unquote(urlsplit(value).path)==unquote(urlsplit(expected).path)


def checked_document(name, response):
    pin = PINS[name]
    source, url = endpoints(name,pin)
    info = image_metadata(response)
    page = next(iter(response.get("query",{}).get("pages",{}).values()),{})
    categories = {c.get("title") for c in page.get("categories",[])}
    metadata = info.get("extmetadata",{})
    field = lambda k: plain(metadata.get(k,{}).get("value",""))
    digest = normalized_sha1(info.get("sha1"))
    if (not exact_url(info.get("url"),url) or not exact_url(info.get("descriptionurl"),source)
            or info.get("mime")!="application/pdf" or info.get("pagecount")!=pin["pages"]
            or not str(info.get("timestamp","")).startswith(pin["minute"]+":")
            or not digest or (pin.get("sha1") and digest!=pin["sha1"])
            or not isinstance(info.get("size"),int) or not 0<info["size"]<=MAX_BYTES
            or field("License").casefold()!="pd" or field("Copyrighted").casefold()!="false"
            or field("LicenseShortName").casefold() not in {"public domain","public domain mark","pdm"}
            or field("Restrictions") or categories & REVIEW_CATEGORIES
            or "Category:PD-old-100-expired" not in categories):
        raise ValueError("document rights or identity changed")
    return digest, info["size"]


def render_page(payload, number):
    if not payload.startswith(b"%PDF-") or number!=1:
        raise ValueError("unsupported document or page")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        source = root/"source.pdf"
        source.write_bytes(payload)
        subprocess.run(["pdftoppm","-f",str(number),"-l",str(number),"-singlefile","-scale-to","1200","-png",str(source),str(root/"page")],
                       check=True,timeout=30,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        target = root/"page.png"
        if not target.is_file() or not 0<target.stat().st_size<=MAX_BYTES:
            raise ValueError("invalid rendered page")
        return target.read_bytes()


def document_provenance(name, record):
    pin = PINS.get(name)
    if not pin:
        return False
    source,url = endpoints(name,pin)
    return (exact_url(record.get("source_url"),source) and exact_url(record.get("original_url"),url)
            and record.get("license")=="Public Domain" and record.get("license_url")==PD_URL
            and record.get("author")==pin["author"] and record.get("credit")==pin["author"]+" — "+pin["institution"]+" — Wikimedia Commons — Public Domain"
            and record.get("rights_evidence")==EVIDENCE and record.get("document_page")==pin["page"]
            and bool(normalized_sha1(record.get("document_sha1")))
            and (not pin.get("sha1") or record.get("document_sha1")==pin["sha1"])
            and str(record.get("document_revision","")).startswith(pin["minute"]+":"))


def acquire_documents(cache, report, validator, *, api=commons_api, download=read_remote, render=render_page, now=None):
    now = int(time.time()) if now is None else now
    if report.get("pause_reason"):
        return
    titles = ["File:"+name for name in PINS]
    try:
        response = api(COMMONS,action="query",titles="|".join(titles),redirects=1,prop="imageinfo|categories",
                       cllimit="max",clcategories="|".join(sorted(REVIEW_CATEGORIES|{"Category:PD-old-100-expired"})),
                       iiprop="url|mime|size|sha1|timestamp|extmetadata")
        results = split_batch(response,titles)
    except (OSError,ValueError,RuntimeError,KeyError,TypeError) as exc:
        for name,pin in PINS.items():
            report["entries"][name] = {"status":"unavailable","origins":["review_candidate:"+pin["old"]],**error_details(exc,"document_api")}
        if throttled(exc):
            report["pause_reason"]="document_api_throttle"
            report["cooldown_until"]=now+retry_delay(exc,now)
        return
    for name,pin in PINS.items():
        origins=["review_candidate:"+pin["old"]]
        entry={"status":"rights_review","origins":origins}
        report["entries"][name]=entry
        try:
            response = results["File:"+name]
            digest,size=checked_document(name,response)
        except (ValueError,KeyError,TypeError) as exc:
            entry.update(reason=str(exc))
            continue
        try:
            source,url=endpoints(name,pin)
            data,_=download(url,{"upload.wikimedia.org"},MAX_BYTES,{"application/pdf"})
            if len(data)!=size or hashlib.sha1(data).hexdigest()!=digest:
                raise ValueError("PDF source digest mismatch")
            png=render(data,pin["page"])
            ext=raster_extension(png,"image/png")
            validator(png,ext)
            hashed=hashlib.sha256(png).hexdigest()
            target=cache/(hashed+".png")
            if target.is_symlink():
                raise ValueError("unsafe cache file")
            if not target.is_file() or target.read_bytes()!=png:
                target.write_bytes(png)
            entry.update(status="staged",checked_at=now,source_url=source,original_url=url,
                         author=pin["author"],license="Public Domain",license_url=PD_URL,
                         credit=pin["author"]+" — "+pin["institution"]+" — Wikimedia Commons — Public Domain",
                         sha256=hashed,extension=ext,rights_evidence=EVIDENCE,
                         document_sha1=digest,document_page=pin["page"],document_revision=image_metadata(response)["timestamp"])
        except (OSError,ValueError,RuntimeError,Warning,subprocess.SubprocessError) as exc:
            entry.update(status="unavailable",**error_details(exc,"document_render"))
            if throttled(exc):
                report["pause_reason"]="document_download_throttle"
                report["cooldown_until"]=now+retry_delay(exc,now)
                break
