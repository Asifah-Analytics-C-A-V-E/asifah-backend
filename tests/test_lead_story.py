"""Which headline the level line quotes (lead_story.py), on the story lists that 11 pages showed on Dec 27 2026.
Run: python tests/test_lead_story.py   (no network, no Redis)"""
import copy
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_TOKEN'):
    os.environ.pop(k, None)
import lead_story as L  # noqa: E402
import level_gate as G  # noqa: E402

NOW = datetime.now(timezone.utc)
fails = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  -> %s' % (got,)))
    if not ok:
        fails.append(name)


def s(title, outlet='Reuters', url='https://news.google.com/rss/articles/x', **k):
    return dict({'title': title, 'source': outlet, 'url': url}, **k)


def actors(*rows):
    return {'actors': {'a%d' % i: {'level': lv, 'top_articles': list(st)} for i, (lv, st) in enumerate(rows)}}


def says(result, level):
    return (G._best_headline(result, level) or ('', ''))[0]


# 0. a fact-check of a video is not the news (Sudan, December 28)
CHECK = s('حقيقة فيديو "زيارة البرهان جبهات القتال بشرق السودان بعد هجمات "الدعم السريع"" - CNN Arabic', 'CNN Arabic')
NEWS = s('Three dead as Sudan army says RSF attacked from Ethiopia - Africanews', 'Africanews')
check('a fact-check gives way to the news', says(actors((4, [CHECK, NEWS])), 4).startswith('Three dead'), says(actors((4, [CHECK, NEWS])), 4))
check('a fact-check alone is a last resort', L.fit(CHECK) == 1, L.fit(CHECK))
for t in ('Fact check: old video does not show attack on Port Sudan', 'Es falso que Rodrigo Paz dijo eso', 'Fake video of missile strike spreads online'):
    check('fact-check: ' + t[:30], L.fit(s(t)) == 1, L.fit(s(t)))
for t in ('Three dead as Sudan army says RSF attacked from Ethiopia', 'هجوم على حدود السودان الشرقية', 'Russia accuses Kyiv of false flag attack', 'Video shows drone strike on Kyiv market'):
    check('still news: ' + t[:30], L.fit(s(t)) == 2, L.fit(s(t)))

# 1. the 11 pages
WANT = {'egypt': 'إثيوبيا للسودان', 'armenia': 'The Mayor Effect', 'kazakhstan': 'Токаев поручил', 'russia': 'Zelenskyy Announces',
        'sudan': 'Sudan Military Says RSF', 'moldova': 'МИД России', 'dprk': 'North Korea’s powerful KN-30', 'bulgaria': 'Прокуратурата във Варна',
        'philippines': 'China Coast Guard', 'mexico': 'Sheinbaum investigará', 'bolivia': 'Caneb: Bloqueos'}
with open(os.path.join(HERE, 'lead_story_lists.json'), encoding='utf-8') as f:
    PAGES = json.load(f)
for slug, page in PAGES.items():
    r = {'actors': {}, 'fronts': {}}
    for i, (box, lv, stories) in enumerate(page['threads']):
        r[box]['t%d' % i] = {'level': lv, 'top_articles': [s(t, o, u or 'https://news.google.com/rss/articles/x') for t, o, u in stories]}
    got = says(r, page['level'])
    check('%s L%d no longer quotes "%s"' % (slug, page['level'], page['quoted'][:40]), got.startswith(WANT[slug]) and not got.startswith(page['quoted'][:25]), got)

# 2. never quoted
for name, it in (('Facebook in the title', s('Ethiopia rejects links to RSF attack - Facebook')), ('Telegram link', s('Drone strike on the port', 'x', 'https://t.me/a/1')),
                 ('Telegram source', s('Drone strike on the port', 'Telegram @a', '')), ('hashtags', s('Red line for the Emirates #economy #egypt')),
                 ('a date', s('Friday, 25 December 2026', 'OC Media', 'https://oc-media.org/friday-25-december-2026/')), ('a quiz', s('The News Quiz of the Week: December 26th')),
                 ('an anniversary', s('Kazakhstan, US Mark 35 Years of Diplomatic Ties')), ('a birthday', s('Радев поздравил Алиева')),
                 ('a label', {'title': 'Russian Drones Over Moldova', 'id': 'x'}), ('nothing', {}), ('not a story', 7)):
    check('never: ' + name, L.fit(it) == 0, L.fit(it))
