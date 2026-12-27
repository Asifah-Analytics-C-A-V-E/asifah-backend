"""Run: python tests/test_odds_own_level.py   (no network, no Redis)

The traders' odds card must quote the level that the country's page shows, not
the highest signal that names the country from another theatre."""
import os, sys
from datetime import datetime, timezone
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_TOKEN'):
    os.environ.pop(k, None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import prediction_markets as pm
import attention_layer as al


def bluf(levels, signals=()):
    return {'theatre_summary': {k: {'level': v} for k, v in levels.items()}, 'signals': list(signals)}


def sig(theatre, level, axis):
    return {'theatre': theatre, 'level': level, 'pressure_type': axis, 'category': 'theatre_high'}


# Dec 27 2026: a Turkey signal at L5 names Lebanon, so the rollup said L5 for both.
GPI = {'country_rollup': [{'country': 'lebanon', 'max_level': 5, 'axes': ['diplomatic', 'kinetic']},
                          {'country': 'turkey', 'max_level': 5, 'axes': ['kinetic']},
                          {'country': 'jordan', 'max_level': 5, 'axes': ['kinetic']}],
       'map_countries': {'sudan': {'region': 'africa', 'level': 4, 'axes': {'kinetic': 4}},
                         'lebanon': {'region': 'me', 'level': 2, 'axes': {}},
                         'egypt': {'region': 'me', 'level': 3, 'axes': {}}}}
pm._MEM['rhetoric:me:regional_bluf'] = bluf({'lebanon': 4, 'saudi': 4}, [sig('lebanon', 4, 'kinetic')])
pm._MEM['rhetoric:europe:regional_bluf'] = bluf({'turkey': 1, 'uk': 2})
pm._MEM['rhetoric:wha:regional_bluf'] = bluf({'us': 1, 'cuba': 3}, [sig('cuba', 3, 'kinetic')])
own = pm._own_levels(GPI)

assert own[pm._canon('lebanon')]['level'] == 4, 'a fresh summary beats the saved list'
assert own[pm._canon('sudan')]['level'] == 4, 'a region that cannot be read uses the saved list'
assert pm._canon('egypt') not in own, 'a fresh region replaces its saved rows, it does not mix with them'
assert own[pm._canon('saudi_arabia')]['level'] == 4
assert own[pm._canon('us')]['level'] == 1


def level(countries):
    return pm._our_level({'countries': countries}, GPI, own)


assert level(['lebanon'])['level'] == 4 and level(['lebanon'])['axes'] == ['diplomatic', 'kinetic']
assert level(['turkey'])['level'] == 1
assert level(['turkey', 'lebanon'])['country'] == 'lebanon', 'two countries: the higher own level'
assert level(['jordan']) is None, 'no tracker level is unread, never the rollup number'
assert level([]) is None and pm._our_level({'countries': ['iran']}, None, {}) is None

now = datetime.now(timezone.utc).timestamp()
item = {'id': 'hizballah_disarm', 'yes_means': 'less_pressure', 'axis': 'diplomatic', 'selector': 'ladder',
        'countries': ['lebanon']}
head = {'prob': 0.008, 'p_pressure': 0.992, 'change_7d': None, 'thin': False}
week_ago = [[now - 7 * 86400, 5]]              # banked by the old code
got = pm._vs_osint({'headline': head, 'our_level': level(['lebanon'])}, item,
                   {'osint:hizballah_disarm': week_ago}, now)
assert 'Lebanon at L4.' in got['line'] and 'week ago' not in got['line'], got['line']
assert got['verdict'] == 'aligned'

uk = pm._vs_osint({'headline': {'prob': 0.03, 'p_pressure': 0.03, 'change_7d': None, 'thin': False},
                   'our_level': level(['uk'])},
                  {'id': 'uk_recession', 'yes_means': 'more_pressure', 'axis': 'economic', 'selector': 'single',
                   'countries': ['uk']}, {}, now)
assert uk['verdict'] == 'other_axis' and 'the UK at L2' in uk['line'], uk

mk = {'own_levels': {c: r['level'] for c, r in own.items()}, 'items': []}
assert al._our_level(al.canon('turkey'), mk) == 1 and al._our_level(al.canon('us'), mk) == 1
assert al._our_level(al.canon('jordan'), mk) is None and al._our_level('turkey', None) is None
assert al.country('turkey', {'markets': mk, 'commentary': {}, 'wiki': {}})
print('ok')
