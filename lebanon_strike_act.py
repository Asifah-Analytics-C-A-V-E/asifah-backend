"""
lebanon_strike_act.py -- Asifah Analytics -- Middle East backend
v1.0.1 -- 28 December 2026

THE STRIKE BEHIND LEBANON'S L4, SAVED AS AN EVENT.

On Dec 26 2026 an Israeli strike near Beirut killed Hizballah's military chief. Hizballah confirmed
it, and dozens of outlets reported it. Lebanon's result had the level and the headlines, but no
event. So the regional summary gave a subject ("rocket fire and air strikes"), and the newest
headline with the word "strike" as the source: Hizballah's denial about a factory fire.

This file gives the event a sentence of its own:
  1. an Israeli strike that killed a senior Hizballah figure. Two or more newsrooms tell it as done
     (act_watch.py). It counts for 7 days after the newest report.
  2. else the strikes, or the Hizballah attack, that the tracker's own evidence holds for this week.
The source is the report of that event. A denial is never the source (strike_denials.py).

IT SETS NO LEVEL. The event is saved only when Lebanon already is at L4. Result: `level_act`, which
the page's level line and the regional summary read (act_watch.on_reason).

HOW A HEADLINE IS READ
  * Israel, Hizballah, a killing and a rank must be there, and the killing must be of that person.
  * Hizballah's word counts for its own loss. Israel's word alone ("Israel says it killed") does not.
  * "Hezbollah chief" and "Hezbollah leader" alone name no rank: headlines use them for anyone high up.
  * No names. In the first hours, outlets gave two different names for the man killed on Dec 26.
  * A strike in Syria, Iraq or another country is not an event in Lebanon.
  * English headlines only. The level's own rules still read Arabic, Hebrew and French.
"""

import re

import act_watch as W

__version__ = '1.0.1'
LEVEL = 4

_HEZ = r"(?:hezbollah|hizballah|hizbullah|hezballah|hizbollah)"
_ISR = re.compile(r"\b(?:israel(?:i|is)?|idf)\b", re.I)
_KILL = (r"(?:kill(?:s|ed|ing)?|assassinat(?:e|es|ed|ing|ion)|eliminat(?:e|es|ed|ing|ion)|slain|slay(?:s|ing)|"
         r"tak(?:es|ing|en) out|took out|dead|death|dies|died|martyr(?:ed|dom)|mourns?|mourning|bur(?:y|ies|ied)|funeral)")
_OTHER = (r"(?:israeli?s?|idf|iran\w*|irgc|quds|hamas|jihad|houthis?|syrian?|iraqi?|kataib|lebanese|lebanon|army|un|u\.n\.|us|u\.s\.|american|french|german|russian|"
          r"says?|said|vows?|vowed|warns?|warned|condemns?|slams?|threatens?|calls?|urges?|claims?|denies|denied|rejects?|meets?|accuses?|tells?|speaks?|speech|civilians?|soldiers?|troops|rockets?|drones?|missiles?)")
# The highest rank first. "Chief" or "leader" alone is no rank, and "a top commander" is a senior member.
RANKS = (
    ('leader', r"secretary[- ]general|(?:leader )?(?:sheikh )?na[iy]m (?:qass?em|kass?em)"),
    ('chief', r"chief of (?:general )?staff|military (?:chief|leader|head)(?! (?:in|of) (?:the |its )?(?:south|north|bekaa|beqaa|unit|region|sector|area))|commander[- ]in[- ]chief|"
              r"head of (?:its |the |hezbollah's )?(?:military(?: wing)?|armed wing)"),
    ('senior', r"(?:senior|high-ranking|top) (?:(?!" + _OTHER + r"\b)[\w-]+ ){0,2}(?:commander|leader|member|official|figure|operative|officer)s?|deputy (?:leader|chief)(?: of staff)?"),
)
SAYS = {'leader': 'killed Hizballah\u2019s leader', 'chief': 'killed Hizballah\u2019s military chief',
        'senior': 'killed a senior member of Hizballah'}
# Between Hizballah's name and the rank, or between the killing and the person: no one else.
_GAP = r"(?:(?!" + _OTHER + r"\b)[\w'-]+[ ,]+)"
_RX = {}
for _id, _r in RANKS:
    _WHO = r"(?:" + _GAP + r"{0,3}?(?:" + _HEZ + r"(?:'s?)? " + _GAP + r"{0,3}?)?['\"]?(?:" + _r + r")\b)"
    _RX[_id] = [
        # kills Hezbollah's chief of staff / death of its chief of staff
        re.compile(r"\b" + _KILL + r"(?: of)? ['\"]?" + _WHO, re.I),
        # chief of staff killed / its military chief was killed
        re.compile(r"(?:^|\b)" + _WHO + r"['\"]?(?:,? (?!(?:who|that|after|whose|as|while|" + _OTHER + r")\b)[\w'-]+){0,4}? (?:was |is |were |has been |confirmed )?(?:killed|slain|assassinated|eliminated|dead|dies|died|martyred)\b", re.I),
    ]
