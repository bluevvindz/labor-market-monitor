// A tweened, clickable bubble chart in plain SVG, shared by the homepage hiring map and the AI page.
// chart.update({ points, selected, big, trail, trailStart, domain }) moves every bubble smoothly to its new place.
//   point: { id, x, y, v (size value), color, label, tip (html), faint }
// opts.xEnds: ['← left meaning', 'right meaning →'] under the x axis; opts.xZero / yZero name the 0 tick.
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
  let orderKey = '', pts = [], sel = null, hover = null, trail = [], trailStart = '', fixed = null, raf = 0, dims = null;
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

  function pos(c) {
    const x = sx(c.x), y = sy(c.y), m = 2;
    const cx = Math.max(dims.L + m, Math.min(dims.W - dims.R - m, x)), cy = Math.max(dims.T + m, Math.min(dims.H - dims.B - m, y));
    return [cx, cy, cx !== x || cy !== y];
  }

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
      const t = el('text', { x, y: H - B + 16, 'text-anchor': 'middle', 'font-size': 11.5, fill: mute }); t.textContent = v === 0 && opts.xZero ? opts.xZero : xF(v); gAxes.append(t);
    }
    for (const v of ytRaw) {
      const tv = logY ? Math.log10(v) : v;
      if (tv < dom[2] || tv > dom[3]) continue;
      const y = H - B - ((tv - dom[2]) / (dom[3] - dom[2])) * (H - T - B);
      gAxes.append(el('line', { x1: L, x2: W - R, y1: y, y2: y, stroke: v === 0 && !logY && !opts.noZero ? mute : rule, 'stroke-width': v === 0 && !logY && !opts.noZero ? 1.2 : 1, 'stroke-dasharray': v === 0 && !logY && !opts.noZero ? '' : '2 4' }));
      const t = el('text', { x: L - 6, y: y + 4, 'text-anchor': 'end', 'font-size': 11.5, fill: mute }); t.textContent = v === 0 && opts.yZero ? opts.yZero : yF(v); gAxes.append(t);
    }
    // x axis: plain-language ends ('← Losing jobs', 'Adding jobs →') with the title between them
    const ink = css('--ink');
    if (opts.xEnds) {
      const a = el('text', { x: L, y: H - 6, 'text-anchor': 'start', 'font-size': 12.5, fill: ink, 'font-weight': 600 }); a.textContent = opts.xEnds[0]; gAxes.append(a);
      const b = el('text', { x: W - R, y: H - 6, 'text-anchor': 'end', 'font-size': 12.5, fill: ink, 'font-weight': 600 }); b.textContent = opts.xEnds[1]; gAxes.append(b);
    }
    if (!narrow || !opts.xEnds) { const xl = el('text', { x: (L + W - R) / 2, y: H - 6, 'text-anchor': 'middle', 'font-size': 12.5, fill: opts.xEnds ? mute : ink, 'font-weight': opts.xEnds ? 400 : 600 }); xl.textContent = opts.xLabel || ''; gAxes.append(xl); }
    // phones: the y label sits above the plot, where it cannot collide with the tick labels
    const yl = narrow ? el('text', { x: 4, y: 12, 'text-anchor': 'start', 'font-size': 12, fill: ink, 'font-weight': 600 })
      : el('text', { x: 12, y: T + (H - T - B) / 2, 'text-anchor': 'middle', 'font-size': 12.5, fill: ink, 'font-weight': 600, transform: `rotate(-90 12 ${T + (H - T - B) / 2})` });
    yl.textContent = narrow ? (opts.yLabelShort || `↑ ${opts.yLabel || ''}`) : (opts.yLabel || ''); gAxes.append(yl);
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
      // while the axes catch up with a fast move, a bubble is held at the plot's edge, never lost
      const [px, py] = pos(c);
      n.setAttribute('cx', px); n.setAttribute('cy', py); n.setAttribute('r', c.r);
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
    // labels: the selected and hovered bubbles first, then the rest by size. Each label tries inside
    // its bubble (when it fits), then right, left, above and below, and is skipped when every spot
    // would cover another label or run off the chart.
    const want = pts.filter((p) => p.x != null && p.y != null && cur.has(p.id) && (p.id === sel || p.id === hover || p.showLabel));
    const rank = (p) => (p.id === sel ? 0 : p.id === hover ? 1 : 2);
    want.sort((a, b) => rank(a) - rank(b) || (b.v || 0) - (a.v || 0));
    const fs = dims.narrow ? 11 : 12.5, cw = fs * 0.55, placed = [];
    // the trail's dated start point is placed first, so bubble names keep clear of it
    const trS = trail.filter((q) => q[0] != null && q[1] != null)[0];
    let trailLab = null;
    if (trS && trail.length > 1 && trailStart) {
      const x0 = Math.max(dims.L, Math.min(dims.W - dims.R, sx(trS[0]))), y0 = Math.max(dims.T, Math.min(dims.H - dims.B, sy(trS[1])));
      const w = trailStart.length * 6.6, right = x0 < (dims.L + dims.W) / 2;
      trailLab = { x: x0 + (right ? 7 : -7), y: y0 - 7, a: right ? 'start' : 'end' };
      placed.push(right ? [x0 + 6, y0 - 19, x0 + 8 + w, y0 - 4] : [x0 - 8 - w, y0 - 19, x0 - 6, y0 - 4]);
    }
    const hit = (r) => placed.some((q) => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1]);
    const inside = (r) => r[0] >= dims.L && r[2] <= dims.W - 2 && r[1] >= dims.T - 2 && r[3] <= dims.H - dims.B;
    for (const p of want) {
      const c = cur.get(p.id), [cx, cy] = pos(c), txt = p.short || p.label, w = txt.length * cw, h = fs + 2;
      const spots = [];
      if (c.r * 2 > w + 6 && c.r > h) spots.push([cx - w / 2, cy - h / 2, 'middle']);
      spots.push([cx + c.r + 4, cy - h / 2, 'start'], [cx - c.r - 4 - w, cy - h / 2, 'end'], [cx - w / 2, cy - c.r - 3 - h, 'middle'], [cx - w / 2, cy + c.r + 3, 'middle']);
      let ok = null;
      for (const [x, y, a] of spots) { const r = [x - 1, y, x + w + 1, y + h]; if (inside(r) && (!hit(r) || p.id === sel)) { ok = [x, y, a, r]; break; } }
      if (!ok) continue;
      placed.push(ok[3]);
      const tx = ok[2] === 'start' ? ok[0] : ok[2] === 'end' ? ok[0] + w : ok[0] + w / 2;
      const t = el('text', { x: tx, y: ok[1] + h - 3.5, 'text-anchor': ok[2], 'font-size': fs, 'font-weight': p.id === sel ? 700 : 500, fill: ink, 'paint-order': 'stroke', stroke: css('--page'), 'stroke-width': 3, 'pointer-events': 'none' });
      t.textContent = txt;
      gLabels.append(t);
    }
    // trail: the selected bubble's path over the recent past, from a dated start point to the bubble
    gTrail.innerHTML = '';
    const tr = trail.filter((q) => q[0] != null && q[1] != null);
    if (tr.length > 1) {
      const d = tr.map((q, i) => `${i ? 'L' : 'M'}${sx(q[0]).toFixed(1)},${sy(q[1]).toFixed(1)}`).join('');
      gTrail.append(el('path', { d, fill: 'none', stroke: ink, 'stroke-width': 1.5, 'stroke-opacity': 0.45, 'stroke-dasharray': '4 3', 'stroke-linejoin': 'round' }));
      for (const q of tr.slice(1, -1)) gTrail.append(el('circle', { cx: sx(q[0]), cy: sy(q[1]), r: 1.8, fill: ink, 'fill-opacity': 0.4 }));
      const [x0, y0] = [sx(tr[0][0]), sy(tr[0][1])];
      gTrail.append(el('circle', { cx: x0, cy: y0, r: 4, fill: css('--panel'), stroke: ink, 'stroke-width': 1.5 }));
      if (trailLab) {
        const t = el('text', { x: trailLab.x, y: trailLab.y, 'text-anchor': trailLab.a, 'font-size': 11.5, 'font-weight': 600, fill: ink, 'paint-order': 'stroke', stroke: css('--page'), 'stroke-width': 3, 'pointer-events': 'none' });
        t.textContent = trailStart; gTrail.append(t);
      }
    }
  }

  function step() {
    raf = 0;
    let moving = false;
    const k = opts.ease || 0.22;
    // the axes widen at once when data moves outward (so no bubble leaves the plot) and narrow gently
    if (domT[0] < dom[0]) dom[0] = domT[0]; if (domT[1] > dom[1]) dom[1] = domT[1];
    if (domT[2] < dom[2]) dom[2] = domT[2]; if (domT[3] > dom[3]) dom[3] = domT[3];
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
      trailStart = state.trailStart || '';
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
