"""Run: python tests/test_black_sea_mines_straits.py   (no network, no Redis)

The Military page's Black Sea and Turkish Straits lanes read sea mines through black_sea_mines.py (Jan 1 2027).
Headlines marked R were published. The others are made up. The Red Sea and Hormuz keep their own reading."""
import os
import re
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import strait_reports as SR

SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'military_tracker.py'), encoding='utf8').read()
PLACES = {'hormuz': ['strait of hormuz', 'hormuz'], 'bab_el_mandeb': ['red sea'], 'bosporus': ['bosphorus', 'bosporus', 'dardanelles'],
          'black_sea': ['black sea', 'novorossiysk', 'constanta', 'izmail', 'chornomorsk', 'odesa port']}
NOW = datetime(2027, 1, 2, tzinfo=timezone.utc)
failed = 0


def check(name, got, want):
    global failed
    ok = got == want
    failed += not ok
    print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else '   got %r, want %r' % (got, want)))


def art(title, outlet, hours=5):
    return {'title': title, 'source': {'name': outlet}, 'url': 'https://example.org/' + outlet, 'publishedAt': (NOW - timedelta(hours=hours)).isoformat()}


def one(title):
    got = SR.collect([art(title, 'Reuters')], PLACES, now=NOW)
    return [(s, r[0]['kind'], r[0]['by']) for s, r in got.items()]


for title, want in [
    ('Civilian vessel hits Russian mine in Black Sea, 2 sailors injured', [('black_sea', 'ship_hit', None)]),                 # R 2023
    ('Сухогруз подорвался на мине у побережья Одессы и начал тонуть', [('black_sea', 'ship_hit', None)]),                     # R 2025
    ("Türk bayraklı kargo gemisi Karadeniz'de mayına çarptı", [('black_sea', 'ship_hit', None)]),                             # R 2023
    ('Cargo ship strikes sea mine off Odesa, crew evacuated', [('black_sea', 'ship_hit', None)]),
    ('Ukraine: Russian jets drop sea mines near Odesa port', [('black_sea', 'mines_laid', 'Russia')]),
    ('Russia accuses Ukraine of planting mines off Crimea', [('black_sea', 'mines_laid', 'Ukraine')]),
    ('Two sea mines found in the Black Sea', []),
    ('Naval mines detected near Odesa port', []),
    ('Bulgarian Navy Reports Fewer Drifting Mines in Black Sea', []),                                                          # R 2026
    ('Tanker may have hit a mine in the Black Sea', []),
    ('Turkey closes Bosphorus to ships after suspected mine', []),                                                             # R 2022
    ('Two killed by mine in Odesa region', []),
    ('Russia denies laying mines in the Black Sea', [('black_sea', 'denied', 'Russia')]),
    ('Russian drone hits tanker in Black Sea', [('black_sea', 'ship_hit', None)]),
    ('Houthis Have Begun Mining Southern Red Sea Shipping Lanes, Coalition Says', [('bab_el_mandeb', 'mines_laid', 'The Houthis')]),   # R 2026
    ("Iran's Navy Says Four Tankers Hit Mines in Hormuz Overnight, Guards Claim Two More", [('hormuz', 'ship_hit', None)]),           # R 2026
    ('Naval mines found in the Strait of Hormuz', [('hormuz', 'mines_laid', None)]),
]:
    check(title, one(title), want)


def lane(titles):
    rows = [art(t, 'Outlet %d' % i) for i, t in enumerate(titles)]
    return SR.levels(SR.update(SR.collect(rows, PLACES, now=NOW), {}, NOW), NOW).get('black_sea', {})


check('two outlets, a found mine: no effect', lane(['Two sea mines found in the Black Sea', 'Navy finds mines in the Black Sea']), {})
check('one outlet, a hit ship: no effect', lane(['Cargo ship hits mine in Black Sea']), {})
hit = lane(['Cargo ship hits mine in Black Sea', 'Mine damages grain ship near Chornomorsk'])
check('two outlets, a hit ship: Contested', hit.get('level'), 'contested')
check('the text names the mine', 'hit by a mine in the Black Sea' in hit.get('text', ''), True)
laid = lane(['Ukraine: Russian jets drop sea mines near Odesa port', 'Russia lays mines in Black Sea, Ukraine says'])
check('two outlets, new mines: Contested', laid.get('level'), 'contested')
check('the text says whose claim it is', laid.get('text'), 'Ukraine says Russia laid naval mines in the Black Sea. No second side has confirmed it.')

fn = re.search(r'def _apply_chokepoint_critical_multiplier.*?return max_mult\n', SRC, re.S).group(0)
ns = {'re': re, 'CHOKEPOINT_CRITICAL_KEYWORDS': {'mining': 3.0, 'blockade': 2.5}}
exec(fn, ns)
mult = lambda t: ns['_apply_chokepoint_critical_multiplier']({'article_title': t})
check('demining is not mining', mult('Demining of Black Sea corridor to take years'), 1.0)
check('mining still counts', mult('Houthis have begun mining the Red Sea'), 3.0)

print('%d failed' % failed)
sys.exit(1 if failed else 0)
