#!/usr/bin/env python3
"""Exercise generated readers offline. Optional mxGraph round-trip uses a trusted local mxClient.js."""

import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from architecture import load, render, require
from drawio_export import cell_id
from engineering import pages
from graph import result_rows
from playwright.sync_api import sync_playwright


def verify_xml(xml, m):
    diagrams = ET.fromstring(xml).findall("diagram")
    require(
        len(diagrams) == len(m["views"]) + len(pages(m)) + 1 + bool(m["edges"]) + bool(result_rows(m)),
        "page count mismatch",
    )
    if result_rows(m):
        sheet = diagrams[-1]
        require(sheet.get("id") == "_results", "missing result sheet")
        values = {c.get("id"): c.get("value") for c in sheet.iter("mxCell")}
        for i, row in enumerate(result_rows(m), 1):
            for j, value in enumerate(row):
                cell = values[f"_r{i}c{j}"]
                require("".join(cell.split()) == "".join(value.split()), "result cell mismatch")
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
            and "." not in c.get("id")
            and not c.get("id").startswith("_")
        }
        expected = (
            set(v["plan"]["cards"])
            if "plan" in v
            else {k for row in v["grid"] for k in row if k}
        )
        expected = {cell_id(k) for k in expected}
        if "plan" in v:
            by_id = {c.get("id"): c for c in cells}
            frames = {
                f["id"]: "_zone" + str(j) for j, f in enumerate(v["plan"]["frames"])
            }
            for k, item in [
                *((frames[f["id"]], f) for f in v["plan"]["frames"]),
                *v["plan"]["cards"].items(),
            ]:
                require(
                    by_id[cell_id(k)].get("parent")
                    == frames.get(item.get("parent"), "1"),
                    "lost zone membership",
                )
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
                cell_id(e["id"]): (cell_id(e["from"]), cell_id(e["to"]))
                for e in m["edges"]
                if e["id"] in v["edges"]
            },
            "connection mismatch",
        )
        for k in edges:
            raw = k.removeprefix("@")
            badge = diagram.find(f".//mxCell[@id='{raw}.badge']")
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


