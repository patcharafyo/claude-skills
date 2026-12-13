"""Compile the optional engineering model into shared HTML and draw.io drawing instructions."""

import textwrap

import svgkit


def validate_engineering(m, nodes, edges, records, strings, require):
    if "engineering" not in m:
        require(
            not any(n.get("settings") for n in nodes.values()),
            "add engineering zones to show service settings",
        )
        return
    doc = m["engineering"]
    require(isinstance(doc, dict) and bool(doc), "engineering must be an object")
    require(
        not set(doc) - {"zones", "exclude", "stores", "flows", "pipelines"},
        "unknown engineering section",
    )
    zones = records(doc.get("zones", []), "zone", True)

    def proof(item):
        strings(item, "source", "status")
        require(
            item["status"] in {"observed", "code", "unverified", "proposed", "example"},
            "invalid evidence status",
        )
        if item["status"] == "observed":
            strings(item, "asOf")

    for n in nodes.values():
        for item in records(n.get("settings", []), "setting", True).values():
            strings(item, "name", "state")
            proof(item)
            check_state = item["state"] in ("enabled", "disabled", "unknown")
            require(
                check_state
                and (item["status"] != "unverified" or item["state"] == "unknown"),
                "unverified settings must use unknown, others use enabled, disabled or unknown",
            )
    members = set()
    for z in zones.values():
        strings(
            z,
            "name",
            "environment",
            "account",
            "group",
            "region",
            "network",
            "availability",
            "owner",
        )
        proof(z)
        keys = z["nodes"]
        require(
            isinstance(keys, list)
            and keys
            and len(set(keys)) == len(keys)
            and set(keys) <= nodes.keys(),
            "invalid zone members",
        )
        require(not members.intersection(keys), "component in two zones")
        members.update(keys)
    exclude = doc.get("exclude", {})
    require(
        isinstance(exclude, dict)
        and all(isinstance(v, str) and v.strip() for v in exclude.values()),
        "exclusions need reasons",
    )
    if zones or exclude:
        require(
            zones
            and not members.intersection(exclude)
            and members | set(exclude) == nodes.keys(),
            "place every component once or explain its exclusion",
        )
    for key, s in records(doc.get("stores", []), "store", True).items():
        require(key in members, "data store must be placed in a zone")
        strings(s, "dataset", "classification", "retention", "recovery", "owner")
        proof(s)
        for mode in ("read", "write"):
            keys = s[mode]
            require(
                isinstance(keys, list) and len(keys) == len(set(keys)),
                "bad store access list",
            )
            for k in keys:
                require(
                    k in edges and key in (edges[k]["from"], edges[k]["to"]),
                    "store access edge does not touch store",
                )
        if not s["read"] or not s["write"]:
            strings(s, "gap")
    for flow in records(doc.get("flows", []), "flow", True).values():
        strings(flow, "name", "trigger", "outcome")
        proof(flow)
        for step in records(flow["steps"], "step").values():
            strings(step, "edge", "action", "input", "output", "check", "failure")
            require(step["edge"] in edges, "unknown functional connection")
            require(
                type(step.get("reverse", False)) is bool
                and (not step.get("reverse") or edges[step["edge"]].get("both")),
                "reverse step needs a two-way connection",
            )
    for pipe in records(doc.get("pipelines", []), "pipeline", True).values():
        strings(pipe, "name", "trigger", "artifact", "scope")
        proof(pipe)
        if "icon" in pipe:
            require(pipe["icon"] in svgkit.icon_names(), "unknown pipeline icon")
        for stage in records(pipe["stages"], "stage").values():
            strings(
                stage,
                "name",
                "kind",
                "target",
                "action",
                "verify",
                "rollback",
                "result",
            )
            proof(stage)
            require(
                stage["kind"]
                in ("build", "test", "deploy", "publish", "review", "verify"),
                "invalid stage kind",
            )
            require(
                stage["result"]
                in (
                    "succeeded",
                    "failed",
                    "blocked",
                    "pending",
                    "unknown",
                    "planned",
                    "example",
                ),
                "invalid stage result",
            )
            if stage["kind"] in ("deploy", "publish"):
                strings(stage, "environment", "group", "config")
            if stage["result"] == "example":
                require(
                    stage["status"] == "example", "synthetic stage needs example status"
                )
            if stage["result"] in ("succeeded", "failed", "blocked", "pending"):
                require(stage["status"] == "observed", "stage result requires evidence")
                strings(stage, "run")
            if not stage["gates"] and stage["kind"] in ("deploy", "publish"):
                require(
                    False,
                    "deployment and publication stages require gate information, even if unverified",
                )
            for g in records(stage["gates"], "gate", True).values():
                strings(g, "name", "type", "owner", "criteria", "decision")
                proof(g)
                require(
                    g["type"] in ("manual", "automatic", "unverified"),
                    "invalid gate type",
                )
                d = g["decision"]
                require(
                    d
                    in (
                        "approved",
                        "rejected",
                        "passed",
                        "failed",
                        "pending",
                        "unknown",
                        "example",
                    ),
                    "invalid gate decision",
                )
                if d in ("approved", "rejected"):
                    require(g["type"] == "manual", "only a manual decision can approve")
                if d in ("passed", "failed"):
                    require(g["type"] == "automatic", "only a check can pass")
                if d == "example":
                    require(
                        g["status"] == "example",
                        "synthetic decision requires example status",
                    )
                if d not in ("unknown", "example") and not (
                    d == "pending"
                    and g["status"] == "example"
                    and stage["status"] == "example"
                ):
                    require(
                        g["status"] == "observed", "gate decision requires observation"
                    )
                    strings(g, "run", "evidence")
                    require(
                        stage.get("run") == g["run"], "gate must match the stage run"
                    )
                    if d in ("approved", "rejected"):
                        strings(g, "decidedBy")
                if g["type"] == "unverified":
                    require(d == "unknown", "unverified gate has no decision")
                if d in ("failed", "rejected", "pending"):
                    require(stage["result"] != "succeeded", "stage conflicts with gate")
    require(
        any(doc.get(k) for k in ("zones", "flows", "pipelines")),
        "empty engineering section",
    )


