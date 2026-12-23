"""
level_gate.py -- Asifah Analytics -- SHARED MODULE (byte-identical on all 5 backends)
v1.0.1 -- 23 December 2026

ONE LEVEL RULE FOR EVERY RHETORIC TRACKER.

Rachel's standing rule (Dec 21 2026): "Volume can bring a line to L2, but L3
needs changing rhetoric or converging threads." The Dec 23 review found the
trackers enforcing three different versions of it, and many enforcing none
(one keyword could set Iran, Iraq, Syria or Libya at L3-5; article volume
alone pushed China, Japan, Taiwan, North Korea, the Gulf trio, Poland,
Moldova, Ukraine, Belarus and Turkey to L3-4).

THE RULE THIS FILE ENFORCES, LAST, ON EVERY TRACKER'S FINAL LEVEL
  * L0-L2: the tracker's own reading stands. Volume alone can reach L2.
  * L3 needs ONE of:
        - CHANGING RHETORIC: the level is higher than a week ago, or the
          tracker itself reports the trend as rising; or
        - CONVERGING THREADS: two or more separate threads (vectors, actors,
          spokes) each at L2 or higher.
  * L4 and above need TWO of: changing rhetoric, converging threads, or
    corroborated evidence (the tracker marks a tripwire as confirmed by 2+
    outlets, or raises its own black-swan flag). Three or more converging
    threads also count as two.
  * Anything the tracker cannot back this way is HELD at the highest level
    it can back (never below L2 when the tracker read L3+).
  * Boosts borrowed from another tracker do not count as a thread here.

The tracker's own number is never thrown away: result['level_gate'] keeps
the raw level, the level shown, and a plain-English reason.

HOW TRACKERS USE IT
    import level_gate
    result = level_gate.apply(result, 'iran', ladder=ESCALATION_LEVELS)

  Call it once, after the result dict is complete and BEFORE the tracker
  caches it or writes its fingerprints, so every reader sees the same level.

Week-ago readings live in Redis (level_gate:history:<tracker>, one small
list, written at most every 6 hours). With no history yet, a tracker's own
"rising" trend flag stands in. Every function fails OPEN: if anything goes
wrong the tracker's own result is returned unchanged.

PUBLIC API
  apply(result, tracker, ladder=None, level_keys=None, cap=None) -> result
  decide(raw_level, threads, changed, corroborated, cap=None)    -> (level, basis)
  rule_level(count, live, kinetic_outlets, black_swan=False, cap=4,
             volume_for_l2=5)                                     -> (level, basis)
"""

import json
import os
from datetime import datetime, timezone, timedelta

__version__ = '1.0.1'

LEVEL_KEYS = ('theatre_level', 'theatre_escalation_level', 'overall_level',
              'escalation_level', 'theater_level')
# Numeric fields that describe the country as a whole, never a thread.
_NOT_THREADS = set(LEVEL_KEYS) | {
    'alert_level', 'max_level', 'composite_level', 'platform_level', 'theatre_level_platform',
    'inbound_max_level', 'outbound_max_level', 'peak_level', 'regional_level', 'level',
    'raw_level', 'previous_level', 'baseline_level', 'display_level', 'target_level',
}
_THREAD_CONTAINERS = ('vectors', 'actors', 'actor_results', 'vector_levels', 'actor_levels',
                      'fronts', 'spokes', 'axes', 'lanes')
_THREAD_LEVEL_FIELDS = ('level', 'max_level', 'escalation_level', 'current_level', 'alert_level')
# Word levels some trackers use for vectors and actors.
_WORD_LEVELS = {'quiet': 0, 'none': 0, 'baseline': 0, 'normal': 0, 'low': 1, 'watch': 1,
                'monitoring': 1, 'elevated': 2, 'medium': 2, 'moderate': 2, 'warning': 2,
                'high': 3, 'severe': 3, 'surge': 4, 'critical': 4, 'breached': 4}
# Threads that pull DOWN (anchors, talks, ceasefires) are not escalation threads.
_CALMING_WORDS = ('anchor', 'diplomat', 'mediation', 'deesc', 'de_esc', 'ceasefire', 'peace',
                  'green', 'stability', 'resilience', 'cohesion', 'talks', 'negotiat')
_RISING = ('rising', 'increasing', 'escalating', 'up', 'surging', 'climbing', 'worsening')
_TREND_FIELDS = ('trajectory', 'trend', 'momentum', 'direction', 'theatre_trend',
                 'level_trend', 'trajectory_label')

HISTORY_PREFIX = 'level_gate:history:'
HISTORY_DAYS = 21
HISTORY_MIN_GAP_HOURS = 6
_WEEK_WINDOW = (4, 10)          # "a week ago" = readings 4 to 10 days old


# ── Redis (Upstash REST); every call fails quietly ──────────────────────
def _redis_cfg():
    url = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
    tok = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
    return (url, tok) if url and tok else (None, None)


