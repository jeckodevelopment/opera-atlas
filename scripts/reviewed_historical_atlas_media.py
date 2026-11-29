"""Narrow Atlas-only review of individual, historically published public-domain files.

Each exception is tied to the reviewed file identity and revision, not a general
permission to ignore missing attribution. Conflicting current rights always win.
"""
from urllib.parse import unquote, urlsplit
import re

PINS = {
    "Ryunosuke Akutagawa 01.jpg": {
        "author": "Unknown author Unknown author",
        "sha1": "83e4ebbce2d6b4b7d0d4edb7afd17fb30a40c7b2",
        "credit_author": "Fotografo non identificato — Historical Photograph, Rekishi-Shasin Kai",
        "basis": "Published September 1927 in Historical Photograph; anonymous historical publication over 70 years ago, PD-Japan-oldphoto and PD-1996; US pre-1931 publication.",
        "review_source": "https://commons.wikimedia.org/w/index.php?title=File:Ryunosuke_Akutagawa_01.jpg&oldid=1173029458",
    },
    "Pescucci Callas 1969.png": {
        "author": "Unknown author Unknown author",
        "mime": "image/png",
        "revision_minute": "2025-11-24T14:41",
        "credit_author": "Fotografo non identificato — Cinecittà News",
        "basis": "1969 documentary photograph of Gabriella Pescucci and Maria Callas on the Medea set; Commons explicitly records PD-Italy (simple photograph) and PD-1996 (US). Reviewed source and exact upload revision only.",
        "review_source": "https://commons.wikimedia.org/wiki/File:Pescucci_Callas_1969.png",
    },
    "Ariadne Auf Naxos.jpg": {
        "author": "Ernst Stern († 1954)", "sha1": "c788aceab5c3a2852bfade6569307a3df9d4c234",
        "basis": "Boston Public Library, title page published 1912; author died 1954 (life+70 expired); US pre-1931 publication.",
    },
    "Giuseppe Verdi, Simon Boccanegra first edition libretto for the 1881 revision of the opera.jpg": {
        "author": "Uncredited (Edizioni Ricordi)", "sha1": "13c303417905334114e2568981b41516202b732b",
        "basis": "Harvard Library Merritt Mus 589.350.9 PHI; anonymous cover published 1881; PD-anon-expired.",
    },
    "Mozart Die Entführung aus dem Serail Uraufführung 1782.jpg": {
        "author": "Unknown author Unknown author", "sha1": "be313e90e7cb168de52b68a1db7e2b619ddc55c3",
        "credit_author": "Autore non identificato — locandina del Burgtheater, 1782",
        "basis": "Faithful reproduction of the 1782 premiere playbill; anonymous historical publication and PD-Art.",
    },
    "Pagliacci Original Score Cover.jpg": {
        "author": "Artist: Unknown", "sha1": "b7501f036acaa266761cf592d107f63b93b978e4",
        "credit_author": "Illustratore non identificato — Casa Sonzogno",
        "basis": "First edition score cover published by E. Sonzogno, Milan, 1892; anonymous historical publication, US pre-1931.",
    },
    "Poster Otello by Giuseppe Verdi.jpg": {
        "author": "Illustrazione Italiana", "revision_minute": "2018-07-26T19:19",
        "basis": "1887 issue of L'Illustrazione Italiana, Archivio Storico Ricordi; VRT ticket 2022031410007974; Commons PD Italy and PD US expired.",
    },
    "Jenufa.jpg": {
        "author": "Unknown author Unknown author", "revision_minute": "2007-04-07T09:17",
        "credit_author": "Autore non identificato — locandina della prima del 1904",
        "basis": "Anonymous premiere poster published in Brno in 1904; historical anonymous publication and US pre-1931; Commons PD mark.",
    },
    "Locandina Nozze di Figaro.jpg": {
        "author": "Unknown author Unknown author The original uploader was TheLoneRanger at English Wikipedia .",
        "revision_minute": "2024-05-11T23:13",
        "credit_author": "Autore non identificato — locandina del Burgtheater, 1786",
        "basis": "Historic anonymous premiere playbill published in Vienna in 1786, faithful reproduction; Commons PD mark.",
    },
    "La bohème by Leoncavallo - poster for the 1897 premiere.jpg": {
        "author": "Not identified",
        "revision_minute": "2012-02-09T12:05",
        "credit_author": "Autore non identificato — Teatro La Fenice",
        "basis": "Poster published Venice 1897, reproduced in Teatro La Fenice 2008 libretto p. 129; anonymous historical publication in Italy, pre-1931 US publication.",
        "review_source": "https://commons.wikimedia.org/w/index.php?title=File:La_boh%C3%A8me_by_Leoncavallo_-_poster_for_the_1897_premiere.jpg"
    },
    "Les pêcheurs de perles, opéra de Georges Bizet - estampes - btv1b84056636 (1 of 5).jpg": {
        "author": "",
        "sha1": "5a43cde017e1f67282aac33c569e776f0c9be712",
        "credit_author": "Autore non indicato — Bibliothèque nationale de France",
        "basis": "BnF Arts du spectacle 4-ICO THE-2042, historical print for 1863 premiere; anonymous historical publication, US expired; Gallica scan.",
        "review_source": "https://commons.wikimedia.org/w/index.php?title=File:Les_p%C3%AAcheurs_de_perles,_op%C3%A9ra_de_Georges_Bizet_-_estampes_-_btv1b84056636_(1_of_5).jpg&oldid=1144421364"
    },
    "Tristan and Isolde by Nicholas Roerich 03.jpg": {
        "author": "Nicholas Roerich",
        "revision_minute": "2011-08-31T12:14",
        "basis": "1912 scenery/costume design by Nicholas Roerich (died 1947); source page explicitly states PD-Russia-expired and US publication before 1931; Italian life+70 elapsed.",
        "review_source": "https://commons.wikimedia.org/w/index.php?title=File:Tristan_and_Isolde_by_Nicholas_Roerich_03.jpg&oldid=649881649"
    },
    "Turandot-Arlechino Premier Poster 600391.jpg": {
        "author": "Unknown author Unknown author",
        "revision_minute": "2009-06-11T01:28",
        "credit_author": "Autore non identificato — manifesto della prima, Zurigo 1917",
        "basis": "Anonymous public premiere playbill of Busoni Turandot and Arlecchino on 11 May 1917; published over 100 years ago; PD mark and historical anonymous publication.",
        "review_source": "https://commons.wikimedia.org/wiki/File:Turandot-Arlechino_Premier_Poster_600391.jpg"
    },
    "Zauberflöte-Theaterzettel1791.jpg": {
        "author": "",
        "revision_minute": "2017-04-03T08:34",
        "credit_author": "Autore non identificato — locandina del Theater auf der Wieden, 1791",
        "basis": "Playbill of Vienna premiere 30 September 1791, historical text published in 1791; PD mark.",
        "review_source": "https://commons.wikimedia.org/w/index.php?title=File:Zauberfl%C3%B6te-Theaterzettel1791.jpg&oldid=1211269073"
    },
    "Libretto Cover Andrea Chenier.jpg": {
        "author": "",
        "revision_minute": "2016-07-19T08:04",
        "credit_author": "Autore non indicato — Fred Rullman, Inc.",
        "basis": "Historical libretto cover published by Fred Rullman, Inc., circa 1910/1921; original upload identifies publisher, PD mark; US publication before 1931.",
        "review_source": "https://commons.wikimedia.org/w/index.php?title=File:Libretto_Cover_Andrea_Chenier.jpg&oldid=1128164829"
    },
    "Siberia - dramma in tre atti (1903) (14763476032).jpg": {
        "author": "Giordano, Umberto, 1867-1948; Illica, Luigi, 1857-1919; Delli Ponti, Raffaele, 1864-1936",
        "sha1": "9c6c70cc9cca955d1f07fbd57dbc4a20bfa066a3",
        "metadata": "flickr_no_known_restrictions",
        "basis": "Sonzogno score published Milan 1903, all named authors died by 1948; UNC Music Library digitization siberiadrammaint00gior, page n219. Original work PD in Italy and US; exact historical score page, not a blanket Flickr approval.",
        "review_source": "https://commons.wikimedia.org/w/index.php?title=File:Siberia_-_dramma_in_tre_atti_(1903)_(14763476032).jpg&oldid=1190878692"
    },
    "Wagner - Siegfried, act II - Once more say to me, Lovely singer - Ferdinand Leeke - The Victrola book of the opera.jpg": {
        "author": "Internet Archive Book Images",
        "sha1": "7a486b10aa24f66ae1d2b2ab05a2c5273e418eb9",
        "metadata": "flickr_no_known_restrictions",
        "credit_author": "Ferdinand Leeke — Internet Archive Book Images / Harold B. Lee Library",
        "basis": "Illustration by Ferdinand Leeke (died no later than 1937), published in The Victrola book of the opera, Camden 1917, bookleaf 466; pre-1931 publication and life+70 expired; reviewed crop/greyscale version.",
        "review_source": "https://commons.wikimedia.org/w/index.php?title=File:Wagner_-_Siegfried,_act_II_-_Once_more_say_to_me,_Lovely_singer_-_Ferdinand_Leeke_-_The_Victrola_book_of_the_opera.jpg&oldid=1202138676"
    },
}


