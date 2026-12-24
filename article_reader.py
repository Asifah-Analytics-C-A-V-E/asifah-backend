"""
Asifah Analytics -- ARTICLE READER
v1.1.0 -- December 24 2026  |  portable, drop into any backend (same file everywhere)

v1.1.0  A site that gives no text twice in a call (a subscriber-only outlet,
        for example) gets no more slots in that call; they go to the next
        stories in line. Still at most ARTICLE_READER_MAX pages per call. The
        log names the sites that gave nothing. Found on Iran: 0 of 10 filled.
v1.0.1  One page is parsed at a time (_PARSE_LOCK). trafilatura 2.0.0 keeps one
        lxml parser for the whole process; two threads using it at once can
        corrupt memory and kill the server (Africa, Dec 24 2026). Downloads
        still run in parallel.
v1.0.0  December 19 2026, first version.

WHY THIS EXISTS
═══════════════════════════════════════════════════════════════════════
Most of what the trackers score is a headline plus a one-line teaser.
GDELT gives a title and nothing else (description == title), and many
outlet feeds give a single sentence. The statement a tracker is looking
for -- who warned whom, of what -- usually sits in the first two
paragraphs of the article, which nobody reads.

This module opens the article itself and keeps its LEDE (the opening
paragraphs, ~600 characters) for items whose own text is too thin to
classify. It does not touch items that already carry a real summary.

It also does a second job with the same library: for feeds that feed_health
says are dead or failing, it looks on the outlet's homepage for the feed
address the outlet publishes NOW, and lists it as a suggested replacement.
It never swaps a feed by itself.

Extraction: trafilatura (Apache-2.0, github.com/adbar/trafilatura).

WHAT IT WILL NOT DO
═══════════════════════════════════════════════════════════════════════
- Open Google News links. Those are encoded redirects that only resolve
  through Google's own scripts; asking for them gets a consent page, not
  an article. They are skipped and counted, never guessed at.
- Read whole articles into scoring. Only the lede, and only for thin items.
  Background paragraphs ("last year Tehran also threatened...") would
  otherwise trip phrase matches about events that are not happening now.
- Spend unbounded time. Per call: at most ARTICLE_READER_MAX articles,
  ARTICLE_READER_THREADS at once, ARTICLE_READER_TIMEOUT seconds each,
  ARTICLE_READER_DEADLINE seconds in all. Results (including "nothing
  usable") are cached in Upstash for a week, so a scan every 15 minutes
  does not re-open the same pages.
- Open a URL a visitor typed. The feed finder only looks at hosts that
  this backend's own feed_health records already list.

SWITCHES (env)
═══════════════════════════════════════════════════════════════════════
  ARTICLE_READER_ENABLED   '1' (default) / '0' turns enrichment off
  ARTICLE_READER_MAX       articles opened per call      (default 10)
  ARTICLE_READER_THREADS   parallel fetches              (default 4)
  ARTICLE_READER_TIMEOUT   seconds per page              (default 8)
  ARTICLE_READER_DEADLINE  seconds per call, all pages   (default 25)
  ARTICLE_READER_THIN      description shorter than this counts as thin
                           (default 120 characters)

USAGE
═══════════════════════════════════════════════════════════════════════
    from article_reader import enrich_thin_articles
    articles = enrich_thin_articles(articles, label='iran')
        # thin items get description = lede, 'lede_source' = 'article'

    from article_reader import register_feed_finder_routes
    register_feed_finder_routes(app, 'me')
        # GET /api/feeds/replacements  -> suggestions for dead feeds

    python3 article_reader.py      # offline self-test, no network

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
import json
import time
import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from datetime import datetime, timezone

try:
    import requests
except ImportError:
    requests = None

try:
    import trafilatura
    from trafilatura.feeds import determine_feed, FeedParameters
    TRAFILATURA_OK = True
except Exception as _e:          # missing or broken install: module degrades to no-ops
    trafilatura = None
    TRAFILATURA_OK = False
    print('[ArticleReader] trafilatura unavailable (%s) -- enrichment off'
          % str(_e)[:80])

__version__ = '1.1.0'

# trafilatura 2.0.0 shares one lxml parser between all threads, and lxml then
# shares one name table. Reading or editing two pages at once can corrupt it
# ("double free or corruption", exit 134). See trafilatura issue 925. So every
# call into trafilatura that parses a page holds this lock.
_PARSE_LOCK = threading.Lock()


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


ENABLED   = os.environ.get('ARTICLE_READER_ENABLED', '1') != '0'
MAX_PER_CALL = _env_int('ARTICLE_READER_MAX', 10)
THREADS   = _env_int('ARTICLE_READER_THREADS', 4)
TIMEOUT   = _env_int('ARTICLE_READER_TIMEOUT', 8)
DEADLINE  = _env_int('ARTICLE_READER_DEADLINE', 25)
THIN_CHARS = _env_int('ARTICLE_READER_THIN', 120)
HOST_MISSES = 2          # empty reads from one site, with none good, before moving on
LEDE_CHARS = 600
MAX_PAGE_BYTES = 2_000_000
CACHE_TTL = 7 * 24 * 3600
FINDER_TTL = 24 * 3600
KEY_PREFIX = 'artread:'
USER_AGENT = ('Mozilla/5.0 (compatible; AsifahAnalytics/1.0; '
              '+https://asifahanalytics.com)')

UPSTASH_URL = (os.environ.get('UPSTASH_REDIS_URL')
               or os.environ.get('UPSTASH_REDIS_REST_URL'))
UPSTASH_TOKEN = (os.environ.get('UPSTASH_REDIS_TOKEN')
                 or os.environ.get('UPSTASH_REDIS_REST_TOKEN'))
REDIS_OK = bool(UPSTASH_URL and UPSTASH_TOKEN and requests is not None)

# Hosts whose links cannot be opened as articles (encoded redirects, social
# platforms with their own readers, PDFs/video). Matched on the host suffix.
SKIP_HOSTS = (
    'news.google.com', 't.me', 'telegram.me', 'bsky.app', 'reddit.com',
    'x.com', 'twitter.com', 'youtube.com', 'youtu.be', 'facebook.com',
    'instagram.com', 'tiktok.com', 'nitter.net',
)
SKIP_EXT = ('.pdf', '.mp4', '.mp3', '.jpg', '.png', '.zip')

_stats_lock = threading.Lock()
_stats = {'calls': 0, 'thin': 0, 'opened': 0, 'cache_hits': 0, 'filled': 0,
          'empty': 0, 'skipped_host': 0, 'errors': 0, 'deadline_cut': 0,
          'last_call': None}


def _bump(**kw):
    with _stats_lock:
        for k, v in kw.items():
            _stats[k] = _stats.get(k, 0) + v


# ─────────────────────────────────────────────────────────────────────
# Upstash (same REST pattern as feed_health / gdelt_gateway)
# ─────────────────────────────────────────────────────────────────────

def _redis(cmd, timeout=4):
    if not REDIS_OK:
        return None
    try:
        r = requests.post(UPSTASH_URL,
                          headers={'Authorization': 'Bearer %s' % UPSTASH_TOKEN},
                          json=cmd, timeout=timeout)
        if r.ok:
            return (r.json() or {}).get('result')
    except Exception as e:
        print('[ArticleReader] redis error: %s' % str(e)[:90])
    return None


def _ckey(kind, s):
    return '%s%s:%s' % (KEY_PREFIX, kind, hashlib.md5(s.encode('utf-8')).hexdigest()[:20])


def _cache_get(kind, s):
    raw = _redis(['GET', _ckey(kind, s)])
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None


def _cache_set(kind, s, value, ttl):
    _redis(['SET', _ckey(kind, s), json.dumps(value), 'EX', str(int(ttl))])


# ─────────────────────────────────────────────────────────────────────
# Text helpers
# ─────────────────────────────────────────────────────────────────────

_TAG_RE = re.compile(r'<[^>]+>')
_WS_RE = re.compile(r'\s+')


def plain(text):
    """Strip HTML tags and squeeze whitespace."""
    return _WS_RE.sub(' ', _TAG_RE.sub(' ', str(text or ''))).strip()


def host_of(url):
    try:
        s = str(url or '')
        if '//' not in s:
            return ''
        return s.split('//', 1)[1].split('/', 1)[0].split('@')[-1].split(':')[0].lower()
    except Exception:
        return ''


def can_open(url):
    """True for an http(s) article link this module is willing to fetch."""
    u = str(url or '').strip()
    if not u.lower().startswith(('http://', 'https://')):
        return False
    h = host_of(u)
    if not h or '.' not in h:
        return False
    if any(h == s or h.endswith('.' + s) for s in SKIP_HOSTS):
        return False
    path = u.split('?', 1)[0].lower()
    if path.endswith(SKIP_EXT):
        return False
    return True


def is_thin(article):
    """Does this item lack enough text to classify?

    Thin = no description, description that only repeats the title, or a
    description shorter than THIN_CHARS once HTML is stripped.
    """
    title = plain(article.get('title'))
    desc = plain(article.get('description') or article.get('snippet'))
    if not desc:
        return True
    if title and desc.lower().startswith(title.lower()[:60]) and len(desc) < len(title) + 40:
        return True
    return len(desc) < THIN_CHARS


def lede_from_text(text, limit=LEDE_CHARS):
    """The opening paragraphs, cut at a sentence end near `limit`."""
    paras = [p.strip() for p in str(text or '').split('\n') if len(p.strip()) > 40]
    if not paras:
        return ''
    out = ''
    for p in paras:
        out = (out + ' ' + p).strip()
        if len(out) >= limit:
            break
    if len(out) > limit:
        cut = out[:limit]
        dot = max(cut.rfind('. '), cut.rfind('." '), cut.rfind('.” '))
        out = cut[:dot + 1] if dot > limit // 2 else cut.rsplit(' ', 1)[0] + '...'
    return out


def extract_lede(html, url=None):
    """Main text of an article page, reduced to its lede. '' if none."""
    if not TRAFILATURA_OK or not html:
        return ''
    with _PARSE_LOCK:
        try:
            text = trafilatura.extract(html, url=url, include_comments=False,
                                       include_tables=False, favor_precision=True,
                                       deduplicate=True)
        except Exception:
            return ''
    return lede_from_text(text)


def _fetch_html(url, timeout=None):
    """GET a page; returns (html bytes or None, 200 or an error string)."""
    if requests is None:
        return None, 'no requests'
    try:
        r = requests.get(url, timeout=timeout or TIMEOUT, stream=True,
                         headers={'User-Agent': USER_AGENT,
                                  'Accept': 'text/html,application/xhtml+xml'},
                         allow_redirects=True)
        ctype = (r.headers.get('Content-Type') or '').lower()
        if r.status_code != 200:
            r.close()
            return None, 'HTTP %s' % r.status_code
        if ctype and 'html' not in ctype and 'xml' not in ctype:
            r.close()
            return None, 'not html (%s)' % ctype[:30]
        body = r.raw.read(MAX_PAGE_BYTES + 1, decode_content=True)
        r.close()
        if len(body) > MAX_PAGE_BYTES:
            return None, 'page too large'
        # Bytes, not str: trafilatura detects the page's own encoding, which
        # requests gets wrong for Arabic/Persian pages sent without a charset.
        return body, 200
    except Exception as e:
        return None, '%s' % type(e).__name__


def read_lede(url):
    """Lede for one URL, cache first. Returns (lede, from_cache)."""
    cached = _cache_get('lede', url)
    if cached is not None:
        _bump(cache_hits=1)
        return cached.get('lede', ''), True
    html, status = _fetch_html(url)
    _bump(opened=1)
    lede = extract_lede(html, url) if html else ''
    if status != 200:
        _bump(errors=1)
    # Cache failures too (shorter), so a paywall is not re-hit every scan.
    _cache_set('lede', url, {'lede': lede, 'status': status, 'at': int(time.time())},
               CACHE_TTL if lede else CACHE_TTL // 7)
    return lede, False


# ─────────────────────────────────────────────────────────────────────
# Public: enrichment
# ─────────────────────────────────────────────────────────────────────

def enrich_thin_articles(articles, label='', max_items=None):
    """Fill thin items' description with the article's lede.

    Mutates and returns the same list. Items gain:
        description  the lede (only if it adds text)
        lede_source  'article'
        desc_orig    what the description was before (kept for display)
    Order of preference: items listed first are opened first, so callers
    that sort by weight or recency get their best items read.
    """
    if not ENABLED or not TRAFILATURA_OK or not articles:
        return articles
    _bump(calls=1)
    t0 = time.time()
    limit = max_items if max_items is not None else MAX_PER_CALL

    todo, seen, skipped = [], set(), 0
    for a in articles:
        if not isinstance(a, dict) or a.get('lede_source'):
            continue
        if not is_thin(a):
            continue
        url = str(a.get('url') or a.get('link') or '').strip()
        if not can_open(url):
            skipped += 1
            continue
        if url in seen:
            continue
        seen.add(url)
        todo.append(url)
        if len(todo) >= limit * 20:      # a long enough line to draw from
            break
    if not todo or limit <= 0:
        _bump(skipped_host=skipped)
        return articles

    by_url = {}
    for a in articles:
        if isinstance(a, dict):
            u = str(a.get('url') or a.get('link') or '').strip()
            if u in seen:
                by_url.setdefault(u, []).append(a)

    filled = empty = asked = 0
    good, misses = {}, {}                # per site, this call only
    line = iter(todo)
    futures = {}

    def ask_next():
        """Open the next story in line, passing over sites that give nothing."""
        nonlocal asked
        if asked >= limit:
            return False
        for u in line:
            h = host_of(u)
            if misses.get(h, 0) >= HOST_MISSES and not good.get(h):
                continue
            futures[pool.submit(read_lede, u)] = u
            asked += 1
            return True
        return False

    pool = ThreadPoolExecutor(max_workers=max(1, THREADS))
    try:
        while len(futures) < max(1, THREADS) and ask_next():
            pass
        pending = set(futures)
        while pending:
            left = DEADLINE - (time.time() - t0)
            if left <= 0:
                _bump(deadline_cut=len(pending))
                break
            done, pending = wait(pending, timeout=left, return_when=FIRST_COMPLETED)
            for f in done:
                u = futures.pop(f)
                h = host_of(u)
                try:
                    lede, _ = f.result()
                except Exception:
                    lede = ''
                if lede:
                    good[h] = good.get(h, 0) + 1
                else:
                    misses[h] = misses.get(h, 0) + 1
                if lede and len(lede) > len(plain(by_url[u][0].get('description'))) + 20:
                    for a in by_url[u]:
                        a['desc_orig'] = a.get('description', '')
                        a['description'] = lede
                        a['lede_source'] = 'article'
                    filled += 1
                else:
                    empty += 1
            while len(futures) < max(1, THREADS) and ask_next():
                pass
            pending = set(futures)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    no_text = sorted((h for h in misses if not good.get(h)), key=lambda h: -misses[h])
    _bump(thin=asked, skipped_host=skipped, filled=filled, empty=empty)
    with _stats_lock:
        _stats['last_call'] = {'label': label, 'thin': asked, 'filled': filled,
                               'empty': empty, 'skipped_host': skipped,
                               'no_text_from': no_text[:5],
                               'seconds': round(time.time() - t0, 1),
                               'at': datetime.now(timezone.utc).isoformat()}
    print('[ArticleReader] %s: %d thin, %d filled from the article, %d empty, '
          '%d links not openable (Google News etc), %.1fs%s'
          % (label or '-', asked, filled, empty, skipped, time.time() - t0,
             ' -- no text from: ' + ', '.join('%s (%d)' % (h, misses[h]) for h in no_text[:5])
             if no_text else ''))
    return articles


def reader_status():
    with _stats_lock:
        s = dict(_stats)
    s.update({'version': __version__, 'enabled': ENABLED,
              'trafilatura': TRAFILATURA_OK and getattr(trafilatura, '__version__', '?'),
              'cache': 'upstash' if REDIS_OK else 'none'})
    return s


# ─────────────────────────────────────────────────────────────────────
# Public: replacement finder for dead feeds
# ─────────────────────────────────────────────────────────────────────

_FEED_TYPES = ('application/rss+xml', 'application/atom+xml', 'application/rdf+xml',
               'application/xml', 'text/xml')


def feeds_on_page(html, page_url):
    """Feed addresses an HTML page advertises (link rel=alternate + obvious links)."""
    if not TRAFILATURA_OK or not html:
        return []
    if isinstance(html, bytes):
        try:
            from trafilatura.utils import decode_file
            html = decode_file(html)
        except Exception:
            html = html.decode('utf-8', errors='replace')
    h = host_of(page_url)
    base = page_url.split('//', 1)[0] + '//' + h
    with _PARSE_LOCK:
        try:
            params = FeedParameters(base, h, page_url)
            found = determine_feed(html, params) or []
        except Exception:
            found = []
    out = []
    for u in found:
        if u not in out and u.lower().startswith(('http://', 'https://')):
            out.append(u)
    return out[:8]


def _feed_items(url):
    """How many items a candidate feed returns now (0 if not a feed)."""
    if requests is None:
        return 0
    try:
        r = requests.get(url, timeout=TIMEOUT, headers={'User-Agent': USER_AGENT})
        if r.status_code != 200:
            return 0
        body = r.text[:MAX_PAGE_BYTES]
        return len(re.findall(r'<item[\s>]', body, re.I)) or \
            len(re.findall(r'<entry[\s>]', body, re.I))
    except Exception:
        return 0


def suggest_for_host(host, dead_url=''):
    """Look at https://host/ for feeds it publishes now. Cached a day."""
    cached = _cache_get('finder', host)
    if cached is not None:
        return cached
    home = 'https://%s/' % host
    html, status = _fetch_html(home, timeout=TIMEOUT)
    result = {'host': host, 'dead_feed': dead_url, 'homepage_status': status,
              'checked_at': datetime.now(timezone.utc).isoformat(), 'candidates': []}
    if html:
        for cand in feeds_on_page(html, home):
            if cand.rstrip('/') == str(dead_url).rstrip('/'):
                continue
            n = _feed_items(cand)
            result['candidates'].append({'url': cand, 'items_now': n})
        result['candidates'].sort(key=lambda c: -c['items_now'])
    _cache_set('finder', host, result, FINDER_TTL)
    return result


