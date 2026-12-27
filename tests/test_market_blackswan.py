"""Run: python tests/test_market_blackswan.py   (no network, no Redis)

The market fragility detector: published valuation figures, no match with
itself, a match needs shared conditions, and an honest record."""
import os, sys
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_REST_TOKEN'):
    os.environ.pop(k, None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import market_blackswan_detector as M

fails = []


def check(name, got, want=True):
    ok = got == want
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -- got %r, want %r' % (got, want)))
    fails.extend([] if ok else [name])


# ── valuation ──
table = 'Date,SP500,PE10\n1871-01-01,4.4,\n2026-10-01,7726.7,40.27\n2026-11-01,7390.2,38.37\n2026-12-01,7406.0,38.33\n'
got = M._parse_cape(table)
check('the published table is read, empty cells left out', got, {'2026-10': 40.27, '2026-11': 38.37, '2026-12': 38.33})
spx = {'2026-12': 7400.0, '2027-01': 7770.0, '2027-04': 7400.0, '2027-05': 7400.0}
c = M._cape_monthly(spx, got)
check('a published month is used as published', c['2026-12'], 38.33)
check('the next month moves with the index', c['2027-01'], round(38.33 * 1.05, 2))
check('four months on is still an estimate', '2027-04' in c)
check('five months on is left out, not guessed', '2027-05' in c, False)
check('the payload says published', 'published' in M._cape_method() and '2026-12' in M._cape_method())
M._cape_monthly({'2025-07': 6300.0, '2026-12': 7400.0}, None)
check('without the table the payload says estimate', M._cape_method().startswith('ESTIMATE'))


class R:
    def __init__(self, code, text): self.status_code, self.text = code, text


real = M.requests.get
big = 'Date,PE10\n' + ''.join('%04d-%02d-01,20.5\n' % (1900 + i // 12, i % 12 + 1) for i in range(1200))
M.requests.get = lambda *a, **k: R(200, big)
check('a good download is kept', len(M._published_cape()), 1200)
M.requests.get = lambda *a, **k: R(503, '')
check('a failed download uses the last good copy', len(M._published_cape()), 1200)
M.requests.get = lambda *a, **k: R(200, '<html>not a table</html>')
check('a wrong page never replaces it', len(M._published_cape()), 1200)
M.requests.get = real

# ── matching ──
ep = lambda i, anchor, feats, **k: dict({'id': i, 'label': i, 'type': 'stress_event', 'anchor': anchor, 'event_month': anchor,
                                         'drawdown': '-1%', 'active_features': feats}, **k)
now3 = ['global_sync', 'leader_rollover', 'valuation_stretch']
lib = [ep('paraguay', '2026-10', ['leader_rollover', 'valuation_stretch']),
       ep('one_of_one', '1987-09', ['valuation_stretch']),
       ep('old', '2000-02', ['leader_rollover', 'valuation_stretch', 'global_sync', 'concentration']),
       ep('waiting', '2020-01', now3, match_after='2027-03')]
m = M.similarity_matches(now3, lib, now_month='2026-12')
check('an episode two months old is not matched', [x['id'] for x in m], ['old', 'one_of_one'])
check('it returns after a year', M.similarity_matches(now3, lib, now_month='2027-10')[0]['id'] in ('waiting', 'old', 'paraguay'))
check('three shared conditions can be strong', M._match_strength(m)['level'], 'strong')
two = M.similarity_matches(now3[:2], [ep('x', '2000-01', now3)], now_month='2026-12')
check('two shared conditions are moderate at most', M._match_strength(two)['level'], 'moderate')
one = M.similarity_matches(['valuation_stretch'], [ep('black_monday', '1987-09', ['valuation_stretch']),
                                                   ep('y', '2000-01', now3)], now_month='2026-12')
check('one of one still reads 100', one[0]['similarity_pct'], 100)
check('but it is no analog', M._match_strength(one)['level'], 'no_analog')
check('and no story is told from it', M._build_so_what(one, None, ['valuation_stretch'], 'normal')['confidence'], 'no_analog')
check('nor a lead time', M._lag_prose([dict(one[0], type='crash')], None), None)
check('no matches at all', M._match_strength([])['level'], 'none')
check('the real library: Paraguay cannot match before October 2027',
      all(M._too_recent(e, '2026-12') for e in M.EPISODES if e['id'] == 'ueno_paraguay_2026')
      and not any(M._too_recent(e, '2027-10') for e in M.EPISODES if e['id'] == 'ueno_paraguay_2026'))
check('older episodes are untouched', sum(M._too_recent(e, '2026-12') for e in M.EPISODES), 2)

# ── the record ──
months = ['%04d-%02d' % (2000 + i // 12, i % 12 + 1) for i in range(60)]
px = {m: 100.0 for m in months}
for m in months[20:26]:
    px[m] = 75.0
tl = [{'month': m, 'band': 'elevated' if 12 <= i < 20 else 'normal'} for i, m in enumerate(months)]
t = M._track_record(tl, px)
check('every elevated month before the fall counts', t['windows']['fall_10_in_12m']['after_elevated'], {'months': 8, 'fell': 8, 'pct': 100})
check('months whose year is not over are not counted', t['windows']['fall_10_in_12m']['after_normal']['months'], 40)
check('false alarms show', M._track_record([dict(x, band='elevated') for x in tl[30:]], px)['windows']['fall_10_in_12m']['after_elevated']['fell'], 0)
check('the sentence has both rates', 'after 100% of elevated months' in t['text'])
import inspect
check('an elevated control month is not a pass', "'pass': t['band'] == 'normal'" in inspect.getsource(M.run_backtest))

# ── one scan a day ──
calls = []
M._gather_all_series = lambda: calls.append(1) or {'spx': {}}
from datetime import datetime, timezone, timedelta
stamp = lambda h: (datetime.now(timezone.utc) - timedelta(hours=h)).isoformat()
M._memory_cache[M.CACHE_KEY] = {'version': M.VERSION, 'last_updated': stamp(6)}
check('a six-hour-old result: no scan', (M.refresh_if_due(), len(calls)), (False, 0))
M._memory_cache[M.CACHE_KEY] = {'version': '1.7.1', 'last_updated': stamp(1)}
check('a result from older code is scanned again', (M.refresh_if_due(), len(calls)), (False, 1))
M._memory_cache[M.CACHE_KEY] = {'version': M.VERSION, 'last_updated': stamp(21)}
M.refresh_if_due()
check('a day-old result is scanned again, and a failed read keeps the stored one', (len(calls), M.CACHE_KEY in M._memory_cache), (2, True))

print('\n%d failed' % len(fails))
sys.exit(1 if fails else 0)
