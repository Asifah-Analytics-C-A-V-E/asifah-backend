"""Tests for search_health v1.1.0 (one capped retry) and scan_health v1.2.0 (one log line per scan).
Runs without feedparser or requests installed: both are stood in for."""
import io
import os
import sys
import types
import threading
import contextlib
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

GN = 'https://news.google.com/rss/search?q=Mali+when:7d'
OTHER = 'https://www.rfi.fr/fr/afrique/rss'

# Stand-ins: each call takes the next answer from a script.
script = {'parse': [], 'request': []}
calls = {'parse': 0, 'request': 0}


def fake_parse(url, *a, **kw):
    calls['parse'] += 1
    return script['parse'].pop(0)


class FakeResp:
    def __init__(self, status, body=b'<?xml version="1.0"?><rss></rss>', url=GN):
        self.status_code, self.content, self.url, self.closed = status, body, url, False

    def close(self):
        self.closed = True


class FakeSession:
    def request(self, method, url, *a, **kw):
        calls['request'] += 1
        nxt = script['request'].pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


fp = types.ModuleType('feedparser'); fp.parse = fake_parse
rq = types.ModuleType('requests'); rqs = types.ModuleType('requests.sessions')
rqs.Session = FakeSession; rq.sessions = rqs
for name, mod in (('feedparser', fp), ('requests', rq), ('requests.sessions', rqs)):
    sys.modules.setdefault(name, mod)
real_fp = sys.modules['feedparser'] is not fp

import search_health  # noqa: E402
import scan_health    # noqa: E402

slept = []
search_health.time.sleep = lambda s: slept.append(s)   # no real pauses in tests

OK_FEED = {'status': 200, 'entries': [1], 'version': 'rss20'}
REFUSED = {'status': 429, 'entries': [], 'version': ''}
NOT_FOUND = {'status': 404, 'entries': [], 'version': ''}


def check(name, got, want):
    ok = got == want
    print('%s %s: got %r want %r' % ('PASS' if ok else 'FAIL', name, got, want))
    return ok


def reset():
    search_health._records.clear()
    search_health._retries.clear()
    slept.clear()
    calls['parse'] = calls['request'] = 0


