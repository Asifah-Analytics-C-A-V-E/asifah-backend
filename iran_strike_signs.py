"""
iran_strike_signs.py -- Asifah Analytics -- what the Iran strike watch reads from headlines and posts
v1.3.0 -- 1 January 2027

On Dec 31 2026 channels reported US tanker aircraft leaving Al Udeid, Israeli cities opened their
shelters, and the press reported that Washington weighed new strikes. The strike watch saw none of
the three. It did count six copies of one Iranian warning ("our forces are locked and loaded") as
American preparation. This file reads:

    planning   the US or Israel plans or weighs strikes on Iran (strike_signs.py does the reading)
    clearing   US aircraft or staff leave a Gulf base that Iran can reach
    shelters   Israeli cities open their shelters
    buildup    US bombers, fighters, tankers or carriers move toward the region (v1.1.0). The military
               tracker looks for fixed phrases ("diego garcia b-2"), so it missed "B-2 bombers deploy
               to Diego Garcia"

HOW IT COUNTS
  * One story counts once: a forwarded post or the same headline in two papers is one report.
  * Posts alone are a rumor. They weigh half, however many there are. One news outlet weighs 0.7,
    two weigh 1.0.
  * A sign has to be fresh: two days for a post or a move of aircraft, three days for the rest.
  * No sign here sets a level. A base that empties is a step to protect aircraft. In January 2026
    it came with no strike. In February 2026 the war began two days after it.

  * SEARCHES are two free Google News searches for each Iran scan (v1.1.0). The scan's own searches
    ask about the war, the talks and Hormuz, and none asks about bombers, Al Udeid or shelters. What
    they find goes to the strike watch only, so it cannot move Iran's level.

  * DENIALS (v1.3.0): a report that somebody denies, and a strike that nobody plans, count in no list of
    the watch. A headline keeps its other part: "Trump says nothing imminent as Pentagon briefs strike
    options" still reports the options. "Won't rule out" and "neither confirms nor denies" are no denials.

It calls no AI.
"""

import functools
import re
from datetime import datetime, timedelta, timezone

import banner_gate
import strike_signs as S

__version__ = '1.3.0'

_IRAN = r"(?:\biran(?:ian|ians|'s)?\b|\btehran\b|\birgc\b|\bnatanz\b|\bfordow\b|\bpickaxe mountain\b|إيران|ايران|طهران|איראן|иран\w*|伊朗)"
PROFILE = {'id': 'iran', 'name': 'Iran', 'actor': 'us', 'live': False, 'names': _IRAN, 'people': "iranian|iran's", 'bases': None, 'ripple': {}}
SEARCHES = {'id': 'iran', 'searches': (
    ('en', '(Iran OR "Middle East") ("US bombers" OR "B-2" OR "B-52" OR "aircraft carrier" OR "F-22" OR "refueling tankers" OR "Al Udeid")'),
    ('en', 'Israel Iran shelters (open OR opens OR reopen)'))}
PROFILE_ISRAEL = dict(PROFILE, actor='israel')

# Gulf bases with US aircraft or staff, inside the reach of Iran's missiles.
_BASE = re.compile(r"\bal[- ]?ud[ei]+d\b|\bal[- ]?dhafra\b|\bali al[- ]?salem\b|\bprince sultan (?:air ?base|ab)\b|\bcamp arifjan\b|\bnsa bahrain\b|\bfifth fleet\b|\b5th fleet\b|"
                   r"\b(?:us|u\.s\.|american) (?:air ?)?bases? in (?:qatar|kuwait|bahrain|the uae|saudi arabia|the gulf)\b|\b(?:gulf|qatar|kuwait|bahrain) (?:air ?)?bases?\b|قاعدة العديد|العديد الجوية")
