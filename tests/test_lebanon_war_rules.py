# Six more events that bring Lebanon to L5 (lebanon_war_rules.py), with no network.
# Run: python3 -I tests/test_lebanon_war_rules.py
import os, sys
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
sys.dont_write_bytecode = True
import lebanon_l5_rule as L5
import lebanon_war_rules as W
import test_lebanon_l5_scan as T

NOW, fails = datetime.now(timezone.utc), 0


def check(name, ok, note=''):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -> %s' % (note,)))


# 1. Every headline of the test sets, one by one.
want, right, wrong = set(), 0, []
for line in open(os.path.join(HERE, 'lebanon_war_headlines.txt'), encoding='utf-8').read().split('\n'):
    if line.startswith('; ') or not line.strip():
        continue
    if line.startswith('# '):
        want = {w for w in line[2:].split() if w != 'none'}
        continue
    got = {t[4:] for t, _, _ in W.read(line, '', 2026)}
    right += got == want
    if got != want:
        wrong.append((sorted(got), sorted(want), line))
check('%d headlines are read right' % right, right > 400 and not wrong, wrong[:5])


# 2. Two outlets, one side's claim, and how each event ends.
def week(*rows):
    ev = {}
    for thread, outlet, hours, title in rows:
        ev.setdefault(thread, {}).setdefault('5', {})[outlet] = {
            'title': title, 'url': ('https://t.me/%s' % outlet) if outlet.startswith('telegram') else 'https://x.example',
            'pub': (NOW - timedelta(hours=hours)).isoformat(), 'outlet_name': outlet}
    return ev


def state(*rows):
    ev = week(*rows)
    return W.state(ev, L5.state(ev, NOW), NOW)


for event in W.EVENTS:
    two = state((event, 'Reuters', 3, 'a'), (event, 'AP', 2, 'b'))
    one = state((event, 'Reuters', 3, 'a'))
    claim = state((event + W.CLAIM, 'Reuters', 3, 'a'), (event + W.CLAIM, 'AP', 3, 'b'))
    tele = state((event, 'telegram @a', 3, 'a'), (event, 'telegram @b', 3, 'b'))
    check('%s: two outlets set L5, one outlet does not and the page waits for a second' % event[4:],
          two['on'] and two['level'] == 5 and two['event'] == event[4:] and two['outlets'] == ['AP', 'Reuters']
          and not one['on'] and 'A second outlet is needed' in one['waiting'], (two, one))
    check('%s: the other side alone does not count, and two Telegram channels do not' % event[4:],
          not claim['on'] and 'Only one side says this so far' in claim['waiting'] and not tele['on'], (claim['waiting'], tele['waiting']))
    for end in W._ENDS[event]:
        over = state((event, 'Reuters', 30, 'a'), (event, 'AP', 29, 'b'), (end, 'BBC', 3, 'c'), (end, 'AFP', 2, 'd'))
        again = state((event, 'Reuters', 1, 'a'), (event, 'AP', 1, 'b'), (end, 'BBC', 3, 'c'), (end, 'AFP', 2, 'd'))
        check('%s: two outlets report the end (%s): off. New reports after that: on again' % (event[4:], end), not over['on'] and again['on'], over['reason'])
both = state((W.INVASION, 'Reuters', 3, 'a'), (W.INVASION, 'AP', 2, 'b'), (W.STRIKES, 'BBC', 3, 'c'), (W.STRIKES, 'AFP', 2, 'd'))
check('two events at once: both are named', both['war'] == ['invasion', 'mass_strikes'] and 'new ground' in both['reason'] and '100 or more' in both['reason'], both['reason'])
quiet = state()
check('a week with none of this: the airport result is unchanged', {k: v for k, v in quiet.items() if not k.startswith('war')} == L5.state({}, NOW))

# 3. The whole scan.
A = T.art
today = T.STRIKES + T.ROADS + [
    A('Israel kills Hezbollah military chief in major attack in Lebanon', 'NPR', 5), A("Israel pounds Lebanon's Bekaa after killing top Hezbollah commander", 'Al Jazeera', 4),
    A('القناة 14 العبرية: المؤسسة الأمنية تدرس إمكانية توسيع العمليات البرية في جنوب لبنان', 'An-Nahar (AR)', 3),
    A('IDF says it demolished 5 Hezbollah tunnels deep in its south Lebanon buffer zone', 'Times of Israel', 20)]
