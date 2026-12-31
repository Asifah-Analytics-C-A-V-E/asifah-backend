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
got = line(NEAR[:2] + [(o, '12-27T0%d:00' % n, 'Israeli strike hits central Beirut') for n, o in enumerate(('Reuters', 'AP', 'BBC', 'CNN'))])
check('... and on the same day when more outlets say "in Beirut"', 'in Beirut' in got, got)
got = line(BUS + [('MEMO', '12-30T12:00', 'Hezbollah suspects Israeli sabotage strike behind south Beirut blasts')], CARD)
check('a report that looks back at the denied blasts is no strike in Beirut', 'in Beirut' not in got, got)
got = line(BUS + [('Kan', '12-30T18:00', 'Explosions heard as Israeli strikes hit Beirut suburb')], CARD)
check('... a new strike with explosions is one', 'in Beirut' in got, got)
got = line(NEAR + IN)
check('only strikes near Beirut: the line says Lebanon', 'struck targets in Lebanon this week' in got, got)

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
