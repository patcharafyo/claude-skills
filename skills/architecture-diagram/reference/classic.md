# Classic renderer

Use the parent skill folder as `<skill>`. Copy the template style, theme switch and script from `<skill>/template.html`, and replace all the example content. For larger diagrams read `reference/primitives.md` and use `scripts/svgkit.py` to generate the page from Python. Example imports are in its docstring. Use the professional blue default unless a specific palette was requested. Build the numbered connection table first and use the same numbers for badges. Give each SVG a unique marker suffix. Save the ordinary local page with `artifact=False`.

## Classic HTML layout

1. `div.page-head` holding the `h1` "How <system> fits together" and the theme switch
   (Auto, Light, Dark), then `p.lede`: one sentence that traces a request end to end.
2. `h2` "The whole system": the overview figure (legend inside the SVG, numbered
   badges), `p.hint`, and a one- or two-sentence `figcaption` giving the main idea.
3. `h2` "What each connection carries": the table, one row per badge.
4. `h2` "Inside the <part>: how each <piece> connects": one-sentence intro, zoom-in
   figure, caption.
5. `h2` "Rules this layout enforces": 3–6 bullets, each starting with a bold
   one-sentence rule followed by the reason or limit.
6. `footer`: the commit hash, the deployed image or version, the date, and optional
   connections not drawn.

Drop a section only when it truly has nothing to say (e.g. no zoom-in for a system with
no interesting inside). Include pipeline, environments, release and approvals in a full architecture document. Use the interactive generator for a corresponding draw.io file.

### Larger systems

When the user asks for more detail, or the system has two or three parts that each
deserve a closer look (an agent's routing, an ingest service, a vendor's API surface),
repeat section 4 for each relevant detail view, each "Inside the <part>: …" with its own marker
suffix (`2`, `3`, `4`). Put detail there rather than in the overview: the overview may
grow to about 920 units tall and 16 numbered connections, but past that it stops being
readable. Zoom-ins carry no badges; their caption and the table explain them.

## What the visual elements mean

Keep these meanings fixed so every diagram reads the same way.

- **Zone** (`.zone`): where it runs. Group services that share a boundary. Nest related zones and use the named resource group and environment where known. Zones are quiet on purpose (a tinted fill, a light rim, a muted label) so boxes stand in front; a zone inside a zone (`.zone.in`) is lighter with a dotted rim.
- **Box** (`.box`): one component. A title, and a subtitle of 2–4 facts joined by " · ".
- **Highlighted box** (`.hot`): the 1–3 components the story is about.
- **Chips** (`.chip`): alternatives ("one chosen per task") or instances (Project A, B).
- **Group** (`.group`): related boxes that share something but are not a deployment.
- **Solid arrow** (`.edge`): used while the system runs.
- **Dashed arrow** (`.edge-dash`): used only when deploying or starting.
- **Accent arrow** (`.edge-hot`): the highlighted component's paths in and out.
- **Badge** (`.badge`): a number that matches one table row. It takes its line's colour: `.badge.hot` on an accent arrow, `.badge.dash` on a dashed one (svgkit sets this).

- **Icon tile** (`.tile`, `.tile-hot`): a small icon on a box's top-right corner that says
  what kind of thing it is. Optional; see Icons.

Lines are horizontal or vertical only, never diagonal, never through a box. Every
arrow has a label. The legend lists only the arrow kinds the diagram uses.

