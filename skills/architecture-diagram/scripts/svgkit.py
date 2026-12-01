#!/usr/bin/env python3
"""svgkit: write architecture-diagram pages from Python instead of by hand.

It does the arithmetic that hand-written SVG gets wrong: text baselines for any number
of subtitle lines, chip sizes, icon tiles, halos, badges, marker ids, and a warning when
a line of text is too wide for its box. Colours, fonts and the theme switch still come
from template.html, so pages look the same as hand-written ones.

    import sys; sys.path.insert(0, "<skill>/scripts")
    from svgkit import Diagram, page

    d = Diagram(1200, 740, "One paragraph that describes the whole flow.")   # markers a, h, d
    d.zone(20, 20, 1160, 112, "User's device", note="browser")
    d.box(60, 54, 240, 62, "Web app", ["React · Vite"], icon="g-globe")
    d.box(420, 54, 360, 62, "API", ["FastAPI · Container App"], hot=True, icon="ic-aca")
    d.edge(300, 85, 420, 85, label="HTTPS", label_at=(360, 70), n=1)       # badge 1 on the line
    z = Diagram(1200, 430, "Zoom-in description.", sfx="2")                 # markers a2, h2, d2
    html = page(title="Example Architecture", h1="How Example fits together",
                lede="…", sections=[("The whole system", d.figure("…caption…")), …],
                rules=[("Rule.", "Reason.")], footer="Commit …", accent="blue")
    open("example.html", "w").write(html)

Rules it follows (see SKILL.md and reference/primitives.md):
  * Icon tiles sit half outside the box's top-right corner, so they never touch centred text.
  * ic-* icons are Microsoft Azure service icons and keep their colours; g-* glyphs are ink.
  * page() takes the style block and the theme switch from template.html, never from a page
    you generated before (re-reading your own output would copy its additions twice).
  * page(artifact=True) writes no <html>/<head>/<body>, starts with <title> and the
    viewport-fit meta, puts the accent on the bare :root rule and uses safe-area gutters.

Standard library only (Python 3.8+).
"""
import html as _html
import os
import re
import sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACCENTS = {  # light, light soft, dark, dark soft (same values as template.html)
    "orange": ("#b4510f", "#fdf1e8", "#f09a5c", "#3a291c"),
    "blue": ("#1d5bbf", "#ebf2fc", "#7eaef5", "#1c2a40"),
    "green": ("#1d7646", "#e8f5ed", "#63c48e", "#19322a"),
    "teal": ("#0e6f7a", "#e4f3f4", "#4fc1cc", "#163236"),
    "purple": ("#5b45b5", "#f0edfb", "#a99bf2", "#262242"),
    "red": ("#b3262f", "#fcecec", "#f28b8f", "#3c1f22"),
    "graphite": ("#3d4856", "#eceff3", "#b6c0cc", "#2b3138"),
}
# Rough text widths in SVG units per character (system-ui); generous on purpose.
CHAR_W = {"t": 7.4, "s": 6.3, "l": 6.3, "ct": 6.9, "cs": 6.05, "z": 7.15}
WARNINGS = []


def esc(s):
    """Escape text for SVG unless it already holds an entity or markup."""
    return s if ("&" in s and ";" in s) or "<" in s and ">" in s else _html.escape(s, quote=False)


def text_w(s, kind):
    plain = re.sub(r"&[#a-z0-9]+;", "x", re.sub(r"<[^>]+>", "", s))
    return len(plain) * CHAR_W[kind]


def _warn(msg):
    WARNINGS.append(msg)
    print("svgkit: " + msg, file=sys.stderr)


def _fmt(v):
    return ("%.1f" % v).rstrip("0").rstrip(".")


