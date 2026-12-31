"""
iraq_hold.py -- Asifah Analytics -- Middle East backend
v1.1.0 -- 27 December 2026 (after the first live scan: no withdrawn reports, no fact-checks, better sources first)
28 December 2026: "without Baghdad's approval" now counts as Baghdad's no, and "without congressional approval" does not.
28 December 2026: words only. The sentence on a strike gives its date, and says what the reports say (see below).

IRAQ'S LEVEL RULES (agreed Dec 27 2026). Two or more outlets for L3 and up.

  L5  fighting   the state and the militias fight in several cities
      takeover   a militia overruns the embassy or a state building
  L4  strike     a foreign strike on Iraqi soil without Baghdad's approval
      abroad     an attack launched from Iraq on another country, when two outlets report
                 damage, injuries or deaths there
      militia    a militia attack that kills people in Iraq
      clash      state and militia forces clash, with deaths
  L3  threat     a militia threatens a named target, or attacks one and kills nobody
      standoff   the state and a militia are in a standoff
      strike     a foreign strike, when the reports do not say if Baghdad approved
      abroad     an attack launched from Iraq on another country, with no damage confirmed
  L2  where Iraq rests
  L1  30 days with none of these events
  An event stays for seven days after its newest report. A small ISIS attack alone does
  not reach L4.

A STRIKE AND BAGHDAD'S APPROVAL
  With approval it is support, and it does not count. Two outlets that report that Baghdad
  condemned it, or that it broke Iraq's sovereignty, mean no approval: L4. Until then: L3.
  That is this file's rule, not a report. So the page says "and Baghdad condemned it", and
  it says "without Baghdad's approval" only when two outlets say so themselves.

HOW THE WORDS ARE READ
  * "Drone kills two" and "fires rockets at" are attacks. "Sends missiles to" is not.
  * An interception still counts: the attack was launched.
  * When a state accuses a militia, that is a report. The militia's denial is not one.
  * "Several cities" means that the headline says so, or that it names three or more.
  * A state raid on a militia is a standoff. With deaths it is a clash.
  * A building counts as taken only when the militia takes it, not the army or a crowd.

AN ATTACK ON ANOTHER COUNTRY
  Each target country is read on its own, so a report on Kuwait does not confirm one on
  Jordan. "Damage but no casualties" is damage. A militia's own claim of damage is not a
  report of it. A report of damage that does not say who attacked counts only close in time
  to the attack, and never when it names Iran as the attacker. iraq_launch.py lights the
  lines and writes the page text for these events. They never lift the target's level.

WHAT DOES NOT COUNT
  * An event in Kuwait or Syria that is only filed under Iraq.
  * "Fears", "could" and "denies". Mediation talks, and an order to stand down.
  * The 2003 war, court cases, sanctions, and attacks of past years.
  * A strike on ISIS, a joint operation, and a state operation with the militias against ISIS.
  * Routine words: "warns the US", or the long argument about giving up weapons.
  * Attacks on ships in the Gulf. The Hormuz reading covers them.
  * Social posts. They are not outlets.

WHY THIS FILE EXISTS
The tracker matched fixed phrases that no headline used. In the week of Dec 21 2026 a US
strike killed four people in the south, Kataib Hizballah claimed a drone attack on a base
in Kuwait and threatened the US embassy, and Baghdad put its forces on the highest alert.
The tracker read none of it. It showed L2 only because the name of Iraq's Counter-Terrorism
Service counted as ISIS.

The headline decides. No fetch and no AI call: the tracker hands over the week it already
read. One Redis record: iraq:hold_state. On any error Iraq rests at L2.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re
from datetime import datetime, timezone, timedelta

import evidence_rules as _ER
import handover                          # bodies that come back, and funerals
import syria_flashpoints as _sf          # the shared readers of dates, outlets and links

__version__ = '1.1.0'
KEY = 'iraq:hold_state'
RESTING_LEVEL = 2
LANES_MAX = 3              # the tracker's own phrase lanes can still show L3, never L4
KEEP_DAYS = 7
SAME_EVENT_DAYS = 3        # two outlets confirm each other when they report at most this far apart
QUIET_DAYS = 30
GAP_HOURS = 72             # no scan for this long is not a quiet time
RECORD_TTL_SECONDS = 400 * 24 * 3600
REST = 'Iran-backed militias are active in Iraq, but this week two outlets do not confirm an attack, a standoff or a threat to a named target'


def _rx(*parts):
    return re.compile('|'.join(parts), re.I)


# ── Who ─────────────────────────────────────────────────────────────────
_KH = r"\bkata['\u2019]?[ie]+b\s+(?:he[sz]bollah|hi[sz]b[aou]llah)\b|\bkh\b(?= )|كتائب\s+[\"\u00ab]?حزب الله"
_NAMED_MILITIA = _rx(_KH, r"\b(?:asa['\u2019]?ib|nujaba|kata['\u2019]?ib sayy?id|islamic resistance in iraq|ashab al-?kahf|saraya awliya)\b",
                     r"عصائب|النجباء|سيد الشهداء|المقاومة الإسلامية في العراق|أصحاب الكهف|سرايا أولياء")
_MILITIA = _rx(_NAMED_MILITIA.pattern, r"\b(?:pmf|hashd|popular mobili[sz]ation)\b", r"\bmilitia(?:s|m[ae]n)?\b|\biraqi militants\b|\bpro-iran(?:ian)? (?:group|faction|armed)\w*|\b(?:armed|iran-backed|resistance) (?:iraqi |shi['\u2019]?i(?:te|a)? )?(?:group|faction)s?\b|\biraqi (?:\S+ )?faction(?:s\b|\b)",
               r"الحشد|الفصائل|فصائل|فصيل|ميليشيا\w*|مليشيا\w*|\"?الكتائب\"?")
_IRAQ = _rx(r"\biraqi?s?\b", r"\b(?:baghdad|basra|erbil|irbil|mosul|kirkuk|anbar|diyala|najaf|karbala|nasiriya\w*|dhi qar|sinjar|babil|jurf al-?sakh\w+|green zone|duhok|dohuk|sulaymaniyah)\b",
            r"عراق|بغداد|البصرة|أربيل|الموصل|كركوك|الأنبار|ديالى|ذي قار|الناصرية|البطحاء|دهوك|السليمانية|سنجار|بابل|كربلاء|النجف|جرف الصخر|المنطقة الخضراء|الزيدي")
_STATE = _rx(r"\biraqi? (?:\w+ ){0,2}?(?:forces?|army|troops|soldiers?|policem[ae]n|officers?|commandos|military|government|police|authorities|security|pm|prime minister)\b", r"\b(?:iraq|baghdad|zaidi|al-zaidi|counter[- ]terrorism (?:service|forces?))\b",
             r"العراق(?!ية)|بغداد|الحكومة|القوات (?:الأمنية|العراقية)|الجيش العراقي|مكافحة الإرهاب|الزيدي|الداخلية|الأمن|الجيش(?! (?:الأمريكي|الأميركي|الإسرائيلي|التركي|الأردني))|جنود|جندي|الشرطة")
_FOREIGN = _rx(r"\bu\.?s\.?\b|\bamerican?s?\b|\bpentagon\b|\bcentcom\b|\bisrael\w*\b|\bidf\b|\biran(?:ian)?\b|\birgc\b|\bturk\w+\b|\bt[uü]rkiye\b|\bforeign\b",
               r"البنتاغون|أمريك\w*|أميرك\w*|الأمريكي\w*|الأميركي\w*|واشنطن|إسرائيل\w*|اسرائيل\w*|تركي\w*|إيران\w*")

# ── What ────────────────────────────────────────────────────────────────
_STRIKE = _rx(r"\b(?:air ?|drone |missile |rocket )?strikes?\b(?! (?:a |the )?(?:deal|back|down|by workers)\b)", r"\bstruck\b", r"\bbomb(?:s|ed|ing|ings)\b", r"\bairstrikes?\b", r"\battack(?:s|ed)?\b", r"\btarget(?:s|ed)\b",
              r"ضربة|ضربات|غارة|غارات|قصف|استهداف|(?:ت|ي)ستهدف|استهدفت?|الهجوم|هجوم|هجمات|الهجمات|(?:ت|ي)هاجم|هاجمت?|يقتلون")
# "Drone kills two" and "fires rockets at" are attacks too, with no word "strike" in them.
_WEAPON = r"(?:bombs?|drones?|uavs?|missiles?|rockets?|mortars?|jets|warplanes|aircraft|helicopters?)"
_WEAPON_AR = r"(?:طائرات? مسير(?:ة|ات)|مسير(?:ة|ات)|صواريخ|صاروخ|قذائف|طائرات|مقاتلات|طائرة)"
_HITS = r"(?:kills?|killed|hits?|strikes?|struck|targets?|targeted|pounds?|pounded|destroys?|destroyed|wounds?|injures?|attacks?|attacked|bombs?|bombed)"
_HITS_AR = r"(?:(?:ت|ي)قتل|قتلت?|(?:ت|ي)ستهدف|استهدفت?|(?:ت|ي)ضرب|ضربت?|(?:ت|ي)قصف|قصفت?|(?:ت|ي)هاجم|هاجمت?|أصابت?|(?:ت|ي)صيب|(?:ت|ي)دمر|دمرت?|سقطت? على|تسقط على)"
_SENDS = r"(?:launch(?:es|ed|ing)?|fires?|fired|firing|lob(?:s|bed)?|shoots?|rain(?:s|ed)?)"
_SENDS_AR = r"(?:(?:ت|ي)طلق|أطلق(?:ت|نا|وا)?|إطلاق|(?:ت|ي)رسل|أرسلت?)"
_FIRE = _rx(r"\b" + _WEAPON + r"\b(?!\s+(?:maker|deal|sale|factory|show))(?:\s+\S+){0,2}?\s+" + _HITS + r"\b", r"\b" + _SENDS + r"\s+(?!down\b)(?:(?!at\b|against\b|from\b|on\b|down\b)\S+\s+){0,4}?" + _WEAPON + r"\b(?!\s+defen[cs]e)", r"\b(?:sends?|sent)\s+(?:\S+\s+){0,3}?" + _WEAPON + r"\s+(?:at|towards?|into|against|across)\b", r"\b" + _WEAPON + r"\s+(?:were\s+|was\s+)?(?:launched|fired|sent)\b",
            r"\b" + _HITS + r"\s+(?:\S+\s+){1,6}?(?:with|using)\s+(?:\S+\s+){0,2}?" + _WEAPON + r"\b", r"\bfir(?:es|ed) (?:on|at)\b|\bopen(?:s|ed) fire\b|\bambush\w*|\bassassinat\w+", r"(?:إطلاق|(?:ت|ي)طلق|أطلق\w*|(?:ت|ي)فتح(?:ون)?|فتحت?) النار|(?:ت|ي)غتال|اغتيال|كمين|بنيران", _WEAPON_AR + r"(?:\s+\S+)?\s+(?:أطلق\w*|انطلقت)",
            _WEAPON_AR + r"(?:\s+\S+){0,2}?\s+" + _HITS_AR, _HITS_AR + r"(?:\s+\S+){0,4}?\s+ب" + _WEAPON_AR, _SENDS_AR + r"(?:\s+\S+){0,2}?\s+" + _WEAPON_AR)
_AIR = _rx(r"\b(?:air ?|drone |missile )?strikes?\b", r"\bstruck\b", r"\bairstrikes?\b", r"\bbomb(?:s|ed)\b|\b(?:jets|warplanes) (?:hit|target)|\bpounds?\b|\bshell(?:s|ed)\b|\bshelling\b|\b(?:helicopters?|gunships?|special forces|troops|commandos) (?:attack|raid)(?:s|ed)?\b", r"ضربة|ضربات|غارة|غارات|قصف|نفذ الهجوم|(?:يستهدف|استهدف|يقصف)")
_KILL = _rx(r"\bkill(?:s|ed|ing)?\b(?! (?:the )?(?:deal|talks))", r"\bdead\b|\bdeaths?\b|\bdies?\b|\bslain\b|\bmartyr\w*|\bassassinate[sd]\b|\bgunned down\b|\bshot dead\b", r"مقتل|قتل\w*|قتيل|قتلى|يقتل|تقتل|أودى|ضحايا|استشهاد|شهداء|بحياة")
_ABROAD = _rx(r"\bkuwait\w*\b|\bjordan(?:ian)?\b|\bsaudi\w*\b|\bbahrain\w*\b|\bqatar\w*\b|\buae\b|\bemirat\w+\b|\bisrael\b|\beilat\b|\bhaifa\b|\bsyria\b|\bgulf state",
              r"الكويت|كويتي|الأردن|السعودية|البحرين|قطر|الإمارات|إسرائيل|حيفا|إيلات|سوريا")
_THREAT = _rx(r"\bthreat(?:s|en|ens|ened|ening)?\b|\bwarn(?:s|ed|ing|ings)?\b|\bvow(?:s|ed)?\b|\bultimatum\b|\bdeadline\b|\bmove away\b|\bevacuat\w+", r"تهدد|يهدد|هددت|تهديد\w*|تتوعد|يتوعد|توعد\w*|تحذر|يحذر|حذرت|تحذير\w*|تمهل|مهلة|إنذار")
_TARGET = _rx(r"\bembass(?:y|ies)\b|\bconsulates?\b|\bbases?\b|\bpm\b|\bprime minister\b|\bzaidi\b|\bgovernment\b|\bu\.?s\.?\b|\bamerican?s?\b|\btroops\b|\bresidents\b|\bbanks?\b|\bkuwait\b|\bsaudi\b|\bisrael\b|\bbaghdad\b|\boil ?fields?\b|\bairport\b",
              r"السفارة|سفارة|القنصلية|قاعدة|القواعد|الزيدي|رئيس الوزراء|الحكومة|الأمريكي\w*|الأميركي\w*|أمريكا|سكان|مصرف|بنك|الكويت|السعودية|إسرائيل|المطار")
_STANDOFF = _rx(r"\barrest(?:s|ed|ing)?\b|\bdetain(?:s|ed)?\b|\b(?:high(?:est)?|maximum|full) (?:alert|readiness)\b|\breadiness\b|\bstand-?off\b|\bclash(?:es|ed)?\b|\bconfront\w*|\biron fist\b|\bdeploy(?:s|ed|ment)?\b|\bbesieg\w+|\bsurround\w*|"
                r"\bcrackdown\b",
                r"اعتقال\w*|تعتقل|يعتقل|توقيف|استنفار|التأهب|تأهب|انتشار|مواجهة|اشتباك\w*|تصاعد التوتر|يحاصر|تحاصر|بيد من حديد")
_CLASH = _rx(r"\bclash(?:es|ed)?\b|\bfighting\b|\bfights?\b(?!\s+(?:for|to|over|back|against corruption|corruption|graft|poverty|fires?|covid)\b)|\bfought\b|\bgun ?(?:battle|fight)s?\b|\bfirefights?\b|\bshoot-?outs?\b|\bbattl(?:e|es|ed|ing)\b|\bexchang(?:e|es|ed) (?:of )?(?:gun)?fire\b|\btrad(?:e|es|ed) (?:gun)?fire\b",
             r"اشتباك\w*|(?:ت|ي)شتبك|معارك|معركة|قتال|(?:ت|ي)قاتل|مواجهات|تبادل (?:ل?إطلاق )?النار")
# "Several cities": the headline says so, or it names three or more.
_CITIES = _rx(r"\b(?:several|multiple|many|various|three|four|five|six|\d+) (?:\w+ ){0,2}?(?:cities|provinces|governorates)\b|\bacross (?:iraq|the country)\b|\bspreads? to\b|\bnationwide\b",
              r"(?:عدة|ثلاث|أربع|خمس) (?:مدن|محافظات)|(?:مدن|محافظات) عدة|أنحاء العراق")
_CITY_NAMES = tuple(_rx(p) for p in (r"baghdad|بغداد", r"basra|البصرة", r"karbala|كربلاء", r"najaf|النجف", r"mosul|الموصل", r"kirkuk|كركوك", r"[ei]rbil|أربيل", r"nasiriya|الناصرية", r"amara|العمارة", r"diwaniya|الديوانية",
                                    r"\bkut\b|الكوت", r"hilla|الحلة", r"samawa|السماوة", r"samarra|سامراء", r"tikrit|تكريت", r"ramadi|الرمادي", r"falluja|الفلوجة", r"baquba|بعقوبة"))
_TAKES = r"(?:storm(?:s|ed)?|overr[ua]ns?|seiz(?:e|es|ed)|captur(?:e|es|ed)|tak(?:e|es|en) (?:over|control of)|took (?:over|control of)|occup(?:y|ies|ied)|breach(?:es|ed)?|br(?:eak|eaks|oke) into)"
_TAKES_AR = r"(?:(?:ت|ي)قتحم(?:ون)?|اقتحمت?|اقتحموا|(?:ت|ي)سيطر(?:ون)? على|سيطرت? على|(?:ت|ي)ستولي(?:ون)? على|استولت? على|(?:ت|ي)حتل|احتلت?)"
_STATE_SITE = _rx(r"\bembassy\b|\bgreen zone\b|\bparliament\b|\bministry\b(?! (?:says?|said|confirms?))|\bpalace\b|\bairport\b|\bgovernorate\b|\bcity hall\b|\bcourthouse\b|\bstate (?:tv|television)\b|\bgovernor['\u2019]?s?['\u2019]? (?:office|residence|building|headquarters|compound)\b|"
                  r"\b(?:government|provincial|council|police|state|federal|security|intelligence|municipal\w*) (?:\w+ )?(?:buildings?|headquarters|offices?|complex|council|station)\b",
                  r"السفارة|المنطقة الخضراء|البرلمان|مجلس النواب|وزارة|القصر|المطار|مطار|(?:مبنى|ديوان|مقر|مكتب) (?:ال)?(?:محافظ\w*|حكوم\w*|الشرطة|شرطة)|مجلس (?:ال)?محافظة|مبنى حكومي")

# ── What is not an event ────────────────────────────────────────────────
_MAYBE = _rx(r"\b(?:could|would|will|may|might|if|weigh\w*|mull\w*|eye[sd]?|eyeing|urg(?:e|es|ed|ing)|calls? for (?:\w+ ){0,2}?(?:strikes?|attacks?|action)|votes?|options?|plans?|plann\w+|plot\w*|prepar\w+|consider\w*|fears?|risk\w*|possible|potential|ready to|threat\w*|warn\w*|vow\w*|avert\w*|foil\w*|thwart\w*|den(?:y|ies|ied)|intercept\w*|reject\w* (?:\w+ )?(?:claims?|accusations?|responsibility|reports?)|not behind|no (?:role|link|hand|part)|disavow\w*|distanc\w+|backtrack\w*|retract\w*|walks? back|withdr(?:aws?|ew) (?:its |the |a )?(?:claims?|statements?|reports?))\b",
             r"قد |ربما|يهدد|تهدد|تهديد|تحذر|تحذير|تتوعد|مخاوف|احتمال|إحباط|تنفي(?!ذ)|ينفي|نفي(?!ذ)|نفت|نفى|(?:ت|ي)?تراجع عن|تراجعت عن|لا علاقة|تتبرأ")
_OLD = _rx(r"\b(?:anniversar\w+|years? (?:ago|after|since|on)|last (?:year|month)|19\d\d|20[01]\d|202[0-5]|timeline|explained|explainer|history|what (?:is|we know)|who (?:is|are)|opinion|analysis|fact[- ]?check\w*|debunk\w*|old (?:video|footage|photos?|images?|clip)|(?:video|footage|photos?|images?|clip) (?:does|do) not|(?:does|do) not (?:depict|show)|falsely|fake|misleading|ai-generated|exercise|drills?|film|documentary)\b|^(?:why|how|what)\b|\?|\b(?:courts?|judges? (?:rules?|orders?|sentences?|dismiss\w*)|trial|sentenc\w+|convict\w+|charg(?:es|ed) (?:with|over|in)|indict\w*|prosecut\w*|extradit\w*|lawsuit|sued|sanctions?|sanctioned|jailed)\b",
           r"ذكرى|قبل (?:عام|سنوات|أعوام)|(?<!\d)(?:19\d\d|20[01]\d|202[0-5])(?!\d)|تحليل|محاكمة|محكمة|القضاء|عقوبات|من هي|من هو|ما هي|لماذا|كيف|؟|(?:فيديو|مقطع|صورة|صور) (?:قديم|قديمة|مضلل|مفبرك)\w*|لا يظهر|لا يوثق|مضلل|مفبرك|مناورات|تمرين")
_ISIS = _rx(r"\bisis\b|\bislamic state\b|\bisil\b|\bdaesh\b", r"داعش|تنظيم الدولة")
_APPROVED = _rx(r"\bjoint(?:ly)?\b|\bin coordination with (?:iraq|baghdad)|\bat (?:iraq|baghdad)(?:['\u2019]s)? request|(?<!without )(?<!without the )\b(?:baghdad|iraq|zaidi)(?:['\u2019]s|i)? (?:government )?(?:approval|consent|permission)\b|\b(?:iraq|baghdad|zaidi) (?:approved|authori[sz]ed|agreed to|requested)\b|\bwith (?:the )?(?:approval|consent) of (?:iraq|baghdad)",
                r"بالتنسيق مع (?:بغداد|العراق|الحكومة)|(?<!دون )(?<!بدون )بموافقة|عملية مشتركة|بطلب من (?:بغداد|الحكومة|العراق)")
# "Without Baghdad's approval". The approval of Congress, the UN or anyone else is another matter. When the headline
# does not say whose approval it means, it is Baghdad's, unless the headline names one of the others.
_BGD = r"(?:(?:the )?(?:government (?:of|in) )?(?:iraq|baghdad|zaidi|al-zaidi)(?:i (?:government|state|pm|prime minister|authorities))?)"
_ANY = r"(?:the |any |its |prior |official |formal |explicit |clear |government |government['\u2019]s )"
_BGDS = r"(?:(?:iraqi|(?:iraq|baghdad|zaidi|al-zaidi|pm|prime minister)['\u2019]?s?)['\u2019]? )"
_YES = r"(?:approval|consent|permission|coordination|authori[sz]ation)"
_LACKS = r"\b(?:without|lack(?:s|ed|ing)?|had no|has no|no)"
_WITHOUT = _rx(_LACKS + r" (?:" + _ANY + r"|" + _BGDS + r"){0,4}" + _BGDS + r"(?:" + _ANY + r"){0,2}(?:" + _YES + r"|knowledge)\b",
               _LACKS + r" " + _ANY + r"{0,3}" + _YES + r" (?:of|from|by|with) " + _BGD + r"\b",
               r"\bwithout (?:first )?(?:informing|telling|notifying|consulting|asking) " + _BGD + r"\b",
               r"\b(?:did not|didn['\u2019]t|never|failed to) (?:first )?(?:inform|tell|notify|consult|ask) " + _BGD + r"\b",
               # Two approvals in one list: "without Senate authorization or Baghdad's consent".
               r"\b(?:without (?:(?!with\b|but\b)[\w'\u2019.-]+ ){1,7}?(?:or|nor|and(?: without)?)|neither|nor) (?:" + _ANY + r"|" + _BGDS + r"){0,4}" + _BGDS + r"(?:" + _ANY + r"){0,2}(?:" + _YES + r"|knowledge)\b",
               _LACKS + r" " + _ANY + r"{0,3}" + _BGDS + r"(?:or|nor|and) (?:[\w'\u2019.-]+ ){1,3}?" + _YES + r"\b",
               _LACKS + r" " + _ANY + r"{0,3}" + _YES + r" (?:of|from|by|with) (?:[\w'\u2019.-]+ ){1,4}?(?:or|nor|and) " + _BGD + r"\b",
               r"\b(?:without|did not|didn['\u2019]t|never|failed to) (?:first )?(?:inform|tell|notify|consult|ask)(?:ing)? (?:[\w'\u2019.-]+ ){1,4}?(?:or|nor|and) " + _BGD + r"\b",
               r"\b" + _BGD + r"(?: says?| said)?(?: it| that it| he)? (?:did not|didn['\u2019]t|never|had not) (?:approved?|authori[sz]ed?|agreed? to|consent(?:ed)? to)\b",
               r"\b" + _BGD + r" (?:was|were|is) (?:not|never) (?:informed|told|notified|consulted|asked)\b",
               r"\bnot (?:coordinated|approved|authori[sz]ed) (?:with|by) " + _BGD + r"\b",
               r"(?:دون|بدون) (?:موافقة|علم|تنسيق|إذن)(?: مسبقة?)?(?: من| مع)? ?(?:بغداد|العراق|الحكومة|السلطات العراقية|الزيدي|الدولة)",
               r"(?:دون|بدون) (?:موافقة|علم|تنسيق|إذن) (?:\S+ ){1,4}?(?:أو |و)(?:بغداد|العراق|الحكومة العراقية)")
_BARE = _rx(r"\bwithout " + _ANY + r"{0,3}" + _YES + r"\b(?! (?:of|from|by|with)\b)", r"(?:دون|بدون) (?:موافقة|علم|تنسيق|إذن)(?! (?:من |مع )?\S)")
_OTHERS = _rx(r"\bcongress\w*\b|\bsenat\w+\b|\blawmakers?\b|\bdemocrats?\b|\brepublicans?\b|\bwar powers\b|\bun\b|\bu\.n\.|\bunited nations\b|\bsecurity council\b|\bnato\b|\bparliament\w*\b|\bknesset\b|\bcabinet\b", r"الكونغرس|الكونجرس|مجلس الأمن|مجلس الشيوخ|الأمم المتحدة|البرلمان|الناتو")

# "No strike without Baghdad's approval" is a promise or a demand. A flight through Iraq's airspace is no strike on Iraq.
_NOT_DONE = _rx(r"\b(?:no|not|never|won['\u2019]t|can['\u2019]t|cannot|must|should|shall|refus\w+ to) (?:\S+ ){0,4}?(?:air ?strikes?|strikes?|attacks?|bomb|hit|raids?|operations?)\b.*\bwithout\b|\bairspace\b|\boverfl(?:y|ew|ies|ights?)\b",
                r"(?:لا|لن|يجب|ممنوع) .*(?:دون|بدون)|أجواء|المجال الجوي")


def _no_yes(h):
    """The headline says that Baghdad did not approve a strike, or that it was not asked or told."""
    return not _NOT_DONE.search(h) and not _militia_attacks(h) and not _FACTION_SAYS.search(h) and bool(_WITHOUT.search(h) or (_BARE.search(h) and not _OTHERS.search(h)))


def _approved(h):
    """The headline says that Baghdad did approve. "Without prior Iraqi approval" does not."""
    return bool(_APPROVED.search(_WITHOUT.sub(' ', h)))


# Baghdad itself says no: the state is the one who condemns, or the headline says "sovereignty". See also _no_yes().
_NO_APPROVAL = _rx(r"\b(?:violat\w+|breach\w*|infring\w+)\b[^.]{0,40}\bsovereignty\b|\bsovereignty (?:violation|breach)",
                   r"^(?:\W*)(?:iraq|iraqi (?:pm|leader|government|prime minister|president|foreign ministry|military|army)|baghdad|zaidi|al-zaidi)\b(?:\s+\S+){0,2}?\s+(?:condemns?|condemned|denounce[sd]?|slams?|protests?|summons|rejects?|warns? (?:the )?u\.?s|tells (?:the )?u\.?s)",
                   r"انتهاك\w* (?:\S+ )?(?:ل?ل?سيادة|لسيادته|سيادة)|انتهاك\w* لل?سياد\w*|(?:العراق|بغداد|الحكومة العراقية|حكومة بغداد) (?:يدين|تدين|يستنكر|تستنكر|يندد|تندد)")
_CONDEMNS = _rx(r"^(?:\W*)(?:iraq|iraqi (?:pm|leader|government|prime minister|president|foreign ministry|military|army)|baghdad|zaidi|al-zaidi)\b(?:\s+\S+){0,2}?\s+(?:condemns?|condemned|denounce[sd]?|slams?)",
                r"(?:العراق|بغداد|الحكومة العراقية|حكومة بغداد) (?:يدين|تدين|يستنكر|تستنكر|يندد|تندد)")
_CALM = _rx(r"\bstand(?:s|ing)? down\b|\bcalm\w*|\bde-?escalat\w+|\bwithdraws?\b|\b(?:truce|deal|agreement) (?:reached|signed)|\bagree[sd]? to disarm\b", r"تهدئة|انسحاب|اتفاق|وقف التصعيد")
_SOCIAL = re.compile(r"(?:^|\W)(?:t\.me|telegram|reddit|youtube|x\.com|twitter|bsky|bluesky|facebook|instagram|snopes|politifact|misbar|full fact|fatabyyano)(?:\W|$)|مسبار|فتبينوا|^@|^r/", re.I)

# Of the reports of one event, the page quotes one from a widely read newsroom when there is one.
_KNOWN = _rx(r"\b(?:reuters|associated press|ap news|afp|bbc|cnn|nbc news|cbs news|abc news|npr|pbs|bloomberg|axios|politico|al jazeera|al arabiya|the national|asharq al-awsat|arab news|the new arab|middle east eye|al-monitor|"
             r"rudaw|kurdistan ?24|shafaq news|france 24|dw|the guardian|financial times|new york times|washington post|wall street journal|euronews|sky news|the times of israel|haaretz|the jerusalem post|anadolu\w*|the defense post|khaleej times|gulf news|voa|rfe/rl|alhurra)\b|^ap$",
             r"الجزيرة|العربية|الشرق الأوسط|العربي الجديد|رويترز|فرانس 24|الحرة|سكاي نيوز")
_LATIN = re.compile(r"[\x00-\u024f\u2010-\u2030]+$")

KINDS = ('fighting', 'takeover', 'strike', 'abroad', 'militia', 'clash', 'standoff', 'threat')      # the strongest first
LEVEL_OF = {'fighting': 5, 'takeover': 5, 'strike': 4, 'abroad': 3, 'militia': 4, 'clash': 4, 'standoff': 3, 'threat': 3}
SAY = {
    'fighting': 'the state and the militias are fighting in several cities',
    'takeover': 'a militia overran the embassy or a state building',
    'strike':   'a foreign strike hit Iraq and Baghdad condemned it',
    'abroad':   'an attack was launched from Iraq on another country, with no confirmed damage or deaths',
    'militia':  'a militia attack killed people in Iraq',
    'clash':    'state and militia forces clashed, and people died',
    'threat':   'a militia threatened or attacked a named target',
    'standoff': 'the state and a militia are in a standoff',
}
_STRIKER = re.compile(r"\b(U\.?S\.?|American?|United States|Israeli?|Turkish|Iranian)(?:['\u2019]s)?(?: [a-z]+){0,2} (?:air ?strikes?|strikes?|bombs|bombing|drone|raid)\b")


def with_striker(say, title):
    """'a foreign strike hit Iraq ...' -> 'a US strike hit Iraq ...' when the report that the page quotes names who struck."""
    m = _STRIKER.search(str(title or ''))
    if not m:
        return say
    who = m.group(1).replace('.', '')
    who = {'American': 'US', 'America': 'US', 'United States': 'US', 'Israel': 'Israeli'}.get(who, who)
    # "Iran claims all four killed in reported US strike in Iraq" (Dec 24 2026): the US did not claim it, so the page
    # says "reported", as the headline does, and does not tell it as fact.
    hedge = _HEDGED.search(str(title or '')[:m.start()][-40:] + ' ' + str(title or '')[m.end():][:60])
    who = ('reported ' + who) if hedge else who
    return say.replace('a foreign strike', ('an ' if who[0] in 'AEIOaeio' else 'a ') + who + ' strike', 1)


_HEDGED = re.compile(r"\b(?:reported(?:ly)?|suspected|alleged(?:ly)?|apparent(?:ly)?|presumed|possible|unclaimed|blamed on|blames?|accus\w*|claims?|said to be|not (?:claimed|confirmed))\b", re.I)


# What each event can set off: in Iraq, in the region, and in the world.
_OIL = 'Iraq is one of the largest oil producers in OPEC, and most of its oil leaves through the Gulf, so a wider fight can move world prices.'
RIPPLE = {
    'fighting': 'In Iraq, the state could lose control of its cities. In the region, Iran, Turkey and the Gulf states would each back a side. ' + _OIL,
    'takeover': 'In Iraq, it would show that the state cannot protect its own capital. In the region, it would invite a direct answer from abroad. ' + _OIL,
    'strike':   'In Iraq, each strike puts the prime minister under pressure from both sides and gives the militias a reason to hit back. In the region, their answer can land in Kuwait, Jordan or Syria. ' + _OIL,
    'abroad':   'In Iraq, the militias act over the head of the government. In the region, a neighbor becomes a target of groups that Baghdad does not fully control. ' + _OIL,
    'militia':  'In Iraq, it tests whether the state will act against armed groups that it also pays. In the region, it shows how far Iran\u2019s partners will go. ' + _OIL,
    'clash':    'In Iraq, a clash can split the security forces, because many militias are part of them. In the region, Iran has ties to both sides: the government and the groups that it backs. ' + _OIL,
    'threat':   'In Iraq, a threat tests the government before any shot is fired. In the region, embassies, airlines and oil companies may pull people out. An attack would raise the level.',
    'standoff': 'In Iraq, the question is who controls the weapons: the state or the militias. In the region, Iran and the United States both watch which side gives way. A clash with deaths would raise the level.',
}
SAY_HARM = 'an attack launched from Iraq caused damage, injuries or deaths in another country'
HARM_LEVEL = 4
SAY_UNSAID = 'a foreign strike hit Iraq, and the reports do not say if Baghdad approved it'
# What the reports of Baghdad's "no" say: `refused` in the record is one of these, or True (a record of Dec 27).
SAY_NO = {'condemned': SAY['strike'], 'unapproved': 'a foreign strike hit Iraq without Baghdad\u2019s approval',
          'objected': 'a foreign strike hit Iraq and Baghdad objected to it',
          'sovereignty': 'a foreign strike hit Iraq, and reports call it a breach of its sovereignty'}
NO_ORDER = ('unapproved', 'condemned', 'objected', 'sovereignty')       # the first that the reports support
DATE_DAYS = 10             # a strike older than this at its newest report: the sentence leaves the date out
STRIKE_UNSAID_LEVEL = 3


# ── An attack on another country ─────────────────────────────────────────
PLACES = {
    'kuwait': _rx(r"\bkuwait\w*\b|\bali al.?salem\b|\barifjan\b|\bbuehring\b", r"الكويت|كويتي\w*|للكويت|علي السالم|عريفجان"),
    'saudi_arabia': _rx(r"\bsaudi\w*\b|\briyadh\b", r"السعودي\w*|للسعودية|الرياض"),
    'jordan': _rx(r"\bjordan(?:ian)?s?\b|\btower 22\b", r"الأردن\w*|للأردن"),
    'israel': _rx(r"\bisrael\w*\b|\beilat\b|\bhaifa\b|\btel aviv\b", r"إسرائيل\w*|اسرائيل\w*|إيلات|حيفا|تل أبيب"),
    'bahrain': _rx(r"\bbahrain\w*\b|\bmanama\b", r"البحرين|للبحرين|المنامة"),
    'qatar': _rx(r"\bqatar\w*\b|\bdoha\b|\bal.?udeid\b", r"قطر(?!ات)|الدوحة|العديد"),
    'uae': _rx(r"\buae\b|\bemirat\w+\b|\babu dhabi\b|\bdubai\b|\bal.?dhafra\b", r"الإمارات|للإمارات|أبوظبي|دبي"),
    'syria': _rx(r"\bsyria\w*\b|\bdamascus\b", r"سوريا|سورية|دمشق"),
}
PLACE_NAMES = {'kuwait': 'Kuwait', 'saudi_arabia': 'Saudi Arabia', 'jordan': 'Jordan', 'israel': 'Israel', 'bahrain': 'Bahrain', 'qatar': 'Qatar', 'uae': 'the UAE', 'syria': 'Syria'}
_US_SITE = _rx(r"(?<!\w)(?:u\.?s\.?|american)\s+(?:\w+\s+){0,2}?(?:bases?|troops?|forces|soldiers?|service members?|contractors?|embassy|camps?|airbase|patriot|air defen[cs]es?|missile defen[cs]e)\b|\bali al.?salem\b|\barifjan\b|\bbuehring\b|\bal.?udeid\b|\btower 22\b",
               r"(?:قاعدة|قواعد|القاعدة|القواعد|قوات|القوات|جنود|السفارة)\s+(?:\S+\s+){0,1}?(?:ال)?(?:أمريكي|أميركي)\w*|علي السالم|عريفجان")
_HARM = _rx(_KILL.pattern, r"\b(?:injur\w+|wound\w*|casualt\w+|hurt|damag\w+|destroy\w*|ablaze|blaze|fires? (?:at|breaks?|broke)|caus\w+ (?:a )?fire|sets? \w+(?: \w+)? on fire)\b", r"أضرار|إصاب(?:ة|ات)|جرحى|جريح|أصيب|حريق|دمار|تدمير|خسائر")
_NO_HARM = _rx(r"\b(?:no|without|zero)\s+(?:\w+\s+){0,2}?(?:casualt\w+|damage|injur\w+|deaths?|losses|one (?:hurt|killed|injured))(?:\s*(?:or|and|,)\s*(?:\w+\s+)?(?:casualt\w+|damage|injur\w+|deaths?))*", r"\bnobody (?:was )?(?:hurt|killed|injured)\b|\bunharmed\b",
               r"(?:دون|بلا|بدون|لا|من دون)\s+(?:\S+\s+){0,2}?(?:أضرار|إصابات|خسائر|ضحايا|قتلى)(?:\s+(?:أو|ولا|و)\s*\S+)?|لم (?:يسفر|تسفر|تسجل)[^.]*")
_PARTS = re.compile(r"[,;\u060c\u061b|]|\s(?:after|as|while|amid|following|days after|بعد|عقب|وسط|فيما|بينما)\s", re.I)
_IRAN_SPEAKS = _rx(r"\biran\w*\s+(?:\S+\s+){0,2}?(?:condemn\w*|den(?:y|ies|ied)|reject\w*|blam\w+|urg\w+|warn\w*|regret\w*|call\w*)\b", r"إيران (?:تدين|تنفي|ترفض|تحذر)")
_IRAN_DID = _rx(r"\biran(?:ian)?\b(?!-)|\birgc\b|\brevolutionary guards?\b", r"إيران(?!ية الولاء)\w*|الحرس الثوري")
_PRO_IRAN = _rx(r"\b(?:pro.?iran\w*|iran[- ](?:backed|aligned|linked|allied))\b", r"(?:موالية|المدعومة|الموالية|مدعومة) (?:من |ل)?إيران")
_OWN_CLAIM = re.compile(r"\b(?:claims?|claimed|says?|said|boasts?)\b|تعلن|أعلنت|تتبن\w*|تبن\w*", re.I)
_ANSWERS = re.compile(r"\s+(?:\S+\s+){0,9}?(?:condemn\w*|denounc\w*|summon\w*)\b|\s+(?:\S+\s+){0,3}?(?:protest\w*|(?:retains?|reserves?|has) (?:\w+ ){0,2}?right|urg\w+|calls? on|demand\w*|warn\w*|reserv\w+|vow\w*|expel\w*|recall\w*|clos\w+|tells?|blame\w*)\b", re.I)
_OWN_SOIL = _rx(r"\bits (?:soil|territory|sovereignty|airspace)\b|\bself-defen[cs]e\b|\bright to (?:respond|defend)\b", r"أراضيها|سيادتها|أجوائها|الدفاع عن النفس|حق الرد")
_ANSWERS_AR = _rx(r"(?:تدين|تستنكر|تستدعي|تحتج|تطالب|تدعو|تحذر|تتوعد|تحتفظ|أدانت|استدعت|طالبت|تحمل)")
_AIMED = r"(?:\b(?:on|at|in|into|towards?|against|near|hits?|targets?|strikes?|attacks?|attacked|struck)\s+(?:(?!after|over|says?|as\b)[^\s;]+\s+(?<!; )){0,4}?|(?:على|في|نحو|باتجاه|تستهدف|استهداف|استهدفت|تهاجم|تقصف|تضرب)\s+(?:\S+\s+){0,3}?)"
# "Jordan stands with Kuwait after the drone attack" names one target, and it is not Jordan.
_WAS_HIT = r"\s+(?:(?:is|was|comes?|came)\s+)?(?:attacked|hit|struck|targeted|under attack)\b"
_STANDS_WITH = r"(?:\b(?:stands?|solidarity|sides?|sympathy|support(?:s|ed)?|backs?|calls?|phones?|assures?)\s+(?:(?:with|for|to|by|alongside|the)\s+)*|(?:تضامن\w*|وقوف\w*|يقف|تقف)\s+(?:\S+\s+){0,2}?(?:مع|إلى جانب)\s+(?:دولة\s+)?)"
HARM_NEAR = (timedelta(hours=12), timedelta(hours=36))       # before and after the first report of the attack


def targets_of(h):
    """The countries that a cross-border attack in this headline was aimed at."""
    found = [c for c, rx in PLACES.items() if rx.search(h)]
    if len(found) < 2:
        return found
    for before, after in ((_AIMED, ''), ('', _WAS_HIT), (_STANDS_WITH, '')):
        aimed = [c for c in found if re.search(before + '(?:' + PLACES[c].pattern + ')' + after, h, re.I)]
        if aimed:
            return aimed
    return found


def harm_in(h, place):
    """True when the headline reports damage, injuries or deaths from an attack in that place."""
    if not PLACES[place].search(h) or _OLD.search(h) or _MAYBE.search(_STOPPED.sub(' ', h)) or not (_STRIKE.search(h) or _FIRE.search(h)):
        return False
    if _IRAN_DID.search(_PRO_IRAN.sub(' ', h)):
        return False
    m = _MILITIA.search(h)
    if m and _OWN_CLAIM.search(h[m.end():m.end() + 40]):
        return False                                # the militia's own words
    # The harm belongs to the part of the headline that names the place. "Four killed in US strike
    # in Iraq after Kuwait attack" reports no harm in Kuwait.
    for part in _PARTS.split(_NO_HARM.sub(' ', h)):
        if _HARM.search(part) and not _BY_F.search(_SITE_OF_F.sub(' ', _PRO_IRAN.sub(' ', part))) and (PLACES[place].search(part) or not (_IRAQ.search(part) or any(rx.search(part) for rx in PLACES.values()))):
            return True
    return False


_FACT_CHECK = _rx(r"\b(?:old|fake|doctored|ai-generated|unrelated) (?:video|footage|photos?|images?|clips?)\b|\b(?:video|footage|photos?|images?|clips?)\W+(?:does|do|did|is|are|was)(?: not|n['\u2019]t)\b|\bfact.?check\w*|\bmisleading\b|\bdebunk\w*", r"(?:فيديو|مقطع|صورة|صور) قديم\w*|فيديو مضلل|تدقيق|لا (?:يظهر|يوثق|يصور)")


def answer_of(h, place):
    """True when the target's own government answers the attack: it condemns, summons or warns."""
    h = str(h or '').lstrip(' "\u201c\u00ab')
    m = PLACES[place].match(h)
    if not m or _OLD.search(h) or not (_STRIKE.search(h) or _FIRE.search(h) or _IRAQ.search(h)):
        return False
    if not (_IRAQ.search(h) or _MILITIA.search(h) or (_OWN_SOIL.search(h) and not _FOREIGN.search(_SITE_OF_F.sub(' ', h)))):
        return False                                # "Kuwait condemns attack in Chad" answers somebody else
    rest = re.sub(r"^['\u2019]s", '', h[m.end():])
    return bool(_ANSWERS.match(rest) or _ANSWERS_AR.match(rest.lstrip(' :')))


