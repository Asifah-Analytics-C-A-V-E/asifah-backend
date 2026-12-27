# Lebanon's L5 rule: the airport stops all flights, or armed Hizballah members fight the
# army, from two outlets. Run: python3 -I tests/test_lebanon_l5_rule.py
import os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
import lebanon_l5_rule as L

fails = 0


def check(name, ok, note=''):
    global fails
    fails += not ok
    if not ok or name[0].isupper():
        print(('ok   ' if ok else 'FAIL ') + name + (' -> %s' % (note,) if not ok else ''))


def expect(want, headlines, cause=None):
    for h in headlines:
        head, summary = h if isinstance(h, tuple) else (h, '')
        got = L.classify(head, summary, 2026)
        check('  ' + head[:110], got[0] in (want if isinstance(want, tuple) else (want,)) and (cause is None or got[1] == cause), got)


REAL_TODAY = [      # headlines published on Dec 26 2026 (and Dec 2026 for the clashes)
    'Beirut airport road blocked by Hezbollah protesters as airline cancels flight',
    'Hezbollah protests hit airport again after Christmas pause in Beirut',
    'Hezbollah supporters keep up Beirut airport roads blockade in fresh protests',
    'Hezbollah blocks Beirut airport road, disrupts traveller access',
    'Hezbollah supporters block roads to Beirut airport as protests resume',
    'Beirut airport road blocked again: travelers walk to flights, MEA cancels Doha service',
    'Hezbollah supporters block Beirut airport as anti-govt protests resume',
    'Hezbollah protesters block Beirut airport, warn government not to intervene',
    'Hezbollah stages longest sit-in yet outside Beirut airport, disrupting travelers’ access',
    'MEA: 36 Flights Canceled',
    '36 Flights Cancelled: Rafic Hariri International Airport to Close Tomorrow Due to Staff Access Issues',
    'Committee Organizing Popular Mobilizations: Peaceful Sit-in in Front of Airport Road Is Directed Exclusively Against Authority Decisions',
    'مناصرو حزب الله يستأنفون احتجاجاتهم ضد السلطات اللبنانية ويقطعون الطرق المؤدية إلى مطار بيروت',
    '«حزب الله» يصعّد تحركاته ضد القرارات الحكومية من بوابة مطار بيروت',
    'أنصار حزب الله يغلقون طريق مطار رفيق الحريري في بيروت',
    'مناصرو حزب الله يغلقون طرق مطار بيروت',
    'حزب الله ينظم أطول اعتصام له أمام مطار بيروت ويقطع الطريق 6 ساعات',
    'حزب الله ينظم أطول اعتصام على طريق مطار بيروت.. وإلغاء رحلة الدوحة',
    'إلغاء رحلات من مطار بيروت وإليه وسط قطع الطرق... ما الوجهات المتأثّرة؟',
    "بسبب تحرّكات 'حزب الله'... طيران الشرق الأوسط تعلن إلغاء رحلات غداً الأحد",
    'الميدل إيست تلغي 36 رحلة من بيروت وإليها غدًا الأحد',
    "Au Liban, le Hezbollah bloque l'aéroport de Beyrouth après une trêve à Noël",
    "Au Liban, le Hezbollah bloque l'aéroport de Beyrouth en pleine affluence des fêtes",
    "Beyrouth : route de l’aéroport bloquée le 26 décembre",
    "Aéroport de Beyrouth : le Hezbollah coupe les accès, des voyageurs finissent à pied",
    'כאוס בשדה התעופה של ביירות: התיעודים - והאיום החדש של חיזבאללה',
    'מצור על נמל התעופה בביירות: תומכי חיזבאללה חסמו דרכים; ירי באזור',
    'תומכי חיזבאללה חסמו את הכבישים לנמל התעופה בביירות בתום הפוגת חג המולד',
    'לבנון בוערת: תומכי חיזבאללה משתקים את ביירות',
    'Lebanese security forces clash with Hezbollah supporters in Beirut',
    'Beirut braces for more violence after Hezbollah supporters clash with Lebanese army',
    'Two killed as gunmen open fire on Hezbollah supporters after mass Beirut rally',
    'CHAOS IN BEIRUT: Hezbollah Supporters Clash With Lebanese Army, Leaving One Dead And Several Wounded',
    'Hezbollah Clashes with Lebanese Army in Beirut',
    'Gunfire at Hezbollah rally in Beirut kills 1, army arrests gunman',
    'Iran urges restraint as Baghdad deploys forces amid Kataib Hezbollah standoff',
    "The Israeli military says it struck a senior member of Hezbollah’s military wing in Lebanon.",
    "'No flight cancellations,' Beirut airport says as travelers wait",
    'Will Beirut’s Rafic Hariri International Airport Close Tomorrow?',
    'All flights from Dubai to Beirut cancelled until further notice',
    "Geagea urges arrest of 'rioters' who blocked roads in Ashrafieh and Metn",
]
QUIET = (None, L.AIRPORT_ROAD)       # nothing, or blocked roads: neither sets L5
expect(QUIET, REAL_TODAY)
check('Today: none of %d real headlines says that all flights stopped or that armed members fight the army' % len(REAL_TODAY),
      not any(L.classify(h, '', 2026)[0] not in QUIET for h in REAL_TODAY))

