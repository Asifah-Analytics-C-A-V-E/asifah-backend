"""
syria_flashpoints.py -- Asifah Analytics -- Middle East backend
v1.3.0 -- 31 December 2026 (returned bodies; strikes in Lebanon); v1.2.1 -- 28 December 2026 (accidents); v1.2.0 -- 26 December 2026

A QUIET WEEK IN SYRIA IS NOT A LOW RISK.

Syria is one of the calmer fronts in the Middle East, but six flashpoints can each
start a wider conflict:
  1. Suwayda and the Druze          4. Turkey in the north
  2. Israel in southern Syria       5. The Kurds in the northeast
  3. What is left of ISIS           6. The border with Lebanon and Hizballah
This file reads this week's headlines for each one and says what it would mean for
the neighbors. The Syria rhetoric tracker calls read() with articles it already has:
no search, no scan and no cost of its own.

WHY IT EXISTS
The tracker matched phrases that no headline uses ("israel strikes daraa"), and its
red lines read only the first five stories of each actor. In the week of Dec 20 2026
eight outlets reported Israeli raids in Quneitra and Daraa, and the tracker saw none.
At the same time one loose word ("federal", "recognition", "collapse") or three
mentions of the Druze could light a red line.

THE RULE (the house rule: SCORING_NOTES.md)
  * Only the headline counts, and it must name the place and say what happened.
  * talk      words, arrests, seizures, talks. No event.
  * reported  one outlet reports an event. It is shown, and it is not confirmed.
  * active    two or more outlets report an event (a raid, a clash, shelling).
  * breached  two or more outlets report a grave event: an offensive, a strike on the
              Syrian state, ground taken, or an attack that kills five or more people.
  * "Could", "fears", "threatens" and "denies" are words, not events.
  * One story counts for one flashpoint only.
  * "Strikes a deal", an earthquake, a road crash, a court case and a football match are
    not events, whatever verb the headline uses.
  * A fire, a crash or a collapse is an accident, also when many people die. It is an
    event when the headline names gunmen, a bomb, an attack or a claim. "Cause unknown"
    is not an attack. A later headline that names attackers counts on its own.
  * Bodies that come back, and a funeral, are not a new attack (handover.py). The attack
    counted on the day that it happened.
  * An Israeli strike inside Lebanon is Lebanon's event, also when Syrians are killed in it.
THE COUNTRY LEVEL: active holds Syria at L3 for that week, also when the event is small.
breached makes L4. talk and reported do not move the level. (USE_FOR_LEVEL below.)
"""

import re
from datetime import datetime, timezone, timedelta

import evidence_rules as _ER
import handover as _HO         # bodies that come back, and funerals
import strike_words as _SW     # who struck: a state, an army, jets, drones

__version__ = '1.3.0'

WINDOW_DAYS = 7
GRAVE_DEATHS = 5
# True: an event that two outlets report holds Syria at L3 that week, and a grave event
# makes L4 (the site owner's rule of Dec 26 2026). False: the lines are only shown.
USE_FOR_LEVEL = True


def _rx(*parts):
    return re.compile('|'.join(parts), re.I)


# ── Places and people ───────────────────────────────────────────────────
_SYRIA = _rx(
    r"\bsyrian?s?\b", r"\bdamascus\b", r"\baleppo\b", r"\bidlib\b", r"\bhoms\b", r"\bhama\b", r"\blatakia\b", r"\btartu?s\b",
    r"\bdeir[ -]?(?:ez|al|ezz)[ -]?zor\b", r"\braqqa\b", r"\b(?:al-?)?hasak(?:ah?|eh)\b", r"\bqamishl[io]\b", r"\bkoban[ie]\b", r"\bmanbij\b",
    r"\bafrin\b", r"\bdaraa\b", r"\bderaa\b", r"\b(?:as-?)?s[uw]+[ae]*[iy]?da\b", r"\bquneitra\b", r"\bpalmyra\b", r"\byarmouk basin\b", r"\bmount hermon\b",
    r"سوري", r"دمشق|حلب|إدلب|ادلب|حمص|دير الزور|الرقة|الحسكة|القامشلي|درعا|السويداء|القنيطرة|تدمر", r"סוריה|דמשק|קוניטרה|דרעא|סווידא")
_PLACE = _rx(r"\b(?:in|into|inside|across|near) (?:\w+ ){0,3}?(?:syria|damascus)\b", r"\b(?:damascus|aleppo|idlib|homs|hama|latakia|tartu?s|raqqa|manbij|afrin|daraa|deraa|quneitra|palmyra|suwayda|sweida|swaida|hasak\w+|qamishl[io]|koban[ie])\b",
             r"\bdeir[ -]?(?:ez|al|ezz)[ -]?zor\b")
_SUWAYDA = _rx(r"\b(?:as-?|al-?)?s(?:uw|w|uwe)[ae]?[iy]da\b", r"\bsuwe[iy]da\b", r"\bjabal al-?(?:arab|druze)\b", r"\b(?:al-?)?hijri\b", r"السويداء|جبل العرب|الهجري", r"סווידא")
_DRUZE = _rx(r"\bdruze\b", r"الدروز|دروز", r"דרוזי\w*")
_ISRAEL = _rx(r"\bisrael[a-z]*\b", r"\bidf\b", r"إسرائيل|اسرائيل|الاحتلال", r"ישראל|צה\"ל")
_TURKEY = _rx(r"\bturkish\b", r"\bturkey(?:['’]s)?\b", r"\bt[uü]rkiye(?:['’]s)?\b", r"\bankara\b", r"تركيا|التركي|تركي")
_KURDS = _rx(r"\bsdf\b", r"\bsyrian democratic forces\b", r"\brojava\b", r"\byp[gj]\b", r"\basayish\b", r"\bmazloum\b", r"\bkurd[a-z]*\b", r"قسد|الأكراد|الكردي", r"כורד\w*")
_NORTHEAST = _rx(r"\b(?:al-?)?hasak(?:ah?|eh)\b", r"\bqamishl[io]\b", r"\bkoban[ie]\b", r"\bsdf\b", r"\bsyrian democratic forces\b", r"\brojava\b", r"\byp[gj]\b", r"قسد|الحسكة|القامشلي")
_LEBANON = _rx(r"\bleban[a-z]*\b", r"\bhe[sz]bollah\b", r"\bhi[zs]b[aou]llah\b", r"\bmasnaa\b", r"\bhermel\b", r"\bqusayr\b", r"\bqalamoun\b", r"لبنان|اللبناني|حزب الله|القصير|المصنع", r"לבנון|חיזבאללה")
# Places inside Lebanon, and what makes a strike there a matter of the Syrian border too.
_IN_LEBANON = _rx(r"\bleban(?:on|ese)\b(?!['’]?s? border)", r"\bbeirut\b", r"\btripoli\b", r"\bbe[kq]aa?\b", r"\bbaalbek\b", r"\bnabati(?:eh|yeh|ya)\b", r"\btyre\b", r"\bs(?:idon|aida)\b", r"\bdahi(?:yeh|eh|ya)\b",
                  r"لبنان|بيروت|طرابلس|البقاع|بعلبك|النبطية|صيدا", r"לבנון|ביירות|טריפולי")
