"""
redis_saver.py -- Asifah Analytics -- SHARED MODULE (the same file on all five backends)
v1.1.0 -- 30 December 2026  (v1.0.0 the same day: the copies)

A LARGE VALUE THAT HAS NOT CHANGED IS NOT DOWNLOADED AGAIN.

Why this exists: in December the five servers moved 104 GB through one shared
Redis database that holds 39 MB. The largest value (commodity_tracker_cache,
3.5 MB) changes every few hours, but the servers read it 530 times a day, up to
89 times in one hour. It alone was about half of the traffic.

What it does
  * It sits on requests, like search_health.py, and looks only at calls to the
    Redis address. No other file changes. How values are stored does not change,
    so servers with and without this file can work side by side.
  * When a GET returns a value of BIG bytes or more, it keeps a compressed copy
    in memory. The next GET of that key asks Redis: "is it still the value with
    this fingerprint?" (SHA-1, one small script). If yes, Redis sends a few
    bytes and the reader gets the copy. If no, Redis sends the new value in the
    same answer. The reader always gets what Redis holds at that moment, so a
    read, change and save loses nothing.
  * Two values with one writer and many readers (REUSE) are also reused without
    a question for up to REUSE_SEC seconds, because one page or one summary
    reads them many times in a row.
  * When Redis does not answer or refuses, the caller sees that error, exactly as
    without this file. An old copy is never shown as if it were new.
  * Once an hour it prints one line: commands, MB, MB saved, and which keys and
    files used the most.

A FAILED READ IS NOT AN EMPTY RECORD (v1.1.0)
  Many trackers do: history = read(KEY) or {}; add today; save(KEY, history).
  When Redis refused the read, history was empty, and the save put one day in
  the place of 90. Upstash slows a database that reached its budget, so this
  can happen for hours.
  * A read that failed (an error, a refusal, no answer) is remembered for its
    key, in the thread that asked and in the process, until a read succeeds.
  * A save of that key first asks Redis if the key exists. No answer: no save.
    It does not exist: there is nothing to lose, so it is saved. It exists: the
    save is refused with an error answer, as if Redis had refused it. The next
    scan reads the record and adds to it.
  * WHOLE names the values that one scan writes in full (the latest scan, a
    page cache) and the locks and waiting times. They are saved as soon as
    Redis answers, so a page does not wait half a day for its next scan.
  * An unknown name counts as a record. When only another thread failed to
    read it, that counts for an hour; for a name in RECORD it counts until a
    read succeeds.
  * In a pipeline only the save in question is left out; the rest is sent.
  * Off switch: REDIS_GUARD=0.

What it costs: a script is billed as two commands, a GET as one. So it asks only
for large values. If the script fails, the normal GET runs at once.

Off switch: REDIS_SAVER=0 on Render. REDIS_SAVER_MB sets the memory limit.
It never prints the address or the token.
"""
import hashlib
import json
import os
import re
import sys
import threading
import time
import zlib
from collections import OrderedDict
from urllib.parse import unquote, urlsplit

__version__ = '1.1.0'

BIG = 48 * 1024                 # bytes of an answer from which a copy is kept
LIMIT = int(float(os.environ.get('REDIS_SAVER_MB', '16')) * 1024 * 1024)   # compressed copies, all together
REUSE = ('commodity_tracker_cache', 'military_tracker_cache')
REUSE_SEC = 60
REPORT_SEC = 3600
MAX_ERRORS = 3                  # so many script errors in a row, and it stops asking
PAUSE_SEC = 900                 # for this long

SCRIPT = ("local v = redis.call('get', KEYS[1]) "
          "if v and redis.sha1hex(v) == ARGV[1] then return {1} end "
          "return v")
SAME = [1]                      # a stored value is always a string, never a list

READS = ('GET', 'MGET', 'LRANGE', 'HGETALL', 'HGET', 'GETRANGE')
SAVES = ('SET', 'SETEX', 'PSETEX', 'GETSET')
WHOLE = re.compile(r'latest$|latest:|cache|^threat[:_]|:threat:|regional_bluf$|sparkline_bundle$|weather_bundle$'
                   r'|until|lock|lastrun|slot|throttl|claim|exhausted|scheduled_at|:status$|health$', re.I)
RECORD = re.compile(r'histor|:hist|memory|baseline|snapshot|fingerprint|:day:|:month:|daily|previous|archive|settled'
                    r'|[:_]state$|[:_]seen$|_ages$|onset|narrative|_motion$|level_jump|facts|evidence|floors|labeled'
                    r'|cadence|lastgood|last_good', re.I)        # these win over WHOLE

