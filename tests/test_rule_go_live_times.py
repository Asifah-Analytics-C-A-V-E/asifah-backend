"""Rules count from the time they really went live, so real news is not hidden.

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


def crosses(start, end, country, direction):
    return [r['id'] for r in S.changed_between(start, end, 'levels', country, direction)]


ids = [r['id'] for r in S.RULES]
check(len(ids) == len(set(ids)), 'every rule id is used once')
listed = [i for v in S._SEEN_LIVE.values() for i in v.split()]
check(all(i in ids for i in listed) and len(listed) == len(set(listed)), 'every id with a real time exists, and is listed once')
check(all((r.get('until') or r['at']) >= r['at'] for r in S.RULES), 'no window ends before it starts')

# Dec 27 at 23:30 UTC to Dec 28 at 23:30 UTC: every tracked country, both ways
A, B = '2026-12-27T23:30:00+00:00', '2026-12-28T23:30:00+00:00'
hidden = sorted(c for c, m in G.COUNTRIES.items() if m['tracker'] for d in ('up', 'down') if crosses(A, B, c, d))
check(not hidden, 'Dec 27 to 28: a level move in any tracked country can count as news %s' % (hidden or ''))

# Dec 26 to 27: the new rules still count in the comparison that they fall in
A, B = '2026-12-26T18:00:00+00:00', '2026-12-27T22:40:00+00:00'
check('2026-12-27ia' in crosses(A, B, 'iraq', 'up'), 'Iraq, Dec 26 to 27: the rise crosses its new rule')
check('2026-12-27ka' in crosses(A, B, 'kuwait', 'up'), 'Kuwait, Dec 26 to 27: crosses its new rule')
check('2026-12-27lf' in crosses(A, B, 'romania', 'down'), 'Romania, Dec 26 to 27: the fall crosses the leader rule')
check(not crosses(A, B, 'iran', 'down'), 'Iran, Dec 26 to 27: no rule can explain the fall')


def cause(country, a, b, sa, sb):
    return G._cause(country, {'level': a, 'score': sa, 'at': A}, {'level': b, 'raw': b, 'score': sb, 'at': B})[0]


check(cause('romania', 3, 2, 100, 100) == 'unclear', 'a full score on both days does not prove that the rule did it')
check(cause('romania', 3, 2, 60, 61) == 'rule', 'the same score on both days still points to the rule')
check(cause('iran', 4, 3, 46, 53) == 'news', 'Iran, L4 to L3 with no rule change: news')

print('ALL PASS' if not bad else '%d FAILED' % bad)
sys.exit(1 if bad else 0)
