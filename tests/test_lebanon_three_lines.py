# Three wrong lines of the Lebanon page, Dec 28 to 30 2026: an airport that had reopened, a strike in
# Gaza as a source for Lebanon, and a card with the date of an older story. Headlines are real unless
# the line says "written". No network. Run: python3 -I tests/test_lebanon_three_lines.py
import os, sys
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
sys.dont_write_bytecode = True
import test_lebanon_l5_scan as T
import lebanon_l5_rule as L
import lebanon_weapons_watch as W
import strike_place as S
RT, art, scan = T.RT, T.art, T.scan
fails = 0


def check(name, ok, note=''):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -> %s' % (note,)))


GOOGLE = 'https://news.google.com/rss/articles/x'


def week(*rows):
    """rows: (outlet, day and time in December in UTC, own link?, headline)."""
    ev = {}
    for outlet, at, own, head in rows:
        when = datetime.fromisoformat('2026-12-%s:00+00:00' % at)
        url = 'https://%s.example/a' % ''.join(c for c in outlet.lower() if c.isascii() and c.isalnum()) if own else GOOGLE
        found = L.read(head, '', 2026, outlet, when)
        assert found, head
        for thread, cause, more in found:
            ev.setdefault(thread, {}).setdefault('4', {})[outlet] = dict(
                more, title=head, url=url, pub=when.isoformat(), outlet_name=outlet, cause=cause, own=L.own_date(url, when), now=L.says_now(head))
    return ev


def at(rows, now='28T20:06'):
    return L.state(week(*rows), datetime.fromisoformat('2026-12-%s:00+00:00' % now))


# ── 1. The airport ──────────────────────────────────────────────────────
for want, heads in {
    L.AIRPORT_OPEN: (
        'مطار بيروت يعلن استئناف رحلاته الجوية بعد تعليق حزب الله قطع الطرقات المؤدية إليه', 'مطار بيروت يعلن استئناف عملياته بشكل طبيعي بعد تعليق الرحلات بسبب إغلاق الطرق',
        'مطار بيروت يعلن استئناف رحلاته الجوية بعد ساعات على تعليقها', 'مطار بيروت يستأنف رحلاته بعد تعليق احتجاجات أنصار حزب الله', 'عودة الرحلات إلى مطار بيروت بعد تعليق اعتصام حزب الله وفتح طريق المطار',
        'Beirut Airport Operations Resume After Hezbollah Protests Block Access', 'Beirut Airport Resumes After Protest Blockade: What Emirates Cancellations Mean for Travelers',
        'Beirut airport resumes operations after Hezbollah sit-in forces more than 70 flight cancellations', 'Beirut airport reopens after Hezbollah blockade; Emirates cancels flights, flydubai reports delays'),
    L.ROAD_OPEN: ('Hezbollah suspends longest sit-in after Beirut airport halts flights', 'Beirut airport to resume flights as Hezbollah pauses its road blockade'),
    L.AIRPORT: ('Beirut airport suspends flights for six hours due to road closures', 'Hezbollah Blockade Shuts Down Beirut Airport, Throws Holiday Travel Into Chaos',
                'Beirut airport shuts down for second day as blockade resumes', 'إقفال مطار بيروت مجددا بعد قطع الطرق')}.items():       # the last two are written
    for h in heads:
        got = L.classify(h, '', 2026, 'x', datetime(2026, 12, 28, 14, tzinfo=timezone.utc))
        check('%s: %s' % (want[3:], h), got[0] == want, got)

STOPPED = [('Malay Mail', '27T07:10', False, 'Beirut airport suspends flights as Hezbollah supporters blockade access roads'),
           ('Gulf News', '28T10:20', False, 'Beirut airport suspends flights for six hours due to road closures'),      # late, or with a new date from Google
           ('eNCA', '28T09:40', False, 'Beirut airport suspends Sunday morning flights'),
           ('Archynewsy', '28T11:00', False, 'Beirut Airport Flights Suspended as Hezbollah Protesters Block Roads'),
           ('Live and Lets Fly', '28T13:00', True, 'Hezbollah Blockade Shuts Down Beirut Airport, Throws Holiday Travel Into Chaos')]
