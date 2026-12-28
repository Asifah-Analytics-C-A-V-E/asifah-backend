"""python3 tests/test_israel_news_window.py -- no network, no store. The Israel page's 7-day
news limit, its one-time count before it goes live, and the Gaza ceasefire's own source."""
import os
import sys
import types
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for name in ('flask', 'flask_cors', 'requests', 'yfinance', 'curl_cffi', 'telethon'):   # stand-ins when a package is missing
    try:
        __import__(name)
    except ImportError:
        m = types.ModuleType(name)
        m.__getattr__ = lambda k: MagicMock()
        sys.modules[name] = m
import gaza_ceasefire as G
import israel_stability as I

NOW = datetime.now(timezone.utc)
bad = []


def check(name, ok):
    if not ok:
        bad.append(name)


def rss(rows):
    items = ''.join('<item><title>%s</title><link>https://news.google.com/rss/articles/%d</link>%s</item>'
                    % (t, i, '<pubDate>%s</pubDate>' % (NOW - timedelta(days=d)).strftime('%a, %d %b %Y %H:%M:%S GMT') if d is not None else '')
                    for i, (t, d) in enumerate(rows))
    return ('<rss><channel>%s</channel></rss>' % items).encode()


asked = []


def serve(rows):
    def get(url, **kw):
        asked.append(url)
        return types.SimpleNamespace(status_code=200, content=rss(rows), text='')
    I.requests = types.SimpleNamespace(get=get, post=lambda *a, **k: None)


STORE = {}
I._redis_available = lambda: True
I._redis_get = lambda k: STORE.get(k)
I._redis_set = lambda k, v, ex=None: STORE.__setitem__(k, v) or True
I.fetch_telegram_signals = lambda **k: [{'title': 'Rocket alert %d' % k['hours_back'], 'url': 'https://t.me/a/1', 'published': NOW.isoformat()}]
I.TELEGRAM_AVAILABLE = True

# 1. Off: nothing changes. On: this week only, and the old report from 2012 is out.
ROWS = [('Fresh war story - BBC', 1), ('UN report on Palestinian finance - UN', 5000), ('Undated - Haaretz', None), ('Eight days - AP', 9)]
serve(ROWS)
url = 'https://news.google.com/rss/search?q=Israel+war&hl=en&gl=US&ceid=US:en'
check('off: everything stays, the search is unchanged', len(I._parse_rss_articles(url, 'x', dated=False)) == 4 and asked[-1] == url)
on = I._parse_rss_articles(url, 'x', days=7, dated=True)
check('on: old stories go, undated stay', [a['title'] for a in on] == ['Fresh war story - BBC', 'Undated - Haaretz'])
check('on: Google is asked for this week', 'q=Israel+war+when:7d&' in asked[-1])
check('on: 14 days for politics', len(I._parse_rss_articles(url, 'x', days=14, dated=True)) == 3 and 'when:14d' in asked[-1])
check('dates are shown', all(a['published'] for a in on if 'Undated' not in a['title']))
check('no summaries', not any(a['description'] for a in on))
check('the switch is off in this change', I.NEWS_WINDOW_LIVE is False)

# 2. The one-time count: both sets of numbers, and nothing else is written.
serve([('Early election looms as Knesset dissolved - Paper %d' % i, 400) for i in range(30)] + [('IDF strike in Gaza - Reuters', 1),
      ('Opposition parties submit first no-confidence motions against Eisenkot government - JNS', 7)])
gov = {'state': 'formed', 'since': '2026-12-10T00:00:00+00:00', 'formed_at': '2026-12-10T00:00:00+00:00',
       'anchored_government': '2026-12-10', 'anchored_election': I.ELECTION_RESULTS['election_date'], 'history': []}
STORE[I.ELECTION_STATE_KEY] = dict(gov)
I.NEWS_WINDOW_LIVE = False
c, k, s = I.scan_israel_conflict(), I.scan_knesset_news(), I.fetch_acled_strikes()
c['ceasefire_active'] = True
before = I._window_numbers(c, k, s, {'score': 1})
check('election headlines are held to the week with the limit off', c['elections_left_out'] == {'too old': 30})
check('election signals too', k['election_signal_count'] == 1)
check('the strike count holds strikes', s['event_count'] == 1 and s['counts'] == 'reports' and s['window_days'] is None
      and I.fetch_acled_strikes(check=True)['window_days'] == 7)
