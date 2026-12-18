# Tabbed review pages

One page that answers several questions about a system in tabs: an old and a new version side by side, a release or
security review, an architecture pack for business and engineering readers. Built from Python with
`scripts/tabpage.py` on top of `scripts/svgkit.py`; every drawing and the tables behind its numbers also go into one
editable draw.io file, and the same page can be published as a Claude artifact with a working download button.

Start from [the example](../examples/tabbed/build.py): copy it beside the project, run it once, then replace its content.

```bash
python3 <skill>/examples/tabbed/build.py /tmp/tabbed-example     # Python 3.8+, standard library only
```

## When to pick it

- **Pick it** when one page has to carry four or more questions (business view, flow, architecture, security, cost,
  open items), when two versions must be compared drawing by drawing, or when readers will want the drawings in
  draw.io. Pages that already cover one question each and are read by the same people can be merged into one
  tabbed page (see "Merge another page").
- **Classic page** (`svgkit.page`) when one overview, one table and a few zoom-ins are enough.
- **Interactive reader** (`architecture.py`, a JSON model) when the reader must search services, trace scenarios and
  keep links in sync across many views.

## The look: a drawing set

The page reads like a set of drawings handed over for review, and three kinds of number hold it together. Keep them;
they are how people point at things in a meeting ("tab 5", "4.2", "sheet 7", "line 13").

- **Tabs are numbered** in a text strip that sticks to the top; the open one is underlined in the accent. When the
  tabs do not fit, the strip scrolls and its cut edge fades.
- **Sections are numbered** tab.section (`4.1`, `4.2`): `render()` puts the number in every `h2` of a tab and in the
  section links. `Page(number_sections=False)` turns it off; `<h2 data-nonum>` skips one heading.
- **Every drawing is a sheet**: a frame with a top strip (sheet tag, title, zoom buttons), the drawing on a dotted
  sheet, and the caption as the frame's foot. The tag ("Sheet 7") is the drawing's sheet number in the draw.io file.
- **Numbers on a drawing answer to their table.** Pointing at a number on a line (or on a step) opens that row of the
  `conn_table` / `steps_table` as a note beside it, lifts the line and fades the rest; a click keeps the note open;
  pointing at a table row lifts its line. A table answers to the zoomable figure just before it (the usual
  `blk(page.fig(...), fold(..., conn_table(rows)))`), or to the figures you name: `conn_table(rows, fig="sec1")`,
  `fig=("sec1", "sec2")` when close-ups share the overview's numbers.
- **Small labels are monospace capitals** (column heads, key-figure labels, sheet tags, numbers); reading text is the
  system sans. One accent per page. Green and amber carry meaning only: `pill good` (Better), `pill gap` (Not yet);
  `pill new` and `v2` are the accent, `old`, `v1` and `less` are grey.
- Key figures show before → after with the old value dimmed: `kpis([(label, before, after, footnote)])`.

The styles are `assets/tabpage.css` (tokens at its top: `--good`, `--warn`, `--mono`, `--tabh`) over the template's
palette. A page's own styles go in `page.css()` and should use the tokens (`--ink`, `--muted`, `--line`, `--rim`,
`--soft`, `--zone`, `--box`, `--accent`, `--accent-soft`), never fixed colours, so both themes keep working.

## Shape of the page

1. **Header**: `h1` names the system and the question ("Order service: v1 and v2 compared"), the theme switch, a
   one- or two-sentence lede, `kpis()` with three or four before → after figures, a `meta()` row of short facts (what
   each version means on this page, the date), and the draw.io download row (`Page(download=True)`, the default).
