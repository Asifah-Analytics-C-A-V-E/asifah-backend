"""
us_iran_state.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 27 December 2026
v1.1.0 -- 27 December 2026 (words are not strikes: "hits out", "slams", "fires back"; the saved
          record is read again with the rules of today; two copies of one text are one report)
v1.1.1 -- 27 December 2026 (an old story with a new date from Google News is not a new attack)
v1.2.0 -- 27 December 2026 (large operations have one strict reading, and they set the level of Iran and the US)
v1.3.0 -- 1 January 2027 (the US and Israel struck Iran again. Own links come first, and own_news.py adds more of them;
          the tracker's own feeds were all called "rss" and counted as one outlet; one outlet under two names is one;
          strikes on Tehran and other cities at once are large; "US think tank says", "no imminent strikes",
          "decides to strike" and totals of an earlier war are no new strike)
v1.3.1 -- 1 January 2027 (the US and Israel striking Iran together is large without a size word: of the 21 stories of
          that evening's scan only Axios' own counted, so Iran stayed at L4. Two outlets' own links are still needed)

ONE LIVE ANSWER TO "DOES A US-IRAN CEASEFIRE HOLD?"

Many pages used to answer this from a date that was typed in ("in effect since 8 April,
day 263"), months after that ceasefire had ended. Now the Iran tracker reads the answer
from the articles that it already has, and every page and server shows this one answer.
No search, no scan and no cost of its own.

THE FOUR STATES
  ceasefire   Two outlets report that both sides agreed to a ceasefire, or that it took
              effect. Only this state has a day count.
  strikes     No ceasefire. In the last 14 days two outlets reported a US or Israeli strike
              on Iran, or an attack by Iran on US forces.
  quiet       No ceasefire, and 14 days with neither.
  war         No ceasefire, and two outlets report that large US or Israeli operations
              against Iran started again in the last 14 days.

THE RULES
  * Two outlets within three days for any change. Telegram and other social posts do not count.
  * One side's claim is shown as a claim. It never changes the state.
  * A call for a ceasefire, a proposal, talks, a plan and a threat change nothing.
  * Ceasefires of other wars (Israel and Lebanon, Russia and Ukraine, Israel and Iran) do
    not count, and neither do anniversaries, explainers and fact-checks.
  * A ceasefire ends when two outlets say that it is over, when large operations start, or
    when two outlets report attacks on three different days in one week.
  * A strike on the Revolutionary Guards (IRGC) counts as a strike on Iran, unless the headline
    names another country, like Syria or Iraq. So does a strike on Iranian military boats at sea,
    because an attack by Iran on a US warship counts too. A seized or stopped tanker does not count.
  * Who says it matters. The US military counts when it says that it struck, because it admits its
    own act. Iran's own word that it hit US forces is a claim, until the US, the host country or a
    plain report says so: some of those claims were withdrawn or proved false before. Iran's word
    that the US struck Iran is a claim too.
  * An attack by a militia in Iraq or by the Houthis is not an attack by Iran here.
  * Words are not strikes. "Bessent hits out at the Guards", "Tehran slams" and "Trump attacks
    Iran's record" are talk, also when the headline names the Guards or a base.
  * The same long headline on two sites is one report, because small sites copy whole articles.
  * Google News can put a new date on an old story. So the date and the quote always come from a story
    with the outlet's own link, and a date in that link must agree. A story that came through Google
    can support such a report. A ceasefire, its end and large operations need two outlets' own links.
  * The saved record is read again every time. An event that the rules of today would not
    accept is dropped, and the last good event takes its place.
  * ONE RULE MOVES A LEVEL (approved December 27, 2026). While the state is 'war', Iran is at L5
    and the US is at L4 or higher. The other states move no level.
      It starts when two outlets, with two different texts, name large US or Israeli operations on
      Iranian soil. The headline must say who, force, a large size and Iran. Figures of speech,
      comment, plans, orders, drills, anniversaries, damage reports and one side's claim never count.
      Limited strikes do not count either, also when they go on for days on one coast.
      It ends when 14 days pass with no such report, or as soon as a ceasefire holds. Then the usual
      level rules (level_gate.py) decide again.

The first record is set by hand once (FIRST), from published reports. After that the
record changes only through the rules above.
"""

import json
import os
import re
import time
from datetime import datetime, timedelta, timezone

import direct_feeds as _DF
import evidence_rules as _ER
import iraq_hold as _H                    # shared readers: outlets, dates, old news, places
import syria_flashpoints as _sf

__version__ = '1.3.1'
KEY = 'usiran:state'
TTL = 400 * 24 * 3600
WINDOW_DAYS = 14                          # how long one report of an attack keeps the state
READ_DAYS = 7
BREACH_DAYS = 3                           # attacks on this many days in one week end a ceasefire
STATES = ('ceasefire', 'strikes', 'quiet', 'war')
LABEL = {
    'ceasefire': 'Ceasefire holds',
    'strikes':   'No ceasefire, limited attacks go on',
    'quiet':     'No ceasefire, but quiet',
    'war':       'No ceasefire, large operations started again',
    'unread':    'Not read in this scan',
}
FIRST = {
    'truce': None,
    'ended': {'when': '2026-07-08T00:00:00+00:00', 'title': 'How Trump\u2019s Iran ceasefire collapsed', 'outlet': 'Boston Globe',
              'url': 'https://www.bostonglobe.com/2026/07/25/world/how-trumps-iran-ceasefire-collapsed/'},
    'act': {'when': '2026-12-22T12:00:00+00:00', 'by': 'iran', 'outlets': 2, 'title': 'Kuwait condemns Iran attacks after IRGC says it hit US Patriot missile site', 'outlet': 'Al Jazeera',
            'url': 'https://www.aljazeera.com/news/2026/12/22/irans-irgc-says-it-hits-us-patriot-missile-site-at-kuwait-military'},
    'war': None,
}
COPY_LEN = 60                             # letters and digits from which the same headline on two sites is a copy
GAP_DAYS = 3                              # one scan reads three days of news, so a longer gap means days that nobody read


def _rx(*parts):
    return re.compile('|'.join(parts), re.I)


_US = r"(?:(?<![\w.])u\.?s\.?(?![\w])(?!-(?:backed|brokered|led|mediated|sanctioned))|\bamericans?\b|\bamerica\b|\bunited states\b|\bwashington\b|\bpentagon\b|\bcentcom\b|\btrump\b)"
_ISR = r"(?:\bisraelis?\b|\bisrael\b|\bidf\b)"
_IR = r"(?:\biran(?:ians?)?\b(?!-(?:backed|aligned|linked|allied|supported|made))|\btehran\b|\birgc\b|\brevolutionary guards?\b)"
_US_AR = r"(?:الولايات المتحدة|أمريكا|أميركا|واشنطن|(?:ال)?(?:أمريكي|أميركي)\w*|ترامب|البنتاغون)"
_IR_AR = r"(?:إيران|ايران|طهران|(?:ال)?إيراني\w*|الحرس الثوري)"
_PLACE = (r"(?:qeshm|hengam|jask|larak|kharg|abu musa|bandar(?: |-)?abbas|bushehr|natanz|fordo\w*|isfahan|chabahar|hormozgan|lavan|sirik|kish island|minab|bandar lengeh|tabriz|shiraz|kermanshah|ahvaz|karaj|parchin|pickaxe mountain|tehran|khuzestan|abadan|khorramshahr|sistan(?:[- ](?:and[- ])?baluche?stan)?|asalu?yeh|(?:greater |lesser )?tunbs?|hamadan|yazd|qom|mashhad|arak|dezful|bandar-e \w+|genaveh|konarak|sarakhs|zahedan|urmia|ilam|lorestan|fars province|semnan|kashan|saveh|khondab|khojir|south pars|makran)")
_PLACE_AR = r"(?:قشم|هنجام|جاسك|جاسک|لارك|خارك|بندر عباس|بوشهر|نطنز|فوردو|أصفهان|تشابهار|هرمزغان|طهران|خوزستان|عبادان|سيستان|بلوشستان|عسلوية|طنب|همدان|يزد|مشهد|كرمانشاه|تبريز|شيراز|الأهواز|كرج|زاهدان|كنارك|سيريك|ميناب|أبو موسى|لافان|إيراني(?:ة|ا)? في (?:جزيرة|ميناء|محافظة))"
# "Iranian tankers", "Iranian commanders in Iraq" and "Iran-backed groups" are not Iranian soil.
_NOT_SOIL = (r"(?!(?:['\u2019]s)?\W+(?:(?!as\b|after\b|in\b|and\b|on\b|near\b|with\b|for\b|while\b|but\b)\w+\W+){0,2}?(?:tankers?|ships?|vessels?|boats?|speedboats?|cargo|oil shipments?|drones?|uavs?|embass(?:y|ies)|consulates?|commanders?|generals?|officers?|officials?|figures?|advis[eo]rs?|proxies|proxy|allies|economy|"
             r"nationals|banks?|crypto|hackers|website|currency|team|football\w*|players?|deal|talks|policy|stance|regime over|over)\b)")
_SOIL = r"(?:\biran\b(?:ian\b)?" + _NOT_SOIL + r"|\biranian (?:\w+\W+){0,2}?(?:territory|soil|coast\w*|islands?|air defen[cs]es?|missile|radars?|launch\w*|ports?|naval|military|nuclear|bases?|sites?|targets?|cit(?:y|ies)|positions|airports?)\b|\b" + _PLACE + r"\b)"
_OTHER_SOIL = _rx(r"\b(?:in|inside|across|near|at|on|hits?|strikes?|struck) (?:\w+ ){0,3}?(?:iraq\w*|syria\w*|leban\w+|yemen\w*|baghdad|basra|beirut|damascus|sanaa|hodeidah)\b", r"(?:في|داخل|على) (?:العراق|سوريا|لبنان|اليمن|بغداد|بيروت|دمشق)")
_VERB = r"(?:strikes?(?! (?:group|force|package|eagle))|struck|bomb(?:s|ed)?|hits?|pounds?|pounded|attacks?|attacked|targets?|targeted|destroy(?:s|ed)?|knock(?:s|ed) out|raid(?:s|ed)?)"
_NOUN = r"(?:(?:air ?|missile |drone |naval |defensive |self-defen[cs]e |limited |minor |new |fresh |more )*strikes?(?! (?:group|force|package|capabilit\w*|option\w*|eagle))|airstrikes?|air raids?|bombing|bombardment)"
_GAP = r"(?:[^\w,;:]+(?!iran|irgc|tehran)[\w'\u2019-]+)"
_US_HITS = _rx(
    "(?:" + _US + "|" + _ISR + r")(?:['\u2019]s)?" + _GAP + r"{0,4}?[^\w,;:]+" + _VERB + _GAP + r"{0,5}?[^\w,;:]+" + _SOIL,
    "(?:" + _US + "|" + _ISR + r")(?:['\u2019]s)?" + _GAP + r"{0,6}?\W+" + _NOUN + r"\W+(?:on|in|against|at|near|inside|across|hits?|kills?|target\w*|destroy\w*)" + _GAP + r"{0,5}?\W+" + _SOIL,
    "(?:" + _US + "|" + _ISR + r")(?:['\u2019]s)?" + _GAP + r"{0,2}?\W+(?:launch\w*|carr(?:y|ies|ied) out|conduct\w*|mount\w*|unleash\w*|begins?|began)" + _GAP + r"{0,4}?\W+attacks?\W+(?:on|against|in|across|near)" + _GAP + r"{0,3}?\W+" + _SOIL,
    _SOIL + r"(?:\W+[\w'\u2019-]+){0,3}?\W+(?:hit|struck|bombed|attacked|targeted|pounded)\W+(?:by|in)\W+(?:\w+\W+){0,3}?(?:" + _US + "|" + _ISR + ")",
    _NOUN + r"\W+(?:on|in|against|at|near)" + _GAP + r"{0,4}?\W+" + _SOIL + r"[^.;]{0,40}?\bby (?:the )?(?:" + _US + "|" + _ISR + ")",
    r"(?:ضربة|ضربات|غارة|غارات|قصف|هجوم)\s+(?:\S+\s+){0,1}?(?:أمريكي\w*|أميركي\w*|إسرائيلي\w*)\s+(?:\S+\s+){0,4}?(?:إيران|ايران|" + _PLACE_AR + ")",
    r"(?:الجيش|(?:ال)?طيران|القيادة المركزية|القوات) (?:ال)?(?:أمريكي|أميركي|إسرائيلي)\w*\s+(?:\S+\s+){0,2}?(?:يقصف|قصف|يستهدف|استهدف|يضرب|ضرب|تقصف|تستهدف)\w*\s+(?:\S+\s+){0,4}?(?:إيران|ايران|" + _PLACE_AR + ")")
