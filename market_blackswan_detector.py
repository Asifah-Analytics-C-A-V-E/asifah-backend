"""
market_blackswan_detector.py -- Black Swan #2: Market Fragility Convergence
v1.0.0 -- June 12, 2026 -- ME backend (home of GPI + the convergence layer)

THE CONCEPT
-----------
True black swans are by definition undetectable -- you cannot predict the
lightning. What you CAN measure is how dry the forest is. This module
measures ENDOGENOUS FINANCIAL FRAGILITY: the convergence of conditions
that historically preceded bubble bursts and major drawdowns (1999-2000
dot-com, 2007-2008 GFC, 2021 everything-bubble). Exogenous shocks
(9/11, COVID) carry no reliable market pre-signal -- they are included
in the episode library as NULL CASES, and the platform's GPI kinetic
axis is the lightning watch. Fragility x active fuse = the compound
read, surfaced at GPI altitude.

THE SIX BLACK SWAN COMPONENTS (Iran Strike Window pattern, May 22 2026)
-----------------------------------------------------------------------
1. Signal classes with severity scaling  -> 10 market features (below)
2. Calendar/timing multipliers           -> rate-cycle pause, drawdown
                                            absence (amplifiers ONLY)
3. Composite scoring with severity bands -> normal/elevated/high/critical
4. Pattern memory + similarity matching  -> SEEDED from ~100 years of
                                            data; episode library is
                                            computed, not asserted
5. Convergence framing + disclaimer      -> fragility indicator, NOT a
                                            forecast, NOT investment
                                            advice
6. Rollup integration                    -> market-watch.html banner ->
                                            GPI economic axis

THE TEN FEATURE CLASSES (each: one feature, one named precedent)
----------------------------------------------------------------
F1  valuation_stretch    CAPE above 90th pct of trailing 30y (1929/1999/2021)
F2  parabolic_momentum   SPX 24m return z>1.5 (1999 blow-off)
F3  concentration        IXIC/GSPC ratio 24m z>1.5 (dot-com tech share)
F4  breadth_divergence   SPX near highs while RSP/SPY under 12m mean
                         (narrow leadership: 2006-07; data 2004+)
F5  vol_complacency      VIX 6m mean in bottom quintile (2006-07, 2017)
F6  curve_inversion      10y-2y inverted within 12m (1999/2006/2022 -- FRED,
                         Yahoo TNX-IRX fallback)
F7  leader_rollover      boom-leader ratio -10% off its high while SPX
                         within 5% of its high (technology 2000)
F8  credit_stress        BAA-10Y spread widening >40bps over 6m (2007-08;
                         FRED, absent = feature unavailable)
F9  thematic_fever       AI basket SMH/SPY 24m z>2 (the data-center /
                         AI-capex thermometer; vendor-financing echo of
                         Lucent 1999; data 2000+)
F10 global_sync          3+ of Nikkei/DAX/FTSE/Sensex within 5% of 24m
                         highs (synchronized late-cycle: 2007, 2021)

DATA SOURCES (free; data-honesty fields in every payload)
---------------------------------------------------------
- Yahoo Finance chart API, monthly closes, range=max
  (query1 -> query2 failover + Chrome UA, platform canon)
- FRED (api.stlouisfed.org) via FRED_API_KEY env var: T10Y2Y, BAA10Y,
  FEDFUNDS. Module degrades gracefully when key absent.
- Shiller CAPE: the published monthly series (Robert Shiller's data, kept
  current at github.com/datasets/s-and-p-500, free, no key). The last good
  copy stays in Redis. Only when neither can be read are the embedded yearly
  anchors used, and the payload then says "estimate".

ENDPOINTS
---------
GET /api/market-blackswan              current convergence read (12h cache)
GET /api/market-blackswan?force=true   force fresh scan
GET /api/market-blackswan/backtest     full monthly timeline 1992->present,
                                       episode lead-times computed from
                                       data, control-month verification
                                       (THE RECEIPTS -- run after deploy;
                                       60-120s first run, then 7d cache)
GET /api/market-blackswan/debug        source reachability + cache state

DISCLAIMER (ships in every payload, every altitude, non-removable)
------------------------------------------------------------------
This composite is a FRAGILITY indicator, NOT a market forecast and NOT
investment advice. Convergence with historical pre-drawdown patterns
describes present conditions; it does not predict whether or when a
drawdown will occur. Historical lead times are descriptive of past
episodes only.
"""

import os
import json
import math
import statistics
import requests
from datetime import datetime, timezone
from market_prose import market_disclaimer, analog_tail
try:
    import market_analog_lens as _lens       # v1.5.0 -- market-by-market reads + analog lens
    LENS_AVAILABLE = True
except Exception as _lens_err:               # pragma: no cover
    _lens = None
    LENS_AVAILABLE = False
    print(f'[Market BlackSwan] analog lens unavailable ({_lens_err})')

VERSION = '1.8.1'   # Jan 1 2027: the backtest also carries the S&P 500 at each year's end (spx_by_year), for the line above the yearly strip; no score changes | v1.8.0 Dec 27 2026: published CAPE instead of typed-in yearly figures; no match with an episode under a year old; a match needs two shared conditions (three for "strong"); the backtest reports its own hit and false-alarm rates; one scheduled scan a day | v1.7.1 Dec 19 2026: traders' odds on the 1973 and 1990 war-oil chains (war_oil_watch, added at request time) | Dec 5 2026: library review -- ai_unwind_2026 confirmed (credit HELD: filed beside 2018/2022, not 2008) and kept out of matching until 2027-03 via match_after; + four GEOPOLITICAL episodes (Gulf War 1990, Lebanon 2019, Ukraine 2022, SVB 2023) | v1.6.1 Nov 22 2026: PROVISIONAL episode 'ai_unwind_2026' (the week of Nov 16-20) -- carried, but excluded from matching and backtests until reviewed (Dec 5) | v1.6.0 Nov 11 2026 (pm): week-on-week match trend + who-carried-it to the GPI | v1.5.2 Nov 11 2026: + Paraguay ueno bank failure episode; library reseeds on a version change | v1.5.1 Nov 4 2026: the UK 10-year gilt reaches the lens (read from the Europe backend's
                    # uk_city_pulse via shared Redis) | v1.5.0 Nov 3 2026: market-by-market reads (each market on its own index + currency, matched
                    # against every episode) and the analog lens (chain, interval, effects, live checks)
                    # via market_analog_lens.py | v1.4.0 Oct 5 2026: +4 majors (HSI/KOSPI/BVSP/TA35), +8 episodes
                    # (Europe/MENA/Africa/LatAm), region tags, proportional F10
                    # (v1.3.0 Jul 26 2026: +5 non-US episodes, so_what, global_majors)
CACHE_KEY = 'blackswan:market:latest'
BACKTEST_KEY = 'blackswan:market:backtest'
LIBRARY_KEY = 'blackswan:market:library'
SNAPSHOT_KEY = 'blackswan:market:snapshots'
GPI_BUNDLE_KEY = 'blackswan:market:gpi'   # compact read for the GPI fragility detector
MATCH_HISTORY_KEY = 'blackswan:match:history'   # v1.6.0: one point per day, 90 days
CACHE_TTL_HOURS = 12
BACKTEST_TTL_HOURS = 168  # 7 days

DISCLAIMER = market_disclaimer(
    subject="endogenous market fragility",
    forecast_of=" of whether or when a drawdown occurs",
    coda=("Convergence with historical pre-drawdown patterns describes present "
          "conditions, not an outcome. " + analog_tail()))

# ------------------------------------------------------------
# Redis REST helpers (Upstash) -- both env-name conventions
# ------------------------------------------------------------
REDIS_URL = (os.environ.get('UPSTASH_REDIS_REST_URL')
             or os.environ.get('UPSTASH_REDIS_URL', '')).rstrip('/')
REDIS_TOKEN = (os.environ.get('UPSTASH_REDIS_REST_TOKEN')
               or os.environ.get('UPSTASH_REDIS_TOKEN', ''))
FRED_API_KEY = os.environ.get('FRED_API_KEY', '')

_memory_cache = {}


def _redis_get(key):
    if not REDIS_URL or not REDIS_TOKEN:
        return _memory_cache.get(key)
    try:
        r = requests.get(f'{REDIS_URL}/get/{key}',
                         headers={'Authorization': f'Bearer {REDIS_TOKEN}'},
                         timeout=(5, 10))
        if r.status_code == 200:
            raw = r.json().get('result')
            if raw:
                return json.loads(raw)
    except Exception as e:
        print(f'[Market BlackSwan] Redis GET failed ({e}); memory fallback')
        return _memory_cache.get(key)
    return None


def _redis_set(key, value):
    _memory_cache[key] = value
    if not REDIS_URL or not REDIS_TOKEN:
        return
    try:
        requests.post(REDIS_URL,
                      headers={'Authorization': f'Bearer {REDIS_TOKEN}'},
                      json=['SET', key, json.dumps(value)],
                      timeout=(5, 15))
    except Exception as e:
        print(f'[Market BlackSwan] Redis SET failed ({e}); memory only')


# ------------------------------------------------------------
# Shiller CAPE -- embedded annual anchors (mid-year values),
# linearly interpolated to monthly. Update quarterly: one dict.
# Source: Robert Shiller, Yale, online data (ie_data).
# ------------------------------------------------------------
CAPE_ANCHORS = {
    1985: 10.0, 1986: 13.0, 1987: 16.5, 1988: 14.0, 1989: 15.5,
    1990: 16.5, 1991: 17.5, 1992: 19.5, 1993: 20.5, 1994: 20.0,
    1995: 22.0, 1996: 25.0, 1997: 30.0, 1998: 36.0, 1999: 41.0,
    2000: 43.0, 2001: 32.0, 2002: 26.0, 2003: 24.0, 2004: 26.5,
    2005: 26.5, 2006: 26.5, 2007: 27.0, 2008: 22.0, 2009: 16.5,
    2010: 21.0, 2011: 22.5, 2012: 21.5, 2013: 23.5, 2014: 25.5,
    2015: 26.5, 2016: 26.0, 2017: 30.0, 2018: 32.5, 2019: 29.5,
    2020: 29.0, 2021: 37.5, 2022: 31.0, 2023: 30.0, 2024: 34.5,
    2025: 37.5,
}
CAPE_URL = 'https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv'
CAPE_KEY = 'blackswan:market:cape'      # last good copy of the published series
CAPE_MAX_GAP_MONTHS = 4                 # older than this, the valuation test reads "unavailable"
_cape_info = {'source': 'none', 'as_of': None}


def _parse_cape(text):
    """{'YYYY-MM': CAPE} from the published table (columns Date ... PE10)."""
    import csv
    out = {}
    for row in csv.DictReader((text or '').splitlines()):
        try:
            v = float(row.get('PE10') or 0)
        except ValueError:
            continue
        if 1.0 < v < 100.0 and len(row.get('Date') or '') >= 7:
            out[row['Date'][:7]] = v
    return out


def _published_cape():
    """The published monthly series, or the last good copy, or None."""
    try:
        r = requests.get(CAPE_URL, timeout=(6, 25))
        got = _parse_cape(r.text) if r.status_code == 200 else {}
        if len(got) > 1000:
            _redis_set(CAPE_KEY, got)
            return got
        print(f'[Market BlackSwan] published CAPE not usable (HTTP {r.status_code}, {len(got)} months)')
    except Exception as e:
        print(f'[Market BlackSwan] published CAPE not read: {str(e)[:120]}')
    return _redis_get(CAPE_KEY) or None


def _months_between(a, b):
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])


def _cape_monthly(spx, published=None):
    """Monthly CAPE for the valuation test.

    Dec 27 2026: this used typed-in yearly figures and let the last one drift
    with price. By December 2026 it said 43.96 while the published figure was
    38.33, and that alone held the band at Elevated. A month that is not
    published yet moves the newest published figure by the index. After
    CAPE_MAX_GAP_MONTHS the value is left out, never guessed."""
    if published:
        out = dict(published)
        last = max(out)
        for m in sorted(spx):
            if m > last and spx.get(last) and _months_between(last, m) <= CAPE_MAX_GAP_MONTHS:
                out[m] = round(out[last] * spx[m] / spx[last], 2)
        _cape_info.update(source='published', as_of=last)
        return out
    _cape_info.update(source='estimate', as_of=str(max(CAPE_ANCHORS)))
    return _cape_series(sorted(spx), spx)


def _cape_method():
    if _cape_info['source'] == 'published':
        return 'Shiller CAPE, published monthly series, newest month %s' % _cape_info['as_of']
    return ('ESTIMATE: the published series could not be read. Yearly figures through %s, '
            'moved with the index price' % max(CAPE_ANCHORS))


def _cape_series(months, spx_by_month):
    """Monthly CAPE via linear interpolation of annual anchors; months
    beyond the last anchor drift with SPX price (earnings held flat --
    an honest approximation, flagged in the payload)."""
    years = sorted(CAPE_ANCHORS.keys())
    last_anchor_year = years[-1]
    anchor_month = f'{last_anchor_year}-07'
    out = {}
    for m in months:
        y = int(m[:4])
        mo = int(m[5:7])
        if y < years[0]:
            out[m] = None
            continue
        if m <= anchor_month:
            # interpolate between mid-year anchors
            frac = (mo - 7) / 12.0
            if mo >= 7:
                y0, y1 = y, min(y + 1, last_anchor_year)
            else:
                y0, y1 = max(y - 1, years[0]), y
                frac = (mo + 5) / 12.0
            c0 = CAPE_ANCHORS.get(y0)
            c1 = CAPE_ANCHORS.get(y1, c0)
            if c0 is None:
                out[m] = None
            else:
                out[m] = round(c0 + (c1 - c0) * max(0.0, min(1.0, frac)), 2)
        else:
            base_cape = CAPE_ANCHORS[last_anchor_year]
            base_px = spx_by_month.get(anchor_month)
            px = spx_by_month.get(m)
            if base_px and px:
                out[m] = round(base_cape * (px / base_px), 2)
            else:
                out[m] = base_cape
    return out


