"""Jan 1 2027: Iran fired missiles at Israel, and Israel struck Iran. Does Israel's page read L5, and only on good evidence?
Alert texts and army statements are the real ones of that night. Run: python tests/test_israel_iran_war.py"""
import os
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import israel_iran_war as W  # noqa: E402
import level_gate as G  # noqa: E402
import own_news as O  # noqa: E402
import rhetoric_tracker_israel as T  # noqa: E402
import us_iran_state as S  # noqa: E402
import war_floor  # noqa: E402

NOW = datetime.now(timezone.utc)
fails = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  -> %s' % (got,)))
    if not ok:
        fails.append(name)


def story(title, url, outlet, hours=1, now=NOW):
    return {'title': title, 'url': url, 'source': outlet, 'published': (now - timedelta(hours=hours)).isoformat(), 'description': ''}


def google(title, outlet, hours=1, now=NOW):
    return story('%s - %s' % (title, outlet), 'https://news.google.com/rss/articles/%d' % abs(hash(title + outlet)), 'Israel+Iran', hours, now)


def post(text, channel, minutes=30, now=NOW):
    return {'title': text[:500], 'body': text, 'channel': channel, 'source': 'Telegram @' + channel, 'url': 'https://t.me/%s/1' % channel,
            'published': (now - timedelta(minutes=minutes)).isoformat()}


class Store(dict):
    def put(self, k, v, ttl=None, *a, **kw):
        self[k] = v
        return True


def read(rows, posts=(), now=NOW, st=None, truce=None):
    st = Store() if st is None else st
    return W.read(rows, list(posts), st.get, st.put, now, truce)


# 1. headlines
ROWS = [r.rstrip('\n').split('\t') for r in open(os.path.join(HERE, 'iran_fire_headlines.tsv'), encoding='utf-8') if r.strip() and r[0] != '#']
bad = [t for k, t in ROWS if k == 'now' and not W.fires(t)]
check('%d headlines of Iranian fire now' % sum(k == 'now' for k, _ in ROWS), not bad, bad)
bad = [t for k, t in ROWS if k == 'no' and W.fires(t)]
check('%d threats, drills, old attacks and other targets are no fire' % sum(k == 'no' for k, _ in ROWS), not bad, bad)

# 2. the two rules
ARMY_TEXT = ('IDF: A short while ago, the IDF identified missiles launched from Iran toward the territory of the State of Israel.\nIn the past few minutes, the Home Front Command '
             'has sent a precautionary directive directly to mobile phones in the relevant areas.')
ARMY = post(ARMY_TEXT, 'idfofficial')
DP = story('Iran Launches Missiles at Israel After US, Israeli Strikes, IDF Says', 'https://thedefensepost.com/x', 'The Defense Post')
TOI = story('Iran fires ballistic missile salvos at Israel, after US and Israel launch major airstrikes at Iranian leaders, weapons sites', 'https://www.timesofisrael.com/x', 'The Times of Israel')
AX = story('U.S. and Israel launch major strikes against Iran', 'https://www.axios.com/a', 'Axios')
AM = story('US, Israel launch new strikes against Iran, explosions heard nationwide', 'https://www.al-monitor.com/b', 'Al-Monitor')
p = read([DP, TOI])
check('two outlets: L5', p['floor'] == 5 and p['state'] == 'fire', p)
p = read([DP], [ARMY])
check('one outlet and the army: L5', p['floor'] == 5, p)
print('     ', p['reason'])
check('the army alone: no', read([], [ARMY, dict(ARMY)])['floor'] is None)
check('one outlet alone: no', read([DP, dict(DP, title='Iran fires missiles at Israel')])['floor'] is None)
check('Google links alone: no', read([google('Iran launches missiles at Israel', o) for o in ('CNN', 'BBC', 'Reuters')])['floor'] is None)
check('old links: no', read([dict(DP, url='https://a.example/2026/03/01/x'), dict(TOI, url='https://b.example/2025/06/14/x')])['floor'] is None)
check('another channel with the army\'s words: no', read([DP], [post(ARMY_TEXT, 'avichay_adraee'), post(ARMY_TEXT, 'osintisraelgroup')])['floor'] is None)
check('the army on a possible launch only: no', read([DP], [post('IDF: This is a proactive alert to prepare the public for the possibility of missiles being launched toward the State of Israel.', 'idfofficial')])['floor'] is None)
p = read([AX, AM])
check('large Israeli strikes on two outlets: L4', p['floor'] == 4 and p['state'] == 'strikes' and p['strikes_on'], p)
print('     ', p['reason'])
US_ONLY = [story('US launches massive strikes across Iran', 'https://www.axios.com/a', 'Axios'), story('US pounds dozens of targets across Iran', 'https://www.al-monitor.com/b', 'Al-Monitor')]
check('US strikes alone say nothing about Israel', read(US_ONLY)['floor'] is None)
W.STRIKE_RULE = False
check('the switch takes rule 2 out and leaves rule 1', read([AX, AM])['floor'] is None and read([AX, AM, DP, TOI])['floor'] == 5)
W.STRIKE_RULE = True

