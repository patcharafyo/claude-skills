# Component graph and results

The graph, architecture pages, step-by-step reader and editable drawing all use the same IDs, view geometry and connection numbers. Use [the full architecture](../examples/full-system.json) for a complete deployment, including a failed refresh with evidence. For a smaller system, start from [the engineering example](../examples/engineering.json) and the [base model](model.md). No external runtime is needed.

## Navigate the reader

- **Diagrams** shows all the architecture views together. Scroll through the document or jump using the numbered index, title picker or arrows. The index follows your reading position. Selecting the project name takes you to the first diagram. Expand a diagram’s connection count to read its table.
- Collapse the sidebar to icons when the canvas needs more width. It starts compact on smaller laptops. On phones, use the menu for sections, history, printing and the draw.io download. **Enlarge** lets you pan one diagram without changing any others. Select a numbered row for connection details.
- Use **Search**, **⌘ K**, **Ctrl K** or **/** outside text fields. Search across sections, diagrams, engineering details, scenarios, services, resource groups and numbered connections. Try a resource name, a question or `#2`. Move with the arrow keys, press Enter to open a match and Escape to close. Selecting a component or link opens it on the graph. The graph also has its own local lookup.
- Select a service or arrow on a diagram for details. Press Escape or use the close button to return to the diagram. Open **Results** from **Playback** to compare the same scenario. Use the reader’s Back and Forward arrows to revisit a view, selection or step. These controls leave browser history alone. The reader keeps up to 50 visits in memory until reload and pauses playback on navigation.

## Choose the starting view

The reader exposes the component graph on every build. Set the top-level `startSection` to `graph` to open it first. Omit it to open Diagrams. The full system grows to its natural height. Fit screen displays the entire diagram, and Fit width restores its normal size. The optional `graph` object can specify an opening view, flow bindings and an editable results sheet. These IDs reference the synthetic library example.

```json
{
  "startSection": "graph",
  "graph": {
    "view": "request",
    "flowViews": {"hours": "request"},
    "resultsSheet": true
  }
}
```

Keep the complete architecture in the first view. For a busy system, add a compact view showing the principal paths and select it with `graph.view`. A landscape plan around 1240 × 400 units with short labels often fits a laptop. Put long service settings and sources on the node, keeping the most useful detail on its card. Preserve named boundaries, product symbols, readable contrast, arrow clearance and room for connection circles. For crowded maps, set `graph.coreEdges` to a nonempty list of connection IDs in the opening graph. The All links control restores the remaining connections. Fit shows the complete scene, while normal zoom lets tall scenes use natural page height. The reader lists all matching components and connections, including those outside the current scene. Inspect a component to follow its direct links across sheets. Search by name, resource, group, ID or connection number such as `#2`.

## Select the right evidence

- **Flows** trace the [engineering steps](engineering.md) in design order. The inspector shows the input, decision, expected output and failure behavior. Bind related flows to one view with `graph.flowViews` so the services stay in place. Each binding must cover every edge in the flow. Without a binding, the compiler uses the longest available consecutive coverage and labels changes of scene. Flow steps can repeat an edge. Use `reverse: true` only for an actual response on an edge with `both: true`.
- **Runs** read supplied scenario events in start order, including tool requests, returned values and evidence. The graph advances at an illustrative pace for explanation. **Playback** preserves the supplied timestamps, gaps, concurrent steps and independent runs. Optional `reverse: true` applies to a scenario step under the same two-way constraint. Verify direction from the source.
- **Results** compares final answers, optional reported results, references and durations. All bars for one question share the maximum run time. Selecting a step returns to its connection. Token and cost totals use only the last cumulative sample. Incomplete samples show their cutoff. Give the source of timings and usage in `basis`. Mark simulations explicitly. Never infer a pass from response time, a missing result, or string equality.
- **Sharing**. The optional `graph.resultsSheet` adds an editable draw.io page with questions, answers, outcomes, paths, duration and evidence. Enable it only when those records can go to the drawing audience. The offline HTML and model always carry the full input. Use an audience-specific source model. Keep the public skill synthetic.

## Validate

Build and check the model, then run the [browser checks](delivery.md). Inspect the graph, its labels and its selected step at laptop and phone widths. Test a reverse call, multi-step trace, missing result and an omitted usage series where applicable. Check the final answer and connection IDs against the input. Reopen the exported drawing and verify that result cells remain editable. Use only evidence available for the requested system.
