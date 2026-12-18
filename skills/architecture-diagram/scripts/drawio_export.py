"""Native mxGraph sheets for the reviewed model, with editable containment and ports."""

import base64
import math
import re
import textwrap
import xml.etree.ElementTree as ET
from functools import lru_cache
try:
    from itertools import pairwise
except ImportError:  # Python < 3.10
    def pairwise(it):
        a = list(it)
        return zip(a, a[1:])

import svgkit
from graph import result_rows

W, H = 300, 154
INK = "#1C2024"
MUTED = "#5B6470"
LINE = "#AEB6C0"
SOFT = "#F5F6F8"


@lru_cache(maxsize=128)
def icon_uri(key):
    sprite = svgkit.sprite({key})
    defs = re.search(r"<defs>.*?</defs>", sprite, re.DOTALL)[0]
    view, body = re.search(
        r'<symbol [^>]*viewBox="([^"]+)">(.*?)</symbol>', sprite, re.DOTALL
    ).groups()
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="{view}" width="64" height="64" color="{INK}">{defs}{body}</svg>'
    ET.fromstring(svg)
    # draw.io adds ;base64 at load. Literal semicolons split mxStyle properties.
    return "data:image/svg+xml," + base64.b64encode(svg.encode()).decode()


def vertex(root, key, x, y, w, h, text, style, parent="1"):
    c = ET.SubElement(
        root,
        "mxCell",
        id=key,
        vertex="1",
        parent=parent,
        value=text,
        style="html=0;whiteSpace=wrap;" + style,
    )
    ET.SubElement(
        c,
        "mxGeometry",
        x=str(x),
        y=str(y),
        width=str(w),
        height=str(h),
        **{"as": "geometry"},
    )
    return c


def label(
    root,
    key,
    x,
    y,
    w,
    h,
    text,
    size=14,
    color=MUTED,
    bold=False,
    parent="1",
    fill="none",
):
    return vertex(
        root,
        key,
        x,
        y,
        w,
        h,
        text,
        f"text;fillColor={fill};strokeColor=none;align=left;verticalAlign=middle;spacingLeft=9;fontFamily=Helvetica;fontSize={size};fontStyle={int(bold)};fontColor={color};",
        parent,
    )


def sheet(root, key, name, model, width, height, accent):
    page = ET.SubElement(root, "diagram", id=key, name=name)
    graph = ET.SubElement(
        page,
        "mxGraphModel",
        grid="1",
        gridSize="10",
        page="1",
        pageWidth=str(width),
        pageHeight=str(height),
        background="#FFFFFF",
    )
    r = ET.SubElement(graph, "root")
    ET.SubElement(r, "mxCell", id="0")
    ET.SubElement(r, "mxCell", id="1", parent="0")
    # Technical drawing sheet: document block, scene number, scope and revision.
    vertex(
        r, "_header", 22, 16, width - 44, 62, "", "fillColor=#152E49;strokeColor=none;"
    )
    label(r, "_title", 32, 17, width - 230, 34, name, 21, "#FFFFFF", True)
    label(
        r,
        "_sheet",
        width - 166,
        25,
        133,
        40,
        f"SHEET   {len(root):02d}",
        15,
        "#FFFFFF",
        True,
    )
    vertex(r, "_bar", 22, 16, 6, 62, "", f"fillColor={accent};strokeColor=none;")
    label(
        r,
        "_stamp",
        32,
        48,
        width - 225,
        26,
        "   /   ".join([model["title"], model["version"], model["date"]]),
        13,
        "#DAE7F6",
        False,
    )
    return r


