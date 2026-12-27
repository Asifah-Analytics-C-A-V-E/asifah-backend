"""Run: python tests/test_leader_exit.py. No network. All headlines are invented. The same file on all five backends."""
import contextlib
import io
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import leader_exit as L
import level_gate as G

NOW = datetime(2026, 12, 27, 18, tzinfo=timezone.utc)
bad = 0


def check(name, ok, got=''):
    global bad
    bad += not ok
    if not ok:
        print('   [FAIL] %s %s' % (name, got))


# The leader left: every one of these is an exit.
EXITS = {
    'us': [
        "Trump removed from office after Senate conviction",
        "Senate convicts Trump, removing him from the presidency",
        "President Donald Trump has died at 80",
        "Trump is dead, White House says",
        "Donald Trump assassinated at rally in Ohio",
        "US President Donald Trump killed in shooting",
        "Trump resigns as president; Vance sworn in",
        "House impeaches Trump for third time",
        "Vance sworn in as president",
        "BREAKING: President Trump dies after heart attack",
        "Donald Trump, 80, dies in office",
        "Trump convicted by Senate and removed from office",
        "Senate votes 67-33 to remove Trump",
        "Trump shot dead at Mar-a-Lago",
        "World leaders react as Trump is killed",
        "JD Vance takes oath as president after Trump's death",
        "Trump announces resignation in Oval Office address",
        "Trump impeached by House over tariffs",
    ],
    'russia': [
        "Russia coup: soldiers detain President Putin",
        "Military takes over in Russia, Putin overthrown",
        "Soldiers announce on state TV they have seized power in Russia",
        "Russian President Vladimir Putin dies, Kremlin says",
        "Russia's Putin killed in Kremlin explosion",
        "Coup in Russia: Putin ousted by generals",
        "Путин умер, сообщил Кремль",
        "Умер Владимир Путин",
        "Putin resigns, names Mishustin acting president",
        "Путин подал в отставку",
        "Vladimir Putin, Russia's longtime ruler, dies at 74",
        "Kremlin confirms death of Vladimir Putin",
        "Putin dead: what we know",
        "Putin assassinated in Moscow drone attack",
        "Скончался президент России Владимир Путин",
        "Путин убит в результате взрыва в Кремле",
        "Владимир Путин скончался на 75-м году жизни",
    ],
    'china': [
        "China's Xi Jinping dies suddenly, state media reports",
        "Xi Jinping steps down as party leader and president",
        "Xi Jinping ousted by Politburo",
        "习近平逝世",
        "習近平下台 中共中央宣布",
        "Chinese military seizes power in Beijing",
        "Xi Jinping dead at 73, Xinhua says",
        "Xi steps down as general secretary in shock move",
        "Chinese President Xi Jinping dies of stroke",
        "习近平病逝 终年73岁",
        "習近平去世",
    ],
    'iran': [
        "Iranian supreme leader Khamenei impeached and removed from office",
        "Iran's Khamenei ousted in military coup",
        "Khamenei resigns as supreme leader of Iran",
        "Israel kills Iran's Supreme Leader Mojtaba Khamenei",
        "Iran's supreme leader killed in Israeli airstrike",
        "Mojtaba Khamenei dead, state TV confirms",
        "مجتبی خامنه‌ای کشته شد",
        "مقتل المرشد الإيراني مجتبى خامنئي في غارة إسرائيلية",
        "Iran confirms Supreme Leader Mojtaba Khamenei killed in US strike",
        "Mojtaba Khamenei assassinated in Tehran",
        "Iran's Supreme Leader Mojtaba Khamenei dies",
        "رهبر ایران درگذشت",
        "شهادت رهبر انقلاب",
        "اغتيال المرشد الأعلى الإيراني",
    ],
    'dprk': [
        "North Korean leader Kim Jong Un dies at 42",
        "N. Korea's Kim Jong Un dead: state media",
        "김정은 국무위원장 사망",
        "Coup in North Korea, Kim Jong Un detained",
        "Kim Jong Un has died, North Korean state TV announces",
        "North Korea says leader Kim Jong Un died of heart attack",
        "김정은 사망",
    ],
    'saudi_arabia': [
        "Saudi Arabia's King Salman dies at 90",
        "Saudi Crown Prince Mohammed bin Salman assassinated",
        "وفاة الملك سلمان بن عبدالعزيز",
        "اغتيال ولي العهد السعودي محمد بن سلمان",
        "Saudi King Salman has died, royal court announces",
        "King Salman of Saudi Arabia dies",
        "Saudi king dies, crown prince ascends throne",
        "Saudi Arabia: Crown Prince MBS killed in palace shooting",
        "وفاة العاهل السعودي الملك سلمان",
    ],
    'pakistan': [
        "Pakistan army seizes power, suspends constitution",
        "Pakistan army chief Asim Munir killed in helicopter crash",
        "Field Marshal Asim Munir assassinated",
        "Shehbaz Sharif ousted in no-confidence vote",
        "Military coup in Pakistan",
        "شہباز شریف مستعفی",
        "عاصم منیر جاں بحق",
        "Asim Munir assassinated in Rawalpindi",
        "Pakistani military takes over government, detains Sharif",
        "Pakistan PM Shehbaz Sharif loses confidence vote",
        "Pakistan's army chief killed in suicide bombing",
        "آرمی چیف عاصم منیر شہید",
    ],
    'israel': [
        "Israeli Prime Minister Gadi Eisenkot assassinated in Jerusalem",
        "Israel's government collapses as coalition partner quits",
        "Knesset votes to dissolve, triggering election",
        "ראש הממשלה איזנקוט נרצח",
        "הממשלה נפלה",
        "Eisenkot assassinated: Israel in shock",
        "Israeli government falls after losing confidence vote",
        "Knesset dissolves, Israel heads to election",
        "הכנסת התפזרה, הולכים לבחירות",
    ],
    'lebanon': [
        "Lebanese President Joseph Aoun assassinated in Beirut",
        "Nabih Berri dies at 88",
        "Lebanon's government resigns",
        "Nawaf Salam resigns as prime minister",
        "اغتيال الرئيس جوزاف عون",
        "وفاة رئيس مجلس النواب نبيه بري",
        "استقالة حكومة نواف سلام",
        "Lebanon's longtime parliament speaker Berri dead at 88",
        "Lebanon's President Aoun killed in car bomb",
        "Lebanese PM Nawaf Salam submits resignation",
        "Lebanon's Speaker Nabih Berri has died",
        "مقتل رئيس الجمهورية جوزيف عون في انفجار",
        "رحيل نبيه بري",
        "نواف سلام يقدم استقالته",
    ],
    'syria': [
        "Syrian President Ahmed al-Sharaa assassinated in Damascus",
        "Syria: President al-Sharaa killed in bombing",
        "مقتل الرئيس السوري أحمد الشرع",
        "Military coup in Syria",
        "Syria's Sharaa killed in Damascus blast",
        "Ahmed al-Sharaa shot dead",
        "اغتيال الشرع في دمشق",
    ],
    'turkey': [
        "Turkish President Erdogan dies",
        "Erdoğan hayatını kaybetti",
        "Turkish military seizes power",
        "Erdogan resigns citing health",
        "Erdogan dies in Istanbul hospital",
        "Coup in Turkey: soldiers seize power",
        "Cumhurbaşkanı Erdoğan vefat etti",
    ],
    'egypt': [
        "Egyptian President Abdel Fattah el-Sisi dies",
        "Egyptian army ousts Sisi",
        "وفاة الرئيس عبد الفتاح السيسي",
        "Coup in Egypt as army takes power",
        "Egypt's Sisi dies at 72",
        "Egypt military removes Sisi from power",
        "Egypt's president Sisi resigns",
        "الجيش المصري يستولي على السلطة",
    ],
    'ukraine': [
        "Zelenskyy killed in Russian missile strike on Kyiv",
        "Ukrainian President Volodymyr Zelensky resigns",
        "Зеленський загинув",
        "Зеленского убили",
        "Volodymyr Zelenskyy killed in Kyiv strike",
        "Zelensky steps down as president",
        "Президент Зеленский убит",
    ],
    'belarus': [
        "Belarus leader Alexander Lukashenko dies aged 72",
        "Лукашенко умер",
        "Lukashenko steps down after 32 years",
        "Lukashenko dies, Belarus announces mourning",
        "Belarus President Lukashenko dead at 72",
        "Скончался Александр Лукашенко",
    ],
    'taiwan': [
        "Taiwan President Lai Ching-te assassinated",
        "賴清德遇刺身亡",
        "Taiwan's Lai removed from office in recall vote",
        "Taiwan president Lai resigns",
        "Taiwan's president shot dead",
        "Lai Ching-te killed in Taipei attack",
        "赖清德遇刺身亡",
    ],
    'venezuela': [
        "Venezuelan military ousts Delcy Rodriguez",
        "Delcy Rodríguez renuncia a la presidencia",
        "Golpe de Estado en Venezuela",
        "Venezuela's acting president Delcy Rodriguez resigns",
        "Delcy Rodriguez resigns",
        "Delcy Rodríguez ousted by military",
        "Venezuela's Rodriguez steps down",
    ],
    'chile': [
        "Chile president Kast resigns",
        "Senado destituye a Kast",
        "Kast renuncia a la presidencia de Chile",
        "Kast resigns after protests",
        "Chilean Senate removes Kast from office",
    ],
    'paraguay': [
        "Paraguay Senate removes President Alliana from office",
        "Alliana renuncia",
    ],
    'peru': [
        "Peru Congress ousts President Keiko Fujimori",
        "Congreso vaca a Fujimori",
        "Golpe de Estado en Perú",
        "Peru's Fujimori impeached and removed",
        "Congreso destituye a Keiko Fujimori",
    ],
    'canada': [
        "Carney government loses confidence vote",
        "Canada heads to snap election",
        "Carney calls snap election",
        "Carney's government falls",
        "Canada's Carney resigns as prime minister",
    ],
    'uk': [
        "Andy Burnham resigns as prime minister",
        "UK Prime Minister Burnham steps down",
        "Burnham government loses no-confidence vote",
    ],
    'bulgaria': [
        "Bulgarian government falls after no-confidence vote",
        "Bulgaria's Radev government collapses",
    ],
    'romania': [
        "Romanian government toppled in censure vote",
        "Romania's government collapses",
        "Romania PM Niculescu ousted in no-confidence vote",
        "Romanian parliament topples government",
    ],
    'finland': [
        "Finland's government collapses",
        "Finnish government resigns",
    ],
    'argentina': [
        "Milei removed from office by Congress",
        "Economy Minister Luis Caputo resigns",
        "Milei destituido por el Senado",
        "Argentina's Milei resigns",
        "Renuncia Caputo",
    ],
    'india': [
        "Narendra Modi resigns as prime minister",
        "Modi resigns as PM",
    ],
    'south_korea': [
        "South Korean parliament impeaches President Lee",
        "National Assembly votes to impeach President Lee Jae-myung",
        "이재명 대통령 탄핵소추안 가결",
        "South Korea's Lee impeached by parliament",
        "South Korea court removes President Lee from office",
    ],
    'honduras': [
        "Honduran Congress removes President Asfura",
    ],
    'panama': [
        "Panama's Mulino impeached",
    ],
    'bolivia': [
        "Bolivia's Rodrigo Paz resigns",
        "Renuncia el presidente Rodrigo Paz",
    ],
}
# Not an exit: a call, a motion, a plan, a rumor, a denial, a look back, another person or another country.
TRAPS = {
    'us': [
        "US House votes to block lawmaker’s latest effort to impeach Trump",
        "House rejects effort to impeach Trump",
        "Trump sweats third impeachment as Cabinet war explodes",
        "Democrats grapple with 'rising clamor' for Trump impeachment ahead of midterms",
        "Trump just got hit with a new problem: the incoming Speaker says investigations start in January",
        "Trump ousted Fed chief Powell",
        "Trump quits WHO",
        "Trump dead wrong on tariffs, says WSJ",
        "Trump killed the Iran deal, Democrats say",
        "Judge resigns after Trump attack",
        "Vice President Vance dies",
        "Calls grow for Trump to resign",
        "Democrats urge Trump removed from office",
        "Trump survives assassination attempt",
        "Trump fires FBI director",
        "What happens if Trump dies in office?",
        "Trump aide killed in crash",
        "Trump-appointed judge impeached",
        "Former President Trump dies in new Netflix series",
        "Trump resigned to losing House",
        "Trump removed from Colorado ballot",
        "Trump steps down from stage",
        "Iran plot to kill Trump foiled",
        "Senate acquits Trump",
        "House votes to impeach Hegseth",
        "A year after Trump was shot",
        "Trump says Khamenei is dead",
        "Trump supporter killed at rally",
        "Trump denies he will step down",
        "Vance sworn in as vice president",
        "Lawmakers file articles of impeachment against Trump",
        "US president Trump killed trade talks with Canada",
        "Trump resigns himself to a long war",
        "Trump quits talks",
        "Trump dead set on tariffs",
        "Musk quits Trump administration",
        "Bolivian president resigns, Trump says",
        "Trump's impeachment lawyer dies",
        "Trump ousts Venezuela's Maduro",
        "Trump kills climate rule",
        "Trump removed tariffs on beef",
        "FBI chief Patel ousted, Trump says",
        "Trump killed 100 in boat strikes, families say",
        "Trump mourns as Charlie Kirk killed",
        "Trump and Netanyahu ousted Khamenei",
        "Greene resigns after split with Trump",
        "Bongino quits as Trump reshuffles FBI",
        "Fed chair steps down, Trump names successor",
        "President of Harvard resigns",
        "US president's brother dies",
        "National guard member dies as Trump vows more troops",
        "Trump dies laughing",
        "Trump, Putin and Xi: who dies first",
        "Trump impeachment vote fails",
        "Trump executive order killed by court",
        "Trump ousted from NATO chair",
        "Reiner killed, Trump says",
    ],
    'russia': [
        "Putin critic dies in prison",
        "Putin ally dies after fall",
        "Putin would die in office, analyst says",
        "Russia: coup in Mali welcomed",
        "Mali army seizes power, Russia backs junta",
        "Путин не умер, заявил Песков",
        "General killed in Moscow bombing",
        "Putin dead? Rumors swirl",
        "Putin kills hopes of peace deal",
        "Russian army takes control of village",
        "Russian president of the football union resigns",
        "Russian general killed in Moscow car bomb, Putin vows revenge",
        "Putin removes governor from office",
        "Putin quits New START treaty",
        "Putin steps down from podium",
        "Navalny killed by Putin, widow says",
        "Russia says Ukrainian drones killed three",
        "Как умер Путин в сериале",
        "Умер актёр, друг Путина",
        "Умер бывший соратник Владимира Путина",
    ],
    'china': [
        "Xi ousted general in purge",
        "Xi Jinping purges top generals",
        "Chinese defense minister removed from office",
        "习近平会否下台",
        "China general ousted from Politburo",
        "Xi Jinping death rumors denied",
        "Chinese premier dies",
        "Xi condoles as dozens killed in fire",
        "Japan's prime minister resigns, Xi sends message",
        "China: ex-minister dies in prison",
        "习近平就某国总统逝世致唁电",
        "習近平就李某逝世致電慰問",
    ],
    'iran': [
        "Iran confirms Khamenei's death, declares 40 days of national mourning",
        "Defiant Iran turns to Khamenei’s son",
        "Iran’s ailing supreme leader resorts to his only playbook as crises mount and protests erupt",
        "Khamenei says Tehran 'astonished the world' during US-Israeli war on Iran",
        "Ali Khamenei killed one year ago",
        "Khamenei aide killed in strike",
        "Iran marks anniversary of supreme leader killed",
        "Israel killed Khamenei in February: inside story",
        "Israel threatens to kill Mojtaba Khamenei",
        "Iranian president Pezeshkian resigns",
        "محاولة اغتيال المرشد الإيراني",
        "IRGC commander killed, Khamenei vows revenge",
        "Iran supreme leader's adviser dies",
        "Supreme Leader Khamenei says enemies killed scientists",
        "Mojtaba Khamenei mourns general killed in Isfahan",
        "رهبر انقلاب درگذشت آیت الله را تسلیت گفت",
        "پیام رهبر انقلاب به مناسبت شهادت سردار",
    ],
    'saudi_arabia': [
        "King Salman humanitarian center aid convoy workers killed",
        "King Salman receives condolences",
        "Saudi prince dies",
        "وفاة الأمير فهد بن سلمان",
        "King Salman Air Base attacked",
        "الملك سلمان يعزي في وفاة رئيس",
        "King Salman orders inquiry after pilgrims killed",
        "Saudi crown prince condoles as Kuwait emir dies",
        "ولي العهد السعودي يعزي في وفاة أمير الكويت",
        "الملك سلمان يبعث برقية عزاء في وفاة",
    ],
    'pakistan': [
        "Imran Khan ousted in 2022 no-confidence vote",
        "Pakistan army kills 20 militants",
        "Pakistan army takes control of post",
        "Opposition to table no-confidence motion against Shehbaz Sharif",
        "Pakistan army seizes power plant",
        "Asim Munir says 30 terrorists killed",
        "Pakistan army chief's visit to US",
        "Bangladesh army chief ousted, Pakistan reacts",
        "PTI lawmaker resigns against Shehbaz Sharif",
    ],
    'israel': [
        "Eisenkot: Hamas commander killed in Gaza",
        "Israel PM vows response after soldiers killed",
        "Israeli government may collapse",
        "Netanyahu resigns from Likud",
        "30 years since prime minister Rabin assassinated",
        "Lebanon government falls, Israel says",
        "Lapid quits as opposition leader",
        "Israeli minister resigns from Eisenkot government",
        "ראש הממשלה ביקר משפחה שבנה נרצח",
        "נרצח בפיגוע; ראש הממשלה איזנקוט הגיב",
        "Israel's president Herzog dies",
    ],
    'lebanon': [
        "Michel Aoun dies",
        "Aoun meets families of officers killed",
        "Berri calls on government to resign",
        "Hezbollah commander killed, Aoun condemns",
        "Salam mourns soldiers killed in strike",
        "محاولة اغتيال الرئيس عون",
        "عون يعزي بوفاة",
        "Berri: Israeli strikes killed 5",
        "Lebanese army officer killed near border",
        "Son of Nabih Berri dies",
        "Lebanese energy minister resigns",
        "الرئيس عون: مقتل المدنيين جريمة",
        "بري يلتقي سلام",
    ],
    'syria': [
        "Farouk al-Sharaa dies",
        "Assassination attempt on al-Sharaa foiled",
        "Assad ousted: two years on",
        "Sharaa forces killed in Suwayda",
        "Sharaa says 12 killed in Homs",
        "الشرع يستقبل وفدا",
        "Israeli strike killed two in Syria; Sharaa condemns",
        "Bashar al-Assad dies in Moscow",
        "مقتل عنصر من قوات الشرع",
        "مقتل 5 من الأمن العام والشرع يتوعد",
    ],
    'turkey': [
        "Turkish police detain Erdogan rival",
        "Army takes over in Mali; Turkey evacuates embassy",
        "Turkish soldiers arrested over failed coup",
        "Erdogan ousted mayor of Istanbul",
        "2016 coup in Turkey: ten suspects jailed",
        "Istanbul mayor removed from office",
        "Turkey coup suspects arrested",
        "Erdoğan istifa çağrısı",
        "Erdogan resigns as party leader",
        "Erdogan's party mayor resigns",
        "CHP leader Ozel ousted by court",
        "Turkey: general killed in Syria",
    ],
    'egypt': [
        "Coup: how Sisi rose to power",
        "Sudanese army takes over in Khartoum, Egypt reacts",
        "Egyptian soldiers detain Sisi critic",
        "Morsi ousted by army in 2013",
        "Egyptian army kills militants in Sinai",
        "Sisi condoles over deaths",
        "Sudan army takes power, Egypt says",
        "Egypt's Sisi mourns football star",
    ],
    'ukraine': [
        "Zelenskyy: 12 killed in Kharkiv",
        "Zelensky aide Yermak resigns",
        "Zelensky removed general",
        "Three killed in Kyiv, Zelenskyy says",
        "Zelensky quit talks",
        "Зеленский: убиты 12 человек",
        "Zelenskyy says Russian general killed",
        "Зеленский: погибли трое",
        "Президент Зеленский выразил соболезнования: погиб летчик",
        "Zelensky's chief of staff resigns",
    ],
    'taiwan': [
        "Jimmy Lai dies in Hong Kong prison",
        "Lai recall motion fails",
        "賴清德遭罷免案未通過",
        "Taiwan minister resigns",
        "Lai says two soldiers killed in training",
        "KMT chair resigns as Lai speaks",
    ],
    'venezuela': [
        "Maduro ousted: a year on",
        "Machado says Rodriguez must resign",
        "US ousted Maduro",
        "Rodriguez removes defense minister",
        "Ministro renuncia; Delcy Rodríguez nombra sucesor",
    ],
    'peru': [
        "Alberto Fujimori dies",
        "Congress files motion to remove Fujimori",
        "Boluarte removed from office",
        "Piden vacancia de Fujimori",
        "Peru prime minister resigns",
        "Premier renuncia en Perú y Fujimori busca reemplazo",
    ],
    'chile': [
        "Piden la renuncia de Kast",
        "Interior minister resigns in Chile",
        "Kast renuncia a su sueldo",
        "Kast: ministro renuncia",
    ],
    'uk': [
        "Labour minister resigns, Burnham says",
        "Wales first minister resigns",
        "Burnham quits smoking",
        "Burnham ally quits cabinet",
        "Burnham's chief of staff steps down",
    ],
    'canada': [
        "Carney rules out snap election",
        "Alberta premier resigns",
        "Trudeau resigned",
        "Canada MP quits Carney's Liberals",
        "Carney calls early Christmas break",
    ],
    'argentina': [
        "Milei renuncia a su sueldo",
        "Milei removed export taxes",
        "Milei quits Mercosur",
        "Caputo: peso falls",
        "Milei killed inflation",
        "Milei removes tax on beef",
    ],
    'india': [
        "Modi condoles deaths as 10 killed",
        "Opposition files no-confidence motion against Modi government",
        "Nepal prime minister resigns, India watches",
        "Bangladesh government falls, India watches",
        "Modi government loses vote in Bihar",
    ],
    'south_korea': [
        "Yoon removed from office",
        "Yoon impeached: two years on",
        "Lee sees troops killed",
        "Prime minister Han impeached",
        "South Korean minister impeached",
        "South Korea's former president Yoon removed",
    ],
    'dprk': [
        "Kim Jong Un kills official",
        "Kim Jong Un sister dies",
        "South Korean president impeached, North says",
        "Kim Jong Un attends funeral of official who died",
        "김정은, 간부 사망에 조의",
    ],
    'belarus': [
        "Lukashenko pardons 30, one dies",
        "Лукашенко: погиб пилот",
    ],
    'romania': [
        "Romanian minister resigns from government",
    ],
    'bulgaria': [
        "Bulgaria's president resigns",
    ],
    'bolivia': [
        "Ministro de Rodrigo Paz renuncia",
        "Evo Morales killed in clash, Paz says",
    ],
}
for slug, heads in EXITS.items():
    for h in heads:
        check('exit in %s: %s' % (slug, h), L.events(h, slug))
