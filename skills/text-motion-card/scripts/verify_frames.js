// Injected only in the headless preflight. Inspect actual canvas draw calls, including transitions.
(() => {
  const canvas = document.querySelector("#screen");
  const context = canvas.getContext("2d");
  const sample = document.createElement("canvas");
  sample.width = 108;
  sample.height = 192;
  const thumb = sample.getContext("2d", {willReadFrequently: true});
  thumb.imageSmoothingQuality = "high";
  const report = {frames: 0, bounds: [Infinity, Infinity, 0, 0], fonts: {}, pages: [],
                  text_runs: 0, min_body_px: Infinity};
  const normalized = text => text.replace(/[，,。；;！？!?：:\s]+/gu, "");
  for (const p of pages) {
    const rows = p.rows.map(r => r.str);
    if (!rows.length || normalized(rows.join("")) !== normalized(p.headline))
      throw Error("文案丢失或顺序错误 " + p.index);
    report.pages.push({rows, number: p.number, full_frames: 0});
  }
  let frame, beat, seen;
  const tested = new Set();
  const glyph = document.createElement("canvas");
  glyph.width = glyph.height = 96;
  const g = glyph.getContext("2d", {willReadFrequently: true});
  function raster(ch) {
    g.clearRect(0, 0, 96, 96);
    g.fillText(ch, 3, 67);
    return glyph.toDataURL();
  }
  function inspectFont(s, font) {
    const face = font.replace(/[\d.]+px/, "64px");
    const run = [...s].filter(ch => /\p{Script=Han}/u.test(ch));
    if (!run.length) return;
    g.font = face;
    if (!(face in report.fonts)) report.fonts[face] = "";
    for (const ch of run) {
      if (tested.has(face + ch)) continue;
      const ink = raster(ch);
      if (ink === raster("\u{10ffff}") || ink === raster("\u0378") || ink === raster(" "))
        throw Error("缺少中文字形 " + ch);
      report.fonts[face] += ch;
      tested.add(face + ch);
    }
  }
  for (const method of ["fillText", "strokeText"]) {
    const native = context[method].bind(context);
    context[method] = function(str, x, y, ...args) {
      const m = this.measureText(str), tr = this.getTransform();
      const pad = method === "strokeText" ? this.lineWidth / 2 : 0;
      const p = [x - m.actualBoundingBoxLeft - pad, x + m.actualBoundingBoxRight + pad];
      const q = [y - m.actualBoundingBoxAscent - pad, y + m.actualBoundingBoxDescent + pad];
      const b = report.bounds;
      for (const u of p) for (const v of q) {
        const pos = tr.transformPoint({x: u, y: v});
        b[0] = Math.min(b[0], pos.x); b[1] = Math.min(b[1], pos.y);
        b[2] = Math.max(b[2], pos.x); b[3] = Math.max(b[3], pos.y);
      }
      if (method === "fillText" && !this.isLabel && !this.isExtraRun && this.globalAlpha > .98) {
        seen.push(str);
        report.min_body_px = Math.min(report.min_body_px, parseFloat(this.font.match(/[\d.]+px/)[0]) * tr.a);
      }
      const badge = beat.number || count;
      const labels = [book, "序一二三四五六七八九十"[beat.number], String(badge), String(badge).padStart(2, "0")];
      if (this.isLabel ? !labels.includes(str) : !beat.rows.some(row => row.str === str)) throw Error("额外文字或水印 " + str);
      inspectFont(str, this.font);
      report.text_runs++;
      return native(str, x, y, ...args);
    };
  }
  window.scanFrames = (start, end, fps) => {
    const data = [];
    for (frame = start; frame < end; frame++) {
      const t = frame / fps;
      beat = pages.find(b => t < b.end_sec) || pages.at(-1);
      seen = [];
      window.__timelines.reading.seek(t);
      if (normalized(seen.join("")) === normalized(beat.headline))
        report.pages[beat.index - 1].full_frames++;
      thumb.drawImage(canvas, 0, 0, 108, 192);
      const rgb = thumb.getImageData(0, 0, 108, 192).data;
      const y = new Uint8Array(108 * 192);
      for (let i = 0; i < y.length; i++)
        y[i] = (77 * rgb[i*4] + 150 * rgb[i*4+1] + 29 * rgb[i*4+2]) >> 8;
      data.push(btoa(String.fromCharCode(...y)));
      report.frames++;
    }
    return data;
  };
  window.frameReport = report;
})();
