"""
story_once.py -- Asifah Analytics -- Military cards of the two Koreas
v1.0.0 -- 30 December 2026

ONE STORY COUNTS ONCE.

On Dec 30 2026 North Korea's military card read High (41 points, 44 reports) with
no missile launch that week. Nearly every report was about one speech by Kim
Jong Un, and each outlet added its own points.

THE RULE
  * Reports of one story are one signal. More outlets add a little confidence
    (the same small bonus that a named ship gets), not a full score each.
  * A story lasts 72 hours. A later speech or announcement is a new story.
  * AN ACT IS NEVER MERGED WITH TALK. An act is a nuclear test, an attack or an
    exchange of fire, a missile launch, or a crossing of the border. Reports of
    one kind of act are one story per 24 hours, so acts on two days are two stories.
  * An act that two outlets report sets a level by itself:
      nuclear test by North Korea ............ High
      attack or crossing with deaths ......... High (two outlets report the deaths)
      attack, exchange of fire, crossing ..... Elevated (both Koreas' cards)
      missile launch by North Korea .......... Elevated
    Words alone do not. A second act of the same kind adds its normal score.
  * A plan or a threat ("prepares for", "vows") is talk, and so is the word
    "missile" in a story about a speech.

HOW TWO REPORTS ARE MATCHED (headline only)
  They share two or more content words, or both carry Kim's words.

It calls no news source, and it never raises: on an error the signals come back
as they were.
"""

import math
import re
from datetime import datetime, timedelta, timezone

__version__ = '1.0.0'

ACTORS = ('north_korea', 'south_korea')
STORY_HOURS = 72
ACT_HOURS = 24
ACT_WEIGHT = 4.0                 # the tracker's own weight for a missile test or launch
BONUS_PER_DOUBLING = 0.18        # the tracker's own corroboration bonus
BONUS_CAP = 1.6

_TAIL = re.compile(r"\s[-\u2013\u2014|]\s([^-\u2013\u2014|]{2,60})$")

# "North launches", "the North's": headlines from Seoul often leave out "Korea".
_DOES = (r"(?='s\b|\s+(?:fires?|fired|launch\w*|test\w*|conduct\w*|shell\w*|attack\w*|cross\w*|sends?|sent|flies|flew|"
         r"carri\w+|detonat\w*|shoots?|shot|open\w*|violat\w*|return\w*|sinks?|sank|torpedo\w*|exchange\w*)\b)")
_NORTH = r"north korea[n']?s?|n\. ?korea[n']?s?|dprk|pyongyang|(?:two|both|the) koreas|kim jong[- ]un|kim\b|the north\b|north" + _DOES
_NAMES = [
    ('north_korea', re.compile(r"\b(?:%s)" % _NORTH)),
    ('south_korea', re.compile(r"\b(?:south korea|s\. ?korea|seoul|the south\b|south" + _DOES + ")")),
    ('other', re.compile(r"\b(?:u\.s\.|us\b|united states|america|washington|japan|tokyo|russia|moscow|ukrain|kyiv|"
                         r"china|chinese|beijing|iran|israel|houthi|india|pakistan|taiwan)")),
]
_WEAPON = r"(?:missiles?|rockets?|projectiles?|icbms?|slbms?|srbms?|irbms?|satellites?)"
_FIRED = r"(?:fires?|fired|firing|launch(?:es|ed|ing)|test[- ]?fir(?:es?|ed|ing)|test[- ]?launch(?:es|ed)?|" \
         r"shoots?|shot|lobs?|lobbed|tests|tested)"
