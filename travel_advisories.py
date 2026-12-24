"""
travel_advisories.py -- U.S. State Department travel advisories (Dec 24 2026)

THE SAME FILE LIVES IN ALL FIVE BACKENDS. Change one, change all five.

Rachel, Dec 24 2026: "make all advisories live so they self update!"

How it works
  * One request a day to State's own list, made by a background thread. A
    visitor's page view never causes a request to State.
  * The WHOLE list is saved (every country), not only the countries on the
    site today. A country added to the site tomorrow is already in the copy.
  * The copy is kept in Redis with no expiry, so it survives a restart. If
    State's list can't be read, the last saved level is served with its dates
    and stale=True. There is no typed-in level anywhere in this file.
  * A country is found by the ISO code inside the advisory's own link
    (destination.dza.html), then by its name in the title. The old code used
    State's two-letter codes, which clash with ISO (CH, CI, NG, PA ...).

Adding a country
  Add its key to the backend's target list in app.py. A one-to-one name
  ('norway') needs nothing else. A key that is not the country's name
  ('hezbollah', 'car') needs a line in PLACES.
"""

import json
import os
import re
import threading
import time
import unicodedata
from datetime import datetime, timezone
from html import unescape

import requests

FEED_URL = 'https://cadataapi.state.gov/api/TravelAdvisories'
REDIS_KEY = 'state_dept:travel_advisories:all:v1'
LOCK_KEY = 'refresh_lock:state_dept:travel_advisories'

REFRESH_SECONDS = 24 * 60 * 60     # one read of State's list a day
STALE_SECONDS = 36 * 60 * 60       # a copy older than this is labelled as old
CHECK_SECONDS = 30 * 60            # how often the thread looks at the clock
LOCK_SECONDS = 15 * 60
BOOT_DELAY_SECONDS = 45
EMPTY_RECHECK_SECONDS = 60         # with no copy at all, look in Redis at most this often
MIN_RECORDS = 100                  # State lists about 210 places; fewer is a broken read

LEVELS = {
    1: {'label': 'Exercise Normal Precautions', 'short': 'Normal Precautions', 'color': '#10b981'},
    2: {'label': 'Exercise Increased Caution',  'short': 'Increased Caution',  'color': '#f59e0b'},
    3: {'label': 'Reconsider Travel',           'short': 'Reconsider Travel',  'color': '#f97316'},
    4: {'label': 'Do Not Travel',               'short': 'Do Not Travel',      'color': '#ef4444'},
}

# key -> one or more (ISO code, name at the start of State's title), tried in order.
# Only keys whose name is not simply the country's name need a line.
PLACES = {
    'hezbollah':     [('lbn', 'lebanon')],
    'houthis':       [('yem', 'yemen')],
    'israel':        [('isr', 'israel')],
    'gaza':          [(None, 'gaza')],
    'west_bank':     [(None, 'west bank')],
    'uae':           [('are', 'united arab emirates')],
    'uk':            [('gbr', 'united kingdom')],
    'turkey':        [('tur', 'turkey'), (None, 'turkiye')],
    # State lists Greenland on its own; Denmark's advisory is the fallback.
    'greenland':     [('grl', 'greenland'), ('dnk', 'denmark')],
    'north_korea':   [('prk', 'north korea')],
    'south_korea':   [('kor', 'south korea'), (None, 'republic of korea')],
    'car':           [('caf', 'central african republic')],
    'drc':           [('cod', 'democratic republic of the congo')],
    'cote_d_ivoire': [('civ', "cote d'ivoire")],
    # Names that are the start of another country's name: pin the ISO code.
    'guinea':        [('gin', 'guinea')],
    'niger':         [('ner', 'niger')],
    'sudan':         [('sdn', 'sudan')],
    'south_sudan':   [('ssd', 'south sudan')],
}

_mem = {'copy': None, 'looked_at': 0.0}
_mem_lock = threading.Lock()
_refresh_lock = threading.Lock()
_started = {'loop': False}
_diag = {}


# ------------------------------------------------------------------ Redis
def _redis_env():
    url = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
    tok = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
    return (url.rstrip('/'), tok) if url and tok else (None, None)


def _redis_command(*parts):
    """One Upstash REST command. Returns its result, or None on any failure."""
    url, tok = _redis_env()
    if not url:
        return None
    try:
        r = requests.post(url, headers={'Authorization': f'Bearer {tok}'},
                          json=list(parts), timeout=8)
        if r.status_code != 200:
            print(f'[Travel Advisories] Redis {parts[0]}: HTTP {r.status_code}')
            return None
        return r.json().get('result')
    except Exception as e:
        print(f'[Travel Advisories] Redis {parts[0]} failed: {type(e).__name__}')
        return None


def _load_saved():
    raw = _redis_command('GET', REDIS_KEY)
    if not raw:
        return None
    try:
        copy = json.loads(raw)
        return copy if isinstance(copy, dict) and copy.get('records') else None
    except Exception:
        return None


