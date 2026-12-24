"""
social_search.py -- the open replacement for Asifah's Reddit lane.
v1.0.0 -- Dec 19, 2026

WHAT IT READS
  * Bluesky keyword search  (app.bsky.feed.searchPosts)
      Asifah's existing bluesky_signals_*.py modules read a short list of
      named accounts (mostly official). This is the other half: what ordinary
      people are posting about a target, across the spectrum, by keyword.
  * Lemmy keyword search    (/api/v3/search, type_=Posts)
      Lemmy is the open, federated Reddit-style forum (communities instead of
      subreddits; e.g. c/world, c/worldnews, c/politics). Public posts are
      readable through each server's open API with no account.

WHY
  Reddit closed its public feeds on Nov 13, 2026 and ends public API access in
  March 2027 (see reddit_status.py). Rachel, Dec 19: no paid data contracts
  until Asifah earns money; build out open sources instead.

ACCESS
  Lemmy: no account needed.
  Bluesky: search is tried on the public server first. Bluesky has at times
  refused anonymous search (HTTP 403) to cut load. If it does, and these two
  Render variables are set, the module signs in and searches as that account:
      BLUESKY_HANDLE        e.g. asifahanalytics.bsky.social
      BLUESKY_APP_PASSWORD  an APP password (Bluesky Settings > Privacy and
                            security > App passwords), never the main password
  With neither working, the state reads 'needs_login' -- never a silent zero.

HONESTY (absence-honest doctrine)
  Every call is counted in SOCIAL_SEARCH_HEALTH, per source:
    ok | empty | needs_login | auth_failed | rate_limited |
    blocked_by_bot_check | http_error | error | not_attempted
  'empty' means the server answered and nothing matched. Every other non-ok
  state means Asifah could not read the lane -- missing data, not quiet.

COST
  Free. Calls are cached for CACHE_TTL_SEC per (source, keyword, days), and
  only the first MAX_KEYWORDS keywords of a target are searched, so a scan
  cycle across many targets stays small.

OUTPUT
  The same article dict the threat scans already use for news and Reddit:
    title, description, url, publishedAt, source{name}, content, language
  plus source_type ('bluesky_search' | 'lemmy'), source_weight_override,
  and engagement counts.
"""

import os
import re
import time
import threading
from datetime import datetime, timedelta, timezone

import requests

MODULE_VERSION = '1.2.0'
USER_AGENT = 'AsifahAnalytics/social-search-' + MODULE_VERSION + ' (open-source geopolitical analysis)'
TIMEOUT = 10

CACHE_TTL_SEC = int(os.getenv('SOCIAL_SEARCH_CACHE_SEC', '1800'))   # 30 min
MAX_KEYWORDS = int(os.getenv('SOCIAL_SEARCH_MAX_KEYWORDS', '3'))
PER_QUERY_LIMIT = 25
SOCIAL_WEIGHT = 0.3        # same weight the Reddit lane had

# ── Bluesky ──
BSKY_PUBLIC_SEARCH = 'https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts'
BSKY_PDS = os.getenv('BLUESKY_PDS', 'https://bsky.social').rstrip('/')
BSKY_SESSION_URL = BSKY_PDS + '/xrpc/com.atproto.server.createSession'
BSKY_AUTH_SEARCH = BSKY_PDS + '/xrpc/app.bsky.feed.searchPosts'
BSKY_HANDLE = os.getenv('BLUESKY_HANDLE', '').strip()
BSKY_APP_PASSWORD = os.getenv('BLUESKY_APP_PASSWORD', '').strip()
BSKY_TOKEN_TTL_SEC = 90 * 60   # access tokens last about 2h; renew early

# ── Lemmy ──
# lemmy.world federates most large communities, so one server usually sees
# the whole conversation. A second server is a fallback, not a duplicate:
# it is only asked when the first cannot be read.
LEMMY_INSTANCES = [s.strip() for s in
                   os.getenv('LEMMY_INSTANCES', 'lemmy.world,lemmy.ml').split(',')
                   if s.strip()]

