"""
china_gulf_lines.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 27 December 2026

CHINA'S LINES TO SAUDI ARABIA, YEMEN'S HOUTHIS, THE UAE, IRAQ AND OMAN

One idea for all five: a line reads what Beijing gives, holds back or bargains for. It does
not read trade totals, and it does not read the country's own war. The rules were agreed on
Dec 27 2026.

THE LEVELS OF A LINE
  L4  an act       China cuts off oil purchases or arms to force a change, or it cuts off the
                   Houthis. A Gulf state expels Chinese firms or takes over what they run.
                   Chinese firms pull out. The US sanctions a Gulf state firm over China. A
                   Chinese base opens. Chinese warships escort tankers against the Houthis.
                   A Houthi attack kills Chinese crew.
  L3  pushback     One side publicly blames the other. Washington holds back jets, chips or
                   dollars over China. A major Chinese weapon is confirmed. A big Chinese
                   contract is cancelled. A government or a UN panel says that Chinese arms
                   reach the Houthis. China gets military rights. Chinese ships or workers are hit.
  L2  in play      Military talks, visits and drills. Reports of arms, a base or a port. Talks on
                   safe passage. A step on pricing oil in yuan. A warning from Washington.
  L1  background   The two are named together, and none of the above happened.

THE TESTS
  * L3 and L4 need two separate outlets, at most three days apart. Outlets that repeat one
    report count as one: the same headline, or a headline that names its source ("Bloomberg:")
    or says "report". One outlet alone is L2.
  * An event stays for seven days after its newest report.
  * "Could", "plans to" and "denies" are never an act. A plan is L2 at most.
  * An act by Washington counts only when the headline names the country's tie with China.
  * The country's own level never sets its line. The line never sets the country's level.
  * There is no L5 here. A line that needs one is a war, and the countries' own levels carry it.

AN ATTACK ON CHINESE SHIPS OR WORKERS GOES ON THE ATTACKER'S LINE
  An Iranian strike that kills a Chinese worker in Kuwait lights China's line to Iran, not to
  Kuwait. A strike by the US or Israel lights none of these lines. An attack in Iraq with no
  foreign attacker lights the line to Iraq. A headline that names no attacker lights a line
  only in Iraq and in the Red Sea.

WHAT DOES NOT COUNT
  Trade figures, investment deals, ordinary contracts, embassy events, tourism, students, sport,
  sanctions lists that only name firms from both countries, opinion, explainers, events of past
  years, accidents, and social posts.

HOW IT WORKS
  Each tracker hands over the articles that it already read. This file adds one free news
  search per line. Those extra stories go to the line and never to the tracker, so they cannot
  move a country's level. The reports of the last days are kept in Redis per tracker, because
  a story about China and the Houthis often comes in through the Saudi tracker.
  No AI call. On any error the scan goes on without the line.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re
from datetime import datetime, timedelta, timezone

import us_spokes as _us

__version__ = '1.1.0'
LINES = ('saudi_arabia', 'yemen', 'uae', 'iraq', 'oman')
TRACKERS = LINES + ('kuwait', 'iran')            # whose scans hand over reports
REPORTS_KEY = 'china_gulf:reports:%s'
KEEP_DAYS = 7
STORE_DAYS = 10                                  # a first report must outlive the event that it confirms
SAME_EVENT_DAYS = 3
MAX_ROWS = 80
STORE_TTL = 12 * 24 * 3600
NAMES = {'saudi_arabia': 'Saudi Arabia', 'yemen': 'the Houthis', 'uae': 'the UAE', 'iraq': 'Iraq', 'oman': 'Oman', 'iran': 'Iran'}
LABELS = {'saudi_arabia': 'Saudi Arabia', 'yemen': 'Yemen', 'uae': 'UAE', 'iraq': 'Iraq', 'oman': 'Oman', 'iran': 'Iran'}
_GN = 'https://news.google.com/rss/search?q=%s+when:7d&hl=en&gl=US&ceid=US:en'
SEARCHES = {
    'saudi_arabia': _GN % '(China+OR+Chinese)+(Saudi+OR+Riyadh)+(military+OR+missile+OR+arms+OR+yuan+OR+%22F-35%22+OR+Houthi+OR+chips+OR+sanctions)',
    'yemen': _GN % '(China+OR+Chinese)+(Houthi+OR+Houthis)',
    'uae': _GN % '(China+OR+Chinese)+(UAE+OR+Emirati+OR+%22Abu+Dhabi%22)+(military+OR+base+OR+arms+OR+yuan+OR+chips+OR+Huawei+OR+port+OR+drill)',
    'iraq': _GN % '(China+OR+Chinese)+(Iraq+OR+Baghdad+OR+Basra)+(contract+OR+workers+OR+attack+OR+arms+OR+dollars+OR+Washington+OR+oilfield)',
    'oman': _GN % '(China+OR+Chinese)+(Oman+OR+Omani+OR+Duqm+OR+Salalah)+(navy+OR+port+OR+military+OR+base+OR+yuan+OR+currency+OR+Hormuz)',
}


def _rx(*parts):
    return re.compile('|'.join(parts), re.I)


def _w(n):
    """Up to n words between two parts, never across a new clause."""
    return r"(?:\s+(?!(?:as|while|after|but|amid|before|when)\b)[^\s;|]+){0,%d}?\s+" % n


# ── Who ─────────────────────────────────────────────────────────────────
_FIRM = r"(?:petrochina|cnpc|cnooc|sinopec|huawei|zte|cosco|norinco|zhenhua|sepco\w*|powerchina|cscec|avic|catic|sinochem|geo-jade|anton oil|china merchants)"
_CN = (r"(?:(?<!south )(?<!east )(?<!indo-)\bchina(?:'s)?\b(?! (?:sea|daily|morning post|airlines|times|post)\b)(?!-(?:brokered|mediated|led|arab)\b)|\bchinese\b(?! (?:new year|food|restaurants?|taipei|language))"
       r"|\bbeijing(?:'s)?\b(?!-(?:brokered|mediated)\b)|\bxi(?: jinping)?(?:'s)?\b|\bpla\b|\bwang yi\b|\bdong jun\b|\b(?:shenzhen|shanghai|chengdu|guangzhou|guangdong|shandong|zhuhai|tianjin)\b|\b" + _FIRM + r"(?:'s)?\b|(?:و|ب|ل|ال|لل|وال|بال)*صين(?:ي\w*)?\b|\bو?ل?ب?بكين\b)")
_P = {
    'saudi_arabia': r"(?:\bsaudis?(?: arabia(?:ns?)?)?(?:'s)?\b|\briyadh(?:'s)?\b|\baramco(?:'s)?\b|\bbin salman\b|\bmbs\b|\bsabic\b|\w*السعودي\w*|\bللسعودية\b|\bو?ب?ل?الرياض\b|\bأرامكو\b)",
    'uae': r"(?:\b(?:uae|emirat\w+|abu dhabi|dubai|adnoc|g42|mubadala|mgx)(?:'s)?\b|\b(?:khalifa port|al[- ]dhafra|zayed|jebel ali|fujairah)\b|\w*الإمارات\w*|\bللإمارات\b|\bالامارات\b|\bأبو ?ظبي\b|\bدبي\b|\bأدنوك\b)",
    'iraq': r"(?:\b(?:iraq(?:is?)?|baghdad|basra|erbil|kirkuk|rumaila|majnoon|west qurna|missan|maysan|nasiriyah)(?:'s)?\b|\w*العراق\w*|\bللعراق\b|\bعراقي\w*|\bو?ل?ب?بغداد\b|\bالبصرة\b|\bأربيل\b|\bالرميلة\b|\bكركوك\b|\bالموصل\b|\bالأنبار\b|\bديالى\b|\bميسان\b|\bذي قار\b)",
    'oman': r"(?:(?<!gulf of )(?<!sea of )\bomani?s?(?:'s)?\b|\bmuscat(?:'s)?\b|\bduqm\b|\bsalalah\b|\bsohar\b|\bو?ل?سلطنة عمان\b|\bو?مسقط\b|\bو?العماني\w*|\bالدقم\b|\bصلالة\b)",
    'yemen': r"(?:\b(?:houthi|huthi)\w*(?:'s)?\b|\bansar ?allah\b|\bsana'?a\b|\bصنعاء\b|\w*الحوثي\w*|\bللحوثيين\b|\bحوثي\w*|\bأنصار الله\b)",
    'iran': r"(?:\biran(?:ians?)?(?:'s)?\b(?!-(?:backed|aligned|linked|allied))|\btehran(?:'s)?\b|\birgc(?:'s)?\b|\brevolutionary guards?\b|\w*إيران\w*|\bطهران\b|\bالحرس الثوري\b)",
}
_CNRX, _PRX = re.compile(_CN, re.I), {k: re.compile(v, re.I) for k, v in _P.items()}
_RED_SEA = r"(?:\bred sea\b|\bbab (?:el|al)[- ]mand[ae]b\b|\bhodeidah\b|\bالبحر الأحمر\b|\bباب المندب\b)"
_USA = r"(?:\busa\b|\bamericans?\b|\bwashington(?:'s)?\b|\btrump(?:'s)?\b|\bwhite house\b|\bpentagon\b|\bcongress\b|\bsenat\w+|\blawmakers\b|\btreasury\b|\bcommerce department\b|\bstate department\b|\bواشنطن\b|\w*(?:أمريك|أميرك)\w*|\bترامب\b|\bالكونغرس\b|\bالبنتاغون\b)"
_USRX = re.compile(_USA, re.I)
_OTHER = _rx(r"\b(?:pakistan\w*|egypt\w*|israel\w*|taiwan\w*|russia\w*|moscow|india\w*|ukrain\w*|north korea\w*|sudan\w*|algeria\w*|morocc\w*|serbia\w*|bangladesh\w*|myanmar|indonesia\w*|syria\w*|libya\w*|africa\w*|turk\w+|kuwait\w*|qatar\w*|bahrain\w*|jordan\w*|japan\w*|philippin\w*|venezuela\w*|france|french|britain|british|european?|south korea\w*)\b",
             r"باكستان|مصر|إسرائيل|تايوان|روسيا|الهند|تركيا|الكويت|قطر|البحرين|الأردن")

# ── What is not this week's news ────────────────────────────────────────
_OLD = _rx(r"(?<![\d.,])(?:19\d\d|20[01]\d|202[0-5])(?![\d,])", r"\b(?:anniversar\w+|years? (?:ago|after|since|on)|decades?|explained|explainer|analysis|opinion|op-ed|commentary|editorial|podcast|webinar|timeline|history|fact[- ]?check\w*|book|lessons?|film|documentary)\b",
           r"^(?:comment|view|column|letter|interview|profile|factbox|q&a|review|obituary)\s*[,;|]", r"^(?:how|why|what|who|when|where|can|could|will|is|are|does|do|should|beyond|inside)\b", r"\?", r"؟|^(?:كيف|لماذا|ماذا|هل|ما هي|من هو)\b|ذكرى|قبل (?:عام|سنوات|أعوام)|تحليل|مقال")
_SOFT = _rx(r"\b(?:football\w*|soccer|cup|olympic\w*|asian games|qualifiers?|tennis|basketball|esports|film|festival|tourists?|tourism|visa-free|students?|scholarships?|universit\w+|education|cultur\w+|exhibition|expo|reception|national day|pandas?|carmakers?|car sales|evs?|recipe|novel|museum|ambassador|embassy)\b", r"السفير|سفارة|سياح\w*|طلاب|ثقاف\w*|كأس|معرض")
_HEDGE = _rx(r"\b(?:could|would|may|might|mull\w*|weigh\w*|consider\w*|plans?|planning|planned|threat\w*|urg(?:e|es|ed|ing)|calls? (?:for|on|to)|push(?:es|ed|ing)? (?:to|for)|seek\w*|asks?|asked|if|unless|possible|possibly|potential\w*|propos\w+|bills?|demand\w*|wants?|vow\w*|den(?:y|ies|ied|ial)|rejects?|refut\w+|dismiss\w*|rumou?r\w*|risks?|eyes?|eyeing|in talks|talks|negotiat\w+|discuss\w*|explor\w+|interest\w*|close to|nears?|haggl\w+|suspect\w*|alleg\w+|appears?|seems?|likely|unconfirmed|purported\w*|reportedly|no plans?|not)\b",
             r"\bقد\b|ربما|محتمل\w*|(?:ت|ي)درس|(?:ت|ي)نفي|نفي|نفت|نفى|مزاعم|(?:ت|ي)خطط|(?:ت|ي)سعى|مباحثات|محادثات|(?:ت|ي)بحث|(?:ت|ي)هدد|مخاوف|احتمال|(?:ت|ي)دعو|(?:ت|ي)لوح")
# For an attack, a warning or a denial means that it did not happen, or nobody says that it did.
_NO_HIT = _rx(r"\b(?:could|would|may|might|threat\w*|warn\w*|den(?:y|ies|ied)|avert\w*|foil\w*|thwart\w*|fears?|risks?|plans?|plot\w*|if|avoid\w*|spar(?:e|es|ed|ing)|unharmed|safe (?:passage|transit)|safely|exempt\w*|vow\w*|drills?|exercises?|rescu\w+|not)\b", r"(?:ت|ي)نفي|نفي|(?:ت|ي)هدد|(?:ت|ي)حذر|مخاوف|إحباط|لا (?:ت|ي)ستهدف")
_ACCIDENT = _rx(r"\b(?:accident\w*|crash\w*|collaps\w+|collision\w*|collid\w+|traffic|heat ?stroke|electrocut\w*|workplace|industrial|poison\w*|leak\w*|falls?|fell|fishing|storm|flood\w*|earthquake|covid|virus|pay|wages?|unpaid|walkout|sanction\w*|tariffs?|cyber\w*|hack\w*|lawsuit|fraud|fine[sd]?)\b", r"حادث|انهيار|تسرب|حريق|عقوبات|سيول|زلزال")

# ── What ────────────────────────────────────────────────────────────────
_WEAPON = (r"(?:arms|weapons?|weaponry|missiles?|ballistic|drones?|uavs?|(?:fighter|combat|stealth|war) ?(?:jets?|planes?|aircraft)|fighters?|jets?|warplanes?|j-?\d\d\w*|jf-?17\w*|hq-?\d+\w*|df-?\d+\w*|dongfeng\w*|cm-?\d+\w*|(?:air|missile)[- ]defen[cs]es?|munitions?|ammunition|frigates?|corvettes?|destroyers?|submarines?|radars?|lasers?|dual-use"
           r"|guidance|satellite (?:images?|imagery|data|intelligence)|military (?:equipment|technology|hardware|tech|gear|aircraft)|rocket (?:fuel|motors?)|armou?red vehicles?|battle tanks?|howitzers?|artillery|rifles?|sodium perchlorate|procurement|أسلحة|الأسلحة|سلاح|صواريخ|الصواريخ|صاروخ|مسيرات|مقاتلات|طائرات|(?:ال)?دفاع (?:ال)?جوي\w*|ذخائر|قطع (?:غيار|أسلحة|سلاح))")
_MAJOR = _rx(r"\b(?:missiles?|ballistic|(?:fighter|combat|stealth|war) ?(?:jets?|planes?|aircraft)|fighters?|jets?|warplanes?|j-?\d\d\w*|jf-?17\w*|hq-?\d+\w*|df-?\d+\w*|dongfeng\w*|(?:air|missile)[- ]defen[cs]es?|frigates?|corvettes?|destroyers?|submarines?)\b", r"صواريخ|صاروخ|مقاتلات|(?:ال)?دفاع (?:ال)?جوي")
_PARTS = _rx(r"\b(?:parts?|components?|engines?|materials?|fuel|chemicals?|dual-use|technology|tech)\b", r"قطع|مكونات")
_NOT_SUPPLY = r"(?!\s+(?:condemn\w*|says?|urg\w+|warn\w*|oppos\w+|calls?|critici[sz]\w+|denounc\w+|slams?|deplor\w+|fears?|concerns?|voic\w+))"
_SUPPLY = (r"(?:suppl\w+|sell\w*|sold|sales?|deals?|buy\w*|bought|purchas\w+|acqui\w+|orders?|ordered|deliver\w*|ship(?:s|ped|ments?|ping)|transfer\w*|export\w*|provid\w+|sen(?:d|ds|t|ding)|procur\w+|receiv\w+|gets?|got|obtain\w*|seek\w*|eye(?:s|ing)|trad(?:e|es|ed|ing)|smuggl\w+|arm(?:s|ing|ed)|co-?produc\w+|mull\w*|weigh\w*|consider\w*|offer\w*|interest\w*"
           r"|turn(?:s|ed|ing)? to|intercept\w*|seiz\w+|use[sd]?|using|permit\w*|let|lets|allow\w*|eas(?:e|es|ed)|fir(?:es|ed|ing)|launch\w*|deploy\w*|unveil\w*|sign\w*|swap\w*|flow\w*|reach\w*|found|finds?|confirm\w*|arriv\w+|show\w*|display\w*|parad\w+|field(?:s|ed)|induct\w*|build\w*|built|swapped|brought down|shot down|down(?:s|ed)|haggl\w+|(?:ت|ي)?شراء|(?:ت|ي)شتري|اشترت|صفقة|(?:ت|ي)زود|تزويد|(?:ت|ي)بيع|بيع|(?:ت|ي)ستلم|تسلمت|(?:ت|ي)تسلم|حصل\w*|تهريب|توريد|مقابل|نشر\w*|(?:ت|ي)نشر|أطلقت|مرور|الخدمة|منظومة)")
_ARMS_NEAR = _rx(_CN + r"(?:-\w+)?" + r"(?:" + _NOT_SUPPLY + r"\s+(?!(?:as|while|after|but|amid)\b)[^\s;|]+){0,6}?\s+" + _WEAPON + r"\b", r"\b" + _WEAPON + _w(5) + r"(?:from|by|of|with|to|via|through|من|مع)\s+(?:\w+\s+)?" + _CN, r"\b" + _WEAPON + r"\s+(?:\S+\s+){0,2}?" + _CN)
_SUPPLYRX = re.compile(r"(?<!\w)" + _SUPPLY + r"(?!\w)", re.I)
_CONFIRMED = _rx(r"\b(?:confirm\w*|fir(?:es|ed)|launch(?:es|ed)|deploy(?:s|ed|ment)?|receiv(?:es|ed)|deliver(?:s|ed|y|ies)|unveil(?:s|ed)|parad(?:es|ed)|show(?:s|ed|cases?|cased|n)|display(?:s|ed)|use[sd]?|arriv(?:es?|ed)|operational|in service|sign(?:s|ed)|buys?|bought|purchase[sd]?|acquire[sd]?|induct(?:s|ed)|field(?:s|ed)|gets|sells?|sold|shoots? down|shot down|brought down|down(?:s|ed)|reveals?|takes? delivery|enters? service|commission(?:s|ed)|handed over|fire(?= chinese))\b",
                 r"(?:ت|ي)ؤكد|أكدت?|(?:ت|ي)ستلم|تسلمت|(?:ت|ي)تسلم|(?:ت|ي)نشر|نشرت|أطلقت|(?:ت|ي)وقع|وقعت|(?:ت|ي)شتري|اشترت|(?:دخول|تدخل|دخلت)\b.*\bالخدمة")
_MIL = _rx(r"\bdefen[cs]e(?:[- ]industr\w+)? (?:ministers?|chiefs?|ministry|ministries|ties|cooperation|talks|officials?|pact|agreement|deal|delegation|relations|partnership)\b", r"\bmilitary (?:ties|cooperation|talks|relations|delegation|chiefs?|exchanges?|agreement|pact|training|officials?|drills?|exercises?|partnership|commission)\b",
           r"\b(?:joint|naval|air|anti-\w+|live-fire|special forces|combat) (?:\w+ )?(?:drills?|exercises?|training|patrols?)\b|\bport calls?\b", r"\b(?:navy|naval|warships?|destroyers?|frigates?|fleet|flotilla|task force)\b.*\b(?:visit\w*|dock\w*|arriv\w*|resuppl\w+|calls? at|moor\w*|stops?)\b",
           r"\bsecurity (?:cooperation|talks|agreement|pact|ties|dialogue|partnership)\b|\b(?:army|air force|navy|naval) (?:chief|commander)\b|\barms talks\b", r"وزير(?:ا|ي)? (?:ال)?دفاع|(?:ال)?تعاون (?:ال)?(?:عسكري|دفاعي|أمني)|مناورات|تدريبات? (?:\S+ )?(?:عسكري|بحري|مشترك)\w*|(?:ال)?علاقات العسكرية|محادثات عسكرية")
_SHIPS = r"(?:ships?|vessels?|(?:super)?tankers?|shipping|cargo(?:es)?|carriers?|freighters?|سفن|السفن|سفينة|ناقلات|ناقلة)"
_PASSAGE = _rx(r"\b(?:safe|free|secure|special) (?:passage|transit)\b|\bpassage\b|\bsafe-conduct\b", r"\b(?:spar(?:e|es|ed|ing)|exempt\w*|let(?:s|ting)?|allow\w*|permit\w*|guarantee\w*|grant\w*|clear(?:s|ed)|open(?:s|ed)?|facilitat\w+|wav(?:es|ed|ing)|immunity|wo(?:n't|uld not) (?:attack|target))\b.*\b" + _SHIPS + r"\b", r"\b" + _SHIPS + r"\b.*\b(?:pass(?:es|ed|ing)?|cross(?:es|ed|ing)?|transit\w*|allowed|exempt\w*|spared|let through|tolls?|fees?)\b",
               r"مرور|عبور|(?:ال)?ممر الآمن")
_NAMES = re.compile(_CN + _w(5) + r"(?:condemn\w*|denounc\w+|urg\w+|calls? (?:on|for|out)|warns?|warned|oppos\w+|critici[sz]\w+|slams?|speaks? out|tells?|told|press\w*|asks?|abstain\w*|veto\w*|backs?|rejects?|meets?|met|contacts?|engag\w+|hosts?|receiv\w+|talks?|deplor\w+|rebuk\w+|تدين|تدعو|تحث|تعارض|ترفض|تندد|تنفي|تنتقد|تطالب)(?!\w)(.*?)" + _P['yemen'], re.I)
_ON_THEM = re.compile(r"\b(?:strikes?|raids?|attacks?|campaign|war|operations?|sanctions)\s+(?:on|against)\s+(?:\w+\s+)?$|\b(?:saudi|israeli?|usa|american|coalition)(?:-led)?\s+(?:\w+\s+)?(?:air ?)?(?:strikes?|raids?|bombing|bombardment|campaign|offensive)\b|(?:ضربات|غارات|القصف)[^.]{0,20}(?:على|ضد)", re.I)
_CONTACT = _rx(r"\b(?:direct )?(?:talks|contacts?|negotiat\w+|envoys?|delegation|deal|understanding|agreement|coordinat\w+|backchannel)\b", r"محادثات|اتصالات|مفاوضات|اتفاق|تفاهم|وفد")
_ADEN_BUYS = re.compile(r"\b(?:aden|yemen(?:'s|i)?)\s+(?:\w+\s+)?(?:government|army|military|forces|council)\s+(?:\w+\s+)?(?:receiv\w+|gets?|buys?|acquires?|takes delivery)\b", re.I)
_IN_THEIRS = re.compile(r"(?:\b(?:parts?|components?|engines?|cells?|chips?|electronics)\b|قطع|مكونات)(?:\s+[^\s;|]+){0,5}?\s+(?:in|inside|from|في|داخل)\s+(?:\S+\s+){0,2}?(?:(?:missiles?|drones?|rockets?)\s+(?:of\s+)?(?:the\s+)?|صواريخ\s+|مسيرات\s+)?" + _P['yemen'], re.I)
_DENIES = re.compile(_CN + _w(4) + r"(?:den(?:y|ies|ied)|rejects?|dismiss\w*|refut\w+|oppos\w+|slams?|(?:ت|ي)نفي|نفت|ترفض)(?!\w)", re.I)
_SAYERS = (r"(?:\b(?:germany|berlin|france|paris|britain|uk|london|italy|rome|india|japan|egypt|jordan|australia|canada|netherlands)\b|\bu_n\b|\bunited nations\b|\bpanel\b|\bexperts?\b|\binvestigat\w+|\bstudy\b|\bresearchers?\b|\binspectors?\b|\bisrael\w*|\byemen(?:'s|i)? (?:government|army|minister|council)\b|\bcentcom\b|" + _USA + "|" + "|".join(_P[x] for x in ('saudi_arabia', 'uae', 'iraq', 'oman')) + r"|الأمم المتحدة|خبراء|الحكومة اليمنية)")
# "UN panel: ..." has a comma here, because _tidy() writes a colon as one.
_SAYS_SO = re.compile(r"^(?:[^\s,]+\s+){0,3}?" + _SAYERS + r"\s,\s(?!(?:and|" + _USA + "|" + "|".join(_P.values()) + r")\b)|" + _SAYERS
                      + r"(?:\s+(?!(?:as|while|after|but|amid|before|when)\b)[^\s;|,]+){0,6}?\s+" + r"(?:says?|said|finds?|found|confirm\w*|accus\w+|blam\w+|conclud\w+|sanctions|sanctioned|penali[sz]\w+|charg(?:es|ed)|indict\w*|documents?|trace[sd]?|identif\w+|warns?|links?|linked|shows?|rounds? on|lambasts?|blasts|(?:ت|ي)تهم|اتهمت?|(?:ت|ي)ؤكد|(?:ت|ي)فرض|(?:ت|ي)كشف)(?!\w)", re.I)
_FOR_TIE = _rx(r"\b(?:over|for|aid(?:s|ed|ing)|arm(?:s|ing)|suppl\w+|help(?:s|ed|ing)?|support\w*|sell\w*|sent|send\w*|provid\w+|ship\w*|parts?|components?|satellite|passage|feed(?:s|ing)|arsenal)\b", r"بسبب|تزويد|دعم|تسليح|لدعم|لتزويد")
_ESCORT = re.compile(_CN + _w(3) + r"(?:navy|naval|warships?|frigates?|destroyers?|fleet|flotilla|task force)\b.*\b(?:escort\w*|protect\w*|guard\w*|accompan\w+|convoy\w*)\b|(?:سفن|بوارج|فرقاطات?|مدمرات?) (?:\S+ )?صيني\w*.*(?:ترافق|تحمي|مرافقة|حماية)", re.I)
_BASE = r"(?:(?:military|naval|navy|pla|army|spy|intelligence|surveillance|air)(?:\s+\w+)?\s+(?:bases?|sites?|facilit(?:y|ies)|outposts?|presence|installations?|hub|foothold|personnel|staff|troops|access|rights)|bases?|outposts?|listening post|قاعدة|القاعدة|وجود عسكري)"
_BASE_NEAR = re.compile(_CN + _w(3) + _BASE + r"(?!\w)|(?<!\w)" + _BASE + r"(?:\s+\S+){0,3}?\s+(?:for|by|to|with)\s+" + _CN + r"|قاعدة\s+(?:\S+\s+){0,2}?صيني\w*|" + _CN + r"(?:\s+\w+){0,2}?\s+(?:units?|troops|soldiers|personnel|officers)\s+(?:\w+\s+){0,3}?(?:operat\w+|based|stationed|deployed)\s+(?:at|from|in|on)\b", re.I)
_OPENS = _rx(r"\b(?:opens?|opened|inaugurat\w+|operational|establish(?:es|ed)|begins? operat\w+|starts? operat\w+)\b", r"افتتاح|(?:ت|ي)فتتح|افتتحت?")
_RIGHTS = _rx(r"\b(?:confirm\w*|grants?|granted|gives?|gave|agree[sd]? to host|images? shows?|imagery shows?|acknowledg\w*|approv\w+|signs?|signed|allows?|wins?|secures?|gains?|gets?|built|builds)\b", r"(?:ت|ي)منح|منحت?|(?:ت|ي)ؤكد|تأكيد|(?:ت|ي)وافق|وافقت?")
_YUAN = _rx(r"\b(?:yuan|renminbi|rmb|petro-?yuan|currency swap|swap (?:line|deal|agreement)|mbridge)\b", r"اليوان|يوان|مبادلة عمل\w+")
_YUAN_USE = _rx(r"\b(?:oil|crude|swap\w*|settl\w+|pric(?:e|es|ed|ing)|payments?|pay|sell\w*|sales?|accept\w*|lng|gas|invoic\w+|contracts?|mbridge)\b", r"النفط|نفط\w*|مبادلة|تسوية|تسعير|مبيعات")
_YUAN_NOT = _rx(r"\b(?:million|billion|trillion|\d[\d.,]*)\s*(?:yuan|rmb|renminbi)\b", r"\b(?:yuan|renminbi) (?:\w+ )?(?:falls?|rises?|slips?|gains?|weakens?|strengthens?|hits?|eases?|firms?|steady)\b", r"(?:مليون|مليار) يوان")
_YUAN_PRICE = re.compile(r"\b(?:begins?|began|starts?|started|pric(?:es|ed|ing)|sells?|sold|accepts?|accepted|switch(?:es|ed)|moves?|moved|launch(?:es|ed))\b.*\b(?:oil|crude|murban|lng)\b.*\b(?:yuan|renminbi)\b|\b(?:oil|crude|murban)\b.*\b(?:priced|sold|settled|contracts?)\b.*\b(?:yuan|renminbi)\b|\b(?:yuan|renminbi)-(?:priced|denominated)\b|(?:(?:ت|ي)بدأ|بدأت?|(?:ت|ي)بيع|باعت|(?:ت|ي)سعر)\s.*(?:خام|نفط|النفط)\S*\s.*يوان", re.I)
_PORT = _rx(r"\b(?:sea)?ports?\b|\bterminals?\b|\bharbou?r\b", r"ميناء|موانئ")
_PORT_STEP = _rx(r"\b(?:deals?|agree\w*|sign\w*|leas\w+|stakes?|operat\w+|access|expan\w+|develop\w*|navy|naval|warships?|military|concession|use|manage\w*|run)\b", r"اتفاق\w*|(?:ت|ي)وقع|توقيع|تشغيل|تطوير|عسكري\w*|بحرية")
_PORT_ARMED = _rx(r"\b(?:military|naval|navy|pla|spy\w*|secret|surveillance|warships?|intelligence)\b", r"عسكري\w*|تجسس")
_HORMUZ = _rx(r"\bhormuz\b", r"هرمز")
_JOINT = _rx(r"\b(?:joint\w*|agree\w*|discuss\w*|propos\w+|coordinat\w+|corridor|statement|talks|plan\w*|work(?:s|ing)? (?:on|with|to)|back(?:s|ed)?|together|mediat\w+|reopen\w*|seek\w*|press\w*|mission)\b", r"(?:ت|ي)بحث\w*|مباحثات|مشترك\w*|اتفاق|تنسيق")
_RESTRAIN = _rx(r"\b(?:press\w*|restrain\w*|rein|influence|leverage|stop|help|curb\w*|convince|persuade|use|act|halt|calm|lean on|role|end)\b", r"الضغط|للضغط|نفوذ\w*|لوقف|كبح|دور")
_ASKS = r"(?:asks?|asked|asking|urg(?:es|ed|ing)|calls? (?:on|for)|press(?:es|ed|ing)?|wants?|seeks?|sought|appeals?(?: to)?|tells?|told|lobb\w+|push(?:es|ed)?|turns? to|looks? to|تطلب|يطلب|تدعو|يدعو|تحث|يحث|تضغط على|تطالب)"
_MEDIATE = _rx(r"\b(?:mediat\w+|broker\w*|go-between|intermediar\w+|host\w*\b.*\btalks)\b", r"وساطة|(?:ت|ي)توسط|(?:ت|ي)ستضيف")
_TECH = _rx(r"\b(?:chips?|nvidia|semiconductors?|ai|huawei|zte|data cent(?:er|re)s?|f-35s?|5g|cloud|jets?|drones?|telecoms?)\b", r"رقائق|الرقائق|هواوي|الذكاء الاصطناعي|إف-?35|مقاتلات")
_DROPS = _rx(r"\b(?:remov(?:es|ed|ing)|drops?|dropped|phas(?:es|ed|ing) out|rips? out|limits?|pledg\w+|assur\w+|cuts? ties|divest\w*|replac(?:es|ed|ing)|bans?|sheds?|exits?|curbs?|severs?|distanc\w+|ditch\w*|unplugs?)\b", r"(?:ت|ي)زيل|إزالة|(?:ت|ي)تخلى|استبدال|حظر")
_HOLDS = r"(?:block(?:s|ed|ing)?|fre(?:eze|ezes|ezing|oze)|frozen|halt(?:s|ed|ing)?|suspend(?:s|ed|ing)?|paus(?:e|es|ed|ing)|holds? (?:back|up)|held (?:back|up)|on hold|withh(?:olds?|eld)|delay(?:s|ed|ing)?|den(?:ies|ied)|cancel\w*|scrap(?:s|ped)?|restrict\w*|stall(?:s|ed)?|shelv\w+|stops?|stopped|bars?|barred|(?:ت|ي)جمد|(?:ت|ي)علق|تجميد|تعليق|(?:ت|ي)وقف|وقف|حجب)"
_GOODS = r"(?:f-?35s?|jets?|chips?|nvidia|ai|arms sales?|weapons?|sales?|semiconductors?|fighters?|exports?|مقاتلات|رقائق|صفقة|إف-?35)"
_OVER_CN = re.compile(r"\b(?:over|amid|due to|because of|citing|on|after|about|given|until|for \w+ing|بسبب|على خلفية|جراء)\s+(?:(?!(?:as|while|and|but|after|when)\b)[^\s;|]+\s+){0,5}?" + _CN + r"|" + _CN + r"\s+(?:\w+\s+)?(?:fears?|concerns?|ties|links?|access|risks?|worries|leak\w*|connections?|role|presence)\b", re.I)
_WARN = r"(?:warn\w*|concern\w*|fear\w*|press\w*|urg\w+|object\w*|worr\w+|rais(?:e|es|ed|ing)|demand\w*|threaten\w*|condition\w*|scrutin\w+|wary|alarm\w*|asks?|tells?|told|question\w*|pushes|slams?|critici[sz]\w+|condemn\w*|protest\w*|uneasy|unease|vows?|alert\w*|(?:ت|ي)حذر|تحذير\w*|(?:ت|ي)ضغط|ضغوط|(?:ت|ي)طالب|قلق|مخاوف|(?:ت|ي)عترض|(?:ت|ي)نتقد)"
_OBJECT = _rx(r"\b(?:warns?|warned|objects?|objected|critici[sz]\w+|condemn\w*|slams?|protests?|denounc\w+|rebuk\w+)\b", r"(?:ت|ي)حذر|(?:ت|ي)عترض|(?:ت|ي)نتقد")
_MONEY = _rx(r"\b(?:dollars?|aid|cash|funds?|funding|assistance|banknotes?)\b", r"الدولار|دولار|مساعدات|أموال")
_TIES = _rx(r"\b(?:ties|tied|links?|linked|condition\w*|withh\w+|fre(?:eze|ezes|oze)|frozen|halts?|halted|cuts?|suspends?|suspended|blocks?|blocked|stops?|stopped)\b", r"(?:ت|ي)ربط|(?:ت|ي)علق|(?:ت|ي)جمد|(?:ت|ي)وقف|(?:ت|ي)شترط")
_STATE_FIRM = _rx(r"\b(?:aramco|sabic|pif|public investment fund|adnoc|mubadala|g42|first abu dhabi bank|emirates nbd|edge group|somo|basra oil company|oq|asyad|bank muscat|sovereign (?:wealth )?fund|state(?:-owned|-run)?(?: \w+){0,2}? (?:bank|firm|company|giant|maker|group|operator|refiner|producer)|sami|central bank|port authority|big bank|largest bank)\b", r"أرامكو|أدنوك|مبادلة|سومو|بنك|شركة (?:\S+ )?حكومية")
_PUNISH = _rx(r"\bstrips?\b.*\b(?:status|access|waiver)\b|\busa sanctions\b|\b(?:sanctions|sanctioned|blacklist(?:s|ed)|penali[sz](?:es|ed)|punish(?:es|ed))\b", r"(?:ت|ي)فرض عقوبات|فرضت عقوبات|عقوبات (?:أمريكية|أميركية)")
_THING = r"(?:contracts?|deals?|agreements?|concessions?|licen[cs]es?|projects?|stakes?|roles?|oil ?fields?|fields?|tenders?|pacts?|عقد|عقود|عقدا|اتفاقية|اتفاقيات|اتفاق|مشروع|مشاريع)"
_CO = r"(?:firms?|compan(?:y|ies)|contractors?|oil giants?|giants?|operators?|developers?|consorti\w+|شركات?|الشركات)"
_THEIR_DEAL = r"(?:" + _CN + r"(?:-\w+)?" + _w(5) + _THING + r"|" + _THING + r"(?:\s+[^\s;|]+){0,4}?\s+(?:with|to|for|by|of|from|held by|مع|ل)\s+(?:\S+\s+)?" + _CN + r"|" + _THING + r"\s+(?:\S+\s+){0,1}?صيني\w*|" + _FIRM + r"(?:'s)?" + _w(2) + _THING + r")"
_CANCELS = r"(?:cancel\w*|scrap(?:s|ped|ping)|terminat\w+|revok\w+|suspend(?:s|ed|ing)?|fre(?:ezes|eze|oze|ezing)|annul\w*|halt(?:s|ed|ing)?|strip(?:s|ped)?|void\w*|tears? up|tore up|axe[sd]|drops?|dropped|shelv(?:es|ed)|bars|barred|ends|ended|rescind\w*|kills|(?:ت|ي)لغي|ألغت?|إلغاء|(?:ت|ي)جمد|تجميد|(?:ت|ي)علق|تعليق|(?:ت|ي)فسخ|فسخ|(?:ت|ي)نهي)"
_CANCELLED = r"(?:cancell?ed|scrapped|terminated|revoked|suspended|frozen|annulled|halted|voided|torn up|axed|on hold|rescinded)"
_REVIEWS = r"(?:review\w*|audit\w*|prob(?:e|es|ing)|investigat\w+|reconsider\w*|re-?negotiat\w+|re-?examin\w+|re-?think\w*|question(?:s|ed)|scrutin\w+|(?:ت|ي)راجع|مراجعة|(?:ت|ي)حقق|تحقيق|إعادة النظر)"
_CANCEL = re.compile(r"(?<!\w)" + _CANCELS + _w(4) + _THEIR_DEAL + r"|" + _THEIR_DEAL + _w(5) + _CANCELLED + r"\b|\b(?:bars|barred|bans|banned|blacklist(?:s|ed))" + _w(2) + _CN + _w(2) + _CO, re.I)
_REVIEW = re.compile(r"(?<!\w)" + _REVIEWS + _w(5) + r"(?:" + _THEIR_DEAL + r"|" + _CN + _w(2) + _CO + r")|" + _THEIR_DEAL + _w(5) + r"(?:under|faces?|facing)\s+(?:\w+\s+)?(?:review|scrutiny|audit|probe|investigation)\b", re.I)
_EXPEL = re.compile(r"(?<!\w)(?:expel(?:s|led)?|orders? out|kick(?:s|ed) out|oust(?:s|ed)|evict(?:s|ed)|throws? out|threw out|(?:ت|ي)طرد|طردت?|طرد)" + _w(3) + r"(?:" + _CN + _w(2) + r"(?:" + _CO + r"|advis\w+|military|officers?|engineers?|staff|personnel|diplomats?|instructors?)|" + _FIRM + r"|(?:شركات?|مستشار\w*|خبراء) (?:\S+ )?صيني\w*)|\b(?:orders?|ordered|tells?|told|gives?)" + _w(1) + _CN + _w(2) + r"(?:" + _CO + r"|advis\w+|personnel|staff)" + _w(3) + r"(?:leave|out|depart)\b", re.I)
_SITE = r"(?:oil ?fields?|fields?|ports?|terminals?|assets?|stakes?|refiner\w+|plants?|operations?|facilit\w+|mines?|حقل|حقول|ميناء|أصول|منشآت)"
_SEIZE = re.compile(r"(?<!\w)(?:seiz(?:e|es|ed)|tak(?:e|es|en|ing) (?:over|back|control of)|took (?:over|back|control of)|nationali[sz]\w+|confiscat\w+|expropriat\w+|(?:ت|ي)سيطر على|(?:ت|ي)ستولي على|تأميم|(?:ت|ي)ؤمم|مصادرة|(?:ت|ي)صادر|(?:ت|ي)تولى)" + _w(3) + r"(?:" + _CN + r"(?:-\w+)?" + _w(3) + _SITE + r"|" + _SITE + r"(?:\s+\S+){0,4}?\s+(?:from|run by|operated by|of|من)\s+(?:\S+\s+)?" + _CN + r"|\S+\s+(?:from)\s+" + _FIRM + r")", re.I)
# "Orders Huawei out", "gives Huawei a month to leave", "Huawei expelled from": the name stands between the verb and "out", or in front.
_WHOM = r"(?:the\s+)?(?:" + _CN + r"\s+(?:\w+\s+){0,2}?(?:" + _CO + r"|advis\w+|officers?|engineers?|staff|personnel|instructors?)|" + _FIRM + r")(?:\s+(?:staff|personnel|workers|teams?|engineers?))?"
_AWAY = r"(?:out(?=\s*(?:$|[,;.])|\s+(?:within|by|after|over|in)\b|\s+of\s+(?:the\s+|its\s+)?(?:country|kingdom|sultanate|emirates|market|%s))|to\s+(?:leave|depart|quit|pull out|get out)\b)"
_OUT_BY = r"(?:" + _CN + r"\s+(?:\w+\s+){0,2}?" + _CO + r"|" + _FIRM + r")(?:'s)?\s+(?:\w+\s+)?(?:(?:is|are|was|were)\s+)?(?:(?:ordered|told|kicked|thrown|forced)\s+(?:out|to\s+leave|home)|expelled|evicted|ousted)\b(?:\s+[^\s;|,]+){0,5}?\s+by\s+(?:the\s+)?%s"
_OUT_ARABIC = r"%s\s+(?:تأمر|أمرت|يأمر|تطلب من|طلبت من|تمهل|أمهلت)\s+(?:\S+\s+){0,4}?(?:ال)?صيني\S*\s+(?:\S+\s+){0,2}?(?:ب|على )?مغادرة"
_OUT_ACTIVE = r"%s(?:\s+[^\s;|]+){0,2}?\s+(?:orders?|ordered|tells?|told|gives?|gave|kick(?:s|ed)?|throws?|threw|forc(?:e|es|ed)|push(?:es|ed)?|boot(?:s|ed)?)\s+" + _WHOM + r"\s+(?:(?:a|\d+|one|two|three|six|until)\s+\w+\s+)?" + _AWAY
_OUT_PASSIVE = _WHOM + r"\s+(?:(?:is|are|was|were|being|gets?|(?:has|have) been)\s+)?(?:(?:ordered|told|kicked|thrown|forced|pushed|booted)\s+(?:out\s+of|to\s+leave)|(?:expelled|evicted|ousted|kicked out)\s+(?:from|by))\s+(?:the\s+)?%s(?!\s+(?:\w+\s+)?(?:fair|expo|show|summit|conference|cup|league|tender|auction|index)\b)"
_NOT_SO = re.compile(r"\b(?:den(?:y|ies|ied)|refus(?:e|es|ed)|rejects?|rejected|never|false(?:ly)?)\b|(?:ت|ي)نفي", re.I)

# Another state that tells Chinese firms to go is not China leaving, and not this state's order.
_TOLD_BY = re.compile(r"(?:" + _USA + r"|" + _OTHER.pattern + r")(?:\s+[^\s;|]+){0,2}?\s+(?:orders?|ordered|tells?|told|urges?|urged|asks?|asked|warns?|warned|wants?|pressures?)\s+" + _WHOM, re.I)

def _sent_out(q, h):
    """The state tells a Chinese firm or team to go, and no other state is the one that says so."""
    m = re.search(_OUT_ACTIVE % (q, q) + "|" + _OUT_PASSIVE % q + "|" + _OUT_ARABIC % q + "|" + _OUT_BY % q, h, re.I)
    if not m or _NOT_SO.search(h) or _OTHER.search(m.group(0)):
        return ''
    return 'review' if _HEDGE.search(h[:m.end()]) else 'expel'


_LEAVE = re.compile(r"(?:" + _CN + _w(3) + _CO + r"|\b" + _FIRM + r")(?:\s+\S+){0,2}?\s+(?:pull(?:s|ed|ing)? out|quits?|exit(?:s|ed)?|leav(?:e|es|ing)|left|withdr[ae]w\w*|abandon(?:s|ed)?|walks? away)\b|" + r"(?:انسحاب|تنسحب|(?:ت|ي)غادر)\s+(?:\S+\s+){0,2}?(?:شركات?|الشركات)\s+(?:\S+\s+)?(?:ال)?صيني\w*|(?:شركات?|الشركات)\s+(?:\S+\s+)?(?:ال)?صيني\w*\s+تنسحب", re.I)
_PAUSE = re.compile(_CN + _w(4) + r"(?:evacuat\w+|suspend(?:s|ed)? (?:work|operations|production|staff)|halt(?:s|ed)? (?:work|operations|production)|pull(?:s|ed) (?:staff|workers))\b|\b(?:evacuat\w+)" + _w(3) + _CN, re.I)
_CUTS = re.compile(_CN + _w(4) + r"(?:cuts?(?: off)?|halt(?:s|ed)?|stop(?:s|ped)?|suspend(?:s|ed)?|fre(?:ezes|eze|oze)|bans?|banned|blocks?|blocked|withholds?|withheld|sever(?:s|ed)?|shuts? off|(?:ت|ي)وقف|(?:ت|ي)علق|(?:ت|ي)قطع|أوقفت|قطعت)(?!\w)" + r"(?:\s+\S+){0,6}?\s+" + r"(?:oil|crude|purchas\w+|buying|imports?|arms|weapons?|deliver\w+|exports?|suppl\w+|parts|components?|missiles?|shipments?|cargo(?:es)?|lifting|loadings|barrels|contacts?|aid|support|loans?|النفط|نفط|مشتريات|شراء|أسلحة|الأسلحة|واردات|قطع|دعم)(?!\w)", re.I)
_FORCE = _rx(r"\b(?:to (?:force|pressure|press|punish|protest|push)|in (?:protest|response|retaliation|anger)|retaliat\w+|until|unless|punish\w*|demand\w*|leverage|over (?:the )?(?:war|f-?35\w*|houthi\w*|us|usa|taiwan|attacks?|strikes?|passage|red sea|hormuz|ties|blockade|ban|deal|security|yemen))\b", r"للضغط|ردا على|احتجاجا|حتى|لإجبار")
_BLAMES = r"(?:accus(?:es|ed|ing)|blam(?:es|ed|ing)|slams?|slammed|denounc(?:es|ed)|condemn(?:s|ed)?|critici[sz](?:es|ed)|rebuk(?:es|ed)|summon(?:s|ed)|lash(?:es|ed) out at|hits? out at|protests? to|lodges? (?:\w+ )?protest with|rips?|berates?|faults?|rounds? on|turns on|takes aim at|scolds?|chides?|lambasts?|blasts|upbraids?|(?:ت|ي)تهم|اتهمت?|(?:ت|ي)حمل|(?:ت|ي)ستدعي|استدعت?|(?:ت|ي)نتقد|انتقدت?|(?:ت|ي)دين|أدانت?)"
_THE = r"\s+(?:(?:the|at|its|envoy|ambassador|السفير|سفير)\s+)*"
_TO_CN = r"(?!\s*(?:\S+\s+){0,1}?(?:workers?|nationals?|citizens?|engineers?|crew|ships?|tankers?|embassy attack)\b)"
_NOT_VICTIM = r"(?!(?:'s)?\s+(?:\w+\s+){0,1}?(?:attacks?|bombings?|blasts?|shootings?|assault|explosions?|massacre|hospital attack)\b)"

# ── Attacks on Chinese ships, workers and firms ─────────────────────────
_ASSET = (r"(?:\bchinese(?:[- ](?:owned|operated|flagged|linked|run|bound|crewed))?(?:\s+(?!(?:condemn\w*|says?|urg\w+|foreign|president|leader|officials?|made|missiles?|drones?)\b)[^\s;|]+){0,3}?\s+(?:(?:super|mega)?(?:ships?|tankers?)|vessels?|carriers?|freighters?|boats?|crew\w*|sailors?|seafarers?|workers?|engineers?|nationals?|citizens?|employees?|staff|contractors?|technicians?|experts?|firms?|firm's|company|companies|company's|embassy|consulate|sites?|plants?|camps?|convoys?|projects?|oil ?fields?|labou?rers?|men|people|drivers?|buildings?|offices?|expats?)\b"
          r"|\bchina-(?:bound|owned|flagged|linked|operated|run)\b|\b(?:(?:super)?tanker|ship|vessel|vlcc|crude|cargo)\b(?:\s+[^\s;|]+){0,5}?\s+(?:bound|headed|heading|en route|sailing|destined)\s+(?:for|to)\s+(?:\w+\s+)?china\b|\b(?:carrying|loaded with|taking|hauling)\b(?:\s+[^\s;|]+){0,4}?\s+(?:to|for)\s+china\b"
          r"|\b" + _FIRM + r"(?:'s|-(?:owned|operated|run))?\s+(?:\S+\s+)?(?:tankers?|ships?|vessels?|staff|workers?|engineers?|sites?|camps?|convoys?|buildings?|offices?|employees?|oil ?fields?|facilit\w+)\b|\b(?:workers?|welders?|engineers?|sailors?|seafarers?|nationals?|technicians?|miners?|drillers?|builders?|labou?rers?|crew|camps?|compounds?|sites?|offices?|convoys?|staff|depots?)\s+(?:from|of)\s+(?:\w+\s+)?" + _CN + r"|\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|dozens?(?: of)?|several) chinese\b(?=\s+(?:killed|dead|die|wounded|hurt|injured|kidnapped|abducted|among))"
          r"|(?:سفينة|سفن|ناقلة|ناقلات|عمال|عاملا?|عاملين|مهندس\w*|بحارة|شركة|موظف\w*|طاقم|مواطن\w*|خبراء|لشركة)\s+(?:\S+\s+){0,2}?(?:ال)?صيني\w*|متجهة? (?:إلى|نحو) الصين|صينيين|صينيا\b)")
_DONE_TO = r"(?:hit|struck|attacked|killed|dead|dies|died|die|wounded|injured|hurt|targeted|seized|hijacked|kidnapped|abducted|shot(?: dead)?|sunk|sinks?|sank|shelled|ambushed|boarded|damaged|bombed|captured|detained|ablaze|under (?:attack|fire)|comes under|came under|on fire after|among (?:the )?(?:dead|wounded|injured)|(?:limps?|limping|adrift|listing|crippled|disabled|hole in \w+|damage\w*)(?:\s+\S+){0,6}?\s+(?:after|by|in|from)(?:\s+\S+){0,3}?\s+(?:strikes?|attacks?|missiles?|drones?)|(?:ت|ي)تعرض)"
_DOES_TO = (r"(?:hits?|struck|strikes?(?!\s+(?:\w+\s+){0,2}?(?:deals?|agreements?|pacts?|chords?)\b)|striking|attack(?:s|ed|ing)?|kill(?:s|ed|ing)?|wound(?:s|ed|ing)|injur(?:es|ed|ing)|target(?:s|ed|ing)|seiz(?:es|ed|ing|ure)|hijack(?:s|ed)?|kidnap(?:s|ped)?|abduct(?:s|ed)?|shell(?:s|ed|ing)|bomb(?:s|ed|ing)?|ambush(?:es|ed)?|board(?:s|ed)|sinks?|sank|sinking|damag(?:es|ed|ing)|captur(?:es|ed)|detain(?:s|ed)|fir(?:es|ed) (?:on|at)|shoots?|shot|deaths? of|killing of|(?:rockets?|missiles?|mortars?|shells?) (?:lands?|landed|slams?|slammed)"
            r"|استهداف|(?:ت|ي)ستهدف|استهدفت?|هجوما?|أودى بحياة|(?:ت|ي)هاجم|هاجمت?|قصف|(?:ت|ي)قصف|مقتل|(?:ت|ي)قتل|قتلت?|إصابة|(?:ت|ي)صيب|أصابت?|ضربة|(?:ت|ي)ضرب|ضربت?|خطف|(?:ت|ي)حتجز|احتجزت?|احتجاز|إغراق)")
_HIT = re.compile(_ASSET + r"(?:\s+(?!(?:as|while|but|says?|condemn\w*|urg\w+|warn\w*)\b)[^\s;|]+){0,7}?\s+" + _DONE_TO + r"(?!\w)|(?<!\w)" + _DOES_TO + r"(?:\s+(?!(?:as|while|but|says?|china|beijing)\b)[^\s;|]+){0,7}?\s+" + _ASSET, re.I)
_DEAD = _rx(r"\b(?:kill(?:s|ed|ing)?|dead|deaths?|dies?|died|slain|murder\w*)\b", r"مقتل|قتل\w*|(?:ت|ي)قتل|قتلى|وفاة|أودى بحياة|بحياة")
_CREW = _rx(r"\b(?:crew\w*|sailors?|seafarers?|mariners?|captain)\b", r"طاقم|بحار\w*")
_ACT = r"(?:strikes?|air ?strikes?|raids?|attacks?|attacked|missiles?|drones?|rockets?|bomb\w*|jets|warplanes|hits?|struck|kill\w*|seiz\w+|fire[sd]?|target\w*|shell\w*|sinks?|sank|shoots?|captur\w+|board\w*|barrage|forces|gunboats?|navy|speedboats?|hijack\w*|detain\w*)"
_BY_IRAN = re.compile(_P['iran'] + r"(?:\s+(?!(?:in|as|after|over|says?|condemn\w*)\b)\S+){0,3}?\s+" + _ACT + r"\b|\b(?:by|blam(?:es|ed|ing)|accus(?:es|ed)|to)\s+(?:\S+\s+){0,2}?" + _P['iran'] + r"|(?:هجوم|قصف|ضربة|صاروخ|صواريخ|مسيرة|مسيرات|هجمات|غارة)\s+(?:\S+\s+){0,1}?إيراني\w*|(?:إيران|طهران|الحرس الثوري)\s+(?:\S+\s+){0,1}?(?:ت|ي)?(?:ستهدف|هاجم|قصف|حتجز|ضرب|قتل)\w*", re.I)
_BY_SAUDI = re.compile(r"\bsaudi(?:-led| arabia(?:'s)?)?(?:\s+(?!(?:in|as|after|over|says?|oil|crude)\b)\S+){0,2}?\s+(?:air ?strikes?|strikes?|raids?|jets|warplanes|bomb\w*|missiles?)\b|غار(?:ة|ات) سعودي\w*", re.I)
_BY_OTHERS = re.compile(r"\b(?:usa|american|israeli?|turkish|ukrainian|russian)(?:-led)?(?:\s+(?!(?:in|as|after|over|says?|base|embassy)\b)\S+){0,2}?\s+(?:air ?strikes?|strikes?|raids?|jets|warplanes|bomb\w*|missiles?|drones?|forces|navy|seiz\w+|attacks?|fires?)\b|غار(?:ة|ات) (?:أمريكي|أميركي|إسرائيلي)\w*", re.I)
_SEA = re.compile(_RED_SEA, re.I)

# kind: (family, level, plain words)
KINDS = {
    'crew':     ('hit', 4, 'A Houthi attack killed crew members of a Chinese ship.'),
    'hit':      ('hit', 3, ''),
    'hurt':     ('hit', 2, 'Chinese workers or firms were attacked in {p}.'),
    'cutoff':   ('beijing', 4, 'China cut {p} off to force a change.'),
    'escort':   ('beijing', 4, 'Chinese warships escort ships against the Houthis.'),
    'leverage': ('beijing', 2, 'Reports say that China may use its trade as a lever on {p}.'),
    'expel':    ('contract', 4, '{P} ordered Chinese firms or advisers out.'),
    'seize':    ('contract', 4, '{P} took over a site that Chinese firms ran.'),
    'cancel':   ('contract', 3, '{P} cancelled or froze a Chinese contract.'),
    'review':   ('contract', 2, '{P} is taking a second look at Chinese contracts.'),
    'leave':    ('leave', 4, 'Chinese firms are pulling out of {p}.'),
    'pause':    ('leave', 2, 'Chinese firms or workers stopped work or left for safety.'),
    'punish':   ('us', 4, 'Washington punished {p} over its ties to China.'),
    'freeze':   ('us', 3, 'Washington is holding back jets, chips or arms from {p} over China.'),
    'dollars':  ('us', 3, 'Washington ties money for {p} to its links with China.'),
    'object':   ('us', 3, 'Washington objects in public to what China gets in {p}.'),
    'warn':     ('us', 2, 'Washington is pressing {p} over its ties to China.'),
    'opens':    ('base', 4, 'A Chinese military base opened in {p}.'),
    'rights':   ('base', 3, 'China has a military site or military rights in {p}.'),
    'site':     ('base', 2, 'A Chinese military site in {p} is in the news.'),
    'weapon':   ('arms', 3, 'A major Chinese weapon for {p} is confirmed.'),
    'arms':     ('arms', 2, 'Chinese arms for {p} are in the news.'),
    'proof':    ('supply', 3, 'A government or an investigation says that Chinese arms or help reach the Houthis.'),
    'passage':  ('talks', 2, 'China and {p} are in the news over safe passage for ships.'),
    'names':    ('talks', 2, 'Beijing speaks about the Houthis, or with them, by name.'),
    'blame':    ('blame', 3, 'China and {p} blame each other in public.'),
    'yuanoil':  ('yuan', 3, 'Abu Dhabi prices some of its oil in yuan.'),
    'yuan':     ('yuan', 2, 'A step toward China\u2019s currency for {p} is in the news.'),
    'military': ('military', 2, 'China and {p} are in military talks, visits or drills.'),
    'restrain': ('diplomacy', 2, '{P} wants Beijing to use its weight with Iran or the Houthis, or Beijing is acting as a go-between.'),
    'hormuz':   ('diplomacy', 2, 'China and {p} are working on the Strait of Hormuz.'),
    'port':     ('port', 2, 'A port deal between China and {p} is in the news.'),
    'passed':   ('tech', 2, 'Reports say that sensitive technology reached China through {p}.'),
    'tech':     ('tech', 2, '{P} has to choose between US and Chinese technology.'),
}
HIT_SAYS = {'iran': 'An Iranian attack or seizure hit Chinese ships, workers or firms.', 'yemen': 'A Chinese ship was hit in an attack linked to the Houthis.',
            'iraq': 'An attack in Iraq killed Chinese workers.', 'saudi_arabia': 'A Saudi strike hit Chinese workers or firms.'}
RANK = ('hit', 'beijing', 'contract', 'leave', 'us', 'base', 'supply', 'blame', 'arms', 'yuan', 'military', 'port', 'diplomacy', 'talks', 'tech')     # which event the page names when two are equal
PRESSURE = ('hit', 'us', 'blame', 'contract', 'leave', 'supply', 'tech')
SUPPORT = ('arms', 'military', 'yuan', 'port', 'base')
WHY = {
    'saudi_arabia': 'China is a top buyer of Saudi oil, and Washington is the kingdom\u2019s main arms supplier. Each step toward Beijing gives Riyadh a second choice and costs it room in Washington.',
    'yemen': 'China may be the only big oil buyer that can bargain with the Houthis. If Beijing can buy safe passage, other countries\u2019 ships carry the risk, and the group gains standing.',
    'uae': 'US chips and jets meet Chinese technology and ports in one country. What Abu Dhabi keeps sets the price for the other Gulf states.',
    'iraq': 'Chinese firms pump most of Iraq\u2019s oil, and Washington controls Iraq\u2019s access to dollars. Who runs the fields decides who has a say in Baghdad.',
    'oman': 'Oman shares the Strait of Hormuz with Iran and has ports outside it. A foothold there would let China\u2019s navy work next to the oil route that it depends on.',
    'iran': 'Beijing is Tehran\u2019s most important partner. When Chinese ships or workers are hit, or let through, it shows what that partnership is worth to each side.',
}
CLASSES = {'saudi_arabia': 'energy_partner', 'yemen': 'back_channel', 'uae': 'contested_partner', 'iraq': 'resource_client', 'oman': 'junction'}     # as in spoke_wheel_reader.py


def _tidy(h):
    h = str(h or '').replace('\u2019', "'").replace('\u2018', "'").replace('عُمان', 'سلطنة عمان').replace('سلطنة سلطنة', 'سلطنة')
    h = re.sub(r"[\u064b-\u0652\u0640]", '', h)
    h = re.sub(r"(?<![\w.])U\.?S\.?(?:A\.?)?(?!\w)", 'usa', h)              # before the letters lose their case: "US" is not "us"
    h = re.sub(r"(?<![\w.])U\.?N\.?(?!\w)", 'u_n', h)
    h = re.sub(r"U\.A\.E\.?", 'uae', h)
    h = re.sub("[\"\u201c\u201d\u00ab\u00bb()\\[\\]]|(?<!\\w)'|'(?!\\w)", ' ', h)
    h = re.sub(r"\s*,\s*|\s*:\s+|\s*،\s*", ' , ', h)
    return re.sub(r"\s+", ' ', h.replace('\u2013', ' ; ').replace('\u2014', ' ; ').replace(' - ', ' ; ')).strip()


def _party(p, h):
    """The country is one of the two sides, and not only a name beside them: "Saudi Arabia buys",
    "with Iraq", "China, UAE". Needed when the headline names somebody else as well."""
    q = _P[p]
    return bool(re.search(r"(?<!\w)(?:to|for|with|arm(?:s|ing)?|help(?:s|ing)?|لل?|مع|إلى)\s+(?:the\s+|its\s+)?" + q + r"|" + _CN + r"\s*(?:,|and|-|/|و)\s*" + q + r"|" + q + r"\s*(?:,|and|-|/|و)\s*" + _CN + r"|" + q + _w(3) + _SUPPLY + r"(?!\w)", h, re.I))


def _hits(h):
    """[(line, kind)] for an attack on Chinese ships, workers or firms, on the attacker's line."""
    if not _HIT.search(h) or _NO_HIT.search(h) or _ACCIDENT.search(h):
        return []
    dead = bool(_DEAD.search(h))
    if _BY_IRAN.search(h):
        return [('iran', 'hit')]
    if _BY_SAUDI.search(h):
        return [('saudi_arabia', 'hit')]
    if _BY_OTHERS.search(h):
        return []
    if _PRX['yemen'].search(h) or _SEA.search(h):
        out = [('yemen', 'crew' if dead and _CREW.search(h) else 'hit')]
        return out
    if _PRX['iraq'].search(h) and not _PRX['iran'].search(h):
        return [('iraq', 'hit' if dead else 'hurt')]
    return []


