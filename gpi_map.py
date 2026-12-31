"""
Asifah Analytics -- WHAT THE GPI MAP KNOWS ABOUT EACH COUNTRY
v1.2.2 -- 31 December 2026  |  ME backend (called once per GPI build)

WHY THIS EXISTS
The GPI map coloured a country only when one of its signals was in the GPI's
short list. That list holds each region's three strongest signals and a few
more, so it is right for a headline and wrong for a map. On Dec 27 2026 the map
said "No direct GPI reading" for Ukraine, Saudi Arabia, Qatar, Mozambique and
Haiti at L4 and for Colombia, Japan, Taiwan and Moldova at L3.

WHAT IT ADDS
One small line per country, read from the regional summaries that the build has
already fetched:
  region   the region that tracks the country
  level    the country's own level, as its card shows it
  why      the sentence that explains the level, where the region sends one
  axes     the strongest signal per pressure type, from ALL of the region's
           signals and not only from the short list

v1.1.0: NO TYPE IS NOT ZERO PRESSURE
Some trackers send a word ('elevated') or nothing where a signal's level belongs.
Such a signal set no type, so on Dec 27 2026 Ukraine, Poland and Qatar at L4,
Moldova at L3 and Greece, the Philippines and North Korea at L2 had no type, and
the Overlap view counted zero for them. A country at L2 or higher with no type at
L2 or higher now gets one, at the country's own level: the type that its reason
names, or else the type of its first signal that came with no number (a signal
that states no type counts as kinetic, as everywhere in the GPI). With neither, it
stays empty.

v1.2.0: A REGION CAN STATE THE TYPE
India's tracker sends no signals, and "India and Pakistan were at odds this week"
names no type, so India at L2 counted zero. A region's reason may now carry
'pressure_type'. It comes after a type that the sentence names, and before the
signals with no number.

v1.2.1: A WAR THAT GOES ON IS KINETIC
On Dec 31 2026 Mali at L3 had no type. Its reason said "The war between the army and
armed groups, which began in 2012, goes on", and no signal came with it.

v1.2.2: SO IS WHAT THE ARMY DID THIS WEEK
At 18:16Z the same day Mali's reason had changed to "The army struck militant bases in
Mali this week", and the type was empty again. The test now reads every sentence that the
Africa page can write for an act of war.

WHAT IT DOES NOT DO
It feeds the map and nothing else. No level, score, ranking, narrative or voice
reads it. It makes no request and stores nothing of its own.
"""

import re

__version__ = '1.2.2'

TYPES = ('kinetic', 'economic', 'diplomatic', 'humanitarian', 'governance')

REGIONS = ('africa', 'asia', 'europe', 'me', 'wha')
NOT_COUNTRIES = {'global', 'regional', 'region', 'africa', 'asia', 'asia_pacific', 'europe', 'me',
                 'middle_east', 'wha', 'western_hemisphere', 'cross_regional'}
SAME = {'saudi': 'saudi_arabia', 'north_korea': 'dprk', 'united_states': 'us', 'usa': 'us',
        'united_kingdom': 'uk', 'turkiye': 'turkey'}
WHY_MAX = 240

