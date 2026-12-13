"""Shared geometry for editable grouped diagrams. All input coordinates are absolute."""

import math
from itertools import pairwise


def check(test, message):
    if not test:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and value.strip()


def point(value, length=2):
    return (
        isinstance(value, list)
        and len(value) == length
        and all(type(x) in (int, float) and math.isfinite(x) and x >= 0 for x in value)
    )


def overlaps(a, b, pad=0):
    x, y, w, h = a
    i, j, u, v = b
    return x < i + u + pad and i < x + w + pad and y < j + v + pad and j < y + h + pad


def segment(a, b):
    return [min(a[0], b[0]), min(a[1], b[1]), abs(a[0] - b[0]), abs(a[1] - b[1])]


def terminal(rect, a, b):
    x, y, w, h = rect
    return (
        x <= a[0] <= x + w
        and ((a[1] == y and b[1] < y) or (a[1] == y + h and b[1] > y + h))
    ) or (
        y <= a[1] <= y + h
        and ((a[0] == x and b[0] < x) or (a[0] == x + w and b[0] > x + w))
    )


def compose(view, nodes, edges):
    """Check containment, choose safe badge locations and emit one layout for both renderers."""
    plan = view["plan"]
    check(
        isinstance(plan, dict) and point(plan.get("size")),
        "plan needs width and height",
    )
    width, height = plan["size"]
    frames = {}
    cards = {}
    centers = {}
    siblings = {}
    reserved = []

    def place(key, item, card=False):
        rect = item.get("rect")
        check(point(rect, 4), f"invalid rectangle for {key}")
        x, y, w, h = rect
        parent = item.get("parent")
        check(parent is None or parent in frames, f"unknown or later parent of {key}")
        outer = frames[parent]["rect"] if parent else [0, 0, width, height]
        a, b, c, d = outer
        check(
            w >= 80
            and h >= 50
            and x >= a
            and y
            >= b + (42 if parent and card else 30 if parent else 14 if card else 0)
            and x + w <= a + c
            and y + h <= b + d,
            f"{key} outside parent or in heading",
        )
        for other, box in siblings.setdefault(parent, []):
            check(not overlaps(rect, box), f"{key} overlaps {other}")
        siblings[parent].append((key, rect))

    for f in plan.get("frames", []):
        key = f["id"]
        check(
            text(key)
            and key not in frames
            and text(f["title"])
            and isinstance(f.get("meta", ""), str),
            "invalid or duplicate frame",
        )
        place(key, f)
        frames[key] = f
        x, y, w, h = f["rect"]
        reserved.append([x + 9, y + 4, len(f["title"]) * 7.3 + 6, 23])
        if f.get("meta"):
            n = len(f["meta"]) * 6.6 + 5
            reserved.append([x + w - n - 9, y + 4, n, 23])
    for k, c in plan["cards"].items():
        place(k, c, True)
        n = nodes[k]
        lines = c.get(
            "lines",
            [n.get("resource", n.get("tech", n["zone"])), n.get("role", n["status"])],
        )
        title = c.get("title", n["name"])
        x, y, w, h = c["rect"]
        check(
            text(title)
            and isinstance(lines, list)
            and all(text(s) for s in lines)
            and h >= 37 + 18 * len(lines),
            f"check text or height of {k}",
        )
        cards[k] = dict(c, title=title, lines=lines)
        centers[k] = [x + w / 2, y + h / 2]
        reserved.extend([c["rect"], [x + w - 42, y - 14, 26, 26]])
    for k in frames:
        check(k in siblings, f"empty zone {k}")
    routes = plan["routes"]
    check(routes.keys() == set(view["edges"]), "routes must match view edges")
    paths, marks, badges = {}, {}, {}
    wires = []
    for k in view["edges"]:
        r = routes[k]
        ps = r["points"]
        e = edges[k]
        check(
            isinstance(ps, list)
            and len(ps) >= 2
            and all(point(a) and a[0] <= width and a[1] <= height for a in ps),
            f"bad points on {k}",
        )
        check(
            terminal(cards[e["from"]]["rect"], ps[0], ps[1])
            and terminal(cards[e["to"]]["rect"], ps[-1], ps[-2]),
            f"{k} must connect the declared card boundaries",
        )
        for a, b in pairwise(ps):
            check(
                (a[0] == b[0]) != (a[1] == b[1]),
                f"non-orthogonal or empty segment on {k}",
            )
            box = segment(a, b)
            for name, c in cards.items():
                check(not overlaps(box, c["rect"]), f"{k} passes through {name}")
            for other, prev in wires:
                if box[2] == prev[2] == 0 or box[3] == prev[3] == 0:
                    check(
                        not overlaps(box, prev, 0.1) or k == other,
                        f"shared wire on {other} and {k}",
                    )
            wires.append((k, box))
        paths[k] = ps
    for k, ps in paths.items():
        e = edges[k]
        r = routes[k]
        lengths = [math.dist(a, b) for a, b in pairwise(ps)]
        label = r.get("label", e.get("short", ""))
        check(
            isinstance(label, str) and type(r.get("accent", False)) is bool,
            f"invalid caption on {k}",
        )
        kind = "dash" if e.get("deploy") else "hot" if r.get("accent") else "ink"
        options = []

        def free(box):
            x, y, w, h = box
            return (
                x >= 1
                and y >= 1
                and x + w < width
                and y + h < height
                and not any(overlaps(box, other, 3) for other in reserved)
            )

        for i, (a, b) in enumerate(pairwise(ps)):
            for f in (0.5, 0.38, 0.62, 0.25, 0.75, 0.15, 0.85):
                if min(f, 1 - f) * lengths[i] < 18:
                    continue
                x, y = [u + (v - u) * f for u, v in zip(a, b)]
                pin = [x - 12, y - 12, 24, 24]
                if not free(pin) or any(
                    overlaps(pin, box, 4) for other, box in wires if k != other
                ):
                    continue
                anchor = 2 * (sum(lengths[:i]) + lengths[i] * f) / sum(lengths) - 1
                span = max(28, math.ceil(len(label) * 6.6) + 8)
                offsets = (
                    [(span / 2 + 16, 0), (-span / 2 - 16, 0)]
                    if a[0] == b[0]
                    else [(0, -22), (0, 22)]
                )
                for dx, dy in offsets + [(0, 0)]:
                    cap = [x + dx - span / 2, y + dy - 10, span, 20]
                    visible = bool((dx or dy) and label)
                    if visible and (
                        not free(cap) or any(overlaps(cap, box, 2) for _, box in wires)
                    ):
                        continue
                    score = (visible, min(f, 1 - f) * lengths[i])
                    options.append(
                        (
                            score,
                            [x, y],
                            {
                                "kind": kind,
                                "anchor": anchor,
                                "dx": dx,
                                "dy": dy,
                                "label": label if visible else "",
                                "span": span,
                            },
                            [pin, cap] if visible else [pin],
                        )
                    )
                    break
        check(options, f"no clear number position on {k}, lengthen its route")
        _, badges[k], marks[k], area = max(options, key=lambda x: x[0])
        reserved.extend(area)
    legends = [
        (k, t)
        for k, t in [
            ("ink", "Runtime"),
            ("hot", "Highlighted path"),
            ("dash", "Deploy or start"),
        ]
        if any(m["kind"] == k for m in marks.values())
    ]
    if marks:
        legends.append(("number", "Connection number"))
    return {
        "width": width,
        "height": height,
        "nodes": centers,
        "frames": list(frames.values()),
        "cards": cards,
        "paths": paths,
        "marks": marks,
        "badges": badges,
        "legends": legends,
    }


