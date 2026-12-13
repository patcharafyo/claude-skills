#!/usr/bin/env python3
"""Build an offline architecture reader and editable diagrams from a reviewed JSON model."""

import argparse
import heapq
import html
import itertools
import json
import math
import re
import sys
from pathlib import Path

import engineering
import svgkit
from drawio_export import H, W, drawio

ROOT = Path(__file__).resolve().parents[1]
VERSION = "3.1.0"
KINDS = ("platform", "ocr", "model", "embeddings", "ranking", "training", "other")
STATES = ("proposed", "code", "observed", "unverified", "example")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    obj = {}
    for k, v in pairs:
        require(k not in obj, f"duplicate JSON key {k}")
        obj[k] = v
    return obj


def load(path):
    return json.loads(
        Path(path).read_text(encoding="utf-8"),
        object_pairs_hook=unique,
        parse_constant=lambda n: float(n),
    )


def strings(obj, *keys):
    require(isinstance(obj, dict), "expected an object")
    for k in keys:
        require(
            isinstance(obj.get(k), str) and obj[k].strip(),
            f"missing text {k} in {obj.get('id', 'record')}",
        )


def number(v):
    return type(v) in (float, int) and math.isfinite(v) and v >= 0


def records(items, label, allow_empty=False):
    require(
        isinstance(items, list) and (items or allow_empty), f"expected {label} list"
    )
    ids = {}
    for item in items:
        strings(item, "id")
        key = item["id"]
        require(
            re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]*", key) and key not in ids,
            f"bad or duplicate {label} id {key}",
        )
        ids[key] = item
    return ids


def valid_text(x):
    if isinstance(x, str):
        require(
            not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", x),
            "invalid XML character",
        )
    elif isinstance(x, dict):
        for k, v in x.items():
            valid_text(k)
            valid_text(v)
    elif isinstance(x, list):
        for a in x:
            valid_text(a)
    elif isinstance(x, float):
        require(math.isfinite(x), "nonfinite input")


