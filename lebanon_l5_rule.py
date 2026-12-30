"""
lebanon_l5_rule.py -- when an event INSIDE Lebanon sets Lebanon to L5 (Dec 26 2026).

THE RULE (set Dec 26, changed Dec 27 2026). Lebanon has two airports now: Beirut (Rafic
Hariri) and Qlayaat (Rene Mouawad) in the north, open since Dec 23 2026. Two outlets for each fact.
  L5  Beirut airport is blocked or has stopped all flights, AND Qlayaat airport cannot
      operate for any reason (weather, safety, a blockade, a stop of flights).
  L5  Armed Hizballah members are fighting the Lebanese army.
  L4  Beirut airport is blocked or has stopped all flights, and Qlayaat works.
These are not the only ways to L5. Six more events (an invasion, war, 100 killed in a day,
Iranian or Syrian forces, fighting in Beirut) are in lebanon_war_rules.py. Large rocket fire is
read by the vectors in rhetoric_tracker.py.

QLAYAAT
  - It has about one flight a day. A day with no flight is not a stop. It counts as working
    unless two outlets report that it cannot operate.
  - Its headlines are read by the same words as Beirut's, in the same four languages. One
    airline or one route that cancels, a delayed flight and an announced closure do not count.
  - Its reports count for two days, because few outlets report that a small airport works again.
  - Beirut's own closure must come from the blockade or the conflict. A storm or a fault that
    closes both airports is named and does not raise the level.

BEFORE THIS the tracker had no path from an airport closure to any level: "Beirut
airport suspends all flights" matched nothing, in English or Arabic.

HOW A REPORT COUNTS
  - Only the headline is read, one sentence at a time (English, Arabic, French, Hebrew).
  - Two different outlets, and at least one that is not a Telegram channel. An outlet's
    site, Arabic edition and Telegram channel are one outlet.
  - This week's reports only. The tracker keeps them until they are 7 days old.
  - Google News can give an old story a new date. So for L5 at least one report must have the
    outlet's own link and date (own_date in us_iran_state.py). A story that comes only through
    Google can support it. For the airports, which are read as a live state, the time of a
    Telegram post counts too: few outlets write about an airport, and most of their stories come
    through Google, so a stricter check could hide a real closure. L4 needs no such report.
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
  - A closure of Beirut with another cause (a storm, a cyberattack, a technical fault,
    maintenance work) is a different story. It sets no level, also when it is
    announced ahead, and it is named as what it is.
  - A call for a closure ("Close Beirut airport now, lawmaker says") is not a closure.

THE PAGE SAYS WHICH CASE IT IS
  1. Beirut is blocked or has stopped, Qlayaat works: L4, with the cause.
  2. Both are out: L5, with both causes.
  3. Beirut stops for maintenance, a fault, weather and so on: named, sets no level.
  Every text gives the cause when the reports give it, and says so when they do not.

HOW IT COMES DOWN
  Two outlets report that either airport works again (or that the fighting ended), or one outlet
  reports that Beirut airport or civil aviation says so. Only reports newer than that count
  from then on. Otherwise the reports age out after 7 days.
  v2.2.0 (Dec 28 2026): stories of a closure go on after it ends, and Google gives some of them
  a new date. So a report from after the reopening counts only when it is about a new closure:
  it names a later day or says "again", or it has the outlet's own link and date and says "today".
  Reports printed after the first of these can support it. A cause that the ended closure did
  not have (a strike, fog, a crash) counts from two outlets, also when Google gives the date.
  Plain reports count from 12 hours after the last news of the reopening, when two outlets have
  them within 12 hours of each other, with their own links and dates. When two outlets report a
  closure and nothing tells whether it is new, the page says so and the level does not move.
  The tracker keeps the news of a reopening for 14 days, longer than the closure reports, so
  that an old closure cannot come back when the reopening ages out.
  The page then says on which day flights resumed.

read(headline, ...) and state(week_evidence, now) use no network. The clock only words the watch lines.
"""
import re
from datetime import datetime, timedelta, timezone

from us_iran_state import own_date

__version__ = '2.2.0'

LEVEL = 5
AIRPORT, AIRPORT_OPEN, ARMED, ARMED_OVER = 'l5:airport_stopped', 'l5:airport_open', 'l5:armed_vs_army', 'l5:fighting_over'
AIRPORT_PLANNED = 'l5:airport_planned'
AIRPORT_ROAD, ROAD_OPEN = 'l5:airport_road', 'l5:airport_road_open'
QLAYAAT_OUT, QLAYAAT_OPEN, QLAYAAT_FLIGHTS = 'l5:qlayaat_out', 'l5:qlayaat_open', 'l5:qlayaat_flights'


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
    r"|\bairport(?:\s+(?:has|have|now|fully|partially|gradually|flights?|operations?|services?|traffic)){0,3}\s+resum(?:e|es|ed)\b"
    r"|\bflights?\b[^.]{0,40}\b(?:resum(?:e|es|ed|ing)|restart\w*|back to normal|operating normally|on schedule)\b|\b(?:resumption|resuming) of (?:all )?flights\b|\breopen(?:s|ing|ed)? (?:of )?(?:the )?(?:[\w'’-]+\s+){0,4}airport\b"
    r"|a[ée]roport\b[^.]{0,40}\b(?:rouvre|rouvert|fonctionne normalement)|\breprise des vols|\bvols reprennent"
    r"|(?:ي|ت)?ستأنف\s+(?:جميع\s+)?(?:ال)?(?:رحلات|حركة|ملاحة|عمل|نشاط)\S*|استأنف\S*\s+(?:ال)?(?:رحلات|حركة|ملاحة|عمل|نشاط)|(?:استئناف|عودة)\s+(?:جميع\s+|كل\s+)?(?:ال)?(?:رحل(?:ات|اته)|حركة|ملاحة|الملاحة|عمل(?:ه|يات|ياته)?|نشاطه?)(?!\w)|إعادة\s+(?:فتح|تشغيل)\s+(?:ال)?مطار|(?:ال)?مطار(?:\s+\S+){0,4}?\s+(?:يعمل|تعمل|مفتوح)|حركة\s+(?:الملاحة|الطيران|المطار)(?:\s+\S+){0,4}?\s+(?:طبيعي|طبيعية|عادية)"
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
    r"|\bROAD\b[^.]{0,30}(?:block\w*|closed|cut\b|shut\b|blockad\w*|bloqu\w*|coup\w*|ferm\w*|مقطوع|مغلق|مقفل|נחסמ|חסומ)|\bblock\w*\s+(?:the\s+)?(?:\w+\s+){0,3}airport\b|\bairport\s+(?:(?:remains?|is|stays?|still)\s+)+blocked\b")
