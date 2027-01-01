"""Run: python tests/test_strait_reports.py   (no network, no Redis)

Jan 1 2027: mines laid in a strait or a ship hit there (strait_reports.py), the Houthis' own military card,
and outlet names that are not places. Headlines marked "made up" are test cases; the others are from the
press of December 2026 and January 2027.
"""
import os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import chokepoint_transits
import military_signal_interpreter as I
import military_tracker as M
import strait_reports as S
import tracker_voice as V

FAILS = []
NOW = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
PLACES = S.places_from(M.CHOKEPOINT_LOCATION_MAP)


DENIAL = 'Houthis deny laying mines in Red Sea'


def check(name, got, want=True):
    ok = got == want
    print('%s  %s%s' % ('PASS' if ok else 'FAIL', name, '' if ok else '  (got %r, want %r)' % (got, want)))
    if not ok:
        FAILS.append(name)


def art(title, days=0.5, url='https://example.com/a', source='Google News', now=None):
    when = (now or NOW) - timedelta(days=days)
    return {'title': title, 'description': title, 'content': '', 'url': url, 'publishedAt': when.isoformat(), 'source': {'name': source}}


def scan(articles, state=None, now=None):
    return S.update(S.collect(articles, M.CHOKEPOINT_LOCATION_MAP, S._dt, now or NOW), state, now or NOW)


def level(articles, strait='bab_el_mandeb', state=None, now=None):
    return (S.levels(scan(articles, state, now), now or NOW).get(strait) or {}).get('level')