# ------------------------------------------------------------
# Yahoo monthly history (range=max) -- canonical failover + UA
# ------------------------------------------------------------
YAHOO_HOSTS = ['https://query1.finance.yahoo.com',
               'https://query2.finance.yahoo.com']
CHROME_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
             'AppleWebKit/537.36 (KHTML, like Gecko) '
             'Chrome/124.0.0.0 Safari/537.36')

TICKERS = {
    'spx': '^GSPC', 'ixic': '^IXIC', 'vix': '^VIX',
    'tnx': '^TNX', 'irx': '^IRX',
    'rsp': 'RSP', 'spy': 'SPY', 'smh': 'SMH', 'xlf': 'XLF',
    # Global majors -- developed core (tracked since launch)
    'n225': '^N225', 'dax': '^GDAXI', 'ftse': '^FTSE', 'sensex': '^BSESN',
    # v1.4.0 (Oct 5 2026): the board was all-developed-market, so a reader
    # could not see emerging-market divergence at all -- and divergence is
    # usually where it starts. Each of these four is a market the platform
    # already tracks a country for: China and Korea are rhetoric theatres,
    # Brazil anchors the Western Hemisphere, Israel carries a financial pulse.
    'hsi': '^HSI', 'kospi': '^KS11', 'bovespa': '^BVSP', 'ta35': 'TA35.TA',
}


def _bar_month(ts, meta):
    """'YYYY-MM' of a monthly bar, in the exchange's own calendar.

    Dec 24 2026: a monthly bar is stamped at local midnight on the 1st. East of
    Greenwich that is still the previous month in UTC, so Tokyo's, Frankfurt's
    and Mumbai's December bar was filed under November, and the "month over
    month" change compared today with yesterday (Nikkei +0.70%, its one-day
    move). `gmtoffset` is today's offset, so bars from the other half of the
    year can miss midnight by an hour: two hours of slack cover that. The live
    bar carries the last trade time and gets no slack."""
    meta = meta or {}
    shift = int(meta.get('gmtoffset') or 0)
    if ts != meta.get('regularMarketTime'):
        shift += 7200
    d = datetime.fromtimestamp(ts + shift, tz=timezone.utc)
    return f'{d.year:04d}-{d.month:02d}'


def _fetch_yahoo_monthly(ticker):
    """Returns {'YYYY-MM': close} or None.
    v1.0.1: fetched in THREE bounded period1/period2 chunks. range=max on
    century-long series silently coerces 1mo bars to QUARTERLY (caught by
    the first live backtest, Jun 12 2026: 138 months where ~414 belonged).
    Bounded chunks of <=25 years each guarantee true monthly granularity."""
    encoded = requests.utils.quote(ticker, safe='')
    now = int(datetime.now(timezone.utc).timestamp())
    chunks = [(0, 631152000),            # 1970-01 .. 1990-01
              (631152000, 1104537600),   # 1990-01 .. 2005-01
              (1104537600, now + 86400)] # 2005-01 .. present
    merged = {}
    for p1, p2 in chunks:
        for host in YAHOO_HOSTS:
            try:
                url = (f'{host}/v8/finance/chart/{encoded}'
                       f'?period1={p1}&period2={p2}&interval=1mo')
                r = requests.get(url, headers={'User-Agent': CHROME_UA},
                                 timeout=(6, 25))
                if r.status_code != 200:
                    continue
                result = (r.json().get('chart') or {}).get('result')
                if not result:
                    continue
                res = result[0]
                stamps = res.get('timestamp') or []
                closes = ((res.get('indicators') or {}).get('quote')
                          or [{}])[0].get('close') or []
                for ts, c in zip(stamps, closes):
                    if c is None:
                        continue
                    merged[_bar_month(ts, res.get('meta'))] = float(c)
                break  # chunk done; next chunk
            except Exception as e:
                print(f'[Market BlackSwan] Yahoo {host} {ticker} failed: {e}')
                continue
    return merged or None


# ------------------------------------------------------------
# FRED monthly series (graceful when key absent)
# ------------------------------------------------------------
FRED_SERIES = {'t10y2y': 'T10Y2Y', 'baa10y': 'BAA10Y', 'fedfunds': 'FEDFUNDS'}


def _fetch_fred_monthly(series_id):
    if not FRED_API_KEY:
        return None
    try:
        url = ('https://api.stlouisfed.org/fred/series/observations'
               f'?series_id={series_id}&api_key={FRED_API_KEY}'
               '&file_type=json&frequency=m&observation_start=1962-01-01')
        r = requests.get(url, timeout=(6, 25))
        if r.status_code != 200:
            return None
        out = {}
        for ob in r.json().get('observations', []):
            v = ob.get('value', '.')
            if v in ('.', '', None):
                continue
            out[ob['date'][:7]] = float(v)
        return out or None
    except Exception as e:
        print(f'[Market BlackSwan] FRED {series_id} failed: {e}')
        return None


def _fetch_yahoo_monthly_recent(ticker):
    """v1.5.0: one bounded chunk (2005-present) -- enough history (~20 years)
    for the market-by-market reads, at one request per series instead of three."""
    encoded = requests.utils.quote(ticker, safe='')
    now = int(datetime.now(timezone.utc).timestamp())
    for host in YAHOO_HOSTS:
        try:
            url = (f'{host}/v8/finance/chart/{encoded}'
                   f'?period1=1104537600&period2={now + 86400}&interval=1mo')
            r = requests.get(url, headers={'User-Agent': CHROME_UA}, timeout=(6, 25))
            if r.status_code != 200:
                continue
            result = (r.json().get('chart') or {}).get('result')
            if not result:
                continue
            res = result[0]
            out = {}
            for ts, c in zip(res.get('timestamp') or [],
                             ((res.get('indicators') or {}).get('quote') or [{}])[0].get('close') or []):
                if c is None:
                    continue
                out[_bar_month(ts, res.get('meta'))] = float(c)
            if out:
                return out
        except Exception as e:
            print(f'[Market BlackSwan] Yahoo {host} {ticker} (recent) failed: {e}')
    return None


def _gather_all_series():
    """Fetch everything once; returns dict of {name: {month: value}}."""
    data = {}
    for name, tk in TICKERS.items():
        data[name] = _fetch_yahoo_monthly(tk)
    # v1.5.0 -- currencies + three Americas indices + Brent for the
    # market-by-market reads. Soft: a failure leaves those markets unmeasured.
    if LENS_AVAILABLE:
        try:
            data.update(_lens.fetch_extra_series(_fetch_yahoo_monthly_recent))
        except Exception as e:
            print(f'[Market BlackSwan] extra series failed (non-fatal): {e}')
    for name, sid in FRED_SERIES.items():
        data[name] = _fetch_fred_monthly(sid)
    if data.get('spx'):
        data['cape'] = _cape_monthly(data['spx'], _published_cape())
    else:
        data['cape'] = None
    return data


# ------------------------------------------------------------
# Pure-python series math (no numpy dependency on the backend)
# ------------------------------------------------------------
def _months_range(series):
    return sorted(series.keys())


def _month_shift(m, delta):
    y, mo = int(m[:4]), int(m[5:7])
    total = y * 12 + (mo - 1) + delta
    return f'{total // 12:04d}-{(total % 12) + 1:02d}'


def _trailing_return(series, m, months_back):
    a = series.get(_month_shift(m, -months_back))
    b = series.get(m)
    if not a or not b:
        return None
    return (b - a) / a * 100.0


def _trailing_values(series, m, months_back):
    out = []
    for i in range(months_back, -1, -1):
        v = series.get(_month_shift(m, -i))
        if v is not None:
            out.append(v)
    return out


def _zscore(value, history):
    h = [v for v in history if v is not None]
    if value is None or len(h) < 24:
        return None
    mu = statistics.fmean(h)
    sd = statistics.pstdev(h)
    if sd == 0:
        return 0.0
    return (value - mu) / sd


def _percentile_rank(value, history):
    h = sorted(v for v in history if v is not None)
    if value is None or len(h) < 24:
        return None
    below = sum(1 for v in h if v <= value)
    return below / len(h) * 100.0


def _near_high(series, m, window_months, within_pct):
    vals = _trailing_values(series, m, window_months)
    cur = series.get(m)
    if not vals or cur is None:
        return None
    return cur >= max(vals) * (1 - within_pct / 100.0)


def _max_drawdown(series, m, window_months):
    vals = _trailing_values(series, m, window_months)
    if len(vals) < 6:
        return None
    peak = vals[0]
    mdd = 0.0
    for v in vals:
        peak = max(peak, v)
        mdd = min(mdd, (v - peak) / peak * 100.0)
    return mdd


# ------------------------------------------------------------
# FEATURE ENGINE -- computes the 10 feature classes at month m.
# Each feature returns True (active), False (quiet), or None
# (data unavailable at that date -- excluded, never guessed).
# ------------------------------------------------------------
# ── F10 global_sync configuration (v1.4.0) ──
# Widening GLOBAL_SYNC_BASIS changes historical feature values. Do it only with
# a before/after backtest in front of you, never as a side effect of a UI change.
GLOBAL_SYNC_BASIS = ('n225', 'dax', 'ftse', 'sensex')
GLOBAL_SYNC_FRACTION = 0.75      # 3 of 4 -- identical to the pre-v1.4.0 rule
GLOBAL_SYNC_MIN_AVAILABLE = 3    # fewer series than this -> feature reads None

FEATURE_WEIGHTS = {
    'valuation_stretch': 1.0, 'parabolic_momentum': 1.0,
    'concentration': 1.0, 'breadth_divergence': 1.0,
    'vol_complacency': 0.75, 'curve_inversion': 1.0,
    'leader_rollover': 1.25, 'credit_stress': 1.0,
    'thematic_fever': 1.0, 'global_sync': 0.75,
}

FEATURE_PRECEDENTS = {
    'valuation_stretch': 'CAPE >90th pct of trailing 30y -- 1929, 1999, 2021',
    'parabolic_momentum': '24m SPX return z>1.5 -- the 1999 blow-off signature',
    'concentration': 'Nasdaq/SPX ratio 24m z>1.5 -- dot-com tech-share surge',
    'breadth_divergence': 'index at highs on narrow leadership -- 2006-07 (data starts in 2004)',
    'vol_complacency': 'VIX 6m mean in bottom quintile -- 2006-07, 2017',
    'curve_inversion': '10y-2y inverted within 12m -- preceded 2000, 2008 recessions',
    'leader_rollover': 'boom leader -10% off high while index holds -- technology, March 2000',
    'credit_stress': 'BAA-Treasury spread widening >40bps/6m -- 2007-08 onset',
    'thematic_fever': 'semis/SPX 24m z>2 -- AI/data-center capex thermometer (Lucent vendor-financing echo, 1999)',
    'global_sync': '3+ global majors within 5% of 24m highs -- synchronized late-cycle 2007, 2021',
}


# ------------------------------------------------------------
# FEATURE MEANINGS (Jul 26 2026)
# ------------------------------------------------------------
# FEATURE_PRECEDENTS above says WHEN a condition last appeared and WHAT TEST
# fires it. It does not say what the feature MEANS or why an analyst should
# care -- so the card read as jargon plus a test condition, useful only to
# someone who already knew the vocabulary and therefore didn't need the row.
#
# These live BACKEND-side deliberately, next to the precedents. Definitions are
# analytical content, not formatting: they belong wherever the feature is
# scored, so the page and the engine cannot drift apart, and so the same
# language reaches the GPI and the newsletter instead of being stranded in one
# HTML file. (We hit page/backend drift four separate times on Jul 26 alone.)
FEATURE_MEANINGS = {
    'valuation_stretch': {
        'plain': 'Prices are high relative to a DECADE of earnings, not one good year.',
        'why': ('CAPE smooths the business cycle, so this is not "stocks went up" -- '
                'it is "stocks are expensive on a long view". Expensive markets are '
                'not unstable on their own; they are unstable when something else '
                'breaks, because there is less room to absorb it.'),
    },
    'parabolic_momentum': {
        'plain': 'The rise itself has accelerated beyond its own trend.',
        'why': ('Price advancing faster than its own two-year trend indicates buying '
                'driven by the rise rather than by fundamentals. That is a '
                'self-referential move, and self-referential moves end when the flow '
                'stops rather than when the news changes.'),
    },
    'concentration': {
        'plain': 'A shrinking group of stocks is carrying the whole index.',
        'why': ('When the index depends on fewer names, the index becomes a bet on '
                'those names. Diversification that exists on paper has already stopped '
                'existing in practice.'),
    },
    'breadth_divergence': {
        'plain': 'The index is at highs while most of its members are not.',
        'why': ('The headline number and the median stock disagree. Historically the '
                'median has been right -- the index is the last thing to turn because '
                'it is weighted toward the winners.'),
    },
    'vol_complacency': {
        'plain': 'The market is pricing very little risk of anything going wrong.',
        'why': ('Cheap protection is a positioning read, not a safety read. It means '
                'few participants are hedged, so a shock has to be absorbed by selling '
                'rather than by insurance already held.'),
    },
    'curve_inversion': {
        'plain': 'Short-term interest rates are above long-term rates.',
        'why': ('Lenders are being paid more to lend briefly than at length, which '
                'inverts the normal price of time. It is the single most-cited '
                'recession precursor, with the longest and most variable lag of '
                'anything in this list.'),
    },
    'leader_rollover': {
        'plain': 'The stocks that led the boom are falling while the index still holds.',
        'why': ('Leadership breaks BEFORE the index does, because the index is held up '
                'by everything else for a while. A rising index can therefore mask a '
                'market whose engine has already stalled -- which is why this one is '
                'weighted highest in the composite.'),
    },
    'credit_stress': {
        'plain': 'Riskier borrowers are being charged noticeably more than governments.',
        'why': ('Credit markets reprice risk before equity markets do, because lenders '
                'are paid to be early and equity holders are paid to be optimistic. '
                'Widening spreads while equities hold is the classic disagreement.'),
    },
    'thematic_fever': {
        'plain': 'One story has run far ahead of the rest of the market.',
        'why': ('Concentration of BELIEF rather than of price. The named 1999 echo is '
                'specific: vendor financing, where the story was funding its own '
                'demand. Worth asking of any current theme whether the buyers are '
                'being financed by the sellers.'),
    },
    'global_sync': {
        'plain': 'Major markets worldwide are near their highs at the same time.',
        'why': ('Synchronised positioning means no market is positioned to absorb a '
                'shock for the others. Diversification across geographies stops '
                'working precisely when it is most needed.'),
    },
}



