"""
leader_voices_api.py -- Asifah Analytics -- Middle East backend only
v1.0.0 -- 27 December 2026.

GET /api/leader-voices                 every voice
GET /api/leader-voices?country=iran    the voices on one country's page

Read only. leader_voices.py (on four backends) stores who said what. This file
adds what the market did that day, from prices we ALREADY fetch:

  Brent oil, MP Materials (rare earths)   commodity tracker, hourly
  US 10-year yield, S&P 500, past Brent   market_week.py, every 6 hours
  European gas (TTF)                      Qatar stability scan

THE MARKET MOVE IS CONTEXT, NOT PROOF
  A price has many causes. The line is one full trading day's move, never the
  minute after a remark, and it always carries NOTE. A statement made after the
  close, on a weekend or on a holiday is set beside the next trading day.
  No price on file means no line. A move is never guessed.

FUTURES (Brent, TTF) roll from one delivery month to the next, and the chart
then shows a jump nobody traded (Dec 24 2026: -2.68% shown, -0.26% real). The
newest day uses the corrected change. An older Brent day is kept only when US
crude moved by about the same. An older TTF day near a month end is not used.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re
import time
from datetime import datetime, timedelta, timezone

import leader_voices as _lv

try:
    from zoneinfo import ZoneInfo
    _NY = ZoneInfo('America/New_York')
except Exception:
    _NY = timezone(timedelta(hours=-5))

__version__ = '1.0.2'   # tidy(): faults seen on the first live day

MOVES_KEY = 'leadervoice:moves:v1'
OTHERS_KEY = 'leadervoice:others:v1'
KEEP_DAYS = 21
CLOSE_HOUR = 17          # New York. Later words meet the next session.
NOTE = 'Other news may have moved the price too.'

MARKETS = {
    'brent':       {'name': 'Brent oil', 'unit': 'pct'},
    'rare_earths': {'name': 'MP Materials, a US rare earths miner', 'unit': 'pct'},
    'us10y':       {'name': 'US 10-year government bond yield', 'unit': 'bp'},
    'sp500':       {'name': 'US stocks (S&P 500)', 'unit': 'pct'},
    'eugas':       {'name': 'European gas (TTF)', 'unit': 'pct'},
}
_served = {'at': 0.0, 'data': None}


# ── Keeping each day's move ─────────────────────────────────────────────
def bank(rows, now=None):
    """rows: [(market, 'YYYY-MM-DD', move, final)]. A final figure replaces an
    earlier one; a passing one never replaces a final one."""
    now = now or datetime.now(timezone.utc)
    rows = [r for r in rows if r[0] in MARKETS and r[1] and isinstance(r[2], (int, float))
            and datetime.strptime(r[1], '%Y-%m-%d').weekday() < 5]
    if not rows:
        return {}
    moves = _lv._get(MOVES_KEY) or {}
    oldest = (now - timedelta(days=KEEP_DAYS)).date().isoformat()
    for market, day, move, final in rows:
        days = moves.setdefault(market, {})
        have = days.get(day)
        if have and have.get('final') and not final:
            continue
        days[day] = {'v': round(float(move), 2), 'final': bool(final)}
    moves = {m: {d: v for d, v in days.items() if d >= oldest} for m, days in moves.items()}
    _lv._set(MOVES_KEY, moves, 40 * 86400)
    return moves


def bank_sparklines(sparklines):
    """From the commodity tracker's own price fetch."""
    try:
        rows = []
        oil, mp = (sparklines or {}).get('oil') or {}, (sparklines or {}).get('rare_earths') or {}
        if oil.get('ticker') == 'BZ=F':
            rows.append(('brent', oil.get('price_date'), oil.get('change_pct_1d'), False))
        if mp.get('ticker') == 'MP':
            for day, move in (mp.get('day_moves') or {}).items():
                rows.append(('rare_earths', day, move, day != mp.get('price_date')))
        return bank(rows)
    except Exception as e:
        print('[Leader voices] prices skipped: %s' % str(e)[:100])
        return {}


def _daily(series):
    return {d: (series[i - 1][1], c) for i, (d, c) in enumerate(series) if i}


def bank_market_week(raw):
    """From market_week's fetch: {key: (series, ticker, error)}, series = [(day, close)]."""
    try:
        rows = []
        got = {k: (raw.get(k) or (None,))[0] or [] for k in ('tnx', 'spx', 'brent', 'wti')}
        for key, market in (('tnx', 'us10y'), ('spx', 'sp500')):
            s = got[key]
            for day, (a, b) in _daily(s).items():
                if market == 'us10y':
                    a, b = (a / 10 if a > 20 else a), (b / 10 if b > 20 else b)
                    move = (b - a) * 100
                else:
                    move = (b / a - 1) * 100
                rows.append((market, day, move, day != s[-1][0]))
        brent, wti = _daily(got['brent']), _daily(got['wti'])
        for day, (a, b) in brent.items():
            if day == got['brent'][-1][0] or day not in wti:
                continue
            x, y = (b / a - 1) * 100, (wti[day][1] / wti[day][0] - 1) * 100
            if abs(x - y) <= 1.2:
                rows.append(('brent', day, x, True))
        return bank(rows)
    except Exception as e:
        print('[Leader voices] week prices skipped: %s' % str(e)[:100])
        return {}


