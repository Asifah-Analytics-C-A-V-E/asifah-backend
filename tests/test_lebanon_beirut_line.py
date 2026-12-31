# Three faults on the Lebanon page, Dec 30 2026: "Israel struck targets in Beirut" for strikes south of
# Beirut and for blasts that Israel denied, Hizballah's rejection of an Israeli claim read as its attack,
# and a card whose first reports drop out. Headlines are written unless a line says "real".
# No network. Run: python3 -I tests/test_lebanon_beirut_line.py
import os, sys
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
sys.dont_write_bytecode = True
import test_lebanon_l5_scan as T
import lebanon_weapons_watch as W
RT, art, scan = T.RT, T.art, T.scan
fails = 0


def check(name, ok, note=''):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -> %s' % (note,)))


def day(text):
    return datetime.fromisoformat('2026-%s:00+00:00' % text) if text[:2] == '12' else datetime.fromisoformat('2027-%s:00+00:00' % text)


# ── 1. What Hizballah rejects or condemns is not its attack ─────────────
for h in ("Hezbollah rejects Israel's claims strike targeted arms",      # real, Daily Sabah
          'Hezbollah rejects Israeli allegations of rocket fire', "Hezbollah dismisses Israel's claims strike hit rockets at depot", 'Hezbollah condemns Israeli drone attack on bus near Tripoli',
          'Hezbollah denies firing rockets at Israel', 'Hezbollah denies role in rocket attack on Israel', "Hezbollah: Israel's claims strike hit weapons are false", 'Hezbollah slams Israeli attack on bus, says it carried civilians',
          'حزب الله ينفي مزاعم إسرائيل: الحافلة لم تحمل صواريخ', 'حزب الله يدين الغارة الإسرائيلية على حافلة قرب طرابلس', 'חיזבאללה מגנה את התקיפה הישראלית ליד טריפולי'):
    check('no attack: %s' % h, RT.kinetic_event(h.lower())[1] != 'hizballah_attack', RT.kinetic_event(h.lower()))
    check('... and a kept one leaves the store', RT._misread({'title': h, 'kind': 'hizballah_attack'}))
for h in ('Hezbollah rejects ceasefire, launches drones at northern Israel', 'Hezbollah condemns strike and fires rockets at Kiryat Shmona', 'Hezbollah rejects Israeli claims and launches rockets at Haifa, Israel',
          'Hezbollah claims strike on Israeli base in Galilee', 'Hezbollah claims drone attack on Israeli troops in south Lebanon', 'Hezbollah attacks Israeli base with drones',
          'Hezbollah fires rockets at Israel after rejecting truce', 'حزب الله يستنكر العدوان الإسرائيلي ويطلق صواريخ على إسرائيل'):
    check('an attack: %s' % h, RT.kinetic_event(h.lower())[1] == 'hizballah_attack', RT.kinetic_event(h.lower()))
    check('... and a kept one stays', not RT._misread({'title': h, 'kind': 'hizballah_attack'}))

# ── 2. Beirut is named only when Beirut was struck ──────────────────────
for want, heads in {False: ('Israel strikes south of Beirut: What’s at stake in this escalation', 'Israeli army strikes apartment south of Beirut, says it targeted Hezbollah official',      # both real, L'Orient Today
                            'Israeli strike 15 km from Beirut kills Hezbollah commander', 'Israeli air strike near Beirut kills Hezbollah military chief', 'Israeli strike just outside Beirut hits Hezbollah site', 'غارة إسرائيلية قرب بيروت تستهدف قياديا في حزب الله'),
                    True: ('BREAKING: Israeli airstrikes in Dahye, southern Beirut', "Israeli strike hits Beirut's southern suburbs", 'Israel strikes Hezbollah commander in Beirut suburb', 'Israeli strike on south Beirut kills four',
                           'Israel strikes Beirut and a village south of Beirut', 'غارة إسرائيلية على الضاحية الجنوبية لبيروت', 'Israeli strike on central Beirut kills 12')}.items():
    for h in heads:
        level, kind, places = RT.kinetic_event(h.lower())
        check('%s: %s' % ('Beirut' if want else 'not Beirut', h), kind == 'israeli_strike' and level == 4 and ('beirut' in places) == want, (level, kind, places))