_AMID = re.compile(r"\s(?:amid|despite|following|وسط)\s.*$", re.I)


def _yemen(h):
    """The Houthis' line. It needs the group's name: China's ties to the government in Aden are another matter."""
    h = _AMID.sub('', h)                             # "visits Beijing amid Houthi attacks" is not about the Houthis
    if not _PRX['yemen'].search(h):
        return ''
    to_them = bool(_TO_THEM.search(h) or _THEY_GET.search(h) or _THEY_FIRE.search(h))
    if _ADEN_BUYS.search(h) or not to_them and (_STATE_BUYS.search(h) or _ARMS_NEAR.search(h) and not _MADE_FROM.search(h) and not _PRX['yemen'].search(_FIRE_ONLY.sub(' ', h))):
        return ''
    hedged = bool(_HEDGE.search(h))
    arms = bool(_ARMS_NEAR.search(h) or _THEY_FIRE.search(h)) or bool(_PARTS.search(h) and (_SUPPLYRX.search(h) or _IN_THEIRS.search(h)))
    if _ESCORT.search(h) and not hedged:
        return 'escort'
    if _CUTS.search(h) and re.search(_CN + r".*" + _P['yemen'], h, re.I):
        return 'leverage' if hedged else 'cutoff'
    if _DENIES.search(h) and (arms or _FOR_TIE.search(h) or _PASSAGE.search(h)):
        return 'arms' if arms else 'names'
    if _SAYS_SO.search(h) and (arms or _FOR_TIE.search(h)) and not re.search(r"\b(?:could|may|might|if|den(?:y|ies|ied)|(?:did|does|do|has|have|is|are|was|were|will) not)\b", h, re.I) and not _PRESSES_CN.search(h):
        return 'proof'
    if arms and (to_them or _SUPPLYRX.search(h) or _IN_THEIRS.search(h)):
        return 'arms'
    if _PASSAGE.search(h):
        return 'passage'
    m = _NAMES.search(h)
    if m and not _PRESSES_CN.search(h) and not _ON_THEM.search(m.group(1)) and not _ON_THEM.search(h[m.start():m.end()]):
        return 'names'
    if _CONTACT.search(h) and re.search(_CN + r"\s*(?:,|and|-|'s)?\s*(?:\S+\s+){0,5}?(?:with|and|,|to)?\s*" + _P['yemen'] + r"|" + _P['yemen'] + r"\s*(?:,|and|-)?\s*(?:\S+\s+){0,5}?(?:with|and|,|to|in)\s+" + _CN, h, re.I) and not _ON_THEM.search(h):
        return 'names'
    return ''


