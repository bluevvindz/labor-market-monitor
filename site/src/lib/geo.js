// Build-time map shapes from us-atlas (ISC license; Census Bureau cartographic boundaries), already
// projected to Albers USA in a 975 x 610 box, so the browser only draws SVG paths and needs no map library.
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { feature, mesh } from 'topojson-client';
import { geoPath } from 'd3-geo';

const req = createRequire(import.meta.url);
const load = (f) => JSON.parse(readFileSync(req.resolve(`us-atlas/${f}`), 'utf8'));
let cache;
const ABBR = { '01': 'AL', '02': 'AK', '04': 'AZ', '05': 'AR', '06': 'CA', '08': 'CO', '09': 'CT', '10': 'DE', '11': 'DC', '12': 'FL', '13': 'GA', '15': 'HI', '16': 'ID', '17': 'IL', '18': 'IN', '19': 'IA', '20': 'KS', '21': 'KY', '22': 'LA', '23': 'ME', '24': 'MD', '25': 'MA', '26': 'MI', '27': 'MN', '28': 'MS', '29': 'MO', '30': 'MT', '31': 'NE', '32': 'NV', '33': 'NH', '34': 'NJ', '35': 'NM', '36': 'NY', '37': 'NC', '38': 'ND', '39': 'OH', '40': 'OK', '41': 'OR', '42': 'PA', '44': 'RI', '45': 'SC', '46': 'SD', '47': 'TN', '48': 'TX', '49': 'UT', '50': 'VT', '51': 'VA', '53': 'WA', '54': 'WV', '55': 'WI', '56': 'WY' };
export function geo() {
  if (cache) return cache;
  const st = load('states-albers-10m.json'), co = load('counties-albers-10m.json');
  const path = geoPath(null).digits(1);
  const r1 = (v) => Math.round(v * 10) / 10;
  const states = feature(st, st.objects.states).features.filter((f) => ABBR[f.id]).map((f) => {
    const [[x0, y0], [x1, y1]] = path.bounds(f), [cx, cy] = path.centroid(f);
    return { fips: f.id, abbr: ABBR[f.id], name: f.properties.name, d: path(f), box: [x0, y0, x1, y1].map(r1), c: [r1(cx), r1(cy)] };
  });
  const borders = path(mesh(st, st.objects.states, (a, b) => a !== b));
  const counties = new Map();
  for (const f of feature(co, co.objects.counties).features) {
    const s = String(f.id).slice(0, 2);
    if (!ABBR[s]) continue;
    if (!counties.has(s)) counties.set(s, []);
    const [cx, cy] = path.centroid(f);
    const [[bx0, by0], [bx1, by1]] = path.bounds(f);
    counties.get(s).push({ fips: String(f.id), name: f.properties.name, d: path(f), c: [r1(cx), r1(cy)], w: r1(Math.min(bx1 - bx0, by1 - by0)) });
  }
  cache = { states, borders, counties, ABBR };
  return cache;
}