_ELSEWHERE = re.compile(r"\b(?:syrian?|damascus|iraqi?|baghdad|gaza|west bank|yemeni?|golan|(?:in|on|near|inside) (?:iran|tehran))\b", re.I)
_LEB_PLACE = re.compile(r"\b(?:leban\w+|beirut|dahi\w+|dahye|bekaa|beqaa|nabati\w+|tyre|sidon|baalbek|litani)\b", re.I)
_PAST = re.compile(r"\b(?:predecessor|successor|replac\w+|new (?:military |hezbollah )?(?:chief|leader|commander)|last (?:month|week|year)|months? ago|weeks? ago|(?:first|second|third|\d+\w*) (?:week|month)s? (?:after|since))\b", re.I)
# "Hamas official killed in Israeli strike in Beirut, Hezbollah condemns": then Hizballah's name must stand with the rank.
_GROUPS = re.compile(r"\b(?:hamas|islamic jihad|irgc|quds force|revolutionary guards?|kataib|houthis?|amal|jamaa islamiya)\b", re.I)
_TRUST = _HEZ + r"|group"
_WHERE = re.compile(r"\b(near|north of|south of|east of|west of|outside|in) (?:the )?(southern beirut|south beirut|southern lebanon|south lebanon|eastern lebanon|northern lebanon|beirut(?:'s southern suburbs?| suburbs?)?|"
                    r"(?:southern )?suburbs? of beirut|bekaa|beqaa|nabatieh|tyre|sidon|baalbek)\b", re.I)
_PLACES = {'south beirut': 'southern Beirut', 'southern beirut': 'southern Beirut', 'southern lebanon': 'south Lebanon', 'south lebanon': 'south Lebanon', 'eastern lebanon': 'eastern Lebanon',
           'northern lebanon': 'northern Lebanon', 'bekaa': 'the Bekaa', 'beqaa': 'the Bekaa', 'nabatieh': 'Nabatieh', 'tyre': 'Tyre', 'sidon': 'Sidon', 'baalbek': 'Baalbek', 'beirut': 'Beirut'}


def rank_killed(title):
    """'leader', 'chief' or 'senior' when the headline tells of an Israeli strike in Lebanon that killed that person, else ''."""
    t = re.sub(r"^[^:]{0,40}\blive(?: updates?| blog)?\s*:\s*", '', W.flat(title), flags=re.I)     # "Iran live updates: ..." is no speaker
    if not (_ISR.search(t) and re.search(r"\b" + _HEZ + r"\b", t, re.I)) or _PAST.search(t):
        return ''
    if _ELSEWHERE.search(t) and not _LEB_PLACE.search(t):
        return ''
    try:
        import look_back
        if look_back.is_look_back({'title': t}):
            return ''
    except Exception:
        pass
    for rank, _ in RANKS:
        m = W.done(t, _RX[rank], trust=_TRUST, dateline=r'(?:south(?:ern)? )?lebanon|beirut')
        if m and (re.search(_HEZ, m.group(0), re.I) or not _GROUPS.search(t)):
            return rank
    return ''


def place_of(title):
    """'near Beirut' from the headline itself, or ''."""
    m = _WHERE.search(W.flat(title))
    if not m:
        return ''
    how, where = m.group(1).lower(), m.group(2).lower()
    name = _PLACES.get(where) or 'the southern suburbs of Beirut'
    return '%s %s' % (how, name)


def killing(articles, redis_get, redis_set, now=None):
    """The strike that killed a senior Hizballah figure, with its report, or None. The highest rank that two newsrooms report.
    The head of Hizballah is not told here: lebanon_officials_rule.py has the level (L5) and the sentence for him,
    and says what is missing when the reports are not enough yet. One event, one sentence."""
    got = W.watch('lebanon', [{'id': r, 'says': (lambda h, r=r: 'yes' if rank_killed(h) == r else '')} for r, _ in RANKS],
                  articles, redis_get, redis_set, now=now)
    return next((e for e in got if e['on'] and e['id'] != 'leader'), None)


def killing_line(event):
    """'An Israeli strike near Beirut killed Hizballah's military chief.'"""
    where = place_of((event.get('item') or {}).get('title'))
    return 'An Israeli strike %s%s.' % (where + ' ' if where else '', SAYS[event['id']])


def newsroom(items):
    """The report to name for the week's strikes: the newest from a newsroom that a reader can open and read, never a denial."""
    import strike_denials, strike_place
    good = [i for i in items if i.get('title') and not re.search(r'telegram|t\.me|bsky|bluesky|reddit|twitter', '%s %s' % (i.get('outlet'), i.get('url')), re.I)
            and not re.search(r'[\u0590-\u06ff]', i['title']) and not strike_denials.denies_strike(i['title'])
            and not strike_place.elsewhere_only(i['title'])]
    return good[0] if good else None


def save(result, level, event, week_line='', week_item=None, first_line='', first_item=None):
    """result['level_act'], only at L4. Returns the event's own sentence for the page's level line, or ''.
    week_line, week_item: the strikes or the attack of the week, from the tracker's evidence.
    first_line, first_item: another event that by itself is L4 (an attack on an official). It is told first."""
    if level != LEVEL:
        return ''
    own = killing_line(event) if event else ''
    if not own and not (week_line and week_item) and not first_line:
        return ''
    item = first_item if first_line and first_item else event['item'] if own else week_item or {}
    result['level_act'] = {'by': 'act_watch', 'at': LEVEL, 'say': ' '.join(x for x in (first_line, own, week_line) if x),
                           'item': {'title': item.get('title') or '', 'url': item.get('url') or '', 'outlet': item.get('outlet_name') or item.get('outlet') or item.get('source') or ''},
                           'killed': event['id'] if own else '', 'last': event.get('last') if own else '', 'outlets': event.get('outlets') if own else []}
    return own
