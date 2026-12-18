#!/usr/bin/env python3
"""tabpage: a tabbed review page built from svgkit drawings — one local HTML file, the same page as a Claude
artifact, and one editable draw.io file holding every drawing and the tables behind its numbers.

Made for pages that compare or review a system over several questions: an old and a new version, a release, an
architecture pack for several audiences. The look is the skill's template (theme switch, palette, fonts); the page
adds sticky numbered tabs with #hash links, section links under each tab, sub-tabs, a version switch above a pair
of figures (first, second, both), zoomable figures (buttons, Ctrl/⌘ + wheel, drag, full window), comparison, step,
connection, version and settings tables that stack on phones with each cell's column name, key-figure cards, a
verdict box, folds, bar rows, a screenshot grid with a lightbox, and a button that saves the draw.io file (also
inside a Claude artifact, where the page builds the zip itself).

    import sys; sys.path.insert(0, "<skill>/scripts")
    from svgkit import Diagram
    import tabpage as tp

    page = tp.Page("Order service: v1 and v2", h1="Order service: v1 and v2 compared",
                   lede="<strong>v1</strong> … <strong>v2</strong> …", slug="order-v1-v2", labels=("v1", "v2"),
                   search="A comparison page of …")                     # claude:search text for the artifact
    page.head(tp.kpis([("Deploys a week", "1", "12", "From release trains to …")]) + tp.meta([("Updated", "18 Dec 2026")]))
    d1, d2 = Diagram(1200, 700, "…", sfx="o1"), Diagram(1200, 700, "…", sfx="o2")   # one marker suffix per drawing
    ...draw...
    page.tab("over", "Overview", tp.vpair("over-pair", ("One queue", page.fig("over1", d1, "v1 · overview", "…")),
                                                       ("Two queues", page.fig("over2", d2, "v2 · overview", "…")),
                                          labels=("v1", "v2")))
    page.conn_sheet("conn2", "v2 · what each connection carries", rows, fig="over2")   # a draw.io sheet after over2
    page.write("out/order-v1-v2.html", footer="Sources: …", artifact_dir="out/artifact",
               model={"title": "Order service", "version": "v2.3", "date": "18 Dec 2026"})

write() makes: the local page; with artifact_dir, index.html for the artifact plus <slug>.drawio.xml beside it;
with a model, <slug>.drawio and <slug>-drawio.zip next to the local page (the page's download link points at the
zip). Publish the artifact with both files and declare the downloads capability first (reference/tabbed.md).

Standard library only; Python 3.8+.
"""
import html as _html
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import svgkit  # noqa: E402

SKILL = Path(svgkit.SKILL)
ASSETS = SKILL / "assets"
CSS = (ASSETS / "tabpage.css").read_text(encoding="utf-8")
JS = (ASSETS / "tabpage.js").read_text(encoding="utf-8")
DOWNLOAD_JS = (ASSETS / "drawio-download.js").read_text(encoding="utf-8")
_TPL = (SKILL / "template.html").read_text(encoding="utf-8")
STYLE = re.search(r"<style>.*?</style>", _TPL, re.S).group(0)
SWITCH = re.search(r"<!-- theme switch -->.*?<!-- /theme switch -->", _TPL, re.S).group(0)
THEME_JS = re.search(r"<!-- theme switch script -->.*?<!-- /theme switch script -->", _TPL, re.S).group(0)

ZBTN = ('<button type="button" data-z="out" aria-label="Zoom out">−</button><span class="zpct" aria-live="polite">100%</span>'
        '<button type="button" data-z="in" aria-label="Zoom in">+</button><button type="button" data-z="fit">Fit</button>'
        '<button type="button" data-z="one">100%</button><button type="button" data-z="full">Full window</button>')
ZHINT = ('<p class="zhint">Every drawing zooms: use the buttons, Ctrl or ⌘ with the wheel or trackpad, or drag to move. '
         'Full window fills the screen. Where a table follows a drawing, point at a number to read its row; a click keeps it open.</p>')
CONN_COLUMNS = [("No.", 60), ("Connection", 330), ("How it connects", 560), ("What it carries", 660)]
STEP_COLUMNS = [("No.", 60), ("Step", 250), ("What happens", 900), ("Who or what does it", 360)]


def plain(s):
    """Text of an HTML fragment: tags dropped, entities decoded."""
    return _html.unescape(re.sub(r"<[^>]+>", "", s))


