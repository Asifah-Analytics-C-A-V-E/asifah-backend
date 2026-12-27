"""
Asifah Analytics -- WHAT THE GPI MAP KNOWS ABOUT EACH COUNTRY
v1.0.0 -- 27 December 2026  |  ME backend (called once per GPI build)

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

WHAT IT DOES NOT DO
It feeds the map and nothing else. No level, score, ranking, narrative or voice
reads it. It makes no request and stores nothing of its own.
"""

__version__ = '1.0.0'

REGIONS = ('africa', 'asia', 'europe', 'me', 'wha')
NOT_COUNTRIES = {'global', 'regional', 'region', 'africa', 'asia', 'asia_pacific', 'europe', 'me',
                 'middle_east', 'wha', 'western_hemisphere', 'cross_regional'}
SAME = {'saudi': 'saudi_arabia', 'north_korea': 'dprk', 'united_states': 'us', 'usa': 'us',
        'united_kingdom': 'uk', 'turkiye': 'turkey'}
WHY_MAX = 240


def _level(value):
    """A whole level from 0 to 6, or None. A word such as 'surge' is not a level."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value) if 0 <= value <= 6 and value == int(value) else None


def _key(theatre):
    k = '_'.join(str(theatre or '').strip().lower().replace('-', ' ').split())
    return SAME.get(k, k)


def map_countries(blufs, axis_of, signals_of, is_offramp):
    """{country: {'region', 'level', 'why', 'axes'}} for the map."""
    out = {}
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
            why = str(why.get('reason') or '') if isinstance(why, dict) else ''
            if len(why) > WHY_MAX:
                why = why[:WHY_MAX].rsplit(' ', 1)[0] + '\u2026'
            out[k] = {'region': region, 'level': level, 'why': why, 'axes': {}}
        for sig in signals_of(bluf):
            row = out.get(_key(sig.get('theatre'))) if isinstance(sig, dict) else None
            level = _level(sig.get('level')) if row else None
            # An off-ramp is good news. It never adds pressure to the map.
            if level is None or row['region'] != region or is_offramp(sig):
                continue
            axis = axis_of(sig)
            row['axes'][axis] = max(level, row['axes'].get(axis, 0))
    return out
