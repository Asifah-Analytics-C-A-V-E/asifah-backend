"""
lebanon_strike_map.py -- strikes and explosions in Lebanon, by area and by day, for a card with a map.
v1.0.0 (Jan 1 2027)

WHY
Israeli strikes reach the south, the Bekaa, the Beirut area and, since Dec 30 2026, Tripoli. The page told
them in separate lines. This card shows them together: where, when, what was hit and who says so.

WHAT IT READS
Headlines that the scan already has (English, Arabic, Hebrew). No new search, no paid call.
  strike       Israel hits something in Lebanon: from the air, with drones or with shells
  demolition   Israeli forces blow up buildings
  explosion    a blast with no proved cause, taken from the explosions card (lebanon_weapons_watch.py)

WHAT DOES NOT COUNT
  A denied or a possible strike. A funeral, a protest or a condemnation after a strike. A strike in Syria, Gaza
  or Tripoli in Libya. Israeli soldiers who are hit. Hizballah's own attacks. Old stories and year-end lists.
  A headline with no clear area goes in no area.

HOW IT COUNTS
  One entry is one area on one day, because headlines rarely give an exact spot. So the map colors an area and
  shows on how many days something was reported. It is a minimum, never a full count.
  The same strike stays in the news for days. A later headline starts a new day only when it tells of a strike
  as new: it is no "after the strike" story, and it names another place or comes more than 30 hours later.
  An entry needs two newsrooms, or one with its own link and date. Telegram alone is never enough.

LABELS
  confirmed          two newsrooms or more report it. What was hit can still be disputed.
  one source         one newsroom reports it, or all of them cite Lebanon's state news agency
  cause not proved   an explosion that nobody has explained

BY_HAND holds the days before this file existed, each read in a report that is linked. They leave after 30 days.

IT SETS NO LEVEL. read(), keep() and state() use no network and no storage.
"""
import re
from datetime import datetime, timedelta, timezone

import lebanon_l5_rule as _L5
import lebanon_north_watch as _NORTH
import strike_denials as _DENIALS
import strike_place as _PLACE

__version__ = '1.0.0'
DAYS = 30
STORE_KEY = 'rhetoric:lebanon:strike_map:month'
MOST_A_DAY = 12          # reports kept for one area and one day
NAMES = {'north': 'the north', 'beirut': 'Beirut and Mount Lebanon', 'bekaa': 'the Bekaa', 'south': 'the south'}
ORDER = ('north', 'beirut', 'bekaa', 'south')
LABELS = ('confirmed', 'one source', 'cause not proved')


def _rx(*p):
    return re.compile('|'.join(p), re.I)


# ── Where ───────────────────────────────────────────────────────────────
def _ar(*w):
    return r"(?<![ء-ي])[وفبل]{0,2}(?:%s)(?![ء-ي])" % '|'.join(w)


