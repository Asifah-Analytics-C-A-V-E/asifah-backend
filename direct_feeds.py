"""
direct_feeds.py -- Asifah Analytics -- SHARED MODULE (byte-identical on all 5 backends)
v1.0.0 -- 27 December 2026
v1.1.0 -- 27 December 2026: notes what fill() read, so that scan_health.py can judge the scan.

NEWS STRAIGHT FROM THE OUTLETS WHEN GOOGLE REFUSES A SEARCH.

On Dec 27 2026 Google News refused one search for Afghanistan. That search brings
27 of the tracker's 90 Google stories, and the country fell from L4 to L2.

WHAT THIS FILE DOES
A tracker calls fill() after its own searches. If Google answered every search,
fill() adds nothing, so a normal scan reads exactly what it read before. If Google
refused a search, fill() reads the country's own list of free public feeds
(direct_feeds_list.py) and returns their stories, in the shape the tracker uses.

THE RULES
  * Only stories about the country. Each feed goes through the country's word
    list, so a neighbor's news does not count. A feed about one country is read
    by headline and summary, a feed about a region by headline only.
  * Only fresh stories with a date, a link and a headline, from the tracker's own
    window (a week at most).
  * The source is the outlet's real name. When this scan already holds a story
    from the same outlet under another name ("premiumtimesng.com" and "Premium
    Times"), the name it already has is used, so one outlet never counts as two.
  * A story counts once. A headline that is already in the scan, or that two
    feeds share (a wire story), is taken once.
  * No more stories than the refused searches would have brought: PER_SEARCH for
    each refused search, MAX_ADDED at most, MAX_PER_FEED from one outlet.
  * A dead feed costs its timeout and nothing else. Every read is recorded in
    feed_health.py as "direct: <outlet>", so /health/full names it.
  * On a scan with no refused search it checks at most CHECKS_PER_SCAN feeds, each
    once a day at most, and throws the stories away. A feed that is only read in
    an emergency would otherwise be found dead in that emergency.

It never raises. If anything here breaks, the tracker gets an empty list.

PUBLIC API
  fill(tracker, articles, days=7, named_source=False, pool=False) -> list of new stories
  searches(pool=False)                                            -> (made, refused)
  take_filled()                    -> {'outlets', 'stories'} of this scan's fill(), or None

To switch it off without a new version: set DIRECT_FEEDS=0 on the server.
"""

import html
import os
import re
import threading
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests

try:
    import feedparser
except ImportError:
    feedparser = None

__version__ = '1.1.0'

USER_AGENT = 'Mozilla/5.0 (compatible; AsifahAnalytics/1.0; +https://asifahanalytics.com)'
TIMEOUT = (5, 10)
READ_SECONDS = 12               # one feed, start to end
TOTAL_SECONDS = 30              # no new feed is opened after this
MAX_BYTES = 800 * 1024          # newest stories come first, so a cut feed loses old ones
PER_SEARCH = 20                 # about what one refused search brings after the repeats go
MAX_ADDED = 40
MAX_PER_FEED = 12
WINDOW = 900                    # seconds, the same as search_health.DEFAULT_WINDOW
CHECK_EVERY = 20 * 3600
CHECKS_PER_SCAN = 2

_lock = threading.Lock()
_checked = {}                   # feed address -> time of its last read in this process
_filled = {}                    # thread -> (time, outlets with news of the country, stories added)


# ── Text ────────────────────────────────────────────────────────────────
def fold(text):
    t = html.unescape(str(text or '')).replace('\u2019', "'").replace('\u2018', "'")
    t = unicodedata.normalize('NFKD', t)
    return ''.join(c for c in t if not unicodedata.combining(c)).lower()


def _plain(text, size):
    return ' '.join(re.sub(r'<[^>]*>?', ' ', html.unescape(str(text or ''))).split())[:size]


_ARABIC = re.compile(r'[\u0600-\u06ff]')
_patterns = {}


def _pattern(words):
    """Whole words; a * ends an open one. Arabic-script words also match with a
    prefix joined to them. No words: a pattern that never matches."""
    key = tuple(words or ())
    if key not in _patterns:
        parts = []
        for w in key:
            w = fold(w)
            body = re.escape(w.rstrip('*')).replace(r'\ ', r'\s+')
            parts.append(body if _ARABIC.search(w) else r'(?<!\w)%s%s' % (body, r'\w*' if w.endswith('*') else r'(?!\w)'))
        _patterns[key] = re.compile('|'.join(parts) or r'(?!)')
    return _patterns[key]


def _about(country, text, region=False):
    """Does the text name the country? A regional outlet is not held to the
    country's `local` words, which mean something else elsewhere."""
    text = _pattern(country.get('without')).sub(' ', fold(text))
    return bool(_pattern(country['words']).search(text)
                or (not region and _pattern(country.get('local')).search(text)))


