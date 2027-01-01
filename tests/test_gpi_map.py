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

# ── v1.1.0: a country under pressure has a type (the live data of Dec 27 2026) ──
def one(country, level, reason, signals=(), stated=None):
    r = region({country: level}, list(signals))
    if stated is not None:
        r['theatre_summary'][country]['level_reason']['pressure_type'] = stated
    r['theatre_summary'][country]['level_reason']['reason'] = reason
    m = gpi_map.map_countries({'me': r}, g._infer_pressure_type, g._signals_of, g._is_deescalation)[country]
    assert m['level'] == level                                 # the country's level never moves
    return m['axes']


def bare(theatre, category, text, level=None, ptype=None, **kw):
    s = dict({'theatre': theatre, 'category': category, 'short_text': text}, **kw)
    s.update({'level': level} if level else {}, **({'pressure_type': ptype} if ptype else {}))
    return s


iran_wheel = bare('qatar', 'crosstheater', 'Iran wheel active -- the file Doha mediates', 'elevated', 'diplomatic')
LIVE = [
    ('ukraine', 4, 'Russia\u2019s war on Ukraine keeps it at L4 or higher. The level comes from news on Russian attacks on Ukraine.',
     [bare('ukraine', 'us_posture', 'UKRAINE: US: mediating', 'elevated')], {'kinetic': 4}),
    ('poland', 4, 'The level comes from news on Russian pressure on Poland.',
     [bare('poland', 'attribution_resilience', 'POLAND: GREEN: Polish services publicly attributing to Russia', None, 'diplomatic'),
      bare('poland', 'hybrid_tempo', 'POLAND: Hybrid tempo high', None, 'kinetic')], {'kinetic': 4}),
    ('moldova', 3, 'The level comes from news on Russian pressure on Moldova.',
     [bare('moldova', 'war_spillover', 'Russian Drones Over Moldova: breached', 'elevated', 'kinetic')], {'kinetic': 3}),
    ('qatar', 4, 'The level comes from news on Qatar\u2019s gas fields and gas exports.', [iran_wheel], {'economic': 4}),
    ('philippines', 2, 'China patrols near Sabina Shoal, which the Philippines also claims.', [], {'kinetic': 2}),
    ('dprk', 2, 'South Korea and the US spoke or acted on North Korea this week.',
     [bare('dprk', 'border_dyads', 'Border activity elevated', None, 'kinetic')], {'kinetic': 2}),
    # v1.2.1: a country's own war that goes on (the live data of Dec 31 2026). A neighbor's war is not one.
    ('mali', 3, 'The war between the army and armed groups, which began in 2012, goes on. No new major act is in this week\u2019s news.', [], {'kinetic': 3}),
    # v1.2.2: the live data of 18:16Z the same day.
    ('mali', 3, 'The army struck militant bases in Mali this week.', [], {'kinetic': 3}),
    ('mali', 3, 'The trade war between them slowed, and talk goes on.', [], {'economic': 3}),
    ('chad', 2, 'The level comes from news on the war in Sudan. Trade goes on.', [], {'economic': 2}),
    # nothing names a type, or only a quoted headline or a line that changes no level does: stay empty
    ('panama', 2, 'The main report this week: \u201cSoldiers killed in an attack abroad\u201d (a paper).', [], {}),
    ('canada', 2, 'Talks went on. Iran threatened Canada with missiles. This does not change the level.', [], {}),
    ('greenland', 2, 'This week\u2019s reports together set the level.',
     [bare('greenland', 'talks', 'Talks', 'elevated', 'diplomatic', direction='de-escalation')], {}),
    # below L2, and where a numbered signal already gives a type, nothing is added
    ('india', 1, 'Attacks were reported.', [bare('india', 'x', 'y', 'elevated', 'kinetic')], {}),
    ('egypt', 3, 'The level comes from news on Sudan\u2019s war and the Nile.', [sig('egypt', 3, 5, 'diplomatic')], {'diplomatic': 3}),
    ('saudi_arabia', 4, 'The level comes from news on attacks on Saudi Arabia.', [sig('saudi_arabia', 4, 5, 'economic')], {'economic': 4}),
]
for country, level, reason, signals, want in LIVE:
    assert one(country, level, reason, signals) == want, (country, one(country, level, reason, signals))
print('ok  a country at L2 or higher has the type its own data names, and no guess')