# The Revolutionary Guards and Iran's military boats, also when no Iranian place is named.
_GUARDS = r"(?:\birgc\b|\b(?:iran(?:ian|['\u2019]s)? )?revolutionary guards?\b|\biran(?:ian|['\u2019]s) guards?\b|\bguards['\u2019](?=\s)|\bguards (?=(?:navy|naval|base|site|commander|headquarters|missile|drone|depot|post))|\bquds force\b)"
_THEIRS = (r"(?:" + _GUARDS + r"(?!(?:['\u2019]s?)?\W+(?:\w+\W+){0,1}?(?:attacks?|strikes?|assault|barrage|raid|oil|cargo|tankers?|ultimatum|claims?|says?|warns?|vows?)\b)(?!\W+(?:drones?|missiles?|rockets?)\W*(?:$|[,;:]|over|near|off|above|in|on|at)\b)"
           r"|\b(?:iranian|irgc|guards) (?:[\w-]+ ){0,2}?(?:boats?|speedboats?|gunboats?|minelayers?|warships?|frigates?|corvettes?|submarines?|navy ships?|naval vessels?|(?:patrol|mine-?laying|missile|fast)[ -](?:attack )?(?:craft|vessels?))\b)")
_HARD = r"(?:" + _VERB + r"|kill(?:s|ed)?|s[iau]nks?|sunk|fire[sd]? (?:on|at)|opens? fire on|blow(?:s|n)? up|blew up|take(?:s|n)? out|took out)"
_HITS_GUARDS = _rx(
    "(?:" + _US + "|" + _ISR + r")(?:['\u2019]s)?(?:[^\w,;:]+(?!by\b|irgc|iran)[\w'\u2019-]+){0,6}?[^\w,;:]+" + _HARD + r"(?:[^\w,;:]+(?!by\b|irgc|from\b)[\w'\u2019-]+){0,5}?[^\w,;:]+(?:the )?" + _THEIRS,
    "(?:" + _US + "|" + _ISR + r")(?:['\u2019]s)?(?:[^\w,;:]+(?!by\b|irgc|iran)[\w'\u2019-]+){0,5}?[^\w,;:]+" + _NOUN + r"[^\w,;:]+(?:on|against|at)[^\w,;:]+(?:[\w'\u2019-]+[^\w,;:]+){0,3}?" + _THEIRS,
    _THEIRS + r"(?:[^\w,;:]+[\w'\u2019-]+){0,5}?[^\w,;:]+(?:killed|hit|struck|bombed|destroyed|sunk|attacked|targeted)[^\w,;:]+(?:by|in)[^\w,;:]+(?:\w+[^\w,;:]+){0,3}?(?:" + _US + "|" + _ISR + ")",
    r"(?:ضربة|ضربات|غارة|غارات|قصف|هجوم)\s+(?:\S+\s+){0,1}?(?:أمريكي\w*|أميركي\w*|إسرائيلي\w*)\s+(?:\S+\s+){0,5}?(?:ل|ال)?لحرس الثوري|(?:ضربة|ضربات|غارة|غارات|قصف|هجوم)\s+(?:\S+\s+){0,1}?(?:أمريكي\w*|أميركي\w*|إسرائيلي\w*)\s+(?:\S+\s+){0,5}?(?:الحرس الثوري|زوارق إيرانية)",
    r"(?:القوات|الجيش|الطيران|طائرات|مقاتلات|القيادة المركزية|البحرية)\s+(?:ال)?(?:أمريكي|أميركي|إسرائيلي)\w*\s+(?:\S+\s+){0,2}?(?:(?:ت|ي)قصف|قصفت?|(?:ت|ي)ستهدف|استهدفت?|(?:ت|ي)ضرب|ضربت?|(?:ت|ي)دمر|دمرت?|(?:ت|ي)غرق|أغرقت?)\s+(?:\S+\s+){0,5}?(?:الحرس الثوري|للحرس الثوري|زوارق إيرانية|زورقا إيرانيا)",
    r"(?:إسرائيل|اسرائيل|واشنطن|أمريكا|أميركا|الولايات المتحدة)\s+(?:(?:ت|ي)قصف|قصفت?|(?:ت|ي)ستهدف|استهدفت?|(?:ت|ي)ضرب|ضربت?|(?:ت|ي)دمر|دمرت?)\s+(?:\S+\s+){0,5}?(?:الحرس الثوري|للحرس الثوري|إيران\b|" + _PLACE_AR + ")")
_THIRD_PLACE = _rx(r"\b(?:iraqi?|syrian?|leban\w+|yemen\w*|sudan\w*|baghdad|basra|erbil|kirkuk|mosul|anbar|kurdistan|beirut|damascus|aleppo|homs|latakia|palmyra|deir (?:ez-?zor|al-?zour)|(?:al |al-|abu )?bu?kamal|sanaa|hodeidah|bekaa|red sea|gulf of aden|venezuela|africa)\b",
                   r"العراق|سوريا|لبنان|اليمن|السودان|بغداد|البصرة|أربيل|بيروت|دمشق|حلب|حمص|دير الزور|البوكمال|صنعاء|البحر الأحمر")
# Iran's own word that it hit US forces, with no word from the US or the host country.
_OWN_WORD = _rx(r"(?:" + _IR + r"|\bguards\b)(?:['\u2019]s?)?(?:[^\w,;:]+[\w'\u2019-]+){0,3}?[^\w,;:]+(?:says?|said|claims?|claimed|boasts?|announces?|announced|state (?:media|tv))\b", r"\b(?:claims?|says?|according to) (?:the )?(?:" + _IR + "|" + _GUARDS + ")", r"(?:^|\W)(?:tasnim|fars|irna|press tv|mehr)(?: news(?: agency)?)?\s*[:|]",
                r"(?:إيران|طهران|الحرس الثوري|تسنيم|فارس)(?:\s+الإيراني)? (?:تقول|يقول|تعلن|يعلن|أعلنت?|تزعم|يزعم|تتبنى|يتبنى)|وسائل إعلام إيرانية")
_HOST_WORD = _rx(r"\b(?:kuwait|bahrain|qatar|jordan|iraq|saudi arabia|uae|emirates)i?\b(?:[^\w,;:]+[\w'\u2019-]+){0,2}?[^\w,;:]+(?:says?|said|confirms?|confirmed|condemns?|condemned|denounces?|intercepts?|intercepted|accuses?|summons|reports?)\b", r"(?:الكويت|البحرين|قطر|الأردن|العراق|السعودية|الإمارات) (?:تدين|تؤكد|تعلن|تستنكر|تعترض|تتهم)")
# "Iran accuses the US of bombing Hengam": the other side's word, so at most a claim.
_ACCUSES = _rx(_IR + r"(?:\W+[\w'\u2019-]+){0,3}?\W+(?:accus\w+|blam\w+)\W+(?:the )?(?:" + _US + "|" + _ISR + r")\W+(?:of|for)\W+(?:\w+\W+){0,2}?(?:bombing|striking|attacking|hitting|targeting|shelling|strikes?|attacks?|airstrikes?)\b(?:\W+[\w'\u2019-]+){0,3}?\W+(?:" + _SOIL + "|" + _GUARDS + ")")
# Talk about strikes that already happened: protests, votes, costs, repairs.
_TALK = _rx(r"\b(?:investigat\w*|inquiry|probe|footage|videos?|images?|satellite|costs?|rebuil\w*|repair\w*|review|study|survey|lessons?|failures?)\b")
_FROM_BASE = _rx(r"\bfrom (?:\w+ ){0,2}?(?:u\.?s\.?|american|ali al.?salem|al.?udeid|bases?|camps?)(?!\w)")
_COMMENT = _rx(r"\b(?:footage|protest\w*|rall(?:y|ies)|march(?:es|ed)? against|condemn\w*|denounc\w*|criticiz\w*|criticis\w*|costs?|rebuil\w*|repair\w*|satellite|bills?|resolution|senat\w*|congress\w*|lawmakers?|votes?|voted|legal\w*|illegal|lawful\w*|investigat\w*|inquiry|probe|war crimes?|survey|report finds|study|review|reopen\w*|recover\w*|defends?|defended|backs|support\w*|oppos\w*|lessons?|impact|effects?)\b")
# Iran on US forces. Attacks on bases go through iraq_hold.iran_hits, the house reader for them.
_IRAN_HITS_SHIP = _rx(_IR + r"(?:['\u2019]s)?(?:\W+[\w'\u2019-]+){0,4}?\W+(?:strikes?|struck|hits?|attacks?|attacked|fire[sd]? (?:[\w-]+ ){0,3}?(?:at|on)|launch(?:es|ed)? (?:[\w-]+ ){0,4}?(?:at|on|against)|target(?:s|ed)?)(?:\W+[\w'\u2019-]+){0,3}?\W+(?:(?<![\w.])u\.?s\.?|american)\W+(?:\w+\W+){0,1}?(?:navy|bases?|airbases?|embassy|consulate|patriot|radar|naval|warships?|destroyers?|carrier|aircraft carrier|ships?|vessels?|frigate|jets?|troops|marines|soldiers|forces|sailors)\b", _IR + r"(?:['\u2019]s)?(?:\W+[\w'\u2019-]+){0,4}?\W+(?:strikes?|struck|hits?|attacks?|attacked|fire[sd]? (?:[\w-]+ ){0,3}?(?:at|on)|launch(?:es|ed)? (?:[\w-]+ ){0,4}?(?:at|on|against)|target(?:s|ed)?)(?:\W+[\w'\u2019-]+){0,2}?\W+(?:uss [a-z]\w+|(?:ali )?al.?salem|(?:camp )?arifjan|al.?udeid|al.?dhafra|prince sultan air|tower 22)")

# ── Words that are not an event ─────────────────────────────────────────
_NOT_YET = _rx(r"\b(?:could|would|should|will|may|might|if|unless|weigh\w*|mull\w*|consider\w*|plans?|planned|planning|prepar\w*|options?|threat\w*|fears?|risk\w*|possible|potential\w*|ready to|poised|about to|urg(?:e|es|ed|ing)|calls? (?:for|on)|called (?:for|on)|appeal\w*|"
               r"imminent(?:ly)?|decid(?:es?|ed) (?:to|on)|decisions? to|den(?:y|ies|ied)|false\w*|rumou?r\w*|reject\w*|rules? out|ruled out|no longer|never|backtrack\w*|retract\w*|calls? off|called off|postpone\w*|halts? plans?|averts?|averted|foil\w*|thwart\w*|simulat\w*|war ?game\w*|predict\w*|odds|bet(?:s|ting|tors)?|polymarket|kalshi|poll|forecast\w*|outlook|scenario\w*)\b",
               r"قد |ربما|(?:ت|ي)درس |يهدد|تهدد|تهديد|احتمال|تنفي(?!ذ)|ينفي|نفت|نفى|يدعو|تدعو|دعوات|يعتزم|تعتزم|سوف|خطة|خطط|(?:استئناف|تجدد|تكرار|أي) (?:\S+ ){1,6}?س[يتن](?!ستان|ريك)\w{2,}|(?:إذا|في حال) (?:\S+ )?(?:استؤنف|تجدد|هاجم|ضرب|قصف)\w*")