def validate(m):
    valid_text(m)
    strings(m, "title", "summary", "version", "date")
    for key in ["language", "altLang", "alternate", "lang", "note"]:
        if key in m:
            strings(m, key)
    require(m.get("accent", "blue") in svgkit.ACCENTS, "invalid accent")
    for k in ("rules", "changes"):
        require(isinstance(m.get(k, []), list), k + " must be a list")
    require(
        all(isinstance(x, str) for x in m.get("rules", [])),
        "rules must contain strings",
    )
    for c in m.get("changes", []):
        strings(c, "item", "before", "after")
    if "translations" in m:
        require(
            isinstance(m["translations"], dict)
            and all(isinstance(v, str) for v in m["translations"].values()),
            "translations must map strings to strings",
        )
    nodes = records(m["nodes"], "node")
    edges = records(m["edges"], "edge", True)
    views = records(m["views"], "view")
    require(not nodes.keys() & edges.keys(), "node and edge ids must differ")
    for x in [*nodes.values(), *edges.values()]:
        strings(x, "name", "detail", "status")
        require(x["status"] in STATES, f"bad status on {x['id']}")
        if x["status"] in ("observed", "code"):
            strings(x, "source")
        if x["status"] == "observed":
            strings(x, "asOf")
    for n in nodes.values():
        strings(n, "zone")
        for field in ["role", "tech", "size", "scale", "identity", "resource", "limit"]:
            if field in n:
                strings(n, field)
        require(
            n.get("icon", "g-server") in svgkit.icon_names(),
            f"unknown icon on {n['id']}",
        )
    for e in edges.values():
        strings(e, "from", "to", "protocol", "auth")
        require(
            e["from"] in nodes and e["to"] in nodes and e["from"] != e["to"],
            f"invalid endpoints on {e['id']}",
        )
        if "short" in e:
            strings(e, "short")
        require(type(e.get("deploy", False)) == bool, "deploy must be boolean")
        require(type(e.get("both", False)) == bool, "both must be boolean")
    seen = set()
    linked = set()
    for view in views.values():
        strings(view, "name")
        require(
            view.get("level", "detail") in ("detail", "overview"),
            "level should be overview or detail",
        )
        grid = view["grid"]
        require(
            isinstance(grid, list) and all(isinstance(row, list) for row in grid),
            "grid must be rows of ids",
        )
        locs = [v for row in grid for v in row if v is not None]
        require(
            locs and len(locs) == len(set(locs)) and set(locs) <= nodes.keys(),
            f"missing, duplicate or unknown node in {view['id']}",
        )
        hot = view.get("highlight", [])
        require(
            isinstance(hot, list)
            and len(set(hot)) == len(hot) <= 3
            and set(hot) <= set(locs),
            "highlight up to three nodes in the view",
        )
        seen.update(locs)
        keys = view["edges"]
        require(
            isinstance(keys, list)
            and len(keys) == len(set(keys))
            and set(keys) <= edges.keys(),
            f"duplicate or unknown edge in {view['id']}",
        )
        for k in keys:
            require(
                {edges[k]["from"], edges[k]["to"]} <= set(locs),
                f"edge {k} has an endpoint outside {view['id']}",
            )
        linked.update(keys)
    require(
        seen == nodes.keys() and linked == edges.keys(),
        f"unmapped nodes {nodes.keys() - seen} or edges {edges.keys() - linked}",
    )
    for s in records(m.get("scenarios", []), "scenario", True).values():
        strings(s, "name", "question", "basis")
        require(s["view"] in views, "unknown scenario view")
        require(s["runs"] and isinstance(s["runs"], list), "a scenario needs runs")
        for r in s["runs"]:
            strings(r, "name", "answer")
            require(
                isinstance(r.get("refs", []), list)
                and all(isinstance(v, str) for v in r.get("refs", [])),
                "refs must be an array of strings",
            )
            require(
                number(r["total"]) and r["total"] > 0 and r["steps"],
                "run needs duration and steps",
            )
            require(
                isinstance(r["steps"], list) and isinstance(r.get("use", []), list),
                "steps and use must be arrays",
            )
            last = 0
            for a in r["steps"]:
                strings(a, "tool", "ask", "got", "edge")
                require(
                    a["edge"] in views[s["view"]]["edges"],
                    f"unknown scenario connection {a['edge']}",
                )
                require(
                    number(a["t0"])
                    and number(a["t1"])
                    and last <= a["t0"] < a["t1"] <= r["total"],
                    f"bad timestamps in {s['id']}",
                )
                last = a["t0"]
            last = [0, 0, 0]
            for u in r.get("use", []):
                require(
                    len(u) == 3
                    and all(number(v) and v >= last[i] for i, v in enumerate(u))
                    and u[0] <= r["total"],
                    "bad cumulative usage",
                )
                last = u
    for c in records(m.get("costs", []), "profile", True).values():
        strings(c, "name", "currency", "basis", "exclusions")
        require(
            re.fullmatch("[A-Z]{3}", c["currency"]), "three-letter currency required"
        )
        for row in records(c["lines"], "cost line").values():
            strings(row, "name", "unit", "basis")
            require(
                row["kind"] in KINDS and row["period"] in ("once", "monthly"),
                "bad cost type or period",
            )
            require(
                number(row["qty"])
                and number(row["per"])
                and row["per"] > 0
                and (row["rate"] is None or number(row["rate"])),
                "bad quantity, unit size or rate",
            )
            if row["rate"] is not None:
                require(
                    math.isfinite(row["qty"] / row["per"] * row["rate"]),
                    "cost overflow",
                )
    engineering.validate_engineering(m, nodes, edges, records, strings, require)
    return m


def route(start, end, blocked, used, bounds):
    """Prefer vacant grid corridors, then minimize turns. Keep box centers impassable."""
    todo = [(0, [start], (0, 0))]
    visited = set()
    while todo:
        cost, path, prev = heapq.heappop(todo)
        pt = path[-1]
        if pt == end:
            return path
        if (pt, prev) in visited:
            continue
        visited.add((pt, prev))
        for direction in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            nxt = tuple(a + b for a, b in zip(pt, direction))
            if nxt in path or any(a < -1 or a > b + 1 for a, b in zip(nxt, bounds)):
                continue
            if nxt != end and nxt in blocked:
                continue
            if frozenset((pt, nxt)) in used:
                continue
            score = (
                cost + 1 + 3 * (direction != prev) + 2 * (nxt in used and nxt != end)
            )
            heapq.heappush(todo, (score, path + [nxt], direction))
    raise ValueError(
        "No free orthogonal route. Split this high-degree view or rearrange the grid."
    )


