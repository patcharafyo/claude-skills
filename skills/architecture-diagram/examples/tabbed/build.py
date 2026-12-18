#!/usr/bin/env python3
"""A tabbed comparison page, end to end: a made-up order service, v1 (one VM, a nightly job) and v2 (an API, a queue
and a worker). Copy this file next to your own project and replace the content; keep the shape.

    python3 <skill>/examples/tabbed/build.py [OUT_DIR]      # default: ./tabbed-example

Writes OUT_DIR/order-v1-v2.html (the local page), OUT_DIR/order-v1-v2.drawio and OUT_DIR/order-v1-v2-drawio.zip (every
drawing and table, editable), and OUT_DIR/artifact/index.html with OUT_DIR/artifact/order-v1-v2.drawio.xml (the same
page as a Claude artifact). Everything here is invented; nothing describes a real system.
"""
import os
import sys

SKILL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(SKILL, "scripts"))
from svgkit import Diagram  # noqa: E402
import tabpage as tp  # noqa: E402

LABELS = ("v1", "v2")


# ── drawings: one marker suffix (sfx) each; every arrow starts and ends on a box edge, so draw.io can attach it ──
def overview(ver):
    v2 = ver == 2
    d = Diagram(1200, 680, f"Order service {'v2' if v2 else 'v1'}: who calls what.", sfx=f"o{ver}")
    d.zone(20, 20, 1160, 110, "Client", note="browser")
    d.box(60, 50, 300, 60, "Web shop", ["React single-page app"], icon="g-globe")
    d.zone(20, 170, 760, 370, "orders-aca" if v2 else "orders-vm", note="Container Apps" if v2 else "one VM")
    d.zone(820, 170, 360, 370, "External", note="other companies")
    d.box(860, 230, 280, 70, "Payment provider", ["card payments · HTTPS"], icon="g-plug")
    d.box(860, 420, 280, 70, "Mail service", ["SMTP relay"], icon="g-mail")
    d.box(60, 420, 300, 70, "PostgreSQL", ["orders and invoices"], icon="ic-pg")
    d.edge(210, 110, 210, 230, kind="edge-hot", label="HTTPS", n=1)
    d.edge(210, 300, 210, 420, label="SQL", n=3)
    if v2:
        d.box(60, 230, 300, 70, "Order API", ["FastAPI · answers at once"], hot=True, icon="ic-aca")
        d.box(420, 230, 300, 70, "Queue", ["order events"], icon="ic-sb")
        d.box(420, 420, 300, 70, "Invoice worker", ["a job per event"], icon="ic-aca")
        d.edge(360, 265, 420, 265, kind="edge-hot", label="publish", n=2)
        d.edge(570, 300, 570, 420, label="deliver", n=4)
        d.edge(420, 455, 360, 455, label="writes", n=5)
        d.edge(720, 455, 860, 455, label="SMTP", n=6)
        d.path("M300 230 V150 H1000 V230", kind="edge-hot", label="card payment", label_at=(650, 143), n=7, n_at=(560, 150))
        d.legend(40, 576, [("edge-hot", "The order path"), ("edge", "Work after the answer")],
                 badge_text="Numbered in the table under the drawing")
    else:
        d.box(60, 230, 300, 70, "Order API", ["Flask · waits for everything"], hot=True, icon="g-server")
        d.box(420, 420, 300, 70, "Nightly job", ["cron · 02:00"], icon="g-gear")
        d.edge(360, 265, 860, 265, kind="edge-hot", label="card payment", label_at=(600, 252), n=2, halos=(780, 820))
        d.edge(420, 455, 360, 455, label="reads", n=4)
        d.edge(720, 455, 860, 455, label="SMTP", n=5)
        d.legend(40, 576, [("edge-hot", "The order path"), ("edge", "Nightly work")],
                 badge_text="Numbered in the table under the drawing")
    return d


def flow():
    d = Diagram(1240, 330, "v2: from an order to an e-mailed invoice, in five steps.", sfx="f2")
    d.zone(20, 20, 1200, 200, "One order in v2", note="seconds, not a night")
    steps = [("Place order", ["the customer pays"], True), ("Take payment", ["provider answers"], True),
             ("Publish event", ["order.created"], False), ("Write invoice", ["worker, PDF"], False),
             ("Send e-mail", ["SMTP relay"], False)]
    for i, (t, subs, hot) in enumerate(steps):
        d.step(40 + i * 236, 70, 200, 96, i + 1, t, subs, hot=hot)
        if i:
            d.edge(40 + i * 236 - 36, 118, 40 + i * 236, 118, kind="edge-hot" if hot else "edge")
    d.drop(40, 240, 420, 50, "Nightly job", "removed in v2")
    d.legend_boxes(560, 266, [("hot", "Answered while the customer waits")])
    return d


# ── content ────────────────────────────────────────────────────────────
CONN = {1: [("Web shop → Order API", "HTTPS, a session cookie", "The basket and the card token"),
            ("Order API → Payment provider", "HTTPS, an API key", "The charge; the customer waits for it"),
            ("Order API → PostgreSQL", "SQL", "The order row"),
            ("Nightly job → PostgreSQL", "SQL", "Yesterday's orders, to invoice"),
            ("Nightly job → Mail service", "SMTP", "One invoice e-mail per order")],
        2: [("Web shop → Order API", "HTTPS, a session cookie", "The basket and the card token"),
            ("Order API → Queue", "AMQP, a managed identity", "order.created"),
            ("Order API → PostgreSQL", "SQL, a managed identity", "The order row"),
            ("Queue → Invoice worker", "AMQP", "One event per order"),
            ("Invoice worker → PostgreSQL", "SQL", "The invoice row"),
            ("Invoice worker → Mail service", "SMTP", "The invoice e-mail"),
            ("Order API → Payment provider", "HTTPS, a key in Key Vault", "The charge")]}
