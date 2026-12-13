#!/usr/bin/env python3
"""Exercise generated readers offline. Optional mxGraph round-trip uses a trusted local mxClient.js."""

import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from architecture import load, render, require
from engineering import pages
from playwright.sync_api import sync_playwright


def verify_xml(xml, m):
    diagrams = ET.fromstring(xml).findall("diagram")
    require(
        len(diagrams) == len(m["views"]) + len(pages(m)) + 1 + bool(m["edges"]),
        "page count mismatch",
    )
    for drawing, diagram in zip(pages(m), diagrams[len(m["views"]) :]):
        require(diagram.get("id") == drawing["id"], "engineering page mismatch")
        cells = diagram.findall("mxGraphModel/root/mxCell")
        by_id = {c.get("id"): c for c in cells}
        require(len(by_id) == len(cells), "duplicate engineering ID")
        for box in drawing["boxes"]:
            require(
                by_id[box["key"]].get("parent") == (box["parent"] or "1"),
                "group mismatch",
            )
        for i, link in enumerate(drawing["links"]):
            c = by_id["_line" + str(i)]
            require(
                c.get("source") == link["start"] and c.get("target") == link["end"],
                "engineering connector mismatch",
            )
    for diagram, v in zip(diagrams, m["views"]):
        cells = diagram.findall("mxGraphModel/root/mxCell")
        vertices = {
            c.get("id")
            for c in cells
            if c.get("vertex") == "1"
            and c.get("parent") == "1"
            and not c.get("id").startswith("_")
        }
        expected = {k for row in v["grid"] for k in row if k}
        require(
            vertices == expected and diagram.get("id") == v["id"],
            "native node mismatch",
        )
        edges = {
            c.get("id"): (c.get("source"), c.get("target"))
            for c in cells
            if c.get("edge") == "1" and not c.get("id").startswith("_")
        }
        require(
            edges
            == {
                e["id"]: (e["from"], e["to"])
                for e in m["edges"]
                if e["id"] in v["edges"]
            },
            "connection mismatch",
        )
        for k in edges:
            badge = diagram.find(f".//mxCell[@id='{k}.badge']")
            require(
                badge is not None
                and badge.get("parent") == k
                and "shape=ellipse" in badge.get("style", ""),
                "missing attached badge",
            )
        require(len({c.get("id") for c in cells}) == len(cells), "duplicate XML ID")


def mxcheck(browser, xml, client):
    p = browser.new_page()
    p.route("**/*", lambda r: r.abort())
    p.evaluate("()=>{window.mxLoadResources=false;window.mxLoadStylesheets=false}")
    p.add_script_tag(path=str(client.resolve()))
    p.evaluate(
        """xml=>{
     const doc=mxUtils.parseXml(xml);
     for(const node of doc.querySelectorAll('mxGraphModel')){
       const model=new mxGraphModel();
       const page=mxUtils.parseXml(mxUtils.getXml(node));new mxCodec(page).decode(page.documentElement,model);
       const copy=new mxCodec().encode(model);
       const edges=n=>Array.from(n.querySelectorAll('mxCell[edge]'),c=>[c.id,c.getAttribute('source'),c.getAttribute('target')]).sort();
       if(JSON.stringify(edges(copy))!==JSON.stringify(edges(node))) throw Error('mxGraph changed links');
       for (const cell of node.querySelectorAll('mxCell[vertex]')){
        const v=model.getCell(cell.id);
        if(!v || !v.vertex || (v.value||'')!==(cell.getAttribute('value')||'') || v.geometry.width<=0) throw Error('mxGraph lost node '+cell.id);
       }
     }
    }""",
        xml,
    )
    p.close()
    print("mxGraph native decode and encode passed")


