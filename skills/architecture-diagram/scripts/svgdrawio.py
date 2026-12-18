#!/usr/bin/env python3
"""svgdrawio: turn svgkit drawings into one editable draw.io file, with tables as sheets of their own.

svgkit.Diagram keeps every call in `d.ops` (zone, box, panel, chips, chip_list, edge, path, label, legend, and the
flow parts step, layer and drop). A Book replays those calls as draw.io cells, so the file shows the same boxes,
zones, arrows and numbers as the page, and stays editable:

  * every zone is a draw.io container and every box, panel and chip sits in the smallest zone or panel around it,
    so moving a zone moves what is inside;
  * every arrow is attached to the boxes it starts and ends on (exit and entry points kept), so moving a box drags
    its arrows; an arrow end that touches no box is reported, or refused when strict=True;
  * labels and number badges ride on their arrow; free text (Diagram.label) becomes a text cell;
  * each sheet gets the drafting header of drawio_export.sheet(): title, sheet number, a model stamp, an optional
    scope line (underlined, accent) and a note (the figure's caption), and a legend of the arrow kinds in use.

    import sys; sys.path.insert(0, "<skill>/scripts")
    from svgdrawio import Book
    book = Book({"title": "Order service", "version": "v2.3", "date": "18 Dec 2026"}, accent="blue",
                scope="Scope of this drawing: …")                 # scope is optional
    book.diagram("whole", "The whole system", d, note="…caption…", numbered=True,
                 numbered_text="Numbered in the table on sheet 2")
    book.table("conn", "What each connection carries", [("No.", 60), ("Connection", 330), ("How", 560), ("What", 660)],
               rows, note="Each number matches a numbered arrow on sheet 1.")
    book.write("order-service.drawio", zip_path="order-service-drawio.zip")

Per sheet, model=, scope= and words= override the book's defaults (a page can mix drawings from two sources).
tabpage.Page builds its Book from the page's figures and tables (page.write_drawio()).

One call, for any drawings:

    from svgdrawio import export
    export([("The whole system", d, "caption"), ("Inside the API", z2)], "out/system.drawio",
           model={"title": "Order service", "version": "v2.3"}, zip_path="out/system-drawio.zip",
           tables=[("What each connection carries", [("No.", 60), ("Connection", 330), ("What", 660)], rows)])

Or as a command on a build script you already have (a tabbed page, a classic svgkit.page() page, or drawings alone):

    python3 <skill>/scripts/svgdrawio.py path/to/build.py [-o out.drawio] [--zip] [--version 2.3] [--scope "…"] [-- script args]

Standard library only; Python 3.8+.
"""
import argparse
import datetime
import html as _html
import math
import os
import re
import runpy
import sys
import textwrap
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import svgkit  # noqa: E402
from drawio_export import INK, MUTED, icon_uri, label, sheet, vertex  # noqa: E402

STROKE, ZONE, ZONE_IN, LABEL = "#8A94A0", "#F7F8FA", "#EEF0F3", "#3D4652"
LEGEND = {"edge": "What moves, as labelled", "edge-hot": "The path the drawing is about",
          "edge-dash": "Not in use yet, or done by hand"}
BADGE = (f"ellipse;html=1;strokeColor=none;fillColor={INK};fontColor=#FFFFFF;fontStyle=1;fontSize=11;"
         "fontFamily=Helvetica;align=center;verticalAlign=middle;spacing=0;")
DEFAULT_ZONE_ICONS = {}


# ── what a drawing holds ───────────────────────────────────────────────
def _args(a, k, names, defaults):
    v = dict(zip(names, a))
    for n, d in zip(names, defaults):
        v.setdefault(n, k.get(n, d))
    return v


