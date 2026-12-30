"""
lebanon_war_rules.py -- six more events that bring Lebanon to L5. No network, no Redis.

THE RULES (agreed Dec 27 2026). Two outlets for each, and WHOSE DATE below.
  1  Israeli forces push into new ground in Lebanon.
  2  War is declared, or outlets report full war between Israel and Hizballah.
  3  Strikes kill 100 or more people in Lebanon in one day.
  4  Iranian forces fire from Lebanon, or arrive to fight there.
  5  Hizballah takes a state building or part of Beirut by force, or armed groups fight
     in its streets.
  6  The Syrian army crosses the border and fights inside Lebanon.
The airports and the fight between armed Hizballah members and the army are in
lebanon_l5_rule.py. Rocket fire at Israel is read by the vectors in rhetoric_tracker.py.

BEFORE THIS the tracker looked for exact phrases ("ground invasion lebanon"), so
"Israel launches ground invasion of Lebanon" stayed at L4.

WHAT DOES NOT COUNT
  - A warning, a threat, a plan, a drill, a question or a denial.
  - 1982, 2006, 2024 and any other year than this one, and anniversaries.
  - A raid, or work inside the ground that Israel already holds.
  - A death toll that adds up a week, a month or the war.
  - One side's claim about the other side. It is named on the page and does not count.
    A side's report about its own act counts ("the Israeli army says it launched ..."). So do a
    death toll from Lebanon's health ministry, and what the Lebanese state says about Israel or Iran.
  - Iranian advisers and commanders, alive or killed. They are not a fighting force.
  - A border clash that stays on the Syrian side.
  - Protesters, family feuds and fights in the Palestinian camps.

WHOSE DATE
  Google News can give an old story a new date, and Lebanon had an invasion, a war and mass
  casualties earlier in 2026. So a story with only Google's date can support an event, but it
  cannot set one. An invasion, war and 100 killed in a day need two outlets with their own link
  and date (own_date in us_iran_state.py). The other three need one. The end of an event needs one.

WHEN IT COMES DOWN
  Two outlets report the end (a ceasefire, a withdrawal, calm in Beirut). Else seven days
  after the last report, because the tracker keeps a week of reports.

CHECKED Dec 27 2026 on 423 headlines (tests/lebanon_war_headlines.txt has them, with the
first-try results). A new wording can still be missed: two outlets are needed in any case, and
result['l5_rule']['war_reports'] lists every report that these rules matched this week.

HOW A HEADLINE IS READ
  It is cut into clauses, so "UN warns of disaster as Israel launches ground invasion of
  Lebanon" is read as news and "Israel warns of ground invasion of Lebanon" is not.
  English and Arabic. Hebrew and French headlines are not read by these rules.

read(headline, ...) and state(week_ev, l5, now) are pure; tests/test_lebanon_war_rules.py runs them.
"""
import re
from datetime import datetime, timezone

import lebanon_l5_rule as _L5

__version__ = '1.1.0'
LEVEL = 5
INVASION, WAR, STRIKES, IRAN, BEIRUT, SYRIA = 'war:invasion', 'war:war', 'war:mass_strikes', 'war:iran', 'war:beirut', 'war:syria'
CEASEFIRE, ISRAEL_LEAVES, IRAN_LEAVES, SYRIA_LEAVES, BEIRUT_CALM = 'war:ceasefire', 'war:israel_leaves', 'war:iran_leaves', 'war:syria_leaves', 'war:beirut_calm'
EVENTS = (WAR, INVASION, SYRIA, IRAN, STRIKES, BEIRUT)
CLAIM = ':claim'                       # added to a thread's name when only the other side says it


_SAME = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ى': 'ي', '“': ' ', '”': ' ', '"': ' ', '«': ' ', '»': ' ', '„': ' ', '‘': "'"})


def _rx(p):                            # Arabic letters that writers mix up count as one letter
    return re.compile(p.translate(_SAME), re.I)


_HEZ = r"(?:hezbollah|hizballah|hizbullah|hizbollah|hezballah)"
_LEB = r"(?:(?:southern|south|south-?east\w*|south-?west\w*|eastern|east|northern|north|central)\s+)?leban(?:on|ese)\b"
_AR_HEZ = r"حزب\s*الله"

# ── What makes any clause no news ───────────────────────────────────────
_OLD = _rx(
    r"\b(?:anniversar\w+|commemorat\w+|remember\w*|years? ago|months? ago|decades? ago|looking back|look back|back in|timeline|history|historic\w*|archives?|explainer|explained|"
    r"documentary|memoirs?|book|film|lessons|veterans?|recall\w*|that began|flashback|retrospective|opinion|analysis|what we know about the)\b"
    r"|\b(?:an?|one|two|three|four|five|ten|\d+)\s+(?:years?|months?|weeks?|decades?)\s+(?:after|since|on|later|from)\b"
    r"|ذكرى|قبل\s+(?:عام|سنة|سنوات|أعوام|عقود|أشهر)|بعد\s+(?:عام|عامين|سنة|سنوات|أعوام|عقود|أشهر)\s+(?:على|من)|(?<!\S)(?:تاريخ|وثائقي|تحليل|رأي|مقال)(?!\S)")
_YEAR = _rx(r"(?<![\d,.])(?:19[4-9]\d|20[0-4]\d)(?![\d,.]\d|\d)")
_NOT_NOW = _rx(
    r"\b(?:will|would|could|should|must|may|might|can|cannot|if|unless|whether|not|no|never|nor|without|n[’']t|won[’']t|isn[’']t|den(?:y|ies|ied)|false|fake|rumou?rs?|"
    r"plan(?:s|ned|ning)?|threat\w*|vows?|warn\w*|calls? (?:for|on)|urges?|demands?|risks?|risking|fears?|feared|avoid\w*|avert\w*|prevent\w*|stave|"
    r"ready|readies|readying|poised|brink|verge|edge|loom\w*|mull\w*|weigh\w*|consider\w*|stud(?:y|ies|ying)|eyes|eyeing|options?|prepar\w*|expected|likely|imminent|possible|potential|possibility|"
    r"hints?|signals?|talk of|nearing|closer to|close to|slid\w* (?:to|toward)\w*|heading (?:for|to|toward)\w*|towards?\s+(?:[\w-]+\s+){0,2}war|brac(?:e|es|ing)|scenario|simulat\w*|train(?:s|ing)?|drills?|exercis\w*|war ?games?|rehears\w*|practi[cs]\w*|"
    r"tomorrow|soon|before|until|ahead of|oppos\w*|reject\w*|refus\w*|rul(?:es|ed) out|repel\w*|thwart\w*|foil\w*|approv\w*|authori[sz]\w*|debat\w*|discuss\w*|propos\w*|seek\w*|wants?|hopes?|"
    r"halts?|halted|postpon\w*|cancel\w*|ends?|ended|ending|withdr\w*|pull(?:s|ed|ing)? (?:back|out)|when|since|how|why|what)\b"
    r"|\bto\s+(?:launch|begin|start|expand|widen|invade|send|deploy|push|enter|move|advance|cross|seize|take|declare|resume|go|fight israel)\b|\?|؟"
    r"|(?<!\S)(?:لن|لا|لم|سوف|قد|إذا|اذا|هل|ليس|بدون|نفي|ينفي|تنفي|نفى|نفت|يهدد|تهدد|هدد|تهديد\S*|بالتهديد|يحذر|تحذر|حذر|حذرت|تحذير\S*|يحذّر|تحذّر|يدعو|يدعو|احتمال\S*|إمكانية|امكانية|"
    r"شائعات|مخاوف|خشية|خطر|شبح|حافة|يستعد|تستعد|استعداد\S*|استعدادا|يستعدون|يدرس|تدرس|دراسة|يبحث|تبحث|خطة|خطط|يخطط|تخطط|يلوّح|يلوح|تلوح|تلوّح|تمرين|مناورة|مناورات|تدريب\S*|يحاكي|تحاكي|"
    r"منع|لمنع|تجنب|لتجنب|رفض|يرفض|ترفض|يصد|صد|التصدي|إحباط|وشيك\S*|محتمل\S*|متوقع|سيناريو|عند|عندما|منذ|قبل|سي(?:بدأ|شن|دخل|جتاح|وسع|طلق)\S*|ست(?:بدأ|شن|دخل|جتاح|وسع|طلق)\S*|ل(?:شن|بدء|توسيع|إطلاق))(?!\S)")

# ── Clauses, and who says it ────────────────────────────────────────────
_CLAUSE = _rx(r"\s*[;,،؛]\s+|\s+[-–—|]\s+|\s*:\s+|\s*\.\.\.\s*|\s*…\s*|(?<=[.!])\s+|\n+"
              r"|\s+(?=(?:as|while|whereas|after|amid|but|following|days after|hours after)\s)"
              r"|\s+(?=(?:فيما|بينما|بعد|وسط|بالتزامن|على وقع|مع)\s)")