2. **Tabs**, in reading order, 4–11 of them, each a noun a reader would look for: Business, Flow, Sync, Architecture,
   Security, Screens, Answers, Operations, What is left, Cost. Inside a tab:
   - `h2` with an `id` for each section; three or more give the tab its numbered section links (`data-nav="Short name"` shortens one).
   - a version pair: `vpair(name, (heading, body), (heading, body), labels=("v1", "v2"))`. The switch shows the
     first, the second or both; each body is usually `blk(page.fig(...), fold("What each of the N connections carries", conn_table(rows)))`.
   - tables: `vs_table` (topic, first, second, a tag: new, better, same, gap, less), `versions_table` (three or more
     versions, `cur=` shades the one in use), `steps_table`, `conn_table`, `kv_table` (settings), each stacked on
     phones with the column's name before the cell.
   - `verdict()` for the one-line conclusion, `.cards` / `.card.pick` for two or three options, `bar_rows()` for
     scores out of a scale, `shot()` for screenshots (a click opens them large, with numbered marks and a list),
     `rules()` for bold rule + why, `<p class="note">` for dates and caveats.
3. **Footer** (`write(footer=...)`): sources with commits, builds and dates read; what is not drawn; who may see it.

Write every heading and caption in plain words for the people who will read it. Put dates on facts read from a live
system ("read with az on 18 Dec 2026") and mark proposals as proposals.

## Drawings

- Draw with `svgkit.Diagram`; give each drawing its own marker suffix (`sfx="o1"`, `"o2"`, …). `render()` stops the
  build when two drawings share a marker id. A drawing made for another page keeps its suffix there: wrap it with
  `tp.resuffix(d, "sec1")` here.
- Flow parts on `Diagram`: `step(x, y, w, h, n, title, subs, hot=, kind="drop")` (a numbered step box),
  `layer(...)` (a platform layer with chips), `drop(...)` (a dashed box: not used, by hand, outside the team) and
  `legend_boxes(...)` (legend rows for box kinds). Number steps like the rows of their `steps_table`.
- Start and end every arrow exactly on a box edge (`x` of the box's side, `y` of its top or bottom). The page does not
  care, but draw.io attaches an arrow only to a box its end touches. `page.write()` refuses a loose end by default
  (`strict=False` keeps it as a floating point, e.g. an arrow that leaves the drawing on purpose); the command and
  `export()` only report them unless asked (`--strict`).
- Drawings need no styling from you: zones are quiet (tinted, a light rim, a muted label; `inner=True` gives a zone
  inside a zone a lighter fill and a dotted rim), boxes are white with a firm line and a soft shadow, chips are a tint
  of the box they sit in, `path()` corners are rounded, and a number badge takes its line's colour (accent on
  `edge-hot`, grey on `edge-dash`). Geometry is unchanged by any of this, so a drawing made before still fits.
- svgkit warns when text is wider than its box or gap, and (`svgkit.collisions(d)`, run once per drawing) when a
  label sits on a line, another label or a box, or an arrow runs through a box or the legend. It cannot see every
  clash: plan the grid on paper first (one grid for both versions keeps boxes in the same places), then look at
  every drawing (`qa_tabpage.py` shoots each one at 100 %).
- Icons: Azure services in `assets/icons.svg` carry Microsoft's icons; a service without one (Functions, Data Factory,
  a VM) takes a generic `g-*` glyph, said so in the footer.
- `page.fig(key, d, title, caption)` returns the zoomable figure and registers it for draw.io. `Page.raw_fig(svg, ...)`
  frames an SVG that is not a Diagram; it is left out of draw.io.

## The draw.io file

`page.write(..., model={"title", "version", "date"})` writes `<slug>.drawio` and `<slug>-drawio.zip` beside the page:
one sheet per figure in page order, each `after=True` table right behind its figure, then the other tables. Each sheet
has the drafting header (title, sheet number, the model stamp), an optional scope line, the caption as a note, and a
legend of the arrow kinds in use, worded from the drawing's own `legend()` or the defaults.

- Tables: `page.conn_sheet(key, title, rows, fig)` and `page.steps_sheet(...)` number their rows like the figure's arrows
  or steps, and the figure's legend names the table's sheet ("Numbered in the table on sheet 4"). `page.table_sheet(...)`
  takes any columns `[(head, width)]`.