_VOWS = _rx(r"\b(?:warn\w*|vow\w*|intercept\w*|promis\w*|pledg\w*)\b", r"تحذر|يحذر|تتوعد|يتوعد")
_OLD = _rx(_H._OLD.pattern, r"\b(?:months? (?:ago|after|since|on)|in (?:january|february|march|april|may|june|july|august|september|october)|(?:february|march|april|june|july|august) (?:strikes?|attacks?|truce|ceasefire|war)|look(?:ing)? back|recap|year in review|remember\w*|so far|day \d+ of|what happened|takeaways|key moments)\b")
# "Oil falls after US strikes on Iran" reports the oil price, and not a new strike.
_BACKGROUND = _rx(r"\b(?:(?:days?|weeks?|months?|hours?) )?(?:after|following|since|amid|despite|before|over(?=\s+\w)|in (?:response|retaliation|reply) (?:to|for)|in the wake of|as revenge for|because of|due to)\b[^,;:]*", r"(?:بعد|عقب|منذ|وسط|رغم|ردا على|رداً على)\s[^،؛:]*")
# "Iran says", "Tehran claims", "Iranian media report": one side's word.
_IRAN_SAYS = _rx(r"(?:" + _IR + r"|\btasnim\b|\bfars\b|\birna\b|\bpress tv\b)(?:[^\w,;:]+[\w'\u2019-]+){0,3}?[^\w,;:]+(?:says?|said|claims?|claimed|reports?|reported|alleg\w*|accus\w*|blam\w*|condemn\w*|denounc\w*|slams?|media|state tv|tv|protests?|complain\w*)\b", r"(?:^|\W)(?:tasnim|fars|irna|press tv|mehr)(?: news(?: agency)?)?\s*[:|]", r"\b(?:alleged(?:ly)?|reported(?:ly)?|unconfirmed|suspected|apparent)\b",
                r"(?:إيران|طهران|الحرس الثوري|تسنيم|فارس) (?:تقول|تعلن|يعلن|تتهم|تدين|تزعم)|وسائل إعلام إيرانية|مزعوم|(?:تسنيم|فارس|إرنا|مهر)\s*:")
_CONFIRMED = _rx(r"\b(?:u\.?s\.?|centcom|pentagon|trump|american|military|white house)(?!\w)(?:\W+[\w'\u2019-]+){0,2}?\W+(?:confirm\w*|says? (?:it|its|the military|forces)|said (?:it|its)|acknowledg\w*|announc\w*|officials? (?:say|said|confirm\w*))\b")

# ── A ceasefire between the two ─────────────────────────────────────────
_PAIR = r"(?:(?:the )?(?<![\w.])(?:u\.?s\.?|united states|america|washington|trump)[^\w:;]+(?:and\W+)?(?:the )?(?:iran|tehran)|\b(?:iran|tehran)[^\w:;]+(?:and\W+)?(?:the )?(?:u\.?s\.?|united states|america|washington|trump))(?!\w)"
_STOP = r"(?:cease-?fire|cease fire|truce|cessation of hostilities|halt (?:to|in) (?:the )?(?:fighting|hostilities)|end (?:to )?(?:the )?(?:war|hostilities|fighting))"
_ONLY_TALK = r"(?!['\u2019]?s?\W+(?:talks?|negotiat\w*|proposals?|terms|framework|plans?|offers?|deadlines?|discussions?|mechanism|hopes?|bids?|push|efforts?|calls?|monitor\w*|roadmap|conditions?|demands?|draft|text|line|violat\w*))"
_TRUCE = _rx(
    _PAIR + r"(?:\W+(?!not\b|fail)[\w'\u2019-]+){0,2}?\W+(?:agree[sd]?|reach(?:es|ed)?|sign(?:s|ed)?|accept(?:s|ed)?|announce[sd]?|declare[sd]?|seal(?:s|ed)?|extend(?:s|ed)?|begin|start|enter(?:s|ed)?)(?:\W+(?!talks\b|on\b)[\w'\u2019-]+){0,4}?\W+" + _STOP + _ONLY_TALK,
    _PAIR + r"\W+(?:\w+\W+){0,1}?" + _STOP + _ONLY_TALK + r"(?:\W+[\w'\u2019-]+){0,2}?\W+(?:takes? effect|took effect|(?:has |have )?taken effect|begins?|began|starts?|started|(?:comes?|came|goes|went|enters?|entered) into (?:force|effect)|in effect|in force|holds?|holding|extended|announced|agreed|reached|signed)\b",
    _STOP + r"\W+between\W+" + _PAIR + r"(?:\W+[\w'\u2019-]+){0,2}?\W+(?:takes? effect|took effect|(?:has |have )?taken effect|begins?|began|starts?|(?:comes?|came|goes|went|enters?|entered) into (?:force|effect)|holds?|holding|extended|agreed|reached|signed)\b",
    r"(?:بدء|دخول|سريان) (?:\S+ ){0,2}?(?:وقف إطلاق النار|الهدنة|هدنة) (?:\S+ ){0,3}?بين (?:الولايات المتحدة|واشنطن|أمريكا|أميركا|إيران|طهران) و(?:إيران|طهران|الولايات المتحدة|واشنطن|أمريكا|أميركا)",
    r"(?:واشنطن|الولايات المتحدة|أمريكا|أميركا|إيران|طهران) و(?:إيران|طهران|واشنطن|الولايات المتحدة|أمريكا|أميركا) (?:تتفقان|يتفقان|تعلنان|يعلنان|توقعان) (?:\S+ ){0,3}?(?:وقف إطلاق النار|هدنة|الهدنة)")
# A third country or a mediator who reports it is not one of the two sides.
_THIRD = _rx(r"^(?:(?:mediators?|sources?|qatar|pakistan|oman|egypt|turkey|t[u\u00fc]rkiye|china|switzerland|un|un chief|france|reuters|report)(?:['\u2019]s \w+)?(?: \w+)? (?:says?|said|announces?|announced|confirms?|confirmed)|breaking|report)\W+", r"[,;:\u2013\u2014-]+\s*(?:mediators?|sources?|qatar|pakistan|oman|egypt|turkey|china|switzerland|un)(?: \w+){0,2}? (?:says?|said|announces?|announced|confirms?|confirmed)\W*$")
_NOT_AGREED = _rx(r"\b(?:no|not|n['\u2019]t|fail\w*|without|nowhere|yet|near(?:s|ing)?|close to|closer|edge|edging|inch\w*|verge|brink|hop(?:e|es|ing)|seek\w*|want\w*|demand\w*|discuss\w*|negotiat\w*|says?|said|claims?|claimed|insists?|told|tells?|propos\w*|offer\w*|draft|push\w*|try|tries|stall\w*|reportedly|starting|beginning|effective (?:from )?(?:mon|tues|wednes|thurs|fri|satur|sun|tomorrow)\w*|from (?:mon|tues|wednes|thurs|fri|satur|sun|tomorrow)\w*|on (?:mon|tues|wednes|thurs|fri|satur|sun)day)\b", r"لا |لم |لن |يقول|تقول")
_SIDE = r"(?:" + _US + "|" + _IR + r")"
_SIDE_SAYS_TRUCE = _rx(
    _SIDE + r"(?:\W+[\w'\u2019-]+){0,3}?\W+(?:announce[sd]?|declare[sd]?|accept(?:s|ed)?|agree[sd]?)\b[^.;]*?" + _STOP,
    _SIDE + r"(?:\s*:|(?:\W+[\w'\u2019-]+){0,3}?\W+(?:says?|said|claims?|claimed)\b)[^.;]*?\b(?:accept(?:s|ed)?|agree[sd]?|reached|signed|in effect|in force|holds?|holding)\b[^.;]*?" + _STOP,
    _SIDE + r"(?:\s*:|(?:\W+[\w'\u2019-]+){0,3}?\W+(?:says?|said|claims?|claimed)\b)[^.;]*?" + _STOP + r"[^.;]*?\b(?:accepted|agreed|reached|signed|in effect|in force|holds?|holding|starts?|started|begins?|began)\b")
_OVER = _rx(
    r"(?:" + _STOP + r"|\bmemorandum\b|\bmou\b)(?:\W+[\w'\u2019-]+){0,3}?\W+(?:over|collaps(?:es|ed|ing)|ends|ended|(?:breaks?|broke|broken) down|(?:falls?|fell) apart|dead|expire[sd]?|in tatters|finished|terminated|scrapped|broken)\b",
    r"\b(?:ends?|ended|scraps?|scrapped|terminat(?:es|ed)|abandon(?:s|ed)?|tears? up|tore up|quits?|withdr(?:aws?|ew) from)\W+(?:\w+\W+){0,3}?" + _STOP + r"\b(?!\W+(?:talks?|negotiat\w*))", r"(?:انهيار|انتهاء) (?:وقف إطلاق النار|الهدنة)")
_OTHER_WAR = _rx(r"\b(?:leban\w+|he[sz]bollah|hi[zs]b[ao]llah|gaza|hamas|ukrain\w*|russia\w*|putin|zelensk\w*|houthis?|yemen\w*|saudi\w*|syria\w*|sdf|kurd\w*|sudan\w*|congo|pakistan-india|india|thai\w*|cambodia\w*|armenia\w*|azerbaijan\w*)\b", r"لبنان|حزب الله|غزة|حماس|أوكرانيا|روسيا|الحوثي\w*|اليمن|السعودية|سوريا|السودان")
_OTHER_PAIR = _rx(r"\bisrael(?:i)?\W+(?:and\W+)?iran\w*\W+(?:\w+\W+){0,2}?" + _STOP, r"\biran(?:ian)?\W+(?:and\W+)?israel\w*\W+(?:\w+\W+){0,2}?" + _STOP, _STOP + r"\W+between\W+(?:iran\W+and\W+israel|israel\W+and\W+iran)")

_SHORT_OF = _rx(r"\b(?:short of|instead of|rather than|avoid\w*)\b")
# "Hits Iran with tariffs" and "strikes a new tone on Iran" use no weapon.
_NO_FORCE = _rx(r"\b(?:strikes?|struck) (?:a |an |the |his |her |its )?(?:\w+ )?(?:tone|deal|agreement|bargain|accord|pact|balance|note|stance|chord)\b", r"\b(?:tariffs?|sanctions?|sanctioned|embargo|cyber ?attacks?|cyber|hack\w*|lawsuit|criticis\w*|verbal|speech|rhetoric|human rights|visa\w*|airline|workers?|union|pilots?|walkout|earthquake|quake|storm|rain|floods?)\b", r"\bwe(?:['\u2019]ve)? (?:have )?(?:hit|struck|bombed|attacked)\b")
# "US think tank says": the US here is an address, and not the one who acts.
_US_GROUP = _rx(r"\b(?:(?<![\w.])u\.?s\.?(?!\w)|american|washington|israeli)(?:-based)? (?:think[- ]?tanks?|institutes?|watchdogs?|monitors?|monitoring groups?|rights groups?|researchers?|analysts?|experts?|scientists?|universit(?:y|ies)|newspapers?)\b")
_LOW = _rx(r"\b(?:no|not|stops? short of|short of|instead of|rather than|avoid\w*)\b")


# ── Strike words that are talk ──────────────────────────────────────────
# "Bessent hits out at the IRGC", "Tehran hits back at US claims", "Trump attacks Iran's record". These
# words are taken out before the event patterns read the headline, so a real strike in the same headline counts.
_THING = _rx(r"\b(?:bases?|sites?|facilit(?:y|ies)|plants?|depots?|bunkers?|tunnels?|radars?|launch(?:ers?|pads?)|batter(?:y|ies)|air defen[cs]es?|airfields?|airbases?|airports?|ports?|piers?|docks?|terminals?|hangars?|barracks|headquarters|hq|compounds?|camps?|garrisons?|positions?|posts?|targets?|boats?|speedboats?|gunboats?|ships?|warships?|vessels?|frigates?|corvettes?|destroyers?|carriers?|minelayers?|submarines?|islands?|convoys?|trucks?|stockpiles?|troops|soldiers|sailors|marines|fighters|missiles?|rockets?|drones?|uavs?|torpedo\w*|munitions?|warplanes?|jets?|bombers?|b-?2s?|tomahawks?|air ?strikes?|strikes|bombs?|bombing|explosions?|killed|dead|wounded|injured|overnight)\b|\b" + _PLACE + r"\b",
             r"قاعدة|قواعد|موقع|مواقع|منشأة|رادار|صواريخ|مسيرات|زوارق|طائرات|غارات|ضربات")