def _host_reports(place):
    p = '(?:' + PLACES[place].pattern + ')'
    return re.compile(p + r"(?:['\u2019]s)?\s+(?:\S+\s+){0,4}?(?:intercept\w*|repel\w*|counter\w*|shoots? down|downs)\s+(?:\S+\s+){0,2}?iran\w*\s+(?:\S+\s+){0,1}?" + _WEAPON
                      + r"\b|" + p + r"\s+(?:\S+\s+){0,2}?(?:accuse[sd]?|blame[sd]?)\s+iran\b(?!-).*(?:attack|strike|" + _WEAPON + r")|(?:تعترض|تتصدى ل)\S*\s+(?:\S+\s+){0,1}?\S*إيراني", re.I)


def iran_hits(h, place):
    """True when Iran itself, and not a militia, attacks a target in that place."""
    if not PLACES[place].search(h) or _FACT_CHECK.search(h) or _MILITIA.search(_PRO_IRAN.sub(' ', h)) or _OLD.search(h) or _MAYBE.search(_STOPPED.sub(' ', h)):
        return False
    if _host_reports(place).search(h):
        return True                                 # "Kuwait intercepts Iranian missiles", "Kuwait accuses Iran of an attack"
    return bool(not _IRAN_SPEAKS.search(h) and _IRAN_DID.search(_PRO_IRAN.sub(' ', h)) and (_STRIKE.search(h) or _FIRE.search(h) or re.search(r'\b' + _HITS + r'\b', h, re.I)) and re.search(_AIMED + '(?:' + PLACES[place].pattern + ')', h, re.I) and not _WORDS_ONLY.search(h))


