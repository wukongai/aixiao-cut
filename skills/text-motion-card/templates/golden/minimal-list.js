// C · Condensed counters step across a common grid. The navy reverse follows the answer.
renderers.C = function drawPage(page, t) {
  const {number: k, rows} = page;
  const blue = color.accent, navy = color.text;
  const left = 113, right = 878, span = right - left;
  box(left, 339, span, 6, ink("rule", navy));
  const pitch = Math.min(90, 310 / Math.max(1, count));
  for (let j = 0; j < count; j++) {
    box(left + j * pitch, 374, pitch * .8, 14, j < k ? ink("progress", blue) : color.muted);
    box(left + j * span / count, 1463, span / count - 10, 8, j < k ? ink("progress", blue) : color.muted);
  }
  if (k && book) {
    letter(book, right, 383, 36, ink("book", navy), {label: true, anchor: "right", weight: 650, space: 2, max: 420});
  }
  const step = k > 0 && align !== "center" ? Math.min(93, 186 / Math.max(1, count - 1)) * (k - 1) : 0;
  const base = left + step, middle = (base + right) / 2;
  if (k) {
    const p = ease((t + .10) / .26);
    layer(p, () => {
      letter(String(k).padStart(2, "0"), align === "center" ? middle : base - 4,
             662 + (1 - p) * 56, type.badge_px, ink("number", blue), {
               label: true, family: condensed, anchor: align, weight: 800, space: -2, max: 425
             });
    });
    line(base, 858, base + (right - base) * ease((t - .08) / .33), 858, ink("rule", navy), 3);
  }
  const n = rows.length;
  const gap = k ? Math.min(169, 545 / n) : Math.min(226, 792 / n);
  const pitchTime = Math.min(k ? .49 : .36, (page.duration_sec - 1.65) / Math.max(1, n - 1));
  rows.forEach(({str, role}, i) => {
    ranges = page.paints[i];
    const focus = role === "focus", delay = k ? .31 + i * pitchTime : i ? i * pitchTime : -.22;
    const p = ease((t - delay) / .24);
    const y = (k ? 1160 : 876) + (i - (n - 1) / 2) * gap + (focus && !k ? 27 : 0);
    const size = Math.min((focus ? .78 : .71) * gap,
                          k ? (focus ? type.headline_px : type.body_px) : i ? 181 : 82);
    const available = right - base, bar = gap * (k ? .96 : 1.06);
    if (focus) {
      const w = k && str.length <= 2 && align === "left" ? Math.min(available, size * 2.55) : available;
      box(base, y - bar / 2, w * p, bar, ink("block", k ? navy : blue));
    }
    const show = ease((t - delay - (focus ? .055 : 0)) / .23);
    layer(show, () => {
      ctx.beginPath();
      ctx.rect(base - 4, y - gap / 2, available + 8, gap);
      ctx.clip();
      const padding = focus ? 23 : 0;
      const x = align === "center" ? middle : base + padding;
      letter(str, x, y + (1 - show) * size * .45, size, copyInk(page, focus, focus ? "#fff" : navy),
             {anchor: align, max: available - padding * 2, thick: focus || size > 100 ? 2.9 : 1.4});
    });
  });
  if (page.end_sec < duration) {
    const wipe = ease((t - page.duration_sec + .13) / .13);
    if (wipe) box(0, 0, W * wipe, H, ink("wipe", navy));
  }
}
