"""A read that failed is not an empty record. Run: python3 tests/test_redis_keep_history.py

A small Redis over HTTP refuses reads, as Upstash does at its budget, and then answers again. No network.
"""
import ast, glob, http.server, json, os, sys, threading, time
from datetime import datetime, timezone
from urllib.parse import unquote, urlsplit

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
DB, LOG = {}, []
MODE = {'read': 'ok', 'write': 'ok', 'exists': 'ok'}
READ = ('GET', 'MGET', 'EVAL', 'LRANGE')


class Redis(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def out(self, d, status=200):
        b = json.dumps(d).encode()
        try:
            self.send_response(status); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        except OSError:
            pass

    def one(self, c):
        op = c[0].upper(); LOG.append([op] + c[1:2])
        mode = MODE['read'] if op in READ else MODE['exists'] if op == 'EXISTS' else MODE['write']
        if mode == 'refused': return 429, {'error': 'ERR max budget reached'}
        if mode == 'error200': return 200, {'error': 'ERR'}
        if mode == 'slow': time.sleep(1.2)
        if op in ('GET',): return 200, {'result': DB.get(c[1])}
        if op == 'EVAL': return 200, {'result': DB.get(c[3])}
        if op == 'MGET': return 200, {'result': [DB.get(k) for k in c[1:]]}
        if op == 'EXISTS': return 200, {'result': int(c[1] in DB)}
        if op == 'SETEX': DB[c[1]] = c[3]; return 200, {'result': 'OK'}
        if op == 'SET':
            if 'NX' in c[3:] and c[1] in DB: return 200, {'result': None}
            DB[c[1]] = c[2]; return 200, {'result': 'OK'}
        if op == 'LPUSH': DB[c[1]] = json.dumps([c[2]] + json.loads(DB.get(c[1], '[]'))); return 200, {'result': 1}
        return 400, {'error': 'ERR unknown ' + op}

    def do_GET(self):
        st, d = self.one([unquote(x) for x in urlsplit(self.path).path.strip('/').split('/')]); self.out(d, st)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode()
        path = [unquote(x) for x in urlsplit(self.path).path.strip('/').split('/') if x]
        if path == ['pipeline']:
            return self.out([self.one([str(x) for x in c])[1] for c in json.loads(body)])
        st, d = self.one(path + [body] if path else [str(x) for x in json.loads(body)]); self.out(d, st)


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Redis)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = 'http://127.0.0.1:%d' % srv.server_port
os.environ['UPSTASH_REDIS_URL'] = URL
os.environ['no_proxy'] = os.environ['NO_PROXY'] = '127.0.0.1'
import requests
import redis_saver as rs
assert rs.install()
H, n = {'Authorization': 'Bearer t'}, 0
clock = [1000.0]
rs._now = lambda: clock[0]


def cmd(*c, **k): return requests.post(URL, headers=H, json=list(c), timeout=k.get('timeout', 5))
def ok(r): return r.status_code == 200 and r.json().get('result') == 'OK'
def fresh():
    DB.clear(); LOG.clear(); rs._failed.clear(); rs._mine.__dict__.clear(); rs._copies.clear(); rs._held[0] = 0
    MODE.update(read='ok', write='ok', exists='ok')
def in_thread(f):
    out = []; t = threading.Thread(target=lambda: out.append(f())); t.start(); t.join(); return out[0]


def tracker(days=1, get='path', put='body', key='rhetoric:x:history:daily', timeout=5):
    """What the trackers do: read, `or {}`, add today, save."""
    try:
        r = requests.get('%s/get/%s' % (URL, key), headers=H, timeout=timeout) if get == 'path' else cmd('GET', key, timeout=timeout)
        raw = r.json().get('result')
    except Exception:
        raw = None
    h = json.loads(raw) if raw else {}
    h['today'] = days; v = json.dumps(h)
    if put == 'body': r = requests.post('%s/set/%s' % (URL, key), headers=H, data=v, params={'EX': 99}, timeout=5)
    elif put == 'setex': r = requests.post('%s/setex/%s/99' % (URL, key), headers=H, data=v, timeout=5)
    else: r = cmd('SET', key, v, 'EX', 99)
    return ok(r)


NINETY = json.dumps({'day%02d' % i: i for i in range(90)})
KEY = 'rhetoric:x:history:daily'

# 1. every way a read fails, every way of asking: 90 days stay, and the next good scan adds to them
for how in ('refused', 'error200', 'slow'):
    for get in ('path', 'json'):
        for put in ('body', 'json'):
            fresh(); DB[KEY] = NINETY; MODE['read'] = how
            assert tracker(get=get, put=put, timeout=0.3 if how == 'slow' else 5) is False and DB[KEY] == NINETY, (how, get, put)
            assert not any(x[0] == 'SET' for x in LOG)
            MODE['read'] = 'ok'
            assert tracker(2, get, put) and len(json.loads(DB[KEY])) == 91
n += 1

# 2. without the guard the same scan erases them (so this test can fail)
fresh(); DB[KEY] = NINETY; MODE['read'] = 'refused'; os.environ['REDIS_GUARD'] = '0'
assert tracker() and len(json.loads(DB[KEY])) == 1; del os.environ['REDIS_GUARD']; n += 1

# 3. a new record can still begin: an empty answer is empty, and after a failed read Redis is asked
fresh(); assert tracker() and 'EXISTS' not in [x[0] for x in LOG]
fresh(); MODE['read'] = 'refused'; assert tracker() and KEY in DB; n += 1