_CLEARED = _rx(r"\b(?:re-?open\w*|unblock\w*|clear(?:s|ed|ing)?|lift\w*|end(?:s|ed)?|rouv\w*|lève\w*)\b|فتح|נפתח")
_LIFTED = _rx(   # "Hezbollah supporters suspend airport blockade": the blockade is over
    r"\b(?:suspend(?:s|ed)?|paus(?:e|es|ed)|end(?:s|ed)?|lift(?:s|ed)?|call(?:s|ed)? off|halt(?:s|ed)?|remov(?:e|es|ed))\b[^.]{0,45}\b(?:sit-?in|blockade|roadblocks?|protests?)\b"
    r"|\b(?:sit-?in|blockade|protests?)\b[^.]{0,30}\b(?:suspended|ended|lifted|called off|ends|over|to an end)\b|\bsuspension of (?:the )?(?:protests?|sit-?in|blockade)\b"
    r"|(?:تعليق|إنهاء|انتهاء|فض|رفع|يعلق|علق|ينهي)\s+(?:ال)?(?:اعتصام|احتجاج|تحرك)\S*")
_AFTER_IT = _rx(r"^[^:]{0,40}" + _LIFTED.pattern.split('|(?:تعليق')[0].split(r'|\b(?:sit-?in|blockade|protests?)\b')[0] + r"[^.]{0,30}\b(?:after|following|as)\b[^.]*\b(?:airport|flights)\b")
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
        if has_airport and _OPEN.search(t) and not re.search(r"\b(?:will|when|until|not|no|to (?:reopen|resume)|set to|expected|due to reopen)\b|(?<!\w)(?:حتى|لن)(?!\w)", t, re.I):
            return AIRPORT_OPEN, '', {}
        if _AFTER_IT.search(s):        # "Hezbollah suspends sit-in after Beirut airport halts flights": the stop came first
            road = road or (ROAD_OPEN, '', {})
            continue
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
        if _ROAD_BLOCKED.search(t) and not _CLEARED.search(t) and not _LIFTED.search(s) and not _NOT_NOW.search(t) \
                and (_BEIRUT.search(s + ' ' + summary[:400]) or LOCAL_OUTLET.search(str(outlet or ''))) and not _OTHER_AIRPORT.search(t):
            road = AIRPORT_ROAD, 'protest', dict({'how': _how(s)}, **({'partial': True} if _PART_ONLY.search(t) else {}))
        elif not road and not called_for and not re.search(r'\buntil\b|حتى', s, re.I) and not _NOT_NOW.search(t) and not _OTHER_AIRPORT.search(t) \
                and ((re.search(r'\bROAD\b', t) and (_CLEARED.search(t) or _LIFTED.search(t)))
                     or (re.search(r'\bairport\b|a[ée]roport|مطار', s, re.I) and _LIFTED.search(s))) \
                and (_BEIRUT.search(s + ' ' + summary[:400]) or LOCAL_OUTLET.search(str(outlet or '')) or re.search(_HEZ_NAME, s, re.I)):
            road = ROAD_OPEN, '', {}
    return road or (None, '', {})


# ── The second airport ──────────────────────────────────────────────────
_QL = r"(?:(?:al|el)[- ])?[qk][ou]?l[aeiy]{2,5}te?\b"
_RENE = r"(?:president\s+)?ren[ée]\s+m(?:ou?|u)[aâ']?a?ww?ad\b"
_AP = r"(?:\s+(?:international\s+)?(?:air\s?port))"
_QL_EN = (r"(?:\b(?:the\s+)?(?:" + _RENE + r"(?:[ ,(–-]+(?:in\s+)?" + _QL + r"\)?)?|" + _QL + r"(?:[ ,(–-]+" + _RENE + r"\)?)?)" + _AP + r"?(?:\s+in\s+(?:the\s+)?(?:" + _QL + r"|akkar|north(?:ern)?(?:\s+lebanon)?))?"
          r"|\bairport\s+(?:in|at|of)\s+" + _QL + r"|\b(?:lebanon(?:'s|’s)?|lebanese)\s+(?:new(?:ly opened)?|second|northern|other)(?:\s+(?:new|second|northern))?" + _AP + r"\b"
          r"|\bnorth(?:ern)?\s+lebanon(?:'s|’s)?" + _AP + r"\b|\bakkar" + _AP + r"\b)")
