"""Run: python tests/test_story_once.py   (no network, no Redis)

Dec 30 2026: North Korea's military card read High (41 points, 44 reports) on one speech by
Kim Jong Un. The headlines marked "real" are from Dec 21 to 31 2026, and the launches from
Dec 9 and 10 2026. The others are made up.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import military_tracker as M
import story_once as S

FAILS = []
LINE = M.ALERT_THRESHOLDS['elevated']['min_score']


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name, got, want))
    if not ok:
        FAILS.append(name)


def scan(items, feed='North Korea Military (Google)'):
    """The tracker's own steps: read each article, merge, score."""
    raw = []
    for title, when in items:
        art = {'title': title, 'description': title, 'content': title, 'url': 'https://example.com/' + str(len(raw)),
               'publishedAt': when, 'source': {'name': feed}}
        for s in M.analyze_article_military(art)['signals']:
            s['targets'], s['full_title'] = [], title
            raw.append(s)
    first, _ = M.deduplicate_event_signals(raw)
    out, stats = S.count_once(first, M._parse_article_date, LINE)
    return raw, out, stats


def score(signals, actor):
    return round(sum(s['weight'] for s in signals if s['actor'] == actor), 2)


def level(signals, actor):
    return M.determine_alert_level(score(signals, actor))


# ── 1. Real: one speech (Dec 28-29), and the party meeting of the week before ──
SPEECH = [
    ('North Korean leader condemns U.S. over Cuba strike and vows to expand nuclear arsenal - PBS', '2026-12-29T23:50:08+00:00'),
    ("Kim Jong Un condemns US attack on Cuba, calls Washington 'rogue state' - Euronews.com", '2026-12-30T04:58:20+00:00'),
    ('Kim Jong Un says U.S. actions in Cuba justify North Korea\u2019s military expansion - The Washington Post', '2026-12-30T15:01:29+00:00'),
    ('Trump\u2019s Cuba strikes fuel Kim Jong Un\u2019s case for expanding North Korea\u2019s nuclear arsenal - Fox News', '2026-12-30T16:00:00+00:00'),
    ('Kim Says New North Korean ICBM Units to Go on Combat Duty in January - The Defense Post', '2026-12-30T10:00:00+00:00'),
    ('Kim Jong Un says two new North Korean missile units will go on alert in January - Antigua News', '2026-12-30T09:00:00+00:00'),
    ('Kim Jong Un pledges nuclear expansion, new missile units to go on alert - IndiaVision', '2026-12-30T08:00:00+00:00'),
    ('Kim Jong Un says new mobile ICBM units to enter combat alert in January 2027 - Seoulz', '2026-12-30T07:00:00+00:00'),
    ('Kim Jong Un Vows More Long-Range Missiles After U.S. Strike on Cuba - political.org', '2026-12-30T12:00:00+00:00'),
    ('North Korea Is Not Cuba, Kim Says, Touting New ICBM Units - Seoul Economic Daily', '2026-12-30T21:00:00+00:00'),
    ('North Korea prepares to put 2 new ICBM missile units on combat duty - Lao Dong', '2026-12-30T11:00:00+00:00'),
]
PLEDGE = [
    ('Kim Jong Un vows nuclear buildup as North Korea adopts new measures - upi', '2026-12-22T09:16:08+00:00'),
    ('North Korean leader Kim calls for further expansion of nuclear forces in 2027 - NPR', '2026-12-22T13:13:23+00:00'),
    ('North Korea\u2019s Kim Vows to Keep Expanding Nuclear Arsenal - The Defense Post', '2026-12-22T14:44:29+00:00'),
    ("Kim Jong Un declares North Korea's nuclear status irreversible as Trump anticipates a 2027 meeting - Latin Times", '2026-12-23T03:19:42+00:00'),
]
raw, out, stats = scan(SPEECH)
print('   one speech:', stats)
check('one speech is one story', len(out), 1)
check('one speech names no launch', stats['north_korea']['launches'], 0)
check('one speech alone is Normal', level(out, 'north_korea'), 'normal')
raw, out, stats = scan(SPEECH + PLEDGE)
print('   speech and party meeting:', stats)
check('two speeches a week apart are two stories', len(out), 2)
check('two speeches are Normal', level(out, 'north_korea'), 'normal')
check('the merged story keeps its outlets', out[0]['corroboration_count'] >= 3, True)

# "Ballistic missile" in a report of a plan is not a launch.
raw, out, stats = scan([('Kim Jong Un says ballistic missile units go on combat duty in January - Reuters', '2026-12-30T01:00:00+00:00'),
                        ('Kim Jong Un vows more ballistic missile production - AP News', '2026-12-30T02:00:00+00:00')])