def _take_lock():
    """True if this worker may read State's list now. Redis unreachable: True,
    so a cache fault can never stop the daily read."""
    url, tok = _redis_env()
    if not url:
        return True
    try:
        r = requests.post(url, headers={'Authorization': f'Bearer {tok}'},
                          json=['SET', LOCK_KEY, '1', 'NX', 'EX', str(LOCK_SECONDS)], timeout=5)
        return r.status_code != 200 or r.json().get('result') == 'OK'
    except Exception:
        return True


# ------------------------------------------------------------------ parsing
def _plain(text):
    text = unescape(re.sub(r'<[^>]+>', ' ', text or ''))
    text = re.sub(r'\s+', ' ', text.replace('\xa0', ' ')).strip()
    return re.sub(r'\s+([.,;:])', r'\1', text)


def _norm(text):
    text = unicodedata.normalize('NFKD', _plain(text).replace('\u2019', "'"))
    text = ''.join(c for c in text if not unicodedata.combining(c)).lower()
    return re.sub(r'^the\s+', '', text)


def _cut(text, limit=400):
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(' ', 1)[0].rstrip(',;:') + '...'


def _when(value):
    try:
        dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _parse(entry):
    """One entry of State's list -> a compact record, or None if it has no level."""
    title = _plain(entry.get('Title'))
    m = re.search(r'Level\s+([1-4])', title, re.I)
    if not m:
        return None
    link = str(entry.get('Link') or '')
    if not re.match(r'^https://travel\.state\.gov/', link):
        link = ''
    iso = re.search(r'destination\.([a-z]{3})\.html', link, re.I)
    html = entry.get('Summary') or ''
    summary = ''
    for p in re.findall(r'<p[^>]*>(.*?)</p>', html, re.S | re.I):
        summary = _plain(p)
        if summary:
            break
    low = html.lower()
    direction = ''
    if 'advisory level was increased' in low or 'upgraded' in low:
        direction = 'increased'
    elif 'advisory level was decreased' in low or 'downgraded' in low:
        direction = 'decreased'
    cats = entry.get('Category') or []
    return {
        'title': title,
        'name': _norm(title),
        'iso': iso.group(1).lower() if iso else '',
        'code': cats[0] if isinstance(cats, list) and cats else '',
        'level': int(m.group(1)),
        'summary': _cut(summary or _plain(html)),
        'link': link,
        'published': entry.get('Published') or '',
        'updated': entry.get('Updated') or '',
        'direction': direction,
    }


def _record_id(rec):
    return rec['iso'] or re.split(r'\s+-\s+|\s+travel advisory|\s+level\s+\d', rec['name'])[0].strip()


def _merge(feed, previous, now_iso):
    """Today's list on top of the saved one. A place missing today keeps its
    last level and the day it was last seen."""
    records = {}
    for rid, rec in ((previous or {}).get('records') or {}).items():
        records[rid] = dict(rec, missing=True)
    seen = 0
    for entry in feed:
        rec = _parse(entry) if isinstance(entry, dict) else None
        if not rec:
            continue
        rid = _record_id(rec)
        held = records.get(rid)
        # Two entries for one place in the same list: the newer one wins.
        if held and not held.get('missing') and str(held.get('updated')) >= str(rec['updated']):
            continue
        rec['seen'] = now_iso
        records[rid] = rec
        seen += 1
    return records, seen


def refresh():
    """Read State's list once and save it. Keeps the old copy if the read fails."""
    if not _refresh_lock.acquire(blocking=False):
        return False
    try:
        now_iso = datetime.now(timezone.utc).isoformat()
        _diag.update({'tried_at': now_iso})
        try:
            resp = requests.get(FEED_URL, timeout=(5, 25))
            _diag['http'] = resp.status_code
            feed = resp.json() if resp.status_code == 200 else None
        except Exception as e:
            _diag['outcome'] = f'read failed: {type(e).__name__}'
            print(f"[Travel Advisories] {_diag['outcome']}; the saved copy stays")
            return False
        if not isinstance(feed, list):
            _diag['outcome'] = 'no list came back'
            print(f"[Travel Advisories] {_diag['outcome']} (HTTP {_diag.get('http')}); the saved copy stays")
            return False
        previous = _mem['copy'] or _load_saved()
        records, seen = _merge(feed, previous, now_iso)
        if seen < MIN_RECORDS:
            _diag['outcome'] = f'only {seen} readable entries of {len(feed)}'
            print(f"[Travel Advisories] {_diag['outcome']}; the saved copy stays")
            return False
        copy = {'checked_at': now_iso, 'records': records}
        with _mem_lock:
            _mem['copy'] = copy
        _redis_command('SET', REDIS_KEY, json.dumps(copy, ensure_ascii=False))
        _diag['outcome'] = f'{seen} places read'
        print(f'[Travel Advisories] {seen} places read from State and saved')
        return True
    finally:
        _refresh_lock.release()


def _age(copy):
    dt = _when((copy or {}).get('checked_at'))
    return (datetime.now(timezone.utc) - dt).total_seconds() if dt else None