def normalized_sha1(value):
    if not isinstance(value, str):
        return None
    if re.fullmatch(r"[0-9a-f]{40}", value):
        return value
    if re.fullmatch(r"[0-9a-z]{1,31}", value):
        number = int(value, 36)
        if number < 2**160:
            return f"{number:040x}"
    return None


def reviewed_pd(filename, source, original, image, field, blocked):
    pin = PINS.get(filename)
    if not pin:
        return None
    # Historical scanned pages can have a generic Flickr metadata label even
    # when the actual published work is independently documented as PD.
    # Admit only the exact reviewed checksum, never infer PD from that label.
    flickr = pin.get("metadata") == "flickr_no_known_restrictions"
    if flickr:
        rights_ok = (bool(pin.get("sha1")) and field("Copyrighted").casefold() == "true"
                     and field("License") == "" and field("LicenseShortName") == "No restrictions"
                     and field("LicenseUrl") == "https://www.flickr.com/commons/usage/")
    else:
        rights_ok = (field("Copyrighted").casefold() == "false"
                     and field("License").casefold() == "pd"
                     and field("LicenseShortName").casefold() == "public domain"
                     and field("LicenseUrl") in ("", "https://creativecommons.org/publicdomain/mark/1.0/"))
    if (not source or not original or image.get("mime") != pin.get("mime", "image/jpeg")
            or unquote(urlsplit(source).path) != "/wiki/File:" + filename.replace(" ", "_")
            or unquote(urlsplit(original).path).rsplit("/", 1)[-1] != filename.replace(" ", "_")
            or field("Artist") != pin["author"]
            or not rights_ok
            or field("Restrictions")
            or blocked - {"Category:Template Unknown (author)", "Category:Files with no machine-readable author"}):
        return None
    sha1 = normalized_sha1(image.get("sha1"))
    if not sha1 or (pin.get("sha1") and sha1 != pin["sha1"]):
        return None
    if pin.get("revision_minute") and not str(image.get("timestamp", "")).startswith(pin["revision_minute"] + ":"):
        return None
    return {"author": pin.get("credit_author", pin["author"]), "sha1": sha1, "basis": pin["basis"]}
