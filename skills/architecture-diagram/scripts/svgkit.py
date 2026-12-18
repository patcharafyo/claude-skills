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
from pathlib import Path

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
        self.ops = []          # what was drawn, in order: svgdrawio.py rebuilds the drawing in draw.io from it
        self.flow_used = False  # step(), layer() or drop() was used: page() then adds FLOW_CSS

    # ── zones ──────────────────────────────────────────────────────────
    def zone(self, x, y, w, h, label, note=None, inner=False):
        """A deployment boundary. inner=True for a zone inside a zone (rx 11)."""
        p = [f'<rect class="zone{" in" if inner else ""}" x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(w)}" height="{_fmt(h)}" rx="{11 if inner else 14}"/>',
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

    # ── flow parts: numbered steps, platform layers, dashed (not used) boxes ──
    def step(self, x, y, w, h, n, title, subs=(), hot=False, kind="box", icon=None):
        """A box with a numbered badge at its top-left and left-aligned text (a step in a flow).
        kind="drop" draws it dashed and dim: not used, done by hand, or outside the team."""
        self.ops.append(("box", (x, y, w, h, f"{n} · {title}" if n is not None else title, tuple(subs), hot, icon),
                         {"dashed": kind == "drop"}))
        self.flow_used = True
        cls = "hot" if hot else ("drop" if kind == "drop" else "box")
        p = [f'<rect class="{cls}" x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(w)}" height="{_fmt(h)}" rx="10"/>']
        tx = x + 16
        if n is not None:
            p.append(_group("bdg s", n, f'<circle class="badge{" hot" if hot else ""}" cx="{_fmt(x + 22)}" cy="{_fmt(y + 22)}" r="11"/>'
                                         f'<text class="n" x="{_fmt(x + 22)}" y="{_fmt(y + 26)}">{n}</text>'))
            tx = x + 42
        p.append(f'<text class="t" x="{_fmt(tx)}" y="{_fmt(y + 27)}">{esc(title)}</text>')
        for i, s in enumerate(subs):
            p.append(f'<text class="s{" dim" if kind == "drop" else ""}" x="{_fmt(x + 16)}" y="{_fmt(y + 50 + 17 * i)}">{esc(s)}</text>')
            if text_w(s, "s") > w - 28:
                _warn(f"step '{title}': '{s}' too wide for {w}")
        if text_w(title, "t") > w - (tx - x) - 12:
            _warn(f"step title '{title}' too wide for {w}")
        if subs and 50 + 17 * (len(subs) - 1) + 8 > h:
            _warn(f"step '{title}' too short ({h}) for {len(subs)} lines")
        if icon:
            p.append(self.icon_tile(x, y, w, icon, hot))
        self.boxes.append(_group("stp", n, "\n".join(p)))

    def layer(self, x, y, w, h, n, title, subs, chips, hot=False, kind="box", chip_cols=3, chip_h=44, head_w=300):
        """A platform layer: number, title and lines on the left, capability chips on the right."""
        self.ops.append(("panel", (x, y, w, h, f"{n} · {title}", hot, None), {"lines": tuple(subs), "dashed": kind == "drop"}))
        self.flow_used = True
        cls = "hot" if hot else ("drop" if kind == "drop" else "box")
        p = [f'<rect class="{cls}" x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(w)}" height="{_fmt(h)}" rx="12"/>',
             _group("bdg s", n, f'<circle class="badge{" hot" if hot else ""}" cx="{_fmt(x + 28)}" cy="{_fmt(y + 30)}" r="13"/>'
                                f'<text class="n big" x="{_fmt(x + 28)}" y="{_fmt(y + 35)}">{n}</text>'),
             f'<text class="lt" x="{_fmt(x + 52)}" y="{_fmt(y + 36)}">{esc(title)}</text>']
        for i, s in enumerate(subs):
            cls_s = "s" + (" th" if any("\u0e00" <= ch <= "\u0e7f" for ch in s) else "") + (" dim" if kind == "drop" else "")
            p.append(f'<text class="{cls_s}" x="{_fmt(x + 20)}" y="{_fmt(y + 62 + 18 * i)}">{esc(s)}</text>')
        self.boxes.append(_group("stp", n, "\n".join(p)))
        if chips:
            self.chips(x + head_w, y + 22, w - head_w - 18, chips, cols=chip_cols, h=chip_h)

    def drop(self, x, y, w, h, title, sub=None):
        """A dashed chip: a source or a part that is not connected, not used, or outside the team."""
        self.ops.append(("box", (x, y, w, h, title, (sub,) if sub else ()), {"dashed": True}))
        self.flow_used = True
        mid = x + w / 2
        p = [f'<rect class="drop" x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(w)}" height="{_fmt(h)}" rx="9"/>']
        if sub:
            p += [f'<text class="ct m dim" x="{_fmt(mid)}" y="{_fmt(y + h / 2 - 3)}">{esc(title)}</text>',
                  f'<text class="cs m" x="{_fmt(mid)}" y="{_fmt(y + h / 2 + 13)}">{esc(sub)}</text>']
        else:
            p.append(f'<text class="ct m dim" x="{_fmt(mid)}" y="{_fmt(y + h / 2 + 4.5)}">{esc(title)}</text>')
        self.boxes.append("".join(p))

    def legend_boxes(self, x, y, rows):
        """Legend rows for box kinds (hot, drop, box) under an edge legend: rows of (kind, text)."""
        self.ops.append(("legend_boxes", (x, y, tuple(rows)), {}))
        self.flow_used = True
        p = []
        for kind, text in rows:
            cls = {"hot": "hot", "drop": "drop", "box": "box"}[kind]
            p += [f'<rect class="{cls}" x="{_fmt(x)}" y="{_fmt(y - 9)}" width="42" height="18" rx="5"/>',
                  f'<text class="l" x="{_fmt(x + 54)}" y="{_fmt(y + 4)}">{esc(text)}</text>']
            y += 26
        self.legend_parts.append("\n".join(p))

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
        self.edges.append(_group("e", n, "\n".join(out)))
        if n is not None:
            self.badge(*(n_at or (mx, my if not horiz or not label else y1)), n, kind)

    def path(self, d, kind="edge", both=False, label=None, label_at=None, n=None, n_at=None, halos=()):
        """An edge with corners: d uses only M, H and V (at most two bends). halos: (x, y) points."""
        if re.search(r"[^MHV0-9.\s-]", d):
            _warn(f"path '{d}': use only M, H and V")
        m = self._m(kind)
        ms = f' marker-start="url(#{m})"' if both else ""
        out = [self.halo(x, y, vertical=v) for x, y, v in [(h[0], h[1], h[2] if len(h) > 2 else False) for h in halos]]
        out.append(f'<path class="{kind}" d="{round_path(d)}"{ms} marker-end="url(#{m})"/>')
        if label:
            out.append(f'<text class="l m" x="{_fmt(label_at[0])}" y="{_fmt(label_at[1])}">{esc(label)}</text>')
        self.edges.append(_group("e", n if n_at else None, "\n".join(out)))
        if n is not None and n_at:
            self.badge(*n_at, n, kind)

    def label(self, x, y, text, anchor="middle"):
        a = {"middle": ' text-anchor="middle"', "end": ' text-anchor="end"', "start": ""}[anchor]
        self.edges.append(f'<text class="l" x="{_fmt(x)}" y="{_fmt(y)}"{a}>{esc(text)}</text>')

    @staticmethod
    def halo(x, y, vertical=False):
        """A short stroke in the zone colour that lifts an edge off a zone border it crosses."""
        if vertical:
            return f'<line class="halo" x1="{_fmt(x)}" y1="{_fmt(y - 4)}" x2="{_fmt(x)}" y2="{_fmt(y + 4)}"/>'
        return f'<line class="halo" x1="{_fmt(x - 4)}" y1="{_fmt(y)}" x2="{_fmt(x + 4)}" y2="{_fmt(y)}"/>'

    def badge(self, cx, cy, n, kind="edge"):
        """A number on a line. kind: the line's kind, so the badge has its colour (accent on edge-hot, muted on edge-dash)."""
        tone = {"edge-hot": " hot", "edge-dash": " dash"}.get(kind, "")
        self.badges.append(_group("bdg", n, f'<circle class="badge{tone}" cx="{_fmt(cx)}" cy="{_fmt(cy)}" r="10"/>'
                                            f'<text class="n" x="{_fmt(cx)}" y="{_fmt(cy + 4)}">{n}</text>'))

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
        if not getattr(self, "_checked", False):  # once per drawing: labels on lines, arrows through boxes
            self._checked = True
            for msg in collisions(self):
                _warn(f"{self.aria.split('.')[0][:48]}: {msg}")
        s = self.sfx
        defs = ("<defs>" + "".join(
            f'<marker id="{k}{s}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path class="{c}" d="M0 1 L9.5 5 L0 9 L2.4 5 Z"/></marker>'
            for k, c in [("a", "marker-ink"), ("h", "marker-hot"), ("d", "marker-muted")]) + "</defs>")
        body = "\n".join(["<!-- Zones -->"] + self.zones + ["<!-- Legend -->"] + self.legend_parts +
                         ["<!-- Boxes -->"] + self.boxes + ["<!-- Edges -->"] + self.edges +
                         ["<!-- Badges -->"] + self.badges)
        return (f'<svg viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{_html.escape(self.aria)}">\n'
                f'{defs}\n{body}\n</svg>')

    def figure(self, caption, region="Diagram, scrollable", hint="Scroll sideways to see the whole diagram."):
        return (f'<figure>\n<div class="scroll" tabindex="0" role="region" aria-label="{esc(region)}">\n{self.svg()}\n</div>\n'
                f'<p class="hint">{hint}</p>\n<figcaption>{caption}</figcaption>\n</figure>')


def _group(cls, n, body):
    """One drawn part in a group. data-n is its number (an arrow's badge, a step), so a page script can find
    arrow 7 or step 3: tabpage.js shows that row of the table beside the number and lifts the line."""
    num = f' data-n="{_html.escape(str(n))}"' if n is not None else ""
    return f'<g class="{cls}"{num}>{body}</g>'


def round_path(d, r=9):
    """An M/H/V path with its corners rounded (radius r, less on a short leg). Drawn only: Diagram.ops keeps the
    plain path, so the overlap check and the draw.io export still see straight legs."""
    runs = []
    for seg_a, seg_b in _segments(d):
        if runs and runs[-1][-1] == seg_a:
            runs[-1].append(seg_b)
        else:
            runs.append([seg_a, seg_b])
    if not runs:
        return d
    out = []
    for pts in runs:
        pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
        out.append(f"M{_fmt(pts[0][0])} {_fmt(pts[0][1])}")
        for a, b, c in zip(pts, pts[1:], pts[2:]):
            la = abs(b[0] - a[0]) + abs(b[1] - a[1])
            lc = abs(c[0] - b[0]) + abs(c[1] - b[1])
            straight = (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1])
            k = 0 if straight else min(r, la / 2, lc / 2)
            if k < 1:
                out.append(f"L{_fmt(b[0])} {_fmt(b[1])}")
                continue
            p1 = (b[0] + (a[0] - b[0]) / la * k, b[1] + (a[1] - b[1]) / la * k)
            p2 = (b[0] + (c[0] - b[0]) / lc * k, b[1] + (c[1] - b[1]) / lc * k)
            out.append(f"L{_fmt(p1[0])} {_fmt(p1[1])} Q{_fmt(b[0])} {_fmt(b[1])} {_fmt(p2[0])} {_fmt(p2[1])}")
        out.append(f"L{_fmt(pts[-1][0])} {_fmt(pts[-1][1])}")
    return " ".join(out)


