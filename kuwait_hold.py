"""
kuwait_hold.py -- Asifah Analytics -- Middle East backend
v1.1.3 -- 30 December 2026

KUWAIT'S LEVEL RULES (agreed Dec 27 2026). Two or more outlets for L3 and up.

  L5  held       a foreign force holds Kuwaiti ground
      cutoff     attacks stop most oil exports, or cut power or water to most of the
                 country, for three days
      mass       attacks kill 20 or more people in a week
      war        Kuwait and Iran or Iraq fight openly
  L4  harm       an attack kills or injures, or hits a working site (a base, the airport,
                 a port, an oil, power or water plant)
      landing    armed men land on Kuwaiti soil, or clash with Kuwait at sea
      strikes    Kuwait confirms that it struck another country
      campaign   the third attack in 30 days, even when none did harm
      cutoff     the same cut, before three days have passed
  L3  launch     a launch at Kuwait that is stopped, or with no harm reported
      threat     Iran or a named militia threatens a named target in Kuwait
      plot       an armed plot is foiled, and it is tied to a foreign state or armed group
      rupture    Kuwait or a neighbor expels an ambassador or cuts ties
      embassy    the US embassy in Kuwait suspends work
      standoff   a naval standoff in Khor Abdullah or at the gas field
  L2  where Kuwait rests. Protests, condemnations, border talks, decrees, lost citizenships
      and the lawful succession of an emir stay here. So does an ambassador who is called home.
  L1  30 days with none of these events
  An event stays for seven days after its newest report. No other country's level lifts
  Kuwait's.

ONE ATTACK, MANY HEADLINES
  Kuwait's own alarm ("air defenses respond to drones") opens an attack. What follows for
  some days (who claims it, who condemns it, who was hurt) belongs to that attack, not to a
  new one. Alarms more than 36 hours after the first report are a new attack. The record
  keeps 45 days of attacks, because the feeds reach back only seven.
  * The campaign counts only attacks that Kuwait or a second government confirms. An attack
    known only from the attacker's claim is a launch (L3), and it is not counted.
  * The attacker's own words about damage or deaths are not a report of harm. their_words()
    finds who is quoted. A claim makes a launch at most, and the page says that it is a claim.
  * "Hit an air base" with no damage reported stays a launch: headlines use "hit" for "aimed
    at". "Hit a refinery", or damage at a base, is harm.
  * Debris that kills or injures is harm. Debris that hurts nobody is not.
  * One launch counts once. The attacks that iraq_hold.py finds are read here as reports.

WHAT DOES NOT COUNT
  * Kuwait's words about an attack on somebody else. Kuwaiti tankers at sea: the Hormuz
    reading covers them. A tanker hit in a Kuwaiti port counts.
  * Sport, business, court cases, road accidents, fires and heart attacks. A line that rules
    an attack out ("no attack suspected") or names a fault or an accident as the cause.
  * The 1990 invasion, attacks of past months, "could", "fears" and "denies".
  * Social posts. They are not outlets.
  * A road, a school or a statue named for somebody who died in an attack, and other news about
    "a soldier killed in Kuwait". The death is known already, often for months.

WHEN THE RULES CHANGE
  A week is read again once with the new rules, so that a story that no longer counts does not
  keep the level up. See _reread().

The headline decides. No fetch and no AI call. One Redis record: kuwait:hold_state. On any
error Kuwait rests at L2.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re
from datetime import datetime, timezone, timedelta

import evidence_rules as _ER
import syria_flashpoints as _sf          # the shared readers of dates, outlets and links

__version__ = '1.1.3'
KEY = 'kuwait:hold_state'
RESTING_LEVEL = 2
KUWAIT_TIME = timezone(timedelta(hours=3))
KEEP_DAYS = 7
SAME_EVENT_DAYS = 3        # two outlets confirm each other when they report at most this far apart
SAME_ATTACK = timedelta(hours=36)
FOLLOW_DAYS = 10           # later stories can still belong to an attack
CAMPAIGN_DAYS, CAMPAIGN_AT = 30, 3
MASS_DEATHS = 20
CUTOFF_HOURS = 72
QUIET_DAYS = 30
GAP_HOURS = 72             # no scan for this long is not a quiet time
LOG_DAYS = 45
RECORD_TTL_SECONDS = 400 * 24 * 3600
REST = 'Kuwait hosts US forces across the Gulf from Iran, the US and Iran have no final deal, and the sea border with Iraq is still in dispute'


def _rx(*parts):
    return re.compile('|'.join(parts), re.I)


# ── Places and people ───────────────────────────────────────────────────
_KUWAIT = _rx(r"\bkuwait\w*\b", r"\b(?:ali al.?salem|arifjan|buehring|bubiyan|boubyan|failaka|warbah|al.?abdali|mina al.?ahmadi|shuaiba)\b", r"كويت|علي السالم|عريفجان|بوبيان|فيلكا|وربة|العبدلي|الأحمدي|الشعيبة")
_KW_GOV = r"(?:kuwait(?:i)?(?:['\u2019]s)?(?: (?:says?|said|army|military|armed forces|air defen[cs]es?|defen[cs]e ministry|defen[cs]e minister|foreign ministry|interior ministry|state|government|cabinet|emir|security|forces|authorities|national guard|coast ?guard|navy))*)"
_MILITIA = _rx(r"\bkata['\u2019]?[ie]+b\b|\bkh\b|\b(?:asa['\u2019]?ib|nujaba|islamic resistance in iraq|ashab al-?kahf|saraya awliya)\b|\bpmf\b|\bhashd\b|\bmilitia(?:s|m[ae]n)?\b|\b(?:pro.?iran(?:ian)?|iran[- ](?:backed|aligned|linked|allied)|armed iraqi|iraqi armed|iraqi) (?:\w+ )?(?:groups?|factions?|militants?|fighters)\b",
               r"كتائب|عصائب|النجباء|الحشد|الفصائل|فصائل|فصيل|ميليشيا\w*|مليشيا\w*|المقاومة الإسلامية في العراق")
_IRAQ = _rx(r"\biraqi?s?\b|\bbaghdad\b|\bbasra\b", r"عراق|بغداد|البصرة")
_PRO_IRAN = _rx(r"\b(?:pro.?iran\w*|iran[- ](?:backed|aligned|linked|allied|supported))\b", r"(?:ال)?(?:موالية|مدعومة) (?:من |ل)?إيران")
_IRAN = _rx(r"\biran\w*\b|\birgc\b|\btehran\b|\brevolutionary guards?\b|\bguards\b(?= (?:say|claim|target))", r"إيران\w*|ايران\w*|طهران|الحرس الثوري")
_OTHER = {
    'saudi': r"\bsaudi\w*\b|\briyadh\b|\bjeddah\b|السعودي\w*|الرياض", 'uae': r"\buae\b|\bemirat\w+\b|\babu dhabi\b|\bdubai\b|\bfujairah\b|الإمارات|دبي|أبوظبي", 'qatar': r"\bqatar\w*\b|\bdoha\b|\budeid\b|قطر(?!ات)|الدوحة",
    'bahrain': r"\bbahrain\w*\b|\bmanama\b|البحرين|المنامة", 'oman': r"\boman\w*\b|\bmuscat\b|عمان", 'jordan': r"\bjordan\w*\b|الأردن", 'israel': r"\bisrael\w*\b|إسرائيل\w*|اسرائيل\w*", 'lebanon': r"\bleban\w+\b|\bbeirut\b|لبنان",
    'syria': r"\bsyria\w*\b|\bdamascus\b|سوريا|دمشق", 'yemen': r"\byemen\w*\b|\bhouthi\w*\b|\bsanaa\b|اليمن|الحوثي\w*", 'pakistan': r"\bpakistan\w*\b|باكستان", 'turkey': r"\bt[uü]rk\w+\b|تركيا", 'egypt': r"\begypt\w*\b|مصر", 'gaza': r"\bgaza\b|\bwest bank\b|\bpalestin\w+\b|غزة|فلسطين",
    'far': r"\b(?:ukrain\w+|russia\w*|afghan\w*|somali\w*|sudan\w*|nigeria\w*|india\w*|paris|france|germany|sydney|australia\w*|new york|london|moscow|kyiv)\b",
}
_OTHER = {k: re.compile(v, re.I) for k, v in _OTHER.items()}

# ── Words that are not news of an event ─────────────────────────────────
_SOCIAL = re.compile(r"(?:^|\W)(?:t\.me|telegram|reddit|youtube|x\.com|twitter|bsky|bluesky|facebook|instagram|tiktok)(?:\W|$)|^@|^r/", re.I)
_NOT_NEWS = _rx(
    r"\bheart attacks?\b|\bshark attacks?\b|\bpanic attacks?\b|\bcyber ?-?attacks?\b|\bhack(?:s|ed|ers?|ing)\b|\bransomware\b|\bphishing\b",
    r"\b(?:(?:emir|amir|crown prince|super) cup|kuwait sc|football|soccer|striker|midfielder|goalkeeper|qualifiers?|gulf cup|asian cup|world cup|afc|fifa|semi-?finals?|friendly match|handball|cricket|squad|coach|league|tennis|padel|fencing|shooting (?:team|championship|medal))\b|\bmatch\b(?!es)",
    r"\b(?:shares|stocks?|bourse|index|ipo|bond|profit|dividend|earnings|revenue|market cap|gdp)\b(?!.*\b(?:attack|drone|missile)s?\b)|\b(?:strikes?|struck|seals?|hits?) (?:\w+ ){0,3}?(?:deal|agreement|balance|record|high|low|milestone|partnership)\b|\bstrikes? oil\b|\bhits? (?:out|back|pause|snag|a (?:snag|wall|roadblock))\b|\b(?:drone|missile) (?:show|race|racing|deal|sale|order|contract|exhibition|delivery|deliveries)\b",
    r"\b(?:road|traffic|car|bus|truck|boat) (?:\w+ )?(?:crash|accident|collision)\b|\bgas leak\b|\b(?:building|apartment|warehouse|camp) fire\b|\bshort circuit\b|\bheat ?wave\b|\bstray dogs?\b|\bdrills?\b|\bexercises?\b|\bsmuggl\w*|\b(?:airways|airlines?|workers?|staff|pilots?|teachers|unions?|labou?r|hunger) (?:\w+ )?strikes?\b|\bstrike action\b|\bon strike\b|\blaunch(?:es|ed)? (?:(?:a|an|new|the|its) )*(?:\w+ )?(?:campaign|channel|probe|investigation|app|project|initiative|service|website|bid)\b",
    r"\b(?:court|tribunal|trial|sentenc\w+|verdict|convict\w+|appeal)\b|\bdrugs?\b|\bnarcotics?\b|\bfalcon\w*\b|\bbox office\b|\bseries\b|\bfilm\b",
    r"نوبة قلبية|أزمة قلبية|سكتة|مباراة|كأس|الدوري|منتخب|مهاجم|البورصة|أسهم|محكمة|محاكمة|مخدرات|حادث مروري|هجوم إلكتروني|سيبراني|تمرين")
_OLD = _rx(r"\b(?:19\d\d|20[01]\d|202[0-5])\b|\banniversar\w+\b|\byears? (?:after|since|ago|on)\b|\blast (?:year|month|spring|summer|march|april|may|june|july|august|september|october|november)\b|\bmonths? (?:after|ago|later)\b|\bearlier this year\b|\bsince (?:the )?(?:start|beginning|outbreak)\b|\btimeline\b|\bexplain\w*\b|\brecap\b|\bin review\b|\blook(?:ing)? back\b|\bremember\w*\b|\bliberation day\b|\bsaddam\b|\bgulf war\b|\bphotos?:|\bwatch:|\banalysis\b|\bopinion\b",
           r"ذكرى|قبل (?:عام|سنوات|أشهر)|الغزو العراقي|صدام|منذ (?:بداية|بدء|اندلاع)|حصيلة(?!\s+(?:ال)?(?:قتلى|ضحايا|قصف|هجوم))|تحليل|مقال")
_MAYBE = _rx(r"\b(?:could|may|might|would|if|fears?|feared|risks?|possible|potential|likely|weighs?|considers?|plans? to|rumou?rs?|fake|false|baseless|hoax|simulat\w+)\b(?!\s+\d)|\bden(?:y|ies|ied)\b(?! (?:any )?(?:role|involvement))|\?\s*$", r"قد |ربما|احتمال|مخاوف|شائعات|لا صحة|كاذب|؟\s*$")
_REPORTEDLY = _rx(r"\breportedly\b|\bsources? sa(?:y|id)\b|\bunconfirmed\b|\balleged\w*\b", r"مصادر|أنباء عن")

# ── Attacks ─────────────────────────────────────────────────────────────
_WEAPON = r"(?:drones?|uavs?|missiles?|rockets?|projectiles?|mortars?|shahed\w*|(?:aerial|hostile|air) (?:targets?|objects?|threats?|attacks?))"
_WEAPON_AR = r"(?:(?:ال)?(?:طائرات? )?(?:ال)?مسي[ر]+(?:ة|ات)|(?:ال)?صواريخ|(?:ال)?صاروخ\w*|(?:ال)?هجمات|(?:ال)?هجوم\w*|أهداف|اعتداءات|باليستي\w*)"
_ATTACK = _rx(r"\b(?:attack(?:s|ed|ing)?|strikes?|struck|airstrikes?|bomb(?:s|ed|ing|ings|ard\w*)|shell(?:s|ed|ing)|hits?|target(?:s|ed|ing)?|assaults?|launch(?:es|ed)?|fire[sd]?|salvos?|barrages?|aggression|interception|sirens?)\b|\b(?:explosions?|blasts?) heard\b", r"\b" + _WEAPON + r"\b",
              r"صفارات الإنذار|هجوم|هجمات|الهجمات|قصف|(?:ت|ي)قصف|استهداف|(?:ت|ي)ستهدف|استهدفت?|اعتداء\w*|عدوان|(?:ت|ي)ضرب|ضرب(?:ة|ات|ت)|(?:ت|ي)هاجم|" + _WEAPON_AR)
# Kuwait's defenses act: an attack is under way.
_STOPS = r"(?:intercept\w*|respond\w*|engag\w+|counter(?:s|ed|ing)?|confront\w*|repel\w*|repuls\w+|down(?:s|ed)?|br(?:ings?|ought) down|t(?:akes?|ook) (?:down|out)|stop(?:s|ped)?(?=\W+(?:\w+\W+){0,3}?(?:drones|missiles|rockets|projectiles|(?:drone|missile|rocket) (?:attack|strike|swarm|salvo|barrage|raid)s?)\b)|sho(?:o)?t(?:s|ing)? down|destroy\w*|neutrali[sz]\w+|deal(?:s|ing)? with|thwart\w*|foil\w*|detect\w*|fend\w* off|tackl\w+)"
_ALARM = re.compile(r"\bkuwait\w*(?:['\u2019]s)?\b(?:\W+[\w'\u2019-]+){0,8}?\W+" + _STOPS + r"\b(?:\W+[\w'\u2019-]+){0,7}?\W+" + _WEAPON + r"\b"
                    r"|\b(?:interceptors?|air defen[cs]es?|patriots?)\W+(?:\w+\W+){0,2}?" + _STOPS + r"\b(?:\W+[\w'-]+){0,4}?\W+" + _WEAPON + r"\b(?:\W+[\w'-]+){0,2}?\W+(?:over|above|near|in) kuwait"
                    r"|\b" + _WEAPON + r"\b(?:\W+[\w'\u2019-]+){0,3}?\W+(?:intercepted|shot (?:down|out of)|downed|brought down|taken (?:down|out)|engaged|repelled|destroyed)\b(?:\W+[\w'\u2019-]+){0,4}?\W+kuwait\w*"
                    r"|\bkuwait\w*\b.{0,50}\b(?:under|comes? under|face[sd]?|reports?)\W+(?:\w+\W+){0,3}?(?:" + _WEAPON + r"\W+)?(?:attacks?|fire)\b"
                    r"|\b(?:sirens?|explosions?|blasts?)\b.{0,30}\b(?:sound\w*|heard|rock\w*|ring\w*|wail\w*|blar\w+)?\b.{0,25}\b(?:in|across|over|near) kuwait\b|\bkuwait\b.{0,20}\b(?:sirens?|explosions? heard)\b"
                    r"|(?:الدفاعات?(?: الجوية)?|الدفاع(?: الجوي)?|الجيش|الكويت|الأركان)(?:\s+\S+){0,6}?\s+ل?(?:(?:ت|ي)تصدى|تصدي\w*|تتصدّى|(?:ت|ي)عترض|اعتراض|اعترضت?|(?:ت|ي)سقط|إسقاط|(?:ت|ي)تعامل|(?:ت|ي)واجه|(?:ت|ي)دمر|(?:ت|ي)حبط)(?:\s+\S+){0,6}?\s+(?:ل|ب|لل|بال)?" + _WEAPON_AR
                    + r"|(?:صفارات|انفجارات?|دوي)(?:\s+\S+){0,4}?\s+(?:في|ب|فوق) ?(?:ال)?كويت", re.I)
_AIM = r"(?:(?:on|at|in|into|onto|towards?|against|near|over|hits?|targets?|targeting|targeted|strikes?|attacks?|attacked|struck|bombs?|bombed|rocks?|pounds?)\W+(?:(?!after\b|as\b|while\b|says?\b|following\b|from\b|amid\b)[\w'\u2019\u2018\"\u201c.-]+[^\w,;]+){0,5}?|(?:على|ضد|في|نحو|باتجاه|تجاه|(?:ت|ي)ستهدف|استهداف|استهدفت?|(?:ت|ي)هاجم|(?:ت|ي)قصف|قصف|(?:ت|ي)ضرب|ضرب|مهاجمة)\s+(?:\S+\s+){0,3}?[«\"]?(?:ل|ب|ال|لل)?)"
_AIMED = re.compile(r"(?:\b|(?<=\s))" + _AIM + "(?:" + _KUWAIT.pattern + ")", re.I)
_NOUN = re.compile(r"\bkuwait\w*\W+(?:\w+\W+){0,3}?(?:drone |missile |rocket |air ?base |airport )?(?:attacks?|strikes?|assault|bombardment)\b", re.I)
_IN_KUWAIT_AR = re.compile(r"بالكويت|في (?:دولة )?الكويت")
_SPEAKER = re.compile(r"^\W*kuwait\w*(?: \w+){0,2}?\s*:|^\W*(?:breaking\W+|update\W+)?" + _KW_GOV + r"\W+(?:[\w'\u2019]+\W+){0,3}?(?:condemn\w*|slam\w*|denounc\w*|blast(?:s|ed)|decr\w+|protest\w*|summon\w*|accus\w+|blam\w+|says?|said|reports?|confirms?|announces?|vows?|warns?|urges?|calls?|reserves?|rejects?)\b"
                      r"|^\W*(?:دولة )?(?:الكويت|الخارجية الكويتية|الجيش الكويتي|الداخلية الكويتية|مجلس الوزراء الكويتي)\W*\s+(?:\S+\s+){0,1}?(?:تدين|تستنكر|تندد|تحتج|تستدعي|تتهم|تعلن|يعلن|تؤكد|تحذر|تحمل|أدانت)|(?<!\S)الكويت تدين\b|^\W*(?:الكويت|الخارجية الكويتية|الجيش الكويتي)\s*:", re.I)
_CONDEMN = _rx(r"\b(?:condemn\w*|denounc\w*|slam\w*|solidarity|decr(?:y|ies|ied))\b", r"(?:ت|ي)دين\w*|تدينان|إدانة|(?:ت|ي)ستنكر|(?:ت|ي)ندد|تضامن\w*|يدينون")
_SELF = _rx(r"\b(?:its|the country['\u2019]s?|national) (?:\w+ )?(?:territory|soil|sovereignty|airspace|bases?|land|waters)\b", r"أراضيه\w*|سيادته\w*|عليها\b|أجوائها")
_CLAIMS = re.compile(r"\b(?:claims?|claimed|boasts?|asserts?|takes? (?:credit|responsibility)|claiming)\b|تتبن\w*|تبن\w*|مسؤولي\w*", re.I)
_SAYS = re.compile(r"\b(?:says?|said|announces?|announced|state media)\b|(?:ت|ي)علن|أعلن\w*|(?:ت|ي)قول", re.I)
_AT_SEA = _rx(r"\b(?:tankers?|vessels?|ships?|shipping|supertankers?|vlccs?)\b", r"ناقلة|ناقلات|سفينة|سفن")
_IN_PORT = _rx(r"\b(?:in|at|near|inside|outside|docked at|anchored (?:at|off)) (?:a |the )?(?:\w+ ){0,3}?(?:port|harbou?r|terminal|anchorage)\b|\bkuwait(?:i|['\u2019]s)? (?:\w+ ){0,2}?(?:port|harbou?r|terminal)\b", r"ميناء|مرفأ")
_BACKGROUND = re.compile(r"\b(?:after|over|following|amid|since|despite)\s+(?:[\w'\u2019-]+,?\s+){0,3}?(?:kuwait\w*\s+(?:[\w'\u2019-]+\s+){0,2}?(?:attacks?|strikes?)|(?:attacks?|strikes?|drones?)\s+(?:on|in|at|against)\s+(?:[\w'\u2019-]+\s+){0,3}?kuwait\w*)|(?:بعد|عقب|إثر)\s+(?:\S+\s+){0,2}?(?:هجوم|هجمات|قصف|استهداف)\s+(?:\S+\s+){0,2}?(?:ال)?كويت\w*", re.I)
_PARTS = re.compile(r"\s*[,;:\u060c\u061b|]\s*|\.\.+\s*|\s(?:after|as|while|amid|following|whilst|بعد|عقب|وسط|فيما|بينما|إثر)\s", re.I)
_US_SITE = _rx(r"(?<!\w)(?:u\.?s\.?|american)\s+(?:[\w-]+\s+){0,2}?(?:bases?|troops?|forces|soldiers?|service members?|contractors?|embassy|camps?|airbase|patriot|air defen[cs]es?|missile defen[cs]e|defen[cs]e systems|drone communications?)\b|\b(?:ali al.?salem|arifjan|buehring)\b|\bpatriot\b",
               r"(?:قاعدة|قواعد|القاعدة|القواعد|قوات|القوات|جنود|السفارة)\s+(?:\S+\s+)?(?:ال)?(?:أمريكي|أميركي)\w*|علي السالم|عريفجان|باتريوت")

# ── Harm ────────────────────────────────────────────────────────────────
_NUMBERS = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
_NUMBERS.update({w: 10 * i for i, w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split(), 2)})
_NUMBERS.update({'a': 1, 'an': 1, 'dozens': 24, 'scores': 40, 'several': 3})
_N = r"(\d{1,3}|" + '|'.join(sorted((k for k in _NUMBERS if k not in ('a', 'an', 'zero')), key=len, reverse=True)) + r")"
_PEOPLE = r"(?:(?!attacks?\b|drones?\b|missiles?\b|vehicles?\b|days?\b|hours\b)[\w'\u2019.-]+\W+){0,4}?"
_KILLED = re.compile(r"\bkill(?:s|ed|ing)?\b|\bdead\b|\bdeath(?:s| toll)?\b|\bdies?\b|\bdied\b|\bslain\b|\bmartyr\w*|\blos(?:es?|t) (?:their|his|her) li(?:fe|ves)\b|مقتل|قتل\w*|قتيل|قتلى|يقتل|تقتل|وفاة|استشهاد|شهداء|بحياة|ضحايا", re.I)
_HURT = re.compile(r"\binjur(?:e|es|ed|ing|ies|y)\b|\bwound(?:s|ed|ing)?\b|\bcasualt\w+\b|\bhurt\b|\bhospitali[sz]ed\b|إصاب(?:ة|ات)|جرحى|جريح|أصيب|مصاب\w*", re.I)
_TOLL = [re.compile(r"\b" + _N + r"\W+" + _PEOPLE + r"(?:were |was |are |is |reported |feared )?(?:killed|dead|die[sd]?|slain)\b", re.I), re.compile(r"\b(?:kill(?:s|ed|ing)?|(?:death )?toll (?:[\w'-]+ ){0,8}?(?:to|at|hits|reaches|passes)|claims? the lives of|leaves?)\W+(?:at least |more than |about |nearly |up to |over )?" + _N + r"\b(?!\W+(?:days?|hours|drones|missiles|vehicles|injured|wounded|hurt)\b)", re.I),
         re.compile(r"(?:مقتل|قتل|(?:ت|ي)قتل|مصرع|استشهاد|وفاة)\s+(?:نحو |أكثر من |ما لا يقل عن )?(\d{1,3}|شخصين|جنديين|عاملين|مدنيين اثنين|ثلاثة|أربعة|خمسة|ستة|سبعة|ثمانية|تسعة|عشرة)"), re.compile(r"(\d{1,3})\s+(?:قتيل\w*|قتلى|شهيد\w*)"),
         re.compile(r"(?:قتلى|ضحايا|القتلى|الضحايا)\s+(?:\S+\s+){0,5}?إلى (\d{1,3})")]
_NUMBERS_AR = {'شخصين': 2, 'جنديين': 2, 'عاملين': 2, 'مدنيين اثنين': 2, 'ثلاثة': 3, 'أربعة': 4, 'خمسة': 5, 'ستة': 6, 'سبعة': 7, 'ثمانية': 8, 'تسعة': 9, 'عشرة': 10}
_DAMAGE = re.compile(r"\b(?:damag\w+|destroy(?:s|ed)|ablaze|on fire|blaze|fires? (?:at|breaks?|broke|erupts?)|sets? (?:\w+ ){0,3}?(?:on fire|ablaze)|knock(?:s|ed)? out|disabled?|shut(?:s|ting)? down|shut|out of service|cripple[sd]?|forced? to (?:shut|close))\b|أضرار|حريق|دمار|تدمير|خسائر|تضرر", re.I)
_NO_HARM = re.compile(r"\b(?:no|without|zero|nor)\s+(?:[\w-]+\s+){0,3}?(?:casualt\w+|damages?|injur\w+|deaths?|losses|one (?:was )?(?:hurt|killed|injured)|harm|fatalit\w+)(?:\s*(?:or|and|nor|,)\s*(?:[\w-]+\s+){0,2}?(?:casualt\w+|damages?|injur\w+|deaths?|fatalit\w+))*|\bnobody (?:was )?(?:hurt|killed|injured)\b|\bunharmed\b|\buninjured\b"
                      r"|(?:دون|بلا|بدون|لا|ولا|من دون)\s+(?:\S+\s+){0,3}?(?:أضرار|إصابات|خسائر|ضحايا|قتلى)(?:\s+(?:أو|ولا|و)\s*\S+)?|لم (?:يسفر|تسفر|تسجل|تقع)[^.]*", re.I)
_CIVIL_SITE = r"(?:airport|terminal|port\b|harbou?r|refiner(?:y|ies)|oil (?:facilit\w+|field|tank|depot|site|installation|infrastructure|complex|storage)|fuel (?:tank|depot|storage)\w*|petrochemical|power (?:\w+ (?:\w+ )?)?(?:plant|station|facilit\w+|grid)|electric\w* (?:plant|station|substation)|substation|desalination|water (?:plant|station|facilit\w+)|border (?:crossing|post)|embassy|hospital)"
_CIVIL_AR = r"(?:مطار|ميناء|مصفاة|مصافي|محطة|محطات|منشأة نفطية|منشآت نفطية|خزان\w*|تحلية|منفذ|معبر|سفارة|مستشفى)"
_BASE = _rx(r"\b(?:air ?)?bases?\b|\bcamp\b|\bbarracks\b|\bair defen[cs]e (?:site|facility|system)\b|\bradar\b|" + _CIVIL_SITE, r"قاعدة|قواعد|معسكر|" + _CIVIL_AR)
_SITE_HIT = re.compile(r"\b(?:hits?|struck|strikes?|slam(?:s|med) into|crash(?:es|ed) into|lands? (?:on|at|in)|landed (?:on|at|in))\W+(?:(?!after\b|as\b|near\b)[\w'\u2019-]+\W+){0,5}?" + _CIVIL_SITE + r"|\b" + _CIVIL_SITE + r"\W+(?:[\w'\u2019-]+\W+){0,2}?(?:hit|struck|damaged) (?:by|in)\b|(?:(?:ت|ي)صيب|أصابت?|(?:ت|ي)ضرب|إصابة)\s+(?:\S+\s+){0,2}?" + _CIVIL_AR, re.I)
_BLAST_AT = re.compile(r"\b(?:blasts?|explosions?)\W+(?:at|in|inside|hits?|rocks?)\W+(?:(?!near\b)[\w'-]+\W+){0,3}?" + _CIVIL_SITE, re.I)
_THEIR_DEAD = _rx(r"\b(?:commanders?|irgc|guards|iranians|militants?|militiam[ae]n|fighters|attackers?|assailants?|infiltrators?)\b(?:\W+\w+){0,3}?\W+(?:killed|dead|die[sd]?|wounded|injured)\b|\bkill(?:s|ed|ing)?\W+(?:\w+\W+){0,3}?(?:commanders?|irgc|guards|iranians|militants?|militiam[ae]n|fighters|assailants?|infiltrators?)\b")
_REVENGE = _rx(r"\b(?:retaliat\w+|revenge|aveng\w+|in response|reprisal|response) (?:for|to|of)\b.*$", r"(?:ثأر|انتقام|رد)اً? (?:ل|على).*$")

# ── Accidents ───────────────────────────────────────────────────────────
_HOSTILE = r"(?:attack(?:s|ed)?|strikes?|sabotage|hostile \w+|(?:drone|missile|rocket) (?:attack|strike|hit)s?|drones?|missiles?|foul play|terror\w*)"
_HOSTILE_AR = r"(?:ل)?(?:ال)?(?:هجوم\w*|هجمات|اعتداء\w*|استهداف\w*|قصف|عمل (?:إرهابي|تخريبي|عدائي))"
_RULED_OUT = re.compile(r"\b(?:no|not|nor|without|isn't|wasn't|aren't|weren't)\W+(?:(?:a|an|any|the|of|to|by|from|in|for|signs?|evidence|indications?|suspicions?|hints?|links?|linked|related|connected|tied|caused|due|result|outcome|act|such|iranian|enemy|hostile|deliberate|terror\w*|militia|drone|missile|rocket|been|being)\W+){0,6}?" + _HOSTILE + r"\b(?!\W+(?:damage|casualt\w+|(?:kill|hurt|injur)\w*))|\b(?:rul(?:es?|ed|ing) out|excludes?|excluded|dismiss(?:es|ed))\W+(?:[\w'-]+\W+){0,3}?" + _HOSTILE + r"\b|\b" + _HOSTILE + r"\W+(?:is |was |has been )?(?:ruled out|not suspected|excluded)\b"
                        r"|(?:ولا|لا|ليس|ليست|وليس|وليست|دون|لم)\s+(?:(?:شبهة|شبهات|علاقة|له|لها|أي|عن|من|وجود|تتعرض|يتعرض|لأي|ناجم\w*|نتيجة|بسبب|بفعل|مؤشرات|على|دليل|يكن|تكن|بأي|مرتبط\w*)\s+){0,4}?" + _HOSTILE_AR + r"|(?:(?:ت|ي)ستبعد|استبعاد|استبعدت?|(?:ت|ي)نفي|نفت?|نفى)\s+(?:(?:تعرض|وجود|وقوع|حدوث|حصول|فرضية|أي|أن|يكون|شبهة|مصفاة|مطار|ميناء|محطة|منشأة|منشآت|البلاد|الانفجار|الحريق)\s+){0,4}?" + _HOSTILE_AR, re.I)
_ACCIDENT = _rx(r"\b(?:accident(?:al|ally)?|(?:technical|electrical|mechanical|engine) (?:\w+ )?(?:faults?|failures?|malfunctions?|glitch\w*|problems?|errors?)|malfunction\w*|short.?circuits?|(?:during|routine|scheduled) (?:\w+ )?maintenance|gas (?:tank|cylinder|leak|canister)|controlled (?:detonation|explosion|blast)|by mistake|in error|mistaken(?:ly)?|false alarm|human error|test(?:ing)? of sirens)\b",
                r"عرضي\w*|خلل|عطل|تماس كهربائي|ماس كهربائي|حادث|بالخطأ|إنذار كاذب|تفجير مسيطر|أعمال صيانة|تسرب غاز")
_NO_ACCIDENT = _rx(r"\b(?:not|no|never|wasn't|isn't|rul(?:es?|ed) out)\W+(?:\w+\W+){0,2}?(?:accident\w*|(?:technical|electrical|mechanical) \w+|malfunction\w*)\b", r"(?:ليس|وليس|لا|(?:ت|ي)ستبعد)\s+(?:\S+\s+)?(?:حادث\w*|عرضي\w*|خلل\w*|عطل\w*)")


# ── Old attacks, looked at again ────────────────────────────────────────
# An inquiry, a funeral or a lawsuit comes after an attack that is known already, often by months.
_ASKED = r"(?<!first )(?<!initial )(?<!preliminary )(?:investigat(?:ion|ors)|inquiry|probe|review|report|documents?|records|emails?|audit|inspector general)"
_LOOKED_AT = _rx(r"\b" + _ASKED + r"\W+(?:obtained|finds?|found|concludes?|concluded|faults?|faulted|reveals?|revealed|details|detailed|blames?|blamed|describes?|described)\b|\b" + _ASKED + r"\W+(?:(?:on|into|of)\W+)(?:[\w'-]+\W+){0,7}?(?:finds?|found|concludes?|concluded|faults?|faulted|reveals?|revealed|obtained|blames?|describes?)\b|"
                 r"\bevery effort\W+(?:\w+\W+)?to (?:prevent|protect|stop)\b|\b(?:what went wrong|could have been prevented|warnings? (?:\w+ )?(?:missed|ignored)|missed warnings?|lessons (?:from|of)|months before)\b|"
                 r"\b(?:widows?|famil(?:y|ies)|parents|mother|father|wife|relatives) of\b(?!\W+(?:two|three|four|five|six|seven|eight|nine|ten|\d+)\b)(?=.*\b(?:killed|died|dead|fallen)\b)(?!.*\bnotified\b)|\b(?:sues?|sued|lawsuits?|laid to rest|funerals?|buried(?! (?:under|beneath|in (?:the )?(?:rubble|debris)))|burial|memorial service|honou?r(?:s|ed|ing)?|remembered|remembers|purple hearts?|medals?|awarded|court.?martial|congressional hearing)\b",
                 r"(?:تقرير|تحقيق|وثائق|مراجعة)\s+(?:\S+\s+){0,2}?(?:يكشف|تكشف|كشف|خلص|يخلص|أظهر\w*)|جنازة|تشييع")


# "Minnesota highway dedicated to soldier killed in Kuwait drone strike" (Dec 30 2026): the soldier died in March.
_PERSON = r"(?:soldiers?|troops?|marines?|sailors?|airm[ae]n|guardsm[ae]n|reservists?|service ?m[ae]mbers?|servicem[ae]n|servicewom[ae]n|sergeants?|sgt|captains?|capt|majors?|specialists?|heroe?s?|veterans?|contractors?|technicians?|engineers?|workers?|victims?|son|daughter|father|mother|native|graduate|alum\w*|man|woman)"
_NAMING = r"(?:dedicat(?:e|es|ed|ing|ion)|(?:re-?)?nam(?:e|es|ed|ing)|christen\w*|designat\w+)"
_PLACE = r"(?:highway|road|street|bridge|park|school|gym|post office|airport|field|hall|building|stadium|library|trail)"
_NAMED_FOR = _rx(r"\b" + _NAMING + r"\b(?:\W+[\w'\u2019.-]+){0,6}?\W+(?:to|for|after|(?:in )?(?:honou?r|memory) of)\W+(?:(?!(?:attacks?|strikes?|drones?|missiles?|killed|dead)\b)[\w'\u2019.-]+\W+){0,4}?" + _PERSON + r"\b(?=.*\b(?:killed|died|fallen|slain|lost)\b)",
                 r"\b" + _PLACE + r"\b(?:\W+[\w'\u2019.-]+){0,4}?\W+" + _NAMING + r"\W+(?:to|for|after|in (?:honou?r|memory) of)\b(?=.*\b(?:killed|died|slain|lost)\b)",
                 r"\b(?:statue|monument|memorial|mural|plaque|scholarship|foundation|tribute|vigil|fundraiser)\b(?=.*\b(?:to|for|of|honou?rs?|honou?ring)\b(?:\W+(?!(?:attacks?|strikes?|drones?|missiles?)\b)[\w'\u2019.-]+){0,5}?\W+(?:killed|died|slain|lost)\b)",
                 r"(?:إطلاق|تسمية|يحمل|تحمل)\s+(?:\S+\s+){0,3}?(?:اسم|باسم)\s+(?:\S+\s+){0,5}?(?:قتل|قُتل|قضى|استشهد|الشهيد|الجندي)")
# "... for the family of a soldier killed in Kuwait": the attack is the past of somebody in the story.
# The dead of a new attack are counted, named or found, and their side answers. Such a line stays.
_PAST_OF = re.compile(r"\b(?:to|for|with|by|about|of|after)\W+(?:(?:the|a|an|his|her|its|their|fallen|late|local|former|[\w'\u2019.-]+)\W+){0,3}?" + _PERSON + r"\W+(?:who (?:was|were) |who )?(?:killed|slain|died|lost)\W+(?:(?:in|during|by|at|near)\W+)(?:[\w'\u2019-]+\W+){0,4}?kuwait", re.I)
_NEW_DEAD = re.compile(r"\b(?:toll|numbers?|names?|identif\w+|identit\w+|bod(?:y|ies)|remains|rises?|rose|climbs?|confirm\w*|report\w*|retaliat\w*|reveng\w*|aveng\w*|answers?|responds?|vows?|blam\w+|condol\w+|two|three|four|five|six|seven|eight|nine|ten|dozens|scores|new|notified|claims?|\d+)\b", re.I)


def of_the_past(h):
    """News about somebody who died in an attack that is known already."""
    if _ALARM.search(h):
        return False
    return bool(_NAMED_FOR.search(h) or _PAST_OF.search(h) and not _NEW_DEAD.search(h))


_FACT_CHECK = _rx(r"\b(?:old|fake|doctored|ai-generated|unrelated) (?:video|footage|photos?|images?|clips?)\b|\b(?:video|footage|photos?|images?|clips?)\W+(?:does|do|did|is|are|was)(?: not|n['\u2019]t)\b|\bfact.?check\w*|\bmisleading\b|\bdebunk\w*", r"(?:فيديو|مقطع|صورة|صور) قديم\w*|فيديو مضلل|تدقيق|لا (?:يظهر|يوثق|يصور)")


def no_attack(h):
    """The headline rules an attack out, or it names an accident as the cause."""
    if _NO_ACCIDENT.search(h):
        return False
    if _RULED_OUT.search(h):
        return not _ALARM.search(_RULED_OUT.sub(' ', h)) or bool(_ACCIDENT.search(h))
    if not _ACCIDENT.search(h):
        return False
    if re.search(r"\b(?:crash\w*|sirens?)\b|صفارات|تحطم", h, re.I):
        return True
    return not re.search(r"\b" + _WEAPON + r"\b|" + _WEAPON_AR + r"|\b(?:attack(?:s|ed)?|strikes?|struck|bomb(?:s|ed|ing)?|shell(?:s|ed|ing))\b|قصف|استهداف", _ACCIDENT.sub(' ', h), re.I)


# ── Whose words? ────────────────────────────────────────────────────────
# What the attacker says about damage or deaths does not count. Its words make a launch at most.
_FOE = r"(?:iran(?:ian)?(?:'s)?(?: (?:revolutionary guards?(?: corps)?|guards?(?: corps)?|irgc|army|military|armed forces|state (?:tv|media|television|broadcaster)|media|officials?|commanders?|general|defen[cs]e ministry))?|(?:the )?irgc|(?:revolutionary )?guards|tehran|tasnim|fars|press tv|kata'?[ie]+b(?: he[sz]bollah| hi[sz]ballah)?|(?:iraqi |pro-iran(?:ian)? |iran-(?:backed|aligned|linked) )*(?:iraqi )?(?:militias?|militants|factions?|armed groups?)|(?:the )?islamic resistance(?: in iraq)?)"
_TELLS = r"(?:says?|said|claims?|claimed|claiming|announces?|announced|boasts?|boasted|asserts?|asserted|declares?|declared|insists?|hails?|hailed|touts?|reports|reported|airs|aired)"
_OWNS_UP = r"(?!\W+(?:responsibility|credit|(?:\w+\W+){0,2}?attack\b))"
_FOE_AR = r"(?:الحرس الثوري|إيران|ايران|طهران|كتائب حزب الله(?: العراقية)?|كتائب|الفصائل|فصائل \S+|المقاومة الإسلامية(?: في العراق)?|ميليشيا \S+)"
_FOE_FIRST = re.compile(r"\b" + _FOE + r"(?:(?:\W+(?!den)[\w'-]+){0,2}?\W+" + _TELLS + r"\b" + _OWNS_UP + r"|\s*:)|" + _FOE_AR + r"(?:\s*:|(?:\s+\S+){0,2}?\s+(?:(?:ت|ي)علن|أعلنت?|(?:ت|ي)قول|(?:ت|ي)ؤكد|(?:ت|ي)زعم|زعمت?|(?:ت|ي)دعي))", re.I)
_FOE_LAST = re.compile(r"(?:\W+" + _FOE + r"(?:\W+[\w'-]+){0,2}?\W+" + _TELLS + r"|\W+" + _TELLS + r"\W+(?:the )?" + _FOE + r"|\W+(?:بحسب|وفق|حسب)\s+" + _FOE_AR + r")\W*$", re.I)
_FOE_SOURCE = re.compile(r"\b(?:according to|in what)\W+(?:the )?" + _FOE + r"\b|(?:بحسب|وفق|حسب)\s+" + _FOE_AR, re.I)
_NEXT_VOICE = re.compile(r"(?:[,;]| -| but| as| while| though| after)\s+(?:(?:but|and|as|while) )?(?=(?:the )?(?:kuwait\w*|u\.?s\.?|american?|washington|pentagon|centcom|italy|italian|rome|ministry|health|hospital|army|officials?|witnesses)\b)|\s(?:والكويت|لكن الكويت|والبنتاغون)\s", re.I)
_DID_HIT = _rx(r"\b(?:hit|hits|hitting|struck|strikes?|striking|destroy\w*|destruction|target(?:s|ed|ing)|attack(?:s|ed|ing)|launch(?:es|ed)|fired|kill(?:s|ed|ing)|wip(?:es|ed|ing) out|burn(?:s|ed|t)|ablaze|damag\w+|knock(?:s|ed)? out|level(?:s|ed)|flatten\w*|down(?:s|ed))\b", r"دمرنا|تدمير|دمرت?|(?:ت|ي)دمر|قصفنا|قصف|استهداف|استهدفنا|استهدفت?|ضربنا|ضربت?|ضرب|إصابة|أصبنا|مقتل|قتل")
_DISOWNS = _rx(r"\b(?:den(?:y|ies|ied)|did not|does not|was not|were not|not behind|no (?:role|part|link)|had no|never|nothing to do|false|untrue|baseless|unfounded|reject\w*|dismiss\w*|refut\w*|will|would|must|should|could|if)\b|n't\b", r"(?<!\w)(?:(?:ت|ي)نفي|نفت?|لم|ليس|سوف|س(?:ت|ن|ي)\w+)(?!\w)")


def their_words(h):
    """(the attacker is quoted, the rest of the headline): the rest is what others report."""
    if _FOE_SOURCE.search(h) or _FOE_LAST.search(h):
        return True, ''
    m = _FOE_FIRST.search(h)
    if not m:
        return False, h
    after = _NEXT_VOICE.search(h, m.end())
    return True, (h[:m.start()] + ' ; ' + (h[after.start():] if after else '')).strip(' ;')


# ── The other events ────────────────────────────────────────────────────
_THREATENS = _rx(r"\bthreat(?:s|en|ens|ened|ening)?\b|\bwarn(?:s|ed|ing|ings)?\b|\bvow(?:s|ed)?\b|\bultimatum\b|\blegitimate targets?\b|\bevacuat\w+\b", r"(?:ت|ي)هدد|هددت?|تهديد\w*|(?:ت|ي)توعد|توعد\w*|(?:ت|ي)حذر|حذرت?|تحذير\w*|أهداف مشروعة|انتقام")
_TARGET = _rx(r"\b(?:bases?|airports?|ports?|refiner\w+|oil ?fields?|(?:power|water|desalination) (?:plants?|stations?)|embass(?:y|ies)|camps?|patriot|(?:u\.?s\.?|american) (?:troops|forces|soldiers)|ali al.?salem|arifjan|buehring|bubiyan|failaka)\b", r"قاعدة|قواعد|القواعد|مطار|ميناء|مصف\w+|سفارة|السفارة|القوات (?:الأمريكية|الأميركية)|محطات|علي السالم|عريفجان")
_THREAT_BY = re.compile(r"(?:\biran\w*|\birgc|\btehran|\bguards|\bkata['\u2019]?[ie]+b \w+|\bmilitias?|\bfactions?|\bnujaba|إيران|طهران|الحرس الثوري|كتائب\s+\S+(?:\s+\S+)?|الفصائل|فصائل)(?:['\u2019]s)?(?:\W+[\w'\u2019-]+){0,5}?\W+(?:" + _THREATENS.pattern + ")", re.I)
_FOILS = _rx(r"\b(?:foil\w*|thwart\w*|disrupt\w*|bust\w*|uncover\w*|dismantl\w*|arrest\w*|detain\w*|captur\w*|nab\w*)\b", r"إحباط|(?:ت|ي)حبط|أحبطت?|ضبط|(?:ت|ي)ضبط|(?:ت|ي)عتقل|اعتقال|توقيف|(?:ت|ي)فكك|تفكيك")
_ARMED_PLOT = _rx(r"\b(?:plots?|cells?|infiltrat\w+|sabotage|assassinat\w+|bomb\w*|explosives?|weapons?|armed|terror\w*|attack plans?|planning (?:\w+ ){0,3}?attacks?|planned attacks?)\b", r"خلية|مخطط|تسلل|تخريب\w*|اغتيال|متفجرات|أسلحة|إرهاب\w*|هجمات|مسلح\w*")
_FOREIGN_HAND = _rx(_IRAN.pattern, _MILITIA.pattern, r"\bhe[sz]bollah\b|\bhi[sz]b[aou]llah\b|\bisis\b|\bislamic state\b|\bal.?qa[ei]da\b|\bhouthi\w*\b|\bforeign\b|\biraqis?\b", r"حزب الله|داعش|تنظيم الدولة|القاعدة|الحوثي\w*|خارجي\w*|أجنبي\w*")
_MONEY = _rx(r"\b(?:financ\w+|fund(?:s|ing|ed)?|launder\w*|donat\w+|money|posts?|tweets?|sectarian|insult\w*|slogans?|smuggl\w+ (?:drugs|alcohol))\b", r"تمويل|غسل أموال|تبرعات|تغريد\w*")
_EXPELS = _rx(r"\b(?:expel(?:s|led|ling)?|expulsion|persona non grata|unwelcome|no longer welcome|(?:thrown|kicked|ordered|orders?|throws?|kicks?|boots?|booted|turfed) (?:\w+ ){0,4}?out|boots?(?= (?:[\w'-]+ ){0,3}?(?:ambassador|envoy))|sent home|sends? (?:\w+ ){0,4}?home|(?:orders?|ordered|told|tells?|asks?|asked|gives?|given|has|have|demands?)\b.*\b(?:to leave|must leave|leaves?(?= within| in \d)|to (?:depart|go|quit)|to pack))\b|\b(?:hours|days) to (?:leave|depart|go|quit)\b|\bmust leave\b",
              r"(?:ت|ي)طرد|طردت?|طرد|غير مرغوب|(?:ت|ي)مهل|أمهلت?|(?:تطلب|طلبت|تأمر|أمرت|تدعو|دعت)\s.*مغادرة|(?:ساعة|أيام)\s+(?:لل|ل)مغادرة")
_RECALLS = _rx(r"\b(?:recall(?:s|ed|ing)?|withdraws?|withdrew|pulls?|pulled|calls? (?:back|home)|brings? home)\b(?:\W+[\w'-]+){0,4}?\W+(?:ambassador|envoy)\b|\b(?:calls?|called|brings?|brought|orders?|ordered)\b(?:\W+[\w'-]+){0,3}?\W+(?:ambassador|envoy) (?:back|home)\b|\b(?:ambassador|envoy)\b(?:\W+[\w'-]+){0,4}?\W+(?:recalled|called (?:back|home)|withdrawn)\b", r"(?:(?:ت|ي)ستدعي|استدعت|(?:ت|ي)سحب|سحبت?|استدعاء|سحب) (?:سفيرها|سفيره)")
_AMBASSADOR = _rx(r"\bambassadors?\b|\benvoys?\b", r"سفير\w*|السفير")
_CUTS = _rx(r"\b(?:cuts?|cutting|sever(?:s|ed|ing)?|breaks? off|broke off|suspends?|suspended)\W+(?:(?:all|its|diplomatic|off|the)\W+){0,3}?(?:ties|relations)\b", r"(?:(?:ت|ي)قطع|قطعت?|قطع) (?:ال)?علاقات\w*")
_NEIGHBOR = _rx(_IRAN.pattern, _IRAQ.pattern, _OTHER['saudi'].pattern)
_US_NAMES = r"(?:u\.?s\.?|america\w*|united states|washington|state department|pentagon)"
_US_EMBASSY = _rx(r"(?<!\w)" + _US_NAMES + r" diplomats\b.*\bembassy\b", r"(?<!\w)" + _US_NAMES + r"(?:'s)? (?:\w+ )?embassy\b", r"(?<!\w)" + _US_NAMES + r"(?!\w)(?:\W+(?!british|french|german|italian|indian|canadian|as\b|after\b|while\b)[\w'-]+){0,6}?\W+embassy\b", r"السفارة (?:الأمريكية|الأميركية)|سفارة (?:الولايات المتحدة|واشنطن)|(?:واشنطن|الولايات المتحدة|الخارجية الأمريكية|الخارجية الأميركية)(?:\s+\S+){0,5}?\s+(?:ال|ل|ب)?سفار\w+")
_BECAUSE_OF_FEAR = _rx(r"\b(?:over|amid|on|due to|because of|citing|for)\W+(?:\w+\W+){0,3}?(?:fears?|risks?|concerns?|threats?|potential \w+|possible \w+)\b.*$")
_SUSPENDS = _rx(r"\b(?:suspend\w*|shutter(?:s|ed|ing)?|clos(?:es|ed|ing|ure)|shut(?:s|ting)?(?: down)?|halt(?:s|ed)?|evacuat\w+|cease[sd]?|pauses?|paused)\b(?!\W+(?:\w+\W+){0,3}?(?:holiday|road|street))", r"(?:ت|ي)علق|تعليق|(?:ت|ي)غلق|إغلاق|إخلاء|أغلقت?|علقت?")
_NOT_SHUT = _rx(r"\b(?:reopen\w*|resum\w*|remains? open|holiday|christmas|new year|national day|weather|visa interviews?)\b", r"إعادة فتح|(?:ت|ي)ستأنف|استئناف|عطلة")
_DISPUTED_SEA = _rx(r"\bkhor abdull?ah\b|\b(?:durra|dorra|arash)\b(?: (?:gas|oil))?|\b(?:disputed|offshore|joint) gas ?field\b", r"خور عبد ?الله|حقل (?:الدرة|آرش)|الدرة")
_NAVAL = _rx(r"\b(?:nav(?:y|al)|coast ?guards?|gunboats?|warships?|patrol boats?|speedboats?|frigates?|vessels?|boats)\b", r"خفر السواحل|بحري\w*|زوارق|زورق|سفن حربية|دوريات")
_FACE_OFF = _rx(r"\b(?:stand-?offs?|face-?offs?|confront\w*|block(?:s|ed|ing|ade)?|seiz\w+|chas(?:es|ed)|expel\w*|surround\w*|warning shots?|harass\w*|intercept\w*|collid\w*|ram(?:s|med)|tense)\b", r"مواجهة|(?:ت|ي)عترض|احتجاز|(?:ت|ي)حتجز|طلقات تحذيرية|توتر|(?:ت|ي)طرد|حصار")
_ARMED_MEN = r"(?:gunm[ae]n|armed (?:men|group|infiltrators?|assailants?|boats?)|assailants?|infiltrators?|commandos?|irgc (?:\w+ )?(?:members?|fighters|unit|team|boats?|forces?|operatives)|militants?|fighters|iran(?:ian)? (?:\w+ )?(?:commandos?|forces?|troops|boats?|gunboats?|navy)|militiam[ae]n|raiders)"
_LANDS = re.compile(r"\b" + _ARMED_MEN + r"\b(?:\W+[\w'\u2019-]+){0,5}?\W+(?:lands?|landed|storm(?:s|ed)?|raid(?:s|ed)?|infiltrat(?:es?|ed)|enter(?:s|ed)?|cross(?:es|ed)? into|com(?:es?|ing) ashore|attack(?:s|ed)?)\b|\b(?:clash\w*|gun ?battles?|gunfight|firefight|exchang\w+ fire|trad\w+ fire|shoot-?out|fights? off|repels?)\b(?:\W+[\w'\u2019-]+){0,6}?\W+" + _ARMED_MEN + r"\b|\b(?:armed|amphibious|seaborne|sea-borne|boat-borne|commando) (?:raid|landing|assault|incursion|assailants?)\b"
                    r"|(?:مسلحون|مسلحين|متسللين|متسللون|زوارق إيرانية|قوة إيرانية)(?:\s+\S+){0,5}?\s+(?:إنزال|(?:ت|ي)نزل|اقتح\w+|(?:ت|ي)قتحم|(?:ت|ي)هاجم|تسلل\w*)|(?:اشتباك\w*|تبادل (?:ل?إطلاق )?(?:ال)?نار)(?:\s+\S+){0,5}?\s+(?:مسلح\w*|متسلل\w*|زوارق|خفر السواحل)", re.I)
_MEN = _rx(r"\b" + _ARMED_MEN + r"\b|\b(?:armed|masked) \w+s\b|\b(?:intruders?|iranians|attackers|invaders)\b|\b(?:iran(?:ian)?|irgc|iraqi|militia) (?:\w+ )?(?:speedboats?|boats?|marines|soldiers|units?|landing (?:party|craft))\b", r"مسلحون|مسلحين|متسلل\w*|(?:قوة|قوات|زوارق|جنود|عناصر) (?:من الحرس الثوري|إيراني\w*|عراقي\w*)")
_ASHORE = _rx(r"\bland(?:s|ed|ing)?\b(?= (?:on|in|at|by|troops|party)\b)|\blanded\b|\b(?:c[ao]m(?:e|es|ing)|step(?:s|ped)?|got|put|w(?:ade|ading)|slip(?:s|ped)?|swam|swim) ashore\b|\b(?:storm(?:s|ed)?|raid(?:s|ed)?|infiltrat(?:es?|ed)|slip(?:s|ped) into|sneak(?:s|ed)? into|cross(?:es|ed)? into)\b", r"إنزال|(?:ت|ي)نزل\w*|نزل(?:وا|ت|)(?!\w)|اقتح\w+|(?:ت|ي)قتحم\w*|تسلل(?:وا|ت)|وصلوا")
_FIGHT = _rx(r"\b(?:clash(?:es|ed)?|gun ?-?battles?|gun ?-?fights?|fire ?-?fights?|(?:exchang|trad|swap)\w* (?:gun ?|heavy )?fire|shoot-?outs?|opens? fire|opened fire|fired on|fights? off|fought off|battl(?:es?|ed|ing)(?= (?:\w+ ){0,2}?(?:raiders|gunm[ae]n|militants?|infiltrators?|intruders?|commandos?|attackers|troops|forces|fighters)))\b", r"اشتباك\w*|تبادل (?:ل?إطلاق )?(?:ال)?نار|معركة")
_KW_FORCE = _rx(r"\bkuwait(?:i|'s)?\b(?:\W+\w+){0,2}?\W+(?:troops|forces?|army|soldiers?|coast ?guards?|navy|guards?|police|patrols?|marines|security|boats?)\b", r"(?:الجيش|القوات|قوات|خفر السواحل|جنود|دورية) (?:ال)?كويتي\w*|خفر السواحل")
_FRIENDS = _rx(r"\b(?:joint(?:ly)?|allied|coalition|training|welcom\w*|(?:u\.?s\.?|american|british|pakistani|saudi) (?:and|,) kuwaiti|kuwaiti and (?:u\.?s\.?|american|british|pakistani|saudi))\b", r"مشترك\w*")
_CLASH_SEA = re.compile(r"\b(?:kuwait\w*)\b(?=.*\b(?:coast ?guards?|navy|naval|patrol|boats?)\b)(?=.*\b(?:clash\w*|exchang\w+ fire|trad\w+ fire|gun ?battle|firefight|shoot-?out|fired on|opens? fire|opened fire)\b)", re.I)
_KW_STRIKES = re.compile(r"\bkuwait(?:i)?(?:['\u2019]s)?\b(?:\W+[\w'\u2019-]+){0,4}?\W+(?:says? it (?:has )?(?:struck|hit|bombed|attacked|carried out (?:air ?)?strikes)|(?:launch|carr(?:y|ies|ied)|conduct|announce|confirm)\w*(?:\W+out)?\W+(?:\w+\W+){0,3}?(?:air ?)?(?:strikes?|raids?)\b(?:\W+[\w'\u2019-]+){0,4}?\W+(?:in|on|inside|against)\W+(?:\w+\W+){0,3}?(?:iraq\w*|iran\w*|militia\w*|basra|kataib|launch))|\bkuwait(?:i)? (?:jets|warplanes|air force|forces|army|military)\b(?:\W+[\w'\u2019-]+){0,2}?\W+(?:strikes?|struck|bombs?|bombed|hits?|hit)\b(?:\W+[\w'\u2019-]+){0,5}?\W+(?:iraq\w*|iran\w*|basra|militia\w*)"
                         r"|(?:الكويت|الجيش الكويتي|سلاح الجو الكويتي)(?:\s+\S+){0,3}?\s+(?:تقصف|يقصف|قصف|شن غارات|(?:ت|ي)شن|(?:ت|ي)ستهدف)(?:\s+\S+){0,5}?\s+(?:في العراق|داخل العراق|في إيران|داخل إيران|في البصرة)", re.I)
_CONFIRMS = _rx(r"\b(?:says?|said|announces?|announced|confirms?|confirmed|statement)\b", r"(?:ت|ي)علن|أعلن\w*|(?:ت|ي)ؤكد|بيان")
_FROM_KUWAIT = _rx(r"\b(?:strikes?|attacks?|missiles?|rockets?|drones?|jets|himars|sorties|launch(?:es|ed)?|fired)\b(?:\W+[\w'\u2019-]+){0,5}?\W+from (?:(?:the|a|an|its|their|inside|within|in|at|of|us|u\.s\.|american|air|military|bases?|camps?|sites?|launchers|northern|southern|western|eastern|desert|(?:the )?ali al.?salem|camp \w+) ){0,6}?(?:kuwait\b(?!i (?:says|condemn))|kuwaiti (?:soil|territory|bases?|land))", r"(?:انطلقت|أطلقت|انطلاق\w*|ضربات|صواريخ)(?:\s+\S+){0,4}?\s+من (?:الأراضي الكويتية|الكويت|داخل الكويت)")
_FORCE = r"(?:iran(?:ian)?|irgc|iraqi|foreign|militia\w*|kataib \w+|revolutionary guards?)"
_HOLDS = re.compile(r"\b" + _FORCE + r"\b(?:\W+(?:troops|forces|army|marines|commandos|fighters|soldiers|guards|navy|units?|militia\w*))?(?:\W+[\w'\u2019-]+){0,2}?\W+(?:seiz(?:e|es|ed)|captur(?:e|es|ed)|occup(?:y|ies|ied)|hold(?:s|ing)?|takes? (?:over|control of)|took (?:over|control of)|take|takes|control(?:s|led)?|invad(?:e|es|ed))\W+(?:[\w'\u2019-]+\W+){0,4}?(?:kuwait(?:i)?(?: (?:island|border|town|post|territory|soil|city|land))?|bubiyan|failaka|warbah|abdali|umm al.?maradim|miskan)\b"
                    r"|\b(?:bubiyan|failaka|warbah|kuwaiti island)\b.{0,30}\b(?:occupied|captured|seized|held|overrun) by\b|(?:القوات|قوات|الحرس الثوري|الجيش)(?:\s+(?:ال)?(?:إيراني|عراقي)\w*)?\s+(?:(?:ت|ي)حتل|احتلت?|(?:ت|ي)سيطر على|سيطرت? على)(?:\s+\S+){0,3}?\s+(?:بوبيان|فيلكا|وربة|العبدلي|الكويت|أراض كويتية)", re.I)
_GROUND = r"(?:bubiyan|boubyan|failaka|warbah|umm al.?maradim|miskan|al.?abdali|abdali|(?:part of |parts of )?kuwaiti? (?:\w+ )?(?:islands?|territory|soil|land|town|city|border (?:post|town|crossing|area)))"
_GROUND_AR = r"(?:(?:ال)?جزيرة (?:بوبيان|فيلكا|وربة)|بوبيان|فيلكا|وربة|العبدلي|أراض(?:ي)? كويتية|جزيرة كويتية)"
_TAKER = r"(?:iran(?:ian)?s?|irgc|guards|tehran|iraqi?s?|baghdad|militia\w*|kataib \w+|foreign|invading|enemy)"
_TAKES = r"(?:seiz(?:e|es|ed|ing)|captur(?:e|es|ed|ing)|occup(?:y|ies|ied|ying)|t(?:ake|akes|ook)(?: (?:over|control of|hold of|full control of))?|overr[ua]ns?|invad(?:e|es|ed)|controls?|holds?|annex(?:es|ed)?|storms? and holds?)"
_HELD_ANY = re.compile(r"\b" + _TAKER + r"\b(?:\W+[\w'-]+){0,4}?\W+" + _TAKES + r"\W+(?:(?!on\b|in\b|at\b|near\b|off\b|from\b|after\b|part in\b|aim\b)[\w'-]+\W+){0,4}?" + _GROUND + r"\b"
                       r"|\b" + _GROUND + r"\b(?:\W+[\w'-]+){0,3}?\W+(?:falls? (?:to|into|under)|fell (?:to|into|under)|(?:is |now |still |comes? |remains? ){0,2}(?:under|in the hands of|in)|(?:is |was |been )?(?:captured|seized|occupied|taken|overrun|held|annexed|invaded|controlled|lost)(?: over)?(?: by| to)?)\W+(?:[\w'-]+\W+){0,3}?" + _TAKER + r"\b(?!\W+(?:drone|missile|rocket|attack|strike|threat|fire|pressure|air|jet)s?\b)"
                       r"|\bkuwait\w*\b(?:\W+[\w'-]+){0,3}?\W+(?:loses?|lost|cedes?|surrenders?)\W+(?:control of\W+)?(?:[\w'-]+\W+){0,2}?" + _GROUND + r"\b"
                       r"|(?:إيران\w*|العراقي\w*|الحرس الثوري)\s+(?:\S+\s+){0,3}?(?:(?:ت|ي)حتل|احتلت?|(?:ت|ي)سيطر\w* على|سيطرت? على|(?:ت|ي)ستولي على|استولت? على)\s+(?:\S+\s+){0,2}?" + _GROUND_AR
                       + r"|(?:(?:ت|ي)حتل|احتلت?|احتلال|(?:ت|ي)سيطر على|سيطرت? على|(?:ت|ي)ستولي على)\s+(?:\S+\s+){0,2}?" + _GROUND_AR + r"|(?:القوات|قوات)\s+(?:ال)?إيرانية\s+.*?(?:(?:ت|ي)حتل|(?:ت|ي)سيطر على).*?" + _GROUND_AR + "|" + _GROUND_AR + r"(?:\s+\S+){0,3}?\s+(?:تحت|بيد|في قبضة|سقطت? بيد)\s+(?:\S+\s+){0,3}?(?:إيران\w*|الإيراني\w*|الحرس الثوري|العراقي\w*)", re.I)
_TAKEN_BACK = _rx(r"\b(?:recaptur\w*|retak\w+|retook|regain\w*|liberat\w*|takes? back|took back|fail(?:s|ed)? to|tr(?:y|ies|ied) to|attempt\w*|plan\w*|bid to|repel\w*|foil\w*|thwart\w*|prevent\w*|not|never|wants?|threaten\w*|vow\w*)\b|n't\b", r"استعادة|تحرير|محاولة|إحباط|(?:ت|ي)حبط|لم |(?:ت|ي)هدد|فشل")
_NOT_HELD = _rx(r"\b(?:by storm|part in|festival|lead|title|event|aim|note|notice|credit|offence|offense|access|waters|airspace|sea lanes?|tankers?|vessels?|ships?|boats?|assets?|accounts?|shipments?|drugs|market|talks|exercise|drill|embassy|citizens?|crew|sailors?|fishermen)\b", r"ناقلة|سفينة|قارب|أصول")
_WAR = re.compile(r"\bkuwait\b(?:\W+[\w'\u2019-]+){0,2}?\W+(?:declares? war|(?:is |goes to |at )war (?:with|on|against))\W+(?:\w+\W+){0,2}?(?:iran|iraq)\b|\b(?:open |full-scale )?war (?:breaks out |erupts )?between (?:kuwait and (?:iran|iraq)|(?:iran|iraq) and kuwait)\b|\b(?:iran|iraq) declares? war on kuwait\b"
                  r"|\bkuwaiti and (?:iranian|iraqi) (?:army|troops|forces|armies|soldiers|jets) (?:\w+ )?(?:battle|fight|in (?:heavy |fierce |open )?(?:fighting|battles?))\w*\b|\b(?:iranian|iraqi) and kuwaiti (?:army|troops|forces|armies|soldiers|jets) (?:\w+ )?(?:battle|fight|in (?:heavy |fierce |open )?(?:fighting|battles?))\w*\b|(?:الكويت|إيران|العراق) (?:ت|ي)علن الحرب على (?:الكويت|إيران|العراق)", re.I)
_CUT_OIL = re.compile(r"\b(?:halt(?:s|ed)?|stops?|stopped|suspend(?:s|ed)?|shut(?:s|ting)?(?: (?:down|in))?|knock(?:s|ed)? out|cripple[sd]?|cuts?(?: off)?|paraly[sz]e[sd]?)\b\W+(?:[\w'\u2019-]+\W+){0,3}?(?:oil|crude) (?:exports?|shipments|loadings?)\b|\b(?:oil|crude) (?:exports?|shipments|loadings?)\W+(?:\w+\W+){0,2}?(?:halted|stopped|suspended|shut|cut off|at a standstill|paraly[sz]ed)\b|(?:توقف|وقف|تعليق|(?:ت|ي)وقف) (?:\S+ )?(?:صادرات|تصدير) (?:ال)?نفط", re.I)
_CUT_GRID = re.compile(r"\b(?:black-?outs?|power (?:cuts?|outages?|is out|out)|(?:electricity|power|water) (?:supply |supplies )?(?:\w+ )?(?:cut|lost|off|out|fails?|down))\b(?=.*\b(?:most of|across|nationwide|countrywide|entire|whole|much of|large parts of|millions)\b)|\b(?:most of|across|nationwide|countrywide|entire|whole|much of)\b.*\b(?:black-?outs?|without (?:power|water|electricity)|power (?:cuts?|outages?)|loses? (?:power|water))\b|انقطاع (?:ال)?(?:كهرباء|تيار|مياه)\S*(?:\s+\S+){0,4}?\s+(?:معظم|أنحاء|عموم|كامل|كل)", re.I)
_UTILITY = _rx(r"\b(?:taps?|lights|power|electricity|water|grid)\b", r"كهرباء|التيار|مياه|الماء")
_GONE = _rx(r"\b(?:cut(?:s|ting)?(?: off)?|without|no|lost|los(?:es?|ing)|loss of|out|off|knock(?:s|ed)? out|dark(?:ness)?|black-?outs?|outages?|fails?|failed|collaps\w+|deprive[sd]?|run(?:s|ning)? dry)\b", r"انقطاع|بلا |بدون|دون|انقطعت?|(?:ت|ي)قطع|قطع")
_WIDE = _rx(r"\b(?:most of|across|nationwide|countrywide|country|entire|whole|much of|large parts of|half of|all of|majority|(?:hundreds of thousands|million|millions)|plung\w+ into (?:total )?dark\w*)\b", r"معظم|أنحاء|عموم|كامل|كل |البلاد|ملايين|مليون|غالبية")
_OIL_OUT = _rx(r"\b(?:oil|crude)\b(?=.*\b(?:exports?|shipments?|loadings?|leav(?:es?|ing)|cargo\w*|tankers?|flows?)\b)|\b(?:exports?|shipments?|loadings?) of (?:oil|crude)\b", r"(?:صادرات|تصدير|شحنات)\s+(?:\S+\s+)?(?:ال)?نفط")
_STOPPED = _rx(r"\b(?:halt(?:s|ed|ing)?|stops?|stopped|standstill|suspend(?:s|ed)?|paraly[sz]e[sd]?|frozen|cease[sd]?|cut off|no (?:oil|crude)|zero|cripple[sd]?|shut(?:s|ting)?(?: (?:down|in))?|grind\w* to|brings? .* to a)\b", r"توقف|وقف|تعليق|(?:ت|ي)وقف|شلل")
_BACK_OR_NOT = _rx(r"\b(?:restor\w*|resum\w*|returns?|returned|repair\w*|reopen\w*|back (?:on|online|to)|not|unaffected|normal(?:ly)?|continu\w*|uninterrupted|despite|avoids?|averts?|iran(?:ian|'s)? (?:oil|crude|exports?))\b|n't\b", r"استعادة|عودة|(?:ت|ي)ستأنف|استئناف|لم |إعادة")
_HIT_WORD = _rx(r"\battack\w*|\bstrikes?\b|\bstruck\b|\bhits?\b|\bdrones?\b|\bmissiles?\b|\bbomb\w*", r"هجوم|هجمات|قصف|ضربات|ضربة")
_PARTLY = _rx(r"\b(?:some|partial\w*|slightly|briefly|minutes|planned|scheduled|maintenance|rolling|asia|india|discount|hormuz)\b", r"جزئي|صيانة|مبرمج")
_EMIR = _rx(r"\bkuwait(?:['\u2019]s|i)? (?:\w+ ){0,2}?emir\b|\bemir of kuwait\b|\bsheikh mishal\b|\bemir sheikh\b", r"أمير (?:دولة )?الكويت|الشيخ مشعل")
_EMIR_KNOWN = _rx(r"\bmishal\b.*\b(?:ascends?|ascended|new emir|sworn in|named|becomes?|succeeds?|takes? over)\b|\b(?:names?|swears in|gets|new emir)\b.*\bmishal\b", r"مبايعة (?:الشيخ )?مشعل")   # emir since December 2023: an old story with a new date
_EMIR_GONE = _rx(r"\b(?:becomes? (?:the )?(?:new )?emir|named (?:new )?emir|dies|died|dead|death of|passes away|passed away|abdicat\w+|steps? down|succeeds?|sworn in as emir|new emir)\b", r"وفاة|توفي|رحيل|يتنازل|مبايعة")
_LEAVE = _rx(r"\b(?:urges?|tells?|told|advis\w+|orders?|calls? on)\b(?:\W+[\w'\u2019-]+){0,4}?\W+(?:citizens|nationals|families|staff|personnel|americans|britons|dependents)\b(?:\W+[\w'\u2019-]+){0,3}?\W+(?:to )?(?:leave|depart|evacuate|avoid|shelter)\b|\bordered departure\b", r"(?:ت|ي)دعو (?:مواطنيها|رعاياها)(?:\s+\S+){0,3}?\s+(?:مغادرة|لمغادرة|إلى مغادرة)")
_DEAL_NO = _rx(r"\b(?:reject\w*|scrap\w*|annul\w*|void\w*|walks? out|withdraws? from|collaps\w+|suspend\w*)\b", r"(?:ت|ي)رفض|إلغاء|(?:ت|ي)لغي|انهيار|بطلان")
_BORDER_TALKS = _rx(r"\b(?:border|maritime|demarcation|khor abdull?ah|joint committee)\b", r"الحدود|ترسيم|خور عبد ?الله|اللجنة المشتركة|بحرية")
_DEAL_YES = _rx(r"\b(?:agree(?:s|d|ment)?|progress|sign(?:s|ed)?|resume[sd]?|committee meets|welcomes?|deal|joint (?:patrols?|committee))\b", r"اتفاق|تقدم|(?:ت|ي)وقع|استئناف|لجنة مشتركة")
_LAUNCHERS = _rx(r"^\W*(?:iraq|baghdad)\w*(?:'s)?(?:\W+(?!fisherm)[\w'-]+){0,3}?\W+(?:arrest(?:s|ed)?|detain(?:s|ed)?|seiz(?:es|ed)|foil(?:s|ed)?|raid(?:s|ed)?)\b.*\b(?:launch\w*|drones?|rockets?|kuwait)\b", r"العراق.*(?:(?:ت|ي)عتقل|اعتقال|ضبط).*(?:مسيرات|صواريخ|منصات|الكويت)")
_STAND_DOWN = _rx(r"\b(?:halt|suspend|stop|end|pause)\w*\b(?:\W+\w+){0,4}?\W+(?:attacks|operations|strikes)\b|\bstand(?:s|ing)? down\b", r"(?:تعليق|وقف|(?:ت|ي)علق|(?:ت|ي)وقف) (?:ال)?(?:هجمات|عمليات)")
_US_IRAN_DEAL = _rx(r"\b(?:u\.?s\.?|washington)\b.*\biran\w*\b.*\b(?:cease-?fire|truce|deal|agreement)\b.*\b(?:reached|signed|agreed|announced|holds|begins|takes effect)\b|\b(?:u\.?s\.?(?:,| and) iran|iran(?:,| and) (?:the )?u\.?s\.?)\b.*\b(?:agree|sign|reach)\w*\b.*\b(?:cease-?fire|truce|deal|agreement)\b", r"(?:واشنطن|أمريكا|الولايات المتحدة) و(?:طهران|إيران).*(?:اتفاق|هدنة|وقف إطلاق النار)")


_DIGITS = {0x660 + i: str(i) for i in range(10)}


def _norm(h):
    h = re.sub(r"[\u064b-\u0652\u0640]", '', str(h or ''))          # Arabic vowel marks
    h = h.translate(_DIGITS).replace('مسيَّر', 'مسير').replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"')
    return re.sub(r"\s+", ' ', h).strip()


def side_of(h):
    """Who attacks: 'iraq' for a militia or a launch from Iraq, 'iran' for Iran itself, or ''."""
    bare = _PRO_IRAN.sub(' ', h)
    if _MILITIA.search(h) or re.search(r"\bfrom (?:\w+ ){0,2}?iraq|iraqi (?:drones?|territory|soil|militia\w*|armed|faction\w*)|من (?:الأراضي العراقية|العراق)|العراقية", h, re.I):
        return 'iraq'
    return 'iran' if _IRAN.search(bare) else 'iraq' if _PRO_IRAN.search(h) else ''


def _others(h):
    return [k for k, rx in _OTHER.items() if rx.search(h)]


def _aimed_elsewhere(h):
    """The attack in this headline was aimed at another country, and Kuwait only speaks of it."""
    if _SELF.search(h):
        return False
    other = [k for k in _others(h) if re.search(r"(?:\b|(?<=\s))" + _AIM + "(?:" + _OTHER[k].pattern + ")", h, re.I) or re.search("(?:" + _OTHER[k].pattern + r")\W+(?:\w+\W+)?(?:attacks?|strikes?)\b", h, re.I)]
    return bool(other) and not _AIMED.search(h) and not _ALARM.search(h)


def _number(s):
    s = s.lower()
    return int(s) if s.isdigit() else _NUMBERS.get(s, 0) or _NUMBERS_AR.get(s, 0)


def harm_in(h, claim=False):
    """(harm, deaths): what this headline reports from an attack in Kuwait."""
    if claim:
        return False, 0
    text = re.sub(r",\s*(?:including|among them|most|many|some|all)\b[^,]*,", ' ', _REVENGE.sub(' ', _NO_HARM.sub(' ', h)), flags=re.I)
    hurt, dead = False, 0
    for part in _PARTS.split(text):
        if not part or (_others(part) or _IRAQ.search(part) or _IRAN.search(part) and re.search(r"\bin (?:\w+ )?iran\b", part, re.I)) and not _KUWAIT.search(part):
            continue                                    # the harm is somewhere else
        if re.search(r"\b(?:in|inside|on|near) (?:\w+ ){0,2}?(?:iraq|iran|lebanon|yemen|saudi arabia|riyadh|syria)\b", part, re.I) or re.search(r"\bin (?:iraq|iran|lebanon) strikes?\b", part, re.I):
            continue
        if (_KILLED.search(part) or _HURT.search(part)) and not _THEIR_DEAD.search(part):
            hurt = True
            for rx in _TOLL:
                for m in rx.finditer(part):
                    dead = max(dead, _number(m.group(1)))
            if _KILLED.search(part) and not dead:
                dead = 1
        if _DAMAGE.search(part) and (_BASE.search(part) or _BASE.search(h)) and not re.search(r"\b(?:destroy\w*|shot down|neutrali[sz]\w+)\W+(?:\w+\W+){0,4}?" + _WEAPON, part, re.I) or _SITE_HIT.search(part) or _BLAST_AT.search(part) and re.search(r"\b" + _WEAPON + r"\b|" + _WEAPON_AR, h, re.I):
            hurt = True
    return hurt, dead


_US_PEOPLE = _rx(r"(?<!\w)(?:americans|u\.?s\.? (?:\w+ )?(?:radar|command|hangar|drone \w+|jets?|aircraft|helicopters?|troops|soldiers))\b", r"(?:رادار|جنود|جنديين|طائرة|منظومة)\s+(?:\S+\s+)?(?:أمريكي|أميركي)\w*")


_EMBASSY_OR_ENVOY = _rx(r"\b(?:embass(?:y|ies)|ambassadors?|envoys?|diplomats?)\b")


def attack_in(h):
    """{'side', 'alarm', 'claim', 'us', 'harm', 'dead'} when the headline reports an attack on Kuwait, else None."""
    h = _norm(h)
    if not _KUWAIT.search(h) or _NOT_NEWS.search(h) or _OLD.search(h):
        return None
    if no_attack(h) or _LOOKED_AT.search(h) or of_the_past(h) or _FACT_CHECK.search(h):
        return None
    quoted, rest = their_words(h)
    if quoted:
        ours = _attack_in(rest) if _KUWAIT.search(rest) and re.search(r"\w", rest) else None
        whole = _attack_in(h)
        if ours and (ours['harm'] or ours['firm']):     # Kuwait or a witness reports it too
            return dict(ours, side=ours['side'] or side_of(h), us=ours['us'] or bool(_US_SITE.search(h)))
        hurt = harm_in(rest) if not ours and _KUWAIT.search(rest) and not _DISOWNS.search(rest) and (_KILLED.search(rest) or _HURT.search(rest)) else (False, 0)
        if hurt[0]:                                     # "Six killed at Kuwait base, Pentagon says, as Iran's Guards claim victory"
            return {'side': side_of(h), 'alarm': False, 'claim': False, 'firm': True, 'us': bool(_US_SITE.search(h)), 'harm': True, 'dead': hurt[1]}
        if _DISOWNS.search(h) or _aimed_elsewhere(h) or _FROM_KUWAIT.search(h) or _KW_STRIKES.search(h):
            return None
        if whole or _DID_HIT.search(h) and (_BASE.search(h) or _US_SITE.search(h) or _AIMED.search(h) or _US_PEOPLE.search(h)):
            return {'side': side_of(h), 'alarm': False, 'claim': True, 'firm': False, 'us': bool(_US_SITE.search(h) or _US_PEOPLE.search(h)), 'harm': False, 'dead': 0}
        return None
    return _attack_in(h)


def _attack_in(h):
    if (_EMBASSY_OR_ENVOY.search(h) and re.search(r"\b(?:after|following|over|amid|since)\W+(?:\w+\W+){0,3}?(?:attacks?|strikes?)\W*$", h, re.I) and not _ATTACK.search(re.sub(r"\b(?:after|following|over|amid|since)\b.*$", ' ', h, flags=re.I))
            and not _KILLED.search(h)):
        return None                                     # what a state did after an attack that is known already
    if _FIGHT.search(h) and _MEN.search(h) and not re.search(r"\b" + _WEAPON + r"\b|" + _WEAPON_AR, h, re.I):
        return None                                     # a clash on the ground: classify() reads it as a landing
    if not _ATTACK.search(h) and not (_KILLED.search(h) and re.search(r"\btoll\b", h, re.I)):
        return None
    if _AT_SEA.search(h) and not _IN_PORT.search(h) or _KW_STRIKES.search(h) or _FROM_KUWAIT.search(h):
        return None
    alarm = bool(_ALARM.search(h))
    if _MAYBE.search(h) and not alarm or re.search(r"\?\s*$|؟\s*$", h):
        return None
    if _aimed_elsewhere(h):
        return None
    main = _BACKGROUND.sub(' ', h)
    background = main != h and not _KUWAIT.search(main)
    speaker = bool(_SPEAKER.search(h))
    aimed = bool(_AIMED.search(h) or _NOUN.search(h) or _IN_KUWAIT_AR.search(h))
    side = next((side_of(p) for p in _PARTS.split(h) if _KUWAIT.search(p) and _ATTACK.search(p) and side_of(p)), '') or side_of(h)
    if background:                                      # "US strikes Iraq after Kuwait attack": known already, and no news of it
        return None
    if speaker and not alarm and not aimed and not (side or re.search(r"\b" + _WEAPON + r"\b|" + _WEAPON_AR, h, re.I)):
        return None
    if speaker and not alarm and not aimed and (_IRAQ.search(h) or side) and re.search(r"\b(?:remarks?|statement|border|airspace use|maps?)\b", h, re.I) and not re.search(r"\battacks?\b|\bdrones?\b|\bmissiles?\b", h, re.I):
        return None
    if not (alarm or aimed or speaker or re.search(r"\bkuwait\b", h, re.I) and (_SITE_HIT.search(h) or _DAMAGE.search(h) and _BASE.search(h) and re.search(r"\b" + _WEAPON + r"\b", h, re.I))):
        return None
    if not alarm and re.search(r"\bthreat(?:s|en|ens|ened|ening)?\b|\bvow(?:s|ed)?\b|\bwarn(?:s|ed|ing)?\b|(?:ت|ي)هدد|تهديد", h, re.I) and not re.search(r"\b(?:attack(?:s|ed)?|strikes?|struck|hits?|launch\w*|fire[sd]|drones?|missiles?)\b(?=.*\bkuwait)(?!.*\bwill\b)", re.sub(r"\bthreat\w*\W+(?:to\W+)?\w+|\bvow\w*\W+(?:to\W+)?\w+|\bwarn\w*\W+(?:of\W+|to\W+)?(?:it will\W+)?\w+", ' ', h), re.I):
        return None                                     # a threat, not an attack
    if _FOILS.search(h) and _ARMED_PLOT.search(h) and re.search(r"\b(?:plots?|cells?|infiltrat\w+|arrest\w*|planned|planning)\b|خلية|مخطط|تسلل", h, re.I):
        return None                                     # a plot, not an attack
    if re.search(r"\b(?:den(?:y|ies|ied)|no role|had no|not behind|rejects? (?:claims?|accusations?))\b|(?:ت|ي)نفي|نفت", h, re.I) and not (alarm or speaker):
        return None
    lead = _PARTS.split(h)[0]
    attacker_speaks = bool(re.search(r"^\W*(?:iraq'?s? |iraqi |pro-iran\w* |iran(?:-backed)?'?s? |iranian )*(?:" + _MILITIA.pattern + "|" + _IRAN.pattern + r")(?:'s)?(?:\W+[\w'-]+){0,4}?\W+(?:" + _CLAIMS.pattern + "|" + _SAYS.pattern + ")", h, re.I))
    claims_part = bool(_CLAIMS.search(h) and side)
    claim = not alarm and not speaker and not _CONDEMN.search(h) and (attacker_speaks or claims_part or bool(_REPORTEDLY.search(h)))
    if alarm and claims_part and not speaker and not re.search(r"^\W*(?:kuwait|الكويت|الدفاعات|الجيش)", lead, re.I):
        alarm = False
        claim = True
    # "Iran hits Kuwaiti air base" with no word from Kuwait is the attacker's story, told by an outlet.
    firm = alarm or speaker or bool(_CONDEMN.search(h))
    says = bool(re.search(r"\b(?:guards|irgc|iran|militia|hezbollah)\b(?:\W+\w+){0,2}?\W+(?:says?|claims?)\b", h, re.I))
    owned = re.sub(r"\W+(?:claimed by|as|after|while)\W+" + _FOE + r"\b.*$|\W+claimed by\b.*$", ' ', h, flags=re.I) if claim and not attacker_speaks and re.search(r"\bclaimed by\b", h, re.I) else ''
    if owned and harm_in(owned)[0]:                     # "Three dead in an attack claimed by ...": the outlet reports the dead
        claim = False
    harm, dead = harm_in(owned if owned and not claim else re.sub(r"\b(?:as|after)\W+(?:iran's |the )?(?:guards|irgc|iran|militia\w*)\W+(?:says?|claims?).*$", ' ', h, flags=re.I) if says else h, claim)
    if alarm and dead and not re.search(r"\bkill|\bdead\b|\bdie|مقتل|قتل", h, re.I):
        dead = 0
    return {'side': side, 'alarm': alarm, 'claim': claim, 'firm': firm or harm, 'us': bool(_US_SITE.search(h)), 'harm': harm, 'dead': dead}


KINDS = ('held', 'war', 'cutoff', 'mass', 'harm', 'landing', 'strikes', 'campaign', 'launch', 'threat', 'plot', 'rupture', 'embassy', 'standoff')      # the strongest first
LEVEL_OF = {'held': 5, 'war': 5, 'cutoff': 4, 'mass': 5, 'harm': 4, 'landing': 4, 'strikes': 4, 'campaign': 4, 'launch': 3, 'threat': 3, 'plot': 3, 'rupture': 3, 'embassy': 3, 'standoff': 3}
FROM_ATTACKS = ('mass', 'harm', 'campaign', 'launch')
WATCHED = ('vague_threat', 'recall', 'launchpad', 'reported_strike', 'succession', 'talks_fail', 'leave')
GOOD = ('talks', 'launchers', 'stand_down', 'us_iran_deal')


def classify(head):
    """The kind of event, other than an attack, that one headline reports, or ''. The kinds in
    WATCHED and GOOD never move the level."""
    h = _norm(head)
    kw = bool(_KUWAIT.search(h))
    if _NOT_NEWS.search(h) or _OLD.search(h):
        return ''
    if not kw:
        if _US_IRAN_DEAL.search(h) and not _MAYBE.search(h) and not re.search(r"\b(?:no|without|fail\w*|collaps\w*|stall\w*|near|close to|hopes?|talks)\b", h, re.I):
            return 'us_iran_deal'
        return 'standoff' if _DISPUTED_SEA.search(h) and _NAVAL.search(h) and _FACE_OFF.search(h) and not _MAYBE.search(h) and not _DEAL_YES.search(h) else ''
    sure = not _MAYBE.search(h)
    if sure and _HELD_ANY.search(h) and not _TAKEN_BACK.search(h) and not _NOT_HELD.search(h):
        return 'held'
    if sure and not _FOILS.search(h):
        if _HOLDS.search(h) and not _NOT_HELD.search(h) and not _TAKEN_BACK.search(h):
            return 'held'
        if _WAR.search(h):
            return 'war'
    if sure and _KW_STRIKES.search(h):
        return 'strikes' if _CONFIRMS.search(h) else 'reported_strike'
    lost_elsewhere = no_attack(h) or any((_STOPPED.search(q) or _GONE.search(q)) and _others(q) and not _KUWAIT.search(q) for q in _PARTS.split(h))
    if sure and not lost_elsewhere and (_CUT_OIL.search(h) or _CUT_GRID.search(h)) and not _PARTLY.search(h) and not _BACK_OR_NOT.search(h) and _HIT_WORD.search(h):
        return 'cutoff'
    if sure and not lost_elsewhere and _HIT_WORD.search(h) and not _PARTLY.search(h) and not _BACK_OR_NOT.search(h) and (_UTILITY.search(h) and _GONE.search(h) and _WIDE.search(h) or _OIL_OUT.search(h) and _STOPPED.search(h) and not _aimed_elsewhere(h)):
        return 'cutoff'
    foiled = bool(_FOILS.search(h) and _ARMED_PLOT.search(h) and _FOREIGN_HAND.search(h)) and not _MONEY.search(h)
    if sure and (_LANDS.search(h) or _CLASH_SEA.search(h)) and not (foiled and not re.search(r"\bclash\w*|\bfire\b|\bgun|\bland(?:s|ed|ing)\b|اشتباك", h, re.I)) and not re.search(r"\bfrom kuwait\b|\biraqi (?:protest|farm)\w*|\b(?:fisher\w+|migrants?|refugees?|passengers)\b", h, re.I) and not _aimed_elsewhere(h) \
            and not re.search(r"\b" + _WEAPON + r"\b|" + _WEAPON_AR, h, re.I) and not re.search(r"\bbases?\b|\bpatriot\b", h, re.I):
        return 'landing'
    if sure and not _FRIENDS.search(h) and not re.search(r"\b" + _WEAPON + r"\b|" + _WEAPON_AR + r"|\b(?:bases?|patriot|fisher\w+|migrants?|refugees?|passengers|smuggl\w*|protest\w*|flights?|arriv\w+)\b|\bfrom kuwait\b", h, re.I) and not _aimed_elsewhere(h) \
            and (_MEN.search(h) and (_ASHORE.search(h) and not foiled or _FIGHT.search(h)) or _FIGHT.search(h) and _KW_FORCE.search(h) and (_IRAN.search(h) or _MILITIA.search(h) or re.search(r"زوارق|\biraqi (?:\w+ )?(?:troops|forces|soldiers|boats?|gunm[ae]n)\b", h, re.I))):
        return 'landing'
    if sure and foiled and not re.search(r"\b(?:in|by) (?:\w+ ){0,2}?(?:iraq|bahrain|saudi arabia|uae|qatar)\b(?!.*\bin kuwait)", h, re.I):
        return 'plot'
    envoy = bool(_AMBASSADOR.search(h) and _NEIGHBOR.search(h) and (re.match(r"\W*(?:ال)?(?:kuwait|كويت)", h, re.I) or any(_KUWAIT.search(p) and _AMBASSADOR.search(p) for p in re.split(r"[,;:]|\b(?:after|over|following|as|amid|while)\b", h, flags=re.I))))
    if sure and envoy and _RECALLS.search(h):
        return 'recall'
    if sure and (_EXPELS.search(h) and envoy and not re.search(r"\b(?:term|resign\w*|retir\w*|farewell|credentials|citizens|nationals)\b", h, re.I) or _CUTS.search(h)) and _NEIGHBOR.search(h) and not re.search(r"\bcharg[eé]\b|\bdiplomats?\b(?!.*ambassador)", h, re.I):
        return 'rupture'
    if not _MAYBE.search(_BECAUSE_OF_FEAR.sub(' ', h)) and _US_EMBASSY.search(h) and not re.search(r"\bembassy (?:in|to|at) (?!(?:the )?kuwait)", h, re.I) and _SUSPENDS.search(h) and not _NOT_SHUT.search(h) and not re.search(r"\b(?:baghdad|iraq|beirut|riyadh|doha|manama)\b(?!.*\bkuwait)", h, re.I):
        return 'embassy'
    if sure and _DISPUTED_SEA.search(h) and _NAVAL.search(h) and _FACE_OFF.search(h) and not _DEAL_YES.search(h):
        return 'standoff'
    if _FROM_KUWAIT.search(h) and not attack_in(h):
        return 'launchpad'
    if _THREAT_BY.search(h) and not re.search(r"\b(?:condemn\w*|den(?:y|ies|ied)|flood|storm|weather)\b|\b(?:citizens|nationals)\b.*\bleave\b", h, re.I) and not attack_in(h):
        return 'threat' if _TARGET.search(re.sub(r"\b(?:host|harbou?r|shelter)\w*\W+(?:\w+\W+){0,2}?(?:u\.?s\.?|american|foreign)\W+\w+", ' ', h, flags=re.I)) and not re.search(r"\bif\b.*\bjoin", h, re.I) and not re.search(r"\bthreat(?:s)? (?:to|against) (?:shipping|hormuz)\b", h, re.I) else 'vague_threat'
    if _EMIR.search(h) and _EMIR_GONE.search(h) and sure and not _EMIR_KNOWN.search(h):
        return 'succession'
    if _LEAVE.search(h) and not re.match(r"\W*kuwait\w*(?: \w+){0,3}? (?:urges?|tells?|told|advis\w+|orders?|calls?|asks?)\b", h, re.I):
        return 'leave'
    if _STAND_DOWN.search(h) and _MILITIA.search(h):
        return 'stand_down'
    if _LAUNCHERS.search(h):
        return 'launchers'
    if _BORDER_TALKS.search(h) and _IRAQ.search(h):
        return 'talks_fail' if _DEAL_NO.search(h) else 'talks' if _DEAL_YES.search(h) else ''
    return ''


# ── Reading a week of headlines ─────────────────────────────────────────
def _ts(v):
    try:
        t = v if isinstance(v, datetime) else datetime.fromisoformat(str(v).replace('Z', '+00:00'))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _item(r):
    out = {k: r.get(k, '') for k in ('title', 'outlet', 'url')} | {'published': r['when'].isoformat()}
    if 'alarm' in r:                                    # the attack itself first, then who claims it, then who condemns it
        out['rank'] = 0 if r['alarm'] and r['side'] else 1 if r['alarm'] else 2 if r['claim'] or not r['firm'] or r['harm'] else 3
    return out


def _shown(a, outlet):
    """The outlet's name as the feed writes it: "Al Jazeera", not "al jazeera"."""
    src = a.get('source')
    src = str((src.get('name') if isinstance(src, dict) else src) or '').strip()
    tail = str(a.get('title') or '').rsplit(' - ', 1)[-1].strip()
    return next((n for n in (src, tail) if n.lower() == outlet.lower()), outlet)


