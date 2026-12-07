// The overview's sector list must not overlap and must cover all payroll jobs. Checked against the
// real series list (the fixture carries only a few industries). Run: node scripts/sectors.test.mjs
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { sectorCodes } from '../src/lib/industries.js';

const lines = readFileSync(new URL('../../transform/seeds/bls_series.csv', import.meta.url), 'utf8').trim().split('\n').slice(1);
// split on commas outside quotes (some names contain commas)
const cells = (l) => l.match(/("[^"]*"|[^,]*)(,|$)/g).map((c) => c.replace(/,$/, '').replace(/^"|"$/g, ''));
const list = lines.map(cells).filter((c) => c[1] === 'ces' && c[2] === 'employees').map((c) => ({ code: c[3], level: Number(c[5]) }));
const s = sectorCodes(list);
const expected = ['10000000', '20000000', '30000000', '41420000', '42000000', '43000000', '44220000', '50000000', '55000000',
  '60540000', '60550000', '60560000', '65610000', '65620000', '70000000', '80000000', '90910000', '90920000', '90930000'];
assert.deepEqual([...s].sort(), expected);
console.log(`sectors: ${s.size} non-overlapping sectors, ok`);