When a system has two directions of the same protocol (for example an agent calling a
vendor's MCP server, and the vendor calling yours), use the accent arrow for that
protocol in both directions and name it in the legend ("MCP calls to the two MCP
servers"). The reader then sees the integration surface at a glance.

## Icons

Add icons when the user asks for icons or logos, or when the reader needs to tell many
services apart at a glance. One icon per box (none on chips), in a 22-unit tile that sits
on the box's top edge 12 in from its right side: 14 above the edge, 8 inside. That spot
never meets the centred title, edges entering the top centre, or zone labels on the left.
`svgkit` places it for you (`icon="ic-pg"`); by hand, see `reference/primitives.md`.

- **Azure services** use the official Microsoft icons (`ic-aca` Container App, `ic-pg`
  PostgreSQL, `ic-blob`, `ic-st`, `ic-queue`, `ic-kv`, `ic-foundry`, `ic-openai`, `ic-acr`,
  `ic-appreg`, `ic-vnet` and more). They keep their own colours; this is the one exception
  to the one-accent rule, and Microsoft allows these icons in architecture diagrams.
- **Everything else** uses a generic `g-*` glyph in ink (`g-agent`, `g-chat`, `g-people`,
  `g-folder`, `g-plug` for an MCP server, `g-link` for a connector, `g-scale` for legal,
  `g-sheet`, `g-calc`, `g-database`, `g-server`, `g-globe`, `g-key`, `g-shield`, …).
- **Never draw an imitation of another company's logo** (SharePoint, Excel, Harvey, a
  client's brand). Use a generic glyph, say so in the footer, and offer to place the
  official logo files if the user supplies them. Add a supplied logo as a `<symbol>` in
  the page's sprite with its own viewBox and use it like the others.
- Leave room for the tile: the first row of boxes inside a zone starts at least 40 below
  the zone's top (36 is enough when the box's right end is clear of the zone label and
  note), and a box needs a title baseline 23 or more below its top.

## Colour

The page has neutral greys plus **one accent colour**. The accent appears only on
highlighted boxes, their arrows, the focus outline and list bullets. Everything else
stays neutral; that restraint is what makes it look professional.

### Switching the accent

Set one attribute on the `<html>` tag:

```html
<html lang="en" data-accent="green">
```

| Accent | Light | Dark | Good for |
| --- | --- | --- | --- |
| `orange` | `#b4510f` | `#f09a5c` | Optional warm palette |
| `blue` (default) | `#1d5bbf` | `#7eaef5` | The safest corporate choice; reviews, exec readers |
| `green` | `#1d7646` | `#63c48e` | Operations, data pipelines, cost, the "healthy path" |
| `teal` | `#0e6f7a` | `#4fc1cc` | Cloud and infrastructure; a calmer alternative to blue |
| `purple` | `#5b45b5` | `#a99bf2` | AI and model features |
| `red` | `#b3262f` | `#f28b8f` | Only when the highlight is a security boundary, a risk or a failure path |
| `graphite` | `#3d4856` | `#b6c0cc` | Monochrome: printing, formal documents, sitting next to another brand. Highlighted lines are drawn thicker to stand out |

Each preset has a light and a dark value and adapts to the viewer's theme on its own.
`data-theme="light"` or `"dark"` on `<html>` forces a theme (e.g. for a screenshot).

### Light and dark: the theme switch

Every page carries the theme switch from `<skill>/template.html` beside the title: three buttons,
Auto, Light and Dark. Auto removes `data-theme`, so the page follows the viewer's system;
Light and Dark set `data-theme` on `<html>`. A `data-theme` already on the page is the
starting choice. The choice is remembered in that browser when storage is allowed, and
the page still works when it is not. The switch uses neutral colours only (the accent
appears only as its focus outline) and is hidden when printing.

Copy the markup between `<!-- theme switch -->` and `<!-- /theme switch -->` and the
script between `<!-- theme switch script -->` and `<!-- /theme switch script -->`
unchanged. On a page published without its own `<html>` tag (an Artifact), the script
still works: it sets the attribute on the document root. Put the accent preset's values
on the bare `:root` rule there, because no `data-accent` attribute can be set.

### Publishing as an Artifact

An Artifact page has no `<html>`, `<head>` or `<body>`. Start the file with `<title>` and
`<meta name="claude:viewport-fit-sides" content="cover">`, then the style block. Because
no `data-accent` can be set, put the chosen preset on the bare `:root` rule (keep a
`blue` rule so `accent.py check` still sees every preset), and give `main` the gutters
`padding-left: max(24px, env(safe-area-inset-left, 0px))` and the same on the right, with
`padding-block` for top and bottom. `svgkit.page(..., artifact=True)` does all of this.
A local preview of such a file has no viewport meta, so its phone-width check only
means something after publishing (or with a temporary meta while testing).

If the user just says a colour name ("make it greener", "use navy"), map it to the
nearest preset (navy → `blue`, mint → `green`, grey/black → `graphite`). Use a custom
accent only when they give a brand colour or none of the presets fit.

### Brand colour

```bash
python3 <skill>/scripts/accent.py make "#0b6e4f" brand
```

It adjusts the colour's lightness until it is readable on both light and dark pages,
prints a `:root[data-accent="brand"] { … }` rule and a contrast report. Paste the rule
under the other presets in the page's `<style>`, set `data-accent="brand"`, and say in
your reply if the colour had to be darkened or lightened noticeably.

### Colour rules

- One accent per page. Never add a second highlight colour, status colours or
  per-component colours.
- Never write a hex value in the SVG or inline styles. Use the classes; they read the
  tokens. (Azure icons in the sprite are the only exception.)
- Every diagram on the page uses the same accent.
- After any colour change, run
  `python3 <skill>/scripts/accent.py check <page>`;
  every preset must show PASS.

## Writing

- Plain words. Box titles are nouns ("Task queue"); arrow labels are short verb
  phrases ("queues the task") or protocol above / auth below ("HTTPS" / "gateway key").
- Use real names for resources, images and limits (e.g. `aigw-ca-prd`, "up to 20 tasks").
- The SVG `aria-label` describes the whole flow as a short paragraph, so the diagram
  makes sense without seeing it.
- The table's "What it carries" column says what data moves and who checks it.
- Tool and API names go in `code` in the table and as plain text in the SVG (chips for
  a tool list, grouped by purpose when there are more than six).
- A label that has to sit in the gap between two zones is one short word ("sync",
  "MCP", "OAuth"). Anything longer goes in the table, or the boxes move apart.
- No marketing words, no emoji, no exclamation marks.

## Check before reporting

1. Open the page in a browser you can drive (the built-in browser pane if there is one,
   otherwise a headless screenshot) at 1440 wide. If nothing here can render a page,
   do the other checks and say the visual check was not done. Run
   `<skill>/scripts/layout-check.js` there (paste the file into the JavaScript tool) and fix
   every line it reports, or say why one is acceptable. Then look at a screenshot for
   what it cannot see: arrows that miss their box, a crowded area, a weak hierarchy.
2. Click Light and Dark in the theme switch (or set `data-theme`), check the pressed
   button follows, and switch to mobile width (375). The SVG should
   scroll sideways with the hint showing; the table should stack.
3. Each badge number has exactly one table row, and every row has a badge (the layout
   check reports mismatches).
4. The legend lists exactly the arrow kinds used.
5. `accent.py check <page>` passes, and svgkit printed no warnings you left unexplained.
6. Every fact in the table can be pointed to in the code or config you read.

When reporting, name the output file, the accent used, and anything you left out of
the diagram on purpose.

## Flow parts and draw.io for a classic page

`Diagram` also draws flow parts: `step()` (a numbered step box), `layer()` (a platform layer with chips), `drop()`
(a dashed box for something unused, manual or outside the team) and `legend_boxes()`; `page()` adds their styles.
Every `Diagram` records its calls in `d.ops`, so `scripts/svgdrawio.py` turns the page's drawings into one editable
draw.io file. Quickest: `python3 <skill>/scripts/svgdrawio.py build.py -o page.drawio --zip` (one sheet per drawing,
titled by its section); in code, `svgdrawio.export([(title, d, caption), …], path, tables=[…])`; sheet by sheet,
`Book`. Start and end each arrow on a box edge so draw.io can attach it. See [draw.io from any project](tabbed.md#drawio-from-any-project).
