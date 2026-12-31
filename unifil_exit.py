"""
unifil_exit.py -- the UN force in south Lebanon (UNIFIL) in the year that it leaves.
v1.0.0 (Dec 31 2026)

THE FACTS (each date is a constant below; every text works out its tense from them)
  - The mandate ends on December 31, 2026 (Security Council resolutions 2790 and 2844).
  - The troops leave during the year after it. The mission's liquidation starts by December 31, 2027.
  - Until they go, and if security allows, they can still clear mines, help Lebanon's army and
    navy, report major events, and keep contact with the Lebanese and Israeli armies.
  - The Council plans to decide by March 31, 2027 what support Lebanon gets next.

THE RULE
  The planned departure is not an alarm. It fills the news for a year and would trip any rule that
  reads "withdraw". These are alarms, on two outlets (one outlet is "approaching"):
    attack   peacekeepers are attacked, killed or wounded, or an armed side storms their base
    vacuum   Hizballah, Israel or another armed side takes a post that the force left
    exit     the force leaves a place suddenly: it evacuates, abandons a post, stops its patrols,
             or troops go early because of an attack
  One more only ever reads "approaching":
    blocked  people stop or harass a patrol

WHAT DOES NOT COUNT
  A handover to Lebanon's army, a country that takes its troops home on plan, a warning or a fear
  of a vacuum, tributes, court cases, totals ("seven killed since March"), accidents, and
  peacekeepers outside Lebanon (the Golan is UNDOF, in Syria).

IT SETS NO LEVEL. The tracker's own trigger words do that, and this file does not change them.

No network and no storage.
"""
import re
from datetime import date, datetime, timedelta, timezone

import lebanon_l5_rule as _L5
import lebanon_war_rules as _WAR

__version__ = '1.0.0'

MANDATE_END = date(2026, 12, 31)       # last day of the mandate
WITHDRAW_BY = date(2027, 12, 31)       # last day of the withdrawal year
UN_DECIDES_BY = date(2027, 3, 31)      # what support follows
SOURCES = [
    {'name': 'UN Security Council, resolution 2844', 'date': '2026-12-18', 'url': 'https://press.un.org/en/2026/sc16549.doc.htm'},
    {'name': 'The Defense Post', 'date': '2026-12-31', 'url': 'https://thedefensepost.com/2026/12/31/un-peacekeepers-withdrawal-lebanon/'},
]

ATTACK, VACUUM, EXIT, BLOCKED = 'line:unifil_attack', 'line:unifil_vacuum', 'line:unifil_exit', 'line:unifil_blocked'
GONE = 'line:unifil_gone'              # for the card only: the last troops have left
CLAIM = ':claim'                       # only one side of the war says it
LINES = (ATTACK, VACUUM, EXIT, BLOCKED)


