# The Iran strike watch: what it reads, who speaks, one story once, and today's pool before and after.
# Run: python3 -I tests/test_iran_strike_signs.py
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
from datetime import datetime, timedelta, timezone
import iran_strike_signs as X
import iran_strike_window_detector as D

NOW = datetime(2026, 12, 31, 15, 45, tzinfo=timezone.utc)
bad = []


def check(what, got, want):
    if got != want:
        bad.append(what)
        print('FAIL', what, '| got', got, '| want', want)


def art(title, source='', hours=3, url=None, social=False):
    if social:
        return {'title': title, 'source': 'Telegram @' + source, 'url': url or 'https://t.me/%s/%d' % (source, abs(hash(title)) % 99999), 'published': (NOW - timedelta(hours=hours)).isoformat()}
    return {'title': title + ' - ' + source, 'source': 'Iran+US+war+when:7d', 'url': url or 'https://news.google.com/rss/articles/%d' % abs(hash(title + source)),
            'published': (NOW - timedelta(hours=hours)).isoformat()}


# Published headlines and posts are marked *.
CLEARING = """\
*🇺🇸❌🇮🇷- USAF Stratotankers appear to be conducting potential evacuation flights out of Al Udeid AB.
*- A New USAF Stratotanker is airborne and is departing Al Udeid AB for Chania, Greece.
*Tankers Vacate Al Udeid Air Base As U.S. Citizens Are Urged To Leave Israel Immediately
*Six refueling tankers depart US base in Qatar as Washington shifts regional assets
*US Evacuates Al Udeid as Trump Weighs Action Against Iran
Four KC-135 tankers leave Al Udeid, heading west
Pentagon moves aircraft out of Al Dhafra as Iran tension grows
US withdraws some personnel from Al Udeid air base, Reuters reports
*الولايات المتحدة تسحب طائرات التزود بالوقود من قاعدة العديد الجوية""".splitlines()
NOT_CLEARING = """\
*- 6 USAF Stratotankers are airborne above the region. 5 from Al Udeid and 1 from Ben Gurion, Tel Aviv.
*USAF Sikorsky HH-60W Jolly Green II Helicopter is repositioning from Doha International Airport, to Al Udeid AB.
*Iran's Revolutionary Guard Navy says 2 tankers caught fire in Strait of Hormuz
Oil tankers leave Qatar base port after storm
US tankers return to Al Udeid after routine rotation
No evacuation of Al Udeid, CENTCOM says as aircraft stay
Is the US moving planes out of Al Udeid?
Iran missile strikes Al Udeid air base in Qatar
How the US emptied Al Udeid of aircraft in June 2025""".splitlines()
SHELTERS = """\
*Israeli municipalities keep bomb shelters open over Iran attack fears
*Israeli Cities Prepare as Some Shelters Open
*Ramat Gan, Herzliya Open Shelters as Iran Tensions Rise
*2 Israeli cities open public shelters amid reports of possible renewed US strikes on Iran
*Central Israeli Cities Open Public Bomb Shelters for Weekend Readiness Drill Amid Iran Tensions""".splitlines()
NOT_SHELTERS = """\
Tel Aviv opens shelters for homeless as storm hits
Israel closes public shelters as calm returns
Ukraine opens shelters in Kyiv after attack""".splitlines()
IRAN_SPEAKS = """\
*Iran’s Foreign Minister Abbas Araghchi: Our Powerful Armed Forces are locked and loaded.
*Iran says it is ‘locked and loaded’ after reports Trump is planning large-scale attack
*Iran warns it is 'locked and loaded', as Trump reportedly weighs major US strikes""".splitlines()
US_SPEAKS = ["Trump says US forces are 'locked and loaded' for Iran", "Pentagon briefs strike options on Iran to Trump"]

fold = X.S.fold
for h in CLEARING:
    check('clearing: ' + h, X.is_clearing(fold(h.lstrip('*'))), True)
for h in NOT_CLEARING:
    check('not clearing: ' + h, X.is_clearing(fold(h.lstrip('*'))), False)