# ── small parts ────────────────────────────────────────────────────────
def blk(*parts):
    return "\n".join(parts)


def fold(summary, html, is_open=False):
    """A details box (a table or a long list the reader opens when needed)."""
    return f'<details class="fold"{" open" if is_open else ""}><summary>{summary}</summary>\n{html}\n</details>'


def pill(text, kind="new"):
    """kind: v1, v2, new (accent), good (green), old, less (grey) or gap (amber, dashed)."""
    return f'<span class="pill {kind}">{text}</span>'


def vpair(name, first, second, start="both", labels=("Ver.1", "Ver.2")):
    """Two blocks under a switch (first, second, both). first and second are (heading html, body html)."""
    a, b = labels
    return (f'<div class="vpair" data-show="{start}" id="{name}">\n'
            f'<div class="vswitch" role="group" aria-label="Which version to show">'
            f'<button type="button" data-show="v1" aria-pressed="{str(start == "v1").lower()}">{a}</button>'
            f'<button type="button" data-show="v2" aria-pressed="{str(start == "v2").lower()}">{b}</button>'
            f'<button type="button" data-show="both" aria-pressed="{str(start == "both").lower()}">Both</button></div>\n'
            f'<div class="vblock v1"><p class="vhead"><span class="pill v1">{a}</span>{first[0]}</p>\n{first[1]}\n</div>\n'
            f'<div class="vblock v2"><p class="vhead"><span class="pill v2">{b}</span>{second[0]}</p>\n{second[1]}\n</div>\n</div>')


def _numbered(cls, rows, head, fig):
    body = "\n".join(f'<tr data-n="{i}"><td><span class="tno">{i}</span></td><td>{a}</td><td>{b}</td><td>{c}</td></tr>'
                     for i, (a, b, c) in enumerate(rows, 1))
    figs = " ".join([fig] if isinstance(fig, str) else fig or ())
    return (f'<table class="{cls}"{f" data-fig={chr(34)}{figs}{chr(34)}" if figs else ""}>\n'
            f'<thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead>\n<tbody>\n{body}\n</tbody>\n</table>')


def conn_table(rows, head=("#", "Connection", "How it connects", "What it carries"), fig=None):
    """One row per numbered arrow: (connection, how, what). On the page a number on the drawing opens its row as a
    note, and a row lifts its line. fig: the key of the drawing the numbers are on (or several keys); left out, the
    table answers to the drawing just before it."""
    return _numbered("conn", rows, head, fig)


def steps_table(rows, head=("#", "Step", "What happens", "Who or what does it"), fig=None):
    """One row per numbered step box: (step, what happens, who). fig: as for conn_table."""
    return _numbered("steps", rows, head, fig)


TAGS = {"new": '<span class="pill new">New</span>', "better": '<span class="pill good">Better</span>',
        "same": '<span class="pill old">Same</span>', "gap": '<span class="pill gap">Not yet</span>',
        "less": '<span class="pill less">Removed</span>'}


def vs_table(groups, head=None, labels=("Ver.1", "Ver.2"), tags=None):
    """A topic column, the first and second version, and a tag (new, better, same, gap, less).
    groups: [(group heading or "", [(topic, first, second, tag?), …]), …]. The second cell is shaded when the tag is
    new or better. On phones each cell shows its version's name (labels). tags: your own words per tag, e.g.
    dict(tp.TAGS, gap='<span class="pill gap">To confirm</span>')."""
    tags = tags or TAGS
    head = head or ("Topic", f'<span class="pill v1">{labels[0]}</span>', f'<span class="pill v2">{labels[1]}</span>', "")
    la, lb = (_html.escape(plain(x)) for x in labels)
    out = [f'<table class="vs">\n<thead><tr><th>{head[0]}</th><th>{head[1]}</th><th>{head[2]}</th><th>{head[3]}</th></tr></thead>\n<tbody>']
    for g, rows in groups:
        if g:
            out.append(f'<tr class="grp"><th colspan="4">{g}</th></tr>')
        for r in rows:
            topic, a, b = r[0], r[1], r[2]
            tag = r[3] if len(r) > 3 else ""
            up = ' class="up"' if tag in ("new", "better") else ""
            out.append(f'<tr><td>{topic}</td><td data-l="{la}">{a}</td><td data-l="{lb}"{up}>{b}</td><td>{tags.get(tag, "")}</td></tr>')
    out.append("</tbody>\n</table>")
    return "\n".join(out)