def elements(d):
    """Zones, nodes (boxes, panels, free text), chips and edges of one svgkit Diagram, in its own units."""
    zones, nodes, chips, edges = [], [], [], []
    for name, a, k in d.ops:
        if name == "zone":
            zones.append(_args(a, k, ["x", "y", "w", "h", "label", "note", "inner"], [None] * 5 + [None, False]))
        elif name in ("box", "panel"):
            if name == "panel":
                v = _args(a, k, ["x", "y", "w", "h", "title", "hot", "icon"], [None] * 5 + [False, None])
                v["subs"] = ()
            else:
                v = _args(a, k, ["x", "y", "w", "h", "title", "subs", "hot", "icon"], [None] * 5 + [(), False, None])
            v["panel"] = name == "panel"
            v["dashed"] = k.get("dashed", False)          # step(kind="drop"), layer(kind="drop"), drop()
            v["lines"] = k.get("lines", ())                # a layer's own text lines
            nodes.append(v)
        elif name == "text":
            v = _args(a, k, ["x", "y", "text", "anchor"], [None, None, None, "middle"])
            w = text_w(v["text"])
            x = v["x"] - (w / 2 if v["anchor"] == "middle" else w if v["anchor"] == "end" else 0)
            nodes.append(dict(x=x, y=v["y"] - 14, w=w, h=20, title=v["text"], subs=(), hot=False, icon=None,
                              panel=False, text=True))
        elif name == "chips":
            v = _args(a, k, ["x", "y", "w", "items", "cols", "h", "gap", "row_gap"], [None] * 4 + [None, None, 8, 6])
            items, cols = v["items"], v["cols"] or len(v["items"])
            cw = (v["w"] - v["gap"] * (cols - 1)) / cols
            h = v["h"] or (50 if any(isinstance(i, tuple) for i in items) else 30)
            for i, it in enumerate(items):
                r, c = divmod(i, cols)
                t, s = it if isinstance(it, tuple) else (it, None)
                chips.append(dict(x=v["x"] + c * (cw + v["gap"]), y=v["y"] + r * (h + v["row_gap"]), w=cw, h=h,
                                  title=t, sub=s))
        elif name == "edge":
            v = _args(a, k, ["x1", "y1", "x2", "y2", "kind", "both", "label", "label_at", "below", "below_at",
                             "n", "n_at"], [None] * 4 + ["edge", False] + [None] * 6)
            x1, y1, x2, y2 = v["x1"], v["y1"], v["x2"], v["y2"]
            mx, my, horiz = (x1 + x2) / 2, (y1 + y2) / 2, y1 == y2
            labels = []
            if v["label"]:
                if horiz:
                    labels.append((v["label"], v["label_at"] or (mx, y1 - 15), "middle"))
                else:
                    lx, ly = v["label_at"] or (x1 + (36 if v["n"] is not None else 12), my + 4)
                    labels.append((v["label"], (lx, ly), "end" if lx < x1 else "start"))
            if v["below"]:
                labels.append((v["below"], v["below_at"] or (mx, y1 + 28), "middle"))
            badge = (v["n_at"] or (mx, my)) if v["n"] is not None else None
            edges.append(dict(points=[(x1, y1), (x2, y2)], kind=v["kind"], both=v["both"], labels=labels,
                              n=v["n"], badge=badge))
        elif name == "path":
            v = _args(a, k, ["d", "kind", "both", "label", "label_at", "n", "n_at"],
                      [None, "edge", False, None, None, None, None])
            pts, cur = [], [0.0, 0.0]
            for op, num in re.findall(r"([MHV])\s*([-\d.]+(?:\s+[-\d.]+)?)", v["d"]):
                nums = [float(t) for t in num.split()]
                if op == "M":
                    cur = nums
                elif op == "H":
                    cur = [nums[0], cur[1]]
                else:
                    cur = [cur[0], nums[0]]
                pts.append(tuple(cur))
            labels = [(v["label"], v["label_at"], "middle")] if v["label"] else []
            edges.append(dict(points=pts, kind=v["kind"], both=v["both"], labels=labels, n=v["n"],
                              badge=v["n_at"] if v["n"] is not None else None))
    return zones, nodes, chips, edges


def own_legend(d):
    """The words of the drawing's own legend (Diagram.legend), by arrow kind."""
    for name, a, k in getattr(d, "ops", []):
        if name == "legend":
            rows = a[2] if len(a) > 2 else k.get("rows", ())
            return {kind: text for kind, text in rows}
    return {}


def box_legend(d):
    """The box kinds the drawing explains (Diagram.legend_boxes): [(kind, text), …]."""
    return [r for name, a, k in getattr(d, "ops", []) if name == "legend_boxes" for r in a[2]]


def has_numbers(d):
    """True when an arrow of the drawing carries a number badge."""
    return any(name == "edge" and (k.get("n") is not None or (len(a) > 10 and a[10] is not None))
               or name == "path" and (k.get("n") is not None or (len(a) > 5 and a[5] is not None))
               for name, a, k in getattr(d, "ops", []))


# ── geometry and text helpers ──────────────────────────────────────────
def inside(a, b, tol=0.5):
    return (b["x"] - tol <= a["x"] and b["y"] - tol <= a["y"] and a["x"] + a["w"] <= b["x"] + b["w"] + tol
            and a["y"] + a["h"] <= b["y"] + b["h"] + tol and a is not b)


def smallest(item, candidates):
    found = [c for c in candidates if inside(item, c)]
    return min(found, key=lambda c: c["w"] * c["h"]) if found else None


def on_border(p, r, tol=1.0):
    x, y = p
    on_v = (abs(x - r["x"]) <= tol or abs(x - r["x"] - r["w"]) <= tol) and r["y"] - tol <= y <= r["y"] + r["h"] + tol
    on_h = (abs(y - r["y"]) <= tol or abs(y - r["y"] - r["h"]) <= tol) and r["x"] - tol <= x <= r["x"] + r["w"] + tol
    return on_v or on_h


