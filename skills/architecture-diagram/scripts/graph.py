"""Resolve graph anchors against reviewed views. Keep scenario results separate from design intent."""


def resolve(model):
    """Select a stable scene where possible, with explicit per-step fallbacks."""
    config = model.get("graph", {})
    if not isinstance(config, dict) or set(config) - {"view", "flowViews", "resultsSheet", "coreEdges"}:
        raise ValueError("graph accepts view, flowViews, coreEdges and resultsSheet")
    views = model["views"]
    ids = {v["id"]: i for i, v in enumerate(views)}
    home = config.get("view", views[0]["id"])
    if not isinstance(home, str) or home not in ids:
        raise ValueError("unknown graph view")
    if "coreEdges" in config:
        core = config["coreEdges"]
        if (not isinstance(core, list) or not core or not all(isinstance(k, str) for k in core)
                or len(core) != len(set(core)) or not set(core) <= set(views[ids[home]]["edges"])):
            raise ValueError("coreEdges must be unique connections in the opening graph view")
    if type(config.get("resultsSheet", False)) is not bool:
        raise ValueError("resultsSheet must be boolean")
    flows = model.get("engineering", {}).get("flows", [])
    bindings = config.get("flowViews", {})
    if not isinstance(bindings, dict) or set(bindings) - {f["id"] for f in flows}:
        raise ValueError("unknown graph flow")
    preferred = [ids[home]] + [i for i in range(len(views)) if i != ids[home]]
    covered = [set(v["edges"]) for v in views]
    plans = []
    for flow in flows:
        keys = [a["edge"] for a in flow["steps"]]
        if flow["id"] in bindings:
            name = bindings[flow["id"]]
            if not isinstance(name, str) or name not in ids or not set(keys) <= covered[ids[name]]:
                raise ValueError("graph flow view must include every connection in " + flow["id"])
            plans.append([ids[name]] * len(keys))
            continue
        # Keep the current view until a change is needed. Then choose the view
        # covering the longest consecutive interval, breaking ties by preference.
        path = []
        while len(path) < len(keys):
            def span(i):
                return next((j for j in range(len(path), len(keys)) if keys[j] not in covered[i]), len(keys))
            chosen = max(preferred, key=span)
            end = span(chosen)
            if end <= len(path):
                raise ValueError("no scene for flow step " + keys[end])
            path.extend([chosen] * (end - len(path)))
        plans.append(path)
    return {"home": ids[home], "plans": plans}


def result_rows(model):
    """One editable row per supplied run. Explicit opt-in for sharing results."""
    if not model.get("graph", {}).get("resultsSheet"):
        return []
    numbers = {e["id"]: i for i, e in enumerate(model["edges"], 1)}
    rows = []
    for scenario in model.get("scenarios", []):
        for run in scenario["runs"]:
            steps = " → ".join(str(numbers[a["edge"]]) + (" (return)" if a.get("reverse") else "")
                               for a in run["steps"])
            refs = dict.fromkeys([*run.get("refs", []), *(str(a["evidence"]) for a in run["steps"] if a.get("evidence"))])
            rows.append([
                scenario["name"] + " · " + run["name"],
                scenario["question"],
                steps + " · " + str(run["total"]) + " s",
                " · ".join(filter(None, [run["answer"], run.get("result")])),
                " · ".join([scenario["basis"], *refs]),
            ])
    return rows