def main():
    ok = True
    if real_fp:
        print('SKIP feedparser is installed; retry tests use the stand-in only')
        return 0
    search_health._installed = False
    search_health.install()
    parse = sys.modules['feedparser'].parse
    session = sys.modules['requests.sessions'].Session()

    # A refused search is tried once more after the pause, and the second answer goes back.
    reset(); script['parse'] = [REFUSED, OK_FEED]
    got = parse(GN)
    ok &= check('retry: second answer returned', got is OK_FEED, True)
    ok &= check('retry: one pause', slept, [search_health.RETRY_PAUSE])
    c = search_health.check(900)
    ok &= check('retry: counted', (c['searches'], c['failed'], c['retried'], c['recovered'], c['lost']),
                (1, 0, 1, 1, False))

    # Refused twice: one retry only, counted as refused.
    reset(); script['parse'] = [REFUSED, REFUSED]
    parse(GN)
    ok &= check('refused twice: two calls', calls['parse'], 2)
    c = search_health.check(900)
    ok &= check('refused twice: refused', (c['failed'], c['retried'], c['recovered']), (1, 1, 0))

    # Cap per scan: four refused searches in one scan, three retries at most.
    reset(); search_health.RETRY_BACKOFF_FAILS = 99
    script['parse'] = [REFUSED, OK_FEED] * 4
    for _ in range(4):
        parse(GN)
    ok &= check('cap per scan: retries', len(slept), search_health.RETRY_PER_SCAN)
    c = search_health.check(900)
    ok &= check('cap per scan: one left refused', c['failed'], 1)
    script['parse'] = []
    search_health.RETRY_BACKOFF_FAILS = 3

    # Back off: Google already refused three searches in the last minute, so no retry.
    reset()
    for _ in range(3):
        search_health._note(GN + '&other=1', False)
    script['parse'] = [REFUSED]
    parse(GN)
    ok &= check('back off: no retry while refused', (calls['parse'], slept), (1, []))
    search_health._records.clear()

    # Cap across the backend: retries from other scan threads use up the window.
    reset(); search_health.RETRY_BACKOFF_FAILS = 99
    now = search_health.time.time()
    for i in range(search_health.RETRY_PER_WINDOW):
        search_health._retries.append((now, -1 - i))
    script['parse'] = [REFUSED]
    parse(GN)
    ok &= check('cap across backend: no retry', calls['parse'], 1)
    search_health.RETRY_BACKOFF_FAILS = 3

    # Not found is not retried; a slow first try is not repeated.
    reset(); script['parse'] = [NOT_FOUND]
    parse(GN)
    ok &= check('404: no retry', calls['parse'], 1)
    reset(); search_health.RETRY_SLOW = -1; script['parse'] = [REFUSED]
    parse(GN)
    ok &= check('slow first try: no retry', calls['parse'], 1)
    search_health.RETRY_SLOW = 8.0

    # Worker threads in a pool may be under a deadline: no retry there.
    from concurrent.futures import ThreadPoolExecutor
    reset(); script['parse'] = [REFUSED]
    with ThreadPoolExecutor(max_workers=1) as ex:
        ex.submit(parse, GN).result()
    ok &= check('pool worker: no retry', (calls['parse'], slept), (1, []))
    search_health._records.clear()

    # Other feeds are never retried or counted.
    reset(); script['parse'] = [REFUSED]
    parse(OTHER)
    ok &= check('other feeds: untouched', (calls['parse'], len(search_health._records)), (1, 0))

    # requests: refused answer closed before the pause, second answer returned.
    reset(); first = FakeResp(429, b'Too many requests'); second = FakeResp(200)
    script['request'] = [first, second]
    got = session.request('GET', GN, timeout=10)
    ok &= check('requests retry: second answer', got is second, True)
    ok &= check('requests retry: refused answer closed', first.closed, True)
    # A network error is retried once; a second error reaches the tracker as before.
    reset(); script['request'] = [ConnectionError('reset'), ConnectionError('reset again')]
    raised = None
    try:
        session.request('GET', GN, timeout=10)
    except ConnectionError as e:
        raised = str(e)
    ok &= check('requests error twice: tracker sees the error', raised, 'reset again')
    # Streamed downloads are never retried.
    reset(); script['request'] = [FakeResp(429)]
    session.request('GET', GN, stream=True)
    ok &= check('stream: no retry', calls['request'], 1)
    search_health._records.clear()

    # Memory: the retry list can't grow past its cap.
    ok &= check('retry list bounded', search_health._retries.maxlen, search_health.RETRY_PER_WINDOW * 4)
    # Time: the most a scan can wait on retries.
    ok &= check('most pause added per scan (s)', search_health.RETRY_PER_SCAN * search_health.RETRY_PAUSE, 6.0)

    # One log line per scan (scan_health v1.2.0).
    NOW = datetime(2026, 12, 26, 15, 26, tzinfo=timezone.utc)
    counts = [{'ts': (NOW - timedelta(hours=h)).isoformat(), 'n': 105, 'w': 7, 'c': 'abc'} for h in range(1, 6)]
    memo = {'counts': counts, 'thin': [], 'small': None,
            'good': {'level': 4, 'at': (NOW - timedelta(hours=1)).isoformat(), 'fields': {'theatre_level': 4}}}
    lost = {'searches': 4, 'failed': 2, 'retried': 2, 'recovered': 0, 'scope': 'own', 'lost': True}
    result = {'theatre_level': 2, 'total_articles': 55, 'days_analyzed': 7,
              'level_explainer': {'level': 2}, 'level_gate': {'level': 2}}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        health = scan_health.assess(result, 'mali', NOW, read=lambda k: memo, code='abc', searches=lambda w, t: lost)
        scan_health.settle(result, 'mali', health, 2, ('theatre_level',), now=NOW, name='Mali',
                           write=lambda k, v, ttl: None)
    line = [l for l in buf.getvalue().splitlines() if 'Google News searches' in l]
    ok &= check('scan line: one', len(line), 1)
    ok &= check('scan line: text', line[0] if line else '',
                '[Scan Health] mali: 4 Google News searches, 2 refused, 2 retried (0 worked on retry); held: yes, kept L4')
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        scan_health.assess({'theatre_level': 2}, 'chad', NOW, read=lambda k: {}, code='abc',
                           searches=lambda w, t: dict(lost, lost=False, failed=0, retried=0))
    ok &= check('scan line: no article count', 'chad: 4 Google News searches, 0 refused' in buf.getvalue()
                and 'held: no (no article count)' in buf.getvalue(), True)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        scan_health.assess({'theatre_level': 2}, 'chad', NOW, read=lambda k: {}, code='abc',
                           searches=lambda w, t: {'searches': 0, 'failed': 0, 'scope': 'none', 'lost': False})
    ok &= check('scan line: none without searches', buf.getvalue(), '')

    print('ALL PASS' if ok else 'SOME FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