_THING = re.compile(r"\bstratotankers?\b|\bkc-?\d+\w*|\b(?:refuel(?:l)?ing |aerial )?tankers?\b|\baircraft\b|\b(?:war)?planes?\b|\bjets?\b|\bc-?17\w*|\bpersonnel\b|\btroops\b|\bstaff\b|\bservice members\b|\bships?\b|طا[ئي]رات|جنود|قوات|[أا]فراد")          # fold() takes the hamza off
_LEAVES = re.compile(r"\b(?:evacuat\w*|vacat\w*|leav(?:e|es|ing)|left|depart\w*|withdr\w+|pull(?:s|ed|ing)?(?: out)?|relocat\w*|clear(?:s|ed|ing)? out|empt(?:y|ies|ied|ying)|mov(?:e|es|ed|ing) (?:[\w'-]+ ){0,3}?(?:out|away)|flown out|fly(?:ing)? out)\b|"
                     r"تغادر|مغادرة|غادرت|[إا]خلاء|تخلي|سحب|تسحب|انسحاب")
_EMPTIES = re.compile(r"\b(?:us|u\.s\.|america|pentagon|washington) (?:evacuates?|vacates?|empties|clears out)\b")
_CLEAR_NOT = re.compile(r"\b(?:return\w*|arriv\w*|back to|no (?:evacuation|sign)|den(?:y|ies|ied)|not (?:evacuat\w*|leaving|withdrawing)|false|routine|rotation|january|february|march|2025|years? ago|months? ago|anniversar\w*|"
                        r"no (?:plans?|need|withdrawal|pull-?out|us|u\.s\.|american|troops|aircraft|personnel)|(?:not|never|won't|isn't|aren't|hasn't|haven't|didn't) (?:being |been |plan\w* to |going to )?(?:evacuat\w*|vacat\w*|leav\w*|left|depart\w*|withdr\w*|pull\w*|relocat\w*|mov\w*)|(?:rules?|ruled) out|"
                        r"oil tankers?|crude|cargo ships?|merchant|deals?|sale)\b|\?")
_SHELTER = re.compile(r"\b(?:open(?:s|ed|ing)?|unlock\w*|prepar\w+|ready(?:ing)?|keep(?:s|ing)?)\b(?: [\w'-]+){0,5} (?:shelters?|safe rooms)\b|\bshelters? (?:\w+ ){0,3}(?:open(?:s|ed)?|reopen\w*|unlocked)\b|פתיחת מקלטים|פותחת? (?:את )?(?:ה)?מקלטים|פתחו (?:את )?(?:ה)?מקלטים|المدن الإسرائيلية تفتح الملاجئ|تفتح الملاجئ")
_ISRAEL = re.compile(r"\bisrael\w*|\btel aviv\b|\bramat gan\b|\bherzliya\b|\bhaifa\b|\bjerusalem\b|\bbeersheba\b|\bashdod\b|\bashkelon\b|מקלטים|إسرائيل")
_SHELTER_NOT = re.compile(r"\b(?:homeless|animal|clos(?:e|es|ed|ing) (?:\w+ )?shelters|no need|not open\w*|storm|flood\w*|january|february|march|2025|years? ago)\b")

_SHELTER_NEG = re.compile(r"\bno (?:new )?(?:orders?|instructions?|directives?|decisions?|plans?|calls?|requests?|guidance) to\b|\b(?:not|never|won't|isn't|aren't|hasn't|haven't|didn't|yet to|rules? out|ruled out) (?:[\w'-]+ ){0,2}?(?:open|order|prepar|ready|unlock|instruct|tell|told|ask)\w*")

# US forces move toward the region. strike_signs.py knows the aircraft and the ships. Here: which place, and which way.
_REGION = re.compile(r"\b(?:middle east|mideast|diego garcia|(?:persian|arabian) gulf|gulf of oman|arabian sea|red sea|strait of hormuz|centcom|central command|al[- ]?ud[ei]+d|al[- ]?dhafra|prince sultan|muwaffaq salti|near iran|"
                     r"israel\w*|nevatim|ovda|ben gurion|qatar|bahrain|kuwait|uae|emirates|saudi arabia|jordan|iraq|cyprus|akrotiri|oman)\b|\bgulf\b(?! (?:of (?:mexico|america|aden|guinea|california)|coast))|الشرق الأوسط|الشرق الاوسط|دييغو غارسيا|الخليج|המזרח התיכון")