_LAUNCH_RX = (
    re.compile(r"\b(%s)\b[^.;]{0,60}?\b%s\b" % (_FIRED, _WEAPON)),
    re.compile(r"\b%s\b[^.;,]{0,20}?\b(launch(?:es|ed)?|tests?|tested|fired|firings?|barrage|salvo|flew|flies|overflies|"
               r"lands?|landed|falls?|fell|splash\w*)\b" % _WEAPON),
    re.compile(r"\b(oversees?|oversaw|observes?|observed|watch(?:es|ed)|guides?|guided|supervis\w+|attends?|attended|"
               r"conducts?|conducted|carries out|carried out)\b[^.;]{0,30}?\b(?:launch\w*|test\w*|firing)\b[^.;]{0,30}?\b%s\b" % _WEAPON),
)
# Talk of a launch that has not happened, or an old one.
_NOT_YET = re.compile(r"\b(?:to|will|would|could|may|might|can|vows?|vowed|plans?|planned|planning|prepar\w+|ready|readies|"
                      r"signs of|imminent|possible future|expected|threatens?|if|ban on|halt|stop|without)\s+"
                      r"(?:[\w'-]+\s+){0,3}$")
_OLD = re.compile(r"\b(?:this year|last (?:week|month|year)|earlier this|in numbers|since january|look back|years? of|history of)\b")
_NOT_OURS = re.compile(r"\b(?:kyiv|ukrain\w*|kursk|russia\w* (?:fire|launch|use|strike|attack)\w*)\b")

# ---- Other acts ----
_NUKE = r"(?:nuclear|atomic|hydrogen|thermonuclear|h-bomb)"
_NUKE_TEST = _NUKE + (r" (?:bomb |weapons? |device )?(?:test|detonation|explosion|blast)\b"
                      r"(?! (?:site|ban|treaty|tunnel|ground|moratorium|plan|threat|fear|preparation))")
_NUKE_RX = (    # group 1 is the test itself: the country named before it is the one that tested
    re.compile(r"\b(?:conducts?|conducted|carries out|carried out|performs?|performed|holds?|held|sets off|claims?|claimed|"
               r"announces?|announced|confirms?|confirmed|detects?|detected|condemn\w*|denounc\w*|after|following)\b"
               r"[^.;]{0,40}?\b(%s)" % _NUKE_TEST),
    re.compile(r"\b(?:detonates?|detonated|explodes?|exploded|tests|tested)\b[^.;]{0,30}?\b(%s (?:bomb|device|warhead))" % _NUKE),
    re.compile(r"\b(%s)[^.;]{0,30}?\b(?:confirmed|detected|conducted|carried out|registered|triggers?|shakes?|sparks?|draws?|"
               r"rattles?|shocks?|condemn\w*|magnitude|quake|tremors?|felt)\b" % _NUKE_TEST),
    re.compile(r"\b((?:artificial|man-made) (?:earth)?quake)\b"),
)
_TARGET = (r"(?:the |a |an |its )?(?:south|s\. ?korea\w*|seoul|north|n\. ?korea\w*|troops|soldiers|marines|ships?|warships?|vessels?|"
           r"boats?|guards?|posts?|patrols?|border|islands?|yeonpyeong|baengnyeong|navy|naval|fishing)")
