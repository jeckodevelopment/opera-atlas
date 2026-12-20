import unittest

from opera_atlas.milano_lirica import (
    GREGORIANUM, SOURCES, eligible_detail, extract_index, parse_detail,
)


class GregorianumRollingTests(unittest.TestCase):
    def test_location_index_discovers_new_ticket_links_only(self):
        url = SOURCES[GREGORIANUM]["index"]
        html = """
        <a href="/evento/1/other">outside</a>
        <div class="artist-event-item"><div>
          <a href="/evento/54729/il-flauto-magico">Acquista</a>
          <a href="https://example.org/evento/2/test">other</a>
        </div></div>
        """
        self.assertEqual(extract_index(GREGORIANUM, html, url=url),
                         ["https://www.mailticket.it/evento/54729/il-flauto-magico"])
        self.assertFalse(eligible_detail(GREGORIANUM, url + "?x=1"))

    def test_requires_exact_venue_credit_and_time(self):
        url = "https://www.mailticket.it/evento/54729/il-flauto-magico"
        html = """
        <h1 id="titolo-man">IL FLAUTO MAGICO</h1>
        <h2 id="h2mansottot">Di W. A. Mozart</h2>
        <p>domenica 18/04/2027</p><p>Inizio: 16:00</p>
        <div class="nw_cntr"><a href="/location/0131450573509/sala-gregorianum">
        Sala Gregorianum</a> Via Lodovico Settala, 27</div>
        """
        self.assertEqual(parse_detail(GREGORIANUM, url, html),
                         ("Die Zauberflöte", "Wolfgang Amadeus Mozart",
                          "Teatro Gregorianum", [("2027-04-18", "16:00")]))
        for old, new in [("Mozart", "Verdi"), ("Sala Gregorianum", "Sala diversa"),
                         ("Inizio:", "Apertura:"), ("IL FLAUTO MAGICO", "Riduzione del flauto magico")]:
            with self.assertRaises(ValueError):
                parse_detail(GREGORIANUM, url, html.replace(old, new))