_LEAD = _rx(r"^(?:as|while|whereas|after|amid|but|and|following|(?:days|hours)\s+after|فيما|بينما|بعد|وسط|بالتزامن مع|بالتزامن|على وقع|مع)\s+|^\W*(?:breaking|urgent|just in|watch|video|live|update|latest|عاجل|شاهد|بالفيديو)\b\W*")
_SAYS = r"(?:says?|said|claims?|claimed|alleg\w+|accus\w+|report(?:s|ed)|announc\w+|confirms?|confirmed|states?|tells?|told|insists?|admits?|acknowledges?)"
_SPEAKER = (
    ('israel', r"(?:israel(?:i|['’]s)?(?:\s+(?:army|military|forces|defen[cs]e (?:minister|forces)|officials?|government|media|minister|prime minister|pm))?|(?:the\s+)?idf|netanyahu|katz)"),
    ('hizballah', r"(?:(?:the\s+)?" + _HEZ + r"(?:['’]s)?(?:\s+(?:chief|leader|mp|official|secretary-general|deputy))?(?:\s+(?:naim\s+)?qassem)?|qassem|al-?manar|al-?mayadeen)"),
    ('iran', r"(?:iran(?:ian|['’]s)?(?:\s+(?:guards|revolutionary guards?|army|officials?|state (?:tv|media)|foreign (?:minister|ministry)|president|media))?|irgc|tehran|khamenei|(?:the\s+)?revolutionary guards?)"),
    ('syria', r"(?:syria(?:n|['’]s)?(?:\s+(?:army|defen[cs]e ministry|officials?|state (?:tv|media)|government|foreign ministry|president))?|damascus|sharaa)"),
    ('ministry', r"(?:(?:lebanon(?:['’]s)?|lebanese|the)?\s*(?:public\s+)?health ministry|ministry of (?:public\s+)?health|health minister|health officials?|civil defen[cs]e|red cross|rescuers|medics|hospitals?)"),
    ('lebanon', r"(?:lebanon(?:['’]s)?(?:\s+(?:army|pm|prime minister|president|government|officials?|state media|nna))?|lebanese\s+(?:army|military|officials?|authorities|government|president|prime minister|state media|pm|security (?:sources?|officials?))|beirut|aoun|salam|berri)"),
)
_AR_SPEAKER = (
    ('israel', r"(?:الجيش\s+الإسرائيلي|جيش\s+الاحتلال|إسرائيل|نتنياهو|كاتس|إعلام\s+(?:إسرائيلي|عبري)|القناة\s+\S+(?:\s+العبرية)?)"),
    ('hizballah', r"(?:" + _AR_HEZ + r"|قاسم|المنار|الميادين)"),
    ('iran', r"(?:إيران|طهران|الحرس\s+الثوري|خامنئي)"),
    ('syria', r"(?:سوريا|دمشق|وزارة\s+الدفاع\s+السورية|الشرع)"),
    ('ministry', r"(?:وزارة\s+الصحة(?:\s+اللبنانية)?|الصحة\s+اللبنانية|الصليب\s+الأحمر|الدفاع\s+المدني)"),
    ('lebanon', r"(?:الجيش\s+اللبناني|الجيش|لبنان|عون|سلام|بري|الوكالة\s+الوطنية)"),
)
_FIRST = [(who, _rx(r"^\W*" + p + r"\s+" + _SAYS + r"\b(?:\s+that\b)?|^\W*" + p + r"\s*:\s+")) for who, p in _SPEAKER]
_LAST = [(who, _rx(r"(?:,|[-–—:])?\s+" + p + r"\s+" + _SAYS + r"\W*$|\baccording to\s+" + p + r"|[:–—-]\s*" + p + r"\W*$|\bin\s+" + p + r"\s+(?:claim|account)\b")) for who, p in _SPEAKER]
_AR_FIRST = [(who, _rx(r"^\W*" + p + r"\s*:\s*|^\W*" + p + r"\s+(?:يعلن|تعلن|أعلن|أعلنت|يزعم|تزعم|يقول|تقول|قال|قالت|يؤكد|تؤكد|يتهم|تتهم)\s+(?:أن\S*\s+)?|(?:بحسب|وفق|حسب)\s+" + p)) for who, p in _AR_SPEAKER]
_OUTLET_TAIL = _rx(r"\s+[-–—|]\s+(?:the\s+)?[^-–—|]{2,40}$")


def _speaker(head):
    """Who the headline quotes: a side, 'ministry', 'lebanon' or ''."""
    for who, rx in _FIRST + _LAST + _AR_FIRST:
        if rx.search(head):
            return who
    return ''


# Whose own word is enough, for each event.
_OWN = {INVASION: ('israel', 'lebanon'), WAR: ('israel', 'hizballah', 'lebanon'), STRIKES: ('ministry', 'lebanon'), IRAN: ('iran', 'lebanon'), BEIRUT: ('hizballah', 'lebanon'), SYRIA: ('syria',)}

# ── 1. Israeli forces push into new ground ──────────────────────────────
# Words are looked for in any order inside one clause: headlines put them in every order.
_ISR = r"\b(?:israel(?:i|is|['’]s)?|idf|netanyahu|katz)\b"
_AR_ISR = r"(?:إسرائيل\S*|الإسرائيلي\S*|الاحتلال|جيش\s+العدو|قوات\s+العدو|العدو)"
_START = r"(?:launch\w*|beg[iau]n\w*|start\w*|open(?:s|ed)|mount\w*|expand\w*|widen\w*|extend\w*|broaden\w*|deepen\w*|escalat\w*|under ?way|press(?:es|ed)\s+(?:on|ahead)|new)"
_GROUND = r"(?:ground\s+(?:invasion|offensive|operations?|assault|campaign|attack|incursions?|push|war|manoeuvres?|maneuvers?|advance)|land\s+(?:invasion|offensive|operation|incursion)|invasion|(?<!air )(?<!peace )(?<!charm )(?<!diplomatic )offensive)"
_PLACE = (r"(?:(?:\w+\s+)?leban(?:on|ese)|litani|zahrani|awali|iqlim|nabati?y?eh|nabatiyeh|bint\s+jbeil|khiam|marjayoun|marjeyoun|tyre|sidon|bekaa|hasbaya|naqoura|jezzine|beaufort|tibnin|maroun\s+al[- ]ras|"
          r"aita\s+al[- ]shaab|kfar\s?kila|rashaya|beirut)")
