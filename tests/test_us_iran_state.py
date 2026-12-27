"""Does a US-Iran ceasefire hold? One live answer (us_iran_state.py), tested with invented headlines and traps.
Run: python tests/test_us_iran_state.py"""
import os
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import us_iran_state as S  # noqa: E402

NOW = datetime(2026, 12, 27, 20, 0, tzinfo=timezone.utc)
fails = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  -> %s' % (got,)))
    if not ok:
        fails.append(name)


def art(title, outlet, days=0, now=NOW, url='https://example.com/a'):
    when = (now - timedelta(days=days, hours=1)).strftime('%a, %d %b %Y %H:%M:%S GMT')
    return {'title': '%s - %s' % (title, outlet), 'url': url, 'published': when, 'source': outlet}


class Store:
    def __init__(self, value=None, up=True):
        self.value, self.up, self.saves = value, up, 0

    def get(self, key):
        return self.up, self.value

    def put(self, key, value, ttl=None):
        self.value, self.saves = value, self.saves + 1
        return True


# 1. every headline
wrong = []
with open(os.path.join(HERE, 'us_iran_headlines.tsv'), encoding='utf-8') as f:
    rows = [l.rstrip('\n').split('\t') for l in f if l.strip()]
for want, head in rows:
    got = ' '.join(x for x in S.classify(head) if x) or '-'
    if got != want:
        wrong.append((want, got, head))
check('%d headlines read right' % len(rows), not wrong, wrong[:5])

# 2. the first record: ended in July, attacks in the last 14 days, no day count
st = Store()
p = S.state([], st.get, st.put, NOW)
check('first scan: no ceasefire, limited attacks', p['state'] == 'strikes' and not p['holds'] and p['day'] is None and 'July 8' in p['text'], p)
check('the text links a real report', p['newest']['url'].startswith('https://') and p['newest']['outlet'], p['newest'])
check('nothing says "April" or "day"', 'April' not in p['text'] and ' day ' not in p['headline'], p)

# 3. one outlet, one side's word, talks, and other wars change nothing
traps = [art('US and Iran agree to ceasefire', 'Outlet A'),
         art('Trump says Iran has agreed to a ceasefire', 'Outlet B'), art('Trump says Iran has agreed to a ceasefire', 'Outlet C'),
         art('Israel and Lebanon agree to ceasefire', 'Outlet D'), art('Israel and Lebanon agree to ceasefire', 'Outlet E'),
         art('Russia and Ukraine agree to ceasefire, Trump says', 'Outlet F'), art('Russia and Ukraine agree to ceasefire', 'Outlet G'),
         art('US-Iran ceasefire talks begin in Muscat', 'Outlet H'), art('US-Iran ceasefire talks begin in Muscat', 'Outlet I')]
p = S.state(traps, Store().get, lambda *a, **k: True, NOW)
check('traps do not start a ceasefire', p['state'] == 'strikes', p)
check("one side's word shows as a claim", p['claim'] and 'One side also claims' in p['text'], p)
same = [art('US and Iran agree to ceasefire', 'Outlet A'), art('US, Iran agree to ceasefire deal', 'Outlet A')]
check('the same outlet twice is one outlet', S.state(same, Store().get, lambda *a, **k: True, NOW)['state'] == 'strikes')
social = [art('US and Iran agree to ceasefire', 'Telegram @news'), art('US and Iran agree to ceasefire', 'Reddit r/news'), art('US and Iran agree to ceasefire', 'Outlet A')]
check('social posts do not count', S.state(social, Store().get, lambda *a, **k: True, NOW)['state'] == 'strikes')

# 4. a real ceasefire: two outlets, a day count, and it stays when the news moves on
truce = [art('US and Iran agree to ceasefire', 'Outlet A', 1), art('US-Iran ceasefire takes effect', 'Outlet B')]
st = Store()
p = S.state(truce, st.get, st.put, NOW)
check('two outlets start a ceasefire', p['state'] == 'ceasefire' and p['holds'] and p['day'] == 2, p)
day9 = NOW
for d in range(1, 8):
    day9 = NOW + timedelta(days=d)
    p = S.state([], st.get, st.put, day9)
