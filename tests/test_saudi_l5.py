"""Saudi Arabia: L5 needs an event that two or more outlets report as done (saudi_l5.py, act_watch.py).

Run: python3 tests/test_saudi_l5.py
"""
import contextlib
import io
import os
import sys
from datetime import datetime, timedelta, timezone

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
for _k in list(os.environ):
    if 'UPSTASH' in _k or 'API_KEY' in _k:
        os.environ.pop(_k)
import requests


def _offline(*a, **k):
    raise requests.ConnectionError('offline')


requests.get = requests.post = requests.request = requests.Session.request = _offline
import saudi_l5 as S

EVENTS = '''iran|Iranian missiles hit Saudi oil plant at Abqaiq
iran|Iran strikes Aramco facility in Ras Tanura, killing 6
iran|Iranian drones strike Saudi air base, damage hangars
iran|Iranian ballistic missile kills three in Riyadh
iran|Iran attacks Saudi Arabia, killing at least 12
iran|At least 9 killed in Iranian missile attack on Saudi Arabia
iran|IRGC missiles hit Jubail refinery, setting it ablaze
iran|Iran fires missiles at Saudi Arabia, damaging Dhahran airport
iran|Iranian missile barrage hits Prince Sultan Air Base in Saudi Arabia
exports|Saudi oil exports halted for second day after Houthi drone attack
exports|Aramco suspends crude exports after missile attack on Ras Tanura
exports|Saudi Arabia halts oil exports from Yanbu after drone strikes
exports|Attack cuts Saudi oil exports by half
exports|Saudi crude exports fall 60% after strikes on terminals
exports|Aramco says exports suspended after attack on terminals
exports|Houthi strikes knock out half of Saudi oil exports
town|Houthi forces seize Saudi town of Samtah
town|Houthis capture Najran
town|Houthi fighters take control of Saudi border town
town|Najran falls to Houthi forces
town|Saudi city of Jizan captured by Houthis
water|Attack on desalination plant leaves Riyadh without water
water|Houthi strike knocks out water supply to Jeddah
water|Millions without water in Riyadh after drone attack on plant
water|Missile strike on Jubail plant cuts water to Riyadh
toll|Houthi missile kills 60 in Riyadh
toll|At least 72 killed in drone attack on Saudi city of Jeddah
toll|Death toll from missile attack in Riyadh rises to 55
toll|Saudi Arabia: missile strike kills more than 50 in Dammam
any|Iran hits Saudi Arabia: missiles kill 9 in Dhahran
any|Iranian strike on Ras Tanura leaves refinery burning
any|Iranian missiles slam into Riyadh, dozens dead
any|Two killed as Iranian drones hit Saudi city of Dammam
any|Iran bombs Saudi Arabia's Abqaiq plant
any|Saudi Arabia stops all oil exports after attack on Ras Tanura; third day
any|Aramco halts exports for second day after Houthi strikes
any|Houthi troops occupy Saudi city of Najran
any|Riyadh loses water supply after missile strike on desalination plant
any|Houthi drone strike kills at least 80 at Saudi airport'''

