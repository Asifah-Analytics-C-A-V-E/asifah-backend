"""
Asifah Analytics -- Prediction Markets reader  (ME backend)
v1.0.0  (Nov 5 2026)

WHAT IT DOES
  Every 2 hours it reads the public odds on a curated list of Polymarket and
  Kalshi markets (prediction_markets_watchlist.py), keeps 9 days of its own
  price history in Redis, and flags four things:

    settled     -- a market on the list settled in the last 72h (often the real news:
                   e.g. "ceasefire holds through Nov 4" settling NO).
    jump        -- odds moved 10+ points in 24h or 15+ points in 7 days,
                   on a market with enough money in it to mean something.
    consensus   -- traders price the pressure outcome at 85%+: it is now the
                   expectation, so there is little left to win by betting on it.
    divergence  -- the odds and Asifah's own reading disagree (markets moving
                   toward pressure while we read quiet, or the reverse).

v1.1.0 (Nov 21 2026) -- "WHERE OUR SIGNALS AGREE OR CONTRADICT THE TRADERS"
  Rachel: the markets were most useful "when the API was able to discuss where
  the signals from the news or telegram or other OSINT aligned or contradicted
  the predictions markets". That used to live only in the GPI voice (a Claude
  call). Every item now carries `vs_osint`: one deterministic sentence, built
  here with no Claude call, comparing the traders' odds (and their 7-day move)
  with Asifah's own level for that country, as its page shows it (and OUR 7-day
  move, banked in pm:history under 'osint:<id>:own'). Verdicts:
    aligned      both point the same way
    contradicts  traders moved / sit one way while our signals read the other
    ceiling      we read a hot theatre, traders still price THIS step as unlikely
                 (not a contradiction: it shows where traders put the ceiling)
    tension      traders expect a de-escalation our signals have not shown yet
    mixed        traders split, nothing to compare cleanly
    other_axis   our level for that country comes from different kinds of signal
    unread       we have no current level for the country -- unread, not calm
    no_tracker   no Asifah tracker covers the question at all (cyber)
  It is display only. It is NOT a flag, so it never changes the GPI voice's
  fingerprint and can never trigger a paid rewrite on its own.

DOCTRINE (Rachel, Nov 5 2026)
  Markets sit BESIDE the score. Nothing here raises or lowers an Asifah level.
  Every number is labelled as traders' odds. Thin markets are shown but never
  flagged. Divergence is the only bridge into the scoring layer, and it is a
  flag for a human, not an input.

COST
  $0. Both APIs are public read-only, no keys. No Claude calls anywhere in this
  file. About 40 small requests every 2 hours.

ROUTES
  /api/markets                  everything (cached)
  /api/markets/page/<key>       items for one page: gpi, military, commodities,
                                market-watch, region:me, iran, uk, ...
  /api/markets/debug            per-item health: which markets failed, which
                                rolled, which need a new slug
  /api/markets/discover         busy geopolitical markets NOT on the watchlist
                                (suggestions for Rachel to approve)
  ?refresh=true                 rebuild now (honoured at most once per 10 min)

REDIS
  pm:latest     the payload other backends and the GPI voice read
  pm:history    9 days of our own price snapshots, per market
  pm:settled    settled markets, remembered for 7 days
  pm:discover   discovery cache (6h)
"""

import json
import os
import re
import threading
import time
from datetime import datetime, timezone, timedelta

import requests

try:
    from prediction_markets_watchlist import WATCHLIST
except Exception as _e:  # never take the backend down over a bad edit
    print('[Markets] watchlist failed to load: %s' % _e)
    WATCHLIST = []

try:   # v1.4.0: same question on both exchanges + how settled markets turned out
    import prediction_markets_cross as _cross
except Exception as _e:  # display only: the reader runs without it
    print('[Markets] cross-exchange module failed to load: %s' % _e)
    _cross = None

__version__ = '1.4.1'   # Dec 27 2026: (1.4.1) 'we read Lebanon at L5' while the page read L4: the odds card took the highest level of any signal that names the country, also from other theatres. It now takes the country's own level, as its page shows it. Dec 19 2026: (1.4.0) 'cross_venue' -- the same question on Polymarket and Kalshi side by side, 'venue_splits' when they sit 10+ points apart, and 'calibration' -- how settled markets turned out against what they priced (Brier, per exchange), which weights the disagreement list (matcher borrowed from world-intel-mcp, MIT, see vendor_prediction_matching.py); (1.3.0) 'disagreements' -- the questions where traders and Asifah's own reads disagree most, ranked, for the GPI page; (1.2.0) 'osint_spoke' -- a US-strike question is set beside Asifah's US-Iran line, not Iran's top level (which proxies can drive). Nov 22 2026: (1.1.1) 'fades_after' -- past-deadline questions fade, then drop at retire_after; a 60-85% lean is no longer called 'split'. Nov 21 2026: (1.1.0) "vs Asifah" read on every item (aligned / contradicts / ceiling / unread), our own level history, daily 'today' selector, monthly ref_template roll, retire_after, osint='none'; Nov 5 2026: (1.0.2) divergence reads canonical country ids (us->usa, uk->united_kingdom); (1.0.1) change_source only when there is a change; threshold items with a unit lead with the middle estimate; settled dates for the page

POLY_API = 'https://gamma-api.polymarket.com'
KALSHI_API = 'https://api.elections.kalshi.com/trade-api/v2'
UA = {'User-Agent': 'AsifahAnalytics/1.0 (+https://www.asifahanalytics.com)'}

LATEST_KEY = 'pm:latest'
HISTORY_KEY = 'pm:history'
SETTLED_KEY = 'pm:settled'
DISCOVER_KEY = 'pm:discover'
CROSS_KEY = 'pm:cross'           # v1.4.0: every pair + near misses, for /api/markets/cross
LATEST_TTL = 24 * 3600
HISTORY_DAYS = 9              # enough for the 7-day change; keeps the Redis value well under 1 MB
SETTLED_KEEP_DAYS = 7
SETTLED_FLAG_HOURS = 72

REFRESH_EVERY_SEC = 2 * 3600
MANUAL_REFRESH_MIN_GAP = 600
KALSHI_SPACING_SEC = 1.2      # Kalshi answers 429 if hit too fast
POLY_SPACING_SEC = 0.25

# Flag thresholds (probabilities 0..1)
JUMP_24H = 0.10
JUMP_7D = 0.15
CONSENSUS = 0.85
DIVERGENCE_MOVE_7D = 0.15
# A market is "thin" (shown, never flagged) below these
THIN_POLY_LIQUIDITY = 15000.0
THIN_KALSHI_OPEN_INTEREST = 10000.0
LADDER_MIN_DAYS_LEFT = 14     # v1.0.0: a deadline days away mostly moves on the calendar, not the news

UPSTASH_REDIS_URL = os.environ.get('UPSTASH_REDIS_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN')

_MEM = {}                     # fallback store when Redis is not configured (tests)
_build_lock = threading.Lock()
_state = {'last_manual': 0.0, 'thread': False}


# ════════════════════════════════════════════════════════════════════════
# REDIS (Upstash REST) -- same pattern as gpi_voice.py
# ════════════════════════════════════════════════════════════════════════
def _rget(key):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return _MEM.get(key)
    try:
        r = requests.get('%s/get/%s' % (UPSTASH_REDIS_URL, key),
                         headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN}, timeout=6)
        res = r.json().get('result') if r.status_code == 200 else None
        return json.loads(res) if res else None
    except Exception:
        return None


def _rset(key, value, ttl):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        _MEM[key] = json.loads(json.dumps(value, default=str))
        return True
    try:
        r = requests.post('%s/set/%s' % (UPSTASH_REDIS_URL, key),
                          headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN,
                                   'Content-Type': 'application/json'},
                          data=json.dumps(value, default=str), params={'EX': int(ttl)}, timeout=8)
        return r.status_code == 200
    except Exception:
        return False


# ════════════════════════════════════════════════════════════════════════
# SMALL HELPERS
# ════════════════════════════════════════════════════════════════════════
def _now():
    return datetime.now(timezone.utc)


