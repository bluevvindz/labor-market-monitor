// Canvas heat map: one row per series, one column per month. Hover shows the cell, click picks a row
// (opts.onPick(id, monthIndex)). Era bands are labelled along the top; months outside st.win are dimmed.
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
  let geo = null, hover = null;

  function draw() {
    const W = box.clientWidth;
    if (!W) return;
    const narrow = W < 560;
    const labelW = narrow ? 118 : 210, top = 22, bottom = 22;
    const rowH = Math.max(narrow ? 13 : 15, Math.min(24, Math.floor(560 / Math.max(1, st.rows.length))));
    const H = top + rowH * st.rows.length + bottom;
    const dpr = window.devicePixelRatio || 1;
    cv.width = W * dpr; cv.height = H * dpr; cv.style.width = `${W}px`; cv.style.height = `${H}px`;
    box.style.height = `${H}px`;
    const g = cv.getContext('2d');
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, W, H);
    const n = st.i1 - st.i0 + 1, cw = (W - labelW - 4) / n;
    geo = { labelW, top, rowH, cw, n, W, H };
    const ink = css('--ink'), mute = css('--mute'), font = getComputedStyle(document.body).fontFamily;
    // era bands along the top
    g.font = `11px ${font}`;
    for (const e of st.eras) {
      const a = st.months.indexOf(e.start), b = e.end ? st.months.indexOf(e.end) : st.i1;
      if (a < 0 || b < st.i0 || a > st.i1) continue;
      const x0 = labelW + (Math.max(a, st.i0) - st.i0) * cw, x1 = labelW + (Math.min(b, st.i1) - st.i0 + 1) * cw;
      g.fillStyle = e.kind === 'recession' ? 'rgba(127,127,127,.28)' : 'rgba(127,127,127,.12)';
      g.fillRect(x0, 4, x1 - x0, 12);
      // narrow bands get the short label ('2007-09' for '2007-09 recession') or none
      const lab = [e.label, e.label.replace(/ recession$/, '')].find((t) => x1 - x0 > g.measureText(t).width + 6);
      if (lab) { g.fillStyle = ink; g.fillText(lab, x0 + 3, 14); }
    }
    // cells
    st.rows.forEach((r, ri) => {
      const y = top + ri * rowH;
      for (let i = st.i0; i <= st.i1; i++) {
        const v = r.values[i];
        g.fillStyle = v == null ? 'rgba(127,127,127,.08)' : opts.color(v);
        g.fillRect(labelW + (i - st.i0) * cw, y, Math.ceil(cw), rowH - 1);
      }
      g.fillStyle = r.id === st.selected ? ink : mute;
      g.font = `${r.id === st.selected ? 700 : 400} ${narrow ? 11 : 12.5}px ${font}`;
      let label = r.label;
      while (g.measureText(label).width > labelW - 8 && label.length > 4) label = `${label.slice(0, -2)}…`;
      g.fillText(label, 0, y + rowH * 0.72);
      if (r.id === st.selected) { g.strokeStyle = ink; g.lineWidth = 2; g.strokeRect(labelW - 1, y - 0.5, W - labelW - 3, rowH); }
    });
    // year ticks along the bottom
    g.fillStyle = mute; g.font = `11px ${font}`;
    const every = narrow ? 10 : 5;
    for (let i = st.i0; i <= st.i1; i++) {
      const m = st.months[i];
      if (m.endsWith('-01') && +m.slice(0, 4) % every === 0) {
        const x = labelW + (i - st.i0) * cw;
        g.fillRect(x, H - bottom, 1, 4);
        g.fillText(m.slice(0, 4), x + 2, H - 6);
      }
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
  function show(ev) {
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
  const hide = () => { hover = null; tip.style.display = 'none'; draw(); };
  // touch browsers fire mouseleave right after a tap, which would hide the tooltip the tap just opened
  cv.addEventListener('mouseleave', () => { if (!touch) hide(); });
  document.addEventListener('pointerdown', (ev) => { if (touch && ev.target !== cv && hover) { tapped = null; hide(); } });
  cv.addEventListener('click', (ev) => {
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