_ABOUT_WORDS = _rx(r"\b(?:claims?|remarks?|comments?|critic\w*|accusations?|allegations?|threats?|warnings?|statements?|rhetoric|narratives?|propaganda|lies|lying|letters?|proposals?|offers?|demands?|posts? on|tweets?|speech(?:es)?|insults?|taunts?|media|coverage|reports?|record|plans?|polic(?:y|ies)|stance|hypocrisy|double standards?|behaviou?r|presence|build-?up|deployment|role|sanctions?|deal|talks|program(?:me)?|ambitions?|editorial|op-ed|interview|calls? for|crackdown|leadership|leaders?)\b")
_SPEAKER = (r"(?:\b(?:trump|vance|rubio|hegseth|bessent|witkoff|waltz|biden|netanyahu|katz|sa['\u2019]?ar|gantz|lapid|bennett|araghchi|pezeshkian|khamenei|ghalibaf|qalibaf|baghaei|baqaei|larijani|zarif|starmer|macron|merz|guterres|grossi|graham|cruz|leavitt"
            r"|presidents?|prime minister|ministers?|ministry|secretary|spokes\w+|envoys?|ambassadors?|diplomats?|senators?|lawmakers?|congress\w*|senate|parliament\w*|speaker|mps?|officials?|chief|advis[eo]rs?|treasury|state department|justice department|doj|white house|democrats?|republicans?|media|newspapers?|editorials?|op-eds?|analysts?|experts?|critics|activists?|cleric|imam|judge|court|un|iaea)\b)")
_TALK_IDIOM = _rx(
    r"\b(?:hit|hits|hitting|lash|lashes|lashed|lashing) out\b(?: (?:at|against|over|on))?",
    r"\bwars? of words\b", r"\bbombshells?\b", r"\b(?:takes?|took|taking) (?:direct )?aim\b",
    r"\bunder fire (?:over|for|from (?:\w+ ){0,2}?(?:critics|lawmakers|democrats|republicans|congress|senators?|media|rights|allies|mps?|families|un))\b",
    r"\bverbal (?:attacks?|strikes?|assaults?|fire|broadsides?)\b", r"\b(?:attacks?|assaults?|strikes?) on (?:the |his |her |their )?(?:record|reputation|character|credibility|press|judiciary|democracy|free speech)\b",
    r"هجوم(?:ا|اً)? (?:\S+ ){0,3}?(?:لاذع|حاد|لفظي|كلامي)\w*", r"حرب (?:كلامية|تصريحات)")
_ANSWER = _rx(r"\b(?:hit|hits|hitting|fire|fires|fired|firing|strike|strikes|struck|striking|punch|punches|punched) back\b")
_SLAM = _rx(r"\b(?:slam|slams|slammed|slamming|blasts|blasted|blasting)\b")
_AT_WORDS = _rx(_SPEAKER + r"(?:['\u2019]s)?(?:[^\w,;:]+[\w'\u2019-]+){0,3}?[^\w,;:]+(attacks|attacked|attacking|hits|targets|targeted|pounds|pounded|destroys|shreds|hammers|hammered)\b")
_WEAPON = _rx(r"\b(?:missiles?|drones?|rockets?|bombs?|air ?strikes?|strikes?|jets?|warplanes?|bombers?|navy|centcom|military|army|air force|idf|forces|shells?|torpedo\w*)\b")
# Hits that no country made: "tankers hit mines". And money: "US targets IRGC oil network".
_MINES = _rx(r"\b(?:hit|hits|hitting|struck|strikes?|striking) (?:by )?(?:an? |the )?(?:\w+ ){0,2}?(?:sea |naval |drifting |floating )?mines?\b(?!-| (?:lay|storage|depot|stock\w*|factory|layers?|warehouse))")
_MONEY = _rx(r"\b(?:target(?:s|ed|ing)?|hits?|hitting|strikes?|struck|attack(?:s|ed)?|pound(?:s|ed)?)\b(?:[^\w,;:]+[\w'\u2019-]+){0,6}?[^\w,;:]+(?:financ\w*|funding|funds|revenues?|procurement|smuggling|(?:oil|supply|money|shipping|crypto|procurement|business) networks?|front compan\w+|shell compan\w+|shadow fleet|exports|crypto\w*|frozen assets|businesses|bank accounts?)\b",
             r"\b(?:target(?:s|ed|ing)?|hits?|hitting|strikes?|struck|slap(?:s|ped)?)\b[^,;:]*?\bwith (?:[\w-]+ ){0,4}?(?:label|designation|charges?|indictments?|bans?|fines?|penalt\w+|lawsuits?|restrictions|bount(?:y|ies)|rewards?|measures|listing|legislation|bill)\b")
# A strike that is already past, inside news about repair or a visit: "Iran restores Natanz site bombed by US".
_LATER = (r"\b(?:restor\w*|re-?open\w*|re-?build\w*|rebuilt|repair\w*|renovat\w*|reactivat\w*|re-?start\w*|resum\w*|recover\w*|clear\w*|excavat\w*|dig\w*|bur(?:y|ies|ied)|cover\w*|inspect\w*|visit\w*|tour\w*|access\w*|return\w*|enter\w*|examin\w*|photograph\w*|show\w*|reveal\w*|monitor\w*|work|activity|rubble|iaea|watchdog|satellite)\b")
_HIT_BEFORE = r"(?:bombed|hit|struck|damaged|destroyed|attacked|targeted)"
_PAST_SITE = _rx(_LATER + r"[^;]*?\b" + _HIT_BEFORE + r"(?:\W+(?:\w+\W+){0,2}?)(?:by|in|during)\b", r"(?:\bthe|\bits|\biran['\u2019]s|\bat|\bof|^)\W+(?:\w+\W+){0,1}?" + _HIT_BEFORE.replace('hit|struck|', '') + r"(?:-out)? (?:\w+ ){0,3}?(?:sites?|facilit(?:y|ies)|plants?|bases?|reactors?|ports?)\b(?=.*" + _LATER + ")",
                 _PLACE + r"\W+(?:\w+\W+){0,2}?" + _HIT_BEFORE + r" by [^,]*, (?:is|are|was|were|has|have|will|re-?opens?|resumes?|restarts?)\b")
# Without a named place, a word like "hits" needs a thing that it hit.
_STRONG = _rx(r"\b(?:air ?strikes?|strikes?|struck|bomb(?:s|ed|ing|ings|ardment)?|raids?|destroy(?:s|ed|ing)?|obliterat\w*|flatten\w*|shell(?:s|ed|ing)|sank|sinks?|sunk|torpedo(?:es|ed)?|kill(?:s|ed)?|in ruins|slam(?:s|med)? into)\b", r"[\u0600-\u06ff]")


# Lists, courts and spies: "leaked IRGC target list", "Iran executes man accused of guiding Israeli strike".
_PAPER = _rx(r"\btarget(?:ing)? (?:lists?|bank|practice|date|price|folders?|packages?)\b", r"\bstrikes? (?:memos?|leaks?|leaked|chats?|planning|scandal|hearing|inquiry)\b", r"\b(?:execut(?:es|ed)|hang(?:s|ed)|sentence[sd]?|convict\w*|indict\w*|jail(?:s|ed)|arrest\w*|detain\w*|charge[sd]|on trial|trial of|sues?|sued)\b[^;]*?\b(?:over|for|of|with|after|in)\b")
_DENIED = _rx(r"(?:[,;]| as| but| while)\s*(?:the )?(?:" + _US + r"|" + _IR + r")\s+(?:\w+\s+){0,2}?(?:den(?:y|ies|ied)\b.*|calls? (?:\w+ ){0,3}?(?:false|untrue|a lie|baseless)\b.*|rejects? (?:the |iran\S* )?(?:claim|report)\b.*)", r"\s+و?(?:واشنطن|القيادة المركزية|البنتاغون|الجيش الأمريكي)\s+(?:ت|ي)نفي.*")


def _talk_out(h):
    """The headline without the strike words that are only talk."""
    def rest(m):
        end = min([i for i in (h.find(c, m.end()) for c in ',:;|') if i > 0] or [len(h)])
        return h[m.end():end]

    def answer(m):                            # "hits back at US claims" is talk, "hits back at US base" is not
        after = rest(m)
        return m.group(0) if _THING.search(after) and not _ABOUT_WORDS.search(after) else 'answers'

    def slam(m):                              # "Iranian missile slams into US base" is not talk
        if re.match(r'\W+into\b', h[m.end():], re.I):
            return m.group(0)
        before = h[max(h.rfind(c, 0, m.start()) for c in ',;:|') + 1:m.start()]
        if m.group(0).lower().startswith('blast'):
            thing = _THING.search(rest(m)) and not _ABOUT_WORDS.search(rest(m)) and not re.search(_SPEAKER, before, re.I)
        else:
            thing = _WEAPON.search(before) and not re.search(_SPEAKER, before, re.I)
        return m.group(0) if thing else 'speaks'

    def at_words(m):
        after = rest(m)
        return m.group(0) if _THING.search(after) and not _ABOUT_WORDS.search(after) else m.group(0)[:-len(m.group(1))] + 'speaks'

    out = _TALK_IDIOM.sub('speaks', h)
    for rx, fn in ((_ANSWER, answer), (_SLAM, slam), (_AT_WORDS, at_words)):
        h = out                               # the helpers read the current text
        out = rx.sub(fn, h)
    return _MINES.sub('mine blast', out)


# ── The loose reading: who, what and where, in any word order ───────────
# The patterns above need one word order. This reading catches the rest: "Kharg pier in ruins after US
# bombardment". It needs a named Iranian place or the Guards, and it stops when the headline has a second
# possible target, like a US base or another country.
_WHO_US = _rx(_US, r"\b(?:hegseth|b-?2s?|tomahawks?|u\.?s\.? navy)\b", _US_AR)
_WHO_ISR = _rx(_ISR, r"إسرائيل\w*|اسرائيل\w*|تل أبيب")
_FORCE = _rx(r"\b(?:air ?)?strikes?\b(?! (?:group|force|eagle|deal))", r"\b(?:struck|bomb(?:s|ed|ing|ings|ardment)?|hits?|pound(?:s|ed|ing)?|destroy(?:s|ed|ing)?|raids?|obliterat\w*|flatten\w*|level(?:s|led)|shell(?:s|ed|ing)?|attack(?:s|ed)?|target(?:s|ed)?|sank|sinks?|sunk|blast(?:s|ed)?|crippl(?:es|ed)|torpedo(?:es|ed)?|damag(?:es|ed)|fire[sd]? on|took out|takes? out|taken out|wip(?:es?|ed) out|knock(?:s|ed) out|in ruins|kill(?:s|ed)?|slam(?:s|med)? into)\b",
             r"ضرب\w*|(?:ت|ي)ضرب|غارة|غارات|قصف\w*|(?:ت|ي)قصف|هجوم|هجمات|استهد\w+|(?:ت|ي)ستهدف|تدمير|دمر\w*|(?:ت|ي)دمر|أغرق\w*|إغراق|(?:ت|ي)قتل|مقتل|(?:ت|ي)صيب|أصاب\w*")
