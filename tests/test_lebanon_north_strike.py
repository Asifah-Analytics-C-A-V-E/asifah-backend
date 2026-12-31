# On Dec 30 2026 Israel hit a bus at Tripoli, in north Lebanon. The page's text said only "Israel struck targets in
# Lebanon this week". It must say what was hit, where, who claims what and why it matters. No level moves.
# No network. Run: python3 -I tests/test_lebanon_north_strike.py
import json, os, sys
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
sys.dont_write_bytecode = True
import test_lebanon_l5_scan as T
import lebanon_north_watch as N
RT, art, fails = T.RT, T.art, 0


def check(name, ok, note=''):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -> %s' % (note,)))


def when(text):
    return datetime.fromisoformat(('2026-' if text[:2] == '12' else '2027-') + text + ':00+00:00')


def rep(at, outlet, title, own=True):
    url = 'https://%s.example/story' % outlet.lower().replace(' ', '').replace("'", '') if own else 'https://news.google.com/rss/articles/abc'
    return N.report(title, 'https://t.me/x/1' if outlet.startswith('Telegram') else url, when(at), outlet)


# (strike in the north, place, thing hit, claims): real headlines of Dec 30 and 31, but the last four
READ = (
    (True, 'tripoli', '', ['israel_arms'], "Israel says Hezbollah arms shipment hit in rare strike on Lebanon's Tripoli"),
    (True, 'north', 'bus', [], 'Israeli drone targets passenger bus in northern Lebanon'),
    (True, 'north', 'bus', [], 'Bus hit by Israeli strike in northern Lebanon'),
    (True, 'tripoli', 'bus', ['israel_arms'], "IDF Says It Struck Bus Carrying Hezbollah Weapons in North Lebanon's Tripoli"),
    (True, 'tripoli', '', ['israel_arms'], 'Rare Strike in Tripoli: IDF Hits Hezbollah-Bound Weapons Shipment'),
    (True, 'tripoli', 'bus', ['israel_arms'], "Israel strikes bus carrying 'Hezbollah weapons' near Tripoli"),
    (True, 'tripoli', 'bus', ['israel_arms'], 'IDF strikes bus smuggling Hezbollah weapons between Syria, Lebanon near Tripoli'),
    (True, 'north', 'bus', ['army_none', 'israel_arms'], 'Israel says bus hit in northern Lebanon carried Hezbollah arms; Lebanese army finds none'),
    (True, 'tripoli', 'bus', ['army_none'], 'Lebanese Army Says Bus Hit by Israel Near Tripoli Held No Weapons, Detains Two Syrians'),
    (True, 'north', 'bus', ['hezbollah_denies'], 'Hezbollah rejects Israeli claims of weapons on targeted passenger bus in northern Lebanon'),
    (True, 'tripoli', 'bus', ['army_none'], 'الجيش اللبناني ينفي وجود أسلحة داخل الحافلة التي استهدفتها إسرائيل في طرابلس'),
    (True, 'tripoli', 'bus', ['army_none'], 'إسرائيل تقصف حافلة في طرابلس والجيش اللبناني ينفي وجود أسلحة فيها'),
    (True, 'tripoli', 'bus', ['israel_arms'], 'إسرائيل تستهدف حافلة في طرابلس: كانت تحمل أسلحة لـ"حزب الله"'),
    (False, '', 'bus', ['hezbollah_denies'], 'Hezbollah says it had no weapons on bus bombed by Israel'),
    (False, '', 'bus', ['army_none'], 'Lebanese army finds no weapons on bus struck by Israel'),
    (True, 'tripoli', 'bus', ['israel_arms'], 'צה"ל תקף אוטובוס בטריפולי שבצפון לבנון שהוביל נשק לחיזבאללה'),
    (True, 'akkar', 'truck', [], 'Israeli strike hits truck in Akkar'),
    (True, 'qlayaat', '', [], 'Israeli airstrike closes Qlayaat airport'),
    (True, 'tripoli', 'camp', [], 'Israeli drone strike on Beddawi camp kills Hamas official'),
)
for strike, place, target, claims, h in READ:
    r = N.read(h) or {}
    check('read: ' + h, (r.get('strike'), r.get('place'), r.get('target'), r.get('claims')) == (strike, place, target, claims), r)
