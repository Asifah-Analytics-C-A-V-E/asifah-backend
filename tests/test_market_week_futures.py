"""The one-day move of a futures line stays inside one contract month. Run: python tests/test_market_week_futures.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import market_day_change
import market_week as W

DAYS = ['2026-12-22', '2026-12-23', '2026-12-24', '2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31']
BRENT = list(zip(DAYS, [90.8, 90.65, 90.15, 89.9, 89.37, 87.03, 90.33]))
REF = (DAYS[1], DAYS[-1])
asked, fails = [], 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print('%s %s: %s' % ('ok  ' if ok else 'FAIL', name, got if ok else '%r, want %r' % (got, want)))


def prev(value):
    def f(symbol, timeout=10):
        asked.append(symbol)
        return value
    market_day_change.futures_previous_close = f


def day(series, ticker, kind='pct', ref=REF):
    return W._futures_day(W._summarise(series, kind, ref), series, ticker)


prev(84.32)
rec = day(BRENT, 'BZ=F')
check('Brent Dec 31 inside the March contract', rec['r1'], 7.13)
check('its week does not change', rec['r5'], W._summarise(BRENT, 'pct', REF)['r5'])
rec['name'] = 'Oil (Brent)'
check('it counts as a sharp last day', [(x['name'], x['r1']) for x in W._last_day_moves({'brent': rec})], [('Oil (Brent)', 7.1)])
asked.clear()
check('a share keeps its own closes', day(BRENT, 'XLF')['r1'], 3.79)
check('and asks for no contract price', asked, [])
later = BRENT + [('2027-01-02', 91.0)]
check('a newer futures day leaves the S&P day alone', day(later, 'BZ=F')['r1'], 3.79)
check('and asks for no contract price then', asked, [])
prev(None)
check('no answer: the chart move stays', day(BRENT, 'BZ=F')['r1'], 3.79)
check('no series', W._futures_day(None, None, 'BZ=F'), None)
print('%d failed' % fails)
sys.exit(1 if fails else 0)