# ---- what one headline reports ----
MUST = [
    ('mines_laid', 'bab_el_mandeb', 'Saudi-led coalition says Houthis have positioned naval mines in Red Sea - The National'),
    ('mines_laid', 'bab_el_mandeb', 'Yemen\u2019s Houthis mining Red Sea, Saudi-led coalition says - The New Arab'),
    ('mines_laid', 'bab_el_mandeb', "Saudi-led coalition says Yemen's Houthis have begun laying naval mines in southern Red Sea - The Jerusalem Post"),
    ('mines_laid', 'bab_el_mandeb', 'Houthis deploy mines at oil chokepoint in southern Red Sea, Saudi military says - CNBC'),
    ('mines_laid', 'bab_el_mandeb', 'Houthis Have Begun Mining Southern Red Sea Shipping Lanes, Coalition Says - The Defense Post'),
    ('mines_laid', 'bab_el_mandeb', 'Saudi-led coalition accuses Houthis of deploying mines in Red Sea - Middle East Eye'),
    ('mines_laid', 'bab_el_mandeb', 'Saudi-led coalition says Houthis laid naval mines in southern Red Sea, clears 26 - Social News XYZ'),
    ('mines_laid', 'bab_el_mandeb', 'Coalition Accuses Houthis Of Planting Mines In Red Sea - Eurasia Review'),
    ('mines_laid', 'hormuz', 'Iran lays mines in Strait of Hormuz, US officials say'),                       # made up
    ('mines_laid', 'black_sea', 'Russia lays naval mines in Black Sea near Odesa, Ukraine says'),             # made up
    ('mines_laid', 'bab_el_mandeb', 'Houthis say they laid mines in the Red Sea'),                            # made up
    ('mines_laid', 'bab_el_mandeb', 'UKMTO warns of naval mines in southern Red Sea'),                        # made up
    ('ship_hit', 'bab_el_mandeb', 'Projectile Hits Tanker Moored at Saudi Red Sea Refinery, UKMTO Says - The Defense Post'),
    ('ship_hit', 'bab_el_mandeb', 'Tanker hit at Jizan as Houthis renew threat to Saudi Red Sea ports - Lloyd\'s List'),
    ('ship_hit', 'bab_el_mandeb', 'Two tankers hit by mines in Bab el-Mandeb, US Navy says'),                 # made up
    ('ship_hit', 'hormuz', 'Mine hits tanker in Strait of Hormuz, US Navy says'),                             # made up
    ('ship_hit', 'black_sea', 'Turkish cargo ship struck by drone in Black Sea'),                             # made up
    ('ship_hit', 'black_sea', 'Romania accuses Russia over Black Sea drone attacks on three merchant ships - Al Jazeera'),
    ('ship_hit', 'black_sea', 'Drones strike three merchant ships in Black Sea, tanker captain missing - SANA'),
    ('ship_hit', 'hormuz', 'Iran\u2019s Navy Says Four Tankers Hit Mines in Hormuz Overnight, Guards Claim Two More - The Defense Post'),
    ('ship_hit', 'hormuz', 'UKMTO: Tanker struck by unknown projectile in Strait of Hormuz - Report.az'),
    ('denied', 'bab_el_mandeb', 'Houthis deny laying mines in Red Sea'),                                      # made up
    ('taken_back', 'bab_el_mandeb', 'US Navy finds no mines in Red Sea after search'),                        # made up
    ('all_clear', 'bab_el_mandeb', 'Coalition says all mines cleared from Red Sea shipping lanes'),           # made up
    ('all_clear', 'bab_el_mandeb', 'Coalition removes last Houthi mines from Red Sea'),           # made up
]
MUST_NOT = [
    'Coalition says it removed 26 Houthi mines from Red Sea shipping routes - IJR News',
    'Saudi-Led Coalition Clears 26 Suspected Houthi Naval Mines From Red Sea Shipping Routes - The Media Line',
    'Coalition Announces Removal of 26 Naval Mines Laid by Houthis in the Southern Red Sea - Yemen Monitor',
    'Red Sea Alert: 26 Houthi naval mines removed - News of Bahrain',
    'Arab coalition destroys 157 Houthi-planted naval mines in Red Sea - Gulf News',
    'Houthis Claim Strikes on Saudi Energy Sites, Call for Red Sea Port Evacuations - The Defense Post',
    'Yemen\u2019s Houthis claim attacks on Saudi energy sites, warn Red Sea ports - Al Jazeera',
    "Death toll rises to 35 after Saudi airstrikes on Yemen's Red Sea port city: Houthis - Social News XYZ",
    # made up from here
    'Houthis threaten to lay mines in Red Sea', 'Houthis could mine the Red Sea, analysts warn',
    'Saudi miner expands gold mines along Red Sea coast', 'Company begins mining Red Sea metals',
    'Lithium mines and the South China Sea trade', 'Coal mines reopen as Black Sea trade resumes',
    'Iran practises laying mines in Strait of Hormuz drill', 'China holds drill to deploy mines in Taiwan Strait',
    'Drifting mine found in Black Sea off Romania', 'Romania and Turkey clear sea mines in Black Sea',
    'Landmines kill three near Hodeidah', 'Coalition foils Houthi attempt to lay mines in Red Sea',
    'Coalition vows to clear all mines from Red Sea', 'Cargo ship hits reef in Red Sea', 'Ships hit by delays at Panama Canal',
    'Ship narrowly avoids mine in Strait of Hormuz', 'Shippers hit by higher costs as they avoid Red Sea',
    'US strikes drug vessel in Caribbean Sea, killing three', 'Migrant boat sinks in Red Sea, killing 20',
    'Putin\u2019s Black Sea Drone Campaign Poses a Question NATO Can\u2019t Duck: Act or Kowtow? - RedState',
    'Red Sea tourism hit by war fears, hotels say',
]
for kind, strait, t in MUST:
    h = S._headline({'title': t})
    check('%s: %s' % (kind, t), ((S.read_title(h) or {}).get('kind'), S.strait_of(h, PLACES)), (kind, strait))
for t in MUST_NOT:
    check('nothing: ' + t, S.read_title(S._headline({'title': t})), None)

# ---- the level ----
REAL = [art(t) for k, _, t in MUST[:8]]
check('two outlets with the claim: Contested', level(REAL[:2]), 'contested')
check('one outlet: no change', level(REAL[:1]), None)
check('one paper by two routes is one outlet', level([art('Houthis lay mines in Red Sea - The Jerusalem Post'), art('Houthis lay mines in Red Sea', url='https://www.jpost.com/x', source='Jerusalem Post')]), None)
check('two outlets more than 72 hours apart: no change', level([dict(REAL[0], publishedAt=(NOW - timedelta(days=5)).isoformat()), REAL[1]]), None)
check('social posts do not count', level([art('Houthis lay mines in Red Sea', source='Telegram @a'), art('Houthis lay mines in Red Sea', source='r/worldnews')]), None)
check('no date: no change', level([dict(a, publishedAt='') for a in REAL]), None)
check('sweeping alone: no change', level([art(t) for t in MUST_NOT[:5]]), None)
check('a tanker hit at Jizan, two outlets', level([art(MUST[12][2]), art(MUST[13][2])]), 'contested')
check('no claim ever reads Disrupted', {c['level'] for c in S.levels(scan(REAL * 5), NOW).values()}, {'contested'})

