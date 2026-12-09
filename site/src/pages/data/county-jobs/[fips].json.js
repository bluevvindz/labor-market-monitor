// Each county's latest quarter of jobs and average weekly pay (QCEW), one file per state, for the county
// details on the map. QCEW counts every job covered by unemployment insurance, about 95% of all jobs.
import { rows } from '../../../lib/data.js';
import { geo } from '../../../lib/geo.js';

let byState;
function build() {
  if (byState) return byState;
  const all = rows('qcew_county_quarterly');
  const latest = new Map();
  for (const r of all) {
    if (r.employment == null) continue;
    const cur = latest.get(r.fips);
    if (!cur || r.quarter_start > cur.quarter_start) latest.set(r.fips, r);
  }
  // only the newest national quarter: a county whose series stopped (Connecticut's old counties, renamed Alaska areas) shows nothing rather than an old figure
  const newest = [...latest.values()].reduce((m, r) => (r.quarter_start > m ? r.quarter_start : m), '');
  byState = new Map();
  for (const r of latest.values()) {
    if (r.quarter_start !== newest) continue;
    const s = String(r.fips).slice(0, 2);
    if (!byState.has(s)) byState.set(s, []);
    byState.get(s).push({ fips: String(r.fips), year: r.year, qtr: r.qtr, jobs: r.employment, jobs_pct_1y: r.emp_pct_1y, wage_wk: r.avg_wkly_wage, wage_pct_1y: r.wage_pct_1y });
  }
  return byState;
}
export function getStaticPaths() {
  return [...geo().counties.keys()].map((fips) => ({ params: { fips } }));
}
export function GET({ params }) {
  return new Response(JSON.stringify({ fips: params.fips, counties: build().get(params.fips) || [] }), { headers: { 'Content-Type': 'application/json' } });
}
