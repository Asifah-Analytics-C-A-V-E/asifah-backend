# The level line of Dec 31 2026 still said "Israel struck targets in Beirut". The strike of Dec 26 was in a town
# south of Beirut. Most outlets wrote "near Beirut", and one "strike on Beirut" was enough for the line.
# Also: three kinds of report that the card of the Dec 28 blasts must not count, and ":443" in an outlet's name.
# No network. Run: python3 -I tests/test_lebanon_near_beirut.py
import os, sys
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
sys.dont_write_bytecode = True
import test_lebanon_l5_scan as T
import lebanon_weapons_watch as W
RT = T.RT
fails = 0


def check(name, ok, note=''):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -> %s' % (note,)))


def when(text):
    return datetime.fromisoformat(('2026-' if text[:2] == '12' else '2027-') + text + ':00+00:00')


def put(ev, outlet, at, title):
    kind, places = RT.kinetic_event(title.lower())[1:]
    if kind:
        a = {'title': title, 'url': 'https://%s/x' % outlet.lower(), 'publishedAt': when(at).isoformat(), 'source': outlet}
        RT.put_evidence(ev, 'v:rockets', 4, outlet.lower(), RT._evidence_item(a, outlet, kind, places))


def line(rows, card=None):
    ev = {}
    for r in rows:
        put(ev, *r)
    return RT.lebanon_reason(4, RT.without_disputed_strikes(ev, card or {'events': []}))['sentence']


CARD = {'events': [{'area': "Beirut's southern suburbs", 'first_seen': '2026-12-27T22:20:00+00:00', 'first_report': '2026-12-28T10:00:00+00:00',
                    'claims': [{'claim': 'not_strike', 'who': 'Israel'}]}]}
NEAR = [('wjla.com', '12-26T22:00', 'Israel strikes Hezbollah commander near Beirut in closest attack since June ceasefire'),       # real headlines
        ('Al Jazeera', '12-27T06:00', 'Israeli strike kills Hezbollah’s chief of staff near Beirut'),
        ("L'Orient Today", '12-26T21:50', 'Israel strikes south of Beirut: What’s at stake in this escalation'),
        ('The Defense Post', '12-27T09:00', 'Hezbollah Confirms Its Military Chief Was Killed in Israeli Strike Near Beirut'),
        ('Times of Israel', '12-26T20:30', 'IDF: Hezbollah military chief was target of Beirut-area strike, was likely killed')]
IN = [('siasat.com', '12-27T10:00', "Hezbollah's chief of staff killed in Israeli strike on Beirut"),                                # real
      ('Washington Examiner', '12-27T03:00', 'Israel strikes Beirut, intensifying campaign targeting Hezbollah resurgence')]
BUS = [('Naharnet', '12-30T15:02', "Israel strikes bus carrying 'Hezbollah weapons' near Tripoli")]

got = line(NEAR + IN + BUS, CARD)
check('most outlets say "near Beirut": Beirut is not named', 'Beirut' not in got and 'north Lebanon' in got, got)
got = line(NEAR + IN + [('zimbabwestar.com', '12-30T12:00', 'Hezbollah buries chief killed in Israeli strike on Beirut')] + BUS, CARD)
check('... nor for one late report that looks back', 'in Beirut' not in got, got)
got = line(IN[:1] + BUS)
check('with no outlet that says "near", one outlet still names Beirut', 'Beirut' in got, got)
new = [('Reuters', '12-31T09:00', 'Israeli strike hits Beirut suburb'), ('AP', '12-31T09:10', 'Israel strikes building in central Beirut'), ('BBC', '12-31T09:30', 'Israeli air strike on Beirut kills two')]
got = line(NEAR + IN + BUS + new, CARD)
check('a real strike on Beirut four days later is named', 'struck targets in Beirut' in got, got)
got = line(NEAR + BUS + new[:2], CARD)
check('... from three outlets, while this week also has a strike near the city', 'in Beirut' not in got, got)
got = line(NEAR[:2] + [(o, '12-27T0%d:00' % n, h) for n, (o, h) in enumerate((('Reuters', 'Israeli strike hits central Beirut'), ('AP', 'Israel strikes building in Beirut'), ('BBC', 'Israeli air strike on Beirut kills two'), ('CNN', 'Israeli jets pound Beirut')))])
check('... and on the same day when more outlets say "in Beirut"', 'in Beirut' in got, got)
got = line(BUS + [('MEMO', '12-30T12:00', 'Hezbollah suspects Israeli sabotage strike behind south Beirut blasts')], CARD)
check('a report that looks back at the denied blasts is no strike in Beirut', 'in Beirut' not in got, got)
got = line(BUS + [('Kan', '12-30T18:00', 'Explosions heard as Israeli strikes hit Beirut suburb')], CARD)
check('... a new strike with explosions is one', 'in Beirut' in got, got)
got = line(NEAR + IN)
check('only strikes near Beirut: the line says Lebanon', 'struck targets in Lebanon this week' in got, got)

