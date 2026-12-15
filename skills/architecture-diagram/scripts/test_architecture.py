"""Offline regression checks using the synthetic library. No browser or cloud required."""

import base64
import copy
import json
import unittest
import xml.etree.ElementTree as ET

import architecture as arch
import evidence
from drawio_export import icon_uri


class ArchitectureTests(unittest.TestCase):
    def setUp(self):
        self.model = arch.load(arch.ROOT / "examples/library.json")

    def test_reproducible(self):
        self.assertEqual(
            arch.render(self.model),
            arch.render(arch.validate(copy.deepcopy(self.model))),
        )

    def test_native_pages(self):
        m = self.model
        xml = ET.fromstring(arch.render(m)["architecture.drawio"])
        self.assertEqual(
            [d.get("id") for d in xml],
            [v["id"] for v in m["views"]] + ["_inventory", "_connections"],
        )
        for page, view in zip(xml, m["views"]):
            cells = {c.get("id"): c for c in page.iter("mxCell")}
            self.assertIn("_how", cells)
            for i, e in enumerate(m["edges"], 1):
                k = e["id"]
                if k not in view["edges"]:
                    continue
                self.assertEqual(cells[k].get("source"), e["from"])
                self.assertEqual(cells[k].get("target"), e["to"])
                self.assertEqual(cells[k + ".badge"].get("parent"), k)
                self.assertEqual(cells[k + ".badge"].get("value"), str(i))
                self.assertEqual(
                    cells[k + ".badge"].find("mxGeometry").get("relative"), "1"
                )

    def test_icon_xml(self):
        for icon in arch.svgkit.icon_names():
            with self.subTest(icon=icon):
                xml = ET.fromstring(
                    base64.b64decode(icon_uri(icon).split(",")[1], validate=True)
                )
                self.assertTrue(xml.get("viewBox"))

    def test_escaped_content(self):
        text = '</script><script>throw 1</script> & "'
        self.model["title"] = text
        self.model["appName"] = text
        self.model["scenarios"][0]["question"] = text
        files = arch.render(self.model)
        for key in ["index.html", "artifact.html"]:
            self.assertNotIn(text, files[key])
        self.assertEqual(json.loads(files["model.json"])["title"], text)
        ET.fromstring(files["architecture.drawio"])

    def test_invalid_models(self):
        cases = [
            ("appName", ""),
            ("appName", 11),
            ("nodes", 0, "status", "observed"),
            ("nodes", 0, "icon", "invented"),
            ("edges", 0, "from", "nowhere"),
            ("edges", 0, "both", 1),
            ("views", 0, "highlight", ["missing"]),
            ("scenarios", 0, "runs", 0, "steps", 0, "t1", 9000),
            ("scenarios", 0, "runs", 0, "use", [[2, 10, 4], [1, 10, 5]]),
            ("scenarios", 0, "runs", 0, "refs", "bad"),
            ("costs", 0, "lines", 0, "rate", -1),
            ("costs", 0, "lines", 0, "per", 0),
            ("changes", "bad"),
            ("rules", [2]),
        ]
        for *keys, value in cases:
            with self.subTest(path=keys):
                m = copy.deepcopy(self.model)
                obj = m
                for key in keys[:-1]:
                    obj = obj[key]
                obj[keys[-1]] = value
                with self.assertRaises(ValueError):
                    arch.validate(m)

    def test_diff_and_drift(self):
        before = self.model
        after = copy.deepcopy(before)
        after["nodes"].reverse()
        self.assertEqual(evidence.diff(before, after), [])
        after["nodes"][-1]["size"] = "1 vCPU"
        self.assertEqual(evidence.diff(before, after)[0]["item"], "nodes.reader.size")
        before["environment"] = "test"
        before["nodes"][1]["expect"] = {"port": 8000, "max": 3, "cpu": 1}
        snap = {
            "environment": "test",
            "asOf": "2026-01-01",
            "resources": {"api": {"port": 8000, "max": 2}},
        }
        self.assertEqual(
            [c["status"] for c in evidence.verify(before, snap)["checks"]],
            ["match", "drift", "unknown"],
        )
        snap["environment"] = "other"
        with self.assertRaises(ValueError):
            evidence.verify(before, snap)

    def test_reject_duplicate_json_keys(self):
        with self.assertRaises(ValueError):
            arch.unique([("key", "first"), ("key", "second")])

    def test_stationary_view(self):
        m = self.model
        m.update(
            nodes=m["nodes"][:1],
            views=[{"id": "one", "name": "Browser", "grid": [["reader"]], "edges": []}],
            edges=[],
            scenarios=[],
            costs=[],
        )
        self.assertEqual(len(ET.fromstring(arch.render(m)["architecture.drawio"])), 2)