r = T.scan(today)
check("today's news: L4, and no event is on or waits", r['theatre_level'] == 4 and not r['l5_rule']['on'] and not r['l5_rule']['waiting'], r['l5_rule'])
EVENTS = {
    'invasion': ('Israeli military launches ground invasion, targets Hezbollah in southern Lebanon', 'Israeli tanks cross the Litani as offensive in Lebanon widens'),
    'war': ('Israel and Hezbollah enter open war', 'Israel declares war on Hezbollah after overnight barrage'),
    'mass_strikes': ('Israeli strikes pummel Lebanon, killing 250 in deadliest day of war', "Lebanon's health ministry says Israeli strikes kill 182"),
    'iran': ('Iranian troops arrive in Lebanon to fight alongside Hezbollah', "Iran's Quds Force launches drones at Israel from Lebanese territory"),
    'beirut': ('Hezbollah gunmen seize large areas of Beirut', 'Street battles in Beirut as rival gunmen clash'),
    'syria': ('Syrian army invades Lebanon', 'Syrian troops storm Lebanese border village, battle Hezbollah fighters'),
}
for event, (a, b) in EVENTS.items():
    r = T.scan(today + [A(a, 'Reuters', 1), A(b, 'BBC', 1)])
    line, keys = r['level_explainer']['sentence'], str(r.get('so_what') or '') + str(r.get('interpretation') or '')
    check('%s on two outlets: the scan reads L5 and says why' % event,
          r['theatre_level'] == 5 and r['l5_rule']['event'] == event and line.startswith('Lebanon is at L5') and W._SAY[W.EVENTS[[e[4:] for e in W.EVENTS].index(event)]][1] in line, line)
    r = T.scan([A(a, 'Reuters', 1), A(b, 'BBC', 1)])
    check('%s in a quiet week: L5 too' % event, r['theatre_level'] == 5, r['theatre_level'])
    r = T.scan(T.ROADS + [A(b, 'BBC', 1)])
    check('%s on one outlet: the rule does not set L5' % event, not r['l5_rule']['on'] and r['l5_rule']['waiting'], r['l5_rule'])

# 4. Whose date is it? Google News can give a story from the spring fighting a date of today.
GOOGLE = 'https://news.google.com/rss/articles/CBMi%d?oc=5'
SPRING = {   # headlines like those of March, April and May 2026, and the date in the outlet's own link
    'invasion': [('Israel expands its ground campaign in southern Lebanon', 'Al-Monitor', 'https://www.al-monitor.com/originals/2026/03/israel-expands-its-ground-campaign-southern-lebanon'),
                 ('Israel expands ground operation beyond Yellow Line in south Lebanon as clashes intensify', 'Internazionale', 'https://www.internazionale.it/ultime-notizie-reuters/2026/05/26/israel-expands-ground-operation')],
    'war': [('Israel and Hezbollah enter open war', 'bne IntelliNews', 'https://www.example.com/2026/03/03/israel-and-hezbollah-enter-open-war'),
            ('Israel declares war on Hezbollah', 'The Example Post', 'https://www.example.org/news/2026/3/2/israel-declares-war')],
    'mass_strikes': [('Israeli strikes pummel Lebanon, killing 250 in deadliest day of war', 'The Jakarta Post', 'https://www.thejakartapost.com/world/2026/04/09/israeli-strikes-pummel-lebanon'),
                     ("Lebanon's health ministry says Israeli strikes kill 182, the highest single-day death toll in the Israel-Hezbollah war", 'WTOP', 'https://wtop.com/news/2026/04/lebanons-health-ministry-says')],
}


def linked(title, source, link, hours=2):
    return dict(A(title, source, hours), url=link)