check('the ceasefire holds with no new reports', p['holds'] and p['day'] == 9, p)

# 5. how it ends
import copy
def after(arts):
    s2 = Store(copy.deepcopy(st.value))
    return S.state(arts, s2.get, s2.put, day9 + timedelta(days=1))
n = day9 + timedelta(days=1)
p = after([art('US strikes Iranian radar site near Jask', o, 0, n) for o in ('Outlet A', 'Outlet B')])
check('one strike does not end it, but the page says so', p['holds'] and 'after it started' in p['text'], p)
p = after([art('US-Iran ceasefire collapses', o, 0, n) for o in ('Outlet A', 'Outlet B')])
check('two outlets say it is over', not p['holds'] and p['ended']['outlet'], p)
p = after([art('US resumes major combat operations against Iran', o, 0, n) for o in ('Outlet A', 'Outlet B')])
check('large operations end it', p['state'] == 'war', p)
p = after([art(t, o, d, n) for o in ('Outlet A', 'Outlet B') for d, t in enumerate(('US strikes Iran again', 'US strikes Iranian radar site near Jask', 'US bombs Iranian coastal missile battery'))])
check('attacks on three days in a week end it', p['state'] == 'strikes', p)
s3 = Store(copy.deepcopy(st.value))
for d in (1, 3, 5):                       # one attack in each of three scans, days apart
    p = S.state([art('US strikes Iranian radar site near Jask', o, 0, day9 + timedelta(days=d)) for o in ('Outlet A', 'Outlet B')], s3.get, s3.put, day9 + timedelta(days=d))
check('the attack days add up across scans', p['state'] == 'strikes', p)
p = after([art('US-Iran ceasefire collapses', 'Outlet A', 0, n)])
check('one outlet does not end it', p['holds'], p)

# 6. quiet needs 14 days that were really read
st = Store()
for d in range(0, 20):
    p = S.state([], st.get, st.put, NOW + timedelta(days=d))
check('14 days without attacks: quiet', p['state'] == 'quiet' and '14 days' in p['headline'], p)
late = Store()
p = S.state([], late.get, late.put, NOW + timedelta(days=60))
check('no scans for weeks: not read, never "quiet"', p['state'] == 'unread' and not p['holds'] and p['headline'] == '', p)
p = S.state([], st.get, st.put, NOW + timedelta(days=40))
check('a gap in the scans starts the count again', p['state'] == 'unread', p)

# 7. the store is down
down = Store(up=False)
p = S.state(truce, down.get, down.put, NOW)
check('store down: unread, and nothing is saved', p['state'] == 'unread' and down.saves == 0, p)
check('store down: never a ceasefire', not S.holds(p) and not S.holds(None) and not S.holds({}))
old = Store({'record': dict(S.FIRST, truce={'when': NOW.isoformat(), 'first': NOW.isoformat(), 'title': 'x', 'outlet': 'y', 'url': ''}), 'ts': (NOW - timedelta(days=5)).isoformat()})
check('an old record is not an answer', S.saved(old.get, NOW)['state'] == 'unread')

# 8. bad input
p = S.state([None, 'x', {}, {'title': None}, {'title': 'US strikes Iran', 'published': 'soon'}], Store().get, lambda *a, **k: True, NOW)
check('bad articles are skipped', p['state'] == 'strikes', p)

# 9. the US L5 rule: talks do not block it, a ceasefire does
import rhetoric_tracker_us as U  # noqa: E402
actors = {'us_defense': {'tier': 'L4'}, 'us_executive': {'tier': 'L4'}}
iran = {'country': 'iran', 'mention_count': 9}
def gate(fp):
    return U._compute_us_l5_gate('L4', actors, {'iran': fp}, [iran])['kinetic']
check('talks in the news do not block L5', gate({'diplomatic_active': True, 'ceasefire_level': 4, 'us_iran_state': {'state': 'strikes'}}) is True)
check('a ceasefire that holds blocks L5 for Iran', gate({'us_iran_state': {'state': 'ceasefire', 'day': 3}}) is False)
check('a missing state blocks nothing', gate({}) is True)