for h in SHELTERS:
    check('shelters: ' + h, X.is_shelters(fold(h.lstrip('*'))), True)
for h in NOT_SHELTERS:
    check('not shelters: ' + h, X.is_shelters(fold(h.lstrip('*'))), False)
for h in IRAN_SPEAKS:
    check('Iran speaks: ' + h, X.iran_speaks(h.lstrip('*')), True)
for h in US_SPEAKS:
    check('US speaks: ' + h, X.iran_speaks(h), False)

# The posts of Dec 31, as the live scan had them at 15:37Z, and the news of that day.
EVAC = '🇺🇸❌🇮🇷 - USAF Stratotankers appear to be conducting potential evacuation flights out of Al Udeid AB. The last time we saw these Stratotanker flights occur on a large scale, was before the U.S. launched large scale strikes on Iran.'
ARAG = 'Iran’s Foreign Minister Abbas Araghchi:\n\nOur Powerful Armed Forces are locked and loaded. \n\nAny aggression will receive a prompt and decisive response.'
POSTS = [art(EVAC, 'geopwatch', 1, social=True), art(EVAC + ' @GeoPWatch', 'intelslava', 1, social=True),
         art(ARAG, 'clashreport', 2, social=True), art('⚡️ — ' + ARAG, 'intelslava', 2, social=True), art('🔴 Iranian Foreign Minister Seyed Abbas Araghchi in a post on X: Our Powerful Armed Forces are locked and loaded.', 'presstv', 3, social=True),
         art('Trump is weighing a new round of major strikes against Iran amid escalating attacks in the Strait of Hormuz and stalled diplomatic efforts.', 'clashreport', 15, social=True),
         art('Oil prices have surged by around 5%, amid fears that the United States could resume military strikes against Iran', 'intelslava', 8, social=True)]
NEWS = [art('Trump weighs new military strikes against Iran as Israel remains on high alert', 'WOAI', 9), art('Trump weighs major strikes on Iran as Israeli military goes on high alert – NYT', 'Iran International', 14),
        art('US considers resuming airstrikes on Iran, Axios reports', 'Reuters', 13), art('Trump Meets Top Aides on Whether to Resume Major Iran Strikes: Report', 'The Defense Post', 5),
        art('Israeli municipalities keep bomb shelters open over Iran attack fears', 'Middle East Eye', 4), art('Central Israeli Cities Open Public Bomb Shelters for Weekend Readiness Drill Amid Iran Tensions', 'Haaretz', 5),
        art("Iran says it is ‘locked and loaded’ after reports Trump is planning large-scale attack", 'The Guardian', 4)]

got = X.base_clearing(POSTS, NOW)
check('a forwarded post is one report, and a rumor', (got['match_count'], got['grade'], got['weight']), (1, 'rumor', 0.5))
got = X.base_clearing(POSTS + [art('Four US tankers leave Al Udeid air base', 'Reuters', 1)], NOW)
check('one outlet', (got['grade'], got['weight']), ('one outlet', 0.7))
got = X.base_clearing(POSTS + [art('Four US tankers leave Al Udeid air base', 'Reuters', 1), art('Satellite images show aircraft moved out of Al Udeid', 'The War Zone', 1)], NOW)
check('two outlets', (got['grade'], got['weight']), ('two outlets', 1.0))
got = X.base_clearing([art('Four US tankers leave Al Udeid air base', 'Reuters', 1), art('Four US tankers leave Al Udeid air base', 'Yahoo', 1)], NOW)
check('one story in two papers', got['grade'], 'one outlet')
check('an old post is no sign', X.base_clearing([art(EVAC, 'geopwatch', 60, social=True)], NOW)['active'], False)
check('no items', X.base_clearing([], NOW), {'active': False})
check('shelters, two outlets', X.shelters(NEWS, NOW)['weight'], 1.0)
plan = X.strike_planning(NEWS, NOW)
check('planning, each with its own sources', (plan['sure'], plan['weight']), (True, 1.0))
check('planning never from posts', X.strike_planning(POSTS, NOW), None)