_BORDER = _rx(r"\bborders?\b", r"\bcrossings?\b", r"\bfrontier\b", r"\bmasnaa\b", r"\bqusayr\b", r"\bqalamoun\b", r"حدود|معبر|المصنع|القصير", r"גבול")
# Syria is named as a place that was hit ("strikes hit Lebanon and Syria"), not as the one that speaks.
_SYRIA_TOO = _rx(r"(?<!as )\bsyria\b(?!['’]s (?:foreign|government|ministry|president|state media))(?! (?:says?|said|condemns?|condemned|denounces?|denounced|calls?|confirms?|identif\w+|mourns?)\b)", r"سوريا(?! (?:تدين|تقول|تندد))", r"סוריה")
_PLACE_AR = _rx(r"(?:في|قرب|على|بريف|ريف|جنوب|جنوبي|شمال|شرق|غرب|وسط) (?:ال)?(?:سوريا|سورية|دمشق|حلب|إدلب|ادلب|حمص|حماة|اللاذقية|طرطوس|دير الزور|الرقة|درعا|السويداء|القنيطرة|تدمر)")
_ISIS = _rx(r"\bisis\b", r"\bislamic state\b", r"\bisil\b", r"\bdaesh\b", r"\bIS (?:militants?|cell|attack|group|fighters?)\b", r"داعش|تنظيم الدولة", r"דאעש")
_STATE = r"(?:syrian? (?:army|military|troops|soldiers|forces|government|security|air defen[cs]es?|state)|(?:government|security|interior ministry) (?:forces|troops)|internal security)"
_FORCE = r"(?:syrian (?:government |state )?(?:army|military|troops|soldiers|forces|tanks)|(?:government|security|interior ministry|internal security|army) (?:forces|troops|tanks|units))"
# The event is in another country, and Syria is only named beside it.
_ELSEWHERE = _rx(r"\b(?:in|near|inside|across|on|hits?|strikes?) (?:\w+ ){0,2}?(?:iraq|gaza|west bank|jordan|yemen|iran|afghanistan|ukraine|somalia)\b",
                 r"\bsyrian (?:man|woman|national|refugees?|migrants?|asylum|teen\w*)\b")

# ── Words that are not events ───────────────────────────────────────────
_WORDS_ONLY = _rx(
    r"\b(?:could|may|might|would|if|fears?|feared|risks?|threat(?:s|ens?|ened|ening)?|warns?|warned|warning|vows?|plans?|planned|prepar\w+|weighs?|considers?|calls? (?:for|on)|urges?|demands?)\b",
    r"\b(?:den(?:y|ies|ied)|rul(?:es?|ed) out|rumou?rs?|baseless|condemns?|condemned|study|analysis|opinion|explain\w*|interview)\b", r"\?\s*$",
    r"\bafter (?:the )?fall of\b", r"\b(?:will not|won['’]t|does not|not to|never) (?:withdraw|quit|leave|abandon|attack|strike)\b",
    r"يهدد|يحذر|تحذير|قد |يدين|تدين|ينفي|تنفي|نفى|نفت|^اتفاق|توقيع اتفاق")
# "Strikes a security deal", "hits a milestone", "enters talks", "a diplomatic offensive":
# the verb is one of force, the event is not. The words between the verb and the deal can
# be anything but a word that starts a new part ("strikes the army despite a deal").
_DEAL = r"(?:deals?|agreements?|pacts?|accords?|truces?|cease-?fires?|treat(?:y|ies)|understandings?|memorandum|partnerships?|contracts?|balance|tone|chord|compromise|bargain|normali[sz]ation)"
_STEP = r"(?:(?!(?:despite|after|before|amid|during|while|as|and|but|over|under|in|on|near|at|from|to|for|with|within|hours|days|weeks|army|troops|forces|soldiers|base|bases|positions?)\b)[\w'’.-]+ ){0,6}?"
_IDIOM = _rx(
    r"\b(?:strikes?|struck|striking|hits?|reach(?:es|ed)?|seals?|sealed) " + _STEP + _DEAL + r"\b",
    r"\b(?:hits?|struck|strikes?) (?:out|back) (?:at|over)\b", r"\b(?:hits?|reach(?:es|ed)?) (?:an? |the |new |all-time |its )*(?:milestones?|records?|highs?|lows?|peak|snags?|impasse|deadlock|headlines|market)\b",
    r"\b(?:enters?|entered|entering) (?:\w+ ){0,3}?(?:talks|negotiations|dialogue|agreements?|deal|pact|phase|row|force|race|market)\b",
    r"\b(?:moves?|moved|push(?:es|ed)?|advances?|edges?|inch(?:es)?) (?:\w+ ){0,2}?(?:toward|towards|for|on) " + _STEP + r"(?:deals?|agreements?|pacts?|peace|normali[sz]ation|talks|ties|withdrawal|truce|ceasefire)\b",
    r"\b(?:diplomatic|charm|trade|economic|investment|media|pr|publicity|cultural|legal) (?:offensive|blitz|assault|invasion)\b",
    r"\bcaptures? (?:\w+ ){0,2}?(?:life|moments?|attention|hearts?|imagination|beauty|spirit|mood|images?|footage)\b", r"\bpush(?:es|ed|ing)? for\b", r"\btargets? (?:\w+ ){0,2}?(?:markets?|tourism|tourists|investors?|investment|growth|exports?|trade)\b", r"\bheart attacks?\b", r"\bverbal(?:ly)? attack",
    r"كسر حاجز|حاجز (?:الصمت|الثقة|الخوف)|مسيرة (?:شموع|سلمية|تضامن\w*|احتجاج\w*|حاشدة|طلاب\w*|دراجات)")
# Nature, illness, sport, courts and memorials. Real fire in the same headline
# ("shelling sparks a wildfire") still counts.
_NOT_WAR = _rx(
    r"\b(?:earth)?quakes?\b", r"\baftershocks?\b", r"\btremors?\b", r"\bflood(?:s|ed|ing|waters?)?\b", r"\b(?:sand|snow|rain|dust|thunder)-?storms?\b",
    r"\b(?:winter |powerful |deadly |heavy )?storms? (?:kills?|hits?|batters?|lashes|leaves?|sweeps?)\b", r"\bheat ?waves?\b", r"\bcold (?:snap|wave)\b", r"\bdrought\b", r"\bheavy (?:snow|rain)\w*\b", r"\b(?:family|domestic|personal|land) (?:dispute|feud|row)\b", r"\battack(?:ed|s)? online\b", r"\blandslides?\b", r"\bavalanches?\b",
    r"\bcholera\b", r"\bmeasles\b", r"\boutbreak\b", r"\bpoison(?:ing|ed)\b", r"\bunexploded\b", r"\bwar remnants?\b", r"\bleft-?over\b", r"\bland ?mines?\b",
    r"\b(?:football|soccer|basketball|qualifiers?|asian cup|world cup|friendly match|striker|midfielder|goalkeeper|semi-?finals?)\b",
    r"\b(?:in|to|before|by) (?:a |an |the )?(?:\w+ )?(?:court|tribunal)\b", r"\b(?:on|stands?|goes on|war crimes) trial\b", r"\btrial (?:of|opens|begins|over)\b", r"\bsentenc\w*\b", r"\bjail(?:s|ed)\b", r"\bconvict\w*\b", r"\bprosecut\w*\b",
    r"\bfunerals? (?:held|for|of)\b", r"\bmourn(?:s|ed|ing)?\b", r"\bmemorial\b", r"\bcommemorat\w*\b", r"\bdocumentary\b",
    r"خلاف عائلي|ثلوج|زلزال|هزة أرضية|سيول|فيضان|عاصفة|مخلفات|لغم|ألغام|كوليرا|تسمم|الدوري|مباراة|كأس|منتخب|محكمة|محاكمة|تشييع",
    r"רעידת אדמה|שיטפ\w*|סופה|משחק|נבחרת|בית המשפט|כתב אישום|נידון")
