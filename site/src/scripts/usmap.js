// A real US map (Albers USA, shapes built at build time into /geo/*.json) that flies into a clicked state
// and ripples its counties in. Colour is ochre for higher than the 2017-19 average and ink slate for lower: not the red and
// blue of election maps, so a state's colour never reads as a party.
import { esc } from './chart.js';

const NS = 'http://www.w3.org/2000/svg';
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
// small eastern states get a labelled box off the coast, like an election-night map
const SMALL = ['VT', 'NH', 'MA', 'RI', 'CT', 'NJ', 'DE', 'MD', 'DC'];
// label points where a state's centroid sits off its body or in a bay (map units, Albers USA 975 x 610)
const LP = { FL: [790, 545], MI: [690, 182], LA: [562, 486], ID: [200, 165] };

export function hot() { return css('--hot') || '#d06a1f'; }
export function cool() { return css('--cool') || '#1f8a88'; }
const rgb = (h) => { const n = parseInt(h.replace('#', ''), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
// Seven fixed steps rather than a smooth ramp, so a colour always means the same range and can be read off
// the key. steps(cap, eps) = [eps, cap/5, 2*cap/5]: for unemployment (cap 2.5, eps 0.1) that is 0.1, 0.5, 1.0 points.
export const steps = (cap, eps) => [eps ?? cap / 25, cap / 5, (2 * cap) / 5];
// step index: -3..3, 0 = within eps. v: signed, positive = worse.
export function stepOf(v, cap, eps) {
  if (v == null || Number.isNaN(v)) return null;
  const [a, b, c] = steps(cap, eps), x = Math.abs(v), k = x <= a ? 0 : x <= b ? 1 : x <= c ? 2 : 3;
  return v > 0 ? k : -k;
}
const STEP_VAR = { '-3': '--d3', '-2': '--d2', '-1': '--d1', 0: '--d0', 1: '--u1', 2: '--u2', 3: '--u3' };
const STEP_FALLBACK = { '-3': '#1f2a3a', '-2': '#4f6075', '-1': '#a3afbd', 0: '#e6e3dc', 1: '#f0d27a', 2: '#d9a21b', 3: '#8a5a00' };
export function divColor(v, cap, eps) {
  const k = stepOf(v, cap, eps);
  if (k == null) return 'rgba(127,127,127,.14)';
  return css(STEP_VAR[k]) || STEP_FALLBACK[k];
}
// light label text wherever the fill is dark, in either theme (read from the fill's own luminance)
export function onDark(v, cap, eps) { return darkFill(divColor(v, cap, eps)); }
export function darkFill(fill) {
  let c = fill || '';
  if (!c.startsWith('#')) c = css('--page') || '#ffffff'; // no figure: the label sits on the page colour
  const [r, g, b] = rgb(c).map((x) => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.2;
}
const fmtStep = (x, unit) => `${+x.toFixed(2)}${unit === '%' ? '%' : ''}`;
const unitWord = (unit) => (unit === 'pts' ? ' (points)' : unit === '%' ? ' (%)' : '');
// the key: seven swatches, lower on the left, higher on the right, each with its range
// index: print ranges on the measure's own scale where v = index - value (job postings: v = 100 - postings)
export function stepKey(cap, eps, unit, words, index) {
  const [a, b, c] = steps(cap, eps), f = (x) => fmtStep(x, unit);
  const m = (x) => `−${f(x)}`, p = (x) => `+${f(x)}`;
  const cells = index != null
    ? [[-3, `over ${index + c}`], [-2, `${index + b}–${index + c}`], [-1, `${index + a}–${index + b}`], [0, `${index - a}–${index + a}`], [1, `${index - b}–${index - a}`], [2, `${index - c}–${index - b}`], [3, `under ${index - c}`]]
    : [[-3, `below ${m(c)}`], [-2, `${m(b)} to ${m(c)}`], [-1, `${m(a)} to ${m(b)}`], [0, `within ${f(a)}`], [1, `${p(a)} to ${p(b)}`], [2, `${p(b)} to ${p(c)}`], [3, `above ${p(c)}`]];
  return `<div class="stepkey"><div class="sk-bar">${cells.map(([k, t]) => `<span><i style="background:${css(STEP_VAR[k]) || STEP_FALLBACK[k]}"></i>${t}</span>`).join('')}</div><div class="sk-ends"><span>← ${esc(words[1])}</span><span>${esc(words[0])}${index != null ? '' : unitWord(unit)} →</span></div></div>`;
}

export function usMap(box, geo, opts) {
  const W = geo.w, H = geo.h;
  const by = new Map(geo.states.map((s) => [s.abbr, s]));
  box.classList.add('usmap');
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(opts.label || 'Map of US states')}">
    <defs><filter id="um-glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
    <g class="um-states"></g><path class="um-borders" fill="none"/><g class="um-counties"></g><g class="um-sel"></g><g class="um-nums"></g><g class="um-cnums"></g><g class="um-small"></g><g class="um-labels"></g></svg>
    <button class="um-back btn ghost" type="button" hidden>← All states</button><div class="tip"></div>`;
  const svg = box.querySelector('svg'), gS = svg.querySelector('.um-states'), gC = svg.querySelector('.um-counties');
  const gSel = svg.querySelector('.um-sel'), gSmall = svg.querySelector('.um-small'), gLab = svg.querySelector('.um-labels');
  const back = box.querySelector('.um-back'), tip = box.querySelector('.tip');
  const gNum = svg.querySelector('.um-nums'), gCN = svg.querySelector('.um-cnums');
  svg.querySelector('.um-borders').setAttribute('d', geo.borders);
  gS.innerHTML = geo.states.map((s) => `<path data-a="${s.abbr}" d="${s.d}" tabindex="0" role="button" aria-label="${esc(s.name)}"/>`).join('');
  const sp = new Map([...gS.querySelectorAll('path')].map((p) => [p.dataset.a, p]));
  // small-state boxes: a column off the Atlantic coast, joined to each state by a hairline
  gSmall.innerHTML = SMALL.filter((a) => by.has(a)).map((a, i) => {
    const s = by.get(a), x = 912, y = 112 + i * 26;
    return `<g data-a="${a}" role="button" tabindex="0" aria-label="${esc(s.name)}"><line x1="${s.c[0]}" y1="${s.c[1]}" x2="${x}" y2="${y + 10}"/><rect x="${x}" y="${y}" width="60" height="21" rx="3"/><text x="${x + 6}" y="${y + 14.5}">${a}</text><text class="um-bv" x="${x + 55}" y="${y + 14.5}" text-anchor="end"></text></g>`;
  }).join('');

  let vb = [0, 0, W, H], sel = null, anim = 0, countyReq = 0, vals = new Map();
  const setVB = (v) => { vb = v; svg.setAttribute('viewBox', v.map((n) => n.toFixed(1)).join(' ')); svg.style.setProperty('--k', (W / v[2]).toFixed(3)); };
  function fly(to, ms) {
    cancelAnimationFrame(anim);
    if (reduced() || !ms) { setVB(to); return; }
    const from = vb.slice(), t0 = performance.now();
    const step = (now) => { const t = Math.min(1, (now - t0) / ms), e = ease(t); setVB(from.map((f, i) => f + (to[i] - f) * e)); if (t < 1) anim = requestAnimationFrame(step); };
    anim = requestAnimationFrame(step);
  }
  function boxFor(s) {
    let [x0, y0, x1, y1] = s.box; const pad = Math.max(x1 - x0, y1 - y0) * 0.14 + 8;
    x0 -= pad; y0 -= pad; x1 += pad; y1 += pad;
    // keep the map's shape, centred on the state; leave room on the right for the panel on wide screens
    let w = x1 - x0, h = y1 - y0;
    if (w / h > W / H) h = (w * H) / W; else w = (h * W) / H;
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    return [cx - w / 2, cy - h / 2, w, h];
  }

  function paint() {
    for (const [a, p] of sp) { const v = vals.get(a); p.setAttribute('fill', opts.color(v)); }
    for (const g of gSmall.querySelectorAll('g')) { const fill = opts.color(vals.get(g.dataset.a)); g.querySelector('rect').setAttribute('fill', fill); g.classList.toggle('on-dark', darkFill(fill)); const l = opts.stateLabel?.(g.dataset.a); g.querySelector('.um-bv').textContent = l ? l[0] : ''; }
    // the number on each state, like an election-night map; states too small to hold it use the boxes or hover
    const px = box.clientWidth / W, narrow = box.clientWidth < 560;
    // zoomed in on a measure with no county figures: one big number on the state itself
    if (sel && opts.zoomLabel) {
      const s = by.get(sel), l = opts.zoomLabel(sel), dark = opts.dark?.(vals.get(sel));
      gNum.innerHTML = !l ? '' : `<g class="um-zoom ${dark ? 'on-dark' : ''}"><text class="m" x="${s.c[0]}" y="${s.c[1]}">${esc(l[0])}</text>${l[1] ? `<text class="s" x="${s.c[0]}" y="${s.c[1]}" dy="1.5em">${esc(l[1])}</text>` : ''}</g>`;
      return paintCalls();
    }
    gNum.innerHTML = sel || !opts.stateLabel ? '' : geo.states.filter((s) => !SMALL.includes(s.abbr)).map((s) => {
      const l = opts.stateLabel(s.abbr); if (!l) return '';
      const w = (s.box[2] - s.box[0]) * px, [x, y] = LP[s.abbr] || s.c;
      if (w < (narrow ? 26 : 30)) return '';
      const dark = opts.dark?.(vals.get(s.abbr));
      return `<g class="${dark ? 'on-dark' : ''}"><text class="m" x="${x}" y="${y + (narrow || !l[1] ? 4 : 0)}">${esc(l[0])}</text>${!narrow && l[1] ? `<text class="s" x="${x}" y="${y + 13}">${esc(l[1])}</text>` : ''}</g>`;
    }).join('');
    paintCalls();
  }
  function paintCalls() {
    gLab.innerHTML = sel ? '' : (opts.callouts?.() || []).map(({ abbr, text }) => {
      const s = by.get(abbr); if (!s) return '';
      const small = SMALL.includes(abbr), i = SMALL.indexOf(abbr);
      const [x, y] = small ? [912, 112 + i * 26 + 10] : s.c;
      const left = x > W * 0.62, tx = small ? x - 8 : left ? x - 14 : x + 14;
      return `<g class="um-call"><circle cx="${x}" cy="${y}" r="3.5"/><text x="${tx}" y="${y + 4}" text-anchor="${small || left ? 'end' : 'start'}">${esc(text)}</text></g>`;
    }).join('');
  }
  function update(values) { vals = values; paint(); if (sel) paintCounties(); }

  let countyVals = null;
  function paintCounties() {
    countyNums();
    for (const p of gC.querySelectorAll('path')) p.setAttribute('fill', countyVals ? opts.countyColor(countyVals.get(p.dataset.f)) : 'rgba(127,127,127,.06)');
  }
  async function select(a, quiet) {
    if (a === sel) return;
    sel = a; const s = by.get(a);
    gC.innerHTML = ''; gSel.innerHTML = ''; gCN.innerHTML = ''; gNum.innerHTML = '';
    box.classList.toggle('zoomed', !!s);
    back.hidden = !s || !!opts.noBack;
    for (const [k, p] of sp) p.classList.toggle('dim', !!s && k !== a);
    // the small-state boxes and callouts come back only once the camera has pulled out, so they never show blown up
    gSmall.style.transitionDelay = s || reduced() ? '0s' : '.6s';
    gSmall.style.opacity = s ? 0 : 1;
    gSmall.style.pointerEvents = s ? 'none' : '';
    if (!s) { fly([0, 0, W, H], 650); opts.onSelect?.(null, quiet); setTimeout(() => { if (!sel) paint(); }, reduced() ? 0 : 650); return; }
    gLab.innerHTML = '';
    fly(boxFor(s), 720);
    gSel.innerHTML = `<path class="um-glow" d="${s.d}"/>`;
    if (opts.zoomLabel) setTimeout(() => { if (sel === a) paint(); }, reduced() ? 0 : 720);
    opts.onSelect?.(a, quiet);
    // counties ripple out from the middle of the state once the camera has nearly landed
    const req = ++countyReq;
    const [geoC, cv] = await Promise.all([fetch(`${opts.base}/geo/counties/${s.fips}.json`).then((r) => (r.ok ? r.json() : null)).catch(() => null), opts.countyValues ? opts.countyValues(s.fips) : null]);
    if (req !== countyReq || !geoC) return;
    countyVals = cv;
    setTimeout(countyNums, reduced() ? 0 : 720);
    const far = Math.max(...geoC.counties.map((c) => Math.hypot(c.c[0] - s.c[0], c.c[1] - s.c[1])), 1);
    countyGeo = geoC.counties;
    gC.innerHTML = geoC.counties.map((c) => `<path data-f="${c.fips}" data-n="${esc(c.name)}" d="${c.d}" style="animation-delay:${reduced() ? 0 : Math.round(380 + 520 * (Math.hypot(c.c[0] - s.c[0], c.c[1] - s.c[1]) / far))}ms"/>`).join('');
    paintCounties();
  }
  let countyGeo = [];
  // county numbers where a county is wide enough on screen to hold one; hover or tap gives the rest
  function countyNums() {
    if (!sel || !opts.countyLabel || !countyVals) { gCN.innerHTML = ''; return; }
    const k = W / vb[2], px = (box.clientWidth / W) * k;
    gCN.innerHTML = countyGeo.map((c, i) => {
      const t = opts.countyLabel(countyVals.get(c.fips)); if (!t || c.w * px < 30) return '';
      const dk = opts.countyColor ? darkFill(opts.countyColor(countyVals.get(c.fips))) : false;
      return `<text class="${dk ? 'on-dark' : ''}" x="${c.c[0]}" y="${c.c[1]}" style="animation-delay:${reduced() ? 0 : 700 + (i % 20) * 15}ms">${esc(t)}</text>`;
    }).join('');
  }

  // pointer and keyboard
  const pick = (ev) => ev.target.closest('[data-a]')?.dataset.a;
  svg.addEventListener('click', (ev) => { const cp = ev.target.closest('.um-counties path'); if (cp && opts.onCounty) { opts.onCounty(cp.dataset.f, cp.dataset.n, countyVals); return; } const a = pick(ev); if (a) { opts.onUserAction?.(); select(a === sel ? null : a); } else if (sel && !ev.target.closest('.um-counties')) select(null); });
  svg.addEventListener('keydown', (ev) => { if (ev.key !== 'Enter' && ev.key !== ' ') return; const a = pick(ev); if (a) { ev.preventDefault(); opts.onUserAction?.(); select(a === sel ? null : a); } });
  back.addEventListener('click', () => select(null));
  addEventListener('keydown', (ev) => { if (ev.key === 'Escape' && sel && !opts.noBack) select(null); });
  svg.addEventListener('mousemove', (ev) => {
    const c = ev.target.closest('.um-counties path'), a = c ? null : pick(ev);
    const html = c ? opts.countyTip?.(c.dataset.f, c.dataset.n, countyVals) : a && (!sel || a === sel) ? opts.tip(a) : null;
    if (!html) { tip.style.display = 'none'; return; }
    tip.innerHTML = html; tip.style.display = 'block';
    const b = box.getBoundingClientRect();
    tip.style.left = `${Math.max(4, Math.min(ev.clientX - b.left + 14, box.clientWidth - tip.offsetWidth - 4))}px`;
    tip.style.top = `${ev.clientY - b.top + 16}px`;
  });
  svg.addEventListener('mouseleave', () => { tip.style.display = 'none'; });
  // text in map units would shrink with the map on a phone: scale it back up to a readable size
  new ResizeObserver(() => { const w = box.clientWidth; if (!w) return; svg.style.setProperty('--s', Math.max(1, (W / w) * 0.8).toFixed(2)); box.classList.toggle('narrow', w < 560); if (vals.size) paint(); }).observe(box);
  function focusCounty(f) { for (const p of gC.querySelectorAll('path')) p.classList.toggle('picked', p.dataset.f === f); }
  return { update, select, focusCounty, get selected() { return sel; }, byAbbr: by };
}

// counts a number up from where it was; respects reduced motion
export function countUp(el, to, fmt, ms = 650) {
  const from = Number(el.dataset.v ?? 0); el.dataset.v = to;
  if (reduced() || to == null || !Number.isFinite(from)) { el.textContent = to == null ? 'n/a' : fmt(to); return; }
  const t0 = performance.now();
  const step = (now) => { const t = Math.min(1, (now - t0) / ms); el.textContent = fmt(from + (to - from) * ease(t)); if (t < 1) requestAnimationFrame(step); };
  requestAnimationFrame(step);
}

// one county's numbers, for the hover tip and the county card: unemployment against its normal (monthly, not
// seasonally adjusted) and jobs and pay from the quarterly census of employers
const QM = ['Jan to Mar', 'Apr to Jun', 'Jul to Sep', 'Oct to Dec'];
export function countyLines(c, monthName) {
  if (!c) return [];
  const out = [];
  if (c.ur_latest != null) out.push(`<b>${c.ur_latest.toFixed(1)}%</b> unemployed in ${monthName(c.month)}${c.ur_normal != null ? `, ${sgn(c.ur_latest - c.ur_normal)} pts vs its 2017-19 average for that month (${c.ur_normal.toFixed(1)}%)` : ''}`);
  if (c.jobs != null) out.push(`<b>${Math.round(c.jobs).toLocaleString('en-US')}</b> jobs, ${QM[c.qtr - 1]} ${c.year}${c.jobs_pct_1y != null ? `, ${sgn(c.jobs_pct_1y)}% vs a year earlier` : ''}`);
  if (c.wage_wk != null) out.push(`<b>$${Math.round(c.wage_wk).toLocaleString('en-US')}</b> average weekly pay${c.wage_pct_1y != null ? `, ${sgn(c.wage_pct_1y)}% vs a year earlier` : ''}`);
  return out;
}
const sgn = (v) => { const r = +v.toFixed(1); return `${r > 0 ? '+' : r < 0 ? '−' : ''}${Math.abs(r).toFixed(1)}`; };