def bank_eu_gas(points, latest_day, latest_move):
    """points: [(day, close)] of TTF, from the Qatar scan."""
    try:
        rows = [('eugas', latest_day, latest_move, False)]
        for day, (a, b) in _daily(points or []).items():
            if day != latest_day and int(day[8:10]) < 25:
                rows.append(('eugas', day, (b / a - 1) * 100, True))
        return bank(rows)
    except Exception as e:
        print('[Leader voices] gas price skipped: %s' % str(e)[:100])
        return {}


def save_others(buckets):
    """Other leaders credited in this week's commodity news. The voices above have their own rows."""
    try:
        mine = {who.split(',')[0].lower() for v in _lv.VOICES.values() for _, who in v['names']}
        rows = []
        for r in sorted((x for b in (buckets or {}).values() for x in b), key=lambda x: x.get('date') or '', reverse=True):
            if (r.get('speaker_canonical') or '') in mine:
                continue
            if any(_lv._same(o['headline'], r['quote_short']) or o['url'] == r.get('source_url') for o in rows):
                continue
            rows.append({'who': r['speaker'], 'role': (r.get('role') or '').replace('_', ' '), 'country': r.get('country'), 'commodity': r.get('commodity'),
                         'market_id': {'oil': 'brent', 'rare_earths': 'rare_earths'}.get(r.get('commodity')), 'headline': r['quote_short'],
                         'quote': r.get('quote'), 'source': r.get('source_title'), 'url': r.get('source_url') or '', 'date': r['date']})
        _lv._set(OTHERS_KEY, {'statements': rows[:12], 'scanned_at': datetime.now(timezone.utc).isoformat()}, 2 * 86400)
        return rows[:12]
    except Exception as e:
        print('[Leader voices] other leaders skipped: %s' % str(e)[:100])
        return []


# ── What the market did ─────────────────────────────────────────────────
def session_day(iso):
    """The first trading day that could react to words spoken at this time."""
    t = datetime.fromisoformat(iso).astimezone(_NY)
    day = t.date() + timedelta(days=1 if t.hour >= CLOSE_HOUR else 0)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def _nice(day):
    return '%s %d' % (day.strftime('%b'), day.day)


def _words(market, move):
    if MARKETS[market]['unit'] == 'bp':
        if abs(move) < 0.5:
            return 'did not move'
        return '%s %.2f points' % ('rose' if move > 0 else 'fell', abs(move) / 100)
    if abs(move) < 0.05:
        return 'did not move'
    return '%s %.1f%%' % ('rose' if move > 0 else 'fell', abs(move))


def market_line(market, iso, moves, now=None):
    """{'text', 'state', ...} or None when no price is on file for that day."""
    if market not in MARKETS or not moves.get(market):
        return None
    now = (now or datetime.now(timezone.utc)).astimezone(_NY)
    name, days = MARKETS[market]['name'], moves[market]
    first = session_day(iso)
    for ahead in range(4):                      # a holiday: look at the next session
        day = first + timedelta(days=ahead)
        if day.weekday() >= 5:
            continue
        hit = days.get(day.isoformat())
        if hit:
            said = datetime.fromisoformat(iso).astimezone(_NY).date()
            when = 'on %s' % _nice(day) if day == said else 'on %s, the next trading day' % _nice(day)
            verb = _words(market, hit['v'])
            if not hit.get('final'):
                when += ', so far' if day == now.date() else ', at our last check that day'
            return {'market': market, 'name': name, 'state': 'measured', 'day': day.isoformat(), 'move': hit['v'], 'unit': MARKETS[market]['unit'],
                    'final': bool(hit.get('final')), 'text': '%s %s %s.' % (name, verb, when), 'note': NOTE}
    if first >= now.date():
        return {'market': market, 'name': name, 'state': 'waiting', 'day': first.isoformat(), 'text': 'There has been no trading in %s since.' % name}
    return None


# ── A last look at each row ─────────────────────────────────────────────
# Seen on the live pages, Dec 27 2026. Done here, on the one server that serves
# the card, so the four copies of leader_voices.py stay the same.
_ROUNDUP = re.compile(r"(?:^|[.:;!?]['’\"”]?\s+)(?:what|how|why)\b|\b\d+ outlets\b", re.I)
_TAIL = re.compile(r"^(.{15,})\s+[-–|]\s+(\S.{1,44})$")
_SAUDI_STRIKE = re.compile(r"\bsaudi(?: arabia| led|-led| coalition)?(?:'s|’s)?\s+(?:air\s?)?(?:strikes?|raids?|kills?|killed|bomb\w*|attacks?)\b", re.I)
_TRADE = re.compile(r"\b(?:red sea|ships?|shipping|vessels?|tankers?|oil|aramco|yanbu|refiner\w+|ports?|blockade|gas plant)\b", re.I)