for event, stories in SPRING.items():
    r = T.scan(today + [linked(t, o, GOOGLE % n, n + 1) for n, (t, o, _) in enumerate(stories)])
    check('%s, spring stories with a new date from Google: L4, and the page says what it waits for' % event,
          r['theatre_level'] == 4 and not r['l5_rule']['on'] and 'Google News gives the dates' in r['l5_rule']['waiting'], (r['theatre_level'], r['l5_rule']['waiting']))
    r = T.scan(today + [linked(t, o, u) for t, o, u in stories])
    check("%s, spring stories with the outlet's own link and a new date: L4, because the date in the link is old" % event,
          r['theatre_level'] == 4 and not r['l5_rule']['on'], r['theatre_level'])
    (t1, o1, _), (t2, o2, _) = stories
    r = T.scan(today + [linked(t1, o1, 'https://a.example/' + NOW.strftime('%Y/%m/%d') + '/x'), linked(t2, o2, GOOGLE % 7)])
    check("%s, one own link and one through Google: L4, waits for one more" % event,
          r['theatre_level'] == 4 and 'one more report' in r['l5_rule']['waiting'], r['l5_rule']['waiting'])
    r = T.scan(today + [linked(t1, o1, 'https://a.example/' + NOW.strftime('%Y/%m/%d') + '/x'), linked(t2, o2, 'https://b.example/story')])
    check("%s, two outlets with their own link of today: L5" % event, r['theatre_level'] == 5 and r['l5_rule']['on'], r['theatre_level'])
for event in ('iran', 'beirut', 'syria'):
    a, b = EVENTS[event]
    r = T.scan(today + [linked(a, 'Reuters', GOOGLE % 1), linked(b, 'BBC', GOOGLE % 2)])
    check('%s, only through Google: L4' % event, r['theatre_level'] == 4 and 'Google News' in r['l5_rule']['waiting'], r['l5_rule']['waiting'])
    r = T.scan(today + [linked(a, 'Reuters', GOOGLE % 1), linked(b, 'BBC', 'https://bbc.example/story')])
    check('%s, one outlet with its own link and one through Google: L5' % event, r['theatre_level'] == 5, r['theatre_level'])

FIGHT = ('Hezbollah gunmen clash with Lebanese army in Beirut suburb', 'Lebanese army exchanges fire with Hezbollah fighters')
r = T.scan(today + [linked(FIGHT[0], 'Reuters', GOOGLE % 1), linked(FIGHT[1], 'BBC', GOOGLE % 2)])
check('armed Hizballah against the army, only through Google: L4 and waits', r['theatre_level'] == 4 and 'Google News' in r['l5_rule']['waiting'], (r['theatre_level'], r['l5_rule']['waiting']))
r = T.scan(today + [linked(FIGHT[0], 'Reuters', GOOGLE % 1), linked(FIGHT[1], 'BBC', 'https://bbc.example/story')])
check('armed Hizballah against the army, one own link: L5', r['theatre_level'] == 5, r['theatre_level'])
STOPS = ('Beirut airport suspends all flights as Hezbollah blockade continues', 'All flights suspended at Beirut airport amid Hezbollah protests')
both_google = [linked(STOPS[0], 'Reuters', GOOGLE % 1, 1), linked(STOPS[1], 'BBC', GOOGLE % 2, 1)]
r = T.scan(T.STRIKES + both_google + T.QLAYAAT)
check('both airports out, Beirut only through Google: L4 and waits', r['theatre_level'] == 4 and 'Google News' in r['l5_rule']['waiting'], (r['theatre_level'], r['l5_rule']['waiting']))
r = T.scan(T.STRIKES + both_google + T.QLAYAAT + [linked('إغلاق مطار بيروت بالكامل', 'Telegram @lebanonnews2', 'https://t.me/lebanonnews2/1', 1)])
check('both airports out, and a Telegram post of now says it too: L5', r['theatre_level'] == 5, (r['theatre_level'], r['l5_rule']['waiting']))
r = T.scan(T.STRIKES + both_google)
check('Beirut alone, only through Google: L4 as before', r['theatre_level'] == 4 and r['l5_rule']['level'] == 4, r['l5_rule']['level'])
PHRASES = ('Ground invasion Lebanon: Israeli army launches ground invasion of Lebanon', 'Hezbollah fires rocket barrage at Israel, over 100 rockets')
for title in PHRASES:
    r = T.scan([linked(title, 'Reuters', GOOGLE % 1), linked(title + ' again', 'BBC', GOOGLE % 2)])
    check('an exact L5 phrase only through Google stays below L5: %s' % title[:40], r['theatre_level'] < 5, r['theatre_level'])
barrage = [('Hezbollah fires barrage of more than 100 rockets at northern Israel', 'Reuters'), ('Hezbollah launches massive rocket barrage at Israel', 'BBC')]
for link, level in ((GOOGLE, 4), ('https://own.example/%d', 5)):
    r = T.scan(today + [linked(t, o, link % n) for n, (t, o) in enumerate(barrage)])
    check('a rocket barrage, %s: L%d' % ('only through Google' if level == 4 else 'own links', level), r['theatre_level'] == level, r['theatre_level'])
