// hub.json: one live line for the Second Order Data home page (secondorderdata.com), which reads it
// in the browser. It repeats the homepage's "latest readings" tiles: national JOLTS 6-month averages
// of the hires and layoffs rates against their 2017-19 normals, with the same below/above/close-to
// words and 0.1-point band as index.astro. Every word that depends on the data is picked from the
// numbers, so the sentence needs no claims.js guard, and it is built inside this site's guarded build.
// Missing data publishes no stat. Feed contract v2 (agreed with the landing page, Dec 2026): v1 fields kept;
// updated = this build; checked_at = last validated pipeline run; stat.period_end/period_label; stat.stale.
import { rows, manifest, monthLabel, ym, sourceFreshness } from '../lib/data.js';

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

// last day of a YYYY-MM month
const monthEnd = (m) => { const [y, mo] = ym(m).split('-').map(Number); return new Date(Date.UTC(y, mo, 0)).toISOString().slice(0, 10); };

// The stat text, built from the numbers only (exported for tests). Hires and layoffs are BLS rates:
// events during the month per 100 payroll jobs, hires including rehires; not people (audit 18).
export function statFor(h, l, hn, ln) {
  if (!(h && l && Number.isFinite(hn) && Number.isFinite(ln) && h.through === l.through)) return null;
  const period = `six months to ${monthLabel(h.through)}`;
  return {
    value: f1(h.v),
    label: `hires per 100 payroll jobs a month, ${period}, ${word(h.v, hn)} the 2017-19 average of ${f1(hn)}. Layoffs and discharges: ${f1(l.v)} per 100, ${word(l.v, ln)} the 2017-19 average of ${f1(ln)}.`,
    as_of: ym(h.through),
    period_end: monthEnd(h.through),
    period_label: period,
  };
}

export function GET({ site }) {
  const base = String(site || '').replace(/\/$/, '') + import.meta.env.BASE_URL.replace(/\/$/, '');
  const h = avg6('hires_rate'), l = avg6('layoffs_rate');
  const stat = statFor(h, l, lastJ('hires_rate')?.rate_2017_19, lastJ('layoffs_rate')?.rate_2017_19);
  // JOLTS comes from the bls source: flag the card when that source is late (audit 21); the number stays
  const { late } = sourceFreshness('bls');
  if (stat && late) {
    stat.stale = true;
    stat.stale_reason = late.reason === 'data_age' ? `Our newest BLS data is older than we allow; this reading runs to ${monthLabel(h.through)}.` : `Our recent BLS fetches failed; this is the last good reading, to ${monthLabel(h.through)}.`;
  }
  // checked_at moves only with a validated, published pipeline run (the manifest is written on export)
  const checked = manifest().generated_at || null;
  const body = { version: 2, name: 'Labor Market Monitor', url: base + '/', updated: new Date().toISOString(), checked_at: checked, expect_every_hours: 12, stat };
  return new Response(JSON.stringify(body, null, 2), {
    headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' },
  });
}