_THEIR_PLACE = _rx(r"\b(?!tehran)" + _PLACE + r"\b", r"\b(?:in|on|at|near|hits?|struck|strikes?|bombs?|bombed|pounds?|over|across) (?:\w+ ){0,2}?tehran\b", _GUARDS, _PLACE_AR, r"الحرس الثوري|للحرس الثوري|زوارق إيرانية")
_THEY_ACT = _rx(r"(?:" + _IR + "|" + _GUARDS + r")(?:['\u2019]s?)?(?:\W+(?!hit\b|struck\b)[\w'\u2019-]+){0,2}?\W+(?:strikes|attacks|fires|launches|fired|launched|attacked|targets|harass\w*|seizes?|holds?|unveils?|downs?|shoots?|shot|warns?|vows?)\b", r"(?:إيران|الحرس الثوري)(?:\s+الإيراني)?\s+(?:(?:ت|ي)قصف|(?:ت|ي)ستهدف|(?:ت|ي)هاجم|(?:ت|ي)ضرب|(?:ت|ي)طلق|استهدف|يهدد|تهدد)")
_THEIR_LOSS = _rx(r"\b(?:sanction\w*|tariff\w*|seiz\w*|arrest\w*|charg(?:es|ed)|talks?|deal|visit\w*|cyber\w*|hack\w*|spy|spies|espionage|earthquake|flood\w*|protest\w*|strike by|workers|union|embassy|tankers?|oil cargo|intercept\w*|escort\w*|unveil\w*|able to|capable of|within range|test-?fir\w*|drill\w*|exercise\w*)\b", r"عقوبات|مفاوضات|اعتقال|احتجاز|ناقلة|اعتراض|مناورات|احتجاج\w*")
_GULF = _rx(r"\b(?:kuwait\w*|bahrain\w*|qatar\w*|jordan\w*|saudi\w*|uae|emirat\w*|oman\w*|azerbaijan\w*|turk\w*|pakistan\w*)\b", r"الكويت|البحرين|قطر|الأردن|السعودية|الإمارات|عمان|تركيا|باكستان")
# Iran's missiles and drones on US forces, in any word order.
_US_TARGET = _rx(_H._US_SITE.pattern, r"\b(?:u\.?s\.?|american)(?!\w) (?:\w+ ){0,2}?(?:sailors?|marines?|warships?|destroyers?|carriers?|ships?|headquarters|fleet|airmen|personnel|navy|radars?)\b", r"\bfifth fleet\b|\bain al.?asad\b|\buss [a-z]\w+|\b(?:destroyer|warship|aircraft carrier)\b(?=.*\b(?:navy|pentagon|centcom|u\.?s\.?)\b)", r"الأسطول الخامس|عين الأسد|العديد|مدمرة أمريكية|سفينة حربية أمريكية|بارجة أمريكية|سفينة أمريكية")
_ON_THEM = _rx(r"\biranian (?:[\w-]+ ){0,3}?(?:missiles?|drones?|rockets?|barrage|attack|strikes?|fire|salvo)\b", r"\b(?:from|by) (?:the )?(?:" + _IR + "|" + _GUARDS + ")", r"(?:" + _IR + "|" + _GUARDS + r")(?:['\u2019]s?)?\W+(?:\w+\W+){0,2}?(?:missiles?|drones?|rockets?|barrage|hit|struck|attacked|strikes|attacks|targets|fires|claims?|says?)\b", r"(?:إيران|الحرس الثوري)(?:\s+الإيراني)?\s+(?:\S+\s+)?(?:(?:ت|ي)قصف|قصفت?|(?:ت|ي)ستهدف|استهدف\w*|(?:ت|ي)هاجم|(?:ت|ي)ضرب|(?:ت|ي)طلق)|الحرس الثوري (?:يقول|يعلن|أعلن) (?:إنه |أنه )?استهد\w+|(?:هجوم|صواريخ|صاروخ|مسيرات|مسيرة|قصف)\s+إيراني\w*|بصواريخ إيرانية")
_STRUCK = _rx(_FORCE.pattern, r"\b(?:slam(?:s|med)?|rain(?:s|ed)?|land(?:s|ed)?|crash(?:es|ed)? into|under (?:attack|fire)|fire(?:s|d)? (?:at|on)|wound(?:s|ed)?|injur(?:es|ed))\b")


def _loose_us(fact, h):
    """'us' or 'israel' when the headline names who, a strike and an Iranian place or the Guards."""
    if not (_FORCE.search(fact) and _THEIR_PLACE.search(fact)) or _US_TARGET.search(re.sub(r"\bby (?:an? |the )?(?:u\.?s\.?|american)(?!\w)[^,;:]*", ' ', fact, flags=re.I)) or _THEY_ACT.search(fact):
        return ''
    if _THEIR_LOSS.search(fact) or _THIRD_PLACE.search(h) or _GULF.search(fact) or _COMMENT.search(re.sub(r"\b(?:condemn|denounc)\w*", ' ', fact, flags=re.I)):
        return ''
    if not _STRONG.search(fact) and not _THING.search(fact):
        return ''
    if _VOWS.search(fact) or _NO_FORCE.search(fact) or _H._WORDS_ONLY.search(fact) or _H._MILITIA.search(_H._PRO_IRAN.sub(' ', h)):
        return ''
    return 'us' if _WHO_US.search(fact) else ('israel' if _WHO_ISR.search(fact) else '')


def _loose_iran(fact, h):
    return bool(_US_TARGET.search(fact) and _ON_THEM.search(fact) and _STRUCK.search(fact) and not _THEIR_LOSS.search(fact) and not _VOWS.search(fact) and not _NO_FORCE.search(fact))


# ── Large operations again ──────────────────────────────────────────────
# This is the only reading that moves a level (Iran to L5, the US to L4), so it is the strictest one.
# The headline must say all four: who (the US or Israel), force, a large size, and Iran as the place.
# Any word from _NOT_WAR stops it. In a real war hundreds of headlines pass, so a missed one costs little.
_OPS = r"(?:operations?|campaign|air ?strikes|strikes|raids|offensive|bombing|bombardment|assault|attacks?|combat|blitz|barrage|waves?|fighting|war|hostilities)"
_BIG = r"(?:major|large-scale|large|full-scale|full scale|full-blown|full-force|all-out|massive|sustained|wide-scale|wide-ranging|widespread|sweeping|huge|extensive|biggest|largest|heaviest|heavy|intense|relentless|blistering|broad)"
_NUM = r"(?:dozens|scores|hundreds|thousands|(?:more than |over |some |at least |about |nearly )?(?:[5-9]\d|\d{3,}|\d,\d{3}))"
_NTH = r"(?:second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|\d+(?:nd|rd|th))"
# "US strikes Iran again" and "US resumes strikes" have no size: they can be one more limited strike.
_SIZE = _rx(
    r"\b" + _BIG + r"['\u2019]?(?:[^\w,;:]+[\w'\u2019-]+){0,2}?[^\w,;:]+" + _OPS + r"\b", r"\b" + _BIG + r"[ -]scale\b",
    r"\b" + _NUM + r" (?:of )?(?:[\w'\u2019-]+ ){0,3}?(?:targets?|sites?|bases|munitions|bombs|missiles|tomahawks?|jets|warplanes|aircraft|sorties|strikes|locations|launchers)\b",
    r"\b(?:war|campaign|combat|offensive|hostilities)\b(?:[^\w,;:]+[\w'\u2019-]+){0,3}?[^\w,;:]+(?:resum(?:es?|ed)|restart(?:s|ed)?|reignit(?:es|ed)|erupts?|erupted|begins? again|is back|again)\b",
    r"\b(?:resum(?:es?|ed|ing)|restart(?:s|ed|ing)?|renew(?:s|ed)|relaunch(?:es|ed)?|return(?:s|ed) to|back (?:at|to))\b(?:[^\w,;:]+[\w'\u2019-]+){0,3}?[^\w,;:]+(?:war|campaign|combat|offensive|hostilities|full-scale fighting)\b",
    r"\b(?:fresh |new )?waves of (?:\w+ ){0,2}?(?:air ?strikes|strikes|attacks|raids|bombing|bombers)\b",
    r"\b(?:cities|sites|targets|bases|strikes|air ?strikes|raids|provinces) (?:right )?across (?:\w+ )?iran\b", r"\biranian cities\b",
    r"\b(?:campaign|assault|offensive|bombardment|bombing)\b(?:[^\w,;:]+[\w'\u2019-]+){0,3}?[^\w,;:]+enters? (?:its |a |the )?" + _NTH + r" (?:day|week|night)\b",
    r"واسع\w* النطاق|واسعة|مكثف\w*|ضخم\w*|كبرى|شامل\w*|عشرات|مئات|أكثر من \d{2,}|موجة (?:جديدة|ثانية|ثالثة)|استئناف (?:الحرب|العمليات|القصف|الغارات)|(?:ت|ي)ستأنف")
# Days in a row are not a size by themselves: the US struck one coast for ten days in November and December.
# They count when the headline names Tehran or two or more places.
_DAYS = _rx(r"\b" + _NTH + r" (?:(?:straight|consecutive|successive) )?(?:day|night|wave|round|week)\b", r"لليوم (?:الثاني|الثالث|الرابع|الخامس)|لليلة (?:الثانية|الثالثة|الرابعة)")
# A total or a look back: "10,800 strikes in Iran in 2026 war".
_PAST_WAR = _rx(r"\bin (?:the )?20\d\d\b", r"\b20\d\d (?:\w+ )?(?:war|campaign|conflict|strikes|operations?|offensive)\b")
_CAPITAL = _rx(r"\b(?:tehran|iranian capital)\b", r"طهران")
# The US and Israel striking Iran together is how this war began in February 2026, so it is large without a size
# word: "US, Israel launch new strikes against Iran". The headline must tell it as news of now, with both as the
# ones who strike. A past tense alone ("US and Israel struck Iran") can be a story that looks back.
_BOTH = r"(?:\bu\.?s\.?|\bunited states|\bamerica)(?: and|,| &|-| ?/) ?israel(?:i(?: regime)?)?\b|\bisrael(?: and|,| &|-| ?/) ?(?:the )?(?:u\.?s\.?|united states|america)(?!\w)"
_JOINT = _rx(
    r"(?:" + _BOTH + r")(?: (?:jointly|again|now|both|forces|militaries|warplanes|jets))*(?: (?:launch|resume|renew|restart|begin|unleash|carry out|conduct)| (?:have |are )(?:jointly |again |now )?(?:launched|resumed|renewed|restarted|begun|unleashed|carried out|launching|resuming|renewing|conducting|carrying out)) (?:(?!(?:on|in|for|about|to|over|against|of)\b)[\w-]+ ){0,3}?(?:air ?strikes|strikes|attacks|raids|bombing|bombardment|offensive|assault)\b",
    r"(?:" + _BOTH + r")(?: (?:jointly|again|now|both|forces|militaries|warplanes|jets))* (?:strike|bomb|pound|attack|hit|hammer) (?:targets in |sites in |cities in )?(?:iran|" + _PLACE + r")(?=\W*$|\W*[,;:|]| (?:as|after|while|following|overnight|amid)\b)",
    r"(?:" + _BOTH + r") (?:joint |air ?)*(?:strikes|air ?strikes|attacks) (?:rock|hit|pound|hammer|pummel|shake) (?:iran|" + _PLACE + r")\b")
# Tehran and another city at once: "explosions rock Tehran, Mashhad". Not "Parchin, east of Tehran".
_WIDE = _rx(r"\btehran\b(?:,| and|,? &) (?:the )?(?!tehran)" + _PLACE + r"\b", r"\btehran\b.*\bcities\b", r"\bcities\b.*\btehran\b")
_WAR_FORCE = _rx(r"\b(?:operations?|campaign|(?:latest|new|fresh) wave) (?:in|on|against|over|across|inside)\b", r"\b(?:air ?strikes?|strikes|struck|strike|bomb(?:s|ed|ing|ings|ardment|ers?)?|pound(?:s|ed|ing)?|hits?|blitz|raids?|combat operations?|military operations?|air campaign|air war|warplanes?|jets|tomahawks?|munitions|war|full-scale fighting|offensive|bombardment|military campaign|attack|assault|hammer(?:s|ed|ing)?|striking)\b",
                 r"غارات|غارة|ضربات|ضربة|قصف\w*|(?:ت|ي)قصف|عمليات (?:قتالية|عسكرية)|حرب\w*|هجوم|هجمات|هجوما")
