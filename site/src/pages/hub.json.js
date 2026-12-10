// hub.json: one live line for the Second Order Data home page (secondorderdata.com), which reads it
// in the browser. It repeats the homepage's "latest readings" tiles: national JOLTS 6-month averages
// of the hires and layoffs rates against their 2017-19 normals, with the same below/above/close-to
// words and 0.1-point band as index.astro. Every word that depends on the data is picked from the
// numbers, so the sentence needs no claims.js guard, and it is built inside this site's guarded build.
// Missing data publishes no stat.
import { rows, manifest, monthLabel, ym } from '../lib/data.js';

const jolts = rows('jolts_monthly').filter((r) => r.industry_code === '000000');
const lastJ = (m) => [...jolts].reverse().find((r) => r.measure === m);
// Same rule as index.astro: mean of the latest six months, only when they are consecutive.
const avg6 = (m) => {
  const xs = jolts.filter((r) => r.measure === m && r.rate != null).slice(-6);
  if (xs.length !== 6) return null;
  const n = (r) => { const [y, mo] = ym(r.month).split('-').map(Number); return y * 12 + mo; };
  if (n(xs[5]) - n(xs[0]) !== 5) return null;
  return { v: xs.reduce((a, r) => a + r.rate, 0) / 6, through: xs[5].month };
};
const word = (v, normal) => (v < normal - 0.1 ? 'below' : v > normal + 0.1 ? 'above' : 'close to');
const f1 = (v) => v.toFixed(1);

export function GET({ site }) {
  const base = String(site || '').replace(/\/$/, '') + import.meta.env.BASE_URL.replace(/\/$/, '');
  const h = avg6('hires_rate'), l = avg6('layoffs_rate');
  const hn = lastJ('hires_rate')?.rate_2017_19, ln = lastJ('layoffs_rate')?.rate_2017_19;
  const ok = h && l && Number.isFinite(hn) && Number.isFinite(ln) && h.through === l.through;
  const stat = ok
    ? {
      value: `${f1(h.v)}%`,
      label: `of US jobs went to new hires each month (six months to ${monthLabel(h.through)}), ${word(h.v, hn)} the 2017-19 average of ${f1(hn)}%. Layoffs, at ${f1(l.v)}%, are ${word(l.v, ln)} their 2017-19 average of ${f1(ln)}%.`,
      as_of: ym(h.through),
    }
    : null;
  const body = { version: 1, name: 'Labor Market Monitor', url: base + '/', updated: manifest().generated_at || null, stat };
  return new Response(JSON.stringify(body, null, 2), {
    headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' },
  });
}
