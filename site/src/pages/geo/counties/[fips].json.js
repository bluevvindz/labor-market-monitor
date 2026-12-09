import { geo } from '../../../lib/geo.js';
export function getStaticPaths() {
  return [...geo().counties.keys()].map((fips) => ({ params: { fips } }));
}
export function GET({ params }) {
  return new Response(JSON.stringify({ fips: params.fips, counties: geo().counties.get(params.fips) }), { headers: { 'Content-Type': 'application/json' } });
}
