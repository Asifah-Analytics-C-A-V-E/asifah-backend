"""
me_regional_bluf.py
Asifah Analytics -- ME Backend Module
v2.4.1  (Oct 11 2026; v2.4.0 Oct 5 2026)

VERSION HISTORY AT A GLANCE
  v2.6.6 Dec 24 2026 -- a cross-theater finding with confidence None (Iran's
                       standing coordination line) no longer stops the rebuild.
  v2.6.4 Dec 5 2026  -- Hizballah joins RESIDENT_HUBS as a sub-hub of Iran.
  v2.6.3 Nov 11 2026 -- humanitarian country signals are ME countries only.
                       The global humanitarian cache covers the world, so the
                       ME BLUF was listing Angola, Comoros, Malawi, Madagascar
                       (Africa's). Those belong to the Africa BLUF and reach the
                       GPI through global_humanitarian anyway.
  v2.6.1 Oct 31 2026 -- Iran 'ceasefire_phase' signal mapped to diplomatic +
                       kinetic axes.
  v2.6.2 Nov 1 2026  -- Egypt (rhetoric_tracker_egypt v1.0.0, six fronts) and
                       Libya join the rollup. Libya's tracker has run since Jun
                       2026 but was never in TRACKER_KEYS, so its reads never
                       reached the ME region card or the GPI through this path.
  v2.6.0 Oct 31 2026 -- Lebanon humanitarian signal quotes CURRENT displacement
                       (OCHA ~300K, dated), not the April PEAK (1.0M) as if
                       current; every figure carries its date; a lapsed IPC
                       projection is replaced by its successor outlook.
  v2.4.0 Oct 5 2026 -- country_ids canon applied to humanitarian country ids;
                       _report_convergence_audit() says WHY each registry node
                       is lit or dark; signals carry convergences_active.
  v2.3.0 Jun 2026    -- full signal pool kept separate from capped top_signals.
  v2.2.0 Jul 23 2026 -- serve-fast / refresh-behind.
  v2.1.0 Apr 26 2026 -- baseline.

The docstring said v2.1.0 and the deploy marker said v2.2.0 while v2.4.0 was
running. Both are now derived from ONE constant below -- see BLUF_VERSION.

ME Regional BLUF (Bottom Line Up Front) Engine.

Reads from every ME rhetoric tracker Redis cache in TRACKER_KEYS simultaneously
and synthesizes a single analyst-prose BLUF paragraph + top-5 structured
signals.

v2.0 Architectural Changes:
  - Dual-axis aware (handles Oman threat + influence vectors)
  - Backward compatibility shim — works with v1.x trackers AND
    v2.x trackers that self-emit top_signals[]
  - New signal categories: mediation_active, influence_high, green_line_active
  - Top 5 signals (was top 3) — richer briefing while still scannable
  - Designed to be GPI-compatible: emits regional top_signals[] for
    consumption by global_pressure_index.py at the next altitude

Updated every time any tracker scan completes, or on-demand via
/api/rhetoric/me/bluf endpoint.

No new scanning -- pure synthesis layer over existing cached data.

Author: RCGG / Asifah Analytics
"""

import json
import time
import threading
import requests
import us_iran_state       # Dec 27 2026: does a US-Iran ceasefire hold? One answer for every page
from datetime import datetime, timezone

# ── Shared spoke-and-wheel reader (v1.0.3, Jul 25 2026) ──────────────
# Byte-identical across ALL backends -- gdelt_gateway.py pattern. Reads the
# spoke/wheel keyspace straight from shared Redis; no cross-backend HTTP.
try:
    from spoke_wheel_reader import build_convergence_panel as _build_wheel_panel
    _WHEEL_READER = True
except ImportError:
    _WHEEL_READER = False
    print("[ME BLUF] spoke_wheel_reader not available -- convergence panel disabled")

import os

# ════════════════════════════════════════════════════════════════════
# DEPLOY MARKER — fires ONCE when this module is imported.
# If you see this in Render logs, the new code is loaded into the worker.
# If you DON'T see this, Render is running an older cached version.
#
# v2.4.0 (Oct 5 2026): the marker used to be a HARDCODED 'v2.2.0' string that
# nobody updated, so on Oct 5 it reported v2.2.0 from a worker running v2.4.0
# and we spent a round deducing deployment state from a GPI headline instead.
# It now reads ONE constant and states what actually imported, so the log
# answers "which version, with what" in a single line.
#
# The marker itself fires at the BOTTOM of this file, because _CANON_AVAILABLE
# does not exist yet up here -- printing it at import-time would NameError.
# ════════════════════════════════════════════════════════════════════
BLUF_VERSION = '2.6.7'   # Dec 26 2026: Lebanon humanitarian read on this backend, not over HTTP. 2.6.6 Dec 24 2026: a finding with no confidence number no longer stops the rebuild. 2.6.5 Dec 6 2026: Lebanon's internal front named in the prose (was 'Hezbollah at L4'). 2.6.4 Dec 5 2026: Hizballah sub-hub resident (spoke_wheel_reader v1.7.0)

UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL', '')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN', '')

# ── v2.x (Oct 3 2026) PLAIN-LANGUAGE STATE VOCABULARY ────────────────
# The prose used to say "peak escalation L4". L4 is legible to us and to
# nobody else. theatre_state.py carries the axis-aware vocabulary that
# global_pressure_index.py has had since July and called exactly once.
# Rule: the state phrase LEADS, the level follows in parentheses.
# Fails soft -- if the module is missing the prose keeps its old shape
# rather than the page going blank.
try:
    from theatre_state import named_state as _ts_named, state_with_level as _ts_level
except ImportError:
    def _ts_named(name, level, category=None, pressure_type=None):
        return '%s (L%s)' % (name, level)
    def _ts_level(level, category=None, pressure_type=None, upper=False):
        return 'L%s' % level

BLUF_CACHE_KEY = 'rhetoric:me:regional_bluf'
BLUF_CACHE_TTL = 14 * 3600  # 14h -- outlasts any individual tracker TTL
BLUF_LASTGOOD_TTL   = 7 * 24 * 3600   # 7d ceiling for held last-known-good tracker snapshots (C)
BLUF_INCOMPLETE_TTL = 30 * 60         # 30min cache when the picture is incomplete (A: don't freeze gaps)

# ── v2.2.0 (Jul 23 2026) SERVE-FAST / REFRESH-BEHIND ─────────────────────
# The ME BLUF is unusual: it makes OUTBOUND HTTP calls during its own build
# (the Lebanon humanitarian backend, a separate Render service). A cold or slow
# dependency could therefore block the endpoint for many seconds -- past the
# point where the Global Pressure Index gives up waiting, which made the whole
# Middle East silently vanish from the global picture.
#
# Fix: a consumer NEVER waits on a rebuild. If any cached copy exists we return
# it immediately and refresh in a background thread. Only a genuine cold start
# (no cache at all) blocks, and ?force=true still blocks by design because an
# analyst asking for force wants fresh data.
#
# A durable last-known-good copy (7d) backstops the 14h working cache, so an
# expired cache still has something honest to serve while the rebuild runs.
BLUF_SELF_LASTGOOD_KEY = 'rhetoric:me:regional_bluf:lastgood'

_bluf_rebuild_lock = threading.Lock()
_bluf_rebuilding   = False


def _rebuild_bluf_background():
    """Run a full BLUF rebuild off the request path."""
    global _bluf_rebuilding
    try:
        print('[ME BLUF] Background rebuild starting (consumer served from cache)')
        build_regional_bluf(force=True)
        print('[ME BLUF] Background rebuild complete')
    except Exception as e:
        print(f'[ME BLUF] Background rebuild FAILED: {str(e)[:180]}')
    finally:
        with _bluf_rebuild_lock:
            _bluf_rebuilding = False


def _kick_background_rebuild():
    """Start a background rebuild unless one is already running.

    Single-flight: many consumers (GPI, the hub page, a browser refresh) can
    arrive at once on an expired cache. Without the guard each would spawn its
    own rebuild and they would stampede the Lebanon backend together.
    """
    global _bluf_rebuilding
    with _bluf_rebuild_lock:
        if _bluf_rebuilding:
            return False
        _bluf_rebuilding = True
    threading.Thread(target=_rebuild_bluf_background, daemon=True).start()
    return True

def _lastgood_key(theatre):
    """Durable last-known-good snapshot key for a tracker (C)."""
    return 'rhetoric:' + str(theatre) + ':lastgood'
TOP_SIGNALS_COUNT = 12  # v2.4.0 May 21 2026: was 5 (was 3 in v2.0); supports per-theatre quota
MAX_PER_THEATRE   = 3   # v2.4.0 May 21 2026 — per-tracker quota during selection


# ============================================================
# REDIS HELPERS
# ============================================================

def _redis_get(key):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        resp = requests.get(
            f'{UPSTASH_REDIS_URL}/get/{key}',
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            timeout=5
        )
        result = resp.json().get('result')
        return json.loads(result) if result else None
    except Exception as e:
        print(f'[ME BLUF] Redis GET error ({key}): {e}')
        return None


def _redis_set(key, value, ttl=BLUF_CACHE_TTL):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return False
    try:
        payload = json.dumps(value, default=str)
        params = {'EX': ttl} if ttl else {}
        resp = requests.post(
            f'{UPSTASH_REDIS_URL}/set/{key}',
            headers={
                'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}',
                'Content-Type': 'application/json'
            },
            data=payload,
            params=params,
            timeout=5
        )
        return resp.json().get('result') == 'OK'
    except Exception as e:
        print(f'[ME BLUF] Redis SET error ({key}): {e}')
        return False


# ============================================================
# CACHE KEY MAP -- every ME tracker (12 as of v2.6.2)
# ============================================================
TRACKER_KEYS = {
    'israel':  ('rhetoric:israel:latest',   'israel_rhetoric_cache'),
    'iran':    ('rhetoric:iran:latest',      'iran_rhetoric_cache'),
    'lebanon': ('rhetoric:lebanon:latest',   'lebanon_rhetoric_cache'),
    'yemen':   ('yemen_rhetoric_cache',      None),
    'syria':   ('rhetoric:syria:latest',     'syria_rhetoric_cache'),
    'iraq':    ('rhetoric:iraq:latest',      'iraq_rhetoric_cache'),
    'oman':    ('rhetoric:oman:latest',      None),  # v2.0: dual-axis stability anchor
    'qatar':        ('rhetoric:qatar:latest',        None),  # v1.0 Jul 2026: mediation class
    'saudi_arabia': ('rhetoric:saudi_arabia:latest', None),  # v1.0 Jul 2026: friction + detente shim
    'uae':          ('rhetoric:uae:latest',          None),  # v1.0 Jul 2026: aligned hub
    'kuwait':       ('rhetoric:kuwait:latest',       None),  # Dec 27 2026: host of US bases, under attack
    'egypt':        ('rhetoric:egypt:latest',        None),  # v2.6.2 Nov 2026: six-front crossroads tracker
    # v2.6.2: Libya's cache key is not confirmed from its source file yet. The
    # primary/fallback pair covers both platform conventions; if neither is
    # right the boot log says "libya: no cache available" -- absent, not calm.
    'libya':        ('rhetoric:libya:latest',        'libya_rhetoric_cache'),
}

THEATRE_FLAGS = {
    'israel':  '\U0001f1ee\U0001f1f1',
    'iran':    '\U0001f1ee\U0001f1f7',
    'lebanon': '\U0001f1f1\U0001f1e7',
    'yemen':   '\U0001f1fe\U0001f1ea',
    'syria':   '\U0001f1f8\U0001f1fe',
    'iraq':    '\U0001f1ee\U0001f1f6',
    'oman':    '\U0001f1f4\U0001f1f2',  # v2.0: Oman flag 🇴🇲
    'qatar':        '\U0001f1f6\U0001f1e6',
    'saudi_arabia': '\U0001f1f8\U0001f1e6',
    'uae':          '\U0001f1e6\U0001f1ea',
    'kuwait':       '\U0001f1f0\U0001f1fc',
    'egypt':        '\U0001f1ea\U0001f1ec',
    'libya':        '\U0001f1f1\U0001f1fe',
}

# ── CANONICAL LADDER (Oct 3 2026) ────────────────────────────────────
# One vocabulary across all five regional BLUFs, the GPI and every page.
# Before this, L3 was "Direct Threat" here, "Confrontation" on Africa and
# the Asia/WHA pages, and "ELEVATED" on the GPI -- same scan, three words,
# depending which element you looked at.
#
# Every rung describes what the ACTOR is doing, except L0, which honestly
# describes what WE are doing: watching, with nothing above normal.
# "Baseline" would imply we assessed it as normal; "Monitoring" says the
# scan is running and found nothing -- which on a page that sits at L0 for
# months is the difference between reading dead and reading alive.
#
# This dict is CHIP language: it labels a pill sitting next to a legend.
# For PROSE use theatre_state.py, which is axis-aware -- a magnitude-9
# earthquake is a legitimate L5, and calling it "active conflict" is not
# imprecise, it is false.
#
# Mirrored in asifah-standard-shell.js (window.AsifahLadder), which the
# pages read. If you change a word here, change it there.
ESCALATION_LABELS = {
    0: 'Monitoring',
    1: 'Rhetoric',
    2: 'Warning',
    3: 'Confrontation',
    4: 'Coercion',
    5: 'Active Conflict',
}

ESCALATION_COLORS = {
    0: '#6b7280',
    1: '#3b82f6',
    2: '#f59e0b',
    3: '#f97316',
    4: '#ef4444',
    5: '#991b1b',   # Nov 6 2026: site ladder palette (crimson; L4/L5 no longer blur)
    6: '#3b0764',   # red-line breached
}

# v2.0: Per-region influence-side coloring (for stability anchors like Oman)
INFLUENCE_LABELS = {
    0: 'Standby',
    1: 'Engaged',
    2: 'Active',
    3: 'Mediation Engaged',
    4: 'High-Stakes Mediation',
    5: 'Crisis Mediation',
}

INFLUENCE_COLORS = {
    0: '#6b7280',
    1: '#a78bfa',
    2: '#8b5cf6',
    3: '#7c3aed',
    4: '#6d28d9',
    5: '#5b21b6',
}


# ============================================================
# COMPATIBILITY SHIM -- v2.0
# ============================================================
# Trackers will gradually be upgraded to emit a canonical shape.
# Until then, this shim normalizes ALL trackers (old and new) into
# the same internal representation that the BLUF engine consumes.
#
# Canonical internal shape:
# {
#     'theatre':           str,
#     'flag':              str,
#     'levels': {
#         'threat':         0-5,
#         'influence':      0-5 or None,   # only for stability anchors
#         'green':          0-5 or None,   # only for trackers w/ green lines
#         'dominant_axis':  'threat' | 'influence' | 'green',
#         'dominant_level': 0-5,
#     },
#     'score':             0-100,
#     'so_what':           {...},          # interpreter output
#     'red_lines':         {...},
#     'green_lines':       {...} or None,  # OPTIONAL
#     'diplomatic_track':  {...} or None,  # OPTIONAL
#     'historical_matches':[...] or None,  # OPTIONAL
#     'top_signals':       [...],          # NEW v2.0 — pre-prioritized
#     'silence_anomalies': [...],          # legacy
#     'crosstheater_coordination': [...],  # legacy
#     'raw':               <untouched original>,  # for legacy access
# }
# ============================================================

def _normalize_tracker_data(theatre, raw_data):
    """
    v2.0 compatibility shim.
    Takes raw cached tracker data (any version) and returns canonical shape.
    Trackers that have been upgraded to v2.0 self-emit 'top_signals' — we use it.
    Trackers that haven't been upgraded yet — we synthesize 'top_signals' here.
    """
    if not raw_data:
        return None

    flag = THEATRE_FLAGS.get(theatre, '')

    # ---- THREAT LEVEL ----
    threat = _legacy_get_theatre_level(raw_data, theatre)

    # ---- INFLUENCE LEVEL (Oman & future stability anchors) ----
    influence = raw_data.get('influence_level')
    if influence is None and theatre == 'oman':
        # Fallback: compute from interpreter output if present
        interp = raw_data.get('interpretation', {}) or {}
        so_what = interp.get('so_what', {}) if interp else {}
        influence = so_what.get('influence_level', 0)

    # ---- GREEN LEVEL (Russia & future de-escalation trackers) ----
    green = None
    interp = raw_data.get('interpretation', {}) or {}
    green_lines = interp.get('green_lines') if interp else None
    if green_lines and isinstance(green_lines, dict):
        green = green_lines.get('count', 0)
        if green > 5:
            green = 5  # cap

    # ---- DOMINANT AXIS ----
    threat_int    = int(threat or 0)
    influence_int = int(influence or 0)
    green_int     = int(green or 0)
    dominant_level = max(threat_int, influence_int)
    if influence_int > threat_int:
        dominant_axis = 'influence'
    elif green_int >= 3 and threat_int <= 2:
        dominant_axis = 'green'
        dominant_level = max(dominant_level, green_int)
    else:
        dominant_axis = 'threat'

    # ---- SCORE ----
    score = _legacy_get_theatre_score(raw_data, theatre)

    # ---- TOP SIGNALS (v2.0 native if present, else synthesize) ----
    if 'top_signals' in raw_data and isinstance(raw_data['top_signals'], list):
        # v2.0 tracker — already self-emits kinetic/threat/anomaly signals
        top_signals = list(raw_data['top_signals'])
    else:
        # Legacy tracker — synthesize from raw fields
        top_signals = _synthesize_top_signals_legacy(theatre, raw_data, threat_int, influence_int, score)

    # ALWAYS augment with BLUF-level diplomatic signals (v3.2.0).
    # Diplomatic propagation is a BLUF-level concern, not per-tracker. v2.0 trackers
    # don't self-emit diplomatic signals (they emit kinetic/threat/anomaly), so without
    # this we'd lose them entirely. We deduplicate by category to avoid double-add for
    # the legacy path (where _synthesize_top_signals_legacy ALSO calls the helper).
    diplomatic_sigs = _extract_diplomatic_signals(theatre, raw_data, threat_int)
    existing_categories = {s.get('category') for s in top_signals}
    for ds in diplomatic_sigs:
        if ds.get('category') not in existing_categories:
            top_signals.append(ds)

    return {
        'theatre':       theatre,
        'flag':          flag,
        'levels': {
            'threat':         threat_int,
            'influence':      influence_int if influence is not None else None,
            'green':          green_int     if green     is not None else None,
            'dominant_axis':  dominant_axis,
            'dominant_level': dominant_level,
        },
        'score':         score,
        'so_what':       (interp.get('so_what', {}) if interp else {}) or raw_data.get('so_what', {}),
        'red_lines':     (interp.get('red_lines', {}) if interp else {}) or raw_data.get('red_lines', {}),
        'green_lines':   green_lines,
        'diplomatic_track':   (interp.get('diplomatic_track') if interp else None) or raw_data.get('diplomatic_track'),
        'historical_matches': (interp.get('historical_matches') if interp else None) or raw_data.get('historical_matches'),
        'top_signals':   top_signals,
        'silence_anomalies':         raw_data.get('silence_anomalies', []),
        'crosstheater_coordination': raw_data.get('crosstheater_coordination', []),
        'scanned_at':    raw_data.get('scanned_at') or raw_data.get('timestamp', ''),
        'raw':           raw_data,
    }


