"""Run: python tests/test_taiwan_odds.py   (no network, no Redis)

The Taiwan questions: where each one shows, and which deadline of Kalshi's travel question leads."""
import os, sys
from datetime import datetime, timezone
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_REST_TOKEN'):
    os.environ.pop(k, None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import prediction_markets as P
from prediction_markets_watchlist import WATCHLIST

fails = []


def check(name, got, want=True):
    ok = got == want
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -- got %r, want %r' % (got, want)))
    fails.extend([] if ok else [name])


W = {w['id']: w for w in WATCHLIST}
check('every id is used once', len(W), len(WATCHLIST))
check('every address is used once', len({(w['source'], w['ref'], w.get('ref_template')) for w in WATCHLIST}), len(WATCHLIST))
check('the invasion question shows on the GPI', 'gpi' in W['china_invades_taiwan']['pages'])
for i in ('china_invades_taiwan', 'china_invades_taiwan_h1', 'taiwan_level4', 'china_blockade_taiwan'):
    check(i + ' shows on both pages and the region', {'china', 'taiwan', 'region:asia'} <= set(W[i]['pages']))


def rung(day, yes, oi):
    return {'ticker': 'KXTAIWANLVL4-' + day, 'title': 'Level 4 warning for Taiwan?', 'yes_sub_title': 'Before ' + day,
            'yes_bid_dollars': yes - .01, 'yes_ask_dollars': yes + .01, 'status': 'active', 'close_time': day + 'T04:59:00Z',
            'open_interest_fp': oi, 'volume_24h_fp': 10}


rungs = [rung('2027-01-01', .01, 90000), rung('2028-01-01', .28, 46900), rung('2029-01-01', .51, 30000)]
P._now = lambda: datetime(2026, 12, 31, 16, tzinfo=timezone.utc)
for name, events in (('one event with all deadlines', [{'title': 'T', 'markets': rungs}]),
                     ('one event for each deadline', [{'title': 'T', 'markets': [r]} for r in rungs])):
    P._get_json = lambda url, params=None, tries=3, e=events: ({'events': e}, None)
    ev, err = P._fetch_kalshi(W['taiwan_level4'])
    head, _ = P._select(W['taiwan_level4'], ev, P._now())
    check('tonight\'s deadline does not lead: ' + name, head[0]['option'], 'Before 2028-01-01')
print('\n%d failed' % len(fails))
sys.exit(1 if fails else 0)