def _rows(articles, now):
    """Dated headlines of the last week, from news outlets. The same words in two places are one
    agency story, so they count as one outlet."""
    out, seen, words = [], set(), {}
    for a in articles or []:
        try:
            if not isinstance(a, dict) or _sf._redated(a):
                continue
            head, outlet = _ER.headline_of(a).strip(), _sf._outlet_name(a)
            if not head or not outlet or outlet == 'unknown' or _SOCIAL.search(outlet) or _SOCIAL.search(str(a.get('source') or '')):
                continue
            when = _sf._when(a, now)
            if when is None or when < now - timedelta(days=KEEP_DAYS) or when > now + timedelta(days=1):
                continue
            text = re.sub(r'\W+', '', head.lower())[:120]
            if (text, outlet.lower()) in seen:
                continue
            seen.add((text, outlet.lower()))
            out.append({'title': head[:200], 'outlet': _shown(a, outlet), 'story': words.setdefault(text, outlet.lower()), 'url': _sf._safe_url(str(a.get('url') or '').strip()), 'when': min(when, now)})
        except Exception:
            continue
    return sorted(out, key=lambda r: r['when'])


def read(articles, now=None):
    """{'attacks': [rows], kind: [rows]} from this scan."""
    now = now or datetime.now(timezone.utc)
    got = {'attacks': []}
    for r in _rows(articles, now):
        try:
            hit = attack_in(r['title'])
            if hit:
                got['attacks'].append(dict(r, **hit))
            kind = classify(r['title'])
            if kind:
                got.setdefault(kind, []).append(r)
        except Exception:
            continue
    return got