def _recorded(fn, as_name):
    def wrap(self, *a, **k):
        self.ops.append((as_name, a, k))
        return fn(self, *a, **k)
    wrap.__name__, wrap.__doc__ = fn.__name__, fn.__doc__
    return wrap


# Each call is kept in Diagram.ops, so svgdrawio.py can rebuild the drawing as editable draw.io cells.
# chip_list is kept as a box with lines, label as free text; step, layer and drop record themselves.
for _name, _as in (("zone", "zone"), ("box", "box"), ("panel", "panel"), ("chips", "chips"), ("chip_list", "box"),
                   ("edge", "edge"), ("path", "path"), ("label", "text"), ("legend", "legend")):
    setattr(Diagram, _name, _recorded(getattr(Diagram, _name), _as))


# ── overlap check ──────────────────────────────────────────────────────
_NAMES = {"edge": ("x1", "y1", "x2", "y2", "kind", "both", "label", "label_at", "below", "below_at", "n", "n_at"),
          "path": ("d", "kind", "both", "label", "label_at", "n", "n_at"),
          "text": ("x", "y", "text", "anchor"), "box": ("x", "y", "w", "h", "title"),
          "legend": ("x", "y", "rows", "badge_text")}


def _bind(name, a, k):
    return dict(zip(_NAMES[name], a), **k)