def register(root, model, accent, key, title, columns, rows, drawing=None):
    width = sum(w for _, w in columns) + 64
    # html=0 keeps labels editable. Plain mxGraph does not soft-wrap SVG
    # text consistently, so break lines explicitly and size each row to fit.
    def wrapped(value, w):
        limit = max(6, int((w - 34) / 8.6))
        return "\n".join(
            item
            for line in value.split("\n")
            for item in (textwrap.wrap(line, limit, break_on_hyphens=False) or [""])
        )

    rows = [
        [wrapped(value, w) for value, (_, w) in zip(row, columns)]
        for row in rows
    ]
    heights = [
        max(52, 19 * max(value.count("\n") + 1 for value in row) + 22)
        for row in rows
    ]
    offset = 0
    if drawing:
        note_height = 22 * len(textwrap.wrap(drawing["note"], 140)) + 10
        offset = drawing["height"] + note_height + 20
    r = sheet(root, key, title, model, width, sum(heights) + 182 + offset, accent)
    if drawing:
        label(r, "_note", 22, 80, width - 44, note_height, drawing["note"], 14)
        engineering_diagram(
            r,
            drawing,
            accent,
            svgkit.ACCENTS[model.get("accent", "blue")][1],
            (width - 1200) // 2,
            94 + note_height,
        )
    y = 104 + offset
    for i, (row, h) in enumerate(zip([[k for k, _ in columns]] + rows, [42] + heights)):
        x = 32
        for j, (value, (_, w)) in enumerate(zip(row, columns)):
            label(
                r,
                f"_r{i}c{j}",
                x,
                y,
                w,
                h - 1,
                value,
                14,
                "#FFFFFF" if i == 0 else INK if not j else MUTED,
                not i or not j,
                fill=accent if not i else SOFT if i % 2 else "#F8FAFD",
            )
            x += w
        y += h


