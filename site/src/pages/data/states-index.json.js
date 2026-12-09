// The latest values the national map colours by, one row per state.
import { stateIndex } from '../../lib/local.js';

export function GET() {
  return new Response(JSON.stringify({ states: stateIndex() }), { headers: { 'Content-Type': 'application/json' } });
}
