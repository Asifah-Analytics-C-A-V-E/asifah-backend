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
*Central Israel cities open bomb shelters for drill amid heightened Iran tensions
*Amid fears of war with Iran: Two Israeli cities open bomb shelters for weekend
*‘We won't be caught by surprise’: Israeli cities open bomb shelters amid Iran war fears
*Israeli security forces placed on high alert as bomb shelters reopen
*Iran tensions: Ramat Gan and Herzliya open bomb shelters
*Central Israeli Cities Open Public Bomb Shelters for Weekend Readiness Drill Amid Iran Tensions""".splitlines()
NOT_SHELTERS = """\
Tel Aviv opens shelters for homeless as storm hits
Israel closes public shelters as calm returns
Ukraine opens shelters in Kyiv after attack""".splitlines()
BUILDUP = """\
As ceasefire ends, US sends more fighter jets to Israel
US carrier leaves Singapore, heads to Middle East
US sends bombers to Diego Garcia from Missouri
B-52s depart Minot for Middle East deployment
Second US carrier enters Arabian Sea
US tankers fly from Germany to Israel as Iran strikes loom
USS Truman leaves Crete after port call, returns to Red Sea
US warships move into Persian Gulf
USS Ford leaves Norfolk for the Middle East
US aircraft carrier leaves Mediterranean for Red Sea
US carrier departs San Diego, bound for Middle East
US bombers leave Louisiana base for Diego Garcia
F-22 jets left Virginia for Israel on Tuesday, US officials say
US destroyer exits Suez Canal into Red Sea to join carrier group
Third US carrier strike group leaves Pacific port for Middle East
حاملة طائرات أمريكية تغادر إلى الشرق الأوسط
B-2 bombers deploy to Diego Garcia amid Iran tension
US sends B-52 bombers to Gulf as Iran talks fail
US B-2 stealth bombers land at Diego Garcia, satellite images show
Second US aircraft carrier heads to Middle East as Trump weighs Iran strikes
USS Gerald R. Ford leaves Norfolk for the Middle East
Dozens of US Air Force tankers pour into Middle East
US moves F-22 fighter jets to Israel ahead of possible Iran strikes
Pentagon orders second carrier strike group to Arabian Sea
US Navy destroyer arrives in Red Sea to reinforce fleet
US surges refueling tankers to the Middle East: flight data
F-22 Raptors arrive in Israel as US builds up forces
Hegseth sends more warplanes to Middle East
US deploys F-16s to Jordan amid Iran tensions
B-1 bombers arrive at RAF Fairford en route to Middle East
Pentagon extends carrier's stay in Middle East
الولايات المتحدة ترسل قاذفات إلى الشرق الأوسط
*US Deploys Six B-52 Bombers to Middle East Amid Rising Tensions
*US deploys over 50 fighter jets, including F-22s, F-35s, F-16s, to Middle East in military buildup against Iran
*US expands forces near Iran with carriers, jets and defense assets
*US surges airpower to Middle East as tensions with Iran escalate
*US military assembles largest force of warships, aircraft in Middle East in decades
*Open-source data indicates more than 300 US military aircraft deployed to CENTCOM
""".splitlines()
NOT_BUILDUP = """\
US withdraws bombers from Diego Garcia
US carrier heads home after leaving Red Sea
USS Ford departs Red Sea for Mediterranean
Only one US carrier left in Middle East
US F-22s return to Virginia from Israel
Two injured as US tanker aircraft lands hard in Qatar
US carrier completes Middle East deployment
US aircraft carrier leaving Middle East, no replacement planned
Carrier crew leaves Gulf after record deployment, US Navy says
US bombers leave Middle East for home
B-52 bomber emergency landing at Al Udeid blamed on engine
US carrier departs Middle East for Europe
USS Lincoln leaves Arabian Sea after eight months
B-2s leave Diego Garcia
B-2 bombers have left Diego Garcia, satellite images show
US aircraft carrier exits Red Sea as tensions ease
Last US B-52 bombers depart Qatar's Al Udeid base
US moves fighter jets from Middle East to Europe
US flies F-22s out of Israel after ceasefire
US Navy destroyer leaving the Persian Gulf, officials say
US carrier strike group ends Middle East deployment
US F-35 makes emergency landing at Middle East base
US Air Force tanker aircraft skids off runway after arriving in Qatar
US fighter jet lost at sea after landing accident on carrier in Red Sea
Engine failure forces US F-15 to land in Kuwait
حاملة طائرات أمريكية تغادر الشرق الأوسط
US carrier heads home from Middle East after nine months
US B-1 bombers return home from Diego Garcia
US bombers strike Iranian missile sites near Hormuz
Two US Navy F-18 jets crash in Red Sea
Oil tankers divert from Strait of Hormuz as US Navy warns
US Navy escorts oil tankers through Strait of Hormuz
Iran seizes US-linked tanker in Gulf of Oman
US approves sale of F-35 jets to Saudi Arabia
US moves carrier from the Middle East to the Caribbean
No sign of US bombers moving to Middle East, analysts say
US bombers fly to Guam as China drills near Taiwan
Houthis claim attack on US aircraft carrier in Red Sea
Iran warns US warships in the Gulf will be targeted
US could send bombers to Diego Garcia, analysts say
Iranian fighter jets deployed near Strait of Hormuz
British F-35s arrive in Cyprus
Four KC-135 tankers leave Al Udeid heading west
US refueling tankers arrive in Florida as Cuba tension grows
Seven US sailors killed as destroyer hits mine in Gulf
US sends envoy to Middle East as Iran talks stall
US Navy destroyer shoots down Houthi drones in Red Sea
Why the US sends carriers to the Middle East
US carriers resume flights to Israel
United Airlines and Delta extend halt of flights to Israel
Trump sends Vance to Israel aboard Air Force jet
*Iran Flexes Air Power, Deploys Fighter Jets Near US-Allied Arab Nations; Trump Weighs Fresh Strikes
*A Bomber Task Force Trades Guam's Permanent Bombers for Surprise Visits Around the World
*American supercarrier heads in for major refit
*8 dead after Air Force B-52 bomber crashes shortly after takeoff in California
*U.S. Strikes Three Iranian Oil Tankers After Missile Attacks on Navy Warships
*UK police arrest 5 men under terrorism, explosives acts close to US air base
*Uzbekistan’s Saida Mirziyoyeva visits US aircraft carrier off India
*Iran says mines hit seven Hormuz tankers as Trump weighs strikes
*How US Military Buildup Near Cuba Compares to Venezuela Operations
*PENTAGON DISCLOSES $25 BILLION AS USS GERALD R. FORD HEADS HOME..
""".splitlines()
IRAN_SPEAKS = """\
*Iran’s Foreign Minister Abbas Araghchi: Our Powerful Armed Forces are locked and loaded.
*Iran says it is ‘locked and loaded’ after reports Trump is planning large-scale attack
*Iran warns it is 'locked and loaded', as Trump reportedly weighs major US strikes""".splitlines()
US_SPEAKS = ["Trump says US forces are 'locked and loaded' for Iran", "Pentagon briefs strike options on Iran to Trump"]

SAYS_NO = """\
*Trump says no ‘imminent’ plans to strike Iran but warns regime is ‘misbehaving’
*Washington has no imminent plans to strike Iran, Donald Trump told reporters.
*Trump says nothing imminent on Iran strikes as Tehran seeks regional talks
*They are misbehaving. They even used my term "locked and loaded." They copied my term.
*“They're Misbehaving”: Trump Warns Iran With ‘Locked and Loaded’ Remark, Hints at Canada Deal
Pentagon denies plans to strike Iran
No plans to strike Iran and no carrier strike group moves
Trump calls off strike on Iran
Trump rules out military action against Iran and orders calm
Iran strike plans shelved, officials say
US backs away from plans to strike Iran""".splitlines()
NOT_SAYS_NO = """\
Trump rules out talks with Iran
Trump cancels trip, Iran strike options on the table
US strikes on Iran cannot be ruled out, official says
Trump postpones Iran talks to weigh strike options
*Trump Meets Top Aides on Whether to Resume Major Iran Strikes: Report
Pentagon briefs strike options on Iran to Trump
US moves munitions to Nevatim as Trump weighs Iran strikes
Trump hasn't ruled out strikes on Iran
Pentagon has not ruled out new strikes on Iran
White House without ruling out strikes on Iran""".splitlines()

fold = X.S.fold
for h in SAYS_NO:
    check('says no: ' + h, X.says_no(h.lstrip('*')), True)
for h in NOT_SAYS_NO:
    check('no denial: ' + h, X.says_no(h.lstrip('*')), False)
for h in CLEARING:
    check('clearing: ' + h, X.is_clearing(fold(h.lstrip('*'))), True)
for h in NOT_CLEARING:
    check('not clearing: ' + h, X.is_clearing(fold(h.lstrip('*'))), False)
for h in SHELTERS:
    check('shelters: ' + h, X.is_shelters(fold(h.lstrip('*'))), True)
for h in NOT_SHELTERS:
    check('not shelters: ' + h, X.is_shelters(fold(h.lstrip('*'))), False)
for h in BUILDUP:
    check('buildup: ' + h, X.is_buildup(fold(h.lstrip('*'))), True)
for h in NOT_BUILDUP:
    check('not buildup: ' + h, X.is_buildup(fold(h.lstrip('*'))), False)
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
BOMBERS = [art('B-2 bombers deploy to Diego Garcia amid Iran tension', 'Reuters', 2), art('US sends B-52 bombers to Gulf as Iran talks fail', 'AP News', 2)]
# Both stood on Google News on Dec 31 2026 as two days old. The first is a story from the spring.
OLD = [art('US Deploys Third Aircraft Carrier to Middle East as Tensions with Iran Rise', 'UG Diplomat', 48), art('US sends additional fighter jets to Middle East', 'Bota Sot', 48)]
got = X.buildup(BOMBERS, NOW)
check('bombers on two outlets', (got['sure'], got['kinds'], got['weight']), (True, ['bombers'], 1.0))
got = X.buildup([art('US bombers leave Middle East for home', 'Reuters', 2), art('B-2 bombers leave Diego Garcia', 'AP News', 2)], NOW)
check('two outlets on bombers that go home', got, {'active': False})
got = X.buildup(BOMBERS[:1], NOW)
check('bombers on one outlet', (got['sure'], got['weight']), (False, 0.5))
got = X.buildup(OLD, NOW)
check('two small sites, two kinds of force', (got['active'], got['sure'], got['weight']), (True, False, 0.5))
got = X.buildup([art('US sends second aircraft carrier to Middle East', 'Small Site A', 2), art('Second US carrier deployed to the Middle East', 'Small Site B', 2)], NOW)
check('two small sites, no newsroom', got['sure'], False)
check('no items', X.base_clearing([], NOW), {'active': False})
check('shelters, two outlets', X.shelters(NEWS, NOW)['weight'], 1.0)
plan = X.strike_planning(NEWS, NOW)
check('planning, each with its own sources', (plan['sure'], plan['weight']), (True, 1.0))
check('planning never from posts', X.strike_planning(POSTS, NOW), None)
# Jan 1 2027, on the live page: two denials stood among the planning reports.
NO_PLAN = [art('Trump says no ‘imminent’ plans for Iran strikes as Gulf readies for conflict', 'The Times', 3), art("'Nothing imminent' planned against Iran, Trump says after reports he was weighing strikes", 'BBC', 3),
           art('Trump says no ‘imminent’ plans to strike Iran but warns regime is ‘misbehaving’', 'CNN', 3)]
check('denials plan nothing', X.strike_planning(NO_PLAN, NOW), None)
more = X.strike_planning(NEWS + NO_PLAN, NOW)
check('real planning stays, without the denials', (more['sure'], more['weight'], more['reports_by']), (True, 1.0, plan['reports_by']))
for h in ('Trump Mulls New Iran Strikes While Pentagon Reworks Contingency Plans For A Retaliation From Cuba', 'Trump weighs resuming military operations against Iran: Reuters',
          'Trump says nothing imminent as Pentagon prepares strikes on Iran'):
    check('still planning: ' + h, bool(X.strike_planning([art(h, 'TWZ', 3)], NOW)), True)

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
for what, more, band in (('and the old carrier stories', OLD, 'elevated'), ('and bombers on two outlets', BOMBERS, 'high')):
    r = D.run_strike_window_detection(extra_articles=POSTS + NEWS + more, fetch=False)
    print('Dec 31,', what + ':', r['severity'], r['composite_score'], r['active_signals'])
    check(what, r['severity'], band)
r = D.run_strike_window_detection(extra_articles=BOMBERS, fetch=False)
print('Bombers alone:', r['severity'], r['composite_score'], r['active_signals'])
check('bombers alone', (r['severity'], r['active_signals']), ('normal', ['buildup']))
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

# Jan 1 2027: headlines on "no imminent plans" are no preparation.
r = D.run_strike_window_detection(extra_articles=[art(h.lstrip('*'), o, 3) for h, o in zip(SAYS_NO, ('CNN', 'AFP', 'Cyprus Mail', 'ClashReport', 'MEAWW') + ('Reuters',) * 9)], fetch=False)
print('Denials only:', r['severity'], r['composite_score'], r['active_signals'])
check('denials are no preparation', r['signals']['pre_strike_posture']['active'], False)
# A headline that denies one thing and reports preparation in another part still counts.
for h in ('Trump says nothing imminent as Pentagon briefs strike options on Iran', 'Iran denies nuclear weapons work, Pentagon briefs strike options on Iran',
          'Trump cancels trip as Pentagon briefs strike options on Iran', 'Pentagon briefs strike options on Iran; Trump has no plans to travel',
          'Trump rules out talks with Iran and weighs military options', 'Trump postpones Iran talks and orders strike options',
          'Israel readies strike plans for Iran though Trump says no plans', 'US moves munitions near Iran and denies strike plans',
          'Trump cancels leave and Pentagon briefs strike options on Iran', 'Trump backs away from Iran talks and weighs strike options'):
    check('still preparation: ' + h, len(D._preparation_from_pool([art(h, 'Reuters', 3)])), 1)
for h in SAYS_NO:
    check('no preparation: ' + h, len(D._preparation_from_pool([art(h.lstrip('*'), 'Reuters', 3)])), 0)

# v1.5.2: every list of the watch, with a denial (nothing) and with a real report (still read).
LISTS = {
    'iran_airspace': (D.detect_iran_airspace, ('Iran denies Tehran airport closed', 'Reports of Tehran airport closed are false, officials say', 'No Tehran airspace closed, aviation agency says', 'طهران تنفي: Tehran airport closed'),
                      ('Tehran airport closed until Sunday', 'Tehran airport closed as Iran denies attack', 'Iran airspace closed, no reason given', 'Iran has not said why Tehran airport closed')),
    'regional_notams': (D.detect_regional_notams, ('Qatar denies Doha airport closed', 'Kuwait airport closed? Not true, says aviation authority'), ('Doha airport closed after alert', 'Iraq airspace closed as Baghdad denies attack')),
    'adversary_defensive': (D.detect_adversary_defensive, ('Iran denies Natanz alert', 'No Fordow alert, Iranian agency says', 'Tehran dismisses reports of IRGC mobilization'), ('Natanz alert raised by Iran', 'IRGC mobilization ordered; Iran denies talks')),
    'principal_friction': (D.detect_principal_friction, ('White House denies emergency NSC meeting', 'No urgent cabinet meeting tonight, Netanyahu office says', 'Report of Trump Netanyahu heated call is fake news, aide says'), ('Emergency NSC meeting on Iran tonight', 'Trump warns Netanyahu on Iran')),
    'rumored': (D.detect_rumored_signals, ('US official denies Iran strike imminent', 'No Iran strike imminent, sources say'), ('Iran strike imminent, sources say', 'Iran strike imminent as Tehran denies talks')),
    'rumored posts': (lambda a: D.detect_rumored_signals([dict(x, source='Telegram @clashreport') for x in a]), ("Trump on Iran:\n\nThey're really misbehaving. Nothing imminent, but Iran is misbehaving.\n\nREAD MORE", '— The Hormozgan Governor’s Office denies any impacts in Bandar Abbas, Sirik, or Qeshm. CENTCOM has also denied carrying out any strikes, according to U.S. media reports.',
                      'There are no American strikes in Iran tonight', 'CENTCOM: no strikes on Iran tonight'), ('— Initial reports of U.S. airstrikes on Qeshm and Bandar Abbas, southern Iran.', 'Iran denies talks. US aircraft positioning for a strike on Iran')),
    'preparation': (lambda a: {'active': bool(D._preparation_from_pool(a))}, ('No THAAD for Israel in Iran crisis, Pentagon says', 'Military options off the table on Iran, Vance says', 'Report on strike options for Iran is fake news, Hegseth says'),
                    ("Trump won't rule out military options on Iran", 'Israel neither confirms nor denies strike plans for Iran', "Pentagon won't deny strike options on Iran", 'Trump: no decision yet on strike options for Iran',
                    'US denies Iran access to funds as Pentagon reviews strike options', "Pentagon hasn't ruled out strike options on Iran", 'Munitions flown to Israel as Iran denies nuclear work')),
    'planning': (lambda a: {'active': bool(X.strike_planning(a, NOW))}, ('Report that US plans strikes on Iran is false, Pentagon says', 'Trump denies planning strikes on Iran'), ('US plans strikes on Iran, officials say', 'Pentagon prepares strikes on Iran, officials say')),
    'base_clearing': (lambda a: X.base_clearing(a, NOW), ('CENTCOM denies US aircraft leave Al Udeid', 'No plans to withdraw US personnel from Al Udeid', 'US troops are not being evacuated from Al Udeid, Qatar says', "US won't pull aircraft from Al Udeid"),
                      ('US pulls aircraft from Al Udeid air base', 'US evacuates personnel from Al Udeid, denies strike plans')),
    'shelters': (lambda a: X.shelters(a, NOW), ('Home Front Command denies ordering Israeli cities to open shelters', 'No order to open shelters, Israeli army says', 'Israeli cities have not been told to open shelters', 'Report that Israel opens shelters is false, mayor says'),
                 ('Israeli cities open shelters, but the army did not order it', 'Israeli cities open public shelters as IDF denies change in guidelines')),
    'buildup': (lambda a: X.buildup(a, NOW), ('Pentagon denies sending US bombers to Diego Garcia', 'No US carrier heading to Middle East, Navy says', "US isn't sending more bombers to Middle East", 'Hegseth rules out sending US bombers to Middle East', 'Report of US bombers landing at Diego Garcia is false'),
                ('US bombers land at Diego Garcia', 'US sends bombers to Diego Garcia, denies strike plans')),
    'hostilities': (lambda a: {'active': D._is_hostility_article(D._article_text(a[0]), D._article_text(a[0], raw=True))}, ('CENTCOM denies F-35 shot down by Iran', 'Claim that Iran downed US jet is false'), ('Iran says US drone shot down near Hormuz', 'Tanker hit near Hormuz as Iran denies role')),
    'talks': (lambda a: {'active': bool(D._scan_keywords(a, D.DIPLOMATIC_SUPPRESSION_KEYWORDS))}, ('White House rules out direct talks with Iran', 'No direct talks with Iran, Vance says', 'Tehran denies Witkoff Tehran visit', 'Direct talks with Iran called off'), ('Direct talks with Iran begin in Doha', 'Iran nuclear talks resume as Trump rules out deal')),
}
for name, (read, deny, real) in LISTS.items():
    for want, heads in ((False, deny), (True, real)):
        for h in heads:
            check('%s, %s: %s' % (name, 'real' if want else 'denied', h), bool((read([art(h, 'Reuters', 3)]) or {}).get('active')), want)
# The denial can stand in the text under the headline.
under = dict(art('Trump meets aides on Iran', 'Reuters', 3), description='He said there are no plans to strike Iran. Aides left at noon.')
check('no preparation from the text below', len(D._preparation_from_pool([under])), 0)
check('but a real one counts', len(D._preparation_from_pool([dict(under, description='Aides showed him strike options. He denies a decision.')])), 1)

# The watch's own searches go to the watch only, and a failure there stops nothing.
X.own_news = lambda: [dict(a, feed_type='rss') for a in BOMBERS]
r = D.run_from_scan(POSTS + NEWS)
check('own searches reach the watch', r['signals']['buildup'].get('sure'), True)
X.own_news = lambda: []
r = D.run_from_scan(POSTS + NEWS)
check('no result from them, same read as before', (r['severity'], r['composite_score']), ('elevated', 3.6))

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