def _segments(d):
    pts, x, y = [], 0.0, 0.0
    for cmd, val in re.findall(r"([MHV])\s*(-?[\d.]+(?:[\s,]+-?[\d.]+)?)", d):
        nums = [float(v) for v in re.split(r"[\s,]+", val.strip())]
        if cmd == "M":
            x, y = nums[0], nums[1] if len(nums) > 1 else y
            pts.append([(x, y)])
            continue
        x, y = (nums[0], y) if cmd == "H" else (x, nums[0])
        pts[-1].append((x, y))
    return [(a, b) for run in pts for a, b in zip(run, run[1:])]


def _hits(seg, r):
    """Does segment seg = ((x1, y1), (x2, y2)) enter the open rectangle r = (x0, y0, x1, y1)? (Liang-Barsky)"""
    (x1, y1), (x2, y2) = seg
    dx, dy, t0, t1 = x2 - x1, y2 - y1, 0.0, 1.0
    for p, q in ((-dx, x1 - r[0]), (dx, r[2] - x1), (-dy, y1 - r[1]), (dy, r[3] - y1)):
        if p == 0:
            if q <= 0:
                return False
        else:
            t = q / p
            if p < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
    return t0 < t1


def _text_box(x, y, text, anchor="middle"):
    w = text_w(text, "l") * 0.85
    x0 = x - w / 2 if anchor == "middle" else x - w if anchor == "end" else x
    return (x0, y - 10, x0 + w, y + 2)


