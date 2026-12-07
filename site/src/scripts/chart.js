// Small SVG line chart for the explorers: shared month axis, era bands, hover readout, and a
// drag-to-zoom brush that reports the chosen range back to the page (which updates every chart).
const NS = 'http://www.w3.org/2000/svg';
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export const monthName = (m) => `${MONTHS[+m.slice(5, 7) - 1]} ${m.slice(0, 4)}`;

function niceTicks(lo, hi, n) {
  const span = hi - lo || 1, step0 = span / n, mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((s) => span / s <= n) || mag * 10;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

// opts: { months, from, to, series: [{name, color, values, dash}], refs: [{name, value, color}],
//         eras: [{label, start, end}], fmt: (v) => string, onBrush: (fromMonth, toMonth) => void }
export function lineChart(box, opts) {
  box.innerHTML = '';
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', opts.label || 'Line chart');
  const tip = document.createElement('div');
  tip.className = 'tip';
  box.append(svg, tip);
  const fmt = opts.fmt || ((v) => v.toFixed(1));
  const draw = () => {
    const W = box.clientWidth, H = box.clientHeight;
    if (!W) return;
    const narrow = W < 520;
    const L = narrow ? 40 : 48, R = 12, T = 10, B = 26;
    const i0 = Math.max(0, opts.months.indexOf(opts.from)), i1 = opts.months.indexOf(opts.to) < 0 ? opts.months.length - 1 : opts.months.indexOf(opts.to);
    const n = Math.max(1, i1 - i0);
    let lo = Infinity, hi = -Infinity;
    for (const s of opts.series) for (let i = i0; i <= i1; i++) { const v = s.values[i]; if (v != null) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }
    for (const r of opts.refs || []) if (r.value != null) { lo = Math.min(lo, r.value); hi = Math.max(hi, r.value); }
    if (!isFinite(lo)) { svg.innerHTML = `<text x="${W / 2}" y="${H / 2}" text-anchor="middle" fill="${css('--mute')}" font-size="14">No data for this pick in this period</text>`; return; }
    const pad = (hi - lo) * 0.08 || Math.abs(hi) * 0.05 || 1;
    if (opts.zero && lo > 0) lo = 0; else lo -= pad;
    hi += pad;
    const X = (i) => L + ((i - i0) / n) * (W - L - R), Y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
    let g = '';
    for (const e of opts.eras || []) {
      const a = opts.months.indexOf(e.start), b = e.end ? opts.months.indexOf(e.end) : i1;
      if (a < 0 || b < i0 || a > i1) continue;
      // a band covers its end month too, so it runs to the start of the month after (no gaps between eras)
      const xa = X(Math.max(a, i0)), xb = X(Math.min((b < 0 ? i1 : b) + 1, i1));
      const rec = e.kind === 'recession';
      g += `<rect x="${xa}" y="${T}" width="${Math.max(1, xb - xa)}" height="${H - T - B}" fill="${rec ? css('--ink') : css('--band')}" ${rec ? 'opacity="0.13"' : ''}/>`;
      if (!narrow && (xb - xa > 60 || (rec && xb - xa > (e.label.length + 10) * 6.5))) g += `<text x="${xa + 4}" y="${rec ? H - B - 6 : T + 12}" font-size="11.5" fill="${css('--mute')}">${esc(rec ? e.label.replace(' recession', '') + ' recession' : e.label)}</text>`;
    }
    for (const v of niceTicks(lo, hi, narrow ? 4 : 6)) {
      g += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="${css('--rule')}"/>`;
      g += `<text x="${L - 6}" y="${Y(v) + 4}" text-anchor="end" font-size="12" fill="${css('--mute')}">${esc(fmt(v))}</text>`;
    }
    const years = [];
    for (let i = i0; i <= i1; i++) if (opts.months[i].endsWith('-01')) years.push(i);
    const every = Math.ceil(years.length / (narrow ? 4 : 9));
    years.forEach((i, k) => { if (k % every === 0) g += `<text x="${X(i)}" y="${H - 7}" text-anchor="middle" font-size="12" fill="${css('--mute')}">${opts.months[i].slice(0, 4)}</text>`; });
    if (years.length === 0) g += `<text x="${L}" y="${H - 7}" font-size="12" fill="${css('--mute')}">${monthName(opts.months[i0])}</text>`;
    for (const r of opts.refs || []) if (r.value != null) g += `<line x1="${L}" x2="${W - R}" y1="${Y(r.value)}" y2="${Y(r.value)}" stroke="${r.color || css('--ochre')}" stroke-dasharray="5 4" stroke-width="1.5"/>`;
    for (const s of opts.series) {
      let d = '', pen = false;
      for (let i = i0; i <= i1; i++) {
        const v = s.values[i];
        if (v == null) { pen = false; continue; }
        d += `${pen ? 'L' : 'M'}${X(i).toFixed(1)},${Y(v).toFixed(1)}`;
        pen = true;
      }
      g += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="${s.width || 2.4}" ${s.dash ? 'stroke-dasharray="4 3"' : ''} stroke-linejoin="round"/>`;
    }
    g += `<line id="cursor" y1="${T}" y2="${H - B}" stroke="${css('--ink')}" opacity="0" />`;
    g += `<rect id="brush" y="${T}" height="${H - T - B}" fill="${css('--slate')}" opacity="0.15" width="0"/>`;
    svg.innerHTML = g;
    const cursor = svg.querySelector('#cursor'), brush = svg.querySelector('#brush');
    const at = (ev) => { const r = svg.getBoundingClientRect(); const x = ev.clientX - r.left; return Math.max(i0, Math.min(i1, Math.round(i0 + ((x - L) / (W - L - R)) * n))); };
    let start = null;
    svg.onpointermove = (ev) => {
      const i = at(ev);
      cursor.setAttribute('x1', X(i)); cursor.setAttribute('x2', X(i)); cursor.setAttribute('opacity', '0.35');
      const parts = opts.series.map((s) => s.values[i] == null ? null : `${esc(s.name)}: ${esc(fmt(s.values[i]))}`).filter(Boolean);
      tip.innerHTML = `<b>${monthName(opts.months[i])}</b><br>${parts.join('<br>') || 'no data'}`;
      tip.style.display = 'block';
      tip.style.left = `${Math.min(W - 70, Math.max(70, X(i)))}px`;
      tip.style.top = `${T + 8}px`;
      if (start != null) { const a = Math.min(start, i), b = Math.max(start, i); brush.setAttribute('x', X(a)); brush.setAttribute('width', X(b) - X(a)); }
    };
    svg.onpointerleave = () => { tip.style.display = 'none'; cursor.setAttribute('opacity', '0'); };
    if (opts.onBrush) {
      svg.style.cursor = 'crosshair';
      svg.onpointerdown = (ev) => { if (ev.pointerType === 'touch') return; start = at(ev); svg.setPointerCapture(ev.pointerId); };
      svg.onpointerup = (ev) => {
        if (start == null) return;
        const a = Math.min(start, at(ev)), b = Math.max(start, at(ev));
        start = null; brush.setAttribute('width', 0);
        if (b - a >= 3) opts.onBrush(opts.months[a], opts.months[b]);
      };
    }
  };
  const ro = new ResizeObserver(draw);
  ro.observe(box);
  window.addEventListener('themechange', draw);
  draw();
  return { redraw: draw, destroy: () => { ro.disconnect(); window.removeEventListener('themechange', draw); } };
}

// URL state: ?key=value pairs, kept in sync with history.replaceState so any view can be shared.
export function readState(defaults) {
  const q = new URLSearchParams(location.search);
  return Object.fromEntries(Object.entries(defaults).map(([k, v]) => [k, q.get(k) ?? v]));
}
export function writeState(state, defaults) {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(state)) if (v != null && v !== '' && v !== defaults[k]) q.set(k, v);
  const s = q.toString();
  history.replaceState(null, '', s ? `?${s}` : location.pathname);
}
export { esc };
