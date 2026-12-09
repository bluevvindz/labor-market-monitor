// Shared layout for era strips (line charts and the heat map). Every era gets its own bounded
// segment: regimes alternate between two tones with a small gap, recessions are darker. Each name is
// centred over its own span, on the lower text row if it fits, else the upper one, else a shorter
// name; one that still cannot fit is left to the hover tooltip.
//   segs: [{ x0, x1, label, kind }]   measure: (text) => width in px   bounds: [left, right]
// Returns [{ seg, text, x (centre), row: 0 lower | 1 upper }].
export const shortEra = (e) => {
  if (e.kind === 'recession') { const m = e.label.match(/^(\d{4})(?:-(\d{2}))? recession$/); return m ? [e.label, `${m[2] ? +m[1] + 1 : m[1]} recession`, m[2] ? String(+m[1] + 1) : m[1]] : [e.label]; }
  const S = { 'Pre-pandemic': ['Pre-pandemic', 'Pre-covid'], Pandemic: ['Pandemic', 'Covid'], 'Hot market': ['Hot market', 'Hot'], 'Rate hikes': ['Rate hikes', 'Hikes'], 'Since Aug 2023': ['Since Aug 2023', 'Since 2023'] };
  return S[e.label] || [e.label];
};

export function placeEraLabels(segs, measure, bounds, rows = 2) {
  const taken = Array.from({ length: rows }, () => []);
  const out = [];
  // recessions first (short, important), then eras from widest to narrowest
  const order = [...segs].sort((a, b) => (a.kind === 'recession' ? 0 : 1) - (b.kind === 'recession' ? 0 : 1) || (b.x1 - b.x0) - (a.x1 - a.x0));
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
  }
  return out;
}
