"""
search_health.py -- Asifah Analytics -- SHARED MODULE (byte-identical on all 5 backends)
v1.0.0 -- 26 December 2026

A FAILED SEARCH IS NOT A QUIET COUNTRY.

On Dec 26 2026 Google News refused the Africa backend for two searches during
one Mali scan. The other feeds still brought 55 articles (52% of the usual 105),
so scan_health took the scan as healthy and Mali fell from L4 to L2. Its next
scan, 13 minutes later, read all its searches and was back at L4.

WHAT THIS FILE DOES
It watches every Google News search the backend makes, whether a tracker uses
feedparser.parse(url) or requests.get(url), and notes whether the search
worked. It changes nothing the tracker gets back.

  worked   Google answered with a news feed. A feed with no items still worked:
           the country was quiet.
  failed   Google refused (any status but 200, or its "unusual traffic" page),
           the answer was not a news feed, or the request broke.

scan_health asks it, at the end of each scan, whether this scan's searches
failed. A scan "lost its searches" when a third or more of its Google News
searches failed. A few failures among many searches do not count: two of 30
is not a lost scan. Then scan_health treats the
scan as failed: a lower level does not stand, the last good level stays with
its date (for 48 hours at most), and a higher level still stands.

WHOSE SEARCHES
A search belongs to the thread that made it. Most trackers search in their own
scan thread. A tracker that searches in a pool of worker threads has no
searches of its own in its scan thread; then the backend's searches in the
same minutes are the measure: a third or more of them failed, with at least
two failures.

It calls no news source itself and stores nothing outside memory. Every
function fails OPEN: if anything here breaks, the tracker gets exactly what it
would have got, and the scan is judged as before.

PUBLIC API
  install()                     -> True when the watch is on (safe to call twice)
  check(window_seconds, now)    -> {'searches', 'failed', 'scope', 'lost'}
"""

import threading
import time
from collections import deque

__version__ = '1.0.0'

FAILED_SHARE = 1 / 3
FAILED_COUNT = 2
DEFAULT_WINDOW = 900            # seconds: how far back a scan's searches can start
_MAX_RECORDS = 4000

_records = deque(maxlen=_MAX_RECORDS)   # (time, thread id, ok)
_lock = threading.Lock()
_installed = False


def _is_search(url):
    try:
        u = str(url).lower()
        return 'news.google.com/rss' in u
    except Exception:
        return False


def _note(url, ok):
    try:
        with _lock:
            _records.append((time.time(), threading.get_ident(), bool(ok)))
        if not ok:
            print('[Search Health] Google News search failed: %s' % str(url)[:140])
    except Exception:
        pass


def _feed_ok(feed):
    """feedparser's answer: did Google send a news feed?"""
    status = feed.get('status')
    href = str(feed.get('href') or '')
    if status is not None and status not in (200, 301, 302, 304):
        return False
    if 'google.com/sorry' in href:
        return False
    return bool(feed.get('entries') or feed.get('version'))


def _response_ok(resp, streamed):
    if resp.status_code != 200 or 'google.com/sorry' in str(resp.url):
        return False
    if streamed:
        return True
    head = resp.content[:600].lower()
    return b'<rss' in head or b'<feed' in head or b'<?xml' in head


def install():
    """Watch Google News searches made through feedparser and requests."""
    global _installed
    if _installed:
        return True
    try:
        import feedparser
        parse = feedparser.parse
        if not getattr(parse, '_search_health', False):
            def watched_parse(url_file_stream_or_string, *a, **kw):
                feed = parse(url_file_stream_or_string, *a, **kw)
                try:
                    if isinstance(url_file_stream_or_string, str) and _is_search(url_file_stream_or_string):
                        _note(url_file_stream_or_string, _feed_ok(feed))
                except Exception:
                    pass
                return feed
            watched_parse._search_health = True
            feedparser.parse = watched_parse
    except Exception as e:
        print('[Search Health] feedparser not watched (%s)' % str(e)[:80])
    try:
        import requests.sessions
        request = requests.sessions.Session.request
        if not getattr(request, '_search_health', False):
            def watched_request(self, method, url, *a, **kw):
                search = _is_search(url)
                try:
                    resp = request(self, method, url, *a, **kw)
                except Exception:
                    if search:
                        _note(url, False)
                    raise
                if search:
                    try:
                        _note(url, _response_ok(resp, bool(kw.get('stream'))))
                    except Exception:
                        pass
                return resp
            watched_request._search_health = True
            requests.sessions.Session.request = watched_request
    except Exception as e:
        print('[Search Health] requests not watched (%s)' % str(e)[:80])
    _installed = True
    return True


def _lost(n, bad):
    # Judged by share, so one or two refused searches among many do not hold a level.
    return n > 0 and bad >= 1 and bad / n >= FAILED_SHARE


def check(window_seconds=None, now=None):
    """Did this scan lose its Google News searches? Clears this thread's notes.
    Never raises."""
    out = {'searches': 0, 'failed': 0, 'scope': 'none', 'lost': False}
    try:
        now = now or time.time()
        start = now - (window_seconds or DEFAULT_WINDOW)
        me = threading.get_ident()
        with _lock:
            recent = [r for r in _records if r[0] >= start]
            mine = [r for r in recent if r[1] == me]
            if mine:
                keep = [r for r in _records if r[1] != me]
                _records.clear()
                _records.extend(keep)
        if mine:
            rows, scope = mine, 'own'
        else:
            rows, scope = recent, 'backend'
        n, bad = len(rows), sum(1 for r in rows if not r[2])
        lost = _lost(n, bad) if scope == 'own' else (bad >= FAILED_COUNT and n and bad / n >= FAILED_SHARE)
        out.update(searches=n, failed=bad, scope=scope if n else 'none', lost=bool(lost))
    except Exception as e:
        print('[Search Health] not checked (%s)' % str(e)[:80])
    return out