OPENED = [('Arabian Business', '27T13:00', True, 'Beirut airport resumes operations after Hezbollah sit-in forces more than 70 flight cancellations'),
          ('Al Mamlaka', '27T09:10', False, 'مطار بيروت يعلن استئناف رحلاته الجوية بعد تعليق حزب الله قطع الطرقات المؤدية إليه')]
QLAYAAT = [('AP', '28T12:00', True, 'Qlayaat airport closed as storm hits northern Lebanon'), ('LBCI', '28T12:30', False, 'إقفال مطار القليعات بسبب العاصفة')]       # written
s = at(STOPPED)
check('no news of a reopening: Beirut is out, L4', s['level'] == 4 and s['beirut'] == 'stopped', s)
s = at(STOPPED + OPENED)
check('Dec 28: five closure stories do not win over the reopening', s['level'] == 0 and s['beirut'] == 'open' and not s['l4_line'], s)
s = at(STOPPED + OPENED, '28T09:00')
check('a quiet week at L3 keeps the line too', 'Flights at Beirut airport resumed on ' in scan([art('Lebanese cabinet meets on the budget in Baabda', 'Naharnet', 5), art('Hezbollah supporters block roads to Beirut airport, flights suspended at Beirut airport', 'Reuters', 30),
      art('Flights resume at Beirut airport', 'Arab News', 8), art('Beirut airport reopens', 'SANA', 9)])['level_explainer']['sentence'])
check('... and for a day the line gives the day of the reopening', s['resumed_line'].startswith('Flights at Beirut airport resumed on Sunday, December 27. ') and s['airport_note'] == s['resumed_line'], s)
s = at(STOPPED + OPENED + QLAYAAT)
check('... with Qlayaat out as well: no false L5', not s['on'] and s['level'] == 0, s)
check('... before the reopening the same reports are L5', at(STOPPED + QLAYAAT)['on'])
s = at(STOPPED + OPENED[:1])
check('one outlet reports the reopening: the closure still counts', s['level'] == 4, s)
s = at(STOPPED + [('Naharnet', '27T09:00', True, 'Beirut airport says flights have resumed')], '28T08:00')        # written
check('the airport itself says it, in one outlet with its own link: open', s['level'] == 0 and 'Naharnet reports that the airport says this.' in s['resumed_line'], s)
check('... with only a date from Google: not enough', at(STOPPED + [('Naharnet', '27T09:00', False, 'Beirut airport says flights have resumed')])['level'] == 4)
# A new closure still counts (all written)
for name, rows in {
    'names Monday': [('Reuters', '28T09:00', False, 'Beirut airport suspends flights Monday as Hezbollah supporters block roads'), ('MTV', '28T09:30', False, 'Beirut airport closed Monday after protesters return')],
    'says again': [('Reuters', '28T09:00', False, 'Beirut airport closed again as protesters return'), ('LBCI', '28T09:30', False, 'إقفال مطار بيروت مجددا بعد قطع الطرق')],
    'has another cause': [('Reuters', '28T09:00', True, 'Beirut airport closed after Israeli strike'), ('MTV', '28T09:30', False, 'All flights halted at Beirut airport after airstrike')]}.items():
    s = at(STOPPED + OPENED + rows)
    check('a new closure that %s: L4 again' % name, s['level'] == 4, s)
    check('... and L5 with Qlayaat out', at(STOPPED + OPENED + rows + QLAYAAT + [('Al Jazeera', '28T12:40', True, 'Beirut airport remains closed today')])['on'], s)
plain = [('Reuters', '30T09:00', True, 'Beirut airport suspends all flights as Hezbollah supporters block roads'), ('Naharnet', '30T09:20', True, 'All flights suspended at Beirut airport amid protests')]
check('three days later, two outlets with their own links and plain words: L4', at(STOPPED + OPENED + plain, '30T12:00')['level'] == 4)
s = at(STOPPED + OPENED + plain[:1], '30T12:00')
check('... one such outlet says nothing', s['level'] == 0 and not s['airport_note'], s)
s = at(OPENED + [('الشرق الأوسط', '29T10:00', False, 'مطار بيروت يعلّق الرحلات صباح الأحد إثر أطول اعتصام لمناصري «حزب الله»')], '30T21:00')
check('Dec 30: the late Asharq Al-Awsat story of Sunday is not on the page any more', s['level'] == 0 and not s['airport_note'] and not s['waiting'], s)
# A new closure is never missed, also when every link comes through Google (all written)
PAIRS = {'strike': ('Israeli strike hits Beirut airport, flights suspended', 'Beirut airport closed after Israeli strike'),
         'fog': ('Beirut airport suspends flights due to fog', 'Beirut airport closed by fog'),
         'plain': ('Beirut airport suspends all flights', 'Beirut airport closed as protesters block roads')}
