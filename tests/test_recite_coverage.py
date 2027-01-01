"""Validate found vs published coverage without counting duplicate works."""
import unittest
from scripts.recite_coverage import detect


class ReciteCoverageTests(unittest.TestCase):
    def test_independent_missing_showtime(self):
        published = {"reviewed_on": "2026-11-21", "productions": [
            {"venue": "Teatro Regio", "municipality": "Torino", "region": "Piemonte",
             "dates": [["2027-01-10", "20:00"], ["2027-01-11", "15:00"]]}
        ]}
        observations = {"evidence": [
            {"status": "needs_editorial_review", "event_facts": [
                {"venue": "Teatro Regio di Torino", "date": "2027-01-10",
                 "starts_at": "2027-01-10T20:00:00+01:00"},
                {"venue": "Teatro Regio di Torino", "date": "2027-01-12",
                 "starts_at": "2027-01-12T20:00:00+01:00"}]}
        ]}
        venue = detect(published, observations)["venues"][0]
        self.assertEqual((venue["published"], venue["found"], venue["missing"]),
                         (2, 3, 1))
        self.assertEqual(venue["percent"], 66.7)

    def test_excluded_candidate_not_counted_despite_stale_evidence(self):
        published = {"reviewed_on": "x", "productions": [
            {"venue": "Teatro Giglio", "municipality": "Lucca", "region": "Toscana",
             "dates": [["2027-01-22", "20:30"]]}]}
        observations = {"evidence": [{"candidate_id": "concert",
            "status": "needs_editorial_review", "event_facts": [
                {"venue": "Teatro Giglio", "date": "2027-03-12",
                 "starts_at": "2027-03-12T21:00:00+01:00"}]}]}
        candidates = {"candidates": [{"id": "concert", "status": "excluded_nonopera"}]}
        row = detect(published, observations, candidates=candidates)["venues"][0]
        self.assertEqual((row["published"], row["found"], row["missing"]), (1, 1, 0))

    def test_multi_work_same_evening_is_one_recita(self):
        facts = [{"venue": "Teatro Grande", "date": "2026-12-11",
                  "starts_at": "2026-12-11T20:00:00+01:00",
                  "event_title": title} for title in
                 ("Cavalleria rusticana", "Pagliacci")]
        report = detect({"reviewed_on": "x", "productions": []},
                        {"evidence": [{"event_facts": facts}]})
        self.assertEqual(report["venues"][0]["found"], 1)
        self.assertEqual(report["venues"][0]["missing"], 1)

    def test_torino_and_parma_not_merged(self):
        published = {"reviewed_on": "x", "productions": [
            {"venue": name, "municipality": city, "region": "x",
             "dates": [["2027-01-01", "20:00"]]}
            for name, city in (("Teatro Regio", "Torino"),
                               ("Teatro Regio di Parma", "Parma"))
        ]}
        rows = detect(published, {"evidence": []})["venues"]
        self.assertEqual(len(rows), 2)

    def test_no_published_data_can_still_have_verified_found(self):
        rows = detect({"reviewed_on": "x", "productions": []},
                      {"evidence": [{"status": "needs_editorial_review",
                                     "event_facts": [{"venue": "Teatro Grande",
                                                     "date": "2027-03-01",
                                                     "starts_at": "2027-03-01T20:00:00+01:00"}]}]})["venues"]
        self.assertEqual((rows[0]["published"], rows[0]["found"], rows[0]["percent"]),
                         (0, 1, 0.0))


    def test_homonyms_use_canonical_ids_and_source_specific_cities(self):
        cities = ("Como", "Rovigo", "Bergamo", "Trento")
        registry = {"venues": {}, "stagings": {}}
        published = {"reviewed_on": "x", "productions": []}
        for i, city in enumerate(cities):
            venue_id = f"oa-v-{i:06d}"
            registry["venues"][city + "|Teatro Sociale"] = {
                "id": venue_id, "city": city, "name": "Teatro Sociale", "region": "x"}
            registry["stagings"][city] = {"venue_id": venue_id}
            published["productions"].append({
                "key": city, "venue": "Teatro Sociale", "municipality": city,
                "region": "x", "dates": [["2027-01-01", "20:00"]]})
        evidence = {"evidence": [
            {"source_key": source, "event_facts": [
                {"venue": "Teatro Sociale", "date": "2027-01-01",
                 "starts_at": "2027-01-01T20:00:00+01:00"},
                {"venue": "Teatro Sociale", "date": "2027-01-02",
                 "starts_at": "2027-01-02T20:00:00+01:00"}]}
            for source in ("rovigo-sociale-opera-2026-27", "donizetti-opera-2026",
                           "haydn-rolling-opera")]}
        rows = {r["city"]: r for r in detect(published, evidence, registry=registry)["venues"]}
        self.assertEqual(len(rows), 4)
        for i, city in enumerate(cities):
            self.assertEqual(rows[city]["venue_key"], f"oa-v-{i:06d}")
            self.assertEqual(rows[city]["published"], 1)
            self.assertEqual(rows[city]["missing"], 0 if city == "Como" else 1)

    def test_ambiguous_evidence_is_not_assigned_to_homonym(self):
        published = {"reviewed_on": "x", "productions": [
            {"venue": "Teatro Verdi", "municipality": city, "region": "x",
             "dates": [["2027-01-01", "20:00"]]} for city in ("Pisa", "Padova")]}
        evidence = {"evidence": [{"source_key": "unknown-circuit",
            "event_facts": [{"venue": "Teatro Verdi", "date": "2027-01-01",
                             "starts_at": "2027-01-01T20:00:00+01:00"}]}]}
        rows = detect(published, evidence)["venues"]
        self.assertEqual(len(rows), 3)
        unresolved = next(r for r in rows if r["city"] is None)
        self.assertEqual(unresolved["scope"], "unresolved_venue_identity")
        self.assertEqual((unresolved["published"], unresolved["missing"]), (0, 1))
        self.assertTrue(all(r["independent_observations"] == 0 for r in rows if r["city"]))

    def test_maggio_room_alias_does_not_count_published_recite_twice(self):
        venue = "Teatro del Maggio Musicale Fiorentino"
        published = {"reviewed_on":"x","productions":[
            {"venue":venue,"municipality":"Firenze","region":"Toscana",
             "dates":[["2027-01-01","20:00"]]},
            {"venue":"Teatro Goldoni","municipality":"Firenze","region":"Toscana",
             "dates":[["2027-01-02","20:00"]]}]}
        p={"source_key":"maggio-fiorentino-calendar-2027","event_facts":[
            {"venue":"Teatro del Maggio - Sala Grande","date":"2027-01-01",
             "starts_at":"2027-01-01T20:00:00+01:00"},
            {"venue":"Teatro Goldoni","date":"2027-01-02",
             "starts_at":"2027-01-02T20:00:00+01:00"}]}
        rows=detect(published,{"evidence":[p]})["venues"]
        self.assertEqual(len(rows),2)
        self.assertTrue(all(r["published"]==r["found"]==1 for r in rows))
        changed=detect(published,{"evidence":[{**p,"event_facts":[
            {**p["event_facts"][0],"date":"2027-01-03","starts_at":"2027-01-03T20:00:00+01:00"}]}]})["venues"]
        self.assertEqual(next(r for r in changed if r["venue"]==venue)["missing"],1)

    def test_composite_and_alias_match_only_same_city(self):
        published = {"reviewed_on": "x", "productions": [
            {"venue": "Teatro Sociale", "municipality": "Rovigo", "region": "Veneto",
             "dates": [["2027-01-01", "20:00"]]},
            {"venue": "Teatro Sociale di Mantova", "municipality": "Mantova", "region": "Lombardia",
             "dates": [["2027-01-01", "20:00"]]}]}
        programs = {"programs": [{"venue": "Teatro Sociale", "municipality": "Mantova",
            "region": "Lombardia", "performances": [
                {"local_date": "2027-01-01", "starts_at": "2027-01-01T20:00:00+01:00"},
                {"local_date": "2027-01-02", "starts_at": "2027-01-02T20:00:00+01:00"}]}]}
        rows = {r["city"]: r for r in detect(published, {"evidence": []}, programs)["venues"]}
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows["Mantova"]["published"], 2)
        self.assertEqual(rows["Rovigo"]["published"], 1)


    def test_bologna_temporary_historical_venue_is_not_a_gap(self):
        published={"reviewed_on":"x","productions":[{"venue":"Teatro Comunale di Bologna",
            "municipality":"Bologna","region":"Emilia-Romagna","dates":[["2026-06-12","20:00"]]}]}
        evidence={"evidence":[{"source_key":"bologna-comunale-opera-2026","event_facts":[
            {"venue":"Comunale Nouveau","date":"2026-06-12","starts_at":"2026-06-12T20:00:00+02:00"}]}]}
        rows=detect(published,evidence)["venues"]
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0]["published"],rows[0]["found"],rows[0]["missing"]),(1,1,0))

    def test_bologna_legacy_source_label_matches_canonical_venue(self):
        published = {"reviewed_on": "x", "productions": [
            {"venue": "Teatro Comunale di Bologna", "municipality": "Bologna",
             "region": "Emilia-Romagna", "dates": [["2027-01-01", "20:00"]]},
            {"venue": "Teatro Auditorium Manzoni", "municipality": "Bologna",
             "region": "Emilia-Romagna", "dates": [["2027-01-02", "20:00"]]}]}
        evidence = {"evidence": [
            {"source_key": "bologna-comunale-opera-2027", "event_facts": [
                {"venue": "Teatro Comunale", "date": "2027-01-01",
                 "starts_at": "2027-01-01T20:00:00+01:00"},
                {"venue": "Teatro Auditorium Manzoni", "date": "2027-01-02",
                 "starts_at": "2027-01-02T20:00:00+01:00"}]}]}
        rows = detect(published, evidence)["venues"]
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertEqual((row["published"], row["found"], row["missing"]), (1, 1, 0))
            self.assertEqual(row["independent_observations"], 1)


if __name__ == "__main__":
    unittest.main()