# ---- the words ----
said = S.levels(scan(REAL), NOW)['bab_el_mandeb']['text']
check('the text names who says it', said, 'The Saudi-led coalition says the Houthis laid naval mines in the southern Red Sea. No second side has confirmed it.')
both = S.levels(scan(REAL + [art('US Navy confirms Houthis laid mines in Red Sea - Reuters')]), NOW)['bab_el_mandeb']['text']      # made up
check('a second side is named', 'The US military reports the same.' in both and 'No second side' not in both)
check('a denial is shown and does not end it', (level(REAL + [art(DENIAL + ' - Reuters')]),
      'The Houthis deny it.' in S.levels(scan(REAL + [art(DENIAL + ' - Reuters')]), NOW)['bab_el_mandeb']['text']), ('contested', True))

# ---- the way back to Open ----
st = scan(REAL)
for days, want in ((0, 'contested'), (6, 'contested'), (8, 'monitored'), (13, 'monitored'), (15, None)):
    later = NOW + timedelta(days=days)
    check('%d days later with no new report: %s' % (days, want or 'open'), level([], state=st, now=later), want)
check('the old words say the date', 'There is no new report since Jan 1.' in S.levels(S.update({}, st, NOW + timedelta(days=9)), NOW + timedelta(days=9))['bab_el_mandeb']['text'])
later = NOW + timedelta(days=2)
clear = [art('Coalition says all mines cleared from Red Sea shipping lanes - Reuters', 0.5, now=later), art('Red Sea now free of mines, UKMTO says - AP', 0.4, now=later)]      # made up
old = [art(t, 2.5, now=later) for _, _, t in MUST[:8]]
done = scan(old + clear, st, later)
check('all clear on two outlets: back at once', S.levels(done, later), {})
check('all clear on one outlet: stays', level(old + clear[:1], state=st, now=later), 'contested')
check('the old headlines do not light it again', level(old, state=done, now=later + timedelta(days=1)), None)
again = later + timedelta(days=3)
check('new mines after the all clear light it again', level([art(t, 0.3, now=again) for _, _, t in MUST[:3]], state=done, now=again), 'contested')
check('a withdrawn claim on two outlets ends it', level(old + [art('US Navy finds no mines in Red Sea after search - Reuters', 0.5, now=later),
      art('No mines found in southern Red Sea, navy says - AP', 0.4, now=later)], state=st, now=later), None)      # made up
saved = []
S.read(REAL, M.CHOKEPOINT_LOCATION_MAP, load=lambda: ({}, False), save=saved.append, now=NOW)
check('a store that cannot be read is not written over', saved, [])
check('without a store the week of news still counts', S.read(REAL, M.CHOKEPOINT_LOCATION_MAP, now=NOW)['bab_el_mandeb']['level'], 'contested')

# ---- the pages that read it ----
claims = S.levels(st, NOW)


def posture(lvl='open', **extra):
    return {'bab_el_mandeb': dict({'alert_level': lvl, 'signal_count': 1, 'score': 1.2, 'top_signals': []}, **extra)}


p = S.apply_levels(posture(), claims, M.CHOKEPOINT_THRESHOLDS)['bab_el_mandeb']
check('Open to Contested', (p['alert_level'], p['alert_label']), ('contested', 'Contested'))
check('it never lowers a level', S.apply_levels(posture('disrupted'), claims, M.CHOKEPOINT_THRESHOLDS)['bab_el_mandeb']['alert_level'], 'disrupted')
real_transits = chokepoint_transits.get_transits
chokepoint_transits.get_transits = lambda: {'chokepoints': {'bab_el_mandeb': {'floor_level': 'disrupted', 'plain': 'Few ships pass.'}}}
both = M._apply_transit_floors(S.apply_levels(posture(), claims, M.CHOKEPOINT_THRESHOLDS))['bab_el_mandeb']
chokepoint_transits.get_transits = lambda: {'chokepoints': {'bab_el_mandeb': {'floor_level': 'monitored', 'plain': 'Fewer ships pass.'}}}
claim_wins = M._apply_transit_floors(S.apply_levels(posture(), claims, M.CHOKEPOINT_THRESHOLDS))['bab_el_mandeb']
chokepoint_transits.get_transits = real_transits
check('stopped ships still set Disrupted', (both['alert_level'], both['level_basis'], both['reporting_level']), ('disrupted', 'ship_counts', 'contested'))
check('a claim above the ship counts stands', (claim_wins['alert_level'], claim_wins['level_basis']), ('contested', 'reporting'))
prose = I.build_chokepoint_prose({'chokepoint_postures': {'bab_el_mandeb': claim_wins}})['bab_el_mandeb']['prose']
check('the tile opens with who says it', prose.startswith(said) and prose.endswith('Ship counts: Fewer ships pass.'))
facts, _ = V.pack_military({'chokepoint_postures': {'bab_el_mandeb': claim_wins}, 'theatre_groupings': {}})
it = [i for i in facts['items_to_explain'] if i['kind'] == 'chokepoint'][0]
check('the page text names who says it', said in V.item_sentence(it))