for day, hour in (('28', 18), ('29', 9), ('30', 9)):
    now = '%sT%02d:30' % (day, hour + 2)
    ql = [('AP', '%sT%02d:10' % (day, hour), True, 'Qlayaat airport closed after Israeli strike'), ('Al Jazeera', '%sT%02d:20' % (day, hour), False, 'Rene Mouawad airport shuts down after Israeli strike')]
    for own in (False, True):
        for name, (one, two) in PAIRS.items():
            new = [('Reuters', '%sT%02d:00' % (day, hour), own, one), ('BBC', '%sT%02d:30' % (day, hour), own, two)]
            s, q = at(STOPPED + OPENED + new, now), at(STOPPED + OPENED + new + ql, now)
            tag = 'Dec %s, %s, %s links' % (day, name, 'own' if own else 'Google')
            if name == 'strike':
                check(tag + ': L4', s['level'] == 4 and 'because of an Israeli strike' in s['l4_line'], s)
                check(tag + ', Qlayaat out: L5 with an own link, else it waits for one', q['on'] if own else not q['on'] and "outlet's own link" in q['waiting'] and 'an Israeli strike' in q['waiting'], q)
            elif name == 'fog':
                check(tag + ': named, and no level', s['level'] == 0 and 'because of bad weather' in s['other_cause'], s)
            elif own:       # more than 12 hours after the last news of the reopening
                check(tag + ': L4, and L5 with Qlayaat out', s['level'] == 4 and q['on'], (s, q))
            else:
                check(tag + ': no level, and the page says that it cannot tell', s['level'] == 0 and 'BBC' in s['airport_note'] and 'cannot tell yet whether this is a new closure' in s['airport_note'], s)
                check(tag + ', Qlayaat out: no L5 yet, and the L5 watch says it', not q['on'] and 'cannot tell yet' in q['waiting'] and q['waiting'].startswith('Qlayaat airport') and 'goes up to L5 when' in q['waiting'], q)
s = at(STOPPED + OPENED + [('Reuters', '29T09:00', False, PAIRS['strike'][1])], '29T11:30')
check('one outlet through Google reports a strike on the airport: named, waits for a second', s['level'] == 0 and 'Reuters reports this' in s['airport_note'] and 'A second outlet is needed.' in s['airport_note'], s)
DEC27 = [('Metro', '28T18:00', False, 'Beirut airport suspends flights as Israeli strike kills Hezbollah chief'), ('Express', '28T18:30', False, 'Flights suspended at Beirut airport after Israeli strike kills Hezbollah commander')]
s = at(STOPPED + OPENED + DEC27, '28T20:06')
check('late stories of the strike that killed the military chief are no strike on the airport', s['level'] == 0 and s['beirut'] == 'open', s)
check('... and no L5 with Qlayaat out', not at(STOPPED + OPENED + DEC27 + QLAYAAT, '28T20:06')['on'])
r = scan([art('Lebanese cabinet meets on the budget in Baabda', 'Naharnet', 5)] + [art(h, o, t) for o, t, h in (('Arab News', 40, 'Flights resume at Beirut airport'), ('SANA', 41, 'Beirut airport reopens'))]
         + [dict(art(h, o, 1), url=GOOGLE) for o, h in zip(('Reuters', 'BBC'), PAIRS['plain'])])
check('the whole scan: the level line and the page say it too', 'cannot tell yet' in r['level_explainer']['sentence'] and any('cannot tell yet' in k for k in r['interpretation']['so_what']['key_indicators']), (r['level_explainer']['sentence'], r['l5_rule']))

