// A · Thread-bound book. Thin brass rules, cinnabar seal, soft ink and a drawn underline.
renderers.A = function drawPage(page, t) {
  const {number: k, rows} = page;
  const mid = 505, red = color.accent, brass = ink("rule", color.muted);
  const tail = page.end_sec >= duration ? 1 : smooth((page.duration_sec - t) / .42);
  const opening = ease((page.start_sec + t) / 1.05);
  for (const dir of [-1, 1]) {
    const x = mid + dir * 76;
    line(x, 376, x + dir * 285 * opening, 376, brass, 2);
    dot(x, 376, 3.5, brass);
  }
  layer(1, () => {
    ctx.translate(mid, 376);
    ctx.rotate(Math.PI / 4);
    box(-32, -32, 64, 64, ink("seal", red));
    ctx.strokeStyle = "#fae8c9";
    ctx.lineWidth = 1.45;
    ctx.strokeRect(-28, -28, 56, 56);
  });
  letter("序一二三四五六七八九十"[k] || String(k), mid, 378, type.badge_px, ink("number", "#fff9e8"),
         {label: true, anchor: "center", max: 46});
  const n = rows.length, gap = Math.min(212, 654 / Math.max(1, n - 1));
  const fontCap = n > 4 ? gap * .76 : type.headline_px + 20;
  const delay = Math.min(k ? .72 : .48, (page.duration_sec - 2.05) / Math.max(1, n - 1));
  rows.forEach(({str, role}, i) => {
    ranges = page.paints[i];
    const focus = role === "focus", at = i ? delay * i : -.39;
    const alpha = smooth((t - at) / .61);
    const y = 884 + (i - (n - 1) / 2) * gap + 18 * (1 - alpha);
    const base = str.length < 3 && n > 2 ? 78 : type.body_px;
    const size = Math.min(fontCap, focus ? type.headline_px + (k ? 0 : 16) : base);
    const center = align === "center", x = center ? mid : 131;
    layer(tail * alpha, () => {
      const w = letter(str, x, y, size, copyInk(page, focus, focus ? red : color.text), {
        anchor: align, weight: 900, max: 752, space: focus ? 6 : 4, thick: focus ? 1.6 : 1
      });
      if (focus) {
        const span = Math.min(492, w * .89), start = center ? mid - span / 2 : x;
        const markY = y + Math.min(size * .76, gap * .57);
        brush(start, markY, span, 5, 8, ink("underline", red), (t - at - .49) / .8);
      }
    });
  });
  const pitch = Math.min(48, 300 / Math.max(1, count));
  const inset = mid - Math.max(72, count * pitch / 2 + 26);
  line(144, 1426, inset, 1426, brass, 1.8);
  line(mid * 2 - inset, 1426, 866, 1426, brass, 1.8);
  for (let j = 1; j <= count; j++) {
    const x = mid + (j - (count + 1) / 2) * pitch;
    dot(x, 1426, j === k ? 9 : 5, j === k ? ink("progress", red) : color.muted);
  }
}