def _redis_get(key):
    url, tok = _redis_cfg()
    if not url:
        return None
    try:
        import requests
        r = requests.get('%s/get/%s' % (url, key), headers={'Authorization': 'Bearer %s' % tok},
                         timeout=4)
        if r.ok:
            data = r.json().get('result')
            if data:
                return json.loads(data) if isinstance(data, str) else data
    except Exception:
        pass
    return None


def _redis_set(key, value, ttl):
    url, tok = _redis_cfg()
    if not url:
        return False
    try:
        import requests
        r = requests.post('%s/set/%s' % (url, key),
                          headers={'Authorization': 'Bearer %s' % tok,
                                   'Content-Type': 'application/json'},
                          params={'EX': int(ttl)}, data=json.dumps(value), timeout=4)
        return r.ok
    except Exception:
        return False


# ── Reading a tracker's result ──────────────────────────────────────────
def _int(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(v)
    return None


def _raw_level(result, level_keys):
    vals = [(_int(result.get(k)), k) for k in level_keys if k in result]
    vals = [(v, k) for v, k in vals if v is not None]
    return (max(v for v, _ in vals), [k for _, k in vals]) if vals else (None, [])


def _level_of(value):
    lv = _int(value)
    if lv is None and isinstance(value, str):
        lv = _WORD_LEVELS.get(value.strip().lower())
    return lv


def _skip_name(name, exclude):
    n = str(name).lower()
    return (n in exclude or n.startswith('raw_') or 'peak' in n or n.endswith('max_level')
            or any(w in n for w in _CALMING_WORDS))


def _threads(result, exclude=()):
    """Separate escalation threads (vectors, actors, spokes) at L2 or higher.

    Containers (vectors/actors/spokes) are read first. Only when a tracker has
    none are its top-level <thread>_level fields used, so one thread is never
    counted twice. Copies of the country level, peaks, raw readings and
    calming threads (anchors, talks) never count."""
    exclude = set(_NOT_THREADS) | set(exclude or ())
    lit = {}
    for ck in _THREAD_CONTAINERS:
        box = result.get(ck)
        if not isinstance(box, dict):
            continue
        for name, item in box.items():
            if _skip_name(name, exclude):
                continue
            lv = _level_of(item)
            if lv is None and isinstance(item, dict):
                for f in _THREAD_LEVEL_FIELDS:
                    lv = _level_of(item.get(f))
                    if lv is not None:
                        break
            if lv is not None and lv >= 2:
                lit.setdefault(str(name), lv)
    if lit:
        return lit
    for key, val in result.items():
        if not key.endswith('_level') or _skip_name(key, exclude):
            continue
        lv = _int(val)
        if lv is not None and lv >= 2:
            lit[key[:-6]] = lv
    return lit


def _rising(result):
    for f in _TREND_FIELDS:
        v = result.get(f)
        if isinstance(v, dict):
            v = v.get('direction') or v.get('label') or v.get('trend')
        if isinstance(v, str) and any(w in v.lower() for w in _RISING):
            return True
    return False


def _corroborated(obj, depth=0):
    """True when the tracker itself marks evidence as confirmed by 2+ outlets
    (evidence/grade 'corroborated', a confirmed tripwire) or raises a black-swan flag."""
    if depth > 3:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in ('evidence', 'grade', 'evidence_grade', 'corroboration') and \
                    isinstance(v, str) and v.lower() == 'corroborated':
                return True
            if kl in ('black_swan', 'confirmed_tripwires') and v:
                return True
            if isinstance(v, (dict, list)) and _corroborated(v, depth + 1):
                return True
    elif isinstance(obj, list):
        return any(_corroborated(x, depth + 1) for x in obj[:40])
    return False


# ── History: was the level lower a week ago? ────────────────────────────
def _changed_vs_week(tracker, raw, now):
    """(changed: bool|None, week_ago_level). None = no reading from a week ago yet.
    Also records today's raw reading (at most every 6 hours)."""
    key = HISTORY_PREFIX + str(tracker)
    hist = _redis_get(key)
    hist = hist if isinstance(hist, list) else []
    rows = []
    for row in hist:
        try:
            ts = datetime.fromisoformat(str(row.get('ts')))
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            rows.append((ts, int(row.get('raw', 0))))
        except Exception:
            continue
    lo, hi = _WEEK_WINDOW
    week = [lv for ts, lv in rows if timedelta(days=lo) <= now - ts <= timedelta(days=hi)]
    changed = None if not week else raw > min(week)
    if not rows or (now - max(ts for ts, _ in rows)) >= timedelta(hours=HISTORY_MIN_GAP_HOURS):
        keep = [{'ts': ts.isoformat(), 'raw': lv} for ts, lv in rows
                if now - ts <= timedelta(days=HISTORY_DAYS)]
        keep.append({'ts': now.isoformat(), 'raw': int(raw)})
        _redis_set(key, keep[-200:], ttl=(HISTORY_DAYS + 2) * 86400)
    return changed, (min(week) if week else None)


# ── The rule ────────────────────────────────────────────────────────────
def decide(raw_level, threads, changed, corroborated, cap=None):
    """Apply the house rule to a raw level. Returns (level, basis)."""
    raw = int(raw_level or 0)
    n = len(threads or {})
    names = ', '.join(sorted(threads or {}))[:160]
    if raw <= 2:
        return raw, 'L%d needs no gate (volume can reach L2).' % raw
    supports = []
    if changed:
        supports.append('the rhetoric has risen since last week')
    if n >= 2:
        supports.append('%d threads are converging (%s)' % (n, names))
    if corroborated:
        supports.append('the tracker has evidence confirmed by two or more outlets')
    strength = len(supports) + (1 if n >= 3 else 0)
    if strength >= 2:
        allowed = raw
    elif strength == 1:
        allowed = min(raw, 3)
    else:
        allowed = 2
    if cap is not None:
        allowed = min(allowed, int(cap))
    if allowed >= raw:
        return raw, 'L%d stands: %s.' % (raw, '; '.join(supports))
    if allowed == 2:
        return 2, ('Held at L2 (tracker read L%d): fewer than two threads are active and nothing shows '
                   'the rhetoric rising since last week. Without that, a reading tops out at L2.' % raw)
    return allowed, ('Held at L%d (tracker read L%d): %s, but L4 and above need two kinds of support.'
                     % (allowed, raw, '; '.join(supports)))


def rule_level(count, live, kinetic_outlets, black_swan=False, cap=4, volume_for_l2=5):
    """The same rule, for spoke builders that count items and live threads
    directly (russia_front_spokes.py). Returns (level, basis)."""
    live = list(live or [])
    if black_swan:
        return min(cap, 4), 'tracker black-swan flag (e.g. casualties)'
    if kinetic_outlets >= 3 and len(live) >= 2:
        return min(cap, 4), 'kinetic incident on %d outlets plus %s' % (
            kinetic_outlets, ', '.join(k for k in live if k != 'kinetic'))
    if 'kinetic' in live:
        return min(cap, 3), 'kinetic incident reported by %d outlets' % kinetic_outlets
    if len(live) >= 2:
        return min(cap, 3), 'converging threads: %s' % ', '.join(live)
    if count >= volume_for_l2:
        return 2, 'volume only (%d items) -- volume tops out at L2' % count
    if count >= 1:
        return 1, 'rhetoric present (%d items)' % count
    return 0, 'no item named Russia and this country this cycle'


def _relabel(result, level, ladder):
    """Keep label/colour fields in step with a held level, when the tracker's
    ladder ({level: {'label':..., 'color':...}}) is given."""
    if not isinstance(ladder, dict):
        return
    rung = ladder.get(level) or ladder.get(str(level))
    if not isinstance(rung, dict):
        return
    for lk in ('overall_label', 'theatre_label', 'theatre_escalation_label', 'level_label',
               'escalation_label'):
        if lk in result and rung.get('label'):
            result[lk] = rung['label']
    for ck in ('overall_color', 'theatre_color', 'theatre_escalation_color', 'level_color',
               'escalation_color'):
        if ck in result and rung.get('color'):
            result[ck] = rung['color']


def apply(result, tracker, ladder=None, level_keys=None, cap=None, now=None):
    """Gate a tracker's final result in place and return it. Fails open."""
    if not isinstance(result, dict):
        return result
    try:
        keys = tuple(level_keys or LEVEL_KEYS)
        raw, present = _raw_level(result, keys)
        if raw is None:
            return result
        now = now or datetime.now(timezone.utc)
        threads = _threads(result, exclude=keys)
        changed, week_ago = _changed_vs_week(tracker, raw, now)
        trend_rising = _rising(result)
        changed_any = bool(changed) or (changed is None and trend_rising)
        corroborated = _corroborated(result)
        level, basis = decide(raw, threads, changed_any, corroborated, cap=cap)
        if level < raw:
            for k in present:
                v = _int(result.get(k))
                if v is not None and v > level:
                    result[k] = level
            _relabel(result, level, ladder)
            print('[Level Gate] %s: L%d -> L%d. %s' % (tracker, raw, level, basis))
        result['level_gate'] = {
            'version': __version__,
            'raw_level': raw,
            'level': level,
            'held': level < raw,
            'basis': basis,
            'threads_at_l2_plus': threads,
            'changed_vs_week': changed,
            'week_ago_level': week_ago,
            'trend_rising': trend_rising,
            'corroborated': corroborated,
            'checked_at': now.isoformat(),
        }
    except Exception as e:
        try:
            print('[Level Gate] %s: skipped (%s)' % (tracker, str(e)[:80]))
        except Exception:
            pass
    return result