# The whole watch. Redis is not there in a test.
D._redis_get = lambda k: None
D._redis_set = lambda *a, **k: True
D.HISTORY_AVAILABLE = False


class _Now(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW if tz else NOW.replace(tzinfo=None)


D.datetime = _Now
real = X.datetime
X.datetime = _Now
r = D.run_strike_window_detection(extra_articles=POSTS + NEWS, fetch=False)
print('Dec 31, posts and news:', r['severity'], r['composite_score'], r['active_signals'])
check('band', r['severity'], 'elevated')
check('signs', sorted(r['active_signals']), ['base_clearing', 'pre_strike_posture', 'rumored', 'shelters'])
r = D.run_strike_window_detection(extra_articles=POSTS, fetch=False)
print('Dec 31, posts only:', r['severity'], r['composite_score'], r['active_signals'])
check('posts alone never leave normal', r['severity'], 'normal')
check('Iran\'s warning is no US preparation', r['signals']['pre_strike_posture']['active'], False)
g = r['signals']['decision_gate']
check('the gate is met, and old', (g['active'], 'met on 2026-12-10' in g['rationale']), (False, True))
# A worst case: many channels, every kind of sign, on days that lift the score most.
LOUD = [art(t, c, 1, url='https://t.me/%s/%d' % (c, i), social=True) for c in ('geopwatch', 'clashreport', 'rageintel') for i, t in enumerate((
    'Four KC-135 tankers leave Al Udeid heading west', 'Israeli cities open public bomb shelters', 'CENTCOM strike package positioned near Iran',
    'BREAKING: US bombers inbound to Iran, strike imminent', 'Iran closes airspace, NOTAM issued for Tehran FIR', 'Pentagon briefs strike options on Iran to Trump',
    'US carrier strike group moves toward Iran, B-2 deployed', 'Khamenei moved to bunker, Iran activates air defense'))]
keep = (D._is_us_long_weekend, D._is_religious_window, D._is_dark_lunar_window)
D._is_us_long_weekend = D._is_religious_window = D._is_dark_lunar_window = lambda n: {'active': True}
r = D.run_strike_window_detection(extra_articles=LOUD, fetch=False)
print('Loud posts only:', r['severity'], r['composite_score'], r['active_signals'], '|', r['rationale'][:120])
check('the loud case does reach a band', r['composite_score'] >= 3.0, True)
check('and posts alone still hold it at normal', (r['severity'], r['held_at_normal']), ('normal', True))
r = D.run_strike_window_detection(extra_articles=LOUD + [art('US pulls aircraft from Al Udeid air base in Qatar', 'Reuters', 1)], fetch=False)
check('one outlet with a sign lets it rise', r['severity'] != 'normal', True)
r = D.run_strike_window_detection(extra_articles=LOUD + [art('Iran football team wins in Doha', 'Reuters', 1)], fetch=False)
check('news with no sign does not', r['severity'], 'normal')
D._is_us_long_weekend, D._is_religious_window, D._is_dark_lunar_window = keep

# A page refresh reads posts only. It does not replace a scan result that read the news.
saved = []
D._redis_set = lambda *a, **k: saved.append(a) or True
D._ingest_signals = lambda **k: list(POSTS)
D._redis_get = lambda k: {'reads_news': True, 'severity': 'elevated'}
D.run_strike_window_detection()
check('a refresh keeps the scan result', saved, [])
D._redis_get = lambda k: None
D.run_strike_window_detection()
check('with nothing saved, it saves', len(saved), 1)
D._redis_set = lambda *a, **k: True
r = D.run_strike_window_detection(extra_articles=[], fetch=False)
check('nothing in, nothing out', (r['severity'], r['active_signals']), ('normal', []))
r = D.run_strike_window_detection(extra_articles=[art('US strike options on Iran briefed to Trump', 'Axios', 3), art('US munitions flown to Nevatim for Iran operation', 'Ynet', 3)], fetch=False)
check('real preparation still counts', r['signals']['pre_strike_posture']['active'], True)

print('%s, %d problems' % ('FAILED' if bad else 'all pass', len(bad)))
sys.exit(1 if bad else 0)
