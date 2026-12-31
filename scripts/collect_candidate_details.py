"""Bounded, robots-gated reading of newly discovered official production pages.

Records only explicit, structured factual Event metadata from JSON-LD.
No page is promoted to the canonical performance catalog automatically.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sqlite3
from datetime import date,datetime,timezone
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.parse import urlsplit as parse_approved_url
from pathlib import Path

from opera_atlas.controlled_fetch import AccessDenied,FetchUnavailable,fetch_official_html
from opera_atlas.db import connect,migrate
from scripts.daily_ingest import _write_atomic
from scripts.discover_season_indexes import CONFIG,OUTPUT as INDEX,validate_config,eligible
from scripts.publish_catalog_v2 import ROOT,REGISTRY
from scripts.build_verified_catalog import official_local_time
from opera_atlas.scala_arena_parser import parse_showtimes
from opera_atlas.national_detail_parser import parse_national_showtimes, VisibleText
from scripts.publish_catalog_v2 import normalized
from opera_atlas.work_identity import canonical_title, resolve_work

OUTPUT=ROOT/"data"/"candidate-detail-evidence.json"
PUBLIC=ROOT/"public"/"catalog"/"candidate-detail-evidence.json"
HEALTH=ROOT/"data"/"candidate-detail-health.json"
PARTIAL_HEALTH=ROOT/"data"/"candidate-detail-health-partial.json"
MAX_PAGES=60
MAX_PER_SOURCE=24
# Pause between individual official page requests. Every fetch also checks
# current robots.txt and its source policy before reading HTML.
REQUEST_GAP_SECONDS=0.75
MAX_EVENTS=80

class JsonLdReader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.active=False
        self.parts=[]
        self.scripts=[]
    def handle_starttag(self,tag,attrs):
        if tag=="script" and dict(attrs).get("type","").lower().split(";")[0].strip()=="application/ld+json":
            self.active=True
            self.parts=[]
    def handle_data(self,data):
        if self.active:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=="script" and self.active:
            self.scripts.append("".join(self.parts))
            self.parts=[]
            self.active=False

def _nodes(value):
    if isinstance(value,list):
        for child in value:yield from _nodes(child)
    elif isinstance(value,dict):
        yield value
        for field in ("@graph","subEvent"):
            if field in value:yield from _nodes(value[field])

def _types(item):
    value=item.get("@type",[])
    return [value] if isinstance(value,str) else value if isinstance(value,list) else []

def _event_day(value):
    if not isinstance(value,str) or not value.strip():return None
    try:
        if len(value)==10:
            return (date.fromisoformat(value).isoformat(),None)
        stamp=datetime.fromisoformat(value.replace("Z","+00:00"))
        if stamp.tzinfo is None or stamp.utcoffset() is None:return None
        return (stamp.date().isoformat(),stamp.isoformat(timespec="seconds"))
    except ValueError:
        return None

def structured_composer(event:dict)->str|None:
    """Trust only an explicitly attributed composer in structured opera data."""
    def name(value):
        if isinstance(value,str):return value.strip()
        if isinstance(value,dict) and isinstance(value.get("name"),str):
            return value["name"].strip()
        return ""
    # MusicComposition.composer under workPerformed is the least ambiguous
    # schema.org representation; an event performer/conductor is not composer.
    work=event.get("workPerformed")
    if not isinstance(work,dict):return None
    if not any(str(t).split("/")[-1] in ("MusicComposition","CreativeWork")
               for t in _types(work)):
        return None
    composers=work.get("composer")
    if isinstance(composers,list):
        values={name(x) for x in composers}
        return next(iter(values)) if len(values)==1 and "" not in values else None
    value=name(composers)
    return value if 3<=len(value)<=100 else None

def parse_event_facts(html:str)->list[dict]:
    parser=JsonLdReader()
    parser.feed(html)
    rows=[]
    for script in parser.scripts:
        try:loaded=json.loads(script)
        except (ValueError,TypeError):continue
        for event in _nodes(loaded):
            if not any(t.split("/")[-1] in ("Event","MusicEvent","TheaterEvent")
                       for t in _types(event) if isinstance(t,str)):
                continue
            start=_event_day(event.get("startDate"))
            if not start:continue
            title=event.get("name")
            if not isinstance(title,str) or not 2<=len(title.strip())<=180:continue
            venue=None
            location=event.get("location")
            if isinstance(location,dict):
                place=location.get("name")
                if isinstance(place,str) and 2<=len(place.strip())<=180:
                    venue=place.strip()
            row={"event_title":title.strip(),"date":start[0],
                 "starts_at":start[1],"venue":venue}
            composer=structured_composer(event)
            if composer:row["composer"]=composer
            if row not in rows:
                rows.append(row)
            if len(rows)>MAX_EVENTS:raise ValueError("too many structured event rows")
    rows.sort(key=lambda x:(x["date"],x["starts_at"] or "",x["event_title"]))
    return rows

class FirstHeading(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_heading=False
        self.parts=[]
        self.first=None
    def handle_starttag(self,tag,attrs):
        if tag=="h1" and self.first is None:self.in_heading=True
    def handle_endtag(self,tag):
        if tag=="h1" and self.in_heading:
            self.first=" ".join("".join(self.parts).split())
            self.in_heading=False
    def handle_data(self,text):
        if self.in_heading:self.parts.append(text)

def heading_work(html:str,registry:dict)->dict|None:
    reader=FirstHeading()
    reader.feed(html)
    if not reader.first:return None
    matches=[work for work in registry.get("works",{}).values()
             if normalized(work["title"]).replace("’","\u0027")==
                normalized(reader.first).replace("’","\u0027")]
    return matches[0] if len(matches)==1 else None

def known_arena_edition_work(slug:str,registry:dict)->dict|None:
    """An exact official edition slug may refer to an existing work.

    Distinct productions retain their original source URLs. We never infer
    composer from the slug; parse_showtimes must confirm it in official HTML.
    """
    if not slug.startswith("aida-ed-") or len(slug)>80:
        return None
    matches=[w for w in registry.get("works",{}).values()
             if normalized(w["title"])=="aida" and normalized(w["composer"])=="giuseppe verdi"]
    return matches[0] if len(matches)==1 else None

def parse_known_opera_detail(source_key:str,url:str,html:str,registry:dict)->list[dict]:
    if source_key=="aosta-splendor-rolling-opera":
        from opera_atlas.aosta_splendor_rolling import parse_detail
        title,composer,venue,dates=parse_detail(html,url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)} for day,clock in dates]
    if source_key=="rimini-galli-rolling-opera":
        from opera_atlas.rimini_galli_rolling import parse_detail
        title,composer,venue,dates=parse_detail(html,url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)} for day,clock in dates]
    from opera_atlas import santa_cecilia_opera as santa
    if source_key == santa.KEY:
        title, composer, venue, dates = santa.parse_detail(html, url=url, registry=registry)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in dates]
    from opera_atlas import ravenna_alighieri_rolling as alighieri
    from opera_atlas import livorno_hortus_rolling as hortus
    from opera_atlas import livorno_goldonetta_rolling as goldonetta
    from opera_atlas import monteverdi_festival_rolling as mv, monteverdi_festival_home as mvhome
    if source_key==mvhome.KEY:
        return [{**row,"starts_at":official_local_time(row["date"],row["clock"])} for row in mvhome.parse(html,url)]
    from opera_atlas import bic_rolling as bic
    from opera_atlas import ravenna_festival_rolling as ravenna_fest
    adapter={alighieri.KEY:alighieri,hortus.KEY:hortus,goldonetta.KEY:goldonetta,ravenna_fest.KEY:ravenna_fest,bic.KEY:bic,mv.KEY:mv}.get(source_key)
    if adapter is not None:
        title,composer,venue,dates=adapter.parse_detail(html,url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in dates]
    from opera_atlas.matera_camu_rolling import SOURCES as NEW, parse_detail as new_detail
    if source_key in NEW:
        title,composer,venue,day,clock=new_detail(html,key=source_key,url=url,registry=registry)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}]
    from opera_atlas.arezzo_luni_rolling import SOURCES as LOCAL, parse_detail as local_detail
    if source_key in LOCAL:
        title,composer,venue,day,clock=local_detail(html,key=source_key,url=url,registry=registry)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}]
    from opera_atlas import cilea_opera as cilea
    if source_key==cilea.KEY:
        return [{**row,"starts_at":official_local_time(row["date"],row["starts_at"])}
                for row in cilea.parse(html,url,registry)]
    from opera_atlas.umbria_tour import VENUES, parse
    if source_key in VENUES:
        return [{**row,"starts_at":official_local_time(row["date"],row["starts_at"])}
                for row in parse(html,key=source_key,url=url,registry=registry)]
    from opera_atlas.national_rolling_venues import SOURCES as national, parse_detail
    if source_key in national:
        return [{**row,"starts_at":official_local_time(row["date"],row["starts_at"])}
                for row in parse_detail(html,key=source_key,url=url,registry=registry)]
    """Fallback only for unambiguous canonical title+composer and verified HTML.

    Never infer metadata for a newly discovered work from a URL slug alone.
    """
    from opera_atlas.rete_lirica_marche import ROLLING_KEYS, parse_rolling_detail
    if source_key in ROLLING_KEYS:
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for title,composer,venue,day,clock in parse_rolling_detail(html,url,source_key)]
    if source_key in {
            "chieti-marrucino-season-2027","modena-municipal-opera-2027-28",
            "rovigo-sociale-season-2027-28","treviso-del-monaco-season-2027-28",
            "padova-verdi-season-2027","lecce-provincia-season-2027"}:
        from opera_atlas.six_future_seasons import known_recite
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for title,composer,venue,day,clock in known_recite(
                    source_key,url,html,registry)]
    if source_key=="ferrara-season-opera-2027-28":
        from opera_atlas.ferrara_future_parser import parse_known_recite
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for title,composer,venue,day,clock in parse_known_recite(
                    html,url=url,registry=registry)]
    if source_key in ("jesi-opera-season-2027","ancona-opera-season-2027"):
        from opera_atlas.marche_future_parser import parse_known_opera_program
        out=[]
        for title,composer,venue,day,hour in parse_known_opera_program(
                html,url=url,source_key=source_key,registry=registry):
            out.append({"event_title":title,"composer":composer,"venue":venue,
                        "date":day,"starts_at":official_local_time(day,hour)})
        return out
    if source_key=="rho-rolling-opera":
        from opera_atlas.rho_lirica import parse
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for title,composer,venue,day,clock in parse(html,url,registry["works"])]
    if source_key=="sassari-de-carolis-rolling-opera":
        from opera_atlas.sassari_future_parser import parse_detail
        from opera_atlas.work_identity import resolve_work as resolve_future_work
        title,composer,venue,recite=parse_detail(html,url=url)
        work=resolve_future_work(registry,title,composer)
        if work is None:return []
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="sassari-de-carolis-opera-2026":
        from opera_atlas.sassari_de_carolis_parser import parse_detail
        title,composer,venue,rows=parse_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(title,composer))
                 and normalized(w["composer"])==normalized(composer)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in rows]
    if source_key=="messina-vittorio-opera-2026-27":
        from opera_atlas.messina_opera_parser import parse_detail
        title,composer,venue,rows=parse_detail(html,url=url,registry=registry)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(title,composer))
                 and normalized(w["composer"])==normalized(composer)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in rows]
    if source_key=="lecce-apollo-pinocchio-2026":
        from opera_atlas.lecce_apollo_parser import parse_detail
        title,composer,venue,recite=parse_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(title,composer))
                 and normalized(w["composer"])==normalized(composer)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="puccini-torre-del-lago-2027":
        from opera_atlas.puccini_festival_parser import parse_program
        out=[]
        for title,composer,venue,day,clock in parse_program(html,url=url):
            work=resolve_work(registry,title,composer)
            if work is None:return []
            out.append({"event_title":work["title"],"composer":work["composer"],
                        "venue":venue,"date":day,
                        "starts_at":official_local_time(day,clock)})
        return out
    if source_key=="spoleto-tls-lirica-2026":
        from opera_atlas.spoleto_municipal_parser import URL as municipal,parse_program as parse_municipal
        if url==municipal:
            rows=parse_municipal(html,url=url)
        else:
            from opera_atlas.spoleto_tls_parser import parse_program
            rows=parse_program(html,url=url)
        out=[]
        for title,composer,venue,day,clock in rows:
            work=resolve_work(registry,title,composer)
            if work is None and (url==municipal or "/stagione-lirica-2026/" in url):return []
            out.append({"event_title":work["title"] if work else title,"composer":work["composer"] if work else composer,
                        "venue":venue,"date":day,
                        "starts_at":official_local_time(day,clock)})
        return out
    if source_key=="chieti-marrucino-lirica-2026":
        from opera_atlas.chieti_marrucino_parser import parse_program
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for title,composer,venue,day,clock in parse_program(html,url=url)]
    if source_key=="lecce-provincia-politeama-2026":
        from opera_atlas.lecce_provincia_parser import parse_program
        out=[]
        for title,composer,venue,day,clock in parse_program(html,url=url):
            # The official source uses a straight apostrophe, while the
            # canonical work registry uses a typographic apostrophe.
            work=resolve_work(registry,title,composer)
            if work is None:return []
            out.append({"event_title":work["title"],"composer":work["composer"],
                        "venue":venue,"date":day,"starts_at":official_local_time(day,clock)})
        return out
    if source_key=="lecce-politeama-opera-2026":
        from opera_atlas.lecce_politeama_parser import parse_detail
        title,composer,venue,rows=parse_detail(html,url=url)
        work=resolve_work(registry,title,composer)
        if work is None:return []
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in rows]
    if source_key=="rovigo-sociale-opera-2026-27":
        from opera_atlas.rovigo_traviata_official import OFFICIAL_URLS,parse_official_traviata
        if url in OFFICIAL_URLS:
            raw=parse_official_traviata(html,url=url)
        else:
            from opera_atlas.rovigo_opera_parser import parse_program
            raw=parse_program(html,url=url)
        out=[]
        for title,composer,venue,day,clock in raw:
            matches=[w for w in registry.get("works",{}).values()
                     if normalized(w["title"])==normalized(canonical_title(title,composer))
                     and normalized(w["composer"])==normalized(composer)]
            if len(matches)==1:
                work=matches[0]
                out.append({"event_title":work["title"],"composer":work["composer"],
                            "venue":venue,"date":day,"starts_at":official_local_time(day,clock)})
        return out
    if source_key=="padova-verdi-opera-2026":
        from opera_atlas.padova_opera_parser import parse_program
        out=[]
        for title,composer,venue,day,clock in parse_program(html,url=url):
            matches=[w for w in registry.get("works",{}).values()
                     if normalized(w["title"])==normalized(canonical_title(title,composer))
                     and normalized(w["composer"])==normalized(composer)]
            if len(matches)==1:
                work=matches[0]
                out.append({"event_title":work["title"],"composer":work["composer"],
                            "venue":venue,"date":day,"starts_at":official_local_time(day,clock)})
        return out
    if source_key=="treviso-del-monaco-opera-2026-27":
        from opera_atlas.treviso_opera_parser import parse_program
        recite=parse_program(html,url=url)
        out=[]
        for title,composer,venue,day,clock in recite:
            matches=[w for w in registry.get("works",{}).values()
                     if normalized(w["title"])==normalized(canonical_title(title,composer))
                     and normalized(w["composer"])==normalized(composer)]
            if len(matches)==1:
                work=matches[0]
                out.append({"event_title":work["title"],"composer":work["composer"],
                            "venue":venue,"date":day,"starts_at":official_local_time(day,clock)})
        return out
    if source_key=="ravenna-cherubini-rolling-opera":
        from opera_atlas.ravenna_future_parser import parse_detail
        from opera_atlas.work_identity import resolve_work as resolve_future_work
        title,composer,venue,recite=parse_detail(html,url=url)
        work=resolve_future_work(registry,title,composer)
        if work is None:return []
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="ravenna-alighieri-cherubini-2027":
        from opera_atlas.ravenna_cherubini_parser import parse_detail
        heading,credit,venue,recite=parse_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="coccia-novara-opera-2027":
        from opera_atlas.novara_coccia_parser import parse_detail
        heading,credit,venue,recite=parse_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="filarmonico-verona-rolling-opera":
        from opera_atlas.verona_rolling_opera import parse_detail
        from opera_atlas.work_identity import resolve_work as resolve_canonical_work
        heading,composer,venue,recite=parse_detail(html,url=url)
        work=resolve_canonical_work(registry,heading,composer)
        if work is None:return []
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="filarmonico-verona-opera-2027":
        from opera_atlas.verona_filarmonico_parser import parse_detail
        heading,credit,venue,recite=parse_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="coccia-novara-rolling-opera":
        from opera_atlas.novara_future_parser import parse_detail
        title,composer,venue,recite=parse_detail(html,url=url)
        canonical=resolve_work(registry,title,composer)
        if canonical is None:
            return []
        return [{"event_title":canonical["title"],"composer":canonical["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="pisa-future-calendar":
        from opera_atlas.pisa_future_calendar import parse_calendar_detail
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for title,composer,venue,day,clock in parse_calendar_detail(
                    html,url=url,registry=registry)]
    if source_key=="pisa-verdi-opera-2026-27":
        from opera_atlas.pisa_opera_parser import parse_detail
        heading,credit,venue,recite=parse_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="salerno-verdi-rolling-opera":
        from opera_atlas.salerno_future_parser import parse_detail
        from opera_atlas.work_identity import resolve_work as resolve_future_work
        title,composer,venue,recite=parse_detail(html,url=url)
        work=resolve_future_work(registry,title,composer)
        if work is None:return []
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="salerno-verdi-opera-2026":
        from opera_atlas.salerno_opera_parser import parse_detail
        heading,credit,venue,recite=parse_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="camogli-spazio-musica-rolling":
        from opera_atlas.camogli_opera import parse_detail
        title,composer,venue,day,clock=parse_detail(html,url=url,registry=registry)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}]
    if source_key=="festival-verdi-rolling":
        from opera_atlas.festival_verdi_future import parse_detail, edition_year
        from scripts.discover_season_indexes import CONFIG
        import json
        config=json.loads(CONFIG.read_text(encoding="utf-8"))
        edition=next(s["url"] for s in config["sources"] if s["key"]==source_key)
        return parse_detail(html,url=url,year=edition_year(edition),registry=registry)
    if source_key=="macerata-festival-rolling":
        from opera_atlas.macerata_future_parser import parse_detail
        from opera_atlas.work_identity import resolve_work as resolve_future_work
        title,composer,venue,recite=parse_detail(html,url=url)
        work=resolve_future_work(registry,title,composer)
        if work is None:return []
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="macerata-festival-2027":
        from opera_atlas.macerata_opera_parser import parse_detail
        heading,credit,venue,recite=parse_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key.startswith(("jesi-","ancona-")) and source_key in (
        "jesi-don-pasquale-opera-2026","jesi-esecuzione-opera-2026",
        "jesi-nabucco-opera-2026","ancona-elisir-opera-2026"):
        from opera_atlas.marche_2026_parser import read_program
        title,composer,venue,recite,components=read_program(
            html,source_key=source_key,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(title,composer))
                 and normalized(w["composer"])==normalized(composer)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="goldoni-livorno-rolling-lirica":
        from opera_atlas.livorno_future_parser import parse_detail
        from opera_atlas.work_identity import resolve_work as resolve_future_work
        title,composer,venue,recite=parse_detail(html,url=url)
        work=resolve_future_work(registry,title,composer)
        if work is None:return []
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key.startswith("goldoni-livorno-") and source_key.endswith("-2026-27"):
        from opera_atlas.livorno_opera_parser import parse_detail
        title,composer,venue,recite=parse_detail(html,url=url,source_key=source_key)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(title,composer))
                 and normalized(w["composer"])==normalized(composer)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key.startswith("ferrara-") and source_key.endswith("-opera-2026-27"):
        from opera_atlas.ferrara_regional_parser import production
        title,composer,venue,recite=production(html,source_key=source_key,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(title,composer))
                 and normalized(w["composer"])==normalized(composer)]
        if len(matches)!=1:return []
        return [{"event_title":matches[0]["title"],"composer":matches[0]["composer"],
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key in ("bologna-comunale-opera-2026","bologna-comunale-opera-2027"):
        from opera_atlas.bologna_detail_parser import parse_detail
        title,composer,venue,recite=parse_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(title,composer)) and normalized(w["composer"])==normalized(composer)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)} for day,clock in recite]
    adapter={"scala-season-2026-27":"scala",
             "arena-festival-2027":"arena"}.get(source_key)
    if adapter is None and source_key not in (
            "fenice-opera-2026-27","parma-opera-2027","massimo-season-2026-27",
            "carlo-felice-season-2026-27","donizetti-opera-2026","donizetti-opera-2027",
            "teatro-grande-opera-2026","opera-roma-season-2026-27",
            "petruzzelli-opera-2026","petruzzelli-opera-2027",
            "lirico-cagliari-opera-2027","bellini-catania-opera-2026-27",
            "puccini-torre-del-lago-2027","spoleto-tls-lirica-2026","chieti-marrucino-lirica-2026","modena-opera-2026-27","modena-teatro-opera-2026-27","giglio-lucca-opera-2026-27",
            "piacenza-opera-2026-27","reggio-valli-opera-2026-27",
            "jesi-don-pasquale-opera-2026","jesi-esecuzione-opera-2026",
            "jesi-nabucco-opera-2026","ancona-elisir-opera-2026",
            *("goldoni-livorno-"+k+"-2026-27" for k in ("dido","otello","elisir")),
            *("ferrara-"+k+"-opera-2026-27" for k in ("macbeth","barbiere","dido","clemenza","boccanegra"))):
        return []
    if (source_key=="teatro-grande-opera-2026" and
        urlsplit(url).path=="/it/stagioni/2026/cavalleria-rusticana-pagliacci"):
        from opera_atlas.brescia_detail_parser import parse_brescia_double_bill
        entries=parse_brescia_double_bill(html,url=url,works=registry.get("works",{}))
        return [{**{k:v for k,v in x.items() if k!="clock"},
                 "starts_at":official_local_time(x["date"],x["clock"])}
                for x in entries]
    if (source_key=="parma-opera-2027" and url==
            "https://teatroregioparma.it/spettacolo/piccolo-orso-e-la-montagna-di-ghiaccio/"):
        from opera_atlas.parma_family_opera import parse_family_opera
        title,composer,venue,rows=parse_family_opera(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(title)
                 and normalized(w["composer"])==normalized(composer)]
        if len(matches)!=1:return []
        work=matches[0]
        return [{"event_title":work["title"],"composer":work["composer"],
                 "date":day,"starts_at":official_local_time(day,clock),
                 "venue":venue} for day,clock in rows]
    if source_key in ("petruzzelli-opera-2026","petruzzelli-opera-2027"):
        from opera_atlas.petruzzelli_detail_parser import (parse_petruzzelli_detail,
            official_petruzzelli_other_year)
        # Match the official production h1, never a different work mentioned
        # in the recurring conversation/notice text of the page.
        from opera_atlas.petruzzelli_detail_parser import verified_work_heading
        known=[w for w in registry.get("works",{}).values()
               if verified_work_heading(html,title=w["title"],composer=w["composer"])]
        if len(known)!=1:return []
        work=known[0]
        year=int(source_key.rsplit("-",1)[-1])
        other=official_petruzzelli_other_year(html,url=url,season_year=year)
        if other is not None and int(other)>=2026:
            year=int(other)
        venue,raw=parse_petruzzelli_detail(
            html,url=url,title=work["title"],composer=work["composer"],
            season_year=year)
    elif source_key=="reggio-valli-opera-2026-27":
        from opera_atlas.reggio_opera_parser import parse_detail as reggio_detail
        heading,credit,venue,raw=reggio_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
    elif source_key=="piacenza-opera-2026-27":
        from opera_atlas.piacenza_opera_parser import parse_detail as piacenza_detail
        heading,credit,venue,raw=piacenza_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
    elif source_key=="giglio-lucca-opera-2026-27":
        from opera_atlas.lucca_opera_parser import parse_detail as lucca_detail
        heading,credit,venue,raw=lucca_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
    elif source_key=="modena-teatro-opera-2026-27":
        from opera_atlas.modena_teatro_parser import parse_detail as modena_detail
        heading,credit,venue,raw=modena_detail(html,url=url)
        work=resolve_work(registry,heading,credit)
        if work is None:return []
    elif source_key=="modena-opera-2026-27":
        from opera_atlas.modena_opera_parser import parse_detail as modena_detail
        heading,credit,venue,raw=modena_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
    elif source_key=="bellini-catania-opera-2026-27":
        from opera_atlas.catania_detail_parser import parse_detail as bellini_detail
        heading,credit,venue,raw=bellini_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
    elif source_key=="lirico-cagliari-opera-2027":
        from opera_atlas.cagliari_detail_parser import parse_detail as cagliari_detail
        heading,credit,venue,raw=cagliari_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
    elif source_key=="verdi-trieste-season-2026-27":
        from opera_atlas.trieste_detail_parser import parse_detail as trieste_detail
        heading,credit,venue,raw=trieste_detail(html,url=url)
        matches=[w for w in registry.get("works",{}).values()
                 if normalized(w["title"])==normalized(canonical_title(heading,credit))
                 and normalized(w["composer"])==normalized(credit)]
        if len(matches)!=1:return []
        work=matches[0]
    elif source_key=="opera-roma-season-2026-27":
        from opera_atlas.roma_detail_parser import parse_roma_detail
        work=heading_work(html,registry)
        if work is None:return []
        venue,raw=parse_roma_detail(html,url=url,title=work["title"],
                                    composer=work["composer"])
    elif source_key=="teatro-grande-opera-2026":
        from opera_atlas.brescia_detail_parser import parse_brescia_credited_detail
        title,composer,raw=parse_brescia_credited_detail(
            html,url=url,works=registry.get("works",{}))
        venue="Teatro Grande"
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in raw]
    elif source_key in ("carlo-felice-season-2026-27","donizetti-opera-2026","donizetti-opera-2027"):
        from opera_atlas.italian_detail_parser import parse_detail
        work=heading_work(html,registry)
        if work is None:return []
        venue,raw=parse_detail(html,source_key=source_key,url=url,
                               title=work["title"],composer=work["composer"])
    elif adapter is None:
        work=heading_work(html,registry)
        if work is None:return []
        raw=parse_national_showtimes(html,source_key=source_key,url=url,
                                     title=work["title"],composer=work["composer"])
        venue=(__import__("opera_atlas.national_detail_parser",fromlist=["fenice_primary_credits"]).fenice_primary_credits(html)[2]
               if source_key=="fenice-opera-2026-27" else
               {"parma-opera-2027":"Teatro Regio di Parma",
                "massimo-season-2026-27":"Teatro Massimo"}[source_key])
    else:
        slug=urlsplit(url).path.rstrip("/").split("/")[-1].removesuffix(".html")
        known=[work for work in registry.get("works",{}).values() if work.get("slug")==slug]
        if len(known)==1:
            work=known[0]
        elif not known and adapter=="arena":
            work=known_arena_edition_work(slug,registry)
            if work is None:return []
        else:
            return []
        raw=parse_showtimes(html,url=url,title=work["title"],
                            composer=work["composer"],adapter=adapter)
        venue="Teatro alla Scala" if adapter=="scala" else "Arena di Verona"
    return [{"event_title":work["title"],"composer":work["composer"],
             "date":day,"starts_at":official_local_time(day,hour),
             "venue":venue} for day,hour in raw]

def parse_authoritative_new_work_detail(item:dict,html:str,
                                        intelligence:dict)->list[dict]:
    """The official page must confirm both composer and individually dated shows."""
    matches=[w for w in intelligence.get("works",[])
             if w.get("candidate_id")==item["id"] and
                w.get("source_url")==item["official_url"] and
                w.get("source_key")==item["source_key"] and
                isinstance(w.get("synopsis"),str) and 45<=len(w["synopsis"])<=300]
    if len(matches)!=1:return []
    info=matches[0]
    adapter={"scala-season-2026-27":"scala",
             "arena-festival-2027":"arena"}.get(item["source_key"])
    if adapter is None and item["source_key"] not in (
            "fenice-opera-2026-27","parma-opera-2027","massimo-season-2026-27",
            "carlo-felice-season-2026-27","donizetti-opera-2026","donizetti-opera-2027",
            "teatro-grande-opera-2026"):
        return []
    if (item["source_key"]=="parma-opera-2027" and item["official_url"]==
            "https://teatroregioparma.it/spettacolo/piccolo-orso-e-la-montagna-di-ghiaccio/"):
        from opera_atlas.parma_family_opera import parse_family_opera
        title,composer,venue,rows=parse_family_opera(html,url=item["official_url"])
        if normalized(title)!=normalized(info["title"]) or normalized(composer)!=normalized(info["composer"]):
            raise ValueError("Parma family work mismatches independent authority")
    elif item["source_key"]=="teatro-grande-opera-2026":
        from opera_atlas.brescia_detail_parser import parse_brescia_detail
        venue="Teatro Grande"
        rows=parse_brescia_detail(html,url=item["official_url"],
                                  title=info["title"],composer=info["composer"])
    elif item["source_key"] in ("carlo-felice-season-2026-27","donizetti-opera-2026","donizetti-opera-2027"):
        from opera_atlas.italian_detail_parser import parse_detail
        venue,rows=parse_detail(html,source_key=item["source_key"],
                                url=item["official_url"],title=info["title"],
                                composer=info["composer"])
    elif adapter is None:
        heading=FirstHeading()
        heading.feed(html)
        if normalized(heading.first)!=normalized(info["title"]):
            raise ValueError("opera title mismatches official page heading")
        rows=parse_national_showtimes(html,source_key=item["source_key"],
                                     url=item["official_url"],title=info["title"],
                                     composer=info["composer"])
        venue=(__import__("opera_atlas.national_detail_parser",fromlist=["fenice_primary_credits"]).fenice_primary_credits(html)[2]
               if item["source_key"]=="fenice-opera-2026-27" else
               {"parma-opera-2027":"Teatro Regio di Parma",
                "massimo-season-2026-27":"Teatro Massimo"}[item["source_key"]])
    else:
        rows=parse_showtimes(html,url=item["official_url"],title=info["title"],
                             composer=info["composer"],adapter=adapter)
        venue="Teatro alla Scala" if adapter=="scala" else "Arena di Verona"
    return [{"event_title":info["title"],"composer":info["composer"],
             "date":day,"starts_at":official_local_time(day,hour),
             "venue":venue} for day,hour in rows]

def parse_official_parma_work_detail(url:str,html:str)->list[dict]:
    """Verify first-party Parma work credits and independently dated tickets.

    A work need not exist in the canonical registry before its official source
    can be researched; composer/title must be explicit, never URL-derived.
    """
    import re
    from opera_atlas.national_detail_parser import clean,parse_national_showtimes
    from opera_atlas.parma_family_opera import URL as FAMILY_URL,parse_family_opera
    if url==FAMILY_URL:
        title,composer,venue,rows=parse_family_opera(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in rows]
    target=urlsplit(url)
    if (target.scheme!="https" or target.hostname!="teatroregioparma.it"
        or target.username or target.password or target.port is not None
        or target.query or target.fragment
        or not re.fullmatch(r"/spettacolo/[a-z0-9-]+/",target.path)):
        raise ValueError("untrusted Parma opera detail")
    heading=FirstHeading()
    heading.feed(html)
    title=heading.first
    if not isinstance(title,str) or not 2<=len(title.strip())<=140:
        raise ValueError("missing official Parma work heading")
    text=clean(html)
    # The actual work information block follows a repeated "Spettacolo"
    # navigation label; other composers mentioned in the cast are not proof.
    section=text.rsplit("Spettacolo",1)[-1][:2800]
    if "Teatro Regio di Parma" not in section:
        raise ValueError("unverified Parma performance venue")
    credit=re.compile(
        r"(?i)\bmusica\s+"
        r"([A-ZÀ-Ž][\w'’.-]+(?:\s+[A-ZÀ-Ž][\w'’.-]+){1,5})"
        r"\s+(?=(?:Dramma|Opera|Commedia|Libretto|Melodramma|"
        r"Singspiel|Farsa|Oratorio|Tragedia)\b)")
    matches=credit.findall(section)
    if (len(matches)!=1 or
        len(re.findall(r"(?i)\bmusica\s+[A-ZÀ-Ž]",section))!=1):
        raise ValueError("missing or contradictory official Parma composer")
    composer=matches[0]
    dates=parse_national_showtimes(
        html,source_key="parma-opera-2027",url=url,
        title=title,composer=composer)
    return [{"event_title":title,"composer":composer,
             "venue":"Teatro Regio di Parma","date":day,
             "starts_at":official_local_time(day,clock)} for day,clock in dates]


def parse_official_massimo_work_detail(url:str,html:str)->list[dict]:
    """Read explicit Palermo first-party work/composer credits before authority research.

    The site exposes exact showtime cards and a dated season summary but new
    works cannot yet be matched to the canonical registry. Do not infer a
    composer from an URL, a performer credit, or an adjacent production.
    """
    import re
    from urllib.parse import urlsplit
    from opera_atlas.national_detail_parser import clean,parse_national_showtimes
    target=urlsplit(url)
    if (target.scheme!="https" or target.hostname!="www.teatromassimo.it"
        or target.username or target.password or target.port is not None
        or target.query or target.fragment
        or not re.fullmatch(r"/event/[a-z0-9-]+/",target.path)):
        raise ValueError("untrusted Palermo opera detail")
    heading=FirstHeading()
    heading.feed(html)
    title=heading.first
    if not isinstance(title,str) or not 2<=len(title.strip())<=140:
        raise ValueError("missing Palermo primary work heading")
    visible=clean(html)
    # The heading and its first-party credit must both be in the real
    # "Lo spettacolo" block, never in the navigation or artist biographies.
    section=visible.rsplit("Lo spettacolo",1)[-1][:1100]
    where=section.casefold().find(title.casefold())
    if where<0:
        raise ValueError("Palermo work title absent from performance section")
    credit=section[where+len(title):where+len(title)+400]
    # Stop at an independently labelled genre: otherwise a free-standing
    # musician name could swallow directors or character names as composer.
    pattern=(r"(?i)\bMusiche?\s+di\s+"
             r"([A-ZÀ-Ž][A-Za-zÀ-ÿ'’.-]+(?:\s+[A-ZÀ-Ž][A-Za-zÀ-ÿ'’.-]+){1,4})"
             r"\s+(?=(?:Dramma|Commedia|Singspiel|Melodramma|Opera|Tragedia|"
             r"Oratorio|Farsa|Direttore|Regia)\b)")
    credits=re.findall(pattern,credit)
    # Every labelled composer mention in this bounded primary block must
    # resolve to the same single independently credited identity.
    if len(re.findall(r"(?i)\bMusiche?\s+di\b",credit))!=1:
        raise ValueError("conflicting Palermo composer credits")
    if len(credits)!=1:
        raise ValueError("missing or ambiguous labelled Palermo composer")
    composer=credits[0]
    dates=parse_national_showtimes(
        html,source_key="massimo-season-2026-27",url=url,
        title=title,composer=composer)
    return [{"event_title":title,"composer":composer,
             "venue":"Teatro Massimo","date":day,
             "starts_at":official_local_time(day,hour)} for day,hour in dates]


def parse_source_credited_opera_detail(source_key:str,url:str,html:str)->list[dict]:
    if source_key=="camogli-spazio-musica-rolling":
        from opera_atlas.camogli_opera import parse_detail
        title,composer,venue,day,clock=parse_detail(html,url=url,registry=None)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}]
    from opera_atlas.milano_lirica import SOURCES as MILANO_SOURCES, parse_detail as milano_detail
    if source_key in MILANO_SOURCES:
        title,composer,venue,recite=milano_detail(source_key,url,html)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    """Carry source composer evidence to independent authority research."""
    from opera_atlas.new_regional_opera import SOURCES, parse_detail
    if source_key in SOURCES:
        from scripts.publish_catalog_v2 import REGISTRY
        import json
        registry=json.loads(REGISTRY.read_text(encoding="utf-8"))
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for title,composer,venue,day,clock in parse_detail(source_key,url,html,registry)]
    from opera_atlas.donizetti_preview_2027 import KEYS as preview_keys,URL as preview_url,parse_work
    if source_key=="regio-torino-rolling-opera":
        from opera_atlas.regio_rolling_opera import parse_detail
        title,composer,venue,dates=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in dates]
    if source_key in preview_keys and url==preview_url:
        title,composer,venue,dates=parse_work(html,source_key=source_key,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)} for day,clock in dates]
    if source_key=="lecce-politeama-opera-2026":
        from opera_atlas.lecce_politeama_parser import parse_detail
        title,composer,venue,dates=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in dates]
    if source_key=="mantova-sociale-rolling-opera":
        from opera_atlas.mantova_sociale_opera import parse_detail
        title,composer,venue,dates=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in dates]
    if source_key=="cosenza-rendano-rolling-opera":
        from opera_atlas.cosenza_rendano_opera import parse_detail
        title,composer,venue,dates=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in dates]
    if source_key=="messina-vittorio-opera-2026-27":
        from opera_atlas.messina_opera_parser import parse_detail
        title,composer,venue,dates=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in dates]
    if source_key=="vicenza-olimpico-rolling-opera":
        from opera_atlas.vicenza_olimpico_opera import parse_detail
        title,composer,venue,dates=parse_detail(html,url=url,festival_venues=True)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in dates]
    if source_key=="sabbioneta-antica-rolling-opera":
        from opera_atlas.sabbioneta_antica_opera import parse_detail
        title,composer,venue,dates=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in dates]
    if source_key in ['taormina-arte-rolling-opera','taormina-opera-festival-rolling','taormina-fondazione-rolling-opera']:
        from opera_atlas.taormina_multi_source import parse_detail
        title,composer,venue,dates=parse_detail(source_key,html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in dates]
    if source_key=="cosenza-inprimafila-rolling-opera":
        from opera_atlas.cosenza_inprimafila_opera import parse_detail,parse_season_summary
        if "/stagione-lirica-" in url:
            productions=parse_season_summary(html,url=url)
            return [{"event_title":title,"composer":composer,"venue":venue,
                     "date":day,"starts_at":official_local_time(day,clock)}
                    for title,composer,venue,dates in productions for day,clock in dates]
        title,composer,venue,dates=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in dates]
    if source_key=="napoli-san-carlo-rolling-opera":
        from opera_atlas.napoli_san_carlo import parse_detail
        title,composer,venue,dates=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in dates]
    if source_key=="pesaro-rof-2026":
        from opera_atlas.pesaro_rof import parse_detail
        title,composer,venue,rows=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in rows]
    if source_key=="martina-valle-itria-2026":
        from opera_atlas.martina_valle_itria import parse_detail
        title,composer,venue,rows=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in rows]
    if source_key=="trapani-luglio-musicale-2026":
        from opera_atlas.trapani_luglio_opera import parse_detail
        title,composer,venue,rows=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in rows]
    if source_key=="lecce-apollo-pinocchio-2026":
        # Carry directly credited contemporary opera evidence independently
        # of whether the canonical work is already in the registry.
        from opera_atlas.lecce_apollo_parser import parse_detail
        title,composer,venue,rows=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in rows]
    if source_key=="haydn-rolling-opera":
        from opera_atlas.haydn_rolling_opera import parse_detail
        title,composer,venue,rows=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in rows]
    if source_key=="asti-alfieri-rolling-opera":
        from opera_atlas.asti_alfieri_parser import parse_detail
        title,composer,venue,recite=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="savona-giocosa-rolling-opera":
        from opera_atlas.savona_opera_giocosa_parser import parse_homepage
        return [{"event_title":row["title"],"composer":row["composer"],
                 "venue":row["venue"],"date":row["date"],
                 "starts_at":official_local_time(row["date"],row["time"])}
                for row in parse_homepage(html,url=url)]
    if source_key=="sassari-de-carolis-rolling-opera":
        from opera_atlas.sassari_future_parser import parse_detail
        title,composer,venue,recite=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]

    if source_key=="rovigo-sociale-opera-2026-27":
        from opera_atlas.rovigo_traviata_official import OFFICIAL_URLS,parse_official_traviata
        if url in OFFICIAL_URLS:
            return [{"event_title":title,"composer":composer,
                     "venue":venue,"date":day,
                     "starts_at":official_local_time(day,clock)}
                    for title,composer,venue,day,clock
                    in parse_official_traviata(html,url=url)]
    if source_key in (
        "jesi-don-pasquale-opera-2026","jesi-esecuzione-opera-2026",
        "jesi-nabucco-opera-2026","ancona-elisir-opera-2026"):
        from opera_atlas.marche_2026_parser import read_program
        title,composer,venue,recite,parts=read_program(
            html,source_key=source_key,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="goldoni-livorno-rolling-lirica":
        from opera_atlas.livorno_future_parser import parse_detail
        title,composer,venue,recite=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key.startswith("goldoni-livorno-") and source_key.endswith("-2026-27"):
        from opera_atlas.livorno_opera_parser import parse_detail
        title,composer,venue,recite=parse_detail(html,url=url,source_key=source_key)
        return [{"event_title":title,"composer":composer,
                 "venue":venue,"date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key.startswith("ferrara-") and source_key.endswith("-opera-2026-27"):
        from opera_atlas.ferrara_regional_parser import production
        title,composer,venue,recite=production(html,source_key=source_key,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    # New regional first-party adapters must also resolve previously unknown
    # operas. The canonical-work parser intentionally returns no evidence
    # until the work already exists in Atlas; these exact-source adapters
    # independently verify title, credited composer, physical venue, and
    # complete public performance clocks before authority reconciliation.
    regional_adapters={
        "pisa-verdi-opera-2026-27": "pisa",
        "filarmonico-verona-opera-2027": "verona",
        "filarmonico-verona-rolling-opera": "verona_rolling",
        "salerno-verdi-opera-2026": "salerno",
        "salerno-verdi-rolling-opera": "salerno_rolling",
        "macerata-festival-2027": "macerata",
        "macerata-festival-rolling": "macerata_rolling",
        "coccia-novara-opera-2027": "novara",
        "coccia-novara-rolling-opera": "novara_rolling",
        "ravenna-alighieri-cherubini-2027": "ravenna",
        "ravenna-cherubini-rolling-opera": "ravenna_rolling",
    }
    if source_key in regional_adapters:
        from opera_atlas.pisa_opera_parser import parse_detail as pisa_detail
        from opera_atlas.verona_filarmonico_parser import parse_detail as verona_detail
        from opera_atlas.verona_rolling_opera import parse_detail as verona_rolling_detail
        from opera_atlas.salerno_opera_parser import parse_detail as salerno_detail
        from opera_atlas.salerno_future_parser import parse_detail as salerno_rolling_detail
        from opera_atlas.macerata_opera_parser import parse_detail as macerata_detail
        from opera_atlas.macerata_future_parser import parse_detail as macerata_rolling_detail
        from opera_atlas.novara_coccia_parser import parse_detail as novara_detail
        from opera_atlas.novara_future_parser import parse_detail as novara_rolling_detail
        from opera_atlas.ravenna_cherubini_parser import parse_detail as ravenna_detail
        from opera_atlas.ravenna_future_parser import parse_detail as ravenna_rolling_detail
        parser={
            "pisa":pisa_detail,"verona":verona_detail,"verona_rolling":verona_rolling_detail,
            "salerno":salerno_detail,"salerno_rolling":salerno_rolling_detail,"macerata":macerata_detail,"macerata_rolling":macerata_rolling_detail,
            "novara":novara_detail,"novara_rolling":novara_rolling_detail,"ravenna":ravenna_detail,"ravenna_rolling":ravenna_rolling_detail,
        }[regional_adapters[source_key]]
        title,composer,venue,recite=parser(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="reggio-valli-opera-2026-27":
        from opera_atlas.reggio_opera_parser import parse_detail as reggio_detail
        title,composer,venue,recite=reggio_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,hour)}
                for day,hour in recite]
    if source_key=="piacenza-opera-2026-27":
        from opera_atlas.piacenza_opera_parser import parse_detail as piacenza_detail
        title,composer,venue,recite=piacenza_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,hour)}
                for day,hour in recite]
    if source_key=="giglio-lucca-opera-2026-27":
        from opera_atlas.lucca_opera_parser import parse_detail as lucca_detail
        title,composer,venue,recite=lucca_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,hour)}
                for day,hour in recite]
    if source_key=="modena-teatro-opera-2026-27":
        from opera_atlas.modena_teatro_parser import parse_detail as modena_detail
        title,composer,venue,recite=modena_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,hour)}
                for day,hour in recite]
    if source_key=="modena-opera-2026-27":
        from opera_atlas.modena_opera_parser import parse_detail as modena_detail
        title,composer,venue,recite=modena_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,hour)}
                for day,hour in recite]
    if source_key=="bellini-catania-opera-2026-27":
        from opera_atlas.catania_season_brochure import brochure_url, parse_brochure
        if brochure_url(url):
            return [{"event_title":title,"composer":composer,"venue":venue,
                     "date":day,"starts_at":official_local_time(day,hour)}
                    for title,composer,venue,day,hour in parse_brochure(html,url=url)]
        from opera_atlas.catania_detail_parser import parse_detail as bellini_detail
        title,composer,venue,recite=bellini_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,hour)}
                for day,hour in recite]
    if source_key=="lirico-cagliari-opera-2027":
        from opera_atlas.cagliari_detail_parser import parse_detail as cagliari_detail
        title,composer,venue,recite=cagliari_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,hour)}
                for day,hour in recite]
    if source_key=="verdi-trieste-season-2026-27":
        from opera_atlas.trieste_detail_parser import parse_detail as trieste_detail
        title,composer,venue,recite=trieste_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,hour)}
                for day,hour in recite]
    if source_key=="opera-roma-season-2026-27":
        from opera_atlas.roma_detail_parser import parse_roma_credited_detail
        title,composer,venue,dates=parse_roma_credited_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,hour)}
                for day,hour in dates]
    if source_key in ("donizetti-opera-2026","donizetti-opera-2027"):
        from opera_atlas.donizetti_credited_detail import parse_credited_detail
        title,composer,venue,recite=parse_credited_detail(html,url=url,source_key=source_key)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in recite]
    if source_key=="arena-festival-2027":
        # Unknown Arena works need first-party title, genre, music credit
        # and venue, not a match to a previously catalogued URL slug.
        import re
        from opera_atlas.national_detail_parser import clean
        from opera_atlas.credited_work import name_after,identity
        from opera_atlas.donizetti_credited_detail import BlockLines
        from scripts.discover_season_indexes import eligible
        target=urlsplit(url)
        if (target.scheme!="https" or target.hostname!="www.arena.it"
                or target.username or target.password or target.port is not None
                or target.query or target.fragment or not eligible(source_key,url)):
            raise ValueError("unapproved Arena detail")
        heading=FirstHeading()
        heading.feed(html)
        title=heading.first
        if not title:
            raise ValueError("missing Arena production heading")
        visible=clean(html)
        before=visible.split("Prossimi spettacoli",1)[0]
        offset=before.find(title)
        if offset<0:
            raise ValueError("Arena production heading missing from primary section")
        primary=before[offset+len(title):]
        if (not re.search(r"(?i)\b(?:opera lirica|opera in \w+ atti|melodramma|dramma lirico|opera)\b",primary)
                or re.search(r"(?i)\b(?:balletto|concerto|musical|gala|riduzione|scuole)\b",primary)
                or "Arena di Verona" not in primary):
            raise ValueError("unverified Arena opera genre or venue")
        blocks=BlockLines()
        blocks.feed(html)
        blocks.close()
        try:
            start=blocks.lines.index(title)
            end=blocks.lines.index("Prossimi spettacoli",start+1)
        except ValueError as exc:
            raise ValueError("Arena primary production section missing") from exc
        credits=[]
        for line in blocks.lines[start+1:end]:
            match=re.fullmatch(r"(?i)Musica\s+di\s+(.+)",line)
            if match:
                name=name_after(match[1],0)
                if name==match[1].rstrip("."):
                    credits.append(name)
        if len(credits)!=1:
            raise ValueError("Arena composer credit missing or ambiguous")
        title,composer=identity(title,credits[0],None)
        dates=parse_showtimes(html,url=url,title=title,composer=composer,adapter="arena")
        return [{"event_title":title,"composer":composer,"venue":"Arena di Verona",
                 "date":day,"starts_at":official_local_time(day,hour)} for day,hour in dates]
    if source_key=="scala-season-2026-27":
        from opera_atlas.scala_credited_detail import parse_scala_credited_opera
        title,composer,recite=parse_scala_credited_opera(html,url=url)
        return [{"event_title":title,"composer":composer,
                 "date":day,"starts_at":official_local_time(day,hour),
                 "venue":"Teatro alla Scala"} for day,hour in recite]
    if source_key in ("petruzzelli-opera-2026","petruzzelli-opera-2027"):
        from opera_atlas.petruzzelli_detail_parser import (extract_official_petr_opera,
            official_petruzzelli_other_year)
        year=int(source_key.rsplit("-",1)[-1])
        other=official_petruzzelli_other_year(html,url=url,season_year=year)
        if other is not None and int(other)>=2026:
            year=int(other)
        title,composer,venue,recite=extract_official_petr_opera(
            html,url=url,season_year=year)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,hour)}
                for day,hour in recite]
    if source_key in ("bologna-comunale-opera-2026","bologna-comunale-opera-2027"):
        from opera_atlas.bologna_detail_parser import parse_detail
        title,composer,venue,recite=parse_detail(html,url=url)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)} for day,clock in recite]
    if source_key=="fenice-opera-2026-27":
        if urlsplit(url).hostname!="www.teatrolafenice.it":
            return []
        from opera_atlas.national_detail_parser import fenice_primary_credits
        title,composer,venue=fenice_primary_credits(html)
        days=parse_national_showtimes(html,source_key=source_key,url=url,
                                     title=title,composer=composer)
        return [{"event_title":title,"composer":composer,"venue":venue,
                 "date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in days]
    if source_key=="parma-opera-2027":
        return parse_official_parma_work_detail(url,html)
    if source_key=="massimo-season-2026-27":
        return parse_official_massimo_work_detail(url,html)
    if source_key!="carlo-felice-season-2026-27":
        return []
    from opera_atlas.italian_detail_parser import extract_source_credited_carlo_felice
    title,composer,venue,recite=extract_source_credited_carlo_felice(
        html,url=url)
    return [{"event_title":title,"composer":composer,
             "date":day,"starts_at":official_local_time(day,hour),
             "venue":venue} for day,hour in recite]


def selected_candidates(candidates:dict,*,today:date|None=None)->list[dict]:
    if candidates.get("schema_version")!=1 or not isinstance(candidates.get("candidates"),list):
        raise ValueError("invalid discovery candidate registry")
    allowed={x["key"]:x for x in validate_config(json.loads(CONFIG.read_text(encoding="utf-8")))
             if x["access_status"]=="approved"}
    possible=[]
    from opera_atlas.reobservations import valid_observation
    by_id={row["id"]:row for row in candidates["candidates"]}
    for x in candidates["candidates"]:
        if x.get("status")!="needs_review":continue
        if x.get("reobserves") and not valid_observation(x,by_id):continue
        key=x.get("source_key")
        source=allowed.get(key)
        if source is None:continue
        url=urlsplit(x.get("official_url",""))
        parent=urlsplit(source["official_url"])
        municipal_spoleto=False
        if key=="spoleto-tls-lirica-2026":
            from opera_atlas.spoleto_municipal_parser import URL as municipal
            municipal_spoleto=(x["official_url"]==municipal)
        if (url.scheme!="https" or
            (url.hostname!=parent.hostname and not municipal_spoleto)
            or not eligible(key,x["official_url"]) or url.port is not None
            or (url.query and key not in {"sassari-de-carolis-opera-2026",
                                        "sassari-de-carolis-rolling-opera",
                                        "lecce-politeama-opera-2026"})
            or url.fragment or url.username or url.password):continue
        possible.append(x)
    possible.sort(key=lambda x:x["id"])
    if not possible:return []
    # Prioritize candidates we can already recognize deterministically:
    # they can become published productions on this very same execution.
    registry=json.loads(REGISTRY.read_text(encoding="utf-8"))
    known_slugs={work["slug"] for work in registry["works"].values()}
    recognized=[]
    other=[]
    for item in possible:
        path=urlsplit(item["official_url"]).path.rstrip("/").split("/")[-1]
        slug=(urlsplit(item["official_url"]).path.rstrip("/").split("/")[-2]
              if item["source_key"]=="donizetti-opera-2026" and
                 __import__("re").fullmatch(r"20\d{2}-\d{2}-\d{2}",path)
              else path).removesuffix(".html")
        if (item["source_key"] in ("scala-season-2026-27","arena-festival-2027")
            and (slug in known_slugs or
                 (item["source_key"]=="arena-festival-2027" and
                  known_arena_edition_work(slug,registry) is not None))):
            recognized.append(item)
        else:
            other.append(item)
    # Every theatre receives one first-pass opportunity per day (up to
    # MAX_PAGES sources), rather than allowing a dense Scala index to take
    # every slot. Within each category advance by one position per day.
    ordinal=(today or date.today()).toordinal()
    def rotate(items):
        if not items:return []
        offset=ordinal%len(items)
        return items[offset:]+items[:offset]
    recognized=rotate(recognized)
    other=rotate(other)
    from scripts.auto_work_research import preverified_work_material
    prepared=preverified_work_material()
    # An original, source-bound editorial seed is also a completed candidate
    # card, even before it enters the published site/ JSON. Otherwise the
    # first-party new-opera pipeline can starve its own most actionable works
    # behind a national backlog of unstructured historic links.
    seed_path=ROOT/"data"/"verified-work-authority-seeds.json"
    seed_doc=json.loads(seed_path.read_text(encoding="utf-8"))
    if seed_doc.get("schema_version")!=1 or not isinstance(seed_doc.get("works"),list):
        raise ValueError("invalid official candidate seed registry")
    from scripts.publish_work_editorial import validate_history
    seeded_urls=set()
    for seed in seed_doc["works"]:
        key,url=seed.get("source_key"),seed.get("source_url")
        if (key in allowed and isinstance(url,str)
                and eligible(key,url)
                and urlsplit(url).hostname==urlsplit(allowed[key]["official_url"]).hostname
                and isinstance(seed.get("title"),str) and seed["title"].strip()
                and isinstance(seed.get("composer"),str) and seed["composer"].strip()
                and isinstance(seed.get("synopsis"),str)
                and 45<=len(seed["synopsis"].strip())<=300
                and validate_history(seed.get("history"))):
            seeded_urls.add((key,url))
    def has_card(item):
        if (item["source_key"],item["official_url"]) in seeded_urls:
            return True
        parts=urlsplit(item["official_url"]).path.rstrip("/").split("/")
        slug=(parts[-2] if item["source_key"]=="donizetti-opera-2026"
              and __import__("re").fullmatch(r"20\d{2}-\d{2}-\d{2}",parts[-1])
              else parts[-1]).removesuffix(".html")
        return slug in prepared
    # Reserve up to two fast-path slots for already sourced new operas;
    # rotate the remaining unknowns rather than starving them indefinitely.
    ready=[x for x in other if has_card(x)]
    unexplored=[x for x in other if not has_card(x)]
    other=ready[:2]+unexplored+ready[2:]
    reserved=min(4,len(other)) if recognized else min(MAX_PAGES,len(other))
    target_known=min(len(recognized),MAX_PAGES-reserved)
    target_other=min(len(other),MAX_PAGES-target_known)
    target_known=min(len(recognized),MAX_PAGES-target_other)
    selected=[]
    seen_ids=set()
    counts={"known":0,"other":0}
    per_source={}
    def take(item,kind,limit):
        source=item["source_key"]
        if (item["id"] in seen_ids or counts[kind]>=limit or
                per_source.get(source,0)>=MAX_PER_SOURCE):
            return False
        seen_ids.add(item["id"])
        per_source[source]=per_source.get(source,0)+1
        selected.append(item)
        counts[kind]+=1
        return True
    sources=sorted({x["source_key"] for x in recognized+other})
    # One candidate per source where feasible; prefer recognizable pages,
    # but respect the separate unknown-work quota.
    for source in sources:
        if len(selected)>=MAX_PAGES:break
        for kind,items,limit in (("known",recognized,target_known),
                                 ("other",other,target_other)):
            item=next((x for x in items if x["source_key"]==source
                       and x["id"] not in seen_ids),None)
            if item is not None and take(item,kind,limit):break
    for kind,items,limit in (("known",recognized,target_known),
                             ("other",other,target_other)):
        for item in items:
            if counts[kind]>=limit:break
            take(item,kind,limit)
    return selected

def collect(candidates:dict,previous:dict,*,network_enabled:bool,
            fetcher=fetch_official_html,today:date|None=None,
            pause=None,reusable:dict|None=None):
    from opera_atlas.controlled_fetch import scoped_robots_fetcher
    fetcher=scoped_robots_fetcher(fetcher)
    if previous.get("schema_version")!=1 or not isinstance(previous.get("evidence"),list):
        raise ValueError("invalid previous evidence")
    retained={x["candidate_id"]:x.copy() for x in previous["evidence"]}
    chosen=selected_candidates(candidates,today=today)
    registry=json.loads(REGISTRY.read_text(encoding="utf-8"))
    from scripts.auto_work_research import OUT as RESEARCH
    intelligence=(json.loads(RESEARCH.read_text(encoding="utf-8"))
                  if RESEARCH.exists() else {"schema_version":1,"works":[]})
    sources={x["key"]:x for x in validate_config(json.loads(CONFIG.read_text(encoding="utf-8")))}
    health=[]
    # The same official season programme may yield several distinct opera
    # candidates (Jesi, Ancona, Livorno). Reuse its *verified fetched bytes*
    # within this single scan, keyed by source policy ID and exact URL;
    # never cache failed fetches or share across different source policies.
    fetched_pages={}
    distinct_fetches=0
    repeated_pages=0
    # Network pacing is injected only by the production CLI; unit tests use
    # deterministic mocked page fetchers and never wait or perform HTTP.
    pause=pause or (lambda seconds:None)
    db=connect()
    try:
        migrate(db)
        for index,item in enumerate(chosen):
            source=sources[item["source_key"]]
            # Reuse only exact successful evidence collected earlier in this
            # runner. The selection budget and per-source order stay intact.
            if network_enabled and reusable:
                record=reusable.get(item["id"],{})
                evidence=retained.get(item["id"])
                if reusable_detail(record,item,source,evidence):
                    health.append({**record["outcome"],"reused_in_run":True,
                                   "observed_at":evidence["checked_at"]})
                    continue
            # Rate-limit actual network requests only; an in-memory,
            # source-scoped cache hit does not contact the official host.
            reference=retained.get(item["id"])
            try:
                if not network_enabled:raise AccessDenied("network disabled")
                source_origin=source["official_url"]
                if item["source_key"]=="matera-guerrieri-rolling-opera":
                    from opera_atlas.matera_camu_rolling import GUERRIERI_ORIGIN, guerrieri_detail_url
                    if guerrieri_detail_url(item["official_url"]):
                        source_origin=GUERRIERI_ORIGIN
                if item["source_key"]=="spoleto-tls-lirica-2026":
                    from opera_atlas.spoleto_municipal_parser import URL,ORIGIN
                    if item["official_url"]==URL:
                        source_origin=ORIGIN
                db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",
                           (source_origin,))
                source_id=db.execute("SELECT id FROM sources WHERE official_url=?",
                                     (source_origin,)).fetchone()["id"]
                key=(source_id,item["official_url"])
                page=fetched_pages.get(key)
                if page is None:
                    if distinct_fetches:
                        pause(REQUEST_GAP_SECONDS)
                    page=fetcher(db,source_id=source_id,url=item["official_url"],network_enabled=True)
                    fetched_pages[key]=page
                    distinct_fetches+=1
                else:
                    repeated_pages+=1
                if item["source_key"]=="haydn-rolling-opera":
                    from opera_atlas.haydn_composite import parse as parse_haydn_programme
                    programme=parse_haydn_programme(page.html,item["official_url"])
                    if programme:
                        facts=[{"event_title":p["title"],"composer":p["composer"],"venue":programme["venue"],
                                "date":programme["day"],"starts_at":official_local_time(programme["day"],programme["clock"])} for p in programme["parts"]]
                        retained[item["id"]]={"candidate_id":item["id"],"source_key":item["source_key"],
                            "source_url":item["official_url"],"content_sha256":page.sha256,
                            "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "status":"needs_program_review","program_heading":programme["heading"],
                            "program_heading_source_url":item["official_url"],"program_components":programme["parts"],
                            "haydn_composite_signature":programme["signature"],"event_facts":facts}
                        health.append({"candidate_id":item["id"],"outcome":"verified_composite_program","rows":len(facts)})
                        continue
                from opera_atlas.rovigo_public_calendar import KEYS as rovigo_keys, event_slug, parse_event
                if item["source_key"] in rovigo_keys and event_slug(item["official_url"]) and page.html.lstrip().startswith("{"):
                    components,venue,dates=parse_event(page.html,item["official_url"],registry,source_key=item["source_key"])
                    facts=[{"event_title":title,"composer":composer,"venue":venue,
                            "date":day,"starts_at":official_local_time(day,clock)}
                           for title,composer in components for day,clock in dates]
                    composite=len(components)>1
                    retained[item["id"]]={
                        "candidate_id":item["id"],"source_key":item["source_key"],
                        "source_url":item["official_url"],"content_sha256":page.sha256,
                        "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "status":"needs_program_review" if composite else "needs_editorial_review",
                        "event_facts":facts,
                        **({"program_heading":" / ".join(t+" di "+c for t,c in components),
                            "program_heading_source_url":item["official_url"],
                            "program_components":[{"title":t,"composer":c} for t,c in components]} if composite else {})}
                    health.append({"candidate_id":item["id"],"outcome":"facts_found","rows":len(facts)})
                    continue
                if item["source_key"]=="puccini-torre-del-lago-2027":
                    from opera_atlas.puccini_festival_parser import (
                        TRITTICO_URL,TICKET_URL,parse_trittico)
                    if item["official_url"]==TRITTICO_URL:
                        ticket_key=(source_id,TICKET_URL)
                        ticket=fetched_pages.get(ticket_key)
                        if ticket is None:
                            if distinct_fetches:pause(REQUEST_GAP_SECONDS)
                            ticket=fetcher(db,source_id=source_id,url=TICKET_URL,network_enabled=True)
                            fetched_pages[ticket_key]=ticket
                            distinct_fetches+=1
                        else:
                            repeated_pages+=1
                        components,venue,dates=parse_trittico(
                            page.html,ticket.html,url=TRITTICO_URL,ticket_url=TICKET_URL)
                        heading=" / ".join(x["title"]+" di "+x["composer"] for x in components)
                        facts=[{"event_title":x["title"],"composer":x["composer"],
                                "venue":venue,"date":day,"starts_at":official_local_time(day,hour)}
                               for day,hour in dates for x in components]
                        retained[item["id"]]={
                            "candidate_id":item["id"],"source_key":item["source_key"],
                            "source_url":TRITTICO_URL,"content_sha256":page.sha256,
                            "official_schedule_evidence_url":TICKET_URL,
                            "official_schedule_sha256":ticket.sha256,
                            "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "status":"needs_program_review","program_heading":heading,
                            "program_heading_source_url":TRITTICO_URL,
                            "program_components":components,"event_facts":facts}
                        health.append({"candidate_id":item["id"],
                            "outcome":"verified_composite_program","rows":len(facts),
                            "program_recite":len(dates)})
                        continue
                if item["source_key"]=="vicenza-olimpico-rolling-opera":
                    from opera_atlas.vicenza_orfeo_2026 import (
                        URL as ORFEO_URL, PRESS_URL as ORFEO_PRESS,
                        verified_calendar as verified_orfeo)
                    if item["official_url"]==ORFEO_URL:
                        # Second official page establishes opera genre and the
                        # actual location outside Teatro Olimpico. It is not
                        # a generic Event fallback or a synthetic 2026 date.
                        press_key=(source_id,ORFEO_PRESS)
                        press=fetched_pages.get(press_key)
                        if press is None:
                            if distinct_fetches:pause(REQUEST_GAP_SECONDS)
                            press=fetcher(db,source_id=source_id,
                                url=ORFEO_PRESS,network_enabled=True)
                            fetched_pages[press_key]=press
                            distinct_fetches+=1
                        else:
                            repeated_pages+=1
                        try:
                            facts=verified_orfeo(
                                page.html,press.html,source_key=item["source_key"],
                                source_url=item["official_url"])
                        except ValueError as exc:
                            health.append({
                                "candidate_id":item["id"],
                                "outcome":"unavailable_or_unstructured",
                                "reason":"no_verified_showtimes",
                                "diagnostic":["official_orfeo_press:"+str(exc)[:120]],
                                "rows":0})
                            continue
                        from scripts.publish_work_posters import extract_official_poster
                        image=extract_official_poster(
                            page.html,item["official_url"],"L'Orfeo",
                            verified_event_page=True)
                        retained[item["id"]]={
                            "candidate_id":item["id"],
                            "source_key":item["source_key"],
                            "source_url":item["official_url"],
                            "content_sha256":page.sha256,
                            "official_schedule_evidence_url":ORFEO_PRESS,
                            "official_schedule_sha256":press.sha256,
                            "checked_at":datetime.now(timezone.utc).isoformat(
                                timespec="seconds"),
                            "status":"needs_editorial_review",
                            "event_facts":facts,
                            **({"poster_evidence":image} if image else {})}
                        health.append({"candidate_id":item["id"],
                                       "outcome":"verified_first_party_press",
                                       "rows":len(facts)})
                        continue
                if item["source_key"]=="vicenza-olimpico-rolling-opera":
                    from opera_atlas.vicenza_olimpico_opera import (
                        TICKETING,parse_detail)
                    try:
                        # Prefer independently verified article edition.
                        # Offsite/genre failures must not fetch an unrelated
                        # ticket office or be reattributed to Teatro Olimpico.
                        parse_detail(page.html,url=item["official_url"],festival_venues=True)
                    except ValueError as initial:
                        if not str(initial).startswith("Vicenza official festival year missing or conflicting"):
                            pass  # Generic strict parser records its own reason below.
                        else:
                            # When WordPress omits edition metadata, corroborate
                            # every showtime against the same operator's official
                            # dated ticket-office listing through robots-gated fetch.
                            ticket_key=(source_id,TICKETING)
                            ticket=fetched_pages.get(ticket_key)
                            reviewed=False
                            try:
                                if ticket is None:
                                    if distinct_fetches:pause(REQUEST_GAP_SECONDS)
                                    ticket=fetcher(db,source_id=source_id,
                                        url=TICKETING,network_enabled=True)
                                    fetched_pages[ticket_key]=ticket
                                    distinct_fetches+=1
                                else:
                                    repeated_pages+=1
                                title,composer,venue,shows=parse_detail(
                                    page.html,url=item["official_url"],
                                    ticketing_html=ticket.html,festival_venues=True)
                                facts=[{"event_title":title,"composer":composer,
                                        "venue":venue,"date":day,
                                        "starts_at":official_local_time(day,clock)}
                                       for day,clock in shows]
                            except (ValueError,AccessDenied,FetchUnavailable) as live_error:
                                # A frozen, explicitly reviewed 2026 official
                                # ticket snapshot is available for two *exact*
                                # archived operas, not future generalizations.
                                # It still checks every fact against the live
                                # first-party detail, without inventing a venue.
                                from opera_atlas.vicenza_reviewed_2026 import verified_calendar
                                try:
                                    facts=verified_calendar(
                                        page.html,source_key=item["source_key"],
                                        source_url=item["official_url"])
                                    reviewed=True
                                except ValueError as reviewed_error:
                                    health.append({
                                        "candidate_id":item["id"],
                                        "outcome":"unavailable_or_unstructured",
                                        "reason":"no_verified_showtimes",
                                        "diagnostic":[
                                            "official_ticket_calendar:"+str(live_error)[:100],
                                            "reviewed_calendar:"+str(reviewed_error)[:100]],
                                        "rows":0})
                                    continue
                                title=facts[0]["event_title"]
                            from scripts.publish_work_posters import extract_official_poster
                            image=extract_official_poster(
                                page.html,item["official_url"],title,
                                verified_event_page=True)
                            retained[item["id"]]={
                                "candidate_id":item["id"],
                                "source_key":item["source_key"],
                                "source_url":item["official_url"],
                                "content_sha256":page.sha256,
                                "official_schedule_evidence_url":TICKETING,
                                **({"official_schedule_sha256":ticket.sha256}
                                   if not reviewed else {}),
                                **({"calendar_provenance":
                                        "reviewed_first_party_2026_ticket_office"}
                                   if reviewed else {}),
                                "checked_at":datetime.now(timezone.utc).isoformat(
                                    timespec="seconds"),
                                "status":"needs_editorial_review",
                                "event_facts":facts,
                                **({"poster_evidence":image} if image else {})}
                            health.append({"candidate_id":item["id"],
                                           "outcome":("reviewed_first_party_2026_ticket_office"
                                                      if reviewed else
                                                      "verified_first_party_ticket_calendar"),
                                           "rows":len(facts)})
                            continue
                if item["source_key"]=="bellini-catania-opera-2026-27":
                    from opera_atlas.catania_press_calendar import (
                        press_url,parse_press_calendar)
                    release=press_url(item["official_url"])
                    if release is not None:
                        # The official event metadata lists a date range but
                        # not the individual clocks. Independently fetch the
                        # official theater press calendar through the same
                        # robots-gated source and require exact event pairing.
                        release_key=(source_id,release)
                        release_page=fetched_pages.get(release_key)
                        if release_page is None:
                            if distinct_fetches:
                                pause(REQUEST_GAP_SECONDS)
                            release_page=fetcher(
                                db,source_id=source_id,url=release,network_enabled=True)
                            fetched_pages[release_key]=release_page
                            distinct_fetches+=1
                        else:
                            repeated_pages+=1
                        title,composer,venue,shows=parse_press_calendar(
                            page.html,release_page.html,event_url=item["official_url"],
                            news_url=release)
                        facts=[{"event_title":title,"composer":composer,
                                "venue":venue,"date":day,
                                "starts_at":official_local_time(day,clock)}
                               for day,clock in shows]
                        from scripts.publish_work_posters import extract_official_poster
                        image=extract_official_poster(
                            page.html,item["official_url"],title)
                        retained[item["id"]]={
                            "candidate_id":item["id"],"source_key":item["source_key"],
                            "source_url":item["official_url"],
                            "content_sha256":page.sha256,
                            "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "status":"needs_editorial_review",
                            "press_calendar_evidence_url":release,
                            "press_calendar_sha256":release_page.sha256,
                            "event_facts":facts,
                            **({"poster_evidence":image} if image else {})}
                        health.append({"candidate_id":item["id"],
                                       "outcome":"verified_first_party_press_calendar",
                                       "rows":len(facts)})
                        continue
                if (item["source_key"]=="lirico-cagliari-opera-2027" and
                    item["official_url"]=="https://www.liricocagliari.it/evento/otello/"):
                    from opera_atlas.cagliari_detail_parser import parse_detail
                    try:
                        _,_,_,dates=parse_detail(page.html,url=item["official_url"],allow_historical=True)
                    except ValueError:
                        dates=[]
                    if dates and all(day<"2026-01-01" for day,_ in dates):
                        retained[item["id"]]={
                            "candidate_id":item["id"],"source_key":item["source_key"],
                            "source_url":item["official_url"],"content_sha256":page.sha256,
                            "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "status":"out_of_monitored_season","official_season":"2025"}
                        health.append({"candidate_id":item["id"],"outcome":"verified_other_season","rows":0})
                        continue
                if item["source_key"]=="opera-roma-season-2026-27":
                    from opera_atlas.roma_operacamion import eligible as tour_url, parse as parse_tour
                    if tour_url(item["official_url"]):
                        # Do not allow an itinerant work to fall through to
                        # the fixed Costanzi venue or the ordinary promoter.
                        tour=parse_tour(page.html,url=item["official_url"])
                        retained[item["id"]]={
                            "candidate_id":item["id"],"source_key":item["source_key"],
                            "source_url":item["official_url"],"content_sha256":page.sha256,
                            "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "status":"needs_itinerant_review","itinerant_facts":tour}
                        health.append({"candidate_id":item["id"],
                                       "outcome":"verified_itinerant_schedule",
                                       "rows":len(tour["performances"])})
                        continue
                    from opera_atlas.roma_detail_parser import official_rome_other_season, expected_season
                    monitored="/".join(map(str,expected_season(item["official_url"])))
                    other=official_rome_other_season(page.html,url=item["official_url"],
                                                     monitored_season=monitored)
                    if other is not None and int(other[-4:])<2026:
                        # An explicit season on the exact official production
                        # page is positive evidence of a historical listing;
                        # do not invent current performances from index links.
                        retained[item["id"]]={
                            "candidate_id":item["id"],"source_key":item["source_key"],
                            "source_url":item["official_url"],
                            "content_sha256":page.sha256,
                            "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "status":"out_of_monitored_season",
                            "official_season":other}
                        health.append({"candidate_id":item["id"],
                                       "outcome":"verified_other_season","rows":0})
                        continue
                if item["source_key"] in ("petruzzelli-opera-2026","petruzzelli-opera-2027"):
                    from opera_atlas.petruzzelli_detail_parser import official_petruzzelli_other_year
                    other=official_petruzzelli_other_year(
                        page.html,url=item["official_url"],
                        season_year=int(item["source_key"].rsplit("-",1)[-1]))
                    if other is not None and int(other)<2026:
                        # A 2022 opera linked from the 2027 index cannot
                        # create invented recite in 2027. Preserve the
                        # original source hash, page and actual year.
                        retained[item["id"]]={
                            "candidate_id":item["id"],"source_key":item["source_key"],
                            "source_url":item["official_url"],"content_sha256":page.sha256,
                            "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "status":"out_of_monitored_season","official_season":other}
                        health.append({"candidate_id":item["id"],
                                       "outcome":"verified_other_season","rows":0})
                        continue
                # Figaro's 2026 brochure is historical evidence already
                # retained by the catalogue. A newly fetched URL must use
                # its current content, even when the theatre reuses the slug.
                if (item["source_key"]=="parma-opera-2027"
                    and item["official_url"]==
                    "https://teatroregioparma.it/spettacolo/piccolo-orso-e-la-montagna-di-ghiaccio/"):
                    from opera_atlas.parma_reviewed_historical_calendar import verified_calendar
                    facts=verified_calendar(
                        page.html,source_key=item["source_key"],url=item["official_url"])
                    retained[item["id"]]={
                        "candidate_id":item["id"],
                        "source_key":item["source_key"],
                        "source_url":item["official_url"],
                        "content_sha256":page.sha256,
                        "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "status":"needs_editorial_review",
                        "audience_scope":"public_family_only",
                        "calendar_provenance":"reviewed_first_party_historical_ticket_schedule",
                        "excluded_educational_slots":["2026-12-04T09:00","2026-12-04T11:00"],
                        "event_facts":facts}
                    health.append({"candidate_id":item["id"],
                                   "outcome":"verified_first_party_historical_public_calendar",
                                   "rows":len(facts)})
                    continue
                if item["source_key"]=="rovigo-regione-programma-2026-27":
                    from opera_atlas.rovigo_regional_program import approved_programme
                    pdf_url=approved_programme(page.html,url=item["official_url"])
                    # An overview's date range (October to May) is NOT a
                    # dated opera recital. Preserve the document pointer for
                    # the separate PDF ingestion stage; skip generic JSON-LD.
                    retained[item["id"]]={
                        "candidate_id":item["id"],"source_key":item["source_key"],
                        "source_url":item["official_url"],
                        "content_sha256":page.sha256,
                        "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "status":"official_programme_document_pending",
                        "programme_document_url":pdf_url,
                        "event_facts":[]}
                    health.append({"candidate_id":item["id"],
                                   "outcome":"official_programme_document_pending",
                                   "rows":0})
                    continue
                if (item["source_key"]=="coccia-novara-rolling-opera"
                    and item["official_url"] in {
                    "https://www.fondazioneteatrococcia.it/stagione-27-l-amor-mio.html",
                    "https://www.fondazioneteatrococcia.it/stagione-26-dna-italia-azzardo-figlio-signor-bruschino.html"}):
                    from opera_atlas.novara_program_parser import parse_program
                    components,venue,dates=parse_program(
                        page.html,url=item["official_url"])
                    heading="/".join(x["title"] for x in components)+" di "+"/".join(
                        x["composer"] for x in components)
                    facts=[{"event_title":x["title"],"composer":x["composer"],
                            "venue":venue,"date":day,
                            "starts_at":official_local_time(day,hour)}
                           for day,hour in dates for x in components]
                    retained[item["id"]]={
                        "candidate_id":item["id"],"source_key":item["source_key"],
                        "source_url":item["official_url"],"content_sha256":page.sha256,
                        "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "status":"needs_program_review","program_heading":heading,
                        "program_heading_source_url":item["official_url"],
                        "program_components":components,"event_facts":facts}
                    health.append({"candidate_id":item["id"],
                                   "outcome":"verified_composite_program",
                                   "rows":len(facts),"program_recite":len(dates)})
                    continue
                # Exact first-party season proof for the missing CMS timetable:
                # one existing Mozart work and six independent public recite.
                if (item["source_key"]=="verdi-trieste-season-2026-27"
                    and item["official_url"]==
                    "https://www.teatroverdi-trieste.com/it/spettacoli/don-giovanni-2/"):
                    from opera_atlas.trieste_don_giovanni_program import (
                        verified_calendar,SCHEDULE_URL,CREDITS_URL)
                    facts=verified_calendar(
                        source_key=item["source_key"],
                        source_url=item["official_url"])
                    retained[item["id"]]={
                        "candidate_id":item["id"],
                        "source_key":item["source_key"],
                        "source_url":item["official_url"],
                        "content_sha256":page.sha256,
                        "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "status":"needs_editorial_review",
                        "official_schedule_evidence_url":SCHEDULE_URL,
                        "official_credits_evidence_url":CREDITS_URL,
                        "event_facts":facts}
                    health.append({"candidate_id":item["id"],
                                   "outcome":"verified_first_party_season_calendar",
                                   "rows":len(facts)})
                    continue
                # The theatre's own 2026/27 brochure gives the exact six
                # Jeanne double-bill recite, even though the event detail
                # exposes no parseable per-date clocks. Both works remain
                # separate canonical components of ONE ticket per date.
                if (item["source_key"]=="verdi-trieste-season-2026-27"
                    and item["official_url"]==
                    "https://www.teatroverdi-trieste.com/it/spettacoli/jeanne-darc-au-bucher-jeanne-dark/"):
                    from opera_atlas.trieste_jeanne_program import (
                        verified_program,SCHEDULE_URL,CREDITS_URL)
                    heading,components,facts=verified_program(
                        source_key=item["source_key"],source_url=item["official_url"])
                    retained[item["id"]]={
                        "candidate_id":item["id"],"source_key":item["source_key"],
                        "source_url":item["official_url"],"content_sha256":page.sha256,
                        "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "status":"needs_program_review",
                        "program_heading":heading,
                        "program_heading_source_url":item["official_url"],
                        "program_components":components,
                        "official_schedule_evidence_url":SCHEDULE_URL,
                        "official_credits_evidence_url":CREDITS_URL,
                        "event_facts":facts}
                    health.append({"candidate_id":item["id"],
                                   "outcome":"verified_first_party_double_bill",
                                   "rows":len(facts),"program_recite":len(facts)//len(components)})
                    continue
                if item["source_key"] in (
                        "jesi-trittico-opera-2026","ancona-cavalleria-program-2026"):
                    from opera_atlas.marche_2026_parser import read_program
                    heading,composer,venue,dates,components=read_program(
                        page.html,source_key=item["source_key"],url=item["official_url"])
                    # Bind all canonical components to this source's one ticket:
                    # the non-operatic Leopardi poem is not a second opera.
                    program_heading="/".join(x[0] for x in components)+" di "+"/".join(
                        x[1] for x in components)
                    facts=[{"event_title":title,"composer":credit,"venue":venue,
                            "date":day,"starts_at":official_local_time(day,hour)}
                           for day,hour in dates for title,credit in components]
                    retained[item["id"]]={
                        "candidate_id":item["id"],"source_key":item["source_key"],
                        "source_url":item["official_url"],"content_sha256":page.sha256,
                        "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "status":"needs_program_review",
                        "program_heading":program_heading,
                        "program_heading_source_url":item["official_url"],
                        "program_components":[{"title":t,"composer":c} for t,c in components],
                        "event_facts":facts}
                    health.append({"candidate_id":item["id"],
                                   "outcome":"verified_composite_program","rows":len(facts)})
                    continue
                # Source-specific adapters may supply a compound official bill.
                # The central program publisher handles all compound programs
                # identically; never mislabel the whole ticket as one opera.
                if item["source_key"] in ("petruzzelli-opera-2026","petruzzelli-opera-2027"):
                    from opera_atlas.petruzzelli_detail_parser import parse_petruzzelli_program_detail
                    try:
                        heading,components,venue,dates=parse_petruzzelli_program_detail(
                            page.html,url=item["official_url"],
                            season_year=int(item["source_key"].rsplit("-",1)[-1]))
                    except ValueError:
                        pass  # ordinary single-opera parser runs below
                    else:
                        anchor=components[0]
                        facts=[{"event_title":anchor["title"],"composer":anchor["composer"],
                                "date":day,"starts_at":official_local_time(day,hour),
                                "venue":venue} for day,hour in dates]
                        retained[item["id"]]={
                            "candidate_id":item["id"],"source_key":item["source_key"],
                            "source_url":item["official_url"],"content_sha256":page.sha256,
                            "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "status":"needs_program_review","program_heading":heading,
                            "program_heading_source_url":item["official_url"],
                            "event_facts":facts}
                        health.append({"candidate_id":item["id"],
                                       "outcome":"verified_composite_program","rows":len(facts)})
                        continue
                if item["source_key"]=="trapani-luglio-musicale-2026":
                    from opera_atlas.trapani_luglio_opera import (
                        FILIDEI_SCIARRINO_SLUG, DETAIL,
                        parse_filidei_sciarrino_program)
                    from urllib.parse import urlsplit
                    matched=DETAIL.fullmatch(urlsplit(item["official_url"]).path)
                    if matched and matched[2]==FILIDEI_SCIARRINO_SLUG:
                        # One official public ticket for two separate operas.
                        # Never let the generic single-composer adapter create
                        # a fictitious hybrid work named after the full bill.
                        try:
                            heading,components,venue,dates=(
                                parse_filidei_sciarrino_program(
                                    page.html,url=item["official_url"]))
                        except ValueError as exc:
                            health.append({
                                "candidate_id":item["id"],
                                "outcome":"unavailable_or_unstructured",
                                "reason":"unverified_composite_program",
                                "diagnostic":["official_program:"+str(exc)[:100]],
                                "rows":0})
                            continue
                        facts=[{
                            "event_title":component["title"],
                            "composer":component["composer"],
                            "venue":venue,"date":day,
                            "starts_at":official_local_time(day,hour),
                        } for day,hour in dates for component in components]
                        retained[item["id"]]={
                            "candidate_id":item["id"],
                            "source_key":item["source_key"],
                            "source_url":item["official_url"],
                            "content_sha256":page.sha256,
                            "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "status":"needs_program_review",
                            "program_heading":heading,
                            "program_heading_source_url":item["official_url"],
                            "program_components":components,
                            "event_facts":facts}
                        health.append({"candidate_id":item["id"],
                                       "outcome":"verified_composite_program",
                                       "rows":len(facts),
                                       "program_recite":len(dates)})
                        continue
                if item["source_key"]=="teatro-grande-opera-2026":
                    from opera_atlas.brescia_detail_parser import parse_brescia_double_bill, Heading
                    try:
                        rows=parse_brescia_double_bill(
                            page.html,url=item["official_url"],works=registry.get("works",{}))
                    except ValueError:
                        pass
                    else:
                        reader=Heading()
                        reader.feed(page.html)
                        credits=[{"title":title,"composer":composer}
                                 for title,composer in dict.fromkeys(
                                     (r["event_title"],r["composer"]) for r in rows)]
                        facts=[
                            {"event_title":r["event_title"],"composer":r["composer"],
                             "date":r["date"],
                             "starts_at":official_local_time(r["date"],r["clock"]),
                             "venue":r["venue"]} for r in rows]
                        retained[item["id"]]={
                            "candidate_id":item["id"],"source_key":item["source_key"],
                            "source_url":item["official_url"],"content_sha256":page.sha256,
                            "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "status":"needs_program_review","program_heading":reader.h1,
                            "program_heading_source_url":item["official_url"],
                            "program_components":credits,"event_facts":facts}
                        health.append({"candidate_id":item["id"],
                                       "outcome":"verified_composite_program","rows":len(facts)})
                        continue
                # Prefer parsers which verify the canonical composer and
                # page-specific showtime. Generic Event JSON-LD alone has no
                # authoritative work identity and must never outrank those.
                facts=[]
                diagnostic=[]
                parsers=[
                    ("canonical_work",lambda:parse_known_opera_detail(
                        item["source_key"],item["official_url"],page.html,registry)),
                    ("authority_work",lambda:parse_authoritative_new_work_detail(
                        item,page.html,intelligence)),
                ]
                from opera_atlas.matera_camu_rolling import SOURCES as new_sources
                from opera_atlas.arezzo_luni_rolling import SOURCES as local_sources
                from opera_atlas.civic_theatres_rolling import SOURCES as CIVIC, CARPI, carpi_seasons, parse_detail as civic_detail
                def civic_facts():
                    season=None
                    if item["source_key"]==CARPI:
                        index_key=(source_id,CIVIC[CARPI][0])
                        index_page=fetched_pages.get(index_key)
                        if index_page is None:
                            index_page=fetcher(db,source_id=source_id,url=CIVIC[CARPI][0],network_enabled=True)
                            fetched_pages[index_key]=index_page
                        season=carpi_seasons(index_page.html).get(item["official_url"])
                    title,composer,venue,dates=civic_detail(item["source_key"],page.html,item["official_url"],season=season)
                    return [{"event_title":title,"composer":composer,"venue":venue,
                             "date":day,"starts_at":official_local_time(day,clock)} for day,clock in dates]
                if item["source_key"] in CIVIC:
                    parsers=[("official_civic_venue_credit",civic_facts)]
                elif item["source_key"] in local_sources or item["source_key"] in new_sources or item["source_key"] in ("aosta-splendor-rolling-opera","rimini-galli-rolling-opera","ravenna-alighieri-rolling-opera","livorno-hortus-harmonicus-rolling","livorno-visit-opera-oggi","ravenna-festival-rolling-opera","bellini-international-context-rolling","monteverdi-festival-archive-rolling","monteverdi-festival-current-rolling"):
                    parsers=[("official_venue_credit",lambda:parse_known_opera_detail(
                        item["source_key"],item["official_url"],page.html,registry))]
                elif item["source_key"].startswith(("ferrara-","goldoni-livorno-","jesi-","ancona-")) or item["source_key"] in ("opera-roma-season-2026-27","verdi-trieste-season-2026-27","lirico-cagliari-opera-2027","bellini-catania-opera-2026-27","modena-opera-2026-27","modena-teatro-opera-2026-27","giglio-lucca-opera-2026-27","piacenza-opera-2026-27","reggio-valli-opera-2026-27","fenice-opera-2026-27","scala-season-2026-27","arena-festival-2027","parma-opera-2027","massimo-season-2026-27","carlo-felice-season-2026-27","donizetti-opera-2026","donizetti-opera-2027","bologna-comunale-opera-2026","bologna-comunale-opera-2027","petruzzelli-opera-2026","petruzzelli-opera-2027","pisa-verdi-opera-2026-27","filarmonico-verona-opera-2027","filarmonico-verona-rolling-opera","salerno-verdi-opera-2026","salerno-verdi-rolling-opera","macerata-festival-2027","macerata-festival-rolling","coccia-novara-opera-2027","coccia-novara-rolling-opera","ravenna-alighieri-cherubini-2027","ravenna-cherubini-rolling-opera","goldoni-livorno-rolling-lirica","sassari-de-carolis-rolling-opera","savona-giocosa-rolling-opera","haydn-rolling-opera","trapani-luglio-musicale-2026","cosenza-rendano-rolling-opera","cosenza-inprimafila-rolling-opera","martina-valle-itria-2026","mantova-sociale-rolling-opera","vicenza-olimpico-rolling-opera","taormina-arte-rolling-opera","taormina-opera-festival-rolling","taormina-fondazione-rolling-opera","pesaro-rof-2026","napoli-san-carlo-rolling-opera","lecce-apollo-pinocchio-2026","lecce-politeama-opera-2026"):
                    parsers.append(("official_composer_credit",
                        lambda:parse_source_credited_opera_detail(
                            item["source_key"],item["official_url"],page.html)))
                from opera_atlas import trieste_hansel_reduction as family
                from opera_atlas.donizetti_preview_2027 import KEYS as preview_keys,URL as preview_url
                from opera_atlas.new_regional_opera import SOURCES as regional_sources
                from opera_atlas.milano_lirica import SOURCES as MILANO_SOURCES
                from opera_atlas.umbria_tour import VENUES as UMBRIA_TOUR_VENUES
                from opera_atlas.cilea_opera import KEY as CILEA_KEY
                if item["source_key"] in UMBRIA_TOUR_VENUES or item["source_key"] == CILEA_KEY:
                    # Mixed programmes require the venue-specific, credited
                    # parser. Generic event metadata cannot establish opera.
                    parsers=[("official_composer_credit",lambda:parse_known_opera_detail(
                        item["source_key"],item["official_url"],page.html,registry))]
                elif item["source_key"] == "festival-verdi-rolling":
                    if item.get("reobserves"):
                        from opera_atlas.festival_verdi_future import edition_year,parse_detail
                        parsers=[("official_festival_credit",lambda:parse_detail(
                            page.html,url=item["official_url"],
                            year=edition_year(item["observation_index_url"]),registry=registry))]
                    else:
                        parsers=[("official_festival_credit",lambda:parse_known_opera_detail(
                            item["source_key"],item["official_url"],page.html,registry))]
                elif item["source_key"] == "voghera-valentino-rolling-opera":
                    parsers=[("official_composer_credit",lambda:parse_known_opera_detail(
                        item["source_key"],item["official_url"],page.html,registry))]
                elif item["source_key"]=="messina-vittorio-opera-2026-27":
                    # Preserve source-credited repertoire even when it is
                    # unknown to the canonical registry; no generic schema
                    # fallback to a mixed event calendar.
                    parsers=[("official_composer_credit",lambda:parse_source_credited_opera_detail(
                        item["source_key"],item["official_url"],page.html))]
                elif item["source_key"]=="lecce-provincia-season-2027":
                    parsers=[("official_composer_credit",lambda:parse_known_opera_detail(
                        item["source_key"],item["official_url"],page.html,registry))]
                elif item["source_key"]=="puccini-torre-del-lago-2027":
                    from opera_atlas.puccini_festival_parser import parse_program
                    def credited_puccini():
                        return [{"event_title":title,"composer":composer,"venue":venue,
                                 "date":day,"starts_at":official_local_time(day,clock)}
                                for title,composer,venue,day,clock in parse_program(page.html,url=item["official_url"])]
                    parsers=[("official_composer_credit",credited_puccini)]
                elif item["source_key"] in MILANO_SOURCES:
                    parsers=[("official_composer_credit",lambda:parse_source_credited_opera_detail(
                        item["source_key"],item["official_url"],page.html))]
                elif item["source_key"] in regional_sources:
                    parsers=[("official_composer_credit",lambda:parse_source_credited_opera_detail(
                        item["source_key"],item["official_url"],page.html))]
                elif item["source_key"] in preview_keys and item["official_url"]==preview_url:
                    parsers=[("official_composer_credit",lambda:parse_source_credited_opera_detail(
                        item["source_key"],item["official_url"],page.html))]
                elif item["source_key"]==family.SOURCE and item["official_url"]==family.URL:
                    parsers=[("official_composer_credit",lambda:parse_source_credited_opera_detail(
                        item["source_key"],item["official_url"],page.html))]
                elif item["source_key"]=="regio-torino-rolling-opera":
                    parsers=[("official_composer_credit",
                        lambda:parse_source_credited_opera_detail(
                            item["source_key"],item["official_url"],page.html))]
                elif item["source_key"] in (
                    "sabbioneta-antica-rolling-opera",
                    "mantova-sociale-rolling-opera",
                    "vicenza-olimpico-rolling-opera",
                    "taormina-arte-rolling-opera",
                    "taormina-opera-festival-rolling",
                    "taormina-fondazione-rolling-opera",
                ):
                    # Approved first-party parsers provide work, composer,
                    # exact physical venue and ticketed recitals. Never
                    # reattribute touring shows through generic Event JSON-LD.
                    parsers=[("official_composer_credit",
                        lambda:parse_source_credited_opera_detail(
                            item["source_key"],item["official_url"],page.html))]
                elif item["source_key"]=="napoli-san-carlo-rolling-opera":
                    # San Carlo's mixed event list and security challenge
                    # cannot be bypassed by generic Event schema fallback.
                    parsers=[("official_composer_credit",
                        lambda:parse_source_credited_opera_detail(
                            item["source_key"],item["official_url"],page.html))]
                elif item["source_key"]=="pesaro-rof-2026":
                    # Festival spans multiple venues and genres; no generic
                    # Event schema may bypass certified opera work credits.
                    parsers=[("official_composer_credit",
                        lambda:parse_source_credited_opera_detail(
                            item["source_key"],item["official_url"],page.html))]
                elif item["source_key"]=="martina-valle-itria-2026":
                    # A festival programme includes ballet and concerts:
                    # the first-party detail owns each work's classification.
                    parsers=[("official_composer_credit",
                        lambda:parse_source_credited_opera_detail(
                            item["source_key"],item["official_url"],page.html))]
                elif item["source_key"]=="cosenza-inprimafila-rolling-opera":
                    # This ticketing source mixes opera, ballet, plays and
                    # educational shows. Its vetted parser requires work,
                    # composer, venue and clocks from the exact ticket page.
                    # Never fall back to a generic Event/JSON-LD schema.
                    parsers=[("official_composer_credit",
                        lambda:parse_source_credited_opera_detail(
                            item["source_key"],item["official_url"],page.html))]
                elif item["source_key"]=="trapani-luglio-musicale-2026":
                    # Mixed event category: no schema fallback can promote a
                    # concert or chamber production at a different theatre.
                    parsers=[("official_composer_credit",
                        lambda:parse_source_credited_opera_detail(
                            item["source_key"],item["official_url"],page.html))]
                elif item["source_key"]=="camogli-spazio-musica-rolling":
                    parsers=[("official_composer_credit",lambda:parse_source_credited_opera_detail(
                        item["source_key"],item["official_url"],page.html))]
                elif item["source_key"]=="rho-rolling-opera":
                    parsers=[("official_composer_credit",
                        lambda:parse_known_opera_detail(item["source_key"],item["official_url"],
                                                        page.html,registry))]
                elif item["source_key"] in ("rete-marche-rolling-fano",
                                                "rete-marche-rolling-fermo",
                                                "rete-marche-rolling-ascoli"):
                    parsers=[("official_composer_credit",
                        lambda:parse_known_opera_detail(item["source_key"],item["official_url"],
                                                        page.html,registry))]
                elif item["source_key"]=="haydn-rolling-opera":
                    # Genre-filtered but event-specific evidence is mandatory.
                    # Generic Event/authority fallback could misattribute
                    # a different venue, composer or a biographical mention.
                    parsers=[("official_composer_credit",
                        lambda:parse_source_credited_opera_detail(
                            item["source_key"],item["official_url"],page.html))]
                elif item["source_key"]=="asti-alfieri-rolling-opera":
                    # Mixed genre category: no general schema/authority fallback.
                    # Only the first-party opera, composer, venue and clock
                    # parser may create evidence (concert/prose never pass).
                    parsers=[("official_composer_credit",
                        lambda:parse_source_credited_opera_detail(
                            item["source_key"],item["official_url"],page.html))]
                else:
                    parsers.append(("schema_event",lambda:parse_event_facts(page.html)))
                for name,parse in parsers:
                    try:
                        facts=parse()
                        if not facts:diagnostic.append(name+":no_evidence")
                    except ValueError as exc:
                        # These are our own validation errors, not raw HTML.
                        diagnostic.append(name+":"+str(exc)[:100])
                        continue
                    if facts:break
                if not facts:
                    health.append({"candidate_id":item["id"],
                                   "outcome":"unavailable_or_unstructured",
                                   "reason":"no_verified_showtimes",
                                   "diagnostic":diagnostic,"rows":0})
                    continue
                if item["source_key"] in ("bologna-comunale-opera-2026","bologna-comunale-opera-2027"):
                    from opera_atlas.bologna_detail_parser import normalize_event_fact
                    facts=[normalize_event_fact(row) for row in facts]
                # Euritmus prints independent component credits in programme
                # paragraphs. Preserve the shared ticket as a single programme.
                from opera_atlas.new_regional_opera import rovereto_composite, SOURCES as regional_sources
                if item["source_key"] in regional_sources and item["source_key"].startswith("rovereto-"):
                    components = rovereto_composite(page.html)
                    if components and len(components) == len(facts) and all(
                        (r["event_title"], r["composer"], r["venue"], r["date"]) == c[:4]
                        for r, c in zip(facts, components)
                    ):
                        credits = [{"title": c[0], "composer": c[1]} for c in components]
                        heading = " / ".join(c["title"] + " di " + c["composer"] for c in credits)
                        retained[item["id"]] = {
                            "candidate_id": item["id"], "source_key": item["source_key"],
                            "source_url": item["official_url"], "content_sha256": page.sha256,
                            "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "status": "needs_program_review", "program_heading": heading,
                            "program_components": credits,
                            "program_heading_source_url": item["official_url"], "event_facts": facts}
                        health.append({"candidate_id": item["id"], "outcome": "verified_composite_program",
                                       "rows": len(facts)})
                        continue
                if item["source_key"] == "pinerolo-incontro-rolling":
                    # The adapter emits multiple identities only for an
                    # independently credited, shared official ticket.
                    components = list(dict.fromkeys(
                        (r["event_title"], r["composer"]) for r in facts))
                    if len(components) > 1:
                        credits = [{"title": t, "composer": c} for t, c in components]
                        heading = " / ".join(t + " di " + c for t, c in components)
                        retained[item["id"]] = {
                            "candidate_id": item["id"], "source_key": item["source_key"],
                            "source_url": item["official_url"], "content_sha256": page.sha256,
                            "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "status": "needs_program_review", "program_heading": heading,
                            "program_components": credits,
                            "program_heading_source_url": item["official_url"], "event_facts": facts}
                        health.append({"candidate_id": item["id"], "outcome": "verified_composite_program",
                                       "rows": len(facts)})
                        continue
                # A source adapter may return several independently credited
                # components of one ticket. Route only explicit, complete
                # programme headings through the existing programme publisher.
                from opera_atlas.programs import composite_evidence
                program_heading=composite_evidence(page.html,facts)
                if program_heading:
                    retained[item["id"]]={
                        "candidate_id":item["id"],"source_key":item["source_key"],
                        "source_url":item["official_url"],"content_sha256":page.sha256,
                        "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "status":"needs_program_review","program_heading":program_heading,
                        "program_heading_source_url":item["official_url"],"event_facts":facts}
                    health.append({"candidate_id":item["id"],
                                   "outcome":"verified_composite_program","rows":len(facts)})
                    continue
                # Capture authenticated image metadata during the same
                # robots-gated production fetch. An unrelated promotional
                # picture must not become the new canonical opera's cover.
                image=None
                identities={(normalized(x.get("event_title","")),
                             normalized(x.get("composer","")))
                            for x in facts if isinstance(x,dict)}
                if len(identities)==1:
                    from scripts.publish_work_posters import extract_official_poster
                    title=facts[0].get("event_title","")
                    # Only a dedicated, unique official work detail may use
                    # its first-party image ALT when media names are opaque.
                    # Shared calendars/programs cannot claim a poster for
                    # one of several compositions.
                    same_url=[c for c in candidates.get("candidates",[])
                              if c.get("official_url")==item["official_url"]
                              and c.get("source_key")==item["source_key"]]
                    path=parse_approved_url(item["official_url"]).path.rstrip("/").lower()
                    dedicated=(len(same_url)==1
                               and item["official_url"]!=preview_url
                               and bool(path)
                               and not any(token in path.split("/")[-1]
                                           for token in ("stagione-","programma-",
                                                         "calendario-","season-"))
                               and all(isinstance(x.get("composer"),str)
                                       and x["composer"].strip() for x in facts))
                    if isinstance(title,str) and title.strip():
                        image=extract_official_poster(
                            page.html,item["official_url"],title,
                            verified_event_page=dedicated)
                    # Jesi publishes several independent operas on one
                    # season page; its exact same-origin event page may be
                    # the only source of authenticated work-specific artwork.
                    # Never reuse a thumbnail from Nabucco/Don Pasquale.
                    if image is None and item["source_key"]=="jesi-esecuzione-opera-2026":
                        dedicated=("https://www.fondazionepergolesispontini.com/"
                                   "eventi/lesecuzione-sotto-lo-sguardo-di-tosca-2/")
                        if (urlsplit(dedicated).hostname==
                            urlsplit(item["official_url"]).hostname):
                            # The exact first-party detail URL is separately
                            # approved *only for artwork*, not candidate
                            # discovery or showtime acquisition.
                            secondary_key=(source_id,dedicated)
                            secondary=fetched_pages.get(secondary_key)
                            if secondary is None:
                                if distinct_fetches:pause(REQUEST_GAP_SECONDS)
                                try:
                                    secondary=fetcher(db,source_id=source_id,
                                        url=dedicated,network_enabled=True)
                                except (AccessDenied,FetchUnavailable):
                                    secondary=None
                                if secondary is not None:
                                    fetched_pages[secondary_key]=secondary
                                    distinct_fetches+=1
                            else:
                                repeated_pages+=1
                            if secondary is not None and isinstance(title,str):
                                image=extract_official_poster(
                                    secondary.html,dedicated,title,
                                    verified_event_page=True)
                aosta_signature=None
                if item["source_key"]=="aosta-splendor-rolling-opera":
                    from opera_atlas.aosta_splendor_rolling import production_signature
                    aosta_signature=production_signature(page.html,item["official_url"])
                replica_group=None
                if item["source_key"]=="haydn-rolling-opera":
                    from opera_atlas.haydn_rolling_opera import replica_group_url
                    replica_group=replica_group_url(page.html,url=item["official_url"])
                retained[item["id"]]={
                    "candidate_id":item["id"],"source_key":item["source_key"],
                    "source_url":item["official_url"],"content_sha256":page.sha256,
                    "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "status":"needs_editorial_review","event_facts":facts,
                    **({"aosta_production_signature":aosta_signature} if aosta_signature else {}),
                    **({"replica_group_url":replica_group} if replica_group else {}),
                    **({"poster_evidence":image} if image else {}),
                }
                health.append({"candidate_id":item["id"],"outcome":"facts_found",
                               "rows":len(facts)})
            except (AccessDenied,FetchUnavailable,ValueError) as exc:
                health.append({"candidate_id":item["id"],"outcome":"unavailable_or_unstructured",
                               "reason":type(exc).__name__,
                               **({"diagnostic":str(exc)[:160]} if isinstance(exc,ValueError) else {}),
                               "rows":0})
            except (sqlite3.Error,MemoryError,SystemError):
                raise
            except Exception as exc:
                # An adapter bug on one page must not discard the other
                # independently collected evidence or rewrite valid history.
                if reference is None:
                    retained.pop(item["id"],None)
                else:
                    retained[item["id"]]=reference
                health.append({"candidate_id":item["id"],"source_key":item["source_key"],
                               "outcome":"connector_execution_error",
                               "reason":type(exc).__name__,"rows":0})
                print(f"::warning::Detail source {item['source_key']} adapter error: {type(exc).__name__}")
    finally:
        db.close()
    return {"schema_version":1,"evidence":sorted(retained.values(),key=lambda x:x["candidate_id"])},health

# Only positive, structured first-party observations qualify. Missing
# showtimes, pending documents, failed requests and zero-row outcomes retry.
REUSABLE_DETAIL_OUTCOMES=frozenset({
    "facts_found","verified_first_party_press","verified_first_party_ticket_calendar",
    "reviewed_first_party_2026_ticket_office","verified_first_party_press_calendar",
    "verified_first_party_season_calendar","verified_first_party_historical_public_calendar",
    "verified_composite_program","verified_first_party_double_bill",
})


def reusable_detail(record,item,source,evidence):
    """Match the exact candidate, approved policy and still-retained evidence."""
    if not isinstance(record,dict) or not isinstance(evidence,dict):
        return False
    outcome=record.get("outcome")
    facts=evidence.get("event_facts")
    from opera_atlas import trieste_hansel_reduction as family
    if item.get("official_url")==family.URL and not family.verified_rows(facts):
        return False
    return (
        source.get("access_status")=="approved"
        and record.get("source")==source
        and record.get("evidence")==evidence
        and evidence.get("candidate_id")==item.get("id")
        and evidence.get("source_key")==item.get("source_key")
        and evidence.get("source_url")==item.get("official_url")
        and item.get("status")=="needs_review"
        and evidence.get("status") in ("needs_editorial_review","needs_program_review")
        and isinstance(evidence.get("checked_at"),str)
        and isinstance(evidence.get("content_sha256"),str)
        and isinstance(facts,list) and bool(facts)
        and isinstance(outcome,dict)
        and outcome.get("candidate_id")==item.get("id")
        and outcome.get("outcome") in REUSABLE_DETAIL_OUTCOMES
        and outcome.get("rows")==len(facts)
        and not outcome.get("reused_in_run")
    )


def load_detail_run_state(path):
    try:
        state=json.loads(path.read_text(encoding="utf-8"))
        if state.get("schema_version")==1 and isinstance(state.get("records"),dict):
            return state["records"]
    except (OSError,ValueError,AttributeError):
        pass
    return {}


def update_detail_run_state(records,candidates,sources,result,health):
    """Save successes only; invalidate an attempted record on failure/change."""
    updated=dict(records)
    by_id={row["id"]:row for row in candidates["candidates"]}
    evidence={row["candidate_id"]:row for row in result["evidence"]}
    for outcome in health:
        key=outcome["candidate_id"]
        if outcome.get("reused_in_run"):
            continue
        updated.pop(key,None)
        item=by_id.get(key,{})
        source=sources.get(item.get("source_key"),{})
        row=evidence.get(key)
        record={"source":source,"evidence":row,"outcome":outcome}
        if reusable_detail(record,item,source,row):
            updated[key]=record
    return {"schema_version":1,"records":updated}


def main():
    args=argparse.ArgumentParser()
    args.add_argument("--allow-network",action="store_true")
    args.add_argument("--priority-only",action="store_true",
                      help="First-party complete-card candidates before broad crawls")
    args.add_argument("--source-key",default=None,
                      help="Bounded first-pass scan of one approved source")
    args.add_argument("--run-state",type=Path,default=None,
                      help="Reuse successful evidence only within one acquisition runner")
    parsed=args.parse_args()
    if parsed.run_state is not None and not parsed.allow_network:
        args.error("--run-state requires --allow-network")
    candidates=json.loads(INDEX.read_text(encoding="utf-8"))
    if parsed.source_key is not None:
        approved={x["key"] for x in validate_config(
            json.loads(CONFIG.read_text(encoding="utf-8")))
            if x["access_status"]=="approved"}
        if parsed.source_key not in approved:
            raise ValueError("priority scan must use an approved source key")
        candidates={**candidates,"candidates":[x for x in candidates["candidates"]
                    if x.get("source_key")==parsed.source_key]}
    if parsed.priority_only:
        # A short, source-neutral fast pass. Preserve original registry and
        # already published evidence; only narrow the fetch selection.
        from scripts.publish_work_editorial import validate_history
        seed_doc=json.loads((ROOT/"data/verified-work-authority-seeds.json").read_text(
            encoding="utf-8"))
        if seed_doc.get("schema_version")!=1 or not isinstance(seed_doc.get("works"),list):
            raise ValueError("invalid official source-bound seed registry")
        verified={(w.get("source_key"),w.get("source_url"))
                  for w in seed_doc["works"]
                  if isinstance(w.get("title"),str) and w["title"].strip()
                  and isinstance(w.get("composer"),str) and w["composer"].strip()
                  and isinstance(w.get("synopsis"),str)
                  and 45<=len(w["synopsis"].strip())<=300
                  and validate_history(w.get("history"))}
        candidates={**candidates,"candidates":[x for x in candidates["candidates"]
                   if (x.get("source_key"),x.get("official_url")) in verified]}
    previous=json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {
        "schema_version":1,"evidence":[]}
    import time
    options={}
    if parsed.run_state is not None:
        records=load_detail_run_state(parsed.run_state)
        sources={row["key"]:row for row in validate_config(
            json.loads(CONFIG.read_text(encoding="utf-8")))}
        options["reusable"]=records
    result,health=collect(candidates,previous,network_enabled=parsed.allow_network,
                          pause=time.sleep,**options)
    reused=sum(bool(row.get("reused_in_run")) for row in health)
    attempted=len(health)-reused
    _write_atomic(OUTPUT,result)
    _write_atomic(PUBLIC,result)
    # The Roma and priority fast passes are deliberately partial. Never
    # replace the national acquisition diagnostic with their attempt counts.
    # Keep an explicitly scoped checkpoint for observing these short scans.
    is_partial=parsed.source_key is not None or parsed.priority_only
    health_path=PARTIAL_HEALTH if is_partial else HEALTH
    _write_atomic(health_path,{"schema_version":1,
        "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scope":("source" if parsed.source_key else "priority" if parsed.priority_only
                 else "national"),
        **({"source_key":parsed.source_key} if parsed.source_key else {}),
        "attempted":attempted,"outcomes":health,
        **({"reused_in_run":reused} if parsed.run_state is not None else {})})
    if parsed.run_state is not None:
        _write_atomic(parsed.run_state,
                      update_detail_run_state(records,candidates,sources,result,health))
    print(json.dumps({"evidence":len(result["evidence"]),"attempts":attempted,
                      "structured":sum(x["outcome"]=="facts_found" and not x.get("reused_in_run")
                                       for x in health),
                      **({"reused_in_run":reused} if parsed.run_state is not None else {})}))

if __name__=="__main__":
    main()

