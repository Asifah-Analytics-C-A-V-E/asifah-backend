"""Yemen's shipping line: only a story about a ship, a port, a strait or a crew sets it at L3 or higher."""
import io, os, sys, types, contextlib
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
try:
    import flask                                                                  # noqa: F401
except ImportError:
    f = types.ModuleType('flask'); f.jsonify = lambda *a, **k: a; f.request = None; f.Flask = object; sys.modules['flask'] = f
import shipping_story as S
with contextlib.redirect_stdout(io.StringIO()):
    import rhetoric_tracker_yemen as Y

ATTACK = '''Yemen’s Houthis claim attacks on Saudi ports, airport and power station
Houthis claim attacks on Saudi ports, power plant and airport
Houthis Claim Attack On 2 Saudi Ports, Airport And Power Station
Houthis claim attacks on Saudi energy sites, airport as tanker hit off Jazan
Houthis Claim Attacks on Saudi Energy Facilities as Tanker Is Hit
Houthis Claim Strikes on Saudi Ports, Airport, and Power Station; Tanker Hit at Jazan Refinery
Houthis Tell Saudi Red Sea Ports to Evacuate; Tanker Hit
Houthis Strike Four Saudi Sites, Oil Surges After Tanker Hit
Houthis claim strikes on Jeddah port and Saudi gas sites
Tanker hit at Saudi refinery hours after Houthis tell seven ports to evacuate
الحوثيون يعلنون استهداف سفينة في البحر الأحمر
جماعة الحوثي تعلن استهداف سفينة في البحر الأحمر
الحوثيون يشنون هجوما جديدا ضد السفن بالبحر الأحمر
السعودية تعلن زوال الخطر في جازان وتقارير عن استهداف ناقلة بمصفاة
Houthi missile hits bulk carrier in Red Sea
Container ship struck by Houthi drone boat off Hodeidah
Houthis say they attacked Jeddah port with drones
Yemen's Houthis fire at US destroyer in Red Sea
Houthis attack two ships in Gulf of Aden, UKMTO says
Houthi attack on oil tanker kills three crew
Tanker struck by projectile off Yemen, crew safe
Yanbu port hit by Houthi missile, Saudi officials say
Houthis seize cargo ship in Red Sea
الحوثيون يستهدفون ميناء جدة بصواريخ
القوات المسلحة اليمنية تستهدف ميناء جازان وناقلة نفط
سريع: استهدفنا ميناء جدة وميناء جازان
Houthi drones strike Yanbu commercial port
Houthis launch attack on Jeddah port
Yemen: ship attacked off Mokha
Houthis launch missiles at Yanbu port, Saudi Arabia says two intercepted
Houthi drone boat strikes Greek-owned tanker near Bab el-Mandeb
Houthis say they hit US aircraft carrier in Red Sea
Houthi missile sets tanker ablaze off Jazan
Merchant vessel targeted by Houthis off Mokha, UKMTO says
Houthis claim responsibility for attack on Jazan port
Yemen's Houthis claim drone attack on Rabigh port, tanker
أنصار الله تعلن استهداف ناقلة نفط سعودية
هجوم حوثي على ميناء ينبع
Two ships hit near Yemen in 24 hours
Houthis attack Jeddah port, halting trade
Houthis claim strike on Jeddah port, trade halted
Houthis attack aid ship in Red Sea
Aid ship hit by Houthi missile off Yemen
Tanker hit by drone off Yemen
Ship hit by missile near Hodeidah
Vessel struck by unidentified projectile off Yemen, UKMTO says'''