_AR_PLACE = r"(?:\S*لبنان\S*|\S*اللبناني\S*|الليطاني|النبطية|صور|صيدا|الخيام|بنت\s+جبيل|إقليم\s+التفاح|جزين|مرجعيون|الزهراني|الأولي|الناقورة|البقاع|حاصبيا|الجنوب)"
_ADVANCE = _rx(r"\b(?:push\w*|advanc\w*|thrust\w*|pour\w*|roll\w*|driv(?:e|es|ing)|drove|surg\w*|sweep\w*|swept|cross\w*|mov(?:e|es|ed|ing)|press(?:es|ed|ing)?|sen(?:ds?|t))\b[^.]{0,50}\b(?:into|deeper|further|past|beyond|across|over|north|outside|on|toward|towards|to)\b|\bdeepest\s+(?:\w+\s+)?advance\b|\bcross\w*\s+(?:the\s+)?(?:litani|zahrani|awali|yellow\s+line)\b")
_TAKE = _rx(r"\b(?:captur(?:e|es|ed|ing)|seiz(?:e|es|ed|ing)|occup(?:y|ies|ied)|overr[ua]n\w*|(?:tak(?:e|es|ing)|took|gain\w*|now|claims?)\s+(?:full\s+|operational\s+)?control|tak(?:e|es)|took|falls?\s+to)\b")
_LAND = r"(?:towns|villages|cit(?:y|ies)|town\s+of|strategic|heights|hills?|hilltops?|ridges?|territory|new\s+ground|castle|beaufort|khiam|bint\s+jbeil|nabati?y?eh|marjayoun|marjeyoun|naqoura|tyre|sidon|jezzine|areas)"
_REACH = _rx(r"\b(?:reach(?:es|ed)?|encircl\w*|surround\w*|besieg\w*|clos(?:e|es|ed|ing)\s+in\s+on)\b[^.]{0,40}\b" + _PLACE)
_INVADE = _rx(r"\binvad(?:e|es|ed|ing)\b|" + _ISR + r"(?:\s+[\w'’-]+){0,2}?\s+(?:enter(?:s|ed)?)\s+(?:into\s+)?(?:south\w*\s+)?lebanon\b")
_GROUND_NEWS = _rx(r"^israeli?\s+ground\s+(?:invasion|incursion|offensive)\s+(?:into|in|of)\s+" + _LEB)
_TROOPS = _rx(r"\b(?:troops|tanks|soldiers|forces|army|military|armou?r\w*|columns?|brigades?|divisions?|paratroopers|commandos|idf|infantry)\b")
_AR_GROUND = r"(?:(?:ال)?عملي(?:ة|ات|ته|اته|تها|اتها)\s+(?:ال)?(?:عسكرية\s+)?(?:ال)?بري\S*|(?:ال)?هجوم\S*\s+(?:ال)?بري\S*|(?:ال)?اجتياح\S*|(?:ال)?غزو\S*|(?:ال)?توغل(?:\S*\s+(?:ال)?بري\S*|ه|ها|اته|اتها)(?!\S))"
_AR_START = r"(?<!\S)(?:و)?(?:يبدأ|تبدأ|بدأ|بدأت|بدء|باشر\S*|يباشر|يطلق|أطلق|تطلق|أطلقت|إطلاق|يشن|تشن|شن|شنت|يوسع|توسع|وسع|وسعت|يوسّع|توسّع|توسيع|يعمق|تعمق|عمق|عمقت|انطلاق|انطلقت)(?!\S)"
_AR_INVADE = _rx(r"(?<!\S)(?:يجتاح|تجتاح|اجتاح|اجتاحت|يغزو|تغزو)(?!\S)")
_AR_ADVANCE = _rx(r"(?<!\S)(?:تتقدم|يتقدم|تقدمت|تقدم|تتوغل|يتوغل|توغلت|توغل|تعبر|عبرت|تندفع|تدخل|دخلت)\s+(?:\S+\s+){0,3}?(?:نحو|باتجاه|عمق|إلى|شمال|داخل|خارج|مشارف)")
_AR_TAKE = _rx(r"(?<!\S)(?:يحتل|تحتل|احتل|احتلت|(?:يسيطر|تسيطر|سيطر|سيطرت|السيطرة)\s+على)\s+(?:\S+\s+){0,2}?(?:بلدات|بلدة|مدينة|قرى|مرتفعات|تلة|تلال|الخيام|بنت\s+جبيل|قلعة|مناطق)")
# Work inside the ground that Israel holds, a raid, and air strikes.
_HELD = _rx(r"\b(?:raid(?:s|ed|ing)?|patrols?|buffer\s+zone|security\s+zone|yellow\s+line|positions?\s+it\s+(?:holds|occupies)|occupied|occupies|occupying|occupation|demolish\w*|blow\w*\s+up|detonat\w*|booby\w*|bulldoz\w*|tunnels?|weapons|arms|cache|depot|humanitarian|aid|"
            r"abduct\w*|kidnap\w*|detain\w*|arrest\w*|snatch\w*|infiltrat\w*|leaflets?|roadblock\w*|fighters?|operatives?|shepherd\w*|refugees|displaced|residents\s+return|air\s?(?:strikes?|raids?)|warplanes|drones?|fire\s+(?:at|on)|shell\w*)\b"
            r"|مداهمة|منطقة\s+عازلة|المنطقة\s+العازلة|الشريط|المحتل\S*|تفجير|يفجر|نفق|أنفاق|أسلحة|غارة|غارات|قوة\s+(?:إسرائيلية|معادية|من)|دورية|خطف|اختطاف|تمشيط|راعي|قنابل|تجريف|جرافات|نسف")
_BEYOND = _rx(r"\b(?:beyond|past|outside|north\s+of|widens?|expands?|extends?|cross(?:es|ed|ing)?)\s+(?:of\s+)?(?:the\s+|its\s+)?(?:[\w'’-]+\s+){0,2}?(?:buffer\s+zone|security\s+zone|occupied\s+(?:strip|zone|area)|yellow\s+line|demarcation\s+line|litani)\b|خارج\s+(?:المنطقة\s+العازلة|الشريط)|شمال(?:ي)?\s+(?:نهر\s+)?الليطاني")
_VILLAGE = _rx(r"\b(?:village|hamlet|farms?|house|home|valley|airspace|waters)\b|(?<!\S)(?:بلدة|قرية|وادي|أطراف)(?!\S)")
_GROUND_OP = _rx(r"\b" + _START + r"\b[^.]{0,60}\b" + _GROUND + r"\b|\b" + _GROUND + r"\b[^.]{0,60}\b" + _START + r"\b")
_AR_GROUND_OP = _rx(_AR_START + r"\s+(?:\S+\s+){0,3}?" + _AR_GROUND)
_PLACE_RX, _AR_PLACE_RX = _rx(r"\b" + _PLACE + r"\b"), _rx(r"(?<!\S)" + _AR_PLACE + r"(?!\S)")
_LAND_RX = _rx(r"\b" + _LAND + r"\b")
_OTHER_ARMY = _rx(r"\b(?:lebanese|syrian|iranian)\s+(?:army|forces|troops|soldiers|military)\b")


def _invasion(part, head):
    if not _BEYOND.search(part) and _HELD.search(part):
        return False
    here = _PLACE_RX.search(part) or _AR_PLACE_RX.search(part) or (not _NOT_LEB.search(part) and (_PLACE_RX.search(head) or _AR_PLACE_RX.search(head)))
    if not here or _OTHER_ARMY.search(part) or _NOT_LEB.search(part):
        return False
    if re.search(_ISR, head, re.I):
        if _GROUND_OP.search(part) and not re.search(r"\b(?:hezbollah|hizb\w+|diplomatic|legal|media)\s+(?:\w+\s+)?offensive\b", part, re.I):
            return True
        if _INVADE.search(part) or _GROUND_NEWS.search(part):
            return True
        if _BEYOND.search(part) and (_ADVANCE.search(part) or _TAKE.search(part) or _TROOPS.search(part)) and not _STRUCK_AIR.search(part):
            return True
        if (_TROOPS.search(part) or re.search(r'\bdeeper\s+into\b', part, re.I)) and _ADVANCE.search(part) and _PLACE_RX.search(part) and not _VILLAGE.search(head):
            return True
        if (_TAKE.search(part) and _LAND_RX.search(part) or _REACH.search(part) or re.search(r'\bcontrol\s+(?:of|over)\s+(?:the\s+)?litani\b', part, re.I)) and (_PLACE_RX.search(part) or _TROOPS.search(part)):
            return True
    if re.search(_AR_ISR.translate(_SAME), head):
        return bool(_AR_GROUND_OP.search(part) or _AR_INVADE.search(part) or _AR_TAKE.search(part)
                    or _AR_ADVANCE.search(part) and not _VILLAGE.search(part))
    return False


_STRUCK_AIR = _rx(r"\b(?:strikes?|struck|bomb\w*|raids?|rockets?|evacuat\w*|leave|flee)\b")

# ── 2. War ──────────────────────────────────────────────────────────────
_FULL = r"(?:all[- ]out|full[- ]scale|full[- ]blown|full|open|total|outright|wide(?:r|-scale)?|large-scale)"
_SIDES = r"(?:" + _HEZ + r"|leban(?:on|ese))"
_DECLARES = _rx(r"\bdeclar(?:e|es|ed|ing)\b[^.]{0,30}\bwar\b|\bwar\s+(?:is\s+|has\s+been\s+)?declared\b|\bdeclaration\s+of\s+war\s+(?:on|against)\b")
_WAR_ON = r"(?:erupt\w*|breaks?\s+out|broke\s+out|beg[iau]ns?|starts?|started|under ?way|rag(?:es|ing)|resum\w*|returns?|returned|engulfs?|engulfed|explod\w*|restart\w*|back)"
_FULL_WAR = _rx(
    r"\b" + _FULL + r"\s+(?:\w+\s+)?war\b[^.]{0,20}\b" + _WAR_ON + r"\b|\b" + _WAR_ON + r"\b[^.]{0,20}\b" + _FULL + r"\s+war\b"
    r"|\bwar\s+(?:\w+\s+)?(?:erupts?|erupted|breaks?\s+out|broke\s+out|resumes|resumed|returns|has (?:begun|started)|is back)\b"
    r"|\blaunch(?:es|ed)\s+(?:an?\s+)?(?:\w+\s+)?war\s+(?:on|against)\s+" + _SIDES + r"\b"
    r"|\b(?:in|at|into|enter(?:s|ed)?|is|wag\w*|fight\w*|locked in)\s+(?:an?\s+)?(?:\w+\s+)?" + _FULL + r"\s+war\b|\b(?:are|now|back|go(?:es)?|went|is)\s+(?:now\s+)?(?:at|to)\s+war\b")