_WAR_PLACE = _rx(r"\b(?:on|in|against|across|over|at|of|inside|with|pounds?|bombs?|hits?|strikes?|struck|bombed|pounded) (?:[\w-]+ ){0,3}?iran\b(?!(?:['\u2019]s)?\W+(?:\w+\W+){0,2}?(?:proxies|proxy|allies|backed|economy|tankers?|embassy|consulate|banks?|militias?))",
                 r"\biran war\b", r"\biranian (?:cities|capital|soil|territory|targets|bases|sites|military|nuclear|missile|air)\b", r"\biran['\u2019]s (?:\w+ ){0,2}?(?:bases|sites|cities|capital|facilities|airfields|ports|defen[cs]es|programme?|targets|military)\b",
                 r"\b" + _PLACE + r"\b", r"إيران|ايران|طهران|أصفهان|شيراز|تبريز|بندر عباس|بوشهر|الأهواز")
_NOT_WAR = _rx(
    r"\?", r"\b(?:why|how|what|whether|when|where|opinion|op-?ed|editorial|analysis|analysts?|experts?|explainer|explained|column|commentary|comment|guide|podcast|q&a|timeline|quiz|review)\b",
    r"\b(?:drills?|exercises?|manoeuv\w*|maneuv\w*|war ?games?|simulat\w*|rehears\w*|training|tabletop|test(?:s|ed)?)\b",
    r"\b(?:anniversar\w*|commemorat\w*|memorial|memoir|books?|novel|films?|movie|documentary|series|drama|play|game|museum|exhibition|veterans?|author|historian|history|last (?:spring|summer|year|winter|march|april|june|july)|this (?:spring|summer)'s|months?|years?|2025|february|march|april|may|june|july|august|september|october)\b",
    r"\b(?:satellite|images?|imagery|photos?|pictures?|footage|videos?|scale of|aftermath|damage|rubble|ruins|toll of|that (?:hit|struck|killed|destroyed|began|started)|survivors?|victims?|refugees|rebuil\w*|repair\w*|restor\w*|reopen\w*|inspect\w*|iaea|lessons?|legacy|remember\w*|mourn\w*|funerals?|look(?:s|ing)? back|since the|so-called|on this day|flashback|throwback|archives?|earlier|recall\w*|reflect\w*|admits?|admitted|defend\w*|justif\w*|boast\w*|touts?|touted|prais\w*|hail\w*|(?:in|during|from) the war|war's|wartime|post-?war|pre-?war)\b",
    r"\b(?:court|trial|judge|lawsuit|sues?|charged|convicted|jailed|inquiry|probe|hearing|leak\w*|memo|documents?|files|report finds|pentagon papers|whistleblower)\b",
    r"\b(?:econom\w*|diplomatic|diplomacy|sanctions?|financial|trade|tariffs?|cyber\w*|hack\w*|propaganda|information war|media|legal|lobby\w*|advert\w*|pr|political|electoral|campaign trail|shadow|covert|cold|psychological|charm|public relations|crypto|currency|price|influence|twitter|social)\b",
    r"\b(?:limited|single|small|smaller|minor|lone|isolated|one-off|precision strike|targeted strike|pinpoint|defensive|retaliatory strike|self-defen[cs]e)\b",
    r"\b(?:no|not|n['\u2019]t|never|den(?:y|ies|ied)|false\w*|fake|ai-generated|old video|hoax|rumou?rs?|stops?|stopped|end(?! to (?:the )?(?:pause|lull|truce|calm))|ends|ended|ending(?! (?:the |a |an )?(?:\w+ )?(?:months?|weeks?|pause|lull|truce|calm|ceasefire))|halts?|halted|(?<!end to )(?<!end to the )(?<!ending )(?<!ending the )paus\w*|suspend\w*|cancel\w*|call(?:s|ed|ing)? (?:it |them |him |(?:the |a )?\w+ )?off|hours (?:from|away)|almost|nearly went|avert\w*|avoid\w*|short of|instead of|rather than|wind\w* down|scal\w* back|conclud\w*|holds? off|on hold|delay\w*|shelv\w*|abort\w*)\b",
    r"\b(?:orders?(?! end)|ordered|approv\w*|authori[sz]\w*|green-?light\w*|ready|readies|set to|poised|brac\w*|prepar\w*|expect\w*|imminent|looms?|looming|brink|edge|verge|close to|near(?:s|ing)?|speculat\w*|signals?|hints?|suggests?|demands?|wants?|seeks?|back(?:s|ed)|support(?:s|ed)?|oppos\w*|slams?|condemn\w*|critici\w*|protest\w*|vote[sd]?|resolution|bill|congress|senat\w*|lawmakers?|poll|budget|cost(?:s|ing)?|spent|spend\w*|billions?|millions?|stockpiles?|shortages?|claims?|claimed|alleg\w*|reportedly|unconfirmed|says iran|promis\w*|tabled?|talks?|agree\w*|sale|sells?|supplies|recruit\w*)\b",
    r"قد |ربما|هل |مناورات|تدريبات|ذكرى|اقتصادي\w*|سيبراني\w*|إلكتروني\w*|عقوبات|إعلامي\w*|دبلوماسي\w*|سياسي\w*|محدود\w*|(?:ت|ي)نفي|نفي|(?:ت|ي)هدد|تهديد|خطة|خطط|(?:ت|ي)ستعد|استعداد|مخاوف|احتمال|تحليل|كيف |لماذا|فيلم|كتاب|محاكمة|(?:ت|ي)حذر|محاكاة|(?:ت|ي)زعم|توقف|انتهاء|وقف|إنهاء|تقرير|صور|أقمار|أضرار|تكلفة|كلفت|أنفقت|مليار|دولار|خلال الحرب|شهر|أشهر|كلامية|تصريحات|مفاوضات")
_IRAN_FIRES = _rx(r"(?<!\bon )(?<!\bin )(?<!\bat )(?<!\bof )(?<!\bagainst )(?<!\bwith )(?<!\bacross )(?<!\binside )\biran(?:ian)?(?:['\u2019]s)?\W+(?:(?!with\b|as\b|and\b|in\b|after\b|for\b)\w+\W+){0,2}?(?:launch\w*|fires?|fired|unleash\w*|attacks|attacked|strikes|struck|hits|barrage|missiles?|drones?|retaliat\w*|responds?|vows?|warns?)\b(?!\W+(?:base|bases|sites?|launchers?|depots?|factor\w*|plants?|program\w*|production|capabilit\w*))", r"\bby iran\b|\bfrom iran\b")


_ON_US = _rx(r"\b(?:on|at|against|hits?|struck|strikes?|targets?|targeting) (?:[\w-]+ ){0,3}?(?:(?<![\w.])u\.?s\.?|american) (?:\w+ ){0,1}?(?:bases?|forces|troops|warships?|ships?|navy|embassy|personnel|soldiers|carriers?)\b")


_COAST = _rx(r"\b(?:qeshm|hengam|larak|jask|sirik|kharg|abu musa|tunbs?|lavan|kish(?: island)?|konarak|minab|bandar lengeh|coast\w*|islands?|offshore)\b", r"قشم|هنجام|لارك|جاسك|سيريك|خارك|أبو موسى|طنب|لافان|جزيرة|ساحل")


def large(h):
    """'us' or 'israel' when the headline says that large operations on Iranian soil go on now."""
    who = 'us' if _WHO_US.search(h) or re.search(r"\b(?:b-?2|netanyahu and trump)\b", h, re.I) else 'israel' if _WHO_ISR.search(h) or re.search(r"\b(?:iaf|netanyahu|israeli)\b", h, re.I) else ''
    places = {m.group(0).lower() for m in re.finditer(r"\b" + _PLACE + r"\b|" + _PLACE_AR + "|شيراز|أصفهان|تبريز", h, re.I)}
    joint = _JOINT.search(h) and not re.search(r"\b(?:fear\w*|worr\w*|could|would|should|if|unless|in case|scenario|even as)\b|\b(?:at|in|before) (?:the )?(?:u\.?n\.?|united nations|security council)(?!\w)", h, re.I)
    size = _SIZE.search(h) or len(places) >= 3 or _WIDE.search(h) or (_DAYS.search(h) and (_CAPITAL.search(h) or len(places) >= 2)) or joint
    if not who or not size or not ((_WAR_FORCE.search(h) or joint) and _WAR_PLACE.search(h)):
        return ''
    # One island or one stretch of coast is what the limited strikes of November hit. It needs a war word.
    if _COAST.search(h) and all(_COAST.search(x) for x in places) and not re.search(r"\b(?:war|campaign|combat|offensive|" + _NUM + r" (?:of )?(?:\w+ ){0,2}?targets)\b", h, re.I):
        return ''
    if _PAST_WAR.search(h) or _NOT_WAR.search(h) or _NOT_YET.search(h) or _VOWS.search(h) or _NO_FORCE.search(h) or _H._WORDS_ONLY.search(h):
        return ''
    if _THIRD_PLACE.search(h) or _OTHER_WAR.search(h) or _IRAN_FIRES.search(h) or _ON_US.search(h) or _H._MILITIA.search(_H._PRO_IRAN.sub(' ', h)):
        return ''
    return who


def _clean(h):
    h = re.sub(r"[\u064b-\u0652\u0640]", '', str(h or ''))
    h = re.sub(r"\bover (?=\d|a hundred|a dozen)", 'more than ', h, flags=re.I)      # "over 200 targets" is a number, not a topic
    return re.sub(r"\s+", ' ', h).strip()


def _clause(h, m):
    """The part of the headline that holds the match, cut at , ; : and |."""
    left = max(h.rfind(c, 0, m.start()) for c in ',;:|\u060c\u061b') + 1
    ends = [i for i in (h.find(c, m.end()) for c in ',;|\u060c\u061b') if i > 0]
    return h[left:min(ends) if ends else len(h)]