# 10. every place reads the live state: no typed date is left
root = os.path.dirname(HERE)
for name in ('rhetoric_tracker_iran.py', 'iran_signal_interpreter.py', 'global_pressure_index.py', 'iran_protests.py', 'me_regional_bluf.py', 'iran_strike_window_detector.py', 'leader_exit.py'):
    text = open(os.path.join(root, name), encoding='utf-8').read()
    left = [w for w in ("CEASEFIRE_START_DATE", '(since Apr 8)', 'has held since 8 Apr', 'ceasefire (7 Apr)', 'the Iran ceasefire, and', 'Ceasefire: BREACH') if w in text]
    check('no typed ceasefire date in ' + name, not left, left)

# 11. the saved record is read again: a wrong event goes, the last good one comes back
BAD = '"Crumbling IRGC leadership is lying": US Treasury Secretary Bessent hits out over claims of oil tankers hitting mines'
def event(title, days, by='us', outlet='Outlet A'):
    at = (NOW - timedelta(days=days)).isoformat()
    return {'when': at, 'first': at, 'outlets': 2, 'by': by, 'title': title, 'outlet': outlet, 'url': 'https://example.com/a'}
wrong_rec = {'record': dict(S.FIRST, act=event(BAD, 0), act_days=['2026-12-27'], read_since=NOW.isoformat()), 'state': 'strikes', 'ts': (NOW - timedelta(hours=1)).isoformat(), 'version': '1.0.0'}
p = S.saved(Store(wrong_rec).get, NOW)
check('the wrong saved headline is gone right after the deploy', p['state'] == 'strikes' and 'Bessent' not in str(p) and p['newest']['title'] == S.FIRST['act']['title'], p['newest'])
st = Store(wrong_rec)
p = S.state([], st.get, st.put, NOW)
check('and the next scan saves the good one, with no false attack day', p['newest']['title'] == S.FIRST['act']['title'] and not st.value['record']['act_days'] and 'Bessent' not in str(st.value), st.value)
good = event('US strikes Iranian radar site near Jask', 2)
st = Store(dict(wrong_rec, record=dict(S.FIRST, act=event(BAD, 0), acts=[good])))
p = S.state([], st.get, st.put, NOW)
check('the last good event takes its place, not the first record', p['newest']['title'] == good['title'], p['newest'])
truce = event('US and Iran agree to ceasefire', 5, '')
st = Store(dict(wrong_rec, record=dict(S.FIRST, act=event(BAD, 0), ended=event(BAD, 0), truce=None, before=truce)))
p = S.state([], st.get, st.put, NOW)
check('a ceasefire that ended on a wrong event holds again', p['state'] == 'ceasefire' and p['newest']['title'] == truce['title'], p)
real = [art('US strikes Iranian radar site near Jask', 'Outlet A'), art('US bombs radar near Jask in new strike on Iran', 'Outlet B')]
st = Store(wrong_rec)
p = S.state(real, st.get, st.put, NOW)
p = S.state([], st.get, st.put, NOW + timedelta(hours=6))
check('a real event stays when it is read again', 'Jask' in p['newest']['title'] and list(st.value['record']['act_days']) == ['2026-12-27'], st.value['record'])

# 12. two sites with the same long headline copied one report
long = 'US military strikes Revolutionary Guards missile depot near Bandar Abbas in overnight raid, officials say'
p = S.state([art(long, 'Copy Site One'), art(long, 'Copy Site Two')], Store().get, Store().put, NOW)
check('a copied text is one report', p['newest']['title'] == S.FIRST['act']['title'], p['newest'])
p = S.state([art(long, 'Copy Site One'), art('US hits IRGC missile depot near Bandar Abbas', 'Outlet B')], Store().get, Store().put, NOW)
check('two texts are two reports', 'Bandar Abbas' in p['newest']['title'], p['newest'])

