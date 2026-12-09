// Every file a page fetches at runtime (fetch(`${base}/...`)) must exist in the built site.
// Dec 9 2026: /data/industries.json was never committed (a stray .gitignore rule), so the
// Industries page and the homepage chart loaded empty on the live site while every check passed.
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join } from 'node:path';

const dirs = ['src/pages', 'src/components'], dist = process.argv[2] || 'dist';
const missing = [];
let n = 0;
for (const dir of dirs) for (const f of readdirSync(dir, { recursive: true })) {
  if (!String(f).endsWith('.astro')) continue;
  const src = readFileSync(join(dir, f), 'utf8');
  for (const m of src.matchAll(/fetch\(`\$\{base\}(\/[^`$]+)`\)/g)) {
    n++;
    if (!existsSync(join(dist, m[1]))) missing.push(`${f} fetches ${m[1]}, which is not in ${dist}`);
  }
}
// Files other sites fetch from this one: secondorderdata.com reads /hub.json for its jobs card.
for (const f of ['/hub.json']) { n++; if (!existsSync(join(dist, f))) missing.push(`${f} (read by secondorderdata.com) is not in ${dist}`); }
if (!n) { console.error('fetch targets: matched no fetch() calls, so the check found nothing to test'); process.exit(1); }
if (missing.length) { console.error(missing.join('\n')); process.exit(1); }
console.log(`fetch targets: ${n} found in ${dist}`);