_TO = (r"\b(?:arriv\w*|touch(?:es|ed)? down|assembl\w*|expands?|expanded|ramps? up|build(?:s|ing) up|deploy\w*|send(?:s|ing)?|sent|surg(?:e|es|ed|ing)|pour\w*|stream\w*|flock\w*|rush\w*|dispatch\w*|reinforc\w*|bolster\w*|build-?up|builds up|amass\w*|mass(?:es|ed|ing)|gather\w*|converg\w*|"
       r"reposition\w*|position(?:s|ed|ing)|station(?:s|ed|ing)|forward[- ]deployed|land(?:s|ed|ing)?|spotted|order(?:s|ed) \w+|add(?:s|ed|ing)?|extend(?:s|ed|ing)?|return(?:s|ed|ing)? to (?:the )?(?:middle east|red sea|arabian sea|persian gulf)|join(?:s|ed|ing)?|enter(?:s|ed|ing)?|"
       r"(?:mov(?:e|es|ed|ing)|fl(?:y|ies|ew|ying|own)|head(?:s|ed|ing)?|bound|en route|sail(?:s|ed|ing)?|steam(?:s|ed|ing)?|leav(?:e|es|ing)|left|depart\w*|on (?:its|their|the) way|shift(?:s|ed|ing)?|transit\w*)(?: [\w'.-]+){0,6}? (?:to|toward|towards|into|for|in|near))\b|"
       r"وصول|تصل|ترسل|إرسال|ارسال|نشر|تنشر|تعزيز|نحو|إلى|الى")
_US_FORCE = re.compile(S._US + r"|\buss [a-z]|\bb-?(?:1b?|2|21|52h?)s?\b|\bf-?22s?\b|\bkc-?(?:135|46|10)\w*|\bstratotankers?\b|\bair force\b|\bnavy\b|\bnavy's\b|(?:ال)?ام[ير]{2}كي\w*|الأميركي\w*|واشنطن|الولايات المتحدة")
_SHIPS = re.compile(r"\b(?:aircraft carriers?|carrier(?:'s)? (?:stay|tour|deployment)|carriers,? (?:and )?(?:jets|warships|bombers|destroyers)|(?:second|third|another|navy|nuclear|supercarrier|us|u\.s\.|american) carriers?|supercarriers?|carrier (?:strike )?groups?|strike groups?|uss [a-z][\w.]*|amphibious (?:\w+ )?(?:ships?|group)|warships?|destroyers?|(?:guided-missile|cruise-missile|ohio-class|missile) submarines?)\b|حاملة (?:ال)?طا[ئي]رات")
_AIR_MORE = re.compile(r"\b(?:military aircraft|air ?power|(?:air|naval) assets|b-?52s?|b-?2s?)\b|قاذفات|طا[ئي]رات التزود|مقاتلات")
_BUILD_NOT = re.compile(r"\b(?:from the (?:middle east|gulf|region)|out of the (?:middle east|gulf|region)|from (?:al[- ]?ud[ei]+d|qatar|bahrain|kuwait|diego garcia)|(?:head|return|sail|go|come)\w* (?:back )?home|homecoming|homeport|back to (?:the )?(?:us|united states|norfolk|san diego|guam)|"
                        r"withdr\w+|pull(?:s|ed|ing)? (?:out|back)|draw ?down|no (?:sign|plans?|bombers|new|forward|us|u\.s\.|american|additional|extra|more|further|need)|(?:won't|isn't|aren't|hasn't|haven't|didn't) (?:send|deploy|mov|position|add|order)\w*|rul(?:es|ed|ing) out|not (?:sending|send|deploy\w*|mov\w*|seen)|den(?:y|ies|ied)|without|yet to|halt\w*|cancel\w*|delay\w*|caribbean|cuba|havana|venezuela|(?:to|toward|towards|in|into|for) (?:the )?(?:[\w-]+ )?(?:indo-)?pacific|taiwan|"
                        r"sale|sells?|sold|buys?|deal|crash\w*|shot down|shoots? down|collid\w*|struck|hits?|bomb(?:s|ed|ing|ard\w*)|strikes? (?:on|hit|targets?)|launched strikes|intercept\w*|museum|air ?show|exercises?|drills?|retir\w+|"
                        r"what is|how |why |explain\w*|history|anniversar\w*|years? ago|months? ago|2025|january|february|march|april|may 20\d\d|june|could|might|may|if|should|"
                        r"(?<!near )(?:iran(?:ian)?|houthis?|irgc|russian?|chinese|israeli|british|uk|french|indian|german|greek|italian|turkish) (?:\w+ )?(?:bombers?|jets?|warplanes?|fighters?|tankers?|warships?|destroyers?|carriers?|frigates?|navy))\b|\?")