THREAT = '''Yemen’s Houthis claim attacks on Saudi energy sites, warn Red Sea ports
Yemen’s Houthis Claim Attacks on Saudi Energy Sites, Warn 7 Red Sea Ports
Houthis Claim Attacks On Saudi Energy Facilities, Threaten Red Sea Ports
Iran-Backed Houthis Demand Evacuation of All Saudi Red Sea Ports
Houthis demand evacuation of Saudi Arabia's Red Sea ports
Houthis Claim Strikes on Saudi Energy Sites, Call for Red Sea Port Evacuations
Houthis claim attacks on Saudi energy sites, tell Red Sea ports to evacuate
Houthis Order Saudi Red Sea Ports Evacuated After Mocha Strike
Yemen's Houthis Threaten Saudi Red Sea Ports, Warn Shipping Companies
Yemen's Houthis issue Immediate Evacuation Warning for Seven Saudi Red Sea Ports; Shipping Companies urged to suspend Voyages
الحوثيون يطالبون السفن بالابتعاد عن الموانئ السعودية على البحر الأحمر
Houthis warn ships against docking at Saudi ports
Houthis threaten shipping bound for Saudi ports with attack
Houthis vow to strike Israeli ships again
الحوثيون يهددون باستهداف السفن المتجهة إلى الموانئ السعودية
الحوثيون يطالبون بإخلاء سبعة موانئ سعودية
Shipping firms told to evacuate Saudi ports as Houthis widen threat
Houthis tell ships to leave Jeddah port
Houthis extend evacuation order to Yanbu port
Houthi leader threatens to attack Saudi ships
الحوثيون يحذرون شركات الشحن من دخول الموانئ السعودية
Houthis declare Saudi ports military zone, warn vessels
Houthis threaten Jeddah port if Saudi blocks trade
Houthis threaten aid ships off Aden'''

