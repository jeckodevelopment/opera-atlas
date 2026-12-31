"""Publish a standalone, reviewed, national opera venue directory.

Venues represent physical places, never festivals/circuits or inferred recite.
The mutable public feed can be refreshed without SFTP or any performances.
"""
from __future__ import annotations
import argparse
import copy
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"data"/"venue-directory.json"
OUTPUT=ROOT/"public"/"catalog"/"venue-directory.json"
CANONICAL=ROOT/"data"/"identity-registry.json"
SLUG=re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def build(source:dict, registry:dict)->dict:
    if source.get("schema_version")!=1 or not isinstance(source.get("venues"),list):
        raise ValueError("invalid national venue registry")
    venues=copy.deepcopy(source["venues"])
    if not venues:raise ValueError("venue registry must not be empty")
    ids=set()
    routes=set()
    existing={v["id"]:v for v in registry["venues"].values()}
    for venue in venues:
        if not isinstance(venue,dict):raise ValueError("invalid venue")
        for key in ("id","name","city","region","city_slug","slug","source_url","description","monitoring_status"):
            if not isinstance(venue.get(key),str) or not venue[key].strip():
                raise ValueError("incomplete venue: "+str(venue.get("id"))+" "+key)
        if not SLUG.fullmatch(venue["city_slug"]) or not SLUG.fullmatch(venue["slug"]):
            raise ValueError("unsafe public venue route")
        # A public theatre card must be a complete editorial profile, not
        # an unverified placeholder dependent on performances.
        if not isinstance(venue.get("address"),str) or not venue["address"].strip():
            raise ValueError("missing theatre address: "+venue["id"])
        if not isinstance(venue.get("history"),str) or len(venue["history"].strip())<80:
            raise ValueError("missing theatre history: "+venue["id"])
        if venue.get("photo_url") and venue["id"] in {f"oa-vd-{n:06d}" for n in range(95, 105)}:
            reviewed = {row["id"]: row for row in json.loads(
                (ROOT / "data/venue-photo-sources.json").read_text(encoding="utf-8"))}
            photo = reviewed.get(venue["id"])
            if not photo or any(venue.get(k) != photo.get(v) for k,v in (
                ("photo_url","source"),("photo_source_url","source_url"),
                ("photo_credit","credit"),("photo_license","license"))):
                raise ValueError("unverified archived venue photograph")
            if not (ROOT / "site/assets/images/venues" / (venue["id"] + ".webp")).is_file():
                raise ValueError("missing archived venue photograph")
        elif venue.get("photo_url") and venue["id"] in {"oa-vd-000088", "oa-vd-000089"}:
            reviewed = {"oa-vd-000088":["https://static.wixstatic.com/media/82264f_5063e391bb3447628056d9f977c2dacf~mv2.jpg","https://www.gregorianum.com/la-storia","Sala Gregorianum, fotografia pubblicata sul sito ufficiale","Diritti non specificati; sito ufficiale"],"oa-vd-000089":["https://centropime.org/wp-content/uploads/2023/08/affitto_sale_teatro.jpg","https://centropime.org/affitto-sale/","Centro PIME, fotografia della sala teatrale","Diritti non specificati; sito ufficiale"]}
            if [venue.get(k) for k in ("photo_url", "photo_source_url", "photo_credit", "photo_license")] != reviewed[venue["id"]]:
                raise ValueError("unverified Milan theatre photograph")
        elif venue.get("photo_url") and venue["id"] in {"oa-vd-000086", "oa-vd-000087"}:
            reviewed = {
                "oa-vd-000086": ("https://www.teatrorosminirovereto.it/wp-content/uploads/2025/01/Teatro-Rosmini-1.jpeg", "https://www.teatrorosminirovereto.it/", "Teatro Rosmini, fotografia pubblicata sul sito ufficiale", "Diritti non specificati; immagine servita dal sito ufficiale"),
                "oa-vd-000087": ("https://visitcittasantangelo.it/wp-content/uploads/2021/07/Teatro_Comunale_Citta_Sant_Angelo.jpg", "https://visitcittasantangelo.it/luoghi/teatro-comunale/", "Visit Città Sant’Angelo, fotografia del Teatro Comunale", "Diritti non specificati; immagine servita dal portale turistico"),
            }
            if tuple(venue.get(k) for k in ("photo_url", "photo_source_url", "photo_credit", "photo_license")) != reviewed[venue["id"]]:
                raise ValueError("unverified regional theatre photograph")
        elif venue.get("photo_url") and venue["id"]=="oa-vd-000070":
            if not (venue["photo_url"]=="https://comune.trapani.it/wp-content/uploads/2024/12/Teatro-Pardo.jpg" and
                    venue.get("photo_source_url")=="https://comune.trapani.it/progetto_pnrr/1-teatro-pardo-rigenerazione-urbana-pnrr-m5c2i2-1/" and
                    venue.get("photo_credit")=="Comune di Trapani — CC BY 4.0" and venue.get("photo_license")=="CC BY 4.0"):
                raise ValueError("unverified Pardo theatre photograph")
        elif venue.get("photo_url") and venue["id"]=="oa-vd-000056":
            # Official Rome Capitale image: reference its original URL, without
            # suggesting a Creative Commons license or copying the file.
            if not (venue["photo_url"]=="https://www.comune.roma.it/web-resources/cms/images/teatro_nazionale_d0.jpg" and
                    venue.get("photo_source_url")=="https://www.turismoroma.it/it/luoghi/teatro-nazionale" and
                    venue.get("photo_credit") and
                    venue.get("photo_license","").startswith("Diritti non specificati")):
                raise ValueError("unverified municipal theatre photograph")
        elif venue.get("photo_url") and venue["id"] == "oa-v-000072":
            approved = {"oa-v-000072":["https://flyimg.opencityitalia.it/upload/rf_1%2Co_auto%2Cw_2500%2Ch_2500/https%3A%2F%2Fs3-eu-west-1.amazonaws.com%2Fstatic.opencity.opencontent.it%2Fvar%2Ftrento%2Fstorage%2Fimages%2Fmedia%2Fimages%2Fteatro-sanbapolis%2F37879-2-ita-IT%2FTeatro-Sanbapolis_reference.jpg","https://www.comune.trento.it/Vivere-il-Comune/Luoghi/Teatro-Sanbapolis","Archivio Comune di Trento"]}
            if ([venue["photo_url"], venue.get("photo_source_url"), venue.get("photo_credit")] != approved[venue["id"]]
                    or venue.get("photo_license") != "CC BY 4.0"):
                raise ValueError("unverified official venue photograph")
        elif venue.get("photo_url") and venue["id"] in {"oa-v-000077", "oa-v-000078"}:
            reviewed = {'oa-v-000077': ('https://www.auditorium.com/wp-content/uploads/2023/01/Immagine-pagina-storia.jpg', 'https://www.auditorium.com/it/storia-auditorium/', 'Fondazione Musica per Roma, immagine del sito ufficiale', 'Diritti non specificati; immagine servita dal sito ufficiale'), 'oa-v-000078': ('https://s3-eu-west-1.amazonaws.com/static.opencity.opencontent.it/var/udine/storage/images/media/images/teatro-nuovo-giovanni-da-udine/13452-5-ita-IT/Teatro-Nuovo-Giovanni-Da-Udine_large.jpg', 'https://www.comune.udine.it/Vivere-il-comune/Luoghi/Teatro-Nuovo-Giovanni-da-Udine', 'teatroudine.it, via Comune di Udine', 'CC BY 4.0')}
            if tuple(venue.get(k) for k in ("photo_url", "photo_source_url", "photo_credit", "photo_license")) != reviewed[venue["id"]]:
                raise ValueError("unverified venue photo for 2027 calendar reconciliation")
        elif venue.get("photo_url") and venue["id"] == "oa-vd-000105":
            reviewed = {row["id"]: row for row in json.loads(
                (ROOT / "data/venue-photo-sources.json").read_text(encoding="utf-8"))}
            photo = reviewed.get(venue["id"])
            if not photo or any(venue.get(k) != photo.get(v) for k,v in (
                ("photo_url","source"),("photo_source_url","source_url"),
                ("photo_credit","credit"),("photo_license","license"))):
                raise ValueError("unverified Voghera theatre photograph")
        elif venue.get("photo_url") and venue["id"] == "oa-vd-000071":
            if (venue["photo_url"], venue.get("photo_source_url"), venue.get("photo_credit"), venue.get("photo_license")) != (
                "https://wp.bracco.gamma.promemoriagroup.com/wp-content/uploads/2023/02/PAL3329.jpg",
                "https://www.archiviostoricobracco.com/it/bracco-stories/cultura/dallindustria-dei-profumi-al-profumo-del-palcoscenico",
                "Archivio Storico Bracco, vista esterna del teatro (2022)",
                "Diritti non specificati; immagine servita dall’Archivio Storico Bracco",
            ):
                raise ValueError("unverified Rho theatre photograph")
        elif venue.get("photo_url") and venue["id"] == "oa-v-000080":
            if (venue["photo_url"], venue.get("photo_source_url"), venue.get("photo_credit"), venue.get("photo_license")) != (
                "https://www.arteinvitapinerolo.it/images/home-gruppo.webp",
                "https://www.arteinvitapinerolo.it/",
                "ArteInVita, fotografia pubblicata sul sito ufficiale",
                "Diritti non specificati; immagine servita dal sito ufficiale",
            ):
                raise ValueError("unverified Teatro Incontro photograph")
        elif venue.get("photo_url") and venue["id"] == "oa-v-000079":
            if (venue["photo_url"], venue.get("photo_source_url"), venue.get("photo_credit"), venue.get("photo_alt")) != (
                "https://opera.plus/atlas/assets/images/media/d95a6270cfb61bd714233e9b8d35da555a6493068d2935ee5de52087b814f0ec.webp",
                "https://www.tarantoperafestival.it/",
                "Taranto Opera Festival, fotografia pubblicata sul sito ufficiale",
                "Interno del Teatro Orfeo di Taranto: palcoscenico, orchestra, platea e palchi",
            ):
                raise ValueError("unverified Teatro Orfeo interior photograph")
        elif venue.get("photo_url"):
            # External images require reviewable HTTPS provenance, attribution
            # and a declared reuse license, never a bare hotlinked image.
            if not (isinstance(venue["photo_url"],str) and
                    venue["photo_url"].startswith("https://salentosagreeventi.it/media/places/") and
                    venue["photo_url"].endswith(".webp") and
                    isinstance(venue.get("photo_source_url"),str) and
                    venue["photo_source_url"].startswith("https://") and
                    venue.get("photo_credit") and venue.get("photo_license")=="CC BY 4.0"):
                raise ValueError("unverified external theatre photograph: "+venue["id"])
        elif venue.get("photo_file"):
            from scripts.reviewed_venue_media import manifest
            reviewed_photo=manifest().get(venue["id"],{})
            reviewed_local=(reviewed_photo.get("photo_file")==venue["photo_file"]
                and reviewed_photo.get("source_url")==venue.get("photo_source_url")
                and reviewed_photo.get("credit")==venue.get("photo_credit")
                and bool(reviewed_photo.get("license"))
                and str(venue.get("photo_license","")).startswith(reviewed_photo["license"])
                and str(venue.get("photo_source_url","")).startswith("https://"))
            if not reviewed_local and (not isinstance(venue.get("photo_source_url"),str) or not venue["photo_source_url"].startswith("https://commons.wikimedia.org/wiki/File:")):
                raise ValueError("theatre photo needs provenance: "+venue["id"])
        elif venue.get("status")!="sede_storica_cessata" and venue.get("photo_status")!="review_pending":
            raise ValueError("theatre photo missing: "+venue["id"])
        # An acquired calendar with no future recite differs from an
        # official calendar that has not yet been ingested.
        if venue.get("calendar_status") not in ("acquired","not_acquired"):
            raise ValueError("missing calendar acquisition state: "+venue["id"])
        if re.search(r"sede teatrale censita|le rappresentazioni saranno collegate|calendario non ancora acquisito",venue["description"],re.I):
            raise ValueError("generic theatre card: "+venue["id"])
        if not venue["source_url"].startswith("https://"):
            raise ValueError("source must be HTTPS")
        if venue.get("website") and not str(venue["website"]).startswith("https://"):
            raise ValueError("website must be HTTPS")
        route=venue["city_slug"]+"/"+venue["slug"]
        if venue["id"] in ids or route in routes:
            raise ValueError("duplicate national venue identity or route")
        ids.add(venue["id"])
        routes.add(route)
        if venue.get("canonical_venue_id"):
            authority=existing.get(venue["canonical_venue_id"])
            if not authority or venue["slug"]!=authority["slug"] or venue["city_slug"]!=authority["city_slug"] or (
                venue["id"]!=authority["id"] and not re.fullmatch(r"oa-vd-\d{6}",venue["id"])
            ):
                raise ValueError("existing performance venue identity changed")
        elif not re.fullmatch(r"oa-vd-\d{6}",venue["id"]):
            raise ValueError("new venues require reserved directory-only IDs")
    # An approved production can autonomously promote a directory-only
    # venue into the canonical performance registry (e.g. Carlo Felice).
    # Match by the *already verified* city/venue route, not by display name;
    # keep the directory ID and public URL stable rather than duplicating it.
    by_route={v["city_slug"]+"/"+v["slug"]:v for v in venues}
    for authority in existing.values():
        route=authority["city_slug"]+"/"+authority["slug"]
        matched=by_route.get(route)
        if matched is None:
            # A brand new performance venue without an editorial profile
            # must not block publication of independently verified recite.
            # It will still be discoverable via the performance feed.
            continue
        if matched["id"]!=authority["id"]:
            if matched.get("canonical_venue_id") not in (None,authority["id"]):
                raise ValueError("conflicting canonical venue association")
            matched["canonical_venue_id"]=authority["id"]
        # A canonical venue is already evidenced by verified performances.
        matched["calendar_status"]="acquired"
    orgs=source.get("related_organizations",[])
    if not isinstance(orgs,list) or any(not isinstance(o,dict) or o.get("kind") not in ("festival","circuito","organizzatore") for o in orgs):
        raise ValueError("invalid non-venue organization")
    return {"schema_version":1,"reviewed_on":source["reviewed_on"],
            "venues":sorted(venues,key=lambda x:x["id"]),
            "related_organizations":orgs}


def publish(*, check:bool=False)->dict:
    source=json.loads(SOURCE.read_text(encoding="utf-8"))
    registry=json.loads(CANONICAL.read_text(encoding="utf-8"))
    result=build(source,registry)
    content=(json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode("utf-8")
    if check:
        if not OUTPUT.is_file() or OUTPUT.read_bytes()!=content:
            raise ValueError("national venue directory requires regeneration")
    else:
        OUTPUT.parent.mkdir(parents=True,exist_ok=True)
        OUTPUT.write_bytes(content)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    result=publish(check=args.check)
    print(json.dumps({"venues":len(result["venues"]),"organizations":len(result["related_organizations"])}))
