"""Run: python tests/test_nicaragua_military.py   (no network, no Redis)

Jan 1 2027: Nicaragua's small military card, gold line, GPI roster and scoring log. Headlines marked
"made up" are test cases; the others are from the press of August to December 2026.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import attention_layer
import commodity_tracker as C
import gpi_countries
import military_signal_interpreter as I
import military_tracker as M
import scoring_rules

FAILS = []


def on_card(title, actor='nicaragua'):
    result = M.analyze_article_military({'title': title, 'description': title, 'content': title, 'source': {'name': 'test'}})
    return any(s['actor'] == actor for s in result['signals'])


def check(name, got, want=True):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name, got, want))
    if not ok:
        FAILS.append(name)


for t in ['Ej\u00e9rcito de Nicaragua ya tiene su candidato para suplir a Daniel Ortega',
          'M\u00e1s all\u00e1 de la sucesi\u00f3n dictatorial: la batalla entre Murillo y los mandos militares por el control de Nicaragua',
          "Nicaragua\u2019s army will decide what comes after Ortega",
          'Rusia admite presencia de asesores militares en Nicaragua',
          'China ampl\u00eda la pista de Punta Huete en Nicaragua',                             # made up
          'US airstrikes hit air base in Nicaragua',                                        # made up
          'Nicaraguan army and police exchange fire in Managua',                            # made up
          'Russian warships arrive in Nicaragua',                                           # made up
          'Pentagon weighs military options against Nicaragua']:                            # made up
    check('counts: ' + t, on_card(t))
for t in ['Nicaragua avoids naming US after airstrikes on Cuba',
          'Nicaragua cierra 2026 como el a\u00f1o con m\u00e1s deportaciones desde Estados Unidos',
          'US warships leave Norfolk',                                                      # made up
          'Airstrikes in Yemen kill nine',                                                  # made up
          'Nicaragua wins baseball qualifier',                                              # made up
          'The Contra war in Nicaragua, 40 years on: a military coup that never came, 1986']:  # made up
    check('stays out: ' + t, on_card(t), False)
check('its own signals set its own card', 'nicaragua' in M.SELF_TARGET_ACTORS)
check('one military theatre', sum('nicaragua' in t.get('actors', ()) for t in M.REGIONAL_THEATRES.values()), 1)
check('the scan reads two feeds for it', sum(k.startswith('Nicaragua ') for k in M.DEFENSE_RSS_FEEDS), 2)
check('the military page has its name', I.__dict__ and 'nicaragua' in open(I.__file__, encoding='utf-8').read())
check('the GPI roster has the tracker', gpi_countries.COUNTRIES['nicaragua']['tracker'])
check('one region only', sum('nicaragua' in ' '.join(v).split() for v in gpi_countries._ROSTER.values()), 1)
check('the attention layer reads the same roster', 'nicaragua' in open(attention_layer.__file__, encoding='utf-8').read())
check('the lines are in the scoring log', {'2027-01-01ni', '2027-01-01nj', '2027-01-01nk'} <= {r['id'] for r in scoring_rules.RULES if r.get('countries') == ['nicaragua']})
check('gold only: no other commodity, no market card', sorted(C.COUNTRY_COMMODITY_EXPOSURE['nicaragua']), ['gold'])
print('%d failed' % len(FAILS))
sys.exit(1 if FAILS else 0)
