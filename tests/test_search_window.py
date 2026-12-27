"""Tests for search_health v1.2.0: a refused search waits until Google's busy minute has passed.
No network, no real waiting: time and sleep are stood in for. Same file on all 5 backends."""
import contextlib
import io
import os
import sys
import threading
import time
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.pop('SEARCH_WINDOW_WAIT', None)

GN = 'https://news.google.com/rss/search?q=Mali+when:7d'
OK_FEED = {'status': 200, 'entries': [1], 'version': 'rss20'}
REFUSED = {'status': 503, 'entries': [], 'version': ''}
NOT_FOUND = {'status': 404, 'entries': [], 'version': ''}
MARK = 1798396200               # a five-minute mark

answers, asked_at = [], []


def fake_parse(url, *a, **kw):
    asked_at.append(clock[0] - MARK)
    return answers.pop(0)


for name in ('feedparser', 'requests', 'requests.sessions'):
    sys.modules[name] = types.ModuleType(name)
sys.modules['feedparser'].parse = fake_parse
sys.modules['requests'].sessions = sys.modules['requests.sessions']


class Session:
    def request(self, method, url, *a, **kw):
        asked_at.append(clock[0] - MARK)
        got = answers.pop(0)
        if isinstance(got, Exception):
            raise got
        return got


sys.modules['requests.sessions'].Session = Session

import search_health as sh  # noqa: E402

clock = [float(MARK)]
sh.time = types.SimpleNamespace(time=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))
sh.random = types.SimpleNamespace(uniform=lambda a, b: b)      # the longest spread
sh.install()
OK = True


def check(name, got, want):
    global OK
    OK &= got == want
    print('%s %s%s' % ('PASS' if got == want else 'FAIL', name, '' if got == want else ': got %r, want %r' % (got, want)))


def start(second, *script):
    """A fresh server, `second` seconds after a five-minute mark."""
    clock[0] = MARK + second
    answers[:] = script
    asked_at.clear()
    sh._records.clear(), sh._retries.clear()
    sh._refused_at = 0.0


def scan(searches=1, name='scan', end=False):
    """One scan in its own thread. Returns the last answer."""
    out = []

    def run():
        for _ in range(searches):
            out.append(sys.modules['feedparser'].parse(GN))
        if end:
            out.append(sh.check(now=clock[0]))
    with contextlib.redirect_stdout(io.StringIO()):
        t = threading.Thread(target=run, name=name)
        t.start()
        t.join()
    return out[-1]


def main():
    after = sh.WINDOW_TO + sh.WAIT_SPREAD
    start(70, REFUSED, OK_FEED)
    check('refused in the busy minute: asked again after it', (scan(), asked_at), (OK_FEED, [70, after]))
    check('and it counts as one search that worked', [(r[2], r[3]) for r in sh._records], [(True, True)])

    start(200, REFUSED, OK_FEED)
    check('refused at another time: the short retry', (scan(), asked_at), (OK_FEED, [200, 202]))

    start(70, NOT_FOUND)
    check('not found: no wait, no retry', (scan(), asked_at), (NOT_FOUND, [70]))

    start(70, OK_FEED, OK_FEED)
    scan(2)
    check('nothing refused: nothing waits', asked_at, [70, 70])

    start(60, REFUSED, OK_FEED, REFUSED, OK_FEED)
    clock[0] = MARK + 60
    scan()
    clock[0] = MARK + 90                                      # a second scan, in the same busy minute
    scan()
    check('the next scan waits before it asks, then keeps the short retry', asked_at, [60, after, after, after + 2])

    start(60, REFUSED, OK_FEED, REFUSED, REFUSED, OK_FEED, OK_FEED)

    def long_scan():
        parse = sys.modules['feedparser'].parse
        parse(GN)
        clock[0] = MARK + 300 + 60                            # the scan meets the next busy minute too
        parse(GN)
        parse(GN)
        sh.check(now=clock[0])                                # the scan ends: the next one in this thread may wait again
        parse(GN)
    with contextlib.redirect_stdout(io.StringIO()):
        t = threading.Thread(target=long_scan)
        t.start()
        t.join()
    check('one wait in a scan, and one in the next', asked_at, [60, after, 360, 362, 362, 300 + after])

    start(60, *([REFUSED] * 6))
    r = scan(6, name='ThreadPoolExecutor-0_0')
    check('a pool worker never waits', (asked_at, r), ([60] * 6, REFUSED))
    start(60, REFUSED, OK_FEED)
    with contextlib.redirect_stdout(io.StringIO()):
        sys.modules['feedparser'].parse(GN)
    check('the main thread never waits long', asked_at, [60, 62])
    flask = sys.modules.get('flask')
    sys.modules['flask'] = types.SimpleNamespace(has_request_context=lambda: True)
    start(60, REFUSED, OK_FEED)
    scan()
    check('a page request never waits long', asked_at, [60, 62])
    if flask is None:
        del sys.modules['flask']
    else:
        sys.modules['flask'] = flask

    start(60, REFUSED, OK_FEED)
    os.environ['SEARCH_WINDOW_WAIT'] = '0'
    scan()
    check('switched off: the short retry', asked_at, [60, 62])
    del os.environ['SEARCH_WINDOW_WAIT']

    # Refused after the wait too: the scan is told, and scan_health can hold the level.
    start(60, REFUSED, REFUSED)
    got = scan(end=True)
    check('refused twice counts as one failed search', (got['searches'], got['failed'], got['retried']), (1, 1, 1))

    # A burst: eight scans, all in the busy minute. One question is refused, not eight.
    start(60, REFUSED, *([OK_FEED] * 8))
    for i in range(8):
        clock[0] = MARK + 60 + i
        scan(name='scan-%d' % i)
    check('a burst of eight scans asks once in the busy minute', sum(1 for a in asked_at if a < sh.WINDOW_TO), 1)
    check('no scan waits longer than WAIT_MAX', max(asked_at) - 60 <= sh.WAIT_MAX, True)
    check('WAIT_MAX', sh.WAIT_MAX, 125)

    # requests.get is watched the same way.
    resp = lambda code: types.SimpleNamespace(status_code=code, url=GN, content=b'<?xml version="1.0"?><rss>', close=lambda: None)
    for name, first in (('a refused answer', resp(503)), ('a broken connection', ConnectionError('reset'))):
        start(80, first, resp(200))
        with contextlib.redirect_stdout(io.StringIO()):
            t = threading.Thread(target=lambda: Session().request('GET', GN))
            t.start()
            t.join()
        check('requests, %s: asked again after the busy minute' % name, asked_at, [80, after])

    print('ALL PASS' if OK else 'SOME FAILED')
    return 0 if OK else 1


if __name__ == '__main__':
    sys.exit(main())