# "US presses China over the Houthis" is about Beijing's silence, not proof of a trade.
_PRESSES_CN = re.compile(r"\b(?:press\w*|urg\w+|asks?|calls? on|tells?)\s+(?:\w+\s+){0,2}?" + _CN, re.I)


_PASSED = re.compile(r"\b(?:provid\w+|pass(?:es|ed|ing)?|transfer\w*|sold|sells?|suppl(?:y|ies|ied)|leak(?:s|ed)?|gave|gives?|shar(?:e|es|ed)|export(?:s|ed)?|smuggl\w+|hand(?:s|ed))\b.*\b(?:technology|tech|secrets?|chips?|data|know-how)\b.*\b(?:to|with|for)\s+" + _CN, re.I)
_THEIR_ROLE = re.compile(_CN + r"\s+(?:\w+\s+)?(?:hands|control|dominance|grip|role|presence|influence|ties|links)\b|\b" + _FIRM + r"\b", re.I)


# Who gets the arms. "Missile parts flow to the Houthis" is not a sale to Riyadh, and "Riyadh buys
# Chinese drones after Houthi strikes" is not a sale to the Houthis.
_THEIR_FIRE = r"(?!(?:'s)?\s+(?:(?!(?:after|as|while|over|in|for|to)\b)\w+\s+)?(?:missiles?|drones?|attacks?|strikes?|threats?|fire|war|rockets?|barrages?|salvos?|raids?|offensive|advance)\b)"
_TO_THEM = re.compile(r"(?:" + _CN + r"\s+)?(?:[\w-]+\s+)?" + _WEAPON + r"\b(?:\s+[^\s;|,:]+){0,5}?\s+(?:to|for|reach\w*|into|إلى|لل?)\s*(?:the\s+|yemen's\s+|both\s+)*" + _P['yemen'] + _THEIR_FIRE
                      + r"|(?:" + _CN + r"\s+)?(?:[\w-]+\s+)?" + _WEAPON + r"\s+(?:\w+\s+)?with\s+(?:the\s+)?" + _P['yemen'] + _THEIR_FIRE, re.I)