def exercise_navigation(p, f, m):
    """Verify keyboard and pointer navigation in the file and the embedded reader."""
    def act(name):
        f.locator(f'[data-act="nav-{name}"]:visible').first.click()

    def active(page):
        require(f.locator("#rail-nav [aria-current=page]").count() == 1 and
                f.locator(f'[data-page="{page}"][aria-current=page]').count() == 1,
                f"incorrect sidebar selection for {page}")

    p.set_viewport_size({"width": 1366, "height": 768})
    f.locator(".nav-brand").click()
    active("system")
    require(f.locator(".nav-brand").inner_text().strip() == m.get("appName", m["title"]),
            "reader must identify the project")
    require(f.locator("#panel .diagram .map svg:visible").count() == len(m["views"]),
            "all architecture diagrams must be mounted together")
    require(f.evaluate("""() => {
        const ids = [...document.querySelectorAll("#panel marker")].map(el => el.id);
        return ids.length === new Set(ids).size;
    }"""), "diagrams share arrow marker IDs")
    w = f.locator("#panel").bounding_box()["width"]
    act("toggle")
    require(f.locator("#panel").bounding_box()["width"] > w + 100, "sidebar did not collapse")
    require(not f.locator("#rail .nav-label:visible").count(), "labels remain in collapsed sidebar")
    act("toggle")
    require(f.locator("#diagram-list button").count() == (len(m["views"]) if len(m["views"]) > 1 else 0),
            "incorrect diagram index")
    if len(m["views"]) > 1:
        require(f.locator("#diagram-list").is_visible(), "index should start expanded")
        act("fold")
        require(not f.locator("#diagram-list").is_visible(), "index failed to fold")
        act("fold")
        require(f.locator("#diagram-list small").evaluate_all(
            "els=>els.every(el=>el.offsetHeight<=parseFloat(getComputedStyle(el).lineHeight)+1)"
        ), "wrapped diagram numbers")
        f.locator("#diagram-list button").nth(1).click()
        require(f.locator("#view").input_value() == "1", "diagram index did not open view")
        require(f.locator("[data-sheet]").nth(1).evaluate(
            "el => el.getBoundingClientRect().top < innerHeight"), "jump left target off screen")
        act("toggle")
        require(f.locator("[data-sheet]").nth(1).evaluate(
            "el => el.getBoundingClientRect().top < innerHeight"), "sidebar lost the reading position")
        act("toggle")
        act("back")
        require(f.locator("#view").input_value() == "0", "Back lost initial view")
        act("forward")
        require(f.locator("#view").input_value() == "1", "Forward lost second view")
        act("prev")
        require(f.locator("#view").input_value() == "0", "previous diagram failed")
        act("next")
        require(f.locator("#view").input_value() == "1", "next diagram failed")
        f.locator(".nav-brand").click()
        last = len(m["views"]) - 1
        f.locator("[data-sheet]").last.evaluate("el=>el.scrollIntoView()")
        if f.evaluate("window.scrollY > 0"):
            f.wait_for_function("i=>document.querySelector('#view').value === String(i)", arg=last)
            require(f.locator('#diagram-list [aria-current]').get_attribute("data-view") == str(last),
                    "scroll lost the sidebar location")
        f.locator(".nav-brand").click()
    f.locator(".map .node").first.press("Enter")
    require(f.locator("#inspect h3").is_visible(), "inspection panel did not open")
    f.locator(".map .node").first.press("Escape")
    require(not f.locator("#inspect h3").count(), "inspection panel did not close")
    f.locator("#nav-toggle").press("Control+k")
    query = f.locator("#nav-query")
    query.fill("__no_such_resource_for_this_check__")
    require(f.locator("#nav-empty").is_visible(), "empty search state missing")
    query.press("Escape")
    require(not query.is_visible(), "Escape did not dismiss search")
    f.locator("#nav-toggle").press("/")
    query.press("ArrowDown")
    require(query.get_attribute("aria-activedescendant") == "nav-opt-1", "arrow navigation failed")
    if m["edges"]:
        query.fill("#1")
        query.press("Enter")
        active("graph")
        require(f.locator('.gx-stage [aria-pressed=true]').first.get_attribute("data-focus") ==
                m["edges"][0]["id"], "connection search selected wrong link")
    else:
        query.press("Escape")
    if m.get("scenarios"):
        f.locator('[data-page="replay"]').click()
        idx = len(m["scenarios"])-1
        f.locator("#case").select_option(str(idx))
        f.locator('[data-page="results"]').click()
        active("results")
        require(f.locator("#gx-case").input_value() == str(idx), "Results lost current scenario")
        act("back")
        active("replay")
        require(f.locator("#case").input_value() == str(idx), "Back lost current scenario")
    else:
        require(not f.locator('[data-page="results"]').count(), "empty Results destination")
    p.set_viewport_size({"width": 375, "height": 810})
    act("toggle")
    require(f.locator("#reader-body").evaluate("el=>el.inert"), "drawer focus escaped")
    f.locator("#nav-close").press("Escape")
    require(not f.locator("#rail").is_visible(), "drawer did not close")
    act("toggle")
    f.locator('[data-page="links"]').click()
    active("links")
    require(not f.locator("#rail").is_visible(), "drawer obscures destination")
    act("search")
    query.fill(m["nodes"][0]["name"])
    f.locator('#nav-matches [role=option]').filter(has=f.locator("span", has_text="Component")).first.click()
    active("graph")
    require(f.locator(".gx-stage .node[aria-pressed=true]").count() == 1, "component selection failed")
    p.set_viewport_size({"width": 1440, "height": 940})
    f.locator(".nav-brand").click()
    active("system")