def _extract_diplomatic_signals(theatre, raw_data, threat_int):
    """
    BLUF-level diplomatic signal extractor (v3.2.0 — extracted for cross-path reuse).

    Reads diplomatic_track + green_lines from a tracker's interpretation block and
    emits diplomatic-axis signals. Runs for EVERY tracker regardless of whether the
    tracker is v2.0-self-emit or legacy-synthesized — diplomatic propagation is a
    BLUF-level architectural responsibility, not a per-tracker concern.

    Why this matters: v2.0 trackers like Lebanon emit their own top_signals[] but
    don't include diplomatic signals (they emit kinetic/threat/anomaly). Without
    this helper, diplomatic data exists in interpretation.diplomatic_track but never
    surfaces to BLUF top_signals → GPI diplomatic axis stays at L0.

    Returns list of signal dicts (possibly empty).
    """
    flag    = THEATRE_FLAGS.get(theatre, '')
    interp  = raw_data.get('interpretation', {}) or {}
    signals = []

    # Green lines / diplomatic de-escalation (UNGATED + dual-schema).
    # Previously gated on threat_int <= 2, which meant diplomatic signals were
    # SUPPRESSED during exactly the periods (high-threat) when off-ramps matter
    # most analytically. Now fires whenever ≥1 green-line trigger is active.
    # Schema compat: handles both legacy {'count': N} (Russia, etc.) AND newer
    # {'active_count': N, 'signaled_count': M, 'triggered': [...]} (Lebanon Apr 2026+).
    green_lines = interp.get('green_lines') if interp else None
    if green_lines and isinstance(green_lines, dict):
        # Read count from whichever schema is present
        if 'count' in green_lines:
            gl_count = green_lines.get('count', 0)
        else:
            gl_count = green_lines.get('active_count', 0) + green_lines.get('signaled_count', 0)
        if gl_count >= 1:
            # Priority scales with threat — high threat + diplomatic signal is more
            # analytically valuable than low-threat + diplomatic
            gl_priority = 6 + min(threat_int, 4)   # 6→10 sliding scale
            signals.append({
                'priority':       gl_priority,
                'category':       'green_line_active',
                'theatre':        theatre,
                'level':          min(threat_int, 4),  # cap at 4 — green lines never "active conflict"
                'icon':           '✅',
                'color':          '#10b981',
                'pressure_type':  'diplomatic',
                'short_text':     f'{flag} {theatre.upper()}: De-escalation signals ({gl_count})',
                'long_text':      f'{flag} {theatre.upper()}: {gl_count} green-line de-escalation '
                                  f'trigger{"s" if gl_count != 1 else ""} active.',
            })

    # Diplomatic track — Witkoff mediation, Salalah talks, LAF enforcement, etc.
    # Tracker layer emits the rich data; BLUF surfaces it to top_signals → GPI.
    diplomatic_track = interp.get('diplomatic_track') if interp else None
    if diplomatic_track and isinstance(diplomatic_track, dict):
        active_count   = diplomatic_track.get('active_count', 0)
        signaled_count = diplomatic_track.get('signaled_count', 0)
        scenario       = diplomatic_track.get('scenario', '')
        score          = diplomatic_track.get('score', 0)
        # Fire when there's any diplomatic activity (active OR signaled)
        if active_count + signaled_count > 0:
            # Priority scales with threat — diplomatic signals during high threat
            # carry more analytical weight (off-ramp during crisis > off-ramp during calm)
            dt_priority = 7 + min(threat_int, 4)   # 7→11 sliding scale
            short_status = 'ACTIVE' if active_count > 0 else 'SIGNALED'
            signals.append({
                'priority':       dt_priority,
                'category':       'diplomatic_track_active',
                'theatre':        theatre,
                'level':          min(threat_int, 4),
                'icon':           '🕊️',
                'color':          '#0ea5e9',          # sky blue — matches GPI diplomatic axis
                'pressure_type':  'diplomatic',
                'short_text':     f'{flag} {theatre.upper()}: Diplomatic track {short_status} ({scenario[:40]})',
                'long_text':      f'{flag} {theatre.upper()} diplomatic track: {active_count} active + '
                                  f'{signaled_count} signaled off-ramp triggers. '
                                  f'Scenario: {scenario}.',
                # Pass through structured data for GPI / frontend rendering
                'diplomatic_active_count':   active_count,
                'diplomatic_signaled_count': signaled_count,
                'diplomatic_score':          score,
                'diplomatic_scenario':       scenario,
            })

    return signals


def _synthesize_top_signals_legacy(theatre, raw_data, threat_int, influence_int, score):
    """
    For trackers not yet upgraded to v2.0 self-emit pattern.
    Synthesize top_signals[] from raw fields using the same logic as
    the original _extract_key_signals() — but per-tracker, ranked by priority.
    Returns list of signal dicts; BLUF will consume them globally.
    """
    flag    = THEATRE_FLAGS.get(theatre, '')
    interp  = raw_data.get('interpretation', {}) or {}
    so_what = interp.get('so_what', {}) if interp else {}
    rl_obj  = interp.get('red_lines', {}) if interp else {}
    signals = []

    # Red lines breached (highest priority)
    for rl in rl_obj.get('triggered', []):
        if rl.get('status') == 'BREACHED':
            signals.append({
                'priority':  10 + threat_int,
                'category':  'red_line_breached',
                'theatre':   theatre,
                'level':     threat_int,
                'icon':      rl.get('icon', '🚨'),
                'color':     '#dc2626',
                'short_text': f'{flag} {theatre.upper()}: {rl.get("label", "Red line breached")[:60]}',
                'long_text':  f'{flag} {theatre.upper()} L{threat_int}: {rl.get("label", "")} — {rl.get("trigger", "")[:120]}',
            })

    # Theatre at high level
    # L5 GATE (v1.1.0 — May 21 2026): Per platform L5 Reservation Contract,
    # L5 "Active Conflict" requires an explicit kinetic/humanitarian/economic/
    # diplomatic trigger. If tracker emits l5_gate dict, we honor its decision.
    # If tracker doesn't emit l5_gate (legacy trackers), we trust their level
    # as-is until they're upgraded per the weekend audit.
    # NOTE: v2.0+ self-emit trackers (Lebanon, Israel) bypass this synth
    # entirely via the shortcut earlier in this file. Their L5 signals are
    # not affected by this gate.
    # LABEL PRESERVATION: prefer tracker's own theatre_label + signal_text_short
    # if emitted. Falls back to ESCALATION_LABELS dict for legacy trackers.
    effective_level = threat_int
    l5_gate = raw_data.get('l5_gate')
    if threat_int >= 5 and isinstance(l5_gate, dict):
        # If tracker emits l5_gate, cap at L4 unless at least one axis gate is True
        if not any(l5_gate.get(axis) for axis in ('kinetic', 'humanitarian', 'economic', 'diplomatic')):
            effective_level = 4
            print(f"[ME BLUF] L5 gate enforced: {theatre} capped at L4 "
                  f"(no l5_gate axes fired; tracker score {score})")

    if effective_level >= 4:
        # Prefer tracker's own label; fall back to canonical dict
        tracker_label = raw_data.get('theatre_label') or ESCALATION_LABELS.get(effective_level, '')
        signals.append({
            'priority':  9 + effective_level,
            'category':  'theatre_high',
            'theatre':   theatre,
            'level':     effective_level,
            'icon':      '🔴',
            'color':     ESCALATION_COLORS.get(effective_level, '#6b7280'),
            'short_text': raw_data.get('signal_text_short') or
                          f'{flag} {theatre.upper()} — {_ts_level(effective_level)}',
            'long_text':  raw_data.get('signal_text_long') or
                          f'{flag} {theatre.upper()} at {_ts_level(effective_level)} — {tracker_label}',
        })

    # Influence-side high (Oman pattern)
    if influence_int >= 3:
        signals.append({
            'priority':  7 + influence_int,
            'category':  'mediation_active' if theatre == 'oman' else 'influence_high',
            'theatre':   theatre,
            'level':     influence_int,
            'icon':      '🕊️',
            'color':     INFLUENCE_COLORS.get(influence_int, '#7c3aed'),
            'short_text': f'{flag} {theatre.upper()}: {INFLUENCE_LABELS.get(influence_int, "Active influence")}',
            'long_text':  f'{flag} {theatre.upper()} influence L{influence_int} — {INFLUENCE_LABELS.get(influence_int, "Active")}; mediation channel engaged.',
        })

    # Silence anomalies
    for anom in raw_data.get('silence_anomalies', []):
        if anom.get('deviation') and '100%' in str(anom.get('deviation', '')):
            actor_name = anom.get('actor_name', anom.get('actor_id', 'Unknown'))
            signals.append({
                'priority':  6 + threat_int,
                'category':  'silence_anomaly',
                'theatre':   theatre,
                'level':     threat_int,
                'icon':      '🔇',
                'color':     '#f59e0b',
                'short_text': f'{flag} {theatre.upper()}: {actor_name} silent',
                'long_text':  f'{flag} {theatre.upper()}: {actor_name} SILENT — {anom.get("signal", "Unusual quiet pattern")}',
            })

    # Cross-theater coordination
    for ct in raw_data.get('crosstheater_coordination', []):
        if (ct.get('confidence') or 0) >= 60 and ct.get('type') == 'simultaneous_elevation':
            theaters_in = ct.get('theaters', [])
            signals.append({
                'priority':  8,
                'category':  'crosstheater',
                'theatre':   'regional',
                'level':     threat_int,
                'icon':      '🔗',
                'color':     '#7c3aed',
                'short_text': f'CROSS-THEATER: {", ".join(t.upper() for t in theaters_in[:3])}',
                'long_text':  f'CROSS-THEATER: Simultaneous elevation across {", ".join(t.upper() for t in theaters_in)} ({ct.get("confidence", 0)}% confidence) — {ct.get("signal", "")}',
            })

    # Diplomatic signals (green_lines + diplomatic_track) extracted via shared helper.
    # The helper runs at the _normalize_tracker level too (for v2.0 trackers), but
    # legacy synthesis also needs them — they're part of the canonical signal set.
    signals.extend(_extract_diplomatic_signals(theatre, raw_data, threat_int))

    # Interpreter-specific flags (legacy support)
    if so_what.get('sadr_silent') and theatre == 'iraq':
        signals.append({
            'priority': 7, 'category': 'sadr_silent', 'theatre': 'iraq',
            'level': threat_int, 'icon': '👁️', 'color': '#7c3aed',
            'short_text': '🇮🇶 IRAQ: Al-Sadr silent',
            'long_text':  'IRAQ: Al-Sadr SILENT — historical pattern precedes mobilization (2020, 2022)',
        })
    if so_what.get('dual_chokepoint') and theatre == 'yemen':
        signals.append({
            'priority': 10, 'category': 'dual_chokepoint', 'theatre': 'yemen',
            'level': threat_int, 'icon': '🔱', 'color': '#7c3aed',
            'short_text': '🔱 DUAL CHOKEPOINT: Hormuz + Bab el-Mandeb',
            'long_text':  'DUAL CHOKEPOINT: Hormuz + Bab el-Mandeb simultaneous signals — coordinated blockade risk',
        })
    if so_what.get('laf_enforcement_gap') and theatre == 'lebanon':
        signals.append({
            'priority': 6, 'category': 'laf_gap', 'theatre': 'lebanon',
            'level': threat_int, 'icon': '🏳️', 'color': '#f97316',
            'short_text': '🇱🇧 LEBANON: LAF enforcement gap',
            'long_text':  'LEBANON: LAF enforcement gap persists — Israeli withdrawal conditions not met',
        })
    if so_what.get('iran_expelled') and theatre == 'syria':
        signals.append({
            'priority': 5, 'category': 'iran_expelled', 'theatre': 'syria',
            'level': threat_int, 'icon': '✅', 'color': '#10b981',
            'short_text': "🇸🇾 SYRIA: Iran's forces are out, smuggling goes on",
            'long_text':  "SYRIA: Iran's forces left when Assad fell. Smaller weapons shipments still move toward Lebanon.",
        })

    return signals


# ============================================================
# DATA INGESTION -- read every tracker cache
# ============================================================

def _no_reading(raw):
    """True when a country has had no healthy scan for 48 hours (scan_health.py,
    Dec 24 2026). It has no reading then. It is not calm, and it is not L0."""
    try:
        import scan_health
        return scan_health.no_reading(raw)
    except Exception:
        return False


def _read_all_trackers():
    """Read every ME tracker cache. Returns (results, missing, stale).

    Cold-start resilience (Jun 13 2026 -- A/B/C):
      C: primary -> fallback -> durable last-known-good (rhetoric:<x>:lastgood,
         7d ceiling) so a cold tracker is HELD in the rollup, not dropped.
      B: report which trackers are live / stale-fallback / fully absent.
    """
    results = {}
    missing = []   # no live AND no last-known-good -> truly absent (honest)
    stale   = []   # served from last-known-good fallback
    for theatre, (primary_key, fallback_key) in TRACKER_KEYS.items():
        raw = _redis_get(primary_key)
        if not raw and fallback_key:
            raw = _redis_get(fallback_key)
        if _no_reading(raw):
            missing.append(theatre)
            print('[ME BLUF] %s: no healthy scan for 48 hours, so no reading' % theatre)
            continue
        if raw:
            normalized = _normalize_tracker_data(theatre, raw)
            if normalized:
                normalized['freshness'] = 'live'
                results[theatre] = normalized
                _redis_set(_lastgood_key(theatre), raw, ttl=BLUF_LASTGOOD_TTL)
                lvls = normalized['levels']
                axis_str = (f"T{lvls['threat']}" +
                            (f"/I{lvls['influence']}" if lvls['influence'] is not None else ''))
                print(f'[ME BLUF] {theatre}: loaded ({axis_str}, score={normalized["score"]})')
                continue
        # primary+fallback missing/unparseable -> last-known-good (C)
        lg = _redis_get(_lastgood_key(theatre))
        if lg:
            normalized = _normalize_tracker_data(theatre, lg)
            if normalized:
                normalized['freshness'] = 'stale'
                results[theatre] = normalized
                stale.append(theatre)
                print(f'[ME BLUF] {theatre}: STALE fallback (last-known-good held)')
                continue
        missing.append(theatre)
        print(f'[ME BLUF] {theatre}: no cache available (absent from rollup)')
    return results, missing, stale


def _legacy_get_theatre_level(data, theatre):
    """Normalize theatre level across different tracker field names."""
    if theatre == 'israel':
        # Dec 24 2026 (the user's rule, SCORING_NOTES.md): Israel's GATED level,
        # its own news inbound and outbound. This read inbound_max_level, which
        # took Yemen's, Iran's and Lebanon's levels: a Houthi war on Saudi
        # Arabia showed Israel at L4 with no fire at Israel that week.
        lg = data.get('level_gate')
        if isinstance(lg, dict) and isinstance(lg.get('level'), int) and not isinstance(lg.get('level'), bool):
            return lg['level']
        for k in ('theatre_escalation_level', 'theatre_level', 'inbound_max_level'):
            lvl = data.get(k)
            if isinstance(lvl, (int, float)) and not isinstance(lvl, bool):
                return int(lvl)
        return 0
    elif theatre == 'iran':
        return data.get('theatre_escalation_level', 0)
    elif theatre == 'yemen':
        # Dec 23 2026: prefer the gated level (level_gate.py), then Yemen's own
        # integer theatre level; the score bands are only a last resort.
        lg = data.get('level_gate')
        if isinstance(lg, dict) and isinstance(lg.get('level'), int):
            return lg['level']
        lvl = data.get('theatre_escalation_level')
        if isinstance(lvl, (int, float)) and not isinstance(lvl, bool):
            return int(lvl)
        # Yemen uses string level
        score = data.get('theatre_score', 0)
        if score >= 80: return 5
        if score >= 60: return 4
        if score >= 40: return 3
        if score >= 25: return 2
        if score >= 10: return 1
        return 0
    else:
        # ── v2.4.1 Oct 11 2026: THE L5 GATE WAS BEING OVERRIDDEN HERE ──────
        # The Gulf-trio branch below re-derived a level from `composite_level`
        # whenever `theatre_escalation_level` was absent -- and it checked
        # that field ONLY, never `theatre_level`. But theatre_level is the
        # field the L5 Reservation Contract writes: it is composite_level
        # AFTER the gate has capped or promoted it.
        #
        # So a tracker that did the work was ignored:
        #   Saudi   composite 'high'  + theatre_level 4  -> BLUF read 3
        #   UAE     composite 'surge' + theatre_level 5  -> BLUF read 4
        # The second is the serious one. The UAE gate promotes surge -> L5
        # only when a real L5 axis trigger fired; that verdict was then
        # thrown away one layer up and the region read L4. A gate that is
        # overridden by its own consumer is not a gate.
        #
        # Order now: explicit escalation level, then the GATED theatre_level,
        # then the composite word as a last resort for trackers that emit
        # nothing else.
        lvl = data.get('theatre_escalation_level')
        if isinstance(lvl, (int, float)) and not isinstance(lvl, bool):
            return int(lvl)
        lvl = data.get('theatre_level')
        if isinstance(lvl, (int, float)) and not isinstance(lvl, bool):
            return int(lvl)
        if 'composite_level' in data:
            _comp_map = {'low': 0, 'normal': 1, 'elevated': 2, 'high': 3,
                         'surge': 4, 'rupture': 5}
            return _comp_map.get(str(data.get('composite_level', 'low')).lower(), 0)
        return 0


