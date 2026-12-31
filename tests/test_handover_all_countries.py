"""Run: python tests/test_handover_all_countries.py   (no network, no Redis). The same test on every backend.

Dec 31 2026: bodies that come back, and funerals, are not a new attack in any country
(handover.py 1.1.0, asked by confirmed_act.py). A new attack in the same headline still counts.
"""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_TOKEN'):
    os.environ.pop(k, None)
from datetime import datetime, timedelta, timezone

import confirmed_act as CA
from handover import is_handover

NOW, FAILS = datetime.now(timezone.utc), []


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name[:130], got, want))
    if not ok:
        FAILS.append(name)


def three(title):
    return [{'title': '%s - %s' % (title, o), 'source': o, 'url': 'https://%s.com/x' % o.lower(), 'published': (NOW - timedelta(days=1)).isoformat()}
            for o in ('Reuters', 'AFP', 'Dawn')]


HANDOVER = [
    ('syria', 'Syria receives bodies of six men killed by Israeli forces in the country\'s south'),
    ('lebanon', 'Lebanon receives bodies of 6 men killed by Israeli forces in south Lebanon'),
    ('iraq', 'Iraq receives bodies of six fighters killed in US strike in Anbar'),
    ('iraq', 'Funeral held in Baghdad for six fighters killed in US strike on Iraq'),
    ('yemen', 'Yemen receives bodies of 12 fighters killed in Marib in prisoner swap'),
    ('israel', 'Bodies of six hostages killed by Hamas returned to Israel'),
    ('iran', 'Iran receives bodies of six guards killed in US strike on Iran'),
    ('ukraine', 'Ukraine receives bodies of 1,000 soldiers killed in war with Russia'),
    ('ukraine', 'Russia returns bodies of 1,000 Ukrainian soldiers killed in Donetsk'),
    ('nigeria', 'Nigeria buries 24 killed in Zamfara attack'),
    ('nigeria', 'Families receive bodies of 24 killed in Zamfara attack in Nigeria'),
    ('pakistan', 'Funeral prayers offered for 18 soldiers martyred in Noshki attack in Balochistan, Pakistan'),
    ('pakistan', 'Mass funeral for Quetta blast victims in Pakistan'),
    ('afghanistan', 'Afghanistan buries 10 killed in Pakistani airstrike on Khost'),
    ('india', 'Bodies of six soldiers killed in Pahalgam attack reach home in India'),
    ('mali', 'Mali: les corps de dix soldats tués à Gao remis aux familles'),
    ('mali', 'Mali : obsèques de dix civils tués par un drone près de Kidal'),
    ('burkina_faso', 'Burkina Faso : inhumation de 30 villageois tués dans une attaque'),
    ('lebanon', 'Six killed by Israeli fire mourned at funeral in south Lebanon'),
    ('nigeria', 'Villagers bury 60 killed by bandits in Zamfara'),
    ('mexico', 'Entregan cuerpos de seis soldados asesinados en Sinaloa, México'),
    ('colombia', 'Colombia: funeral de seis policías asesinados en Cauca'),
    ('colombia', 'Sepelio de siete soldados muertos en ataque con dron en Cauca, Colombia'),
    ('haiti', 'Haïti : funérailles des 40 victimes du massacre de Pont-Sondé'),
    ('brazil', 'Corpos de 12 mortos em ataque no Rio de Janeiro são entregues às famílias'),
    ('brazil', 'Enterro de policial morto em tiroteio no Rio de Janeiro reúne centenas'),
]
NEW_ATTACK = [
    ('nigeria', 'Zamfara: 52 mourners killed by bandits at funeral'),
    ('nigeria', 'At least 30 killed during burial in Borno, Nigeria'),
    ('iraq', 'Six dead at funeral in Kirkuk after car bomb'),
    ('mali', 'Mali: 15 civils tu\u00e9s par des djihadistes lors d\u2019un enterrement'),
    ('colombia', 'Cuatro muertos durante un velorio en Cauca, Colombia'),
    ('pakistan', 'Suicide bomber kills 12 at funeral in Peshawar, Pakistan'),
    ('pakistan', '12 killed in blast at funeral in Quetta, Pakistan'),
    ('pakistan', 'Explosion at funeral leaves 12 dead in Quetta, Pakistan'),
    ('pakistan', 'Gunmen kill 18 soldiers in Noshki, Balochistan; funerals held'),
    ('afghanistan', 'Suicide bombing at funeral kills 24 in Nangarhar, Afghanistan'),
    ('nigeria', 'Gunmen attack funeral in Zamfara, killing 24 in Nigeria'),
    ('nigeria', 'At least 20 killed in Boko Haram attack on mourners at burial in Borno, Nigeria'),
    ('nigeria', 'Bandits kill 30 villagers in Zamfara, Nigeria, bodies buried in mass grave'),
    ('ukraine', 'Russian missile strike on funeral kills 50 in Kharkiv region, Ukraine'),
    ('ukraine', 'Ukraine receives 1,000 bodies as Russian missiles kill 12 in Kyiv'),
    ('iraq', 'Baghdad hospital receives bodies of six killed in US strike on Iraq'),
    ('yemen', 'Bodies of 12 pulled from rubble after air strike on Sanaa, Yemen'),
    ('lebanon', 'Israeli strike hits funeral in south Lebanon, killing seven'),
    ('mali', 'Mali: une attaque contre un enterrement tue dix civils à Gao'),
    ('mali', 'Mali: dix soldats tués dans une embuscade près de Gao, les corps retrouvés'),
    ('burkina_faso', 'Burkina Faso : des hommes armés attaquent des funérailles, 30 civils tués'),
    ('colombia', 'Ataque armado durante funeral deja seis muertos en Cauca, Colombia'),
    ('mexico', 'Hallan cuerpos de seis personas asesinadas en Sinaloa, México'),
    ('brazil', 'Ataque armado deixa 12 mortos no Rio de Janeiro, Brasil'),
    ('brazil', 'Homens armados atacam velório e matam quatro no Rio de Janeiro, Brasil'),
]
OTHER = ['US Marine Corps returns fire, killing six in Iraq', 'Ten soldiers killed as Third Corps withdraws from Kramatorsk', 'Le corps d\u2019arm\u00e9e russe arrive \u00e0 Gao, dix tu\u00e9s',
         'El ataque deja seis muertos y restos del dron llegan a la costa', 'Israeli army remains in southern Syria, kills six in raid', 'Iran buries the deal, kills hope of truce']