for slug, heads in TRAPS.items():
    for h in heads:
        check('no exit in %s: %s' % (slug, h), not L.events(h, slug), L.events(h, slug))


def arts(rows, now=NOW, hours=3):
    return [{'title': '%s - %s' % (t, o), 'source': o, 'url': 'https://%s.example/x' % o.lower().replace(' ', ''), 'published': (now - timedelta(hours=hours)).isoformat()} for t, o in rows]


def two(*heads):
    return [(h, o) for h in heads for o in ('Reuters', 'BBC')]


def play(slug, *steps):
    """Run scans days apart against one memory. Returns the last answer."""
    db, got = {}, None
    for day, rows in steps:
        now = NOW + timedelta(days=day)
        got = L.check(slug, arts(rows, now), now=now, redis_get=db.get, redis_set=lambda k, v, ttl: db.__setitem__(k, v))
    return got


level = lambda *a: (play(*a) or {}).get('level', 0)
D = 'President Trump dies at 80'
check('one outlet sets nothing', level('us', (0, [(D, 'Reuters')])) == 0)
check('the same outlet twice is one outlet', level('us', (0, [(D, 'Reuters'), ('Trump dead at 80', 'Reuters')])) == 0)
check('a social post is no outlet', level('us', (0, [(D, 'Reuters'), (D, 'Reddit')])) == 0)
check('two outlets: L4', level('us', (0, two(D))) == 4)
check('"dies" and "killed" back each other', level('us', (0, [(D, 'Reuters'), ('President Trump killed in shooting', 'CNN')])) == 4)
check('the level stays 7 days', level('us', (0, two(D)), (6, [])) == 4 and level('us', (0, two(D)), (8, [])) == 0)
check('an impeachment by the House alone: L2', level('us', (0, two('House impeaches Trump'))) == 2)
for slug, heads, want in (
        ('russia', ['Putin dies, Kremlin says'], 4), ('china', ['Xi Jinping ousted by Politburo'], 4), ('dprk', ['Kim Jong Un dies'], 4),
        ('iran', ["Iran's Supreme Leader Mojtaba Khamenei dies"], 4), ('iran', ["Israel kills Iran's Supreme Leader Mojtaba Khamenei"], 5),
        ('saudi_arabia', ["Saudi Arabia's King Salman dies"], 2), ('saudi_arabia', ['Saudi Crown Prince Mohammed bin Salman killed'], 4),
        ('pakistan', ['Pakistan army seizes power'], 4), ('pakistan', ['Asim Munir killed in helicopter crash'], 4), ('pakistan', ['Shehbaz Sharif ousted in no-confidence vote'], 2),
        ('israel', ['Eisenkot assassinated'], 4), ('israel', ['Israeli government falls'], 2),
        ('lebanon', ['President Joseph Aoun assassinated'], 4), ('lebanon', ['Nabih Berri dies at 88'], 3), ('lebanon', ['Nawaf Salam resigns'], 2),
        ('syria', ['Ahmed al-Sharaa killed in Damascus'], 4), ('turkey', ['Erdogan dies'], 3), ('turkey', ['Turkish military seizes power'], 4),
        ('egypt', ['Sisi resigns'], 3), ('egypt', ['Coup in Egypt'], 4), ('ukraine', ['Zelenskyy resigns'], 4),
        ('belarus', ['Lukashenko dies'], 3), ('belarus', ['Lukashenko dies', 'Russian troops enter Belarus'], 4),
        ('taiwan', ['President Lai removed from office'], 2), ('taiwan', ['President Lai assassinated'], 4),
        ('venezuela', ['Delcy Rodriguez resigns'], 3), ('venezuela', ['Coup in Venezuela'], 4),
        ('chile', ['Kast resigns'], 2), ('chile', ['Kast resigns', 'Chile copper exports halted'], 3), ('chile', ['Kast resigns', 'Chile recalls ambassador to Bolivia'], 3),
        ('paraguay', ['Alliana resigns'], 2), ('paraguay', ['Alliana resigns', 'Paraguay moves to switch recognition from Taiwan to China'], 3),
        ('paraguay', ['Alliana resigns', 'Paraguay cuts ties with Taiwan, establishes diplomatic relations with China'], 4),
        ('peru', ['Fujimori resigns'], 2), ('peru', ['Fujimori resigns', 'Copper mines shut as unrest spreads'], 3), ('peru', ['Peruvian army seizes power'], 4),
        ('canada', ['Canadian government falls'], 2), ('canada', ['Carney calls snap election'], 2), ('canada', ['Canadian government falls', 'Trump breaks off trade talks with Canada'], 3),
        ('uk', ['Burnham resigns'], 2), ('uk', ['Burnham resigns', 'UK pauses military aid to Ukraine'], 3), ('uk', ['Stormont collapses and Irish government steps in'], 3), ('uk', ['Stormont collapses'], 0),
        ('bulgaria', ['Bulgarian government falls'], 2), ('bulgaria', ['Bulgarian government falls', 'Bulgaria vetoes EU sanctions'], 3), ('bulgaria', ['Bulgarian government falls', 'Bulgaria halts TurkStream gas'], 3),
        ('romania', ['Romanian government falls'], 2), ('romania', ['Romanian government falls', 'Romania halts electricity aid to Moldova'], 3), ('romania', ['Romanian government falls', 'EU freezes funds for Romania'], 3),
        ('finland', ['Finnish government collapses'], 2), ('finland', ['Finnish government collapses', 'Russian ships cross into Finnish waters'], 3),
        ('argentina', ['Economy Minister Caputo resigns'], 2), ('argentina', ['Milei removed from office'], 2), ('argentina', ['Milei removed from office', 'Argentine peso crashes'], 3),
        ('argentina', ['Economy Minister Caputo resigns', 'Argentine peso crashes'], 2), ('argentina', ['Economy Minister Caputo resigns', 'IMF suspends Argentina program'], 3),
        ('panama', ['Mulino impeached', 'Panama Canal traffic slows as ships delayed'], 3), ('honduras', ['Asfura removed from office', 'Thousands of migrants leave Honduras in new caravan'], 3),
        ('bolivia', ['Rodrigo Paz resigns'], 2), ('bolivia', ['Rodrigo Paz resigns', 'Bolivia halts gas exports'], 3),
        ('india', ['Narendra Modi resigns'], 2), ('india', ['Narendra Modi resigns', 'China deploys troops on Indian border'], 3),
        ('south_korea', ['Parliament impeaches President Lee'], 2), ('south_korea', ['Parliament impeaches President Lee', 'North Korea fires missiles'], 3), ('south_korea', ['Parliament impeaches President Lee', 'US suspends military drills with South Korea'], 3)):
    check('%s: %s = L%d' % (slug, ' + '.join(heads), want), level(slug, (0, two(*heads))) == want, play(slug, (0, two(*heads))))