def exercise_graph(p, f, m):
    def act(name):
        f.locator(f'[data-act="gx-{name}"]').first.click()

    def mode(name):
        f.locator(f'.gx-modes [data-act="gx-tab"][data-mode="{name}"]').click()

    f.locator('[data-page="graph"]').click()
    mode("map")
    p.set_viewport_size({"width": 1366, "height": 768})
    require(f.locator(".gx-stage .node").count(), "empty graph")
    f.locator(".gx-stage .node").first.press("Enter")
    require(f.locator(".gx-stage .node.on").count(), "node not selected")
    # Click, immediate Enter and arrow-key selection exercise different focus paths.
    for width, method in [(768,"click"), (390,"enter"), (1280,"arrow")]:
        p.set_viewport_size({"width": width, "height": 720})
        field = f.locator("#gx-search")
        query = "#1" if m["edges"] else m["nodes"][0]["name"]
        field.fill(query)
        hit = f.locator("#gx-hits button").first
        bounds = hit.bounding_box()
        require(bounds and bounds["x"] >= 0 and bounds["x"] + bounds["width"] <= width+1, "lookup overflow")
        key = hit.get_attribute("data-key")
        if method == "click":
            hit.click()
        elif method == "enter":
            field.press("Enter")
        else:
            field.press("ArrowDown")
            hit.press("Enter")
        require(f.locator(f'.gx-stage [data-focus="{key}"].on').count(), "graph lookup lost selection")
        act("fit")
        require(f.locator(".gx-stage").evaluate("""el=>el.scrollWidth<=el.clientWidth+1 &&
              el.scrollHeight<=el.clientHeight+1 && el.getBoundingClientRect().height<=innerHeight"""),
              "fit clipped the diagram")
        require(f.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"graph page overflow")
    act("plus")
    act("minus")
    if m.get("graph",{}).get("coreEdges"):
        mode("map")
        home = m["graph"].get("view",m["views"][0]["id"])
        idx = next(i for i,v in enumerate(m["views"]) if v["id"]==home)
        f.locator("#gx-view").select_option(str(idx))
        act("show")
        require(f.locator(".gx-stage .wire:visible").count()==len(m["views"][idx]["edges"]), "links missing")
        act("show")
    flows = m.get("engineering",{}).get("flows",[])
    if flows:
        mode("flow")
        for i, flow in enumerate(flows):
            f.locator("#gx-path").select_option(str(i))
            for j, step in enumerate(flow["steps"]):
                f.locator("#gx-strip button").nth(j).click()
                wire = f.locator(f'.gx-stage .wire.on[data-focus="{step["edge"]}"] .link')
                require(wire.count()==1, "unmapped flow step")
                require(wire.get_attribute("marker-start" if step.get("reverse") else "marker-end"),
                        "incorrect arrow direction")
                require(step["output"] in f.locator("#gx-info").text_content(), "missing expected result")
        act("reset")
        act("play")
        require(f.locator("#gx-play").text_content()=="Pause", "graph playback did not start")
        act("play")
    if m.get("scenarios"):
        mode("results")
        for i, scenario in enumerate(m["scenarios"]):
            f.locator("#gx-case").select_option(str(i))
            require(f.locator(".gx-result").count()==len(scenario["runs"]), "missing result")
            for j, run in enumerate(scenario["runs"]):
                card = f.locator(".gx-result").nth(j)
                require(run["answer"] in card.text_content(), "incorrect answer")
                require(len(run["steps"])==card.locator(".gx-timing button").count(), "missing timings")
                card.locator(".gx-timing button").last.click()
                require(run["steps"][-1]["got"] in f.locator("#gx-info").text_content(), "wrong step result")
                mode("results")
        act("timed")
        require(f.locator("#seek").count()==1,"timed playback did not open")


