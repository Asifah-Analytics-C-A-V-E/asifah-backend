"""
Asifah Analytics -- Prediction Markets: SAME QUESTION ON TWO EXCHANGES, and
HOW SETTLED MARKETS TURNED OUT  (ME backend)
v1.0.0  (Dec 19 2026)

Rachel (Dec 19 2026): borrow world-intel-mcp's approach -- match the same event
across Polymarket and Kalshi, and score how settled markets turned out against
what they priced -- so the GPI "where traders and our sources disagree" list
can weigh the better-calibrated markets.

Asifah analyzes what open sources show. Nothing here is a forecast of ours,
nothing here changes an Asifah level, and nothing here is a flag (so it never
touches the GPI voice fingerprint). Display only.

WHAT IT ADDS TO /api/markets
  1. cross_venue (per item) and venue_splits (top level)
     When both exchanges price the same question, both prices are shown side by
     side. A pair is "split" when the two prices are 10+ points apart on
     comparable quotes (both two-sided bid/ask midpoints, spreads <= 10 points,
     neither market thin).
       linked   -- Rachel named the pair in the watchlist ('twin': '<other id>').
                   Rungs are paired by deadline (within max(3 days, 15% of the
                   time left), the borrowed tolerance). Her link stands in for
                   the wording test, so wording that differs ("by Jun 30" vs
                   "before Jul 1") does not block it.
       matched  -- found by world-intel-mcp's matcher with every gate it has
                   (years, negation, numbers, directions, deadlines, YES side)
                   at its default 0.6 threshold. A wrong match is worse than
                   none, so this errs toward missing pairs.
  2. calibration (top level)
     Every market on a watched event that settles is recorded once, with the
     price our own snapshots saw 24 hours and 7 days before it closed. Brier
     score per exchange (0 = perfect; always saying 50% scores 0.25), kept for
     400 days in Redis pm:calibration.
  3. venue_weight on each disagreement row
     An exchange with 20+ scored questions gets a weight from 0.5 (no better
     than a coin flip) to 1.0 (perfect) on the disagreement ranking. Below 20
     it stays 1.0 and says so: too few settled questions to judge.

ROUTES (registered by prediction_markets.py)
  /api/markets/cross            linked + matched pairs, splits, near misses
  /api/markets/calibration      the scored record per exchange
  /api/markets/twins/discover   Kalshi questions that look like twins of our
                                Polymarket questions (suggestions only -- add
                                'twin' to the watchlist to link one). 6h cache.

LIMITS (said plainly, from world-intel-mcp's own notes and ours)
  - Our price history starts when a market first appears on the watchlist, so
    a question settling soon after it was added has no 7-day price.
  - Status-quo ladders ("holds through <date>") settle YES at each deadline at
    prices near 95%+; they make every exchange look well calibrated. The
    'contested' Brier only scores forecasts that sat between 10% and 90%.
  - The two exchanges settle different questions, so their Brier scores are
    not a head-to-head contest.
  - Kalshi: only events still open are read, so a single Kalshi question that
    settles and closes its event the same cycle can be missed.

COST
  $0. No new requests on the 2-hour build (it reuses what the reader already
  fetched). /twins/discover makes up to 5 Kalshi list requests, on demand.
"""

import time
from datetime import datetime, timezone

from vendor_prediction_matching import (   # MIT, world-intel-mcp (see file header)
    DEFAULT_MIN_CONFIDENCE,
    MAX_COMPARABLE_SPREAD,
    brier_score,
    match_markets,
    price_at_offset,
    text_features,
)

__version__ = '1.0.0'

SPLIT_GAP = 0.10                 # 10 points apart on comparable quotes = a split
TWIN_TOL_FLOOR_DAYS = 3.0        # same tolerance world-intel-mcp uses for end dates
TWIN_TOL_HORIZON_FRACTION = 0.15

CALIB_KEY = 'pm:calibration'
CALIB_PX_KEY = 'pm:calib_px'     # light price track for EVERY open market on a watched event
CALIB_PX_EVERY_SEC = 12 * 3600   # one point per market per 12h
CALIB_PX_DAYS = 10
CALIB_PX_MAX_MARKETS = 1200
CALIB_KEEP = 800                 # newest settled records kept
CALIB_TTL = 400 * 86400
CALIB_SCAN_DAYS = 10             # look for markets settled in the last 10 days
OFFSETS = ((24, 18), (168, 36))  # (hours before close, how stale a price may be)
CONTESTED = (0.10, 0.90)
MIN_SCORED_FOR_WEIGHT = 20
TWIN_DISCOVER_KEY = 'pm:twin_discover'
_KALSHI_SKIP_CATEGORIES = {'sports', 'entertainment', 'mentions', 'social', 'climate and weather'}


