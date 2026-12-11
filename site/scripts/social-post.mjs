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
// - SOCIAL_POSTING repo variable: "off" stops everything (kill switch; it is read when a run starts,
//   so to stop a run already waiting for a deploy, cancel it in Actions); "on" posts; anything else,
//   including unset, is a dry run that only writes the issue.
// - The text comes only from /social/post.json, which the build writes from the map's own numbers
//   (src/lib/social.js). Nothing is written here.
// - Posts only once the live site serves the build that dispatched this run, only if the live map
//   data rebuilds exactly the same text, and only if a recount from the published state table
//   (data branch, no shared code) gives the same counts.
// - One post per data month per platform. The ledger is a GitHub issue per month (label
//   social-post); a platform with a "posted" marker there is never posted again. A platform that
//   failed 3 times for a month is left alone, and the issue says so. A marker is written before
//   anything is sent, so a run that dies mid-post, or a post whose answer never came back, is
//   never retried automatically ("uncertain": check the account by hand).
// - Never posts a month more than ~3 months old (e.g. the first run after switching on late).
import fs from 'node:fs';
import crypto from 'node:crypto';
import path from 'node:path';
import { stateCounts, buildPost } from '../src/lib/social.js';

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
async function gh(method, url, body, { ok422 = false } = {}) {
  const r = await fetch(`${env.GITHUB_API_URL || 'https://api.github.com'}/${url}`, { method, headers: { Authorization: `Bearer ${env.GH_TOKEN}`, Accept: 'application/vnd.github+json', 'User-Agent': 'lmm-social' }, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok && !(ok422 && r.status === 422)) throw new Error(`GitHub ${method} ${url}: ${r.status} ${await r.text()}`);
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
  if (!issue) return { posted: {}, fails: {}, unsure: {} };
  const comments = await gh('GET', `repos/${REPO}/issues/${issue.number}/comments?per_page=100`);
  const posted = {}, fails = {}, unsure = {}, tries = {};
  for (const c of comments) {
    // only this workflow's own comments count (github-actions bot), so nobody can fake a marker
    if (c.user?.login !== 'github-actions[bot]') continue;
    for (const m of c.body.matchAll(/<!-- social:(x|bsky):(attempt|posted|failed|uncertain) -->/g)) {
      const [, p, k] = m;
      if (k === 'attempt') tries[p] = (tries[p] || 0) + 1;
      else if (k === 'posted') posted[p] = true;
      else if (k === 'failed') fails[p] = (fails[p] || 0) + 1;
      else unsure[p] = true;
    }
  }
  // an attempt with no outcome (the run died, or the outcome comment didn't save) may have posted:
  // treat it like "uncertain", which is never retried automatically
  for (const p of Object.keys(tries)) if (tries[p] > (fails[p] || 0) + (posted[p] ? 1 : 0) + (unsure[p] ? 1 : 0)) unsure[p] = true;
  return { posted, fails, unsure };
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
  // the text itself, not only the counts, must be what the live data produces
  const again = buildPost(D);
  if (!again || again.text !== post.text || again.alt !== post.alt) throw new Error('the post text is not what the live map data produces: not posting');
  // and a recount that shares no code with the site: the published state table on the data branch,
  // unrounded, each state's 36 months of 2017-19
  const pub = await getJson(env.SOCIAL_DATA_URL || `https://raw.githubusercontent.com/${REPO}/data/public/v1/state_monthly.json`);
  const by = new Map();
  for (const r of pub.data) if (r.unemployment_rate != null) { if (!by.has(r.abbr)) by.set(r.abbr, []); by.get(r.abbr).push([String(r.month).slice(0, 7), Number(r.unemployment_rate)]); }
  const tally = { above: 0, below: 0, near: 0 };
  for (const xs of by.values()) {
    const base = xs.filter(([m]) => m >= '2017-01' && m <= '2019-12'), now = xs.find(([m]) => m === post.month);
    if (base.length !== 36 || !now) continue;
    const g = now[1] - base.reduce((t, [, v]) => t + v, 0) / 36;
    g > 0.1 ? tally.above++ : g < -0.1 ? tally.below++ : tally.near++;
  }
  if (tally.above !== post.above || tally.below !== post.below || tally.near !== post.near) throw new Error(`published data recount ${JSON.stringify(tally)} disagrees with the post: not posting`);
  if (!same) throw new Error(`live map data disagrees with the post (${JSON.stringify({ month: c?.month, above: c?.above, below: c?.below, near: c?.near })}): not posting`);
  const hits = lintHits(`${post.text}\n${post.alt}`);
  if (hits.length) throw new Error(`copy lint: ${hits.join('; ')}: not posting`);
  if (post.x_length > 280 || post.bsky_length > 300) throw new Error(`post too long (X ${post.x_length}, Bluesky ${post.bsky_length})`);

  // 3. too old to announce as news
  const ageDays = (Date.now() - Date.parse(`${post.month}-01T00:00:00Z`)) / 864e5;
  if (ageDays > 92) { log(`${post.key} is ${Math.round(ageDays)} days old: not posting.`); return setOutput('go', 'false'); }

  // 4. the ledger: what's done for this month already
  const issue = await findIssue(post.key);
  const { posted, fails, unsure } = await ledger(issue);
  const todo = ['x', 'bsky'].filter((p) => !posted[p] && !unsure[p] && (fails[p] || 0) < MAX_FAILS && (MODE !== 'on' || ready(p)));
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
async function postX(post, img, st) {
  const up = await xCall('https://api.x.com/2/media/upload', { media: fs.readFileSync(img).toString('base64'), media_category: 'tweet_image' });
  const id = up.data.id;
  try { await xCall('https://api.x.com/2/media/metadata', { id, metadata: { alt_text: { text: post.alt.slice(0, 1000) } } }); }
  catch (e) { log(`alt text not set on X (posting anyway): ${e.message}`); }
  st.sent = true;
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
async function postBsky(post, img, st) {
  const s = await bsky('com.atproto.server.createSession', { body: { identifier: env.BSKY_HANDLE, password: env.BSKY_APP_PASSWORD } });
  const bytes = fs.readFileSync(img);
  if (bytes.length > 976_000) throw new Error(`image is ${bytes.length} bytes; Bluesky allows about 976 KB`);
  const blob = (await bsky('com.atproto.repo.uploadBlob', { token: s.accessJwt, raw: bytes, type: img.endsWith('.jpg') ? 'image/jpeg' : 'image/png' })).blob;
  // the bare site address in the text becomes a link (facet offsets are UTF-8 bytes)
  const enc = new TextEncoder(), label = post.url.replace(/^https?:\/\//, '').replace(/\/$/, '');
  const at = post.text.lastIndexOf(label);
  const facets = at < 0 ? [] : [{ index: { byteStart: enc.encode(post.text.slice(0, at)).length, byteEnd: enc.encode(post.text.slice(0, at + label.length)).length }, features: [{ $type: 'app.bsky.richtext.facet#link', uri: post.url }] }];
  st.sent = true;
  const rec = await bsky('com.atproto.repo.createRecord', { token: s.accessJwt, body: { repo: s.did, collection: 'app.bsky.feed.post', record: {
    $type: 'app.bsky.feed.post', text: post.text, facets, langs: ['en'], createdAt: new Date().toISOString(),
    embed: { $type: 'app.bsky.embed.images', images: [{ image: blob, alt: post.alt, aspectRatio: { width: 1200, height: 675 } }] } } } });
  return `https://bsky.app/profile/${s.handle}/post/${rec.uri.split('/').pop()}`;
}

// ---- publish ---------------------------------------------------------------------------------
async function publish() {
  const post = JSON.parse(fs.readFileSync(path.join(OUT, 'post.json'), 'utf8'));
  const img = env.CARD || path.join(OUT, 'card.jpg');
  await gh('POST', `repos/${REPO}/labels`, { name: LABEL, color: '1d76db' }, { ok422: true }); // 422: it exists
  let issue = await findIssue(post.key);
  const body = [`Automatic post for **${post.month_label}** state unemployment (mode: **${MODE}**).`, '', 'Text, exactly as it goes out:', '', '```', post.text, '```',
    `Characters: X ${post.x_length}/280, Bluesky ${post.bsky_length}/300.`, '', `Image alt text: ${post.alt}`, '',
    `Image: the \`social-card\` artifact of ${env.RUN_URL}.`, '',
    'Every number above was re-counted from the live map data before this was written. To stop all posting, set the repo variable `SOCIAL_POSTING` to `off`; to switch posting on, set it to `on`.'].join('\n');
  if (!issue) issue = await gh('POST', `repos/${REPO}/issues`, { title: titleOf(post.key), body, labels: [LABEL] });
  log(`ledger issue #${issue.number}`);
  if (MODE !== 'on') return log('dry run: nothing posted.');
  const { posted, fails, unsure } = await ledger(issue);
  const done = [], failed = [];
  const note = (body) => gh('POST', `repos/${REPO}/issues/${issue.number}/comments`, { body });
  const clean = (m) => m.replace(/(Bearer|oauth_\w+=)\S+/g, '$1***');
  for (const [p, fn, name] of [['x', postX, 'X'], ['bsky', postBsky, 'Bluesky']]) {
    if (posted[p] || unsure[p] || (fails[p] || 0) >= MAX_FAILS) continue;
    if (!ready(p)) { log(`${name}: secrets not set, skipped`); continue; }
    // written before anything is sent: if this run dies mid-post, the month is never posted again
    await note(`Posting to ${name}: ${env.RUN_URL}\n<!-- social:${p}:attempt -->`);
    const st = { sent: false };
    try {
      const url = await fn(post, img, st);
      done.push(`${name}: ${url}`);
      await note(`Posted to ${name}: ${url}\n<!-- social:${p}:posted -->`);
    } catch (e) {
      failed.push(name);
      if (st.sent) {
        // the create request went out but the answer was an error or never came: it may be live
        await note(`${name} post may or may not have gone out (${clean(e.message)}). Check the account; it won't be retried for this month. To allow a retry, delete this comment and the "Posting to" one above it.\n${env.RUN_URL}\n<!-- social:${p}:uncertain -->`);
      } else {
        const n = (fails[p] || 0) + 1;
        await note(`${name} post failed before anything was sent (${n} of ${MAX_FAILS}${n >= MAX_FAILS ? '; no more tries for this month' : '; the next deploy retries'}): ${clean(e.message)}\n${env.RUN_URL}\n<!-- social:${p}:failed -->`);
      }
    }
  }
  const after = await ledger(issue);
  if ((after.posted.x || after.unsure.x) && (after.posted.bsky || after.unsure.bsky)) await gh('PATCH', `repos/${REPO}/issues/${issue.number}`, { state: 'closed' });
  log(done.join('\n') || 'nothing posted');
  if (failed.length) { console.error(`failed: ${failed.join(', ')}`); process.exitCode = 1; }
}

const cmd = process.argv[2];
if (cmd) await (cmd === 'check' ? check() : cmd === 'publish' ? publish() : Promise.reject(new Error('usage: social-post.mjs check|publish')));
