"""Run: python tests/test_outbreak_ladder_words.py   (no network, no Redis)

Dec 28 2026: DR Congo's reason read "7021 deaths, no new spread or leap in
deaths for a week" while 321 people had died that week. The reason now gives
the death figures from the toll trend. This test runs the real toll trend and
the real outbreak ladder, and prints the level before and after the Dec 28
death-count fix (14,000 misread -> 7,021).
"""
import os, sys, copy
from datetime import datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import humanitarian_convergence_detector as h

fails = []
def check(name, got, want):
    if got != want:
        fails.append('%s: got %r, want %r' % (name, got, want))

NOW = datetime(2026, 12, 28, 18, tzinfo=timezone.utc)
def day(d, deaths, cases):
    return {'date': '2026-12-%02d' % d, 'deaths': deaths, 'cases': cases}
def history(days):
    return {'_meta': {'tracking_since': '2026-11-01'},
            'countries': {'drc': {'first_seen': '2026-10-01', 'daily': days}}}
def drc(deaths, outlets=2):
    return {'category': 'health_emergency', 'country': 'drc', 'level': 5,
            'reported_deaths': deaths, 'reported_cases': 14000, 'deaths_outlets': outlets,
            'cases_outlets': 2, 'cases_basis': 'confirmed or as printed',
            'short_text': 'DR Congo: %s deaths, 14,000 cases reported' % f'{deaths:,}'}
def run(sig, days):
    hist = history(copy.deepcopy(days))
    h.apply_toll_trend([sig], hist, now=NOW)
    h.apply_outbreak_ladder([sig], history_ok=True)
    return sig

# Stored DR Congo history as it stood on Dec 28 (14,000 was the misread).
LIVE = [day(20, 6700, 16879), day(26, 7021, 16879), day(27, 14000, 16879)]

# BEFORE: the misread figure, with the code before v1.16.0 (no repair, no hold)
# would have read 14,000 deaths and a +7,300 leap. Simulated with a history in
# which 14,000 is a real, confirmed figure, so the ladder sees the same leap.
before = run(drc(14000), [day(20, 6700, 16879), dict(day(27, 14000, 16879), deaths_confirmed=True)])
# AFTER: the real figure on the stored history.
after = run(drc(7021), LIVE)

print('BEFORE  L%s  %s' % (before['level'], before['level_basis']))
print('AFTER   L%s  %s' % (after['level'], after['level_basis']))
check('before level', before['level'], 5)
check('after level', after['level'], 4)
check('after words', after['level_basis'],
      'outbreak_ladder: 7,021 deaths, 321 of them since Dec 20; no new spread reported this week')
check('before words', before['level_basis'],
      'outbreak_ladder: mass casualties: 14,000 deaths, 7,300 of them since Dec 20; no new spread reported this week')

# A real leap of 25%+ in a week still earns L5, and says how many.
leap = run(drc(9000), [day(20, 7000, 14000)])
check('leap level', leap['level'], 5)
check('leap words', leap['level_basis'],
      'outbreak_ladder: mass casualties: 9,000 deaths, 2,000 of them since Dec 20; no new spread reported this week')

# No earlier figure: says so, never "no leap".
fresh = run(drc(150), [])
check('no history level', fresh['level'], 4)
check('no history words', fresh['level_basis'],
      'outbreak_ladder: 150 deaths, no earlier death figure to compare; no new spread reported this week')

# Below 100 deaths: L4 when rising, with the figure.
small = run(drc(40), [day(20, 20, 300)])
check('small level', small['level'], 4)
check('small words', small['level_basis'], 'outbreak_ladder: 40 deaths, 20 of them since Dec 20')
# Flat small outbreak: L3, and the reason says nobody new died.
flat = run(drc(40), [day(20, 40, 300)])
check('flat level', flat['level'], 3)
check('flat words', flat['level_basis'],
      'outbreak_ladder: confirmed; 40 deaths, no new deaths reported since Dec 20; no new spread reported this week')

for f in fails:
    print('FAIL', f)
print('ALL PASS' if not fails else '%d failed' % len(fails))
sys.exit(1 if fails else 0)