# (area, name on the page, words). A name of '' is the area with no town.
TOWNS = [(a, n, _rx(*p)) for a, n, p in (
    ('beirut', "Beirut's southern suburbs", (r"\b(?:south(?:ern)? beirut|beirut(?:['’]s)? (?:southern )?suburbs?|(?:southern )?suburbs? of beirut|southern suburbs?|dah?i(?:ye|ya|e|yye)h?|haret hreik|hay madi|ghobeiry|bir (?:al|el)-?abed)\b", _ar('الضاحية(?: الجنوبية)?', 'حارة حريك', 'حي ماضي', 'الغبيري', 'بئر العبد'), r"דאחי\S*")),
    ('beirut', 'south of Beirut', (r"\b(?:south of beirut|doh[ae]t (?:al|el)-?ho[su]s?s|dawhet (?:al|el)-?ho[su]s?s|khald[ae]h?|naameh|choueifat|aramoun|bchamoun|damour|jiyeh|barja)\b", _ar('جنوب بيروت', 'جنوبي بيروت', 'دوحة الحص', 'خلدة', 'الناعمة', 'الشويفات', 'عرمون', 'بشامون', 'الدامور', 'الجية', 'برجا'))),
    ('beirut', 'Mount Lebanon', (r"\b(?:mount lebanon|aley|chouf|jbeil|byblos|keserwan|metn|jounieh)\b", _ar('جبل لبنان', 'عاليه', 'الشوف', 'كسروان', 'المتن', 'جونية'), r"(?<![ء-ي])(?<!بنت )[وفب]?جبيل(?![ء-ي])")),
    ('beirut', 'near Beirut', (r"\b(?:near|outside|close to) beirut\b", _ar('قرب بيروت'))),
    ('beirut', 'Beirut', (r"\bbeirut\b|\bbeyrouth\b", _ar('بيروت'), r"ביירות")),
    ('north', 'Tripoli', (r"\btripoli\b|\bbed+awi\b", _ar('طرابلس', 'البداوي'), r"טריפולי")),
    ('north', 'Akkar', (r"\b(?:akkar|halba|abboudi?yeh?|arida|qlayaat|kleiat)\b", _ar('عكار', 'حلبا', 'العبودية', 'العريضة', 'القليعات'))),
    ('north', '', (r"\b(?:minieh|dann?i[yi]eh?|zgharta|koura|bsharr[ei]|batroun)\b|\bnorth(?:ern)?(?: of)? lebanon\b", _ar('المنية', 'الضنية', 'زغرتا', 'الكورة', 'بشري', 'البترون', r'شمال(?:ي)?\s+لبنان'), r"צפון לבנון")),
    ('bekaa', 'Nabi Chit', (r"\bnab[iy] (?:chit|sheet|shit|sheeth|sheith)\b", _ar('النبي شيت'))),
    ('bekaa', 'Janta', (r"\bjanta\b", _ar('جنتا'))),
    ('bekaa', 'Shaara', (r"\b(?:al-)?shaa?ra(?: heights| area)?\b", _ar('الشعرة', 'جرود الشعرة'))),
    ('bekaa', 'Shmustar', (r"\bsh[ae]?m[ui]star\b|\bchmi?star\b", _ar('شمسطار'))),
    ('bekaa', 'Baalbek', (r"\bbaalbec?k\b", _ar('بعلبك'), r"בעלבכ")),
    ('bekaa', 'Hermel', (r"\bhermel\b", _ar('الهرمل'))),
    ('bekaa', 'Zahle', (r"\bzahl[eé]h?\b", _ar('زحلة'))),
    ('bekaa', 'Brital', (r"\bbr?ital\b", _ar('بريتال'))),
    ('bekaa', 'Sohmor', (r"\bs[ou]hmor\b", _ar('سحمر'))),
    ('bekaa', 'Yohmor', (r"\byohmor\b(?= in (?:the )?(?:west(?:ern)? )?be[kq]aa)",)),
    ('bekaa', '', (r"\bbe[kq]aa\b|\bbekka\b|\bbiqa\b|\beast(?:ern)? lebanon\b|\blebanon['’]?s east\b|\banti-?lebanon\b", _ar('البقاع', 'السلسلة الشرقية', r'شرق(?:ي)?\s+لبنان'), r"בקאע|מזרח לבנון")),
    ('south', 'Nabatieh', (r"\bnabati\w+(?! (?:al|el)-?fawqa)\b", _ar('النبطية(?! الفوقا)'), r"נבטי\S*")),
    ('south', 'Nabatieh al-Fawqa', (r"\bnabati\w+ (?:al|el)-?fawqa\b", _ar('النبطية الفوقا'))),
    ('south', 'Khiam', (r"\b(?:al-)?khiam\b", _ar('الخيام(?! في)'), r"אל-?ח'?יאם")),
    ('south', 'Tyre', (r"(?-i:\b(?:Tyre|Sour)\b)(?! (?:burst|change|factory))", r"(?:(?<![ء-ي])(?:في|على|قرب|قضاء|مدينة|منطقة|محيط|صيدا و|و?النبطية و)\s*)صور(?![ء-ي])", r"(?<![א-ת])ב?צור(?![א-ת])")),
    ('south', 'Sidon', (r"\bsidon\b|\bsaida\b", _ar('صيدا'), r"צידון")),
    ('south', 'Bint Jbeil', (r"\bbint[ -]jbeil\b", _ar('بنت جبيل'), r"בינת ג")),
    ('south', 'Marjayoun', (r"\bmarj[ae]?youn\b", _ar('مرجعيون'))),
    ('south', 'Kfar Tibnit', (r"\bkfar ?t[ei]bnit\b", _ar('كفرتبنيت', 'كفر تبنيت'))),
    ('south', 'Shoukin', (r"\b(?:sh|ch)ou?kin\b", _ar('شوكين'))),
    ('south', 'Yohmor', (r"\byohmor\b", _ar('يحمر'))),
    ('south', 'Mayfadoun', (r"\bm[ae][iy]?fadoun\b", _ar('ميفدون'))),
    ('south', 'Zawtar', (r"\bzaw?tar\b", _ar('زوطر'))),
    ('south', 'Arnoun', (r"\barnoun\b", _ar('أرنون', 'ارنون'))),
    ('south', 'Mansouri', (r"(?:\b(?:on|in|at|near|hits?|towns? of|and)\s+|,\s*)(?:al-)?mansouri\b(?!,? (?:says?|said|the))", _ar('المنصوري'))),
    ('south', 'Majdal Zoun', (r"\bmajdal ?zoun\b", _ar('مجدل زون'))),
    ('south', 'Zibqin', (r"\bz[ei]bqine?\b", _ar('زبقين'))),
    ('south', 'Naqoura', (r"\bnaqoura\b", _ar('الناقورة'))),
    ('south', 'Aita al-Shaab', (r"\baita (?:al|el|ash)-?shaa?b\b", _ar('عيتا الشعب'))),
    ('south', 'Aitaroun', (r"\baitaroun\b", _ar('عيترون'))),
    ('south', 'Haddatha', (r"\bhadd?atha\b", _ar('حداثا'))),
    ('south', 'Beit Yahoun', (r"\bbeit yahoun\b", _ar('بيت ياحون'))),
    ('south', 'Baraachit', (r"\bbara+'?[as]?s?hit\b|\bbaraachit\b", _ar('برعشيت'))),
    ('south', 'Rab Thalathin', (r"\brobb? (?:el |al-)?thalathin\b|\brab(?:b)? (?:el |al-)?(?:thalathin|talateen)\b", _ar('رب ثلاثين', 'ربّ ثلاثين'))),
    ('south', 'Bani Hayyan', (r"\bbani hayy?an\b", _ar('بني حيان'))),
    ('south', 'Houla', (r"\bhoula\b", _ar('حولا'))),
    ('south', 'Qantara', (r"\b(?:al-)?qantara\b", _ar('القنطرة'))),
    ('south', 'Kfar Shouba', (r"\bkfar ?(?:sh|ch)ouba\b", _ar('كفرشوبا'))),
    ('south', 'Kfar Kila', (r"\bkfar ?kila\b", _ar('كفركلا'))),
    ('south', 'Shebaa', (r"\bsheba+\b|\bchebaa\b", _ar('شبعا'))),
    ('south', 'Jezzine', (r"\bjezzine\b", _ar('جزين'))),
    ('south', 'Hasbaya', (r"\bhasbaya\b", _ar('حاصبيا'))),
    ('south', 'Qana', (r"\bqana\b", _ar('قانا'))),
    ('south', 'Ain al-Hilweh', (r"\b[ea]in (?:al|el)-?hilweh?\b", _ar('عين الحلوة'))),
    ('south', 'Iqlim al-Tuffah', (r"\b[ie]qlim (?:al|el)-?(?:tuffah|toufah)\b", _ar('إقليم التفاح', 'اقليم التفاح'))),
    ('south', '', (r"\bsouth(?:ern|east\w*|west\w*)? ?(?:of )?lebanon\b|\bs\. lebanon\b|\blebanon['’]?s south(?!ern suburb)\b|\blitani\b", _ar(r'جنوب(?:ي)?\s+لبنان', 'الجنوب اللبناني', r'الجنوب(?=\s+والبقاع)', r'الجنوب(?=\s*$)', 'الليطاني', r'(?:بلدة|بلدات|قرى)\s+جنوبية'), r"דרום לבנון")),
)]
_LIBYA = _NORTH._LIBYA
_ABROAD = _rx(r"\b(?:syria\w*|homs|damascus|quneitra|daraa|gaza|west bank|iraq\w*|yemen\w*)\b|سوريا|السوري|حمص|دمشق|غزة")
_SOME = _rx(r"\blebanon\b|\blebanese\b|لبنان|לבנון")

