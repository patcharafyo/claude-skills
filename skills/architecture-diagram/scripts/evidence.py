#!/usr/bin/env python3
"""Read-only discovery, deployed inventory checks and model comparisons."""

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

from architecture import load, require, strings, validate

# Positive matches only. Never print env blocks, literal URLs, source lines or headers.
PATTERNS = [
    ("azure resource", r"""^\s*resource\s+(\w+)\s+'([\w./-]+)@"""),
    ("container port", r"^\s*(?:EXPOSE\s+|targetPort\s*:\s*)(\d+)\b"),
    ("service port", r"\b(?:targetPort|containerPort):\s*(\d+)\b"),
    (
        "route",
        r"""(?:@\w+\.(?:get|post|put|patch|delete|route)\(|\bRoute\()\s*f?["']([/{}\w.-]+)["']""",
    ),
    ("compose service", r"^  ([a-zA-Z0-9_.-]+):\s*$"),
    ("terraform", r'^\s*resource\s+"([\w-]+)"\s+"([\w-]+)"'),
    ("kubernetes", r"^kind:\s*(Service|Deployment|Job|CronJob|Ingress|StatefulSet)\b"),
]


def discover(root, ref, paths):
    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(root), *args], timeout=45
        ).decode(errors="replace")

    rev = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()
    results = []
    skipped = []
    for path in paths:
        require(
            re.fullmatch(r"[\w./ -]+", path)
            and not path.startswith(("-", "/"))
            and ".." not in Path(path).parts,
            "use repo-relative paths",
        )
        require(
            path.lower().endswith(
                (".py", ".js", ".ts", ".bicep", ".tf", ".yaml", ".yml")
            )
            or Path(path).name.startswith("Dockerfile"),
            f"unsupported input {path}",
        )
        key = rev + ":" + path
        if int(git("cat-file", "-s", key)) > 2_000_000:
            skipped.append(path)
            continue
        compose = False
        for line, text in enumerate(git("show", key).splitlines(), 1):
            if text and not text[0].isspace() and not text.startswith("#"):
                compose = text.strip() == "services:" and "compose" in path.lower()
            for label, regex in PATTERNS:
                if label == "compose service" and not compose:
                    continue
                match = re.search(regex, text)
                if match:
                    results.append(
                        {
                            "kind": label,
                            "value": " ".join(match.groups()),
                            "source": f"{path}:{line}",
                        }
                    )
                    break
    return {"commit": rev, "candidates": results, "skipped": skipped}


def diff(old, new):
    changes = []

    def walk(key, a, b):
        if a == b:
            return
        if (
            isinstance(a, list)
            and isinstance(b, list)
            and all(isinstance(x, dict) and "id" in x for x in a + b)
        ):
            walk(key, {x["id"]: x for x in a}, {x["id"]: x for x in b})
        elif isinstance(a, dict) and isinstance(b, dict):
            for k in sorted(set(a) | set(b)):
                child = (key + "." if key else "") + k
                if k not in a or k not in b:
                    changes.append(
                        {
                            "item": child,
                            "before": "Present" if k in a else "Absent",
                            "after": "Present" if k in b else "Absent",
                        }
                    )
                else:
                    walk(child, a[k], b[k])
        else:
            changes.append(
                {
                    "item": key,
                    "before": json.dumps(a, ensure_ascii=False),
                    "after": json.dumps(b, ensure_ascii=False),
                }
            )

    walk(
        "",
        {k: v for k, v in old.items() if k != "changes"},
        {k: v for k, v in new.items() if k != "changes"},
    )
    return changes


def verify(m, snapshot):
    strings(snapshot, "asOf", "environment")
    strings(m, "environment")
    require(m["environment"] == snapshot["environment"], "environment mismatch")
    expected = {n["id"]: n["expect"] for n in m["nodes"] if "expect" in n}
    require(
        expected and all(isinstance(e, dict) and e for e in expected.values()),
        "supply at least one nonempty node.expect",
    )
    checks = []
    for k, properties in expected.items():
        for key, value in properties.items():
            require(
                type(value) in (str, int, float, bool) and value != "",
                "expected values must be nonempty scalars",
            )
            actual = snapshot["resources"].get(k, {}).get(key)
            status = (
                "unknown"
                if actual is None
                else "match"
                if type(actual) == type(value) and actual == value
                else "drift"
            )
            checks.append(
                {
                    "node": k,
                    "field": key,
                    "expected": value,
                    "observed": actual,
                    "status": status,
                }
            )
    return {"asOf": snapshot["asOf"], "environment": m["environment"], "checks": checks}


def azure(m, subscription, group):
    """Read non-secret configuration of explicitly mapped Azure Container Apps and Jobs."""
    strings(m, "environment")
    result = {}
    for node in m["nodes"]:
        if "azure" not in node:
            continue
        resource = node["azure"]
        kind = resource["kind"]
        name = resource["name"]
        require(
            kind in ("jobs", "containerApps") and re.fullmatch("[a-z][a-z0-9-]+", name),
            "invalid Azure resource",
        )
        query = "{name:name,location:location,retries:properties.configuration.replicaRetryLimit,trigger:properties.configuration.triggerType,image:properties.template.containers[0].image,cpu:properties.template.containers[0].resources.cpu,memory:properties.template.containers[0].resources.memory,min:properties.template.scale.minReplicas,max:properties.template.scale.maxReplicas,timeout:properties.configuration.replicaTimeout,port:properties.configuration.ingress.targetPort,revision:properties.latestReadyRevisionName,schedule:properties.configuration.scheduleTriggerConfig.cronExpression,provisioning:properties.provisioningState}"
        args = [
            "az",
            "resource",
            "show",
            "--only-show-errors",
            "--subscription",
            subscription,
            "-g",
            group,
            "--resource-type",
            "Microsoft.App/" + kind,
            "-n",
            name,
            "--query",
            query,
            "-o",
            "json",
        ]
        result[node["id"]] = json.loads(
            subprocess.check_output(args, timeout=120, stderr=subprocess.PIPE)
        )
    require(result, "no mapped Azure resources")
    return {
        "asOf": dt.datetime.now(dt.timezone.utc).isoformat(),
        "environment": m["environment"],
        "resources": result,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("discover")
    d.add_argument("repo")
    d.add_argument("ref")
    d.add_argument("files", nargs="+")
    for name in ["diff", "verify", "azure"]:
        c = sub.add_parser(name)
        c.add_argument("model")
        if name == "azure":
            c.add_argument("--subscription", required=True)
            c.add_argument("--group", required=True)
        else:
            c.add_argument("other")
    a = p.parse_args()
    if a.cmd == "discover":
        out = discover(a.repo, a.ref, a.files)
    else:
        m = validate(load(a.model))
        if a.cmd == "diff":
            out = diff(m, validate(load(a.other)))
        elif a.cmd == "verify":
            out = verify(m, load(a.other))
        else:
            out = azure(m, a.subscription, a.group)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if a.cmd == "verify" and any(x["status"] != "match" for x in out["checks"]):
        sys.exit(2)


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        OSError,
        TypeError,
        AttributeError,
        KeyError,
        subprocess.SubprocessError,
    ) as err:
        sys.exit(f"Evidence error: {err}")
