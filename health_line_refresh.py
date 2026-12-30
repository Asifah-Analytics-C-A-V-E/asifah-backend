"""
health_line_refresh.py -- Asifah Analytics -- SHARED MODULE (the same file on the
Middle East and Africa backends)
v1.0.0 -- 28 December 2026

A CORRECTED FIGURE REACHES THE REGIONAL SUMMARY WITHIN TEN MINUTES, FOR FREE.

Why this exists: on Dec 28 the humanitarian detector (Middle East server)
corrected DR Congo's Ebola deaths from 14,000 (a case count read as deaths) to
7,021 at 18:17 UTC. The Africa summary had been built at 18:12 and keeps a build
for up to 14 hours, so its health line said "14,000 deaths, 14,000 cases" all
afternoon.

What it does
  * The humanitarian detector calls corrections() each time it saves its summary.
    Its tolls are running maximums: they never fall unless a misread was fixed.
    So a death or case figure lower than in the last saved summary is a
    correction. Each one is kept in the summary for 48 hours with an id.
  * A regional summary calls start() once. A small loop looks every ten minutes.
    For each correction it has not seen (and that is in its own scope), it
    calls the summary's own patch function, which redoes only the health line
    from the fresh rows, by code. The summary keeps its build time, so its
    regular rebuild still comes on time. The ids are saved as seen, so each
    correction is applied once.

What it costs: one Redis read every ten minutes, and one Redis write for each
correction. No scan, no news search, no call to an AI model. It changes no level.
"""
import threading
import time
from datetime import datetime, timedelta, timezone

__version__ = '1.0.0'

KEEP_HOURS = 48
LOOK_SEC = 600
FIELDS = ('reported_deaths', 'reported_cases')


def _figures(payload):
    out = {}
    for s in (payload or {}).get('signals') or []:
        if not isinstance(s, dict) or s.get('category') != 'health_emergency':
            continue
        c = str(s.get('country') or '')
        for f in FIELDS:
            try:
                v = int(s.get(f) or 0)
            except (TypeError, ValueError):
                continue
            if v:
                out[(c, f)] = max(out.get((c, f), 0), v)
    return out


def corrections(prev, new, now=None):
    """The correction list to save in `new`: those still under 48 hours in
    `prev`, plus each figure that is lower in `new` than in `prev`."""
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=KEEP_HOURS)
    kept = []
    for c in (prev or {}).get('toll_corrections') or []:
        try:
            if datetime.fromisoformat(c['at']) >= cutoff:
                kept.append(c)
        except (KeyError, TypeError, ValueError):
            continue
    was, now_f = _figures(prev), _figures(new)
    ids = {c.get('id') for c in kept}
    for (country, field), old in sorted(was.items()):
        cur = now_f.get((country, field))
        if cur is not None and cur < old:
            cid = '%s:%s:%d>%d' % (country, field, old, cur)
            if cid not in ids:
                kept.append({'id': cid, 'country': country, 'field': field,
                             'was': old, 'now': cur, 'at': now.isoformat()})
                ids.add(cid)
    return kept


def pending(hum_payload, summary, in_scope=lambda country: True):
    """Corrections in the humanitarian summary that this regional summary has
    not applied yet."""
    seen = set((summary or {}).get('health_corrections_seen') or [])
    return [c for c in (hum_payload or {}).get('toll_corrections') or []
            if isinstance(c, dict) and c.get('id') not in seen and in_scope(c.get('country'))]


def step(read_hum, read_summary, patch, save, in_scope=lambda c: True, label='summary'):
    """One look. patch(summary, new_corrections) returns the summary with its
    health line redone (or None to change nothing). Returns the ids applied."""
    summary = read_summary()
    if not isinstance(summary, dict):
        return []
    new = pending(read_hum(), summary, in_scope)
    if not new:
        return []
    patched = patch(dict(summary), new)
    if not isinstance(patched, dict):
        patched = dict(summary)        # still mark them seen: a correction is applied once
    ids = [c['id'] for c in new]
    patched['health_corrections_seen'] = (list(summary.get('health_corrections_seen') or []) + ids)[-50:]
    patched['health_line_patched_at'] = datetime.now(timezone.utc).isoformat()
    save(patched)
    print('[%s] health line redone for corrected figures: %s' % (label, ', '.join(ids)))
    return ids


_started = set()


def start(label, read_hum, read_summary, patch, save, in_scope=lambda c: True):
    if label in _started:
        return
    _started.add(label)

    def loop():
        time.sleep(LOOK_SEC)
        while True:
            try:
                step(read_hum, read_summary, patch, save, in_scope, label)
            except Exception as e:                      # never takes the server down
                print('[%s] health line look failed: %s' % (label, str(e)[:120]))
            time.sleep(LOOK_SEC)
    threading.Thread(target=loop, daemon=True).start()
    print('[%s] health line refresh: looks every %d min' % (label, LOOK_SEC // 60))
