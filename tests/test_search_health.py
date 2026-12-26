"""Tests for search_health.py and scan_health.py v1.1.0 (failed searches keep the last good level)."""
import os
import sys
import threading
import types
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import search_health  # noqa: E402
import scan_health    # noqa: E402

NOW = datetime(2026, 12, 26, 15, 26, tzinfo=timezone.utc)
GN = 'https://news.google.com/rss/search?q=Mali+when:7d'


def _memo(usual=105, good_level=4):
    counts = [{'ts': (NOW - timedelta(hours=h)).isoformat(), 'n': usual, 'w': 7, 'c': 'abc'} for h in range(1, 6)]
    return {'counts': counts, 'thin': [], 'small': None,
            'good': {'level': good_level, 'at': (NOW - timedelta(hours=1)).isoformat(),
                     'headline': 'Drone strike kills 10 civilians', 'outlet': 'RFI', 'fields': {'theatre_level': good_level}}}


def _run(level, n, searches, memo=None):
    memo = memo or _memo()
    store = {}
    result = {'theatre_level': level, 'total_articles': n, 'days_analyzed': 7,
              'level_explainer': {'level': level}, 'level_gate': {'level': level}}
    health = scan_health.assess(result, 'mali', NOW, read=lambda k: memo, code='abc',
                                searches=lambda w, t: searches)
    out = scan_health.settle(result, 'mali', health, level, ('theatre_level',), now=NOW, name='Mali',
                             write=lambda k, v, ttl: store.update(v=v))
    return out, health, store.get('v')


def check(name, got, want):
    ok = got == want
    print('%s %s: got %r want %r' % ('PASS' if ok else 'FAIL', name, got, want))
    return ok


