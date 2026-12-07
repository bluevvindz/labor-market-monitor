// Build-time access to the published data (public/v1 on the data branch, checked out at
// $LMM_DATA_DIR, relative to the repo root; the site builds from site/).
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(process.cwd(), '..');
export const DIR = path.join(path.resolve(ROOT, process.env.LMM_DATA_DIR || 'data'), 'public', 'v1');

const NON_FINITE = /(?<=[:\[,]\s*)-?(?:Infinity|NaN)(?=\s*[,\]}])/g;
const cache = new Map();
export function dataset(name) {
  if (!cache.has(name)) {
    const file = path.join(DIR, `${name}.json`);
    cache.set(name, fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8').replace(NON_FINITE, 'null'))
      : { meta: { name, rows: 0, latest_period: null, missing: true }, data: [] });
  }
  return cache.get(name);
}
export const rows = (name) => dataset(name).data;
export const metaOf = (name) => dataset(name).meta;
export function manifest() {
  const f = path.join(DIR, 'manifest.json');
  return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : { generated_at: null, datasets: [] };
}
export function status() {
  const f = path.join(DIR, 'status.json');
  return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : null;
}

export const ym = (iso) => String(iso).slice(0, 7);
export function monthLabel(iso) {
  if (!iso) return 'not yet';
  return new Date(String(iso).slice(0, 10) + 'T00:00:00Z').toLocaleString('en-US', { month: 'long', year: 'numeric', timeZone: 'UTC' });
}
export function dayLabel(iso) {
  if (!iso) return 'not yet';
  return new Date(String(iso).slice(0, 10) + 'T00:00:00Z').toLocaleString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
}
export const pct = (v, d = 1) => (v == null ? 'n/a' : `${v > 0 ? '+' : ''}${Number(v).toFixed(d)}%`);
export const num = (v, d = 1) => (v == null ? 'n/a' : Number(v).toFixed(d));