# ══════════════════════════════════════════════════════════════════════
# SHAPE-DERIVED FIELD READERS  (ported from europe_regional_bluf v3.5.x)
# ══════════════════════════════════════════════════════════════════════
# Trackers disagree on field names for the same concepts. Reading one name
# renders a blank banner for every tracker that chose differently -- which
# looks like a Redis failure and is really a vocabulary mismatch. Oman is the
# ME case: a dual-axis stability anchor with NO theatre_score, NO alert_level,
# NO theatre_label, and articles under `articles_scanned`.
def _extract_article_count(raw):
    """Article count across every field name in the wild."""
    if not isinstance(raw, dict):
        return 0
    for field in ('article_count', 'total_articles', 'articles_scanned',
                  'articles_analyzed', 'articles_count', 'total_signals'):
        v = raw.get(field)
        if isinstance(v, int) and v > 0:
            return v
    for holder in ('articles_by_source', 'source_counts'):
        d = raw.get(holder)
        if isinstance(d, dict):
            tot = sum(v for v in d.values() if isinstance(v, int))
            if tot:
                return tot
    arts = raw.get('articles')
    if isinstance(arts, list):
        return len(arts)
    return 0


_BAND_TO_LEVEL = {
    'quiet': 0, 'off': 0, 'none': 0, 'dormant': 0, 'baseline': 0, 'normal': 0,
    'low': 0, 'stable': 0, 'holding': 0, 'alignment': 0, 'unknown': 0,
    'inactive': 0,
    'watch': 1, 'rhetorical': 1, 'tilting': 1, 'drifting': 1, 'friction': 1,
    'approaching': 1,
    'contested': 2, 'simmering': 2, 'elevated': 2, 'warning': 2, 'strained': 2,
    'high': 3, 'active': 3, 'fracturing': 3, 'eroding': 3,
    'acute': 4, 'severe': 4, 'critical': 4, 'breached': 4, 'rupture': 4,
    'surge': 5, 'conflict': 5, 'war': 5,
}

def _canon_knows_band(word):
    """True when severity_canon has an opinion about this word -- INCLUDING the
    opinion that it is an absence.

    Without this, the fallback to _BAND_TO_LEVEL would quietly undo the fix: the
    canon would correctly return None for 'unknown', and the old table would
    immediately refill it with 0. An absence the canon declares must stay an
    absence."""
    try:
        import severity_canon as _canon
        return (_canon.to_platform('rhetoric_band', word) is not None
                or _canon.is_absence('rhetoric_band', word))
    except Exception:
        return False


_LEVEL_FIELDS_INT   = ('level', 'escalation_level', 'rung', 'threat_level')
_LEVEL_FIELDS_BAND  = ('band', 'threat_band', 'posture', 'state',
                       'relationship', 'class', 'tier', 'mode')
_LEVEL_FIELDS_STAGE = ('stage', 'chain_stage')

_NON_VECTOR_KEYS = {
    'so_what', 'red_lines', 'green_lines', 'diplomatic_track', 'delta',
    'interpretation', 'articles_by_source', 'source_counts', 'actor_summaries',
    'actors', 'rumint', 'dyad_read', 'cross_theater_fingerprints',
    'cross_theater_signals', 'cross_theater_boosts', 'contradiction_flags',
    'corpus_health', 'compound_layers', 'compound_convergence', 'levels',
    'spoke_reads', 'wheel_convergence', 'patron_subtags', 'raw',
    # Dec 23 2026: added by the shared level_gate.py / cadence block to every
    # tracker -- they carry a 'level' but are not vectors.
    'level_gate', 'level_explainer', 'scan_cadence', 'level_hold',
}

# Calendar / clock / window vectors are MULTIPLIERS, never standalone signals
# (Black Swan master plan, canonical). They may render as pills but must not
# lift a theatre's level on their own.
_MULTIPLIER_SUFFIXES = ('_clock', '_calendar', '_window', '_season')
_MULTIPLIER_NAMES = {'election_clock', 'referendum_clock', 'winter_calendar',
                     'ramadan_calendar', 'anniversary_window'}


def _is_multiplier_vector(name):
    n = str(name).lower()
    return n in _MULTIPLIER_NAMES or n.endswith(_MULTIPLIER_SUFFIXES)


def _level_from_vector_obj(v):
    """Read a vector object's level across every dialect. None if it has none."""
    if not isinstance(v, dict):
        return None
    for f in _LEVEL_FIELDS_INT:
        x = v.get(f)
        if isinstance(x, bool):
            continue
        if isinstance(x, (int, float)):
            return max(0, min(5, int(x)))
    candidates = []
    for f in _LEVEL_FIELDS_BAND:
        x = v.get(f)
        if isinstance(x, str) and x.strip():
            # v3.x (Oct 6 2026) -- severity_canon owns this translation.
            # This call site KNOWS its instrument: these are _LEVEL_FIELDS_BAND,
            # so the ladder is passed explicitly rather than guessed by
            # preference order. Parity-checked: 31 of 31 rungs agree, zero
            # behaviour change.
            #
            # The ONE deliberate difference: _BAND_TO_LEVEL mapped
            # 'unknown' -> 0, a vector nobody could read rendering as a vector
            # that is quiet. The canon treats it as an absence and returns None,
            # which this loop already handles correctly by skipping -- so an
            # unread band stops voting as a zero.
            _band = x.strip().lower()
            mapped = None
            try:
                import severity_canon as _canon
                mapped = _canon.to_platform('rhetoric_band', _band)
            except Exception:
                mapped = None
            if mapped is None and not _canon_knows_band(_band):
                mapped = _BAND_TO_LEVEL.get(_band)
            if mapped is not None:
                candidates.append(mapped)
    for f in _LEVEL_FIELDS_STAGE:
        x = v.get(f)
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            candidates.append(max(0, min(5, int(x))))
        elif isinstance(x, str):
            digits = ''.join(c for c in x if c.isdigit())
            if digits:
                candidates.append(max(0, min(5, int(digits[0]))))
    act = v.get('active')
    if isinstance(act, bool):
        candidates.append(2 if act else 0)
    return max(candidates) if candidates else None


def _extract_vector_levels(raw):
    """Vector levels from a tidy dict, else derived from payload shape."""
    if not isinstance(raw, dict):
        return {}
    vl = raw.get('vector_levels')
    if isinstance(vl, dict) and vl:
        return vl
    derived = {}
    for k, v in raw.items():
        if k in _NON_VECTOR_KEYS or not isinstance(v, dict):
            continue
        lvl = _level_from_vector_obj(v)
        if lvl is not None:
            derived[k] = lvl
    if derived:
        return derived

    # LAST RESORT -- actor-model trackers. Oman, Yemen and the Gulf trio carry
    # no top-level vector objects at all; their reads live inside `actors`, one
    # escalation_level per actor. For those trackers the actors ARE the vectors,
    # so decompose rather than reporting a tracker with nothing to say. Only
    # reached when no other shape yielded anything.
    actors = raw.get('actors')
    if isinstance(actors, dict):
        for k, v in actors.items():
            if not isinstance(v, dict):
                continue
            lvl = _level_from_vector_obj(v)
            if lvl is not None:
                derived[k] = lvl
    return derived


def _peak_signal_level(vector_levels):
    """Highest level among SIGNAL vectors, excluding calendar multipliers."""
    sig = {k: v for k, v in (vector_levels or {}).items()
           if not _is_multiplier_vector(k)}
    return max(sig.values()) if sig else 0


def _extract_display_label(raw):
    """A tracker's own headline label, across dialects.

    Oman (dual-axis stability anchor) emits `banner_label` / `banner_mode`
    rather than `theatre_label`, so the hub rendered its default '---' even on
    a clean 200. Returns '' when the tracker publishes none, letting the
    canonical ladder supply the word.
    """
    if not isinstance(raw, dict):
        return ''
    for f in ('theatre_label', 'banner_label', 'scenario', 'alert_label',
              'composite_label', 'banner_mode', 'alert_level'):
        v = raw.get(f)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ''


def _legacy_get_theatre_score(data, theatre):
    # Composite-family trackers score 0-10; ME rollup expects ~0-100
    if 'theatre_score' not in data and 'rhetoric_score' not in data and 'composite_score' in data:
        try:
            return round(float(data.get('composite_score', 0)) * 10, 1)
        except Exception:
            return 0
    return data.get('theatre_score',
           data.get('rhetoric_score', 0))


# ============================================================
# SYNTHESIS ENGINE
# ============================================================

def _wars_at_rest(trackers):
    """The countries at war that this week's news does not hold at their level (war_floor.py).
    They are at L3 because the war goes on, so they are no sign that something new happened."""
    try:
        import war_floor
        return [t for t, d in (trackers or {}).items()
                if war_floor.at_rest(d.get('raw') or {}, (d.get('levels') or {}).get('threat', 0))]
    except Exception as e:
        print(f"[ME BLUF] wars at rest skipped: {str(e)[:80]}")
        return []


def _and(names):
    return ' and '.join(x for x in (', '.join(names[:-1]), names[-1]) if x) if names else ''


def _wars_line(theatres):
    """One sentence for the countries at war with no new major act this week."""
    if not theatres:
        return ''
    names = [THEATRE_DISPLAY_NAMES.get(t, t.replace('_', ' ').title()) for t in theatres]
    return 'No new major act is in this week\u2019s news from %s, but %s at war.' % (
        _and(names), 'the country is still' if len(names) == 1 else 'these countries are still')


def _build_posture_label(max_level, theatres_at_l3plus):
    """Derive regional posture label from signal state."""
    if max_level == 5:
        return ('ACTIVE CONFLICT', '#dc2626')
    elif max_level >= 4 or theatres_at_l3plus >= 3:
        return ('ELEVATED -- INCIDENT LEVEL', '#ef4444')
    elif max_level >= 3 or theatres_at_l3plus >= 2:
        return ('ELEVATED -- DIRECT THREAT', '#f97316')
    elif max_level >= 2:
        return ('WARNING', '#f59e0b')
    elif max_level >= 1:
        return ('MONITORING -- RHETORIC LEVEL', '#3b82f6')
    return ('MONITORING', '#6b7280')


def _extract_key_signals(trackers):
    """
    v2.0 NEW PIPELINE — v2.3.0 update: returns FULL deduped pool (not capped).
    Each tracker — whether v2.0 self-emitting or v1.x shimmed —
    arrives with a 'top_signals' array attached. This function:
      1. Collects all top_signals from all trackers
      2. Globally sorts by priority (descending)
      3. Dedupes by (theatre, category) key
      4. Enforces per-theatre quota
      5. Returns full deduped pool — caller is responsible for display capping.
    """
    all_signals = []

    for theatre, data in trackers.items():
        for sig in data.get('top_signals', []):
            # Backfill defensive fields if a v2.0 tracker omitted any
            sig.setdefault('priority', 5)
            sig.setdefault('category', 'unknown')
            sig.setdefault('theatre', theatre)
            sig.setdefault('icon', '•')
            sig.setdefault('color', '#6b7280')
            sig.setdefault('short_text', '')
            sig.setdefault('long_text', sig.get('short_text', ''))
            if sig.get('feed_text'):   # Dec 27 2026: a text that stands alone, for pages that show one text
                sig['long_text'] = sig['feed_text']
            all_signals.append(sig)

    # Global sort
    all_signals.sort(key=lambda x: x.get('priority', 0), reverse=True)

    # Dedupe by (theatre, category) and enforce per-theatre quota.
    seen = set()
    theatre_counts = {}
    deduped = []

    for s in all_signals:
        theatre = s.get('theatre', '')
        key = f'{theatre}:{s.get("category", "")}'

        if key in seen:
            continue

        # v2.x (Oct 28 2026) -- quota per (theatre, AXIS), not per theatre.
        # With a flat 3-per-theatre cap, a theatre with three kinetic signals
        # (Israel: multi-axis 14, ballistic 13, Iran 11) silently dropped every
        # diplomatic, economic and humanitarian signal it emitted -- including
        # government formation -- BEFORE this "full pool" reached the GPI. The
        # pool is supposed to preserve axis coverage; the cap was defeating it.
        # Kinetic dominance in the prose is unaffected: the prose reads the
        # priority-sorted, count-capped slice, where lower-priority axes still
        # sit below kinetic.
        try:
            _ax = (_me_axes_for_signal(s) or ['kinetic'])[0]
        except Exception:
            _ax = 'kinetic'
        qkey = (theatre, _ax)
        if theatre != 'regional' and theatre_counts.get(qkey, 0) >= MAX_PER_THEATRE:
            continue

        seen.add(key)
        theatre_counts[qkey] = theatre_counts.get(qkey, 0) + 1
        deduped.append(s)

    return deduped

# ============================================================
# LEBANON HUMANITARIAN
# ============================================================
def _fetch_lebanon_humanitarian(force=False):
    """
    Lebanon's humanitarian data (same answer as /api/lebanon/humanitarian).

    Until Dec 26 2026 this went over HTTP to lebanon-stability-backend, with a
    second 12-hour cache here. The module now runs on this backend, so it is
    read directly and its own 6-hour cache is the only one. force skips it.

    Returns None if the module fails; the BLUF then continues without it.
    """
    try:
        from lebanon_humanitarian import get_humanitarian_data
        return get_humanitarian_data(force_refresh=force)
    except Exception as e:
        print(f'[ME BLUF] Lebanon humanitarian unavailable: {e}')
        return None


def _fetch_commodity_pressure(commodity_id):
    """
    Generic helper: fetch the global commodity pressure state for any commodity.
    Used by Layer 2 convergence enrichment — replaces bespoke per-commodity fetchers.

    Reads commodity_tracker output via in-process helper. Imported lazily so
    ME BLUF still works if commodity_tracker is unavailable.

    Args:
        commodity_id: e.g. 'wheat', 'oil', 'cobalt' — must match commodity_tracker.COMMODITY_TYPES key

    Returns:
        dict — {'alert_level': str, 'pressure_score': float, 'signal_count': int,
                'top_signal': str}
               where alert_level is one of: 'normal', 'elevated', 'high', 'surge'
        None — if commodity_tracker unavailable or no data yet
    """
    try:
        # commodity_tracker lives in the same backend process — direct import OK
        from commodity_tracker import load_commodity_cache
        cache = load_commodity_cache()
        if not cache:
            return None

        # commodity_summaries is a DICT keyed by commodity_id (e.g. 'wheat', 'oil', 'cobalt')
        # Each value is a summary dict with alert_level, signal_count, top_signals, etc.
        commodity_summaries = cache.get('commodity_summaries', {}) or {}
        cs = commodity_summaries.get(commodity_id)
        if not cs or not isinstance(cs, dict):
            return None

        return {
            'alert_level':     cs.get('alert_level', 'normal'),
            'pressure_score':  cs.get('total_score', 0),    # commodity_tracker uses 'total_score', not 'pressure_score'
            'signal_count':    cs.get('signal_count', 0),
            'top_signal':      (cs.get('top_signals') or [{}])[0].get('title', '') if cs.get('top_signals') else '',
        }
    except ImportError:
        return None
    except Exception as e:
        print(f'[ME BLUF] Commodity pressure fetch failed for {commodity_id}: {e}')
        return None


def _convergence_is_fresh(conv_id, actual_alert, signals_count):
    """Is a commodity convergence RISING (fresh -> topline) or a steady baseline
    (-> watch)? Compares the current 7-day signal_count + alert tier against the
    prior reading stored in Redis, then persists the current reading for next cycle.

    Fresh when the signal count rises meaningfully (>= max(2, 15%)) OR the alert tier
    steps up. Cold start (no prior baseline): only an intrinsically-high alert
    (high/surge) is fresh; a mere 'elevated' waits for a baseline. Fail-open.
    """
    try:
        from convergence_registry import alert_meets_threshold
    except ImportError:
        alert_meets_threshold = lambda a, b: False

    key = f'convergence_freshness:{conv_id}'
    prior = _redis_get(key) or {}
    prior_count = prior.get('count')
    prior_alert = prior.get('alert')

    if prior_count is None:
        is_fresh = alert_meets_threshold(actual_alert, 'high')
    else:
        rose_count = (signals_count - prior_count) >= max(2, prior_count * 0.15)
        rose_alert = (actual_alert != prior_alert
                      and alert_meets_threshold(actual_alert, prior_alert))
        is_fresh = bool(rose_count or rose_alert)

    # Persist current reading for next cycle (14-day TTL; self-heals if it goes quiet).
    _redis_set(key, {'count': signals_count, 'alert': actual_alert,
                     'ts': datetime.now(timezone.utc).isoformat()}, ttl=1209600)
    return is_fresh