def main():
    ok = True
    lost = {'searches': 4, 'failed': 2, 'scope': 'own', 'lost': True}
    fine = {'searches': 4, 'failed': 0, 'scope': 'own', 'lost': False}
    none = {'searches': 0, 'failed': 0, 'scope': 'none', 'lost': False}

    # Dec 26 Mali: 55 of the usual 105 articles, both main searches failed.
    out, health, memo = _run(2, 55, lost)
    ok &= check('mali searches failed: state', health['state'], 'failed')
    ok &= check('mali searches failed: level kept', out['theatre_level'], 4)
    ok &= check('mali searches failed: shown', out['level_explainer']['scan_health']['state'], 'kept')
    ok &= check('mali searches failed: sentence', 'news searches failed' in out['level_explainer']['sentence'], True)
    ok &= check('mali searches failed: not learned', len(memo['counts']), 5)
    ok &= check('mali searches failed: good unchanged', memo['good']['level'], 4)

    # Same count, searches worked: the scan is healthy and the lower level stands (as in v1.0.0).
    out, health, memo = _run(2, 55, fine)
    ok &= check('searches worked: state', health['state'], 'ok')
    ok &= check('searches worked: level stands', out['theatre_level'], 2)
    ok &= check('searches worked: new good', memo['good']['level'], 2)

    # Searches worked and found nothing, full article count: quiet is quiet.
    out, health, memo = _run(1, 100, none)
    ok &= check('quiet week: level stands', out['theatre_level'], 1)

    # Searches failed but the scan found something higher: a higher level always stands.
    out, health, memo = _run(5, 55, lost)
    ok &= check('higher level stands', out['theatre_level'], 5)
    ok &= check('higher level becomes good', memo['good']['level'], 5)

    # Kept level older than 48 hours: no reading, sentence names the failed searches.
    m = _memo()
    m['good']['at'] = (NOW - timedelta(hours=49)).isoformat()
    out, health, memo = _run(2, 55, lost, m)
    ok &= check('48h cap: no reading', out['level_explainer']['scan_health']['state'], 'no_reading')
    ok &= check('48h cap: sentence', 'news searches have failed' in out['level_explainer']['sentence'], True)

    # A failed scan by count with searches lost does not count as a small scan.
    m = _memo()
    m['small'] = {'since': (NOW - timedelta(hours=2)).isoformat(), 'scans': 1, 'c': 'abc'}
    out, health, memo = _run(2, 20, lost, m)
    ok &= check('small-scan run unchanged', memo['small']['scans'], 1)

    # Coordinator, Dec 26: two of 30 searches failed, full article count, L4 found again,
    # good reading 50 hours old. Not a lost scan: L4 stands and the good reading is refreshed.
    m = _memo()
    m['good']['at'] = (NOW - timedelta(hours=50)).isoformat()
    few = {'searches': 30, 'failed': 2, 'scope': 'own',
           'lost': search_health._lost(30, 2)}
    ok &= check('two of 30 failed is not lost', few['lost'], False)
    out, health, memo = _run(4, 100, few, m)
    ok &= check('two of 30: shown current', out['level_explainer']['scan_health']['state'], 'current')
    ok &= check('two of 30: level stands', out['theatre_level'], 4)
    ok &= check('two of 30: good refreshed', memo['good']['at'], NOW.isoformat())

    # A lost scan that finds the good level again: that level stands and refreshes the date.
    m = _memo()
    m['good']['at'] = (NOW - timedelta(hours=50)).isoformat()
    many = {'searches': 30, 'failed': 12, 'scope': 'own', 'lost': search_health._lost(30, 12)}
    ok &= check('12 of 30 failed is lost', many['lost'], True)
    out, health, memo = _run(4, 100, many, m)
    ok &= check('lost, same level again: shown current', out['level_explainer']['scan_health']['state'], 'current')
    ok &= check('lost, same level again: good refreshed', memo['good']['at'], NOW.isoformat())
    out, health, memo = _run(3, 100, many, _memo())
    ok &= check('lost, lower level: still kept', out['theatre_level'], 4)

    # No usual size yet (new tracker, or its code just changed): no crash, page agrees.
    m = _memo()
    m['counts'] = []
    out, health, memo = _run(2, 55, lost, m)
    ok &= check('no usual: state failed', health['state'], 'failed')
    ok &= check('no usual: level kept', out['theatre_level'], 4)
    ok &= check('no usual: gate agrees', out['level_gate']['level'], 4)
    ok &= check('no usual: settled and saved', memo is not None, True)
    ok &= check('no usual: shown kept', out['level_explainer']['scan_health']['state'], 'kept')
    # Same, with searches that worked: unknown state, the level stands, as in v1.0.0.
    m = _memo()
    m['counts'] = []
    out, health, memo = _run(2, 55, fine, m)
    ok &= check('no usual, searches fine: level stands', out['theatre_level'], 2)

    # search_health: one thread's searches.
    search_health._records.clear()
    for good in (False, False, True, True):
        search_health._note(GN, good)
    got = search_health.check(900)
    ok &= check('own: two of four failed is lost', (got['scope'], got['lost']), ('own', True))
    ok &= check('own: notes cleared', search_health.check(900)['scope'], 'none')
    for good in (False, True, True, True, True, True):
        search_health._note(GN, good)
    ok &= check('own: one of six failed is not lost', search_health.check(900)['lost'], False)
    for good in [False] * 2 + [True] * 28:
        search_health._note(GN, good)
    ok &= check('own: two of 30 failed is not lost', search_health.check(900)['lost'], False)
    search_health._note(GN, False)
    search_health._note(GN, True)
    ok &= check('own: one of two failed is lost', search_health.check(900)['lost'], True)

    # Searches made in worker threads: the backend's searches decide.
    def worker(good):
        search_health._note(GN, good)
    for good in (False, False, True, True, True):
        t = threading.Thread(target=worker, args=(good,)); t.start(); t.join()
    got = search_health.check(900)
    ok &= check('backend: two of five failed is lost', (got['scope'], got['lost']), ('backend', True))
    search_health._records.clear()
    for good in (False, True, True, True, True):
        t = threading.Thread(target=worker, args=(good,)); t.start(); t.join()
    ok &= check('backend: one failure is not lost', search_health.check(900)['lost'], False)
    search_health._records.clear()

    # What counts as a working search.
    ok &= check('feed with items', search_health._feed_ok({'status': 200, 'entries': [1], 'version': 'rss20'}), True)
    ok &= check('empty feed is a working search',
                search_health._feed_ok({'status': 200, 'entries': [], 'version': 'rss20'}), True)
    ok &= check('429 fails', search_health._feed_ok({'status': 429, 'entries': [], 'version': ''}), False)
    ok &= check('sorry page fails', search_health._feed_ok(
        {'status': 200, 'href': 'https://www.google.com/sorry/index?continue=x', 'entries': [], 'version': ''}), False)
    ok &= check('network error fails', search_health._feed_ok({'bozo': 1, 'entries': [], 'version': ''}), False)
    resp = types.SimpleNamespace(status_code=200, url=GN, content=b'<?xml version="1.0"?><rss><channel></channel></rss>')
    ok &= check('requests: empty rss works', search_health._response_ok(resp, False), True)
    resp = types.SimpleNamespace(status_code=200, url=GN, content=b'<html><body>unusual traffic</body></html>')
    ok &= check('requests: html page fails', search_health._response_ok(resp, False), False)
    resp = types.SimpleNamespace(status_code=503, url=GN, content=b'')
    ok &= check('requests: 503 fails', search_health._response_ok(resp, False), False)

    # install() wraps feedparser and requests without changing what they return.
    fake = types.ModuleType('feedparser')
    fake.parse = lambda u, *a, **k: {'status': 429, 'entries': [], 'version': ''}
    sys.modules['feedparser'] = fake
    search_health._installed = False
    search_health.install()
    feed = fake.parse(GN)
    ok &= check('install: feedparser answer unchanged', feed['status'], 429)
    ok &= check('install: failure noted', search_health.check(900)['failed'], 1)
    fake.parse('<rss></rss>')
    ok &= check('install: parsed text is not a search', search_health.check(900)['searches'], 0)
    search_health._installed = False
    search_health.install()
    ok &= check('install twice wraps once', getattr(fake.parse, '_search_health', False), True)

    print('ALL PASS' if ok else 'SOME FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
