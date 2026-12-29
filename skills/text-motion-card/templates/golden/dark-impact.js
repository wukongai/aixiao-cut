// B · The premise lands first. Strike through its exact ink width, then punch in the answer.
renderers.B = function drawPage(page, t, time) {
  const {number: k, rows} = page;
  const sun = color.accent, snow = color.text, left = 119, right = 877;
  const sync = linked && sun !== theme.palette.accent;
  const key = ink("focus", sun);
  const grade = linked && key !== theme.palette.accent;
  const glow = ctx.createRadialGradient(806, 1230, 0, 806, 1230, 970);
  glow.addColorStop(0, ink("glow", sync ? tint(sun,-.13) : "#e8b03d") + "0f");
  glow.addColorStop(1, (edits.glow || (sync ? sun : "#d09c12")) + "00");
  box(0, 0, W, H, glow);
  layer(1, () => {
    ctx.translate(left + 13, 344);
    ctx.transform(1, 0, -.24, 1, 0, 0);
    box(0, 0, 20, 52, ink("mark", sun));
    box(31, 0, 20, 52, ink("mark", sun));
  });
  line(215, 370, 767, 370, ink("rule", color.muted), 2);
  letter(String(k || count).padStart(2, "0"), right, 373, type.badge_px, ink("number", sun),
         {label: true, anchor: "right", family: num, weight: 900, max: 94});

  const n = rows.length, crossed = rows.findIndex(r => r.role === "strike");
  const sizes = rows.map(({str, role}, i) => {
    if (role === "focus") return Math.min(type.headline_px, 752 / Math.max(1, str.replace(/\s/g, "").length));
    if (role === "strike") return 169;
    if (!k) return i === 0 ? 83 : 174;
    if (crossed >= 0) return str.length < 4 ? 79 : 108;
    return str.length <= 3 ? 92 : type.body_px;
  });
  const gaps = sizes.slice(1).map((sz, i) =>
    (sizes[i] + sz) / 2 + (i === crossed + 1 && crossed >= 0 ? 87 : n <= 3 ? 69 : 46));
  const span = gaps.reduce((a, b) => a + b, 0);
  const factor = Math.min(1, 877 / (span + (sizes[0] + sizes.at(-1)) * .5));
  let cursor = 929 - span * factor / 2 + (sizes[0] - sizes.at(-1)) * factor / 4;
  const pitch = Math.min(k ? .52 : .4, (page.duration_sec - 1.75) / Math.max(n - 1, 1));
  rows.forEach(({str, role}, i) => {
    ranges = page.paints[i];
    const at = i === 0 ? -.29 : crossed > -1 && i > crossed + 1 ? pitch * i + .20 :
      (crossed > -1 ? .29 : pitch) * i;
    const y = cursor, size = sizes[i] * factor;
    cursor += (gaps[i] || 0) * factor;
    const q = clamp((t - at) / .29), p = ease(q);
    const center = align === "center";
    layer(q * 4, () => {
      ctx.translate(center ? (left + right) / 2 : left, y + 32 * (1 - p));
      const zoom = .79 + .21 * p + .042 * Math.sin(Math.PI * q);
      ctx.scale(zoom, zoom);
      const gold = ctx.createLinearGradient(0, -size / 2, size * .26, size * .50);
      gold.addColorStop(0, grade ? tint(key,.60) : "#fff0a1");
      gold.addColorStop(.42, key);
      gold.addColorStop(1, grade ? tint(key,-.24) : "#f6b82d");
      const weight = role === "focus" || role === "strike" ? 900 : 800;
      const w = letter(str, 0, 0, size, role === "focus" ? (k ? gold : ink("title", gold)) : copyInk(page, false, snow),
                       {anchor: align, max: 751, weight, thick: size > 120 ? 4.8 : 2});
      if (role === "strike") {
        brush((center ? -w / 2 : 0) - 13, size * .21, w + 29, size * .44, 26,
              ink("strike", color.strike), (t - at - .59) / .32);
      }
    });
  });
  box(left, 1459, right - left, 5, "#43423d");
  box(left, 1459, (right - left) * clamp(time / (duration - .46)), 5, ink("progress", sun));
  if (page.end_sec < duration) {
    const wipe = ease((t - page.duration_sec + .14) / .14);
    if (wipe) box(0, H * (1 - wipe), W, H, ink("wipe", sun));
  }
}
