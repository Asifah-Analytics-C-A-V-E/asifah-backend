"""
market_day_change.py
Asifah Analytics -- one way to work out a one-day market change
v1.0.0 -- December 24, 2026

WHY THIS EXISTS
Yahoo's chart answer carries `chartPreviousClose`. That is the close before the
CHART starts, not yesterday's close. On a one-month chart it is a month old, on
a five-day chart a week old. Cards that used it showed a month's or a week's
move under a "24h" label (seen live Dec 24 2026: Hang Seng +3.77% "today"
against a true +0.46%; S&P 500 +3.26% against +0.71%).

HOW THE PREVIOUS CLOSE IS PICKED
  1. Futures (symbols ending =F): the close before Yahoo's one-day chart. The
     daily chart joins different contract months end to end, so on the day it
     moves to the next month the last two closes belong to different contracts.
     Seen live Dec 24 2026: February Brent closed at 90.65, March at 88.45;
     the joined chart said -2.68% on a day the March contract moved -0.26%.
  2. Everything else: the last daily close dated before the session the price
     belongs to. Yahoo can send today's price with today's bar still empty, so
     dates are compared, not positions.
  3. A chart with a single bar (Yahoo does this for some Gulf and Manila
     indexes): `chartPreviousClose` really is the session before that bar.
     Checked Dec 24 2026: Riyadh -0.09%, the exchange's own figure.
When none of these gives an answer the result is None: unknown, never 0%.

Same file in the Middle East, Asia and Western Hemisphere backends.
COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

from datetime import datetime, timezone
from urllib.parse import quote as _urlquote

import requests

__version__ = '1.0.0'

_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
       '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')


def _number(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else None


def daily_points(result):
    """[(date in the exchange's own calendar, close), ...], oldest first."""
    meta = (result or {}).get('meta') or {}
    try:
        off = int(meta.get('gmtoffset') or 0)
    except (TypeError, ValueError):
        off = 0
    closes = (((result or {}).get('indicators') or {}).get('quote') or [{}])[0].get('close') or []
    out = []
    for ts, c in zip((result or {}).get('timestamp') or [], closes):
        c = _number(c)
        if c is None:
            continue
        day = datetime.fromtimestamp(int(ts) + off, tz=timezone.utc).date().isoformat()
        if out and out[-1][0] == day:
            out[-1] = (day, c)
        else:
            out.append((day, c))
    return out


def session_date(result, points=None):
    """The day the price belongs to, in the exchange's own calendar."""
    meta = (result or {}).get('meta') or {}
    try:
        return datetime.fromtimestamp(int(meta['regularMarketTime']) + int(meta.get('gmtoffset') or 0),
                                      tz=timezone.utc).date().isoformat()
    except (KeyError, TypeError, ValueError):
        points = daily_points(result) if points is None else points
        return points[-1][0] if points else None


def futures_previous_close(symbol, timeout=10):
    """Previous settlement of the contract Yahoo quotes now, or None."""
    for host in ('query1', 'query2'):
        try:
            r = requests.get('https://%s.finance.yahoo.com/v8/finance/chart/%s'
                             % (host, _urlquote(symbol, safe='')),
                             headers={'User-Agent': _UA}, timeout=timeout)   # no range = one day
            if r.status_code != 200:
                continue
            res = ((r.json().get('chart') or {}).get('result') or [None])[0]
            meta = (res or {}).get('meta') or {}
            if str(meta.get('range') or '1d') != '1d':
                continue
            prev = _number(meta.get('chartPreviousClose')) or _number(meta.get('previousClose'))
            if prev:
                return prev
        except Exception as e:
            print('[Day Change] %s via %s: %s' % (symbol, host, str(e)[:90]))
    return None


def previous_close(result, symbol=''):
    """Close of the session before the one the price belongs to, or None.

    `result` is chart.result[0] of a DAILY Yahoo chart (interval=1d)."""
    if str(symbol).upper().endswith('=F'):
        prev = futures_previous_close(symbol)
        if prev:
            return prev
    points = daily_points(result)
    if not points:
        return None
    day = session_date(result, points)
    before = [c for d, c in points if d < day]
    if before:
        return before[-1]
    return _number(((result or {}).get('meta') or {}).get('chartPreviousClose'))


def change_pct(price, prev):
    """Percent change, or None when either side is unknown."""
    price, prev = _number(price), _number(prev)
    return (price - prev) / prev * 100 if price and prev else None