_WAR_NOT = _rx(r"\bwar\s+(?:crimes?|of (?:words|attrition|nerves)|on (?:drugs|corruption|terror|poverty|inflation)|room|cabinet|chest)\b|\bcivil war\b|\bact of war\b|\bamounts?\s+to\b|\b(?:iran|gaza|ukraine|us-iran)(?:['’]s)?\s+war\b|\bwar\s+(?:with|on|against|in)\s+(?:iran|gaza|ukraine|syria|hamas)\b|\bjoin\w*\b|\bpost-?war\b|\bwar-torn\b")
_AR_WAR = _rx(
    r"(?<!\S)(?:تعلن|يعلن|أعلنت|أعلن|إعلان|أعلنا)\s+(?:\S+\s+){0,4}?(?:ال)?حرب(?:\s+(?:ال)?(?:شاملة|مفتوحة))?\s+(?:على|ضد)\s+(?:لبنان|" + _AR_HEZ + r"|إسرائيل)"
    r"|(?:اندلاع|اندلعت|تندلع|بدأت|بدء|عودة|تجدد|عادت|انطلاق)\s+(?:ال)?حرب(?:\s+\S+){0,2}?\s+(?:بين\s+إسرائيل\s+و\s*(?:" + _AR_HEZ + r"|لبنان)|بين\s+(?:" + _AR_HEZ + r"|لبنان)\s+و\s*إسرائيل|(?:على|في|إلى)\s+لبنان)"
    r"|(?<!\S)(?:في|تدخل|يدخل|دخل|دخلا|تدخلان|يدخلان)\s+(?:ال)?حرب(?:ا)?\s+(?:ال)?(?:مفتوحة|شاملة)")


def _war(part, head):
    if _WAR_NOT.search(part) or not (re.search(_ISR, head, re.I) and re.search(r"\b" + _SIDES, head, re.I)
                                     or re.search(_AR_ISR.translate(_SAME), head) and re.search(_AR_HEZ + r"|لبنان", head)):
        return False
    return bool(_DECLARES.search(part) or _FULL_WAR.search(part) or _AR_WAR.search(part))


# ── 3. Strikes that kill 100 or more people in one day ──────────────────
_WORDS = {'a hundred': 100, 'one hundred': 100, 'hundred': 100, 'hundreds': 200, 'two hundred': 200, 'three hundred': 300, 'four hundred': 400, 'five hundred': 500, 'مئات': 200, 'المئات': 200, 'مئة': 100, 'مئتي': 200, 'مئتين': 200}
_NUM = r"(?P<n>\d{1,3}(?:,\d{3})+|\d+|hundreds|(?:a|one|two|three|four|five)\s+hundred)"
_ABOUT = r"(?P<q>(?:at least|more than|over|some|around|about|nearly|almost|up to|close to|as many as|another)\s+)?"
_FOLK = r"(?:\s+(?!wound|injur|hurt|strike|target|site|rocket|missile|and\b)[\w'’-]+){0,3}?"
_TOLLS = [_rx(p) for p in (
    r"\b(?:kill(?:s|ed|ing)?|leav(?:es|ing)|left|claims?|claimed|massacre\w*|slay\w*)\s+" + _ABOUT + _NUM + r"(?!\s*(?:%|wound|injur|hurt|strike|target|site|cattle|sheep|days?|hours?))",
    r"\b" + _ABOUT + _NUM + _FOLK + r"\s+(?:(?:are|were|have been|reported|confirmed|now)\s+)*(?:killed|dead|die|died|dies|slain|deaths)\b",
    r"\b(?:death\s+toll|toll|number of (?:dead|deaths|killed))\b[^.\d]{0,95}?\b(?:to|hits?|reach\w*|tops?|pass\w*|exceed\w*|surpass\w*|at|of|stands at|is|now)\s+" + _ABOUT + _NUM)]
_AR_TOLLS = [_rx(p) for p in (
    r"(?:مقتل|استشهاد|قتل|تقتل|يقتل|قتلت|سقوط|ارتقاء)\s+(?P<q>(?:أكثر\s+من|ما\s+لا\s+يقل\s+عن|ما\s+يزيد\s+(?:على|عن)|نحو|حوالي|حوالى|قرابة|نحو)\s+)?(?P<n>\d[\d,.]*|المئات|مئات|مئة|مئتي|مئتين)(?!\s*(?:جريح|مصاب))",
    r"(?P<q>(?:أكثر\s+من|ما\s+لا\s+يقل\s+عن|نحو|حوالي|قرابة)\s+)?(?P<n>\d[\d,.]*|المئات|مئات|مئة|مئتي|مئتين)\s+(?:من\s+)?(?:ال)?(?:قتيل|قتلى|شهيد|شهداء|ضحية|ضحايا)\S*",
    r"(?:حصيلة|عدد)\s+(?:ال)?(?:قتلى|شهداء|ضحايا|الغارات|العدوان)?[^.\d]{0,50}?(?P<q>)(?P<n>\d[\d,.]*)\s+(?:قتيل|شهيد|شهداء|قتلى)")]
_STRUCK = _rx(r"\b(?:strikes?|struck|raids?|bomb\w*|attacks?|airstrikes?|shelling|warplanes|jets|missiles?|israel\w*|idf|massacre\w*)\b|غار|قصف|عدوان|إسرائيل|الاحتلال|مجزرة|مجازر")
_IN_LEB = _rx(r"\b(?:leban(?:on|ese)|beirut|bekaa|baalbek|tyre|nabatieh|sidon|dahiyeh|dahiya|hermel|khiam|bint jbeil)\b|لبنان|بيروت|البقاع|بعلبك|الضاحية|النبطية|صيدا|صور(?!ة)|الهرمل")
_NOT_LEB = _rx(r"\b(?:gaza|rafah|khan younis|jabalia|west bank|jenin|yemen\w*|sanaa|hodeidah|iraq\w*|baghdad|syria\w*|damascus|tehran|isfahan|in iran|sudan|ukraine)\b|غزة|رفح|خان\s+يونس|اليمن|صنعاء|العراق|بغداد|سوريا|دمشق|طهران|السودان")
_ADDS_UP = _rx(r"\b(?:since|so far|to date|total|overall|cumulative|as of|(?:this|last|past|the)\s+(?:past\s+)?(?:year|month|week|conflict|war)\b|(?:past|last|over|in)\s+(?:the\s+)?(?:past\s+|last\s+)?(?:\w+\s+)?(?:\d+|two|three|four|five|six|seven|ten|several|few)\s+(?:days|weeks|months|hours)|"
               r"in\s+(?:a|one|under a|less than a)\s+(?:week|month|year)|months? of|weeks? of|days of|war(?:['’]s)?\s+(?:death\s+)?toll|during the war|war dead|monthly|weekly|annual)\b"
               r"|منذ|حتى\s+الآن|إجمالي|الإجمالية|خلال\s+(?:أسبوع|شهر|عام|الحرب|أيام)|في\s+(?:أسبوع|شهر)|أشهر|أسابيع")
_ONE_DAY = _rx(r"\b(?:in (?:a|one|a single|just one) (?:day|night|hour)|single day|deadliest day|(?:24|12) hours|a day|today|overnight|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b|في\s+يوم(?:\s+واحد)?|خلال\s+(?:يوم|24\s+ساعة|ساعات)|اليوم")
_IN_24 = _rx(r"\b(?:past|last|in|over)\s+(?:the\s+)?(?:past\s+|last\s+)?(?:24|twenty-four|12)\s+hours\b")


def _toll(text):
    """The number of people that the headline says were killed, or 0."""
    text = text.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩٬', '0123456789,'))
    best = 0
    for rx in _TOLLS + _AR_TOLLS:
        for m in rx.finditer(text):
            raw = re.sub(r'\s+', ' ', m['n'].lower())
            n = _WORDS.get(raw) or int(re.sub(r'\D', '', raw) or 0)
            if re.match(r'(?:nearly|almost|up to|close to|قرابة)', (m['q'] or '').strip(), re.I):
                n = int(n * .95)       # "nearly 100" is not 100
            best = max(best, n)
    return best


def _mass_strikes(head, summary=''):
    n = _toll(head)
    text = _IN_24.sub(' in one day ', head)
    if n < 100 or not (_STRUCK.search(head) or _STRUCK.search(summary[:300])) or not _IN_LEB.search(head) or _NOT_LEB.search(head) or _ADDS_UP.search(text):
        return False
    return n <= 1500 or bool(_ONE_DAY.search(text))    # a bigger number is the toll of the war


# ── 4. Iranian forces ───────────────────────────────────────────────────
_IR_FORCE = (r"\b(?:iran(?:ian|['’]s)?\s+(?:[\w'’-]+\s+){0,2}?(?:guards?|irgc|quds\s+force|forces?|troops|soldiers|army|military|fighters|commandos|units?|brigades?|battalions?|paratroopers|convoys?)"
             r"|irgc|(?:the\s+)?revolutionary\s+guards?(?:\s+corps)?|quds\s+force)\b")
