"""Lebanon on the Middle East backend: routes, history, one refresh at a time, read-only old service.
Runs without Flask or the network: both are stood in for."""
import importlib
import json
import os
import sys
import types
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ── stand-ins ───────────────────────────────────────────────────────────
request = types.SimpleNamespace(args={}, method='GET')


class FakeFlask:
    def __init__(self, name='x'):
        self.routes = {}

    def route(self, path, methods=None):
        def add(fn):
            assert path not in self.routes, 'route registered twice: ' + path
            assert fn.__name__ not in [f.__name__ for f in self.routes.values()], 'name twice: ' + fn.__name__
            self.routes[path] = fn
            return fn
        return add

    def ask(self, path, method='GET', **args):
        request.args, request.method = {k: str(v) for k, v in args.items()}, method
        out = self.routes[path]()
        body, status = out if isinstance(out, tuple) else (out, 200)
        return status, json.loads(json.dumps(body))


sys.modules['flask'] = types.SimpleNamespace(
    Flask=FakeFlask, request=request, jsonify=lambda d: d, make_response=lambda d, s=200: d)
sys.modules['flask_cors'] = types.SimpleNamespace(CORS=lambda app, **k: None)

store, redis_up, started = {}, [True], []


class Resp:
    def __init__(self, body=None, status=200, content=b''):
        self.body, self.status_code, self.ok, self.content = body, status, status == 200, content

    def json(self):
        return self.body


NOW = datetime.now(timezone.utc)
RSS = ('<rss><channel>' + ''.join(
    '<item><title>%s</title><link>https://x/%d</link><pubDate>%s</pubDate></item>'
    % (t, i, (NOW - timedelta(days=1)).strftime('%a, %d %b %Y %H:%M:%S GMT'))
    for i, t in enumerate(['Israeli strike hits Hezbollah weapons depot in southern Lebanon',
                           'IDF remains in southern Lebanon buffer zone with ongoing strikes',
                           'UNIFIL withdrawal begins', 'Hezbollah leader Naim Qassem speech'])) + '</channel></rss>').encode()


def fake_get(url, *a, **k):
    if 'exchangerate' in url:
        return Resp({'rates': {'LBP': 89500}, 'time_last_update_utc': 'x'})
    if 'news.google.com' in url:
        return Resp(content=RSS)
    if '/get/' in url:
        return Resp({'result': store.get(url.split('/get/')[1])})
    return Resp({}, 404)


def fake_post(url, headers=None, json=None, timeout=None, **k):
    if not redis_up[0]:
        raise ConnectionError('redis down')
    op, key = json[0], json[1]
    if op == 'GET':
        return Resp({'result': store.get(key)})
    if op == 'DEL':
        store.pop(key, None)
        return Resp({'result': 1})
    if 'NX' in json and key in store:
        return Resp({'result': None})
    store[key] = json[2]
    return Resp({'result': 'OK'})


import requests
requests.get, requests.post = fake_get, fake_post
sys.modules['telegram_signals'] = types.SimpleNamespace(fetch_telegram_signals=lambda hours_back=48: [])
tracker = types.SimpleNamespace(
    RHETORIC_CACHE_KEY='rhetoric:lebanon:latest', cache_get=lambda k: {'theatre_escalation_level': 4},
    register_rhetoric_endpoints=lambda app: app.route('/api/rhetoric/lebanon')(lambda: {'ok': 1}))
sys.modules['rhetoric_tracker'] = tracker
gold = {'spark': {'price': 3637.0, 'price_date': '2026-12-24'}}
sys.modules['commodity_tracker'] = types.SimpleNamespace(_fetch_yahoo_sparkline=lambda t: gold['spark'])
os.environ.update(UPSTASH_REDIS_URL='https://redis', UPSTASH_REDIS_TOKEN='t')
os.environ.pop('RENDER_SERVICE_NAME', None)


def load(service=None):
    os.environ.pop('RENDER_SERVICE_NAME', None)
    if service:
        os.environ['RENDER_SERVICE_NAME'] = service
    sys.modules.pop('lebanon_stability', None)
    mod = importlib.import_module('lebanon_stability')
    mod.time = types.SimpleNamespace(sleep=lambda s: None, time=__import__('time').time)
    mod.threading = types.SimpleNamespace(Thread=lambda target, **k: types.SimpleNamespace(
        start=lambda: started.append(target.__name__)))
    return mod


passed = 0


def check(name, ok):
    global passed
    print(('PASS ' if ok else 'FAIL ') + name)
    assert ok, name
    passed += 1


def saved_minutes_ago(m, minutes):
    p = json.loads(store[m.REDIS_CACHE_KEY])
    p['last_updated'] = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()
    store[m.REDIS_CACHE_KEY] = json.dumps(p)


# ── on the Middle East backend ──────────────────────────────────────────
m = load('asifah-backend')
check('no second Flask app on the Middle East backend', not hasattr(m, 'app'))
app = FakeFlask()
m.register_lebanon_stability_endpoints(app)
check('two routes, one background loop',
      set(app.routes) == {'/scan-lebanon-stability', '/api/lebanon-trends'} and started == ['_background_loop'])