def layout(v, edges):
    grid = v["grid"]
    coords = {
        key: (2 * x, 2 * y)
        for y, row in enumerate(grid)
        for x, key in enumerate(row)
        if key
    }
    bounds = tuple(map(max, zip(*coords.values())))

    def xy(p):
        return [220 * (p[0] + 1) + 20, 135 * (p[1] + 1) + 20]

    centers = {k: xy(p) for k, p in coords.items()}
    used = set()
    paths = {}
    badges = {}
    midpoints = []
    for key in v["edges"]:
        e = edges[key]
        path = route(
            coords[e["from"]], coords[e["to"]], set(coords.values()), used, bounds
        )
        for a, b in itertools.pairwise(path):
            used.add(frozenset((a, b)))
        used.update(path)
        pts = [xy(path[0])]
        for a, b, c in zip(path, path[1:], path[2:]):
            if a[0] != c[0] and a[1] != c[1]:
                pts.append(xy(b))
        pts.append(xy(path[-1]))
        for a, b in ((pts[0], pts[1]), (pts[-1], pts[-2])):
            i = int(a[0] == b[0])
            a[i] += (H if i else W) // 2 * (1 if b[i] > a[i] else -1)
        paths[key] = pts
    # A number needs room on its shaft and clearance from unrelated paths.
    for key, pts in paths.items():
        candidates = []
        for a, b in itertools.pairwise(pts):
            length = math.dist(a, b)
            for f in (0.5, 0.33, 0.67, 0.2, 0.8, 0.1, 0.9):
                p = [round(i + (j - i) * f) for i, j in zip(a, b)]
                if min(f, 1 - f) * length < 22:
                    continue
                if any(math.dist(p, m) < 36 for m in midpoints):
                    continue
                if any(
                    all(
                        min(c, d) - 18 <= x <= max(c, d) + 18
                        for x, c, d in zip(p, u, w)
                    )
                    for k, ps in paths.items()
                    if k != key
                    for u, w in itertools.pairwise(ps)
                ):
                    continue
                candidates.append((min(f, 1 - f) * length, p))
        require(candidates, f"no room for {key} label, rearrange view {v['id']}")
        badges[key] = max(candidates)[1]
        midpoints.append(badges[key])
    allpts = list(centers.values()) + [p for ps in paths.values() for p in ps]
    left = (
        min(
            min(x - W // 2 for x, y in centers.values()), min(x - 16 for x, y in allpts)
        )
        - 18
    )
    top = (
        min(
            min(y - H // 2 for x, y in centers.values()), min(y - 16 for x, y in allpts)
        )
        - 18
    )
    for p in allpts + midpoints:
        p[0] -= left
        p[1] -= top
    # Anchor editable badge and caption children at the same point on each edge in both formats.
    marks = {}
    for key, pts in paths.items():
        lengths = [math.dist(a, b) for a, b in itertools.pairwise(pts)]
        p = badges[key]
        for i, (a, b) in enumerate(itertools.pairwise(pts)):
            if not all(min(u, v) <= x <= max(u, v) for x, u, v in zip(p, a, b)):
                continue
            dr = (sum(lengths[:i]) + math.dist(a, p)) / sum(lengths)
            e = edges[key]
            kind = (
                "dash"
                if e.get("deploy")
                else "hot"
                if {e["from"], e["to"]}.intersection(v.get("highlight", []))
                else "ink"
            )
            label = e.get("short", e["name"])
            if len(label) > 14:
                label = ""
            dx, dy = (70, 0) if a[0] == b[0] else (0, -26)

            # Omit the caption when the path would put it over another shape. The badge always remains.
            def free(dx, dy, p=p):
                cx, cy = p[0] + dx, p[1] + dy
                return (
                    cx >= 54
                    and cy >= 10
                    and cx <= max(x + W // 2 for x, y in centers.values()) - 54
                    and not any(
                        abs(x - cx) < W // 2 + 55 and abs(y - cy) < H // 2 + 12
                        for x, y in centers.values()
                    )
                    and not any(
                        abs(x - cx) < 68 and abs(y - cy) < 25 for x, y in midpoints
                    )
                    and not any(
                        min(x[0], y[0]) - 54 <= cx <= max(x[0], y[0]) + 54
                        and min(x[1], y[1]) - 10 <= cy <= max(x[1], y[1]) + 10
                        for ps in paths.values()
                        for x, y in itertools.pairwise(ps)
                    )
                )

            if not free(dx, dy):
                dx, dy = -dx, -dy
                if not free(dx, dy):
                    label = ""
            marks[key] = {
                "kind": kind,
                "anchor": 2 * dr - 1,
                "dx": dx,
                "dy": dy,
                "label": label,
            }
            break
    legends = [
        (k, value)
        for k, value in [
            ("ink", "Runtime"),
            ("dash", "Deploy or start"),
            ("hot", "Highlighted path"),
        ]
        if any(z["kind"] == k for z in marks.values())
    ]
    if marks:
        legends.append(("number", "Connection number"))
    return {
        "nodes": centers,
        "paths": paths,
        "badges": badges,
        "marks": marks,
        "legends": legends,
        "width": max(
            max(x + W // 2 for x, y in centers.values()), max(x + 16 for x, y in allpts)
        )
        + 18,
        "height": max(
            max(y + H // 2 for x, y in centers.values()), max(y + 16 for x, y in allpts)
        )
        + 18,
    }


def serialize(o):
    return (
        json.dumps(o, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def render(m):
    validate(m)
    layouts = [layout(v, {e["id"]: e for e in m["edges"]}) for v in m["views"]]
    pages = engineering.pages(m)
    xml = drawio(m, layouts, pages)
    icons = svgkit.sprite({n.get("icon", "g-server") for n in m["nodes"]})
    tpl = (ROOT / "template.html").read_text()
    css = (
        tpl.split("<style>")[1]
        .split("</style>")[0]
        .split("/* Page */")[0]
        .replace(':root[data-accent="' + m.get("accent", "blue") + '"]', ":root")
    )
    frag = (ROOT / "assets/reader.html").read_text()
    for token in ("/* palette */", "<!-- symbols -->", "/* model */null"):
        require(frag.count(token) == 1, "reader template missing " + token)
    frag = (
        frag.replace("/* palette */", css)
        .replace("<!-- symbols -->", icons)
        .replace(
            "/* model */null",
            serialize(
                {
                    "data": m,
                    "pages": pages,
                    "layout": layouts,
                    "drawio": xml,
                    "engine": VERSION,
                }
            ),
        )
    )
    page = (
        '<!doctype html>\n<html lang="'
        + html.escape(m.get("lang", "en"), quote=True)
        + '"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'
        + html.escape(m["title"])
        + "</title><style>body{margin:0;background:var(--page)}</style></head><body>"
        + frag
        + "</body></html>\n"
    )
    return {
        "index.html": page,
        "artifact.html": frag,
        "architecture.drawio": xml,
        "model.json": json.dumps(m, ensure_ascii=False, indent=2) + "\n",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for verb in ("build", "check"):
        p = sub.add_parser(verb)
        p.add_argument("model", type=Path)
        p.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    files = render(load(args.model))
    if args.cmd == "build":
        args.out.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            target = args.out / name
            if target.resolve() != args.model.resolve():
                target.write_bytes(data.encode())
    for name, data in files.items():
        target = args.out / name
        if target.resolve() == args.model.resolve() and name == "model.json":
            continue
        require(
            target.is_file() and target.read_bytes() == data.encode(),
            f"outdated or changed output {name}",
        )
    print("Verified", len(files), "outputs at", args.out)


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        AttributeError,
        OverflowError,
    ) as err:
        sys.exit(f"Architecture error: {err}")