def along(points, q):
    """Where q sits along a polyline: (anchor -1..1, base point, offset from it)."""
    total, best = sum(math.dist(a, b) for a, b in zip(points, points[1:])), None
    run = 0.0
    for a, b in zip(points, points[1:]):
        seg = math.dist(a, b)
        t = 0 if not seg else max(0.0, min(1.0, ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / seg ** 2))
        p = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        dd = math.dist(p, q)
        if best is None or dd < best[0]:
            best = (dd, run + t * seg, p)
        run += seg
    _, pos, base = best
    return 2 * pos / total - 1, base, (q[0] - base[0], q[1] - base[1])


def text_w(s, size=12):
    return len(re.sub(r"&[#a-z0-9]+;", "x", re.sub(r"<[^>]+>", "", s))) * size * 0.56 + 10


def plain(s):
    """Text of an HTML fragment (tags dropped, entities decoded): for table cells and notes."""
    return _html.unescape(re.sub(r"<[^>]+>", "", s))


def wrap_lines(s, width_px, size=13):
    return "\n".join(textwrap.wrap(s, max(20, int(width_px / (size * 0.54)))))


def esc(s):
    return svgkit.esc(s)


def cell(r, key, value, style, parent, x=0, y=0, w=0, h=0, edge=False, source=None, target=None):
    attrs = {"id": key, "value": value, "style": style, "parent": parent}
    if edge:
        attrs.update(edge="1", **({"source": source} if source else {}), **({"target": target} if target else {}))
    else:
        attrs["vertex"] = "1"
    c = ET.SubElement(r, "mxCell", **attrs)
    if not edge:
        ET.SubElement(c, "mxGeometry", x=f"{x:.1f}", y=f"{y:.1f}", width=f"{w:.1f}", height=f"{h:.1f}",
                      **{"as": "geometry"})
    return c


def edge_style(kind, both, accent):
    s = ("html=1;rounded=0;endArrow=block;endFill=1;endSize=7;startSize=7;fontFamily=Helvetica;fontSize=12;"
         f"fontColor={LABEL};labelBackgroundColor=none;")
    s += "startArrow=block;startFill=1;" if both else "startArrow=none;"
    return s + {"edge": f"strokeColor={INK};strokeWidth=1.5;",
                "edge-hot": f"strokeColor={accent};strokeWidth=2.2;",
                "edge-dash": f"strokeColor={MUTED};strokeWidth=1.5;dashed=1;dashPattern=6 4;"}[kind]


