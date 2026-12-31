"""Conservative discovery of official season production links; no recita publication.

Three explicitly listed index pages are robots-gated at every run. We record
only exact-origin candidate URLs, never follow them or infer performance data.
"""
from __future__ import annotations
import argparse
import hashlib
from functools import lru_cache
import json
import re
import sqlite3
import time
from datetime import datetime,timedelta,timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin,urlsplit

from opera_atlas.source_diagnostics import validation_stage
from opera_atlas.controlled_fetch import AccessDenied,FetchUnavailable,fetch_official_html
from opera_atlas.db import connect,migrate
from scripts.daily_ingest import _write_atomic
from scripts.publish_catalog_v2 import ROOT

# Explicitly reviewed non-operatic/utility links encountered in the first
# successful live scan. Future unknown URLs remain candidates for review.
# A URL is never considered an opera merely because it shares a URL prefix.
EXCLUDED_HAYDN_ANCILLARY=re.compile(
    r"(?i)^(?:oper-a-intro(?:-[0-9]+)?|oper-a-backstage-under-35(?:-[0-9]+)?|"
    r"dai-libri-allopera(?:-[0-9]+)?)$"
)
EXCLUDED_PATHS={
    # Camogli's Gala lirico is a standalone gala/concert, not a staged opera.
    "camogli-spazio-musica-rolling": frozenset({"gala-lirico"}),
    # The Regio 2026/27 index mixes opera with dance, a concert oratorio
    # and two shortened adaptations. These exact pages were
    # reviewed against the theatre's own descriptions.
    "regio-torino-rolling-opera": frozenset({
        "lo-schiaccianoci", "roberto-bolle-and-friends", "tokyo-ballet",
        "juditha-triumphans", "la-boheme-il-primo-amore", "la-tragedie-de-carmen",
    }),
    # This is the Euritmus season overview, not an individual ticketed event.
    "rovereto-zandonai-rolling-opera": frozenset({"2454-2"}),
    "rovereto-rosmini-rolling-opera": frozenset({"2454-2"}),
    # Reviewed 2026 official festival programme: pop, science performance,
    # dance, prose, a music/theatre tribute and a masterclass.
    "taormina-arte-rolling-opera": frozenset({
        "blu-planetaria", "interference", "madame-tour-estate-2026",
        "la-cena", "bellini-alla-norma", "roberta-torre-masterclass",
    }),
    # Explicit observed navigation from Taormina Opera Festival and InPrimaFila;
    # classify old cached records as excluded rather than keeping them in review.
    "taormina-opera-festival-rolling": frozenset({
        "consiglio-di-amministrazione",
        "atti",
        "sostieni",
        "soci",
        "statuto",
        "gallery",
        "cookie-policy",
        "chi-siamo",
        "bandi-e-gare",
        "press",
        "contattaci",
        "luoghi",
        "media",
        "complessi-artistici",
        "amministrazione-trasparente",
        "enrico-castiglione-conquista-new-york-con-la-sua-carmen-standing-ovation-tra-i-grattacieli-di-manhattan",
    }),
    # Exact non-event navigation pages observed in Mantova. Never exclude
    # titled opera or gala pages from this source based on generic terms.
    "mantova-sociale-rolling-opera": frozenset({
        "sostieni-il-teatro.aspx", "contatti.aspx", "storia.aspx",
        "affitta-il-teatro.aspx", "eventi-1.aspx", "instagram.aspx",
        "archivio-eventi-del-ridotto-1.aspx", "il-ridotto-del-teatro.aspx",
        "facebook.aspx", "le-sale.aspx", "erogazioni-ministeriali.aspx",
        "youtube.aspx", "dove-siamo.aspx", "privacy-policy.aspx",
        "affitta-il-ridotto.aspx", "tag-directory-1.aspx",
        "biglietteria.aspx", "sitemap.aspx", "dove-parcheggiare.aspx",
        "top-ricerche.aspx",
        # A cancelled gala, a 2023 foyer recital and a 2014 school-only
        # outreach event are not publicly ticketed opera productions.
        "annullato-gala-lirico.aspx",
        "lirica-nel-foyer-aperitivo-in-musica.aspx",
        "opera-domani-aida-amore-e-coraggio.aspx",
    }),
    # Vicenza festival: administrative and navigation pages, not performances.
    "vicenza-olimpico-rolling-opera": frozenset({
        "sponsor", "credits", "sostieni", "contacts", "supporters",
        "privacy-policy", "vil", "eventi",
        # First-party pages cover a shop-window music initiative and a
        # museum exhibition/inauguration, not a staged lyric opera.
        # Official event page describes this exact 2026 outing as a
        # "riduzione in forma di concerto" at Castello di Romeo, not a
        # staged opera at Teatro Olimpico; future full stagings are unaffected.
        "le-nozze-di-figaro-mozart",
        "vetrine-vestono-lirica",
        "olimpichetto-il-ritorno-di-un-ambasciatore",
    }),
    # Sabbioneta festival is mixed programme: a Christmas concert is
    # not an opera even though the festival is called chamber OPERA.
    "sabbioneta-antica-rolling-opera": frozenset({
        "gran-concerto-di-natale",
        "sipario-allorgano-per-santa-cecilia",
        "edipo",
    }),
    # Exact Teatro Lirico Giorgio Gaber page: the official description identifies
    # Dream as a musical, not an opera production.
    "lirico-gaber-milano-rolling-opera": frozenset({
        "dream-viaggio-nel-cuore-dellafrica-2",
    }),
    "cosenza-inprimafila-rolling-opera": frozenset({
        "stagione-l-altro-teatro-cosenza",
        "capodanno-2027-tributo-vasco-synphony-cosenza",
        "casa-delle-culture-cosenza",
        # Reviewed source-specific non-opera tickets: spoken theatre,
        # symphonic concert and a musical charity event, not staged opera.
        "lisistrata-cosenza",
        "picchi-e-pero-cosenza",
        "l-anima-e-il-tempo-cosenza",
        "il-medico-dei-pazzi-cosenza",
        "oltre-l-indifferenza-cosenza",
        # Teatro dell'Acquario's 29 Nov 2026 Odyssey is spoken theatre
        # at Cinema Teatro Italia/Tieri, not an opera at Teatro Rendano.
        "odissea-cosenza",
        # Reviewed non-opera concert, age-restricted rehearsal and season
        # overview; individual public opera ticket pages remain eligible.
        "neri-per-caso-cosenza",
        "prova-generale-le-nozze-di-figaro-cosenza",
        "stagione-completa-teatro-rendano-cosenza",
        # Individually reviewed non-opera events at Cosenza.
        "il-regalo-perfetto-cosenza",
        "sasa-calabrese-in-una-goccia-di-splendore-cosenza",
    }),
    # Exact published 2026 ROF concert, outreach and recital pages.
    # Keep productions such as Il viaggio a Reims, La scala di seta,
    # L'occasione fa il ladro and Le siège de Corinthe eligible.
    "pesaro-rof-2026": frozenset({
        "concerti-di-belcanto", "festival-giovane", "stabat-mater",
        "florez-30",
        "incontri", "rossinimania",
    }),
    # The festival mixes opera with chamber concerts, pop and jazz.
    # Exclusions require individually recognisable original programme slugs;
    # no global keyword or "family" exclusion is permitted.
    "trapani-luglio-musicale-2026": frozenset({
        # Editorial review: Una nota per la pace is not an opera performance.
        "una-nota-per-la-pace",
        "io-e-te",
        "new-saxophone-orchestra",
        "duo-resonans",
        "duo-monica-leone-michele-campanella",
        "quartetto-vocale-faraualla",
        "omaggio-a-lelio-luttazzi",
        "orchestra-nazionale-barocca-dei-conservatori",
        "concerto-di-natale",
        "concerto-di-capodanno",
        "sicily-jazz-concert",
        # The official 2026 genre index labels these as dance and concerts.
        "romeo-e-giulietta", "food-ensemble", "quintetto-sospeso",
        # First-party 2026 season lists these as chamber/choral concerts,
        # not operatic productions.
        "american-dream", "requiem-k-626", "verdi-sogno-e-passione",
        "passantino-incontra-brioschi",
        "bruno-canino",
        "omaggio-a-bowie-cohen-michael-e-prince",
        "lidia-schillaci-canta-i-grandi-cantautori-italiani",
    }),
    "scala-season-2026-27": frozenset({
        "otello-anteprima-under30.html",
    }),
    "arena-festival-2027": frozenset({
        # Explicitly classified non-opera events, never a generic genre guess.
        "romeo-e-giulietta",

        "regolamento", "preparati-allopera", "spettacoli-prossima-stagione",
        "roberto-bolle-friends", "carmina-burana", "kaufmann",
        "paganini-paradise", "domande-frequenti", "artisti",
        "viva-vivaldi",
    }),
    "lirico-cagliari-opera-2027": frozenset({
        "lirico-night", "lo-schiaccianoci", "lo-schiaccianoci-2", "stefano-bollani-and-friends",
    }),
    "parma-opera-2027": frozenset({
        "concerto-di-santa-lucia",
        # Explicitly classified non-opera events, never a generic genre guess.
        "concerto-di-capodanno-27",
        "prima-che-si-alzi-il-sipario-2",
        "guida-allascolto-2",  # official student listening guide
        "orchestra-e-corpo-di-ballo-della-fondazione-arena-di-verona",
        "regio-in-tour-aspettando-mondi-lontani",
        "natale-insieme-2026",
        "verdi-off-los-angeles",
        # Official RegioInsieme describes this as a transmedia,
        # site-specific reinterpretation using selected Otello numbers,
        # not a ticket for Verdi's complete canonical opera.
        "otello-gamification",

        "prima-che-si-alzi-il-sipario", "prove-under30", "prove-aperte",
        "lanno-che-verra", "regio198", "la-principessa-sissi",
    }),
    "massimo-season-2026-27": frozenset({
        # Explicitly classified non-opera events, never a generic genre guess.
        "orchestra-jazz-siciliana-the-brass-group-3",
        "gabriele-ferro-adagi",
        "fabio-biondi-beethoven",
        "nuovo-cinema-paradiso",
        "gaetano-despinosa-beethoven",
        "giovanni-sollima-beethoven",
        "robert-trevino-ravel",
        "despinosa-beethoven-settima",
        "recital-minasyan-brownlee",
        "concerto-di-capodanno-3",
        "orchestra-nazionale-dei-conservatori-2",
        "omaggio-a-salvatore-sciarrino-klangforum-wien",
        "orchestra-nazionale-barocca-dei-conservatori-4",
        "orchestra-del-conservatorio-scarlatti-2",
        "biancaneve-2",
        "recital-daniil-trifonov",
        "lo-schiaccianoci-4",
        "gabriele-ferro-beethoven",
        "non-dirmi-che-hai-paura",

        "biancaneve", "il-grande-gatsby", "sylvia", "balanchine-caikovskij",
        "lo-schiaccianoci",
    }),
    "bellini-catania-opera-2026-27": frozenset({
        "concerto-di-capodanno-12",
        # Official Bellini season press release identifies La bella
        # addormentata (1–6 December 2026, Metropolitan) as a ballet in
        # three acts by Tchaikovsky. An Opera e Balletto calendar alone
        # cannot establish operatic genre. The two Sangiorgi chamber operas
        # from the same official index remain reviewable.
        "la-bella-addormentata-5",
    }),
    # Confirmed non-lyric stage production: Lucio Dalla songs are arranged
    # into a contemporary pop-opera. Atlas indexes only lyric operas.
    "modena-teatro-opera-2026-27": frozenset({"lanno-che-verra", "leos-janacek-thomas-ades-vanishings"}),
    "giglio-lucca-opera-2026-27": frozenset({"lanno-che-verra"}),
    "piacenza-opera-2026-27": frozenset({"lanno-che-verra"}),
    "donizetti-opera-2026": frozenset(),
    "teatro-grande-opera-2026": frozenset(),
    "coccia-novara-rolling-opera": frozenset({
        # Exact 2027 Coccia production pages. The official breadcrumb
        # identifies the first two as Danza, and Beethoven 200 as Concerto.
        # Never exclude other works from this mixed-genre theatre index.
        "stagione-27-la-bella-addormentata.html",
        "stagione-27-il-lago-dei-cigni.html",
        "stagione-27-beethoven-200.html",
    }),
    "carlo-felice-season-2026-27": frozenset({
        "lo-schiaccianoci", "giselle", "il-lago-dei-cigni",
        "deledda", "sergio-bernal-dance-company",
        "the-phantom-of-the-opera",
    }),
    "petruzzelli-opera-2026": frozenset({
        # Official programme title is the classical ballet, not an opera.
        "le-lac-des-cygnes-il-lago-dei-cigni-12-15-novembre",
    }),
    # The Haydn first-party page identifies a children's *interactive musical*
    # based on Rossini, rather than a full staging of his canonical opera.
    # Ticketed Family access does not by itself establish operatic identity.
    "haydn-rolling-opera": frozenset({
        "il-barbiere-di-siviglia-e-la-rosa-incantata",
    }),
    "asti-alfieri-rolling-opera": frozenset({"concerto-di-capodanno"}),
    "petruzzelli-opera-2027": frozenset({
        # Tchaikovsky\u0027s Nutcracker is a ballet, even in an opera/ballet index.
        "lo-schiaccianoci-di-petr-ilic-cajkovskij-11-14-febbraio",
    }),
    "opera-roma-season-2026-27": frozenset({
        # The official production credits specify a spoken theatrical text
        # with music by various authors, not an individually composed opera.
        # Never conflate this title with Rossini's La Cenerentola.
        "le-cenerentole-quattro-donne-una-storia",
    }),
    "pisa-future-calendar": frozenset({
        # Pre-performance introduction in the Ridotto, not the public opera.
        "guida-allopera-loccasione-fa-il-ladro",
    }),
    "fenice-opera-2026-27": frozenset({
        # Individually reviewed December events: concerts, dance and education.
        "stanislavkochanovskyglinkakorsakovtchaikovsky",
        "concerto-di-capodanno-2027",
        "les-etoiles",
        "concerto-di-natale-duomo-di-mestre",
        "marco-gemmani-e-la-cappella-marciana",
        "saverio-tasca-vibes-trio",
        "langelo-vola-sulle-ali-della-pace",  # mixed music programme in hospital
        "tomorrows-jazz-night",  # jazz concert
        "gyorgy-kurtag-compie-100-anni",
        "alevtinaiofferachmaninovtchaikovsky",
        "il-ritorno-degli-aiutanti-di-babbo-natale-per-le-famiglie",
        "alevtinaioffeunder35",
        "vinicio-capossela-e-pierpaolo-capovilla",
        "gaia-banfi-lultima-maccaia",
        "zsigmond-gerloczy",
        "percorsi-della-danza-cinema-e-danza-il-musical",
        "concertoriccardofrizzasinopoliperosi",
    }),
}

@lru_cache(maxsize=1)
def reviewed_nonopera_candidates()->frozenset[tuple[str,str]]:
    """Exact official pages reviewed for genre. Unknown future pages stay live."""
    path=ROOT/"data"/"reviewed-non-opera-candidates.json"
    if not path.exists():
        return frozenset()
    doc=json.loads(path.read_text(encoding="utf-8"))
    if doc.get("schema_version")!=1:
        raise ValueError("invalid reviewed non-opera decisions")
    result=set()
    for row in doc.get("decisions",[]):
        key,url=row.get("source_key"),row.get("source_url")
        if (not key or not isinstance(url,str) or not url.startswith("https://")
            or row.get("evidence_url")!=url or not row.get("title") or not row.get("reason")
            or (key,url) in result):
            raise ValueError("invalid reviewed non-opera decision")
        result.add((key,url))
    return frozenset(result)


def excluded_nonopera(key:str,url:str)->bool:
    if (key,url) in reviewed_nonopera_candidates():
        return True
    # Exact editorial exclusion: this 90-minute 2026 academy adaptation is
    # not a full opera production. Never exclude the complete Mozart opera.
    if url.rstrip("/") == "https://www.tcbo.it/evento/accademia/il-flauto-magico-short-edition-2026":
        return True
    # Valle d'Itria individual entries end in an ISO date, so classification
    # must compare the full approved production URL rather than its final slug.
    if key=="martina-valle-itria-2026" and url in {
        "https://www.festivaldellavalleditria.it/spettacolo/vennero-da-ogni-dove/2026-07-20",
        "https://www.festivaldellavalleditria.it/spettacolo/approfondimenti/2026-07-18",
        "https://www.festivaldellavalleditria.it/spettacolo/in-orbita-naufragi/2026-07-10",
    }:
        return True
    slug=urlsplit(url).path.rstrip("/").split("/")[-1]
    # The Haydn Opera-area index includes independent educational talks,
    # backstage events and reading events, not ticketed operas. Classify only
    # those exact evergreen title families as ancillary; never use a broad
    # keyword such as "opera", which would hide genuine new commissions.
    if key=="haydn-rolling-opera" and EXCLUDED_HAYDN_ANCILLARY.fullmatch(slug):
        return True
    return slug in EXCLUDED_PATHS.get(key,frozenset())

