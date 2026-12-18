---
name: architecture-diagram
description: Build English system architecture diagrams, interactive component graphs, tabbed review pages and editable draw.io handoffs. Use for service dependencies, resource and data placement, request or Q&A traces, scenario results, release gates, and cost estimates in offline HTML; also for one page that compares two versions of a system (old vs new, Ver.1 vs Ver.2) or reviews it over several tabs (business, flow, sync, architecture, security, cost), for merging two architecture pages into one, and for saving every drawing of a page as one draw.io file, also from a published Claude artifact.
metadata:
  version: "4.4.0"
---

# Architecture Diagram

Start with what a reader needs to understand. Use the supplied examples as design references. Prepare English-only diagrams, controls, legends, scenario text and exports. Translate source prose before building and preserve resource identifiers. Do not add a language switch or package translated copies. Paths below are relative to this skill directory. Run helpers by absolute path when working elsewhere: `architecture.py`, `engineering.py` and `qa.py` need Python 3.10+; `svgkit.py`, `tabpage.py` and `svgdrawio.py` run on 3.8+; `qa.py` and `qa_tabpage.py` need Playwright with Chromium.

## Choose a deliverable

- **Interactive or editable** — use [the model guide](reference/model.md), [full example](examples/full-system.json) and `scripts/architecture.py`. Build diagrams, the connection table, scenario playback, evidence and editable costs from one reviewed JSON file. Provide the requested outputs. Preserve the model for updates.
- **Tabbed review or comparison page** — use [tabbed pages](reference/tabbed.md), `scripts/tabpage.py` and [the example](examples/tabbed/build.py) when one page must answer several questions about a system: two versions side by side, a release or security review, an architecture pack for business and engineering readers. It gives numbered tabs and sections, zoomable svgkit figures framed as numbered sheets, numbers on a drawing that open their table row, a version switch, comparison, step, connection and settings tables, key figures, a Claude artifact copy, and one draw.io file of every drawing and table with a download button that also works in the artifact. Merge two pages about one system into tabs of one page rather than linking them.
- **Classic single-page document** — use [classic layout](reference/classic.md), [geometry](reference/primitives.md), `template.html` and `scripts/svgkit.py` for a carefully composed overview, legend, numbered table and detailed zoom-ins. Use `page(..., artifact=False)` for an ordinary file. Keep existing classic pages compatible. Pick this for bespoke geometry or a script-free static diagram.
- **Repository or deployment review** — [evidence guide](reference/evidence.md) covers offline discovery, snapshot comparison, drift and change reporting. Treat discovery as leads. Read the files behind each architectural claim.
- **draw.io from an existing page or script** — `python3 scripts/svgdrawio.py BUILD.py -o OUT.drawio --zip` writes every svgkit drawing a build script makes (tabbed, classic or drawings alone) to one editable draw.io file, boxes nested in their zones and arrows attached; `svgdrawio.export()` does the same in one call. See [draw.io from any project](reference/tabbed.md#drawio-from-any-project).
- **Delivery** — [checks and publishing](reference/delivery.md) covers validation, local HTML, embedded readers, private Sites and draw.io. Build locally unless publication is requested. A generic example belongs in a public skill. Keep real traces, pricing ledgers, infrastructure names and private deployment records inside their intended audience.

## Help readers navigate

Build the offline reader with the supplied renderer. The **Diagrams** page shows every architecture view in one continuous scroll. Keep the whole system first and follow with focused diagrams in reading order. The sidebar groups diagrams, the component graph and connections under **System**. **Engineering** leads to the four technical overviews. **Review** offers playback, results, costs and evidence when available. The controls come from the model. Keep them out of the editable drawing and printed sheets.

Use the app or use-case name as the reader heading. Set `appName` for a short heading when `title` includes extra context. Omit skill branding and version badges. Give every diagram a short, distinct title for the numbered index. Keep captions brief and put connection details in the expandable tables. Preserve exact component names, resource IDs and group names for search. Name each scenario by the question it answers. Use the [reader guide](reference/graph.md#navigate-the-reader) to check the sidebar, search, inspection and return path on both desktop and mobile.

## Connect components to results

Use the [component graph](reference/graph.md) for interactive exploration. For a full architecture handoff, open on the continuous Diagrams page and offer the graph beside it. For a focused trace, set `startSection` to `graph`. Keep the complete architecture available. Let readers select a service, follow callers and dependencies, trace a request and review its outcome. Keep related services in stable positions across flows. Match each step to a reviewed connection. Distinguish designed behavior, supplied run results and measured telemetry. Show the timing basis. Include an editable results sheet only when its contents are appropriate for the drawing audience.

## Compose the whole system first

Use [nested plans](reference/nested.md) for the first view and multi-service detail diagrams. Put the complete system on the first canvas. Include every in-scope service or a named subsystem expanded on a linked detail sheet. Show clients, identity, external dependencies, runtime, jobs, databases, registries, shared services and the release entry point where applicable. Keep the original numbers across all views. Draw secondary connections on focused sheets and list them in the register.

- **HTML** — Name the first diagram “The whole system”. Place smaller boxes inside shared, lightly shaded zones. Nest resource groups, hosting environments and services. Set the boundary name on the left, its scope on the right, and small original icons at the upper right of centered service boxes. Use white, black, gray and restrained professional blue for the active path. Preserve the faint dot grid, thin orthogonal lines, circular numbers, inline legend, inspection and scenario replay. Use the grid shortcut for simple detail views.
- **draw.io** — Use the [engineering sheet template](reference/nested.md#engineering-sheets) generated by the exporter. Match scenes, service identities, boundaries, directions and numbers across formats. Give the drawing its own technical notation, title block, larger product symbols, left-aligned resource facts and editable groups. Show feature states with dated evidence. Exclude reader UI from the drawing.
- **Connections** — Use solid arrows for runtime and dashed arrows for deployment or startup. Explain custom meanings in the caption. Add a numbered connection table. Keep the legend limited to symbols in use. During replay the moving dot tracks the recorded or simulated interval.

## Build the full architecture

For a system architecture or multi-team review, include pipeline, environment and release coverage by default. Use [the engineering guide](reference/engineering.md) and [complete example](examples/full-system.json). Add separate diagrams for the following questions, with matching HTML and editable draw.io pages.

- **Infrastructure** — Which environment, account, resource group, region, availability zone, network and subnet contain each component? Show shared and external boundaries, links across them, managed identities and enabled, disabled or unknown settings.
- **Data** — Which service owns each database, schema and storage location? Show writers, readers, identities, retention, backup and recovery.
- **Development** — What does each function do in sequence? Include the triggering actor, inputs, decision points, data changes, outputs and failure or retry paths.
- **DevOps** — Which branch and artifact reach each environment? Show build, tests, gates, approver roles, decisions, configuration, validation and rollback. Separate service test jobs from test deployments. Distinguish what ran, what is configured and what remains proposed or unknown.

## Keep the overview on one screen

In the four engineering sections, lead with compact, selectable diagrams. Keep the main relationships visible as the reader inspects details. Group infrastructure by placement, align writers and readers around stores, arrange actions in horizontal sequences and separate release paths by pipeline. Keep the names, directions, outcomes and evidence status legible. Move implementation notes, failure handling and source records to the selection panel. Preserve the complete technical sheets, tables and print views under **Full detail**. Keep draw.io independent of HTML controls.

Check the main diagrams at 1366 × 768 and 1280 × 720 at normal zoom with `scripts/qa.py FOLDER --fit-overviews`. If a diagram is too tall, shorten action labels or group related details. Retain all flows, gates, status distinctions and source references. Report overflow on larger models. On phones, allow vertical scrolling and give a direct way back to the selection.

## Prepare a developer handoff

For a developer audience, default to one editable multi-page draw.io document and the matching offline HTML. Give the first page a high-level purpose and the following pages one technical question each. Highlight one to three services per view. Reuse the same IDs and numbers. See [model and developer handoff](reference/model.md) for service names, hardware, scale, identity, access, ports and icon rules. Include the generated service inventory and connection register. Check the file in a local editor or viewer when possible. Make a separate shareable model without restricted traces or pricing when the audiences differ.

## Design from evidence

1. Identify the environment, audience and date. For code, record the revision and inspect that tree, e.g. `git show REV:path`. Note relevant uncommitted differences. A design, a checked-in setting, an observed deployment and a successful end-to-end run are different evidence. Give claims a source and mark proposals or unknowns.
2. Trace a request in order. For every connection capture caller, destination, protocol, identity, payload and constraints. Describe credential ownership without values. Separate direct calls from a shared library, scheduled work from user actions, and failures from happy paths. Preserve stable IDs when updating.
3. Choose views that answer distinct questions. An executive overview can show a small critical path. Deployment, data flow, access, and recovery views can reuse its IDs. Split crowded diagrams. Write English explanations and keep technical identifiers intact. Use the supplied service icons or neutral glyphs. Respect light and dark modes.
4. For a playback request, use real timestamps when provided. Include what each call asked and returned, evidence and outcome. Compare alternatives on the same clock. Label simulations clearly. Never describe simulated sequences as measured runs. Keep the distinction between benchmark dates and current deployments.
5. For estimates, label quantities, units, price dates, rate sources and exclusions. Split one-time work from monthly usage, platform from model calls, OCR, embeddings, ranking and training. Leave missing rates unpriced. Distinguish incremental cost from the complete bill.
6. Check the requested outputs and identify limitations. Deliver usable paths or links. Report the source snapshot, assumptions, material omissions and what was actually tested.