# Which way? A verb of leaving that reaches a place in the region first ("leaves Arabian Sea", "departs Middle East for Europe")
# is a move out. With "for" or "to" before the place ("leaves Norfolk for the Middle East") it is a move in.
_MOVES_OUT = re.compile(r"\b(?:leav(?:e|es|ing)|left|depart(?:s|ed|ing)?|exit(?:s|ed|ing)?|quit(?:s|ting)?|vacat\w*|end(?:s|ed|ing)?|wrap(?:s|ped)? up|complet\w+|finish\w*|from|out of)\b"
                        r"(?: (?!(?:for|to|toward|towards|into|en|bound)\b)[\w.'-]+){0,3}? (?:the )?(?:" + _REGION.pattern + r")|\b(?:leav(?:e|es|ing)|left|depart(?:s|ed|ing)?|head(?:s|ed|ing)?|bound) for home\b|"
                        r"(?:تغادر|غادرت|مغادرة|تنسحب|انسحاب|سحب|تسحب)(?: (?!الى|إلى|نحو)\S+){0,2}? (?:من )?(?:" + _REGION.pattern + r")")
_MISHAP = re.compile(r"\b(?:emergency landings?|accident\w*|mishaps?|malfunction\w*|engine (?:failure|trouble|problem|fire)|blamed on|skid\w*|runway|catch(?:es)? fire|caught fire|fire (?:aboard|on board)|lost at sea|falls? overboard|fell overboard|eject\w*|injur\w*|killed|dead|dies|died|runs? aground|ran aground)\b")
_CARGO = re.compile(r"\b(?:oil|crude|lng|fuel|cargo|merchant|barrels?|petrol\w*|seiz\w*|mines?|mined|shadow fleet|escort\w*|convoys?|shipping|airlines?|flights|passengers?|routes?)\b")

# Iran speaks about its own forces. That is a warning, not American or Israeli preparation.
_IRAN_SPEAKS = re.compile(r"\b(?:araghchi|araqchi|pezeshkian|ghalibaf|qalibaf|khamenei|irgc|sepah|iranian (?:army|foreign minister|military|navy|officials?|president|commander)|iran(?:'s)? (?:foreign minister|army|military|president|navy|armed forces)|"
                          r"iran (?:says?|said|warns?|warned|vows?|declares?|insists?|claims?|threatens?))\b|عراقجي|عراقچی|بزشكيان")


