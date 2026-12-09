// A tweened, clickable bubble chart in plain SVG, shared by the homepage hiring map and the AI page.
// chart.update({ points, selected, big, trail, domain }) moves every bubble smoothly to its new place.
//   point: { id, x, y, v (size value), color, label, tip (html), faint }
// Hover shows a tooltip, click or Enter selects (opts.onSelect), and the axes ease with the data
// unless a fixed domain is given.
const NS = 'http://www.w3.org/2000/svg';
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const el = (tag, attrs = {}) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); return e; };

function ticks(lo, hi, n) {
  const span = hi - lo || 1, raw = span / n, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= n) || mag * 10;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

export function bubbleChart(box, opts) {
  box.innerHTML = '';
  box.classList.add('bub');
  const svg = el('svg', { role: 'img', 'aria-label': opts.label || 'Bubble chart' });
  const tip = document.createElement('div');
  tip.className = 'tip';
  box.append(svg, tip);
  const gBig = el('text', { class: 'bub-big', 'text-anchor': 'middle' });
  const gQuad = el('g'), gAxes = el('g'), gTrail = el('g'), gDots = el('g'), gLabels = el('g');
  svg.append(gBig, gQuad, gAxes, gTrail, gDots, gLabels);
  const xF = opts.xFmt || ((v) => v.toFixed(1)), yF = opts.yFmt || ((v) => v.toFixed(1));
  const logY = !!opts.logY;
  let orderKey = '', pts = [], sel = null, hover = null, trail = [], fixed = null, raf = 0, dims = null;
  const cur = new Map(); // id -> {x, y, r}
  let dom = null, domT = null; // eased and target axis domains [x0, x1, y0, y1]
  const nodes = new Map();

  function layout() {
    const W = box.clientWidth, H = box.clientHeight;
    const narrow = W < 560;
    dims = { W, H, narrow, L: narrow ? 46 : 58, R: 14, T: narrow ? 30 : 14, B: narrow ? 40 : 46 };
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  }
  const yv = (v) => (logY ? Math.log10(Math.max(v, 1)) : v);
  const sx = (v) => dims.L + ((v - dom[0]) / (dom[1] - dom[0] || 1)) * (dims.W - dims.L - dims.R);
  const sy = (v) => dims.H - dims.B - ((yv(v) - dom[2]) / (dom[3] - dom[2] || 1)) * (dims.H - dims.T - dims.B);

  function targetDomain() {
    if (fixed) return [fixed[0], fixed[1], yv(fixed[2]), yv(fixed[3])];
    const xs = pts.filter((p) => p.x != null && p.y != null);
    if (!xs.length) return dom || [-1, 1, -1, 1];
    let x0 = Math.min(0, ...xs.map((p) => p.x)), x1 = Math.max(0, ...xs.map((p) => p.x));
    let y0 = Math.min(0, ...xs.map((p) => yv(p.y))), y1 = Math.max(0, ...xs.map((p) => yv(p.y)));
    const mx = opts.minX || 3, my = opts.minY || 0.5;
    if (x1 - x0 < 2 * mx) { const c = (x0 + x1) / 2; x0 = Math.min(x0, c - mx); x1 = Math.max(x1, c + mx); }
    if (y1 - y0 < 2 * my) { const c = (y0 + y1) / 2; y0 = Math.min(y0, c - my); y1 = Math.max(y1, c + my); }
    const px = (x1 - x0) * 0.1, py = (y1 - y0) * 0.12;
    return [x0 - px, x1 + px, y0 - py, y1 + py];
  }

  function radius(p) {
    const maxV = opts.maxV || Math.max(...pts.map((q) => q.v || 0), 1);
    const rMax = (dims.narrow ? 0.6 : 1) * (opts.rMax || 34);
    return Math.max(opts.rMin || 3, rMax * Math.sqrt((p.v || 0) / maxV));
  }

  function drawAxes() {
    gAxes.innerHTML = '';
    const { W, H, L, R, T, B, narrow } = dims;
    const mute = css('--mute'), rule = css('--rule');
    const xt = ticks(dom[0], dom[1], narrow ? 4 : 7), ytRaw = logY ? (opts.yTicks || []) : ticks(dom[2], dom[3], 5);
    for (const v of xt) {
      const x = sx(v);
      gAxes.append(el('line', { x1: x, x2: x, y1: T, y2: H - B, stroke: v === 0 && !opts.noZero ? mute : rule, 'stroke-width': v === 0 && !opts.noZero ? 1.2 : 1, 'stroke-dasharray': v === 0 && !opts.noZero ? '' : '2 4' }));
      const t = el('text', { x, y: H - B + 16, 'text-anchor': 'middle', 'font-size': 11.5, fill: mute }); t.textContent = xF(v); gAxes.append(t);
    }
    for (const v of ytRaw) {
      const tv = logY ? Math.log10(v) : v;
      if (tv < dom[2] || tv > dom[3]) continue;
      const y = H - B - ((tv - dom[2]) / (dom[3] - dom[2])) * (H - T - B);
      gAxes.append(el('line', { x1: L, x2: W - R, y1: y, y2: y, stroke: v === 0 && !logY && !opts.noZero ? mute : rule, 'stroke-width': v === 0 && !logY && !opts.noZero ? 1.2 : 1, 'stroke-dasharray': v === 0 && !logY && !opts.noZero ? '' : '2 4' }));
      const t = el('text', { x: L - 6, y: y + 4, 'text-anchor': 'end', 'font-size': 11.5, fill: mute }); t.textContent = yF(v); gAxes.append(t);
    }
    const xl = el('text', { x: (L + W - R) / 2, y: H - 6, 'text-anchor': 'middle', 'font-size': 12.5, fill: css('--ink'), 'font-weight': 600 }); xl.textContent = opts.xLabel || ''; gAxes.append(xl);
    // phones: the y label sits above the plot, where it cannot collide with the tick labels
    const yl = narrow ? el('text', { x: 4, y: 12, 'text-anchor': 'start', 'font-size': 12, fill: css('--ink'), 'font-weight': 600 })
      : el('text', { x: 12, y: T + (H - T - B) / 2, 'text-anchor': 'middle', 'font-size': 12.5, fill: css('--ink'), 'font-weight': 600, transform: `rotate(-90 12 ${T + (H - T - B) / 2})` });
    yl.textContent = (narrow ? '↑ ' : '') + (opts.yLabel || ''); gAxes.append(yl);
    gQuad.innerHTML = '';
    if (opts.quadrants && !logY) {
      const [tl, tr, bl, br] = opts.quadrants, f = narrow ? 10.5 : 12;
      const put = (s, x, y, a) => { const t = el('text', { x, y, 'text-anchor': a, 'font-size': f, fill: mute, 'font-style': 'italic', opacity: 0.85 }); t.textContent = s; gQuad.append(t); };
      put(tl, L + 6, T + 14, 'start'); if (!narrow) put(tr, W - R - 6, T + 14, 'end'); else put(tr, W - R - 6, T + 30, 'end'); put(bl, L + 6, H - B - 8, 'start'); put(br, W - R - 6, H - B - 8, 'end');
    }
    gBig.setAttribute('x', (L + W - R) / 2); gBig.setAttribute('y', T + (H - T - B) / 2 + (narrow ? 18 : 30));
    gBig.setAttribute('font-size', narrow ? 46 : 92); gBig.setAttribute('fill', css('--ink'));
  }

  function showTip(p, ev) {
    if (!p || !cur.has(p.id)) return;
    tip.innerHTML = p.tip || `<b>${p.label}</b>`;
    tip.style.display = 'block';
    const b = box.getBoundingClientRect();
    const x = (ev ? ev.clientX - b.left : sx(cur.get(p.id).x)) + 14, y = (ev ? ev.clientY - b.top : sy(cur.get(p.id).y)) + 14;
    tip.style.left = `${Math.min(x, b.width - tip.offsetWidth - 4)}px`;
    tip.style.top = `${Math.min(y, b.height - tip.offsetHeight - 4)}px`;
  }

  function ensureNodes() {
    const ids = new Set(pts.map((p) => p.id));
    for (const [id, n] of nodes) if (!ids.has(id)) { n.remove(); nodes.delete(id); cur.delete(id); }
    for (const p of pts) {
      if (nodes.has(p.id)) continue;
      const c = el('circle', { tabindex: -1, role: 'button', 'aria-label': p.label });
      c.addEventListener('mouseenter', (ev) => { hover = p.id; showTip(pts.find((q) => q.id === p.id), ev); paint(); });
      c.addEventListener('mousemove', (ev) => showTip(pts.find((q) => q.id === p.id), ev));
      c.addEventListener('mouseleave', () => { hover = null; tip.style.display = 'none'; paint(); });
      c.addEventListener('click', () => opts.onSelect?.(p.id));
      c.addEventListener('keydown', (ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); opts.onSelect?.(p.id); } });
      c.addEventListener('focus', () => { hover = p.id; showTip(pts.find((q) => q.id === p.id)); paint(); });
      c.addEventListener('blur', () => { hover = null; tip.style.display = 'none'; paint(); });
      gDots.append(c);
      nodes.set(p.id, c);
    }
  }

  function paint() {
    if (!dims || !dom) return;
    const ink = css('--ink'), brick = css('--brick'), panel = css('--panel');
    gLabels.innerHTML = '';
    // draw big bubbles first so small ones stay clickable; reorder the DOM only when the order changes,
    // since moving a node drops keyboard focus
    const order = [...pts].sort((a, b) => (b.v || 0) - (a.v || 0));
    const key = order.map((p) => p.id).join() + '|' + sel;
    for (const p of order) {
      const n = nodes.get(p.id), c = cur.get(p.id);
      // only the selected bubble (or the first) is a tab stop; the rest are reached by pointer
      n.setAttribute('tabindex', p.id === (sel || order[0]?.id) ? 0 : -1);
      if (p.x == null || p.y == null || !c) { n.setAttribute('display', 'none'); continue; }
      n.removeAttribute('display');
      const on = p.id === sel, hv = p.id === hover;
      n.setAttribute('cx', sx(c.x)); n.setAttribute('cy', sy(c.y)); n.setAttribute('r', c.r);
      n.setAttribute('fill', p.color);
      n.setAttribute('fill-opacity', on || hv ? 0.95 : sel && opts.dimOthers !== false ? (p.faint ? 0.18 : 0.35) : (p.faint ? 0.35 : 0.72));
      n.setAttribute('stroke', on ? brick : hv ? ink : panel);
      n.setAttribute('stroke-width', on ? 3 : hv ? 2 : 0.8);
    }
    if (key !== orderKey) {
      orderKey = key;
      for (const p of order) gDots.append(nodes.get(p.id));
      if (sel && nodes.has(sel)) gDots.append(nodes.get(sel));
    }
    // labels: the selected bubble, the hovered one, and any the caller marks
    const want = pts.filter((p) => p.x != null && p.y != null && cur.has(p.id) && (p.id === sel || p.id === hover || p.showLabel));
    const placed = [];
    for (const p of want.sort((a, b) => (a.id === sel ? -1 : b.id === sel ? 1 : 0))) {
      const c = cur.get(p.id);
      let x = sx(c.x) + c.r + 4, y = sy(c.y) + 4, anchor = 'start';
      if (x + (p.short || p.label).length * (dims.narrow ? 6 : 6.8) > dims.W - 4) { x = sx(c.x) - c.r - 4; anchor = 'end'; }
      if (placed.some((q) => Math.abs(q - y) < 13) && p.id !== sel) continue;
      placed.push(y);
      const t = el('text', { x, y, 'text-anchor': anchor, 'font-size': dims.narrow ? 11 : 12.5, 'font-weight': p.id === sel ? 700 : 500, fill: ink, 'paint-order': 'stroke', stroke: css('--page'), 'stroke-width': 3, 'pointer-events': 'none' });
      t.textContent = p.short || p.label;
      gLabels.append(t);
    }
    gTrail.innerHTML = '';
    if (trail.length > 1) {
      const d = trail.filter((q) => q[0] != null && q[1] != null).map((q, i) => `${i ? 'L' : 'M'}${sx(q[0]).toFixed(1)},${sy(q[1]).toFixed(1)}`).join('');
      gTrail.append(el('path', { d, fill: 'none', stroke: brick, 'stroke-width': 1.6, 'stroke-opacity': 0.55, 'stroke-linejoin': 'round' }));
      for (const q of trail) if (q[0] != null && q[1] != null) gTrail.append(el('circle', { cx: sx(q[0]), cy: sy(q[1]), r: 2.2, fill: brick, 'fill-opacity': 0.5 }));
    }
  }

  function step() {
    raf = 0;
    let moving = false;
    const k = opts.ease || 0.22;
    for (let i = 0; i < 4; i++) { const d = domT[i] - dom[i]; if (Math.abs(d) > 1e-4 * (Math.abs(domT[1] - domT[0]) + 1)) { dom[i] += d * k; moving = true; } else dom[i] = domT[i]; }
    for (const p of pts) {
      if (p.x == null || p.y == null) continue;
      const c = cur.get(p.id), r = radius(p), ty = yv(p.y);
      if (!c) { cur.set(p.id, { x: p.x, y: p.y, r }); continue; }
      const cy = yv(c.y);
      const dx = p.x - c.x, dy = ty - cy, dr = r - c.r;
      if (Math.abs(dx) + Math.abs(dy) + Math.abs(dr) > 1e-3) {
        c.x += dx * k; c.r += dr * k;
        const ny = cy + dy * k; c.y = logY ? 10 ** ny : ny;
        moving = true;
      } else { c.x = p.x; c.y = p.y; c.r = r; }
    }
    drawAxes();
    paint();
    if (moving) raf = requestAnimationFrame(step);
  }
  const kick = () => { if (!raf) raf = requestAnimationFrame(step); };

  const ro = new ResizeObserver(() => { layout(); if (dom) { drawAxes(); for (const p of pts) { const c = cur.get(p.id); if (c) c.r = radius(p); } paint(); } });
  ro.observe(box);
  layout();

  return {
    update(state) {
      pts = state.points;
      sel = state.selected ?? null;
      trail = state.trail || [];
      fixed = state.domain || null;
      gBig.textContent = state.big || '';
      ensureNodes();
      domT = targetDomain();
      if (!dom || state.jump) {
        dom = [...domT];
        for (const p of pts) if (p.x != null && p.y != null) cur.set(p.id, { x: p.x, y: p.y, r: radius(p) });
      }
      kick();
    },
    destroy() { ro.disconnect(); cancelAnimationFrame(raf); },
  };
}
