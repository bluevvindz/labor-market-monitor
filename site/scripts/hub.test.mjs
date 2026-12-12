// node --test site/scripts/hub.test.mjs : the hub feed's stat (audit 18): BLS units, period in the label
import test from 'node:test';
import assert from 'node:assert/strict';

// hub.json.js imports astro-only data at module load; test the pure builder through a tiny shim
process.env.LMM_DATA_DIR = process.env.LMM_DATA_DIR || '/nonexistent';
const { statFor } = await import('../src/pages/hub.json.js');

test('May-Oct 2026: 3.3 hires and 1.1 layoffs per 100 jobs vs 3.8 and 1.2', () => {
  const s = statFor({ v: 3.3, through: '2026-10-01' }, { v: 1.07, through: '2026-10-01' }, 3.8, 1.22);
  assert.equal(s.value, '3.3');
  assert.match(s.label, /^hires per 100 payroll jobs a month, six months to October 2026, below the 2017-19 average of 3\.8\. Layoffs and discharges: 1\.1 per 100, below the 2017-19 average of 1\.2\.$/);
  assert.ok(s.label.toLowerCase().includes(s.period_label.toLowerCase()));
  assert.equal(s.period_end, '2026-10-31');
  // events, not people or jobs filled
  assert.doesNotMatch(s.label, /new hires|of workers|people|jobs filled/);
});

test('mismatched months or missing normals publish no stat', () => {
  assert.equal(statFor({ v: 3.3, through: '2026-10-01' }, { v: 1.1, through: '2026-09-01' }, 3.8, 1.2), null);
  assert.equal(statFor({ v: 3.3, through: '2026-10-01' }, { v: 1.1, through: '2026-10-01' }, undefined, 1.2), null);
  assert.equal(statFor(null, null, 3.8, 1.2), null);
});