def _parse_dt(s):
    if not s:
        return None
    s = str(s).strip().replace(' ', 'T')
    if s.endswith('+00'):
        s += ':00'
    s = s.replace('Z', '+00:00')
    s = re.sub(r'(\+00:00)+:00:00$', '+00:00', s)
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        try:
            d = datetime.fromisoformat(s[:19])
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _f(x, default=None):
    try:
        if x is None or x == '':
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def _pct(p):
    if p is None:
        return None
    v = p * 100
    if 0 < v < 1:
        return '<1%'
    if 99 < v < 100:
        return '>99%'
    return '%d%%' % round(v)


def _pts(d):
    if d is None:
        return None
    return '%+d pts' % round(d * 100)


def _short_date(dt):
    if not dt:
        return ''
    return '%s %d' % (dt.strftime('%b'), dt.day) + ('' if dt.year == _now().year else ', %d' % dt.year)


def _get_json(url, params=None, tries=3):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=20)
            if r.status_code == 429:
                time.sleep(2.5 * (i + 1))
                last = 'HTTP 429 (rate limited)'
                continue
            if r.status_code != 200:
                last = 'HTTP %s' % r.status_code
                time.sleep(1)
                continue
            return r.json(), None
        except Exception as e:
            last = str(e)[:120]
            time.sleep(1)
    return None, last


# ════════════════════════════════════════════════════════════════════════
# NORMALISERS: both exchanges -> one market shape
# ════════════════════════════════════════════════════════════════════════
def _mid(bid, ask, last):
    if bid is not None and ask is not None and 0 <= ask - bid <= 0.10 and ask > 0:
        return round((bid + ask) / 2, 4)
    if last is not None:
        return last
    return None


def _basis(bid, ask, last, prob, resolved):
    """v1.4.0: what kind of price 'prob' is (for the cross-exchange comparison)."""
    if resolved:
        return 'settled'
    if prob is None:
        return None
    if bid is not None and ask is not None and 0 <= ask - bid <= 0.10 and ask > 0:
        return 'bid_ask_midpoint'
    if last is not None and prob == last:
        return 'last_trade'
    return 'listed_price'


def _spread(bid, ask):
    return round(ask - bid, 4) if (bid is not None and ask is not None) else None


def _norm_poly(m, event):
    prices = m.get('outcomePrices')
    try:
        prices = json.loads(prices) if isinstance(prices, str) else prices
    except Exception:
        prices = None
    outcomes = m.get('outcomes')
    try:
        outcomes = json.loads(outcomes) if isinstance(outcomes, str) else outcomes
    except Exception:
        outcomes = None
    p_list = _f(prices[0]) if prices else None
    bid, ask, last = _f(m.get('bestBid')), _f(m.get('bestAsk')), _f(m.get('lastTradePrice'))
    closed = bool(m.get('closed'))
    resolved = (m.get('umaResolutionStatus') == 'resolved') or (closed and prices and p_list in (0.0, 1.0))
    prob = p_list if resolved else (_mid(bid, ask, last) if bid is not None or last is not None else p_list)
    return {
        'mid': 'poly:%s' % m.get('id'),
        'question': m.get('question') or event.get('title'),
        'option': (m.get('groupItemTitle') or '').strip(),
        'prob': prob,
        'chg_24h_api': _f(m.get('oneDayPriceChange')),
        'chg_7d_api': _f(m.get('oneWeekPriceChange')),
        'end': _parse_dt(m.get('endDate')),
        'open': (not closed) and bool(m.get('active', True)) and m.get('acceptingOrders') is not False,
        'resolved': bool(resolved),
        'resolved_yes': (p_list == 1.0) if resolved else None,
        'resolved_at': _parse_dt(m.get('closedTime')) or _parse_dt(m.get('umaEndDate')),
        'disputed': m.get('umaResolutionStatus') == 'disputed',
        'depth': _f(m.get('liquidityNum'), _f(m.get('liquidity'), 0.0)),
        'depth_kind': 'liquidity',
        'volume_24h': _f(m.get('volume24hr'), 0.0),
        'placeholder': prices is None,
        'outcomes': [str(o) for o in outcomes] if isinstance(outcomes, list) else ['Yes', 'No'],
        'price_basis': _basis(bid, ask, last, prob, resolved),
        'spread': _spread(bid, ask),
    }


def _norm_kalshi(m, event):
    bid, ask = _f(m.get('yes_bid_dollars')), _f(m.get('yes_ask_dollars'))
    last, prev = _f(m.get('last_price_dollars')), _f(m.get('previous_price_dollars'))
    status = (m.get('status') or '').lower()
    result = (m.get('result') or '').lower()
    resolved = result in ('yes', 'no')
    prob = (1.0 if result == 'yes' else 0.0) if resolved else _mid(bid, ask, last)
    # an empty book (bid 0 / ask 1) carries no information
    if not resolved and bid == 0 and ask == 1:
        prob = last
    return {
        'mid': 'kalshi:%s' % m.get('ticker'),
        'question': m.get('title') or event.get('title'),
        'option': (m.get('yes_sub_title') or m.get('subtitle') or '').strip(),
        'prob': prob,
        'chg_24h_api': (prob - prev) if (prob is not None and prev is not None and not resolved) else None,
        'chg_7d_api': None,
        'end': _parse_dt(m.get('close_time')),
        'open': status in ('active', 'open') and not resolved,
        'resolved': resolved,
        'resolved_yes': (result == 'yes') if resolved else None,
        'resolved_at': _parse_dt(m.get('settlement_ts')) or _parse_dt(m.get('updated_time')),
        'disputed': False,
        'depth': _f(m.get('open_interest_fp'), 0.0),
        'depth_kind': 'open_interest',
        'volume_24h': _f(m.get('volume_24h_fp'), 0.0),
        'placeholder': False,
        'outcomes': ['Yes', 'No'],
        'price_basis': _basis(bid, ask, last, prob, resolved),
        'spread': _spread(bid, ask),
    }


def _thin(mk, source):
    if source == 'polymarket':
        return (mk.get('depth') or 0) < THIN_POLY_LIQUIDITY
    return (mk.get('depth') or 0) < THIN_KALSHI_OPEN_INTEREST


# ════════════════════════════════════════════════════════════════════════
# FETCHERS
# ════════════════════════════════════════════════════════════════════════
_MONTHS = ('january', 'february', 'march', 'april', 'may', 'june', 'july',
           'august', 'september', 'october', 'november', 'december')


def _template_slugs(item):
    """This month's slug, then next month's (v1.1.0: events that roll monthly)."""
    t = item.get('ref_template')
    if not t:
        return [item['ref']]
    now = _now()
    out = []
    for add in (0, 1):
        m, y = now.month + add, now.year
        if m > 12:
            m, y = 1, y + 1
        out.append(t.replace('{month}', _MONTHS[m - 1]).replace('{year}', str(y)))
    if item.get('ref') and item['ref'] not in out:
        out.append(item['ref'])
    return out


def _fetch_poly(item):
    data, err, slug = None, None, item['ref']
    for i, cand in enumerate(_template_slugs(item)):
        if i:
            time.sleep(POLY_SPACING_SEC)
        d, e = _get_json('%s/events' % POLY_API, {'slug': cand})
        if e:
            err = e
            continue
        if d and not (len(d) == 1 and d[0].get('closed')):
            data, err, slug = d, None, cand
            break
        if d and data is None:
            data, slug = d, cand          # closed, but better than nothing
    if err and not data:
        return None, err
    if not data:
        return None, 'slug not found on Polymarket (event removed or renamed)'
    ev = data[0]
    mk = [_norm_poly(m, ev) for m in (ev.get('markets') or [])]
    mk = [m for m in mk if not m['placeholder']]
    return {'title': ev.get('title'), 'url': 'https://polymarket.com/event/%s' % slug,
            'slug': slug, 'markets': mk, 'event_end': _parse_dt(ev.get('endDate')),
            'event_closed': bool(ev.get('closed'))}, None


