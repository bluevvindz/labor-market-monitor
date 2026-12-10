# Labor Market Monitor: findings, steps and decisions log

Running log for this project. Add to it every time a finding, method or decision changes.
Lessons that apply to every project live in `docs/PLAYBOOK.md` (copied from the GPU build).

## Decisions

| Date | Decision | By |
|---|---|---|
| 2026-12-04 | Project two is labor and hiring. | Kevin |
| 2026-12-04 | Kevin's thesis is a question to test, not the headline: "AI is hiring and everywhere else is firing"; "AI will create growth but not jobs"; "AI displaces jobs and will start eliminating them". | Kevin, coordinator |
| 2026-12-04 | No forecasts. The economy-vs-jobs angle is a scorecard by era ("when does growth stop turning into jobs"), not a prediction. | Kevin (carried over from GPU site) |
| 2026-12-07 | Scope approved. Repo `bluevvindz/labor-market-monitor` (public), site at `jobs.secondorderdata.com`. | Kevin |
| 2026-12-07 | Make it much more interactive, closer to a Tableau Public / Our World in Data feel, built into the site (no Tableau embed). | Kevin |
| 2026-12-07 | Finish and read the playbook before any site or pipeline work. | Kevin |

## Data test, 2026-12-04

Scope doc with charts: private draft, not published.

Data pulled Dec 4, 2026. BLS payrolls through Nov 2026, JOLTS through Oct 2026, Indeed postings through Nov 13 2026, Indeed AI tracker through Nov 2026. Oct 2025 CPS is missing (43-day federal shutdown).

| Claim | Verdict | Evidence |
|---|---|---|
| AI is hiring | Mixed | AI-mention share of US postings 2.0% (early 2024) to 7.6%. But CES computer systems design -4.1% and data processing/hosting -6.2% (Nov 2023 to Nov 2026). Indeed postings: SF metro 73, Seattle 68 (Feb 2020 = 100; national ~104), weakest big metros. Growing: building equipment contractors +7.4%, electrical equipment +7.0%, nonresidential building +6.4%, power generation +6.0%; postings for mechanical +46%, industrial +44%, electrical engineers +37% YoY. Link to data centers is a guess until checked against Census construction spending. |
| Everywhere else is firing | Not supported | JOLTS layoff rate 1.07%/mo (May-Oct 2026 avg) vs 1.22% (2017-19). Hires 3.3% vs 3.8%: low-hire, low-fire. Exceptions: information layoffs 1.83% vs 1.24%; federal government jobs -9.8% in 3 years. |
| Growth but not jobs | Fits so far, cause unproven | Nonfarm business output ~3%/yr since 2023, hours ~0.3%/yr (2017-19: 3.3% and 1.4%). Productivity rose in 2023 before broad AI use; 2025-26 immigration slowdown also holds hours down; unemployment rose 3.6% (2023) to 4.0-4.5%. |
| AI is displacing jobs | Mixed, at the entry door | Indeed postings for 13 AI-exposed groups vs 12 hands-on groups: exposed peaked Apr 2022 (rate hikes, 7 months before ChatGPT); ratio fell 1.12 to 0.73 by mid-2023, flat since mid-2024 (0.755 now). Stanford Digital Economy Lab (ADP, Aug 2026): ages 22-25 in most exposed jobs ~19% below counterfactual, up from 15% a year earlier, concentrated in automating (not augmenting) uses. Descriptive, not causal. |

Method notes:
- Exposed vs hands-on grouping of Indeed sectors was my judgment for the test. The build must use a published exposure index mapped to occupations.
- Productivity table uses the average of quarterly annualized rates (BLS PRS85006092/032/042). 2020-22 is the pandemic regime; never compare across it.
- Indeed "AI tracker" counts ads that mention AI anywhere. It is not a count of AI jobs.

## Data availability (free sources)

- JOLTS: national ~20 industries, states as totals; monthly, ~5 weeks lag. No metro or occupation.
- CES / State and Metro CES: ~900 national industries; states and metros at broad industry; monthly.
- QCEW: county by 6-digit industry, quarterly, 5-6 months lag.
- LAUS / CPS: unemployment for states, metros, counties; national by age, education, occupation (noisy).
- DOL weekly claims: national and state, weekly. No industry.
- WARN: state notices only, 50 formats. Cleveland Fed compilation (openICPSR 155161) is behind a login and last updated Jun 2026: not usable unattended.
- Indeed Hiring Lab (CC BY 4.0, github.com/hiring-lab/data): 46 occupation groups national; totals for states and 592 metros. Attribution required.
- Indeed AI tracker (CC BY 4.0, github.com/hiring-lab/ai-tracker): national AI-mention share.
- OEWS: ~830 occupations by metro, yearly.
- BEA GDP national, by industry, by state; BLS productivity.
- Gap: AI roles by job title or skill. Lightcast/LinkedIn are paid or forbid reuse. Revelio public stats: reuse terms unclear, ask first.