NEITHER = '''Yemen’s Houthis claim attacks on four Saudi sites
Houthis claim attacks on four Saudi sites, including Riyadh power station
How a Houthi Blockade in the Red Sea Tightens Iran’s Grip on Global Energy Supplies
تحالف اليمن: تدمير ورش لتجميع مكونات الصواريخ الباليستية ومسيرات لميليشيا الحوثي
الدفاعات السعودية تعترض صاروخين ومسيرتين.. التحالف يدمر ورش لتجميع الصواريخ والمسيرات.. الجيش اليمني يحيد 863 حوثيا في 1
بيان القوات المسلحة اليمنية بشأن تنفيذ أربع عمليات عسكرية نوعية في العمق السعودي، استهدفت محطة الكهرباء رقم (8) في الريا
بيان القوات المسلحة اليمنية
Air strike hits fuel vessel at Yemens Ras Isa port
Coalition targets ‘operational capabilities’ at Hodeidah port as diplomats condemn Houthis
Air strikes hit Ras Isa port in al-Salif district, Hodeidah, targeting Houthi operational capabilities, Houthi media and local sources report
Air strikes target Ras Isa port in Yemen's Hodeidah
Air Attack Strikes Fuel Vessel at Yemen’s Ras Isa Port as Houthi–Saudi Coalition Fighting Escalates
Saudi-led Coalition Strikes Houthi Targets in Yemen
التحالف: تعاملنا مع (4) سفن عملت على تهريب ونقل المصادر الحيوية الى ميناء رأس عيسى لصالح ميليشيا الحوثي الإرهابية
بأعلام أجنبية وقوارب.. تخترق إيران البحر الأحمر بـ800 سفينة لدعم الحوثي عسكريا واستخباراتيا
Houthis deny attack on tanker off Jazan
Houthis deny targeting ship in Red Sea
News: Somaliland inaugurates direct Berbera–UAE shipping service, deepening maritime trade links
Houthis say Saudi strike on Hodeidah port killed 12
US strikes Houthi boats near Hodeidah port
Houthi boats hit by US strikes near Hodeidah port
WFP ship reaches Hodeidah port after Houthi talks
US warns ships off Yemen after Houthi attack on Riyadh
Houthis attack Riyadh airport as Saudi coalition closes Hodeidah port
التحالف يستهدف ميناء الحديدة الخاضع للحوثيين
Houthis warn of famine as Hodeidah port stays shut
Houthis threaten Riyadh tower as attacks on Saudi Arabia intensify
الحوثيون: استهداف السعودية ميناء الحديدة جريمة حرب
غارات سعودية على ميناء الحديدة والحوثيون يتوعدون بالرد
الحوثيون: استهداف السفن المرتبطة بإسرائيل والولايات المتحدة وبريطانيا - تفاصيل
Saudi Arabia says ports operating normally despite Houthi warning
Houthis claim attack on Riyadh as Saudi ports stay open
Houthis attack Taiz with drones; aid ship docks in Aden port
Saudi forces attack Houthi boats in Red Sea
Coalition says it struck Houthi explosive boats at Hodeidah port
Israel strikes Houthi-held Hodeidah port
Israeli strikes hit Hodeidah port, Houthis vow revenge
Houthis release crew of seized ship
Yemen's Aden port receives first container ship in months
UN warns of oil spill from tanker off Yemen
Fishing boat on fire off Yemen after engine blast
Saudi-led coalition intercepts drones over the Red Sea
البحرية الأمريكية تستهدف زوارق حوثية في البحر الأحمر
اليمن: سفينة مساعدات تصل ميناء عدن
Hodeidah port struck by Saudi jets, Houthis say
Houthis say US strike hit ship at Ras Isa port
Houthi leader killed in strike on Hodeidah port
Houthis condemn attack on Hodeidah port
Houthis report attack on Hodeidah port by coalition jets
Saudi navy destroys Houthi boat laden with explosives
Houthis attack Marib as fuel tanker prices rise
Yemen government says Houthis blocked fuel tankers from entering Taiz
Truck tanker hit by shelling in Taiz, Houthis blamed
Saudi ports resume work after Houthi threat
Shipping rates jump after Houthi threat to Saudi ports
IMO condemns attack on tanker off Yemen
Houthis bury fighters killed in port strike
Iran denies helping Houthis target ships
How the Houthis built a navy of drone boats
Coalition says Houthi boat hit in Red Sea
Houthis strike deal to reopen Hodeidah port
Houthis strike deal with UN on aid ships
الجيش اليمني يستهدف زورقا حوثيا في البحر الأحمر
Houthis say aid ship reached Hodeidah port
Houthis allow aid ship into Hodeidah port after UN talks
Aid ship arrives at Aden port as Houthis fight in Taiz
Yemen's Aden port signs deal with UAE operator
Saudi Arabia opens Jeddah port to Yemen aid shipments
Yemen imports fall as Hodeidah port struggles
Yemen: fuel tanker docks at Mokha port
Jazan port handles record cargo despite Houthi war
Houthis and Saudi Arabia agree on Hodeidah port trade
Yemen's Mukalla port sees exports hit by war
Yemen port workers strike over pay in Aden
Aden port workers strike for unpaid wages, Houthis blamed
Houthis hit by loss of port revenue
Yemen trade hit as shipping firms skip ports
Houthis target port revenue with new customs fees
Houthis hit traders at Hodeidah port with new taxes
Houthis tax ships entering Hodeidah port
Yemen shipping hit by insurance costs
Ships hit by delays at Aden port
Houthis inspect aid ship at Hodeidah port
Houthis detain port workers in Hodeidah
Yemen minister warns ports face fuel shortage
Houthis warn of shortages at ports
WFP warns ships cannot unload at Hodeidah port
ميناء عدن يستقبل سفينة مساعدات
الحوثيون يعلنون وصول سفينة وقود إلى ميناء الحديدة
السعودية تفتح ميناء جازان أمام المساعدات اليمنية
إضراب عمال ميناء عدن في اليمن
ميناء جدة يستأنف العمل بعد هجوم حوثي على الرياض
Houthis launch new customs system at Red Sea ports
Houthis launch attack on Taiz as aid reaches Mokha port
Houthis say port of Hodeidah ready to receive ships
Ships hit hard by rising insurance costs off Yemen
Houthis attack port fees plan in Hodeidah
Red Cross ship leaves Jazan port with aid for Yemen
Saudi Arabia sends aid ship to Yemen's Aden port
Yemen tanker market hit by war rates'''

