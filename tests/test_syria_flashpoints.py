"""Run: python tests/test_syria_flashpoints.py   (no network, no Redis)

The six Syria flashpoints. The first list holds real headlines of Dec 20-26 2026.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_TOKEN'):
    os.environ.pop(k, None)
from datetime import datetime, timezone, timedelta
import syria_flashpoints as F
import syria_signal_interpreter as SI

NOW = datetime.now(timezone.utc)
FAILS = []


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name[:110], got, want))
    if not ok:
        FAILS.append(name)


_n = [0]


def item(title, days=1):
    _n[0] += 1
    return {'title': title, 'source': 'Syria+search', 'published': (NOW - timedelta(days=days)).isoformat(),
            'url': 'https://news.google.com/rss/articles/%d' % _n[0], 'description': title}


# ── 1. Real headlines, Dec 20-26 2026 ──
REAL = [
    ('Israeli army stages fresh incursion into southern Syria - Anadolu Ajansı', 'israel', 'act'),
    ('Israeli Forces Bulldoze Farmland, Fruit Trees in Northern Quneitra in Syria - ASHARQ AL-AWSAT English', 'israel', 'act'),
    ('Shafaq News..Israeli forces carry out fresh incursions in southern Syria - شفق نيوز', 'israel', 'act'),
    ('Israeli forces raid village, search homes in southwestern Syria amid territory violations - Middle East Monitor', 'israel', 'act'),
    ('Separate incursions in southern Syria | Israeli forces bring in digging machinery to Daraa and detain shepherd in Al-Quneitra - المرصد السوري لحقوق الإنسان', 'israel', 'act'),
    ('Israeli forces abduct 3 people in southern Syria, state media report - Anadolu Ajansı', 'israel', 'act'),
    ('Israel Detains Quneitra Shepherd, Plans to Charge Hadar Resident - Enab Baladi - Enab Baladi', 'israel', None),
    ('Israeli forces arrest three Syrians in Quneitra incursion - وكالة سبأ', 'israel', 'act'),
    ('Israel Denies Agreeing to Withdraw From Southern Syria - Enab Baladi - Enab Baladi', 'israel', 'talk'),
    ('Israel weighs Mount Hermon withdrawal in potential security agreement with Syria - The Jerusalem Post', 'israel', 'talk'),
    ('Israel, Syria set to revive talks under US mediation - Israel Hayom', 'israel', 'talk'),
    ('Somalia condemns Israeli military presence in Syria, calls for immediate withdrawal - Hiiraan Online', None, None),
    ('Suwayda: Armed Clashes Between Local Groups Tied to al-Hijri - Enab Baladi', 'suwayda', 'act'),
    ('Suwayda Clashes Resume as Security Forces and “National Guard” Trade Blame - Enab Baladi', 'suwayda', 'act'),
    ('Eisenkot: Protecting Syria’s Druze is an Israeli commitment - شبكة يافا الإخبارية', 'suwayda', 'talk'),
    ('A step from the Druze leader that will destabilize Syria! Work has begun for an independent state - Haber', 'suwayda', 'talk'),
    ('Eisenkot says rumors of Israeli abandonment of Syria’s Druze a ‘blood libel’ - JNS', 'suwayda', 'talk'),
    ('شيخ عقل الدروز في لبنان يرفض مشاريع انفصال السويداء - منصة تأكد', None, None),
    ('Turkish Forces ‘Neutralize’ 12 YPG Members in Northwestern Syria - The Media Line', None, 'not an act'),
    ('Israeli Study Warns Turkish Air Defenses in Syria Could Threaten Israel’s Air Superiority - شبكة يافا الإخبارية', None, 'not an act'),
    ('Turkish air defence systems in Syria could challenge Israel’s air superiority, study warns - Daijiworld', None, 'not an act'),
    ('Shafaq News..Syria’s Azaz traders balk at three-day switch from Turkish lira - شفق نيوز', None, None),
    ('Syria’s state system would take 11 of 44 departments at Kurdish-run Rojava University, report says - CASRAI', None, None),
    ('«داعش» يغيّر أولوياته ويسعى لرفع «تكلفة الحكم» في سوريا - الشرق الأوسط', 'isis', 'talk'),
    ('Syria arrests Islamic State commander linked to killing Americans, Jordanian pilot - FDD', 'isis', 'talk'),
    ('Syrian security force member killed in operation against Islamic State in Aleppo - Reuters', 'isis', None),
    ("Lebanese analyst says Barrack's moves aim to disarm Hezbollah and reshape Lebanon's politics - وكالة", None, None),
    ('3 smuggling attempts foiled along Syria-Lebanon border - ANHA', 'lebanon_border', 'talk'),
    ('In Syria’s Idlib, a Christmas mass signals a village’s comeback - Egyptian Gazette', None, None),
    ('Tom Barrack says Iraq’s future belongs to Iraqis as US backs Baghdad’s push for stability - Business Upturn', None, None),
]
for t, fid, tier in REAL:
    got = F.classify(F.headline(item(t)))
    if tier == 'not an act':
        check(t, got[1] in ('act', 'grave'), False)
    elif tier is None and fid:
        check(t, got[0], fid)
    elif fid is None:
        check(t, got[1] in ('act', 'grave'), False)
    else:
        check(t, got, (fid, tier))

# ── 2. What each red line looks like when it is crossed, and near misses ──
MADE = [
    ('Israeli airstrikes hit Syrian army barracks near Homs - Reuters', 'israel', 'grave'),
    ('Israel bombs Damascus after Suwayda clashes - BBC', 'israel', 'grave'),
    ('Israel strikes deal with Damascus on Hermon - Axios', 'israel', 'talk'),
    ('Israeli drone strike kills one in Quneitra - AFP', 'israel', 'act'),
    ('Syrian army enters Suwayda city - AP', 'suwayda', 'grave'),
    ('Seven killed in Suwayda fighting between Druze and government forces - AFP', 'suwayda', 'grave'),
    ('Two killed in clashes in Sweida countryside - AFP', 'suwayda', 'act'),
    ('Druze leaders reject talks with Damascus - AP', 'suwayda', 'talk'),
    ('Fears grow that fighting could return to Suwayda - Al Jazeera', 'suwayda', 'talk'),
    ('ISIS attack kills 11 Syrian soldiers in Deir ez-Zor - Rudaw', 'isis', 'grave'),
    ('ISIS attack kills Syrian soldier in Raqqa - Rudaw', 'isis', 'act'),
    ('Syrian forces kill six ISIS fighters in Badia raid - SANA', 'isis', 'talk'),
    ('ISIS prisoners escape in Hasakah prison break - AFP', 'isis', 'grave'),
    ('ISIS attack in Iraq kills six - AFP', None, None),
    ('Turkey launches ground operation in northeast Syria - Reuters', 'turkey', 'grave'),
    ('Turkish artillery shells villages near Kobani - ANHA', 'turkey', 'act'),
    ('Turkey masses troops on Syrian border - Al-Monitor', 'turkey', 'act'),
    ('Turkey could launch operation in Syria, Fidan warns - Reuters', 'turkey', 'talk'),
    ('Clashes erupt between Syrian army and Kurdish forces in Hasakah - Reuters', 'kurds', 'act'),
    ('Kurdish leaders declare autonomy in northeast Syria - Reuters', 'kurds', 'grave'),
    ('Kurdish parties call for a federal Syria - Rudaw', 'kurds', 'talk'),
    ('Syria wins recognition from Kurdish academics - X', None, None),
    ('Syrian army and Hezbollah exchange fire on Lebanon border - Naharnet', 'lebanon_border', 'act'),
    ('Syrian troops cross into Lebanon near Hermel - AFP', 'lebanon_border', 'grave'),
    ('Syria deploys more troops on Lebanon border to stop smuggling - The National', 'lebanon_border', 'talk'),
    ('Five Syrian soldiers killed in clash with Hezbollah at border - AP', 'lebanon_border', 'grave'),
    ('Israel strikes Hezbollah in south Lebanon - AFP', None, None),
    ('Ten years after the fall of Aleppo - BBC', None, None),
    ('Suwayda massacre anniversary marked in Paris: 1,000 killed - RFI', None, None),
    ('Syrian man killed in Berlin attack - DW', None, None),
    ('اشتباكات بين الحرس الوطني وقوات الأمن في السويداء - عنب بلدي', 'suwayda', 'act'),
    ('قوات الاحتلال تتوغل في ريف القنيطرة وتعتقل راعياً - سانا', 'israel', 'act'),
]
for t, fid, tier in MADE:
    got = F.classify(F.headline(item(t)))
    check(t, got if fid else (got[1] if got[1] in ('act', 'grave') else None), (fid, tier) if fid else None)


# ── 2a. The first live scan, Dec 26 2026: old Turkish stories with a new date, reviews, counts, an outlet's name ──
LIVE = [
    ('Turkish military hits Kurdish YPG targets in Syria - IntelliNews', ('turkey', 'act')),
    ('The Turkish axis – monthly review: military buildup, Syria, Lebanon, Hamas, and the regional arena (November 21 to December 20, 2026) - Alma Research and Education Center', None),
    ('المرصد السوري: أربعة وثمانون هجوماً لداعش تودي بحياة واحد وسبعين شخصاً في سوريا - Ronahi TV', None),
    ('جيش الاحتلال يشن غارات جوية وقصفا مدفعيا على مناطق في لبنان | تلفزيون سوريا - تلفزيون سوريا', None),
    ('Syria in 2026.. Stalled military agreements, security escalation and Israeli incursions - ANHA', None),
    ('Syria arrests 874 ISIS militants, thwarts 216 plots in 10 months - سانا', None),
    ('Israeli Forces Destroy Dozens Of Fruit Trees During Incursions In Quneitra, Daraa: 6 outlets compared - NewsCord', ('israel', 'act')),
    ('Israel launches 40 strikes on Syrian army bases, the first in two weeks - Reuters', ('israel', 'grave')),
    ('Turkish military strikes targets in northern Syria - Reuters', ('turkey', 'act')),
    # incursions, and what only looks like one
    ('Turkish troops cross into northern Syria near Qamishli - Reuters', ('turkey', 'grave')),
    ('Turkey sends tanks into northern Syria in new offensive - AP', ('turkey', 'grave')),
    ('Turkish army launches ground operation in northeast Syria - AFP', ('turkey', 'grave')),
    ('Turkish tanks roll into Kobani - BBC', ('turkey', 'grave')),
    ('Turkish forces and allied Syrian fighters advance on Hasakah - Rudaw', ('turkey', 'grave')),
    ('Turkish incursion into northern Syria enters second day - AFP', ('turkey', 'grave')),
    ('Turkey sends commandos into northern Syria - Anadolu', ('turkey', 'act')),
    ('Turkish jets hit YPG targets near Raqqa, two dead - Reuters', ('turkey', 'act')),
    ('الجيش التركي يتوغل في ريف الحسكة شمال سوريا - هاوار', ('turkey', 'grave')),
    ('Turkey plans to send troops into northern Syria - Reuters', None),
    ('Turkey warns its army could cross into Syria - AP', None),
    ('Turkish military convoy enters Idlib - Enab Baladi', None),
    ('Turkish army supply trucks cross into northern Syria - North Press', None),
    ('Turkish and Syrian soldiers enter joint training in Aleppo - Daily Sabah', None),
    ('Turkish troops cross back into Turkey as Syria withdrawal starts - AP', None),
    ('Turkish troops withdraw, Syrian forces enter base near Afrin - AFP', None),
    ('Turkish forces ‘neutralize’ 12 YPG fighters, two soldiers killed in northern Syria - Daily Sabah', None),
    ('Syrian refugees cross into Turkey after storm - AFP', None),
    ('Turkish forces watch as Syrian troops enter Manbij - AFP', None),
    ('Turkish military says Syrian army entered Tishrin dam - AA', None),
    ('Turkish army moves troops to Syrian border - Reuters', None),
    ('Turkish military moves closer to Syria defense pact - Al-Monitor', None),
    ('Turkish forces storm into northern Syria, seize villages - AP', ('turkey', 'grave')),
    ('Turkey invades northeast Syria - CNN', ('turkey', 'grave')),
    ('Turkey launches cross-border operation into Syria - Reuters', ('turkey', 'grave')),
    ('Turkish soldiers enter Syrian village, detain farmers - ANHA', ('turkey', 'grave')),
    ('Turkey denies its troops crossed into Syria - AA', None),
    ('Turkish army vehicles enter Aleppo airport for rebuilding work - AA', None),
    ('Turkish army chief enters talks in Damascus - Hurriyet', None),
    ('Turkey moves troops out of Syria under deal - Reuters', None),
    ('Turkish troops leave Afrin - Rudaw', None),
    ('Turkish military trains Syrian army cadets as they enter service - Daily Sabah', None),
    ('Hezbollah denies clash with Syrian army at Lebanon border - Naharnet', None),
    ('Syrian army and Hezbollah fighters clash near Qusayr, three killed - Reuters', ('lebanon_border', 'act')),
    ('Two smugglers killed as Syrian army foils Lebanon border crossing - SANA', None),
    ('Syrian officer killed by smugglers on Lebanon border - AFP', ('lebanon_border', 'act')),
    ('Syrian officer arrested for helping smugglers on Lebanon border - Enab Baladi', None),
    ('Kurdish forces say Turkish drone killed two fighters near Kobani - Rudaw', ('turkey', 'act')),
    # the Lebanon border: a fight, and police work
    ('Hizballah smugglers kill two Syrian soldiers at Lebanon border - AFP', ('lebanon_border', 'act')),
    ('Syrian army, Hizballah smugglers clash on Lebanon border, 2 dead - Reuters', ('lebanon_border', 'act')),
    ('Smugglers shoot Syrian border guard on Lebanon border - SANA', ('lebanon_border', 'act')),
    ('Syrian army arrests smugglers on Lebanon border, seizes weapons - SANA', None),
    ('Syria seizes missiles bound for Hezbollah from smugglers near Lebanon border - Reuters', None),
    ('Syrian forces kill smuggler near Lebanon border - Enab Baladi', None),
]
for t, want in LIVE:
    got = F.classify(F.headline(item(t)))
    check(t, got if want else (got[1] if got[1] in ('act', 'grave') else None), want)

# ── 2b. Daily look-alikes in English, Arabic and Hebrew: None = not an event ──
LOOK = [
    ('Israel strikes security deal with Syria - Axios', None),
    ('Israel and Syria strike de-escalation agreement - Reuters', None),
    ('Israel, Syria strike historic US-brokered normalization deal - CNN', None),
    ('Israel hits back at Syrian claims over Mount Hermon - The Jerusalem Post', None),
    ('Israel enters talks with Syria in Paris - AFP', None),
    ('Israel moves toward security pact with Syria - Reuters', None),
    ('Israel releases three Syrians detained in Quneitra - Enab Baladi', None),
    ('Israel arrests soldier suspected of smuggling weapons from Syria - The Times of Israel', None),
    ('Israeli police arrest five over drugs brought in from Syria - Ynet', None),
    ('Turkey earthquake hits near Syrian border - AP', None),
    ('Wildfire kills five in Turkey near Syrian border - AFP', None),
    ('Bus crash in southern Turkey kills six Syrians - Hurriyet Daily News', None),
    ('Floods hit Turkish towns on Syrian border - Reuters', None),
    ('Turkey strikes gas supply deal with Syria - Reuters', None),
    ('Turkey hits milestone as 600,000 Syrians return home - TRT World', None),
    ('Turkey launches diplomatic offensive to end Syria sanctions - Al-Monitor', None),
    ('Mob attacks Syrian shops in Turkish city of Kayseri - BBC', None),
    ('Road crash kills six in Suwayda - SANA', None),
    ('Syrian government pushes aid convoy into Suwayda - UN News', None),
    ('Security forces enter talks with Druze leaders in Suwayda - Reuters', None),
    ('Photographer captures daily life in Suwayda - Al Jazeera', None),
    ('Suspect in Palmyra ISIS attack appears in court - AP', None),
    ('Germany jails Syrian for ISIS attack that killed three - DW', None),
    ('Unexploded ISIS mine kills two children in Deir ez-Zor - SOHR', None),
    ('Kurdish forces withdraw from Aleppo district under deal with government - Reuters', None),
    ('Kurdish leaders say they will not withdraw from integration deal - Rudaw', None),
    ('Kurdish family killed in Qamishli house fire - North Press', None),
    ('Attack leaves integration deal with Kurds in doubt - Al-Monitor', ('kurds', 'act')),
    ('Bus crash on Syria-Lebanon border kills five - NNA', None),
    ('Syrian army moves reinforcements to Lebanon border - Enab Baladi', None),
    ('Storm kills two Syrians on Lebanon border - Naharnet', None),
    ('Syria and Lebanon strike border demarcation deal - Reuters', None),
    ('Syria beat Lebanon in Asian Cup qualifier as striker hits two - AFP', None),
    ('Turkey and Syria strike defense agreement - Reuters', None),
    ('Kurdish leaders withdraw from integration deal - Rudaw', ('kurds', 'grave')),
    ('SDF pulls out of agreement with Damascus - Reuters', ('kurds', 'grave')),
    ('Kurdish leaders walk away from merger deal with Syrian state - AFP', ('kurds', 'grave')),
    ('Israel strikes Syrian army positions despite security deal - Reuters', ('israel', 'grave')),
    ('Israel strikes Daraa days after agreement - AFP', ('israel', 'act')),
    ('Israeli forces detain Syrian man in Quneitra - SANA', ('israel', 'act')),
    ('Israeli forces shoot dead Syrian teenager in Daraa countryside - AFP', ('israel', 'act')),
    ('Israeli strikes hit Syria-Lebanon border crossing - Reuters', ('israel', 'act')),
    ('Israeli shelling sparks wildfire in Quneitra - SANA', ('israel', 'act')),
    ('Turkish airstrikes hit near Kobani hours after earthquake - ANHA', ('turkey', 'act')),
    ('Turkish drone strike kills two near Qamishli - Rudaw', ('turkey', 'act')),
    ('Syrian security forces storm Suwayda villages - AFP', ('suwayda', 'grave')),
    ('Syrian troops push into Suwayda city - AP', ('suwayda', 'grave')),
    ('Syrian army tanks move into Lebanon - Reuters', ('lebanon_border', 'grave')),
    ('ISIS attack on funeral kills eight in Homs - AP', ('isis', 'grave')),
    ('Israel, Syria close to striking a non-aggression pact - Kan', None),
    ('Syria and Israel reach understanding on Mount Hermon - Reuters', None),
    ('Israel strikes conciliatory tone on Syria - Haaretz', None),
    ('Israeli airline hits record as Syrian airspace reopens - Globes', None),
    ('Israel pushes for buffer zone in southern Syria talks - Axios', None),
    ('Israeli envoy enters Damascus for first official visit - Reuters', None),
    ('Israel advances bill on Golan land near Syria - Haaretz', None),
    ('Israel targets Syrian tourism market - Globes', None),
    ('Israeli fire crews battle blaze near Syrian border - Times of Israel', None),
    ('Israel hands over bodies of two Syrians in Quneitra - SANA', None),
    ('Turkish truck drivers killed in Syria highway collision - Hurriyet', None),
    ('Turkey hits out at Israel over Syria - TRT', None),
    ('Turkey strikes a balance between Syria and Russia - Al-Monitor', None),
    ('Turkish firms advance into Syrian market - Daily Sabah', None),
    ('Turkish forces enter new phase of withdrawal from Syria - Reuters', None),
    ('Turkish Red Crescent aid convoy enters Syria - AA', None),
    ('Turkish military helicopter crash in northern Syria kills four - Reuters', None),
    ('Heavy snow kills three in Suwayda countryside - SANA', None),
    ('Suwayda hospital sees rise in heart attacks - Suwayda 24', None),
    ('Druze and Bedouin tribes strike truce in Suwayda - AFP', None),
    ('Suwayda students attacked online over exam boycott - Enab Baladi', None),
    ('Man killed in family dispute in Suwayda - Suwayda 24', None),
    ('SDF fighters enter Syrian army training program - Rudaw', None),
    ('Kurdish leaders back integration deal - Rudaw', None),
    ('Turkish troops withdraw from Afrin under deal with Damascus - AP', None),
    ('Kurdish singer killed in Qamishli traffic accident - North Press', None),
    ('Germany repatriates woman from ISIS camp in Syria - DW', None),
    ('Syria sentences five over ISIS church attack - SANA', None),
    ('US mourns soldiers killed in ISIS ambush in Palmyra - AP', None),
    ('ISIS suspect charged over plan to attack synagogue, had fought in Syria - BBC', None),
    ('Syrian army and Lebanese army agree on joint border patrols - LBCI', None),
    ('Syrian troops push smugglers back from Lebanon border - SANA', None),
    ('Lebanon, Syria fight wildfires on shared border - NNA', None),
    ('Syrian forces kill smuggler on Lebanon border - Enab Baladi', None),
    ('Boat carrying Syrians capsizes off Lebanon, ten dead - AP', None),
    ('Israeli warplanes strike Damascus suburbs - AFP', ('israel', 'grave')),
    ('Israeli tanks advance toward Daraa city - AFP', ('israel', 'act')),
    ('Israeli troops enter Syrian village and set up checkpoint - SANA', ('israel', 'act')),
    ('Israel kills Hezbollah commander in Damascus suburb - Reuters', ('israel', 'act')),
    ('Israel strikes Syrian army convoy heading to Suwayda - AFP', ('israel', 'grave')),
    ('Israeli strike kills nine in Beit Jinn, southern Syria - BBC', ('israel', 'grave')),
    ('Turkey strikes SDF positions in northern Syria - Reuters', ('turkey', 'act')),
    ('Turkish army launches ground offensive toward Kobani - AP', ('turkey', 'grave')),
    ('Turkish forces enter Kobani countryside in northern Syria - ANHA', ('turkey', 'grave')),
    ('Druze fighters ambush security forces in Suwayda, three dead - AFP', ('suwayda', 'act')),
    ('Government forces shell Suwayda villages - Suwayda 24', ('suwayda', 'act')),
    ('Syrian government forces enter Suwayda city - Reuters', ('suwayda', 'grave')),
    ('SDF announces withdrawal from March integration agreement - Reuters', ('kurds', 'grave')),
    ('Kurdish-led SDF quits deal with Damascus - AP', ('kurds', 'grave')),
    ('Syrian army shells Kurdish positions near Hasakah - ANHA', ('kurds', 'act')),
    ('ISIS claims bombing of church in Damascus that killed 22 - Reuters', ('isis', 'grave')),
    ('ISIS gunmen attack Syrian army checkpoint in Badia - SANA', ('isis', 'act')),
    ('Hezbollah and Syrian troops trade fire near Qusayr - Naharnet', ('lebanon_border', 'act')),
    ('Hezbollah kills three Syrian soldiers on border - Reuters', ('lebanon_border', 'act')),
    ('توغل إسرائيلي جديد في ريف القنيطرة واعتقال شابين - عنب بلدي', ('israel', 'act')),
    ('اشتباكات بين قسد والجيش السوري في الحسكة - رويترز', ('kurds', 'act')),
    ('اتفاق إسرائيلي سوري لوقف التوغل - العربية', None),
    ('سوريا تنفي توغل إسرائيل في درعا - سانا', None),
    ('وقفة احتجاجية ضد حاجز في السويداء - السويداء 24', None),
    ('مقتل عامل بسقوط جدار في السويداء - السويداء 24', None),
    ('הסכם בין ישראל לסוריה: צה"ל ייסוג מהחרמון - ynet', None),
    ('דיווח בסוריה: ישראל תקפה מחסן נשק בדרעא - ynet', ('israel', 'act')),
    ('כוחות צה"ל פשטו על כפר בדרום סוריה - כאן', ('israel', 'act')),
    ('إسرائيل وسوريا توقعان اتفاقاً أمنياً - الجزيرة', None),
    ('إسرائيل تفرج عن ثلاثة معتقلين من ريف القنيطرة - سانا', None),
    ('اعتقال جاسوس يعمل لصالح إسرائيل في دمشق - سانا', None),
    ('كسر حاجز الصمت بين سوريا وإسرائيل - العربية', None),
    ('زلزال يضرب تركيا قرب الحدود السورية - فرانس برس', None),
    ('مسيرة شموع في السويداء بمناسبة الميلاد - السويداء 24', None),
    ('مقتل ستة أشخاص بحادث سير في السويداء - سانا', None),
    ('إصابات بالكوليرا في السويداء - عنب بلدي', None),
    ('مواجهات قوية في الدوري السوري والسويداء تتصدر - كووورة', None),
    ('مقتل طفلين بانفجار لغم من مخلفات داعش في دير الزور - المرصد', None),
    ('حريق يودي بحياة عائلة كردية في القامشلي ومقتل خمسة - نورث برس', None),
    ('مقتل خمسة بحادث على الحدود السورية اللبنانية - الوكالة الوطنية', None),
    ('تركيا وسوريا تبرمان اتفاقية دفاعية - الأناضول', None),
    ('غارة إسرائيلية على ريف درعا - سانا', ('israel', 'act')),
    ('طائرة مسيرة تستهدف حاجزاً في السويداء - السويداء 24', ('suwayda', 'act')),
    ('قصف تركي على ريف عين العرب شمال سوريا - هاوار', ('turkey', 'act')),
    ('الاحتلال ينصب حاجزاً عسكرياً في ريف القنيطرة - سانا', ('israel', 'act')),
    ('هجوم لتنظيم الدولة يقتل جندياً في دير الزور - رويترز', ('isis', 'act')),
    ('ישראל וסוריה חתמו על הסכם ביטחוני - ynet', None),
    ('ישראל וסוריה מתקרבות להסכם - הארץ', None),
    ('צה"ל עצר חייל שהבריח נשק מסוריה - וואלה', None),
    ('נתניהו תקף את ארדואן: ישראל לא תקבל בסיסים בסוריה - מעריב', None),
    ('רעידת אדמה בסוריה הורגשה בצפון ישראל - ynet', None),
    ('משטרת ישראל עצרה חשוד בהברחת סמים מסוריה - כאן', None),
    ('ישראל שחררה שלושה עצורים סורים - ynet', None),
    ('שיטפונות בסוריה: ישראל מציעה סיוע - ynet', None),
    ('שר החוץ: אין לישראל כוונה לתקוף בסוריה - מעריב', None),
    ('מנהיג הדרוזים בישראל ביקר בסווידא - כאן', None),
    ('צה"ל תקף מטרות בדרום סוריה - ynet', ('israel', 'act')),
    ('ישראל תקפה בדרעא - הארץ', ('israel', 'act')),
    ('צה"ל עצר שלושה חשודים בפשיטה בקוניטרה - ynet', ('israel', 'act')),
]
for t, want in LOOK:
    got = F.classify(F.headline(item(t)))
    check(t, got if want else (got[1] if got[1] in ('act', 'grave') else None), want)


# ── 3. One outlet, two outlets, old stories, one story once ──
def st(items, fid):
    return F.line(F.read(items), fid).get('status')


A, B = MADE[0][0], 'Israel strikes Syrian army positions in Daraa - AP'
check('one outlet, grave: reported', st([item(A)], 'israel'), 'reported')
check('two outlets, grave: breached', st([item(A), item(B)], 'israel'), 'breached')
check('same outlet twice: reported', st([item(A), item('Israel strikes Syrian army positions in Daraa - Reuters')], 'israel'), 'reported')
check('two outlets, a raid: active', st([item(REAL[0][0]), item(REAL[3][0])], 'israel'), 'active')
check('older than a week: quiet', st([item(REAL[0][0], days=9), item(REAL[3][0], days=9)], 'israel'), 'quiet')
check('six days old still counts', st([item(REAL[0][0], days=6), item(REAL[3][0], days=6)], 'israel'), 'active')
undated = dict(item(REAL[0][0]), published='')
check('no date: does not count', st([undated], 'israel'), 'quiet')
check('re-dated outlet: does not count', st([item('Turkey launches ground operation in Syria - Yeni Safak English')], 'turkey'), 'quiet')
check('nothing at all: quiet, never a crash', [l['status'] for l in F.read([None, {}, {'title': None}])['lines']], ['quiet'] * 6)

V = 'Footage appears to show Turkish military bombing northern Syria - Daily Mail'
W = 'Turkish army shells villages in northern Syria - AFP'
check('Turkey: two outlets days apart are old stories', st([item(V, days=2), item(W, days=5)], 'turkey'), 'quiet')
check('Turkey: the two old stories of the live scan', st([item('Turkish military hits Kurdish YPG targets in Syria - IntelliNews', days=3.95), item(V, days=2.05)], 'turkey'), 'quiet')
check('Turkey: an incursion on two outlets the same day is a red line', st([item('Turkish troops cross into northern Syria near Qamishli - Reuters', days=0.2), item('Turkish tanks roll into Kobani - BBC', days=0.3)], 'turkey'), 'breached')
check('Turkey: new strikes on the YPG on two outlets count', st([item('Turkish jets hit YPG targets near Raqqa, two dead - Reuters', days=0.2), item('Turkish drone strike hits YPG post in northern Syria - Daily Sabah', days=0.4)], 'turkey'), 'active')
check('Turkey: one outlet, still alone after two days', st([item(V, days=2)], 'turkey'), 'quiet')
check('Turkey: one outlet today is one report', st([item(V, days=0.2)], 'turkey'), 'reported')
check('Turkey: two outlets inside a day are active', st([item(V, days=3), item(W, days=3.5)], 'turkey'), 'active')
check('Israel keeps the whole week', st([item(REAL[0][0], days=1), item(REAL[3][0], days=5)], 'israel'), 'active')

week = F.read([item(t) for t, _, _ in REAL])
got = {l['id']: l['status'] for l in week['lines']}
print(week['top_line'])
check('this week', (got['israel'], got['turkey'], got['kurds'], got['lebanon_border']), ('active', 'quiet', 'quiet', 'talk'))
check('the top line says that quiet is not low risk', 'not a low risk' in F.read([])['top_line'], True)
check('six flashpoints, each with neighbors and a red line',
      all(l['neighbors'] and l['spark'] and l['now'] for l in week['lines']) and len(week['lines']) == 6, True)


# ── 4. The red lines need the event in a headline, from two outlets ──
def lines(items, **extra):
    base = {'actors': {}, 'flashpoints': F.read(items)}
    base.update(extra)
    return {r['id']: r['status'] for r in SI._score_red_lines(base)}


def art(*titles):
    return {'escalation_level': 2, 'statement_count': len(titles), 'top_articles': [item(t) for t in titles]}


loose = {'sdf': art('Kurdish parties call for a federal Syria - Rudaw', 'France hails recognition of Kurdish rights - RFI'),
         'hts': art('Building collapse in Aleppo kills two - SANA', 'Sharaa appointed new ministers - Reuters'),
         'israel': art('Israeli troops hold drill in Negev - Ynet')}
druze3 = [{'message': 'druze'}] * 5
check('loose words light no line', {k for k in lines([], actors=loose, druze_signals=druze3, hezbollah_nexus_count=4, syria_lebanon_count=2, foreign_fighter_count=1)}
      & {'kurdish_partition_declaration', 'hts_governance_collapse', 'israel_escalation_beyond_strikes', 'druze_armed_uprising',
         'iran_reentry_syria', 'syria_lebanon_pressure', 'foreign_fighter_integration', 'syria_lebanon_border'}, set())
check('one outlet: approaching', lines([item(MADE[4][0])]).get('druze_armed_uprising'), 'APPROACHING')
check('two outlets: breached', lines([item(MADE[4][0]), item(MADE[5][0])]).get('druze_armed_uprising'), 'BREACHED')
check('raids alone: approaching, not breached', lines([item(t) for t, _, _ in REAL]).get('israel_escalation_beyond_strikes'), 'APPROACHING')
check('border clash on two outlets of five dead', lines([item(MADE[25][0]), item(MADE[23][0])]).get('syria_lebanon_border'), 'BREACHED')
check('Turkey: an offensive on two outlets', lines([item(MADE[14][0]), item('Turkey launches ground offensive in northern Syria - BBC')]).get('turkish_major_offensive'), 'BREACHED')
check('collapse: one outlet approaching', lines([item('Syrian president killed in Damascus blast - Reuters')]).get('hts_governance_collapse'), 'APPROACHING')
check('collapse: two outlets breached', lines([item('Syrian president killed in Damascus blast - Reuters'), item('Sharaa assassinated - AP')]).get('hts_governance_collapse'), 'BREACHED')

# ── 5. The country level: off means no change; on means two outlets this week ──
on = F.USE_FOR_LEVEL
F.USE_FOR_LEVEL = False
check('off: nothing for the level', F.for_level(week)['level'], 0)
F.USE_FOR_LEVEL = True
check('on: raids on six outlets', (F.for_level(week)['level'], F.for_level(week)['vectors']), (3, {'israeli_strike': 3}))
check('on: one outlet does not count', F.for_level(F.read([item(MADE[0][0])]))['level'], 0)
check('on: a red line on two outlets', F.for_level(F.read([item(A), item(B)]))['level'], 4)
check('on: talk never counts', F.for_level(F.read([item(MADE[7][0]), item(MADE[20][0]), item(MADE[17][0]), item('Turkey may attack Syria - AP')]))['level'], 0)
F.USE_FOR_LEVEL = on

print()
print('ALL PASS' if not FAILS else '%d FAILED: %s' % (len(FAILS), '\n  '.join(FAILS)))
sys.exit(1 if FAILS else 0)