def proof(x):
    return " · ".join(s for s in [x["status"], x.get("asOf"), x.get("source")] if s)


def pages(m):
    """Cards use fixed coordinates and pre-wrapped lines. The registers retain complete text."""
    doc = m.get("engineering", {})
    nodes = {n["id"]: n for n in m["nodes"]}
    edges = {e["id"]: e for e in m["edges"]}
    nums = {k: i + 1 for i, k in enumerate(edges)}
    zones = doc.get("zones", [])
    placement = {k: z for z in zones for k in z["nodes"]}
    out = []

    def page(kind, key, name, note, heads, widths):
        item = {
            "kind": kind,
            "id": "_" + kind + "_" + key,
            "name": name,
            "note": note,
            "heads": heads,
            "widths": widths,
            "rows": [],
            "boxes": [],
            "links": [],
            "height": 16,
            "width": 1200,
        }
        out.append(item)
        return item

    def box(p, key, x, y, w, lines, style="plain", parent=None, ref=None, icon=None):
        # Preserve complete identifiers while making long names and descriptions wrap.
        fragments = []
        offset = 12
        for role, value in lines:
            size = {"title": 16, "label": 13, "body": 14}[role]
            capacity = int((w - 36 - (34 if icon else 0)) / (size * 0.59))
            for line in textwrap.wrap(
                value, width=max(8, capacity), break_on_hyphens=False
            ):
                fragments.append(
                    {"role": role, "text": line, "y": offset, "size": size}
                )
                offset += size + 5
            offset += 3
        b = {
            "key": key,
            "x": x,
            "y": y,
            "w": w,
            "h": offset + 9,
            "lines": fragments,
            "style": style,
            "parent": parent,
            "ref": ref,
            "icon": icon,
            "content": lines,
        }
        p["boxes"].append(b)
        p["height"] = max(p["height"], y + b["h"] + 18)
        return b

    def link(p, a, b, across=False):
        p["links"].append({"start": a["key"], "end": b["key"], "across": across})

    def phase(p, i, left, center, right, previous, ref=None, symbol=None):
        y = p["height"] + (22 if i else 0)
        a = box(p, "step" + str(i), 18, y, 320, left, "focus", ref=ref, icon=symbol)
        b = box(p, "check" + str(i), 390, y, 380, center)
        c = box(p, "exit" + str(i), 822, y, 360, right, "shade")
        h = max(a["h"], b["h"], c["h"])
        for obj in (a, b, c):
            obj["h"] = h
        link(p, a, b, True)
        link(p, b, c, True)
        if previous:
            link(p, previous, a)
        return a

    if zones:
        note = "Each band groups components by placement. Availability and network boundaries are recorded separately."
        p = page(
            "infra",
            "placement",
            "Resource groups and zones",
            note,
            [
                "Zone and owner",
                "Account and resource group",
                "Region and availability",
                "Network and scope",
                "Evidence",
            ],
            [210, 300, 255, 390, 300],
        )
        for z in zones:
            y = p["height"]
            header = (
                z["environment"]
                + "  /  "
                + z["account"]
                + "  /  "
                + z["group"]
                + "  /  "
                + z["region"]
            )
            band = box(
                p,
                "z_" + z["id"],
                16,
                y,
                1168,
                [
                    ("label", header),
                    ("title", z["name"]),
                    ("body", z["network"] + "  ·  " + z["availability"]),
                ],
                "shade",
            )
            top = y + band["h"]
            for start in range(0, len(z["nodes"]), 3):
                cards = []
                for j, k in enumerate(z["nodes"][start : start + 3]):
                    n = nodes[k]
                    facts = [n.get("size"), n.get("scale")]
                    data = [
                        ("title", n["name"]),
                        ("body", n.get("resource") or n.get("tech") or n["zone"]),
                        ("label", " · ".join(x for x in facts if x) or n["status"]),
                    ]
                    cards.append(
                        box(
                            p,
                            "n_" + k,
                            32 + j * 384,
                            top,
                            368,
                            data,
                            "plain",
                            band["key"],
                            k,
                            n.get("icon", "g-server"),
                        )
                    )
                height = max(c["h"] for c in cards)
                for c in cards:
                    c["h"] = height
                top += height + 14
            band["h"] = top - y
            p["height"] = top + 16
            p["rows"].append(
                [
                    z["name"] + " · " + z["owner"],
                    z["environment"] + " · " + z["account"] + " · " + z["group"],
                    z["region"] + " · " + z["availability"],
                    z["network"],
                    proof(z),
                ]
            )
        if doc.get("exclude"):
            p["note"] += (
                " Outside the map — "
                + ", ".join(
                    nodes[k]["name"] + " (" + v + ")" for k, v in doc["exclude"].items()
                )
                + "."
            )
    if zones:
        crossings = {}
        for e in edges.values():
            a, b = placement.get(e["from"]), placement.get(e["to"])
            if a and b and a != b:
                crossings.setdefault((a["id"], b["id"]), []).append(e)
        if crossings:
            # For a shared runtime, draw the entire system together without crossing any other zone.
            # Never drop a lateral link to make the topology fit this shape.
            hubs = set.intersection(*(set(pair) for pair in crossings))
            if (
                len(hubs) == 1
                and len(zones) >= 3
                and set().union(*crossings) == {z["id"] for z in zones}
            ):
                hub = next(z for z in zones if z["id"] in hubs)
                chart = page(
                    "infra",
                    "topology",
                    "System topology",
                    "Arrows show which zone initiates a call. Numbers refer to the connection register. Select a runtime component for details. Use Resource groups and zones for the complete placement inventory.",
                    [
                        "Boundary",
                        "Environment and account",
                        "Group and region",
                        "Components",
                        "Availability",
                    ],
                    [230, 250, 300, 365, 285],
                )
                out.insert(0, out.pop())
                band = box(
                    chart,
                    "hub",
                    16,
                    16,
                    488,
                    [
                        (
                            "label",
                            hub["environment"]
                            + " · "
                            + hub["account"]
                            + " · "
                            + hub["region"],
                        ),
                        ("title", hub["name"]),
                        ("body", hub["group"]),
                        ("body", hub["network"]),
                        ("body", hub["availability"]),
                    ],
                    "shade",
                )
                end = band["y"] + band["h"]
                for k in hub["nodes"]:
                    n = nodes[k]
                    b = box(
                        chart,
                        "n_" + k,
                        30,
                        end,
                        460,
                        [
                            ("title", n["name"]),
                            ("body", n.get("resource", n["zone"])),
                            (
                                "label",
                                " · ".join(
                                    x for x in [n.get("size"), n.get("scale")] if x
                                )
                                or n["zone"],
                            ),
                        ],
                        "plain",
                        "hub",
                        k,
                        n.get("icon", "g-server"),
                    )
                    end += b["h"] + 12
                y = 16
                for z in zones:
                    resources = " · ".join(
                        nodes[k].get("resource") or nodes[k]["name"] for k in z["nodes"]
                    )
                    chart["rows"].append(
                        [
                            z["name"],
                            z["environment"] + " · " + z["account"],
                            z["group"] + " · " + z["region"],
                            resources,
                            z["availability"],
                        ]
                    )
                    if z == hub:
                        continue
                    forward = crossings.get((hub["id"], z["id"]), [])
                    backward = crossings.get((z["id"], hub["id"]), [])
                    ids = ", ".join(
                        str(i)
                        for i in sorted(nums[e["id"]] for e in forward + backward)
                    )
                    peer = box(
                        chart,
                        "peer_" + z["id"],
                        662,
                        y,
                        520,
                        [
                            (
                                "label",
                                z["environment"]
                                + " · "
                                + z["region"]
                                + " · "
                                + z["group"],
                            ),
                            ("title", z["name"]),
                            ("body", resources),
                            ("body", z["availability"]),
                            ("label", "Connections " + ids),
                        ],
                        "plain",
                        icon=nodes[z["nodes"][0]].get("icon", "g-server"),
                    )
                    chart["links"].append(
                        {
                            "start": "hub",
                            "end": peer["key"],
                            "across": True,
                            "direction": "both"
                            if forward and backward
                            else "out"
                            if forward
                            else "in",
                        }
                    )
                    y += peer["h"] + 14
                band["h"] = max(y - 14, end) - 16
                chart["height"] = band["h"] + 32
            cross = page(
                "infra",
                "routes",
                "Connections between zones",
                "Arrows point from the initiating zone to its dependency. Numbers match the system diagrams. The register includes return traffic and calls within each zone.",
                [
                    "Connection",
                    "Caller",
                    "Destination",
                    "Transport and identity",
                    "Purpose",
                ],
                [245, 245, 245, 315, 390],
            )
            for i, es in enumerate(crossings.values()):
                y = cross["height"]
                f = placement[es[0]["from"]]
                t = placement[es[0]["to"]]

                def side(zone, field, es=es):
                    services = list(dict.fromkeys(nodes[e[field]]["name"] for e in es))
                    return [
                        ("label", zone["name"]),
                        ("title", zone["group"]),
                        ("body", " · ".join(services)),
                    ]

                a = box(cross, "from" + str(i), 18, y, 335, side(f, "from"))
                b = box(
                    cross,
                    "via" + str(i),
                    405,
                    y,
                    390,
                    [("label", "CONNECTIONS")]
                    + [("body", str(nums[e["id"]]) + " · " + e["name"]) for e in es],
                    "focus",
                )
                c = box(cross, "to" + str(i), 847, y, 335, side(t, "to"))
                h = max(a["h"], b["h"], c["h"])
                for part in (a, b, c):
                    part["h"] = h
                link(cross, a, b, True)
                link(cross, b, c, True)
                for e in es:
                    cross["rows"].append(
                        [
                            str(nums[e["id"]]) + " · " + e["name"],
                            nodes[e["from"]]["name"],
                            nodes[e["to"]]["name"],
                            e["protocol"] + " · " + e["auth"],
                            e["detail"],
                        ]
                    )

    configured = [n for n in nodes.values() if n.get("settings")]
    if configured:
        p = page(
            "infra",
            "settings",
            "Service settings and evidence",
            "Each service lists features by state. Read the evidence and date alongside each setting. A configured feature may still need runtime verification.",
            ["Service", "Scope", "Feature", "State", "Evidence"],
            [225, 290, 260, 155, 370],
        )
        for i, n in enumerate(configured):
            z = placement.get(n["id"], {})
            scope = z.get("group", n["zone"])
            y = p["height"]
            band = box(
                p,
                "settings" + str(i),
                16,
                y,
                1168,
                [
                    ("title", n["name"] + "   /   " + n.get("resource", n["zone"])),
                    (
                        "body",
                        " · ".join(
                            x
                            for x in [scope, z.get("region"), z.get("availability")]
                            if x
                        ),
                    ),
                ],
                "shade",
                ref=n["id"],
                icon=n.get("icon", "g-server"),
            )
            top = y + band["h"]
            for j, setting in enumerate(n["settings"]):
                p["rows"].append(
                    [
                        n["name"],
                        scope,
                        setting["name"],
                        setting["state"],
                        proof(setting),
                    ]
                )
                if j % 3 == 0:
                    row = []
                row.append(
                    box(
                        p,
                        "flag" + str(i) + "_" + str(j),
                        32 + (j % 3) * 384,
                        top,
                        368,
                        [
                            (
                                "label",
                                setting["state"].upper()
                                + "   /   "
                                + setting["status"]
                                + (
                                    " · " + setting["asOf"][:10]
                                    if setting.get("asOf")
                                    else ""
                                ),
                            ),
                            ("title", setting["name"]),
                        ],
                        "focus" if setting["state"] == "enabled" else "plain",
                        band["key"],
                    )
                )
                if j % 3 == 2 or j == len(n["settings"]) - 1:
                    h = max(b["h"] for b in row)
                    for b in row:
                        b["h"] = h
                    top += h + 14
            band["h"] = top - y
            p["height"] = top + 16

    def endpoint(k, mode):
        e = edges[k]
        return (
            f"{nums[k]} · " + nodes[e["to"] if e["from"] == mode else e["from"]]["name"]
        )

    if doc.get("stores"):
        p = page(
            "data",
            "access",
            "Data ownership and access",
            "Read each row from writers through the data store to readers. Numbers identify connections in the register. Missing paths are explicitly marked.",
            [
                "Store and owner",
                "Data and classification",
                "Retention",
                "Recovery",
                "Evidence",
            ],
            [260, 340, 240, 340, 305],
        )
        for s in doc["stores"]:
            k = s["id"]
            n = nodes[k]
            z = placement[k]
            y = p["height"]

            def access(mode, s=s, k=k):
                return [("body", endpoint(key, k)) for key in s[mode]] or [
                    ("body", s["gap"])
                ]

            a = box(
                p, "writers_" + k, 18, y, 308, [("label", "WRITE")] + access("write")
            )
            b = box(
                p,
                "store_" + k,
                376,
                y,
                448,
                [
                    ("label", z["name"] + " · " + z["region"]),
                    ("title", n["name"]),
                    ("body", n.get("resource", n["zone"]) + " · " + s["dataset"]),
                    ("body", z["group"]),
                    ("body", z["availability"]),
                ],
                "focus",
                ref=k,
                icon=n.get("icon", "g-server"),
            )
            c = box(
                p, "readers_" + k, 874, y, 308, [("label", "READ")] + access("read")
            )
            h = max(a["h"], b["h"], c["h"])
            for part in (a, b, c):
                part["h"] = h
            if s["write"]:
                link(p, a, b, True)
            if s["read"]:
                link(p, b, c, True)
            p["rows"].append(
                [
                    n["name"] + " · " + s["owner"],
                    s["dataset"] + " · " + s["classification"],
                    s["retention"],
                    s["recovery"],
                    proof(s),
                ]
            )
    for f in doc.get("flows", []):
        p = page(
            "flows",
            f["id"],
            f["name"],
            f["trigger"] + " → " + f["outcome"] + " · " + proof(f),
            ["Step and connection", "Input", "Output", "Protocol and access", "Source"],
            [260, 285, 285, 280, 320],
        )
        prev = None
        for i, s in enumerate(f["steps"]):
            key = s["edge"]
            e = edges[key]
            a, b = e["from"], e["to"]
            if s.get("reverse"):
                a, b = b, a
            path = nodes[a]["name"] + " → " + nodes[b]["name"]
            number = f"{i + 1:02}   /   Connection {nums[key]}"
            prev = phase(
                p,
                i,
                [("label", number), ("title", s["action"]), ("body", path)],
                [("label", "CHECK"), ("title", s["check"]), ("body", s["output"])],
                [("label", "EXCEPTION OR ALTERNATE PATH"), ("body", s["failure"])],
                prev,
                key,
                nodes[a].get("icon", "g-server"),
            )
            p["rows"].append(
                [
                    number + " · " + s["action"],
                    s["input"],
                    s["output"],
                    e["protocol"] + " · " + e["auth"],
                    proof(e),
                ]
            )
    pipes = doc.get("pipelines", [])
    if pipes:
        chart = page(
            "release",
            "overview",
            "Pipelines and release environments",
            "Each boundary represents one release path. Follow the numbered stages from left to right. Only labeled environments are deployment targets. Unknown means no decision was verified.",
            ["Pipeline", "Scope", "Trigger", "Artifact", "Source"],
            [246, 350, 215, 260, 300],
        )
        chart["id"] = "_pipelines"
        for pi, pipe in enumerate(pipes):
            chart["rows"].append(
                [
                    pipe["name"],
                    pipe["scope"],
                    pipe["trigger"],
                    pipe["artifact"],
                    proof(pipe),
                ]
            )
            for start in range(0, len(pipe["stages"]), 3):
                run = pipe["stages"][start : start + 3]
                y = chart["height"]
                band = box(
                    chart,
                    "path" + str(pi) + "_" + str(start),
                    16,
                    y,
                    1168,
                    [
                        ("title", pipe["name"] + (" · continued" if start else "")),
                        ("body", pipe["trigger"] + "  /  " + pipe["artifact"]),
                        ("label", pipe["scope"]),
                    ],
                    "shade",
                    icon=pipe.get("icon", "g-gear"),
                )
                top = y + band["h"]
                items = []
                stepwidth = (1134 - 30 * (len(run) - 1)) // len(run)
                for j, stage in enumerate(run):
                    env = stage.get("environment")
                    info = [
                        (
                            "label",
                            f"{start + j + 1:02}   /   "
                            + stage["kind"].upper()
                            + "   ·   "
                            + stage["result"],
                        ),
                        ("title", (env + "  /  " if env else "") + stage["name"]),
                        ("body", stage["target"]),
                    ]
                    if env:
                        info.append(("body", stage["group"]))
                    for gate in stage["gates"]:
                        info.extend(
                            [
                                ("label", gate["name"] + " · " + gate["decision"]),
                                ("body", gate["owner"]),
                            ]
                        )
                    items.append(
                        box(
                            chart,
                            band["key"] + "_" + str(j),
                            32 + j * (stepwidth + 30),
                            top,
                            stepwidth,
                            info,
                            "focus" if env else "plain",
                            band["key"],
                        )
                    )
                h = max(b["h"] for b in items)
                for j, b in enumerate(items):
                    b["h"] = h
                    if j:
                        link(chart, items[j - 1], b, True)
                band["h"] = top - y + h + 18
                chart["height"] = y + band["h"] + 18
    for pipe in pipes:
        note = (
            pipe["scope"]
            + " · "
            + pipe["trigger"]
            + " · "
            + pipe["artifact"]
            + " · "
            + proof(pipe)
        )
        p = page(
            "release",
            pipe["id"],
            pipe["name"],
            note,
            [
                "Stage and target",
                "Configuration and recovery",
                "Gate and owner",
                "Decision and evidence",
                "Stage evidence",
            ],
            [265, 350, 280, 335, 310],
        )
        prev = None
        for i, s in enumerate(pipe["stages"]):
            left = [
                (
                    "label",
                    f"{i + 1:02}   /   " + s["kind"].upper() + " · " + s["result"],
                ),
                ("title", s["name"]),
                ("body", s["target"]),
            ]
            if s.get("environment"):
                left.append(("body", s["environment"] + " · " + s["group"]))
            center = [("label", "GATES AND CHECKS")]
            if not s["gates"]:
                center.append(("body", "No entry check documented."))
                p["rows"].append(
                    [
                        s["name"] + " · " + s["target"],
                        s["rollback"],
                        "No check documented",
                        "Unknown",
                        proof(s),
                    ]
                )
            for g in s["gates"]:
                decision = (
                    "example pending"
                    if g["status"] == "example" and g["decision"] == "pending"
                    else g["decision"]
                )
                center.extend(
                    [
                        ("title", g["name"] + " · " + decision),
                        ("body", g["owner"] + " · " + g["criteria"]),
                    ]
                )
                evidence = " · ".join(
                    x
                    for x in [
                        decision,
                        g.get("decidedBy"),
                        g.get("run"),
                        g.get("evidence"),
                        proof(g),
                    ]
                    if x
                )
                p["rows"].append(
                    [
                        s["name"] + " · " + s["target"],
                        " · ".join(x for x in [s.get("config"), s["rollback"]] if x),
                        g["name"] + " · " + g["type"] + " · " + g["owner"],
                        evidence,
                        proof(s) + (" · " + s["run"] if s.get("run") else ""),
                    ]
                )
            prev = phase(
                p,
                i,
                left,
                center,
                [
                    ("label", "ACTION AND VALIDATION"),
                    ("title", s["action"]),
                    ("body", s["verify"]),
                    ("label", "ON FAILURE"),
                    ("body", s["rollback"]),
                ],
                prev,
                symbol=pipe.get("icon", "g-gear"),
            )
    return out
