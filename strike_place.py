"""
strike_place.py -- a strike in Gaza is not a strike in Lebanon, also when the headline names both.
v1.0.0 (Dec 30 2026)

On Dec 28 2026 the Lebanon page named this headline as a source for strikes in Lebanon:
    Protests in Beirut intensify and Israeli strikes kill 3 in Gaza, and other Mideast news
The headline names Beirut and it names an Israeli strike. The strike is in Gaza.

without_elsewhere(head) returns the headline without those statements, so "Protests in Beirut" stays.
elsewhere_only(head) is True when every strike in the headline is tied to a place outside Lebanon.
The headline is cut into statements. In a statement with a strike word, the first place after the
strike is where it happened: "strikes on Gaza draw protests in Beirut" is Gaza. A second place
counts when it only continues the list: "strikes in Gaza and south Lebanon", "3 in Gaza, 2 in
Lebanon". With no place after the strike, the place before it counts: "Beirut hit by strike".
A strike with no place, or a headline that names no other place, is never rejected here.
English, Arabic, Hebrew and French. No network.
"""
import re

__version__ = '1.0.1'      # Dec 31 2026: more Lebanese towns


def _rx(*p):
    return re.compile('|'.join(p), re.I)


# Places only. "Iran-backed", "Iranian" and "Syrian" say who, not where.
_AWAY = (r"\b(?:gaza(?: strip| city)?|rafah|khan you?nis|jabalia|nuseirat|deir (?:al|el)-?balah|beit (?:lahia|hanoun)|west bank|jenin|tulkare?m|nablus|hebron|ramallah|cisjordanie|"
         r"syria|syrie|damascus|damas|aleppo|homs|quneitra|daraa|dara'a|s[uw]w?ay?da|golan|iran|tehran|t[ée]h[ée]ran|isfahan|natanz|fordow|yemen|y[ée]men|sana'?a|hodeidah|iraq|irak|baghdad|qatar|doha)\b"
         r"(?!\s?-\s?(?:backed|aligned|linked|style|like|led|run|bound|based))(?!['’]s?\s+(?:war|truce|ceasefire))(?!\s+(?:war|truce|ceasefire|deal|talks))"
         r"|(?<![ء-ي])[وفبل]?(?:قطاع\s+)?(?:غزة|رفح|خان\s?يونس|جباليا|النصيرات|دير\s+البلح|الضفة(?:\s+الغربية)?|جنين|طولكرم|نابلس|الخليل|سوريا|سورية|دمشق|حلب|حمص|القنيطرة|درعا|السويداء|الجولان|إيران|ايران|طهران|أصفهان|اليمن|صنعاء|الحديدة|العراق|بغداد|قطر|الدوحة)(?![ء-ي])"
         r"|(?<![א-ת])[בלומ]{0,2}(?:עזה|רפיח|חאן יונס|ג['׳]?באליה|הגדה|ג['׳]?נין|טולכרם|שכם|סוריה|דמשק|הגולן|איראן|טהרן|תימן|צנעא|עיראק|בגדד|קטאר)(?![א-ת])")
_LEB = (r"\b(?:lebanon|liban|beirut|beyrouth|dah(?:i|y)\w*|haret hreik|be[kq]aa|bekka|biqa|nabati\w+|tyre|sidon|saida|baalbek|hermel|marjayoun|bint jbeil|khiam|naqoura|litani|jezzine|hasbaya|shebaa|kfar ?chouba|"
        r"aitaroun|aita al-shaab|zahle|akkar|jbeil|aley|chouf|tripoli|choueifat|khaldeh|jounieh|byblos|batroun|zgharta|arsal|qana|minieh|chtaura)\b"
        r"|(?<![ء-ي])[وفبل]{0,2}(?:لبنان|بيروت|الضاحية|البقاع|النبطية|صيدا|صور|بعلبك|الهرمل|مرجعيون|بنت جبيل|الخيام|الناقورة|الليطاني|جزين|حاصبيا|شبعا|عاليه|الشوف|طرابلس|عكار|زحلة|الشويفات|خلدة|جبيل|جونية|البترون|زغرتا|عرسال)(?![ء-ي])|للبنان|الجنوب اللبناني"
        r"|(?<![א-ת])[בלומה]{0,2}(?:לבנון|ביירות|דאחי\S*|בקאע|נבטי\S*|צידון|בעלבכ|ליטני|טריפולי)(?![א-ת])")