def _ready(items, now, days):
    """The pool with a real outlet on each item, dated inside the window. Google's search words are no outlet."""
    out = []
    for a in items or []:
        if not isinstance(a, dict):
            continue
        when = banner_gate._item_time(a)
        if when is None or not (now - timedelta(days=days) <= when <= now + timedelta(hours=1)):
            continue
        social = banner_gate.is_social(a)
        name = '' if social else str(a.get('outlet') or '').strip().lower()
        if not social and not name:
            url = banner_gate._url(a)
            tail = banner_gate._TITLE_SUFFIX_RX.search(banner_gate._title(a))
            name = tail.group(1).strip().lower() if tail and ('news.google' in url or not url) else banner_gate._host(url)
        if not social and not name:
            continue
        b = dict(a, outlet=name or str(banner_gate._source_name(a)).lower(), feed_type='social' if social else 'rss', publishedAt=when.isoformat())
        # The first sentence says what the post reports. The rest is background ("the last time this happened ...").
        t = S.fold(a.get('title') or a.get('text') or '') if social else S.fold(S.headline(b, name))
        t = re.split(r"(?<=[a-z0-9]{3})[.!] (?=[a-z\"'])", t)[0] if social else t
        out.append((b, social, told(t), when))
    return out


def _forward(text, seen):
    """A copy of a post: the same words, or one inside the other (a channel often cuts what it forwards)."""
    bag = S._bag(text)
    return any(S._same(bag, b) or (min(len(bag), len(b)) >= 6 and len(bag & b) >= 0.85 * min(len(bag), len(b))) for b in seen)


def _count(rows):
    """rows of one sign -> {'weight', 'grade', 'outlets', 'posts', 'items'}, or None."""
    seen, news, posts, items = [], {}, 0, []
    for b, social, text, when in sorted(rows, key=lambda r: (r[1], r[3])):       # news first
        if _forward(text, seen):
            continue
        seen.append(S._bag(text))
        if social:
            posts += 1
        elif b['outlet'] in news:
            continue
        else:
            news[b['outlet']] = when
        items.append(b)
    if not items:
        return None
    n = len(news)
    return {'weight': 1.0 if n >= 2 else 0.7 if n == 1 else 0.5, 'grade': 'two outlets' if n >= 2 else 'one outlet' if n == 1 else 'rumor',
            'outlets': sorted(news), 'posts': posts, 'items': items}


def _signal(got, rationale):
    if not got:
        return {'active': False}
    return {'active': True, 'confidence': 'rumored' if got['grade'] == 'rumor' else 'osint', 'weight': got['weight'], 'grade': got['grade'], 'outlets': got['outlets'][:8],
            'match_count': len(got['items']), 'rationale': rationale,
            'top_matches': [{'title': (a.get('title') or '')[:140], 'url': a.get('url') or a.get('link') or '', 'source': a['outlet'], 'keyword': got['grade']} for a in got['items'][:4]]}


def is_clearing(text):
    return bool(_BASE.search(text) and (_THING.search(text) or _EMPTIES.search(text)) and _LEAVES.search(text) and not _CLEAR_NOT.search(text))


def is_shelters(text):
    if _SHELTER_NEG.search(text):
        text = _rest(text, _SHELTER_NEG)      # "cities open shelters, but the army did not order it" keeps its first part
    return bool(_SHELTER.search(text) and _ISRAEL.search(text) and not _SHELTER_NOT.search(text))


def is_buildup(text):
    """US bombers, fighters, tankers, carriers or warships move toward the region. Text folded, headline only."""
    air = (S._PLANE.search(text) and not re.search(r"\bairlines?\b|\bpassengers?\b", text)) or _AIR_MORE.search(text) or (S._TANKERS.search(text) and not _CARGO.search(text))
    sea = _SHIPS.search(text) and not _CARGO.search(text)
    return bool((air or sea) and _REGION.search(text) and _US_FORCE.search(text) and re.search(_TO, text) and not _BUILD_NOT.search(text) and not _MOVES_OUT.search(text)
                and not _MISHAP.search(text) and not is_clearing(text))