# Plans, threats, denials, one side's claims, anniversaries, drills and other subjects.
NO_EVENT = '''Saudi forces down missile, drones as Houthis claim hits on energy sites
Coalition intercepts Houthi ballistic missile, four drones launched toward Saudi Arabia
Saudi Arabia and 5 Islamic states reject any attempts to undermine Sudan’s security
Debris from intercepted missile kills 2, hurts 24 in Riyadh
Iran-backed Houthis strike Saudi oil company Aramco's headquarters
Iran-backed Houthis hit Riyadh airport, killing 3
Iranian-made drones hit Saudi refinery
Saudi Arabia blames Iran for missile strike on Aramco plant
Saudi Arabia says Iranian missiles hit Abqaiq
US says Iran behind attack that hit Saudi oil plant
Iran denies striking Saudi oil plant
Iran denies its missiles hit Saudi Arabia
Iran threatens to strike Saudi oil plants
Iran warns it will hit Saudi Arabia if US uses bases
Iran could strike Saudi oil facilities, analysts say
Saudi Arabia intercepts Iranian missiles over Riyadh
Iran fires missiles at Saudi Arabia
Iranian missiles aimed at Saudi Arabia shot down, no damage
Iran strikes deal with Saudi Arabia
Iran strikes deal on Riyadh embassy
Iran's president hits Saudi crown prince's plan
Seven years after Iran hit Abqaiq, Aramco is stronger
How the 2019 Abqaiq attack cut Saudi output by half
Abqaiq attack anniversary: Saudi exports halved in 2019
Saudi oil exports fall 40% on weak demand
Saudi Arabia cuts oil exports by half under OPEC deal
Houthis threaten to halt Saudi oil exports
Houthis claim to have halted Saudi oil exports with strike
Houthi attack could halt Saudi oil exports
Fire at Aramco plant after drone attack, exports unaffected
Attack briefly halts Saudi oil exports
Saudi oil exports resume after attack
Saudi Arabia suspends oil shipments through Bab el-Mandeb after Houthi attack on tankers
Saudi Arabia denies exports halted after attack
Aramco says exports normal after drone attack
Houthis claim capture of Saudi town
Houthis say they seized Najran
Houthi forces seize Saudi border post in Jizan
Houthis capture Saudi soldiers in Najran
Houthis capture Yemeni town of Marib
Houthis seize village near Najran
Houthis attack Najran airport
Houthis vow to take Najran
Saudi forces retake town from Houthis
Saudi Arabia denies Houthis seized town
Riyadh without water after pipe burst
Houthis threaten to cut Riyadh's water
Attack on desalination plant could leave Riyadh without water
Saudi strike cuts water to Sanaa
Water back on in Jeddah after attack
Saudi-led strikes kill 60 in Yemen
Saudi air strike kills 70 in Saada
Saudi Arabia executes 81 men
Saudi forces kill 60 Houthis on border near Najran
Bus crash kills 50 in Saudi Arabia
Stampede kills 90 in Mecca
Houthi drone attack injures 60 in Riyadh
Houthi missile kills 12 in Riyadh
Houthis claim missile strike killed 60 soldiers in Najran
Attacks on Saudi Arabia have killed 60 since October
Saudi border guards killed hundreds of migrants, report says
Iranian attack on US base in Qatar damages hangar; Saudi Arabia condemns
Israel strikes Iran as Saudi Arabia condemns attack that killed 60
Iranian hackers hit Aramco
Iran beats Saudi Arabia, strikes late in Riyadh
Saudi Arabia hit by oil price drop after strikes on Iran kill hundreds
Iranian foreign minister lands in Riyadh after strikes
Iran and Saudi Arabia hold talks after missile strike kills 9 in Yemen
Iranian missiles hit US base in Bahrain, Saudi Arabia on alert
Iran strikes Israel, killing 12; Saudi Arabia closes airspace
Israel strikes Iran, killing 40; Saudi Arabia condemns
US strikes on Iran damage Saudi ties
Iranian drone shot down over Dhahran, debris wounds two
Iran-linked militia drones hit Saudi pipeline
Iraqi militias backed by Iran hit Saudi oil plant
Iranian tanker hit near Jeddah
Iran's Revolutionary Guards warn Riyadh after strikes kill commanders
Saudi exports to Yemen halted after attack on border post
Saudi non-oil exports fall 40% after attack
Aramco shares fall 40% after attack
Oil prices jump as Saudi exports face threat of attack
Houthis take Saudi hostages near Najran
Houthis control border heights near Najran
Houthis hold Najran under fire
Houthis take Najran drone war to next level
Saudi Arabia's water plants on alert after attack
Drone attack in Riyadh wounds 60, kills 2
Saudi Arabia mourns 60 killed in attack on mosque in Pakistan
Attack on convoy kills 50 Saudi-backed fighters in Yemen
50 days after attack, Riyadh rebuilds
Houthi attack on Jeddah kills 5, wounds 50
Missile attack kills three in Riyadh, 50 flights cancelled
Saudi Arabia says 60 drones shot down, attack kills one'''

for line in EVENTS.split('\n'):
    kind, head = line.split('|', 1)
    got = {r['id'] for r in S.RULES if r['says'](head)}
    assert got and (kind == 'any' or kind in got), (kind, got, head)
for head in NO_EVENT.split('\n'):
    got = {r['id']: r['says'](head) for r in S.RULES if r['says'](head)}
    assert not got, (got, head)
print('headlines: %d events, %d others' % (len(EVENTS.split('\n')), len(NO_EVENT.split('\n'))))

NOW = datetime(2026, 12, 28, 18, tzinfo=timezone.utc)


def story(title, outlet, hours=2, now=NOW):
    return {'title': title, 'source': outlet, 'url': 'https://%s/x' % outlet, 'published': (now - timedelta(hours=hours)).isoformat()}


class Store(dict):
    def put(self, k, v, ttl=None):
        self[k] = v
        return True


def read(stories, store, now=NOW):
    return S.read(stories, store.get, store.put, now)