def _apply_convergence_enrichments(country, signal_dict, long_text_parts):
    """
    Generic Layer 2 enrichment: looks up CONVERGENCE_REGISTRY for any convergences
    registered for this country. For each match, checks if the relevant commodity
    is at or above its configured threshold. If yes, appends enrichment text to
    long_text_parts AND sets the convergence flag on signal_dict.

    Args:
        country:       country name (must match registry entries)
        signal_dict:   the signal dict being built — convergence flags get added IN PLACE
        long_text_parts: list of strings being assembled into long_text — appended IN PLACE

    Returns:
        list of activated convergence ids (empty if none matched)
    """
    activated = []
    try:
        from convergence_registry import (
            find_convergences_for_country,
            alert_meets_threshold,
            format_enrichment_text,
        )
    except ImportError:
        # Registry module not available — silent no-op (defensive)
        return activated

    convergences = find_convergences_for_country(country)
    if not convergences:
        return activated

    for entry in convergences:
        commodity_id = entry['commodity']
        threshold    = entry['commodity_threshold']

        commodity_state = _fetch_commodity_pressure(commodity_id)
        if not commodity_state:
            continue

        actual_alert = commodity_state.get('alert_level', 'normal')
        if not alert_meets_threshold(actual_alert, threshold):
            continue

        # Convergence is active — enrich the signal
        signals_count = commodity_state.get('signal_count', 0)

        # Freshness gate (Jun 2026): is this commodity pressure RISING, or a steady
        # baseline? signal_count is a 7-day rolling count; flat = no new info in the
        # news this cycle. is_fresh -> GPI topline; stale -> GPI watch tier.
        is_fresh = _convergence_is_fresh(entry['id'], actual_alert, signals_count)

        enrichment_text = format_enrichment_text(entry, actual_alert, signals_count)

        # THE GATE, which previously classified but did not gate (Aug 2026).
        # is_fresh was computed, stored and printed as TOPLINE/WATCH -- and then
        # the full enrichment paragraph was appended EITHER WAY, so wheat-Lebanon
        # rendered identically whether wheat pressure jumped this week or had sat
        # flat at ELEVATED for four months.
        #
        # WHY IT MATTERS: Lebanon's structural exposure is PERMANENT -- ~60-67%
        # of wheat from Ukraine, ~80-90% Black Sea, ~1 month of reserves since
        # the 2020 silo explosion. The convergence is therefore ALWAYS TRUE, and
        # a signal that is always true carries no information. It is only NEWS
        # when the commodity side moves.
        if is_fresh:
            long_text_parts.append(enrichment_text)
        else:
            long_text_parts.append(
                '%s structural exposure to %s persists at %s, unchanged this cycle '
                '(%d signals, flat) — standing vulnerability, not new pressure.'
                % (country.title(), commodity_id, actual_alert.upper(), signals_count))

        # Set per-convergence flag on the signal so Layer 1 (GPI) can detect it.
        # Convention: signal['{convergence_id}_active'] = True
        # AND signal['convergence_states'][{id}] = full state dict
        signal_dict[f'{entry["id"]}_active'] = True
        signal_dict.setdefault('convergence_states', {})[entry['id']] = {
            'alert_level':     actual_alert,
            'signal_count':    signals_count,
            'is_fresh':        is_fresh,
            'commodity':       commodity_id,
            'commodity_state': commodity_state,
        }
        activated.append(entry['id'])
        tier_word = 'TOPLINE' if is_fresh else 'WATCH'
        print(f'[ME BLUF] Convergence activated: {entry["id"]} ({commodity_id} at {actual_alert.upper()}, {tier_word})')

    return activated



# ── Generic humanitarian country emitters (Sep 20 2026) ─────────────────
# WHY THIS EXISTS
#   Audit of CONVERGENCE_REGISTRY on Sep 20 2026: 13 registered convergences,
#   8 of them waiting on a trigger fingerprint that was specified in a note and
#   never built. Of the rest, `humanitarian_lebanon` was the ONLY humanitarian
#   category this file has ever emitted -- which is why the GPI headline has
#   read wheat-Lebanon every cycle since May. Not because wheat is loud,
#   because it is alone.
#
#   Meanwhile `humanitarian_convergence:bluf:latest` has been sitting in Redis
#   the whole time, carrying per-country humanitarian signals for Gaza, Sudan,
#   Yemen, Syria and more. convergence_detector.py reads it. This file never did.
#
#   So this is not three copies of _build_lebanon_humanitarian_signal() -- there
#   is no gaza-stability-backend to copy it against. It is one reader that turns
#   an existing cache into the trigger categories the registry has been waiting
#   for. Every country the humanitarian detector covers gets one for free.
#
# ABSENCE-HONEST: a missing cache is reported once and returns nothing. It never
# invents a country, and it never emits a signal for a country the detector did
# not actually report.

# v2.4.0 (Oct 5 2026) -- ONE country-id canon for the whole platform.
# The humanitarian convergence cache emits ISO3 codes for part of its roster
# ('sdn', 'pse', 'irn') and readable slugs for the rest. CONVERGENCE_REGISTRY
# matches on readable slugs ('sudan', 'gaza', 'egypt'). Untranslated, a country
# can carry a live humanitarian signal and still never match its own registry
# entry -- which is one of the reasons the Levant wheat cluster has only ever
# fired on Lebanon. Soft import: absent, we fall back to a local normaliser and
# say so, rather than silently reverting to the bug.
try:
    from country_ids import canonical as _canon_country
    _CANON_AVAILABLE = True
except ImportError:
    _CANON_AVAILABLE = False
    def _canon_country(x):
        return (str(x).strip().lower().replace(' ', '_').replace('-', '_')
                if x else '')
    print('[ME BLUF] *** country_ids NOT installed -- humanitarian country ids '
          'will NOT be canonicalized, so ISO3-shaped ids (sdn, pse) cannot match '
          'their registry entries. Deploy country_ids.py. ***')

# Level floor. The humanitarian detector's own scale starts at 3, so anything
# below that is not a signal it emits -- this is a guard, not a filter.
_HUM_MIN_LEVEL = 3

# Countries with their own richer, dedicated emitter. Lebanon is read from
# lebanon_humanitarian.py with casualties, DTM displacement, flash-appeal
# and food-security detail; this generic path must not shadow it.
_HUM_DEDICATED = {'lebanon'}

# v2.6.3 (Nov 11 2026): the countries this BLUF speaks for. The humanitarian
# convergence cache is GLOBAL; without this the ME card listed Africa's crises.
# Out-of-region countries are skipped here and logged -- they still reach the
# GPI through its own global_humanitarian region.
_HUM_ME_SCOPE = {
    'algeria', 'bahrain', 'egypt', 'iran', 'iraq', 'israel', 'gaza', 'west_bank', 'palestine',
    'jordan', 'kuwait', 'lebanon', 'libya', 'morocco', 'oman', 'qatar', 'saudi_arabia',
    'syria', 'tunisia', 'uae', 'yemen',
}

_HUM_CACHE_KEY = 'humanitarian_convergence:bluf:latest'
_hum_absence_logged = False


def _humanitarian_subregion_map():
    """Sub-national id -> parent country.

    Imported from convergence_detector rather than copied. Today's audit found
    the same Reddit block duplicated across five repos and the same GDELT query
    list living in two places; a second copy of this map would be the same
    mistake. If the import fails, ids are used as-is -- a sub-region signal then
    simply does not roll up, which is wrong-but-visible rather than silently
    duplicated and drifting.
    """
    try:
        from convergence_detector import SUBREGION_TO_COUNTRY
        return SUBREGION_TO_COUNTRY or {}
    except Exception:
        return {}


def _patch_humanitarian_rows(summary, new_corrections):
    """Dec 28 2026 -- a corrected humanitarian figure (health_line_refresh):
    redo ONLY the humanitarian rows of the corrected countries in the saved
    summary, from the fresh humanitarian summary, by code. Their short text is
    replaced in the prose too, where it stands word for word. The build time
    stays, so the regular rebuild still comes on time."""
    submap = _humanitarian_subregion_map()
    def _cid(c):
        c = _canon_country(c)
        return submap.get(c, c)
    cats = {'humanitarian_%s' % _cid(c.get('country')) for c in new_corrections}
    fresh = {s['category']: s for s in _build_humanitarian_country_signals() if s.get('category') in cats}
    if not fresh:
        return None
    swaps = {}
    for key in ('signals', 'top_signals'):
        rows = summary.get(key)
        if not isinstance(rows, list):
            continue
        for i, s in enumerate(rows):
            if isinstance(s, dict) and s.get('category') in fresh:
                if s.get('short_text') and s.get('short_text') != fresh[s['category']]['short_text']:
                    swaps[s['short_text']] = fresh[s['category']]['short_text']
                rows[i] = fresh[s['category']]
    if not swaps:
        return None
    for old, new in swaps.items():
        if isinstance(summary.get('bluf'), str):
            summary['bluf'] = summary['bluf'].replace(old, new)
        for b in summary.get('bluf_v2') or []:
            if isinstance(b, dict) and isinstance(b.get('text'), str):
                b['text'] = b['text'].replace(old, new)
    return summary


def _report_convergence_audit(audit):
    """Say, every cycle, WHY each registry convergence did or did not fire.

    Oct 5 2026. The generic emitter has existed since Sep 20 and the registry has
    carried four Levant wheat nodes since then, but only Lebanon ever fired and
    nothing anywhere said why. A node can be dark for three different reasons and
    they need three different fixes:

        NO-HUMANITARIAN-SIGNAL      the humanitarian detector has no data for
                                    that country this cycle (coverage gap)
        SIGNAL-BUT-NO-REGISTRY-HIT  the country IS reporting, but its id did not
                                    match any registry entry (id mismatch)
        THRESHOLD-NOT-MET           both sides matched; the commodity simply was
                                    not at or above the entry's threshold

    Those looked identical from the outside -- silence. Now they do not.
    Absence-honest: this prints even when nothing fired.
    """
    try:
        from convergence_registry import all_clusters, find_cluster, find_convergences_for_country
    except ImportError:
        return

    # Index by ENTRY ID, not by country name. An entry can be reached through
    # match_countries under a different id than its own ('pse' -> wheat_gaza),
    # and an audit keyed on entry['country'] would then report a node dark while
    # it was actually firing -- a diagnostic that lies, which is the one thing
    # this function exists not to do.
    activated_ids = set()
    reporting_for = {}            # entry_id -> (country id that reported, level)
    for cid, lvl, act in (audit or []):
        activated_ids.update(act or [])
        try:
            for e in find_convergences_for_country(cid):
                reporting_for.setdefault(e['id'], (cid, lvl))
        except Exception:
            pass

    try:
        clusters = all_clusters()
    except Exception:
        return

    for cluster_id in clusters:
        rows = []
        for entry in find_cluster(cluster_id):
            country = entry['country']
            if country in _HUM_DEDICATED:
                rows.append('%s=dedicated-emitter' % country)
            elif entry['id'] in activated_ids:
                via, lvl = reporting_for.get(entry['id'], ('?', '?'))
                # Name the id that actually triggered it when it differs, so a
                # match_countries hop is visible rather than mysterious.
                tag = ('ACTIVE(L%s)' % lvl if via == country
                       else 'ACTIVE(L%s via %s)' % (lvl, via))
                rows.append('%s=%s' % (country, tag))
            elif entry['id'] in reporting_for:
                via, lvl = reporting_for[entry['id']]
                rows.append('%s=THRESHOLD-NOT-MET(L%s via %s)' % (country, lvl, via))
            else:
                rows.append('%s=NO-HUMANITARIAN-SIGNAL' % country)
        print('[ME BLUF] convergence audit [%s]: %s' % (cluster_id, ', '.join(rows)))

    # Countries that reported humanitarian distress but matched NO registry entry
    # at all. This is the id-mismatch lane, and it is the one that hides silently.
    orphans = []
    for cid in {c for c, _l, _a in (audit or [])}:
        try:
            if not find_convergences_for_country(cid):
                orphans.append(cid)
        except Exception:
            pass
    if orphans:
        print('[ME BLUF] humanitarian countries with NO registry convergence: %s'
              % ', '.join(sorted(orphans)))


def _build_humanitarian_country_signals():
    """Emit one humanitarian_<country> signal per country in the humanitarian cache.

    Returns a list of signals in the canonical top_signals schema, each carrying
    category 'humanitarian_<country>' -- which is what CONVERGENCE_REGISTRY
    entries match on via trigger_signal_category.

    Lebanon is excluded: it has a dedicated emitter with far better data.
    """
    global _hum_absence_logged

    payload = _redis_get(_HUM_CACHE_KEY)
    if not isinstance(payload, dict):
        if not _hum_absence_logged:
            print('[ME BLUF] humanitarian convergence cache absent (%s) -- no '
                  'per-country humanitarian signals this cycle. This is a '
                  'coverage gap, not calm.' % _HUM_CACHE_KEY)
            _hum_absence_logged = True
        return []

    submap = _humanitarian_subregion_map()
    rolled_up = bool(submap)

    # Collapse to ONE reading per country: the most severe signal wins, and we
    # keep a count so the prose can say how many independent reports stacked up.
    by_country = {}
    _out_of_region = set()
    for s in (payload.get('signals') or []):
        if not isinstance(s, dict):
            continue
        raw = s.get('country')
        if not raw:
            continue
        # Sub-national rollup FIRST ('aleppo' -> 'syria'), then canonicalize
        # ('sdn' -> 'sudan'), so the category this emits is the id the registry
        # is actually waiting for.
        cid = _canon_country(submap.get(raw, raw))
        if not cid:
            continue
        if cid in _HUM_DEDICATED:
            continue
        if cid not in _HUM_ME_SCOPE:
            _out_of_region.add(cid)
            continue
        try:
            level = int(s.get('level') or 0)
        except (TypeError, ValueError):
            level = 0
        if level < _HUM_MIN_LEVEL:
            continue
        rec = by_country.get(cid)
        if rec is None:
            rec = {'level': 0, 'count': 0, 'drivers': [], 'subregions': set()}
            by_country[cid] = rec
        rec['count'] += 1
        if raw != cid:
            rec['subregions'].add(raw)
        if level > rec['level']:
            rec['level'] = level
            rec['top'] = s
        rec['drivers'].append(s)

    signals = []
    _conv_audit = []
    for cid, rec in by_country.items():
        top = rec.get('top') or {}
        level = rec['level']
        display = cid.replace('_', ' ').title()
        short = (top.get('short_text') or
                 top.get('category', '').replace('_', ' ') or
                 'humanitarian distress reported')

        parts = [
            f'{display}: humanitarian distress reporting at '
            f'{_ts_level(level, pressure_type="humanitarian")} '
            f'({rec["count"]} signal{"s" if rec["count"] != 1 else ""} this cycle). '
            f'Leading report: "{short}".'
        ]
        if rec['subregions']:
            parts.append(
                'Sub-national reporting rolled up from %s.'
                % ', '.join(sorted(r.replace('_', ' ').title() for r in rec['subregions']))
            )
        elif not rolled_up:
            # Say it out loud rather than quietly under-reporting.
            parts.append(
                '(Sub-region rollup unavailable this cycle -- convergence_detector '
                'could not be imported, so sub-national signals may be counted '
                'separately from their parent country.)')

        signal = {
            # 6 + level -> L3=9, L4=10, L5=11. Deliberately below a FRESH
            # Lebanon (12) so the richer dedicated signal still leads -- but
            # above a STALE Lebanon (9-10), because a live famine signal should
            # outrank casualty figures nobody has refreshed since April.
            'priority':      6 + level,
            'category':      f'humanitarian_{cid}',
            'theatre':       cid,
            'level':         level,
            'icon':          '🆘',
            'color':         '#a855f7',
            'pressure_type': 'humanitarian',
            'short_text':    f'{display} humanitarian L{level} — {short}'[:120],
            'source':        'humanitarian_convergence',
        }

        # THE POINT OF ALL THIS: registry-driven convergence enrichment, exactly
        # as Lebanon gets it. wheat_gaza / wheat_egypt / wheat_syria fire here.
        _activated = _apply_convergence_enrichments(cid, signal, parts) or []
        if _activated:
            signal['convergences_active'] = list(_activated)
        _conv_audit.append((cid, level, list(_activated)))

        signal['long_text'] = ' '.join(parts)
        signals.append(signal)

    # Why each registry node did or did not fire. See _report_convergence_audit.
    _report_convergence_audit(_conv_audit)
    if _out_of_region:
        print('[ME BLUF] humanitarian: %d out-of-region countries left to their own BLUF / the GPI: %s'
              % (len(_out_of_region), ', '.join(sorted(_out_of_region))))

    signals.sort(key=lambda s: s['priority'], reverse=True)
    if signals:
        print('[ME BLUF] humanitarian country signals: %s'
              % ', '.join('%s L%d' % (s['theatre'], s['level']) for s in signals))
    return signals


def _unifil_plan():
    """One dated sentence on the UN force's planned departure ('' if the module is missing)."""
    try:
        from unifil_exit import plan_sentence
    except ImportError:
        return ''
    return plan_sentence()