one_room = state((W.IRAN, 'Reuters', 5, 'a'), (W.IRAN, 'AP', 4, 'b'), (W.IRAN_LEAVES, 'BBC', 2, 'c'), (W.IRAN_LEAVES, 'AFP', 1, 'd'))
check('the end counts with its own links', not one_room['on'], one_room['on'])
ev = week((W.IRAN, 'Reuters', 5, 'a'), (W.IRAN, 'AP', 4, 'b'), (W.IRAN_LEAVES, 'BBC', 2, 'c'), (W.IRAN_LEAVES, 'AFP', 1, 'd'))
for item in ev[W.IRAN_LEAVES]['5'].values():
    item['url'] = GOOGLE % 3
check('an old end with a new date from Google does not switch the event off', W.state(ev, L5.state(ev, NOW), NOW)['on'])
ev = {}
T.RT.put_evidence(ev, W.IRAN, 5, 'reuters', {'title': 'a', 'url': 'https://reuters.example/a', 'pub': (NOW - timedelta(hours=5)).isoformat()})
T.RT.put_evidence(ev, W.IRAN, 5, 'reuters', {'title': 'a', 'url': GOOGLE % 4, 'pub': (NOW - timedelta(hours=1)).isoformat()})
check("the same outlet through Google later keeps the outlet's own date", L5._own(ev[W.IRAN]['5']['reuters']))

# 5. The boxes on the page agree with the level line.
BOX = {'invasion': 'ground_ops_level', 'syria': 'crossborder_level', 'mass_strikes': 'rockets_level', 'war': 'crossborder_level', 'iran': 'crossborder_level'}
plain = T.scan(today)
for event, (a, b) in EVENTS.items():
    r = T.scan(today + [A(a, 'Reuters', 1), A(b, 'BBC', 1)])
    if event in BOX:
        check('%s: its box shows 5 and Active Conflict' % event, r[BOX[event]] == 5 and r[BOX[event].replace('_level', '_label')] == 'Active Conflict', r[BOX[event]])
    lines = {x['id'] for x in r['interpretation']['red_lines']['triggered']}
    check('%s: the raised box breaks no red line of Hizballah' % event, 'litani_violation' not in lines, lines)
one = T.scan(today + [A(EVENTS['invasion'][0], 'Reuters', 1)])
check('one outlet: the boxes and the score stay as they were', one['ground_ops_level'] < 5 and plain['ground_ops_level'] < 5, one['ground_ops_level'])

# ── 6. The red line on Hizballah south of the Litani needs its own men or weapons there ──
print('\n# the Litani red line')
want, told = None, {}
for line in open(os.path.join(HERE, 'lebanon_litani_headlines.txt'), encoding='utf-8'):
    line = line.strip()
    if line.startswith('# '):
        want = line[2:]
    elif line:
        got = W.read_litani(line, 2026)
        got = 'act' if got == W.LITANI else 'claim' if got else 'none'
        check('%-5s %s' % (want, line[:90]), got == want, got)


def litani(*heads):
    r = T.scan(today + [A(h, o, 1) for h, o in zip(heads, ('Reuters', 'BBC'))])
    line = [x for x in r['interpretation']['red_lines']['triggered'] if x['id'] == 'litani_violation']
    return (line[0]['status'], r['theatre_level']) if line else ('', r['theatre_level'])


THERE = ('Hezbollah fighters return to positions south of the Litani, UNIFIL says', 'Lebanese army seizes Hezbollah weapons depot south of the Litani River')
check('two outlets: broken, and the level stays L4', litani(*THERE) == ('BREACHED', 4), litani(*THERE))
check('one outlet: close, not broken', litani(THERE[0]) == ('APPROACHING', 4), litani(THERE[0]))
check('only Israel says it: close, not broken', litani('IDF says Hezbollah has rebuilt weapons sites south of the Litani', 'Israel strikes Hezbollah launchers south of the Litani River')[0] == 'APPROACHING')
check('Israel crosses the river: nothing', litani('Secret operation near Nabatieh: Israeli army strikes Hezbollah as it crossed the Litani River')[0] == '')

print(fails, 'failed')
sys.exit(1 if fails else 0)