## Access notes (things that cost time)

- The Claude sandbox cannot reach bls.gov, FRED, DOL or Census (proxy 403). GitHub is reachable. GitHub Actions runners can reach the government sources, so the production pipeline is fine.
- For ad hoc checks, BLS was pulled through a browser tab on api.bls.gov (same-origin fetch to the v2 API, no key, 25 series per call).
- A probe workflow using the GPU repo's secrets was refused by auto mode. Don't reuse another project's secrets for scratch work.
- The sandbox cannot create repositories through the API. This repo was created through Kevin's signed-in browser at his request.

## Pipeline notes (2026-12-07)

- 381 BLS series in `transform/seeds/bls_series.csv`, each checked against the BLS API on 7 Dec 2026. `CES9000000003` (government hourly earnings) does not exist and was dropped.
- State JOLTS estimates (openings, hires, layoffs by state) end at December 2025 in the API as of 7 Dec 2026, while national JOLTS runs through October 2026. Reason not yet checked: it may be a BLS lag, a series-ID change, or our ingest. Until it is checked the Data page words it as "in the data we pull from the BLS API", and state pages must not present December 2025 as current. Check before building the places view.
- Indeed metro, state and sector files are thinned to the last reading of each week; the national index stays daily.
- Site v1 review (PR 4, independent reviewer, 7 Dec): fixed before merge. Era end dates were exported as the string "NaT", so the AI era was never shaded. "Losing jobs fastest" could list growing sectors. "Sectors" left out Information, Construction and Manufacturing; it is now a non-overlapping list that covers all payroll jobs. The explorer's summary averaged JOLTS over the whole window, which pooled recessions and the pandemic; it now compares the last six months of the window with 2017-19. Known series now re-fetch six years each run so annual CES benchmark and JOLTS revisions land (same query count). Rate-hike era now ends at the last Fed hike, July 2023; AI era starts August 2023.
- First real run (7 Dec, 16:49 UTC) was blocked by two range tests, as designed: real pandemic values broke them (Nevada state layoffs 17.3% in March 2020; arts and recreation jobs -50.5% then +56.9% a year later). The tests now set their bounds by era: tight outside March 2020 to mid-2021, looser inside it, with a hard cap everywhere.
- Second real run: the 12-month range test still failed on motion pictures and sound recording (+75.6% in July 2021, +60.7% in August 2021, theaters reopening), checked against the BLS API. The pandemic window for that test now runs to December 2021. dbt now stores failing test rows and the run log names them, so the next block is diagnosed from the log instead of a guess.
- State JOLTS question answered (7 Dec): BLS moved the state JOLTS release from monthly to annual in 2026 (notice: https://www.bls.gov/jlt/notices/2026/jltst-publication-changes-2026.htm; annual release 22 Jul 2026). So state openings, hires and layoffs end at December 2025 until the next annual release. Not an ingest problem. The places view must say this.
- Third real run blocked on one value: BLS publishes Idaho's December 2025 layoffs rate as 10.9% (96,000 layoffs vs 39,000 in November; hires 3.9%), checked on the BLS API. Rather than loosen the bound or publish it, a person can hold a single value: `transform/seeds/held_values.csv` lists reviewed holds (exact value, date, note). A held value is left out, listed in `suppressed_values`, and shown on the Data page. A new implausible value still blocks the publish until reviewed, and a hold lapses if BLS revises the value.
- Golden set (7 Dec): 13 figures copied by hand from the BLS news release tables (Employment Situation B-1 and A-1 for Nov 2026; JOLTS tables 1, 2, 4, 5 for Oct 2026) are in `transform/seeds/golden_figures.csv`. All 13 matched the first published run exactly. Tolerance 0.5% for payroll levels (catches a seasonally adjusted vs unadjusted mix-up, which is 0.5-0.9% in November) and 0.15 points for rates. When the February benchmark moves a level past 0.5%, re-check against the new release and update value, source and date together. Never edit one just to pass.
- Enrichment 1 (7 Dec): AI exposure by occupation = Eloundou, Manning, Mishkin and Rock (2023) "GPTs are GPTs", MIT licence (github.com/openai/GPTs-are-GPTs, pinned commit 0471612). Chosen over Felten-Raj-Seamans AIOE (no licence file in its repo) and usage-based indexes (they measure one platform's users, not exposure). Primary score: human-rated beta. O*NET-SOC codes are averaged into 6-digit SOC to join OEWS (SOC 2018). Exposure is not job loss; every page that uses it must say so.
- Enrichment 2: BLS OEWS (occupation employment and wages, national and metro), annual May files from bls.gov/oes/special-requests. OEWS is not a time series; year-to-year change is a guide only. Needs an LMM_USER_AGENT secret (bls.gov file downloads want a contact User-Agent); until then the source waits.

## Dec 7: "Your job and AI" page

- New page /ai: search any OEWS occupation (shareable `?o=` link) for its exposure score, GPT-4 rating, share of US wage and salary jobs scoring strictly lower, employment and median pay; five exposure groups with each group's share of jobs and average occupation median wage; metro tables; Indeed AI-postings share. It joins the nav only once the occupation data has loaded (needs the LMM_USER_AGENT secret).
- Independent review found and we fixed: tied scores split across groups (now RANGE window, ties share a group); "% score lower" counted ties; "equal-sized" groups claim (now printed shares, "roughly a fifth" only if every group is 15-25%); wrong annotator and "model does the task" wording; a "combined group" note shown for detailed codes scored from related codes (methods are now exact, aggregate, related, all_other_proxy).
- Dropped the Autor and Dorn contrast ("earlier computerization hit routine middle-wage work; AI leans toward better-paid jobs"). On fixture data the most exposed group's biggest jobs are customer service reps, office clerks and secretaries, the same clerical work, and the group wages are hump-shaped. The wage sentence is now generated from the five group wages and the page names the biggest occupations in the most exposed group instead.
- The AI-postings comparison is anchored to the AI era start (Aug 2023) from the eras table, falling back to the earliest month held, and says which.

## Dec 7: unemployment by age for the entry-level test

- Added CPS unemployment rates for ages 25-34 (LNS14000089) and 25-54 (LNS14000060), both seasonally adjusted, to national_monthly. Series titles checked on data.bls.gov. With the existing 20-24 and 16-19 rates this allows a young-vs-prime-age gap by era, the BLS side of the "AI hits entry-level jobs" question. No page uses them yet.

## Dec 9: a source waiting for its secret blocked every publish for 28 hours

- From Dec 7 ~18:00 UTC to Dec 9 00:16 UTC every pipeline run failed `min_rows` on fct_occupation_ai: LMM_USER_AGENT was not set yet, so OEWS was "waiting", its marts were empty, and the test blocked the whole publish (alert issue 14 opened and later closed itself). The site stayed on its last good version. Cause: PR 11 added row-count tests to an optional source's marts.
- Fix: the CLI passes sources that are waiting for a secret and hold no raw rows to dbt as `waiting_sources`; the OEWS marts' min_rows tests switch off for them. Regression test in tests/test_pipeline_offline.py. Rule for future sources: a missing secret never blocks other sources.

## Dec 9: interactive heroes (Kevin: "the live demo isn't fun")

- Homepage leads with a playable bubble chart: every sector, x = 12-month job change, y = 3-month layoff (or hiring) rate vs its 2017-19 normal, size = jobs, colour = growing or shrinking. Play runs every month since 2001; chips jump to named moments from the eras table; click a bubble for its job and rate history; URL keeps the view.
- AI page leads with a bubble chart of every occupation: exposure score vs median pay (log), size = jobs, colour = job family (SOC major groups folded into seven). Family filter chips and one-click example jobs; the search moved below.
- Reviewer fixes: the "no median wage" note is now built from data (the 5 such jobs are performers paid hourly, not doctors); Play no longer writes the URL every frame (Safari limit); shared JOLTS groups are named in tooltips; chip names match the eras ("End of the hot market", not "Peak hiring boom").

## Dec 9: Industries heat map

- Industries page now leads with a heat map: rows are the 19 non-overlapping sectors (jobs vs a year earlier) or the 17 finest JOLTS groups (3-month layoff or hire rate minus the group's 2017-19 average), columns are months since 2001. Rows sort by the latest month; click opens the industry in the explorer below; the explorer's period fades the rest once the visitor picks one. The sentence under it is generated from the data.
- What it shows at a glance (recomputed on the chart's own measure, 3-month average vs the 2017-19 rate): 13 of 17 JOLTS groups had layoffs above their 2017-19 rate in more than half the months of each era before it, counted separately for 2001-06, 2007-09 and 2010-16. So the late 2010s were an unusually low-layoff stretch, not just a quiet patch after one recession. In the three months to Oct 2026, 12 of 17 groups sat more than 0.05 points below that rate, with Information furthest above it (+0.76 points). Over the whole AI era (Aug 2023 on) 5 groups ran above it in most months: transportation and warehousing (92% of months), wholesale trade and Information (64% each), finance and insurance (62%) and manufacturing (51%); health care was at 49%. The page sentence states only the latest month.
- Colour is in percentage points, and group normals differ about tenfold (layoffs 0.33% federal to 3.84% arts), so high-turnover groups colour stronger. The source line says so. Values within 0.05 points of normal count as "about normal" in the sentences.
- Why a heat map here: the topic is many industries over many months with eras, which is exactly a grid; lines for 19 sectors would be spaghetti.

## Dec 9: Industries page and homepage chart were empty on the live site

- The live check after PR 16 found the homepage chart blank. Cause: `/data/industries.json` returned 404 because site/src/pages/data/industries.json.js was never committed. The `.gitignore` line `data/` (meant for the root data worktree) also matched site/src/pages/data/. Local builds had the file, so every local check and CI passed. The Industries page had been loading empty since PR 4 (Dec 7).
- Fix: anchor the rule to `/data/`, commit the endpoint, and add site/scripts/check-fetch-targets.mjs to CI and the deploy job: every file a page fetches must exist in the built site, or the build fails.
- Lesson: the post-deploy check must load each page in a real browser and confirm the charts have content, not just that the page returns 200.

## Dec 9: Young workers page (entry-level view)

- New page /young leads with a dumbbell chart: one row per era since 1990 (the eras table, with the 2020 recession folded into the pandemic row, the 1990-91 recession added to the eras table, and gaps of six months or more filled with rows named by their years). Each row shows the average unemployment rate of 25-54 year olds and of a young group (20-24 by default; 25-34 and 16-19 on chips), or the ratio between them. Clicking a row zooms the monthly charts below to that era.
- Finding: in the AI era (Aug 2023 to Nov 2026), 20-24 year olds were unemployed at 2.15 times the 25-54 rate. That is inside the range of earlier eras since 1990 (1.86 to 2.21, with the 1990-91 recession now its own row). The highest ratio was the rate-hikes era (Mar 2022 to Jul 2023), which is mostly before ChatGPT. So the national survey shows no break for young workers as a whole. The page says that an occupation-level effect, as reported in payroll studies such as Stanford's, can hide inside an all-young-people average. It cites no study numbers.
- Sensitivity (reviewer): ratio of era means vs mean of monthly ratios moves values by under 0.04 and does not change the verdict; 25-34 and 16-19 are also inside their ranges. Within the AI era, calendar 2025 alone ran at 2.32 (above every era average) and 2026 so far at 1.98; but 12-month windows ending in 2000 reached 2.44, so a single hot year is not unusual either. Watch 2025-26 rather than calling it.
- The headline sentence is generated from the data, including whether the AI-era ratio is inside, above or below the earlier range. A new claim guard covers the fixed "No October 2025 survey" source note.

## Dec 9: States page (tile map with a time scrubber)

- New page /places, "States": a tile-grid map of the 50 states plus DC, coloured by each state's own 2017-19 normal. Measures are unemployment (LAUS, from 2000), layoffs and hiring (state JOLTS 3-month average, Dec 2000 to Dec 2025) and Indeed postings (Indeed index, 1 Feb 2020 = 100; no 2017-19 baseline exists). Play and the slider move through the months. Clicking a state, or picking it from a list, opens its unemployment against the US and its layoff or hire rate against its own normal. URL keeps m, t and s.
- A month is shown when at least 48 of 51 tiles have a value, so a held-back figure (Idaho, Dec 2025 layoffs, seeds/held_values.csv) turns grey instead of cutting the month.
- In Oct 2026, 30 of 51 states had unemployment above their own 2017-19 average (Colorado furthest above at +1.6 points, Mississippi furthest below at -1.8). Layoffs in Dec 2025: 9 of 50 states above their normal. The sentence under the map is generated for whichever month is on screen.
- New claim guard places.state-jolts-annual: the source line says BLS now publishes state JOLTS once a year, so the guard fails if monthly state data after Dec 2025 appears.
- Reviewer fixes: Oct 2025 (no household survey) now says so instead of repeating September; the detail chart plots the same 3-month average as the tiles (raw monthly contradicted 7 tiles in Dec 2025); the state-JOLTS guard accepts any December, since BLS's annual release adds a full prior year of monthly estimates (first one Jul 22 2026, covering 2025); sources note that 2017-19 was a strong market; no "-0.0" tiles.

## Dec 9: hostile review (Fable 5.2), first fixes

Verdict "share after fixes". The headline numbers recomputed from the CSVs, and "low-hire, low-fire, not firing" held. Summary in /mnt/project-files/labor/reviews/hostile-review-2026-12-09.md. Fixed in this PR:
- /ai wage note claimed jobs with no median wage were "mainly doctors"; the only five are performers paid hourly. Reworded.
- /about overclaimed the guards ("every fixed sentence ... has a test") and the completeness rule ("nothing missing"). Reworded to what the gates actually do; a failed check keeps the whole site at its last good version.
- /places sentence dropped Idaho (held Dec 2025 layoffs) silently; it now names missing states, counts "the 50 states and DC", and ignores moves within a small band of normal (0.1 pt unemployment, 0.05 pt JOLTS, 1 index point postings). Industries heat-map count ignores job changes under 0.1%.
- /industries now opens on the latest era (Aug 2023 on) instead of the last 96 months, which pooled five eras ("Computer systems design up 9.1% from Dec 2018" vs -4.7% since Aug 2023).
- Homepage: "a few cases" of shared JOLTS rates was 7 of 19 bubbles; reworded.
- Attribution: Data page and README now credit OEWS/LAUS, Indeed with licence link and our changes, Eloundou et al. (MIT) and NBER.
- check-fetch-targets now fails if it matches no fetch calls.
- Removed a private draft link from this log (it stays in git history; no rewrite).
Open, waiting on Kevin: era labels and the hot-market end date (decision card). Still to do: Information tag and preliminary-month marking, postings baseline on /ai, exposure sensitivity (human vs GPT-4), yearly young ratios, staleness by data age, LICENSE file (owner's choice).

## Dec 9: eras renamed and re-dated (Kevin chose option A on the era card)

- "AI era" is now "Since Aug 2023" (id ai_era kept so links and code still work). Reason (hostile review): the era starts at the last Fed hike, not at an AI event, and the old label implied cause.
- Hot market now ends Jul 2022 (was Feb 2022); rate hikes now Aug 2022 to Jul 2023. Reason: job openings peaked in Mar 2022 (7.5%) and stayed at 6.9% or more through Jul 2022, so the old dates put the hottest months inside "rate hikes".
- Effect on /young: the ratio since Aug 2023 is still 2.15 and still inside the earlier range, now 1.86 to 2.20. The highest earlier era is now the 2001 recession (the shortened rate-hikes era no longer tops it), so the line "highest during the rate hikes" no longer holds and was never fixed copy.

## Dec 9: five more sources, built-in checkpoints and an anomaly check

Kevin: "add them all", "make sure we build auto backend pipelines", "built-in checkpoints for all data sources", "do we ever question the data if it looks wrong?"

**Sources added** (all public domain except the Atlanta Fed, all run unattended in the existing pipeline with their own cadence, staleness limit and completeness mapping):
- DOL weekly UI claims. National file (r539cy, requested as XML from oui.doleta.gov/unemploy/wkclaims/report.asp) since 1967, and the ETA 539 state file (oui.doleta.gov/unemploy/csv/ar539.csv) since 2000. ETA 539 data map: c3 initial claims, c8 continued weeks claimed (reflecting week c2), c18 covered employment; c19 is a 13-week trigger rate, not the weekly insured unemployment rate, so the marts compute IUR = c8 / c18. The national file trailed the DOL news release by three weeks on 9 Dec 2026 (last week Nov 7 vs Nov 28), so the newest weeks are the state sum divided by DOL's own published seasonal factor (basis `state_sum`), with a reconciliation test against DOL's national totals.
- BLS QCEW via the open data API (data.bls.gov/cew/data/api), US and states (total, private, federal), metros and counties (total), since 2014; re-reads the last five quarters for revisions. The area titles file lists some areas twice: deduplicated.
- Census Business Formation Statistics (bfs_monthly.csv), seasonally adjusted totals: all, high-propensity, with planned wages, corporations; US and states.
- Atlanta Fed Wage Growth Tracker (workbook). Terms of use allow non-commercial reproduction with attribution to the Federal Reserve Bank of Atlanta; every chart and download credits it. (Their terms also ask that copies of abstracted material be sent to their Public Affairs Department: Kevin's call.)
- BLS series: U-6 (LNS13327709), part time for economic reasons (LNS12032194), long-term unemployed share (LNS13025703), prime-age participation (LNS11300060), real average hourly earnings (CES0500000013), CPI-U (CUSR0000SA0).
- WARN notices: dropped. California's EDD file returns 403 to runners, Texas TWC serves a bot wall (HTTP 202, empty), New York's data.ny.gov dataset returns 404. Nothing that can update unattended.

**What the new data says (tested by era before any page, 9 Dec 2026):**
- New claims per 100,000 covered jobs (4-week average) are lower than in 99.7% of weeks since 1990. Firing is near a record low.
- Continued claims per new claim: 8.4 since Aug 2023 vs 7.9 in 2017-19. (An earlier draft said "higher than 82% of weeks since 1990": withdrawn, because several states cut their maximum benefit weeks in 2011-14, which lowers this ratio mechanically; compare only within the same benefit-rules era.) the long-term unemployed share is 28.0% (Nov 2026) vs 22.2% in 2017-19. Slow re-hiring, from a second independent source.
- Business applications since Aug 2023 average 474,000 a month vs 284,000 in 2017-19 (+67%), but applications with planned wages are 34,000-36,000 a month in Jul-Oct 2026 vs 40,800 in 2017-19 (about -15%).
- Real average hourly earnings: no October 2026 year-on-year figure exists (BLS: "over-the-year comparisons from October 2025 to October 2026 are not available", no Oct 2025 CPI). An earlier draft quoted -0.4%: that came from a probe that skipped the missing month, and is withdrawn. Nominal average hourly earnings +3.2% (Oct 2026 vs Oct 2025).
- Switcher premium (Atlanta Fed, 3-month averages): 0.47 points since Aug 2023 vs 0.97 in 2017-19 and 1.77 in the rate-hike era; but 1.3-1.4 in Aug-Sep 2026. Mixed: don't call it collapsed.
- QCEW Q2 2026: 44% of metros had fewer jobs than a year earlier; Washington DC metro -1.8% (federal jobs -6.7% nationally); San Jose and San Francisco metros +1.8% and +1.6% jobs, pay +20% and +9% (QCEW wages include exercised stock options).
- States: in the 13 weeks to Nov 28 2026, 44 of 53 reporting areas had new claims below their 2017-19 rate for the same weeks; 13 had insured unemployment above it (WA, MA, CO, OR, RI, MN, NV, NY among them). State UI rules differ and changed; compare each state with its own past only.

**Checkpoints, per source** (new and existing): era-aware range tests (pandemic bounds wider only inside Mar 2020 to mid-2021), failing rows logged (dbt store_failures), completeness guard (every new raw table mapped to its source), golden figures copied by hand from the publisher's release (DOL weekly release, BLS County Employment and Wages table 1, Census BFS release, BLS Employment Situation A-12/A-15, BLS OEWS release; the Atlanta Fed series via its FRED copy), reconciliation (state claims sum to the national totals), and the anomaly check. Gaps found in existing sources and filled: OEWS had no golden figure (two added from the May 2025 release); no source had a check on how far a new value moved from its own history (the anomaly check now covers every BLS series, including rates that rarely move (their typical move is floored at the 0.1 publication step), every Indeed index, claims, BFS, the wage tracker and QCEW over-the-year changes). Indeed has no release table to copy a golden figure from; its index is checked by range tests and the anomaly check.

**Anomaly check** (lmm/anomaly.py): a new value whose move (from the previous value and from the median of the three before, whichever is smaller) is more than 8 times the series' median move over the previous 60 calm observations, and above a floor, is held: left out of the warehouse, listed in anomaly_holds.json, named in the alert. The next value releases it if it keeps at least half the move in the same direction (a real shift); a publisher revision re-judges it; a person can accept it in transform/seeds/reviewed_anomalies.csv. Pandemic months are never judged. First real run (9 Dec) held Idaho's Nov and Dec 2025 layoffs (4.4% and 10.9%, the same values the reviewed hold list already questions), Alaska's Oct 2025 hires (10.4% after 4.8%) and Iowa's Sep 2025 layoffs.

**Independent review of the pipeline (9 Dec), fixed before merge:**
- The Santa Clara golden figure could never match (county wages weren't in the golden check): every live run would have blocked publishing. Fixed.
- Newest claims weeks could be summed from a partial set of states (the state file fills in during the week). A week is now filled only when every reporting area has a number; the anomaly check judges the claims as published (state-sum weeks included).
- Rates that rarely move were never checked by the anomaly rule (their median move is zero). Fixed with a 0.1 floor.
- A held value on a golden series would have blocked the whole site; holds are now loaded into the warehouse, and the golden check skips a held period.
- A held value the publisher revises (annual benchmarks) is judged again, however old; a reviewer's accept covers only the value accepted.
- Holiday-week seasonally adjusted claims are re-estimated each spring: golden figures now use DOL's unadjusted numbers, with the adjusted ones at 4%.
- New tests: DOL's seasonal formula (unadjusted / factor = adjusted) holds on every national week outside 2020-21, so the state-sum fill uses DOL's own method; continued claims by state reconcile with the national total by the week they reflect; reconcile tolerance 10% only in Mar 2020-Dec 2021.
- QCEW: suppressed cells (published as zeros) are nulls; metro change vs 2019 dropped (OMB redrew metro boundaries in that period); a held job change hides that quarter's job levels too.
- Real-data dry run (9 Dec) then found: QCEW moved metros to OMB's 2023 boundaries with 2024 data, and BLS's 2024 metro changes compare new areas with old (Atlantic City +28.6%, Bend +18.2% in 2024 Q1 with pay falling): 2024 metro changes are left out. Plausibility bounds now target errors, not booms (Midland, TX +16% in 2018 is the Permian boom; Bradford County, FL +65% in 2025 with pay -26% looks like a reporting-county reclassification, which the API's changes don't adjust for). Held for review on that run: Idaho Dec 2025 layoffs 10.9%, Iowa Sep 2025 layoffs 2.1% (after 0.9%), Minnesota Oct 2026 business applications 6,215 (after 8,310), Indeed postings for metro 22520 on Nov 13 2026 (161.5 after 148.8).


## 2026-12-09: labeling pass (Kevin: "How am I supposed to read this")

- Homepage bubble chart: every bubble labelled where there is room (inside, right, left, above, below; skipped only when all spots collide). Axes in plain words ("← Losing jobs", "Adding jobs →", 0 tick named "Normal"). The selected sector's path is a dashed ink line with a dated start point, explained in the legend. Axes widen at once when data moves outward, so no bubble leaves the plot during Play (Kevin saw Leisure and hospitality "go off the charts" in 2021). Play is a big button, one month per 260 ms. The 7 jump chips became one "Jump to" dropdown, and a Sector dropdown picks a sector (URL `s`). A data-generated note names the sector that moved most during the financial crisis, the pandemic and the reopening.
- Line charts: a unit line above the y axis, era bands named above the plot on two rows (centred over their own span, shorter names when narrow), regimes in alternating tones with a hairline gap, recessions darker, direct end-of-line labels instead of legends.
- Heat map: label column sized to the longest name (short names on phones), era strip with each era bounded and named, thin dark lines down the grid at every era start and end (cells never shaded over), hover an era to light up its months, year lines, a how-to-read line per tab.
- Held for later (Kevin, Dec 9): homepage treemap / arrow-chart redesign waits for the new data sources.
- Dec 9 follow-up (Kevin: "pandemic definitely needs to be labeled", "did we compress the chart"): era names now stagger on three rows left to right so none drop out, the 2020 recession months are named "Pandemic" (the dark 2020 recession band stays, named in its tooltip), and heat-map rows use short names (full name on hover) so the label column is capped at 220 px and the grid keeps the width.
- Dec 9 (Kevin: "drill into each era", "keep it clean", "why pick 2017?"): the heat map opens on every year since 2001. One link switches to "Since 2017", the first of the 2017-19 normal years. Clicking an era's name zooms to that era with six months either side, and quarter months get names once cells are wide. URL key `z` ('2017' or an era id). No range buttons or brush, at Kevin's request. Row names are now measured by their short form, so the label column shrinks to fit.


## 2026-12-09: state, metro and county data (LAUS and State and Metro CES)

- Sources: BLS bulk files at download.bls.gov/pub/time.series/la and /sm (full history; the API would need hundreds of queries a day for 3,225 counties). Runners reach them only with the contact User-Agent (LMM_USER_AGENT). A run downloads a file only when BLS's directory listing shows a new timestamp, so most runs cost nothing. Kept from 2000: states (seasonally adjusted, plus unadjusted labor force and unemployed for reconciling), 393 metros and 3,225 counties (unadjusted only), and payroll jobs by supersector plus federal, state and local government for 53 states and 431 metro areas (37 of them metropolitan divisions that LAUS doesn't publish). SM lists each metro under exactly one state code.
- October 2025 has no LAUS estimate anywhere (household survey not collected in the shutdown). It stays a gap, so year-ago comparisons for October 2026 are empty; pages compare with the 2017-19 normal for the same month instead.
- Metro and county rates are unadjusted: compared year over year or with the same calendar month of 2017-19, never month to month. County era averages are "balanced" (mean of the twelve calendar-month means), eras under a year are dropped (independent review finding: plain averages over 9-, 16- or 19-month eras carry a seasonal bias).
- Checks: 23 golden figures from BLS release tables (laus.t01, laus.t03, metro.t01, metro.t03; Sept 2026 values, checked 9 Dec) all match. The March benchmark revises five years of LAUS and SAE: if a golden figure then fails, re-check it against the current release and update value, source and date together, never just the value. Reconciles: counties sum to their state's unadjusted totals (Louisiana after Katrina excepted); bulk-file state rates match the API's; the state-sum rate is within 0.35 points of the national CPS rate (the adjusted sums drift up to 0.26 points since 2015); state payrolls sum to within 1.5% of national CES. Range tests target errors, not booms: Elkhart's RV plants (-22% in 2008-09) and Midland's oil jobs (+17% in 2018) are real, so metros under 250,000 jobs get +/-25%.
- Anomaly backtest 2010-19, held per 1,000: state LAUS 0.00-0.06, metro 0.04-0.13, county rates 0.11, state industries 0.71 (the 2010 census hiring), metro industries 0.35. Metro industry series are unadjusted and local government drops 15-20% every July, so their floor is 20%. First real run held 2 county rates and 15 SAE values for review.
- Early findings (Oct 2026, preliminary): 71% of the labor force lives in counties whose unemployment is above their own 2017-19 normal for October. DC lost 1.2% of payroll jobs in a year (federal jobs -4.5%); Colorado 4.4% vs a 2.8% normal is the furthest above normal of any state.

## County jobs by industry (QCEW), Dec 9 2026

Kevin asked whether industry data goes down to counties. It does now: `qcew_industry` reads BLS QCEW private jobs and pay for the private total and ten supersectors, for every county, each state and the U.S., for all of 2019 (the pre-pandemic normal) and every quarter since 2023 (Q2 2026 newest).

- **Suppression.** BLS hides a county's industry when it would reveal one employer, and the API prints those cells as zeros. They are null plus `suppressed`, and the site shows them as hidden, never zero. In Q2 2026, 37% of counties have their information sector hidden, and about 20% have mining or construction hidden. DC's county cells are all hidden, so the DC county row repeats DC's state figures.
- **Changes come from levels.** The API's percentages aren't adjusted when an employer moves its reporting county or industry, so a county can swing with no real job change. County swings beyond -60%/+150% (10,000+ jobs) are a warning, not a gate.
- **Location quotient** is BLS's own figure, measured against all jobs. Ours (share of private jobs / U.S. share) ran 2-3% off it, so we publish BLS's.
- **Checks.** Counties sum to their state within 0.1% when none is hidden (passes on all 18 quarters). There are 11 golden figures from release table 2 (https://www.bls.gov/news.release/cewqtr.t02.htm, U.S. and Los Angeles County by supersector), and all pass. A second-survey check against State CES (same month, not seasonally adjusted) found a median gap of 0.3 points, a 99th percentile of 4.1, and a maximum of 8.7 (Virginia information, likely a reclassification). It warns past 10. The anomaly check doesn't apply (it needs 24 observations per series, and this table keeps 18 quarters).
- **Findings (Q2 2026, year over year, ranked by jobs).**
  - Biggest gains: Los Angeles education and health +46,000 (+4.7%), Brooklyn education and health +16,100, San Francisco business services +12,600 (+7.3%).
  - Biggest losses: Fairfax County VA business services -9,400 (-4.2%, federal contracting), Santa Clara information -8,300 (-8.8%), Hillsborough FL finance -7,300 (-8.4%).
  - U.S. information is -1.2% on the year and -1.3% vs Q2 2019, while education and health is +15.8% vs 2019.

## Dec 10: stop calling 2017-19 "normal"

- A reader on r/dataisbeautiful pointed out that 2017-19 was not a normal job market: unemployment was the lowest since the 1960s. Fair. Every visitor-facing label now calls it the "pre-pandemic average (2017 to 2019)" or "2017-19 average", never "normal". About (How it works) says plainly that it was an unusually tight market, so being a little worse than it does not by itself mean things are bad, and the homepage source line says the same.
- The comparison itself is unchanged: same years, same numbers. Code field names (`normal`, `ur_normal`) stay as they are.

## Dec 10: site-wide wording review (after the Reddit thread)

- A hostile review of every visitor-facing word found 18 items of the same kind as "normal". Fixed: the map counts states "above/below 2017-19" (not "worse"), "people on benefits" is a share of covered workers, claims are per covered job, Signals values carry units and read "tighter/looser than in 2017-19" per each signal's direction, "Time on benefits" is "Continued claims per new claim", the Rate hikes era note no longer implies cause, Industries opens on all jobs with "Tech"/"Buildout" tags (none on the Information supersector), Young workers is framed as a question about the gap with no red highlight, payroll and postings partial/early months are marked, and the homepage shows participation with a footnote that BLS updates population estimates each January, so year-over-year changes in that share are not fully comparable (St. Louis Fed on the Jan 2026 update: about 0.35 of the ~0.9 point drop to Jun 2026).
- Indeed sources (postings national/state/metro/sector) have not moved past Nov 13 2026 as of Dec 10: watch whether the feed stalled.

## State U-6 and the other broader measures, Dec 10 2026

A Reddit commenter said the map ignores people who gave up looking. Source `stalt` reads BLS's "Alternative Measures of Labor Underutilization for States" workbook (https://www.bls.gov/lau/stalt.htm): U-1 to U-6 for 50 states and DC, 4-quarter moving averages since 2003. Single states' survey samples are too small for monthly figures.

- **Shutdown.** The windows that include October 2025 (no survey taken) average 11 months, and BLS keeps them on a separate sheet. They carry `excludes_oct_2025`.
- **U.S. figure.** The workbook has no U.S. row, so the mart sums the states' counts. It matches BLS's "Total, all states" row (golden figures for 2019 and 2026).
- **Checks.**
  - 16 golden figures from the 2019 and 2026 release tables.
  - Broader measures are never below narrower ones.
  - U-6 recomputes from BLS's counts within 0.15.
  - 51 areas per window, each window 4 quarters.
  - The summed U.S. U-3 is within 0.3 of the national CPS rate.
  - Anomaly check on U-3 and U-6: 0 flags in the 2005-19 and 2021-26 backtests.
- **Finding (year to September 2026, 11 months).**
  - The U.S. U-6 is 8.1% against a 7.8% average for 2017-19. U-3 is 4.3% against 4.0%.
  - These are 11 months against full years. The gap between U-6 and U-3 (3.8 points) is the same as in 2017-19. So adding marginally attached workers (discouraged workers among them) and involuntary part-timers doesn't change the picture: those groups haven't grown faster than unemployment.
  - On the published one-decimal figures, 28 states are above their 2017-19 U-6, 3 are level and 20 are below (U-3: 31 above, 4 level, 16 below). Minnesota +2.7 points, Colorado +1.8. Alaska -3.5, Mississippi -2.9.

## Dec 10: map view against the US rate

- Reddit critique (Kevin asked): the map shows only each state's change vs its own 2017-19 average, so a state that started very low looks bad. The map switch now has "Unemployment vs US rate" next to the default "Unemployment vs 2017-19": each state's rate minus the US rate for the same month (LAUS states are controlled to national CPS totals, both seasonally adjusted), rounded to 0.1, within 0.1 counts as the same. Oct 2026: 17 states above the US rate of 4.1%, 29 below. Counties stay shaded only in the 2017-19 view (county rates are not seasonally adjusted). Colorado is +1.6 vs its 2017-19 average of 2.8% and also above the US (4.4% vs 4.1%).