def reviewed_source_urls()->set[str]:
    """URLs already published as a canonical opera OR a verified program.

    A multi-work program is one ticketed event. Its official URL must leave
    the candidate queue just as a solo staging does; never infer publication
    merely from the presence of a source URL in an evidence checkpoint.
    """
    from scripts.build_verified_catalog import MANIFEST
    document=json.loads(MANIFEST.read_text(encoding="utf-8"))
    reviewed={row["source_url"] for row in document["productions"]}
    # Aosta publishes one ticket page per exact date. Only the canonical
    # published ticket map proves the second page is already catalogued.
    from opera_atlas.aosta_splendor_rolling import eligible as aosta_page
    for production in document["productions"]:
        if production.get("municipality")=="Aosta" and production.get("venue")=="Teatro Splendor":
            known=dict(production["dates"])
            reviewed.update(url for day,url in production.get("ticket_source_urls",{}).items()
                            if day in known and aosta_page(url))

    # Santa Cecilia's English detail and Italian calendar detail identify the
    # same published production. The calendar exposes the Italian URL.
    from opera_atlas.santa_cecilia_opera import published_detail_alias
    for production in document["productions"]:
        alias = published_detail_alias(production)
        if alias:
            reviewed.add(alias)
    # Retain the individual official ticket sources of consolidated Camogli recite.
    from scripts.publish_catalog_v2 import REGISTRY
    from scripts.consolidate_camogli_2026 import GROUPS
    registry=json.loads(REGISTRY.read_text(encoding="utf-8"))
    for title,slug,dates in GROUPS:
        for day,suffix in dates:
            url=f"https://www.teatrosocialecamogli.it/evento/{slug}{suffix}/"
            for product in document["productions"]:
                if (product.get("title")!=title or product.get("venue")!="Teatro Sociale di Camogli"
                    or [day,"20:00"] not in product.get("dates",[])):
                    continue
                perf=registry["performances"].get(product["key"]+"|"+day,{})
                if perf.get("original_ticket_source_url")==url:
                    reviewed.add(url)
    # The official Carnival package includes the very same already published
    # Puccini recital, followed by a cocktail; it is not a second recital.
    # Close only while the exact canonical February 7 performance exists.
    if any(p.get("key") == "fenice-madama-butterfly-2027"
           and p.get("title") == "Madama Butterfly"
           and p.get("composer") == "Giacomo Puccini"
           and p.get("municipality") == "Venezia"
           and ["2027-02-07", "17:00"] in p.get("dates", [])
           for p in document["productions"]):
        reviewed.add("https://www.teatrolafenice.it/event/madama-butterfly-carnival-cocktail/")
    from opera_atlas.itinerant import reviewed as reviewed_tours,validate_production
    tours=reviewed_tours()
    for row in document["productions"]:
        if row.get("key") in tours:
            validate_production(row,tours)
            # Both rounds actually have canonical performances, not merely
            # a listing in the reviewed but unpublished tour registry.
            reviewed.update(x["source_url"] for x in row["performance_locations"].values())
    programs=ROOT/"public"/"catalog"/"programs.json"
    if programs.exists():
        feed=json.loads(programs.read_text(encoding="utf-8"))
        if feed.get("schema_version")!=1 or not isinstance(feed.get("programs"),list):
            raise ValueError("invalid published program feed")
        for item in feed["programs"]:
            if (not isinstance(item,dict)
                or not isinstance(item.get("source_url"),str)
                or not isinstance(item.get("source_key"),str)
                or not eligible(item["source_key"],item["source_url"])
                or not isinstance(item.get("components"),list)
                or len(item["components"])<2
                or not isinstance(item.get("performances"),list)
                or not item["performances"]):
                raise ValueError("unverified program in published feed")
            reviewed.add(item["source_url"])
            if item["source_key"]=="haydn-rolling-opera" and item.get("haydn_composite_signature"):
                reviewed.update(u for u in item.get("ticket_source_urls",{}).values()
                                if eligible(item["source_key"],u))
            if item["source_key"].startswith("reviewed-double-bill-"):
                from scripts.reviewed_double_bills import REGIO, PAVIA
                reviewed.update(u for u in item.get("source_urls", [])
                                if u in (REGIO + "pagliacci", REGIO + "cavalleria-rusticana", PAVIA))
    # Ticket details for the Gregorianum programme refer to the same
    # published productions as the festival landing page. Require the exact
    # canonical venue, public showtime and programme source before closing.
    for key, url, date in (
        ("gregorianum-2027-vedova-allegra",
         "https://www.mailticket.it/evento/54728/la-vedova-allegra", "2027-02-28"),
        ("gregorianum-2027-flauto-magico",
         "https://www.mailticket.it/evento/54729/il-flauto-magico", "2027-04-18"),
    ):
        if any(p.get("key") == key and p.get("municipality") == "Milano"
               and p.get("venue") == "Teatro Gregorianum"
               and p.get("source_url") == "https://mailticket.it/rassegna-custom/135/invito-all-opera-2026-2027"
               and [date, "16:00"] in p.get("dates", [])
               for p in document["productions"]):
            reviewed.add(url)
    # The tourism calendar repeats the festival's published production.
    if any(p.get("key") == "csa-2027-cosi"
           and p.get("title") == "Così fan tutte"
           and p.get("composer") == "Wolfgang Amadeus Mozart"
           and p.get("municipality") == "Città Sant’Angelo"
           and p.get("venue") == "Teatro Comunale"
           and p.get("source_url") == "https://www.csamusicfestival.it/stagione2022/"
           and all(d in p.get("dates", []) for d in
                   (["2027-05-21", "20:00"], ["2027-05-23", "18:00"]))
           for p in document["productions"]):
        reviewed.add("https://visitcittasantangelo.it/evento/citta-santangelo-music-festival-2026-2027-2/")
    from scripts.reviewed_dated_exclusions import reviewed_urls
    reviewed.update(reviewed_urls())
    return reviewed

# Individually reviewed first-party event URLs for editions before the
# monitored 2026/27 window. These are genuine opera, never non-opera.
# Keep this list source/URL scoped: a newer production with the same title
# (including La traviata-v3) must remain eligible for publication.
ARCHIVAL_OFFICIAL_EVENTS = {
    ("mantova-sociale-rolling-opera", "https://www.teatrosocialemantova.it/it-it/tosca.aspx"): 2018,
    ("mantova-sociale-rolling-opera", "https://www.teatrosocialemantova.it/it-it/cavalleria-rusticana-la-serva-padrona.aspx"): 2017,
    ("mantova-sociale-rolling-opera", "https://www.teatrosocialemantova.it/it-it/madama-butterfly.aspx"): 2017,
    ("mantova-sociale-rolling-opera", "https://www.teatrosocialemantova.it/it-it/la-traviata.aspx"): 2022,
    ("mantova-sociale-rolling-opera", "https://www.teatrosocialemantova.it/it-it/la-traviata-giuseppe-verdi.aspx"): 2014,
    ("mantova-sociale-rolling-opera", "https://www.teatrosocialemantova.it/it-it/la-traviata-v2.aspx"): 2022,
    # The v1 Mantova page has no performance header; its ticket instructions explicitly
    # require collecting booked boxes on 30 November 2016. This is evidence of
    # a legacy sale, NOT evidence of a 2016 performance date.
    ("mantova-sociale-rolling-opera", "https://www.teatrosocialemantova.it/it-it/la-traviata-v1.aspx"): 2016,
    ("taormina-opera-festival-rolling", "https://www.taorminaoperafestival.org/la-grande-lirica-torna-al-teatro-antico-di-taormina-con-la-traviata-secondo-castiglione/"): 2025,
}

def classify(key:str,url:str,reviewed:set[str])->str:
    from opera_atlas.catania_season_brochure import KEY as CATANIA, brochure_url, matches_published_slots
    if key == CATANIA and brochure_url(url):
        from scripts.build_verified_catalog import MANIFEST
        from scripts.collect_candidate_details import OUTPUT as DETAILS
        evidence = json.loads(DETAILS.read_text(encoding="utf-8")) if DETAILS.exists() else {"evidence":[]}
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        observations = [row for row in evidence["evidence"] if row.get("source_url")==url and row.get("source_key")==key]
        latest = max(observations,key=lambda row:row.get("checked_at",""),default={})
        return "already_catalogued" if matches_published_slots(latest,manifest) else "needs_review"
    from opera_atlas.rete_lirica_marche import ROLLING_KEYS, eligible_detail
    if key in ROLLING_KEYS and eligible_detail(url):
        # Published pages remain live: their schedule can gain new recite.
        return "needs_review"
    if (key,url) in ARCHIVAL_OFFICIAL_EVENTS:
        return "not_in_official_season"
    # Keep this exact regional season URL eligible as a programme/PDF
    # discovery source, but never treat its full-season date range as a
    # single opera ticket. Individual municipal opera candidates remain live.
    if (key=="rovigo-regione-programma-2026-27"
        and url=="https://www.culturaveneto.it/spettacoli/musica/3563a671-d9b2-46bf-a10d-776af9ab17bc"):
        return "excluded_nonopera"
    # Reviewed exclusions must take precedence over rolling Cilea eligibility.
    if excluded_nonopera(key,url):
        return "excluded_nonopera"
    from opera_atlas.umbria_tour import VENUES as UMBRIA_VENUES
    from opera_atlas.cilea_opera import KEY as CILEA_KEY, eligible as cilea_detail
    if key in UMBRIA_VENUES or (key == CILEA_KEY and cilea_detail(url)):
        # Shared season pages and individual event pages may gain dates.
        # A previously published URL cannot close the live acquisition.
        return "needs_review"
    if key in ("savona-giocosa-rolling-opera","lecce-provincia-season-2027","monteverdi-festival-current-rolling"):
        # One evergreen index contains independent works and recite; an URL
        # match to one published staging never closes the entire source.
        return "needs_review"
    if key in {
        "jesi-trittico-opera-2026","jesi-don-pasquale-opera-2026",
        "jesi-esecuzione-opera-2026","jesi-nabucco-opera-2026",
        "ancona-elisir-opera-2026","ancona-cavalleria-program-2026"}:
        from opera_atlas.marche_2026_parser import PRODUCTIONS,canon
        from scripts.build_verified_catalog import MANIFEST
        selected=PRODUCTIONS[key]
        if selected[5] is not None:
            programs=ROOT/"public"/"catalog"/"programs.json"
            if programs.exists():
                data=json.loads(programs.read_text(encoding="utf-8"))
                if any(x.get("source_key")==key and x.get("source_url")==url
                       for x in data.get("programs",[])):
                    return "already_catalogued"
            return "needs_review"
        catalog=json.loads(MANIFEST.read_text(encoding="utf-8"))
        matches=[x for x in catalog.get("productions",[])
                 if x.get("source_url")==url
                 and x.get("municipality")==("Jesi" if key.startswith("jesi-") else "Ancona")
                 and x.get("venue")==selected[1]
                 and canon(x.get("title",""))==canon(selected[2])
                 and canon(x.get("composer",""))==canon(selected[3])]
        return "already_catalogued" if len(matches)==1 else "needs_review"
    from opera_atlas.donizetti_preview_2027 import URL as preview_url,KEYS as preview_keys,WORKS as preview_works,COMPOSER
    if key in preview_keys and url==preview_url:
        from scripts.build_verified_catalog import MANIFEST
        from scripts.publish_catalog_v2 import normalized
        title,_,venue,expected=preview_works[key]
        slots=[[f"2027-11-{day:02d}",clock] for day,clock in expected]
        catalog=json.loads(MANIFEST.read_text(encoding="utf-8"))
        matches=[p for p in catalog["productions"] if p["source_url"]==url
                 and p["municipality"]=="Bergamo" and p["venue"]==venue
                 and normalized(p["title"])==normalized(title) and p["composer"]==COMPOSER
                 and sorted(p["dates"])==slots]
        return "already_catalogued" if len(matches)==1 else "needs_review"
    if key.startswith("goldoni-livorno-") and key.endswith("-2026-27"):
        from opera_atlas.livorno_opera_parser import SOURCES
        from scripts.build_verified_catalog import MANIFEST
        from scripts.publish_catalog_v2 import normalized
        identity=SOURCES.get(key)
        if identity is None:return "needs_review"
        published=json.loads(MANIFEST.read_text(encoding="utf-8"))
        matching=[p for p in published.get("productions",[])
                  if p.get("source_url")==url and p.get("municipality")=="Livorno"
                  and p.get("venue")=="Teatro Goldoni"
                  and normalized(p.get("title",""))==normalized(identity[0])
                  and normalized(p.get("composer",""))==normalized(identity[1])]
        return "already_catalogued" if len(matching)==1 else "needs_review"
    if key.startswith("ferrara-") and key.endswith("-opera-2026-27"):
        # All five independently verified works share the same exact regional
        # season URL. A published Macbeth must never close the other four
        # candidates merely because they share that official page.
        from opera_atlas.ferrara_regional_parser import records,fold
        from scripts.build_verified_catalog import MANIFEST
        work=records().get(key)
        if work is None:return "needs_review"
        published=json.loads(MANIFEST.read_text(encoding="utf-8"))
        matching=[x for x in published.get("productions",[])
                  if x.get("source_url")==url
                  and fold(x.get("title",""))==fold(work["title"])
                  and fold(x.get("composer",""))==fold(work["composer"])
                  and x.get("municipality")=="Ferrara"
                  and x.get("venue")=="Teatro Comunale Claudio Abbado"]
        return "already_catalogued" if len(matching)==1 else "needs_review"
    if url in reviewed:
        return "already_catalogued"
    return "needs_review"

CONFIG=ROOT/"data"/"season-index-config.json"
OUTPUT=ROOT/"data"/"season-index-candidates.json"
PUBLIC=ROOT/"public"/"catalog"/"season-index-candidates.json"
HEALTH=ROOT/"data"/"season-index-health.json"

class AnchorParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            url=dict(attrs).get("href")
            if isinstance(url,str):self.links.append(url)

