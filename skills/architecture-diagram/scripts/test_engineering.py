"""Engineering handoff regression tests using only the packaged synthetic fixture."""

import unittest
import xml.etree.ElementTree as ET

import architecture as arch
import engineering
import svgkit


class EngineeringTest(unittest.TestCase):
    def setUp(self):
        self.m = arch.load(arch.ROOT / "examples/engineering.json")
        self.doc = self.m["engineering"]
        self.stage = self.doc["pipelines"][0]["stages"][-1]
        self.gate = self.stage["gates"][0]

    def test_native_zone_membership_and_release_links(self):
        root = ET.fromstring(arch.render(self.m)["architecture.drawio"])
        chart = root.find("./diagram[@id='_infra_placement']")
        self.assertEqual(
            chart.find(".//mxCell[@id='n_index']").get("parent"), "z_store"
        )
        page = root.find("./diagram[@id='_release_promotion']")
        self.assertIsNotNone(page.find(".//mxCell[@source='step2'][@target='step3']"))
        self.assertIsNotNone(page.find(".//mxCell[@source='step2'][@target='check2']"))
        self.assertIn("QA lead", ET.tostring(page, encoding="unicode"))

    def test_bad_placement(self):
        z = self.doc["zones"][0]
        z["nodes"].append("api")
        with self.assertRaisesRegex(ValueError, "two zones"):
            arch.validate(self.m)
        z["nodes"] = ["reader"]
        with self.assertRaisesRegex(ValueError, "place every"):
            arch.validate(self.m)

    def test_unrelated_store_edge(self):
        self.doc["stores"][0]["read"] = ["ask"]
        with self.assertRaisesRegex(ValueError, "does not touch"):
            arch.validate(self.m)

    def test_reverse_one_way(self):
        self.doc["flows"][0]["steps"][0].update(edge="sync", reverse=True)
        with self.assertRaisesRegex(ValueError, "reverse step"):
            arch.validate(self.m)

    def test_gates_and_evidence(self):
        self.gate.update(decision="approved")
        with self.assertRaisesRegex(ValueError, "requires observation"):
            arch.validate(self.m)
        evidence = {"status": "observed", "asOf": "2026-02-01", "run": "r11"}
        self.stage.update(result="succeeded", **evidence)
        self.gate.update(**evidence, evidence="Review log 42")
        with self.assertRaisesRegex(ValueError, "decidedBy"):
            arch.validate(self.m)
        self.gate.update(decidedBy="Release lead")
        arch.validate(self.m)
        self.gate.update(run="r9")
        with self.assertRaisesRegex(ValueError, "match the stage"):
            arch.validate(self.m)
        self.gate.update(run="r11", decision="rejected")
        with self.assertRaisesRegex(ValueError, "conflicts"):
            arch.validate(self.m)

    def test_ungated_build_and_pending_example(self):
        self.doc["pipelines"][0]["stages"][0]["gates"] = []
        self.gate["decision"] = "pending"
        arch.validate(self.m)
        p = engineering.pages(self.m)[-1]
        self.assertIn("example pending", p["rows"][-1][3])
        self.stage["gates"] = []
        with self.assertRaisesRegex(ValueError, "require gate"):
            arch.validate(self.m)

    def test_hub_only_when_every_crossing_is_represented(self):
        self.assertNotIn(
            "_infra_topology", [p["id"] for p in engineering.pages(self.m)]
        )
        self.doc["zones"][0]["nodes"].remove("source")
        self.doc["zones"][1]["nodes"].append("source")
        arch.validate(self.m)
        page = engineering.pages(self.m)[0]
        self.assertEqual(page["id"], "_infra_topology")
        self.assertEqual(len(page["links"]), 3)
        self.assertIn("in", {e["direction"] for e in page["links"]})

    def test_default_blue(self):
        self.m.pop("accent")
        rendered = arch.render(self.m)
        self.assertIn(svgkit.ACCENTS["blue"][0], rendered["architecture.drawio"])
        self.assertIn(
            "--accent-l: " + svgkit.ACCENTS["blue"][0],
            rendered["artifact.html"].split(":root[data-accent=")[0],
        )