for h in ('Israel strikes Hamas office in Tripoli, Libya', 'Protest in Tripoli over Israeli attacks', 'Israeli strikes hit Tyre as thousands rally in Tripoli', 'Israel could strike Tripoli next, minister warns',
          'Israeli strike hits south Lebanon; clashes in Tripoli kill two', 'Israel denies strike on Tripoli', 'Qlayaat airport opens to international flights', 'Israeli strikes hit Bekaa, funeral in Akkar for soldier',
          'Hezbollah fires rockets at northern Israel', 'Israel strikes bus in Gaza', 'Displaced families from Israeli strikes shelter in Tripoli', 'Tripoli residents condemn Israeli strike on Beirut', 'Israeli strike on car in south Lebanon kills one'):
    check('not a strike in the north: ' + h, N.read(h) is None, N.read(h))

# ── The event ───────────────────────────────────────────────────────────
DAY = [rep('12-30T14:44', 'Telegram @idfofficial', 'IDF: we struck a weapons shipment in the Tripoli area intended for Hezbollah'),
       rep('12-30T15:02', 'Naharnet', READ[5][4], own=False), rep('12-30T14:49', 'Jerusalem Post', READ[6][4], own=False),
       rep('12-30T16:00', 'Al-Monitor', READ[0][4]), rep('12-30T17:00', 'Haaretz', READ[3][4])]
LATER = [rep('12-30T19:15', 'arabnews.com', READ[7][4]), rep('12-31T09:00', 'Middle East Monitor', READ[9][4]), rep('12-31T14:15', 'naharnet.com', READ[13][4])]
NOW = when('12-31T18:00')
s = N.state(N.keep([], DAY + LATER, NOW), NOW)
check('the act: what, where, when', s.get('act') == 'Israel struck a bus in the Tripoli area, in north Lebanon, on Dec 30.', s.get('act'))
for text in ('It was the first Israeli strike reported in north Lebanon since the framework of June 26.', 'Israel says that it hit weapons for Hizballah.', 'The Lebanese army says that a first check found no weapons.', 'Hizballah rejects Israel\u2019s claim.'):
    check('the situation says: ' + text, text in s['situation'], s['situation'])
check('each claim names its side', [c['who'] for c in s['claims']] == ['Israel', 'The Lebanese army', 'Hizballah', 'Hizballah'], s['claims'])
check('why it matters: reach, supply route, airport, framework', [w.split(':')[0] for w in s['why']] == ['REACH', 'SUPPLY ROUTE', 'AIRPORT', 'FRAMEWORK'], s['why'])
check('... both sides of the supply claim', 'If Israel is right' in s['line'] and 'If Lebanon\u2019s army is right' in s['line'], s['line'])
check('no person is named', 'Aoun' not in json.dumps(s, ensure_ascii=False).replace(json.dumps(s['reports'], ensure_ascii=False), ''))
s = N.state(N.keep([], DAY, NOW), NOW)
check('no word from the army yet: the page does not give one', 'army' not in s['situation'] and 'If Lebanon\u2019s army is right' not in s['line'], s)
check('one outlet is not enough', not N.state(N.keep([], DAY[3:4], NOW), NOW)['on'])
check('Telegram alone is not enough', not N.state(N.keep([], [DAY[0], rep('12-30T15:00', 'Telegram @other', READ[1][4])], NOW), NOW)['on'])
kept = N.keep([], DAY + LATER, NOW)
starts = N.remember([], N.state(kept, NOW), NOW)
echo = [rep('01-04T10:00', 'Reuters', 'Israeli strike on bus near Tripoli shook north Lebanon'), rep('01-04T11:00', 'AP', "Israel struck bus in Lebanon's Tripoli over Hezbollah arms")]
check('late echoes do not make it a new strike', N.state(N.keep(kept, echo, when('01-05T00:00')), when('01-05T00:00'), starts)['act'].endswith('on Dec 30.'))
check('... and it leaves the page after a week', not N.state(N.keep(kept, echo, when('01-06T18:00')), when('01-06T18:00'), starts)['on'], N.state(N.keep(kept, echo, when('01-06T18:00')), when('01-06T18:00'), starts))
new = [rep('01-02T10:00', 'Reuters', 'Israeli strike hits truck in Akkar, two killed'), rep('01-02T10:30', 'AP', 'Israeli strike on truck in Akkar kills two')]
s = N.state(N.keep(kept, new, when('01-02T12:00')), when('01-02T12:00'), starts)
check('the next strike in the north is told as its own', s['act'] == 'Israel struck a truck in Akkar, in north Lebanon, on Jan 2.' and 'Reports say that 2 people were killed.' in s['situation'], s)
check('... without the details of the first', not s['detail'] and 'first Israeli strike' not in s['situation'] and 'Beddawi' not in s['line'] and 'suspend' not in s['line'], s)

