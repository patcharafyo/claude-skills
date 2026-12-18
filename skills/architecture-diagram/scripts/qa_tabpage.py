#!/usr/bin/env python3
"""Check a tabbed page (tabpage.Page output) in headless Chromium and take its pictures.

    python3 qa_tabpage.py PAGE.html OUTDIR [--no-shots] [--width 1440]

It opens every tab (and sub-tab) at desktop width, at 375 px and in dark mode, shoots every figure at 100 %, and
reports what a reader would trip over:
  - console errors and page errors;
  - a phone-width tab wider than the screen (the elements that stick out, outside the zoomable figures);
  - in-page links (#id) whose target does not open (a missing id, or a tab or sub-tab that does not show it);
  - figures whose drawing is empty, and a download link whose files are not next to the page.
Pictures go to OUTDIR: tab-<key>.png (desktop, full page), phone-<key>.png, dark-<key>.png, fig-<key>.png.
Exit code 1 when something was found. Needs Playwright with Chromium (as qa.py does).
"""

import argparse
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OVERFLOW_JS = """() => {
  const W = window.innerWidth, out = [];
  if (document.documentElement.scrollWidth <= W + 1) return out;
  for (const el of document.querySelectorAll('.tabpanel:not([hidden]) *, header *, main > :not(.tabpanel) *')) {
    if (el.closest('.zview, .scroll, pre, .tablewrap')) continue;
    const r = el.getBoundingClientRect();
    if (r.width && r.right > W + 1 && getComputedStyle(el).position !== 'fixed') {
      const id = el.id ? '#' + el.id : '', cl = el.classList.length ? '.' + [...el.classList].join('.') : '';
      out.push(`${el.tagName.toLowerCase()}${id}${cl} (${Math.round(r.right)} px)`);
    }
  }
  return out.filter((s, i) => out.indexOf(s) === i).slice(0, 5);
}"""

SHOWN_JS = """id => {
  const el = document.getElementById(id);
  if (!el) return 'missing';
  return el.getClientRects().length ? 'ok' : 'hidden';
}"""


def tabs(pg):
    return pg.eval_on_selector_all('.tabbar [role="tab"]', "els => els.map(e => e.id.replace(/^tb-/, ''))")


def open_tab(pg, key):
    pg.click(f"#tb-{key}")
    pg.wait_for_timeout(120)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("page")
    ap.add_argument("out")
    ap.add_argument("--no-shots", action="store_true", help="only check, take no pictures")
    ap.add_argument("--width", type=int, default=1440)
    a = ap.parse_args(argv)
    page, out = Path(a.page).resolve(), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    found, notes = [], []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": a.width, "height": 1000})
        pg.on("console", lambda m: found.append(f"console {m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: found.append(f"page error: {e}"))
        pg.goto(page.as_uri())
        pg.wait_for_timeout(300)
        keys = tabs(pg)
        if not keys:
            found.append("no tabs found (.tabbar [role=tab]): is this a tabpage.Page page?")

        # download link: the local page links to <slug>-drawio.zip next to it
        for href in pg.eval_on_selector_all("a.dlbtn[href]", "els => els.map(e => e.getAttribute('href'))"):
            if not (page.parent / href).exists():
                found.append(f"download link {href}: no such file next to the page")

        # desktop: every tab, every figure at 100 % (sticky bars would cover the top of a figure's picture)
        pg.evaluate("""() => { for (const el of document.querySelectorAll('body *'))
          if (getComputedStyle(el).position === 'sticky') el.style.position = 'static'; }""")
        figs = 0
        for k in keys:
            open_tab(pg, k)
            if not a.no_shots:
                pg.screenshot(path=str(out / f"tab-{k}.png"), full_page=True)
            for fk in pg.eval_on_selector_all(f"#tab-{k} figure.zfig",
                                              "els => els.map(e => e.dataset.fig || '')"):
                figs += 1
                sel = f'#tab-{k} figure.zfig[data-fig="{fk}"]' if fk else f"#tab-{k} figure.zfig"
                fig = pg.locator(sel).first
                if fig.locator("svg *").count() < 3:
                    found.append(f"figure {fk or '(no key)'} in tab {k}: the drawing is empty")
                if a.no_shots or not fk:
                    continue
                if not fig.is_visible():  # inside a closed sub-tab or the other version of a switch
                    for btn in pg.locator(f'#tab-{k} .vswitch button[data-show="both"]').all():
                        btn.click()
                base = pg.eval_on_selector(sel + " .zview", "v => parseFloat(v.style.getPropertyValue('--base')) || 1200")
                if base + 120 > a.width:
                    pg.set_viewport_size({"width": int(base) + 160, "height": 1000})
                fig.locator('[data-z="one"]').click()
                pg.mouse.move(0, 0)   # off the drawing: a pointer left on a number would lift its line in the picture
                pg.eval_on_selector(sel + " .zview", "v => { v.scrollLeft = 0; v.scrollTop = 0; v.dataset.ov = v.style.overflow; v.style.overflow = 'visible'; v.parentElement.style.overflow = 'visible'; }")
                svg = fig.locator("svg").first
                svg.scroll_into_view_if_needed()
                svg.screenshot(path=str(out / f"fig-{fk}.png"))
                pg.eval_on_selector(sel + " .zview", "v => { v.style.overflow = v.dataset.ov || ''; v.parentElement.style.overflow = ''; }")
                pg.set_viewport_size({"width": a.width, "height": 1000})

        # in-page links: each target must exist and show once its link is followed
        hrefs = pg.eval_on_selector_all('a[href^="#"]', "els => [...new Set(els.map(e => e.getAttribute('href')))]")
        broken = []
        for h in hrefs:
            if len(h) < 2:
                continue
            pg.evaluate("h => { location.hash = ''; location.hash = h; }", h)
            pg.wait_for_timeout(40)
            state = pg.evaluate(SHOWN_JS, h[1:])
            if state != "ok":
                broken.append(f"{h} ({state})")
        if broken:
            found.append(f"{len(broken)} in-page links do not open their target: " + ", ".join(broken[:12])
                         + (" …" if len(broken) > 12 else ""))

        # phone width: nothing but the figures may be wider than the screen
        pg.set_viewport_size({"width": 375, "height": 812})
        pg.wait_for_timeout(200)
        for k in keys:
            open_tab(pg, k)
            wide = pg.evaluate(OVERFLOW_JS)
            if wide:
                found.append(f"tab {k} at 375 px is wider than the screen: " + "; ".join(wide))
            if not a.no_shots:
                pg.screenshot(path=str(out / f"phone-{k}.png"))

        # dark mode
        pg.set_viewport_size({"width": a.width, "height": 1000})
        dark = pg.locator('[data-set-theme="dark"]')
        if dark.count():
            dark.first.click()
            for k in keys:
                open_tab(pg, k)
                if not a.no_shots:
                    pg.screenshot(path=str(out / f"dark-{k}.png"))
        else:
            notes.append("no theme switch ([data-set-theme]); dark mode follows the system only")
        b.close()

    print(f"{page.name}: {len(keys)} tabs, {figs} figures, {len(hrefs)} in-page links checked"
          + ("" if a.no_shots else f"; pictures in {out}"))
    for n in notes:
        print("  note: " + n)
    for f in found:
        print("  FOUND: " + f)
    if not found:
        print("  nothing found")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