def classify(head):
    """The kind of event that one headline reports, or ''."""
    h = re.sub(r"[\u064b-\u0652\u0640]", '', str(head or ''))          # Arabic vowel marks
    h = re.sub(r"\s+", ' ', h).strip()
    militia, named = _MILITIA.search(h), _NAMED_MILITIA.search(h)
    if not (_IRAQ.search(h) or named) or _OLD.search(h) or _NOT_US.search(h):
        return ''
    if handover.is_handover(h):
        return ''                       # bodies that come back, or a funeral: the attack had its own headlines
    fact = _BACKGROUND.sub(' ', h)                  # "after threats" does not make the attack a threat
    sure, isis = not _MAYBE.search(fact), _ISIS.search(h)
    state = bool(_STATE.search(_NAMED_MILITIA.sub(' ', h)))
    act = bool(_STRIKE.search(h) or _FIRE.search(h))
    clash = bool(_CLASH.search(h)) and not _POLITICS.search(h)
    if militia and sure and not isis:
        if _takes_state_site(h):
            return 'takeover'
        if state and (clash or _STATE_HITS.search(h)):
            if _CITIES.search(h) or sum(bool(c.search(h)) for c in _CITY_NAMES) >= 3:
                return 'fighting'
            if _KILL.search(h):
                return 'clash'
    if (_ABROAD.search(h) or _ISRAELI_PLACE.search(h)) and not isis:
        # An interception is still an attack. When a state accuses a militia, that is a report of who did it.
        if militia and _CLAIMS_HIT.search(h) and not _MAYBE.search(fact):
            return 'abroad'             # a claimed launch; harm_in() never takes the attacker's word for damage
        if militia and act and not _MAYBE.search(_STOPPED.sub(' ', fact)) and (_by_militia(h) or _ACCUSED.search(h)):
            return 'abroad'
        if _FROM_IRAQ.search(h) and not _DOUBT.search(h):
            return 'abroad'
    if (sure or _refused(h)) and not _DOUBT.search(fact) and _is_strike(h):
        return 'strike'
    if militia and sure and not isis and act and _KILL.search(h) and _by_militia(h) and not _ABROAD.search(h):
        return 'militia'
    if not militia or isis or _CALM.search(h):
        return ''                       # an order to stand down is not a new threat
    bare = _KH_RX.sub(' ', h)
    if _THREAT.search(h) and _militia_speaks(h) and (_TARGET.search(bare) if _HARD_THREAT.search(h) else _TARGET_NAMED.search(bare)):
        return 'threat'
    if sure and act and _by_militia(h) and _TARGET_NAMED.search(bare) and not _ABROAD.search(h):
        return 'threat'                 # an attack on a named target that killed nobody
    if state and (clash or _STATE_HITS.search(h) or (_STANDOFF.search(h) and _MILITIA_ONLY.search(h))):
        return 'standoff'
    return ''