CLOSED = ['Beirut airport suspends all flights', 'Beirut airport closed as Hezbollah protesters block all roads',
          'All flights suspended at Beirut airport amid Hezbollah blockade', "Lebanon's only airport shuts down as protests spread",
          'Rafic Hariri International Airport halts all operations', 'Lebanon: Beirut airport closed until further notice',
          'Air traffic halted at Beirut airport after staff fail to arrive', 'Beirut airport grounds all flights, minister says',
          'Beirut airport has been completely closed, transport ministry says', 'BREAKING: Beirut airport shut down',
          'Beirut airport will remain closed on Sunday', 'All flights to and from Beirut cancelled as airport road blocked',
          'Beirut airport temporarily suspends all flights', 'Hezbollah supporters force closure of Beirut airport',
          'Beirut airport closed until noon as staff cannot reach it', 'Beirut airport shuts for six hours after staff blocked',
          'All flights to and from Beirut halted', 'Flights halted at Beirut airport due to blockade', 'Beirut airport halts all flights to and from Lebanon',
          'إغلاق مطار بيروت بالكامل', 'تعليق جميع الرحلات في مطار بيروت', 'توقف حركة الملاحة في مطار رفيق الحريري الدولي',
          'عاجل | مطار بيروت خارج الخدمة', 'إقفال مطار رفيق الحريري الدولي حتى إشعار آخر',
          "L'aéroport de Beyrouth fermé, tous les vols suspendus", "Liban : fermeture de l'aéroport de Beyrouth",
          'שדה התעופה בביירות נסגר', 'כל הטיסות בנמל התעופה בביירות בוטלו']
CLOSED += ['Rafic Hariri Airport Closes: 36 Flights Cancelled', 'Beirut airport closed until noon, 36 flights cancelled',
           'Beirut airport shut down, MEA cancels 36 flights', 'MEA cancels dozens of flights as Beirut airport closes',
           'Several flights diverted to Larnaca as Beirut airport closed', 'Beirut airport closed, flights to resume at noon',
           'Beirut airport closed until noon, to reopen Sunday afternoon', 'Closure of Beirut airport strands thousands, 36 flights cancelled',
           'إقفال مطار بيروت وإلغاء 36 رحلة', 'إغلاق مطار رفيق الحريري حتى الظهر وطيران الشرق الأوسط تلغي 36 رحلة', 'مطار بيروت مغلق حتى الساعة 12 ظهراً',
           "L'aéroport de Beyrouth fermé jusqu'à midi, 36 vols annulés", 'שדה התעופה בביירות נסגר, 36 טיסות בוטלו']
expect(L.AIRPORT, CLOSED)
for head, outlet, summary, want in [
        ('إقفال المطار وإلغاء 36 رحلة', 'annahar', '', L.AIRPORT), ('إقفال المطار وإلغاء 36 رحلة', 'mtv lebanon', '', L.AIRPORT),
        ('إقفال المطار وإلغاء 36 رحلة', 'al-qabas', '', None), ('إقفال المطار وإلغاء 36 رحلة', 'al jazeera', 'أقفل مطار بيروت صباح اليوم', L.AIRPORT),
        ('Airport closed until noon, 36 flights cancelled', 'mtv lebanon', '', L.AIRPORT), ('Airport closed until noon', 'kuwait times', '', None),
        ('إقفال طريق المطار', 'annahar', '', L.AIRPORT_ROAD), ('إقفال المطار غداً حتى الظهر', 'annahar', '', None), ('إقفال مطار دمشق', 'lbci', '', None),
        ('إغلاق جزئي في المطار', 'annahar', '', None)]:
    got = L.classify(head, summary, 2026, outlet)
    check('  %s (%s)' % (head, outlet), got[0] == want, got)
check('Closed: %d wordings in four languages are read' % len(CLOSED), all(L.classify(h, '', 2026)[0] == L.AIRPORT for h in CLOSED))

