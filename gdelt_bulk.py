"""
Asifah Analytics -- GDELT BULK (GKG 15-minute files)
v1.1.0 -- December 21 2026  |  portable, same file in every backend
    v1.1.0: English word stems (protest = protesters) and a looser second pass
            for long word lists, since we only index titles and names, not full text.

WHY THIS EXISTS
═══════════════════════════════════════════════════════════════════════
GDELT's search service (the DOC API) refuses our requests with "please
limit requests to one every 5 seconds" -- even ONE request after two quiet
hours, from Render's address and from a Cloudflare relay alike (Dec 18-21
logs). Its limit counts other people sharing those addresses.

GDELT also publishes everything it reads as free files every 15 minutes
(the GKG: each article's link, title, people, organisations and places).
Downloading a file is not a search, and nobody else's traffic can block it.

HOW IT WORKS
═══════════════════════════════════════════════════════════════════════
  * ONE COLLECTOR. The Europe backend (one instance) downloads each new
    English GKG file (~3 MB zipped, every 15 min, ~300 MB/day incoming),
    keeps the articles that have a title, and stores 48 hours of them in a
    SQLite full-text index on its own disk (/tmp; rebuilt after a restart
    by downloading the last 6 hours).
  * ONE SEARCH. GET /api/gdelt-bulk/search?query=...&timespan=...&maxrecords=
    answers in the same shape as GDELT's own artlist search.
  * EVERY GATEWAY. gdelt_gateway.py (v2.6.0) asks this search whenever
    GDELT refuses or is standing down, so no tracker has to change. The
    Europe backend searches its own index directly; the other four ask it
    over HTTP and keep answers for 30 minutes.

WHAT IT CANNOT DO
═══════════════════════════════════════════════════════════════════════
  * It matches titles and names (people, organisations, places), not the
    full article text that GDELT's search reads. Expect fewer hits.
  * GDELT operators it cannot apply are ignored (theme:, tone, near, repeat,
    sourcecountry). sourcelang: and domain: are applied.
  * English GKG only by default. The translated (non-English) file is about
    9 MB every 15 minutes; switch it on with GDELT_BULK_TRANSLATION=1 on the
    Europe backend if that cost is worth it.

ENV (all optional)
    GDELT_BULK                 'fallback' (default) or 'off' -- read by the gateway
    GDELT_BULK_URL             default https://asifa-europe-backend.onrender.com
    GDELT_BULK_TOKEN           shared secret; if set on the collector, callers must send it
    GDELT_BULK_KEEP_HOURS      default 48
    GDELT_BULK_BACKFILL_HOURS  default 6 (downloaded after each restart)
    GDELT_BULK_TRANSLATION     '1' to also read the translated (non-English) file
    GDELT_BULK_DB              default /tmp/gdelt_bulk/index.db

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import html
import io
import os
import re
import sqlite3
import threading
import time
import zipfile
from datetime import datetime, timedelta, timezone

import requests

__version__ = '1.1.0'


def _env_i(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


MODE            = (os.environ.get('GDELT_BULK') or 'fallback').strip().lower()
SERVER_URL      = (os.environ.get('GDELT_BULK_URL') or
                   'https://asifa-europe-backend.onrender.com').strip().rstrip('/')
TOKEN           = (os.environ.get('GDELT_BULK_TOKEN') or '').strip()
KEEP_HOURS      = max(6, _env_i('GDELT_BULK_KEEP_HOURS', 48))
BACKFILL_HOURS  = max(0, _env_i('GDELT_BULK_BACKFILL_HOURS', 6))
TRANSLATION     = (os.environ.get('GDELT_BULK_TRANSLATION') or '0').strip() == '1'
DB_PATH         = os.environ.get('GDELT_BULK_DB') or '/tmp/gdelt_bulk/index.db'

BASE            = 'http://data.gdeltproject.org/gdeltv2/'
POLL_SEC        = 300           # GDELT publishes every 15 min; look every 5
MAX_FILES_LOOP  = 4             # gap-filling downloads per loop, at most
FILE_PAUSE_SEC  = 5             # between downloads, to be polite
MAX_ZIP_BYTES   = 40 * 1024 * 1024
CLIENT_CACHE_SEC = 1800
CLIENT_TIMEOUT  = 15
CLIENT_BREAKER_SEC = 300
MAX_RECORDS     = 250

_lock = threading.Lock()
_db_lock = threading.Lock()
_started = False
_state = {
    'files_ingested': 0, 'rows_ingested': 0, 'last_file': None, 'last_ingest_at': None,
    'last_error': None, 'download_bytes_today': 0, 'download_day': None,
    'searches': 0, 'client_calls': 0, 'client_cache_hits': 0, 'client_errors': 0,
}
_client_cache = {}
_client_broken_until = [0.0]

# GKG srclc codes are ISO 639-2 (3 letters). Callers may pass names.
_LANG_CODES = {
    'english': 'eng', 'arabic': 'ara', 'hebrew': 'heb', 'persian': 'fas', 'farsi': 'fas',
    'french': 'fra', 'german': 'deu', 'spanish': 'spa', 'portuguese': 'por',
    'italian': 'ita', 'russian': 'rus', 'ukrainian': 'ukr', 'turkish': 'tur',
    'chinese': 'zho', 'japanese': 'jpn', 'korean': 'kor', 'vietnamese': 'vie',
    'thai': 'tha', 'indonesian': 'ind', 'malay': 'msa', 'tagalog': 'tgl', 'hindi': 'hin',
    'urdu': 'urd', 'bengali': 'ben', 'polish': 'pol', 'romanian': 'ron', 'hungarian': 'hun',
    'serbian': 'srp', 'croatian': 'hrv', 'greek': 'ell', 'bulgarian': 'bul', 'czech': 'ces',
    'dutch': 'nld', 'swedish': 'swe', 'finnish': 'fin', 'georgian': 'kat', 'armenian': 'hye',
    'azerbaijani': 'aze', 'kazakh': 'kaz', 'somali': 'som', 'amharic': 'amh', 'swahili': 'swa',
    'hausa': 'hau', 'pashto': 'pus', 'kurdish': 'kur', 'belarusian': 'bel',
}
_LANG_NAMES = {v: k for k, v in _LANG_CODES.items()}


def _now_utc():
    return datetime.now(timezone.utc)


# ════════════════════════════════════════════════════════════════════
# INDEX (collector side)
# ════════════════════════════════════════════════════════════════════
_SCHEMA = 2


def _connect():
    os.makedirs(os.path.dirname(DB_PATH) or '.', exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    con.execute('PRAGMA journal_mode=WAL')
    con.execute('PRAGMA synchronous=NORMAL')
    # Schema 2: porter stemming. An index built by an older version is dropped and refilled.
    if con.execute('PRAGMA user_version').fetchone()[0] != _SCHEMA:
        con.execute('DROP TABLE IF EXISTS art')
        con.execute('DROP TABLE IF EXISTS files')
        con.execute('PRAGMA user_version = %d' % _SCHEMA)
    con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS art USING fts5("
                "title, names, url UNINDEXED, domain UNINDEXED, lang UNINDEXED, ts UNINDEXED, "
                "tokenize='porter unicode61 remove_diacritics 2')")
    con.execute('CREATE TABLE IF NOT EXISTS files (name TEXT PRIMARY KEY, rows INTEGER, at TEXT)')
    return con


_con = [None]


def _db():
    if _con[0] is None:
        _con[0] = _connect()
    return _con[0]


_TITLE_RE = re.compile(r'<PAGE_TITLE>(.*?)</PAGE_TITLE>', re.S)


def _names(row):
    """Persons, organisations and place names from one GKG row, deduped."""
    out, seen = [], set()
    for field in (row[11], row[13]):
        for n in (field or '').split(';'):
            n = n.strip()
            if n and n.lower() not in seen:
                seen.add(n.lower())
                out.append(n)
    for loc in (row[9] or '').split(';'):
        parts = loc.split('#')
        if len(parts) > 1:
            n = parts[1].strip()
            if n and n.lower() not in seen:
                seen.add(n.lower())
                out.append(n)
    return ' ; '.join(out)[:300]


def _lang_of(translation_info):
    m = re.search(r'srclc:([a-z]{3})', translation_info or '')
    return m.group(1) if m else 'eng'


def parse_gkg_lines(lines):
    """GKG 2.1 tab-separated lines -> (title, names, url, domain, lang, ts) tuples."""
    out = []
    for line in lines:
        row = line.rstrip('\r\n').split('\t')
        if len(row) < 27:
            continue
        url = row[4].strip()
        if not url.startswith('http'):
            continue
        m = _TITLE_RE.search(row[26] or '')
        if not m:
            continue
        title = ' '.join(html.unescape(m.group(1)).split())[:300]
        if len(title) < 8:
            continue
        ts = (row[1] or '').strip()[:14]
        if len(ts) != 14 or not ts.isdigit():
            continue
        out.append((title, _names(row), url, (row[3] or '').strip().lower(),
                    _lang_of(row[25]), ts))
    return out


def _note_bytes(n):
    day = _now_utc().strftime('%Y-%m-%d')
    with _lock:
        if _state['download_day'] != day:
            _state['download_day'] = day
            _state['download_bytes_today'] = 0
        _state['download_bytes_today'] += n


def _download_rows(url):
    resp = requests.get(url, timeout=(10, 90), stream=True,
                        headers={'User-Agent': 'AsifahAnalytics/bulk (+https://asifahanalytics.com)'})
    if resp.status_code == 404:
        return None                     # not published yet
    resp.raise_for_status()
    buf = io.BytesIO()
    for chunk in resp.iter_content(1 << 16):
        buf.write(chunk)
        if buf.tell() > MAX_ZIP_BYTES:
            raise ValueError('file larger than %d MB' % (MAX_ZIP_BYTES >> 20))
    _note_bytes(buf.tell())
    buf.seek(0)
    with zipfile.ZipFile(buf) as z:
        name = z.namelist()[0]
        with z.open(name) as f:
            text = io.TextIOWrapper(f, encoding='utf-8', errors='replace', newline='')
            return parse_gkg_lines(text)


def insert_rows(name, rows):
    with _db_lock:
        con = _db()
        with con:
            con.executemany('INSERT INTO art (title, names, url, domain, lang, ts) '
                            'VALUES (?, ?, ?, ?, ?, ?)', rows)
            con.execute('INSERT OR REPLACE INTO files (name, rows, at) VALUES (?, ?, ?)',
                        (name, len(rows), _now_utc().isoformat()))


def _have(name):
    with _db_lock:
        return _db().execute('SELECT 1 FROM files WHERE name = ?', (name,)).fetchone() is not None


def _prune():
    cutoff = (_now_utc() - timedelta(hours=KEEP_HOURS)).strftime('%Y%m%d%H%M%S')
    with _db_lock:
        con = _db()
        with con:
            con.execute('DELETE FROM art WHERE ts < ?', (cutoff,))
            con.execute('DELETE FROM files WHERE substr(name, 1, 14) < ?', (cutoff,))


def _quarter(dt):
    return dt.replace(minute=(dt.minute // 15) * 15, second=0, microsecond=0)


def _wanted_files(hours):
    """Newest-first file names for the last `hours`, published 15 min after their stamp."""
    newest = _quarter(_now_utc() - timedelta(minutes=16))
    kinds = ['gkg'] + (['translation.gkg'] if TRANSLATION else [])
    out = []
    for i in range(int(hours * 4)):
        stamp = (newest - timedelta(minutes=15 * i)).strftime('%Y%m%d%H%M%S')
        for k in kinds:
            out.append('%s.%s.csv.zip' % (stamp, k))
    return out


def _ingest(name):
    rows = _download_rows(BASE + name)
    if rows is None:
        return False
    insert_rows(name, rows)
    with _lock:
        _state['files_ingested'] += 1
        _state['rows_ingested'] += len(rows)
        _state['last_file'] = name
        _state['last_ingest_at'] = _now_utc().isoformat()
    print('[GDELT Bulk] %s: %d articles indexed' % (name, len(rows)))
    return True


def _fill(hours, limit):
    done = 0
    for name in _wanted_files(hours):
        if done >= limit:
            break
        if _have(name):
            continue
        try:
            if _ingest(name):
                done += 1
                time.sleep(FILE_PAUSE_SEC)
        except Exception as e:
            with _lock:
                _state['last_error'] = '%s: %s' % (name, str(e)[:120])
            print('[GDELT Bulk] %s: %s' % (name, str(e)[:120]))
    return done


def _loop():
    time.sleep(30)
    if BACKFILL_HOURS:
        n = _fill(BACKFILL_HOURS, 10 ** 6)
        print('[GDELT Bulk] backfill done: %d files' % n)
    last_prune = 0.0
    while True:
        try:
            _fill(1.5, MAX_FILES_LOOP)
            if time.time() - last_prune > 3600:
                _prune()
                last_prune = time.time()
        except Exception as e:
            print('[GDELT Bulk] loop error: %s' % str(e)[:160])
        time.sleep(POLL_SEC)


def start_collector():
    """Start the downloader thread (Europe backend only). Idempotent."""
    global _started
    with _lock:
        if _started:
            return False
        _started = True
    _db()
    threading.Thread(target=_loop, daemon=True, name='GDELTBulk').start()
    print('[GDELT Bulk] collector started (keep %dh, backfill %dh, translation %s)'
          % (KEEP_HOURS, BACKFILL_HOURS, 'on' if TRANSLATION else 'off'))
    return True


def collecting():
    return _started


# ════════════════════════════════════════════════════════════════════
# SEARCH
# ════════════════════════════════════════════════════════════════════
_OP_RE = re.compile(r'\b(sourcelang|sourcecountry|domain|domainis|theme|tone|toneabs|imagetag|'
                    r'imagewebtag|imageocrmeta|imagenumfaces|imagefacetone|imagewebcount|'
                    r'near\d+|repeat\d+)\s*[:<>=]\s*("[^"]*"|\S+)', re.I)
_TOK_RE = re.compile(r'"[^"]*"|\(|\)|[^\s()"]+')


def _span_cutoff(timespan):
    m = re.match(r'^\s*(\d+)\s*(min|minutes?|h|hours?|d|days?|w|weeks?|m|months?)?\s*$',
                 str(timespan or '3d'), re.I)
    n, unit = (int(m.group(1)), (m.group(2) or 'd').lower()) if m else (3, 'd')
    if unit.startswith('min'):
        delta = timedelta(minutes=n)
    elif unit.startswith('h'):
        delta = timedelta(hours=n)
    elif unit.startswith('w'):
        delta = timedelta(weeks=n)
    elif unit in ('m', 'month', 'months'):
        delta = timedelta(days=30 * n)
    else:
        delta = timedelta(days=n)
    return (_now_utc() - delta).strftime('%Y%m%d%H%M%S')


def _quote(word):
    return '"%s"' % word.replace('"', '')


def translate_query(query):
    """GDELT DOC query -> (fts5 expression or None, lang code or None, domain or None)."""
    q = query or ''
    lang, domain = None, None
    for m in _OP_RE.finditer(q):
        op, val = m.group(1).lower(), m.group(2).strip('"').lower()
        if op == 'sourcelang':
            lang = _LANG_CODES.get(val, val if len(val) == 3 else None)
        elif op in ('domain', 'domainis'):
            domain = val
    q = _OP_RE.sub(' ', q)

    parts, negs, depth = [], [], 0
    for tok in _TOK_RE.findall(q):
        up = tok.upper()
        if tok == '(':
            depth += 1
            parts.append('(')
        elif tok == ')':
            if depth > 0:
                depth -= 1
                parts.append(')')
        elif up in ('OR', 'AND'):
            parts.append(up)
        elif tok.startswith('"'):
            inner = ' '.join(re.findall(r'\w+', tok[1:-1], re.U))
            if inner:
                parts.append(_quote(inner))
        elif tok.startswith('-') and len(tok) > 1:
            w = ' '.join(re.findall(r'\w+', tok[1:], re.U))
            if w:
                negs.append(_quote(w))
        else:
            w = ' '.join(re.findall(r'\w+', tok, re.U))
            if w:
                parts.append(_quote(w))
    parts.extend([')'] * depth)

    # Tidy operators: no OR/AND at the edges, after '(' or before ')', or doubled.
    clean = []
    for p in parts:
        if p in ('OR', 'AND'):
            if not clean or clean[-1] in ('(', 'OR', 'AND'):
                continue
        if p == ')' and clean and clean[-1] in ('OR', 'AND'):
            clean.pop()
        if p == ')' and clean and clean[-1] == '(':
            clean.pop()
            continue
        clean.append(p)
    while clean and clean[-1] in ('OR', 'AND'):
        clean.pop()
    # FTS5 needs an explicit AND between neighbours such as  "Egypt" ( ... ).
    joined = []
    for p in clean:
        if joined and (p == '(' or p.startswith('"')) and \
                (joined[-1] == ')' or joined[-1].startswith('"')):
            joined.append('AND')
        joined.append(p)
    clean = joined
    if not any(p.startswith('"') for p in clean):
        return None, lang, domain
    expr = '(%s)' % ' '.join(clean)
    for n in negs:
        expr += ' NOT %s' % n
    return expr, lang, domain


def _plain(expr):
    """Fallback when the translated expression does not parse: all phrases, AND-ed."""
    words = re.findall(r'"[^"]*"', expr or '')
    return ' '.join(words) if words else None


def _loose(expr):
    """Second pass for a plain list of 3+ words (GDELT matches those anywhere in the
    article; we only have title and names). Any word may match; rows are ranked by
    how well they match and must contain at least half the words (2 at least)."""
    if not expr or ' OR ' in expr or '(' in expr.strip()[1:-1]:
        return None, 0
    body, _, negpart = expr.partition(' NOT ')
    words = re.findall(r'"[^"]*"', body)
    if len(words) < 3:
        return None, 0
    loose = '(%s)' % ' OR '.join(words)
    if negpart:
        loose += ' NOT ' + negpart
    return loose, max(2, (len(words) + 1) // 2)


def _hits(text, words):
    """How many of the quoted words (by English stem) appear in text."""
    toks = set(_stem(t) for t in re.findall(r'\w+', (text or '').lower(), re.U))
    n = 0
    for w in words:
        parts = [_stem(t) for t in re.findall(r'\w+', w.lower(), re.U)]
        if parts and all(p in toks for p in parts):
            n += 1
    return n


def _stem(word):
    """Crude stem, only to count matches after FTS5's porter stemmer found the row."""
    for suf in ('ings', 'ing', 'ers', 'ies', 'ed', 'es', 'er', 's'):
        if len(word) > len(suf) + 2 and word.endswith(suf):
            return word[:-len(suf)]
    return word