def _ratio_series(num, den):
    if not num or not den:
        return None
    out = {}
    for m, v in num.items():
        d = den.get(m)
        if d:
            out[m] = v / d
    return out or None


def compute_features(data, m):
    """Returns (features_dict, detail_dict) at month m."""
    spx, ixic, vix = data.get('spx'), data.get('ixic'), data.get('vix')
    cape = data.get('cape')
    f, detail = {}, {}

    # F1 valuation_stretch
    if cape and cape.get(m) is not None:
        hist = _trailing_values(cape, m, 360)
        pct = _percentile_rank(cape[m], hist)
        f['valuation_stretch'] = (pct is not None and pct >= 90.0)
        detail['valuation_stretch'] = {'cape': cape[m], 'pct_30y': round(pct, 1) if pct else None}
    else:
        f['valuation_stretch'] = None

    # F2 parabolic_momentum
    if spx:
        r24 = _trailing_return(spx, m, 24)
        hist = [_trailing_return(spx, _month_shift(m, -i), 24) for i in range(1, 241)]
        z = _zscore(r24, hist)
        f['parabolic_momentum'] = (z is not None and z > 1.5)
        detail['parabolic_momentum'] = {'spx_24m_pct': round(r24, 1) if r24 else None, 'z': round(z, 2) if z is not None else None}
    else:
        f['parabolic_momentum'] = None

    # F3 concentration (IXIC/SPX ratio momentum)
    ratio = _ratio_series(ixic, spx)
    if ratio and ratio.get(m):
        r24 = _trailing_return(ratio, m, 24)
        hist = [_trailing_return(ratio, _month_shift(m, -i), 24) for i in range(1, 241)]
        z = _zscore(r24, hist)
        f['concentration'] = (z is not None and z > 1.5)
        detail['concentration'] = {'ixic_spx_24m_pct': round(r24, 1) if r24 else None, 'z': round(z, 2) if z is not None else None}
    else:
        f['concentration'] = None

    # F4 breadth_divergence (RSP/SPY; data 2004+)
    rsp_spy = _ratio_series(data.get('rsp'), data.get('spy'))
    if rsp_spy and rsp_spy.get(m) and spx and len(_trailing_values(rsp_spy, m, 12)) >= 10:
        nh = _near_high(spx, m, 24, 5.0)
        rs12 = _trailing_values(rsp_spy, m, 12)
        under_mean = rsp_spy[m] < statistics.fmean(rs12)
        f['breadth_divergence'] = bool(nh and under_mean)
        detail['breadth_divergence'] = {'spx_near_24m_high': nh, 'rsp_spy_under_12m_mean': under_mean}
    else:
        f['breadth_divergence'] = None

    # F5 vol_complacency (VIX 1990+)
    if vix and vix.get(m):
        v6 = _trailing_values(vix, m, 6)
        v6m = statistics.fmean(v6) if v6 else None
        hist6 = []
        for i in range(1, 241):
            vv = _trailing_values(vix, _month_shift(m, -i), 6)
            if vv:
                hist6.append(statistics.fmean(vv))
        pct = _percentile_rank(v6m, hist6)
        f['vol_complacency'] = (pct is not None and pct <= 20.0)
        detail['vol_complacency'] = {'vix_6m_mean': round(v6m, 1) if v6m else None, 'pct': round(pct, 1) if pct is not None else None}
    else:
        f['vol_complacency'] = None

    # F6 curve_inversion (FRED T10Y2Y; Yahoo TNX-IRX fallback)
    t10y2y = data.get('t10y2y')
    inverted_12m = None
    if t10y2y:
        vals = [t10y2y.get(_month_shift(m, -i)) for i in range(0, 12)]
        vals = [v for v in vals if v is not None]
        inverted_12m = (min(vals) < 0) if vals else None
        detail['curve_inversion'] = {'source': 'FRED T10Y2Y', 'min_12m': round(min(vals), 2) if vals else None}
    elif data.get('tnx') and data.get('irx'):
        vals = []
        for i in range(0, 12):
            mm = _month_shift(m, -i)
            a, b = data['tnx'].get(mm), data['irx'].get(mm)
            if a is not None and b is not None:
                vals.append(a - b)
        inverted_12m = (min(vals) < 0.2) if vals else None
        detail['curve_inversion'] = {'source': 'Yahoo TNX-IRX proxy', 'min_12m': round(min(vals), 2) if vals else None}
    f['curve_inversion'] = inverted_12m

    # F7 leader_rollover -- best-performing boom ratio over trailing 3y,
    # now -10% off its 12m high while SPX within 5% of its own high.
    leader_candidates = {
        'ixic_spx': ratio,
        'smh_spy': _ratio_series(data.get('smh'), data.get('spy')),
        'xlf_spy': _ratio_series(data.get('xlf'), data.get('spy')),
    }
    best_name, best_r36 = None, None
    for name, rs in leader_candidates.items():
        if not rs or not rs.get(m):
            continue
        r36 = _trailing_return(rs, m, 36)
        if r36 is not None and (best_r36 is None or r36 > best_r36):
            best_name, best_r36 = name, r36
    if best_name and spx and spx.get(m):
        rs = leader_candidates[best_name]
        hi12 = max(_trailing_values(rs, m, 12) or [0])
        off_high = (rs[m] <= hi12 * 0.90) if hi12 else None
        spx_holding = _near_high(spx, m, 24, 5.0)
        f['leader_rollover'] = bool(off_high and spx_holding) if off_high is not None else None
        detail['leader_rollover'] = {'leader': best_name, 'leader_off_12m_high': off_high, 'spx_holding': spx_holding}
    else:
        f['leader_rollover'] = None

    # F8 credit_stress (FRED BAA10Y)
    baa = data.get('baa10y')
    if baa and baa.get(m) and baa.get(_month_shift(m, -6)):
        widen = (baa[m] - baa[_month_shift(m, -6)]) * 100.0  # bps
        f['credit_stress'] = widen > 40.0
        detail['credit_stress'] = {'baa10y_widen_6m_bps': round(widen, 0)}
    else:
        f['credit_stress'] = None

    # F9 thematic_fever (SMH/SPY; data 2000+)
    smh_spy = _ratio_series(data.get('smh'), data.get('spy'))
    if smh_spy and smh_spy.get(m):
        r24 = _trailing_return(smh_spy, m, 24)
        hist = [_trailing_return(smh_spy, _month_shift(m, -i), 24) for i in range(1, 241)]
        z = _zscore(r24, hist)
        f['thematic_fever'] = (z is not None and z > 2.0)
        detail['thematic_fever'] = {'smh_spy_24m_pct': round(r24, 1) if r24 else None, 'z': round(z, 2) if z is not None else None}
    else:
        f['thematic_fever'] = None

    # F10 global_sync
    #
    # BASIS IS DELIBERATELY THE DEVELOPED CORE, NOT THE WHOLE BOARD (v1.4.0).
    # Four new majors joined the board this version. They are NOT in this
    # feature, because widening it would silently rewrite the detector's own
    # history: HSI, KOSPI, BVSP and TA35 series begin in the late 1980s-1990s,
    # so every backtested month after they appear would be scored against a
    # different denominator than the months before. A calibrated detector must
    # not change its historical readings as a side effect of a board addition.
    # Widen GLOBAL_SYNC_BASIS deliberately, with a backtest comparison in hand.
    #
    # The threshold is now a FRACTION rather than a hard count. For a 4-major
    # basis this is arithmetically identical to the old `>= 3` rule (3/4 = 75%,
    # 3/3 = 100%), so the backtest is unchanged -- but it stays correct if the
    # basis is ever widened, where a flat `>= 3` would quietly become a much
    # weaker claim.
    near = []
    for name in GLOBAL_SYNC_BASIS:
        s = data.get(name)
        if s and s.get(m):
            nh = _near_high(s, m, 24, 5.0)
            if nh is not None:
                near.append(1 if nh else 0)
    if len(near) >= GLOBAL_SYNC_MIN_AVAILABLE:
        hit = sum(near)
        f['global_sync'] = (hit / float(len(near))) >= GLOBAL_SYNC_FRACTION
        detail['global_sync'] = {'majors_near_24m_high': hit, 'of': len(near),
                                 'fraction_required': GLOBAL_SYNC_FRACTION,
                                 'basis': list(GLOBAL_SYNC_BASIS)}
    else:
        f['global_sync'] = None

    return f, detail


# ------------------------------------------------------------
# MULTIPLIERS -- amplifiers ONLY, never standalone (Black Swan law)
# ------------------------------------------------------------
def compute_multipliers(data, m):
    mults = {}
    ff = data.get('fedfunds')
    if ff and ff.get(m) and ff.get(_month_shift(m, -24)) and ff.get(_month_shift(m, -3)):
        hiked = (ff[m] - ff[_month_shift(m, -24)]) >= 1.5
        paused = abs(ff[m] - ff[_month_shift(m, -3)]) < 0.15
        if hiked and paused:
            mults['rate_cycle_pause'] = 0.15
    spx = data.get('spx')
    if spx and spx.get(m):
        mdd = _max_drawdown(spx, m, 18)
        if mdd is not None and mdd > -10.0:
            mults['drawdown_absence_18m'] = 0.10
    return mults


# ------------------------------------------------------------
# COMPOSITE + BANDS (Iran detector band semantics)
# ------------------------------------------------------------
def compute_composite(features, multipliers):
    base = sum(FEATURE_WEIGHTS[k] for k, v in features.items() if v is True)
    mult = 1.0 + sum(multipliers.values())
    score = round(base * mult, 2)
    if score >= 6.0:
        band = 'critical'
    elif score >= 4.5:
        band = 'high'
    elif score >= 3.0:
        band = 'elevated'
    else:
        band = 'normal'
    return score, band


