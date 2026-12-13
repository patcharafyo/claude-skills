/* layout-check.js: find layout faults in architecture-diagram pages.
   Paste the whole file into the browser's JavaScript tool (or the devtools console) on the
   rendered page. It returns a list of problems, one line each, per diagram. An empty list
   means none of these checks failed; still look at the page once.

   Checks, in SVG units, per <svg role="img"> inside a figure:
     text-text      two labels overlap
     text-border    a label sits across the border of a box, chip, zone or icon tile
     text-edge      an edge line runs through a label (badge numbers excepted)
     edge-box       an edge passes through the inside of a box it does not start or end at
     outside        something reaches past the viewBox
     badges         badge numbers on the overview against the rows of the first table
*/
(() => {
  const out = [];
  const inter = (a, b, pad = 0.5) =>
    a.x + pad < b.x + b.width && b.x + pad < a.x + a.width && a.y + pad < b.y + b.height && b.y + pad < a.y + a.height;
  const inside = (a, b, pad = 0.5) =>
    a.x >= b.x - pad && a.y >= b.y - pad && a.x + a.width <= b.x + b.width + pad && a.y + a.height <= b.y + b.height + pad;
  const segHitsBox = (s, b, shrink) => {
    const [x1, y1, x2, y2] = s, r = { x: b.x + shrink, y: b.y + shrink, w: b.width - 2 * shrink, h: b.height - 2 * shrink };
    if (r.w <= 0 || r.h <= 0) return false;
    if (y1 === y2) return y1 > r.y && y1 < r.y + r.h && Math.max(x1, x2) > r.x && Math.min(x1, x2) < r.x + r.w;
    if (x1 === x2) return x1 > r.x && x1 < r.x + r.w && Math.max(y1, y2) > r.y && Math.min(y1, y2) < r.y + r.h;
    return false;
  };
  const segs = (el) => {
    if (el.tagName === 'line') return [[+el.getAttribute('x1'), +el.getAttribute('y1'), +el.getAttribute('x2'), +el.getAttribute('y2')]];
    const d = el.getAttribute('d') || '', s = [];
    let x = 0, y = 0;
    for (const [, c, v] of d.matchAll(/([MHVL])\s*([-\d.\s,]+)/g)) {
      const n = v.trim().split(/[\s,]+/).map(Number);
      if (c === 'M') { x = n[0]; y = n[1]; }
      else if (c === 'H') { s.push([x, y, n[0], y]); x = n[0]; }
      else if (c === 'V') { s.push([x, y, x, n[0]]); y = n[0]; }
      else if (c === 'L') { s.push([x, y, n[0], n[1]]); x = n[0]; y = n[1]; }
    }
    return s;
  };
  const name = (t) => JSON.stringify(t.textContent.trim().slice(0, 40));

  const diagrams = document.querySelectorAll('figure svg[role="img"]');
  if (!diagrams.length) out.push("No diagrams found. Check the frame and selector.");
  diagrams.forEach((svg, i) => {
    const tag = `diagram ${i + 1}`;
    if (!svg.getBoundingClientRect().width) {
      out.push(tag + " hidden. Reveal it and check again.");
      return;
    }
    const vb = svg.viewBox.baseVal;
    const texts = [...svg.querySelectorAll('text')].map((el) => ({ el, b: el.getBBox(), n: el.classList.contains('n') }));
    const rects = [...svg.querySelectorAll('rect')].filter((r) => /\b(box|hot|chip|zone|tile|tile-hot|group)\b/.test(r.getAttribute('class') || ''))
      .map((el) => ({ el, b: el.getBBox(), cls: el.getAttribute('class') }));
    const edges = [...svg.querySelectorAll('line, path')].filter((e) => /\bedge/.test(e.getAttribute('class') || ''))
      .flatMap((el) => segs(el).map((s) => ({ el, s })));

    const tooSmall = texts.filter(({el}) => {
      const m = el.getScreenCTM();
      return m && parseFloat(getComputedStyle(el).fontSize) * Math.hypot(m.c, m.d) < 10.99;
    });
    if (tooSmall.length) out.push(tag + " small text: " + tooSmall.length + " labels below 11 CSS pixels");
    // text-text
    for (let a = 0; a < texts.length; a++) for (let b = a + 1; b < texts.length; b++) {
      const A = texts[a], B = texts[b];
      if (A.n || B.n) continue;
      if (inter(A.b, B.b, 1)) out.push(`${tag} text-text: ${name(A.el)} overlaps ${name(B.el)}`);
    }
    // text-border: partly inside, partly outside a shape
    for (const t of texts) {
      if (t.n) continue;
      for (const r of rects) {
        if (inter(t.b, r.b, 1) && !inside(t.b, r.b, 1)) {
          // a zone label or note sits inside its zone; a label wholly outside is fine
          out.push(`${tag} text-border: ${name(t.el)} crosses the edge of a ${r.cls}`);
        }
      }
    }
    // text-edge
    for (const t of texts) {
      if (t.n) continue;
      const tb = { x: t.b.x + 1, y: t.b.y + 2, width: t.b.width - 2, height: t.b.height - 4 };
      for (const e of edges) {
        if (segHitsBox(e.s, tb, 0)) { out.push(`${tag} text-edge: an edge runs through ${name(t.el)}`); break; }
      }
    }
    // edge-box: through the inside of a box or chip (endpoints sit on borders, so shrink by 2)
    for (const e of edges) for (const r of rects) {
      if (!/\b(box|hot|chip)\b/.test(r.cls)) continue;
      if (segHitsBox(e.s, r.b, 2)) {
        out.push(`${tag} edge-box: segment ${e.s.map(Math.round).join(',')} passes through a ${r.cls} at ${Math.round(r.b.x)},${Math.round(r.b.y)}`);
      }
    }
    // outside the viewBox
    for (const el of [...texts.map((t) => t.el), ...rects.map((r) => r.el)]) {
      const b = el.getBBox();
      if (b.x < vb.x - 0.5 || b.y < vb.y - 0.5 || b.x + b.width > vb.x + vb.width + 0.5 || b.y + b.height > vb.y + vb.height + 0.5) {
        out.push(`${tag} outside: ${el.tagName} ${name(el)} reaches past the viewBox`);
      }
    }
    // badges against the first table (overview only)
    if (i === 0) {
      const nums = [...new Set([...svg.querySelectorAll('text.n')].map((t) => t.textContent.trim()))];
      const rows = [...(document.querySelector('table')?.querySelectorAll('tbody tr') || [])].map((tr) => tr.cells[0]?.textContent.trim());
      const legendOne = [...svg.querySelectorAll('text.n')].filter((t) => t.textContent.trim() === '1').length;
      if (!rows.length) out.push(tag + " missing connection rows");
      if (new Set(rows).size !== rows.length) out.push(tag + " duplicate connection row");
      const missing = rows.filter((r) => !nums.includes(r));
      const extra = nums.filter((n) => !rows.includes(n));
      if (missing.length) out.push(`${tag} badges: table rows with no badge: ${missing.join(', ')}`);
      if (extra.length) out.push(`${tag} badges: badges with no table row: ${extra.join(', ')}`);
      if (legendOne < 2 && rows.includes('1')) out.push(`${tag} badges: badge 1 appears only once (legend or diagram missing it)`);
    }
    // empty band at the bottom
    const bottom = Math.max(...rects.map((r) => r.b.y + r.b.height), ...texts.map((t) => t.b.y + t.b.height));
    if (vb.y + vb.height - bottom > 24) out.push(`${tag} outside: ${Math.round(vb.y + vb.height - bottom)} empty units at the bottom; shrink the viewBox`);
  });
  return out.length ? out : ['no layout problems found'];
})();
