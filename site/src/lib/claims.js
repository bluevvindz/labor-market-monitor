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
  return { national: rows('national_monthly'), dates: rows('data_dates'), states: rows('state_monthly'), held: rows('suppressed_values') };
}

// state U-6 panel (places/[st].astro): BLS alternative measures for states
const stalt = () => rows('state_underutilization');
const ymOf = (v) => String(v).slice(0, 7);
// months covered by the window ending in `end` (YYYY-MM): the 12 months up to and including it
const windowMonths = (end) => {
  let [y, m] = end.split('-').map(Number);
  const out = [];
  for (let i = 0; i < 12; i++) { out.push(`${y}-${String(m).padStart(2, '0')}`); m === 1 ? (y--, m = 12) : m--; }
  return out;
};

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
      // annual releases add a whole calendar year at a time, so the latest month is always a December,
      // and every state and DC has it (a partial release would leave states blank: audit 27)
      // a value we hold back (listed in suppressed_values) counts as published
      const held = (r, m) => (ctx.held || []).some((h) => h.dataset === 'state_monthly' && h.fips === r.fips && String(h.month).startsWith(last) && h.measure === m);
      const areas = new Set(ctx.states.filter((r) => String(r.month).startsWith(last || 'x')
        && (r.layoffs_rate != null || held(r, 'layoffs_rate')) && (r.hires_rate != null || held(r, 'hires_rate'))).map((r) => r.fips));
      return { ok: !!last && last.endsWith('-12') && areas.size >= 51,
        detail: `latest state layoffs month ${last} (needs a December), ${areas.size} of 51 areas with layoffs and hires that month` };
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
    // (a) "October 2025 is missing (federal shutdown), so this averages 11 months": exactly the
    // windows whose 12 months include 2025-10 are flagged partial, and every flagged one does.
    id: 'places.u6-october-2025-partial', page: 'places/[st].astro',
    quote: 'October 2025 is missing (federal shutdown), so this averages 11 months',
    check: () => {
      const r = stalt();
      const bad = r.filter((x) => windowMonths(ymOf(x.period_end)).includes('2025-10') !== (Number(x.excludes_oct_2025) === 1));
      if (!r.length) return { ok: true, detail: 'no state_underutilization data: panel hidden' };
      return { ok: bad.length === 0,
        detail: `${r.length} windows, ${bad.length} where the 11-month flag disagrees with whether the window spans Oct 2025${bad.length ? ` (e.g. ${bad[0].fips} ${ymOf(bad[0].period_end)})` : ''}` };
    },
  },
  {
    // (b) "State surveys are small, so BLS averages four quarters": every window ends a quarter
    // (Mar/Jun/Sep/Dec) and spans 4 quarters (label start is 3 quarters before the end).
    id: 'places.u6-four-quarter-average', page: 'places/[st].astro',
    quote: 'State surveys are small, so BLS averages four quarters',
    check: () => {
      const r = stalt();
      const bad = r.filter((x) => {
        const m = Number(ymOf(x.period_end).slice(5));
        const span = (Number(x.end_year) * 4 + Number(x.end_qtr)) - (Number(x.start_year) * 4 + Number(x.start_qtr));
        return !([3, 6, 9, 12].includes(m) && Number(x.end_qtr) === m / 3 && span === 3);
      });
      if (!r.length) return { ok: true, detail: 'no state_underutilization data: panel hidden' };
      return { ok: bad.length === 0, detail: `${r.length} windows, ${bad.length} not ending a quarter or not spanning 4 quarters` };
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
