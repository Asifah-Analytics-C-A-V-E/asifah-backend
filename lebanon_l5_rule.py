"""
lebanon_l5_rule.py -- when an event INSIDE Lebanon sets Lebanon to L5 (Dec 26 2026).

THE RULE (set Dec 26 2026). Lebanon goes to L5 when two outlets report that
  (a) Beirut airport has stopped all flights, or
  (b) armed Hizballah members are fighting the Lebanese army.
Blocked roads, one airline cancelling, and protesters without weapons do not set L5.

BEFORE THIS the tracker had no path from an airport closure to any level: "Beirut
airport suspends all flights" matched nothing, in English or Arabic.

HOW A REPORT COUNTS
  - Only the headline is read, one sentence at a time (English, Arabic, French, Hebrew).
  - Two different outlets, and at least one that is not a Telegram channel. An outlet's
    site, Arabic edition and Telegram channel are one outlet.
  - This week's reports only. The tracker keeps them until they are 7 days old.
  - "The airport road is closed" is about the road. Roads are taken out first.
  - Plans, threats, denials, questions, old stories and partial closures do not count.
  - "Airport closes: 36 flights cancelled" is a closure. Once the airport itself is said to
    be closed, a flight count or an airline's name beside it changes nothing.
  - A closure with set hours ("closed until noon") counts once it is reported as a fact.
    It does not end by the clock: see HOW IT COMES DOWN.
  - An announced closure does not count before it starts. When a report names the day
    ("suspends Sunday morning flights") or the hours ("from 6 AM until noon", written the
    evening before), all closure reports from before that start are held. Reports written once it has started count. "Now" and "today" are never held.
  - "The airport" with no city counts from a Lebanese outlet, or when the summary names Beirut.
  - A closure with another cause (a storm, a cyberattack, a technical fault, maintenance
    work, an Israeli strike) is a different story. It does not set L5, also when it is
    announced ahead, and it is named as what it is.
  - A call for a closure ("Close Beirut airport now, lawmaker says") is not a closure.

THREE CASES, AND THE PAGE SAYS WHICH ONE IT IS
  1. Protesters block the roads and flights run: named, stays at L4.
  2. Flights stop because of that blockade: L5 once they stop and two outlets report it.
  3. Flights stop for maintenance, a fault, weather and so on: named, does not set L5.
  Every text gives the cause when the reports give it, and says so when they do not.

HOW IT COMES DOWN
  Two outlets report that flights resumed (or that the fighting ended). Only reports
  newer than that count from then on. Otherwise the reports age out after 7 days.
  A late report that names the start of the closure that ended ("suspends flights Sunday
  morning") is about that closure. The page then says that flights have resumed.

classify(headline, ...) and state(week_evidence, now) use no network. The clock only words the watch lines.
"""
import re
from datetime import datetime, timedelta, timezone

__version__ = '1.4.0'

LEVEL = 5
AIRPORT, AIRPORT_OPEN, ARMED, ARMED_OVER = 'l5:airport_stopped', 'l5:airport_open', 'l5:armed_vs_army', 'l5:fighting_over'
AIRPORT_PLANNED = 'l5:airport_planned'
AIRPORT_ROAD = 'l5:airport_road'          # roads blocked, flights run: never sets the level
THREADS = (AIRPORT, AIRPORT_OPEN, ARMED, ARMED_OVER)


def _rx(p):
    return re.compile(p, re.I)


# ── Roads are not the airport ───────────────────────────────────────────
_ROAD = _rx(
    r"\b(?:roads?|routes?|highways?|streets?|access(?:es)?|entrances?|approach(?:es)?|way|tunnels?|arteries|artery)"
    r"(?:\s+\w+){0,3}?\s+(?:to|toward|towards|into|leading to|around|near|outside|of|for)\s+(?:the\s+)?(?:[\w'’-]+\s+){0,4}?airport\b"
    r"|\bairport(?:'s|’s)?\s+(?:access\s+)?(?:roads?|highways?|access|entrances?|approach(?:es)?|streets?|tunnels?|routes?|junction|roundabout)\b"
    r"|\b(?:routes?|accès|voies?|axes?|entrées?|autoroute)(?:\s+\S+){0,3}?\s+(?:de |vers |à |menant à )?l['’]a[ée]roport(?:\s+de\s+beyrouth)?"
    r"|(?:طريق|طرق|طرقات|الطريق|الطرق|الطرقات|مداخل|مدخل|محيط|أوتوستراد)(?:\s+\S+){0,3}?\s+(?:ال|لل)?مطار(?:\s+رفيق\s+الحريري)?(?:\s+الدولي)?(?:\s+(?:في\s+)?بيروت)?"
    r"|(?:כביש(?:י|ים)?|דרכ(?:י|ים)|הדרך|הדרכים|הכבישים|דרכי הגישה|דרכי גישה|הגישה|הכניסה)(?:\s+\S+){0,3}?\s+(?:ל|אל\s+)?(?:שדה|נמל)\s+התעופה(?:\s+(?:של\s+|ב)?ביירות)?")

# ── The airport itself ──────────────────────────────────────────────────
_AIRPORT = _rx(
    r"\b(?:beirut|hariri|lebanon|lebanese)(?:'s|’s)?(?:\s+[\w'’-]+){0,3}?\s+airport\b|\bairport\s+(?:in|of)\s+(?:beirut|lebanon)\b"
    r"|a[ée]roport(?:\s+international)?(?:\s+rafic[ -]hariri)?\s+(?:de\s+beyrouth|du\s+liban)|a[ée]roport\s+(?:international\s+)?rafic"
    r"|مطار(?:\s+رفيق\s+الحريري)?(?:\s+الدولي)?(?:\s+(?:في\s+)?بيروت)|مطار\s+رفيق\s+الحريري|مطار\s+لبنان"
    r"|(?:שדה|נמל)\s+התעופה\s+(?:הבינלאומי\s+)?(?:של\s+|ב)ביירות|(?:שדה|נמל)\s+התעופה\s+(?:הבינלאומי\s+)?ביירות")
_OTHER_AIRPORT = _rx(r"\b(?:damascus|aleppo|dammam|riyadh|jeddah|kuwait|baghdad|erbil|basra|najaf|tehran|mashhad|sana'?a|hodeidah|doha|dubai|amman|"
                     r"cairo|ben[ -]gurion|tel aviv|haifa|ramon|eilat|larnaca|paphos|istanbul)\b|دمشق|الدمام|الكويت|بغداد|طهران|صنعاء|בן גוריון|דמשק")
_BOTH_WAYS = _rx(r"\ball flights\b[^.]{0,15}\b(?:to and from|from and to|in and out of|into and out of)\s+(?:beirut|lebanon)\b"
                 r"|(?:جميع|كل|كافة)\s+الرحلات\s+(?:من\s+و\s*إلى|من\s+وإلى|إلى\s+ومن)\s+(?:بيروت|لبنان)|tous les vols (?:de et vers|vers et depuis) (?:beyrouth|le liban)"
                 r"|כל הטיסות\s+(?:אל ומ|מ\S*\s+ואל)\S*\s*(?:ביירות|לבנון)")
_ROUTE = _rx(r"\bflights\s+(?:from\s+(?!beirut|lebanon)[\w ]{2,25}\s+to\s+(?:beirut|lebanon)|between\s+[\w ]{2,25}\s+and\s+[\w ]{2,25}|(?:from\s+(?:the\s+)?(?:beirut|lebanon|rafic hariri)(?:\s+\w+){0,3}?\s+)?to\s+(?!and\b|beirut|lebanon|the\b|a\b)[a-z]{3,}\b)")
_BEIRUT = _rx(r"\b(?:beirut|lebanon|beyrouth|liban)\b|بيروت|لبنان|ביירות|לבנון")