_QL_FR = r"\ba[ée]roport\s+(?:international\s+)?(?:de\s+|du\s+)?(?:" + _RENE + r"(?:[ ,(–-]+(?:[àa]\s+)?" + _QL + r"\)?)?|" + _QL + r")"
_QL_AR = (r"(?:مطار\s+)?(?:الرئيس\s+)?(?:الشهيد\s+)?رين[يه]+\s+معوض(?:\s+الدولي)?(?:\s*[-–/(]?\s*(?:في\s+)?القليعات\)?)?|(?:مطار\s+|لل|ال)?(?:ال)?قليعات(?:\s+الدولي)?|مطار\s+(?:عكار|الشمال)|مطار\s+لبنان\s+الثاني")
_QL_HE = r"(?:(?:שדה|נמל)\s+התעופה\s+)?(?:(?:ב|של\s+)?ק(?:ו)?ליי?א?עא?ת|(?:ע[\"״]?ש\s+)?רנה\s+מועו?ו?א?ו?ו?ד)"
_TRIPOLI = r"\btripoli(?:'s|’s)?" + _AP + r"\b"
_QLAYAAT = _rx('|'.join((_QL_FR, _QL_EN, _QL_AR, _QL_HE)))
_FLIGHT_WORDS = _rx(r"\bair\s?ports?\b|a[ée]roport|\bflights?\b|\bvols?\b|مطار|رحل|طائر|طيران|התעופה|טיס")
_AIR_BASE = _rx(r"\bair\s?base\b|base aérienne|قاعدة|בסיס")
_LIBYA = _rx(r"\blibya\w*|\bmitiga\b|\bbenghazi\b|dbeibah|haftar|ليبيا|معيتيقة")
_ALIAS = r"(?:\b(?:rafi[ck]\s+(?:al[- ])?hariri(?:\s+international)?|beirut(?:'s|’s)?|beyrouth)" + _AP + r"?)"
# One headline about both: "Beirut and Qlayaat airports closed", "Both Lebanese airports shut".
_BOTH = _rx(
    r"\b(?:both|all|the\s+two|two|les\s+deux)(?:\s+of)?(?:\s+(?:lebanon(?:'s|’s)?|lebanese|the\s+country(?:'s|’s)|its))?\s+(?:air\s?ports|a[ée]roports(?:\s+(?:libanais|du\s+liban))?)\b"
    r"|\b(?:lebanon(?:'s|’s)|lebanese)\s+(?:two\s+)?airports\b|\bairports\s+in\s+lebanon\b"
    r"|" + _ALIAS + r"\s*(?:and|&|et)\s+(?:l['’])?(?:" + _QL_FR + r"|" + _QL_EN + r")s?|(?:" + _QL_EN + r")\s*(?:and|&|et)\s+" + _ALIAS + r"s?"
    r"|(?:d?[el]s\s+)?a[ée]roports\s+de\s+beyrouth\s+et\s+(?:de\s+)?" + _QL +
    r"|مطار(?:ا|ي|َي|َي)\s+(?:رفيق\s+الحريري\s+)?(?:(?:في\s+)?بيروت\s+)?و\s*(?:مطار\s+)?(?:رين[يه]+\s+معوض|القليعات)|مطار\s+(?:رفيق\s+الحريري|بيروت)\s+و\s*(?:مطار\s+)?(?:رين[يه]+\s+معوض|القليعات)"
    r"|(?:جميع|كل|كافة)\s+مطارات\s+لبنان|(?:مطاري|مطارا)\s+لبنان")
_CLAUSE = _rx(r"(\s*[,،:;–—]\s+|\s+[-–—]\s+|\s+(?=(?:as|while|whereas|after|amid|but|with|when|alors que|tandis que|après)\s)|\s+(?=(?:فيما|بينما|بعد|وسط|مع|بالتزامن)\s)|\s+(?=(?:בזמן|בעוד|לאחר)\s)|\s+(?=و(?:مطار\s+)?(?:ال)?(?:قليعات|رين[يه]+\s|بيروت))|\s+(?=and\s+(?:\S+\s+){0,3}?(?:beirut|" + _QL + r"|ren[ée])))")
_DIACRITICS = re.compile('[\u064b-\u0652\u0640]')
_QL_CANNOT = _rx(   # after its name became "Beirut airport"
    r"\bairport\b[^.]{0,35}\b(?:inoperable|unusable|unable to (?:operate|function|receive)|can(?:not|['’]t) (?:operate|function|receive)|out of action|not operating|goes offline|not operational(?! yet))\b"
    r"|\bairport\b[^.]{0,20}\brunway\b[^.]{0,20}\b(?:closed|damaged|flooded|unusable|cratered|destroyed)\b"
    r"|\brunway\b[^.]{0,20}\b(?:at|of)\b[^.]{0,20}\bairport\b[^.]{0,20}\b(?:closed|damaged|flooded|unusable|cratered|destroyed)\b"
    r"|مطار\s+بيروت[^.]{0,25}(?:لا يعمل|متوقف عن العمل|غير صالح)|(?:تعذر|تعذّر)\s+(?:هبوط|الهبوط|استقبال|تشغيل)[^.]{0,30}مطار")
_QL_FLYING = _rx(
    r"\b(?:lands?|landed|landing|arriv(?:es|ed|al)|depart(?:s|ed)|takes? off|took off|touch(?:es|ed) down|divert(?:s|ed|ing)?|redirect(?:s|ed)?|mov(?:es|ed)|shift(?:s|ed)?|transfer(?:s|red)|rerouted|launch(?:es|ed)|operates|operated|inaugurates?d?)\b[^.]{0,45}\b(?:at|to|from|in|via|through)\b[^.]{0,20}\bairport\b"
    r"|\bairport\b[^.]{0,30}\b(?:receives?|received|welcomes?|welcomed|handles?|handled|launch(?:es|ed)|opens?|opened|enters service|operational|in service|works|working)\b"
    r"|\b(?:décolle|atterrit|accueille|ouvre)\b"
    r"|(?:يستقبل|استقبل|استقبال|هبوط|هبطت|حطت|وصول|وصلت|أقلعت|إقلاع|انطلاق|انطلقت|تنطلق|تحويل|نقل|افتتاح|يدخل الخدمة|يستأنف)")
