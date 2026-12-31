"""Run: python tests/test_ethiopia_military.py   (no network, no Redis)

Dec 31 2026: Ethiopia's military card, coffee line, GPI roster and four wheels. Headlines marked
"made up" are test cases; the others are from the press of September to December 2026.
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


def on_card(title, actor='ethiopia'):
    result = M.analyze_article_military({'title': title, 'description': title, 'content': title, 'source': {'name': 'test'}})
    return any(s['actor'] == actor for s in result['signals'])


def check(name, got, want=True):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name, got, want))
    if not ok:
        FAILS.append(name)


for t in ['Ethiopia says Sudan shelling killed scores of civilians in border town',
          'Drone strikes hit military camp near Gende Wuha, in Amhara region; Fano fighters burn three RSF vehicles',
          'Ethiopia appears to receive Su-35 jets from Russia, tracker says',
          'Ethiopia and Eritrea amass forces along border, heightening war fears, sources say',
          'Drone strikes on Ethiopia displacement camp kill at least 15, sources say',
          'Turkey says Russian S-400s have left country, speculation points to Ethiopia as buyer',
          "Sudan declares Ethiopia 'aggressor state'",
          'Tigray Forces Seize Mekelle Airport as Ethiopian Airlines Halts Flights',
          'TDF claims ambush near Axum in Tigray',                                       # made up
          'Fighting reported in Metema as shelling resumes']:                            # made up
    check('counts: ' + t, on_card(t))
for t in ['Ethiopian Airlines adds a new route to Lisbon',                               # made up
          'Drone strike in Khartoum kills five as Ethiopia hosts talks',                  # made up
          'Russian drone strikes hit Kyiv',                                               # made up
          'Airstrikes in Gaza kill nine',                                                 # made up
          'Ethiopian runners win in Dubai',                                               # made up
          'Turkey ships S-400s out of the country']:                                      # made up
    check('stays out: ' + t, on_card(t), False)
check('its own signals set its own card', 'ethiopia' in M.SELF_TARGET_ACTORS)
check('one military theatre', sum('ethiopia' in t.get('actors', ()) for t in M.REGIONAL_THEATRES.values()), 1)
check('the scan reads two feeds for it', sum(k.startswith('Ethiopia ') for k in M.DEFENSE_RSS_FEEDS), 2)
check('the GPI roster has the tracker', gpi_countries.COUNTRIES['ethiopia']['tracker'])
check('one region only', sum('ethiopia' in ' '.join(v).split() for v in gpi_countries._ROSTER.values()), 1)
for hub, cls in (('us', 'pressed_partner'), ('china', 'bri_corridor'), ('russia', 'arms_client'), ('turkey', 'arms_client')):
    check('on the %s wheel' % hub, W.HUB_REGISTRY[hub]['node_classes'].get('ethiopia'), cls)
    check('plain name of the %s line' % hub, '_' in W._plain_class(cls), False)
check('the lines are in the scoring log', {'2026-12-31et', '2026-12-31eu', '2026-12-31ev'} <= {r['id'] for r in scoring_rules.RULES if r.get('countries') == ['ethiopia']})
check('coffee only: no other commodity, no market card', sorted(C.COUNTRY_COMMODITY_EXPOSURE['ethiopia']), ['coffee'])
print('%d failed' % len(FAILS))
sys.exit(1 if FAILS else 0)