def _takes_state_site(h):
    """A militia takes a state building or an embassy: the building stands after the verb, or before "stormed by"."""
    m = _TAKER.search(h)
    if not m or _CONTRACT.search(h):
        return False
    return bool(_STATE_SITE.search(h[m.end():]) or (_BY_TAKER.search(m.group(0)) and _STATE_SITE.search(h[:m.start()])))


# "Israel strikes a militia in Iraq": Israel is the attacker there, and not the country abroad that is hit.
_ISRAEL_HITS = _rx(r"\bisrael(?:['\u2019]s)?(?=\s+(?:\w+\s+){0,2}?(?:air ?strikes?|strikes?|struck|bombs?|bombed|hits?|attacks?|raids?|kills?|targets?)\b)")
_IN_IRAQ = _rx(r"\bin (?:\w+ ){0,2}?iraq\b")


def _refused(h):
    """Baghdad condemned a strike, or a report says that it did not approve it."""
    says_no = _NO_APPROVAL.search(h) and not _NOT_STATE.search(_VERB.split(h)[0])       # a party or a militia is not Baghdad
    return bool(says_no or _no_yes(h)) and not _ISIS.search(h) and not _ABROAD.search(_ISRAEL_HITS.sub(' ', h) if _IN_IRAQ.search(h) else h) \
        and bool(_STRIKE.search(h)) and bool(_FOREIGN.search(h) or _SOVEREIGN.search(h))