def _loop():
    time.sleep(BOOT_DELAY_SECONDS)
    while True:
        try:
            age = _age(_mem['copy'])
            if age is None or age >= REFRESH_SECONDS:
                saved = _load_saved()              # another worker may have read it already
                saved_age = _age(saved)
                if saved and (age is None or saved_age < age):
                    with _mem_lock:
                        _mem['copy'] = saved
                    age = saved_age
                if (age is None or age >= REFRESH_SECONDS) and _take_lock():
                    refresh()
        except Exception as e:
            print(f'[Travel Advisories] loop error: {type(e).__name__}: {str(e)[:100]}')
        time.sleep(CHECK_SECONDS)


# ------------------------------------------------------------------ reading
def _copy_for_request():
    """The copy in memory, or the saved one. Never a request to State."""
    if _mem['copy'] is None and time.time() - _mem['looked_at'] >= EMPTY_RECHECK_SECONDS:
        _mem['looked_at'] = time.time()
        saved = _load_saved()
        if saved:
            with _mem_lock:
                _mem['copy'] = saved
    return _mem['copy']


def find(key, records):
    """The saved record for a site key ('saudi_arabia'), or None."""
    options = PLACES.get(key) or [(None, _norm(key.replace('_', ' ')))]
    for iso, name in options:
        if iso and iso in records:
            return records[iso]
        # Whole name only: 'niger' must not find Nigeria, 'guinea' not Guinea-Bissau.
        pattern = re.compile(re.escape(name) + r'(?=$|\s*\(|\s+-|\s+\u2013|\s+level|\s+travel|,|:|\s+of\s)')
        for rec in sorted(records.values(), key=lambda r: bool(r.get('missing'))):
            if pattern.match(rec.get('name', '')):
                return rec
    return None


def _serve(key, rec, copy_is_old):
    info = LEVELS[rec['level']]
    updated = _when(rec.get('updated'))
    days = (datetime.now(timezone.utc) - updated).days if updated else None
    recent = days is not None and days <= 30
    change = ''
    if recent:
        ago = 'today' if days <= 0 else f"{days} day{'' if days == 1 else 's'} ago"
        change = {'increased': f'Advisory level INCREASED (updated {ago})',
                  'decreased': f'Advisory level DECREASED (updated {ago})'}.get(rec.get('direction'), f'Updated {ago}')
    stale = bool(copy_is_old or rec.get('missing'))
    out = {
        'country': key,
        'country_code': rec.get('code', ''),
        'title': rec.get('title', ''),
        'level': rec['level'],
        'level_label': info['label'],
        'level_short': info['short'],
        'level_color': info['color'],
        'short_summary': rec.get('summary', ''),
        'link': rec.get('link') or 'https://travel.state.gov/',
        'published': rec.get('published', ''),
        'updated': rec.get('updated', ''),
        'recently_changed': recent,
        'change_description': change,
        'last_read': rec.get('seen', ''),
        'stale': stale,
    }
    if stale:
        seen = _when(rec.get('seen'))
        out['change_description'] = ('Last saved level' + (f", read {seen.strftime('%b')} {seen.day}, {seen.year}" if seen else ''))
        out['recently_changed'] = False
    return out


def payload(targets):
    copy = _copy_for_request()
    if not copy:
        return {'success': True, 'advisories': {}, 'count': 0, 'pending': True, 'missing': list(targets),
                'source': 'cadataapi.state.gov',
                'message': 'No saved copy of the State Department list yet. It is read in the background; try again in a minute.'}
    age = _age(copy)
    old = age is None or age > STALE_SECONDS
    advisories, missing = {}, []
    for key in targets:
        rec = find(key, copy['records'])
        if rec:
            advisories[key] = _serve(key, rec, old)
        else:
            missing.append(key)
    return {
        'success': True, 'source': 'cadataapi.state.gov',
        'advisories': advisories, 'count': len(advisories), 'missing': missing,
        'checked_at': copy.get('checked_at'), 'last_updated': copy.get('checked_at'),
        'timestamp': copy.get('checked_at'), 'cached': True, 'stale': old,
    }


def register_travel_advisories(app, path, targets, force_allowed=None):
    """Serve `path` for this backend's countries and start the daily reader.
    `targets` may be a list or a function that returns one."""
    from flask import jsonify, request

    def view():
        if request.method == 'OPTIONS':
            return '', 200
        # ?force=true asks for an early read in the background, through the
        # backend's own public gate. The answer is always the saved copy.
        if (request.args.get('force', 'false').lower() == 'true'
                and force_allowed is not None and force_allowed(path)):
            threading.Thread(target=refresh, daemon=True).start()
        data = payload(list(targets() if callable(targets) else targets))
        if request.args.get('debug') == '1':
            data['diag'] = dict(_diag)
        return jsonify(data)

    app.add_url_rule(path, 'state_dept_travel_advisories', view, methods=['GET', 'OPTIONS'])
    if not _started['loop']:
        _started['loop'] = True
        threading.Thread(target=_loop, daemon=True).start()
    print(f'[Travel Advisories] {path} ready; State is read once a day in the background')
