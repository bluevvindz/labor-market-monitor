// Build-time shaping of the state, metro and county data (LAUS, State and Metro CES, Indeed, state
// JOLTS) for the state profiles and the national maps. One shared month axis (2000-01 on); arrays
// align with it and hold null where there is no estimate (e.g. October 2025, never published).
import { stateJolts } from './statejolts.js';
import { rows, ym } from './data.js';

export const INDUSTRIES = [
  ['total_nonfarm', '00000000', 'Total nonfarm', 'All jobs'],
  ['mining_logging', '10000000', 'Mining and logging', 'Mining'],
  ['construction', '20000000', 'Construction', 'Construction'],
  ['mining_logging_construction', '15000000', 'Mining, logging and construction', 'Mining + construction'],
  ['manufacturing', '30000000', 'Manufacturing', 'Manufacturing'],
  ['wholesale_trade', '41000000', 'Wholesale trade', 'Wholesale'],
  ['retail_trade', '42000000', 'Retail trade', 'Retail'],
  ['transportation_utilities', '43000000', 'Transportation and utilities', 'Transport'],
  ['information', '50000000', 'Information', 'Information'],
  ['financial_activities', '55000000', 'Financial activities', 'Finance'],
  ['professional_business', '60000000', 'Professional and business services', 'Business services'],
  ['education_health', '65000000', 'Education and health services', 'Education and health'],
  ['leisure_hospitality', '70000000', 'Leisure and hospitality', 'Leisure and hospitality'],
  ['other_services', '80000000', 'Other services', 'Other services'],
  ['federal_government', '90910000', 'Federal government', 'Federal'],
  ['state_government', '90920000', 'State government', 'State government'],
  ['local_government', '90930000', 'Local government', 'Local government'],
];

const r2 = (v) => (v == null || !Number.isFinite(Number(v)) ? null : Math.round(Number(v) * 100) / 100);
const r1 = (v) => (v == null || !Number.isFinite(Number(v)) ? null : Math.round(Number(v) * 10) / 10);
const whole = (v) => (v == null || !Number.isFinite(Number(v)) ? null : Math.round(Number(v)));