NOT_CLOSED = ['Beirut airport road closed', 'Roads to Beirut airport shut down by protesters', 'Beirut airport highway closed in both directions',
              'Army reopens Beirut airport road', 'Access to Beirut airport closed off by protesters',
              'Lufthansa suspends all flights to Beirut', 'MEA cancels all flights from Beirut on Sunday',
              'Airlines cancel all flights to Lebanon', 'Air France suspends flights to Beirut airport until January',
              'Several flights cancelled at Beirut airport', '36 flights cancelled at Beirut airport', 'MEA cancels 36 flights at Beirut airport',
              'Beirut airport partially closed, 36 flights cancelled', 'Beirut airport road closed, 36 flights cancelled', 'إقفال طريق مطار بيروت وإلغاء 36 رحلة',
              'Lufthansa closes Beirut airport office', 'Beirut airport was closed for six hours on Sunday', 'Travelers relieved after Beirut airport closure', 'All flights from Beirut airport to Baghdad cancelled', 'Beirut airport cancels all flights to Iran', 'All flights to Tehran from Beirut airport suspended', 'Beirut airport partially closed', 'Beirut airport could close, minister warns',
              'Hezbollah threatens to shut down Beirut airport', 'Minister denies Beirut airport closed', 'Beirut airport is not closed, director says',
              'Will Beirut airport close?', 'Beirut airport to suspend flights during ex-Hezbollah chief\'s funeral',
              'Beirut airport closed during Nasrallah funeral', 'How Beirut airport closed in 2006', 'Beirut airport closed in 2024 war: a timeline',
              'Dammam airport suspends all flights', 'Kuwait airport closed after attack', 'Damascus airport shuts down, Lebanon border busy',
              ('Beirut airport closes', 'The airport will be closed from 6am to noon tomorrow.'),
              'إغلاق طريق المطار في بيروت', 'إغلاق الطرق المؤدية إلى مطار بيروت', 'لا صحة لإغلاق مطار بيروت', 'طيران الشرق الأوسط: تعليق جميع الرحلات من بيروت',
              'تعليق جميع الرحلات في مطار الكويت', "La route de l'aéroport de Beyrouth fermée", 'כביש שדה התעופה בביירות נסגר', 'לופטהנזה השעתה את כל הטיסות לביירות']
for h in NOT_CLOSED:
    head, summary = h if isinstance(h, tuple) else (h, '')
    got = L.classify(head, summary, 2026)
    check('  ' + head, got[0] != L.AIRPORT, got)

expect(L.AIRPORT, ['Beirut airport suspends all flights as storm hits', 'عاصفة تتسبب في إغلاق مطار بيروت'], 'weather')
expect(L.AIRPORT, ['Beirut airport suspends all flights after cyberattack'], 'cyberattack')
expect(L.AIRPORT, ['Beirut airport closed after Israeli strike near runway', 'All flights halted at Beirut airport after airstrike'], 'israeli_strike')
expect(L.AIRPORT, ['Beirut airport closed by controllers’ strike'], None)
expect(L.AIRPORT_OPEN, ['Beirut airport reopens', 'Flights resume at Beirut airport', 'Beirut airport reopens after six-hour closure', 'Beirut airport operating normally, director says',
                        'استئناف الرحلات في مطار بيروت', 'إعادة فتح مطار بيروت', "Reprise des vols à l'aéroport de Beyrouth", 'שדה התעופה בביירות נפתח מחדש'])
ARMED = ['Hezbollah gunmen clash with Lebanese army in Beirut', 'Lebanese army exchanges fire with Hezbollah fighters near airport',
         'Hezbollah fighters open fire on army checkpoint in Dahiyeh', 'Armed Hezbollah members attack army post in Khaldeh',
         'Gun battles between army and Hezbollah in Beirut suburbs', 'Soldiers killed in firefight between Lebanese army and Hezbollah',
         'اشتباكات مسلحة بين الجيش وحزب الله في الضاحية', 'مسلحو حزب الله يطلقون النار على الجيش في بيروت',
         'חמושי חיזבאללה פתחו באש לעבר חיילי צבא לבנון', 'Échange de tirs : des combattants du Hezbollah attaquent des soldats']
expect(L.ARMED, ARMED)
expect(None, ['Hezbollah supporters clash with army, soldiers wounded', 'Gunmen open fire on army near Hezbollah protest', 'Army and Hezbollah protesters clash at Serail',
              'Kataib Hezbollah fighters clash with Iraqi army in Baghdad', 'Hezbollah fighters clash with Syrian army at border',
              'Hezbollah fighters attack Israeli army position', 'Hezbollah fighters clash with Israeli troops in Khiam', 'Hezbollah fighters will not fight the army, Qassem says',
              'Could Hezbollah fighters clash with the army?', 'When Hezbollah gunmen fought the army in 2008', 'كتائب حزب الله تشتبك مع الجيش العراقي'])


def ev(thread, *rows):
    if thread == L.AIRPORT_PLANNED:
        return {thread: {'5': {o: {'pub': p, 'title': 'T', 'url': 'https://x', 'outlet_name': o.title(), 'cause': 'protest', 'start': s, 'end': ''} for o, p, s in rows}}}
    return {thread: {'5': {o: {'pub': p, 'title': 'T', 'url': 'https://t.me/x/1' if o.startswith('telegram') else 'https://x', 'outlet_name': o.title(), 'cause': c}
                           for o, p, c in rows}}}


def both(week, now=None):
    """state() with Qlayaat, the second airport, out as well: a storm, on two outlets. The tests
    of how Beirut's own closure is read use it, because Beirut alone no longer sets L5."""
    now = now or datetime(2026, 12, 27, 16, tzinfo=timezone.utc)
    at = (now - timedelta(hours=1)).isoformat()
    return L.state(dict(week or {}, **ev(L.QLAYAAT_OUT, ('l orient today', at, 'weather'), ('ap', at, 'weather'))), now)