for want, heads in {True: ('Israeli strike near Beirut airport kills 3', "Israeli strike near Beirut's southern suburbs", 'Israeli strike close to Beirut port', 'Israeli drone strike outside Beirut airport', 'غارة إسرائيلية قرب مطار بيروت', 'Israeli strike on Haret Hreik', 'Israeli strike hits Dahieh'),
                    False: ('Israeli strike south of Beirut airport kills 3', 'Israeli strike near Beirut kills 3')}.items():
    for h in heads:
        k = RT.kinetic_event(h.lower())
        check('%s: %s' % ('Beirut' if want else 'not Beirut', h), k[1] == 'israeli_strike' and ('beirut' in k[2]) == want, k)
for place, heads in {'tripoli': ('Israeli Air Force Targets Hezbollah Weapons Shipment in Rare Strike on Tripoli', 'Israeli drone hits car in Tripoli', 'غارة إسرائيلية على حافلة في طرابلس'), 'zahle': ('Israel launches air raid on Zahle',), 'aley': ('Israeli strike hits Aley apartment',),
                     'north lebanon': ("Israel strikes bus carrying 'Hezbollah weapons' near Tripoli", 'IDF strikes bus smuggling Hezbollah weapons between Syria, Lebanon near Tripoli', 'غارة إسرائيلية على حافلة قرب طرابلس', 'Drone strikes bus in N. Lebanon, Israel says targeted Hezbollah arms shipment', 'Israeli air strike kills two in northern Lebanon'), 'akkar': ('Israeli strike in Akkar',), 'arsal': ('Israeli warplanes strike Arsal',)}.items():
    for h in heads:
        check('%s: %s' % (place, h), RT.kinetic_event(h.lower())[1:] == ('israeli_strike', [place]), RT.kinetic_event(h.lower()))
check('Bint Jbeil is not Jbeil', RT.kinetic_event('israeli strike hits bint jbeil')[2] == ['bint jbeil'] and RT.kinetic_event('غارة إسرائيلية على بنت جبيل')[2] == ['bint jbeil'])
for h in ('Israel strikes Hamas office in Tripoli, Libya', 'Clashes in Tripoli kill three in Libya', 'Protest in Tripoli over Israeli attacks', 'Hezbollah supporters fire at army in Tripoli'):
    check('nothing: %s' % h, RT.kinetic_event(h.lower())[1] is None, RT.kinetic_event(h.lower()))
check('every place has a name for the page', all(k in RT._PLACE_NAMES for _, k in RT._PLACE_KEYS), [k for _, k in RT._PLACE_KEYS if k not in RT._PLACE_NAMES])