def _no_of(rows):
    """What the reports of Baghdad's "no" say, in their own words: a key of SAY_NO. "Without approval" needs two outlets."""
    outlets = lambda says: len({r['outlet'].lower() for r in rows if says(r['title'])})
    if outlets(_no_yes) >= 2:
        return 'unapproved'
    if outlets(_CONDEMNS.search):
        return 'condemned'
    return 'objected' if any(_VERB.search(r['title']) for r in rows) else 'sovereignty'


def _first_day(rows, last, now):
    """The day of the first report of the strike, or None when older reports may be out of the week that was read."""
    first = last
    for t in sorted((r['when'] for r in rows if r['when'] <= last), reverse=True):
        if first - t > timedelta(days=SAME_EVENT_DAYS):
            break
        first = t
    return first.isoformat() if now - first < timedelta(days=KEEP_DAYS - 1) else None


def _is_strike(h):
    if _ISIS.search(h) or _approved(h) or _ABROAD_ONLY.search(h) or _AT_SEA.search(h) or _WORDS_ONLY.search(h):
        return False
    return bool((_AIR.search(h) or _FIRE.search(h) or _HIT_BY_STATE.search(h)) and _FOREIGN.search(h) and _by_foreign(h) and not _DOWNED.search(h)) or _refused(h)