def _td(c, label=None, cls=None):
    lab = f' data-l="{_html.escape(plain(label))}"' if label else ""
    return f'<td{lab}{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{c}</td>'


def _th(heads, widths):
    return "".join(f'<th style="width:{w}">{h}</th>' if w else f"<th>{h}</th>"
                   for h, w in zip(heads, list(widths or ()) + [None] * len(heads)))


def versions_table(rows, heads, labels, cur=None, widths=None):
    """A topic column and one column per version (three or more). heads: the header cells (html); labels: the plain
    names shown before each cell on phones; cur: the 0-based column to shade (the version in use); widths: CSS widths
    per column ("20%"), None to share the rest."""
    th = _th(heads, widths)
    body = "\n".join("<tr>" + "".join(_td(c, None if j == 0 else labels[j - 1], "cur" if j == cur else None)
                                       for j, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="cwrap"><table class="vt">\n<thead><tr>{th}</tr></thead>\n<tbody>\n{body}\n</tbody>\n</table></div>'


def kv_table(rows, heads=("Setting", "Value", "What it means"), label_cols=(1,), widths=None):
    """Settings, facts or a cost table: any number of columns. label_cols get their column name on phones; widths:
    CSS widths per column ("17%", "30%"), the default for three columns, None to share the rest."""
    if widths is None and len(heads) != 3:
        widths = (f"{max(14, 100 // len(heads) - 4)}%",)
    th = _th(heads, widths)
    body = "\n".join("<tr>" + "".join(_td(c, heads[j] if j in label_cols else None) for j, c in enumerate(r)) + "</tr>"
                     for r in rows)
    return (f'<div class="cwrap"><table class="kvt">\n<thead><tr>{th}</tr></thead>\n'
            f"<tbody>\n{body}\n</tbody>\n</table></div>")


def bar_rows(rows, scale=50):
    """Bars out of a scale. rows: ("grp", heading) or (who, sub, value or None, css class, note)."""
    out = ['<div class="bars">']
    for r in rows:
        if r[0] == "grp":
            out.append(f'<p class="bgrp">{r[1]}</p>')
            continue
        who, sub, val, cls, note = r
        if val is None:
            out.append(f'<div class="brow"><span class="who">{who}<small>{sub}</small></span><span class="track">'
                       f'<span class="bar na" title="{note}"></span><span class="val">{note}</span></span></div>')
        else:
            out.append(f'<div class="brow"><span class="who">{who}<small>{sub}</small></span><span class="track">'
                       f'<span class="bar {cls}" style="width:calc((100% - var(--res, 240px)) * {val / scale:.3f})" title="{who}: {val} of {scale}"></span>'
                       f'<span class="val"><b>{val}</b>/{scale}{(" · " + note) if note else ""}</span></span></div>')
    out.append("</div>")
    return "\n".join(out)


def kpis(items, four=True):
    """Key figures. items: (label, before, after, footnote) shows before → after; (label, value, footnote) one value."""
    cards = []
    for it in items:
        if len(it) == 4:
            k, a, b, f = it
            v = f'<span class="was">{a}</span><span class="to">→</span>{b}'
        else:
            k, v, f = it
        cards.append(f'  <div class="kpi"><p class="k">{k}</p><p class="v">{v}</p><p class="f">{f}</p></div>')
    return f'<div class="kpis{" four" if four else ""}">\n' + "\n".join(cards) + "\n</div>"


def meta(items, label="About this page"):
    """A row of short facts under the header: (bold word, text)."""
    return (f'<ul class="meta" aria-label="{label}">\n' + "\n".join(f"  <li><b>{b}</b> {t}</li>" for b, t in items)
            + "\n</ul>")


def verdict(*paras):
    return '<div class="verdict">' + "".join(f"<p>{p}</p>" for p in paras) + "</div>"


def rules(items):
    """Bold rule, then why: [(rule, why), …]."""
    return '<ul class="rules">\n' + "\n".join(f"<li><b>{a}</b> {b}</li>" for a, b in items) + "\n</ul>"


def shot(src, title, text, marks=(), items=(), noun="item"):
    """A screenshot that opens large. src: an image URL or data: URI. marks: (n, x%, y%) numbered dots on the large
    picture; items: (n, html) the numbered list under it (noun names them in the dialog's title)."""
    mk = "".join(f'<span class="mk" style="left:{x}%;top:{y}%">{n}</span>' for n, x, y in marks)
    li = "".join(f'<li><span class="k">{n}</span><span>{t}</span></li>' for n, t in items)
    return (f'<figure class="shot"><button type="button" data-lb="{title}" aria-label="Open the screen: {title}">'
            f'<img loading="lazy" alt="{title}: {plain(text)}" src="{src}"></button>'
            f'<figcaption><b>{title}</b>{text}</figcaption>'
            + (f"<template>{mk}</template>" if mk else "")
            + (f'<ol class="shotlist" data-noun="{noun}" hidden>{li}</ol>' if li else "") + "</figure>")


class resuffix:
    """A drawing made with another marker suffix (e.g. on its own page) under a new one, so marker ids stay unique."""

    def __init__(self, d, new, old=None):
        self.d, self.old, self.new = d, d.sfx if old is None else old, new
        self.w, self.h, self.icons_used, self.aria, self.sfx = d.w, d.h, d.icons_used, d.aria, new
        self.ops = getattr(d, "ops", [])
        self.flow_used = getattr(d, "flow_used", False)

    def svg(self):
        pat = r'(id="|url\(#)([ahd])' + re.escape(self.old) + r'(["\)])'
        return re.sub(pat, lambda m: m.group(1) + m.group(2) + self.new + m.group(3), self.d.svg())


# ── the page ───────────────────────────────────────────────────────────
class Page:
    """Tabs of HTML with zoomable svgkit figures; render() for the HTML, book() for draw.io, write() for all files."""

    def __init__(self, title, h1, lede, slug, accent="blue", labels=("Ver.1", "Ver.2"), search=None,
                 artifact_title=None, keep_accents=(), comment=None, download=True, number_sections=True):
        self.title, self.h1, self.lede, self.slug, self.accent = title, h1, lede, slug, accent
        self.labels, self.search, self.keep_accents, self.comment = labels, search, keep_accents, comment
        self.artifact_title = artifact_title or title
        self.download = download
        self.number_sections = number_sections   # h2 headings get tab.section numbers (4.1, 4.2 …)
        self.figs, self.tables, self.tabs = {}, [], []
        self.css_parts, self.js_parts, self.head_parts = [], [], []
        self.icons, self.flow = set(), False
        self.zhint = True

    # content
    def head(self, html):
        """HTML under the lede (key figures, facts); the download row follows it."""
        self.head_parts.append(html)

    def tab(self, key, title, html):
        self.tabs.append((key, title, html))

    def css(self, text):
        self.css_parts.append(text)

    def script(self, html):
        """A page script (with its <script> tags), run after the kit's own."""
        self.js_parts.append(html)

    def uses(self, *diagrams):
        """Diagrams drawn on the page outside fig() (their icons go into the sprite)."""
        for d in diagrams:
            self.icons |= d.icons_used
            self.flow = self.flow or getattr(d, "flow_used", False)

    def fig(self, key, d, title, caption, sheet=None):
        """A zoomable figure. sheet: options for its draw.io sheet (model=, scope=, words=, note= in place of the
        caption), or False to leave it out."""
        if key in self.figs:
            raise ValueError(f"figure {key} is on the page twice")
        self.figs[key] = dict(d=d, title=title, caption=caption, sheet=sheet)
        self.uses(d)
        return (f'<figure class="zfig" data-fig="{key}">\n<div class="ztools"><!--sheet:{key}--><span class="zt">{title}</span>{ZBTN}</div>\n'
                f'<div class="zview" tabindex="0" role="region" aria-label="{title}, zoomable" style="--base:{d.w}">\n{d.svg()}\n</div>\n'
                f'<figcaption>{caption}</figcaption>\n</figure>')

    @staticmethod
    def raw_fig(svg, base, title, caption, wrap="oa"):
        """A drawing that is not an svgkit Diagram (a pasted SVG) in the same zoom frame; not in draw.io."""
        f = (f'<figure class="zfig">\n<div class="ztools"><span class="zt">{title}</span>{ZBTN}</div>\n'
             f'<div class="zview" tabindex="0" role="region" aria-label="{title}, zoomable" style="--base:{base}">\n{svg}\n</div>\n<figcaption>{caption}</figcaption>\n</figure>')
        return f'<div class="{wrap}">{f}</div>' if wrap else f

    def table_sheet(self, key, title, columns, rows, fig=None, numbers=None, note=None, key_cols=2, after=False,
                    sheet=None):
        """A table as a draw.io sheet. rows: cells as HTML or text. numbers: "arrow" or "box" when row n matches a
        number on fig (the drawing's legend and this sheet's note then name each other's sheet). after=True puts the
        sheet right after its figure, otherwise after all the figures. sheet: model=, scope= (default: fig's)."""
        self.tables.append(dict(key=key, title=title, columns=columns, rows=rows, fig=fig, numbers=numbers, note=note,
                                key_cols=key_cols, after=after, sheet=sheet))

    def conn_sheet(self, key, title, rows, fig, after=True, columns=CONN_COLUMNS, sheet=None):
        """The connection table of a figure: rows (connection, how, what), numbered from 1 like its arrows."""
        self.table_sheet(key, title, columns, [(str(i),) + tuple(r) for i, r in enumerate(rows, 1)], fig, "arrow",
                         after=after, sheet=sheet)

    def steps_sheet(self, key, title, rows, fig, after=True, columns=STEP_COLUMNS, sheet=None):
        """The steps of a flow drawing: rows (step, what happens, who), numbered from 1 like its step boxes."""
        self.table_sheet(key, title, columns, [(str(i),) + tuple(r) for i, r in enumerate(rows, 1)], fig, "box",
                         after=after, sheet=sheet)

    # output
    def panels(self):
        idx = ["" if i == 0 else ' tabindex="-1"' for i in range(len(self.tabs))]
        bar = ('<div class="tabwrap"><div class="tabbar" role="tablist" aria-label="Parts of this page">\n' + "\n".join(
            f'<button type="button" role="tab" id="tb-{k}" aria-controls="tab-{k}" aria-selected="{str(i == 0).lower()}"'
            f'{idx[i]}><span class="n">{i + 1}</span><span class="tl" data-t="{_html.escape(plain(t))}">{t}</span></button>'
            for i, (k, t, _) in enumerate(self.tabs)) + "\n</div></div>")
        bodies = [b.replace('<div class="vpair"', ZHINT + '\n<div class="vpair"', 1) if self.zhint else b
                  for _, _, b in self.tabs]
        if self.number_sections:
            bodies = [_number_h2(b, i + 1) for i, b in enumerate(bodies)]
        tags = self.sheet_numbers() if self.download else {}
        bodies = [re.sub(r"<!--sheet:([^>]+?)-->", lambda m: (
            f'<span class="zsheet" title="Sheet {tags[m.group(1)]} of the draw.io file">Sheet {tags[m.group(1)]}</span>'
            if m.group(1) in tags else ""), b) for b in bodies]
        panels = "\n".join(f'<section class="tabpanel" id="tab-{k}" role="tabpanel" aria-labelledby="tb-{k}">\n'
                           f'<p class="tabtitle">{i + 1} · {t}</p>\n{body}\n</section>'
                           for i, ((k, t, _), body) in enumerate(zip(self.tabs, bodies)))
        return bar, panels

    def sheet_plan(self):
        """The draw.io sheets in order: ("fig", key) or ("table", its dict). A figure's "after" tables follow it;
        the other tables come last."""
        seen = re.findall(r'<figure class="zfig" data-fig="([^"]+)"', "\n".join(b for _, _, b in self.tabs))
        figs = [k for k in dict.fromkeys(seen) if k in self.figs and self.figs[k]["sheet"] is not False]
        plan = []
        for k in figs:
            plan.append(("fig", k))
            plan += [("table", t) for t in self.tables if t["fig"] == k and t["after"]]
        return plan + [("table", t) for t in self.tables if not (t["fig"] in figs and t["after"])]

    def sheet_numbers(self):
        """Sheet number of every figure and table sheet, by key (the tag on a figure's frame shows it)."""
        return {(x if kind == "fig" else x["key"]): i for i, (kind, x) in enumerate(self.sheet_plan(), 1)}

    def n_sheets(self):
        return sum(1 for f in self.figs.values() if f["sheet"] is not False) + len(self.tables)

    def head_html(self, bar):
        dl = ""
        if self.download:
            dl = (f'<p class="dlrow"><a id="dl-drawio" class="dlbtn" href="{self.slug}-drawio.zip" '
                  f'data-src="{self.slug}.drawio.xml" data-file="{self.slug}.drawio" download>Download every drawing for draw.io</a>\n'
                  f'<span class="dlnote">One <code>.drawio</code> file in a zip: {self.n_sheets()} sheets, each box in its zone '
                  'and each arrow attached, so they move together.</span>\n'
                  '<span id="dl-msg" class="dlnote" role="status" aria-live="polite"></span></p>')
        return "\n".join([f'<div class="page-head">\n<h1>{self.h1}</h1>\n{SWITCH}\n</div>', f'<p class="lede">{self.lede}</p>']
                         + self.head_parts + ([dl] if dl else []) + ['<div id="tabtop"></div>', bar])

    def style(self):
        extra = svgkit.ICON_CSS + (svgkit.FLOW_CSS if self.flow else "") + "\n" + CSS + "".join(self.css_parts)
        return STYLE.replace("</style>", extra + "\n</style>")

    def render(self, footer, artifact=False):
        """The page. footer: HTML inside <footer> (sources, dates, what is not drawn). artifact=True: no document tags,
        the accent on :root, safe-area gutters, a claude:search line (Claude artifact)."""
        bar, panels = self.panels()
        check(panels)
        style = self.style()
        scripts = "\n".join([THEME_JS, f"<script>\n{JS}</script>"] + self.js_parts
                            + ([f"<script>\n{DOWNLOAD_JS}</script>"] if self.download else []))
        body = (f'{svgkit.sprite(self.icons)}\n<main>\n{self.head_html(bar)}\n{panels}\n'
                f'<footer>{footer}</footer>\n</main>\n{scripts}\n')
        if artifact:
            style = svgkit.artifact_style(style, self.accent, keep=self.keep_accents, note=False)
            search = f'<meta name="claude:search" content="{_html.escape(self.search)}">\n' if self.search else ""
            return (f'<title>{svgkit.esc(self.artifact_title)}</title>\n{search}'
                    f'<meta name="claude:viewport-fit-sides" content="cover">\n{style}\n{body}')
        comment = f"<!-- {self.comment} -->\n" if self.comment else ""
        return (f'<!doctype html>\n<html lang="en" data-accent="{self.accent}">\n{comment}<head>\n<meta charset="utf-8">\n'
                f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{svgkit.esc(self.title)}</title>\n'
                f'{style}\n</head>\n<body>\n{body}</body>\n</html>\n')

    def order(self):
        """Figure keys in the order they appear on the page."""
        _, panels = self.panels()
        seen = re.findall(r'<figure class="zfig" data-fig="([^"]+)"', panels)
        return [k for k in dict.fromkeys(seen) if k in self.figs]

    def book(self, model, scope=None, legend=None, zone_icons=None, strict=True, accent=None, plain_rows=True):
        """The draw.io file: a sheet per figure in page order, each "after" table right behind its figure, then the
        other tables. Legends and notes name the sheet that holds the matching table or drawing."""
        from svgdrawio import Book
        self.book_opts = dict(model=model, scope=scope, legend=legend, zone_icons=zone_icons, strict=strict, accent=accent)
        bk = Book(model, accent=accent or self.accent, scope=scope, legend=legend, zone_icons=zone_icons, strict=strict)
        plan, no = self.sheet_plan(), self.sheet_numbers()
        for kind, x in plan:
            if kind == "fig":
                f = self.figs[x]
                opts = dict(f["sheet"] or {})
                arrow = [t for t in self.tables if t["fig"] == x and t["numbers"] == "arrow"]
                box = [t for t in self.tables if t["fig"] == x and t["numbers"] == "box"]
                text = (f"Numbered in the table on sheet {no[arrow[0]['key']]}" if arrow else
                        f"Step numbers: the table on sheet {no[box[0]['key']]}" if box else "Numbered on the page")
                from svgdrawio import has_numbers
                numbered = bool(arrow) or has_numbers(getattr(f["d"], "d", f["d"]))
                bk.diagram(x, f["title"], f["d"], opts.get("note") or plain(f["caption"]), numbered, opts.get("words"), text,
                           model=opts.get("model"), scope=opts.get("scope"))
            else:
                t = x
                fopts = dict((self.figs.get(t["fig"]) or {}).get("sheet") or {})
                opts = dict(fopts, **(t["sheet"] or {}))
                note = t["note"]
                if note is None and t["numbers"] and t["fig"] in self.figs:
                    what = "arrow" if t["numbers"] == "arrow" else "box"
                    note = f"Each number matches a numbered {what} on sheet {no.get(t['fig'], '?')}, {self.figs[t['fig']]['title']}."
                rows = [[plain(str(c)) if plain_rows else str(c) for c in r] for r in t["rows"]]
                bk.table(t["key"], t["title"], t["columns"], rows, note=note, key_cols=t["key_cols"],
                         model=opts.get("model"), scope=opts.get("scope"))
        return bk

    def write_drawio(self, path, model, zip_path=None, copies=(), scope=None, legend=None, zone_icons=None,
                     strict=True):
        """Only the draw.io file (and its zip, and copies such as an artifact's .xml). Returns the Book."""
        bk = self.book(model, scope=scope, legend=legend, zone_icons=zone_icons, strict=strict)
        bk.write(str(path), zip_path=str(zip_path) if zip_path else None, copies=[str(c) for c in copies])
        return bk

    def write(self, html_path, footer, artifact_dir=None, model=None, scope=None, legend=None, zone_icons=None,
              strict=True, quiet=False, artifact_name="index.html"):
        """Write the local page; with artifact_dir its index.html and <slug>.drawio.xml; with model the draw.io file
        and its zip next to the local page. strict=True (the default) stops on an arrow whose end touches no box;
        pass False for drawings that point at the page edge on purpose. Returns the Book (or None)."""
        out = Path(html_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(self.render(footer), encoding="utf-8")
        say = (lambda *a: None) if quiet else print
        say(f"wrote {out} ({out.stat().st_size / 1024:.0f} KB); svgkit warnings: {len(svgkit.WARNINGS)}")
        if artifact_dir:
            art = Path(artifact_dir) / artifact_name
            art.parent.mkdir(parents=True, exist_ok=True)
            art.write_text(self.render(footer, artifact=True), encoding="utf-8")
            say(f"wrote {art}")
        bk = None
        if model:
            bk = self.book(model, scope=scope, legend=legend, zone_icons=zone_icons, strict=strict)
            dio = out.parent / f"{self.slug}.drawio"
            copies = [Path(artifact_dir) / f"{self.slug}.drawio.xml"] if artifact_dir else []
            n = bk.write(str(dio), zip_path=str(out.parent / f"{self.slug}-drawio.zip"), copies=[str(c) for c in copies])
            if n != self.n_sheets():
                raise ValueError(f"draw.io has {n} sheets, the page says {self.n_sheets()}")
            say(f"wrote {dio} and {self.slug}-drawio.zip ({n} sheets)" + (f" and {copies[0]}" if copies else ""))
            say(bk.summary())
        return bk


def _number_h2(body, tab_no):
    """Give each h2 of a tab its number: tab.section. An h2 with data-nonum keeps none."""
    k = [0]

    def one(m):
        if "data-nonum" in m.group(1):
            return m.group(0)
        k[0] += 1
        return f'<h2{m.group(1)}><span class="secno">{tab_no}.{k[0]}</span>'
    return re.sub(r"<h2\b([^>]*)>", one, body)


def check(html):
    """Problems a reader would hit. A duplicate id that something points at (an arrow marker, a link) stops the build;
    other duplicate ids and links to ids that are not on the page are reported."""
    ids = re.findall(r'\sid="([^"]+)"', html)
    seen, dup = set(), set()
    for i in ids:
        (dup if i in seen else seen).add(i)
    used = set(re.findall(r'url\(#([^)]+)\)', html)) | set(re.findall(r'<a\s[^>]*href="#([^"]+)"', html))
    bad = sorted(dup & used)
    if bad:
        raise ValueError(f"duplicate ids that are pointed at (give each drawing its own sfx, or resuffix()): {', '.join(bad[:12])}")
    for i in sorted(dup):
        print(f"tabpage: id {i} is on the page more than once", file=sys.stderr)
    missing = sorted(set(re.findall(r'<a\s[^>]*href="#([^"]+)"', html)) - seen - {"tabtop", "dl-drawio", "dl-msg"})
    for m in missing:
        print(f"tabpage: link to #{m}, which is not on the page", file=sys.stderr)
    return missing
