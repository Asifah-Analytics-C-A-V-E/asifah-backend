"""Run: python tests/test_level_jump.py. No network, no paid call: the writer is a stand-in that counts."""
import contextlib
import io
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import threading
import types
threading.Thread.start = lambda self: None
import gpi_voice as V
import level_jump as J
import regional_voice as R
import voice_levels as L
with contextlib.redirect_stdout(io.StringIO()):
    import global_pressure_index as G

bad = 0


def check(name, ok, got=''):
    global bad
    bad += not ok
    print('   [%s] %s %s' % ('PASS' if ok else 'FAIL', name, '' if ok else got))


T0 = datetime.now(timezone.utc)
store, memo, summary = {}, {}, {}


def rget(k):
    return summary.get(k) or store.get(k)


def rset(k, v, ttl=None):
    store[k] = v
    return True


def scan(country, level, headline='', at=None):
    memo[country] = {'good': {'level': level, 'at': (at or T0).isoformat(), 'headline': headline, 'outlet': 'Reuters'}}


def mget(names):
    return [memo.get(k.rsplit(':', 1)[1]) if not k.startswith('scan_health:asifa-europe') else None for k in names]


def show(region, **levels):
    s = summary.setdefault('rhetoric:%s:regional_bluf' % region, {'theatre_summary': {}, 'generated_at': T0.isoformat()})
    s['theatre_summary'].update({c: {'level': lv} for c, lv in levels.items()})


built, asked, state = [], [], {}


def look(minutes=0, m=mget, region=asked.append):
    with contextlib.redirect_stdout(io.StringIO()):
        return J.look(state, built.append, rget, rset, m, region, T0 + timedelta(minutes=minutes))


print('1. Finding a jump')
for c, lv in (('cuba', 3), ('iran', 4), ('mexico', 2), ('poland', 3)):
    scan(c, lv)
show('wha', cuba=3, mexico=2); show('me', iran=4); show('europe', poland=3)
check('the first look only remembers, though Iran is at L4', look().startswith('first look') and not built)
check('nothing moved: nothing built', look(5) == 'quiet' and not built)
check('Redis silent: nothing built, nothing forgotten', look(6, m=lambda n: None) == 'unread' and store[J.SEEN_KEY]['cuba'] == 3)
scan('mexico', 3)
check('a rise to L3 is not a jump', look(7) == 'quiet' and not built)
scan('cuba', 4, 'US launches strikes on Cuba')
check('Cuba at L4, the region still says L3: it asks the region once', look(10) == 'waits for the regional summary' and asked == ['wha'] and not built)
show('wha', cuba=4)
check('the region agrees: one build, for that region only', look(15) == 'built for cuba' and built == [['wha']], built)
check('no second build for the same jump', look(20) == 'quiet' and len(built) == 1)
scan('cuba', 3); look(60); scan('cuba', 4)
check('down and up again on the same day: no second build', look(120) == 'quiet' and len(built) == 1)
scan('poland', 4, 'A'); scan('mexico', 4, 'B'); show('europe', poland=4); show('wha', mexico=4)
check('two countries at once: one build', look(130) == 'built for mexico, poland' and built[-1] == ['europe', 'wha'], built)
scan('brazil', 3); look(140); scan('brazil', 4); show('wha', brazil=3); asked.clear()
steps = [look(m) for m in (145, 150, 155)]
check('a region that never agrees: it builds at the third look, ten minutes later', steps[-1] == 'built for brazil' and len(asked) == 3, steps)
scan('chile', 2); look(160); scan('chile', 4); show('wha', chile=2); n = len(built)
look(165); scan('chile', 3)
check('gone before the text was written: nothing built', look(170) == 'gone again' and len(built) == n)
check('every tracker of the five backends is watched, in one command', len({c for c, _, _ in J.keys()}) >= 60 and 'cuba' in {c for c, _, _ in J.keys()}, len(J.keys()))

print('2. The writer: limits, and what it is told')
calls = []
V._rget, V._rset, L._rget = rget, rset, rget
V.pack = lambda d: {'n': d['n']}
V.facts_fingerprint = lambda f: str(f['n'])
V._call_claude = lambda facts, *a, **k: (calls.append(facts) or {v: {'headline': 'h', 'so_what': 's', 'read': 'r', 'watch': []} for v in V.VIEWS},
                                         {'input_tokens': 1, 'output_tokens': 1, 'est_cost_usd': 0.07})