_FROM_LEB = r"\bfrom\s+(?:[\w'’-]+\s+){0,3}?(?:leban(?:on|ese)|bekaa|beirut|hermel|baalbek|tyre)\b"
_LAUNCHES = _rx(r"\b(?:fir(?:e|es|ed|ing)|launch\w*|shoots?|shot|barrage|salvo)\b")
_ARRIVES = _rx(r"\b(?:arriv\w*|lands?|landed|landing|deploy\w*|enter\w*|reach\w*|pour\w*|join\w*|fight\w*|cross\w*|flown|fl(?:y|ies|ew)|mov(?:e|es|ed|ing)|sen(?:ds?|t)|dispatch\w*|take\s+up|reinforc\w*|on\s+the\s+ground)\b")
_LEB_ANY = _rx(r"\b(?:leban(?:on|ese)|bekaa|beirut|hermel|baalbek)\b")
_IRANIAN_ARMS = _rx(r"\biranian\s+(?:ballistic\s+|cruise\s+)?(?:missiles?|rockets?|drones?)\s+(?:[\w'’-]+\s+){0,2}?(?:fired|launched|shot)\b|^iran\s+(?:[\w'’-]+\s+){0,2}?(?:fires?|fired|launch\w*)\b")
_IRAN_NOT = _rx(r"\b(?:advis[eo]rs?|commanders?|general|chief|officers?|delegation|minister|envoy|officials?\s+(?:arrive|visit|land)|diplomats?|ambassador|embassy|aid|rescue|medics?|doctors|engineers|plane|aircraft|airliner|flights?|cargo|ship|weapons|funds|money|cash|killed|kills?|dead|died|assassinat\w*|"
                r"(?:iran(?:ian)?|tehran|irgc)[- ](?:backed|aligned|linked|allied|made|supplied|supported|trained|funded|designed|built)|backed by|pro-iran\w*|prox(?:y|ies)|strikes? on|struck|targets?|houthis?|yemen|(?<!not )" + _HEZ + r"\s+(?:fires?|fired|launch\w*|uses?|rockets?|drones?))\b")
_AR_IR = r"(?:الحرس\s+الثوري(?:\s+الإيراني)?|(?:ال)?قوات\s+(?:\S+\s+)?(?:ال)?إيرانية|(?:ال)?جنود\s+(?:ال)?إيراني\S*|(?:ال)?مقاتلي\S*\s+(?:ال)?إيراني\S*|(?:فيلق|قوة)\s+القدس|(?:ال)?وحدات\s+(?:\S+\s+)?(?:ال)?إيرانية|كتائب\s+إيرانية|ألوية\s+إيرانية)"
_AR_LAUNCHES = _rx(r"(?<!\S)(?:يطلق|أطلق|تطلق|أطلقت|يطلقون|أطلقوا|إطلاق|يقصف|قصف|تقصف)(?!\S)")
_AR_FROM_LEB = _rx(r"(?<!\S)من\s+(?:داخل\s+)?(?:جنوب\s+)?(?:لبنان|الأراضي\s+اللبنانية|البقاع|جنوب)")
_AR_ARRIVES = _rx(r"(?<!\S)(?:وصول|وصلت|وصل|تصل|يصل|يصلون|دخول|دخلت|تدخل|انتشار|تنتشر|نشر|تنشر|نشرت|ترسل|أرسلت|إرسال|تقاتل|يقاتل|يقاتلون|انضمام)(?!\S)")
_AR_IRAN_NOT = _rx(r"مستشار|قائد|قيادي|ضابط|ضباط|وفد|وزير|سفير|مساعدات|مقتل|اغتيال|استهداف|المدعوم|الموالي|" + _AR_HEZ + r"\s+(?:يطلق|أطلق)|أسلحة")


def _iran(part):
    if re.search('[\u0600-\u06ff]', part):
        force = re.search(_AR_IR.translate(_SAME), part)
        return bool(not _AR_IRAN_NOT.search(part) and (
            (force or re.search(r"(?<!\S)إيران(?!\S)|صواريخ\s+إيرانية".translate(_SAME), part)) and _AR_LAUNCHES.search(part) and _AR_FROM_LEB.search(part)
            or force and _AR_ARRIVES.search(part) and re.search(r"لبنان|البقاع|بيروت", part)
            or re.search(r"(?<!\S)إيران\s+(?:ترسل|أرسلت|تنشر|نشرت)\s+(?:\S+\s+){0,2}?(?:قوات|جنود\S*|مقاتلين|وحدات|كتائب|ألوية)".translate(_SAME), part) and "لبنان" in part))
    if _IRAN_NOT.search(part):
        return False
    force = re.search(_IR_FORCE, part, re.I)
    if (force or _IRANIAN_ARMS.search(part)) and _LAUNCHES.search(part) and re.search(_FROM_LEB, part, re.I):
        return True
    sends = re.search(r"\biran\b[^.]{0,20}\b(?:sends?|sent|deploys?|deployed|moves?|flies|flew|pours?|dispatch\w*)\b[^.]{0,30}\b(?:troops|forces|soldiers|fighters|guards|irgc|brigades?|battalions?|units?|commandos)\b", part, re.I)
    return bool((force and _ARRIVES.search(part) or sends) and _LEB_ANY.search(part) and not re.search(_FROM_LEB, part, re.I))


# ── 5. Beirut ───────────────────────────────────────────────────────────
_SEIZE = _rx(r"\b(?:seiz(?:e|es|ed|ing)|captur\w*|overr[ua]n\w*|storm(?:s|ed|ing)?|occup(?:y|ies|ied)|(?:tak(?:e|es|ing)|took|gain\w*|assum\w*|impos\w*|under|in)\s+(?:full\s+)?(?:the\s+)?(?:control|over)|falls?\s+to|takeover)\b")
_STATE_SITE = (r"(?:(?:government|state)\s+(?:headquarters|hq|palace|buildings?|seat|house|offices?|tv|television|broadcaster|radio)|(?:grand\s+)?serail|parliament|presidential\s+palace|baabda\s+palace|"
               r"(?:defen[cs]e|interior|foreign|finance|justice|energy|telecom\w*|health)\s+ministry|ministries|ministry\s+of\s+(?:defen[cs]e|interior|the\s+interior|foreign\s+affairs|finance|justice)|(?:prime\s+minister|premier|president)(?:['’]s)?\s+(?:office|house|residence|palace)|army\s+(?:headquarters|command)|central\s+bank|"
               r"beirut\s+port|port\s+of\s+beirut)")
_QUARTERS = (r"(?:hamra|verdun|tayy?ouneh|ain\s+(?:el|al)[- ]remm?aneh|achrafieh|ashrafieh|mazraa|tariq\s+(?:el|al)[- ]jdideh|tarik\s+jdideh|chiyah|basta|ras\s+(?:beirut|al[- ]nabaa)|gemmayzeh|mar\s+mikhael|badaro|corniche|martyrs['’]?\s+square|downtown|"
             r"(?:the\s+)?lebanese\s+capital|(?:the\s+)?capital(?:['’]s)?\s+(?:streets|districts))")
_BEIRUT_ANY = _rx(r"\bbeirut\b|\b" + _QUARTERS + r"\b")
_SITE_RX = _rx(r"\b" + _STATE_SITE + r"\b")
_ARMED = _rx(r"\b(?:gunmen|fighters|militants|militiamen|militias?|armed|masked)\b")
_HEZ_RX = _rx(r"\b" + _HEZ + r"|\bamal\b")
_STREET_WAR = _rx(
    r"\b(?:street\s+(?:battles?|fighting|clashes)|gun\s?(?:battles?|fights?)|armed\s+clashes|(?:heavy|fierce|deadly|intense)\s+(?:fighting|clashes|gun\s?battles?)|firefights?|shootouts?|urban\s+(?:warfare|combat)|sectarian\s+(?:clashes|fighting|battles)|factional\s+(?:clashes|fighting)|militia\s+(?:clashes|battles?))\b"
    r"|\b(?:gunmen|militias?|militiamen|armed\s+groups|factions)\s+(?:clash|battle|fight|trade\s+fire|exchange\s+(?:gun)?fire)\w*\b"
    r"|\b(?:killed|dead|die)\b[^.]{0,30}\b(?:clashes|fighting|gunfire|shootout)\b|\b(?:clashes|fighting)\s+(?:rocks?|shakes?|grips?)\b")
_BEIRUT_NOT = _rx(r"\b(?:supporters?|protest\w*|demonstrat\w*|crowds?|sit-?ins?|rall(?:y|ies)|marche?[ds]?|parades?|show of force|funerals?|mourners|riot\w*|stones|tear gas|famil(?:y|ies)|clans?|feuds?|(?:parking|land|money|personal)\s+disputes?|drugs?|dealers?|neighbou?rs|gangs?|"
                  r"weddings?|celebrat\w*|fans|football|prison\w*|camps?|shatila|sabra|bourj|burj|palestinian|robber\w*|robbed|thie(?:f|ves)|elections?|polls?|vote|contract)\b")