class Diagram:
    def __init__(self, width, height, aria, sfx=""):
        self.w, self.h, self.aria, self.sfx = width, height, aria, sfx
        self.zones, self.legend_parts, self.boxes, self.edges, self.badges = [], [], [], [], []
        self.icons_used = set()

    # ── zones ──────────────────────────────────────────────────────────
    def zone(self, x, y, w, h, label, note=None, inner=False):
        """A deployment boundary. inner=True for a zone inside a zone (rx 11)."""
        p = [f'<rect class="zone" x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(w)}" height="{_fmt(h)}" rx="{11 if inner else 14}"/>',
             f'<text class="z" x="{_fmt(x + 16)}" y="{_fmt(y + 22)}">{esc(label)}</text>']
        if note:
            p.append(f'<text class="s" x="{_fmt(x + w - 16)}" y="{_fmt(y + 22)}" text-anchor="end">{esc(note)}</text>')
            if text_w(label, "z") + text_w(note, "s") + 40 > w:
                _warn(f"zone '{label}': label and note may meet ({w} wide)")
        self.zones.append("\n".join(p))

    # ── boxes ──────────────────────────────────────────────────────────
    def box(self, x, y, w, h, title, subs=(), hot=False, icon=None, rx=None):
        """A component. Title and subtitle lines are centred and spaced for any line count."""
        subs = list(subs)
        c = x + w / 2
        n = len(subs)
        tb = y + h / 2 - (19 + 17 * (n - 1)) / 2 + 5 if n else y + h / 2 + 5
        p = [f'<rect class="{"hot" if hot else "box"}" x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(w)}" height="{_fmt(h)}" rx="{rx or (10 if hot else 9)}"/>',
             f'<text class="t m" x="{_fmt(c)}" y="{_fmt(tb)}">{esc(title)}</text>']
        for i, s in enumerate(subs):
            p.append(f'<text class="s m" x="{_fmt(c)}" y="{_fmt(tb + 19 + 17 * i)}">{esc(s)}</text>')
        for s, k in [(title, "t")] + [(s, "s") for s in subs]:
            if text_w(s, k) > w - 24:
                _warn(f"box '{title}': '{s}' is about {text_w(s, k):.0f} wide for a {w}-wide box")
        if tb - y < 20 or (y + h) - (tb + 17 * max(n - 1, 0) + (19 if n else 0)) < 9:
            _warn(f"box '{title}': {h} is too short for {n} subtitle lines")
        if icon:
            p.append(self.icon_tile(x, y, w, icon, hot))
        self.boxes.append("\n".join(p))
        return (x, y, w, h)

    def panel(self, x, y, w, h, title, hot=False, icon=None, title_y=22):
        """A box with a title at the top only, to hold chips."""
        p = [f'<rect class="{"hot" if hot else "box"}" x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(w)}" height="{_fmt(h)}" rx="10"/>',
             f'<text class="t m" x="{_fmt(x + w / 2)}" y="{_fmt(y + title_y)}">{esc(title)}</text>']
        if icon:
            p.append(self.icon_tile(x, y, w, icon, hot))
        self.boxes.append("\n".join(p))

    def chips(self, x, y, w, items, cols=None, h=None, gap=8, row_gap=6):
        """Chips in a grid inside a parent: x, y, w are the area inside the parent (10 in from its sides).
        items: list of str (title only) or (title, subtitle). Returns the bottom y."""
        cols = cols or len(items)
        cw = (w - gap * (cols - 1)) / cols
        two = any(isinstance(i, tuple) for i in items)
        h = h or (50 if two else 30)
        for k, it in enumerate(items):
            r, c = divmod(k, cols)
            cx, cy = x + c * (cw + gap), y + r * (h + row_gap)
            t, s = (it if isinstance(it, tuple) else (it, None))
            mid = cx + cw / 2
            p = [f'<rect class="chip" x="{_fmt(cx)}" y="{_fmt(cy)}" width="{_fmt(cw)}" height="{h}" rx="7"/>']
            if s:
                p += [f'<text class="ct m" x="{_fmt(mid)}" y="{_fmt(cy + h / 2 - 3)}">{esc(t)}</text>',
                      f'<text class="cs m" x="{_fmt(mid)}" y="{_fmt(cy + h / 2 + 13)}">{esc(s)}</text>']
            else:
                p.append(f'<text class="ct m" x="{_fmt(mid)}" y="{_fmt(cy + h / 2 + 4.5)}">{esc(t)}</text>')
            for txt, kind in [(t, "ct")] + ([(s, "cs")] if s else []):
                if text_w(txt, kind) > cw - 12:
                    _warn(f"chip '{t}': '{txt}' is about {text_w(txt, kind):.0f} wide for a {cw:.0f}-wide chip")
            self.boxes.append("".join(p))
        rows = (len(items) + cols - 1) // cols
        return y + rows * h + (rows - 1) * row_gap

    def chip_list(self, x, y, w, h, title, lines):
        """One chip with a title and short lines, e.g. a group of tool names."""
        mid = x + w / 2
        p = [f'<rect class="chip" x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(w)}" height="{h}" rx="7"/>',
             f'<text class="ct m" x="{_fmt(mid)}" y="{_fmt(y + 21)}">{esc(title)}</text>']
        for i, l in enumerate(lines):
            p.append(f'<text class="cs m" x="{_fmt(mid)}" y="{_fmt(y + 39 + 15 * i)}">{esc(l)}</text>')
            if text_w(l, "cs") > w - 12:
                _warn(f"chip list '{title}': '{l}' too wide")
        if 39 + 15 * (len(lines) - 1) + 8 > h:
            _warn(f"chip list '{title}': {h} is too short for {len(lines)} lines")
        self.boxes.append("".join(p))

    def icon_tile(self, x, y, w, icon, hot=False):
        """A 22-unit tile on the box's top edge (14 above, 8 inside), 12 in from its right side.
        8 inside keeps it clear of a title whose baseline is 23 or more below the top."""
        self.icons_used.add(icon)
        tx, ty = x + w - 34, y - 14
        cls = "" if icon.startswith("ic-") else ' class="gi"'
        return (f'<rect class="{"tile-hot" if hot else "tile"}" x="{_fmt(tx)}" y="{_fmt(ty)}" width="22" height="22" rx="6"/>'
                f'<use href="#{icon}"{cls} x="{_fmt(tx + 3)}" y="{_fmt(ty + 3)}" width="16" height="16"/>')

    def bare(self, x, y, lines):
        """An endpoint outside the frame: bold title lines, no box."""
        self.boxes.append("".join(f'<text class="t" x="{_fmt(x)}" y="{_fmt(y + 18 * i)}">{esc(l)}</text>'
                                  for i, l in enumerate(lines)))

    # ── edges, labels, badges ──────────────────────────────────────────
    def _m(self, kind):
        return {"edge": "a", "edge-hot": "h", "edge-dash": "d"}[kind] + self.sfx

    def edge(self, x1, y1, x2, y2, kind="edge", both=False, label=None, label_at=None, below=None,
             below_at=None, n=None, n_at=None, halos=()):
        """A straight edge. label_at is (x, y); for a horizontal edge it defaults to 18 above the
        middle (centred), for a vertical one to 36 right of the line at its middle (badge on the line).
        below / below_at: a second label under a horizontal edge (auth or key). halos: x (horizontal
        edge) or y (vertical edge) positions where the edge crosses a zone border."""
        m = self._m(kind)
        ms = f' marker-start="url(#{m})"' if both else ""
        horiz = y1 == y2
        out = []
        for hpos in halos:
            out.append(self.halo(hpos, y1) if horiz else self.halo(x1, hpos, vertical=True))
        out.append(f'<line class="{kind}" x1="{_fmt(x1)}" y1="{_fmt(y1)}" x2="{_fmt(x2)}" y2="{_fmt(y2)}"{ms} marker-end="url(#{m})"/>')
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        if label:
            if horiz:
                lx, ly = label_at or (mx, y1 - 18 + 3)
                out.append(f'<text class="l m" x="{_fmt(lx)}" y="{_fmt(ly)}">{esc(label)}</text>')
                if text_w(label, "l") > abs(x2 - x1) - 8:
                    _warn(f"edge label '{label}' is wider than its gap ({abs(x2 - x1):.0f})")
            else:
                lx, ly = label_at or (x1 + (36 if n is not None else 12), my + 4)
                anchor = ' text-anchor="end"' if lx < x1 else ""
                out.append(f'<text class="l" x="{_fmt(lx)}" y="{_fmt(ly)}"{anchor}>{esc(label)}</text>')
        if below:
            bx, by = below_at or (mx, y1 + 28)
            out.append(f'<text class="l m" x="{_fmt(bx)}" y="{_fmt(by)}">{esc(below)}</text>')
        self.edges.append("\n".join(out))
        if n is not None:
            self.badge(*(n_at or (mx, my if not horiz or not label else y1)), n)

    def path(self, d, kind="edge", both=False, label=None, label_at=None, n=None, n_at=None, halos=()):
        """An edge with corners: d uses only M, H and V (at most two bends). halos: (x, y) points."""
        if re.search(r"[^MHV0-9.\s-]", d):
            _warn(f"path '{d}': use only M, H and V")
        m = self._m(kind)
        ms = f' marker-start="url(#{m})"' if both else ""
        out = [self.halo(x, y, vertical=v) for x, y, v in [(h[0], h[1], h[2] if len(h) > 2 else False) for h in halos]]
        out.append(f'<path class="{kind}" d="{d}"{ms} marker-end="url(#{m})"/>')
        if label:
            out.append(f'<text class="l m" x="{_fmt(label_at[0])}" y="{_fmt(label_at[1])}">{esc(label)}</text>')
        self.edges.append("\n".join(out))
        if n is not None and n_at:
            self.badge(*n_at, n)

    def label(self, x, y, text, anchor="middle"):
        a = {"middle": ' text-anchor="middle"', "end": ' text-anchor="end"', "start": ""}[anchor]
        self.edges.append(f'<text class="l" x="{_fmt(x)}" y="{_fmt(y)}"{a}>{esc(text)}</text>')

    @staticmethod
    def halo(x, y, vertical=False):
        """A short stroke in the zone colour that lifts an edge off a zone border it crosses."""
        if vertical:
            return f'<line class="halo" x1="{_fmt(x)}" y1="{_fmt(y - 4)}" x2="{_fmt(x)}" y2="{_fmt(y + 4)}"/>'
        return f'<line class="halo" x1="{_fmt(x - 4)}" y1="{_fmt(y)}" x2="{_fmt(x + 4)}" y2="{_fmt(y)}"/>'

    def badge(self, cx, cy, n):
        self.badges.append(f'<circle class="badge" cx="{_fmt(cx)}" cy="{_fmt(cy)}" r="10"/>'
                           f'<text class="n" x="{_fmt(cx)}" y="{_fmt(cy + 4)}">{n}</text>')

    def legend(self, x, y, rows, badge_text="Numbered in the table below"):
        """rows: list of (kind, text) with kind edge, edge-hot or edge-dash. List only kinds you use."""
        p = [f'<text class="z" x="{_fmt(x)}" y="{_fmt(y)}">How to read this</text>']
        yy = y + 26
        for kind, text in rows:
            p += [f'<line class="{kind}" x1="{_fmt(x)}" y1="{_fmt(yy)}" x2="{_fmt(x + 42)}" y2="{_fmt(yy)}" marker-end="url(#{self._m(kind)})"/>',
                  f'<text class="l" x="{_fmt(x + 54)}" y="{_fmt(yy + 4)}">{esc(text)}</text>']
            yy += 26
        if badge_text:
            p += [f'<circle class="badge" cx="{_fmt(x + 21)}" cy="{_fmt(yy)}" r="10"/><text class="n" x="{_fmt(x + 21)}" y="{_fmt(yy + 4)}">1</text>',
                  f'<text class="l" x="{_fmt(x + 54)}" y="{_fmt(yy + 4)}">{esc(badge_text)}</text>']
        self.legend_parts.append("\n".join(p))

    # ── output ─────────────────────────────────────────────────────────
    def svg(self):
        s = self.sfx
        defs = ("<defs>" + "".join(
            f'<marker id="{k}{s}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path class="{c}" d="M0 1 L9 5 L0 9 Z"/></marker>'
            for k, c in [("a", "marker-ink"), ("h", "marker-hot"), ("d", "marker-muted")]) + "</defs>")
        body = "\n".join(["<!-- Zones -->"] + self.zones + ["<!-- Legend -->"] + self.legend_parts +
                         ["<!-- Boxes -->"] + self.boxes + ["<!-- Edges -->"] + self.edges +
                         ["<!-- Badges -->"] + self.badges)
        return (f'<svg viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{_html.escape(self.aria)}">\n'
                f'{defs}\n{body}\n</svg>')

    def figure(self, caption, region="Diagram, scrollable", hint="Scroll sideways to see the whole diagram."):
        return (f'<figure>\n<div class="scroll" tabindex="0" role="region" aria-label="{esc(region)}">\n{self.svg()}\n</div>\n'
                f'<p class="hint">{hint}</p>\n<figcaption>{caption}</figcaption>\n</figure>')