def _iso(dt):
    return dt.isoformat() if dt else None


# ════════════════════════════════════════════════════════════════════════
# 1. THE MATCHER'S MARKET SHAPE
# ════════════════════════════════════════════════════════════════════════
def to_match_shape(mk, item, ev):
    """One normalised Asifah market -> world-intel-mcp's market dict."""
    kalshi = item['source'] == 'kalshi'
    q = mk.get('question') or ev.get('title') or ''
    side = '' if not kalshi else (mk.get('option') or '')
    if side.strip().lower() == q.strip().lower():
        side = ''
    return {
        'venue': 'kalshi' if kalshi else 'polymarket',
        'id': mk['mid'],
        'question': q,
        'context': ev.get('title') if ev.get('title') != q else '',
        'yes_side': side,
        'outcomes': ['Yes', 'No'] if kalshi else (mk.get('outcomes') or ['Yes', 'No']),
        'end_time': _iso(mk.get('end')),
        'probability': mk.get('prob'),
        'price_basis': mk.get('price_basis'),
        'spread': mk.get('spread'),
        'url': ev.get('url'),
        # Asifah's own fields, carried along
        '_item': item['id'],
        '_option': mk.get('option') or '',
        '_thin': None,
    }


def _open_markets(ev, now):
    return [m for m in (ev or {}).get('markets') or []
            if m.get('open') and m.get('prob') is not None and (m.get('end') is None or m['end'] > now)]


def _quote_ok(mk, thin):
    """Why a price is not a like-for-like quote ([] when it is)."""
    why = []
    if mk.get('price_basis') != 'bid_ask_midpoint':
        why.append('%s price is a %s, not a live bid/ask midpoint'
                   % ('Kalshi' if mk['mid'].startswith('kalshi:') else 'Polymarket',
                      (mk.get('price_basis') or 'price of unknown kind').replace('_', ' ')))
    sp = mk.get('spread')
    if sp is not None and sp > MAX_COMPARABLE_SPREAD:
        why.append('bid/ask spread %d points' % round(sp * 100))
    if thin:
        why.append('thin market')
    return why


def _pct(p):
    if p is None:
        return None
    v = p * 100
    if 0 < v < 1:
        return '<1%'
    if 99 < v < 100:
        return '>99%'
    return '%d%%' % round(v)


def _pair_view(k_mk, p_mk, k_item, p_item, how, thin_fn, confidence=None, reasons=None,
               inverted=False):
    kp = k_mk['prob']
    pp = p_mk['prob']
    if pp is not None and inverted:
        pp = round(1 - pp, 4)
    gap = round(kp - pp, 4) if (kp is not None and pp is not None) else None
    why = _quote_ok(k_mk, thin_fn(k_mk, 'kalshi')) + _quote_ok(p_mk, thin_fn(p_mk, 'polymarket'))
    comparable = gap is not None and not why
    split = comparable and abs(gap) >= SPLIT_GAP
    k_opt = k_mk.get('option') or ''
    p_opt = p_mk.get('option') or ''
    rung = k_opt or p_opt
    if gap is None:
        line = 'One exchange has no readable price for this question.'
    elif split:
        hi, lo = ('Kalshi', 'Polymarket') if gap > 0 else ('Polymarket', 'Kalshi')
        line = ('Traders on the two exchanges disagree%s: Kalshi %s, Polymarket %s, %d points apart. '
                '%s traders see YES as likelier than %s traders do, so neither price is settled '
                'evidence on its own.'
                % ((' on "%s"' % rung) if rung else '', _pct(kp), _pct(pp), round(abs(gap) * 100), hi, lo))
    elif comparable:
        line = ('Both exchanges price this alike%s: Kalshi %s, Polymarket %s.'
                % ((' (%s)' % rung) if rung else '', _pct(kp), _pct(pp)))
    else:
        line = ('Kalshi %s, Polymarket %s%s, but not a like-for-like comparison: %s.'
                % (_pct(kp), _pct(pp), (' (%s)' % rung) if rung else '', '; '.join(why)))
    return {
        'how': how,                                  # 'linked' or 'matched'
        'kalshi_item': k_item, 'polymarket_item': p_item,
        'kalshi': {'market_id': k_mk['mid'], 'question': k_mk.get('question'), 'option': k_opt,
                   'prob': kp, 'odds': _pct(kp), 'ends': _iso(k_mk.get('end')),
                   'price_basis': k_mk.get('price_basis')},
        'polymarket': {'market_id': p_mk['mid'], 'question': p_mk.get('question'), 'option': p_opt,
                       'prob': pp, 'odds': _pct(pp), 'ends': _iso(p_mk.get('end')),
                       'price_basis': p_mk.get('price_basis'), 'inverted': bool(inverted)},
        'gap': gap,
        'gap_points': round(gap * 100) if gap is not None else None,
        'comparable': comparable,
        'not_comparable_because': why,
        'split': bool(split),
        'match_confidence': confidence,
        'reasons': reasons or [],
        'line': line,
    }