# A program of many stories ("Amu TV 6pm News 26 December") is not a story.
_BULLETIN = re.compile(r'\b\d{1,2}(?::\d\d)?\s?[ap]\.?m\.?\s+news\b|\bnews (?:bulletin|headlines|round-?up)\b|\bnewspaper headlines\b', re.I)


def _key(title):
    return re.sub(r'\W+', '', fold(title))[:90]


def _words(title):
    return frozenset(w for w in re.findall(r'\w+', fold(title)) if len(w) > 3)


def _same_story(words, seen):
    """A wire story that two outlets print with a word or two changed."""
    if len(words) < 5:
        return False
    return any(len(words & s) >= 0.8 * len(words | s) for s in seen if len(s) >= 5)


# ── Outlet names ────────────────────────────────────────────────────────
def _brand(name):
    n = re.sub(r'^https?://', '', fold(name)).split('/')[0]
    if re.match(r'^[\w.-]+\.[a-z]{2,}$', n):                        # a domain: keep its own part
        parts = [p for p in n.split('.') if p not in ('www', 'en', 'fr', 'ar', 'es', 'english', 'm', 'news')]
        n = parts[0] if parts else n
    return re.sub(r'^the(?=\w{4})|\W+', '', re.sub(r'\bthe\s+', '', n))


def _names_in(articles):
    """{brand: name} for every outlet the scan already holds."""
    out = {}
    for a in articles or []:
        if not isinstance(a, dict):
            continue
        src = a.get('source')
        src = src.get('name') if isinstance(src, dict) else src
        title = str(a.get('title') or '')
        tail = title.rsplit(' - ', 1)[1].strip() if ' - ' in title else ''
        for name in (a.get('outlet'), tail if len(tail) <= 60 else '', src):
            name = str(name or '').strip()
            if name and len(name) <= 60 and not re.search(r'[+%=:]|^r/|google|gdelt|telegram|bluesky', name, re.I):
                out.setdefault(_brand(name), name)
    return out


def _outlet(feed, held):
    """The name to file this feed's stories under."""
    for alias in (feed['name'],) + tuple(feed.get('aka') or ()):
        b = _brand(alias)
        if b and b in held:
            return held[b]
    return feed['name']


# ── Refused searches ────────────────────────────────────────────────────
def searches(pool=False, now=None):
    """(made, refused): this scan's Google News searches, from search_health.py.
    A tracker that searches in worker threads has none of its own in its scan
    thread; with pool=True the backend's searches of the last minutes count."""
    try:
        import search_health
        start = (now or time.time()) - WINDOW
        me = threading.get_ident()
        with search_health._lock:
            rows = [r for r in search_health._records if r[0] >= start]
        if not pool:
            rows = [r for r in rows if r[1] == me]
        return len(rows), sum(1 for r in rows if not r[2])
    except Exception:
        return 0, 0


# ── Reading a feed ──────────────────────────────────────────────────────
def _record(feed, items, status=None, error=None):
    with _lock:
        _checked[feed['url']] = time.time()
    try:
        import direct_feeds_list
        from feed_health import record_fetch
        record_fetch(direct_feeds_list.BACKEND, feed['url'], items=items, http_status=status, error=error,
                     label='direct: %s' % feed['name'])
    except Exception as e:
        print('[Direct Feeds] health record skipped: %s' % str(e)[:80])


def _download(url):
    """(status, bytes), cut at MAX_BYTES and READ_SECONDS."""
    started = time.time()
    with requests.get(url, headers={'User-Agent': USER_AGENT, 'Accept': 'application/rss+xml, application/xml, text/xml, */*'},
                      timeout=TIMEOUT, stream=True) as r:
        if r.status_code != 200:
            return r.status_code, b''
        parts, size = [], 0
        for chunk in r.iter_content(32768):
            parts.append(chunk)
            size += len(chunk)
            if size >= MAX_BYTES or time.time() - started > READ_SECONDS:
                break
        return 200, b''.join(parts)


def _date(entry, now):
    for f in ('published', 'updated'):
        t = entry.get(f + '_parsed')
        if t:
            try:
                return datetime(*t[:6], tzinfo=timezone.utc)
            except (TypeError, ValueError):
                pass
        try:
            d = parsedate_to_datetime(str(entry.get(f) or ''))
            return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
        except (TypeError, ValueError, IndexError):
            continue
    return None


def _read(feed, download=None, now=None):
    """[{title, summary, url, when}] for one feed, newest first. Never raises."""
    now = now or datetime.now(timezone.utc)
    try:
        status, body = (download or _download)(feed['url'])
        if status != 200:
            _record(feed, 0, status=status)
            return []
        parsed = feedparser.parse(body)
        out = []
        for e in parsed.entries[:60]:
            title, link, when = _plain(e.get('title'), 300), str(e.get('link') or ''), _date(e, now)
            if title and not _BULLETIN.search(title) and link.startswith(('http://', 'https://')) and when and when <= now + timedelta(hours=14):
                out.append({'title': title, 'summary': _plain(e.get('summary'), 500), 'url': link, 'when': min(when, now)})
        _record(feed, len(out), status=200)
        return sorted(out, key=lambda x: x['when'], reverse=True)
    except Exception as e:
        _record(feed, 0, error=str(e)[:120])
        return []


