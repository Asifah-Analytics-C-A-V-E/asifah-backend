"""
redated.py -- Asifah Analytics -- SHARED MODULE (the same file on every backend)
v1.0.0 -- 26 December 2026

AN OLD STORY WITH A NEW DATE IS NOT THIS WEEK'S NEWS.

Google News sometimes puts this week's date on a story that is years old. The
date rule (recency_gate.filter_recent) cannot see this, because the date is the
only thing it reads.

On Dec 26 2026 the Syria page showed a "Turkish military major offensive" and
the Global Pressure Index showed Syria as a new active front. The stories under
it were Yeni Safak English pages from 2016 to 2018 ("Afrin operation sees
another area cleared of PYD/PKK", "24 Daesh terrorists killed in Syria
operation"), all dated Dec 24 or 25 2026. The same day the Middle East flight
cards showed "Iraq suspends all Beirut flights" (Rudaw, 27 September 2024) as
news of Dec 26.

WHAT IS LEFT OUT (before any scoring)
  * Yeni Safak English. Google News re-dates this outlet's English archive in
    bulk, so none of its items can be trusted to be new. The Turkish edition is
    not touched.
  * A headline that names a past Turkish campaign by its operation name:
    Euphrates Shield (2016-17) and Operation Olive Branch (2018), with their
    Turkish and Arabic names. A new campaign gets a new name, so these names
    cannot describe a new fight.

  * Manila Standard, in the copies that come through Google News
    (news.google.com links). On Dec 28 2026 Google News put that day's date,
    07:52 to 09:22 GMT, on Manila Standard stories from July 2024 to early
    December 2026. "China Coast Guard fires water cannon, 'sideswipes'
    Philippine vessel" is dated December 4, 2024 on its own page, and it set
    the Philippines page at L3. A Manila Standard item read from the outlet's
    own site or feed is not touched.

WHAT IS NOT LEFT OUT
  * "Peace Spring": Turkish outlets still use it as the name of an area.
  * "Olive branch" alone: it also means an offer of peace.
  * A place or a battle: "Battle for Kobani", "Fall of Raqqa", "Afrin offensive".
    These can be this week's news, and they are what the red lines watch for.
  * Any other outlet, and any other headline. One re-dated story from an outlet
    such as Rudaw has no mark on it that this file can read. The two-outlet rule
    for acts is the guard there.

It calls no news source and starts no scan. It never raises.
"""

import re
import threading
import time

__version__ = '1.1.0'   # Dec 28 2026: Manila Standard's Google News copies are left out
# v1.0.1 Dec 26 2026: only operation names; places and battles stay in
COUNT_FOR = 900                     # seconds: one scan's count is not used for a later scan

# Outlets whose archive Google News re-dates in bulk. The name is read from the
# item's source field or from the " - Outlet" tail of a Google News headline.
_REDATED_OUTLET = re.compile(r"\byeni\s*[sş]afak\s+english\b|\byenisafak\.com/en\b", re.I)

# Outlets whose copies on Google News are re-dated in bulk. Only an item whose
# link is a news.google.com link is left out; the outlet's own feed stays in.
_REDATED_VIA_GOOGLE = re.compile(r"\bmanila\s+standard\b|\bmanilastandard\.net\b", re.I)
_GOOGLE_NEWS_LINK = re.compile(r"^\s*https?://news\.google\.com/", re.I)

# Past campaigns named by their own name, in the headline only.
_PAST_CAMPAIGN = re.compile(
    r"\beuphrates shield\b|\bf[ıi]rat kalkan[ıi]\b"
    r"|\boperation olive branch\b|\bolive branch operation\b"
    r"|\bzeytin dal[ıi] (?:harek[aâ]t[ıi]|operasyonu)\b"
    r"|درع الفرات|عملية غصن الزيتون",
    re.I)

_left_out = threading.local()


def _s(v):
    return v if isinstance(v, str) else ('' if v is None else str(v))


def _outlet_text(a):
    src = a.get('source')
    if isinstance(src, dict):
        src = src.get('name') or src.get('title') or ''
    parts = [_s(src), _s(a.get('outlet')), _s(a.get('feed_id')), _s(a.get('url')), _s(a.get('link'))]
    title = _s(a.get('title'))
    if ' - ' in title:
        parts.append(title.rsplit(' - ', 1)[-1])
    return ' '.join(parts)


def _headline(a):
    title = _s(a.get('title'))
    if ' - ' in title:
        title = title.rsplit(' - ', 1)[0]
    return title


def why_redated(article):
    """A short reason when the item is an old story under a new date, else ''."""
    try:
        if not isinstance(article, dict):
            return ''
        if _REDATED_OUTLET.search(_outlet_text(article)):
            return 'outlet whose archive Google News re-dates'
        link = _s(article.get('url')) or _s(article.get('link'))
        if _GOOGLE_NEWS_LINK.match(link) and _REDATED_VIA_GOOGLE.search(_outlet_text(article)):
            return 'outlet whose Google News copies are re-dated'
        m = _PAST_CAMPAIGN.search(_headline(article))
        if m:
            return 'names a past campaign (%s)' % m.group(0).lower()
        return ''
    except Exception:
        return ''


def is_redated(article):
    return bool(why_redated(article))


def drop_redated(articles):
    """(articles without re-dated items, how many were left out). Never raises."""
    try:
        kept = [a for a in articles or [] if not is_redated(a)]
        n = len(articles or []) - len(kept)
        old = getattr(_left_out, 'seen', None)
        now = time.time()
        if n and (not old or now - old[1] > COUNT_FOR or n > old[0]):
            _left_out.seen = (n, now)
        return kept, n
    except Exception:
        return articles, 0


def take_left_out():
    """How many re-dated items this thread's scan left out, once."""
    try:
        seen = getattr(_left_out, 'seen', None)
        _left_out.seen = None
        return seen[0] if seen and time.time() - seen[1] <= COUNT_FOR else 0
    except Exception:
        return 0
