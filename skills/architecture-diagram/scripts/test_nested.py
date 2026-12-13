"""Cross-format checks for nested topology, settings and release boundaries."""

import copy
import json
import unittest
import xml.etree.ElementTree as ET

import architecture as arch
import engineering


class NestedTest(unittest.TestCase):
    def setUp(self):
        self.m = arch.load(arch.ROOT / "examples/engineering.json")
        self.v = self.m["views"][0]
        self.plan = self.v["plan"]

    def test_resource_group_and_service_are_editable(self):
        result = arch.render(self.m)
        xml = ET.fromstring(result["architecture.drawio"])
        cells = {c.get("id"): c for c in xml[0].iter("mxCell")}
        server = cells["api"]
        group = cells[server.get("parent")]
        self.assertEqual(
            cells[group.get("id") + ".title"].get("value"), "rg-library-dev"
        )
        self.assertNotEqual(group.get("parent"), "1")
        self.assertIn("dashed=1", group.get("style"))
        self.assertIn("shape=image", cells["api.icon"].get("style"))
        self.assertEqual(cells["api.icon"].get("parent"), "api")
        self.assertEqual(cells["ask"].get("target"), "api")
        self.assertEqual(cells["ask.badge"].get("parent"), "ask")
        self.assertGreater(
            float(server.find("mxGeometry").get("width")),
            self.plan["cards"]["api"]["rect"][2],
        )

    def test_reject_misplaced_service(self):
        self.plan["cards"]["api"]["parent"] = "external"
        with self.assertRaisesRegex(ValueError, "outside parent"):
            arch.render(self.m)

    def test_no_phantom_ports_or_diagonals(self):
        for points in ([[284, 330], [428, 330]], [[284, 330], [420, 340]]):
            self.plan["routes"]["ask"]["points"] = points
            with self.assertRaises(ValueError):
                arch.validate(self.m)

    def test_no_crossing_card(self):
        self.plan["routes"]["lookup"]["points"] = [[420, 330], [110, 330], [110, 160]]
        with self.assertRaisesRegex(ValueError, "passes through"):
            arch.validate(self.m)

    def test_separate_release_paths(self):
        pipes = self.m["engineering"]["pipelines"]
        alt = copy.deepcopy(pipes[0])
        alt["id"] = "separate"
        pipes.append(alt)
        overview = next(p for p in engineering.pages(self.m) if p["id"] == "_pipelines")
        parents = {b["key"]: b["parent"] for b in overview["boxes"]}
        self.assertTrue(overview["links"])
        for link in overview["links"]:
            self.assertEqual(parents[link["start"]], parents[link["end"]])

    def test_feature_requires_evidence(self):
        flag = self.m["nodes"][1]["settings"][0]
        flag["status"] = "unverified"
        with self.assertRaisesRegex(ValueError, "unverified settings"):
            arch.validate(self.m)
        flag["state"] = "unknown"
        arch.validate(self.m)
        flag["status"] = "observed"
        with self.assertRaises(ValueError):
            arch.validate(self.m)

    def test_english_output(self):
        self.m.update(translations={"title": "unused alternate"}, altLang="th")
        result = arch.render(self.m)
        self.assertNotIn("translations", json.loads(result["model.json"]))
        self.assertNotIn("unused alternate", result["index.html"])
        self.assertNotIn('data-act="language"', result["artifact.html"])
        self.m["summary"] = "\u0e01"
        with self.assertRaisesRegex(ValueError, "English"):
            arch.render(self.m)