def _build_lebanon_humanitarian_signal(force=False):
    """
    Build a high-priority humanitarian signal for Lebanon, from
    lebanon_humanitarian.py.

    Returns a dict matching the top_signals canonical schema, or None if:
      - data read fails
      - casualty/displacement counts below salience threshold

    Pressure type: humanitarian (purple #a855f7) — gets dedicated treatment in GPI.
    Priority:      9 (very high — humanitarian crises >L4 should lead the BLUF)
    Category:      'humanitarian_lebanon' (uniqueness key for dedupe)
    """
    print('[ME BLUF MARKER] _build_lebanon_humanitarian_signal() called')
    data = _fetch_lebanon_humanitarian(force=force)
    if not data:
        print('[ME BLUF MARKER] _fetch_lebanon_humanitarian returned None — aborting signal build')
        return None

    # Lebanon humanitarian endpoint returns FLAT structure (not nested under 'static').
    # Casualties / displacement / etc. are top-level keys.
    # DTM live data lives under 'dtm_raw' (not 'dtm_displacement').
    casualties   = data.get('casualties', {}) or {}
    displacement = data.get('displacement', {}) or {}
    healthcare   = data.get('healthcare', {}) or {}
    appeal       = data.get('flash_appeal', {}) or {}
    food         = data.get('food_security', {}) or {}
    last_update  = data.get('last_manual_update', 'unknown')

    # Live DTM displacement count — nested inside dtm_raw.country_level if present
    dtm_raw      = data.get('dtm_raw', {}) or {}
    dtm_country  = (dtm_raw.get('country_level') or {}) if dtm_raw else {}
    live_idps    = dtm_country.get('total_idps') if dtm_country else None

    killed   = casualties.get('killed') or 0
    injured  = casualties.get('injured') or 0
    hw_killed   = healthcare.get('health_workers_killed_since_mar2') or 0
    hc_attacks  = healthcare.get('healthcare_attacks_since_mar2') or 0

    # Oct 31 2026 -- CURRENT, not PEAK. This used to fall back to
    # total_displaced_registered (the April high-water mark, 1.0M) and print it
    # as "displaced" -- the plain-language voice then told readers 1.0M were
    # displaced when OCHA's figure was ~300,000. Prefer the dated headline
    # figure from lebanon_humanitarian v1.2.0; DTM only if no headline exists.
    _head        = displacement.get('headline') or {}
    current      = _head.get('currently_displaced') or displacement.get('currently_displaced')
    current_asof = _head.get('as_of') or displacement.get('as_of') or last_update
    peak         = displacement.get('total_displaced_registered') or 0
    returned     = displacement.get('returned_to_areas_of_origin')
    live_total   = current or live_idps or peak or 0
    killed_asof  = casualties.get('as_of') or last_update

    print(f'[ME BLUF MARKER] Humanitarian metrics: killed={killed}, injured={injured}, live_total={live_total}, hc_attacks={hc_attacks}')

    # Salience filter — don't surface humanitarian signal if all metrics below threshold
    if killed < 100 and live_total < 100000:
        print(f'[ME BLUF MARKER] Salience filter triggered — signal suppressed (killed={killed}, live_total={live_total})')
        return None
    print('[ME BLUF MARKER] Salience filter passed — building signal')

    def _fmt_n(n):
        return f'{n/1_000_000:.1f}M' if n >= 1_000_000 else f'{n:,}'

    # Format numbers for display
    killed_fmt   = f'{killed:,}'  if killed   else '?'
    injured_fmt  = f'{injured:,}' if injured  else '?'
    idp_fmt      = _fmt_n(live_total)
    appeal_pct   = appeal.get('funded_pct') if appeal.get('status') != 'closed' else None

    # Compose human-readable signal text
    short_text = (
        f'LEBANON humanitarian: {idp_fmt} still displaced ({current_asof}), '
        f'{killed_fmt} killed since 2 March'
    )

    # Compose long_text with full context -- every figure carries its own date
    long_text_parts = [
        f'Lebanon humanitarian situation: {idp_fmt} people still displaced as of {current_asof}'
        + (f' (peak {_fmt_n(peak)}; {_fmt_n(returned)} returned, many to damaged or demolished homes)'
           if peak and returned else '')
        + f'; {killed_fmt} killed and {injured_fmt} injured since 2 March 2026 (as of {killed_asof}).',
    ]
    if hc_attacks:
        long_text_parts.append(
            f'WHO has documented {hc_attacks} attacks on healthcare; '
            f'{hw_killed} health workers killed, '
            f'{healthcare.get("hospitals_closed", "?")} hospitals closed.'
        )
    _outlook = food.get('current_outlook') or {}
    if food.get('status') == 'lapsed' and _outlook.get('summary'):
        long_text_parts.append(
            f'Food security outlook ({_outlook.get("period", "")}, {_outlook.get("source", "")}): '
            f'{_outlook["summary"]}'
        )
    elif food.get('people_in_ipc_phase3_or_above'):
        food_count = food['people_in_ipc_phase3_or_above']
        long_text_parts.append(
            f'{food_count/1_000_000:.2f}M people projected to face acute food insecurity '
            f'(IPC Phase 3+) ({food.get("period", "")}).'
        )
    if appeal_pct is not None and appeal_pct < 60:
        long_text_parts.append(
            f'Flash Appeal only {appeal_pct}% funded '
            f'(${appeal.get("received_usd", 0)/1_000_000:.0f}M of '
            f'${appeal.get("amount_usd", 0)/1_000_000:.0f}M target).'
        )

    # ── UNIFIL peacekeeper casualties — national-stake diplomatic signal ──
    # Each killed peacekeeper triggers high-level reaction from contributing nation.
    # The mandate ended Dec 31 2026 and the force leaves during 2027 (unifil_exit.py gives the dates).
    unifil_killed = healthcare.get('unifil_peacekeepers_killed') or 0
    if unifil_killed > 0:
        unifil_id = healthcare.get('unifil_peacekeepers_killed_indonesian') or 0
        unifil_fr = healthcare.get('unifil_peacekeepers_killed_french') or 0
        unifil_rs = healthcare.get('unifil_peacekeepers_killed_serbian') or 0
        by_country = ', '.join(f'{n} {who}' for n, who in ((unifil_id, 'Indonesian'), (unifil_fr, 'French'), (unifil_rs, 'Serbian')) if n)
        # A total since March, not this week's news. Say so, or a summary tells it as new.
        long_text_parts.append(
            f'Since March 2, 2026, {unifil_killed} UN peacekeepers have been killed in Lebanon'
            f'{" (" + by_country + ")" if by_country else ""}. {_unifil_plan()}'.strip()
        )

    # Build the signal first so we can pass it into the registry-driven enrichment.
    # The enrichment helper mutates signal_dict and long_text_parts in place,
    # adding any active convergences (e.g. wheat-Lebanon if global wheat is in surge).
    # ── Staleness-responsive priority (Aug 2026) ─────────────────────────
    # v3.1.0 hardcoded priority 12 so a 1M-displaced crisis would reliably lead
    # the BLUF. The intent was right; a CONSTANT was the wrong instrument. It
    # leads every cycle regardless of what the data is doing -- which is exactly
    # what happened when the humanitarian block sat unrefreshed from 3 May to
    # late August and led the brief with April figures for four months.
    # Floor is 9, so this NEVER disappears; it just stops leading on the
    # strength of numbers nobody refreshed.
    _hum_priority, _staleness = 12, {}
    try:
        from lebanon_humanitarian import humanitarian_staleness
        _staleness = humanitarian_staleness() or {}
        _tier = _staleness.get('tier', 'unknown')
        _hum_priority = {'fresh': 12, 'aging': 12, 'stale': 10,
                         'expired': 9, 'unknown': 10}.get(_tier, 10)
        if _staleness.get('lapsed_windows') and _hum_priority > 10:
            _hum_priority = 10   # a lapsed projection cannot lead the brief
    except ImportError:
        pass

    signal = {
        'priority':       _hum_priority,       # was a hardcoded 12; now degrades with data age
        'category':       'humanitarian_lebanon',
        'theatre':        'lebanon',
        'level':          5 if killed >= 1000 or live_total >= 500000 else 4,
        'icon':           '🆘',
        'color':          '#a855f7',           # purple — humanitarian (matches GPI PRESSURE_HUMANITARIAN axis)
        'pressure_type':  'humanitarian',       # explicit so GPI doesn't have to infer
        'short_text':     short_text[:120],
    }

    # Absence-honest: publish the age of the figures alongside them.
    if _staleness:
        signal['data_staleness'] = _staleness
        if _staleness.get('warning'):
            long_text_parts.append('\u26a0\ufe0f DATA CURRENCY: ' + _staleness['warning'])

    # ── Layer 2 enrichment: registry-driven convergence detection ──
    # Looks up CONVERGENCE_REGISTRY for any convergences registered for this country,
    # checks each commodity's threshold, and appends enrichment text + sets flags.
    # Adding a new convergence for Lebanon (e.g. lebanon-fertilizer) needs zero code change here.
    _apply_convergence_enrichments('lebanon', signal, long_text_parts)

    # Finalize long_text after all enrichments have appended
    signal['long_text'] = ' '.join(long_text_parts)

    return signal


# ════════════════════════════════════════════════════════════════════════
# BLUF PROSE V2 (May 22 2026 — cloned from WHA pattern)
# ────────────────────────────────────────────────────────────────────────
# Human-language regional analytical synthesis.
# Emits 3-paragraph structure with markdown bolding, directional language,
# "Why this matters" anchor. Replaces verbose legacy prose with FSO-grade
# briefing voice while preserving legacy `bluf` field for backwards compat.
# ════════════════════════════════════════════════════════════════════════

THEATRE_DISPLAY_NAMES = {
    'iran':       'Iran',
    'israel':     'Israel',
    'lebanon':    'Lebanon',
    'iraq':       'Iraq',
    'yemen':      'Yemen',
    'oman':       'Oman',
    'syria':      'Syria',
    'saudi':      'Saudi Arabia',
    'saudi_arabia': 'Saudi Arabia',
    'qatar':      'Qatar',
    'uae':        'the UAE',
    'kuwait':     'Kuwait',
    'jordan':     'Jordan',
    'turkey':     'Turkey',
    'egypt':      'Egypt',
    'libya':      'Libya',
    'palestine':  'Palestine',
}


def _read_history_snapshot(theatre, depth=3):
    """
    Read the last N history snapshots for a theatre from Redis.

    Returns a list of snapshot dicts (most recent first), or [] on miss/error.
    Each snapshot is guaranteed to be a dict with at least 'theatre_level' if
    the tracker is on the canonical (May 22 2026) schema.
    """
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return []
    history_key = f'rhetoric:{theatre}:history'
    try:
        # LRANGE 0..depth-1 returns most recent snapshots first
        url = f"{UPSTASH_REDIS_URL}/lrange/{history_key}/0/{depth - 1}"
        resp = requests.get(
            url,
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            timeout=5,
        )
        if resp.status_code != 200:
            return []
        result = resp.json().get('result', [])
        snapshots = []
        for entry in result or []:
            try:
                snap = json.loads(entry) if isinstance(entry, str) else entry
                if isinstance(snap, dict):
                    snapshots.append(snap)
            except (json.JSONDecodeError, TypeError):
                continue
        return snapshots
    except Exception as e:
        print(f"[WHA BLUF v2] History read error for {theatre}: {str(e)[:120]}")
        return []


def _compute_direction(current_level, history_snapshots):
    """
    Compare current theatre_level vs. the previous snapshot's level.

    Returns dict with:
        direction: 'up' | 'down' | 'steady' | 'first_scan' | 'no_history'
        delta:     int (current - previous)
        previous:  int previous level (or None)
        phrase:    short human phrase for inline prose
    """
    if not history_snapshots:
        return {'direction': 'no_history', 'delta': 0, 'previous': None, 'phrase': ''}

    # Snapshots are stored most-recent-first via LPUSH.
    # Index 0 IS the current scan, index 1 is the previous one.
    if len(history_snapshots) < 2:
        return {'direction': 'first_scan', 'delta': 0, 'previous': None, 'phrase': ''}

    previous = history_snapshots[1]
    # Dec 24 2026: seven trackers (Lebanon, Iran, Iraq, Israel, Libya, Syria,
    # Yemen) save this as 'level', so their direction text never appeared.
    prev_level = previous.get('theatre_level')
    if prev_level is None:
        prev_level = previous.get('level')
    if prev_level is None:
        return {'direction': 'no_history', 'delta': 0, 'previous': None, 'phrase': ''}

    delta = current_level - prev_level

    if delta > 0:
        return {'direction': 'up', 'delta': delta, 'previous': prev_level,
                'phrase': f'up from L{prev_level} last cycle'}
    elif delta < 0:
        return {'direction': 'down', 'delta': delta, 'previous': prev_level,
                'phrase': f'down from L{prev_level} last cycle'}
    else:
        return {'direction': 'steady', 'delta': 0, 'previous': prev_level,
                'phrase': f'steady at L{current_level}'}


def _extract_so_what_phrase(raw_data):
    """
    Pull a short analytical phrase from a tracker's so_what dict.

    Resolves the so_what LOCATION (two conventions on the platform) then its shape:
        - top-level   raw['so_what']                     (legacy: VZ/Peru/Chile/Cuba)
        - nested      raw['interpretation']['so_what']   (v2.0: Yemen/Iran/Israel/Lebanon/Iraq/Syria)
    Shape: {factor} preferred over {scenario}; scenario snake_case -> readable;
           missing -> ''.
    """
    if not isinstance(raw_data, dict):
        return ''
    so_what = raw_data.get('so_what')
    if not isinstance(so_what, dict):
        # v2.0 trackers nest so_what under interpretation. Without this fallback the
        # analytical-read slot comes up empty for every nested-so_what theater.
        interp = raw_data.get('interpretation')
        if isinstance(interp, dict):
            so_what = interp.get('so_what')
    if not isinstance(so_what, dict):
        return ''

    factor = so_what.get('factor')
    if factor and isinstance(factor, str) and factor.strip():
        return factor.strip()

    scenario = so_what.get('scenario')
    if scenario and isinstance(scenario, str) and scenario.strip():
        # snake_case -> readable
        return scenario.replace('_', ' ').strip()

    return ''


def _extract_active_vectors(raw_data, threshold=2):
    """
    Return vector-level fields at or above threshold as (display_name, level) tuples.

    Normalizes 3 different vector shapes:
        - VZ:    raw['vectors'] = {us_pressure: 3, ...}                   (int)
        - Peru:  raw['vector_levels'] = {'domestic_stability': 'high', ...} (string)
        - Chile: raw['vector_levels'] = {...}                              (string)
        - Cuba:  raw['us_pressure'] = 3 (flat top-level)                   (int)
    """
    if not isinstance(raw_data, dict):
        return []

    VECTOR_LVL_INT = {'low': 0, 'normal': 1, 'elevated': 2, 'high': 3, 'surge': 4}

    VECTOR_DISPLAY = {
        'us_pressure':         'U.S. pressure',
        'regime_legitimacy':   'regime legitimacy',
        'regime_fracture':     'regime fracture',
        'adversary_access':    'adversary access',
        'oil_extraction':      'oil sector',
        'migration_outflow':   'migration outflow',
        'essequibo_dispute':   'Essequibo dispute',
        'domestic_stability':  'domestic stability',
        'resource_sector':     'resource sector',
        'us_alignment':        'U.S. alignment',
        'china_alignment':     'China alignment',
    }

    active = []

    # VZ pattern (raw.vectors, int values)
    vectors = raw_data.get('vectors')
    if isinstance(vectors, dict):
        for key, val in vectors.items():
            try:
                lvl = int(val)
                if lvl >= threshold:
                    active.append((VECTOR_DISPLAY.get(key, key.replace('_', ' ')), lvl))
            except (ValueError, TypeError):
                continue
        return sorted(active, key=lambda x: -x[1])

    # Peru/Chile pattern (raw.vector_levels, string OR int)
    vector_levels = raw_data.get('vector_levels')
    if isinstance(vector_levels, dict):
        for key, val in vector_levels.items():
            if isinstance(val, str):
                lvl = VECTOR_LVL_INT.get(val, 0)
            elif isinstance(val, int):
                lvl = val
            else:
                lvl = 0
            if lvl >= threshold:
                active.append((VECTOR_DISPLAY.get(key, key.replace('_', ' ')), lvl))
        return sorted(active, key=lambda x: -x[1])

    # Cuba pattern (flat top-level)
    for key in ['us_pressure', 'regime_fracture', 'adversary_access']:
        val = raw_data.get(key)
        try:
            lvl = int(val) if val is not None else 0
            if lvl >= threshold:
                active.append((VECTOR_DISPLAY.get(key, key.replace('_', ' ')), lvl))
        except (ValueError, TypeError):
            continue
    return sorted(active, key=lambda x: -x[1])


def _iran_offramp_sentence(trackers):
    """Estimative US-Iran off-ramp sentence for BLUF prose (v1.7.0 - Jun 18 2026).

    Reads the maturity tag + contradiction flags the Iran tracker now emits and
    renders a single convergence-framed sentence (or None when no off-ramp).
    Shared by both prose builders so legacy `bluf` and preferred `bluf_v2` stay
    in sync. Estimative voice only: consistent with / historically / pending /
    reversible -- never probabilities, dates, or "will".
    """
    iran_raw = (trackers.get('iran', {}) or {}).get('raw', {}) or {}
    maturity = iran_raw.get('de_escalation_maturity', 'none')
    # Dec 27 2026: first whether a ceasefire holds, read from the news (us_iran_state.py).
    state = us_iran_state.current()
    lead = state['headline']
    if maturity not in ('framework', 'signed', 'implementing'):
        return ('Iran -- ' + lead) if lead else None
    milestones = iran_raw.get('implementation_milestones', []) or []
    contra     = iran_raw.get('contradiction_active', False)
    flags      = iran_raw.get('contradiction_flags', []) or []

    if maturity == 'implementing':
        n = len(milestones)
        s = f"The reports name {n} step{'s' if n != 1 else ''} that a US-Iran deal would need. Each step can still be reversed."
    elif maturity == 'signed':
        s = "The reports mention a signed US-Iran deal, but no step of it is reported yet."
    else:  # framework
        s = "Talks about a US-Iran deal are in the news. No deal is signed."

    if contra:
        bits = []
        if 'israel_lebanon' in flags:
            bits.append('continued Israeli operations in Lebanon')
        if 'syria_hezbollah' in flags:
            bits.append('calls for Syria to act against Hizballah')
        contra_txt = ' and '.join(bits) if bits else ''
        s += (f" Iran wants a deal to cover all fronts, and {contra_txt} stand in the way."
              if bits else " Iran wants a deal to cover all fronts, and the fighting in Lebanon stands in the way.")

    return 'Iran -- ' + ((lead + ' ') if lead else '') + s


