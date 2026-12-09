// One file per state for the /places/[state] profile, so a profile loads only its own state.
// county_industries: QCEW private jobs by industry for the state's counties (newest quarter).
import { local, stateCountyIndustries } from '../../../lib/local.js';

export function getStaticPaths() {
  return local().states.map((s) => ({ params: { fips: s.fips } }));
}

export function GET({ params }) {
  const s = local().states.find((x) => x.fips === params.fips);
  return new Response(JSON.stringify({ ...s, county_industries: stateCountyIndustries(params.fips) }), { headers: { 'Content-Type': 'application/json' } });
}
