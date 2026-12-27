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

print('\n%d failed' % len(fails) if fails else '\nall passed')
sys.exit(1 if fails else 0)