def _yemen_action_clause(so_what):
    """
    Regional-altitude read on Yemen's two founding questions -- Bab el-Mandeb
    closure and direct strikes on Israel -- derived from the Yemen tracker's own
    action_reads BANDS (read via the computed level + color), then re-expressed in
    a tight regional analytical voice. This is a recompute, not a copy of the Yemen
    page prose: the BLUF owns its regional framing.

    Surfaces only the two convergent bands (#dc2626 strong, #f97316 elevated);
    the rising-but-below (#f59e0b) and baseline (#6b7280) bands are intentionally
    NOT named at regional altitude. Estimative, convergence-framed; the reader
    completes the inference.

    Absence-honest: returns '' when neither read is convergent.
    """
    if not isinstance(so_what, dict):
        return ''
    reads = so_what.get('action_reads')
    if not isinstance(reads, list) or not reads:
        return ''

    mandeb_bit = ''
    israel_bit = ''
    for ar in reads:
        if not isinstance(ar, dict):
            continue
        q = (ar.get('question') or '').lower()
        color = ar.get('color', '')
        lvl = ar.get('level', 0)
        if 'mandeb' in q:
            if color == '#dc2626':
                mandeb_bit = (f'Houthi maritime signals consistent with movement toward '
                              f'Bab el-Mandeb closure (L{lvl})')
            elif color == '#f97316':
                mandeb_bit = (f'Houthi maritime pressure elevated short of Bab el-Mandeb '
                              f'closure (L{lvl})')
        elif 'israel' in q:
            if color == '#dc2626':
                israel_bit = (f'direct-strike posture toward Israel consistent with an '
                              f'active campaign (L{lvl})')
            elif color == '#f97316':
                israel_bit = (f'direct-strike posture toward Israel consistent with a '
                              f'resumption posture (L{lvl})')

    bits = [b for b in (mandeb_bit, israel_bit) if b]
    if not bits:
        return ''

    clause = 'Yemen read: ' + '; '.join(bits) + '.'
    if so_what.get('dual_chokepoint') and mandeb_bit:
        clause += ' The Iran-Hormuz dual-chokepoint pattern is active.'
    return clause


def _build_bluf_prose_v2(posture, trackers, reasons=None):
    """
    BLUF prose v2 — human-language regional analytical summary.

    Dec 24 2026: `reasons` ({theatre: level_reasons.build(...)}) says why each
    country is at its level in plain words. Where a country has one, it takes
    the place of the analytical read, the vector list and the Yemen clause.

    Structure (per editorial decisions May 22 2026):
        Para 1: Regional posture headline + theater count + most-volatile theater dive
                with so_what.factor + active vectors + directional language
        Para 2: Soft-name the other elevated theaters (L2+) with brief factor
        Para 3: Cascade closer

    Graceful degradation: missing data fields adapt the prose, never error.
    """
    if not trackers:
        return ('Middle East Rhetoric Monitor: no live tracker data '
                'available at this scan. BLUF will populate as trackers come online.')

    today = datetime.now(timezone.utc).strftime('%B %d, %Y')
    posture_label = posture.get('label', 'BASELINE')
    peak_level = posture.get('peak_level', 0)
    theatres_at_l3plus = posture.get('theatres_at_l3plus', 0)
    resting = _wars_at_rest(trackers)
    active_l3plus = max(0, theatres_at_l3plus - len(resting))       # raised by this week's news
    breached = posture.get('breached_count', 0)

    # Sort trackers by threat level descending (most-volatile first)
    sorted_theatres = sorted(
        trackers.items(),
        key=lambda kv: -kv[1].get('levels', {}).get('threat', 0),
    )

    # ════════ PARA 1: Posture + most-volatile theater dive ════════
    para1_parts = [f"**Middle East -- {today}**"]

    n_live = len(trackers)
    if theatres_at_l3plus >= 2:
        posture_sentence = (
            f"Regional posture at {posture_label} -- {theatres_at_l3plus} theaters "
            f"at standoff hardening or above, simultaneously, across {n_live} "
            f"live trackers."
        )
    elif peak_level >= 3:
        posture_sentence = (
            f"Regional posture at {posture_label} -- peak theatre at "
            f"{_ts_level(peak_level)} across {n_live} live trackers."
        )
    else:
        posture_sentence = (
            f"Regional posture at {posture_label} -- {n_live} live trackers, "
            f"highest theatre at {_ts_level(peak_level)}."
        )
    if breached >= 1:
        posture_sentence += f" {breached} red line{'s' if breached > 1 else ''} breached."

    para1_parts.append(posture_sentence)

    # Dive into top theater
    top_theatre, top_data = sorted_theatres[0]
    top_level = top_data.get('levels', {}).get('threat', 0)
    top_name = THEATRE_DISPLAY_NAMES.get(top_theatre, top_theatre.title())
    top_raw = top_data.get('raw', {}) or {}

    top_history = _read_history_snapshot(top_theatre, depth=3)
    top_direction = _compute_direction(top_level, top_history)
    top_factor = _extract_so_what_phrase(top_raw)
    top_vectors = _extract_active_vectors(top_raw, threshold=2)

    reasons = reasons or {}
    top_why = ((reasons.get(top_theatre) or {}).get('reason') or '').strip()
    if top_level >= 3:
        # v2.x -- state phrase leads, level rides along inside _ts_level().
        # Direction is appended only when there IS one, so we never emit a
        # dangling "( )" the way a naive always-open-paren would.
        dive = (("The highest level is in" if top_theatre in resting else "The most volatile theater is") + f" **{top_name}** -- "
                f"{_ts_level(top_level)}")
        if top_direction.get('phrase'):
            dive += f", {top_direction['phrase']}"
        if top_why:
            dive += f" -- {top_why}"
            top_vectors = []
        elif top_factor:
            dive += f" -- analytical read: {top_factor}."
        else:
            dive += "."
        if top_vectors:
            top_3 = top_vectors[:3]
            vec_phrases = [_ts_named(name, lvl) for name, lvl in top_3]
            dive += f" Active vectors: {', '.join(vec_phrases)}."
        para1_parts.append(dive)
    elif top_level >= 1:
        dive = f"Highest tracker is **{top_name}** -- {_ts_level(top_level)}"
        if top_direction.get('phrase'):
            dive += f" ({top_direction['phrase']})"
        if top_why:
            dive += f" -- {top_why}"
        elif top_factor:
            dive += f" -- {top_factor}."
        else:
            dive += "."
        para1_parts.append(dive)

    # Yemen regional chokepoint/strike read -- names the Bab el-Mandeb + Israel
    # action reads at regional altitude (recomputed from the action_reads bands).
    if top_theatre == 'yemen' and not top_why:
        _yclause = _yemen_action_clause(top_data.get('so_what'))
        if _yclause:
            para1_parts.append(_yclause)

    # ════════ PARA 2: Other elevated theaters + baselines ════════
    para2_parts = []
    other_elevated = [
        (t, d) for t, d in sorted_theatres[1:]
        if d.get('levels', {}).get('threat', 0) >= 2
    ]
    baseline_theatres = [
        t for t, d in sorted_theatres[1:]
        if d.get('levels', {}).get('threat', 0) < 2
    ]

    for theatre, data in other_elevated:
        level = data.get('levels', {}).get('threat', 0)
        name = THEATRE_DISPLAY_NAMES.get(theatre, theatre.title())
        raw = data.get('raw', {}) or {}
        history = _read_history_snapshot(theatre, depth=3)
        direction = _compute_direction(level, history)
        factor = _extract_so_what_phrase(raw)
        why = ((reasons.get(theatre) or {}).get('reason') or '').strip()

        sent = f"**{name}** -- {_ts_level(level)}"
        if direction.get('phrase'):
            sent += f" ({direction['phrase']})"
        if why:
            sent += f" -- {why}"
        elif factor:
            sent += f" -- {factor}."
        else:
            vecs = _extract_active_vectors(raw, threshold=2)
            if vecs:
                sent += f" -- {_ts_named(vecs[0][0], vecs[0][1])}."
            else:
                sent += "."
        if theatre == 'yemen' and not why:
            _yclause = _yemen_action_clause(data.get('so_what'))
            if _yclause:
                sent += f" {_yclause}"
        para2_parts.append(sent)

    if baseline_theatres:
        names = [THEATRE_DISPLAY_NAMES.get(t, t.title()) for t in baseline_theatres]
        if len(names) == 1:
            para2_parts.append(f"{names[0]} remains at baseline.")
        elif len(names) == 2:
            para2_parts.append(f"{names[0]} and {names[1]} remain at baseline.")
        else:
            para2_parts.append(f"{', '.join(names[:-1])}, and {names[-1]} remain at baseline.")

    # ════════ PARA 3: Cascade closer ════════
    # -- v1.7.0 (Jun 18 2026): US-Iran off-ramp into body para (estimative) --
    # Appends to para2_parts (assembled below), surfaced before the cascade closer.
    iran_offramp = _iran_offramp_sentence(trackers)
    if iran_offramp:
        para2_parts.append(iran_offramp)

    # Dec 27 2026: an attack from Iraq on a neighbor is a regional story, so the summary says
    # what it means beyond Iraq (iraq_launch.py). It adds words, never a level.
    launch = (((trackers.get('iraq') or {}).get('raw') or {}).get('level_hold') or {}).get('launch') or {}
    if launch.get('region'):
        border_story = '**Across the borders:** ' + launch['region']
    else:
        border_story = ''

    para3_parts = []
    if resting and not active_l3plus:
        para3_parts.append(
            "**Why this matters:** The wars in this region go on through a quiet week. "
            "A new attack can raise a level again within a day."
        )
    elif active_l3plus >= 3:
        para3_parts.append(
            f"**Why this matters:** {active_l3plus} theaters simultaneously at "
            f"standoff hardening or above in the "
            "Middle East is a structurally rare convergence. Concrete cascade risks "
            "across migration corridors, sanctions-evasion routes (oil/gold/wheat), and "
            "adversary-access vectors (Russia/China/Iran) are now active simultaneously."
        )
    elif active_l3plus == 2:
        para3_parts.append(
            "**Why this matters:** Two theaters simultaneously at standoff hardening "
            "or above create real migration and "
            "sanctions cascade risk. Monitor for adversary-axis amplification."
        )
    elif peak_level >= 4:
        para3_parts.append(
            "**Why this matters:** A single L4+ theater is the floor for cross-region cascade "
            "concerns -- particularly when red lines have been breached."
        )
    elif peak_level >= 3:
        para3_parts.append(
            "**Why this matters:** L3 pressure represents direct-threat language. "
            "Single-theater dynamics, but trajectory bears watching."
        )

    # Assemble paragraphs (separated by blank lines for frontend rendering)
    paragraphs = [' '.join(para1_parts)]
    if para2_parts:
        paragraphs.append(' '.join(para2_parts))
    if border_story:
        paragraphs.append(border_story)
    if para3_parts:
        paragraphs.append(' '.join(para3_parts))
    return '\n\n'.join(paragraphs)


# ============================================================
# TOP SIGNALS COLLECTOR
# ============================================================



def _write_bluf_prose(trackers, levels, scores, max_level,
                      theatres_at_l3plus, top_signals):
    """
    Write a single analyst-prose BLUF paragraph.
    Style: direct declarative sentences, no hedging, intelligence product voice.
    v2.0: Reads from normalized trackers (post-shim). Adds Oman/influence handling.
    """
    now_str = datetime.now(timezone.utc).strftime('%d %b %Y %H:%MZ')

    # v2.0: levels = {theatre: int} of THREAT level (not influence)
    l5_theatres  = [t for t, l in levels.items() if l >= 5]
    l4_theatres  = [t for t, l in levels.items() if l == 4]
    resting      = _wars_at_rest(trackers)
    l3_theatres  = [t for t, l in levels.items() if l == 3 and t not in resting]
    low_theatres = [t for t, l in levels.items() if l <= 1]

    parts = []

    # Opening posture sentence
    if l5_theatres and l4_theatres:
        active = ', '.join(t.upper() for t in l5_theatres)
        incident = ', '.join(t.upper() for t in l4_theatres)
        parts.append(
            f'ME BLUF ({now_str}): Regional posture is CRITICAL with {len(l5_theatres)+len(l4_theatres)} '
            f'theatres at L4+. Active conflict in {active}; incident-level in {incident}.'
        )
    elif l5_theatres:
        active = ', '.join(t.upper() for t in l5_theatres)
        parts.append(
            f'ME BLUF ({now_str}): Active conflict confirmed in {len(l5_theatres)} '
            f'theatre{"s" if len(l5_theatres) > 1 else ""} ({active}). '
            f'Regional posture ELEVATED.'
        )
    elif l4_theatres:
        incident = ', '.join(t.upper() for t in l4_theatres)
        parts.append(
            f'ME BLUF ({now_str}): Incident-level signals in {incident}. '
            f'Regional posture ELEVATED.'
        )
    elif l3_theatres:
        parts.append(
            f'ME BLUF ({now_str}): Direct threat signals in '
            f'{", ".join(t.upper() for t in l3_theatres)}. '
            f'Regional posture at WARNING level.'
        )
    elif resting:
        parts.append(f'ME BLUF ({now_str}): The highest level in the Middle East is L{max_level}.')
    else:
        parts.append(
            f'ME BLUF ({now_str}): All ME theatres below direct threat threshold. '
            f'Regional posture MONITORING.'
        )
    if resting:
        parts.append(_wars_line(resting))

    # Cross-theater coordination sentence (v2.0: from normalized data)
    coordination_theatres = []
    for t, data in trackers.items():
        for ct in data.get('crosstheater_coordination', []) or []:
            # Dec 24 2026: Iran's standing coordination line carries confidence
            # None (an assumption, not a detection). None >= 60 raised, and every
            # rebuild failed from 12:06 PM ET until this line was fixed.
            if (ct.get('confidence') or 0) >= 60:
                for theatre in ct.get('theaters', []):
                    if theatre not in coordination_theatres:
                        coordination_theatres.append(theatre)

    if len(coordination_theatres) >= 2:
        parts.append(
            f'Cross-theater coordination signals detected across '
            f'{", ".join(t.upper() for t in coordination_theatres[:3])} -- '
            f'watch for synchronized proxy operations.'
        )

    # Iran/ceasefire context (v2.0: read so_what from normalized shape)
    iran_data = trackers.get('iran', {}) or {}
    iran_so   = iran_data.get('so_what', {}) or {}
    raw_iran  = iran_data.get('raw', {}) or {}
    otp_count = raw_iran.get('otp_signal_count', raw_iran.get('otp_count', 0))
    if otp_count and otp_count >= 10:
        parts.append(
            f'Iran Operation True Promise signals at {otp_count} -- '
            f'axis-wide escalation posture active.'
        )

    # -- v1.7.0 (Jun 18 2026): US-Iran off-ramp (maturity-aware, estimative) --
    iran_offramp = _iran_offramp_sentence(trackers)
    if iran_offramp:
        parts.append(iran_offramp)

    # Lebanon/Hezbollah sentence if active
    leb_data  = trackers.get('lebanon', {}) or {}
    leb_level = levels.get('lebanon', 0)
    leb_so    = leb_data.get('so_what', {}) or {}
    # v2.6.5 (Dec 6 2026): when Lebanon is high because of its INTERNAL front,
    # say so. The old sentence read "Hezbollah at Incident (L4)" -- which a
    # reader takes to mean Hizballah vs Israel -- while the Blue Line was quiet
    # and the L4 came from Hizballah's street campaign against the state.
    _leb_raw    = leb_data.get('raw', {}) or {}
    _leb_interp = _leb_raw.get('interpretation', {}) or {}
    _leb_isc    = (_leb_interp.get('internal_scenario') or {}).get('band', '')
    _leb_cw     = (_leb_interp.get('civil_war_convergence') or {}).get('band', '')
    _leb_driver = _leb_raw.get('theatre_driver') or []
    _leb_internal = (leb_so.get('internal_front_driving')
                     or 'internal fracture' in _leb_driver
                     or _leb_isc in ('State paralysis', 'Armed confrontation'))
    # Dec 26 2026: when the southern front is L3 or higher, it is a driver too.
    _leb_south  = max(int(_leb_raw.get('rockets_level', 0) or 0), int(_leb_raw.get('ground_ops_level', 0) or 0))
    if leb_level >= 3 and _leb_south >= 3 and _leb_internal and _leb_isc and _leb_isc != 'Contained':
        parts.append(
            f'Lebanon at {_ts_level(leb_level)} with pressure on two fronts: the southern front reads L{_leb_south}, '
            f'and Hizballah\'s street campaign against the state reads {_leb_isc}'
            f'{(" with civil-war pressure " + _leb_cw) if _leb_cw in ("Elevated", "Acute", "Critical") else ""}'
            f' -- inside Lebanon, the shape of May 2008, not 1975.'
        )
    elif leb_level >= 3 and _leb_internal and _leb_isc and _leb_isc != 'Contained':
        parts.append(
            f'Lebanon at {_ts_level(leb_level)} on its INTERNAL front: Hizballah\'s street campaign against the '
            f'state reads {_leb_isc}'
            f'{(" with civil-war pressure " + _leb_cw) if _leb_cw in ("Elevated", "Acute", "Critical") else ""}'
            f' -- the shape of May 2008, not 1975; the Blue Line is not the driver.'
        )
    elif leb_level >= 4:
        iran_directing = leb_so.get('iran_directing', False)
        laf_gap        = leb_so.get('laf_enforcement_gap', False)
        parts.append(
            f'Hezbollah at {_ts_level(leb_level)}'
            f'{" under Iranian direction" if iran_directing else ""}'
            f'{"; LAF enforcement gap persists" if laf_gap else ""}.'
        )

    # Lebanon humanitarian crisis sentence — derived from top_signals injection upstream.
    # Phrasing pulls directly from the humanitarian signal so prose + signal stay consistent.
    leb_humanitarian = next(
        (s for s in top_signals if s.get('category') == 'humanitarian_lebanon'),
        None
    )
    if leb_humanitarian:
        parts.append(leb_humanitarian['short_text'] + '.')

    # Houthi silence if detected
    yemen_data    = trackers.get('yemen', {}) or {}
    raw_yemen     = yemen_data.get('raw', {}) or {}
    houthi_actor  = (raw_yemen.get('actors', {}) or {}).get('houthis', {}) or {}
    houthi_silent = houthi_actor.get('statement_count', 1) == 0
    if houthi_silent:
        parts.append(
            'Houthi/Ansar Allah anomalously silent -- '
            'operational security or patron (Iran) direction to stand down.'
        )

    # Syria on a quiet week: quiet is not the same as safe (Dec 26 2026)
    syria_data = trackers.get('syria', {}) or {}
    syria_so   = syria_data.get('so_what', {}) or {}
    if syria_so.get('iran_expelled') and levels.get('syria', 0) <= 1:
        parts.append(
            'Syria is one of the calmer fronts this week, but it is not a low risk: Suwayda, Israeli raids in '
            'the south, ISIS, Turkey, the Kurds and the Lebanon border can each start a wider conflict.'
        )

    # v2.0 NEW: Oman / influence sentence — stability anchor pattern
    oman_data = trackers.get('oman', {}) or {}
    if oman_data:
        oman_lvls       = oman_data.get('levels', {}) or {}
        oman_threat     = oman_lvls.get('threat', 0) or 0
        oman_influence  = oman_lvls.get('influence', 0) or 0
        oman_so         = oman_data.get('so_what', {}) or {}
        oman_scenario   = oman_so.get('scenario', '')

        if oman_influence >= 4:
            parts.append(
                f'Oman in active mediation posture '
                f'({_ts_level(oman_influence, pressure_type="diplomatic")} influence); '
                f'Muscat back-channel engaged — de-escalation lever available.'
            )
        elif oman_influence >= 3:
            parts.append(
                f'Oman influence vector elevated '
                f'({_ts_level(oman_influence, pressure_type="diplomatic")}); '
                f'mediation channels engaged.'
            )
        elif oman_threat >= 3:
            # Threat to Oman itself (Salalah/Duqm/succession) — escalatory, not stabilizing
            parts.append(
                f'Oman threat vector at {_ts_level(oman_threat)} '
                f'({oman_scenario or "external pressure"}); '
                f'stability anchor function compromised.'
            )

    # Closing risk sentence
    if max_level >= 4:
        parts.append(
            'Primary risk: ceasefire collapse triggering simultaneous multi-axis activation '
            'across Lebanon, Iraq, and Yemen vectors.'
        )
    elif l3_theatres:
        parts.append(
            'Primary risk: proxy escalation without direct state direction '
            'expanding conflict footprint.'
        )

    return ' '.join(parts)


