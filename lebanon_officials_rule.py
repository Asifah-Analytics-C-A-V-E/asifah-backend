"""
lebanon_officials_rule.py -- attacks on senior officials in Lebanon. No network, no storage.

THE RULE (agreed Dec 28 2026). Two news outlets for each.
  L5  a senior official is killed on purpose.
  L4  an attempt on a senior official fails, or the Lebanese state confirms a plot.
  A weapons store, seized explosives or a site closed to the state changes nothing by itself
  (lebanon_weapons_watch.py tells of those).

WHO COUNTS, by title and not only by name
  - The president, the speaker, the prime minister, ministers, members of parliament.
  - The army commander and the heads of the security services.
  - Senior judges: the title must say so (top prosecutor, military judge, head of a court).
  - Foreign ambassadors posted to Lebanon, of any country.
  - The UN Special Coordinator for Lebanon (UNSCOL). This post stays.
  - The commander of UNIFIL, for as long as there is one. UNIFIL's mandate ends on Dec 31 2026
    and it leaves during 2027. No date is needed here: when the post is gone, no news names it.
  Not in the rule: former officials, party leaders with no seat or office, Hizballah commanders,
  Lebanon's ambassadors in other countries, ambassadors in other countries, bodyguards and family.

WHAT DOES NOT COUNT
  - A natural death, an illness or an accident.
  - A rumor, a warning, a threat, a question or a denial.
  - A plot that only an unnamed source, one party or another country speaks of. The page says
    that it waits for the state.
  - Old stories: Hariri, the tribunal, anniversaries, court cases about earlier killings.
  - Sharp words: "attacks the minister over the budget" is not an attack.
  - An attack on an embassy, an office or a home with no attempt on the person.
  - Peacekeepers and patrols: the UNIFIL rules in rhetoric_tracker.py read those.

WHOSE DATE
  Google News can give an old killing a new date. A killing needs two outlets with their own link
  and date, the same as an invasion. An attempt or a plot needs one.

WHEN IT COMES DOWN
  Seven days after the last report that the event happened. Reports about a funeral, a trial or an
  inquiry do not renew it, so the level does not stay up for as long as people write about it.
  Then Lebanon goes back to what its other news says, and never below L3 while the war goes on.

HOW A HEADLINE IS READ
  In clauses, English and Arabic. The official must be the one who is hit: "PM condemns killing
  of soldier" names an official and is not this rule.

read(headline, ...) and state(week_ev, l5, now) are pure; tests/test_lebanon_officials_rule.py runs them.
"""
import re
from datetime import datetime, timezone

import lebanon_l5_rule as _L5
import lebanon_weapons_watch as _ARMS

__version__ = '1.0.0'
KILLED, ATTEMPT, PLOT = 'official:killed', 'official:attempt', 'official:plot'
PLOT_CLAIM = 'official:plot_claim'
LEVELS = {KILLED: 5, ATTEMPT: 4, PLOT: 4, PLOT_CLAIM: 3}
_OWN_LINKS = {KILLED: 2, ATTEMPT: 1, PLOT: 1}


def _rx(*p):
    return re.compile('|'.join(p), re.I)


# ── Who is an official ──────────────────────────────────────────────────
_ABROAD = (r"(?:israel|syria|iran|iraq|u\.?s\.?a?|united states|america|france|britain|uk|germany|italy|spain|russia|china|turkey|t[uü]rkiye|egypt|jordan|saudi arabia|qatar|kuwait|the uae|cyprus|greece|yemen|libya|tunisia|"
           r"algeria|morocco|sudan|pakistan|ukraine|india|washington|paris|london|moscow|tehran|damascus|baghdad|cairo|amman|riyadh|doha|ankara|berlin|rome|madrid|nicosia|athens|tunis|algiers|brussels|geneva|new york|the un\b|the united nations|"
           r"venezuela|haiti|colombia|mexico|nigeria|somalia|mali|serbia|slovakia|poland|japan|korea|ecuador)")
_ADJ = (r"(?:israeli|syrian|iranian|iraqi|u\.?s\.?|american|french|british|german|italian|spanish|russian|chinese|turkish|egyptian|jordanian|saudi|qatari|kuwaiti|emirati|cypriot|greek|yemeni|libyan|tunisian|algerian|moroccan|sudanese|"
        r"pakistani|ukrainian|indian|palestinian|dutch|belgian|swiss|swedish|norwegian|danish|austrian|polish|czech|hungarian|romanian|bulgarian|japanese|south korean|korean|canadian|australian|brazilian|argentin\w+|mexican|armenian|irish|"
        r"portuguese|finnish|serbian|venezuelan|colombian|haitian|nigerian|somali|slovak|eu|european(?: union)?|vatican|papal|foreign|arab|western|gulf|omani|bahraini)")