for t in ('Funeral held for Hezbollah commander killed in Israeli strike', 'Gunmen attack anniversary parade, 12 killed', '中国海警在黄岩岛附近海域驱离菲律宾船只', "Russia's “Armenia Problem”"):
    check('still news: ' + t[:40], L.fit(s(t)) == 2, L.fit(s(t)))
check('only social posts: quote nothing', G._best_headline(actors((3, [s('Drone attack - Facebook')])), 3) is None)
r = G.explain('x', 3, headline=None)
check('and the line says so', "It's at L3 because of the reporting in this scan." in r['sentence'], r['sentence'])
check('L0 has no strongest reporting', 'nothing in the current reporting rises above normal' in G.explain('peru', 0, headline=('Dengue vaccines', 'rpp'))['sentence'])

# 3. the choice
old, new = (NOW - timedelta(days=20)).isoformat(), (NOW - timedelta(days=1)).isoformat()
check('a named story stays first', says(dict(actors((4, [s('Army attacks town')])), top_headlines=[s('Israel struck Tyre')]), 4) == 'Israel struck Tyre')
label = {'title': 'Russian Drones Over Moldova', 'id': 'air'}
line = {'triggered': [{'id': 'air', 'status': 'BREACHED', 'evidence': [{'title': 'Drone wreckage found in Moldova', 'outlet': 'tvp world', 'url': 'https://x.pl/1'}]}]}
check('a crossed red line quotes its report', says({'top_signals': [label], 'red_lines': line}, 3) == 'Drone wreckage found in Moldova')
line['triggered'][0]['status'] = 'WATCHING'
check('a line that is not crossed does not', says({'top_signals': [label], 'red_lines': line}, 3) == '')
check('the tracker rating leads', says(actors((4, [s('Army attacks town A', escalation_level=2), s('Army attacks town B', escalation_level=5)])), 4) == 'Army attacks town B')
check('an old story gives way', says(actors((3, [s('Rebels attack old town', published=old), s('Rebels attack new town', published=new)])), 3) == 'Rebels attack new town')
check('an opinion piece gives way', says(actors((3, [s('Why the army attacks'), s('Army threatens Kenya')])), 3) == 'Army threatens Kenya')
check('and is used when nothing else is there', says(actors((3, [s('Why the army attacks')])), 3) == 'Why the army attacks')
check('L4: an act before a threat', says(actors((4, [s('Accuses Kenya of a plot')]), (4, [s('Rebels attack army base')])), 4) == 'Rebels attack army base')
check('L2: a quieter thread does not take over', says(actors((2, [s('Budget talks go on in parliament')]), (1, [s('Rebels attack army base')])), 2) == 'Budget talks go on in parliament')
check('L1: the first news story stays', says(actors((1, [s('Budget talks go on in parliament'), s('Rebels attack army base')])), 1) == 'Budget talks go on in parliament')
check('an accident is not an act', says(actors((2, [s('Flood tragedy leaves 25 dead in Peru'), s('Miners start road blockade')])), 2) == 'Miners start road blockade')
check('a feed label is not an outlet', G._headline_of(s("Airstrikes for second time - FDD's Long War Journal", 'GoogleNews-EN'))[1] == "FDD's Long War Journal")

# 4. no level moves: the same results, with the old choice and the new one
random.seed(4)
pool = [[t, o, u] for p in PAGES.values() for _, _, st in p['threads'] for t, o, u in st]
moved = 0
for _ in range(400):
    r = actors(*[(random.randint(0, 5), [s(*random.choice(pool)) for _ in range(random.randint(0, 5))]) for _ in range(random.randint(1, 6))])
    r['theatre_level'] = random.randint(0, 5)
    keep, a, b = L.pick, copy.deepcopy(r), copy.deepcopy(r)
    a = G.apply(a, 'testland')
    L.pick = lambda *x, **y: 1 / 0
    sys.stdout, out = open(os.devnull, 'w'), sys.stdout
    b = G.apply(b, 'testland')
    sys.stdout, L.pick = out, keep
    for x in (a, b):
        x.pop('level_explainer'), x['level_gate'].pop('checked_at'), x['level_gate'].pop('shadow', None)
        x.get('scan_health') and x['scan_health'].pop('checked_at', None)
    moved += a != b
check('400 results: the level and all other fields are the same', moved == 0, moved)
check('an error falls back to the old rule', L.pick is keep)

print('\n%d failed' % len(fails))
sys.exit(1 if fails else 0)