# ════════════════════════════════════════════════════════════════════════
# 2. PAIRING
# ════════════════════════════════════════════════════════════════════════
def _pair_linked(k_open, p_open, now):
    """Rachel linked the two questions: pair rungs by deadline, one to one.

    Uses world-intel-mcp's end-date tolerance and its negation gate on the
    question wording (a 'not' on one side only is never the same question).
    """
    cands = []
    for ki, k in enumerate(k_open):
        for pi, p in enumerate(p_open):
            if not (k.get('end') and p.get('end')):
                continue
            gap_days = abs((k['end'] - p['end']).total_seconds()) / 86400
            horizon = max(0.0, (max(k['end'], p['end']) - now).total_seconds() / 86400)
            tol = max(TWIN_TOL_FLOOR_DAYS, TWIN_TOL_HORIZON_FRACTION * horizon)
            if gap_days > tol:
                continue
            kq = text_features('%s %s' % (k.get('question') or '', k.get('option') or ''))
            pq = text_features('%s %s' % (p.get('question') or '', p.get('option') or ''))
            if kq['negated'] != pq['negated']:
                continue
            cands.append((gap_days, ki, pi, tol))
    cands.sort()
    used_k, used_p, out = set(), set(), []
    for gap_days, ki, pi, tol in cands:
        if ki in used_k or pi in used_p:
            continue
        used_k.add(ki)
        used_p.add(pi)
        out.append((k_open[ki], p_open[pi],
                    ['linked in the watchlist', 'deadlines %.1f days apart (tolerance %.1f days)'
                     % (gap_days, tol)]))
    return out


def cross_venue(watch_items, events, thin_fn, now=None):
    """Pairs across the two exchanges, from markets the build already fetched.

    watch_items: the active watchlist entries; events: {item_id: ev} as
    returned by the fetchers. Returns {'pairs': [...], 'near_misses': [...],
    'by_item': {item_id: [pair, ...]}}.
    """
    now = now or datetime.now(timezone.utc)
    by_id = {w['id']: w for w in watch_items}
    pairs, used = [], set()

    # (a) linked twins
    done = set()
    for w in watch_items:
        t = w.get('twin')
        if not t or t not in by_id or (t, w['id']) in done:
            continue
        done.add((w['id'], t))
        a, b = w, by_id[t]
        if {a['source'], b['source']} != {'kalshi', 'polymarket'}:
            continue
        k_item, p_item = (a, b) if a['source'] == 'kalshi' else (b, a)
        k_ev, p_ev = events.get(k_item['id']), events.get(p_item['id'])
        if not (k_ev and p_ev):
            continue
        inverted = bool(k_item.get('twin_inverted') or p_item.get('twin_inverted'))
        for k_mk, p_mk, why in _pair_linked(_open_markets(k_ev, now), _open_markets(p_ev, now), now):
            pairs.append(_pair_view(k_mk, p_mk, k_item['id'], p_item['id'], 'linked', thin_fn,
                                    reasons=why, inverted=inverted))
            used.update((k_mk['mid'], p_mk['mid']))

    # (b) world-intel-mcp's matcher over everything else on the watchlist
    k_shapes, p_shapes, raw = [], [], {}
    for w in watch_items:
        ev = events.get(w['id'])
        if not ev:
            continue
        for mk in _open_markets(ev, now):
            if mk['mid'] in used:
                continue
            raw[mk['mid']] = (mk, w)
            (k_shapes if w['source'] == 'kalshi' else p_shapes).append(to_match_shape(mk, w, ev))
    result = {'matched': [], 'near_misses': []}
    if k_shapes and p_shapes:
        result = match_markets(k_shapes, p_shapes, min_confidence=DEFAULT_MIN_CONFIDENCE, now=now)
    for m in result['matched']:
        k_mk, k_w = raw[m['kalshi']['id']]
        p_mk, p_w = raw[m['polymarket']['id']]
        pairs.append(_pair_view(k_mk, p_mk, k_w['id'], p_w['id'], 'matched', thin_fn,
                                confidence=m['match_confidence'], reasons=m['reasons'],
                                inverted=(m['side'] == 'inverted')))

    by_item = {}
    for p in pairs:
        by_item.setdefault(p['kalshi_item'], []).append(p)
        if p['polymarket_item'] != p['kalshi_item']:
            by_item.setdefault(p['polymarket_item'], []).append(p)
    pairs.sort(key=lambda p: (not p['split'], -abs(p['gap'] or 0)))
    return {'pairs': pairs, 'near_misses': result.get('near_misses', [])[:10], 'by_item': by_item}


