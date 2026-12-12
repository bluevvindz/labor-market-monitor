// node --test site/scripts/sahm.test.mjs : Sahm reading vs Claudia Sahm's published revised series (audit 07)
import test from 'node:test';
import assert from 'node:assert/strict';
import { sahm } from '../src/lib/sahm.js';

// BLS unemployment rate (LNS14000000), current vintage; no October 2025 survey (federal shutdown)
const UR = {"2024-06": 4.1, "2024-07": 4.2, "2024-08": 4.2, "2024-09": 4.1, "2024-10": 4.1, "2024-11": 4.2, "2024-12": 4.1, "2025-01": 4.0, "2025-02": 4.2, "2025-03": 4.2, "2025-04": 4.2, "2025-05": 4.3, "2025-06": 4.1, "2025-07": 4.3, "2025-08": 4.3, "2025-09": 4.4, "2025-11": 4.5, "2025-12": 4.4, "2026-01": 4.3, "2026-02": 4.4, "2026-03": 4.3, "2026-04": 4.3, "2026-05": 4.3, "2026-06": 4.2, "2026-07": 4.1, "2026-08": 4.1, "2026-09": 4.2, "2026-10": 4.1, "2026-11": 4.0};
// FRED SAHMCURRENT, last updated 2026-12-04, read 2026-12-12
const FRED = { '2025-08': 0.13, '2025-09': 0.23, '2025-10': 0.25, '2025-11': 0.35, '2025-12': 0.35, '2026-01': 0.30, '2026-02': 0.27,
  '2026-03': 0.20, '2026-04': 0.13, '2026-05': 0.10, '2026-06': 0.07, '2026-07': -0.03, '2026-08': -0.07, '2026-09': 0.00, '2026-10': 0.00, '2026-11': -0.03 };

test('matches the published series on both sides of the October 2025 gap', () => {
  const s = sahm(new Map(Object.entries(UR)));
  for (const [m, v] of Object.entries(FRED)) assert.ok(Math.abs(s.get(m) - v) < 0.006, `${m}: ours ${s.get(m)}, FRED ${v}`);
});

test('the old skip-the-gap version read April 2026 as 0.20; the calendar one reads 0.13', () => {
  const s = sahm(new Map(Object.entries(UR)));
  assert.equal(Math.round(s.get('2026-04') * 100) / 100, 0.13);
  // position on the Signals scale with the existing anchors (normal -0.02037, worst 3.96667): within 5% of the 2017-19 average end of the scale
  const p = (s.get('2026-04') + 0.02037) / (3.96667 + 0.02037);
  assert.ok(p < 0.05 && p > 0.03, `position ${p}`);
});

test('a window needs two published months; a run of missing months leaves gaps, never zeros', () => {
  const ur = new Map([['2020-01', 4], ['2020-02', 4], ['2020-03', 4], ['2020-04', 4], ['2020-05', 4], ['2020-06', 4], ['2020-07', 4], ['2020-08', 4],
    ['2020-09', 4], ['2020-10', 4], ['2020-11', 4], ['2020-12', 4], ['2021-01', 4], ['2021-02', 4], ['2021-03', 5], ['2021-06', 5]]);
  const s = sahm(ur);
  assert.equal(s.get('2021-03'), (4 + 4 + 5) / 3 - 4);
  assert.equal(s.has('2021-05'), false); // only one published month (March) in Mar-May
  assert.equal(s.has('2021-06'), false); // its own window has one month (June)
});
