# Model and renderer

Start with `examples/engineering.json` for a nested system, `examples/library.json` for a simple grid or write UTF-8 JSON. The example uses synthetic data. Replace all its content for real work. Run from this skill's directory or use the full script path. Pick a dedicated output directory. Rebuilding replaces the four generated files.

```sh
python3 scripts/architecture.py build examples/library.json --out /tmp/library-demo
python3 scripts/architecture.py check examples/library.json --out /tmp/library-demo
```

Open `index.html` offline. It includes the model and a download of the same editable `architecture.drawio`. Each view is a native mxGraph page. Source edits to `model.json` regenerate all outputs. The build is one-way, so keep hand-edited draw.io copies separately. Use `artifact.html` for a compatible sandbox. The Python builder needs only the standard library. See delivery.md for testing and publishing.

For resource groups, data zones, sequenced functions and release gates, add the [engineering model](engineering.md). The default accent is blue.

See [component graph and results](graph.md) for the optional `graph` and `startSection` fields, step direction and the results export.

## Model fields

Plain text only. Required strings must be nonempty. IDs start with a letter and use ASCII letters, digits, underscores and hyphens. Node and edge IDs share a namespace. The order of edges fixes the displayed numbers. Refer to an edge by ID, never by its number.

- Root requires `title, summary, version, date, nodes, edges, views`. Optional `accent` (blue, teal, orange, red, green, purple or graphite), `note`, `rules` (list of strings), `lang` (default en). The reader and exports are English only. Translate source text first. The builder omits legacy alternate language fields and rejects Thai text in the remaining model.
- Optional `appName` is the short name of the application or use case shown at the top of the sidebar and in the compact header. It defaults to `title`. Keep the full document name in `title` for the browser tab, print and editable drawings. The order of `views` sets the reading order on the scrolling Diagrams page.
- Nodes and edges require `id, name, detail, status`. Choose `example`, `proposed`, `unverified`, `code` (requires `source`), or `observed` (requires `source` and `asOf`). State the scope of the observation. Use a path at a commit, a config key or a dated report as the source.
- Each node requires `zone` (where it runs). Optional `role, tech, resource, size, scale, identity, limit, icon`. Run `python3 scripts/svgkit.py icons` for the bundled icon IDs. Keep labels short enough to fit the 256 px text area. Move specifics to detail.
- Each edge requires `from, to, protocol, auth`. Use `short` for a brief caption up to 14 characters. When a caption cannot fit, the circle remains. Inspect and rearrange the view for clearance. Specify `both: true` for two directions, `deploy: true` for a dashed deployment connection. Put payload and checks in detail.
- A view has `id, name, edges` and either a [nested plan](nested.md) or a `grid`, optional `note`, `level` (overview or detail), `highlight` (up to three node IDs in the view). Grid is an array of rows of node IDs, with null for space. Edges is a list of existing edge IDs whose endpoints appear in that view. Cover each node and edge in at least one view. Use two or three columns for comfortably legible diagrams. Each box has four ports. Put adjacent calls first. If a port or route is unavailable split by workflow. Put a busy component in different views instead of copying the node.
- Optional `scenarios` list. Each has `id, name, view, question, basis, runs` and optional `expected`. Give the source, date and units or state illustrative timing in basis. Each run needs `name, total` (positive seconds), `answer, steps`, optional `result, refs` (list of strings) and `use`. Each step needs `edge` in this view, `tool, ask, got, t0, t1` and optional `evidence`. Sort by start, with 0 ≤ t0 < t1 ≤ total. Overlap means parallel work. Use an actionable prompt for a non-Q&A flow. A run's use is a time-ordered list of cumulative [elapsed seconds, tokens, cost] triples. Specify run `currency` (default USD) and what the tokens count. Omit usage if unknown. Put only data suitable for every reader in the file. Visually delayed answers are still present in the source.
- Optional `costs` list of independent profiles. Each has `id, name, currency` (three capital letters), `basis, exclusions, lines`. Each line has `id, name, period` (once or monthly), `kind` (platform, ocr, model, embeddings, ranking, training or other), `qty, per, unit, rate, basis`. Quantity divided by per times rate yields cost. Use null for an unknown rate, 0 only for known zero. Avoid adding repeated estimates of a shared resource. Interactive edits last until reload. Print all to preserve a what-if calculation.


## Developer handoff

1. Start with an overview. Use an environment-specific title and a version or image tag. Set the first view's `level` to `overview`, use one short `role` per component and explain the flow in the caption. Limit the overview to the principal interactions. Keep secondary calls in focused views.
2. Use detail pages for request and response, data retrieval, ingestion, deployment or recovery as relevant. Use `highlight` on the service under discussion. Each view becomes a page, followed by a service inventory and a connection register when there are edges. The reader's connection numbers match the register across all pages.
3. Use `name` for the human title, `zone` for the service boundary, `resource` for the actual service or logical identifier, and `tech` for its runtime, image or product. Record `size` in vCPU and GiB or service SKU and capacity. Use `scale` for replica bounds, port, job trigger and timeout or throughput. Put longer region, identity, high availability, retry, concurrency, retention and recovery constraints in `identity`, `limit` and `detail`. Label unknowns. Never substitute a deployment default for an observed value.
4. Show who calls whom. List protocol and port, access scope, data, checks, failure behavior and ownership in the connection register. Use double-headed arrows for exchanges. Explicitly name a callback as its own edge if it has different auth or behavior. Use separate views to keep connectors clear.
5. Use genuine icons only when their service matches. Azure symbols come from [Microsoft Azure architecture icons](https://learn.microsoft.com/en-us/azure/architecture/icons/), including Azure Cosmos DB and Azure SQL Database from the V25 pack. Retain official shapes, proportions and colors. Use the nearest neutral glyph and the service name for unsupported vendors. Disclose generic substitutions. Keep icon data embedded for offline use.
6. Open the uncompressed .drawio locally. Each service is a native parent with editable labels and an embedded icon. Drag the parent to move the service. Badge and caption cells are children of the connector. Confirm a move keeps both terminals attached. Preserve a separate copy of manual changes. No round trip back into JSON is provided.

When adapting a supplied diagram, preserve its grouping and geometry where practical. Use a nested plan for shared boundaries and precise ports. Simple grids automatically combine consecutive cards in a row with the same zone and placement. Review long labels, arrow crossings and shared dependencies manually.
