"""The red line "Houthi Ballistic Missile at Israel" needs a strike on Israel, not a strike elsewhere plus the word Israel."""
import contextlib, io, os, sys, types
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
try:
    import flask                                                                  # noqa: F401
except ImportError:
    f = types.ModuleType('flask'); f.jsonify = lambda *a, **k: a; f.request = None; f.Flask = object; sys.modules['flask'] = f
with contextlib.redirect_stdout(io.StringIO()):
    import rhetoric_tracker_yemen as Y
    import yemen_signal_interpreter as I

bad = 0


def check(name, ok):
    global bad
    bad += not ok
    print('ok  ' if ok else 'FAIL', name)


def scan(israel_strike, strike=5, israel_named=3):
    """The live record of Jan 1 2027, 16:14 UTC, in short."""
    return {'direct_strike_level': strike, 'maritime_level': 4, 'theatre_score': 99,
            'vector_levels': {'strike_saudi': 5, 'strike_israel': israel_strike},
            'actors': {'houthis': {'escalation_level': 5, 'top_articles': []}, 'israel': {'escalation_level': israel_named},
                       'iran': {'escalation_level': 3}, 'usa': {'escalation_level': 0}}}


def line(s):
    return next((r['status'] for r in I.interpret_signals(s)['red_lines']['triggered'] if r['id'] == 'ballistic_at_israel'), None)


def israel_read(s):
    return next(r for r in I.interpret_signals(s)['so_what']['action_reads'] if r['question'] == 'Direct strikes on Israel')


# 1. the red line
check('Riyadh hit, Israel only named: no red line', line(scan(1)) is None)
check('strike on Israel at L4: approaching', line(scan(4)) == 'APPROACHING')
check('strike on Israel at L5: breached', line(scan(5)) == 'BREACHED')
check('no target levels in an old record: no red line', line({**scan(5), 'vector_levels': None}) is None)
saudi = [r['status'] for r in I.interpret_signals(scan(1))['red_lines']['triggered'] if r['id'] == 'saudi_city_struck']
check('the Saudi red line stays breached', saudi == ['BREACHED'])

# 2. the page's answer to "Direct strikes on Israel", and the 2024 campaign it is compared with
r = israel_read(scan(1))
check('the answer takes the level of strikes on Israel', r['level'] == 1 and r['read'].startswith('No report this cycle'))
check('a strike on Israel still shows', israel_read(scan(5))['level'] == 5)
m = {h['id']: h['similarity'] for h in I.interpret_signals(scan(1))['historical_matches']}
m5 = {h['id']: h['similarity'] for h in I.interpret_signals(scan(5))['historical_matches']}
check('the campaign against Israel is no 100%% match without one (%s), and ranks higher with one (%s)'
      % (m.get('houthi_israel_ballistic_2024'), m5.get('houthi_israel_ballistic_2024')),
      (m.get('houthi_israel_ballistic_2024') or 0) < 100 and (m5.get('houthi_israel_ballistic_2024') or 0) > (m.get('houthi_israel_ballistic_2024') or 0))

# 3. the outlet's name in a short Google News link, as the feed sends it
URL = 'https://news.google.com/rss/articles/' + 'x' * 125 + '?oc=5'
HEAD, OUT = "Houthis demand evacuation of Saudi Arabia's Red Sea ports", 'Israel National News'
ITEM = ('<rss><channel><item><title>%s - %s</title><link>%s</link><pubDate>%s</pubDate><description>'
        '&lt;a href="%s" target="_blank"&gt;%s&lt;/a&gt;&amp;nbsp;&amp;nbsp;&lt;font color="#6f6f6f"&gt;%s&lt;/font&gt;'
        '</description></item></channel></rss>')
from datetime import datetime, timezone
from email.utils import format_datetime


class Resp:
    status_code = 200
    content = (ITEM % (HEAD, OUT, URL, format_datetime(datetime.now(timezone.utc)), URL, HEAD, OUT)).encode()
    text = ''

    def json(self): return {}


Y.requests.get = lambda url, **k: Resp() if 'news.google.com' in url else (_ for _ in ()).throw(OSError('no network'))
feeds, Y.RHETORIC_RSS_FEEDS = Y.RHETORIC_RSS_FEEDS, Y.RHETORIC_RSS_FEEDS[:1]
with contextlib.redirect_stdout(io.StringIO()):
    got = [a for a in Y.fetch_rhetoric_articles(3) if a['title'].startswith(HEAD)]
    res, tot = Y.classify_articles(got[:1])
check('the story is read', bool(got) and tot['maritime_max_level'] == 3)
check('"Israel National News" is the outlet, not Israel', res['israel']['statement_count'] == 0 and res['ksa']['statement_count'] == 1)

print('FAILED %d' % bad if bad else 'all passed')
sys.exit(1 if bad else 0)
