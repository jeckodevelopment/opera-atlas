"""A commissioned opera can have a sourced card before its plot is available."""
import json
import unittest

from scripts import publish_catalog_v2 as catalog
from scripts import publish_work_editorial as editorial
from scripts import publish_programs, publish_work_posters


class PendingCarraraWork(unittest.TestCase):
    def test_sourced_card_and_existing_double_bill(self):
        read = lambda p: json.loads(p.read_text(encoding="utf-8"))
        registry = read(catalog.REGISTRY)
        facts = read(catalog.MANIFEST)
        graph = catalog.assemble(facts, registry)
        card = next(w for w in editorial._build_editorial_from_graph(
            graph, registry, read(editorial.EDITORIAL), history=read(editorial.HISTORY)
        )["works"] if w["work_id"] == "oa-w-000162")
        self.assertEqual((card["title"], card["composer"]), ("L'amor mio", "Cristian Carrara"))
        self.assertEqual(card["synopsis"], "")
        self.assertTrue(card["history"]["premiere_planned"])
        self.assertEqual(card["history"]["librettist"], "Nikolai Prestia")
        programs = read(publish_programs.OUTPUT)["programs"]
        program = next(p for p in programs if p["source_url"].endswith("stagione-27-l-amor-mio.html"))
        self.assertEqual(program["components"][0]["work_id"], card["work_id"])
        self.assertEqual([r["local_date"] for r in program["performances"]],
                         ["2027-11-26", "2027-11-28"])
        publish_work_posters.check()