_ARMED = _rx(r"\bshell(?:s|ed|ing)\b", r"\bmortars?\b", r"\bartillery\b", r"\bbombard\w*\b", r"\bair ?strikes?\b", r"\bdrone (?:strikes?|attacks?)\b", r"\bclash(?:es|ed)?\b", r"\bgun(?:fire|men)\b", r"\bshot down\b", r"\b(?:israeli|turkish) (?:strikes?|raids?|fire)\b", r"قصف|غارة|غارات|اشتباك", r"תקיפה|הפגזה")
# An accident (Dec 28 2026). "18 killed in Sweida bus fire" and "Coal mine collapse kills 20 in Sweida"
# had read as a grave event, because the lists knew house and forest fires only.
_CEASEFIRE = _rx(r"\bcease[- ]?fires?\b")
_ACCIDENT = _rx(
    r"\baccident(?:s|al|ally)?\b", r"\bmishaps?\b", r"\bcrash(?:es|ed)?\b", r"\bcollisions?\b", r"\bcollid\w*\b", r"\boverturn\w*\b", r"\broll(?:s|ed)? over\b", r"\bderail\w*\b", r"\bcapsiz\w*\b", r"\bdrown\w*\b",
    r"\b(?:plung\w*|falls?|fell|veer\w*) (?:\w+ ){0,2}?(?:into|down|off) (?:an? |the )?(?:\w+ )?(?:ravine|gorge|ditch|valley|river|canal|well|road|bridge|cliff)\b",
    r"\b(?:wild|forest|bush|house|home|apartment|building|market|shop|factory|warehouse|depot|hospital|clinic|school|hotel|prison|camp|tents?|bakery|kitchen|bus|minibus|car|truck|vehicle|tanker|train|boat|farm|crop|refinery|church|mosque|shrine)[ -]?fires?\b",
    r"\bfire at\b", r"\bfires? (?:in|aboard|inside|hits?|kills?|killed|guts?|engulfs?|destroys?|sweeps?|rips?|tears?|erupts?|breaks? out|broke out)\b", r"\b(?:catch(?:es)?|caught|on) fire\b", r"\bin(?:to)? flames\b", r"\bblaze\b", r"\binferno\b",
    r"\bgas (?:explosion|leak|blast|cylinder|canister|tank)\b", r"\b(?:boiler|heater|stove|generator|fuel tank(?:er)?)\b[^.]{0,15}\b(?:explo\w*|blasts?|fires?)\b", r"\bcarbon monoxide\b", r"\bsuffocat\w*\b", r"\belectrocut\w*\b", r"\bshort[- ]circuit\w*\b", r"\blightning\b", r"\bstampedes?\b",
    r"\b(?:mines?|pit|quarry|tunnel|well|roof|wall|ceiling|bridge|dam|building|house|school|tower)\b(?: \w+)?[ ,-]+(?:partial(?:ly)? )?(?:collaps\w*|cave-?ins?|caves? in)\b", r"\bcollaps\w* of (?:an? |the )?(?:\w+ ){0,2}?(?:mine|pit|quarry|tunnel|well|roof|wall|bridge|dam|building|house|school|tower)\b", r"\bcoal mine (?:blast|explosion|disaster|fire)\b",
    r"\bcauses? (?:of (?:\w+ ){1,4})?(?:is |are |was |remains? |still |yet )*(?:unknown|unclear|undetermined|under investigation|not (?:yet )?(?:known|clear))\b", r"\bunknown causes?\b",
    r"سقوط (?:جدار|من)|انهيار|غرق|صعق|حريق|حرائق|حادث|تدهور (?:حافلة|سيارة|شاحنة)|اختناق|تسرب غاز|أسطوانة غاز|لأسباب مجهولة|أسباب(?:ه|ها)? (?:مجهولة|غير معروفة)",
    r"שריפ\w*|תאונ\w*|התהפכ\w*|קריסת")
# Who did it. One of these words beside the accident keeps the event.
_DONE_BY = _rx(
    r"\battack(?:s|ed|ers?|ing)?\b", r"\bassail\w*\b", r"\bassault\w*\b", r"\bambush\w*\b", r"\braid(?:s|ed|ers|ing)?\b", r"\bbomb\w*\b", r"\bied\b", r"\bexplosive (?:devices?|belts?)\b", r"\bbooby[- ]trap\w*\b", r"\bsuicide\b", r"\bgrenades?\b", r"\brockets?\b", r"\bmissiles?\b", r"\bdrones? (?:hits?|targets?|strikes?|struck|drops?)\b", r"\bstruck by (?:an? )?(?:\w+ )?drones?\b",
    r"\bgunm[ae]n\b", r"\bmilitants?\b", r"\bterroris\w*\b", r"\binsurgents?\b", r"\bjihad\w*\b", r"(?<!fire )(?<!fire-)\bfighters\b", r"\bmilitias?\b", r"\barmed (?:men|groups?|gangs?|factions?)\b", r"\b(?:isis|isil|daesh|islamic state)\b", r"\bclaim\w* (?:\w+ ){0,2}?(?:responsibility|attack)\b", r"\bresponsibility (?:is |was )?claimed\b",
    r"\bshoot(?:s|ing|ings)?\b", r"\bshot (?:dead|at|by|down|and)\b", r"\bshots\b", r"\bsnip\w*\b", r"\b(?:open(?:s|ed|ing)?|exchang\w*(?: of)?|trad(?:es?|ed|ing)|under|return(?:s|ed)?|cross|tank|sniper|machine[- ]gun|army|government|regime|rebel|hostile|enemy|live|sdf|militia|tribal) fire\b", r"\b(?:troops|soldiers?|police|army|forces|guards?|snipers?|men|patrols?|tanks?|jets?|warplanes?|idf|israel) (?:\w+ )?fires? (?:at|on|in|into)\b",
    r"\bstrikes? (?:on|by|from)\b", r"\bfighting\b", r"\bskirmish\w*\b", r"\b(?:forces|troops|army|tribes?m?e?n?) (?:\w+ ){0,2}?storm(?:s|ed)?\b", r"\bmassacres?\b", r"\barson\w*\b", r"\btorch(?:ed|es|ing)\b", r"\bset(?:s|ting)? (?:[\w'’-]+ ){0,4}?(?:fire to|on fire|ablaze|alight)\b", r"\bsabotage\b",
    r"هجوم|هاجم|مسلح|إطلاق نار|إطلاق النار|عبوة|مفخخة|انتحاري|تفجير|قذيفة|قذائف|صاروخ|قنبلة|كمين|اغتيال|يتبنى|تتبنى|تبنى|تبنت|داعش|إرهابي|مفتعل|رصاص|استهداف|هجمات",
    r"פיגוע|מחבל\w*|ירי|מטען|הצתה")
_NO_ATTACK = _rx(
    r"\b(?:no|not|without)\b(?:[ -]+(?:an?|any|the|of|to|by|signs?|evidence|linked|related|caused|result|act|israeli|iranian|iran|turkish|suspected))*[ -]+(?:attacks?|strikes?|missiles?|drones?|bombs?|bombing|terror\w*|sabotage|arson|militants?)\b(?:,? (?:is |was )?suspected)?",
    r"\brul(?:es?|ed|ing) out (?:\w+ ){0,3}?(?:attacks?|strikes?|terror\w*|sabotage|arson|bomb\w*)\b", r"(?:ليس|لا|دون|من دون) (?:\w+ )?(?:هجوم\w*|عمل\w* إرهابي\w*|تفجير\w*)", r"ينفي (?:\w+ ){0,2}?(?:هجوم\w*|استهداف\w*)")


def an_accident(h):
    """The headline tells of a fire, a crash or a collapse, and names nobody who caused it."""
    if not _ACCIDENT.search(_CEASEFIRE.sub(' ', h)):
        return False
    t = _SW.clean(_NO_ATTACK.sub(' ', h))
    return not (_ARMED.search(t) or _DONE_BY.search(t) or _SW.acted(t))