check('a plan with "ballistic missile" is not a launch', stats['north_korea']['launches'], 0)
check('a plan with "ballistic missile" is Normal', level(out, 'north_korea'), 'normal')

# ── 2. A real launch still counts ──
LAUNCH = [
    ('North Korea fires multiple short-range ballistic missiles - Al Jazeera', '2026-12-09T08:00:00+00:00'),
    ('North Korea fires \u2018several\u2019 short-range ballistic missiles into sea: Seoul - NK News', '2026-12-09T07:00:00+00:00'),
    ('North Korea fires short-range ballistic missiles toward East Sea, South Korea says - Korea JoongAng Daily', '2026-12-09T07:30:00+00:00'),
]
SECOND = [
    ('North Korea fires suspected ballistic missile for 2nd consecutive day, Seoul says - A News', '2026-12-10T09:00:00+00:00'),
    ('Possible Ballistic Missile Launched from N. Korea - Nippon.com', '2026-12-10T09:30:00+00:00'),
    ('North Korea Launches Object Likely Being Ballistic Missile, Japan says - SBS', '2026-12-10T09:20:00+00:00'),
]
raw, out, stats = scan(LAUNCH)
print('   one launch:', stats)
check('three reports of one launch are one story', len(out), 1)
check('one launch on several outlets is Elevated', level(out, 'north_korea'), 'elevated')
raw, out, stats = scan(LAUNCH + SECOND)
print('   two launches:', stats)
check('launches on two days are two stories', stats['north_korea']['launches'], 2)
check('two launches score more than one', score(out, 'north_korea') > LINE, True)
raw, out, stats = scan(LAUNCH + [(t, '2026-12-09T12:00:00+00:00') for t, _ in SPEECH])
check('a launch is not merged with a speech of the same day', (stats['north_korea']['launches'], len(out)), (1, 2))
check('launch and speech together are Elevated', level(out, 'north_korea'), 'elevated')
raw, out, stats = scan(LAUNCH[:1])
check('a launch on one outlet counts as a launch', stats['north_korea']['launches'], 1)
check('a launch on one outlet does not reach Elevated alone', level(out, 'north_korea'), 'normal')

# ── 3. What is a launch, headline by headline ──
def launch(title, actor='north_korea'):
    return S.is_launch({'actor': actor, 'article_title': title, 'source': 'x'})

YES = [
    'N. Korea fires multiple ballistic missiles toward East Sea: JCS',
    'North Korea test-fires new cruise missile, Kim oversees',
    'Seoul says North Korea launched a missile into the sea',
    'Japan: missile fired by North Korea has landed outside EEZ',
    'North Korea missile launch draws condemnation from Japan',
    'DPRK launches military spy satellite',
    'North Korea fires its largest missile since 2017',
    'North Korea fires missile, threatens to launch more',
    'Kim Jong Un oversees test of new missile; North Korea tests ICBM',
]
NO = [
    'Kim Jong Un says two new missile units will go on alert in January',
    'North Korea vows to launch more missiles',
    'North Korea could test nuclear missile in 2027, analysts say',
    'North Korea slams US missile test',
    'Russia fires North Korean missiles at Kyiv',
    "North Korea's powerful KN-30 missile used in Ukraine as early as 2024: Report",
    'South Korea test-fires Hyunmoo missile as North Korea protests',
    'More missiles than ever, and zero Trump talks: North Korea\u2019s 2026 in numbers',
    'North Korea fired over 100 missiles this year',
    'North Korea\u2019s growing nuclear and missile arsenal, visualised',
]
YES += [   # Dec 30 2026, from the review
    'Seoul: North launches multiple ballistic missiles',
    'North Korean ICBM flies over Japan',
    'Kim oversees launch of new ICBM',
]
for t in YES:
    check('launch: ' + t[:64], launch(t), True)
for t in NO:
    check('no launch: ' + t[:64], launch(t), False)
check('South Korea test is South Korea\u2019s', launch('South Korea test-fires Hyunmoo missile as North Korea protests', 'south_korea'), True)

# ── 3b. Other acts (made up): never merged with talk, and two outlets set a level ──
def day(*titles):
    return [(t, '2026-12-30T0%d:00:00+00:00' % (i + 1)) for i, t in enumerate(titles)]

