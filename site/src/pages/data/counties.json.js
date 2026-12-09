// Every county's newest unemployment rate (LAUS, not seasonally adjusted) against a year earlier and
// its 2017-19 normal for the same month, plus its average in each era, for the national county map.
import { rows, ym } from '../../lib/data.js';

const r1 = (v) => (v == null ? null : Math.round(Number(v) * 10) / 10);

export function GET() {
  const eras = new Map();
  for (const e of rows('local_county_eras')) {
    if (!eras.has(e.fips)) eras.set(e.fips, {});
    eras.get(e.fips)[e.era_id] = r1(e.unemployment_rate);
  }
  const latest = rows('local_county_latest');
  const counties = latest.map((c) => ({ fips: c.fips, name: c.county, ur: r1(c.unemployment_rate), ur_year_ago: r1(c.ur_year_ago),
    ur_normal: r1(c.ur_2017_19_same_month), lf: c.labor_force == null ? null : Math.round(c.labor_force), eras: eras.get(c.fips) || {} }));
  const month = latest.length ? ym(latest[0].month) : null;
  return new Response(JSON.stringify({ month, preliminary: latest.some((c) => c.preliminary), counties }),
    { headers: { 'Content-Type': 'application/json' } });
}
