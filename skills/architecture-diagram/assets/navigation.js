// Reader-only navigation. History and search live in the document, including in sandboxed embeds.
const navigation = (() => {
  const phone = matchMedia("(max-width: 899px)");
  const narrow = matchMedia("(max-width: 1199px)");
  const glyphs = {
    rail: "M3 4h18v16H3z M9 4v16 M5.7 8h.6 M5.7 11h.6 M5.7 14h.6",
    menu: "M3 6h18 M3 12h18 M3 18h18",
    close: "M6 6l12 12 M18 6L6 18",
    search: "M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0 M15 15l6 6",
    system: "M12 3L2 8l10 5 10-5z M3 12l9 4.5 9-4.5 M3 16l9 4.5 9-4.5",
    graph: "M5 4h5v5H5z M15 15h5v5h-5z M3 15h5v5H3z M10 6.5h7.5V15 M7.5 9v3h-2v3",
    infra: "M3 3.5h18v7H3z M3 13.5h18v7H3z M6 7h2 M6 17h2 M17 7h.1 M17 17h.1",
    data: "M4 6c0-4 16-4 16 0s-16 4-16 0v12c0 4 16 4 16 0V6 M4 12c0 4 16 4 16 0",
    flows: "M4 6h12a4 4 0 1 1 0 8H8a3 3 0 0 0 0 6h9 M14 17l3 3-3 3 M4 3v6",
    release:
      "M7 4v12 M7 13c0-6 10-2 10-6 M4 19a3 3 0 1 0 6 0 3 3 0 0 0-6 0 M14 4a3 3 0 1 0 6 0 3 3 0 0 0-6 0",
    links: "M9 15l6-6 M11 7l2-2a4.2 4.2 0 0 1 6 6l-2 2 M13 17l-2 2a4.2 4.2 0 0 1-6-6l2-2",
    replay: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M10 8l6 4-6 4z",
    results: "M3 20h18 M5 16v-4 M11 16V5 M17 16V9",
    cost: "M4 7h16v13H4z M4 7V5l13-2v4 M20 11h-6v5h6 M16 13.5h.1",
    review: "M6 3h9l4 4v14H6z M14 3v5h5 M9 14l2 2 5-5",
    download: "M12 3v12 M7 10l5 5 5-5 M3 16v5h18v-5",
    print: "M6 9V3h12v6 M6 18H3V9h18v9h-3 M6 14h12v7H6z M17 11h1",
    left: "M15 5l-7 7 7 7",
    right: "M9 5l7 7-7 7",
    down: "M5 9l7 7 7-7",
    expand: "M4 9V4h5 M15 4h5v5 M20 15v5h-5 M9 20H4v-5",
    width: "M3 5v14 M21 5v14 M6 12h12 M9 9l-3 3 3 3 M15 9l3 3-3 3",
    auto: "M3 4h18v13H3z M9 21h6 M12 17v4",
    light:
      "M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1 1 M18 18l1 1 M5 19l1-1 M18 6l1-1",
    dark: "M20.5 14.2A9 9 0 0 1 9.8 3.5 9 9 0 1 0 20.5 14.2z",
  };
  const icon = (name) =>
    '<svg aria-hidden="true" focusable="false" class="nav-icon" viewBox="0 0 24 24"><path d="' +
    glyphs[name] +
    '"/></svg>';
  const btn = (act, shape, label, extra = "", content = "") =>
    '<button type="button" data-act="' +
    act +
    '" aria-label="' +
    E(label) +
    '" title="' +
    E(label) +
    '" ' +
    extra +
    ">" +
    icon(shape) +
    content +
    "</button>";
  const name = (text) => '<span class="nav-label">' + E(text) + "</span>";
  const pages = { ...tabs, ...(tabs.replay ? { results: "Results" } : {}) };
  const groupsNav = [
    ["System", ["system", "graph", "links"]],
    ["Engineering", ["infra", "data", "flows", "release"]],
    ["Review", ["replay", "results", "cost", "review"]],
  ];
  const counts = { system: m.views.length, links: m.edges.length, replay: m.scenarios?.length };
  const appName = m.appName || m.title;
  const sheet = (i) => $('[data-sheet="' + i + '"]');
  const rail = $("#rail"),
    main = $("#reader-body"),
    dlg = $("#quick-find"),
    query = $("#nav-query"),
    hits = $("#nav-matches");
  const back = [],
    forward = [];
  let compact = null,
    drawer = false,
    list = true,
    previous = null,
    results = [],
    cursor = 0,
    returnFocus = null,
    restoring = false;
  const small = () => !phone.matches && (compact ?? narrow.matches);
  const current = () => (section === "graph" && explorer.state().tab === "results" ? "results" : section);
  const scenarios = m.scenarios || [];
  const lastScroll = () => Math.max(0, Math.round(-root.getBoundingClientRect().top));
  const toTop = (offset = 0) => {
    const y = root.getBoundingClientRect().top;
    if (y < 0 || offset) window.scrollBy(0, y + offset);
  };
  const stamp = () => ({
    section,
    vi,
    si,
    ci,
    focus,
    focusSheet,
    clock,
    expanded,
    open: $$("details.sheet-links[open]").map((el) => el.closest("[data-sheet]").dataset.sheet),
    gx: explorer.state(),
    pick: picked[section],
    chapter: choices[section],
    full: detailed.has(section),
    y: lastScroll(),
  });
  function key() {
    const g = explorer.state();
    return [
      section,
      section === "system"
        ? vi
        : section === "replay"
          ? si
          : section === "cost"
            ? ci
            : section === "graph"
              ? [g.tab, g.scene, g.fi, g.caseNo, g.runNo].join("/")
              : detailed.has(section)
                ? "detail" + choices[section]
                : "overview",
    ].join("/");
  }
  function remember() {
    if (previous && previous.key === key()) previous.data = stamp();
  }
  function restore(stack, opp) {
    if (!stack.length) return;
    opp.push(stamp());
    const old = stack.pop();
    ({ section, vi, si, ci, focus, focusSheet, clock, expanded } = old);
    explorer.restore(old.gx);
    if (old.pick) picked[section] = old.pick;
    if (old.chapter != null) choices[section] = old.chapter;
    if (old.full) detailed.add(section);
    else detailed.delete(section);
    restoring = true;
    render();
    restoring = false;
    for (const i of old.open) sheet(i).querySelector("details").open = true;
    window.scrollBy(0, root.getBoundingClientRect().top + old.y);
  }
  function update() {
    const k = key(),
      active = current();
    const changed = previous && previous.key !== k;
    syncList();
    if (changed && !restoring) {
      back.push(previous.data);
      if (back.length > 50) back.shift();
      forward.length = 0;
      if (section !== "system") toTop();
    }
    previous = { key: k, data: stamp() };
    $("[data-act=nav-back]").disabled = !back.length;
    $("[data-act=nav-forward]").disabled = !forward.length;
    $("#section-name").textContent = pages[active];
    $("#reading").hidden = section !== "system" || m.views.length < 2;
    if (section === "system") displayPosition();
    for (const el of $$("#rail [data-page]")) {
      const on = el.dataset.page === active;
      el.setAttribute("aria-pressed", String(on));
      if (on) el.setAttribute("aria-current", "page");
      else el.removeAttribute("aria-current");
    }
    if (changed && !drawer) {
      const activeRow = $("#rail [aria-current=page]"),
        nav = $("#rail-nav");
      if (activeRow) {
        const a = activeRow.getBoundingClientRect(),
          b = nav.getBoundingClientRect();
        if (a.top < b.top || a.bottom > b.bottom) nav.scrollTop += a.top - b.top - 20;
      }
    }
    if (changed && phone.matches && drawer) toggle(false);
  }
  function syncList() {
    const show = list && section === "system" && !small();
    if ($("#diagram-list")) $("#diagram-list").hidden = !show;
    $("#diagram-fold")?.setAttribute("aria-expanded", String(show));
  }
  function displayPosition() {
    if (!$("#view")) return;
    $("#view").value = vi;
    $("#reading-count").textContent = (vi + 1) + " / " + m.views.length;
    $("#reading-title").textContent = m.views[vi].name;
    $("[data-act=nav-prev]").disabled = vi === 0;
    $("[data-act=nav-next]").disabled = vi === m.views.length - 1;
    const index = $("#diagram-list");
    index.querySelector("[aria-current]")?.removeAttribute("aria-current");
    const item = index.children[vi];
    item.setAttribute("aria-current", "location");
    if (!index.hidden && (item.offsetTop < index.scrollTop ||
        item.offsetTop + item.offsetHeight > index.scrollTop + index.clientHeight)) {
      index.scrollTop = Math.max(0, item.offsetTop - index.clientHeight / 2);
    }
  }
  // Scrolling updates the index without replacing the SVGs or recording a visit
  // for every figure passed on the way to a destination.
  let pending = 0;
  function followScroll() {
    if (pending || section !== "system" || m.views.length < 2) return;
    pending = requestAnimationFrame(() => {
      pending = 0;
      if (section !== "system") return;
      let i = 0;
      const line = $("#appbar").getBoundingClientRect().bottom + Math.min(160, innerHeight * 0.2);
      for (const el of $$("#panel [data-sheet]")) {
        if (el.getBoundingClientRect().top > line) break;
        i = Number(el.dataset.sheet);
      }
      if (root.getBoundingClientRect().bottom <= innerHeight + 1 && lastScroll() > 0) {
        i = m.views.length - 1;
      }
      if (i === vi) return;
      vi = i;
      displayPosition();
      previous = { key: key(), data: stamp() };
    });
  }
  function layout() {
    const mobile = phone.matches;
    root.classList.toggle("nav-small", small());
    root.classList.toggle("nav-open", mobile && drawer);
    rail.inert = mobile && !drawer;
    main.inert = mobile && drawer;
    const trigger = $("#nav-toggle"),
      label = mobile ? "Open navigation" : small() ? "Expand sidebar" : "Collapse sidebar";
    trigger.innerHTML = icon(mobile ? "menu" : "rail");
    trigger.title = label;
    trigger.setAttribute("aria-label", label);
    trigger.setAttribute("aria-expanded", String(mobile ? drawer : !small()));
    syncList();
    const trail = $("#nav-history");
    const target = mobile ? $("#rail-top") : $("#nav-actions");
    if (trail.parentElement !== target) {
      if (mobile) target.insertBefore(trail, $("#nav-close"));
      else target.append(trail);
    }
    explorer.resize();
  }
  function toggle(value) {
    if (phone.matches) {
      drawer = value ?? !drawer;
      layout();
      if (drawer) update();
      (drawer ? $("#nav-close") : $("#nav-toggle")).focus({ preventScroll: true });
    } else {
      const currentSheet = sheet(vi);
      const before = currentSheet?.getBoundingClientRect().top;
      compact = value === undefined ? !small() : !value;
      layout();
      if (currentSheet) window.scrollBy(0, currentSheet.getBoundingClientRect().top - before);
      update();
    }
  }
  function scene(n) {
    if (!m.views[n]) return;
    const mounted = section === "system";
    vi = n;
    focus = null;
    section = "system";
    if (mounted) {
      mark([]);
      $("#inspect").replaceChildren();
      update();
    } else render();
    if (drawer) toggle(false);
    if (n === 0) toTop();
    else sheet(n).scrollIntoView({ block: "start" });
    sheet(n).querySelector("h2").focus({ preventScroll: true });
  }
  function go(page) {
    if (!Object.hasOwn(pages, page)) return;
    if (page === "results" || page === "graph") {
      const g = explorer.state();
      explorer.restore({
        ...g,
        tab: page === "results" ? "results" : "map",
        at: -1,
        selected: null,
        caseNo: section === "replay" ? si : g.caseNo,
        runNo: section === "replay" ? 0 : g.runNo,
      });
      section = "graph";
    } else {
      if (page === "replay" && section === "graph") {
        si = explorer.state().caseNo;
        clock = 0;
      }
      section = page;
      detailed.delete(section);
    }
    expanded = false;
    render();
  }
  function toolbar(v, i) {
    const size = sizes.get(i);
    const fit = size === "fit-screen" ? "Fit width" : "Fit screen";
    const enlarge = size === "expand" ? "Fit diagram" : "Enlarge";
    return (
      '<div class="view-bar"><h2 id="heading-' + i + '" tabindex="-1">' +
      (m.views.length > 1 ? '<span class="sheet-no">' + String(i + 1).padStart(2, "0") + '</span>' : "") +
      E(v.name) + '</h2><div class="view-tools">' +
      btn("fit-screen", size === "fit-screen" ? "width" : "expand", fit,
          'class="wide" ' + pressed(size === "fit-screen"), "<span>" + fit + "</span>") +
      btn("expand", size === "expand" ? "width" : "expand", enlarge,
          'class="mobile" ' + pressed(size === "expand"), "<span>" + enlarge + "</span>") +
      button("zoom", size === "zoom" ? "Fit width" : "Actual size", 'class="wide" ' + pressed(size === "zoom")) +
      "</div></div>"
    );
  }
  const items = [];
  function add(type, n, title, detail = "", other = "") {
    items.push({ type, n, title, detail, terms: [title, detail, other].join(" ").toLowerCase() });
  }
  for (const [, ks] of groupsNav) for (const k of ks) if (pages[k]) add("Section", k, pages[k]);
  m.views.forEach((v, i) => add("Diagram", i, v.name, i + 1 + " / " + m.views.length, v.id));
  for (const [kind, arr] of Object.entries(groups))
    arr.forEach((v, i) => add("Detail", [kind, i], v.name, pages[kind]));
  scenarios.forEach((s, i) => add("Scenario", i, s.name, s.question, s.id));
  m.nodes.forEach((n) =>
    add(
      "Component",
      n.id,
      n.name,
      n.resource || n.zone,
      [n.id, n.zone, n.tech, zoneOf.get(n.id)?.group].join(" "),
    ),
  );
  m.edges.forEach((e) =>
    add(
      "Connection",
      e.id,
      "#" + no(e.id) + " · " + e.name,
      nodes.get(e.from).name + " → " + nodes.get(e.to).name,
      e.id,
    ),
  );
  function highlight(i) {
    if (!results.length) return;
    cursor = (i + results.length) % results.length;
    [...hits.children].forEach((el, j) => el.setAttribute("aria-selected", String(j === cursor)));
    const el = hits.children[cursor];
    query.setAttribute("aria-activedescendant", el.id);
    el.scrollIntoView({ block: "nearest" });
  }
  function filter() {
    const q = query.value.trim().toLowerCase(),
      words = q.split(/\s+/);
    const matches = q
      ? items
          .filter((i) => words.every((t) => i.terms.includes(t)))
          .sort((a, b) => {
            const rank = (x) =>
              x.title.toLowerCase() === q ? 0 : x.title.toLowerCase().startsWith(q) ? 1 : 2;
            return rank(a) - rank(b);
          })
      : items.filter((i) => i.type === "Diagram" || i.type === "Section");
    results = matches;
    hits.innerHTML = results
      .map(
        (x, i) =>
          '<div id="nav-opt-' +
          i +
          '" role="option" data-hit="' +
          i +
          '">' +
          icon(
            x.type === "Section"
              ? x.n
              : {
                  Diagram: "system",
                  Detail: "infra",
                  Component: "graph",
                  Connection: "links",
                  Scenario: "replay",
                }[x.type],
          ) +
          "<div><strong>" +
          E(x.title) +
          "</strong>" +
          (x.detail ? "<small>" + E(x.detail) + "</small>" : "") +
          "</div><span>" +
          x.type +
          "</span></div>",
      )
      .join("");
    $("#nav-total").textContent = results.length + " " + (results.length === 1 ? "match" : "matches");
    $("#nav-empty").hidden = !!results.length;
    query.removeAttribute("aria-activedescendant");
    hits.scrollTop = 0;
    highlight(0);
  }
  function openFind() {
    if (drawer) toggle(false);
    returnFocus = document.activeElement;
    query.value = "";
    dlg.showModal();
    filter();
    query.focus();
  }
  function jump(i) {
    const item = results[i];
    if (!item) return;
    dlg.close();
    const { type, n } = item;
    if (type === "Section" && n === "system") return scene(0);
    if (type === "Section") go(n);
    else if (type === "Diagram") return scene(n);
    else if (type === "Scenario") {
      si = n;
      clock = 0;
      section = "replay";
      render();
    } else if (type === "Detail") {
      section = n[0];
      choices[section] = n[1];
      detailed.add(section);
      render();
    } else explorer.action({ act: "gx-find", key: n });
    toTop();
    $("#panel").focus({ preventScroll: true });
  }
  function action(d) {
    switch (d.act) {
      case "nav-toggle":
        toggle();
        return;
      case "nav-close":
        toggle(false);
        return;
      case "nav-search":
        openFind();
        return;
      case "nav-cancel":
        dlg.close();
        return;
      case "nav-back":
        restore(back, forward);
        return;
      case "nav-forward":
        restore(forward, back);
        return;
      case "nav-fold":
        if (section !== "system") {
          list = true;
          return scene(vi);
        }
        list = !list;
        layout();
        update();
        return;
      case "nav-prev":
        return scene(vi - 1);
      case "nav-next":
        return scene(vi + 1);
      case "nav-scene":
        return scene(+d.view);
      case "nav-go":
        if (d.page === "system") return scene(0);
        go(d.page);
        break;
      case "nav-dismiss":
        focus = null;
        mark([]);
        $("#inspect").innerHTML = "";
        sheet(focusSheet)?.querySelector(".map").focus({ preventScroll: true });
        return;
    }
    if (drawer) toggle(false);
    if (phone.matches) $("#panel").focus({ preventScroll: true });
    toTop();
  }
  function init() {
    const initials = appName.trim().split(/\s+/).slice(0, 2).map((part) => Array.from(part)[0]).join("");
    $("#rail-top").innerHTML =
      '<button type="button" class="nav-brand" data-act="nav-scene" data-view="0" title="' + E(appName) +
      '" aria-label="' + E(appName) + ' · First diagram"><strong class="nav-label">' + E(appName) +
      '</strong><span class="initials" aria-hidden="true">' + E(initials.toUpperCase()) + '</span></button>' +
      btn("nav-close", "close", "Close navigation", 'id="nav-close"');
    if (m.views.length > 1) {
      $("#reading").innerHTML =
        btn("nav-prev", "left", "Previous diagram") +
        '<div class="view-pick"><span id="reading-count"></span><span id="reading-title"></span>' +
        icon("down") + opt("view", "Jump to diagram", m.views, vi) + "</div>" +
        btn("nav-next", "right", "Next diagram");
      window.addEventListener("scroll", followScroll, { passive: true });
      window.addEventListener("resize", followScroll);
    }
    $("#rail-find").innerHTML = btn(
      "nav-search",
      "search",
      "Search all sections",
      'aria-haspopup="dialog"',
      name("Search…") +
        '<kbd class="nav-label">' +
        (/Mac|iPhone|iPad/.test(navigator.platform) ? "⌘ K" : "Ctrl K") +
        "</kbd>",
    );
    $("#rail-nav").innerHTML = groupsNav
      .map(([label, keys]) => {
        const entries = keys.filter((k) => pages[k]);
        if (!entries.length) return "";
        return (
          '<div class="nav-group"><div class="nav-group-label">' +
          E(label) +
          "</div>" +
          entries
            .map((k) => {
              const fold = k === "system" && m.views.length > 1;
              const count =
                counts[k] && !fold ? '<span class="nav-count nav-label">' + counts[k] + "</span>" : "";
              return (
                '<div class="nav-entry">' +
                btn("nav-go", k, pages[k], 'data-page="' + k + '"', name(pages[k]) + count) +
                (fold
                  ? btn(
                      "nav-fold",
                      "right",
                      "Browse diagrams",
                      'id="diagram-fold" aria-expanded="false" aria-controls="diagram-list"',
                    )
                  : "") +
                "</div>" +
                (fold
                  ? '<div id="diagram-list" hidden>' +
                    m.views
                      .map(
                        (v, i) =>
                          '<button type="button" data-act="nav-scene" data-view="' +
                          i +
                          '" title="' +
                          E(v.name) +
                          '"><small>' +
                          String(i + 1).padStart(2, "0") +
                          "</small><span>" +
                          E(v.name) +
                          "</span></button>",
                      )
                      .join("") +
                    "</div>"
                  : "")
              );
            })
            .join("") +
          "</div>"
        );
      })
      .join("");

    $("#exports").innerHTML =
      btn("download", "download", "Download draw.io", "", name("Download draw.io")) +
      btn("print", "print", "Print all", "", name("Print all"));
    $("#nav-actions").innerHTML =
      btn("nav-toggle", "rail", "Toggle sidebar", 'id="nav-toggle" aria-controls="rail"') +
      '<div id="nav-history">' +
      btn("nav-back", "left", "Go back") +
      btn("nav-forward", "right", "Go forward") +
      "</div>";
    $("#mobile-find").innerHTML = btn("nav-search", "search", "Search", 'aria-haspopup="dialog"');
    $("#nav-cancel").innerHTML = icon("close");
    $("#nav-search-icon").innerHTML = icon("search");
    const adapt = () => {
      drawer = false;
      layout();
    };
    phone.addEventListener("change", adapt);
    narrow.addEventListener("change", adapt);
    query.addEventListener("input", filter);
    hits.addEventListener("click", (e) => {
      const el = e.target.closest("[data-hit]");
      if (el) jump(+el.dataset.hit);
    });
    dlg.addEventListener("click", (e) => {
      if (e.target === dlg) dlg.close();
    });
    dlg.addEventListener("close", () => {
      if (returnFocus?.isConnected && document.activeElement === document.body)
        returnFocus.focus({ preventScroll: true });
    });
    document.addEventListener("keydown", (e) => {
      if (e.defaultPrevented || e.isComposing) return;
      if (dlg.open) {
        if (e.key === "Escape") {
          e.preventDefault();
          dlg.close();
          return;
        }
        if (e.key === "ArrowDown" || e.key === "ArrowUp") {
          e.preventDefault();
          highlight(cursor + (e.key === "ArrowDown" ? 1 : -1));
        }
        if (e.key === "Enter" && e.target === query) {
          e.preventDefault();
          jump(cursor);
        }
        return;
      }
      if (e.key === "Escape" && drawer) {
        toggle(false);
        return;
      }
      if (drawer && e.key === "Tab") {
        const available = [...rail.querySelectorAll("button:not(:disabled)")].filter(
          (b) => b.getClientRects().length,
        );
        const first = available[0],
          last = available.at(-1);
        if (e.shiftKey && e.target === first) {
          e.preventDefault();
          last.focus();
        }
        if (!e.shiftKey && e.target === last) {
          e.preventDefault();
          first.focus();
        }
      }
      if (e.target.matches("input,textarea,select,[contenteditable=true]")) return;
      if (!root.contains(e.target) && e.target !== document.body) return;
      if (((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") || e.key === "/") {
        e.preventDefault();
        openFind();
        return;
      }
      if (section === "system" && e.key === "Escape" && focus) action({ act: "nav-dismiss" });
    });
    for (const event of ["click", "change", "keydown"]) root.addEventListener(event, remember, true);
    layout();
  }
  function theme() {
    return ["auto", "light", "dark"]
      .map((v) =>
        btn(
          "theme",
          v,
          v[0].toUpperCase() + v.slice(1) + " theme",
          'data-mode="' + v + '" ' + pressed(mode === v),
        ),
      )
      .join("");
  }
  return { init, update, action, toolbar, theme, scene, sheet };
})();