# ------------------------------------------------------------
# EPISODE LIBRARY -- labels are historical fact; feature sets and
# lead times are COMPUTED from data at seed time, never asserted.
# ------------------------------------------------------------
EPISODES = [
    {'id': 'black_monday_1987', 'region': 'wha', 'source_url': 'https://www.investopedia.com/terms/b/blackmonday.asp', 'label': 'Black Monday', 'anchor': '1987-08',
     'event_month': '1987-10', 'type': 'crash', 'drawdown': '-34% SPX in weeks',
     'note': 'pre-VIX/pre-FRED-spread era; partial features only'},
    {'id': 'ltcm_1998', 'region': 'wha', 'source_url': 'https://www.investopedia.com/terms/l/longtermcapital.asp', 'label': 'LTCM / Russia default', 'anchor': '1998-06',
     'event_month': '1998-08', 'type': 'stress_event', 'drawdown': '-19% SPX'},
    {'id': 'dotcom_2000', 'region': 'wha', 'source_url': 'https://www.investopedia.com/terms/d/dotcom-bubble.asp', 'label': 'Dot-com top', 'anchor': '1999-12',
     'event_month': '2000-03', 'type': 'bubble_burst', 'drawdown': '-49% SPX / -78% IXIC'},
    {'id': 'nine_eleven_2001', 'region': 'wha', 'source_url': 'https://en.wikipedia.org/wiki/Economic_effects_of_the_September_11_attacks', 'label': '9/11 attacks', 'anchor': '2001-08',
     'event_month': '2001-09', 'type': 'exogenous_shock',
     'drawdown': '-12% SPX in 5 sessions',
     'note': 'NULL CASE: exogenous shocks carry no reliable market pre-signal; '
             'the GPI kinetic axis is the lightning watch'},
    {'id': 'gfc_2008', 'region': 'wha', 'source_url': 'https://www.investopedia.com/terms/g/great-recession.asp', 'label': 'Global Financial Crisis top', 'anchor': '2007-10',
     'event_month': '2007-10', 'type': 'bubble_burst', 'drawdown': '-57% SPX'},
    {'id': 'downgrade_2011', 'region': 'wha', 'source_url': 'https://en.wikipedia.org/wiki/August_2011_stock_markets_fall', 'label': 'US debt downgrade', 'anchor': '2011-06',
     'event_month': '2011-08', 'type': 'correction', 'drawdown': '-19% SPX'},
    {'id': 'china_2015', 'region': 'apac', 'source_url': 'https://en.wikipedia.org/wiki/2015%E2%80%932016_Chinese_stock_market_turbulence', 'label': 'China deval / yuan shock', 'anchor': '2015-07',
     'event_month': '2015-08', 'type': 'correction', 'drawdown': '-12% SPX'},
    {'id': 'volmageddon_2018', 'region': 'wha', 'source_url': 'https://www.investopedia.com/terms/v/volmageddon.asp', 'label': 'Q4 2018 / vol unwind', 'anchor': '2018-09',
     'event_month': '2018-10', 'type': 'correction', 'drawdown': '-20% SPX'},
    {'id': 'covid_2020', 'region': 'apac', 'source_url': 'https://en.wikipedia.org/wiki/2020_stock_market_crash', 'label': 'COVID crash', 'anchor': '2020-01',
     'event_month': '2020-02', 'type': 'exogenous_shock', 'drawdown': '-34% SPX in 23 sessions',
     'note': 'NULL CASE (exogenous)'},
    {'id': 'everything_2021', 'region': 'wha', 'source_url': 'https://www.investopedia.com/everything-bubble-5217463', 'label': 'Everything-bubble top', 'anchor': '2021-11',
     'event_month': '2022-01', 'type': 'bubble_burst', 'drawdown': '-25% SPX / -33% IXIC'},

    # ════════════════════════════════════════════════════════════════════
    # NON-US EPISODES (added Jul 26 2026)
    # ════════════════════════════════════════════════════════════════════
    # Every episode above is US-market-internal: valuation stretch, credit
    # stress, vol unwind, all measured in SPX/IXIC terms. That is a real bias,
    # not just a coverage gap -- the library could not RECOGNISE a policy-induced
    # or contagion-shaped bubble, because it had never seen one.
    #
    # DATA-SPINE CAVEAT, stated rather than hidden: the feature series behind
    # this detector are US (SPX, VIX, FRED spreads, CAPE). These episodes are
    # therefore scored on PARTIAL features -- the same limitation Black Monday
    # 1987 already carries. `data_spine: 'partial'` marks them so the prose can
    # say so. Matching on partial features is weaker evidence, and pretending
    # otherwise would be the dishonest option.
    {'id': 'plaza_1985', 'region': 'apac', 'source_url': 'https://www.investopedia.com/terms/p/plaza-accord.asp', 'label': 'Plaza Accord -> Japanese asset bubble',
     'anchor': '1985-09', 'event_month': '1989-12', 'type': 'policy_induced_bubble',
     'drawdown': '-63% Nikkei by Aug 1992 (38,915 -> 14,309)',
     'data_spine': 'partial',
     'mechanism': ('coordinated currency intervention -> currency shock -> '
                   'domestic policy easing in response -> asset bubble -> '
                   'tightening -> burst'),
     'note': ('G5 intervened Sept 22 1985 to depreciate the dollar. The yen went '
              'from ~240/USD to ~120 by 1988. The resulting "endaka" export '
              'recession pushed the BOJ to cut its discount rate from 5.0% (Jan '
              '1986) to 2.5% (Feb 1987) -- the lowest in postwar Japanese history '
              '-- and the Louvre Accord (Feb 1987) gave political cover to HOLD '
              'it there for two further years. The Nikkei ran 12,598 -> 38,915, '
              '3.1x in 51 months. THE POINT: the bubble was the POLICY RESPONSE '
              'to the currency move, not the currency move itself. A detector '
              'watching only equity valuation would have seen a boom, not a '
              'mechanism.')},

    {'id': 'nikkei_1989', 'region': 'apac', 'source_url': 'https://www.investopedia.com/terms/l/lost-decade.asp', 'label': 'Nikkei peak / Lost Decades',
     'anchor': '1989-06', 'event_month': '1989-12', 'type': 'bubble_burst',
     'drawdown': '-63% in 32 months; 34 years to regain the 1989 high',
     'data_spine': 'partial',
     'mechanism': ('terminal-phase asset bubble -> central-bank tightening -> '
                   'balance-sheet recession -> multi-decade stagnation'),
     'note': ('The tail the US library has no example of. Every US bubble_burst '
              'in this library recovered its prior high within a decade; the '
              'Nikkei took until 2024. Carrying this episode is what allows the '
              'detector to represent a burst whose consequence is stagnation '
              'rather than a V-shaped drawdown.')},

    {'id': 'asia_crisis_1997', 'region': 'apac', 'source_url': 'https://www.investopedia.com/terms/a/asian-financial-crisis.asp', 'label': 'Asian financial crisis',
     'anchor': '1996-12', 'event_month': '1997-07', 'type': 'contagion',
     'drawdown': 'baht -50% in 6 months; regional equity/currency collapse',
     'data_spine': 'partial',
     'mechanism': ('currency peg + dollar-funded domestic lending -> reserve '
                   'depletion defending the peg -> forced float -> capital '
                   'flight -> contagion to countries with SIMILAR '
                   'VULNERABILITIES rather than similar geography'),
     'note': ('Thailand floated the baht July 2 1997 after reserves ran out. The '
              'tells were visible 12-18 months earlier: current account deficit '
              'at 8% of GDP, Bangkok office vacancy near 20%, export growth '
              'already broken by China\'s 1994 devaluation. Contagion then ran '
              'by VULNERABILITY PROFILE -- Indonesia, Malaysia, Philippines, '
              'then Korea in Jan 1998 -- which is the same logic the GPI wheel '
              'applies to hubs. This is the only cross-country episode in the '
              'library.')},

    {'id': 'carry_unwind_2024', 'region': 'apac', 'source_url': 'https://www.investopedia.com/terms/c/currencycarrytrade.asp', 'label': 'Yen carry-trade unwind',
     'anchor': '2024-06', 'event_month': '2024-08', 'type': 'stress_event',
     'drawdown': '-12% Nikkei in one session (Aug 5 2024); global equity spillover',
     'data_spine': 'partial',
     'mechanism': ('funding-currency appreciation -> leveraged carry positions '
                   'unwound -> forced selling in UNRELATED assets -> volatility '
                   'transmitted globally from a domestic policy move'),
     'note': ('The recent, live-relevance case. A BOJ rate move plus yen '
              'strength unwound carry positions and transmitted a Japanese '
              'policy decision into a worldwide equity drawdown within days. '
              'Directly connected to the Nikkei/yen divergence read on '
              'japan-stability.html: STRONG yen + falling equities is this '
              'signature, and it is IMPORTED rather than domestic.')},

    {'id': 'tohoku_2011', 'region': 'apac', 'source_url': 'https://en.wikipedia.org/wiki/2011_T%C5%8Dhoku_earthquake_and_tsunami', 'label': 'Tohoku earthquake / Fukushima',
     'anchor': '2011-01', 'event_month': '2011-03', 'type': 'exogenous_shock',
     'drawdown': '-16% Nikkei in 2 sessions',
     'data_spine': 'partial',
     'note': ('NULL CASE, deliberately included. A magnitude-9 earthquake has no '
              'market pre-signal and never will. It is in the library to keep '
              'the detector honest about its own limits: when a natural disaster '
              'moves an index, this module has nothing to say and the GPI '
              'kinetic and humanitarian axes are the read. Absence of a market '
              'warning is not absence of risk.')},
    # ══════════════════════════════════════════════════════════════════
    # v1.4.0 (Oct 5 2026) -- GEOGRAPHIC FILL
    # The library was 10 US episodes, 4 Japan and 1 Asia-wide: it tracked the
    # DAX and the FTSE with no European episode to compare them against, and
    # had nothing at all from the Middle East, Africa or Latin America. These
    # eight close that gap. Same honesty rule as the Jul 26 additions -- the
    # feature spine is US-built (SPX, VIX, FRED spreads, CAPE), so non-US
    # episodes are scored on PARTIAL features and say so. 1973 predates the
    # spine entirely and is marked 'none': it is in the library as a documented
    # MECHANISM, not as a backtestable read.
    # ══════════════════════════════════════════════════════════════════
    {'id': 'oil_shock_1973', 'region': 'me',
     'source_url': 'https://www.investopedia.com/terms/1/1973-availability-crisis.asp',
     'label': 'OPEC oil embargo', 'anchor': '1973-09', 'event_month': '1973-10',
     'type': 'exogenous_shock', 'drawdown': '-48% SPX to Oct 1974',
     'data_spine': 'none',
     'mechanism': ('commodity supply shock -> input-cost inflation -> policy '
                   'tightening into a slowing economy -> multiple compression'),
     'note': ('The canonical commodity-to-equity transmission, and the reason '
              'the commodity layer sits beside this detector rather than under '
              'it. NOT BACKTESTABLE: the feature spine does not reach 1973. It '
              'is here as a documented mechanism -- when the commodity layer '
              'shows a supply shock and the rates picture is tightening, this '
              'is the shape that pairing has taken before.')},
    {'id': 'erm_1992', 'region': 'europe',
     'source_url': 'https://www.investopedia.com/terms/b/black-wednesday.asp',
     'label': 'ERM crisis / Black Wednesday', 'anchor': '1992-06', 'event_month': '1992-09',
     'type': 'stress_event', 'drawdown': 'GBP -15% vs DEM in weeks; FTSE recovered within months',
     'data_spine': 'partial',
     'mechanism': ('fixed exchange-rate commitment -> divergent domestic '
                   'conditions -> reserves spent defending the peg -> '
                   'speculative attack -> peg abandoned'),
     'note': ('The template for every currency-peg break since. Note the shape: '
              'the EQUITY drawdown was small and brief while the CURRENCY event '
              'was enormous. An equity-only detector would have called this '
              'quiet, which is precisely why the platform reads FX and rates '
              'alongside the tape rather than after it.')},
    {'id': 'mexico_1994', 'region': 'wha',
     'source_url': 'https://www.investopedia.com/terms/t/tequilaeffect.asp',
     'label': 'Mexican peso / Tequila crisis', 'anchor': '1994-09', 'event_month': '1994-12',
     'type': 'contagion', 'drawdown': 'MXN -50%; EM equity contagion into 1995',
     'data_spine': 'partial',
     'mechanism': ('short-term foreign-currency debt -> reserve drain -> '
                   'devaluation -> contagion to unrelated emerging markets'),
     'note': ('The first modern demonstration that a single mid-size emerging '
              'market can reprice every other one regardless of fundamentals. '
              'Mexico carries a financial pulse on this platform; the mechanism '
              'is a live read, not only a historical one.')},
    {'id': 'asia_ruble_1998', 'region': 'europe',
     'source_url': 'https://www.investopedia.com/terms/r/russian-financial-crisis.asp',
     'label': 'Russian default / ruble devaluation', 'anchor': '1998-05', 'event_month': '1998-08',
     'type': 'contagion', 'drawdown': 'RTS -90% over 1998; triggered the LTCM failure',
     'data_spine': 'partial',
     'mechanism': ('commodity revenue collapse -> fiscal strain -> sovereign '
                   'default and devaluation -> leveraged-fund failure abroad'),
     'note': ('The companion to LTCM, filed separately because the ORIGIN was a '
              'commodity exporter and the TRANSMISSION was leverage in New York. '
              'Oil fell under $11/bbl before the default. Russia is a resident '
              'hub on this platform and still a commodity exporter: the first '
              'half of this mechanism is permanently live.')},
    {'id': 'eurozone_2011', 'region': 'europe',
     'source_url': 'https://www.investopedia.com/terms/e/european-sovereign-debt-crisis.asp',
     'label': 'Eurozone sovereign debt crisis', 'anchor': '2011-04', 'event_month': '2011-11',
     'type': 'contagion', 'drawdown': '-27% Euro Stoxx; Greek 10y above 30%',
     'data_spine': 'partial',
     'mechanism': ('sovereign solvency doubt -> domestic banks holding that '
                   'sovereign debt reprice -> credit contraction -> deeper '
                   'fiscal strain (the doom loop) -> contagion across a shared '
                   'currency with no shared fiscal backstop'),
     'note': ('Resolved by a verbal commitment -- "whatever it takes", Jul 2012 '
              '-- before a single bond was bought. Worth holding beside any '
              'read that treats central-bank credibility as a constant rather '
              'than as the variable it is. Greece carries both a rhetoric '
              'tracker and a financial pulse here.')},
    {'id': 'nenegate_2015', 'region': 'africa',
     'source_url': 'https://en.wikipedia.org/wiki/Nenegate',
     'label': 'South Africa "Nenegate"', 'anchor': '2015-11', 'event_month': '2015-12',
     'type': 'stress_event', 'drawdown': 'ZAR -10% in 3 sessions; bank equities -20%',
     'data_spine': 'partial',
     'mechanism': ('institutional-credibility shock -> immediate currency and '
                   'sovereign-bond repricing -> partial reversal when '
                   'credibility is restored'),
     'note': ('The library\'s only Africa-origin episode, and it earns its place '
              'on mechanism rather than magnitude: a single personnel decision '
              'repriced a G20 currency within hours, and reversing the decision '
              'reversed most of the move within days. This is the cleanest '
              'available example of markets pricing INSTITUTIONS rather than '
              'fundamentals -- the same question the conflict-repricing '
              'detector asks of a theatre.')},
    {'id': 'turkey_2018', 'region': 'europe',
     'source_url': 'https://en.wikipedia.org/wiki/2018%E2%80%932022_Turkish_currency_and_debt_crisis',
     'label': 'Turkish lira crisis', 'anchor': '2018-05', 'event_month': '2018-08',
     'type': 'contagion', 'drawdown': 'TRY -40% in 2018; brief EM and European bank contagion',
     'data_spine': 'partial',
     'mechanism': ('foreign-currency corporate debt -> policy refusing to raise '
                   'rates into the shock -> currency decline -> foreign lender '
                   'exposure repriced abroad'),
     'note': ('Filed under Europe to match the platform taxonomy, where Turkey '
              'is a resident hub on the Europe backend. The distinguishing '
              'feature is a policy reaction that AMPLIFIED rather than absorbed '
              'the shock -- so the readable variable was political, not '
              'economic, and the rhetoric layer saw it before the tape did.')},
    {'id': 'uk_gilt_2022', 'region': 'europe',
     'source_url': 'https://www.investopedia.com/what-is-ldi-6826143',
     'label': 'UK gilt / LDI crisis', 'anchor': '2022-08', 'event_month': '2022-09',
     'type': 'stress_event', 'drawdown': '30y gilt yield +130bp in 4 sessions; GBP to a record low',
     'data_spine': 'partial',
     'mechanism': ('fiscal announcement -> sovereign yields gap higher -> '
                   'collateral calls on leveraged pension liability-driven '
                   'investment -> forced gilt selling -> yields higher still '
                   '(the doom loop) -> emergency central-bank buying'),
     'note': ('The fastest episode in the library -- days, not months -- and the '
              'only one where a central bank bought bonds while actively '
              'tightening, because the alternative was pension-fund insolvency. '
              'The leverage was legal, regulated, and invisible on every '
              'public market screen until it detonated. The standing lesson: '
              'this detector reads PRICES, and hidden leverage has no price '
              'until it is unwinding. Absence of a market warning is not '
              'absence of risk.')},
    # Nov 11 2026 -- the first episode where a STABLECOIN was the exit.
    {'id': 'ueno_paraguay_2026', 'region': 'wha',
     'source_url': 'https://www.scmp.com/news/world/americas/article/3373458/paraguays-president-pena-resigns-under-mounting-pressure-bank-collapse',
     'label': 'Paraguay: ueno bank failure', 'anchor': '2026-10', 'event_month': '2026-11',
     'type': 'stress_event', 'drawdown': 'guaraní about -10% vs USD in a week; ~3M depositors cut off; president removed',
     'data_spine': 'partial',
     'mechanism': ('a fast-growing digital bank fails a solvency test -> central-bank '
                   'resolution cuts depositors off (public pension and health funds '
                   'inside) -> currency slides as people buy dollars -> stablecoins '
                   'trade at a premium as the exit the banks cannot block -> the '
                   'head of state falls within days'),
     'note': ('Paraguay\'s central bank opened resolution of ueno bank on Nov 2 2026 '
              '(solvency below half the legal minimum); nearly 3 million customers and '
              'about US$850M of public-sector deposits were caught. The guaraní went '
              'from ~5,900 to ~6,500 per dollar (Oct 30 -> Nov 5) and USDT traded above '
              'the official rate. President Peña offered his resignation Nov 5 and was '
              'removed. Two things make it worth carrying: a bank failure toppled a '
              'government in under a week, and crypto was the release valve -- the '
              'premium on USDT is a price on distrust that no bank statement shows. '
              'Small market, big mechanism; Paraguay is also Taiwan\'s last South '
              'American ally, so who lends it the money matters beyond markets.')},

    # Nov 22 2026 -- added PROVISIONAL (Rachel: "my spidy sense is we will look
    # back at this as something to add to our library for future comparisons").
    # Dec 5 2026 REVIEW: CONFIRMED. Credit HELD -- high-yield ETFs steady through
    # the Nvidia hearings, the S&P 500 ~7% off its high two weeks later -- so this
    # is a repricing of hopes, filed beside 2018 and 2022, NOT beside 2008. Still
    # unfolding (Nvidia delayed its 10-Q on Dec 4), so match_after keeps it out
    # of similarity matching until 2027-03: until then the current market would
    # simply match itself.
    {'id': 'ai_unwind_2026', 'region': 'wha', 'match_after': '2027-03',
     'source_url': 'https://theglassdesk.substack.com/p/weekly-market-review-nov-20-2026',
     'label': 'AI-leader unwind (Nov 2026)', 'anchor': '2026-10', 'event_month': '2026-11',
     'type': 'correction',
     'drawdown': 'week of Nov 16-20: Nasdaq -10%, S&P -8.6% (-11.6% from the Oct record), NVIDIA -23%, VIX 35.9',
     'data_spine': 'full',
     'mechanism': ('the market\'s most concentrated leader loses its founder-CEO (Nov 12) and then faces '
                   'a reported SEC accounting inquiry (Nov 20) -> chip stocks fall twice as hard as the '
                   'market -> near-term fear inverts the VIX curve -> forced selling takes gold, silver and '
                   'crypto down WITH stocks -> bonds rally and oil falls (slowdown priced) while the Fed is '
                   'still expected to hike -> credit holds'),
     'note': ('Reviewed Dec 5 2026: CREDIT HELD -- a repricing of hopes (beside 2018 / 2022), not a funding '
              'crisis (2008). Weekly fear fingerprint from market_week.py: ai_unwind, panic, forced_selling, '
              'growth_scare, no_fed_put, dollar_squeeze, global_contagion. Still unfolding: Nvidia delayed its '
              'quarterly filing on Dec 4. Re-check at the March 2027 match_after date: if credit has cracked by '
              'then, re-file beside 2008.')},

    # ════════════════════════════════════════════════════════════════════
    # GEOPOLITICAL EPISODES (Dec 5 2026 library review)
    # ════════════════════════════════════════════════════════════════════
    # The library had one war-shaped episode (the 1973 embargo) for a platform
    # whose whole subject is war-shaped pressure. These four are where the
    # rhetoric and kinetic layers SAW IT FIRST and the tape followed -- which
    # is the reading Asifah exists to make. None is a null case: each had a
    # visible geopolitical build-up, even where the market did not.
    {'id': 'gulf_war_1990', 'region': 'me',
     'source_url': 'https://en.wikipedia.org/wiki/1990_oil_price_shock',
     'label': 'Iraq invades Kuwait / 1990 oil shock', 'anchor': '1990-06', 'event_month': '1990-08',
     'type': 'stress_event',
     'drawdown': 'oil more than doubled (about $17 in July to above $40 in October); S&P 500 about -20% Jul-Oct',
     'data_spine': 'full',
     'mechanism': ('troops mass on a border while the market reads it as posturing -> invasion on 2 Aug '
                   '-> oil doubles in weeks -> an economy already slowing tips into recession -> stocks '
                   'fall a fifth -> recovery only once the war\'s end is in sight (Jan 1991)'),
     'note': ('The closest historical shape to a Gulf supply shock: the geopolitical build-up was public for '
              'weeks (Iraqi troops on the Kuwaiti border in late July) and the market priced little of it '
              'until the tanks moved. The lesson for this detector: an oil-driven stress event can arrive with '
              'calm market conditions -- the warning lives in the kinetic and rhetoric layers, not here.')},
    {'id': 'lebanon_2019', 'region': 'me',
     'source_url': 'https://en.wikipedia.org/wiki/Lebanese_liquidity_crisis',
     'label': 'Lebanon: banking collapse and peg break', 'anchor': '2019-08', 'event_month': '2019-10',
     'type': 'stress_event',
     'drawdown': 'lira lost over 90% against the dollar on the parallel market; first-ever Eurobond default (Mar 2020)',
     'data_spine': 'partial',
     'mechanism': ('a decades-old dollar peg funded by ever-higher deposit rates -> dollar inflows stop -> '
                   'a parallel exchange rate appears -> protests (17 Oct) and a two-week bank closure -> '
                   'informal capital controls trap deposits -> sovereign default -> the currency collapses '
                   'and the middle class with it'),
     'note': ('The textbook PEG-EDGE episode, and the one most relevant to the platform\'s Lebanon work: the '
              'crisis was visible in a parallel exchange rate months before any official price moved, because '
              'the official rate was held fixed. The standing lesson: when a peg holds, the stress shows up in '
              'the gap between the official and street rates -- not in the official rate. Carried for pattern '
              'matching; the data spine (US series) cannot backtest it.')},
    {'id': 'ukraine_2022', 'region': 'europe',
     'source_url': 'https://en.wikipedia.org/wiki/Economic_impact_of_the_Russian_invasion_of_Ukraine',
     'label': 'Russia invades Ukraine / energy shock', 'anchor': '2022-01', 'event_month': '2022-02',
     'type': 'stress_event',
     'drawdown': 'Brent briefly above $130 (Mar 2022); European gas prices at records (Aug 2022)',
     'data_spine': 'full',
     'mechanism': ('months of troop build-up and public warnings -> invasion on 24 Feb -> sanctions and '
                   'self-sanctioning cut Russian supply -> oil and European gas spike -> inflation broadens '
                   '-> central banks tighten faster -> a market already falling from its 2021 top falls further'),
     'note': ('A war shock landing on a market already rolling over (see everything_2021, one month earlier): '
              'the two are hard to separate on the tape, which is itself the lesson -- a geopolitical shock '
              'and a valuation unwind can share a quarter. Europe carried the energy cost; the US carried the '
              'rate cost.')},
    {'id': 'svb_2023', 'region': 'wha',
     'source_url': 'https://en.wikipedia.org/wiki/2023_United_States_banking_crisis',
     'label': 'SVB / US regional bank crisis', 'anchor': '2023-01', 'event_month': '2023-03',
     'type': 'stress_event',
     'drawdown': 'US bank stocks down about a quarter in March; S&P 500 under -10%; Credit Suisse rescued by UBS',
     'data_spine': 'full',
     'mechanism': ('fast rate rises leave long bonds underwater on bank balance sheets -> uninsured, '
                   'concentrated depositors run in hours (10 Mar) -> two more US banks fail -> contagion '
                   'reaches Credit Suisse -> emergency lending facility and a forced merger stop the run'),
     'note': ('The modern template for a DIGITAL bank run -- deposits left by app in hours. Kept beside '
              'Paraguay\'s ueno (Nov 2026), where the same speed toppled a government. Like the UK gilt '
              'crisis, the leverage was a rate exposure that had no market price until it was forced.')},
]