# ============================================================
# MAIN BUILD FUNCTION
# ============================================================

# ── Approach B: structured blocks + multi-axis tagging (Jun 13 2026) ──
# ME already emits prose_v2 as a markdown string (\n\n paragraphs, **bold**
# markers). To share ONE front-end renderer platform-wide, we ALSO emit a
# bluf_v2 block array [{label,text}]. The markdown is preserved as bluf_v2_md.
_ME_REGIONAL_AXIS_SETS = {
    'kinetic_pressure': ['kinetic'], 'red_line_breached': ['kinetic'],
    'theatre_high': ['kinetic'], 'theatre_active': ['kinetic'],
    'dual_chokepoint': ['kinetic', 'economic'], 'strike_window': ['kinetic'],
    'nuclear_signaling': ['kinetic'], 'kinetic_threshold': ['kinetic'],
    'commodity': ['economic'], 'economic_stress': ['economic'],
    'oil': ['economic'], 'sanctions': ['economic', 'diplomatic'],
    # v2.x (Oct 3 2026) -- Palestinian financial access. WITHOUT this entry the
    # category falls through _me_axes_for_signal's keyword hints, which had no
    # finance vocabulary either, and lands on the 'kinetic' default -- filing a
    # banking and payroll crisis as a military one and feeding the wrong GPI
    # axis. An unmapped category does not fail loudly; it just goes to the
    # wrong place, which is why this list has to be edited whenever a tracker
    # starts emitting a new one.
    'financial_access_stress': ['economic'],
    # Oct 28 2026 -- Israeli government formation: a political/diplomatic read,
    # never kinetic. Explicit here as well as via the signal's pressure_type.
    'government_formation': ['diplomatic'],
    # Dec 23 2026 -- does Israel's sitting coalition hold (Eisenkot minority
    # government). Political, never kinetic.
    'coalition_durability': ['diplomatic'],
    'diplomatic_track_active': ['diplomatic'], 'diplomatic_active': ['diplomatic'],
    # v2.6.1 (Oct 31 2026) -- Iran tracker v1.8.0: whether a US-Iran ceasefire
    # holds, and which way the signs point. Diplomatic first; kinetic because the
    # question it answers is whether fighting resumes.
    'ceasefire_phase': ['diplomatic', 'kinetic'],
    'green_line_active': ['diplomatic'], 'mediation': ['diplomatic'],
    'ceasefire': ['diplomatic'], 'humanitarian': ['humanitarian'],
    'humanitarian_lebanon': ['humanitarian'], 'displacement': ['humanitarian'],
    'migration': ['humanitarian'], 'health_emergency': ['humanitarian'],
}
_ME_AXIS_KEYWORD_HINTS = [
    # v2.x (Oct 3 2026) -- finance vocabulary added as the safety net beneath
    # the explicit map above, so a NEW unmapped finance category lands on the
    # economic axis rather than defaulting to kinetic.
    ('economic', ['economic', 'oil', 'commodity', 'wheat', 'sanction', 'currency', 'gold', 'trade',
                  'financial', 'finance', 'banking', 'bank ', 'payroll', 'salaries', 'salary',
                  'clearance revenue', 'remittance', 'fiscal']),
    ('humanitarian', ['humanitarian', 'displace', 'refugee', 'migration', 'famine', 'idp', 'health']),
    ('diplomatic', ['diplomatic', 'ceasefire', 'mediation', 'negotiat', 'off-ramp', 'envoy', 'brokering']),
]

def _me_axes_for_signal(sig):
    sig = sig if isinstance(sig, dict) else {}
    pt = sig.get('pressure_type')
    cat = str(sig.get('category') or '').lower()
    if cat in _ME_REGIONAL_AXIS_SETS:
        axes = list(_ME_REGIONAL_AXIS_SETS[cat])
        if pt and pt in ('kinetic','economic','diplomatic','humanitarian') and pt not in axes:
            axes.insert(0, pt)
        return axes
    if pt and pt in ('kinetic','economic','diplomatic','humanitarian'):
        return [pt]
    blob = (cat + ' ' + str(sig.get('short_text') or '') + ' ' + str(sig.get('long_text') or '')).lower()
    for axis, kws in _ME_AXIS_KEYWORD_HINTS:
        if any(k in blob for k in kws):
            return [axis]
    return ['kinetic']

def _me_tag_signal_axes(signals):
    out = []
    for s in (signals or []):
        s2 = dict(s)
        axes = _me_axes_for_signal(s2)
        s2['axes'] = axes
        s2.setdefault('pressure_type', axes[0])
        out.append(s2)
    return out

def _me_prose_v2_to_blocks(md):
    """Parse the markdown prose_v2 string into {label,text} blocks.
    Para 1 starts '**Middle East -- date**' then posture + dive.
    Para 3 starts '**Why this matters:**'. Bold inline names stay inline."""
    if not md or not isinstance(md, str):
        return []
    paras = [p.strip() for p in md.split('\n\n') if p.strip()]
    blocks = []
    for i, para in enumerate(paras):
        # Header para: leading '**Middle East -- date**'
        import re as _re
        hm = _re.match(r'^\*\*([^*]+)\*\*\s*(.*)$', para, _re.S)
        if i == 0 and hm:
            header_label = hm.group(1).strip()       # 'Middle East -- date'
            rest = hm.group(2).strip()               # posture + dive sentences
            blocks.append({'label': header_label, 'text': ''})
            if rest:
                # First sentence is the posture line; rest is theatre dive.
                # Split at the first '. ' that ends the posture sentence.
                # The posture sentence begins 'Regional posture at ...'
                pm = _re.match(r'^(Regional posture[^.]*\.(?:\s+\d+\s+red line[^.]*\.)?)\s*([\s\S]*)$', rest)
                if pm:
                    posture_txt = pm.group(1).strip()
                    dive_txt = pm.group(2).strip()
                    if posture_txt.lower().startswith('regional posture'):
                        posture_txt = posture_txt[len('Regional posture'):].lstrip(' at').strip()
                        posture_txt = posture_txt[0].upper() + posture_txt[1:] if posture_txt else posture_txt
                    blocks.append({'label': 'Regional Posture', 'text': posture_txt})
                    if dive_txt:
                        blocks.append({'label': 'Theatre Reads', 'text': dive_txt})
                else:
                    blocks.append({'label': 'Regional Posture', 'text': rest})
            continue
        # 'Why this matters:' closer
        wm = _re.match(r'^\*\*Why this matters:\*\*\s*([\s\S]*)$', para)
        if wm:
            blocks.append({'label': 'Why This Matters', 'text': wm.group(1).strip()})
            continue
        bm = _re.match(r'^\*\*Across the borders:\*\*\s*([\s\S]*)$', para)
        if bm:
            blocks.append({'label': 'Across the Borders', 'text': bm.group(1).strip()})
            continue
        # Otherwise: other-elevated / baseline paragraph -> Theatre Reads (append)
        # strip stray ** markers for clean display
        clean = _re.sub(r'\*\*', '', para)
        blocks.append({'label': 'Theatre Reads', 'text': clean})
    return blocks


# ============================================================
# CONVERGENCE PANEL  (spoke & wheel -- TWO resident hubs)
# ============================================================
# The Middle East HOSTS two hubs. Iran runs the large wheel (Yemen, Lebanon,
# Iraq, Gaza proxies; Syria ruptured; Oman/Qatar mediation; Azerbaijan,
# Armenia, Saudi friction). Israel runs a smaller one (Iran/Lebanon/Yemen
# adversaries, Abraham-Accords normalisation track, the Azerbaijan axis, the
# Somaliland recognition wildcard).
#
# Both read INBOUND across every backend -- Azerbaijan and Armenia sit on
# Europe, Somalia on Africa -- because Upstash is shared.
#
# Meanwhile ME countries feed hubs that live ELSEWHERE: Syria's Turkey and
# Russia touches, and eventually China/BRI. Those EMANATE out and belong to
# the global read.
#
# NOT modelled here: IMEC vs BRI. Corridor competition is a route-and-chokepoint
# contest, not a hub radiating to spokes -- forcing it into this panel would
# misrepresent both. It needs its own component.
# v2.6.4 Dec 5 2026: Hizballah joins as a SUB-HUB of Iran (spoke_wheel_reader
# v1.7.0). It sits on the Iran wheel as a link and runs its own rim (Lebanon,
# the Tri-Border Area, Venezuela). Read here so the Iran -> Hizballah link is
# drawn in the same call; never double-counted (the reader collapses a sub-hub
# into its parent on any shared country).
RESIDENT_HUBS = ['iran', 'israel', 'hizballah']


def _build_convergence_panel():
    """Bidirectional wheel read for the ME payload. Never raises."""
    if not _WHEEL_READER:
        return None
    try:
        return _build_wheel_panel(
            resident_hubs=RESIDENT_HUBS,
            local_countries=list(TRACKER_KEYS.keys()),
            region='middle_east',
        )
    except Exception as e:
        print(f"[ME BLUF] Convergence panel failed (non-fatal): {str(e)[:140]}")
        return None


# ── v-SWR (Nov 5 2026): SERVE OLD, REFRESH BEHIND ───────────────────────
# Before: once the cache expired, the NEXT VISITOR paid for the rebuild (page
# stuck on LOADING; the GPI's 20s fetch could give up and mark the region
# UNAVAILABLE). Now the last BLUF is kept 48h; a visitor always gets it at once,
# a stale one triggers ONE background rebuild, and a timer rebuilds every 2h.
# ?force=true still rebuilds while you wait (never calls Claude).
import threading as _swr_threading
import time as _swr_time
BLUF_KEEP_TTL = 48 * 3600
BLUF_TIMER_SEC = 2 * 3600
AFTER_RESTART_SEC = 25 * 60       # Europe's last scan ends about 23 minutes after a restart
_swr_lock = _swr_threading.Lock()
_swr_timer = {'v': False}


def _rebuild_in_background():
    if not _swr_lock.acquire(blocking=False):
        return
    def run():
        try:
            _build_fresh_impl(force=True)
        except Exception as e:
            print('[ME BLUF] background rebuild failed: %s' % str(e)[:120])
        finally:
            _swr_lock.release()
    _swr_threading.Thread(target=run, daemon=True).start()


