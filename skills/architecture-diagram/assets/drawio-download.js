/* tabpage.py: "Download every drawing for draw.io".
   On a local page the link downloads the zip that sits next to the HTML. In a published Claude artifact a page may not
   start a download itself: it goes through the platform's downloads capability, whose file types include .zip but not
   .drawio or .xml, and the artifact can serve the drawing only as .xml. So there the page fetches data-src (the .xml),
   wraps it, uncompressed, in a one-file zip whose member is data-file (the .drawio name) and saves the zip under the
   link's own file name. Declare the downloads capability on the artifact before publishing. */
{
  const a = document.getElementById("dl-drawio"), msg = document.getElementById("dl-msg");
  const inArtifact = !!(window.claude && typeof window.claude.use === "function");
  const T = new Uint32Array(256);
  for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; T[n] = c >>> 0; }
  const crc32 = b => { let c = 0xFFFFFFFF; for (let i = 0; i < b.length; i++) c = T[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; };
  function zipOne(name, data) {
    const nm = new TextEncoder().encode(name), crc = crc32(data), sz = data.length;
    const lh = new DataView(new ArrayBuffer(30)), ch = new DataView(new ArrayBuffer(46)), end = new DataView(new ArrayBuffer(22));
    [[0, 0x04034b50, 4], [4, 20, 2], [6, 0x0800, 2], [12, 0x21, 2], [14, crc, 4], [18, sz, 4], [22, sz, 4], [26, nm.length, 2]]
      .forEach(([o, v, w]) => w === 4 ? lh.setUint32(o, v, true) : lh.setUint16(o, v, true));
    [[0, 0x02014b50, 4], [4, 20, 2], [6, 20, 2], [8, 0x0800, 2], [14, 0x21, 2], [16, crc, 4], [20, sz, 4], [24, sz, 4], [28, nm.length, 2]]
      .forEach(([o, v, w]) => w === 4 ? ch.setUint32(o, v, true) : ch.setUint16(o, v, true));
    [[0, 0x06054b50, 4], [8, 1, 2], [10, 1, 2], [12, 46 + nm.length, 4], [16, 30 + nm.length + sz, 4]]
      .forEach(([o, v, w]) => w === 4 ? end.setUint32(o, v, true) : end.setUint16(o, v, true));
    return new Blob([lh, nm, data, ch, nm, end], { type: "application/zip" });
  }
  if (a && inArtifact) {
    const zipName = a.getAttribute("href").split("/").pop(), file = a.dataset.file;
    a.removeAttribute("download");
    a.addEventListener("click", async e => {
      e.preventDefault();
      msg.textContent = "Preparing the file…";
      try {
        const dl = await window.claude.use("downloads");
        if (!dl) { msg.textContent = "Saving files is not available in this view. Open the page on claude.ai in a browser to save it."; return; }
        const r = await fetch(a.dataset.src);
        if (!r.ok) throw { message: "the drawing did not load (" + r.status + ")" };
        const blob = zipOne(file, new Uint8Array(await r.arrayBuffer()));
        await dl.save({ filename: zipName, data: blob });
        msg.textContent = "Saved. Unzip it and open " + file + " in draw.io (diagrams.net).";
      } catch (err) {
        const code = err && err.code;
        msg.textContent = code === "declined" ? "Not saved." : code === "rate_limited" ? "A save is already waiting; try again in a moment."
          : "Not saved: " + ((err && (err.message || code)) || "unknown error") + ".";
      }
    });
  }
}