# ── Dates ───────────────────────────────────────────────────────────────
def _today(now=None):
    """The date in Lebanon."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        return now.astimezone(ZoneInfo('Asia/Beirut')).date()
    except Exception:                  # no time zone data on this server: Lebanon's winter time
        return (now + timedelta(hours=2)).date()


def phase(now=None):
    """'mandate' (it still runs), 'leaving' (the withdrawal year) or 'after'."""
    day = _today(now)
    return 'mandate' if day <= MANDATE_END else 'leaving' if day <= WITHDRAW_BY else 'after'


def _say(day):
    return '%s %d, %d' % (day.strftime('%B'), day.day, day.year)


def role(now=None):
    return {'mandate': 'Peacekeeping Force', 'leaving': 'UN Force, Leaving During %d' % WITHDRAW_BY.year, 'after': 'United Nations'}[phase(now)]


def plan_sentence(now=None):
    """The planned departure in one sentence, for texts that only need the dates."""
    return {'mandate': "The UN force's mandate ends on %s, and its troops leave during %d.",
            'leaving': "The UN force's mandate ended on %s, and its troops leave during %d.",
            'after': "The UN force's mandate ended on %s, and its troops were due to leave during %d."}[phase(now)] % (_say(MANDATE_END), WITHDRAW_BY.year)


# ── Reading one headline ────────────────────────────────────────────────
def _rx(*p):
    return re.compile('|'.join(p).translate(_WAR._SAME), re.I)


_NAT = r"(?:french|irish|italian|spanish|indonesian|ghanaian|indian|nepal(?:ese|i)|malaysian|serbian|polish|finnish|austrian|chinese|sri lankan|south korean|bangladeshi|german|greek)"
_T = (r"(?:unifil(?:['’]s)?|(?:un|u\.n\.|united nations|" + _NAT + r")?\s*(?:peace-?keep(?:ers?|ing(?: (?:force|patrol|base|convoy|troops|post|position))?)|blue helmets?)"
      r"|(?:un|u\.n\.|united nations)\s+(?:patrols?|convoys?|bases?|posts?|outposts?|positions?|troops|soldiers?|vehicles?|forces?|watchtowers?|headquarters))")
_NAMED = _rx(r"\bunifil\b|يونيفيل|יוניפי\"?״?ל|interim force in lebanon")
_FORCE = _rx(r"(?<![\w])" + _T + r"\b", r"حفظ\s+السلام|القبعات\s+الزرق|يونيفيل|שומרי\s+שלום|יוניפי")
_HERE = _rx(r"\bleban(?:on|ese)\b|\bblue line\b|\b(?:naqoura|marjayoun|khiam|tyre|bint jbeil|litani|ghandouriyeh)\b|لبنان|الناقورة|لبناني|לבנון")
_AWAY = _rx(r"\b(?:golan|undof|syria|syrian|quneitra|cyprus|congo|drc|monusco|mali|abyei|sudan|somalia|haiti|kosovo|central african|western sahara|kashmir|gaza)\b|الجولان|סוריה|גולן")
_BACK = _rx(  # an old story, a total, a tribute or a court case
    r"\b(?:tributes?|honou?r(?:s|ed|ing)?|remember\w*|mourn\w*|(?:welcom\w+|return\w*|bring\w*|brought|fly|flown) home|ceremony|funerals?|cuts?|budget|lay-?offs?|memorial|commemorat\w*|anniversar\w*|years? (?:ago|on|after|later)|decades?|history|looking back|recall\w*|veterans?|medals?|award\w*|reflects?|"
    r"trial|sentenced?|convict\w*|court|tribunal|charged|indict\w*|suspects?|arrest\w*|verdict|inquest|repatriat\w*|"
    r"so far|in total|death toll|toll|this year|since (?:march|april|the start|the war|hostilities|2\d{3}|19\d\d)|\d{3} (?:un )?peacekeepers|opinion|analysis|explainer|explained|timeline|"
    r"(?:road|traffic|car|vehicle|helicopter|training) (?:accident|crash)|accident|crash(?:es|ed)?|heart attack|illness|drown\w*|natural causes|covid)\b|ذكرى|حادث\s+سير|محاكمة|المحكمة")
_NOT = _rx(  # not an event, or not yet
    r"\b(?:would|could|should|must|may|might|if|unless|whether|cannot|will|won[’']t|not|never|den(?:y|ies|ied)|false|fake|rumou?rs?|"
    r"fears?|feared|risks?|warn\w*|threat\w*|concern\w*|calls? (?:for|on)|urg(?:es|ed)|demands?|wants?|asks?|asked|seeks?|plans?|planned|planning|prepar\w*|readies|ready|braces?|bracing|"
    r"expected|set to|due to|about to|poised|likely|possible|potential|proposal|proposes?|debate\w*|drills?|exercis\w*|avoid\w*|prevent\w*|refus\w*|reject\w*|how|why|what)\b"
    r"|\bno\s+(?:peacekeepers?|troops|injur\w+|casualt\w+|attacks?)\b|\?|؟|نفي|ينفي|تنفي|تحذير|يحذر|تحذر|مخاوف|(?<!\S)(?:لن|قد|إذا|هل)(?!\S)")

_HIT = (r"(?:(?:killed|wounded|injured)(?!\s+(?:\w+\s+)?(?:civilians?|residents|villagers|people|children|man|woman|men|lebanese)\b)|hurt|shot(?: at| dead)?|dead|dies?|died|succumbs?|slain|attacked|ambushed|shelled|bombed|hit(?! by (?:cuts|budget))|struck|targeted|fired (?:on|at|upon)|"
        r"under (?:[\w-]+ ){0,2}?(?:fire|attack)|kidnapped|abducted|taken hostage|captured|stormed|raided|rammed|looted|burn(?:ed|t)|torched)")
_DO = (r"(?:attack(?:s|ed)?(?!\s+helicopter)|(?<!no )attack on|ambush(?:es|ed)?|strikes?|struck|hits?|shell(?:s|ed|ing)?|bomb(?! disposal)(?:s|ed|ing)?|kill(?:s|ed|ing)?|wound(?:s|ed|ing)?|injur(?:es?|ed|ing)|hurts?|targets?|targeted|targeting|"
       r"fir(?:es?|ed|ing) (?:\w+ ){0,2}?(?:on|at|upon|towards?|near)|open(?:s|ed)? fire (?:on|at|near)|shoot(?:s|ing)? (?:at|dead)|shot (?:at|dead)|drop(?:s|ped)? (?:a )?(?:stun )?(?:grenades?|bombs?)|gunfire|"
       r"storm(?:s|ed)?|break(?:s|ing)? into|broke into|raid(?:s|ed)?|ram(?:s|med)?|seiz(?:es?|ed)|loot(?:s|ed)?|torch(?:es|ed)?|kidnap(?:s|ped)?|abduct(?:s|ed)?|clash(?:es|ed)? with)")
_ATTACKS_ON = _rx(r"\battacks (?:on|against|targeting)\b|\battacking\b")          # "attacks on peacekeepers" names no event
_ATTACK_RX = _rx(
    r"(?<!\w)" + _T + r"\b(?:\s+(?!(?:condemn|say|said|report|find|found|denounce|deplore|accuse|confirm)\w*\b)[\w'’-]+){0,5}?\s+" + _HIT + r"\b",
    r"\b" + _DO + r"\b(?:\s+(?!(?:near|outside|beside|from|as|after|before|while|hours)\b)[\w'’-]+){0,5}?\s+(?!near\b)" + _T + r"\b",
    r"\b(?:drop(?:s|ped)?|throws?|threw|hurl(?:s|ed)?|lobs?)\s+(?:\w+\s+){0,2}?grenades?\s+(?:at|on|near|by)\s+(?:[\w'’-]+\s+){0,2}?" + _T + r"\b",
    r"\b(?:grenades?|bombs?|rockets?|shells?|mortars?|missiles?|drones?|explosives?|ied)\s+(?:\w+\s+)?(?:thrown|hurled|fired|launched|lands?|landed|falls?|fell|explod\w+|dropped|crash\w+)\s+(?:at|on|in|into|inside|near|by)\s+(?:[\w'’-]+\s+){0,3}?" + _T + r"\b",
    r"(?:استهداف|هجوم\s+على|الهجوم\s+على|اعتداء\s+على|الاعتداء\s+على|إصابة|مقتل|استشهاد|إطلاق\s+(?:ال)?نار\s+على|قصف|جرح)\s+(?:\S+\s+){0,5}?\S*(?:يونيفيل|حفظ\s+السلام)",
    r"(?:يونيفيل|حفظ\s+السلام)\s+(?:\S+\s+){0,3}?(?:تتعرض|يتعرض|تعرضت|تعرض)(?:\s+\S+){0,3}?\s+(?:ل\S*(?:هجوم|نار|قصف|نيران|اعتداء)|إطلاق)",
    r"(?:נהרג\S*|נפצע\S*|הותקפ?ף?\S*|ירי\s+(?:על|לעבר))(?:\s+\S+){0,5}?\s+\S*(?:יוניפי|שומרי\s+שלום)|(?:יוניפי\S*|שומרי\s+שלום)(?:\s+\S+){0,4}?\s+(?:נהרג\S*|נפצע\S*|הותקפ?ף?\S*)")
_OURS_RX = _rx(r"\bunifil\b.{0,60}?\b" + _DO + r"\s+our\s+(?:\w+\s+)?(?:patrols?|bases?|posts?|positions?|troops|soldiers|peacekeepers|vehicles?|convoys?)\b")      # "UNIFIL: a drone attacked our patrol"
_NEAR = _rx(r"\b(?:strikes?|struck|hits?|bomb\w*|shell\w*|raids?)\s+(?:[\w'’-]+\s+){0,3}?(?:near|close to|next to|metres from|meters from|around)\b")

_ARMED = (r"(?:" + _WAR._HEZ + r"|radwan|amal|israel(?:i|is|['’]s)?|idf|syrian (?:army|forces|troops)|isis|islamic state|gunmen|militants?|fighters|armed (?:men|group|groups|members))")
_LEFT = r"(?:former|ex-?|vacated|abandoned|empty|evacuated|old|handed[- ]over|left by|vacated by|abandoned by|evacuated by|after|once held by|previously held by)"
_TAKE = (r"(?:tak(?:es?|ing|en)(?: over| control)?|took(?: over| control)?|seiz(?:es?|ed|ing)|occup(?:y|ies|ied|ying)|enter(?:s|ed)?|mov(?:es?|ed|ing) in(?:to)?|sets? up|storm(?:s|ed)?|overr[ua]n\w*|"
         r"control(?:s|led)?|return(?:s|ed)? to|deploy(?:s|ed)?|fills?|(?:seen|spotted|present|appears?) (?:at|in|inside)|rais(?:es?|ed) (?:its |a |the )?flags?|loot(?:s|ed)?)")
_SITE = r"(?:posts?|outposts?|positions?|bases?|sites?|camps?|headquarters|barracks|watchtowers?|compounds?)"
_TS = r"(?:" + _T + r"\s+(?:\w+\s+)?" + _SITE + r"|(?:un|u\.n\.)\s+(?:peacekeeping\s+|force\s+)?" + _SITE + r")"
_VACUUM_RX = _rx(
    r"\b" + _ARMED + r"\b(?:\s+[\w'’-]+){0,3}?\s+" + _TAKE + r"\b(?:\s+(?!(?:near|outside|from)\b)[\w'’-]+){0,6}?\s+" + _LEFT + r"[\s-]*(?:by\s+)?(?:the\s+)?" + _TS + r"\b",
    r"\b" + _ARMED + r"\b(?:\s+[\w'’-]+){0,3}?\s+" + _TAKE + r"\b(?:\s+[\w'’-]+){0,3}?\s+" + _SITE + r"\b(?:\s+[\w'’-]+){0,6}?\s+" + _LEFT + r"\s+(?:the\s+)?" + _T + r"\b",
    r"\b" + _ARMED + r"\b(?:\s+[\w'’-]+){0,3}?\s+" + _TAKE + r"\b(?:\s+[\w'’-]+){0,3}?\s+" + _T + r"(?:\s+" + _SITE + r")?\b(?:\s+[\w'’-]+){0,3}?\s+(?:after|following|since|as|once)\s+(?:[\w'’-]+\s+){0,3}?(?:hand-?over|withdr\w+|leav\w+|left|depart\w*|pull\w*|exit)\b",
    r"\b" + _LEFT + r"[\s-]*" + _TS + r"\b(?:\s+[\w'’-]+){0,4}?\s+(?:seized|taken(?: over)?|occupied|stormed|overrun|looted)\s+by\s+(?:the\s+)?(?:\w+\s+)?" + _ARMED + r"\b",
    r"\b" + _ARMED + r"\s+flags?\s+(?:\w+\s+){0,2}?(?:over|at|on|above)\s+(?:the\s+|a\s+)?" + _LEFT + r"[\s-]*" + _TS + r"\b",
    r"(?:حزب\s+الله|الجيش\s+الإسرائيلي|إسرائيل|الاحتلال|مسلحون|مسلحين)\s+(?:\S+\s+){0,2}?(?:يسيطر|تسيطر|سيطر|سيطرت|يدخل|دخل|دخلت|يحتل|تحتل|احتل|احتلت|يتمركز)\s+(?:\S+\s+){0,6}?\S*(?:أخلتها|أخلته|إخلاء|انسحبت|انسحاب|غادرتها|السابق\S*)(?:\s+\S+){0,3}?\s+\S*يونيفيل"
    r"|(?:حزب\s+الله|الجيش\s+الإسرائيلي|إسرائيل|الاحتلال|مسلحون|مسلحين)\s+(?:\S+\s+){0,2}?(?:يسيطر|تسيطر|سيطر|سيطرت|يدخل|دخل|دخلت|يحتل|تحتل|احتل|احتلت|يتمركز)\s+(?:\S+\s+){0,6}?\S*يونيفيل(?:\s+\S+){0,2}?\s+السابق\S*")

_GO = r"(?:leav(?:es?|ing)|left|withdr(?:aws?|ew|awing|awn|awal)|pull(?:s|ed|ing)? out|pull(?:s|ed|ing)?|pull-?out|exit(?:s|ed)?|depart(?:s|ed|ure)?|go(?:es)? home)"
_EXIT_RX = _rx(
    r"(?<!\w)" + _T + r"\b(?:\s+[\w'’-]+){0,3}?\s+(?:evacuat(?:es?|ed|ing)(?!\s+(?:the\s+)?(?:\w+\s+)?(?:wounded|injured|civilians?|residents|families|villagers|people|patients))|abandon(?:s|ed|ing)?|flee(?:s|ing)?|fled)\b",
    r"\b(?:evacuat(?:es?|ed|ing)|abandon(?:s|ed|ing)?)\s+(?:(?:its|their|the|all|some|two|three|several|more)\s+){0,2}(?:remaining\s+)?" + _T + r"\s*(?:staff|troops|personnel|" + _SITE + r")?\b",
    r"(?<!\w)" + _T + r"\b(?:\s+[\w'’-]+){0,2}?\s+(?:suspend(?:s|ed|ing)?|halt(?:s|ed|ing)?|stop(?:s|ped|ping)?|freez(?:es?|ing)|froze|cancel(?:s|led)?)\s+(?:(?!withdraw)[\w'’-]+\s+){0,3}?(?:patrols?|operations?|activit\w+|movements?|work|mission)\b",
    r"\b(?:suspend(?:s|ed)?|halt(?:s|ed)?|cancel(?:s|led)?)\s+(?:all\s+)?" + _T + r"\s+(?:patrols?|operations?|activit\w+|movements?|work|mission)\b",
    r"\b" + _GO + r"\b(?:\s+[\w'’-]+){0,8}?\s+(?:early|earlier than \w+|immediately|at once|suddenly|abruptly|overnight|hastily|(?:weeks|months) (?:early|ahead)|after (?:\w+\s+){0,3}?(?:attack|ambush|killing|killings|shelling|strike|deaths?))\b",
    r"\b(?:sudden|abrupt|hasty|emergency|immediate|early)\s+(?:" + _T + r"\s+)?(?:withdrawal|exit|departure|pull-?out|evacuation)\b",
    r"يونيفيل\s+(?:\S+\s+){0,2}?(?:تخلي|أخلت|تعلق|علقت|توقف|أوقفت)\s|(?:إخلاء|تعليق)\s+(?:\S+\s+){0,3}?\S*يونيفيل|انسحاب\s+(?:\S+\s+){0,2}?(?:مفاجئ|فوري|مبكر)")
_BLOCK_RX = _rx(
    r"\b(?:block(?:s|ed|ing)?|stop(?:s|ped)?|obstruct(?:s|ed)?|harass(?:es|ed)?|intercept(?:s|ed)?|confront(?:s|ed)?|surround(?:s|ed)?|bar(?:s|red)?|turn(?:s|ed)? back)\s+(?:[\w'’-]+\s+){0,3}?" + _T + r"\b",
    r"(?<!\w)" + _T + r"\b(?:\s+[\w'’-]+){0,3}?\s+(?:blocked|obstructed|harassed|surrounded|turned back|stopped by|intercepted|confronted by)\b",
    r"(?:اعتراض|يعترض\S*|اعترض\S*|منع|يمنع\S*|منعوا|محاصرة)\s+(?:\S+\s+){0,3}?\S*(?:يونيفيل|حفظ\s+السلام)")
_GONE_RX = _rx(
    r"\b(?:last|final)\s+(?:remaining\s+)?(?:batch of\s+)?(?:unifil|un|u\.n\.)\s+(?:peace-?keepers?|troops|soldiers|forces?|contingent|unit)\s+(?:have\s+|has\s+)?(?:leaves?|left|departs?|departed|withdraws?|withdrew|pulls? out|exits?)\s+(?:(?:southern|south)\s+)?lebanon\b",
    r"\bunifil(?:['’]s)?\s+(?:\w+\s+)?(?:completes?|completed|finish(?:es|ed)|concludes?)\s+(?:(?:its|the|full|final|troop)\s+){0,2}(?:withdrawal|pull-?out|departure|drawdown)\b(?!\s+(?:from|of)\s+(?!(?:the\s+)?(?:southern\s+|south\s+)?lebanon))",
    r"\bunifil\s+(?:withdrawal|pull-?out|departure)\s+(?:is\s+|now\s+)?complete[sd]?\b|\bunifil['’]s\s+(?:withdrawal|pull-?out|departure)\s+from\s+(?:(?:southern|south)\s+)?lebanon\s+(?:is\s+|now\s+)?complete[sd]?\b")
_MONTHS = ('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december')


def _clean(headline):
    s = _L5._DIACRITICS.sub('', str(headline or '')).translate(_WAR._SAME)
    return re.sub(r"(?<!\w)'|'(?!\w)", ' ', re.sub(r'\s+', ' ', s)).strip()[:400]


def _old_month(head, when):
    """"The April ambush" in a December report is an old event ("may" and "march" are also verbs)."""
    named = [m for m in _MONTHS if m not in ('may', 'march') and re.search(r'\b%s\b' % m, head, re.I)]
    recent = {when.month, (when - timedelta(days=9)).month}
    return bool(named) and not any(_MONTHS.index(m) + 1 in recent for m in named)


def _accuses(who, head):
    """One side of the war speaks, and not about its own act ("IDF says it hit a UN post by mistake")."""
    if who not in ('israel', 'hizballah'):
        return False
    return not (re.search(r"\b(?:admits?|acknowledges?|apologi[sz]es?|by mistake|mistakenly|accidentally|in error|says? (?:it|its|troops|forces|soldiers))\b", head, re.I)
                and not re.search((_WAR._HEZ if who == 'israel' else r"\b(?:israel\w*|idf)\b") + r"(?!['’]s)", re.sub(r"^\W*[\w'’]+", '', head), re.I))


def read(headline, when=None):
    """The line this headline sets: ATTACK, VACUUM, EXIT, BLOCKED or GONE, with CLAIM added when only
    one side of the war says it about the other. '' for everything else, the planned departure included."""
    head = _clean(headline)
    when = when or datetime.now(timezone.utc)
    if not _FORCE.search(head) or not (_NAMED.search(head) or _HERE.search(head) and not _AWAY.search(head)):
        return ''
    if any(int(y) != when.year for y in _WAR._YEAR.findall(head)) or _old_month(head, when):
        return ''
    if _GONE_RX.search(head) and not _NOT.search(head):
        return GONE
    if _BACK.search(head):
        return ''
    who = _WAR._speaker(head)
    if _VACUUM_RX.search(head) and not _NOT.search(head):
        return VACUUM + (CLAIM if _accuses(who, head) else '')
    for part in (p for p in _WAR._CLAUSE.split(head) if p):
        if _ATTACK_RX.search(part) and not _NOT.search(part) and not _ATTACKS_ON.search(part) and not _NEAR.search(part):
            return ATTACK + (CLAIM if _accuses(who, head) else '')
    if _OURS_RX.search(head) and not _NOT.search(head):
        return ATTACK
    if _EXIT_RX.search(head) and not _NOT.search(re.sub(r"\s+(?:amid|over)\s+[^,;]*$", '', head)):      # "... early amid security fears"
        return EXIT
    if _BLOCK_RX.search(head) and not _NOT.search(head):
        return BLOCKED
    return ''


# ── The red line ────────────────────────────────────────────────────────
_WHAT = {
    ATTACK: 'an attack on UN peacekeepers in Lebanon',
    VACUUM: 'an armed side in a post that the UN force left',
    EXIT: 'a sudden exit by the UN force, outside its plan',
    BLOCKED: 'a UN patrol stopped or harassed',
}


def state(week_ev, now=None):
    """{'act', 'near', 'line', 'outlets', 'why', 'reports', 'phase'} for the red line."""
    week_ev = week_ev or {}
    out = {'act': False, 'near': False, 'line': '', 'outlets': 0, 'why': '', 'reports': [], 'phase': phase(now), 'version': __version__}
    waiting = None
    for line in LINES:
        told, claims = _L5._reports(week_ev, line), _L5._reports(week_ev, line + CLAIM)
        if not told and not claims:
            continue
        act = line != BLOCKED and _L5._sets(told)
        what = _WHAT[line]
        why = ('Two or more outlets report %s' % what if act
               else 'Outlets report %s' % what if line == BLOCKED and len(told) > 1
               else 'One outlet reports %s, not yet confirmed by a second' % what if len(told) == 1 and line != BLOCKED
               else 'One outlet reports %s' % what if len(told) == 1
               else 'Reports of %s are not confirmed yet' % what if told
               else 'One side of the war reports %s. No one else confirms it' % what)
        found = dict(out, act=act, near=not act, line=line.split('_')[1], outlets=len(told), why=why,
                     reports=_L5._rows(_L5._sorted(told or claims)))
        if act:
            return found
        waiting = waiting or found
    return waiting or out


# ── The card on the stability page ──────────────────────────────────────
_LOOK = {   # line: (two outlets, one outlet, color, icon)
    ATTACK: ('Under Attack While Leaving', 'Attack Reported', '#dc2626', '🔴'),
    VACUUM: ('Armed Side in a UN Post', 'Vacuum Reported', '#dc2626', '🔴'),
    EXIT: ('Sudden Exit', 'Sudden Exit Reported', '#ea580c', '🟠'),
}
_STATUS = {ATTACK: 'under_attack', VACUUM: 'vacuum', EXIT: 'sudden_exit', GONE: 'withdrawn'}


def card(line='', outlets=0, now=None):
    """The card's words for today. `line` and `outlets` come from this week's news (from_news)."""
    ph, end, by, un = phase(now), _say(MANDATE_END), _say(WITHDRAW_BY), _say(UN_DECIDES_BY)
    tasks = ("Until they go, and if it is safe, they can still clear mines, help Lebanon's army and navy, report major events, "
             "and keep contact with the Lebanese and Israeli armies.")
    facts = {
        'mandate': "The UN force's mandate in south Lebanon ends on %s. Its troops then leave during %d. %s" % (end, WITHDRAW_BY.year, tasks),
        'leaving': "The UN force's mandate in south Lebanon ended on %s. Its troops leave during %d. %s" % (end, WITHDRAW_BY.year, tasks),
        'after': 'The UN force was due to leave Lebanon by %s. Its mandate ended on %s.' % (by, end),
    }[ph]
    status, label, color, icon = {
        'mandate': ('withdrawing', 'Mandate Ends %s %d' % (MANDATE_END.strftime('%b'), MANDATE_END.day), '#f59e0b', '⏳'),
        'leaving': ('withdrawing', 'Withdrawing in %d' % WITHDRAW_BY.year, '#f59e0b', '⏳'),
        'after': ('withdrawal_over', 'Withdrawal Year Over', '#6b7280', '🏁'),
    }[ph]
    if line == GONE and outlets >= 2:
        status, label, color, icon = 'withdrawn', 'Withdrawn', '#6b7280', '🏁'
        facts = "Two or more outlets report that the last UN troops left Lebanon. The force's mandate ended on %s." % end
    elif line in _LOOK and outlets:
        two, one, color, icon = _LOOK[line]
        status, label = _STATUS[line], two if outlets >= 2 else one
        facts = '%s this week. %s' % (('Two or more outlets report ' if outlets >= 2 else 'One outlet reports ') + _WHAT[line], facts)
    decide = ('The UN Security Council plans to decide by %s what support Lebanon gets next.' if _today(now) <= UN_DECIDES_BY
              else 'The UN Security Council was due to decide by %s what support Lebanon gets next.') % un
    watch = ("What to watch: who takes each post that the UN force leaves. A planned handover to Lebanon's army is not an alarm. "
             "An attack, a sudden exit, or Hizballah or Israeli forces in an empty post is.")
    if ph == 'after' or status == 'withdrawn':
        watch = "What to watch: who holds the posts that the UN force left."
    return {'status': status, 'label': label, 'color': color, 'icon': icon, 'mandate_note': facts,
            'watch_note': watch + ' ' + decide, 'phase': ph, 'line': line, 'outlets': outlets, 'sources': SOURCES}


def _outlet(article):
    """The newsroom behind a Google News title ("... - Reuters") or a Telegram post."""
    if 't.me/' in str(article.get('url') or ''):
        return 'telegram ' + str(article.get('source') or article.get('channel') or article.get('url')).split('/')[-1]
    m = re.search(r"\s[-–|]\s([^-–|]{2,60})$", str(article.get('title') or ''))
    return m.group(1).strip() if m else str(article.get('source') or '')


def _headline(article):
    return re.sub(r"\s[-–|]\s[^-–|]{2,60}$", '', str(article.get('title') or ''))


def from_news(articles, now=None):
    """(line, number of newsrooms, headlines) for the card, from this week's headlines. A claim by one side of the
    war and a blocked patrol do not change the card. With no event, the headlines are those on the departure."""
    now = now or datetime.now(timezone.utc)
    seen, leaving = {}, []
    for a in articles or []:
        head = _headline(a)
        line = read(head, now)
        row = {'title': str(a.get('title') or '')[:120], 'url': a.get('url') or ''}
        if line in _STATUS:
            seen.setdefault(line, {}).setdefault(_L5._newsroom(_outlet(a)), dict(row, status=_STATUS[line]))
        elif not line and _NAMED.search(head) and re.search(r"\b(?:withdr\w+|leav\w+|depart\w*|pull\w*|mandate|drawdown|exit|end(?:s|ing)?|replac\w+|after|post)\b", head, re.I):
            leaving.append(dict(row, status='withdrawing'))
    for line in (ATTACK, VACUUM, EXIT, GONE):
        if line in seen and (line != GONE or len(seen[line]) >= 2):
            return line, len(seen[line]), list(seen[line].values())[:5]
    unique = list({r['title'].lower(): r for r in leaving}.values())
    return '', 0, unique[:5]