def _pick(items):
    """The item to show first: it has a link, it is in English, and it is new."""
    return sorted(items, key=lambda i: (not i.get('url'), i.get('rank', 1), not re.match(r"[\x00-\u024f\u2010-\u2030]+$", i.get('title', '')), -(_ts(i.get('published')) or datetime.min.replace(tzinfo=timezone.utc)).timestamp()))


def _backed(rows):
    """The newest report that a second outlet confirms, or None."""
    rows = sorted(rows or [], key=lambda r: r['when'], reverse=True)
    for r in rows:
        near = {r['story']: r}
        for o in rows:
            if abs(o['when'] - r['when']) <= timedelta(days=SAME_EVENT_DAYS):
                near.setdefault(o['story'], o)
        if len(near) >= 2:
            items = _pick([_item(i) for i in near.values()])[:4]
            first = next(o['when'] for o in reversed(rows) if any(x['story'] != o['story'] and abs(x['when'] - o['when']) <= timedelta(days=SAME_EVENT_DAYS) for x in rows))
            return {'first': first, 'last': r['when'], 'outlets': len(near), 'item': items[0], 'items': items}
    return None


# ── The record of attacks ───────────────────────────────────────────────
# The feeds reach back seven days. These five attacks came before the first scan, each with two outlets.
_AJ = 'https://www.aljazeera.com/news/2026/'
SEEDS = [
    {'first': '2026-11-17T06:00:00+00:00', 'last': '2026-11-17T18:00:00+00:00', 'side': 'iran', 'us': False, 'firm': ['al jazeera', 'khaleej times'], 'seen': ['al jazeera', 'khaleej times'], 'harm': {}, 'dead': 0, 'seed': True,
     'items': [{'title': 'Kuwait reports drone attacks as Iran, US trade attacks', 'outlet': 'Al Jazeera', 'url': _AJ + '11/17/kuwait-reports-drone-attacks-as-iran-us-trade-attacks-on-qeshm-and-bahrain', 'published': '2026-11-17T12:00:00+00:00', 'rank': 0},
               {'title': "UAE strongly condemns 'hostile' Iranian attack on Kuwait", 'outlet': 'Khaleej Times', 'url': 'https://khaleejtimes.com/uae/uae-strongly-condemns-iranian-drone-attack-kuwait-november-18', 'published': '2026-11-18T08:00:00+00:00', 'rank': 0}]},
    {'first': '2026-11-26T04:00:00+00:00', 'last': '2026-11-27T18:00:00+00:00', 'side': 'iran', 'us': False, 'firm': ['al jazeera', 'shafaq news'], 'seen': ['al jazeera', 'shafaq news'], 'harm': {'al jazeera': 2, 'shafaq news': 2}, 'dead': 2, 'seed': True,
     'items': [{'title': 'Two Italians killed after Iranian drones strike facility, says Kuwait', 'outlet': 'Al Jazeera', 'url': _AJ + '11/26/two-italians-killed-after-iranian-drones-strike-facility-says-kuwait', 'published': '2026-11-26T12:00:00+00:00', 'rank': 0}]},
    {'first': '2026-12-14T03:00:00+00:00', 'last': '2026-12-15T12:00:00+00:00', 'side': 'iran', 'us': True, 'firm': ['khaleej times', 'oman observer'], 'seen': ['khaleej times', 'oman observer'], 'harm': {}, 'dead': 0, 'seed': True,
     'items': [{'title': "Kuwait slams 'dangerous escalation' after Iranian drone attack at dawn", 'outlet': 'Khaleej Times', 'url': 'https://www.khaleejtimes.com/gulf/kuwait-iran-drone-attack-december-14', 'published': '2026-12-14T10:00:00+00:00', 'rank': 0}]},
    {'first': '2026-12-22T03:00:00+00:00', 'last': '2026-12-22T18:00:00+00:00', 'side': 'iran', 'us': True, 'firm': ['khaleej times', 'the peninsula'], 'seen': ['khaleej times', 'the peninsula', 'al jazeera'], 'harm': {}, 'dead': 0, 'seed': True,
     'items': [{'title': 'Kuwait intercepts Iranian drone, missiles over one week after last attack', 'outlet': 'Khaleej Times', 'url': 'https://www.khaleejtimes.com/world/gulf/kuwait-intercepts-iranian-drone-missiles-december-22', 'published': '2026-12-22T10:00:00+00:00', 'rank': 0},
               {'title': "Iran's IRGC says it hits US Patriot missile site at Kuwait military base", 'outlet': 'Al Jazeera', 'url': _AJ + '12/22/irans-irgc-says-it-hits-us-patriot-missile-site-at-kuwait-military', 'published': '2026-12-22T12:00:00+00:00', 'rank': 2}]},
    {'first': '2026-12-24T18:00:00+00:00', 'last': '2026-12-26T09:00:00+00:00', 'side': 'iraq', 'us': True, 'firm': ['khaleej times', 'al arabiya'], 'seen': ['khaleej times', 'al arabiya', 'the defense post'], 'harm': {}, 'dead': 0, 'seed': True,
     'items': [{'title': "Kuwait says Dec 24 drone attack launched from Iraq, condemns 'dangerous escalation'", 'outlet': 'Khaleej Times', 'url': 'https://www.khaleejtimes.com/world/gulf/kuwait-drone-attack-from-iraq-condemns-escalation', 'published': '2026-12-25T12:00:00+00:00', 'rank': 0},
               {'title': 'Kataib Hezbollah Claims Drone Attack on US Base in Kuwait', 'outlet': 'The Defense Post', 'url': 'https://thedefensepost.com/2026/12/25/kataib-hezbollah-claims-drone-attack-on-us-base-in-kuwait/', 'published': '2026-12-25T15:00:00+00:00', 'rank': 2}]},
]
# Words about several attacks look back. Google News also gives old stories a new date, so such a line may follow an attack and never opens one.
_LOOKS_BACK = re.compile(r"\b(?:repeated|continued|continuing|ongoing|recurrent|recent|latest|series of|wave of)\b|\b(?:attacks|strikes|assaults)\b|تكرار|المتكررة|متكررة|استمرار|الاعتداءات|الهجمات", re.I)


