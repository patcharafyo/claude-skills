// The overview is a second projection of the model. Full sheets stay in the reader
// for detailed review, printing and inspection of every numbered connection.
const eng = m.engineering || {};
const zones = eng.zones || [],
  stores = eng.stores || [],
  flows = eng.flows || [],
  pipes = eng.pipelines || [];
// A settings-only model has no placement claims. List the services without inventing zones.
const settingsOnly = !zones.length && groups.infra.length > 0;
if (settingsOnly)
  for (const n of m.nodes.filter((n) => n.settings?.length))
    zones.push({
      name: n.name,
      group: n.zone,
      region: "Placement unverified",
      nodes: [n.id],
      source: n.source,
      status: n.status,
    });
const zoneOf = new Map(zones.flatMap((z) => z.nodes.map((k) => [k, z])));
const picked = {
  infra: [0, -1],
  data: [0, -1],
  flows: [0, 0],
  release: [0, Math.max(0, (pipes[0]?.stages.length || 1) - 1)],
};
const detailed = new Set();
const glyph = (id) =>
  `<svg class="tiny-icon" aria-hidden="true" viewBox="0 0 24 24"><use href="#${E(id || "g-server")}" width="24" height="24"/></svg>`;
const serviceIcon = (k) => glyph(nodes.get(k)?.icon);
const dotNumber = (n) => `<span class="seq">${E(n)}</span>`;
const joinFacts = (xs) => xs.filter(Boolean).map(E).join(" · ");
const recordInfo = (item) =>
  "<details><summary>" +
  joinFacts([item.status, item.asOf?.slice(0, 10)]) +
  "</summary>" +
  joinFacts([item.asOf?.length > 10 ? item.asOf : null, item.source]) +
  "</details>";
const kv = (key, value) => (value ? `<div class="kv"><dt>${E(key)}</dt><dd>${value}</dd></div>` : "");
const textFact = (key, val) => kv(key, E(val));
const pane = (label, title, icon, body, extra = "") =>
  `<div class="pane-title"><span class="eyebrow">${E(label)}</span><h3>${icon}${E(title)}</h3></div><dl>${body}</dl>${extra}`;
const pick = (i, j, style, content, title, active) =>
  `<button data-act="pick" type="button" data-i="${i}" data-j="${j}" class="${style}" title="${E(title)}" ${pressed(active)}>${content}</button>`;
const fullRef = (key, label) => button("gx-find", label, 'class="ref-link" data-key="' + E(key) + '"');
const toPage = (id) =>
  Math.max(
    0,
    groups[section].findIndex((x) => x.id === id),
  );
const sheetIndex = {
  infra: () => toPage("_infra_placement"),
  data: () => toPage("_data_access"),
  flows: (i) => toPage("_flows_" + flows[i].id),
  release: (i) => toPage("_release_" + pipes[i].id),
};
const codeTag = (value) =>
  `<span class="state">Run <b>${value === "unknown" ? "unverified" : E(value)}</b></span>`;