# ── icons ──────────────────────────────────────────────────────────────
def sprite(used):
    """A hidden <svg> holding only the icons in `used`, plus the gradients, clip paths and masks they reference."""
    src = open(os.path.join(SKILL, "assets", "icons.svg"), encoding="utf-8").read()
    defs_m = re.search(r"<defs>(.*?)</defs>", src, re.S)
    # Shared defs an icon can reference: gradients, clip paths and masks. A gradient is either
    # self-closing (<linearGradient … href="#other"/>) or has a closing tag. Matching only the
    # closing-tag form let a self-closing one swallow the next gradient (ic-openai and ic-queue
    # lost their fill), and leaving out clipPath dropped ic-entapp's clip.
    grads = re.findall(r"(<(linearGradient|radialGradient|clipPath|mask)\b[^>]*?\bid=\"([^\"]+)\"[^>]*?(?:/>|>.*?</\2>))",
                       defs_m.group(1) if defs_m else "", re.S)
    syms, refs = [], set()
    for ic in sorted(used):
        m = re.search(r'<symbol id="%s"[^>]*>.*?</symbol>' % re.escape(ic), src, re.S)
        if not m:
            _warn(f"icon '{ic}' is not in assets/icons.svg")
            continue
        syms.append(m.group(0))
        refs |= set(re.findall(r"url\(#([^)]+)\)", m.group(0)))
    grown = True
    while grown:
        grown = False
        for g, _, gid in grads:
            if gid in refs:
                for h in re.findall(r'href="#([^"]+)"', g):
                    if h not in refs:
                        refs.add(h)
                        grown = True
    gdefs = "".join(g for g, _, gid in grads if gid in refs)
    return ('<svg class="sprite" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg">'
            f'<defs>{gdefs}</defs>{"".join(syms)}</svg>')