kept = RT.merge_week_evidence({}, week(*STOPPED + OPENED), datetime(2027, 1, 4, 8, tzinfo=timezone.utc))
check('Jan 4: the reopening is still kept when late closure stories are', L.AIRPORT in kept and len(kept.get(L.AIRPORT_OPEN, {}).get('4', {})) == 2 and L.state(kept, datetime(2027, 1, 4, 8, tzinfo=timezone.utc))['level'] == 0, kept)

# ── 2. A strike in Gaza is no source for Lebanon ────────────────────────
for line in open(os.path.join(HERE, 'strike_place_headlines.txt'), encoding='utf-8'):
    if line.strip() and line[0] != '#':
        want, head = [x.strip() for x in line.split('|', 1)]
        k = RT.kinetic_event(head.lower())
        check('%s: %s' % (want, head), S.elsewhere_only(head) == (want == 'away') and (want == 'leb' or k[1] != 'israeli_strike' and RT.score_vectors(head.lower(), head=head.lower())['rockets'][0] < 3), k)
QUIET = [art('Lebanese cabinet meets on the budget in Baabda', 'Naharnet', 5), art('Lebanon parliament sets date for budget vote', 'LBCI', 5)]
GAZA = [art('Protests in Beirut intensify and Israeli strikes kill 3 in Gaza, and other Mideast news', 'wzid.com', 1), art('Beirut protests grow; Israeli strikes kill 5 in Gaza', 'AP', 1)]
REAL = [art('Israeli air strike near Beirut kills Hezbollah military chief', 'Morning Star', 3), art('Israel Kills Hezbollah Chief of Staff Bilal Abu Issa in Strike Near Beirut', 'Latin Times', 4)]
r = scan(QUIET + GAZA)
check('two outlets on Gaza: Lebanon stays at L3 and no strike is told', r['theatre_level'] == 3 and 'struck' not in r['level_explainer']['sentence'] and 'wzid' not in r['level_explainer']['sentence'], r['level_explainer']['sentence'])
r = scan(QUIET + GAZA + REAL)
check('real strikes too: L4, and no Gaza story among the sources', r['theatre_level'] == 4 and not any('Gaza' in e['title'] for e in r['level_evidence']), r['level_evidence'])
check('a kept Gaza story leaves the store', RT._misread({'title': GAZA[0]['title'], 'kind': 'israeli_strike'}) and not RT._misread({'title': REAL[0]['title'], 'kind': 'israeli_strike'}))

# "The attack launched by the Israeli enemy" was read as an attack by Hizballah (Al-Manar, Dec 29).
MANAR = 'Iranian Parliament Speaker Mohammad Bagher Ghalibaf: We congratulate Lebanon and Hezbollah on the martyrdom of Commander Mohammad Ali Sharaf in the attack launched by the Israeli enemy'
check('an attack launched BY Israel is not Hizballah\'s', RT.kinetic_event(MANAR.lower())[1] is None, RT.kinetic_event(MANAR.lower()))
check('... and the kept story, cut at 160 characters, leaves the store', RT._misread({'title': MANAR[:160], 'kind': 'hizballah_attack'}))
for h in ('Hezbollah fires rockets at northern Israel after attack launched by Israel', 'Hezbollah claims attack on Israeli troops in south Lebanon', 'Hezbollah fires rockets at Israel after strikes on Gaza kill 20'):      # written
    check('... a real attack still counts: %s' % h, RT.kinetic_event(h.lower())[1] == 'hizballah_attack')

# The level line names only the places that were struck, and no strike on Beirut that Israel denied.
LORIENT = 'Israeli strikes hit Aley and Bekaa districts, kill Hezbollah military chief; road blockades disrupt Beirut airport: Everything you need to know this Monday'
check('"disrupt Beirut airport" is no strike on Beirut', RT.kinetic_event(LORIENT.lower()) == (4, 'israeli_strike', ['aley', 'bekaa']), RT.kinetic_event(LORIENT.lower()))


def item(outlet, at_, title):
    return {outlet: {'title': title, 'kind': 'israeli_strike', 'pub': '2026-12-%s:00+00:00' % at_, 'outlet_name': outlet, 'places': RT.kinetic_event(title.lower())[2]}}


