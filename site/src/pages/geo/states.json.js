import { geo } from '../../lib/geo.js';
export function GET() {
  const { states, borders } = geo();
  return new Response(JSON.stringify({ w: 975, h: 610, states, borders }), { headers: { 'Content-Type': 'application/json' } });
}