_lock = threading.Lock()
_cache = {}                     # key -> (stored_at, results)
# v1.0.1 -- Dec 20, 2026. What happened to each keyword on each source the
# last time it was really asked: (state, error). Cache hits keep the state of
# the call that filled the cache, so the per-target log line stays true.
_kw_state = {}
# v1.1.0 -- Dec 22, 2026. A refused Bluesky sign-in is not retried for
# LOGIN_BACKOFF_SEC. Bluesky caps sign-ins per account, and five backends
# share one account: without this, a wrong password would retry on every
# keyword of every target and could lock the account out.
LOGIN_BACKOFF_SEC = int(os.getenv('BLUESKY_LOGIN_BACKOFF_SEC', '1800'))
_login_refused_until = {'t': 0.0}


def _mentions(keyword, text):
    """True when `keyword` appears in `text` as whole words.

    v1.1.0: Lemmy's search matches any part of a word, so 'Mali' found
    'Somalia', 'Niger' found 'Nigeria' and 'Lima' found 'climate'. A post is
    kept only when the keyword stands on its own (case ignored; a multi-word
    keyword must appear as that phrase).
    """
    words = [re.escape(w) for w in keyword.split()]
    if not words:
        return False
    pattern = r'(?<![\w])' + r'\s+'.join(words) + r'(?![\w])'
    return re.search(pattern, text or '', flags=re.IGNORECASE) is not None


# v1.2.0 -- Dec 24, 2026. Adult and spam posts are dropped here, before any scan
# reads them, so they can reach neither a page nor a score. A place name is
# enough for a keyword match, and "live from Colombia" adverts use place names.
# 'graphic-media' is NOT in this list: war footage carries that label.
_BLOCKED_LABELS = {'porn', 'sexual', 'nudity', 'spam'}
# Words of an advert, not of a news report: a post on sexual violence or on a
# trafficking arrest must still get through.
_AD_TERMS = re.compile(
    r'#(?:porn\w*|nsfw\w*|xxx|onlyfans\w*|camgirl\w*|milf\w*|bigass|bigtits|smalltits|'
    r'fuckmachine|squirt\w*|anal|sexcam\w*|nudes?)\b'
    r'|\b(?:chaturbate|stripchat|livejasmin|onlyfans\.com|fansly\.com)\b'
    r'|\[\d+ tokens? left\]',
    re.IGNORECASE)


def _is_spam(text, labels=()):
    """True for a post its network labels adult or spam, or that reads as a cam advert."""
    for label in labels or ():
        if isinstance(label, dict) and not label.get('neg') and label.get('val') in _BLOCKED_LABELS:
            return True
    return bool(_AD_TERMS.search(text or ''))


def _spam_dropped():
    with _lock:
        SOCIAL_SEARCH_HEALTH['spam_dropped'] += 1


def _bsky_labels(p):
    """Labels on the post, on its author, and the ones the author put on it."""
    own = (p.get('record') or {}).get('labels') or {}
    own = own.get('values') if isinstance(own, dict) else own
    return [x for group in (p.get('labels'), (p.get('author') or {}).get('labels'), own)
            if isinstance(group, list) for x in group]


# v1.0.1: a keyword that failed on every Lemmy server is not asked again for
# FAIL_TTL_SEC. "Red Sea" timed out on both servers every scan on Dec 19,
# costing ~20s per cycle and returning nothing.
FAIL_TTL_SEC = int(os.getenv('SOCIAL_SEARCH_FAIL_SEC', '1800'))
_fail_until = {}                # (source, keyword) -> unix time
_bsky_token = {'jwt': None, 'at': 0.0}
_public_search_refused_until = 0.0   # skip the public try for a while after a 403