# Every sentence that this server writes for a war that goes on names the type.
import war_floor
WARS = [str(w.get('reason') or '') for w in war_floor.WARS.values() if isinstance(w, dict)]
WARS = [w for w in WARS if 'go on' in w or 'goes on' in w]
assert WARS and all(gpi_map._type_named(w + '.') == 'kinetic' for w in WARS), [w for w in WARS if gpi_map._type_named(w + '.') != 'kinetic']
WARS = ['the war between the army and armed groups, which began in 2012, goes on', 'the war between Pakistan and Afghanistan goes on',
        'the war in the east between the army and rebel groups goes on', 'the war in Cabo Delgado between the army and Islamic State fighters goes on',
        'the war between the US and Iran goes on', "Israel's wars in Gaza, in Lebanon and with Iran go on",
        'Israeli forces are still in southern Lebanon, and their fight with Hizballah goes on'] + WARS
for w in WARS:
    for text in (w + '.', w[0].upper() + w[1:] + '. No new major act is in this week\u2019s news.', 'Two outlets report it. ' + w[0].upper() + w[1:] + '.'):
        assert gpi_map._type_named(text) == 'kinetic', text
for text, want in (('The fight against corruption goes on.', ''), ('The fight against inflation goes on.', ''), ('The fight between parties in parliament goes on.', 'governance'),
                   ('The price war between shops goes on.', ''), ('Talks to end the war with Iran go on.', ''), ('Talks to end the war between the army and the RSF go on.', ''),
                   ('The war of words between the two leaders goes on.', ''), ('The war against corruption goes on.', ''), ('The culture war in the schools goes on.', ''),
                   ('Aid for people who fled the war in Sudan goes on.', ''), ('The trade war between the US and China goes on.', 'economic')):
    assert gpi_map._type_named(text) == want, (text, gpi_map._type_named(text))
print('ok  all %d sentences for a war that goes on read as kinetic' % len(WARS))

# ── v1.2.0: a region can state the type (India, the live data of Dec 28 and 30 2026) ──
ODDS = 'India and Pakistan were at odds this week.'
assert one('india', 2, ODDS) == {}                                                 # the gap itself
assert one('india', 2, ODDS, stated='diplomatic') == {'diplomatic': 2}
assert one('india', 2, 'This week\u2019s reports together set the level. No single event stands out.', stated='diplomatic') == {'diplomatic': 2}
assert one('india', 1, ODDS, stated='diplomatic') == {}                            # below L2 nothing is added
assert one('india', 4, 'India and Pakistan exchanged fire. An attack killed ten.', stated='diplomatic') == {'kinetic': 4}
assert one('india', 3, ODDS, [sig('india', 3, 5, 'economic')], stated='diplomatic') == {'economic': 3}
for odd in ('', 'loud', 7, [], {}, True):
    assert one('india', 2, ODDS, stated=odd) == {}, odd
print('ok  a type that a region states is used, and an odd one is not')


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

# v1.2.2: what the Africa and Asia pages write for one act of war, and near words that are not one.
ACTS = ['The army struck militant bases in Gao in the north this week.', 'The army and JNIM fought in Kidal in the north this week.', 'Troops and armed groups fought in Mali this week.',
        'The army says it took Tonka in the north this week.', 'Reports say JNIM took a town this week.', 'Reports say Kidal in the north changed hands this week.',
        'A town or base in Mali changed hands this week.', 'JNIM pushed toward Bamako this week.', 'JNIM kept Kayes in the west under blockade this week.',
        'A blockade or siege in Mali is in the news this week.', 'Kidnappings in Mali are in the news this week.', 'The threat from armed groups in Mali is in the news this week.',
        'Roadblocks cut routes near Bamako this week.', 'The army says it freed 12 hostages this week.', 'Militants and troops fought in Kashmir this week.']
for text in ACTS:
    assert gpi_map._type_named(text) == 'kinetic', text
for text, want in (('The parties fought in parliament over the budget this week.', 'governance'), ('The two leaders struck a deal this week.', ''), ('The new president took office this week.', ''),
                   ('Reports say the general took power this week.', ''), ('The army says it took part in talks this week.', ''), ('The mine changed hands this week.', ''),
                   ('The US blockade on fuel for Cuba is in the news this week.', ''), ('Lawyers fought in court over the vote this week.', 'governance'), ('A bank strike goes on.', '')):
    assert gpi_map._type_named(text) == want, (text, gpi_map._type_named(text))
print('ok  %d sentences for one act of war read as kinetic' % len(ACTS))
