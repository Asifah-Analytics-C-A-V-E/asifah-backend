"""Run: python tests/test_colombia_military.py   (no network, no Redis)

Dec 26 2026: Colombia's military card read Normal during a drone war. The words
needed an exact order, and the news search brought mostly stories older than the
7 days that the scan keeps. The headlines below are real, from Dec 14 to 26 2026,
except the ones marked "made up".
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import military_tracker as M

FAILS = []


def on_card(title):
    result = M.analyze_article_military({'title': title, 'description': title, 'content': title,
                                         'source': {'name': 'test'}})
    return any(s['actor'] == 'colombia' for s in result['signals'])


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name, got, want))
    if not ok:
        FAILS.append(name)


COUNTS = [
    'Six soldiers killed in drone attack in Colombia amid wave of violence',
    'Colombia Drone Attack Kills Six Soldiers in Catatumbo, Army Blames ELN',
    '8 killed, 7 injured in armed attack in western Colombia',
    'Colombia Orders More Troops to Catatumbo After Drones Wound Two Minors',
    'A soldier dies and another is injured in a bombing with explosives in Arauca, Colombia',
    'Nuevo ataque con drones explosivos contra el Ejército en Antioquia dejó tres militares heridos',
    'Nuevo ataque con drones contra batallón del Ejército en Tibú, Norte de Santander: reportan fuego cruzado',
    'Silvia, Cauca, vivió horas de tensión por combates entre Ejército y disidencias armadas',
    'De la Espriella confirmó un bombardeo contra disidencias de las FARC en Barrancominas, Guainía',
]
DOES_NOT_COUNT = [
    'Importaciones de acero desde China se dispararon de 15.000 a 310.000 toneladas en Colombia',
    'MERS en China: ¿qué es el coronavirus que dejó un muerto en Urumqi y cómo vigila Colombia?',
    # made up: another country's war, with and without Colombia in the headline
    'Russian drone attack kills four in Kharkiv',
    'Colombian mercenaries killed in Russian drone attack near Pokrovsk',
    'Mercenarios colombianos mueren en ataque con drones en Sudán',
    'Colombia condemns Israeli airstrike on Gaza school',
    'Colombia evacuates citizens after Iranian drone attack on Kuwait',
    'Caucasus gas line hit by drone attack',
    'Ataque con drones en Járkiv deja tres muertos | El Colombiano',
]
# Old stories that Google News gives this week's date. Made up, on the pattern of the real ones.
OLD_STORIES = [
    'ELN drone attack kills three soldiers in Arauca, Colombia, in 2024',
    'Colombia: ataque con drones en Cauca dejó dos soldados muertos en julio de 2025',
    'President Petro condemns drone attack on army base in Cauca, Colombia',
    'Presidente Duque ordena ofensiva del Ejército contra el ELN en Arauca',
    'Gobierno Petro suspende bombardeo contra disidencias en Guaviare',
    'Colombia drone attack: 2026 in review',
]
# Made up: events in the countries next door, some with Colombia or a Colombian group in the headline.
NEIGHBORS = [
    'Drone attack on army base in Ecuador near Colombian border kills four',
    'Colombian dissidents ambush Ecuadorian soldiers in Sucumbios',
    'ELN drone attack hits Venezuelan military post in Apure, Colombia says',
    'Drone attack in Venezuela kills six soldiers near Colombia border',
    'Ataque con drones contra base militar de Ecuador; Colombia ofrece apoyo',
    'Soldados venezolanos heridos en ataque con drones del ELN en Apure',
    'Peruvian police officers killed in ambush near Colombia',
    'Brazilian army base hit by explosive drone near Leticia, Colombia',
]
# Made up: drones and police with no attack, and the armed groups in court, talks and politics.
CIVILIAN = [
    'Colombian police use drones to watch New Year crowds in Bogotá',
    'Policía vigila con drones las carreteras de Antioquia',
    'Drone light show opens the Cali Fair in Colombia',
    'Colombia coffee growers use drones to spray crops in Cauca',
    'Drone strikes passenger plane at Bogotá airport, no injuries',
    'Medellín, Antioquia: entregas de medicinas con drones',
    'Inauguran estación de policía en Tibú, Norte de Santander',
    'Noche de combates de boxeo en Bogotá',
    'Colombia court sentences former FARC leaders for kidnapping',
    'JEP Colombia: exjefes de las FARC piden perdón a las víctimas',
    'Marcha de disidencias sexuales en Bogotá',
]
# These name a neighbor, a year or a past president and are still this week's news in Colombia.
STILL_COUNTS = [
    'Colombian army fights ELN in Arauca near the border with Venezuela',
    'Colombian soldiers killed in Catatumbo, the worst attack since 2019',
    'Drone attack in Colombia kills two soldiers, former president Petro calls for talks',
]
for t in OLD_STORIES + NEIGHBORS + CIVILIAN:
    check(t[:70], on_card(t), False)
for t in STILL_COUNTS:
    check(t[:70], on_card(t), True)

# An old story with no mark in its headline can't be told from a new one. One alone must not lift the card.
one = M.analyze_article_military({'title': 'Two soldiers killed in Colombia drone attack', 'description': '',
                                  'content': '', 'source': {'name': 'test'}})
one = sum(s['weight'] for s in one['signals'] if s['actor'] == 'colombia')
strongest = max(M.calculate_regional_tension_multiplier(set(range(n))) for n in (1, 10, 25, 60))
check('one unmarked old story leaves the card at Normal', M.determine_alert_level(one * strongest), 'normal')

for t in COUNTS:
    check(t[:70], on_card(t), True)
for t in DOES_NOT_COUNT:
    check(t[:70], on_card(t), False)

feeds = {k: v for k, v in M.DEFENSE_RSS_FEEDS.items() if k.startswith('Colombia')}
check('two feeds, both limited to the 7 days the scan keeps',
      (len(feeds), all('when:7d' in v for v in feeds.values())), (2, True))
check('its own signals set its own card', 'colombia' in M.SELF_TARGET_ACTORS, True)

print('\n%d failed' % len(FAILS))
sys.exit(1 if FAILS else 0)