def icon_names():
    src = open(os.path.join(SKILL, "assets", "icons.svg"), encoding="utf-8").read()
    return re.findall(r'<symbol id="([^"]+)"', src)


# ── page ───────────────────────────────────────────────────────────────
ICON_CSS = """
  /* Icon tiles on box corners: neutral tile, glyphs in ink; Azure service icons keep their own colours */
  .tile { fill: var(--box); stroke: var(--line); stroke-width: 1; }
  .tile-hot { fill: var(--box); stroke: var(--accent); stroke-width: 1.3; }
  .gi { color: var(--ink); }
  .sprite { position: absolute; width: 0; height: 0; overflow: hidden; }"""


def page(title, h1, lede, sections, rules, footer, accent="orange", artifact=True, diagrams=()):
    """sections: list of (h2, html) in page order; rules: list of (bold rule, reason).
    diagrams: the Diagram objects on the page, so the sprite carries their icons."""
    tpl = open(os.path.join(SKILL, "template.html"), encoding="utf-8").read()
    style = re.search(r"<style>.*?</style>", tpl, re.S).group(0)
    switch = re.search(r"<!-- theme switch -->.*?<!-- /theme switch -->", tpl, re.S).group(0)
    script = re.search(r"<!-- theme switch script -->.*?<!-- /theme switch script -->", tpl, re.S).group(0)
    used = set().union(*[d.icons_used for d in diagrams]) if diagrams else set()
    if used:
        style = style.replace("</style>", ICON_CSS + "\n</style>")
    if artifact:
        if accent not in ACCENTS:
            raise ValueError("artifact=True needs a preset accent; paste a brand rule by hand")
        l, ls, d, ds = ACCENTS[accent]
        ol, ols, od, ods = ACCENTS["orange"]
        keep_orange = ("" if accent == "orange" else
                       rf'\1:root[data-accent="orange"]    {{ --accent-l: {ol}; --accent-soft-l: {ols}; --accent-d: {od}; --accent-soft-d: {ods}; }}')
        # An Artifact has no <html> tag to carry data-accent, so the chosen preset goes on the bare :root rule.
        style = re.sub(r"(\n\s*):root\s*\{ --accent-l:[^}]*\}",
                       rf"\1:root                          {{ --accent-l: {l}; --accent-soft-l: {ls}; --accent-d: {d}; --accent-soft-d: {ds}; }}  /* {accent}, set for this page */"
                       + keep_orange, style, count=1)
        style = style.replace("main { max-width: 1240px; margin: 0 auto; padding: 40px 24px 64px; }",
                              "main { max-width: 1240px; margin: 0 auto; padding-block: 40px 64px; "
                              "padding-left: max(24px, env(safe-area-inset-left, 0px)); padding-right: max(24px, env(safe-area-inset-right, 0px)); }")
        style = style.replace("main { padding: 28px 16px 48px; }",
                              "main { padding-block: 28px 48px; padding-left: max(16px, env(safe-area-inset-left, 0px)); "
                              "padding-right: max(16px, env(safe-area-inset-right, 0px)); }")
        style = style.replace("main { max-width: none; padding: 0; }", "main { max-width: none; padding-block: 0; }")
    body = [f'<div class="page-head">\n<h1>{h1}</h1>\n{switch}\n</div>', f'<p class="lede">{lede}</p>']
    for h2, content in sections:
        body.append(f"<h2>{h2}</h2>\n{content}")
    body.append("<h2>Rules this layout enforces</h2>\n<ul>\n" +
                "\n".join(f"<li><strong>{r}</strong> {why}</li>" for r, why in rules) + "\n</ul>")
    body.append(f"<footer>{footer}</footer>")
    main = "<main>\n" + "\n\n".join(body) + "\n</main>"
    spr = sprite(used) if used else ""
    if artifact:
        return (f'<title>{esc(title)}</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n'
                f'{style}\n{spr}\n{main}\n{script}\n')
    return (f'<!doctype html>\n<html lang="en" data-accent="{accent}">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{esc(title)}</title>\n'
            f'{style}\n</head>\n<body>\n{spr}\n{main}\n{script}\n</body>\n</html>\n')


def table(rows):
    """rows: list of (connection, how it connects, what it carries); numbered from 1."""
    body = "\n".join(f"<tr><td>{i}</td><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for i, (a, b, c) in enumerate(rows, 1))
    return ("<table>\n<thead><tr><th>#</th><th>Connection</th><th>How it connects</th><th>What it carries</th></tr></thead>\n"
            f"<tbody>\n{body}\n</tbody>\n</table>")


if __name__ == "__main__":
    if sys.argv[1:] == ["icons"]:
        print("\n".join(icon_names()))
    else:
        print(__doc__)
