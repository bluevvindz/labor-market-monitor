// A real US map (Albers USA, shapes built at build time into /geo/*.json) that flies into a clicked state
// and ripples its counties in. Colour is orange for worse than normal and teal for better: not the red and
// blue of election maps, so a state's colour never reads as a party.
import { esc } from './chart.js';

const NS = 'http://www.w3.org/2000/svg';
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
// small eastern states get a labelled box off the coast, like an election-night map
const SMALL = ['VT', 'NH', 'MA', 'RI', 'CT', 'NJ', 'DE', 'MD', 'DC'];

export function hot() { return css('--hot') || '#d06a1f'; }
export function cool() { return css('--cool') || '#1f8a88'; }
const rgb = (h) => { const n = parseInt(h.replace('#', ''), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
// v: signed, positive = worse. cap: value at full colour.
export function divColor(v, cap) {
  if (v == null || Number.isNaN(v)) return 'rgba(127,127,127,.14)';
  const f = Math.min(1, Math.abs(v) / cap) ** 0.8, c = rgb(v > 0 ? hot() : cool());
  return `rgba(${c[0]},${c[1]},${c[2]},${(0.1 + 0.9 * f).toFixed(3)})`;
}

export function usMap(box, geo, opts) {
  const W = geo.w, H = geo.h;
  const by = new Map(geo.states.map((s) => [s.abbr, s]));
  box.classList.add('usmap');
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(opts.label || 'Map of US states')}">
    <defs><filter id="um-glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
    <g class="um-states"></g><path class="um-borders" fill="none"/><g class="um-counties"></g><g class="um-sel"></g><g class="um-small"></g><g class="um-labels"></g></svg>
    <button class="um-back btn ghost" type="button" hidden>← All states</button><div class="tip"></div>`;
  const svg = box.querySelector('svg'), gS = svg.querySelector('.um-states'), gC = svg.querySelector('.um-counties');
  const gSel = svg.querySelector('.um-sel'), gSmall = svg.querySelector('.um-small'), gLab = svg.querySelector('.um-labels');
  const back = box.querySelector('.um-back'), tip = box.querySelector('.tip');
  svg.querySelector('.um-borders').setAttribute('d', geo.borders);
  gS.innerHTML = geo.states.map((s) => `<path data-a="${s.abbr}" d="${s.d}" tabindex="0" role="button" aria-label="${esc(s.name)}"/>`).join('');
  const sp = new Map([...gS.querySelectorAll('path')].map((p) => [p.dataset.a, p]));
  // small-state boxes: a column off the Atlantic coast, joined to each state by a hairline
  gSmall.innerHTML = SMALL.filter((a) => by.has(a)).map((a, i) => {
    const s = by.get(a), x = 922, y = 118 + i * 25;
    return `<g data-a="${a}" role="button" tabindex="0" aria-label="${esc(s.name)}"><line x1="${s.c[0]}" y1="${s.c[1]}" x2="${x}" y2="${y + 9}"/><rect x="${x}" y="${y}" width="34" height="19" rx="3"/><text x="${x + 17}" y="${y + 13.5}" text-anchor="middle">${a}</text></g>`;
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
    for (const g of gSmall.querySelectorAll('g')) g.querySelector('rect').setAttribute('fill', opts.color(vals.get(g.dataset.a)));
    gLab.innerHTML = sel ? '' : (opts.callouts?.() || []).map(({ abbr, text }) => {
      const s = by.get(abbr); if (!s) return '';
      const small = SMALL.includes(abbr), i = SMALL.indexOf(abbr);
      const [x, y] = small ? [922, 118 + i * 25 + 9] : s.c;
      const left = x > W * 0.62, tx = small ? x - 8 : left ? x - 14 : x + 14;
      return `<g class="um-call"><circle cx="${x}" cy="${y}" r="3.5"/><text x="${tx}" y="${y + 4}" text-anchor="${small || left ? 'end' : 'start'}">${esc(text)}</text></g>`;
    }).join('');
  }
  function update(values) { vals = values; paint(); if (sel) paintCounties(); }

  let countyVals = null;
  function paintCounties() {
    for (const p of gC.querySelectorAll('path')) p.setAttribute('fill', countyVals ? opts.countyColor(countyVals.get(p.dataset.f)) : 'rgba(127,127,127,.06)');
  }
  async function select(a, quiet) {
    if (a === sel) return;
    sel = a; const s = by.get(a);
    gC.innerHTML = ''; gSel.innerHTML = '';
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
    opts.onSelect?.(a, quiet);
    // counties ripple out from the middle of the state once the camera has nearly landed
    const req = ++countyReq;
    const [geoC, cv] = await Promise.all([fetch(`${opts.base}/geo/counties/${s.fips}.json`).then((r) => (r.ok ? r.json() : null)).catch(() => null), opts.countyValues ? opts.countyValues(s.fips) : null]);
    if (req !== countyReq || !geoC) return;
    countyVals = cv;
    const far = Math.max(...geoC.counties.map((c) => Math.hypot(c.c[0] - s.c[0], c.c[1] - s.c[1])), 1);
    gC.innerHTML = geoC.counties.map((c) => `<path data-f="${c.fips}" data-n="${esc(c.name)}" d="${c.d}" style="animation-delay:${reduced() ? 0 : Math.round(380 + 520 * (Math.hypot(c.c[0] - s.c[0], c.c[1] - s.c[1]) / far))}ms"/>`).join('');
    paintCounties();
  }

  // pointer and keyboard
  const pick = (ev) => ev.target.closest('[data-a]')?.dataset.a;
  svg.addEventListener('click', (ev) => { const a = pick(ev); if (a) { opts.onUserAction?.(); select(a === sel ? null : a); } else if (sel && !ev.target.closest('.um-counties')) select(null); });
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
  new ResizeObserver(() => { const w = box.clientWidth; if (!w) return; svg.style.setProperty('--s', Math.max(1, (W / w) * 0.8).toFixed(2)); box.classList.toggle('narrow', w < 560); }).observe(box);
  return { update, select, get selected() { return sel; }, byAbbr: by };
}

// counts a number up from where it was; respects reduced motion
export function countUp(el, to, fmt, ms = 650) {
  const from = Number(el.dataset.v ?? 0); el.dataset.v = to;
  if (reduced() || to == null || !Number.isFinite(from)) { el.textContent = to == null ? 'n/a' : fmt(to); return; }
  const t0 = performance.now();
  const step = (now) => { const t = Math.min(1, (now - t0) / ms); el.textContent = fmt(from + (to - from) * ease(t)); if (t < 1) requestAnimationFrame(step); };
  requestAnimationFrame(step);
}