def exercise(p, f, m, dirpath, embedded):
    def click(act):
        f.locator('[data-act="' + act + '"]').first.click()

    def tab(k):
        f.locator('[data-page="' + k + '"]').click()

    for width in (1440, 736, 375):
        p.set_viewport_size({"width": width, "height": 940})
        for mode in ("dark", "light"):
            f.locator('[data-mode="' + mode + '"]').click()
            require(
                f.locator("html").get_attribute("data-theme") == mode, "theme mismatch"
            )
            require(
                f.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+1"),
                "page overflow",
            )
        if width < 820:
            click("expand")
        for i, v in enumerate(m["views"]):
            if len(m["views"]) > 1:
                f.locator("#view").select_option(str(i))
            require(f.locator(".map svg:visible").count() == 1, "missing visible map")
            require(f.locator(".map .wire").count() == len(v["edges"]), "missing wires")
            faults = f.evaluate("""()=>[...document.querySelectorAll('.map .node text')].filter(t=>{
               const b=t.getBBox(); const z=t.classList.contains('zone-name');
               return b.x<(z?-136:-128)||b.x+b.width>(z?84:128)||parseFloat(getComputedStyle(t).fontSize)*t.getScreenCTM().a<11
            }).map(t=>t.textContent)""")
            require(not faults, f"shorten labels in {v['id']}: {faults}")
            require(
                f.locator(".map .wire .badge").count() == len(v["edges"]),
                "numbered circles missing",
            )
            if v["edges"]:
                require(f.locator(".map .legend").count() == 1, "legend missing")
            require(
                f.locator("#panel tbody tr").count() == len(v["edges"]),
                "inline ledger mismatch",
            )
            f.locator(".map .node").first.press("Enter")
            require(f.locator("#inspect h3").count(), "node selection failed")
        if width < 820:
            click("expand")
    if m.get("translations"):
        click("language")
        require(
            f.locator("#title").text_content()
            == m["translations"].get(m["title"], m["title"]),
            "language switch",
        )
        click("language")
    p.set_viewport_size({"width": 1440, "height": 950})
    for kind in ("infra", "data", "flows", "release"):
        subset = [d for d in pages(m) if d["kind"] == kind]
        if not subset:
            continue
        tab(kind)
        for i, d in enumerate(subset):
            if len(subset) > 1:
                f.locator("#chapter").select_option(str(i))
            require(
                f.locator(".atlas .frame").count() == len(d["boxes"]),
                "missing diagram components",
            )
            require(
                f.locator("#panel tbody tr").count() == len(d["rows"]),
                "missing engineering evidence",
            )
            require(
                f.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+1"),
                "engineering page overflow",
            )
            p.set_viewport_size({"width": 375, "height": 850})
            require(
                f.locator(".compact-row:visible").count() > 0,
                "missing compact engineering diagram",
            )
            require(
                f.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+1"),
                "mobile engineering overflow",
            )
            p.set_viewport_size({"width": 1440, "height": 950})
            bad = f.evaluate("""()=>[...document.querySelectorAll('.atlas text')].filter(t=>{
                const b=t.getBBox(),rect=t.parentNode.querySelector('.frame').getBBox();
                return b.x<0||b.y<0||b.x+b.width>rect.width-4||b.y+b.height>rect.height
            }).map(t=>t.textContent)""")
            require(not bad, f"engineering label overflow in {d['name']}: {bad}")
        if f.locator(".atlas [data-key]").count():
            f.locator(".atlas [data-key]").first.press("Enter")
            require(
                f.locator("#inspect h3").count() == 1, "missing engineering reference"
            )
    tab("links")
    rows = f.locator("tbody tr")
    require(rows.count() == len(m["edges"]), "missing table rows")
    for i, e in enumerate(m["edges"]):
        require(
            rows.nth(i).locator("button").get_attribute("data-key") == e["id"]
            and e["detail"] in rows.nth(i).text_content(),
            "edge row mismatch",
        )
    if m.get("scenarios"):
        tab("replay")
        for i, s in enumerate(m["scenarios"]):
            f.locator("#case").select_option(str(i))
            a = s["runs"][0]["steps"][0]
            at = (a["t0"] + a["t1"]) / 2
            f.locator("#seek").evaluate(
                "(el,t)=>{el.value=t;el.dispatchEvent(new Event('input',{bubbles:true}))}",
                at,
            )
            require(
                f.locator('.wire[data-focus="' + a["edge"] + '"].on .dot').count() >= 1,
                "missing playback position",
            )
            click("next")
            click("prev")
            click("reset")
            if i == 0:
                click("play")
                f.wait_for_function("()=>+document.querySelector('#seek').value>0")
                if f.locator("[data-act=play]").text_content() == "Pause":
                    click("play")
                click("reset")
            f.locator("#seek").evaluate(
                "el=>{el.value=el.max;el.dispatchEvent(new Event('input',{bubbles:true}))}"
            )
            for j, r in enumerate(s["runs"]):
                lane = f.locator(".lane").nth(j)
                require(
                    lane.locator(".answer").text_content().endswith(r["answer"]),
                    "missing final answer",
                )
                require(
                    lane.locator(".history .step").count() == len(r["steps"]),
                    "missing calls",
                )
                require(
                    r["steps"][-1]["got"] in lane.locator(".history").text_content(),
                    "missing result",
                )
        click("reset")
    if m.get("costs"):
        tab("cost")
        for i, c in enumerate(m["costs"]):
            if len(m["costs"]) > 1:
                f.locator("#profile").select_option(str(i))
            for k in ("once", "monthly"):
                lines = [l for l in c["lines"] if l["period"] == k]
                if not lines:
                    continue
                total = sum(l["qty"] / l["per"] * (l["rate"] or 0) for l in lines)
                key = "Monthly" if k == "monthly" else "One-time"
                text = (
                    f.locator("#total .summary > div")
                    .filter(has_text=key)
                    .text_content()
                )
                require(
                    ("partial" in text) == any(l["rate"] is None for l in lines),
                    "unpriced flag",
                )
                observed = (
                    text.split(c["currency"] + " ")[-1].replace(",", "").lstrip("<")
                )
                require(
                    abs(float(observed) - total) <= max(1e-6, total * 1e-12),
                    "cost mismatch",
                )
            field = f.locator("[data-field=qty]").first
            field.fill("0")
            require(field.get_attribute("aria-invalid") == "false", "zero rejected")
            field.fill("1")
            require(
                field.get_attribute("aria-invalid") == "false", "valid input rejected"
            )
            rate = f.locator("[data-field=rate]").first
            rate.fill("")
            require(
                "partial" in f.locator("#total").text_content(), "blank treated as free"
            )
            field.fill("-1")
            require(
                field.get_attribute("aria-invalid") == "true", "bad inputs accepted"
            )
            click("restore")
    tab("review")
    require(
        f.locator("#panel tbody tr").count() >= len(m["nodes"]), "node evidence missing"
    )
    f.evaluate("()=>dispatchEvent(new Event('beforeprint'))")
    p.emulate_media(media="print")
    require(
        f.locator(".print .map svg:visible").count() == len(m["views"])
        and f.locator(".print .atlas .frame").count()
        == sum(len(x["boxes"]) for x in pages(m)),
        "print map missing",
    )
    require(
        f.locator(".print .answer:visible").count()
        == sum(len(s["runs"]) for s in m.get("scenarios", [])),
        "print run missing",
    )
    f.evaluate("()=>dispatchEvent(new Event('afterprint'))")
    p.emulate_media(media="screen")
    if not embedded:
        with p.expect_download() as dl:
            click("download")
        require(
            Path(dl.value.path()).read_bytes()
            == (dirpath / "architecture.drawio").read_bytes(),
            "download mismatch",
        )