_QL_LATER = _rx(r"\b(?:nears?|ahead of|set to|eyes|considers?|stud(?:y|ies)|prepar\w+|expected|assess\w*|postpone\w*|delay\w*|ready to|yet to)\b|يستعد|تأجيل|تأجّل|يقترب|قرب|تدرس|جاهز|موعد|מתכונ")


def _names(text):
    return bool(_QLAYAAT.search(text)), bool(re.search(_ALIAS + r"|بيروت|الحريري|ביירות", text, re.I))


def _as_beirut(text):
    """Qlayaat's name written as Beirut's, so that one set of words reads both airports."""
    text = re.sub(_QL_FR, "aéroport de Beyrouth", text, flags=re.I)
    text = re.sub(_QL_EN, "Beirut airport", text, flags=re.I)
    text = re.sub(_QL_AR, "مطار بيروت", text)
    return re.sub(_QL_HE, "שדה התעופה בביירות", text)


def _split(headline):
    """(what the headline says about Beirut, what it says about Qlayaat)."""
    if _BOTH.search(headline):
        one = _BOTH.search(headline).group(0)
        name = 'مطار بيروت' if re.search('[\u0600-\u06ff]', one) else "de l'aéroport de Beyrouth" if re.search(r'a[ée]roport', one, re.I) else 'Beirut airport'
        text = _BOTH.sub(name, headline)
        return text, text
    beirut, ql, last = [], [], None
    lead = []
    for part in [p for p in _CLAUSE.split(headline) if p]:
        q, b = _names(part)
        here = 'q' if q and not b else 'b' if b and not q else 'both' if q else last
        if here is None and re.search(r'\bairport\b|a[ée]roport|(?<!\S)(?:ال|لل|بال)مطار', part, re.I):
            here = 'b'                 # "Airport closed, flights move to Qlayaat": the airport is Beirut's
        if here is None:
            lead.append(part)
            continue
        if here in ('q', 'both'):
            ql += lead + [part] if not ql else [part]
        if here in ('b', 'both'):
            beirut += lead + [_QLAYAAT.sub(' ', part)] if not beirut else [_QLAYAAT.sub(' ', part)]
        lead, last = [], here
    return ''.join(beirut).strip(' ,;:'), ''.join(ql).strip(' ,;:') or headline


def _classify_qlayaat(text, summary, year, when, both=False):
    """(QLAYAAT_OUT / QLAYAAT_OPEN / QLAYAAT_FLIGHTS, cause, more) or (None, '', {})."""
    if not _FLIGHT_WORDS.search(text) or (_AIR_BASE.search(text) and not re.search(r'air\s?port|مطار|a[ée]roport', text, re.I)):
        return None, '', {}
    t = re.sub(r'\b(safety|security)\s+(?:fears?|risks?|threats?|warnings?)\b', r'\1 reasons', _as_beirut(text), flags=re.I)
    # "Flights diverted from Beirut airport to Qlayaat" names both in one clause: only the flight words count.
    alone = both or not _names(_QLAYAAT.sub(' ', text))[1]
    if alone:
        thread, cause, more = classify(t, _as_beirut(summary) if not _names(_QLAYAAT.sub(' ', summary))[1] else '', year, '', when)
        if thread == AIRPORT or (thread == AIRPORT_ROAD and not more.get('partial')):
            return QLAYAAT_OUT, cause, more
        if thread in (AIRPORT_OPEN, ROAD_OPEN) and not _QL_LATER.search(t):
            return QLAYAAT_OPEN, '', {}
        if thread:
            return None, '', {}
        if _QL_CANNOT.search(t) and not _PART_ONLY.search(t) and not _OLD.search(t) and not re.search(r'\?|؟|\bden(?:y|ies|ied)\b|\bif\b|لا صحة|ينفي|نفي', t, re.I):
            return QLAYAAT_OUT, _cause(t, summary), {}
    if _QL_FLYING.search(t) and not _NOT_NOW.search(t) and not _QL_LATER.search(t) and not _OLD.search(t):
        return QLAYAAT_FLIGHTS, '', {}
    return None, '', {}


def read(headline, summary='', year=None, outlet='', when=None):
    """Every fact that one headline gives: a list of (thread, cause, more). A headline that
    does not name Qlayaat is read by classify() alone."""
    head = _DIACRITICS.sub('', str(headline or ''))
    summary = str(summary or '')
    if not _names(head)[0] and re.search(_TRIPOLI, head, re.I) and not _LIBYA.search(head + ' ' + summary) \
            and (_BEIRUT.search(head + ' ' + summary[:400]) or LOCAL_OUTLET.search(str(outlet or ''))):
        head = re.sub(_TRIPOLI, 'Qlayaat airport', head, flags=re.I)
    if not _names(head)[0] and not _BOTH.search(head):
        found = [classify(headline, summary, year, outlet, when)]
    else:
        beirut, qlayaat = _split(head)
        about_both = '' if _names(summary)[0] else summary
        found = [classify(beirut, about_both, year, outlet, when) if beirut else (None, '', {}), _classify_qlayaat(qlayaat, summary, year, when, bool(_BOTH.search(head)))]
    return [f for f in found if f[0]]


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


def _day_named(headline, when):
    """Midnight in Beirut (as UTC) of the weekday that the headline names, today or in the six
    days before: "suspends Sunday flights", printed or re-dated on Monday, is Sunday. Else None."""
    midnight = (when.astimezone(timezone.utc) + BEIRUT_WINTER).replace(hour=0, minute=0, second=0, microsecond=0) - BEIRUT_WINTER
    for n, rx in enumerate(_DAYS):
        m = rx.search(headline)
        if m and not _SINCE.search(headline[:m.start()]):
            return midnight - timedelta(days=((when.astimezone(timezone.utc) + BEIRUT_WINTER).weekday() - n) % 7)
    return None


