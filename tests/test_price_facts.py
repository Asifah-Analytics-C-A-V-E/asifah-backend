"""Run: python tests/test_price_facts.py   (no network, no Redis, no Yahoo)

Jan 1 2027, from the review of the Commodities and Market Watch pages:
  * corn read $442 a bushel (Yahoo quotes it in cents)
  * the US gas price was said to help Europe and Asia
  * Brent rose 7% on Dec 31 under the words "Calm week"
  * the text said two warning signs beside one light
  * the food index stayed on August because FAO added a footnote star
"""
import os
import sys
import types
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.dont_write_bytecode = True
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_TOKEN'):
    os.environ.pop(k, None)

import commodity_tracker as C     # noqa: E402
import market_week as W           # noqa: E402
import tracker_voice as V         # noqa: E402

NOW = datetime(2027, 1, 1, 16, 0, tzinfo=timezone.utc)


class _Day:
    def __init__(self, d): self._d = d
    def date(self): return self._d


class _Closes(list):
    index = []
    def dropna(self): return self
    def tolist(self): return list(self)


class _Hist(dict):
    empty = False


def yahoo(closes, currency):
    c = _Closes(closes)
    c.index = [_Day(date(2026, 12, 31) - timedelta(days=len(closes) - 1 - i)) for i in range(len(closes))]
    return types.SimpleNamespace(Ticker=lambda t: types.SimpleNamespace(
        history=lambda period: _Hist(Close=c), history_metadata={'currency': currency} if currency else {}))


def line(ticker, closes, currency, prev=None):
    C.YFINANCE_AVAILABLE = True
    C.yf = yahoo(closes, currency)
    C._futures_previous_close = lambda t: prev
    return C._fetch_yahoo_sparkline(ticker)


# ── cents and dollars ──
def test_a_price_in_cents_is_shown_in_dollars():
    corn = line('ZC=F', [446.0, 444.0, 442.0], 'USX', prev=444.0)
    assert (corn['price'], corn['change_1d'], corn['spark'][0], corn['currency']) == (4.42, -0.02, 4.46, 'USD')
    assert (corn['change_pct_1d'], corn['change_pct_30d']) == (-0.45, -0.9), 'percent changes do not move'


def test_sugar_keeps_its_small_digits():
    assert line('SB=F', [18.3, 16.97, 17.03], 'USX')['price'] == 0.1703


def test_dollar_prices_are_left_alone():
    assert line('ZR=F', [18.69, 19.44, 19.53], 'USD')['price'] == 19.53
    assert line('BZ=F', [87.03, 90.33], 'USD', prev=84.32)['change_pct_1d'] == 7.13


def test_the_list_stands_in_when_yahoo_sends_no_currency():
    assert line('KC=F', [280.0, 282.0], None)['price'] == 2.82
    assert line('GC=F', [3533.6, 3596.7], None)['price'] == 3596.7


def test_another_currency_is_named():
    assert line('TTF=F', [30.0, 31.0], 'EUR')['currency'] == 'EUR'


def test_cocoa_is_read_from_the_chart_when_the_package_has_nothing():
    C.YFINANCE_AVAILABLE, C.yf = True, types.SimpleNamespace(Ticker=lambda t: types.SimpleNamespace(
        history=lambda period: None, history_metadata={}))
    C._futures_previous_close = lambda t: 5000.0
    asked = []
    chart = {'chart': {'result': [{'meta': {'currency': 'USD', 'gmtoffset': 0}, 'timestamp': [1798588800, 1798675200],
                                   'indicators': {'quote': [{'close': [5000.0, 5100.0]}]}}]}}
    real, C.requests.get = C.requests.get, lambda url, **k: asked.append(url) or types.SimpleNamespace(status_code=200, json=lambda: chart)
    try:
        got = C._fetch_yahoo_sparkline('CC=F')
    finally:
        C.requests.get = real
    assert 'CC%3DF' in asked[0]
    assert (got['price'], got['change_pct_1d'], got['price_date']) == (5100.0, 2.0, '2026-12-31')


# ── what a line really is ──
def test_a_stand_in_is_named():
    assert 'Vale' in C.price_line_is('nickel', {'fallback_used': True, 'source_ticker_used': 'VALE'})
    assert C.price_line_is('nickel', {'fallback_used': False}) is None
    assert 'Ferroglobe' in C.price_line_is('silicon', {})