_KINDS = (('bombers', re.compile(r"\bbombers?\b|\bb-?(?:1b?|2|21|52h?)s?\b|قاذفات")), ('carriers', re.compile(r"\bcarriers?\b|\bstrike groups?\b|حاملة")),
          ('tankers', re.compile(r"\btankers?\b|\bkc-?\d+|\bstratotankers?\b|طا[ئي]رات التزود")), ('fighters', re.compile(r"\bfighters?\b|\bf-?\d\d\w?s?\b|\bjets?\b|\bwarplanes?\b|مقاتلات")))


# The US or Israel says that no strike is planned, or quotes Iran's own warning back. On Jan 1 2027 "Trump says no
# 'imminent' plans to strike Iran" counted as preparation for a strike.
# "Rules out", "cancels" and "postpones" deny a strike only when a strike, an attack or a plan is what is ruled out:
# not in "Trump rules out talks with Iran", and not in "strikes cannot be ruled out".
_STRIKE = r"(?:air)?(?:strikes?|attacks?|operations?|bombing|invasion|war|military (?:action|options?)|plans?)\b"
_BETWEEN = r"(?: (?!(?:talks?|deals?|negotiations?|meetings?|summits?|visits?|trips?|leave|diplomacy|to|not|never|cannot|no|\w+n't)\b)[\w'\"-]+){0,3}? "
# "Won't deny", "neither confirms nor denies" and "denied access" are no denial of a report.
_DENY = r"(?<!nor )(?<!to )(?<!not )(?<!n't )(?<!cannot )(?<!no )\bden(?:y|ies|ied|ying|ials?)\b(?! (?:[\w'-]+ )?(?:access|entry|visas?|permission|overflight)\b)"
_SAYS_NO = re.compile(r"\b(?:no|nothing|not|without|isn't|aren't|never)\b(?: [\w'\"-]+){0,2}? ['\"]?(?:imminent|planned|plans?|preparing|planning|considering)\b"
                      r"|" + _DENY +
                      r"|(?<!not )(?<!n't )(?<!never )(?<!without )\b(?:rul(?:es|ed|ing) out|call(?:s|ed|ing) off|cancel\w*|shelv\w+|postpon\w*|back(?:s|ed|ing) (?:away|down|off))" + _BETWEEN + _STRIKE
                      + r"|\b" + _STRIKE + _BETWEEN.replace('}? ', '} ') + r"(?:ruled out|called off|cancell?ed|shelved|postponed|put on hold)\b"
                      r"|\b(?:copied|used|stole|borrowed) my (?:term|words?|line|phrase)\b"
                      r"|['\"]locked and loaded['\"] (?:remark|comment|line|phrase|term)")
# A headline splits at commas and joining words, and at "and" only when a new verb follows, with or without a new subject.
_VERB = (r"(?:weigh|order|move|send|deploy|brief|read(?:y|ie)|prepare|review|consider|deny|denie|say|warn|position|approve|plan|put|boost|build|reinforce|rush|ship|fly|flie|"
         r"draw|finali[sz]e|eye|threaten|vow|mull|stage|load|tell|ask|want|press|call|cancel|postpone|rule|back|push|keep|hold|discuss|present|receive|get|shift|transfer|deliver|pre-?position)(?:s|ed|d)?")
_CLAUSE = re.compile(r"[.;:,!?]+['\"]?\s+|\s[-|]\s|\b(?:but|as|while|after|even though|though|although|despite|yet)\b"
                     r"|\band\b(?= (?!(?:no|not|nor|never)\b)(?:[\w'-]+ ){0,2}?" + _VERB + r"\b)")