CARD = {'events': [{'area': "Beirut's southern suburbs", 'first_seen': '2026-12-27T22:20:00+00:00', 'claims': [{'claim': 'not_strike', 'who': 'Israel'}]}]}
fresh = item('Hindustan Times', '28T00:04', "Fresh Israeli strikes reported in Beirut day after Hezbollah commander's killing")
sure = dict(item("L'Orient Today", '28T07:14', LORIENT), **item('Naharnet', '30T15:02', "Israel strikes bus carrying 'Hezbollah weapons' near Tripoli"))
line = lambda ev_, card_: RT.lebanon_reason(4, RT.without_disputed_strikes({'v:rockets': {'4': ev_}}, card_))['sentence']
check('... the first reports of the Dec 28 blasts as strikes are not in the line', 'Beirut' not in line(dict(fresh, **sure), CARD) and 'Hindustan' not in line(dict(fresh, **sure), CARD), line(dict(fresh, **sure), CARD))
check('... with no denial they are', 'Beirut' in line(dict(fresh, **sure), {'events': []}))
check('... the killing near Beirut two days before stays', 'Morning Star' in line(dict(item('Morning Star', '28T03:00', 'Israeli air strike near Beirut kills Hezbollah military chief'), **sure), CARD))

# ── 3. The card has the date of the event ───────────────────────────────


def rep(at_, outlet, head, own=True):
    return W.report(head, 'https://%s.example/a' % outlet.replace(' ', '').lower() if own else GOOGLE, datetime.fromisoformat('2026-12-%s:00+00:00' % at_), outlet.lower(), outlet)


NIGHT = [rep('27T22:20', 'Reuters', "Blasts rock Beirut's southern suburbs, large fire seen"), rep('27T22:45', 'Naharnet', 'Three explosions heard in Hezbollah stronghold in south Beirut'),
         rep('28T00:30', 'Business Standard', 'Israel denies strike on Beirut suburbs after fire triggers explosions'), rep('28T09:00', 'i24NEWS', "Israeli army says did not conduct 'any strikes overnight' in Beirut"),
         rep('29T16:30', 'Asharq Al-Awsat', 'Hezbollah Bars Lebanese Authorities From Inspecting Beirut Blast Site')]
OLDER = rep('23T13:11', 'Lebanon24', "Explosion heard in Beirut's southern suburbs, cause unknown")       # written: the title of the real one was not kept
NOW = datetime(2026, 12, 30, 9, tzinfo=timezone.utc)
card = W.state(W.keep([], NIGHT + [OLDER], NOW), NOW)
ev = card['events'][0]
check('an older story does not join: the card starts on Dec 28', ev['first_report'][:10] == '2026-12-28' and ev['first_seen'].startswith('2026-12-27T22:20') and ev['outlets'] == 5, ev)
check('... for a reader in Washington and one in Beirut', {(datetime.fromisoformat(ev['first_report']) + timedelta(hours=h)).day for h in (-8, -5, 0, 2, 9)} == {28}, ev['first_report'])
first = W.state(W.keep([], NIGHT[:4], NOW), datetime(2026, 12, 28, 1, tzinfo=timezone.utc))
check('... on the first night the card does not end before it starts', all(e['last_report'] >= e['first_report'] for e in first.get('events', [])), first)
two = W.state(W.keep([], [rep('26T10:00', 'Reuters', 'Explosion in Beirut suburb was at Hezbollah arms depot, source says'), rep('26T11:00', 'LBCI', 'Explosion at weapons depot in Beirut suburb')] + NIGHT, NOW), NOW)      # written
check('an earlier event that two outlets carry is not thrown away', two['events'][0]['first_report'][:10] == '2026-12-26', two['events'][0]['first_report'])
says = {c['claim']: c for c in W.state(W.keep([], NIGHT + [rep('28T18:45', 'wzid.com', GAZA[0]['title']), rep('28T22:00', 'Al Akhbar', 'انفجارات حي ماضي: خطر المستودعات يضاهي رعب الغارات'),
                                                             rep('28T18:54', 'Al Khaleej', 'انفجارات تهزّ الضاحية الجنوبية لبيروت واستبعاد القصف الإسرائيلي')], NOW), NOW)['events'][0]['claims']}
check('nothing is listed under "It was an Israeli strike"', 'strike' not in says, says.get('strike'))

print('%d failed' % fails)
sys.exit(1 if fails else 0)