_finder_lock = threading.Lock()
_finder_running = {}


def suggest_replacements(backend, max_hosts=6):
    """Suggestions for this backend's dead / failing feeds.

    Returns what is cached now, and looks up up to `max_hosts` uncached
    hosts in the background, so the endpoint answers fast. Call again a
    minute later for the rest.
    """
    try:
        from feed_health import feed_report
    except Exception as e:
        return {'state': 'no_feed_health', 'reason': str(e)[:80]}
    rpt = feed_report(backend, include_healthy=False)
    if rpt.get('state') != 'assessed':
        return {'state': rpt.get('state'), 'reason': rpt.get('reason')}

    wanted = {}
    for name, f in (rpt.get('feeds') or {}).items():
        if f.get('status') not in ('dead', 'failing', 'never_worked'):
            continue
        fid = str(f.get('feed_id') or '')
        h = host_of(fid)
        if not h or not can_open(fid):
            continue          # Google News routes, social, non-URL ids
        wanted.setdefault(h, {'feed': name, 'url': fid, 'status': f.get('status'),
                              'why': f.get('why')})

    ready, queued = [], []
    for h, info in sorted(wanted.items()):
        c = _cache_get('finder', h)
        if c is not None:
            c = dict(c, feed=info['feed'], status=info['status'])
            ready.append(c)
        else:
            queued.append(h)

    to_run = []
    with _finder_lock:
        for h in queued:
            if len(to_run) >= max_hosts:
                break
            if _finder_running.get(h, 0) > time.time() - 120:
                continue
            _finder_running[h] = time.time()
            to_run.append(h)

    def _bg(hosts):
        for h in hosts:
            try:
                suggest_for_host(h, wanted[h]['url'])
            except Exception as e:
                print('[ArticleReader] finder %s: %s' % (h, str(e)[:80]))
            finally:
                with _finder_lock:
                    _finder_running.pop(h, None)
    if to_run:
        threading.Thread(target=_bg, args=(to_run,), daemon=True).start()

    return {
        'state': 'ok',
        'backend': backend,
        'note': ('Suggestions only. Nothing is swapped automatically: a '
                 'candidate with items_now > 0 is a feed the outlet publishes '
                 'today, but whether it covers the same section is for a person '
                 'to judge.'),
        'dead_or_failing_hosts': len(wanted),
        'ready': ready,
        'still_looking': [h for h in queued],
        'looking_now': to_run,
    }