# v1.3.0: somebody denies the report itself, whatever it is about ("Iran denies that Tehran airport closed").
_DENIED = re.compile(_DENY + r"|\b(?:refut|debunk)\w*\b|\b(?:dismiss|reject)(?:es|ed|ing)? (?:[\w'-]+ ){0,2}(?:reports?|claims?|rumou?rs?)\b|\b(?:false|fake) (?:reports?|claims?|rumou?rs?|news|alarms?)\b|"
                     r"\b(?:reports?|claims?|rumou?rs?)(?: [\w'-]+){0,10} (?:is|are|was|were) (?:false|fake|wrong|not true|untrue)\b|\b(?:untrue|baseless|unfounded|not true|no truth|hoax)\b|"
                     r"\b(?:there (?:are|were|have been) )?no (?:(?:us|u\.s\.|american|israeli) (?:air ?)?strikes?|(?:air ?)?strikes? (?:on|in|against) iran)\b|\b(?:ينفي|تنفي|ينفون|نفى|نفيا|لا صحة)\b|(?:تکذیب|تكذيب)|(?:מכחיש|הכחיש)")


# "Airport closed? Not true" and "Tehran denies: airport closed" are one statement.
_VERDICT = re.compile(r"[?!.:]['\"]? (?=(?:not true|false|untrue|fake|hoax|no truth)\b)|(?<=denies):(?= )|(?<=denied):(?= )|(?<=تنفي):(?= )|(?<=ينفي):(?= )|(?<=نفى):(?= )")


def _rest(text, *rules):
    """The parts of a folded text that match none of the rules."""
    text = ' '.join(_VERDICT.sub(' ', text).split())
    return ' | '.join(c for c in _CLAUSE.split(text) if c and not any(rx.search(c) for rx in rules))


def says_no(text):
    """No strike is planned, or the report is denied."""
    t = S.fold(text)
    return bool(_SAYS_NO.search(t) or _DENIED.search(t))


def without_denials(title):
    """The parts of a headline that deny nothing: "Trump says nothing imminent as Pentagon briefs strike options"
    keeps its second part."""
    return _rest(S.fold(title), _SAYS_NO, _DENIED)


@functools.lru_cache(maxsize=16384)
def told(text):
    """The text without the reports that somebody denies. A text with no denial comes back as it is."""
    return _rest(S.fold(text), _DENIED) if _DENIED.search(text.lower()) else text


_NO_BEFORE = re.compile(r"(?:\b(?:no|not|never|without|[a-z]+n't)\b|(?<!not )(?<!n't )(?<!never )(?<!without )\b(?:rul(?:es|ed|ing) out|reject(?:s|ed|ing)?|refus(?:es|ed|ing)|declin(?:es|ed|ing)|cancel\w*|scrap(?:s|ped))\b)"
                        r"(?: (?!(?:why|how|only|rul\w+|den\w+|decision|decided)\b)[\w'-]+){0,3}? ['\"]?$")
_NO_AFTER = re.compile(r"^['\"]?(?: [\w'-]+){0,3}? (?<!not )(?<!n't )(?:ruled out|called off|cancell?ed|rejected|scrapped|off the table)\b")


def says(text, phrase):
    """Is the phrase there, and not only as "no ..." or "... ruled out"?"""
    at = text.find(phrase)
    while at >= 0:
        if not _NO_BEFORE.search(text[max(0, at - 90):at]) and not _NO_AFTER.search(text[at + len(phrase):at + len(phrase) + 90]):
            return True
        at = text.find(phrase, at + 1)
    return False


def own_news():
    """The strike watch's own two searches. [] when they fail."""
    try:
        import time
        import requests

        def get(url):
            got = requests.get(url, timeout=12, headers={'User-Agent': 'Mozilla/5.0'})
            return got.content if got.status_code == 200 else None
        out = S.feeds(SEARCHES, get, lambda: time.sleep(0.4))
        try:
            from redated import is_redated
            out = [a for a in out if not is_redated(a)]
        except Exception as e:
            print('[Strike Window] old-date check skipped: %s' % str(e)[:80])
        print('[Strike Window] own searches: %d headlines' % len(out))
        return out
    except Exception as e:
        print('[Strike Window] own searches skipped: %s' % str(e)[:100])
        return []