# The airport is closed, or everything stopped.
_CLOSED = _rx(
    r"\bairport\b(?:\s+(?:in beirut|has|have|had|been|is|was|remains?|stays?|now|again|completely|fully|totally|temporarily|today|will remain|forced|to a|officially|\w+ly)){0,4}\s+"
    r"(?:closed|closes|shut(?:s|tered)?(?:\s+down)?|shutdown|out of service|ceases? operations|standstill|grounds all)\b"
    r"|\bairport\b[^.]{0,30}\b(?:suspend(?:s|ed)?|halt(?:s|ed)?|stop(?:s|ped)?|cancel(?:s|led|ed)?|ground(?:s|ed)?|cease[sd]?)\s+"
    r"(?:(?:all|its|air|every|incoming|outgoing|and|the)\s+){0,3}(?:flights?|operations|air traffic|traffic|departures|arrivals)\b"
    r"|\bairport\b[^.]{0,30}\b(?:suspend(?:s|ed)?|halt(?:s|ed)?|stop(?:s|ped)?)\s+(?:(?:sun|mon|tues|wednes|thurs|fri|satur)day\s+)?(?:(?:morning|afternoon|evening|night)\s+)?flights\b"
    r"|\b(?:suspends?|suspended|halts?|halted|stops?|stopped)\s+(?:all\s+)?(?:[\w'’-]+\s+){0,4}airport\s+flights\b"
    r"|\b(?:all (?:air )?(?:flights|traffic|departures|arrivals|operations)|air traffic|flight operations|flights)\b[^.]{0,40}\b(?:suspended|halted|stopped|cancell?ed|grounded)\b"
    r"|\b(?:suspension|halt|cancellation|grounding) of all (?:flights|air traffic|operations)\b"
    r"|\b(?:closure|shutdown|shutting down|closing) of (?:the )?(?:[\w'’-]+\s+){0,4}airport\b"
    r"|\b(?:shut(?:s|ting)?(?:\s+down)?|clos(?:e|es|ed|ing)|forc(?:e|es|ed) (?:the )?(?:closure|shutdown) of)\s+(?:down\s+)?(?:the\s+)?(?:[\w'’-]+\s+){0,4}airport\b"
    # French
    r"|a[ée]roport\b[^.]{0,40}\b(?:ferm[ée]e?|ferme|à l['’]arr[êe]t|suspend (?:tous )?(?:les|ses) vols)(?!\w)|\bfermeture de l['’]a[ée]roport"
    r"|\b(?:tous les vols|trafic aérien)\b[^.]{0,40}\b(?:suspendus?|annulés|interrompus?)|\bsuspension de tous les vols"
    # Arabic
    r"|(?:إغلاق|اغلاق|إقفال|اقفال|أغلق|أقفل|يغلقون|يقفلون|أغلقوا|أقفلوا|إيقاف|توقف|خروج)(?:\s+(?:كامل|تام|كلي))?\s+(?:ال)?مطار"
    r"|(?:ال)?مطار(?:\s+\S+){0,4}?\s+(?:مغلق|مقفل|خارج الخدمة|عن الخدمة)"
    r"|(?:تعليق|توقف|وقف|إيقاف|إلغاء|شلل)\s+(?:(?:جميع|كل|كافة)\s+(?:ال)?(?:رحلات|حركة)|حركة\s+(?:الملاحة|الطيران|الرحلات)|الملاحة|الرحلات\s+(?:كافة|كلها|كليا|بالكامل|جميعها))"
    r"|(?:تعليق|توقف|وقف|إيقاف|يعلق|يوقف|علق|أوقف)\s+(?:ال)?رحلات(?:ه)?(?:\s+الجوية)?(?=\s+(?:في|من|عبر)\s+(?:ال)?مطار|[^.]{0,20}$|\s+(?:صباح|يوم|لمدة|حتى|مؤقتا))"
    # Hebrew
    r"|(?:שדה|נמל)\s+התעופה(?:\s+\S+){0,3}?\s+(?:נסגר|סגור|הושבת|מושבת|שותק)"
    r"|(?:סגירת|השבתת|סגרו את|השביתו את)\s+(?:שדה|נמל)\s+התעופה|כל\s+הטיסות(?:\s+\S+){0,4}?\s+(?:בוטלו|הופסקו|הושעו)|הופסקו\s+כל\s+הטיסות")

# "Lebanon suspends flights at Beirut airport": the state stops them. An airline that does is another story.
_STOPPER = r"(?:lebanon|beirut|lebanese\s+\w+|authorit(?:y|ies)|government|cabinet|ministry|minister|officials|civil\s+aviation(?:\s+(?:authority|directorate))?|airport)(?:['’]s)?"
_STOPS = r"(?:suspend(?:s|ed|ing)?|halt(?:s|ed|ing)?|stop(?:s|ped|ping)?|cancel(?:s|led|ed|ling)?|ground(?:s|ed|ing)?|pauses?|paused)"
_THE_FLIGHTS = r"(?:(?:all|its|the|air|incoming|outgoing|commercial|passenger)\s+){0,3}(?:flights|flight operations|air traffic|departures|arrivals)"
_STATE_STOPS = _rx(
    r"\b" + _STOPPER + r"(?:\s+[\w'’-]+){0,3}?\s+" + _STOPS + r"\s+" + _THE_FLIGHTS + r"(?:\s+(?:\w+day|\w+ing|temporarily))*\s+(?:at|in|from|to and from|in and out of|out of|through)\s+(?:the\s+)?(?:[\w'’-]+\s+){0,4}airport\b(?!\s+to\s+(?!and\b)[a-z])"
    # Without the word airport, only when it names no route: "Lebanon suspends flights to Iran" is one route.
    r"|\b(?:lebanon|beirut|lebanese\s+(?:authorities|government|state))(?:\s+(?:to|will|temporarily|briefly))?\s+" + _STOPS + r"\s+" + _THE_FLIGHTS + r"\b(?!\s+(?:to|from|between|with|by|at|in|over\s+(?:israel|syria|iran)))"
    r"|\b(?:liban|autorités(?:\s+libanaises)?|aviation\s+civile)\s+(?:\w+\s+)?suspend(?:ent|re)?\s+(?:tous\s+)?les\s+vols\s+(?:à|de|depuis)\s+l['’]a[ée]roport"
    r"|(?:لبنان|بيروت|السلطات|الحكومة|الوزارة|وزير\s+الأشغال|المدني)\s+(?:\S+\s+){0,2}?(?:تعليق|يعل[ّ]?ق|تعل[ّ]?ق|عل[ّ]?قت?|يوقف|توقف|وقف|إيقاف)\s+(?:(?:جميع|كل|كافة)\s+)?(?:الرحلات|حركة\s+(?:الطيران|الملاحة))(?!(?:\s+الجوية)?\s+(?:إلى|الى|من|مع|بين|نحو))")
_CIVIL_AVIATION = _rx(r"الطيران\s+المدني")
_GOING_TO = _rx(r"\b" + _STOPPER + r"\s+(?:(?:is|are|set|due|temporarily)\s+)*(?:to|will)\s+(?=(?:temporarily\s+)?(?:be\s+closed|close|shut|suspend|halt|stop)\b)")

