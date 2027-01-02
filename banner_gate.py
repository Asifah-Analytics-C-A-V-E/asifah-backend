"""
banner_gate.py -- Asifah Analytics -- SHARED MODULE (byte-identical on all 5 backends)
v1.0.0 -- 23 December 2026

ONE RULE FOR EVERY BANNER.

Rachel's rule (Dec 23 2026): banners make sense "when certain reads come
through... They should fade into the background when there's no OSINT that
... indicates that banner should work."

So a banner is ON only while a FRESH read supports it:
  * fresh      = published inside the window (72 hours by default);
  * supported  = at least two different outlets carry it, or one official
                 source does (a ministry, a military, the UN, a national oil
                 company, a .gov or .mil site);
  * social posts (Reddit, Bluesky, Telegram, X) never count as an outlet on
    their own -- they can add colour, not light a banner;
  * the banner names the headline that lit it;
  * when the window passes with nothing new, the banner goes off by itself.

The same rule covers reads borrowed from another tracker (a "fingerprint"):
a stored read older than the window cannot light a banner here.

Pure functions, standard library only, never raises. Each function fails
CLOSED (banner off) because a banner that cannot show its evidence should
not show.

PUBLIC API
  BANNER_WINDOW_HOURS                         -> 72
  outlet_of(item)                             -> 'reuters' | '' (lower-case)
  is_social(item)                             -> bool
  is_official(item)                           -> bool
  is_fresh(item, hours=72, now=None)          -> bool
  support(items, hours=72, min_outlets=2)     -> dict (see below)
  fingerprint_fresh(fp, hours=72, now=None)   -> bool

support() returns:
  {'on': bool, 'outlets': [...], 'official': bool, 'fresh_count': int,
   'lead_title': str, 'lead_url': str, 'lead_outlet': str,
   'reason': 'plain-English sentence for logs and the page'}
"""

import re
from datetime import datetime, timezone, timedelta

__version__ = '1.0.0'

BANNER_WINDOW_HOURS = 72

_SOCIAL_MARKERS = ('reddit', 'r/', 'bluesky', 'bsky', 'telegram', 't.me/', 'twitter',
                   'x.com', 'mastodon', 'lemmy', 'facebook', 'tiktok', 'youtube')

_AGGREGATOR_MARKERS = ('google', 'news.google', 'gnews', 'gdelt', 'brave', 'newsapi', 'bing news',
                       'yahoo news', 'msn')

# Official voices: a single one is enough to support a banner.
_OFFICIAL_NAME_MARKERS = (
    'ministry of', 'ministère', 'ministerio', 'state department', 'department of state',
    'pentagon', 'department of defense', 'centcom', 'eucom', 'indopacom', 'africom',
    'idf', 'israel defense forces', 'ukrainian general staff', 'general staff',
    'nato', 'united nations', 'un security council', 'unsc', 'iaea', 'ocha', 'unhcr',
    'european commission', 'kremlin', 'white house', 'national oil corporation',
    'noc libya', 'presidency', 'prime minister', "prime minister's office",
    'faa', 'easa', 'ukmto', 'marad',
)
_OFFICIAL_DOMAIN_RX = re.compile(
    r'(?:^|\.)(?:gov|mil|gouv|gob|go)(?:\.[a-z]{2})?$|'
    r'(?:^|\.)(?:un\.org|nato\.int|iaea\.org|europa\.eu|who\.int|unhcr\.org|'
    r'reliefweb\.int|noc\.ly|kremlin\.ru|mid\.ru|state\.gov|defense\.gov|'
    r'whitehouse\.gov|idf\.il|ukmto\.org)$', re.IGNORECASE)

_TITLE_SUFFIX_RX = re.compile(r'\s[-\u2013\u2014|]\s([^-\u2013\u2014|]{2,60})$')


# Some trackers name a Google search as the source: "iran+us+war+when:7d". That is not an outlet, and one story
# that two searches found is still one outlet.
_SEARCH_NAME_RX = re.compile(r'\w\+\w|\bwhen:\d')


def _s(value):
    return str(value or '').strip()


def _source_name(item):
    src = item.get('source') if isinstance(item, dict) else None
    if isinstance(src, dict):
        return _s(src.get('name'))
    return _s(src or (item.get('source_name') if isinstance(item, dict) else ''))


def _url(item):
    if not isinstance(item, dict):
        return ''
    return _s(item.get('url') or item.get('link') or item.get('article_url'))


def _title(item):
    if not isinstance(item, dict):
        return ''
    return ' '.join(_s(item.get('title') or item.get('article_title') or item.get('text')).split())


def _host(url):
    m = re.match(r'^[a-z]+://([^/:?#]+)', url or '', re.IGNORECASE)
    host = (m.group(1) if m else '').lower()
    return host[4:] if host.startswith('www.') else host


def is_social(item):
    if not isinstance(item, dict):
        return False
    hay = ' '.join((_source_name(item), _s(item.get('feed_type')), _s(item.get('platform')),
                    _url(item))).lower()
    return any(m in hay for m in _SOCIAL_MARKERS)