CONTROL_MONTHS = ['1995-06', '2004-06', '2013-06', '2016-06']


def _active_set(features):
    return sorted(k for k, v in features.items() if v is True)


def _jaccard(a, b):
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def seed_episode_library(data):
    """Compute feature sets + composite at each episode anchor month."""
    library = []
    for ep in EPISODES:
        feats, detail = compute_features(data, ep['anchor'])
        mults = compute_multipliers(data, ep['anchor'])
        score, band = compute_composite(feats, mults)
        library.append({
            **ep,
            'active_features': _active_set(feats),
            'features_unavailable': sorted(k for k, v in feats.items() if v is None),
            'composite': score, 'band': band,
        })
    _redis_set(LIBRARY_KEY, {'seeded_at': datetime.now(timezone.utc).isoformat(),
                             'version': VERSION, 'episodes': library})
    return library


SELF_MATCH_MONTHS = 12
MIN_SHARED = 2          # one shared condition is a reading, not a pattern
STRONG_SHARED = 3


def _too_recent(ep, now_month):
    """An episode is scored on US conditions in its anchor month. When that month
    is less than a year back, the market is being compared with itself: in
    December 2026 the "closest episode" was Paraguay's bank failure, whose
    conditions are those of the US market in October 2026."""
    a = ep.get('anchor') or ep.get('event_month') or ''
    return len(a) >= 7 and _months_between(a[:7], now_month) < SELF_MATCH_MONTHS


def similarity_matches(current_active, library, top_n=3, now_month=None):
    now_month = now_month or datetime.now(timezone.utc).strftime('%Y-%m')
    scored = []
    for ep in library:
        if ep.get('provisional'):
            continue                     # v1.6.1: unreviewed / still unfolding -- never a match
        if _too_recent(ep, now_month):
            continue
        if ep.get('match_after') and now_month < ep['match_after']:
            continue                     # v1.7.0: reviewed but too recent -- the market would match itself
        j = _jaccard(current_active, ep.get('active_features', []))
        scored.append({'id': ep['id'], 'label': ep['label'],
                       'region': ep.get('region', 'wha'),   # v1.4.0
                       'type': ep['type'], 'event_month': ep['event_month'],
                       'drawdown': ep['drawdown'],
                       'similarity_pct': round(j * 100, 0),
                       'episode_features': ep.get('active_features', []),
                       # mechanism/data_spine carry the SO WHAT and the honesty
                       # caveat through to the prose layer.
                       'mechanism': ep.get('mechanism'),
                       'source_url': ep.get('source_url'),
                       'data_spine': ep.get('data_spine', 'full'),
                       'note': ep.get('note')})
    # Dec 27 2026: 1 shared condition out of 1 is "100%". Matches on at least
    # MIN_SHARED conditions come first, whatever the percentage says.
    _cur = set(current_active or [])
    _n = lambda x: len(_cur & set(x.get('episode_features') or []))
    scored.sort(key=lambda x: (-(_n(x) >= MIN_SHARED), -x['similarity_pct'], -_n(x)))

    # OVERLAP DETAIL (Jul 26 2026). The percentage alone is not legible: 33%
    # tells a reader nothing about WHICH features matched. Emitting the shared
    # and unshared sets lets the frontend draw a grid, and -- more importantly
    # -- makes a WEAK match look weak. A smoothed price chart of "now vs 1987"
    # would imply the whole shape matches when only a third of the features do,
    # which is exactly the eyeball-pattern-matching the estimative discipline
    # exists to prevent.
    cur = set(current_active or [])
    for m in scored[:top_n]:
        ep_feats = set(m.get('episode_features') or [])
        m['overlap'] = {
            'shared':      sorted(cur & ep_feats),
            'now_only':    sorted(cur - ep_feats),
            'then_only':   sorted(ep_feats - cur),
            'shared_n':    len(cur & ep_feats),
            'union_n':     len(cur | ep_feats),
        }
    return scored[:top_n]


# ------------------------------------------------------------
# BACKTEST -- the receipts. Monthly timeline 1992->present;
# per-episode lead times COMPUTED (first month the band reached
# elevated/high before each labeled event); control months verified.
# ------------------------------------------------------------
def _track_record(timeline, spx):
    """How often the index fell after elevated months, beside normal months.

    Dec 27 2026. The backtest listed lead times for the episodes it knew and
    never counted false alarms. Elevated here means elevated, high or critical.
    Falls are measured from that month's close to the lowest monthly close in
    the window, so a short dip inside a month is missed."""
    months = [t['month'] for t in timeline]

    def share(rows, horizon, cut):
        hit = n = 0
        for m in rows:
            after = [spx.get(_month_shift(m, i)) for i in range(1, horizon + 1)]
            if None in after or not spx.get(m):
                continue                    # the window is not over yet
            n += 1
            hit += min(after) <= spx[m] * (1 - cut / 100.0)
        return {'months': n, 'fell': hit, 'pct': round(100.0 * hit / n) if n else None}

    up = [t['month'] for t in timeline if t['band'] != 'normal']
    calm = [t['month'] for t in timeline if t['band'] == 'normal']
    windows = {}
    for key, horizon, cut in (('fall_10_in_12m', 12, 10), ('fall_20_in_24m', 24, 20)):
        windows[key] = {'after_elevated': share(up, horizon, cut), 'after_normal': share(calm, horizon, cut)}
    a, b = windows['fall_10_in_12m'], windows['fall_20_in_24m']
    text = ''
    if all(w[k]['pct'] is not None for w in (a, b) for k in w):
        gap = a['after_elevated']['pct'] - a['after_normal']['pct']
        text = ('Record since %s: the S&P 500 fell 10%% or more within a year after %d%% of elevated months '
                'and %d%% of normal months. It fell 20%% or more within two years after %d%% and %d%%. %s'
                % (months[0][:4], a['after_elevated']['pct'], a['after_normal']['pct'],
                   b['after_elevated']['pct'], b['after_normal']['pct'],
                   'An elevated reading alone has said little about the next year.' if gap < 10 else
                   'Most elevated months were still not followed by a fall within a year.'
                   if a['after_elevated']['pct'] < 50 else ''))
    return {'elevated_months': len(up), 'normal_months': len(calm), 'windows': windows, 'text': text.strip()}