# ── 2b. Acts that were read as nothing, and words that are no act ───────
STRIKE, ATTACK = 'israeli_strike', 'hizballah_attack'
for want, heads in {
    STRIKE: ('Israel bombs building in central Beirut', 'IDF bombs Hezbollah depot in Bekaa', 'Israeli jets pound Tyre', 'Israel targets Hezbollah commander in Beirut', 'Israeli warplanes attack Hezbollah positions near Baalbek'),
    ATTACK: ('Hezbollah blasts Israeli tank with missile near Metula', 'Hezbollah blasts northern Israel with rockets', 'Hezbollah rejects truce and fires rockets at Haifa', 'Israeli claims aside, Hezbollah launches drones at Nahariya',
             'Hezbollah pounds Haifa with rockets', 'Hezbollah fires dozens of drones at Israeli troops', 'حزب الله يطلق صواريخ على حيفا', 'חיזבאללה שיגר רקטות לחיפה'),
    None: ("Hezbollah blasts Israel's claims on missiles", 'Hezbollah blasts Israel with harsh words after rocket attack', 'Hezbollah has not fired rockets at Haifa since November', 'Hezbollah has not launched drones at Israel', 'Hezbollah ready to fire rockets at Haifa, officials say',
           'Hezbollah commander who fired rockets at Haifa dies', 'Israel says Hezbollah launched drones at Nahariya', 'Hezbollah launches campaign against Israeli goods', 'Israel bombs Gaza school, Hezbollah condemns attack',
           'Israeli army bombs found in south Lebanon field', 'Israel bombs Syrian army site near Damascus', 'Israel targets Hezbollah funding with new sanctions', 'Israel targets Hezbollah sites in cyber operation', 'Israeli minister visits Haifa as Hezbollah launches recruitment drive')}.items():
    for h in heads:
        check('%s: %s' % (want, h), RT.kinetic_event(h.lower())[1] == want, RT.kinetic_event(h.lower()))
for h in ('Hezbollah blasts Israel over strike', 'Hezbollah blasts Israeli army after rocket depot strike', 'Hezbollah and Israel trade fire as strikes hit Tyre'):
    check('no attack by Hizballah: %s' % h, RT.kinetic_event(h.lower())[1] != ATTACK, RT.kinetic_event(h.lower()))

def item(outlet, at, title, old=None):
    a = {'title': title, 'url': 'https://%s.example/a' % outlet.lower().replace(' ', ''), 'publishedAt': day(at).isoformat(), 'source': outlet}
    _, kind, places = RT.kinetic_event(title.lower())
    ev = {'v:rockets': {'4': {outlet: dict(old)}}} if old else {}
    RT.put_evidence(ev, 'v:rockets', 4, outlet, RT._evidence_item(a, outlet, kind, places))
    return ev['v:rockets']['4'][outlet]


DENIED = [{'claim': 'not_strike', 'who': 'Israel'}]
CARD = {'events': [{'area': "Beirut's southern suburbs", 'first_seen': '2026-12-27T22:20:00+00:00', 'first_report': '2026-12-28T10:00:00+00:00', 'claims': DENIED}]}
LATE = {'events': [dict(CARD['events'][0], first_seen='2026-12-28T19:28:24+00:00')]}       # as the live card had it on Dec 30
SPEC, HT = ('12-27T23:31', 'BREAKING: Israeli airstrikes in Dahye, southern Beirut'), ('12-28T00:04', "Fresh Israeli strikes reported in Beirut day after Hezbollah commander's killing")      # real
BUS = ('12-30T15:02', "Israel strikes bus carrying 'Hezbollah weapons' near Tripoli")      # real
base = {'Naharnet': item('Naharnet', *BUS), "L'Orient Today": item("L'Orient Today", '12-28T07:14', 'Israeli strikes hit Aley and Bekaa districts, kill Hezbollah military chief; road blockades disrupt Beirut airport')}


def line(ev, card):
    return RT.lebanon_reason(4, RT.without_disputed_strikes({'v:rockets': {'4': dict(base, **ev)}}, card))['sentence']


for name, card in (('the first reports kept', CARD), ('the first reports gone', LATE)):
    got = line({'Spectator': item('Spectator', *SPEC), 'HT': item('HT', *HT)}, card)
    check('%s: strikes that Israel denied are not in the line' % name, 'Beirut' not in got and 'the Bekaa' in got, got)
    got = line({'HT': item('HT', *BUS, old=item('HT', *HT))}, card)
    check('... nor when the outlet has a newer report from another place', 'Beirut' not in got, got)
    got = line({'HT': item('HT', '12-30T18:00', 'Israeli strike hits Beirut, says IDF', old=item('HT', *HT))}, card)
    check('... a real strike on Beirut after that night is told', 'Beirut' in got, got)
    got = line({'HT': item('HT', '12-31T09:00', 'Israeli strike hits Bekaa village', old=item('HT', '12-30T18:00', 'Israeli strike hits Beirut, says IDF'))}, card)
    check('... also when the outlet has a newer report from another place', 'Beirut' in got, got)