# "Could", "denies" and "foils" as in _MAYBE, but a warning or an interception is no doubt that it happened.
_AT_SEA = _rx(r"\b(?:tankers?|vessels?|ships?|shipping|(?:oil|crude) shipments?)\b", r"ناقلة|ناقلات|سفينة|سفن")      # the Hormuz page reads attacks on ships
_DOUBT = _rx(r"\b(?:could|would|will|may|might|if|weigh\w*|mull\w*|eye[sd]?|eyeing|urg(?:e|es|ed|ing)|calls? for (?:\w+ ){0,2}?(?:strikes?|attacks?|action)|votes?|options?|plans?|plann\w+|plot\w*|prepar\w+|consider\w*|fears?|risk\w*|possible|potential|ready to|threaten\w*|vow\w*|avert\w*|foil\w*|thwart\w*|den(?:y|ies|ied)|backtrack\w*|retract\w*|walks? back|withdr(?:aws?|ew) (?:its |the |a )?(?:claims?|statements?|reports?))\b", r"قد |ربما|يهدد|تهدد|مخاوف|احتمال|إحباط|تنفي(?!ذ)|ينفي|نفي(?!ذ)|نفت|نفى|(?:ت|ي)?تراجع عن|تراجعت عن|لا علاقة|تتبرأ")
_FROM_IRAQ = _rx(r"\b(?:drones?|missiles?|rockets?|attacks?)\b[^.]{0,30}\b(?:launched|fired|came|coming|originat\w+)?\s*from (?:\w+ )?iraq(?:i (?:territory|soil))?\b", r"(?:مسيرات|مسيّرات|مسيرة|صواريخ|هجوم)[^.]{0,30}(?:من العراق|من الأراضي العراقية)")
_SOVEREIGN = _rx(r"\bsovereignty\b", r"سياد")
_VERB = _rx(r"\b(?:condemn\w*|denounce\w*|slam\w*|protest\w*|summons|reject\w*|warns?|tells)\b", r"يدين|تدين|يستنكر|تستنكر|يندد|تندد")      # who speaks stands before it
_NOT_STATE = _rx(r"\b(?:bloc|parliamentary|party|coalition framework|cleric|militia|faction)\b", r"كتلة|الإطار|حزب (?!الله)|فصيل")
_HARD_THREAT = _rx(r"\bthreat(?:s|en|ens|ened|ening)?\b|\bvow(?:s|ed)? to\b|\bultimatum\b|\bdeadline\b|\bevacuat\w+", r"تهدد|يهدد|هددت|تهديد\w*|تتوعد|يتوعد|توعد\w*|تمهل|مهلة|إنذار")
_TARGET_NAMED = _rx(r"\bembass(?:y|ies)\b|\bconsulates?\b|\bbases?\b|\btroops\b|\bpm\b|\bprime minister\b|\bzaidi\b|\bresidents\b|\bbanks?\b|\boil ?fields?\b|\bairport\b|\bkuwait\b", r"السفارة|سفارة|القنصلية|قاعدة|القواعد|الزيدي|رئيس الوزراء|سكان|مصرف|بنك|المطار|الكويت")
# "PMF" alone is also a state force: it deploys and arrests with the army every week.
_MILITIA_ONLY = _rx(_NAMED_MILITIA.pattern, r"\bmilitia(?:s|m[ae]n)?\b|\biraqi militants\b|\bpro-iran(?:ian)? (?:group|faction|armed)\w*|\b(?:armed|iran-backed|resistance) (?:iraqi |shi['\u2019]?i(?:te|a)? )?(?:group|faction)s?\b|\biraqi (?:\S+ )?faction(?:s\b|\b)", r"الفصائل|فصائل|فصيل|ميليشيا\w*|مليشيا\w*|الكتائب")
_KH_RX = re.compile(_KH, re.I)
# A strike "in Kuwait" or "in Syria" with no place in Iraq is not on Iraqi soil.
_ABROAD_ONLY = re.compile(r"(?<!blamed )\b(?:in|on|at) (?:(?!iraq|after|over|following)\w+ ){0,3}?(?:kuwait|syria|jordan|israel|lebanon|yemen|iran|saudi arabia|bahrain|qatar)\b(?!.*\bin (?:\w+ ){0,2}?iraq\b)|في (?:الكويت|سوريا|الأردن|لبنان|إيران|اليمن)", re.I)
_M = r"(?:" + _MILITIA.pattern + r")"
# The words between a group and its act. "US strikes the group after the Kuwait attack" is not its attack.
_GAP = r"(?:\s+(?!(?:after|over|following|amid|as|while|when|if|despite)\b|بعد|إثر)\S+)"
_PASSIVE = r"(?!\s+(?:in|by|near|during|at|when)\b)"
_DOES = r"(?:claims?|claimed|says? it|says?|said|asserts?|attacks?|kills?|launch\w*|fires?|strikes?|hits?|targets?|bombs?|ambush\w*|shells?|sends?|sent|opens?|opened|assassinate[sd]|(?:attacked|killed|fired|struck|targeted|bombed)" + _PASSIVE + r")"
_DOES_AR = r"(?:تتبن\w*|تبن\w*|تعلن|تستهدف|استهدف\w*|تقصف|قصف(?:ت|نا)|تهاجم|هاجم(?:ت|نا)|تقتل|قتلت|تضرب|ضربت|تطلق|أطلق(?:ت|نا)|نفذت|ترسل|أرسلت|(?:ت|ي)فتح(?:ون)?|يطلقون|يهاجمون|يستهدفون|يقصفون|يقتلون|(?:ت|ي)غتال)"
_BY_M = re.compile(_M + r"(?:['\u2019]s)?" + _GAP + r"{0,3}?\s+" + _DOES + r"\b|\b(?:by|blamed on|claimed by)\s+(?:(?!" + _HITS + r"\b)\S+\s+){0,3}?" + _M
                   + r"|" + _M + r"[\"\u00bb:]*" + _GAP + r"{0,3}?\s+" + _DOES_AR + r"|(?:تتبن\w*|تبن\w*|تعلن)\s+(?:\S+\s+){0,2}?(?:كتائب|عصائب|فصائل)|(?:هجوم|قصف|بنيران|أطلقتها?|نفذتها?|شنتها?|أرسلتها)\s+(?:\S+\s+){0,2}?(?:كتائب|عصائب|ميليشيا|مليشيا|فصائل)", re.I)
# "Says the attack was not its work" is a denial. "Claims it destroyed a radar" and "claims damage to" are claims of an attack.
_NOT_US = re.compile(_M + r"(?:\s+\S+){0,3}?\s+(?:says?|said|insists?|claims?|claimed)\b[^.;]{0,60}?(?:\b(?:was|were|is|did|had|has|have)(?:\s+not|n['\u2019]t)\b|\bnot (?:its|their)\b|\bnot (?:carried out|launched|done|made) by\b|\bnothing to do with\b|\bno (?:part|role|hand) in\b)"
                     r"|" + _M + r"[\"\u00bb:]*(?:\s+\S+){0,8}?\s+(?:لم (?:نهاجم|نستهدف|نقصف|نطلق|تهاجم|تستهدف|تقصف|تطلق|ننفذ|تنفذ)|ليس(?:ت)? من (?:عمل|فعل|تنفيذ)\S*|لا صلة ل\S+)", re.I)
_CLAIMS_HIT = re.compile(_M + r"(?:\s+\S+){0,2}?\s+(?:claims?|claimed|says?|said|boasts?)\s+(?:(?:that\s+)?(?:it|they|its \w+)\s+(?:has\s+|have\s+)?(?:destroyed|hit|struck|damaged|targeted|attacked|killed|wounded|bombed)|(?:to have (?:destroyed|hit|struck|damaged|targeted|attacked|killed|wounded|bombed)|(?:of )?(?:destroying|hitting|striking|damaging|targeting|attacking|bombing))|(?:damage|destruction|hits?|casualties)\s+(?:to|at|on|of|among))\b"
                         r"|" + _M + r"[\"\u00bb:]*(?:\s+\S+){0,2}?\s+(?:تعلن|أعلنت|تتبنى|تبنت)\s+(?:تدمير|إصابة|استهداف|ضرب|قصف)", re.I)
_ACCUSED = re.compile(r"\b(?:accuse[sd]?|blame[sd]?)\s+(?:(?!of\b|for\b|" + _HITS + r"\b)\S+\s+){0,3}?" + _M + r"|(?:(?:ت|ي)تهم|اتهمت?|(?:ت|ي)حمل)\s+(?:\S+\s+){0,1}?" + _M, re.I)
# The militia must be the one who takes the building: the army also storms and seizes.
_TAKER = re.compile(_M + _GAP + r"{0,3}?\s+" + _TAKES + r"\b(?!\s+by\b)|\b" + _TAKES + r"\s+(?:\w+\s+)?by\s+(?:\S+\s+){0,2}?" + _M + r"|" + _M + r"[\"\u00bb]?" + _GAP + r"{0,3}?\s+" + _TAKES_AR + r"|(?:من قبل|على يد|على أيدي)\s+(?:\S+\s+){0,2}?" + _M, re.I)
_BY_TAKER = _rx(r"\bby\b", r"من قبل|على يد|على أيدي")
_CONTRACT = _rx(r"\bcontracts?\b|\bprivate\b|\bfirms?\b|\bhand(?:s|ed)? over\b|\bhandover\b", r"عقد|شركة|تسليم")
_STATE_HITS = re.compile(r"\b(?:iraq|iraqi (?:\w+ ){0,2}?(?:army|forces?|troops|soldiers|police|jets|military)|baghdad)\s+(?:\S+\s+){0,1}?(?:shell(?:s|ed)|fir(?:es?|ed) (?:on|at)|raid(?:s|ed)?|storm(?:s|ed)?|(?:(?<=army )|(?<=forces ))(?:attack(?:s|ed)?|strikes?(?! deal)|struck)|bomb(?:s|ed)?|sends? drones against)\s+(?:\S+\s+){0,3}?" + _M
                         + r"|(?:الجيش العراقي|القوات (?:العراقية|الأمنية)|قوات الأمن|مكافحة الإرهاب)\s+(?:\S+\s+){0,1}?(?:" + _HITS_AR + r"|(?:ت|ي)قتحم|(?:ت|ي)داهم)\s+(?:\S+\s+){0,3}?" + _M, re.I)
_WORDS_ONLY = _rx(r"\battack(?:s|ed)? (?:the |iraqi |iraq's )*(?:pm|prime minister|president|premier|us|u\.s\.|critics|rivals|media|position)\b|\bat (?:the )?un\b")
_POLITICS = _rx(r"\b(?:over|on|about) (?:the |a |new |state )*(?:budget|pay|salar\w+|laws?|bills?|seats?|posts?|jobs?|contracts?|revenues?|reforms?|integration|funding|vote|election\w*|cabinet)\b|\b(?:legal|political|court|budget|verbal|electoral) (?:battle|fight|clash)|\bwar of words\b|\bwildfires?\b",
                r"الموازنة|الرواتب|قانون|الانتخابات|مقاعد|حقائب|سياسي\w*")
_ISRAELI_PLACE = _rx(r"\bisraeli (?:border|town|city|base|port|airport|territory|soil|settlement)\b")
_BACKGROUND = _rx(r"\b(?:after|amid|despite|following)\s+(?:\S+\s+){0,3}?(?:threats?|warnings?)\b", r"(?:بعد|رغم|وسط)\s+(?:\S+\s+){0,1}?(?:تهديد\w*|تحذير\w*)")
_STOPPED = _rx(r"\bintercept\w*\b")
_DOWNED = _rx(r"\b(?:shoots?|shot|brings?|brought) down\b|\bdowns\b|\bcrash\w*", r"يسقط (?:طائرة|مسيرة)|تسقط (?:طائرة|مسيرة)|إسقاط|تحطم")
_F = r"(?:u\.?s\.?(?!\w)|americans?|pentagon|centcom|israeli?|iranian?|iran|irgc|turkish|turkey|t[uü]rkiye|foreign)"
_BY_F = re.compile(r"(?<!\w)" + _F + r"(?:['\u2019]s)?\s+(?:\w+\s+){0,2}?(?:air ?strikes?|strikes?|struck|drones?|missiles?|(?:jets|warplanes|aircraft|helicopters?|gunships?|artillery) (?:hits?|strikes?|struck|bombs?|bombed|pounds?|pounded|attacks?|targets?|shells?|shelled|kills?|destroys?)|warplanes|bombs?|bombed|attacks?|raids?|shells|shelled)\b|\b(?:kill\w*|hits?|destroy\w*)\b[^.]{0,60}\bu\.?s\.? (?:blamed|accused|suspected)\b|\b(?:strikes?|struck|attack|airstrikes?)\b[^.]{0,40}\b(?:by|blamed on)\s+(?:the\s+)?" + _F
                   + r"|(?:ضربة|ضربات|غارة|غارات|قصف|هجوم)\s+(?:\S+\s+){0,1}?(?:أمريكي\w*|أميركي\w*|إسرائيلي\w*|اسرائيلي\w*|تركي\w*|إيراني\w*)|(?:الجيش|(?:ال)?طيران|القيادة المركزية) (?:ال)?(?:أمريكي|أميركي|إسرائيلي|تركي)\w*\s+(?:\S+\s+){0,2}?(?:نفذ|يقصف|يستهدف|قصف|استهدف)|البنتاغون\s+(?:\S+\s+){0,2}?(?:تنفيذ|نفذ|ضرب|قصف)\w*|" + _WEAPON_AR + r"\s+(?:\S+\s+){0,1}?(?:أمريكي|أميركي|إسرائيلي|اسرائيلي|تركي|إيراني)\w*|(?:تركيا|إيران|إسرائيل|اسرائيل|أمريكا|أميركا|واشنطن)\s+(?:\S+\s+){0,1}?(?:" + _HITS_AR + r"|" + _SENDS_AR + r")", re.I)