_ATTACK_RX = (
    re.compile(r"\b(fires?|fired|firing)\b (?!warning)[^.;,]{0,25}?\b(?:artillery|shells?|rounds|(?<!warning )shots|torpedo(?:es)?|machine guns?|mortars?)\b"),
    re.compile(r"\b(fires?|fired|opens? fire|opened fire)\b (?:on|at) %s" % _TARGET),
    re.compile(r"\b(shelling|shelled|shells(?= (?!to\b|for\b|from\b|sent\b|used\b))|returns? fire|returned fire|opens? fire|opened fire|"
               r"firefight|gunfight|exchang\w+ (?:of )?(?:fire|gunfire|shots)|torpedo(?:es|ed)|skirmish\w*|shot dead|ambush\w*)\b"),
    re.compile(r"\b(attacks?|attacked|sinks?|sank|sunk|strikes?|struck|hits?|seizes?|seized|shoots? down|shot down)\b "
               r"[^.;]{0,30}?\b(?:ships?|warships?|corvette|frigate|vessels?|boats?|islands?|guard posts?|patrols?|troops|soldiers|marines|"
               r"aircraft|planes?|jets?|helicopters?)\b"),
    re.compile(r"\b(?:ships?|warships?|corvette|frigate|vessels?|boats?|islands?|guard posts?|patrols?|troops|soldiers|marines|"
               r"civilians|aircraft|planes?|jets?|helicopters?) (?:\w+ )?(sunk|hit|struck|attacked|seized|shot down|torpedoed|shelled|killed) "
               r"(?:by|in (?:an? |the )?(?:n\. ?korea\w*|north\w*|attacks?|shelling|clash\w*|firefight|gunfight|exchange))\b"),
    re.compile(r"\b(clash(?:es|ed)?)\b[^.;]{0,40}?\b(?:border|dmz|demarcation|troops|soldiers|navies|sea|island)\b"),
    re.compile(r"\b(?:troops|soldiers|navies|border|dmz)\b[^.;]{0,20}?\b(clash(?:es|ed)?)\b"),
    re.compile(r"\b(kills|killed)\b[^.;]{0,30}?\b(?:troops|soldiers|marines|sailors|civilians|guards?|fishermen)\b"),
)
_LINE = (r"(?:dmz|mdl|demilitari[sz]ed zone|demarcation line|border|frontier|airspace|nll|northern limit line|buffer zone|"
         r"territorial waters)")
_CROSS_RX = (
    re.compile(r"\b(cross(?:es|ed|ing)?|enters?|entered|violat\w+|breach\w*|intrud\w+|infiltrat\w+|incursions?)\b[^.;]{0,40}?\b%s\b" % _LINE),
    re.compile(r"\b(shoots? down|shot down|downs|downed)\b[^.;]{0,25}?\b(?:drones?|uavs?|balloons?)\b"),
    re.compile(r"\b(warning shots)\b"),         # shots that answer a crossing, not an attack
    re.compile(r"\b(drones?|uavs?)\b[^.;]{0,25}?\b(?:over|into|enters?|entered|above|reach(?:es|ed)?|near)\b [^.;]{0,20}?"
               r"\b(?:seoul|south korea\w*|the south|incheon|presidential|capital|pyongyang)\b"),
)
# Not an act: a drill, an old event, a court case, a person who flees, a film.
_DRILL = re.compile(r"\b(?:drills?|exercises?|war games?|simulat\w+|rehears\w+|test[- ]fir\w+)\b")
_NOT_ACT = re.compile(r"\b(?:anniversar\w+|commemorat\w+|memorial|monument|museum|veterans?|remember\w*|trial|court|sentenc\w+|"
                      r"indict\w+|prosecut\w+|defect\w*|asylum|refugees?|smuggl\w+|touris\w+|film|movie|drama|korean war|hack\w*|cyber\w*|accident\w*|(?:helicopter|plane|jet) crash\w*|in ukraine|in russia|landmines?(?! attack))\b")
# "North Korea condemns attack on ship": the act is someone else's, unless a Korea is named after the verb.
_JUDGES = re.compile(r"\b(?:condemn\w*|denounc\w*|slams?|slammed|criti\w+|blasts?|warns?|warned|protests?|mourns?|fears?|"
                     r"threat\w*|prepar\w*|plans?|signs? of|vow\w*|ready|imminent)\b")
_NORTH_SIDE = re.compile(r"\b(?:north|n\. ?korea\w*|dprk|pyongyang|dmz|mdl|demarcation|inter-korean|nll|two koreas|yeonpyeong|baengnyeong)\b")
_DEATHS = re.compile(r"\b(?:kill(?:s|ed|ing)?|dead|deaths?|dies|died)\b")
_NO_DEATHS = re.compile(r"\b(?:no|without|zero|not) (?:\w+ )?(?:deaths?|dead|killed|casualties)\b|\bnone killed\b")
_ACT_LABELS = {
    'nuclear_test': ('Nuclear Test', '\u2622\ufe0f'),
    'attack': ('Attack / Exchange of Fire', '\U0001F4A5'),
    'launch': ('Missile Test / Launch', '\U0001F680'),
    'crossing': ('Border Crossing', '\u26a0\ufe0f'),
}

