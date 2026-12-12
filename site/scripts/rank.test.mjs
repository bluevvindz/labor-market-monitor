// node --test site/scripts/rank.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { rankSides } from '../src/scripts/rank.js';

const s = (name, v) => [{ name }, v];

test('April 2020: every state above, nobody listed below', () => {
  // the audit's three smallest gaps in April 2020 (unemployment vs 2017-19, pts)
  const pairs = [s('Wyoming', 1.1), s('New Mexico', 3.7), s('Connecticut', 4.3), s('Nevada', 26.4), s('Michigan', 18.4)];
  const { hi, lo } = rankSides(pairs, 0.1);
  assert.deepEqual(hi.map(([x]) => x.name), ['Nevada', 'Michigan', 'Connecticut']);
  assert.equal(lo.length, 0);
});

test('opposite direction: all below', () => {
  const { hi, lo } = rankSides([s('A', -1), s('B', -0.5), s('C', -2)], 0.1);
  assert.equal(hi.length, 0);
  assert.deepEqual(lo.map(([x]) => x.name), ['C', 'A', 'B']);
});

test('within the threshold counts as neither side', () => {
  const { hi, lo } = rankSides([s('A', 0.1), s('B', -0.1), s('C', 0.05), s('D', 0.11)], 0.1);
  assert.deepEqual(hi.map(([x]) => x.name), ['D']);
  assert.equal(lo.length, 0);
});

test('nulls skipped, fewer than three qualifying, ties keep input order', () => {
  const { hi, lo } = rankSides([s('A', null), s('B', 2), s('C', 2), s('D', undefined), s('E', -3)], 0.1);
  assert.deepEqual(hi.map(([x]) => x.name), ['B', 'C']);
  assert.deepEqual(lo.map(([x]) => x.name), ['E']);
});