_THEIR_ARMS = re.compile(_P['yemen'] + r"\s+(?:\w+\s+)?(?:missiles?|drones?|rockets?|uavs?)\b", re.I)
_STATES = "|".join(_P[x] for x in ('saudi_arabia', 'uae', 'iraq', 'oman'))
_ON = r"(?!(?:as|while|after|but|amid|before|when)\b)(?!" + _P['yemen'] + r")"
_STATE_BUYS = re.compile(r"(?:" + _STATES + r")(?:\s+" + _ON + r"[^\s;|]+){0,6}?\s+(?:buys?|bought|seeks?|sought|gets?|acquires?|acquired|orders?|ordered|eyes?|wants?|turns? to|turned to|receives?|received|takes? delivery of|commissions?|commissioned|inducts?|inducted|deploys?|deployed|fires?|fired|uses?|used|using|signs?|signed|talks for|(?:with|using)(?: a)? (?=chinese (?:\w+ )?laser))\b(?:\s+" + _ON + r"[^\s;|]+){0,4}?\s*" + _CN + r"(?:-\w+)?(?:\s+[^\s;|]+){0,4}?\s+" + _WEAPON + r"\b"
                         + r"|(?:" + _P['saudi_arabia'] + "|" + _P['uae'] + "|" + _P['iraq'] + r")\s+(?:تشتري|يشتري|اشترت|تتسلم|تسلمت|تسعى لشراء)\s+(?:\S+\s+){0,2}?" + _WEAPON + r"\s+(?:\S+\s+)?(?:ال)?صيني"
                         + r"|" + _CN + r"(?:-\w+)?(?:\s+" + _ON + r"[^\s;|]+){0,4}?\s+" + _WEAPON + r"(?:\s+" + _ON + r"[^\s;|]+){0,3}?\s+(?:arrives?(?: in)?|arrived(?: in)?|(?:delivered|handed over|issued|given|supplied|transferred|sent|exported) to|reach(?:es|ed)?|lands? in|landed in|handed to|sold to|shipped to|enters? service (?:in|with)|bound for)\s+(?:the\s+)?(?:" + _STATES + r")"
                         + r"|" + _CN + r"(?:\s+[\w-]+){0,2}?\s+(?:delivers?|delivered|sells?|sold|ships?|shipped|hands?|handed|suppl(?:y|ies|ied)|sends?|sent|exports?|exported|transfers?|transferred)\s+(?:" + _ON + r"[^\s;|,]+\s+){0,3}?" + _WEAPON + r"\s+(?:over\s+)?to\s+(?:" + _ON + r"[^\s;|,]+\s+){0,3}?(?:" + _STATES + r")"
                         + r"|" + _WEAPON + r"\s+(?:made|built)\s+in\s+" + _CN + r"\s+(?:" + _ON + r"[^\s;|]+\s+){0,2}?(?:to|for|in|with)\s+(?:the\s+)?(?:" + _STATES + r")"
                         + r"|(?:" + _STATES + r")\s+(?:\S+\s+){0,2}?(?:مع\s+)?(?:الصين|بكين)\s+(?:\S+\s+){0,2}?لشراء\s+(?:\S+\s+){0,2}?" + _WEAPON, re.I)