def _fetch_kalshi(item):
    data, err = _get_json('%s/events' % KALSHI_API,
                          {'series_ticker': item['ref'], 'status': 'open',
                           'with_nested_markets': 'true'})
    if err:
        return None, err
    events = (data or {}).get('events') or []
    if not events:
        return None, 'no open events in this Kalshi series (series ended or renamed)'
    now = _now()
    min_days = item.get('event_min_days') or 0

    def ev_close(e):
        ends = [_parse_dt(m.get('close_time')) for m in (e.get('markets') or [])]
        ends = [x for x in ends if x]
        return max(ends) if ends else None

    cands = []
    for e in events:
        c = ev_close(e)
        if c and (c - now).days >= min_days:
            cands.append((c, e))
    if not cands:
        return None, 'no open event at least %d days out' % min_days
    # the event with the most money in it (Dec 31 oil, not a thin Nov 30 side-bet)
    def oi(e):
        return sum(_f(m.get('open_interest_fp'), 0.0) for m in (e.get('markets') or []))
    cands.sort(key=lambda t: -oi(t[1]))
    ev = cands[0][1]
    mk = [_norm_kalshi(m, ev) for m in (ev.get('markets') or [])]
    return {'title': ev.get('title'),
            'url': 'https://kalshi.com/markets/%s' % item['ref'].lower(),
            'markets': mk, 'event_end': cands[0][0], 'event_closed': False,
            'event_ticker': ev.get('event_ticker')}, None


# ════════════════════════════════════════════════════════════════════════
# HISTORY: our own snapshots, so "moved 15 points this week" is ours to say
# ════════════════════════════════════════════════════════════════════════
def _hist_change(series, now_ts, prob, hours, tol_hours):
    if prob is None or not series:
        return None
    target = now_ts - hours * 3600
    best = None
    for ts, p in series:
        if abs(ts - target) <= tol_hours * 3600:
            if best is None or abs(ts - target) < abs(best[0] - target):
                best = (ts, p)
    if not best or best[1] is None:
        return None
    return round(prob - best[1], 4)


def _change(mk, hist, now_ts):
    series = hist.get(mk['mid']) or []
    c24 = _hist_change(series, now_ts, mk['prob'], 24, 6)
    c7 = _hist_change(series, now_ts, mk['prob'], 24 * 7, 18)
    src = 'asifah_history' if (c24 is not None or c7 is not None) else None
    if c24 is None and mk.get('chg_24h_api') is not None:
        c24, src = round(mk['chg_24h_api'], 4), 'exchange'
    if c7 is None and mk.get('chg_7d_api') is not None:
        c7 = round(mk['chg_7d_api'], 4)
        src = src or 'exchange'
    return c24, c7, src


# ════════════════════════════════════════════════════════════════════════
# SELECTORS: which market inside the event is the one to show
# ════════════════════════════════════════════════════════════════════════
_NUM_RX = re.compile(r'-?\$?([\d,]+(?:\.\d+)?)')


def _strike(mk):
    m = _NUM_RX.search(mk.get('option') or '')
    return _f(m.group(1).replace(',', '')) if m else None


