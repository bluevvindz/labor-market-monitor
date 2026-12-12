// State JOLTS cadence (audit 27, Dec 2026). BLS now publishes state estimates once a year: the monthly
// figures for the prior calendar year come out together (the 2025 months on July 22, 2026; BLS
// jlt_statedata_faq.htm and the 2026 release schedule). The note is written from the data, so a new
// annual release updates it, and a release that hasn't come out by the end of August is called late.
// The latest month is always a December; claims.js blocks the build if it isn't.
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
export const DUE_MONTH = 7;      // July: when the 2025 annual release came out
export const LATE_AFTER = '-08-31';

export function stateJolts(lastMonth, today = new Date().toISOString().slice(0, 10)) {
  if (!lastMonth) return { last: null, year: null, nextYear: null, late: false, label: 'no data yet' };
  const [y, m] = String(lastMonth).slice(0, 7).split('-').map(Number);
  const nextYear = y + 1;                       // the year the next annual release covers
  const dueBy = `${nextYear + 1}${LATE_AFTER}`; // published the summer after that year ends
  return { last: `${y}-${String(m).padStart(2, '0')}`, year: y, nextYear, label: `${MONTHS[m - 1]} ${y}`,
    dueBy, late: today > dueBy };
}

export function stateJoltsNote(lastMonth, history, today) {
  const j = stateJolts(lastMonth, today);
  if (!j.last) return 'BLS publishes state layoff and hiring data once a year; none is loaded yet.';
  const late = j.late ? ` The release covering ${j.nextYear} was expected by summer ${j.nextYear + 1} and is not out yet.` : ` The ${j.nextYear} months are due in mid ${j.nextYear + 1}.`;
  return history
    ? `BLS now publishes state layoff and hiring data once a year, for the year before, so those two end in ${j.label}.${late} Jobless claims and job postings carry on.`
    : `BLS now publishes state layoff and hiring data once a year (latest month ${j.label}), so the map uses jobless claims and job postings instead.`;
}