_OLD = _rx(r"\banniversary\b", r"\byears? (?:after|since|ago|on)\b", r"\bin (?:20[01]\d|202[0-5])\b", r"\bsince 20\d\d\b", r"\blook(?:ing)? back\b", r"\btimeline\b", r"\bso far this year\b", r"\bthis year\b", r"ذكرى",
           # a review, a digest or a running count: old events, told again
           r"\b(?:monthly|weekly|annual|yearly|year-end|quarterly) (?:review|report|round-?up|summary|update|recap|digest)\b", r"\b(?:round-?up|recap|year in review|in review)\b", r"^syria in 20\d\d\b", r"\bsince the (?:start|beginning)\b",
           r"\b\d{2,} (?:attacks|operations|incidents)\b", r"\d{2,} (?:هجوماً|هجوما|عملية)", r"(?:ون|ين|عشر|مئة|مائة) (?:هجوماً|هجوما|عملية)", r"منذ (?:بداية|مطلع)|خلال (?:عام|العام|شهر|أشهر)|حصيلة")

# ── Events ──────────────────────────────────────────────────────────────
_CLASH = (r"\bclash\w*\b", r"\bfighting\b(?! (?:corruption|crime|fires?|poverty|drugs?))", r"\b(?:exchang\w*|trad(?:es?|ed|ing)) (?:of )?(?:gun)?fire\b", r"\bfire ?fights?\b", r"\bgun ?(?:fire|fight|battle)s?\b", r"\bskirmish\w*\b", r"اشتباك|مواجهات")
_FIRE = (r"\bshell(?:s|ed|ing)?\b(?! (?:company|companies|firms?|shock|oil|plc))", r"\bmortars?\b", r"\bartillery\b", r"\bbombard\w*\b", r"\bdrone (?:strikes?|attacks?)\b", r"\bair ?strikes?\b", r"\bair raids?\b", r"\bbomb(?:s|ed|ing)\b", r"قصف|غارة|غارات|مسيّرة|طائرة مسيرة|مسيرة (?:تستهدف|تقصف|إسرائيلية|تركية|انتحارية|مجهولة)")
_HURT = (r"\bkill(?:s|ed|ing)?\b", r"\bwound(?:s|ed|ing)?\b", r"\bdead\b", r"\bshoot(?:s|ing)?\b", r"\bshot (?:dead|at|and)\b", r"\bambush\w*\b", r"\battack(?:s|ed)?\b", r"مقتل|إصابة|جرحى|هجوم|كمين")
_ACT = _rx(*(_CLASH + _FIRE + _HURT))
_RAID = _rx(
    r"\bincursions?\b", r"\braid(?:s|ed|ing)?\b", r"\bstorm(?:s|ed)?\b", r"\b(?:detain|arrest|abduct|kidnap|seiz)\w*\b", r"\babduction\b", r"\bcheckpoints?\b", r"\bbulldoz\w*\b", r"\bopens? fire\b", r"\bopened fire\b", r"\bfires? (?:on|at)\b",
    r"\b(?:enters?|entered|advances?|advanced|push(?:es|ed)?|thrusts?|moves?|moved) (?:\w+ ){0,3}?(?:into|toward|towards|in|deeper)\b", r"\b(?:strikes?|struck|hits?|targets?)\b", r"\b(?:pound|pummel)\w*\b", r"\bdestroy\w*\b",
    r"(?<!\w)(?:[يت]ستهدف|استهدفت?|[يت]ضرب|ضربت|[يت]غير على)(?!\w)|(?<!\w)ضرب(?:ة|ات) (?:جوية|صاروخية|إسرائيلية|اسرائيلية)",
    r"توغل|اقتحام|تقتحم|تتوغل|اعتقال|تعتقل|(?:نصب|تنصب|ينصب|أقام\w*|تقيم) (?:\w+ )?حاجز|تجريف", r"פשיט\w*|פשט[הו]|תקיפ\w*|תקפ[הו]|תקף|עצר(?:ה|ו)?\b|ירי\b|הפציצ?\w*")
_OFFENSIVE = _rx(
    r"\b(?:launch(?:es|ed)?|begins?|began|starts?|started|widens?) (?:\w+ ){0,3}?(?:offensive|invasion|(?:ground|cross-border|military) operation|assault)\b", r"\b(?:ground|major|military) offensive\b", r"\b(?:in|with|as) (?:a |the )?(?:(?:new|fresh|major|ground|cross-border|surprise) )+(?:offensive|assault|incursion|invasion)\b", r"\binvad(?:es?|ed)\b",
    r"\b(?:captures?|captured|seizes? control|takes? control|took control|overruns?|overran)\b", r"هجوم بري|عملية برية|يسيطر على|تسيطر على")
_MASSING = _rx(r"\b(?:mass|amass)(?:es|ed|ing)? (?:\w+ ){0,2}?(?:troops|forces|tanks|armou?r)\b", r"\btroops? mass(?:es|ed|ing)?\b", r"\bbuild(?:s|ing)?-?[ -]?up of (?:troops|forces)\b", r"\b(?:troop|military) build-?up\b", r"\breinforc(?:es|ed|ements)\b", r"حشود|تعزيزات")
_SMUGGLING = _rx(r"\bsmuggl\w*\b", r"\bseiz\w*\b", r"\bintercept\w*\b", r"\bfoil\w*\b", r"\bthwart\w*\b", r"\bdeploy\w*\b", r"\breinforc\w*\b", r"\btighten\w*\b", r"\bclos(?:es|ed|ure)\b", r"\btunnels?\b", r"\barms\b", r"\bweapons?\b", r"تهريب|ضبط|إحباط|انتشار|أسلحة")
# Police work against smugglers is talk. Hizballah in a fight, or a soldier who is hurt, is an event.
_SMUGGLERS_FIGHT = _rx(r"\bhe[sz]bollah\b", r"\bhi[zs]b[aou]llah\b", r"\bclash\w*\b", r"\b(?:kills?|killed|wounds?|wounded|shoots?|shot) (?:[\w-]+ ){0,3}?(?:soldiers?|troops|border guards?|officers?)\b", r"\b(?:soldiers?|troops|border guards?|officers?) (?:\w+ ){0,2}?(?:killed|wounded|shot|dead)\b")
_KURD_TALK = _rx(r"\bintegrat\w*\b", r"\bstall\w*\b", r"\bsuspend\w*\b", r"\bdeadline\b", r"\bcollapse\w*\b", r"\breject\w*\b", r"\bautonom\w*\b", r"\bfederal\w*\b", r"\bprotest\w*\b", r"\bdecentrali[sz]\w*\b", r"\bdissol\w*\b", r"دمج|اندماج|لامركزية")
_SUWAYDA_TALK = _rx(r"\bautonom\w*\b", r"\bindependen\w*\b", r"\bseparat\w*\b", r"\bsecession\w*\b", r"\bself-determination\b", r"\btruce\b", r"\bceasefire\b", r"\bprotect\w*\b", r"\babandon\w*\b", r"\bblockade\b", r"\bsiege\b", r"\bagreement\b", r"انفصال|استقلال|هدنة|حصار")
_TURKEY_TALK = _rx(r"\boperation\b", r"\bbases?\b", r"\btroops\b", r"\bforces\b", r"\bwithdraw\w*\b", r"\bair defen[cs]e", r"\boffensive\b", r"عملية|انسحاب|قواعد")
_TURKEY_HOME = _rx(r"\b(?:in|near) (?:\w+ ){0,3}?(?:istanbul|kayseri|izmir|gaziantep|antalya|bursa|adana|hatay|kilis|konya)\b", r"\bsyrian (?:shops|businesses|homes|refugees?|students?|workers?)\b")
# Turkish troops who cross the border are an incursion; a supply convoy, a patrol or a drill is routine.
_TROOPS = r"(?:troops|forces|army|tanks|soldiers|commandos|armou?r|military|armou?red vehicles)"
_TURKEY_ENTERS = _rx(
    r"\b(?:turkish|turkey(?:['’]s)?|t[uü]rkiye(?:['’]s)?) (?:\w+ ){0,2}?" + _TROOPS + r"\b(?:(?!\b(?:as|while|when|says?|said|after|before|watch\w*|welcomes?|let|allow\w*)\b)[^.]){0,40}\b(?:cross(?:es|ed|ing)?|enter(?:s|ed|ing)?|advanc(?:es?|ed|ing)|push(?:es|ed|ing)?|roll(?:s|ed|ing)?|pour(?:s|ed|ing)?|mov(?:es?|ed|ing) (?:into|in on)|storm(?:s|ed|ing)?)\b[^.]{0,25}\b(?:syrian?|" + _SYRIA.pattern.split('|', 1)[1] + r")",
    r"\bturkish (?:ground |military |cross-border |army )?(?:incursion|invasion)\b", r"توغل تركي|القوات التركية (?:تتوغل|تدخل|تتقدم)|الجيش التركي (?:يتوغل|يدخل|يتقدم)")