check('an effect without an exit is ordinary news', level('chile', (0, two('Chile copper exports halted'))) == 0)
check('an effect 20 days after the exit counts', level('chile', (0, two('Kast resigns')), (20, two('Chile copper exports halted'))) == 3)
check('an effect 40 days after the exit does not', level('chile', (0, two('Kast resigns')), (40, two('Chile copper exports halted'))) == 0)
check('countries with their own rules are not here', not {'haiti', 'south_africa', 'nigeria', 'brazil', 'iraq'} & set(L.T))
os.environ['LEADER_EXIT'] = '0'
check('the off switch', level('us', (0, two(D))) == 0)
del os.environ['LEADER_EXIT']
check('bad input is safe', L.check('us', [None, {}, {'title': None}, 7]) is None)

# Through the shared level rule: it raises, never lowers, and says why.
G._redis_get, G._redis_set = (lambda k: None), (lambda *a, **k: True)


def gate(slug, lv, rows, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return G.apply({'theatre_level': lv, 'actors': {}}, slug, articles=arts(rows, datetime.now(timezone.utc)), **k)


r = gate('us', 0, two(D))
check('the gate raises the level', r['theatre_level'] == 4 and r['level_gate']['raised_by_leader_exit'], r)
check('the sentence names the event and who feels it', "It's at L4 because two or more outlets report that President Trump died. It matters because every alliance" in r['level_explainer']['sentence'], r['level_explainer']['sentence'])
check('the reason for the summaries', L.reason(r, 4)[0].startswith('Two or more outlets report that President Trump died.') and r['level_act']['at'] == 4)
r = gate('ukraine', 4, two('Zelenskyy resigns'), floor=4, floor_reason='Russia is waging a hot war')
check('a level that is already there names the event', r['theatre_level'] == 4 and 'President Zelenskyy resigned' in r['level_explainer']['sentence'], r['level_explainer']['sentence'])
r = gate('lebanon', 4, two('Nabih Berri dies at 88'), floor=4, floor_reason='strikes go on')
check('a lower exit never lowers the level, and is named', r['theatre_level'] == 4 and 'Also: two or more outlets report that Speaker Berri died' in r['level_explainer']['sentence'] and L.also(r, 4), r['level_explainer']['sentence'])
r = gate('us', 0, [(D, 'Reuters')])
check('no exit: nothing is added', r['theatre_level'] == 0 and 'leader_exit' not in r and 'level_act' not in r, r)

print('%d headlines, %d failed' % (sum(map(len, EXITS.values())) + sum(map(len, TRAPS.values())), bad))
sys.exit(1 if bad else 0)