_FAR = r"(?:israel|syria|iran|iraq|france|britain|germany|italy|russia|china|turkey|egypt|jordan|qatar|kuwait|cyprus|yemen|libya|tunisia|algeria|pakistan|ukraine|india|america|haiti|colombia|slovakia)(?:'s|’s)"
_NAMES = r"(?:joseph aoun|president aoun|nawaf salam|pm salam|nabih berri|speaker berri|rodolphe haykal|general haykal|aoun(?=\s+and\s+salam)|salam(?=\s+and\s+aoun))"
_SEC = r"(?:general security|state security|internal security forces|internal security|isf|army intelligence|military intelligence|information branch|judicial police)"
_HEAD_OF = r"(?:head|chief|director(?:[ -]general)?|commander|boss)"
_STATE_EN = (r"(?:(?:the\s+)?(?:lebanese\s+|lebanon(?:'s|’s)?\s+)?(?:president|(?:parliament\s+|house\s+)?speaker|prime minister|premier|pm|"
             r"(?:(?:caretaker|foreign|interior|defen[cs]e|justice|finance|health|energy|economy|information|labou?r|education|culture|environment|agriculture|industry|displaced|social affairs|telecoms?|public works|cabinet|deputy prime|state|youth(?: and sports)?|tourism|administrative development)\s+)*minister|"
             r"mp|lawmaker|member of parliament|army (?:chief|commander)|commander of the (?:lebanese )?army|" + _SEC + r"\s+" + _HEAD_OF + r"|" + _HEAD_OF + r"\s+of\s+(?:the\s+)?(?:lebanese\s+|lebanon(?:'s|’s)\s+)?" + _SEC +
             r"|(?:top|senior|chief|state|public|general|military|lead|supreme court|cassation)\s+(?:lebanese\s+)?(?:public\s+)?(?:prosecutor|judge|magistrate)|chief justice|(?:investigating|investigative)\s+judge|judge (?:tarek )?bitar|judge (?:claude )?ghanem"
             r"|head of the (?:judicial council|higher judicial council|military court|constitutional council|state council))|" + _NAMES + r")")
_AMB_EN = (r"(?:(?:the\s+)?(?:" + _ADJ + r"\s+)?(?:ambassador|apostolic nuncio|nuncio|envoy(?=\s+(?:to|in)\s+(?:lebanon|beirut)))(?:\s+(?:to|in)\s+(?:lebanon|beirut))?|" + _FAR + r"\s+(?:ambassador|nuncio)|vatican(?:'s|’s)?\s+(?:ambassador|nuncio)|(?:ambassador\s+)?michel issa)")
_UN_EN = (r"(?:(?:the\s+)?(?:un|united nations|u\.n\.)\s+special coordinator(?:\s+for\s+lebanon)?|special coordinator for lebanon|unscol (?:chief|head|coordinator)|(?:un|u\.n\.)\s+(?:envoy|coordinator)\s+(?:to|for|in)\s+lebanon|(?:jeanine )?hennis[- ]plasschaert|"
          r"unifil(?:'s|’s)?\s+(?:force\s+)?(?:commander|chief|head)|(?:commander|head|chief) of unifil)")
_WHO_EN = r"(?P<who>" + _STATE_EN + r"|" + _AMB_EN + r"|" + _UN_EN + r")"
# A name after the title: "minister Joe Raggi", "MP from Zahle", never a verb or another person.
_GAP = (r"(?:,?\s+(?!(?:and|or|as|after|amid|over|on|at|with|who|that|whose|says?|said|told|tells|vow\w*|urge\w*|call\w*|meet\w*|visit\w*|condemn\w*|mourn\w*|den(?:y|ies|ied)|warn\w*|slam\w*|blame\w*|announce\w*|confirm\w*|order\w*|"
        r"bodyguards?|guards?|aides?|advis\w+|driver|sons?|daughter|brothers?|wife|cousin|nephew|relatives?|family|office|home|house|residence|supporters?|staff|bill|party|bloc|deputy|\w+ing|\w+(?<!\bs)es|killed|assassinated|survive\w*|escape\w*|unhurt|soldiers?|people|civilians?|hezbollah|israel\w*)\b)"
        r"[\w'’.-]+){0,4}?")
_POSS = r"(?!(?:'s|’s))"
_KILL = r"(?:assassinated|killed|shot dead|gunned down|murdered|slain|shot and killed|fatally shot|blown up|stabbed to death|dies? (?:in|after) (?:an? )?(?:\w+ )?(?:attack|bombing|blast|explosion|shooting|ambush|assassination|strike|airstrike)|dead (?:in|after) (?:an? )?(?:\w+ )?(?:attack|bombing|blast|explosion|shooting|ambush|strike)|dead after (?:gunmen|gunfire|shots|a? ?bomb|attackers)|dies? (?:of|from) (?:gunshot |his |her |bullet )?wounds|died (?:of|from) (?:gunshot |his |her |bullet )?wounds)"
_KILLED_EN = _rx(
    r"(?<![\w'’])" + _WHO_EN + _POSS + _GAP + r",?\s+(?:(?:is|was|has been|been|reportedly|among(?: those)?|and \w+ others?|and (?:two|three|four|five|several) \w+)\s+){0,3}" + _KILL + r"\b",
    r"\b(?:kills?|assassinates?|claims? (?:the )?life of|claimed (?:the )?life of|fells?|killed|assassinated|murders|shoots? dead|guns? down)\s+(?:a\s+|an\s+|the\s+)?" + _WHO_EN.replace('?P<who>', '?P<who2>') + _POSS + r"(?!\s+(?:bill|vote|deal|proposal|aide|guard|bodyguard|driver|son|brother|adviser|relative|supporter|staff|and wound))")