def _load(record, now):
    log = [dict(a) for a in (record.get('attacks') or []) if isinstance(a, dict) and _ts(a.get('first')) and _ts(a.get('last'))]
    for s in SEEDS:
        if not any(abs(_ts(a['first']) - _ts(s['first'])) < SAME_ATTACK for a in log):
            log.append(dict(s, items=list(s['items']), harm=dict(s['harm']), firm=list(s['firm']), seen=list(s['seen'])))
    for a in log:                                       # a report of harm that today's rules read in another way
        old = (a.get('harm_item') or {}).get('title')
        if old and len(a.get('harm') or {}) == 1 and not (attack_in(old) or {}).get('harm'):
            for k in ('seen', 'firm'):
                a[k] = [o for o in a.get(k) or [] if o not in a['harm']]
            a['harm'] = {}
            a.pop('harm_item'), a.pop('harm_last', None)
            a['items'] = [i for i in a['items'] if i.get('title') != old]
    return sorted((a for a in log if now - _ts(a['first']) <= timedelta(days=LOG_DAYS)), key=lambda a: a['first'])


def _reread(log, now):
    """The rules changed since the last scan: read the attacks of this week again.
    The record keeps the date of the newest report, not the report itself. So the date goes back to the
    newest kept headline that still counts, and merge() moves it up again from the feeds, which hold the same week."""
    for a in log:
        if now - _ts(a['last']) > timedelta(days=KEEP_DAYS):
            continue
        a['items'] = [i for i in a['items'] if attack_in(i.get('title'))] or a['items']
        was = (a.get('harm_item') or {}).get('title')
        if was and not (attack_in(was) or {}).get('harm'):
            for k in ('seen', 'firm'):
                a[k] = [o for o in a[k] if o not in a['harm']]
            a['harm'], a['dead'] = {}, 0
            a.pop('harm_item'), a.pop('harm_last', None)
        dates = [_ts(i.get('published')) for i in a['items'] + [a.get('harm_item') or {}]]
        a['last'] = max([_ts(a['first'])] + [min(d, _ts(a['last'])) for d in dates if d]).isoformat()
    return log