def run_backtest(data, start='1992-01'):
    spx = data.get('spx') or {}
    months = [m for m in _months_range(spx) if m >= start]
    timeline = []
    for m in months:
        feats, _ = compute_features(data, m)
        mults = compute_multipliers(data, m)
        score, band = compute_composite(feats, mults)
        timeline.append({'month': m, 'score': score, 'band': band,
                         'active': _active_set(feats)})
    by_month = {t['month']: t for t in timeline}

    # Granularity self-check (v1.0.1): the bug this catches is Yahoo
    # silently degrading to quarterly bars. Median month-gap must be 1.
    gaps = []
    for a, b in zip(months, months[1:]):
        ya, ma = int(a[:4]), int(a[5:7])
        yb, mb = int(b[:4]), int(b[5:7])
        gaps.append((yb * 12 + mb) - (ya * 12 + ma))
    median_gap = statistics.median(gaps) if gaps else None
    if median_gap and median_gap > 1:
        print(f'[Market BlackSwan] WARNING: median month gap {median_gap} '
              f'-- data is NOT monthly; results unreliable')

    # Computed lead times (v1.0.1: index-based walk over the ACTUAL
    # timeline -- gap-tolerant): step back through evaluated months while
    # the band stays >= elevated; lead = months covered by that run.
    BAND_RANK = {'normal': 0, 'elevated': 1, 'high': 2, 'critical': 3}
    episode_reads = []
    spine_start = timeline[0]['month'] if timeline else None
    for ep in EPISODES:
        if ep.get('provisional'):
            continue                     # v1.6.1: no lead-time read for an event still unfolding
        ev = ep['event_month']
        prior = [t for t in timeline if t['month'] < ev]
        if not prior:
            # OUTSIDE THE DATA SPINE (fixed Jul 26 2026). This previously said
            # `continue`, which SILENTLY DROPPED the episode from the library
            # table -- Black Monday 1987 has been invisible since launch for
            # this reason, and Plaza 1985 / Nikkei 1989 would have vanished the
            # same way. An episode we cannot backtest is not an episode that
            # did not happen; dropping it hides a limitation instead of
            # reporting one. It now appears WITH the reason it has no lead time.
            episode_reads.append({
                'id': ep['id'], 'label': ep['label'], 'type': ep['type'],
                'region': ep.get('region', 'wha'),   # v1.4.0 -- drives the page's region tabs
                'source_url': ep.get('source_url'),
                'event_month': ev,
                'lead_months_at_elevated_plus': None,
                'peak_band_in_lead_window': None,
                'band_at_event': None, 'score_at_event': None,
                'outside_data_spine': True,
                'expectation': (f'Outside the backtest window -- the feature '
                                f'series begin {spine_start or "later"}, so this '
                                f'episode cannot be scored. It is carried for '
                                f'pattern MATCHING, not lead-time evidence.'),
                'drawdown': ep.get('drawdown'),
                'note': ep.get('note'),
            })
            continue
        lead = 0
        peak_band = 'normal'
        for t in reversed(prior):
            if BAND_RANK[t['band']] >= 1:
                lead += 1
                if BAND_RANK[t['band']] > BAND_RANK[peak_band]:
                    peak_band = t['band']
            else:
                break
        at_event = by_month.get(ev) or prior[-1]
        episode_reads.append({
            'id': ep['id'], 'label': ep['label'], 'type': ep['type'],
            'region': ep.get('region', 'wha'),   # v1.4.0 -- drives the page's region tabs
            'source_url': ep.get('source_url'),
            'outside_data_spine': False,
            'event_month': ev,
            'lead_months_at_elevated_plus': lead,
            'peak_band_in_lead_window': peak_band,
            'band_at_event': at_event.get('band'),
            'score_at_event': at_event.get('score'),
            'expectation': ('pre-signal expected' if ep['type'] == 'bubble_burst'
                            else 'NULL CASE -- little/no pre-signal expected'
                            if ep['type'] == 'exogenous_shock' else 'partial pre-signal plausible'),
        })

    # CHRONOLOGICAL ORDER (Jul 26 2026). The five non-US episodes were appended
    # to EPISODES rather than interleaved, so the table read 1987 -> 2022 and
    # then jumped back to 1989. A reader scanning the 2008 era would stop before
    # ever reaching the Asian crisis. Sorting here rather than reordering the
    # EPISODES constant keeps the constant grouped by provenance (US block, then
    # the non-US additions with their shared caveat) while the OUTPUT reads as
    # a timeline.
    episode_reads.sort(key=lambda e: e.get('event_month') or '')

    control_reads = []
    for m in CONTROL_MONTHS:
        if m in by_month:
            t = by_month[m]
            control_reads.append({'month': m, 'band': t['band'], 'score': t['score'],
                                  'pass': t['band'] == 'normal'})

    # Compact per-year band strip: worst band each year (N/E/H/C)
    strip = {}
    for t in timeline:
        y = t['month'][:4]
        rank = {'normal': 0, 'elevated': 1, 'high': 2, 'critical': 3}[t['band']]
        strip[y] = max(strip.get(y, 0), rank)
    band_strip = {y: 'NEHC'[r] for y, r in sorted(strip.items())}
    # Jan 1 2027: the S&P 500 at the end of each year, so the page can draw what the
    # market did above the yearly warning strip. The newest year is the last month read.
    closes = {}
    for m in months:
        if spx.get(m):
            closes[m[:4]] = round(float(spx[m]), 1)

    return {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'version': VERSION,
        'start': start,
        'months_evaluated': len(timeline),
        'granularity_median_month_gap': median_gap,
        'granularity_ok': bool(median_gap == 1),
        'era_note': ('Pre-2000 episodes are scored on fewer available '
                     'features (RSP/SMH/XLF and VIX/FRED series start '
                     'later) -- lead times across eras are comparable in '
                     'direction, not magnitude.'),
        'episode_reads': episode_reads,
        'control_reads': control_reads,
        'track_record': _track_record(timeline, spx),
        'band_strip_by_year': band_strip,
        'spx_by_year': closes,
        'spx_last_month': months[-1] if months else None,
        'timeline': timeline,
        'disclaimer': DISCLAIMER,
    }


# ------------------------------------------------------------
# LAG-STATEMENT PROSE (the canonical template, locked Jun 12 2026)
# ------------------------------------------------------------
def _shared_n(m):
    return ((m or {}).get('overlap') or {}).get('shared_n', 0)


def _lag_prose(matches, backtest):
    if not matches:
        return None
    leads = {e['id']: e for e in (backtest or {}).get('episode_reads', [])}
    lines = []
    for mt in matches:
        if mt['similarity_pct'] < 40 or _shared_n(mt) < MIN_SHARED or mt['type'] not in ('bubble_burst', 'crash'):
            continue
        lead = leads.get(mt['id'], {}).get('lead_months_at_elevated_plus')
        if lead:
            lines.append(f"Current convergence is {mt['similarity_pct']:.0f}% similar to the "
                         f"pattern preceding the {mt['label']} ({mt['event_month']}); in that "
                         f"episode, comparable readings preceded the event by approximately "
                         f"{lead} months ({mt['drawdown']}).")
        else:
            lines.append(f"Current convergence is {mt['similarity_pct']:.0f}% similar to the "
                         f"pattern preceding the {mt['label']} ({mt['event_month']}, "
                         f"{mt['drawdown']}).")
    if not lines:
        return None
    return ' '.join(lines) + ' ' + analog_tail()


# ------------------------------------------------------------
# SO-WHAT LAYER (Jul 26 2026)
# ------------------------------------------------------------
# _lag_prose above answers "how similar, and how long did that one take."
# It does NOT answer "so what" -- which is what a desk officer actually needs.
#
# The Israeli-defense example is the diagnostic: the page correctly flagged a
# post-Oct-7 analog and then stopped. The reader was told a pattern MATCHED but
# never told what the pattern MEANT, so the finding died on the page.
#
# THE DISCIPLINE, and it is the whole design constraint:
#   ALLOWED   -- state what the analog's MECHANISM was, and what interval
#                elapsed in THAT episode. Both are historical fact.
#   FORBIDDEN -- project that interval forward. "Historically this configuration
#                preceded X by N months" is checkable; "expect a correction
#                within six months" is a forecast wearing a hedge.
#
# The difference is not stylistic. The first statement can be falsified against
# the record; the second cannot be falsified until it is too late to matter.

# What each episode TYPE means for a reader, once matched. This is the layer
# that turns "33% similar to 1987" into something actionable.
_TYPE_SO_WHAT = {
    'bubble_burst': (
        'Bubble-burst analogs describe a market that repriced its own '
        'assumptions rather than reacting to an outside event. The tell is that '
        'the drawdown needed no trigger -- which is why waiting for one is the '
        'characteristic mistake.'),
    'policy_induced_bubble': (
        'Policy-induced analogs are the ones a valuation-only reading MISSES. '
        'The bubble was the policy RESPONSE to an external shock, not the shock. '
        'Watch the response, not the shock: currency moves and the central-bank '
        'reaction to them are the mechanism, and the equity index is downstream '
        'of both.'),
    'contagion': (
        'Contagion analogs spread by VULNERABILITY PROFILE, not geography. The '
        'question is not "who is near the stressed market" but "who shares its '
        'funding structure" -- external deficit, dollar-funded domestic lending, '
        'a defended peg. That is a cross-country convergence read, and it is the '
        'same logic the GPI applies to hub networks.'),
    'crash': (
        'Crash analogs are fast and mechanical -- structure and forced selling '
        'rather than fundamentals. Lead times are short and pre-signals thin.'),
    'stress_event': (
        'Stress-event analogs transmit through POSITIONING rather than '
        'fundamentals: leverage in one place forces selling somewhere unrelated. '
        'The affected market is often not the source market, so read the funding '
        'currency and the crowded trade, not the index that fell.'),
    'correction': (
        'Correction analogs resolved without structural damage. Their value is '
        'as a NEGATIVE control -- they show what elevated readings look like '
        'when nothing breaks, which is most of the time.'),
    'exogenous_shock': (
        'Exogenous analogs are NULL CASES and are in the library on purpose. '
        'Earthquakes, attacks and pandemics carry no market pre-signal. If the '
        'closest match is exogenous, the honest read is that this module has '
        'little to say and the GPI kinetic and humanitarian axes are the watch. '
        'Absence of a market warning is not absence of risk.'),
}


def _build_so_what(matches, backtest, active_features, band):
    """The 'so what' a desk officer needs, built from matched analogs.

    Returns a dict, not a string -- the frontend renders the pieces separately
    and the GPI can consume `headline` alone.
    """
    if not matches:
        return None
    top = matches[0]
    leads = {e['id']: e for e in (backtest or {}).get('episode_reads', [])}
    sim = top.get('similarity_pct', 0)

    # Below 30% overlap the "closest" analog is closest by default, not by
    # resemblance. Saying so is more useful than naming it.
    if sim < 30 or _shared_n(top) < MIN_SHARED:
        return {
            'headline': 'No close historical analog this cycle.',
            'body': (f'The nearest episode ({top.get("label")}) shares '
                     f'{_shared_n(top)} condition(s) with today. That is too '
                     f'little for a comparison. Present conditions are not well '
                     f'described by anything in the library.'),
            'mechanism': None, 'watch': None, 'confidence': 'no_analog',
        }

    parts = []

    # 0. MATCH QUALITY, IN THIS BLOCK'S OWN VOICE (Jul 26 2026).
    # so_what and match_strength sit inches apart on the page. so_what was
    # opening confidently ("Closest analog: Black Monday") while match_strength
    # said "not close matches" -- both correct at 33%, but they read as
    # disagreeing, and the confident one comes first. A thin match is now
    # flagged HERE, before the mechanism, so the framing arrives before the
    # content it frames.
    thin = sim < 45
    if thin:
        parts.append(f'Read this as CONTEXT, not as a fit: at {sim:.0f}% feature '
                     f'overlap the resemblance is thin, and the mechanism below '
                     f'describes what that episode was rather than what this one is.')

    # 1. WHAT THIS PATTERN IS -- type-level meaning.
    type_txt = _TYPE_SO_WHAT.get(top.get('type'))
    if type_txt:
        parts.append(type_txt)

    # 2. THE MECHANISM -- the causal chain of the matched episode. This is the
    #    single most useful sentence and most analog readouts omit it.
    mech = top.get('mechanism')
    if mech:
        parts.append(f'In {top.get("label")} the chain ran: {mech}.')

    # 3. WHAT HAPPENED NEXT -- historical fact, stated as history.
    lead = leads.get(top.get('id'), {}).get('lead_months_at_elevated_plus')
    if lead:
        parts.append(f'In that episode, comparable readings appeared about '
                     f'{lead} months before the event ({top.get("drawdown")}). '
                     f'That is what happened THEN, not a projection.')
    elif top.get('drawdown'):
        parts.append(f'That episode resolved as {top.get("drawdown")}.')

    # 4. THE HONESTY CAVEAT -- partial-spine episodes are weaker evidence.
    if top.get('data_spine') == 'partial':
        parts.append('Note: this episode is scored on PARTIAL features -- the '
                     'series behind this detector are US, so a non-US analog '
                     'matches on fewer dimensions and is weaker evidence than '
                     'the percentage alone suggests.')

    # 5. WHAT WOULD CONFIRM OR DENY -- turns a read into something checkable.
    watch = _analog_watch(top.get('type'), top.get('id'))

    return {
        'headline': ((f'Nearest analog (thin match): {top.get("label")} '
                      f'\u2014 {sim:.0f}% feature overlap, '
                      f'{top.get("type", "").replace("_", " ")}.')
                     if thin else
                     (f'Closest analog: {top.get("label")} '
                      f'({sim:.0f}% feature overlap, '
                      f'{top.get("type", "").replace("_", " ")}).')),
        'body': ' '.join(parts),
        'mechanism': mech,
        'watch': watch,
        'confidence': ('partial_spine' if top.get('data_spine') == 'partial'
                       else 'full_spine'),
        'analog_id': top.get('id'),
        'similarity_pct': sim,
    }


