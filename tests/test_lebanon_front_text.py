# Lebanon page text: "quiet" only when the southern front is low, and the text
# names who acted. Run: python3 -I tests/test_lebanon_front_text.py
import contextlib, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
import lebanon_signal_interpreter as LSI


def scan(rockets=0, ground=0, kinds=(), street=15, paralysis=4, armed=0, mil=1):
    def layer(n):
        return {'outlets': n, 'non_telegram': n, 'count': n, 'sources': ['o%d' % i for i in range(n)]}
    return {'rockets_level': rockets, 'ground_ops_level': ground, 'theatre_escalation_level': max(rockets, ground, 2),
            'rhetoric_score': 40, 'ceasefire_level': 1,
            'actors': {'hezbollah_military': {'escalation_level': mil}, 'israel_lebanon': {'escalation_level': rockets}},
            'internal_layers': {'state_vs_hezbollah_street': layer(street), 'state_paralysis': layer(paralysis),
                                'armed_hezbollah_vs_state': layer(armed)},
            'level_evidence': [{'kind': k, 'level': max(rockets, ground), 'thread': 'v:rockets'} for k in kinds]}


def read(**kw):
    with contextlib.redirect_stdout(io.StringIO()):
        r = LSI.interpret_signals(scan(**kw))
    return r, r['so_what']


QUIET = ('front is quiet', 'Blue Line quiet', 'Blue Line is quiet', 'inward turn', 'what drives the read')
fails = 0


def check(name, ok):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name)


def texts(r, sw):
    tf = r['two_front_test']
    return ' '.join([sw['scenario'], sw['situation'], sw['assessment'], sw.get('unasked_question', ''),
                     tf['reading']] + tf['consistent_indicators'])


for lv in (0, 1, 2):
    r, sw = read(rockets=lv)
    check('L%d: says quiet and inward turn' % lv,
          'The southern front is quiet (L%d), so this is an inward turn' % lv in sw['situation']
          and sw['unasked_question'].startswith('Why is Hizballah turning its pressure inward'))
for lv in (3, 4, 5):
    for ground in (False, True):
        r, sw = read(**({'ground': lv} if ground else {'rockets': lv}))
        t = texts(r, sw)
        check('L%d %s: no quiet claim anywhere' % (lv, 'ground' if ground else 'rockets'),
              not any(q in t for q in QUIET) and 'two fronts' in sw['situation'])
r, sw = read(rockets=4, kinds=['israeli_strike'])
check('Israeli strikes: situation names Israel',
      'The southern front is active (L4): Israel struck targets in Lebanon this week.' in sw['situation'])
check('Israeli strikes: headline does not blame Hizballah', sw['scenario'] == 'ACTIVE CONFLICT -- Israeli Strikes in Lebanon')
check('Israeli strikes: question', sw['unasked_question'].startswith("Will Hizballah answer Israel's strikes"))
r, sw = read(rockets=4, kinds=['hizballah_attack'])
check('Hizballah attack: headline kept', sw['scenario'].endswith('Hezbollah Resumed Operations') and 'Hizballah attacked Israel' in sw['situation'])
r, sw = read(rockets=4, kinds=['israeli_strike', 'hizballah_attack'])
check('both acted: headline kept, both named', sw['scenario'].endswith('Hezbollah Resumed Operations') and 'and Hizballah attacked Israel' in sw['situation'])
r, sw = read(rockets=4, kinds=['israeli_strike'], mil=4)
check('Hizballah military at L4: headline kept', sw['scenario'].endswith('Hezbollah Resumed Operations'))
r, sw = read(rockets=4)
check('no evidence list: neutral reason', 'reports describe strikes, rockets or missiles' in sw['situation'])
print('%d failed' % fails)
sys.exit(1 if fails else 0)