# 3. how it ends, with one scan only
st = Store()
read([DP, TOI, AX, AM], [ARMY], st=st)
at = lambda h, **kw: read([], [], NOW + timedelta(hours=h), st, **kw)
check('70 hours later, no new report: still L5', at(70)['floor'] == 5)
check('73 hours later: L4', at(73)['floor'] == 4)
check('13 days later: L4', at(13 * 24)['floor'] == 4)
check('15 days later: nothing', at(15 * 24)['floor'] is None)
check('a ceasefire ends the L4', at(90, truce=(NOW + timedelta(hours=80)).isoformat())['floor'] is None)
check('an older ceasefire does not', at(90, truce=(NOW - timedelta(days=30)).isoformat())['floor'] == 4)
st = Store()
read([DP, TOI], st=st)
check('fire only, 73 hours later: L4', at(73)['floor'] == 4 and at(73)['state'] == 'after_fire')
later = NOW + timedelta(hours=60)
read([dict(DP, published=later.isoformat()), dict(TOI, published=later.isoformat())], [], later, st)
check('new fire starts the 72 hours again', at(130)['floor'] == 5)
check('bad input is nothing', read([None, 'x', {}], [None, {'channel': 'idfofficial'}])['floor'] is None and W.read([], [], lambda k: 1 / 0, lambda *a, **k: 1 / 0, NOW)['floor'] is None)

# 4. the alert count: the real posts of the night
EARLY = 'Early Warning (02/01/2027 01:30)\n\nDue to the detection of missile launches, alerts may be activated in the coming minutes at Samaria, Dan areas\n\nTzofar - Red Alert'
RED = '\U0001f534 Red Alert (02/01/2027):\n\n02:10:\n\u2022 Dan: Tel Aviv - East (One and a half minutes)'
PART2 = '\u2022 Samaria: Nili, Itamar (One and a half minutes)\n\nTzofar - Red Alert'
OVER = 'Incident Ended (02/01/2027 02:16)\n\nThe incident has ended at Judea, Dead Sea, Jerusalem areas\n\nTzofar - Red Alert'
night = [post(x, 'tzevaadom_en', i + 1) for i, x in enumerate([EARLY, RED, PART2, OVER] * 5)]
c = T._parse_alert_counts_from_telegram(night)
check('an end notice and a second part are no alerts, an early warning is ballistic', (c['total'], c['ballistic'], c['rockets']) == (10, 5, 5), c)
check('five warnings with Iran at L4 open L5', T._israel_ladder_cap(c, {'iran_level': 4}, {})[0] == 5 and T._israel_ladder_cap(c, {'iran_level': 3}, {})[0] == 4)
c = T._parse_alert_counts_from_telegram([post(OVER, 'tzevaadom_en')])
check('an end notice alone is no alert', c['total'] == 0, c)


# 5. whole scans
class Zero(dict):
    def __missing__(self, k):
        return 0


def scan(rows, posts, iran=4, now_alerts=None, store=None):
    st = Store() if store is None else store
    for m in (T, G, war_floor):
        if hasattr(m, '_redis_get'):
            m._redis_get = st.get
        if hasattr(m, '_redis_set'):
            m._redis_set = st.put
    T._compute_inbound_threat_from_fingerprints = lambda: Zero(iran_level=iran)
    T.fetch_rhetoric_articles = lambda days=3: (list(rows), list(posts))
    O.stories = lambda *a, **k: []
    S.current = lambda: {'state': 'strikes'}
    T._fetch_oref_via_relay = T._fetch_oref_direct = lambda: None
    return T.run_israel_rhetoric_scan()


if T.__dict__.get('run_israel_rhetoric_scan'):
    import contextlib
    import io
    quiet = [story('Trump says no imminent strikes on Iran, warns Tehran is misbehaving', 'https://a.example/1', 'A'), story('Israeli strikes targeted two cyber units in Tehran, report says', 'https://b.example/1', 'B'),
             story('Israel Says It Carried Out 10,800 Strikes in Iran in 2026 War', 'https://c.example/1', 'C'), story('IDF strikes weapons shipment in Lebanon', 'https://d.example/1', 'D')]
    with contextlib.redirect_stdout(io.StringIO()):
        a = scan([DP, TOI, AX, AM], night + [ARMY])
        b = scan([AX, AM], [])
        d = scan(quiet, [post('IDF: The IDF struck a weapons shipment in Lebanon', 'idfofficial')])
        e = scan([DP, TOI], [], iran=5)
        G._changed_vs_week, old = (lambda *a, **k: (True, 3)), G._changed_vs_week
        f = scan([DP, TOI, AX, AM, story('IDF strikes bus smuggling Hezbollah weapons', 'https://e.example/1', 'E'), story('IDF strikes Hezbollah weapons bus', 'https://f.example/1', 'F')], night + [ARMY])
        G._changed_vs_week = old
    say = lambda r: (r['theatre_escalation_level'], r['inbound_max_level'], r['outbound_max_level'])
    check('tonight: Israel L5, and the page says why', a['theatre_escalation_level'] == 5 and a['inbound_max_level'] == 5 and 'missiles' in a['level_explainer']['sentence'], (say(a), a['level_explainer']))
    print('     ', a['level_explainer']['sentence'])
    check('its own strikes only: Israel L4, and the page says why', say(b)[0] == 4 and say(b)[2] == 4 and say(b)[1] < 4 and 'Israeli strikes on Iran' in b['level_explainer']['sentence'], (say(b), b['level_explainer']))
    check('an ordinary day: no L4 and no L5', say(d)[0] <= 3 and d['iran_war']['floor'] is None, (say(d), d['level_explainer']))
    check('fire on two outlets and no alert feed: L5', say(e)[0] == 5, say(e))

    check('when the gate itself reaches L5, the page still names the fire', say(f)[0] == 5 and 'firing missiles at Israel' in f['level_explainer']['sentence'], (say(f), f['level_gate'].get('floor_applied'), f['level_explainer']))
    check('the two dashboards keep their own levels', say(a)[1:] == (5, 4), say(a))

print('\n%d failed' % len(fails) if fails else '\nall passed')
sys.exit(1 if fails else 0)