def _names_start(headline, when):
    """The start (UTC ISO) of a closure of that same day or an earlier one, when the headline
    names its hours or says "morning": "suspends flights Sunday morning", printed on Sunday.
    A day before the report starts the closure too ("Sunday flights", printed on Monday). Else ''."""
    if not when:
        return ''
    when = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
    hours, day = _hours_named(headline), _day_named(headline, when)
    today = (when.astimezone(timezone.utc) + BEIRUT_WINTER).replace(hour=0, minute=0, second=0, microsecond=0) - BEIRUT_WINTER
    if not (hours or re.search(r"\bmorning\b|\bmatin\b|صباح|בוקר", headline, re.I)):
        return day.isoformat() if day and day < today else ''
    return ((day or today) + timedelta(hours=hours[0] if hours else 6)).isoformat()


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


def _own(item):
    """True when the date of this report is the outlet's own, not Google's."""
    if 'own' in item:
        return bool(item['own'])
    try:
        return own_date(item.get('url'), datetime.strptime(_when(item), '%Y%m%d%H%M%S').replace(tzinfo=timezone.utc))
    except ValueError:                 # no date at all
        return False


def _own_rooms(reports, telegram=False):
    """The newsrooms whose report has the outlet's own link and date."""
    return {_newsroom(o) for o, i in reports.items() if _own(i) and (telegram or not _telegram(o, i))}


def _sets(reports, own=1, telegram=False):
    """Two outlets, and `own` of them with their own link and date: enough to set L5."""
    return _confirmed(reports) and len(_own_rooms(reports, telegram)) >= own


def _wait_for_own(reports, reason, own=1):
    """Two outlets report it, but only Google gives the dates."""
    missing = own - len(_own_rooms(reports))
    return ('%s report this: %s Google News gives the date%s, and it can give an old story a new date. The level waits for %s.'
            % (_two_names(reports), reason, '' if missing < own else 's',
               "one more report with the outlet's own link" if missing < own else "a report with the outlet's own link" if own == 1
               else "%d reports with the outlets' own links" % missing))


def _after(reports, over):
    """Drop reports from before two outlets said that it is over."""
    if not _confirmed(over):
        return reports, ''
    cut = sorted((_when(i) for i in over.values()), reverse=True)[1]
    return {o: i for o, i in reports.items() if _when(i) > cut}, cut


# "Beirut airport says flights have resumed", "civil aviation announces ...": the airport itself says it.
_ITSELF = _rx(r"\b(?:airport|civil aviation)(?:\s+(?:authority|authorities|directorate|management|administration|chief|head|director|officials?)){0,2}(?:\s*:|\s+(?:says?|said|announce[sd]?|confirm(?:s|ed)?|declare[sd]?)\b)"
              r"|,\s*(?:airport|civil aviation)(?:\s+(?:authority|authorities|directorate|management|administration|chief|head|director|officials?))*\s+(?:says?|announces?|confirms?)\b"
              r"|(?:مطار(?:\s+رفيق\s+الحريري)?(?:\s+الدولي)?(?:\s+(?:في\s+)?بيروت)?|الطيران\s+المدني|إدارة\s+المطار)\s*(?::|(?:ي|ت)?علن(?:ت)?(?!\w)|أعلن(?:ت)?(?!\w)|(?:ي|ت)ؤكد(?!\w))"
              r"|(?:أعلن(?:ت)?|(?:ي|ت)علن)\s+(?:(?:المديرية\s+العامة\s+لل|هيئة\s+ال|رئيس\s+|إدارة\s+)?(?:طيران\s+المدني|مطار))")


def _reopened(opened):
    """The time after which Beirut airport counts as open again, or '': two outlets report that
    flights resumed, or one outlet, with its own link and date, reports that the airport or
    civil aviation says so. Reports with the outlets' own dates go before Google's dates."""
    own = {o: i for o, i in opened.items() if _own(i)}
    cuts = [_when(i) for o, i in own.items() if not _telegram(o, i) and _ITSELF.search(str(i.get('title') or ''))]
    told = own if _confirmed(own) else opened
    return max(cuts + ([_after({}, told)[1]] if _confirmed(told) else []), default='')


# The report itself says that this is another closure, not the one that ended.
_AGAIN = _rx(r"\b(?:again|once more|second (?:time|day|closure)|third (?:time|day|closure)|re-?clos\w+|new (?:closure|protests?|blockade|sit-?in|shutdown)|days? after (?:it )?reopening|re-?suspends?)\b"
             r"|(?<!\w)(?:مجدد\S*|مرة (?:أخرى|ثانية|جديدة)|من جديد|ثاني(?:ة)?)(?!\w)|שוב|\bà nouveau\b|\bde nouveau\b")
QUIET_HOURS = 12


def _is_new(item, resumed):
    """True when a closure report from after the reopening is about a closure after it. Dec 28 2026:
    stories of the Dec 27 closure were still printed, or given a new date by Google, a day after flights resumed."""
    began, title = _began(item), str(item.get('title') or '')
    at = datetime.strptime(_when(item), '%Y%m%d%H%M%S').replace(tzinfo=timezone.utc)
    if began:
        return _digits(began) > resumed and (_own(item) or _day_named(title, at) is not None)
    if _AGAIN.search(title):
        return True
    named = _day_named(title, at)      # "suspends flights Monday", printed on Monday, and flights resumed on Sunday
    if named and _day(named.isoformat()) > _day(_iso(resumed)):
        return True
    return _own(item) and says_now(title)