class TeatroGrandeSeasonCards(HTMLParser):
    """Collect only canonical detail links from first-party opera cards."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cards=[]
        self.observed_categories=[]
        self.card=None
        self.category_depth=None
        self.depth=0
    def handle_starttag(self,tag,attrs):
        self.depth+=1
        attributes=dict(attrs)
        classes=set((attributes.get("class") or "").split())
        if tag=="article" and "card" in classes:
            self.card={"category":[],"links":[]}
        elif self.card is not None:
            if tag in ("div","span") and "card-category" in classes:
                self.category_depth=self.depth
            if tag=="a" and "card-link" in classes:
                href=attributes.get("href")
                if isinstance(href,str):self.card["links"].append(href)
    def handle_data(self,data):
        if self.card is not None and self.category_depth is not None:
            self.card["category"].append(data)
    def handle_endtag(self,tag):
        if self.card is not None and self.category_depth==self.depth:
            self.category_depth=None
        if self.card is not None and tag=="article":
            category=" ".join(" ".join(self.card["category"]).split()).casefold()
            if category and self.card["links"]:
                self.observed_categories.append(category)
            if category in {"opera","opera e balletto"}:self.cards.extend(self.card["links"])
            self.card=None
            self.category_depth=None
        self.depth=max(0,self.depth-1)

def _teatro_grande_links(index_url:str,html:str,min_links:int)->list[str]:
    index=urlsplit(index_url)
    if (index.scheme!="https" or index.hostname!="teatrogrande.it"
            or index.path!="/it/stagione" or index.query or index.fragment
            or index.username or index.password or index.port is not None):
        raise ValueError("invalid official Teatro Grande season URL")
    parser=TeatroGrandeSeasonCards()
    parser.feed(html)
    results=set()
    for href in parser.cards:
        target=urljoin(index_url,href)
        candidate=urlsplit(target)
        if (candidate.scheme=="https" and candidate.hostname==index.hostname
                and not candidate.query and not candidate.fragment
                and not candidate.username and not candidate.password
                and candidate.port is None
                and eligible("teatro-grande-opera-2026",target)):
            results.add(target)
    if len(results)<min_links:
        # Only an intact listing of explicitly non-opera cards can be empty.
        # Unknown or mixed categories still require investigation.
        non_opera={"concerti","danza","conferenze","i progetti","progetti","educational"}
        if (not results and len(parser.observed_categories)>=3
                and set(parser.observed_categories)<=non_opera):
            return []
        raise ValueError("season index incomplete or structure changed")
    return sorted(results)

class ScopedSeasonAnchors(HTMLParser):
    """Read production anchors only from the official season content block.

    Parma mixes footer/sidebar links with the opera card list; Palermo's
    season page contains a distinct concerts section after opere e balletti.
    """
    def __init__(self,key:str,season_year:int|None=None):
        super().__init__(convert_charrefs=True)
        self.key=key
        self.season_year=season_year
        self.links=[]
        self.in_section=False
        self.heading=None
        self.heading_text=[]
        self.in_anchor=0
        self.in_navigation=0
        self.season_heading_tail=""
    def handle_starttag(self,tag,attrs):
        if tag in ("h1","h2"):
            self.heading=tag
            self.heading_text=[]
        if tag in ("nav","footer"):
            self.in_navigation+=1
            if tag=="footer":self.in_section=False
        if tag=="a":
            if self.in_section and not self.in_navigation:
                href=dict(attrs).get("href")
                if isinstance(href,str):self.links.append(href)
            self.in_anchor+=1
    def handle_data(self,data):
        if self.heading is not None:self.heading_text.append(data)
        if (self.key in ("petruzzelli-opera-2026","petruzzelli-opera-2027")
                and not self.in_anchor and not self.in_navigation):
            # The live Petruzzelli WordPress page renders the year-specific
            # label as an ordinary element, not necessarily as h1/h2.
            # Only an exact, non-navigation year heading opens the scope.
            # The year and label may arrive as separate HTML text nodes
            # (for example inside nested Elementor spans). Limit buffered
            # context to one short heading, never matching navigation links.
            self.season_heading_tail=(" ".join(
                (self.season_heading_tail+" "+data.upper()).split()))[-160:]
            year=str(self.season_year) if self.season_year is not None else self.key.rsplit("-",1)[-1]
            for match in re.finditer(r"(?<![A-Z0-9])OPERA E BALLETTO (20[0-9]{2})(?![0-9])",
                                     self.season_heading_tail):
                self.in_section=(match.group(1)==year)
                self.season_heading_tail=""
                break
    def handle_endtag(self,tag):
        if tag=="a":
            self.in_anchor=max(0,self.in_anchor-1)
        if tag in ("nav","footer"):
            self.in_navigation=max(0,self.in_navigation-1)
        if tag==self.heading:
            label=" ".join(" ".join(self.heading_text).upper().split())
            if self.key=="parma-opera-2027" and tag=="h1":
                if label=="OPERA":self.in_section=True
                elif self.in_section:self.in_section=False
            if self.key in ("donizetti-opera-2026","donizetti-opera-2027") and tag=="h1":
                year=self.season_year or (2027 if self.key.endswith("2027") else 2026)
                if label=="OPERE "+str(year):self.in_section=True
                elif self.in_section:self.in_section=False
            if self.key=="teatro-grande-opera-2026" and tag=="h2":
                if label=="OPERA E BALLETTO":self.in_section=True
                elif self.in_section:self.in_section=False
            if self.key=="reggio-valli-opera-2026-27":
                if tag=="h1" and label.startswith("OPERA STAGIONE"):
                    self.in_section=True
                if tag=="h2" and label=="IN EVIDENZA":
                    self.in_section=False
            if self.key=="piacenza-opera-2026-27" and tag=="h2":
                # The Fondazione season mixes Opera with Concerti, Danza,
                # Young and Eventi. Only the Opera section is approved.
                self.in_section=(label=="OPERA")
            if self.key=="massimo-season-2026-27" and tag=="h2":
                if "CALENDARIO OPERE E BALLETTI" in label:self.in_section=True
                elif self.in_section:self.in_section=False
            self.heading=None
            self.heading_text=[]

def _cilea_season(url):
    from opera_atlas.cilea_opera import year
    try: year(url); return True
    except ValueError:return False

def eligible(key:str,url:str)->bool:
    from opera_atlas.rovigo_public_calendar import KEYS as rovigo_keys, event_slug
    if key in rovigo_keys and event_slug(url):
        return True
    from opera_atlas import santa_cecilia_opera as santa
    if key == santa.KEY:return santa.eligible_detail(url)
    from opera_atlas import ravenna_alighieri_rolling as alighieri
    if key == alighieri.KEY:return alighieri.eligible(url)
    from opera_atlas import livorno_hortus_rolling as hortus
    if key == hortus.KEY:return hortus.eligible(url)
    from opera_atlas import livorno_goldonetta_rolling as goldonetta
    if key == goldonetta.KEY:return goldonetta.eligible(url)
    from opera_atlas import monteverdi_festival_rolling as mv, monteverdi_festival_home as mvhome
    from opera_atlas import bic_rolling as bic
    from opera_atlas import ravenna_festival_rolling as ravenna_fest
    if key == mv.KEY:return mv.eligible(url)
    if key == mvhome.KEY:return url==mvhome.INDEX
    if key == bic.KEY:return bic.eligible(url)
    if key == ravenna_fest.KEY:return ravenna_fest.eligible(url)
    from opera_atlas.matera_camu_rolling import SOURCES as NEW, eligible_detail as new_detail
    if key in NEW:return new_detail(key,url)
    from opera_atlas.arezzo_luni_rolling import SOURCES as LOCAL, eligible_detail as local_detail
    if key in LOCAL:return local_detail(key,url)
    from opera_atlas import cilea_opera as cilea
    if key==cilea.KEY:return cilea.eligible(url) or _cilea_season(url)
    from opera_atlas.umbria_tour import VENUES, season_year
    from opera_atlas.umbria_rolling import announcement_url
    if key in VENUES:
        if announcement_url(url): return True
        try: season_year(url)
        except ValueError: return False
        return True
    from opera_atlas.national_rolling_venues import SOURCES as national, eligible_detail
    if key in national:
        return eligible_detail(key,url)
    from opera_atlas.milano_lirica import SOURCES, eligible_detail as milano_eligible
    if key in SOURCES:
        return milano_eligible(key,url)
    from opera_atlas.new_regional_opera import SOURCES, eligible_detail
    if key in SOURCES:
        return eligible_detail(key,url)
    if key=="regio-torino-rolling-opera":
        from opera_atlas.regio_rolling_opera import eligible_detail
        return eligible_detail(url)
    from opera_atlas.rete_lirica_marche import ROLLING_KEYS, eligible_detail
    if key in ROLLING_KEYS:
        return eligible_detail(url)
    if key.startswith("reviewed-double-bill-"):
        from scripts.reviewed_double_bills import eligible as reviewed_eligible
        return reviewed_eligible(key,url)
    parsed=urlsplit(url)
    if key=="cosenza-inprimafila-rolling-opera":
        from opera_atlas.cosenza_inprimafila_opera import eligible_detail
        return eligible_detail(url)
    if key in ['taormina-arte-rolling-opera','taormina-opera-festival-rolling','taormina-fondazione-rolling-opera']:
        from opera_atlas.taormina_multi_source import eligible_detail
        return eligible_detail(key,url)
    if key=="sabbioneta-antica-rolling-opera":
        from opera_atlas.sabbioneta_antica_opera import eligible_detail
        return eligible_detail(url)
    if key=="vicenza-olimpico-rolling-opera":
        from opera_atlas.vicenza_olimpico_opera import eligible_detail
        return eligible_detail(url)
    if key=="cosenza-rendano-rolling-opera":
        from opera_atlas.cosenza_rendano_opera import eligible_detail
        return eligible_detail(url)
    if key=="mantova-sociale-rolling-opera":
        from opera_atlas.mantova_sociale_opera import eligible_detail
        return eligible_detail(url)
    if key=="napoli-san-carlo-rolling-opera":
        from opera_atlas.napoli_san_carlo import eligible_detail
        return eligible_detail(url)
    if key=="pesaro-rof-2026":
        from opera_atlas.pesaro_rof import eligible_detail
        return eligible_detail(url)
    if key=="martina-valle-itria-2026":
        from opera_atlas.martina_valle_itria import eligible_detail
        return eligible_detail(url)
    if key=="trapani-luglio-musicale-2026":
        from opera_atlas.trapani_luglio_opera import eligible_detail
        return eligible_detail(url)
    if key=="haydn-rolling-opera":
        from opera_atlas.haydn_rolling_opera import eligible_detail
        return eligible_detail(url)
    if key=="asti-alfieri-rolling-opera":
        from opera_atlas.asti_alfieri_parser import eligible_detail
        return eligible_detail(url)
    from opera_atlas.civic_theatres_rolling import SOURCES as CIVIC, eligible as civic_eligible
    if key in CIVIC:return civic_eligible(key,url)
    if key=="aosta-splendor-rolling-opera":
        from opera_atlas.aosta_splendor_rolling import eligible as aosta_detail
        return aosta_detail(url)
    if key=="rimini-galli-rolling-opera":
        from opera_atlas.rimini_galli_rolling import eligible as rimini_detail
        return rimini_detail(url)
    if key=="savona-giocosa-rolling-opera":
        return (parsed.scheme=="https" and parsed.hostname=="operagiocosa.it"
                and parsed.path=="/" and not parsed.query and not parsed.fragment
                and not parsed.username and not parsed.password and parsed.port is None)
    if key=="rho-rolling-opera":
        from opera_atlas.rho_lirica import URL
        return url == URL
    if key=="sassari-de-carolis-rolling-opera":
        from opera_atlas.sassari_future_parser import eligible_detail
        return eligible_detail(url)
    if key=="goldoni-livorno-rolling-lirica":
        from opera_atlas.livorno_future_parser import eligible_detail
        return eligible_detail(url)
    if key=="ravenna-cherubini-rolling-opera":
        from opera_atlas.ravenna_future_parser import eligible_detail
        return eligible_detail(url)
    if key=="camogli-spazio-musica-rolling":
        from opera_atlas.camogli_opera import eligible_detail
        return eligible_detail(url)
    if key=="festival-verdi-rolling":
        from opera_atlas.festival_verdi_future import eligible_detail
        return eligible_detail(url)
    if key=="macerata-festival-rolling":
        from opera_atlas.macerata_future_parser import eligible_detail
        return eligible_detail(url)
    if key=="salerno-verdi-rolling-opera":
        from opera_atlas.salerno_future_parser import eligible_detail
        return eligible_detail(url)
    if key=="filarmonico-verona-rolling-opera":
        from opera_atlas.verona_rolling_opera import eligible_detail
        return eligible_detail(url)
    if key=="coccia-novara-rolling-opera":
        from opera_atlas.novara_future_parser import eligible_detail
        return eligible_detail(url)
    if key=="pisa-future-calendar":
        from opera_atlas.pisa_future_calendar import eligible_detail
        return eligible_detail(url)
    if key in {"chieti-marrucino-season-2027","modena-municipal-opera-2027-28",
          "rovigo-sociale-season-2027-28","treviso-del-monaco-season-2027-28",
          "padova-verdi-season-2027","lecce-provincia-season-2027"}:
        from opera_atlas.six_future_seasons import index_year, SOURCES
        host,kind,_,_=SOURCES[key]
        if kind=="search":
            # The search index itself is explicitly approved, and the
            # discovered official article is checked again on detail fetch.
            try:
                index_year(key,url)
                return True
            except ValueError:
                parsed=urlsplit(url)
                if parsed.scheme!="https" or parsed.hostname!=host or parsed.query or parsed.fragment:
                    return False
                if key.startswith("chieti-"):
                    return bool(re.fullmatch(r"/novita/[a-z0-9-]+/",parsed.path)
                                and re.search(r"stagione-lirica-20\d{2}",parsed.path)
                                and "marrucino" in parsed.path)
                return bool(re.fullmatch(r"/[a-z0-9-]+/",parsed.path)
                            and re.search(r"stagione-lirica",parsed.path)
                            and re.search(r"20\d{2}",parsed.path))
        try:
            index_year(key,url)
            return True
        except ValueError:
            return False
    if key=="sassari-de-carolis-opera-2026":
        return (parsed.scheme=="https" and parsed.hostname=="www.marialisadecarolis.it"
                and parsed.path=="/opera-lirica.aspx"
                and parsed.query in {"id=372","id=373","id=375"}
                and not parsed.fragment and not parsed.username and not parsed.password
                and parsed.port is None)
    if key=="lecce-politeama-opera-2026":
        from opera_atlas.lecce_politeama_parser import eligible_detail
        return eligible_detail(url)
    if parsed.query or parsed.fragment or parsed.username or parsed.password or parsed.port is not None:
        return False
    path=parsed.path.lower().rstrip("/")
    if excluded_nonopera(key,url):
        return False
    if key=="messina-vittorio-opera-2026-27":
        return (parsed.scheme=="https" and parsed.hostname=="www.teatrovittorioemanuele.it"
                and re.fullmatch(r"/evento/[a-z0-9-]+",path) is not None)
    if key=="puccini-torre-del-lago-2027":
        from opera_atlas.puccini_festival_parser import TICKET_URL,TRITTICO_URL
        from opera_atlas.puccini_rolling import eligible_detail
        if url in (TICKET_URL,TRITTICO_URL) or eligible_detail(url):return True
        edition=re.fullmatch(r"/en/(\d{2,3})(?:st|nd|rd|th)-puccini-festival-(20\d{2})/?",parsed.path)
        return bool(parsed.scheme=="https" and
                    parsed.hostname=="www.puccinifestival.it" and edition
                    and 2027<=int(edition[2])<=2099
                    and int(edition[1])==int(edition[2])-1954)
    if key=="spoleto-tls-lirica-2026":
        from opera_atlas.spoleto_municipal_parser import URL as municipal
        return (url==municipal or bool(re.fullmatch(
            r"https://www\.tls-belli\.it/stagione-lirica-20\d{2}/",url)))
    if key=="chieti-marrucino-lirica-2026":
        from opera_atlas.chieti_marrucino_parser import URL
        return url.rstrip("/")==URL.rstrip("/")
    if key=="lecce-provincia-politeama-2026":
        from opera_atlas.lecce_provincia_parser import URL
        return url==URL
    if key=="lecce-apollo-pinocchio-2026":
        return (parsed.scheme=="https" and parsed.hostname=="www.provincia.le.it"
                and path=="/al-via-la-51-stagione-lirica-della-provincia-di-lecce-teatro-di-tradizione-si-inaugura-con-turandot-di-puccini")
    if key=="rovigo-regione-programma-2026-27":
        from opera_atlas.rovigo_regional_program import URL
        return url==URL
    if key=="rovigo-sociale-opera-2026-27":
        from opera_atlas.rovigo_traviata_official import OFFICIAL_URLS
        return (url in OFFICIAL_URLS
                or (parsed.scheme=="https" and parsed.hostname=="www.comune.rovigo.it"
                    and not parsed.query and not parsed.fragment
                    and not parsed.username and not parsed.password
                    and parsed.port is None
                    and path in {
                        "/teatrosociale/dettaglio-teatro/teatrosociale-info/stagione-slider-2026-2027",
                        "/teatrosociale/dettaglio-teatro/eventi/aida",
                        "/teatrosociale/dettaglio-teatro/eventi/cenerentola",
                        "/teatrosociale/dettaglio-teatro/eventi/pimpinone",
                        "/teatrosociale/dettaglio-teatro/eventi/the-telephone",
                    }))
    if key=="padova-verdi-opera-2026":
        return (parsed.scheme=="https" and parsed.hostname=="padovacultura.padovanet.it"
                and path=="/it/attivita-culturali/stagione-lirica-di-padova-2026")
    if key=="treviso-del-monaco-opera-2026-27":
        return path=="/treviso-teatro-del-monaco-stagione-lirica-concertistica-26-27"
    if key=="ravenna-alighieri-cherubini-2027":
        return path in {"/eventi/pagliacci-2", "/eventi/la-cenerentola-4"}
    if key=="coccia-novara-opera-2027":
        return path in {"/stagione-27-rigoletto.html",
                        "/stagione-27-il-barbiere-di-siviglia.html",
                        "/stagione-27-le-nozze-di-figaro.html"}
    if key=="filarmonico-verona-opera-2027":
        from opera_atlas.verona_filarmonico_parser import WORKS
        match=re.fullmatch(r"/teatro-filarmonico-verona/(?:2027/)?([a-z-]+)",path)
        return bool(match and match[1] in WORKS)
    if key=="pisa-verdi-opera-2026-27":
        return path in {"/spettacolo/dido-and-aeneas",
                        "/spettacolo/loccasione-fa-il-ladro-ossia-il-cambio-della-valigia",
                        "/spettacolo/otello", "/spettacolo/aida",
                        "/spettacolo/la-clemenza-di-tito"}
    if key=="salerno-verdi-opera-2026":
        return path in {"/eventi/trovatore-2026", "/eventi/il-signor-bruschino-2026",
                        "/eventi/il-barbiere-di-siviglia-2026", "/eventi/macbeth-2026",
                        "/eventi/la-vedova-allegra-2026", "/eventi/turandot-2026"}
    if key=="macerata-festival-2027":
        return path in {"/macerata-opera-festival/tosca",
                        "/macerata-opera-festival/la-traviata",
                        "/macerata-opera-festival/elisir-damore"}
    if key=="scala-season-2026-27":
        match=re.fullmatch(r"/it/stagione/(20\d{2})-(20\d{2})/opera/[a-z0-9-]+\.html",path)
        return bool(match and int(match.group(2))==int(match.group(1))+1)
    if key=="arena-festival-2027":
        rest=path.removeprefix("/arena-opera-festival/")
        return (path.startswith("/arena-opera-festival/") and
                bool(rest) and "/" not in rest and
                rest not in {"spettacoli","calendario","biglietti",
                             "arena-per-tutti","programma","festival"})
    if key=="fenice-opera-2026-27":
        return path.startswith("/event/") and bool(path.removeprefix("/event/"))
    if key=="donizetti-opera-2026":
        # The official 2026 programme links Alahor to a dated event URL.
        # Accept only the three independently identified opera titles,
        # never general festival events such as brunches or youth previews.
        match=re.fullmatch(
            r"/it/evento/(l-esule-di-roma|alahor-in-granata|"
            r"le-convenienze-ed-inconvenienze-teatrali)"
            r"(?:/(20\d{2}-\d{2}-\d{2}))?",path)
        if not match:return False
        if match[2]:
            from datetime import date
            try:
                if date.fromisoformat(match[2]).year!=2026:return False
            except ValueError:return False
        return True
    from opera_atlas.donizetti_preview_2027 import URL as preview_url,KEYS as preview_keys
    if key in preview_keys and url==preview_url:return True
    if key in preview_keys-{"donizetti-opera-2027"}:return False
    if key=="donizetti-opera-2027":
        # Candidate links are accepted only after extraction from the
        # exact future-year official OPERE section, never generic site crawl.
        match=re.fullmatch(r"/it/evento/[a-z0-9-]+(?:/(20\d{2}-\d{2}-\d{2}))?",path)
        if not match:return False
        if match[1]:
            from datetime import date
            try:
                if date.fromisoformat(match[1]).year<2027:return False
            except ValueError:return False
        return True
    if key=="teatro-grande-opera-2026":
        return bool(re.fullmatch(r"/it/stagioni/20\d{2}/[a-z0-9-]+",path))
    if key=="maggio-fiorentino-calendar-2027":
        return bool(re.fullmatch(r"/events/[a-z0-9-]+",path))
    if key=="opera-roma-season-2026-27":
        return bool(re.fullmatch(r"/spettacoli/[a-z0-9-]+",path))
    if key in ("petruzzelli-opera-2026","petruzzelli-opera-2027"):
        return bool(re.fullmatch(r"/eventi/[a-z0-9-]+",path))
    if key in ("bologna-comunale-opera-2026","bologna-comunale-opera-2027"):
        return bool(re.fullmatch(r"/evento/opera/[a-z0-9-]+-20\d{2}",path))
    if key in ("jesi-opera-season-2027","ancona-opera-season-2027"):
        from opera_atlas.marche_future_parser import SOURCES
        host,venue,pattern,tag=SOURCES[key]
        return parsed.scheme=="https" and parsed.hostname==host and bool(re.fullmatch(pattern,parsed.path))
    if key.startswith("jesi-") and key.endswith("-opera-2026"):
        return path=="/lirica/programma-stagione-lirica-2026"
    if key.startswith("ancona-") and key.endswith("-2026"):
        return path=="/stagione-lirica-2026"
    if key.startswith("goldoni-livorno-") and key.endswith("-2026-27"):
        return path=="/notizie/la-stagione-lirica"
    if key=="ferrara-season-opera-2027-28":
        return (parsed.scheme=="https" and
                parsed.hostname=="spettacolo.emiliaromagnacultura.it" and
                bool(re.fullmatch(
                    r"/it/rassegna/teatro-comunale-ferrara-opera-danza-(20\d{2})-(20\d{2})",
                    path)) and not parsed.query and not parsed.fragment)
    if key.startswith("ferrara-") and key.endswith("-opera-2026-27"):
        return path=="/it/rassegna/teatro-comunale-ferrara-opera-danza-2026-2027"
    if key=="reggio-valli-opera-2026-27":
        return bool(re.fullmatch(r"/spettacolo/[a-z0-9-]+",path))
    if key=="piacenza-opera-2026-27":
        return bool(re.fullmatch(r"/event/[a-z0-9-]+",path))
    if key=="giglio-lucca-opera-2026-27":
        match=re.fullmatch(
            r"/it/cartellone/lirica/stagione-(20\d{2})-(20\d{2})/[a-z0-9-]+",path)
        return bool(match and 2026<=int(match[1])<=2098
                    and int(match[2])==int(match[1])+1)
    if key=="modena-teatro-opera-2026-27":
        return (parsed.scheme=="https"
                and parsed.hostname=="www.teatrocomunalemodena.it"
                and bool(re.fullmatch(r"/spettacolo/[a-z0-9-]+",path)))
    if key=="modena-opera-2026-27":
        return bool(re.fullmatch(
            r"/vivere-modena/eventi/2026/stagione-opera-2026-2027/[a-z0-9-]+",path))
    if key=="bellini-catania-opera-2026-27":
        from opera_atlas.catania_season_brochure import brochure_url
        return bool(re.fullmatch(r"/eventi/[a-z0-9-]+",path)) or brochure_url(url)
    if key=="lirico-cagliari-opera-2027":
        return (bool(re.fullmatch(r"/evento/[a-z0-9-]+",path))
                and not path.startswith("/evento/parliamo-dopera")
                and not path.startswith("/evento/parliamo-d-opera"))
    if key=="verdi-trieste-season-2026-27":
        return bool(re.fullmatch(r"/it/spettacoli/[a-z0-9-]+",path))
    if key=="carlo-felice-season-2026-27":
        return bool(re.fullmatch(r"/spettacolo/[a-z0-9-]+",path))
    if key=="parma-opera-2027":
        return path.startswith("/spettacolo/") and bool(path.removeprefix("/spettacolo/"))
    if key=="massimo-season-2026-27":
        return path.startswith("/event/") and bool(path.removeprefix("/event/"))
    raise ValueError("unknown season index key")

def _messina_future_links(index_url:str,html:str,min_links:int)->list[str]:
    """Review-only links from the official opera category, not its site navigation.

    The category and its exact season heading must agree. Event cards are
    discovered from the official listing markup, regardless of repertoire.
    """
    index=urlsplit(index_url)
    year=re.fullmatch(r"/event_listing_type/opera-(\d{2})-(\d{2})/",index.path)
    if (index.scheme!="https" or index.hostname!="www.teatrovittorioemanuele.it"
            or not year or int(year[1])<26 or int(year[2])!=(int(year[1])+1)%100):
        raise ValueError("invalid future Messina opera season URL")
    if not re.search(r"Tipo\s+di\s+evento:\s*Opera\s+"+year[1]+r"\s*/\s*"+year[2],
                     re.sub(r"<[^>]*>"," ",html),re.IGNORECASE):
        raise ValueError("official Messina opera season heading not confirmed")
    class OperaCards(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.links=[]
        def handle_starttag(self,tag,attrs):
            attrs=dict(attrs)
            if tag=="a" and "wpem-event-action-url" in attrs.get("class","").split():
                if attrs.get("href"):
                    self.links.append(attrs["href"])
    parser=OperaCards()
    parser.feed(html)
    urls=set()
    for href in parser.links:
        url=urljoin(index_url,href)
        candidate=urlsplit(url)
        if (candidate.scheme=="https" and candidate.hostname==index.hostname
                and not candidate.query and not candidate.fragment
                and not candidate.username and not candidate.password
                and candidate.port is None and
                re.fullmatch(r"/evento/[a-z0-9-]+/",candidate.path)
                and not excluded_nonopera("messina-vittorio-opera-2026-27",url)):
            urls.add(url)
    if len(urls)<min_links:
        raise ValueError("season index incomplete or structure changed")
    return sorted(urls)


def _donizetti_future_links(index_url:str,html:str,min_links:int)->list[str]:
    """Only cards under the matching future OPERE heading become candidates."""
    index=urlsplit(index_url)
    season=re.fullmatch(r"/it/opere-(20\d{2})/",index.path)
    if (index.scheme!="https" or index.hostname!="www.donizettiopera.org"
        or index.query or index.fragment or not season
        or not 2027<=int(season[1])<=2099):
        raise ValueError("invalid official Donizetti future index")
    year=int(season[1])
    parser=ScopedSeasonAnchors("donizetti-opera-2027",season_year=year)
    parser.feed(html)
    results=set()
    for href in parser.links:
        target=urljoin(index_url,href)
        path=urlsplit(target).path.rstrip("/").split("/")
        if len(path)>4 and re.fullmatch(r"20\d{2}-\d{2}-\d{2}",path[-1]):
            if path[-1][:4]!=str(year):continue
        if eligible("donizetti-opera-2027",target):
            results.add(target)
    if len(results)<min_links:
        from opera_atlas.donizetti_preview_2027 import URL,parse_preview
        if index_url==URL:
            parse_preview(html,url=index_url)
            if min_links<=1:return [index_url]
        raise ValueError("season index incomplete or structure changed")
    return sorted(results)


def extract(key:str,index_url:str,html:str,min_links:int)->list[str]:
    from opera_atlas.rovigo_public_calendar import KEYS as rovigo_keys, index_links, season_year
    if key in rovigo_keys and season_year(index_url) is not None and html.lstrip().startswith("{"):
        return index_links(html,index_url,min_links)
    from opera_atlas import santa_cecilia_opera as santa
    if key == santa.KEY:
        if index_url != santa.INDEX:raise ValueError("unapproved Santa Cecilia index")
        return santa.extract_index(html)[0]
    from opera_atlas import ravenna_alighieri_rolling as alighieri
    if key == alighieri.KEY:return alighieri.extract_index(html,index_url)
    from opera_atlas import livorno_hortus_rolling as hortus
    if key == hortus.KEY:return hortus.extract_index(html,index_url)
    from opera_atlas import livorno_goldonetta_rolling as goldonetta
    if key == goldonetta.KEY:return goldonetta.extract_index(html,index_url)
    from opera_atlas import monteverdi_festival_rolling as mv, monteverdi_festival_home as mvhome
    from opera_atlas import bic_rolling as bic
    if key == mvhome.KEY:return [index_url] if mvhome.parse(html,index_url) else []
    if key == bic.KEY:return bic.extract_index(html,index_url)
    from opera_atlas.matera_camu_rolling import SOURCES as NEW, extract_index as new_index
    if key in NEW:return new_index(html,key=key,url=index_url,min_links=min_links)
    from opera_atlas.arezzo_luni_rolling import SOURCES as LOCAL, extract_index as local_index
    if key in LOCAL:return local_index(html,key=key,url=index_url,min_links=min_links)
    from opera_atlas import cilea_opera as cilea
    if key==cilea.KEY:
        from scripts.publish_catalog_v2 import REGISTRY
        links=cilea.index(html,index_url,json.loads(REGISTRY.read_text(encoding="utf-8")))
        if len(links)<min_links:raise ValueError("Cilea opera programme not verified")
        return links
    from opera_atlas.umbria_tour import VENUES, parse
    if key in VENUES:
        from scripts.publish_catalog_v2 import REGISTRY
        parse(html,key=key,url=index_url,registry=json.loads(REGISTRY.read_text(encoding="utf-8")))
        return [index_url]
    from opera_atlas.national_rolling_venues import SOURCES as national, extract_index
    if key in national:
        return extract_index(html,key=key,url=index_url,min_links=min_links)
    from opera_atlas.milano_lirica import SOURCES, extract_index as milano_index
    if key in SOURCES:
        return milano_index(key,html,url=index_url,min_links=min_links)
    from opera_atlas.new_regional_opera import SOURCES, extract_index
    if key in SOURCES:
        return extract_index(key,html,url=index_url,min_links=min_links)
    if key=="regio-torino-rolling-opera":
        from opera_atlas.regio_rolling_opera import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    from opera_atlas.rete_lirica_marche import ROLLING_KEYS, extract_index
    if key in ROLLING_KEYS:
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="teatro-grande-opera-2026":
        return _teatro_grande_links(index_url,html,min_links)
    if key=="cosenza-inprimafila-rolling-opera":
        from opera_atlas.cosenza_inprimafila_opera import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key in ['taormina-arte-rolling-opera','taormina-opera-festival-rolling','taormina-fondazione-rolling-opera']:
        from opera_atlas.taormina_multi_source import extract_index
        return extract_index(key,html,url=index_url,min_links=min_links)
    if key=="sabbioneta-antica-rolling-opera":
        from opera_atlas.sabbioneta_antica_opera import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="vicenza-olimpico-rolling-opera":
        from opera_atlas.vicenza_olimpico_opera import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="cosenza-rendano-rolling-opera":
        from opera_atlas.cosenza_rendano_opera import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="mantova-sociale-rolling-opera":
        from opera_atlas.mantova_sociale_opera import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="napoli-san-carlo-rolling-opera":
        from opera_atlas.napoli_san_carlo import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="pesaro-rof-2026":
        from opera_atlas.pesaro_rof import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="martina-valle-itria-2026":
        from opera_atlas.martina_valle_itria import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="trapani-luglio-musicale-2026":
        from opera_atlas.trapani_luglio_opera import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="haydn-rolling-opera":
        from opera_atlas.haydn_rolling_opera import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="asti-alfieri-rolling-opera":
        from opera_atlas.asti_alfieri_parser import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="savona-giocosa-rolling-opera":
        from opera_atlas.savona_opera_giocosa_parser import parse_homepage
        if len(parse_homepage(html,url=index_url))<min_links:
            raise ValueError("season index incomplete or structure changed")
        return [index_url]
    if key=="rho-rolling-opera":
        from opera_atlas.rho_lirica import URL
        if index_url != URL or not html:
            raise ValueError("invalid Rho index")
        return [URL]
    if key=="sassari-de-carolis-rolling-opera":
        from opera_atlas.sassari_future_parser import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="goldoni-livorno-rolling-lirica":
        from opera_atlas.livorno_future_parser import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="ravenna-cherubini-rolling-opera":
        from opera_atlas.ravenna_future_parser import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="camogli-spazio-musica-rolling":
        from opera_atlas.camogli_opera import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="festival-verdi-rolling":
        from opera_atlas.festival_verdi_future import extract_index, FARNESE_ARCHIVE
        return sorted(set(extract_index(html,url=index_url,min_links=min_links)) | {FARNESE_ARCHIVE})
    if key=="macerata-festival-rolling":
        from opera_atlas.macerata_future_parser import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="salerno-verdi-rolling-opera":
        from opera_atlas.salerno_future_parser import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="filarmonico-verona-rolling-opera":
        from opera_atlas.verona_rolling_opera import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="coccia-novara-rolling-opera":
        from opera_atlas.novara_future_parser import extract_index
        return extract_index(html,url=index_url,min_links=min_links)
    if key=="pisa-future-calendar":
        from opera_atlas.pisa_future_calendar import extract_calendar
        return extract_calendar(html,url=index_url,min_links=min_links)
    if key in {"chieti-marrucino-season-2027","modena-municipal-opera-2027-28",
          "rovigo-sociale-season-2027-28","treviso-del-monaco-season-2027-28",
          "padova-verdi-season-2027","lecce-provincia-season-2027"}:
        from opera_atlas.six_future_seasons import extract_index
        return extract_index(key,index_url,html,min_links)
    if key=="ferrara-season-opera-2027-28":
        from opera_atlas.ferrara_future_parser import verify_index
        verify_index(html,url=index_url)
        return [index_url]
    if key in ("jesi-opera-season-2027","ancona-opera-season-2027"):
        from opera_atlas.marche_future_parser import verify_index
        verify_index(html,url=index_url,source_key=key)
        return [index_url]
    from opera_atlas.donizetti_preview_2027 import URL as preview_url,KEYS as preview_keys,parse_preview
    if key in preview_keys-{"donizetti-opera-2027"}:
        parse_preview(html,url=index_url)
        if min_links>1:raise ValueError("incomplete preview candidate")
        return [preview_url]
    if key=="donizetti-opera-2027":
        return _donizetti_future_links(index_url,html,min_links)
    if key=="messina-vittorio-opera-2026-27":
        return _messina_future_links(index_url,html,min_links)
    if key=="puccini-torre-del-lago-2027":
        from opera_atlas.puccini_festival_parser import parse_program,modern_ticket_candidate,TICKET_URL,TRITTICO_URL,URL
        from opera_atlas.puccini_rolling import discover_details
        details=discover_details(html,url=index_url) if index_url not in (TICKET_URL,TRITTICO_URL) else []
        # Preserve the reviewed 2027 corroboration when unchanged. For a
        # different programme or future edition, discover independent
        # first-party details instead of imposing last year's repertoire.
        if details and index_url!=URL:
            return details
        try:
            if not parse_program(html,url=index_url):
                raise ValueError("Puccini incomplete official opera calendar")
            return [index_url,TICKET_URL,TRITTICO_URL] if modern_ticket_candidate(html,url=index_url) else [index_url]
        except ValueError:
            if details:
                return details
            raise
    if key=="spoleto-tls-lirica-2026":
        from opera_atlas.spoleto_municipal_parser import URL as municipal,parse_program as parse_municipal
        if index_url==municipal:
            if len(parse_municipal(html,url=index_url))!=3:
                raise ValueError("municipal Spoleto three recite incomplete")
            return [index_url]
        from opera_atlas.spoleto_tls_parser import parse_program
        if not parse_program(html,url=index_url):
            raise ValueError("no verified Spoleto Teatro Nuovo opera showtimes")
        return [index_url]
    if key=="chieti-marrucino-lirica-2026":
        from opera_atlas.chieti_marrucino_parser import parse_program
        if len(parse_program(html,url=index_url))!=7:
            raise ValueError("Chieti official seven recite incomplete")
        return [index_url]
    if key=="lecce-provincia-politeama-2026":
        from opera_atlas.lecce_provincia_parser import parse_program
        if len(parse_program(html,url=index_url))!=6:
            raise ValueError("Province of Lecce six opera showtimes incomplete")
        return [index_url]
    if key=="lecce-apollo-pinocchio-2026":
        from opera_atlas.lecce_apollo_parser import parse_detail
        parse_detail(html,url=index_url)
        return [index_url]
    if key=="rovigo-regione-programma-2026-27":
        from opera_atlas.rovigo_regional_program import approved_programme
        approved_programme(html,url=index_url)
        # The regional article is a verified *programme pointer*, not
        # evidence of any dated performances inside the linked PDF.
        return [index_url]
    if key=="rovigo-sociale-opera-2026-27":
        from opera_atlas.rovigo_traviata_official import OFFICIAL_URLS,parse_official_traviata
        if index_url in OFFICIAL_URLS:
            parse_official_traviata(html,url=index_url)
            return [index_url]
        from opera_atlas.rovigo_opera_parser import identify_season
        identify_season(html,url=index_url)
        return [index_url]

    if key=="padova-verdi-opera-2026":
        from opera_atlas.padova_opera_parser import parse_program
        if len(parse_program(html,url=index_url))!=5:
            raise ValueError("Padova five opera showtimes incomplete")
        return [index_url]
    if key=="treviso-del-monaco-opera-2026-27":
        from opera_atlas.treviso_opera_parser import parse_program
        if len(parse_program(html,url=index_url))!=6:
            raise ValueError("Treviso three-opera calendar is incomplete")
        return [index_url]
    if key.startswith(("jesi-","ancona-")) and key.endswith(("-opera-2026","-program-2026")):
        from opera_atlas.marche_2026_parser import read_program
        read_program(html,source_key=key,url=index_url)
        return [index_url]
    if key.startswith("goldoni-livorno-") and key.endswith("-2026-27"):
        from opera_atlas.livorno_opera_parser import parse_detail
        parse_detail(html,url=index_url,source_key=key)
        return [index_url]
    if key.startswith("ferrara-") and key.endswith("-opera-2026-27"):
        from opera_atlas.ferrara_regional_parser import verified_index_candidate
        if verified_index_candidate(html,source_key=key,url=index_url):
            return [index_url]
        raise ValueError("official Ferrara opera not independently verified")
    season_year=(int(re.fullmatch(r"/opera-e-balletto-(20\d{2})/",urlsplit(index_url).path)[1])
                 if key in ("petruzzelli-opera-2026","petruzzelli-opera-2027")
                 and re.fullmatch(r"/opera-e-balletto-(20\d{2})/",urlsplit(index_url).path)
                 else None)
    parser=(ScopedSeasonAnchors(key,season_year=season_year)
            if key in {"parma-opera-2027","massimo-season-2026-27",
                       "donizetti-opera-2026","teatro-grande-opera-2026",
                       "petruzzelli-opera-2026","petruzzelli-opera-2027",
                       "piacenza-opera-2026-27","reggio-valli-opera-2026-27"}
            else AnchorParser())
    parser.feed(html)
    hostname=urlsplit(index_url).hostname
    result=set()
    from opera_atlas.catania_season_brochure import KEY as CATANIA, brochure_url, linked_brochures
    brochures = linked_brochures(index_url, html) if key == CATANIA else set()
    for href in parser.links:
        url=urljoin(index_url,href)
        parsed=urlsplit(url)
        if parsed.scheme!="https" or parsed.hostname!=hostname or parsed.username or parsed.password or parsed.port is not None:
            continue
        if (parsed.query and key not in {"lecce-politeama-opera-2026",
                                          "sassari-de-carolis-opera-2026",
                                          "sassari-de-carolis-rolling-opera"}) or parsed.fragment:
            continue
        if eligible(key,url) and (key != CATANIA or not brochure_url(url) or url in brochures):
            result.add(url)
    if len(result)<min_links:
        raise ValueError("season index incomplete or structure changed")
    return sorted(result)

def validate_config(config:dict, *, require_complete:bool=True)->list[dict]:
    if config.get("schema_version")!=1 or not isinstance(config.get("sources"),list):
        raise ValueError("invalid season index configuration")
    from opera_atlas.new_regional_opera import SOURCES
    from opera_atlas.milano_lirica import SOURCES as MILANO_SOURCES
    from opera_atlas.national_rolling_venues import SOURCES as national
    from opera_atlas.umbria_tour import VENUES, HOST, season_year
    from opera_atlas.arezzo_luni_rolling import SOURCES as LOCAL
    from opera_atlas.matera_camu_rolling import SOURCES as NEW
    from opera_atlas import santa_cecilia_opera as santa
    from opera_atlas import ravenna_alighieri_rolling as alighieri
    from opera_atlas import livorno_hortus_rolling as hortus
    from opera_atlas import livorno_goldonetta_rolling as goldonetta
    from opera_atlas import monteverdi_festival_rolling as mv, monteverdi_festival_home as mvhome
    from opera_atlas import bic_rolling as bic
    from opera_atlas import ravenna_festival_rolling as ravenna_fest
    allowed={
        mv.KEY:(urlsplit(mv.INDEX).hostname,urlsplit(mv.INDEX).path),
        mvhome.KEY:(urlsplit(mvhome.INDEX).hostname,urlsplit(mvhome.INDEX).path),
        bic.KEY:(urlsplit(bic.INDEX).hostname,urlsplit(bic.INDEX).path),
        ravenna_fest.KEY:(urlsplit(ravenna_fest.INDEX).hostname,urlsplit(ravenna_fest.INDEX).path),
        goldonetta.KEY:(urlsplit(goldonetta.INDEX).hostname,urlsplit(goldonetta.INDEX).path),
        hortus.KEY:(urlsplit(hortus.INDEX).hostname,urlsplit(hortus.INDEX).path),
        alighieri.KEY:(urlsplit(alighieri.INDEX).hostname,urlsplit(alighieri.INDEX).path),
        santa.KEY:(urlsplit(santa.INDEX).hostname,urlsplit(santa.INDEX).path),
        **{key:(urlsplit(info[0]).hostname,urlsplit(info[0]).path) for key,info in NEW.items()},
        **{key:(urlsplit(info[0]).hostname,urlsplit(info[0]).path)
           for key,info in LOCAL.items()},
        **{key:(HOST,"/stagione-lirica/") for key in VENUES},
        "cilea-reggio-rolling-opera":("www.catonateatro.it","/edizione/teatro-cilea-2026/"),
        **{key:(urlsplit(info[0]).hostname,urlsplit(info[0]).path)
           for key,info in national.items()},
        **{key:(urlsplit(info["index"]).hostname,urlsplit(info["index"]).path)
           for key,info in MILANO_SOURCES.items()},
        **{key:(urlsplit(value[0]).hostname,urlsplit(value[0]).path)
           for key,value in SOURCES.items()},
        "regio-torino-rolling-opera":("www.teatroregio.torino.it","/calendario/opera"),
        "rete-marche-rolling-fano":("www.fondazioneliricamarche.it","/"),
        "rete-marche-rolling-fermo":("www.fondazioneliricamarche.it","/"),
        "rete-marche-rolling-ascoli":("www.fondazioneliricamarche.it","/"),
        "cosenza-inprimafila-rolling-opera":("www.inprimafila.net","/index.php/eventi"),
        "taormina-arte-rolling-opera":("festivaltaorminarte.it","/programma/"),
        "taormina-opera-festival-rolling":("www.taorminaoperafestival.org","/"),
        "taormina-fondazione-rolling-opera":("www.fondazione-taormina.it","/eventi"),
        "sabbioneta-antica-rolling-opera":("sabbionetaoperafestival.it","/eventi/"),
        "vicenza-olimpico-rolling-opera":("www.vicenzainlirica.it","/"),
        "cosenza-rendano-rolling-opera":("www.teatrorendanocosenza.it","/lirica-2/"),
        "mantova-sociale-rolling-opera":("www.teatrosocialemantova.it","/it-it/ricerca.aspx"),
        "napoli-san-carlo-rolling-opera":("www.teatrosancarlo.it","/spettacoli/"),
        "pesaro-rof-2026":("www.rossinioperafestival.it","/archivio/stagione-2026/"),
        "martina-valle-itria-2026":("www.festivaldellavalleditria.it","/programma-2026"),
        "trapani-luglio-musicale-2026":("www.lugliomusicale.it","/it/luglio-musicale-stagioni/stagione-2026/"),
        "haydn-rolling-opera":("www.haydn.it","/eventi/area/opera"),
        "asti-alfieri-rolling-opera":("www.teatroalfieriasti.it","/events/categoria/fuori-abbonamento/"),
        "cesena-bonci-rolling-opera":("cesena.emiliaromagnateatro.com","/"),
        "massa-guglielmi-rolling-opera":("www.teatroguglielmi.it","/spettacoli"),
        "carpi-comunale-rolling-opera":("teatrocarpi.it","/shows-category/musica-classica/"),
        "aosta-splendor-rolling-opera":("saisonculturellevda.it","/spettacoli/musica/"),
        "rimini-galli-rolling-opera":("www.comune.rimini.it","/vivere-il-comune/luoghi/centro-la-cultura/teatro-amintore-galli"),
        "savona-giocosa-rolling-opera":("operagiocosa.it","/"),
        "sassari-de-carolis-opera-2026":("www.marialisadecarolis.it","/opere-liriche.aspx"),
        "rho-rolling-opera":("www.teatrocivicorho.com","/glispettacoli/lalirica"),
        "sassari-de-carolis-rolling-opera":("www.marialisadecarolis.it","/opere-liriche.aspx"),
        "messina-vittorio-opera-2026-27":("www.teatrovittorioemanuele.it","/event_listing_type/opera-26-27/"),
        "lecce-apollo-pinocchio-2026":("www.provincia.le.it","/al-via-la-51-stagione-lirica-della-provincia-di-lecce-teatro-di-tradizione-si-inaugura-con-turandot-di-puccini/"),
        "lecce-politeama-opera-2026":("www.politeamagreco.it","/programmazione.asp"),
        "lecce-provincia-politeama-2026":("www.provincia.le.it","/https-www-provincia-le-it-al-via-la-51-stagione-lirica-della-provincia-di-lecce-lunedi-9-novembre-la-conferenza-stampa-di-presentazione-del-cartellone-2026/"),
        "puccini-torre-del-lago-2027":("www.puccinifestival.it","/en/73rd-puccini-festival-2027/"),
        "spoleto-tls-lirica-2026":("www.tls-belli.it","/stagione-lirica-2026/"),
        "chieti-marrucino-lirica-2026":("comune.chieti.it","/novita/presentata-la-stagione-lirica-2026-del-teatro-marrucino-tra-tradizione-innovazione-e-celebrazioni-culturali/"),
        "chieti-marrucino-season-2027":("comune.chieti.it","/"),
        "modena-municipal-opera-2027-28":("www.comune.modena.it","/vivere-modena/eventi/2027/stagione-opera-2027-2028"),
        "rovigo-sociale-season-2027-28":("www.comune.rovigo.it","/teatrosociale/dettaglio-teatro/teatrosociale-info/stagione-slider-2027-2028"),
        "treviso-del-monaco-season-2027-28":("risorse.teatrostabileveneto.it","/treviso-teatro-del-monaco-stagione-lirica-concertistica-27-28"),
        "padova-verdi-season-2027":("padovacultura.padovanet.it","/it/attivita-culturali/stagione-lirica-di-padova-2027"),
        "lecce-provincia-season-2027":("www.provincia.le.it","/"),
        "rovigo-regione-programma-2026-27":("www.culturaveneto.it","/spettacoli/musica/3563a671-d9b2-46bf-a10d-776af9ab17bc"),
        "rovigo-sociale-opera-2026-27":("www.comune.rovigo.it","/teatrosociale/dettaglio-teatro/teatrosociale-info/stagione-slider-2026-2027"),
        "padova-verdi-opera-2026":("padovacultura.padovanet.it","/it/attivita-culturali/stagione-lirica-di-padova-2026"),
        "treviso-del-monaco-opera-2026-27":("risorse.teatrostabileveneto.it","/treviso-teatro-del-monaco-stagione-lirica-concertistica-26-27"),
        "ravenna-alighieri-cherubini-2027":("www.orchestracherubini.it","/eventi/tpl/list/"),
        "ravenna-cherubini-rolling-opera":("www.orchestracherubini.it","/eventi/tpl/list/"),
        "coccia-novara-opera-2027":("www.fondazioneteatrococcia.it","/spettacoli.html"),
        "coccia-novara-rolling-opera":("www.fondazioneteatrococcia.it","/spettacoli_opera_danza_concerti.html"),
        "filarmonico-verona-opera-2027":("www.arena.it","/teatro-filarmonico-verona/spettacoli-prossima-stagione/"),
        "filarmonico-verona-rolling-opera":("www.arena.it","/teatro-filarmonico-verona/spettacoli/"),
        "pisa-verdi-opera-2026-27":("teatrodipisa.it","/tipologia-spettacolo/opera/"),
        "pisa-future-calendar":("teatrodipisa.it","/calendario/categoria/opera/elenco/"),
        "salerno-verdi-opera-2026":("cultura.comune.salerno.it","/categoria-evento/rassegne/stagione-lirica-teatro-verdi/"),
        "salerno-verdi-rolling-opera":("cultura.comune.salerno.it","/eventi/"),
        "macerata-festival-2027":("www.sferisterio.it","/"),
        "camogli-spazio-musica-rolling":("www.teatrosocialecamogli.it","/programma-stagione/spazio-musica/"),
        "festival-verdi-rolling":("teatroregioparma.it","/categoria-spettacoli/edizione-27-festival-verdi/"),
        "macerata-festival-rolling":("www.sferisterio.it","/macerata-opera-festival-2027"),
        "scala-season-2026-27":("www.teatroallascala.org","/it/stagione/2026-2027/index.html"),
        "arena-festival-2027":("www.arena.it","/arena-opera-festival/spettacoli/"),
        "fenice-opera-2026-27":("www.teatrolafenice.it","/event-category/opera-2026-27/"),
        "parma-opera-2027":("teatroregioparma.it","/categoria-spettacoli/opera/"),
        "massimo-season-2026-27":("www.teatromassimo.it","/la-stagione-2026-27/"),
        "carlo-felice-season-2026-27":("www.carlofelice.it","/rassegna-stagione-opera-danza-musical-2026-27/"),
        "donizetti-opera-2026":("www.donizettiopera.org","/it/opere-2026/"),
        "donizetti-opera-2027":("www.donizettiopera.org","/it/opere-2027/"),
        "donizetti-poliuto-opera-2027":("www.donizettiopera.org","/it/opere-2027/"),
        "donizetti-fille-opera-2027":("www.donizettiopera.org","/it/opere-2027/"),
        "teatro-grande-opera-2026":("teatrogrande.it","/it/stagione"),
        "maggio-fiorentino-calendar-2027":("www.maggiofiorentino.com","/calendario/2027/01/opera"),
        "opera-roma-season-2026-27":("www.operaroma.it","/genre/opera/"),
        "bologna-comunale-opera-2026":("www.tcbo.it","/stagione-presente/"),
        "bologna-comunale-opera-2027":("www.tcbo.it","/stagione-futura/"),
        "petruzzelli-opera-2026":("www.fondazionepetruzzelli.it","/opera-e-balletto-2026/"),
        "petruzzelli-opera-2027":("www.fondazionepetruzzelli.it","/opera-e-balletto-2027/"),
        "verdi-trieste-season-2026-27":("www.teatroverdi-trieste.com","/it/calendario-spettacoli/"),
        "lirico-cagliari-opera-2027":("www.liricocagliari.it","/categoria-evento/opera/"),
        "bellini-catania-opera-2026-27":("www.teatromassimobellini.it","/opere-e-balletto/"),
        "modena-teatro-opera-2026-27":("www.teatrocomunalemodena.it","/opera/"),
        "modena-opera-2026-27":("www.comune.modena.it","/vivere-modena/eventi/2026/stagione-opera-2026-2027"),
        "giglio-lucca-opera-2026-27":("www.teatrodelgigliogiacomopuccini.it","/it/cartellone/lirica/stagione-2026-2027/"),
        "piacenza-opera-2026-27":("teatripiacenza.it","/stagioni/stagione-26-27/"),
        "jesi-trittico-opera-2026":("www.fondazionepergolesispontini.com","/lirica/programma-stagione-lirica-2026/"),
        "jesi-opera-season-2027":("www.fondazionepergolesispontini.com","/lirica/programma-stagione-lirica-2027/"),
        "ancona-opera-season-2027":("www.fondazionemuse.org","/stagione-lirica-2027/"),
        "jesi-don-pasquale-opera-2026":("www.fondazionepergolesispontini.com","/lirica/programma-stagione-lirica-2026/"),
        "jesi-esecuzione-opera-2026":("www.fondazionepergolesispontini.com","/lirica/programma-stagione-lirica-2026/"),
        "jesi-nabucco-opera-2026":("www.fondazionepergolesispontini.com","/lirica/programma-stagione-lirica-2026/"),
        "ancona-elisir-opera-2026":("www.fondazionemuse.org","/stagione-lirica-2026/"),
        "ancona-cavalleria-program-2026":("www.fondazionemuse.org","/stagione-lirica-2026/"),
        "goldoni-livorno-dido-2026-27":("www.goldoniteatro.it","/notizie/la-stagione-lirica/"),
        "goldoni-livorno-rolling-lirica":("www.goldoniteatro.it","/tipo-spettacolo/lirica/"),
        "goldoni-livorno-otello-2026-27":("www.goldoniteatro.it","/notizie/la-stagione-lirica/"),
        "goldoni-livorno-elisir-2026-27":("www.goldoniteatro.it","/notizie/la-stagione-lirica/"),
        "ferrara-macbeth-opera-2026-27":("spettacolo.emiliaromagnacultura.it","/it/rassegna/teatro-comunale-ferrara-opera-danza-2026-2027/"),
        "ferrara-season-opera-2027-28":("spettacolo.emiliaromagnacultura.it","/it/rassegna/teatro-comunale-ferrara-opera-danza-2027-2028/"),
        "ferrara-barbiere-opera-2026-27":("spettacolo.emiliaromagnacultura.it","/it/rassegna/teatro-comunale-ferrara-opera-danza-2026-2027/"),
        "ferrara-dido-opera-2026-27":("spettacolo.emiliaromagnacultura.it","/it/rassegna/teatro-comunale-ferrara-opera-danza-2026-2027/"),
        "ferrara-clemenza-opera-2026-27":("spettacolo.emiliaromagnacultura.it","/it/rassegna/teatro-comunale-ferrara-opera-danza-2026-2027/"),
        "ferrara-boccanegra-opera-2026-27":("spettacolo.emiliaromagnacultura.it","/it/rassegna/teatro-comunale-ferrara-opera-danza-2026-2027/"),
        "reggio-valli-opera-2026-27":("www.iteatri.re.it","/tipo/opera/"),
    }
    seen=set()
    for item in config["sources"]:
        if set(item)!={"key","url","official_url","access_status","min_links"}:
            raise ValueError("invalid index source fields")
        key=item["key"]
        if key not in allowed or key in seen:raise ValueError("unknown or duplicate index")
        seen.add(key)
        index=urlsplit(item["url"])
        host,path=allowed[key]
        if key=="cilea-reggio-rolling-opera":
            valid_season=_cilea_season(item["url"])
        elif key in VENUES:
            from opera_atlas.umbria_rolling import INDEX as TLS_INDEX
            valid_season = item["url"] == TLS_INDEX
        elif key in national:
            valid_season=item["url"]==national[key][0]
        elif key=="lirico-gaber-milano-rolling-opera":
            from opera_atlas.milano_lirica import valid_index
            valid_season=valid_index(key,item["url"])
        elif key.startswith("rete-marche-rolling-"):
            valid_season=index.path=="/" and not index.query
        elif key=="mantova-sociale-rolling-opera":
            valid_season=(index.path=="/it-it/ricerca.aspx"
                          and index.query=="fti=opera+lirica")
        elif key in ("scala-season-2026-27","fenice-opera-2026-27",
                   "massimo-season-2026-27"):
            if key=="scala-season-2026-27":
                season=re.fullmatch(r"/it/stagione/(20\d{2})-(20\d{2})/index\.html",
                                    index.path)
                valid_season=bool(season and int(season[2])==int(season[1])+1
                                  and 2026<=int(season[1])<=2098)
            else:
                pattern=(r"/event-category/opera-(20\d{2})-(\d{2})/"
                         if key=="fenice-opera-2026-27"
                         else r"/la-stagione-(20\d{2})-(\d{2})/")
                season=re.fullmatch(pattern,index.path)
                valid_season=bool(season and
                    (int(season[1])+1)%100==int(season[2]) and
                    2026<=int(season[1])<=2098)
        elif key in ("jesi-opera-season-2027","ancona-opera-season-2027"):
            pattern=(r"/lirica/programma-stagione-lirica-(20\d{2})/"
                     if key.startswith("jesi-") else r"/stagione-lirica-(20\d{2})/")
            season=re.fullmatch(pattern,index.path)
            valid_season=bool(season and 2027<=int(season[1])<=2099)
        elif key=="donizetti-opera-2027":
            season=re.fullmatch(r"/it/opere-(20\d{2})/",index.path)
            valid_season=bool(season and 2027<=int(season[1])<=2099)
        elif key=="donizetti-opera-2026":
            season=re.fullmatch(r"/it/opere-(20\d{2})/",index.path)
            valid_season=bool(season and 2026<=int(season[1])<=2098)
        elif key=="teatro-grande-opera-2026":
            valid_season=index.path=="/it/stagione" and not index.query
        elif key=="maggio-fiorentino-calendar-2027":
            season=re.fullmatch(r"/calendario/(20\d{2})/01/opera",index.path)
            valid_season=bool(season and 2027<=int(season[1])<=2099
                              and not index.query)
        elif key.startswith("jesi-") and key.endswith("-opera-2026"):
            valid_season=index.path=="/lirica/programma-stagione-lirica-2026/" and not index.query
        elif key.startswith("ancona-") and key.endswith("-2026"):
            valid_season=index.path=="/stagione-lirica-2026/" and not index.query
        elif key=="goldoni-livorno-rolling-lirica":
            valid_season=index.path=="/tipo-spettacolo/lirica/" and not index.query
        elif key.startswith("goldoni-livorno-") and key.endswith("-2026-27"):
            valid_season=index.path=="/notizie/la-stagione-lirica/" and not index.query
        elif key=="ferrara-season-opera-2027-28":
            match=re.fullmatch(
                r"/it/rassegna/teatro-comunale-ferrara-opera-danza-(20\d{2})-(20\d{2})/",
                index.path)
            valid_season=bool(match and 2027<=int(match[1])<2099
                              and int(match[2])==int(match[1])+1
                              and not index.query)
        elif key.startswith("ferrara-") and key.endswith("-opera-2026-27"):
            valid_season=index.path=="/it/rassegna/teatro-comunale-ferrara-opera-danza-2026-2027/" and not index.query
        elif key=="sassari-de-carolis-rolling-opera":
            valid_season=index.path=="/opere-liriche.aspx" and not index.query
        elif key=="sassari-de-carolis-opera-2026":
            valid_season=index.path=="/opere-liriche.aspx" and not index.query
        elif key=="messina-vittorio-opera-2026-27":
            season=re.fullmatch(r"/event_listing_type/opera-(\d{2})-(\d{2})/",index.path)
            valid_season=bool(season and 26<=int(season[1])<=98
                              and int(season[2])==(int(season[1])+1)%100
                              and not index.query)
        elif key=="lecce-apollo-pinocchio-2026":
            valid_season=index.path=="/al-via-la-51-stagione-lirica-della-provincia-di-lecce-teatro-di-tradizione-si-inaugura-con-turandot-di-puccini/" and not index.query
        elif key=="lecce-politeama-opera-2026":
            valid_season=index.path=="/programmazione.asp" and index.query=="categoria=1"
        elif key=="lecce-provincia-politeama-2026":
            valid_season=index.path=="/https-www-provincia-le-it-al-via-la-51-stagione-lirica-della-provincia-di-lecce-lunedi-9-novembre-la-conferenza-stampa-di-presentazione-del-cartellone-2026/" and not index.query
        elif key=="puccini-torre-del-lago-2027":
            edition=re.fullmatch(r"/en/(\d{2,3})(?:st|nd|rd|th)-puccini-festival-(20\d{2})/",index.path)
            valid_season=bool(edition and 2027<=int(edition[2])<=2099
                              and int(edition[1])==int(edition[2])-1954
                              and not index.query)
        elif key=="spoleto-tls-lirica-2026":
            valid_season=bool(re.fullmatch(r"/stagione-lirica-20\d{2}/",index.path)
                              and not index.query)
        elif key in {"chieti-marrucino-season-2027","modena-municipal-opera-2027-28",
          "rovigo-sociale-season-2027-28","treviso-del-monaco-season-2027-28",
          "padova-verdi-season-2027","lecce-provincia-season-2027"}:
            from opera_atlas.six_future_seasons import index_year
            try:
                index_year(key,item["url"])
                valid_season=True
            except ValueError:
                valid_season=False
        elif key=="chieti-marrucino-lirica-2026":
            valid_season=index.path=="/novita/presentata-la-stagione-lirica-2026-del-teatro-marrucino-tra-tradizione-innovazione-e-celebrazioni-culturali/" and not index.query
        elif key=="rovigo-regione-programma-2026-27":
            valid_season=(index.path=="/spettacoli/musica/3563a671-d9b2-46bf-a10d-776af9ab17bc"
                          and not index.query)
        elif key=="rovigo-sociale-opera-2026-27":
            valid_season=index.path=="/teatrosociale/dettaglio-teatro/teatrosociale-info/stagione-slider-2026-2027" and not index.query
        elif key=="padova-verdi-opera-2026":
            valid_season=index.path=="/it/attivita-culturali/stagione-lirica-di-padova-2026" and not index.query
        elif key=="treviso-del-monaco-opera-2026-27":
            valid_season=index.path=="/treviso-teatro-del-monaco-stagione-lirica-concertistica-26-27" and not index.query
        elif key=="ravenna-cherubini-rolling-opera":
            valid_season=index.path=="/eventi/tpl/list/" and not index.query
        elif key=="ravenna-alighieri-cherubini-2027":
            valid_season=index.path=="/eventi/tpl/list/" and not index.query
        elif key=="coccia-novara-rolling-opera":
            valid_season=index.path=="/spettacoli_opera_danza_concerti.html" and not index.query
        elif key=="coccia-novara-opera-2027":
            valid_season=index.path=="/spettacoli.html" and not index.query
        elif key=="filarmonico-verona-rolling-opera":
            valid_season=index.path=="/teatro-filarmonico-verona/spettacoli/" and not index.query
        elif key=="filarmonico-verona-opera-2027":
            valid_season=index.path=="/teatro-filarmonico-verona/spettacoli-prossima-stagione/" and not index.query
        elif key=="pisa-future-calendar":
            valid_season=index.path=="/calendario/categoria/opera/elenco/" and not index.query
        elif key=="pisa-verdi-opera-2026-27":
            valid_season=index.path=="/tipologia-spettacolo/opera/" and not index.query
        elif key=="salerno-verdi-rolling-opera":
            valid_season=index.path=="/eventi/" and index.query=="filtro_cat=opera"
        elif key=="salerno-verdi-opera-2026":
            valid_season=index.path=="/categoria-evento/rassegne/stagione-lirica-teatro-verdi/" and not index.query
        elif key=="camogli-spazio-musica-rolling":
            valid_season=index.path in ("/programma-stagione/", "/programma-stagione/spazio-musica/") and not index.query
        elif key=="festival-verdi-rolling":
            from opera_atlas.festival_verdi_future import edition_year
            try:
                edition_year(item["url"])
                valid_season=True
            except ValueError:
                valid_season=False
        elif key=="macerata-festival-rolling":
            from opera_atlas.macerata_future_parser import edition_year
            try:
                edition_year(item["url"])
                valid_season=True
            except ValueError:
                valid_season=False
        elif key=="macerata-festival-2027":
            valid_season=index.path=="/" and not index.query
        elif key=="savona-giocosa-rolling-opera":
            valid_season=index.path=="/" and not index.query
        elif key=="asti-alfieri-rolling-opera":
            valid_season=index.path=="/events/categoria/fuori-abbonamento/" and not index.query
        elif key=="haydn-rolling-opera":
            valid_season=index.path=="/eventi/area/opera" and not index.query
        elif key=="napoli-san-carlo-rolling-opera":
            valid_season=index.path=="/spettacoli/" and not index.query
        elif key=="pesaro-rof-2026":
            match=re.fullmatch(r"/archivio/stagione-(20\d{2})/",index.path)
            valid_season=bool(match and 2026<=int(match[1])<=2099 and not index.query)
        elif key=="martina-valle-itria-2026":
            match=re.fullmatch(r"/programma-(20\d{2})",index.path)
            valid_season=bool(match and 2026<=int(match[1])<=2099 and not index.query)
        elif key=="trapani-luglio-musicale-2026":
            year=re.fullmatch(
                r"/it/luglio-musicale-stagioni/stagione-(20\d{2})/",index.path)
            valid_season=bool(year and 2026<=int(year[1])<=2099
                              and not index.query)
        elif key=="reggio-valli-opera-2026-27":
            valid_season=index.path=="/tipo/opera/" and not index.query
        elif key=="piacenza-opera-2026-27":
            season=re.fullmatch(r"/stagioni/stagione-(\d{2})-(\d{2})/",index.path)
            valid_season=bool(season and int(season[1])>=26
                              and int(season[2])==(int(season[1])+1)%100
                              and not index.query)
        elif key=="giglio-lucca-opera-2026-27":
            season=re.fullmatch(
                r"/it/cartellone/lirica/stagione-(20\d{2})-(20\d{2})/",index.path)
            valid_season=bool(season and 2026<=int(season[1])<=2098
                              and int(season[2])==int(season[1])+1
                              and not index.query)
        elif key=="modena-teatro-opera-2026-27":
            valid_season=index.path=="/opera/" and not index.query
        elif key=="modena-opera-2026-27":
            valid_season=(index.path=="/vivere-modena/eventi/2026/stagione-opera-2026-2027"
                          and not index.query)
        elif key=="bellini-catania-opera-2026-27":
            valid_season=index.path=="/opere-e-balletto/" and not index.query
        elif key=="lirico-cagliari-opera-2027":
            valid_season=index.path=="/categoria-evento/opera/" and not index.query
        elif key=="verdi-trieste-season-2026-27":
            valid_season=(index.path=="/it/calendario-spettacoli/" and
                          index.query=="a=0&t=lirica")
        elif key=="opera-roma-season-2026-27":
            valid_season=index.path=="/genre/opera/"
        elif key in ("bologna-comunale-opera-2026","bologna-comunale-opera-2027"):
            valid_season=(index.path==("/stagione-presente/" if key.endswith("-2026") else "/stagione-futura/")
                          and index.query=="_tipo=opera")
        elif key in ("petruzzelli-opera-2026","petruzzelli-opera-2027"):
            valid_season=bool(re.fullmatch(r"/opera-e-balletto-20\d{2}/",index.path)
                              and (key=="petruzzelli-opera-2027" and
                                   2027<=int(index.path.split("-")[-1].strip("/"))<=2099
                                   or index.path=="/opera-e-balletto-"+key.rsplit("-",1)[-1]+"/"))
        elif key=="carlo-felice-season-2026-27":
            season=re.fullmatch(r"/rassegna-stagione-opera-danza-musical-(20\d{2})-(\d{2})/",index.path)
            valid_season=bool(season and (int(season[1])+1)%100==int(season[2]) and 2026<=int(season[1])<=2098)
        else:
            valid_season=index.path==path
        if (index.scheme!="https" or index.hostname!=host or not valid_season
            or (index.query and key not in ("lecce-politeama-opera-2026","mantova-sociale-rolling-opera","bologna-comunale-opera-2026","bologna-comunale-opera-2027","verdi-trieste-season-2026-27","chieti-marrucino-season-2027","lecce-provincia-season-2027","salerno-verdi-rolling-opera")) or index.fragment or index.port is not None
            or item["official_url"]!="https://"+host+"/"):
            raise ValueError(f"index URL outside exact official allowlist: {key}")
        if item["access_status"] not in {"approved","pending","blocked"}:
            raise ValueError("invalid access status")
        if not isinstance(item["min_links"],int) or not 1<=item["min_links"]<=30:
            raise ValueError("invalid index completeness threshold")
    if require_complete and seen!=set(allowed):raise ValueError("missing national index source")
    return config["sources"]

def reconcile_season_absences(seen:dict,source_key:str,verified_urls:list[str])->None:
    """Restore rediscovered Petruzzelli links; never retire by index absence."""
    if source_key not in ("petruzzelli-opera-2026","petruzzelli-opera-2027"):
        return
    current=set(verified_urls)
    reviewed=reviewed_source_urls()
    for record in seen.values():
        if record.get("source_key")!=source_key:
            continue
        if record.get("official_url") in current:
            if record.get("status")=="not_in_official_season":
                record["status"]=classify(source_key,record["official_url"],reviewed)
        # Absence from a verified index is not evidence that an individual
        # publicly announced performance is ineligible. Keep review pending.


def _probe_future_season(item:dict,db,source_id:int,fetcher,*,enabled:bool):
    """Check the next season independently of current-season availability."""
    if not enabled:
        return [],{}
    from datetime import date
    from scripts.rollover_season_indexes import next_index
    target=next_index(item,today=date.today(),allow_early=True)
    if not target or target==item["url"]:
        return [],{}
    try:
        page=fetcher(db,source_id=source_id,url=target,network_enabled=True)
        key=item["key"]
        # For an emerging season, discover just one published opera instead
        # of requiring the previous season's number of titles. If the index
        # is still sparse, require an independently dated first-party detail
        # before admitting any review candidate. Keep the existing rollover
        # threshold so the old working index is not replaced prematurely.
        early_keys={"piacenza-opera-2026-27","giglio-lucca-opera-2026-27",
                    "messina-vittorio-opera-2026-27", "scala-season-2026-27",
                    "fenice-opera-2026-27", "carlo-felice-season-2026-27",
                    "petruzzelli-opera-2027"}
        links=extract(key,target,page.html,1)
        fenice_page_health={}
        if key=="fenice-opera-2026-27":
            from opera_atlas.fenice_archive import collect_pages
            links,fenice_page_health=collect_pages(target,page.html,links,
                lambda url:fetcher(db,source_id=source_id,url=url,network_enabled=True).html,
                lambda url,html:extract(key,url,html,1),
                (AccessDenied,FetchUnavailable,ValueError))
        if key in early_keys:
            if key=="giglio-lucca-opera-2026-27":
                year=int(re.search(r"stagione-(20\d{2})-",target)[1])
                prefix=urlsplit(target).path
                links=[url for url in links if urlsplit(url).path.startswith(prefix)]
            elif key=="scala-season-2026-27":
                year=int(re.search(r"/stagione/(20\d{2})-",target)[1])
                prefix=urlsplit(target).path.replace("/index.html","/opera/")
                if not all(urlsplit(link).path.startswith(prefix) for link in links):
                    raise ValueError("mixed Scala season results")
            elif key in ("fenice-opera-2026-27","carlo-felice-season-2026-27"):
                year=int(re.search(r"-(20\d{2})-\d{2}/$",target)[1])
            elif key=="petruzzelli-opera-2027":
                year=int(re.search(r"/opera-e-balletto-(20\d{2})/",target)[1])
            elif key=="messina-vittorio-opera-2026-27":
                year=2000+int(re.search(r"opera-(\d{2})-",target)[1])
            else:
                year=2000+int(re.search(r"stagione-(\d{2})-",target)[1])
            if len(links)<item["min_links"]:
                if key=="piacenza-opera-2026-27":
                    from opera_atlas.piacenza_opera_parser import parse_detail
                elif key=="messina-vittorio-opera-2026-27":
                    from opera_atlas.messina_opera_parser import parse_detail
                elif key=="giglio-lucca-opera-2026-27":
                    from opera_atlas.lucca_opera_parser import parse_detail
                else:
                    parse_detail=None
                verified=[]
                for link in links:
                    try:
                        detail=fetcher(db,source_id=source_id,url=link,network_enabled=True)
                        if parse_detail is None:
                            from scripts.collect_candidate_details import parse_source_credited_opera_detail
                            facts=parse_source_credited_opera_detail(key,link,detail.html)
                            if key=="carlo-felice-season-2026-27" and facts:
                                # Genoa's index includes dance and musicals.
                                # Require an explicit opera genre in the
                                # primary detail before the composer credit.
                                from opera_atlas.national_detail_parser import clean
                                text=clean(detail.html)
                                match=re.search(re.escape(facts[0]["event_title"])+
                                    r"(.{0,500}?)\bMusica\s+di\b",text,re.I)
                                if not match or not re.search(
                                    r"\b(?:opera(?: lirica)?|melodramma|tragedia lirica|"
                                    r"dramma lirico|commedia lirica)\b",match[1],re.I):
                                    continue
                            dates=[(fact["date"],fact["starts_at"]) for fact in facts]
                        else:
                            _,_,_,dates=parse_detail(detail.html,url=link)
                        if dates and all(int(day[:4]) in ((year,) if key=="petruzzelli-opera-2027" else (year,year+1)) for day,_ in dates):
                            verified.append(link)
                    except (AccessDenied,FetchUnavailable,ValueError):
                        continue
                if not verified:
                    raise ValueError("future season details not verified")
                return verified,{"next_season_status":"verified",
                                 "next_season_url":target,
                                 "next_season_links":len(verified),
                                 "next_season_partial_index":True,
                                 **({"next_season_pagination_complete":fenice_page_health["pagination_complete"]} if fenice_page_health else {})}
        if item["key"]=="scala-season-2026-27":
            prefix=urlsplit(target).path.replace("/index.html","/opera/")
            if not all(urlsplit(link).path.startswith(prefix) for link in links):
                raise ValueError("mixed Scala season results")
        return links,{"next_season_status":"verified",
                      "next_season_url":target,"next_season_links":len(links),
                      **({"next_season_pagination_complete":fenice_page_health["pagination_complete"]} if fenice_page_health else {})}
    except (AccessDenied,FetchUnavailable,ValueError):
        return [],{"next_season_status":"unavailable_or_invalid",
                  "next_season_url":target,"next_season_links":0}


class RovigoFallbackNotVerified(ValueError):
    """Safe per-endpoint acquisition diagnostics; no source HTML or URLs."""

    def __init__(self,reason:str,checks:dict[str,str]):
        super().__init__(reason)
        self.checks=checks


def _rovigo_verified_detail_fallback(db,source_id:int,fetcher):
    """Check both exact official routes; retain bounded acquisition stages.

    A blank municipal HTML shell is not composer, venue or recital evidence.
    Never substitute cached search results, third-party HTML or inferred data.
    """
    from opera_atlas.rovigo_traviata_official import OFFICIAL_URLS
    checks={}
    for name,detail_url in zip(("social_api","event_page"),OFFICIAL_URLS):
        try:
            page=fetcher(db,source_id=source_id,url=detail_url,
                         network_enabled=True)
        except FetchUnavailable:
            checks[name]="fetch_unavailable"
            continue
        except AccessDenied:
            # Respect explicit disallows; do not probe alternate paths.
            raise
        # The parser owns all title, composer, venue and showtime rules.
        try:
            urls=extract("rovigo-sociale-opera-2026-27",
                         detail_url,page.html,1)
        except ValueError as exc:
            from opera_atlas.rovigo_traviata_official import failure_stage
            checks[name]=failure_stage(exc)
            continue
        return page,detail_url,urls
    unavailable=all(status=="fetch_unavailable" for status in checks.values())
    reason=("rovigo_fallback_fetch_unavailable" if unavailable
            else "rovigo_fallback_content_unverified")
    raise RovigoFallbackNotVerified(reason,checks)


def unscanned_source_keys(config:dict,previous:dict)->set[str]:
    """Prefer newly configured indexes, without mistaking an old scan for success."""
    rows=validate_config(config)
    checked={row["key"] for row in previous.get("sources",[])
             if isinstance(row,dict) and row.get("last_attempt_at")}
    return {row["key"] for row in rows
            if row["access_status"]=="approved" and row["key"] not in checked}


def _scan_one_source(item,db,fetcher,seen,reviewed,statuses,observed_for_recheck,
                     tls_pages,timestamp,*,network_enabled,check_next_season):
    """Run one source adapter, including its source-specific recovery policy."""
    future_urls,future_health=[],{}
    detail_counts={"denied":0,"checked":0}
    if item["access_status"]!="approved":
        statuses.append({"key":item["key"],"status":item["access_status"],"links":0})
        return
    try:
        if not network_enabled:raise AccessDenied("network disabled")
        db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",(item["official_url"],))
        row=db.execute("SELECT id FROM sources WHERE official_url=?",(item["official_url"],)).fetchone()
        future_urls,future_health=_probe_future_season(
            item,db,row["id"],fetcher,
            enabled=check_next_season and network_enabled)
        primary_unavailable=False
        municipal_fallback=False
        ferrara_fallback=False
        rho_fallback=False
        rovereto_fallback=False
        guerrieri_fallback=False
        index_url=item["url"]
        # A live index can lose old event pages or announce a single new
        # title. A historical repertoire size is not a completeness rule.
        # Require positive eligible content (or an adapter-verified empty
        # programme), never the previously observed number of links.
        min_links=1
        rolling_health={}
        from opera_atlas.umbria_tour import VENUES as TLS_VENUES
        def tls_fetch(url):
            if url not in tls_pages:
                tls_pages[url]=fetcher(db,source_id=row["id"],url=url,network_enabled=True)
            return tls_pages[url]
        try:
            page=(tls_fetch(index_url) if item["key"] in TLS_VENUES else
                  fetcher(db,source_id=row["id"],url=index_url,network_enabled=True))
        except (FetchUnavailable, AccessDenied) as original:
            if isinstance(original, AccessDenied) and item["key"] not in ("spoleto-tls-lirica-2026","rho-rolling-opera"):
                raise
            if (item["key"]=="matera-guerrieri-rolling-opera"
                    and isinstance(original, FetchUnavailable)
                    and original.category in ("tls_error", "timeout", "connection_error")):
                # Independent first-party theatre calendar. The usual
                # HTTPS and robots checks still apply to this origin.
                from opera_atlas.matera_camu_rolling import (
                    GUERRIERI_ORIGIN, GUERRIERI_CALENDAR)
                db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",(GUERRIERI_ORIGIN,))
                alternate_id=db.execute("SELECT id FROM sources WHERE official_url=?",(GUERRIERI_ORIGIN,)).fetchone()["id"]
                index_url=GUERRIERI_CALENDAR
                page=fetcher(db,source_id=alternate_id,url=index_url,network_enabled=True)
                guerrieri_fallback=True
            elif item["key"].startswith("ferrara-") and item["key"].endswith("-opera-2026-27"):
                from opera_atlas.ferrara_regional_parser import TOURISM_ORIGIN, TOURISM_URL, verify_tourism_calendar
                db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",(TOURISM_ORIGIN,))
                alternate_id=db.execute("SELECT id FROM sources WHERE official_url=?",(TOURISM_ORIGIN,)).fetchone()["id"]
                page=fetcher(db,source_id=alternate_id,url=TOURISM_URL,network_enabled=True)
                verify_tourism_calendar(page.html,url=TOURISM_URL,source_key=item["key"])
                if classify(item["key"],item["url"],reviewed)!="already_catalogued":
                    raise ValueError("Ferrara fallback requires existing canonical production")
                ferrara_fallback=True
            elif item["key"]=="rho-rolling-opera":
                from opera_atlas.rho_lirica import MUNICIPAL_ORIGIN, MUNICIPAL_URL, verify_municipal
                db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",(MUNICIPAL_ORIGIN,))
                alternate_id=db.execute("SELECT id FROM sources WHERE official_url=?",(MUNICIPAL_ORIGIN,)).fetchone()["id"]
                page=fetcher(db,source_id=alternate_id,url=MUNICIPAL_URL,network_enabled=True)
                verify_municipal(page.html,url=MUNICIPAL_URL)
                if classify(item["key"],item["url"],reviewed)!="already_catalogued":
                    raise ValueError("Rho fallback requires existing canonical production")
                rho_fallback=True
            elif (item["key"] in ("rovereto-rosmini-rolling-opera","rovereto-zandonai-rolling-opera")
                  and isinstance(original,FetchUnavailable)
                  and original.category in ("connection_error","timeout","tls_error","dns_error")):
                from opera_atlas.new_regional_opera import ROVERETO_CALENDARS, rovereto_homepage
                home=ROVERETO_CALENDARS[item["key"]][0]
                db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",(home,))
                alternate_id=db.execute("SELECT id FROM sources WHERE official_url=?",(home,)).fetchone()["id"]
                page=fetcher(db,source_id=alternate_id,url=home,network_enabled=True)
                preverified_urls=rovereto_homepage(page.html,key=item["key"],url=home)
                rovereto_fallback=True
            elif item["key"]=="rovigo-sociale-opera-2026-27":
                page,index_url,preverified_urls=_rovigo_verified_detail_fallback(
                    db,row["id"],fetcher)
                min_links=1
                municipal_fallback=True
            elif item["key"]=="spoleto-tls-lirica-2026" and (
                item["url"]=="https://www.tls-belli.it/stagione-lirica-2026/"):
                # The primary theatre calendar may reject the CI runner.
                # The Comune is an independent OFFICIAL source, with a
                # separate exact-origin approved source record.
                from opera_atlas.spoleto_municipal_parser import URL,ORIGIN
                db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",(ORIGIN,))
                alternate_id=db.execute("SELECT id FROM sources WHERE official_url=?",(ORIGIN,)).fetchone()["id"]
                index_url=URL
                page=fetcher(db,source_id=alternate_id,url=URL,network_enabled=True)
                min_links=1
                municipal_fallback=True
            else:
                # A failed HTML response on Rome's first official index
            # need not lose all coverage: the *same* approved theatre
            # has a second page, read through the same robots gate.
            # Never retry or switch URLs if robots is inaccessible.
                if (item["key"]!="opera-roma-season-2026-27" or
                    str(original) not in (
                      "page unavailable","unexpected HTTP status",
                      "not an HTML page","HTML response too large")):
                    raise
                index_url=index_url.rstrip("/")+"/page/2/"
                page=fetcher(db,source_id=row["id"],url=index_url,network_enabled=True)
                min_links=1
                primary_unavailable=True
        try:
            if item["key"] in TLS_VENUES:
                from opera_atlas.umbria_rolling import scan_rolling
                from scripts.publish_catalog_v2 import REGISTRY
                from datetime import date
                urls,rolling_health=scan_rolling(page.html,key=item["key"],
                    today=date.fromisoformat(timestamp[:10]),
                    fetch=lambda target:tls_fetch(target).html,
                    registry=json.loads(REGISTRY.read_text(encoding="utf-8")))
            elif item["key"] in ("cesena-bonci-rolling-opera","massa-guglielmi-rolling-opera","carpi-comunale-rolling-opera"):
                from opera_atlas.civic_theatres_rolling import scan_calendar
                urls,rolling_health=scan_calendar(item["key"],page.html,lambda target:fetcher(
                    db,source_id=row["id"],url=target,network_enabled=True).html)
            elif item["key"] == "aosta-splendor-rolling-opera":
                from opera_atlas.aosta_splendor_rolling import scan_calendar
                urls,rolling_health=scan_calendar(page.html,lambda target:fetcher(
                    db,source_id=row["id"],url=target,network_enabled=True).html)
            elif item["key"] == "rimini-galli-rolling-opera":
                from opera_atlas.rimini_galli_rolling import scan_calendar, REGIONAL_ORIGIN, REGIONAL_INDEX, VENUE
                if VENUE.casefold() not in page.html.casefold():
                    raise ValueError("unrecognized municipal Rimini venue profile")
                db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",(REGIONAL_ORIGIN,))
                regional_id=db.execute("SELECT id FROM sources WHERE official_url=?",(REGIONAL_ORIGIN,)).fetchone()["id"]
                regional=fetcher(db,source_id=regional_id,url=REGIONAL_INDEX,network_enabled=True)
                urls,rolling_health=scan_calendar(regional.html,lambda target:fetcher(
                    db,source_id=row["id"],url=target,network_enabled=True).html)
            elif item["key"] == "voghera-valentino-rolling-opera":
                from opera_atlas.voghera_opera import scan_calendar
                urls,rolling_health=scan_calendar(page.html,lambda target:fetcher(
                    db,source_id=row["id"],url=target,network_enabled=True).html)
            elif item["key"] == "monteverdi-festival-archive-rolling":
                from opera_atlas.monteverdi_festival_rolling import scan_calendar
                urls,rolling_health=scan_calendar(page.html,lambda target:fetcher(
                    db,source_id=row["id"],url=target,network_enabled=True).html)
            elif item["key"] == "ravenna-festival-rolling-opera":
                from opera_atlas.ravenna_festival_rolling import scan_calendar
                urls,rolling_health=scan_calendar(page.html,lambda target:fetcher(
                    db,source_id=row["id"],url=target,network_enabled=True).html)
            elif guerrieri_fallback:
                from opera_atlas.matera_camu_rolling import guerrieri_calendar_links
                urls=guerrieri_calendar_links(page.html,index_url)
            else:
                urls=([item["url"]] if ferrara_fallback or rho_fallback else preverified_urls if rovereto_fallback else preverified_urls if municipal_fallback and
                  item["key"]=="rovigo-sociale-opera-2026-27"
                  else extract(item["key"],index_url,page.html,min_links))
            from opera_atlas import santa_cecilia_opera as santa
            from opera_atlas.index_fetch_reuse import independent_pages
            def fetch_detail(target):
                return fetcher(db,source_id=row["id"],url=target,network_enabled=True)
            if item["key"] == santa.KEY:
                # The archive expands cumulatively. Request the
                # bounded final page once and reject a full limit.
                links,count=santa.extract_index(page.html)
                for _,extra in independent_pages([santa.calendar_page(santa.MAX_PAGES)],
                                                   fetch_detail,detail_counts):
                    links,count=santa.extract_index(extra.html)
                    if count >= santa.MAX_PAGES * 18:
                        raise ValueError("season index incomplete or structure changed")
                urls = []
                for target,detail in independent_pages(links,fetch_detail,detail_counts):
                    try:
                        santa.parse_detail(detail.html, url=target)
                    except santa.NotOpera:
                        continue
                    urls.append(target)
            if item["key"] == "csa-music-rolling-opera":
                from opera_atlas.new_regional_opera import select_csa_programmes
                pages = []
                for target,detail in independent_pages(urls,fetch_detail,detail_counts):
                    pages.append((target,detail.html))
                urls = select_csa_programmes(pages)
        except ValueError as exc:
            # TCBO's current-season opera filter explicitly reports
            # zero results when its programme has no remaining operas.
            # Accept only this exact filtered empty state and only if
            # no eligible opera links were present in the HTML.
            if (item["key"]=="bologna-comunale-opera-2026"
                and str(exc)=="season index incomplete or structure changed"
                and "Nessun evento trovato" in page.html):
                anchors=AnchorParser()
                anchors.feed(page.html)
                actual=[href for href in anchors.links
                        if eligible(item["key"],urljoin(item["url"],href))]
                if not actual:
                    urls=[]
                else:
                    raise
            elif (item["key"]=="salerno-verdi-rolling-opera"
                  and str(exc)=="future_salerno_season_not_yet_verified"):
                # A verified official empty filter is operational.
                urls=[]
                rolling_health={"programme_state":"awaiting_official_programme"}
            elif (item["key"].startswith("ferrara-")
                  and item["key"].endswith("-opera-2026-27")
                  and str(exc) in (
                      "official region does not uniquely corroborate work",
                      "no work-specific Ferrara venue",
                      "regional performance date disagrees with official brochure",
                      "official Ferrara regional season heading missing")):
                # A reachable regional page can omit past events or
                # change its markup. Require independent, exact
                # institutional corroboration before retaining a
                # previously catalogued production.
                from opera_atlas.ferrara_regional_parser import (
                    TOURISM_ORIGIN, TOURISM_URL, verify_tourism_calendar)
                db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",(TOURISM_ORIGIN,))
                alternate_id=db.execute("SELECT id FROM sources WHERE official_url=?",(TOURISM_ORIGIN,)).fetchone()["id"]
                try:
                    alternate=fetcher(db,source_id=alternate_id,url=TOURISM_URL,network_enabled=True)
                    verify_tourism_calendar(alternate.html,url=TOURISM_URL,source_key=item["key"],season_html=page.html)
                    if classify(item["key"],item["url"],reviewed)!="already_catalogued":
                        raise ValueError("Ferrara fallback requires existing canonical production")
                except (AccessDenied, FetchUnavailable, ValueError):
                    raise exc
                ferrara_fallback=True
                urls=[item["url"]]
            elif item["key"]=="rovigo-sociale-opera-2026-27" and not page.html.lstrip().startswith("{"):
                # The legacy slider can lose its theatre identity.
                # A separate exact first-party event document provides
                # dated ticket evidence through the same robots gate.
                page,index_url,urls=_rovigo_verified_detail_fallback(
                    db,row["id"],fetcher)
                min_links=1
                municipal_fallback=True
            else:
                raise
    except (AccessDenied,FetchUnavailable,ValueError) as exc:
        # Keep exceptions from upstream retrieval out of public
        # diagnostics. Report deterministic, actionable failure
        # categories without exposing source content or tokens.
        if isinstance(exc,AccessDenied):
            diagnostic="access_denied_or_robots_disallowed"
        elif isinstance(exc,FetchUnavailable):
            # A missing page is an expected discovery outcome only
            # for explicitly reviewed future-season endpoints. Keep
            # 5xx, network errors and all other HTTP statuses technical.
            future_endpoints={
                "modena-municipal-opera-2027-28",
                "ferrara-season-opera-2027-28",
                "jesi-opera-season-2027",
                "ancona-opera-season-2027",
                "treviso-del-monaco-season-2027-28",
                "lecce-provincia-season-2027",
            }
            if (item["key"] in future_endpoints
                    and exc.status_code in (404,410)):
                diagnostic="future_official_programme_unverified"
            elif exc.status_code in (401,403):
                diagnostic="official_http_access_denied"
            elif exc.status_code==429:
                diagnostic="official_http_rate_limited"
            else:
                # Preserve operational stage without copying the remote
                # exception body, response or page contents into health.
                # Every source uses exactly the same safe taxonomy.
                cause=str(exc)
                if cause.startswith("robots.txt"):
                    diagnostic="official_robots_unavailable_or_invalid"
                elif cause in ("page unavailable","unexpected HTTP status",
                               "not an HTML page","HTML response too large"):
                    diagnostic="official_html_unavailable_or_invalid"
                else:
                    diagnostic="official_source_unavailable"
        elif item["key"]=="napoli-san-carlo-rolling-opera" and str(exc).startswith("San Carlo security challenge"):
            diagnostic="official_anti_bot_challenge"
        elif (item["key"]=="salerno-verdi-rolling-opera" and
              str(exc)=="future_salerno_season_not_yet_verified"):
            # Official page still lists 2026; no 2027 recita verified.
            diagnostic="future_official_programme_unverified"
        elif item["key"] in {
            "spoleto-caio-tls-rolling", "spoleto-nuovo-tls-rolling", "todi-comunale-tls-rolling",
            "assisi-lyrick-tls-rolling", "perugia-morlacchi-tls-rolling",
            "citta-castello-illuminati-tls-rolling"} and str(exc) in (
                "TLS regional programme not published",
                "TLS regional venue missing or ambiguous"):
            diagnostic="future_official_programme_unverified"
        elif item["key"]=="rovigo-sociale-season-2027-28" and str(exc).startswith("Rovigo ") and str(exc)!="Rovigo public lyric programme not yet verified":
            diagnostic="rovigo_index_structure_changed"
        elif item["key"]=="rovigo-sociale-opera-2026-27":
            # The official municipal page changes format regularly.
            # Publish only stable parser-stage codes, never page HTML.
            diagnostic={
                "unapproved Rovigo municipal season URL":"rovigo_url_validation_failed",
                "Rovigo Teatro Sociale not identified":"rovigo_venue_missing",
                "official Rovigo season 2026/27 not established":"rovigo_season_missing",
                "no recognised season opera titles":"rovigo_opera_titles_missing",
                "rovigo_fallback_fetch_unavailable":"rovigo_fallback_fetch_unavailable",
                "rovigo_fallback_content_unverified":"rovigo_fallback_content_unverified",
            }.get(str(exc),"rovigo_index_structure_changed")
        elif item["key"] in {
                "chieti-marrucino-season-2027",
                "modena-municipal-opera-2027-28",
                "rovigo-sociale-season-2027-28",
                "treviso-del-monaco-season-2027-28",
                "padova-verdi-season-2027",
                "lecce-provincia-season-2027"}:
            # The URL and approved origin were already validated
            # before fetching. Failure to confirm an h1, genre and
            # first-party opera content on a *future* page means
            # "not verified yet", not a bad source configuration.
            # Leave it unpublished and retain the diagnostic.
            diagnostic="future_official_programme_unverified"
        elif str(exc) in ("season index incomplete or structure changed",
                          "Taormina official event links missing or index incomplete"):
            diagnostic="index_incomplete_or_markup_changed"
        else:
            diagnostic="invalid_index_or_source_config"
        # A verified future index is independently authoritative,
        # even if the current season index failed.
        if future_health.get("next_season_status")=="verified":
            observed_for_recheck.extend((item["key"],target,
                future_health["next_season_url"],True) for target in future_urls)
        # A failed old index does not prevent publishing already
        # verified future-season links to the review-only registry.
        for future in future_urls:
            uid="oa-index-"+hashlib.sha256(
                (item["key"]+"|"+future).encode()).hexdigest()[:20]
            if uid not in seen:
                seen[uid]={"id":uid,"source_key":item["key"],
                           "official_url":future,
                           "status":classify(item["key"],future,reviewed),
                           "first_seen":timestamp,"last_seen":timestamp}
            elif seen[uid]["status"]=="needs_review":
                seen[uid]["last_seen"]=timestamp
        fallback_checks=(exc.checks if isinstance(
            exc,RovigoFallbackNotVerified) else None)
        statuses.append({"key":item["key"],"status":"unavailable_or_invalid",
                         "reason":type(exc).__name__,"diagnostic":diagnostic,
                         **({"validation_stage":validation_stage(exc)}
                            if isinstance(exc,ValueError) and not isinstance(exc,AccessDenied) else {}),
                         **({"failure_category":exc.category}
                            if isinstance(exc,FetchUnavailable)
                            and exc.category is not None else {}),
                         **({"http_status":exc.status_code}
                            if isinstance(exc,FetchUnavailable)
                            and exc.status_code is not None else {}),
                         "required_links":1,"links":0,
                         **({"fallback_checks":fallback_checks}
                            if fallback_checks is not None else {}),
                         **future_health})
        return
    page_health={}
    if rovereto_fallback:
        page_health={"pages_checked":1,"pagination_complete":True,
                     "fallback_official_source":ROVERETO_CALENDARS[item["key"]][1],
                     "fallback_role":"official_homepage_calendar",
                     "coverage_scope":"homepage_only"}
    elif rho_fallback:
        page_health={"pages_checked":1,"pagination_complete":True,
                     "fallback_official_source":"comune.rho.mi.it",
                     "fallback_role":"existing_recite_corroboration"}
    elif guerrieri_fallback:
        page_health={"pages_checked":1,
                     "fallback_official_source":"cineteatroguerrieri.it",
                     "fallback_role":"official_venue_calendar"}
    elif ferrara_fallback:
        page_health={"pages_checked":1,"pagination_complete":True,
                     "fallback_official_source":"www.ferrarainfo.com",
                     "fallback_role":"existing_recite_corroboration"}
    elif municipal_fallback:
        page_health={"pages_checked":1,"pagination_complete":item["key"]!="rovigo-sociale-opera-2026-27",
                     **({"diagnostic":"rovigo_legacy_event_only","coverage_scope":"single_event"} if item["key"]=="rovigo-sociale-opera-2026-27" else {}),
                     "fallback_official_source":(
                         "comune.rovigo.it" if item["key"]=="rovigo-sociale-opera-2026-27"
                         else "comune.spoleto.pg.it")}
    elif primary_unavailable:
        page_health={"pages_checked":1,"pagination_complete":False,
                     "diagnostic":"primary_official_html_unavailable"}
    elif item["key"]=="fenice-opera-2026-27":
        from opera_atlas.fenice_archive import collect_pages
        urls,page_health=collect_pages(item["url"],page.html,urls,
            lambda url:fetcher(db,source_id=row["id"],url=url,network_enabled=True).html,
            lambda url,html:extract(item["key"],url,html,1),
            (AccessDenied,FetchUnavailable,ValueError))
    elif item["key"]=="opera-roma-season-2026-27":
        # The official genre lists the current season across two
        # pages. Read both from the exact approved host, with the
        # ordinary per-request robots gate and a hard two-page cap.
        # An unavailable second page makes coverage explicitly
        # partial, without dropping the verified first-page links.
        second=item["url"].rstrip("/")+"/page/2/"
        try:
            other=fetcher(db,source_id=row["id"],url=second,network_enabled=True)
            extra=extract(item["key"],second,other.html,1)
            urls=sorted(set(urls).union(extra))
            page_health={"pages_checked":2,"pagination_complete":True}
        except (AccessDenied,FetchUnavailable,ValueError):
            page_health={"pages_checked":1,"pagination_complete":False,
                         "diagnostic":"secondary_page_unavailable_or_invalid"}
    if item["key"]=="opera-roma-season-2026-27":
        # A separate, stable first-party taxonomy contains full operas
        # performed in concert form. Ordinary orchestral concerts are not
        # eligible. A missing auxiliary archive never drops the main scan.
        from opera_atlas.roma_detail_parser import collect_concert_archive
        extra,concert_status=collect_concert_archive(
            lambda url:fetcher(db,source_id=row["id"],url=url,network_enabled=True).html)
        urls=sorted(set(urls)|set(extra))
        page_health["concert_opera_index_status"]=concert_status
        if concert_status in ("partial","unverified") and page_health.get("pagination_complete") is not False:
            page_health.update(pagination_complete=False,
                               diagnostic="secondary_page_unavailable_or_invalid")
    if item["key"]=="lirico-cagliari-opera-2027":
        # The mixed December programme is a separate first-party
        # index. Its links are discovery only; strict detail parsing
        # must establish opera identity before publication.
        special="https://www.liricocagliari.it/categoria-evento/dicembre-al-lirico/"
        try:
            other=fetcher(db,source_id=row["id"],url=special,network_enabled=True)
            extra=extract(item["key"],special,other.html,1)
            urls=sorted(set(urls).union(extra))
            page_health["supplemental_index_status"]="success"
        except (AccessDenied,FetchUnavailable,ValueError):
            page_health["supplemental_index_status"]="unavailable_or_invalid"
    # Merge only links that passed the independent future probe.
    urls=sorted(set(urls).union(future_urls))
    next_season_health=future_health
    reconcile_season_absences(seen,item["key"],urls)
    # Mixed venue calendars must validate each detail before a
    # candidate is created. Network failures remain scan failures.
    from opera_atlas.matera_camu_rolling import SOURCES as NEW, parse_detail as new_detail, NotOpera
    if item["key"] in NEW:
        verified = []
        from opera_atlas.index_fetch_reuse import independent_pages
        for target,detail in independent_pages(urls,lambda target:fetcher(
                db,source_id=row["id"],url=target,network_enabled=True),detail_counts):
            try:
                new_detail(detail.html, key=item["key"], url=target)
            except NotOpera:
                continue
            verified.append(target)
        urls = verified
    from opera_atlas import ravenna_alighieri_rolling as alighieri
    from opera_atlas import livorno_hortus_rolling as hortus
    from opera_atlas import livorno_goldonetta_rolling as goldonetta
    from opera_atlas import monteverdi_festival_rolling as mv, monteverdi_festival_home as mvhome
    from opera_atlas import bic_rolling as bic
    from opera_atlas import ravenna_festival_rolling as ravenna_fest
    adapter = {alighieri.KEY:alighieri, hortus.KEY:hortus, goldonetta.KEY:goldonetta, ravenna_fest.KEY:ravenna_fest,bic.KEY:bic,mv.KEY:mv}.get(item["key"])
    if adapter is not None:
        from opera_atlas.index_fetch_reuse import independent_pages
        verified=[]
        for target,detail in independent_pages(urls,lambda target:fetcher(
                db,source_id=row["id"],url=target,network_enabled=True),detail_counts):
            try:
                adapter.parse_detail(detail.html,target)
            except adapter.NotOpera:
                continue
            verified.append(target)
        urls=verified
        if adapter in (hortus,goldonetta,ravenna_fest,bic,mv) and not urls and not detail_counts["denied"]:
            rolling_health["programme_state"]="awaiting_official_programme"
    civic_observation_indexes=rolling_health.pop("observation_indexes",{})
    observed_for_recheck.extend((item["key"],target,
        future_health["next_season_url"] if target in future_urls else civic_observation_indexes.get(target,item["url"]),
        target in future_urls) for target in urls)
    for url in urls:
        uid="oa-index-"+hashlib.sha256((item["key"]+"|"+url).encode()).hexdigest()[:20]
        if uid not in seen:
            seen[uid]={"id":uid,"source_key":item["key"],
                       "official_url":url,"status":classify(item["key"],url,reviewed),
                       "first_seen":timestamp,"last_seen":timestamp}
        elif seen[uid]["status"]=="needs_review":
            seen[uid]["last_seen"]=timestamp
    if detail_counts["denied"]:
        page_health.update({"pagination_complete":False,"diagnostic":"partial_page_access_denied",
                            "independent_pages_denied":detail_counts["denied"],
                            "independent_pages_checked":detail_counts["checked"]})
    statuses.append({"key":item["key"],
                     "status":("partial_pagination" if (page_health.get("pagination_complete") is False
                                    or rolling_health.get("pagination_complete") is False
                                    or next_season_health.get("next_season_pagination_complete") is False) else "success"),
                     **page_health,
                     **rolling_health,
                     **next_season_health,
                     "links":len(urls),
                     "empty_official_opera_calendar":(
                         (item["key"] in ("bologna-comunale-opera-2026","teatro-grande-opera-2026") or rolling_health.get("programme_state")=="awaiting_official_programme" or rolling_health.get("empty_official_opera_calendar") is True) and len(urls)==0),
                     "required_links":1,
                     "new_review_candidates":sum(
                         x["source_key"]==item["key"] and x["status"]=="needs_review"
                         for x in seen.values())})


def scan(config:dict,existing:dict,*,fetcher=fetch_official_html,
         network_enabled:bool=False,now:str|None=None,
         check_next_season:bool=False,
         source_keys:set[str]|None=None,priority_keys:set[str]|None=None,
         allow_empty_selection:bool=False,measure_duration:bool=False):
    entries=validate_config(config)
    if source_keys is not None:
        approved={row["key"] for row in entries if row["access_status"]=="approved"}
        if (not source_keys and not allow_empty_selection) or not source_keys<=approved:
            raise ValueError("source-specific scan requires approved index keys")
        entries=[row for row in entries if row["key"] in source_keys]
    if priority_keys:
        entries.sort(key=lambda row:0 if row["key"] in priority_keys else 1)
    if existing.get("schema_version")!=1 or not isinstance(existing.get("candidates"),list):
        raise ValueError("invalid index candidate registry")
    seen={x["id"]:x.copy() for x in existing["candidates"]}
    reviewed=reviewed_source_urls()
    # Reconcile the historical 45 raw links from the first successful live
    # scan, keeping the audit trail rather than silently deleting entries.
    for candidate in seen.values():
        if candidate.get("reobserves"):
            continue  # re-observation reconciles against its own dated facts
        if candidate.get("status") in ("needs_review","excluded_nonopera","already_catalogued"):
            candidate["status"]=classify(candidate["source_key"],candidate["official_url"],reviewed)
    from opera_atlas.index_fetch_reuse import ScanFetch
    fetcher=ScanFetch(fetcher)
    statuses=[]
    observed_for_recheck=[]
    # The five venue-scoped TLS connectors share the same official programme.
    # Reuse only fresh, successful responses within this single scan.
    tls_pages={}
    timestamp=now or datetime.now(timezone.utc).isoformat(timespec="seconds")
    db=connect()
    try:
        migrate(db)
        for item in entries:
            # One source owns a private candidate delta. Do not lose other
            # sources or commit a partial unverified delta on a parser fault.
            started=time.monotonic()
            previous_reuses=fetcher.reused
            previous_robots_reuses=fetcher.robots_reused
            local_seen={key:row.copy() for key,row in seen.items()
                        if row["source_key"]==item["key"]}
            local_status=[]
            local_rechecks=[]
            try:
                _scan_one_source(item,db,fetcher,local_seen,reviewed,
                                 local_status,local_rechecks,tls_pages,timestamp,
                                 network_enabled=network_enabled,
                                 check_next_season=check_next_season)
                if len(local_status)!=1:
                    raise RuntimeError("connector did not produce exactly one observation")
            except (sqlite3.Error,MemoryError,SystemError):
                # Storage/integrity errors belong to the whole acquisition.
                raise
            except Exception as exc:
                # The per-source adapter may fail beyond its expected fetch
                # error boundary (pagination/detail parsing, for example).
                # Record the category only, never raw page content or tokens.
                if isinstance(exc,AccessDenied):
                    diagnostic="access_denied_or_robots_disallowed"
                elif isinstance(exc,FetchUnavailable):
                    diagnostic="official_source_unavailable"
                elif isinstance(exc,ValueError):
                    diagnostic="invalid_index_or_source_config"
                else:
                    diagnostic="connector_execution_error"
                status={"key":item["key"],"status":"unavailable_or_invalid",
                        "reason":type(exc).__name__,"diagnostic":diagnostic,
                        "required_links":1,"links":0}
                if isinstance(exc,FetchUnavailable):
                    if exc.category is not None:status["failure_category"]=exc.category
                    if exc.status_code is not None:status["http_status"]=exc.status_code
                elif isinstance(exc,ValueError) and not isinstance(exc,AccessDenied):
                    status["validation_stage"]=validation_stage(exc)
                elif diagnostic=="connector_execution_error":
                    status["failure_category"]="software_error"
                    print(f"::warning::Source {item['key']} adapter error: {type(exc).__name__}")
                local_status=[status]
            else:
                seen.update(local_seen)
                observed_for_recheck.extend(local_rechecks)
            if measure_duration:
                local_status[0]["duration_ms"]=round((time.monotonic()-started)*1000)
                shared=fetcher.reused-previous_reuses
                if shared:
                    local_status[0]["shared_fetch_reuses"]=shared
                robots_shared=fetcher.robots_reused-previous_robots_reuses
                if robots_shared:
                    local_status[0]["robots_policy_reuses"]=robots_shared
            statuses.extend(local_status)
    finally:
        db.close()
    from opera_atlas.reobservations import schedule
    requests=schedule(seen,observed_for_recheck,at=timestamp)
    for status in statuses:
        count=sum(seen[cid]["source_key"]==status["key"] for cid in requests)
        if count:
            status["reobservation_requests"]=count
            status["new_review_candidates"]=sum(
                x["source_key"]==status["key"] and x["status"]=="needs_review"
                for x in seen.values())
    return {"schema_version":1,"candidates":sorted(seen.values(),key=lambda x:x["id"])},statuses

def source_health_history(current:list[dict],previous:dict,*,checked_at:str):
    """Remember the last verified index independently of today's failures.

    A failed scan leaves candidate URLs intact but is NOT labelled healthy.
    last_success_at is never manufactured for sources with no prior success.
    """
    prior_rows=previous.get("sources",[]) if previous.get("schema_version")==1 else []
    prior={item["key"]:item for item in prior_rows
           if isinstance(item,dict) and isinstance(item.get("key"),str)}
    rows=[]
    for row in current:
        old=prior.get(row["key"],{})
        previous_ok=old.get("last_success_at")
        if previous_ok is None and old.get("status")=="success":
            previous_ok=previous.get("checked_at")
        last_links=old.get("last_successful_links")
        if last_links is None and old.get("status")=="success":
            last_links=old.get("links")
        fresh=row.get("status")=="success"
        from opera_atlas.source_failure_history import with_history
        tracked=with_history(row,old,checked_at=checked_at,
                             previous_checked_at=previous.get("checked_at"))
        rows.append({**tracked,
                     "last_success_at":checked_at if fresh else previous_ok,
                     "last_successful_links":row["links"] if fresh else last_links,
                     "current_scan_verified":fresh})
    return rows


INDEX_SCAN_MAX_AGE = timedelta(hours=3)


def rescan_source_keys(config:dict, previous:dict, baseline:dict)->set[str]|None:
    """Select changed or not-yet-attempted indexes after a full scan.

    None means a full scan is needed. An unchanged, actually attempted
    observation (including an error or unpublished next season) is retained.
    A transient failure gets its next attempt on the ordinary next cycle,
    not a second immediate national crawl.
    """
    entries=validate_config(config)
    try:
        if baseline.get("schema_version")!=1:
            return None
        before=validate_config(baseline["config"])
        health=baseline["health"]
        if (health.get("schema_version")!=1 or previous.get("schema_version")!=1
                or not isinstance(health.get("checked_at"),str)
                or not isinstance(health.get("sources"),list)
                or not isinstance(previous.get("sources"),list)):
            return None
        old_config={row["key"]:row for row in before}
        old_health={row["key"]:row for row in health["sources"]}
        current_health={row["key"]:row for row in previous["sources"]}
        keys={row["key"] for row in entries}
        if (set(old_config)-keys or set(old_health)!=set(old_config)
                or set(current_health)!=set(old_config)
                or len(old_health)!=len(health["sources"])
                or len(current_health)!=len(previous["sources"])):
            return None
        from opera_atlas.source_failure_history import instant
        checked_at=instant(health["checked_at"])
        if checked_at is None:
            return None
        selected=set()
        for row in entries:
            key=row["key"]
            old=old_health.get(key,{})
            if row["access_status"]!="approved":
                # A changed approval decision needs the full scanner's
                # non-network status handling, never an approved-only scan.
                if row!=old_config.get(key) or old!=current_health.get(key):
                    return None
                continue
            attempted=instant(old.get("last_attempt_at"))
            if (row!=old_config.get(key) or old!=current_health.get(key)
                    or attempted is None
                    or not timedelta(0)<=checked_at-attempted<=INDEX_SCAN_MAX_AGE):
                selected.add(key)
        return selected
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def merge_scan_health(previous:dict, scanned:list[dict])->list[dict]:
    """Retain the original observation and timestamp for unscanned sources."""
    old=previous.get("sources",[]) if previous.get("schema_version")==1 else []
    by_key={row["key"]:row for row in old
            if isinstance(row,dict) and isinstance(row.get("key"),str)}
    by_key.update({row["key"]:row for row in scanned})
    return [by_key[key] for key in sorted(by_key)]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--allow-network",action="store_true")
    parser.add_argument("--source-key",default=None,
                        help="Scan one approved index before the full crawl")
    parser.add_argument("--dry-run",action="store_true",
                        help="Check a source without committing candidates or health files")
    state=parser.add_mutually_exclusive_group()
    state.add_argument("--save-scan-state",type=Path,
                       help="Save this run's full scan configuration and health to a local checkpoint")
    state.add_argument("--resume-scan",type=Path,
                       help="Retry changed or unverified indexes from this run's full scan checkpoint")
    args=parser.parse_args()
    if (args.save_scan_state or args.resume_scan) and (
            not args.allow_network or args.source_key is not None or args.dry_run):
        parser.error("scan state options require a full network scan")
    if args.dry_run and args.source_key is None:
        parser.error("--dry-run requires --source-key: select exactly one connector")
    config=json.loads(CONFIG.read_text(encoding="utf-8"))
    current=json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {"schema_version":1,"candidates":[]}
    previous=json.loads(HEALTH.read_text(encoding="utf-8")) if HEALTH.exists() else {}
    selected={args.source_key} if args.source_key is not None else None
    if args.resume_scan:
        try:
            baseline=json.loads(args.resume_scan.read_text(encoding="utf-8"))
        except (OSError,ValueError):
            baseline={}
        selected=rescan_source_keys(config,previous,baseline)
        print(json.dumps({"index_rescan": "full" if selected is None else "incremental",
                          "selected_keys": sorted(selected) if selected is not None else None}))
    priorities=unscanned_source_keys(config,previous) if args.source_key is None else set()
    result,health=scan(
        config,current,network_enabled=args.allow_network,
        check_next_season=args.allow_network,
        source_keys=selected,
        priority_keys=priorities,
        allow_empty_selection=args.resume_scan is not None,
        measure_duration=args.allow_network)
    checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds")
    health=source_health_history(health,previous,checked_at=checked_at)
    if selected is not None:
        # A partial scan cannot erase health for theatres not rescanned.
        health=merge_scan_health(previous,health)
        if not selected:
            checked_at=previous["checked_at"]
    report={"schema_version":1,"checked_at":checked_at,"sources":health}
    if not args.dry_run:
        _write_atomic(OUTPUT,result)
        _write_atomic(PUBLIC,result)
        _write_atomic(HEALTH,report)
        if args.save_scan_state:
            _write_atomic(args.save_scan_state,{"schema_version":1,"config":config,"health":report})
    print(json.dumps({"dry_run":args.dry_run,
                      "candidates":len(result["candidates"]),
                      "healthy_sources":sum(x["current_scan_verified"] for x in health),
                      "unverified_sources":[{"key":x["key"],"diagnostic":x.get("diagnostic","not_approved")}
                                            for x in health if not x["current_scan_verified"]],
                      "sources":health}))

if __name__=="__main__":
    main()

