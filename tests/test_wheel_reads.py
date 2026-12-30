"""One panel reads each key once, and shows the same as with single reads.
Run: python3 tests/test_wheel_reads.py [path of an older spoke_wheel_reader.py to compare with]"""
import fnmatch, importlib.util, json, os, random, sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.environ.setdefault('UPSTASH_REDIS_URL', 'https://redis.example'); os.environ.setdefault('UPSTASH_REDIS_TOKEN', 't')
NOW = datetime(2026, 12, 30, 18, tzinfo=timezone.utc)


class Clock(datetime):
    @classmethod
    def now(cls, tz=None): return NOW


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    m.datetime = Clock
    return m


def database(m, seed=7):
    rnd, db = random.Random(seed), {}
    hubs = sorted(m.HUB_REGISTRY)
    pairs = [(h, c) for h in hubs for c in m.HUB_REGISTRY[h].get('node_classes', {})]
    ts = lambda: (NOW - timedelta(hours=rnd.choice([1, 5, 11, 40]))).isoformat()
    for h, c in pairs:
        if rnd.random() < .7:
            db['spoke:%s:%s' % (h, c)] = json.dumps({'level': rnd.randint(0, 5), 'ts': ts(), 'top_signal': rnd.choice(['', '%s and %s talk (Reuters)' % (h, c)]), 'lean': 'pressure'})
    for c in sorted({c for _, c in pairs}):
        if rnd.random() < .8:
            fp = {'level': rnd.randint(0, 5), 'ts': ts(), 'country': c}
            for h in rnd.sample(hubs, 3): fp['%s_spoke' % h] = {'level': rnd.randint(0, 5), 'top_signal': 'x %s' % h}
            db['crosstheater:%s:fingerprint' % c] = json.dumps(fp)
        db['rhetoric:%s:latest' % c] = json.dumps({'actors': {h: {'name': h, 'top_articles': [{'title': '%s warns %s - AP' % (h.title(), c.title())}]} for h in hubs[:6]}})
    db['rhetoric:crosstheater:fingerprints'] = json.dumps({c: {'level': 2, 'ts': ts()} for _, c in pairs[:40]})
    return db


def fake(m, db, mget=True):
    seen = []
    def cmd(args, timeout=8):
        seen.append(args); op = args[0]
        if op == 'PING': return 'PONG'
        if op == 'GET': return db.get(args[1])
        if op == 'MGET': return [db.get(k) for k in args[1:]] if mget else None
        if op == 'SCAN': return ['0', [k for k in db if fnmatch.fnmatch(k, args[3])]]
        raise ValueError(op)
    m._redis_cmd = cmd
    return seen


def panels(m):
    hubs = [h['hub'] for h in m.discover_hubs()]
    world = m.build_convergence_panel(resident_hubs=hubs, local_countries=[], region='global')
    m._latest_cache.clear()
    region = m.build_convergence_panel(['iran'], ['lebanon', 'yemen', 'iraq', 'syria', 'egypt', 'libya', 'kuwait'], {'iran': ['bahrain']}, region='me')
    return json.dumps([world, region], sort_keys=True, default=str)


new = load(os.path.join(HERE, 'spoke_wheel_reader.py'), 'new_reader')
db = database(new)
log = fake(new, db); text = panels(new); n_new = len(log)
keys = [a[1] for a in log if a[0] == 'GET']
assert n_new < 250, n_new
assert getattr(new._once, 'memo', None) is None                       # nothing is kept after a call
db2 = dict(db); k = next(x for x in db if x.startswith('spoke:iran:'))
db2[k] = json.dumps({'level': 5, 'ts': NOW.isoformat(), 'top_signal': 'new'}); fake(new, db2)
assert any(s['level'] == 5 and s['top_signal'] == 'new' for s in new.read_wheel('iran')['spokes'])      # a change shows in the next call
new._latest_cache.clear()
if hasattr(new, '_event_lines'): new._event_lines.update(at=0, lines={})
fake(new, db, mget=False); assert panels(new) == text                 # a refused MGET: single reads, same panel
print('new: %d commands for one world panel and one regional panel' % n_new)
if len(sys.argv) > 1:
    old = load(sys.argv[1], 'old_reader'); log = fake(old, db)
    assert panels(old) == text, 'the panels differ'
    print('old: %d commands, the same panels' % len(log))
print('pass')