check('with no denial the first reports stay', 'Beirut' in line({'HT': item('HT', *HT)}, {'events': []}))
old = {'v:rockets': {'4': {'x': {'title': BUS[1], 'kind': 'israeli_strike', 'pub': day(BUS[0]).isoformat(), 'places': ['beirut', 'bekaa']}, 'y': {'title': 'Israeli strike hits Beirut suburb', 'kind': 'israeli_strike', 'pub': day(BUS[0]).isoformat(), 'places': ['beirut']}}}}
got = RT.drop_misread_attacks(old)['v:rockets']['4']
check('kept reports of the old version: places are read again', 'beirut' not in got['x']['places'] and got['y']['places'] == ['beirut'] and got['y']['where'], got)

QUIET = [art('Lebanese cabinet meets on the budget in Baabda', 'Naharnet', 5), art('Lebanon parliament sets date for budget vote', 'LBCI', 5)]
r = scan(QUIET + [art("Hezbollah rejects Israel's claims strike targeted arms", 'Daily Sabah', 2), art("Hezbollah rejects Israel's claims strike targeted weapons", 'TRT World', 3)])
check('the whole scan: two rejections are no attack, and L3 stays', 'hizballah_attack' not in r['who_acted'] and r['theatre_level'] == 3 and r['interpretation']['red_lines']['breached_count'] == 0, (r['who_acted'], r['theatre_level']))
r = scan(QUIET + [art('Hezbollah launches rockets at northern Israel', 'Reuters', 2), art('Hezbollah rockets hit Kiryat Shmona, Israel says', 'AP', 3)])
check('... two reports of a real attack are one', r['who_acted']['hizballah_attack']['outlets'] == 2 and r['theatre_level'] == 4 and 'Hizballah attacked Israel this week' in r['level_explainer']['sentence'], r['who_acted'])
r = scan(QUIET + [art('Israel bombs building in central Beirut', 'Reuters', 2), art('Israeli army bombs central Beirut', 'AP', 3)])
check('... "bombs" in Beirut from two outlets is L4', r['theatre_level'] == 4 and 'struck targets in Beirut' in r['level_explainer']['sentence'], (r['theatre_level'], r['level_explainer']['sentence']))
r = scan(QUIET + [art("Israel strikes bus carrying 'Hezbollah weapons' near Tripoli", 'Naharnet', 2), art('IDF strikes Hezbollah weapons bus near Tripoli', 'AP', 3), art('Israeli strike hits Hezbollah bus in Tripoli', 'BBC', 3), art('Israel strikes Hezbollah target in Beirut', 'DW', 60)])
check('... Beirut is named first, and then the strike in the north, with what was hit', 'struck targets in Beirut this week. Israel struck a bus in the Tripoli area, in north Lebanon, on ' in r['level_explainer']['sentence'], r['level_explainer']['sentence'])
r = scan(QUIET + [art('Israel bombs building in central Beirut', 'Reuters', 2)])
check('... from one outlet it moves no level', r['theatre_level'] == 3, r['theatre_level'])
for h in ('Hezbollah blasts Israeli tank with missile near Metula', 'Hezbollah blasts northern Israel with rockets', 'Hezbollah rejects truce and fires rockets at Haifa', 'Israeli claims aside, Hezbollah launches drones at Nahariya'):
    r = scan(QUIET + [art(h, 'Reuters', 2), art(h + ', army says', 'AP', 3)])
    check('... two outlets, the page says it: %s' % h, r['who_acted']['hizballah_attack']['outlets'] == 2 and 'Hizballah attacked Israel this week' in r['level_explainer']['sentence'], r['level_explainer']['sentence'])
