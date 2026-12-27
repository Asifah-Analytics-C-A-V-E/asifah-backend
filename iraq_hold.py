"""
iraq_hold.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 27 December 2026

IRAQ'S LEVEL RULES (agreed Dec 27 2026). Two or more outlets for L3 and up.

  L5  fighting   the state and the militias fight in several cities
      takeover   a militia overruns the embassy or a state building
  L4  strike     a foreign strike on Iraqi soil without Baghdad's approval
      abroad     an attack launched from Iraq on another country
      militia    a militia attack that kills people in Iraq
      clash      state and militia forces clash, with deaths
  L3  threat     a militia threatens a named target
      standoff   the state and a militia are in a standoff
      strike     a foreign strike, when the reports do not say if Baghdad approved
  L2  where Iraq rests
  L1  30 days with none of these events
  An event stays for seven days after its newest report. A small ISIS attack alone does
  not reach L4.

A STRIKE AND BAGHDAD'S APPROVAL
  With approval it is support, and it does not count. Two outlets that report that Baghdad
  condemned it, or that it broke Iraq's sovereignty, mean no approval: L4. Until then: L3.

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
import syria_flashpoints as _sf          # the shared readers of dates, outlets and links

__version__ = '1.0.0'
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
_MILITIA = _rx(_NAMED_MILITIA.pattern, r"\b(?:pmf|hashd|popular mobili[sz]ation)\b", r"\bmilitias?\b|\bpro-iran(?:ian)? (?:group|faction|armed)\w*|\b(?:armed|iran-backed|resistance) (?:group|faction)s?\b",
               r"الحشد|الفصائل|فصائل|ميليشيا\w*|مليشيا\w*|\"?الكتائب\"?")
_IRAQ = _rx(r"\biraqi?s?\b", r"\b(?:baghdad|basra|erbil|irbil|mosul|kirkuk|anbar|diyala|najaf|karbala|nasiriya\w*|dhi qar|sinjar|babil|jurf al-?sakh\w+|green zone|duhok|dohuk|sulaymaniyah)\b",
            r"عراق|بغداد|البصرة|أربيل|الموصل|كركوك|الأنبار|ديالى|ذي قار|الناصرية|البطحاء|دهوك|السليمانية|سنجار|بابل|كربلاء|النجف|جرف الصخر|المنطقة الخضراء|الزيدي")
_STATE = _rx(r"\biraqi? (?:\w+ ){0,2}?(?:forces?|army|troops|government|police|authorities|security|pm|prime minister)\b", r"\b(?:iraq|baghdad|zaidi|al-zaidi|counter[- ]terrorism (?:service|forces?))\b",
             r"العراق(?!ية)|بغداد|الحكومة|القوات (?:الأمنية|العراقية)|الجيش العراقي|مكافحة الإرهاب|الزيدي|الداخلية|الأمن")
_FOREIGN = _rx(r"\bu\.?s\.?\b|\bamerican?s?\b|\bpentagon\b|\bcentcom\b|\bisrael\w*\b|\bidf\b|\biran(?:ian)?\b|\birgc\b|\bturk\w+\b|\bt[uü]rkiye\b|\bforeign\b",
               r"أمريك\w*|أميرك\w*|الأمريكي\w*|الأميركي\w*|واشنطن|إسرائيل\w*|اسرائيل\w*|تركي\w*|إيرانية")

# ── What ────────────────────────────────────────────────────────────────
_STRIKE = _rx(r"\b(?:air ?|drone |missile |rocket )?strikes?\b(?! (?:a |the )?(?:deal|back|down|by workers)\b)", r"\bstruck\b", r"\bbomb(?:s|ed|ing|ings)\b", r"\bairstrikes?\b", r"\battack(?:s|ed)?\b", r"\btarget(?:s|ed)\b",
              r"ضربة|ضربات|غارة|غارات|قصف|استهداف|تستهدف|استهدفت|الهجوم|هجوم")
_AIR = _rx(r"\b(?:air ?|drone |missile )?strikes?\b", r"\bstruck\b", r"\bairstrikes?\b", r"\bbomb(?:s|ed)\b|\b(?:jets|warplanes) (?:hit|target)", r"ضربة|ضربات|غارة|غارات|قصف|نفذ الهجوم")
_KILL = _rx(r"\bkill(?:s|ed|ing)?\b(?! (?:the )?(?:deal|talks))", r"\bdead\b|\bdeaths?\b|\bdies?\b|\bslain\b|\bmartyr\w*", r"مقتل|قتل\w*|قتيل|قتلى|يقتل|تقتل|أودى|ضحايا|استشهاد|شهداء|بحياة")
_CLAIM = _rx(r"\bclaims?\b|\bclaimed\b|\bsays? it (?:struck|hit|targeted|attacked)\b|\basserts?\b|\blaunch(?:es|ed)\b|\bfires?\b|\bfired\b|\bstrikes?\b|\bstruck\b|\btarget(?:s|ed)\b|\bresponsib\w+",
             r"تتبن\w*|تبن\w*|يتبن\w*|تعلن|تستهدف|استهدف\w*|تقصف|قصف|تهاجم|أطلق\w*")
_ABROAD = _rx(r"\bkuwait\w*\b|\bjordan(?:ian)?\b|\bsaudi\w*\b|\bbahrain\w*\b|\bqatar\w*\b|\buae\b|\bemirat\w+\b|\bisrael\b|\beilat\b|\bhaifa\b|\bsyria\b|\bgulf state",
              r"الكويت|كويتي|الأردن|السعودية|البحرين|قطر|الإمارات|إسرائيل|حيفا|إيلات|سوريا")
_THREAT = _rx(r"\bthreat(?:s|en|ens|ened|ening)?\b|\bwarn(?:s|ed|ing|ings)?\b|\bvow(?:s|ed)?\b|\bultimatum\b|\bmove away\b|\bevacuat\w+", r"تهدد|يهدد|هددت|تهديد\w*|تتوعد|يتوعد|توعد\w*|تحذر|يحذر|حذرت|تحذير\w*|تمهل|مهلة|إنذار")
_TARGET = _rx(r"\bembass(?:y|ies)\b|\bconsulates?\b|\bbases?\b|\bpm\b|\bprime minister\b|\bzaidi\b|\bgovernment\b|\bu\.?s\.?\b|\bamerican?s?\b|\btroops\b|\bresidents\b|\bbanks?\b|\bkuwait\b|\bsaudi\b|\bisrael\b|\bbaghdad\b|\boil ?fields?\b|\bairport\b",
              r"السفارة|سفارة|القنصلية|قاعدة|القواعد|الزيدي|رئيس الوزراء|الحكومة|الأمريكي\w*|الأميركي\w*|أمريكا|سكان|مصرف|بنك|الكويت|السعودية|إسرائيل|المطار")
_STANDOFF = _rx(r"\barrest(?:s|ed|ing)?\b|\bdetain(?:s|ed)?\b|\b(?:high(?:est)?|maximum|full) (?:alert|readiness)\b|\breadiness\b|\bstand-?off\b|\bclash(?:es|ed)?\b|\bconfront\w*|\biron fist\b|\bdeploy(?:s|ed|ment)?\b|\bbesieg\w+|\bsurround\w*|"
                r"\bcrackdown\b",
                r"اعتقال\w*|تعتقل|يعتقل|توقيف|استنفار|التأهب|تأهب|انتشار|مواجهة|اشتباك\w*|تصاعد التوتر|يحاصر|تحاصر|بيد من حديد")
_CLASH = _rx(r"\bclash(?:es|ed)?\b|\bfighting\b|\bgun ?(?:battle|fight)s?\b|\bfirefights?\b|\bbattles?\b", r"اشتباك\w*|معارك|قتال")
_CITIES = _rx(r"\bseveral (?:iraqi )?cities\b|\bmultiple (?:iraqi )?cities\b|\bacross (?:iraq|the country)\b|\bspreads? to\b|\bnationwide\b", r"عدة مدن|مدن عدة|محافظات عدة|عدة محافظات|أنحاء العراق")
_TAKES = _rx(r"\b(?:storm(?:s|ed)?|overr[ua]ns?|seize[sd]?|capture[sd]?|tak(?:es|en) (?:over|control)|took (?:over|control)|occup(?:y|ies|ied))\b", r"تقتحم|يقتحمون|اقتح\w+|اقتحام|تسيطر على|سيطر\w* على|تستولي")
_STATE_SITE = _rx(r"\bembassy\b|\bgreen zone\b|\bparliament\b|\bministry\b|\bpalace\b|\bgovernment (?:building|headquarters|offices?)\b|\bgovernorate\b|\bairport\b", r"السفارة|المنطقة الخضراء|البرلمان|وزارة|القصر|مبنى المحافظة|مبنى حكومي|المطار")

# ── What is not an event ────────────────────────────────────────────────
_MAYBE = _rx(r"\b(?:could|would|may|might|if|plans?|planned|prepar\w+|consider\w*|fears?|risk\w*|possible|potential|ready to|threat\w*|warn\w*|vow\w*|avert\w*|foil\w*|thwart\w*|den(?:y|ies|ied)|intercept\w*)\b",
             r"قد |ربما|يهدد|تهدد|تهديد|تحذر|تحذير|تتوعد|مخاوف|احتمال|إحباط|تنفي|ينفي|نفي")
_OLD = _rx(r"\b(?:anniversar\w+|years? (?:ago|after|since|on)|last (?:year|month)|19\d\d|20[01]\d|202[0-5]|timeline|explained|explainer|history|what (?:is|we know)|who (?:is|are)|opinion|analysis|exercise|drills?|film|documentary)\b|^(?:why|how|what)\b|\?|\b(?:courts?|judge|trial|sentenc\w+|convict\w+|charg(?:es|ed) (?:with|over|in)|indict\w*|prosecut\w*|extradit\w*|lawsuit|sued|sanctions?|sanctioned|jailed)\b",
           r"ذكرى|قبل (?:عام|سنوات|أعوام)|(?<!\d)(?:19\d\d|20[01]\d|202[0-5])(?!\d)|تحليل|محاكمة|محكمة|القضاء|عقوبات|من هي|من هو|ما هي|لماذا|كيف|؟|مناورات|تمرين")
_ISIS = _rx(r"\bisis\b|\bislamic state\b|\bisil\b|\bdaesh\b", r"داعش|تنظيم الدولة")
_APPROVED = _rx(r"\bjoint(?:ly)?\b|\bin coordination with (?:iraq|baghdad)|\bat (?:iraq|baghdad)(?:['\u2019]s)? request|(?<!without )(?<!without the )\b(?:baghdad|iraq|zaidi)(?:['\u2019]s|i)? (?:government )?(?:approval|consent|permission)\b|\b(?:iraq|baghdad|zaidi) (?:approved|authori[sz]ed|agreed to|requested)\b|\bwith (?:the )?(?:approval|consent) of (?:iraq|baghdad)",
                r"بالتنسيق مع (?:بغداد|العراق|الحكومة)|(?<!دون )(?<!بدون )بموافقة|عملية مشتركة|بطلب من (?:بغداد|الحكومة|العراق)")
# Baghdad itself says no: the state is the one who condemns, or the headline says "sovereignty" or "without approval".
_NO_APPROVAL = _rx(r"\bwithout (?:the )?(?:\w+ )?(?:approval|consent|permission|coordination)\b|\bwithout (?:informing|telling|notifying) (?:iraq|baghdad)\b|\b(?:violat\w+|breach\w*|infring\w+)\b[^.]{0,40}\bsovereignty\b|\bsovereignty (?:violation|breach)",
                   r"^(?:\W*)(?:iraq|iraqi (?:pm|leader|government|prime minister|president|foreign ministry|military|army)|baghdad|zaidi|al-zaidi)\b(?:\s+\S+){0,2}?\s+(?:condemns?|condemned|denounce[sd]?|slams?|protests?|summons|rejects?|warns? (?:the )?u\.?s|tells (?:the )?u\.?s)",
                   r"انتهاك\w* (?:\S+ )?(?:ل?ل?سيادة|لسيادته|سيادة)|انتهاك\w* لل?سياد\w*|(?:دون|بدون|من دون) (?:موافقة|علم|تنسيق|إذن)|(?:العراق|بغداد|الحكومة العراقية|حكومة بغداد) (?:يدين|تدين|يستنكر|تستنكر|يندد|تندد)")
_CALM = _rx(r"\bstand(?:s|ing)? down\b|\bcalm\w*|\bde-?escalat\w+|\bwithdraws?\b|\b(?:truce|deal|agreement) (?:reached|signed)|\bagree[sd]? to disarm\b", r"تهدئة|انسحاب|اتفاق|وقف التصعيد")
_SOCIAL = re.compile(r"(?:^|\W)(?:t\.me|telegram|reddit|youtube|x\.com|twitter|bsky|bluesky|facebook|instagram)(?:\W|$)|^@|^r/", re.I)

KINDS = ('fighting', 'takeover', 'strike', 'abroad', 'militia', 'clash', 'standoff', 'threat')      # the strongest first
LEVEL_OF = {'fighting': 5, 'takeover': 5, 'strike': 4, 'abroad': 4, 'militia': 4, 'clash': 4, 'standoff': 3, 'threat': 3}
SAY = {
    'fighting': 'the state and the militias are fighting in several cities',
    'takeover': 'a militia overran the embassy or a state building',
    'strike':   'a foreign strike hit Iraq without Baghdad\u2019s approval',
    'abroad':   'an attack was launched from Iraq on another country',
    'militia':  'a militia attack killed people in Iraq',
    'clash':    'state and militia forces clashed, and people died',
    'threat':   'a militia threatened a named target',
    'standoff': 'the state and a militia are in a standoff',
}
# What each event can set off: in Iraq, in the region, and in the world.
_OIL = 'Iraq is one of the largest oil producers in OPEC, and most of its oil leaves through the Gulf, so a wider fight can move world prices.'
RIPPLE = {
    'fighting': 'In Iraq, the state could lose control of its cities. In the region, Iran, Turkey and the Gulf states would each back a side. ' + _OIL,
    'takeover': 'In Iraq, it would show that the state cannot protect its own capital. In the region, it would invite a direct answer from abroad. ' + _OIL,
    'strike':   'In Iraq, each strike puts the prime minister under pressure from both sides and gives the militias a reason to hit back. In the region, their answer can land in Kuwait, Jordan or Syria. ' + _OIL,
    'abroad':   'In Iraq, the militias act over the head of the government. In the region, a neighbor becomes a target, and Baghdad must answer for it. ' + _OIL,
    'militia':  'In Iraq, it tests whether the state will act against armed groups that it also pays. In the region, it shows how far Iran\u2019s partners will go. ' + _OIL,
    'clash':    'In Iraq, a clash can split the security forces, because many militias are part of them. In the region, Iran must choose between the government and the groups that it backs. ' + _OIL,
    'threat':   'In Iraq, a threat tests the government before any shot is fired. In the region, embassies, airlines and oil companies may pull people out. An attack would raise the level.',
    'standoff': 'In Iraq, the question is who controls the weapons: the state or the militias. In the region, Iran and the United States both watch which side gives way. A clash with deaths would raise the level.',
}
SAY_UNSAID = 'a foreign strike hit Iraq, and the reports do not say if Baghdad approved it'
STRIKE_UNSAID_LEVEL = 3


def classify(head):
    """The kind of event that one headline reports, or ''."""
    h = re.sub(r"\s+", ' ', str(head or '')).strip()
    militia, named = _MILITIA.search(h), _NAMED_MILITIA.search(h)
    if not (_IRAQ.search(h) or named) or _OLD.search(h):
        return ''
    sure, isis = not _MAYBE.search(h), _ISIS.search(h)
    state = bool(_STATE.search(_NAMED_MILITIA.sub(' ', h)))
    if militia and sure and not isis:
        if _TAKES.search(h) and _STATE_SITE.search(h):
            return 'takeover'
        if state and _CLASH.search(h):
            if _CITIES.search(h):
                return 'fighting'
            if _KILL.search(h):
                return 'clash'
    if _ABROAD.search(h) and not isis:
        if militia and sure and _STRIKE.search(h) and _CLAIM.search(h) and _by_militia(h):
            return 'abroad'
        if _FROM_IRAQ.search(h) and not _DOUBT.search(h):
            return 'abroad'
    if (sure or _refused(h)) and not _DOUBT.search(h) and _is_strike(h):
        return 'strike'
    if militia and sure and not isis and _STRIKE.search(h) and _KILL.search(h) and _by_militia(h) and not _ABROAD.search(h):
        return 'militia'
    if not militia or isis or _CALM.search(h):
        return ''                       # an order to stand down is not a new threat
    bare = _KH_RX.sub(' ', h)
    if _THREAT.search(h) and _militia_speaks(h) and (_TARGET.search(bare) if _HARD_THREAT.search(h) else _TARGET_NAMED.search(bare)):
        return 'threat'
    if state and _STANDOFF.search(h) and (_CLASH.search(h) or _MILITIA_ONLY.search(h)):
        return 'standoff'
    return ''


def _refused(h):
    """Baghdad condemned a strike, or a report says that it did not approve it."""
    return bool(_NO_APPROVAL.search(h)) and not _ISIS.search(h) and not _NOT_STATE.search(_VERB.split(h)[0]) and not _ABROAD.search(h) \
        and bool(_STRIKE.search(h)) and bool(_FOREIGN.search(h) or _SOVEREIGN.search(h))


def _is_strike(h):
    if _ISIS.search(h) or _APPROVED.search(h) or _ABROAD_ONLY.search(h) or _AT_SEA.search(h):
        return False
    return bool(_AIR.search(h) and _FOREIGN.search(h) and _by_foreign(h)) or _refused(h)


# "Could", "denies" and "foils" as in _MAYBE, but a warning or an interception is no doubt that it happened.
_AT_SEA = _rx(r"\b(?:tankers?|vessels?|ships?|shipping|shipments?|boats?)\b", r"ناقلة|ناقلات|سفينة|سفن")      # the Hormuz page reads attacks on ships
_DOUBT = _rx(r"\b(?:could|would|may|might|if|plans?|planned|prepar\w+|consider\w*|fears?|risk\w*|possible|potential|ready to|threaten\w*|vow\w*|avert\w*|foil\w*|thwart\w*|den(?:y|ies|ied))\b", r"قد |ربما|يهدد|تهدد|مخاوف|احتمال|إحباط|تنفي|ينفي|نفي")
_FROM_IRAQ = _rx(r"\b(?:drones?|missiles?|rockets?|attacks?)\b[^.]{0,30}\b(?:launched|fired|came|coming|originat\w+)?\s*from (?:\w+ )?iraq(?:i (?:territory|soil))?\b", r"(?:مسيرات|مسيّرات|مسيرة|صواريخ|هجوم)[^.]{0,30}(?:من العراق|من الأراضي العراقية)")
_SOVEREIGN = _rx(r"\bsovereignty\b", r"سياد")
_VERB = _rx(r"\b(?:condemn\w*|denounce\w*|slam\w*|protest\w*|summons|reject\w*|warns?|tells)\b", r"يدين|تدين|يستنكر|تستنكر|يندد|تندد")      # who speaks stands before it
_NOT_STATE = _rx(r"\b(?:bloc|parliamentary|party|coalition framework|cleric|militia|faction)\b", r"كتلة|الإطار|حزب (?!الله)|فصيل")
_HARD_THREAT = _rx(r"\bthreat(?:s|en|ens|ened|ening)?\b|\bvow(?:s|ed)? to\b|\bultimatum\b|\bevacuat\w+", r"تهدد|يهدد|هددت|تهديد\w*|تتوعد|يتوعد|توعد\w*|تمهل|مهلة|إنذار")
_TARGET_NAMED = _rx(r"\bembass(?:y|ies)\b|\bconsulates?\b|\bbases?\b|\btroops\b|\bpm\b|\bprime minister\b|\bzaidi\b|\bresidents\b|\bbanks?\b|\boil ?fields?\b|\bairport\b|\bkuwait\b", r"السفارة|سفارة|القنصلية|قاعدة|القواعد|الزيدي|رئيس الوزراء|سكان|مصرف|بنك|المطار|الكويت")
# "PMF" alone is also a state force: it deploys and arrests with the army every week.
_MILITIA_ONLY = _rx(_NAMED_MILITIA.pattern, r"\bmilitias?\b|\bpro-iran(?:ian)? (?:group|faction|armed)\w*|\b(?:armed|iran-backed|resistance) (?:group|faction)s?\b", r"الفصائل|فصائل|ميليشيا\w*|مليشيا\w*|الكتائب")
_KH_RX = re.compile(_KH, re.I)
# A strike "in Kuwait" or "in Syria" with no place in Iraq is not on Iraqi soil.
_ABROAD_ONLY = re.compile(r"\b(?:in|on|at) (?:\w+ ){0,3}?(?:kuwait|syria|jordan|israel|lebanon|yemen|iran|saudi arabia|bahrain|qatar)\b(?!.*\bin (?:\w+ ){0,2}?iraq\b)|في (?:الكويت|سوريا|الأردن|لبنان|إيران|اليمن)", re.I)
_M = r"(?:" + _MILITIA.pattern + r")"
_DOES = r"(?:claims?|claimed|says?|said|asserts?|attacks?|attacked|kills?|killed|launch\w*|fires?|fired|strikes?|struck|hits?|targets?|targeted|bombs?|ambush\w*|shells?)"
_BY_M = re.compile(_M + r"(?:['\u2019]s)?(?:\s+\S+){0,3}?\s+" + _DOES + r"\b|\b(?:by|blamed on|claimed by)\s+(?:\S+\s+){0,3}?" + _M
                   + r"|(?:" + _MILITIA.pattern + r")[\"\u00bb]?(?:\s+\S+){0,3}?\s+(?:تتبن\w*|تبن\w*|تعلن|تستهدف|استهدف\w*|تقصف|تهاجم|تقتل)|(?:تتبن\w*|تبن\w*|تعلن)\s+(?:\S+\s+){0,2}?(?:كتائب|عصائب|فصائل)|(?:هجوم|قصف|بنيران)\s+(?:\S+\s+){0,2}?(?:كتائب|عصائب|ميليشيا|مليشيا|فصائل)", re.I)
_F = r"(?:u\.?s\.?(?!\w)|american?|israeli?|iranian?|iran|irgc|turkish|turkey|t[uü]rkiye|foreign)"
_BY_F = re.compile(r"(?<!\w)" + _F + r"(?:['\u2019]s)?\s+(?:\w+\s+){0,2}?(?:air ?strikes?|strikes?|struck|drones?|missiles?|jets (?:hit|strike|struck|bomb)|warplanes|bombs?|bombed|attacks?|raids?)\b|\b(?:strikes?|struck|attack|airstrikes?)\b[^.]{0,40}\b(?:by|blamed on)\s+(?:the\s+)?" + _F
                   + r"|(?:ضربة|ضربات|غارة|غارات|قصف|هجوم)\s+(?:\S+\s+){0,1}?(?:أمريكي\w*|أميركي\w*|إسرائيلي\w*|اسرائيلي\w*|تركي\w*|إيراني\w*)|(?:الجيش|الطيران) (?:الأمريكي|الأميركي|الإسرائيلي|التركي) (?:\S+\s+){0,2}?(?:نفذ|يقصف|يستهدف|قصف|استهدف)", re.I)
_SITE_OF_F = re.compile(r"\b(?:on|against|at|targets?|targeted|hits?|struck|near)\s+(?:an?\s+|the\s+)?u\.?s\.?\s+(?:base|embassy|consulate|troops|forces|diplomatic)", re.I)
_SPEAKS = re.compile(_M + r"[\"\u00bb]?(?:['\u2019]s)?(?:\s+\S+){0,5}?\s+(?:threat\w*|warn\w*|vow\w*|orders?|gives?|issues?|ultimatum|evacuat\w+)\b|\b(?:after|over|following|amid|to)\s+(?:\S+\s+){0,3}?" + _M + r"(?:\s+\S+){0,3}?\s+(?:threat\w*|warning\w*|ultimatum)"
                     r"|(?:" + _MILITIA.pattern + r")[\"\u00bb]?(?:\s+\S+){0,3}?\s+(?:تهدد|هددت|تتوعد|توعدت|تحذر|حذرت|تمهل)|(?:تهديد\w*|تحذير\w*|إنذار)\s+(?:\S+\s+){0,2}?(?:كتائب|عصائب|فصائل|الكتائب)", re.I)


def _by_militia(h):
    return bool(_BY_M.search(h))


def _by_foreign(h):
    return bool(_BY_F.search(_SITE_OF_F.sub(' ', h)))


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
    got, seen = {k: [] for k in KINDS + ('refused', 'approved', 'militias')}, set()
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
            if kind:
                got[kind].append(row)
            if kind == 'strike' and _refused(head):
                got['refused'].append(row)
            elif _APPROVED.search(head) and _AIR.search(head) and _FOREIGN.search(head) and _IRAQ.search(head) and not _OLD.search(head) and not _MAYBE.search(head):
                got['approved'].append(row)
        except Exception:
            continue
    return got


def _backed(rows):
    """The newest report that a second outlet confirms, or None."""
    rows = sorted(rows, key=lambda r: r['when'], reverse=True)
    for r in rows:
        near = {r['outlet'].lower(): r}
        for o in rows:
            if abs(o['when'] - r['when']) <= timedelta(days=SAME_EVENT_DAYS):
                near.setdefault(o['outlet'].lower(), o)
        if len(near) >= 2:
            pool = sorted(near.values(), key=lambda i: (not i['url'], not re.match(r"[\x00-\u024f\u2010-\u2030]+$", i['title']), -i['when'].timestamp()))
            return {'last': r['when'], 'outlets': len(near), 'item': {k: pool[0][k] for k in ('title', 'outlet', 'url')},
                    'items': [dict({k: i[k] for k in ('title', 'outlet', 'url')}, published=i['when'].isoformat()) for i in pool[:4]]}
    return None


def _day(t):
    return '%s %d' % (t.strftime('%B'), t.day)


def _level(kind, row):
    return STRIKE_UNSAID_LEVEL if kind == 'strike' and not row.get('refused') else LEVEL_OF[kind]


def _say(kind, row):
    return SAY_UNSAID if kind == 'strike' and not row.get('refused') else SAY[kind]


def state(articles, redis_get, redis_set, now=None, lanes=0):
    """{'level', 'reason', 'info'}: Iraq's level by the agreed rules. `lanes` is what the tracker's own lanes read."""
    now = now or datetime.now(timezone.utc)
    rests = 'Iraq rests at L2, because %s.' % REST
    info = {'version': __version__, 'resting_level': RESTING_LEVEL, 'floor': RESTING_LEVEL, 'trigger': '', 'since': None, 'until': None, 'events': [], 'item': None,
            'quiet_days': 0, 'quiet_days_needed': QUIET_DAYS, 'line': rests}
    try:
        record = redis_get(KEY)
        record = record if isinstance(record, dict) else {}
        got = read(articles, now)
        fresh = {k: _backed(got[k]) for k in KINDS}
        refused, approved = _backed(got['refused']), _backed(got['approved'])
        if approved and not refused:
            fresh['strike'] = None                       # Baghdad agreed: that is support
        kept = record.get('events') if isinstance(record.get('events'), dict) else {}
        live = {}
        for k in KINDS:
            row, hit = kept.get(k) if isinstance(kept.get(k), dict) else None, fresh[k]
            if row and (_ts(row.get('last')) is None or now - _ts(row['last']) > timedelta(days=KEEP_DAYS) or (k == 'strike' and approved and not refused)):
                row = None
            if hit:
                when = max([hit['last']] + ([_ts(row['last'])] if row else []))
                row = {'since': (row or {}).get('since') or hit['last'].isoformat(), 'last': when.isoformat(), 'item': hit['item'], 'items': hit['items'], 'outlets': hit['outlets'],
                       'refused': bool(k == 'strike' and (refused or (row or {}).get('refused')))}
            if row:
                live[k] = row
        rows = sorted(live.items(), key=lambda kv: (-_level(*kv), -_ts(kv[1]['last']).timestamp()))
        info['militia_story'] = max(got['militias'], key=lambda i: i['when'], default=None)
        if info['militia_story']:
            info['militia_story'] = {k: info['militia_story'][k] for k in ('title', 'outlet', 'url')}
        info['events'] = [dict(row, id=k, level=_level(k, row), say=_say(k, row)) for k, row in rows]

        last_event, last_scan = _ts(record.get('last_event')), _ts(record.get('last_scan'))
        if live or lanes >= 3:
            last_event = max([_ts(r['last']) for r in live.values()] + ([now] if lanes >= 3 else []) + ([last_event] if last_event else []))
        quiet_from = max(t for t in (last_event, _ts(record.get('quiet_from')), None if last_scan and now - last_scan <= timedelta(hours=GAP_HOURS) else now) if t)
        new = {'events': live, 'last_scan': now.isoformat(), 'quiet_from': quiet_from.isoformat(), 'version': __version__}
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


IRAN_LEVEL = {'takeover': 5, 'fighting': 5, 'abroad': 4, 'militia': 4, 'clash': 4, 'standoff': 3, 'threat': 3}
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
    acts = sorted((e for e in (info or {}).get('events') or [] if e.get('id') in IRAN_LEVEL), key=lambda e: -IRAN_LEVEL[e['id']])
    out = {'ts': now.isoformat(), 'hub': 'iran', 'country': 'iraq', 'spoke': 'iraq', 'node_class': 'proxy', 'relationship': 'proxy', 'track': 'pressure',
           'why': 'Iran backs these militias, and coordination is the standing assumption. Their acts bring Iraq, its neighbors and US sites into Iran\u2019s conflicts.', 'source': 'iraq_hold ' + __version__}
    if acts:
        top, level = acts[0], IRAN_LEVEL[acts[0]['id']]
        out.update(level=level, items=top['outlets'], plain=IRAN_PLAIN[top['id']], signal_url=top['item']['url'], top_signal='Iraq: "%s" (%s)' % (top['item']['title'], top['item']['outlet']),
                   evidence=[{k: i.get(k, '') for k in ('title', 'outlet', 'url', 'published')} for i in top.get('items') or []])
    else:
        level, item = (1 if militia_story else 0), militia_story or {}
        out.update(level=level, items=level, plain='', signal_url=item.get('url', ''), evidence=[],
                   top_signal='Iraq: "%s" (%s)' % (item['title'], item['outlet']) if item else 'No report on Iran-backed militias in Iraq reached the scan this time.')
    was = before.get('level') if isinstance(before, dict) else None
    out['trajectory'] = {'direction': 'holding' if not isinstance(was, (int, float)) or was == level else 'expanding' if level > was else 'contracting',
                         'level': level, 'confidence': 'corroborated' if acts else 'reported' if militia_story else 'no_evidence'}
    return out


def names_israel(info):
    """True when an attack from Iraq that sets the level was aimed at Israel."""
    return any(e.get('id') == 'abroad' and any(re.search(r"\bisrael|\beilat\b|\bhaifa\b|إسرائيل|إيلات|حيفا", i.get('title', ''), re.I) for i in e.get('items') or [])
               for e in (info or {}).get('events') or [])


def country_level(hold_level, lanes):
    """The hold sets the level. The tracker's lanes can lift it to L3, never to L4: a small
    ISIS attack stops there. Lanes below L3 are ordinary news and do not undo L1."""
    return max(int(hold_level or 0), min(int(lanes or 0), LANES_MAX) if int(lanes or 0) >= 3 else 0)