# "Beirut airport suspends flights as Israeli strike kills Hezbollah chief" (Dec 27): the strike was elsewhere.
_STRUCK_ELSEWHERE = _rx(r"\b(?:kill\w*|assassinat\w*|chief|commander|military leader)\b|اغتيال|مقتل|قائد")


def _new_cause(item, causes):
    """True when the report gives a cause that the closure that ended did not have: a strike, fog, a crash."""
    cause = item.get('cause')
    return bool(causes and cause and cause not in causes and not _began(item)
                and not (cause == 'israeli_strike' and _STRUCK_ELSEWHERE.search(str(item.get('title') or ''))))


def _near(reports, hours=QUIET_HOURS):
    """The reports within `hours` of the newest one. Reports of one event stand close together."""
    if not reports:
        return {}
    cut = _digits((datetime.fromisoformat(_iso(max(_when(i) for i in reports.values()))) - timedelta(hours=hours)).isoformat())
    return {o: i for o, i in reports.items() if _when(i) >= cut}


# "For six hours": a closure with a set length. Printed after the reopening, it is the old one.
_FOR_HOURS = _rx(r"\b(?:for|after)\s+(?:\w+\s+)?(?:\d+|two|three|four|five|six|seven|eight|ten|twelve|several|a few)[ -]hours?\b|\b(?:six|\d+)-hour\b|لمدة\s+(?:\S+\s+)?ساعات|(?:ست|6)\s+ساعات")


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
    """The start that a stop report names. Its headline is read again, because versions before
    2.2.0 took the day of the report, also when the headline named an earlier day."""
    if not item.get('pub'):
        return item.get('began') or ''
    at = datetime.strptime(_when(item), '%Y%m%d%H%M%S')
    return _names_start(str(item.get('title') or ''), at) or item.get('began') or ''


_WELL_KNOWN = _rx(r"reuters|\bap\b|associated press|\bafp\b|\bbbc\b|\bcnn\b|jazeera|الجزيرة|anadolu|الأناضول|naharnet|orient|gulf ?news|the national|times of israel|arab news|france ?24|sky ?news|سكاي نيوز|"
                  r"العربية|arabiya|nna\b|الوكالة الوطنية|mtv|lbc|annahar|an-nahar|النهار|المدن|almodon|سانا|\bsana\b")


def _two_names(reports):
    """Two of the outlets, one name for each newsroom. Well-known news outlets go first."""
    names, seen = [], set()
    for o, i in sorted(reports.items(), key=lambda r: (_telegram(*r), not _WELL_KNOWN.search('%s %s' % (r[0], r[1].get('outlet_name'))), r[0])):
        if _newsroom(o) not in seen:
            seen.add(_newsroom(o))
            names.append(str(i.get('outlet_name') or o))
    return ' and '.join(names[:2])


def _resumed_line(opened, resumed, started):
    """'Flights at Beirut airport resumed on Sunday, December 27.', and who reports it. The day is
    that of the first report after the closure started: later ones only repeat it."""
    since = max((x for x in started if x <= resumed), default='') or _digits((datetime.fromisoformat(_iso(resumed)) - timedelta(days=2)).isoformat())
    told = {o: i for o, i in opened.items() if _when(i) >= since}
    day = datetime.fromisoformat(_iso(min(_when(i) for i in told.values()))) + BEIRUT_WINTER
    names = _two_names(told)
    return 'Flights at Beirut airport resumed on %s %d. %s report%s this.' % (day.strftime('%A, %B'), day.day, names, '' if ' and ' in names else 's that the airport says')


def _rows(reports, most=6):
    return [{'title': i.get('title', ''), 'url': i.get('url', ''), 'published': i.get('pub', ''), 'source': i.get('outlet_name') or o}
            for o, i in reports][:most]


def _sorted(reports):
    return sorted(reports.items(), key=lambda r: (_telegram(*r), r[0]))


def _one_says(reports, reason):
    names = sorted(str(i.get('outlet_name') or o) for o, i in reports.items())[:3]
    return '%s report%s this: %s A second outlet is needed%s.' % (
        ', '.join(names), 's' if len(names) == 1 else '', reason,
        '' if len(reports) == 1 or not all(_telegram(o, i) for o, i in reports.items()) else ', and it cannot be a Telegram channel')


def _qlayaat(week_ev, now):
    """(reports that Qlayaat cannot operate now, outlets that report flights there this week)."""
    out = _reports(week_ev, QLAYAAT_OUT)
    opened, flying = _reports(week_ev, QLAYAAT_OPEN), _reports(week_ev, QLAYAAT_FLIGHTS)
    out, _ = _after(out, opened)
    if _confirmed(flying):             # a flight is often reported some hours after it lands
        cut = sorted((_when(i) for i in flying.values()), reverse=True)[1]
        cut = _digits((datetime.fromisoformat(_iso(cut)) - timedelta(hours=6)).isoformat())
        out = {o: i for o, i in out.items() if _when(i) > cut}
    since = _digits((now - timedelta(days=QLAYAAT_DAYS)).isoformat())
    return {o: i for o, i in out.items() if _when(i) >= since}, dict(flying, **opened)


QLAYAAT_DAYS = 2
_NOT_OURS = {name: words for name, words in _CAUSE_WORDS.items() if name != 'israeli_strike'}     # not the blockade, not the conflict
STAYS_L4 = 'That alone is L4. The airports bring L5 only when Qlayaat airport in the north is out too.'