# 13. pressure on Iran (rhetoric_tracker_iran.py): the live scan of December 27 that read L4 by mistake
import level_gate as G  # noqa: E402
import rhetoric_tracker_iran as T  # noqa: E402
row = lambda t, u='https://news.google.com/a': {'title': t, 'url': u, 'source': 'RSS'}
strike = row('US military carries out fresh strikes on Iran, prompting Iran attacks on Kuwait and Bahrain - DD News')
live = [strike, row("What is Pickaxe Mountain? Trump says US will hit Iranian nuclear site 'pretty soon' - ABC News"),
        row('US air force report on the Iran war: bombed sites - channel', 'https://t.me/x/1'),
        row('Trump tells troops that they are loving every moment of Iran war deployment - The Independent'),
        row('US weighs more options against Iran - Axios'),
        row('Israel says it destroyed five Hezbollah tunnels in southern Lebanon - Iran International'),
        row('Israel has charged a reserve major over bets on strikes: bombed Iran - channel', 'https://t.me/y/2')]
r = T._score_inbound_pressure(live)
check('one real report, a threat and a Telegram post are not three outlets', r['us']['outlets_by_level'][4] == 1 and r['us']['level'] == 3, r['us'])
check('Iran in the name of the outlet is not Iran', r['israel']['outlets_by_level'][4] == 0 and r['israel']['level'] < 4, r['israel'])
today = datetime.now(timezone.utc).isoformat()
r = T._score_inbound_pressure([strike, row('US strikes Iranian radar site near Jask - Reuters'), dict(row('US bombs Guards base on Qeshm - BBC', 'https://www.bbc.com/news/articles/a1'), published=today)])
check('three outlets with real strikes are L4', r['us']['level'] == 4 and r['us']['outlets_by_level'][4] == 3, r['us'])
two = {'irgc': 3, 'khamenei': 2}
check('Iran: L3 with two threads, L4 with a second support', G.decide(4, two, False, False)[0] == 3 and G.decide(4, two, False, True)[0] == 4)

r = T._score_inbound_pressure([strike, row('US strikes Iranian radar site near Jask - Reuters'), row('US bombs Guards base on Qeshm - BBC')])
check('the same strikes with only dates from Google stay at L3', r['us']['level'] == 3 and 'Google' in r['us']['reason'], r['us'])

# 14. an old story with a new date: what Google News did on December 26
G_ = 'https://news.google.com/rss/articles/CBMi%s?oc=5'
JULY = 'US military carries out fresh strikes on Iran, prompting Iran attacks on Kuwait and Bahrain'      # Reuters, July 9
SEPT = 'US strikes Iranian military sites; Iran claims attacks on US bases in region'                      # DD News, September 2
old = [art(JULY, 'DD News', 1, url=G_ % 1), art(SEPT, 'DD News', 1, url=G_ % 2),
       art('\u0627\u0644\u062c\u064a\u0634 \u0627\u0644\u0623\u0645\u064a\u0631\u0643\u064a \u064a\u0633\u062a\u0647\u062f\u0641 \u00ab\u0634\u0631\u0627\u064a\u064a\u0646\u00bb \u062c\u0646\u0648\u0628 \u0625\u064a\u0631\u0627\u0646... \u0648\u064a\u0636\u0631\u0628 \u00ab\u0627\u0644\u062d\u0631\u0633 \u0627\u0644\u062b\u0648\u0631\u064a\u00bb', 'Asharq Al-Awsat', 1, url=G_ % 3)]       # July 19