_BUYS = r"\s+(?:buys?|bought|gets?|acquires?|acquired|orders?|ordered|receives?|received|takes? delivery of|commissions?|signs?|signed)\s+(?:[^\s;|]+\s+){0,3}?" + _CN
_OTHER_BUYS = re.compile(r"(?:" + _OTHER.pattern + r")(?:\s+\w+)?" + _BUYS, re.I)
_THEY_GET = re.compile(_P['yemen'] + r"(?:\s+\w+)?\s+(?:gets?|receives?|received|obtain\w*|buy|bought|acquir\w+|import\w*|smuggl\w+|procur\w+|use|using)\s+(?:[^\s;|]+\s+){0,3}?" + _CN, re.I)
# "Houthis fire Chinese-made cruise missile at Saudi oil plant": what they fire, they got.
_THEY_FIRE = re.compile(_P['yemen'] + r"(?:\s+(?!(?:as|while|after|but|amid|before|when|down(?:s|ed)?|intercept\w*|shot)\b)(?!" + _STATES + r")[^\s;|,]+){0,6}?\s+(?:fires?|fired|launch(?:es|ed)?|uses?|used|using|parades?|paraded|unveils?|unveiled|shows?|deploys?|deployed|with|by)\s+(?:[^\s;|,]+\s+){0,2}?" + _CN + r"(?:-\w+)?\s+(?!laser)(?:[^\s;|,]+\s+){0,2}?" + _WEAPON + r"\b"
                        + r"|" + _CN + r"(?:-\w+)?\s+(?:[^\s;|,]+\s+){0,2}?" + _WEAPON + r"(?:\s+[^\s;|,]+){0,2}?\s+(?:fired|used|launched|flown)\s+(?:by|in|during)\s+(?:the\s+|an?\s+)?" + _P['yemen']
                        + r"|" + _P['yemen'] + r"(?:\s+[^\s;|,]+){0,2}?\s+(?:hits?|strikes?|struck|attack(?:s|ed)?|targets?|targeted)(?:\s+[^\s;|,]+){1,5}?\s+(?:with|using)\s+(?:[^\s;|,]+\s+){0,2}?" + _CN + r"(?:-\w+)?\s+(?:[^\s;|,]+\s+){0,2}?" + _WEAPON + r"\b"
                        + r"|" + _P['yemen'] + r"\s+(?:\S+\s+){0,3}?(?:ب)?(?:صاروخ\w*|صواريخ|مسير\w*|طائر\w+)\s+(?:\S+\s+){0,2}?(?:ال)?صيني", re.I)