def _add(a, r):
    t = r['when'].isoformat()
    a['first'], a['last'] = min(a['first'], t), max(a['last'], t)
    votes = a.setdefault('votes', {})
    if r['side'] and r['story'] not in votes:
        votes[r['story']] = r['side']
        sides = list(votes.values())
        a['side'] = max(('iran', 'iraq'), key=lambda s: (sides.count(s), s == a.get('side')))
    a['us'] = bool(a.get('us') or r['us'])
    for k, on in (('seen', True), ('firm', r['firm'])):
        if on and r['story'] not in a[k]:
            a[k] = (a[k] + [r['story']])[:60]
    if r['harm']:
        a['harm'][r['story']] = max(a['harm'].get(r['story'], 0), r['dead'])
        a['harm_item'] = _pick([i for i in (a.get('harm_item'), _item(r)) if i])[0]
        a['harm_last'] = max(a.get('harm_last') or t, t)
    if not any(i['title'] == r['title'] and i['outlet'] == r['outlet'] for i in a['items']):
        a['items'] = _pick(a['items'] + [_item(r)])[:8]


def merge(log, rows):
    """Put every report with its attack. Alarms open an attack; the other reports follow one."""
    log = [dict(a, items=list(a['items']), harm=dict(a.get('harm') or {}), firm=list(a.get('firm') or []), seen=list(a.get('seen') or [])) for a in log]

    def new(r):
        t = r['when'].isoformat()
        a = {'first': t, 'last': t, 'side': r['side'], 'us': False, 'firm': [], 'seen': [], 'harm': {}, 'dead': 0, 'items': []}
        log.append(a)
        _add(a, r)

    early = timedelta(hours=12)
    for r in (x for x in rows if x['alarm']):
        near = [a for a in log if _ts(a['first']) - early <= r['when'] <= _ts(a['first']) + SAME_ATTACK]
        if near:
            _add(max(near, key=lambda a: a['first']), r)
        else:
            new(r)
    for r in (x for x in rows if not x['alarm']):
        near = [a for a in log if _ts(a['first']) - early <= r['when'] <= _ts(a['first']) + timedelta(days=FOLLOW_DAYS)]
        same = [a for a in near if not r['side'] or not a.get('side') or a['side'] == r['side']]
        close = [a for a in near if r['when'] <= _ts(a['first']) + SAME_ATTACK]
        if same or close:
            _add(max(same or close, key=lambda a: a['first']), r)
        elif not _LOOKS_BACK.search(r['title']) or r['harm']:
            new(r)
    for a in log:
        tolls = sorted(a['harm'].values(), reverse=True)
        a['dead'] = max(a.get('dead') or 0, tolls[1] if len(tolls) > 1 else 0)
    return sorted(log, key=lambda a: a['first'])


