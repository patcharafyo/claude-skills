# Model and renderer

Use a copy of `examples/library.json` or write UTF-8 JSON. The example uses synthetic data. Replace all its content for real work. Run from this skill's directory or use the full script path. Pick a dedicated output directory. Rebuilding replaces the four generated files.

```sh
python3 scripts/architecture.py build examples/library.json --out /tmp/library-demo
python3 scripts/architecture.py check examples/library.json --out /tmp/library-demo
```

Open `index.html` offline. It includes the model and a download of the same editable `architecture.drawio`. Each view is a native mxGraph page. Source edits to `model.json` regenerate all outputs. The build is one-way, so keep hand-edited draw.io copies separately. Use `artifact.html` for a compatible sandbox. The Python builder needs only the standard library. See delivery.md for testing and publishing.

## Model fields

Plain text only. Required strings must be nonempty. IDs start with a letter and use ASCII letters, digits, underscores and hyphens. Node and edge IDs share a namespace. The order of edges fixes the displayed numbers. Refer to an edge by ID, never by its number.

- Root requires `title, summary, version, date, nodes, edges, views`. Optional `accent` (blue, teal, orange, red, green, purple or graphite), `note`, `rules` (list of strings), `lang` (default en). Optional `translations` maps exact original strings to translated display strings. Set `language, alternate, altLang` for language labels and the alternate language code. Unmapped text and the draw.io export use the original. Translate full sentences, UI labels and scenario outcomes where needed. Check both languages for length.
- Nodes and edges require `id, name, detail, status`. Choose `example`, `proposed`, `unverified`, `code` (requires `source`), or `observed` (requires `source` and `asOf`). State the scope of the observation. Use a path at a commit, a config key or a dated report as the source.
- Each node requires `zone` (where it runs). Optional `tech, identity, limit, icon`. Run `python3 scripts/svgkit.py icons` for the bundled icon IDs. Keep labels short enough to fit a 254 px node. Move specifics to detail.
- Each edge requires `from, to, protocol, auth`. Specify `both: true` for two directions, `deploy: true` for a dashed deployment connection. Put payload and checks in detail.
- A view has `id, name, grid, edges`, optional `note`. Grid is an array of rows of node IDs, with null for space. Edges is a list of existing edge IDs whose endpoints appear in that grid. Cover each node and edge in at least one view. Use two or three columns for comfortably legible diagrams. Each box has four ports. Put adjacent calls first. If a port or route is unavailable split by workflow. Put a busy component in different views instead of copying the node.
- Optional `scenarios` list. Each has `id, name, view, question, basis, runs` and optional `expected`. Give the source, date and units or state illustrative timing in basis. Each run needs `name, total` (positive seconds), `answer, steps`, optional `result, refs` (list of strings) and `use`. Each step needs `edge` in this view, `tool, ask, got, t0, t1` and optional `evidence`. Sort by start, with 0 ≤ t0 < t1 ≤ total. Overlap means parallel work. Use an actionable prompt for a non-Q&A flow. A run's use is a time-ordered list of cumulative [elapsed seconds, tokens, cost] triples. Specify run `currency` (default USD) and what the tokens count. Omit usage if unknown. Put only data suitable for every reader in the file. Visually delayed answers are still present in the source.
- Optional `costs` list of independent profiles. Each has `id, name, currency` (three capital letters), `basis, exclusions, lines`. Each line has `id, name, period` (once or monthly), `kind` (platform, ocr, model, embeddings, ranking, training or other), `qty, per, unit, rate, basis`. Quantity divided by per times rate yields cost. Use null for an unknown rate, 0 only for known zero. Avoid adding repeated estimates of a shared resource. Interactive edits last until reload. Print all to preserve a what-if calculation.