os.environ['ANTHROPIC_API_KEY'] = 'stand-in'
sys.modules['prediction_markets'] = sys.modules['attention_layer'] = types.SimpleNamespace(voice_context=lambda: None)
retries = []
V._schedule_retry = lambda d, reason='retry': retries.append((d, reason))


def write(n, reason, allow=True, gap=True):
    if gap and V.VOICE_KEY in store:
        store[V.VOICE_KEY]['last_attempt_epoch'] = 0
    with contextlib.redirect_stdout(io.StringIO()):
        return V.refresh({'n': n}, allow, reason)['status']


store.pop(J.JUMPS_KEY)
check('five scheduled texts', [write(i, 'scheduled') for i in range(5)] == ['written'] * 5)
check('the sixth waits: it is kept for a jump', write(5, 'scheduled') == 'daily_cap_reached' and len(calls) == 5)
now = datetime.now(timezone.utc)
store[J.JUMPS_KEY] = {'cuba': {'country': 'cuba', 'region': 'wha', 'was': 3, 'now': 4, 'at': now.isoformat(), 'found_at': now.isoformat(),
                               'headline': 'US launches strikes on Cuba', 'outlet': 'Reuters'}}
show('wha', cuba=4)
line = V.latest()['freshness']
check('before the new text: one free line', line['state'] == 'stale' and 'Cuba rose to L4 at' in line['plain'] and 'US launches strikes on Cuba' in line['plain'], line)
print('        ' + line['plain'])
check('the jump may use the sixth, though the facts look the same', write(4, 'level_jump') == 'written' and len(calls) == 6)
check('the writer is told', calls[-1]['level_jumps'][0]['country'] == 'cuba' and calls[-1]['level_jumps'][0]['was'] == 'L3')
check('after the new text the line is gone', 'rose to L4' not in str(V.latest()['freshness'].get('plain')))
check('a second jump on the same day stops at the cap of six', write(9, 'level_jump') == 'daily_cap_reached' and len(calls) == 6)
store[V.VOICE_CALLS_KEY + V._today()] = {'n': 0}
write(20, 'scheduled')
check('within 15 minutes it waits, and tries again as a jump', write(21, 'level_jump', gap=False) == 'min_gap' and retries[-1][1] == 'level_jump' and retries[-1][0] <= 930, retries)
n = len(calls)
check('no call for a build that may not pay', write(30, 'organic', allow=False) == 'facts_changed_call_not_allowed' and len(calls) == n)
show('wha', cuba=3); store[V.VOICE_KEY]['jumps_told'] = []
check('Cuba back at L3: no line', 'rose to L4' not in str(V.latest()['freshness'].get('plain')))

print('3. Who may pay: the build itself')
seen = []
V.refresh_async = lambda p, allow_call=True, reason='': seen.append(('world', allow_call, reason))
R.refresh_async = lambda b, allow_call=True, reason='': seen.append((sorted(b), allow_call, reason))
G._redis_get, G._redis_set = lambda k: None, rset
G._fetch_all_regional_blufs = lambda: {'wha': {'success': True, 'theatre_summary': {}, 'top_signals': []}, 'me': {'success': True, 'theatre_summary': {}, 'top_signals': []}}


def build(**k):
    seen.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        r = G.build_gpi(**k)
    return r.get('success') and list(seen)


store.pop(G.SCHEDULED_AT_KEY, None)
check('a page view with an old cache: no paid call', build() == [('world', False, 'organic'), (['me', 'wha'], False, 'organic')], seen)
check('?force: no paid call', build(force=True) == [('world', False, 'force_rebuild'), (['me', 'wha'], False, 'force_rebuild')], seen)
check('?force together with refresh: no paid call', all(x[1] is False for x in build(force=True, refresh=True)), seen)
check('neither moves the clock of the schedule', G.SCHEDULED_AT_KEY not in store)
check('the schedule may pay', build(refresh=True) == [('world', True, 'scheduled'), (['me', 'wha'], True, 'scheduled')] and G.SCHEDULED_AT_KEY in store, seen)
check('a jump may pay, for its own region only', build(refresh=True, jump_regions=['wha']) == [('world', True, 'level_jump'), (['wha'], True, 'level_jump')], seen)

print('ALL PASSED' if not bad else '%d FAILED' % bad)
sys.exit(1 if bad else 0)