A, B, C = '2026-12-27T06:00:00+00:00', '20261227T080000Z', '2026-12-27T15:00:00+00:00'
s = both(ev(L.AIRPORT, ('naharnet', A, 'protest')))
check('One outlet: L5 waits for a second', not s['on'] and 'A second outlet is needed' in s['waiting'], s)
s = both(ev(L.AIRPORT, ('telegram @a', A, ''), ('telegram @b', B, '')))
check('Two Telegram channels: still waits for a news outlet', not s['on'] and 'cannot be a Telegram channel' in s['waiting'], s)
s = both(ev(L.AIRPORT, ('naharnet', A, 'protest'), ('telegram @b', B, '')))
check('Two outlets, one of them a news outlet: on, and it says what brings it down',
      s['on'] and s['event'] == 'both_airports_out' and s['evidence_grade'] == 'corroborated' and 'either airport works again' in s['comes_down'], s)
for one, two in (('mtv lebanon', 'telegram @mtvlebanonnews'), ('asharq al-awsat', 'الشرق الأوسط'), ('arab news', 'arabnews.com')):
    s = both(ev(L.AIRPORT, (one, A, ''), (two, B, '')))
    check('One newsroom under two names is one outlet: %s, %s' % (one, two), not s['on'] and s['waiting'].endswith('A second outlet is needed.'), s)
s = both(dict(ev(L.AIRPORT, ('naharnet', A, ''), ('mtv', B, '')), **ev(L.AIRPORT_OPEN, ('naharnet', C, ''))))
check('One outlet says flights resumed: stays on', s['on'], s)
reopened = ev(L.AIRPORT_OPEN, ('naharnet', C, ''), ('mtv', C, ''))
s = L.state(dict(ev(L.AIRPORT, ('naharnet', A, ''), ('mtv', B, '')), **reopened))
check('Two outlets say flights resumed: off', not s['on'] and not s['waiting'], s)
s = both(dict(ev(L.AIRPORT, ('naharnet', '2026-12-28T06:00:00+00:00', ''), ('mtv', '20261228T080000Z', '')), **reopened), datetime(2026, 12, 28, 9, tzinfo=timezone.utc))
check('A new closure after that: on again', s['on'], s)
s = L.state(ev(L.AIRPORT, ('naharnet', A, 'weather'), ('mtv', B, ''), ('annahar', B, 'weather')))
check('A storm closes the airport: not L5, and named as a storm', not s['on'] and 'bad weather' in s['other_cause'], s)
s = both(ev(L.AIRPORT, ('naharnet', A, 'israeli_strike'), ('mtv', B, 'israeli_strike')))
check('An Israeli strike closes Beirut airport: that is the conflict, so it counts, and is named', s['on'] and 'because of an Israeli strike' in s['reason'], s)
s = L.state(dict(ev(L.AIRPORT, ('naharnet', A, ''), ('mtv', B, '')), **ev(L.ARMED, ('reuters', A, ''), ('afp', B, ''))))
check('Both at once: one event leads, the level is set once', s['on'] and s['event'] == 'armed_hizballah_vs_army', s)
check('Nothing this week: off', not L.state({})['on'] and not L.state(None)['on'])
# ── A closure announced for a later day (real headlines of Dec 26 2026) ──
SAT, SUN = datetime(2026, 12, 26, 18, tzinfo=timezone.utc), datetime(2026, 12, 27, 5, tzinfo=timezone.utc)
SIX_AM = '2026-12-27T04:00:00+00:00'       # 6 AM in Beirut
for head, on_sat, on_sun in [
        ('Beirut airport suspends Sunday morning flights due to Hezbollah protests', L.AIRPORT_PLANNED, L.AIRPORT),
        ('Beirut Airport Suspends Sunday Morning Flights as Protesters Cut Roads', L.AIRPORT_PLANNED, L.AIRPORT),
        ('مطار بيروت يعلن تعليق الرحلات صباح الأحد', L.AIRPORT_PLANNED, L.AIRPORT),
        ('تعليق الرحلات الجوية في مطار بيروت الأحد إثر احتجاجات أنصار حزب الله', L.AIRPORT_PLANNED, L.AIRPORT),
        ('Beirut airport to close tomorrow morning', L.AIRPORT_PLANNED, L.AIRPORT_PLANNED),
        ('إقفال مطار بيروت غداً من السادسة صباحاً حتى الظهر', L.AIRPORT_PLANNED, L.AIRPORT_PLANNED),
        ('Beirut airport suspends flights for six hours due to road closures', L.AIRPORT, L.AIRPORT),
        ('Lebanon suspends Beirut airport flights for six hours over protests', L.AIRPORT, L.AIRPORT),
        ("Israel kills Hezbollah's military chief; Beirut airport suspends flights", L.AIRPORT, L.AIRPORT),
        ('Beirut airport closed until Sunday', L.AIRPORT, L.AIRPORT), ('Beirut airport closed since Friday', L.AIRPORT, L.AIRPORT),
        ('إغلاق مطار بيروت حتى الأحد', L.AIRPORT, L.AIRPORT),
        ('Beirut airport will not close tomorrow', None, None), ('لا إقفال لمطار بيروت غداً', None, None), ('Will Beirut airport close tomorrow?', None, None),
        ('Beirut airport road closed tomorrow', None, None), ('Air France suspends Beirut airport flights until Sunday', None, None),
        ('Lufthansa suspends Beirut airport flights', None, None), ('Beirut airport suspends some flights on Sunday', None, None),
        ('Damascus airport suspends Sunday morning flights', None, None), ('Beirut airport to resume flights Sunday afternoon', None, None)]:
    got = [L.classify(head, '', 2026, 'x', w)[0] for w in (SAT, SUN)]
    check('  Sat/Sun: %s' % head, got == [on_sat, on_sun], got)