const hint = (value) => `<span class="hint">${E(value)}</span>`;
const directionArrow = '<span class="direction" aria-hidden="true"></span>';
function infrastructure(i, j) {
  // Only combine placements sharing the same account, environment and named group.
  const assignments = new Map();
  zones.forEach((z, k) => {
    const key = JSON.stringify([z.account, z.environment, z.group]);
    if (!assignments.has(key)) assignments.set(key, []);
    assignments.get(key).push(k);
  });
  const main = settingsOnly
    ? []
    : [...assignments.values()]
        .filter(
          (ids) =>
            ids.length > 1 &&
            !/unknown|unverified|outside|not applicable|^n\/a$/i.test(zones[ids[0]].group),
        )
        .sort((a, b) => b.length - a.length)[0] || [];
  const peers = zones.map((z, k) => k).filter((k) => !main.includes(k));
  const z = zones[i],
    item = nodes.get(z.nodes[j]);
  const zoneCard = (k, primary) => {
    const a = zones[k];
    const full = primary && a.nodes.length > 3;
    const title = pick(
      k,
      -1,
      "zone-pick",
      serviceIcon(a.nodes[0]) +
        `<span><b>${E(a.name)}</b>${hint(primary ? a.region : a.group)}</span><span class="count">${a.nodes.length}</span>`,
      [a.name, a.region, a.group].join(" · "),
      i === k && j === -1,
    );
    const chips = primary
      ? '<div class="services' +
        (full ? "" : " few") +
        '">' +
        a.nodes
          .map((id, x) => {
            const n = nodes.get(id);
            return pick(
              k,
              x,
              "member",
              (a.nodes.length === 1 ? "" : serviceIcon(id)) +
                "<span>" +
                E(a.nodes.length === 1 && n.resource ? n.resource : n.name) +
                "</span>",
              n.name + " · " + (n.resource || n.tech),
              i === k && j === x,
            );
          })
          .join("") +
        "</div>"
      : "";
    return `<div class="zone-unit${full ? " many" : ""}${i === k ? " active-unit" : ""}">${title}${chips}</div>`;
  };
  const head = (icon, label, note) =>
    `<div class="group-cap">${glyph(icon)}<b>${E(label)}</b>${hint(note)}</div>`;
  let left = "";
  if (main.length) {
    const first = zones[main[0]];
    left =
      '<div class="boundary-set">' +
      head("g-folder", first.group, first.account + " · " + first.environment) +
      '<div class="group-tiles">' +
      main.map((k) => zoneCard(k, true)).join("") +
      "</div></div>";
  }
  const right = peers.length
    ? '<div class="boundary-set other">' +
      head(
        "g-globe",
        main.length ? "Other boundaries" : settingsOnly ? "Service settings" : "Service boundaries",
        peers.length + (settingsOnly ? " services" : " zones"),
      ) +
      '<div class="group-tiles">' +
      peers.map((k) => zoneCard(k, false)).join("") +
      "</div></div>"
    : "";
  const diagram = `<div class="zone-layout${!left || !right ? " single" : ""}">${left}${right}</div>`;
  // Per-zone membership remains searchable even when a cluster is summarized.
  const members =
    '<div class="choices">' +
    z.nodes
      .map((id, x) =>
        pick(
          i,
          x,
          "choice",
          serviceIcon(id) + E(nodes.get(id).name),
          nodes.get(id).resource || nodes.get(id).name,
          j === x,
        ),
      )
      .join("") +
    "</div>";
  const connected = new Map();
  for (const e of m.edges) {
    const a = zoneOf.get(e.from),
      b = zoneOf.get(e.to);
    if (!a || !b || a === b || (item && e.from !== item.id && e.to !== item.id)) continue;
    const peer = a === z ? b : b === z ? a : null;
    if (!peer) continue;
    if (!connected.has(peer)) connected.set(peer, []);
    connected.get(peer).push(no(e.id));
  }
  const routes = Array.from(connected, ([peer, ids]) =>
    pick(
      zones.indexOf(peer),
      -1,
      "connection",
      E(peer.name) + "<span>" + ids.length + " ↗</span>",
      "Connections " + ids.join(", "),
      false,
    ),
  ).join("");
  const facts = item
    ? textFact("Resource", item.resource || item.tech) +
      textFact("Role", item.detail) +
      kv("Capacity", joinFacts([item.size, item.scale])) +
      textFact("Identity", item.identity) +
      kv("Settings", item.settings?.map((x) => E(x.name) + " · " + E(x.state)).join("<br>")) +
      kv("Source", recordInfo(item))
    : textFact("Group", z.group) +
      kv("Scope", joinFacts([z.account, z.environment])) +
      kv("Location", joinFacts([z.region, z.availability])) +
      textFact("Network", z.network) +
      textFact("Owner", z.owner) +
      kv("Source", recordInfo(z));
  const more =
    (item
      ? pick(i, -1, "ref-link", "← Zone information", z.name, false) + fullRef(item.id, "Inspect service ↗")
      : "") +
    (!main.includes(i) ? "<h4>Components</h4>" + members : "") +
    (routes
      ? '<details class="more-links"><summary>Connected zones (' +
        connected.size +
        ")</summary>" +
        routes +
        "</details>"
      : "");
  return {
    title: settingsOnly ? "Service settings" : "Resource groups and zones",
    count: settingsOnly
      ? zoneOf.size + " services"
      : zones.length + " zones · " + zoneOf.size + " components",
    diagram,
    rail: pane(
      item ? z.name : "Zone details",
      item ? item.name : z.name,
      serviceIcon(item ? item.id : z.nodes[0]),
      facts,
      more,
    ),
  };
}
function dataOverview(i, j) {
  const pathList = (s, verb) => {
    const byNode = new Map();
    for (const key of s[verb]) {
      const e = edges.get(key),
        id = e.from === s.id ? e.to : e.from;
      if (!byNode.has(id)) byNode.set(id, []);
      byNode.get(id).push(no(key));
    }
    return (
      [...byNode]
        .map(
          ([key, ids]) =>
            `<span class="endpoint" title="${E(nodes.get(key).name)} · ${ids.join(", ")}">${serviceIcon(key)}${E(nodes.get(key).name)}</span>`,
        )
        .join("") || hint("No recorded " + verb + " path")
    );
  };
  const diagram =
    '<div class="lineage"><div class="track headings"><span>Writers</span><span>Data store</span><span>Readers</span></div>' +
    stores
      .map((s, k) => {
        const n = nodes.get(s.id);
        return pick(
          k,
          -1,
          "track store-track",
          '<span class="endpoints write" data-heading="Writers">' +
            pathList(s, "write") +
            "</span>" +
            '<span class="store-core">' +
            (s.write.length ? directionArrow : "") +
            serviceIcon(s.id) +
            "<span><b>" +
            E(n.name) +
            "</b>" +
            hint(n.zone) +
            (n.resource ? hint(n.resource) : "") +
            "</span>" +
            (s.read.length ? directionArrow : "") +
            "</span>" +
            '<span class="endpoints read" data-heading="Readers">' +
            pathList(s, "read") +
            "</span>",
          "Inspect " + n.name,
          i === k,
        );
      })
      .join("") +
    "</div>";
  const s = stores[i],
    n = nodes.get(s.id),
    z = zoneOf.get(s.id);
  const links = [...new Set([...s.write, ...s.read])];
  const extras = links.length
    ? '<details class="more-links"><summary>Connections (' +
      links.length +
      ")</summary>" +
      links.map((k) => fullRef(k, no(k) + " · " + edges.get(k).name + " ↗")).join("") +
      "</details>"
    : "";
  return {
    title: "Data movement",
    count: stores.length + " stores · select a row to inspect access",
    diagram,
    rail: pane(
      "Selected store",
      n.name,
      serviceIcon(s.id),
      kv("Service", joinFacts([n.zone, n.resource])) +
        textFact("Contents", s.dataset) +
        kv("Location", joinFacts([z?.group, z?.region, z?.availability])) +
        textFact("Recovery", s.recovery) +
        textFact("Retention", s.retention) +
        textFact("Owner", s.owner) +
        textFact("Classification", s.classification) +
        textFact("Access gap", s.gap) +
        kv("Source", recordInfo(s)),
      extras,
    ),
  };
}
function flowOverview(i, j) {
  const f = flows[i],
    step = f.steps[j],
    e = edges.get(step.edge);
  const from = step.reverse ? e.to : e.from,
    to = step.reverse ? e.from : e.to;
  const diagram =
    '<div class="lanes">' +
    flows
      .map((flow, k) => {
        const first = flow.steps[0],
          pair = edges.get(first.edge);
        return (
          `<div class="path-band ${k === i ? "chosen" : ""}"><div class="path-label">
       ${serviceIcon(first.reverse ? pair.to : pair.from)}<b>${E(flow.name)}</b>${hint(flow.outcome)}</div>
       <div class="step-chain" style="--steps:${Math.min(8, flow.steps.length)}">` +
          flow.steps
            .map((s, x) =>
              pick(
                k,
                x,
                "step-point",
                dotNumber(x + 1) + "<span>" + E(s.action) + "</span>",
                s.action + " · Connection " + no(s.edge),
                k === i && x === j,
              ),
            )
            .join("") +
          "</div></div>"
        );
      })
      .join("") +
    "</div>";
  return {
    title: "Functional flows",
    count: flows.length + " flows · " + flows.reduce((a, x) => a + x.steps.length, 0) + " steps",
    diagram,
    rail: pane(
      "Step " + (j + 1) + " of " + f.steps.length,
      step.action,
      serviceIcon(from),
      kv("Route", E(nodes.get(from).name) + " → " + E(nodes.get(to).name)) +
        textFact("Trigger", f.trigger) +
        textFact("Input", step.input) +
        textFact("Check", step.check) +
        textFact("Output", step.output) +
        textFact("If it fails", step.failure) +
        kv("Source", recordInfo(f)),
      button("gx-flow", "Trace this step ↗", 'class="ref-link" data-i="'+i+'" data-j="'+j+'"') +
      fullRef(step.edge, "Connection " + no(step.edge) + " · " + e.name + " ↗"),
    ),
  };
}
function releaseOverview(i, j) {
  const pipe = pipes[i],
    stage = pipe.stages[j];
  const diagram =
    '<div class="lanes">' +
    pipes
      .map(
        (path, k) =>
          `<div class="path-band release-band ${k === i ? "chosen" : ""}">
      <div class="path-label">${glyph(path.icon || "g-gear")}<b>${E(path.name)}</b>${hint(path.artifact)}</div>
      <div class="stage-chain" style="--steps:${Math.min(4, path.stages.length)}">` +
          path.stages
            .map((s, x) =>
              pick(
                k,
                x,
                "stage-point",
                '<span class="stage-tag">' +
                  E(s.kind.toUpperCase()) +
                  (s.environment ? " · " + E(s.environment) : "") +
                  "</span>" +
                  "<b>" +
                  E(s.name) +
                  "</b>" +
                  hint(s.target) +
                  codeTag(s.result) +
                  s.gates
                    .map(
                      (g) =>
                        '<span class="gate-state">' +
                        E(g.name) +
                        " <strong>" +
                        E(g.decision) +
                        "</strong></span>",
                    )
                    .join(""),
                s.action,
                k === i && x === j,
              ),
            )
            .join("") +
          "</div>" +
          '<p class="scope-note">' +
          E(path.scope) +
          "</p></div>",
      )
      .join("") +
    "</div>";
  const gates = stage.gates
    .map((g) =>
      kv(
        g.name,
        "<details><summary>" +
          joinFacts([g.type === "unverified" ? "" : g.type, g.decision]) +
          "</summary>" +
          joinFacts([g.owner, g.criteria, g.evidence, g.decidedBy, g.asOf]) +
          "</details>",
      ),
    )
    .join("");
  return {
    title: "Release paths",
    count:
      pipes.length +
      " " +
      (pipes.length === 1 ? "pipeline" : "pipelines") +
      " · " +
      pipes.reduce((a, p) => a + p.stages.length, 0) +
      " stages",
    diagram,
    rail: pane(
      "Stage " + (j + 1) + " of " + pipe.stages.length,
      stage.name,
      glyph(pipe.icon || "g-gear"),
      textFact("Trigger", pipe.trigger) +
        kv("Target", joinFacts([stage.environment, stage.target, stage.group])) +
        textFact("Action", stage.action) +
        gates +
        textFact("Verify", stage.verify) +
        textFact("On failure", stage.rollback) +
        textFact("Configuration", stage.config) +
        kv("Source", recordInfo(stage)),
    ),
  };
}
const panels = { infra: infrastructure, data: dataOverview, flows: flowOverview, release: releaseOverview };
function overview(kind) {
  const [i, j] = picked[kind];
  const spec = panels[kind](i, j);
  return `<section class="overview">
    <div class="overview-title"><h2>${E(spec.title)}</h2>${hint(spec.count)}
    ${button("spread", "Full detail ↗", 'class="detail-toggle"')}</div>
    <div class="overview-layout"><div class="overview-board">${spec.diagram}</div>
    <aside class="inspector" tabindex="0" aria-label="Selected item" aria-live="polite">${spec.rail}${button("return", "↑ Back to selection", 'class="return-to-board"')}</aside></div>
  </section>`;
}
