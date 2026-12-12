// Sahm-rule reading, the same convention as Claudia Sahm's published series (FRED SAHMCURRENT, audit 07,
// Dec 2026): for each calendar month, the mean of the unemployment rates published in that month and the
// two before it, minus the lowest such mean over the previous 12 calendar months. A month with no
// survey (October 2025, federal shutdown) is simply left out of every window that spans it, so windows
// stay on the calendar instead of stretching back over extra months. Matches FRED's revised series to
// the rounding (October 2025 0.25, April 2026 0.13, November 2026 -0.03).
const add = (m, k) => { const [y, mo] = m.split('-').map(Number); const t = y * 12 + mo - 1 + k; return `${Math.floor(t / 12)}-${String((t % 12) + 1).padStart(2, '0')}`; };

// ur: Map('YYYY-MM' -> rate). Returns Map('YYYY-MM' -> reading) for months whose own 3-month window has
// at least 2 published months and whose previous 12 windows all exist.
export function sahm(ur) {
  const avg3 = (m) => { const v = [0, -1, -2].map((k) => ur.get(add(m, k))).filter((x) => x != null); return v.length >= 2 ? v.reduce((a, b) => a + b, 0) / v.length : null; };
  const months = [...ur.keys()].sort();
  if (!months.length) return new Map();
  const out = new Map();
  for (let m = months[0]; m <= months.at(-1); m = add(m, 1)) {
    const cur = avg3(m);
    if (cur == null) continue;
    const prior = Array.from({ length: 12 }, (_, i) => avg3(add(m, -(i + 1))));
    if (prior.some((x) => x == null)) continue;
    out.set(m, cur - Math.min(...prior));
  }
  return out;
}