def group_grid(view, geo, nodes, edges, placement):
    """Keep the legacy router. Merge consecutive peers only within one placement."""
    frames, cards = [], {}
    for row in view["grid"]:
        last = None
        for k in row:
            if not k:
                last = None
                continue
            n = nodes[k]
            x, y = geo["nodes"][k]
            z = placement.get(k, {})
            boundary = (n["zone"], z.get("id"))
            if boundary != last:
                frame = {
                    "id": "row" + str(len(frames)),
                    "title": n["zone"],
                    "rect": [x - 150, y - 77, 300, 154],
                }
                frames.append(frame)
            else:
                frame["rect"][2] += 440
            last = boundary
            if view.get("level") == "overview":
                lines = [
                    n.get("role", n.get("tech", n["status"])),
                    n.get("tech") if n.get("role") and n.get("tech") else n["status"],
                ]
            else:
                lines = [
                    n.get("resource") or n.get("tech", n["status"]),
                    n.get("size")
                    or (n.get("tech") if n.get("resource") else None)
                    or n["zone"],
                    n.get("scale") or n["status"],
                ]
            cards[k] = {
                "parent": frame["id"],
                "rect": [x - 136, y - 34, 272, 98],
                "title": n["name"],
                "lines": lines,
            }
            geo["nodes"][k] = [x, y + 15]
    routes = {}
    for k, ps in geo["paths"].items():
        for idx, end in [(0, "from"), (-1, "to")]:
            x, y, w, h = cards[edges[k][end]]["rect"]
            a, b = ps[idx], ps[1 if idx == 0 else -2]
            if a[0] == b[0]:
                a[1] = y if b[1] < y else y + h
            else:
                a[0] = x if b[0] < x else x + w
        # Shift top ports right of the zone title, keeping each segment orthogonal.
        for idx, end in [(0, "from"), (-1, "to")]:
            key = edges[k][end]
            x, y, w, _ = cards[key]["rect"]
            a, b = ps[idx], ps[1 if idx == 0 else -2]
            if a[1] == y and a[0] == b[0] and len(nodes[key]["zone"]) >= 15:
                a[0] = b[0] = x + w / 2 + 76
        label = edges[k].get("short", edges[k]["name"])
        routes[k] = {
            "points": ps,
            "label": label if len(label) <= 14 else "",
            "accent": bool(
                {edges[k]["from"], edges[k]["to"]}.intersection(
                    view.get("highlight", [])
                )
            ),
        }
    plan = {
        "frames": frames,
        "cards": cards,
        "size": [geo["width"], geo["height"]],
        "routes": routes,
    }
    return compose(dict(view, plan=plan), nodes, edges)