_SHUT = _rx(
    r"\bairport\b(?:\s+[\w'’-]+){0,4}?\s+(?:closed|closes|closure|shut(?:s|tered)?|shutdown|out of service)\b"
    r"|\b(?:clos(?:es|ed|ing|ure of)|shut(?:s|ting)?(?:\s+down)?|shutdown of)\s+(?:the\s+)?(?:[\w'’-]+\s+){0,4}airport\b"
    r"|a[ée]roport\b[^.]{0,30}\bferm[ée]|\bfermeture de l['’]a[ée]roport"
    r"|(?:إغلاق|اغلاق|إقفال|اقفال|أغلق|أقفل)(?:\s+(?:كامل|تام|كلي))?\s+(?:ال)?مطار|(?:ال)?مطار(?:\s+\S+){0,4}?\s+(?:مغلق|مقفل|خارج الخدمة)"
    r"|(?:שדה|נמל)\s+התעופה(?:\s+\S+){0,3}?\s+(?:נסגר|סגור|הושבת|מושבת)|(?:סגירת|השבתת)\s+(?:שדה|נמל)\s+התעופה")
_PART_ONLY = _rx(r"\b(?:partial(?:ly)?|partly|briefly|nearly|almost|partiel\w*)\b|جزئي|חלקי")
# A building, a counter or a runway at the airport is not the airport. A closure told as past is over.
_NOT_AIRPORT = _rx(r"\bairport(?:'s|’s)?\s+(?:offices?|lounges?|counters?|shops?|branch|gates?|parking|car park|runways?|terminals?|hotel|duty[ -]free)\b"
                   r"|\b(?:was|were|had been)\s+(?:closed|shut)\b|\bafter\s+(?:an?\s+|the\s+)?(?:[\w-]+\s+){0,2}(?:closure|shutdown)\b")
LOCAL_OUTLET = _rx(r"naharnet|mtv|annahar|an-nahar|lbci|lbc|nna|national news agency|l['’]orient|al[- ]?jadeed|al[- ]?manar|al[- ]?akhbar|al[- ]?markazia|"
                   r"lebanon|libnan|liban|beirut|nidaa|النهار|الجديد|المنار|لبنان|بيروت|الوكالة الوطنية")

_PARTIAL = _rx(
    r"\b(?:partial(?:ly)?|partly|briefly|nearly|almost|some|several|most|many|dozens|scores|certain|a number of|number of flights|quelques|plusieurs|partiel\w*)\b"
    r"|\b\d+\s+(?:flights|vols)\b|جزئي|بعض|عدد من|معظم|\d+\s+رحلة|חלק מ|חלקי|\d+\s+טיסות|עשרות")
# One airline is not the airport.
_AIRLINE = _rx(
    r"\b(?:airlines?|airways|carriers?|air france|lufthansa|swiss|eurowings|transavia|pegasus|flydubai|emirates|etihad|qatar|mea|egyptair|"
    r"aegean|air arabia|air cairo|ajet|mahan|iran air|ryanair|easyjet|wizz|klm|delta|sunexpress|condor|flynas|saudia|royal jordanian|cyprus airways|compagnies?|compagnie)\b"
    r"|طيران|الميدل\s*إيست|لوفتهانزا|الخطوط|شرك(?:ة|ات)|חברת|חברות|לופטהנזה")
_NOT_NOW = _rx(
    r"\b(?:will(?! remain)|would|could|should|must|may|might|can|to (?:close|shut|suspend|halt|stop)|plans?|planned|planning|if|unless|threat\w*|vows?|warns?|warning|"
    r"calls? (?:for|to)|urges?|demands?|risks?|fears?|feared|den(?:y|ies|ied)|not|never|no (?:closure|clash\w*|fighting)|won['’]t|isn['’]t|avoid\w*|avert\w*|prevent\w*|"
    r"tomorrow|scheduled|possible|potential|prepar\w+|rumou?rs?|false|drill|exercise|"
    r"pourrait|menace\w*|va fermer|fermera|dément|demain|pas fermé|risque)\b|\?|؟"
    r"|(?:^|\s)(?:لن|لم|سوف|قد|إذا|لا صحة|نفي|ينفي|تنفي|نفى|نفت|يهدد|تهدد|تهديد\S*|يحذر|تحذير\S*|يدعو|احتمال|غدا|غداً|شائعات|سي\S+)(?=\s|$)"
    r"|(?<!\S)(?:לא|אם|עלול\S*|עשוי\S*|ייסגר|תיסגר|יסגר|איום|מאיי\S*|הכחיש\S*|מחר|שמועות)(?!\S)")
_OLD = _rx(r"\b(?:anniversary|years? ago|years? (?:after|since)|last (?:year|month)|back in|looking back|timeline|history of|funeral|nasrallah|explainer|analysis|opinion)\b"
           r"|ذكرى|تشييع|نصرالله|نصر الله|הלוויי?ת|נסראללה")
_YEAR = _rx(r"\b(?:19|20)\d\d\b")

_OPEN = _rx(
    r"\bairport\b[^.]{0,40}\b(?:reopen(?:s|ed|ing)?|re-open\w*|resum(?:es|ed|ing)?\s+(?:all\s+|its\s+|normal\s+)*(?:flights|operations|work|activity|service)|back (?:to normal|in service|open)|operat\w+ normally|normal operations|(?:remains?|is|stays?) open)\b"
    r"|\bflights?\b[^.]{0,40}\b(?:resum(?:e|es|ed|ing)|restart\w*|back to normal|operating normally|on schedule)\b|\b(?:resumption|resuming) of (?:all )?flights\b|\breopen(?:s|ing|ed)? (?:of )?(?:the )?(?:[\w'’-]+\s+){0,4}airport\b"
    r"|a[ée]roport\b[^.]{0,40}\b(?:rouvre|rouvert|fonctionne normalement)|\breprise des vols|\bvols reprennent"
    r"|(?:استئناف|عودة)\s+(?:جميع\s+|كل\s+)?(?:ال)?(?:رحلات|حركة|ملاحة|الملاحة)|إعادة\s+(?:فتح|تشغيل)\s+(?:ال)?مطار|(?:ال)?مطار(?:\s+\S+){0,4}?\s+(?:يعمل|تعمل|مفتوح)|حركة\s+(?:الملاحة|الطيران|المطار)(?:\s+\S+){0,4}?\s+(?:طبيعي|طبيعية|عادية)"
    r"|(?:שדה|נמל)\s+התעופה(?:\s+\S+){0,3}?\s+(?:נפתח|חזר|פועל כרגיל)|הטיסות\s+(?:חודשו|חזרו)|חידוש\s+הטיסות")

# ── A closure that is announced for a later day ─────────────────────────
_DAYS = (_rx(r"\bmondays?\b|\blundi\b|الاثنين|الإثنين|יום שני"), _rx(r"\btuesdays?\b|\bmardi\b|الثلاثاء|יום שלישי"),
         _rx(r"\bwednesdays?\b|\bmercredi\b|الأربعاء|الاربعاء|יום רביעי"), _rx(r"\bthursdays?\b|\bjeudi\b|الخميس|יום חמישי"),
         _rx(r"\bfridays?\b|\bvendredi\b|الجمعة|יום שישי"), _rx(r"\bsaturdays?\b|\bsamedi\b|السبت|בשבת"),
         _rx(r"\bsundays?\b|\bdimanche\b|الأحد|الاحد|יום ראשון"))
_TOMORROW = _rx(r"\b(?:tomorrow|demain)\b|(?:^|\s)(?:غدا|غداً|غد|غدٍ|الغد|מחר)(?=\s|$|[.,،])")
_SINCE = _rx(r"\b(?:since|after|last|until|till|through)\s+(?:last\s+|at least\s+)?$|(?:منذ|بعد|حتى|لغاية)\s+(?:يوم\s+|صباح\s+)?$|\b(?:depuis|jusqu['’][aà]u?)\s+$|(?:מאז|עד)\s+$")
_TODAY = _rx(r"\b(?:now|today|currently|right now|this (?:morning|afternoon|evening)|tonight|aujourd['’]hui|actuellement)\b|(?:^|\s)(?:الآن|اليوم|حاليا|حالياً|עכשיו|היום|כעת)(?=\s|$|[.,،])")
_DENIED = _rx(r"\b(?:den(?:y|ies|ied)|not|never|no|false|rumou?rs?|won['’]t|if|unless|threat\w*|dément)\b|\?|؟|(?:^|\s)(?:لا|لن|لم|نفي|ينفي|تنفي|نفى|نفت|شائعات|إذا)(?=\s|$)")
_HOUR_WORDS = {'الواحدة': 1, 'الثانية': 2, 'الثالثة': 3, 'الرابعة': 4, 'الخامسة': 5, 'السادسة': 6, 'السابعة': 7,
               'الثامنة': 8, 'التاسعة': 9, 'العاشرة': 10, 'الحادية عشرة': 11, 'الثانية عشرة': 12}