check('Telegram is held for the count', set(I._TELEGRAM_HELD) == {168, 336})
STORE[I.ELECTION_STATE_KEY] = marker = dict(gov, marker=1)
keys = set(STORE)
I.fetch_telegram_signals = lambda **k: check('Telegram asked again', False) or []
I.window_check(before, {}, {}, True)
saved = STORE.get(I.NEWS_WINDOW_CHECK_KEY) or {}
check('both sets are stored', saved.get('now') == before and before['election mentions'] == saved['with_limit']['election mentions'] == 1)
check('old dissolution stories are out', before['dissolved-Knesset stories'] > 20 and saved['with_limit']['dissolved-Knesset stories'] == 0)
check('the government stage stands', before['government stage'] == saved['with_limit']['government stage'] == 'formed')
check('nothing else is written', set(STORE) == keys | {I.NEWS_WINDOW_CHECK_KEY} and STORE[I.ELECTION_STATE_KEY] is marker)
check('the reasons are counted', I._LEFT_OUT.get('too old', 0) > 30 and I._reasons({'too old': 3, 'no date (kept)': 0}) == '3 too old')
check('Telegram is let go', not I._TELEGRAM_HELD)
I.threading = types.SimpleNamespace(Thread=lambda **k: check('counted twice', False))
I._start_window_check(before, {}, {}, True)

# 3. A government falls on headlines from three papers, not on three searches of one paper or on talk.
arts = lambda heads: [{'title': '%s - %s' % (h, o), 'source': 'Google News - %d' % i, 'url': 'https://news.google.com/x%d' % i} for i, (h, o) in enumerate(heads)]
three = [('Knesset votes to dissolve', 'Reuters'), ('Knesset dissolved, election in spring', 'AP'), ('Knesset votes to dissolve itself', 'Haaretz')]
check('three papers', I._headline_outlets(arts(three), 'dissolution') == 3)
check('one paper, three searches', I._headline_outlets(arts([(h, 'Reuters') for h, _ in three]), 'dissolution') == 1)
talk = ['Likud files bill to dissolve Knesset', 'Could they dissolve Knesset?', 'Knesset dissolution bill fails', 'Since Knesset dissolved, prices rose',
        'Netanyahu threatens to dissolve Knesset', 'Knesset dissolution bill passes preliminary vote',
        '\u05d4\u05e6\u05e2\u05ea \u05d7\u05d5\u05e7 \u05dc\u05e4\u05d9\u05d6\u05d5\u05e8 \u05d4\u05db\u05e0\u05e1\u05ea \u05e0\u05e4\u05dc\u05d4']
check('talk of a dissolution', I._headline_outlets(arts([(h, 'Paper %d' % i) for i, h in enumerate(talk)]), 'dissolution') == 0)

# 4. The Gaza ceasefire.
OVER = ['Gaza ceasefire collapses as Israel launches ground assault', 'Israel resumes war in Gaza', 'Israel ends Gaza ceasefire',
        'Gaza ceasefire is over', 'Truce in Gaza has collapsed', 'IDF relaunches full-scale offensive in Gaza',
        'Eisenkot ends ceasefire with Hamas', 'IDF returns to full war in Gaza', 'Israel returns to fighting in Gaza',
        'Gaza ceasefire ends in renewed fighting', 'Gaza ceasefire ends with full-scale war', 'Israel ends Gaza ceasefire deal after rocket fire',
        'Hamas pulls out of Gaza ceasefire', 'Israel scraps ceasefire in Gaza, sends in tanks', 'Israel ends the Gaza ceasefire as tanks roll in']
