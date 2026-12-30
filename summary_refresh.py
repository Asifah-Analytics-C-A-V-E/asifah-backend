"""
summary_refresh.py -- Asifah Analytics -- SHARED MODULE (the same file on all five backends)
v1.0.0 -- 28 December 2026

THE REGIONAL SUMMARY MUST SHOW THE LEVEL THAT THE COUNTRY CARD SHOWS.

Why this exists: on Dec 28 the Western Hemisphere summary and map said that
Argentina was at L3 while its card said L2. Both were right when they were made.
The summary was built at 13:26 from the saved scan (L3). The next scan ended at
13:29 (L2). The summary is built only every two hours, so the page showed two
levels for one country until then.

What it does
  * level_gate.py calls scanned() at the end of every scan, with the level;
  * a small loop looks once a minute, two minutes after a scan ended (the
    tracker has saved its result by then). If the level is not the level in the
    saved summary, it builds the summary again.

What it costs: nothing between scans. One Redis read for each scan that ended,
and one rebuild when a level moved, at most one every ten minutes. No scan, no
news search, no call to an AI model. It changes no level.

A tracker that does not use level_gate.py (Poland, Belarus) waits for the timer.
"""
import threading
import time

__version__ = '1.0.0'

LOOK_SEC = 60           # how often the loop looks at the marks in memory
SETTLE_SEC = 120        # a scan saves its result well within this time
GAP_SEC = 600           # at most one extra rebuild in ten minutes

_lock = threading.Lock()
_marks = {}             # tracker -> (when its scan ended, level)
_state = {'started': False, 'last': 0.0}


def scanned(tracker, level, now=None):
    """Called by level_gate.apply(). Never raises."""
    try:
        with _lock:
            _marks[str(tracker)] = (time.time() if now is None else now, int(level))
    except (TypeError, ValueError):
        pass


def _levels(summary):
    out = {}
    for th, t in ((summary or {}).get('theatre_summary') or {}).items():
        try:
            out[th] = int((t or {}).get('level'))
        except (TypeError, ValueError):
            continue
    return out


def step(read, rebuild, label='BLUF', now=None):
    """One look. Returns the list of moved countries when it started a rebuild."""
    now = time.time() if now is None else now
    if now - _state['last'] < GAP_SEC:
        return []                                   # the marks stay for a later look
    with _lock:
        due = {t: m for t, m in _marks.items() if now - m[0] >= SETTLE_SEC}
        for t in due:
            _marks.pop(t)
    if not due:
        return []
    shown = _levels(read())
    moved = sorted((t, shown[t], lv) for t, (_, lv) in due.items() if t in shown and shown[t] != lv)
    if moved:
        _state['last'] = now
        print('[%s] built again: %s' % (label, ', '.join('%s L%d -> L%d' % m for m in moved)))
        rebuild()
    return moved


def start(label, read, rebuild):
    """read() gives the saved summary; rebuild() builds a new one in the background."""
    if _state['started']:
        return
    _state['started'] = True

    def loop():
        while True:
            time.sleep(LOOK_SEC)
            try:
                step(read, rebuild, label)
            except Exception as e:
                print('[%s] summary check skipped: %s' % (label, str(e)[:120]))
    threading.Thread(target=loop, daemon=True, name='summary-refresh').start()