_AR_HOUR = r"(?:%s|\d{1,2})" % '|'.join(sorted(_HOUR_WORDS, key=len, reverse=True))
_FROM_TO = (
    _rx(r"\b(?:from|between)\s+(?P<a>\d{1,2})(?::(?P<m>\d\d))?\s*(?P<x>[ap])?\.?m?\.?(?:\s+local time)?(?:\s*\([^)]{0,20}\))?\s*(?:to|until|till|and|-|–)\s*"
        r"(?P<b>\d{1,2}|noon|midday|midnight)(?::\d\d)?\s*(?P<y>[ap])?\.?m?"),
    _rx(r"من\s+(?:الساعة\s+)?(?P<a>" + _AR_HOUR + r")(?::(?P<m>\d\d))?\s*(?P<x>صباحا|صباحاً|فجرا|فجراً|ظهرا|ظهراً|مساء|مساءً|ليلا)?(?:\s*\([^)]{0,20}\))?\s*"
        r"(?:و\s*)?(?:حتى|إلى|الى|لغاية|ولغاية)\s+(?:الساعة\s+)?(?P<b>" + _AR_HOUR + r"|الظهر|منتصف الليل)(?::\d\d)?\s*(?P<y>صباحا|صباحاً|ظهرا|ظهراً|مساء|مساءً|ليلا)?"))
BEIRUT_WINTER = timedelta(hours=2)      # Beirut is UTC+2; +3 in summer moves a start by one hour


def _hour(word, part, default=''):
    """'6' + 'a' -> 6, 'السادسة' + 'مساء' -> 18, 'noon' -> 12."""
    word, part = str(word or '').strip().lower(), str(part or default).strip().lower()
    if word in ('noon', 'midday', 'الظهر'):
        return 12
    if word in ('midnight', 'منتصف الليل'):
        return 24
    h = _HOUR_WORDS.get(word) or int(word)
    if part[:1] == 'p' or part.startswith(('مساء', 'ليلا')):
        return h if h >= 12 else h + 12
    return 0 if h == 12 and part[:1] == 'a' else h


def _hours_named(text):
    """(start hour, end hour) of "from 6:00 am until 12:00 pm", or None."""
    for rx in _FROM_TO:
        m = rx.search(text)
        if m:
            a, b = _hour(m['a'], m['x']), _hour(m['b'], m['y'])
            if 0 <= a < b <= 24:
                return a, b
    return None


def _planned(text, when, far=3):
    """(start, end) in UTC of the later closure that `text` names, or None. `when` is the
    publication time. `end` is None when no hours are given. A morning closure starts at
    6 AM, anything else at midnight, Beirut time."""
    if not when:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    local = when.astimezone(timezone.utc) + BEIRUT_WINTER
    m = _TOMORROW.search(text)
    ahead = 1 if m and not _SINCE.search(text[:m.start()] + ' ') else None
    for n, rx in enumerate(_DAYS):
        m = rx.search(text)
        if m and ahead is None and not _SINCE.search(text[:m.start()]):
            gap = (n - local.weekday()) % 7
            if 1 <= gap <= far:        # a day further off is more often last week's
                ahead = gap
    hours = _hours_named(text)
    if ahead is None and hours:        # "from 6 AM to noon", written that evening: the next 6 AM
        ahead = 0 if local.hour < hours[0] else 1 if local.hour >= hours[1] else None
    if ahead is None:
        return None
    morning = re.search(r"\bmorning\b|\bmatin\b|صباح|בוקר", text, re.I)
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=ahead) - BEIRUT_WINTER
    return (midnight + timedelta(hours=hours[0] if hours else 6 if morning else 0),
            midnight + timedelta(hours=hours[1]) if hours else None)


_CAUSES = (   # (name, words, how the page says it)
    ('strike_action', _rx(r"\b(?:walkout|labou?r (?:strike|dispute|action)|trade unions?|general strike|gr[èe]ve"
                          r"|(?:workers|staff|controllers|pilots|employees|unions?)['’]?s?\s+strike|strike by\s+(?:\w+\s+){0,3}(?:workers|staff|controllers|pilots|employees|unions?))\b|إضراب|שביתה"), 'a labour strike'),
    ('israeli_strike', _rx(r"\b(?:israeli?|idf)\b(?=.{0,60}\b(?:strikes?|struck|raids?|bomb\w*|attacks?|hits?|missiles?)\b)|\b(?:air)?strikes?\b|\bairstrikes?\b|\bfrappes?\b|غارة|غارات|قصف|תקיפ|הפצצ"), 'an Israeli strike'),
    ('weather', _rx(r"\b(?:storms?|weather|winds?|fog|snow|floods?|flooding|rain|temp[êe]te|météo|brouillard)\b|عاصفة|الطقس|ضباب|أمطار|سيول|סופה|סערה|מזג האוויר|ערפל"), 'bad weather'),
    ('cyberattack', _rx(r"\b(?:cyber\w*|hack\w*|ransomware|piratage)\b|سيبراني|اختراق|قرصنة|סייבר"), 'a cyberattack'),
    ('maintenance', _rx(r"\b(?:maintenance|resurfac\w*|refurbish\w*|renovations?|(?:runway|repair|upgrade|construction)\s+works?|runway\s+(?:repairs?|upgrades?)|travaux|entretien)\b"
                        r"|صيانة|تأهيل|ترميم|أعمال تطوير|תחזוקה|שיפוצ|עבודות"), 'maintenance work'),
    ('technical', _rx(r"\b(?:power (?:cut|outage)|outage|technical|radar|it failure|crash|emergency landing|panne)\b|عطل|انقطاع الكهرباء|תקלה"), 'a technical fault'),
)
_AS_PLANNED = _rx(r"\b(?:pre-?)?(?:planned|scheduled)\s+(?=(?:\w+\s+){0,2}(?:maintenance|repairs?|works?|upgrades?)\b)")
_BECAUSE = _rx(r"\b(?:due to|because|after|amid|as|over|following|owing to|caused by|for|unable|en raison|à cause|après|suite à|pour)\b|بسبب|إثر|اثر|نتيجة|جراء|على خلفية|لأعمال|بعد|בגלל|עקב|בשל|לאחר")
_ABOUT_FLIGHTS = _rx(r"\b(?:airport|flights?|a[ée]roport|vols?)\b|مطار|رحلات|الملاحة|שדה התעופה|נמל התעופה|טיסות")
_AT_STREET = _rx(r"\b(?:protest\w*|sit-?ins?|demonstrat\w*|blockad\w*|road (?:closures?|blocks?)|roadblocks?|cut(?:ting)? (?:the )?roads?|manifest\w*)\b|اعتصام|احتجاج|متظاهر|محتج|قطع الطر|מחא|מפגינ")
_PEOPLE = _rx(r"\b(?:protest\w*|sit-?ins?|supporters?|demonstrat\w*|manifest\w*|partisans)\b|اعتصام|محتج|احتجاج|متظاهر|مناصر|أنصار|מפגינ|מחא|תומכי")
_HEZ_NAME = r"(?:hezbollah|hizballah|hizbullah|hizbollah|hezballah|حزب\s*الله|חיזבאללה|חזבאללה)"
_HEZ_STREET = _rx(_HEZ_NAME + r"(?:['’]s)?\s+(?:\w+\s+){0,2}(?:supporters?|protest\w*|sit-?ins?|blockad\w*|demonstrat\w*|partisans|backers|block\w*|اعتصام|احتجاج)"
                  r"|(?:supporters?|protest\w*|sit-?ins?|backers|partisans|demonstrators|blockade)\s+(?:of|by|from|loyal to|du)\s+" + _HEZ_NAME +
                  r"|\bpro-" + _HEZ_NAME + r"|(?:أنصار|مناصر\S*|مؤيد\S*|جمهور|احتجاجات|اعتصام\S*|محتج\S*)\s+(?:من\s+|ل)?" + _HEZ_NAME + r"|(?:תומכי|מפגיני)\s+" + _HEZ_NAME)