first = S.FIRST['act']['title']
st = Store()
p = S.state(old, st.get, st.put, NOW)
check('the stories of December 26 change nothing', p['newest']['title'] == first and p['claim'] is None and not st.value['record']['act_days'], p)
bad = dict(event(JULY, 1), outlet='DD News', url=G_ % 1)
rec = {'record': dict(S.FIRST, act=bad, acts=[S.FIRST['act']], claim=dict(bad, title=SEPT, by='us'), act_days={'2026-12-26': [{'title': JULY, 'outlet': 'DD News', 'by': 'us'}, {'title': SEPT, 'outlet': 'Outlet B', 'by': 'us'}]}), 'state': 'strikes', 'ts': NOW.isoformat(), 'version': '1.1.0'}
p = S.saved(Store(rec).get, NOW)
check('the saved record drops them at the first read, before any scan', p['newest']['title'] == first and p['claim'] is None and 'December 22' in p['text'] and 'DD News' not in p['text'], p)
st = Store(rec)
S.state([], st.get, st.put, NOW)
check('and the next scan saves a clean record', 'DD News' not in str(st.value) and G_[:30] not in str(st.value), st.value)
new = lambda o, u, d=0, t='US strikes Iranian radar site near Jask': art(t, o, d, url=u)
p = S.state([new('Outlet A', 'https://a.example/news/2026/12/27/jask'), new('Outlet B', G_ % 4)], Store().get, Store().put, NOW)
check("one outlet's own link and one from Google: a new strike, with the own link as the source", p['newest']['by'] == 'us' and p['newest']['url'].startswith('https://a.example'), p['newest'])
p = S.state([new('Outlet A', 'https://a.example/news/2026/07/09/jask'), new('Outlet B', G_ % 4)], Store().get, Store().put, NOW)
check('a link that says July is not a story of today', p['newest']['title'] == first, p['newest'])
p = S.state([new('Outlet A', 'https://a.example/jask'), new('Outlet B', G_ % 4, 2)], Store().get, Store().put, NOW)
check('the date comes from the own link', p['newest']['when'][:10] == '2026-12-27', p['newest'])
for t, state in (('US and Iran agree to ceasefire', 'ceasefire'), ('US resumes major combat operations against Iran', 'war')):
    one = [new('Outlet A', 'https://a.example/x', t=t), new('Outlet B', G_ % 5, t=t), new('Outlet C', G_ % 6, t=t)]
    p = S.state(one, Store().get, Store().put, NOW)
    check('%s needs two own links' % state, p['state'] == 'strikes', p)
    p = S.state(one + [new('Outlet D', 'https://d.example/x', t=t)], Store().get, Store().put, NOW)
    check('%s with two own links' % state, p['state'] == state, p)
day = datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
links = [('https://www.aljazeera.com/news/2026/12/22/irans-irgc', False), ('https://www.aljazeera.com/news/2026/12/25/irans-irgc', True), ('https://www.aljazeera.com/news/2026/7/16/us-launches', False),
         ('https://ddindia.co.in/2026/09/us-strikes', False), ('https://site.example/2026/12/us-strikes', True), ('https://www.iranintl.com/en/202612261234', True), ('https://www.iranintl.com/en/202607091234', False),
         ('https://www.nationalnews.example/2026/07/09/raid/', False), ('https://site.example/a-2026-12-26-b', True), ('https://site.example/story_20260709.html', False),
         ('https://www.jpost.com/middle-east/article-907279', True), ('https://site.example/best-of-2026', True), ('https://site.example/iran-war-2026/x', True), ('https://www.tbsnews.net/world/us-1483551', True),
         ('https://aawsat.com/5297697-x', True), (G_ % 1, False), ('https://news.google.com/articles/x', False), ('', False), ('t.me/x', False)]
got = [(u, S.own_date(u, day)) for u, w in links if S.own_date(u, day) != w]
check('%d links: own date or not' % len(links), not got, got)
check('no date is no own date', S.own_date('https://a.example/x', None) is False)
ended = dict(event('US strikes Iranian radar site near Jask', 0), url='https://a.example/2026/12/20/x', first=(NOW - timedelta(days=7)).isoformat())
check('a ceasefire that attacks ended stays ended', S._check(dict(S.FIRST, ended=ended))['ended'] == ended)

# 15. large operations: the one reading that moves a level (Iran to L5, the US to L4)
with open(os.path.join(HERE, 'us_iran_war_headlines.tsv'), encoding='utf-8') as f:
    rows = [l.rstrip('\n').split('\t') for l in f if l.strip()]
false = [h for w, h in rows if w != 'war' and S.classify(h)[0] == 'war']
found = [h for w, h in rows if w == 'war' and S.classify(h)[0] == 'war']
total = sum(w == 'war' for w, h in rows)
check('no false war in %d other headlines' % (len(rows) - total), not false, false[:5])
check('%d of %d war headlines read (seven in ten is enough, a real war has hundreds)' % (len(found), total), len(found) >= 0.7 * total)
other = [h for w, h in [l.rstrip('\n').split('\t') for l in open(os.path.join(HERE, 'us_iran_headlines.tsv'), encoding='utf-8') if l.strip()] if not w.startswith('war') and S.classify(h)[0] == 'war']
check('and none in the main list', not other, other)