# ── What ────────────────────────────────────────────────────────────────
_ISR = r"\b(?:israel\w*|idf|iof)\b|(?<![ء-ي])[وفبل]{0,2}(?:ال)?(?:إسرائيل|اسرائيل)\S*|الاحتلال|العدو(?!ان)|معادي\S*|ישראל\S*|צה[\"״”]?ל"
_ISR_RX = _rx(_ISR)
_SHELL = r"\b(?:shell(?:s|ed|ing)|artillery|tank fire|mortars?)\b|قصف\s+مدفعي|قذائف|قذيفة|مدفعية|ארטילרי\S*"
_AIR = (r"\b(?:air ?|drone )?(?:strikes?|raids?)\b|\bairstrikes?\b|\bair-strikes?\b|\bstruck\b|\bhits?\b|\bhitting\b|\bbomb(?:s|ed|ing|ings|ards?|arded|ardment)?\b|\bpound(?:s|ed|ing)?\b|\btarget(?:s|ed|ing)?\b|\battack(?:s|ed|ing)?\b|\bkill(?:s|ed|ing)?\b|\bfir(?:es?|ed|ing) (?:missiles?|at)\b"
        r"|غار(?:ة|ات)|(?<![ء-ي])[وفبل]?(?:ال)?قصف|(?:ي|ت)قصف|(?:ي|ت)?ستهد[اف]+|استهد[اف]\S*|(?:ي|ت)?غير على|أغار\S*|ضرب(?:ة|ات)|תקיפ\S*|תקפ\S*|תקף|הפציצ\S*|הפציץ")
_BLOW = (r"\b(?:blows?|blew|blowing) up\b|\bdemolish\w*|\bdemolitions?\b|\bdynamit\w*|\bdetonat\w+|\bcontrolled explosions?\b|\brazes?\b|\brazed\b|(?<![ء-ي])[وفبل]?(?:ال)?(?:تفجير|نسف)\S*|(?:ي|ت)فج(?:ر|ّر)|(?:ي|ت)نسف")
_DRONE_BLAST = r"\bdrones?\b[^,;]{0,25}\bexplod\w*|(?:انفجار|انفجرت|سقوط)\s+(?:\S+\s+){0,2}?(?:درون|مسير(?:ة|ات)|محلق(?:ة|ات))"
_ACT = _rx(_SHELL, _AIR, _BLOW, _DRONE_BLAST)
_SHELL_RX, _BLOW_RX, _AIR_ONLY = _rx(_SHELL), _rx(_BLOW), _rx(r"\b(?:air ?|drone )?(?:strikes?|raids?)\b|\bairstrikes?\b|غار(?:ة|ات)|\bdrones?\b|درون|مسيرة")
# In Lebanon only Israel strikes from the air. These words need no "Israel" next to them.
_FROM_AIR = _rx(r"\b(?:airstrikes?|air (?:strikes?|raids?)|drone strikes?)\b|غار(?:ة|ات)|مسير(?:ة|ات)\s+(?:\S+\s+)?(?:تستهدف|استهدفت)")
_HEZ_RX = _NORTH._HEZ_RX
_HEZ_ACTS = _rx(r"(?:hezbollah|hizballah|hizbullah|hezbollah['’]s)\s+(?:\w+\s+){0,3}?(?:strikes?|attack(?:s|ed)?|targets?|hits?|fires?|fired|opens? fire|shells?|claims? (?:\w+\s+){0,2}?attacks?|launch\w*|ambush\w*|bomb\w*|kills?)\b(?!\s+(?:sites?|depots?|positions?|chief|commander|member|infrastructure|by israel))"
                r"|(?:المقاومة|حزب الله)\s+(?:\S+\s+){0,2}?(?:(?:ي|ت)ستهدف|استهدف|(?:ي|ت)قصف|هاجم)")
_ISRAEL_ACTS = re.compile(r"(?:%s)(?:(?!%s).){0,40}?(?:%s|%s)" % (_ISR, _NORTH._HEZ, _AIR, _SHELL), re.I)
# Israel's men are hit, not Lebanon: "two Israeli soldiers killed in south Lebanon".
_ISR_HIT = _rx(r"\b(?:israeli|idf)\s+(?:army\s+)?(?:soldiers?|troops?|officers?|reservists?|tanks?|commander|personnel)\b[^,;]{0,40}\b(?:killed|wounded|injured|hurt|dies|died|dead|hit by|attacked)\b"
               r"|\b(?:kills?|killed|wounds?|wounded|injures?|injured|attack(?:s|ed)? on)\s+(?:\w+\s+){0,2}?(?:israeli|idf)\s+(?:soldiers?|troops?|officers?|reservists?)\b|مقتل\s+(?:\S+\s+){0,2}?(?:جندي|جنود|ضابط)|(?:חייל|לוחם|קצין)\S*\s+(?:\S+\s+){0,3}?(?:נהרג|נפצע|נפל)")
_LATER = _rx(r"\bto (?:strike|attack|hit|target|bomb|kill|raid)\b|\bbombs? (?:found|discovered|removed)\b|\b(?:plot\w*|will|would|could|may|might|threatens?(?: to)?|vows? to|warns?|warning|warned|plans? to|plans? for|planning|prepar\w+|ready to|fears?|feared|if|unless|evacuat\w+|considers?|considering|weighs?|imminent|possible|likely|averts?|prevents?|halt\w*|stops?|end(?:s|ing)?|ban|without|calls? (?:for|on)|urges?|demands?)\b"
             r"|(?<![ء-ي])(?:يهدد|تهدد|سوف|قد|إذا|إنذار|تحذير|يحذر|تحسبا|وقف|يدعو|يطالب|احتمال)(?![ء-ي])|(?:עלול|יתקוף|מאיים|אזהר)")
# A strike that the headline looks back on. It can add a report to a day, never start one.
_ECHO = _rx(r"\b(?:confirm\w*|suspects?|alleg\w*|after|following|since|over|despite|amid|days? after|hours? after|in wake of|wake of|aftermath|condemn\w*|denounc\w*|slams?|decr(?:y|ies|ied)|protest\w*|reacts?|reaction|respon[ds]\w*|funerals?|mourn\w*|bur(?:y|ies|ied)|bodies|investigat\w*|probes?|inspect\w*|finds? no|found no|den(?:y|ies|ied)|toll|says? (?:no|it had)|accus\w*|violat\w*|"
            r"who (?:was|is)|what we know|what to know|explain\w*|analysis|opinion|why|how|know about|that killed|who killed|killed by|(?:mon|tues|wednes|thurs|fri|satur|sun)day['’]s|yesterday['’]?s?|last (?:week|month)|recent|earlier|new details|identif\w*|names?|video shows|footage|discuss\w*|meets?|talks|envoy|ceasefire|truce)\b"
            r"|(?<![ء-ي])(?:بعد|عقب|إثر|منذ|رغم|وسط|يدين|تدين|دان|أدان|استنكر\S*|تستنكر|يستنكر|تشييع|يشيع|رد(?:ا|اً)? على|حصيلة|ارتفاع عدد|تحقيق|انتشال|أمس)(?![ء-ي])|(?:אחרי|לאחר|בעקבות|מאז|גינה|מגנה)")