def exercise(p, f, m, dirpath, embedded):
    def click(act):
        f.locator('[data-act="' + act + '"]').first.click()

    def tab(k):
        f.locator('[data-page="' + k + '"]').click()

    tab("system")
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
        require(f.locator(".diagram .map svg:visible").count() == len(m["views"]),
                "continuous reader lost a diagram")
        for i, v in enumerate(m["views"]):
            figure = f.locator(f'[data-sheet="{i}"]')
            if len(m["views"]) > 1:
                f.locator("#view").select_option(str(i))
            require(figure.locator(".map svg:visible").count() == 1, "missing visible map")
            require(figure.locator(".map .wire").count() == len(v["edges"]), "missing wires")
            if width < 820:
                figure.locator('[data-act="expand"]').click()
                require(f.locator(".diagram .map:not(.wide)").count() == 1, "zoom changed another diagram")
            faults = figure.evaluate("""el=>[...el.querySelectorAll('.map .node text,.map .boundary text')].filter(t=>{
               if(!t.textContent) return false; const b=t.getBBox(), parent=t.parentNode, w=parent.querySelector("rect").getBBox().width;
               const over=t.classList.contains("zone-name") && b.x+b.width+4>parent.querySelector(".zone-meta").getBBox().x && parent.querySelector(".zone-meta").textContent;
               return over || b.x<3 || b.x+b.width>w-3 || b.y<0 || b.y+b.height>parent.querySelector("rect").getBBox().height ||
               (innerWidth>=1400 && parseFloat(getComputedStyle(t).fontSize)*t.getScreenCTM().a<10);
            }).map(t=>t.textContent)""")
            if width == 1440:
                hits = figure.evaluate("""el=>{
     const root=el.querySelector('.map svg'), items=[...root.querySelectorAll('.boundary text,.node .tile')].filter(t=>t.tagName!='text'||t.textContent);
     let hits=[];
     for(let l of root.querySelectorAll('.wire .link')){
       let pts=Array.from(l.points);
       const screen=pt=>pt.matrixTransform(l.getScreenCTM());
       for(let i=1;i<pts.length;i++){
        const a=screen(pts[i-1]),b=screen(pts[i]);
        for (let t of items){
          let r=t.getBoundingClientRect()
          if(Math.max(a.x,b.x)>r.left-2&&Math.min(a.x,b.x)<r.right+2&&Math.max(a.y,b.y)>r.top-2&&Math.min(a.y,b.y)<r.bottom+2)hits.push([l.parentNode.dataset.focus,t.textContent||t.parentNode.dataset.focus])
        }
       }
     }
     return hits
    }""")
                require(not hits, f"wires cross headings or icons in {v['id']}: {hits}")
            require(not faults, f"shorten labels in {v['id']}: {faults}")
            require(
                figure.locator(".map .wire .badge").count() == len(v["edges"]),
                "numbered circles missing",
            )
            if v["edges"]:
                require(figure.locator(".map .legend").count() == 1, "legend missing")
                links = figure.locator(".sheet-links")
                require(not links.locator("table").is_visible(), "connection ledger should start closed")
                links.locator("summary").click()
                require(links.locator("tbody tr:visible").count() == len(v["edges"]), "inline ledger mismatch")
                links.locator("summary").click()
            node = figure.locator(".map .node").first
            node.press("Enter")
            require(f.locator("#inspect h3").count(), "node selection failed")
            require(figure.locator(".map .node.on").count() == 1, "selection left its diagram")
            require(f.locator(".diagram .node.on").count() == 1, "selection leaked to another diagram")
            node.press("Escape")
            if width < 820:
                figure.locator('[data-act="expand"]').click()
    require(
        not f.locator('[data-act="language"]').count()
        and f.locator("#arch3").get_attribute("lang") == "en",
        "expected English reader",
    )
    p.set_viewport_size({"width": 1440, "height": 950})
    click("fit-screen")
    require(f.locator(".map.fit-screen svg").bounding_box()["height"] <= 761, "whole system did not fit")
    click("fit-screen")
    click("zoom")
    click("zoom")
    for kind in ("infra", "data", "flows", "release"):
        subset = [d for d in pages(m) if d["kind"] == kind]
        if not subset:
            continue
        tab(kind)
        require(f.locator(".overview-board:visible").count() == 1, "missing overview")
        for width in (375, 1280, 1366, 1440):
            p.set_viewport_size({"width":width, "height":850})
            require(f.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+1"), "overview overflow")
        f.locator(".overview-board [data-act=pick]").last.press("Enter")
        require(f.locator(".inspector h3").count() == 1, "missing selected information")
        require(f.locator(".overview-board [aria-pressed=true]").count() == 1, "missing selection")
        click("spread")
        require(f.locator(".engineering").count() == 1, "detail unavailable")
        click("spread")
        require(f.locator(".overview-board").count() == 1, "overview return failed")
        click("spread")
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
    exercise_graph(p, f, m)
    p.set_viewport_size({"width":1440, "height":950})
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
    require(not f.locator("#rail").is_visible(), "sidebar leaked into print output")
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


def fit_overviews(p):
    """The entire main diagram should fit at normal zoom. Details may scroll."""
    for width, height in ((1280,720), (1366,768)):
        p.set_viewport_size({"width":width, "height":height})
        for kind in ("infra","data","flows","release"):
            tab = p.locator('[data-page="'+kind+'"]')
            if not tab.count():
                continue
            tab.click()
            p.evaluate("window.scrollTo(0,0)")
            board = p.locator(".overview-board")
            area = board.bounding_box()
            require(area is not None, f"{kind} overview missing")
            bottom = area["y"] + area["height"]
            require(bottom<=height+1, f"{kind} overview ends at {bottom:.0f}px on {width}×{height}")
            require(p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), f"{kind} page too wide")
            require(board.evaluate("""el=>[el,...el.querySelectorAll("button")].every(
                b=>b.scrollWidth<=b.clientWidth+1 || b.matches(".step-point,.stage-point"))"""),
                f"{kind} has clipped content")
            require(board.evaluate("""el=>[...el.querySelectorAll("use")].every(
                u=>document.getElementById(u.getAttribute("href").slice(1)))"""), f"{kind} missing icon")
            print(f"PASS {kind} at {width}×{height}, overview ends at {bottom:.0f}px")


def run(folder, mxclient=None, fit=False):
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
                if fit:
                    fit_overviews(p)
            exercise_navigation(p, f, m)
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
    ap.add_argument("--fit-overviews", action="store_true", help="Check laptop-size engineering overviews")
    args = ap.parse_args()
    run(args.folder, args.mxclient, args.fit_overviews)