def _meets(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def collisions(d):
    """Places where the drawing will look wrong although every box fits its text: a label on a line or on another
    label, a label over a box, an arrow through a box or through the legend. Read from d.ops; returns messages."""
    segs, texts, boxes = [], [], []
    for name, a, k in getattr(d, "ops", []):
        if name not in _NAMES:
            continue
        v = _bind(name, a, k)
        if name == "edge":
            x1, y1, x2, y2 = v["x1"], v["y1"], v["x2"], v["y2"]
            me = f"arrow ({x1:g},{y1:g})→({x2:g},{y2:g})"
            segs.append((((x1, y1), (x2, y2)), me))
            if v.get("label"):
                if y1 == y2:
                    lx, ly = v.get("label_at") or ((x1 + x2) / 2, y1 - 15)
                    texts.append((_text_box(lx, ly, v["label"]), v["label"], me))
                else:
                    lx, ly = v.get("label_at") or (x1 + (36 if v.get("n") is not None else 12), (y1 + y2) / 2 + 4)
                    texts.append((_text_box(lx, ly, v["label"], "end" if lx < x1 else "start"), v["label"], me))
            if v.get("below"):
                bx, by = v.get("below_at") or ((x1 + x2) / 2, y1 + 28)
                texts.append((_text_box(bx, by, v["below"]), v["below"], me))
        elif name == "path":
            me = f"arrow '{v['d']}'"
            segs += [(sg, me) for sg in _segments(v["d"])]
            if v.get("label") and v.get("label_at"):
                texts.append((_text_box(*v["label_at"], v["label"]), v["label"], me))
        elif name == "text":
            texts.append((_text_box(v["x"], v["y"], v["text"], v.get("anchor", "middle")), v["text"], None))
        elif name == "box":
            boxes.append(((v["x"] + 3, v["y"] + 3, v["x"] + v["w"] - 3, v["y"] + v["h"] - 3), plain_text(v.get("title", ""))))
        elif name == "legend":
            rows = v.get("rows") or ()
            wide = max([text_w(t, "l") for _, t in rows] + [text_w(v.get("badge_text") or "", "l")]) * 0.85
            n = len(rows) + (1 if v.get("badge_text", "Numbered in the table below") else 0)
            boxes.append(((v["x"], v["y"] - 12, v["x"] + 54 + wide, v["y"] + 26 * n + 8), "the legend"))
    out = []
    for r, t, own in texts:
        for sg, who in segs:
            if who != own and _hits(sg, r):
                out.append(f"label '{plain_text(t)}' sits on {who}")
                break
        for br, title in boxes:
            if _meets(r, br):
                out.append(f"label '{plain_text(t)}' overlaps box '{title}'")
                break
    for i, (r, t, _) in enumerate(texts):
        for r2, t2, _ in texts[i + 1:]:
            if _meets(r, r2):
                out.append(f"labels '{plain_text(t)}' and '{plain_text(t2)}' overlap")
    for sg, who in segs:
        for br, title in boxes:
            if _hits(sg, br):
                out.append(f"{who} runs through box '{title}'")
    return list(dict.fromkeys(out))


def plain_text(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", str(s))).strip()


# ── icons ──────────────────────────────────────────────────────────────
def sprite(used):
    """A hidden <svg> holding only the icons in `used`, plus the gradients, clip paths and masks they reference."""
    src = Path(SKILL, "assets", "icons.svg").read_text(encoding="utf-8")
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
    src = Path(SKILL, "assets", "icons.svg").read_text(encoding="utf-8")
    return re.findall(r'<symbol id="([^"]+)"', src)


# ── page ───────────────────────────────────────────────────────────────
ICON_CSS = """
  /* Icon tiles on box corners: neutral tile, glyphs in ink; Azure service icons keep their own colours */
  .tile { fill: var(--box); stroke: var(--line); stroke-width: 1; }
  .tile-hot { fill: var(--box); stroke: var(--accent); stroke-width: 1.3; }
  .gi { color: var(--ink); }
  .sprite { position: absolute; width: 0; height: 0; overflow: hidden; }"""
FLOW_CSS = """
  /* Flow parts (step, layer, drop): layer titles, big layer numbers, Thai lines, dashed boxes and dim text */
  svg text.lt { font-size: 16px; font-weight: 700; }
  svg text.n.big { font-size: 13px; }
  svg text.th { font-size: 12px; }
  svg .drop { fill: none; stroke: var(--line); stroke-width: 1.2; stroke-dasharray: 5 4; }
  svg text.dim { fill: var(--muted); }"""


def artifact_style(style, accent, keep=(), note=True):
    """The template's style block made ready for a Claude artifact: the chosen preset on the bare :root rule (an
    artifact has no <html> tag to carry data-accent), other presets the page still uses kept, safe-area gutters."""
    if accent not in ACCENTS:
        raise ValueError("an artifact needs a preset accent; paste a brand rule by hand")
    l, ls, d, ds = ACCENTS[accent]
    extra = ""
    for k in keep:
        ol, ols, od, ods = ACCENTS[k]
        extra += rf'\1:root[data-accent="{k}"]    {{ --accent-l: {ol}; --accent-soft-l: {ols}; --accent-d: {od}; --accent-soft-d: {ods}; }}'
    style, n = re.subn(r"(\n\s*):root\s*\{ --accent-l:[^}]*\}",
                       rf"\1:root                          {{ --accent-l: {l}; --accent-soft-l: {ls}; --accent-d: {d}; --accent-soft-d: {ds}; }}"
                       + (f"  /* {accent}, set for this page */" if note else "") + extra, style, count=1)
    if n != 1:
        raise ValueError("style block has no :root accent rule")
    for a, b in [("main { max-width: 1240px; margin: 0 auto; padding: 40px 24px 64px; }",
                  "main { max-width: 1240px; margin: 0 auto; padding-block: 40px 64px; "
                  "padding-left: max(24px, env(safe-area-inset-left, 0px)); padding-right: max(24px, env(safe-area-inset-right, 0px)); }"),
                 ("main { padding: 28px 16px 48px; }",
                  "main { padding-block: 28px 48px; padding-left: max(16px, env(safe-area-inset-left, 0px)); "
                  "padding-right: max(16px, env(safe-area-inset-right, 0px)); }"),
                 ("main { max-width: none; padding: 0; }", "main { max-width: none; padding-block: 0; }")]:
        style = style.replace(a, b)
    return style



def page(title, h1, lede, sections, rules, footer, accent="blue", artifact=True, diagrams=()):
    """sections: list of (h2, html) in page order; rules: list of (bold rule, reason).
    diagrams: the Diagram objects on the page, so the sprite carries their icons."""
    tpl = Path(SKILL, "template.html").read_text(encoding="utf-8")
    style = re.search(r"<style>.*?</style>", tpl, re.S).group(0)
    switch = re.search(r"<!-- theme switch -->.*?<!-- /theme switch -->", tpl, re.S).group(0)
    script = re.search(r"<!-- theme switch script -->.*?<!-- /theme switch script -->", tpl, re.S).group(0)
    used = set().union(*[d.icons_used for d in diagrams]) if diagrams else set()
    if used:
        style = style.replace("</style>", ICON_CSS + "\n</style>")
    if any(getattr(d, "flow_used", False) for d in diagrams):
        style = style.replace("</style>", FLOW_CSS + "\n</style>")
    if artifact:
        style = artifact_style(style, accent, keep=() if accent == "blue" else ("blue",))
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