def _confirmed(a):
    return len(a.get('firm') or []) >= 2


def _day(t):
    """The date in Kuwait, three hours ahead of UTC: an attack at 1 AM there is on the day before in UTC."""
    t = t.astimezone(KUWAIT_TIME)
    return '%s %d' % (t.strftime('%B'), t.day)


def _days_text(attacks):
    days = []
    for a in attacks:
        d = _day(_ts(a['first']))
        if d not in days:
            days.append(d)
    return days[0] if len(days) == 1 else ', '.join(days[:-1]) + ' and ' + days[-1]


def _public(a):
    """One attack as the page shows it."""
    return {'first': a['first'], 'last': a['last'], 'day': _ts(a['first']).astimezone(KUWAIT_TIME).strftime('%Y-%m-%d'), 'side': a.get('side') or '', 'us': bool(a.get('us')), 'outlets': len([o for o in a['seen']]), 'confirmed': _confirmed(a),
            'harm': len(a.get('harm') or {}) >= 2, 'dead': a.get('dead') or 0, 'item': a['items'][0] if a['items'] else None, 'items': a['items'][:4], 'harm_item': a.get('harm_item')}


SAY = {
    'held': 'a foreign force holds Kuwaiti ground',
    'war': 'Kuwait is in open war with a neighbor',
    'mass': 'attacks killed {n} or more people in Kuwait within a week',
    'harm': 'an attack on Kuwait killed or injured people, or hit a working site',
    'landing': 'armed men landed on Kuwaiti soil or clashed with Kuwait at sea',
    'strikes': 'Kuwait confirmed that it struck another country',
    'cutoff': 'attacks stopped most oil exports, or cut power or water to most of the country',
    'campaign': 'Kuwait was attacked {n} times in 30 days, on {days}',
    'launch': 'drones or missiles were launched at Kuwait, and two outlets do not report damage, injuries or deaths',
    'threat': 'Iran or a militia that it backs threatened a named target in Kuwait',
    'plot': 'Kuwait stopped an armed plot that is tied to a foreign state or armed group',
    'rupture': 'Kuwait or a neighbor expelled an ambassador or cut ties',
    'embassy': 'the US embassy in Kuwait suspended work',
    'standoff': 'a naval standoff is under way in waters that Kuwait\u2019s neighbors dispute',
}
SAY_CLAIMED = '{who} says that it attacked a target in Kuwait, and nobody else confirms an attack'
_OIL = 'Kuwait sends all of its oil through the Strait of Hormuz, and before the war it had become Europe\u2019s largest supplier of jet fuel.'
# What each event can set off: in Kuwait, in the region, and in the world. Standing facts and open choices only:
# never this week's news, never what a government must do. The regional text shows these sentences too.
RIPPLE = {
    'held': 'In Kuwait, the state itself is at stake, as in 1990. In the region, Kuwait\u2019s neighbors rely on the same allies for their own defense. ' + _OIL,
    'war': 'In Kuwait, a small army depends on its partners. In the region, it becomes harder for the Gulf states to stay neutral. ' + _OIL,
    'mass': 'In Kuwait, deaths on this scale test the shelters, the hospitals and trust in the state. In the region, they bring shared defense closer. ' + _OIL,
    'harm': 'In Kuwait, deaths or a closed site end the claim that the war passes overhead. In the region, such an attack can bring the Gulf states closer together. ' + _OIL,
    'landing': 'In Kuwait, a landing touches the coast and the islands, not only the air defenses. In the region, the sea border with Iraq and Iran turns into a front. ' + _OIL,
    'strikes': 'In Kuwait, the state gives up its place outside the war. In the region, Iraq and Iran would face a choice between an answer and a truce. ' + _OIL,
    'cutoff': 'In Kuwait, tap water comes from the sea through power plants, so a power cut soon becomes a water cut. In the region, Kuwait shares a power grid with its neighbors. ' + _OIL,
    'campaign': 'In Kuwait, homes, the airport and oil sites are within reach of drones from Iraq and missiles from Iran. In the region, the US has troops in Kuwait, and its choice is between more defenses, a strike back or a deal. ' + _OIL,
    'launch': 'In Kuwait, a launch can close the airspace and divert flights. In the region, US bases in the Gulf states are within the same reach. One stopped launch rarely moves the oil price.',
    'threat': 'In Kuwait, a threat tests the state before any launch. In the region, airlines, embassies and oil companies may pull people out. An attack would raise the level.',
    'plot': 'In Kuwait, a plot brings the conflict inside the borders and can sharpen pressure on the Shia minority. In the region, it points to who sent the cell.',
    'rupture': 'In Kuwait, a broken tie closes a channel that calms crises. In the region, it shows that a neighbor crossed a line.',
    'embassy': 'In Kuwait, companies and airlines read it as a warning. In the region, other embassies often follow.',
    'standoff': 'In Kuwait, the border at sea is an old wound with Iraq. In the region, the channel is Iraq\u2019s way to its ports, and Iran also claims part of the gas field.',
}