def _analog_watch(ep_type, ep_id):
    """Confirm/deny indicators per analog type. A read the reader cannot check
    is a claim, not an assessment."""
    by_id = {
        'plaza_1985': ('CONFIRM: coordinated intervention language from G7/G20 '
                       'finance channels, a central bank easing INTO currency '
                       'strength, or an official discount rate cut framed as '
                       'export defence. DENY: tightening into the currency move, '
                       'or intervention discussed and declined.'),
        'asia_crisis_1997': ('CONFIRM: reserve drawdown at a pegged central bank, '
                             'external deficit past ~6% of GDP, or a second '
                             'economy with the same funding profile repricing. '
                             'DENY: reserves rebuilding, or the stressed currency '
                             'floating without regional follow-through.'),
        'carry_unwind_2024': ('CONFIRM: funding-currency strength alongside '
                              'falling equities in UNRELATED markets -- the '
                              'positioning tell. DENY: currency strength with '
                              'equities holding, which is ordinary repricing.'),
        'nikkei_1989': ('CONFIRM: tightening into a late-stage asset move plus '
                        'credit growth already rolling over. DENY: policy holding '
                        'while valuations mean-revert on their own.'),
    }
    if ep_id in by_id:
        return by_id[ep_id]
    by_type = {
        'bubble_burst': ('CONFIRM: breadth narrowing while the index holds, and '
                         'leadership rolling over. DENY: breadth broadening, or '
                         'earnings catching up to price.'),
        'exogenous_shock': ('Nothing in this module confirms or denies an '
                            'exogenous event. The GPI kinetic and humanitarian '
                            'axes are the watch.'),
        'correction': ('CONFIRM: stress spreading to funding markets. DENY: '
                       'spreads staying tight -- the ordinary path for a '
                       'correction analog.'),
        'contagion': ('CONFIRM: a second economy with a similar funding profile '
                      'repricing. DENY: stress staying local.'),
        'stress_event': ('CONFIRM: forced selling in assets unrelated to the '
                         'source. DENY: the move staying inside its own market.'),
    }
    return by_type.get(ep_type)


# ------------------------------------------------------------
# GLOBAL MAJORS (Jul 26 2026)
# ------------------------------------------------------------
# The detector has fetched ^N225, ^GDAXI, ^FTSE and ^BSESN since launch, but
# consumed them ONLY as feature F10 (global_sync) and never exposed them. The
# Market Watch frontend already had injectDetectorMajors() waiting on a
# `global_majors` key that nothing emitted -- so four major indices were pulled
# every cycle and rendered nowhere.
#
# Surfacing them here rather than adding a second fetcher keeps ONE source of
# truth: the board and the global_sync feature now read the same numbers, so
# the board cannot disagree with the engine that scores it.

_MAJOR_META = {
    'n225':   {'name': 'Nikkei 225',  'ticker': '^N225',   'region': 'apac',
               'note': 'Tokyo. Exporter-heavy -- a weaker yen mechanically lifts it, '
                       'so read against USD/JPY rather than alone.'},
    'sensex': {'name': 'BSE Sensex',  'ticker': '^BSESN',  'region': 'apac',
               'note': 'Mumbai. India\'s domestic-demand benchmark; less '
                       'export-levered than the other Asian majors.'},
    'dax':    {'name': 'DAX',         'ticker': '^GDAXI',  'region': 'europe',
               'note': 'Frankfurt. Industrial and export weighted -- energy input '
                       'costs and China demand both transmit here first.'},
    'ftse':   {'name': 'FTSE 100',    'ticker': '^FTSE',   'region': 'europe',
               'note': 'London. Heavily commodity and overseas-earnings weighted, '
                       'so it often tracks global rather than UK conditions.'},
    # ── v1.4.0 (Oct 5 2026) ──
    'hsi':    {'name': 'Hang Seng',    'ticker': '^HSI',    'region': 'apac',
               'note': 'Hong Kong. The most liquid venue for mainland Chinese risk '
                       'and the usual first stop when capital wants out of it -- '
                       'read alongside the China rhetoric tracker, not instead of it.'},
    'kospi':  {'name': 'KOSPI',        'ticker': '^KS11',   'region': 'apac',
               'note': 'Seoul. Semiconductor and export heavy, and the only major '
                       'priced inside a live conflict theatre -- the conflict '
                       'repricing read for Korea asks whether this tape still '
                       'flinches when Pyongyang shouts.'},
    'bovespa': {'name': 'Bovespa',     'ticker': '^BVSP',   'region': 'wha',
               'note': 'Sao Paulo. Commodity-levered and the Western Hemisphere\'s '
                       'emerging-market benchmark; moves on China demand and the '
                       'dollar as much as on domestic politics.'},
    'ta35':   {'name': 'TA-35',        'ticker': 'TA35.TA', 'region': 'me',
               'note': 'Tel Aviv. The only equity market inside the Middle East '
                       'theatre with continuous pricing through its own conflict '
                       'episodes -- a direct read on how local capital prices them.'},
}


def _build_global_majors(data):
    """Expose the four majors the detector already fetches.

    Monthly series only -- these feed a monthly feature engine, so the change
    figures are month-over-month and 12-month, NOT daily. Labelled as such:
    presenting a monthly delta as a daily one would be a quiet lie.
    """
    out = {}
    for key, meta in _MAJOR_META.items():
        series = data.get(key)
        if not series:
            continue
        months = sorted(series.keys())
        if len(months) < 2:
            continue
        last, prev = series[months[-1]], series[months[-2]]
        yr_ago = series.get(months[-13]) if len(months) >= 13 else None
        spark = [round(float(series[m]), 2) for m in months[-24:]]
        peak24 = max(spark) if spark else None
        out[key] = {
            'name': meta['name'], 'ticker': meta['ticker'], 'region': meta['region'],
            'note': meta['note'],
            'value': round(float(last), 2),
            'change_pct_1m': round(((last - prev) / prev) * 100, 2) if prev else None,
            'change_pct_12m': (round(((last - yr_ago) / yr_ago) * 100, 2)
                               if yr_ago else None),
            # Distance from the 24-month high is what F10 global_sync keys on --
            # surfacing it lets the reader see the feature, not just its output.
            'pct_from_24m_high': (round(((last - peak24) / peak24) * 100, 2)
                                  if peak24 else None),
            'within_5pct_of_24m_high': (bool(peak24 and ((peak24 - last) / peak24) <= 0.05)),
            'sparkline': spark,
            'cadence': 'monthly',
            'as_of': months[-1],
        }
    if out:
        near = [v['name'] for v in out.values() if v['within_5pct_of_24m_high']]
        out['_sync'] = {
            'count_near_high': len(near),
            'near_high': near,
            'note': ('F10 global_sync fires when 3+ majors sit within 5% of their '
                     '24-month high -- synchronised global positioning, which '
                     'historically leaves less room for one market to absorb a '
                     'shock for the others.'),
        }
    return out


def _safe_trend(matches, active):
    try:
        return _match_trend(matches, active)
    except Exception as e:
        print(f'[Market BlackSwan] match trend error (non-fatal): {e}')
        return {'available': False, 'sentence': ''}


def _match_trend(matches, active):
    """v1.6.0 (Nov 11 2026): how the closest match moved this week.

    A match number with no history invites the wrong reading in both
    directions: 67% looks like an alarm and 50% looks like an all-clear.
    Stores one point per day and compares today with the newest point at
    least six days old. One Redis GET + one SET per scan."""
    from datetime import date as _date
    top = (matches or [{}])[0]
    today = datetime.now(timezone.utc).date().isoformat()
    hist = _redis_get(MATCH_HISTORY_KEY) or []
    point = {'date': today, 'top_id': top.get('id'), 'top_label': top.get('label'),
             'top_pct': top.get('similarity_pct'), 'active': sorted(active or [])}
    hist = [h for h in hist if isinstance(h, dict) and h.get('date') != today] + [point]
    hist = hist[-90:]
    _redis_set(MATCH_HISTORY_KEY, hist)
    series = [[h.get('date'), h.get('top_label'), h.get('top_pct')] for h in hist[-30:]]
    prev = None
    for h in reversed(hist[:-1]):
        try:
            if (_date.fromisoformat(today) - _date.fromisoformat(h['date'])).days >= 6:
                prev = h
                break
        except Exception:
            continue
    if not prev or point['top_pct'] is None or prev.get('top_pct') is None:
        return {'available': False, 'series': series,
                'sentence': ('Week-on-week change appears once a week of readings is stored '
                             '(first reading %s).' % hist[0].get('date'))}
    nice = lambda f: f.replace('_', ' ')
    lost = [nice(f) for f in prev.get('active', []) if f not in point['active']]
    gained = [nice(f) for f in point['active'] if f not in prev.get('active', [])]
    n, p_ = round(point['top_pct']), round(prev['top_pct'])
    try:
        _d = _date.fromisoformat(prev['date'])
        when = '%s %d' % (_d.strftime('%b'), _d.day)
    except Exception:
        when = prev['date']
    if prev.get('top_id') != point['top_id']:
        s = ('The closest episode changed: %s (%d%%) on %s, %s (%d%%) today.'
             % (prev.get('top_label'), p_, when, point['top_label'], n))
    elif n == p_:
        s = 'Resemblance to %s held at %d%% this week.' % (point['top_label'], n)
    else:
        s = ('Resemblance to %s %s from %d%% (%s) to %d%% today.'
             % (point['top_label'], 'fell' if n < p_ else 'rose', p_, when, n))
    if lost:
        s += ' Stopped matching: %s.' % ', '.join(lost)
    if gained:
        s += ' Started matching: %s.' % ', '.join(gained)
    if n < p_:
        s += ' A falling match means today looks less like this episode -- not that the risk has passed.'
    elif n > p_ and n >= 60 and _shared_n(top) >= STRONG_SHARED:
        s += ' A strong match is a reason to read the episode closely, not a forecast.'
    return {'available': True, 'now_pct': n, 'prev_pct': p_, 'prev_date': when,
            'top_label': point['top_label'], 'prev_top_label': prev.get('top_label'),
            'lost': lost, 'gained': gained, 'sentence': s, 'series': series}


def _match_strength(matches):
    """One honest sentence about how well ANY analog fits.

    Thresholds mirror _build_so_what: below 30% overlap the "closest" episode is
    closest by default, not by resemblance.
    """
    if not matches:
        return {'level': 'none', 'color': '#6b7280',
                'text': 'No historical analogs computed this cycle.'}
    top = matches[0].get('similarity_pct', 0)
    shared = _shared_n(matches[0])
    n_over_30 = sum(1 for m in matches if m.get('similarity_pct', 0) >= 30 and _shared_n(m) >= MIN_SHARED)

    if shared < MIN_SHARED:
        return {'level': 'no_analog', 'color': '#6b7280', 'top_pct': top, 'shared_n': shared,
                'text': (f'NO CLOSE ANALOG -- the nearest episode shares {shared} condition(s) with '
                         f'today. One shared condition is a reading, not a pattern.')}

    if top >= 60 and shared >= STRONG_SHARED:
        return {'level': 'strong', 'color': '#dc2626', 'top_pct': top, 'shared_n': shared,
                'text': (f'STRONG RESEMBLANCE -- the closest episode shares {shared} conditions '
                         f'with today ({top:.0f}% overlap). Read the analog seriously.')}
    if top >= 40:
        return {'level': 'moderate', 'color': '#f97316', 'top_pct': top, 'shared_n': shared,
                'text': (f'MODERATE RESEMBLANCE -- {shared} shared conditions, {top:.0f}% overlap with the '
                         f'closest episode, and {n_over_30} episode(s) above the 30% '
                         f'threshold. Suggestive rather than diagnostic.')}
    if top >= 30:
        return {'level': 'weak', 'color': '#f59e0b', 'top_pct': top,
                'text': (f'WEAK RESEMBLANCE -- the closest episode shares only {top:.0f}% '
                         f'of active features. Present conditions are not well described '
                         f'by anything in the library; the episodes below are the nearest '
                         f'available, not close matches.')}
    return {'level': 'no_analog', 'color': '#6b7280', 'top_pct': top,
            'text': (f'NO CLOSE ANALOG -- the nearest episode shares just {top:.0f}% of '
                     f'active features, below the threshold where a comparison carries '
                     f'meaning. A library of episodes since 1973 containing nothing like the present '
                     f'is a finding in its own right, not a gap.')}