SOCIAL_SEARCH_HEALTH = {
    'module_version': MODULE_VERSION,
    'bluesky': {'state': 'not_attempted', 'mode': None, 'calls': 0, 'posts': 0,
                'http_statuses': {}, 'last_error': None, 'last_run': None,
                'login_configured': bool(BSKY_HANDLE and BSKY_APP_PASSWORD)},
    'lemmy': {'state': 'not_attempted', 'instance': None, 'calls': 0, 'posts': 0,
              'http_statuses': {}, 'last_error': None, 'last_run': None,
              'instances': LEMMY_INSTANCES},
    'spam_dropped': 0,
    'targets': {},
}


# ────────────────────────────────────────────────────────────────────
# helpers
# ────────────────────────────────────────────────────────────────────

def _now():
    return datetime.now(timezone.utc)


def _note(source, state=None, http_status=None, error=None, posts=0, **extra):
    with _lock:
        rec = SOCIAL_SEARCH_HEALTH[source]
        rec['calls'] += 1
        rec['posts'] += int(posts or 0)
        if http_status is not None:
            k = str(http_status)
            rec['http_statuses'][k] = rec['http_statuses'].get(k, 0) + 1
        if error:
            rec['last_error'] = str(error)[:200]
        if state:
            rec['state'] = state
        rec['last_run'] = _now().isoformat()
        rec.update(extra)


def _parse_time(value):
    if not value:
        return None
    try:
        t = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _cached(key):
    with _lock:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < CACHE_TTL_SEC:
            return hit[1]
    return None


def _store(key, results):
    with _lock:
        _cache[key] = (time.time(), results)
        if len(_cache) > 500:                     # keep memory flat
            for k, _ in sorted(_cache.items(), key=lambda kv: kv[1][0])[:100]:
                _cache.pop(k, None)


def _looks_like_bot_check(resp):
    ctype = (resp.headers.get('Content-Type') or '').lower()
    if 'json' in ctype:
        return False
    body = resp.text[:2000].lower() if resp.text else ''
    return ('anubis' in body or 'cf-challenge' in body or 'just a moment' in body
            or '<html' in body)


# ────────────────────────────────────────────────────────────────────
# Bluesky
# ────────────────────────────────────────────────────────────────────

def _bsky_login():
    """Sign in with the app password; returns an access token or None."""
    if not (BSKY_HANDLE and BSKY_APP_PASSWORD):
        return None
    with _lock:
        if _bsky_token['jwt'] and time.time() - _bsky_token['at'] < BSKY_TOKEN_TTL_SEC:
            return _bsky_token['jwt']
        if time.time() < _login_refused_until['t']:
            return None                   # state already says auth_failed
    try:
        r = requests.post(BSKY_SESSION_URL, timeout=TIMEOUT,
                          json={'identifier': BSKY_HANDLE, 'password': BSKY_APP_PASSWORD},
                          headers={'User-Agent': USER_AGENT})
    except requests.RequestException as e:
        _note('bluesky', state='error', error=f'login: {type(e).__name__}')
        return None
    if r.status_code != 200:
        _note('bluesky', state='auth_failed', http_status=r.status_code,
              error=f'login refused (HTTP {r.status_code})')
        with _lock:
            _login_refused_until['t'] = time.time() + LOGIN_BACKOFF_SEC
        print(f'[Social Search] Bluesky sign-in refused (HTTP {r.status_code}) -- '
              f'check BLUESKY_HANDLE / BLUESKY_APP_PASSWORD; not retrying for '
              f'{LOGIN_BACKOFF_SEC // 60} min')
        return None
    jwt = (r.json() or {}).get('accessJwt')
    with _lock:
        _bsky_token['jwt'], _bsky_token['at'] = jwt, time.time()
    return jwt