# China's own test, drill or show, with a Gulf name in another part of the headline, is not a sale.
_OWN_SHOW = re.compile(_CN + r"(?:\s+[^\s;|]+){0,5}?[\s-]+(?:tests?|tested|test-?\w*|drills?|exercises?|parades?|paraded|unveils?|unveiled|reveals?|showcas\w+|fires?|fired|launch(?:es|ed)?|commissions?|commissioned|debuts?)\b", re.I)
_CLAUSE = re.compile(r"\s(?:[,;|]|as|while|after|before|when|but|amid)\s", re.I)


def _own_show(q, h):
    parts = [c for c in _CLAUSE.split(h) if _ARMS_NEAR.search(c) or _CNRX.search(c) and _MAJOR.search(c)]
    return bool(parts) and all(_OWN_SHOW.search(c) and not re.search(q, c, re.I) for c in parts)


_BOTH = r"\b(?:to|for|with|arms?|armed)\s+(?:both\s+)?(?:the\s+)?(?:" + _P['yemen'] + r"\s+and\s+(?:the\s+)?%s|%s\s+and\s+(?:the\s+)?" + _P['yemen'] + r")" + _THEIR_FIRE
# "Chinese missiles ... after Houthi drones hit Jizan": the group is named for its fire, not as a buyer.
_RAIDS = re.compile(r"\b(?:missiles?|drones?|rockets?|artillery)(?:\s+and\s+(?:missiles?|drones?))?\s+(?:strikes?|attacks?|fire|barrages?|raids?|salvos?|threats?|alerts?)\b", re.I)
_FIRE_ONLY = re.compile(_P['yemen'] + r"(?:'s)?\s+(?:(?!(?:after|as|while|over|in|for|to)\b)\w+\s+){0,2}?(?:missiles?|drones?|attacks?|strikes?|threats?|fire|war|rockets?|barrages?|salvos?|raids?|offensive|advance)\b", re.I)
_MADE_FROM = re.compile(r"\b(?:parts?|components?|engines?|cells?|chips?|electronics|suppliers?|contain\w*|trac(?:e|es|ed)|origin|made in|packed with|arsenal|stockpiles?|programme|built with|powered by)\b|قطع|مكونات|" + _CN + r"(?:-\w+)?\s+" + _P['yemen'] + r"|" + _P['yemen'] + r"\s+(?:\w+\s+)?(?:launch|fire|use|fly)\w*\s+" + _CN, re.I)


