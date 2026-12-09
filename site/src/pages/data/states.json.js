// Compact state series for the Places page: one array per measure per state on a shared month axis.
import { rows, ym } from '../../lib/data.js';

export function GET() {
  const all = rows('state_monthly');
  const nat = rows('national_monthly');
  // weekly unemployment insurance claims (DOL), one reading per month: the month's last week with a
  // 13-week average and a 2017-19 baseline for the same weeks
  const cw = rows('claims_state_weekly').filter((r) => r.iur_13wk != null || r.ic_per_100k_13wk != null);
  const lastWeek = new Map();
  for (const r of cw) {
    const k = `${r.state}|${ym(r.week_ending)}`;
    if (!lastWeek.has(k) || String(r.week_ending) > String(lastWeek.get(k).week_ending)) lastWeek.set(k, r);
  }
  const months = [...new Set([...all.map((r) => ym(r.month)), ...nat.map((r) => ym(r.month)), ...[...lastWeek.values()].map((r) => ym(r.week_ending))])].filter((m) => m >= '2000-01').sort();
  const at = new Map(months.map((m, i) => [m, i]));
  const r1 = (v) => (v == null ? null : Math.round(Number(v) * 100) / 100);
  const states = new Map();
  for (const r of all) {
    const i = at.get(ym(r.month));
    if (i == null) continue;
    if (!states.has(r.abbr)) states.set(r.abbr, { abbr: r.abbr, name: r.state, ur: Array(months.length).fill(null), lay: Array(months.length).fill(null), hire: Array(months.length).fill(null), post: Array(months.length).fill(null), iur: Array(months.length).fill(null), icn: Array(months.length).fill(null), wk: Array(months.length).fill(null) });
    const s = states.get(r.abbr);
    s.ur[i] = r1(r.unemployment_rate); s.lay[i] = r1(r.layoffs_rate); s.hire[i] = r1(r.hires_rate); s.post[i] = r1(r.postings_index);
  }
  for (const r of lastWeek.values()) {
    const s = states.get(r.state), i = at.get(ym(r.week_ending));
    if (!s || i == null) continue;
    // insured unemployment rate (13-week average) minus the state's own 2017-19 rate for the same weeks, in points
    if (r.iur_13wk != null && r.iur_13wk_2017_19 != null) s.iur[i] = r1(r.iur_13wk - r.iur_13wk_2017_19);
    // new claims per 100,000 jobs (13-week average) against the same weeks of 2017-19, in percent
    if (r.ic_per_100k_13wk != null && r.ic_per_100k_13wk_2017_19 > 0) s.icn[i] = Math.round(100 * (r.ic_per_100k_13wk / r.ic_per_100k_13wk_2017_19 - 1));
    s.wk[i] = String(r.week_ending).slice(0, 10);
  }
  const us = Array(months.length).fill(null);
  for (const r of nat) { const i = at.get(ym(r.month)); if (i != null) us[i] = r1(r.unemployment_rate); }
  const eras = rows('eras').map((e) => ({ id: e.era_id, label: e.label, kind: e.kind, start: ym(e.start_month), end: e.end_month && /^\d{4}-\d{2}/.test(String(e.end_month)) ? ym(e.end_month) : null }));
  return new Response(JSON.stringify({ months, states: [...states.values()], us, eras }), { headers: { 'Content-Type': 'application/json' } });
}
