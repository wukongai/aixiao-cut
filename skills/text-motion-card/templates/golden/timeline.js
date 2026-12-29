// Break by meaning first. Keep the complete source in brief.json.
// Long clauses are balanced at word boundaries. The three layouts share the copy.
const segmenter = new Intl.Segmenter("zh", {granularity: "word"});
function wrapWords(text, limit) {
  if (text.length <= limit) return [text];
  const parts = Array.from(segmenter.segment(text), x => x.segment);
  let cut = 0, ideal = Math.ceil(text.length / Math.ceil(text.length / limit));
  for (const part of parts) {
    if (cut && Math.abs(cut - ideal) <= Math.abs(cut + part.length - ideal)) break;
    cut += part.length;
  }
  if (!cut || cut >= text.length) cut = ideal;
  return [text.slice(0, cut).trim(), ...wrapWords(text.slice(cut).trim(), limit)].filter(Boolean);
}
function typeset(beat) {
  const rows = [];
  const push = (text, role = "copy") => {
    const lines = wrapWords(text.trim(), type.line_limit);
    for (const str of lines) if (str) rows.push({str, role});
  };
  const clauses = beat.headline.split(/[，,。；;！？!?：:\n]+/u).map(s => s.trim()).filter(Boolean);
  for (const [i, text] of clauses.entries()) {
    const strike = theme.layout.supports_strike_through && beat.strike_text;
    const focus = strike && text.includes(strike) ? strike : beat.highlight;
    if (!focus || !text.includes(focus) || (focus !== strike && i < clauses.length - 1)) {
      push(text);
      continue;
    }
    const pos = text.indexOf(focus);
    const before = text.slice(0, pos);
    const after = text.slice(pos + focus.length);
    const pair = before.match(/^([把将让].{2,4}?)(.{4})$/u);
    if (pair) {
      push(pair[1]);
      push(pair[2]);
    } else {
      push(before);
    }
    push(focus, focus === strike ? "strike" : "focus");
    push(after);
  }
  if (!rows.some(r => r.role === "focus") && rows.length) rows[rows.length - 1].role = "focus";
  return rows;
}
// Match in the original order across wrapped lines, while keeping labels out of the edit.
function splitPaint(rows) {
  const runs = rows.map(() => []);
  const normalize = s => s.replace(/[，,。；;！？!?：:\s]+/gu, "");
  const text = rows.map(r => normalize(r.str)).join("");
  for (const [key, paint] of Object.entries(edits)) {
    if (!key.startsWith("word:")) continue;
    const word = normalize(key.slice(5));
    const pos = text.indexOf(word);
    if (!word || pos < 0) continue;
    // Preserve positions in the unmodified run, including its spaces.
    let offset = 0;
    rows.forEach(({str}, i) => {
      let from = -1, to = -1;
      for (let j = 0; j < str.length; j++) {
        if (!normalize(str[j])) continue;
        if (offset >= pos && offset < pos + word.length) {
          if (from < 0) from = j;
          to = j + 1;
        }
        offset++;
      }
      if (from >= 0) runs[i].push({from, to, paint});
    });
  }
  return runs;
}
let counter = 0;
const pages = brief.beats.map(beat => {
  selectPage(beat);
  const rows = typeset(beat);
  return {...beat, rows, paints: splitPaint(rows), number: beat.role === "hook" ? 0 : ++counter};
});
function applyFrame(t, variant = look) {
  const time = Math.max(0, Math.min(t, duration - .0001));
  const beat = pages.find(b => time < b.end_sec) || pages.at(-1);
  selectPage(beat, variant);
  let page = beat;
  if (variant !== look) {
    const rows = typeset(beat);
    page = {...beat, rows, paints: splitPaint(rows)};
  }
  ctx.drawImage(stock, 0, 0);
  renderers[theme.style_code](page, time - page.start_sec, time);
}
window.__timelines = window.__timelines || {};
window.__timelines.reading = {
  _time: 0,
  pause() { return this; },
  play() { return this; },
  seek(t) { this._time = Number(t) || 0; applyFrame(this._time); return this; },
  totalTime(t) { return t === undefined ? this._time : this.seek(t); },
  duration() { return duration; },
  totalDuration() { return duration; },
  time(t) { return this.totalTime(t); },
  timeScale() { return this; }
};
applyFrame(0);