def spark(price, d1, d30, day='2026-12-31', **k):
    return dict({'price': price, 'change_pct_1d': d1, 'change_pct_30d': d30, 'price_date': day}, **k)


CACHE = {'commodity_summaries': {'oil': {'name': 'Oil', 'alert_level': 'normal',
                                         'top_signals': [{'title': 'Oil jumps as Houthis strike Riyadh - Example Wire'}]}}}


def items(sparks, cache=CACHE):
    V_now, V.datetime = V.datetime, type('D', (datetime,), {'now': classmethod(lambda cls, tz=None: NOW)})
    try:
        facts, _ = V.pack_commodities(cache, sparks, {})
    finally:
        V.datetime = V_now
    return {i['id']: i for i in facts['items_to_explain']}, facts


def test_us_gas_is_the_us_price_only():
    got, _ = items({'natural_gas': spark(2.69, -2.1, -22.7)})
    gas = got['price_move:natural_gas']
    assert 'US price' in gas['facts']['price_scope'] and 'Europe and Asia' in gas['meaning_basis']['plain']
    assert any('other regions' in n for n in gas['not_implied'])
    assert V.item_sentence(gas).startswith('The US price of natural gas fell 22.7%')


# ── the last day ──
def test_a_sharp_last_day_is_an_item_and_leads():
    got, facts = items({'oil': spark(90.33, 7.13, -4.7), 'copper': spark(5.98, 9.13, 8.7), 'gold': spark(3596.7, 1.79, -0.8)})
    day = got['day_move:last_day']
    assert facts['items_to_explain'][0] is day
    assert [m['commodity'] for m in day['facts']['moves']] == ['Copper', 'Oil']
    assert day['state'] == 'copper_up+oil_up'
    assert 'Houthis strike Riyadh' in V.item_sentence(day) and '(December 31)' in V.item_sentence(day)
    assert V.fallback_view(facts)['headline'] == 'Copper rose 9% and oil rose 7% in one day'


def test_an_old_price_is_not_the_last_day():
    got, _ = items({'oil': spark(90.33, 7.13, -4.7, day='2026-12-22')})
    assert 'day_move:last_day' not in got


def tape(**r1):
    base = {k: {'name': W.TAPE[k][1], 'r1': 0.1, 'r5': 0.2, 'last': 1, 'as_of': '2026-12-31', 'base_date': '2026-12-23'}
            for k in ('spx', 'ndx', 'gold', 'wti', 'brent', 'vix', 'btc')}
    for k, v in r1.items():
        base[k]['r1'] = v
    return base


def test_a_flat_week_with_a_violent_day_is_not_called_calm():
    r = W.read_week(tape(brent=7.04, wti=6.5), {})
    assert [x['key'] for x in r['last_day']] == ['brent'], 'one oil line, not two'
    assert r['band'] == 'calm' and r['band_words'] == 'Calm week, sharp last day'
    assert 'Oil (Brent) rose 7.0%' in r['summary']


def test_a_flat_week_with_a_flat_day_still_is():
    r = W.read_week(tape(), {})
    assert (r['last_day'], r['band_words']) == ([], 'Calm week')


# ── the text follows the lights ──
def market(*lit):
    feats = [{'id': i, 'plain': i} for i in lit]
    return V.pack_market({'blackswan:market:latest': {'band': 'normal', 'active_features': feats}})[0]


def test_a_warning_sign_going_off_rewrites_the_text():
    assert V.fingerprint(market('cape', 'breadth')) != V.fingerprint(market('cape'))
    assert V.fingerprint(market('cape')) == V.fingerprint(market('cape'))


# ── the food index ──
def test_the_footnote_star_does_not_hide_the_food_index():
    page = ('<p>The FAO Food Price Index (FFPI)<a href="#n">*</a> averaged 132.0 points in November 2026, down 1.7 points '
            '(1.3 percent) from its revised October level.</p><p>The FAO Cereal Price Index averaged 113.6 points in November</p>')
    got = C._parse_ffpi_page(page)
    assert (got['ffpi'], got['month'], got['mom_points'], got['subindices']['cereal']) == (132.0, 'November 2026', -1.7, 113.6)
    assert C._parse_ffpi_page(page.replace('<a href="#n">*</a>', ''))['ffpi'] == 132.0


if __name__ == '__main__':
    for n, f in list(globals().items()):
        if n.startswith('test_'):
            f()
            print('ok', n)