# Soldiers who search a village did not strike it: "IDF raids village", "Israeli force raids Aita al-Shaab".
_ON_FOOT = _rx(r"\b(?:troops?|soldiers?|forces?|commandos?|infantry|ground)\b[^,;]{0,30}\braid(?:s|ed|ing)?\b|\braid(?:s|ed|ing)? (?:a |the |an )?(?:\w+ )?(?:villages?|towns?|homes?|houses?|buildings?)\b|\b(?:targeted|ground|dawn-long|hours-long|arrest) (?:dawn )?raids?\b|\bin (?:a )?raid$")
_AIR_RAID = _rx(r"\b(?:air|drone) ?raids?\b|\b(?:jets?|warplanes?|drones?)\b")
_RAID_ONLY = _rx(r"\braid(?:s|ed|ing)?\b")
_NEW = _rx(r"\b(?:new|fresh|renewed?|renews|again|another|second|third|more|more strikes|wave|latest|today|breaking|now)\b|جديد\S*|مجددا|ثاني\S*|ثالث\S*|الآن|عاجل|اليوم|חדש|שוב|נוספת")
_NNA = _rx(r"\b(?:state (?:news agency|media|news)|national news agency|nna|lebanese media|state-run)\b|الوكالة الوطنية|وسائل إعلام لبنانية|מדווחים בלבנון|דיווחים בלבנון")
_EVERY = _rx(r"\b(?:war|campaign|months? of|weeks? of|year|since october|since march|timeline|map|photos?|gallery|live updates?)\b|منذ بدء")
_DEAD = _NORTH._DEAD
_DEAD_AR = _rx(r"(?<![ء-ي])(?:شهيدان|قتيلان)|(?<![ء-ي])استشهاد (?:شخص|مواطن)(?![ء-ي])|(\d{1,3})\s+(?:شهداء|شهيد(?:ا|اً)|قتلى|قتيل(?:ا|اً))")


def _count(text):
    m = _DEAD.search(text)
    if m:
        g = next(x for x in m.groups() if x)
        return _NORTH._N.get(g.lower()) or int(g)
    m = _DEAD_AR.search(text)
    return 0 if not m else int(m.group(1)) if m.group(1) else 2 if 'ان' in m.group(0) else 1


# A place that only speaks or reacts was not hit: "Israeli strikes kill 10 in Gaza, Beirut condemns". "condemned" is left
# out: "strike on Khiam condemned". A word like "on" or "hits" in front keeps the place: "strike on Khiam, says the army".
_SPEAKS = re.compile(r"(?:['\u2019]s)?(?:\s+(?:and|&)\s+\w+)?\s+(?:(?:officials?|government|governor|mayor|leaders?|ministers?|residents?|also|now|strongly|sharply)\s+){0,2}"
                     r"(?:condemns?|denounces?|slams?|decr(?:y|ies)|deplores?|blasts(?=\s+(?:israel|the|us|u\.s)\b)|says?|said|calls|urges?|demands?|warns?|vows?|rejects?|protests?|rall(?:y|ies)|mourns?|reacts?|responds?|accuses?|complains?|appeals?|summons|welcomes?|hails?|backs|fears?|holds)\b"
                     r"|\s+(?:تدين|تستنكر|تندد|تشجب|تحذر|تقول|تطالب|تدعو|ترفض|تحتج)(?![ء-ي])", re.I)
_PUT = re.compile(r"(?:\b(?:on|in|at|near|of|over|around|outside|towards?|the|and|hit(?:s|ting)?|struck|strikes?|striking|rock(?:s|ed)?|(?:bomb|shell|target|pound|attack|raid|kill)(?:s|ed|ing)?)|(?<![ء-ي])(?:في|على|قرب))\s+(?:al-)?$", re.I)


def _speaks(text, start, end):
    return bool(_SPEAKS.match(text, end)) and not _PUT.search(text[:start])


def _here(text):
    """[(start, end, area, town)] for the places in this text. "Nabatieh al-Fawqa" is not Nabatieh as well.
    A place that only speaks is not in the list."""
    found = []
    for area, town, rx in TOWNS:
        for m in rx.finditer(text):
            found.append((m.start(), m.end(), area, town))
    found.sort(key=lambda f: (f[0], -(f[1] - f[0])))
    out = []
    for f in found:
        if not any(f[0] < o[1] and o[0] < f[1] for o in out):
            out.append(f)
    return [f for f in out if not _speaks(text, f[0], f[1])]


_ELSEWHERE_FIRST = re.compile(r"\b(?:draws?|drew|sparks?|sparked|triggers?|prompts?|protest\w*|rall(?:y|ies)|funerals?|condemn\w*|denounc\w*|outrage|anger|vigils?|demonstrat\w*|reactions?)\b|(?<![ء-ي])(?:تظاهر\S*|احتجاج\S*|تضامن\S*)", re.I)
_BY = _rx(r"\b(?:hit|struck|targeted|rocked|bombed|shelled|attacked|killed|pounded)\b|^\W*$")


def _struck(part):
    """The places that the strike in this statement hit."""
    act = _ACT.search(part)
    places = _here(part)
    if not act or not places:
        return []
    after = [p for p in places if p[0] >= act.start()]
    if after:
        # "Israeli strikes on Gaza draw protests in Beirut": only Gaza was hit
        gone = [m for m in _ABROAD.finditer(part, act.start(), after[0][0])]
        if gone and _ELSEWHERE_FIRST.search(part[gone[-1].end():after[0][0]]):
            return []
        # "strike on Khiam draws protests in Beirut": the list stops where something else starts
        out = [after[0]]
        for a, b in zip(after, after[1:]):
            gap = part[a[1]:b[0]]
            if len(gap) > 45 or re.search(r"\b(?:draws?|sparks?|triggers?|from|says?|said|protest\w*|funeral|heard in|as far as|felt in|condemn\w*|toward|to)\b|(?<![ء-ي])(?:من|إلى|باتجاه|تظاهر)(?![ء-ي])", gap, re.I):
                break
            out.append(b)
        return out
    last = places[-1]
    gap = part[last[1]:act.start()]
    # "Khiam hit by shells", "south Lebanon strike kills two", "In Tyre, Israeli raid ..."
    if len(gap) <= 30 and not re.search(r"\b(?:residents?|mayor|protest\w*|officials?|hospitals?|leaders?|condemn\w*|says?|said|from)\b|أهالي|بلدية", gap, re.I):
        return [p for p in places if last[0] - p[1] <= 45 or p is last]
    return []