- Per figure, `sheet={"model": …, "scope": …, "words": {"edge-hot": …}, "note": …}` overrides the book's frame, so a
  page can carry drawings from two sources, each with its own title block and scope line; `sheet=False` leaves it out.
- In the file every zone is a container, every box sits in its smallest zone or panel, chips sit in their panel, and
  arrows keep their exit and entry points, labels and number badges. Open it in draw.io (or the desktop app) and move
  a zone: what is inside moves with it.
- `page.write_drawio(path, model, zip_path=)` writes only the draw.io file (no HTML).

## draw.io from any project

The draw.io output does not need a tabbed page. Three ways, from least to most work:

```bash
# 1. a build script you already have: a tabbed page, a classic svgkit.page() page, or drawings alone
python3 <skill>/scripts/svgdrawio.py path/to/build.py -o out/system.drawio --zip --version 2.3 [--scope "…"] [-- script args]
```

The command runs the script as usual (it still writes its own page; `--import-only` only loads it) and collects every
`Diagram` it made. A tabbed page gives its own book: page order, its tables, the frame its `write()` used. A classic page
gives one sheet per drawing, titled by the `sections` entry (h2) that holds it, with the intro and caption as the note.
Anything else is titled by the drawing's aria text. `--strict` refuses arrows that touch no box.

```python
# 2. one call, for drawings in hand
from svgdrawio import export
export([("The whole system", d, "caption"), ("Inside the API", z2)], "out/system.drawio",
       model={"title": "Order service", "version": "v2.3"}, zip_path="out/system-drawio.zip",
       tables=[("What each connection carries", [("No.", 60), ("Connection", 330), ("What it carries", 660)], rows)])

# 3. sheet by sheet, with a scope line, legend words or a frame per sheet
from svgdrawio import Book
book = Book(model, scope="Scope of this drawing: …", legend={"edge-hot": "Carries the person's token"})
book.diagram("whole", "The whole system", d, "note", numbered_text="Numbered in the table on sheet 2")
book.table("conn", "What each connection carries", columns, rows, note="Each number matches …")
book.write("out/system.drawio", zip_path="out/system-drawio.zip")
```

## Publish as a Claude artifact

`page.write(..., artifact_dir=DIR)` also writes `DIR/index.html` (no document tags, the accent on `:root`, safe-area
gutters, a `claude:search` line from `Page(search=...)`) and `DIR/<slug>.drawio.xml`.

1. An artifact page may not start a download itself, the downloads capability saves `.zip` but not `.drawio` or `.xml`,
   and the artifact can serve the drawing only as `.xml`. So the published page fetches the `.xml` and wraps it in a
   one-file zip in the browser (`assets/drawio-download.js`); the local page simply links the zip on disk.
2. Declare the `downloads` capability on the artifact (file type zip) before publishing.
3. Publish both files with `publish_files` (`index.html` and `<slug>.drawio.xml`); republish both whenever drawings change.
4. Open the published page once, press the button, and open the saved file in draw.io.

Keep the audience in mind: a page holding real traces, names or figures stays private until the owner shares it.

## Merge another page

When two pages describe the same system (an architecture page and a security page), give the second its own tab
instead of linking between them:

- Guard the other page's build with `if __name__ == "__main__":` and load it with `runpy.run_path(..., run_name="x")`,
  so its drawings, rows, rules and footer are read without writing its file.
- Wrap its drawings with `tp.resuffix()`, reuse its draw.io frame through `sheet={...}`, and take headings, intros and
  captions from its source rather than copying them, so the two cannot drift.
- Keep the old section ids (`id="arch-sec"`) so links into the page still land, and leave a one-line pointer where the
  material used to be.

## Check before handing over

- The build prints svgkit warnings (text too wide, labels on lines, arrows through boxes), duplicate ids and links
  to missing ids; fix them.