check('A morning closure starts at 6 AM Beirut time', L.classify('Beirut airport suspends Sunday morning flights', '', 2026, 'x', SAT)[2]['start'] == SIX_AM)
check('A strike elsewhere the same day does not rename the cause',
      L.classify('Beirut airport suspends flights over protests as Israeli strike kills Hezbollah chief', '', 2026, 'x', SAT)[:2] == (L.AIRPORT, 'protest'))

SAT_CLOSED = [   # (headline, summary, on Saturday evening, on Sunday at 8 AM in Beirut)
    ('أعلنت السلطات في مطار بيروت تعليق الرحلات الجوية', 'من الساعة السادسة صباحا (4,00 ت غ) وحتى الثانية عشرة ظهرا (10,00 ت غ)', SIX_AM, ''),
    ('Beirut airport suspends flights', 'Flights would be suspended from 6:00 am (0400 GMT) until 12:00 p.m. (1000 GMT).', SIX_AM, ''),
    ('Beirut airport shuts down from 6 AM to noon', '', SIX_AM, ''), ('إغلاق مطار بيروت من 6 صباحاً حتى 12 ظهراً', '', SIX_AM, ''),
    ('إقفال مطار رفيق الحريري الدولي\nمن السادسة صباحاً حتى الثانية عشرة ظهراً يوم غد', '', SIX_AM, '2026-12-28T04:00:00+00:00'),
    ('Beirut airport closed now. More protests planned tomorrow', '', '', ''), ('Beirut airport closed for 24 hours', '', '', ''),
    ('Beirut airport closed, 20 to 30 flights affected', '', '', '')]
for head, desc, sat, sun in SAT_CLOSED:
    got = [L.classify(head, desc, 2026, 'x', w)[2].get('start', '') for w in (SAT, datetime(2026, 12, 27, 6, tzinfo=timezone.utc))]
    check('  hours: %s' % head.replace('\n', ' / '), got == [sat, sun], got)
late = ev(L.AIRPORT_PLANNED, ('arab news', '2026-12-26T21:00:00+00:00', SIX_AM), ('wam', '2026-12-27T13:00:00+00:00', '2026-12-28T04:00:00+00:00'))
check('"From 6 AM to noon", written on Sunday afternoon, does not announce Monday', 'Monday' not in str(L.state(late, datetime(2026, 12, 27, 14, tzinfo=timezone.utc))))
s = both(ev(L.AIRPORT, ('telegram @a', '2026-12-27T06:30:00+00:00', '')))
check('A report that waits for a second one is listed with its title and link', s['waiting_reports'] and set(s['waiting_reports'][0]) == {'title', 'url', 'published', 'source'}, s)

SAT_NIGHT, SUN_AM = '2026-12-26T21:00:00+00:00', '2026-12-27T06:30:00+00:00'
plan = ev(L.AIRPORT_PLANNED, ('arab news', SAT_NIGHT, SIX_AM))
before = ev(L.AIRPORT, ('wam', SAT_NIGHT, 'protest'), ('daily beirut', SAT_NIGHT, ''), ('telegram @mtv', SAT_NIGHT, ''))
s = both(dict(before, **plan), SAT)
check('Three outlets write about it the evening before: not L5, and the page says when it starts', not s['on'] and 'Sunday, December 27' in s['waiting'], s)
s = both(dict(before, **plan), SUN)
check('Those old reports alone do not set L5 once the hour has come', not s['on'] and 'was due to stop' in s['airport_note'], s)
s = both(dict(ev(L.AIRPORT, ('wam', SUN_AM, 'protest'), ('daily beirut', SAT_NIGHT, '')), **plan), SUN)
check('One new report after the start: waits for a second', not s['on'] and 'second outlet' in s['waiting'], s)
s = both(dict(ev(L.AIRPORT, ('wam', SUN_AM, 'protest'), ('daily beirut', SUN_AM, '')), **plan), SUN)
check('Two reports after the start: L5', s['on'], s)
now = ev(L.AIRPORT, ('wam', SAT_NIGHT, 'protest'), ('daily beirut', SAT_NIGHT, ''))
for item in now[L.AIRPORT]['5'].values():
    item['now'] = True
