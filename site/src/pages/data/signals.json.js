// Warning signs: national job-market signals on one month axis since 2000, each with its own 2017-19
// normal and its worst month of 2008 to 2010 (the Great Recession and the slow recovery after it;
// signals that lag, such as long-term unemployment, peaked after the recession ended in June 2009).
// The page places every month between the two: 0% = normal, 100% = as bad as 2008-10 got.
import { rows, ym } from '../../lib/data.js';

const num = (v) => (v == null || v === '' ? null : Number(v));

export function signals() {
  const series = new Map(); // id -> Map(month -> value)
  const put = (id, m, v) => { if (v == null || !Number.isFinite(v)) return; if (!series.has(id)) series.set(id, new Map()); series.get(id).set(m, v); };

  // weekly claims: one reading per month, the 4-week average to the month's last week
  // (each measure from the month's last week that has it: continued claims lag new claims by a week)
  const lastWeek = (col) => {
    const out = new Map();
    for (const r of rows('claims_weekly')) {
      if (r[col] == null) continue;
      const m = ym(r.week_ending);
      if (!out.has(m) || String(r.week_ending) > String(out.get(m).week_ending)) out.set(m, r);
    }
    return out;
  };
  for (const [m, r] of lastWeek('ic_per_100k')) put('claims', m, num(r.ic_per_100k));
  // pandemic programs (PUA, PEUC, Mar 2020 to Sep 2021) moved people off regular state claims, so the
  // ratio means something else then: left out
  for (const [m, r] of lastWeek('cc_per_ic')) if (m < '2020-03' || m > '2021-09') put('ccic', m, num(r.cc_per_ic));

  const nat = rows('national_monthly');
  for (const r of nat) {
    const m = ym(r.month);
    put('layoffs', m, num(r.layoffs_rate)); put('hires', m, num(r.hires_rate));
    put('quits', m, num(r.quits_rate)); put('openings', m, num(r.openings_rate));
  }
  // Sahm-rule reading: the unemployment rate's 3-month average minus its lowest 3-month average of the
  // previous 12 months. Built over the months that were published, so the missing October 2025 survey
  // is skipped rather than breaking the averages.
  const ur = nat.filter((r) => r.unemployment_rate != null).map((r) => [ym(r.month), Number(r.unemployment_rate)]).sort((a, b) => (a[0] < b[0] ? -1 : 1));
  const a3 = ur.map((_, i) => (i < 2 ? null : (ur[i][1] + ur[i - 1][1] + ur[i - 2][1]) / 3));
  for (let i = 14; i < ur.length; i++) {
    const prior = a3.slice(i - 12, i).filter((v) => v != null);
    if (a3[i] != null && prior.length === 12) put('sahm', ur[i][0], a3[i] - Math.min(...prior));
  }
  for (const r of rows('labor_slack_monthly')) { const m = ym(r.month); put('ltu', m, num(r.long_term_share)); put('u6', m, num(r.u6_rate)); }
  for (const r of rows('industry_jobs_monthly')) if (String(r.industry_code) === '60561320') put('temp', ym(r.month), num(r.pct_1y));
  const wg = rows('wage_growth_monthly').filter((r) => r.series === 'Switcher premium');
  const sm = wg.some((r) => r.smoothing === '3mma') ? '3mma' : wg[0]?.smoothing;
  for (const r of wg) if (r.smoothing === sm) put('switch', ym(r.month), num(r.value));

  const DEF = [
    // group 'fire': people losing jobs; group 'hire': people finding them again. worse: which way is bad.
    { id: 'claims', group: 'fire', worse: 'up', d: 0, name: 'New jobless claims', unit: 'per 100,000 jobs a week', su: ' per 100,000 jobs a week', what: 'New unemployment insurance claims per 100,000 jobs covered, 4-week average.' },
    { id: 'layoffs', group: 'fire', worse: 'up', d: 1, name: 'Layoffs', unit: '% of jobs a month', what: 'Layoffs and discharges as a share of all payroll jobs (JOLTS). It counts events, not people: someone laid off twice in a month counts twice.' },
    { id: 'temp', group: 'fire', worse: 'down', d: 1, name: 'Temp jobs', unit: '% change over a year', what: 'Jobs at temp agencies against a year earlier. Firms often cut temps first.' },
    { id: 'sahm', group: 'fire', worse: 'up', d: 2, name: 'Unemployment rising', unit: 'points above its low of the past year', su: ' pts vs its low of the past year', what: 'The unemployment rate (3-month average) above its lowest 3-month average of the previous 12 months, the Sahm rule reading. Computed from today\'s revised data, so it can differ slightly from the reading published at the time.' },
    { id: 'hires', group: 'hire', worse: 'down', d: 1, name: 'Hiring', unit: '% of jobs a month', what: 'Hires, including rehires, as a share of all payroll jobs (JOLTS). It counts hires, not people.' },
    { id: 'quits', group: 'hire', worse: 'down', d: 1, name: 'Quitting', unit: '% of jobs a month', what: 'Quits as a share of all payroll jobs; it counts quits, not people. Quits tend to rise when workers expect to find another job easily.' },
    { id: 'openings', group: 'hire', worse: 'down', d: 1, name: 'Job openings', unit: '% of jobs plus openings', what: 'Open positions as a share of jobs plus openings (JOLTS).' },
    { id: 'ccic', group: 'hire', worse: 'up', d: 1, name: 'Continued claims per new claim', unit: 'ratio, 4-week averages', su: ' to 1', note: 'not fully comparable with 2008-10', what: 'People still claiming benefits for each new claim, 4-week averages: a rough read on how long it takes to get hired again. Several states cut benefit weeks in 2011 to 2014, which lowers it, so 2008-10 levels are not fully comparable. Left out from March 2020 to September 2021, when pandemic programs paid many claimants outside the regular state system.' },
    { id: 'ltu', group: 'hire', worse: 'up', d: 1, name: 'Long-term unemployed', unit: '% of the unemployed', what: 'Share of unemployed people looking for work for 27 weeks or more.' },
    { id: 'u6', group: 'hire', worse: 'up', d: 1, name: 'Underemployment', unit: '% of the labor force plus marginally attached', what: 'U-6: the unemployed, people working part time for economic reasons, and people who want a job and looked in the past year but not the past four weeks (marginally attached), as a share of the labor force plus the marginally attached.' },
    { id: 'switch', group: 'hire', worse: 'down', d: 1, name: 'Pay for switching jobs', unit: 'points of extra pay growth', su: ' pts of extra pay growth', what: 'How much faster pay grows for people who changed jobs than for people who stayed (Atlanta Fed, 3-month average). It shrinks when employers stop competing for workers.' },
  ];

  const all = [...series.values()].flatMap((s) => [...s.keys()]);
  const months = [...new Set(all)].filter((m) => m >= '2000-01').sort();
  const out = DEF.map((def) => {
    const s = series.get(def.id) || new Map();
    const values = months.map((m) => (s.has(m) ? Math.round(s.get(m) * 1000) / 1000 : null));
    const inRange = (a, b) => [...s].filter(([m]) => m >= a && m <= b).map(([, v]) => v);
    const base = inRange('2017-01', '2019-12'), gr = inRange('2008-01', '2010-12');
    const normal = base.length >= 30 ? base.reduce((x, y) => x + y, 0) / base.length : null;
    const worst = gr.length >= 30 ? (def.worse === 'up' ? Math.max(...gr) : Math.min(...gr)) : null;
    const worstMonth = worst == null ? null : [...s].find(([m, v]) => m >= '2008-01' && m <= '2010-12' && v === worst)?.[0];
    let last = -1;
    for (let i = values.length - 1; i >= 0; i--) if (values[i] != null) { last = i; break; }
    return { ...def, values, normal, worst, worstMonth, last: last < 0 ? null : months[last] };
  }).filter((x) => x.normal != null && x.worst != null && x.worst !== x.normal);
  const eras = rows('eras').map((e) => ({ id: e.era_id, label: e.label, kind: e.kind, start: ym(e.start_month), end: e.end_month && /^\d{4}-\d{2}/.test(String(e.end_month)) ? ym(e.end_month) : null }));
  return { months, signals: out, eras };
}

export function GET() {
  return new Response(JSON.stringify(signals()), { headers: { 'Content-Type': 'application/json' } });
}
