# The "Military Wing Re-Activation" red line and the two-front alert need an act by
# Hizballah. Israeli strikes alone set neither. Run: python3 -I tests/test_lebanon_red_line.py
import contextlib, io, os, sys, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
for name in ('requests', 'flask', 'feedparser'):
    try:
        __import__(name)
    except ImportError:
        sys.modules[name] = x = types.ModuleType(name)
        x.jsonify = x.request = x.Flask = None
with contextlib.redirect_stdout(io.StringIO()):
    import lebanon_signal_interpreter as LSI
    import rhetoric_tracker as RT

fails = 0


def check(name, ok):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name)


def scan(strikes=7, attacks=0, rockets=4, wing=1, phrase=None, street=16, armed=0, ground=1):
    layer = lambda n: {'outlets': n, 'non_telegram': n, 'examples': []}
    acted = {}
    if strikes:
        acted['israeli_strike'] = {'level': 4, 'outlets': strikes}
    if attacks:
        acted['hizballah_attack'] = {'level': 4, 'outlets': attacks}
    return {'rockets_level': rockets, 'ground_ops_level': ground, 'crossborder_level': 2, 'internal_fracture_level': 4,
            'theatre_level': max(rockets, ground, 4), 'theatre_escalation_level': max(rockets, ground, 4),
            'rhetoric_score': 58, 'theatre_score': 58, 'ceasefire_level': 1, 'who_acted': acted,
            'level_evidence': [{'kind': 'israeli_strike', 'level': 4}] * 8,
            'actors': {'hezbollah_military': {'escalation_level': wing, 'escalation_phrase': phrase},
                       'israel_lebanon': {'escalation_level': 4}, 'lebanese_government': {'escalation_level': 4}},
            'internal_layers': {'state_vs_hezbollah_street': layer(street), 'state_paralysis': layer(6),
                                'armed_hezbollah_vs_state': layer(armed), 'restraint': layer(1)}}


def read(**kw):
    s = scan(**kw)
    with contextlib.redirect_stdout(io.StringIO()):
        s['interpretation'] = i = LSI.interpret_signals(s)
        top = {t['category']: t for t in LSI.build_top_signals(s)}
    line = [r for r in i['red_lines']['triggered'] if r['id'] == 'hezbollah_military_reactivation']
    return (line[0]['status'] if line else None), i['two_front_test'], top, i, s


line, two, top, i, s = read()
check('Israeli strikes alone: no red line and no alert', line is None and two['state'] == 'consistent')
check('... and the text does not call the south quiet',
      'southern front is quiet' not in two['reading'] + ' '.join(two['consistent_indicators']) and 'active (L4)' in two['reading'])
check('... the headline line names Israel, at the same level and priority',
      top['kinetic_pressure']['short_text'].endswith('Israeli strikes L4')
      and (top['kinetic_pressure']['level'], top['kinetic_pressure']['priority']) == (4, 13))
check('... Lebanon stays L4, score 58', (s['theatre_level'], s['rhetoric_score']) == (4, 58) and top['theatre_high']['level'] == 4)

line, two, top, i, s = read(attacks=2)
check('two outlets report a Hizballah attack: red line and alert, even when the eight shown reports are all strikes',
      line == 'BREACHED' and two['state'] == 'contrary' and 'Hizballah attacks Israel (L4)' in two['reading'])
check('... and the headline line reads as before', top['kinetic_pressure']['short_text'].endswith('Active rocket fire L4'))
line, two, *_ = read(attacks=1)
check('one outlet reports it: approaching, and the test is testing', line == 'APPROACHING' and two['state'] == 'testing')

line, two, top, i, s = read(wing=4, phrase='israeli strike')
check('a strike ON the military wing is not an act BY it',
      line is None and two['state'] == 'consistent' and i['so_what']['scenario'] == 'ACTIVE CONFLICT -- Israeli Strikes in Lebanon'
      and 'resumed active operations' not in i['so_what']['situation'])
line, two, *_ = read(wing=5, phrase='hezbollah launched rockets')
check('the military wing\'s own fire counts', line == 'BREACHED' and two['state'] == 'contrary')
line, two, *_ = read(wing=3, phrase='will strike israel')
check('a threat by the military wing: approaching, no alert', line == 'APPROACHING' and two['state'] == 'consistent')
line, two, *_ = read(armed=2)
check('armed action against the army still sets the alert without any fire at Israel', line is None and two['state'] == 'contrary')
line, two, *_ = read(strikes=0, rockets=1)
check('quiet south: the old words stay', line is None and 'the southern front is quiet. This' in two['reading'])

# the tracker counts every report of the week by outlet
item = lambda kind: {'kind': kind, 'title': 't'}
week = {'v:rockets': {'4': dict({'o%d' % n: item('israeli_strike') for n in range(9)}, naharnet=item('hizballah_attack'))},
        'a:hezbollah_military': {'5': {'reuters': item('hizballah_attack')}, '4': {'naharnet': item('hizballah_attack')}},
        'v:internal_fracture': {'4': {'x': item(None)}}}
got = RT.who_acted(week)
check('who_acted: outlets counted once across threads, highest level kept',
      got['hizballah_attack'] == {'level': 5, 'outlets': 2, 'sources': ['naharnet', 'reuters']}
      and got['israeli_strike']['outlets'] == 9 and set(got) == {'hizballah_attack', 'israeli_strike'})
check('who_acted: nothing this week is an empty answer', RT.who_acted({}) == {} and RT.who_acted(None) == {})
print('%d failed' % fails)
sys.exit(1 if fails else 0)