check('"Closed today" counts at once, even with a closure announced for tomorrow', both(dict(now, **plan), SAT)['on'])
more = ev(L.AIRPORT_PLANNED, ('arab news', SAT_NIGHT, SIX_AM), ('mtv', SUN_AM, '2026-12-28T04:00:00+00:00'))
s = both(dict(ev(L.AIRPORT, ('wam', SUN_AM, 'protest'), ('daily beirut', SUN_AM, '')), **more), SUN)
check('Closed now, and a second closure announced for the next day: still L5', s['on'], s)
s = L.state(dict(ev(L.AIRPORT, ('wam', '2026-12-28T08:00:00+00:00', 'protest'), ('daily beirut', '2026-12-28T08:00:00+00:00', '')),
                 **ev(L.AIRPORT_PLANNED, ('arab news', SAT_NIGHT, '2026-12-29T04:00:00+00:00'))))
check('Plan for a later day: reports before it are held', not s['on'], s)

# ── Why the airport stops: the three cases (real headlines of Dec 26 2026) ──
def both_day(rows, now, keep=None):
    keep = keep if keep is not None else {}
    day(rows, now, keep)
    return both(keep, now)


def day(rows, now, keep=None):
    """classify + state, as the tracker does it. rows: (outlet, published, headline, summary)."""
    week = keep if keep is not None else {}
    for outlet, pub, head, desc in rows:
        thread, cause, more = L.classify(head, desc, 2026, outlet, datetime.fromisoformat(pub))
        if thread:
            week.setdefault(thread, {}).setdefault('5', {})[outlet] = dict(
                more, cause=cause, pub=pub, title=head, url='https://t.me/x' if outlet.startswith('telegram') else 'https://x', outlet_name=outlet, now=L.says_now(head))
    return L.state(week, now)


ANNOUNCED = [
    ('The Times of Israel', SAT_NIGHT, 'Beirut airport suspends Sunday morning flights due to Hezbollah protests', ''),
    ('Arab News', SAT_NIGHT, 'Beirut airport suspends Sunday morning flights as Hezbollah supporters blockade roads',
     'Flights would be suspended “from 6:00 am (0400 GMT) until 12:00 p.m. (1000 GMT).”'),
    ('رأي اليوم', SAT_NIGHT, 'مطار بيروت يعلن تعليق الرحلات الأحد من الساعة 4,00 حتى الساعة 10,00 صباحا بسبب إقفال المتظاهرين الطرقات المؤدية إلى المطار', ''),
    ('وام', SAT_NIGHT, 'تعليق الرحلات الجوية في مطار بيروت 6 ساعات بسبب إغلاق الطرقات', ''),
    ('المشهد', SAT_NIGHT, 'لبنان.. مطار رفيق الحريري يعلن تعليق الرحلات لمدة 6 ساعات الأحد', ''),
    ('جريدة المال', SAT_NIGHT, 'بيروت تعلن تعليق الرحلات الجوية مؤقتا الأحد بسبب «احتجاجات حزب الله»', ''),
    ('telegram @Middle_East_Spectator', SAT_NIGHT, 'NEW: Meanwhile, Beirut International Airport has been closed all day due to pro-Hezbollah protests', ''),
    ('telegram @MTVLebanonNews', SAT_NIGHT, 'كرم: أغلقوا مطار بيروت فورًا... المهم ألّا نسمح لهم بابتزازنا', '')]
BOTH, STORM = 'Both airports in Lebanon are out. ', ' Qlayaat airport in the north cannot operate, because of bad weather.'
WHY = 'because protesters who back Hizballah block the roads to it.'
kept = {}
s = both_day(ANNOUNCED, SAT, kept)
check('Tonight: off, and the page gives the hours and the cause',
      not s['on'] and s['waiting'] == 'Beirut airport will stop all flights from 6 AM to noon on Sunday, December 27, ' + WHY
      + STORM + ' The level goes up to L5 once flights stop at Beirut and two outlets report it.', s)
s = both(kept, datetime(2026, 12, 27, 4, 10, tzinfo=timezone.utc))
check('At 6:10 AM, before anyone reports it: off, and the page says that it was due to start',
      not s['on'] and s['airport_note'].startswith('Beirut airport was due to stop all flights from 6 AM to noon') and WHY in s['airport_note'], s)
s = L.state(kept, datetime(2026, 12, 27, 11, tzinfo=timezone.utc))
check('After noon with no report that it happened: the line is gone', not s['on'] and not s['waiting'], s)
s = both_day([('Reuters', SUN_AM, 'Beirut airport suspends all flights', ''), ('Naharnet', SUN_AM, 'Beirut airport closed, 36 flights cancelled', '')], SUN, kept)
check('Tomorrow, two outlets report that flights stopped, with no cause: L5, and the cause comes from the announcement',
      s['on'] and s['cause'] == 'protest' and s['reason'] == BOTH + 'Beirut airport has stopped all flights, ' + WHY + STORM, s)
s = both_day([('Reuters', SUN_AM, 'Beirut airport suspends all flights', ''), ('Naharnet', SUN_AM, 'Beirut airport closed', '')], SUN)
check('No report gives a cause: L5, and the page says that the reports do not give it',
      s['on'] and s['reason'] == BOTH + 'Beirut airport has stopped all flights. The reports do not give the cause.' + STORM, s)