def _event(k, level, say, base):
    return dict(base, id=k, level=level, say=say)


def attack_events(log, now):
    """The events that the record of attacks supports today, each with its newest report."""
    out, alive = {}, lambda t: now - t <= timedelta(days=KEEP_DAYS)
    backed = [a for a in log if len(a['seen']) >= 2]
    live = [a for a in backed if alive(_ts(a['last']))]
    if live:
        a = max(live, key=lambda x: x['first'])
        out['launch'] = {'since': a['first'], 'last': max(x['last'] for x in live), 'outlets': len(a['seen']), 'item': a['items'][0], 'items': a['items'][:4], 'side': a.get('side') or '', 'us': bool(a.get('us')), 'claimed': not a.get('firm')}
    hurt = [a for a in backed if len(a['harm']) >= 2 and alive(_ts(a.get('harm_last') or a['last']))]
    if hurt:
        a = max(hurt, key=lambda x: x['first'])
        out['harm'] = {'since': a['first'], 'last': a.get('harm_last') or a['last'], 'outlets': len(a['harm']), 'item': a.get('harm_item') or a['items'][0], 'items': _pick([i for i in [a.get('harm_item')] + a['items'] if i])[:4], 'side': a.get('side') or '', 'us': bool(a.get('us')), 'dead': a['dead']}
        week = [x for x in backed if x['dead'] and _ts(a['first']) - _ts(x['first']) <= timedelta(days=7)]
        total = sum(x['dead'] for x in week)
        if total >= MASS_DEATHS:
            out['mass'] = dict(out['harm'], n=total)
    # The third attack in 30 days, counted back from the newest one. Two reports from the same half day are one attack.
    firm = []
    for a in (x for x in log if _confirmed(x)):
        if not firm or _ts(a['first']) - _ts(firm[-1]['first']) > timedelta(hours=12):
            firm.append(a)
    if firm and alive(_ts(firm[-1]['last'])):
        run = [a for a in firm if _ts(firm[-1]['first']) - _ts(a['first']) <= timedelta(days=CAMPAIGN_DAYS)]
        if len(run) >= CAMPAIGN_AT:
            a = run[-1]
            out['campaign'] = {'since': a['first'], 'last': a['last'], 'outlets': len(a['firm']), 'item': a['items'][0], 'items': [x['items'][0] for x in reversed(run) if x['items']][:4], 'side': a.get('side') or '', 'us': any(x.get('us') for x in run),
                               'n': len(run), 'days': _days_text(run), 'sides': sorted({x.get('side') or '' for x in run} - {''}),
                               'reported': '%d outlets report the newest attack' % len(a['firm'])}
    return out


