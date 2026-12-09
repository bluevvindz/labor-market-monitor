// Small SVG line chart for the explorers: shared month axis, era bands, hover readout, and a
// drag-to-zoom brush that reports the chosen range back to the page (which updates every chart).
import { placeEraLabels, eraKey } from './eras.js';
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

// opts: { months, from, to, series: [{name, color, values, dash}], refs: [{name, value, color, label}],
//         eras: [{label, start, end}], fmt: (v) => string, onBrush: (fromMonth, toMonth) => void,
//         unit: text above the y axis, direct: true labels each line (and labelled refs) at its right end,
//         'refs' labels only the refs }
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
    // top margin: a unit line (opts.unit) and a row of era names; right margin: direct labels on lines
    const charW = narrow ? 6 : 6.6;
    const lineNames = opts.direct && opts.direct !== 'refs';
    const endLabels = opts.direct ? [...(lineNames ? opts.series.map((q) => q.name) : []), ...(opts.refs || []).filter((r) => r.value != null && r.label).map((r) => r.label)] : [];
    const L = narrow ? 40 : 48, R = endLabels.length ? Math.min(narrow ? 96 : 140, 10 + Math.max(...endLabels.map((t) => t.length)) * charW) : 12;
    const T = (opts.unit ? 18 : 0) + ((opts.eras || []).length ? 43 : 10), B = 26;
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
    if (opts.unit) g += `<text x="0" y="12" font-size="12" font-weight="600" fill="${css('--ink')}">${esc(opts.unit)}</text>`;
    // era bands: each era shaded over its own months (regimes alternate two tones with a hairline gap,
    // recessions darker), named on one of two rows above the plot, centred over its span
    const segs = [];
    let alt = 0;
    for (const e of opts.eras || []) {
      const a = opts.months.indexOf(e.start), b = e.end ? opts.months.indexOf(e.end) : i1;
      if (a < 0 || b < i0 || a > i1) continue;
      // a band covers its end month too, so it runs to the start of the month after
      segs.push({ ...e, x0: X(Math.max(a, i0)), x1: X(Math.min((b < 0 ? i1 : b) + 1, i1)), alt: e.kind === 'recession' ? 0 : alt++ % 2 });
    }
    for (const q of segs.filter((z) => z.kind !== 'recession')) g += `<rect x="${q.x0 + 0.5}" y="${T}" width="${Math.max(1, q.x1 - q.x0 - 1)}" height="${H - T - B}" fill="${css('--ink')}" opacity="${q.alt ? 0.085 : 0.04}"/>`;
    for (const q of segs.filter((z) => z.kind === 'recession')) g += `<rect x="${q.x0}" y="${T}" width="${Math.max(1.5, q.x1 - q.x0)}" height="${H - T - B}" fill="${css('--ink')}" opacity="0.2"/>`;
    const fsE = narrow ? 10.5 : 11;
    const labs = placeEraLabels(segs, (t) => t.length * fsE * 0.6, [L, W - R], 3);
    eraKey(box, labs);
    // era numbers go on last, with a halo, so grid and data lines never run through them
    const marks = labs.filter((o) => o.marker).map((lb) => `<text x="${lb.x}" y="${T + 12}" text-anchor="middle" font-size="${fsE}" font-weight="700" fill="${css('--ink')}" stroke="${css('--panel')}" stroke-width="3" paint-order="stroke">${esc(lb.text)}</text>`).join('');
    for (const lb of labs.filter((o) => !o.marker)) {
      const y = T - 4 - lb.row * 13, cx = Math.max(lb.seg.x0, Math.min(lb.seg.x1, lb.x));
      g += `<text x="${lb.x}" y="${y}" text-anchor="middle" font-size="${fsE}" fill="${css('--ink')}" ${lb.seg.kind === 'recession' || lb.seg.id === 'pandemic' ? 'font-weight="700"' : ''}>${esc(lb.text)}</text>`;
      // a connector from an upper-row name down to its band, unless a lower-row name sits in the way
      if (lb.row && !labs.some((o) => !o.marker && o.row < lb.row && Math.abs(o.x - cx) < o.w / 2 + 3)) g += `<line x1="${cx}" x2="${cx}" y1="${y + 3}" y2="${T}" stroke="${css('--mute')}" stroke-width="0.8"/>`;
    }
    for (const v of niceTicks(lo, hi, narrow ? 4 : 6)) {
      g += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="${css('--rule')}"/>`;
      g += `<text x="${L - 6}" y="${Y(v) + 4}" text-anchor="end" font-size="12" fill="${css('--mute')}">${esc(fmt(v))}</text>`;
    }
    const years = [];
    for (let i = i0; i <= i1; i++) if (opts.months[i].endsWith('-01')) years.push(i);
    const every = Math.ceil(years.length / (narrow ? 4 : 9));
    years.forEach((i, k) => {
      g += `<line x1="${X(i)}" x2="${X(i)}" y1="${H - B}" y2="${H - B + (k % every === 0 ? 5 : 3)}" stroke="${css('--mute')}"/>`;
      if (k % every === 0) g += `<text x="${X(i)}" y="${H - 7}" text-anchor="middle" font-size="12" fill="${css('--ink')}">${opts.months[i].slice(0, 4)}</text>`;
    });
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
    // direct labels: each line's name at its last point, nudged apart so they never overlap
    if (opts.direct) {
      const lab = [];
      if (lineNames) for (const s2 of opts.series) { let k = i1; while (k >= i0 && s2.values[k] == null) k--; if (k >= i0) lab.push({ y: Y(s2.values[k]), t: s2.name, c: s2.color, b: 600 }); }
      for (const r of opts.refs || []) if (r.value != null && r.label) lab.push({ y: Y(r.value), t: r.label, c: r.color || css('--ochre'), b: 400 });
      lab.sort((a, b) => a.y - b.y);
      for (let k = 1; k < lab.length; k++) if (lab[k].y - lab[k - 1].y < 13) lab[k].y = lab[k - 1].y + 13;
      for (const q of lab) g += `<text x="${W - R + 6}" y="${q.y + 4}" font-size="${narrow ? 11 : 12}" font-weight="${q.b}" fill="${q.c}">${esc(q.t)}</text>`;
    }
    g += `<line id="cursor" y1="${T}" y2="${H - B}" stroke="${css('--ink')}" opacity="0" />`;
    g += `<rect id="brush" y="${T}" height="${H - T - B}" fill="${css('--slate')}" opacity="0.15" width="0"/>`;
    svg.innerHTML = g + marks;
    const cursor = svg.querySelector('#cursor'), brush = svg.querySelector('#brush');
    const at = (ev) => { const r = svg.getBoundingClientRect(); const x = ev.clientX - r.left; return Math.max(i0, Math.min(i1, Math.round(i0 + ((x - L) / (W - L - R)) * n))); };
    let start = null;
    svg.onpointermove = (ev) => {
      const i = at(ev);
      cursor.setAttribute('x1', X(i)); cursor.setAttribute('x2', X(i)); cursor.setAttribute('opacity', '0.35');
      const parts = opts.series.map((s) => s.values[i] == null ? null : `${esc(s.name)}: ${esc(fmt(s.values[i]))}`).filter(Boolean);
      const inEra = segs.filter((q) => { const m = opts.months[i]; return m >= q.start && (!q.end || m <= q.end); }).map((q) => esc(q.label));
      tip.innerHTML = `<b>${monthName(opts.months[i])}</b>${inEra.length ? `<br><span style="opacity:.8">${inEra.join(', ')}</span>` : ''}<br>${parts.join('<br>') || 'no data'}`;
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
  // keep keys that belong to other widgets on the same page
  const q = new URLSearchParams(location.search);
  for (const k of Object.keys(defaults)) q.delete(k);
  for (const [k, v] of Object.entries(state)) if (v != null && v !== '' && v !== defaults[k]) q.set(k, v);
  const s = q.toString();
  history.replaceState(null, '', s ? `?${s}` : location.pathname);
}
export { esc };