def _row_out(r):
    title, url, domain, lang, ts = r
    return {
        'url': url, 'title': title, 'domain': domain,
        'seendate': '%sT%sZ' % (ts[:8], ts[8:14]),
        'language': (_LANG_NAMES.get(lang, lang) or '').title(),
        'sourcecountry': '', 'source': 'gdelt_bulk',
    }


def local_search(query, timespan='3d', maxrecords=75):
    """Search this process's index. Returns a list of DOC-artlist-shaped dicts."""
    expr, lang, domain = translate_query(query)
    if not expr:
        return []
    cutoff = _span_cutoff(timespan)
    n = max(1, min(int(maxrecords or 75), MAX_RECORDS))
    sql = 'SELECT title, url, domain, lang, ts, names FROM art WHERE art MATCH ? AND ts >= ?'
    extra = [cutoff]
    if lang:
        sql += ' AND lang = ?'
        extra.append(lang)
    if domain:
        sql += ' AND domain LIKE ?'
        extra.append('%' + domain + '%')
    with _lock:
        _state['searches'] += 1
    rows = []
    for e in (expr, _plain(expr)):
        if not e:
            continue
        try:
            with _db_lock:
                rows = _db().execute(sql + ' ORDER BY ts DESC LIMIT ?',
                                     [e] + extra + [n * 2]).fetchall()
            expr = e
            break
        except sqlite3.OperationalError:
            continue
    out, seen = [], set()
    for r in rows:
        if r[1] in seen:
            continue
        seen.add(r[1])
        out.append(_row_out(r[:5]))
        if len(out) >= n:
            return out
    loose, need = _loose(expr)
    if loose:
        words = re.findall(r'"([^"]*)"', expr.partition(' NOT ')[0])
        try:
            with _db_lock:
                more = _db().execute(sql + ' ORDER BY rank LIMIT ?',
                                     [loose] + extra + [n * 8]).fetchall()
        except sqlite3.OperationalError:
            more = []
        kept = [r for r in more if r[1] not in seen
                and _hits('%s %s' % (r[0], r[5]), words) >= need]
        kept.sort(key=lambda r: r[4], reverse=True)
        for r in kept:
            if r[1] in seen:
                continue
            seen.add(r[1])
            out.append(_row_out(r[:5]))
            if len(out) >= n:
                break
        if kept:
            with _lock:
                _state['loose_answers'] = _state.get('loose_answers', 0) + 1
    return out


