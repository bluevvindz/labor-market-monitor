// Lists every real page for search engines.
import { geo } from '../lib/geo.js';
const SKIP = new Set([]);
const pages = Object.keys(import.meta.glob('./*.astro'))
  .map((f) => f.replace(/^\.\//, '').replace(/\.astro$/, ''))
  .filter((p) => !SKIP.has(p))
  .map((p) => (p === 'index' ? '/' : `/${p}/`))
  .concat(['/places/'], geo().states.map((s) => `/places/${s.abbr.toLowerCase()}/`))
  .sort();

export function GET({ site }) {
  const base = String(site || '').replace(/\/$/, '') + import.meta.env.BASE_URL.replace(/\/$/, '');
  const urls = pages.map((p) => `  <url><loc>${base}${p}</loc></url>`).join('\n');
  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`;
  return new Response(xml, { headers: { 'Content-Type': 'application/xml' } });
}
