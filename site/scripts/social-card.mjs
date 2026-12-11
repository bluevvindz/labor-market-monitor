// Renders the image for the automatic social post: the state unemployment map for the post's month.
//   node scripts/social-card.mjs <states.json> <post.json> <out.png>
// Inputs are the live site's /data/states.json and /social/post.json, so the picture shows exactly
// what the site shows. Every word on it is either fixed (and true whatever the data) or a number
// computed here by the same rules as the post (src/lib/social.js). The URL sits in the footer:
// most people who see a shared image never open the link.
// Needs playwright (installed by .github/workflows/social.yml, not a site dependency).
import fs from 'node:fs';
import { createRequire } from 'node:module';
import { stateCounts } from '../src/lib/social.js';

const [statesFile, postFile, out] = process.argv.slice(2);
if (!out) { console.error('usage: social-card.mjs <states.json> <post.json> <out.png>'); process.exit(2); }
const req = createRequire(import.meta.url);
const { feature } = req('topojson-client');
const { geoPath } = req('d3-geo');
const topo = JSON.parse(fs.readFileSync(req.resolve('us-atlas/states-albers-10m.json'), 'utf8'));
const D = JSON.parse(fs.readFileSync(statesFile, 'utf8'));
const P = JSON.parse(fs.readFileSync(postFile, 'utf8'));
const c = stateCounts(D);
if (!c || c.month !== P.month || c.above !== P.above || c.below !== P.below) {
  console.error(`card data disagrees with the post: ${JSON.stringify({ month: c?.month, above: c?.above, below: c?.below })} vs ${JSON.stringify({ month: P.month, above: P.above, below: P.below })}`);
  process.exit(1);
}

// FIPS -> state via the name in us-atlas; states.json keys by abbreviation and name
const byName = new Map(c.states.map((s) => [s.name, s]));
const geos = feature(topo, topo.objects.states).features.filter((g) => byName.has(g.properties.name));
const path = geoPath();