_KIM = re.compile(r"\bkim(?: jong[- ]un)?\b|\bnorth korean leader\b|\bn\. korean leader\b")
_WORDS = re.compile(r"\b(?:says?|said|vows?|vowed|pledges?|warns?|condemns?|calls?|declares?|urges?|threatens?|justif\w+|"
                    r"orders?|touts?|claims?|promises?|denounces?|slams?|rejects?|announces?|speech|nuclear|icbms?|arsenal)\b|:")

_STOP = frozenset("""
the and for with from that this its his her their into over after amid under more than have has are was were will would could may
not but who what how why when where says said say new latest report reports news live update updates breaking lead
north south korea korean koreans korea's dprk pyongyang seoul kim jong leader president military army
""".split())


def outlet(signal):
    """The outlet behind a report. A search feed is not an outlet: the name is in the headline's tail."""
    source = str(signal.get('source') or '').strip()
    if 'google' in source.lower() or not source:
        m = _TAIL.search(str(signal.get('full_title') or signal.get('article_title') or '').strip())
        if m:
            return m.group(1).strip().lower()
    return source.lower() or 'unknown'


def _headline(signal):
    title = ' '.join(str(signal.get('full_title') or signal.get('article_title') or '').split())
    if 'google' in str(signal.get('source') or '').lower():
        title = _TAIL.sub('', title)
    return title.lower().replace('\u2019', "'").replace('\u2018', "'")


def _whose(title, at):
    """The country that acts at this place in the headline: "fired by North Korea", else the
    country named last before it, else the first one after it."""
    by = re.match(r"[\w-]+ (?:by|from) (?:the )?", title[at:])
    if by:
        for name, rx in _NAMES:
            if rx.match(title, at + by.end()):
                return name
    before, after = [], []
    for name, rx in _NAMES:
        for m in rx.finditer(title):
            (before if m.start() < at else after).append((m.start(), name))
    if before:
        return max(before)[1]
    return min(after)[1] if after else ''


def is_launch(signal):
    """True if the headline says that this country launched or tested a missile or rocket."""
    title = _headline(signal)
    if _old_news(title) or _NOT_OURS.search(title):
        return False
    for rx in _LAUNCH_RX:
        for m in rx.finditer(title):
            if _NOT_YET.search(title[:m.start()]):
                continue
            if _whose(title, m.start(1)) == signal.get('actor'):
                return True
    return False


def _acts_here(title, patterns):
    """Which Korea acts, for each place where a pattern matches and nothing says that it is talk."""
    for rx in patterns:
        for m in rx.finditer(title):
            at = m.start(1)
            if _NOT_YET.search(title[:at]) or _NOT_YET.search(title[:m.start()]):
                continue
            clause = re.split(r"[,;:]", title[:at])[-1]
            verdicts = list(_JUDGES.finditer(clause))
            if verdicts and not any(rx2.search(clause, verdicts[-1].end()) for name, rx2 in _NAMES if name != 'other'):
                continue
            yield _whose(title, at)


def _old_news(title):
    """A look back: "this year", or a past year that "since" does not introduce ("since 2017" is news)."""
    if _OLD.search(title):
        return True
    return any(int(m.group(1)) < datetime.now(timezone.utc).year
               for m in re.finditer(r"(?<!since )\b((?:19|20)\d\d)\b(?! (?:artillery|shells?|rounds?|troops|soldiers|people|drones?|km|kilomet\w+|miles?))", title))