# ── the file ───────────────────────────────────────────────────────────
class Book:
    """One draw.io file: add sheets in reading order with diagram() and table(), then write()."""

    def __init__(self, model, accent="blue", scope=None, legend=None, numbered_text="Numbered in the connection table",
                 zone_icons=None, strict=True, sx=1.5, sy=1.25, left=40):
        self.root = ET.Element("mxfile", host="app.diagrams.net", type="device")
        self.model, self.scope, self.strict = model, scope, strict
        self.accent = accent
        self.legend_words = dict(LEGEND, **(legend or {}))
        self.numbered_text = numbered_text
        self.zone_icons = zone_icons or DEFAULT_ZONE_ICONS
        self.sx, self.sy, self.left = sx, sy, left
        self.report = []

    def __len__(self):
        return len(self.root)

    # sheet furniture
    def _colours(self, accent):
        a = accent or self.accent
        return svgkit.ACCENTS[a][:2] if a in svgkit.ACCENTS else (a, "#FFFFFF")

    def _scope_line(self, r, width, scope, accent, tint, y=88):
        if not scope:
            return y
        vertex(r, "_scope", 22, y, width - 44, 30, f"<u>{_html.escape(scope, quote=False)}</u>",
               f"text;html=1;fillColor={tint};strokeColor={accent};align=left;verticalAlign=middle;spacingLeft=12;"
               f"fontFamily=Helvetica;fontSize=15;fontStyle=5;fontColor={accent};")
        return y + 30

    def _legend(self, r, kinds, numbered, y, words, numbered_text, accent, boxes=(), tint="#FFFFFF"):
        label(r, "_how", 22, y, 150, 28, "How to read this", 14, INK, True)
        x = 185
        for kind in ("edge", "edge-hot", "edge-dash"):
            if kind not in kinds:
                continue
            c = ET.SubElement(r, "mxCell", id="_key" + kind, edge="1", parent="1",
                              style=edge_style(kind, False, accent) + "edgeStyle=none;")
            g = ET.SubElement(c, "mxGeometry", relative="1", **{"as": "geometry"})
            for tag, px in [("sourcePoint", x), ("targetPoint", x + 42)]:
                ET.SubElement(g, "mxPoint", x=str(px), y=str(y + 14), **{"as": tag})
            text = (words or {}).get(kind, self.legend_words[kind])
            label(r, "_explain" + kind, x + 48, y, text_w(text, 13) + 10, 28, text, 13, INK)
            x += 48 + text_w(text, 13) + 40
        for i, (kind, text) in enumerate(boxes):
            style = {"hot": f"fillColor={tint};strokeColor={accent};strokeWidth=2;",
                     "drop": f"fillColor=none;strokeColor={STROKE};dashed=1;dashPattern=6 4;",
                     "box": f"fillColor=#FFFFFF;strokeColor={STROKE};"}.get(kind, f"fillColor=#FFFFFF;strokeColor={STROKE};")
            vertex(r, f"_keyBox{i}", x, y + 5, 42, 18, "", "rounded=0;" + style)
            label(r, f"_explainBox{i}", x + 48, y, text_w(text, 13) + 10, 28, text, 13, INK)
            x += 48 + text_w(text, 13) + 40
        if numbered:
            vertex(r, "_keyNum", x, y + 3, 22, 22, "1", BADGE)
            label(r, "_explainNum", x + 28, y, 330, 28, numbered_text, 13, INK)

    # one drawing
    def diagram(self, key, name, d, note, numbered=None, words=None, numbered_text=None, model=None, scope=None,
                accent=None):
        """A sheet for one svgkit Diagram. note: the figure's caption as plain text (see plain()).
        numbered: draw the number key in the legend (default: when an arrow carries a number).
        words: legend words by arrow kind; the drawing's own legend wins, then these, then the book's."""
        d = getattr(d, "d", d)                       # a wrapped drawing (tabpage.resuffix) keeps the original in .d
        accent_c, tint = self._colours(accent)
        model = model or self.model
        scope = self.scope if scope is None else scope
        numbered = has_numbers(d) if numbered is None else numbered
        words = own_legend(d) or words
        numbered_text = numbered_text or self.numbered_text
        SX, SY, LEFT = self.sx, self.sy, self.left
        zones, nodes, chips, edges = elements(d)
        ids, used = {}, set()

        def S(x, y, top):
            return LEFT + x * SX, top + y * SY

        def new_id(text):
            base = key + "." + (re.sub(r"[^a-z0-9]+", "-", plain(text).lower()).strip("-") or "x")
            k, i = base, 2
            while k in used:
                k, i = f"{base}-{i}", i + 1
            used.add(k)
            return k

        right = max(e["x"] + e["w"] for e in zones + nodes)
        bottom = max(e["y"] + e["h"] for e in zones + nodes)
        width = int(LEFT * 2 + right * SX)
        note_txt = wrap_lines(note, width - 60)
        note_h = 20 * (note_txt.count("\n") + 1) + 8
        top_note = 128 if scope else 98
        legend_y = top_note + note_h + 8
        top = legend_y + 28 + 30
        height = int(top + bottom * SY + 40)
        r = sheet(self.root, key, name, model, width, height, accent_c)
        self._scope_line(r, width, scope, accent_c, tint)
        label(r, "_note", 22, top_note, width - 44, note_h, note_txt, 13, MUTED)
        self._legend(r, {e["kind"] for e in edges}, numbered, legend_y, words, numbered_text, accent_c, box_legend(d), tint)

        def absrect(e):
            x, y = S(e["x"], e["y"], top)
            return x, y, e["w"] * SX, e["h"] * SY

        def place(e, parent):
            x, y, w, h = absrect(e)
            if parent is None:
                return "1", x, y, w, h
            px, py, _, _ = absrect(parent)
            return ids[id(parent)], x - px, y - py, w, h

        for z in sorted(zones, key=lambda z: -z["w"] * z["h"]):       # zones, outermost first
            k = ids[id(z)] = new_id(z["label"])
            p, x, y, w, h = place(z, smallest(z, zones))
            icon = self.zone_icons.get(z["label"])
            style = (f"rounded=0;html=1;dashed=1;dashPattern=8 4;fillColor={ZONE_IN if z['inner'] else ZONE};"
                     f"strokeColor={STROKE};container=1;collapsible=0;recursiveResize=0;align=left;verticalAlign=top;"
                     f"fontFamily=Helvetica;fontSize=14;fontStyle=1;fontColor={INK};spacingTop=4;")
            if icon:
                style = (f"shape=label;image={icon_uri(icon)};imageWidth=20;imageHeight=20;imageAlign=left;"
                         f"imageVerticalAlign=top;spacing=3;spacingLeft=31;" + style)
            else:
                style += "spacingLeft=12;"
            cell(r, k, esc(z["label"]), style, p, x, y, w, h)
            if z["note"]:
                cell(r, k + ".note", esc(z["note"]),
                     f"text;html=1;align=right;verticalAlign=middle;fillColor=none;strokeColor=none;spacingRight=12;"
                     f"fontFamily=Helvetica;fontSize=12;fontColor={MUTED};", k, w - 340, 2, 340, 26)

        for n in nodes:                                                  # boxes, panels, free text
            k = ids[id(n)] = new_id(n["title"])
            p, x, y, w, h = place(n, smallest(n, zones))
            if n.get("text"):
                cell(r, k, esc(n["title"]), f"text;html=1;fillColor=none;strokeColor=none;align=left;verticalAlign=middle;"
                     f"spacing=0;fontFamily=Helvetica;fontSize=12;fontColor={LABEL};", p, x, y, w, h)
                continue
            colours = (f"fillColor={tint};strokeColor={accent_c};strokeWidth=2;" if n["hot"]
                       else f"fillColor=#FFFFFF;strokeColor={STROKE};strokeWidth=1;")
            if n.get("dashed"):
                colours += f"dashed=1;dashPattern=6 4;fontColor={MUTED};"
            if n["panel"]:
                style = (f"rounded=0;html=1;container=1;collapsible=0;recursiveResize=0;align=left;verticalAlign=top;"
                         f"spacingLeft=12;spacingTop=6;fontFamily=Helvetica;fontSize=14;fontStyle=1;fontColor={INK};"
                         + colours)
                value = esc(n["title"])
                if n.get("lines"):
                    value = f"<b>{value}</b>" + "".join(f'<br><span style="font-size:12px;font-weight:normal;color:{MUTED}">'
                                                        f"{esc(t)}</span>" for t in n["lines"])
                cell(r, k, value, style, p, x, y, w, h)
                continue
            value = f"<b>{esc(n['title'])}</b>" + "".join(
                f'<br><span style="font-size:12px;color:{MUTED}">{esc(s)}</span>' for s in n["subs"])
            style = ("rounded=0;html=1;whiteSpace=wrap;align=left;verticalAlign=top;spacingTop=4;spacingRight=6;"
                     f"fontFamily=Helvetica;fontSize=14;fontColor={INK};" + colours)
            if n["icon"]:
                style = (f"shape=label;image={icon_uri(n['icon'])};imageWidth=30;imageHeight=30;imageAlign=left;"
                         "imageVerticalAlign=top;spacing=6;spacingLeft=40;" + style)
            else:
                style += "spacingLeft=12;"
            cell(r, k, value, style, p, x, y, w, h)

        for c in chips:                                                  # chips, inside their panel or zone
            k = new_id(c["title"])
            p, x, y, w, h = place(c, smallest(c, [n for n in nodes if n["panel"]]) or smallest(c, zones))
            value = f"<b>{esc(c['title'])}</b>" + (
                f'<br><span style="font-size:11px;color:{MUTED}">{esc(c["sub"])}</span>' if c["sub"] else "")
            cell(r, k, value, "rounded=1;arcSize=10;html=1;whiteSpace=wrap;fillColor=#FFFFFF;strokeColor=#C3CAD2;"
                 f"align=center;verticalAlign=middle;fontFamily=Helvetica;fontSize=12;fontColor={INK};", p, x, y, w, h)

        plain_nodes = [n for n in nodes if not n.get("text")]            # arrows, attached to their boxes
        loose = 0
        for i, e in enumerate(edges, 1):
            ends = []
            for pt in (e["points"][0], e["points"][-1]):
                hit = [n for n in plain_nodes if on_border(pt, n)]
                if not hit:
                    if self.strict:
                        raise SystemExit(f"{name}: no box at {pt} for edge {e['labels'] or e['n']}")
                    ends.append((None, pt))
                    loose += 1
                    continue
                n = min(hit, key=lambda n: n["w"] * n["h"])
                ends.append((n, ((pt[0] - n["x"]) / n["w"], (pt[1] - n["y"]) / n["h"])))
            (src, (ex, ey)), (dst, (nx, ny)) = ends
            k = f"{key}.e{e['n']}" if e["n"] is not None else f"{key}.l{i}"
            style = edge_style(e["kind"], e["both"], accent_c) + "edgeStyle=orthogonalEdgeStyle;"
            if src is not None:
                style += f"exitX={ex:.4f};exitY={ey:.4f};exitDx=0;exitDy=0;exitPerimeter=0;"
            if dst is not None:
                style += f"entryX={nx:.4f};entryY={ny:.4f};entryDx=0;entryDy=0;entryPerimeter=0;"
            pts = [S(x, y, top) for x, y in e["points"]]
            main = e["labels"][0] if e["labels"] else None
            c = cell(r, k, esc(main[0]) if main else "", style, "1", edge=True,
                     source=ids[id(src)] if src is not None else None, target=ids[id(dst)] if dst is not None else None)
            geo = ET.SubElement(c, "mxGeometry", relative="1", **{"as": "geometry"})
            for end, tag, pt in ((src, "sourcePoint", pts[0]), (dst, "targetPoint", pts[-1])):
                if end is None:
                    ET.SubElement(geo, "mxPoint", x=f"{pt[0]:.1f}", y=f"{pt[1]:.1f}", **{"as": tag})
            if len(pts) > 2:
                arr = ET.SubElement(geo, "Array", **{"as": "points"})
                for px, py in pts[1:-1]:
                    ET.SubElement(arr, "mxPoint", x=f"{px:.1f}", y=f"{py:.1f}")

            def centre(text, at, anchor):
                x, y = S(at[0], at[1] - 4, top)
                w = text_w(text)
                return (x + w / 2 if anchor == "start" else x - w / 2 if anchor == "end" else x), y, w

            if main:
                cx, cy, _ = centre(*main)
                a, _, (dx, dy) = along(pts, (cx, cy))
                geo.set("x", f"{a:.4f}")
                ET.SubElement(geo, "mxPoint", x=f"{dx:.1f}", y=f"{dy:.1f}", **{"as": "offset"})
            extras = [(t, at, an, False) for t, at, an in e["labels"][1:]]
            if e["n"] is not None:
                extras.append((str(e["n"]), e["badge"], "middle", True))
            for j, (text, at, anchor, is_badge) in enumerate(extras):
                if is_badge:
                    cx, cy = S(at[0], at[1], top)
                    w = h = 22
                    st = BADGE
                else:
                    cx, cy, w = centre(text, at, anchor)
                    h = 20
                    st = (f"text;html=1;fillColor=none;strokeColor=none;align=center;verticalAlign=middle;spacing=0;"
                          f"fontFamily=Helvetica;fontSize=12;fontColor={LABEL};")
                a, _, (dx, dy) = along(pts, (cx, cy))
                child = ET.SubElement(r, "mxCell", id=f"{k}.{'n' if is_badge else 'b'}{j}", value=esc(text), style=st,
                                      vertex="1", connectable="0", parent=k)
                g = ET.SubElement(child, "mxGeometry", x=f"{a:.4f}", y="0", width=str(round(w, 1)), height=str(h),
                                  relative="1", **{"as": "geometry"})
                ET.SubElement(g, "mxPoint", x=f"{dx - w / 2:.1f}", y=f"{dy - h / 2:.1f}", **{"as": "offset"})
        self.report.append((key, len(nodes), len(chips), len(edges), loose))
        return len(nodes), len(chips), len(edges), loose

    # one table
    def table(self, key, name, columns, rows, note=None, key_cols=2, model=None, scope=None, accent=None):
        """A sheet holding a table. columns: (head, width) pairs; rows: lists of plain text (\\n breaks lines; see plain()).
        The first key_cols columns are bold ink, the rest muted, as on the page."""
        accent_c, tint = self._colours(accent)
        model = model or self.model
        scope = self.scope if scope is None else scope
        width = sum(w for _, w in columns) + 64

        def wrapped(value, w):
            limit = max(6, int((w - 30) / 6.7))
            return "\n".join(item for line in value.split("\n")
                             for item in (textwrap.wrap(line, limit, break_on_hyphens=False) or [""]))

        rows = [[wrapped(str(v), w) for v, (_, w) in zip(row, columns)] for row in rows]
        heights = [max(44, 18 * max(v.count("\n") + 1 for v in row) + 20) for row in rows]
        note_txt = wrap_lines(note, width - 60) if note else ""
        note_h = 20 * (note_txt.count("\n") + 1) + 8 if note else 0
        note_y = 126 if scope else 96
        y0 = note_y + 6 + note_h
        r = sheet(self.root, key, name, model, width, y0 + 42 + sum(heights) + 40, accent_c)
        self._scope_line(r, width, scope, accent_c, tint)
        if note:
            label(r, "_note", 22, note_y, width - 44, note_h, note_txt, 13, MUTED)
        y = y0
        for i, (row, h) in enumerate(zip([[c for c, _ in columns]] + rows, [42] + heights)):
            x = 32
            for j, (value, (_, w)) in enumerate(zip(row, columns)):
                label(r, f"_r{i}c{j}", x, y, w, h - 1, value, 13, "#FFFFFF" if i == 0 else INK if j < key_cols else MUTED,
                      not i or j < key_cols, fill=accent_c if not i else "#F5F6F8" if i % 2 else "#FBFBFC")
                x += w
            y += h
        self.report.append((key, len(rows), 0, 0, 0))

    # output
    def xml(self):
        if hasattr(ET, "indent"):
            ET.indent(self.root)
        return ET.tostring(self.root, encoding="unicode")

    def write(self, path, zip_path=None, zip_name=None, copies=()):
        """Write the .drawio file; zip_path also writes a zip holding it (zip_name inside, default the file name),
        copies: more paths that get the same bytes (e.g. the .xml an artifact serves)."""
        if hasattr(ET, "indent"):
            ET.indent(self.root)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        ET.ElementTree(self.root).write(path, encoding="utf-8", xml_declaration=False)
        self._path = path
        if zip_path:
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as f:
                f.write(path, zip_name or os.path.basename(path))
        with open(path, "rb") as f:
            data = f.read()
        for c in copies:
            os.makedirs(os.path.dirname(os.path.abspath(c)), exist_ok=True)
            with open(c, "wb") as f:
                f.write(data)
        return len(self.root)

    def summary(self):
        lines = []
        for k, a, b, c, loose in self.report:
            lines.append(f"  {k}: {a} boxes/rows, {b} chips, {c} arrows" + (f", {loose} arrow ends not on a box" if loose else ""))
        return "\n".join(lines)