// stepped diverging scale, orange = above its 2017-19 average, teal = below (colour-blind safe), as on the site's share map
const BINS = [
  { lo: 1.0, c: '#a6501a', t: '+1.0 or more' },
  { lo: 0.5, c: '#dd8a3e', t: '+0.5 to <+1.0' },
  { lo: 0.1, c: '#f4c58f', t: '>+0.1 to <+0.5' },
  { lo: -0.1, c: '#e4e2dc', t: '−0.1 to +0.1' },
  { lo: -0.5, c: '#8cc9c1', t: '>−0.5 to <−0.1' },
  { lo: -1.0, c: '#3f9a90', t: '>−1.0 to −0.5' },
  { lo: -Infinity, c: '#0d5c55', t: '−1.0 or less' },
];
const bin = (d) => (d > 0.1 ? (d >= 1 ? BINS[0] : d >= 0.5 ? BINS[1] : BINS[2]) : d >= -0.1 ? BINS[3] : d > -0.5 ? BINS[4] : d > -1 ? BINS[5] : BINS[6]);
for (const b of BINS) b.n = c.states.filter((s) => s.gap != null && bin(s.gap) === b).length;
const sg = (v) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(1)}`;

const shapes = geos.map((g) => { const s = byName.get(g.properties.name); return `<path d="${path(g)}" fill="${s.gap == null ? '#fff' : bin(s.gap).c}"/>`; }).join('');
const borders = `<path d="${path({ type: 'GeometryCollection', geometries: geos.map((g) => g.geometry) })}" fill="none" stroke="#fff" stroke-width="0.9"/>`;
const labels = [...c.top3.slice(0, 2), ...c.bottom.slice(0, 2)].map((s) => { const g = geos.find((x) => x.properties.name === s.name); const [x, y] = path.centroid(g);
  // east of ~x=760 a label would run off the edge, so it reads leftward from the dot
  const e = x > 760;
  return `<circle cx="${x}" cy="${y}" r="3" fill="#111"/><text x="${e ? x - 7 : x + 7}" y="${y - 6}" text-anchor="${e ? 'end' : 'start'}" class="cn">${s.name} ${sg(s.gap)}</text>`; }).join('');
const esc = (t) => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const font = `data:font/woff2;base64,${fs.readFileSync(req.resolve('@fontsource-variable/schibsted-grotesk/files/schibsted-grotesk-latin-wght-normal.woff2')).toString('base64')}`;
const where = c.above === 51 ? 'all 50 states and DC' : c.above === 0 ? 'none of the 50 states or DC' : `${c.above} of the 50 states and DC`;
const rest = `It was below in ${c.below}, and within 0.1 point either way in ${c.near}.`;

const html = `<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{font-family:SG;src:url(${font});font-weight:400 900}
*{margin:0;box-sizing:border-box}body{width:1200px;height:675px;background:#fbfaf7;font-family:SG,sans-serif;color:#111;padding:34px 48px 0;position:relative;overflow:hidden}
.top{border-top:4px solid #111;padding-top:10px;display:flex;justify-content:space-between;font-size:15px;letter-spacing:.06em;text-transform:uppercase;font-weight:700}
.top span:last-child{font-weight:500;color:#555;letter-spacing:.02em;text-transform:none}
.row{display:flex;gap:30px;margin-top:18px}.left{width:390px}
h1{font-size:34px;hyphens:none;line-height:1.1;font-weight:800;letter-spacing:-.01em;margin-bottom:14px}
.dek{font-size:17px;line-height:1.42;color:#333}
.key{margin-top:20px;font-size:15px}.kt{font-weight:700;font-size:14px;margin-bottom:6px}.key div{display:flex;align-items:center;gap:10px;margin:5px 0}.key i{width:22px;height:14px;display:inline-block}.key b{width:26px;text-align:right}
.cn{font:700 17px SG;fill:#111;paint-order:stroke;stroke:#fbfaf7;stroke-width:4px}
.foot{position:absolute;left:48px;right:48px;bottom:22px;border-top:1px solid #bbb;padding-top:9px;display:flex;justify-content:space-between;gap:30px;font-size:13px;color:#444;line-height:1.4}
.foot b{color:#111;white-space:nowrap;font-size:19px}
</style></head><body>
<div class="top"><span>Second Order Data · Jobs</span><span>${esc(P.month_label)} · state unemployment</span></div>
<div class="row"><div class="left">
<h1>In ${where}, unemployment was above the state's 2017–19 average</h1>
<p class="dek">${rest} Each state's unemployment rate in ${esc(P.month_label)}, minus that same state's average for 2017 to 2019, in percentage points.</p>
<div class="key"><p class="kt">Points above or below the state's own 2017–19 average</p>${BINS.map((b) => `<div><i style="background:${b.c}"></i><b>${b.n}</b>${b.t}</div>`).join('')}</div>
</div>
<svg viewBox="-10 -20 990 640" width="700" height="452">${shapes}${borders}${labels}</svg></div>
<div class="foot"><span>Source: BLS Local Area Unemployment Statistics, seasonally adjusted; the newest month is preliminary. 2017 to 2019 (before the pandemic) had unusually low unemployment. State figures are estimates and can be off by a few tenths of a point.</span><b>jobs.secondorderdata.com</b></div>
</body></html>`;

const { chromium } = req('playwright');
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1200, height: 675 }, deviceScaleFactor: 1.5 });
await p.setContent(html);
await p.waitForTimeout(300);
await p.screenshot({ path: out, type: out.endsWith('.jpg') ? 'jpeg' : 'png', ...(out.endsWith('.jpg') ? { quality: 90 } : {}) });
await b.close();
console.log(`wrote ${out}: ${BINS.map((x) => `${x.t} ${x.n}`).join(', ')}`);