ACTS = [
    ('nuclear test', 'nuclear_test', 'high', 'normal', day(
        'North Korea conducts nuclear test, magnitude 5.8 quake detected - Reuters',
        'North Korea nuclear test confirmed by Seoul - AP News', 'N. Korea carries out 7th nuclear test: JCS - Yonhap')),
    ('shelling, one outlet reports deaths', 'attack', 'elevated', 'elevated', day(
        'North Korea fires artillery shells near Yeonpyeong island - Reuters',
        'N. Korea shells Yeonpyeong, two marines killed - Yonhap', 'South Korean troops return fire after North Korea shelling - AP News')),
    ('shelling, two outlets report deaths', 'attack', 'high', 'high', day(
        'N. Korea shells Yeonpyeong, two marines killed - Yonhap', 'Two dead as North Korea shells South Korean island of Yeonpyeong - BBC')),
    ('soldiers over the border', 'crossing', 'elevated', 'elevated', day(
        'North Korean soldiers cross DMZ, South fires warning shots - AFP', 'North Korean troops crossed border into the South, Seoul says - AP News')),
    ('drone over Seoul', 'crossing', 'elevated', 'elevated', day(
        'North Korean drone flies over Seoul - Yonhap', 'South Korea scrambles jets as North Korean drones enter its airspace - Reuters')),
    ('attack on a ship', 'attack', 'elevated', 'elevated', day(
        'North Korea torpedoes South Korean warship - Reuters', 'South Korean navy ship sunk by North Korea torpedo - BBC')),
]
for name, kind, north, south, items in ACTS:
    raw, out, stats = scan(items + [(t, '2026-12-30T05:00:00+00:00') for t, _ in SPEECH])
    print('   %s: north %s, south %s' % (name, score(out, 'north_korea'), score(out, 'south_korea')))
    check(name + ': its own story', kind in stats['north_korea']['acts'], True)
    check(name + ': North Korea', level(out, 'north_korea'), north)
    if south != 'normal':
        check(name + ': South Korea', level(out, 'south_korea'), south)
    raw, out, stats = scan(items[:1])
    check(name + ', one outlet: an act, below the line', (stats['north_korea']['acts'][:1] != [], level(out, 'north_korea')), (True, 'normal'))

TALK = [
    'North Korea prepares for nuclear test, Seoul says',
    'US warns North Korea could conduct nuclear test within weeks',
    'Satellite images show activity at North Korea nuclear test site',
    'North Korea vows to shell South Korean islands',
    'North Korea threatens to attack South Korean ships',
    'Kim Jong Un orders troops to prepare to fire artillery at South Korea',
    'North Korea condemns US attack on Cuba',
    'North Korea condemns attack on ship in Strait of Hormuz',
    'Kim Jong Un condemns US strike on Cuban warship',
    'North Korea fires artillery in live-fire drill',
    'South Korea marks anniversary of North Korea shelling of Yeonpyeong',
    'North Korean defector crosses DMZ into South Korea',
    'Former President Yoon on trial over drone flights to Pyongyang',
    'North Korean troops killed in Kursk, Ukraine says',
    'North Korea sends artillery shells to Russia',
    'South Korean navy fires warning shots at Chinese fishing boats',
    'Two new North Korean missile units will go on alert in January',
    'North Korea conducts first test of nuclear-capable underwater drone',
]
for t in TALK:
    for a in S.ACTORS:
        check('talk (%s): %s' % (a[:5], t[:58]), S.act_kind({'actor': a, 'article_title': t, 'source': 'x'}), '')
for t in ['Yemen: north fires missiles at the south, two killed', 'Hezbollah fires rockets as Israel attacks troops in the south',
          'Sudan army shells the south as north attacks patrol', 'Iran attacks ship in Hormuz']:
    check('not a Korea story: ' + t[:45], [S.act_keywords(a, {'title': t, 'source': {'name': 'x'}}) for a in S.ACTORS], [(), ()])
MORE_TALK = [
    'Kim Jong Un says nuclear test will come if US attacks',
    'Trump orders US nuclear test after North Korea launch',
    'Tensions over possible North Korea nuclear test',
    'North Korea denies nuclear test',
    'A look at the 2010 North Korea shelling of Yeonpyeong',
    'North Korean hackers attack South Korean shipbuilder',
    'Soldiers killed in South Korean helicopter crash near DMZ',
    'North Korean soldiers killed in landmine blast near DMZ',
    'What if North Korea attacks? South Korean marines on Yeonpyeong',
    'Kim Jong Un inspects nuclear bomb plant',
]
for t in MORE_TALK:
    for a in S.ACTORS:
        check('talk (%s): %s' % (a[:5], t[:58]), S.act_kind({'actor': a, 'article_title': t, 'source': 'x'}), '')