_TURKEY_SENDS = _rx(r"\b(?:turkey|t[uü]rkiye|ankara) (?:sends?|sent|deploys?|deployed|moves?|moved|pushes|pushed|rolls?|rolled) (?:\w+ ){0,3}?" + _TROOPS + r"\b[^.]{0,15}\b(?:into|across|to)\b")
_ROUTINE = _rx(r"\bconvoys?\b", r"\bsuppl(?:y|ies)\b", r"\blogistic\w*\b", r"\bpatrols?\b", r"\brotation\b", r"\baid\b", r"\btrucks?\b", r"\b(?:drills?|exercises?|training)\b", r"\bwithdraw\w*\b", r"\bpull(?:s|ed|ing)? (?:out|back)\b", r"\bleav(?:e|es|ing)\b", r"\bback into turkey\b", r"\btomb\b", r"\b(?:re-?build\w*|reconstruct\w*|humanitarian|relief)\b", r"رتل|دورية")
_LEAVES_DEAL = _rx(
    r"\b(?:quits?|withdr[ae]w(?:s|n|ing|al)?|pull(?:s|ed|ing)?|walk(?:s|ed|ing)?|back(?:s|ed|ing)? (?:out|away)|exit(?:s|ed|ing)?|abandon(?:s|ed|ing)?|scrap(?:s|ped)?|tears? up|tore up|cancel(?:s|led|ed)?|annul(?:s|led)?|terminat(?:es|ed)|leaves?|left) (?:out of |out |away from |from )?"
    + _STEP + r"(?:deals?|agreements?|accords?|pacts?|merger|integration(?: (?:deal|agreement|process|talks|plan))?)\b(?! (?:deal|agreement|process|talks|plan|unfinished|incomplete|open|uncertain|unclear))(?!.{0,30}\b(?:in doubt|in limbo|at risk|hanging|on hold)\b)",
    r"(?:ينسحب|تنسحب|انسحاب|انسحبت) من (?:اتفاق|الاتفاق)")
_ISIS_TAKES = _rx(r"\bprison break\b", r"\bjailbreak\b", r"\bprisoners? (?:escape|flee|break out)\w*\b", r"\bmass (?:escape|casualty)\b", r"\b(?:isis|islamic state|isil|daesh)\b (?:\w+ ){0,3}?(?:captures?|captured|overruns?|overran|takes? control|seizes? (?:town|village|city|control))\b", r"\bstorms? (?:\w+ ){0,2}?prison\b")
_ISIS_TARGET = _rx(r"\b(?:kill(?:s|ed)?|hits?|struck|bombs|bombed|pounds?|targets?|targeted|targeting|arrest\w*|captur\w*|detain\w*|dismantl\w*|foil\w*|thwart\w*|bust\w*|eliminat\w*|neutrali[sz]\w*|strikes?|raids?|operation|crackdown|against)\s+(?:[\w'-]+\s+){0,3}?(?:isis|islamic state|isil|daesh)\b", r"\b(?:isis|islamic state|isil|daesh)\b[^.]{0,40}\b(?:arrested|captured|detained|eliminated|neutrali[sz]ed|dismantled|foiled)\b", r"اعتقال|القبض|تفكيك|إحباط")
_NUM = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve'.split())}
_NUM.update({'dozens': 24, 'scores': 40, 'dozen': 12, 'hundreds': 200})
_N = r"(\d{1,3}(?![\d,-])|" + '|'.join(k for k in _NUM if k != 'zero') + r")"
_DEATHS = (re.compile(r"\bkill(?:s|ed|ing)?\s+(?:at least |more than |over |up to |about |some |nearly )?" + _N + r"\b(?! (?:years?|days?|weeks?))", re.I),
           re.compile(r"\b" + _N + r"\s+(?:[\w'-]+\s+){0,4}?(?:killed|dead|die|died|slain)\b", re.I),
           re.compile(r"\bdeath toll\b[^.]{0,20}?\b" + _N + r"\b", re.I))


def deaths(head):
    """The largest number of people that a headline reports killed. 0 when it gives none."""
    out = 0
    for rx in _DEATHS:
        for m in rx.finditer(head):
            v = m.group(1).lower()
            out = max(out, int(v) if v.isdigit() else _NUM.get(v, 0))
    return out


# ── The six flashpoints: what the page says ─────────────────────────────
LINES = {
    'suwayda': {
        'icon': '🏔️', 'name': 'Suwayda and the Druze', 'short': 'Suwayda',
        'now': 'A Druze force called the National Guard holds Suwayda city. Government forces are outside it, and no deal ends the standoff.',
        'spark': 'Government and Druze forces start a real battle, or government troops enter the city.',
        'neighbors': [
            ('🇮🇱', 'Israel', 'It says that it protects the Druze. It struck Damascus over Suwayda in July 2025 and could strike again.'),
            ('🇱🇧', 'Lebanon', 'Its own Druze community would feel the shock, in a country that is already under strain.'),
            ('🇯🇴', 'Jordan', 'Suwayda is on its border. Fighting there opens the way for drug and weapons smugglers.')]},
    'israel': {
        'icon': '🔷', 'name': 'Israel in southern Syria', 'short': 'Israel in the south',
        'now': 'Israeli troops have held ground in southern Syria since December 2024. They raid villages in Quneitra and Daraa and detain people.',
        'spark': 'Israel strikes the Syrian army or Damascus, or its troops push past the southern border area.',
        'neighbors': [
            ('🇱🇧', 'Lebanon', 'The same border area joins both fronts. A new push in Syria puts pressure on Hizballah from the east.'),
            ('🇹🇷', 'Turkey', 'It backs Damascus and has troops in the north. A wider Israeli campaign brings two strong armies closer to a clash.'),
            ('🇮🇱', 'Israel', 'A deeper hold can end the security talks and open one more front to defend.')]},
    'isis': {
        'icon': '⚫', 'name': 'What is left of ISIS', 'short': 'ISIS',
        'now': 'ISIS holds no towns. Small cells hide in the desert and the cities, and they attack soldiers, police and places of worship.',
        'spark': 'ISIS takes a town, frees prisoners, or kills five or more people in one attack.',
        'neighbors': [
            ('🇮🇶', 'Iraq', 'The two countries share a long desert border. Fighters who get out in Syria can reach Anbar and Nineveh.'),
            ('🇯🇴', 'Jordan', 'It has struck inside Syria after attacks at home, and it could do so again.'),
            ('🟡', 'Kurdish areas', 'Camps and prisons for ISIS families and fighters have been there for years. A fight nearby is a chance to escape.')]},
    'turkey': {
        'icon': '🇹🇷', 'name': 'Turkey in the north', 'short': 'Turkey',
        'now': 'Turkey keeps troops and bases in northern Syria. It says that they stay until it sees no more threat from Kurdish fighters.',
        'spark': 'Turkey starts a new ground offensive.',
        'neighbors': [
            ('🟡', 'Kurdish areas', 'They would be the target. The deal to join the Syrian army would probably fail.'),
            ('🇮🇶', 'Iraq', 'Turkey also fights Kurdish fighters in northern Iraq. A new campaign can cross that border.'),
            ('🇮🇱', 'Israel', 'It sees more Turkish forces in Syria, above all air defenses, as a threat to its own jets.')]},
    'kurds': {
        'icon': '🟡', 'name': 'The Kurds in the northeast', 'short': 'the Kurds',
        'now': 'The main Kurdish force, the SDF, dissolved in August 2026 and agreed to join the state. The two sides promised to finish by the end of 2026.',
        'spark': 'Government and Kurdish forces fight again, or Kurdish leaders leave the deal.',
        'neighbors': [
            ('🇹🇷', 'Turkey', 'If the deal fails, Turkey can say that it has a reason to attack. The peace talks with its own Kurds would suffer.'),
            ('🇮🇶', 'Iraq', 'Families could flee to the Kurdistan Region, and Baghdad would worry about its own border.'),
            ('⚫', 'ISIS', 'It gains when the two forces that hunt it fight each other.')]},
    'lebanon_border': {
        'icon': '🇱🇧', 'name': 'The border with Lebanon', 'short': 'the Lebanon border',
        'now': 'Syrian forces are on the border. They say that they are there to stop smuggling, above all weapons for Hizballah.',
        'spark': 'Syrian forces and Hizballah fight on the border, or Syrian troops enter Lebanon.',
        'neighbors': [
            ('🇱🇧', 'Lebanon', 'A border fight would pull the Lebanese army away from the south and from Beirut. Many Lebanese remember the Syrian army’s long stay.'),
            ('🇮🇱', 'Israel', 'It strikes this border when it sees weapons move. A strike can hit Syrian troops by mistake.'),
            ('🇮🇶', 'Iraq', 'Iran’s weapons for Hizballah come through Iraq. When Syria closes the road, pressure moves to the Iraqi side.')]},
}
ORDER = ('suwayda', 'israel', 'isis', 'turkey', 'kurds', 'lebanon_border')
CHECKED = '2026-12-26'          # the day that a person or a session last checked the `now` lines

