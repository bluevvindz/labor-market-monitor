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
    id: 'places.state-jolts-annual', page: 'places.astro',
    quote: 'BLS now publishes state JOLTS once a year',
    check: (ctx) => {
      const last = ctx.states.filter((r) => r.layoffs_rate != null).map((r) => String(r.month).slice(0, 7)).sort().at(-1);
      // annual releases add a whole calendar year at a time, so the latest month is always a December
      return { ok: !!last && last.endsWith('-12'), detail: `latest state layoffs month ${last} (needs a December)` };
    },
  },
  {
    // same fact, in the States page sentence for October 2025
    id: 'places.no-october-2025-cps', page: 'places.astro',
    quote: 'the 2025 shutdown left no October 2025 household survey',
    check: (ctx) => {
      const oct = ctx.states.filter((r) => String(r.month).startsWith('2025-10') && r.unemployment_rate != null).length;
      return { ok: oct === 0, detail: `${oct} states with an October 2025 unemployment rate (needs 0)` };
    },
  },
  {
    // same fact, in the Young workers source line
    id: 'young.no-october-2025-cps', page: 'young.astro',
    quote: 'No October 2025 survey was published',
    check: (ctx) => CLAIMS[0].check(ctx),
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