_NEED = r"(?:shots|gunshots?|grenade|rpg|landmine|assassination (?:attempt|bid)|attempt(?:ed)? (?:assassination|on (?:his|her|their) life)|attack|ambush|bomb(?:ing)?|blast|explosion|shooting|gunfire|car bomb|drone strike|air ?strike|strike|gunmen|gun attack|drone attack|roadside bomb)"
_ATTEMPT_EN = _rx(
    r"(?<![\w'’])" + _WHO_EN + _POSS + _GAP + r",?\s+(?:(?:is|was|has|narrowly|reportedly)\s+){0,3}(?:survives?|survived|escapes?|escaped|unhurt|unharmed|safe|shot and (?:wounded|injured)|wounded|injured|hurt|targeted|in critical condition|critically (?:hurt|wounded|injured))\s+(?:\w+\s+){0,2}?(?:(?:in|after|by|from|as)\s+)?(?:an?\s+|the\s+)?(?:\w+\s+){0,2}?" + _NEED + r"\b",
    r"(?<![\w'’])" + _WHO_EN.replace('?P<who>', '?P<who6>') + _POSS + _GAP + r",?\s+(?:(?:is|was|has been)\s+)?(?:shot and (?:wounded|injured|hurt)|(?:narrowly\s+)?escapes? (?:death|assassination)|(?:narrowly\s+)?survives? (?:being shot|assassins?))\b",
    r"\b(?:failed hit|assassination attempt|attempted assassination|attempt on the life|failed (?:bid|attempt|plot) to (?:kill|assassinate)|(?:bid|attempt) to (?:kill|assassinate)|(?:tr(?:y|ies|ied) to|fail(?:s|ed)? to) (?:kill|assassinate))\s*(?:on|against|of|targeting|targets)?\s+(?:the\s+)?"
    + _WHO_EN.replace('?P<who>', '?P<who2>') + _POSS + r"(?!\s+(?:aide|guard|driver|son|brother))",
    r"\b(?:gunmen|attackers?|assailants?|bomb(?:er)?|car bomb|roadside bomb|explosive device|blast|explosion|shots|drone(?: strike)?|air ?strike|strike|ambush|rocket|armed men|gunfire|sniper|rpg|grenade|mortar|landmine|attack|shooting)\b(?:\s+(?:open(?:s|ed)?|fire[ds]?|on|at|attack\w*|hits?|target\w*|ambush\w*|strikes?|struck|shoot|shot|against|thrown|\w+ly))*\s+(?:the\s+)?(?:convoy|motorcade|car|vehicle)\s+(?:of|carrying)\s+(?:the\s+)?"
    + _WHO_EN.replace('?P<who>', '?P<who3>'),
    r"\b(?:gunmen|attackers?|assailants?|bomb(?:er)?|car bomb|roadside bomb|explosive device|blast|explosion|shots|drone(?: strike)?|air ?strike|strike|ambush|rocket|armed men|gunfire|sniper|rpg|grenade|mortar|landmine|attack|shooting)\b(?:\s+(?:open(?:s|ed)?|fire[ds]?|on|at|attack\w*|hits?|target\w*|ambush\w*|strikes?|struck|shoot|shot|against|thrown|\w+ly))*\s+(?:the\s+)?"
    + _WHO_EN.replace('?P<who>', '?P<who4>') + r"(?:\s+(?!for|over|on|as|after)[\w'’.-]+){0,2}?(?:'s|’s)?\s+(?:convoy|motorcade|car|vehicle)\b",
    r"(?<![\w'’])" + _WHO_EN.replace('?P<who>', '?P<who7>') + _POSS + _GAP + r"[^,;:]{0,30}?\bas\s+(?:(?:his|her|the)\s+)?(?:convoy|motorcade|car|vehicle)\s+(?:is|was|comes?|came)\s+(?:under (?:fire|attack)|attacked|ambushed|hit|bombed)",
    r"(?<![\w'’])" + _WHO_EN.replace('?P<who>', '?P<who5>') + r"(?:\s+[\w'’.-]+){0,2}?(?:'s|’s)\s+(?:convoy|motorcade|car|vehicle)\s+(?:(?:is|was|comes?|came|has been)\s+)?(?:under (?:fire|attack)|attacked|ambushed|shot at|bombed|targeted|hit by|struck by|fired (?:on|at|upon))")
_PLOT_FIRST = _rx(r"\b(?:plots?|plan(?:s|ned)?)\s+to\s+(?:bomb|attack|ambush|blow up|hit)\b")
_PLOT_EN = _rx(r"\b(?:plots?|plotting|plotted|plann(?:ed|ing)|plan|scheme|conspir\w+|cell|network|gang)\b[^.;:]{0,45}?\b(?:to\s+)?(?:assassinat\w+|kill|murder|blow up)\s+(?:of\s+)?(?:the\s+|a\s+|an\s+|top\s+|senior\s+|several\s+|key\s+)*" + _WHO_EN.replace('?P<who>', '?P<who>'),
               r"\bassassination plots?\s+(?:against|targeting|on)\s+(?:the\s+|a\s+)?" + _WHO_EN.replace('?P<who>', '?P<who2>'),
               r"\bassassination of\s+(?:the\s+)?" + _WHO_EN.replace('?P<who>', '?P<who4>') + r"\s+(?:\w+\s+)?(?:averted|foiled|thwarted|prevented|stopped)\b",
               r"\b(?:plann(?:ed|ing)|ordered|plott?(?:ed|ing)?)\s+(?:an?\s+)?hit on\s+(?:the\s+|an?\s+)?" + _WHO_EN.replace('?P<who>', '?P<who5>'),
               r"\bplots?\s+(?:against|targeting)\s+(?:the\s+|a\s+)?(?P<who3>" + _AMB_EN + r"|" + _UN_EN + r")")
