"""Tests for direct_feeds.py and this server's direct_feeds_list.py. No network: every feed is a stand-in.
Same file on all 5 backends. Needs feedparser and requests (both in requirements.txt)."""
import ast
import contextlib
import glob
import io
import os
import re
import sys
import threading
import time
import types
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import direct_feeds as d
import direct_feeds_list as real

NOW = datetime(2026, 12, 27, 20, 0, tzinfo=timezone.utc)
OK = True


def check(name, got, want):
    global OK
    good = got == want
    OK &= good
    print('%s %s%s' % ('PASS' if good else 'FAIL', name, '' if good else ': got %r, want %r' % (got, want)))


def rss(*items):
    """items: (title, link, hours old, summary)"""
    out = ''.join('<item><title>%s</title><link>%s</link><description>%s</description>%s</item>'
                  % (escape(t), escape(u), escape(s),
                     '' if h is None else '<pubDate>%s</pubDate>' % format_datetime(NOW - timedelta(hours=h)))
                  for t, u, h, s in items)
    return ('<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>%s</channel></rss>' % out).encode()


FAKE = types.ModuleType('direct_feeds_list')
FAKE.BACKEND = 'africa'
FAKE.FEEDS = {
    'home': {'name': 'Sudan Post', 'url': 'https://sudanpost.example/feed', 'lang': 'en', 'aka': ('sudanpost.example', 'The Sudan Post')},
    'two': {'name': 'Nile Radio', 'url': 'https://nile.example/rss', 'lang': 'en', 'aka': ()},
    'region': {'name': 'Africa Wire', 'url': 'https://wire.example/rss', 'lang': 'en', 'region': True, 'aka': ()},
}
FAKE.COUNTRIES = {'sudan': {'feeds': ['home', 'two', 'region'], 'words': ['sudan*', 'khartoum', 'السودان'],
                            'local': ['rsf'], 'without': ['south sudan*']}}
PAGES, ASKED, RECORDS = {}, [], []


def download(url):
    ASKED.append(url)
    page = PAGES.get(url, (404, b''))
    if isinstance(page, Exception):
        raise page
    return page


def fill(articles=(), days=7, refused=1, **kw):
    ASKED.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        return d.fill('sudan', list(articles), days, download=download, now=NOW, refused=refused, **kw)


def titles(rows):
    return [r['title'] for r in rows]