STATUS = {'quiet': 'Quiet', 'talk': 'In the news', 'reported': 'One report', 'active': 'Active', 'breached': 'Red line crossed'}


# ── Other red lines: a headline phrase, and two outlets ─────────────────
OTHER = {
    'hts_governance_collapse': [_rx(
        r"\b(?:sharaa|syrian? (?:government|president)|damascus)\b[^.]{0,40}\b(?:overthrown|toppled|ousted|loses control|falls to)\b", r"\bcoup (?:attempt )?(?:in|against) (?:syria|damascus|sharaa)\b",
        r"\bsyrian? (?:government|state) collapses\b", r"\b(?:sharaa|syrian president) (?:assassinated|killed)\b", r"\bdamascus falls\b", r"انقلاب في (?:سوريا|دمشق)")],
    'iran_reentry_syria': [_rx(
        r"\b(?:irgc|iranian (?:troops|forces|militias?)|iran-backed (?:militias?|fighters)|quds force)\b[^.]{0,40}\b(?:returns?|re-?enters?|deploys?|re-?establish\w*|move[sd]? (?:back )?into)\b[^.]{0,30}\bsyria",
        r"\biran (?:returns|sends (?:troops|fighters|militias)) (?:\w+ ){0,2}?to syria\b")],
    'foreign_fighter_integration': [_rx(r"\bforeign (?:fighters?|jihadists?)\b", r"\buyghurs?\b", r"\bturk[ie]stan islamic\b", r"مقاتل\w* أجانب"),
                                    _rx(r"\bdefen[cs]e ministry\b", r"\bsyrian army\b", r"\bnew army\b", r"\bmilitary ranks?\b", r"\bofficers?\b", r"وزارة الدفاع|الجيش السوري")],
    'syria_lebanon_pressure': [_rx(r"\bsyrian?\b", r"\bdamascus\b", r"\bsharaa\b", r"سوري|دمشق"),
                               _rx(r"\bdisarm\w*\b[^.]{0,30}\b(?:hezbollah|hizballah|hizbullah)\b", r"\b(?:hezbollah|hizballah|hizbullah)\b[^.]{0,30}\bdisarm\w*\b", r"\b(?:troops|forces|army) (?:in|into|to) lebanon\b", r"\brole in lebanon\b", r"نزع سلاح حزب الله")],
}


def headline(a):
    """The headline as the reader sees it: no publisher's name, no feed label. A
    Telegram post arrives as one long title, so only its first lines are read."""
    h = ' '.join(str(_ER.headline_of(a) or '').split())
    tail = str(a.get('title') or '').rsplit(' - ', 1)[-1].strip().lower()
    if tail and h.lower().endswith(' - ' + tail):
        h = h[:-(len(tail) + 3)]
    h = re.sub(r"\s+[|｜]\s+[^|｜]{1,40}$", '', h)      # "... | Syria TV": the outlet's name is not the event's place
    h = re.sub(r"^(?:shafaq news|breaking|watch|video|exclusive)\s*(?:\.\.+|[:|])\s*", '', h, flags=re.I)
    return h[:240]


def _event(h):
    if _WORDS_ONLY.search(h) or _IDIOM.search(h):
        return False
    if an_accident(h) or _HO.is_handover(h):
        return False
    return not _NOT_WAR.search(h) or bool(_ARMED.search(h))


