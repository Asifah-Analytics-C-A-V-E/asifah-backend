"""Run: python tests/test_syria_handover.py   (no network, no Redis)

Bodies that come back, and funerals, are not a new attack. An Israeli strike inside Lebanon is not an
event on the Syrian border. The world page names the headline that set Syria's level.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_TOKEN'):
    os.environ.pop(k, None)
from datetime import datetime, timezone, timedelta
import syria_flashpoints as F
from handover import is_handover

NOW, FAILS, _n = datetime.now(timezone.utc), [], [0]


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name[:120], got, want))
    if not ok:
        FAILS.append(name)


def item(title, days=1):
    _n[0] += 1
    return {'title': title, 'source': 'Syria+search', 'published': (NOW - timedelta(days=days)).isoformat(),
            'url': 'https://news.google.com/rss/articles/%d' % _n[0], 'description': title}


def read(*titles):
    return F.read([item(t) for t in titles])


HANDOVER = '''Syria receives bodies of 6 men killed by Israel: Syrian sources, Israeli army
Syria receives bodies of six men killed by Israeli forces in the country's south
Nepal receives bodies of four UN peacekeepers killed by Israeli fire in Syria
Bodies of six Syrians killed by Israeli army handed over in Quneitra
Israel hands over bodies of six Syrians killed in December raid
Israel returns bodies of six men killed in southern Syria, army says
Six bodies returned to Syria weeks after Israeli strike
Bodies of 6 Syrians killed in Israeli strike arrive in Aleppo
Remains of six men killed by Israel arrive at Aleppo hospital after handover
Aleppo buries six men killed by Israeli forces
Funeral held in Aleppo for six killed by Israeli fire
Thousands attend funeral of 13 killed in Israeli raid on Beit Jinn
Syria, Israel exchange bodies of fighters killed in Suwayda clashes
Government and SDF swap bodies of 20 fighters killed in Aleppo clashes
سوريا تتسلم جثامين 6 أشخاص قتلوا بنيران إسرائيلية
تشييع ستة شهداء قتلوا بقصف إسرائيلي في درعا
Bodies of six soldiers killed in Kirkuk attack handed to families in Baghdad
Nigeria buries 24 killed in Zamfara attack
Bodies of Israeli strike victims returned to Syria
Bodies of six killed in Sweida clashes handed to families
Red Cross transfers remains of 15 Syrians killed in Israeli attacks
تسليم جثث ستة سوريين قتلهم الجيش الإسرائيلي في القنيطرة
إسرائيل تسلم سوريا جثامين ستة أشخاص قتلتهم في الجنوب
Israel gives back bodies of six Syrian fighters it killed
Six Syrians killed by Israel laid to rest in Aleppo
Syria: bodies of six men killed by Israel received from UN peacekeepers'''.split('\n')
NEW_EVENT = '''Israeli strike kills six in southern Syria
Daraa hospital receives bodies of six killed in Israeli strike
Morgue in Daraa receives six bodies after Israeli raid
Syria receives bodies of six men as Israeli strike kills seven near Damascus
Israel hands over six bodies, strikes Syrian army base near Damascus
Israeli strike kills six near Damascus, bodies taken to hospital
Family buried under rubble after Israeli strike kills six in Daraa
Six bodies pulled from rubble after Israeli strike on Daraa
Israeli drone strikes funeral in Daraa, kills six
Israeli strike on funeral kills eight in southern Syria
Gunmen attack funeral in Suwayda, killing five
Suicide bomber kills 12 at funeral in Homs
Israeli forces kill six in Daraa; funerals held
Syrian army shells Aleppo Kurdish areas after civilians flee
Bodies of 12 Druze found in Suwayda after clashes
Syrian government returns to Suwayda, clashes kill seven
Israeli strike kills six Syrian soldiers, army body says
Clashes erupt in Suwayda after funeral of six killed fighters
Israel strikes Damascus hours after returning bodies of six men
بين أنقاض منزلهم.. انتشال أفراد عائلة سورية قضوا بغارة إسرائيلية بجنوب لبنان
قصف إسرائيلي يستهدف جنازة في درعا ومقتل ستة
مستشفى درعا يستقبل جثامين ستة قتلوا بغارة إسرائيلية
ISIS attack kills six soldiers, bodies returned to families
Israeli army remains in southern Syria, kills six in raid
Israeli forces kill five as funeral convoy passes in Daraa
Israeli army returns to Quneitra village, kills six
Turkish drone strike kills seven in Kobani, bodies brought home
Israel strikes hospital in Daraa, six bodies arrive at morgue
Israeli shelling kills six; bodies transferred to Damascus'''.split('\n')
for t in HANDOVER:
    check('handover: ' + t, is_handover(t), True)
for t in NEW_EVENT:
    check('new event: ' + t, is_handover(t), False)
for t in (None, '', 5, {}):
    check('odd input %r' % (t,), is_handover(t), False)

# ── Dec 30 2026: the two stories that made L4 ──
A = 'Syria receives bodies of 6 men killed by Israel: Syrian sources, Israeli army - The Standard'
B = "Syria receives bodies of six men killed by Israeli forces in the country's south - T\u00fcrkiye Today"
RAIDS = ['1 Syrian killed, several wounded by Israeli army fire in southern Syria - Anews',
         'Israeli army enters southern Syrian village, shells outskirts - Anadolu Ajans\u0131',
         'Israeli forces bombard several areas of southern Syria - Al Jazeera']
check('the bodies alone', F.for_level(read(A, B))['level'], 0)
got = F.for_level(read(A, B, *RAIDS))
check('the bodies beside the week\'s raids', got['level'], 3)
check('the reason is a raid', got['headline'] in [r.rsplit(' - ', 1)[0] for r in RAIDS], True)
check('the attack itself still makes L4', F.for_level(read('Israeli strike kills six men in southern Syria - Reuters',
                                                           'Six killed in Israeli strike in southern Syria - AFP'))['level'], 4)
check('a new strike beside a handover makes L4', F.for_level(read(
    'Syria receives bodies of six men as Israeli strike kills seven near Damascus - Reuters',
    'Israeli strike kills seven near Damascus, Syria says - AFP'))['level'], 4)

# ── A strike inside Lebanon ──
for t in ('\u0628\u064a\u0646 \u0623\u0646\u0642\u0627\u0636 \u0645\u0646\u0632\u0644\u0647\u0645.. \u0627\u0646\u062a\u0634\u0627\u0644 \u0623\u0641\u0631\u0627\u062f \u0639\u0627\u0626\u0644\u0629 \u0633\u0648\u0631\u064a\u0629 \u0642\u0636\u0648\u0627 \u0628\u063a\u0627\u0631\u0629 \u0625\u0633\u0631\u0627\u0626\u064a\u0644\u064a\u0629 \u0628\u062c\u0646\u0648\u0628 \u0644\u0628\u0646\u0627\u0646',
          'Israeli strike kills seven Syrians in south Lebanon', 'Israeli drone hits Syrian civilian bus in Tripoli, Lebanon',
          'Israeli strike kills six Syrian workers in Bekaa'):
    check('in Lebanon: ' + t, F.classify(t), (None, None))
for t in ('Israeli strikes hit Lebanon and Syria, killing seven', 'Israeli jets strike Syria and Lebanon', 'Israel strikes Lebanon and Syria overnight',
          'Israel\u2019s New Government Strikes Lebanon, Gaza and Syria: What We Know About the Escalation', 'Israeli air raids on Syria, Lebanon kill two',
          'Israeli drone strike kills Hezbollah member on Syria-Lebanon road',
          '\u063a\u0627\u0631\u0627\u062a \u0625\u0633\u0631\u0627\u0626\u064a\u0644\u064a\u0629 \u0639\u0644\u0649 \u0644\u0628\u0646\u0627\u0646 \u0648\u0633\u0648\u0631\u064a\u0627'):
    check('Syria is hit too: ' + t, F.classify(t)[1] in ('act', 'grave'), True)
check('Syria only speaks', F.classify('Israeli strike kills seven Syrians in south Lebanon, Syria condemns attack'), (None, None))
for t, want in (('Israeli strike hits Syrian-Lebanese border crossing, kills two', 'act'),
                ('Israeli strike kills two Syrian soldiers on Lebanon border', 'act'),
                ('Syrian army and Hizballah clash on Lebanon border', 'act'),
                ('Syrian troops enter Lebanon', 'grave')):
    check('still an event: ' + t, F.classify(t)[1], want)
check('a strike near Damascus is Israel in Syria', F.classify(
    '\u0642\u0635\u0641 \u0625\u0633\u0631\u0627\u0626\u064a\u0644\u064a \u0644\u0645\u0633\u062a\u0648\u062f\u0639 \u0623\u0633\u0644\u062d\u0629 \u0644\u062d\u0632\u0628 \u0627\u0644\u0644\u0647 \u0642\u0631\u0628 \u062f\u0645\u0634\u0642'), ('israel', 'act'))

# ── Strikes on ISIS, and by ISIS ──
check('a strike on ISIS', F.classify('U.S. and Partner Forces Hit Islamic State Targets Across Syria in New Round of Retaliatory Strikes'), ('isis', 'talk'))
check('an attack by ISIS', F.classify('Islamic State attack kills two soldiers in Deir ez-Zor, Syria'), ('isis', 'act'))
check('ISIS hits an army post', F.classify('ISIS hits Syrian army checkpoint near Raqqa, killing three'), ('isis', 'act'))

# ── The headline that the world page quotes ──
import types
for name in ('flask', 'requests', 'feedparser'):
    try:
        __import__(name)
    except ImportError:                    # the server has them; this test needs none of them
        sys.modules[name] = types.SimpleNamespace(jsonify=None, request=None, Response=None)
import rhetoric_tracker_syria as T
box = {'good': {'level': 3, 'at': 'x', 'headline': 'Israeli strike on Tripoli bus', 'outlet': 'Someone'}, 'counts': [1]}
saved = []
put = lambda k, v, ttl: saved.append((k, v))
check('saved', T._save_reason('Israeli forces raid village in Quneitra', 'Reuters', 3, read=lambda k: box, write=put), True)
check('the right headline, the rest kept', (saved[0][1]['good']['headline'], saved[0][1]['good']['outlet'], saved[0][1]['good']['at'], saved[0][1]['counts']),
      ('Israeli forces raid village in Quneitra', 'Reuters', 'x', [1]))
check('another level: not saved', T._save_reason('A', 'B', 4, read=lambda k: box, write=put), False)
check('no memory: not saved', T._save_reason('A', 'B', 3, read=lambda k: None, write=put), False)
check('one write only', len(saved), 1)

print()
print('ALL PASS' if not FAILS else '%d FAILED: %s' % (len(FAILS), '\n  '.join(FAILS)))
sys.exit(1 if FAILS else 0)