_MANY_EN = _rx(r"\b(?:plots?|plotting|plann(?:ed|ing)|cell|network|scheme)\b[^.;:]{0,45}?\b(?:assassinat\w+|kill|murder)\s+(?:of\s+)?(?:\w+\s+){0,2}?(?:officials|ministers|mps|lawmakers|judges|ambassadors|diplomats)\b")

# Arabic
_NAT_AR = r"(?:ال)?(?:أميركي|أمريكي|امريكي|فرنسي|بريطاني|سعودي|إيراني|ايراني|مصري|قطري|كويتي|إماراتي|ألماني|إيطالي|إسباني|روسي|صيني|تركي|أردني|سوري|عراقي|يوناني|قبرصي|كندي|أسترالي|هولندي|بلجيكي|سويسري|ياباني|أوروبي|بابوي|عماني|بحريني|مغربي|تونسي|جزائري|أرمني|برازيلي|أرجنتيني|هندي|باكستاني|فلسطيني|يمني|ليبي|سوداني)(?:ة)?"
_WHO_AR = (r"(?P<who>رئيس الجمهورية|الرئيس (?:اللبناني|جوزيف عون|جوزاف عون|عون|نبيه بري|بري|نواف سلام|سلام)|جوز(?:ي|ا)ف عون|رئيس (?:مجلس النواب|البرلمان)|نبيه بري|رئيس (?:الحكومة|الوزراء|مجلس الوزراء)|نواف سلام|(?:ال)?وزير(?:ة|ا)?(?: (?:ال)?\S+)?|"
           r"(?:ال)?نائب(?:ة|ا)?(?! (?:العام|رئيس|مدير|قائد))(?: (?:في البرلمان|اللبناني|لبناني))?|قائد الجيش|العماد (?:رودولف )?هيكل|(?:ال)?مدير(?: عام)?(?: العام)? (?:لل|ل|ال)?(?:أمن العام|الأمن العام|أمن الدولة|قوى الأمن الداخلي|مخابرات|المخابرات)(?: في الجيش)?|رئيس (?:شعبة المعلومات|فرع المعلومات)|"
           r"(?:ال)?(?:مدعي|نائب) (?:ال)?عام(?: التمييزي| المالي)?|مفوض الحكومة|رئيس (?:مجلس القضاء الأعلى|المجلس العدلي|المحكمة العسكرية)|المحقق العدلي|قاضي التحقيق(?: الأول| العسكري)?|(?:ال)?رئيس مجلس النواب|القاضي (?:طارق )?(?:ال)?بيطار|"
           r"(?:ال)?سفير(?:ة)? (?!لبنان(?!\w)|(?:ال)?لبناني)(?:" + _NAT_AR + r"(?!\w)|\S+ (?:في|لدى) (?:لبنان|بيروت))|(?:السفير )?ميشال عيسى|"
           r"(?:ال)?منسق(?:ة)? (?:ال)?خاص(?:ة)?(?: للأمم المتحدة| الأممي(?:ة)?)?|(?:جينين )?هينيس[- ]?بلاسخارت|قائد (?:قوات |قوة )?(?:ال)?يونيفيل|القائد العام لليونيفيل)")
_KILLED_AR = _rx(r"(?<!\w)(?:اغتيال|مقتل|استشهاد|قتل)\s+" + _WHO_AR,
                 r"(?<!\w)(?:(?:ي|ت)غتال(?:ون)?|اغتالوا|اغتالت|(?:ي|ت)قتل(?:ون)?|قتلت|قتلوا|(?:تودي|يودي|أودت|أودى|أودوا) بحياة)\s+" + _WHO_AR.replace('?P<who>', '?P<who3>'),
                 r"(?<!\w)وفاة\s+" + _WHO_AR.replace('?P<who>', '?P<who4>') + r"(?:\s+\S+){0,4}?\s+(?:متأثرا|متأثرة) بجروح\S*",
                 r"(?<!\w)" + _WHO_AR.replace('?P<who>', '?P<who5>') + r"(?:\s+\S+){0,4}?\s+مقتول(?:ا|ة)?(?!\w)",
                 r"(?<!\w)(?:اغتيل|قتل|استشهد|قضى)\s+" + _WHO_AR.replace('?P<who>', '?P<who2>'))
