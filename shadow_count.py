"""
shadow_count.py -- Asifah Analytics -- SHARED MODULE (the same file on every backend)
v1.0.0 -- 31 December 2026

MEASURE THREE FIXES ON LIVE SCANS BEFORE ANY OF THEM CHANGES A LEVEL.

Nothing in this file changes a level, a score or a line on a page. It works
out what three proposed fixes WOULD do, and level_gate.py keeps the answer in
the tracker's data as result['level_gate']['shadow'] (read by the API, not
shown on the page). When a day of scans shows the effect country by country,
each fix can be switched on, or dropped, on its own.

1. ONE OUTLET, ONE COUNT
   The two-outlet rule counts names. A paper read through GDELT is named by
   its web address ("naharnet.com:443"), and the same paper read through
   Google News is named by its title ("naharnet"), so one paper can count as
   two outlets. outlet_key() turns both into one key: the port, "www." and the
   ending (.com, .co.uk) go, and so do "the", spaces and punctuation. The
   shadow recounts every 2-outlet test that the level gate and
   evidence_rules.py run, and lists each pair of names it would join.

2. AN OLD STORY WITH A NEW DATE
   Google News can put this week's date on an old story (Dec 30 2026: a drone
   strike on an Estonian power plant from March 2026 lit the Baltic page).
   redated.py leaves out outlets known to do this; this check is general. For
   the story that explains the level, and a confirmed act, it reads the
   publisher's own page and finds the date the page gives (htmldate, part of
   trafilatura). A page date older than the scan window marks the story old.
   Google News links are not opened (article_reader.py: they only resolve
   through Google's own scripts), so those stories are listed as not checked.

3. THE ARMY'S AMBUSH (Asia, Balochistan only)
   "Security forces ambushed militants in Sibi" counts today as an attack on
   Balochistan, because the word "ambush" stops the army-operation test
   (asia_signal_matcher.ARMY_OPS). The shadow lists each such headline that
   fired the Balochistan attack rule.

SWITCHES (env)
  SHADOW_COUNT         '1' (default) / '0' turns all three off
  SHADOW_DATE_PAGES    publisher pages read per tracker scan (default 5 on Render, where
                       Render sets RENDER=true; 0 elsewhere, so tests never go online; 0 = none)
  SHADOW_DATE_TIMEOUT  seconds per page (default 4)

Every function fails open: an error leaves the tracker's result as it was.
"""

import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone

__version__ = '1.0.0'

WINDOW_DAYS = 7
_NOTE_TTL = 900            # a note older than this belongs to an earlier scan
_MAX_NOTES = 20
_DATES = {}                # url -> (status, page date); one read per page per process
_DATES_MAX = 500
_TL = threading.local()

_SLD = {'co', 'com', 'org', 'net', 'gov', 'ac', 'edu', 'go', 'or', 'ne', 'gob', 'gouv'}
_LANG_TAG = re.compile(r'\s*\((?:en|eng|english|ar|arabic|fr|french|es|pt|ru)\)\s*$')
_SCHEME = re.compile(r'^[a-z][a-z0-9+.\-]*://')
_NOT_KEY = re.compile(r'[^0-9a-z\u0080-\uffff]')


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _date_pages():
    return _env_int('SHADOW_DATE_PAGES', 5 if os.environ.get('RENDER') else 0)


def enabled():
    return str(os.environ.get('SHADOW_COUNT', '1')).strip().lower() not in ('0', 'off', 'false', 'no')


# ---------------------------------------------------------------- 1. outlets
def outlet_key(name):
    """One key per outlet: 'naharnet.com:443', 'www.naharnet.com' and 'Naharnet' -> 'naharnet'."""
    s = str(name or '').strip().lower()
    if not s:
        return ''
    s = _SCHEME.sub('', s)
    if ' ' not in s and '.' in s and not s.startswith('@'):
        host = s.split('/')[0].split('@')[-1].split(':')[0]
        parts = [p for p in host.split('.') if p and p != 'www']
        if len(parts) >= 3 and parts[-2] in _SLD and len(parts[-1]) == 2:
            s = parts[-3]
        elif len(parts) >= 2:
            s = parts[-2]
        elif parts:
            s = parts[0]
    s = _LANG_TAG.sub('', s)
    s = re.sub(r'^the\s+', '', s)
    return _NOT_KEY.sub('', s) or s


def distinct(names):
    """{key: {names}} for a list of outlet names; 'unknown' and blanks are left out."""
    keys = {}
    for n in names or ():
        n = str(n or '').strip()
        if not n or n.lower() == 'unknown':
            continue
        keys.setdefault(outlet_key(n) or n.lower(), set()).add(n.lower())
    return keys


def merged(names):
    """The groups of names that the key would count as one outlet."""
    return [sorted(v) for v in distinct(names).values() if len(v) > 1]


def note(kind, **rec):
    """Keep a finding from inside a tracker's scan until level_gate collects it."""
    if not enabled():
        return
    try:
        items = getattr(_TL, 'items', None)
        if items is None:
            items = _TL.items = []
        rec['kind'] = kind
        rec['_at'] = time.time()
        items.append(rec)
        del items[:-_MAX_NOTES]
    except Exception:
        pass