def classify(h):
    """(flashpoint, tier) for one headline. tier: 'grave', 'act', 'talk' or None."""
    if not h or _OLD.search(h) or not (_SYRIA.search(h) or _NORTHEAST.search(h) or _KURDS.search(h) and re.search(r"\bintegration\b", h, re.I)):
        return None, None
    if _ELSEWHERE.search(h) and not _PLACE.search(h):
        return None, None
    n, real = deaths(h), _event(h)

    # Israel acting on Syrian ground is Israel's line, also when the headline names Hizballah or the border.
    israel_here = real and _ISRAEL.search(h) and _israel_acts(h) and (_RAID.search(h) or _ACT.search(h)) and (
        _PLACE.search(h) or _PLACE_AR.search(h) or re.search(r"\bsyrian?[-– ]+(?:lebanon|lebanese)\b[^.]{0,10}\b(?:border|crossing)", h, re.I))

    # An Israeli strike in Lebanon is Lebanon's event, also when the dead are Syrians. It counts here
    # when it is on the border, hits Syrian forces, or hits Syria too.
    if not israel_here and _ISRAEL.search(h) and _IN_LEBANON.search(h) and (_ACT.search(h) or _RAID.search(h)) and _israel_acts(h) and not (
            _BORDER.search(h) or _SYRIA_TOO.search(h) or re.search(r"\bsyrian (?:army|forces|troops|soldiers?|officers?|guards?|patrol)\b|الجيش السوري|القوات السورية|جنود سوري", h, re.I)):
        return None, None

    # The Lebanon border first: Syria, Lebanon or Hizballah, and a border, a force or weapons.
    if not israel_here and _LEBANON.search(h) and (_SMUGGLING.search(h) or _ACT.search(h) or re.search(r"\bborder\b|\b(?:into|enter\w*) lebanon\b|حدود", h, re.I)):
        syrian = re.search(r"\bsyrian? (?:army|forces|troops|soldiers?|officers?|guards?|patrol|border|security)\b|\bsyria\b|الجيش السوري|سوري", h, re.I)
        if syrian:
            if real and re.search(r"\bsyrian? (?:army|forces|troops|tanks)\b[^.]{0,25}\b(?:enter\w*|cross\w*|advance\w*|push\w*|move[sd]?) (?:\w+ ){0,2}?(?:into |in |to )?lebanon\b(?!['’]?s? (?:border|frontier))", h, re.I):
                return 'lebanon_border', 'grave'
            if real and _ACT.search(h) and (not re.search(r"\bsmugglers?\b", h, re.I) or _SMUGGLERS_FIGHT.search(h)):
                return 'lebanon_border', 'grave' if n >= GRAVE_DEATHS else 'act'
            return 'lebanon_border', 'talk'

    if _ISIS.search(h):
        if real and _ISIS_TAKES.search(h):
            return 'isis', 'grave'
        if real and _isis_attacked(h):
            return 'isis', 'grave' if n >= GRAVE_DEATHS else 'act'
        return 'isis', 'talk'

    if _ISRAEL.search(h) and not re.search(r"\b(?:thanks?|credits?) israel\b", h, re.I):
        if real and _strikes_state(h):
            return 'israel', 'grave'
        if real and (_RAID.search(h) or _ACT.search(h)) and _israel_acts(h):
            return 'israel', 'grave' if n >= GRAVE_DEATHS else 'act'
        if not (_SUWAYDA.search(h) or _DRUZE.search(h)):
            return 'israel', 'talk'

    # A ministry's running count ("neutralized 12") is not an event. An old strike story with a
    # new date is caught later, by _one_day.
    if _TURKEY.search(h) and (_TURKEY_HOME.search(h) or re.search(r"\bneutrali[sz]\w*\b", h, re.I)):
        if not (_SUWAYDA.search(h) or _DRUZE.search(h)):
            return None, None
    elif _TURKEY.search(h):
        routine = _ROUTINE.search(h)
        if real and (_OFFENSIVE.search(h) or _TURKEY_ENTERS.search(h) and not routine):
            return 'turkey', 'grave'
        if real and _TURKEY_SENDS.search(h) and not routine:
            return 'turkey', 'act'
        if real and (_rx(*_FIRE).search(h) or _MASSING.search(h) and not routine or re.search(r"\b(?:turkish|turkey)\b[^.]{0,40}\b(?:strikes?|struck|hits?|pounds?|pounded|bombs|kills?|attacks?|shells?)\b|(?:طائرات|مسي[ّ]?رات|مقاتلات|طيران) (?:ال)?تركي\w* (?:حربية |مسيرة )?(?:[يت]ستهدف|استهدفت|[يت]ضرب|ضربت)|\bturkish (?:drones?|jets?|warplanes?|fire|army|forces|troops)\b[^.]{0,25}\bkilled\b", h, re.I)):
            return 'turkey', 'grave' if n >= GRAVE_DEATHS else 'act'
        if not _KURDS.search(h):
            return ('turkey', 'talk') if _TURKEY_TALK.search(h) else (None, None)

    if _SUWAYDA.search(h) or _DRUZE.search(h):
        if real and (_OFFENSIVE.search(h) or re.search(_FORCE + r"[^.]{0,30}\b(?:enters?|entered|storm(?:s|ed)?|advances?|advanced|push(?:es|ed)? (?:deeper|into|toward|towards))\b", h, re.I)):
            return 'suwayda', 'grave'
        if real and _ACT.search(h):
            return 'suwayda', 'grave' if n >= GRAVE_DEATHS else 'act'
        return 'suwayda', 'talk'

    if _KURDS.search(h) or _NORTHEAST.search(h):
        named = _KURDS.search(h)
        if real and named and (_OFFENSIVE.search(h) or re.search(r"\bdeclar\w* (?:\w+ ){0,2}?(?:independence|autonomy|general mobili[sz]ation|federal region)\b", h, re.I) or _LEAVES_DEAL.search(h)):
            return 'kurds', 'grave'
        if real and named and _ACT.search(h):
            return 'kurds', 'grave' if n >= GRAVE_DEATHS else 'act'
        if named and _KURD_TALK.search(h):
            return 'kurds', 'talk'
    return None, None


_ISRAEL_HOME = _rx(
    r"\bisraeli (?:police|court|prosecutors?|customs|judge)\b", r"\b(?:israeli?|idf|shin bet)\b[^.]{0,20}\b(?:arrests?|arrested|detains?|charges?|jails?) (?:\w+ ){0,2}?(?:soldiers?|reservists?|officers?|israelis?|citizens?|smugglers?)\b",
    r"\bisraeli?\b[^.]{0,20}\b(?:releas(?:es|ed|ing)|frees|freed|hands? over|returns?|returned)\b", r"جاسوس|تجسس|لصالح إسرائيل|عميل|تفرج|يفرج|أفرج\w*",
    r"משטר\w*|הבר[יח]\w*|שחרר\w*|תקף את (?!עמד|מטר|צבא)|עצר(?:ה|ו)? (?:חייל|אזרח|ישראלי)")


def _israel_acts(h):
    """Israel is the one that acts: 'Israeli forces raid', 'raided by Israel', 'an Israeli incursion'.
    Not its police at home, and not a release."""
    if _ISRAEL_HOME.search(h):
        return False
    return bool(re.search(r"\b(?:israeli?|idf)\b[^.]{0,70}\b(?:incursions?|raid\w*|storm\w*|detain\w*|arrest\w*|abduct\w*|kidnap\w*|seiz\w*|checkpoints?|bulldoz\w*|fires?|opens? fire|opened fire|shell\w*|strikes?|struck|air ?strikes?|bomb\w*|pound\w*|pummel\w*|hits?|targets?|destroy\w*|kill\w*|wound\w*|shoots?|shot|shooting|enter\w*|advance\w*|push\w*|thrust\w*|artillery)\b"
                          r"|\b(?:by|during|in) (?:an? |the )?israeli?\b|(?:إسرائيل|اسرائيل|الاحتلال)|ישראל|צה\"ל", h, re.I))


def _strikes_state(h):
    hit = r"(?:strikes?|struck|air ?strikes?|bomb(?:s|ed)?|pound(?:s|ed)?|hits?|targets?|attacks?|shells?)"
    if _ISRAEL_HOME.search(h):
        return False
    what = r"(?:damascus(?! (?:claims?|says|over))|air ?bases?|airport|palace|defen[cs]e ministry|" + _STATE + r")"
    return bool(re.search(r"\b(?:israeli?|idf)\b[^.]{0,40}\b" + hit + r"\b[^.]{0,40}\b" + what, h, re.I)
                or re.search(r"\b(?:israeli?|idf)\b[^.]{0,60}\b(?:advance|push|march|move)\w* (?:\w+ ){0,2}?(?:on|toward|towards) damascus\b", h, re.I))


def _isis_attacked(h):
    """ISIS is the attacker. The shared reader of the Islamic State wheel line decides;
    without it, the words around the name do."""
    if _ISIS_TARGET.search(h):
        return False                   # forces that kill or arrest ISIS members: pressure on the group
    try:
        import network_spokes
        got = network_spokes.threads_in('isis', 'syria', h)
        if got is not None:
            return 'attack' in got
    except Exception:
        pass
    return bool(_ACT.search(h)) and not _ISIS_TARGET.search(h)


# ── Reading ─────────────────────────────────────────────────────────────
def _when(a, now):
    try:
        from recency_gate import parse_published
        return parse_published(str(a.get('published') or ''), now=now)
    except Exception:
        return None


def _redated(a):
    try:
        from redated import is_redated
        return is_redated(a)
    except Exception:
        return False


def _safe_url(u):
    u = str(u or '')
    return u if re.match(r'https?://[^\s"\'<>]+$', u) else ''


def _status(act, grave, talk):
    if len(grave) >= 2:
        return 'breached', 4
    if len(act | grave) >= 2:
        return 'active', 3
    if act or grave:
        return 'reported', 2
    if talk:
        return 'talk', 2 if len(talk) >= 2 else 1
    return 'quiet', 0


def _plural(n, word):
    return '%d %s%s' % (n, word, '' if n == 1 else 's')