_ATTEMPT_AR = _rx(r"(?<!\w)(?:انفجار|عبوة|تفجير|إطلاق (?:ال)?نار)(?:\s+\S+){0,2}?\s+(?:لدى|أثناء|عند|خلال)\s+مرور\s+(?:موكب|سيارة)\s+" + _WHO_AR.replace('?P<who>', '?P<who9>'),
                  r"(?<!\w)" + _WHO_AR.replace('?P<who>', '?P<who5>') + r"(?:\s+\S+){0,4}?\s+(?:(?:ي|ت)نجو|نجا|نجت)\s+(?:بأعجوبة\s+)?من\s+(?:محاولة|انفجار|تفجير|إطلاق|كمين|هجوم|عبوة|غارة|الاغتيال|اغتيال)",
                  r"(?<!\w)" + _WHO_AR.replace('?P<who>', '?P<who6>') + r"(?:\s+\S+){0,3}?\s+(?:(?:ي|ت)تعرض|تعرض(?:ت)?)\s+(?:ل|إلى\s+)(?:محاولة اغتيال|كمين|إطلاق نار|هجوم مسلح|انفجار)",
                  r"(?<!\w)" + _WHO_AR.replace('?P<who>', '?P<who7>') + r"(?:\s+\S+){0,3}?\s+(?:بخير|سالم|سالما)\s+بعد\s+(?:استهداف|انفجار|تفجير|إطلاق|محاولة|هجوم|كمين)",
                  r"(?<!\w)(?:انفجار|عبوة(?: ناسفة)?|تفجير|هجوم(?: مسلح)?|كمين(?: مسلح)?|قذيفة|مسيرة|مسلحون|مجهولون|غارة(?: إسرائيلية)?)\s+(?:(?:ي|ت)?ستهدف(?:ون)?|استهدف(?:ت|وا)?|(?:ي|ت)طلقون (?:ال)?(?:نار|رصاص) على|أطلقوا (?:ال)?(?:نار|رصاص) على|(?:ي|ت)هاجم(?:ون)?)\s+(?:موكب|سيارة)\s+" + _WHO_AR.replace('?P<who>', '?P<who8>'),
                  r"(?<!\w)محاولة\s+(?:فاشلة\s+)?(?:ل)?اغتيال\s+(?:فاشلة\s+)?(?:استهدفت\s+|تستهدف\s+|ل)?" + _WHO_AR,
                  r"(?<!\w)(?:نجاة|نجا|ينجو)\s+" + _WHO_AR.replace('?P<who>', '?P<who2>') + r"(?:\s+\S+){0,4}?\s+من\s+(?:محاولة|انفجار|تفجير|إطلاق|كمين|هجوم|عبوة|غارة)",
                  r"(?<!\w)(?:استهداف|تفجير|إطلاق (?:ال)?نار على|هجوم على|هجوم مسلح على|كمين ل|عبوة (?:ناسفة )?تستهدف|مسلحون يهاجمون|غارة (?:على|تستهدف))\s*(?:موكب|سيارة)\s+" + _WHO_AR.replace('?P<who>', '?P<who3>'),
                  r"(?<!\w)إصابة\s+" + _WHO_AR.replace('?P<who>', '?P<who4>') + r"(?:\s+\S+){0,4}?\s+(?:في|ب)\s*(?:محاولة اغتيال|انفجار|تفجير|إطلاق نار|هجوم|كمين)")
_PLOT_AR = _rx(r"(?:شبكة|خلية)[^،:;.]{0,40}?" + _WHO_AR.replace('?P<who>', '?P<who2>') + r"(?:\s+\S+){0,3}?\s+لاغتياله(?:ا)?(?!\w)",
               r"(?:(?:ال)?تخطيط|خطط(?:ت|وا)?|(?:ي|ت)خطط(?:ون)?|مخطط(?:ا)?|مخططات|خطة|مؤامرة|خلية|شبكة)\s+(?:\S+\s+){0,4}?(?:ل|بال|ال)?(?:اغتيال|تصفية)\s+(?:" + _WHO_AR + r"|(?:\S+\s+)?(?:مسؤولين|وزراء|نواب|قضاة|سفراء|شخصيات (?:سياسية|رسمية)))")

# ── What is not this rule ───────────────────────────────────────────────
_HARIRI = _rx(r"\b(?:rafi[kc]|rafiq) (?:al-)?hariri\b|\bhariri(?:'s|’s)? (?:assassination|murder|killing|death|trial|case|tribunal)|\b(?:kamal|kemal) jumblatt?\b|\bbachir gemayel\b|\bpierre gemayel\b|\bren[eé] moua?wad\b|\bchatah\b|\bwissam (?:al-)?hassan\b|\bg[ei]bran tueni\b|\bsamir kassir\b"
              r"|\bgeorges? hawi\b|\brashid karam[ei]h?\b|\bdelamare\b|\bmeloy\b|\btribunal\b",
              r"رفيق الحريري|اغتيال الحريري|كمال جنبلاط|بشير الجميل|بيار الجميل|رينيه معوض|محمد شطح|وسام الحسن|جبران تويني|سمير قصير|جورج حاوي|رشيد كرامي|المحكمة الدولية|المحكمة الخاصة")
_NOT = _rx(r"\b(?:den(?:y|ies|ied)|rumou?rs?|rumou?red|false|fake|hoax|untrue|baseless|unfounded|no truth|debunk\w*|if|would|could|may|might|fears?|feared|warns?|warned|warnings?|threat\w*|vows?|calls? for|risk|possible|alleged(?:ly)?|unconfirmed|claims?(?! (?:the )?life)|claimed(?! (?:the )?life)|drill|exercise|film|series|novel|book|"
           r"remember\w*|anniversar\w*|years? (?:ago|after|since|on)|last (?:week|month|year)|(?:weeks|months|years) after|commemorat\w*|funeral|buried|burial|mourners|trial|convict\w*|sentenc\w*|probe|inquiry|investigat\w*|court|indict\w*|case|verdict|justice for|who killed|"
           r"former|ex|late|then|retired|would-be)\b|\?",
           r"؟|(?<!\w)(?:ينفي|نفى|نفي|شائعة|شائعات|إشاعة|كاذب|مفبرك|لا صحة|إذا|تحذير|يحذر|حذر|تهديد|تهديدات|مخاوف|هاجس|احتمال|ذكرى|تشييع|جنازة|محاكمة|تحقيق|التحقيق|تحقيقات|قضية|ملف|جريمة|متهم|المتهم|متهمين|حكم|السابق|سابق|سابقا|الراحل|الأسبق|مسلسل|فيلم|بعد مرور)(?!\w)")
