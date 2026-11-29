"""Exact-source institutional media review; restricted assets never enter public Git."""
from __future__ import annotations
import hashlib
import time
from urllib.parse import urlsplit

from scripts.stage_atlas_media import MAX_BYTES, read_remote, raster_extension, error_details

PALERMO = {
    "id": "oa-c-000065",
    "registry": "data/composer-portraits.json",
    "collection": "portraits",
    "url": "https://www.comune.palermo.it/wp-content/uploads/2025/01/ed028fbe-7149-4fc8-8f34-9f0fd415ffb6.jpg",
    "source_url": "https://www.comune.palermo.it/novita/consegnata-la-partitura-dellopera-la-sirena-di-palermo-scritta-dal-maestro-passantino-vincitore-del-concorso-bandito-dallassociazione-teatro-dei-ragazzi/",
    "rights_source_url": "https://www.comune.palermo.it/note-legali/",
    "license": "CC-BY-4.0",
    "license_url": "https://creativecommons.org/licenses/by/4.0/",
    "rights_evidence": "municipal_cc_by_4_0_terms",
    "mode": "public_archive",
}
QUIRINALE = {
    "id": "oa-c-000038",
    "registry": "data/composer-editorial-images.json",
    "collection": "images",
    "url": "https://www.quirinale.it/APIRed/api/media/static/6080",
    "source_url": "https://www.quirinale.it/it/foto/maestro-giovanni-sollima-durante-prove-concerto-per-festa-nazionale-repubblica-onore-corpo-diplomatico-accreditato-presso-stato-italiano",
    "license": "Institutional non-commercial editorial use",
    "license_url": "https://www.quirinale.it/it/pagine/guida-navigazione",
    "usage": "noncommercial_public_interest_information",
    "mode": "site_only_original",
}
POLITEAMA = {
    "id": "oa-vd-000051",
    "registry": "data/venue-directory.json",
    "collection": "venues",
    "url": "https://salentosagreeventi.it/media/places/30410/PE97OpX-1200.webp",
    "source_url": "https://salentosagreeventi.it/places/teatro-politeama-greco-lecce",
    "rights_source_url": "https://salentosagreeventi.it/places/teatro-politeama-greco-lecce",
    "license": "CC-BY-4.0",
    "license_url": "https://creativecommons.org/licenses/by/4.0/",
    "rights_evidence": "regional_photo_cc_by_4_0_attribution",
    "mode": "public_archive",
    "author": "Regione Puglia / viaggiareinpuglia.it",
    "credit": "Regione Puglia / viaggiareinpuglia.it — CC BY 4.0 (fonte e attribuzione: Salento Sagre Eventi)",
}
SANBAPOLIS = {
    "id": "oa-v-000072",
    "registry": "data/venue-directory.json",
    "collection": "venues",
    "url": "https://flyimg.opencityitalia.it/upload/rf_1%2Co_auto%2Cw_2500%2Ch_2500/https%3A%2F%2Fs3-eu-west-1.amazonaws.com%2Fstatic.opencity.opencontent.it%2Fvar%2Ftrento%2Fstorage%2Fimages%2Fmedia%2Fimages%2Fteatro-sanbapolis%2F37879-2-ita-IT%2FTeatro-Sanbapolis_reference.jpg",
    "source_url": "https://www.comune.trento.it/Vivere-il-Comune/Luoghi/Teatro-Sanbapolis",
    "rights_source_url": "https://www.comune.trento.it/Vivere-il-Comune/Luoghi/Teatro-Sanbapolis",
    "license": "CC-BY-4.0",
    "license_url": "https://creativecommons.org/licenses/by/4.0/",
    "rights_evidence": "municipal_photo_explicit_cc_by_4_0",
    "mode": "public_archive",
    "author": "Archivio Comune di Trento",
    "credit": "Archivio Comune di Trento"
}
PISA = {
    "id": "oa-w-000135",
    "registry": "public/catalog/work-posters.json",
    "collection": "works",
    "url": "https://s3-eu-west-1.amazonaws.com/static.opencity.opencontent.it/var/pisa/storage/images/media/images/teatro-verdi-davide-livermore/662059-1-ita-IT/Teatro-verdi-Davide-Livermore_reference.jpg",
    "source_url": "https://www.comune.pisa.it/Novita/Notizie/Turn-of-the-Screw-il-capolavoro-di-Britten-per-la-prima-volta-sul-palco-del-Verdi",
    "rights_source_url": "https://www.comune.pisa.it/Novita/Notizie/Turn-of-the-Screw-il-capolavoro-di-Britten-per-la-prima-volta-sul-palco-del-Verdi",
    "work_source_url": "https://teatrodipisa.it/the-turn-of-the-screw-a-50-anni-dalla-morte-di-britten-per-la-prima-volta-al-teatro-verdi/",
    "license": "CC-BY-1.0",
    "license_url": "https://creativecommons.org/licenses/by/1.0/",
    "rights_evidence": "municipal_photo_explicit_cc_by_1_0",
    "mode": "public_archive",
    "author": "Ufficio stampa del Comune di Pisa",
    "credit": "Comune di Pisa, Ufficio stampa — CC BY 1.0 (foto della conferenza stampa di presentazione)"
}
PARDO = {
    "id": "oa-vd-000070",
    "registry": "data/venue-directory.json",
    "collection": "venues",
    "url": "https://comune.trapani.it/wp-content/uploads/2024/12/Teatro-Pardo.jpg",
    "source_url": "https://comune.trapani.it/progetto_pnrr/1-teatro-pardo-rigenerazione-urbana-pnrr-m5c2i2-1/",
    "rights_source_url": "https://comune.trapani.it/note-legali/",
    "license": "CC-BY-4.0",
    "license_url": "https://creativecommons.org/licenses/by/4.0/",
    "rights_evidence": "municipal_cc_by_4_0_terms",
    "mode": "public_archive",
    "author": "Comune di Trapani (fotografo non indicato)",
    "credit": "Comune di Trapani — CC BY 4.0",
}
BENATZKY = {
    "id": "oa-c-000061",
    "registry": "data/composer-portraits.json",
    "collection": "portraits",
    "url": "https://sammlung.wienmuseum.at/images/objects/987545/595843_full.jpg",
    "source_url": "https://sammlung.wienmuseum.at/en/object/987545-ralph-benatzky-1884-1957-komponist-mit-seiner-frau-melanie-mela-geb-hoffmann/",
    "rights_source_url": "https://sammlung.wienmuseum.at/en/object/987545-ralph-benatzky-1884-1957-komponist-mit-seiner-frau-melanie-mela-geb-hoffmann/",
    "license": "CC0-1.0",
    "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
    "rights_evidence": "museum_object_explicit_cc0",
    "mode": "public_archive",
    "author": "Edith Barakovich",
    "credit": "Edith Barakovich — Wien Museum, inv. 209985 — CC0"
}
PINS = (PALERMO, QUIRINALE, POLITEAMA, SANBAPOLIS, PISA, PARDO, BENATZKY)
MATCH_FIELDS = ("url", "source_url", "license", "license_url", "rights_source_url", "rights_evidence", "usage")


