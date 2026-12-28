"""
voice_budget.py -- Asifah Analytics -- ME backend
v1.0.0 -- 28 December 2026

ONE MONTHLY BUDGET FOR ALL AI WRITERS, SO THAT BIG NEWS ALWAYS HAS ROOM.

The writers (gpi_voice, regional_voice, tracker_voice, country_voice,
shock_voice) each have daily limits. If every one of them reached its limit on
every day, a month would cost about $34. The site's budget is $20. Before this
file, nothing stopped that except the Console's own cap, and that cap would also
have stopped the write-up that a reader needs most.

THE RULE
  Each write-up is one of three kinds.
    routine  the scheduled rewrites (world page, conflict pages)
    page     the short, cheap ones (regional pages once a day, country pages)
    event    a level or the main event changed
  The month has a line that grows each day. Routine write-ups stop when the
  month's spending reaches the line. Page write-ups may go $1 above it. Event
  write-ups may go $3 above it. So the line moves on every day, and an event on
  the 30th finds the same room as one on the 3rd.

    line on day d   = ROUTINE_USD x d / days in the month   ($16.50 at the end)
    most in a month = $16.50 + $3.00 = $19.50, below LIMIT_USD = $20

  When a write-up has to wait, the page keeps its last text, or the short text
  that code builds from the newest reports. The next day moves the line.

THE LEDGER is one Redis hash a month (voice:spend:YYYY-MM, UTC): the total and
the total of each writer, from the token counts of every answer. Failed checks
and second tries count too. If Redis cannot be read, the writers' own daily
limits still hold.

It reads no key, makes no call to an AI model and shows nothing on a page.
"""
import calendar
import os
from datetime import datetime, timezone

import requests

__version__ = '1.0.0'

LIMIT_USD = float(os.environ.get('VOICE_MONTH_LIMIT_USD', '20'))
ROUTINE_USD = LIMIT_USD * 0.825            # $16.50 of $20
ABOVE_LINE = {'routine': 0.0, 'page': LIMIT_USD * 0.05, 'event': LIMIT_USD * 0.15}
KIND = {'gpi': 'routine', 'tracker': 'routine', 'regional': 'page', 'country': 'page', 'shock': 'page'}
KEEP_SEC = 400 * 86400

_said = {}


def _call(*parts):
    url, tok = os.environ.get('UPSTASH_REDIS_URL'), os.environ.get('UPSTASH_REDIS_TOKEN')
    if not (url and tok):
        return None
    try:
        r = requests.post(url, headers={'Authorization': 'Bearer %s' % tok}, json=[str(p) for p in parts], timeout=5)
        return r.json().get('result') if r.status_code == 200 else None
    except Exception:
        return None


def _now(now=None):
    return now or datetime.now(timezone.utc)


def _key(now):
    return 'voice:spend:' + now.strftime('%Y-%m')


def line(now=None):
    """What routine writing may have cost by the end of today."""
    now = _now(now)
    return ROUTINE_USD * now.day / calendar.monthrange(now.year, now.month)[1]


def spent(now=None):
    """This month's total in dollars, or None when the ledger cannot be read."""
    now = _now(now)
    if not os.environ.get('UPSTASH_REDIS_URL'):
        return None
    v = _call('HGET', _key(now), 'total')
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def allow(writer, event=False, now=None):
    """True when this writer may make one more call this month. Fails open."""
    now = _now(now)
    have = spent(now)
    if have is None:
        return True
    kind = 'event' if event else KIND.get(writer, 'routine')
    top = min(line(now) + ABOVE_LINE[kind], ROUTINE_USD + ABOVE_LINE['event'])
    if have < top:
        return True
    mark = (writer, kind, now.strftime('%Y-%m-%d'))
    if mark not in _said:                       # one log line a day, not one a check
        _said.clear() if len(_said) > 200 else None
        _said[mark] = True
        print('[Voice budget] %s (%s) waits: $%.2f spent this month, room up to $%.2f today' % (writer, kind, have, top))
    return False


def add(writer, usd, now=None):
    """Put the cost of one answer into the ledger. Never raises."""
    try:
        usd = float(usd or 0)
        if usd <= 0:
            return None
        now = _now(now)
        total = _call('HINCRBYFLOAT', _key(now), 'total', '%.6f' % usd)
        if total is None:
            return None
        _call('HINCRBYFLOAT', _key(now), writer, '%.6f' % usd)
        if float(total) <= usd * 1.01:          # the first write-up of the month
            _call('EXPIRE', _key(now), KEEP_SEC)
        print('[Voice budget] %s +$%.4f, $%.2f this month (line today $%.2f, limit $%.0f)'
              % (writer, usd, float(total), line(now), LIMIT_USD))
        return float(total)
    except Exception as e:
        print('[Voice budget] cost not recorded: %s' % str(e)[:80])
        return None