def _is_weapon(h):
    """A major Chinese weapon that is bought, delivered, shown or used. Talks and suspicions are not."""
    return bool(_ARMS_NEAR.search(h) and _SUPPLYRX.search(h) and _MAJOR.search(h) and not _PARTS.search(h) and not _HEDGE.search(h) and _CONFIRMED.search(h) and not re.search(r"\breports?\b|\bتقرير\b", h, re.I))


def _state(p, h):
    """The line to one of the four states."""
    q = _P[p]
    if not _PRX[p].search(h):
        return ''
    hedged = bool(_HEDGE.search(h))
    usa = bool(_USRX.search(h))
    houthi, iran = bool(_PRX['yemen'].search(h)), bool(_PRX['iran'].search(h))
    core = _AMID.sub('', h)
    crowd = any(rx.search(core) for rx in (_USRX, _OTHER)) or any(rx.search(core) for x, rx in _PRX.items() if x != p)
    party = not crowd or _party(p, h)

    # An act between the two
    out = _sent_out(q, h)
    if out:
        return out
    m = _EXPEL.search(h)
    if m and re.search(q + r"(?:(?!" + _OTHER.pattern + r").)*$", h[:m.start()] + m.group(0)[:1], re.I | re.S) and re.search(q + r".*" + _CN, h, re.I):
        return 'review' if hedged else 'expel'
    if _SEIZE.search(h) and re.search(q + r".*" + _CN, h, re.I):
        return 'review' if hedged else 'seize'
    if _LEAVE.search(h) and _NOT_SO.search(h) and re.search(r"\b(?:order|tell|ask|expel|telling)\w*\b", h, re.I):
        return ''
    if _LEAVE.search(h) and not _TOLD_BY.search(h):
        return 'pause' if hedged else 'leave'
    if _CUTS.search(h) and _FORCE.search(h):
        return 'leverage' if hedged else 'cutoff'
    m = re.search(q + r"(?:\s+[^\s;|]+){0,4}?\s+" + _BLAMES + _THE + _CN + _TO_CN + r"|" + _CN + r"(?:\s+[^\s;|]+){0,4}?\s+" + _BLAMES + _THE + q + _NOT_VICTIM, h, re.I)
    if m and not re.search(r"\b(?:den(?:y|ies|ied)|not)\b|\b(?:attacks?|strikes?) (?:on|against|in)\s+$", m.group(0), re.I):
        return 'blame'
    if re.search(_CN + r"\s+(?:is |are )?(?:to blame|responsible|behind)\b[^;|]*,\s+" + q + r"(?:\s+[^\s;|]+){0,3}?\s+(?:says?|said)\b", h, re.I):
        return 'blame'
    if re.search(q + r"\s+(?:tells?|told|asks?|asked)\s+" + _WHOM + r"\s+to\b", h, re.I):
        return ''
    if _CANCEL.search(h) and (not usa or re.search(q + _w(4) + _CANCELS, h, re.I)) and not re.search(_CN + _w(3) + _CANCELS, h, re.I):
        return 'review' if hedged else 'cancel'

    # Washington
    if usa and not (iran and _PUNISH.search(h)):
        over = bool(_OVER_CN.search(h))
        hedged = bool(_HEDGE.search(re.sub(r"\btalks\b", ' ', h)))      # "suspends talks" is an act
        if _PUNISH.search(h) and over and (_STATE_FIRM.search(h) or p == 'oman') and not hedged:
            return 'punish'
        if p == 'oman' and re.search(_USA + _w(2) + r"(?:strikes|hits|bombs)\s+(?:oman|duqm|salalah)", h, re.I) and over:
            return 'punish'
        if p == 'iraq' and over and _MONEY.search(h) and _TIES.search(h):
            return 'warn' if hedged else 'dollars'
        if over and re.search(r"(?<!\w)" + _HOLDS + r"(?!\w)", h, re.I) and re.search(r"(?<!\w)" + _GOODS + r"(?!\w)", h, re.I):
            return 'warn' if hedged else 'freeze'
        hedged = bool(_HEDGE.search(h))
        if re.search(r"(?<!\w)" + _WARN + r"(?!\w).*" + q + r".*" + _CN + r"|(?<!\w)" + _WARN + r"(?!\w).*" + _CN + r".*" + q + r"|" + q + r".*(?<!\w)" + _WARN + r"(?!\w).*" + _CN, h, re.I) and (over or party or _THEIR_ROLE.search(h)) or (_THEIR_ROLE.search(h) and re.search(_USA + _w(5) + _WARN + r"(?!\w)", h, re.I)):
            if not (iran or houthi) or re.search(_CN + r"\s+(?:\w+\s+)?(?:ties|links|role|presence|influence|access|contracts?|firms?|deals?)\b", h, re.I):
                return 'object' if p == 'oman' and _OBJECT.search(h) and not re.search(r"\b(?:could|may|might)\b", h, re.I) else 'warn'

    # What Beijing gives or holds
    if _BASE_NEAR.search(h) and not re.search(r"\b(?:usa|american|naval) base\b(?=.*\b(?:attack|strike|hit|struck))", h, re.I):
        if not hedged and _OPENS.search(h):
            return 'opens'
        return 'rights' if not hedged and _RIGHTS.search(h) else 'site'
    if p == 'oman' and not hedged and re.search(_CN + _w(3) + r"(?:warships?|navy|naval|destroyers?|frigates?|fleet)\b.*\b(?:operat\w+|based|deploy\w*|patrol\w*|escort\w*|launch\w*|use[sd]?)\b.*\b(?:from|out of|at|in)\s+(?:\w+\s+)?" + q, h, re.I):
        return 'rights'
    if p in ('uae', 'saudi_arabia') and _PASSED.search(h):
        return 'passed'
    own = _THEIR_ARMS.sub(' ', _TO_THEM.sub(lambda m: ' China ' if _CNRX.search(m.group(0)) else ' ', h)) if houthi else h
    own = _RAIDS.sub(' ', own)
    buys = _STATE_BUYS.search(own)
    mine = bool(buys and _PRX[p].search(buys.group(0)))
    if _own_show(q, h) and not mine:
        return ''
    if (mine or party and not buys and not _OTHER_BUYS.search(own) and _SUPPLYRX.search(own)) and _ARMS_NEAR.search(own):
        b = buys.group(0) if mine else ''
        sure = mine and _MAJOR.search(b) and _CONFIRMED.search(b) and not _PARTS.search(b) and not _HEDGE.search(own[:buys.end()]) and not re.search(r"\breports?\b|\bتقرير\b", h, re.I)
        return 'weapon' if sure or _is_weapon(own) else 'arms'
    if houthi and _ARMS_NEAR.search(h) and re.search(_BOTH % (q, q), h, re.I):
        return 'arms'
    if p == 'uae' and _YUAN_PRICE.search(h) and not hedged:
        return 'yuanoil'
    if _YUAN.search(h) and _YUAN_USE.search(h) and not _YUAN_NOT.search(h) and (party or _CNRX.search(h) or not _OTHER.search(h)):
        return 'yuan'
    if party and _MIL.search(h) and not _SOFT.search(h):
        return 'military'
    if re.search(q + r"(?:\s+[^\s;|]+){0,4}?\s+" + _ASKS + r"(?:\s+[^\s;|]+){0,3}?\s+" + _CN, h, re.I) and _RESTRAIN.search(h) and (iran or houthi or _HORMUZ.search(h)):
        return 'restrain'
    if re.search(_CN + r"(?:\s+[^\s;|]+){0,5}?\s+" + _MEDIATE.pattern, h, re.I) and (iran or houthi) and p in ('saudi_arabia', 'uae'):
        return 'restrain'
    if p == 'oman' and _HORMUZ.search(h) and _JOINT.search(h) and party:
        return 'hormuz'
    if _PORT.search(h) and ((p == 'oman' and _PORT_STEP.search(h)) or (p in ('oman', 'uae') and _PORT_ARMED.search(h))):
        return 'port'
    if p in ('uae', 'saudi_arabia') and _TECH.search(h) and re.search(q + _w(6) + r"(?:" + _DROPS.pattern + r")" + _w(4) + _CN, h, re.I):
        return 'tech'
    if _REVIEW.search(h) and not usa:
        return 'review'
    if p == 'iraq' and _PAUSE.search(h):
        return 'pause'
    return ''


_QUARREL = _rx(r"\b(?:summon\w*|expel\w*|recall\w*|accus\w+|protest(?:s|ed) to)\b", r"(?:ت|ي)ستدعي|استدعت?|(?:ت|ي)طرد")


def classify(head):
    """{line: kind} for one headline. Empty for nearly every headline."""
    h = _tidy(head)
    if not (_CNRX.search(h) or _YUAN.search(h)) or _OLD.search(h):
        return {}
    out = dict(_hits(h))
    if _HIT.search(h) and not out and not _ACCIDENT.search(h) and _BY_OTHERS.search(h):
        return {}
    if _SOFT.search(h) and not _MIL.search(h) and not _QUARREL.search(h) and not out:
        return {}
    kind = _yemen(h)
    if kind and 'yemen' not in out:
        out['yemen'] = kind
    for p in ('saudi_arabia', 'uae', 'iraq', 'oman'):
        if p not in out and not (out.get('iran') or out.get('yemen') in ('hit', 'crew')):
            kind = _state(p, h)
            if kind:
                out[p] = kind
    # A Saudi cargo for China is part of what Riyadh and Beijing trade, so that hit lights both lines.
    if out.get('yemen') in ('hit', 'crew') and re.search(r"\bsaudi (?:oil|crude|cargo)\b", h, re.I):
        out['saudi_arabia'] = 'hit'
    if not out and _PRX['iran'].search(h) and _party('iran', h) and _ARMS_NEAR.search(h) and _SUPPLYRX.search(h) and not _PUNISH.search(h):
        out['iran'] = 'weapon' if _is_weapon(h) else 'arms'
    if not out and _PRX['iran'].search(h) and not _USRX.search(h) and _PASSAGE.search(h) and re.search(r"\b" + _SHIPS + r"\b|\bhormuz\b|هرمز", h, re.I) and not _SEA.search(h):
        out['iran'] = 'passage'
    return out


def level_of(line, kind):
    return KINDS[kind][1]


# ── Reports, and which of them are separate ─────────────────────────────
_SOCIAL = _rx(r"(?:^|\W)(?:t\.me|telegram|reddit|youtube|x\.com|twitter|bsky|bluesky|facebook|instagram|tiktok|nitter)(?:\W|$)", r"^@|^r/")
_WIRES = r"(?:bloomberg|reuters|associated press|afp|wall street journal|wsj|financial times|new york times|nyt|washington post|cnn|axios|newsweek|nikkei|the information|politico|middle east eye|mee|بلومبرغ|بلومبيرغ|رويترز|وول ستريت جورنال|فايننشال تايمز)"
_NAMED = re.compile(r"\b(" + _WIRES + r")\b(?:\s+(?:report\w*|says?|citing)|\s*[:,;]|\s*$)|\b(?:tells?|told|according to|cited by|reports?|لـ?|وفق|بحسب|عن)\s+(?:the\s+)?(" + _WIRES + r")\b|\b(" + _WIRES + r") report\b|^(" + _WIRES + r")\b", re.I)
_RELAY = _rx(r"\breport(?:s|edly)?\s*$|^reports?\s*[:,;]|\breportedly\b|\b(?:new )?report (?:says?|claims?|reveals?)\b|[:,;]\s*reports?\b|\bsources say\b|\baccording to (?:a )?reports?\b", r"تقرير|تقارير|وفق مصادر")


def _origin(title, outlet):
    """(who first reported it, True when this outlet only passes it on)."""
    t = _tidy(title)
    m = _NAMED.search(t)
    if m:
        name = next(g for g in m.groups() if g).lower()
        return name, name not in outlet.lower()
    return outlet.lower(), bool(_RELAY.search(t))


def _words(t):
    return set(re.findall(r"\w{3,}", _tidy(t).lower()))