AGAIN = ['New Gaza ceasefire takes effect', 'Ceasefire takes effect in Gaza', 'Renewed truce in Gaza begins']
NOTHING = ['Israeli fire kills 4 more Palestinians in Gaza amid renewed ceasefire violations', 'Israeli attacks on Gaza kill at least 11 Palestinians, including child',
           'Israel kills senior Hamas figure as Gaza death toll rises despite ceasefire', "Gaza's Board of Peace ceasefire process stalls amid political deadlock",
           'Hamas accuses Eisenkot of blatant disregard for Gaza ceasefire', 'Gaza ceasefire on brink of collapse', 'Gaza ceasefire is over, says Hamas official',
           'Will Israel resume war in Gaza?', 'Israel threatens to resume war in Gaza', 'Liberman: Israel resumes war in Gaza if Hamas keeps arms',
           'Israel ends ceasefire with Hezbollah', 'Lebanon ceasefire collapses as Gaza burns', 'First phase of Gaza ceasefire ends', 'Gaza ceasefire ends first year',
           'Gaza ceasefire talks collapse', 'Israel ends Gaza ceasefire monitoring mission', 'Israel ends Gaza ceasefire talks', 'Hamas quits Gaza ceasefire committee',
           'Israel withdraws from Gaza ceasefire coordination center', 'IDF ends Gaza ceasefire violations probe', 'Israel pulls out of Gaza ceasefire team',
           'Gaza ceasefire ends in deadlock over hostages', 'Gaza ceasefire ended with no winner', 'Gaza ceasefire meeting ends with disagreement',
           'IDF returns to Gaza border posts', 'Israel returns to talks on Gaza', 'Residents return to Gaza City as ceasefire holds',
           'Israel may return to war in Gaza', 'Israel ends Gaza ceasefire anniversary events', 'Gaza ceasefire ends in dispute over war crimes', 'Gaza ceasefire ends in war of words',
           'Israel resumes strikes in Gaza', 'A year after Gaza ceasefire took effect, little has changed',
           'Timeline: how the Gaza ceasefire ended in March 2025', 'Israel prepares to resume offensive in Gaza', 'Israel resumes war in Lebanon']
for h in OVER:
    check('over: ' + h, G.reads_as(h) == 'over')
for h in AGAIN:
    check('in force: ' + h, G.reads_as(h) == 'in_force')
for h in NOTHING:
    check('nothing: %s -> %s' % (h, G.reads_as(h)), G.reads_as(h) is None)
later = datetime(2027, 1, 5, 12, tzinfo=timezone.utc)
st = lambda h, o, d=0, u='https://news.google.com/a': {'title': '%s - %s' % (h, o), 'url': u, 'published': (later - timedelta(days=d)).isoformat()}
check('one outlet is not enough', G.read([st(OVER[0], 'BBC'), st(OVER[1], 'BBC')], None, later) is None)
check('Telegram does not count', G.read([st(OVER[0], 'BBC'), st(OVER[1], 'Chan', 0, 'https://t.me/x/1')], None, later) is None)
check('old stories do not count', G.read([st(OVER[0], 'BBC'), st(OVER[1], 'AP', 9)], None, later) is None)
check('two outlets are not enough', G.read([st(OVER[0], 'BBC'), st(OVER[1], 'AP')], None, later) is None)
check('small sites do not count', G.read([st(OVER[0], 'BBC'), st(OVER[1], 'AP'), st(OVER[2], 'Manila Standard'), st(OVER[3], 'Yeni Safak English')], None, later) is None)
check('reports days apart do not add up', G.read([st(OVER[0], 'BBC'), st(OVER[1], 'AP', 5), st(OVER[2], 'Reuters', 6)], None, later) is None)
end = G.read([st(OVER[0], 'BBC'), st(OVER[1], 'AP'), st(OVER[2], 'Reuters')], None, later)
check('three known outlets', end and end['state'] == 'over' and end['outlets'] == 3 and G.card(end, later)['active'] is False and G.card(end, later)['review_due'])
check('it stays when the news goes quiet', G.read([], end, later + timedelta(days=60)) == end)
back = G.read([st(AGAIN[0], 'BBC', -3), st(AGAIN[1], 'AP', -3), st(AGAIN[2], 'Reuters', -3)], end, later + timedelta(days=4))
check('a new ceasefire', back and back['state'] == 'in_force' and G.card(back, later)['active'])
quiet = G.card(None, later)
check('a quiet week changes nothing', quiet['active'] and quiet['sources'] and not quiet['review_due'])
serve([])
STORE.pop(G.KEY, None)
check('the page keeps the record when the search is empty', I.read_gaza_ceasefire()['active'] is True and G.KEY not in STORE)

if bad:
    print('\n'.join(bad))
    sys.exit('%d checks failed' % len(bad))
print('Israel news window: all checks passed')
