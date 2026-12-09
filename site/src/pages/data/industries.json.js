import { buildIndustries } from '../../lib/industries.js';
import { rows } from '../../lib/data.js';

export function GET() {
  const eras = rows('eras').map((e) => ({ id: e.era_id, label: e.label, kind: e.kind, start: String(e.start_month).slice(0, 7), end: e.end_month && /^\d{4}-\d{2}/.test(String(e.end_month)) ? String(e.end_month).slice(0, 7) : null }));
  return new Response(JSON.stringify({ ...buildIndustries(), eras }), { headers: { 'Content-Type': 'application/json' } });
}