def register_feed_finder_routes(app, backend):
    """GET /api/feeds/replacements and /api/feeds/article-reader."""
    from flask import jsonify

    @app.route('/api/feeds/replacements', methods=['GET'])
    def _feed_replacements():
        return jsonify(suggest_replacements(backend))

    @app.route('/api/feeds/article-reader', methods=['GET'])
    def _article_reader_status():
        return jsonify(reader_status())

    print('[ArticleReader] v%s routes registered for %s' % (__version__, backend))


# ─────────────────────────────────────────────────────────────────────
# Self-test (offline: no network, no Upstash)
# ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    # (module level: plain assignment rebinds the global)
    REDIS_OK = False
    fails = 0

    def check(name, cond):
        global fails
        print(('PASS ' if cond else 'FAIL ') + name)
        if not cond:
            fails += 1

    check('1 trafilatura imports', TRAFILATURA_OK)
    check('2 google news not openable', not can_open('https://news.google.com/rss/articles/CBMi'))
    check('3 telegram not openable', not can_open('https://t.me/QudsN/123'))
    check('4 outlet openable', can_open('https://www.reuters.com/world/middle-east/x-2026-12-19/'))
    check('5 pdf not openable', not can_open('https://example.org/report.pdf'))
    check('6 title-only is thin', is_thin({'title': 'Iran warns US', 'description': 'Iran warns US'}))
    check('7 real summary not thin', not is_thin({'title': 'x', 'description': 'y' * 200}))
    check('8 html-only teaser is thin', is_thin({'title': 't', 'description': '<a href="u">Read</a>'}))

    page = """<html><head><title>IRGC warns</title>
    <link rel="alternate" type="application/rss+xml" href="/rss/world.xml">
    </head><body><nav>Home | World | Sport</nav>
    <article><h1>IRGC commander warns of response</h1>
    <p>TEHRAN -- A senior commander of Iran's Islamic Revolutionary Guard Corps
    warned on Friday that any attack on Iranian territory would draw an
    immediate response against bases in the region, state media reported.</p>
    <p>The statement came a day after the US moved a second carrier group into
    the Arabian Sea, according to two officials who spoke on condition of
    anonymity because they were not authorised to brief reporters.</p>
    <p>Last year Tehran made similar threats that were not carried out, and
    analysts cautioned against reading too much into the timing of the remarks.</p>
    <p>Officials in Washington declined to comment on the deployment.</p>
    </article><footer>Copyright</footer></body></html>"""
    lede = extract_lede(page, 'https://www.example-news.com/world/irgc')
    check('9 lede extracted', 'Revolutionary Guard' in lede)
    check('10 lede bounded', 0 < len(lede) <= LEDE_CHARS + 5)
    check('11 nav/footer dropped', 'Sport' not in lede and 'Copyright' not in lede)
    feeds = feeds_on_page(page, 'https://www.example-news.com/')
    check('12 feed link found', any(f.endswith('/rss/world.xml') for f in feeds))

    # enrichment with the network stubbed
    calls = []

    def fake_read(url):
        calls.append(url)
        return (lede if 'outlet' in url else ''), False
    _real = read_lede
    read_lede = fake_read
    arts = [
        {'title': 'IRGC commander warns', 'description': 'IRGC commander warns',
         'url': 'https://outlet.example.com/a'},
        {'title': 'Dup', 'description': '', 'url': 'https://outlet.example.com/a'},
        {'title': 'Google item', 'description': '', 'url': 'https://news.google.com/rss/articles/x'},
        {'title': 'Rich', 'description': 'z' * 300, 'url': 'https://outlet.example.com/b'},
        {'title': 'Paywalled', 'description': '', 'url': 'https://pay.example.com/c'},
    ]
    enrich_thin_articles(arts, label='selftest')
    read_lede = _real
    check('13 thin item filled', arts[0].get('lede_source') == 'article'
          and 'Revolutionary Guard' in arts[0]['description'])
    check('14 duplicate url filled once, both items updated',
          calls.count('https://outlet.example.com/a') == 1 and arts[1].get('lede_source') == 'article')
    check('15 google news untouched', 'lede_source' not in arts[2])
    check('16 rich item untouched', 'lede_source' not in arts[3] and 'https://outlet.example.com/b' not in calls)
    check('17 empty lede leaves item as it was', 'lede_source' not in arts[4] and arts[4]['description'] == '')
    check('18 original kept', arts[0].get('desc_orig') == 'IRGC commander warns')
    check('19 stats recorded', reader_status()['last_call']['filled'] == 1)

    # one site that never gives text must not take every slot
    opened = []

    def fake_read2(url):
        opened.append(url)
        time.sleep(0.01)
        return ('' if 'wall' in url else lede), False
    read_lede = fake_read2
    many = [{'title': 'w%d' % i, 'description': '', 'url': 'https://wall.example.com/%d' % i}
            for i in range(30)]
    many += [{'title': 'g%d' % i, 'description': '', 'url': 'https://site%d.example.com/a' % i}
             for i in range(30)]
    enrich_thin_articles(many, label='selftest-wall', max_items=10)
    check('20 never more pages than the limit', len(opened) == 10)
    check('21 blocked site stops taking slots', sum(1 for u in opened if 'wall' in u) <= THREADS + 1)
    check('22 the freed slots are filled', sum(1 for a in many if a.get('lede_source')) >= 5)
    check('23 the log can name the site', reader_status()['last_call']['no_text_from'] == ['wall.example.com'])
    opened.clear()
    ok = [{'title': 'g%d' % i, 'description': '', 'url': 'https://outlet.example.com/%d' % i}
          for i in range(30)]
    enrich_thin_articles(ok, label='selftest-ok', max_items=10)
    check('24 a working site keeps the first ten, as before',
          [i for i, a in enumerate(ok) if a.get('lede_source')] == list(range(10)))
    read_lede = _real

    ENABLED = False
    a2 = [{'title': 't', 'description': '', 'url': 'https://outlet.example.com/z'}]
    enrich_thin_articles(a2)
    check('25 switch off = no change', 'lede_source' not in a2[0])

    print('\n%s (%d failed)' % ('ALL PASS' if not fails else 'FAILURES', fails))
    raise SystemExit(1 if fails else 0)
