// Automatic social post for a new month of state unemployment data (X and Bluesky).
// Run by .github/workflows/social.yml after site.yml deploys. Two steps:
//
//   node scripts/social-post.mjs check     wait until the live site serves this deploy, re-check the
//                                          post against the live map data, look up the ledger;
//                                          writes post.json + states.json to $OUT and sets outputs
//   node scripts/social-post.mjs publish   dry-run: open the ledger issue with the would-be post;
//                                          on: post to each platform not yet posted, log it there
//
// Safety rules (each one is a check below, not a convention):
// - SOCIAL_POSTING repo variable: "off" stops everything (kill switch); "on" posts; anything else,
//   including unset, is a dry run that only writes the issue.
// - The text comes only from /social/post.json, which the build writes from the map's own numbers
//   (src/lib/social.js). Nothing is written here.
// - Posts only once the live site serves the build that dispatched this run, and only if a second
//   count from the live /data/states.json agrees with the post.
// - One post per data month per platform. The ledger is a GitHub issue per month (label
//   social-post); a platform with a "posted" marker there is never posted again. A platform that
//   failed 3 times for a month is left alone, and the issue says so.
// - Never posts a month more than ~3 months old (e.g. the first run after switching on late).
import fs from 'node:fs';
import crypto from 'node:crypto';
import path from 'node:path';
import { stateCounts } from '../src/lib/social.js';

// the site's copy-lint rules (copy-lint-rules.json) apply to posts too
const RULES = JSON.parse(fs.readFileSync(new URL('./copy-lint-rules.json', import.meta.url), 'utf8')).rules;
export const lintHits = (t) => RULES.flatMap((r) => [...t.matchAll(new RegExp(r.pattern, 'gi'))].map((m) => `${r.id} "${m[0]}"`));