def iran_speaks(text):
    return bool(_IRAN_SPEAKS.search(S.fold(text)))


def base_clearing(items, now=None):
    now = now or datetime.now(timezone.utc)
    got = _count([r for r in _ready(items, now, 2) if is_clearing(r[2])])
    how = {'two outlets': 'Two or more outlets report', 'one outlet': 'One outlet reports', 'rumor': 'Rumor, no news outlet yet: channels report'}
    return _signal(got, got and ('%s that US aircraft or staff leave a base in the Gulf. This protects them from an Iranian answer. It came two days before the '
                                 'war in February 2026, and with no strike in January 2026.' % how[got['grade']]))


def shelters(items, now=None):
    now = now or datetime.now(timezone.utc)
    got = _count([r for r in _ready(items, now, 3) if is_shelters(r[2])])
    how = {'two outlets': 'Two or more outlets report', 'one outlet': 'One outlet reports', 'rumor': 'Rumor, no news outlet yet: channels report'}
    return _signal(got, got and '%s that Israeli cities open their shelters. City halls decide this. It is not an order from the army.' % how[got['grade']])


def buildup(items, now=None):
    """US forces move toward the region. Full weight only when two outlets report the same kind of force (bombers,
    carriers, tankers, fighters) and one of them is a newsroom with its own sources. Google News puts new dates on
    old stories: on Dec 31 2026 "US Deploys Third Aircraft Carrier to Middle East" stood there as two days old, from
    one small site, and it was a story from the spring. Without the second outlet it weighs half, as a rumor does."""
    now = now or datetime.now(timezone.utc)
    rows = [r for r in _ready(items, now, 3) if is_buildup(r[2])]
    sure = []
    for name, rx in _KINDS:
        same = [r for r in rows if rx.search(r[2])]
        one = _count(same)
        if one and one['grade'] == 'two outlets' and any(S.origin(o, '') for o in one['outlets']):
            sure.append(name)
    got = _count(rows)
    if not got:
        return {'active': False}
    if not sure:
        got.update(weight=0.5, grade='one outlet' if got['outlets'] else 'rumor')
    else:
        got.update(weight=1.0, grade='two outlets')
    out = _signal(got, ('Two or more outlets report that US %s move toward the region.' % ' and '.join(sure) if sure else
                        'Not confirmed: a report says that US aircraft or warships move toward the region. No second outlet reports the same move yet.' if got['outlets'] else
                        'Rumor, no news outlet yet: channels report that US aircraft or warships move toward the region.')
                  + ' They can carry out or support a strike. They can also be pressure alone.')
    out.update(sure=bool(sure), kinds=sure)
    return out


def strike_planning(items, now=None):
    """The US or Israel plans strikes on Iran, read by strike_signs.py from news headlines only. {'weight', 'grade', ...} or None."""
    now = now or datetime.now(timezone.utc)
    news = [(r[0], S.fold(S.headline(r[0], r[0]['outlet']))) for r in _ready(items, now, 3) if not r[1]]
    best = None
    for profile in (PROFILE, PROFILE_ISRAEL):
        # v1.3.0: "Trump says no 'imminent' plans for Iran strikes" plans nothing, unless its other part does.
        left = [a for a, t in news if not says_no(t) or S.planning(without_denials(t), profile)]
        sign = S.read(left, profile, now=now, days=3)['signs'].get('planning')
        if sign and (best is None or (sign['grade'] == 'corroborated') > (best['grade'] == 'corroborated')):
            best = sign
    if not best:
        return None
    sure = best['grade'] == 'corroborated'
    return {'weight': 1.0 if sure else 0.5, 'sure': sure, 'outlets': best['outlets'], 'reports_by': best['reports_by'], 'items': best['items'],
            'say': ('Two or more outlets, each with its own sources, report plans for strikes on Iran. A plan is not an order.' if sure else
                    'Plans for strikes on Iran are reported, and the reports go back to one source.')}