_now = time.time
_lock = threading.Lock()
_copies = OrderedDict()         # key -> {'sha', 'body' (compressed), 'at'}
_held = [0]
_errors = [0, 0.0]              # script errors in a row, no questions before this time
_use = {'since': None}
_failed = {}                    # key -> when a read failed; a good read removes it
_mine = threading.local()       # the same, for this thread only
_state = {'hosts': (), 'real': None}


# -- what a call asks ----------------------------------------------------------
def _hosts():
    out = set()
    for name in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_REST_URL'):
        host = urlsplit(os.environ.get(name) or '').netloc.lower()
        if host:
            out.add(host)
    return tuple(out)


def _is_redis(url):
    return isinstance(url, str) and urlsplit(url).netloc.lower() in _state['hosts']


def _commands(method, url, kw):
    """[[NAME, key, ...]] for a call to the REST address. [] when it cannot be read."""
    path = urlsplit(url).path.strip('/')
    if path in ('', 'pipeline', 'multi-exec'):
        body = kw.get('json')
        if body is None and kw.get('data') is not None:
            try:
                body = json.loads(kw['data'])
            except (TypeError, ValueError):
                return []
        if not isinstance(body, (list, tuple)) or not body:
            return []
        rows = [body] if not path else [c for c in body if isinstance(c, (list, tuple)) and c]
        return [[str(c[0]).upper()] + [str(x) for x in list(c[1:2])] + [''] * (len(c) - 2) for c in rows]
    parts = path.split('/')
    return [[parts[0].upper()] + [unquote(p) for p in parts[1:2]] + parts[2:]]


# -- the copies ------------------------------------------------------------------
def _drop(key):
    old = _copies.pop(key, None)
    if old:
        _held[0] -= len(old['body'])


def _keep(key, content):
    """Keep one answer. `content` is the whole REST answer: {"result": "..."}."""
    try:
        value = json.loads(content).get('result')
        sha = hashlib.sha1(value.encode('utf-8', 'surrogatepass')).hexdigest()
        del value
        body = zlib.compress(content, 1)
    except Exception:                          # not a string value: no copy, the reader is not affected
        with _lock:
            _drop(key)
        return
    with _lock:
        _drop(key)
        if len(body) > LIMIT // 2:
            return
        _copies[key] = {'sha': sha, 'body': body, 'at': _now(), 'full': len(content)}
        _held[0] += len(body)
        while _held[0] > LIMIT and _copies:
            _drop(next(iter(_copies)))


def _copy(key):
    with _lock:
        c = _copies.get(key)
        if c:
            _copies.move_to_end(key)
        return c


def _answer(copy, url):
    """The copy as the same kind of answer that requests gives."""
    import requests
    r = requests.models.Response()
    r.status_code = 200
    r.reason = 'OK'
    r.url = url
    r.encoding = 'utf-8'
    r.headers['Content-Type'] = 'application/json'
    r._content = zlib.decompress(copy['body'])
    r._content_consumed = True
    return r