got = line(NEAR + BUS + [('site%d.com' % n, '12-29T0%d:00' % (n % 9), 'Israeli strike hits Beirut') for n in range(40)], CARD)
check('forty sites with one agency text are one headline', 'in Beirut' not in got, got)
capital = [('PBS', '12-26T20:00', "Israel says it struck a Hezbollah official in the first attack near Lebanon's capital in months"), ('AP', '12-26T20:10', 'Israel says it targets Hezbollah official in the first strike near the Lebanese capital in months')]
got = line(capital + IN[:1] + BUS)
check('"near the Lebanese capital" is near Beirut', 'in Beirut' not in got, got)

# ── What happens in Beirut after a strike is no strike in Beirut ────────
AFTER = ('Hezbollah buries military chief in Beirut after Israeli strike', "Mourners gather in Beirut's southern suburbs for funeral of Hezbollah chief killed by Israeli strike", 'In Beirut, thousands attend funeral of Hezbollah military chief killed in Israeli airstrike',
         'Thousands mourn Hezbollah commander killed in Israeli strike at Beirut funeral', 'Hezbollah supporters block roads in Beirut after Israeli strike kills commander', 'Hezbollah supporters clash with army in Beirut after Israeli strike',
         'Beirut condemns Israeli strike on bus', 'Beirut residents fear war after Israeli strikes on Lebanon', 'Israeli strike on bus in northern Lebanon, Beirut condemns attack', 'US envoy arrives in Beirut after Israeli strikes on Bekaa',
         'Israeli strikes hit Bekaa, protesters in Beirut block airport road', 'Israel strikes bus and Beirut condemns attack', 'تشييع القيادي في حزب الله في الضاحية الجنوبية بعد غارة إسرائيلية')
STRUCK = ('More than a hundred people killed in one wave of Israeli strikes on Baalbek, Tyre and Beirut suburbs', '134 killed as Israeli jets pound Baalbek, Tyre and Dahiyeh', 'Israeli strikes on Tyre and Beirut kill five', 'انفجارات في الضاحية نتيجة غارات إسرائيلية',
          'Israel targets senior Hezbollah commander in strike on Beirut suburb', 'Beirut suburb hit by Israeli strike', "Israeli jets pound Beirut's southern suburbs", 'Israeli airstrikes rock Beirut', 'Israel launches strikes on Beirut', 'IDF strikes Dahieh',
          'Explosions rock Beirut as Israel strikes southern suburbs', 'Israeli strike shuts Beirut airport', 'Beirut airstrike kills four, Israel says it targeted Hezbollah', 'Israel kills Hezbollah commander in Beirut suburb strike',
          'غارة إسرائيلية تستهدف الضاحية الجنوبية لبيروت', 'غارات إسرائيلية عنيفة على الضاحية', 'תקיפה ישראלית בדאחייה', 'צה"ל תקף בביירות')
for want, heads in ((False, AFTER), (True, STRUCK)):
    for h in heads:
        k = RT.kinetic_event(h.lower())
        check('%s: %s' % ('Beirut' if want else 'not Beirut', h), k[1] == 'israeli_strike' and ('beirut' in k[2]) == want, k)
check('the southern suburbs are not south Lebanon', RT.kinetic_event('غارة إسرائيلية على الضاحية الجنوبية لبيروت')[2] == ['beirut'], RT.kinetic_event('غارة إسرائيلية على الضاحية الجنوبية لبيروت'))
check('... the south is', RT.kinetic_event('غارة إسرائيلية على بلدة في الجنوب')[2] == ['south lebanon'])
got = line([('Outlet %d' % n, '12-28T1%d:00' % (n % 10), h) for n, h in enumerate(AFTER)] + BUS)
check('thirteen outlets on the funeral and the protests: no strike in Beirut', 'Beirut' not in got, got)
HE = 'פיצוצים בביירות: בתחילה האשימו את ישראל, אחר כך דיברו על שרפה במפעל נעליים, סוכנות הידיעות דיווחה על תקיפה ישראלית'      # the start is real
got = line(BUS + [('arabworld', '12-29T08:18', HE)], CARD)
check('a Hebrew report on the blasts is no strike either', 'in Beirut' not in got, got)

# Kept by the version that is live now: the headline that named Beirut is gone, or its report has no date
live = {'v:rockets': {'4': {'a': {'title': AFTER[0], 'kind': 'israeli_strike', 'pub': when('12-28T12:00').isoformat(), 'places': ['beirut'], 'where': {'beirut': when('12-28T12:00').isoformat()}, 'near': ''},
                            'b': {'title': BUS[0][2], 'kind': 'israeli_strike', 'pub': when('12-30T15:00').isoformat(), 'places': ['beirut', 'north lebanon'], 'where': {'beirut': '', 'north lebanon': when('12-30T15:00').isoformat()}, 'near': ''}}}}