let cache;
export function local() {
  if (cache) return cache;
  const st = rows('local_state_monthly');
  const ind = rows('local_state_industry_monthly');
  const old = rows('state_monthly'); // Indeed postings index and state JOLTS rates
  const met = rows('local_metro_monthly');
  // every month from the first to the last, gaps included, so index i - 12 is always a year earlier
  const seen = [...new Set([...st, ...ind, ...met].map((r) => ym(r.month)))].filter((m) => m >= '2000-01').sort();
  const months = [];
  if (seen.length) {
    for (let [y, m] = seen[0].split('-').map(Number); `${y}-${String(m).padStart(2, '0')}` <= seen.at(-1); m === 12 ? (y++, m = 1) : m++) {
      months.push(`${y}-${String(m).padStart(2, '0')}`);
    }
  }
  const at = new Map(months.map((m, i) => [m, i]));
  const blank = () => Array(months.length).fill(null);

  const states = new Map();
  const get = (r) => {
    if (!states.has(r.fips)) {
      states.set(r.fips, { fips: r.fips, abbr: r.abbr, name: r.state, months, ur: blank(), lfpr: blank(), labor_force: blank(),
        ur_normal: null, preliminary_month: null, postings: blank(),
        jobs: { total: { sa: true, values: blank() }, industries: [] }, jolts: null, metros: [], counties: [] });
    }
    return states.get(r.fips);
  };
  for (const r of st) {
    const s = get(r), i = at.get(ym(r.month));
    if (i == null) continue;
    s.ur[i] = r1(r.unemployment_rate); s.lfpr[i] = r1(r.participation_rate); s.labor_force[i] = whole(r.labor_force);
    if (r.ur_2017_19 != null) s.ur_normal = r2(r.ur_2017_19);
    if (r.preliminary) s.preliminary_month = ym(r.month);
  }
  const byState = new Map();
  for (const r of ind) { if (!byState.has(r.fips)) byState.set(r.fips, []); byState.get(r.fips).push(r); }
  for (const [fips, list] of byState) {
    const s = get(list[0]);
    const missing = new Set(String(list.at(-1).sa_missing || '').split(' ').filter(Boolean));
    for (const [col, code, name, short] of INDUSTRIES) {
      const emp = blank();
      let any = false;
      for (const r of list) { const i = at.get(ym(r.month)); if (i != null && r[col] != null) { emp[i] = r1(r[col]); any = true; } }
      if (!any) continue;
      if (col === 'total_nonfarm') s.jobs.total = { sa: !missing.has(code), values: emp };
      else s.jobs.industries.push({ code, name, short, sa: !missing.has(code), emp });
    }
  }
  const jolts = new Map();
  for (const r of old) {
    const s = [...states.values()].find((x) => x.abbr === r.abbr);
    if (!s) continue;
    const i = at.get(ym(r.month));
    if (i != null && r.postings_index != null) s.postings[i] = r1(r.postings_index);
    if (r.hires_rate != null || r.layoffs_rate != null || r.openings_rate != null) {
      if (!jolts.has(s.fips)) jolts.set(s.fips, { months: [], hires_rate: [], layoffs_rate: [], openings_rate: [] });
      const j = jolts.get(s.fips);
      j.months.push(ym(r.month)); j.hires_rate.push(r1(r.hires_rate)); j.layoffs_rate.push(r1(r.layoffs_rate)); j.openings_rate.push(r1(r.openings_rate));
    }
  }
  for (const [fips, j] of jolts) states.get(fips).jolts = { ...j, note: `BLS moved state JOLTS to an annual release in 2026, so state rates stop at ${stateJolts(j.months.at(-1)).label} until the next annual release.` };

  const info = new Map(rows('local_metros').map((m) => [m.cbsa, m]));
  const series = new Map();
  for (const r of met) {
    if (!series.has(r.cbsa)) series.set(r.cbsa, { ur: blank(), jobs: blank(), jobs_nsa: blank(), jobs_sa: false });
    const m = series.get(r.cbsa), i = at.get(ym(r.month));
    if (i == null) continue;
    m.ur[i] = r1(r.unemployment_rate); m.jobs[i] = r1(r.jobs_k); m.jobs_nsa[i] = r1(r.jobs_nsa_k);
    if (r.jobs_sa) m.jobs_sa = true;
  }
  const byAbbr = new Map([...states.values()].map((s) => [s.abbr, s]));
  for (const [cbsa, m] of series) {
    const meta = info.get(cbsa);
    if (!meta) continue;
    const entry = { cbsa, name: meta.metro, states: meta.states, ur: m.ur, ur_normal_latest: r2(meta.ur_2017_19_same_month),
      jobs: m.jobs, jobs_sa: m.jobs_sa, jobs_nsa: m.jobs_nsa, postings_latest: r1(meta.postings_index), postings_month: meta.postings_month ? ym(meta.postings_month) : null };
    for (const a of String(meta.states || '').split('-')) byAbbr.get(a)?.metros.push(entry);
  }
  for (const c of rows('local_county_latest')) {
    const s = states.get(c.state_fips);
    if (!s) continue;
    s.counties.push({ fips: c.fips, name: c.county, month: ym(c.month), ur_latest: r1(c.unemployment_rate), ur_year_ago: r1(c.ur_year_ago),
      ur_normal: r2(c.ur_2017_19_same_month), lf_latest: whole(c.labor_force) });
  }
  cache = { months, states: [...states.values()].sort((a, b) => a.fips.localeCompare(b.fips)) };
  return cache;
}

const last = (arr) => { for (let i = arr.length - 1; i >= 0; i--) if (arr[i] != null) return [i, arr[i]]; return [-1, null]; };

// The latest values the national map colours by, one row per state.
export function stateIndex() {
  const { months, states } = local();
  return states.map((s) => {
    const [i, ur] = last(s.ur);
    const [j, jobs] = last(s.jobs.total.values);
    const prev = j >= 12 ? s.jobs.total.values[j - 12] : null;
    const [k, post] = last(s.postings);
    return { fips: s.fips, abbr: s.abbr, name: s.name, month: months[i] ?? null, ur, ur_normal: s.ur_normal,
      ur_year_ago: i >= 12 ? s.ur[i - 12] : null, jobs_month: months[j] ?? null,
      jobs_yoy_pct: jobs != null && prev ? r2(100 * (jobs / prev - 1)) : null,
      postings_month: months[k] ?? null, postings_latest: post };
  });
}

// QCEW private jobs by industry (supersector) for every county, each state and the U.S., newest quarter.
// A cell BLS suppressed (to protect an employer's confidentiality) is { hidden: true }: never zero.
export const QCEW_INDUSTRIES = [
  ['10', 'Total private', 'All private jobs'],
  ['1011', 'Natural resources and mining', 'Farming and mining'],
  ['1012', 'Construction', 'Construction'],
  ['1013', 'Manufacturing', 'Manufacturing'],
  ['1021', 'Trade, transportation, and utilities', 'Trade and transport'],
  ['1022', 'Information', 'Information'],
  ['1023', 'Financial activities', 'Finance'],
  ['1024', 'Professional and business services', 'Business services'],
  ['1025', 'Education and health services', 'Education and health'],
  ['1026', 'Leisure and hospitality', 'Leisure and hospitality'],
  ['1027', 'Other services', 'Other services'],
];
const pct1 = (a, b) => (a == null || !b ? null : Math.round(1000 * (a / b - 1)) / 10);
const shortName = (n) => (n === 'U.S. TOTAL' ? 'United States' : (n || '').replace(/,\s*[A-Za-z .]+$/, '').replace(/ -- Statewide$/, ''));