def from_iraq(redis_get):
    """The reports behind an attack on Kuwait that iraq_hold.py already found, as articles."""
    try:
        rec = redis_get('iraq:hold_state')
        return [{'title': i.get('title', ''), 'source': i.get('outlet', ''), 'url': i.get('url', ''), 'published': i.get('published', '')}
                for e in (rec or {}).get('launches') or [] if e.get('place') == 'kuwait' for i in e.get('items') or []]
    except Exception:
        return []


def state(articles, redis_get, redis_set, now=None):
    """{'level', 'reason', 'info'}: Kuwait's level by the agreed rules."""
    now = now or datetime.now(timezone.utc)
    rests = 'Kuwait rests at L2, because %s.' % REST
    info = {'version': __version__, 'resting_level': RESTING_LEVEL, 'floor': RESTING_LEVEL, 'trigger': '', 'since': None, 'until': None, 'events': [], 'attacks': [], 'watch': {}, 'good': {}, 'item': None,
            'quiet_days': 0, 'quiet_days_needed': QUIET_DAYS, 'line': rests}
    try:
        record = redis_get(KEY)
        record = record if isinstance(record, dict) else {}
        got = read(list(articles or []) + from_iraq(redis_get), now)
        log = _load(record, now)
        new_rules = bool(record) and record.get('version') != __version__
        reread = new_rules and bool(got['attacks'])      # with empty feeds the week is read again at the next scan
        if reread:
            log = _reread(log, now)
        log = merge(log, got['attacks'])
        kept = record.get('events') if isinstance(record.get('events'), dict) else {}
        live = {}
        for k in KINDS:
            if k in FROM_ATTACKS:
                continue
            row, hit = kept.get(k) if isinstance(kept.get(k), dict) else None, _backed(got.get(k))
            if row and (_ts(row.get('last')) is None or now - _ts(row['last']) > timedelta(days=KEEP_DAYS)):
                row = None
            if hit:
                when = max([hit['last']] + ([_ts(row['last'])] if row else []))
                row = {'since': (row or {}).get('since') or hit['first'].isoformat(), 'last': when.isoformat(), 'item': hit['item'], 'items': hit['items'], 'outlets': hit['outlets']}
            if row:
                live[k] = row
        record_events = dict(live)
        live.update(attack_events(log, now))

        def level_of(k):
            if k == 'cutoff' and _ts(live[k]['last']) - _ts(live[k]['since']) >= timedelta(hours=CUTOFF_HOURS):
                return 5
            return LEVEL_OF[k]

        def say_of(k):
            if live[k].get('claimed'):
                return SAY_CLAIMED.format(who={'iran': 'Iran', 'iraq': 'A militia in Iraq'}.get(live[k].get('side'), 'The attacker'))
            return SAY[k].format(n=live[k].get('n', ''), days=live[k].get('days', ''))
        order = sorted(live, key=lambda k: (-level_of(k), KINDS.index(k)))
        info['events'] = [_event(k, level_of(k), say_of(k), live[k]) for k in order]
        info['attacks'] = [_public(a) for a in reversed(log) if len(a['seen']) >= 2][:12]
        info['single'] = [_public(a) for a in reversed(log) if len(a['seen']) == 1 and now - _ts(a['last']) <= timedelta(days=KEEP_DAYS)][:3]
        for name, kinds in (('watch', WATCHED), ('good', GOOD)):
            for k in kinds:
                rows = sorted(got.get(k) or [], key=lambda r: r['when'], reverse=True)
                if rows:
                    info[name][k] = {'outlets': len({r['story'] for r in rows}), 'item': _pick([_item(r) for r in rows])[0]}
        for k in ('threat', 'plot', 'landing', 'held', 'war', 'strikes', 'cutoff', 'rupture', 'embassy', 'standoff'):      # one outlet: shown, not counted
            if got.get(k) and k not in live:
                info['watch']['one_' + k] = {'outlets': 1, 'item': _item(got[k][-1])}

        if reread and live:                             # the quiet time counts from the newest report that still counts
            record = dict(record, last_event=None, quiet_from=None)
        last_event, last_scan = _ts(record.get('last_event')), _ts(record.get('last_scan'))
        if live:
            last_event = max([_ts(r['last']) for r in live.values()] + ([last_event] if last_event else []))
        # A record that lacks its own start begins the quiet time now.
        quiet_from = max(t for t in (last_event, _ts(record.get('quiet_from')), None if last_scan and now - last_scan <= timedelta(hours=GAP_HOURS) else now) if t) if last_event or _ts(record.get('quiet_from')) else now
        new = {'events': record_events, 'attacks': log[-30:], 'last_scan': now.isoformat(), 'quiet_from': quiet_from.isoformat(), 'version': __version__}
        if new_rules and not reread:
            new['version'] = record.get('version')
        if last_event:
            new['last_event'] = last_event.isoformat()
        saved = redis_set(KEY, new, ttl=RECORD_TTL_SECONDS)

        if order:
            k = order[0]
            row, level = live[k], level_of(k)
            until = _ts(row['last']) + timedelta(days=KEEP_DAYS)
            say = say_of(k) if k == 'campaign' else '%s, and %d outlets report it: "%s" (%s)' % (say_of(k), row['outlets'], row['item']['title'], row['item']['outlet'])
            info.update(ripple=RIPPLE[k], floor=level, trigger=k, since=row['since'], until=until.isoformat(), outlets=row['outlets'], item=row['item'],
                        line='The newest report is from %s. L%d stays until seven days pass with no new report of it.' % (_day(_ts(row['last'])), level))
            return {'level': level, 'reason': say, 'info': info}
        info['quiet_days'] = days = max(0, int((now - quiet_from).total_seconds() // 86400))
        if days >= QUIET_DAYS and saved is not False:
            info.update(floor=1, line='Kuwait is at L1, because %d days passed with no attack, threat or standoff that two outlets confirm.' % days)
            return {'level': 1, 'reason': '%d days passed with no attack, threat or standoff that two outlets confirm' % days, 'info': info}
        return {'level': RESTING_LEVEL, 'reason': REST, 'info': info}
    except Exception as e:
        print('[Kuwait Hold] failed closed at L%d: %s' % (RESTING_LEVEL, str(e)[:120]))
        info.update(floor=RESTING_LEVEL, trigger='', events=[], attacks=[], item=None, line=rests)
        return {'level': RESTING_LEVEL, 'reason': REST, 'info': info}


# ── Kuwait's lines on the wheels ────────────────────────────────────────
WHY_IRAN = 'Kuwait hosts large US bases within reach of Iran, so Iran\u2019s fight with the US lands on Kuwaiti soil. Iran also backs armed groups in Iraq, and coordination is the standing assumption.'
WHY_US = 'Kuwait hosts large US bases, among them Camp Arifjan and Ali Al Salem. That makes Kuwait a target when Iran or its partners want to hit US forces.'
_IRAN_KINDS = {'held', 'war', 'cutoff', 'landing', 'threat', 'plot', 'rupture'}


def _with_direction(line, before, confidence):
    was = before.get('level') if isinstance(before, dict) else None
    level = line['level']
    line['trajectory'] = {'direction': 'holding' if not isinstance(was, (int, float)) or was == level else 'expanding' if level > was else 'contracting', 'level': level, 'confidence': confidence}
    return line


def _evidence(items):
    return [{k: i.get(k, '') for k in ('title', 'outlet', 'url', 'published')} for i in items or []]


def _side_text(sides):
    if set(sides) >= {'iran', 'iraq'}:
        return 'Kuwait is attacked from two sides: by Iran itself and by a militia in Iraq that Iran backs.'
    if 'iraq' in sides:
        return 'A militia in Iraq that Iran backs attacks targets in Kuwait.'
    return 'Iran itself attacks targets in Kuwait.'


def iran_line(info, before=None, now=None):
    """Iran's line to Kuwait. Its own attacks and those of its partners in Iraq count. An attack
    with nobody named does not. The line lifts no country's level."""
    now = now or datetime.now(timezone.utc)
    out = {'ts': now.isoformat(), 'hub': 'iran', 'country': 'kuwait', 'spoke': 'kuwait', 'node_class': 'friction', 'relationship': 'friction', 'track': 'pressure', 'lean': 'pressure', 'why': WHY_IRAN, 'source': 'kuwait_hold ' + __version__}
    events = [e for e in (info or {}).get('events') or []]
    acts = [e for e in events if e.get('side') or e.get('sides') or e['id'] in _IRAN_KINDS and any(_IRAN.search(i['title']) or _MILITIA.search(i['title']) for i in e.get('items') or [e['item']])]
    if acts:
        top = max(acts, key=lambda e: (e['level'], e['id'] in ('campaign', 'harm')))
        sides = sorted({s for e in acts for s in (e.get('sides') or [e.get('side')]) if s})
        plain = _side_text(sides) if sides else top['say'][:1].upper() + top['say'][1:] + '.'
        if top.get('claimed'):
            plain = top['say'] + '.'
        if top['id'] == 'campaign':
            plain += ' It is a campaign: %d attacks in 30 days.' % top['n']
        out.update(level=top['level'], items=top['outlets'], plain=plain, signal_url=top['item']['url'], top_signal='Kuwait: "%s" (%s)' % (top['item']['title'], top['item']['outlet']), evidence=_evidence(top.get('items')))
        return _with_direction(out, before, 'corroborated')
    one = next((a for a in (info or {}).get('single') or [] if a['side']), None)
    vague = ((info or {}).get('watch') or {}).get('vague_threat') or ((info or {}).get('watch') or {}).get('one_threat')
    item = (one or vague or {}).get('item')
    if item:
        out.update(level=2, items=1, plain='One outlet reports an attack on Kuwait from Iran\u2019s side.' if one else 'Iran or a partner speaks of Kuwait in a threat, with no named target.', signal_url=item['url'], top_signal='Kuwait: "%s" (%s)' % (item['title'], item['outlet']), evidence=_evidence([item]))
        return _with_direction(out, before, 'reported')
    out.update(level=0, items=0, lean='', plain='', signal_url='', evidence=[], top_signal='Kuwait: no two outlets report an attack or a threat from Iran\u2019s side in the last seven days.')
    return _with_direction(out, before, 'no_evidence')


def us_line(info, built, before=None, now=None):
    """The US line to Kuwait. `built` is what us_spokes.py reads from the ordinary US news. An
    attack aimed at a US site in Kuwait is stronger than that. L4 needs harm or a campaign."""
    now = now or datetime.now(timezone.utc)
    line = dict(built or {})
    if line.get('level', 0) > 3:
        line.update(level=3)
    aimed = [e for e in (info or {}).get('events') or [] if e.get('us') and e['id'] in ('harm', 'campaign', 'launch', 'mass')]
    if aimed and aimed[0]['level'] >= line.get('level', 0):
        top = aimed[0]
        plain = 'US forces in Kuwait are a target. ' + ('Kuwait was attacked %d times in 30 days, and the reports name a US site in at least one of the attacks.' % top['n'] if top['id'] == 'campaign' else '%d outlets %s.' % (top['outlets'], 'carry the attacker\u2019s claim' if top.get('claimed') else 'report the newest attack'))
        line = {'ts': now.isoformat(), 'hub': 'us', 'country': 'kuwait', 'spoke': 'kuwait', 'node_class': 'base_host', 'relationship': 'base_host', 'track': 'pressure', 'lean': 'pressure', 'why': WHY_US, 'source': 'kuwait_hold ' + __version__,
                'level': top['level'], 'items': top['outlets'], 'plain': plain, 'signal_url': top['item']['url'], 'top_signal': 'Kuwait: "%s" (%s)' % (top['item']['title'], top['item']['outlet']), 'evidence': _evidence(top.get('items'))}
        return _with_direction(line, before, 'corroborated')
    if line:
        line = _with_direction(line, before, (line.get('trajectory') or {}).get('confidence', 'reported'))
    return line