_PLOT_NOT = _rx(r"\b(?:den(?:y|ies|ied)|rumou?rs?|false|fake|hoax|untrue|baseless|if|fears?|former|ex|anniversar\w*|years? (?:ago|after|since|on)|trial|sentenc\w*|convict\w*|verdict|tribunal|last year)\b|\?", r"؟|(?<!\w)(?:ينفي|نفى|شائعة|شائعات|لا صحة|إذا|ذكرى|محاكمة|السابق|سابق|الراحل|قضية)(?!\w)")
_CHANCE = _rx(r"\b(?:car|road|traffic|train|plane|helicopter|boat|ski\w*|hunting) (?:crash|accident|collision)\b|\bcrash\b|\baccident\w*\b|\bheart attack\b|\billness\b|\bcancer\b|\bstroke\b|\bnatural causes\b|\bhospital\b|\bheart\b|\bfire at\b|\bdrown\w*\b|\bearthquake\b|\bfall\b|\bvirus\b|\bin (?:his|her) sleep\b",
              r"حادث سير|حادث|حادثة سير|مرض|نوبة قلبية|سكتة|وفاة|توفي|غرق|زلزال")
_TITLES = _rx(r"\binvestigat\w+ (?:judge|magistrate)\b|\b(?:military|supreme|cassation|criminal) court (?=judge|chief|head|president|prosecutor|commissioner)|\bhead of the (?:\w+ ){0,2}court\b", r"قاضي التحقيق|رئيس المحكمة")
_WOUNDS = _rx(r"\bwounds\b|\bshot\b|\bshooting\b|\bbomb\w*|\bassassinat\w*", r"بجروح|إطلاق (?:ال)?(?:نار|رصاص)|مقتول|اغتيال|تفجير")
_FORMER = _rx(r"\b(?:former|ex|late|retired|one-time|then)[- ]*$")
_NOT_LEB_AMB = _rx(r"\b(?:lebanon(?:'s|’s)|lebanese)\s+(?:\w+\s+)?ambassador\b|\bambassador to (?!lebanon|beirut)\w+", r"سفير(?:ة)? لبنان|(?:ال)?سفير(?:ة)? (?:ال)?لبناني")
_LEB = _rx(r"\b(?:leban(?:on|ese)|beirut|sidon|tyre|tripoli|bekaa|beqaa|baalbek|dahiyeh|jounieh|awkar|baabda|naqoura|unifil|unscol|hazmieh|yarz[eé]h?|zahle|dbaye[h]?|harissa|akkar|marjayoun|nabatieh|chouf|aley|metn|keserwan|achrafieh|hamra|jbeil|batroun|hermel|bint jbeil|saida|jal el[ -]dib|sin el[ -]fil|antelias|verdun|ain el[ -]tineh|bkerke|internal security forces|isf|general security)\b|" + _NAMES + r"|\bmichel issa\b|\bhennis", r"لبنان|اللبناني|بيروت|صيدا|طرابلس|البقاع|بعلبك|الضاحية|عوكر|بعبدا|عين التينة|السراي|الحازمية|اليرزة|زحلة|ضبية|حريصا|عكار|مرجعيون|النبطية|الشوف|عاليه|المتن|كسروان|الأشرفية|الحمرا|جونية|جبيل|البترون|الهرمل|بنت جبيل|صور(?!\w)|أمن الدولة|قوى الأمن الداخلي|الوكالة الوطنية|الناقورة|يونيفيل|نواف سلام|جوزيف عون|جوزاف عون|نبيه بري|ميشال عيسى|بلاسخارت")
_ELSEWHERE = _rx(r"\b(?:in|near|at|outside)\s+(?:the\s+)?(?:\w+\s+)?" + _ABROAD + r"\b", r"(?:في|قرب)\s+(?:سوريا|دمشق|العراق|بغداد|تونس|ليبيا|تركيا|أنقرة|مصر|القاهرة|الأردن|عمان|إيران|طهران|فرنسا|باريس|اليمن|صنعاء|السودان|الخرطوم|باكستان|قبرص|موسكو|لندن|واشنطن)(?!\w)")
_CLAUSE = re.compile(r"\s*(?:[;|؛]|\s[-–—]\s|\.\s|(?<=\w):\s)\s*")
_ISRAELI_UNIT = _rx(r"\b(?:israel\w*|idf)(?:'s|’s)?\s+(?:(?:army|military|defen[cs]e|foreign|senior|top|prime|air force|navy)\s+){0,2}$")
_AROUND = _rx(r"\b(?:bodyguards?|guards?|aides?|advis[eo]rs?|drivers?|sons?|daughter|brothers?|wife|husband|cousin|nephew|relatives?|family|supporters?|staff|secretary|assistant|colleague|member of (?:the )?\w+ team|soldiers?|people)\s+(?:of|to|for)\s+(?:the\s+|a\s+)?$", r"(?:مرافق|حارس|حراس|سائق|شقيق|نجل|ابن|مستشار|قريب|مناصر)\s*$")
# The state confirms a plot: its own words, or its own act in the outlet's words.
_STATE_ACTS = _rx(r"\b(?:lebanon|lebanese (?:army|authorities|security forces|police|judiciary|government|state|intelligence|officials)|army|isf|general security|state security|internal security forces|army intelligence|security forces|police|authorities|judge|prosecutors?|military court|(?:interior|justice|defen[cs]e) ministry)\s+(?:has\s+|have\s+)?"
                  r"(?:foil\w*|thwart\w*|uncover\w*|bust\w*|dismantl\w*|arrest\w*|detain\w*|charg\w*|confirm\w*|announc\w*|reveal\w*|seiz\w*|break\w* up|broke up|says?|said)\b",
                  r"(?:الجيش(?: اللبناني)?|مخابرات الجيش|الأمن العام|أمن الدولة|قوى الأمن(?: الداخلي)?|شعبة المعلومات|القضاء(?: العسكري)?(?: اللبناني)?|لبنان|السلطات اللبنانية|وزير الداخلية|رئيس الحكومة)\s*(?::|(?:ي|ت)?(?:علن|حبط|كشف|وقف|ؤكد|فكك|ضبط)\S*|أعلن\S*|أحبط\S*|كشف\S*|أوقف\S*|أكد\S*|يدعي|ادعى)|(?:أعلن|أحبط|كشف|أوقف|أكد)(?:ت)?\s+(?:الجيش|مخابرات الجيش|الأمن العام|أمن الدولة|قوى الأمن|شعبة المعلومات|القضاء|السلطات)")


