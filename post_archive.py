"""
Asifah Analytics -- POST ARCHIVER (flagged Telegram / Bluesky / Lemmy posts)
v1.0.0 -- December 19 2026  |  portable, drop into any backend (same file everywhere)

WHY THIS EXISTS
═══════════════════════════════════════════════════════════════════════
IRGC-aligned and Houthi Telegram channels (e.g. @army21ye) sometimes delete
posts after they have been quoted. When a tracker card cites a post as
evidence and the post later vanishes, the card points at nothing and the
analyst cannot show what was said. This module keeps a copy.

WHAT COUNTS AS "FLAGGED"
═══════════════════════════════════════════════════════════════════════
A social post (Telegram, Bluesky, Lemmy) that a tracker puts in front of
the reader as evidence: an entry in an actor's top_articles on a rhetoric
tracker, or a social post among the top escalatory contributors of a
threat scan. Ordinary scanned posts that never reach a card are NOT kept.

WHAT IS SAVED (one record per post)
═══════════════════════════════════════════════════════════════════════
  url, platform, account (channel / handle / community), post id,
  posted_at, archived_at, the post text (capped at ARCHIVE_TEXT_MAX),
  media links the post page showed (links only -- no files are downloaded;
  Telegram's media links expire after a while), views, forwarded_from,
  which tracker(s) flagged it, at what level, and why,
  text_sha256      SHA-256 of the saved text
  content_sha256   SHA-256 of the canonical record content (url, account,
                   post id, posted_at, text, media), so a later reader can
                   check the copy was not edited after it was saved.
  status           'live' | 'missing_once' | 'gone' | 'unknown'
  checks           the last few re-checks (when, what was seen)

After saving, the archiver looks at the original again roughly 6 hours,
2 days and 7 days later. A post is marked 'gone' only after two checks in
a row see the platform's own "not found" answer; anything ambiguous
(timeouts, bot checks, markup it does not recognise) is 'unknown', never
'gone'. Gone posts keep their saved copy and are listed at
/api/archive/posts?status=gone.

WHERE IT IS STORED (small and free)
═══════════════════════════════════════════════════════════════════════
Upstash Redis, the same instance the backends already use:
  archive:post:<id>   JSON record, expires after ARCHIVE_TTL_DAYS (90)
  archive:index       sorted set of ids by archive time (capped)
  archive:recheck     sorted set of ids by next re-check time
  archive:gone        sorted set of ids by the time they were seen gone
  archive:day:<date>  counter for the daily new-post cap
A typical flagged post is 1-3 KB, so a few thousand posts are a few MB.
ARCHIVE_DAILY_NEW_MAX (300) caps new posts per day. Without Upstash the
archiver still runs, keeping a small in-process store that is lost on
restart (fine for testing, says so in /api/archive/status).

The tracker scan never waits on the archiver: flagged posts go on an
in-process queue and one background thread saves them.

CREDIT
═══════════════════════════════════════════════════════════════════════
Design ideas (not code) from Bellingcat's auto-archiver,
https://github.com/bellingcat/auto-archiver (MIT License, (c) 2021
Stichting Bellingcat): reading a single Telegram post from its
t.me/<channel>/<id>?embed=1 page without logging in, hashing what was
saved with SHA-256, and keeping a per-item status record. No code from
that project is included here.

ENV
═══════════════════════════════════════════════════════════════════════
  POST_ARCHIVE_ENABLED   '1' (default) / '0' turns the whole thing off
  ARCHIVE_TTL_DAYS       90
  ARCHIVE_MAX_POSTS      5000   (index cap; older ids drop off the list)
  ARCHIVE_DAILY_NEW_MAX  300
  ARCHIVE_TEXT_MAX       4000   (characters)
  ARCHIVE_FETCH_POST     '1'    read the post's own page when saving
  ARCHIVE_RECHECK_BATCH  5      re-checks per worker pass

USAGE
═══════════════════════════════════════════════════════════════════════
    import post_archive
    post_archive.remember(messages)               # fetch layer: full text
    post_archive.flag_from_actors(actor_results, theatre='yemen',
                                  pool=articles)  # tracker, after classify
    post_archive.register_archive_routes(app)

    python3 post_archive.py      # offline self-test (no network, no Upstash)

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
import json
import time
import hashlib
import threading
from collections import OrderedDict, deque
from datetime import datetime, timezone

try:
    import requests
except ImportError:
    requests = None

try:
    from bs4 import BeautifulSoup
    BS4_OK = True
except ImportError:
    BS4_OK = False

__version__ = '1.0.0'


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


ENABLED = os.environ.get('POST_ARCHIVE_ENABLED', '1') != '0'
TTL_SEC = _env_int('ARCHIVE_TTL_DAYS', 90) * 86400
MAX_POSTS = _env_int('ARCHIVE_MAX_POSTS', 5000)
DAILY_NEW_MAX = _env_int('ARCHIVE_DAILY_NEW_MAX', 300)
TEXT_MAX = _env_int('ARCHIVE_TEXT_MAX', 4000)
FETCH_POST = os.environ.get('ARCHIVE_FETCH_POST', '1') != '0'
RECHECK_BATCH = _env_int('ARCHIVE_RECHECK_BATCH', 5)
RECHECK_AFTER_HOURS = (6, 48, 168)          # then stop checking
TIMEOUT = 12
USER_AGENT = ('Mozilla/5.0 (compatible; AsifahAnalytics/1.0; '
              '+https://asifahanalytics.com)')

UPSTASH_URL = (os.environ.get('UPSTASH_REDIS_URL')
               or os.environ.get('UPSTASH_REDIS_REST_URL') or '').rstrip('/')
UPSTASH_TOKEN = (os.environ.get('UPSTASH_REDIS_TOKEN')
                 or os.environ.get('UPSTASH_REDIS_REST_TOKEN'))
REDIS_OK = bool(UPSTASH_URL and UPSTASH_TOKEN and requests is not None)

K_POST = 'archive:post:'
K_INDEX = 'archive:index'
K_RECHECK = 'archive:recheck'
K_GONE = 'archive:gone'
K_DAY = 'archive:day:'

_stats = {'flagged_seen': 0, 'queued': 0, 'saved_new': 0, 'flag_added': 0,
          'already_saved': 0, 'daily_cap_hits': 0, 'post_page_reads': 0,
          'post_page_failures': 0, 'rechecks': 0, 'marked_gone': 0,
          'redis_errors': 0, 'queue_drops': 0, 'last_error': None}
_lock = threading.Lock()


def _bump(**kw):
    with _lock:
        for k, v in kw.items():
            _stats[k] = _stats.get(k, 0) + v


def _now():
    return time.time()


def _iso(ts=None):
    return datetime.fromtimestamp(ts if ts is not None else _now(),
                                  timezone.utc).isoformat()


# ─────────────────────────────────────────────────────────────────────
# Storage: Upstash REST, or a tiny in-process stand-in
# ─────────────────────────────────────────────────────────────────────

class _MemStore:
    """The handful of Redis commands this module uses, in memory.
    Used when Upstash is not configured, and by the self-test."""

    def __init__(self):
        self.kv, self.exp, self.z = {}, {}, {}
        self.lk = threading.Lock()

    def _alive(self, k):
        e = self.exp.get(k)
        if e is not None and e <= _now():
            self.kv.pop(k, None)
            self.exp.pop(k, None)
        return k in self.kv

    def run(self, cmd):
        op = cmd[0].upper()
        a = cmd[1:]
        with self.lk:
            if op == 'GET':
                return self.kv.get(a[0]) if self._alive(a[0]) else None
            if op == 'MGET':
                return [self.kv.get(k) if self._alive(k) else None for k in a]
            if op == 'SET':
                key, val, opts = a[0], a[1], [str(x).upper() for x in a[2:]]
                if 'NX' in opts and self._alive(key):
                    return None
                ttl_keep = 'KEEPTTL' in opts
                self.kv[key] = val
                if 'EX' in opts:
                    self.exp[key] = _now() + int(a[2:][opts.index('EX') + 1])
                elif not ttl_keep:
                    self.exp.pop(key, None)
                return 'OK'
            if op == 'DEL':
                n = 0
                for k in a:
                    n += 1 if self.kv.pop(k, None) is not None else 0
                    self.exp.pop(k, None)
                return n
            if op == 'INCR':
                v = int(self.kv.get(a[0], 0) if self._alive(a[0]) else 0) + 1
                self.kv[a[0]] = str(v)
                return v
            if op == 'EXPIRE':
                if self._alive(a[0]):
                    self.exp[a[0]] = _now() + int(a[1])
                    return 1
                return 0
            if op == 'ZADD':
                z = self.z.setdefault(a[0], {})
                z[a[2]] = float(a[1])
                return 1
            if op == 'ZREM':
                z = self.z.get(a[0], {})
                return 1 if z.pop(a[1], None) is not None else 0
            if op == 'ZCARD':
                return len(self.z.get(a[0], {}))
            if op in ('ZREVRANGE', 'ZRANGE'):
                items = sorted(self.z.get(a[0], {}).items(), key=lambda x: x[1],
                               reverse=(op == 'ZREVRANGE'))
                start, stop = int(a[1]), int(a[2])
                stop = len(items) - 1 if stop < 0 else stop
                return [m for m, _ in items[start:stop + 1]]
            if op == 'ZRANGEBYSCORE':
                lo = float('-inf') if a[1] == '-inf' else float(a[1])
                hi = float('inf') if a[2] == '+inf' else float(a[2])
                items = sorted((x for x in self.z.get(a[0], {}).items() if lo <= x[1] <= hi),
                               key=lambda x: x[1])
                if len(a) >= 6 and str(a[3]).upper() == 'LIMIT':
                    items = items[int(a[4]):int(a[4]) + int(a[5])]
                return [m for m, _ in items]
            if op == 'ZREMRANGEBYRANK':
                items = sorted(self.z.get(a[0], {}).items(), key=lambda x: x[1])
                start, stop = int(a[1]), int(a[2])
                n = len(items)
                start = start + n if start < 0 else start
                stop = stop + n if stop < 0 else stop
                drop = items[max(start, 0):stop + 1] if stop >= 0 else []
                for m, _ in drop:
                    self.z[a[0]].pop(m, None)
                return len(drop)
        raise ValueError('unsupported command %s' % op)


_mem = _MemStore()


def _r(cmd):
    """One command -> result (None on error)."""
    if not REDIS_OK:
        return _mem.run(cmd)
    try:
        resp = requests.post(UPSTASH_URL, json=cmd, timeout=6,
                             headers={'Authorization': 'Bearer %s' % UPSTASH_TOKEN})
        if resp.ok:
            return (resp.json() or {}).get('result')
        _bump(redis_errors=1)
    except Exception as e:
        _bump(redis_errors=1)
        with _lock:
            _stats['last_error'] = 'redis: %s' % type(e).__name__
    return None


def _rp(cmds):
    """Several commands in one round trip -> list of results."""
    if not cmds:
        return []
    if not REDIS_OK:
        return [_mem.run(c) for c in cmds]
    try:
        resp = requests.post(UPSTASH_URL + '/pipeline', json=cmds, timeout=8,
                             headers={'Authorization': 'Bearer %s' % UPSTASH_TOKEN})
        if resp.ok:
            return [(x or {}).get('result') for x in (resp.json() or [])]
        _bump(redis_errors=1)
    except Exception as e:
        _bump(redis_errors=1)
        with _lock:
            _stats['last_error'] = 'redis pipeline: %s' % type(e).__name__
    return [None] * len(cmds)


# ─────────────────────────────────────────────────────────────────────
# Recognising social posts
# ─────────────────────────────────────────────────────────────────────

_TG_RE = re.compile(r'^https?://(?:www\.)?(?:t\.me|telegram\.me)/(?:s/)?'
                    r'([A-Za-z0-9_]{4,64})/(\d+)(?:[/?#].*)?$')
_BSKY_RE = re.compile(r'^https?://bsky\.app/profile/([^/\s]+)/post/([A-Za-z0-9]+)/?(?:[?#].*)?$')
_LEMMY_RE = re.compile(r'^https?://([A-Za-z0-9.-]+\.[A-Za-z]{2,})/post/(\d+)/?(?:[?#].*)?$')


def _source_name(src):
    if isinstance(src, dict):
        return str(src.get('name') or '')
    return str(src or '')


def parse_post_url(url, source=None):
    """(platform, account, post_id, canonical_url) or None if not a social post."""
    url = (url or '').strip()
    m = _TG_RE.match(url)
    if m:
        handle, pid = m.group(1), m.group(2)
        return 'telegram', handle, pid, 'https://t.me/%s/%s' % (handle, pid)
    m = _BSKY_RE.match(url)
    if m:
        handle, rkey = m.group(1), m.group(2)
        return 'bluesky', handle, rkey, 'https://bsky.app/profile/%s/post/%s' % (handle, rkey)
    m = _LEMMY_RE.match(url)
    if m and 'lemmy' in _source_name(source).lower():
        host, pid = m.group(1).lower(), m.group(2)
        return 'lemmy', host, pid, 'https://%s/post/%s' % (host, pid)
    return None


def post_id_for(platform, account, pid):
    raw = '%s:%s:%s' % (platform, str(account).lower(), pid)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]


def _sha(text):
    return hashlib.sha256((text or '').encode('utf-8')).hexdigest()


def content_hash(rec):
    """SHA-256 over the parts of a record that describe the post itself."""
    core = {k: rec.get(k) for k in ('platform', 'url', 'account', 'post_id',
                                     'posted_at', 'text', 'tracker_text', 'media')}
    return _sha(json.dumps(core, sort_keys=True, ensure_ascii=False))


# ─────────────────────────────────────────────────────────────────────
# Fetch-layer memory: full text of recently fetched posts, by url
# ─────────────────────────────────────────────────────────────────────

_REMEMBER_MAX = 1500
_REMEMBER_AGE = 4 * 86400
_remembered = OrderedDict()          # canonical url -> (ts, dict)
_rem_lock = threading.Lock()


def remember(items):
    """Keep the full text of freshly fetched social posts for a few days, so
    a later flag can save what the post said even if the tracker only kept
    a 120-character title. Cheap, bounded, never raises."""
    if not ENABLED or not items:
        return
    now = _now()
    try:
        with _rem_lock:
            for it in items:
                if not isinstance(it, dict):
                    continue
                parsed = parse_post_url(it.get('url'), it.get('source'))
                if not parsed:
                    continue
                text = (it.get('body') or it.get('content') or it.get('description')
                        or it.get('title') or '')
                _remembered[parsed[3]] = (now, {
                    'text': str(text)[:TEXT_MAX],
                    'published': it.get('published') or it.get('publishedAt') or '',
                    'views': it.get('views'),
                    'forwarded_from': it.get('forwarded_from'),
                    'via': it.get('via') or it.get('source_type') or '',
                })
                _remembered.move_to_end(parsed[3])
            while len(_remembered) > _REMEMBER_MAX:
                _remembered.popitem(last=False)
            while _remembered:
                k, (ts, _) = next(iter(_remembered.items()))
                if now - ts <= _REMEMBER_AGE:
                    break
                _remembered.popitem(last=False)
    except Exception as e:
        with _lock:
            _stats['last_error'] = 'remember: %s' % type(e).__name__


def _recall(url):
    with _rem_lock:
        hit = _remembered.get(url)
    return hit[1] if hit else None


# ─────────────────────────────────────────────────────────────────────
# Flag intake (called by trackers; cheap, never blocks on the network)
# ─────────────────────────────────────────────────────────────────────

_queue = deque(maxlen=500)
_queued_keys = set()
_seen_flags = OrderedDict()           # (id, theatre, actor) -> ts, avoids re-queuing every scan
_SEEN_TTL = 6 * 3600
_worker = None
_worker_lock = threading.Lock()


def _level_of(entry):
    best = None
    for k, v in entry.items():
        if (k == 'level' or k.endswith('_level')) and isinstance(v, (int, float)):
            best = v if best is None else max(best, v)
    if best is None and isinstance(entry.get('severity'), (int, float)):
        best = entry['severity']
    return best


def _pool_index(pool):
    idx = {}
    for a in pool or []:
        if isinstance(a, dict):
            p = parse_post_url(a.get('url'), a.get('source') or a.get('source_type'))
            if p:
                idx[p[3]] = a
    return idx


def flag_items(items, theatre, actor=None, reason='tracker evidence', pool=None):
    """Queue social posts that a tracker flagged. items: dicts with at least
    'url' (and ideally 'title', 'source', 'published', a *_level field).
    Returns how many were queued."""
    if not ENABLED or not items:
        return 0
    pidx = None
    queued = 0
    now = _now()
    for it in items:
        if not isinstance(it, dict):
            continue
        src = it.get('source') or it.get('source_type')
        parsed = parse_post_url(it.get('url'), src)
        if not parsed and it.get('source_type') == 'lemmy':
            parsed = parse_post_url(it.get('url'), 'lemmy')
        if not parsed:
            continue
        platform, account, pid, curl = parsed
        _bump(flagged_seen=1)
        aid = post_id_for(platform, account, pid)
        act = it.get('_actor') or actor or ''
        fkey = (aid, theatre, act)
        with _lock:
            last = _seen_flags.get(fkey)
            if last and now - last < _SEEN_TTL:
                continue
            _seen_flags[fkey] = now
            while len(_seen_flags) > 4000:
                _seen_flags.popitem(last=False)
        if pidx is None:
            pidx = _pool_index(pool)
        pooled = pidx.get(curl) or {}
        mem = _recall(curl) or {}
        text = (mem.get('text') or pooled.get('body') or pooled.get('content')
                or pooled.get('description') or pooled.get('title')
                or it.get('description') or it.get('title') or '')
        job = {
            'id': aid, 'platform': platform, 'account': account, 'post_id': pid,
            'url': curl,
            'tracker_text': str(text)[:TEXT_MAX],
            'posted_at': (it.get('published') or it.get('publishedAt')
                          or mem.get('published') or pooled.get('published')
                          or pooled.get('publishedAt') or ''),
            'views': mem.get('views', pooled.get('views')),
            'forwarded_from': mem.get('forwarded_from') or pooled.get('forwarded_from'),
            'via': mem.get('via') or pooled.get('via') or '',
            'flag': {'theatre': theatre, 'actor': act, 'level': _level_of(it),
                     'reason': reason, 'title': str(it.get('title') or '')[:160],
                     'at': _iso(now)},
        }
        with _lock:
            if len(_queue) == _queue.maxlen:
                _stats['queue_drops'] += 1
            _queue.append(job)
            _stats['queued'] += 1
        queued += 1
    if queued:
        _ensure_worker()
    return queued


def flag_from_actors(actors, theatre, pool=None, reason='shown on tracker card'):
    """Every tracker keeps {actor_id: {..., 'top_articles': [...]}}. Queue the
    social posts among those evidence lists. Never raises."""
    if not ENABLED or not isinstance(actors, dict):
        return 0
    try:
        items = []
        for actor_id, ar in actors.items():
            if not isinstance(ar, dict):
                continue
            for art in ar.get('top_articles') or []:
                if isinstance(art, dict) and art.get('url'):
                    entry = dict(art)
                    entry['_actor'] = actor_id
                    items.append(entry)
        return flag_items(items, theatre, pool=pool, reason=reason)
    except Exception as e:
        with _lock:
            _stats['last_error'] = 'flag_from_actors: %s' % type(e).__name__
        return 0


# ─────────────────────────────────────────────────────────────────────
# Reading the post's own page (save time and re-check time)
# ─────────────────────────────────────────────────────────────────────

def parse_tg_embed(html):
    """Read a t.me/<channel>/<id>?embed=1 page.
    -> {'state': 'live'|'not_found'|'unknown', 'text', 'posted_at', 'media', 'views'}"""
    out = {'state': 'unknown', 'text': '', 'posted_at': '', 'media': [], 'views': None}
    if not BS4_OK or not html:
        return out
    soup = BeautifulSoup(html, 'html.parser')
    err = soup.select_one('.tgme_widget_message_error')
    if err is not None:
        msg = err.get_text(' ', strip=True).lower()
        # Telegram's own words for a removed or never-existing post.
        if 'not found' in msg or 'deleted' in msg:
            out['state'] = 'not_found'
        return out
    node = soup.select_one('div.tgme_widget_message[data-post]') or \
        soup.select_one('.tgme_widget_message')
    if node is None:
        return out
    out['state'] = 'live'
    tnode = node.select_one('.tgme_widget_message_text')
    if tnode is not None:
        for br in tnode.find_all('br'):
            br.replace_with('\n')
        out['text'] = tnode.get_text('', strip=False).strip()[:TEXT_MAX]
    tm = node.select_one('time[datetime]')
    if tm is not None:
        out['posted_at'] = tm.get('datetime') or ''
    media = []
    for im in node.select('.tgme_widget_message_photo_wrap'):
        media += [u.strip('\'"') for u in re.findall(r"url\(([^)]*)\)", im.get('style') or '')]
    for v in node.select('video[src]'):
        media.append(v.get('src'))
    out['media'] = [m for m in media if m and m.startswith('http')][:8]
    vnode = node.select_one('.tgme_widget_message_views')
    if vnode is not None:
        out['views'] = vnode.get_text(strip=True)
    return out


def _get(url, headers=None):
    if requests is None:
        return None
    h = {'User-Agent': USER_AGENT, 'Accept-Language': 'en'}
    h.update(headers or {})
    return requests.get(url, timeout=TIMEOUT, headers=h, allow_redirects=True)


def check_post(platform, account, pid, url):
    """Look at the original now. -> {'state': 'live'|'not_found'|'unknown', 'http': int|None, ...}"""
    try:
        if platform == 'telegram':
            r = _get('https://t.me/%s/%s?embed=1&mode=tme' % (account, pid))
            if r is None:
                return {'state': 'unknown', 'http': None}
            if r.status_code != 200:
                return {'state': 'unknown', 'http': r.status_code}
            res = parse_tg_embed(r.text)
            res['http'] = 200
            return res
        if platform == 'bluesky':
            at = 'at://%s/app.bsky.feed.post/%s' % (account, pid)
            if requests is None:
                return {'state': 'unknown', 'http': None}
            r = requests.get('https://public.api.bsky.app/xrpc/app.bsky.feed.getPostThread',
                             params={'uri': at, 'depth': 0, 'parentHeight': 0},
                             timeout=TIMEOUT, headers={'User-Agent': USER_AGENT})
            try:
                body = r.json()
            except Exception:
                body = {}
            return _bsky_state(r.status_code, body)
        if platform == 'lemmy':
            r = _get(url, headers={'Accept': 'application/activity+json'})
            if r is None:
                return {'state': 'unknown', 'http': None}
            if r.status_code in (404, 410):
                return {'state': 'not_found', 'http': r.status_code}
            if r.status_code == 200:
                try:
                    t = (r.json() or {}).get('type')
                except Exception:
                    t = None
                if t == 'Tombstone':
                    return {'state': 'not_found', 'http': 200}
                if t in ('Page', 'Note', 'Article'):
                    return {'state': 'live', 'http': 200}
            return {'state': 'unknown', 'http': r.status_code}
    except Exception as e:
        return {'state': 'unknown', 'http': None, 'error': type(e).__name__}
    return {'state': 'unknown', 'http': None}


def _bsky_state(status, body):
    body = body or {}
    if status == 200:
        thread = body.get('thread') or {}
        t = str(thread.get('$type') or '')
        if t.endswith('#notFoundPost'):
            return {'state': 'not_found', 'http': 200}
        if thread.get('post'):
            rec = (thread['post'].get('record') or {})
            return {'state': 'live', 'http': 200, 'text': (rec.get('text') or '')[:TEXT_MAX],
                    'posted_at': rec.get('createdAt') or ''}
        return {'state': 'unknown', 'http': 200}
    if status == 400 and body.get('error') == 'NotFound':
        return {'state': 'not_found', 'http': 400}
    return {'state': 'unknown', 'http': status}


# ─────────────────────────────────────────────────────────────────────
# Background worker: save queued posts, then do a few due re-checks
# ─────────────────────────────────────────────────────────────────────

def _ensure_worker():
    global _worker
    with _worker_lock:
        if _worker is not None and _worker.is_alive():
            return
        _worker = threading.Thread(target=_work, name='post-archive', daemon=True)
        _worker.start()


def _work():
    try:
        while True:
            with _lock:
                job = _queue.popleft() if _queue else None
            if job is None:
                break
            try:
                _save(job)
            except Exception as e:
                with _lock:
                    _stats['last_error'] = 'save: %s' % type(e).__name__
        recheck_due(RECHECK_BATCH)
    except Exception as e:
        with _lock:
            _stats['last_error'] = 'worker: %s' % type(e).__name__


def _day_key():
    return K_DAY + datetime.now(timezone.utc).strftime('%Y%m%d')


def _merge_flag(rec, flag):
    flags = rec.setdefault('flags', [])
    for f in flags:
        if f.get('theatre') == flag['theatre'] and f.get('actor') == flag['actor']:
            if (flag.get('level') or 0) > (f.get('level') or 0):
                f['level'] = flag['level']
            f['last_at'] = flag['at']
            return False
    flags.append(flag)
    del flags[:-10]
    return True


def _save(job, fetch=None):
    """Write one flagged post. fetch: override for check_post (tests)."""
    key = K_POST + job['id']
    raw = _r(['GET', key])
    if raw:
        try:
            rec = json.loads(raw)
        except Exception:
            rec = None
        if rec is not None:
            if _merge_flag(rec, job['flag']):
                rec['theatres'] = sorted({f.get('theatre') for f in rec['flags'] if f.get('theatre')})
                _r(['SET', key, json.dumps(rec, ensure_ascii=False), 'KEEPTTL'])
                _bump(flag_added=1)
            else:
                _bump(already_saved=1)
            return rec

    n_today = _r(['INCR', _day_key()])
    if n_today == 1:
        _r(['EXPIRE', _day_key(), 2 * 86400])
    if isinstance(n_today, int) and n_today > DAILY_NEW_MAX:
        _bump(daily_cap_hits=1)
        return None

    now = _now()
    text, text_source, media, posted_at = job['tracker_text'], 'tracker', [], job['posted_at']
    page = None
    if FETCH_POST and job['platform'] in ('telegram', 'bluesky'):
        page = (fetch or check_post)(job['platform'], job['account'], job['post_id'], job['url'])
        if page.get('state') == 'live':
            _bump(post_page_reads=1)
            if page.get('text'):
                text, text_source = page['text'], 'post_page'
            media = page.get('media') or []
            posted_at = page.get('posted_at') or posted_at
        else:
            _bump(post_page_failures=1)
    rec = {
        'id': job['id'], 'platform': job['platform'], 'url': job['url'],
        'account': job['account'], 'post_id': job['post_id'],
        'posted_at': posted_at, 'archived_at': _iso(now),
        'text': text or '', 'text_source': text_source, 'media': media,
        # What the tracker read, kept when the post page says something else
        # (an edit, or a longer Telethon body than the page shows).
        'tracker_text': (job['tracker_text'] if text_source == 'post_page'
                         and job['tracker_text'] and job['tracker_text'] != text else None),
        'views': (page or {}).get('views') or job.get('views'),
        'forwarded_from': job.get('forwarded_from'), 'via': job.get('via') or '',
        'flags': [job['flag']], 'theatres': [job['flag']['theatre']],
        'status': 'live' if (page or {}).get('state') == 'live' else 'unknown',
        'checks': [], 'archiver_version': __version__,
    }
    if page is not None:
        rec['checks'].append({'at': rec['archived_at'], 'state': page.get('state'),
                              'http': page.get('http'), 'when': 'save'})
    if (page or {}).get('state') == 'not_found':
        # Already gone by the time we got to it: keep the tracker's copy.
        rec['status'] = 'missing_once'
    rec['text_sha256'] = _sha(rec['text'])
    rec['content_sha256'] = content_hash(rec)
    first_check = now + RECHECK_AFTER_HOURS[0] * 3600
    rec['next_check'] = _iso(first_check)
    res = _rp([
        ['SET', key, json.dumps(rec, ensure_ascii=False), 'NX', 'EX', TTL_SEC],
        ['ZADD', K_INDEX, now, job['id']],
        ['ZADD', K_RECHECK, first_check, job['id']],
        ['ZREMRANGEBYRANK', K_INDEX, 0, -(MAX_POSTS + 1)],
    ])
    if not res or res[0] is None:
        if _r(['GET', key]):
            # Another instance saved it first: merge our flag into theirs.
            return _save(job, fetch)
        return None                     # storage error, already counted
    _bump(saved_new=1)
    return rec


def recheck_due(limit=RECHECK_BATCH, fetch=None, now=None):
    """Look at up to `limit` saved posts whose re-check is due. Each id is
    claimed with ZREM, so two instances never check the same post at once."""
    now = now if now is not None else _now()
    ids = _r(['ZRANGEBYSCORE', K_RECHECK, '-inf', now, 'LIMIT', 0, limit]) or []
    done = 0
    for pid in ids:
        if not _r(['ZREM', K_RECHECK, pid]):
            continue                                   # someone else took it
        key = K_POST + pid
        raw = _r(['GET', key])
        if not raw:
            continue
        try:
            rec = json.loads(raw)
        except Exception:
            continue
        res = (fetch or check_post)(rec['platform'], rec['account'], rec['post_id'], rec['url'])
        _bump(rechecks=1)
        state = res.get('state', 'unknown')
        rec.setdefault('checks', []).append({'at': _iso(now), 'state': state,
                                             'http': res.get('http'), 'when': 'recheck'})
        del rec['checks'][:-6]
        cmds = []
        if state == 'not_found':
            if rec.get('status') in ('missing_once', 'gone'):
                if rec.get('status') != 'gone':
                    rec['status'] = 'gone'
                    rec['gone_at'] = _iso(now)
                    cmds.append(['ZADD', K_GONE, now, pid])
                    _bump(marked_gone=1)
            else:
                rec['status'] = 'missing_once'
        elif state == 'live':
            rec['status'] = 'live'
        # 'unknown' leaves the status as it was.
        n_checks = sum(1 for c in rec['checks'] if c.get('when') == 'recheck')
        nxt = None
        if rec['status'] == 'missing_once':
            nxt = now + 3600                            # confirm soon
        elif rec['status'] != 'gone' and n_checks < len(RECHECK_AFTER_HOURS):
            try:
                base = datetime.fromisoformat(rec['archived_at']).timestamp()
            except Exception:
                base = now
            nxt = max(base + RECHECK_AFTER_HOURS[n_checks] * 3600, now + 600)
        rec['next_check'] = _iso(nxt) if nxt else None
        cmds.insert(0, ['SET', key, json.dumps(rec, ensure_ascii=False), 'KEEPTTL'])
        if nxt:
            cmds.append(['ZADD', K_RECHECK, nxt, pid])
        _rp(cmds)
        done += 1
    return done


# ─────────────────────────────────────────────────────────────────────
# Reading the archive
# ─────────────────────────────────────────────────────────────────────

def get_post(pid):
    if not re.match(r'^[0-9a-f]{16}$', pid or ''):
        return None
    raw = _r(['GET', K_POST + pid])
    try:
        return json.loads(raw) if raw else None
    except Exception:
        return None


def list_posts(limit=50, status=None, theatre=None, platform=None):
    limit = max(1, min(int(limit or 50), 200))
    src = K_GONE if status == 'gone' else K_INDEX
    ids = _r(['ZREVRANGE', src, 0, (limit * 4 if (status or theatre or platform) else limit) - 1]) or []
    if not ids:
        return []
    raws = _r(['MGET'] + [K_POST + i for i in ids]) or []
    out = []
    for raw in raws:
        if not raw:
            continue
        try:
            rec = json.loads(raw)
        except Exception:
            continue
        if status and status != 'gone' and rec.get('status') != status:
            continue
        if theatre and theatre not in (rec.get('theatres') or []):
            continue
        if platform and rec.get('platform') != platform:
            continue
        out.append(rec)
        if len(out) >= limit:
            break
    return out


def archive_status():
    with _lock:
        s = dict(_stats)
        s['queue'] = len(_queue)
    s.update({
        'version': __version__, 'enabled': ENABLED,
        'storage': 'upstash' if REDIS_OK else 'in-process only (lost on restart)',
        'saved_posts': _r(['ZCARD', K_INDEX]),
        'gone_posts': _r(['ZCARD', K_GONE]),
        'rechecks_pending': _r(['ZCARD', K_RECHECK]),
        'new_today': _r(['GET', _day_key()]) or 0,
        'limits': {'ttl_days': TTL_SEC // 86400, 'max_posts': MAX_POSTS,
                   'daily_new_max': DAILY_NEW_MAX, 'text_max': TEXT_MAX,
                   'recheck_after_hours': list(RECHECK_AFTER_HOURS)},
        'remembered_posts': len(_remembered),
        'credit': 'Design ideas from Bellingcat auto-archiver (MIT), '
                  'https://github.com/bellingcat/auto-archiver',
    })
    return s


def register_archive_routes(app):
    """GET /api/archive/posts, /api/archive/post/<id>, /api/archive/status."""
    from flask import jsonify, request

    @app.route('/api/archive/posts', methods=['GET'])
    def _archive_posts():
        st = request.args.get('status') or None
        if st not in (None, 'live', 'missing_once', 'gone', 'unknown'):
            st = None
        posts = list_posts(limit=request.args.get('limit', 50), status=st,
                           theatre=request.args.get('theatre') or None,
                           platform=request.args.get('platform') or None)
        return jsonify({'count': len(posts), 'posts': posts})

    @app.route('/api/archive/post/<pid>', methods=['GET'])
    def _archive_post(pid):
        rec = get_post(pid)
        if rec is None:
            return jsonify({'error': 'not found'}), 404
        rec = dict(rec)
        rec['content_sha256_matches'] = content_hash(rec) == rec.get('content_sha256')
        return jsonify(rec)

    @app.route('/api/archive/status', methods=['GET'])
    def _archive_status():
        return jsonify(archive_status())

    print('[PostArchive] v%s routes registered (storage: %s)'
          % (__version__, 'upstash' if REDIS_OK else 'in-process'))


# ─────────────────────────────────────────────────────────────────────
# Self-test (offline: no network, no Upstash)
# ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    REDIS_OK = False
    FETCH_POST = True
    fails = 0

    def check(name, cond):
        global fails
        print(('PASS ' if cond else 'FAIL ') + name)
        if not cond:
            fails += 1

    # URL recognition
    check('telegram url', parse_post_url('https://t.me/army21ye/12345')[:3] == ('telegram', 'army21ye', '12345'))
    check('telegram /s/ url', parse_post_url('https://t.me/s/QudsN/77?single')[3] == 'https://t.me/QudsN/77')
    check('bluesky url', parse_post_url('https://bsky.app/profile/a.bsky.social/post/3kabc')[0] == 'bluesky')
    check('lemmy needs lemmy source', parse_post_url('https://lemmy.world/post/123') is None)
    check('lemmy url', parse_post_url('https://lemmy.world/post/123', {'name': 'Lemmy c/world'})[0] == 'lemmy')
    check('news url ignored', parse_post_url('https://www.reuters.com/world/x') is None)
    check('channel page ignored', parse_post_url('https://t.me/army21ye') is None)

    # Embed page parsing (markup as t.me serves it)
    live_html = ('<div class="tgme_widget_message" data-post="army21ye/12345">'
                 '<a class="tgme_widget_message_photo_wrap" style="width:100px;'
                 'background-image:url(\'https://cdn4.telesco.pe/file/abc.jpg\')"></a>'
                 '<div class="tgme_widget_message_text">Line one<br/>Line two</div>'
                 '<span class="tgme_widget_message_views">12.3K</span>'
                 '<time datetime="2026-12-19T10:00:00+00:00">10:00</time></div>')
    p = parse_tg_embed(live_html)
    check('embed live', p['state'] == 'live')
    check('embed text keeps line break', p['text'] == 'Line one\nLine two')
    check('embed media link', p['media'] == ['https://cdn4.telesco.pe/file/abc.jpg'])
    check('embed time', p['posted_at'].startswith('2026-12-19T10:00'))
    gone_html = '<div class="tgme_widget_message_error">Post not found</div>'
    check('embed not found', parse_tg_embed(gone_html)['state'] == 'not_found')
    check('embed other error is unknown',
          parse_tg_embed('<div class="tgme_widget_message_error">Channel is private</div>')['state'] == 'unknown')
    check('embed junk is unknown', parse_tg_embed('<html>captcha</html>')['state'] == 'unknown')

    # Bluesky answers
    check('bsky notFoundPost', _bsky_state(200, {'thread': {'$type': 'app.bsky.feed.defs#notFoundPost'}})['state'] == 'not_found')
    check('bsky 400 NotFound', _bsky_state(400, {'error': 'NotFound'})['state'] == 'not_found')
    check('bsky live', _bsky_state(200, {'thread': {'post': {'record': {'text': 'hi'}}}})['state'] == 'live')
    check('bsky 429 unknown', _bsky_state(429, {})['state'] == 'unknown')

    # Full path: remember -> flag -> save -> re-check -> gone
    remember([{'url': 'https://t.me/army21ye/12345', 'body': 'FULL TEXT of a long Houthi statement',
               'published': '2026-12-19T10:00:00+00:00', 'views': 900, 'source': 'Telegram @army21ye'}])
    actors = {
        'houthis': {'top_articles': [
            {'title': 'FULL TEXT of a long...', 'url': 'https://t.me/army21ye/12345',
             'source': 'Telegram @army21ye', 'published': '2026-12-19T10:00:00+00:00',
             'maritime_level': 4, 'direct_strike_level': 2},
            {'title': 'Reuters piece', 'url': 'https://www.reuters.com/x', 'source': 'Reuters'},
        ]},
        'saudi': {'top_articles': [
            {'title': 'Lemmy post', 'url': 'https://lemmy.world/post/9',
             'source': {'name': 'Lemmy c/world'}, 'escalation_level': 3}]},
    }
    # Run the queue by hand (no worker thread) with a fake network.
    _ensure_worker_real = _ensure_worker
    _ensure_worker = lambda: None
    n = flag_from_actors(actors, 'yemen')
    check('two social posts queued, news skipped', n == 2)
    check('second scan does not re-queue', flag_from_actors(actors, 'yemen') == 0)

    answers = {'state': 'live'}

    def fake_fetch(platform, account, pid, url):
        if platform == 'telegram':
            return parse_tg_embed(live_html if answers['state'] == 'live' else gone_html)
        return {'state': 'unknown', 'http': None}

    saved = []
    while _queue:
        saved.append(_save(_queue.popleft(), fetch=fake_fetch))
    tg = [s for s in saved if s and s['platform'] == 'telegram'][0]
    lm = [s for s in saved if s and s['platform'] == 'lemmy'][0]
    check('telegram saved from post page', tg['text_source'] == 'post_page' and tg['text'] == 'Line one\nLine two')
    check('tracker full text kept beside it', tg['tracker_text'] == 'FULL TEXT of a long Houthi statement')
    check('lemmy saved from tracker text', lm['text_source'] == 'tracker' and lm['text'] == 'Lemmy post')
    check('flag level taken from max *_level', tg['flags'][0]['level'] == 4)
    check('hashes present and consistent', tg['text_sha256'] == _sha(tg['text'])
          and tg['content_sha256'] == content_hash(tg))
    check('listed', len(list_posts()) == 2)

    # Same post flagged by another theatre merges, no duplicate
    flag_items([{'url': 'https://t.me/army21ye/12345', 'title': 't', 'escalation_level': 3}], 'saudi_arabia', actor='houthis')
    _save(_queue.popleft(), fetch=fake_fetch)
    got = get_post(tg['id'])
    check('second theatre merged into same record', got['theatres'] == ['saudi_arabia', 'yemen'] and len(got['flags']) == 2)
    check('still two records', _r(['ZCARD', K_INDEX]) == 2)

    # If the post page fails, the remembered full text is used
    remember([{'url': 'https://t.me/QudsN/5', 'body': 'Remembered full body', 'source': 'Telegram @QudsN'}])
    flag_items([{'url': 'https://t.me/QudsN/5', 'title': 'Remembered...'}], 'lebanon', actor='hamas')
    r2 = _save(_queue.popleft(), fetch=lambda *a: {'state': 'unknown', 'http': 429})
    check('falls back to remembered text', r2['text'] == 'Remembered full body' and r2['status'] == 'unknown')

    # Re-checks: live, then gone twice -> gone
    t0 = _now() + 7 * 3600
    check('recheck runs when due', recheck_due(10, fetch=fake_fetch, now=t0) >= 1)
    check('live stays live', get_post(tg['id'])['status'] == 'live')
    answers['state'] = 'gone'
    _r(['ZADD', K_RECHECK, t0, tg['id']])
    recheck_due(10, fetch=fake_fetch, now=t0 + 60)
    check('first not-found -> missing_once', get_post(tg['id'])['status'] == 'missing_once')
    recheck_due(10, fetch=fake_fetch, now=t0 + 4000)
    g = get_post(tg['id'])
    check('second not-found -> gone, copy kept', g['status'] == 'gone' and g['text'] == 'Line one\nLine two')
    check('gone list', [p['id'] for p in list_posts(status='gone')] == [tg['id']])
    check('gone posts are not re-checked', _r(['ZRANGEBYSCORE', K_RECHECK, '-inf', '+inf']).count(tg['id']) == 0)

    # Unknown never turns a post gone
    _r(['ZADD', K_RECHECK, t0, lm['id']])
    recheck_due(10, fetch=lambda *a: {'state': 'unknown', 'http': 503}, now=t0 + 5000)
    check('unknown answer does not mark gone', get_post(lm['id'])['status'] == 'unknown')

    # Daily cap
    DAILY_NEW_MAX = 0
    flag_items([{'url': 'https://t.me/QudsN/6', 'title': 'x'}], 'lebanon', actor='hamas')
    check('daily cap stops new saves', _save(_queue.popleft(), fetch=fake_fetch) is None)

    # Disabled
    ENABLED = False
    check('disabled does nothing', flag_items([{'url': 'https://t.me/QudsN/7'}], 'x') == 0)

    check('status renders', archive_status()['saved_posts'] == 3)
    print('\n%d failure(s)' % fails)
    raise SystemExit(1 if fails else 0)
