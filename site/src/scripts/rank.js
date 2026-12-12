// Side-panel rankings on the state map (audit 09, Dec 2026). A state is listed under "furthest above"
// only if its gap is above +eps, and under "furthest below" only if below -eps: the same threshold
// the headline count and the color key use, so the panel can never call a state above the baseline
// "below" it. Ties keep the states' input order (alphabetical); missing values are skipped.
export function rankSides(pairs, eps, n = 3) {
  const ok = pairs.filter(([, v]) => v != null && Number.isFinite(v));
  const hi = ok.filter(([, v]) => v > eps).sort((a, b) => b[1] - a[1]).slice(0, n);
  const lo = ok.filter(([, v]) => v < -eps).sort((a, b) => a[1] - b[1]).slice(0, n);
  return { hi, lo };
}