def _bsky_to_article(p):
    rec = p.get('record') or {}
    author = p.get('author') or {}
    handle = author.get('handle', '')
    rkey = (p.get('uri') or '').rsplit('/', 1)[-1]
    text = (rec.get('text') or '').strip()
    langs = rec.get('langs') or []
    published = rec.get('createdAt') or p.get('indexedAt') or ''
    return {
        'title': text[:200],
        'description': text[:300],
        'content': text,
        'url': f'https://bsky.app/profile/{handle}/post/{rkey}' if handle and rkey else '',
        'publishedAt': published,
        'source': {'name': 'Bluesky search'},
        'source_type': 'bluesky_search',
        'source_weight_override': SOCIAL_WEIGHT,
        'author': handle,
        'language': (langs[0][:2] if langs else 'en'),
        'engagement': {'likes': p.get('likeCount', 0), 'reposts': p.get('repostCount', 0),
                       'replies': p.get('replyCount', 0)},
    }


def search_bluesky(keyword, days=7, limit=PER_QUERY_LIMIT):
    """Posts matching one keyword from the last `days` days. Never raises."""
    global _public_search_refused_until
    key = ('bsky', keyword.lower(), days)
    hit = _cached(key)
    if hit is not None:
        return hit

    since = (_now() - timedelta(days=days)).strftime('%Y-%m-%dT%H:%M:%SZ')
    params = {'q': keyword, 'limit': min(limit, 100), 'sort': 'latest', 'since': since}
    headers = {'User-Agent': USER_AGENT, 'Accept': 'application/json'}

    resp, mode = None, None
    try:
        if time.time() >= _public_search_refused_until:
            resp, mode = requests.get(BSKY_PUBLIC_SEARCH, params=params,
                                      headers=headers, timeout=TIMEOUT), 'public'
            if resp.status_code in (401, 403):
                # Bluesky has refused anonymous search before to cut load.
                # Remember for an hour, then try public again.
                _public_search_refused_until = time.time() + 3600
                _note('bluesky', http_status=resp.status_code)
                resp = None
        if resp is None:
            jwt = _bsky_login()
            if not jwt:
                if SOCIAL_SEARCH_HEALTH['bluesky']['state'] != 'auth_failed':
                    _note('bluesky', state='needs_login',
                          error='public search refused; no BLUESKY_HANDLE / BLUESKY_APP_PASSWORD set')
                return []
            resp, mode = requests.get(BSKY_AUTH_SEARCH, params=params, timeout=TIMEOUT,
                                      headers=dict(headers, Authorization=f'Bearer {jwt}')), 'signed_in'
            if resp.status_code == 401:
                with _lock:
                    _bsky_token['jwt'] = None      # expired: next call signs in again
    except requests.RequestException as e:
        _note('bluesky', state='error', error=type(e).__name__, mode=mode)
        return []

    if resp.status_code == 429:
        _note('bluesky', state='rate_limited', http_status=429, mode=mode)
        return []
    if resp.status_code != 200:
        state = 'auth_failed' if resp.status_code in (401, 403) else 'http_error'
        _note('bluesky', state=state, http_status=resp.status_code, mode=mode)
        return []
    try:
        posts = (resp.json() or {}).get('posts') or []
    except ValueError:
        _note('bluesky', state='error', http_status=200, error='invalid JSON', mode=mode)
        return []

    cutoff = _now() - timedelta(days=days)
    out = []
    for p in posts:
        a = _bsky_to_article(p)
        t = _parse_time(a['publishedAt'])
        if t is not None and t < cutoff:
            continue
        if _is_spam(a['content'], _bsky_labels(p)):
            _spam_dropped()
            continue
        if a['url'] and _mentions(keyword, a['content']):
            out.append(a)
    _note('bluesky', state='ok' if out else 'empty', http_status=200, posts=len(out), mode=mode)
    with _lock:
        _kw_state[('bluesky', keyword.lower())] = ('ok' if out else 'empty', None)
    _store(key, out)
    return out


# ────────────────────────────────────────────────────────────────────
# Lemmy
# ────────────────────────────────────────────────────────────────────

