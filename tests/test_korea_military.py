"""Run: python tests/test_korea_military.py   (no network, no Redis)

Dec 27 2026: North Korea's military card stood empty and South Korea's had one signal,
because neither had a news feed of its own. The headlines below are samples in the style
of real ones; the old stories and the wrong-country ones are made up.
"""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import military_tracker as M

FAILS = []


def actors(title):
    result = M.analyze_article_military({'title': title, 'description': title, 'content': title,
                                         'source': {'name': 'test'}})
    return {s['actor'] for s in result['signals']}


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name, got, want))
    if not ok:
        FAILS.append(name)


NORTH = [
    'N. Korea fires short-range ballistic missiles toward East Sea: JCS',
    'North Korea fires 2 ballistic missiles into sea, Seoul claims',
    'North Korean missile lands in waters off Japan',
    "Russia unveils monument marking N. Korean troops' participation in war with Ukraine: KCNA",
    'North Korea fires its largest missile since 2017',              # news of today, with an earlier year
    'Former President Yoon on trial over North Korean drone flights',   # he is named as out of office
]
SOUTH = [
    'South Korea begins nuclear-powered submarine programme, seeks US fuel supply',
    'South Korea Receives 2nd KDX-III Batch-II Aegis Destroyer',
    'Former President Moon urges calm as South Korean warship fires warning shots',
]
OLD_STORIES = [
    'North Korea fires two ballistic missiles in 2022 launch',
    'President Moon condemns North Korea missile launch',
    'President Yoon Suk Yeol orders response after North Korea fires missile',
    'President Park Geun-hye puts South Korean warship on alert after North Korea launches rocket',
    'President Obama warns North Korea missile test will bring sanctions',
    'Kim Jong Il inspects North Korean troops',
    'North Korea missile tests: 2026 in review',
]
NOT_SOUTH = [
    'North Korea unveils nuclear-powered submarine',
    'Australia seeks nuclear-powered submarine crews',
    'Japan launches new Aegis destroyer',
]

# Dec 28 2026: the leader's name alone is not military activity.
LEADER = [
    ("North Korea\u2019s Kim Jong Un opens ski resort as daughter hits slopes", False),
    ('Kim Jong Un visits new hospital in Pyongyang', False),
    ('North Korean leader Kim calls for further expansion of nuclear forces in 2027', True),
    ('North Korea\u2019s Kim Vows to Keep Expanding Nuclear Arsenal', True),
    ('Kim Jong Un inspects new warship', True),
]
for t, want in LEADER:
    check('leader: ' + t[:60], 'north_korea' in actors(t), want)

for t in NORTH:
    check('counts for North Korea: ' + t[:60], 'north_korea' in actors(t), True)
for t in SOUTH:
    check('counts for South Korea: ' + t[:60], 'south_korea' in actors(t), True)
for t in OLD_STORIES:
    check('old story: ' + t[:60], actors(t) & {'north_korea', 'south_korea'}, set())
for t in NOT_SOUTH:
    check('not South Korea: ' + t[:60], 'south_korea' in actors(t), False)

# A search with no date limit brings back stories that are years old.
for name in ('North Korea Military (Google)', 'South Korea Military (Google)'):
    check(name + ' is limited to 7 days', bool(re.search(r'when:7d', M.DEFENSE_RSS_FEEDS.get(name, ''))), True)

print('\n%s' % ('ALL PASS' if not FAILS else '%d FAILED: %s' % (len(FAILS), FAILS)))
sys.exit(1 if FAILS else 0)