STEPS = [("Place order", "The customer pays in the web shop.", "Customer"),
         ("Take payment", "The API charges the card and waits for the answer.", "Order API"),
         ("Publish event", "The API puts order.created on the queue and answers the customer.", "Order API"),
         ("Write invoice", "The worker makes the PDF and stores the invoice row.", "Invoice worker"),
         ("Send e-mail", "The worker sends the invoice through the relay.", "Invoice worker")]


def build(out="tabbed-example", quiet=False):
    page = tp.Page("Order service: v1 and v2", h1="Order service: v1 and v2 compared", slug="order-v1-v2",
                   lede="<strong>v1</strong> takes an order and invoices it at night. <strong>v2</strong> answers at once "
                        "and invoices each order a few seconds later.",
                   labels=LABELS, search="A made-up comparison page of two versions of an order service: overview, flow, "
                   "side-by-side tables and cost, with zoomable drawings and a draw.io file.")
    page.head(tp.kpis([("Answer to the customer", "4 s", "0.3 s", "p95, made-up numbers"),
                       ("Invoice sent", "next morning", "in seconds", "a worker per event"),
                       ("Parts to run", "2", "4", "API, queue, worker, database"),
                       ("Monthly cost", "$140", "$95", "estimate, see Cost")]))
    page.head(tp.meta([("v1", "one VM and a nightly job"), ("v2", "Container Apps and a queue"), ("Updated", "18 Dec 2026")],
                      label="What the versions mean on this page"))

    o1, o2, f2 = overview(1), overview(2), flow()
    page.tab("over", "Overview", tp.blk(
        '<h2 id="overview">Who calls what</h2>',
        "<p>The same shop, two ways to take an order. Numbers on the arrows match the table under each drawing.</p>",
        tp.vpair("over-pair",
                 ("One VM; the customer waits for the payment", tp.blk(
                     page.fig("over1", o1, "v1 · overview", "v1: the API does everything in the request; a nightly job invoices."),
                     tp.fold("What each of the 5 connections carries", tp.conn_table(CONN[1])))),
                 ("An API, a queue and a worker", tp.blk(
                     page.fig("over2", o2, "v2 · overview", "v2: the API answers once the payment is taken; the worker does the rest."),
                     tp.fold("What each of the 7 connections carries", tp.conn_table(CONN[2])))),
                 labels=LABELS)))
    page.tab("flow", "Flow", tp.blk(
        '<h2 id="flow">One order, step by step</h2>',
        page.fig("flow2", f2, "v2 · one order", "Steps 1–2 happen while the customer waits; 3–5 after the answer."),
        tp.steps_table(STEPS)))
    page.tab("cmp", "Compare", tp.blk(
        '<h2 id="side">Side by side</h2>',
        tp.vs_table([("Running it", [("Deploy", "Copy files to the VM", "A pipeline per image", "better"),
                                     ("Scale", "A bigger VM", "Replicas per queue length", "better"),
                                     ("Invoices", "Nightly batch", "One per order", "new"),
                                     ("Alerts", "None", "None yet", "gap")])], labels=LABELS),
        '<h2 id="three">With the next version</h2>',
        tp.versions_table([("Payments", "In the request", "In the request", "Queued, retried"),
                           ("Invoices", "Nightly", "Per event", "Per event")],
                          ("Topic", tp.pill("v1", "v1"), tp.pill("v2", "v2") + " today", tp.pill("v3", "new") + " proposed"),
                          ("v1", "v2", "v3"), cur=2),
        '<h2 id="settings">Settings in v2</h2>',
        tp.kv_table([("MAX_REPLICAS", "5", "The worker's ceiling"), ("QUEUE_TTL", "1 day", "Events older than this are dropped")],
                    ("Setting", "Value", "What it means")),
        tp.bar_rows([("grp", "Orders answered within a second, of 50 test orders"),
                     ("v1", "one VM", 12, "v1", ""), ("v2", "API + queue", 49, "v2", "")]),
        tp.verdict("<b>v2 answers faster and invoices sooner</b>; it has more parts, and no alerts yet.")))
    page.tab("cost", "Cost", tp.blk(
        '<h2 id="cost">What a month costs</h2>',
        tp.kpis([("v1", "$140", "VM and backups"), ("v2", "$95", "replicas scale to zero at night")], four=False),
        '<div class="cards"><div class="card"><h3>v1</h3><ul><li>One VM, always on.</li></ul></div>'
        '<div class="card pick"><h3>v2</h3><ul><li>Pay per replica-second.</li></ul></div></div>'))

    page.conn_sheet("conn1", "v1 · what each connection carries", CONN[1], "over1")
    page.conn_sheet("conn2", "v2 · what each connection carries", CONN[2], "over2")
    page.steps_sheet("steps2", "v2 · one order, the steps", STEPS, "flow2")
    page.table_sheet("side", "Side by side", [("Topic", 260), ("v1", 420), ("v2", 420)],
                     [("Deploy", "Copy files to the VM", "A pipeline per image"), ("Scale", "A bigger VM", "Replicas")],
                     key_cols=1, note="The comparison table of the Compare tab.")
    footer = ("Sources: everything on this page is invented for the architecture-diagram skill's example. "
              "Drawn with svgkit; generic glyphs, and Azure icons where a service is named.")
    return page, page.write(os.path.join(out, "order-v1-v2.html"), footer, artifact_dir=os.path.join(out, "artifact"),
                            model={"title": "Order service", "version": "v1 and v2", "date": "18 Dec 2026"},
                            scope="Example: an invented order service.", strict=True, quiet=quiet)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "tabbed-example")
