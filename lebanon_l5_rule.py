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
  - Two different outlets, and at least one that is not a Telegram channel.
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
  - A closure with another cause (a storm, a cyberattack, a technical fault, an Israeli
    strike) is a different story. It does not set L5, and it is named as what it is.

HOW IT COMES DOWN
  Two outlets report that flights resumed (or that the fighting ended). Only reports
  newer than that count from then on. Otherwise the reports age out after 7 days.

classify(headline, ...) and state(week_evidence, now) use no network. The clock only words the watch line.
"""
import re
from datetime import datetime, timedelta, timezone

__version__ = '1.2.0'

LEVEL = 5
AIRPORT, AIRPORT_OPEN, ARMED, ARMED_OVER = 'l5:airport_stopped', 'l5:airport_open', 'l5:armed_vs_army', 'l5:fighting_over'
AIRPORT_PLANNED = 'l5:airport_planned'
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
    r"aegean|ryanair|easyjet|wizz|klm|delta|sunexpress|condor|flynas|saudia|royal jordanian|cyprus airways|compagnies?|compagnie)\b"
    r"|طيران|الميدل\s*إيست|لوفتهانزا|الخطوط|شرك(?:ة|ات)|חברת|חברות|לופטהנזה")
_NOT_NOW = _rx(
    r"\b(?:will(?! remain)|would|could|may|might|can|to (?:close|shut|suspend|halt|stop)|plans?|planned|planning|if|unless|threat\w*|vows?|warns?|warning|"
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


def _planned_start(text, when):
    """UTC start of the later day that `text` names, or None. `when`: publication time.
    A morning closure starts at 6 AM, anything else at midnight, Beirut time."""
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
            if 1 <= gap <= 3:          # a day further off is more often last week's
                ahead = gap
    hours = _hours_named(text)
    if ahead is None and hours:        # "from 6 AM to noon", written that evening: the next 6 AM
        ahead = 0 if local.hour < hours[0] else 1 if local.hour >= hours[1] else None
    if ahead is None:
        return None
    morning = re.search(r"\bmorning\b|\bmatin\b|صباح|בוקר", text, re.I)
    day = local.replace(hour=hours[0] if hours else 6 if morning else 0, minute=0, second=0, microsecond=0) + timedelta(days=ahead)
    return day - BEIRUT_WINTER


_CAUSES = (   # (name, words, how the page says it)
    ('israeli_strike', _rx(r"\b(?:israeli?|idf)\b(?=.{0,60}\b(?:strikes?|struck|raids?|bomb\w*|attacks?|hits?|missiles?)\b)|\b(?:air)?strikes?\b|\bairstrikes?\b|\bfrappes?\b|غارة|غارات|قصف|תקיפ|הפצצ"), 'an Israeli strike'),
    ('weather', _rx(r"\b(?:storms?|weather|winds?|fog|snow|floods?|flooding|rain|temp[êe]te|météo|brouillard)\b|عاصفة|الطقس|ضباب|أمطار|سيول|סופה|סערה|מזג האוויר|ערפל"), 'bad weather'),
    ('cyberattack', _rx(r"\b(?:cyber\w*|hack\w*|ransomware|piratage)\b|سيبراني|اختراق|قرصنة|סייבר"), 'a cyberattack'),
    ('technical', _rx(r"\b(?:power (?:cut|outage)|outage|technical|radar|it failure|runway (?:repair|maintenance|works?)|maintenance|crash|emergency landing|panne)\b|عطل|صيانة|انقطاع الكهرباء|תקלה"), 'a technical fault'),
    ('strike_action', _rx(r"\b(?:walkout|labou?r|workers['’]? strike|staff strike|controllers['’]? strike|strike by|general strike|union|gr[èe]ve)\b|إضراب|שביתה"), 'a labour strike'),
)
_AT_STREET = _rx(r"\b(?:protest\w*|sit-?ins?|demonstrat\w*|blockade\w*|road (?:closures?|blocks?)|roadblocks?|cut(?:ting)? roads?|manifest\w*)\b|اعتصام|احتجاج|متظاهر|قطع الطر|מחא|מפגינ")
_PROTEST = _rx(r"\b(?:protest\w*|sit-?ins?|supporters?|demonstrat\w*|blockade\w*|block(?:s|ed|ing)?|hezbollah|hizb\w+|manifest\w*|partisans|bloqu\w+)\b"
               r"|حزب الله|اعتصام|محتج|احتجاج|متظاهر|مناصر|أنصار|قطع|חיזבאללה|חזבאללה|מפגינ|מחא|חסימ|חסמ")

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
    """(thread, cause) for a headline, or (None, ''). `cause` is '' when none is given,
    'protest', or a name from _CAUSES when the closure is a different story. For an
    announced closure (AIRPORT_PLANNED) `cause` is its start, as a UTC ISO time."""
    summary = str(summary or '')
    for s in _sentences(headline):
        if _OLD.search(s) or any(year and int(y) != int(year) for y in _YEAR.findall(s)):
            continue
        t = _ROAD.sub(' ROAD ', s)
        has_airport = bool(_AIRPORT.search(t)) or (bool(re.search(r'\bairport\b|a[ée]roport|مطار|(?:שדה|נמל)\s+התעופה', t, re.I))
                                                   and bool(_BEIRUT.search(t) or _BEIRUT.search(summary[:400])
                                                            or LOCAL_OUTLET.search(str(outlet or ''))))
        if _OTHER_AIRPORT.search(t) and not re.search(r'beirut|hariri|beyrouth|بيروت|الحريري|ביירות', t, re.I):
            has_airport = False
        if has_airport and _OPEN.search(t) and not re.search(r"\b(?:will|when|until|not|no|to (?:reopen|resume)|set to|expected|due to reopen)\b|حتى|لن", t, re.I):
            return AIRPORT_OPEN, ''
        # Without the word airport, only "all flights to and from Beirut". "All flights from
        # Dubai to Beirut cancelled" is one route.
        all_flights = _BOTH_WAYS.search(t)
        shut = has_airport and _SHUT.search(t)
        if (has_airport or all_flights) and (shut or _CLOSED.search(t) or re.search(r'\bto (?:close|shut|suspend|halt)\b|\bwill (?:be closed|close|shut|suspend)\b|سيغلق|سيقفل', t, re.I)) \
                and not _TODAY.search(t) and not _DENIED.search(t) and not _NOT_AIRPORT.search(t) \
                and not _PART_ONLY.search(t) and (shut or not (_PARTIAL.search(t) or _ROUTE.search(t) or _AIRLINE.search(t))):
            start = _planned_start(s, when) or _planned_start('%s %s' % (str(headline or '')[:500], summary[:500]), when)
            if start:
                return AIRPORT_PLANNED, start.isoformat()
        if (has_airport or all_flights) and (shut or _CLOSED.search(t)) and not _NOT_NOW.search(t) and not _NOT_AIRPORT.search(t):
            if _PART_ONLY.search(t) or (not shut and (_PARTIAL.search(t) or _ROUTE.search(t) or _AIRLINE.search(t))):
                continue
            if re.search(r'\b(?:tomorrow|to close|will close|will be closed)\b|غدا|غداً|سيغلق|מחר', summary, re.I):
                continue
            cause = next((name for name, rx, _ in _CAUSES if rx.search(s)), '')
            if cause in ('', 'israeli_strike') and _AT_STREET.search(s):
                cause = 'protest'      # the strike in the headline is another event of that day
            return AIRPORT, cause or ('protest' if _PROTEST.search(s) else '')
        if _ARMED_RX.search(s) and not _ARMED_ELSEWHERE.search(s) and not _NOT_NOW.search(s):
            return ARMED, ''
        if _FIGHT_OVER.search(s) and re.search(_HEZ + r"|\blebanese army\b|حزب الله|חיזבאללה|חזבאללה", s, re.I) \
                and not _ARMED_ELSEWHERE.search(s) and not _NOT_NOW.search(s):
            return ARMED_OVER, ''
    return None, ''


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


def _confirmed(reports):
    return len(reports) >= 2 and any(not _telegram(o, i) for o, i in reports.items())


def _after(reports, over):
    """Drop reports from before two outlets said that it is over."""
    if not _confirmed(over):
        return reports, ''
    cut = sorted((_when(i) for i in over.values()), reverse=True)[1]
    return {o: i for o, i in reports.items() if _when(i) > cut}, cut


_CAUSE_WORDS = {name: words for name, _, words in _CAUSES}


def state(week_ev, now=None):
    """{'on', 'event', 'reason', 'comes_down', 'outlets', 'reports', 'waiting', 'other_cause'}
    from the week's kept reports. One event sets the level once, however many reports."""
    week_ev = week_ev or {}
    out = {'on': False, 'event': '', 'reason': '', 'comes_down': '', 'outlets': [], 'reports': [],
           'waiting': '', 'waiting_reports': [], 'other_cause': '', 'version': __version__}
    stopped, _ = _after(_reports(week_ev, AIRPORT), _reports(week_ev, AIRPORT_OPEN))
    # Reports from before an announced closure starts are about the announcement.
    starts = sorted(i['cause'] for i in _reports(week_ev, AIRPORT_PLANNED).values() if i.get('cause'))
    # "From 6 AM to noon", written that afternoon, looks like the next day. It is the same closure.
    starts = [s for s in starts if (datetime.fromisoformat(s) - timedelta(days=1)).isoformat() not in starts]
    held = [o for o, i in stopped.items() if not i.get('now') and _before_start(i, starts)]
    stopped = {o: i for o, i in stopped.items() if o not in held}
    armed, _ = _after(_reports(week_ev, ARMED), _reports(week_ev, ARMED_OVER))
    causes = [i.get('cause') or '' for i in stopped.values()]
    other = [c for c in causes if c in _CAUSE_WORDS]
    if other and 'protest' not in causes:          # a different story: named, not scored
        top = max(set(other), key=other.count)
        if _confirmed(stopped):
            out['other_cause'] = 'Beirut airport stopped flights because of %s. That does not set this level.' % _CAUSE_WORDS[top]
        stopped = {}
    else:
        stopped = {o: i for o, i in stopped.items() if (i.get('cause') or '') not in _CAUSE_WORDS}
    for event, reports, reason, down in (
            ('armed_hizballah_vs_army', armed, 'Armed Hizballah members are fighting the Lebanese army.',
             'The level comes down when two outlets report that the fighting ended.'),
            ('airport_stopped', stopped, 'Beirut airport has stopped all flights.',
             'The level comes down when two outlets report that flights resumed.')):
        if _confirmed(reports) and not out['on']:
            rows = sorted(reports.items(), key=lambda r: (_telegram(*r), r[0]))
            out.update(on=True, event=event, reason=reason, comes_down=down, evidence_grade='corroborated',
                       outlets=[str(i.get('outlet_name') or o) for o, i in rows],
                       reports=[{'title': i.get('title', ''), 'url': i.get('url', ''), 'published': i.get('pub', ''),
                                 'source': i.get('outlet_name') or o} for o, i in rows][:6])
        elif reports and not out['on'] and not out['waiting']:
            out['waiting_reports'] = [{'title': i.get('title', ''), 'url': i.get('url', ''), 'published': i.get('pub', ''),
                                       'source': i.get('outlet_name') or o} for o, i in sorted(reports.items())][:6]
            out['waiting'] = ('%s reports this: %s A second outlet is needed%s.'
                              % (', '.join(sorted(str(i.get('outlet_name') or o) for o, i in reports.items())[:3]), reason,
                                 '' if len(reports) == 1 else ', and it cannot be a Telegram channel'))
    ahead = [s for s in starts if _digits(s) > _digits((now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat())]
    if ahead and not out['on'] and not out['waiting']:
        begin = datetime.fromisoformat(ahead[0]) + BEIRUT_WINTER
        out['waiting'] = ('Beirut airport has announced that it will stop flights on %s. The level goes up once it starts and two outlets report it.'
                          % (begin.strftime('%A, %B ') + str(begin.day)))
    return out
