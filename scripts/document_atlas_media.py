"""Recover only explicitly reviewed public-domain PDF title pages, not arbitrary PDFs."""
from __future__ import annotations
import hashlib
from pathlib import Path
import subprocess
import re
import tempfile
import time
from urllib.parse import quote, unquote, urlsplit, parse_qsl

from scripts.stage_atlas_media import COMMONS, MAX_BYTES, commons_api, split_batch, image_metadata, read_remote, raster_extension, error_details, throttled, retry_delay
from scripts.refresh_composer_portraits import REVIEW_CATEGORIES, PD_MARK_CATEGORY, plain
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
    "Francesco Provenzale - La bisalba, ò vero, Offendere chi piu s'ama - dramma in musica - libretto (IA labisalbaoveroof20unse).pdf": {
        "directory": "c/c5",
        "minute": "2020-10-27T03:21",
        "sha1": "23882879db263ee157fd88e9b227b4282b74ea29",
        "reviewed_author_category": "Category:Files with no machine-readable author",
        "pages": 86,
        "page": 3,
        "author": "Lodovico Cavallo (stampatore)",
        "institution": "UNC Italian Opera Libretto Collection / Internet Archive",
        "old": "https://thumb.wikimedia.org/wikipedia/commons/thumb/c/c5/Francesco_Provenzale_-_La_bisalba%2C_%C3%B2_vero%2C_Offendere_chi_piu_s%27ama_-_dramma_in_musica_-_libretto_%28IA_labisalbaoveroof20unse%29.pdf/page3-330px-Francesco_Provenzale_-_La_bisalba%2C_%C3%B2_vero%2C_Offendere_chi_piu_s%27ama_-_dramma_in_musica_-_libretto_%28IA_labisalbaoveroof20unse%29.pdf.jpg",
        "category": "Category:PD US expired",
        "basis": "Printed in Naples in 1667, centuries beyond Italian term; Commons PD US expired; UNC digitization, exact upload revision."
    },
}
PD_URL = "https://creativecommons.org/publicdomain/mark/1.0/"
EVIDENCE = "reviewed_pd_document_page"
NOTICE = "Page 1 rendered from the verified public-domain PDF; encoded as WebP."


def document_notice(page):
    return f"Page {page} rendered from the verified public-domain PDF; encoded as WebP."


def endpoints(name, pin):
    file = quote(name.replace(" ","_"))
    return ("https://commons.wikimedia.org/wiki/File:"+file,
            "https://upload.wikimedia.org/wikipedia/commons/"+pin["directory"]+"/"+file)


# Only the three analytics parameter names observed in run 46262624356.
# Values may vary; they are never used to identify a file or transmitted.
# The network request always uses the clean, pinned URL from endpoints().
TRACKING = {"utm_campaign", "utm_content", "utm_source"}


def exact_url(value, expected, *, allow_tracking=False):
    if not isinstance(value, str):
        return False
    try:
        actual, pin = urlsplit(value), urlsplit(expected)
        if (actual.scheme != "https" or actual.netloc != pin.netloc or actual.fragment
                or unquote(actual.path) != unquote(pin.path)):
            return False
        if not actual.query:
            return True
        if not allow_tracking or actual.netloc != "upload.wikimedia.org":
            return False
        if len(actual.query) > 1024:
            return False
        pairs = parse_qsl(actual.query, keep_blank_values=True, strict_parsing=True, max_num_fields=3)
        return (len(pairs) == len(TRACKING) and {key for key, _ in pairs} == TRACKING
                and all(len(value) <= 256 and not any(ord(c) < 32 or ord(c) == 127 for c in value)
                        for _, value in pairs))
    except ValueError:
        return False


def url_diagnostic(value, expected):
    # Record only public host/path and parameter names, never unknown query values.
    if not isinstance(value, str):
        return {"present": False}
    try:
        parsed = urlsplit(value)
        return {"present": True, "scheme": parsed.scheme, "host": parsed.hostname,
                "path": parsed.path[:600], "query_keys": sorted({x.split("=",1)[0][:80] for x in parsed.query.split("&") if x}),
                "fragment_present": bool(parsed.fragment),
                "canonical_match": exact_url(value, expected, allow_tracking=True)}
    except ValueError:
        return {"present": True, "invalid": True}


