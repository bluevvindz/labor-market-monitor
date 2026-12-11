// The candidate social post for the newest month of state unemployment (see src/lib/social.js).
// Built from the exact object the homepage map fetches, so the post and the map can't disagree.
// build: the site workflow's run id, so the poster can tell this deploy is the one now live.
import { GET as statesJson } from '../data/states.json.js';
import { buildPost, xLength, bskyLength } from '../../lib/social.js';

export async function GET() {
  const D = await statesJson().json();
  const post = buildPost(D);
  const body = post ? { ...post, x_length: xLength(post.text), bsky_length: bskyLength(post.text) } : { key: null, reason: 'data does not support the post this month' };
  return new Response(JSON.stringify({ build: process.env.LMM_BUILD_ID || 'local', ...body }, null, 1), { headers: { 'Content-Type': 'application/json' } });
}