_AR_BEIRUT = _rx(r"بيروت|الحمرا|فردان|الطيونة|عين\s+الرمانة|الأشرفية|المزرعة|الطريق\s+الجديدة|الشياح|العاصمة\s+اللبنانية|وسط\s+العاصمة")
_AR_SITE = _rx(r"السراي\S*|القصر\s+الجمهوري|قصر\s+بعبدا|مجلس\s+النواب|البرلمان|وزارة|وزارات|مقر\s+(?:الحكومة|رئاسة\S*|التلفزيون)|مبنى\s+\S+|مبان\S*\s+حكومية|مقار\s+(?:حكومية|رسمية)|مصرف\s+لبنان|تلفزيون\s+لبنان|مرفأ\s+بيروت")
_AR_SEIZE = _rx(r"(?<!\S)(?:يسيطر\S*|سيطر\S*|تسيطر|سيطرة|يقتحم\S*|اقتحم\S*|اقتحام|يحتل\S*|احتل\S*|يستول\S*|استول\S*|استيلاء)(?!\S)")
_AR_ARMED = _rx(r"مسلح\S*|مقاتل\S*|عناصر|ميليشيا\S*|" + _AR_HEZ)
_AR_STREET = _rx(r"اشتباكات\s+(?:\S+\s+)?(?:مسلحة|عنيفة|طائفية|بالأسلحة\S*)|حرب\s+شوارع|(?:قتال|معارك)\s+(?:\S+\s+)?(?:في\s+)?شوارع|معارك\s+(?:شوارع|عنيفة|ضارية)|معارك\s+(?:في|داخل)\s+بيروت|تبادل\s+(?:كثيف\s+)?(?:ل)?إطلاق\s+(?:ال)?نار")
_AR_BEIRUT_NOT = _rx(r"أنصار|مناصر|محتج|متظاهر|اعتصام|تشييع|عائل|عشائر|عشيرة|خلاف|إشكال|مخيم|شاتيلا|صبرا|برج\s+البراجنة|مخدرات|فلسطيني|سجن|تجار|الانتخاب|سياسي")


def _beirut(part, head):
    if _BEIRUT_NOT.search(head) or _AR_BEIRUT_NOT.search(head) or re.search(_ISR, part, re.I) or re.search(_AR_ISR.translate(_SAME), part):
        return False
    site = _SITE_RX.search(part) or (_SITE_RX.search(head) and re.search(r"\bbuilding\b", part, re.I))
    area = _BEIRUT_ANY.search(part)
    seize = _SEIZE.search(part)
    if seize and (site or area):       # the armed group acts: it stands before the verb, or after "by"
        before, after = part[:seize.start()], part[seize.start():]
        if (_HEZ_RX.search(before) or _ARMED.search(before)) and not _OTHER_ARMY.search(before) and not re.search(r"\b(?:police|army)\b", before, re.I) \
                or re.search(r"\b(?:by|to|of|under)\s+(?:[\w'’-]+\s+){0,2}?(?:" + _HEZ + r"|gunmen|militiamen)", after, re.I):
            return True
    if _STREET_WAR.search(part) and (area or _BEIRUT_ANY.search(head)):
        return True
    return bool(_AR_SEIZE.search(part) and _AR_ARMED.search(part) and (_AR_SITE.search(part) or _AR_BEIRUT.search(part)) and not (re.search(r"(?<!\S)الجيش|القوى\s+الأمنية".translate(_SAME), part) and 'مسلح' not in part)
                or _AR_STREET.search(part) and _AR_BEIRUT.search(part) and 'الضاحية' not in part)


# ── 6. The Syrian army ──────────────────────────────────────────────────
_SYR = r"\b(?:syria(?:n|['’]s)?\s+(?:[\w'’-]+\s+){0,2}?(?:army|forces?|troops|soldiers|military|tanks|fighters|units?|columns?|armou?r|gunmen|invasion|incursion)|syria|damascus|hts(?:\s+(?:fighters|forces))?)\b"
_CROSSES = _rx(r"\b(?:cross\w*|enter\w*|push\w*|advanc\w*|storm\w*|roll\w*|mov(?:e|es|ed)|pour\w*|thrust\w*|penetrat\w*|incursion|overr[ua]n\w*|seiz\w*|captur\w*|occup\w*|sen(?:ds?|t)|inside|deep\s+in)\b")
_LEB_SOIL = _rx(r"\b(?:into|inside|in|over|across|on|of|cross\w*|enter\w*|captur\w*|seiz\w*|storm\w*|attack\w*|invad\w*|against)\s+(?:the\s+)?(?:[\w'’-]+\s+){0,3}?(?:leban(?:on|ese)|bekaa|hermel|arsal|baalbek|akkar|border)\b")
_SYRIA_INVADES = _rx(_SYR + r"[^.]{0,30}\binvad\w*|\bsyrian\s+(?:\w+\s+)?invasion\b|" + _SYR + r"\s+(?:launch\w*|beg[iau]n\w*|mount\w*)\b[^.]{0,30}\b(?:offensive|invasion|ground\s+(?:operation|attack))")
_SYRIAN_INCURSION = _rx(r"\bsyrian\s+(?:\w+\s+)?(?:incursion|invasion)\b")
_FIGHTS = _rx(r"\b(?:invad\w*|offensive|fight\w*|fought|clash\w*|battl\w*|attack\w*|assault\w*|seiz\w*|captur\w*|combat|gun\s?fire|exchang\w* (?:of\s+)?fire|trad\w* fire|shell\w*|kill\w*|storm\w*)\b|اشتباك|يشتبك|تشتبك|اشتبك|معارك|معركة|قتال|يقاتل|تقاتل|هجوم|يهاجم|تهاجم|اجتياح|يجتاح|اجتاح|تجتاح|قتلى|مقتل|يسيطر|سيطر")
_SYRIA_NOT = _rx(r"\b(?:syrian\s+(?:side|territory|soil|refugees?|workers?|migrants?|border|village|town)|(?:inside|in|within|into|from)\s+syria|refugees?|smuggl\w*|delegation|minister|along\s+the\s+(?:\w+\s+)?border|gas|trucks?|goods|buses|by\s+mistake|mistakenly|briefly|israel\w*|idf)\b"
                 r"|الجانب\s+السوري|الأراضي\s+السورية|داخل\s+سوريا|(?:ريف|غربي|غرب)\s+حمص|القصير|نازح|لاجئ|تهريب|مهرب|وفد|وزير|على\s+طول\s+الحدود|شاحنات|بالخطأ")
_AR_SYR = r"(?:الجيش\s+السوري|(?:ال)?قوات\s+(?:\S+\s+)?(?:ال)?سورية|(?:ال)?دبابات\s+(?:ال)?سورية|(?:ال)?جنود\s+(?:ال)?سوري\S*|هيئة\s+تحرير\s+الشام)"
_AR_CROSSES = _rx(r"(?<!\S)(?:و)?(?:يجتاح|تجتاح|اجتاح|اجتاحت|اجتياح|يتوغل|تتوغل|توغل|توغلت|يدخل|تدخل|دخل|دخلت|دخول|يعبر|تعبر|عبر|عبرت|يقتحم|تقتحم|اقتحم|اقتحمت|تتقدم|يتقدم)(?!\S)")
_AR_LEB_SOIL = _rx(r"لبنان|الأراضي\s+اللبنانية|البقاع|عرسال|الهرمل|عكار|بعلبك|بلدة\s+لبنانية|الحدود\s+اللبنانية")


def _syria(part, head, summary):
    if _SYRIA_NOT.search(part):
        return False
    if re.search(_AR_SYR.translate(_SAME), part):
        crosses = _AR_CROSSES.search(part) and _AR_LEB_SOIL.search(part)
    else:
        if not re.search(_SYR, part, re.I):
            return False
        crosses = (_SYRIA_INVADES.search(part) or _CROSSES.search(part)) and _LEB_SOIL.search(part) and _LEB_ANY_RX.search(head) or _SYRIAN_INCURSION.search(part) and _LEB_ANY_RX.search(head)
    return bool(crosses and (_FIGHTS.search(part) or _FIGHTS.search(head) or _FIGHTS.search(summary[:300])))


_LEB_ANY_RX = _rx(r"\b(?:leban(?:on|ese)|bekaa|hermel|arsal|baalbek|akkar)\b")