def bulk_search(query, timespan='3d', maxrecords=75):
    """What the gateway calls. Local index if this backend collects, else HTTP.
    Returns a list (maybe empty) or None when the bulk search could not answer."""
    if MODE == 'off':
        return None
    if _started:
        try:
            return local_search(query, timespan, maxrecords)
        except Exception as e:
            print('[GDELT Bulk] local search: %s' % str(e)[:120])
            return None
    key = (query, str(timespan), int(maxrecords or 75))
    now = time.time()
    with _lock:
        hit = _client_cache.get(key)
        if hit and hit[0] > now:
            _state['client_cache_hits'] += 1
            return list(hit[1])
        if _client_broken_until[0] > now:
            return None
        _state['client_calls'] += 1
    try:
        resp = requests.get(SERVER_URL + '/api/gdelt-bulk/search',
                            params={'query': query, 'timespan': timespan, 'maxrecords': maxrecords},
                            headers={'X-Bulk-Token': TOKEN} if TOKEN else {},
                            timeout=CLIENT_TIMEOUT)
        if resp.status_code != 200:
            raise ValueError('HTTP %s' % resp.status_code)
        arts = (resp.json() or {}).get('articles') or []
    except Exception as e:
        with _lock:
            _state['client_errors'] += 1
            _client_broken_until[0] = now + CLIENT_BREAKER_SEC
        print('[GDELT Bulk] search via %s failed (%s) -- pausing %ds'
              % (SERVER_URL, str(e)[:80], CLIENT_BREAKER_SEC))
        return None
    with _lock:
        if len(_client_cache) > 2000:
            _client_cache.clear()
        _client_cache[key] = (now + CLIENT_CACHE_SEC, arts)
    return list(arts)


