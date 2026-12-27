"""
hormuz_signal.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 27 December 2026.

ONE ANSWER TO ONE QUESTION: is the Strait of Hormuz under pressure right now?

Before this, each reader worked it out alone from Iran's score, with two
different bars. On Dec 27 2026 the strait carried a small share of its normal
traffic and tankers were burning, and China, Japan, Taiwan, India and Vietnam
all read "no pressure", because Iran's score stood at 56 and their bar was 60.

THE SIGNAL IS ON WHEN EITHER IS TRUE
  ships     fewer than half the normal number of ships crossed in the latest
            week counted (IMF PortWatch, already read by chokepoint_transits.py)
  attacks   two outlets this week report an attack on ships in the strait
            (from the articles the Iran scan has already fetched)

The Iran scan writes the answer into its own fingerprint, as
iran_hormuz_pressure and hormuz{...}. Every reader takes it from there.

IT NEVER MOVES A LEVEL. Hormuz is context for the countries that buy oil
through it. Their own news sets their level (the Dec 24 2026 rule).
No ship count and no reports on file means "unread", never "calm".

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re
from datetime import date, datetime, timedelta, timezone

import leader_voices as _lv

__version__ = '1.0.0'

SHARE = 50              # percent of normal traffic
COUNT_MAX_AGE = 21      # days; PortWatch runs about a week behind
_PLACE = re.compile(r'\bhormuz\b|\bstrait\b(?=.*\biran)', re.I)
_SHIP = r'(?:tankers?|ships?|vessels?|carriers?|freighters?|bulkers?|crew)'
_HIT = r'(?:attack(?:s|ed)?|hits?|struck|strikes?|seiz(?:es|ed)|fires? (?:on|at)|fired (?:on|at)|explod(?:es|ed|e)|explosions?|burn(?:s|ing)?|ablaze|mines?|drones?|missiles?|damaged|sunk|sinks|boarded)'
_ATTACK = re.compile(r'\b%s\b.*\b%s\b|\b%s\b.*\b%s\b' % (_SHIP, _HIT, _HIT, _SHIP), re.I)
_NOT_AN_ATTACK = re.compile(r'\b(?:could|may|might|would|if|plans?|fears?|threat(?:s|ens?)?|warns?|warned|den(?:y|ies|ied)|foiled|prevent\w*|drill|exercise|insurance|premiums?|clear(?:s|ed|ing)? mines?|mine[- ]?(?:clear\w*|hunt\w*|sweep\w*))\b', re.I)


def attacks(articles, now=None):
    """[{headline, outlet, url, date}], one per outlet, newest first."""
    now = now or datetime.now(timezone.utc)
    seen, out = set(), []
    for a in articles or []:
        try:
            at = _lv.when(a)
            if at is None or not timedelta(hours=-3) <= now - at <= timedelta(days=7):
                continue
            title, outlet = _lv.headline(a)
            if not _PLACE.search(title) or not _ATTACK.search(title) or _NOT_AN_ATTACK.search(title) or _lv._SKIP.search(title):
                continue
            key = outlet.lower()
            if key in seen or key == 'source not named':
                continue
            seen.add(key)
            out.append({'headline': title[:180], 'outlet': outlet[:50], 'url': str(a.get('url') or a.get('link') or ''), 'date': at.isoformat()})
        except Exception:
            continue
    out.sort(key=lambda r: r['date'], reverse=True)
    return out


def _ships():
    """PortWatch's figure from the shared store. No fetch of its own."""
    import chokepoint_transits
    return ((chokepoint_transits.get_transits(allow_fetch=False) or {}).get('chokepoints') or {}).get('hormuz') or {}


def _n(x):
    return str(int(round(x))) if x >= 1.5 else ('1' if x >= 0.5 else 'fewer than 1')


def read(articles, ships=None, now=None):
    now = now or datetime.now(timezone.utc)
    try:
        s = _ships() if ships is None else ships
    except Exception as e:
        print('[Hormuz signal] ship count not read: %s' % str(e)[:80])
        s = {}
    fresh = False
    try:
        fresh = bool(s) and (now.date() - date.fromisoformat(s['latest_date'])).days <= COUNT_MAX_AGE
    except Exception:
        pass
    few = fresh and s.get('ratio_pct') is not None and s['ratio_pct'] < SHARE
    hits = attacks(articles, now)
    hit = len(hits) >= 2
    parts = []
    if fresh:
        day = date.fromisoformat(s['latest_date'])
        parts.append('About %s ships a day crossed the Strait of Hormuz in the week to %s %d. The 2025 average was about %s a day. Ships that hide their position are not counted.'
                     % (_n(s['avg_7d']), day.strftime('%b'), day.day, _n(s['baseline_avg'])))
    if hit:
        parts.append('%d outlets reported attacks on ships there this week.' % len(hits))
    return {'active': bool(few or hit), 'state': 'read' if (fresh or articles) else 'unread',
            'why': [w for w, on in (('ships', few), ('attacks', hit)) if on],
            'ships_a_day': s.get('avg_7d') if fresh else None, 'normal_a_day': s.get('baseline_avg') if fresh else None,
            'share_pct': s.get('ratio_pct') if fresh else None, 'counted_to': s.get('latest_date') if fresh else None,
            'attacks': hits[:4], 'attack_outlets': len(hits), 'text': ' '.join(parts), 'version': __version__, 'read_at': now.isoformat()}
