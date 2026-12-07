// Check every guarded claim against the data in $LMM_DATA_DIR (run from site/).
//   LMM_DATA_DIR=/path/to/data node scripts/check-claims.mjs [report.json]
// Exits 1 if a claim fails or a guarded sentence is no longer in its page.
import fs from 'node:fs';
import { CLAIMS, evaluate } from '../src/lib/claims.js';

const results = evaluate();
for (const c of CLAIMS) {
  const src = fs.readFileSync(new URL(`../src/pages/${c.page}`, import.meta.url), 'utf8');
  if (!src.includes(c.quote)) Object.assign(results.find((x) => x.id === c.id), { status: 'fail', detail: `guarded sentence no longer in ${c.page}: update src/lib/claims.js` });
}
const failed = results.filter((r) => r.status === 'fail');
for (const r of results) console.log(`${r.status.padEnd(5)} ${r.id}: ${r.detail}`);
console.log(`claims: ${results.length - failed.length} pass, ${failed.length} fail`);
const out = process.argv[2];
if (out) fs.writeFileSync(out, JSON.stringify({ status: failed.length ? 'failed' : 'ok', failed, results }, null, 2));
if (failed.length) {
  for (const r of failed) console.log(`::error title=Claim no longer supported: ${r.id}::${r.page}: "${r.quote}" ${r.detail}`);
  process.exit(1);
}