# 4. Redis answers nothing at all: nothing is saved
fresh(); DB[KEY] = NINETY; MODE.update(read='refused', exists='refused'); assert not tracker() and DB[KEY] == NINETY; n += 1

# 5. the latest scan and page caches are whole values: saved as soon as Redis answers
fresh()
for k in ('rhetoric:x:latest', 'commodity_tracker_cache', 'threat:iran', 'rhetoric:me:regional_bluf'):
    DB[k] = '{}'; MODE['read'] = 'refused'; assert tracker(key=k) and 'today' in DB[k], k
for k in ('rhetoric:x:history', 'gpi:snapshot:latest_history', 'threat_matrix_v3:previous_levels', 'some:new:name', 'gpi:countries:day:2026-12-30'):
    DB[k] = NINETY; assert not tracker(key=k) and DB[k] == NINETY, k
n += 1

# 6. a failed MGET, and a pipeline: only the save in doubt is left out
fresh(); DB[KEY] = NINETY; MODE['read'] = 'refused'; cmd('MGET', KEY, 'b:history'); MODE['read'] = 'ok'
r = requests.post(URL + '/pipeline', headers=H, data=json.dumps([['LPUSH', 'l:history', 'a'], ['SET', KEY, '{}'], ['SET', 'c', '1']]), timeout=5).json()
assert [('result' in x) for x in r] == [True, False, True] and DB[KEY] == NINETY and DB['c'] == '1' and 'l:history' in DB
assert ok(cmd('SET', 'b:history', '1')); n += 1

# 7. another thread: a record loaded there stays safe until a read succeeds; an unknown name for an hour
fresh(); DB[KEY] = NINETY; DB['odd:name'] = '1'; MODE['read'] = 'refused'; cmd('GET', KEY); cmd('GET', 'odd:name'); MODE['read'] = 'ok'
save = lambda k: lambda: ok(cmd('SET', k, '{}'))
assert not in_thread(save(KEY)) and not in_thread(save('odd:name')); clock[0] += 3601
assert not in_thread(save(KEY)) and in_thread(save('odd:name'))
in_thread(lambda: cmd('GET', KEY)); assert in_thread(save(KEY)); n += 1

# 8. NX never replaces a value, so it is sent; a normal day costs no extra command
fresh(); DB[KEY] = NINETY; MODE['read'] = 'refused'; cmd('GET', KEY); MODE['read'] = 'ok'
assert cmd('SET', KEY, '{}', 'NX').json() == {'result': None} and DB[KEY] == NINETY
fresh(); DB[KEY] = NINETY; tracker(); assert [x[0] for x in LOG] == ['GET', 'SET']; n += 1

# 9. the trackers' own code: every function here that reads a history and saves it again
ran = []
NAMES = ('_save_daily_snapshot', '_append_history', '_save_history', '_update_history', '_append_to_history')
for path in sorted(glob.glob(os.path.join(HERE, 'rhetoric_tracker*.py'))):
    src = open(path, encoding='utf-8').read(); tree = ast.parse(src)
    fns = {f.name: f for f in tree.body if isinstance(f, ast.FunctionDef)}
    name = next((x for x in NAMES if x in fns), None)
    if not name or not any(x in fns for x in ('_redis_get', 'redis_get')): continue
    env = {'__name__': 't', 'json': json, 'requests': requests, 'os': os, 'time': time, 'datetime': datetime, 'timezone': timezone,
           '_init_redis': lambda: None, 'quote': lambda x, safe='': x}
    for node in tree.body:                      # its constants, then its helpers
        if isinstance(node, ast.Assign) or (isinstance(node, ast.FunctionDef) and node.name in (name, '_redis_get', '_redis_set', 'redis_get', 'redis_set', '_redis_headers', '_redis_available')):
            try: exec(compile(ast.Module([node], []), path, 'exec'), env)
            except Exception: pass
    for v in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_REST_URL', 'REDIS_URL', 'UPSTASH_URL', '_REDIS_URL'): env[v] = URL
    for v in ('UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_TOKEN', 'REDIS_TOKEN', 'UPSTASH_TOKEN', '_REDIS_TOKEN'): env[v] = 't'
    fresh(); arg = {'rhetoric_score': 5, 'theatre_level': 3, 'actors': {}}
    def go():
        try: env[name](*[arg] * len([a for a in fns[name].args.args][:1]))
        except Exception as e: return repr(e)
    err = go(); keys = [k for k in DB]
    if err or not keys: continue
    k = keys[0]; before = DB[k]
    try: d = json.loads(before)
    except ValueError: continue
    if isinstance(d, dict) and isinstance(d.get('snapshots'), dict):
        d['snapshots'].update({'2026-0%d-%02d' % (m, i): {} for m in (7, 8) for i in range(1, 29)}); before = DB[k] = json.dumps(d)
    MODE['read'] = 'refused'; go(); assert DB[k] == before, (path, name)
    MODE['read'] = 'ok'; ran.append(os.path.basename(path) + ':' + name)
print('real code:', ', '.join(ran) or 'none with a simple history function on this server'); n += 1
if os.path.exists(os.path.join(HERE, 'lebanon_stability.py')): assert 'rhetoric_tracker.py:_save_daily_snapshot' in ran

print('all %d groups pass' % n)