def _pick(m):
    return next((v for k, v in m.groupdict().items() if k.startswith('who') and v), '') if m else ''


def _is_ours(who, m, part, head, outlet):
    """The official serves in Lebanon: a Lebanese office, an ambassador posted here, or the UN's top people here."""
    start = m.start() + m.group(0).find(who)
    before = part[:start]
    if _FORMER.search(before) or _ISRAELI_UNIT.search(before) or _AROUND.search(before):
        return False
    lebanese_outlet = _ARMS._LEBANESE_OUTLET.search(str(outlet))
    away = _ELSEWHERE.search(head)
    named = _LEB.search(head)
    if re.search(r"ambassador|nuncio|سفير|(?<!un )(?<!nations )\benvoy", who, re.I) and not re.search(r"michel issa|ميشال عيسى", who, re.I):
        # An ambassador "to Lebanon", or the headline places the event in Lebanon.
        if _NOT_LEB_AMB.search(part) or re.search(r"\bisraeli\b", who, re.I):
            return False
        # The place must stand in the same statement: "Italian ambassador killed in Nairobi; Lebanon offers condolences".
        here = _LEB.search(part) or lebanese_outlet and not re.search(r"\b(?:in|near|outside)\s+[A-Z]|(?<!\w)في\s", part)
        return bool(here and not (away and not re.search(r"\b(?:to|in) (?:lebanon|beirut)\b|(?:في|لدى) (?:لبنان|بيروت)", head, re.I)))
    if re.search(_UN_EN + r"|يونيفيل|منسق|بلاسخارت", who, re.I):
        return bool(re.search(r"leban|unscol|unifil|beirut|hennis", who + head, re.I) or named or lebanese_outlet)
    # A Lebanese office. "Iraqi minister", "US president" and "Slovakia's prime minister" are not.
    if re.search(r"(?:\b" + _ADJ + r"|" + _FAR + r")\s+(?:\w+\s+)?$", before, re.I) or re.match(r"[^,;:]{0,6}\s+of\s+" + _ABROAD, part[start + len(who):], re.I):
        return False
    if re.match(r"\s*(?:\S+\s+)?" + _NAT_AR + r"(?!\w)", part[start + len(who):]) or re.search(_NAT_AR + r"$|إسرائيلي", who):
        return False
    return bool(named or (lebanese_outlet and not away))


def read(headline, summary='', year=None, outlet='', when=None):
    """[(thread, who)] for one headline: at most one."""
    head = re.sub(r'\s+', ' ', _ARMS._clean(headline, rename=False))
    if not head:
        return []
    this_year = int(year or (when or datetime.now(timezone.utc)).year)
    if _HARIRI.search(head) or any(int(y) != this_year for y in re.findall(r'\b(?:19|20)\d\d\b', head)):
        return []
    parts = [p.strip() for p in _CLAUSE.split(head) if p.strip()]
    if not _PLOT_NOT.search(head):
        for part in [head]:
            m = _PLOT_EN.search(part) or _PLOT_AR.search(part)
            many = _MANY_EN.search(part) or (m and not _pick(m))
            if (m and _pick(m) and _is_ours(_pick(m), m, part, head, outlet)) or (many and (_LEB.search(head) or _ARMS._LEBANESE_OUTLET.search(str(outlet))) and not _ELSEWHERE.search(head)):
                renamed = _ARMS._rename_foreign(head)
                speaker = _ARMS._speaker(renamed, 'plot', _ARMS._at('plot', renamed))
                state = (speaker in _ARMS._STATE_VOICE or _STATE_ACTS.search(renamed) and speaker not in ('source', 'israel', 'foreign', 'hizballah', 'lawmaker')) and not re.search(r"\b(?:alleged|suspected (?:plot|plan)|possible|warn\w*|may|might|could)\b|تحذير|يحذر|احتمال", head, re.I)
                return [(PLOT if state else PLOT_CLAIM, _pick(m) if m else 'officials')]
            if m or many:
                return []
    if _NOT.search(_TITLES.sub(' ', head)) or (_CHANCE.search(head) and not _WOUNDS.search(head)):
        return []
    for part in parts:
        for thread, rxs in ((ATTEMPT, (_ATTEMPT_EN, _ATTEMPT_AR)), (KILLED, (_KILLED_EN, _KILLED_AR))):
            for rx in rxs:
                m = rx.search(part)
                if m and _is_ours(_pick(m), m, part, head, outlet):
                    if thread == ATTEMPT and _PLOT_FIRST.search(head):      # "plan to bomb the minister's convoy thwarted"
                        thread = PLOT if _STATE_ACTS.search(head) and not re.search(r"\bsources?\b", head, re.I) else PLOT_CLAIM
                    return [(thread, _pick(m))]
    return []


