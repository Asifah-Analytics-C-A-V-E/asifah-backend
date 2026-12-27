"""Run: python tests/test_nigeria_military.py   (no network, no Redis)

Dec 26 2026: Nigeria's own signals never reached its military card, and its phrases needed an
exact word order. The headlines below are real, from November and December 2026, except the ones
marked "made up".
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import military_tracker as M
import gpi_countries
import scoring_rules
import spoke_wheel_reader as W

FAILS = []


def on_card(title):
    result = M.analyze_article_military({'title': title, 'description': title, 'content': title, 'source': {'name': 'test'}})
    return any(s['actor'] == 'nigeria' for s in result['signals'])


def check(name, got, want=True):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name, got, want))
    if not ok:
        FAILS.append(name)


for t in ['Nigerian troops repel attack on military base, kill 14 in airstrike',
          'Gunmen kill at least 24 and abduct dozens more in northwestern Nigeria',
          'Army Repels ISWAP Attack in Borno, Kills Over 25 Terrorists',
          'Brigadier General Killed as Jihadists Overrun Military Base in Borno',
          'Bandits kill 24 wood gatherers in Zamfara; attack wedding guests in Niger',
          'Soldier dies, four injured as troops kill 17 terrorists, bandits in Borno, Kogi']:
    check('counts: ' + t, on_card(t))
for t in ['Chad says 56 soldiers killed in Boko Haram attack',
          'Boko Haram kills 56 Chad soldiers near Niger border, army says',
          'Gunmen kill 40 soldiers in Tillaberi, western Niger',                      # made up
          'Boko Haram attack kills 30 soldiers in Borno, Nigeria in 2015',             # made up
          'At Least 19 Killed During Christmas Day Stampede in Nigeria',
          'Six soldiers killed in drone attack in Colombia amid wave of violence']:
    check('stays out: ' + t, on_card(t), False)
check('its own signals set its own card', 'nigeria' in M.SELF_TARGET_ACTORS)
check('the GPI roster has the tracker', gpi_countries.COUNTRIES['nigeria']['tracker'])
check('one region only', sum('nigeria' in ' '.join(v).split() for v in gpi_countries._ROSTER.values()), 1)
check('on the Islamic State wheel', W.HUB_REGISTRY['isis']['node_classes'].get('nigeria'), 'province')
check('on the US and China wheels', all('nigeria' in W.HUB_REGISTRY[h]['node_classes'] for h in ('us', 'china')))
check('not on the al-Qaeda wheel', 'nigeria' in W.HUB_REGISTRY['aq']['node_classes'], False)
check('the Nigeria lines are in the scoring log', {'2026-12-26ng', '2026-12-26nh', '2026-12-26ni', '2026-12-27na'} <= {r['id'] for r in scoring_rules.RULES if r.get('countries') == ['nigeria']})
print('%d failed' % len(FAILS))
sys.exit(1 if FAILS else 0)