def read(title):
    """{'at': [(area, town)], 'kind', 'target', 'dead', 'echo', 'new', 'nna', 'claims'} for a headline on an
    Israeli attack in Lebanon, or None."""
    head = _NORTH._head(re.sub(r'[\u200e\u200f\u0640\u064b-\u0652]', '', str(title or '')))
    head = re.sub(r"\s*\([^)]{0,30}(?:صور|صورة|فيديو|photos?|video)[^)]{0,30}\)", '', head)          # "(photos - video)": in Arabic, "photos" is also Tyre
    if not head or not _ACT.search(head):
        return None
    if not _ISR_RX.search(head) and not _FROM_AIR.search(head):
        return None
    if _ISR_HIT.search(head) or _LIBYA.search(head) or _EVERY.search(head) or _PLACE.elsewhere_only(head) or re.search(r"[?؟]\s*$", head):
        return None
    try:
        import look_back
        if look_back.is_look_back({'title': head}):
            return None
    except Exception:
        pass
    told = _DENIALS.without_denied(head)
    at, acts, chain, echo = [], [], [], True
    parts = [p for p in _PLACE._statements(told) if p.strip()]
    for n, part in enumerate(parts):
        # The list goes on: "raids on the south", "and the Bekaa". Or the place came first: "a force enters Aitaroun", "and blows up two houses".
        if at and not _ACT.search(part) and acts and parts[n - 1] in chain:
            more = _here(part)
            if more and len(re.sub(r"(?<!\w)(?:and|the|in|on|و)(?!\w)|\W", '', ''.join(part[a:b] for a, b in zip([0] + [m[1] for m in more], [m[0] for m in more] + [len(part)])))) <= 3:
                at += [(a, t) for _, _, a, t in more if (a, t) not in at]
                chain.append(part)
            continue
        if n and _BLOW_RX.search(part) and not _here(part) and _here(parts[n - 1]) and _ISR_RX.search(head) and not _LATER.search(part):
            at += [(a, t) for _, _, a, t in _here(parts[n - 1])[-1:] if (a, t) not in at]
            acts.append(part)
            echo = False
            continue
        # "Israel strikes Hezbollah sites: Khiam, Tyre hit"; "NNA: raid on Khiam"
        if not _ACT.search(part) or _HEZ_ACTS.search(part) and not _ISRAEL_ACTS.search(part):
            continue
        act = _ACT.search(part)
        if _ON_FOOT.search(part) and not _ACT.search(_RAID_ONLY.sub(' ', part)) and not _AIR_RAID.search(part):
            continue
        if _LATER.search(part[:act.end() + 12]):
            continue
        hit = _struck(part)
        if not hit:
            continue
        if _ABROAD.search(part) and not _SOME.search(part) and not any(t for _, _, _, t in hit):
            continue
        lead = told[:told.find(part)] if n else ''
        for _, _, a, t in hit:
            if (a, t) not in at:
                at.append((a, t))
        acts.append(part)
        chain.append(part)
        # A later statement that starts with "after" keeps its "after"; the words before the act decide.
        if not _ECHO.search(part[:act.start()]) and not _NORTH._CROWD.search(part) and not re.search(r"\b(?:over|after|following|amid|despite|as)\s*$", lead, re.I) and not (n and _ECHO.search(part)) and not re.search(r"\b(?:%s)\b" % 'condemn\\w*|slams?|protest\\w*|mourn\\w*|funerals?|denounc\\w*', head, re.I):
            echo = False
    if not at:
        return None
    # A town and its area in one headline are one place.
    named = {a for a, t in at if t}
    at = [(a, t) for a, t in at if t or a not in named]
    text = ' ; '.join(acts)
    kind = 'demolition' if _BLOW_RX.search(text) and not _AIR_ONLY.search(text) else 'shelling' if _SHELL_RX.search(text) and not _AIR_ONLY.search(text) else 'strike'
    target = _NORTH._find(_NORTH.TARGETS, text)
    north = _NORTH.read(title) or {}
    claims = [c for c in north.get('claims', ()) if c != 'suspend']
    if 'israel_arms' not in claims and _NORTH._ISRAEL_ARMS.search(head) and not _NORTH._NONE_RX.search(_NORTH._ISRAEL_ARMS.search(head).group('gap')) and not _HEZ_RX.match(head):
        claims.append('israel_arms')
    return {'at': at, 'kind': kind, 'target': target[0] if target else '', 'dead': 0 if _ABROAD.search(head) else _count(told), 'echo': echo, 'new': bool(_NEW.search(head)),
            'nna': bool(_NNA.search(head)), 'claims': sorted(claims)}


# ── A month of reports ──────────────────────────────────────────────────
def report(title, url, when, outlet, outlet_name=''):
    if not when or not read(title):
        return None
    return {'title': str(title)[:200], 'url': str(url or ''), 'pub': when.isoformat(), 'outlet': str(outlet), 'outlet_name': str(outlet_name or outlet), 'own': bool(_L5.own_date(url, when))}


_when, _same = _NORTH._when, _NORTH._same


def _day(when):
    return (when + _L5.BEIRUT_WINTER).date().isoformat()


def _say_day(iso):
    d = datetime.fromisoformat(iso)
    return '%s %d' % (d.strftime('%b'), d.day)


def keep(kept, new, now=None):
    """This scan's reports and the kept ones: 30 days, one per newsroom and headline, MOST_A_DAY for one area and day."""
    now, out = now or datetime.now(timezone.utc), {}
    for i in list(kept or []) + [n for n in new if n]:
        when = _when(i) if isinstance(i, dict) else None
        if when and now - timedelta(days=DAYS + 1) <= when <= now + timedelta(hours=6):
            key = (_L5._newsroom(i.get('outlet')), _same(i.get('title')))
            if key not in out or (i.get('own') and not out[key].get('own')):
                out[key] = i
    groups = {}
    for i in out.values():
        r = read(i['title'])
        if r:
            groups.setdefault((r['at'][0][0], _day(_when(i))), []).append((r, i))
    stay = []
    for rows in groups.values():
        # News before looks back, a town before none, an own link before Google's. One per newsroom comes first.
        rows.sort(key=lambda x: (x[0]['echo'], not any(t for _, t in x[0]['at']), not x[1].get('own'), x[1]['pub']))
        seen, first, rest = set(), [], []
        for r, i in rows:
            room = _L5._newsroom(i['outlet'])
            (rest if room in seen else first).append(i)
            seen.add(room)
        stay += (first + rest)[:MOST_A_DAY]
    return sorted(stay, key=lambda i: i['pub'])


