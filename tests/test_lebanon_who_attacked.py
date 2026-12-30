# Who attacked, and are flights back? On Dec 27 2026 one misread headline put "Hizballah
# attacked Israel this week" on the page, with the red line and the two-front alert, and the
# airport line still said that flights had stopped. Run: python3 -I tests/test_lebanon_who_attacked.py
import contextlib, io, os, sys, types
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
for name in ('requests', 'flask', 'feedparser'):
    try:
        __import__(name)
    except ImportError:
        sys.modules[name] = x = types.ModuleType(name)
        x.jsonify = x.request = x.Flask = None
with contextlib.redirect_stdout(io.StringIO()):
    import lebanon_l5_rule as L5
    import lebanon_signal_interpreter as LSI
    import rhetoric_tracker as RT

fails = 0


def check(name, ok):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name)


PROFILE = 'من هو بلال أبو عيسى... ثالث رئيس أركان لـ"حزب الله" تستهدفه إسرائيل؟'
for head in (PROFILE,
             'قائد في حزب الله استهدفته إسرائيل في الضاحية',
             'حزب الله ينعى قائدا استهدفته غارة إسرائيلية',
             'حزب الله: إسرائيل تستهدف الضاحية',
             'حزب الله يدين الغارات الإسرائيلية التي استهدفت البقاع',
             'قيادي بحزب الله استهدفت إسرائيل سيارته في صيدا',
             'Hezbollah says Israeli drone attack killed two in south Lebanon',
             'Hezbollah mourns commander after Israeli drone attack',
             'Hezbollah site hit as Israeli jets fired missiles at Bekaa',
             'Hezbollah commander killed as Israel launches new strikes',
             'Hezbollah rocket depot struck by Israel',
             'Hezbollah rockets hit by Israel in Bekaa',
             'Hezbollah drone unit commander hit in Israeli strike',
             'Hezbollah missile site struck in Israeli raid on Bekaa',
             'Hezbollah drones struck in Israel strike on Bekaa',
             'Hezbollah says Israeli drone hit Israeli-made car in Tyre',
             'Hezbollah missile strikes Israel fears most',
             'Israel says Hezbollah site struck by its jets',
             'Hezbollah chief killed in Israeli drone attack',
             'Hezbollah slams Israeli strikes on Bekaa',
             'Hezbollah praises attack on Israel',
             'Hezbollah hails Houthi missile that hit Israel',
             'Hezbollah hails Iranian missile strikes on Israel',
             'Hezbollah condemns Israeli attack on journalists',
             'Hezbollah drones shot down before reaching Israel',
             'Hezbollah missiles that can hit Haifa found in Bekaa',
             'Hezbollah fighters killed as Israeli forces attack Bekaa',
             'حزب الله يعلن استهداف إسرائيل للضاحية',
             'حزب الله يدين استهداف إسرائيل موقعا في البقاع',
             'حزب الله: قصف إسرائيلي على الجنوب',
             'حزب الله يعلن قصف موقع له بغارة إسرائيلية',
             'حزب الله يهاجم الحكومة بسبب إسرائيل',
             'صاروخ إسرائيلي يصيب مركزا لحزب الله',
             'טיל ישראלי פגע במחסן של חיזבאללה'):
    check('Israel acts: ' + head, RT.kinetic_event(head.lower())[1] != 'hizballah_attack')
for head in ('Hezbollah fires rockets at northern Israel',
             'Hezbollah launches drones at Israeli base',
             'Hezbollah attacks Israeli army post after Israel launches strikes',
             'Hezbollah drone attack on Israel wounds three',
             'Hezbollah claims attack on Israeli troops after Israeli strikes',
             'Hezbollah fires rockets at Israel after Israeli drone attack',
             'Rockets fired from Lebanon at northern Israel',
             'Hezbollah rockets hit Israel, IDF launches strikes in response',
             'Hezbollah rocket lands in northern Israel; Israel strikes Lebanon',
             'Hezbollah drone hits Israel attack helicopter base',
             'Hezbollah missile strikes Israeli base in Galilee',
             'Hezbollah explosive drone crashes near Metula',
             'Rockets from Lebanon hit northern Israel',
             'Northern Israel hit by Hezbollah rockets',
             'Israeli base struck by Hezbollah drone',
             'صواريخ حزب الله تضرب شمال إسرائيل وإسرائيل ترد',
             'سقوط جرحى.. صاروخ لحزب الله يصيب قاعدة إسرائيلية',
             'صواريخ من لبنان تسقط في الجليل',
             'حزب الله يهاجم قاعدة إسرائيلية بمسيرات',
             'حزب الله يعلن استهداف موقع إسرائيلي بصاروخ',
             'حزب الله يستهدف تجمعا لجنود الاحتلال',
             'רקטות של חיזבאללה פגעו בצפון ישראל, צה"ל תקף בתגובה',
             'רחפן של חיזבאללה התפוצץ בגליל',
             'صواريخ حزب الله تستهدف إسرائيل',
             'مسيّرات حزب الله استهدفت إسرائيل',
             'المقاومة الإسلامية استهدفت تجمعا لجنود الاحتلال',
             'حزب الله: استهدفت المقاومة موقعا للجيش الإسرائيلي',
             'חיזבאללה: ירי רקטות לעבר הגליל בצפון ישראל'):
    check('Hizballah acts: ' + head, RT.kinetic_event(head.lower())[:2] == (4, 'hizballah_attack'))