IRAN = [story('Iranian missiles hit Saudi oil plant at Abqaiq, killing 6', 'reuters.com', 3), story('Iran strikes Aramco plant in Abqaiq, damaging facility', 'apnews.com')]
assert read(IRAN[:1], Store()) is None                                          # one outlet is not enough
store = Store()
got = read(IRAN, store)
assert got['id'] == 'iran' and got['on'] and len(got['outlets']) == 2, got
assert read([], store, NOW + timedelta(days=5))['id'] == 'iran' and read([], store, NOW + timedelta(days=8)) is None      # 7 days after the newest report
# Oil exports: they must stay stopped for more than a day.
day1 = [story('Saudi oil exports halted after Houthi drone attack', 'reuters.com', 3), story('Aramco suspends crude exports after missile attack on Ras Tanura', 'apnews.com')]
store = Store()
assert read(day1, store) is None and store[S.W.KEY % 'saudi_arabia']['acts'], store
next_day = NOW + timedelta(hours=30)
again = [story('Saudi oil exports halted after Houthi drone attack', 'bbc.com', 1, next_day), story('Aramco suspends crude exports after missile attack on Ras Tanura', 'afp.com', 2, next_day)]
assert read(again, store, next_day)['id'] == 'exports'
assert read([story('Saudi oil exports halted for second day after Houthi drone attack', 'reuters.com', 3), story('Saudi crude exports still suspended after attack on terminals', 'apnews.com')], Store())['id'] == 'exports'      # the headlines say it themselves

# ── The whole scan, offline: the tracker, the level rule and the regional summary ──
with contextlib.redirect_stdout(io.StringIO()):
    import level_gate
    import rhetoric_tracker_saudi_arabia as T
    import me_regional_bluf as B
OUTLETS = ['Reuters', 'AP', 'AFP', 'BBC']


def scan(heads, changed=False):
    """changed: talk has risen since last week, which is the second sign that L5 needs."""
    now = datetime.now(timezone.utc)
    rows = []
    for i, h in enumerate(heads):
        at = (now - timedelta(hours=2 + i)).isoformat()
        rows.append({'title': h, 'description': '', 'summary': '', 'content': '', 'url': 'https://example%d.com/%d' % (i, i), 'link': 'https://example%d.com/%d' % (i, i),
                     'source': OUTLETS[i % 4], 'source_name': OUTLETS[i % 4], 'feed_name': OUTLETS[i % 4], 'publishedAt': at, 'published': at, 'pubDate': at, 'pub_date': at,
                     'language': 'en', 'weight': 1.0, 'source_weight': 1.0, 'feed_type': 'rss'})
    store = Store()
    T.fetch_all_rss = lambda *a, **k: list(rows)
    T._redis_get, T._redis_set = (lambda k, *a, **kw: store.get(k)), (lambda k, v, *a, **kw: store.put(k, v))
    was, level_gate._changed_vs_week = level_gate._changed_vs_week, (lambda *a, **k: (True, 3)) if changed else level_gate._changed_vs_week
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return T.scan_saudi_rhetoric(force=True)
    finally:
        level_gate._changed_vs_week = was


def why(r):
    with contextlib.redirect_stdout(io.StringIO()):
        return B._level_reasons({'saudi_arabia': {'raw': r, 'levels': {'threat': r['theatre_level']}}})['saudi_arabia']


WEEK = ['Saudi forces down missile, drones as Houthis claim hits on energy sites', 'Coalition intercepts Houthi ballistic missile over Jazan']
r = scan(WEEK + [a['title'] for a in IRAN])
assert r['theatre_level'] == 4 and r['l5_event']['id'] == 'iran' and 'L4 until there is a second sign' in r['level_explainer']['sentence'], (r['theatre_level'], r['level_explainer'])
r = scan(WEEK + [a['title'] for a in IRAN], changed=True)
assert r['theatre_level'] == 5 and r['l5_gate']['any'], (r['theatre_level'], r['level_gate'])
assert 'Iran itself hit Saudi Arabia' in r['level_explainer']['sentence'] and 'The report: ' in r['level_explainer']['sentence']
assert r['top_signals'][0]['level'] == 5 and 'Iran itself hit' in why(r)['text'] and why(r)['level'] == 5, why(r)
for heads in (['Iran plans to strike Saudi Arabia, officials say', 'Iran could hit Abqaiq, analysts say'],
              ['Iran threatens to strike Saudi oil plants', 'Iranian commander vows to hit Aramco'],
              ['Iran denies it hit Saudi oil plant', 'Saudi Arabia denies attack on Abqaiq'],
              ['Houthis claim strike killed 60 in Riyadh', 'Houthis say they captured Najran'],
              ['Seven years after the attack on Abqaiq, what has changed?', 'Anniversary of the 2019 Abqaiq attack'],
              ['Iranian missiles hit Saudi oil plant at Abqaiq, killing 6']):
    r = scan(WEEK + heads, changed=True)
    assert r['theatre_level'] <= 4 and r['l5_event'] is None and not r['l5_gate']['any'], (heads, r['theatre_level'])
# The world map carries the level as it is.
import gpi_map
row = gpi_map.map_countries({'me': {'theatre_summary': {'saudi_arabia': {'level': 5, 'level_reason': why(scan(WEEK + [a['title'] for a in IRAN], changed=True))}}}}, lambda s: 'kinetic', lambda b: [], lambda s: False)
assert row['saudi_arabia']['level'] == 5, row
print('OK')