_ROADS_CUT = _rx(
    r"\b(?:block\w*|cut\w*|clos(?:e|es|ed|ing|ures? of)|shut\w*|blockad\w*)\b[^.]{0,40}\b(?:roads?|routes?|highways?|streets?|access|entrances?)\b"
    r"|\b(?:roads?|routes?|highways?|streets?|access|entrances?)\b[^.]{0,40}\b(?:block\w*|closures?|closed|cut|shut|blockad\w*|bloqu\w*|coup\w*|ferm\w*)|\broadblocks?\b"
    r"|\b(?:bloqu|coup|ferm)\w*[^.]{0,40}\b(?:rout|accès)"
    r"|(?:قطع|إغلاق|اغلاق|إقفال|اقفال|يقطع\S*|يغلق\S*|يقفل\S*|أغلق\S*|أقفل\S*|سد)[^.]{0,40}(?:طريق|طرق|مداخل)|(?:طريق|طرق)[^.]{0,30}(?:مقطوع|مغلق|مقفل)"
    r"|(?:חסמ|חסימ)\S*[^.]{0,30}(?:כביש|דרכ|דרך)|(?:כביש|דרכ)\S*[^.]{0,30}(?:חסומ|נחסמ)")
_NO_STAFF = _rx(r"\b(?:crews?|staff|workers|employees|personnel)\b[^.]{0,40}\b(?:unable to|cannot|can['’]t|could(?: not|n['’]t)|fail(?:ed)? to|not able to) (?:reach|get to|arrive|access)\b"
                r"|(?:تعذر|تعذّر|عدم تمكن|عدم قدرة|صعوبة)[^.]{0,30}(?:الموظف|موظف|العاملين|الطواقم|طواقم|أطقم)")
_ROAD_BLOCKED = _rx(   # read after the airport road became the word ROAD
    r"(?<![a-z])(?:block\w*|cut\w*|clos(?:e|es|ed|ing)|closure of|shut\w*|blockad\w*|bloqu\w*|coup\w*|ferm\w*|قطع\S*|يقطع\S*|إغلاق|إقفال|يغلق\S*|أغلق\S*|أقفل\S*|חסמ\S*|חסימ\S*)[^.]{0,30}\bROAD\b"
    r"|\bROAD\b[^.]{0,30}(?:block\w*|closed|cut\b|shut\b|blockad\w*|bloqu\w*|coup\w*|ferm\w*|مقطوع|مغلق|مقفل|נחסמ|חסומ)|\bblock\w*\s+(?:the\s+)?(?:\w+\s+){0,3}airport\b")
_CLEARED = _rx(r"\b(?:re-?open\w*|unblock\w*|clear(?:s|ed|ing)?|lift\w*|end(?:s|ed)?|rouv\w*|lève\w*)\b|فتح|נפתח")
# "Karam: close Beirut airport immediately" is a demand, not news of a closure.
_CALL = _rx(r"(?:^\W*|[:\"«“‘]\s*)(?:(?:close|shut(?:\s+down)?|suspend|stop|fermez)\s+(?:down\s+|the\s+|all\s+|flights\s+(?:at|from)\s+|l['’])*(?:[\w'’-]+\s+){0,4}(?:airport|a[ée]roport)\b"
            r"|(?:أغلقوا|اغلقوا|أقفلوا|اقفلوا|أوقفوا|اوقفوا|סגרו)\s)")


_CAUSE_WORDS = {name: words for name, _, words in _CAUSES}


def _cause_in(s):
    """'protest', a name from _CAUSES, or '' for one sentence about the closure."""
    cause = next((name for name, rx, _ in _CAUSES if rx.search(s)), '')
    if cause in ('', 'israeli_strike') and (_AT_STREET.search(s) or _ROADS_CUT.search(s) or _NO_STAFF.search(s)):
        return 'protest'               # the strike in the headline is another event of that day
    return cause or ('protest' if _PEOPLE.search(s) else '')


def _cause(s, summary):
    """The cause that the headline gives, else the one that the summary ties to the flights."""
    found = _cause_in(s)
    for part in ([] if found else _sentences(summary)):
        if _ABOUT_FLIGHTS.search(part) and _BECAUSE.search(part):
            found = found or _cause_in(part)
    return found


def _how(text):
    """What the report says about a protest closure: any of 'roads', 'people', 'hizballah', 'staff'."""
    return [name for name, rx in (('roads', _ROADS_CUT), ('people', _PEOPLE), ('hizballah', _HEZ_STREET), ('staff', _NO_STAFF)) if rx.search(text)]


# ── Armed Hizballah members against the Lebanese army ───────────────────
_HEZ = r"(?:hezbollah|hizballah|hizbullah|hizbollah|hezballah)"
_ARMED_HEZ = (r"(?:" + _HEZ + r"(?:'s|’s)?\s+(?:gunmen|fighters?|militants?|militiamen|forces|units?|operatives|military wing|radwan\w*|snipers?|armed \w+)"
              r"|armed\s+(?:\w+\s+)?" + _HEZ + r"(?:\s+\w+)?|(?:gunmen|fighters|militants)\s+(?:from|of|belonging to|loyal to)\s+" + _HEZ + r")")
