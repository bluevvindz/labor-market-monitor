// Audit 28 (Dec 2026): compare a recent stretch with every earlier stretch of the same length.
// months: YYYY-MM list; y, p: rates aligned to months (null = no survey). The recent stretch runs
// from `start` to `end`. Each earlier window is every run of the same number of calendar months that
// starts on or after `from` and ends before `start`, one starting each month. A window's value is
// average y over average p, over the months where both exist; windows missing more than 2 months are
// dropped. Windows overlap, so they describe the past; they are not independent tests.
export function equalWindows(months, y, p, start, end, from = '1990-01') {
  const a0 = months.indexOf(start), b0 = months.indexOf(end);
  if (a0 < 0 || b0 < a0) return null;
  const both = (a, b) => {
    let sy = 0, sp = 0, n = 0;
    for (let i = a; i <= b; i++) if (y[i] != null && p[i] != null) { sy += y[i]; sp += p[i]; n++; }
    return n ? { r: sy / sp, n } : null;
  };
  const L = b0 - a0 + 1, first = Math.max(0, months.findIndex((m) => m >= from));
  const now = both(a0, b0);
  if (!now) return null;
  const ws = [];
  for (let a = first; a + L - 1 < a0; a++) { const w = both(a, a + L - 1); if (w && w.n >= L - 2) ws.push(w.r); }
  const missing = months.slice(a0, b0 + 1).filter((m, j) => y[a0 + j] == null || p[a0 + j] == null);
  return { L, have: now.n, missing, from: months[first], to: months[a0 - 1], r: now.r, count: ws.length,
    higher: ws.filter((v) => v > now.r).length, lo: ws.length ? Math.min(...ws) : null, hi: ws.length ? Math.max(...ws) : null };
}
