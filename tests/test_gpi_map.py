"""Run: python tests/test_gpi_map.py   (no network, no Redis)

The map's list must hold every tracked country, and adding it must leave every
level, score, signal and fact for the writer exactly as it was."""
import copy, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import global_pressure_index as g
import gpi_map
import gpi_voice


def sig(theatre, level, priority, ptype='kinetic', category='theatre_high', **kw):
    return dict({'theatre': theatre, 'level': level, 'priority': priority, 'pressure_type': ptype,
                 'category': category, 'short_text': '%s: a report' % theatre, 'long_text': 'x', 'icon': '.',
                 'color': '#6b7280'}, **kw)


def region(levels, signals):
    return {'success': True, 'max_level': max(levels.values()), 'posture_label': 'Test', 'bluf': 'Test read.',
            'picture_complete': True, 'signals': signals, 'top_signals': signals[:5],
            'theatre_summary': {k: {'level': v, 'threat_level': v, 'score': 50,
                                    'level_reason': {'reason': 'Why %s is at L%d.' % (k, v)}} for k, v in levels.items()}}


# The order of the Americas summary on Dec 26 2026: many signals share priority 10, and
# Cuba and Peru stand before Colombia, so they take the three extra places.
wha = region({'colombia': 3, 'haiti': 4, 'cuba': 3, 'peru': 0, 'us': 1, 'argentina': 2, 'panama': 2, 'el_salvador': 2},
             [sig('regional', 4, 13, 'humanitarian', 'wha_cascade'), sig('us', 4, 12, 'kinetic', 'foreign'),
              sig('cuba', 3, 10, 'humanitarian', 'humanitarian_civilian_pressure'),
              sig('cuba', 3, 10, 'economic', 'us_pressure_cuba'), sig('cuba', 3, 10, 'kinetic', 'us_venezuela_pattern'),
              sig('peru', 3, 10, 'economic', 'commodity_coupling'), sig('panama', 3, 10, 'economic', 'canal_watch'),
              sig('colombia', 3, 10), sig('colombia', 3, 10, 'kinetic', 'tripwire_mass_casualty'),
              sig('haiti', 4, 10), sig('colombia', 2, 8, 'humanitarian', 'displacement'),
              sig('haiti', 4, 8, 'humanitarian', 'hunger'),
              sig('haiti', 'surge', 7, 'economic', 'commodity')])
europe = region({'ukraine': 4, 'moldova': 3, 'baltics': 2}, [sig('russia', 4, 12), sig('ukraine', 4, 6)])
BLUFS = {'wha': wha, 'europe': europe, 'global_humanitarian': region({'nowhere': 5}, [sig('nowhere', 5, 9)])}

got = gpi_map.map_countries(BLUFS, g._infer_pressure_type, g._signals_of, g._is_deescalation)
assert got['colombia']['level'] == 3 and got['haiti']['level'] == 4 and got['ukraine']['level'] == 4
assert got['colombia']['axes'] == {'kinetic': 3, 'humanitarian': 2}, got['colombia']
assert got['haiti']['axes'] == {'kinetic': 4, 'humanitarian': 4}, got['haiti']            # 'surge' is not a level
assert got['colombia']['why'] == 'Why colombia is at L3.' and got['colombia']['region'] == 'wha'
assert got['peru']['level'] == 0 and got['peru']['axes'] == {'economic': 3}
assert 'nowhere' not in got and 'regional' not in got and 'russia' not in got              # feeds are not regions
talks = {'wha': region({'colombia': 3}, [sig('colombia', 4, 7, 'diplomatic', 'talks', direction='de-escalation')])}
assert gpi_map.map_countries(talks, g._infer_pressure_type, g._signals_of, g._is_deescalation)['colombia']['axes'] == {}
assert gpi_map.map_countries({}, None, None, None) == {} and gpi_map.map_countries(None, None, None, None) == {}
odd = {'me': {'theatre_summary': {'saudi': {'threat_level': 4}, 'iraq': {'level': None}, 'oman': {'level': True},
                                  'qatar': 'L4', 'iran': {'level': 9}, 'yemen': {'level': 5, 'level_reason': 'text'}}}}
odd = gpi_map.map_countries(odd, g._infer_pressure_type, g._signals_of, g._is_deescalation)
assert sorted(odd) == ['saudi_arabia', 'yemen'] and odd['yemen']['why'] == ''
print('ok  the map list')


# ── the whole build, with and without the new list ──────────────────────
def build(with_map):
    saved = {}
    g._fetch_all_regional_blufs = lambda: copy.deepcopy(BLUFS)
    g._redis_get = lambda *a, **k: None
    g._redis_set = lambda key, value, *a, **k: saved.__setitem__(key, json.loads(json.dumps(value)))
    gpi_voice.refresh_async = lambda *a, **k: None
    try:
        import regional_voice
        regional_voice.refresh_async = lambda *a, **k: None
    except ImportError:
        pass
    real = g._map_countries
    if not with_map:
        g._map_countries = lambda blufs: {}
    try:
        return json.loads(json.dumps(g.build_gpi(force=True))), saved
    finally:
        g._map_countries = real


import requests
def _no_net(*a, **k):
    raise requests.exceptions.ConnectionError('test: no network')
requests.get = requests.post = requests.Session.request = _no_net

new, new_saved = build(True)
old, old_saved = build(False)
assert new['success'] and old['success'], (new.get('error'), old.get('error'))
raw = {s['theatre'] for s in new['_all_signals_raw']}
assert 'colombia' not in raw and 'haiti' not in raw            # the gap itself: the short list has neither
assert new['map_countries']['colombia']['level'] == 3 and new['map_countries']['haiti']['level'] == 4
STAMPS = {'generated_at', 'map_countries', 'signal_ages', 'convergence_panel'}
for k in sorted(set(new) | set(old)):
    if k not in STAMPS:
        assert new.get(k) == old.get(k), k
for k in (g.LEVEL_CACHE_KEY,):
    a, b = dict(new_saved[k]), dict(old_saved[k])
    a.pop('generated_at'), b.pop('generated_at')
    assert a == b and 'map_countries' not in a
print('ok  no level, score, signal or narrative moves')

one = dict(new); two = {k: v for k, v in new.items() if k != 'map_countries'}
assert json.dumps(gpi_voice.pack(one), sort_keys=True, default=str) == json.dumps(gpi_voice.pack(two), sort_keys=True, default=str)
print('ok  the writer sees the same facts, so no extra paid call')

g_real = gpi_map.map_countries
gpi_map.map_countries = lambda *a: 1 / 0
assert g._map_countries(BLUFS) == {}
gpi_map.map_countries = g_real
print('ok  a fault in the map list cannot stop the build')
