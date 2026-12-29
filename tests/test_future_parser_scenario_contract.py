"""Tracked future coverage must refer to real tests, not hand-written passes."""
import ast
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]

class FutureParserScenarioContract(unittest.TestCase):
    def test_registered_source_and_actual_test_method(self):
        matrix=json.loads((ROOT/"data/future-parser-scenarios.json").read_text())
        self.assertEqual(matrix["schema_version"],1)
        approved={r["key"] for p in ("data/season-index-config.json","data/daily-source-config.json")
                  for r in json.loads((ROOT/p).read_text())["sources"]}
        seen=set()
        for item in matrix["scenarios"]:
            key=item["source_key"]
            self.assertIn(key,approved)
            self.assertNotIn(key,seen)
            seen.add(key)
            self.assertIn(item["scope"],{"repertoire_and_dates","date_only_review","explicit_year","index_only"})
            self.assertTrue(item["tests"])
            for case in item["tests"]:
                path=Path(case["file"])
                self.assertEqual(path.parent,Path("tests"))
                self.assertTrue(path.name.startswith("test_") and path.suffix==".py")
                node=ast.parse((ROOT/path).read_text())
                methods={method.name for cls in node.body if isinstance(cls,ast.ClassDef)
                         for method in cls.body if isinstance(method,ast.FunctionDef) and method.name.startswith("test_")}
                self.assertIn(case["method"],methods,str(case))

    def test_dashboard_distinguishes_test_evidence_from_real_programmes(self):
        import subprocess
        source=(ROOT/"diagnostics/index.html").read_text()
        start=source.index("function futureScenarioSummary(")
        end=source.index("async function refreshFutureValidation(",start)
        script=source[start:end]+"""
const assert=require("node:assert/strict");
const lifecycle={schema_version:1,sources:[
    {source_key:"a",future_season_verified:false},
    {source_key:"b",future_season_verified:true},
    {source_key:"c",future_season_verified:false},
    {source_key:"historic",strategy:"legacy_year_bound",successor_source_key:"a"},
    {source_key:"fixed",evergreen_reusability:"fixed_production_set",fixed_source_successor_key:"a"},
    {source_key:"notice",evergreen_reusability:"historical_notice"},
    {source_key:"unverified-successor",successor_source_key:"b"},
    {source_key:"unregistered-successor",successor_source_key:"daily"}]};
const matrix={schema_version:1,scenarios:[
    {source_key:"a",scope:"repertoire_and_dates"},
    {source_key:"b",scope:"index_only"},
    {source_key:"daily",scope:"date_only_review"}]};
const result=futureScenarioSummary(lifecycle,matrix);
assert.equal(result.full,1);assert.equal(result.partial,1);
assert.equal(result.missing,3);assert.equal(result.observed,1);
assert.equal(result.covered,2);assert.equal(result.notices,1);
assert.equal(result.full+result.partial+result.covered+result.notices+result.missing,8);
assert.equal(result.additional.length,1);
assert.equal(result.indexRows[0].future_season_verified,false);
"""
        subprocess.run(["node","-e",script],check=True)
        self.assertIn("void refreshFutureValidation(data.auto)",source)

if __name__=="__main__":
    unittest.main()
