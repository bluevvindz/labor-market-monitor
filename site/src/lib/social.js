// The automatic social post for a new month of state unemployment data (X and Bluesky).
//
// Every number and judging word is computed here from the same state series the homepage map uses
// (data/states.json: rates rounded to 2 decimals, each state's 2017-19 average over the months
// published, "higher" or "lower" only beyond 0.1 point), and the wording repeats the map headline
// and the homepage "What the data says now" sentence, so every claim in a post is one a visitor can
// find on the site. There is no free-form or AI-written text.
//
// The build publishes the result at /social/post.json. scripts/social/post.mjs reads it from the
// live site after a deploy and recomputes the counts from the live /data/states.json before posting
// (the producer of a number is never its only checker).
//
// Pure functions of a states.json-shaped object, so the build and the poster share the counting.

export const SITE = 'https://jobs.secondorderdata.com/';
// shown bare in the text (shorter on Bluesky); X links it and Bluesky gets a link facet over it
export const SITE_TEXT = 'jobs.secondorderdata.com';
const EPS = 0.1;

const label = (m) => new Date(`${m}-01T00:00:00Z`).toLocaleString('en-US', { month: 'long', year: 'numeric', timeZone: 'UTC' });
const signed = (v) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(1)}`;

// { months, states: [{ abbr, name, ur: [] }] } -> counts for the newest month with 48+ states
export function stateCounts(D) {
  const M = D.months, iOf = (m) => M.indexOf(m);
  const mean = (arr, a, b) => { let s = 0, k = 0; for (let i = iOf(a); i <= iOf(b); i++) if (arr[i] != null) { s += arr[i]; k++; } return k ? s / k : null; };
  let t = -1;
  for (let i = M.length - 1; i >= 0; i--) if (D.states.filter((s) => s.ur[i] != null).length >= 48) { t = i; break; }
  if (t < 0 || iOf('2017-01') < 0) return null;
  const gaps = D.states.map((s) => { const n = mean(s.ur, '2017-01', '2019-12'); return { abbr: s.abbr, name: s.name, ur: s.ur[t], norm: n, gap: s.ur[t] == null || n == null ? null : s.ur[t] - n }; });
  const have = gaps.filter((g) => g.gap != null);
  return {
    month: M[t],
    states: gaps,
    above: have.filter((g) => g.gap > EPS).length,
    below: have.filter((g) => g.gap < -EPS).length,
    near: have.filter((g) => Math.abs(g.gap) <= EPS).length,
    missing: gaps.filter((g) => g.gap == null).map((g) => g.name),
    top3: [...have].sort((a, b) => b.gap - a.gap).slice(0, 3).filter((g) => g.gap > EPS),
  };
}

// The post itself. Returns null when the data can't support every sentence (the poster then skips).
export function buildPost(D) {
  const c = stateCounts(D);
  if (!c || c.states.length !== 51 || c.missing.length > 0) return null;
  const when = label(c.month);
  // Same facts and thresholds as the map headline and the homepage sentence, in fewer characters.
  // "pre-pandemic average (2017–19)" is the site's agreed label; never "normal".
  const s1 = `${when}: unemployment was above its pre-pandemic average (2017–19) in ${c.above === 51 ? 'all 50 states plus DC' : c.above === 0 ? 'none of the 50 states or DC' : `${c.above} of 50 states plus DC`}, below in ${c.below || 'none'}.`;
  const lead = (n) => `Furthest above: ${c.top3.slice(0, n).map((g, i) => `${g.name} ${signed(g.gap)}${i ? '' : ' pts'}`).join(', ')}.`;
  // the site's own caveat (homepage source line): 2017-19 is a high bar
  const s3 = 'Those were strong years, so a little above isn\'t bad by itself. Data: BLS.';
  const make = (n) => [s1, n ? lead(n) : null, s3, SITE_TEXT].filter(Boolean).join('\n\n');
  // long state names can push past the limits: name fewer states rather than cut the caveat
  // good months post too: with fewer than three states above, it names fewer (or none)
  const n = [3, 2, 1, 0].filter((k) => k <= c.top3.length).find((k) => xLength(make(k)) <= 280 && bskyLength(make(k)) <= 300);
  if (n == null) return null;
  const text = make(n);
  const alt = `US map of the 50 states and DC, colored by how far each state's unemployment rate in ${when} is from its own 2017 to 2019 average. `
    + `${c.above} are higher, ${c.below} lower and ${c.near} within 0.1 point. Furthest above: ${c.top3.map((g) => `${g.name} ${signed(g.gap)} points`).join(', ')}. Source: BLS.`;
  return { key: `state-unemployment-${c.month}`, month: c.month, month_label: when, above: c.above, below: c.below, near: c.near, missing: c.missing,
    top3: c.top3.map((g) => ({ name: g.name, gap: Math.round(g.gap * 10) / 10 })), text, alt, url: SITE };
}

// X counts any URL as 23 characters; Bluesky counts graphemes and allows 300.
export const xLength = (text) => [...text.replace(/(?:https?:\/\/)?[a-z0-9.-]+\.com\S*/gi, 'x'.repeat(23))].length;
export const bskyLength = (text) => [...new Intl.Segmenter('en', { granularity: 'grapheme' }).segment(text)].length;
