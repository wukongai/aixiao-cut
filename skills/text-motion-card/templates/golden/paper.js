// Golden master. Fixed-seed stock and one drawing surface shared by preview and export.
const {brief, themes} = window.card;
const look = brief.metadata.look;
const renderers = {};
let theme, color, type, align, stock, edits, linked, ranges;
const stocks = new Map();
const ink = (key, fallback) => edits[key] ?? fallback;
function tint(hex, n) {
  return "#" + hex.slice(1).match(/../g).map(pair => {
    const k = parseInt(pair, 16);
    return Math.round(k + (n > 0 ? 255 - k : k) * n).toString(16).padStart(2, "0");
  }).join("");
}
function selectPage(beat, variant = look) {
  const id = variant.pages[beat.index] || variant.style;
  theme = themes[id];
  type = theme.typography;
  align = window.card.alignOverride || theme.layout.text_align;
  edits = {...variant.colors[0], ...variant.colors[beat.index]};
  color = {...theme.palette, accent: ink("accent", theme.palette.accent)};
  linked = variant.linked;
  if (edits.background) {
    color.paper_top = color.paper_bottom = color.background = edits.background;
  }
  const key = id + color.background;
  if (!stocks.has(key)) {
    if (stocks.size >= 5) stocks.delete(stocks.keys().next().value);
    stocks.set(key, makePaper());
  }
  stock = stocks.get(key);
}
function copyInk(page, focus, fallback) {
  if (page.role === "hook" && edits.title) return edits.title;
  return ink(focus ? "focus" : "body", fallback);
}
const screenCanvas = document.getElementById("screen");
const ctx = screenCanvas.getContext("2d", {alpha: false, willReadFrequently: true});
const W = screenCanvas.width, H = screenCanvas.height;
const duration = brief.total_duration_sec;
const count = brief.beats.filter(b => b.role === "point").length;
const book = brief.source_text.match(/《[^》\n]{1,13}》/)?.[0] || "";
const clamp = t => Math.min(1, Math.max(0, t));
const ease = t => 1 - (1 - clamp(t)) ** 3;
const smooth = t => clamp(t) ** 2 * (3 - 2 * clamp(t));
const num = '"Avenir Next","Arial Black",sans-serif';
const condensed = '"DIN Condensed","Barlow Condensed","Arial Narrow",sans-serif';
function makePaper() {
  const stock = document.createElement("canvas");
  stock.width = W;
  stock.height = H;
  const p = stock.getContext("2d");
  let seed = 130174;
  const rand = () => (seed = (Math.imul(1664525, seed) + 1013904223) >>> 0) / 4294967296;
  const fill = p.createLinearGradient(80, 0, 860, H);
  [color.paper_top, color.background, color.paper_bottom].forEach((c, i) => fill.addColorStop(i / 2, c));
  p.fillStyle = fill;
  p.fillRect(0, 0, W, H);
  const grain = p.getImageData(0, 0, W, H);
  for (let i = 0; i < grain.data.length; i += 4) {
    const value = (rand() - .5) * theme.layout.grain;
    for (let j = 0; j < 3; j++) grain.data[i + j] += value;
  }
  p.putImageData(grain, 0, 0);
  for (let k = 0; k < (theme.layout.fibres || 0); k++) {
    p.fillStyle = rand() > .5 ? "#6b462113" : "#fffdfa50";
    p.fillRect(rand() * W, rand() * H, rand() * 6, rand() * 1.3);
  }
  return stock;
}

function layer(alpha, draw) {
  if (alpha <= 0) return;
  ctx.save();
  ctx.globalAlpha *= clamp(alpha);
  draw();
  ctx.restore();
}
function box(x, y, w, h, fill) {
  ctx.fillStyle = fill;
  ctx.fillRect(x, y, w, h);
}
function line(x, y, x2, y2, fill, width = 2) {
  ctx.beginPath();
  ctx.moveTo(x, y);
  ctx.lineTo(x2, y2);
  ctx.lineWidth = width;
  ctx.strokeStyle = fill;
  ctx.stroke();
}
function dot(x, y, radius, fill) {
  ctx.fillStyle = fill;
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
  ctx.fill();
}
function letter(str, x, y, size, fill, opts = {}) {
  const {anchor = "left", family = type.family, weight = type.weight, max = 754,
         space = 0, thick = 0} = opts;
  ctx.save();
  ctx.textAlign = anchor;
  ctx.textBaseline = "middle";
  ctx.letterSpacing = space + "px";
  ctx.font = weight + " " + size + "px " + family;
  const initial = ctx.measureText(str).width;
  if (initial > max) {
    size *= (max - Math.max(0, space) * [...str].length) /
            (initial - Math.max(0, space) * [...str].length);
    ctx.font = weight + " " + size + "px " + family;
  }
  ctx.isLabel = Boolean(opts.label);
  const width = ctx.measureText(str).width;
  const draw = paint => {
    ctx.fillStyle = paint;
    ctx.fillText(str, x, y);
    if (thick) {
      ctx.lineJoin = "round";
      ctx.strokeStyle = paint;
      ctx.lineWidth = thick;
      ctx.strokeText(str, x, y);
    }
  };
  // Clip full runs, never reshape or reposition neighbouring glyphs.
  if (!opts.label && ranges?.length) {
    const start = x - (anchor === "center" ? width / 2 : anchor === "right" ? width : 0);
    const edge = i => i <= 0 ? -2 * W : i >= str.length ? 2 * W :
      start + ctx.measureText(str.slice(0, i)).width - space / 2;
    const stops = [...new Set([0, str.length, ...ranges.flatMap(r => [r.from, r.to])])].sort((a,b) => a - b);
    for (let i = 0; i < stops.length - 1; i++) {
      const a = stops[i], b = stops[i + 1];
      const range = ranges.findLast(r => r.from <= a && b <= r.to);
      ctx.save();
      ctx.beginPath();
      ctx.rect(edge(a), -2 * H, edge(b) - edge(a), 4 * H);
      ctx.clip();
      ctx.isExtraRun = i > 0;
      draw(range?.paint ?? fill);
      ctx.restore();
    }
    delete ctx.isExtraRun;
  } else draw(fill);
  delete ctx.isLabel;
  ctx.restore();
  return width;
}

// A tapered, slightly dry brush. The moving edge follows the measured glyph run.
function brush(x, y, width, rise, h, color, progress) {
  if (progress <= 0 || width <= 0) return;
  layer(1, () => {
    ctx.translate(x, y);
    ctx.transform(width, -rise, 0, h, 0, 0);
    ctx.beginPath();
    ctx.rect(-.01, -2, 1.02 * ease(progress), 4);
    ctx.clip();
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(0, .40);
    ctx.quadraticCurveTo(.24, -.92, .97, -.34);
    ctx.lineTo(1, -.18);
    ctx.lineTo(.96, -.15);
    ctx.lineTo(.989, .07);
    ctx.bezierCurveTo(.72, -.09, .30, .02, .018, .65);
    ctx.closePath();
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(.06, .78);
    ctx.quadraticCurveTo(.27, .25, .86, .17);
    ctx.quadraticCurveTo(.3, .42, .06, .87);
    ctx.fill();
  });
}
