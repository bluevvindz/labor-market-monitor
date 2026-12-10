// Claim guards (playbook section 5). Every fixed sentence whose truth depends on the data is
// registered here with a test. If the data stops supporting it, the pipeline does not publish and
// site.yml does not deploy: the last good site stays live and an alert names the sentence.
// Sentences assembled from the data itself (numbers, words picked from a value) need no entry.
//
//   id     stable name, used in alerts
//   page   page file under src/pages whose source contains `quote` exactly
//   quote  exact substring of that page; rewording a guarded sentence means updating it here
//   check  (ctx) => { ok, detail }
import { rows } from './data.js';

export function context() {
  return { national: rows('national_monthly'), dates: rows('data_dates'), states: rows('state_monthly') };
}

export const CLAIMS = [
  {
    id: 'data.no-october-2025-cps', page: 'data.astro',
    quote: 'the 2025 shutdown left no October 2025 household survey',
    check: (ctx) => {
      const ur = (m) => ctx.national.find((r) => String(r.month).startsWith(m))?.unemployment_rate ?? null;
      const ok = ur('2025-10') == null && ur('2025-09') != null && ur('2025-11') != null;
      return { ok, detail: `unemployment rate Sep 2025 ${ur('2025-09')}, Oct 2025 ${ur('2025-10')}, Nov 2025 ${ur('2025-11')} (needs Oct missing, neighbours present)` };
    },
  },
  {
    // same fact, repeated on the How it works page
    id: 'about.no-october-2025-cps', page: 'about.astro',
    quote: 'the 2025 shutdown left no October 2025 household survey',
    check: (ctx) => CLAIMS[0].check(ctx),
  },
  {
    // state JOLTS went annual in 2026 (BLS notice), so the monthly state series stops at Dec 2025.
    // If a non-December month shows up, monthly releases are back and this sentence must change.
    id: 'places.state-jolts-annual', page: 'places/[st].astro',
    quote: 'which BLS now publishes once a year',
    check: (ctx) => {
      const last = ctx.states.filter((r) => r.layoffs_rate != null).map((r) => String(r.month).slice(0, 7)).sort().at(-1);
      // annual releases add a whole calendar year at a time, so the latest month is always a December
      return { ok: !!last && last.endsWith('-12'), detail: `latest state layoffs month ${last} (needs a December)` };
    },
  },
  {
    // same fact, in the Young workers source line
    id: 'young.no-october-2025-cps', page: 'young.astro',
    quote: 'No October 2025 survey was published',
    check: (ctx) => CLAIMS[0].check(ctx),
  },
  {
    // same fact, in the Warning signs source line
    id: 'signals.no-october-2025-cps', page: 'signals.astro',
    quote: 'No October 2025 household survey was published',
    check: (ctx) => CLAIMS[0].check(ctx),
  },
  {
    // homepage tile footnote: BLS's January 2026 population update lowered participation (St. Louis Fed
    // put it at about 0.35 of the 0.9 point drop from Dec 2025 to Jun 2026). The page shows it only while
    // the year-ago comparison spans Jan 2026; the data must still show the Dec 2025 to Jan 2026 step down.
    id: 'home.jan-2026-population-update', page: 'index.astro',
    quote: "update to its population estimates, not from people leaving work",
    check: (ctx) => {
      const p = (m) => ctx.national.find((r) => String(r.month).startsWith(m))?.participation_rate ?? null;
      const d = p('2025-12'), j = p('2026-01');
      return { ok: d != null && j != null && j < d, detail: `participation Dec 2025 ${d}, Jan 2026 ${j} (needs a drop)` };
    },
  },
];

export function evaluate(ctx = context()) {
  return CLAIMS.map((c) => {
    try {
      const r = c.check(ctx);
      return { id: c.id, page: c.page, quote: c.quote, status: r.ok ? 'pass' : 'fail', detail: r.detail };
    } catch (e) {
      return { id: c.id, page: c.page, quote: c.quote, status: 'fail', detail: `check crashed: ${e.message}` };
    }
  });
}