# -- the call --------------------------------------------------------------------
def _ask(session, real, url, kw, key, copy):
    """Ask Redis for the value only if it changed. None: do the normal GET."""
    parts = urlsplit(url)
    base = '%s://%s' % (parts.scheme, parts.netloc)
    opts = {k: v for k, v in kw.items() if k not in ('json', 'data', 'params')}
    r = real(session, 'POST', base, json=['EVAL', SCRIPT, '1', key, copy['sha']], **opts)
    content = r.content
    _count([['EVAL', key]] * 2, len(SCRIPT) + len(key) + 80, len(content))
    ok = r.status_code == 200
    try:
        small = json.loads(content) if ok and len(content) < BIG else None
    except ValueError:
        ok, small = False, None
    if not ok or (small is not None and 'result' not in small):
        with _lock:
            _errors[0] += 1
            if _errors[0] >= MAX_ERRORS:
                _errors[0], _errors[1] = 0, _now() + PAUSE_SEC
                print('[Redis saver] the script was refused %d times (HTTP %s). Normal reads for %d min.'
                      % (MAX_ERRORS, r.status_code, PAUSE_SEC // 60))
        return None
    with _lock:
        _errors[0] = 0
    if small is not None and small.get('result') == SAME:
        with _lock:
            copy['at'] = _now()
        _saved(copy)
        return _answer(copy, url)
    if small is not None:                      # gone, or a small value now
        with _lock:
            _drop(key)
    else:
        _keep(key, content)
    return r


def _call(session, real, method, url, args, kw):
    cmds = _commands(method, url, kw)
    single = cmds[0] if len(cmds) == 1 else None
    key = single[1] if single and single[0] == 'GET' and len(single) == 2 else None
    encoded = any(str(h).lower() == 'upstash-encoding' for h in (kw.get('headers') or {}))
    if key and not args and not encoded:
        copy = _copy(key)
        if copy:
            if key in REUSE and 0 <= _now() - copy['at'] < REUSE_SEC:
                _saved(copy)
                return _answer(copy, url)
            if _now() >= _errors[1]:
                got = _ask(session, real, url, kw, key, copy)
                if got is not None:
                    return got
    r = real(session, method, url, *args, **kw)
    if kw.get('stream'):
        return r
    content = r.content
    body = kw.get('data') if kw.get('data') is not None else ''
    sent = len(body) if isinstance(body, (str, bytes)) else 0
    if kw.get('json') is not None:
        sent = len(getattr(getattr(r, 'request', None), 'body', None) or b'')
    _count(cmds, sent + len(url), len(content))
    if key and not encoded and r.status_code == 200 and len(content) >= BIG:
        _keep(key, content)
    elif single and len(single) > 1 and single[0] != 'GET' and single[1] in REUSE:
        with _lock:                            # this process wrote it: ask next time
            if single[1] in _copies:
                _copies[single[1]]['at'] = 0
    return r


# -- a failed read is not an empty record ----------------------------------------
NOT_SAVED = {'error': 'redis_saver: not saved, the last read of this key failed'}


def _parts(method, url, kw):
    """The commands with all their arguments: [[NAME, key, ...]]."""
    path = urlsplit(url).path.strip('/')
    if path in ('', 'pipeline', 'multi-exec'):
        body = kw.get('json')
        if body is None and kw.get('data') is not None:
            body = json.loads(kw['data'])
        if not isinstance(body, (list, tuple)) or not body:
            return []
        rows = [body] if not path else [c for c in body if isinstance(c, (list, tuple)) and c]
        return [[str(c[0]).upper()] + [x if isinstance(x, str) else str(x) for x in c[1:]] for c in rows]
    row = [unquote(p) for p in path.split('/')]
    query = urlsplit(url).query.upper()
    return [[row[0].upper()] + row[1:] + (['NX'] if 'NX' in re.split('[=&]', query) else [])]


def _note(rows, bad):
    """Remember which keys could not be read. bad(i) tells it for command i."""
    mine = _mine.__dict__.setdefault('failed', {})
    for i, c in enumerate(rows):
        if c[0] not in READS:
            continue
        for key in (c[1:] if c[0] == 'MGET' else c[1:2]):
            if bad(i):
                mine[key] = _now()
                _failed[key] = _now()
            else:
                mine.pop(key, None)
                _failed.pop(key, None)


def _whole(key):
    return bool(WHOLE.search(key)) and not RECORD.search(key)


def _doubt(key):
    """True if the last read of this key failed: here, or (see the top) in another thread."""
    if key in (_mine.__dict__.get('failed') or {}):
        return True
    at = _failed.get(key)
    return at is not None and (bool(RECORD.search(key)) or _now() - at < 3600)


def _refuse(session, real, url, kw, rows):
    """The numbers of the saves that would put a new value over a record that nobody could read."""
    out = []
    for i, c in enumerate(rows):
        if c[0] not in SAVES or len(c) < 2 or not _doubt(c[1]):
            continue
        if any(x.upper() == 'NX' for x in c[2:]) or 'NX' in [str(k).upper() for k in (kw.get('params') or {})]:
            continue                            # NX never replaces a value
        key, parts = c[1], urlsplit(url)
        try:
            r = real(session, 'POST', '%s://%s' % (parts.scheme, parts.netloc), json=['EXISTS', key],
                     headers=kw.get('headers'), timeout=kw.get('timeout') or 8)
            there = r.json().get('result') if r.status_code == 200 else None
            _count([['EXISTS', key]], len(key) + 20, len(r.content))
        except Exception:
            there = None
        if there == 0 or (there == 1 and _whole(key)):
            (_mine.__dict__.get('failed') or {}).pop(key, None)
            _failed.pop(key, None)
            continue
        print('[Redis saver] not saved: %s. Its last read failed%s, so this save could erase it.'
              % (_family(key), '' if there == 1 else ' and Redis still does not answer'))
        out.append(i)
    return out


def _refusal(url):
    import requests
    r = requests.models.Response()
    r.status_code, r.reason, r.url, r.encoding = 503, 'Not saved', url, 'utf-8'
    r.headers['Content-Type'] = 'application/json'
    r._content = json.dumps(NOT_SAVED).encode()
    r._content_consumed = True
    return r


def _guarded(session, real, method, url, args, kw):
    try:
        rows = _parts(method, url, kw)
    except Exception:
        rows = []
    if any(c[0] in SAVES for c in rows) and (_failed or _mine.__dict__.get('failed')):
        out = _refuse(session, real, url, kw, rows)
        if out and len(out) == len(rows):
            return _refusal(url)
        if out:                                 # a pipeline: send the other commands
            kw = {k: v for k, v in kw.items() if k != 'data'}
            kw['json'] = [c for i, c in enumerate(rows) if i not in out]
            r = _call(session, real, method, url, args, kw)
            try:
                d = r.json()
                if isinstance(d, list):
                    for i in out:
                        d.insert(i, NOT_SAVED)
                    r._content = json.dumps(d).encode()
            except ValueError:
                pass
            return r
    reads = any(c[0] in READS for c in rows)
    try:
        r = _call(session, real, method, url, args, kw)
    except Exception:
        if reads:
            _note(rows, lambda i: True)
        raise
    if reads and not kw.get('stream'):
        bad = lambda i: True
        if r.status_code == 200:
            bad = lambda i: False
            if len(rows) > 1 or len(r.content) < 2000:      # an error answer is short; a pipeline has one answer each
                try:
                    d = r.json()
                    if isinstance(d, list):
                        bad = lambda i: i >= len(d) or not isinstance(d[i], dict) or 'result' not in d[i]
                    elif 'result' not in d:
                        bad = lambda i: True
                except ValueError:
                    bad = lambda i: True
        _note(rows, bad)
    return r


# -- the hourly line -------------------------------------------------------------
def _caller():
    f = sys._getframe(1)
    while f:
        name = f.f_code.co_filename
        if ('site-packages' not in name and 'dist-packages' not in name and not name.startswith('<')
                and os.path.basename(name) not in ('redis_saver.py', 'search_health.py')):
            return os.path.basename(name)
        f = f.f_back
    return '?'


def _family(key):
    return re.sub(r'[0-9a-f]{8,}|\d+', '*', str(key))[:60]


def _fresh():
    return {'since': _now(), 'commands': 0, 'bytes': 0, 'saved': 0, 'keys': {}, 'files': {}}


def _count(cmds, sent, got):
    try:
        who, n = _caller(), max(1, len(cmds))
        names = {_family(c[1]) if len(c) > 1 else c[0] for c in cmds} or {'?'}
        name = names.pop() if len(names) == 1 else 'several keys'
        with _lock:
            if _use['since'] is None:
                _use.update(_fresh())
            _use['commands'] += n
            _use['bytes'] += sent + got
            k = _use['keys'].setdefault(name, [0, 0])
            k[0] += sent + got
            k[1] += n
            _use['files'][who] = _use['files'].get(who, 0) + n
            due = _now() - _use['since'] >= REPORT_SEC
            line = _line() if due else None
            if due:
                _use.update(_fresh())
        if line:
            print(line)
    except Exception:
        pass


def _saved(copy):
    with _lock:
        if _use['since'] is None:
            _use.update(_fresh())
        _use['saved'] += copy['full']


def _line():
    mb = lambda b: '%.1f MB' % (b / 1048576.0)
    keys = sorted(_use['keys'].items(), key=lambda x: -x[1][0])[:8]
    files = sorted(_use['files'].items(), key=lambda x: -x[1])[:8]
    return ('[Redis use] %d min: %d commands, %s moved, %s saved, %d copies (%s) | most data: %s | most commands: %s'
            % ((_now() - _use['since']) / 60, _use['commands'], mb(_use['bytes']), mb(_use['saved']),
               len(_copies), mb(_held[0]),
               ', '.join('%s %s/%d' % (k, mb(v[0]), v[1]) for k, v in keys),
               ', '.join('%s %d' % f for f in files)))


def install():
    """Watch requests. Call once, before the trackers load. Safe to call again."""
    if os.environ.get('REDIS_SAVER', '1') == '0':
        print('[Redis saver] off (REDIS_SAVER=0)')
        return False
    if _state['real'] is not None:
        return True
    import requests
    _state['hosts'] = _hosts()
    if not _state['hosts']:
        return False
    real = _state['real'] = requests.sessions.Session.request

    def saving_request(self, method, url, *args, **kw):
        if not _is_redis(url):
            return real(self, method, url, *args, **kw)
        if os.environ.get('REDIS_GUARD', '1') == '0':
            return _call(self, real, method, url, args, kw)
        return _guarded(self, real, method, url, args, kw)

    requests.sessions.Session.request = saving_request
    print('[Redis saver] v%s: large values are read again only when they changed' % __version__)
    return True