def behaviour():
    sys.modules['direct_feeds_list'] = FAKE
    health = types.ModuleType('feed_health')
    health.record_fetch = lambda backend, url, items=0, http_status=None, error=None, label=None: \
        RECORDS.append((backend, label, items, http_status, bool(error)))
    old = sys.modules.get('feed_health')
    sys.modules['feed_health'] = health
    try:
        H, T, W = (FAKE.FEEDS[k]['url'] for k in ('home', 'two', 'region'))
        PAGES.update({
            H: (200, rss(('Army shells market in Khartoum', 'https://s.example/1', 2, ''),
                         ('RSF seizes a town in the west', 'https://s.example/2', 3, ''),
                         ('Talks open - mission says', 'https://s.example/3', 4, 'The Sudan talks opened.'),
                         ('Old Sudan story from last month', 'https://s.example/4', 24 * 30, ''),
                         ('Sudan story with no date at all', 'https://s.example/5', None, ''),
                         ('Football results of the weekend', 'https://s.example/6', 1, ''),
                         ('Sudan Post 6pm News 26 December', 'https://s.example/7', 1, 'Bombs in Khartoum.'))),
            T: (200, rss(('Army shells market in Khartoum', 'https://n.example/1', 2, ''),
                         ('Khartoum hospital reopens after two years of war', 'https://n.example/2', 5, ''))),
            W: (200, rss(('South Sudan president fires his army chief', 'https://w.example/1', 1, 'Next to Sudan.'),
                         ('RSF ranks countries by press freedom', 'https://w.example/2', 1, ''),
                         ('Chad closes border', 'https://w.example/3', 1, 'The border with Sudan.'),
                         ('Sudan peace envoy arrives in Cairo for talks', 'https://w.example/4', 6, ''))),
        })
        # A scan that lost nothing gets nothing, and looks after two feeds.
        d._checked.clear()
        check('no refused search: nothing added', fill(refused=0), [])
        check('no refused search: two feeds checked', len(ASKED), 2)
        fill(refused=0)
        check('the next scan checks the third', ASKED, [W])
        fill(refused=0)
        check('then none until tomorrow', ASKED, [])
        check('each check is in feed health', RECORDS[0], ('africa', 'direct: Sudan Post', 5, 200, False))

        rows = fill()
        check('stories of this country only, one per outlet in turn', titles(rows), [
            'Army shells market in Khartoum', 'Khartoum hospital reopens after two years of war',
            'Sudan peace envoy arrives in Cairo for talks', 'RSF seizes a town in the west', 'Talks open, mission says'])
        check('the source is the outlet', [r['source'] for r in rows],
              ['Sudan Post', 'Nile Radio', 'Africa Wire', 'Sudan Post', 'Sudan Post'])
        check('no title looks signed', [t for t in titles(rows) if ' - ' in t], [])
        check('dates are kept', rows[0]['published'], (NOW - timedelta(hours=2)).isoformat())
        check('source as a dict', fill(named_source=True)[0]['source'], {'name': 'Sudan Post'})
        check('three-day window', len(fill(days=0.1)), 1)

        os.environ['DIRECT_FEEDS'] = '0'
        check('switched off', (fill(), ASKED), ([], []))
        del os.environ['DIRECT_FEEDS']

        # What the scan already holds is not added again, and an outlet keeps one name.
        held = [{'title': 'Army shells market in Khartoum - Reuters', 'url': 'https://g/1', 'source': 'Google News'},
                {'title': 'Another story', 'url': 'https://g/2', 'source': 'sudanpost.example'}]
        rows = fill(held)
        check('a held headline is not added', 'Army shells market in Khartoum' in titles(rows), False)
        check('the held name is used', sorted({r['source'] for r in rows}), ['Africa Wire', 'Nile Radio', 'sudanpost.example'])
        rows = fill([{'title': 'Khartoum hospital reopens after two years of the war - AFP', 'url': 'https://g/3', 'source': 'x'}])
        check('a wire story with a word changed is not added', 'Khartoum hospital reopens after two years of war' in titles(rows), False)
        check('a held link is not added', 'https://n.example/2' in [r['url'] for r in fill([{'title': 'z', 'url': 'https://n.example/2'}])], False)

        # Caps.
        many = lambda host, n: rss(*[('Sudan report number %s%s from the field' % (host, 'abcdefghijklmnopqrstuvwxyz'[i] * 6), 'https://%s/%d' % (host, i), 1, '') for i in range(n)])
        saved = dict(PAGES)
        PAGES.update({H: (200, many('h', 25)), T: (200, many('t', 25)), W: (200, many('w', 25))})
        one = fill(refused=1)
        check('one refused search: at most %d' % d.PER_SEARCH, len(one), d.PER_SEARCH)
        check('one outlet: at most %d' % d.MAX_PER_FEED, max(sum(r['source'] == n for r in fill(refused=9)) for n in ('Sudan Post', 'Nile Radio', 'Africa Wire')) <= d.MAX_PER_FEED, True)
        check('any number refused: at most %d' % d.MAX_ADDED, len(fill(refused=99)) <= d.MAX_ADDED, True)
        PAGES.clear()
        PAGES.update(saved)

        # Dead and broken feeds.
        RECORDS.clear()
        PAGES.update({H: TimeoutError('timed out'), T: (403, b''), W: (200, b'<html>not a feed</html>')})
        check('dead feeds: an empty list, no error', fill(), [])
        check('dead feeds are named in feed health', RECORDS, [('africa', 'direct: Sudan Post', 0, None, True),
              ('africa', 'direct: Nile Radio', 0, 403, False), ('africa', 'direct: Africa Wire', 0, 200, False)])
        PAGES.clear()
        PAGES.update(saved)
        check('strange articles do no harm', len(fill([None, 'x', {}, {'title': None, 'source': None}])), 5)
        check('unknown country', d.fill('atlantis', [], refused=1, download=download), [])

        # Arabic words match with a prefix joined to them.
        c = FAKE.COUNTRIES['sudan']
        check('Arabic with a prefix', d._about(c, 'الحرب بالسودان'), True)
        check('a neighbor by name', d._about(c, 'South Sudanese army'), False)
        check('both named', d._about(c, 'Sudan and South Sudan sign oil deal'), True)
        check('a local word from a regional outlet', d._about(c, 'RSF report', region=True), False)
    finally:
        sys.modules['direct_feeds_list'] = real
        if old is not None:
            sys.modules['feed_health'] = old
        else:
            sys.modules.pop('feed_health', None)