def _start_timer():
    if _swr_timer['v']:
        return
    _swr_timer['v'] = True
    def loop():
        # Dec 27 2026: the first summary after a restart reads scans that are not in yet. It
        # is built again once the last tracker has scanned, not two hours later.
        first = True
        _swr_time.sleep(90)
        # Dec 19 2026 -- the 2h timer runs on one instance (instance_lock
        # leader). Both instances still serve the BLUF from Redis, and a
        # visitor who finds it stale still triggers a rebuild on either one.
        try:
            from instance_lock import my_turn as _my_turn
        except ImportError:
            _my_turn = lambda job: True   # no lock module: run (fail-open)
        while True:
            if not _my_turn('me_bluf_timer'):
                continue
            _rebuild_in_background()
            _swr_time.sleep(AFTER_RESTART_SEC if first else BLUF_TIMER_SEC)
            first = False
    _swr_threading.Thread(target=loop, daemon=True).start()
    print('[ME BLUF] background rebuild every %dh' % (BLUF_TIMER_SEC // 3600))
    try:                                  # Dec 28 2026: a corrected humanitarian figure
        import health_line_refresh
        health_line_refresh.start('ME BLUF', read_hum=lambda: _redis_get(_HUM_CACHE_KEY),
                                  read_summary=lambda: _redis_get(BLUF_CACHE_KEY),
                                  patch=_patch_humanitarian_rows,
                                  save=lambda summary: _redis_set(BLUF_CACHE_KEY, summary, ttl=BLUF_KEEP_TTL))
    except ImportError:
        pass
    try:                                  # Dec 28 2026: and after a scan that moved a level
        import summary_refresh
        summary_refresh.start('ME BLUF', lambda: _redis_get(BLUF_CACHE_KEY), _rebuild_in_background)
    except ImportError:
        pass


def build_regional_bluf(force=False):
    """A visitor never waits for a rebuild (Nov 5 2026)."""
    if force:
        with _swr_lock:
            return _build_fresh_impl(force=True)
    cached = _redis_get(BLUF_CACHE_KEY)
    if cached and cached.get('generated_at') and cached.get('success', True) is not False:
        try:
            age = (datetime.now(timezone.utc) -
                   datetime.fromisoformat(cached['generated_at'])).total_seconds()
        except Exception:
            age = None
        due = cached.get('refresh_after_sec') or BLUF_CACHE_TTL
        cached['from_cache'] = True
        cached['age_minutes'] = round(age / 60) if age is not None else None
        if age is None or age >= due:
            _rebuild_in_background()
            cached['refreshing'] = True
        return cached
    with _swr_lock:
        return _build_fresh_impl(force=True)


def _level_reasons(trackers):
    """{theatre: reason} -- why each country is at the level this summary shows,
    in plain words (level_reasons.py, Dec 24 2026). Reads only the saved
    tracker results. Never raises; a missing reason leaves the old wording."""
    try:
        import level_reasons
        entries = {t: (d.get('raw') or {}, (d.get('levels') or {}).get('threat', 0),
                       THEATRE_DISPLAY_NAMES.get(t)) for t, d in (trackers or {}).items()}
        out = {t: r for t, r in level_reasons.build_region(entries).items() if r}
        # Dec 27 2026: a hold file (iraq_hold.py) knows the event that sets the level.
        for t, r in out.items():
            held = (entries[t][0] or {}).get('level_hold')
            top = (held.get('events') or [None])[0] if isinstance(held, dict) else None
            if not top or r.get('basis') == 'scan_health' or held.get('floor') != entries[t][1]:
                continue
            say, item = str(top.get('say') or ''), top.get('item') or {}
            if t == 'iraq':                      # Dec 28 2026: "a foreign strike" hid who struck
                import iraq_hold
                say = iraq_hold.with_striker(say, item.get('title'))
            r['reason'] = '%s, and %s. %s' % (say[:1].upper() + say[1:], top.get('reported') or '%d outlets report it' % (top.get('outlets') or 2), held.get('line') or '')
            r.update(headline=item.get('title', ''), outlet=item.get('outlet', ''), basis='event',
                     source='Source: \u201c%s\u201d (%s).' % (str(item.get('title') or '').rstrip('.'), item.get('outlet', '')),
                     url=item['url'] if str(item.get('url', '')).startswith('https://') and 'news.google.com' not in item['url'] else '')
            r['text'] = ' '.join(x for x in (r.get('lead'), r['reason'], r['source']) if x)
        # Dec 28 2026: a country at war rests at L3 (war_floor.py). Then the war is the reason, not the week's top story.
        try:
            import war_floor
            out = {t: war_floor.on_reason(r, entries[t][0], entries[t][1]) for t, r in out.items()}
            import act_watch                    # an act that sets the level is the reason (act_watch.py)
            out = {t: act_watch.on_reason(r, entries[t][0], entries[t][1]) for t, r in out.items()}
        except Exception as _wf_err:
            print(f"[ME BLUF] war line skipped: {str(_wf_err)[:80]}")
        return out
    except Exception as e:
        print(f"[ME BLUF] level reasons unavailable: {str(e)[:160]}")
        return {}


def _build_fresh_impl(force=False):
    """
    Build the ME regional BLUF. Reads every tracker cache, synthesizes,
    caches result in Redis. Returns dict.
    v2.0: Uses normalized tracker shape, emits dual-axis-aware output, top-5 signals.
    """
    if not force:
        cached = _redis_get(BLUF_CACHE_KEY)
        if cached and cached.get('generated_at'):
            try:
                age = (datetime.now(timezone.utc) -
                       datetime.fromisoformat(cached['generated_at'])).total_seconds()
                if age < BLUF_CACHE_TTL:
                    cached['from_cache'] = True
                    return cached
            except Exception:
                pass

    print('[ME BLUF v2.0] Building regional BLUF from every tracker cache...')
    trackers, trackers_missing, trackers_stale = _read_all_trackers()  # Already normalized post-shim

    if not trackers:
        return {
            'success': False,
            'error':   'No tracker data available',
            'bluf':    'BLUF unavailable -- no tracker caches loaded.',
            'signals': [],
        }

    # Pull threat levels and scores from normalized shape
    # (Influence levels live in theatre_summary; not used as primary level)
    levels = {t: d['levels']['threat'] for t, d in trackers.items()}
    scores = {t: d['score']            for t, d in trackers.items()}

    max_level          = max(levels.values()) if levels else 0
    avg_score          = round(sum(scores.values()) / len(scores), 1) if scores else 0
    theatres_at_l3plus = sum(1 for l in levels.values() if l >= 3)
    theatres_live      = len(trackers)

    _resting = _wars_at_rest(trackers)
    posture_label, posture_color = _build_posture_label(max_level, theatres_at_l3plus - len(_resting))
    if max_level == 3 and theatres_at_l3plus == len(_resting):
        posture_label = 'ELEVATED -- WARS GO ON, NO NEW MAJOR ACT'

    # Extract top 5 signals (was 3)
    top_signals = _extract_key_signals(trackers)

    # Inject Lebanon humanitarian signal (see _build_lebanon_humanitarian_signal).
    # Function returns None if data is missing or below salience threshold.
    humanitarian_sig = _build_lebanon_humanitarian_signal(force=force)
    if humanitarian_sig:
        # Insert at top — humanitarian crisis at this scale leads the analyst-prose BLUF.
        # If we already have N signals, this becomes N+1 — global sort handles it.
        top_signals = [humanitarian_sig] + top_signals
        # Re-sort by priority (humanitarian sig at priority 12 → leads naturally)
        top_signals.sort(key=lambda x: x.get('priority', 0), reverse=True)
        print(f'[ME BLUF] Lebanon humanitarian signal injected: {humanitarian_sig["short_text"][:60]}...')

    # Sep 20 2026: every OTHER country the humanitarian detector covers, read
    # from humanitarian_convergence:bluf:latest. Until today this file emitted
    # exactly one humanitarian category (Lebanon's), so exactly one humanitarian
    # convergence could ever fire -- and the GPI said the same thing every cycle.
    try:
        _hum_country_sigs = _build_humanitarian_country_signals()
    except Exception as _e:
        print(f'[ME BLUF] humanitarian country signals failed (non-fatal): {str(_e)[:140]}')
        _hum_country_sigs = []
    if _hum_country_sigs:
        top_signals = _hum_country_sigs + top_signals
        top_signals.sort(key=lambda x: x.get('priority', 0), reverse=True)

    # v2.3.0: keep full signal pool separate from capped top_signals.
    # `all_signals` retains every BLUF-level signal for downstream axis aggregation
    # (GPI's diplomatic + humanitarian axis cards need the full pool, not top 5).
    # `top_signals_capped` is the trimmed display version used for prose synthesis.
    all_signals = list(top_signals)                          # full pool — preserved
    all_signals = _me_tag_signal_axes(all_signals)           # Jun 13 2026: multi-axis pills
    top_signals_capped = top_signals[:TOP_SIGNALS_COUNT]      # capped for prose

    # Write BLUF prose using capped top_signals (prose has limited word count)
    bluf_prose = _write_bluf_prose(
        trackers, levels, scores,
        max_level, theatres_at_l3plus, top_signals_capped
    )

    # Dec 24 2026: why each country is at its level, in plain words. The map
    # panel and the country cards read theatre_summary[t]['level_reason'].
    level_reasons_by_theatre = _level_reasons(trackers)

    # v2.0: Per-theatre summary (now includes BOTH axis levels for dual-axis trackers)
    theatre_summary = {}
    for t, data in trackers.items():
        lvls         = data.get('levels', {}) or {}
        threat_lvl   = lvls.get('threat', 0)
        infl_lvl     = lvls.get('influence')
        green_lvl    = lvls.get('green')
        dom_axis     = lvls.get('dominant_axis', 'threat')
        dom_level    = lvls.get('dominant_level', threat_lvl)
        theatre_summary[t] = {
            'level':            threat_lvl,                                  # back-compat: legacy single-axis
            'label':            ESCALATION_LABELS.get(threat_lvl, 'Unknown'),
            'color':            ESCALATION_COLORS.get(threat_lvl, '#6b7280'),
            'score':            scores[t],
            'flag':             data.get('flag', THEATRE_FLAGS.get(t, '')),
            'timestamp':        data.get('scanned_at', ''),
            # v2.x Jul 25 2026 -- lets the hub page render a tracker banner
            # WITHOUT calling that tracker's own /summary endpoint. Newly
            # shipped trackers often don't expose one yet (Oman), which is how
            # they end up invisible or blank on the regional page.
            'display':          THEATRE_DISPLAY_NAMES.get(t, t.replace('_', ' ').title()),
            'article_count':    _extract_article_count(data.get('raw', {}) or {}),
            'vector_levels':    _extract_vector_levels(data.get('raw', {}) or {}),
            # Oman and the Gulf trio publish their own headline wording; use it
            # when present so the hub does not fall back to a bare '---'.
            'tracker_label':    _extract_display_label(data.get('raw', {}) or {}),
            'level_reason':     level_reasons_by_theatre.get(t),
            # v2.0 NEW dual-axis fields:
            'threat_level':     threat_lvl,
            'influence_level':  infl_lvl,
            'green_level':      green_lvl,
            'dominant_axis':    dom_axis,
            'dominant_level':   dom_level,
            'is_dual_axis':     infl_lvl is not None,
            'influence_label':  INFLUENCE_LABELS.get(infl_lvl, '') if infl_lvl is not None else None,
            'influence_color':  INFLUENCE_COLORS.get(infl_lvl, '#6b7280') if infl_lvl is not None else None,
        }

    # ── v2.1.0 (May 22 2026): Build prose_v2 — markdown-bolded 3-paragraph synthesis ──
    # Mirrors WHA pattern: dual-emit legacy `bluf` + new `bluf_v2`.
    # Frontend prefers bluf_v2 when present, falls back to bluf for compat.
    try:
        posture_for_v2 = {
            'label':              posture_label,
            'peak_level':         max_level,
            'theatres_at_l3plus': theatres_at_l3plus,
            'breached_count':     sum(1 for l in levels.values() if l >= 4),
            'region':             'me',
        }
        bluf_v2_md = _build_bluf_prose_v2(posture_for_v2, trackers, reasons=level_reasons_by_theatre)
        bluf_v2 = _me_prose_v2_to_blocks(bluf_v2_md)   # approach B blocks
    except Exception as e:
        print(f"[ME BLUF] prose_v2 build error: {str(e)[:200]}")
        bluf_v2_md = None
        bluf_v2 = []   # Graceful degrade — legacy bluf still works

    result = {
        'success':           True,
        'from_cache':        False,
        'bluf':              bluf_prose,
        'bluf_v2':           bluf_v2,                 # Jun 13 2026: {label,text} block array (approach B)
        'bluf_v2_md':        bluf_v2_md,              # v2.1.0: original markdown-bolded prose (preserved)
        'signals':           all_signals,             # v2.3.0: FULL signal pool — for GPI axis aggregation
        'top_signals':       top_signals_capped,      # v2.3.0: capped — for display + prose synthesis
        'posture_label':     posture_label,
        'posture_color':     posture_color,
        'max_level':         max_level,
        'avg_score':         avg_score,
        'theatres_at_l3plus':theatres_at_l3plus,
        'theatres_live':     theatres_live,
        'trackers_stale':    trackers_stale,    # B: served from last-known-good
        'trackers_missing':  trackers_missing,  # B: no live AND no last-known-good
        'picture_complete':  (len(trackers_missing) == 0),
        'convergence_panel': _build_convergence_panel(),
        'theatre_summary':   theatre_summary,
        'generated_at':      datetime.now(timezone.utc).isoformat(),
        'version':           BLUF_VERSION,  # Oct 28 2026: one constant (was a stale '2.2.0' literal)
        'region':            'middle_east',  # v2.0: GPI-readable
        'top_signals_count': len(top_signals_capped),
        # Dec 28 2026: the corrections already in the rows this build read (health_line_refresh).
        'health_corrections_seen': [c.get('id') for c in ((_redis_get(_HUM_CACHE_KEY) or {}).get('toll_corrections') or [])
                                    if isinstance(c, dict)],
    }

    _bluf_ttl = BLUF_INCOMPLETE_TTL if (trackers_missing or trackers_stale) else BLUF_CACHE_TTL
    result['refresh_after_sec'] = _bluf_ttl
    _redis_set(BLUF_CACHE_KEY, result, ttl=BLUF_KEEP_TTL)
    # v2.2.0: durable last-known-good so an expired working cache still has an
    # honest copy to serve instantly while a rebuild runs behind the request.
    _redis_set(BLUF_SELF_LASTGOOD_KEY, result, ttl=BLUF_LASTGOOD_TTL)
    print(f'[ME BLUF] Built: posture={posture_label}, max_level={max_level}, '
          f'avg_score={avg_score}, signals={len(top_signals_capped)}')
    return result


# ============================================================
# ROUTE REGISTRATION
# ============================================================

def register_me_bluf_routes(app):
    """Register BLUF endpoint on ME Flask app."""
    from flask import jsonify, request as flask_request
    _start_timer()

    @app.route('/api/rhetoric/me/bluf', methods=['GET'])
    def me_regional_bluf():
        """Serve-fast / refresh-behind (v2.2.0).

        A consumer never waits on a rebuild. Order of preference:
          1. ?force=true          -> block and rebuild (analyst wants fresh)
          2. fresh cache          -> serve it
          3. stale cache/lastgood -> serve immediately, rebuild in background
          4. genuine cold start   -> block (nothing honest to serve yet)

        Why: this endpoint's build makes outbound HTTP calls, so it could
        previously block long enough for the GPI (8s budget) to abandon it and
        drop the entire Middle East from the global picture.
        """
        force = flask_request.args.get('force', 'false').lower() == 'true'
        if force:
            return jsonify(build_regional_bluf(force=True))

        # 2) fresh working cache
        cached = _redis_get(BLUF_CACHE_KEY)
        if cached and cached.get('generated_at'):
            try:
                age = (datetime.now(timezone.utc) -
                       datetime.fromisoformat(cached['generated_at'])).total_seconds()
                if age < BLUF_CACHE_TTL:
                    cached['from_cache'] = True
                    return jsonify(cached)
            except Exception:
                pass

        # 3) stale but present -> serve NOW, refresh behind the request
        stale = cached or _redis_get(BLUF_SELF_LASTGOOD_KEY)
        if stale and stale.get('generated_at'):
            refreshing = _kick_background_rebuild()
            stale['from_cache'] = True
            stale['stale'] = True                 # absence-honest: say it's stale
            stale['refreshing'] = bool(refreshing)
            print(f'[ME BLUF] Served stale copy instantly '
                  f'(background refresh {"started" if refreshing else "already running"})')
            return jsonify(stale)

        # 4) genuine cold start -- nothing cached, must build
        print('[ME BLUF] Cold start -- no cache available, building synchronously')
        return jsonify(build_regional_bluf(force=False))

    @app.route('/debug/me-bluf-version', methods=['GET'])
    def me_bluf_version():
        """
        Diagnostic endpoint — returns version info from the live deployed code.
        If you can hit this URL and see the v2.1.0 marker, new code is running.
        If you get 404, the new code isn't deployed.
        """
        # Probe what functions exist in the current module
        existing_functions = []
        for fn_name in (
            '_fetch_lebanon_humanitarian',
            '_fetch_commodity_pressure',
            '_apply_convergence_enrichments',
            '_build_lebanon_humanitarian_signal',
        ):
            if fn_name in globals():
                existing_functions.append(fn_name)

        # Probe convergence registry availability
        try:
            from convergence_registry import CONVERGENCE_REGISTRY
            registry_available = True
            registry_count = len(CONVERGENCE_REGISTRY)
            registry_ids = [e['id'] for e in CONVERGENCE_REGISTRY]
        except ImportError:
            registry_available = False
            registry_count = 0
            registry_ids = []

        return jsonify({
            'deploy_marker':         'v2.1.0',
            'expected_new_functions': [
                '_fetch_lebanon_humanitarian',
                '_fetch_commodity_pressure',
                '_apply_convergence_enrichments',
                '_build_lebanon_humanitarian_signal',
            ],
            'actual_existing_functions': existing_functions,
            'all_functions_present':  len(existing_functions) == 4,
            'convergence_registry_available': registry_available,
            'convergence_registry_count':     registry_count,
            'convergence_registry_ids':       registry_ids,
        })

    print('[ME BLUF] Routes registered: /api/rhetoric/me/bluf, /debug/me-bluf-version')


# ============================================================
# STANDALONE TEST
# ============================================================
if __name__ == '__main__':
    print("ME Regional BLUF Engine -- standalone test")
    print("(Requires Redis env vars to actually read tracker caches)")
    print()

    # Simulate what the output looks like with mock data
    mock_result = {
        'bluf': (
            'ME BLUF (08 Apr 2026 00:00Z): Regional posture is CRITICAL with 3 theatres at L4+. '
            'Active conflict in ISRAEL, IRAN, LEBANON; incident-level in IRAQ. '
            'Cross-theater coordination signals detected across LEBANON, IRAQ, YEMEN -- '
            'watch for synchronized proxy operations. '
            'Iran Operation True Promise signals at 46 -- axis-wide escalation posture active. '
            'Hezbollah operating at L5 under Iranian direction; LAF enforcement gap persists. '
            'Houthi/Ansar Allah anomalously silent -- operational security or patron direction to stand down. '
            'Syria transition holding; Iran expelled and corridor severed. '
            'Primary risk: ceasefire collapse triggering simultaneous multi-axis activation '
            'across Lebanon, Iraq, and Yemen vectors.'
        ),
        'signals': [
            {
                'icon': '🔴', 'color': '#dc2626',
                'text': '🇮🇱 ISRAEL at L5 Active Conflict',
            },
            {
                'icon': '🔗', 'color': '#7c3aed',
                'text': 'CROSS-THEATER: Simultaneous elevation across LEBANON, IRAQ, YEMEN (90% confidence)',
            },
            {
                'icon': '🔇', 'color': '#f59e0b',
                'text': '🇾🇪 YEMEN: Ansar Allah (Houthis) SILENT -- possible operational security',
            },
        ],
        'posture_label': 'ELEVATED -- INCIDENT LEVEL',
        'posture_color': '#ef4444',
        'max_level': 5,
        'avg_score': 56.8,
        'theatres_at_l3plus': 4,
        'theatres_live': 6,
    }

    print('BLUF:')
    print(mock_result['bluf'])
    print()
    print('TOP SIGNALS:')
    for s in mock_result['signals']:
        print(f'  {s["icon"]} {s["text"][:100]}')
    print()
    print(f'POSTURE: {mock_result["posture_label"]} | MAX L{mock_result["max_level"]} | AVG {mock_result["avg_score"]}')


# ════════════════════════════════════════════════════════════════════
# DEPLOY MARKER (see the note beside BLUF_VERSION at the top of this file).
# Fires last so it can report what actually imported, not what we hoped did.
# ════════════════════════════════════════════════════════════════════
print(f'[ME BLUF DEPLOY MARKER v{BLUF_VERSION}] Module loaded — Lebanon '
      f'humanitarian + generic country humanitarian emitters + convergence '
      f'registry active (country_ids={_CANON_AVAILABLE})')