s = both_day([('Reuters', SUN_AM, 'Beirut airport suspends all flights over protests', ''), ('Naharnet', SUN_AM, 'Beirut airport closed', '')], SUN)
check('A report that says only "protests": the page says no more than that', s['reason'] == BOTH + 'Beirut airport has stopped all flights, because of protests.' + STORM, s)
s = both_day([('Reuters', SUN_AM, 'Beirut airport halts flights as crews unable to reach airport', ''), ('Naharnet', SUN_AM, 'Beirut airport closed', '')], SUN)
check('A report that says only that crews cannot come: the page says that', s['reason'] == BOTH + 'Beirut airport has stopped all flights, because staff cannot reach it.' + STORM, s)

ROADS = [('The National', SAT_NIGHT, 'Beirut airport road blocked by Hezbollah protesters as airline cancels flight', ''),
         ('France 24', SAT_NIGHT, 'Hezbollah supporters keep up Beirut airport roads blockade in fresh protests', '')]
s = day(ROADS, SAT)
check('Roads blocked, flights run: not L5, and named as that', not s['on'] and not s['waiting']
      and s['airport_note'].startswith('Protesters who back Hizballah block the roads to Beirut airport.'), s)
check('... two days later the note is gone', not day(ROADS, datetime(2026, 12, 29, tzinfo=timezone.utc))['airport_note'])
check('... one outlet is not enough for the note', not day(ROADS[:1], SAT)['airport_note'])

MAINTENANCE = [('Beirut airport to close Sunday for runway maintenance', ''), ('Beirut airport suspends Sunday morning flights for scheduled maintenance', ''),
               ('Beirut airport suspends Sunday morning flights', 'The airport said the suspension is due to maintenance work on the runway.'),
               ('مطار بيروت يعلن تعليق الرحلات صباح الأحد بسبب أعمال صيانة', ''), ('إقفال مطار بيروت الأحد لأعمال صيانة المدرج', ''),
               ("L'aéroport de Beyrouth fermé dimanche pour travaux de maintenance", ''), ("Aéroport de Beyrouth : tous les vols suspendus dimanche matin en raison de travaux sur la piste", '')]
for head, desc in MAINTENANCE:
    got = L.classify(head, desc, 2026, 'x', SAT)
    check('  planned maintenance: %s' % head, got[0] == L.AIRPORT_PLANNED and got[1] == 'maintenance', got)
plan = {}
s = day([(str(n), SAT_NIGHT) + row for n, row in enumerate(MAINTENANCE)], SAT, plan)
check('Planned maintenance, in three languages: no L5 watch, and named as maintenance',
      not s['on'] and not s['waiting'] and 'maintenance work. That does not set this level.' in s['airport_note'], s)
s = day([('Reuters', SUN_AM, 'Beirut airport closed', ''), ('Naharnet', SUN_AM, 'All flights suspended at Beirut airport', '')], SUN, plan)
check('... and when it starts, reports with no cause do not set L5', not s['on'] and 'maintenance' in s['other_cause'], s)
s = day([('Reuters', SUN_AM, 'Beirut airport closed for planned maintenance', ''), ('Naharnet', SUN_AM, 'Beirut airport closed for runway works', '')], SUN)
check('Maintenance while it happens: not L5, and named', not s['on'] and 'maintenance' in s['other_cause'], s)
s = day([('Reuters', SUN_AM, 'Beirut airport suspends all flights', 'The airport stopped flights because of a radar fault.'), ('Naharnet', SUN_AM, 'Beirut airport suspends all flights', '')], SUN)
check('The cause is only in the summary: read there', not s['on'] and 'technical fault' in s['other_cause'], s)
s = both_day([('Reuters', SUN_AM, 'Beirut airport suspends all flights as protesters block roads', 'An Israeli strike killed a Hezbollah commander near Beirut.'),
         ('Naharnet', SUN_AM, 'Beirut airport suspends all flights', 'Protesters cut the roads. An Israeli strike hit south Beirut on Saturday.')], SUN)
check('Another event in the summary does not become the cause', s['on'] and s['cause'] == 'protest', s)
for head in ('كرم: أغلقوا مطار بيروت فوراً', 'Lawmaker: "Close Beirut airport now"', 'Close Beirut airport until the blockade ends, lawmaker says', 'أقفلوا مطار بيروت'):
    check('  a call to close it is not a closure: %s' % head, L.classify(head, '', 2026, 'mtv lebanon', SAT)[0] in QUIET, L.classify(head, '', 2026, 'mtv lebanon', SAT))
STATE = ['Lebanon suspends flights at Beirut airport for 6 hours over protests', 'Authorities halt flights at Beirut airport', 'Lebanese authorities suspend all flights at Beirut airport',
         'Civil aviation authority suspends flights at Beirut airport', 'Lebanon halts air traffic at Beirut airport', 'Lebanese minister: government stops flights at Beirut airport',
         'Lebanon suspends flights from Rafic Hariri International Airport', 'Lebanon suspends flights for six hours over Hezbollah protests',
         'السلطات اللبنانية تعلق الرحلات في مطار بيروت', 'لبنان يعلق الرحلات الجوية 6 ساعات', 'هيئة الطيران المدني تعلن تعليق الرحلات في مطار بيروت', "Le Liban suspend les vols à l'aéroport de Beyrouth"]