# What the reason sentence must say for it to name a type. The first match wins, so
# an attack on a gas ship is an attack. 'War' alone names no type: "Sudan's war and
# the Nile" is Egypt's diplomacy. A country's own war that goes on does.
_NAMES = (
    ('kinetic', re.compile(r'\b(attack\w*|air ?strikes?|drone strikes?|foreign strike|strikes? (?:on|killed|hit)|'
                           r'drones?|missiles?|rockets?|shelling|bomb\w*|kill(?:s|ed|ing)|fighting|ground war|'
                           r'patrols?|abducted|clash\w*)\b|'
                           # The war is the subject: not talks to end one, a price war or a fight against inflation.
                           r'(?:^|[.;] )(?:the|\w+[\'\u2019]s) wars? (?:between|in) [^.]*\bgo(?:es)? on\b|'
                           r'\btheir fight with (?:hizballah|hamas|the houthis|al-shabaab)\b[^.]*\bgoes on\b|'
                           # v1.2.2: the plain sentences that the regions write for one act of war.
                           r'\bstruck (?:back|(?:\w+ )?(?:bases?|positions?|camps?|targets?))\b|\blaunched strikes\b|\bexchanged fire\b|'
                           r'\bfought (?:in (?!(?:the )?(?:parliament|courts?|elections?|streets)\b)|militants)|'
                           r'\b(?:the army says it|reports say [^.]{1,60}) took (?!(?:office|power|part|steps?|measures?)\b)|'
                           r'\b(?:reports say|town or base) [^.]*\bchanged hands\b|\bpushed toward\b|\bunder blockade\b|\bblockade or siege\b|\bfound dead\b|'
                           r'\broadblocks cut\b|\bkidnappings\b|\bfreed [^.]*\bhostages\b|\btroop movements\b|'
                           r'\bgang or cartel violence\b|\bthreat from armed groups\b|\bshot down\b', re.I)),
    ('humanitarian', re.compile(r'\b(famine|hunger|displace\w*|refugees|cholera|from their homes)\b', re.I)),
    ('economic', re.compile(r'\b(gas|oil|exports?|tariffs?|sanctions|trade|currency|debt)\b', re.I)),
    ('governance', re.compile(r'\b(coup|elections?|parliament|court|protest(?:s|ers))\b', re.I)),
)
_QUOTED = re.compile(r'\u201c[^\u201d]*\u201d')
# "Iran threatened X twice this week. These statements do not change the level."
_NO_EFFECT = re.compile(r'[^.]*\.\s*(?:This does|These statements do) not change the level\.?')
_GOOD_NEWS = re.compile(r'\bGREEN:|resilience|hardening')


def _level(value):
    """A whole level from 0 to 6, or None. A word such as 'surge' is not a level."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value) if 0 <= value <= 6 and value == int(value) else None


def _key(theatre):
    k = '_'.join(str(theatre or '').strip().lower().replace('-', ' ').split())
    return SAME.get(k, k)


def _type_named(reason):
    """The pressure type that a reason sentence plainly names, or ''."""
    text = _QUOTED.sub(' ', _NO_EFFECT.sub(' ', str(reason or '')))
    return next((axis for axis, words in _NAMES if words.search(text)), '')


def map_countries(blufs, axis_of, signals_of, is_offramp):
    """{country: {'region', 'level', 'why', 'axes'}} for the map."""
    out, unread = {}, {}      # unread: the type its reason names or states, then those of its signals with no number
    for region in REGIONS:
        bluf = (blufs or {}).get(region)
        if not isinstance(bluf, dict):
            continue
        for theatre, line in (bluf.get('theatre_summary') or {}).items():
            k = _key(theatre)
            if not isinstance(line, dict) or not k or k in NOT_COUNTRIES:
                continue
            # The regional maps read 'level' first, then 'threat_level'. Same here.
            level = _level(line.get('level') if line.get('level') is not None else line.get('threat_level'))
            if level is None or level <= out.get(k, {}).get('level', -1):
                continue
            why = line.get('level_reason')
            stated = why.get('pressure_type') if isinstance(why, dict) else None
            why = str(why.get('reason') or '') if isinstance(why, dict) else ''
            named = _type_named(why) or (stated if stated in TYPES else '')
            if len(why) > WHY_MAX:
                why = why[:WHY_MAX].rsplit(' ', 1)[0] + '\u2026'
            out[k] = {'region': region, 'level': level, 'why': why, 'axes': {}}
            unread[k] = [named] if named else []
        for sig in signals_of(bluf):
            row = out.get(_key(sig.get('theatre'))) if isinstance(sig, dict) else None
            # An off-ramp is good news. It never adds pressure to the map.
            if not row or row['region'] != region or is_offramp(sig):
                continue
            level, axis = _level(sig.get('level')), axis_of(sig)
            if level is None:
                if not _GOOD_NEWS.search('%s %s' % (sig.get('category') or '', sig.get('short_text') or '')):
                    unread[_key(sig.get('theatre'))].append(axis)
                continue
            row['axes'][axis] = max(level, row['axes'].get(axis, 0))
    for k, row in out.items():
        if row['level'] >= 2 and unread[k] and max(row['axes'].values(), default=0) < 2:
            row['axes'][unread[k][0]] = row['level']
    return out
