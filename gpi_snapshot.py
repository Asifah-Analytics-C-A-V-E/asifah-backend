"""
Asifah Analytics -- GPI Snapshot Writer  (Newsletter Slice 1)
v1.1.0 -- Dec 24 2026  |  ME backend (lives beside global_pressure_index.py)
  (v1.0.0 Jul 23 2026; v1.1.0 stamps the scoring rules in force, never adds a
   second entry for a day when the archive cannot be read, keeps a fuller
   reading over a thinner one, and saves the per-country record after it,
   see gpi_countries.py)

WHY THIS EXISTS
═══════════════════════════════════════════════════════════════════════
Until now the Global Pressure Index had no memory. Every scan overwrote the
last one, so the platform could describe the present moment but never answer
"what CHANGED?" -- which is the entire premise of the weekly newsletter and,
more importantly, of the platform's own estimative voice. "Historically
precedes" is a claim about time; you cannot make it from a single frame.

This module banks one lean snapshot per UTC day so that deltas, streaks, and
week-over-week reads become computable. Time-series can only accumulate in
wall-clock time -- it cannot be backfilled -- so this runs from day one and
the analysis layer (gpi_delta.py, Slice 2) reads whatever has accrued.

DESIGN: LEAN AND STABLE ON PURPOSE
═══════════════════════════════════════════════════════════════════════
We deliberately do NOT snapshot the whole GPI payload. Capturing everything
means that the day the GPI schema evolves, every historical snapshot stops
comparing cleanly and the archive silently rots. Instead we store a small,
boring core -- levels, labels, categories, counts, identities -- versioned
with `v`, so it survives schema churn.

Signal IDENTITY is the crux: `region|theatre|category` is stable across scans,
which is what lets Slice 2 say "this signal is NEW today" vs "this signal has
been present for six days."

STORAGE (per the Mar 30 2026 architecture decision)
═══════════════════════════════════════════════════════════════════════
  Redis LIST  gpi:history:daily   -- newest first (LPUSH + LTRIM)
  Cap         84 entries          -- 12 weeks of daily snapshots
  TTL         NONE                -- history is the product; it must not expire
  Cadence     one snapshot per UTC day; a same-day re-run REPLACES the day's
              entry rather than adding a duplicate.

ENDPOINTS
═══════════════════════════════════════════════════════════════════════
  GET /api/gpi/snapshot            -- write today's snapshot now (idempotent)
  GET /api/gpi/history?days=N      -- read back the archive
  GET /debug/gpi-snapshot          -- Redis round-trip + archive health

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import json
import time
import threading
from datetime import datetime, timezone

import requests

__version__ = '1.1.0'
SNAPSHOT_SCHEMA_VERSION = 2


# ============================================================
# CONFIG
# ============================================================
UPSTASH_REDIS_URL   = (os.environ.get('UPSTASH_REDIS_URL')
                       or os.environ.get('UPSTASH_REDIS_REST_URL') or '')
UPSTASH_REDIS_TOKEN = (os.environ.get('UPSTASH_REDIS_TOKEN')
                       or os.environ.get('UPSTASH_REDIS_REST_TOKEN') or '')

HISTORY_KEY   = 'gpi:history:daily'
HISTORY_CAP   = 400                   # ~13 months of daily snapshots
# Raised from 84 (12 weeks) on Jul 25 2026. Reason: the wheel-trajectory read
# below asks "is Russia's influence contracting" -- a claim about a YEAR, not a
# quarter. A 12-week archive can only ever answer a 12-week question.
#
# Retention is the one thing that cannot be fixed retroactively: history you
# did not keep is gone. Cost is trivial -- ~1.5KB/day with the wheels slice
# means the full 400-day archive is under a megabyte.
GPI_CACHE_KEY = 'gpi:global:latest'   # written by global_pressure_index.py

SNAPSHOT_INTERVAL_HOURS = 24
SNAPSHOT_BOOT_DELAY_SEC = 120         # let the app settle before first write

_snapshot_lock = threading.Lock()
_snapshot_running = False


# ============================================================
# REDIS (command-array to base URL, with the scheme guard learned Jul 23)
# ============================================================
def _redis_cmd(cmd_array, timeout=10):
    """
    Execute an Upstash REST command array. Returns (ok, result).

    Command-array form is used rather than path-style because snapshot payloads
    are large JSON blobs -- path-style would require URL-encoding the value into
    the URL and would break on length limits.
    """
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        print('[GPI Snapshot] Redis not configured -- URL or TOKEN missing')
        return False, None
    if not UPSTASH_REDIS_URL.startswith('http'):
        print("[GPI Snapshot] ABORT -- UPSTASH_REDIS_URL is not an https REST URL "
              "(starts with '%s...'). Upstash REST needs the https:// endpoint, "
              "not a redis:// connection string." % UPSTASH_REDIS_URL[:10])
        return False, None
    try:
        resp = requests.post(
            UPSTASH_REDIS_URL,
            headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN},
            json=cmd_array,
            timeout=timeout,
        )
        if resp.status_code != 200:
            print('[GPI Snapshot] Redis %s FAILED: HTTP %s body=%s'
                  % (cmd_array[0], resp.status_code, resp.text[:160]))
            return False, None
        return True, resp.json().get('result')
    except Exception as e:
        print('[GPI Snapshot] Redis %s EXCEPTION: %s: %s'
              % (cmd_array[0], type(e).__name__, str(e)[:140]))
        return False, None


def _redis_get_json(key):
    ok, result = _redis_cmd(['GET', key])
    if not ok or not result:
        return None
    try:
        return json.loads(result)
    except Exception:
        return None


# ============================================================
# SAFE ACCESSORS
# ============================================================
def _d(v):
    return v if isinstance(v, dict) else {}


def _l(v):
    return v if isinstance(v, list) else []


def _i(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _s(v, default=''):
    return v if isinstance(v, str) else default


# ============================================================
# SIGNAL IDENTITY -- the crux of every delta computation
# ============================================================
def signal_identity(sig):
    """
    Build a STABLE identity for a GPI signal.

    Delta analysis lives or dies on this: to say "this signal is new today" we
    need a key that survives re-scans, text edits, and score changes. Category +
    theatre + region is stable; short_text is not (prose gets tuned).

    GPI signals carry either `region` (str) or `regions` (list) -- handle both.
    """
    sig = _d(sig)
    theatre = _s(sig.get('theatre'), 'unknown')
    category = _s(sig.get('category'), 'unknown')

    # GLOBAL-THEATRE SIGNALS ARE KEYED WITHOUT REGION (Sep 2026).
    # A global narrative spans several regions, and the different places it
    # surfaces describe that differently: top_signals carries
    # regions=['me','europe'], _all_signals_raw carries no region at all, and
    # narratives carry their own list. Deriving the prefix from whichever
    # happened to be first produced TWO identities for one signal --
    # 'global|global|nuclear_signaling_global' and
    # 'me|global|nuclear_signaling_global' -- which double-counts it in the
    # archive and makes it appear and resolve as the source mix shifts.
    #
    # A signal filed at theatre='global' IS the global one; region adds nothing
    # to its identity and only destabilises it. Regional signals keep their
    # region, which is single-valued and stable there.
    if theatre == 'global':
        return 'global|global|%s' % category

    region = _s(sig.get('region'))
    if not region:
        regions = _l(sig.get('regions'))
        region = _s(regions[0]) if regions else 'global'
    return '%s|%s|%s' % (region, theatre, category)


# ============================================================
# SNAPSHOT DISTILLATION
# ============================================================
def _extract_wheels(g):
    """Per-hub, per-spoke levels + trajectory from the GPI convergence panel.

    THIS IS THE MEMORY THAT MAKES TRAJECTORY MEAN ANYTHING. A tracker emitting
    "Russia contracting in Mali" states one cycle. Only an archive can say
    "contracting for six consecutive weeks" -- and that second sentence is the
    one a pattern-detection product is actually built on.

    Shape stays deliberately flat and schema-stable, same discipline as the rest
    of this module: levels and short enums only, no prose, no nested payloads.

        {'russia': {'mali': {'l': 3, 't': 'contracting', 'c': 'multi_source'},
                    'sudan': {'l': 4, 't': 'holding',    'c': 'no_evidence'}},
         'china':  {'kazakhstan': {'l': 2, 't': 'expanding', 'c': 'claim_sourced'}}}

    Keys are one character because this record is written daily for 400 days --
    the difference is real at that multiple, and nothing here is read by a human.
    """
    out = {}
    panel = _d(g.get('convergence_panel'))
    if not panel:
        return out
    for wheel in _l(panel.get('resident_wheels')):
        w = _d(wheel)
        hub = _s(w.get('hub'))
        if not hub or w.get('readable') is False:
            continue          # absence-honest: an unreadable wheel records nothing
        spokes = {}
        for spoke in _l(w.get('spokes')):
            s = _d(spoke)
            country = _s(s.get('country'))
            if not country:
                continue
            rec = {'l': _i(s.get('level'))}
            # State matters as much as level: 'not_reporting' is a coverage gap,
            # not a quiet spoke, and a trend built over gaps would be fiction.
            st = _s(s.get('state'))
            if st and st != 'dark':
                rec['s'] = st
            tr = _d(s.get('trajectory'))
            if not tr and isinstance(s.get('trajectory'), str):
                rec['t'] = _s(s.get('trajectory'))
            elif tr:
                rec['t'] = _s(tr.get('direction'))
                if tr.get('confidence'):
                    rec['c'] = _s(tr.get('confidence'))
            spokes[country] = rec
        if spokes:
            out[hub] = spokes
    return out


def _rules_version(when):
    try:
        import scoring_rules
        return scoring_rules.version_at(when)
    except Exception:
        return None


def build_snapshot(gpi_data, captured_at=None):
    """
    Distill a full GPI payload into the lean, schema-stable snapshot record.

    Everything captured here is a level, label, count, or identity -- no prose
    bodies, no colors, no nested payloads. That is deliberate: the archive has
    to stay comparable across future GPI schema changes.
    """
    g = _d(gpi_data)
    now = captured_at or datetime.now(timezone.utc)

    # ── axes ──
    axes_block = _d(_d(g.get('pressure_axes')).get('axes'))
    axes = {}
    for axis_name, axis in axes_block.items():
        a = _d(axis)
        axes[axis_name] = {
            'level': _i(a.get('level')),
            'signal_count': _i(a.get('signal_count')),
        }

    # ── regions ──
    #
    # BUG FIXED Sep 2026: an UNREACHABLE region was written to history as
    # `available: False, level: 0` -- indistinguishable from a region that was
    # reachable and genuinely calm. Render free-tier services sleep, so a
    # snapshot taken while Europe was cold recorded "Europe: CRITICAL -> 0,
    # trackers -12" and the delta reported it as a regional COLLAPSE.
    #
    # Absence-honesty applies at the snapshot layer too: a level of 0 must mean
    # MEASURED CALM. When the region could not be read, `reachable` is False and
    # `level` is None, so a consumer can tell "we did not see it" from "we saw
    # nothing happening". The delta skips level comparison on unreachable
    # regions rather than scoring the gap as a change.
    regions = {}
    for card in _l(g.get('regional_cards')):
        c = _d(card)
        key = _s(c.get('region'), 'unknown')
        _available = bool(c.get('available', False))
        _live = _i(c.get('trackers_live'))
        # Reachable means the backend answered. A region that answers with zero
        # live trackers is a coverage problem, not an outage -- both are worth
        # recording, but they are NOT the same fact.
        _reachable = _available and _live > 0
        regions[key] = {
            'level':          _i(c.get('level')) if _reachable else None,
            'posture':        _s(c.get('posture_label')) if _reachable else None,
            'available':      _available,
            'reachable':      _reachable,
            'trackers_live':  _live,
            'trackers_total': _i(c.get('trackers_total')),
            'avg_score':      c.get('avg_score', 0) if _reachable else None,
        }
        if not _reachable:
            print('[GPI Snapshot] region %s UNREACHABLE at capture '
                  '(available=%s, trackers_live=%d) -- level recorded as None, '
                  'NOT as 0. An outage must never enter history as calm.'
                  % (key, _available, _live))

    # ── signals (identity + level only) ──
    #
    # BUG FIXED Sep 2026: this iterated `top_signals` ONLY -- a priority-ranked
    # list capped at 20. The delta therefore measured changes in a LEADERBOARD,
    # not changes in the world: a signal that was completely unchanged but got
    # displaced by two higher-priority arrivals was reported as RESOLVED.
    #
    # Observed on 4 Sep: hub_network_breadth, contested_spoke and
    # humanitarian_lebanon all appeared in delta.resolved while being present
    # and active in the very same payload. Lebanon's humanitarian crisis --
    # unchanged, still L5 -- read as having ended because two new signals
    # outranked it. `appeared` and `resolved` are the delta's headline output,
    # so this made the whole feature untrustworthy without ever erroring.
    #
    # Now unions three sources so a signal's presence in the archive does not
    # depend on where it placed in a ranking that day:
    #   _all_signals_raw  every signal the GPI computed (uncapped)
    #   top_signals       the ranked view (kept for `priority`/`label` detail)
    #   narratives        global composites that never enter top_signals at all
    # Deduped on identity; richer records win so labels stay populated.
    _signal_sources = (
        _l(g.get('_all_signals_raw'))
        + _l(g.get('top_signals'))
        + _l(g.get('narratives'))
    )

    signals = []
    seen = set()
    for sig in _signal_sources:
        s = _d(sig)
        ident = signal_identity(s)
        if ident in seen:
            # Already captured. Upgrade the stored record if this copy carries
            # detail the first one lacked -- _all_signals_raw is uncapped but
            # sparse, top_signals is capped but rich.
            for _existing in signals:
                if _existing['id'] == ident:
                    if not _existing.get('label'):
                        _existing['label'] = (_s(s.get('short_text'))
                                              or _s(s.get('headline')))[:160]
                    if not _existing.get('priority'):
                        _existing['priority'] = _i(s.get('priority'))
                    break
            continue
        seen.add(ident)
        signals.append({
            'id':       ident,
            'level':    _i(s.get('level')),
            'category': _s(s.get('category'), 'unknown'),
            'theatre':  _s(s.get('theatre'), 'unknown'),
            'axis':     _s(s.get('pressure_type')),
            'priority': _i(s.get('priority')),
            # one short label so the digest can name the signal without
            # re-fetching; trimmed because the archive stays lean
            # narratives use `headline` where signals use `short_text`
            'label':    (_s(s.get('short_text')) or _s(s.get('headline')))[:160],
        })

    # ── narratives (identity only) ──
    narratives = []
    for n in _l(g.get('narratives')):
        nd = _d(n)
        narratives.append({
            'category': _s(nd.get('category'), 'unknown'),
            'priority': _i(nd.get('priority')),
            'headline': _s(nd.get('headline'))[:160],
        })

    completeness = _d(g.get('data_completeness'))

    return {
        'v':            SNAPSHOT_SCHEMA_VERSION,
        'date':         now.strftime('%Y-%m-%d'),
        'captured_at':  now.isoformat(),
        # Which scoring rules were in force (scoring_rules.py, Dec 24 2026).
        'rules':        _rules_version(now),
        'global': {
            'level': _i(g.get('global_level')),
            'label': _s(g.get('global_label')),
        },
        'headline_axis': _s(_d(g.get('pressure_axes')).get('headline_axis')),
        'axes':          axes,
        'regions':       regions,
        'signals':       signals,
        'narratives':    narratives,
        # Wheel state (Jul 25 2026). Enables trajectory-over-time in gpi_delta.
        'wheels':        _extract_wheels(g),
        'completeness': {
            'regions_live':     _i(completeness.get('regions_live')),
            'regions_expected': _i(completeness.get('regions_expected')),
            'picture_complete': bool(completeness.get('picture_complete', False)),
            'incomplete':       _l(completeness.get('incomplete_regions')),
        },
        'counts': {
            'signals':    len(signals),
            'narratives': len(narratives),
            'wheels':     len(_extract_wheels(g)),
        },
    }


# ============================================================
# READ / WRITE ARCHIVE
# ============================================================
def read_history(limit=HISTORY_CAP):
    """Return snapshots newest-first. Empty list when nothing banked yet."""
    ok, result = _redis_cmd(['LRANGE', HISTORY_KEY, '0', str(max(0, int(limit) - 1))])
    if not ok or not result:
        return []
    out = []
    for item in result:
        try:
            out.append(json.loads(item))
        except Exception:
            continue
    return out


def _fetch_gpi(force=False):
    """
    Get current GPI state. Prefers the in-process function (same backend), so
    the snapshot never depends on an HTTP self-call. Falls back to the cache.
    """
    try:
        from global_pressure_index import build_gpi
        return build_gpi(force=force)
    except ImportError:
        print('[GPI Snapshot] global_pressure_index not importable -- reading cache')
    except Exception as e:
        print('[GPI Snapshot] build_gpi failed (%s) -- reading cache' % str(e)[:120])
    return _redis_get_json(GPI_CACHE_KEY)


def write_snapshot(force_gpi=False):
    """
    Capture today's snapshot.

    One entry per UTC day: a same-day re-run REPLACES the head rather than
    appending, so an hourly scheduler or a manual poke cannot inflate the
    archive with duplicates. Returns a small status dict.
    """
    gpi = _fetch_gpi(force=force_gpi)
    # Absence-honest: never bank an empty or failed GPI read. A missing day in
    # the archive is honest; a fabricated zero-state day would poison every
    # delta computed across it.
    if not gpi:
        return {'success': False, 'error': 'GPI data unavailable', 'written': False}
    if _d(gpi).get('success') is False:
        return {'success': False, 'error': 'GPI reported success=false', 'written': False}
    if not _d(gpi).get('global_level') and not _l(_d(gpi).get('regional_cards')):
        return {'success': False, 'error': 'GPI payload empty', 'written': False}

    snap = build_snapshot(gpi)
    payload = json.dumps(snap, default=str)

    # Is today already banked? A failed read is NOT an empty archive: treating
    # it as one added a second entry for the same day (Dec 24 2026: four days in
    # the archive have two). If the head cannot be read, nothing is written.
    ok, newest = _redis_cmd(['LINDEX', HISTORY_KEY, '0'])
    if not ok:
        return {'success': False, 'error': 'archive unreadable, nothing written', 'written': False}
    try:
        head = _d(json.loads(newest)) if newest else {}
    except Exception:
        head = {}
    replaced = False
    if head.get('date') == snap['date']:
        # A re-run while a region is asleep must not replace a fuller reading.
        had = _i(_d(head.get('completeness')).get('regions_live'))
        if had > snap['completeness']['regions_live']:
            print('[GPI Snapshot] kept the earlier %s snapshot (%d regions read then, %d now)'
                  % (snap['date'], had, snap['completeness']['regions_live']))
            return {'success': True, 'written': False, 'kept_earlier': True, 'date': snap['date'],
                    'global_level': _d(head.get('global')).get('level')}
        ok, _ = _redis_cmd(['LSET', HISTORY_KEY, '0', payload])
        replaced = True
        if not ok:
            return {'success': False, 'error': 'LSET failed', 'written': False}
    else:
        ok, _ = _redis_cmd(['LPUSH', HISTORY_KEY, payload])
        if not ok:
            return {'success': False, 'error': 'LPUSH failed', 'written': False}
        _redis_cmd(['LTRIM', HISTORY_KEY, '0', str(HISTORY_CAP - 1)])

    ok_len, length = _redis_cmd(['LLEN', HISTORY_KEY])
    depth = _i(length) if ok_len else None

    print('[GPI Snapshot] %s snapshot for %s (global L%s, %d signals) -- archive depth %s'
          % ('REPLACED' if replaced else 'WROTE', snap['date'],
             snap['global']['level'], snap['counts']['signals'], depth))

    return {
        'success':       True,
        'written':       True,
        'replaced':      replaced,
        'date':          snap['date'],
        'global_level':  snap['global']['level'],
        'signal_count':  snap['counts']['signals'],
        'archive_depth': depth,
        'archive_cap':   HISTORY_CAP,
    }


# ============================================================
# SCHEDULER
# ============================================================
COUNTRY_RETRY_SECONDS = 3 * 3600


def _country_record(budget_seconds):
    """Save the day's per-country record (gpi_countries.py) after the world one.

    Kept apart on purpose: whatever happens here, the world record above is
    already saved. If some countries had no reading yet (a scan still running,
    a saved read that had just expired), it looks again after 3 and 6 hours and
    fills only those. Returns the seconds left until the next daily run."""
    try:
        import gpi_countries
    except Exception as e:
        print('[GPI Snapshot] gpi_countries not available: %s' % str(e)[:120])
        return budget_seconds
    for attempt in range(3):
        try:
            res = gpi_countries.write_day()
            if attempt == 0:
                gpi_countries.backfill_levels()
        except Exception as e:
            print('[Country Record] failed: %s: %s' % (type(e).__name__, str(e)[:160]))
            res = {'gaps': ['?']}
        if attempt == 2 or not (res.get('gaps') or not res.get('success')):
            break
        time.sleep(COUNTRY_RETRY_SECONDS)
        budget_seconds -= COUNTRY_RETRY_SECONDS
    return max(3600, budget_seconds)


def _snapshot_loop(interval_hours=SNAPSHOT_INTERVAL_HOURS):
    def loop():
        time.sleep(SNAPSHOT_BOOT_DELAY_SEC)
        # Oct 18 2026 -- one instance runs this (instance_lock v1.1.0 leader;
        # the other Render instance serves pages and stands by).
        try:
            from instance_lock import my_turn as _my_turn
        except ImportError:
            _my_turn = lambda job: True   # no lock module: run (fail-open)
        while True:
            global _snapshot_running
            if not _my_turn('gpi_snapshot'):
                continue
            with _snapshot_lock:
                if _snapshot_running:
                    time.sleep(60)
                    continue
                _snapshot_running = True
            try:
                write_snapshot()
            except Exception as e:
                print('[GPI Snapshot] scheduled write failed: %s' % str(e)[:160])
            finally:
                with _snapshot_lock:
                    _snapshot_running = False
            time.sleep(_country_record(interval_hours * 3600))

    t = threading.Thread(target=loop, daemon=True)
    t.start()
    print('[GPI Snapshot] Scheduler started (%ds boot delay -> every %dh)'
          % (SNAPSHOT_BOOT_DELAY_SEC, interval_hours))


# ============================================================
# ROUTES
# ============================================================
def register_gpi_snapshot_routes(app, start_scheduler=True):
    """Register snapshot endpoints on the given Flask app."""
    from flask import jsonify, request as flask_request

    @app.route('/api/gpi/snapshot', methods=['GET', 'POST'])
    def gpi_snapshot_write():
        force = flask_request.args.get('force', 'false').lower() in ('true', '1', 'yes')
        return jsonify(write_snapshot(force_gpi=force))

    @app.route('/api/gpi/history', methods=['GET'])
    def gpi_snapshot_history():
        try:
            days = int(flask_request.args.get('days', HISTORY_CAP))
        except (TypeError, ValueError):
            days = HISTORY_CAP
        days = max(1, min(days, HISTORY_CAP))
        hist = read_history(limit=days)
        if flask_request.args.get('view') == 'map':
            # What the Pressure Map's Change view draws, and no more: the whole
            # record is several times this size and grows with every wheel.
            hist = [{'date': h.get('date'), 'captured_at': h.get('captured_at'),
                     'completeness': {'picture_complete': _d(h.get('completeness')).get('picture_complete')},
                     'signals': [{k: _d(s).get(k) for k in ('theatre', 'axis', 'level', 'label', 'category')}
                                 for s in _l(h.get('signals'))]} for h in hist]
        try:
            import scoring_rules
            rules = scoring_rules.changed_between(hist[-1].get('captured_at'), hist[0].get('captured_at'),
                                                  ('levels', 'world')) if hist else []
        except Exception:
            rules = []
        return jsonify({
            'success':      True,
            # Scoring-rule changes inside these days, so a reader can tell a
            # new rule from news (scoring_rules.py).
            'rules_changed': rules,
            'count':        len(hist),
            'cap':          HISTORY_CAP,
            'oldest':       hist[-1]['date'] if hist else None,
            'newest':       hist[0]['date'] if hist else None,
            'schema':       SNAPSHOT_SCHEMA_VERSION,
            'history':      hist,
            'note':         ('History accumulates in wall-clock time and cannot be '
                             'backfilled. Depth grows one entry per day.'),
        })

    @app.route('/debug/gpi-snapshot', methods=['GET'])
    def gpi_snapshot_debug():
        """Redis round-trip + archive health, in one call."""
        out = {
            'module':     'gpi_snapshot v%s' % __version__,
            'schema':     SNAPSHOT_SCHEMA_VERSION,
            'history_key': HISTORY_KEY,
            'cap':        HISTORY_CAP,
            'url_is_https_rest': bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_URL.startswith('https')),
            'token_set':  bool(UPSTASH_REDIS_TOKEN),
        }
        ok_set, _ = _redis_cmd(['SET', 'gpi:snapshot:debug:ping',
                                json.dumps({'ping': datetime.now(timezone.utc).isoformat()}),
                                'EX', '120'])
        out['redis_write_ok'] = bool(ok_set)
        ok_len, length = _redis_cmd(['LLEN', HISTORY_KEY])
        out['archive_depth'] = _i(length) if ok_len else None
        hist = read_history(limit=3)
        out['newest_dates'] = [h.get('date') for h in hist]
        out['gpi_cache_present'] = _redis_get_json(GPI_CACHE_KEY) is not None
        out['verdict'] = ('Snapshot archive healthy' if ok_set and out['archive_depth']
                          else 'No snapshots banked yet -- hit /api/gpi/snapshot to seed'
                          if ok_set else 'Redis write failing -- see logs')
        return jsonify(out)

    try:
        from gpi_countries import register_gpi_countries_routes
        register_gpi_countries_routes(app)
    except Exception as e:                 # never cost the world record its routes
        print('[GPI Snapshot] country record routes not registered: %s' % str(e)[:120])

    if start_scheduler:
        _snapshot_loop()

    print('[GPI Snapshot] \u2705 Routes registered: /api/gpi/snapshot, /api/gpi/history, /debug/gpi-snapshot')


# ============================================================
# SELF-TEST
# ============================================================
if __name__ == '__main__':
    sample = {
        'success': True, 'global_level': 5, 'global_label': 'ACTIVE CONFLICT',
        'pressure_axes': {'headline_axis': 'kinetic', 'axes': {
            'kinetic': {'level': 6, 'signal_count': 23},
            'economic': {'level': 5, 'signal_count': 24},
        }},
        'regional_cards': [
            {'region': 'africa', 'level': 4, 'posture_label': 'ELEVATED', 'available': True,
             'trackers_live': 1, 'trackers_total': 1, 'avg_score': 35.0},
            {'region': 'me', 'level': 0, 'posture_label': 'Unavailable', 'available': False,
             'trackers_live': 0, 'trackers_total': 0},
        ],
        'top_signals': [
            {'category': 'red_line_breached', 'level': 6, 'region': 'africa',
             'theatre': 'somalia', 'pressure_type': 'kinetic', 'priority': 10,
             'short_text': 'SOMALIA: AUSSOM Collapse'},
            {'category': 'wheat_lebanon', 'level': 5, 'regions': ['me', 'europe'],
             'theatre': 'global', 'pressure_type': 'economic', 'priority': 13,
             'short_text': 'Wheat-Lebanon convergence'},
        ],
        'narratives': [{'category': 'china_taiwan_takeover', 'priority': 14,
                        'headline': 'China at coercion threshold'}],
        'data_completeness': {'regions_live': 4, 'regions_expected': 5,
                              'picture_complete': False, 'incomplete_regions': ['me']},
    }
    snap = build_snapshot(sample)
    print('Snapshot schema v%s for %s' % (snap['v'], snap['date']))
    print('  global:     L%s %s' % (snap['global']['level'], snap['global']['label']))
    print('  axes:       %s' % {k: v['level'] for k, v in snap['axes'].items()})
    print('  regions:    %s' % {k: v['level'] for k, v in snap['regions'].items()})
    print('  signals:    %d' % snap['counts']['signals'])
    for s in snap['signals']:
        print('     %s  L%s' % (s['id'], s['level']))
    print('  narratives: %d' % snap['counts']['narratives'])
    size = len(json.dumps(snap))
    print('  size:       %d bytes (x84 days = %.0f KB archive)' % (size, size * 84 / 1024))
    assert snap['signals'][0]['id'] == 'africa|somalia|red_line_breached'
    assert snap['signals'][1]['id'] == 'global|global|wheat_lebanon', snap['signals'][1]['id']
    print('\nIdentity keys stable \u2705  (region|theatre|category)')