# ════════════════════════════════════════════════════════════════════════
# 3. HOW SETTLED MARKETS TURNED OUT
# ════════════════════════════════════════════════════════════════════════
def track_prices(px, watch_items, events, now_ts):
    """Bank one price per open market every 12h (all rungs, not just the shown ones)."""
    px = px or {}
    for w in watch_items:
        ev = events.get(w['id'])
        for mk in (ev or {}).get('markets') or []:
            if not mk.get('open') or mk.get('prob') is None or mk.get('resolved'):
                continue
            s = px.setdefault(mk['mid'], [])
            if s and now_ts - s[-1][0] < CALIB_PX_EVERY_SEC - 1800:
                continue
            s.append([round(now_ts), round(mk['prob'], 3)])
    cutoff = now_ts - CALIB_PX_DAYS * 86400
    px = {k: [p for p in v if p[0] >= cutoff] for k, v in px.items()}
    px = {k: v for k, v in px.items() if v}
    if len(px) > CALIB_PX_MAX_MARKETS:          # keep the most recently priced
        keep = sorted(px, key=lambda k: -px[k][-1][0])[:CALIB_PX_MAX_MARKETS]
        px = {k: px[k] for k in keep}
    return px


def record_settled(calib, watch_items, events, hist, px, now):
    """Add every newly settled market on a watched event to the record (once)."""
    calib = calib or {}
    recs = calib.setdefault('records', {})
    added = 0
    for w in watch_items:
        ev = events.get(w['id'])
        for mk in (ev or {}).get('markets') or []:
            if not mk.get('resolved') or mk.get('resolved_yes') is None or mk['mid'] in recs:
                continue
            closes = [d for d in (mk.get('end'), mk.get('resolved_at')) if d]
            if not closes:
                continue
            ref = min(closes)
            if (now - ref).days > CALIB_SCAN_DAYS:
                continue
            series = [(int(t), p) for t, p in (list(hist.get(mk['mid']) or []) + list(px.get(mk['mid']) or []))
                      if p is not None]
            prices = {}
            for hrs, stale in OFFSETS:
                pr, _why = price_at_offset(series, int(ref.timestamp()), hrs, stale)
                prices['%dh' % hrs] = pr
            recs[mk['mid']] = {
                'item': w['id'], 'source': w['source'], 'label': w.get('label'),
                'question': mk.get('question'), 'option': mk.get('option') or '',
                'outcome': 1 if mk['resolved_yes'] else 0,
                'closed_at': ref.isoformat(),
                'status_quo': bool(w.get('status_quo')),
                'price_before': prices,
            }
            added += 1
    if len(recs) > CALIB_KEEP:
        keep = sorted(recs, key=lambda k: recs[k]['closed_at'], reverse=True)[:CALIB_KEEP]
        calib['records'] = {k: recs[k] for k in keep}
    calib['updated_at'] = now.isoformat()
    return calib, added


def _score(rows, key):
    f = [(r['price_before'][key], r['outcome']) for r in rows if r['price_before'].get(key) is not None]
    contested = [(p, o) for p, o in f if CONTESTED[0] <= p <= CONTESTED[1]]
    b, bc = brier_score(f), brier_score(contested)
    return {'n': len(f), 'brier': round(b, 4) if b is not None else None,
            'n_contested': len(contested), 'brier_contested': round(bc, 4) if bc is not None else None,
            'yes_rate': round(sum(o for _, o in f) / len(f), 3) if f else None}


def venue_weight(score_7d):
    """0.5 (no better than always saying 50%) .. 1.0 (perfect); 1.0 until there is enough to judge."""
    if not score_7d or score_7d['n'] < MIN_SCORED_FOR_WEIGHT or score_7d['brier'] is None:
        return 1.0
    skill = max(0.0, min(1.0, 1 - score_7d['brier'] / 0.25))
    return round(0.5 + 0.5 * skill, 3)


