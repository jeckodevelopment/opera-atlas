"""Finalize public image metadata and credits from the staged release, offline."""
import json
import re
from html import escape, unescape
from urllib.parse import unquote, urlsplit
from pathlib import Path

ROOT = "https://opera.plus"
DEFAULT = ROOT + "/atlas/og-atlas.png"
LOCAL = re.compile(r"/atlas/assets/images/media/[0-9a-f]{64}\.(webp|jpg|png)")


def resolve(source, registry, folder):
    if source == DEFAULT:
        return source, None
    from scripts.reviewed_venue_media import aliases
    alias=source.removeprefix(ROOT + "/atlas/")
    if alias in aliases() and (folder/alias).is_file():
        return source, aliases()[alias]
    record = registry["external"].get(source)
    url = urlsplit(source)
    if not record and url.hostname == "commons.wikimedia.org" and url.path.startswith("/wiki/Special:Redirect/file/"):
        filename = unquote(url.path.removeprefix("/wiki/Special:Redirect/file/")).replace("_", " ")
        record = registry["commons"].get(filename)
    if record:
        path = record.get("path", "")
        if LOCAL.fullmatch(path) and (folder / path.removeprefix("/atlas/")).is_file():
            return ROOT + path, record
    return DEFAULT, None


def rewrite_metadata(html, registry, folder):
    pattern = r'(<meta (?:property="og:image"|name="twitter:image") content=")([^"]*)(">)'
    def change(match):
        source = unescape(match[2])
        local, _ = resolve(source, registry, folder)
        return match[1] + escape(local, quote=True) + match[3]
    match = re.search(r'<meta property="og:image" content="([^"]*)">', html)
    if match:
        source = unescape(match[1])
        local, record = resolve(source, registry, folder)
        caption = record.get("alt") if record else None
        if local == DEFAULT and source != DEFAULT:
            caption = "Opera+ Atlas — repertorio lirico italiano"
        if caption:
            html = re.sub(r'(<meta property="og:image:alt" content=")[^"]*(">)',
                          lambda m: m[1] + escape(caption, quote=True) + m[2], html)
    return re.sub(pattern, change, html)


def safe_link(url, label):
    parsed = urlsplit(url or "")
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        return escape(label)
    return '<a href="' + escape(url, quote=True) + '">' + escape(label) + '</a>'


def credit_list(registry, composers):
    seen = set()
    lines = []
    for group in (registry["commons"], registry["external"], composers):
        for name, record in sorted(group.items()):
            key = tuple(record.get(k, "") for k in ("path", "source_url", "credit", "license", "modifications"))
            if key in seen:
                continue
            seen.add(key)
            caption = record.get("alt") or name
            if caption.startswith("https://"):
                caption = "Documento iconografico"
            lines.append("<li>" + escape(caption) + " — " +
                         safe_link(record.get("source_url"), record.get("credit") or record.get("author") or "Fonte") +
                         " · " + safe_link(record.get("license_url"), record.get("license") or "Condizioni di riutilizzo") +
                         (" · Immagine adattata" if record.get("modifications") and
                          record["modifications"] != "Original bytes preserved; no modification."
                          and record["modifications"] != "Commons rendition, bytes unchanged" else "") + "</li>")
    return "<h2>Immagini locali e attribuzioni</h2><p>Documenti storici, fotografie e illustrazioni contestuali: non necessariamente immagini della produzione in calendario.</p><ul>" + "\n".join(lines) + "</ul>"


def finalize(folder):
    registry = json.loads((folder / "media-local-resolutions.json").read_text())
    composers = json.loads((folder / "composer-local-media.json").read_text()).get("portraits", {})
    routes = json.loads((folder / "seo-routes.json").read_text())["files"]
    for relative in routes:
        path = folder / relative
        html = path.read_text(encoding="utf-8")
        path.write_text(rewrite_metadata(html, registry, folder), encoding="utf-8")
    path = folder / "credits.html"
    html = path.read_text(encoding="utf-8")
    start = html.index('<h2>Fotografie dei teatri</h2>')
    end = html.index('<h2 id="composer-credits">', start)
    from scripts.reviewed_venue_media import aliases
    venue_credits = '<h2>Fotografie dei teatri</h2>' + "".join(
        "<p>"+escape(row["label"])+": "+safe_link(row["source_url"],row["credit"])+
        " — "+safe_link(row["license_url"],row["license"])+".</p>"
        for _,row in sorted(aliases().items()))
    orfeo = re.search(r'<li id="orfeo-photo-credit">[^<]*<a href="https://www\.tarantoperafestival\.it/">[^<]*</a>\.</li>', html[start:end])
    if not orfeo:
        raise ValueError("Missing or invalid credit for the local Teatro Orfeo photograph")
    html = html[:start] + venue_credits + "<ul>" + orfeo.group() + "</ul>" + credit_list(registry, composers) + html[end:]
    profiles = json.loads((folder / "composer-profiles.json").read_text()).get("profiles", {})
    index = json.loads((Path(__file__).resolve().parents[1] / "public/integrations/v1/entities.json").read_text())
    names = {e["id"]: e["title"] for e in index["entities"] if e["type"] == "composer"}
    sources = []
    for cid, profile in sorted(profiles.items(), key=lambda item: names.get(item[0], item[0])):
        links = [safe_link(x.get("url"), x.get("label") or "Fonte") for x in profile.get("sources", [])]
        if links:
            sources.append("<li>" + escape(names.get(cid, cid)) + ": " + " · ".join(links) + "</li>")
    html = re.sub(r'<h2 id="composer-credits">.*?</ul>', "", html, count=1, flags=re.S)
    html = re.sub(r'(<ul id="composer-biography-source-list"[^>]*>).*?(</ul>)',
                  lambda m: m[1] + "".join(sources) + m[2], html, count=1, flags=re.S)
    html = html.replace('<script src="./composer-credits.js" defer></script>', "")
    path.write_text(html, encoding="utf-8")
