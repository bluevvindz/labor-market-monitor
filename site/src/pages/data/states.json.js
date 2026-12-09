// Compact state series for the Places page: one array per measure per state on a shared month axis.
import { rows, ym } from '../../lib/data.js';

export function GET() {
  const all = rows('state_monthly');
  const nat = rows('national_monthly');
  const months = [...new Set([...all.map((r) => ym(r.month)), ...nat.map((r) => ym(r.month))])].filter((m) => m >= '2000-01').sort();
  const at = new Map(months.map((m, i) => [m, i]));
  const r1 = (v) => (v == null ? null : Math.round(Number(v) * 100) / 100);
  const states = new Map();
  for (const r of all) {
    const i = at.get(ym(r.month));
    if (i == null) continue;
    if (!states.has(r.abbr)) states.set(r.abbr, { abbr: r.abbr, name: r.state, ur: Array(months.length).fill(null), lay: Array(months.length).fill(null), hire: Array(months.length).fill(null), post: Array(months.length).fill(null) });
    const s = states.get(r.abbr);
    s.ur[i] = r1(r.unemployment_rate); s.lay[i] = r1(r.layoffs_rate); s.hire[i] = r1(r.hires_rate); s.post[i] = r1(r.postings_index);
  }
  const us = Array(months.length).fill(null);
  for (const r of nat) { const i = at.get(ym(r.month)); if (i != null) us[i] = r1(r.unemployment_rate); }
  const eras = rows('eras').map((e) => ({ id: e.era_id, label: e.label, kind: e.kind, start: ym(e.start_month), end: e.end_month && /^\d{4}-\d{2}/.test(String(e.end_month)) ? ym(e.end_month) : null }));
  return new Response(JSON.stringify({ months, states: [...states.values()], us, eras }), { headers: { 'Content-Type': 'application/json' } });
}