def calibration_summary(calib):
    recs = list(((calib or {}).get('records') or {}).values())
    out = {'venues': {}, 'records': len(recs), 'updated_at': (calib or {}).get('updated_at'),
           'note': ('How settled markets turned out against what traders priced 24 hours and 7 days '
                    'before they closed. Brier score: 0 is perfect, always saying 50% scores 0.25. '
                    'The two exchanges settle different questions, so this is not a head-to-head.')}
    for venue in ('polymarket', 'kalshi'):
        rows = [r for r in recs if r['source'] == venue]
        s24, s7 = _score(rows, '24h'), _score(rows, '168h')
        w = venue_weight(s7)
        if s7['n'] < MIN_SCORED_FOR_WEIGHT:
            line = ('%s: %d settled question%s scored at 7 days so far; %d needed before its record '
                    'counts in the disagreement ranking.'
                    % (venue.title(), s7['n'], '' if s7['n'] == 1 else 's', MIN_SCORED_FOR_WEIGHT))
        else:
            line = ('%s: Brier %.3f at 7 days over %d settled questions (always saying 50%% would score '
                    '0.25); %s.' % (venue.title(), s7['brier'], s7['n'],
                                    'contested ones only: %.3f over %d' % (s7['brier_contested'], s7['n_contested'])
                                    if s7['brier_contested'] is not None else 'no contested ones yet'))
        out['venues'][venue] = {'24h': s24, '7d': s7, 'weight': w, 'line': line}
    return out


# ════════════════════════════════════════════════════════════════════════
# 4. DISCOVERY: Kalshi twins for our Polymarket questions (suggestions only)
# ════════════════════════════════════════════════════════════════════════
def discover_twins(watch_items, poly_markets, get_json, kalshi_api, norm_kalshi, spacing=1.2,
                   max_pages=5, now=None):
    """Match our open Polymarket markets against Kalshi's open events.

    poly_markets: [(match_shape_dict, item_id)] from the latest build.
    Nothing is added to the watchlist: Rachel approves each twin.
    """
    now = now or datetime.now(timezone.utc)
    have = {w['ref'] for w in watch_items if w['source'] == 'kalshi'}
    k_shapes, series_of, cursor, pages, err = [], {}, None, 0, None
    while pages < max_pages:
        params = {'status': 'open', 'with_nested_markets': 'true', 'limit': 200}
        if cursor:
            params['cursor'] = cursor
        data, e = get_json('%s/events' % kalshi_api, params)
        pages += 1
        if e:
            err = e
            break
        for ev in (data or {}).get('events') or []:
            if (ev.get('category') or '').strip().lower() in _KALSHI_SKIP_CATEGORIES:
                continue
            if ev.get('series_ticker') in have:
                continue
            for m in ev.get('markets') or []:
                mk = norm_kalshi(m, ev)
                if not mk['open'] or mk['prob'] is None:
                    continue
                shape = to_match_shape(mk, {'id': '', 'source': 'kalshi'},
                                       {'title': ev.get('title'),
                                        'url': 'https://kalshi.com/markets/%s' % (ev.get('series_ticker') or '').lower()})
                k_shapes.append(shape)
                series_of[shape['id']] = ev.get('series_ticker')
        cursor = (data or {}).get('cursor')
        if not cursor:
            break
        time.sleep(spacing)
    p_shapes = [s for s, _ in poly_markets]
    item_of = {s['id']: i for s, i in poly_markets}
    res = match_markets(k_shapes, p_shapes, now=now) if (k_shapes and p_shapes) else {'matched': []}
    rows = []
    for m in res['matched']:
        rows.append({'polymarket_item': item_of.get(m['polymarket']['id']),
                     'polymarket_question': m['polymarket']['question'],
                     'kalshi_series': series_of.get(m['kalshi']['id']),
                     'kalshi_question': m['kalshi']['question'],
                     'kalshi_yes_side': m['kalshi'].get('yes_side'),
                     'kalshi_odds': _pct(m['kalshi_yes_probability']),
                     'polymarket_odds': _pct(m['polymarket_yes_probability']),
                     'match_confidence': m['match_confidence'], 'reasons': m['reasons']})
    return {'generated_at': now.isoformat(), 'kalshi_pages_read': pages, 'kalshi_markets_read': len(k_shapes),
            'error': err, 'suggestions': rows,
            'note': ('Suggestions only. To link one, add a Kalshi entry to prediction_markets_watchlist.py '
                     'and set twin on both entries.')}