def _this_week(status, n):
    return {
        'breached': 'The red line is crossed. %s report it this week.' % _plural(n, 'outlet'),
        'active': '%s report events this week.' % _plural(n, 'outlet'),
        'reported': 'One outlet reports an event this week. No second outlet confirms it yet.',
        'talk': 'It is in the news this week, but we found no report of a new event.',
        'quiet': 'We found no report this week. That does not mean that nothing happened.',
    }[status]


def read(articles, now=None):
    """The six flashpoints and the other red lines, from articles already fetched.
    Never raises on one bad article."""
    now = now or datetime.now(timezone.utc)
    ev = {k: {'grave': {}, 'act': {}, 'talk': {}, 'items': []} for k in ORDER}
    other, seen, n_read = {k: {} for k in OTHER}, set(), 0
    for a in articles or []:
        try:
            if not isinstance(a, dict) or _redated(a):
                continue
            h = headline(a)
            key = re.sub(r'\W+', '', h.lower())[:90]
            if not key:
                continue
            when = _when(a, now)
            if when is None or when < now - timedelta(days=WINDOW_DAYS) or when > now + timedelta(days=1):
                continue
            outlet = _ER.outlet_of(a)
            if outlet == 'unknown' or (key, outlet) in seen:
                continue
            seen.add((key, outlet))
            n_read += 1
            if _event(h) and not _OLD.search(h):
                for rid, need in OTHER.items():
                    if all(rx.search(h) for rx in need):
                        other[rid].setdefault(outlet, h[:140])
            fid, tier = classify(h)
            if not tier:
                continue
            ev[fid][tier].setdefault(outlet, h[:140])
            ev[fid]['items'].append({'title': h[:160], 'outlet': _outlet_name(a), 'url': _safe_url(a.get('url')),
                                     'published': when.isoformat(), 'tier': tier})
        except Exception:
            continue
    lines = []
    _one_day(ev['turkey'], now)
    for fid in ORDER:
        e, cfg = ev[fid], LINES[fid]
        status, level = _status(set(e['act']), set(e['grave']), set(e['talk']))
        want = {'breached': ('grave',), 'active': ('grave', 'act'), 'reported': ('grave', 'act')}.get(status, ('talk',))
        rank = {'grave': 0, 'act': 1, 'talk': 2}
        picked, used = [], set()
        for it in sorted((i for i in e['items'] if i['tier'] in want),
                         key=lambda i: (rank[i['tier']], 0 if i['title'].isascii() or re.match(r"[\x00-\u024f\u2010-\u2030]+$", i['title']) else 1, _neg(i['published']))):
            if it['outlet'] not in used:
                used.add(it['outlet'])
                picked.append(it)
            if len(picked) == 3:
                break
        event_outlets = set(e['grave']) if status == 'breached' else set(e['act']) | set(e['grave'])
        lines.append({
            'id': fid, 'icon': cfg['icon'], 'name': cfg['name'], 'short': cfg['short'],
            'status': status, 'status_text': STATUS[status], 'level': level,
            'outlets': len(event_outlets), 'this_week': _this_week(status, len(event_outlets)),
            'now': cfg['now'], 'spark': cfg['spark'],
            'neighbors': [{'flag': f, 'name': n, 'effect': t} for f, n, t in cfg['neighbors']],
            'headlines': picked,
        })
    top = max([l['level'] for l in lines] + [0])
    return {'version': __version__, 'read': n_read, 'window_days': WINDOW_DAYS, 'checked': CHECKED,
            'level': top, 'lines': lines, 'other': other, 'top_line': top_line(lines)}


def _one_day(e, now, hours=24):
    """Google News often gives old Turkish strikes a new date, on a different day for each
    outlet. A new strike is on many outlets within a day. So only the largest group of
    outlets inside one day counts, and a report that is still alone after a day is left out."""
    acts = [(datetime.fromisoformat(i['published']), i) for i in e['items'] if i['tier'] in ('act', 'grave')]
    best = []
    for t0, _ in acts:
        group = [(t, i) for t, i in acts if t0 <= t <= t0 + timedelta(hours=hours)]
        if len({i['outlet'] for _, i in group}) > len({i['outlet'] for _, i in best}):
            best = group
    if len({i['outlet'] for _, i in best}) < 2:
        best = [(t, i) for t, i in acts if t > now - timedelta(hours=hours)]
    keep = [i for _, i in best]
    e['items'] = [i for i in e['items'] if i['tier'] == 'talk'] + keep
    for tier in ('act', 'grave'):
        e[tier] = {i['outlet'].lower(): i['title'][:140] for i in keep if i['tier'] == tier}


def _neg(iso):
    try:
        return -datetime.fromisoformat(iso).timestamp()
    except Exception:
        return 0


def _outlet_name(a):
    title = str(a.get('title') or '')
    if ' - ' in title and 0 < len(title.rsplit(' - ', 1)[1].strip()) <= 60:
        return title.rsplit(' - ', 1)[1].strip()
    return _ER.outlet_of(a)


def _and(names):
    names = list(names)
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1] if names else ''


def top_line(lines):
    """The first sentences of the page: quiet is not the same as safe."""
    by = lambda *s: [l['short'] for l in lines if l['status'] in s]
    crossed, active, single = by('breached'), by('active'), by('reported')
    watch = 'We watch six flashpoints: %s.' % _and(LINES[k]['short'] for k in ORDER)
    if crossed:
        first = 'Syria crossed a red line this week: %s.' % _and(crossed)
        if active:
            first += ' There are also new events in %s.' % _and(active)
    elif active:
        first = 'Syria is one of the calmer fronts in the region, but it is not a low risk. This week, two or more outlets report events here: %s.' % _and(active)
    else:
        first = 'A quiet week in Syria is not a low risk.'
    if single:
        first += ' One outlet reports an event here: %s.' % _and(single)
    return '%s Any one flashpoint can start a wider conflict. %s' % (first, watch)


QUIET_NOTE = 'A low level is not a low risk: any one of six flashpoints can start a wider conflict.'


# Which reading on the page, and which actor, each flashpoint belongs to.
VECTOR = {'israel': 'israeli_strike', 'isis': 'isis', 'suwayda': 'factional', 'turkey': 'factional',
          'kurds': 'factional', 'lebanon_border': 'factional'}
ACTOR = {'israel': 'israel', 'isis': 'isis', 'turkey': 'turkey', 'kurds': 'sdf'}


def for_level(flash):
    """What the country level takes from the flashpoints when USE_FOR_LEVEL is on: only
    events that two or more outlets report this week (L3, or L4 when a red line is crossed).
    {'level': 0 or 3 or 4, 'vectors': {...}, 'actors': {...}, 'reason': '...'}"""
    out = {'level': 0, 'vectors': {}, 'actors': {}, 'reason': '', 'headline': '', 'outlet': ''}
    if not USE_FOR_LEVEL:
        return out
    best = None
    for l in (flash or {}).get('lines') or []:
        if l.get('status') not in ('active', 'breached'):
            continue
        lv, vec, act = l['level'], VECTOR[l['id']], ACTOR.get(l['id'])
        out['vectors'][vec] = max(out['vectors'].get(vec, 0), lv)
        if act:
            out['actors'][act] = max(out['actors'].get(act, 0), lv)
        if best is None or (lv, l['outlets']) > (best['level'], best['outlets']):
            best = l
    if best:
        h = (best.get('headlines') or [{}])[0]
        out['level'] = best['level']
        out['headline'], out['outlet'] = h.get('title', ''), h.get('outlet', '')
        out['reason'] = '%d outlets report events this week (%s): "%s" (%s)' % (
            best['outlets'], best['name'], h.get('title', ''), h.get('outlet', ''))
    return out


def line(flash, fid):
    for l in (flash or {}).get('lines') or []:
        if l.get('id') == fid:
            return l
    return {}
