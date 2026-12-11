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
    bottom: [...have].sort((a, b) => a.gap - b.gap).slice(0, 3).filter((g) => g.gap < -EPS),
  };
}

// The post itself. Returns null when the data can't support every sentence (the poster then skips).
export function buildPost(D) {
  const c = stateCounts(D);
  if (!c || c.states.length !== 51 || c.missing.length > 0) return null;
  const when = label(c.month);
  const mon = when.split(' ')[0];
  // Same facts and 0.1-point rule as the map headline, stated outright, in fewer characters.
  // Never "normal": the baseline is named by its years, and the next sentence says it was pre-pandemic and low.
  const count = c.above === 51 ? 'all 50 states and DC' : c.above === 0 ? 'none of the 50 states or DC' : `${c.above} of the 50 states and DC`;
  const s1 = `${when}: unemployment was above its 2017–19 average in ${count}, below in ${c.below}, within 0.1 pt in ${c.near}.`;
  // both ends every month, so a post never picks only the bad (or only the good) news
  // the extreme at one decimal, naming every state that shares it (two at most), so a tie at the
  // shown precision never makes one state look singular
  const r1 = (v) => Math.round(v * 10) / 10;
  const ext = (xs) => { if (!xs.length) return null; const v = r1(xs[0].gap), at = xs.filter((g) => r1(g.gap) === v);
    return at.length > 2 ? null : { names: at.map((g) => g.name).join(' and '), v }; };
  const hi = ext([...c.top3, ...c.states.filter((g) => g.gap != null && g.gap > EPS && !c.top3.includes(g))].sort((x, y) => y.gap - x.gap));
  const lo = ext(c.states.filter((g) => g.gap != null && g.gap < -EPS).sort((x, y) => x.gap - y.gap));
  const s2 = hi && lo ? `Range: ${lo.names} ${signed(lo.v)} pts to ${hi.names} ${signed(hi.v)}.`
    : hi ? `Furthest above: ${hi.names} ${signed(hi.v)} pts.` : lo ? `Furthest below: ${lo.names} ${signed(lo.v)} pts.` : null;
  // plain facts only: the baseline was a low-unemployment stretch, and the newest month will be revised
  const AP = { January: 'Jan.', February: 'Feb.', August: 'Aug.', September: 'Sept.', October: 'Oct.', November: 'Nov.', December: 'Dec.' };
  const s3 = `Pre-pandemic 2017–19 unemployment was unusually low. BLS; ${AP[mon] || mon} preliminary.`;
  const make = (withS2) => [s1, [withS2 ? s2 : null, s3].filter(Boolean).join(' '), SITE_TEXT].join('\n\n');
  // long state names can push past the limits: drop the named states rather than the caveat
  const text = [make(!!s2), make(false)].find((t) => xLength(t) <= 280 && bskyLength(t) <= 300);
  if (!text) return null;
  const alt = `US map of the 50 states and DC, colored by how far each state's unemployment rate in ${when} is from its own 2017 to 2019 average. `
    + `${c.above} are higher by more than 0.1 point, ${c.below} lower by more than 0.1 point and ${c.near} within 0.1 point.`
    + `${hi ? ` Furthest above: ${hi.names} ${signed(hi.v)} points.` : ''}${lo ? ` Furthest below: ${lo.names} ${signed(lo.v)} points.` : ''} Source: BLS, ${when} preliminary.`;
  return { key: `state-unemployment-${c.month}`, month: c.month, month_label: when, above: c.above, below: c.below, near: c.near, missing: c.missing,
    top3: c.top3.map((g) => ({ name: g.name, gap: r1(g.gap) })), bottom: c.bottom.map((g) => ({ name: g.name, gap: r1(g.gap) })), text, alt, url: SITE };
}

// X counts any URL as 23 characters; Bluesky counts graphemes and allows 300.
export const xLength = (text) => [...text.replace(/(?:https?:\/\/)?[a-z0-9.-]+\.com\S*/gi, 'x'.repeat(23))].length;
export const bskyLength = (text) => [...new Intl.Segmenter('en', { granularity: 'grapheme' }).segment(text)].length;