def checked_document(name, response):
    pin = PINS[name]
    source, url = endpoints(name,pin)
    info = image_metadata(response)
    page = next(iter(response.get("query",{}).get("pages",{}).values()),{})
    categories = {c.get("title") for c in page.get("categories",[])}
    metadata = info.get("extmetadata",{})
    field = lambda k: plain(metadata.get(k,{}).get("value",""))
    digest = normalized_sha1(info.get("sha1"))
    # API pagecount is optional; validate the actual PDF locally before rendering.
    # Both reviewed Commons pages explicitly show PD-old-100-expired and CC-PD-Mark.
    # A missing optional field must not be confused with a conflicting rights claim.
    # The 1667 Provenzale scan has no machine-readable author (Commons oldid 1259820338).
    # Only the exact independently reviewed checksum can use the manually attributed printer.
    blocked = categories & REVIEW_CATEGORIES
    if pin.get("reviewed_author_category") and pin.get("sha1") == digest:
        blocked.discard(pin["reviewed_author_category"])
    checks = {
        "original_url": exact_url(info.get("url"),url,allow_tracking=True),
        "source_url": exact_url(info.get("descriptionurl"),source),
        "mime": info.get("mime") == "application/pdf",
        "api_pagecount": "pagecount" not in info or info["pagecount"] == pin["pages"],
        "revision": str(info.get("timestamp","")).startswith(pin["minute"]+":"),
        "source_sha1": bool(digest) and (not pin.get("sha1") or digest == pin["sha1"]),
        "size": isinstance(info.get("size"),int) and 0 < info["size"] <= MAX_BYTES,
        "license_code": field("License").casefold() == "pd",
        "copyrighted": field("Copyrighted").casefold() == "false",
        "license_short_name": field("LicenseShortName").casefold() in {"public domain","public domain mark","pdm"},
        "license_url": field("LicenseUrl").rstrip("/") in {"", PD_URL.rstrip("/")},
        "restrictions": not field("Restrictions") and not blocked,
        "pd_category": bool(categories & ({"Category:PD-old-100-expired", PD_MARK_CATEGORY} | ({pin["category"]} if pin.get("category") else set()))),
    }
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise ValueError("document check failed: " + ", ".join(failed))
    return digest, info["size"]


def render_page(payload, number, *, expected_pages=None):
    if not payload.startswith(b"%PDF-") or number not in {pin["page"] for pin in PINS.values()}:
        raise ValueError("unsupported document or page")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        source = root/"source.pdf"
        source.write_bytes(payload)
        if expected_pages is not None:
            info = subprocess.run(["pdfinfo", str(source)], check=True, timeout=15,
                                  capture_output=True, text=True, env={"LC_ALL":"C","PATH":"/usr/bin:/bin"}).stdout
            count = re.search(r"^Pages:\s+(\d+)\s*$", info, re.M)
            if not count or int(count.group(1)) != expected_pages or number > expected_pages:
                raise ValueError("local PDF page count mismatch")
            if not re.search(r"^Encrypted:\s+no\s*$", info, re.M):
                raise ValueError("encrypted or unconfirmed PDF")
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
            and record.get("document_page_count")==pin["pages"]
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
                       cllimit="max",clcategories="|".join(sorted(REVIEW_CATEGORIES|{"Category:PD-old-100-expired", PD_MARK_CATEGORY,"Category:PD US expired"})),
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
            response = results.get("File:"+name, {})
            digest,size=checked_document(name,response)
        except (ValueError,KeyError,TypeError) as exc:
            entry.update(reason=str(exc), phase="document_rights_check")
            if "original_url" in str(exc):
                entry["url_diagnostic"] = url_diagnostic(image_metadata(response).get("url"), endpoints(name,pin)[1])
            continue
        try:
            source,url=endpoints(name,pin)
            data,_=download(url,{"upload.wikimedia.org"},MAX_BYTES,{"application/pdf"})
            if len(data)!=size or hashlib.sha1(data).hexdigest()!=digest:
                raise ValueError("PDF source digest mismatch")
            png=render(data,pin["page"],expected_pages=pin["pages"])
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
                         document_sha1=digest,document_page=pin["page"],document_page_count=pin["pages"],document_revision=image_metadata(response)["timestamp"])
        except (OSError,ValueError,RuntimeError,Warning,subprocess.SubprocessError) as exc:
            entry.update(status="unavailable",**error_details(exc,"document_render"))
            if throttled(exc):
                report["pause_reason"]="document_download_throttle"
                report["cooldown_until"]=now+retry_delay(exc,now)
                break