def state(week_ev, now=None):
    """{'on', 'level', 'event', 'short', 'reason', 'cause', 'comes_down', 'outlets', 'reports',
    'waiting', 'waiting_reports', 'other_cause', 'airport_note', 'beirut', 'qlayaat'} from the
    week's kept reports. `on` is L5. `level` is 5, 4 (Beirut is out, Qlayaat works) or 0.
    `l4_line` says why Beirut alone is L4. `airport_note` names what does not set L5. `waiting` names what L5 still needs."""
    week_ev = week_ev or {}
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    out = {'on': False, 'level': 0, 'event': '', 'short': '', 'reason': '', 'cause': '', 'comes_down': '', 'outlets': [], 'reports': [],
           'waiting': '', 'waiting_reports': [], 'other_cause': '', 'airport_note': '', 'l4_line': '', 'resumed_line': '', 'unsure_line': '', 'beirut': 'open', 'qlayaat': 'open', 'version': __version__}
    day_ago = _digits((now - timedelta(days=1)).isoformat())
    told_stopped, opened = _reports(week_ev, AIRPORT), _reports(week_ev, AIRPORT_OPEN)
    # An older closure never wins over a newer reopening. Of the reports printed after flights
    # resumed, only those about a new closure count.
    stopped, resumed = told_stopped, _reopened(opened)
    dated = [_when(i) for i in opened.values() if _own(i)]          # Google can give the reopening a new date too
    last_open = max(dated or [_when(i) for i in opened.values()], default='')
    if resumed:
        ended = [i for i in list(told_stopped.values()) + list(_reports(week_ev, AIRPORT_PLANNED).values())
                 if _when(i) <= resumed or _began(i) and _digits(_began(i)) <= resumed]
        causes = {i['cause'] for i in ended if i.get('cause') and i['cause'][:2] != '20'}
        late = {o: i for o, i in told_stopped.items() if _when(i) > resumed}
        stopped = {o: i for o, i in late.items() if _is_new(i, resumed)}
        # Plain reports ("Beirut airport closed") count from 12 hours after the last news of the
        # reopening, and only from two outlets with their own links and dates.
        quiet = _digits((datetime.fromisoformat(_iso(last_open)) + timedelta(hours=QUIET_HOURS)).isoformat())
        plain = {o: i for o, i in late.items() if _own(i) and not _began(i) and _when(i) >= quiet}
        if not stopped and _confirmed(_near(plain)):
            stopped = _near(plain)
        if stopped:                    # one report of a new closure: those printed after it, that name no other day, support it
            first = min(_when(i) for i in stopped.values())
            stopped.update({o: i for o, i in late.items() if _when(i) >= first and not _began(i)})
        # Another cause than the closure that ended counts from two outlets, also when Google gives
        # the date. The late stories of the old closure do not support it.
        other_story = _near({o: i for o, i in late.items() if _new_cause(i, causes)})
        stopped = other_story if _confirmed(other_story) else dict(stopped, **other_story)
        # Two outlets report a closure, and nothing tells whether it is the old one: never silent.
        unsure = _near({o: i for o, i in late.items() if _when(i) >= max(last_open, day_ago) and not _began(i) and not _FOR_HOURS.search(str(i.get('title') or ''))})
        if not _confirmed(stopped) and _confirmed(unsure):
            stopped = {}
            out['unsure_line'] = ('%s report that Beirut airport stopped all flights. Flights had resumed after an earlier closure, '
                                  'and this page cannot tell yet whether this is a new closure.' % _two_names(unsure))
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
    other = [c for c in cause_of.values() if c in _NOT_OURS]
    ql_out, ql_flying = _qlayaat(week_ev, now)
    ql = _confirmed(ql_out)
    ql_reason = 'Qlayaat airport in the north cannot operate' + _because(list(ql_out.values()))
    if other and not {'protest', 'israeli_strike'} & set(cause_of.values()):          # a different story: named, not scored
        if _confirmed(stopped):
            out['other_cause'] = 'Beirut airport stopped flights because of %s. That does not set this level%s.' % (
                _NOT_OURS[max(sorted(set(other)), key=other.count)], ', also with Qlayaat airport out' if ql else '')
        stopped = {}
    else:
        stopped = {o: i for o, i in stopped.items() if cause_of[o] not in _NOT_OURS}
    told = list(stopped.values()) + [i for o in stopped for i in running.get(o, []) if i.get('cause') not in _NOT_OURS]
    armed, _ = _after(_reports(week_ev, ARMED), _reports(week_ev, ARMED_OVER))
    # Blocked roads count for a day, and only from reports after the road or the airport opened again.
    roads = {o: i for o, i in _reports(week_ev, AIRPORT_ROAD).items() if _when(i) >= day_ago}
    if resumed:
        late = {o: i for o, i in roads.items() if _when(i) > resumed}
        first = min([_when(i) for i in late.values() if _own(i) or _AGAIN.search(str(i.get('title') or ''))], default='')
        roads = {o: i for o, i in late.items() if first and _when(i) >= first}
    roads, _ = _after(roads, _reports(week_ev, ROAD_OPEN))
    how = _who(roads.values())
    blocked = ('Protesters who back Hizballah block the roads to Beirut airport.' if 'hizballah' in how
               else 'Protesters block the roads to Beirut airport.' if 'people' in how else 'The roads to Beirut airport are blocked.')
    fully = {o: i for o, i in roads.items() if not i.get('partial')}
    # 1. Is Beirut airport out?
    if _confirmed(stopped):
        beirut, b_reports, b_reason = 'stopped', stopped, 'Beirut airport has stopped all flights' + _because(told)
    elif _confirmed(fully) and not out['other_cause']:
        beirut, b_reports, b_reason = 'blocked', fully, blocked
    else:
        beirut, b_reports, b_reason = 'open', {}, ''
    out.update(beirut=beirut, qlayaat='out' if ql else 'open')
    # 2. L5: armed members against the army, or both airports out.
    if _sets(armed):
        rows = _sorted(armed)
        out.update(on=True, level=LEVEL, event='armed_hizballah_vs_army', short='Armed Hizballah members are fighting the Lebanese army',
                   reason='Armed Hizballah members are fighting the Lebanese army.',
                   comes_down='The level comes down when two outlets report that the fighting ended.')
    elif b_reports and ql and _sets(b_reports, telegram=True):
        rows = [r for pair in zip(_sorted(b_reports)[:3], _sorted(ql_out)[:3]) for r in pair]
        out.update(on=True, level=LEVEL, event='both_airports_out', short='Both airports in Lebanon are out',
                   reason='Both airports in Lebanon are out. %s %s' % (b_reason, ql_reason), cause=_main_cause(told or list(b_reports.values())),
                   comes_down='The level comes down when two outlets report that either airport works again.')
    if out['on']:
        out.update(evidence_grade='corroborated', outlets=list(dict.fromkeys(str(i.get('outlet_name') or o) for o, i in rows)), reports=_rows(rows))
        return out
    # 3. L4: Beirut is out, Qlayaat works. Say so, and what L5 still needs.
    if b_reports:
        out['level'], out['l4_line'] = 4, '%s %s' % (b_reason, STAYS_L4)
        out['cause'] = _main_cause(told or list(b_reports.values()))
        if ql:                         # both are out, but Google alone dates the reports about Beirut
            out['waiting'] = '%s %s' % (ql_reason, _wait_for_own(b_reports, b_reason))
            out['waiting_reports'] = _rows(_sorted(b_reports))
        elif ql_out:
            out['waiting'] = '%s %s' % (b_reason, _one_says(ql_out, ql_reason))
            out['waiting_reports'] = _rows(_sorted(ql_out))
        else:
            out['airport_note'] = '%s %s %s' % (b_reason, STAYS_L4, '%s report flights at Qlayaat this week.' % _two_names(ql_flying)
                                                if _confirmed(ql_flying) else 'No two outlets report that Qlayaat is out.')
    elif stopped and not armed:
        line = _one_says(stopped, 'Beirut airport has stopped all flights' + _because(told))
        if ql:
            out.update(waiting='%s %s' % (ql_reason, line), waiting_reports=_rows(_sorted(stopped)))
        else:
            out['airport_note'] = line
    if armed and not out['waiting']:
        out['waiting'] = (_wait_for_own if _confirmed(armed) else _one_says)(armed, 'Armed Hizballah members are fighting the Lebanese army.')
        out['waiting_reports'] = _rows(_sorted(armed))
    # 4. A closure of Beirut that is announced.
    ahead = [plans[d] for d in sorted(plans) if _digits(plans[d]['starts'][0]) > _digits(now.isoformat())]
    if resumed:                        # "closes tomorrow", re-dated by Google, is about the closure that ended
        ahead = [p for p in ahead if any(_own(i) or any(rx.search(str(i.get('title') or '')) for rx in _DAYS) for i in p['items'])]
        undated = [i for i in undated if _when(i) > resumed and _own(i)]
    undated = [i for i in undated if _when(i) >= day_ago]
    if undated:                        # announced, and no report gives the day
        ahead.append({'starts': [], 'hours': None, 'items': undated})
    ours = [plan for plan in ahead if _main_cause(plan['items']) not in _NOT_OURS]
    if ours and not out['waiting']:
        if ql:
            out['waiting'] = '%s %s The level goes up to L5 once flights stop at Beirut and two outlets report it.' % (_plan_line(ours[0]), ql_reason)
        elif not b_reports:
            out['airport_note'] = _plan_line(ours[0]) + ' ' + STAYS_L4
    elif ahead and not out['airport_note'] and not out['waiting']:
        out['airport_note'] = _plan_line(ahead[0]) + ' That does not set this level.'
    begun = [p for p in plans.values() if _main_cause(p['items']) not in _NOT_OURS and datetime.fromisoformat(p['starts'][0]) <= now
             < (datetime.fromisoformat(p['hours'][1]) if p['hours'] else datetime.fromisoformat(p['starts'][0]) + timedelta(days=1))]
    if begun and not stopped and not out['waiting'] and not out['other_cause'] and not resumed:
        out['airport_note'] = (_plan_line(begun[0], 'was due to stop') + ' No two outlets report yet that flights have stopped. ' + out['airport_note']).strip()
    # 5. Flights are back: say so.
    if resumed and last_open >= day_ago and (len(told_stopped) > len(stopped) or any(_digits(p['starts'][0]) <= resumed for p in plans.values())):
        line = out['resumed_line'] = _resumed_line(opened, resumed, [_digits(x) for x in starts + [_began(i) for i in told_stopped.values()] if x])
        if out['waiting']:
            out['waiting'] = line + ' ' + out['waiting']
        else:
            out['airport_note'] = (line + ' ' + out['airport_note']).strip()
    if out['unsure_line'] and not out['on'] and not b_reports:
        if out['resumed_line']:        # the line before has just said that flights resumed
            out['unsure_line'] = '%s report a stop of all flights after that. This page cannot tell yet whether this is a new closure.' % _two_names(unsure)
        out['resumed_line'] = (out['resumed_line'] + ' ' + out['unsure_line']).strip()          # for the level line
        if ql and not armed:           # Qlayaat is out, so this decides L5
            out['waiting'] = '%s %s The level goes up to L5 when two outlets report a new closure.' % (ql_reason, out['resumed_line'])
            out['waiting_reports'], out['airport_note'] = _rows(_sorted(unsure)), ''
        elif out['waiting']:
            out['waiting'] += ' ' + out['unsure_line']
        else:
            out['airport_note'] = (out['airport_note'] + ' ' + out['unsure_line']).strip()
    if ql and not b_reports and not out['airport_note'] and not out['waiting'] and not out['other_cause']:
        out['airport_note'] = ql_reason + ' Beirut airport works, so this does not change the level.'
    return out
