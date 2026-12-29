"""Build-only SEO artifacts for the static Opera+ Atlas frontend.

Only reviewed canonical catalog identities enter the sitemap. The Open Graph
preview is original vector-inspired pixel artwork generated without external
services, fonts or images. It does not depict an actual opera production.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import struct
from xml.sax.saxutils import escape
import zlib

BASE = "https://opera.plus/atlas/"
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
def png(path: Path) -> None:
    source = Path(__file__).resolve().parents[1] / "site" / "og-atlas.png"
    data = source.read_bytes()
    signature = bytes.fromhex("89504e470d0a1a0a")
    if (len(data) < 24 or not data.startswith(signature)
            or struct.unpack(">II", data[16:24]) != (1200, 630)):
        raise ValueError("Invalid reviewed Atlas Open Graph image")
    path.write_bytes(data)


def composer_slugs(root: Path | None = None) -> dict[str, str]:
    path = (root if root is not None else Path(__file__).resolve().parents[1]) / "site" / "composer-profiles.json"
    mapping = json.loads(path.read_text(encoding="utf-8"))["slugs"]
    if len(set(mapping.values())) != len(mapping) or any(
        not re.fullmatch(r"oa-c-\d{6}", key) or not SLUG.fullmatch(value)
        or re.fullmatch(r"oa-c-\d{6}", value) for key, value in mapping.items()):
        raise ValueError("Invalid or duplicate composer slug")
    return mapping


def published_composers(catalog: Path) -> list[dict]:
    """Only canonical identities already published by the independent index."""
    path = catalog.parent.parent / "integrations" / "v1" / "entities.json"
    if not path.is_file():
        return []
    doc = json.loads(path.read_text(encoding="utf-8"))
    if doc.get("schema_version") != 1 or not isinstance(doc.get("entities"), list):
        return []
    return [e for e in doc["entities"] if isinstance(e, dict) and e.get("type") == "composer"
            and isinstance(e.get("id"), str) and re.fullmatch(r"oa-c-\d{6}", e["id"])
            and isinstance(e.get("title"), str) and e["title"].strip()]


def sitemap(path: Path, catalog: Path) -> None:
    manifest=json.loads((catalog/"manifest.json").read_text(encoding="utf-8"))
    def channel(name):
        spec=manifest["files"][name]
        rel=spec["path"]
        if not re.fullmatch(r"data/"+name+r"\.[0-9a-f]{16}\.json",rel):
            raise ValueError("Unsafe SEO catalog path")
        data=json.loads((catalog/rel).read_text(encoding="utf-8"))
        return data[name]
    works=channel("works")
    venues=channel("venues")
    stagings=channel("stagings")
    valid_works={w["id"] for w in works}
    valid_venues={v["id"] for v in venues}
    urls={BASE,BASE+"in-scena",BASE+"directory.html?section=opere",
          BASE+"directory.html?section=teatri",BASE+"directory.html?section=festival"}
    for work in works:
        slug=work.get("route_slug") or work.get("slug")
        if isinstance(slug,str) and SLUG.fullmatch(slug):
            urls.add(BASE+"opere/"+slug+"/")
    urls.add(BASE+"compositori/")
    slugs = composer_slugs()
    for composer in published_composers(catalog):
        urls.add(BASE+"compositori/"+slugs.get(composer["id"], composer["id"])+"/")
    for venue in venues:
        city,slug=venue.get("city_slug"),venue.get("slug")
        if all(isinstance(v,str) and SLUG.fullmatch(v) for v in (city,slug)):
            urls.add(BASE+city+"/"+slug+"/")
    for staging in stagings:
        route=staging.get("url","")
        if staging.get("work_id") in valid_works and staging.get("venue_id") in valid_venues and (
            isinstance(route,str) and re.fullmatch(r"/[a-z0-9/-]+/",route)
            and ".." not in route and "//" not in route):
            urls.add(BASE+route.lstrip("/"))
    valid_stagings={s["id"] for s in stagings}
    programs_path=catalog.parent/"programs.json"
    if programs_path.is_file():
        valid_stagings.update(c["legacy_staging_id"] for p in json.loads(programs_path.read_text(encoding="utf-8")).get("programs", [])
                              for c in p.get("components", []) if c.get("legacy_staging_id"))
    # Add the shared production and multi-work program routes used by Atlas.
    groups_file=catalog/"production-groups.json"
    if groups_file.is_file():
        groups=json.loads(groups_file.read_text(encoding="utf-8"))
        for group in groups.get("groups",[]):
            gid=group.get("id","")
            if (re.fullmatch(r"oa-g-[a-z0-9-]+",gid)
                and group.get("work_id") in valid_works
                and any(s in valid_stagings for s in group.get("staging_ids",[]))):
                urls.add(BASE+"produzioni/"+gid+"/")
    programs_file=catalog.parent/"programs.json"
    if programs_file.is_file():
        programs=json.loads(programs_file.read_text(encoding="utf-8"))
        for program in programs.get("programs",[]):
            pid=program.get("id","")
            if (re.fullmatch(r"oa-p-[0-9a-f]{16}",pid)
                and program.get("performances")):
                urls.add(BASE+"programmi/"+pid+"/")
    festivals_file=catalog/"festival-directory.json"
    if festivals_file.is_file():
        festivals=json.loads(festivals_file.read_text(encoding="utf-8"))
        for festival in festivals.get("festivals",[]):
            fid=festival.get("id","")
            if re.fullmatch(r"[a-z0-9-]+",fid):
                urls.add(BASE+"directory.html?section=festival&id="+fid)
    lines=['<?xml version="1.0" encoding="UTF-8"?>','<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url in sorted(urls):
        lines.append("  <url><loc>"+escape(url,{"\"":"&quot;"})+"</loc></url>")
    lines.append("</urlset>")
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")

def build(output: Path, catalog: Path) -> None:
    png(output/"og-atlas.png")
    sitemap(output/"sitemap.xml",catalog)
    # Scoped robots document, provided as informational companion.
    # Domain-level robots.txt must be managed at opera.plus/robots.txt.