_HEZ = r"hezbollah|hizballah|hizbullah|hezballah|hizbollah|(?:ال|ل)?حزب\s*الله|חיזבאללה|חזבאללה"
_ISRAEL_RX = _rx(r"\bisrael\w*|\bidf\b|إسرائيل|اسرائيل|الاحتلال|العدو|ישראל|צה[\"״]?ל")
_AWAY_RX, _LEB_RX, _HEZ_RX = _rx(_AWAY), _rx(_LEB), _rx(_HEZ)
_PLACE_RX = re.compile(r"(?P<leb>%s)|(?P<away>%s)" % (_LEB, _AWAY), re.I)
_STRIKE_RX = _rx(
    r"\b(?:(?:air ?|drone )?(?:strikes?|raids?)|airstrikes?|struck|striking|hits?|hitting|bomb(?:s|ed|ing|ings|ardments?)?|shell(?:s|ed|ing)|pound(?:s|ed|ing)?|attack(?:s|ed|ing)?|target(?:s|ed|ing)?|kill(?:s|ed|ing)?|"
    r"frappes?|frapp[ée]\w*|raids?|bombarde\w*)\b",
    r"غارة|غارات|قصف|(?:ي|ت)قصف|(?:ي|ت)?ستهد[اف]+|استهد[اف]+|(?:ي|ت)?ضرب(?:ة|ات)?|مقتل|(?:ي|ت)?قتل|شهداء|شهيد", r"תקיפ\S*|תקפ\S*|תקף|הפציצ\S*|הפצצ\S*|הותקפ\S*|נהרג\S*|הרוג\S*")
# Between two places of one list: "Gaza, southern Lebanon", "Gaza and 3 in Lebanon", "Gaza, Hezbollah targets in Lebanon".
_GO_ON = (r"(?:\s*(?:,|،|/|-|–|&|\+)?\s*(?:and|et|و|ו|as well as|then|also|too|plus|\d+|one|two|three|four|five|six|several|dozens?|more|another|others?|people|in|on|at|near|across|the|both|"
          r"south(?:ern)?|north(?:ern)?|east(?:ern)?|west(?:ern)?|central|kill(?:s|ed|ing)?|wound(?:s|ed|ing)?|injur(?:es|ed|ing)|hit(?:s|ting)?|strikes?|struck|bombs?|targets?|sites?|positions?|"
          r"hezbollah|hizballah|hizbullah|hamas|commanders?|chief|leaders?|members?|operatives?|fighters?|militants?|officials?|dead|"
          r"في|على|جنوب(?:ي)?|شمال|شرق|غرب|إلى|آخر(?:ين|ون)?|وفي|وجنوب|ב?דרום|ב?צפון|ו?ב?דרום))*\s*(?:,|،|/|-|–)?\s*(?:and|et|و|ו)?\s*")
_GO_ON_RX = re.compile(_GO_ON + r"\Z", re.I)
# A new statement starts here. "and" and a comma start one only when no list goes on.
_CUT = _rx(r"\s*[;؛|•]\s*|\s*(?<!\d):\s+|\s+[–—-]\s+|(?<=[.!?؟])\s+",
           r"\s+(?=(?:as|while|after|amid|but|despite|when|before|following|hours|days|alors que|après|tandis que)\s)", r"\s+(?=(?:فيما|بينما|بعد|وسط|تزامنا|بالتزامن|رغم|عقب|إثر)\s)", r"\s+(?=(?:בזמן|בעוד|לאחר|אחרי|על רקע)\s)")
_SOFT = re.compile(r"\s*[,،]\s+|\s+(?:and|et)\s+|\s+(?=و[ء-ي]{3,})", re.I)


def _statements(head):
    for part in _CUT.split(head):
        out, last = [], 0
        for m in _SOFT.finditer(part):
            nxt = _PLACE_RX.search(part, m.end())
            before = _PLACE_RX.search(part, last, m.start())
            if before and nxt and _GO_ON_RX.match(part[m.start():nxt.start()]):
                continue                       # "in Gaza and 3 in Lebanon": the list goes on
            out.append(part[last:m.start()])
            last = m.end()
        yield from out + [part[last:]]


def _where(part):
    """'leb', 'away' or '' for the strike in one statement. '' when it names no place or has no strike."""
    s = _STRIKE_RX.search(part)
    # "Hezbollah attacks Israel in support of Gaza" is Hizballah's own act. It is not read here.
    if not s or (_HEZ_RX.search(part, 0, s.start()) and not _ISRAEL_RX.search(part, 0, s.end())):
        return ''
    after = list(_PLACE_RX.finditer(part, s.end()))
    if after:
        if after[0].group('leb'):
            return 'leb'
        for one, two in zip(after, after[1:]):
            if not _GO_ON_RX.match(part[one.end():two.start()]):
                break
            if two.group('leb'):
                return 'leb'
        return 'away'
    before = [m for m in _PLACE_RX.finditer(part, 0, s.start())]
    if before:
        return 'leb' if any(m.group('leb') for m in before) else 'away'
    return 'leb' if _HEZ_RX.search(part, s.end()) else ''


def without_elsewhere(text, head=None):
    """The text without its statements about strikes outside Lebanon, when the headline's strikes
    are all outside Lebanon. `head` is the headline when `text` holds the summary too."""
    text = str(text or '')
    if not elsewhere_only(text if head is None else head):
        return text
    return ' ; '.join(p.strip() for p in _statements(text) if p.strip() and _where(p) != 'away')


def in_lebanon(head):
    """The statements of the headline that tell of a strike in Lebanon, or on Hizballah with no place."""
    return [p.strip() for p in _statements(str(head or '')) if _where(p) == 'leb']


def elsewhere_only(head):
    """True when the headline's strikes are all outside Lebanon."""
    head = str(head or '')
    if not _AWAY_RX.search(head):
        return False
    found = [_where(p) for p in _statements(head)]
    return 'away' in found and 'leb' not in found