# ── The end of each event ───────────────────────────────────────────────
_OVER = (
    (CEASEFIRE, _rx(r"\b(?:ceasefire|cease-fire|truce)\b[^.]{0,60}\b(?:takes? effect|took effect|begins|began|starts|comes? into (?:force|effect)|went into effect|goes into effect|enters into force|holds|agreed|reached|announced)\b"
                    r"|\b(?:agree(?:s|d)? (?:to|on)|announce\w*|accept\w*)\s+(?:an?\s+)?(?:\w+\s+)?(?:ceasefire|cease-fire|truce)\b|(?:بدء|دخول|سريان|إعلان)\s+(?:\S+\s+)?(?:وقف\s+إطلاق\s+النار|الهدنة)")),
    (ISRAEL_LEAVES, _rx(_ISR + r"[^.]{0,40}\b(?:withdraws?|withdrew|completes? (?:its )?withdrawal|pulls? (?:out|back)|leaves?(?!\s+(?:at least|more than|over|dozens|hundreds|scores|\d)))\b[^.]{0,40}\b" + _PLACE + r"|انسحاب\s+(?:\S+\s+){0,2}?(?:إسرائيل\S*|الاحتلال)[^.]{0,30}لبنان")),
    (IRAN_LEAVES, _rx(_IR_FORCE + r"[^.]{0,30}\b(?:withdraw\w*|leaves?|left|pulls? out)\b[^.]{0,20}\b" + _LEB)),
    (SYRIA_LEAVES, _rx(_SYR + r"[^.]{0,30}\b(?:withdraw\w*|withdrew|leaves?|left|pulls? (?:out|back))\b[^.]{0,30}\b" + _LEB + r"|انسحاب\s+(?:\S+\s+)?" + _AR_SYR)),
    (BEIRUT_CALM, _rx(r"\b(?:calm|quiet)\s+(?:returns|returned|restored)\b[^.]{0,20}\bbeirut\b|\barmy\b[^.]{0,30}\b(?:retakes?|regains?|restores?|clears?)\b[^.]{0,40}\bbeirut\b|\b(?:fighting|clashes)\b[^.]{0,30}\bbeirut\b[^.]{0,20}\b(?:ends?|ended|stops?|subsid\w+)\b|عودة\s+الهدوء\s+إلى\s+بيروت")),
)
_OVER_NOT = _rx(r"\b(?:violat\w*|breach\w*|collaps\w*|broke\w*|shaky|talks|proposal|will|could|would|may|might|if|not|no|never|demands?|urges?|calls?|until|before|after|partial\w*|refus\w*|reject\w*|gaza|hamas|kurd\w*|sdf|yemen|houthi\w*|ukraine|to withdraw|wants?|must|should)\b|\?|؟|خرق|انتهاك|غزة")
_OWN_LINKS = {INVASION: 2, WAR: 2, STRIKES: 2}     # the others need one
# The box on the page that each event belongs to. Fighting in Beirut has no box there.
BOXES = {INVASION: 'ground_ops', SYRIA: 'crossborder', STRIKES: 'rockets', WAR: 'crossborder', IRAN: 'crossborder'}
_ENDS = {INVASION: (CEASEFIRE, ISRAEL_LEAVES), WAR: (CEASEFIRE,), STRIKES: (), IRAN: (IRAN_LEAVES,), BEIRUT: (BEIRUT_CALM, _L5.ARMED_OVER), SYRIA: (SYRIA_LEAVES,)}


# "The deadliest day since 2006" and "for the first time since the ceasefire" are today's news.
_RECORD = _rx(r"\b((?:deadliest|bloodiest|worst|heaviest|highest|biggest|largest|deepest|most\s+\w+)(?:\s+[\w-]+){0,5}?|first(?:\s+\w+){0,2})\s+(?:since|in|of)\s+(?:the\s+)?(?:[\w'’-]+\s*){1,6}(?=$|[,;:.–—|]|\bas\b)"
              r"|(للمرة\s+الأولى|(?:ال)?أعنف\S*|(?:ال)?أكثر\s+دموية|(?:ال)?أكبر\S*|(?:ال)?أوسع)([^،.]{0,30}?)\s+منذ(?:\s+[^\s،.]+){1,5}")
_THE_DAY = _rx(r"\b(?:deadliest|bloodiest|worst|highest)\s+(?:[\w-]+\s+){0,2}?(?:day|toll)\b")
# "Hezbollah seizes on Beirut airport crisis" takes no ground.
_FIGURE = _rx(r"\bseiz(?:e|es|ed|ing)\s+(?:up)?on\b"
              r"|\b(?:seiz(?:e|es|ed|ing)|captur(?:e|es|ed|ing)|grabs?|took|takes?|taking)\s+(?:(?:the|an?|its|his|her|their|this)\s+)?(?:[\w-]+\s+)?(?:moments?|chance|opportunit(?:y|ies)|initiative|narrative|spotlight|momentum|headlines|attention|imagination|mood|mantle|day\b(?!\s+after)|advantage|credit|blame|aim|stock|stage|podium|floor|lead|issue|agenda)\b"
              r"|\bstorm(?:s|ed|ing)?\s+(?:out|off|ahead|back)\b|\btak(?:e|es|ing)\s+over\s+(?:as|from)\b")
_VOTES = _rx(r"\b(?:votes?|voted|agrees?|decides?)\s+to\s+declare\b")
_NOT_THEM = _rx(r",?\s*\bnot\s+" + _HEZ + r"\s*,?")


def _clauses(head):
    out = []
    for part in _CLAUSE.split(head):
        part = (part or '').strip()
        for _ in range(2):
            part = _LEAD.sub('', part).strip()
        if part:
            out.append(part)
    return out


def _event(part, head, summary):
    """The event that one clause reports as news, or None."""
    if _syria(part, head, summary):
        return SYRIA
    if _iran(part):
        return IRAN
    if _beirut(part, head):
        return BEIRUT
    if _war(part, head):
        return WAR
    if _invasion(part, head):
        return INVASION
    return None


def read(headline, summary='', year=None, outlet='', when=None):
    """Every fact that one headline gives: a list of (thread, '', {}). A claim by the other
    side has CLAIM after the name of the thread."""
    head = re.sub(r'\s+', ' ', _L5._DIACRITICS.sub('', str(headline or '')).translate(_SAME)).strip()[:400]
    year = int(year or datetime.now(timezone.utc).year)
    if re.search(r'[a-z]', head, re.I):
        head = _OUTLET_TAIL.sub('', head) if len(_OUTLET_TAIL.sub('', head)) > 25 and not re.search(r'[-–—|]\s+[^-–—|]*\b(?:says?|ministry|army|military)\b[^-–—|]*$', head, re.I) else head
    head = re.sub(r"(?<!\w)'|'(?!\w)", ' ', head)
    if not re.search(r"\bsince\s+(?:march|(?:the\s+)?(?:war|conflict)\s+began)\b.{0,12}$", head, re.I) or _THE_DAY.search(head):
        head = _RECORD.sub(lambda m: (m[1] or (m[2] + (m[3] or ''))) + (' in one day' if _THE_DAY.search(m[0]) else ''), head)
    if not head or _OLD.search(head) or any(int(y) != year for y in _YEAR.findall(head)):
        return []
    summary = str(summary or '')
    who, found = _speaker(head), []
    head = _FIGURE.sub('uses', _NOT_THEM.sub(' ', _VOTES.sub('declares', head)))
    for part in _clauses(head):
        event = None if _NOT_NOW.search(part) else _event(part, head, summary)
        if event and event not in found:
            found.append(event)
        for thread, rx in _OVER:
            if rx.search(part) and not _OVER_NOT.search(part) and thread not in found \
                    and (thread != CEASEFIRE or re.search(_SIDES + r"|لبنان|" + _AR_HEZ, head, re.I)):
                found.append(thread)
    if not re.search(r"\b(?:den(?:y|ies|ied)|false|fake|if|could|would|may|might|fears?|warn\w*)\b|\?|؟|تحذير|نفي|ينفي", head, re.I) and _mass_strikes(head, summary):
        found.append(STRIKES)
    return [(t + CLAIM if t in _OWN and who and who not in _OWN[t] else t, '', {}) for t in found]


# ── The red line on Hizballah south of the Litani (it sets no level) ─────
# Until Dec 27 2026 any Israeli headline with the word "Litani" broke this line, and so did
# Israeli ground operations. It needs Hizballah's own men, weapons or sites south of the river.
LITANI = 'line:litani'
_SOUTH_OF = _rx(r"\b(?:south|below)\s+(?:of\s+)?(?:the\s+)?litani\b|\bsouth[- ]litani\b|\blitani\b[^.]{0,20}\b(?:to|and)\s+(?:the\s+)?(?:israeli\s+)?(?:border|blue\s+line)\b"
                r"|(?<!\S)(?:جنوب|جنوبي)\s+(?:نهر\s+)?الليطاني")
_ITS_FORCE = _rx(r"\b(?:fighters?|gunmen|(?<!\d )men|rifles|re-?arm(?:s|ed|ing)?|militants|operatives|members|units?|forces?|radwan|rockets?|launchers?|missiles?|drones?|weapons|arms|tunnels?|sites?|positions?|posts?|outposts?|bases?|depots?|caches?|bunkers?|infrastructure|presence|cells?)\b"
                 r"|مقاتل|مسلح|عناصر|صواريخ|منصات|منصة|أسلحة|سلاح|أنفاق|نفق|مواقع|موقع|مخزن|مخازن|بنى\s+تحتية")
