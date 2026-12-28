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

# A strike with a fire or a collapse after it is an act, in both word orders.
STRIKES = """Israel strikes arms depot in Daraa, fire breaks out
Israeli jets hit Damascus building, collapse kills six
Fire at depot after Israeli strike in Daraa, Syria
Building collapse kills six in Damascus after Israeli jets strike
Israeli army hits warehouse in Quneitra, Syria, blaze seen for miles
Israeli artillery targets village in Daraa, homes on fire
Israeli drone hits car in Quneitra, Syria, vehicle on fire
Israeli warplanes pound Syrian army base near Damascus, fires break out
Depot in Daraa, Syria on fire after being hit by Israeli jets
Turkish jets strike village in northern Syria, building collapse kills five
Turkey hits Kurdish oil site in Hasakah, Syria, fire kills six
Turkish drone hits truck near Qamishli, Syria, vehicle in flames, two Kurds killed
Fire at Kurdish oil depot in northeast Syria after Turkish strike kills 5
Turkey bombs power station in Kurdish northeast Syria, fire erupts
Russian warplanes hit Suwayda, Syria, house collapse kills five
Syrian army hits Druze village in Suwayda, houses on fire, 6 killed
Syrian forces pound Suwayda, building collapse kills seven
Syrian army strikes Kurdish post in Hasakah, fire kills six
Fire kills six in Suwayda, Syria after army strike
Building collapses in Suwayda, Syria after strike by Syrian army jets, 5 killed
Israel has hit Daraa again, fire breaks out at Syrian base
Israeli missile hits building in Damascus, collapse kills two
إسرائيل تستهدف مستودع أسلحة في درعا واندلاع حريق
حريق في مستودع بدرعا بعد ضربة إسرائيلية
الطيران الإسرائيلي يضرب مبنى في دمشق وانهيار المبنى ومقتل ستة
انهيار مبنى في دمشق إثر غارة إسرائيلية
الجيش السوري يستهدف السويداء واندلاع حرائق ومقتل خمسة
طائرات تركية تضرب موقعا للأكراد في الحسكة واندلاع حريق
ישראל תקפה מחסן נשק בדרעא בסוריה, שריפה פרצה
שריפה במחסן נשק בדרעא בסוריה לאחר תקיפה ישראלית""".split('\n')
# US strikes on ISIS are pressure on the group, so its line stays "talk", as before. They are not accidents.
NOT_ACCIDENTS = """US strikes ISIS site in Syria, building collapse kills nine
US jets target Islamic State cave in Syria, collapse of tunnel kills 7
מטוסי חיל האוויר פגעו במבנה בדמשק, קריסת הבניין""".split('\n')
MORE_ACCIDENTS = """Lightning strikes house in Suwayda, Syria, fire kills five
Lightning strike sparks fire in Suwayda, Syria, 5 killed
Syria strikes deal with Druze after Suwayda bus fire kills 9
Truck strikes bus in Suwayda, Syria, accident kills 7
Storm hits Suwayda, Syria, building collapse kills five
Syrian army truck hits bus in Suwayda, crash kills six
Turkish army vehicle hits wall in northern Syria, accident kills three soldiers
Fire hits Syrian army depot in Suwayda, five killed
Israeli helicopter hit by technical fault, crash in Quneitra, Syria
Syrian army hit by bus crash in Suwayda, six killed
Earthquake hits Syria, building collapse kills 9 in Suwayda
Floods in Syria hit Suwayda, house collapse kills five
Workers strike in Suwayda, Syria after factory fire kills 5
Turkey hits record heat, fires in northern Syria kill 5
Fire at Israeli army base in Golan near Quneitra, Syria
Wildfire hits Quneitra, Syria, near Israeli border
صاعقة تضرب منزلا في السويداء وحريق يقتل خمسة
حريق في السويداء يقتل خمسة والجيش السوري يساعد""".split('\n')
for t in STRIKES:
    check('strike: ' + t, F.classify(t)[1] in ('act', 'grave'), True)
for t in NOT_ACCIDENTS:
    check('not an accident: ' + t, F.an_accident(t), False)
for t in MORE_ACCIDENTS:
    check('accident: ' + t, (F.an_accident(t), F.classify(t)[1] in ('act', 'grave')), (True, False))

# The level. Two outlets with the same accident move nothing; two outlets that name attackers do.
FIRE = ['18 killed in Sweida, Syria bus fire - Reuters', 'Bus fire kills 18 in Suwayda, Syria - AP', 'Suwayda bus fire in Syria kills 18, cause unknown - AFP']
NAMED = ['Gunmen set bus on fire in Suwayda, Syria, killing 18 - Reuters', 'Suwayda bus fire in Syria was an attack, 18 killed - AP']
check('three outlets on a bus fire: no level', level(*FIRE), 0)
check('one outlet names attackers: no level yet', level(*(FIRE + NAMED[:1])), 0)
check('two outlets name attackers: L4', level(*(FIRE + NAMED)), 4)
check('a bus fire beside Israeli raids: L3 stays', level(*(FIRE + ['Israeli forces raid village in Quneitra, Syria - Reuters', 'Israeli army stages fresh incursion into southern Syria - AP'])), 3)
check('Israeli jets hit a Damascus building, two outlets: L4', level('Israeli jets hit Damascus building, collapse kills six - Reuters', 'Israel strikes Damascus building, collapse kills six - AP'), 4)

print()
print('ALL PASS' if not FAILS else '%d FAILED: %s' % (len(FAILS), '\n  '.join(FAILS)))
sys.exit(1 if FAILS else 0)
