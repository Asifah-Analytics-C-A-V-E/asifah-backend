"""Run: python tests/test_redated.py   (no network, no Redis)

Dec 26 2026: old stories that Google News re-dated set a Turkish-offensive red line in
Syria and a "new active front" on the GPI. These checks keep them out.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
from datetime import datetime, timezone, timedelta
from redated import is_redated, drop_redated, why_redated
from recency_gate import filter_recent
try:
    import syria_signal_interpreter as SI      # Middle East backend only
except ImportError:
    SI = None

NOW = datetime.now(timezone.utc)
TODAY = NOW.isoformat()
FAILS = []


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name, got, want))
    if not ok:
        FAILS.append(name)


def item(title, source='Turkey+Syria+military+operation+2026', published=TODAY):
    return {'title': title, 'source': source, 'published': published,
            'url': 'https://news.google.com/rss/articles/x'}


# The Dec 26 live items (all dated Dec 24-25 2026 by Google News).
LIVE = [
    item('Afrin operation sees another area cleared of PYD/PKK - Yeni Safak English'),
    item('24 Daesh terrorists killed in Syria operation: Turkish military - Yeni Safak English'),
    item('Erdo\u011fan: Turkish army has advanced 300 square kilometers in Afrin op - Yeni Safak English'),
    item('Military operations against Daesh in eastern Afghanistan to intensify: US general - Yeni Safak English'),
    item("US says ex-Daesh leader killed in Syria's Daraa in October - Yeni Safak English"),
]

# ── 1. Which items are left out ──
for a in LIVE:
    check('re-dated: ' + a['title'][:60], is_redated(a), True)

KEEP = [
    'Erdogan offers an olive branch to Syrian Kurds - Reuters',
    "Turkish drone strikes in the Peace Spring area of northeast Syria - Al-Monitor",
    'Turkish Forces \u2018Neutralize\u2019 12 YPG Members in Northwestern Syria - The Media Line',
    'Iraq suspends all Beirut flights - Rudaw',            # a known re-dated story, but nothing marks it
    'Suriye\u2019de son durum - Yeni \u015eafak',                # the Turkish edition is not touched
    'Turkey launches ground operation against SDF in northeast Syria - Reuters',
    # Real new news names places and battles: these must never be left out.
    'Battle for Kobani rages as Turkish-backed forces close in - Reuters',
    'Fall of Raqqa to government forces - AP',
    'Turkey launches Afrin offensive - BBC',
    'SDF says fall of Kobani would be a massacre - Rudaw',
    'Turkish forces resume Afrin operation - Al-Monitor',
    'Erdogan extends olive branch to Kurds - Reuters',
]
for t in KEEP:
    check('kept: ' + t[:60], is_redated(item(t)), False)

check('past campaign named in another outlet',
      why_redated(item('Euphrates Shield fighters regroup near al-Bab - Hawar News')).startswith('names a past campaign'), True)
check('Operation Olive Branch named', is_redated(item('Operation Olive Branch: Turkish army clears villages - TRT')), True)
check('Arabic operation name', is_redated(item('عملية غصن الزيتون تسيطر على قرى جديدة - الجزيرة')), True)
check('Turkish operation name', is_redated(item('Fırat Kalkanı bölgesinde yeni üs - Hürriyet')), True)
check('outlet named in the source field only',
      is_redated({'title': 'Turkish army hits PKK targets', 'source': {'name': 'Yeni Safak English'}}), True)

kept, n = drop_redated(LIVE + [item('Syria news today - Reuters')])
check('drop_redated count', n, 5)
check('drop_redated keeps the rest', [a['title'] for a in kept], ['Syria news today - Reuters'])

# ── 2. The shared date rule drops them though their date is new ──
kept, stats = filter_recent(LIVE + [item('Syria news today - Reuters')], 7)
check('filter_recent drops re-dated items', len(kept), 1)
check('filter_recent counts them', stats.get('dropped_redated'), 5)
old = item('Old story - Reuters', published=(NOW - timedelta(days=40)).isoformat())
kept, stats = filter_recent([old], 7)
check('filter_recent still drops an old date', (len(kept), stats['dropped_stale']), (0, 1))


# ── 3. The Turkish-offensive red line (Middle East backend only) ──
def syria_checks():
    def scan(turkey_articles, sna_articles=(), turkey_level=1, sdf_level=0):
        return {'actors': {
            'turkey': {'escalation_level': turkey_level, 'top_articles': list(turkey_articles)},
            'sna': {'escalation_level': 0, 'top_articles': list(sna_articles)},
            'sdf': {'escalation_level': sdf_level, 'top_articles': []},
        }}


    def offensive(data):
        for r in SI._score_red_lines(data):
            if r['id'] == 'turkish_major_offensive':
                return r['status']
        return None


    check('Dec 26 live items: no offensive', offensive(scan(LIVE[1:4], LIVE[:1])), None)
    check('"operation" alone is no offensive',
          offensive(scan([item('Turkish police operation detains 20 ISIS suspects - Daily Sabah'),
                          item('Military operations against Daesh to intensify - AP')])), None)
    check('old campaign name is no offensive',
          offensive(scan([item('Peace Spring area sees new market open - Anadolu Agency')])), None)
    ONE = item('Turkey launches ground operation against SDF in northeast Syria - Reuters')
    TWO = item('Turkish offensive on Kobani begins, SDF says - Al-Monitor')
    check('one outlet: approaching', offensive(scan([ONE])), 'APPROACHING')
    check('two outlets: breached', offensive(scan([ONE], [TWO])), 'BREACHED')
    check('same outlet twice: approaching',
          offensive(scan([ONE, item('Turkish ground offensive widens - Reuters')])), 'APPROACHING')
    check('re-dated items never count toward two outlets',
          offensive(scan([ONE, item('Turkish military operation clears Afrin villages - Yeni Safak English')])),
          'APPROACHING')
    check('contact-line tension alone: approaching', offensive(scan([], turkey_level=3, sdf_level=2)), 'APPROACHING')

    # The top signal and the scenario follow the red line.
    res = SI.interpret_signals(dict(scan(LIVE[1:4], LIVE[:1]), theatre_level=1))
    check('no breached red line on the live items', res['red_lines']['breached_count'], 0)
    check('scenario is not CRITICAL', 'CRITICAL' in res['so_what'].get('scenario', ''), False)
    sig = SI.build_top_signals({'theatre_level': 1, 'actors': scan(LIVE[1:4], LIVE[:1])['actors'],
                                'interpretation': res})
    check('no red_line_breached top signal', any(s.get('category') == 'red_line_breached' for s in sig), False)


# ── Manila Standard copies on Google News (Dec 28 2026) ──
# Google News put Dec 28 2026 dates on Manila Standard stories from July 2024 to December 2026.
MS_GN = {'title': "China Coast Guard fires water cannon, 'sideswipes' Philippine vessel - Manila Standard",
         'source': {'name': 'Manila Standard'}, 'published': TODAY, 'url': 'https://news.google.com/rss/articles/CBMi1'}
check('Manila Standard through Google News is left out', is_redated(MS_GN), True)
check('Manila Standard from its own site is kept',
      is_redated(dict(MS_GN, url='https://manilastandard.net/news/314827092/china-coast-guard-ship-fires-water-cannon.html')), False)
check('another outlet that names Manila Standard in its headline is kept',
      is_redated({'title': 'Manila Standard reports a water cannon attack - Inquirer.net', 'source': {'name': 'Inquirer.net'},
                  'published': TODAY, 'url': 'https://news.google.com/rss/articles/CBMi2'}), False)
check('a Philippine outlet on Google News is kept',
      is_redated({'title': 'China Coast Guard fires water cannon at BRP Teresa Magbanua - GMA News', 'source': {'name': 'GMA News'},
                  'published': TODAY, 'url': 'https://news.google.com/rss/articles/CBMi3'}), False)


if SI is not None:
    syria_checks()

print()
print('ALL PASS' if not FAILS else '%d FAILED: %s' % (len(FAILS), ', '.join(FAILS)))
sys.exit(1 if FAILS else 0)
