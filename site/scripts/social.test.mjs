// node --test site/scripts/social.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { buildPost, stateCounts, xLength, bskyLength } from '../src/lib/social.js';
import { lintHits } from './social-post.mjs';

const NAMES = ['Alabama', 'Alaska', 'Arizona', 'Arkansas', 'California', 'Colorado', 'Connecticut', 'Delaware', 'District of Columbia', 'Florida', 'Georgia', 'Hawaii', 'Idaho', 'Illinois', 'Indiana', 'Iowa', 'Kansas', 'Kentucky', 'Louisiana', 'Maine', 'Maryland', 'Massachusetts', 'Michigan', 'Minnesota', 'Mississippi', 'Missouri', 'Montana', 'Nebraska', 'Nevada', 'New Hampshire', 'New Jersey', 'New Mexico', 'New York', 'North Carolina', 'North Dakota', 'Ohio', 'Oklahoma', 'Oregon', 'Pennsylvania', 'Rhode Island', 'South Carolina', 'South Dakota', 'Tennessee', 'Texas', 'Utah', 'Vermont', 'Virginia', 'Washington', 'West Virginia', 'Wisconsin', 'Wyoming'];
const months = []; for (let y = 2016; y <= 2026; y++) for (let m = 1; m <= 12; m++) if (y < 2026 || m <= 10) months.push(`${y}-${String(m).padStart(2, '0')}`);
// each state sits at 4.0 in 2017-19 and at 4.0 + gap now
function fake(gapOf, drop = []) {
  return { months, states: NAMES.map((name, k) => ({ abbr: String(k), name, ur: months.map((m, i) => (i === months.length - 1 ? (drop.includes(name) ? null : +(4 + gapOf(name, k)).toFixed(2)) : 4)) })) };
}

test('counts use the map rule: more than 0.1 point either way', () => {
  const c = stateCounts(fake((n, k) => (k % 3 === 0 ? 0.11 : k % 3 === 1 ? -0.5 : 0.1)));
  assert.equal(c.month, '2026-10');
  assert.equal(c.above + c.below + c.near, 51);
  assert.equal(c.near, 17); // exactly +0.1 is "within"
});

test('fits X and Bluesky even with the longest names, and keeps the caveat', () => {
  const long = ['District of Columbia', 'North Carolina', 'Massachusetts'];
  const p = buildPost(fake((n) => (long.includes(n) ? 2 - long.indexOf(n) * 0.1 : -0.3)));
  assert.ok(p, 'post built');
  assert.ok(xLength(p.text) <= 280 && bskyLength(p.text) <= 300, `${xLength(p.text)} / ${bskyLength(p.text)}`);
  assert.match(p.text, /Those were strong years/);
  assert.match(p.text, /pre-pandemic average \(2017–19\)/);
  assert.doesNotMatch(p.text, /normal/i);
  assert.match(p.text, /jobs\.secondorderdata\.com$/);
  assert.deepEqual(lintHits(p.text + p.alt), []);
});

test('no post when a state is missing', () => {
  assert.equal(buildPost(fake(() => 0.5, ['Texas'])), null);
});

test('good months post too (no bias toward bad news)', () => {
  const one = buildPost(fake((n) => (n === 'Ohio' ? 1 : -1)));
  assert.match(one.text, /in 1 of 50 states plus DC, below in 50\./);
  assert.match(one.text, /Furthest above: Ohio \+1\.0 pts\./);
  const none = buildPost(fake(() => -1));
  assert.match(none.text, /in none of the 50 states or DC, below in 51\./);
  assert.doesNotMatch(none.text, /Furthest above/);
});

test('X counts the bare site address as a 23-character link', () => {
  assert.equal(xLength('a jobs.secondorderdata.com'), 2 + 23);
});
