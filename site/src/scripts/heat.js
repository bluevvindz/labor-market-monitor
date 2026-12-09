// Canvas heat map: one row per series, one column per month. Hover shows the cell, click picks a row
// (opts.onPick(id, monthIndex)). Era bands are labelled along the top; months outside st.win are dimmed.
import { placeEraLabels, eraKey } from './eras.js';
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const mname = (m) => `${MONTHS[+m.slice(5, 7) - 1]} ${m.slice(0, 4)}`;

export function heatmap(box, opts) {
  box.innerHTML = '';
  box.classList.add('heat');
  const cv = document.createElement('canvas');
  const tip = document.createElement('div');
  tip.className = 'tip';
  box.append(cv, tip);
  let st = { rows: [], months: [], i0: 0, i1: 0, selected: null, eras: [], win: null };
  let geo = null, hover = null, hoverEra = null;

  function draw() {
    const W = box.clientWidth;
    if (!W) return;
    const narrow = W < 560;
    const font = getComputedStyle(document.body).fontFamily, fs = narrow ? 10.5 : 12.5;
    const g = cv.getContext('2d');
    // the label column fits the longest short row name (bold, for the selected row), up to a cap, so
    // the grid keeps most of the width; the tooltip gives the full name
    g.font = `700 ${fs}px ${font}`;
    const need = Math.max(60, ...st.rows.map((r) => g.measureText(r.short || r.label).width)) + 10;
    const labelW = Math.round(Math.min(need, narrow ? Math.max(132, W * 0.38) : 220)), top = 57, bottom = 24;
    const rowH = Math.max(narrow ? 13 : 15, Math.min(24, Math.floor(560 / Math.max(1, st.rows.length))));
    const H = top + rowH * st.rows.length + bottom;
    const dpr = window.devicePixelRatio || 1;
    cv.width = W * dpr; cv.height = H * dpr; cv.style.width = `${W}px`; cv.style.height = `${H}px`;
    box.style.height = `${H}px`;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, W, H);
    const n = st.i1 - st.i0 + 1, cw = (W - labelW - 4) / n;
    geo = { labelW, top, rowH, cw, n, W, H };
    const ink = css('--ink'), mute = css('--mute');
    const xOf = (i) => labelW + (i - st.i0) * cw, gridH = rowH * st.rows.length;
    // era strip along the top: each era its own segment (regimes alternate tones, recessions darker),
    // names centred above on two text rows; hover the strip for an era's dates
    const barY = 41, barH = 10;
    g.font = `600 11px ${font}`; g.fillStyle = mute; g.fillText('Eras', 0, barY + 9);
    const segs = [];
    let alt = 0;
    for (const e of st.eras) {
      const a = st.months.indexOf(e.start), b = e.end ? st.months.indexOf(e.end) : st.i1;
      if (a < 0 || b < st.i0 || a > st.i1) continue;
      segs.push({ ...e, x0: xOf(Math.max(a, st.i0)), x1: xOf(Math.min(b, st.i1) + 1), alt: e.kind === 'recession' ? 0 : alt++ % 2 });
    }
    for (const sg of segs.filter((q) => q.kind !== 'recession')) { g.fillStyle = sg.alt ? 'rgba(127,127,127,.34)' : 'rgba(127,127,127,.16)'; g.fillRect(sg.x0 + 1, barY, sg.x1 - sg.x0 - 2, barH); }
    for (const sg of segs.filter((q) => q.kind === 'recession')) { g.fillStyle = ink; g.globalAlpha = 0.75; g.fillRect(sg.x0, barY - 2, Math.max(2, sg.x1 - sg.x0), barH + 4); g.globalAlpha = 1; }
    g.font = `500 11px ${font}`;
    const placed = placeEraLabels(segs, (t) => g.measureText(t).width + 4, [labelW, W - 4], 3);
    eraKey(box, placed);
    for (const L of placed.filter((o) => o.marker)) { g.font = `700 9px ${font}`; g.fillStyle = ink; g.textAlign = 'center'; g.fillText(L.text, L.x, barY + barH - 1.5); g.textAlign = 'start'; }
    for (const L of placed.filter((o) => !o.marker)) {
      const y = 36 - 12 * L.row, cx = Math.max(L.seg.x0, Math.min(L.seg.x1, L.x));
      g.font = `${L.seg.kind === 'recession' || L.seg.id === 'pandemic' ? 700 : 500} 11px ${font}`;
      g.fillStyle = ink; g.textAlign = 'center'; g.fillText(L.text, L.x, y); g.textAlign = 'start';
      // leader line from an upper-row name down to its band, unless a lower name is in the way
      if (!L.row || !placed.some((o) => !o.marker && o.row < L.row && Math.abs(o.x - cx) < o.w / 2 + 3)) { g.fillStyle = mute; g.fillRect(Math.round(cx), y + 3, 1, barY - y - 3); }
    }
    // name boxes, so a click on a name goes to that name's era even where the name overhangs a neighbour
    geo.segs = segs; geo.barY = barY; geo.barH = barH; geo.names = placed.filter((o) => !o.marker).map((L) => ({ seg: L.seg, x0: L.x - L.w / 2, x1: L.x + L.w / 2, y0: 36 - 12 * L.row - 11, y1: 36 - 12 * L.row + 3 }));
    // cells
    st.rows.forEach((r, ri) => {
      const y = top + ri * rowH;
      for (let i = st.i0; i <= st.i1; i++) {
        const v = r.values[i];
        g.fillStyle = v == null ? 'rgba(127,127,127,.08)' : opts.color(v);
        g.fillRect(xOf(i), y, Math.ceil(cw), rowH - 1);
      }
      g.fillStyle = r.id === st.selected ? ink : css('--ink');
      g.globalAlpha = r.id === st.selected || !st.selected ? 1 : 0.8;
      g.font = `${r.id === st.selected ? 700 : 400} ${fs}px ${font}`;
      let label = r.short || r.label;
      while (g.measureText(label).width > labelW - 8 && label.length > 4) label = `${label.slice(0, -2)}…`;
      g.fillText(label, 0, y + rowH * 0.72);
      g.globalAlpha = 1;
    });
    // year lines through the grid: a thin gap at every January, a darker line every 5 years
    const yrs = (st.i1 - st.i0) / 12, every = yrs <= (narrow ? 5 : 12) ? 1 : narrow ? (yrs <= 12 ? 2 : 10) : 5;
    for (let i = st.i0; i <= st.i1; i++) {
      const m = st.months[i];
      // zoomed in far enough, quarters get a small tick and name
      if (!m.endsWith('-01') && cw >= 9 && /-(04|07|10)$/.test(m)) {
        const x = Math.round(xOf(i));
        g.fillStyle = mute; g.fillRect(x, top + gridH, 1, 3);
        if (cw >= 14) { g.font = `11px ${font}`; g.textAlign = 'center'; g.fillText(MONTHS[+m.slice(5, 7) - 1], x, H - 5); g.textAlign = 'start'; }
        continue;
      }
      if (!m.endsWith('-01')) continue;
      const x = Math.round(xOf(i)), yr = +m.slice(0, 4), major = yr % every === 0;
      if (cw * 12 > 14 || major) {
        g.fillStyle = major ? ink : css('--panel') || '#fff';
        g.globalAlpha = major ? 0.3 : 0.7;
        g.fillRect(x - (major ? 0.75 : 0.5), top, major ? 1.5 : 1, gridH);
        g.globalAlpha = 1;
      }
      g.fillStyle = mute; g.fillRect(x, top + gridH, 1, major ? 6 : 3);
      if (major) { g.fillStyle = ink; g.font = `600 12px ${font}`; g.textAlign = 'center'; g.fillText(String(yr), Math.min(Math.max(x, labelW + 14), W - 18), H - 5); g.textAlign = 'start'; }
    }
    // thin dark lines down the grid at each era's start and end (cells are never shaded over)
    const xs = [...new Set(segs.flatMap((q) => [Math.round(q.x0), Math.round(q.x1)]))].filter((x) => x > labelW + 1 && x < W - 5);
    g.fillStyle = ink; g.globalAlpha = 0.85;
    for (const x of xs) g.fillRect(x - 0.5, barY + barH, 1, top - barY - barH + gridH);
    g.globalAlpha = 1;
    // hovering an era's name or bar lights up its months
    const he = hoverEra && segs.find((q) => q.id === hoverEra.id);
    if (he) {
      g.fillStyle = css('--panel') || '#fff'; g.globalAlpha = 0.6;
      if (he.x0 > labelW) g.fillRect(labelW, top, he.x0 - labelW, gridH);
      if (he.x1 < W - 4) g.fillRect(he.x1, top, W - 4 - he.x1, gridH);
      g.globalAlpha = 1; g.strokeStyle = ink; g.lineWidth = 2; g.strokeRect(he.x0, top - 1, he.x1 - he.x0, gridH + 2);
    }
    // dim the months outside the window the rest of the page is showing
    if (st.win) {
      const a = st.months.indexOf(st.win[0]), b = st.months.indexOf(st.win[1]);
      if (a >= 0 && b >= a) {
        g.fillStyle = css('--panel') || '#fff';
        g.globalAlpha = 0.55;
        const xa = labelW + (Math.max(a, st.i0) - st.i0) * cw, xb = labelW + (Math.min(b, st.i1) - st.i0 + 1) * cw;
        if (xa > labelW) g.fillRect(labelW, top, xa - labelW, rowH * st.rows.length);
        if (xb < W - 4) g.fillRect(xb, top, W - 4 - xb, rowH * st.rows.length);
        g.globalAlpha = 1;
      }
    }
    st.rows.forEach((r, ri) => { if (r.id === st.selected) { g.strokeStyle = ink; g.lineWidth = 2; g.strokeRect(labelW - 1, top + ri * rowH - 0.5, W - labelW - 3, rowH); } });
    if (hover) {
      const x = labelW + (hover.i - st.i0) * cw, y = top + hover.ri * rowH;
      g.strokeStyle = ink; g.lineWidth = 1.5; g.strokeRect(x - 0.5, y - 0.5, Math.max(cw, 2) + 1, rowH);
    }
  }

  function at(ev) {
    if (!geo) return null;
    const b = cv.getBoundingClientRect(), x = ev.clientX - b.left, y = ev.clientY - b.top;
    const ri = Math.floor((y - geo.top) / geo.rowH);
    if (ri < 0 || ri >= st.rows.length) return null;
    const i = x < geo.labelW ? null : st.i0 + Math.floor((x - geo.labelW) / geo.cw);
    return { ri, i: i == null ? null : Math.min(st.i1, Math.max(st.i0, i)), x, y };
  }
  // on touch screens the first tap on a row shows its tooltip, a second tap on the same row opens it
  let touch = false, tapped = null;
  cv.addEventListener('pointerdown', (ev) => { touch = ev.pointerType === 'touch'; });
  cv.addEventListener('mousemove', (ev) => show(ev));
  const ym = (m) => `${MONTHS[+m.slice(5, 7) - 1]} ${m.slice(0, 4)}`;
  function eraAt(ev) {
    if (!geo?.segs) return null;
    const b = cv.getBoundingClientRect(), x = ev.clientX - b.left, y = ev.clientY - b.top;
    if (y > geo.top - 2) return null;
    const nm = (geo.names || []).find((q) => x >= q.x0 && x <= q.x1 && y >= q.y0 && y <= q.y1);
    if (nm) return { hits: [geo.segs.find((q) => q.id === nm.seg.id) || nm.seg], x, y };
    const strict = geo.segs.filter((q) => x >= q.x0 && x < q.x1), hits = strict.length ? strict : geo.segs.filter((q) => x >= q.x0 - 3 && x <= q.x1 + 3).slice(0, 1);
    return hits.length ? { hits, x, y } : null;
  }
  function show(ev) {
    const e = eraAt(ev);
    if (e) {
      hover = null;
      hoverEra = [...e.hits].sort((a, b) => (a.x1 - a.x0) - (b.x1 - b.x0))[0];
      tip.innerHTML = [hoverEra].map((q) => `<b>${q.label}</b><br>${ym(q.start)} to ${q.end ? ym(q.end) : 'now'}`).join('<br>');
      tip.style.display = 'block';
      tip.style.left = `${Math.min(e.x + 14, box.clientWidth - tip.offsetWidth - 4)}px`;
      tip.style.top = `${e.y + 14}px`;
      draw();
      return;
    }
    hoverEra = null;
    const p = at(ev);
    if (!p || p.i == null) { hover = null; tip.style.display = 'none'; draw(); return; }
    hover = p;
    const r = st.rows[p.ri], v = r.values[p.i];
    tip.innerHTML = `<b>${r.label}</b><br>${mname(st.months[p.i])}: ${v == null ? 'no data' : opts.fmt(v)}`;
    tip.style.display = 'block';
    tip.style.left = `${Math.min(p.x + 14, box.clientWidth - tip.offsetWidth - 4)}px`;
    tip.style.top = `${p.y + 14}px`;
    draw();
  }
  const hide = () => { hover = null; hoverEra = null; tip.style.display = 'none'; draw(); };
  // touch browsers fire mouseleave right after a tap, which would hide the tooltip the tap just opened
  cv.addEventListener('mouseleave', () => { if (!touch) hide(); });
  document.addEventListener('pointerdown', (ev) => { if (touch && ev.target !== cv && hover) { tapped = null; hide(); } });
  cv.addEventListener('click', (ev) => {
    // an era's name or band zooms the map to that era (opts.onEra); without it, the tap shows its dates
    if (eraAt(ev)) {
      show(ev);
      if (opts.onEra && hoverEra) { const id = hoverEra.id; hoverEra = null; hover = null; tip.style.display = 'none'; opts.onEra(id); }
      return;
    }
    const p = at(ev);
    if (!p) return;
    if (touch && tapped !== p.ri) { tapped = p.ri; show(ev); return; }
    tapped = null;
    opts.onPick?.(st.rows[p.ri].id, p.i);
  });
  cv.style.cursor = 'pointer';

  const ro = new ResizeObserver(draw);
  ro.observe(box);
  return {
    update(next) { st = { ...st, ...next }; draw(); },
    setOpts(o) { Object.assign(opts, o); },
    destroy() { ro.disconnect(); },
  };
}