_GONE = _rx(r"\b(?:disarm\w*|clear(?:s|ed|ing|ance)?\s+(?:of|out|the|south)|cleared|free\s+of|empty\s+of|no\s+longer|left(?!\s+by\b)|leaves?|withdr\w*|pull(?:s|ed)?\s+(?:out|back)|hand(?:s|ed)\s+over|monopoly|complet\w*|demilitari\w*|ban(?:s|ned)?|must|phase|none|alone|press(?:es|ed|ing)?|urg(?:es|ed|ing)|calls?\s+(?:for|on)|demand\w*|talks|discuss\w*|debate\w*|issue|file|out\s+of|bur(?:y|ies|ied)|funerals?)\b"
            r"|نزع|خالي\S*|خلو|انسحب|انسحاب|سلم|تسليم|حصر|إنجاز")
# Good news too: Hizballah takes its men or weapons away, or the Lebanese state takes over its
# sites. "Army raids a weapons cache" is not here: weapons found there are news.
_STATE = r"\b(?:army|laf|lebanese\s+(?:troops|soldiers|forces|military|state)|state|government|unifil|peacekeepers|leban(?:on|ese)|beirut)\b"
_TAKES = r"(?:tak(?:es?|ing|en)|took|seiz(?:es?|ed|ing)|gain(?:s|ed)?|assum(?:es?|ed|ing)|regain(?:s|ed)?|extend(?:s|ed)?)\s+(?:\w+\s+){0,2}?(?:over|control)\b"
_CLEARED = _rx(
    r"\b(?:pull\w*|remov\w*|evacuat\w*|relocat\w*|redeploy\w*|mov(?:e[sd]?|ing)|shift\w*|transfer\w*)\s+(?:(?!fir|launch|shoot|after|as\b|amid|hit|over\b|to\b)[\w'’%-]+\s+){0,6}?"
    r"(?:from|out)\s+(?:the\s+)?(?:(?:area|areas|region|zone|villages|positions|sites)\s+)?(?:south|below)\b"
    r"|\bdismantl\w*"
    r"|" + _HEZ + r"\s+(?:\w+\s+){0,3}?(?:evacuat\w*|vacat\w*|abandons?|surrender\w*|relinquish\w*|giv(?:es?|ing)\s+up|turn(?:s|ed)?\s+over|hands?\s+(?:the\s+)?(?:lebanese\s+)?army)\b"
    r"|" + _STATE + r"(?:['’]s)?\s+(?:(?!" + _HEZ + r")[\w'’%-]+\s+){0,4}?(?:" + _TAKES + r"|controls\b|collect(?:s|ed|ing)?\b)"
    r"|\b(?:taken\s+over|collected|under\s+(?:the\s+)?control)\s+(?:by|of)\s+(?:the\s+)?" + _STATE +
    r"|تفكيك|(?<!\S)[يت]?فكك|سحب|إخلاء|(?<!\S)[يت]?خلي(?!\S)"
    r"|(?:الجيش(?!\s+الإسرائيلي)|الدولة|اليونيفيل)\s+(?:\S+\s+){0,3}?(?:يسيطر|تسيطر|سيطر|سيطرت|يتولى|تولى|يبسط|بسط|يجمع|جمع)(?!\S)")


def read_litani(headline, year=None):
    """LITANI, LITANI + CLAIM (only Israel says it) or ''."""
    head = re.sub(r"(?<!\w)'|'(?!\w)", ' ', re.sub(r'\s+', ' ', _L5._DIACRITICS.sub('', str(headline or '')).translate(_SAME))).strip()[:400]
    year = int(year or datetime.now(timezone.utc).year)
    if not _SOUTH_OF.search(head) or not re.search(_HEZ + r"|\bradwan\b|" + _AR_HEZ, head, re.I) or _OLD.search(head) or any(int(y) != year for y in _YEAR.findall(head)):
        return ''
    if not _ITS_FORCE.search(head) or _GONE.search(head) or _CLEARED.search(head) or _NOT_NOW.search(head):
        return ''
    who = _speaker(head)               # a strike on "a Hezbollah site" is Israel's word for its target
    strike = re.search(_ISR + r"[^.]{0,40}\b(?:strikes?|struck|hits?|bombs?|targets?|destroy\w*|raids?|kills?|killed|eliminat\w*)\b", head, re.I) or _STRUCK.search(head) and re.search(_AR_ISR.translate(_SAME), head)
    return LITANI + CLAIM if who == 'israel' or (strike and not who) else LITANI


def litani_state(week_ev):
    """{'act', 'near', 'outlets', 'why', 'reports'}: is Hizballah armed south of the Litani?"""
    told, claims = _L5._reports(week_ev or {}, LITANI), _L5._reports(week_ev or {}, LITANI + CLAIM)
    act = _L5._sets(told)
    why = ('Two or more outlets report armed Hizballah members or weapons south of the Litani' if act
           else 'One outlet reports armed Hizballah members or weapons south of the Litani, not yet confirmed by a second' if len(told) == 1
           else 'Reports of armed Hizballah members or weapons south of the Litani are not confirmed yet' if told
           else 'Israel says that Hizballah has armed members or weapons south of the Litani. No one else confirms it' if claims else '')
    return {'act': act, 'near': not act and bool(told or claims), 'outlets': len(told), 'why': why, 'reports': _L5._rows(_L5._sorted(told or claims))}


_SAY = {   # (short line, sentence, what brings it down)
    INVASION: ('Israeli forces push into new ground in Lebanon', 'Israeli forces are pushing into new ground in Lebanon.', 'that Israeli forces leave or that a ceasefire starts'),
    WAR: ('Full war between Israel and Hizballah', 'Israel and Hizballah are at full war.', 'that a ceasefire starts'),
    STRIKES: ('Strikes killed 100 or more people in one day', 'Strikes killed 100 or more people in Lebanon in one day.', ''),
    IRAN: ('Iranian forces fight in Lebanon', 'Iranian forces fire from Lebanon or came there to fight.', 'that Iranian forces leave Lebanon'),
    BEIRUT: ('Armed groups take or fight over parts of Beirut', 'Armed groups are taking or fighting over parts of Beirut.', 'that Beirut is calm again'),
    SYRIA: ('The Syrian army fights inside Lebanon', 'The Syrian army is fighting inside Lebanon.', 'that the Syrian army leaves Lebanon'),
}


def state(week_ev, l5, now=None):
    """`l5` (from lebanon_l5_rule.state) with these six events added to it, in the same fields,
    so the page and the level gate read one result. `war` lists every event that is on."""
    week_ev, l5 = week_ev or {}, dict(l5)
    on, one, claimed = [], [], []
    for event in EVENTS:
        ends = {}
        for thread in _ENDS[event]:
            for outlet, item in _L5._reports(week_ev, thread).items():
                ends[outlet] = max((item, ends[outlet]), key=_L5._when) if outlet in ends else item
        ends = ends if _L5._sets(ends) else {}
        reports, _ = _L5._after(_L5._reports(week_ev, event), ends)
        claims, _ = _L5._after(_L5._reports(week_ev, event + CLAIM), ends)
        if _L5._sets(reports, _OWN_LINKS.get(event, 1)):
            on.append((event, reports))
        elif reports:
            one.append((event, reports))
        elif claims:
            claimed.append((event, claims))
    l5['war'] = [e[4:] for e, _ in on]
    # Every report that these rules matched this week, to check them against the news.
    l5['war_reports'] = {t[4:]: _L5._rows(_L5._sorted(_L5._reports(week_ev, t)), 40) for e in EVENTS for t in (e, e + CLAIM) if week_ev.get(t)}
    if on:
        event, reports = on[0]
        rows = _L5._sorted(reports)
        short, reason, end = _SAY[event]
        also = [_SAY[e][1] for e, _ in on[1:]] + ([l5['reason']] if l5['on'] else [])
        l5.update(on=True, level=LEVEL, event=event[4:], short=short, reason=' '.join([reason] + also), evidence_grade='corroborated',
                  comes_down='The level comes down ' + ('when two outlets report %s, or seven days after the last report.' % end if end else 'seven days after the last report.'),
                  outlets=list(dict.fromkeys(str(i.get('outlet_name') or o) for o, i in rows)), reports=_L5._rows(rows))
    elif not l5['on'] and not l5['waiting'] and (one or claimed):
        event, reports = sorted(one, key=lambda e: not _L5._confirmed(e[1]))[0] if one else claimed[0]
        l5['waiting'] = _L5._wait_for_own(reports, _SAY[event][1], _OWN_LINKS.get(event, 1)) if one and _L5._confirmed(reports) else _L5._one_says(reports, _SAY[event][1]) if one else 'Only one side says this so far: %s That does not count.' % _SAY[event][1]
        l5['waiting_reports'] = _L5._rows(_L5._sorted(reports))
    return l5