def separate(rows):
    """One row for each separate source among these reports."""
    kept, relays = [], []
    for r in sorted(rows, key=lambda r: r['when']):
        who, passes_on = _origin(r['title'], r['outlet'])
        w = _words(r['title'])
        if passes_on and who == r['outlet'].lower():
            relays.append(r)                              # "report says", with no name
            continue
        if any(who == k[0] or (w and k[1] and len(w & k[1]) / len(w | k[1]) >= 0.8) for k in kept):
            continue
        kept.append((who, w, r))
    return [k[2] for k in kept] or relays[:1]


def _ts(v):
    try:
        t = v if isinstance(v, datetime) else datetime.fromisoformat(str(v).replace('Z', '+00:00'))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _redated(a):
    try:
        from redated import is_redated
        return is_redated(a)
    except Exception:
        return False


def _headline(a):
    """(headline, outlet). An outlet with a hyphen in its name ("Asharq Al-Awsat") also comes off the end."""
    title, outlet = _us._split_title(a)
    head, dash, tail = title.rpartition(' - ')
    if dash and head and 0 < len(tail) <= 60 and (tail.lower() == outlet.lower() or outlet in ('', 'Google News')):
        return head.strip(), tail.strip()
    return title, outlet


def reports(articles, now=None):
    """(rows, names): the headlines that light a line, and how many name China and each country."""
    now = now or datetime.now(timezone.utc)
    rows, names, seen = [], {p: 0 for p in _P}, set()
    for a in articles or []:
        try:
            if not isinstance(a, dict) or _redated(a):
                continue
            title, outlet = _headline(a)
            title = ' '.join(re.sub(r'<[^>]+>', ' ', title).split())
            key = (re.sub(r'\W+', '', title.lower())[:90], outlet.lower())
            if not title or len(title) > 260 or not outlet or key in seen or _SOCIAL.search(outlet) or _SOCIAL.search(_us._s(a.get('source'))):
                continue
            seen.add(key)
            when = _us._when(a)
            if when is None or when < now - timedelta(days=STORE_DAYS) or when > now + timedelta(days=1):
                continue
            t = _tidy(title)
            if _CNRX.search(t):
                for p, rx in _PRX.items():
                    names[p] += bool(rx.search(t))
            for line, kind in classify(title).items():
                rows.append({'line': line, 'kind': kind, 'title': title[:240], 'outlet': outlet, 'url': _us._safe_url(a.get('url') or a.get('link')), 'when': min(when, now).isoformat()})
        except Exception:
            continue
    return rows, names


def _merge(rows, now):
    """Each report once, read again by today's rules, newest first."""
    out, seen = [], set()
    for r in rows:
        if not isinstance(r, dict) or not r.get('title') or not _ts(r.get('when')) or now - _ts(r['when']) > timedelta(days=STORE_DAYS):
            continue
        kind = classify(r['title']).get(r.get('line'))
        key = (r.get('line'), re.sub(r'\W+', '', r['title'].lower())[:90], str(r.get('outlet')).lower())
        if kind and key not in seen:
            seen.add(key)
            out.append(dict(r, kind=kind))
    return sorted(out, key=lambda r: r['when'], reverse=True)[:MAX_ROWS]


def collect(tracker, articles, redis_get, redis_set, now=None):
    """Save this tracker's reports. Returns (reports of all trackers, names)."""
    now = now or datetime.now(timezone.utc)
    fresh, names = reports(articles, now)
    mine = {}
    every = []
    for t in TRACKERS:
        try:
            box = redis_get(REPORTS_KEY % t)
        except Exception:
            box = None
        got = box.get('rows') if isinstance(box, dict) and isinstance(box.get('rows'), list) else []
        if t == tracker:
            got = mine = _merge(fresh + got, now)
        every += got
    if mine or fresh:
        redis_set(REPORTS_KEY % tracker, {'version': __version__, 'ts': now.isoformat(), 'rows': mine}, ttl=STORE_TTL)
    return _merge(every, now), names


# ── From reports to a level ─────────────────────────────────────────────
def _best(rows):
    """The report that the page quotes: with a link, in English, from a widely read newsroom."""
    try:
        import iraq_hold
        known, latin = iraq_hold._KNOWN, iraq_hold._LATIN
        return sorted(rows, key=lambda r: (not r['url'], not latin.match(r['title']), not known.search(r['outlet']), -_ts(r['when']).timestamp()))
    except Exception:
        return sorted(rows, key=lambda r: (not r['url'], -_ts(r['when']).timestamp()))


def events(line, rows, now=None):
    """This line's events, the strongest first."""
    now = now or datetime.now(timezone.utc)
    by, out = {}, []
    for r in rows:
        if r['line'] == line:
            by.setdefault(KINDS[r['kind']][0], []).append(r)
    for family, got in by.items():
        got = sorted(got, key=lambda r: r['when'], reverse=True)
        fresh = [r for r in got if now - _ts(r['when']) <= timedelta(days=KEEP_DAYS)]
        if not fresh:
            continue
        found = None
        for lv in (4, 3):
            strong = [r for r in got if level_of(line, r['kind']) >= lv]
            for r in [r for r in fresh if level_of(line, r['kind']) >= lv]:
                near = [o for o in strong if abs(_ts(o['when']) - _ts(r['when'])) <= timedelta(days=SAME_EVENT_DAYS)]
                n = separate(near)
                if len(n) >= 2:
                    found = (lv, near, len(n))
                    break
            if found:
                break
        lv, use, n = found or (2, fresh, len(separate(fresh)))
        top = _best([r for r in use if level_of(line, r['kind']) >= lv] or use)
        kind = min((r['kind'] for r in use if level_of(line, r['kind']) >= lv), key=lambda k: KINDS[k][1]) if found else top[0]['kind']
        out.append({'family': family, 'kind': kind, 'level': lv, 'outlets': n, 'last': use[0]['when'] if not found else max(r['when'] for r in use), 'item': top[0], 'items': top[:4]})
    return sorted(out, key=lambda e: (-e['level'], RANK.index(e['family']), -_ts(e['last']).timestamp()))


def _say(line, e):
    p = NAMES[line]
    kind = e['kind']
    if kind == 'hit':
        text = HIT_SAYS.get(line, 'Chinese ships, workers or firms were hit.')
    elif kind == 'arms' and line == 'yemen':
        text = 'Reports link Chinese arms or parts to the Houthis.'
    else:
        text = KINDS[kind][2].format(p=p, P=p[:1].upper() + p[1:])
    if KINDS[kind][1] > e['level']:
        text += ' Only one source reports it so far.'
    return text


def payload(line, rows, names, read=0, now=None):
    """The wheel's record for spoke:china:<line>."""
    now = now or datetime.now(timezone.utc)
    got = events(line, rows, now)
    e = got[0] if got else None
    level = e['level'] if e else 1 if names.get(line) else 0
    label = LABELS[line]
    if e:
        item = e['item']
        signal = '%s: "%s" (%s)' % (label, _us._cut(item['title'], 140), item['outlet'])
        fams = {x['family'] for x in got if x['level'] >= 2}
        push, back = bool(fams & set(PRESSURE)), bool(fams & set(SUPPORT))
        lean = 'mixed' if push and back else 'pressure' if push else 'support' if back else 'talks'
        basis = '%d separate %s; %s' % (e['outlets'], 'source' if e['outlets'] == 1 else 'sources', 'L3 and above need two' if e['level'] == 2 and KINDS[e['kind']][1] > 2 else 'the newest report is from %s' % e['last'][:10])
    else:
        item, lean = None, ''
        signal = ('%s: background mentions of China only this week.' % label) if level else 'No reporting this cycle named both China and %s.' % NAMES[line]
        basis = 'no arms, money, base or bargaining step in the news'
    return {
        'ts': now.isoformat(), 'hub': 'china', 'country': line, 'spoke': line, 'level': level, 'basis': basis,
        'node_class': CLASSES.get(line, 'peer'), 'relationship': CLASSES.get(line, 'peer'), 'lean': lean, 'track': 'pressure' if lean == 'pressure' else '',
        'plain': _say(line, e) if e else '', 'top_signal': _us._cut(signal, 220), 'signal_url': item['url'] if item else '', 'why': _us._cut(WHY[line], 240),
        'items': len([r for r in rows if r['line'] == line]), 'live_threads': [x['kind'] for x in got], 'thread_outlets': {x['kind']: x['outlets'] for x in got},
        'evidence': [{'title': _us._cut(i['title'], 200), 'outlet': i['outlet'], 'url': i['url'], 'published': i['when']} for i in (e['items'][:3] if e else [])],
        'trajectory': {'direction': 'holding', 'level': level, 'confidence': 'corroborated' if e and e['outlets'] >= 2 else 'reported' if level else 'no_evidence'},
        'read': {'read': read, 'named_both': names.get(line, 0), 'on_topic': len(got)}, 'source': 'china_gulf_lines', 'builder': 'china_gulf_lines ' + __version__,
    }


# ── The hooks ───────────────────────────────────────────────────────────
SEARCH_WAIT = 160       # seconds: search_health.py's longest wait, then the search and one retry


def search(line):
    """This line's own free news search. Its stories go to the line only, never to the tracker.
    It runs in a thread of its own, so search_health.py does not count it as one of the tracker's."""
    out = []
    import threading
    # When Google refuses searches, search_health.py has a scan wait up to two minutes and then ask.
    # So a scan gives this search that time. A page request can't wait: its thread takes the name
    # that search_health.py never holds back.
    try:
        import search_health
        scan = search_health._is_scan_thread()
    except Exception:
        scan = False
    t = threading.Thread(target=_search, args=(line, out), daemon=True, name='china-lines-search' if scan else 'ThreadPoolExecutor-china-lines')
    t.start()
    t.join(SEARCH_WAIT if scan else 20)
    if t.is_alive():
        print('[China lines] %s search gave no answer in time' % line)
    return list(out)


def _search(line, out):
    try:
        import xml.etree.ElementTree as ET
        import requests
        import evidence_rules as _ER
        r = requests.get(_ER.fresh_url(SEARCHES[line]), timeout=12, headers={'User-Agent': 'Mozilla/5.0'})
        if r.status_code != 200:
            print('[China lines] %s search refused: status %s' % (line, r.status_code))
        else:
            for i in ET.fromstring(r.content).findall('.//item')[:60]:
                out.append({'title': i.findtext('title', ''), 'url': i.findtext('link', ''), 'published': i.findtext('pubDate', ''), 'source': i.findtext('source', '') or 'Google News'})
    except Exception as e:
        print('[China lines] %s search failed: %s' % (line, str(e)[:100]))


def _get(key):
    import json
    v = _us._cmd(['GET', key])
    return json.loads(v) if isinstance(v, str) else v


def _set(key, value, ttl=None):
    import json
    return _us._cmd(['SET', key, json.dumps(value, default=str), 'EX', int(ttl or STORE_TTL)]) == 'OK'


def run(country, articles, redis_get=_get, redis_set=_set, find=search, now=None):
    """Called once in a tracker's scan. Saves its reports, and its line when it has one. Never raises."""
    try:
        more = find(country) if country in LINES else []
        every, names = collect(country, list(articles or []) + more, redis_get, redis_set, now)
        if country not in LINES:
            return None
        p = payload(country, every, names, read=len(articles or []) + len(more), now=now)
        old = redis_get('spoke:china:%s' % country)
        was = old.get('level') if isinstance(old, dict) else None
        if isinstance(was, (int, float)):
            p['trajectory']['direction'] = 'expanding' if p['level'] > was else 'contracting' if p['level'] < was else 'holding'
        ok = redis_set('spoke:china:%s' % country, p, ttl=_us.SPOKE_TTL)
        print('[China lines] spoke:china:%s L%d %s (%s; %d articles, %d from its own search)%s' % (country, p['level'], ', '.join(p['live_threads']) or 'quiet', p['basis'], p['read']['read'], len(more), '' if ok else ' -- NOT SAVED'))
        return p
    except Exception as e:
        print('[China lines] %s skipped: %s' % (country, str(e)[:140]))
        return None


def for_iran(built, articles, redis_get=_get, redis_set=_set, now=None):
    """China's line to Iran has its own reader (hub_spokes.py). An attack on Chinese ships or
    workers, or a passage deal, replaces its reading only when it is the stronger one."""
    try:
        every, names = collect('iran', articles, redis_get, redis_set, now)
        ours = payload('iran', every, names, read=len(articles or []), now=now)
        if ours['level'] >= 2 and ours['level'] > (built.get('level') or 0):
            return dict(built, **{k: ours[k] for k in ('level', 'basis', 'lean', 'track', 'plain', 'top_signal', 'signal_url', 'why', 'items', 'live_threads', 'thread_outlets', 'evidence', 'trajectory', 'source', 'builder')})
    except Exception as e:
        print('[China lines] iran skipped: %s' % str(e)[:140])
    return built
