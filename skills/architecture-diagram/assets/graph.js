// A graph is a projection of the reviewed geometry and identifiers. No inferred calls.
const explorer = (() => {
  const { home, plans } = bundle.graph,
    scenarios = m.scenarios || [];
  const modes = {
    map: "Map",
    ...(flows.length ? { flow: "Flows" } : {}),
    ...(scenarios.length ? { run: "Runs", results: "Results" } : {}),
  };
  let tab = "map",
    scene = home,
    fi = 0,
    caseNo = 0,
    runNo = 0,
    at = -1,
    selected = null,
    timer = 0,
    scale = 1,
    fit = false,
    expandedGraph = false;
  const test = () => scenarios[caseNo],
    run = () => test()?.runs[runNo];
  const sequence = () => (tab === "run" ? run().steps : tab === "flow" ? flows[fi].steps : []);
  const index = () =>
    tab === "flow"
      ? plans[fi][Math.max(0, at)]
      : tab === "run"
        ? m.views.findIndex((v) => v.id === test().view)
        : scene;
  const btn = (k, t, extra = "") => button("gx-" + k, t, extra);
  const info = (k, value) => '<div class="gx-fact"><b>' + E(k) + "</b>" + value + "</div>";
  const fact = (k, v) => info(k, E(v));
  const trace = (k, label) => btn("find", label, 'data-key="' + E(k) + '" class="gx-link"');
  const pair = (e, rev = false) => [nodes.get(rev ? e.to : e.from), nodes.get(rev ? e.from : e.to)];
  const names = (e, rev) =>
    pair(e, rev)
      .map((n) => n.name)
      .join(" → ");
  const stamp = (item) => joinFacts([item.status, item.asOf, item.source]);
  const seconds = (n) => num(n) + " s";
  function stop() {
    clearTimeout(timer);
    timer = 0;
    $("#gx-motion")?.remove();
    if ($("#gx-play"))
      $("#gx-play").textContent = at === sequence().length - 1 ? "Replay" : at < 0 ? "Play" : "Resume";
  }
  function toolbar() {
    const sel =
      tab === "map"
        ? opt("gx-view", "Diagram", m.views, scene)
        : tab === "flow"
          ? opt("gx-path", "Workflow", flows, fi)
          : opt("gx-case", "Scenario", scenarios, caseNo) +
            (tab === "run" && test().runs.length > 1 ? opt("gx-run", "Run", test().runs, runNo) : "");
    const toggle =
      tab === "map" && scene === home && m.graph?.coreEdges
        ? btn("show", expandedGraph ? "Core paths" : "All links", pressed(expandedGraph))
        : "";
    const play = sequence().length
      ? '<div class="gx-player"><span id="gx-position"></span>' +
        btn("prev", "←", 'aria-label="Previous step"') +
        btn("play", "Play", 'id="gx-play"') +
        btn("next", "→", 'aria-label="Next step"') +
        btn("reset", "Reset") +
        "</div>"
      : "";
    const find =
      tab === "map"
        ? '<div class="gx-lookup"><input id="gx-search" type="search" autocomplete="off" aria-label="Search components, resources and connections" placeholder="Find a service or link…" aria-controls="gx-hits" aria-expanded="false"><div id="gx-hits" hidden></div></div>'
        : "";
    return (
      '<div class="gx-toolbar"><div class="gx-modes">' +
      Object.entries(modes)
        .map(([k, label]) => btn("tab", label, 'data-mode="' + k + '" ' + pressed(k === tab)))
        .join("") +
      "</div>" +
      sel +
      toggle +
      find +
      play +
      (tab === "results"
        ? ""
        : '<div class="gx-zoom">' +
          btn("minus", "−", 'aria-label="Zoom out"') +
          btn("fit", "Fit", 'title="Fit diagram"') +
          btn("plus", "+", 'aria-label="Zoom in"') +
          "</div>") +
      "</div>"
    );
  }
  function html() {
    return (
      '<section class="gx">' +
      toolbar() +
      (tab === "results"
        ? results()
        : '<div class="gx-stage map" role="region" tabindex="0" aria-label="Component graph"></div>' +
          '<div class="gx-caption"></div><div id="gx-strip"></div><div id="gx-info" aria-live="polite"></div>') +
      "</section>"
    );
  }
  function results() {
    const s = test(),
      ceiling = Math.max(...s.runs.map((r) => r.total));
    const lines = s.runs
      .map((r, i) => {
        const u = r.use?.at(-1);
        const refs = [...new Set([...(r.refs || []), ...r.steps.map((a) => a.evidence).filter(Boolean)])];
        const cost = u
          ? num(u[1]) +
            " tokens · " +
            E(r.currency || "USD") +
            " " +
            num(u[2]) +
            (u[0] < r.total ? " through " + seconds(u[0]) : "")
          : "Usage unavailable";
        return (
          '<article class="gx-result"><div class="gx-result-head"><h3>' +
          E(r.name) +
          "</h3>" +
          btn("open", "Trace run →", 'data-i="' + i + '"') +
          '</div><div class="gx-duration"><span class="gx-bar"><i style="width:' +
          (r.total / ceiling) * 100 +
          '%"></i></span><b>' +
          seconds(r.total) +
          "</b></div>" +
          '<p class="gx-note">' +
          cost +
          '</p><div class="gx-answer"><b>Answer</b><p>' +
          E(r.answer) +
          "</p></div>" +
          (r.result ? fact("Reported result", r.result) : "") +
          (refs.length ? fact("Sources", refs.join(" · ")) : "") +
          '<div class="gx-timing"><b>Step timing · seconds</b>' +
          r.steps
            .map(
              (a, j) =>
                '<button type="button" data-act="gx-open" data-i="' +
                i +
                '" data-j="' +
                j +
                '"><span>' +
                E(a.tool) +
                '</span><span class="gx-bar"><i style="margin-left:' +
                (a.t0 / ceiling) * 100 +
                "%;width:" +
                ((a.t1 - a.t0) / ceiling) * 100 +
                '%"></i></span><span>' +
                num(a.t0) +
                "–" +
                num(a.t1) +
                "</span></button>",
            )
            .join("") +
          "</div></article>"
        );
      })
      .join("");
    return (
      '<div class="gx-intro"><h2>' +
      E(s.question) +
      "</h2><p>" +
      E(s.basis) +
      "</p>" +
      (s.expected ? "<p><strong>Reference answer</strong> · " + E(s.expected) + "</p>" : "") +
      "</div>" +
      '<div class="gx-results">' +
      lines +
      '</div><div class="gx-foot">All bars start from the same time origin. A run can include overlapping steps and idle time. ' +
      btn("timed", "Open timed playback →") +
      "</div>"
    );
  }
  function facts() {
    const a = sequence()[at],
      v = m.views[index()],
      geo = bundle.layout[index()];
    let details = "",
      extra = "";
    if (nodes.has(selected)) {
      const n = nodes.get(selected),
        z = zoneOf.get(n.id);
      const links = m.edges.filter((e) => e.from === n.id || e.to === n.id);
      details =
        info(
          n.zone,
          serviceIcon(n.id) + "<strong>" + E(n.name) + "</strong>" + hint(n.resource || n.tech || n.role),
        ) +
        info("Placement", z ? joinFacts([z.group, z.region, z.availability]) : E(n.zone)) +
        info("Capacity and access", joinFacts([n.size, n.scale, n.identity]) || E(n.detail));
      extra =
        '<div class="gx-more"><details><summary>Evidence and settings</summary><p>' +
        E(n.detail) +
        "</p><p>" +
        stamp(n) +
        "</p>" +
        (n.settings || [])
          .map((x) => "<p>" + joinFacts([x.name, x.state]) + " · " + stamp(x) + "</p>")
          .join("") +
        "</details></div>" +
        (links.length
          ? '<div class="gx-peers"><strong>Direct connections · ' +
            links.length +
            "</strong>" +
            links
              .map((e) =>
                trace(
                  e.id,
                  no(e.id) +
                    " · " +
                    (e.from === n.id ? "→ " + nodes.get(e.to).name : "← " + nodes.get(e.from).name),
                ),
              )
              .join("") +
            "</div>"
          : "");
    } else if (edges.has(selected)) {
      const e = edges.get(selected);
      details =
        fact("Connection " + no(e.id) + " · " + e.name, names(e)) +
        info("Protocol and access", joinFacts([e.protocol, e.auth])) +
        fact("Purpose", e.detail);
      extra =
        '<div class="gx-peers">' +
        pair(e)
          .map((n) => trace(n.id, n.name))
          .join("") +
        "<span>" +
        stamp(e) +
        "</span></div>";
    } else if (a) {
      const e = edges.get(a.edge);
      details =
        fact("Connection " + no(a.edge) + " · " + (a.action || a.tool), names(e, a.reverse)) +
        (tab === "flow"
          ? fact("Check", a.check) + fact("Expected result", a.output)
          : fact("Request", a.ask) + fact("Step result", a.got));
      if (tab === "flow")
        extra =
          '<details class="gx-extra"><summary>Input, failure path and evidence</summary>' +
          fact("Input", a.input) +
          fact("On failure", a.failure) +
          info("Flow evidence", stamp(flows[fi])) +
          "</details>";
      else
        extra =
          '<div class="gx-foot"><span>' +
          seconds(a.t0) +
          " – " +
          seconds(a.t1) +
          (a.evidence ? " · " + E(a.evidence) : "") +
          "</span>" +
          btn("tab", "View results →", 'data-mode="results"') +
          "</div>";
      if (at === sequence().length - 1)
        extra =
          '<div class="gx-end"><b>' +
          (tab === "run" ? "Final answer" : "Expected outcome") +
          "</b> " +
          E(tab === "run" ? run().answer : flows[fi].outcome) +
          "</div>" +
          extra;
    } else if (tab === "flow") {
      const f = flows[fi];
      details =
        fact("Functional flow", f.name) + fact("Trigger", f.trigger) + fact("Expected outcome", f.outcome);
    } else if (tab === "run") {
      details =
        fact("Question", test().question) +
        fact("Timing basis", test().basis) +
        info(
          run().name + " · " + seconds(run().total),
          btn("tab", "View results →", 'data-mode="results"'),
        );
    } else {
      details =
        fact("Overview", v.note || v.name) +
        fact(
          "In this view",
          Object.keys(geo.cards).length +
            " of " +
            m.nodes.length +
            " components · " +
            $$(".gx-stage .wire:not(.gx-hidden)").length +
            " of " +
            m.edges.length +
            " connections",
        ) +
        fact("Explore", "Select a service to see its callers and dependencies. Search across all views.");
    }
    $("#gx-info").innerHTML = '<div class="gx-facts">' + details + "</div>" + extra;
  }
  function resize() {
    const stage = $(".gx-stage");
    if (!stage) return;
    const geo = bundle.layout[index()],
      el = stage.querySelector("svg");
    // A bounded viewport preserves the shape of the page. Large plans pan at readable scale.
    const room = Math.max(270, innerHeight - (sequence().length ? 316 : 249));
    const target = Math.min(stage.clientWidth - 2, (room * geo.width) / geo.height);
    const natural = Math.min(stage.clientWidth - 2, Math.max(geo.width * 0.94, target));
    const preferred = stage.clientWidth < 760 ? Math.min(geo.width, 1130) : natural;
    el.style.width = Math.max(1, (fit ? target : preferred) * scale) + "px";
    el.style.maxWidth = "none";
    el.style.minWidth = "0";
  }
  function draw() {
    const stage = $(".gx-stage"),
      i = index(),
      g = bundle.layout[i];
    if (stage.dataset.idx !== String(i)) {
      stage.innerHTML = svg(i, false, true);
      stage.dataset.idx = String(i);
      stage.scrollTo(0, 0);
    }
    resize();
    const steps = sequence(),
      a = steps[at],
      k = selected || a?.edge,
      scope = new Set(steps.map((s) => s.edge));
    const core = tab === "map" && i === home && !expandedGraph ? m.graph?.coreEdges : null;
    const links = new Set(),
      members = new Set();
    if (nodes.has(k)) members.add(k);
    for (const id of Object.keys(g.paths)) {
      const e = edges.get(id);
      if (
        k
          ? k === id || e.from === k || e.to === k
          : steps.length
            ? scope.has(id)
            : !core || core.includes(id)
      ) {
        links.add(id);
        members.add(e.from);
        members.add(e.to);
      }
    }
    for (const item of $$(".gx-stage [data-focus]")) {
      const id = item.dataset.focus,
        isNode = nodes.has(id),
        active = (isNode ? members : links).has(id);
      const excluded = !isNode && !active && (steps.length ? !scope.has(id) : core && !core.includes(id));
      item.classList.toggle("gx-hidden", !!excluded);
      item.classList.toggle("on", !!k && active);
      item.classList.toggle("gx-dim", !!(k || steps.length) && !active);
      item.setAttribute("aria-pressed", String(id === k));
      if (isNode) continue;
      const line = item.querySelector(".link"),
        edge = edges.get(id);
      const marker =
        "url(#active" + (active && k ? "hot" : g.marks[id].kind === "dash" ? "dash" : "ink") + ")";
      const arrow = a && !selected && a.edge === id;
      for (const [end, show] of [
        ["start", arrow ? a.reverse : edge.both],
        ["end", !arrow || !a.reverse],
      ]) {
        if (show) line.setAttribute("marker-" + end, marker);
        else line.removeAttribute("marker-" + end);
      }
    }
    if (k) {
      const target = stage.querySelector('[data-focus="' + k + '"]');
      if (target) {
        const b = target.getBoundingClientRect(),
          c = stage.getBoundingClientRect();
        if (b.left < c.left || b.right > c.right || b.top < c.top || b.bottom > c.bottom) {
          stage.scrollBy(
            (b.left + b.right - c.left - c.right) / 2,
            (b.top + b.bottom - c.top - c.bottom) / 2,
          );
        }
      }
    }
    const wireKinds = $$(".gx-stage .wire:not(.gx-hidden)").map((el) => g.marks[el.dataset.focus].kind);
    const legends = [
      ...(wireKinds.some((k) => k !== "dash") ? ["Runtime"] : []),
      ...(wireKinds.includes("dash") ? ["Deploy or start"] : []),
    ];
    $(".gx-caption").innerHTML =
      "<span>" +
      E(m.views[i].name) +
      (tab === "flow" && new Set(plans[fi]).size > 1 ? " · multiple views" : "") +
      "</span>" +
      "<span>" +
      [
        ...legends.map((t) => (t === "Runtime" ? "→ Runtime" : "⇢ Deploy or start")),
        ...(g.legends.length ? ["● Connection ID", "<strong>Blue · active path</strong>"] : []),
        ...(steps.length ? ["Illustrative pace"] : []),
      ].join(" &nbsp; ") +
      "</span>";
    if (steps.length) {
      $("#gx-position").textContent = at < 0 ? steps.length + " steps" : at + 1 + " / " + steps.length;
      $('[data-act="gx-prev"]').disabled = at <= 0;
      $('[data-act="gx-next"]').disabled = at === steps.length - 1;
      $("#gx-play").textContent = timer
        ? "Pause"
        : at === steps.length - 1
          ? "Replay"
          : at < 0
            ? "Play"
            : "Resume";
      $$("#gx-strip button").forEach((b, j) =>
        b.setAttribute("aria-pressed", String(j === at && !selected)),
      );
    }
    facts();
  }
  function mount() {
    if (tab === "results") return;
    const steps = sequence(),
      strip = $("#gx-strip");
    strip.style.setProperty("--cols", Math.min(8, steps.length) || 1);
    strip.innerHTML = steps
      .map(
        (a, j) =>
          '<button type="button" data-act="gx-step" data-j="' +
          j +
          '"><span>' +
          String(j + 1).padStart(2, "0") +
          "</span>" +
          E(a.action || a.tool) +
          "</button>",
      )
      .join("");
    draw();
  }
  function move() {
    if (!timer || matchMedia("(prefers-reduced-motion:reduce)").matches) return;
    const a = sequence()[at],
      wire = $('.gx-stage [data-focus="' + a.edge + '"]'),
      points = [...wire.querySelector(".link").points];
    if (a.reverse) points.reverse();
    const path = points.map((p, i) => (i ? "L" : "M") + p.x + " " + p.y).join(" ");
    wire.insertAdjacentHTML(
      "beforeend",
      '<circle id="gx-motion" r="5" class="dot"><animateMotion dur="1.5s" fill="freeze" path="' +
        path +
        '"/></circle>',
    );
    $("#gx-motion animateMotion")?.beginElement?.();
  }
  function seekStep(n, play = false) {
    stop();
    selected = null;
    at = n;
    if (play)
      timer = setTimeout(() => {
        if (at + 1 < sequence().length) seekStep(at + 1, true);
        else stop();
      }, 2600);
    draw();
    move();
  }
  function focusItem(k) {
    stop();
    selected = selected === k ? null : k;
    draw();
  }
  function jump(k) {
    const covers = (i) =>
      Object.hasOwn(bundle.layout[i].cards, k) || Object.hasOwn(bundle.layout[i].paths, k);
    const i = index();
    scene = covers(i) ? i : covers(home) ? home : bundle.layout.findIndex((_, j) => covers(j));
    section = "graph";
    tab = "map";
    at = -1;
    selected = k;
    scale = 1;
    fit = false;
    render();
    $(".gx-stage").focus({ preventScroll: true });
  }
  function choose(id, n) {
    if (id === "gx-view") scene = n;
    if (id === "gx-path") fi = n;
    if (id === "gx-case") {
      caseNo = n;
      runNo = 0;
    }
    if (id === "gx-run") runNo = n;
    selected = null;
    at = -1;
    scale = 1;
    fit = false;
    render();
    $("#" + id)?.focus({ preventScroll: true });
  }
  function action(d) {
    switch (d.act) {
      case "gx-show":
        expandedGraph = !expandedGraph;
        at = -1;
        break;
      case "gx-find":
        return jump(d.key);
      case "gx-flow":
        section = "graph";
        tab = "flow";
        fi = +d.i;
        at = +d.j;
        break;
      case "gx-tab":
        tab = d.mode;
        at = -1;
        break;
      case "gx-open":
        tab = "run";
        runNo = +d.i;
        at = d.j == null ? -1 : +d.j;
        break;
      case "gx-timed":
        si = caseNo;
        clock = 0;
        section = "replay";
        break;
      case "gx-prev":
        return seekStep(at - 1);
      case "gx-next":
        return seekStep(at + 1);
      case "gx-step":
        return seekStep(+d.j);
      case "gx-play":
        if (timer) return stop();
        return seekStep(at < 0 || at === sequence().length - 1 ? 0 : at, true);
      case "gx-reset":
        return seekStep(-1);
      case "gx-fit":
        fit = true;
        scale = 1;
        resize();
        $(".gx-stage").scrollTo(0, 0);
        return;
      case "gx-plus":
      case "gx-minus":
        scale = Math.max(0.5, Math.min(3, scale + (d.act === "gx-plus" ? 0.25 : -0.25)));
        resize();
        return;
    }
    selected = null;
    scale = 1;
    fit = false;
    render();
    if (d.act === "gx-tab" && tab === "results") $(".gx").scrollIntoView({ block: "nearest" });
    if (d.act === "gx-tab") $('.gx-modes [aria-pressed="true"]')?.focus({ preventScroll: true });
  }
  function search(q) {
    const panel = $("#gx-hits");
    q = q.trim().toLowerCase();
    const values = [...m.nodes, ...m.edges].filter((n) =>
      [
        n.id,
        n.name,
        n.resource,
        n.zone,
        n.tech,
        zoneOf.get(n.id)?.group,
        edges.has(n.id) ? "#" + no(n.id) : "",
      ]
        .filter(Boolean)
        .some((t) => t.toLowerCase().includes(q)),
    );
    panel.innerHTML =
      values
        .map((x) =>
          trace(
            x.id,
            nodes.has(x.id) ? x.name + " · " + (x.resource || x.zone) : "#" + no(x.id) + " · " + x.name,
          ),
        )
        .join("") || "<p>No matches</p>";
    panel.hidden = !q;
    $("#gx-search").setAttribute("aria-expanded", String(!!q));
  }
  root.addEventListener("input", (e) => {
    if (e.target.id === "gx-search") search(e.target.value);
  });
  root.addEventListener("keydown", (e) => {
    if (!e.target.closest(".gx-lookup")) return;
    const hits = $$("#gx-hits button"),
      i = hits.indexOf(e.target);
    if (e.key === "Escape") {
      $("#gx-search").focus();
      $("#gx-search").value = "";
      search("");
    }
    if (e.key === "Enter" && i < 0 && !$("#gx-hits").hidden) {
      e.preventDefault();
      hits[0]?.click();
    }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      (hits[i + (e.key === "ArrowDown" ? 1 : -1)] || $("#gx-search")).focus();
    }
  });
  // In WebKit buttons do not always take focus. Keep search mounted until click.
  root.addEventListener("mousedown", (e) => {
    if (e.button === 0 && e.target.closest("#gx-hits button")) e.preventDefault();
  });
  root.addEventListener("focusout", (e) => {
    if (e.target.closest(".gx-lookup") && !e.relatedTarget?.closest(".gx-lookup") && $("#gx-hits")) {
      $("#gx-hits").hidden = true;
      $("#gx-search").setAttribute("aria-expanded", "false");
    }
  });
  window.addEventListener("resize", resize);
  // Keep the visible graph context when navigating back, without restarting a timer.
  function state() {
    return { tab, scene, fi, caseNo, runNo, at, selected, scale, fit, expandedGraph };
  }
  function restore(snapshot) {
    stop();
    ({ tab, scene, fi, caseNo, runNo, at, selected, scale, fit, expandedGraph } = snapshot);
  }
  return { html, action, choose, focus: focusItem, mount, stop, resize, state, restore };
})();
