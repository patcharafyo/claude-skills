"""Coverage, evidence boundaries and native output of the component graph."""

import unittest
import xml.etree.ElementTree as ET

import architecture as arch
from graph import resolve, result_rows


class ComponentGraphTest(unittest.TestCase):
    def setUp(self):
        self.m = arch.load(arch.ROOT / "examples/full-system.json")

    def test_stable_mapping(self):
        arch.validate(self.m)
        plan = resolve(self.m)
        self.assertEqual(self.m["views"][plan["home"]]["id"], "request")
        for flow, scenes in zip(self.m["engineering"]["flows"], plan["plans"]):
            self.assertEqual(len(scenes), len(flow["steps"]))
            self.assertEqual(len(set(scenes)), 1)
            for step, scene in zip(flow["steps"], scenes):
                self.assertIn(step["edge"], self.m["views"][scene]["edges"])

    def test_split_flow(self):
        self.m["graph"] = {"view": "request"}
        self.m["views"] = [{"id":"left","edges":["ask","search"]},
                           {"id":"request","edges":["ask"]},
                           {"id":"right","edges":["answer","ask"]}]
        self.m["engineering"]["flows"] = self.m["engineering"]["flows"][:1]
        self.assertEqual(resolve(self.m)["plans"], [[0,0,2,2]])

    def test_bad_bindings(self):
        for config in [{"view":"missing"}, {"view":"refresh","coreEdges":["ask"]},
                       {"coreEdges":["ask","ask"]}, {"flowViews":{"hours":"refresh"}},
                       {"flowViews":{"missing":"request"}}, {"resultsSheet":"yes"}]:
            self.m["graph"] = config
            with self.subTest(config=config), self.assertRaises(ValueError):
                arch.validate(self.m)

    def test_run_direction(self):
        self.m["scenarios"][0]["runs"][0]["steps"][0]["reverse"] = True
        arch.validate(self.m)
        self.m["scenarios"][-1]["runs"][0]["steps"][-1]["reverse"] = True
        with self.assertRaisesRegex(ValueError,"reverse scenario"):
            arch.validate(self.m)

    def test_results_are_opt_in_and_editable(self):
        root = ET.fromstring(arch.render(self.m)["architecture.drawio"])
        sheet = root.find("diagram[@id='_results']")
        cells = [c.get("value", "") for c in sheet.iter("mxCell") if c.get("vertex") == "1"]
        self.assertTrue(any("Publication deferred" in s for s in cells))
        self.assertTrue(any("Synthetic storage event 03" in s for s in cells))
        del self.m["graph"]["resultsSheet"]
        xml = arch.render(self.m)["architecture.drawio"]
        self.assertNotIn("Publication deferred", xml)
        self.assertNotIn('id="_results"', xml)

    def test_missing_and_escaped_results(self):
        r = self.m["scenarios"][0]["runs"][0]
        del r["result"]
        r["answer"] = 'A & B </script><img src=x>'
        files = arch.render(self.m)
        self.assertNotIn(r["answer"], files["artifact.html"])
        self.assertEqual(result_rows(self.m)[0][3], r["answer"])
        ET.fromstring(files["architecture.drawio"])

    def test_legacy_and_isolated(self):
        m = arch.load(arch.ROOT / "examples/library.json")
        self.assertEqual(resolve(m), {"home":0, "plans":[]})
        self.assertEqual(result_rows(m), [])
        m.pop("scenarios")
        m["edges"] = []
        m["nodes"] = m["nodes"][:1]
        m["views"] = [{"id":"single","name":"Standalone","grid":[[m["nodes"][0]["id"]]],"edges":[]}]
        arch.render(m)
