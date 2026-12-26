"""Lebanon on the Middle East backend: routes, history, one refresh at a time, read-only old service.
Runs without Flask or the network: both are stood in for."""
import contextlib
import importlib
import io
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


BOND_PAGE = '''<html><script>var x = "Letzter Kurs 99,99 %";</script><h1>Libanon Staatsanleihe</h1><span>ISIN: XS1586230309</span>
<div><b>24,68</b><i>%</i> -0,76<i>%</i> Letzter Kurs <span>23.12.26</span> Stuttgart</div>
<table><tr><td>B&ouml;rsenplatz</td><td>Stuttgart</td></tr><tr><td>Letzter Kurs</td><td><span>24,68&nbsp;%</span></td></tr>
<tr><td>Performance</td><td>-0,76 <span>%</span></td></tr><tr><td>Kurszeit</td><td><span>23.12.26</span></td></tr>
<tr><td>Vortageskurs</td><td>24,87 %</td></tr></table></html>'''
bond = {'page': BOND_PAGE, 'status': 200, 'refused': ()}
OTHER_BONDS = {'195081': ('US922646AS37', '46,34'), 'a282bz': ('US040114HU71', '70,20'), 'a3l7k7': ('XS2966241445', '93,87')}


def fake_get(url, *a, **k):
    if 'wallstreet-online' in url:
        page, status = bond['page'], bond['status']
        for wkn, (isin, cents) in OTHER_BONDS.items():
            if wkn in url:
                page = BOND_PAGE.replace('XS1586230309', isin).replace('24,68', cents)
                status = 403 if wkn in bond['refused'] else status
        return Resp(status=status, content=page.encode())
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
    RHETORIC_CACHE_KEY='rhetoric:lebanon:latest', register_rhetoric_endpoints=lambda app: app.route('/api/rhetoric/lebanon')(lambda: {'ok': 1}))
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
    history[(NOW - timedelta(days=i)).date().isoformat()] = {'currency_rate': 89000 + i, 'bond_yield': 44, 'stability_score': 0}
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
m.update_lebanon_history({'usd_to_lbp': 1}, {})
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
check('gold: history survives a day with no price', m.update_lebanon_history({}, {}, g) == 90)

# ── the score is gone, and nothing that only fed it is left ─────────────
app.ask('/scan-lebanon-stability')
body = json.loads(store[m.REDIS_CACHE_KEY])
check('no score in the answer, and every card still has its data',
      'stability' not in body and 'activity_score' not in body['hezbollah']
      and {'currency', 'bonds', 'hezbollah', 'gold_reserves', 'security_situation', 'government'} <= set(body))
check('president and election counts still there',
      body['government']['days_with_president'] > 700 and body['government']['days_until_election'] > 0)
check('trends: currency, gold and bond price; old days keep a gap, not a zero',
      set(trends['trends']) == {'dates', 'currency', 'bond_price', 'gold_price', 'gold_value'}
      and trends['trends']['bond_price'][-1] == 24.68 and trends['trends']['bond_price'][0] is None)



def refresh_log():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        m._refresh_now()
    return out.getvalue()


log = refresh_log()
check('a refresh runs to its end: "Refresh complete", never "Refresh failed"',
      'Refresh complete' in log and 'Refresh failed' not in log and 'bond 24.68 cents on 2026-12-23' in log)
keep, bond['status'] = store.pop(m.REDIS_CACHE_KEY), 403
log = refresh_log()
check('also when no bond price was ever read', 'Refresh complete' in log and 'bond price not available' in log)
store[m.REDIS_CACHE_KEY], bond['status'] = keep, 200

# ── bond: live and dated, then last good and dated, never a typed-in price ──
b = m.scrape_lebanon_bonds()
check('bond: live price in cents, with its date, exchange and which bond',
      (b['eurobond_price_cents'], b['price_date'], b['exchange'], b['last_good'], b['bond_name'])
      == (24.68, '2026-12-23', 'Stuttgart', False, '7.25% due March 2037'))
check('bond: no yield and no typed-in 28.5', 'yield' not in b and '28.5' not in json.dumps(b))
at = lambda h: datetime(2026, 12, 28, h, 0)
today = BOND_PAGE.replace('<td><span>23.12.26', '<td><span>15:40:12')
check('bond: a clock time means today', m._parse_eurobond_page(today, at(16))[1] == '2026-12-28')
check('bond: a clock time later than now means the evening before', m._parse_eurobond_page(today, at(1))[1] == '2026-12-27')
check('bond: another bond\'s page, a missing price and a silly price are refused',
      m._parse_eurobond_page(BOND_PAGE.replace('XS1586230309', 'XS0'), at(9)) is None
      and m._parse_eurobond_page(BOND_PAGE.replace('24,68&nbsp;%', '-'), at(9)) is None
      and m._parse_eurobond_page(BOND_PAGE.replace('24,68&nbsp;', '0,00&nbsp;'), at(9)) is None)
bond['status'] = 403
b = m.scrape_lebanon_bonds()
check('bond: site refuses, last good price kept with its date and marked',
      (b['eurobond_price_cents'], b['price_date'], b['last_good']) == (24.68, '2026-12-23', True))
p = json.loads(store[m.REDIS_CACHE_KEY])
p['bonds'] = {'eurobond_price_cents': 28.5, 'yield': 45.0}
store[m.REDIS_CACHE_KEY] = json.dumps(p)
b = m.scrape_lebanon_bonds()
check('bond: the old typed-in 28.5 is never reused', 'eurobond_price_cents' not in b and b['days_in_default'] > 2400)
bond['status'] = 200

# ── the other defaulters: same rules, each bond named and dated ─────────────
rows = lambda b: [(x['country'], x.get('price'), x.get('price_date'), x.get('last_good')) for x in b['comparisons']]
app.ask('/scan-lebanon-stability')
m._refresh_now()
b = json.loads(store[m.REDIS_CACHE_KEY])['bonds']
check('others: three live, dated prices, and none of the typed-in 8, 35 and 50',
      rows(b) == [('Venezuela', 46.34, '2026-12-23', False), ('Argentina', 70.2, '2026-12-23', False),
                  ('Sri Lanka', 93.87, '2026-12-23', False)])
check('others: every bond is named, and no page address is sent to the site',
      all(x['bond_name'] and x['isin'] and x['history'] and 'page' not in x for x in b['comparisons']))
bond['refused'] = ('a282bz',)
b = m.scrape_lebanon_bonds()
check('others: one refused page keeps its last good price and does not touch the rest',
      rows(b)[1] == ('Argentina', 70.2, '2026-12-23', True) and rows(b)[0][3] is False and b['last_good'] is False)
keep = store.pop(m.REDIS_CACHE_KEY)
b = m.scrape_lebanon_bonds()
check('others: refused with nothing saved means no price at all',
      rows(b)[1] == ('Argentina', None, None, None) and rows(b)[2][1] == 93.87)
store[m.REDIS_CACHE_KEY], bond['refused'] = keep, ()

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