r = scan(QUIET + [art('Israeli army strikes apartment south of Beirut, says it targeted Hezbollah official', "L'Orient Today", 2), art('Israel strikes Hezbollah commander south of Beirut', 'AP', 3)])
check('... strikes south of Beirut are L4 and do not say "in Beirut"', r['theatre_level'] == 4 and 'in Beirut' not in r['level_explainer']['sentence'], r['level_explainer']['sentence'])
r = scan(QUIET + [art('Israeli strike hits Hezbollah target in Beirut', 'Reuters', 2), art("Israel strikes Beirut's southern suburbs", 'AP', 3)])
check('... strikes in Beirut say Beirut', r['theatre_level'] == 4 and 'struck targets in Beirut' in r['level_explainer']['sentence'], r['level_explainer']['sentence'])


# ── 3. The card keeps its start date and its claims ─────────────────────
def rep(at, outlet, head):
    return W.report(head, 'https://%s.example/a' % outlet.replace(' ', '').lower(), day(at), outlet.lower(), outlet)


FIRST = [rep('12-27T22:20', 'Reuters', "Blasts rock Beirut's southern suburbs, large fire seen"), rep('12-27T22:45', 'Naharnet', 'Three explosions heard in Hezbollah stronghold in south Beirut'),
         rep('12-28T00:30', 'Business Standard', 'Israel denies strike on Beirut suburbs after fire triggers explosions'), rep('12-28T09:00', 'i24NEWS', "Israeli army says did not conduct 'any strikes overnight' in Beirut"),
         rep('12-29T16:30', 'Asharq Al-Awsat', 'Hezbollah Bars Lebanese Authorities From Inspecting Beirut Blast Site')]
start = datetime(2026, 12, 28, 6, tzinfo=timezone.utc)


def later(n):
    """Fifteen new reports every six hours: more than the store holds after four days."""
    now = start + timedelta(hours=6 * n)
    return [rep_ for rep_ in [W.report("Hezbollah bars army from Beirut blast site, day %d" % n, 'https://p%d.example/a' % (n % 3), now - timedelta(minutes=30), 'p%d' % (n % 3), 'Paper %d' % (n % 3))] if n % 9 != 5] + [r for r in (W.report("Beirut blast: day %d, question %d about explosion in Beirut's southern suburbs" % (n, k), 'https://o%d.example/a' % k, now - timedelta(hours=1, minutes=k), 'o%d' % k, 'Outlet %d' % k) for k in range(15)) if r]


def run(scans, seed, known):
    W.KNOWN_STARTS, saved = known, W.KNOWN_STARTS
    kept, starts, seen = [], seed, []
    for n in range(scans):
        now = start + timedelta(hours=6 * n)
        kept = W.keep(kept, [r for r in FIRST if W._when(r) <= now and n < 8] + later(n), now)
        card = W.state(kept, now, starts)
        starts = W.remember(starts, card, now)
        seen.append((card.get('first_report', '')[:10], len(kept), {c['claim']: c['who'] for c in (card.get('events') or [{}])[0].get('claims', [])}, now))
    W.KNOWN_STARTS = saved
    return seen


