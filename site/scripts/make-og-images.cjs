// Renders the 1200x630 social preview cards in public/og/. Run from site/: node scripts/make-og-images.cjs
// Text is deliberately free of numbers so the cards never go stale.
const { chromium } = require('playwright');
const path = require('path');
const font = 'file://' + require.resolve('@fontsource-variable/schibsted-grotesk/files/schibsted-grotesk-latin-wght-normal.woff2');
const cards = {
  home: ['Public data, updated on its own', 'Who is hiring, and who is cutting', 'US jobs by industry and era, from BLS data and Indeed job postings.'],
  industries: ['Industries', 'Every industry, every month since 2001', 'Hiring and layoffs against the 2017 to 2019 average, jobs against a year earlier. Compare any two.'],
  ai: ['Your job and AI', 'How exposed is your job to AI?', 'Look up any occupation: its AI exposure score, how many people do it, and what it pays.'],
  places: ['States', 'Every state, every month since 2000', 'Unemployment, layoffs and hiring against each state\'s own 2017 to 2019 average, plus job postings.'],
  young: ['Young workers', 'Is the gap between young and older workers growing?', 'Unemployment for 20 to 24 year olds against 25 to 54 year olds, era by era since 1990.'],
  data: ['Data', 'Data dates and downloads', 'How current each source is, and every dataset as CSV and JSON.'],
};
const html = ([eyebrow, title, sub]) => `<!doctype html><html><head><style>
@font-face{font-family:SG;src:url(${font}) format('woff2');font-weight:400 900}
*{margin:0;box-sizing:border-box}
body{width:1200px;height:630px;background:#e9e6e1;font-family:SG,sans-serif;color:#141210;position:relative;overflow:hidden}
.chart{position:absolute;right:70px;bottom:90px}
.wrap{position:absolute;left:80px;top:72px;right:460px}
.brand{display:flex;align-items:center;gap:16px;font-weight:700;font-size:28px}
.eyebrow{margin-top:70px;color:#c13b22;font-weight:700;font-size:24px;text-transform:uppercase;letter-spacing:0.08em}
h1{margin-top:18px;font-size:62px;line-height:1.06;font-weight:800;letter-spacing:-0.02em}
p{margin-top:26px;font-size:26px;line-height:1.4;color:#5d5750}
.url{position:absolute;left:80px;bottom:56px;font-size:22px;color:#5d5750;font-weight:500}
</style></head><body>
<svg class="chart" width="330" height="300" viewBox="0 0 330 300"><rect width="330" height="300" fill="rgba(20,18,16,0.06)"/>
<path d="M10 120 L60 110 L95 112 L110 250 L130 200 L170 120 L210 80 L250 95 L290 110 L320 118" fill="none" stroke="#2f6690" stroke-width="6" stroke-linejoin="round"/>
<path d="M10 150 L60 140 L95 138 L110 190 L130 160 L170 100 L210 60 L250 70 L290 90 L320 100" fill="none" stroke="#c13b22" stroke-width="6" stroke-linejoin="round"/>
<line x1="0" x2="330" y1="130" y2="130" stroke="#a8741a" stroke-width="3" stroke-dasharray="10 8"/></svg>
<div class="wrap"><div class="brand"><svg width="44" height="44" viewBox="0 0 24 24"><rect width="24" height="24" rx="5" fill="#141210"/><path d="M5 16l4-5 4 3 6-8" stroke="#c13b22" stroke-width="2.4" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>Labor Market Monitor</div>
<div class="eyebrow">${eyebrow}</div><h1>${title}</h1><p>${sub}</p></div>
<div class="url">jobs.secondorderdata.com</div></body></html>`;
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1200, height: 630 } });
  for (const [k, v] of Object.entries(cards)) { await p.setContent(html(v)); await p.waitForTimeout(300); await p.screenshot({ path: path.join(__dirname, '..', 'public', 'og', k + '.png') }); }
  await b.close();
})();