def drain():
    """The notes this thread made in the last 15 minutes, and a clean slate."""
    items = getattr(_TL, 'items', None) or []
    _TL.items = []
    now = time.time()
    out = []
    for r in items:
        if now - r.pop('_at', now) <= _NOTE_TTL:
            out.append(r)
    return out


_GRADE_KEYS = ('evidence', 'grade', 'evidence_grade', 'corroboration')


def _marks(obj, depth=0, out=None):
    """Every place level_gate._corroborated finds support, with the outlets listed beside it.
    None = support that names no outlets (a black-swan flag, a confirmed tripwire list)."""
    out = [] if out is None else out
    if depth > 3:
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in _GRADE_KEYS and isinstance(v, str) and v.lower() == 'corroborated':
                outs = obj.get('outlets')
                out.append([str(o) for o in outs if isinstance(o, str)] if isinstance(outs, list) else None)
            if kl in ('black_swan', 'confirmed_tripwires') and v:
                out.append(None)
            if isinstance(v, (dict, list)):
                _marks(v, depth + 1, out)
    elif isinstance(obj, list):
        for x in obj[:40]:
            _marks(x, depth + 1, out)
    return out


# ---------------------------------------------------------------- 2. dates
def _page_date(url, timeout):
    """(status, 'YYYY-MM-DD' or '') from the publisher's own page."""
    if url in _DATES:
        return _DATES[url]
    try:
        import article_reader as AR
    except Exception:
        return 'reader missing', ''
    if not AR.can_open(url):
        return 'not opened', ''
    body, code = AR._fetch_html(url, timeout=timeout)
    if not body:
        res = ('page not read (%s)' % code, '')
    else:
        try:
            import htmldate
            with AR._PARSE_LOCK:
                found = htmldate.find_date(body, original_date=True, outputformat='%Y-%m-%d')
            res = ('dated', found) if found else ('no date on page', '')
        except Exception as e:
            res = ('date not read (%s)' % str(e)[:40], '')
    if len(_DATES) >= _DATES_MAX:
        _DATES.clear()
    _DATES[url] = res
    return res


def _item_of(x):
    if not isinstance(x, dict):
        return None
    title = str(x.get('title') or x.get('headline') or '').strip()
    url = str(x.get('url') or x.get('link') or '').strip()
    outlet = x.get('outlet') or x.get('source') or ''
    if isinstance(outlet, dict):
        outlet = outlet.get('name') or ''
    return {'title': title[:160], 'url': url, 'outlet': str(outlet)[:60]} if (title or url) else None


def date_check(items, now=None, pages=None, timeout=None):
    """For each (role, item): is the publisher's own date inside the scan window?"""
    now = now or datetime.now(timezone.utc)
    pages = _date_pages() if pages is None else pages
    timeout = _env_int('SHADOW_DATE_TIMEOUT', 4) if timeout is None else timeout
    cutoff = (now - timedelta(days=WINDOW_DAYS)).strftime('%Y-%m-%d')
    out, seen, read = [], set(), 0
    for role, raw in items:
        it = _item_of(raw)
        if not it or (it['url'] or it['title']) in seen:
            continue
        seen.add(it['url'] or it['title'])
        url = it.pop('url')
        it['role'] = role
        host = url.split('//', 1)[-1].split('/', 1)[0].lower() if url else ''
        if not url:
            it['status'] = 'no link'
        elif host.endswith('news.google.com'):
            it['status'] = 'google news link, not opened'
        elif url not in _DATES and read >= pages:
            it['status'] = 'not read (page limit)'
        else:
            if url not in _DATES:
                read += 1
            status, day = _page_date(url, timeout)
            it['status'], it['page_date'] = status, day
            if day:
                it['status'] = 'old' if day < cutoff else 'fresh'
        out.append(it)
    return out


# ---------------------------------------------------------------- the report
def gate(result, tracker, raw, threads, changed, corroborated, cap, act, level, decide,
         now=None, lead=None):
    """The shadow for one tracker's scan. Called by level_gate.apply; returns a dict or None."""
    notes = drain()
    if not enabled():
        return None
    marks = _marks(result)
    corr_key = any(m is None or not m or len(distinct(m)) >= 2 for m in marks)
    act_key = act if (act and len(distinct(act.get('outlets'))) >= 2) else None
    joins = []
    for m in marks:
        joins += merged(m or [])
    if act:
        joins += merged(act.get('outlets'))
    now_level, _ = decide(raw, threads, changed, corroborated, cap=cap, act=act)
    key_level, _ = decide(raw, threads, changed, corr_key, cap=cap, act=act_key)
    shadow = {
        'version': __version__,
        'level_now': level,
        'outlet_key': {
            'gate_level_now': now_level,
            'gate_level_with_key': key_level,
            'corroborated_now': bool(corroborated),
            'corroborated_with_key': bool(corr_key),
            'act_now': bool(act),
            'act_with_key': bool(act_key),
            'joined': joins[:10],
            'tracker_rules': [n for n in notes if n.get('kind') in ('hold', 'tripwire')][:10],
        },
    }
    ambush = [n for n in notes if n.get('kind') == 'ambush']
    if ambush:
        shadow['ambush_rule'] = ambush[:10]
    items = [('lead story', lead)] + ([('confirmed act', act)] if act else [])
    if _date_pages() > 0:
        shadow['date_check'] = date_check([i for i in items if i[1]], now=now)
    return shadow
