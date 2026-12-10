// Newest BLS alternative measures (U-1 to U-6, 4-quarter averages) for every state and the U.S., with
// each one's 2017-19 average, for the national map's "broader measure (U-6)" view. partial = the window
// averages 11 months because October 2025 was never surveyed.
import { underutilizationLatest } from '../../lib/local.js';

export function GET() {
  return new Response(JSON.stringify(underutilizationLatest()), { headers: { 'Content-Type': 'application/json' } });
}