# What Israel does next, or did before, never hides an attack by Hizballah.
ACTS = ('Hezbollah fires rockets at Israel', 'Hezbollah rockets hit Israel', 'Hezbollah launches drones at northern Israel',
        'Hezbollah missile hits Haifa', 'Hezbollah attacks Israeli troops', 'Hezbollah claims attack on Israeli troops',
        'Hezbollah drone attack wounds Israeli soldiers', 'Hezbollah rocket attack kills two in Israel',
        'Hezbollah attack on Israel kills three', 'Hezbollah strikes Israeli army post',
        'Hezbollah drone injures soldiers in northern Israel', 'Rockets fired from Lebanon hit Galilee')
ALSO = ('', ', IDF launches strikes in response', ', Israel launches attack on Beirut', ' after Israeli drone attack',
        ' as Israel launched strikes on Lebanon', '; Israeli jets fired missiles at Bekaa', ' and Israel attacks Bekaa')
missed = [a + t for a in ACTS for t in ALSO if RT.kinetic_event((a + t).lower())[1] != 'hizballah_attack']
check('%d attacks read as attacks, whatever Israel does %s' % (len(ACTS) * len(ALSO), missed), not missed)


def item(title, kind, outlet, pub='2026-12-26T18:00:00+00:00'):
    return {'title': title, 'kind': kind, 'outlet_name': outlet, 'pub': pub, 'places': ['bekaa'], 'url': ''}


strikes = {'naharnet': item('Israeli strike on Hezbollah in Bekaa', 'israeli_strike', 'Naharnet'),
           'reuters': item('Israel strikes Hezbollah in Bekaa', 'israeli_strike', 'Reuters')}
kept = {'v:rockets': {'4': dict(strikes, annahar=item(PROFILE, 'hizballah_attack', 'An-Nahar (AR)'))},
        'a:hezbollah_military': {'4': {'annahar': item(PROFILE, 'hizballah_attack', 'An-Nahar (AR)')}}}
check('before: the kept report counts as an attack', RT.who_acted(kept)['hizballah_attack']['outlets'] == 1)
line = RT.lebanon_reason(4, kept)['sentence']
check('one outlet never leads the level line', 'Israel struck targets in the Bekaa' in line and 'attacked Israel' not in line)
with contextlib.redirect_stdout(io.StringIO()):
    RT.drop_misread_attacks(kept)
check('the kept misread report is dropped at once, the strikes stay',
      'hizballah_attack' not in RT.who_acted(kept) and RT.who_acted(kept)['israeli_strike']['outlets'] == 2)
real = {'v:rockets': {'4': dict(strikes, a=item('Hezbollah fires rockets at Israel', 'hizballah_attack', 'AP'))}}
with contextlib.redirect_stdout(io.StringIO()):
    RT.drop_misread_attacks(real)
check('a kept true report stays', RT.who_acted(real)['hizballah_attack']['outlets'] == 1)
real['v:rockets']['4']['b'] = item('Hezbollah launches drones at Israeli base', 'hizballah_attack', 'AFP')
check('two outlets lead the level line', 'Hizballah attacked Israel this week.' in RT.lebanon_reason(4, real)['sentence'])
# Dec 30 2026: Al-Manar's site and its own Telegram channel counted as two outlets, so one
# misread story broke the red line.
one_room = {'v:rockets': {'4': dict(strikes, **{
    'al-manar tv lebanon': item('Hezbollah fires rockets at Israel', 'hizballah_attack', 'Al-Manar TV Lebanon'),
    'telegram @manarnewsen': item('Hezbollah fires rockets at Israel', 'hizballah_attack', 'Telegram @ManarNewsEN')})}}
seen = RT.who_acted(one_room)
check('one newsroom on two channels is one outlet, and both sources stay listed',
      seen['hizballah_attack']['outlets'] == 1 and seen['hizballah_attack']['sources'] == ['al-manar tv lebanon', 'telegram @manarnewsen'])
check('... so it does not lead the level line', 'Hizballah attacked Israel' not in RT.lebanon_reason(4, one_room)['sentence'])
check('... and breaks no red line', not LSI._hizballah_acts({'who_acted': seen, 'actors': {}})['act'])
one_room['v:rockets']['4']['ap'] = item('Hezbollah fires rockets at Israel', 'hizballah_attack', 'AP')
check('... and a second newsroom does', RT.who_acted(one_room)['hizballah_attack']['outlets'] == 2)
only = {'v:rockets': {'4': {'a': item('Hezbollah fires rockets at Israel', 'hizballah_attack', 'AP')}}}
check('one outlet alone is named as one', 'One outlet reports a Hizballah attack on Israel this week. AP reported the attack.'
      in RT.lebanon_reason(4, only)['sentence'])

