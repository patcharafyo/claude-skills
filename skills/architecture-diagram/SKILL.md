---
name: architecture-diagram
description: Draw a system or architecture diagram as one self-contained HTML page with inline SVG (deployment zones, components with small service icons, numbered connections, a connection table and zoom-ins of the key parts) in a chosen accent colour (orange, blue, green, teal, purple, red, graphite or a brand colour), readable in light and dark mode. Use when asked for a system diagram, block diagram, architecture or flow diagram, "how X connects to Y", "how the app/chat/VM fit together", an integration or MCP connection map, to turn a design write-up into an architecture page, to add icons or logos to the boxes, or to recolour or update a page made this way.
---

# Architecture diagram

Produces one HTML page with an overview of the whole system, a table of what each
connection carries, a zoom-in of the part that matters most, and the rules the layout
enforces. `template.html` shows the finished result.

## Files in this skill

Paths are relative to this skill's folder, written `<skill>` below: the base directory
shown when the skill loads (in Claude Code, `~/.claude/skills/architecture-diagram`).

| File | Use |
| --- | --- |
| `template.html` | A finished, real page (the LLM Harness system). Copy it. Keep its `<style>` block, the theme switch markup and the theme switch script exactly; replace **all** of the content. None of its names, numbers or rules belong in a new diagram. |
| `reference/primitives.md` | Copy-paste SVG for zones, boxes, chips, edges, labels, badges, legend, plus spacing rules. Read it before placing anything. |
| `scripts/accent.py` | `check PAGE` verifies every accent's contrast. `make "#hex" NAME` builds a brand accent. |
| `scripts/svgkit.py` | Builds the SVG and the page from Python: text baselines, chips, icon tiles, halos, badges and marker ids come out right, and it warns when text is too wide for its box. Use it for anything over about ten boxes. `python3 svgkit.py icons` lists the icons. |
| `scripts/layout-check.js` | Paste into the browser's JavaScript tool on the rendered page. Lists overlapping labels, labels across borders or tiles, edges through labels or boxes, badge and table mismatches, and empty bands. |
| `assets/icons.svg` | The icon set: `ic-*` Microsoft Azure service icons (keep their colours) and `g-*` generic line glyphs (drawn in ink). `svgkit.sprite()` copies only the ones a page uses. |

## Workflow

1. **Collect facts from the code, not memory.** Find each component, how it is
   deployed, and every connection: protocol, port, auth or key, limits, who holds the
   secret. Search for things like `fetch(`, `listen(`, `ssh`, `docker`, env var names,
   infra files. Record the commit hash and anything optional you leave out.
   Read facts at the commit you will name (`git show <commit>:<path>`), not only in the
   working tree: an uncommitted change can move line numbers or tool counts. If the two
   differ, say so in the footer.
   When the source is a design write-up rather than code (a research page, a decision
   memo), take every component, route, limit and open question from it, mark proposed
   parts "proposed" in their subtitle, and keep unverified commercial or vendor claims
   in the table, not in the box titles.
   If there is no code to read (the user describes the system, or it lives elsewhere),
   use what they give you, ask about gaps that change the picture, and say in your
   reply which details you assumed.
2. **Write the connection table first.** One row per connection, in the order a request
   travels: # · Connection (A → B or A ↔ B) · How it connects · What it carries.
   These numbers become the badges.
3. **Choose the zones** (deployment boundaries: a device, a service, a VM, a shared
   service) and the **1–3 highlighted components** (what the reader should come away
   understanding). Everything else is neutral.
4. **Sketch the grid.** Request path down the centre column; external services in side
   zones left and right; storage at the bottom; deploy-only things in a corner.
5. **Build the page.** For a small diagram, copy `template.html`, set the accent, and
   replace the content section by section using `reference/primitives.md`. For a larger
   one, write a short Python script with `scripts/svgkit.py` (its docstring shows the
   pattern) and read every warning it prints. Always take the style block and the theme
   switch from `template.html`, never from a page you generated: re-reading your own
   output copies its additions twice. Output path: the one the user
   names; otherwise, in a repo with a `docs/` folder, `docs/<topic>/<name>.html`;
   otherwise, in a chat with no project folder, the place this environment uses for
   files it hands to the user; otherwise ask. Updating an existing page: edit it in
   place, keep its accent.
6. **Draw the zoom-in** of the highlighted part, one level deeper (processes, ports,
   protocols, tool names), using the same classes and its own marker ids (`a2`, `h2`,
   `d2`; with svgkit, `Diagram(..., sfx="2")`).
7. **Check the result** (see the end of this file) and fix what you find before reporting.

## Page structure (always this order)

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
no interesting inside). Never add other sections, with one exception below.

### Larger systems

When the user asks for more detail, or the system has two or three parts that each
deserve a closer look (an agent's routing, an ingest service, a vendor's API surface),
repeat section 4 up to three times, each "Inside the <part>: …" with its own marker
suffix (`2`, `3`, `4`). Put detail there rather than in the overview: the overview may
grow to about 920 units tall and 16 numbered connections, but past that it stops being
readable. Zoom-ins carry no badges; their caption and the table explain them.

## What the visual elements mean

Keep these meanings fixed so every diagram reads the same way.

- **Zone** (`.zone`): where it runs. One per machine, service or device.
- **Box** (`.box`): one component. A title, and a subtitle of 2–4 facts joined by " · ".
- **Highlighted box** (`.hot`): the 1–3 components the story is about.
- **Chips** (`.chip`): alternatives ("one chosen per task") or instances (Project A, B).
- **Group** (`.group`): related boxes that share something but are not a deployment.
- **Solid arrow** (`.edge`): used while the system runs.
- **Dashed arrow** (`.edge-dash`): used only when deploying or starting.
- **Accent arrow** (`.edge-hot`): the highlighted component's paths in and out.
- **Badge** (`.badge`): a number that matches one table row.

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
| `orange` (default) | `#b4510f` | `#f09a5c` | Warm, stands out; the current house look |
| `blue` | `#1d5bbf` | `#7eaef5` | The safest corporate choice; reviews, exec readers |
| `green` | `#1d7646` | `#63c48e` | Operations, data pipelines, cost, the "healthy path" |
| `teal` | `#0e6f7a` | `#4fc1cc` | Cloud and infrastructure; a calmer alternative to blue |
| `purple` | `#5b45b5` | `#a99bf2` | AI and model features |
| `red` | `#b3262f` | `#f28b8f` | Only when the highlight is a security boundary, a risk or a failure path |
| `graphite` | `#3d4856` | `#b6c0cc` | Monochrome: printing, formal documents, sitting next to another brand. Highlighted lines are drawn thicker to stand out |

Each preset has a light and a dark value and adapts to the viewer's theme on its own.
`data-theme="light"` or `"dark"` on `<html>` forces a theme (e.g. for a screenshot).

### Light and dark: the theme switch

Every page carries the theme switch from `template.html` beside the title: three buttons,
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
no `data-accent` can be set, put the chosen preset on the bare `:root` rule (keep an
`orange` rule so `accent.py check` still sees every preset), and give `main` the gutters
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
   `scripts/layout-check.js` there (paste the file into the JavaScript tool) and fix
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