const env = process.env;
const MODE = (env.SOCIAL_POSTING || '').trim().toLowerCase() === 'on' ? 'on' : (env.SOCIAL_POSTING || '').trim().toLowerCase() === 'off' ? 'off' : 'dry-run';
const SITE = (env.SOCIAL_SITE || 'https://jobs.secondorderdata.com').replace(/\/$/, '');
const OUT = env.OUT || '/tmp/social';
const REPO = env.REPO;
const MAX_FAILS = 3;
const LABEL = 'social-post';
const log = (...a) => console.log(...a);
// a platform without its secrets is skipped quietly (not a failure), so either can be set up alone
const SECRETS = { x: ['X_API_KEY', 'X_API_SECRET', 'X_ACCESS_TOKEN', 'X_ACCESS_SECRET'], bsky: ['BSKY_HANDLE', 'BSKY_APP_PASSWORD'] };
const ready = (p) => (env[`HAS_${p.toUpperCase()}`] != null ? env[`HAS_${p.toUpperCase()}`] === 'true' : SECRETS[p].every((k) => env[k]));
const setOutput = (k, v) => env.GITHUB_OUTPUT && fs.appendFileSync(env.GITHUB_OUTPUT, `${k}=${v}\n`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---- GitHub issue ledger ---------------------------------------------------------------------
async function gh(method, url, body) {
  const r = await fetch(`${env.GITHUB_API_URL || 'https://api.github.com'}/${url}`, { method, headers: { Authorization: `Bearer ${env.GH_TOKEN}`, Accept: 'application/vnd.github+json', 'User-Agent': 'lmm-social' }, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok && r.status !== 422) throw new Error(`GitHub ${method} ${url}: ${r.status} ${await r.text()}`);
  return r.status === 204 ? null : r.json();
}
const titleOf = (key) => `Social post: ${key}`;
async function findIssue(key) {
  for (let page = 1; page <= 5; page++) {
    const xs = await gh('GET', `repos/${REPO}/issues?labels=${LABEL}&state=all&per_page=100&page=${page}`);
    const hit = xs.find((i) => i.title === titleOf(key));
    if (hit || xs.length < 100) return hit || null;
  }
  return null;
}
async function ledger(issue) {
  if (!issue) return { posted: {}, fails: {} };
  const comments = await gh('GET', `repos/${REPO}/issues/${issue.number}/comments?per_page=100`);
  const posted = {}, fails = {};
  for (const c of comments) {
    // only this workflow's own comments count (github-actions bot), so nobody can fake a marker
    if (c.user?.login !== 'github-actions[bot]') continue;
    for (const m of c.body.matchAll(/<!-- social:(x|bsky):(posted|failed) -->/g)) m[2] === 'posted' ? (posted[m[1]] = true) : (fails[m[1]] = (fails[m[1]] || 0) + 1);
  }
  return { posted, fails };
}

// ---- check -----------------------------------------------------------------------------------
async function getJson(url) {
  const r = await fetch(`${url}?v=${Date.now()}`, { headers: { 'Cache-Control': 'no-cache' } });
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  return r.json();
}
async function check() {
  if (MODE === 'off') { log('SOCIAL_POSTING=off: nothing to do.'); return setOutput('go', 'false'); }
  // 1. the live site must serve the build that dispatched us (Pages can take a few minutes)
  let post;
  for (let i = 0; i < 40; i++) {
    try { post = await getJson(`${SITE}/social/post.json`); } catch (e) { log(`waiting: ${e.message}`); }
    if (post && (!env.EXPECT_BUILD || String(post.build) === String(env.EXPECT_BUILD))) break;
    log(`live build ${post?.build} != expected ${env.EXPECT_BUILD}; waiting 30s`);
    post = null; await sleep(30000);
  }
  if (!post) throw new Error(`the live site never served build ${env.EXPECT_BUILD}: not posting`);
  const home = await fetch(`${SITE}/`); if (!home.ok) throw new Error(`live homepage HTTP ${home.status}: not posting`);
  if (!post.key) { log(`no post this build: ${post.reason}`); return setOutput('go', 'false'); }

  // 2. a second count from the live map data must agree with the post, number for number
  const D = await getJson(`${SITE}/data/states.json`);
  const c = stateCounts(D);
  const same = c && c.month === post.month && c.above === post.above && c.below === post.below && c.near === post.near
    && c.top3.every((g, i) => g.name === post.top3[i]?.name && Math.round(g.gap * 10) / 10 === post.top3[i]?.gap);
  if (!same) throw new Error(`live map data disagrees with the post (${JSON.stringify({ month: c?.month, above: c?.above, below: c?.below, near: c?.near })}): not posting`);
  const hits = lintHits(`${post.text}\n${post.alt}`);
  if (hits.length) throw new Error(`copy lint: ${hits.join('; ')}: not posting`);
  if (post.x_length > 280 || post.bsky_length > 300) throw new Error(`post too long (X ${post.x_length}, Bluesky ${post.bsky_length})`);

  // 3. too old to announce as news
  const ageDays = (Date.now() - Date.parse(`${post.month}-01T00:00:00Z`)) / 864e5;
  if (ageDays > 92) { log(`${post.key} is ${Math.round(ageDays)} days old: not posting.`); return setOutput('go', 'false'); }

  // 4. the ledger: what's done for this month already
  const issue = await findIssue(post.key);
  const { posted, fails } = await ledger(issue);
  const todo = ['x', 'bsky'].filter((p) => !posted[p] && (fails[p] || 0) < MAX_FAILS && (MODE !== 'on' || ready(p)));
  if (MODE === 'dry-run' && issue) { log(`dry run: issue #${issue.number} already shows ${post.key}.`); return setOutput('go', 'false'); }
  if (MODE === 'on' && !todo.length) { log(`${post.key}: nothing to post (already posted, 3 failures, or no secrets set): ${JSON.stringify({ posted, fails })}`); return setOutput('go', 'false'); }
  fs.mkdirSync(OUT, { recursive: true });
  fs.writeFileSync(path.join(OUT, 'post.json'), JSON.stringify(post));
  fs.writeFileSync(path.join(OUT, 'states.json'), JSON.stringify(D));
  log(`${post.key}: ${MODE}, to do: ${todo.join(', ')}`);
  setOutput('go', 'true');
}

// ---- X (OAuth 1.0a user context; API v2) ------------------------------------------------------
const pct = (s) => encodeURIComponent(s).replace(/[!'()*]/g, (ch) => `%${ch.charCodeAt(0).toString(16).toUpperCase()}`);
function oauth(method, url) {
  // JSON bodies are not part of the OAuth 1.0a signature, so only the oauth_* params are signed
  const o = { oauth_consumer_key: env.X_API_KEY, oauth_nonce: crypto.randomBytes(16).toString('hex'), oauth_signature_method: 'HMAC-SHA1', oauth_timestamp: String(Math.floor(Date.now() / 1000)), oauth_token: env.X_ACCESS_TOKEN, oauth_version: '1.0' };
  const base = [method, pct(url), pct(Object.keys(o).sort().map((k) => `${pct(k)}=${pct(o[k])}`).join('&'))].join('&');
  o.oauth_signature = crypto.createHmac('sha1', `${pct(env.X_API_SECRET)}&${pct(env.X_ACCESS_SECRET)}`).update(base).digest('base64');
  return 'OAuth ' + Object.keys(o).sort().map((k) => `${pct(k)}="${pct(o[k])}"`).join(', ');
}
async function xCall(url, body) {
  const r = await fetch(url, { method: 'POST', headers: { Authorization: oauth('POST', url), 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok || j.errors?.length && !j.data) throw new Error(`X ${new URL(url).pathname}: ${r.status} ${JSON.stringify(j).slice(0, 300)}`);
  return j;
}
async function postX(post, img) {
  const up = await xCall('https://api.x.com/2/media/upload', { media: fs.readFileSync(img).toString('base64'), media_category: 'tweet_image' });
  const id = up.data.id;
  try { await xCall('https://api.x.com/2/media/metadata', { id, metadata: { alt_text: { text: post.alt.slice(0, 1000) } } }); }
  catch (e) { log(`alt text not set on X (posting anyway): ${e.message}`); }
  const t = await xCall('https://api.x.com/2/tweets', { text: post.text, media: { media_ids: [id] } });
  return `https://x.com/i/status/${t.data.id}`;
}

// ---- Bluesky (AT Protocol, app password) ------------------------------------------------------
async function bsky(pathname, { token, body, raw, type } = {}) {
  const r = await fetch(`https://bsky.social/xrpc/${pathname}`, { method: 'POST', headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), 'Content-Type': type || 'application/json' }, body: raw || JSON.stringify(body) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(`Bluesky ${pathname}: ${r.status} ${JSON.stringify(j).slice(0, 300)}`);
  return j;
}
async function postBsky(post, img) {
  const s = await bsky('com.atproto.server.createSession', { body: { identifier: env.BSKY_HANDLE, password: env.BSKY_APP_PASSWORD } });
  const bytes = fs.readFileSync(img);
  if (bytes.length > 976_000) throw new Error(`image is ${bytes.length} bytes; Bluesky allows about 976 KB`);
  const blob = (await bsky('com.atproto.repo.uploadBlob', { token: s.accessJwt, raw: bytes, type: img.endsWith('.jpg') ? 'image/jpeg' : 'image/png' })).blob;
  // the bare site address in the text becomes a link (facet offsets are UTF-8 bytes)
  const enc = new TextEncoder(), label = post.url.replace(/^https?:\/\//, '').replace(/\/$/, '');
  const at = post.text.lastIndexOf(label);
  const facets = at < 0 ? [] : [{ index: { byteStart: enc.encode(post.text.slice(0, at)).length, byteEnd: enc.encode(post.text.slice(0, at + label.length)).length }, features: [{ $type: 'app.bsky.richtext.facet#link', uri: post.url }] }];
  const rec = await bsky('com.atproto.repo.createRecord', { token: s.accessJwt, body: { repo: s.did, collection: 'app.bsky.feed.post', record: {
    $type: 'app.bsky.feed.post', text: post.text, facets, langs: ['en'], createdAt: new Date().toISOString(),
    embed: { $type: 'app.bsky.embed.images', images: [{ image: blob, alt: post.alt, aspectRatio: { width: 1200, height: 675 } }] } } } });
  return `https://bsky.app/profile/${s.handle}/post/${rec.uri.split('/').pop()}`;
}

// ---- publish ---------------------------------------------------------------------------------
async function publish() {
  const post = JSON.parse(fs.readFileSync(path.join(OUT, 'post.json'), 'utf8'));
  const img = env.CARD || path.join(OUT, 'card.jpg');
  await gh('POST', `repos/${REPO}/labels`, { name: LABEL, color: '1d76db' }); // 422 if it exists
  let issue = await findIssue(post.key);
  const body = [`Automatic post for **${post.month_label}** state unemployment (mode: **${MODE}**).`, '', 'Text, exactly as it goes out:', '', '```', post.text, '```',
    `Characters: X ${post.x_length}/280, Bluesky ${post.bsky_length}/300.`, '', `Image alt text: ${post.alt}`, '',
    `Image: the \`social-card\` artifact of ${env.RUN_URL}.`, '',
    'Every number above was re-counted from the live map data before this was written. To stop all posting, set the repo variable `SOCIAL_POSTING` to `off`; to switch posting on, set it to `on`.'].join('\n');
  if (!issue) issue = await gh('POST', `repos/${REPO}/issues`, { title: titleOf(post.key), body, labels: [LABEL] });
  log(`ledger issue #${issue.number}`);
  if (MODE !== 'on') return log('dry run: nothing posted.');
  const { posted, fails } = await ledger(issue);
  const done = [], failed = [];
  for (const [p, fn, name] of [['x', postX, 'X'], ['bsky', postBsky, 'Bluesky']]) {
    if (posted[p] || (fails[p] || 0) >= MAX_FAILS) continue;
    if (!ready(p)) { log(`${name}: secrets not set, skipped`); continue; }
    try { const url = await fn(post, img); done.push(`${name}: ${url}`); await gh('POST', `repos/${REPO}/issues/${issue.number}/comments`, { body: `Posted to ${name}: ${url}\n<!-- social:${p}:posted -->` }); }
    catch (e) {
      const n = (fails[p] || 0) + 1; failed.push(name);
      await gh('POST', `repos/${REPO}/issues/${issue.number}/comments`, { body: `${name} post failed (${n} of ${MAX_FAILS}${n >= MAX_FAILS ? '; no more tries for this month' : '; the next deploy retries'}): ${e.message.replace(/(Bearer|oauth_\w+=)\S+/g, '$1***')}\n${env.RUN_URL}\n<!-- social:${p}:failed -->` });
    }
  }
  const after = await ledger(issue);
  if (after.posted.x && after.posted.bsky) await gh('PATCH', `repos/${REPO}/issues/${issue.number}`, { state: 'closed' });
  log(done.join('\n') || 'nothing posted');
  if (failed.length) { console.error(`failed: ${failed.join(', ')}`); process.exitCode = 1; }
}

const cmd = process.argv[2];
if (cmd) await (cmd === 'check' ? check() : cmd === 'publish' ? publish() : Promise.reject(new Error('usage: social-post.mjs check|publish')));