def _lemmy_to_article(item, instance):
    post = item.get('post') or {}
    community = item.get('community') or {}
    counts = item.get('counts') or {}
    body = (post.get('body') or '').strip()
    title = (post.get('name') or '').strip()
    cname = community.get('name') or ''
    chost = ''
    actor = community.get('actor_id') or ''
    if '://' in actor:
        chost = actor.split('://', 1)[1].split('/', 1)[0]
    return {
        'title': title[:200],
        'description': (body or title)[:300],
        'content': (title + ' ' + body).strip(),
        # ap_id is the post's home address on its own server; the linked
        # article (post.url) is kept separately.
        'url': post.get('ap_id') or f'https://{instance}/post/{post.get("id")}',
        'linked_url': post.get('url') or '',
        'publishedAt': post.get('published') or '',
        'source': {'name': f'Lemmy c/{cname}' + (f'@{chost}' if chost else '')},
        'source_type': 'lemmy',
        'source_weight_override': SOCIAL_WEIGHT,
        'language': 'en',
        'engagement': {'score': counts.get('score', 0), 'comments': counts.get('comments', 0)},
    }


def search_lemmy(keyword, days=7, limit=PER_QUERY_LIMIT):
    """Posts matching one keyword from the last `days` days. Never raises."""
    key = ('lemmy', keyword.lower(), days)
    hit = _cached(key)
    if hit is not None:
        return hit
    kw_key = ('lemmy', keyword.lower())
    if time.time() < _fail_until.get(kw_key, 0):
        return []                     # failed on every server recently; state already recorded
    failures = []

    params = {'q': keyword, 'type_': 'Posts', 'sort': 'New',
              'listing_type': 'All', 'limit': min(limit, 50)}
    headers = {'User-Agent': USER_AGENT, 'Accept': 'application/json'}
    cutoff = _now() - timedelta(days=days)

    for instance in LEMMY_INSTANCES:
        try:
            resp = requests.get(f'https://{instance}/api/v3/search', params=params,
                                headers=headers, timeout=TIMEOUT)
        except requests.Timeout:
            _note('lemmy', state='timeout', error=f'{instance}: no answer in {TIMEOUT}s',
                  instance=instance)
            failures.append(('timeout', f'{instance} timed out'))
            continue
        except requests.RequestException as e:
            _note('lemmy', state='error', error=f'{instance}: {type(e).__name__}', instance=instance)
            failures.append(('error', f'{instance} {type(e).__name__}'))
            continue
        if resp.status_code == 429:
            _note('lemmy', state='rate_limited', http_status=429, instance=instance)
            failures.append(('rate_limited', f'{instance} HTTP 429'))
            continue
        if resp.status_code != 200:
            _note('lemmy', state='http_error', http_status=resp.status_code, instance=instance)
            failures.append(('http_error', f'{instance} HTTP {resp.status_code}'))
            continue
        if _looks_like_bot_check(resp):
            _note('lemmy', state='blocked_by_bot_check', http_status=200,
                  error=f'{instance} answered with a web page, not data', instance=instance)
            failures.append(('blocked_by_bot_check', f'{instance} bot check'))
            continue
        try:
            items = (resp.json() or {}).get('posts') or []
        except ValueError:
            _note('lemmy', state='error', http_status=200, error=f'{instance}: invalid JSON',
                  instance=instance)
            failures.append(('error', f'{instance} invalid JSON'))
            continue

        out, seen = [], set()
        for item in items:
            if (item.get('post') or {}).get('removed') or (item.get('post') or {}).get('deleted'):
                continue
            a = _lemmy_to_article(item, instance)
            if ((item.get('post') or {}).get('nsfw') or (item.get('community') or {}).get('nsfw')
                    or _is_spam(a['content'])):
                _spam_dropped()
                continue
            t = _parse_time(a['publishedAt'])
            if t is not None and t < cutoff:
                continue
            if a['url'] in seen or not _mentions(keyword, a['content']):
                continue
            seen.add(a['url'])
            out.append(a)
        _note('lemmy', state='ok' if out else 'empty', http_status=200, posts=len(out),
              instance=instance)
        with _lock:
            _kw_state[kw_key] = ('ok' if out else 'empty', None)
        _store(key, out)
        return out
    # Every server failed. Remember it, say so once, and rest the keyword.
    state = failures[-1][0] if failures else 'error'
    detail = '; '.join(f for _, f in failures) or 'no servers configured'
    with _lock:
        _kw_state[kw_key] = (state, detail)
        _fail_until[kw_key] = time.time() + FAIL_TTL_SEC
    print(f'[Social Search] Lemmy "{keyword}": {detail} -- not asking again for '
          f'{FAIL_TTL_SEC // 60} min')
    return []