# "Israel targets a militia base": the verb is weak, so a military target must follow it.
_HIT_BY_STATE = re.compile(r"(?<!\w)(?:u\.?s\.?|america|israel|iran|turkey|t[uü]rkiye|irgc|idf|centcom)(?:['\u2019]s)?\s+(?:military\s+|army\s+|forces\s+|troops\s+)?(?:hits?|targets?|attacks?|kills?|bombs?|raids?|destroys?)\s+(?:\S+\s+){0,4}?"
                           r"(?:bases?|headquarters|depots?|camps?|commanders?|convoys?|vehicles?|cars?|sites?|positions?|fighters|warehouses?|militi\w+|militants)\b(?!.*\b(?:visa|sanctions?|funding|financ\w+|reward|economic|asset)\b)"
                           r"|(?:الجيش|الطيران|القوات)\s+(?:الأمريكي|الأميركي|الإسرائيلي|التركي|الإيراني)\w*\s+(?:\S+\s+){0,1}?" + _HITS_AR, re.I)
_SITE_OF_F = re.compile(r"\b(?:on|against|at|targets?|targeted|hits?|struck|near)\s+(?:an?\s+|the\s+)?u\.?s\.?\s+(?:base|embassy|consulate|troops|forces|diplomatic)", re.I)
_SPEAKS = re.compile(_M + r"[\"\u00bb]?(?:['\u2019]s)?(?:\s+\S+){0,5}?\s+(?:threat\w*|warn\w*|vow\w*|orders?|gives?|issues?|ultimatum|evacuat\w+)\b|\b(?:after|over|following|amid|to)\s+(?:\S+\s+){0,3}?" + _M + r"(?:\s+\S+){0,3}?\s+(?:threat\w*|warning\w*|ultimatum)"
                     r"|(?:" + _MILITIA.pattern + r")[\"\u00bb]?(?:\s+\S+){0,3}?\s+(?:تهدد|هددت|تتوعد|توعدت|تحذر|حذرت|تمهل)|(?:تهديد\w*|تحذير\w*|إنذار)\s+(?:\S+\s+){0,2}?(?:كتائب|عصائب|فصائل|الكتائب)", re.I)


def _by_militia(h):
    return bool(_BY_M.search(h))


def _by_foreign(h):
    return bool(_BY_F.search(_SITE_OF_F.sub(' ', h)) or _HIT_BY_STATE.search(h))


# In "US strikes a militia" and "militia fighters killed as the US strikes", the militia is the target.
_M_HITS = re.compile(_M + _GAP + r"{0,3}?\s+(?:fires?|fired|attacks?|launch\w*|shells?|strikes?|hits|targets?|bombs?|rockets?|claims?)\b", re.I)
_FACTION_SAYS = re.compile(r"(?:" + _M + r"|" + _NOT_STATE.pattern + r")(?:\s+(?!without\b)[^\s,;:]+){0,3}?(?:\s+(?:says?|said|claims?|claimed|insists?)\b|\s*:)", re.I)


def _militia_attacks(h):
    """A militia is the attacker, and not the target of a foreign strike."""
    if not _by_militia(h) or not _by_foreign(h):
        return _by_militia(h)
    hits, foreign = _M_HITS.search(h), _BY_F.search(_SITE_OF_F.sub(' ', h)) or _HIT_BY_STATE.search(h)
    return bool(hits) and hits.start() < foreign.start()


def _militia_speaks(h):
    return bool(_SPEAKS.search(h) or re.search(r"\b(?:group|militia) (?:issues|threat)\w*", h, re.I))


# ── Reading a week of headlines ─────────────────────────────────────────
def _ts(v):
    try:
        t = datetime.fromisoformat(str(v).replace('Z', '+00:00'))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def read(articles, now=None):
    """{kind: [reports]}, plus 'refused' and 'approved' reports of a strike. One bad article is skipped."""
    now = now or datetime.now(timezone.utc)
    got, seen = {k: [] for k in KINDS + ('refused', 'approved', 'militias', 'harm', 'answers', 'iran_hits')}, set()
    for a in articles or []:
        try:
            if not isinstance(a, dict) or _sf._redated(a):
                continue
            head = _ER.headline_of(a).strip()
            outlet = _sf._outlet_name(a)
            if not head or not outlet or outlet == 'unknown' or _SOCIAL.search(outlet) or _SOCIAL.search(str(a.get('source') or '')):
                continue
            when = _sf._when(a, now)
            if when is None or when < now - timedelta(days=KEEP_DAYS) or when > now + timedelta(days=1):
                continue
            key = (re.sub(r'\W+', '', head.lower())[:90], outlet.lower())
            if key in seen:
                continue
            seen.add(key)
            row = {'title': head[:160], 'outlet': outlet, 'url': _sf._safe_url(str(a.get('url') or '').strip()), 'when': min(when, now)}
            if _NAMED_MILITIA.search(head) and not _OLD.search(head):
                got['militias'].append(row)
            kind = classify(head)
            if kind == 'abroad':
                row = dict(row, targets=targets_of(head) or ['other'], us=bool(_US_SITE.search(head)))
            if kind:
                got[kind].append(row)
            for place in PLACES:                      # what the target country reports
                if harm_in(head, place):
                    got['harm'].append(dict(row, place=place, named=kind == 'abroad'))
                if answer_of(head, place):
                    got['answers'].append(dict(row, place=place))
                if iran_hits(head, place):
                    got['iran_hits'].append(dict(row, place=place, us=bool(_US_SITE.search(head))))
            if kind == 'strike' and _refused(head):
                got['refused'].append(row)
            elif _approved(head) and _AIR.search(head) and _FOREIGN.search(head) and _IRAQ.search(head) and not _OLD.search(head) and not _MAYBE.search(head):
                got['approved'].append(row)
        except Exception:
            continue
    return got


def _quote_order(i):
    return (not i['url'], not _LATIN.match(i['title']), not _KNOWN.search(i['outlet']), -i['when'].timestamp())


def _backed(rows):
    """The newest report that a second outlet confirms, or None."""
    rows = sorted(rows, key=lambda r: r['when'], reverse=True)
    for r in rows:
        near = {r['outlet'].lower(): r}
        for o in rows:
            if abs(o['when'] - r['when']) <= timedelta(days=SAME_EVENT_DAYS):
                near.setdefault(o['outlet'].lower(), o)
        if len(near) >= 2:
            pool = sorted(near.values(), key=_quote_order)
            return {'last': r['when'], 'first': min(i['when'] for i in near.values()), 'outlets': len(near), 'item': {k: pool[0][k] for k in ('title', 'outlet', 'url')},
                    'items': [dict({k: i[k] for k in ('title', 'outlet', 'url')}, published=i['when'].isoformat()) for i in pool[:4]]}
    return None


def launches(got):
    """Attacks from Iraq on other countries, one per target, with the reports that back each one.
    One outlet lights a line (L2). Two outlets make it an event (L3), and two outlets that
    report damage, injuries or deaths make it L4."""
    out = []
    for place in list(PLACES) + ['other']:
        rows = [r for r in got['abroad'] if place in r['targets']]
        if not rows:
            continue
        first = min(r['when'] for r in rows)
        hurt = [r for r in got['harm'] if r['place'] == place and (r['named'] or first - HARM_NEAR[0] <= r['when'] <= first + HARM_NEAR[1])]
        harm = _backed(hurt) if any(r['named'] for r in hurt) else None
        hit = _backed(rows)
        newest = min(rows, key=_quote_order)
        one = {k: newest[k] for k in ('title', 'outlet', 'url')}
        base = hit or {'last': newest['when'], 'outlets': 1, 'item': one, 'items': [dict(one, published=newest['when'].isoformat())]}
        answer = min((r for r in got['answers'] if r['place'] == place and r['when'] >= first - timedelta(hours=12)), key=_quote_order, default=None)
        out.append(dict(base, place=place, us=any(r['us'] for r in rows), since=first, level=2 if not hit else HARM_LEVEL if harm else LEVEL_OF['abroad'],
                        harm=harm['item'] if hit and harm else None, answer={k: answer[k] for k in ('title', 'outlet', 'url')} if answer else None))
    return sorted(out, key=lambda e: (-e['level'], -e['last'].timestamp()))


def _iran_attack(rows):
    """Iran's own attacks on one country. They light that country's lines and never touch Iraq's level."""
    if not rows:
        return None
    hit, newest = _backed(rows), max(rows, key=lambda r: r['when'])
    one = {k: newest[k] for k in ('title', 'outlet', 'url')}
    base = hit or {'last': newest['when'], 'outlets': 1, 'item': one, 'items': [dict(one, published=newest['when'].isoformat())]}
    harm = _backed([r for r in rows if _HARM.search(_NO_HARM.sub(' ', r['title'])) and not _OWN_CLAIM.search(r['title'])]) if hit else None
    return dict(base, last=base['last'].isoformat(), us=any(r['us'] for r in rows), harm=harm['item'] if harm else None, level=2 if not hit else HARM_LEVEL if harm else 3)


def _merge_launches(kept, fresh, now):
    """This scan's attacks, plus the confirmed ones of the last seven days that this scan did not see."""
    by = {}
    for e in kept if isinstance(kept, list) else []:
        if isinstance(e, dict) and e.get('place') and _ts(e.get('last')) and now - _ts(e['last']) <= timedelta(days=KEEP_DAYS) and e.get('level', 0) >= 3:
            by[e['place']] = e
    for e in fresh:
        old = by.get(e['place']) or {}
        if old and e['level'] < 3:
            continue
        row = dict(e, last=e['last'].isoformat(), since=min(e['since'].isoformat(), old.get('since') or e['since'].isoformat()))
        if old:
            row.update(last=max(row['last'], old['last']), level=max(row['level'], old['level']), us=row['us'] or bool(old.get('us')), harm=row['harm'] or old.get('harm'), answer=row['answer'] or old.get('answer'))
        by[e['place']] = row
    return sorted(by.values(), key=lambda e: -e['level'])