def _searches():
    """Names of our own news searches ("Semiconductor Supply"). None is a publisher."""
    try:
        import commodity_tracker as ct
        return ct.COMMODITY_RSS_FEEDS
    except Exception:
        return {}


def tidy(s):
    """The row as a reader should see it, or None when it is not a remark."""
    s = dict(s)
    head = str(s.get('headline') or '')
    # "What Trump told kids", "how 28 outlets framed it": a story about words, not the words.
    if _ROUNDUP.search(head):
        return None
    # The Houthis describing a Saudi strike is news of the war. It says nothing on ships or oil.
    if s.get('topic') == 'houthi_shipping' and _SAUDI_STRIKE.search(head) and not _TRADE.search(head):
        return None
    head = s['headline'] = re.sub(r'\s+[-–|]\s+Breaking News, Latest News.*$', '', head)
    if s.get('source') in _searches() and 'news.google.' in str(s.get('url') or ''):
        s['source'] = 'Source not named'
    m = _TAIL.match(head)
    if m and s.get('source') in (None, '', 'Source not named'):
        s['headline'], s['source'] = m.group(1).strip(), m.group(2).strip()
    # A social post can run past the space kept for it. Stop at a whole word, and show that it goes on.
    s['headline'] = re.sub(r'^[^\w"“‘\'(]+', '', s['headline'])
    if len(head) >= _lv.SHOWN:
        s['headline'] = s['headline'].rsplit(' ', 1)[0].rstrip(' ,.;:') + '…'
    # The search engine that found a story is not its publisher.
    if re.match(r'(?:gdelt|newsapi|brave|rss)\b', str(s.get('source') or ''), re.I):
        host = re.match(r'https?://(?:www\.)?([^/:?#]+)', str(s.get('url') or ''))
        s['source'] = host.group(1) if host and 'news.google.' not in host.group(1) else 'Source not named'
    return s


# ── The answer ──────────────────────────────────────────────────────────
def build(country=None, now=None):
    now = now or datetime.now(timezone.utc)
    moves = _lv._get(MOVES_KEY) or {}
    out = []
    for vid, v in _lv.VOICES.items():
        if country and v['country'] != country:
            continue
        kept = _lv._get(_lv.KEY % vid)
        markets = {t[0]: (t[1], t[2]) for t in v['topics']}
        rows = []
        for s in filter(None, (tidy(x) for x in _lv.merge((kept or {}).get('statements'), [], now))):
            label, market = markets.get(s['topic'], (None, None))
            if label:
                rows.append(dict(s, topic_label=label, market=market_line(market, s['date'], moves, now)))
        own = ((kept or {}).get('scans') or {}).get(v['tracker'])
        last = max([x.get('at') or '' for x in ((kept or {}).get('scans') or {}).values()] or [''])
        out.append({'id': vid, 'name': v['name'], 'role': v['role'], 'country': v['country'], 'page': v['page'],
                    # "Quiet" needs a scan behind it. No scan on file is "unread", never "quiet".
                    'state': 'spoke' if rows else ('quiet' if own else 'unread'),
                    'statements': rows, 'scanned_at': last or None})
    data = {'success': True, 'version': __version__, 'window_days': _lv.WINDOW_DAYS, 'voices': out, 'note': NOTE, 'generated_at': now.isoformat()}
    if not country:
        others = _lv._get(OTHERS_KEY) or {}
        rows = []
        for s in others.get('statements') or []:
            try:
                if now - datetime.fromisoformat(s['date']) <= timedelta(days=_lv.WINDOW_DAYS):
                    rows.append(dict(s, market=market_line(s.get('market_id'), s['date'], moves, now)))
            except Exception:
                continue
        data['others'] = rows
    return data


def register_leader_voices_endpoints(app):
    from flask import jsonify, request

    @app.route('/api/leader-voices', methods=['GET'])
    def api_leader_voices():
        """Who said what this week, and what the market did that day."""
        try:
            if not _served['data'] or time.time() - _served['at'] > 300:
                _served.update(data=build(), at=time.time())
            data = dict(_served['data'])
            country = (request.args.get('country') or '').strip().lower()
            if country:
                data['voices'] = [v for v in data['voices'] if v['country'] == country]
                data.pop('others', None)
            return jsonify(data)
        except Exception as e:
            print('[Leader voices] endpoint: %s' % str(e)[:120])
            return jsonify({'success': False, 'error': 'leader voices could not be read'}), 500

    print('[Leader voices] GET /api/leader-voices registered')