for slug, t in HANDOVER:
    check('handover: ' + t, is_handover(t), True)
    check('  %s: not an act' % slug, CA.is_act(t), False)
    check('  %s: three outlets, no confirmed act' % slug, CA.find(three(t), slug, now=NOW), None)
for slug, t in NEW_ATTACK:
    check('new attack: ' + t, is_handover(t), False)
for t in OTHER:
    check('something else: ' + t, is_handover(t), False)
for t in (None, '', 5, {}):
    check('odd input %r' % (t,), is_handover(t), False)
for slug, t in (('pakistan', NEW_ATTACK[5][1]), ('nigeria', NEW_ATTACK[10][1]), ('ukraine', NEW_ATTACK[14][1]), ('colombia', NEW_ATTACK[21][1])):
    check('%s: a new attack still holds L4: %s' % (slug, t), (CA.find(three(t), slug, now=NOW) or {}).get('level'), 4)

try:
    import iraq_hold                       # the Middle East backend only
except ImportError:
    iraq_hold = None
if iraq_hold:
    for t in ('Iraq receives bodies of six fighters killed in US strike in Anbar', 'Funeral held in Baghdad for six fighters killed in US strike on Iraq'):
        check('iraq_hold: ' + t, iraq_hold.classify(t), '')
    for t in ('US strike kills six fighters in Anbar, Iraq', 'US strike on funeral kills six fighters in Anbar, Iraq'):
        check('iraq_hold, a new strike: ' + t, iraq_hold.classify(t), 'strike')

print('\n%s' % ('ALL PASS' if not FAILS else '%d FAILED:\n%s' % (len(FAILS), '\n'.join(FAILS))))
sys.exit(1 if FAILS else 0)