# ── one call, and a command ────────────────────────────────────────────
def today():
    d = datetime.date.today()
    return f"{d.day} {d:%b %Y}"


def _first_sentence(text, limit=70):
    t = plain(text or "").strip().split(". ")[0].rstrip(".")
    return t if len(t) <= limit else t[:limit - 1].rsplit(" ", 1)[0] + "…"


def _drawable(d):
    d = getattr(d, "d", d)
    return any(op[0] in ("zone", "box", "panel", "text") for op in getattr(d, "ops", []))


def export(drawings, path, model=None, scope=None, zip_path=None, copies=(), tables=(), strict=False, legend=None,
           zone_icons=None, accent="blue", quiet=True):
    """Write svgkit drawings to one editable .drawio file in one call, and return the Book.

    drawings: Diagram objects, or tuples (title, d), (title, d, note) or (key, title, d, note), in sheet order; a
    drawing with no title is named after the first sentence of its aria text. tables: (title, columns, rows) or
    (title, columns, rows, note) sheets after the drawings, columns as [(head, width)], cells as text or HTML.
    model: the title block {"title", "version", "date"}; missing parts default to the file name, "" and today.
    zip_path: also write a zip holding the file; copies: more paths with the same bytes (an artifact's .xml)."""
    model = dict({"title": os.path.splitext(os.path.basename(path))[0], "version": "", "date": today()}, **(model or {}))
    bk = Book(model, accent=accent, scope=scope, legend=legend, zone_icons=zone_icons, strict=strict)
    used = set()
    for i, item in enumerate(drawings, 1):
        item = item if isinstance(item, tuple) else (None, item)
        key, title, d, note = ((None,) + item + (None,))[:4] if len(item) == 2 else \
            ((None,) + item)[:4] if len(item) == 3 else item
        if not _drawable(d):
            continue
        d0 = getattr(d, "d", d)
        title = title or _first_sentence(d0.aria) or f"Drawing {i}"
        slug = re.sub(r"[^a-z0-9]+", "-", plain(title).lower()).strip("-")
        base = key or (slug if len(slug) <= 28 else slug[:28].rsplit("-", 1)[0]) or f"d{i}"
        key, n = base, 2
        while key in used:
            key, n = f"{base}-{n}", n + 1
        used.add(key)
        bk.diagram(key, plain(title), d, plain(note) if note else plain(d0.aria or ""))
    for j, t in enumerate(tables, 1):
        title, columns, rows, note = (tuple(t) + (None,))[:4]
        bk.table(f"table-{j}", plain(title), columns, [[plain(str(c)) for c in r] for r in rows],
                 note=plain(note) if note else None)
    n = bk.write(path, zip_path=zip_path, copies=copies)
    if not quiet:
        print(f"wrote {path} ({n} sheet{'s' * (n != 1)})" + (f" and {zip_path}" if zip_path else ""))
        print(bk.summary())
    return bk