# ────────────────────────────────────────────────────────────────────
# public entry point
# ────────────────────────────────────────────────────────────────────

def search_commentary(target, keywords, days=7, max_keywords=None):
    """Bluesky + Lemmy posts for a target's keywords. Never raises.

    `keywords` is the target's existing Reddit keyword list, so no new
    configuration is needed. Only the first `max_keywords` are searched.
    """
    kws = [k for k in (keywords or []) if k and k.strip()][: (max_keywords or MAX_KEYWORDS)]
    out, seen = [], set()
    counts = {'bluesky': 0, 'lemmy': 0}
    for kw in kws:
        for source, fn in (('bluesky', search_bluesky), ('lemmy', search_lemmy)):
            try:
                found = fn(kw, days=days)
            except Exception as e:                       # belt and braces
                _note(source, state='error', error=f'{type(e).__name__}: {str(e)[:120]}')
                found = []
            for a in found:
                if a['url'] in seen:
                    continue
                seen.add(a['url'])
                a = dict(a, social_keyword=kw, social_target=target)
                out.append(a)
                counts[source] += 1
    # v1.0.1: the old line printed each source's LAST global state, so a
    # target could read "lemmy=empty" beside 26 Lemmy posts, or "lemmy=error"
    # without saying which keyword failed. Now: one state per keyword.
    def _states(source):
        parts = []
        for kw in kws:
            st, _err = _kw_state.get((source, kw.lower()),
                                     (SOCIAL_SEARCH_HEALTH[source]['state'], None))
            parts.append(st if st in ('ok', 'empty') else f'{st}({kw})')
        return ','.join(parts)
    with _lock:
        per_kw = {src: {kw: _kw_state.get((src, kw.lower()), (None, None))[0] for kw in kws}
                  for src in ('bluesky', 'lemmy')}
        SOCIAL_SEARCH_HEALTH['targets'][target] = dict(
            counts, keywords=kws, keyword_states=per_kw, at=_now().isoformat())
    bsky = SOCIAL_SEARCH_HEALTH['bluesky']['state']
    print(f'[Social Search] {target}: {counts["bluesky"]} Bluesky + {counts["lemmy"]} Lemmy '
          f'posts for {kws} | bluesky={bsky if bsky == "needs_login" else _states("bluesky")} '
          f'lemmy={_states("lemmy")}')
    if out:
        try:                     # Dec 19 2026: full text for the post archiver
            import post_archive
            post_archive.remember(out)
        except Exception:
            pass
    return out


def get_status():
    """Health block for /health and the status endpoint."""
    with _lock:
        snap = {k: (dict(v) if isinstance(v, dict) else v)
                for k, v in SOCIAL_SEARCH_HEALTH.items()}
    snap['bluesky']['login_configured'] = bool(BSKY_HANDLE and BSKY_APP_PASSWORD)
    snap['cache_entries'] = len(_cache)
    snap['note'] = ('Open replacement for the Reddit lane (closed by Reddit Nov 13, 2026). '
                    'Any state other than ok/empty means the lane could not be read.')
    return snap