def _check_some(feeds, download=None):
    """No search was refused: look after the feeds, and add nothing."""
    now = time.time()
    with _lock:
        due = [f for f in feeds if now - _checked.get(f['url'], 0) > CHECK_EVERY]
    for f in due[:CHECKS_PER_SCAN]:
        _read(f, download)


# ── For the trackers ────────────────────────────────────────────────────
def _note_fill(outlets, stories):
    now = time.time()
    with _lock:
        for k in [k for k, v in _filled.items() if now - v[0] > WINDOW]:
            del _filled[k]
        _filled[threading.get_ident()] = (now, outlets, stories)


def take_filled():
    """What fill() read in place of this scan's refused searches: {'outlets': outlets with
    fresh news of the country, 'stories': new stories added}, or None. Clears the note. Never raises."""
    try:
        with _lock:
            got = _filled.pop(threading.get_ident(), None)
        return {'outlets': got[1], 'stories': got[2]} if got and time.time() - got[0] <= WINDOW else None
    except Exception:
        return None


def fill(tracker, articles, days=7, named_source=False, pool=False, download=None, now=None, refused=None):
    """New stories for this scan, or an empty list. `named_source`: the tracker keeps
    its source as {'name': ...}. Never raises."""
    take_filled()                       # nothing is left from this thread's last scan
    try:
        if os.environ.get('DIRECT_FEEDS') == '0':
            return []
        import direct_feeds_list as lists
        country = lists.COUNTRIES.get(tracker)
        if not country or feedparser is None:
            return []
        feeds = [lists.FEEDS[k] for k in country['feeds']]
        made, lost = searches(pool) if refused is None else (1, refused)
        if not made:
            return []
        if not lost:
            _check_some(feeds, download)
            return []
        now = now or datetime.now(timezone.utc)
        oldest = now - timedelta(days=min(days or 7, 7))
        room = min(MAX_ADDED, PER_SEARCH * lost)
        held = _names_in(articles)
        keys, said, urls = set(), [], set()
        for a in articles or []:
            if isinstance(a, dict):
                t = str(a.get('title') or '')
                for form in {t, t.rsplit(' - ', 1)[0]}:
                    keys.add(_key(form))
                said.append(_words(t.rsplit(' - ', 1)[0]))
                urls.add(a.get('url') or a.get('link'))
        started, per_feed, answered = time.time(), [], set()
        for f in feeds:
            if time.time() - started > TOTAL_SECONDS:
                break
            outlet, rows = _outlet(f, held), []
            for s in _read(f, download, now):
                text = s['title'] if f.get('region') else s['title'] + ' ' + s['summary'][:300]
                k, w = _key(s['title']), _words(s['title'])
                if s['when'] < oldest or len(k) < 8 or not _about(country, text, f.get('region')):
                    continue
                answered.add(_brand(outlet))        # this outlet has news of the country, new to us or not
                if k in keys or s['url'] in urls or len(rows) >= MAX_PER_FEED or _same_story(w, said):
                    continue
                keys.add(k)
                urls.add(s['url'])
                said.append(w)
                rows.append(_article(s, f, outlet, named_source))
            per_feed.append((f['name'], rows))
        # One story from each outlet in turn, so that a busy feed can't crowd out the others.
        out, turn = [], 0
        while len(out) < room and any(len(r) > turn for _, r in per_feed):
            out += [r[turn] for _, r in per_feed if len(r) > turn]
            turn += 1
        out = out[:room]
        _note_fill(len(answered), len(out))
        print('[Direct Feeds] %s: Google refused %d search(es); %d stories added (%s)'
              % (tracker, lost, len(out), ', '.join('%s %d' % (n, len(r)) for n, r in per_feed) or 'no feed read'))
        return out
    except Exception as e:
        print('[Direct Feeds] %s skipped: %s' % (tracker, str(e)[:100]))
        return []


def _article(s, feed, outlet, named_source):
    # The trackers read "Headline - Outlet" as Google writes it, so a dash inside a
    # headline ("... mission - editorial") must not look like an outlet's name.
    title = re.sub(r'\s+[-\u2013\u2014|]\s+', ', ', s['title'])
    when = s['when'].isoformat()
    return {'title': title, 'description': s['summary'], 'content': '',
            'url': s['url'], 'link': s['url'], 'published': when, 'publishedAt': when,
            'source': {'name': outlet} if named_source else outlet, 'outlet': outlet,
            'feed_id': 'direct', 'feed_type': 'direct', 'feed': 'direct', 'language': feed.get('lang', 'en'),
            'weight': 0.85, 'feed_weight': 0.85, 'source_weight': 0.85}
