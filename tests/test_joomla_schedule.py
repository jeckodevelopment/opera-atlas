import unittest
from scripts.local_joomla_index import production_schedules


class JoomlaScheduleTests(unittest.TestCase):
    def test_group_program_and_cancelled(self):
        works = [{"id": "w", "title": "Opera", "composer": "Composer"}]
        venues = [{"id": "v", "name": "Theatre", "city": "City", "region": "Region"}]
        stages = [{"id": s, "work_id": "w", "venue_id": "v"} for s in ("s1", "s2")]
        events = [
            {"id": "r1", "staging_id": "s1", "local_date": "2027-01-03", "starts_at": None},
            {"id": "r2", "staging_id": "s2", "local_date": "2027-01-01", "starts_at": None},
            {"id": "r3", "staging_id": "s2", "local_date": "2027-01-02", "status": "cancelled"},
            {"id": "r4", "staging_id": "s1", "local_date": "2027-01-04"},
        ]
        groups = [{"id": "g", "staging_ids": ["s1", "s2"]}]
        programs = [{"id": "p", "title": "Double bill", "components": [{"composer": "A"}, {"composer": "B"}],
                     "venue": "Other", "municipality": "Town", "region": "Region",
                     "performances": [{"local_date": "2027-01-04", "legacy_performance_ids": ["r4"]}]}]
        result = production_schedules(works, venues, stages, events, groups, programs)
        self.assertEqual(set(result), {"g", "p"})
        self.assertEqual([x["date"] for x in result["g"]], ["2027-01-01", "2027-01-03"])
        self.assertEqual(result["p"][0]["composer"], "A · B")
        self.assertEqual(result["p"][0]["title"], "Double bill")


if __name__ == "__main__":
    unittest.main()