def act_kind(signal):
    """'nuclear_test', 'attack', 'launch' or 'crossing' if the headline reports that act, else ''."""
    title, actor = _headline(signal), signal.get('actor')
    if _old_news(title) or _NOT_OURS.search(title):
        return ''
    if not _NOT_ACT.search(title):
        if actor == 'north_korea' and not _DRILL.search(title):
            if any(who == 'north_korea' for who in _acts_here(title, _NUKE_RX)):
                return 'nuclear_test'
        if not _DRILL.search(title) and _NORTH_SIDE.search(title):
            if any(who in ACTORS for who in _acts_here(title, _ATTACK_RX)):
                return 'attack'
    if is_launch(signal):
        return 'launch'
    if not _NOT_ACT.search(title) and not _DRILL.search(title) and _NORTH_SIDE.search(title):
        if any(who in ACTORS for who in _acts_here(title, _CROSS_RX)):
            return 'crossing'
    return ''


_OWN_NAMES = {
    'north_korea': re.compile(r"north korea|n\. ?korea|dprk|pyongyang|\bkoreas\b|\bnorth\b|\bkim\b"),
    'south_korea': re.compile(r"south korea|s\. ?korea|seoul|\bkoreas\b|yeonpyeong|baengnyeong|\bthe south\b|\bsouth(?= fires| says| scrambles| evacuates)"),
}


# "North" and "South" alone can be Lebanon, Yemen or Sudan: the headline must also place itself in Korea.
_KOREA = re.compile(r"\b(?:korea\w*|dprk|pyongyang|seoul|kim jong[- ]un|yeonpyeong|baengnyeong|mdl|jcs|yonhap|hwasong)\b")


def act_keywords(actor, article):
    """A headline that reports an act counts for that Korea even without one of the tracker's
    exact phrases ("North Korea conducts nuclear test"). Returns the name that it holds, or ()."""
    try:
        if actor not in ACTORS:
            return ()
        src = article.get('source')
        signal = {'actor': actor, 'full_title': article.get('title') or '',
                  'source': src.get('name', '') if isinstance(src, dict) else src}
        name = _OWN_NAMES[actor].search(_headline(signal))
        placed = _KOREA.search((article.get('title') or '').lower())
        return (name.group(0),) if name and placed and act_kind(signal) else ()
    except Exception:
        return ()


def _content_words(title):
    out = set()
    for w in re.findall(r"[a-z0-9]+(?:'[a-z]+)?", title):
        w = w.split("'")[0]
        if len(w) < 3 or w in _STOP:
            continue
        for end in ('ing', 'ed', 'es', 's'):
            if w.endswith(end) and len(w) - len(end) >= 4:
                w = w[:-len(end)]
                break
        out.add(w)
    return out