def run(folder, mxclient=None):
    m = load(folder / "model.json")
    for name, data in render(m).items():
        if name != "model.json":
            require((folder / name).read_bytes() == data.encode(), f"stale {name}")
    xml = (folder / "architecture.drawio").read_text()
    verify_xml(xml, m)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        if mxclient:
            mxcheck(browser, xml, mxclient)
        for embedded in [False, True]:
            p = browser.new_page(reduced_motion="reduce")
            p.set_default_timeout(5000)
            errors = []
            p.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
            p.route(re.compile("^https?://"), lambda r: r.abort())
            if embedded:
                p.set_content(
                    '<style>body{margin:0}iframe{display:block;width:100%;height:920px;border:0}</style><iframe sandbox="allow-scripts"></iframe>'
                )
                p.locator("iframe").evaluate(
                    "(el,src)=>el.srcdoc=src", (folder / "artifact.html").read_text()
                )
                p.frame_locator("iframe").locator("#arch3 nav button").first.wait_for()
                f = p.frames[-1]
            else:
                p.goto((folder / "index.html").resolve().as_uri())
                f = p
            exercise(p, f, m, folder, embedded)
            require(not errors, str(errors))
            print(
                "PASS",
                "sandbox" if embedded else "standalone",
                len(m["views"]),
                "views",
                len(m.get("scenarios", [])),
                "scenarios",
                len(m.get("costs", [])),
                "cost profiles",
            )
            p.close()
        browser.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--mxclient", type=Path)
    args = ap.parse_args()
    run(args.folder, args.mxclient)
