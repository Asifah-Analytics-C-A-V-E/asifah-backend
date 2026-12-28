# A headline that denies a strike does not report one (strike_denials.py), alone and in a whole Lebanon scan.
# Run: python3 -I tests/test_strike_denials.py
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
import test_lebanon_l5_scan as T
from strike_denials import denies_strike, without_denied
RT, check, art = T.RT, T.check, T.art

# Headlines published on Dec 28 2026 are marked *.
DENIED = """\
*Israeli army says did not conduct 'any strikes overnight' in Beirut
*Hezbollah claims chemical reaction, not Israeli strike, led to factory fire in Beirut
*الموسوي: الانفجارات في الضاحية ليست ناجمة عن غارات إسرائيلية
IDF says it did not carry out strikes in Beirut's southern suburbs
Israel hasn't launched any airstrikes on Beirut tonight, army says
Israel did not strike Beirut, military official says
Beirut blast was not an Israeli airstrike, security source says
Explosion in Dahiyeh wasn't caused by an Israeli strike, Hezbollah MP says
Lebanese army rules out Israeli strike in Beirut suburb blast
Israel denies carrying out strike on Beirut
Israel denies any involvement in Beirut strike
No Israeli strikes on Beirut overnight, sources say
Blasts in Beirut suburb unrelated to Israeli strikes, officials say
إسرائيل تنفي شن أي غارات على بيروت
الجيش الإسرائيلي: لم نشن غارات على الضاحية
انفجار الضاحية ليس غارة إسرائيلية
مصدر أمني يستبعد فرضية غارة إسرائيلية في الضاحية
لا غارات إسرائيلية على بيروت الليلة
צה"ל: לא תקפנו בביירות הלילה
ישראל מכחישה תקיפה בביירות
Israël dément toute frappe sur Beyrouth
L'armée israélienne n'a pas mené de frappes sur Beyrouth""".splitlines()

# These report a strike, whatever else they deny.
STRIKES = """\
Israel says launched new strikes on Hezbollah's 'weapons site' in east Bekaa
Israeli strike on Beirut did not kill Hezbollah chief, sources say
Israel did not warn residents before strike on Beirut
Israel rules out halt to strikes on Hezbollah in Lebanon
Israeli strikes on Beirut not over, Netanyahu says
Israel denies strike on Beirut, hits south Lebanon in new airstrikes
Not only Israeli strikes: Lebanon counts the cost as Israel bombs Beirut suburb
Israeli airstrike hits Beirut's southern suburbs, no casualties reported
Israeli strike on Beirut suburb was not a mistake, IDF says
No truce as Israeli strikes hit south Lebanon
غارة إسرائيلية على الضاحية الجنوبية لبيروت ولا إصابات
غارات إسرائيلية على جنوب لبنان ليست الأولى هذا الأسبوع
צה"ל תקף בביירות, לא דווח על נפגעים""".splitlines()

# Not a denial. A strike that is only possible is no report of a strike.
POSSIBLE = """\
Netanyahu won't rule out strike on Beirut
Israel does not rule out strikes on Beirut
Israeli army refuses to rule out new strikes on Hezbollah in Lebanon
Israel not ruling out strike on Beirut suburb
إسرائيل لا تستبعد غارات على بيروت""".splitlines()
STRIKES += """\
Israel does not rule out strikes on Beirut after raid kills two
Israel won't rule out more strikes as airstrike hits Beirut suburb
Israeli strike hits Beirut suburb, army won't rule out more
إسرائيل لا تستبعد غارات جديدة بعد غارة على الضاحية""".splitlines()


def kind(h):
    return RT.kinetic_event(h.lower())[1]


for h in DENIED:
    h = h.lstrip('*')
    check('denied: ' + h, denies_strike(h.lower()) and kind(h) is None, (without_denied(h.lower()), kind(h)))
for h in STRIKES:
    check('strike: ' + h, kind(h) == 'israeli_strike', (without_denied(h.lower()), kind(h)))

for h in POSSIBLE:
    check('only possible: ' + h, kind(h) is None, (without_denied(h.lower()), kind(h)))
check('"neither confirms nor denies" is not a denial', not denies_strike('israel neither confirms nor denies strike on beirut'))
check('"does not deny" is not a denial', not denies_strike('israel does not deny strike on beirut'))

D = [art(DENIED[0][1:], 'Naharnet', 8), art(DENIED[1][1:], 'ANI', 8), art(DENIED[2][1:], 'Al Jadeed', 8)]
quiet, r = T.scan(T.ROADS), T.scan(T.ROADS + D)
check('three outlets carry the denials: no strike, level and score as without them',
      (r['theatre_level'], r['rhetoric_score'], r['who_acted']) == (quiet['theatre_level'], quiet['rhetoric_score'], quiet['who_acted'])
      and 'Israel struck' not in r['level_explainer']['sentence'], (r['theatre_level'], r['rhetoric_score'], r['who_acted'], r['level_explainer']))
r = T.scan(T.STRIKES + D)
says = r['level_explainer']
check('with real strikes in the week: L4, and a real strike is the headline shown', r['theatre_level'] == 4 and 'Bekaa' in says['headline'] + says['sentence']
      and 'did not conduct' not in says['headline'], says)
check('... and no denial is among the reasons', not any(denies_strike(str(e.get('title') or '').lower()) for e in r.get('level_evidence') or []), r.get('level_evidence'))

# A denial that the old rules kept as a strike leaves at the next scan.
T.scan(T.STRIKES)
kept = T.store[RT.WEEK_EVIDENCE_KEY]['threads']
for thread in ('v:rockets', 'a:israel_lebanon'):
    for a in D:
        kept.setdefault(thread, {}).setdefault('4', {})[a['source'].lower()] = dict(RT._evidence_item(a, a['source'].lower(), 'israeli_strike', ['beirut']), kw='israeli strike')
T.scan(T.STRIKES, keep=True)
left = [i['title'] for t in T.store[RT.WEEK_EVIDENCE_KEY]['threads'].values() for by in t.values() for i in by.values()]
check('kept denials are dropped, real strikes stay', not any(denies_strike(t.lower()) for t in left) and any('Bekaa' in t for t in left), left)

print('%d failed' % T.fails)
sys.exit(1 if T.fails else 0)