for head in STATE:
    check('  the state stops the flights: %s' % head, L.classify(head, '', 2026, 'x', SAT)[0] == L.AIRPORT, L.classify(head, '', 2026, 'x', SAT))
NOT_STATE = ['MEA suspends flights at Beirut airport', 'Lebanon: Lufthansa suspends flights at Beirut airport', 'Lebanon: Air Arabia suspends flights at Beirut airport', 'Air Arabia suspends flights at Beirut airport',
             'Lebanon suspends flights to Iran', 'Lebanon suspends flights from Beirut airport to Tehran', 'Lebanon extends ban on Iranian flights', 'Lebanon should suspend flights at Beirut airport, lawmaker says',
             'Authorities deny they will halt flights at Beirut airport', 'Lebanon may suspend flights at Beirut airport', 'Lebanon could halt flights at Beirut airport amid protests',
             'Israel suspends flights at Ben Gurion airport', 'Kuwait suspends flights at its airport', 'Lebanon suspends some flights at Beirut airport', 'لبنان يعلق الرحلات الجوية إلى إيران', 'طيران الشرق الأوسط تعلق الرحلات من مطار بيروت']
for head in NOT_STATE:
    check('  not a closure by the state: %s' % head, L.classify(head, '', 2026, 'x', SAT)[0] is None, L.classify(head, '', 2026, 'x', SAT))
for head in ('Hezbollah supporters try to close Beirut airport', 'Hezbollah vows to shut Beirut airport', 'Protesters march to shut down Beirut airport', 'Beirut airport to suspend some flights',
             'Beirut airport to close if protests go on', 'Lebanon refuses to close Beirut airport', 'Lebanon plans to suspend flights at Beirut airport'):
    check('  not announced: %s' % head, L.classify(head, '', 2026, 'x', SAT)[0] in QUIET, L.classify(head, '', 2026, 'x', SAT))
TO_COME = ['Lebanon to suspend flights at Beirut airport for six hours amid protests', 'Beirut airport to suspend flights for six hours over protests', 'Lebanon will halt flights at Beirut airport over protests']
for head in TO_COME:
    got = L.classify(head, '', 2026, 'x', SAT)
    check('  announced, no day named: %s' % head, got[0] == L.AIRPORT_PLANNED and got[1] == 'protest' and got[2]['start'] == '', got)
s = both_day([(str(n), SAT_NIGHT, h, '') for n, h in enumerate(TO_COME)], SAT)
check('Three outlets announce it and none names the day: not L5, and the page says that it will come',
      not s['on'] and s['waiting'].startswith('Beirut airport will stop all flights, because of protests.'), s)

WIRES = [('Anadolu Ajansı', '2026-12-26T17:30:00+00:00', 'Lebanon suspends flights at Beirut airport for 6 hours over protests', ''),
         ('The Times of Israel', '2026-12-26T18:10:00+00:00', 'Beirut airport suspends Sunday morning flights due to Hezbollah protests', ''),
         ('Arab News', '2026-12-26T16:22:00+00:00', 'Beirut airport suspends Sunday morning flights as Hezbollah supporters blockade roads', ''),
         ('WAM', '2026-12-27T03:50:00+00:00', 'Beirut airport suspends flights for six hours due to road closures', ''),
         ('Xinhua', '2026-12-27T01:00:00+00:00', 'Lebanon to suspend flights at Beirut airport for six hours amid protests', '')]
wires = {}
for clock in ('2026-12-26T22:30:00+00:00', '2026-12-27T03:59:00+00:00'):
    s = both_day(WIRES, datetime.fromisoformat(clock), wires)
    check('All published before the start, read at %s UTC: L4, with the waiting line and its cause' % clock[11:16],
          not s['on'] and 'will stop all flights on Sunday, December 27, ' + WHY in s['waiting'], s)
one = [('Reuters', '2026-12-27T04:40:00+00:00', 'Flights halted at Beirut airport', '')]
s = both_day(one, datetime(2026, 12, 27, 5, tzinfo=timezone.utc), wires)
check('... plus one report after the start: still L4', not s['on'] and 'Reuters reports this' in s['waiting'], s)
s = both_day(one + [('Naharnet', '2026-12-27T05:10:00+00:00', 'Authorities halt flights at Beirut airport', '')], datetime(2026, 12, 27, 6, tzinfo=timezone.utc), wires)
check('... plus two reports after the start: L5, because of the protests', s['on'] and s['cause'] == 'protest' and WHY in s['reason'] and {'Naharnet', 'Reuters'} <= set(s['outlets']), s)
old = {L.AIRPORT_PLANNED: {'5': {'arab news': {'pub': SAT_NIGHT, 'title': 'T', 'url': 'https://x', 'outlet_name': 'Arab News', 'cause': SIX_AM}}}}
check('A plan that the version before this one saved is still read', 'Sunday, December 27' in both(old, SAT)['waiting'], both(old, SAT))
print('%d failed' % fails)
sys.exit(1 if fails else 0)
