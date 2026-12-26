# Lebanon's L5 rule: the airport stops all flights, or armed Hizballah members fight the
# army, from two outlets. Run: python3 -I tests/test_lebanon_l5_rule.py
import os, sys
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
        check('  ' + head[:110], got[0] == want and (cause is None or got[1] == cause), got)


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
expect(None, REAL_TODAY)
check('Today: none of %d real headlines says that all flights stopped or that armed members fight the army' % len(REAL_TODAY),
      not any(L.classify(h, '', 2026)[0] for h in REAL_TODAY))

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
        ('إقفال طريق المطار', 'annahar', '', None), ('إقفال المطار غداً حتى الظهر', 'annahar', '', None), ('إقفال مطار دمشق', 'lbci', '', None),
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
    return {thread: {'5': {o: {'pub': p, 'title': 'T', 'url': 'https://t.me/x/1' if o.startswith('telegram') else 'https://x', 'outlet_name': o.title(), 'cause': c}
                           for o, p, c in rows}}}


A, B, C = '2026-12-27T06:00:00+00:00', '20261227T080000Z', '2026-12-27T15:00:00+00:00'
s = L.state(ev(L.AIRPORT, ('naharnet', A, 'protest')))
check('One outlet: L5 waits for a second', not s['on'] and 'A second outlet is needed' in s['waiting'], s)
s = L.state(ev(L.AIRPORT, ('telegram @a', A, ''), ('telegram @b', B, '')))
check('Two Telegram channels: still waits for a news outlet', not s['on'] and 'cannot be a Telegram channel' in s['waiting'], s)
s = L.state(ev(L.AIRPORT, ('naharnet', A, 'protest'), ('telegram @b', B, '')))
check('Two outlets, one of them a news outlet: on, and it says what brings it down',
      s['on'] and s['event'] == 'airport_stopped' and s['evidence_grade'] == 'corroborated' and 'flights resumed' in s['comes_down'], s)
s = L.state(dict(ev(L.AIRPORT, ('naharnet', A, ''), ('mtv', B, '')), **ev(L.AIRPORT_OPEN, ('naharnet', C, ''))))
check('One outlet says flights resumed: stays on', s['on'], s)
both = ev(L.AIRPORT_OPEN, ('naharnet', C, ''), ('mtv', C, ''))
s = L.state(dict(ev(L.AIRPORT, ('naharnet', A, ''), ('mtv', B, '')), **both))
check('Two outlets say flights resumed: off', not s['on'] and not s['waiting'], s)
s = L.state(dict(ev(L.AIRPORT, ('naharnet', '2026-12-28T06:00:00+00:00', ''), ('mtv', '20261228T080000Z', '')), **both))
check('A new closure after that: on again', s['on'], s)
s = L.state(ev(L.AIRPORT, ('naharnet', A, 'weather'), ('mtv', B, ''), ('annahar', B, 'weather')))
check('A storm closes the airport: not L5, and named as a storm', not s['on'] and 'bad weather' in s['other_cause'], s)
s = L.state(ev(L.AIRPORT, ('naharnet', A, 'israeli_strike'), ('mtv', B, 'israeli_strike')))
check('An Israeli strike closes the airport: not this rule, and named', not s['on'] and 'Israeli strike' in s['other_cause'], s)
s = L.state(dict(ev(L.AIRPORT, ('naharnet', A, ''), ('mtv', B, '')), **ev(L.ARMED, ('reuters', A, ''), ('afp', B, ''))))
check('Both at once: one event leads, the level is set once', s['on'] and s['event'] == 'armed_hizballah_vs_army', s)
check('Nothing this week: off', not L.state({})['on'] and not L.state(None)['on'])
print('%d failed' % fails)
sys.exit(1 if fails else 0)
