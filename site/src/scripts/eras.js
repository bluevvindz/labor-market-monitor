// Shared layout for era strips (line charts and the heat map). Every era gets its own bounded
// segment: regimes alternate between two tones with a small gap, recessions are darker. Each name is
// centred over its own span, on the lower text row if it fits, else the upper one, else a shorter
// name for a recession ("2007-09 rec."). A name that still cannot fit is never dropped or cut: its band
// gets a number and the name goes in a one-line key under the chart (eraKey).
//   segs: [{ x0, x1, label, kind }]   measure: (text) => width in px   bounds: [left, right]
// Returns [{ seg, text, x (centre), row: 0 lower | 1 upper }].
export const shortEra = (e) => {
  if (e.kind === 'recession') { const m = e.label.match(/^(\d{4})(?:-(\d{2}))? recession$/); return m ? [e.label, `${m[1]}${m[2] ? `-${m[2]}` : ''} rec.`] : [e.label]; }
  const S = { 'Pre-pandemic': ['Pre-pandemic'], Pandemic: ['Pandemic'], 'Hot market': ['Hot market'], 'Rate hikes': ['Rate hikes'] };
  return S[e.label] || [e.label];
};

export function placeEraLabels(segs, measure, bounds, rows = 2) {
  const taken = Array.from({ length: rows }, () => []);
  const out = [], missed = [];
  // the 2020 recession (Feb to Apr 2020) sits inside the start of the Pandemic era: it keeps its dark
  // band and its hover tooltip, and the name over those months is "Pandemic"
  const named = segs.filter((s) => s.id !== 'covid_recession');
  // left to right, each name on the lowest free row, so neighbours stagger instead of dropping out
  const order = [...named].sort((a, b) => (a.x0 + a.x1) - (b.x0 + b.x1));
  for (const s of order) {
    let done = false;
    const names = shortEra(s);
    for (const [k, text] of names.entries()) {
      const w = measure(text);
      // a name much wider than its span gives way to a shorter one (the last one is always tried)
      if (k < names.length - 1 && w > (s.x1 - s.x0) + 36) continue;
      const c = Math.max(bounds[0] + w / 2, Math.min(bounds[1] - w / 2, (s.x0 + s.x1) / 2));
      for (let r = 0; r < rows && !done; r++) {
        if (taken[r].some(([p, q]) => c - w / 2 < q + 5 && c + w / 2 > p - 5)) continue;
        taken[r].push([c - w / 2, c + w / 2]);
        out.push({ seg: s, text, x: c, w, row: r });
        done = true;
      }
      if (done) break;
    }
    if (!done) missed.push(s);
  }
  // names with no room: a number over the band, spelled out in the key under the chart
  out.key = [];
  let prev = null;
  missed.forEach((s, i) => {
    const text = String(i + 1), w = measure(text), x = (s.x0 + s.x1) / 2;
    out.key.push(`${text} ${s.label}`);
    // drawn inside the band itself (row -1), so it never collides with the names above; numbers on bands
    // too thin to keep apart join into one ("1-2") centred across both
    if (prev && x - w / 2 < prev.x + prev.w / 2 + 4) { prev.text = `${prev.text.split('-')[0]}-${text}`; prev.x = (prev.x0 + x) / 2; prev.w = measure(prev.text); return; }
    prev = { seg: s, text, x, x0: x, w, row: -1, marker: true };
    out.push(prev);
  });
  return out;
}

// the key line under a chart for era names that had no room above it; removed when every name fits
export function eraKey(box, placed) {
  let el = box.nextElementSibling?.classList.contains('era-key') ? box.nextElementSibling : null;
  if (!placed.key?.length) { el?.remove(); return; }
  if (!el) { el = document.createElement('p'); el.className = 'era-key'; box.after(el); }
  el.textContent = `Eras: ${placed.key.join(' · ')}`;
}