def attached(r, key, parent, anchor, x, y, w, h, text, style):
    c = vertex(
        r,
        key,
        anchor,
        0,
        w,
        h,
        text,
        "align=center;verticalAlign=middle;spacing=0;fontFamily=Helvetica;fontSize=12;"
        + style,
        parent,
    )
    geo = c.find("mxGeometry")
    geo.set("relative", "1")
    ET.SubElement(
        geo, "mxPoint", x=str(x - w // 2), y=str(y - h // 2), **{"as": "offset"}
    )


BADGE = f"shape=ellipse;strokeColor=none;fillColor={INK};fontColor=#FFFFFF;fontStyle=1;"


def legend(r, geo, colors):
    if not geo["legends"]:
        return
    label(r, "_how", 22, 119, 150, 28, "How to read this", 14, INK, True)
    for i, (kind, caption) in enumerate(geo["legends"]):
        x = 185 + 192 * i
        if kind == "number":
            vertex(r, "_keyNum", x + 10, 121, 24, 24, "1", BADGE + "fontSize=12;")
        else:
            stroke = colors[kind]
            style = f"strokeWidth={2 if kind == 'hot' else 1.5};strokeColor={stroke};endArrow=block;endSize=6;dashed={int(kind == 'dash')};"
            c = ET.SubElement(
                r, "mxCell", id="_key" + kind, edge="1", parent="1", style=style
            )
            g = ET.SubElement(c, "mxGeometry", relative="1", **{"as": "geometry"})
            for tag, px in [("sourcePoint", x), ("targetPoint", x + 42)]:
                ET.SubElement(g, "mxPoint", x=str(px), y="133", **{"as": tag})
        label(r, "_explain" + kind, x + 39, 119, 150, 28, caption, 13, INK)


def drafting_layout(geo):
    """Give icons, labels and ports space on the wider engineering sheet."""

    def point(pt):
        return [pt[0] * 1.5, pt[1] * 1.25]

    def scale(b):
        r = b["rect"]
        return dict(b, rect=point(r[:2]) + point(r[2:]))

    paths = {k: [point(p) for p in ps] for k, ps in geo["paths"].items()}
    marks = {}
    for k, ps in paths.items():
        pin = point(geo["badges"][k])
        length = sum(math.dist(a, b) for a, b in pairwise(ps))
        run = 0
        for a, b in pairwise(ps):
            if all(min(u, v) <= x <= max(u, v) for u, v, x in zip(a, b, pin)):
                m = geo["marks"][k]
                marks[k] = dict(
                    m,
                    anchor=2 * (run + math.dist(a, pin)) / length - 1,
                    dx=m["dx"] * 1.25,
                    dy=m["dy"] * 1.15,
                    span=m.get("span", 108) * 1.15,
                )
                break
            run += math.dist(a, b)
    return dict(
        geo,
        width=geo["width"] * 1.5,
        height=geo["height"] * 1.25,
        paths=paths,
        marks=marks,
        frames=[scale(f) for f in geo["frames"]],
        cards={k: scale(c) for k, c in geo["cards"].items()},
    )


# Older mxCodec versions index cells with an Array. Built-in names resolve to
# prototype functions during decoding unless the stored cell ID is escaped.
ARRAY_KEYS = {
    "at",
    "concat",
    "copyWithin",
    "entries",
    "every",
    "fill",
    "filter",
    "find",
    "findIndex",
    "findLast",
    "findLastIndex",
    "flat",
    "flatMap",
    "forEach",
    "includes",
    "indexOf",
    "join",
    "keys",
    "lastIndexOf",
    "length",
    "map",
    "pop",
    "push",
    "reduce",
    "reduceRight",
    "reverse",
    "shift",
    "slice",
    "some",
    "sort",
    "splice",
    "toLocaleString",
    "toReversed",
    "toSorted",
    "toSpliced",
    "toString",
    "unshift",
    "values",
    "with",
    "constructor",
    "hasOwnProperty",
    "isPrototypeOf",
    "propertyIsEnumerable",
    "valueOf",
}


def cell_id(key):
    return "@" + key if key in ARRAY_KEYS else key


def drawio(model, layouts, pages=()):
    root = ET.Element("mxfile", host="app.diagrams.net")
    edges = {e["id"]: e for e in model["edges"]}
    nodes = {n["id"]: n for n in model["nodes"]}
    nums = {k: i + 1 for i, k in enumerate(edges)}
    accent = svgkit.ACCENTS[model.get("accent", "blue")][0]
    colors = {"ink": INK, "hot": accent, "dash": MUTED}
    for view, original in zip(model["views"], layouts):
        geo = drafting_layout(original)
        width = max(geo["width"] + 64, 840, 217 + 192 * len(geo["legends"]))
        left = (width - geo["width"]) // 2
        top = 159 if geo["legends"] else 134
        height = geo["height"] + top + 68
        r = sheet(root, view["id"], view["name"], model, width, height, accent)
        label(r, "_note", 22, 83, width - 44, 46, view.get("note", ""), 14)
        legend(r, geo, colors)
        label(
            r,
            "_legend",
            22,
            height - 56,
            width - 44,
            42,
            "See the service inventory for configuration and evidence. Match the numbered circles to the connection register.",
            13,
        )
        frames = {}

        def relative(item, frames=frames, left=left, top=top):
            x, y, w, h = item["rect"]
            if item.get("parent") is None:
                return x + left, y + top, w, h, "1"
            key, px, py = frames[item["parent"]]
            return x - px, y - py, w, h, key

        for j, f in enumerate(geo["frames"]):
            x, y, w, h, parent = relative(f)
            key = "_zone" + str(j)
            frames[f["id"]] = (key, *f["rect"][:2])
            border = (
                accent if f.get("parent") or f.get("icon") == "ic-rg" else "#8396A9"
            )
            vertex(
                r,
                key,
                x,
                y,
                w,
                h,
                "",
                f"rounded=0;dashed=1;dashPattern=7 4;fillColor=#F6F9FC;strokeColor={border};container=1;collapsible=0;recursiveResize=0;",
                parent,
            )
            offset = 4
            if f.get("icon"):
                vertex(
                    r,
                    key + ".icon",
                    11,
                    7,
                    22,
                    22,
                    "",
                    f"shape=image;imageAspect=1;image={icon_uri(f['icon'])};",
                    key,
                )
                offset = 30
            label(
                r,
                key + ".title",
                offset,
                3,
                w - offset - 10,
                30,
                f["title"],
                15,
                INK,
                True,
                key,
            )
            if f.get("meta"):
                vertex(
                    r,
                    key + ".meta",
                    4,
                    3,
                    w - 20,
                    30,
                    f["meta"],
                    f"text;strokeColor=none;fillColor=none;align=right;fontSize=13;fontColor={MUTED};",
                    key,
                )
        for k, c in geo["cards"].items():
            n = nodes[k]
            x, y, w, h, parent = relative(c)
            hot = k in view.get("highlight", [])
            stroke = accent if hot else "#B3C5D6"
            vertex(
                r,
                k,
                x,
                y,
                w,
                h,
                "",
                f"rounded=0;fillColor=#FFFFFF;strokeColor={stroke};strokeWidth={2 if hot else 1};container=1;collapsible=0;recursiveResize=0;",
                parent,
            )
            vertex(
                r,
                k + ".rail",
                0,
                0,
                4,
                h,
                "",
                f"fillColor={accent if hot else '#92A9BD'};strokeColor=none;",
                k,
            )
            uri = icon_uri(n.get("icon", "g-server"))
            size = min(44, h - 14)
            vertex(
                r,
                k + ".icon",
                13,
                (h - size) / 2,
                size,
                size,
                "",
                f"shape=image;aspect=fixed;imageAspect=1;image={uri};",
                k,
            )
            base = (h - 20 * (1 + len(c["lines"]))) / 2
            for j, value in enumerate([c["title"], *c["lines"]]):
                label(
                    r,
                    k + ".text" + str(j),
                    54,
                    base + 20 * j,
                    w - 58,
                    22,
                    value,
                    13 if j else 15,
                    MUTED if j else INK,
                    not j,
                    k,
                )
        for k, pts in geo["paths"].items():
            e = edges[k]

            def port(name, point, key, geo=geo):
                x, y, w, h = geo["cards"][key]["rect"]
                return f"{name}X={(point[0] - x) / w:.8g};{name}Y={(point[1] - y) / h:.8g};{name}Perimeter=0;"

            style = port("exit", pts[0], e["from"]) + port("entry", pts[-1], e["to"])
            mark = geo["marks"][k]
            kind = mark["kind"]
            style += f"endArrow=block;startArrow={'block' if e.get('both') else 'none'};rounded=0;html=0;strokeColor={colors[kind]};strokeWidth={2 if kind == 'hot' else 1.5};"
            if e.get("deploy"):
                style += "dashed=1;dashPattern=5 4;"
            cell = ET.SubElement(
                r,
                "mxCell",
                id=k,
                edge="1",
                parent="1",
                source=e["from"],
                target=e["to"],
                value="",
                style=style,
            )
            geom = ET.SubElement(cell, "mxGeometry", relative="1", **{"as": "geometry"})
            attached(
                r, k + ".badge", k, mark["anchor"], 0, 0, 24, 24, str(nums[k]), BADGE
            )
            if mark["label"]:
                attached(
                    r,
                    k + ".caption",
                    k,
                    mark["anchor"],
                    mark["dx"],
                    mark["dy"],
                    mark.get("span", 108),
                    20,
                    mark["label"],
                    f"strokeColor=none;fillColor=none;fontColor={INK};",
                )
            if len(pts) > 2:
                arr = ET.SubElement(geom, "Array", **{"as": "points"})
                for x, y in pts[1:-1]:
                    ET.SubElement(arr, "mxPoint", x=str(x + left), y=str(y + top))

    for p in pages:
        register(
            root,
            model,
            accent,
            p["id"],
            p["name"],
            list(zip(p["heads"], p["widths"])),
            p["rows"],
            p,
        )

    def join(*values):
        return " · ".join(str(v) for v in values if v) or "—"

    services = [
        [
            join(n["name"], n["zone"]),
            join(n.get("resource"), n.get("tech")),
            join(n.get("size"), n.get("scale"), n.get("limit")),
            join(n.get("identity"), n.get("role") or n["detail"]),
            join(n["status"], n.get("asOf"), n.get("source")),
        ]
        for n in nodes.values()
    ]
    routes = [
        [
            str(nums[k]) + " · " + e["name"],
            nodes[e["from"]]["name"]
            + (" ↔ " if e.get("both") else " → ")
            + nodes[e["to"]]["name"],
            join(e["protocol"], e["auth"]),
            e["detail"],
            join(e["status"], e.get("asOf"), e.get("source")),
        ]
        for k, e in edges.items()
    ]
    register(
        root,
        model,
        accent,
        "_inventory",
        "Service inventory",
        [
            ("Component", 210),
            ("Resource and service", 260),
            ("Sizing and scale", 255),
            ("Identity and purpose", 340),
            ("Evidence", 335),
        ],
        services,
    )
    if routes:
        register(
            root,
            model,
            accent,
            "_connections",
            "Connection register",
            [
                ("Connection", 170),
                ("Endpoints", 255),
                ("Transport and identity", 280),
                ("Data and checks", 380),
                ("Evidence", 335),
            ],
            routes,
        )
    results = result_rows(model)
    if results:
        register(
            root, model, accent, "_results", "Scenario results",
            [("Scenario and run", 220), ("Question", 265), ("Connections and time", 245),
             ("Answer and result", 375), ("Basis and sources", 355)],
            results,
        )
    for cell in root.iter("mxCell"):
        for field in ("id", "parent", "source", "target"):
            key = cell.get(field)
            if key in ARRAY_KEYS:
                cell.set(field, cell_id(key))
    return ET.tostring(root, encoding="unicode")


def engineering_diagram(r, p, accent, tint, left, top):
    boxes = {b["key"]: b for b in p["boxes"]}
    for k, b in boxes.items():
        parent = boxes.get(b["parent"])
        x = b["x"] - parent["x"] if parent else b["x"] + left
        y = b["y"] - parent["y"] if parent else b["y"] + top
        w, h = b["w"], b["h"]
        color = accent if b["style"] == "focus" else LINE
        fill = {"focus": tint, "plain": "#FFFFFF", "shade": SOFT}[b["style"]]
        vertex(
            r,
            k,
            x,
            y,
            w,
            h,
            "",
            f"rounded=0;dashed={int(b['style'] == 'shade')};fillColor={fill};strokeColor={color};container=1;collapsible=0;recursiveResize=0;",
            b["parent"] or "1",
        )
        if b["style"] != "shade":
            vertex(
                r,
                k + ".rule",
                0,
                0,
                4,
                h,
                "",
                f"strokeColor=none;fillColor={accent};",
                k,
            )
        if b["icon"]:
            vertex(
                r,
                k + ".icon",
                12,
                11,
                28,
                28,
                "",
                f"shape=image;imageAspect=1;image={icon_uri(b['icon'])};",
                k,
            )
        for j, line in enumerate(b["lines"]):
            role = line["role"]
            ink = {"label": accent, "body": MUTED, "title": INK}[role]
            label(
                r,
                k + ".line" + str(j),
                36 if b["icon"] else 5,
                line["y"] - 1,
                w - (44 if b["icon"] else 12),
                line["size"] + 6,
                line["text"],
                line["size"],
                ink,
                role != "body",
                k,
            )
    for i, l in enumerate(p["links"]):
        ports = (
            "exitX=1;exitY=0.5;entryX=0;entryY=0.5;"
            if l["across"]
            else "exitX=0.5;exitY=1;entryX=0.5;entryY=0;"
        )
        direction = l.get("direction", "out")
        if "direction" in l:
            a, b = boxes[l["start"]], boxes[l["end"]]
            ratio = (b["y"] + b["h"] / 2 - a["y"]) / a["h"]
            ports = f"exitX=1;exitY={ratio:.7f};entryX=0;entryY=0.5;"
        arrows = (
            "startArrow="
            + ("block" if direction != "out" else "none")
            + ";endArrow="
            + ("none" if direction == "in" else "block")
            + ";"
        )
        color = INK if l["across"] else accent
        cell = ET.SubElement(
            r,
            "mxCell",
            id="_line" + str(i),
            edge="1",
            parent="1",
            source=l["start"],
            target=l["end"],
            style=ports + arrows + f"strokeColor={color};strokeWidth=1.8;",
        )
        ET.SubElement(cell, "mxGeometry", relative="1", **{"as": "geometry"})