def outlet_of(item):
    """The real outlet behind an item, lower-case; '' when it cannot be told.

    Aggregators (Google News, GDELT, Brave, NewsAPI) are not outlets: the
    outlet is the ' - Outlet' title suffix, an explicit 'outlet' field, or
    the article's own web domain.
    """
    if not isinstance(item, dict):
        return ''
    explicit = _s(item.get('outlet')).lower()
    if explicit:
        return explicit
    name = _source_name(item).lower()
    search = bool(_SEARCH_NAME_RX.search(name))
    if name and not search and not any(m in name for m in _AGGREGATOR_MARKERS):
        return name
    m = _TITLE_SUFFIX_RX.search(_title(item))
    if m:
        return m.group(1).strip().lower()
    host = _host(_url(item))
    if host and not any(m in host for m in _AGGREGATOR_MARKERS):
        return host
    return '' if search else name


def is_official(item):
    if not isinstance(item, dict):
        return False
    name = _source_name(item).lower()
    if any(m in name for m in _OFFICIAL_NAME_MARKERS):
        return True
    host = _host(_url(item))
    return bool(host and _OFFICIAL_DOMAIN_RX.search(host))


def _parse_dt(value):
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, (int, float)):
        try:
            dt = datetime.fromtimestamp(float(value) / (1000.0 if value > 1e11 else 1.0), tz=timezone.utc)
        except Exception:
            return None
    else:
        text = _s(value)
        dt = None
        try:
            dt = datetime.fromisoformat(text.replace('Z', '+00:00'))
        except Exception:
            for fmt in ('%a, %d %b %Y %H:%M:%S %z', '%a, %d %b %Y %H:%M:%S %Z',
                        '%Y%m%dT%H%M%SZ', '%Y%m%d%H%M%S', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d'):
                try:
                    dt = datetime.strptime(text, fmt)
                    break
                except Exception:
                    continue
        if dt is None:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _item_time(item):
    if not isinstance(item, dict):
        return None
    for key in ('publishedAt', 'published', 'published_at', 'pubDate', 'date',
                'seendate', 'timestamp', 'created_at', 'time'):
        dt = _parse_dt(item.get(key))
        if dt:
            return dt
    return None


def is_fresh(item, hours=BANNER_WINDOW_HOURS, now=None):
    """True when the item is dated inside the window. Undated items are not fresh."""
    dt = _item_time(item)
    if dt is None:
        return False
    now = now or datetime.now(timezone.utc)
    return timedelta(0) - timedelta(hours=1) <= (now - dt) <= timedelta(hours=hours)


def support(items, hours=BANNER_WINDOW_HOURS, min_outlets=2, now=None):
    """Does a fresh read support a banner? Never raises; fails closed."""
    out = {'on': False, 'outlets': [], 'official': False, 'fresh_count': 0,
           'lead_title': '', 'lead_url': '', 'lead_outlet': '',
           'reason': 'No fresh reporting in the last %d hours.' % hours}
    try:
        fresh = [i for i in (items or []) if isinstance(i, dict) and is_fresh(i, hours, now)]
        out['fresh_count'] = len(fresh)
        if not fresh:
            return out
        outlets, official, lead = [], False, None
        for item in fresh:
            if is_social(item):
                continue
            o = outlet_of(item)
            if is_official(item):
                official = True
                lead = lead or item
            if o and o not in outlets:
                outlets.append(o)
                lead = lead or item
        out['outlets'] = outlets
        out['official'] = official
        if lead is None:
            out['reason'] = 'Only social posts in the last %d hours; no outlet carries it yet.' % hours
            return out
        out['lead_title'] = _title(lead)[:160]
        out['lead_url'] = _url(lead)
        out['lead_outlet'] = outlet_of(lead)
        if official or len(outlets) >= min_outlets:
            out['on'] = True
            out['reason'] = ('An official source reported it in the last %d hours.' % hours if official
                             and len(outlets) < min_outlets else
                             '%d outlets reported it in the last %d hours.' % (len(outlets), hours))
        else:
            out['reason'] = ('Only one outlet (%s) in the last %d hours; waiting for a second.'
                             % (outlets[0] if outlets else 'unknown', hours))
        return out
    except Exception as e:
        out['reason'] = 'Banner check failed closed: %s' % str(e)[:80]
        return out


_FP_TIME_KEYS = ('ts', 'timestamp', 'updated_at', 'last_updated', 'generated_at', 'scanned_at',
                 'written_at', 'cached_at', 'as_of', 'last_scan', 'computed_at')


def fingerprint_fresh(fp, hours=BANNER_WINDOW_HOURS, now=None):
    """A read borrowed from another tracker counts only while it is fresh.
    A fingerprint with no readable time is treated as stale."""
    try:
        if not isinstance(fp, dict) or not fp:
            return False
        now = now or datetime.now(timezone.utc)
        for key in _FP_TIME_KEYS:
            dt = _parse_dt(fp.get(key))
            if dt:
                return (now - dt) <= timedelta(hours=hours)
        return False
    except Exception:
        return False