started.clear()
status, body = app.ask('/scan-lebanon-stability')
check('nothing saved: answers at once and starts the full read',
      status == 200 and body['success'] and started == ['_refresh_now'])

m._refresh_now()
status, body = app.ask('/scan-lebanon-stability')
check('after a refresh: saved answer with the security scan',
      body['from_cache'] and body['security_situation']['total_articles_scanned'] > 0)
check('lock released', m.REDIS_REFRESH_LOCK not in store)

history = json.loads(store[m.REDIS_HISTORY_KEY])
for i in range(1, 95):
    history[(NOW - timedelta(days=i)).date().isoformat()] = {'currency_rate': 89000 + i, 'bond_yield': 44}
store[m.REDIS_HISTORY_KEY] = json.dumps(history)
m._refresh_now()
m._refresh_now()
_, trends = app.ask('/api/lebanon-trends', days=30)
check('trend history survives refreshes (the old bug)',
      trends['success'] and trends['days_collected'] == 30 and trends['trends']['currency'][-1] == 89500)
check('history stops at 90 days', len(json.loads(store[m.REDIS_HISTORY_KEY])) == 90)

started.clear()
saved_minutes_ago(m, 10)
app.ask('/scan-lebanon-stability')
check('fresh data: no refresh', started == [])
saved_minutes_ago(m, 45)
app.ask('/scan-lebanon-stability', method='HEAD')
check('an uptime check (HEAD) never starts a refresh', started == [])
app.ask('/scan-lebanon-stability')
check('a visit to 45-minute-old data starts one', started == ['_refresh_now'])
saved_minutes_ago(m, 3000)
status, body = app.ask('/scan-lebanon-stability')
check('very old data is still served, not scanned while the visitor waits', body['cache_age_minutes'] >= 2999)

store[m.REDIS_REFRESH_LOCK] = '1'
before = store[m.REDIS_CACHE_KEY]
m._refresh_now()
check('a second server does not refresh at the same time',
      store[m.REDIS_CACHE_KEY] == before and m.REDIS_REFRESH_LOCK in store)
del store[m.REDIS_REFRESH_LOCK]

keep = store[m.REDIS_HISTORY_KEY]
redis_up[0] = False
m._refresh_now()
m.update_lebanon_history({'usd_to_lbp': 1}, {}, {}, 5)
redis_up[0] = True
check('Redis down: history is left alone', store[m.REDIS_HISTORY_KEY] == keep)

# ── gold: live and dated, then last good and dated, never a typed-in price ──
g = m.calculate_lebanon_gold_reserves()
check('gold: live price with its date', (g['price_per_oz'], g['price_date'], g['display_value'], g['last_good'])
      == (3637.0, '2026-12-24', '$33.5B', False))
gold['spark'] = None
g = m.calculate_lebanon_gold_reserves()
check('gold: price unreadable, last good one with its date', (g['price_per_oz'], g['price_date'], g['last_good'])
      == (3637.0, '2026-12-24', True))
p = json.loads(store[m.REDIS_CACHE_KEY])
p['gold_reserves'] = {'price_per_oz': 2750, 'estimated': True}
store[m.REDIS_CACHE_KEY] = json.dumps(p)
g = m.calculate_lebanon_gold_reserves()
check('gold: an old typed-in price is never reused', 'price_per_oz' not in g and 'display_value' not in g)
check('gold: history survives a day with no price', m.update_lebanon_history({}, {}, {}, 1, g) == 90)

# ── humanitarian and events: their cache works, and new figures show at once ──
for name in ('lebanon_humanitarian', 'lebanon_events'):
    sys.modules.pop(name, None)
import lebanon_humanitarian as h
import lebanon_events as e
h.register_humanitarian_endpoints(app)
e.register_events_endpoints(app)
check('all routes sit together with no name clash', len(app.routes) == 6)
fetches = []
h.fetch_dtm_displacement = lambda: fetches.append(1)
h.fetch_reliefweb_updates = lambda: None
app.ask('/api/lebanon/humanitarian')
_, body = app.ask('/api/lebanon/humanitarian')
check('humanitarian cache is used', body['from_cache'] and len(fetches) == 1)
h.STATIC_HUMANITARIAN['last_manual_update'] = '2099-01-01'
_, body = app.ask('/api/lebanon/humanitarian')
check('newly typed figures skip the cache', not body['from_cache'] and body['last_manual_update'] == '2099-01-01')

# ── on the old service ──────────────────────────────────────────────────
started.clear()
old = load('lebanon-stability-backend')
check('old service still has an app with every route',
      {'/scan-lebanon-stability', '/api/lebanon-trends', '/api/lebanon/humanitarian', '/api/lebanon/events',
       '/api/rhetoric/lebanon', '/'} <= set(old.app.routes))
check('old service turns the tracker scan off', os.environ.get('RHETORIC_SCAN_DISABLED') == '1')
started.clear()
saved_minutes_ago(old, 45)
before = dict(store)
status, body = old.app.ask('/scan-lebanon-stability', refresh='true')
old._refresh_now()
check('old service answers from the saved data and never refreshes',
      status == 200 and body['success'] and started == [] and store == before)
print('%d checks passed' % passed)