wing = lambda n, phrase='hizballah attack': LSI._hizballah_acts(
    {'who_acted': {'hizballah_attack': {'level': 4, 'outlets': n}} if n else {},
     'actors': {'hezbollah_military': {'escalation_level': 4, 'escalation_phrase': phrase}}})
check('one outlet does not breach the red line through the military wing', not wing(1)['act'] and wing(1)['near'])
check('no outlet: neither', not wing(0)['act'] and not wing(0)['near'])
check('two outlets: breached', wing(2)['act'])
check('its own words in the reports still count', wing(0, 'hezbollah launched rockets')['act'])

# The airport on Dec 27: stopped 6 AM (04:00 UTC), flights back by 08:05 UTC, before the next scan.
NOW = datetime(2026, 12, 27, 10, 36, tzinfo=timezone.utc)


def week(*rows):
    ev = {}
    for outlet, pub, head in rows:
        when = datetime.fromisoformat('2026-12-%s:00+00:00' % pub)
        thread, cause, more = L5.classify(head, '', 2026, outlet, when)
        assert thread, head
        ev.setdefault(thread, {}).setdefault('5', {})[outlet] = dict(
            item(head, None, outlet, when.isoformat()), cause=cause, now=L5.says_now(head), **more)
    return ev


ahead = (('Anadolu', '26T17:00', 'Beirut airport to suspend all flights Sunday from 6 am to 12 pm amid Hezbollah protests'),
         ('Times of Israel', '26T18:00', 'Beirut airport to suspend all flights Sunday from 6 am to noon as Hezbollah supporters block roads'))
stop = (('Naharnet', '27T04:20', 'Beirut airport suspends all flights as Hezbollah supporters block roads'),
        ('Al Jazeera', '27T04:40', 'All flights suspended at Beirut airport amid Hezbollah protests'))
back = (('SANA', '27T08:30', 'Beirut airport resumes flights after Hezbollah supporters block roads'),
        ('dpa', '27T09:18', 'Flights resume at Beirut airport after Hezbollah ends road blockade'))
roads = (('LBCI', '27T04:30', 'Protesters block Beirut airport road'), ('MTV', '27T04:30', 'Beirut airport road blocked by protesters'))
late = ('Asharq Al-Awsat', '27T10:03', 'مطار بيروت يعلّق الرحلات صباح الأحد إثر أطول اعتصام لمناصري «حزب الله»')

got = L5.state(week(*ahead, *stop), datetime(2026, 12, 27, 5, 0, tzinfo=timezone.utc))
check('two outlets report the stop, Qlayaat works: L4', not got['on'] and got['level'] == 4 and got['beirut'] == 'stopped')
got = L5.state(week(*ahead, *stop, *back, *roads, late), NOW)
check('flights are back and a late story repeats the announcement: no L5, nothing waits', not got['on'] and not got['waiting'])
check('... and the page says that flights resumed', got['airport_note'] ==
      'Flights at Beirut airport resumed on Sunday, December 27. SANA and dpa report this.')
old = week(*ahead, *stop, *back, late)
for by in old[L5.AIRPORT]['5'].values():
    by.pop('began', None)
check('... the same for reports kept before this version', not L5.state(old, NOW)['waiting'])
again = (('Asharq Al-Awsat', '27T10:03', late[2]), ('L\'Orient Today', '27T10:10', 'Beirut airport suspends all flights Sunday morning over protests'))
check('two such late stories do not set L5', not L5.state(week(*ahead, *stop, *back, *again), NOW)['on'])
new = (('Naharnet', '27T13:00', 'Beirut airport suspends all flights again as protesters return'),
       ('Reuters', '27T13:10', 'All flights suspended at Beirut airport amid new protests'))
later = datetime(2026, 12, 27, 14, 0, tzinfo=timezone.utc)
got = L5.state(week(*ahead, *back, new[0]), later)
check('one new report after that waits, and the line says flights had resumed',
      not got['level'] and got['airport_note'].startswith('Flights at Beirut airport resumed on Sunday, December 27.') and 'A second outlet is needed.' in got['airport_note'])
check('two new reports of a new stop: L4', L5.state(week(*ahead, *back, *new), later)['level'] == 4)
note = L5.state(week(*ahead, *stop, *back, ('LBCI', '27T12:00', 'Protesters block Beirut airport road again'),
                     ('MTV', '27T12:10', 'Beirut airport road blocked by protesters')), later)['airport_note']
check('roads blocked again after that are named, after the news that flights resumed',
      note.startswith('Flights at Beirut airport resumed on Sunday, December 27.') and 'Protesters block the roads to Beirut airport.' in note)
got = L5.state(week(*ahead, *stop, *back), datetime(2026, 12, 29, 0, 0, tzinfo=timezone.utc))
check('the note leaves after a day', not got['airport_note'] and not got['waiting'])

print('\n%s' % ('ALL OK' if not fails else '%d FAILED' % fails))
sys.exit(bool(fails))
