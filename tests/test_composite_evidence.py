import unittest
from opera_atlas.programs import composite_evidence, credited_components


class CompositeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.heading="Cavalleria rusticana di Pietro Mascagni / Pagliacci di Ruggero Leoncavallo"
        self.html=f"<h1>{self.heading}</h1>"
        self.facts=[
            {"event_title":title,"composer":composer,"venue":"Teatro Sociale",
             "date":day,"starts_at":day+"T20:30:00+01:00"}
            for day in ("2027-01-10","2027-01-12")
            for title,composer in (("Cavalleria rusticana","Pietro Mascagni"),
                                   ("Pagliacci","Ruggero Leoncavallo"))]

    def test_explicit_double_bill(self):
        self.assertEqual(len(credited_components(self.heading)),2)
        self.assertEqual(composite_evidence(self.html,self.facts),self.heading)
        heading=self.heading.replace(" / "," | ")
        self.assertEqual(composite_evidence(f"<h1>{heading}</h1>",self.facts),heading)

    def test_incomplete_or_independent_events_are_not_a_program(self):
        self.assertIsNone(composite_evidence(self.html,self.facts[:-1]))
        self.assertIsNone(composite_evidence("<h1>Stagione lirica</h1>",self.facts))
        rows=[dict(x) for x in self.facts]
        rows[0]["starts_at"]="2027-01-10T18:00:00+01:00"
        self.assertIsNone(composite_evidence(self.html,rows))
        rows=[dict(x) for x in self.facts]
        rows[0]["venue"]="Altro teatro"
        self.assertIsNone(composite_evidence(self.html,rows))