kept_ = RT.drop_misread_attacks(live)
got = RT.lebanon_reason(4, RT.without_disputed_strikes(kept_, CARD))['sentence']
check('what the live version kept is read again', 'Beirut' not in got and 'north Lebanon' in got, got)
ev = {}
for r in NEAR + IN + BUS:
    put(ev, *r)
b = RT.beirut_reports(ev, RT.without_disputed_strikes(ev, CARD))
check('the API shows which reports name Beirut', not b['named'] and b['headlines'] == 2 and b['near_outlets'] == 5 and b['reports'][0]['title'] == IN[0][2], b)

# a report kept by the version before this one has no "near"
kept = {'v:rockets': {'4': {str(n): {'title': r[2], 'kind': 'israeli_strike', 'pub': when(r[1]).isoformat(), 'places': RT.kinetic_event(r[2].lower())[2],
                                     'where': {p: when(r[1]).isoformat() for p in RT.kinetic_event(r[2].lower())[2]}} for n, r in enumerate(NEAR + IN + BUS)}}}
got = RT.lebanon_reason(4, RT.without_disputed_strikes(RT.drop_misread_attacks(kept), CARD))['sentence']
check('kept reports are read again', 'Beirut' not in got and 'north Lebanon' in got, got)
a = {'title': 'Hezbollah says it had no weapons on bus bombed by Israel', 'url': 'https://www.naharnet.com:443/x', 'source': 'GDELT (eng)'}
check('no port number in an outlet\'s name', RT._evidence_item(a, 'naharnet.com:443')['outlet_name'] == 'naharnet.com' and RT._outlet_label({'outlet_name': 'naharnet.com:443'}) == 'naharnet.com')

# ── "Mistaken for a strike" is no strike; "believed to be a strike" can be one ──
for h in ('"נעליים מעופפות" - סרטון מהפיצוצים הלילה בדאחיה של ביירות אותו פרסמו בזמן אמת מקורות שיעים המזוהים עם חזבאללה - בזמן שעדיין חשבו שמדובר בתקיפה ישראלית',      # real
          'Beirut suburb blast mistaken for an Israeli strike', 'Beirut explosions, first thought to be an Israeli strike, came from depot'):
    check('no strike: %s' % h[:60], RT.kinetic_event(h.lower())[1] is None, RT.kinetic_event(h.lower()))
    check('... and a kept one leaves', RT._misread({'title': h, 'kind': 'israeli_strike'}))
for h in ('Three killed in Beirut suburb in what is believed to be an Israeli strike', 'Israel strikes Beirut after first strike on Tyre', 'Israeli strike first thought to be on Tyre hits Beirut'):
    check('a strike: %s' % h, RT.kinetic_event(h.lower())[1] == 'israeli_strike', RT.kinetic_event(h.lower()))

# ── The card of the Dec 28 blasts ───────────────────────────────────────
D = when('12-31T12:00')
for h, o in (('Russian Cypriot indicted over Beirut blast', 'Cyprus Mail'), ('Lebanon indicts Igor Grechushkin in Beirut blast case — Cyprus Mail', 'UA.NEWS'),      # these four are real
             ('مراسل المنار: قوات العدو تنفذ تفجيرا بين بلدتي مركبا وطلوسة', 'قناة المنار'), ('رهان الدولة والحزب خاطئ...سركيس أبو زيد: لبنان أمام خطر الانفجار!', 'Lebanon Debate'),
             ('Israeli army carries out demolitions in Markaba, explosions heard', 'Naharnet'), ('Lebanon on the brink of explosion, minister warns', 'Naharnet')):
    check('not on the card: %s' % h, W.read(h, o, D) is None, W.read(h, o, D))
for h, o in (('Beirut explosions raise suspicions of Hezbollah assassination plans in Lebanon', 'Israel National News'), ('Hezbollah Bars Lebanese Authorities From Inspecting Beirut Blast Site', 'Asharq Al-Awsat'),      # real
             ('Judge charges Hezbollah member over Beirut blast', 'Naharnet'), ('Two arrested over blast in Beirut suburb', 'Naharnet'), ('انفجارات الضاحية “الغامضة”.. ماذا طلبت واشنطن؟', 'Lebanonfiles'),
             ('انفجار الضاحية: سيارتان مفخّختان للاغتيالات..؟', 'الكتائب'), ('انفجار كبير في الضاحية الجنوبية لبيروت', 'Naharnet'), ('Large explosion in Beirut suburb', 'Reuters')):
    check('on the card: %s' % h, W.read(h, o, D) is not None)

print('%d failed' % fails)
sys.exit(1 if fails else 0)