def _groups(items):
    """Sort one country's non-launch reports into stories: linked headlines are one story."""
    facts = []
    for s in items:
        title = _headline(s)
        facts.append((_content_words(title), bool(_KIM.search(title) and _WORDS.search(title))))
    parent = list(range(len(items)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(items)):
        for j in range(i):
            if (facts[i][1] and facts[j][1]) or len(facts[i][0] & facts[j][0]) >= 2:
                parent[root(i)] = root(j)
    out = {}
    for i, s in enumerate(items):
        out.setdefault(root(i), []).append(s)
    return list(out.values())


def _split_by_time(group, hours, parse_date):
    """One story lasts this many hours from its first report. Undated reports join the first part."""
    dated, undated = [], []
    for s in group:
        when = parse_date(s.get('published'))
        (dated if when else undated).append((when, s))
    parts, start = [], None
    for when, s in sorted(dated, key=lambda e: e[0]):
        if start is None or when - start > timedelta(hours=hours):
            parts.append([])
            start = when
        parts[-1].append(s)
    if undated:
        if not parts:
            parts.append([])
        parts[0].extend(s for _, s in undated)
    return parts


def _merge(part, kind):
    best = max(part, key=lambda s: float(s.get('weight') or 0))
    outlets = []
    for s in part:
        o = outlet(s)
        if o not in outlets:
            outlets.append(o)
    bonus = min(1.0 + BONUS_PER_DOUBLING * math.log2(max(1, len(outlets))), BONUS_CAP)
    one = dict(best)
    one['weight'] = round(float(best.get('weight') or 0) * bonus, 2)
    one['story_kind'] = kind
    one['report_count'] = len(part)
    one['corroboration_count'] = len(outlets)
    one['corroborating_sources'] = outlets[:12]
    # The banner rule needs every outlet and date, not only the one that is shown.
    one['story_reports'] = [{'title': s.get('full_title') or s.get('article_title', ''), 'url': s.get('article_url', ''),
                             'source': s.get('source', ''), 'published': s.get('published', '')} for s in part[:12]]
    return one


def _as_act(s, kind):
    base = float(s.get('base_weight') or 1.0) or 1.0
    s = dict(s)
    s['weight'] = round(max(float(s.get('weight') or 0), float(s.get('weight') or 0) / base * ACT_WEIGHT), 2)
    s['base_weight'] = max(base, ACT_WEIGHT)
    s['asset_label'], s['asset_icon'] = _ACT_LABELS[kind]
    if kind == 'launch':
        s['asset'] = 'missile_test'
    return s


def _level_of(kind, part, actor, elevated_at, high_at):
    """The score that a confirmed act sets by itself, 0 if two outlets do not report it."""
    if len({outlet(s) for s in part}) < 2 or (kind == 'launch' and actor != 'north_korea'):
        return 0.0
    if kind == 'nuclear_test':
        return float(high_at)
    if kind != 'launch':
        deadly = [s for s in part if _DEATHS.search(_headline(s)) and not _NO_DEATHS.search(_headline(s))]
        if len({outlet(s) for s in deadly}) >= 2:
            return float(high_at)
    return float(elevated_at)


def _as_talk(s):
    """"Ballistic missile" in a report of a speech or a plan is not a launch."""
    if s.get('asset') != 'missile_test':
        return s
    base = float(s.get('base_weight') or 1.0) or 1.0
    s = dict(s)
    s['weight'] = round(float(s.get('weight') or 0) / base, 2)
    s.update({'base_weight': 1.0, 'asset': 'unspecified', 'asset_label': 'Military Activity', 'asset_icon': '\u26a0\ufe0f'})
    return s


def count_once(signals, parse_date, elevated_at=10.0, high_at=25.0):
    """(signals with each Korea story counted once, stats). Other countries are not touched."""
    try:
        out = [s for s in signals if s.get('actor') not in ACTORS]
        stats = {}
        for actor in ACTORS:
            mine = [s for s in signals if s.get('actor') == actor]
            if not mine:
                continue
            acts, talk = {}, []
            for s in mine:
                kind = act_kind(s)
                if kind:
                    acts.setdefault(kind, []).append(_as_act(s, kind))
                else:
                    talk.append(_as_talk(s))
            merged = []
            for kind, reports in acts.items():
                parts = _split_by_time(reports, ACT_HOURS, parse_date)
                stories = [_merge(p, kind) for p in parts]
                levels = [_level_of(kind, p, actor, elevated_at, high_at) for p in parts]
                top = levels.index(max(levels))          # one act of each kind sets a level; the others add to it
                stories[top]['weight'] = max(stories[top]['weight'], levels[top])
                merged.extend(stories)
            for g in _groups(talk):
                merged.extend(_merge(p, 'story') for p in _split_by_time(g, STORY_HOURS, parse_date))
            for m in merged:
                m.pop('full_title', None)
            out.extend(merged)
            stats[actor] = {'reports': len(mine), 'stories': len(merged),
                            'launches': sum(1 for m in merged if m['story_kind'] == 'launch'),
                            'acts': sorted(m['story_kind'] for m in merged if m['story_kind'] != 'story'),
                            'score_before': round(sum(float(s.get('weight') or 0) for s in mine), 2),
                            'score_after': round(sum(m['weight'] for m in merged), 2)}
        return out, stats
    except Exception as e:
        print("[Story once] left the signals as they were: %s" % str(e)[:120])
        return signals, {'error': str(e)[:120]}
