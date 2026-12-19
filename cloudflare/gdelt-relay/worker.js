// Asifah Analytics -- GDELT relay (Cloudflare Worker) v1.0, Dec 19 2026
//
// Why: GDELT refuses requests from Render's shared outbound addresses, even
// one request after two quiet hours. This Worker forwards the gateway's GDELT
// calls so they leave from Cloudflare instead. Pacing, caching and the 429
// stand-down all stay in gdelt_gateway.py (v2.5.0+); this file only relays.
//
// Safety: it is NOT an open proxy. It answers only GET requests that carry the
// secret X-Relay-Token header, and only for GDELT's DOC and GEO paths.
//
// Setup: paste this whole file into the Worker's code editor, then add a
// Secret named RELAY_TOKEN (Settings > Variables and Secrets).

const GDELT = 'https://api.gdeltproject.org';
const ALLOWED_PATHS = ['/api/v2/doc/doc', '/api/v2/geo/geo'];

export default {
  async fetch(request, env) {
    if (request.method !== 'GET') {
      return new Response('method not allowed', { status: 405 });
    }
    const token = request.headers.get('X-Relay-Token') || '';
    if (!env.RELAY_TOKEN || token !== env.RELAY_TOKEN) {
      return new Response('forbidden', { status: 403 });
    }
    const url = new URL(request.url);
    if (!ALLOWED_PATHS.includes(url.pathname)) {
      return new Response('not found', { status: 404 });
    }
    let upstream;
    try {
      upstream = await fetch(GDELT + url.pathname + url.search, {
        headers: { 'User-Agent': request.headers.get('User-Agent') || 'AsifahAnalytics relay' },
      });
    } catch (e) {
      return new Response('relay could not reach GDELT', { status: 502 });
    }
    const headers = new Headers();
    headers.set('Content-Type', upstream.headers.get('Content-Type') || 'application/json');
    const retryAfter = upstream.headers.get('Retry-After');
    if (retryAfter) headers.set('Retry-After', retryAfter);
    return new Response(upstream.body, { status: upstream.status, headers });
  },
};
