"""Run: python tests/test_syria_accidents.py   (no network, no Redis)

A fire, a crash or a collapse is an accident, also when many people die. It is an event when the
headline names gunmen, a bomb, an attack or a claim. "Cause unknown" is not an attack, and a later
headline that names attackers counts on its own.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_TOKEN'):
    os.environ.pop(k, None)
from datetime import datetime, timezone, timedelta
import syria_flashpoints as F

NOW = datetime.now(timezone.utc)
FAILS = []
_n = [0]


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name[:120], got, want))
    if not ok:
        FAILS.append(name)


def item(title, days=1):
    _n[0] += 1
    return {'title': title, 'source': 'Syria+search', 'published': (NOW - timedelta(days=days)).isoformat(),
            'url': 'https://news.google.com/rss/articles/%d' % _n[0], 'description': title}


def level(*titles):
    return F.for_level(F.read([item(t) for t in titles]))['level']


# Accidents. None of them is an event at a flashpoint.
ACCIDENTS = [
    '18 killed in Sweida, Syria bus fire',
    'Coal mine collapse kills 20 in Sweida, Syria',
    'Bus catches fire on Suwayda road in Syria, killing 9',
    'Fire breaks out in Suwayda hospital, Syria, killing six',
    'Fire at fuel depot in Suwayda, Syria kills 7',
    'Huge blaze kills 12 at Suwayda market in Syria',
    'Six killed as truck plunges into ravine near Suwayda, Syria',
    'Minibus overturns on Suwayda road in Syria, 8 dead',
    'Well collapse kills five workers in Suwayda, Syria',
    'Roof collapses at Suwayda school in Syria, killing 5',
    'Gas cylinder explosion kills family of six in Suwayda, Syria',
    'Generator explosion kills 5 in Suwayda, Syria',
    'Carbon monoxide kills five in Suwayda, Syria',
    'Syrian soldiers killed in road accident in Suwayda',
    'Tent fire kills three children at camp in Hasakah, Syria',
    'Prison fire kills 11 in Hasakah, Syria, Kurdish officials say',
    'Kurdish forces say 7 killed in bus crash near Qamishli, Syria',
    'Tunnel collapse kills six Kurdish workers in northeast Syria',
    'Turkish soldiers killed in vehicle accident in northern Syria',
    'Turkish army truck overturns in northern Syria, five soldiers killed',
    'Syrian soldiers killed as truck overturns on Lebanon border',
    'Fire kills 6 in Syrian refugee camp in Lebanon near border',
    'Firefighters battle deadly fire in Suwayda, Syria; 5 killed',
    'Suwayda blast in Syria kills 5, cause unknown',
    'Five killed in Suwayda bus fire in Syria, cause still unclear',
    'Bus fire kills 18 in Suwayda, Syria; no attack suspected',
    'Fire kills 6 in Suwayda, Syria, not an attack, police say',
    'Bus crash kills 6 in Suwayda, Syria despite ceasefire',
    'مقتل 7 أشخاص في حريق حافلة في السويداء',
    'مقتل خمسة عمال بانهيار بئر في ريف السويداء',
    'مقتل ستة أشخاص بحادث سير في السويداء',
    'مقتل خمسة في انفجار بالسويداء لأسباب مجهولة',
]
# The same places, with somebody who did it. Real headlines first.
ATTACKS = [
    ('Shots fired on a bus in Syria’s Druze province of Sweida, two killed', 'suwayda', 'act'),
    ('Car bombs strike predominantly Druze Syrian province, activists say; 4 killed, including sheikh', 'suwayda', 'act'),
    ('Four Killed in Suspected Drone Strike near Suwayda Amid Rising Tensions in Southern Syria', 'suwayda', 'act'),
    ('Gunmen kill 9 in Suwayda, Syria and set bus on fire', 'suwayda', 'grave'),
    ('Bus fire in Suwayda, Syria was an attack, police say; 9 killed', 'suwayda', 'grave'),
    ('Bomb caused bus fire that killed 18 in Suwayda, Syria', 'suwayda', 'grave'),
    ('ISIS claims responsibility for Suwayda bus fire that killed 18 in Syria', 'isis', 'grave'),
    ('Bus crash kills 6 in Suwayda, Syria after gunmen open fire', 'suwayda', 'grave'),
    ('Fire breaks out in Suwayda, Syria after shelling kills five', 'suwayda', 'grave'),
    ('Building collapse kills 7 in Suwayda, Syria after rocket attack', 'suwayda', 'grave'),
    ('Arson kills 5 in fire at Druze shrine in Syria', 'suwayda', 'grave'),
    ('Tribal fighters torch homes in Suwayda, Syria, killing five', 'suwayda', 'grave'),
    ('Tribal fighters set homes ablaze in Suwayda, Syria, 3 killed', 'suwayda', 'act'),
    ('Two killed by sniper fire in Suwayda, Syria', 'suwayda', 'act'),
    ('Syrian forces fire at car in Suwayda, two killed', 'suwayda', 'act'),
    ('Three killed in exchange of fire in Suwayda, Syria', 'suwayda', 'act'),
    ('Cause unknown, but gunmen seen before blast killed 5 in Suwayda, Syria', 'suwayda', 'grave'),
    ('Israeli patrol fires at shepherds in Quneitra, Syria', 'israel', 'act'),
    ('Israeli forces open fire in Quneitra, Syria', 'israel', 'act'),
    ('Israeli shelling sparks forest fire in Quneitra, Syria', 'israel', 'act'),
    ('Kurdish forces say drone strike caused prison fire in Hasakah, Syria, 7 killed', 'kurds', 'grave'),
    ('7 Syrian soldiers killed in SDF drone attack in Hasakah', 'kurds', 'grave'),
    ('Bombing of bus kills 9 Syrian soldiers, ISIS claims attack', 'isis', 'grave'),
    ('مقتل 6 أشخاص في حريق حافلة بعد هجوم مسلح في السويداء', 'suwayda', 'act'),
    ('إصابة مدنيين بانفجار عبوة ناسفة واحتراق سيارة في السويداء', 'suwayda', 'act'),
]
for t in ACCIDENTS:
    check('accident: ' + t, F.classify(t)[1] in ('act', 'grave'), False)
for t, f, tier in ATTACKS:
    check('attack: ' + t, F.classify(t), (f, tier))

# The level. Two outlets with the same accident move nothing; two outlets that name attackers do.
FIRE = ['18 killed in Sweida, Syria bus fire - Reuters', 'Bus fire kills 18 in Suwayda, Syria - AP', 'Suwayda bus fire in Syria kills 18, cause unknown - AFP']
NAMED = ['Gunmen set bus on fire in Suwayda, Syria, killing 18 - Reuters', 'Suwayda bus fire in Syria was an attack, 18 killed - AP']
check('three outlets on a bus fire: no level', level(*FIRE), 0)
check('one outlet names attackers: no level yet', level(*(FIRE + NAMED[:1])), 0)
check('two outlets name attackers: L4', level(*(FIRE + NAMED)), 4)
check('a bus fire beside Israeli raids: L3 stays', level(*(FIRE + ['Israeli forces raid village in Quneitra, Syria - Reuters', 'Israeli army stages fresh incursion into southern Syria - AP'])), 3)

print()
print('ALL PASS' if not FAILS else '%d FAILED: %s' % (len(FAILS), '\n  '.join(FAILS)))
sys.exit(1 if FAILS else 0)