def matches_pin(record, pin):
    return all(record.get(k) == pin[k] for k in MATCH_FIELDS if k in pin)


def public_provenance(record):
    for pin in (POLITEAMA, SANBAPOLIS, PISA, PARDO, BENATZKY):
        if record.get("original_url") == pin["url"]:
            return all(record.get(k) == pin[k] for k in ("source_url", "license", "license_url", "rights_source_url", "rights_evidence", "author", "credit"))
    return (record.get("original_url") == PALERMO["url"]
            and all(record.get(k) == PALERMO[k] for k in ("source_url", "license", "license_url", "rights_source_url", "rights_evidence"))
            and record.get("author") == "Ufficio Stampa del Comune di Palermo (fotografo non indicato)")


def acquire(root, cache, report, validator, *, download=read_remote, now=None):
    import json
    now = int(time.time()) if now is None else now
    results = {}
    for pin in PINS:
        url = pin["url"]
        key = "external:" + pin["id"]
        row = {"id":pin["id"],"url":url,"source_url":pin["source_url"],
               "license":pin["license"],"license_url":pin["license_url"],"mode":pin["mode"]}
        results[url] = row
        path = root / pin["registry"]
        registry = json.loads(path.read_text()) if path.is_file() else {}
        collection = registry.get(pin["collection"], {})
        if pin in (POLITEAMA, SANBAPOLIS, PARDO):
            matches = [r for r in collection if r.get("id") == pin["id"]] if isinstance(collection, list) else []
            venue = matches[0] if len(matches) == 1 else {}
            record = {}
            if (venue.get("photo_url") == pin["url"] and venue.get("photo_source_url") == pin["source_url"]
                    and venue.get("photo_license") == "CC BY 4.0" and venue.get("photo_credit") == pin["credit"]
                    and venue.get("photo_status") == "verified"):
                record = {**pin, "verified": True}
        elif pin is PISA:
            work = collection.get(pin["id"], {}) if isinstance(collection, dict) else {}
            record = {}
            if (work.get("work_id") == pin["id"] and work.get("image_url") == pin["url"]
                    and work.get("source_url") == pin["work_source_url"]
                    and work.get("provenance_url") == pin["source_url"]
                    and work.get("credit") == pin["credit"]
                    and work.get("kind") == "official_civic_production_image"):
                record = {**pin, "verified": True}
        else:
            record = collection.get(pin["id"], {})
        if (not matches_pin(record, pin) or not record.get("author") or not record.get("credit")
                or (pin["mode"] == "public_archive" and record.get("verified") is not True)
                or (pin["mode"] == "site_only_original" and record.get("preserve_integrity") is not True)):
            row["status"] = "rights_review"
            if pin["mode"] == "public_archive":
                report["entries"][key] = {"status":"rights_review","reason":"institutional_pin_mismatch","origins":[pin["registry"]]}
            continue
        try:
            # No arbitrary external URL, no cross-host redirects.
            payload, mime = download(url, {urlsplit(url).netloc}, MAX_BYTES, {"image/jpeg","image/png","image/webp"})
            ext = raster_extension(payload, mime)
            validator(payload, ext)
            digest = hashlib.sha256(payload).hexdigest()
            row.update(status="validated", sha256=digest, bytes=len(payload), extension=ext,
                       credit=record["credit"], author=record["author"])
            if pin["mode"] == "site_only_original":
                # Diagnostics only. No bytes saved in public artifact/cache/repo.
                row["status"] = "site_only_validated"
                continue
            entry = {k:record[k] for k in ("source_url","license","license_url","author","credit","rights_source_url","rights_evidence")}
            entry.update(status="staged",checked_at=now,original_url=url,sha256=digest,extension=ext,
                         rendition="original",origins=[pin["registry"]],provenance_kind="institutional_public")
            if not public_provenance(entry):
                raise ValueError("institutional attribution mismatch")
            target = cache / (digest + "." + ext)
            if target.is_symlink():
                raise ValueError("unsafe institutional cache path")
            if not target.is_file() or target.read_bytes() != payload:
                target.write_bytes(payload)
            report["entries"][key] = entry
            row["status"] = "staged"
        except (OSError, ValueError, RuntimeError, Warning) as exc:
            row.update(status="unavailable",**error_details(exc,"institutional_download"))
            if pin["mode"] == "public_archive":
                report["entries"][key] = {"status":"unavailable","origins":[pin["registry"]],**error_details(exc,"institutional_download")}
    report["institutional_review"] = results
    return results