_ARMY = r"(?:(?:the\s+)?(?:lebanese\s+)?(?:army|soldiers?|troops|armed forces|laf|army (?:post|checkpoint|patrol|positions?|units?)))"
_FIGHT = r"(?:clash\w*|exchang\w* (?:of )?(?:gun)?fire|trad\w* (?:gun)?fire|battl\w*|fight\w*|fought|open\w* fire|fir(?:e|es|ed|ing) (?:on|at)|shoot\w* (?:at|dead)|shot (?:at|dead)|attack\w*|ambush\w*|storm\w*|overr[ua]n\w*|gun ?battles?|firefights?|shootouts?)"
_ARMED_RX = _rx(
    _ARMED_HEZ + r"[^.]{0,45}\b" + _FIGHT + r"[^.]{0,30}\b" + _ARMY + r"\b"
    r"|\b" + _ARMY + r"\b[^.]{0,45}\b" + _FIGHT + r"[^.]{0,30}\b" + _ARMED_HEZ +
    r"|\b(?:armed clash\w*|gun ?battles?|firefights?|shootouts?|exchang\w* of (?:gun)?fire|heavy fighting|gunfights?)\b[^.]{0,30}\bbetween\b[^.]{0,20}(?:" + _ARMY + r"\b[^.]{0,20}" + _HEZ + r"|" + _HEZ + r"[^.]{0,20}\b" + _ARMY + r"\b)"
    r"|\b(?:army|" + _HEZ + r")(?:,| and)\s+(?:the\s+)?(?:lebanese\s+)?(?:army|" + _HEZ + r")\s+(?:exchange|trade) (?:gun)?fire\b"
    r"|(?:combattants|miliciens|hommes armés|membres armés) du " + _HEZ + r"[^.]{0,45}(?:tir\w*|affront\w*|attaqu\w*|combat\w*)[^.]{0,30}(?:armée|soldats)"
    r"|(?:مسلحو|مسلحي|مسلحون من|مسلحين من|مقاتلو|مقاتلي|عناصر مسلحة من|مسلحين تابعين ل)\s*(?:ال)?حزب\s*الله[^.]{0,60}(?:اشتبك\S*|اشتباك\S*|إطلاق\s+(?:ال)?نار|(?:يطلقون|أطلقوا)\s+النار|هاجم\S*|يهاجم\S*)[^.]{0,40}(?:الجيش|العسكريين|الجنود|جنود)"
    r"|(?:اشتباكات?\s+مسلح\S*|تبادل\s+(?:ل)?إطلاق\s+(?:ال)?نار|معارك)[^.]{0,20}بين\s+(?:الجيش(?:\s+اللبناني)?\s+و\S*(?:\s+\S+)?\s*حزب\s*الله|\S*(?:\s+\S+)?\s*حزب\s*الله\s+و\s*الجيش)"
    r"|(?:חמושי|לוחמי|חמושים של|מחבלי)\s+(?:חיזבאללה|חזבאללה)[^.]{0,45}(?:ירו|ירי|פתחו באש|חילופי\s+(?:אש|ירי)|קרבות|תקפו|עימות\S*)[^.]{0,30}(?:צבא לבנון|הצבא הלבנוני|לצבא|חיילי)"
    r"|(?:חילופי\s+(?:אש|ירי)|קרבות)\s+בין\s+(?:צבא לבנון|הצבא הלבנוני)\s+ל\S*\s*(?:חיזבאללה|חזבאללה)")
# Another army, another Hizballah, another country.
_ARMED_ELSEWHERE = _rx(
    r"\b(?:kata\S*ib|iraqi?|baghdad|syrian?|damascus|qusayr|bahrain|kuwait|iranian army|israeli?|idf)\b|كتائب|العراق|بغداد|سوري|الإسرائيلي|الاحتلال|العدو|עיראק|סורי|צה\"ל|ישראל")
_FIGHT_OVER = _rx(
    r"\b(?:fighting|clashes|gun ?battles?)\b[^.]{0,40}\b(?:end(?:s|ed)?|stop(?:s|ped)?|over|subsid\w+|die[sd]? down|cease[sd]?)\b|\bcalm (?:returns|restored)\b"
    r"|\barmy\b[^.]{0,40}\b(?:restores? (?:order|calm|control)|regains? control|retakes?)\b|\b(?:truce|ceasefire)\b[^.]{0,40}\b(?:army|hezbollah)\b[^.]{0,40}\b(?:takes effect|agreed|holds)\b"
    r"|(?:توقف|انتهاء)\s+الاشتباكات|عودة\s+الهدوء|הסתיימו\s+(?:הקרבות|העימותים)|חזר\s+השקט")


def _sentences(text):
    return [s.strip() for s in re.split(r'[\n\r|•;؛]+|(?<=[.!?؟])\s+', str(text or '')) if s.strip()][:6]


def classify(headline, summary='', year=None, outlet='', when=None):
    """(thread, cause, more) for a headline, or (None, '', {}). `cause` is '' when none is
    given, 'protest', or a name from _CAUSES when the closure is a different story. `more`
    holds 'how' for a protest, and for an announced closure (AIRPORT_PLANNED) its 'start'
    ('' when no day is named) and, when hours are given, its 'end', as UTC ISO times."""
    summary = str(summary or '')
    road = None
    for s in _sentences(headline):
        if _OLD.search(s) or any(year and int(y) != int(year) for y in _YEAR.findall(s)):
            continue
        t = _CIVIL_AVIATION.sub('المدني', _AS_PLANNED.sub('', _ROAD.sub(' ROAD ', s)))
        called_for = bool(_CALL.search(s))
        has_airport = bool(_AIRPORT.search(t)) or (bool(re.search(r'\bairport\b|a[ée]roport|مطار|(?:שדה|נמל)\s+התעופה', t, re.I))
                                                   and bool(_BEIRUT.search(t) or _BEIRUT.search(summary[:400])
                                                            or LOCAL_OUTLET.search(str(outlet or ''))))
        if _OTHER_AIRPORT.search(t) and not re.search(r'beirut|hariri|beyrouth|بيروت|الحريري|ביירות', t, re.I):
            has_airport = False
        if has_airport and _OPEN.search(t) and not re.search(r"\b(?:will|when|until|not|no|to (?:reopen|resume)|set to|expected|due to reopen)\b|حتى|لن", t, re.I):
            return AIRPORT_OPEN, '', {}
        # Without the word airport, only "all flights to and from Beirut". "All flights from
        # Dubai to Beirut cancelled" is one route.
        state_stops = not _AIRLINE.search(t) and not _OTHER_AIRPORT.search(t) and _STATE_STOPS.search(t)
        all_flights = _BOTH_WAYS.search(t) or state_stops
        shut = has_airport and _SHUT.search(t)
        about = '%s %s' % (str(headline or '')[:500], summary[:500])
        if (has_airport or all_flights) and not called_for \
                and (shut or state_stops or _CLOSED.search(t) or re.search(r'\bto (?:close|shut|suspend|halt)\b|\bwill (?:be closed|close|shut|suspend)\b|سيغلق|سيقفل', t, re.I)) \
                and not _TODAY.search(t) and not _DENIED.search(t) and not _NOT_AIRPORT.search(t) \
                and not _PART_ONLY.search(t) and (shut or not (_PARTIAL.search(t) or _ROUTE.search(t) or _AIRLINE.search(t))):
            cause = _cause(s, summary)
            far = 6 if cause in _CAUSE_WORDS else 3       # maintenance is announced further ahead
            plan, full = _planned(s, when, far), _planned(about, when, far)
            if full and full[1] and (not plan or (not plan[1] and full[0].date() == (plan[0] + BEIRUT_WINTER).date())):
                plan = full            # the headline gives the day, the summary the hours
            plan = plan or full
            going_to = _GOING_TO.search(t) and not _NOT_NOW.search(_GOING_TO.sub('', t))
            if plan or going_to:       # "to suspend flights for six hours" names no day: the start stays open
                more = {'start': plan[0].isoformat() if plan else '', 'end': plan[1].isoformat() if plan and plan[1] else ''}
                return AIRPORT_PLANNED, cause, dict(more, how=_how(about)) if cause == 'protest' else more
        if (has_airport or all_flights) and not called_for and (shut or state_stops or _CLOSED.search(t)) and not _NOT_NOW.search(t) and not _NOT_AIRPORT.search(t):
            if _PART_ONLY.search(t) or (not shut and (_PARTIAL.search(t) or _ROUTE.search(t) or _AIRLINE.search(t))):
                continue
            if re.search(r'\b(?:tomorrow|to close|will close|will be closed)\b|غدا|غداً|سيغلق|מחר', summary, re.I):
                continue
            cause = _cause(s, summary)
            began = _names_start(s, when)
            return AIRPORT, cause, dict({'how': _how(about)} if cause == 'protest' else {}, **({'began': began} if began else {}))
        if _ARMED_RX.search(s) and not _ARMED_ELSEWHERE.search(s) and not _NOT_NOW.search(s):
            return ARMED, '', {}
        if _FIGHT_OVER.search(s) and re.search(_HEZ + r"|\blebanese army\b|حزب الله|חיזבאללה|חזבאללה", s, re.I) \
                and not _ARMED_ELSEWHERE.search(s) and not _NOT_NOW.search(s):
            return ARMED_OVER, '', {}
        if _ROAD_BLOCKED.search(t) and not _CLEARED.search(t) and not _NOT_NOW.search(t) \
                and (_BEIRUT.search(s + ' ' + summary[:400]) or LOCAL_OUTLET.search(str(outlet or ''))) and not _OTHER_AIRPORT.search(t):
            road = AIRPORT_ROAD, 'protest', {'how': _how(s)}
    return road or (None, '', {})


