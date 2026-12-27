"""Run: python tests/test_south_africa_military.py   (no network, no Redis)

Dec 27 2026: South Africa joins the military cards, the GPI roster and four wheels. Headlines
marked "made up" are test cases; the others are from the press of 2026.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import commodity_tracker as C
import gpi_countries
import military_tracker as M
import scoring_rules
import spoke_wheel_reader as W

FAILS = []


def on_card(title, actor='south_africa'):
    result = M.analyze_article_military({'title': title, 'description': title, 'content': title, 'source': {'name': 'test'}})
    return any(s['actor'] == actor for s in result['signals'])


def check(name, got, want=True):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name, got, want))
    if not ok:
        FAILS.append(name)


for t in ["Motshekga, Cachalia insist SANDF's R823m Operation Prosper hasn't failed",
          "Ramaphosa extends SANDF's MONUSCO deployment ahead of withdrawal",
          'Russia joins Chinese, Iranian warships for drills off South Africa',
          'South Africa defends naval drills with Iran, Russia as essential',
          'Ramaphosa deploys army to Durban as riots spread']:                          # the last one is made up
    check('counts: ' + t, on_card(t))
for t in ['Nine killed in suspected mass shooting near Johannesburg',
          'Soldiers deployed in Kenya as protests grow',                                # made up
          'Looting in Jakarta as riots spread',                                         # made up
          'Zuma allies march in Durban']:                                               # made up
    check('stays out: ' + t, on_card(t), False)
check('a riot in Nigeria is not on this card', on_card('Riots and looting in northern Nigeria, soldiers deployed'), False)   # made up
check('its own signals set its own card', 'south_africa' in M.SELF_TARGET_ACTORS)
check('one military theatre', sum('south_africa' in t.get('actors', ()) for t in M.REGIONAL_THEATRES.values()), 1)
check('the scan reads a feed for it', any('SANDF' in u for u in M.DEFENSE_RSS_FEEDS.values()))
check('the GPI roster has the tracker', gpi_countries.COUNTRIES['south_africa']['tracker'])
check('one region only', sum('south_africa' in ' '.join(v).split() for v in gpi_countries._ROSTER.values()), 1)
for hub, cls in (('us', 'trade_dispute'), ('china', 'resource_client'), ('russia', 'brics_partner'), ('israel', 'legal_adversary')):
    check('on the %s wheel' % hub, W.HUB_REGISTRY[hub]['node_classes'].get('south_africa'), cls)
check('the lines are in the scoring log', {'2026-12-27za', '2026-12-27zb', '2026-12-27zc'} <= {r['id'] for r in scoring_rules.RULES if r.get('countries') == ['south_africa']})
rows = C.COUNTRY_COMMODITY_EXPOSURE['south_africa']
check('chrome share is the 2025 figure', '45%' in rows['chromium']['note'] and '70%' not in rows['chromium']['note'])
check('no note tells of power cuts as the main risk', any('existential' in r['note'] for r in rows.values()), False)
print('%d failed' % len(FAILS))
sys.exit(1 if FAILS else 0)
