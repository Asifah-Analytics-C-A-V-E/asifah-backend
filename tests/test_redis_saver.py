"""redis_saver.py against a small Redis over HTTP. Run: python3 tests/test_redis_saver.py"""
import hashlib, http.server, json, os, sys, threading
from urllib.parse import unquote

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
DB, LOG, MODE = {}, [], {'script': 'ok', 'all': 'ok'}


class Redis(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def out(self, result=None, status=200, error=None):
        b = json.dumps({'error': error} if error else {'result': result}).encode()
        LOG[-1]['bytes'] = len(b)
        self.send_response(status); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def run(self, c):
        op = c[0].upper()
        if op == 'GET': return DB.get(c[1])
        if op == 'SET': DB[c[1]] = c[2]; return 'OK'
        if op == 'MGET': return [DB.get(k) for k in c[1:]]
        if op == 'EVAL':
            v = DB.get(c[3])
            if v is not None and hashlib.sha1(v.encode('utf-8', 'surrogatepass')).hexdigest() == c[4]: return [1]
            return v
        raise ValueError(op)

    def do_GET(self):
        p = [unquote(x) for x in self.path.strip('/').split('/')]
        LOG.append({'op': p[0].upper(), 'auth': self.headers.get('Authorization')})
        if MODE['all'] != 'ok': return self.out(status=429, error='ERR max budget reached')
        self.out(self.run(p))

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        p = [unquote(x) for x in self.path.strip('/').split('/') if x]
        if p and p[0] == 'set':
            LOG.append({'op': 'SET'}); DB[p[1]] = body.decode(); return self.out('OK')
        c = json.loads(body)
        LOG.append({'op': c[0], 'auth': self.headers.get('Authorization')})
        if MODE['all'] != 'ok': return self.out(status=429, error='ERR max budget reached')
        if c[0] == 'EVAL' and MODE['script'] != 'ok': return self.out(status=400, error='ERR unknown command')
        self.out(self.run(c))


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Redis)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = 'http://127.0.0.1:%d' % srv.server_port
os.environ['UPSTASH_REDIS_URL'] = URL
os.environ['no_proxy'] = os.environ['NO_PROXY'] = '127.0.0.1'
import requests
import redis_saver as rs
assert rs.install() and rs.install()
H = {'Authorization': 'Bearer t'}
clock = [1000.0]
rs._now = lambda: clock[0]


def by_path(k): return requests.get('%s/get/%s' % (URL, k), headers=H, timeout=5)
def by_post(k): return requests.post(URL, headers=H, json=['GET', k], timeout=5)
def put(k, v): return requests.post('%s/set/%s' % (URL, k), headers=H, data=v.encode(), timeout=5)
def ops(): return [x['op'] for x in LOG]


big = json.dumps({'t': 'بيروت "quoted" \\ é 🇱🇧', 'rows': [{'n': i, 'title': 'headline %d' % i} for i in range(4000)]}, ensure_ascii=False)
n = 0
for read in (by_path, by_post):
    DB.clear(); LOG.clear(); rs._copies.clear(); rs._held[0] = 0
    DB['rhetoric:x:latest'] = big
    a, b, c = read('rhetoric:x:latest'), read('rhetoric:x:latest'), read('rhetoric:x:latest')
    assert a.json() == b.json() == c.json() == {'result': big} and b.status_code == 200 and b.ok
    assert ops() == ['GET', 'EVAL', 'EVAL'] and LOG[1]['bytes'] < 40 and LOG[1]['auth'] == 'Bearer t'
    b.raise_for_status(); assert b.text == a.text
    # another server changes it: the very next read has the new value, in one call
    DB['rhetoric:x:latest'] = big.replace('headline 7"', 'headline seven"')
    assert read('rhetoric:x:latest').json()['result'] == DB['rhetoric:x:latest'] and ops()[-1] == 'EVAL'
    assert read('rhetoric:x:latest').json()['result'] == DB['rhetoric:x:latest'] and LOG[-1]['bytes'] < 40
    # it becomes small, then it is gone
    DB['rhetoric:x:latest'] = '{"a": 1}'
    assert read('rhetoric:x:latest').json()['result'] == '{"a": 1}'
    assert read('rhetoric:x:latest').json()['result'] == '{"a": 1}' and ops()[-1] == 'GET'
    DB['rhetoric:x:latest'] = big; read('rhetoric:x:latest'); del DB['rhetoric:x:latest']
    assert read('rhetoric:x:latest').json() == {'result': None}
    n += 1

# read, change, save by two servers in turn: nothing is lost
DB['hist'] = json.dumps(['x' * 60000])
for i in range(30):
    if i % 2:                                   # the other server, straight on the database
        DB['hist'] = json.dumps(json.loads(DB['hist']) + [i])
    else:
        put('hist', json.dumps(json.loads(by_path('hist').json()['result']) + [i]))
assert json.loads(DB['hist'])[1:] == list(range(30)); n += 1

# the two shared files: no question for 60 seconds, own writes are seen at once
K = 'commodity_tracker_cache'
DB[K] = big; LOG.clear(); by_path(K)
for _ in range(20): assert by_path(K).json()['result'] == big
assert ops() == ['GET']
clock[0] += 61; by_path(K); by_path(K); assert ops() == ['GET', 'EVAL']
put(K, big + ' '); assert by_path(K).json()['result'] == big + ' '; n += 1

# small values, lists of values and other sites are untouched
LOG.clear(); DB['s'] = 'v'; by_path('s'); by_path('s'); assert ops() == ['GET', 'GET']
assert requests.post(URL, headers=H, json=['MGET', 's', K]).json()['result'][0] == 'v'; n += 1

# the script is refused: the normal read answers; after three, no more questions for 15 minutes
MODE['script'] = 'refused'; LOG.clear(); DB['rhetoric:x:latest'] = big; by_path('rhetoric:x:latest')
for _ in range(5): assert by_path('rhetoric:x:latest').json()['result'] == big
assert ops().count('EVAL') == 3 and ops().count('GET') == 6
MODE['script'] = 'ok'; clock[0] += 901; by_path('rhetoric:x:latest'); assert ops()[-1] == 'EVAL'; n += 1

# Redis refuses everything (budget reached): the caller sees the refusal, never an old copy as new
MODE['all'] = 'refused'
r = by_path('rhetoric:x:latest'); assert r.status_code == 429 and 'error' in r.json()
MODE['all'] = 'ok'; rs._errors[:] = [0, 0.0]
srv2 = 'http://127.0.0.1:9'
n += 1

# memory stays under the limit; many threads at once
rs.LIMIT = 200 * 1024
import random
noise = lambda i: ''.join(random.Random(i).choices('abcdefghijklmnopqrstuvwxyz0123456789', k=60000))
for i in range(12): DB['n:%d' % i] = noise(i); by_path('n:%d' % i)
assert rs._held[0] <= rs.LIMIT and rs._held[0] == sum(len(c['body']) for c in rs._copies.values())
rs.LIMIT = 16 << 20; bad = []
def many():
    for i in range(40):
        k = 'n:%d' % (i % 12)
        if by_path(k).json()['result'] != DB[k]: bad.append(k)
ts = [threading.Thread(target=many) for _ in range(8)]; [t.start() for t in ts]; [t.join() for t in ts]
assert not bad and rs._held[0] == sum(len(c['body']) for c in rs._copies.values()); n += 1

# the hourly line: no address, no token
line = rs._line(); assert '127.0.0.1' not in line and 'Bearer' not in line and 'test_redis_saver.py' in line; n += 1
print(line); print('all %d groups pass' % n)
