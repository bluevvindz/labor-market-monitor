// One industry across every county, for the national map ("pick an industry, see where it is growing").
// counties: fips -> [jobs, change_1y, pct_1y, pct_vs_2019, lq, weekly_pay]; hidden lists the counties
// where BLS suppressed the cell (to protect an employer's confidentiality): show them as hidden, never zero.
import { countyIndustries, QCEW_INDUSTRIES } from '../../../lib/local.js';

export function getStaticPaths() {
  return QCEW_INDUSTRIES.map(([code]) => ({ params: { code } }));
}

export function GET({ params }) {
  const { quarter, industries, areas } = countyIndustries();
  const counties = {}, hidden = [];
  for (const a of areas.values()) {
    if (a.type !== 'county') continue;
    const c = a.cells[params.code];
    if (!c) continue;
    if (c.hidden) hidden.push(a.fips);
    else counties[a.fips] = [c.jobs, c.change_1y, c.pct_1y, c.pct_vs_2019, c.lq, c.weekly_pay];
  }
  const us = areas.get('US000')?.cells[params.code] ?? null;
  return new Response(JSON.stringify({
    quarter, industry: industries.find((i) => i.code === params.code), us,
    fields: ['jobs', 'change_1y', 'pct_1y', 'pct_vs_2019', 'lq', 'weekly_pay'], counties, hidden,
  }), { headers: { 'Content-Type': 'application/json' } });
}