def _day(t):
    return '%s %d' % (t.strftime('%B'), t.day)


def _level(kind, row):
    if kind == 'abroad' and row.get('harm'):
        return HARM_LEVEL
    return STRIKE_UNSAID_LEVEL if kind == 'strike' and not row.get('refused') else LEVEL_OF[kind]


def _say(kind, row):
    if kind == 'abroad':
        return (SAY_HARM if row.get('harm') else SAY[kind]).replace('another country', PLACE_NAMES.get(row.get('place'), 'another country'))
    if kind != 'strike':
        return SAY[kind]
    say = SAY_NO.get(row['refused'], SAY['strike']) if row.get('refused') else SAY_UNSAID
    day, last = _ts(row.get('day')), _ts(row.get('last'))
    if not day or not last or last - day > timedelta(days=DATE_DAYS):
        return say
    return say.replace('hit Iraq', 'hit Iraq on %s' % _day(day + timedelta(hours=3)), 1)       # the day in Iraq


def state(articles, redis_get, redis_set, now=None, lanes=0):
    """{'level', 'reason', 'info'}: Iraq's level by the agreed rules. `lanes` is what the tracker's own lanes read."""
    now = now or datetime.now(timezone.utc)
    rests = 'Iraq rests at L2, because %s.' % REST
    info = {'version': __version__, 'resting_level': RESTING_LEVEL, 'floor': RESTING_LEVEL, 'trigger': '', 'since': None, 'until': None, 'events': [], 'launches': [], 'iran_hits': {}, 'item': None,
            'quiet_days': 0, 'quiet_days_needed': QUIET_DAYS, 'line': rests}
    try:
        record = redis_get(KEY)
        record = record if isinstance(record, dict) else {}
        got = read(articles, now)
        fresh = {k: _backed(got[k]) for k in KINDS}
        away = _merge_launches(record.get('launches') if record.get('version') == __version__ else None, launches(got), now)
        backed = [e for e in away if e['level'] >= 3]
        fresh['abroad'] = dict({k: backed[0][k] for k in ('outlets', 'item', 'items')}, last=max(_ts(e['last']) for e in backed), first=min(_ts(e['since']) for e in backed)) if backed else None
        refused, approved = _backed(got['refused']), _backed(got['approved'])
        if approved and not refused:
            fresh['strike'] = None                       # Baghdad agreed: that is support
        if fresh['strike'] and refused:                  # quote the reports that show Baghdad's "no"
            fresh['strike'].update(item=refused['item'], items=(refused['items'] + [i for i in fresh['strike']['items'] if i not in refused['items']])[:4])
        same = record.get('version') == __version__      # after a change of the rules, the week is read again from the start
        kept = record.get('events') if same and isinstance(record.get('events'), dict) else {}
        live = {}
        for k in KINDS:
            row, hit = kept.get(k) if isinstance(kept.get(k), dict) else None, fresh[k]
            if row and (_ts(row.get('last')) is None or now - _ts(row['last']) > timedelta(days=KEEP_DAYS) or (k == 'strike' and approved and not refused)):
                row = None
            if row and k == 'strike':                # a record of Dec 27 holds True and no day
                row = dict(row, refused=row['refused'] if row.get('refused') in NO_ORDER else 'condemned' if row.get('refused') else False, day=row.get('day', row.get('since')))
            old = row or {}
            if hit:
                when = max([hit['last']] + ([_ts(row['last'])] if row else []))
                row = {'since': min([hit.get('first', hit['last']).isoformat()] + ([row['since']] if row and row.get('since') else [])), 'last': when.isoformat(), 'item': hit['item'], 'items': hit['items'], 'outlets': hit['outlets'],
                       'refused': False, 'harm': backed[0]['harm'] if k == 'abroad' and backed else None, 'place': backed[0]['place'] if k == 'abroad' and backed else None}
                if k == 'strike':                    # what Baghdad said, and the day: words for the page, not the level
                    no = [x for x in (_no_of(got['refused']) if refused else None, old.get('refused')) if x]
                    row.update(refused=min(no, key=NO_ORDER.index) if no else False,
                               day=old.get('day') if old else _first_day(got['strike'], hit['last'], now))
            if row:
                live[k] = row
        rows = sorted(live.items(), key=lambda kv: (-_level(*kv), -_ts(kv[1]['last']).timestamp()))
        info['militia_story'] = max(got['militias'], key=lambda i: i['when'], default=None)
        if info['militia_story']:
            info['militia_story'] = {k: info['militia_story'][k] for k in ('title', 'outlet', 'url')}
        info['launches'] = away
        info['iran_hits'] = {p: e for p, e in ((p, _iran_attack([r for r in got['iran_hits'] if r['place'] == p])) for p in PLACES) if e}
        info['events'] = [dict(row, id=k, level=_level(k, row), say=_say(k, row)) for k, row in rows]

        last_event, last_scan = _ts(record.get('last_event')), _ts(record.get('last_scan'))
        if live or lanes >= 3:
            last_event = max([_ts(r['last']) for r in live.values()] + ([now] if lanes >= 3 else []) + ([last_event] if last_event else []))
        quiet_from = max(t for t in (last_event, _ts(record.get('quiet_from')), None if last_scan and now - last_scan <= timedelta(hours=GAP_HOURS) else now) if t)
        new = {'events': live, 'launches': backed, 'last_scan': now.isoformat(), 'quiet_from': quiet_from.isoformat(), 'version': __version__}
        if last_event:
            new['last_event'] = last_event.isoformat()
        saved = redis_set(KEY, new, ttl=RECORD_TTL_SECONDS)

        if rows:
            k, row = rows[0]
            level, say, until = _level(k, row), _say(k, row), _ts(row['last']) + timedelta(days=KEEP_DAYS)
            say = '%s, and %d outlets report it: "%s" (%s)' % (say, row['outlets'], row['item']['title'], row['item']['outlet'])
            info.update(ripple=RIPPLE[k], floor=level, trigger=k, since=row['since'], until=until.isoformat(), outlets=row['outlets'], item=row['item'],
                        line='The newest report is from %s. L%d stays until seven days pass with no new report of it.' % (_day(_ts(row['last'])), level))
            return {'level': level, 'reason': say, 'info': info}
        info['quiet_days'] = days = max(0, int((now - quiet_from).total_seconds() // 86400))
        if days >= QUIET_DAYS and saved is not False:
            info.update(floor=1, line='Iraq is at L1, because %d days passed with no attack, standoff or threat that two outlets confirm.' % days)
            return {'level': 1, 'reason': '%d days passed with no attack, standoff or threat that two outlets confirm' % days, 'info': info}
        return {'level': RESTING_LEVEL, 'reason': REST, 'info': info}
    except Exception as e:
        print('[Iraq Hold] failed closed at L%d: %s' % (RESTING_LEVEL, str(e)[:120]))
        info.update(floor=RESTING_LEVEL, trigger='', events=[], item=None, line=rests)
        return {'level': RESTING_LEVEL, 'reason': REST, 'info': info}


IRAN_LEVEL = {'takeover': 5, 'fighting': 5, 'abroad': 3, 'militia': 4, 'clash': 4, 'standoff': 3, 'threat': 3}
IRAN_PLAIN = {
    'takeover': 'Iran-backed militias overran a state building or an embassy in Iraq.',
    'fighting': 'Iran-backed militias and the Iraqi state are fighting in several cities.',
    'abroad':   'Iran-backed militias in Iraq are attacking targets abroad.',
    'militia':  'Iran-backed militias are carrying out deadly attacks in Iraq.',
    'clash':    'Iran-backed militias and Iraqi forces are in deadly clashes.',
    'standoff': 'Iran-backed militias and the Iraqi state are in a standoff.',
    'threat':   'Iran-backed militias in Iraq are threatening named targets.',
}


def iran_line(info, militia_story=None, before=None, now=None):
    """The line from Iran to Iraq on the Iran wheel. It reads only what the Iran-backed militias
    do. A foreign strike sets Iraq's level but never this line, and the line lifts no country."""
    now = now or datetime.now(timezone.utc)
    rank = lambda e: e.get('level') or 3 if e['id'] == 'abroad' else IRAN_LEVEL[e['id']]
    acts = sorted((e for e in (info or {}).get('events') or [] if e.get('id') in IRAN_LEVEL), key=lambda e: (-rank(e), e['id'] != 'abroad'))     # an attack abroad first: it shows the most of Iran's hand
    single = next(iter((info or {}).get('launches') or []), None)       # one outlet lights the line, two set a level
    out = {'ts': now.isoformat(), 'hub': 'iran', 'country': 'iraq', 'spoke': 'iraq', 'node_class': 'proxy', 'relationship': 'proxy', 'track': 'pressure',
           'why': 'Iran backs these militias, and coordination is the standing assumption. Their acts bring Iraq, its neighbors and US sites into Iran\u2019s conflicts.', 'source': 'iraq_hold ' + __version__}
    if acts:
        top, level = acts[0], rank(acts[0])
        out.update(level=level, items=top['outlets'], plain=IRAN_PLAIN[top['id']], signal_url=top['item']['url'], top_signal='Iraq: "%s" (%s)' % (top['item']['title'], top['item']['outlet']),
                   evidence=[{k: i.get(k, '') for k in ('title', 'outlet', 'url', 'published')} for i in top.get('items') or []])
    elif single:
        level = 2
        out.update(level=2, items=1, plain='One outlet reports an attack from Iraq on another country.', signal_url=single['item']['url'], top_signal='Iraq: "%s" (%s)' % (single['item']['title'], single['item']['outlet']), evidence=single['items'])
    else:
        level, item = (1 if militia_story else 0), militia_story or {}
        out.update(level=level, items=level, plain='', signal_url=item.get('url', ''), evidence=[],
                   top_signal='Iraq: "%s" (%s)' % (item['title'], item['outlet']) if item else 'No report on Iran-backed militias in Iraq reached the scan this time.')
    was = before.get('level') if isinstance(before, dict) else None
    out['trajectory'] = {'direction': 'holding' if not isinstance(was, (int, float)) or was == level else 'expanding' if level > was else 'contracting',
                         'level': level, 'confidence': 'corroborated' if acts else 'reported' if militia_story or single else 'no_evidence'}
    return out


def names_israel(info):
    """True when two outlets report an attack from Iraq on Israel."""
    return any(e.get('place') == 'israel' and e.get('level', 0) >= 3 for e in (info or {}).get('launches') or [])


def country_level(hold_level, lanes):
    """The hold sets the level. The tracker's lanes can lift it to L3, never to L4: a small
    ISIS attack stops there. Lanes below L3 are ordinary news and do not undo L1."""
    return max(int(hold_level or 0), min(int(lanes or 0), LANES_MAX) if int(lanes or 0) >= 3 else 0)