failed = 0


def ok(name, got, want):
    global failed
    failed += got != want
    print('PASS' if got == want else 'FAIL', name, '' if got == want else '(got %r, want %r)' % (got, want))


for want, heads in ((4, ATTACK), (3, THREAT), (0, NEITHER)):
    for h in heads.split('\n'):
        ok(h[:80], (S.level(h), S.level(h.lower())), (want, want))

# The Arabic word for "drones" and the phrase "statement of the armed forces" need a ship, a port, a strait or a crew.
DRONES, STATEMENT = 'مسيرات', 'بيان القوات المسلحة اليمنية'
for h, w in (('تحالف اليمن: تدمير ورش لتجميع مكونات الصواريخ ومسيرات لميليشيا الحوثي', False), ('مسيرات حوثية تهاجم سفينة قبالة الحديدة', True),
             ('مسيرات حوثية فوق مطار الرياض', False), ('مسيرات حوثية تستهدف ميناء جازان', True), ('مسيرات حوثية قرب باب المندب', True)):
    ok('drones: ' + h, S.names_sea(DRONES, h), w)
ok('a troop carrier is no ship', S.names_sea(DRONES, 'مسيرات حوثية تستهدف ناقلة جند في تعز'), False)
ok('an air crew is no ship crew', S.names_sea('firing on', 'Houthis firing on air crew over Taiz'), False)
ok('land mines', S.names_sea('mines deployed', 'Houthi mines deployed around Taiz'), False)
ok('sea mines', S.names_sea('mines deployed', 'Houthi mines deployed in Red Sea'), True)
ok('a phrase about ships needs nothing more', S.names_sea('tanker sunk', 'Tanker sunk off Yemen'), True)


def art(o, t, u='https://news.google.com/x'):
    return {'title': t if 't.me' in u else '%s - %s' % (t, o), 'source': o, 'description': t, 'published': '2026-12-30T15:00:00+00:00', 'url': u}


def line(a):
    with contextlib.redirect_stdout(io.StringIO()):
        return max(Y.classify_articles([x])[1]['maritime_max_level'] for x in a), Y._corroborate_and_split(a)['vectors']['maritime']


# The live record of Dec 31, 15:38 UTC.
WRONG = [art('اليوم السابع', 'تحالف اليمن: تدمير ورش لتجميع مكونات الصواريخ الباليستية ومسيرات لميليشيا الحوثي'),
         art('Telegram @army21ye', 'بيان القوات المسلحة اليمنية بشأن تنفيذ أربع عمليات عسكرية نوعية في العمق السعودي، استهدفت محطة الكهرباء رقم (8) في الرياض', 'https://t.me/army21ye/4315')]
THREATS = [art('Al Jazeera', 'Yemen\u2019s Houthis claim attacks on Saudi energy sites, warn Red Sea ports'), art('Israel National News', "Houthis demand evacuation of Saudi Arabia's Red Sea ports")]
PORTS = [art('The Guardian', 'Yemen\u2019s Houthis claim attacks on Saudi ports, airport and power station'), art('NDTV', 'Houthis Claim Attack On 2 Saudi Ports, Airport And Power Station')]
ok('drone workshops and a power station do not set the line', line(WRONG), (0, 0))
ok('two outlets on the port threats: L3', line(WRONG + THREATS), (3, 3))
ok('two outlets on the attacks on ports: L4', line(WRONG + THREATS + PORTS), (4, 4))
ok('one outlet alone stays at L2', line(WRONG + PORTS[:1])[1], 2)
print(failed, 'failed')
sys.exit(1 if failed else 0)