def classify(head):
    """(kind, by) for one headline. kind: truce, over, act, war, claim or ''. by: us, israel, iran or ''."""
    h = _clean(head)
    if not h or _OLD.search(h) or _H._FACT_CHECK.search(h) or _H._ISIS.search(h):
        return '', ''
    h = _talk_out(_US_GROUP.sub('a group', h))
    if _PAST_SITE.search(h) or _MONEY.search(h) or _PAPER.search(h):
        return '', ''
    fact = _BACKGROUND.sub(' ', h)
    # "left in ruins after US bombardment": here the words after "after" are the event itself.
    if re.search(r"\b(?:in ruins|burn(?:s|ing)?|ablaze|destroyed|on fire|blasts?|explosions?|killed|dead)\b", fact, re.I) and re.search(_PLACE, fact, re.I):
        fact = h
    if re.search(r"\bafter (?:being|it was|they were) (?:hit|struck|attacked|bombed)\b", h, re.I):
        fact = h
    if _OWN_WORD.search(h) or _ACCUSES.search(h) or _IRAN_SAYS.search(h):   # "IRGC claims a hit, Pentagon denies" is still the claim of one side
        fact = _DENIED.sub(' ', fact)
    unsure = _NOT_YET.search(fact)

    # Large operations. A headline that also names a ceasefire must say that it is over.
    who = '' if unsure else large(fact)
    if who and (_OVER.search(fact) or not (re.search(_STOP, re.sub(r"\bend(?:ing)? (?:to )?(?:the |a )?(?:pause|lull)", ' ', h), re.I) or 'وقف إطلاق النار' in h or 'هدنة' in h)):
        return ('claim', who) if _IRAN_SAYS.search(fact) else ('war', who)

    # A ceasefire between the US and Iran, and nobody else's
    if re.search(_STOP, h, re.I) or 'وقف إطلاق النار' in h or 'هدنة' in h or re.search(r"\b(?:memorandum|mou)\b", h, re.I):
        two = bool(re.search(_US, h, re.I) or re.search(_US_AR, h)) and bool(re.search(_IR, h, re.I) or re.search(_IR_AR, h))
        if two and not unsure and not _OTHER_WAR.search(h) and not _OTHER_PAIR.search(h):
            if _OVER.search(fact) and not _LOW.search(fact):
                return 'over', ''
            told = _THIRD.sub(' ', fact)
            m = _TRUCE.search(told)
            if m and not _NOT_AGREED.search(told):
                return 'truce', ''
            if _SIDE_SAYS_TRUCE.search(fact) and not re.search(r"\b(?:no|not|n['\u2019]t|talks?|over|fail\w*)\b", fact, re.I) and not re.search(_STOP + r"\W+(?:talks?|proposal|offer|plan)", fact, re.I):
                return 'claim', 'truce'
    if unsure or _SHORT_OF.search(fact):
        return '', ''


    if _ACCUSES.search(fact) and not _THIRD_PLACE.search(h):
        return 'claim', 'us'
    m = _US_HITS.search(fact)
    if not m and not _THIRD_PLACE.search(h):
        m = _HITS_GUARDS.search(fact)
    if m and _COMMENT.search(h) and not _IRAN_SAYS.search(fact):
        return '', ''
    if m and not _VOWS.search(_clause(fact, m)) and not _OTHER_SOIL.search(_clause(fact, m)) and not _H._WORDS_ONLY.search(fact) and not _NO_FORCE.search(fact):
        by = 'israel' if _WHO_ISR.search(m.group(0)) and not _WHO_US.search(m.group(0)) else 'us'
        part = fact[fact.rfind(';', 0, m.start()) + 1:].split(';')[0]       # "US strikes sites; Iran claims a hit on US bases": two events
        return ('claim', by) if _IRAN_SAYS.search(part) and not _CONFIRMED.search(fact) else ('act', by)

    if not _TALK.search(h) and not _FROM_BASE.search(h) and not _H._MILITIA.search(_H._PRO_IRAN.sub(' ', h)) and not re.search(r"\bhouthis?\b|الحوثي", h, re.I):
        m = None if _COMMENT.search(re.sub(r"\b(?:condemn|denounc)\w*", ' ', fact, flags=re.I)) or _H._IRAN_SPEAKS.search(h) else _IRAN_HITS_SHIP.search(fact)
        said = 'claim' if _OWN_WORD.search(fact) and not _CONFIRMED.search(fact) and not _HOST_WORD.search(fact) else 'act'
        if m and not _VOWS.search(re.sub(r"\bintercept\w*", ' ', _clause(fact, m))):
            return said, 'iran'
        hit = re.sub(r"[,;]\s*(?:warn|vow|threaten|promis)\w*\b.*", '', h, flags=re.I)      # what Iran did, not what it says next
        if _H._US_SITE.search(hit) and any(_H.iran_hits(hit, p) for p in _H.PLACES if p not in ('israel',)):
            return said, 'iran'
        if _loose_iran(fact, h) and not _COMMENT.search(re.sub(r"\b(?:condemn|denounc)\w*", ' ', fact, flags=re.I)):
            return said, 'iran'
    by = _loose_us(fact, h)
    if by:
        return ('claim' if _IRAN_SAYS.search(fact) and not _CONFIRMED.search(fact) else 'act'), by
    return '', ''


# ── Whose date is it? ────────────────────────────────────────────────────
# On Dec 27 2026 this page said that the US struck Iran on December 26. The headline was a Reuters story
# from July 9 on an outlet's archive page, and Google News had given it a new date. A link to Google shows
# nothing about the real date, so such a story can support a report, but it can't set an event by itself.
_GOOGLE = re.compile(r"^https?://(?:[\w-]+\.)*google\.[a-z.]+/", re.I)
_LINK_DAY = re.compile(r"[/=_-](20\d\d)([/_-]?)(0[1-9]|1[0-2]|(?<=[/_-])[1-9])(?:\2(0[1-9]|[12]\d|3[01]|(?<=[/_-])[1-9])(?=\d{0,8}(?:[/._?&-]|$)))?(?=[/._?&-]|\d|$)")
DATE_SLACK = 3                            # days between the date in the link and the date of the story