# ────────────────────────────────────────────────────────────────────
# self-test: no network, fakes both servers
# ────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    class _R:
        def __init__(self, status, payload=None, text='', ctype='application/json'):
            self.status_code, self._p, self.text = status, payload, text
            self.headers = {'Content-Type': ctype}
        def json(self):
            if self._p is None:
                raise ValueError('no json')
            return self._p

    recent = _now().isoformat()
    old = (_now() - timedelta(days=30)).isoformat()
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append(url)
        if 'public.api.bsky.app' in url:
            return _R(403, {'error': 'Forbidden'})
        if 'bsky.social' in url:
            assert headers['Authorization'] == 'Bearer JWT'
            return _R(200, {'posts': [
                {'uri': 'at://did:plc:x/app.bsky.feed.post/abc', 'author': {'handle': 'a.bsky.social'},
                 'record': {'text': f"Strike talk: {params['q']} today", 'createdAt': recent, 'langs': ['en']},
                 'likeCount': 3},
                {'uri': 'at://did:plc:x/app.bsky.feed.post/old', 'author': {'handle': 'a.bsky.social'},
                 'record': {'text': 'old', 'createdAt': old}}]})
        if 'lemmy' in url and params and params.get('q') == 'Red Sea':
            raise requests.Timeout('slow search')
        if 'lemmy.world' in url:
            return _R(200, None, text='<html>Anubis check</html>', ctype='text/html')
        if 'lemmy.ml' in url:
            return _R(200, {'posts': [
                {'post': {'id': 1, 'name': f"{params['q']} statement", 'body': 'text',
                          'ap_id': 'https://lemmy.ml/post/1', 'published': recent},
                 'community': {'name': 'worldnews', 'actor_id': 'https://lemmy.ml/c/worldnews'},
                 'counts': {'score': 10, 'comments': 4}}]})
        raise AssertionError(url)

    def fake_post(url, json=None, headers=None, timeout=None):
        return _R(200, {'accessJwt': 'JWT'})

    # 1. no login configured: public 403 -> needs_login, Lemmy falls back past the bot check
    requests.get, requests.post = fake_get, fake_post
    res = search_commentary('hezbollah', ['Hezbollah'], days=7)
    assert SOCIAL_SEARCH_HEALTH['bluesky']['state'] == 'needs_login', SOCIAL_SEARCH_HEALTH['bluesky']
    assert [a['source']['name'] for a in res] == ['Lemmy c/worldnews@lemmy.ml'], res
    assert SOCIAL_SEARCH_HEALTH['lemmy']['state'] == 'ok'
    assert SOCIAL_SEARCH_HEALTH['lemmy']['http_statuses'].get('200') == 2  # bot page + real

    # 2. login configured: signed-in search works, old post dropped, cache used
    BSKY_HANDLE, BSKY_APP_PASSWORD = 'asifah.bsky.social', 'app-pass'
    _cache.clear()
    res = search_commentary('lebanon', ['Beirut'], days=7)
    bs = [a for a in res if a['source_type'] == 'bluesky_search']
    assert len(bs) == 1 and bs[0]['url'] == 'https://bsky.app/profile/a.bsky.social/post/abc', bs
    assert SOCIAL_SEARCH_HEALTH['bluesky']['state'] == 'ok'
    assert SOCIAL_SEARCH_HEALTH['bluesky']['mode'] == 'signed_in'
    n = len(calls)
    search_commentary('lebanon', ['Beirut'], days=7)
    assert len(calls) == n, 'second call should come from cache'

    # 3. max keywords respected
    _cache.clear()
    n = len(calls)
    search_commentary('x', ['a', 'b', 'c', 'd', 'e'], days=7, max_keywords=2)
    assert SOCIAL_SEARCH_HEALTH['targets']['x']['keywords'] == ['a', 'b']
    # 4. v1.0.1: a keyword that times out on every Lemmy server is rested,
    #    and the target line names it instead of a bare 'error'
    _cache.clear()
    n = len(calls)
    search_commentary('houthis', ['Houthi', 'Red Sea'], days=7)
    assert _kw_state[('lemmy', 'red sea')][0] == 'timeout', _kw_state
    lemmy_calls = len([c for c in calls[n:] if 'lemmy' in c])
    assert lemmy_calls == 4, lemmy_calls          # Houthi: 2 servers, Red Sea: 2 servers
    _cache.clear()
    n = len(calls)
    search_commentary('houthis', ['Houthi', 'Red Sea'], days=7)
    assert len([c for c in calls[n:] if 'lemmy' in c]) == 2, 'Red Sea should be rested'
    assert SOCIAL_SEARCH_HEALTH['targets']['houthis']['keyword_states']['lemmy'] == {
        'Houthi': 'ok', 'Red Sea': 'timeout'}
    # 5. v1.1.0: whole-word match keeps 'Mali' out of 'Somalia'
    assert _mentions('Mali', 'Junta in Mali extends rule')
    assert not _mentions('Mali', 'Somalia talks resume')
    assert not _mentions('Lima', 'climate summit')
    assert _mentions('Red Sea', 'shipping in the red  sea again')
    assert not _mentions('Niger', 'Nigeria votes')

    # 6. v1.1.0: a refused sign-in is not retried on every keyword
    _cache.clear(); _bsky_token['jwt'] = None
    logins = []
    def refuse_post(url, json=None, headers=None, timeout=None):
        logins.append(url)
        return _R(401, {'error': 'AuthenticationRequired'})
    requests.post = refuse_post
    search_commentary('t1', ['k1', 'k2', 'k3'], days=7)
    assert len(logins) == 1, logins
    assert SOCIAL_SEARCH_HEALTH['bluesky']['state'] == 'auth_failed'
    # 7. v1.2.0: adult and spam posts are dropped; news about crime or war is kept
    for ad in ('Maya, 44 · Colombia is live [0 tokens left] 112 watching', 'Colombia #anal #bigass',
               'Lima girls on chaturbate tonight'):
        assert _is_spam(ad), ad
    for news in ('Colombia police free 12 victims of sexual exploitation', '#analysis of the Colombia vote',
                 'Israel strike kills 4; graphic video', 'Live from Bogota: 2,000 watching the march',
                 'Peru debates a ban on pornography', 'Haiti: rape used as a weapon, UN says'):
        assert not _is_spam(news), news
    assert _is_spam('Colombia', [{'val': 'porn'}]) and not _is_spam('Gaza', [{'val': 'graphic-media'}])
    assert not _is_spam('Colombia', [{'val': 'porn', 'neg': True}])
    def label_get(url, params=None, headers=None, timeout=None):
        if 'bsky' in url:
            mk = lambda k, **x: {'uri': f'at://d/app.bsky.feed.post/{k}', 'author': dict({'handle': 'a.b'}, **x.pop('author', {})),
                                 'record': dict({'text': f'Colombia news {k}', 'createdAt': recent}, **x.pop('record', {})), **x}
            return _R(200, {'posts': [mk('good'), mk('l1', labels=[{'val': 'sexual'}]),
                                      mk('l2', author={'labels': [{'val': 'spam'}]}),
                                      mk('l3', record={'labels': {'values': [{'val': 'nudity'}]}})]})
        return _R(200, {'posts': [{'post': {'id': i, 'name': f'Colombia post {i}', 'ap_id': f'https://l/{i}',
                                            'published': recent, 'nsfw': i == 2}, 'community': {}} for i in (1, 2)]})
    requests.get = label_get; _cache.clear(); _fail_until.clear(); _public_search_refused_until = 0.0
    res = search_commentary('colombia', ['Colombia'], days=7)
    assert [a['title'] for a in res] == ['Colombia news good', 'Colombia post 1'], res
    assert SOCIAL_SEARCH_HEALTH['spam_dropped'] == 4, SOCIAL_SEARCH_HEALTH['spam_dropped']
    print('social_search self-test ok:', get_status()['bluesky']['state'],
          get_status()['lemmy']['state'])