# ── The days before this file, read by hand on Jan 1 2027 ───────────────
_NNA_SAYS = 'Lebanon\u2019s state news agency says so.'
_AJ = 'https://www.aljazeera.com/news/2026/12/'
_MEM = ('Middle East Monitor', 'https://www.middleeastmonitor.com/20261218-israel-launches-airstrikes-on-3-areas-in-southern-lebanon-in-fresh-ceasefire-violations')
_HDN = ('H\u00fcrriyet Daily News', 'https://www.hurriyetdailynews.com/israel-steps-up-strikes-in-lebanon-after-killing-hezbollah-commander-231081')
_LOT = ('L\u2019Orient Today', 'https://today.lorientlejour.com/article/1558700/israel-strikes-several-areas-in-south-lebanon-2-strikes-target-shaara-in-bekaa.html')
BY_HAND = tuple(dict(zip(('day', 'area', 'towns', 'kind', 'label', 'what', 'who', 'sources'), row)) for row in (
    ('2027-01-01', 'south', ['Mansouri', 'Khiam', 'Shoukin'], 'strike', 'one source', 'Missiles hit houses, three drones hit a roof, and shells fell near two towns. No deaths were reported.', _NNA_SAYS + ' The report has no answer from Israel.',
     [('Anadolu, in A News', 'https://www.anews.com.tr/middle-east/2027/01/01/israeli-airstrikes-shelling-hit-southern-lebanon-on-new-years-day')]),
    ('2026-12-31', 'south', ['Kfar Tibnit', 'Nabatieh al-Fawqa'], 'strike', 'one source', 'What was hit was not reported.', _NNA_SAYS, [('Anadolu, in A News', 'https://www.anews.com.tr/middle-east/2026/12/31/israeli-warplanes-strike-southern-lebanon')]),
    ('2026-12-30', 'north', ['Tripoli'], 'strike', 'confirmed', 'A bus on the Beddawi road caught fire. Nobody was hurt.', 'Israel says that it carried weapons for Hizballah. The Lebanese army found none in a first check. Hizballah denies it.',
     [('Al Jazeera', _AJ + '30/israeli-strike-in-tripoli-marks-first-attack-in-northern-lebanon-since-june')]),
    ('2026-12-28', 'beirut', ["Beirut's southern suburbs"], 'explosion', 'cause not proved', 'Three blasts shook a building in Hay Madi. The cause is not proved.', 'Hizballah and the Lebanese army say that a factory burned. Israel says that it did not strike.',
     [('Al Jazeera', _AJ + '28/three-blasts-destroy-buildings-in-lebanons-beirut-suburbs'), ('The National', 'https://www.thenationalnews.com/news/mena/2026/12/28/explosions-in-beirut-caused-by-fire-at-shoe-factory/')]),
    ('2026-12-27', 'bekaa', ['Nabi Chit', 'Janta'], 'strike', 'confirmed', 'Two rescue workers were hurt.', 'Israel says that it hit a weapons store and a former missile site. The Lebanese army says that the buildings in Nabi Chit were homes.',
     [('The Irish Times', 'https://www.irishtimes.com/world/middle-east/2026/12/27/israel-launches-wave-of-strikes-on-lebanon-after-killing-hizbullah-military-commander/'), _HDN]),
    ('2026-12-27', 'south', ['Arnoun'], 'strike', 'one source', 'Israeli jets hit the town twice. What was hit was not reported.', _NNA_SAYS, [_HDN]),
    ('2026-12-26', 'beirut', ['south of Beirut'], 'strike', 'confirmed', 'An apartment building in Dohat al-Hoss. Three people were killed, one of them Hizballah\u2019s military chief.', 'Israel and Hizballah both say that he was killed there.',
     [('Al Jazeera', _AJ + '27/israel-says-hezbollahs-chief-of-staff-targeted-in-strike-near-beirut'), _HDN]),
    ('2026-12-23', 'bekaa', ['Shaara', 'Janta'], 'strike', 'confirmed', 'No deaths were reported.', 'Israel says that it hit a place near a former missile site.', [_LOT]),
    ('2026-12-23', 'south', ['Kfar Tibnit', 'Bani Hayyan', 'Zibqin'], 'strike', 'confirmed', 'Air strikes and shells. What was hit was not reported.', 'Reporters of L\u2019Orient Today in the south say so. Hizballah\u2019s Al-Manar reported strikes near there too.',
     [_LOT, ('Newscord', 'https://newscord.org/article/gunman-kills-two-people-after-downtown-beirut-rally--Story_20261223_AnIsraelistriketargeaa3f323a')]),
    ('2026-12-22', 'south', ['Shoukin', 'Baraachit'], 'strike', 'one source', 'Drones hit two homes. No injuries were reported.', _NNA_SAYS, [('Anadolu, in Newscord', 'https://newscord.org/article/gunman-kills-two-people-after-downtown-beirut-rally--Story_20261223_AnIsraelistriketargeaa3f323a')]),
    ('2026-12-18', 'south', ['Khiam', 'Kfar Tibnit'], 'strike', 'confirmed', 'A vehicle on the road between Jarmaq and Aishiyeh: two people were killed. Air strikes near Khiam and Kfar Tibnit too.',
     'Israel says that the two were Hizballah members on a motorcycle. Lebanese state media says that they were in a car.', [('Al Jazeera', _AJ + '19/two-killed-by-israeli-strike-on-southern-lebanon-as-un-peacekeepers-to-exit'), _MEM]),
    ('2026-12-17', 'south', ['Rab Thalathin'], 'demolition', 'one source', 'A public school.', 'Lebanon\u2019s state news agency says that Israeli forces blew it up.', [_MEM]),
    ('2026-12-14', 'bekaa', ['Janta', 'Shmustar'], 'strike', 'confirmed', 'No deaths were reported.', 'Israel says that it hit underground weapons sites.',
     [('Al Jazeera', _AJ + '15/israel-strikes-lebanon-in-first-attack-under-new-eisenkot-government'), ('The Defense Post', 'https://thedefensepost.com/2026/12/15/israel-hezbollah-weapons-sites/')]),
))
HAND_TO = '2027-01-01'      # through this day, the list above is what the card shows


# ── From reports to days ────────────────────────────────────────────────
def _start(day, hour=12):
    return datetime.fromisoformat(day).replace(hour=hour, tzinfo=timezone.utc) - _L5.BEIRUT_WINTER