def own_date(url, when):
    """True when the date is the outlet's own: the link goes to the outlet, and a date in the link agrees."""
    url = str(url or '')
    if not re.match(r"https?://", url, re.I) or _GOOGLE.match(url) or when is None:
        return False
    m = _LINK_DAY.search(url)
    if not m:
        return True
    try:
        year, month = int(m.group(1)), int(m.group(3))
        if m.group(4):
            first = last = datetime(year, month, int(m.group(4)), tzinfo=timezone.utc)
        else:
            if not m.group(2):
                return True               # "/202612..." with no day is an article number, not a date
            first = datetime(year, month, 1, tzinfo=timezone.utc)
            last = datetime(year + month // 12, month % 12 + 1, 1, tzinfo=timezone.utc)
    except ValueError:
        return True
    return first - timedelta(days=DATE_SLACK) <= when <= last + timedelta(days=DATE_SLACK + 1)


def article_dated(a, now=None):
    """own_date() for one article, as the trackers hold it."""
    try:
        return own_date(a.get('url'), _sf._when(a, now or datetime.now(timezone.utc)))
    except Exception:
        return False


# One outlet under two names is one outlet: "jpost.com" and "The Jerusalem Post".
_SAME = {'jpost': 'jerusalempost', 'aljazeeraenglish': 'aljazeera', 'iranintl': 'iraninternational', 'pbs': 'pbsnews', 'pbsnewshour': 'pbsnews', 'ft': 'financialtimes', 'timesofisrael': 'timesofisrael'}


def _who(outlet):
    b = _DF._brand(outlet) or str(outlet).lower()
    return _SAME.get(b, b)


def _named(a):
    """(headline, outlet). The Iran tracker calls its direct feeds "RSS", so the link names the outlet."""
    if a.get('feed_id') == 'direct' and a.get('outlet'):
        return str(a.get('title') or '').strip(), str(a['outlet'])
    if str(a.get('source') or '').strip().lower() == 'rss' and not _GOOGLE.match(str(a.get('url') or '')):
        m = re.match(r"https?://(?:www\.)?([^/?#]+)", str(a.get('url') or ''), re.I)
        return str(a.get('title') or '').strip(), (m.group(1).lower() if m else '')
    return _ER.headline_of(a).strip(), _sf._outlet_name(a)


def read(articles, now=None):
    """{kind: [reports]} from this week's articles. One bad article is skipped."""
    now = now or datetime.now(timezone.utc)
    got, seen = {k: [] for k in ('truce', 'over', 'act', 'war', 'claim')}, set()
    # Own links first: a copy from Google must not hide the same outlet's own story.
    for a in sorted((x for x in articles or [] if isinstance(x, dict)), key=lambda x: bool(_GOOGLE.match(str(x.get('url') or '')))):
        try:
            if not isinstance(a, dict) or _sf._redated(a):
                continue
            head, outlet = _named(a)
            if not head or not outlet or outlet == 'unknown' or _H._SOCIAL.search(outlet) or _H._SOCIAL.search(str(a.get('source') or '')):
                continue
            when = _sf._when(a, now)
            if when is None or when < now - timedelta(days=READ_DAYS) or when > now + timedelta(days=1):
                continue
            key = (re.sub(r'\W+', '', head.lower())[:90], _who(outlet))
            if key in seen:
                continue
            seen.add(key)
            kind, by = classify(head)
            if kind:
                link = _sf._safe_url(str(a.get('url') or '').strip())
                got[kind].append({'title': head[:160], 'outlet': outlet, 'url': link, 'when': min(when, now), 'by': by, 'own': own_date(link, when)})
        except Exception:
            continue
    return got


def _own(rows):
    """One row for each text: two sites with the same long headline copied one report. A short headline,
    like "US strikes Iran", can be the same by chance, so there both outlets count."""
    out = {}
    for r in sorted(rows, key=lambda x: (not x['own'], _H._quote_order(x), x['outlet'])):
        text = re.sub(r'\W+', '', r['title'].lower())
        out.setdefault(text[:80] if len(text) >= COPY_LEN else (text, _who(r['outlet']), r['when']), r)
    return list(out.values())


def _backed(rows, own=1):
    """The newest event that two outlets report, or None. The date and the quote come from a story with the
    outlet's own date. own: how many of the outlets must have one."""
    rows = _own(rows)
    for r in sorted((x for x in rows if x['own']), key=lambda x: x['when'], reverse=True):
        near = {}
        for o in sorted(rows, key=lambda x: not x['own']):
            if abs(o['when'] - r['when']) <= timedelta(days=_H.SAME_EVENT_DAYS):
                near.setdefault(_who(o['outlet']), o)
        sure = sorted((o for o in near.values() if o['own']), key=_H._quote_order)
        if len(near) >= 2 and len(sure) >= own:
            return {'last': r['when'], 'first': min(o['when'] for o in sure), 'outlets': len(near), 'item': {k: sure[0][k] for k in ('title', 'outlet', 'url')}}
    return None


def _event(hit, by=''):
    return {'when': hit['last'].isoformat(), 'first': hit['first'].isoformat(), 'outlets': hit['outlets'], 'by': by, **hit['item']} if hit else None


def _attack_days(rows, since):
    """{day: reports} for the days on which two or more outlets reported an attack."""
    days = {}
    for r in _own(rows):
        if r['when'] >= since:
            days.setdefault(r['when'].date().isoformat(), {}).setdefault(_who(r['outlet']), {k: r[k] for k in ('title', 'outlet', 'by', 'own')})
    return {d: list(o.values())[:4] for d, o in days.items() if len(o) >= 2 and any(x['own'] for x in o.values())}


def _still(e, kinds):
    """Would the rules of today still accept this saved event? The hand-set first record always stands."""
    if not isinstance(e, dict) or not e.get('title') or not e.get('when'):
        return False
    if any(f and e['title'] == f['title'] for f in (FIRST['act'], FIRST['ended'])):
        return True
    if not e.get('own') and not any(own_date(e.get('url'), _H._ts(e[k])) for k in ('when', 'first') if e.get(k)):
        return False                      # nobody can say when this story is from
    kind, by = classify(e['title'])
    return kind in kinds and (kind not in ('act', 'claim') or not e.get('by') or by == e['by'])


def _check(r):
    """The saved record, read again. A wrong event goes, and the last good one takes its place."""
    r = dict(r)
    past = [e for e in (r.get('acts') or []) if _still(e, ('act',))]
    if not _still(r.get('act'), ('act',)):
        r['act'] = max(past + [FIRST['act']], key=lambda e: _H._ts(e['when']))
    r['acts'] = past[-5:]
    if r.get('war') and not _still(r['war'], ('war',)):
        r['war'] = None
    if r.get('truce') and not _still(r['truce'], ('truce',)):
        r['truce'] = None
    if not _still(r.get('ended'), ('over', 'war', 'act')):
        r['ended'], r['truce'] = FIRST['ended'], r.get('truce') or r.get('before')      # the ceasefire did not end after all
        if r.get('truce') and not _still(r['truce'], ('truce',)):
            r['truce'] = None
    if r.get('claim') and not _still(r['claim'], ('claim',)):
        r['claim'] = None
    days = r.get('act_days') if isinstance(r.get('act_days'), dict) else {}             # v1.0.0 saved the days with no reports
    days = {d: [x for x in rows if _still(dict(x, when=d, own=True), ('act',))] for d, rows in days.items()}
    r['act_days'] = {d: rows for d, rows in days.items() if len(rows) >= 2 and any(x.get('own') for x in rows)}
    return r


def state(articles, get, put, now=None):
    """The payload that every page shows. get(key) gives (True, value or None), or (False, None) when
    the store does not answer. In that case the state is 'unread', and nothing is saved."""
    now = now or datetime.now(timezone.utc)
    try:
        ok, rec = get(KEY)
    except Exception:
        ok, rec = False, None
    if not ok:
        return payload(None, now)
    rec = dict(rec) if isinstance(rec, dict) and rec.get('record') else {'record': FIRST}
    r = _check(dict(FIRST, **(rec.get('record') or {})))
    got = read(articles, now)
    for kind in ('truce', 'over', 'war', 'act', 'claim'):       # every event that the scan found, for a check by eye
        for x in got[kind][:12]:
            print('[US-Iran State] read %s %s: %s (%s, %s%s)' % (kind, x['by'], x['title'][:140], x['outlet'], x['when'].strftime('%b %d'), '' if x['own'] else ', date from Google'))
    ts = _H._ts
    # 'quiet' needs 14 days that were really read. After a gap, the count starts again.
    last_scan = ts(rec['ts']) if rec.get('ts') else ts(FIRST['act']['when'])
    if not r.get('read_since') or now - last_scan > timedelta(days=GAP_DAYS if rec.get('ts') else WINDOW_DAYS):
        r['read_since'] = (now if now - last_scan > timedelta(days=GAP_DAYS if rec.get('ts') else WINDOW_DAYS) else last_scan).isoformat()
    hits = {k: _backed(got[k], own=2) for k in ('truce', 'over', 'war')}      # these move the most, so two own dates

    for by in ('iran', 'us', 'israel'):
        hit = _backed([x for x in got['act'] if x['by'] == by])
        if hit and (not r.get('act') or hit['last'] > ts(r['act']['when'])):
            if r.get('act') and r['act']['title'] != hit['item']['title']:
                r['acts'] = (r.get('acts') or [])[-4:] + [r['act']]
            r['act'] = _event(hit, by)
    if hits['war'] and (not r.get('war') or hits['war']['last'] > ts(r['war']['when'])):
        r['war'] = _event(hits['war'], classify(hits['war']['item']['title'])[1] or 'us')

    # The days with an attack on two outlets, kept for a week, because one scan reads three days only.
    week = (now - timedelta(days=7)).date().isoformat()
    r['act_days'] = {d: rows for d, rows in {**r['act_days'], **_attack_days(got['act'], now - timedelta(days=7))}.items() if d >= week}

    if r.get('truce'):
        began = ts(r['truce']['first'])
        over = hits['over'] if hits['over'] and hits['over']['last'] > began else None
        war = hits['war'] if hits['war'] and hits['war']['last'] > began else None
        days = [d for d in r['act_days'] if d > began.date().isoformat()]
        if over or war or len(days) >= BREACH_DAYS:
            r['ended'], r['before'] = _event(over or war) or dict(r['act'], when=now.isoformat()), r['truce']
            r['truce'] = None
    elif hits['truce']:
        t, last = hits['truce'], max([ts(r[k]['when']) for k in ('ended', 'war') if r.get(k)] + [datetime.min.replace(tzinfo=timezone.utc)])
        if t['last'] > last and not (hits['over'] and hits['over']['last'] >= t['last']):
            r['truce'] = _event(t)
    claims = sorted((x for x in got['claim'] if x['own']), key=lambda x: x['when'], reverse=True)
    r['claim'] = {k: (v.isoformat() if k == 'when' else v) for k, v in claims[0].items()} if claims else None
    out = payload(r, now)
    if out['state'] != rec.get('state'):
        rec['since'] = now.isoformat() if rec.get('state') else None
    try:
        put(KEY, {'record': r, 'state': out['state'], 'since': rec.get('since'), 'ts': now.isoformat(), 'version': __version__}, ttl=TTL)
    except Exception as e:
        print('[US-Iran State] not saved: %s' % str(e)[:80])
    return out


def _name(r, now):
    if r.get('truce'):
        return 'ceasefire'
    fresh = lambda e: bool(e) and now - _H._ts(e['when']) <= timedelta(days=WINDOW_DAYS)
    if fresh(r.get('war')):
        return 'war'
    if fresh(r.get('act')):
        return 'strikes'
    since = _H._ts(r['read_since']) if r.get('read_since') else None
    return 'quiet' if since and now - since >= timedelta(days=WINDOW_DAYS) else 'unread'


def _day(iso, now):
    d = _H._ts(iso)
    return '%s %d' % (d.strftime('%B'), d.day) + ('' if d.year == now.year else ', %d' % d.year)


def _cite(e):
    return '\u201c%s\u201d (%s)' % (e.get('title') or '', e.get('outlet') or '')


WHO = {'us': 'The US struck Iran or its forces', 'israel': 'Israel struck Iran or its forces', 'iran': 'Iran attacked US forces'}


def payload(r, now=None):
    """What the pages show: the answer first, in plain words."""
    now = now or datetime.now(timezone.utc)
    out = {'version': __version__, 'ts': now.isoformat(), 'state': 'unread', 'holds': False, 'day': None, 'since': None, 'label': LABEL['unread'], 'headline': '', 'text': '', 'newest': None, 'ended': None, 'claim': None}
    if not r:
        return out
    name = _name(r, now)
    if name == 'unread':
        return out
    act, ended, truce = r.get('act'), r.get('ended'), r.get('truce')
    was = 'The last ceasefire ended on %s.' % _day(ended['when'], now) if ended else ''
    newest = None
    if name == 'ceasefire':
        day = (now.date() - _H._ts(truce['first']).date()).days + 1        # day 1 is the day of the first reports
        newest = truce
        out.update(holds=True, day=day, since=truce['first'][:10])
        head = 'A US-Iran ceasefire holds. Today is day %d.' % day
        text = 'The first reports came on %s: %s.' % (_day(truce['first'], now), _cite(truce))
        if act and _H._ts(act['when']) > _H._ts(truce['first']):
            text += ' Attacks were reported after it started. %s, reported on %s: %s.' % (WHO.get(act.get('by'), 'An attack'), _day(act['when'], now), _cite(act))
    elif name == 'war':
        newest = r['war']
        head = 'No US-Iran ceasefire holds, and large operations started again.'
        text = '%s Two outlets report large US or Israeli operations. Newest report, %s: %s.' % (was, _day(newest['when'], now), _cite(newest))
    elif name == 'strikes':
        newest = act
        head = 'No US-Iran ceasefire holds, and limited attacks go on.'
        text = '%s %s, reported on %s: %s.' % (was, WHO.get(act.get('by'), 'An attack was reported'), _day(act['when'], now), _cite(act))
    else:
        newest = act
        head = 'No US-Iran ceasefire holds, but the last %d days were quiet.' % WINDOW_DAYS
        text = '%s In that time, no two outlets reported a US or Israeli strike on Iran or its forces, or an attack by Iran on US forces.' % was
        if act:
            text += ' The last such report is from %s: %s.' % (_day(act['when'], now), _cite(act))
    claim = r.get('claim')
    if claim and now - _H._ts(claim['when']) <= timedelta(days=READ_DAYS):
        out['claim'] = {k: claim.get(k) for k in ('title', 'outlet', 'url', 'when', 'by')}
        text += ' One side also claims this, and the other has not confirmed it: %s.' % _cite(claim)
    out.update(state=name, label=LABEL[name] + (', day %d' % out['day'] if out['day'] else ''), headline=head, text=text.strip(),
               newest={k: newest.get(k) for k in ('title', 'outlet', 'url', 'when', 'by')} if newest else None,
               ended={k: ended.get(k) for k in ('title', 'outlet', 'url', 'when')} if ended else None)
    return out


def saved(get, now=None):
    """The last saved answer, or the first record when no scan has run yet. Old data is not an answer:
    after three days with no scan, the state is 'unread'."""
    now = now or datetime.now(timezone.utc)
    try:
        ok, rec = get(KEY)
    except Exception:
        ok, rec = False, None
    if not ok:
        return payload(None, now)
    rec = rec if isinstance(rec, dict) else {}
    if rec.get('ts') and now - _H._ts(rec['ts']) > timedelta(days=GAP_DAYS):
        return payload(None, now)
    out = payload(_check(dict(FIRST, **(rec.get('record') or {}))), now)
    out['ts'] = rec.get('ts') or out['ts']
    return out


def redis_read(key):
    """(True, value or None) when the store answers, (False, None) when it does not."""
    url = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
    tok = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
    if not (url and tok):
        return False, None
    try:
        import requests
        r = requests.get('%s/get/%s' % (url, key), headers={'Authorization': 'Bearer %s' % tok}, timeout=5)
        body = r.json() if r.status_code == 200 else {}
        if 'result' not in body:
            return False, None
        return True, json.loads(body['result']) if body['result'] else None
    except Exception as e:
        print('[US-Iran State] not read: %s' % str(e)[:80])
        return False, None


_MEMO = {'at': 0.0, 'value': None}


def current():
    """The answer for pages and summaries on this server. One read of the store every five minutes at most."""
    if _MEMO['value'] and time.time() - _MEMO['at'] < 300:
        return _MEMO['value']
    out = saved(redis_read)
    if out['state'] != 'unread':
        _MEMO.update(at=time.time(), value=out)
    return out


BEGUN_DAYS = 3                            # how long the strike watch says "strikes have begun" after the newest report


def begun(value, now=None):
    """For the strike watch: {'headline', 'text', 'newest'} while two outlets report large operations and the
    newest report is at most three days old, or {}. Later the watch measures the signs of new strikes again."""
    now = now or datetime.now(timezone.utc)
    e = (value or {}).get('newest') if isinstance(value, dict) else None
    try:
        if not e or value.get('state') != 'war' or now - _H._ts(e['when']) > timedelta(days=BEGUN_DAYS):
            return {}
        us, isr = _WHO_US.search(e['title']), _WHO_ISR.search(e['title'])
        who = 'US and Israeli' if us and isr else 'US' if us else 'Israeli'
        return {'headline': 'Strikes have begun', 'newest': e,
                'text': 'Strikes have begun. At least two outlets report large %s strikes on Iran. The newest report is from %s: %s.' % (who, _day(e['when'], now), _cite(e))}
    except Exception:
        return {}


FLOOR = {'iran': 5, 'us': 4}


def floor(country, value, now=None):
    """{'floor': level, 'floor_reason': why} for level_gate.apply() while large operations go on, or {}."""
    now = now or datetime.now(timezone.utc)
    e = (value or {}).get('newest') if isinstance(value, dict) else None
    if country not in FLOOR or not e or value.get('state') != 'war' or value.get('version', '') < '1.2':
        return {}
    try:                                      # an old copy of the answer moves no level
        if now - _H._ts(value['ts']) > timedelta(days=GAP_DAYS) or now - _H._ts(e['when']) > timedelta(days=WINDOW_DAYS):
            return {}
    except Exception:
        return {}
    return {'floor': FLOOR[country], 'floor_reason': 'two outlets report that large US or Israeli operations against Iran started again. The newest report, from %s: %s' % (_day(e['when'], now), _cite(e))}


def holds(value):
    """True only when a readable state says that a ceasefire holds. Missing data is never a ceasefire."""
    return bool(isinstance(value, dict) and value.get('state') == 'ceasefire')


# The Iran tracker weighs signs of talks against signs of a wider war, and calls the result a "lean".
# These are the plain words for each lean, with a ceasefire and without one. They change no level.
_LEAN = {
    'consolidating': ('Signs point to talks', 'The ceasefire gets stronger'),
    'holding':       ('Signs point slightly to talks', 'The ceasefire holds, with some pressure'),
    'strained':      ('Signs are mixed', 'The ceasefire is under pressure'),
    'fraying':       ('Signs point slightly to a wider war', 'The ceasefire is weaker'),
    'breach_risk':   ('Signs point to a wider war', 'The ceasefire is at risk'),
    'quiet':         ('No new signs', 'No new signs'),
}


def lean_words(lean, value):
    return _LEAN.get(lean, _LEAN['quiet'])[1 if holds(value) else 0]


def question(value):
    return 'Will the US-Iran ceasefire last?' if holds(value) else 'How close is a wider US-Iran war?'


def short(value):
    """A few words for a list: 'No US-Iran ceasefire holds'."""
    s = (value or {}).get('state')
    return {'ceasefire': 'US-Iran ceasefire, day %s' % (value or {}).get('day'), 'strikes': 'No US-Iran ceasefire, limited attacks go on',
            'quiet': 'No US-Iran ceasefire, but quiet', 'war': 'No US-Iran ceasefire, large operations started again'}.get(s, 'US-Iran')