# ── What the page says ──────────────────────────────────────────────────
_KINDS = (
    (r"ambassador|nuncio|(?<!un )(?<!nations )\benvoy|michel issa|سفير|ميشال عيسى", 'A foreign ambassador in Lebanon'), (r"unifil|يونيفيل", 'The commander of UNIFIL'),
    (r"coordinator|unscol|envoy|hennis|منسق|بلاسخارت", 'The UN Special Coordinator for Lebanon'), (r"prime minister|premier|\bpm\b|salam|الحكومة|الوزراء|سلام", "Lebanon's prime minister"),
    (r"speaker|berri|مجلس النواب|البرلمان|بري", 'The speaker of parliament'), (r"minister|وزير", 'A Lebanese minister'),
    (r"security|isf|intelligence|information branch|judicial police|الأمن|أمن الدولة|مخابرات|المعلومات", 'The head of a Lebanese security service'),
    (r"army|haykal|الجيش|هيكل", "Lebanon's army commander"), (r"president|aoun|الجمهورية|الرئيس|عون", "Lebanon's president"),
    (r"judge|prosecutor|magistrate|justice|judicial|court|council|مدعي|النائب العام|نائب عام|مفوض|القضاء|القاضي|العدلي|المحكمة", 'A senior Lebanese judge'), (r"\bmp\b|lawmaker|parliament|نائب", 'A member of the Lebanese parliament'),
)
_SHORT = {KILLED: '%s was killed', ATTEMPT: '%s survived an attack', PLOT: 'The Lebanese state confirmed a plot to kill %s'}


def _title(reports):
    """The office as the page names it: from the reports, the most common one."""
    kinds = [next((name for rx, name in _KINDS if re.search(rx, str(i.get('official') or ''), re.I)), 'A senior official') for i in reports.values()]
    return max(sorted(set(kinds)), key=kinds.count) if kinds else 'A senior official'


def _low(name):
    return name[0].lower() + name[1:] if name.startswith(('A ', 'The ')) else name


def _say(thread, who):
    return _SHORT[thread] % (_low(who) if thread == PLOT else who)


DOWN = 'The level comes down seven days after the last report that this happened.'


def state(week_ev, l5, now=None):
    """`l5` (from lebanon_war_rules.state) with these events added, in the same fields. L5 for a killing.
    L4 for a failed attempt or a plot that the state confirms: `official_line` says why."""
    week_ev, l5 = week_ev or {}, dict(l5)
    l5.setdefault('official_line', '')
    l5.setdefault('official_note', '')
    got = {t: _L5._reports(week_ev, t) for t in LEVELS}
    l5['official_reports'] = {t.split(':')[1]: _L5._rows(_L5._sorted(r), 20) for t, r in got.items() if r}
    for thread in (KILLED, ATTEMPT, PLOT):
        reports = got[thread]
        if not reports:
            continue
        what = _say(thread, _title(reports))
        if not _L5._sets(reports, _OWN_LINKS[thread]):
            line = _L5._wait_for_own(reports, what + '.', _OWN_LINKS[thread]) if _L5._confirmed(reports) else _L5._one_says(reports, what + '.')
            l5['official_note'] = l5['official_note'] or line
            continue
        rows = _L5._sorted(reports)
        if thread == KILLED:
            if l5['on']:                       # another event already holds L5: both are named
                l5['reason'] += ' ' + what + '.'
            else:
                l5.update(on=True, level=5, event='official_killed', short=what, reason=what + '.', evidence_grade='corroborated', comes_down=DOWN,
                          outlets=list(dict.fromkeys(str(i.get('outlet_name') or o) for o, i in rows)), reports=_L5._rows(rows))
        elif not l5['official_line']:
            names = _L5._two_names(reports)
            l5['official_line'] = '%s. %s report this. That is L4. L5 needs the death of a senior official.' % (what, names)
            l5['official_event'] = thread.split(':')[1]
            l5['official_rows'] = _L5._rows(rows)
            l5['level'] = max(int(l5.get('level') or 0), 4)
    if got[PLOT_CLAIM] and not l5['official_line'] and not l5['official_note'] and not (l5['on'] and l5['event'] == 'official_killed') and any(not _L5._telegram(o, i) for o, i in got[PLOT_CLAIM].items()):
        l5['official_note'] = 'Reports speak of a plot to kill %s. The army, the judiciary or the government has not confirmed it, so it does not change the level.' % _low(_title(got[PLOT_CLAIM])).replace('a senior official', 'senior officials')
    return l5