# ------------------------------------------------------------
# CURRENT SCAN
# ------------------------------------------------------------
def run_scan(data=None):
    data = data or _gather_all_series()
    if not data.get('spx'):
        return None
    latest = _months_range(data['spx'])[-1]
    feats, detail = compute_features(data, latest)
    mults = compute_multipliers(data, latest)
    score, band = compute_composite(feats, mults)
    active = _active_set(feats)

    lib_payload = _redis_get(LIBRARY_KEY)
    library = (lib_payload or {}).get('episodes')
    # v1.5.2: a new episode in the code must reach the library without waiting
    # for the 7-day backtest refresh -- reseed when the stored version is older
    if not library or (lib_payload or {}).get('version') != VERSION:
        library = seed_episode_library(data)
    matches = similarity_matches(active, library, now_month=latest)
    backtest = _redis_get(BACKTEST_KEY)

    # v1.5.0 -- every market on its own index + currency, and the lens on the
    # detector's own matches (what matches, the old chain, the interval then,
    # the effects, and which steps of that chain are visible and lit today).
    regional = None
    lens = []
    if LENS_AVAILABLE:
        try:
            # v1.5.1 -- the gilt read. Written by the Europe backend's
            # uk_city_pulse.py to shared Redis; None when absent or stale.
            _uk = _redis_get('stability:uk:city_pulse') or {}
            regional = _lens.regional_reads(data, external={'gilt': _uk.get('gilt_read'),
                                                             'gilt_scanned_at': _uk.get('scanned_at')})
            lens = _lens.analog_lens(matches, regional, backtest)
        except Exception as e:
            print(f'[Market BlackSwan] lens error (non-fatal): {e}')
            regional = {'markets': {}, 'flags': [], 'error': str(e)[:160]}

    sources_ok = {k: bool(v) for k, v in data.items()}
    payload = {
        'success': True,
        'module': 'market_blackswan_detector',
        'version': VERSION,
        'as_of_month': latest,
        'composite': score,
        'band': band,
        'active_features': [
            {'name': k, 'weight': FEATURE_WEIGHTS[k],
             'precedent': FEATURE_PRECEDENTS[k],
             # Plain-language meaning travels WITH the feature so the page, the
             # GPI and the newsletter all say the same thing.
             'plain': (FEATURE_MEANINGS.get(k) or {}).get('plain'),
             'why': (FEATURE_MEANINGS.get(k) or {}).get('why'),
             'detail': detail.get(k)} for k in active],
        'quiet_features': sorted(k for k, v in feats.items() if v is False),
        'features_unavailable': sorted(k for k, v in feats.items() if v is None),
        'multipliers': mults,
        'similarity_matches': matches,
        'historical_lag_read': _lag_prose(matches, backtest),
        # Four majors the detector already fetched but never exposed. The
        # Market Watch board consumes this via injectDetectorMajors().
        'global_majors': _build_global_majors(data),
        # SO-WHAT layer (Jul 26 2026): mechanism + what-happened-next + what
        # would confirm or deny. The frontend renders the pieces separately and
        # the GPI can consume `headline` alone.
        'so_what': _build_so_what(matches, backtest, active, band),
        # MATCH STRENGTH (Jul 26 2026). Three analogs listed as a ranked table
        # reads like three findings. If the best is 33% and the rest are 20%,
        # the honest headline is that NOTHING in a ~100-year library closely
        # resembles present conditions -- which is itself a useful read, and
        # the previous layout implied the opposite.
        'match_strength': _match_strength(matches),
        'match_trend': _safe_trend(matches, active),
        # v1.5.0 (Nov 3 2026)
        'analog_lens': lens,
        'regional_reads': regional,
        'regional_flags': (regional or {}).get('flags', []),
        'spine_note': ('The ten conditions above are measured on US markets. Below, every other '
                       'market is read on its own index and currency and matched against every '
                       'episode in the library.'),
        'ai_thematic_read': detail.get('thematic_fever'),
        'data_honesty': {
            'sources': sources_ok,
            'fred_key_present': bool(FRED_API_KEY),
            'cape_method': _cape_method(),
            'cape_as_of': _cape_info['as_of'],
            'resolution': 'monthly closes',
        },
        'analytical_frame': ('Fragility, not prophecy: this module measures how '
                             'dry the forest is. The GPI kinetic and diplomatic '
                             'axes watch for lightning. Compound reads surface '
                             'at GPI altitude.'),
        'disclaimer': DISCLAIMER,
        'last_updated': datetime.now(timezone.utc).isoformat(),
    }

    # Auto-snapshot at elevated+ (pattern-memory law)
    if band != 'normal':
        snaps = _redis_get(SNAPSHOT_KEY) or []
        snaps = [s for s in snaps if s.get('as_of_month') != latest]
        snaps.append({'as_of_month': latest, 'composite': score, 'band': band,
                      'active_features': active,
                      'snapped_at': payload['last_updated']})
        _redis_set(SNAPSHOT_KEY, snaps[-200:])

    # ---- Compact GPI bundle (Slice 3, Jun 13 2026) --------------------
    # The GPI economic axis + the fragility compound read consume this.
    # Kept small and stable so the GPI detector never parses the full scan.
    # ai_thematic_active flags the AI/data-center/semiconductor fever that
    # makes a Taiwan-semiconductor disruption a high-stakes compound read.
    ai = payload.get('ai_thematic_read') or {}
    ai_active = bool(ai and ai.get('z') is not None and ai.get('z') > 2.0)
    # ── GPI BUNDLE (enriched Jul 26 2026) ──────────────────────────────
    # WHAT WAS WRONG: `top_analog` was a bare LABEL STRING. At GPI altitude a
    # 33% match and an 80% match therefore looked identical, so the GPI could
    # report "closest analog: Black Monday" with full confidence on evidence
    # this module had already judged thin. The page got a match_strength guard
    # today; the GPI had none, which is the worse of the two places to lack it.
    #
    # The bundle now carries the ANALYST layer (so_what: mechanism + what would
    # confirm or deny) and the HONESTY layer (match_strength), not just the
    # score. Deliberately compact -- the GPI reads this every cycle.
    _top = (payload.get('similarity_matches') or [{}])[0]
    _ms = payload.get('match_strength') or {}
    _sw = payload.get('so_what') or {}
    _gm = payload.get('global_majors') or {}
    _sync = (_gm.get('_sync') or {})
    _redis_set(GPI_BUNDLE_KEY, {
        'band': band,
        'composite': score,
        'as_of_month': latest,
        'active_features': active,
        'ai_thematic_active': ai_active,
        'ai_thematic_z': (ai or {}).get('z'),
        'historical_lag_read': payload.get('historical_lag_read'),

        # Analog, WITH its strength. A label alone cannot be weighted.
        'top_analog': _top.get('label'),
        'top_analog_detail': {
            'label':          _top.get('label'),
            'type':           _top.get('type'),
            'similarity_pct': _top.get('similarity_pct'),
            'event_month':    _top.get('event_month'),
            'drawdown':       _top.get('drawdown'),
            'mechanism':      _top.get('mechanism'),
            'source_url':     _top.get('source_url'),
            'data_spine':     _top.get('data_spine'),
        },
        # THE GUARD. level: strong | moderate | weak | no_analog.
        # A GPI consumer must be able to refuse to headline a thin match.
        'match_strength': {
            'level':   _ms.get('level'),
            'top_pct': _ms.get('top_pct'),
            'shared_n': _ms.get('shared_n'),
            'text':    _ms.get('text'),
        },
        # The analyst read: mechanism + what would confirm or deny it.
        'so_what': {
            'headline':   _sw.get('headline'),
            'body':       _sw.get('body'),
            'mechanism':  _sw.get('mechanism'),
            'watch':      _sw.get('watch'),
            'confidence': _sw.get('confidence'),
        },
        # Global index positioning -- lets the GPI see a synchronised world
        # rather than only a US-derived composite. Feeds feature F10.
        'global_sync': {
            'count_near_high': _sync.get('count_near_high'),
            'near_high':       _sync.get('near_high'),
            'majors': {k: {'name': v.get('name'),
                           'change_pct_1m': v.get('change_pct_1m'),
                           'pct_from_24m_high': v.get('pct_from_24m_high')}
                       for k, v in _gm.items() if not k.startswith('_')},
        },
        # v1.6.0 -- how the match moved this week, and (pilot episodes) who
        # carried the losses last time. The GPI uses who_carried_it ONLY at a
        # strong match: a 50% resemblance is context, not a shock wave.
        'match_trend': (payload.get('match_trend') or {}).get('sentence'),
        'who_carried_it': next((z.get('who_carried_it') for z in (payload.get('analog_lens') or [])
                                if z.get('id') == _top.get('id')), None),
        # v1.5.0 -- markets outside the US whose own read matches a pattern
        'regional_flags': [{k: f.get(k) for k in ('name', 'label', 'similarity_pct', 'home_region', 'text')}
                           for f in (payload.get('regional_flags') or [])[:5]],
        'disclaimer': DISCLAIMER,
        'updated_at': payload['last_updated'],
    })
    return payload


def _is_fresh(payload, ttl_hours):
    try:
        if payload.get('version') != VERSION:
            return False                 # a result from older code is not served as current
        then = datetime.fromisoformat(payload.get('last_updated')
                                      or payload.get('generated_at'))
        return (datetime.now(timezone.utc) - then).total_seconds() / 3600 < ttl_hours
    except Exception:
        return False


# ------------------------------------------------------------
# ONE SCAN A DAY (Dec 27 2026)
# Until now a scan ran only when somebody opened Market Watch, while the GPI
# read the stored result every cycle. The leader instance looks every three
# hours and scans only when the stored result is over 20 hours old, so a visit
# to the page is not followed by a second scan.
# ------------------------------------------------------------
SCHEDULE_HOURS = 20
_sched = {'started': False}


def refresh_if_due():
    """True when it scanned. Rebuilds the backtest from the same download when due."""
    if _is_fresh(_redis_get(CACHE_KEY) or {}, SCHEDULE_HOURS):
        return False
    data = _gather_all_series()
    if not data.get('spx'):
        print('[Market BlackSwan] scheduled scan: index not read, stored result kept')
        return False
    if not _is_fresh(_redis_get(BACKTEST_KEY) or {}, BACKTEST_TTL_HOURS):
        seed_episode_library(data)
        _redis_set(BACKTEST_KEY, run_backtest(data))
    payload = run_scan(data)
    if payload:
        payload['cached'] = False
        _redis_set(CACHE_KEY, payload)
        print(f"[Market BlackSwan] scheduled scan: {payload['band']} ({payload['composite']})")
    return bool(payload)


def _schedule_loop():
    import time
    try:
        from instance_lock import my_turn
    except ImportError:
        my_turn = lambda job: True
    time.sleep(300)
    while True:
        try:
            if not my_turn('market_blackswan'):
                continue
            refresh_if_due()
        except Exception as e:
            print(f'[Market BlackSwan] scheduled scan failed: {str(e)[:150]}')
        time.sleep(3 * 3600)


# ------------------------------------------------------------
# Flask endpoint registration
# ------------------------------------------------------------
def register_market_blackswan_endpoints(app):
    from flask import request, jsonify

    def _with_traders(p):
        """v1.7.1 (Dec 19 2026): traders' odds on the war-oil chains, added at
        request time so they are as fresh as pm:latest (2-hourly), not as old as
        the monthly scan. Display only; never stored in the scan or scored."""
        if not LENS_AVAILABLE:
            return p
        try:
            from prediction_markets import latest as _pm_latest
            pm = _pm_latest()
            p['war_oil_watch'] = _lens.war_oil_watch(pm)
            for z in (p.get('analog_lens') or []):
                if isinstance(z, dict) and z.get('id') in _lens.TRADERS_ON_CHAIN:
                    z['traders_on_chain'] = _lens.traders_on_chain(z['id'], pm)
        except Exception as e:
            print(f'[Market BlackSwan] traders-on-chain failed (non-fatal): {str(e)[:120]}')
        return p

    @app.route('/api/market-blackswan', methods=['GET', 'OPTIONS'])
    def api_market_blackswan():
        if request.method == 'OPTIONS':
            return '', 200
        force = request.args.get('force', 'false').lower() == 'true'
        if not force:
            cached = _redis_get(CACHE_KEY)
            if cached and _is_fresh(cached, CACHE_TTL_HOURS):
                cached['cached'] = True
                return jsonify(_with_traders(cached))
        payload = run_scan()
        if payload:
            payload['cached'] = False
            _redis_set(CACHE_KEY, payload)
            return jsonify(_with_traders(dict(payload)))
        cached = _redis_get(CACHE_KEY)
        if cached:
            cached['cached'] = True
            cached['stale'] = True
            return jsonify(_with_traders(cached))
        return jsonify({'success': False,
                        'error': 'Scan failed (Yahoo unreachable, no cache)',
                        'version': VERSION}), 503

    @app.route('/api/market-blackswan/backtest', methods=['GET'])
    def api_market_blackswan_backtest():
        force = request.args.get('force', 'false').lower() == 'true'
        slim = request.args.get('slim', 'true').lower() == 'true'
        if not force:
            cached = _redis_get(BACKTEST_KEY)
            if cached and _is_fresh(cached, BACKTEST_TTL_HOURS):
                out = dict(cached)
                if slim:
                    out.pop('timeline', None)
                out['cached'] = True
                return jsonify(out)
        data = _gather_all_series()
        if not data.get('spx'):
            return jsonify({'success': False,
                            'error': 'Yahoo unreachable'}), 503
        bt = run_backtest(data, start=request.args.get('start', '1992-01'))
        seed_episode_library(data)  # refresh library while data is hot
        _redis_set(BACKTEST_KEY, bt)
        out = dict(bt)
        if slim:
            out.pop('timeline', None)
        out['cached'] = False
        return jsonify(out)

    @app.route('/api/market-blackswan/debug', methods=['GET'])
    def api_market_blackswan_debug():
        cached = _redis_get(CACHE_KEY)
        lib = _redis_get(LIBRARY_KEY)
        bt = _redis_get(BACKTEST_KEY)
        return jsonify({
            'module': 'market_blackswan_detector', 'version': VERSION,
            'redis_configured': bool(REDIS_URL and REDIS_TOKEN),
            'fred_key_present': bool(FRED_API_KEY),
            'scan_cached': bool(cached),
            'library_seeded': bool(lib),
            'library_episodes': len((lib or {}).get('episodes', [])),
            'backtest_cached': bool(bt),
            'tickers': TICKERS, 'fred_series': FRED_SERIES,
            'cape_source': dict(_cape_info),
            'cape_anchors_through': max(CAPE_ANCHORS.keys()),
        })

    if not _sched['started']:
        _sched['started'] = True
        import threading
        threading.Thread(target=_schedule_loop, daemon=True).start()
    print(f'[Market BlackSwan] Endpoints registered (v{VERSION}); one scan a day')
