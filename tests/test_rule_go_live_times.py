"""Rules count from the time they really went live, and only for the moves they can make.

The day-to-day readings below are the saved country records of Dec 27 to 30, 2026
(level, own reading, score, time of the scan).

Run: python3 tests/test_rule_go_live_times.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gpi_countries as G
import scoring_rules as S

bad = 0


def check(ok, what):
    global bad
    bad += not ok
    print('%s %s' % ('PASS' if ok else 'FAIL', what))


def crosses(start, end, country, direction, **move):
    return [r['id'] for r in S.changed_between(start, end, 'levels', country, direction, **move)]


# ── the log itself ──────────────────────────────────────────────────────
ids = [r['id'] for r in S.RULES]
check(len(ids) == len(set(ids)), 'every rule id is used once')
listed = [i for v in S._SEEN_LIVE.values() for i in v.split()]
check(all(i in ids for i in listed) and len(listed) == len(set(listed)), 'every id with a real time exists, and is listed once')
check(all((r.get('until') or r['at']) >= r['at'] for r in S.RULES), 'no window ends before it starts')
check(all(c in G.COUNTRIES for r in S.RULES for c in (r['countries'] or ())), 'every rule names known countries')
check(all(set(r.get('moved') or {}) <= set(r['countries'] or ()) for r in S.RULES), "a rule's own moves are in countries it names")
check(not [r['id'] for r in S.RULES if 'moved' in r and r.get('rests')], "a floor never lists the moves it made")
check(all(set(r.get('sets') or ()) <= set(range(7)) for r in S.RULES), 'the levels a rule can set are L0 to L6')
check(all(set(r) == {'id', 'at', 'scope', 'countries', 'what'} for r in S.changed_between('2026-12-01', '2027-02-01')),
      'the page still gets the same five fields for a rule')

# ── Dec 26 to 27: the new rules still count where they fall ─────────────
A, B = '2026-12-26T18:00:00+00:00', '2026-12-27T22:40:00+00:00'
check('2026-12-27ia' in crosses(A, B, 'iraq', 'up', to=4), 'Iraq, Dec 26 to 27: the rise crosses its new rule')
check('2026-12-27ka' in crosses(A, B, 'kuwait', 'up', to=4), 'Kuwait, Dec 26 to 27: crosses its new rule')
check('2026-12-27lf' in crosses(A, B, 'romania', 'down', to=2), 'Romania, Dec 26 to 27: the fall crosses the leader rule')
check(not crosses(A, B, 'iran', 'down', to=3), 'Iran, Dec 26 to 27: no rule can explain the fall')

# ── the saved readings of Dec 27 to 30 ──────────────────────────────────
DAYS = {
    'us': [(1, 1, 29.9, '12-27T22:32:19'), (3, 1, 32.0, '12-28T19:29:05'), (3, 1, 31.4, '12-29T20:26:46'), (3, 1, 35.1, '12-30T20:29:16')],
    'cuba': [(3, 3, 60, '12-27T22:33:19'), (4, 4, 80, '12-28T19:29:04'), (4, 4, 80, '12-29T20:28:10'), (4, 4, 80, '12-30T08:29:29')],
    'mali': [(4, 4, 17, '12-27T22:34:34'), (3, 2, 0, '12-28T19:19:25'), (3, 3, 22, '12-29T19:56:03'), (3, 3, 20, '12-30T19:58:44')],
    'niger': [(2, 2, 56, '12-27T22:32:33'), (3, 3, 10, '12-28T19:18:32'), (3, 3, 70, '12-29T19:53:55'), (3, 3, 78, '12-30T19:54:32')],
    'somalia': [(4, 4, 57, '12-27T22:20:23'), (4, 2, 52, '12-28T18:23:26'), (3, 3, 45, '12-29T19:53:48'), (4, 4, 57, '12-30T19:54:45')],
    'philippines': [(2, 2, 29, '12-27T22:34:37'), (2, 2, 29, '12-28T19:30:38'), (3, 3, 43, '12-29T19:34:58'), (3, 3, 43, '12-30T19:38:51')],
    'iran': [(3, 4, 53, '12-27T21:15:16'), (3, 4, 47, '12-28T18:51:43'), (4, 4, 37, '12-29T14:38:21'), (4, 4, 40, '12-30T14:48:56')],
    'vietnam': [(1, 1, 4, '12-27T22:34:26'), (2, 2, 4, '12-28T19:30:07'), (2, 2, 0, '12-29T19:34:14'), (2, 2, 14, '12-30T19:38:26')],
}


def record(day):
    return {'date': '2026-12-%d' % day, 'captured_at': '2026-12-%dT20:30:00+00:00' % day, 'countries': {
        c: dict(zip(('level', 'raw', 'score', 'at'), rows[day - 27][:3] + ('2026-%s+00:00' % rows[day - 27][3],)))
        for c, rows in DAYS.items()}}


def moves(a, b):
    out = G.compare(record(a), record(b))
    return {r['country']: r['level'] for r in out['moves'] if r.get('level')}, out


m, out = moves(27, 28)
check({c: v['cause'] for c, v in m.items()} == {'us': 'news', 'cuba': 'news', 'mali': 'rule', 'niger': 'news', 'vietnam': 'borderline'},
      'Dec 27 to 28: the strike on Cuba and Niger are news, Mali is the new rule %s' % {c: v['cause'] for c, v in m.items()})
check('the US struck Cuba on Dec 28' in m['us'].get('note', ''), 'Dec 27 to 28: the US line names the strike: %s' % m['us'].get('note'))
check('the last scan before it read L4' in m['mali'].get('note', ''), 'Dec 27 to 28: the Mali line says why: %s' % m['mali'].get('note'))
m, out = moves(28, 29)
check({c: v['cause'] for c, v in m.items()} == {'somalia': 'rule', 'philippines': 'news', 'iran': 'news'},
      'Dec 28 to 29: Somalia is the new rule, the Philippines and Iran are news %s' % {c: v['cause'] for c, v in m.items()})
m, out = moves(29, 30)
check({c: v['cause'] for c, v in m.items()} == {'somalia': 'news'}, 'Dec 29 to 30: no rule changed, so Somalia is news')
check(not out['rules_changed'], 'Dec 29 to 30: no rule is listed')
m, out = moves(27, 30)
check({c: v['cause'] for c, v in m.items()} == {'us': 'news', 'cuba': 'news', 'iran': 'news', 'mali': 'rule', 'niger': 'news',
                                                'philippines': 'news', 'vietnam': 'news'}, 'Dec 27 to 30 gives the same answers')

# ── a rule explains only what it can do ─────────────────────────────────
A, B = '2026-12-27T23:30:00+00:00', '2026-12-28T23:30:00+00:00'


def cause(country, a, b, sa, sb, raw=None, start=A, end=B):
    return G._cause(country, {'level': a, 'score': sa, 'at': start}, {'level': b, 'raw': b if raw is None else raw, 'score': sb, 'at': end})[0]


check(cause('israel', 2, 3, 20, 40, raw=3) == 'news', 'Israel L2 to L3 on its own reading: news, not the war rule')
check(cause('israel', 2, 3, 20, 12, raw=1) != 'news', 'Israel L2 to L3 while its own reading is L1: the war rule')
check(cause('niger', 2, 3, 20, 12, raw=1) != 'news', 'Niger L2 to L3 while its own reading is L1: the war rule')
check(cause('ghana', 2, 3, 20, 60) == 'news', 'Ghana L2 to L3: the rule on burned vehicles moved no country when it went live')
check(cause('mali', 4, 2, 60, 10) == 'unclear', 'Mali L4 to L2: more than the move that the rule made')
check(cause('israel', 3, 4, 20, 60) == 'news', 'Israel L3 to L4: the war rule sets L3 only')
check(cause('saudi_arabia', 4, 5, 60, 90) == 'unclear', 'Saudi Arabia L4 to L5 on the day its L5 rule went live: unclear')
check(cause('china', 3, 4, 40, 60) == 'news' and cause('russia', 4, 5, 60, 90) == 'news', 'China and Russia: no rule can explain a rise')
check(cause('us', 1, 3, 30, 32, raw=1, start='2026-12-28T09:00:00+00:00') == 'rule', 'the US, both scans after the strike: the rule, not news')
hidden = sorted(c for c, x in G.COUNTRIES.items() if x['tracker'] and crosses(A, B, c, 'up', to=4, raw=4) and crosses(A, B, c, 'down', to=2, raw=2))
check(len(hidden) <= 7, 'Dec 27 to 28: most countries can still make news: %s' % hidden)

A, B = '2026-12-26T18:00:00+00:00', '2026-12-27T22:40:00+00:00'
check(cause('romania', 3, 2, 100, 100, start=A, end=B) == 'unclear', 'a full score on both days does not prove that the rule did it')
check(cause('romania', 3, 2, 60, 61, start=A, end=B) == 'rule', 'the same score on both days still points to the rule')
check(cause('iran', 4, 3, 46, 53, start=A, end=B) == 'news', 'Iran, L4 to L3 with no rule change: news')

print('ALL PASS' if not bad else '%d FAILED' % bad)
sys.exit(1 if bad else 0)
