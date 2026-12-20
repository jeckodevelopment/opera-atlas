"""Public performances reviewed against the venue and producer calendars."""
import json
import unittest

from scripts.build_verified_catalog import ROOT, MANIFEST, build


class PineroloMarcheCatalogTests(unittest.TestCase):
    def test_exact_public_showtimes(self):
        manifest = json.loads((ROOT / "public/catalog/v2/manifest.json").read_text())
        base = ROOT / "public/catalog/v2"
        tables = {name: json.loads((base / info["path"]).read_text())[name]
                  for name, info in manifest["files"].items()}
        works = {w["id"]: w["title"] for w in tables["works"]}
        venues = {v["id"]: v for v in tables["venues"]}
        staging = {s["id"]: s for s in tables["stagings"]}
        selected = {p["key"] for p in json.loads(
            (ROOT / "data/reviewed-pinerolo-marche-2026-27.json").read_text())["productions"]}
        registry = json.loads((ROOT / "data/identity-registry.json").read_text())
        ids = {registry["stagings"][key]["id"] for key in selected if key in registry["stagings"]}
        result = []
        for p in tables["performances"]:
            if p["staging_id"] in ids:
                stage = staging[p["staging_id"]]
                result.append((works[stage["work_id"]], venues[stage["venue_id"]]["city"],
                               p["starts_at"][:16]))
        self.assertCountEqual(result, [
            ("Norma", "Pinerolo", "2026-11-20T20:45"),
            ("L’elisir d’amore", "Pinerolo", "2027-02-13T20:45"),
            ("Lucia di Lammermoor", "Ascoli Piceno", "2027-03-06T20:30"),
            ("Lucia di Lammermoor", "Fermo", "2027-03-13T20:30"),
            ("Lucia di Lammermoor", "Fano", "2027-03-20T20:30"),
            ("Don Giovanni", "Fano", "2026-11-14T20:30"),
            ("Don Giovanni", "Fermo", "2026-11-21T20:30"),
            ("Don Giovanni", "Ascoli Piceno", "2026-11-28T20:30"),
        ])
        programs = json.loads((ROOT / "public/catalog/programs.json").read_text())["programs"]
        pinerolo = {p["title"]: p["performances"][0]["starts_at"][:16]
                    for p in programs if p["municipality"] == "Pinerolo"}
        self.assertEqual(pinerolo, {
            "Suor Angelica / Cavalleria rusticana": "2027-03-13T20:45",
            "La serva padrona / Gianni Schicchi": "2027-04-10T20:45",
        })

    def test_unreviewed_showtime_rejected(self):
        facts = json.loads(MANIFEST.read_text())
        row = next(p for p in facts["productions"] if p["key"] == "pinerolo-2027-elisir")
        row["dates"].append(["2027-02-14", "20:45"])
        with self.assertRaisesRegex(ValueError, "unreviewed Pinerolo"):
            build(facts)
