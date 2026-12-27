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

print(fails, 'failed')
sys.exit(1 if fails else 0)