for t, kind in [
    ("North Korea's first nuclear test since 2017 rattles markets", 'nuclear_test'),
    ('World leaders condemn North Korea nuclear test', 'nuclear_test'),
    ('North Korea detonates hydrogen bomb', 'nuclear_test'),
    ('Two Koreas exchange fire at DMZ guard post', 'attack'),
    ('North Korea sinks South Korean corvette, 46 sailors missing', 'attack'),
    ('North Korea seizes South Korean fishing boat', 'attack'),
    ('North Korea fires 2000 shells into buffer zone', 'attack'),
    ('South Korea evacuates Yeonpyeong after North fires artillery', 'attack'),
    ('South Korea shoots down North Korean drone', 'crossing'),
    ('S. Korea fires warning shots as N. Korean boat crosses NLL', 'crossing'),
    ('N. Korean soldiers briefly cross MDL, retreat after warning shots: JCS', 'crossing'),
]:
    check('act: ' + t[:60], S.act_kind({'actor': 'north_korea', 'article_title': t, 'source': 'x'}), kind)
check('Seoul condemns the shelling: still an act', S.act_kind({'actor': 'north_korea', 'source': 'x',
      'article_title': "Seoul condemns North Korea's shelling of Yeonpyeong"}), 'attack')
check('a nuclear test is not a mark on South Korea\u2019s card', S.act_kind({'actor': 'south_korea', 'source': 'x',
      'article_title': 'North Korea nuclear test confirmed by Seoul'}), '')
raw, out, stats = scan(day('N. Korea shells Yeonpyeong - Yonhap', 'North Korea shells island - BBC')
                       + [('North Korea shells Yeonpyeong for third day - AP News', '2027-01-01T03:00:00+00:00')])
check('attacks two days apart are two stories', stats['north_korea']['acts'], ['attack', 'attack'])

# ── 4. Different stories stay apart ──
raw, out, stats = scan([
    ('Over 20 North Korean landmines discovered near inter-Korean border since July - Korea Herald', '2026-12-26T01:00:00+00:00'),
    ("Russia unveils monument marking N. Korean troops' participation in war - KCNA Watch", '2026-12-26T02:00:00+00:00'),
    ('North Korean warship leaves Nampo shipyard, images show - 38 North', '2026-12-26T03:00:00+00:00')])
check('three different stories stay three', len(out), 3)

# ── 5. South Korea: one submarine plan ──
raw, out, stats = scan([
    ('South Korea to begin work on nuclear-powered submarine, seeks US fuel - Reuters', '2026-12-26T04:19:00+00:00'),
    ('South Korea to begin work on nuclear-powered submarine, seeking U.S. fuel - The Japan Times', '2026-12-26T04:43:00+00:00'),
    ('South Korean president says nuclear submarine plan is advancing, but US fuel deal unresolved - AP News', '2026-12-26T10:15:00+00:00'),
    ('South Korea\u2019s nuclear-powered submarine push raises questions over military necessity - Hankyoreh', '2026-12-26T12:18:00+00:00'),
    ('South Korea Receives 2nd KDX-III Batch-II Aegis Destroyer - Naval News', '2026-12-22T16:36:16+00:00')],
    feed='South Korea Military (Google)')
print('   South Korea:', stats)
check('the submarine plan and the destroyer are two stories', len([s for s in out if s['actor'] == 'south_korea']), 2)
sub = [s for s in out if s['actor'] == 'south_korea' and 'submarine' in s['article_title'].lower()]

# ── 6. The banner rule still sees every outlet; other countries are untouched ──
import banner_gate
real, seen = banner_gate.support, []
banner_gate.support = lambda items, *a, **k: seen.append(len(items)) or real(items, *a, **k)
M._banner_support(sub)
banner_gate.support = real
check('the banner rule sees all four submarine reports', seen, [4])
other = [{'actor': 'us', 'weight': 2.0, 'article_title': 'a'}, {'actor': 'us', 'weight': 2.0, 'article_title': 'a'}]
check('other countries are untouched', S.count_once(other, M._parse_article_date)[0], other)
check('an error leaves the signals as they were', S.count_once([{'actor': 'north_korea', 'weight': 'x'}], None)[0],
      [{'actor': 'north_korea', 'weight': 'x'}])

print('\n%s' % ('ALL PASS' if not FAILS else '%d FAILED: %s' % (len(FAILS), FAILS)))
sys.exit(1 if FAILS else 0)