def _select(item, ev, now):
    mks = ev['markets']
    if item.get('pick'):
        words = item['pick'].lower()
        mks = [m for m in mks if words in ('%s %s' % (m['question'], m['option'])).lower()]
    open_mk = [m for m in mks if m['open'] and m['prob'] is not None
               and (m['end'] is None or m['end'] > now)]
    sel = item['selector']
    if sel == 'today':
        # a daily ladder: only the next day still open says anything
        nxt = sorted([m for m in open_mk if m['end']], key=lambda m: m['end'])
        return (nxt[:1], [])
    if sel == 'single':
        pool = open_mk or [m for m in mks if m['resolved']]
        return (pool[:1], [])
    if sel == 'ladder':
        future = sorted([m for m in open_mk
                         if m['end'] and (m['end'] - now).days >= LADDER_MIN_DAYS_LEFT],
                        key=lambda m: m['end'])
        if not future:
            future = sorted(open_mk, key=lambda m: m['end'] or now)
        head = future[:1]
        rest = future[1:]
        detail = []
        if rest:
            detail.append(rest[len(rest) // 2] if len(rest) > 1 else rest[0])
            if rest[-1] not in detail:
                detail.append(rest[-1])
        return (head, detail)
    if sel == 'field':
        ranked = sorted(open_mk, key=lambda m: -(m['prob'] or 0))
        return (ranked[:1], ranked[1:3])
    if sel == 'threshold':
        priced = [m for m in open_mk if _strike(m) is not None]
        if not priced:
            return (open_mk[:1], [])
        # the strike traders are least sure about (closest to 50/50) says the most;
        # a counted quantity ('unit') leads with its middle estimate instead
        solid = [m for m in priced if not _thin(m, item['source'])] or priced
        head = min(solid, key=lambda m: abs((m['prob'] or 0) - 0.5))
        if item.get('unit'):
            md = _threshold_median(item, ev, now) or {}
            mid_mk = [m for m in priced if md.get('strike') is not None and _strike(m) == md['strike']]
            if mid_mk:
                head = mid_mk[0]
        others = sorted([m for m in priced if m is not head], key=lambda m: _strike(m))
        return ([head], others)
    return (open_mk[:1], [])


def _threshold_median(item, ev, now):
    """For 'above N' ladders: the highest strike traders still give 50%+."""
    priced = [m for m in ev['markets'] if m['open'] and m['prob'] is not None
              and _strike(m) is not None and (m['end'] is None or m['end'] > now)]
    if len(priced) < 3:
        return None
    priced.sort(key=lambda m: _strike(m))
    opt = ' '.join(m['option'].lower() for m in priced)
    if 'below' in opt:      # "X or below": P rises with strike
        above = [m for m in priced if m['prob'] >= 0.5]
        return {'kind': 'below', 'strike': _strike(above[0]) if above else None,
                'label': above[0]['option'] if above else None}
    above = [m for m in priced if m['prob'] >= 0.5]
    return {'kind': 'above', 'strike': _strike(above[-1]) if above else None,
            'label': above[-1]['option'] if above else None}


# ════════════════════════════════════════════════════════════════════════
# READING ONE ITEM
# ════════════════════════════════════════════════════════════════════════
def _p_pressure(item, prob):
    if prob is None:
        return None
    ym = item.get('yes_means')
    if ym == 'more_pressure':
        return prob
    if ym == 'less_pressure':
        return round(1 - prob, 4)
    return None


def _toward(item, delta):
    """'toward pressure' / 'away from pressure' for a change in P(yes)."""
    if delta is None or not delta:
        return None
    ym = item.get('yes_means')
    if ym == 'more_pressure':
        return 'toward pressure' if delta > 0 else 'away from pressure'
    if ym == 'less_pressure':
        return 'away from pressure' if delta > 0 else 'toward pressure'
    return None


def _canon(c):
    try:
        from country_ids import canonical
        return canonical(c) or c
    except Exception:
        return c


def _own_levels(gpi):
    """{country: {'level', 'axes'}}: each country's own level, as its page and card show it.

    v1.4.1 (Dec 27 2026): read from the five regional summaries, with the list
    in the saved GPI as the fallback for a region that cannot be read. The
    GPI's country_rollup is NOT this number: its max_level is the highest
    signal that names the country, wherever it was filed, so a Turkey signal at
    L5 put Lebanon at L5. A country in neither place is left out: unread.
    """
    rows = {}
    try:
        import gpi_map
        import global_pressure_index as g         # already loaded in this process
        from gpi_countries import BLUF_KEYS, _unwrap
        rows.update((gpi or {}).get('map_countries') or {})
        for region in gpi_map.REGIONS:
            bluf = _unwrap(_rget(BLUF_KEYS[region]))
            got = gpi_map.map_countries({region: bluf}, g._infer_pressure_type, g._signals_of,
                                        g._is_deescalation)
            if got:                              # a fresh read replaces the saved one
                rows = {c: r for c, r in rows.items() if r.get('region') != region}
                rows.update(got)
    except Exception as e:
        print('[Markets] own levels not read (non-fatal): %s' % str(e)[:120])
    return {_canon(c): {'level': int(r['level']), 'axes': sorted(r.get('axes') or [])}
            for c, r in rows.items() if isinstance(r, dict) and r.get('level') is not None}


def _our_level(item, gpi, own):
    """Asifah's own reading for the item's countries (see _own_levels).

    v1.2.0 (Dec 19 2026): an item may name the one line of ours that
    answers its question -- 'osint_spoke': 'us:iran' reads Redis
    spoke:us:iran, and 'osint_field' picks the number in it (pressure_level =
    US pressure on Iran). Iran's own level can rise on proxy fire alone,
    which says little about a US strike landing on Iran. If the line is
    unread this cycle, the country level is used and the sentence says so.
    """
    spoke_unread = False
    sp = item.get('osint_spoke')
    if sp:
        rec = _rget('spoke:%s' % sp) or {}
        try:
            lv = int(rec.get(item.get('osint_field') or 'level'))
        except (TypeError, ValueError):
            lv = None
        if lv is not None:
            return {'level': lv, 'country': sp.split(':')[-1], 'axes': [],
                    'label': item.get('osint_label') or ('the %s line' % sp.replace(':', '-').upper()),
                    'hist_suffix': ':spoke'}
        spoke_unread = True
    # The rollup still says which kinds of signal name the country (other_axis).
    axes = {_canon(r.get('country')): list(r.get('axes') or [])
            for r in ((gpi or {}).get('country_rollup') or []) if isinstance(r, dict)}
    best = None
    for c in item.get('countries') or []:
        row = (own or {}).get(_canon(c))
        if row and (best is None or row['level'] > best['level']):
            # ':own' starts a new weekly series: the old one banked the rollup number,
            # and "down from L5 a week ago" would describe this fix, not the country.
            best = {'level': row['level'], 'country': c, 'hist_suffix': ':own',
                    'axes': axes.get(_canon(c)) or row['axes']}
    if best and spoke_unread:
        best['spoke_unread'] = item.get('osint_label') or sp
    return best


def _market_view(mk, item, hist, now_ts):
    c24, c7, src = _change(mk, hist, now_ts)
    return {
        'market_id': mk['mid'],
        'question': mk['question'],
        'option': mk['option'],
        'prob': mk['prob'],
        'odds': _pct(mk['prob']),
        'p_pressure': _p_pressure(item, mk['prob']),
        'change_24h': c24, 'change_7d': c7, 'change_source': src,
        'ends': mk['end'].isoformat() if mk['end'] else None,
        'ends_label': _short_date(mk['end']),
        'depth': round(mk['depth'] or 0),
        'depth_kind': mk['depth_kind'],
        'volume_24h': round(mk['volume_24h'] or 0),
        'thin': _thin(mk, item['source']),
    }


def _read_item(item, ev, err, hist, settled_mem, gpi, now, own=None):
    now_ts = now.timestamp()
    out = {k: item.get(k) for k in ('id', 'label', 'source', 'ref', 'selector', 'yes_means',
                                    'axis', 'pages', 'countries', 'note', 'unit')}
    out['flags'] = []
    out['settled_recent'] = []
    if err or not ev:
        out.update(status='unavailable', error=err, read='Odds unread: %s.' % (err or 'no data'))
        return out
    out['url'] = ev['url']
    out['event_title'] = ev.get('title')

    # 1. settled markets (inside this event) -- remembered for a week
    for m in ev['markets']:
        if item['selector'] == 'today':
            break                  # a day settling is the calendar, not news
        if not m['resolved'] or m['resolved_at'] is None:
            continue
        age_h = (now - m['resolved_at']).total_seconds() / 3600
        if age_h > SETTLED_KEEP_DAYS * 24:
            continue
        # A deadline passing with nothing happening ("deal by Oct 31" -> NO on
        # Nov 1) is routine. News is a market settling EARLY (the ceasefire
        # ladder settling NO days before its date) or settling YES.
        # On a "continues through <date>" ladder (status_quo) a YES only means
        # nothing happened, so only an early NO is news there.
        early = bool(m['end'] and m['resolved_at'] < m['end'] - timedelta(hours=12))
        yes_news = m['resolved_yes'] and not item.get('status_quo')
        if not (early or yes_news):
            continue
        key = '%s|%s' % (item['id'], m['mid'])
        if key not in settled_mem:
            settled_mem[key] = {'item': item['id'], 'market_id': m['mid'],
                                'question': m['question'], 'option': m['option'],
                                'resolved_yes': m['resolved_yes'], 'early': early,
                                'deadline': m['end'].isoformat() if m['end'] else None,
                                'resolved_at': m['resolved_at'].isoformat()}
    mine = sorted([s for s in settled_mem.values() if s['item'] == item['id']],
                  key=lambda s: (s.get('deadline') or s['resolved_at']))
    # A ladder settling NO on 12 deadlines at once is ONE event: keep the earliest
    # deadline that settled each way.
    seen_way = set()
    for s in mine:
        if s['resolved_yes'] in seen_way:
            continue
        seen_way.add(s['resolved_yes'])
        rdt = _parse_dt(s['resolved_at'])
        s2 = dict(s, hours_ago=round((now - rdt).total_seconds() / 3600, 1),
                  settled_label=('YES' if s['resolved_yes'] else 'NO'),
                  settled_on=_short_date(rdt))
        out['settled_recent'].append(s2)

    head, detail = _select(item, ev, now)
    if item['selector'] == 'threshold':
        out['median'] = _threshold_median(item, ev, now)
    if not head:
        if out['settled_recent']:
            out['status'] = 'settled'
        else:
            out['status'] = 'no_open_market'
            out['read'] = 'No open market left in this event; the watchlist entry needs a new slug.'
            return out
    else:
        out['status'] = 'ok'
        out['headline'] = _market_view(head[0], item, hist, now_ts)
        out['detail'] = [_market_view(m, item, hist, now_ts) for m in detail]
        if item['selector'] == 'threshold':
            # one question spread over many strikes: judge the money on the whole ladder
            total = sum((m['depth'] or 0) for m in ev['markets'] if m['open'])
            floor = THIN_POLY_LIQUIDITY if item['source'] == 'polymarket' else THIN_KALSHI_OPEN_INTEREST
            for v in [out['headline']] + out['detail']:
                v['thin'] = total < floor
            out['ladder_depth'] = round(total)
        if out['headline']['thin']:
            out['status'] = 'thin'

    # threshold items: the biggest mover across ALL strikes is the signal
    if item['selector'] == 'threshold' and out.get('headline'):
        views = [out['headline']] + out['detail']
        movers = [v for v in views if v['change_24h'] is not None and not v['thin']]
        if movers:
            big = max(movers, key=lambda v: abs(v['change_24h']))
            if abs(big['change_24h']) >= JUMP_24H:
                out['biggest_mover'] = big

    out['our_level'] = _our_level(item, gpi, own)
    _flag(out, item)
    out['read'] = _sentence(out, item)
    try:
        out['vs_osint'] = _vs_osint(out, item, hist, now_ts)
    except Exception as e:                       # display only: never break the item
        out['vs_osint'] = None
        print('[Markets] vs_osint failed for %s: %s' % (item.get('id'), str(e)[:120]))
    return out


# ════════════════════════════════════════════════════════════════════════
# v1.1.0: WHERE ASIFAH'S SIGNALS AND THE TRADERS AGREE OR DISAGREE
# Deterministic. No Claude call. Display only: never a flag, never a level.
# ════════════════════════════════════════════════════════════════════════
VS_MOVE_7D = 0.05          # traders "moved" this week
VS_EXPECTED = 0.60         # traders treat the pressure side as likely
VS_DISCOUNTED = 0.15       # traders treat the pressure side as unlikely
# which of our signal kinds can speak to a market's kind of question
_AXIS_OK = {
    'kinetic': {'kinetic'},
    'diplomatic': {'diplomatic', 'kinetic'},     # ceasefires and deals answer the fighting
    'economic': {'economic'},
    'governance': {'governance'},
    'humanitarian': {'humanitarian'},
}
OSINT_HIST_PREFIX = 'osint:'


def _our_change_7d(hist, item_id, level, now_ts):
    """Our own level now minus a week ago (None until a week is banked)."""
    series = hist.get(OSINT_HIST_PREFIX + item_id) or []
    d = _hist_change(series, now_ts, level, 24 * 7, 18)
    return int(round(d)) if d is not None else None


_NAMES = {'us': 'the US', 'usa': 'the US', 'uk': 'the UK', 'united_kingdom': 'the UK',
          'dprk': 'North Korea', 'north_korea': 'North Korea', 'drc': 'DR Congo', 'uae': 'the UAE'}


def _cname(c):
    return _NAMES.get(c) or c.replace('_', ' ').title()


def _vs_osint(out, item, hist, now_ts):
    if item.get('osint') == 'none':
        return {'verdict': 'no_tracker',
                'line': item.get('osint_note') or
                'No Asifah tracker reads this question yet, so these odds stand alone. Unread, not calm.'}
    ym = item.get('yes_means')
    if ym not in ('more_pressure', 'less_pressure'):
        return None                              # elections, rates: no pressure side to compare
    if item.get('selector') in ('threshold', 'field'):
        return None                              # one strike / one runner is not the question's answer
    if not item.get('countries'):
        return None                              # a market question with no country of ours (oil)
    h = out.get('headline')
    if not h or h.get('p_pressure') is None or h.get('prob') is None:
        return None
    ol = out.get('our_level')
    if not ol:
        names = ', '.join(_cname(c) for c in item['countries'])
        return {'verdict': 'unread',
                'line': 'Asifah has no current reading for %s, so there is nothing of ours to set '
                        'beside these odds. Unread, not calm.' % names}
    c = ol.get('label') or _cname(ol['country'])
    lv = ol['level']
    ok_axes = _AXIS_OK.get(item.get('axis'), {item.get('axis')})
    if ol.get('hist_suffix') == ':own' and not ol.get('axes') and item.get('axis') == 'economic':
        # v1.4.1: a quiet tracker with no signal on record says nothing about a recession
        return {'verdict': 'other_axis',
                'line': 'Asifah reads %s at L%d, but no economic signal of ours is on record this cycle, so '
                        'there is no like-for-like comparison here.' % (c, lv)}
    if ol.get('axes') and not (set(ol['axes']) & ok_axes):
        return {'verdict': 'other_axis',
                'line': 'Asifah reads %s at L%d, but from %s signals, not %s ones, so there is no '
                        'like-for-like comparison here.' % (c, lv, '/'.join(ol['axes']), item.get('axis'))}

    p = h['p_pressure']                          # 0..1 on the PRESSURE side
    yes = _pct(h['prob'])
    d = h.get('change_7d')
    mv = _toward(item, d) if (d is not None and abs(d) >= VS_MOVE_7D) else None
    ours = _our_change_7d(hist, item['id'] + (ol.get('hist_suffix') or ''), lv, now_ts)
    our_dir = None if ours is None else ('up' if ours >= 1 else 'down' if ours <= -1 else 'flat')
    hot, quiet = lv >= 4, lv <= 2
    if ours:
        trend = ' (%s from L%d a week ago)' % ('up' if ours > 0 else 'down', lv - ours)
    elif ours == 0:
        trend = ' (unchanged on the week)'
    else:
        trend = ''
    we = '%s at L%d%s' % (c, lv, trend)
    relief = ym == 'less_pressure'

    if mv:
        pts = '%d points' % round(abs(d) * 100)
        way = 'toward pressure' if mv == 'toward pressure' else 'away from pressure'
        if mv == 'toward pressure':
            if hot or our_dir == 'up':
                v, line = 'aligned', ('Traders moved %s %s this week (YES now %s) and Asifah\'s signals agree: '
                                      'we read %s.' % (pts, way, yes, we))
            elif quiet:
                v, line = 'contradicts', ('Traders moved %s %s this week (YES now %s) while Asifah\'s signals '
                                          'read %s. Either traders are pricing something our sources have not '
                                          'caught, or they are reacting to noise.' % (pts, way, yes, we))
            else:
                v, line = 'mixed', ('Traders moved %s %s this week (YES now %s); Asifah reads %s, elevated '
                                    'but not climbing.' % (pts, way, yes, we))
        else:
            if hot and our_dir != 'down':
                v, line = 'contradicts', ('Traders moved %s %s this week (YES now %s), but Asifah\'s signals '
                                          'still read %s. Traders may be pricing a turn our sources do not show '
                                          'yet, or looking past real risk.' % (pts, way, yes, we))
            elif quiet or our_dir == 'down':
                v, line = 'aligned', ('Traders moved %s %s this week (YES now %s) and Asifah\'s signals agree: '
                                      'we read %s.' % (pts, way, yes, we))
            else:
                v, line = 'mixed', ('Traders moved %s %s this week (YES now %s); Asifah reads %s.'
                                    % (pts, way, yes, we))
    elif p >= VS_EXPECTED:                       # traders expect the pressure side
        if lv >= 3:
            v = 'aligned'
            line = (('Traders and Asifah agree no relief is near: traders give YES only %s, and we read %s.'
                     % (yes, we)) if relief else
                    ('Traders and Asifah agree the pressure is real: traders put YES at %s, and we read %s.'
                     % (yes, we)))
        else:
            v = 'contradicts'
            line = (('Traders give relief only %s, yet Asifah\'s signals read %s: traders see more trouble '
                     'than our sources do.' % (yes, we)) if relief else
                    ('Traders put YES at %s, yet Asifah\'s signals read %s. Worth a second look at what '
                     'traders are seeing.' % (yes, we)))
    elif p <= VS_DISCOUNTED:                     # traders discount the pressure side
        if relief and hot:
            v, line = 'tension', ('Traders price the de-escalation as likely (YES at %s) while Asifah\'s '
                                  'signals still read %s. Traders are betting on a turn our sources have not '
                                  'shown yet.' % (yes, we))
        elif relief:
            v, line = 'aligned', ('Both read calm: traders put the de-escalation at %s and Asifah reads %s.'
                                  % (yes, we))
        elif hot:
            v, line = 'ceiling', ('Asifah reads %s, yet traders give this particular step only %s. Not a '
                                  'contradiction: a hot theatre can still make this outcome unlikely. It shows '
                                  'where traders put the ceiling.' % (we, yes))
        elif lv == 3:
            v, line = 'aligned', ('Consistent: Asifah reads %s (elevated, not acute) and traders give this '
                                  'step only %s.' % (we, yes))
        else:
            v, line = 'aligned', ('Both read calm: traders put YES at %s and Asifah reads %s.' % (yes, we))
    elif p < 0.40 and hot and relief:
        # v1.1.1: YES 60-85% on a relief question while we read L4+ is a lean, not a split
        v, line = 'tension', ('Traders lean toward the calmer outcome (YES at %s) while Asifah\'s signals '
                              'read %s. A milder gap than a contradiction, but worth watching: traders see '
                              'more calm ahead than our sources show.' % (yes, we))
    elif p < 0.40 and hot:
        v, line = 'ceiling', ('Traders lean against this step (YES at %s) while Asifah reads %s: a soft '
                              'ceiling -- escalation, but not necessarily this far.' % (yes, we))
    elif p <= 0.60:
        v, line = 'mixed', ('Traders are split (YES at %s); Asifah reads %s. No clean agreement or '
                            'contradiction.' % (yes, we))
    else:
        v, line = 'mixed', ('Traders put YES at %s; Asifah reads %s. No clean agreement or contradiction.'
                            % (yes, we))
    if h.get('thin'):
        line += ' Thin market: weak evidence either way.'
    if ol.get('spoke_unread'):
        line += (' (Our read of %s was unread this cycle, so this uses %s\'s overall level.)'
                 % (ol['spoke_unread'], _cname(ol['country'])))
    return {'verdict': v, 'line': line, 'our_level': lv, 'our_country': ol['country'],
            'our_change_7d': ours, 'weak': bool(h.get('thin'))}


# ════════════════════════════════════════════════════════════════════════
# FLAGS + PLAIN SENTENCES
# ════════════════════════════════════════════════════════════════════════
def _flag(out, item):
    f = out['flags']
    for s in out['settled_recent']:
        if s['hours_ago'] <= SETTLED_FLAG_HOURS:
            f.append({'kind': 'settled',
                      'text': '"%s" settled %s %.0fh ago' % (s['question'] or s['option'],
                                                              s['settled_label'], s['hours_ago'])})
            break
    h = out.get('headline')
    if not h:
        return
    target = out.get('biggest_mover') or h
    if not target['thin']:
        c24, c7 = target['change_24h'], target['change_7d']
        if (c24 is not None and abs(c24) >= JUMP_24H) or (c7 is not None and abs(c7) >= JUMP_7D):
            day = c24 is not None and abs(c24) >= JUMP_24H
            use = c24 if day else c7
            win = '24h' if day else '7 days'
            f.append({'kind': 'jump', 'direction': _toward(item, use),
                      'text': '%s %s in %s' % (target['option'] or 'odds', _pts(use), win)})
    # Consensus is an early warning only when the EXPECTED outcome is the
    # pressure event itself ("no deal by Nov 30" at 97% is just the status quo).
    pressure_is_event = item['yes_means'] == 'more_pressure' or item.get('status_quo')
    if (pressure_is_event and not h['thin'] and h['p_pressure'] is not None
            and h['p_pressure'] >= CONSENSUS):
        f.append({'kind': 'consensus',
                  'text': 'traders price the pressure outcome at %s' % _pct(h['p_pressure'])})
    ol = out.get('our_level')
    if ol and not h['thin'] and h['change_7d'] is not None and item['yes_means'] != 'neutral':
        d = h['change_7d']
        moved_up = (_toward(item, d) == 'toward pressure') and abs(d) >= DIVERGENCE_MOVE_7D
        moved_down = (_toward(item, d) == 'away from pressure') and abs(d) >= DIVERGENCE_MOVE_7D
        if moved_up and ol['level'] <= 2:
            f.append({'kind': 'divergence', 'which': 'markets_ahead',
                      'text': 'odds moved %s toward pressure this week while Asifah reads %s at L%d'
                              % (_pts(abs(d)), ol.get('label') or ol['country'], ol['level'])})
        elif moved_down and ol['level'] >= 4:
            f.append({'kind': 'divergence', 'which': 'markets_calmer',
                      'text': 'odds moved %s away from pressure this week while Asifah reads %s at L%d'
                              % (_pts(abs(d)), ol.get('label') or ol['country'], ol['level'])})


def _sentence(out, item):
    """One plain sentence for the page. Always attributes the number to traders."""
    h = out.get('headline')
    parts = []
    if out.get('status') == 'settled' and out['settled_recent']:
        s = out['settled_recent'][0]
        parts.append('Traders\' market settled %s on "%s".'
                     % (s['settled_label'], s['question'] or s['option']))
    if h:
        if item['selector'] == 'field':
            lead = 'Traders favour %s at %s' % (h['option'] or h['question'], h['odds'])
        elif item['selector'] == 'threshold':
            md = out.get('median') or {}
            unit = (' ' + item['unit']) if item.get('unit') else ''
            if md.get('label') and item.get('unit'):
                lead = 'Traders\' middle estimate: %s%s' % (md['label'].lower(), unit)
            else:
                lead = 'Traders price "%s%s" at %s' % (h['option'], unit, h['odds'])
        elif item['selector'] == 'today' and h['option']:
            lead = 'Traders\' odds of yes on %s: %s' % (h['option'], h['odds'])
        elif item['selector'] == 'ladder' and h['option']:
            opt = h['option']
            if item.get('status_quo'):
                lead = 'Traders\' odds it holds through %s: %s' % (opt, h['odds'])
            elif opt.lower().startswith(('before', 'by ')):
                lead = 'Traders\' odds of yes %s: %s' % (opt[0].lower() + opt[1:], h['odds'])
            else:
                lead = 'Traders\' odds of yes by %s: %s' % (opt, h['odds'])
        else:
            lead = 'Traders price yes at %s' % h['odds']
        ch = []
        if h['change_24h'] is not None and abs(h['change_24h']) >= 0.02:
            ch.append('%s in 24h' % _pts(h['change_24h']))
        if h['change_7d'] is not None and abs(h['change_7d']) >= 0.03:
            ch.append('%s in 7 days' % _pts(h['change_7d']))
        parts.append(lead + (' (%s).' % ', '.join(ch) if ch else '.'))
        if out.get('biggest_mover') and out['biggest_mover'] is not h:
            b = out['biggest_mover']
            parts.append('Biggest move: "%s" %s in 24h (now %s).' % (b['option'], _pts(b['change_24h']), b['odds']))
        if h['thin']:
            parts.append('Thin market: little money behind these odds.')
    return ' '.join(parts) if parts else 'No readable odds.'


# ════════════════════════════════════════════════════════════════════════
# BUILD
# ════════════════════════════════════════════════════════════════════════
# ════════════════════════════════════════════════════════════════════════
# v1.3.0 (Dec 19 2026, Rachel): WHERE TRADERS AND OUR SOURCES DISAGREE
# The vs_osint verdicts already say, per question, whether traders and
# Asifah's own read agree. This ranks the disagreements so the GPI page can
# lead with the biggest few. Display only: what open sources show beside what
# bettors price -- never a flag, never a level, never our forecast.
#   contradicts  traders and our signals point opposite ways
#   tension      traders expect a calmer turn than our signals show
# Thin markets and old-news (faded) questions are left out: weak evidence.
# ════════════════════════════════════════════════════════════════════════
DISAGREE_WEIGHT = {'contradicts': 2, 'tension': 1}


def _disagreements(items, n=5, calib=None):
    """v1.4.0: each row's score is multiplied by its exchange's track record
    ('venue_weight', 0.5..1.0 from settled-market Brier scores; 1.0 until an
    exchange has 20+ scored questions), and a row whose question is also
    priced on the other exchange says what that exchange shows."""
    venues = (calib or {}).get('venues') or {}
    rows = []
    for it in items:
        v = it.get('vs_osint') or {}
        if v.get('verdict') not in DISAGREE_WEIGHT or v.get('weak') or it.get('stale'):
            continue
        h = it.get('headline') or {}
        moved = abs(h.get('change_7d') or 0)
        p = h.get('p_pressure')
        lean = abs(p - 0.5) if p is not None else 0
        score = DISAGREE_WEIGHT[v['verdict']] * 10 + moved * 10 + lean * 4
        vrec = venues.get(it.get('source')) or {}
        w = vrec.get('weight', 1.0)
        other = None
        for pr in it.get('cross_venue') or []:
            mine = 'kalshi' if it.get('source') == 'kalshi' else 'polymarket'
            if pr.get(mine, {}).get('market_id') == h.get('market_id'):
                other = pr
                break
        rows.append({'id': it.get('id'), 'label': it.get('label'), 'verdict': v['verdict'],
                     'line': v.get('line'), 'odds_read': it.get('read'), 'url': it.get('url'),
                     'source': it.get('source'), 'our_level': v.get('our_level'),
                     'our_country': v.get('our_country'), 'score': round(score * w, 2),
                     'venue_weight': w, 'venue_track_record': vrec.get('line'),
                     'other_exchange': other.get('line') if other else None,
                     'exchanges_split': bool(other and other.get('split'))})
    rows.sort(key=lambda r: -r['score'])
    return rows[:n]


def build(reason='scheduled'):
    if not _build_lock.acquire(blocking=False):
        return {'status': 'already_running'}
    t0 = time.time()
    try:
        now = _now()
        now_ts = now.timestamp()
        hist = _rget(HISTORY_KEY) or {}
        settled_mem = _rget(SETTLED_KEY) or {}
        gpi = _rget('gpi:global:latest')
        own = _own_levels(gpi)
        items, errors = [], {'polymarket': 0, 'kalshi': 0}
        events = {}                               # v1.4.0: {item id: event} for the cross-exchange pass
        counts = {'polymarket': 0, 'kalshi': 0}
        today = now.strftime('%Y-%m-%d')
        active = [w for w in WATCHLIST if not (w.get('retire_after') and today > w['retire_after'])]
        for item in active:
            try:
                if item['source'] == 'kalshi':
                    ev, err = _fetch_kalshi(item)
                    time.sleep(KALSHI_SPACING_SEC)
                else:
                    ev, err = _fetch_poly(item)
                    time.sleep(POLY_SPACING_SEC)
            except Exception as e:
                ev, err = None, 'fetch crashed: %s' % str(e)[:100]
            counts[item['source']] += 1
            if err:
                errors[item['source']] += 1
            if ev:
                events[item['id']] = ev
            try:
                rec = _read_item(item, ev, err, hist, settled_mem, gpi, now, own)
            except Exception as e:
                rec = {'id': item.get('id'), 'label': item.get('label'), 'status': 'unavailable',
                       'error': 'read crashed: %s' % str(e)[:120], 'flags': [], 'pages': item.get('pages')}
            # v1.1.1: a one-off question whose deadline has passed fades (old news)
            # until retire_after removes it. Display only: odds still read.
            if item.get('fades_after') and today > item['fades_after']:
                rec['stale'] = True
                rec['stale_note'] = ('Deadline passed (%s): old news, waiting for the contract to settle.'
                                     % item['fades_after'])
            items.append(rec)
            # record history for every market we displayed
            for v in ([rec.get('headline')] + list(rec.get('detail') or [])):
                if v and v.get('prob') is not None:
                    hist.setdefault(v['market_id'], []).append([round(now_ts), round(v['prob'], 3)])
            # v1.1.0: bank OUR level too, so "up from L3 a week ago" is ours to say
            ol = rec.get('our_level')
            if ol and ol.get('level') is not None:
                hist.setdefault(OSINT_HIST_PREFIX + item['id'] + (ol.get('hist_suffix') or ''),
                                []).append([round(now_ts), int(ol['level'])])

        # v1.4.0: same question on both exchanges; how settled markets turned out.
        # Runs before the history prune, so a 7-day-before price is still there.
        cross = {'pairs': [], 'near_misses': [], 'by_item': {}}
        calib_sum = None
        cross_err = None
        if _cross is not None:
            try:
                cross = _cross.cross_venue(active, events, _thin, now)
                for rec in items:
                    if rec.get('id') in cross['by_item']:
                        rec['cross_venue'] = cross['by_item'][rec['id']]
                px = _cross.track_prices(_rget(_cross.CALIB_PX_KEY), active, events, now_ts)
                calib, added = _cross.record_settled(_rget(_cross.CALIB_KEY), active, events, hist, px, now)
                _rset(_cross.CALIB_PX_KEY, px, (_cross.CALIB_PX_DAYS + 2) * 86400)
                _rset(_cross.CALIB_KEY, calib, _cross.CALIB_TTL)
                calib_sum = _cross.calibration_summary(calib)
                calib_sum['added_this_build'] = added
            except Exception as e:                  # display only: never break the build
                cross_err = str(e)[:160]
                print('[Markets] cross-exchange pass failed (non-fatal): %s' % cross_err)

        # prune history and settled memory
        cutoff = now_ts - HISTORY_DAYS * 86400
        hist = {k: [p for p in v if p[0] >= cutoff][-110:] for k, v in hist.items()}
        hist = {k: v for k, v in hist.items() if v}
        s_cut = now - timedelta(days=SETTLED_KEEP_DAYS)
        settled_mem = {k: v for k, v in settled_mem.items()
                       if (_parse_dt(v.get('resolved_at')) or now) >= s_cut}

        flagged = [i for i in items if i.get('flags')]
        payload = {
            'version': __version__,
            'generated_at': now.isoformat(),
            'reason': reason,
            'label': "Traders' odds on public prediction markets (Polymarket, Kalshi). "
                     "Context only: these never change an Asifah level.",
            'items': items,
            'own_levels': {c: r['level'] for c, r in own.items()},   # v1.4.1: attention_layer.py reads these
            'disagreements': _disagreements(items, calib=calib_sum),
            'venue_splits': [pr for pr in cross['pairs'] if pr.get('split')],
            'cross_venue_pairs': len(cross['pairs']),
            'calibration': calib_sum,
            'flagged': [{'id': i['id'], 'label': i.get('label'), 'flags': i['flags'],
                         'read': i.get('read')} for i in flagged],
            'health': {
                'watchlist_size': len(WATCHLIST),
                'retired': len(WATCHLIST) - len(active),
                'vs_osint': {k: sum(1 for i in items if (i.get('vs_osint') or {}).get('verdict') == k)
                             for k in ('aligned', 'contradicts', 'ceiling', 'tension', 'mixed',
                                       'other_axis', 'unread', 'no_tracker')},
                'fetched': counts, 'fetch_errors': errors,
                'ok': sum(1 for i in items if i.get('status') in ('ok', 'thin', 'settled')),
                'thin': sum(1 for i in items if i.get('status') == 'thin'),
                'needs_attention': [{'id': i.get('id'), 'status': i.get('status'),
                                     'why': i.get('error') or i.get('read')}
                                    for i in items if i.get('status') in ('unavailable', 'no_open_market')],
                'gpi_levels_read': bool(gpi),
                'own_levels_read': len(own),
                'cross_venue': {'pairs': len(cross['pairs']),
                                'linked': sum(1 for pr in cross['pairs'] if pr['how'] == 'linked'),
                                'matched': sum(1 for pr in cross['pairs'] if pr['how'] == 'matched'),
                                'splits': sum(1 for pr in cross['pairs'] if pr.get('split')),
                                'error': cross_err},
                'seconds': round(time.time() - t0, 1),
            },
        }
        _rset(HISTORY_KEY, hist, (HISTORY_DAYS + 2) * 86400)
        _rset(SETTLED_KEY, settled_mem, (SETTLED_KEEP_DAYS + 2) * 86400)
        _rset(LATEST_KEY, payload, LATEST_TTL)
        _rset(CROSS_KEY, {'generated_at': now.isoformat(), 'pairs': cross['pairs'],
                          'near_misses': cross['near_misses'],
                          'poly_shapes': _poly_shapes(active, events, now)}, LATEST_TTL)
        print('[Markets] built %d items in %.0fs (%d flagged, %d need attention)'
              % (len(items), payload['health']['seconds'], len(flagged),
                 len(payload['health']['needs_attention'])))
        return payload
    finally:
        _build_lock.release()


def _poly_shapes(active, events, now):
    """Our open Polymarket markets in the matcher's shape (for /twins/discover)."""
    if _cross is None:
        return []
    out = []
    for w in active:
        ev = events.get(w['id'])
        if w['source'] != 'polymarket' or not ev:
            continue
        for mk in _cross._open_markets(ev, now):
            out.append([_cross.to_match_shape(mk, w, ev), w['id']])
    return out


def latest():
    return _rget(LATEST_KEY)


def _age_sec(p):
    d = _parse_dt((p or {}).get('generated_at'))
    return (_now() - d).total_seconds() if d else None


# ════════════════════════════════════════════════════════════════════════
# FOR THE GPI VOICE (read by gpi_voice.py; never calls anything external)
# ════════════════════════════════════════════════════════════════════════
def voice_context(max_items=8):
    """Compact, labelled market context for the plain-language writer.

    Returns {'fingerprint_flags': [...], 'items': [...]} or None.
    fingerprint_flags only holds slow-moving facts (settled, consensus,
    divergence) so a twitchy price cannot force a rewrite on its own.
    """
    p = latest()
    age = _age_sec(p)
    if not p or age is None or age > 12 * 3600:
        return None
    rows, fp = [], []
    for it in p.get('items') or []:
        if not it.get('flags') or 'gpi' not in (it.get('pages') or []) and not any(
                f['kind'] in ('settled', 'divergence') for f in it['flags']):
            continue
        h = it.get('headline') or {}
        rows.append({
            'question': it.get('label'),
            'traders_odds_now': h.get('odds'),
            'what_yes_means': {'more_pressure': 'more pressure', 'less_pressure': 'less pressure'}
                              .get(it.get('yes_means'), 'neither'),
            'change_24h_points': round(h['change_24h'] * 100) if h.get('change_24h') is not None else None,
            'change_7d_points': round(h['change_7d'] * 100) if h.get('change_7d') is not None else None,
            'flags': [f['text'] for f in it['flags']],
            'settled': [('"%s" settled %s' % (s['question'] or s['option'], s['settled_label']))
                        for s in (it.get('settled_recent') or [])[:2]],
            'contract_note': it.get('note'),
            'asifah_level_for_country': (it.get('our_level') or {}).get('level'),
            'asifah_vs_traders': (it.get('vs_osint') or {}).get('line'),
        })
        for f in it['flags']:
            if f['kind'] in ('settled', 'consensus', 'divergence'):
                fp.append('%s:%s' % (it['id'], f['kind']))
        if len(rows) >= max_items:
            break
    if not rows:
        return None
    return {'fingerprint_flags': sorted(set(fp)), 'items': rows,
            'as_of_utc': p.get('generated_at')}


# ════════════════════════════════════════════════════════════════════════
# DISCOVERY: suggestions only -- nothing is added without Rachel
# ════════════════════════════════════════════════════════════════════════
DISCOVER_TAGS = ('geopolitics', 'middle-east', 'ukraine', 'china', 'world-elections',
                 'economy', 'commodities')


def discover():
    cached = _rget(DISCOVER_KEY)
    if cached and (_age_sec(cached) or 1e9) < 6 * 3600:
        return cached
    have = {w['ref'] for w in WATCHLIST}
    seen, out = set(), []
    for tag in DISCOVER_TAGS:
        data, err = _get_json('%s/events' % POLY_API,
                              {'active': 'true', 'closed': 'false', 'order': 'volume24hr',
                               'ascending': 'false', 'limit': 40, 'tag_slug': tag})
        time.sleep(POLY_SPACING_SEC)
        for e in data or []:
            s = e.get('slug')
            if not s or s in have or s in seen:
                continue
            seen.add(s)
            liq = _f(e.get('liquidity'), 0.0)
            if liq < THIN_POLY_LIQUIDITY:
                continue
            out.append({'source': 'polymarket', 'ref': s, 'title': e.get('title'),
                        'tag': tag, 'volume_24h': round(_f(e.get('volume24hr'), 0.0)),
                        'liquidity': round(liq), 'markets': len(e.get('markets') or []),
                        'ends': (e.get('endDate') or '')[:10],
                        'url': 'https://polymarket.com/event/%s' % s})
    out.sort(key=lambda r: -r['volume_24h'])
    payload = {'generated_at': _now().isoformat(), 'not_on_watchlist': out[:60],
               'note': 'Suggestions only. Add an entry to prediction_markets_watchlist.py to track one.'}
    _rset(DISCOVER_KEY, payload, 7 * 3600)
    return payload


# ════════════════════════════════════════════════════════════════════════
# SCHEDULER + ROUTES
# ════════════════════════════════════════════════════════════════════════
def _loop():
    time.sleep(120)
    try:
        from instance_lock import my_turn
    except Exception:
        my_turn = lambda job: True     # noqa: E731  (no lock module: run, fail-open)
    while True:
        try:
            if not my_turn('prediction_markets'):
                continue
            age = _age_sec(latest())
            if age is None or age >= REFRESH_EVERY_SEC - 120:
                build('scheduled')
        except Exception as e:
            print('[Markets] scheduled build failed (non-fatal): %s' % str(e)[:200])
        time.sleep(30 * 60)


def start_scheduler():
    if _state['thread']:
        return
    _state['thread'] = True
    threading.Thread(target=_loop, daemon=True, name='prediction-markets').start()


def _page_items(p, key):
    key = (key or '').lower()
    return [i for i in (p.get('items') or []) if key in [x.lower() for x in (i.get('pages') or [])]]


def register_prediction_markets_routes(app, start=True):
    from flask import jsonify, request

    def _maybe_refresh():
        if request.args.get('refresh', 'false').lower() != 'true':
            return None
        if time.time() - _state['last_manual'] < MANUAL_REFRESH_MIN_GAP:
            return 'refresh ignored: last manual refresh was under 10 minutes ago'
        _state['last_manual'] = time.time()
        build('manual')
        return 'refreshed'

    @app.route('/api/markets')
    def _pm_all():
        note = _maybe_refresh()
        p = latest()
        if not p:
            return jsonify({'available': False,
                            'note': 'First read not built yet (runs ~2 minutes after deploy).'}), 200
        out = dict(p)
        out['available'] = True
        out['age_minutes'] = round((_age_sec(p) or 0) / 60)
        if note:
            out['refresh'] = note
        return jsonify(out)

    @app.route('/api/markets/disagreements')
    def _pm_disagree():
        p = latest()
        if not p:
            return jsonify({'available': False, 'rows': []}), 200
        try:
            n = max(1, min(10, int(request.args.get('n', 3))))
        except ValueError:
            n = 3
        rows = p.get('disagreements')
        if rows is None:                         # a payload built before v1.3.0
            rows = _disagreements(p.get('items') or [])
        return jsonify({'available': True, 'generated_at': p.get('generated_at'),
                        'rows': rows[:n],
                        'note': ('What open sources show beside what bettors price. Traders\' odds never '
                                 'change an Asifah level, and this is not a forecast.')})

    @app.route('/api/markets/page/<key>')
    def _pm_page(key):
        p = latest()
        if not p:
            return jsonify({'available': False, 'items': []}), 200
        items = _page_items(p, key)
        return jsonify({'available': True, 'page': key, 'generated_at': p.get('generated_at'),
                        'age_minutes': round((_age_sec(p) or 0) / 60),
                        'label': p.get('label'), 'items': items,
                        'flagged': [i['id'] for i in items if i.get('flags')]})

    @app.route('/api/markets/debug')
    def _pm_debug():
        note = _maybe_refresh()
        p = latest() or {}
        rows = [{'id': i.get('id'), 'status': i.get('status'), 'source': i.get('source'),
                 'ref': i.get('ref'), 'error': i.get('error'),
                 'headline': (i.get('headline') or {}).get('option') or (i.get('headline') or {}).get('question'),
                 'odds': (i.get('headline') or {}).get('odds'),
                 'depth': (i.get('headline') or {}).get('depth'),
                 'change_source': (i.get('headline') or {}).get('change_source'),
                 'flags': [f['kind'] for f in i.get('flags') or []],
                 'vs_osint': (i.get('vs_osint') or {}).get('verdict'),
                 'read': i.get('read')} for i in p.get('items') or []]
        hist = _rget(HISTORY_KEY) or {}
        return jsonify({'version': __version__, 'generated_at': p.get('generated_at'),
                        'age_minutes': round((_age_sec(p) or 0) / 60) if p else None,
                        'health': p.get('health'), 'history_markets': len(hist),
                        'history_points': sum(len(v) for v in hist.values()),
                        'refresh': note, 'items': rows})

    @app.route('/api/markets/discover')
    def _pm_discover():
        return jsonify(discover())

    # v1.4.0 ---------------------------------------------------------------
    @app.route('/api/markets/cross')
    def _pm_cross():
        c = _rget(CROSS_KEY)
        if not c:
            return jsonify({'available': False, 'pairs': []}), 200
        pairs = c.get('pairs') or []
        return jsonify({'available': True, 'generated_at': c.get('generated_at'),
                        'pairs': pairs, 'splits': [pr for pr in pairs if pr.get('split')],
                        'near_misses': c.get('near_misses') or [],
                        'note': ('The same question priced on Polymarket and Kalshi. "linked" pairs are '
                                 'named in the watchlist; "matched" pairs were found by wording, with '
                                 'strict checks (matcher from world-intel-mcp, MIT). A split is 10+ points '
                                 'apart on comparable quotes. Traders\' odds never change an Asifah level.')})

    @app.route('/api/markets/calibration')
    def _pm_calibration():
        if _cross is None:
            return jsonify({'available': False}), 200
        calib = _rget(_cross.CALIB_KEY) or {}
        out = _cross.calibration_summary(calib)
        out['available'] = True
        if request.args.get('records', 'false').lower() == 'true':
            out['sample'] = sorted((calib.get('records') or {}).values(),
                                   key=lambda r: r['closed_at'], reverse=True)[:100]
        return jsonify(out)

    @app.route('/api/markets/twins/discover')
    def _pm_twins():
        if _cross is None:
            return jsonify({'available': False}), 200
        cached = _rget(_cross.TWIN_DISCOVER_KEY)
        if cached and (_age_sec(cached) or 1e9) < 6 * 3600:
            return jsonify(cached)
        c = _rget(CROSS_KEY) or {}
        shapes = [(s, i) for s, i in (c.get('poly_shapes') or [])]
        if not shapes:
            return jsonify({'available': False,
                            'note': 'No Polymarket markets banked yet (first build not done).'}), 200
        res = _cross.discover_twins(WATCHLIST, shapes, _get_json, KALSHI_API, _norm_kalshi,
                                    spacing=KALSHI_SPACING_SEC)
        _rset(_cross.TWIN_DISCOVER_KEY, res, 7 * 3600)
        return jsonify(res)

    if start:
        start_scheduler()
    print('[Markets] routes registered: /api/markets, /page/<key>, /debug, /discover, /cross, '
          '/calibration, /twins/discover (v%s, %d watched)'
          % (__version__, len(WATCHLIST)))