seen = run(48, None, {})
check('the store fills up', max(n for _, n, _, _ in seen) == W.MOST_KEPT, [n for _, n, _, _ in seen][-1])
check('twelve days of reports: the card starts on Dec 28 in every scan', {d for d, _, _, _ in seen[1:]} == {'2026-12-28'}, sorted({d for d, _, _, _ in seen}))
check("... and Israel's denial stays for its seven days", all(c.get('not_strike') == 'Israel' for _, _, c, now in seen[1:] if now < day('01-04T06:00')), [now for _, _, c, now in seen if 'not_strike' not in c][:3])
many = W.keep([], [rep('12-29T%02d:%02d' % (k // 60, k % 60), 'Paper %d' % k, "Blast in Beirut's southern suburbs: report %d" % k) for k in range(400)] + FIRST, day('12-30T06:00'))
check('a card that was off for one scan has its start again', W.remember({'beirut': {'first': 'a', 'last': '2026-12-30T01:00:00+00:00'}}, {'on': False}, day('01-01T00:00')) == {'beirut': {'first': 'a', 'last': '2026-12-30T01:00:00+00:00'}} and W.remember({'beirut': {'first': 'a', 'last': '2026-12-20T01:00:00+00:00'}}, {}, day('01-01T00:00')) == {})
check('over the limit: first reports and denials stay, and no more than the limit', len(many) == W.MOST_KEPT and all(f in many for f in FIRST), len(many))

LIVE = [rep('12-28T19:28', 'Kan', "Explosion in Beirut's southern suburbs: Hezbollah keeps army from site"), rep('12-29T01:45', 'Ya Libnan', 'Army engineers inspecting the site of explosions at Hezbollah stronghold in Beirut'),
        rep('12-29T16:30', 'Asharq Al-Awsat', 'Hezbollah Bars Lebanese Authorities From Inspecting Beirut Blast Site'), rep('12-30T12:00', 'Naharnet', "Hezbollah suspects Israeli 'sabotage' behind south Beirut blasts")]
for name, rows in (('as it is now', LIVE), ('when the reports of Dec 28 are gone too', LIVE[1:]), ('when only those of Dec 30 are left', LIVE[3:] + [rep('12-30T13:00', 'Kan', 'Hezbollah kept army from Beirut blast site for two days')])):
    card = W.state(W.keep([], rows, day('12-31T06:00')), day('12-31T06:00'))
    check('the live store, %s: Dec 28' % name, card.get('first_report', '')[:10] == '2026-12-28', card.get('first_report'))
new = [rep('01-12T10:00', 'Reuters', "Explosion in Beirut's southern suburbs at Hezbollah weapons depot, source says"), rep('01-12T10:30', 'AP', "Blast at arms depot in Beirut's southern suburbs"), rep('01-12T11:00', 'LBCI', 'Hezbollah blocks army from Beirut blast site')]
card = W.state(W.keep([], new, day('01-12T12:00')), day('01-12T12:00'))
check('a new event in January has its own date', card['first_report'][:10] == '2027-01-12', card['first_report'])
card = W.state(W.keep([], new, day('01-12T12:00')), day('01-12T12:00'), {'beirut': {'first': '2026-12-27T22:20:00+00:00', 'last': '2027-01-09T10:00:00+00:00'}})
check('... also when the store remembers the old one', card['first_report'][:10] == '2027-01-12', card['first_report'])
gone = [rep('01-02T10:00', 'Kan', 'Hezbollah kept army from Beirut blast site for two days')] + [rep('01-%s' % x[0], x[1], x[2]) for x in (('05T10:00', 'Reuters', "Explosion in Beirut's southern suburbs at Hezbollah weapons depot, source says"), ('05T10:20', 'AP', "Blast at arms depot in Beirut's southern suburbs"),
        ('05T10:30', 'BBC', "Explosion rocks Beirut's southern suburbs"), ('05T10:40', 'DW', "Explosion in Beirut's southern suburbs"), ('05T10:50', 'CNN', "Large explosion in Beirut's southern suburbs"), ('05T11:00', 'LBCI', 'Hezbollah blocks army from Beirut blast site'))]
card = W.state(W.keep([], gone, day('01-05T12:00')), day('01-05T12:00'), {'beirut': {'first': '2026-12-27T22:20:00+00:00', 'last': '2027-01-05T10:20:00+00:00'}})
check('... and when a late story of the old event is still kept', card['first_report'][:10] == '2027-01-05', card['first_report'])

print('%d failed' % fails)
sys.exit(1 if fails else 0)
