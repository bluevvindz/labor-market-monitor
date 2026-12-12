import { test } from 'node:test';
import assert from 'node:assert/strict';
import { equalWindows } from '../src/lib/windows.js';

const mk = (from, n) => { const out = []; let [y, m] = from.split('-').map(Number); for (let i = 0; i < n; i++) { out.push(`${y}-${String(m).padStart(2, '0')}`); m === 12 ? (y++, m = 1) : m++; } return out; };

test('every earlier window of the same length, one per start month, ending before the recent stretch', () => {
  const months = mk('1990-01', 60);
  const p = months.map(() => 4);
  const y = months.map((_, i) => (i < 48 ? 8 : 10)); // ratio 2 before, 2.5 in the last 12 months
  const w = equalWindows(months, y, p, months[48], months[59]);
  assert.equal(w.L, 12);
  assert.equal(w.count, 48 - 12 + 1); // starts 0..36
  assert.equal(w.r, 2.5);
  assert.equal(w.higher, 0);
  assert.equal(w.lo, 2); assert.equal(w.hi, 2);
  assert.equal(w.to, months[47]);
});

test('a missing month is reported and left out of the averages, not read as zero', () => {
  const months = mk('2000-01', 40);
  const p = months.map(() => 4), y = months.map(() => 8);
  y[35] = null;
  const w = equalWindows(months, y, p, months[30], months[39], '2000-01');
  assert.deepEqual(w.missing, [months[35]]);
  assert.equal(w.have, 9);
  assert.equal(w.r, 2);
});

test('earlier windows missing more than two months are dropped', () => {
  const months = mk('2000-01', 30);
  const p = months.map(() => 4), y = months.map(() => 8);
  for (const i of [0, 1, 2]) y[i] = null;
  const w = equalWindows(months, y, p, months[20], months[29], '2000-01');
  assert.equal(w.count, 20 - 10 + 1 - 1); // the window starting at month 0 lacks 3 months
});