def _entries(rows):
    """[{area, day, first, last, towns, rows}] from reports, the oldest first."""
    out = {a: [] for a in ORDER}
    for h in sorted(BY_HAND, key=lambda h: h['day']):
        out[h['area']].append({'area': h['area'], 'day': h['day'], 'first': _start(h['day']), 'last': _start(h['day']), 'towns': list(h['towns']), 'rows': [], 'hand': h})
    for i in sorted(rows, key=lambda i: i['pub']):
        r, when = i['read'], _when(i)
        for area in ORDER:
            towns = [t for a, t in r['at'] if a == area and t]
            if not any(a == area for a, _ in r['at']):
                continue
            past = [e for e in out[area] if e['first'] - timedelta(hours=14) <= when and when - e['first'] <= timedelta(hours=72)]
            same = [e for e in past if set(towns) & set(e['towns'])]
            today = [e for e in past if e['day'] == _day(when)]
            near = [e for e in past if when - e['first'] <= timedelta(hours=30)]
            if r['echo']:
                home = same[-1:] or past[-1:]
            elif today:
                home = today[-1:]
            elif same and when - same[-1]['first'] <= timedelta(hours=30) and not r['new']:
                home = same[-1:]
            elif not towns:
                home = [] if r['new'] and not near else near[-1:]
            else:
                home = []
            if home:
                e = home[0]
            elif r['echo']:
                continue
            else:
                e = {'area': area, 'day': _day(when), 'first': when, 'last': when, 'towns': [], 'rows': [], 'hand': None}
                out[area].append(e)
                out[area].sort(key=lambda x: x['first'])
            e['rows'].append(i)
            e['last'] = max(e['last'], when)
            if not r['echo'] or not e['towns']:
                e['towns'] += [t for t in towns if t not in e['towns']]
    # Outside the south a strike is rare, and its story lasts. Soon after one, a new day needs two newsrooms.
    for area in ('north', 'beirut', 'bekaa'):
        keep_, last = [], None
        for e in out[area]:
            fresh = [i for i in e['rows'] if not i['read']['echo']]
            if last and not e['hand'] and e['first'] - last['first'] <= timedelta(hours=72) and len(_NORTH._rooms(fresh)) < 2:
                last['rows'] += e['rows']
                continue
            keep_.append(e)
            last = e
        out[area] = keep_
    return [e for a in ORDER for e in out[a]]


_KINDS = {'strike': ('Strike', 'Strikes'), 'shelling': ('Shelling', 'Shelling'), 'demolition': ('Demolition', 'Demolitions'), 'explosion': ('Explosion', 'Explosions')}
_AREA_OF = (('suburbs', 'beirut'), ('Beirut', 'beirut'), ('Mount', 'beirut'), ('south', 'south'), ('Bekaa', 'bekaa'), ('north', 'north'))
_NUM = ('', 'One person was', 'Two people were', 'Three people were', 'Four people were', 'Five people were', 'Six people were', 'Seven people were', 'Eight people were', 'Nine people were')


def _sources(rows, most=4):
    seen, out = set(), []
    for i in sorted(rows, key=lambda i: (i['read']['echo'], not i.get('own'), i['pub'])):
        room = _L5._newsroom(i['outlet'])
        if room not in seen and not _L5._telegram(i.get('outlet'), i):
            seen.add(room)
            out.append({'source': i.get('outlet_name') or i['outlet'], 'url': i['url'], 'title': i['title'], 'published': i['pub']})
    return out[:most]


def _names(names, most=3):
    names = names[:most]
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1] if names else ''


def _tell(e):
    """One entry for the page, or None when its reports are not enough."""
    if e['hand']:
        h = e['hand']
        # Every row here tells of an Israeli strike, so none is a source for an explosion with no proved cause.
        more = [] if h['kind'] == 'explosion' else [s for s in _sources(e['rows']) if s['source'] not in [n for n, _ in h['sources']]]
        label = 'confirmed' if h['label'] == 'one source' and len({_L5._newsroom(i['outlet']) for i in e['rows'] if not i['read']['echo'] and not i['read']['nna'] and not _L5._telegram(i.get('outlet'), i)}) >= 2 else h['label']
        return {'day': h['day'], 'area': h['area'], 'place': _place(h['area'], h['towns']), 'kind': h['kind'], 'type': _KINDS[h['kind']][1 if len(h['towns']) > 1 else 0], 'label': label, 'what': h['what'], 'who': h['who'] if label == h['label'] else h['who'] + ' Other outlets report strikes there too.',
                'sources': [{'source': n, 'url': u} for n, u in h['sources']] + more[:2], 'by_hand': True}
    told = [i for i in e['rows'] if not i['read']['echo']]
    if not told or not _NORTH._holds(told) and not any(i.get('own') and not _L5._telegram(i.get('outlet'), i) for i in told):
        return None
    rooms = _NORTH._rooms(told)
    own_words = _NORTH._rooms([i for i in told if not i['read']['nna']])
    label = 'confirmed' if len(rooms) >= 2 and own_words else 'one source'
    kinds = [i['read']['kind'] for i in told]
    kind = max(('strike', 'shelling', 'demolition'), key=kinds.count)
    targets = [i for i in told if i['read']['target']]
    target = _NORTH._most([i['read']['target'] for i in targets])
    dead = [i for i in e['rows'] if i['read']['dead'] and len({a for a, _ in i['read']['at']}) == 1]
    counts = [i['read']['dead'] for i in dead]
    toll = max(set(counts), key=lambda c: (counts.count(c), c)) if counts else 0
    what = [_NORTH._WHAT[target].replace('a ', 'A ', 1) + '.'] if target else []
    if toll:
        says = '%s killed' % (_NUM[toll] if toll < len(_NUM) else '%d people were' % toll)
        what.append(says + '.' if counts.count(toll) >= 2 else '%s, one outlet says.' % says)
    if not target and not toll:
        what.append('The headlines do not say what was hit.')
    who = [say for key, _, say in _NORTH.CLAIMS if key != 'suspend' and any(key in i['read']['claims'] for i in e['rows'])]
    src = _sources(told)
    if rooms and not own_words:
        who.append('The outlets cite Lebanon\u2019s state news agency.')
    many = len(e['towns']) > 1 or len(told) > 2
    return {'day': e['day'], 'area': e['area'], 'place': _place(e['area'], e['towns']), 'kind': kind, 'type': _KINDS[kind][1 if many else 0], 'label': label, 'what': ' '.join(what), 'who': ' '.join(who), 'outlets': len(rooms),
            'sources': src, 'by_hand': False}


def _place(area, towns):
    towns = [t for t in towns if t]
    # "Beirut" and "near Beirut" add nothing next to the suburbs or a town south of it
    if area == 'beirut' and len(towns) > 1:
        towns = [t for t in towns if t not in ('Beirut', 'near Beirut', 'Mount Lebanon')] or towns[:1]
    if not towns:
        return {'north': 'North Lebanon, no town named', 'beirut': 'The Beirut area', 'bekaa': 'The Bekaa, no town named', 'south': 'South Lebanon, no town named'}[area]
    name = _names(towns) if len(towns) <= 3 else ', '.join(towns[:3]) + ' and other towns'
    return name[:1].upper() + name[1:]


