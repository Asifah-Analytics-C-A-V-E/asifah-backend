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
  * A MISSILE LAUNCH IS NEVER MERGED WITH TALK. Its reports are one story per
    24 hours, so launches on two days are two stories.
  * A launch by North Korea that two outlets report puts its card at Elevated
    by itself. Words alone do not.
  * The word "missile" in a story about plans or speeches is not a launch.

HOW TWO REPORTS ARE MATCHED (headline only)
  They share two or more content words, or both carry Kim's words.

It calls no news source, and it never raises: on an error the signals come back
as they were.
"""

import math
import re
from datetime import timedelta

__version__ = '1.0.0'

ACTORS = ('north_korea', 'south_korea')
STORY_HOURS = 72
LAUNCH_HOURS = 24
LAUNCH_ASSET_WEIGHT = 4.0        # the tracker's own weight for a missile test or launch
BONUS_PER_DOUBLING = 0.18        # the tracker's own corroboration bonus
BONUS_CAP = 1.6

_TAIL = re.compile(r"\s[-\u2013\u2014|]\s([^-\u2013\u2014|]{2,60})$")

_NORTH = r"north korea[n']?s?|n\. ?korea[n']?s?|dprk|pyongyang|kim jong[- ]un|\bkim\b"
_NAMES = [
    ('north_korea', re.compile(r"\b(?:%s)" % _NORTH)),
    ('south_korea', re.compile(r"\b(?:south korea|s\. ?korea|seoul)")),
    ('other', re.compile(r"\b(?:u\.s\.|us\b|united states|america|washington|japan|tokyo|russia|moscow|ukrain|kyiv|"
                         r"china|chinese|beijing|iran|israel|houthi|india|pakistan|taiwan)")),
]
_WEAPON = r"(?:missiles?|rockets?|projectiles?|icbms?|slbms?|srbms?|irbms?|satellites?)"
_FIRED = r"(?:fires?|fired|firing|launch(?:es|ed|ing)|test[- ]?fir(?:es?|ed|ing)|test[- ]?launch(?:es|ed)?|" \
         r"shoots?|shot|lobs?|lobbed|tests|tested)"
_LAUNCH_RX = (
    re.compile(r"\b(%s)\b[^.;]{0,60}?\b%s\b" % (_FIRED, _WEAPON)),
    re.compile(r"\b%s\b[^.;,]{0,20}?\b(launch(?:es|ed)?|tests?|tested|fired|firings?|barrage|salvo|flew|lands?|landed|falls?|fell)\b"
               % _WEAPON),
)
# Talk of a launch that has not happened, or an old one.
_NOT_YET = re.compile(r"\b(?:to|will|would|could|may|might|can|vows?|vowed|plans?|planned|planning|prepar\w+|ready|readies|"
                      r"signs of|imminent|possible future|expected|threatens?|if|ban on|halt|stop|without)\s+"
                      r"(?:[\w'-]+\s+){0,3}$")
_OLD = re.compile(r"\b(?:this year|last (?:week|month|year)|earlier this|in numbers|since january|look back|years? of|history of)\b")
_NOT_OURS = re.compile(r"\b(?:kyiv|ukrain\w*|kursk|russia\w* (?:fire|launch|use|strike|attack)\w*)\b")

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
    if _OLD.search(title) or _NOT_OURS.search(title):
        return False
    for rx in _LAUNCH_RX:
        for m in rx.finditer(title):
            if _NOT_YET.search(title[:m.start()]):
                continue
            if _whose(title, m.start(1)) == signal.get('actor'):
                return True
    return False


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


def _as_launch(s):
    base = float(s.get('base_weight') or 1.0) or 1.0
    s = dict(s)
    s['weight'] = round(max(float(s.get('weight') or 0), float(s.get('weight') or 0) / base * LAUNCH_ASSET_WEIGHT), 2)
    s['base_weight'] = max(base, LAUNCH_ASSET_WEIGHT)
    s.update({'asset': 'missile_test', 'asset_label': 'Missile Test / Launch', 'asset_icon': '\U0001F680'})
    return s


def _as_talk(s):
    """"Ballistic missile" in a report of a speech or a plan is not a launch."""
    if s.get('asset') != 'missile_test':
        return s
    base = float(s.get('base_weight') or 1.0) or 1.0
    s = dict(s)
    s['weight'] = round(float(s.get('weight') or 0) / base, 2)
    s.update({'base_weight': 1.0, 'asset': 'unspecified', 'asset_label': 'Military Activity', 'asset_icon': '\u26a0\ufe0f'})
    return s


def count_once(signals, parse_date, elevated_at=10.0):
    """(signals with each Korea story counted once, stats). Other countries are not touched."""
    try:
        out = [s for s in signals if s.get('actor') not in ACTORS]
        stats = {}
        for actor in ACTORS:
            mine = [s for s in signals if s.get('actor') == actor]
            if not mine:
                continue
            launches = [_as_launch(s) for s in mine if is_launch(s)]
            talk = [_as_talk(s) for s in mine if not is_launch(s)]
            merged = [_merge(p, 'launch') for p in _split_by_time(launches, LAUNCH_HOURS, parse_date)]
            if actor == 'north_korea':
                sure = [m for m in merged if m['corroboration_count'] >= 2]
                if sure:
                    sure[0]['weight'] = max(sure[0]['weight'], float(elevated_at))
            for g in _groups(talk):
                merged.extend(_merge(p, 'story') for p in _split_by_time(g, STORY_HOURS, parse_date))
            for m in merged:
                m.pop('full_title', None)
            out.extend(merged)
            stats[actor] = {'reports': len(mine), 'stories': len(merged),
                            'launches': sum(1 for m in merged if m['story_kind'] == 'launch'),
                            'score_before': round(sum(float(s.get('weight') or 0) for s in mine), 2),
                            'score_after': round(sum(m['weight'] for m in merged), 2)}
        return out, stats
    except Exception as e:
        print("[Story once] left the signals as they were: %s" % str(e)[:120])
        return signals, {'error': str(e)[:120]}