let qcache;
export function countyIndustries() {
  if (qcache) return qcache;
  const all = rows('county_industry_latest');
  const areas = new Map();
  let quarter = null;
  for (const r of all) {
    if (!quarter && r.year) quarter = `${r.year}-Q${r.qtr}`;
    if (!areas.has(r.fips)) areas.set(r.fips, { fips: r.fips, type: r.area_type, name: shortName(r.name), cells: {} });
    const hidden = r.suppressed === true || r.suppressed === 'true' || r.suppressed === 1;
    const e = whole(r.employment);
    areas.get(r.fips).cells[r.industry_code] = hidden || e == null ? { hidden: true } : {
      jobs: e,
      change_1y: r.emp_1y_ago == null ? null : e - whole(r.emp_1y_ago),
      pct_1y: pct1(r.employment, r.emp_1y_ago),
      change_vs_2019: r.emp_2019 == null ? null : e - whole(r.emp_2019),
      pct_vs_2019: pct1(r.employment, r.emp_2019),
      share_pct: r.share == null ? null : r2(100 * Number(r.share)),
      lq: r2(r.lq),
      weekly_pay: whole(r.avg_wkly_wage),
    };
  }
  qcache = { quarter, industries: QCEW_INDUSTRIES.map(([code, name, short]) => ({ code, name, short })), areas };
  return qcache;
}

// One state's counties (and the state and U.S. for comparison), for /data/states/{fips}.json. Compact:
// each county's cells are industry code -> array in CELL_FIELDS order, or the string 'hidden'.
export const CELL_FIELDS = ['jobs', 'change_1y', 'pct_1y', 'change_vs_2019', 'pct_vs_2019', 'share_pct', 'lq', 'weekly_pay'];
const pack = (cells) => Object.fromEntries(Object.entries(cells).map(([k, c]) => [k, c.hidden ? 'hidden' : CELL_FIELDS.map((f) => c[f])]));
export function stateCountyIndustries(fips) {
  const { quarter, industries, areas } = countyIndustries();
  if (!quarter) return null;
  const area = (a) => (a ? { fips: a.fips, name: a.name, cells: pack(a.cells) } : null);
  const counties = [...areas.values()].filter((a) => a.type === 'county' && a.fips.startsWith(fips)).map(area);
  return { quarter, industries, fields: CELL_FIELDS, us: area(areas.get('US000')), state: area(areas.get(`${fips}000`)), counties };
}

// BLS alternative measures of labor underutilization (U-1 to U-6) by state, 4-quarter averages.
// Each window is filed under its last month. Windows that include October 2025 average 11 months.
const U = ['u1', 'u2', 'u3', 'u4', 'u5', 'u6'];
let ucache;
export function underutilization() {
  if (ucache) return ucache;
  const by = new Map();
  for (const r of rows('state_underutilization')) {
    if (!by.has(r.fips)) {
      by.set(r.fips, { fips: r.fips, name: r.area, periods: [], labels: [], partial: [], ...Object.fromEntries(U.map((k) => [k, []])),
        normal_2017_19: Object.fromEntries(U.map((k) => [k, r1(r[`${k}_2017_19`])])) });
    }
    const a = by.get(r.fips);
    a.periods.push(ym(r.period_end)); a.labels.push(r.period_label); a.partial.push(Number(r.excludes_oct_2025) === 1);
    for (const k of U) a[k].push(r1(r[k]));
  }
  for (const a of by.values()) {
    const order = a.periods.map((p, i) => [p, i]).sort((x, y) => (x[0] < y[0] ? -1 : 1)).map(([, i]) => i);
    for (const k of ['periods', 'labels', 'partial', ...U]) a[k] = order.map((i) => a[k][i]);
  }
  ucache = by;
  return ucache;
}

// Newest window for every state and the U.S., for the national map's "broader measure" view.
export function underutilizationLatest() {
  const out = { period: null, label: null, partial: null, us: null, states: {} };
  for (const a of underutilization().values()) {
    const i = a.periods.length - 1;
    if (i < 0) continue;
    const v = { name: a.name, ...Object.fromEntries(U.map((k) => [k, a[k][i]])),
      u3_normal: a.normal_2017_19.u3, u6_normal: a.normal_2017_19.u6 };
    if (a.fips === 'US') {
      out.us = v; out.period = a.periods[i]; out.label = a.labels[i]; out.partial = a.partial[i];
    } else out.states[a.fips] = v;
  }
  return out;
}