G._redis_get = lambda key: None
G._redis_set = lambda key, value, ttl: None
LADDER = {n: {'label': str(n), 'color': '#000'} for n in range(7)}
def iran_level(value, now, raw=4):
    r = {'theatre_escalation_level': raw, 'theatre_level': raw, 'actors': {'irgc': {'escalation_level': 3}, 'khamenei': {'escalation_level': 2}}}
    return G.apply(r, 'iran', ladder=LADDER, articles=[], now=now, **S.floor('iran', value, now))
wars = [art('US and Israel launch massive strikes across Iran', 'Outlet A'), art('US resumes major combat operations against Iran', 'Outlet B')]
st = Store()
p = S.state([], st.get, st.put, NOW)
check('today: limited attacks move no level (Iran L3)', S.floor('iran', p, NOW) == {} and iran_level(p, NOW)['theatre_escalation_level'] == 3)
p = S.state(wars[:1], Store().get, Store().put, NOW)
check('one outlet moves no level', p['state'] != 'war' and S.floor('iran', p, NOW) == {}, p)
july = [dict(a, url=G_ % i) for i, a in enumerate(wars)]
p = S.state(july, Store().get, Store().put, NOW)
check('two old war stories with new dates from Google move no level', p['state'] != 'war' and S.floor('iran', p, NOW) == {}, p)
copied = 'US and Israel launch massive wave of air strikes on missile bases and airfields across Iran, officials say'
p = S.state([art(copied, 'Copy Site One'), art(copied, 'Copy Site Two')], Store().get, Store().put, NOW)
check('one copied text moves no level', p['state'] != 'war', p)
p = S.state([art('Iran says US launched massive strikes across Iran', 'Outlet A'), art('Tehran claims Israel and US began major offensive on Iran', 'Outlet B')], Store().get, Store().put, NOW)
check('the word of one side moves no level', p['state'] != 'war', p)
st = Store()
p = S.state(wars, st.get, st.put, NOW)
r = iran_level(p, NOW)
check('two outlets: Iran L5, and the sentence says why', p['state'] == 'war' and r['theatre_escalation_level'] == 5 and r['theatre_level'] == 5 and 'large US or Israeli operations' in r['level_explainer']['sentence'], (p, r.get('level_explainer')))
check('the US rule asks for L4', S.floor('us', p, NOW)['floor'] == 4 and S.floor('iraq', p, NOW) == {})
for d in range(2, 14, 2):
    p = S.state([], st.get, st.put, NOW + timedelta(days=d))
check('12 days later it still stands', p['state'] == 'war' and iran_level(p, NOW + timedelta(days=12))['theatre_escalation_level'] == 5, p)
p = S.state([], st.get, st.put, NOW + timedelta(days=15))
check('after 14 days with no such report, the usual rules decide', p['state'] != 'war' and iran_level(p, NOW + timedelta(days=15))['theatre_escalation_level'] == 3, p)
st = Store()
S.state(wars, st.get, st.put, NOW)
later = NOW + timedelta(days=2)
p = S.state([art('US and Iran agree to ceasefire', 'Outlet A', now=later), art('US-Iran ceasefire takes effect', 'Outlet B', now=later)], st.get, st.put, later)
check('a ceasefire that holds ends it at once', p['state'] == 'ceasefire' and S.floor('iran', p, later) == {}, p)
check('an old answer moves no level', S.floor('iran', dict(S.payload(dict(S.FIRST, war=event('US and Israel launch massive strikes across Iran', 1)), NOW), ts=(NOW - timedelta(days=4)).isoformat()), NOW) == {})
check('bad input moves no level', all(S.floor('iran', v) == {} for v in (None, {}, 'x', {'state': 'war'}, {'state': 'war', 'version': '1.2.0', 'newest': {'when': 'x'}, 'ts': 'y'})))

print('\n%d failed' % len(fails) if fails else '\nall passed')
sys.exit(1 if fails else 0)