# ── A whole scan ────────────────────────────────────────────────────────
N.KNOWN = (dict(N.KNOWN[0], first='2000-01-01T00:00:00+00:00', last='2100-01-01T00:00:00+00:00'),)      # the test runs on any day
BUS = [art(READ[5][4], 'Naharnet', 20), art(READ[7][4], 'Arab News', 16), art(READ[9][4], 'Middle East Monitor', 8), art(READ[3][4], 'Haaretz', 19)]
STREET = [art('Hezbollah supporters clash with army in Beirut as protests paralyse government', 'Reuters', 5), art('Hezbollah supporters clash with army, block roads around government seat in Beirut', 'AP', 6)]
with_, without = T.scan(T.STRIKES + BUS), T.scan(T.STRIKES)
say = with_['level_explainer']['sentence']
check('the level line names the strike, then the rest of the week', 'Israel struck a bus in the Tripoli area, in north Lebanon, on ' in say and 'It also struck targets in the Bekaa this week.' in say, say)
check('... and so does the act that the regional page reads', 'Israel struck a bus in the Tripoli area' in (with_.get('level_act') or {}).get('say', ''), with_.get('level_act'))
check('no level moves', with_['theatre_level'] == without['theatre_level'] == 4, (with_['theatre_level'], without['theatre_level']))
sw = with_['interpretation']['so_what']
check('the situation tells the strike and the three accounts', all(x in sw['situation'] for x in ('Israel struck a bus in the Tripoli area', 'Israel says that', 'The Lebanese army says that', 'Hizballah rejects')), sw['situation'])
check('the key indicators say why it matters', any(k.startswith('STRIKE IN THE NORTH -- ') and 'Qlayaat' in k and 'framework' in k for k in sw['key_indicators']), sw['key_indicators'])
check('the watch list has it', any('second Israeli strike in north Lebanon' in w for w in sw['watch_list']), sw['watch_list'])
sw = T.scan(T.STRIKES + BUS + STREET)['interpretation']['so_what']
check('the strike is told once in the situation', sw['situation'].count('Israel struck a bus') == 1, sw['situation'])
sw = without['interpretation']['so_what']
check('no strike in the north: nothing changes', 'north' not in sw['situation'].lower() and not without['north_strike']['on'] and 'the Bekaa' in without['level_explainer']['sentence'], without['level_explainer'])

r = T.scan(T.STRIKES + BUS + [art('Israeli strike hits central Beirut', 'Reuters', 1), art('Israel strikes building in Beirut', 'AFP', 1), art('Israeli air strike on Beirut kills two', 'BBC', 1)])
say = r['level_explainer']['sentence']
check('a strike in Beirut is told before one in the north', 0 < say.find('Israel struck targets in Beirut') < say.find('Israel struck a bus'), say)

# ── The Arabic present tense ────────────────────────────────────────────
for h, want in (('إسرائيل تستهدف حافلة في طرابلس: كانت تحمل أسلحة لـ"حزب الله"', 'israeli_strike'), ('الجيش الإسرائيلي يقصف بلدة في جنوب لبنان', 'israeli_strike'),
                ('إسرائيل تهدد: سنستهدف بيروت', None), ('إسرائيل لن تستهدف بيروت', None), ('إسرائيل تستهدف غزة', None)):
    check('Arabic: ' + h, RT.kinetic_event(h)[1] == want, RT.kinetic_event(h))
h = 'حزب الله يستهدف موقعا إسرائيليا في الجليل'
check('Hizballah that attacks is not Israel', RT.kinetic_event(h)[1] != 'israeli_strike', RT.kinetic_event(h))
print('%d failed' % fails)
sys.exit(1 if fails else 0)