def run_build(script, main=True, args=()):
    """Run an svgkit build script and return (its globals, the Diagrams it made, the tabpage Pages it made), in the
    order they were made. main=True runs it as __main__ (it writes its own files as usual); False only loads it.
    args: the script's own command-line arguments (sys.argv[1:] while it runs)."""
    made, pages = [], []
    patched = [(svgkit.Diagram, svgkit.Diagram.__init__, made)]
    try:
        import tabpage
        patched.append((tabpage.Page, tabpage.Page.__init__, pages))
    except ImportError:
        pass

    def hook(orig, into):
        def init(self, *a, **k):
            orig(self, *a, **k)
            into.append(self)
        return init

    for cls, orig, into in patched:
        cls.__init__ = hook(orig, into)
    here = os.path.dirname(os.path.abspath(script))
    sys.path.insert(0, here)
    argv, sys.argv = sys.argv, [script] + list(args)
    try:
        ns = runpy.run_path(script, run_name="__main__" if main else "svgdrawio_run")
    finally:
        sys.argv = argv
        for cls, orig, _ in patched:
            cls.__init__ = orig
        if sys.path and sys.path[0] == here:
            sys.path.pop(0)
    return ns, made, pages


def from_build(script, out=None, model=None, scope=None, zip_path=None, strict=False, main=True, accent=None,
               quiet=False, args=()):
    """The draw.io file of a build script: a tabpage Page's own book (page order, its tables) when the script makes
    one; otherwise every Diagram it made, titled by the svgkit.page() section whose HTML holds it (h2 and caption),
    or by its aria text. Returns the Book."""
    ns, made, pages = run_build(script, main=main, args=args)
    stem = os.path.splitext(os.path.basename(script))[0]
    if stem in ("build", "main", "make", "page", "draw"):       # name the file after the project folder instead
        stem = os.path.basename(os.path.dirname(os.path.abspath(script))) or stem
    titled = next((plain(m.group(1)) for v in ns.values() if isinstance(v, str)
                   for m in [re.search(r"<title>(.*?)</title>", v, re.S)] if m), None)
    page = next((p for p in reversed(pages) if p.figs), None)
    if page is not None:
        opts = dict(getattr(page, "book_opts", None) or {})     # what the page's own build used, if it wrote one
        model = dict(opts.pop("model", None) or {"title": page.title, "version": "", "date": today()}, **(model or {}))
        if scope is not None:
            opts["scope"] = scope
        opts["strict"] = opts.get("strict", False) or strict
        if accent:
            opts["accent"] = accent
        out = out or os.path.join(os.path.dirname(os.path.abspath(script)), f"{page.slug}.drawio")
        bk = page.book(model, **opts)
        n = bk.write(out, zip_path=zip_path)
        if not quiet:
            print(f"wrote {out} ({n} sheets, from the page's {len(page.figs)} figures and {len(page.tables)} tables)"
                  + (f" and {zip_path}" if zip_path else ""))
            print(bk.summary())
        return bk
    sections = ns.get("sections") if isinstance(ns.get("sections"), (list, tuple)) else []
    items = []
    for d in made:
        if not _drawable(d):
            continue
        svg, title, note = d.svg(), None, None
        for sec in sections:
            if isinstance(sec, tuple) and len(sec) == 2 and svg in str(sec[1]):
                title = sec[0]
                cap = re.search(r"<figcaption>(.*?)</figcaption>", sec[1], re.S)
                lead = re.match(r"\s*<p>(.*?)</p>", sec[1], re.S)
                note = " ".join(x.group(1) for x in (lead, cap) if x) or None
                break
        items.append((title, d, note))
    if not items:
        raise SystemExit(f"{script}: made no svgkit drawing (does it only draw under a function it never calls?)")
    out = out or os.path.join(os.path.dirname(os.path.abspath(script)), f"{stem}.drawio")
    return export(items, out, model=dict({"title": titled or stem}, **(model or {})), scope=scope, zip_path=zip_path,
                  strict=strict, accent=accent or "blue", quiet=quiet)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    script_args = argv[argv.index("--") + 1:] if "--" in argv else []
    argv = argv[:argv.index("--")] if "--" in argv else argv
    ap = argparse.ArgumentParser(description="Write every svgkit drawing of a build script to one editable draw.io file.",
                                 epilog="Arguments after -- go to the build script itself.")
    ap.add_argument("script", help="the build script (it is run as usual, so it also writes its own page)")
    ap.add_argument("-o", "--out", help="the .drawio file (default: next to the script, named after the page or the script)")
    ap.add_argument("--zip", action="store_true", help="also write <out>-drawio.zip holding the file")
    ap.add_argument("--title", help="title block: title (default: the page's title or the script's name)")
    ap.add_argument("--version", default=None, help="title block: version, build or commit")
    ap.add_argument("--date", default=None, help="title block: date (default: today)")
    ap.add_argument("--scope", default=None, help="an underlined scope line on every sheet")
    ap.add_argument("--accent", default=None, help="accent preset for highlighted boxes and arrows (default: the page's, or blue)")
    ap.add_argument("--strict", action="store_true", help="refuse an arrow whose end touches no box")
    ap.add_argument("--import-only", action="store_true", help="load the script without running its __main__ block")
    a = ap.parse_args(argv)
    model = {k: v for k, v in (("title", a.title), ("version", a.version), ("date", a.date)) if v is not None}
    out = a.out
    zip_path = None
    if a.zip:
        base = os.path.splitext(out)[0] if out else None
        zip_path = (base + "-drawio.zip") if base else None
    bk = from_build(a.script, out=out, model=model, scope=a.scope, zip_path=zip_path, strict=a.strict,
                    main=not a.import_only, accent=a.accent, args=script_args)
    if a.zip and zip_path is None:  # the default name is known only after the build
        last = bk._path
        zp = os.path.splitext(last)[0] + "-drawio.zip"
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as f:
            f.write(last, os.path.basename(last))
        print(f"wrote {zp}")


if __name__ == "__main__":
    main()