def stats():
    with _lock:
        s = dict(_state)
    s.update({'version': __version__, 'mode': MODE, 'collecting': _started,
              'server_url': None if _started else SERVER_URL,
              'keep_hours': KEEP_HOURS, 'translation': TRANSLATION})
    if _started:
        try:
            with _db_lock:
                con = _db()
                s['index_rows'] = con.execute('SELECT count(*) FROM art').fetchone()[0]
                s['index_files'] = con.execute('SELECT count(*) FROM files').fetchone()[0]
                s['newest'] = con.execute('SELECT max(ts) FROM art').fetchone()[0]
                s['oldest'] = con.execute('SELECT min(ts) FROM art').fetchone()[0]
            s['db_mb'] = round(os.path.getsize(DB_PATH) / 1048576.0, 1)
        except Exception as e:
            s['index_error'] = str(e)[:120]
    return s


def register_bulk_endpoints(app):
    """/api/gdelt-bulk/search and /api/gdelt-bulk/stats (collector backend)."""
    from flask import jsonify, request

    @app.route('/api/gdelt-bulk/search', methods=['GET'])
    def _bulk_search_ep():
        if TOKEN and request.headers.get('X-Bulk-Token', '') != TOKEN:
            return jsonify({'error': 'forbidden'}), 403
        if not _started:
            return jsonify({'error': 'this backend does not collect'}), 503
        q = (request.args.get('query') or '')[:1000]
        try:
            n = int(request.args.get('maxrecords') or 75)
        except ValueError:
            n = 75
        arts = local_search(q, request.args.get('timespan') or '3d', n)
        return jsonify({'articles': arts, 'count': len(arts), 'source': 'gdelt_bulk',
                        'version': __version__})

    @app.route('/api/gdelt-bulk/stats', methods=['GET'])
    def _bulk_stats_ep():
        return jsonify(stats())

    print('[GDELT Bulk] Registered: /api/gdelt-bulk/{search,stats}')