def _when(item):
    """A sortable time: ISO, or GDELT's 20261226T174500Z. Both become digits."""
    return re.sub(r'\D', '', str(item.get('pub') or item.get('seen') or ''))[:14].ljust(14, '0')


def _digits(iso):
    return re.sub(r'\D', '', str(iso or ''))[:14].ljust(14, '0')


def _before_start(item, starts):
    """True when the report is from before an announced closure starts, and no other
    announced closure had started in the 24 hours before it."""
    at = _when(item)
    day_later = [_digits((datetime.fromisoformat(s) + timedelta(days=1)).isoformat()) for s in starts]
    running = any(_digits(s) <= at < end for s, end in zip(starts, day_later))
    return not running and any(at < _digits(s) for s in starts)


def _names_start(headline, when):
    """The start (UTC ISO) of a closure of that same day, when the headline names its
    hours or says "morning": "suspends flights Sunday morning", printed on Sunday. Else ''."""
    hours = _hours_named(headline)
    if not when or not (hours or re.search(r"\bmorning\b|\bmatin\b|صباح|בוקר", headline, re.I)):
        return ''
    when = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
    midnight = (when.astimezone(timezone.utc) + BEIRUT_WINTER).replace(hour=0, minute=0, second=0, microsecond=0) - BEIRUT_WINTER
    return (midnight + timedelta(hours=hours[0] if hours else 6)).isoformat()


def says_now(headline):
    """The headline itself says that it is happening today."""
    return bool(_TODAY.search(str(headline or '')))


def _reports(week_ev, thread):
    out = {}
    for by_outlet in (week_ev.get(thread) or {}).values():
        for outlet, item in by_outlet.items():
            if outlet not in out or _when(item) > _when(out[outlet]):
                out[outlet] = item
    return out


def _telegram(outlet, item):
    return 'telegram' in str(outlet).lower() or 't.me/' in str(item.get('url') or '')


# One newsroom under several names: its site, its Arabic edition, its Telegram channel.
_NEWSROOMS = tuple(_rx(p) for p in (
    r"\bmtv", r"\blbc", r"nahar|النهار", r"aawsat|asharq al-awsat|الشرق الأوسط", r"arabiya|العربية", r"jazeera|الجزيرة", r"manar|المنار",
    r"\bnna|national news agency|الوكالة الوطنية", r"lebanon ?_?24|لبنان ?24", r"l['’]?orient", r"arab ?news", r"times ?of ?israel", r"jerusalem post|jpost",
    r"\bwam\b|^وام$|وكالة أنباء الإمارات", r"jadeed|الجديد", r"akhbar|الأخبار", r"france ?24|فرانس 24", r"reuters|رويترز", r"\bafp\b", r"sky ?news|سكاي نيوز"))


def _newsroom(outlet):
    return next((n for n, rx in enumerate(_NEWSROOMS) if rx.search(str(outlet))), str(outlet).lower())


def _confirmed(reports):
    return len({_newsroom(o) for o in reports}) >= 2 and any(not _telegram(o, i) for o, i in reports.items())


def _after(reports, over):
    """Drop reports from before two outlets said that it is over."""
    if not _confirmed(over):
        return reports, ''
    cut = sorted((_when(i) for i in over.values()), reverse=True)[1]
    return {o: i for o, i in reports.items() if _when(i) > cut}, cut


def _iso(digits):
    return datetime.strptime(digits, '%Y%m%d%H%M%S').replace(tzinfo=timezone.utc).isoformat()


def _day(iso):
    """The day in Beirut, as '2026-12-27'."""
    return (datetime.fromisoformat(iso) + BEIRUT_WINTER).date().isoformat()


def _main_cause(items):
    """'protest' when any report says so, else the other cause that most reports give."""
    named = [i.get('cause') for i in items if i.get('cause')]
    return 'protest' if 'protest' in named else max(sorted(set(named)), key=named.count) if named else ''


def _plans(week_ev):
    """{day in Beirut: {'starts', 'hours', 'items'}} of the closures announced ahead."""
    days, undated = {}, []
    for item in _reports(week_ev, AIRPORT_PLANNED).values():
        if not item.get('start') and str(item.get('cause') or '')[:2] == '20':
            item = dict(item, start=item['cause'], cause='')      # kept by v1.2.0
        if item.get('start'):
            days.setdefault(_day(item['start']), []).append(item)
        else:
            undated.append(item)
    # "From 6 AM to noon", written that afternoon, looks like the next day. It is the same closure.
    starts = {i['start'] for items in days.values() for i in items}
    out = {}
    for day, items in days.items():
        items = [i for i in items if (datetime.fromisoformat(i['start']) - timedelta(days=1)).isoformat() not in starts]
        # A report with hours says more than one with "Sunday morning", and that more than "Sunday".
        timed = [i for i in items if i.get('end')] or [i for i in items if (datetime.fromisoformat(i['start']) + BEIRUT_WINTER).hour] or items
        hours = {(i['start'], i['end']) for i in timed if i.get('end')}
        if items:
            out[day] = {'starts': sorted({i['start'] for i in timed}), 'hours': hours.pop() if len(hours) == 1 else None, 'items': items}
    # A report that names no day is about the next closure that the others announce.
    for item in undated:
        day = next((d for d in sorted(out) if _digits(out[d]['starts'][0]) > _when(item)), None)
        if day:
            out[day]['items'].append(item)
    return out, [i for i in undated if not out]


def _who(items):
    """The parts of the cause that reports of a protest closure give. News outlets go first."""
    told = [i for i in items if i.get('cause') == 'protest']
    news = [i for i in told if i.get('how') and not _telegram(i.get('outlet_name'), i)]
    return {part for i in (news or told) for part in (i.get('how') or [])}


def _because(items):
    """', because ...' as the reports give it, or that they give no cause."""
    cause, how = _main_cause(items), _who(items)
    if not cause:
        return '. The reports do not give the cause.'
    if cause != 'protest':
        return ', because of %s.' % _CAUSE_WORDS[cause]
    if 'roads' in how:
        return ', because %s.' % ('protesters who back Hizballah block the roads to it' if 'hizballah' in how
                                  else 'protesters block the roads to it' if 'people' in how else 'the roads to it are blocked')
    if 'staff' in how and 'people' not in how:
        return ', because staff cannot reach it.'
    return ', because of protests%s.' % (' by Hizballah supporters' if 'hizballah' in how else '')


def _clock(iso):
    """'6 AM', 'noon' or 'midnight' in Beirut."""
    h = (datetime.fromisoformat(iso) + BEIRUT_WINTER).hour
    return {0: 'midnight', 12: 'noon'}.get(h) or '%d %s' % (h % 12, 'AM' if h < 12 else 'PM')


def _plan_line(plan, verb='will stop'):
    if not plan['starts']:
        return 'Beirut airport %s all flights%s' % (verb, _because(plan['items']))
    day = datetime.fromisoformat(plan['starts'][0]) + BEIRUT_WINTER
    hours = 'from %s to %s ' % tuple(_clock(x) for x in plan['hours']) if plan['hours'] else ''
    return 'Beirut airport %s all flights %son %s %d%s' % (verb, hours, day.strftime('%A, %B'), day.day, _because(plan['items']))


