"""The tabbed page kit (tabpage.py) and the svgkit-to-draw.io writer (svgdrawio.py), on the bundled example."""

import importlib.util
import os
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import svgkit
import svgdrawio
import tabpage as tp

ROOT = Path(__file__).resolve().parent.parent


def load_example():
    spec = importlib.util.spec_from_file_location("tabbed_example", ROOT / "examples" / "tabbed" / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ExampleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        cls.page, cls.book = load_example().build(str(cls.out), quiet=True)
        cls.html = (cls.out / "order-v1-v2.html").read_text(encoding="utf-8")
        cls.art = (cls.out / "artifact" / "index.html").read_text(encoding="utf-8")
        cls.xml = ET.parse(cls.out / "order-v1-v2.drawio").getroot()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_tabs_and_panels(self):
        tabs = re.findall(r'role="tab" id="tb-([^"]+)" aria-controls="tab-\1"', self.html)
        self.assertEqual(tabs, ["over", "flow", "cmp", "cost"])
        for k in tabs:
            self.assertIn(f'<section class="tabpanel" id="tab-{k}"', self.html)
        self.assertIn('<div id="tabtop"></div>', self.html)

    def test_ids_are_unique(self):
        ids = re.findall(r'\sid="([^"]+)"', self.html[self.html.index("<main>"):])
        self.assertEqual(len(ids), len(set(ids)), [i for i in ids if ids.count(i) > 1][:5])

    def test_sheets_follow_the_page(self):
        names = [d.get("id") for d in self.xml]
        self.assertEqual(names, ["over1", "conn1", "over2", "conn2", "flow2", "steps2", "side"])
        self.assertIn(f"{len(names)} sheets", self.html)
        self.assertEqual(self.page.n_sheets(), len(names))

    def test_arrows_attached_and_boxes_nested(self):
        sheet = self.xml.find("diagram[@id='over2']/mxGraphModel/root")
        cells = {c.get("id"): c for c in sheet.iter("mxCell")}
        edges = [c for c in cells.values() if c.get("edge") == "1" and not c.get("id").startswith("_key")]
        self.assertEqual(len(edges), 7)
        for e in edges:
            self.assertTrue(e.get("source") and e.get("target"), e.get("id"))
        api = next(c for c in cells.values() if c.get("value", "").startswith("<b>Order API"))
        zone = cells[api.get("parent")]
        self.assertEqual(zone.get("value"), "orders-aca")
        self.assertIn("container=1", zone.get("style"))

    def test_legend_names_the_table_sheet(self):
        sheet = self.xml.find("diagram[@id='over2']/mxGraphModel/root")
        num = sheet.find("mxCell[@id='_explainNum']")
        self.assertEqual(num.get("value"), "Numbered in the table on sheet 4")
        own = sheet.find("mxCell[@id='_explainedge-hot']")
        self.assertEqual(own.get("value"), "The order path")  # the drawing's own legend wins

    def test_steps_record_as_dashed_or_numbered_boxes(self):
        sheet = self.xml.find("diagram[@id='flow2']/mxGraphModel/root")
        values = [c.get("value", "") for c in sheet.iter("mxCell")]
        self.assertTrue(any(v.startswith("<b>1 · Place order") for v in values))
        nightly = next(c for c in sheet.iter("mxCell") if c.get("value", "").startswith("<b>Nightly job"))
        self.assertIn("dashed=1", nightly.get("style"))

    def test_zip_and_artifact_copy(self):
        with zipfile.ZipFile(self.out / "order-v1-v2-drawio.zip") as z:
            self.assertEqual(z.namelist(), ["order-v1-v2.drawio"])
        self.assertEqual((self.out / "artifact" / "order-v1-v2.drawio.xml").read_bytes(),
                         (self.out / "order-v1-v2.drawio").read_bytes())

    def test_artifact_page(self):
        self.assertTrue(self.art.startswith("<title>Order service: v1 and v2</title>"))
        self.assertNotIn("<html lang", self.art)
        self.assertNotIn("<!doctype", self.art)
        self.assertIn('<meta name="claude:search"', self.art)
        self.assertIn('<meta name="claude:viewport-fit-sides" content="cover">', self.art)
        self.assertIn('data-src="order-v1-v2.drawio.xml" data-file="order-v1-v2.drawio"', self.art)
        self.assertIn('window.claude.use("downloads")', self.art)

    def test_phone_labels(self):
        self.assertIn('<td data-l="v1">Copy files to the VM</td>', self.html)
        self.assertIn('<td data-l="v2" class="cur">In the request</td>', self.html)


class ExportTest(unittest.TestCase):
    """svgdrawio.export() and the svgdrawio.py command."""

    def drawing(self):
        d = svgkit.Diagram(400, 200, "Two boxes. A calls B.", sfx="x")
        d.zone(10, 10, 380, 180, "rg-demo")
        d.box(40, 60, 120, 60, "A", ["caller"])
        d.box(240, 60, 120, 60, "B", ["callee"])
        d.edge(160, 90, 240, 90, label="HTTPS", n=1)
        return d

    def test_export_one_call(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "demo.drawio"
            bk = svgdrawio.export([self.drawing(), ("Again, titled", self.drawing(), "<b>A</b> note")], str(out),
                                  model={"version": "1.0"}, zip_path=str(Path(t) / "demo-drawio.zip"), strict=True,
                                  tables=[("Connections", [("No.", 60), ("Connection", 300)], [("1", "A → B")])])
            root = ET.parse(out).getroot()
            self.assertEqual([d.get("name") for d in root], ["Two boxes", "Again, titled", "Connections"])
            self.assertEqual(len(bk), 3)
            stamp = root[0].find(".//mxCell[@id='_stamp']").get("value")
            self.assertTrue(stamp.startswith("demo   /   1.0   /   "))
            note = root[1].find(".//mxCell[@id='_note']").get("value")
            self.assertEqual(note, "A note")
            with zipfile.ZipFile(Path(t) / "demo-drawio.zip") as z:
                self.assertEqual(z.namelist(), ["demo.drawio"])

    def test_command_on_a_classic_page(self):
        with tempfile.TemporaryDirectory() as t:
            script = Path(t) / "page.py"
            script.write_text(
                "import sys\nsys.path.insert(0, %r)\n" % str(ROOT / "scripts")
                + "from svgkit import Diagram, page\n"
                "d = Diagram(400, 200, 'x', sfx='')\n"
                "d.box(40, 60, 120, 60, 'A')\nd.box(240, 60, 120, 60, 'B')\nd.edge(160, 90, 240, 90, label='calls')\n"
                "sections = [('The whole system', d.figure('A calls B.'))]\n"
                "if __name__ == '__main__':\n    from pathlib import Path\n"
                "    Path(sys.argv[1]).write_text(page('T', 'T', 'L', sections, [], 'f'))\n",
                encoding="utf-8")
            svgdrawio.main([str(script), "-o", str(Path(t) / "p.drawio"), "--zip", "--", str(Path(t) / "p.html")])
            root = ET.parse(Path(t) / "p.drawio").getroot()
            self.assertEqual(root[0].get("name"), "The whole system")
            self.assertEqual(root[0].find(".//mxCell[@id='_note']").get("value"), "A calls B.")
            self.assertTrue((Path(t) / "p.html").exists())
            self.assertTrue((Path(t) / "p-drawio.zip").exists())


class CollisionTest(unittest.TestCase):
    """svgkit.collisions(): the overlaps no width check sees."""

    def base(self):
        d = svgkit.Diagram(600, 300, "Collisions.", sfx="c")
        d.box(40, 40, 160, 60, "A")
        d.box(400, 40, 160, 60, "B")
        return d

    def test_clean_drawing_has_none(self):
        d = self.base()
        d.edge(200, 70, 400, 70, label="calls")
        d.label(300, 200, "a free note")
        self.assertEqual(svgkit.collisions(d), [])

    def test_dashed_arrow_through_a_free_label(self):
        d = self.base()
        d.label(300, 160, "by hand, outside the export")
        d.path("M120 100 V156 H480 V100", kind="edge-dash")
        self.assertTrue(any("by hand" in m and "sits on" in m for m in svgkit.collisions(d)))

    def test_arrow_through_a_box_and_label_on_a_box(self):
        d = self.base()
        d.box(260, 40, 80, 60, "C")
        d.edge(200, 70, 400, 70)
        d.label(230, 90, "starts inside A", anchor="end")
        msgs = svgkit.collisions(d)
        self.assertTrue(any("runs through box 'C'" in m for m in msgs))
        self.assertTrue(any("overlaps box 'A'" in m for m in msgs))

    def test_warned_once_when_drawn(self):
        d = self.base()
        d.label(120, 74, "on A")
        before = len(svgkit.WARNINGS)
        d.svg(), d.svg()
        self.assertEqual(len(svgkit.WARNINGS) - before, 1)


class PartsTest(unittest.TestCase):
    def test_resuffix_renames_markers(self):
        d = svgkit.Diagram(200, 100, "x", sfx="2")
        d.box(10, 10, 80, 40, "A")
        d.box(120, 10, 70, 40, "B")
        d.edge(90, 30, 120, 30)
        svg = tp.resuffix(d, "sec2").svg()
        self.assertIn('id="asec2"', svg)
        self.assertIn("url(#asec2)", svg)
        self.assertNotIn('id="a2"', svg)

    def test_duplicate_marker_ids_stop_the_build(self):
        page = tp.Page("T", "T", "L", "t")
        a, b = (svgkit.Diagram(100, 60, "x", sfx="s") for _ in range(2))
        for d in (a, b):
            d.box(0, 0, 40, 40, "A")
            d.box(60, 0, 40, 40, "B")
            d.edge(40, 20, 60, 20)
        page.tab("one", "One", page.fig("a", a, "A", "a") + page.fig("b", b, "B", "b"))
        with self.assertRaises(ValueError):
            page.render("f")

    def test_ops_are_recorded(self):
        d = svgkit.Diagram(400, 200, "x")
        d.chip_list(10, 10, 120, 70, "Tools", ["search", "read"])
        d.label(200, 100, "free text")
        d.step(10, 100, 200, 80, 3, "Check", ["the token"], kind="drop")
        kinds = [op[0] for op in d.ops]
        self.assertEqual(kinds, ["box", "text", "box"])
        self.assertEqual(d.ops[2][1][4], "3 · Check")
        self.assertTrue(d.ops[2][2]["dashed"])

    def test_strict_book_refuses_loose_arrows(self):
        d = svgkit.Diagram(300, 100, "x")
        d.box(10, 10, 80, 40, "A")
        d.edge(90, 30, 200, 30)
        with self.assertRaises(SystemExit):
            svgdrawio.Book({"title": "t", "version": "v", "date": "d"}).diagram("k", "K", d, "note")
        loose = svgdrawio.Book({"title": "t", "version": "v", "date": "d"}, strict=False).diagram("k", "K", d, "note")
        self.assertEqual(loose[3], 1)


if __name__ == "__main__":
    unittest.main()


class DesignTest(unittest.TestCase):
    """The drawing set look: rounded lines, numbers a page script can find, section and sheet numbers."""

    def test_corners_are_rounded_and_ops_stay_plain(self):
        self.assertEqual(svgkit.round_path("M10 10 H50 V90"), "M10 10 L41 10 Q50 10 50 19 L50 90")
        self.assertEqual(svgkit.round_path("M0 0 H4 V40"), "M0 0 L2 0 Q4 0 4 2 L4 40")      # a short leg: a smaller corner
        self.assertEqual(svgkit.round_path("M0 0 H40 H80"), "M0 0 L40 0 L80 0")             # no bend, no curve
        d = svgkit.Diagram(300, 200, "Bend.", sfx="rb")
        d.path("M10 10 H50 V90", n=2, n_at=(50, 50))
        self.assertIn(' Q50 10 50 19 ', d.svg())
        self.assertEqual([a[0] for name, a, _ in d.ops if name == "path"], ["M10 10 H50 V90"])

    def test_numbers_are_groups_a_script_can_find(self):
        d = svgkit.Diagram(600, 300, "Numbers.", sfx="nb")
        d.box(20, 40, 160, 60, "A")
        d.box(320, 40, 160, 60, "B", hot=True)
        d.edge(180, 70, 320, 70, kind="edge-hot", label="call", n=1)
        d.edge(400, 100, 400, 200, kind="edge-dash", n=2)
        d.step(20, 160, 220, 80, 3, "Third", ["a step"], hot=True)
        svg = d.svg()
        self.assertIn('<g class="e" data-n="1">', svg)
        self.assertIn('<g class="bdg" data-n="1"><circle class="badge hot"', svg)       # the badge takes its line's colour
        self.assertIn('<g class="bdg" data-n="2"><circle class="badge dash"', svg)
        self.assertIn('<g class="stp" data-n="3">', svg)
        self.assertIn('<g class="bdg s" data-n="3"><circle class="badge hot"', svg)     # a step's own number
        self.assertEqual(svg.count("<g "), svg.count("</g>"))

    def test_inner_zone_has_its_own_class(self):
        d = svgkit.Diagram(400, 300, "Zones.", sfx="zn")
        d.zone(10, 10, 380, 280, "rg-demo")
        d.zone(30, 50, 340, 220, "cae-demo", inner=True)
        self.assertIn('class="zone"', d.svg())
        self.assertIn('class="zone in"', d.svg())

    def test_sections_and_sheets_are_numbered(self):
        with tempfile.TemporaryDirectory() as t:
            load_example().build(t, quiet=True)
            html = (Path(t) / "order-v1-v2.html").read_text(encoding="utf-8")
        self.assertIn('<span class="secno">1.1</span>', html)
        self.assertIn('<span class="secno">2.1</span>', html)
        tags = re.findall(r'data-fig="([^"]+)">\s*<div class="ztools"><span class="zsheet"[^>]*>Sheet (\d+)</span>', html)
        self.assertTrue(tags)
        self.assertEqual([int(n) for _, n in tags], sorted(int(n) for _, n in tags))   # in page order
        self.assertNotIn("<!--sheet:", html)

    def test_numbered_tables_and_tags(self):
        t = tp.conn_table([("A → B", "HTTPS", "orders")], fig="over2")
        self.assertIn('<table class="conn" data-fig="over2">', t)
        self.assertIn('<tr data-n="1"><td><span class="tno">1</span></td>', t)
        self.assertIn('<table class="steps">', tp.steps_table([("Read", "reads", "worker")]))
        self.assertIn("pill good", tp.TAGS["better"])
        self.assertIn("pill gap", tp.TAGS["gap"])
        self.assertIn('<span class="was">1</span>', tp.kpis([("Deploys", "1", "12", "a week")]))

    def test_no_section_numbers_when_switched_off(self):
        page = tp.Page("T", "T", "l", slug="t", number_sections=False, download=False)
        page.tab("a", "A", '<h2 id="x">One</h2><p>p</p>')
        self.assertNotIn('class="secno"', page.render("f"))
        page = tp.Page("T", "T", "l", slug="t", download=False)
        page.tab("a", "A", '<h2 id="x">One</h2><h2 data-nonum>Aside</h2><h2 id="y">Two</h2>')
        body = page.render("f").split("</style>")[1]
        self.assertIn('<h2 id="y"><span class="secno">1.2</span>Two', body)
        self.assertIn("<h2 data-nonum>Aside", body)
