/* tabpage.py: tabs, section links, sub-tabs, version switch, zoomable figures, numbers that answer to their table,
   and a screenshot lightbox. Every change of tab or sub-tab fires "tabpage:show" on document, so a page script can
   follow what is open. */
(() => {
  const root = document.documentElement;
  root.classList.add("tabs-js");
  const changed = () => document.dispatchEvent(new CustomEvent("tabpage:show"));

  /* Tabs: arrow keys move between them; a #hash opens its tab */
  const tabs = [...document.querySelectorAll('.tabbar [role="tab"]')];
  const panels = tabs.map(t => document.getElementById(t.getAttribute("aria-controls")));
  const show = (i, focus) => {
    tabs.forEach((t, j) => { t.setAttribute("aria-selected", String(i === j)); t.tabIndex = i === j ? 0 : -1; panels[j].hidden = i !== j; });
    changed();
    const bar = tabs[i].parentElement; bar.scrollLeft = tabs[i].offsetLeft - bar.offsetLeft - (bar.clientWidth - tabs[i].offsetWidth) / 2;
    if (focus) tabs[i].focus();
  };
  const strip = tabs.length ? tabs[0].parentElement : null;
  const edges = () => {
    if (!strip) return;
    strip.parentElement.classList.toggle("more-l", strip.scrollLeft > 4);
    strip.parentElement.classList.toggle("more-r", strip.scrollLeft + strip.clientWidth < strip.scrollWidth - 4);
  };
  if (strip) {
    strip.addEventListener("scroll", edges, { passive: true });
    new ResizeObserver(edges).observe(strip);
    strip.addEventListener("wheel", e => {
      if (strip.scrollWidth <= strip.clientWidth || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
      e.preventDefault(); strip.scrollLeft += e.deltaY;
    }, { passive: false });
  }
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => { show(i); try { history.replaceState(null, "", "#" + panels[i].id); } catch (e) { /* sandboxed frame */ }
      const top = document.getElementById("tabtop").getBoundingClientRect().top; if (top < 0) window.scrollBy(0, top); });
    t.addEventListener("keydown", e => {
      const k = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (k) { e.preventDefault(); show((i + k + tabs.length) % tabs.length, true); }
    });
  });

  /* Sub-tabs: each .subtabs row shows one of its .subpanel sections */
  const groups = [...document.querySelectorAll(".subtabs")].map(bar => {
    const ts = [...bar.querySelectorAll('[role="tab"]')], ps = ts.map(t => document.getElementById(t.getAttribute("aria-controls")));
    const pick = (i, focus) => {
      ts.forEach((t, j) => { t.setAttribute("aria-selected", String(i === j)); t.tabIndex = i === j ? 0 : -1; ps[j].hidden = i !== j; });
      changed();
      if (focus) ts[i].focus();
    };
    ts.forEach((t, i) => {
      t.addEventListener("click", () => pick(i));
      t.addEventListener("keydown", e => {
        const k = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (k) { e.preventDefault(); pick((i + k + ts.length) % ts.length, true); }
      });
    });
    pick(Math.max(0, ts.findIndex(t => t.getAttribute("aria-selected") === "true")));
    return { ps, pick };
  });

  /* Links to the sections of a tab, under the tab bar (a tab with three or more h2 that have an id) */
  panels.forEach(p => {
    const hs = [...p.children].filter(e => e.tagName === "H2" && e.id); if (hs.length < 3) return;
    const nav = document.createElement("nav"); nav.className = "toc"; nav.setAttribute("aria-label", "In this tab");
    hs.forEach(h => {
      const a = document.createElement("a"), no = h.querySelector(".secno"); a.href = "#" + h.id;
      const t = h.cloneNode(true); t.querySelectorAll(".secno").forEach(x => x.remove());
      if (no) a.appendChild(no.cloneNode(true));
      a.appendChild(document.createTextNode(h.dataset.nav || t.textContent.trim())); nav.appendChild(a);
    });
    p.insertBefore(nav, hs[0]);
  });
  const openHash = () => {
    const id = decodeURIComponent(location.hash.slice(1)); if (!id) return show(0);
    const el = document.getElementById(id); if (!el) return show(0);
    const p = el.closest(".tabpanel"); if (p) show(panels.indexOf(p));
    const sp = el.closest(".subpanel"); if (sp) groups.forEach(g => { const k = g.ps.indexOf(sp); if (k >= 0) g.pick(k); });
    if (el !== p) requestAnimationFrame(() => el.scrollIntoView());
  };
  window.addEventListener("hashchange", openHash); openHash();
  document.querySelectorAll('a[href^="#"]').forEach(a => a.addEventListener("click", () => setTimeout(openHash)));

  /* Version switch: first, second or both */
  document.querySelectorAll(".vpair").forEach(p => p.querySelectorAll(".vswitch button").forEach(b => b.addEventListener("click", () => {
    p.dataset.show = b.dataset.show;
    p.querySelectorAll(".vswitch button").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
  })));

  /* Zoomable figures */
  const MIN = 0.2, MAX = 4;
  document.querySelectorAll("figure.zfig").forEach(fig => {
    const view = fig.querySelector(".zview"), pct = fig.querySelector(".zpct");
    const base = parseFloat(view.style.getPropertyValue("--base")) || 1200;
    let z = 1, user = false;
    const avail = () => Math.max(100, view.clientWidth - 22);
    const fit = () => Math.max(MIN, Math.min(MAX, avail() / base));
    const start = () => Math.min(1, Math.max(fit(), window.innerWidth < 700 ? 0.5 : 0.85));
    const set = (nz, px, py) => {
      nz = Math.max(MIN, Math.min(MAX, nz));
      const full = fig.classList.contains("full");
      px = px ?? view.clientWidth / 2; py = py ?? (full ? view.clientHeight / 2 : 0);
      const sx = (view.scrollLeft + px) / z, sy = (view.scrollTop + py) / z;
      z = nz; view.style.setProperty("--z", z.toFixed(4));
      view.scrollLeft = sx * z - px; if (full) view.scrollTop = sy * z - py;
      pct.textContent = Math.round(z * 100) + "%";
    };
    new ResizeObserver(() => { if (!user && view.clientWidth) set(fig.classList.contains("full") ? fit() : start()); }).observe(view);
    const at = e => { const r = view.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    const act = {
      in: () => set(z * 1.25), out: () => set(z / 1.25), one: () => set(1), fit: () => set(fit()),
      full: () => {
        const on = !fig.classList.contains("full");
        fig.classList.toggle("full", on); document.body.classList.toggle("zlock", on);
        fig.querySelector('[data-z="full"]').textContent = on ? "Close" : "Full window";
        requestAnimationFrame(() => set(on ? Math.max(fit(), Math.min(1, (view.clientHeight - 22) / (view.scrollHeight / z))) : start()));
        if (on) view.focus();
      },
    };
    fig.querySelectorAll("[data-z]").forEach(b => b.addEventListener("click", () => { if (b.dataset.z !== "full") user = true; act[b.dataset.z](); }));
    view.addEventListener("wheel", e => {
      if (!(e.ctrlKey || e.metaKey)) return;
      e.preventDefault(); user = true;
      const [x, y] = at(e); set(z * Math.exp(-e.deltaY * 0.0022), x, y);
    }, { passive: false });
    view.addEventListener("dblclick", e => { user = true; const [x, y] = at(e); set(z * (e.shiftKey ? 1 / 1.5 : 1.5), x, y); });
    view.addEventListener("keydown", e => {
      if (e.key === "+" || e.key === "=") { user = true; act.in(); }
      else if (e.key === "-" || e.key === "_") { user = true; act.out(); }
      else if (e.key === "0") { user = true; act.fit(); }
      else if (e.key === "1") { user = true; act.one(); }
      else if (e.key === "Escape" && fig.classList.contains("full")) act.full();
      else return;
      e.preventDefault();
    });
    let drag = null;
    view.addEventListener("pointerdown", e => {
      if (e.button !== 0 || e.pointerType === "touch") return;
      drag = { x: e.clientX, y: e.clientY, l: view.scrollLeft, t: view.scrollTop, w: window.scrollY, moved: false };
      view.setPointerCapture(e.pointerId);
    });
    view.addEventListener("pointermove", e => {
      if (!drag) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (!drag.moved && Math.abs(dx) + Math.abs(dy) < 4) return;
      drag.moved = true; view.classList.add("drag");
      view.scrollLeft = drag.l - dx;
      if (fig.classList.contains("full")) view.scrollTop = drag.t - dy; else window.scrollTo(window.scrollX, drag.w - dy);
    });
    const end = () => { if (drag && drag.moved) { view.dataset.dragged = "1"; setTimeout(() => delete view.dataset.dragged, 60); } drag = null; view.classList.remove("drag"); };
    view.addEventListener("pointerup", end); view.addEventListener("pointercancel", end);
  });
  document.addEventListener("keydown", e => {
    if (e.key !== "Escape") return;
    const f = document.querySelector("figure.zfig.full"); if (f) f.querySelector('[data-z="full"]').click();
  });

  /* Numbers on a drawing answer to the table beside it. A table.conn (arrow numbers) or table.steps (step numbers)
     belongs to the figures named in its data-fig, or else to the zoomable figure just before it. Pointing at a number
     shows that row as a note and lifts the line; a click keeps the note; pointing at a row lifts its line. */
  const figOf = tb => {
    const keys = (tb.dataset.fig || "").split(/\s+/).filter(Boolean);
    if (keys.length) return keys.map(k => document.querySelector('figure.zfig[data-fig="' + k + '"]')).filter(Boolean);
    for (let n = tb; n && !n.classList.contains("tabpanel"); n = n.parentElement)
      for (let sib = n.previousElementSibling; sib; sib = sib.previousElementSibling) {
        const f = sib.matches("figure.zfig") ? sib : [...sib.querySelectorAll("figure.zfig")].pop();
        if (f) return [f];
      }
    return [];
  };
  const links = [];   /* { svg, sel, rows: Map(n → tr), heads } */
  document.querySelectorAll("table.conn, table.steps").forEach(tb => {
    const steps = tb.classList.contains("steps"), sel = steps ? "g.stp" : "g.bdg:not(.s), g.e";
    const rows = new Map([...tb.tBodies[0].rows].map(r => [r.dataset.n || r.cells[0].textContent.trim(), r]));
    const heads = [...tb.tHead.rows[0].cells].map(c => c.textContent.trim());
    figOf(tb).forEach(fig => {
      const svg = fig.querySelector(".zview svg"); if (!svg) return;
      const has = [...rows.keys()].filter(n => svg.querySelector((steps ? "g.bdg.s" : "g.bdg:not(.s)") + '[data-n="' + n + '"]'));
      if (!has.length) return;
      svg.classList.add("linked"); if (steps) svg.classList.add("steps");
      tb.classList.add("linked");
      links.push({ svg, sel, steps, rows, heads, tb });
    });
  });
  if (links.length) {
    const pop = document.createElement("div"); pop.className = "npop"; pop.hidden = true; pop.setAttribute("role", "status");
    document.body.appendChild(pop);
    let pinned = null;   /* { link, n } */
    const parts = (l, n) => l.svg.querySelectorAll(l.sel.split(", ").map(x => x + '[data-n="' + n + '"]').join(", "));
    const light = (l, n, on) => {
      l.svg.classList.toggle("pick", on);
      l.svg.querySelectorAll(".lit").forEach(x => x.classList.remove("lit"));
      l.rows.forEach(r => r.classList.remove("on"));
      if (!on) return;
      parts(l, n).forEach(x => x.classList.add("lit"));
      const r = l.rows.get(n); if (r) r.classList.add("on");
    };
    const place = at => {
      const r = at.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight, vw = window.innerWidth, vh = window.innerHeight;
      let x = r.left + r.width / 2 - w / 2, y = r.bottom + 10;
      if (y + h > vh - 8) y = r.top - h - 10;
      pop.style.left = Math.max(8, Math.min(vw - w - 8, x)) + "px"; pop.style.top = Math.max(8, y) + "px";
    };
    const note = (l, n, at, pin) => {
      const r = l.rows.get(n); if (!r) return;
      const c = [...r.cells];
      pop.innerHTML = '<p class="nh"><span class="tno"></span><span></span></p><dl></dl>';
      pop.querySelector(".tno").textContent = n; pop.querySelector(".nh span:last-child").innerHTML = c[1] ? c[1].innerHTML : "";
      const dl = pop.querySelector("dl");
      c.slice(2).forEach((cell, i) => {
        if (!cell.textContent.trim()) return;
        const dt = document.createElement("dt"), dd = document.createElement("dd");
        dt.textContent = l.heads[i + 2] || ""; dd.innerHTML = cell.innerHTML; dl.append(dt, dd);
      });
      pop.classList.toggle("pin", !!pin); pop.hidden = false; place(at);
    };
    const clear = () => { if (pinned) light(pinned.link, pinned.n, false); pinned = null; pop.hidden = true; pop.classList.remove("pin"); };
    links.forEach(l => {
      const mark = l.steps ? "g.bdg.s" : "g.bdg:not(.s)";
      const hit = e => { const g = e.target.closest && e.target.closest(mark + "[data-n]"); return g && l.svg.contains(g) && l.rows.has(g.dataset.n) ? g : null; };
      l.svg.addEventListener("mouseover", e => { const g = hit(e); if (g && !pinned) { light(l, g.dataset.n, true); note(l, g.dataset.n, g.querySelector(".badge") || g, false); } });
      l.svg.addEventListener("mouseout", e => { const g = hit(e); if (g && !pinned && !g.contains(e.relatedTarget)) { light(l, g.dataset.n, false); pop.hidden = true; } });
      l.svg.closest(".zview").addEventListener("click", e => {
        const view = e.currentTarget; if (view.dataset.dragged) return;
        const el = document.elementFromPoint(e.clientX, e.clientY), g = el && el.closest && el.closest(mark + "[data-n]");
        if (!g || !l.svg.contains(g) || !l.rows.has(g.dataset.n)) return;
        e.stopPropagation();
        const same = pinned && pinned.link === l && pinned.n === g.dataset.n;
        clear(); if (same) return;
        pinned = { link: l, n: g.dataset.n }; light(l, g.dataset.n, true); note(l, g.dataset.n, g.querySelector(".badge") || g, true);
      });
      l.rows.forEach((r, n) => {
        r.addEventListener("mouseenter", () => { if (!pinned) light(l, n, true); });
        r.addEventListener("mouseleave", () => { if (!pinned) light(l, n, false); });
      });
    });
    document.addEventListener("click", e => { if (pinned && !pop.contains(e.target)) clear(); });
    document.addEventListener("keydown", e => { if (e.key === "Escape") clear(); });
    window.addEventListener("scroll", () => { if (!pop.hidden) clear(); }, { passive: true, capture: true });
    document.addEventListener("tabpage:show", clear);
  }

  /* Screens at full size: [data-lb] buttons; a <template> of .mk marks and an ol.shotlist in the figure are shown too */
  const lbs = document.querySelectorAll("[data-lb]");
  if (lbs.length) {
    const dlg = document.createElement("dialog"); dlg.className = "lb";
    dlg.innerHTML = '<div class="lb-bar"><span></span><button type="button">Close</button></div><div class="pic"><img alt=""></div><ol class="shotlist"></ol>';
    document.body.appendChild(dlg);
    dlg.querySelector("button").addEventListener("click", () => dlg.close());
    dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); });
    lbs.forEach(b => b.addEventListener("click", () => {
      const img = b.querySelector("img"), fig = b.closest("figure");
      const marks = fig.querySelector("template"), list = fig.querySelector("ol.shotlist"), pic = dlg.querySelector(".pic");
      const many = list ? list.querySelectorAll("li").length : 0, noun = (list && list.dataset.noun) || "item";
      dlg.querySelector("span").textContent = b.dataset.lb + (many ? ` · ${many} ${noun}${many === 1 ? "" : "s"}, listed under the picture` : "");
      dlg.querySelector("img").src = img.src; dlg.querySelector("img").alt = img.alt;
      pic.style.maxWidth = img.width && img.getAttribute("width") < 900 ? img.getAttribute("width") + "px" : "";
      pic.querySelectorAll(".mk").forEach(x => x.remove()); if (marks) pic.append(marks.content.cloneNode(true));
      dlg.querySelector(".shotlist").innerHTML = list ? list.innerHTML : ""; dlg.scrollTop = 0;
      dlg.showModal();
    }));
  }
})();