def _began(item):
    """The start that a stop report names. Reports kept before v1.4.0 have no 'began'."""
    if 'began' in item or not item.get('pub'):
        return item.get('began') or ''
    at = _when(item)
    return _names_start(str(item.get('title') or ''), datetime.strptime(at, '%Y%m%d%H%M%S'))


def _resumed_line(plans, opened, resumed):
    """'Flights have resumed at Beirut airport ...', with the outlets that report it."""
    over = [p for p in plans.values() if _digits(p['starts'][0]) <= resumed]
    day = datetime.fromisoformat(over[-1]['starts'][0]) + BEIRUT_WINTER if over else None
    after = ' after the closure on %s %d' % (day.strftime('%A, %B'), day.day) if day else ''
    names, seen = [], set()
    for o, i in sorted(opened.items(), key=lambda r: (_telegram(*r), r[0])):
        if _when(i) >= resumed and _newsroom(o) not in seen:
            seen.add(_newsroom(o))
            names.append(str(i.get('outlet_name') or o))
    return 'Flights have resumed at Beirut airport%s. %s report this.' % (after, ' and '.join(names[:2]))


def _rows(reports):
    return [{'title': i.get('title', ''), 'url': i.get('url', ''), 'published': i.get('pub', ''), 'source': i.get('outlet_name') or o}
            for o, i in reports][:6]


def state(week_ev, now=None):
    """{'on', 'event', 'reason', 'cause', 'comes_down', 'outlets', 'reports', 'waiting',
    'waiting_reports', 'other_cause', 'airport_note'} from the week's kept reports. One
    event sets the level once, however many reports. `airport_note` names what does not
    set the level: blocked roads while flights run, or a closure announced for another cause."""
    week_ev = week_ev or {}
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    out = {'on': False, 'event': '', 'reason': '', 'cause': '', 'comes_down': '', 'outlets': [], 'reports': [],
           'waiting': '', 'waiting_reports': [], 'other_cause': '', 'airport_note': '', 'version': __version__}
    told_stopped, opened = _reports(week_ev, AIRPORT), _reports(week_ev, AIRPORT_OPEN)
    stopped, resumed = _after(told_stopped, opened)
    # Printed after flights resumed, but about the closure that ended: "suspends flights Sunday morning".
    if resumed:
        stopped = {o: i for o, i in stopped.items() if not (_began(i) and _digits(_began(i)) <= resumed)}
    plans, undated = _plans(week_ev)
    # Reports from before an announced closure starts are about the announcement.
    starts = sorted(s for plan in plans.values() for s in plan['starts'])
    stopped = {o: i for o, i in stopped.items() if i.get('now') or not _before_start(i, starts)}
    # A report with no cause, from the day of an announced closure, is about that closure.
    running = {}
    for o, i in stopped.items():
        for plan in plans.values():
            begin = datetime.fromisoformat(plan['starts'][0])
            if _digits(begin.isoformat()) <= _when(i) < _digits((begin + timedelta(days=1)).isoformat()):
                running[o] = plan['items']
    cause_of = {o: i.get('cause') or _main_cause(running.get(o, [])) for o, i in stopped.items()}
    other = [c for c in cause_of.values() if c in _CAUSE_WORDS]
    if other and 'protest' not in cause_of.values():          # a different story: named, not scored
        if _confirmed(stopped):
            out['other_cause'] = 'Beirut airport stopped flights because of %s. That does not set this level.' % _CAUSE_WORDS[max(sorted(set(other)), key=other.count)]
        stopped = {}
    else:
        stopped = {o: i for o, i in stopped.items() if cause_of[o] not in _CAUSE_WORDS}
    told = list(stopped.values()) + [i for o in stopped for i in running.get(o, []) if i.get('cause') not in _CAUSE_WORDS]
    armed, _ = _after(_reports(week_ev, ARMED), _reports(week_ev, ARMED_OVER))
    for event, reports, reason, down in (
            ('armed_hizballah_vs_army', armed, 'Armed Hizballah members are fighting the Lebanese army.',
             'The level comes down when two outlets report that the fighting ended.'),
            ('airport_stopped', stopped, 'Beirut airport has stopped all flights' + _because(told),
             'The level comes down when two outlets report that flights resumed.')):
        if _confirmed(reports) and not out['on']:
            rows = sorted(reports.items(), key=lambda r: (_telegram(*r), r[0]))
            out.update(on=True, event=event, reason=reason, comes_down=down, evidence_grade='corroborated',
                       cause=_main_cause(told) if event == 'airport_stopped' else '',
                       outlets=[str(i.get('outlet_name') or o) for o, i in rows], reports=_rows(rows), waiting='', waiting_reports=[])
        elif reports and not out['on'] and not out['waiting']:
            names = sorted(str(i.get('outlet_name') or o) for o, i in reports.items())[:3]
            out['waiting_reports'] = _rows(sorted(reports.items()))
            out['waiting'] = '%s report%s this: %s A second outlet is needed%s.' % (
                ', '.join(names), 's' if len(names) == 1 else '', reason,
                '' if len(reports) == 1 or not all(_telegram(o, i) for o, i in reports.items()) else ', and it cannot be a Telegram channel')
    if out['on']:
        return out
    ahead = [plans[d] for d in sorted(plans) if _digits(plans[d]['starts'][0]) > _digits(now.isoformat())]
    day_ago = _digits((now - timedelta(days=1)).isoformat())
    undated = [i for i in undated if _when(i) >= day_ago]
    if undated:                        # announced, and no report gives the day
        ahead.append({'starts': [], 'hours': None, 'items': undated})
    ours = [plan for plan in ahead if _main_cause(plan['items']) not in _CAUSE_WORDS]
    if ours:
        news = [o for o, i in list(armed.items()) + list(stopped.items()) if not _telegram(o, i)]
        out['waiting'] = '%s The level goes up once flights stop and two outlets report it.%s' % (
            _plan_line(ours[0]), ' ' + out['waiting'] if news else '')
    elif ahead:
        out['airport_note'] = _plan_line(ahead[0]) + ' That does not set this level.'
    begun = [p for p in plans.values() if _main_cause(p['items']) not in _CAUSE_WORDS and datetime.fromisoformat(p['starts'][0]) <= now
             < (datetime.fromisoformat(p['hours'][1]) if p['hours'] else datetime.fromisoformat(p['starts'][0]) + timedelta(days=1))]
    if begun and not stopped and not armed and not out['other_cause'] and not _confirmed(_reports(week_ev, AIRPORT_OPEN)):
        out['waiting'] = _plan_line(begun[0], 'was due to stop') + ' The level goes up once two outlets report that flights have stopped.'
    # Flights are back: say so. Blocked roads count again only from reports after that.
    if resumed >= day_ago and (len(told_stopped) > len(stopped) or any(_digits(p['starts'][0]) <= resumed for p in plans.values())):
        line = _resumed_line({d: p for d, p in plans.items() if _day(p['starts'][0]) == _day(_iso(resumed))}, opened, resumed)
        if out['waiting']:
            out['waiting'] = line + ' ' + out['waiting']
        elif not out['airport_note']:
            out['airport_note'] = line
    roads, _ = _after({o: i for o, i in _reports(week_ev, AIRPORT_ROAD).items() if _when(i) >= day_ago}, opened)
    back = out['airport_note'] if out['airport_note'].startswith('Flights have resumed') else ''
    if _confirmed(roads) and not stopped and out['airport_note'] == back and not out['waiting'] and not out['other_cause']:
        how = _who(roads.values())
        out['airport_note'] = (back + ' ' if back else '') + '%s Fewer than two outlets report that all flights have stopped, so this does not set L5.' % (
            'Protesters who back Hizballah block the roads to Beirut airport.' if 'hizballah' in how
            else 'Protesters block the roads to Beirut airport.' if 'people' in how else 'The roads to Beirut airport are blocked.')
    return out
