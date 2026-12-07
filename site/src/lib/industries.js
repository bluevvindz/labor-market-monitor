// Compact, client-ready series for the industry explorer: one value array per series on a shared
// month axis (null where BLS has no value). Built once at build time.
import { rows, metaOf, ym } from './data.js';

// Payroll industry (CES code) -> the JOLTS industry that contains it (first matching prefix wins).
const JOLTS_FOR = [
  ['00000000', '000000'], ['05', '100000'], ['10', '110099'], ['20', '230000'], ['3', '300000'],
  ['40000000', '400000'], ['4142', '420000'], ['42', '440000'], ['43', '480099'], ['44', '480099'],
  ['50', '510000'], ['55000000', '510099'], ['5552', '520000'], ['5553', '530000'], ['60', '540099'],
  ['65000000', '600000'], ['6561', '610000'], ['6562', '620000'], ['70000000', '700000'], ['7071', '710000'],
  ['7072', '720000'], ['80', '810000'], ['9091', '910000'], ['9092', '920000'], ['9093', '920000'], ['90', '900000'],
];
export const joltsFor = (code) => (JOLTS_FOR.find(([p]) => code.startsWith(p)) || [])[1] || null;


export function buildIndustries() {
  const jobs = rows('industry_jobs_monthly');
  const jolts = rows('jolts_monthly');
  const all = [...new Set([...jobs.map((r) => ym(r.month)), ...jolts.map((r) => ym(r.month))])].sort();
  const idx = new Map(all.map((m, i) => [m, i]));
  const blank = () => new Array(all.length).fill(null);
  const ind = new Map();
  for (const r of jobs) {
    let o = ind.get(r.industry_code);
    if (!o) ind.set(r.industry_code, (o = { code: r.industry_code, name: r.name, level: r.level, group: r.ai_group || null, jolts: joltsFor(r.industry_code), emp: blank(), ahe: blank() }));
    o.emp[idx.get(ym(r.month))] = r.employees_k;
    if (r.avg_hourly_earnings != null) o.ahe[idx.get(ym(r.month))] = r.avg_hourly_earnings;
  }
  const jo = new Map();
  for (const r of jolts) {
    let o = jo.get(r.industry_code);
    if (!o) jo.set(r.industry_code, (o = { code: r.industry_code, name: r.name, rates: {}, normal: {} }));
    (o.rates[r.measure] ||= blank())[idx.get(ym(r.month))] = r.rate;
    if (r.rate_2017_19 != null) o.normal[r.measure] = Math.round(r.rate_2017_19 * 100) / 100;
  }
  const industries = [...ind.values()].sort((a, b) => a.code.localeCompare(b.code));
  for (const o of industries) { if (o.ahe.every((v) => v == null)) delete o.ahe; if (!jo.has(o.jolts)) o.jolts = null; }
  return {
    months: all, industries, jolts: Object.fromEntries(jo),
    latest: { jobs: metaOf('industry_jobs_monthly').latest_period, jolts: metaOf('jolts_monthly').latest_period },
  };
}