# ---- the Houthis' own card ----


def actors(title, **kw):
    return {s['actor'] for s in M.analyze_article_military(art(title, **kw))['signals']}


for t in ['Saudi-led coalition intercepts Houthi ballistic missile targeting Riyadh region', 'Houthis deploy mines at oil chokepoint in southern Red Sea, Saudi military says',
          'Yemen\u2019s Houthis mining Red Sea, Saudi-led coalition says', 'Houthis say they attacked four sites across Saudi Arabia', 'Air strikes intensify on Sanaa as Saudi Arabia, Houthis trade harsher blows']:
    check('on the Houthi card: ' + t, 'houthis' in actors(t))
for t in ['Houthis and Saudi Arabia agree prisoner swap', 'Houthis detain UN staff in Sanaa', 'Iran lays mines in Strait of Hormuz, US officials say',      # made up
          'Houthis seize Galaxy Leader as missile attack goes on', 'Houthi missile attack on Aramco in 2019: a look back', 'Yemen wins Gulf Cup match']:
    check('stays off: ' + t, 'houthis' in actors(t), False)
sig = {'actor': 'houthis', 'weight': 50.0, 'hotspot_location': 'red sea', 'article_title': 'x'}
check('its reports do not add to a strait score', M._extract_chokepoint_signals([sig]), {})
check('one military theatre', sum('houthis' in t['actors'] for t in M.REGIONAL_THEATRES.values()), 1)
feed = {'source': {'name': 'Houthi Military (Google)'}}
check('its feed scores its own card only', (M._own_feed_only(feed), M._own_feed_only(dict(feed, also_seen_in=['Al Jazeera English'])), M._own_feed_only({'source': {'name': 'CENTCOM'}})), ({'houthis'}, None, None))
check('both feeds are read', set(M.OWN_FEED_ACTORS) <= set(M.DEFENSE_RSS_FEEDS))

# ---- an outlet is not a place ----
G = 'https://news.google.com/rss/articles/x'


def weight(title, url='https://example.com/a', body=None):
    a = dict(art(title, url=url), description=body or title)
    return M.analyze_article_military(a)['location_multiplier']


check('The Jerusalem Post', weight('Israel holds talks on troops - The Jerusalem Post', G), 1.0)
check('the outlet inside the text', weight('Israel holds talks on troops', body='Israel holds talks on troops, The Jerusalem Post reports'), 1.0)
check('the city still counts', weight('Gunman shot in Jerusalem, police say - The Jerusalem Post', G), 2.0)
check('the city at the end of a headline still counts', weight('Two hurt in attack - Jerusalem'), 2.0)
check('Riyadh in a headline still counts', weight('Houthi missile fired at Riyadh - The Defense Post', G), 2.0)
check('an outlet we did not list, on Google News', weight('Navy sends ships north - Arctic Observer Weekly', G), 1.0)      # made up
check('Arctic Today', weight('Denmark buys jets - Arctic Today', G), 1.0)
for name in ('Times of Israel', 'Kyiv Independent', 'Tehran Times', 'Moscow Times', 'Jordan Times', 'Baghdad Post', 'Jerusalem Post'):
    check('no extra weight from: ' + name, weight('Army chief visits base - ' + name, G), 1.0)

print('%d failed' % len(FAILS))
sys.exit(1 if FAILS else 0)