def blasts(card, kept=None, now=None):
    """The explosions of the last 30 days to store: those of the explosions card, and the kept ones."""
    now = now or datetime.now(timezone.utc)
    out = {b['day'] + b['area']: b for b in kept or [] if isinstance(b, dict) and b.get('day') and b['day'] >= _day(now - timedelta(days=DAYS))}
    for ev in (card or {}).get('events') or []:
        area = next((a for w, a in _AREA_OF if w in str(ev.get('area'))), '')
        if ev.get('kind') != 'site' or not area or not ev.get('first_report') or 'kept from a site' in str(ev.get('short')):
            continue
        b = {'day': _day(_when({'pub': ev['first_report']})), 'area': area, 'place': ev['area'], 'first': ev.get('first_seen') or ev['first_report'], 'what': ev.get('answer', ''), 'who': ev.get('detail', ''),
             'proved': 'the state names a cause' in str(ev.get('short')), 'not_strike': any(c.get('claim') == 'not_strike' for c in ev.get('claims') or []),
             'sources': [{'source': r.get('source'), 'url': r.get('url'), 'title': r.get('title'), 'published': r.get('published')} for r in (ev.get('reports') or [])[:4]]}
        out[b['day'] + area] = b
    return sorted(out.values(), key=lambda b: b['day'])


def _text(events, days, now):
    """The answer and one line under it, for the last `days` days."""
    since = _day(now - timedelta(days=days - 1))
    got = [e for e in events if e['day'] >= since]
    areas = [a for a in ORDER if any(e['area'] == a for e in got)]
    if not got:
        return {'answer': 'No new strike or explosion was read in the last %d days.' % days, 'detail': 'That is no proof of quiet. Small strikes in the south often reach no headline that this page reads.'}
    hit = [a for a in areas if any(e['area'] == a and e['kind'] != 'explosion' for e in got)]
    n = {a: len({e['day'] for e in got if e['area'] == a}) for a in areas}
    if len(hit) == 4:
        answer = 'Israeli attacks reached all four parts of Lebanon in the last %d days.' % days
    elif hit:
        answer = 'Israeli attacks reached %s in the last %d days.' % (_names([NAMES[a] for a in hit]), days)
    else:
        answer = '%s in the last %d days, and no Israeli strike was read.' % ('One explosion was reported' if len(got) == 1 else '%d explosions were reported' % len(got), days)
    say = []
    top = max(areas, key=lambda a: n[a])
    if n[top] > 1 and sorted(n.values())[-2:].count(n[top]) == 1:
        say.append('%s has the most: reports on %d days.' % (NAMES[top][:1].upper() + NAMES[top][1:], n[top]))
    far = [e for e in got if e['area'] == 'north' and e['kind'] != 'explosion']
    if far:
        say.append('The north was hit on %s, far from the border with Israel.' % _say_day(far[0]['day']))
    blast = [e for e in got if e['label'] == 'cause not proved']
    if blast:
        where = blast[0]['place'] if blast[0]['place'].startswith(('Beirut', 'The Beirut')) else NAMES[blast[0]['area']]
        say.append('One explosion, in %s on %s, still has no proved cause.' % (where[:1].lower() + where[1:] if where.startswith('The ') else where, _say_day(blast[0]['day'])) if len(blast) == 1 else '%d explosions still have no proved cause.' % len(blast))
    return {'answer': answer, 'detail': ' '.join(say)}


def state(kept, blasts_=None, now=None, card=None, read_news=True):
    """What the card shows. `card` is the explosions card: an event that is on it now gets 'more': True."""
    now = now or datetime.now(timezone.utc)
    since = _day(now - timedelta(days=DAYS - 1))
    rows = [dict(i, read=read(i.get('title'))) for i in kept or [] if _when(i)]
    rows = [i for i in rows if i['read'] and _when(i) >= _start(HAND_TO) - timedelta(days=4)]
    blast_rows = blasts_ or []
    # First reports called the blasts of Dec 28 2026 a strike. When a side denies that, they are no strike here.
    def disputed(i):
        return any(b['not_strike'] and {a for a, _ in i['read']['at']} == {b['area']} and timedelta(hours=-6) <= _when(i) - _when({'pub': b['first']}) <= timedelta(hours=18) for b in blast_rows)
    entries = _entries([i for i in rows if not disputed(i)])
    live_days = {e['day'] for e in entries if not e['hand']}
    events = [t for t in (_tell(e) for e in entries if e['hand'] or e['day'] > HAND_TO) if t]
    on_card = {(next((a for w, a in _AREA_OF if w in str(ev.get('area'))), '')) for ev in (card or {}).get('events') or [] if ev.get('kind') == 'site'} if (card or {}).get('on') else set()
    for b in blast_rows:
        if any(e['kind'] == 'explosion' and e['area'] == b['area'] and abs((datetime.fromisoformat(e['day']) - datetime.fromisoformat(b['day'])).days) <= 2 for e in events):
            continue
        events.append({'day': b['day'], 'area': b['area'], 'place': b['place'][:1].upper() + b['place'][1:], 'kind': 'explosion', 'type': 'Explosion', 'label': 'confirmed' if b['proved'] else 'cause not proved', 'what': b['what'], 'who': b['who'], 'sources': b['sources'], 'by_hand': False})
    events = [e for e in events if since <= e['day'] <= _day(now + timedelta(hours=6))]
    for area in on_card:
        newest = [e for e in events if e['kind'] == 'explosion' and e['area'] == area]
        if newest:
            max(newest, key=lambda e: e['day'])['more'] = True
    events.sort(key=lambda e: (e['day'], e['kind'] == 'explosion', ORDER.index(e['area'])), reverse=True)
    for e in events:
        e['date'] = _say_day(e['day'])
    return {'on': True, 'version': __version__, 'level_effect': 'none', 'days': DAYS, 'as_of': now.isoformat(), 'today': _day(now), 'since': since,
            'text': {str(d): _text(events, d, now) for d in (7, DAYS)},
            'areas': [{'key': a, 'name': NAMES[a][:1].upper() + NAMES[a][1:], 'days': {str(d): len({e['day'] for e in events if e['area'] == a and e['day'] >= _day(now - timedelta(days=d - 1))}) for d in (7, DAYS)},
                       'latest': next((e['date'] for e in events if e['area'] == a), '')} for a in ORDER],
            'events': events,
            'note': 'The number shows on how many days a strike or an explosion was reported. Headlines rarely give the exact spot, so the map colors the area. Small strikes can be missing, so the real number can be higher.',
            'labels': 'Confirmed: two outlets or both sides report it. What was hit can still be disputed. One source: one outlet reports it, or all cite one agency. This card sets no level.',
            'by_hand': 'Entries through %s were read by hand in the linked reports.' % _say_day(HAND_TO) if any(e['by_hand'] for e in events) else '',
            'warning': '' if read_news else 'The last scan read no news, so new events can be missing here.'}
