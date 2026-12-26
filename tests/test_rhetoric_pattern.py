# Tests for rhetoric_pattern.py. Run: python3 -I tests/test_rhetoric_pattern.py
# (flask is stubbed if missing; no network, no Redis: an in-memory store stands in.)
import sys, json
from datetime import datetime, timezone, timedelta
import os
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rhetoric_pattern as RP

NOW = datetime(2026, 12, 24, 21, 0, tzinfo=timezone.utc)
class Store:
    def __init__(self): self.d = {}
    def ok(self): return True
    def get(self, k): return json.loads(self.d[k]) if k in self.d else None
    def set(self, k, v, ttl): self.d[k] = json.dumps(v)

def art(title, hours_ago, desc='', source=None, url=None):
    return {'title': title, 'description': desc, 'published': (NOW - timedelta(hours=hours_ago)).isoformat(),
            'source': source or 'x', 'url': url or 'https://x/%d' % abs(hash(title + str(hours_ago)))}

def seed(store, actor, target, days, per_week, sev=2, coord=0):
    """A baseline record: `days` covered days before this week with per_week statements."""
    rec = {'v': 1, 'days': {}, 'covered': []}
    for i in range(8, 8 + days):
        rec['covered'].append((NOW - timedelta(days=i)).strftime('%Y-%m-%d'))
    k = 0
    total = round(per_week * days / 7)
    for j in range(total):
        d = (NOW - timedelta(days=8 + (j * days) // max(total, 1))).strftime('%Y-%m-%d')
        rec['days'].setdefault(d, []).append(['seed%d' % j, sev, coord, ['seedtok%d' % j, 'other%d' % j]])
    store.d['%s%s:%s' % (RP.KEY_PREFIX, actor, target)] = json.dumps(rec)

def show(name, r):
    print('--', name, '| flag=%s lift=%s count=%s violent=%s coord=%s copies=%s tests=%s base=%s' % (
        r['flag'], r['lift'], r['count'], r.get('violent'), r.get('coordinated'), r.get('copies'), r.get('tests'),
        (r.get('baseline') or {}).get('per_week')))
    print('   page:', r['page_line'])

ok = True
def check(cond, msg):
    global ok
    print('   [%s] %s' % ('PASS' if cond else 'FAIL', msg)); ok = ok and cond

# 1. Rising Houthi threats against Saudi Arabia, baseline ~1 a week
s = Store(); seed(s, 'houthis', 'saudi_arabia', 20, 1.0)
arts = [art('Houthis threaten to strike Riyadh airport if Saudi raids continue - Reuters', 10),
        art('Houthi leader warns Saudi oil facilities are legitimate targets - AFP', 30),
        art('Yahya Saree: Saudi Arabia will pay a heavy price for the massacres in Sanaa - AP', 60),
        art('Houthis vow to retaliate against Saudi Arabia over Ras Issa port attack - Al Jazeera', 90),
        art('Ansar Allah warns Saudi-led coalition of grave consequences - The National', 120)]
r = RP.read(arts, 'houthis', 'saudi_arabia', ally='iran', now=NOW, store=s); show('rising Houthi threats', r)
check(r['flag'] == 'pattern' and r['lift'] == 3, 'pattern, lift L3')

# 2. One threat carried by ten outlets
s = Store(); seed(s, 'houthis', 'saudi_arabia', 20, 1.0)
heads = ['Houthis threaten to strike Saudi oil facilities',
         "Yemen's Houthis threaten to strike Saudi Arabia's oil facilities",
         'Houthi rebels threaten to strike Saudi oil sites',
         'Houthis threaten Saudi oil facilities with new strikes',
         'Iran-backed Houthis threaten to strike Saudi oil facilities',
         "Houthis threaten to target Saudi Arabia's oil facilities",
         'Houthis threaten strikes on Saudi oil facilities',
         'Yemen Houthis threaten to hit Saudi oil facilities',
         'Houthi group threatens to strike Saudi oil facilities',
         'Houthis threaten to strike Saudi oil facilities, Aramco']
outs = ['Reuters', 'AFP', 'AP', 'BBC', 'Al Jazeera', 'CNN', 'Al Arabiya', 'The National', 'Bloomberg', 'DW']
arts = [art('%s - %s' % (h, o), 5 + i) for i, (h, o) in enumerate(zip(heads, outs))]
r = RP.read(arts, 'houthis', 'saudi_arabia', now=NOW, store=s); show('one threat, ten outlets', r)
check(r['count'] == 1 and r['copies'] == 10 and r['flag'] == 'watch' and r['lift'] == 0, 'one statement, watch, no lift')

# 3. Coordinated Iran-Houthi wording
s = Store(); seed(s, 'houthis', 'saudi_arabia', 20, 1.0)
arts = [art('IRGC warns Saudi Arabia its oil facilities will be targeted if it joins US aggression - Tasnim', 50),
        art('Houthis warn Saudi Arabia its oil facilities will be targeted if it joins US aggression - Reuters', 30),
        art('Houthis say they will strike Riyadh in coordination with the axis of resistance - AFP', 20),
        art('Houthis threaten Saudi ports after Iranian warning - AP', 70),
        art('Saree: Jeddah and Yanbu refineries will be hit next - Al Masirah', 100)]
r = RP.read(arts, 'houthis', 'saudi_arabia', ally='iran', now=NOW, store=s); show('coordinated with Iran', r)
check(r['coordinated'] >= 2, 'two coordinated statements')
check(r['flag'] == 'pattern' and r['lift'] == 3, 'pattern (frequency + coordination)')
ir = RP.read(arts, 'iran', 'saudi_arabia', now=NOW, store=Store())
check(ir['count'] == 1, "Iran's own statement found once; 'Iranian warning' inside a Houthi headline is not Iran speaking")

# 4. No history
s = Store()
arts = [art('Houthis threaten to strike Riyadh airport - Reuters', 10),
        art('Houthi leader warns Saudi oil sites are legitimate targets - AFP', 30),
        art('Yahya Saree: Saudi Arabia will pay a heavy price - AP', 60),
        art('Houthis vow to retaliate against Saudi Arabia - Al Jazeera', 90)]
r = RP.read(arts, 'houthis', 'saudi_arabia', now=NOW, store=s); show('no history', r)
check(r['flag'] == 'watch' and r['lift'] == 0 and 'not have enough history' in r['page_line'], 'watch, says not enough history')
r2 = RP.read(arts, 'houthis', 'saudi_arabia', now=NOW, store=s)
check(r2['baseline']['statements'] == 0, 'this week is not counted in its own baseline')
rec = s.get(RP.KEY_PREFIX + 'houthis:saudi_arabia')
check(sum(len(v) for v in rec['days'].values()) == 4, 'a second scan of the same week stores each statement once (%d)' % sum(len(v) for v in rec['days'].values()))
r3 = RP.read(arts, 'houthis', 'saudi_arabia', now=NOW, store=None)
check('cannot read the history' in RP.read(arts, 'houthis', 'saudi_arabia', now=NOW, store=type('N', (), {'ok': lambda self: False})())['page_line'], 'no Redis: says it cannot read history')

# 5. Old statement
s = Store(); seed(s, 'houthis', 'saudi_arabia', 20, 0.5)
arts = [art('Houthis threaten to strike Riyadh airport - Reuters', 24 * 20),
        art('On the anniversary of Abqaiq, Houthis warn Saudi Arabia again - AFP', 10)]
r = RP.read(arts, 'houthis', 'saudi_arabia', now=NOW, store=s); show('old statement', r)
check(r['count'] == 0 and r['flag'] == 'none', 'a 20-day-old threat and an anniversary piece do not count this week')

# 6. Act versus words
s = Store(); seed(s, 'houthis', 'saudi_arabia', 20, 0.5)
arts = [art('Houthis fire ballistic missile at Riyadh, Saudi air defences intercept it - Reuters', 5),
        art('Saudi air defenses intercept Houthi drones launched toward Jizan - Saudi Gazette', 8),
        art('Yemeni Armed Forces announce three operations against Saudi Arabia, targeting Jeddah port', 9,
            source='Telegram @army21ye', url='https://t.me/army21ye/1'),
        art('Saudi Arabia warns the Houthis against further attacks - Al Arabiya', 12)]
r = RP.read(arts, 'houthis', 'saudi_arabia', now=NOW, store=s); show('acts versus words', r)
check(r['count'] == 0, 'acts (fired, intercepted, announced operations) and a Saudi warning TO the Houthis are not Houthi statements')

# 7. One statement on the actor's own channel counts, but alone it lifts nothing
s = Store(); seed(s, 'houthis', 'saudi_arabia', 20, 1.0)
arts = [art('We warn the Saudi regime: your airports and oil fields are legitimate targets', 3,
            source='Telegram @army21ye', url='https://t.me/army21ye/2')]
r = RP.read(arts, 'houthis', 'saudi_arabia', now=NOW, store=s); show("own channel only", r)
check(r['count'] == 1 and r['flag'] == 'watch' and r['lift'] == 0, "one own-channel statement counts; watch; no lift")

# 8. apply_lift: L2 -> L3, never above L3, never lowers
res = {'theatre_level': 2, 'level_gate': {'level': 2, 'basis': 'x'}}
rp = {'flag': 'pattern', 'lift': 3, 'short_line': 'Houthi threats against Saudi Arabia are rising.', 'actors': {}}
RP.apply_lift(res, rp, 'saudi_arabia')
check(res['theatre_level'] == 3 and res['level_gate']['level'] == 3, 'apply_lift raises L2 to L3')
res = {'theatre_level': 4}
RP.apply_lift(res, dict(rp, lift=5), 'saudi_arabia')
check(res['theatre_level'] == 4, 'apply_lift never lowers, and a lift is capped at L3')
res = {'theatre_level': 1}
RP.apply_lift(res, dict(rp, lift=5), 'saudi_arabia')
check(res['theatre_level'] == 3, 'lift capped at L3')

# 8b. A NORMAL scan leaves a scan_health note (state 'current'). It must not block the lift.
import scan_health, level_gate
level_gate._redis_get = lambda *a, **k: None          # no saved history: a first, healthy scan
res = {'theatre_level': 2, 'level_gate': {'level': 2, 'basis': 'x'}, 'articles_scanned': 120,
       'level_explainer': {'tracker': 'saudi_arabia', 'level': 2}}
health = {'state': 'ok', 'articles': 120, 'usual': 110, 'memo': {'counts': [], 'thin': []}}
scan_health.settle(res, 'saudi_arabia', health, 2, ('theatre_level',), now=NOW, write=lambda *a, **k: None)
st = (res.get('level_explainer') or {}).get('scan_health', {}).get('state')
check(st == 'current', "a normal scan writes a health note with state 'current' (it is %r)" % st)
RP.apply_lift(res, rp, 'saudi_arabia')
check(res['theatre_level'] == 3 and res['rhetoric_pattern'].get('lifted'), 'normal scan with its health note: the pattern lifts L2 to L3')
for state in ('kept', 'no_reading'):
    res = {'theatre_level': 2, 'level_explainer': {'level': 2, 'scan_health': {'state': state}}}
    RP.apply_lift(res, rp, 'saudi_arabia')
    check(res['theatre_level'] == 2 and not res['rhetoric_pattern'].get('lifted'), "scan health '%s': no lift" % state)

# 8c. Warnings and condemnations are not called threats on the page
s = Store(); seed(s, 'houthis', 'saudi_arabia', 20, 1.0)
arts = [art('Houthis condemn Saudi Arabia over Sanaa airstrikes - Reuters', 10),
        art('Houthi leader denounces Saudi aggression on Yemen - AFP', 40)]
r = RP.read(arts, 'houthis', 'saudi_arabia', now=NOW, store=s); show('condemnations only', r)
check(r['count'] >= 1 and 'threat' not in r['page_line'].lower(), 'condemnations are not called threats')
s = Store(); seed(s, 'houthis', 'saudi_arabia', 20, 1.0)
arts.append(art('Houthis threaten to strike Riyadh airport - AP', 20))
r = RP.read(arts, 'houthis', 'saudi_arabia', now=NOW, store=s); show('mixed', r)
check('1 threat' in r['page_line'] or 'one threat' in r['page_line'], 'mixed set names the threats and the warnings apart')

# 9. read_target over several actors (Israel)
s = Store(); seed(s, 'hizballah', 'israel', 20, 1.0)
arts = [art('Hezbollah chief Qassem warns Israel will pay a heavy price - Reuters', 5),
        art('Hezbollah threatens to strike Haifa if Israel widens war - AFP', 30),
        art('Hezbollah vows to retaliate against Israel for Dahiyeh strike - AP', 60),
        art('Naim Qassem: Israeli settlements in the north are legitimate targets - Al Mayadeen', 90),
        art('Israel warns Hezbollah it will strike Beirut - Times of Israel', 10)]
r = RP.read_target(arts, 'israel', [('houthis', 'iran'), ('iran', None), ('hizballah', 'iran')], now=NOW, store=s)
print('-- Israel read_target | flag=%s lift=%s' % (r['flag'], r['lift'])); print('   page:', r['page_line'])
check(r['flag'] == 'pattern' and r['actors']['hizballah']['count'] == 4, "Hizballah pattern on Israel; 'Israel warns Hezbollah' is not counted")
print('ALL PASS' if ok else 'SOME FAILED')
sys.exit(0 if ok else 1)