- `python3 scripts/qa_tabpage.py PAGE.html OUTDIR` (Playwright with Chromium, as for `qa.py`) opens every tab at
  desktop width, at 375 px and in dark mode, shoots every figure at 100 %, and reports console errors, a tab wider
  than a phone, `#links` whose target does not open, empty drawings and a missing draw.io zip. Look at the pictures.
- In a browser, by hand, what the script cannot judge: every tab, a `#hash` link into a later tab and into a sub-tab, the version switch, zoom (buttons,
  Ctrl/⌘ + wheel, Full window, Escape), the lightbox, light and dark, and a 375 px wide phone (tables stack with labels).
- Open the `.drawio` file in draw.io (the desktop app, or app.diagrams.net for a file that may leave the machine):
  sheet count matches the page's line, boxes move with their zones, arrows stay attached. Without draw.io, the
  build's summary line per sheet (boxes, chips, arrows, loose ends) and `strict=True` are the check.
- When reworking an existing page onto the kit, compare computed styles element by element between the old and new
  page in one browser tab (store one set in `localStorage`, compare on the other); only intended changes should differ.
- `python3 -m unittest discover -s scripts -p 'test_tabpage.py'` runs the kit's own tests.

## API in brief

| Call | Does |
| --- | --- |
| `Page(title, h1, lede, slug, accent="blue", labels=("Ver.1","Ver.2"), search=, artifact_title=, keep_accents=(), comment=, download=True, number_sections=True)` | The page. `slug` names the draw.io files. |
| `page.head(html)` | Adds `kpis()` / `meta()` (or any HTML) under the lede. |
| `page.tab(key, title, html)` | Adds a tab; `#tab-<key>` opens it. |
| `page.fig(key, d, title, caption, sheet=None)` | A zoomable figure in a sheet frame, registered for draw.io; its tag shows its sheet number. |
| `page.sheet_numbers()` | Sheet number of each figure and table sheet, by key (for "see sheet 7" in your text). |
| `conn_table(rows, fig=)`, `steps_table(rows, fig=)` | Numbered tables; on the page their rows open from the numbers on the drawing. |
| `page.conn_sheet / steps_sheet / table_sheet` | Tables as draw.io sheets. |
| `page.css(text)`, `page.script(html)`, `page.uses(*diagrams)` | The page's own styles, scripts (listen for `tabpage:show`), and icons of drawings drawn outside `fig()`. |
| `page.render(footer, artifact=False)` | The HTML. |
| `page.book(model, scope=, legend=, zone_icons=, strict=False)` | The `svgdrawio.Book`. |
| `page.write(html_path, footer, artifact_dir=, model=, scope=, zone_icons=, strict=)` | All files. |
| `page.write_drawio(path, model, zip_path=)` | Only the draw.io file. |
| `svgkit.collisions(d)` | Labels on lines or boxes, arrows through boxes (also printed as warnings). |
| `qa_tabpage.py PAGE.html OUTDIR [--no-shots]` | Headless check and pictures of a finished page. |
| `svgdrawio.export(drawings, path, model=, zip_path=, tables=)`, `svgdrawio.py BUILD.py -o OUT` | draw.io for any drawings or build script. |
| `vs_table(groups, labels=, tags=)` | Topic, first, second, tag; `tags=dict(tp.TAGS, gap='<span class="pill gap">To confirm</span>')` rewords a tag. |
| `kv_table(rows, heads, label_cols=, widths=)`, `versions_table(rows, heads, labels, cur=, widths=)` | Any number of columns (a cost table: item, v1, v2, basis); `widths=("22%", "14%", "14%")` sets columns. |
| `vpair`, `fold`, `blk`, `pill`, `steps_table`, `conn_table`, `bar_rows`, `kpis`, `meta`, `verdict`, `rules`, `shot`, `resuffix`, `plain` | Parts. |
