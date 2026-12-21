import unittest
from opera_atlas.santa_cecilia_opera import (
    INDEX, VENUE, NotOpera, calendar_page, eligible_detail, extract_index, parse_detail,
)


def detail(title="Siegfried", composer="Richard Wagner", classification="in forma scenica"):
    url = "https://santacecilia.it/concerto/siegfried-harding/"
    return (f'<link rel="canonical" href="{url}">'
            '<div class="luogoTxt"><a>Sala Santa Cecilia</a></div>'
            '<div class="specificheProgramma"><p>'
            f'<strong>{composer}</strong><br>{title}<br>{classification}</p></div>'
            '<section><div>Date e orari</div>'
            '<a href="https://www.google.com/calendar/render?action=TEMPLATE&amp;'
            'dates=20261021T180000%2F20261021T220000&amp;ctz=Europe%2FRome">calendar</a>'
            '</section>')


class SantaCeciliaTests(unittest.TestCase):
    url = "https://santacecilia.it/concerto/siegfried-harding/"

    def test_explicit_work_and_clock(self):
        title, composer, venue, dates = parse_detail(detail(), url=self.url)
        self.assertEqual((title, composer, venue), ("Siegfried", "Richard Wagner", VENUE))
        self.assertEqual(dates, [("2026-10-21", "18:00")])

    def test_reductions_and_nonopera_are_excluded(self):
        for classification in ("concerto", "opera lirica in riduzione", "scene da opera lirica"):
            with self.subTest(classification=classification), self.assertRaises(NotOpera):
                parse_detail(detail(classification=classification), url=self.url)

    def test_urls_and_pagination_are_scoped(self):
        self.assertTrue(eligible_detail(self.url))
        for url in (self.url + "?replica=1", self.url.replace("santacecilia.it", "example.org"),
                    self.url.replace("https:", "http:")):
            self.assertFalse(eligible_detail(url))
        self.assertEqual(calendar_page(1), INDEX)
        with self.assertRaises(ValueError):
            calendar_page(17)

    def test_calendar_deduplicates_replicas(self):
        html = ('<div class="archiveConcert" id="archiveReplace">'
                '<article class="replicaLoop"><h3 class="titolo"><a href="' + self.url +
                '?replica=1">Siegfried</a></h3></article>'
                '<article class="replicaLoop"><h3 class="titolo"><a href="' + self.url +
                '?replica=2">Siegfried</a></h3></article></div>')
        self.assertEqual(extract_index(html), ([self.url], 2))
