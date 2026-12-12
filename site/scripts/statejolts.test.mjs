// node --test site/scripts/statejolts.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { stateJolts, stateJoltsNote } from '../src/lib/statejolts.js';

test('December 2025 on Dec 12 2026: not late, names the month', () => {
  const j = stateJolts('2025-12-01', '2026-12-12');
  assert.equal(j.label, 'December 2025');
  assert.equal(j.late, false);
  assert.match(stateJoltsNote('2025-12-01', true, '2026-12-12'), /end in December 2025\. The 2026 months are expected around mid 2027/);
});

test('an old December turns late once the next annual release is overdue', () => {
  assert.equal(stateJolts('2025-12-01', '2027-08-31').late, false);
  assert.equal(stateJolts('2025-12-01', '2027-09-01').late, true);
  assert.match(stateJoltsNote('2025-12-01', true, '2027-09-01'), /We don't have the 2026 months yet.*end of August 2027/);
});

test('a new annual release (December 2026) updates the note', () => {
  const n = stateJoltsNote('2026-12-01', true, '2027-07-30');
  assert.match(n, /end in December 2026/);
  assert.doesNotMatch(n, /2025/);
  assert.match(stateJoltsNote('2026-12-01', false, '2027-07-30'), /latest month December 2026/);
});

test('no data', () => {
  assert.match(stateJoltsNote(null, true), /none is loaded yet/);
});