def note_for_the_level():
    """scan_health.py asks how many outlets had news of the country."""
    old, saved = sys.modules.get('feed_health'), dict(PAGES)
    sys.modules['direct_feeds_list'] = FAKE
    sys.modules['feed_health'] = types.SimpleNamespace(record_fetch=lambda *a, **k: None)
    try:
        home, two, region = (FAKE.FEEDS[k]['url'] for k in ('home', 'two', 'region'))
        PAGES.clear()
        PAGES[home] = (200, rss(('Army retakes a district in Khartoum', 'https://sudanpost.example/a', 5, '')))
        PAGES[two] = (200, rss(('Sudan army says it holds El Obeid airport', 'https://nile.example/b', 6, '')))
        PAGES[region] = (200, rss(('Kenya votes on a new budget today', 'https://wire.example/c', 6, '')))
        d.fill('sudan', [], refused=1, download=download, now=NOW)
        check('a regional outlet with no news of the country does not count', d.take_filled(), {'outlets': 2, 'stories': 2})
        check('the note is used once', d.take_filled(), None)
        d.fill('sudan', [{'title': 'Army retakes a district in Khartoum - Sudan Post', 'source': 'Sudan Post'}],
               refused=1, download=download, now=NOW)
        check('a story we already had still shows that the outlet answered', d.take_filled(), {'outlets': 2, 'stories': 1})
        PAGES[two] = (200, rss(('Sudan army says it holds El Obeid airport', 'https://nile.example/b', 900, '')))
        d.fill('sudan', [], refused=1, download=download, now=NOW)
        check('an old story does not count', d.take_filled(), {'outlets': 1, 'stories': 1})
        PAGES.clear()
        d.fill('sudan', [], refused=1, download=download, now=NOW)
        check('every feed is dead', d.take_filled(), {'outlets': 0, 'stories': 0})
        d.fill('sudan', [], refused=1, download=download, now=NOW)
        d.fill('sudan', [], refused=0, download=download, now=NOW)
        check('no refused search: no note, and none left over', d.take_filled(), None)
    finally:
        PAGES.clear()
        PAGES.update(saved)
        sys.modules['direct_feeds_list'] = real
        if old is not None:
            sys.modules['feed_health'] = old
        else:
            sys.modules.pop('feed_health', None)


def refused_searches():
    import search_health as sh
    now, me = time.time(), threading.get_ident()
    with sh._lock:
        sh._records.clear()
        sh._records.extend([(now - 5, me, False, True), (now - 4, me, True, False), (now - 3, me + 1, False, False), (now - 5000, me, False, False)])
    check('refused in this scan', d.searches(), (2, 1))
    check('refused on this server', d.searches(pool=True), (3, 2))
    sh.check()
    check('nothing left after the scan ends', d.searches(), (0, 0))
    check('a scan with no search reads no feed', (fill(refused=None), ASKED), ([], []))
    with sh._lock:
        sh._records.clear()


def this_servers_list():
    """The list itself, and the trackers that use it."""
    problems = []
    urls = [f['url'] for f in real.FEEDS.values()]
    if len(set(urls)) != len(urls):
        problems.append('an address twice')
    brands = {}
    for k, f in real.FEEDS.items():
        if not f['url'].startswith('https://') or 'google' in f['url'] or ' - ' in f['name']:
            problems.append('feed %s' % k)
        for alias in (f['name'],) + tuple(f['aka']):
            if brands.setdefault(d._brand(alias), k) != k:
                problems.append('one name for two outlets: %s' % alias)
    used = set()
    for c, v in real.COUNTRIES.items():
        used.update(v['feeds'])
        missing = [k for k in v['feeds'] if k not in real.FEEDS]
        if missing or not v['words'] or len({real.FEEDS[k]['name'] for k in v['feeds'] if k in real.FEEDS}) != len(v['feeds']):
            problems.append('country %s' % c)
        d._pattern(v['words']), d._pattern(v.get('local')), d._pattern(v.get('without'))
    problems += ['unused: %s' % k for k in real.FEEDS if k not in used]
    check('the list is sound', problems, [])
    # Every country in the list is asked for by a tracker, and by no name the list lacks.
    asked, engine = set(), False
    for path in glob.glob(os.path.join(HERE, '*rhetoric*.py')):
        src = open(path, encoding='utf-8').read()
        if 'direct_feeds.fill(' not in src:
            continue
        ast.parse(src)
        slug = re.search(r"^SLUG\s*=\s*'(\w+)'", src, re.M)
        for arg in re.findall(r"direct_feeds\.fill\(([^,]+),", src):
            if arg == 'self.slug':
                engine = True
            else:
                asked.add(slug.group(1) if arg == 'SLUG' else arg.strip("'"))
    check('every country has its tracker', sorted(asked - set(real.COUNTRIES)) if engine else sorted(asked ^ set(real.COUNTRIES)), [])


def main():
    behaviour()
    note_for_the_level()
    refused_searches()
    this_servers_list()
    print('ALL PASS' if OK else 'SOME FAILED')
    return 0 if OK else 1


if __name__ == '__main__':
    sys.exit(main())
