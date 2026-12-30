"""
redis_saver.py -- Asifah Analytics -- SHARED MODULE (the same file on all five backends)
v1.0.0 -- 30 December 2026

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

__version__ = '1.0.0'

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

_now = time.time
_lock = threading.Lock()
_copies = OrderedDict()         # key -> {'sha', 'body' (compressed), 'at'}
_held = [0]
_errors = [0, 0.0]              # script errors in a row, no questions before this time
_use = {'since': None}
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
        return _call(self, real, method, url, args, kw)

    requests.sessions.Session.request = saving_request
    print('[Redis saver] v%s: large values are read again only when they changed' % __version__)
    return True
