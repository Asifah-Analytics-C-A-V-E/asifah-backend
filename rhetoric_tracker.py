"""
Asifah Analytics — Lebanon Rhetoric & Escalation Tracker v2.4.1
March 2026 · v2.1.0 Dec 5 2026 · v2.4.0 Dec 24 2026 · v2.4.1 Dec 26 2026

v2.4.1 (Dec 26 2026) -- Rachel's rule: "IDF strikes on Hizballah would bring it to
L4, but ongoing presence keeps it at L3." An Israeli strike on a Hizballah
target is now L4 (from L3), by the usual fresh-news and two-outlet rule.
Israeli presence stays L3. A strike that names no Hizballah target stays L3.

v2.4.0 (Dec 24 2026) -- why Lebanon swung between L2 and L5 (Dec 18-24):
  - THE SHARED SCORING RULE (evidence_rules.py, as Iraq/Oman in PR #73): only
    this week's news sets a level; whole words, read from the headline without
    the publisher plus the description; L3+ needs two real outlets (every GDELT
    article had counted as ONE outlet, "GDELT (eng)"); an L3+ phrase counts only
    when the headline names Lebanon, and an L4+ phrase must be in the headline.
  - UNDOF AND THE GOLAN ARE SYRIA. The L5 days were the days the UNIFIL/UN actor
    read "Four Nepalese peacekeepers killed after Israeli military strikes UN
    position in the Golan" (UN News, Dec 16) as Lebanon news. A Golan/UNDOF story
    now scores L1 at most here; "peacekeepers killed" needs the peacekeepers
    placed in Lebanon. 'lebanon war' (the war's name) moved from L5 to L2.
  - REAL STRIKES COUNT: kinetic_event() reads the headline for the event itself.
    Israeli strike in Lebanon L3; on Beirut, or 10+ killed, L4; Hizballah attack
    on Israel L4; a barrage L5. Before, "Israel says launched new strikes on
    Hezbollah's 'weapons site' in east Bekaa" scored L1.
  - Israeli PRESENCE phrases moved from L5 to L3 (the standing condition, not an
    event); withdrawal phrases removed from ground operations.
  - STEADINESS: this week's L3+ outlet evidence is kept in Redis (7-day expiry),
    so one outlet leaving the feed between scans no longer moves the level.
  - THE LEVEL LINE names the news that sets the level (Minto order, ASD-STE100),
    not the hottest actor's first article (on Dec 24, an Iranian commander).

v2.1.0 (Dec 5 2026) -- the week Hizballah supporters fought the army in Beirut:
  - TWO-OUTLET RULE for every vector and actor at L3+. One Telegram post
    ("point of no return", about protest arrests) had set cross-border AND the
    government actor to L4.
  - RECENCY GATE: articles past the 45-day horizon are dropped before counting
    (year-old Al-Manar evergreen pages were the Hezbollah Military top evidence).
  - Internal-fracture vocabulary for the state-vs-Hizballah street fight
    (clash with army, soldiers wounded, day of rage, Molotov, "cut off the hand").
  - INTERNAL_LAYERS: which KIND of internal pressure (street vs armed vs paralysis
    vs Shia split vs restraint vs Iranian mediation), counted in distinct outlets.
  - Internal fracture now counts toward theatre_level; theatre_driver names it.
  - Football pages kept out of the framework pool.

Re-architected to match Yemen gold standard (v2.0.0):
  - Multi-vector threat scoring (Ground Ops, Rockets, Ceasefire/Diplomacy, Cross-border)
  - Delta calculation vs prior scan history
  - Specificity scoring (0-10) — named targets, time-bounded language, operational framing
  - Actor baselines in Redis (exponential moving average)
  - Silence anomaly detection (Redis-backed, not static)
  - Cross-theater coordination fingerprints (shared Redis key with Yemen/Iraq/Syria)
  - Conditional threat parsing ("if X then Y" tripwire language)
  - Syria border buildup vector under Ground Operations
  - France + Cyprus tracked under Ceasefire/Diplomacy

ACTORS:
  - Hezbollah (Political)
  - Hezbollah (Military)
  - Iran (re: Lebanon)
  - Israel (re: Lebanon)
  - Lebanese Government
  - UNIFIL
  - France (diplomatic actor)
  - Cyprus (diplomatic host)
  - Syria (border buildup watch)

THREAT VECTORS:
  1. GROUND OPERATIONS — IDF incursions, UNIFIL incidents, Syria border buildup
  2. ROCKETS / MISSILES — Hezbollah fire into Israel, IDF strikes Lebanon
  3. CEASEFIRE / DIPLOMACY — 1701 compliance, France/Cyprus talks, negotiations
  4. CROSS-BORDER ESCALATION — Catch-all for escalatory cross-border signals

CACHING:
  - Upstash Redis (REST API) — same instance as all other backends
  - 12-hour scan cycle (background thread)
  - Endpoint serves cached data, never blocks on scan
  - History: rhetoric:lebanon:history (lpush pattern, 120-entry rolling)
  - Baselines: rhetoric_baseline:lebanon (30-day TTL)
  - Cross-theater: rhetoric:crosstheater:fingerprints (shared with Yemen/Iraq/Syria)

ENDPOINTS:
  - /api/rhetoric/lebanon — full analysis
  - /api/rhetoric/lebanon/summary — compact for card/index integration
  - /api/rhetoric/lebanon/strikes — strikes and explosions by area and day (the map card)
  - /api/rhetoric/lebanon/trends — historical trend data
  - /api/rhetoric/lebanon/history — rolling history for chart rendering

CHANGELOG:
  v2.0.0 (2026-03-20):
    - Full re-architecture to Yemen gold standard
    - Added 4 threat vectors replacing single escalation score
    - Added delta, specificity, baselines, silence detection, cross-theater
    - Added Syria border buildup under Ground Operations
    - Added France and Cyprus as diplomatic actors
    - Unified Redis key pattern with other trackers
  v1.1.0 (2026-02-26):
    - Broadened actor keywords, added GDELT retry, silence alert fixes

COPYRIGHT © 2025-2026 Asifah Analytics. All rights reserved.
"""
print("[Rhetoric Tracker] Module loading...")

# ========================================
# IMPORTS
# ========================================
import requests
try:
    import direct_feeds                 # Dec 27 2026: outlets' own feeds, read only when Google refuses a search
except Exception:
    direct_feeds = None

# Oct 18 2026: GDELT goes ONLY through the shared gateway (v2.4.x): one
# platform-wide clock (1 request / 5.5s), a shared 15-min stand-down after
# any 429, a call budget and a shared Upstash cache. NO direct fallback: a
# direct call during a stand-down re-arms GDELT's IP block for every module.
try:
    from gdelt_gateway import gdelt_fetch_probed as _gw_fetch_probed
    _GDELT_GATEWAY = True
except ImportError:
    _gw_fetch_probed = None
    _GDELT_GATEWAY = False
    print('[Lebanon Rhetoric] gdelt_gateway unavailable -- GDELT disabled this process (no direct fallback, by design)')
try:
    from gdelt_trickle import register_queries as _trickle_register
except ImportError:
    _trickle_register = None
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
import re
import json
import time
import os
import threading
from collections import defaultdict

# Signal interpreter -- So What, Red Lines, Historical Patterns + canonical top_signals
try:
    from lebanon_signal_interpreter import (
        interpret_signals as lebanon_interpret_signals,
        build_top_signals as lebanon_build_top_signals,
    )
    INTERPRETER_AVAILABLE = True
    print("[Lebanon Rhetoric] Signal interpreter loaded (incl. build_top_signals v2.0)")
except Exception as e:
    import traceback as _tb
    INTERPRETER_AVAILABLE = False
    lebanon_build_top_signals = None
    print(f"[Lebanon Rhetoric] Warning: Signal interpreter not available: {e}")
    _tb.print_exc()

# Telegram signal source
try:
    from telegram_signals import fetch_telegram_signals
    TELEGRAM_AVAILABLE = True
    print("[Rhetoric Tracker] ✅ Telegram signals available")
except ImportError:
    TELEGRAM_AVAILABLE = False
    print("[Rhetoric Tracker] ⚠️ Telegram signals not available")

# ========================================
# CONFIGURATION
# ========================================

NEWSAPI_KEY = os.environ.get('NEWSAPI_KEY')
GDELT_BASE_URL = "https://api.gdeltproject.org/api/v2/doc/doc"

# Upstash Redis — REST API pattern (matches Yemen/Iraq/Syria)
UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')

# Legacy redis-py fallback (kept for backward compat)
REDIS_URL = os.environ.get('REDIS_URL', os.environ.get('REDIS_TOKEN', None))

# Cache keys — unified pattern
RHETORIC_CACHE_KEY    = 'rhetoric:lebanon:latest'
RHETORIC_HISTORY_KEY  = 'rhetoric:lebanon:history'       # lpush rolling list (120 entries)
RHETORIC_LEGACY_HISTORY_KEY = 'rhetoric:lebanon:history:intraday'  # old key, kept for compat
BASELINE_KEY          = 'rhetoric_baseline:lebanon'
BASELINE_SCHEMA       = 'share-v2.1.1'   # v2.1.1: share-based baselines
SILENCE_MIN_CORPUS    = 60               # under this, feeds are thin: unread, not quiet
CROSSTHEATER_KEY      = 'rhetoric:crosstheater:fingerprints'  # shared with Yemen/Iraq/Syria

# ════════════════════════════════════════════════════════════════════
# SUPPLY EXPOSURE (Oct 4 2026) -- the corridor read, in-process
# ════════════════════════════════════════════════════════════════════
# corridor_dependence lives on THIS backend, so this is a direct import, not
# an HTTP call. Soft, like every optional module on the platform: no module,
# no slice, no behaviour change.
#
# WHY THIS TRACKER AND NOT A NEW ONE: a corridor is an EDGE -- a Black Sea
# closure happens BETWEEN countries, not in one -- while every consumer on
# this backend is NODE-shaped. corridor_dependence already does that
# translation (corridor state x dependence share -> a per-country reading).
# This slice is just the node end of the wire, emitted where the ME theaters
# already look: the shared cross-theater dict.
#
# WHAT IT IS NOT: this NEVER touches theatre_escalation_level, rhetoric_score,
# or any actor level. Lebanon's actors are political and military
# (hezbollah_political, lebanese_government, unifil...) -- there is no economic
# actor for a wheat fact to amplify, and routing one through
# lebanese_government would be laundering a supply observation into a rhetoric
# score. It rides ALONGSIDE the ladder as its own vector, the same posture
# Kazakhstan's commodity complex takes behind its convergence gate.
try:
    from corridor_dependence import read_all as _corridor_read_all
    CORRIDOR_AVAILABLE = True
except ImportError:
    _corridor_read_all = None
    CORRIDOR_AVAILABLE = False
    print('[Lebanon Rhetoric] corridor_dependence not installed -- '
          'supply exposure will read absence-honest')

# Structural context, not a live reading. Stated separately from the sensed
# state so a reader can never mistake background for observation.
SUPPLY_STRUCTURAL_NOTE = (
    'Lebanon imports roughly 85% of its wheat through the Black Sea corridor, '
    'and the Beirut port grain silos destroyed in August 2020 were the national '
    'strategic reserve -- the buffer that would have absorbed a disruption no '
    'longer exists. This is standing structural context, NOT a reading of '
    'current corridor conditions.'
)

SCAN_INTERVAL_HOURS   = 12
SCAN_INTERVAL_SECONDS = SCAN_INTERVAL_HOURS * 3600

# ── v2.3.5 (Dec 6 2026): CRISIS CADENCE ─────────────────────────────────────
# Normal: every 12 hours. Crisis: every 6. A 12-hour scan of a crisis that moves
# daily can leave the page half a day behind it.
#   ENTER crisis when ANY of these is true on a scan:
#     - civil peace at State paralysis or Armed confrontation
#     - civil-war pressure Acute or Critical
#     - the two-front test reads CONTRARY
#     - a red line BREACHED
#     - ground operations or rockets at L4+ (the external front)
#   LEAVE crisis only after CALM_SCANS_TO_EXIT scans in a row with none of
#   them (12 hours of calm at the 6-hour pace), so one quiet scan in the middle
#   of a crisis does not flip it back.
# Cost: two more scans a day while in crisis -- free news sources and a few
# dozen Upstash commands. No AI calls (this scan makes none).
CRISIS_INTERVAL_HOURS = 6
CALM_SCANS_TO_EXIT    = 2
CADENCE_KEY           = 'rhetoric:lebanon:cadence'
_CURRENT_INTERVAL_HOURS = SCAN_INTERVAL_HOURS


def _crisis_reasons(result):
    interp = result.get('interpretation') or {}
    out = []
    isc = (interp.get('internal_scenario') or {}).get('band')
    if isc in ('State paralysis', 'Armed confrontation'):
        out.append('civil peace: %s' % isc)
    cw = (interp.get('civil_war_convergence') or {}).get('band')
    if cw in ('Acute', 'Critical'):
        out.append('civil-war pressure: %s' % cw)
    if (interp.get('two_front_test') or {}).get('state') == 'contrary':
        out.append('two-front test contrary')
    if ((interp.get('red_lines') or {}).get('breached_count') or 0) > 0:
        out.append('red line breached')
    if max(int(result.get('ground_ops_level', 0) or 0), int(result.get('rockets_level', 0) or 0)) >= 4:
        out.append('external front at L4+')
    return out


def _update_scan_cadence(result):
    """Decide the next scan interval and record it on the result (2 Redis commands)."""
    global _CURRENT_INTERVAL_HOURS
    now = datetime.now(timezone.utc).isoformat()
    try:
        st = _redis_get(CADENCE_KEY) or {}
        reasons = _crisis_reasons(result)
        mode = st.get('mode', 'normal')
        calm = int(st.get('calm_scans', 0) or 0)
        if reasons:
            if mode != 'crisis':
                st['since'] = now
            mode, calm = 'crisis', 0
            st['reasons'] = reasons
        elif mode == 'crisis':
            calm += 1
            if calm >= CALM_SCANS_TO_EXIT:
                mode, calm = 'normal', 0
                st['ended'] = now
                st['since'] = now
        st.update({'mode': mode, 'calm_scans': calm, 'checked_at': now,
                   'interval_hours': CRISIS_INTERVAL_HOURS if mode == 'crisis' else SCAN_INTERVAL_HOURS})
        if mode == 'normal':
            st['reasons'] = []
        _redis_set(CADENCE_KEY, st, ttl=14 * 24 * 3600)
        _CURRENT_INTERVAL_HOURS = st['interval_hours']
        result['scan_cadence'] = {
            'mode': mode, 'interval_hours': st['interval_hours'], 'since': st.get('since'),
            'reasons': st.get('reasons', []), 'calm_scans': calm, 'calm_scans_to_exit': CALM_SCANS_TO_EXIT,
            'note': ('Crisis cadence: scanning every %dh until %d scans in a row read calm.'
                     % (CRISIS_INTERVAL_HOURS, CALM_SCANS_TO_EXIT)) if mode == 'crisis'
                    else 'Normal cadence: scanning every %dh.' % SCAN_INTERVAL_HOURS,
        }
        print('[Lebanon Rhetoric] Cadence: %s (%dh)%s' % (mode, st['interval_hours'],
              (' -- ' + '; '.join(reasons)) if reasons else ''))
    except Exception as e:
        print('[Lebanon Rhetoric] cadence error (non-fatal, keeping %dh): %s' % (_CURRENT_INTERVAL_HOURS, str(e)[:120]))

_scan_running = False
_scan_lock    = threading.Lock()


# ========================================
# REDIS HELPERS — Upstash REST (primary) + redis-py fallback
# ========================================

_redis_client = None

# ── TEMPO BASELINE EMITTER (v1.0 -- Jul 12, 2026) ────────────────────────
# Writes raw daily counts + CORPUS HEALTH to the shared Redis bus. The engine
# (tempo_baseline.py, ME backend) does all the maths; this is a dumb write.
#
# WHY THE CORPUS DENOMINATOR MATTERS: _detect_silence_anomalies() below cannot
# currently tell "Hezbollah said nothing" from "our RSS feeds died." If the
# feeds go down, statement_count falls to zero and it announces "Unusual quiet
# -- possible operational security." The engine refuses that call when the
# corpus is sick. Same idea, honest denominator.
try:
    from tempo_baseline import emit_counts as _tempo_emit
    TEMPO_EMIT_AVAILABLE = True
except ImportError:
    TEMPO_EMIT_AVAILABLE = False
    _tempo_emit = None


def _init_redis():
    global _redis_client
    if _redis_client is not None:
        return _redis_client
    if REDIS_URL:
        try:
            import redis
            _redis_client = redis.from_url(REDIS_URL, decode_responses=True, socket_timeout=5)
            _redis_client.ping()
            print("[Rhetoric Cache] ✅ redis-py connected")
            return _redis_client
        except Exception as e:
            print(f"[Rhetoric Cache] redis-py failed: {e}")
            _redis_client = None
    return None


def _redis_get(key):
    """Get from Redis — Upstash REST primary, redis-py fallback."""
    # Upstash REST first
    if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
        try:
            resp = requests.get(
                f"{UPSTASH_REDIS_URL}/get/{key}",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                timeout=5
            )
            data = resp.json()
            if data.get('result'):
                return json.loads(data['result'])
        except Exception as e:
            print(f"[Rhetoric Cache] Upstash GET error: {e}")

    # redis-py fallback
    client = _init_redis()
    if client:
        try:
            data = client.get(key)
            if data:
                return json.loads(data)
        except Exception as e:
            print(f"[Rhetoric Cache] redis-py GET error: {e}")

    return None


def _redis_set(key, value, ttl=43200):
    """Set in Redis — Upstash REST primary, redis-py fallback. ttl in seconds."""
    payload = json.dumps(value, default=str)

    if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
        try:
            resp = requests.post(
                f"{UPSTASH_REDIS_URL}/set/{key}",
                headers={
                    "Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}",
                    "Content-Type": "application/json"
                },
                data=payload,
                params={"EX": ttl},
                timeout=5
            )
            return resp.json().get('result') == 'OK'
        except Exception as e:
            print(f"[Rhetoric Cache] Upstash SET error: {e}")

    client = _init_redis()
    if client:
        try:
            client.setex(key, ttl, payload)
            return True
        except Exception as e:
            print(f"[Rhetoric Cache] redis-py SET error: {e}")

    return False


# Keep legacy cache_get/cache_set aliases for any remaining internal calls
def cache_get(key):
    return _redis_get(key)

def cache_set(key, value, ttl_hours=24):
    return _redis_set(key, value, ttl=int(ttl_hours * 3600))


def is_cache_fresh(cached_data, max_age_hours=12):
    if not cached_data:
        return False
    ts = cached_data.get('scanned_at') or cached_data.get('timestamp')
    if not ts:
        return False
    try:
        scanned = datetime.fromisoformat(ts)
        if scanned.tzinfo is None:
            scanned = scanned.replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - scanned
        return age.total_seconds() < (max_age_hours * 3600)
    except:
        return False


# ========================================
# ACTOR DEFINITIONS — LEBANON THEATRE v2.0
# ========================================

LEBANON_ACTORS = {
    'hezbollah_political': {
        'name': 'Hezbollah (Political)',
        'flag': '🇱🇧',
        'icon': '🏛️',
        'color': '#16a34a',
        'role': 'Threat Actor — Political Wing',
        'keywords': [
            'hezbollah', 'hezballah', 'hizballah', 'hizbollah', 'hizb allah',
            'hezbollah statement', 'hezbollah says', 'hezbollah declares',
            'hezbollah political', 'hezbollah parliament', 'hezbollah demands',
            'hezbollah condemns', 'hezbollah calls for', 'hezbollah rejects',
            'naim qassem', 'qassem says', 'qassem warns',
            'loyalty to resistance', 'resistance bloc',
            'hezbollah leader', 'hezbollah chief', 'hezbollah secretary',
            'حزب الله', 'حزب اللـه', 'حزبالله',
            'نعيم قاسم', 'كتلة الوفاء للمقاومة',
        ],
        'baseline_statements_per_week': 12,
    },
    'hezbollah_military': {
        'name': 'Hezbollah (Military)',
        'flag': '🇱🇧',
        'icon': '⚔️',
        'color': '#dc2626',
        'role': 'Threat Actor — Military Wing',
        'keywords': [
            'hezbollah fires', 'hezbollah launches', 'hezbollah strikes',
            'hezbollah rockets', 'hezbollah missile', 'hezbollah drone',
            'hezbollah attack', 'hezbollah targets', 'hezbollah claims',
            'hezbollah operation', 'hezbollah retaliation',
            'hezbollah military', 'hezbollah forces', 'hezbollah arms',
            'hezbollah weapons', 'hezbollah arsenal', 'hezbollah tunnel',
            'radwan force', 'hezbollah fighters', 'hezbollah martyrs',
            'hezbollah combat', 'hezbollah war',
            'islamic resistance', 'resistance operation',
            'the resistance', 'resistance forces', 'resistance fighters',
            'al-manar', 'almanar',
            'المقاومة الإسلامية', 'المقاومة', 'مقاومة',
            'عملية نوعية', 'صواريخ حزب الله',
            'استهداف مواقع', 'قوة الرضوان',
            'المنار', 'الإعلام الحربي',
        ],
        'baseline_statements_per_week': 8,
    },
    'iran_lebanon': {
        'name': 'Iran (re: Lebanon)',
        'flag': '🇮🇷',
        'icon': '🕌',
        'color': '#b91c1c',
        'role': 'Hezbollah Patron / IRGC Director',
        'keywords': [
            # Core Iran-Hezbollah relationship
            'iran hezbollah', 'iran lebanon', 'iran supports hezbollah',
            'iran arms hezbollah', 'iran weapons lebanon',
            'tehran hezbollah', 'tehran lebanon',
            'quds force lebanon', 'irgc hezbollah', 'irgc lebanon',
            'khamenei hezbollah', 'khamenei resistance', 'khamenei lebanon',
            'axis of resistance', 'resistance axis',
            'iranian proxy', 'iran proxy', 'iranian-backed', 'iran-backed',
            # v2.2: IRGC directing Hezbollah — current analytical reality
            'irgc directing hezbollah', 'irgc commands hezbollah',
            'iran directing hezbollah', 'iran ordered hezbollah',
            'quds force directing', 'quds force commands',
            'irgc calling shots', 'iran calling shots lebanon',
            'irgc officers lebanon', 'quds force officers beirut',
            'irgc adviser hezbollah', 'iran adviser hezbollah',
            # v2.2: IRGC personnel killed in Lebanon (IDF targeting)
            'irgc killed beirut', 'quds force killed lebanon',
            'irgc commander killed', 'quds force commander killed',
            'iran commander beirut', 'irgc officer killed',
            # v2.2: Lebanese government expelling Iran
            'iran ambassador expelled lebanon', 'persona non grata iran',
            'lebanon expels iran', 'iranian ambassador beirut',
            'nawaf salam irgc', 'salam iran hezbollah',
            # v2.2: Ceasefire / Iran-US deal Lebanon dimension
            'iran ceasefire lebanon', 'iran demands ceasefire lebanon',
            'tehran ceasefire hezbollah', 'iran us ceasefire lebanon',
            'pezeshkian lebanon', 'iran parliament lebanon',
            # v2.2: Resupply signals
            'iran resupply hezbollah', 'weapons transfer hezbollah iran',
            'iran rearming hezbollah', 'bekaa valley weapons iran',
            # Farsi
            'ایران حزب‌الله', 'محور مقاومت',
            'سپاه قدس لبنان', 'فرماندهی ایران لبنان',
            'دستور ایران حزب‌الله',
            # Arabic
            'إيران حزب الله', 'محور المقاومة',
            'الحرس الثوري لبنان', 'فيلق القدس لبنان',
            'إيران تأمر حزب الله', 'الحرس الثوري يوجه',
            'ضباط إيرانيون بيروت', 'مستشارو الحرس الثوري',
        ],
        'baseline_statements_per_week': 5,
    },
    'israel_lebanon': {
        'name': 'Israel (re: Lebanon)',
        'flag': '🇮🇱',
        'icon': '🔷',
        'color': '#2563eb',
        'role': 'Counter-Hezbollah',
        'keywords': [
            'israel hezbollah', 'israel lebanon', 'israel warns hezbollah',
            'israel threatens lebanon', 'idf lebanon', 'idf hezbollah',
            'israel northern border', 'israel strike lebanon',
            'israel northern front', 'northern front',
            'idf northern', 'idf north', 'northern command',
            'netanyahu hezbollah', 'netanyahu lebanon',
            'gallant hezbollah', 'gallant warns', 'gallant lebanon',
            'katz hezbollah', 'katz lebanon',
            'israel red line', 'israel will not tolerate',
            'israeli airstrike lebanon', 'israeli strike lebanon',
            'israeli operation lebanon', 'idf operation lebanon',
            'south lebanon israel', 'litani river',
            'israeli incursion lebanon', 'ground operation lebanon',
            'ישראל חיזבאללה', 'ישראל לבנון', 'צה"ל לבנון',
            'גבול צפון', 'פיקוד צפון', 'חזית צפון',
            'לבנון', 'חיזבאללה',
            # v2.2: Beirut strikes + casualties (Hebrew)
            'תקיפה בביירות', 'הפצצה בביירות', 'ביירות',
            'פגיעה בביירות', 'תקיפה ישראלית ביירות',
            'הרוגים בלבנון', 'נפגעים בלבנון',
            'צה"ל תקף', 'צה"ל הפציץ', 'מטוסי קרב לבנון',
            'דהיה', 'הדהיה', 'פרברי ביירות',
            # v2.2: IDF strike on central Beirut (April 8 event keywords)
            'ביירות מרכז', 'לב ביירות', 'רובע ביירות',
            # v2.2: IDF ground + Bint Jbeil
            'בנת ג\'בייל', 'בינת ג\'בייל', 'דרום לבנון קרקעי',
            'כוחות צה"ל חדרו', 'כניסה לאדמות לבנון',
            # v2.2: Negotiations / ceasefire (Israeli side)
            'שיחות ישירות לבנון', 'הסכם לבנון', 'הפסקת אש לבנון',
            'תנאים ישראל לבנון', 'נסיגה מלבנון',
            # v2.2: Hezbollah military confirmed via Hebrew
            'פגיעה בחיזבאללה', 'חיסול מפקד', 'סגן מזכ"ל',
            'רקטות מלבנון', 'ירי רקטות', 'כיפת ברזל',
            'קריית שמונה', 'מטולה', 'גליל עליון',
        ],
        'baseline_statements_per_week': 10,
    },
    'lebanese_government': {
        'name': 'Lebanese Government',
        'flag': '🇱🇧',
        'icon': '🏢',
        'color': '#0369a1',
        'role': 'Host State',
        'keywords': [
            'lebanon government', 'lebanese government',
            'lebanese president', 'lebanese prime minister',
            'lebanon cabinet', 'lebanese cabinet',
            'lebanon army', 'lebanese army', 'lebanese armed forces',
            'laf deployment', 'lebanese forces',
            'joseph aoun', 'nawaf salam', 'nabih berri',
            'سيادة لبنان', 'الحكومة اللبنانية', 'الجيش اللبناني',
            'beirut', 'lebanese', 'lebanon',
        ],
        'baseline_statements_per_week': 8,
    },
    'unifil': {
        'name': 'UNIFIL / UN',
        'flag': '🇺🇳',
        'icon': '☮️',
        'color': '#0ea5e9',
        'role': 'Peacekeeping Force',
        'keywords': [
            'unifil', 'un peacekeepers', 'peacekeepers lebanon',
            'resolution 1701', 'unscr 1701', '1701',
            'blue line', 'interim force lebanon',
            'peacekeepers attacked', 'peacekeepers killed',
            'guterres lebanon', 'security council lebanon',
            'un special coordinator', 'unscol',
            'un peacekeeping lebanon', 'un forces lebanon',
            'stephane dujarric lebanon',
            'ocha lebanon', 'un humanitarian lebanon',
        ],
        'baseline_statements_per_week': 5,
    },
    'france': {
        'name': 'France',
        'flag': '🇫🇷',
        'icon': '🏛️',
        'color': '#7c3aed',
        'role': 'Diplomatic Actor',
        'keywords': [
            'france lebanon', 'french lebanon', 'macron lebanon',
            'paris lebanon', 'france hezbollah', 'french envoy lebanon',
            'france mediates lebanon', 'france ceasefire lebanon',
            'french troops unifil', 'france 1701',
            'france diplomatic lebanon', 'french initiative lebanon',
            'barrot lebanon', 'french foreign minister lebanon',
            'france wants lebanon', 'france role lebanon',
            'france push ceasefire', 'france broker lebanon',
            'france israel hezbollah', 'paris talks lebanon',
            'فرنسا لبنان', 'ماكرون لبنان',
        ],
        'baseline_statements_per_week': 4,
    },
    'cyprus': {
        'name': 'Cyprus',
        'flag': '🇨🇾',
        'icon': '🏝️',
        'color': '#d97706',
        'role': 'Diplomatic Host',
        'keywords': [
            'cyprus lebanon', 'nicosia lebanon', 'cyprus talks',
            'cyprus host talks', 'cyprus negotiations lebanon',
            'cyprus mediates', 'cyprus peace talks',
            'cyprus israel hezbollah', 'cyprus diplomatic',
            'anastasiadis lebanon', 'christodoulides lebanon',
            'cyprus foreign minister lebanon',
            'talks in cyprus', 'negotiations in nicosia',
            'cyprus ceasefire', 'cyprus peace initiative',
            'κύπρος λίβανος',
            'قبرص لبنان', 'قبرص مفاوضات',
        ],
        'baseline_statements_per_week': 2,
    },
    'syria_border': {
        'name': 'Syria (Border Watch)',
        'flag': '🇸🇾',
        'icon': '⚠️',
        'color': '#f59e0b',
        'role': 'Border Threat / Buildup Watch',
        'keywords': [
            # Syrian forces / HTS near Lebanon border
            'syria lebanon border', 'syrian forces lebanon',
            'hts lebanon border', 'hts advance lebanon',
            'syrian army lebanon', 'syrian troops border',
            'bekaa valley syria', 'hermon mountain syria',
            'qalamoun border', 'anti-lebanon mountains',
            'syrian buildup lebanon', 'syria military buildup',
            'hts approaching', 'hts pushes toward',
            # Weapons smuggling / corridor
            'weapons corridor lebanon', 'arms smuggling lebanon syria',
            'syria weapons hezbollah', 'iran weapons syria lebanon',
            'smuggling route bekaa', 'weapons transfer hezbollah',
            # Refugee / border crossing
            'syria border crossing lebanon', 'masna crossing',
            'lebanese refugees syria', 'displaced syria lebanon',
            # Post-Assad dynamics
            'post-assad lebanon', 'hts control border',
            'new syrian government lebanon', 'damascus beirut',
            # Arabic
            'سوريا لبنان حدود', 'قوات سورية لبنان',
            'هيئة تحرير الشام لبنان', 'تهريب أسلحة لبنان',
            'البقاع سوريا', 'معبر المصنع',
        ],
        'baseline_statements_per_week': 3,
    },
}


# ========================================
# ESCALATION LADDER
# ========================================

ESCALATION_LEVELS = {
    0: {'label': 'Monitoring',    'color': '#6b7280'},
    1: {'label': 'Rhetoric',      'color': '#3b82f6'},
    2: {'label': 'Warning',       'color': '#f59e0b'},
    3: {'label': 'Direct Threat', 'color': '#f97316'},
    4: {'label': 'Incident',      'color': '#ef4444'},
    5: {'label': 'Active Conflict','color': '#dc2626'},
}


# ========================================
# VECTOR TRIGGER KEYWORDS
# ========================================

# Vector 1: Ground Operations (IDF incursions, UNIFIL, Syria border buildup)
GROUND_OPS_TRIGGERS = {
    5: [
        # Original
        'idf enters lebanon', 'ground invasion lebanon', 'troops cross border',
        'idf ground operation', 'ground forces inside lebanon',
        'hts seizes border', 'syrian forces cross into lebanon',
        # v2.4.0 (Dec 24 2026): moved DOWN. 'peacekeepers killed' / 'unifil
        # attacked' / 'peacekeepers shot' -> L4 (an incident; they count only when
        # the peacekeepers are placed in Lebanon -- leb_trigger). Israeli PRESENCE
        # in the south ('israeli forces remain', 'israel occupies', ...) -> L3:
        # it is the standing condition since 2024, not a new event, and at L5 any
        # two outlets restating it set Lebanon to Active Conflict. Withdrawal
        # phrases ('idf withdrawal from lebanon', 'israeli withdrawal lebanon')
        # are REMOVED: a withdrawal, or talk of one, is not escalation (the
        # ceasefire vector reads withdrawals).
    ],
    4: [
        'unifil attacked', 'peacekeepers killed', 'peacekeepers shot',   # v2.4.0: from L5
        'preparing ground operation', 'ground incursion imminent',
        'troops massing border', 'armored vehicles border',
        'idf readying ground', 'ground operation authorized',
        'syria buildup border', 'hts advancing toward lebanon',
        'weapons convoy detected', 'transfer hezbollah weapons',
        # v2.1: Expansion / reinforcement signals
        'idf expands presence', 'additional troops lebanon',
        'reinforcements southern lebanon', 'idf reinforces positions',
        'expanding positions in lebanon', 'new idf position',
    ],
    3: [
        # v2.4.0: Israeli presence inside Lebanon, from L5 (the standing condition)
        'israeli forces inside lebanon', 'idf inside lebanon',
        'israeli troops inside lebanon', 'israeli soldiers in lebanon',
        'idf stationed in lebanon', 'israeli positions in lebanon',
        'idf positions in southern lebanon', 'israel occupies',
        'israeli military presence in lebanon', 'idf remain in lebanon',
        'israeli forces remain', 'troops remain in lebanon',
        'israeli occupation southern lebanon', 'idf holds positions',
        'nekudot amida', 'standing positions lebanon',
        'قوات إسرائيلية داخل لبنان', 'جنود إسرائيليون داخل لبنان',
        'الاحتلال الإسرائيلي جنوب لبنان', 'تمركز قوات إسرائيلية',
        'نقاط إسرائيلية في لبنان',
        'will enter lebanon', 'ground operation option', 'idf prepares incursion',
        'troops deployed north', 'infantry brigade border',
        'unifil harassed', 'peacekeepers blocked', 'un forces obstructed',
        'syria border tension', 'hts near border', 'syrian forces buildup',
        'weapons smuggling route', 'arms corridor active',
        'bekaa valley weapons', 'iran weapons route',
    ],
    2: [
        'border incident', 'blue line violation', 'crossing blue line',
        'idf activity border', 'military movement border',
        'unifil concerned', 'un monitors border',
        'syria troop movement', 'hts forces near',
        'bekaa valley activity', 'qalamoun activity',
    ],
    1: [
        'southern lebanon', 'litani river', 'blue line',
        'ground operation', 'incursion', 'border crossing',
        'unifil', 'peacekeepers', 'un forces',
        'syria border', 'bekaa valley', 'hts border',
        'weapons transfer', 'smuggling',
    ],
}

# Vector 2: Rockets / Missiles
ROCKETS_TRIGGERS = {
    5: [
        'rockets hit israel', 'missiles hit israel', 'hezbollah barrage',
        'rocket volley', 'rocket salvo', 'dozens of rockets',
        'hezbollah fired', 'hezbollah launched rockets',
        'upper galilee rockets',
        # v2.4.0: a weapon's or a town's NAME is not an attack. 'katyusha',
        # 'falaq rocket', 'burkan missile', 'kornet missile' -> L2; 'kiryat
        # shmona', 'nahariya' -> L1. Israeli strikes on Beirut -> L4.
    ],
    4: [
        'launching rockets at israel', 'firing missiles at israel',
        'hezbollah fires toward', 'rockets toward israel',
        'idf strikes beirut', 'airstrikes beirut',               # v2.4.0: from L5
        'idf strikes hezbollah', 'israel strikes hezbollah',     # v2.4.1: from L3 (Rachel, Dec 26)
        'anti-ship missile fired', 'drone attack israel',
        'precision missile', 'long-range missile',
    ],
    3: [
        # v2.4.0: Israeli strikes in the south and the Bekaa are the confrontation
        # level (from L4). kinetic_event() reads the headline for real strikes.
        'airstrikes southern lebanon',
        'will fire rockets', 'will launch missiles', 'will strike israel',
        'rocket threat', 'missile threat', 'threatens rocket fire',
        'resume rocket fire', 'escalate rocket attacks',
        'expand strikes', 'widen attacks',
    ],
    2: [
        'katyusha', 'falaq rocket', 'burkan missile', 'kornet missile',   # v2.4.0: from L5
        'rocket incident', 'projectiles fired', 'stray fire',
        'idf artillery', 'idf airstrikes', 'airstrikes resume',
        'rocket alarm', 'red alert north',
    ],
    1: [
        'kiryat shmona', 'nahariya',                                      # v2.4.0: from L5
        'rockets', 'missiles', 'projectiles', 'drone',
        'airstrikes', 'strikes', 'bombardment',
        'صواريخ', 'رشقة', 'غارة',
        'רקטות', 'טילים', 'תקיפות',
    ],
}

# Vector 3: Ceasefire / Diplomacy
CEASEFIRE_TRIGGERS = {
    5: [
        'ceasefire agreement signed', 'peace deal signed',
        'hezbollah agrees ceasefire', 'israel accepts ceasefire',
        'ceasefire takes effect', 'ceasefire implemented',
        # ── v2.3 Jun 14 2026 — disarmament-conditioned ceasefire (handover steps) ──
        'dibbin', 'replaced by the lebanese', 'lebanese army replaces',
        'laf takes control south', 'israeli troops withdrew', 'idf withdrew',
        # Hezbollah DISARMING = de-escalation (its being armed is baseline, not a signal)
        'hezbollah disarms', 'hezbollah hands over weapons', 'hezbollah hands over arms',
        'hezbollah surrenders weapons', 'hezbollah surrenders arms',
        'hezbollah gives up weapons',
    ],
    4: [
        'ceasefire framework agreed', 'deal reached lebanon',
        'france broker deal', 'cyprus talks successful',
        'us mediates ceasefire', 'ceasefire terms agreed',
        'withdrawal agreement', 'hezbollah withdrawal',
        # v2.2: Direct Israel-Lebanon talks (April 2026 breakthrough)
        'direct talks israel lebanon', 'israel lebanon negotiations',
        'state department lebanon talks', 'washington talks lebanon',
        'direct negotiations israel lebanon', 'israel lebanon peace talks',
        'leiter lebanon', 'michel issa lebanon', 'hamadeh israel',
        'ambassador talks lebanon', 'us brokered talks lebanon',
        'israel lebanon washington', 'talks state department',
        # ── v2.3 Jun 14 2026 — gradual withdrawal + US-led peace process ──
        'cessation of hostilities', 'cessation of hostilities holding',
        'gradual israeli withdrawal', 'pull back gradually', 'gradual withdrawal',
        'phased withdrawal', 'lebanese army deploys', 'army deploys south',
        'security coordination', 'israeli and lebanese army', 'lebanese army officials',
        'vetted lebanese units', 'vetted military units', 'us trains lebanese',
        'rubio lebanon', 'rubio hezbollah',
        'us-led peace process', 'us peace process', 'peace process between israel',
        'aoun and netanyahu', 'aoun netanyahu', 'netanyahu and aoun',
        'disarmament framework', 'disarmament timeline',
        'hezbollah agrees to disarm', 'hezbollah disarmament begins',
    ],
    3: [
        'ceasefire proposal', 'ceasefire offer', 'france proposes',
        'cyprus hosts talks', 'talks in nicosia', 'paris initiative',
        'macron proposes ceasefire', 'french ceasefire plan',
        'us envoy ceasefire', 'envoy visits beirut',
        'negotiate ceasefire', 'diplomatic solution',
        # v2.2: Ambassador-level contact signals
        'israel ambassador lebanon', 'us ambassador lebanon talks',
        'lebanese ambassador washington', 'phone call israel lebanon',
        'first contact israel lebanon', 'direct contact israel lebanon',
        'yechiel leiter', 'nawaf hamadeh', 'michel issa beirut',
        'israel open to talks lebanon', 'netanyahu direct talks lebanon',
        # ── v2.3 Jun 14 2026 — process / LAF enforcement plan ──
        'ambassador-level talks', 'ambassador level talks', 'washington hosts',
        'us hosts', 'take back control', 'laf takes back',
        'us backs lebanese army', 'laf enforcement',
        'مفاوضات مباشرة إسرائيل لبنان', 'محادثات واشنطن لبنان',
    ],
    2: [
        'ceasefire talks', 'peace negotiations', 'diplomatic push',
        'france envoy', 'cyprus meeting', 'paris meeting',
        'de-escalation talks', 'back-channel talks',
        'france calls for ceasefire', 'eu calls for ceasefire',
    ],
    1: [
        'ceasefire', 'peace talks', 'negotiations', 'diplomacy',
        'envoy', 'mediator', 'resolution 1701', 'implementation',
        'وقف إطلاق النار', 'مفاوضات', 'دبلوماسية',
        'הפסקת אש', 'משא ומתן',
    ],
}

# Vector 4: Cross-border Escalation (catch-all escalatory signals)
CROSSBORDER_TRIGGERS = {
    5: [
        'all-out war lebanon', 'full scale war', 'war declared lebanon',
        'war has begun', 'war erupts',
        # v2.4.0: 'lebanon war' -> L2. It is the NAME of the 2026 war, used in
        # every story about it ("peacekeepers prepare to leave after the Lebanon
        # war"), not news that a war has begun.
    ],
    4: [
        'point of no return', 'decision has been made', 'war inevitable',
        'expand war to lebanon', 'open new front lebanon',
        'second front lebanon', 'multi-front war',
    ],
    3: [
        'will not tolerate', 'red line crossed', 'will pay price',
        'devastating response', 'crushing response',
        'declaration of war', 'act of war',
        'any aggression will be met', 'playing with fire',
        'last warning', 'final warning', 'ultimatum',
    ],
    2: [
        'lebanon war',                                                     # v2.4.0: from L5
        'growing tensions', 'escalation risk', 'dangerous path',
        'miscalculation risk', 'spiral of violence',
        'deeply concerned', 'urges restraint',
    ],
    1: [
        'tensions', 'escalation', 'confrontation', 'crisis',
        'instability', 'conflict risk',
    ],
}

INTERNAL_FRACTURE_TRIGGERS = {
    # Vector 6: Internal Fracture / Civil War Pressure (Jun 14 2026).
    # INTERNAL conflict drift, distinct from the Israel-Hezbollah external axis.
    # Hezbollah being armed is BASELINE (not scored here); Hezbollah disarming is a
    # ceasefire signal. The tripwire is NON-Hezbollah remilitarization + sectarian
    # friction + state-vs-militia flashpoint + state collapse.
    5: [
        # Active internal armed conflict / militia clashes
        'sectarian clashes', 'militia clashes', 'gun battle beirut',
        'armed clashes lebanon', 'street battles beirut', 'factional fighting',
        'internal fighting lebanon', 'gunfight beirut', 'sectarian fighting',
        'اشتباكات طائفية',
    ],
    4: [
        # NON-Hezbollah remilitarization (the civil-war tripwire)
        'geagea', 'samir geagea', 'lebanese forces militia',
        'lebanese forces fighters', 'lebanese forces arming', 'bachir gemayel',
        'druze arming', 'druze militia', 'druze fighters', 'jumblatt fighters',
        'psp militia', 'armed palestinians', 'palestinian gunmen',
        'palestinian factions lebanon', 'sunni armed', 'sunni gunmen',
        'sunni militia', 'sectarian militias', 'militias rearm', 'factions arming',
        # Mobilization / calls to resist the state
        'disarmament is extermination', 'resist the government',
        'resist their government', 'stand against the government',
        'take to the streets', 'rise up against',
        # Armed display
        'firing in the air', 'fired in the air', 'flashed pistols',
        'pistols and rifles',
        'تسليح الدروز', 'احتجاجات مسلحة',
        # v2.1.0 (Dec 5 2026): state-vs-Hizballah street confrontation turning
        # physical -- soldiers hurt, threats at the state, "no turning back".
        'soldiers wounded', 'soldiers injured', 'soldiers were wounded',
        'troops wounded', 'hurled grenades', 'grenades at soldiers',
        'attacked soldiers', 'attacking soldiers', 'attack on the army',
        'cut off the hand', "'cut off' hand", 'cut off hand', 'no turning back',
        # v2.3.5 (Dec 6 2026): the wording AP / Naharnet actually used
        'security personnel hurt', 'security personnel injured', 'security personnel wounded',
        'security forces injured', 'security forces wounded', 'soldiers hurt', 'troops injured',
        'troops hurt', 'lebanese soldiers injured', 'lebanese soldiers wounded',
        'grenade attack injured', 'grenade attack wounded', 'grenade attack on soldiers',
        'grenade attack on the army', 'grenades at troops', 'threw grenades at', 'threw a grenade at',
        'opened fire and threw grenades', 'إصابة عسكريين', 'قنبلة على الجيش',
        'new phase of confrontation', 'controlled by embassies', 'run from embassies',
        'لا عودة إلى الوراء', 'جرح عسكريين',
    ],
    3: [
        # Sectarian friction / displacement-driven communal tension
        'sectarian tension', 'sectarian strife', 'sectarian violence',
        'sectarian lines', 'shia sunni tension', 'evicted shia', 'kicked shia',
        'landlords kicked', 'refused to rent', 'shia families out',
        # Vigilantism
        'right-wing gangs', 'black-clad men', 'neighborhood checkpoints',
        'block the roads', 'blocked the roads', 'shut down the streets',
        'show of force',
        # State-vs-militia confrontation (disarmament FLASHPOINT, not framework)
        'confront hezbollah', 'rein in hezbollah', 'hezbollah refuses disarm',
        'forced disarmament', 'disarm by force', 'laf vs hezbollah',
        # State-authority collapse
        'where is the state', 'selective enforcement', 'uneven implementation',
        'clashes with security forces',
        'توتر طائفي', 'فلتان أمني',
        # v2.1.0 (Dec 5 2026): the vocabulary of the Dec 2026 protests. Before
        # this, "supporters clash with army" matched nothing in this vector.
        'clash with army', 'clash with the army', 'clashed with the army',
        'clashes with the army', 'clash with security forces',
        'clashed with security forces', 'clash with troops', 'clashed with troops',
        'troops face off', 'hurl stones', 'hurled stones', 'threw stones',
        'molotov', 'tear gas', 'day of rage', 'popular anger',
        'burning tires', 'burning tyres', 'riots', 'rioters', 'rioting',
        'يوم الغضب', 'الغضب الشعبي', 'اشتباك مع الجيش', 'قطع الطرق',
    ],
    2: [
        # Early grievance / civil-war discourse / communal tension
        'civil war', 'new civil war', 'another civil war', 'brink of civil war',
        'civil unrest', 'communal tension', 'sectarian divisions',
        'distrust between sects', 'discrimination sectarian',
        'shunned', 'green line beirut',
        'حرب أهلية', 'فتنة',
        # v2.1.0: the trigger case and the pressure points, without violence
        'judicial council', 'grand serail', 'airport road', 'sit-in',
        'المجلس العدلي',
    ],
    1: [
        # Background sectarian mentions
        'sectarian', 'communal', 'internal tension lebanon',
        'طائفي',
    ],
}


# ============================================================================
# v2.1.0 (Dec 5 2026) INTERNAL LAYERS
# ----------------------------------------------------------------------------
# The internal_fracture vector says HOW HIGH internal pressure is. These layers
# say WHAT KIND it is -- the reading changes completely depending on which:
#   state_vs_hezbollah_street  Hizballah supporters vs the army/government
#                              (Dec 2026; the May 2008 precedent)
#   armed_hezbollah_vs_state   ORGANISED armed Hizballah action against the
#                              state -- the TWO-FRONT alert (see the interpreter)
#   state_paralysis            the government blocked from functioning
#   shia_split / berri_with_state   Amal and Berri parting ways with Hizballah
#   restraint                  signals that the street pressure is being KEPT
#                              short of violence (consistent with consensus)
#   iran_mediation             Tehran managing the Shia house
#   non_hezbollah_remilitarization   LF / Druze / Sunni arming (1975 precedent)
# Each layer counts DISTINCT OUTLETS (an outlet counts once per layer), so a
# single channel repeating itself cannot light a layer. Collection-only: these
# do not change any score; the interpreter reads them.
# ============================================================================
INTERNAL_LAYERS = {
    'state_vs_hezbollah_street': [
        'clash with army', 'clash with the army', 'clashed with the army',
        'clashes with the army', 'clashed with army', 'clash with security forces',
        'clashed with security forces', 'clashes with security forces',
        'clash with troops', 'clashed with troops', 'troops face off',
        'skirmishes', 'hurl stones', 'hurled stones', 'threw stones', 'molotov',
        'tear gas', 'day of rage', 'popular anger', 'burning tires', 'burning tyres',
        'soldiers wounded', 'soldiers injured', 'soldiers were wounded',
        # v2.3.5: only wording specific enough to need no Lebanon anchor -- this
        # layer reads EVERY article, including world-news Telegram channels
        'security personnel hurt', 'security personnel injured',
        'hezbollah supporters', 'hezbollah protesters',
        'يوم الغضب', 'الغضب الشعبي', 'اشتباك مع الجيش', 'قطع الطرق',
        'תומכי חזבאללה', 'תומכי חיזבאללה',
    ],
    'armed_hezbollah_vs_state': [
        'hezbollah gunmen', 'armed hezbollah members', 'hezbollah fighters deployed in beirut',
        'hezbollah members opened fire', 'opened fire on the army', 'opened fire on soldiers',
        'fired on the army', 'fired on soldiers', 'shot at soldiers', 'live fire at troops',
        'gunmen opened fire', 'armed men in black', 'radwan force in beirut',
        'seized the airport', 'took over the airport', 'took control of west beirut',
        'military wing deployed', ' rpg ', 'machine-gun fire',
        'مسلحو حزب الله', 'إطلاق نار على الجيش', 'انتشار مسلح',
        'יורים אש חיה', 'ירי חי לעבר', 'פעילי חזבאללה יורים',
    ],
    'state_paralysis': [
        'ministers walked out', 'walked out of the cabinet', 'walked out of tuesday',
        'ministers resign', 'resign from the government', 'cabinet boycott',
        'boycott the cabinet', 'paralyse the state', 'paralyze the state',
        'paralyse the workings', 'blocked the airport road', 'road to the airport',
        'airport road', 'outside the serail', 'grand serail',
        'استقالة الوزراء', 'مقاطعة الحكومة', 'شل الدولة',
    ],
    'shia_split': [
        'amal distances', 'amal distanced', 'berri distances', 'berri keeps distance',
        'berri refused', 'berri refuses', 'amal ministers stayed', 'amal stayed',
        'berri keeps his distance', "doesn't work for hezbollah", 'does not work for hezbollah',
        'amal supporters', 'rift between amal', 'amal and hezbollah rift',
        'trust erodes between berri', 'split the two shiite', 'split the shiite',
        'خلاف بين بري وحزب الله', 'تباين بين أمل وحزب الله',
    ],
    'berri_with_state': [
        'berri backs the army', 'berri supports the army', 'berri reaffirmed his support',
        'berri reaffirms support', 'berri stands with', 'support for the government and the army',
        'stand with everyone in the military', 'his ministers do not plan to resign',
        "won't lead country to 'ruin'", 'won\'t lead the country to ruin', "berri's wisdom", 'حكمة بري',
        'بري يدعم الجيش', 'بري مع الجيش',
    ],
    'restraint': [
        "won't clash with army", "won't clash with the army", 'will not clash with the army',
        'not clash with the army', 'peaceful nature of the protests', 'civil peace',
        'refrain from attacking the security forces', 'army commander met',
        'urged restraint', 'urges restraint',
        'لن نصطدم بالجيش', 'السلم الأهلي',
    ],
    'iran_mediation': [
        'iranian delegation', 'iran delegation', 'sobhani', 'iran mediat',
        'tehran moves to contain', 'iranian deputy foreign minister', 'وفد إيراني',
    ],
    'non_hezbollah_remilitarization': [
        'lebanese forces militia', 'lebanese forces fighters', 'lebanese forces arming',
        'druze arming', 'druze militia', 'druze fighters', 'jumblatt fighters', 'psp militia',
        'sunni gunmen', 'sunni militia', 'sectarian militias', 'militias rearm',
        'factions arming', 'تسليح الدروز',
    ],
}


# ── v2.3.0 (Dec 5 2026): RHETORIC SHIFT WATCH ───────────────────────────────
# Catches CHANGES in how Hizballah's leadership frames the fight -- the kind of
# shift that tends to come before action (5 Dec 2026: Qassem moved from
# political to existential framing). Never scored. Each framing records when it
# was FIRST seen (Redis, 30 days), so the page can say "new" vs "standing".
SHIFT_ANCHOR = ['qassem', 'qasim', 'hezbollah', 'hizballah', 'قاسم', 'حزب الله', 'חזבאללה', 'קאסם']
RHETORIC_SHIFTS = {
    'existential': [
        'defend our existence', 'battle for our existence', 'existential battle', 'existential threat',
        'fight for survival', 'battle for survival',
        'الدفاع عن وجودنا', 'للدفاع عن وجودنا', 'عن وجودنا', 'معركة وجود', 'معركة وجودية', 'أزمته الوجودية', 'معركة للدفاع عن وجود',
        'להגנה על קיומו', 'מאבק על קיומו', 'מלחמה על קיומו',
    ],
    'framework_as_surrender': [
        'stripped lebanon of its strength', 'israeli dictate', 'subject to israeli', 'surrender agreement',
        'جرّد لبنان', 'جرد لبنان', 'الإملاءات الإسرائيلية', 'اتفاق الإذعان', 'استسلام',
    ],
    'amal_alliance_claim': [
        'alliance between hezbollah and the amal', 'hezbollah and amal are one', 'strategic alliance with amal',
        'تحالف استراتيجي مصيري', 'تحالف استراتيجي بين حزب الله وحركة أمل', 'حزب الله وحركة أمل واحد',
        'التحالف الاستراتيجي بين الحزب وحركة أمل',
    ],
    'us_blamed_for_rift': [
        'sedition between the army', 'wedge between hezbollah and amal', 'drive a wedge',
        'الفتنة بين الجيش', 'إيجاد شرخ', 'شرخ بين', 'إشعال الفتنة',
    ],
}
SHIFT_SEEN_KEY = 'rhetoric_shift:lebanon:first_seen'


# v2.3.3 (Dec 5 2026): attacks on the homes/offices of Hizballah's political
# opponents (5 Dec: Sunni MP Fouad Makhzoumi). Needs an ATTACK word, a
# TARGET (politician) word AND a PLACE word -- Makhzoumi is vocal and appears in the news daily; only an
# attack on his (or another politician's) home or office counts.
OPPONENT_ATTACK_WORDS = ['attack', 'attacked', 'damaged', 'vandal', 'stormed', 'set fire', 'torched',
                         'target ', 'targeted', 'targets ',   # v2.3.5: JPost 6 Dec "target politician's home"
                         'shots fired at', 'gunfire at', 'smashed', 'pelted',
                         'اعتداء', 'هجوم على', 'تكسير', 'إحراق', 'إطلاق نار على', 'استهداف منزل', 'رشق',
                         'תקפו', 'הותקף', 'ניזוק']
OPPONENT_TARGET_WORDS = ['makhzoumi', 'makhzumi', 'مخزومي', ' mp ', "mp's", 'lawmaker', 'minister',
                         'politician',
                         'النائب', 'الوزير', 'حزب القوات', 'تيار المستقبل', 'הח"כ', 'חבר הפרלמנט']
# v2.3.5: an Israeli strike on a home, or a Gaza story, is not Hizballah's
# street campaign against its rivals (6 Dec: an IDF/Hamas post matched).
OPPONENT_EXCLUDE = ['israeli strike', 'airstrike', 'air strike', 'drone strike', 'idf', 'israeli army',
                    'gaza', 'hamas', 'غارة', 'الاحتلال', 'צה"ל']
# Layers that must name Lebanon (6 Dec: an Iranian minister on the Houthis
# matched 'iran_mediation' for Lebanon).
LEBANON_ANCHOR = ['lebanon', 'lebanese', 'beirut', 'hezbollah', 'hizballah', 'berri', 'amal',
                  'لبنان', 'بيروت', 'حزب الله', 'לבנון', 'חזבאללה']
ANCHORED_LAYERS = ('iran_mediation', 'opponents_targeted')
# ...AND a place: the home or office itself must be the thing attacked.
OPPONENT_PLACE_WORDS = ['home', 'house', 'residence', 'office', 'headquarters',
                        'منزل', 'بيت', 'دارة', 'مكتب', 'مقر',
                        'בית', 'ביתו', 'משרד']


# v2.2.1 (Dec 5 2026): the ARMED layer needs anchors. First live run counted a
# Hebrew Telegram post about Daraa (southern Syria) and an IDF probe into a Golan
# cell as "armed Hizballah vs the Lebanese state" -- the bare Hebrew for "live
# fire" is everywhere. An armed-layer hit now needs Hizballah AND a Lebanese
# state/Beirut target named, and a Syria/Golan story only counts if it also
# names Beirut.
ARMED_HEZ_ANCHOR = ['hezbollah', 'hizballah', 'hizbullah', 'حزب الله', 'חזבאללה', 'חיזבאללה']
ARMED_STATE_ANCHOR = ['army', 'soldier', 'troops', 'laf', 'beirut', 'airport', 'serail', 'security forces',
                      'الجيش', 'بيروت', 'المطار', 'السراي', 'القوى الأمنية',
                      'צבא לבנון', 'הצבא הלבנוני', 'חיילי', 'חייל', 'ביירות', 'שדה התעופה', 'שדה"ת']
ARMED_ELSEWHERE = ['syria', 'daraa', 'golan', 'سوريا', 'درعا', 'الجولان', 'סוריה', 'דרעא', 'גולן']
ARMED_HERE = ['beirut', 'بيروت', 'ביירות', 'lebanese army', 'الجيش اللبناني', 'צבא לבנון', 'הצבא הלבנוני']


def _armed_anchor_ok(text):
    if not any(a in text for a in ARMED_HEZ_ANCHOR):
        return False
    if not any(a in text for a in ARMED_STATE_ANCHOR):
        return False
    if any(e in text for e in ARMED_ELSEWHERE) and not any(h in text for h in ARMED_HERE):
        return False
    return True


# ── v2.2.0 (Dec 5 2026): BERRI SUCCESSION WATCH ────────────────────────────
# Speaker Berri (b. Jan 1938) has led Amal and Parliament since 1992 with no
# agreed successor. His exit -- by health or otherwise -- reshapes Amal, the
# speakership, and the Shia balance with Hizballah. Public reporting only.
# A layer counts ONLY when the article also names Berri (anchor) -- a bare
# "hospital" or "death" is everywhere in a war. Arabic anchors are full names:
# a bare "بري" also matches Britain and post.
BERRI_ANCHORS = ['berri', 'نبيه بري', 'الرئيس بري', 'رئيس مجلس النواب', 'נביה ברי']
BERRI_FALSE_FRIENDS = ['visits wounded', 'visited the wounded', 'visits injured', 'visited injured',
                       'condemns the death', 'condoles', 'condolence', 'mourns', 'يعزي', 'عزاء']
BERRI_WATCH = {
    'berri_health': [
        'hospitalized', 'hospitalised', 'admitted to hospital', 'admitted to the hospital',
        'in hospital', 'medical center', 'intensive care', 'health condition', 'health scare',
        'his health', 'ill health', 'surgery', 'medical tests', 'medical checkup', 'unwell',
        'وعكة صحية', 'الوضع الصحي', 'وضعه الصحي', 'صحة الرئيس', 'نقل إلى المستشفى', 'المستشفى',
        'العناية الفائقة', 'אושפז', 'מצבו הבריאותי',
    ],
    'berri_absence': [
        'missed the session', 'absent from', 'did not attend', 'empty seat', 'not seen in public',
        'deputy speaker chaired', 'deputy speaker presided', 'chaired in his absence',
        'غياب الرئيس بري', 'تغيب', 'غاب عن', 'ترأس نائب رئيس المجلس',
    ],
    'berri_succession': [
        'succession', 'successor', 'after berri', 'post-berri', ' heir ', ' heir-', 'next speaker',
        'replace berri', 'who will lead amal', 'خلافة بري', 'خليفة بري', 'ما بعد بري', 'وريث',
        'خلافة الرئيس', 'יורשו של ברי',
    ],
    'berri_reassurance': [
        'in good health', 'good health', 'denies rumours', 'denies rumors', 'denied rumours',
        'denied rumors', 'rumours about his health', 'rumors about his health', 'health rumours',
        'صحته جيدة', 'بصحة جيدة', 'نفي شائعات', 'شائعات حول صحة',
    ],
    'berri_death_report': [
        'berri dies', 'berri died', 'berri has died', 'berri passed away', 'death of nabih berri',
        'death of speaker berri', 'death of lebanese speaker', 'berri dead',
        'وفاة الرئيس نبيه بري', 'وفاة نبيه بري', 'وفاة الرئيس بري', 'رحيل الرئيس نبيه بري',
        'رحيل نبيه بري', 'رحيل الرئيس بري', 'نعي الرئيس بري',
        'נביה ברי מת', 'מותו של נביה ברי', 'נביה ברי נפטר',
    ],
}


def _two_outlet_level(raw_max, level_sources):
    """v2.1.0 -- L3+ needs two DISTINCT outlets at or above that level.

    level_sources: {level: set(outlets)} for articles that scored >= 3.
    Returns (level, held) -- held=True when one outlet alone claimed more.
    Before this, one Telegram post saying "point of no return" (about arrests
    at a protest) set Lebanon's cross-border vector AND the government actor
    to L4 on 5 Dec 2026.
    """
    raw_max = int(raw_max or 0)
    if raw_max < 3:
        return raw_max, False
    for lvl in range(raw_max, 2, -1):
        outlets = set()
        for l2, srcs in level_sources.items():
            if l2 >= lvl:
                outlets |= srcs
        if len(outlets) >= 2:
            return lvl, lvl < raw_max
    return 2, True


# Conditional Threats — "if X then Y" tripwire language
CONDITIONAL_TRIGGERS = {
    3: [
        'if hezbollah fires', 'if rockets continue', 'if attacks continue',
        'if israel attacks', 'if the ceasefire fails', 'if 1701 is violated',
        'should hezbollah', 'should israel', 'if beirut does not',
        'if the government fails', 'any attack on israel will',
        'if weapons transfer continues', 'if syria border is not secured',
    ],
    2: [
        'we reserve the right', 'all options on the table',
        'prepared to respond', 'will not hesitate',
        'conditional ceasefire', 'unless hezbollah withdraws',
        'if demands are not met', 'if negotiations fail',
    ],
    1: [
        'unless', 'provided that', 'on condition',
        'in response to', 'should the situation',
    ],
}


# ========================================
# SPECIFICITY SCORER
# ========================================

SPECIFIC_GEOGRAPHIES = [
    'beirut', 'south beirut', 'dahieh', 'southern suburb',
    'southern lebanon', 'south lebanon', 'litani', 'sidon', 'tyre',
    'bint jbeil', 'khiam', 'marjayoun', 'nabatieh',
    'kiryat shmona', 'metula', 'nahariya', 'upper galilee', 'haifa',
    'bekaa valley', 'baalbek', 'hermel', 'qalamoun',
    'blue line', 'border crossing', 'masna crossing',
    'hermon mountain', 'anti-lebanon mountains',
]

SPECIFIC_ASSETS = [
    'radwan force', 'anti-tank missile', 'precision missile',
    'drone swarm', 'rocket battery', 'missile battery',
    'weapons depot', 'ammunition depot', 'tunnel network',
    'iron dome', 'david sling', 'arrow missile',
    'french troops', 'italian peacekeepers', 'spanish peacekeepers',
    'us embassy beirut', 'embassy compound',
]

TIME_BOUNDED = [
    'within 24 hours', 'within 48 hours', 'within 72 hours',
    'by tomorrow', 'before the end of', 'in the coming hours',
    'imminent', 'within days', 'tonight', 'this week',
    'before friday', 'deadline',
]

OPERATIONAL_FRAMING = [
    'preparing to launch', 'positioned to strike', 'ready to fire',
    'forces deployed', 'troops massing', 'coordinated attack',
    'multi-front', 'simultaneous strike', 'saturation attack',
    'ground operation imminent', 'incursion planned',
]


def _score_specificity(text):
    """
    Score 0-10 how operationally specific the rhetoric is.
    Returns (score, breakdown_dict).
    """
    score = 0
    breakdown = {
        'named_geographies': [],
        'named_assets': [],
        'time_bounded': [],
        'operational_framing': [],
        'conditional_threats': [],
    }

    for geo in SPECIFIC_GEOGRAPHIES:
        if geo in text:
            breakdown['named_geographies'].append(geo)
            score += 1

    for asset in SPECIFIC_ASSETS:
        if asset in text:
            breakdown['named_assets'].append(asset)
            score += 1

    for tb in TIME_BOUNDED:
        if tb in text:
            breakdown['time_bounded'].append(tb)
            score += 2

    for op in OPERATIONAL_FRAMING:
        if op in text:
            breakdown['operational_framing'].append(op)
            score += 2

    for kw in CONDITIONAL_TRIGGERS.get(3, []):
        if kw in text:
            breakdown['conditional_threats'].append(kw)
            score += 2

    return min(score, 10), breakdown


# ========================================
# DELTA CALCULATION
# ========================================

def _compute_delta():
    """
    Read last 14 history entries, compare most recent to prior average.
    Returns delta dict.
    """
    try:
        if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
            return None
        resp = requests.get(
            f"{UPSTASH_REDIS_URL}/lrange/{RHETORIC_HISTORY_KEY}/0/13",
            headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
            timeout=5
        )
        raw = resp.json().get('result', [])
        entries = []
        for item in raw:
            try:
                entries.append(json.loads(item))
            except Exception:
                pass

        if len(entries) < 3:
            return {'direction': 'insufficient_data', 'entries_available': len(entries)}

        current = entries[0]
        prior = entries[1:]
        prior_scores = [e.get('score', 0) for e in prior]
        prior_levels = [e.get('level', 0) for e in prior]
        prior_avg_score = round(sum(prior_scores) / len(prior_scores), 1)
        prior_avg_level = round(sum(prior_levels) / len(prior_levels), 2)

        score_change = (current.get('score', 0)) - prior_avg_score
        level_change = round((current.get('level', 0)) - prior_avg_level, 2)

        if score_change > 10:
            direction = 'rising'
        elif score_change < -10:
            direction = 'falling'
        else:
            direction = 'stable'

        return {
            'direction': direction,
            'score_change': round(score_change, 1),
            'level_change': level_change,
            'current_score': current.get('score', 0),
            'prior_avg_score': prior_avg_score,
            'prior_avg_level': prior_avg_level,
            'vs_period': f'{len(prior)}-scan average',
        }
    except Exception as e:
        print(f"[Lebanon Rhetoric] Delta compute error: {e}")
        return None


# ========================================
# ACTOR BASELINE TRACKING
# ========================================

def _update_actor_baselines(actor_results, corpus_n=0):
    """
    Exponential moving average of statement SHARE (statements / classified
    articles) and max_level per actor. Stored in Redis as
    rhetoric_baseline:lebanon. 30-day TTL.

    v2.1.1: baselines are SHARE-based, not raw counts. Raw counts made a
    smaller corpus (3-day window, hard recency drop) read as "Hizballah went
    quiet" in the loudest week of the year. Old raw-count baselines carry no
    schema tag and are discarded, so the detector re-learns for 5 scans.
    """
    try:
        existing = _redis_get(BASELINE_KEY) or {}
        if existing.get('_schema') != BASELINE_SCHEMA:
            existing = {}
        updated = {'_schema': BASELINE_SCHEMA}
        alpha = 0.2
        denom = max(corpus_n, 1)

        for actor_id, ar in actor_results.items():
            current_statements = ar.get('statement_count', 0)
            current_share = current_statements / denom
            current_level = ar.get('max_escalation_level', 0)
            prev = existing.get(actor_id, {})

            if not prev:
                updated[actor_id] = {
                    'avg_share': round(current_share, 4),
                    'avg_statements': current_statements,
                    'avg_level': current_level,
                    'scans': 1,
                }
            else:
                scans = prev.get('scans', 1)
                updated[actor_id] = {
                    'avg_share': round(
                        alpha * current_share + (1 - alpha) * prev.get('avg_share', current_share), 4
                    ),
                    'avg_statements': round(
                        alpha * current_statements + (1 - alpha) * prev.get('avg_statements', current_statements), 2
                    ),
                    'avg_level': round(
                        alpha * current_level + (1 - alpha) * prev.get('avg_level', current_level), 3
                    ),
                    'scans': min(scans + 1, 999),
                }

        _redis_set(BASELINE_KEY, updated, ttl=30 * 24 * 3600)
        print(f"[Lebanon Rhetoric] ✅ Actor baselines updated (share-based, corpus {corpus_n})")
        return updated
    except Exception as e:
        print(f"[Lebanon Rhetoric] Baseline update error: {e}")
        return {}


def _detect_silence_anomalies(actor_results, baselines, corpus_n=0):
    """
    Flag actors whose SHARE of the corpus has fallen well below baseline.

    v2.1.1 guards (each one a false alarm seen live on 5 Dec 2026):
      - share-based, so a smaller corpus is not "silence";
      - corpus floor: under SILENCE_MIN_CORPUS classified articles the feeds
        are thin, and thin feeds are unread, not quiet;
      - an actor with a fresh (<48h) article at L1+ is talking, not silent;
      - needs 5 share-based scans of history before flagging.
    """
    anomalies = []
    try:
        if corpus_n < SILENCE_MIN_CORPUS:
            return anomalies
        now = datetime.now(timezone.utc)
        for actor_id, ar in actor_results.items():
            baseline = baselines.get(actor_id, {}) if isinstance(baselines, dict) else {}
            avg_share = baseline.get('avg_share', 0)
            scans = baseline.get('scans', 0)

            if scans < 5 or avg_share <= 0:
                continue
            expected = avg_share * corpus_n
            if expected < 3:
                continue

            # Talking right now? Then not silent, whatever the ratio says.
            fresh_loud = False
            for a in ar.get('top_articles', []) or []:
                try:
                    pub = datetime.fromisoformat(str(a.get('published', '')).replace('Z', '+00:00'))
                    if pub.tzinfo is None:
                        pub = pub.replace(tzinfo=timezone.utc)
                    if (now - pub).total_seconds() < 48 * 3600 and (a.get('escalation_level') or 0) >= 1:
                        fresh_loud = True
                        break
                except Exception:
                    continue
            if fresh_loud:
                continue

            actual = ar.get('statement_count', 0)
            if actual < expected * 0.30:
                pct_below = round((1 - actual / expected) * 100)
                actor_info = LEBANON_ACTORS.get(actor_id, {})
                anomalies.append({
                    'actor_id': actor_id,
                    'actor_name': actor_info.get('name', actor_id),
                    'actor_flag': actor_info.get('flag', ''),
                    'expected_statements': round(expected),
                    'actual_statements': actual,
                    'deviation': f'{pct_below}% below baseline share',
                    'signal': 'Unusual quiet — possible operational security or patron direction',
                })
                print(f"[Lebanon Rhetoric] 🔇 Silence anomaly: {actor_id} ({actual} vs expected {expected:.1f})")
    except Exception as e:
        print(f"[Lebanon Rhetoric] Silence detection error: {e}")
    return anomalies


# ========================================
# CROSS-THEATER COORDINATION
# ========================================

def _read_supply_exposure():
    """
    Lebanon's corridor exposure, read IN-PROCESS from corridor_dependence.

    Returns a dict that is ABSENCE-HONEST by construction:

      sensed=False  -> the corridor chain did not report. intensity is None,
                       state is 'unknown'. This is MISSING DATA, never calm.
                       A 0 here would read as "routes are fine", and we do not
                       know that -- we know only that we cannot see them.
      sensed=True   -> corridor_dependence actually resolved a route state.
                       intensity 0 means a genuinely OPEN corridor; 1-3 means
                       strained / impaired / blocked against Lebanon's
                       dependence share.

    The distinction between those two zeros is the entire reason the corridor
    module exists, and it is the same distinction that makes an FAA 403 read
    as unknown airspace rather than clear airspace.
    """
    base = {
        'present':        False,
        'sensed':         False,
        'intensity':      None,
        'state':          'unknown',
        'binding_hop':    None,
        'corridors':      [],
        'unverified':     False,
        'has_unread_hop': False,
        'structural':     SUPPLY_STRUCTURAL_NOTE,
        'read_at':        datetime.now(timezone.utc).isoformat(),
    }

    if not CORRIDOR_AVAILABLE:
        base['note'] = ('corridor_dependence is not installed on this backend -- '
                        'supply exposure is UNREAD, not clear.')
        return base

    try:
        payload = _corridor_read_all() or {}
    except Exception as e:
        base['note'] = (f'corridor_dependence read failed ({type(e).__name__}) -- '
                        f'supply exposure is UNREAD, not clear.')
        print(f'[Lebanon Rhetoric] Supply exposure read error: {str(e)[:120]}')
        return base

    rec = None
    for r in (payload.get('countries') or []):
        if r.get('country') == 'lebanon':
            rec = r
            break
    if rec is None:
        base['note'] = ('Lebanon is not listed in corridor_dependence -- supply '
                        'exposure is UNREAD, not clear.')
        return base

    base['present']        = True
    base['unverified']     = bool(rec.get('unverified_entries'))
    base['has_unread_hop'] = bool(rec.get('has_unread_hop'))

    # Every hop we can see, and the one actually binding (highest intensity).
    binding, corridors = None, []
    for com in (rec.get('commodities') or []):
        for hop in (com.get('hops') or []):
            corridors.append({
                'commodity':      com.get('commodity'),
                'corridor':       hop.get('corridor'),
                'corridor_state': hop.get('corridor_state'),
                'share':          hop.get('share'),
                'intensity':      hop.get('intensity'),
            })
            if hop.get('intensity') is None:
                continue
            if binding is None or hop['intensity'] > binding.get('intensity', -1):
                binding = {**hop, 'commodity': com.get('commodity')}
    base['corridors'] = corridors

    sensed = bool(rec.get('sensed')) and rec.get('intensity') is not None
    if not sensed:
        base['note'] = ('Corridor chain did not report for Lebanon this cycle. '
                        'This is MISSING DATA -- the routes are unread, not open. '
                        'Expected until a corridor leading instrument fires.')
        print('[Lebanon Rhetoric] Supply exposure: UNSENSED '
              '(unread corridor chain -- not calm)')
        return base

    base['sensed']      = True
    base['intensity']   = rec.get('intensity')
    base['state']       = (binding or {}).get('corridor_state', 'sensed')
    base['binding_hop'] = binding

    if binding:
        share = binding.get('share')
        share_txt = f"{share:.0%}" if isinstance(share, (int, float)) else 'unknown share'
        base['note'] = (
            f"{binding.get('commodity', 'supply')} via {binding.get('corridor')} "
            f"reads {binding.get('corridor_state')}; Lebanon depends on it for "
            f"{share_txt} of that commodity. Intensity L{base['intensity']} on the "
            f"0-3 ladder. Supply observation only -- carries no weight in the "
            f"escalation ladder or any actor score."
        )
    else:
        base['note'] = (f"Corridor chain sensed at intensity L{base['intensity']} "
                        f"but no single binding hop resolved.")

    if base['unverified']:
        base['note'] += (' DRAFT dependence share -- pending analyst verification.')
    if base['has_unread_hop']:
        base['note'] += (' One hop in this chain has no writer and is UNREAD; the '
                         'reading below it is partial.')

    print(f"[Lebanon Rhetoric] Supply exposure: SENSED L{base['intensity']} "
          f"({base['state']})")
    return base


def _write_crosstheater_signal(result):
    """
    Write Lebanon's fingerprint to the shared cross-theater Redis key.
    All trackers read/write this key.
    """
    try:
        existing = _redis_get(CROSSTHEATER_KEY) or {}

        top_phrases = []
        for sig in result.get('coordination_alerts', [])[:3]:
            msg = sig.get('message', '')
            if msg:
                top_phrases.append(msg[:60])
        for ct in result.get('conditional_threats', [])[:3]:
            if ct.get('phrase'):
                top_phrases.append(ct['phrase'])

        named_targets = []
        actors = result.get('actors', {})
        for actor_id in ['hezbollah_military', 'hezbollah_political']:
            for art in actors.get(actor_id, {}).get('top_articles', [])[:3]:
                title_lower = art.get('title', '').lower()
                for geo in SPECIFIC_GEOGRAPHIES:
                    if geo in title_lower and geo not in named_targets:
                        named_targets.append(geo)

        existing['lebanon'] = {
            'ts': datetime.now(timezone.utc).isoformat(),
            'theatre': 'Lebanon',
            'level': result.get('theatre_escalation_level', 0),
            'score': result.get('rhetoric_score', 0),
            'theatre_score': result.get('rhetoric_score', 0),
            'ground_ops_level': result.get('ground_ops_level', 0),
            'rockets_level': result.get('rockets_level', 0),
            'top_phrases': top_phrases[:5],
            'named_targets': named_targets[:8],
            'actor_levels': {
                aid: actors.get(aid, {}).get('max_escalation_level', 0)
                for aid in ['hezbollah_political', 'hezbollah_military', 'iran_lebanon']
            },
            'specificity_score': result.get('specificity_score', 0),
            # ── DIPLOMATIC TRACK FINGERPRINT ──
            # Other trackers (Israel, Iran) read this to factor Lebanon's
            # diplomatic posture into their own scores.
            'diplomatic_active': result.get('diplomatic_track_active', False),
            'ceasefire_level': result.get('ceasefire_level', 0),
            'diplomatic_modifier': result.get('diplomatic_modifier', 0),
            'diplomatic_label': result.get('diplomatic_label_detailed', 'Quiet'),
            # ── SUPPLY EXPOSURE (Oct 4 2026) ──
            # Emitted once here, consumed by anyone walking this dict (Israel
            # reads fingerprints['lebanon'] already). Carries its own sensed
            # flag, so a consumer can never read an unread corridor as an open
            # one. Deliberately NOT folded into 'level' -- that field is the
            # escalation ladder and a wheat route is not an escalation.
            'supply_exposure': result.get('supply_exposure'),
        }

        _redis_set(CROSSTHEATER_KEY, existing, ttl=8 * 3600)
        print(f"[Lebanon Rhetoric] ✅ Cross-theater fingerprint written")

        # ── v2.3.4 (Dec 5 2026): Lebanon on the HIZBALLAH wheel ──
        # Hizballah is now a sub-hub of Iran (spoke_wheel_reader v1.7.0): a spoke
        # on the Iran wheel that runs its own rim (Lebanon, the Tri-Border Area,
        # Venezuela...). Lebanon is its home base. The level is Hizballah's OWN
        # (military / political actors), never the Lebanon theatre level.
        try:
            _hz = {aid: actors.get(aid, {}).get('max_escalation_level', 0) or 0
                   for aid in ('hezbollah_military', 'hezbollah_political')}
            _hz_lv = int(max(_hz.values()) if _hz else 0)
            # Dec 31 2026: a lit line shows a headline, its outlet and its link (group_quote.py).
            # The stories that set the level come first. Lebanon's own level does not move.
            _arts = [_named_paper(a) for aid in _hz for a in (actors.get(aid, {}).get('top_articles') or [])]
            _line = {
                'ts': datetime.now(timezone.utc).isoformat(),
                'hub': 'hizballah', 'country': 'lebanon', 'level': _hz_lv,
                'node_class': 'home_base', 'relationship': 'home_base',
                'actor_levels': _hz,
                'top_signal': 'Lebanon: no act or threat by Hizballah stands out this week.',
                'why': 'Hizballah\'s home base: its military wing, its political party and its constituency.',
                'theatre_level': result.get('theatre_escalation_level', 0),
                'source': 'rhetoric_tracker (Lebanon)',
            }
            import group_quote
            _redis_set('spoke:hizballah:lebanon', group_quote.put(_line, _arts, 'hizballah', 'lebanon', 'Lebanon', 'Hizballah'), ttl=30 * 3600)
        except Exception as _e:
            print(f"[Lebanon Rhetoric] Hizballah spoke write error: {_e}")
        # Dec 28 2026: Hizballah's leader is attacked: Lebanon's lines on the Israel and Iran wheels
        # name the event while it counts. No level in Israel or Iran changes (lebanon_officials_rule.py).
        for _hub, _line in ((result.get('l5_rule') or {}).get('official_lines') or {}).items():
            _redis_set('spoke:%s:lebanon' % _hub, dict(_line, ts=datetime.now(timezone.utc).isoformat()), ttl=30 * 3600)
    except Exception as e:
        print(f"[Lebanon Rhetoric] Cross-theater write error: {e}")


def _write_crosstheater_framework(result):
    """
    Slice 3 -- merge Lebanon's Trilateral Framework de-linking posture into the
    shared cross-theater Redis slice AFTER interpretation is computed (the band is
    not known at the earlier _write_crosstheater_signal call). The Iran wheel reads
    this to factor whether Lebanon -- a proxy spoke -- is de-linking from the Iran
    axis under the signed sovereignty framework.

    Absence-honest: only an Implementing band genuinely pulls the spoke loose;
    Contested is partial; Stalled/Collapsing leave Lebanon a full-weight proxy.
    """
    try:
        interp = result.get('interpretation') or {}
        fi = interp.get('framework_implementation') or {}
        fw = result.get('framework_signals') or {}
        if not fi.get('band'):
            return
        band = fi['band']
        delink = {'Implementing': 'active', 'Contested': 'partial',
                  'Stalled': 'none', 'Collapsing': 'none'}.get(band, 'none')
        existing = _redis_get(CROSSTHEATER_KEY) or {}
        leb = existing.get('lebanon')
        if not isinstance(leb, dict):
            return
        leb['framework_signed']            = True
        leb['framework_band']              = band
        leb['framework_gate']              = fi.get('gate', 'closed')
        leb['spoke_delinking']             = delink
        leb['sovereignty_trajectory']      = fi.get('sovereignty_trajectory', '')
        leb['hezbollah_framework_posture'] = fw.get('hezbollah_posture', 'reject')
        existing['lebanon'] = leb
        _redis_set(CROSSTHEATER_KEY, existing, ttl=8 * 3600)
        print(f"[Lebanon Rhetoric] Framework fingerprint merged (band={band}, delink={delink})")
    except Exception as e:
        print(f"[Lebanon Rhetoric] Framework fingerprint merge error: {e}")


def _detect_crosstheater_coordination():
    """
    Read all theater fingerprints and detect simultaneous elevation,
    target convergence, and phrase synchronization.
    Gracefully handles missing theaters.
    """
    findings = []
    try:
        fingerprints = _redis_get(CROSSTHEATER_KEY) or {}

        if len(fingerprints) < 2:
            return []

        now = datetime.now(timezone.utc)
        fresh = {}
        for name, fp in fingerprints.items():
            try:
                fp_age = (now - datetime.fromisoformat(fp['ts'])).total_seconds() / 3600
                if fp_age <= 14:
                    fresh[name] = fp
            except Exception:
                pass

        if len(fresh) < 2:
            return []

        expected = ['yemen', 'iraq', 'lebanon', 'iran', 'israel']
        missing = [t for t in expected if t not in fresh]
        if missing:
            print(f"[CrossTheater] Note: {missing} fingerprints not yet available")

        # Check 1: Simultaneous elevation across proxy theaters
        proxy_theaters = {k: v for k, v in fresh.items() if k in ['yemen', 'iraq', 'lebanon']}
        if len(proxy_theaters) >= 2:
            elevated = {k: v for k, v in proxy_theaters.items() if v.get('level', 0) >= 2}
            if len(elevated) >= 2:
                avg_level = round(sum(v['level'] for v in elevated.values()) / len(elevated), 1)
                findings.append({
                    'type': 'simultaneous_elevation',
                    'message': f"Simultaneous elevated rhetoric across {len(elevated)} Iran-aligned theaters",
                    'theaters': list(elevated.keys()),
                    'avg_level': avg_level,
                    'confidence': min(len(elevated) * 30, 90),
                    'signal': 'Multi-theater coordination possible — watch for synchronized operations',
                    'missing_theaters': missing,
                })

        # Check 2: Named target convergence
        all_targets = {}
        for name, fp in fresh.items():
            for target in fp.get('named_targets', []):
                all_targets.setdefault(target, []).append(name)
        shared_targets = {t: ts for t, ts in all_targets.items() if len(ts) >= 2}
        if shared_targets:
            findings.append({
                'type': 'target_convergence',
                'message': 'Shared target references across multiple theaters',
                'shared_targets': shared_targets,
                'confidence': min(len(shared_targets) * 25, 85),
                'signal': 'Multiple theaters referencing same targets — possible coordinated targeting',
                'missing_theaters': missing,
            })

        # Check 3: Phrase synchronization
        all_phrases = {}
        for name, fp in fresh.items():
            for phrase in fp.get('top_phrases', []):
                phrase_key = phrase[:30].lower()
                all_phrases.setdefault(phrase_key, []).append(name)
        shared_phrases = {p: t for p, t in all_phrases.items() if len(t) >= 2}
        if shared_phrases:
            findings.append({
                'type': 'phrase_synchronization',
                'message': f"Synchronized language across {len(set(t for ts in shared_phrases.values() for t in ts))} theaters",
                'shared_phrases': list(shared_phrases.keys())[:5],
                'confidence': min(len(shared_phrases) * 20, 80),
                'signal': 'Similar framing across theaters within 14h — narrative coordination signal',
                'missing_theaters': missing,
            })

    except Exception as e:
        print(f"[Lebanon Rhetoric] Cross-theater detection error: {e}")

    return findings


# ========================================
# DATA FETCHING
# ========================================

def _named_paper(item):
    """A story as the Hizballah line quotes it: the paper that printed it, not our saved search.

    Some feeds here are searches with a name of their own ("Ravid \u2014 Hezbollah Lebanon").
    The paper is at the end of the title: "... killing | World News - Hindustan Times"."""
    out = dict(item) if isinstance(item, dict) else {}
    if ' \u2014 ' in str(out.get('source') or ''):
        out['source'] = ''                                 # group_quote then reads the paper from the title
    out['title'] = re.sub(r'\s+\|\s+[\w &-]{0,24}\bNews(?=\s+-\s+\S)', '', str(out.get('title') or ''))
    return out


def _fetch_rss(feed_url, source_name, max_items=20):
    articles = []
    try:
        response = requests.get(feed_url, timeout=15, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36',
            'Accept': 'application/rss+xml, application/xml, text/xml, application/atom+xml, */*',
            'Accept-Language': 'en-US,en;q=0.9,ar;q=0.7,he;q=0.5,fa;q=0.3',
            'Cache-Control': 'no-cache',
        })
        if response.status_code != 200:
            return []
        try:
            root = ET.fromstring(response.content)
        except ET.ParseError as e:
            # When response isn't valid XML, peek at the first bytes to
            # distinguish "feed returned HTML" (block/challenge/wrong path)
            # from "feed returned malformed XML" — different remediation.
            preview = response.text[:120].replace('\n', ' ').strip()
            if '<html' in preview.lower() or '<!doctype' in preview.lower():
                print(f"[Rhetoric RSS] {source_name}: returned HTML not RSS (likely blocked/wrong path) — preview: {preview[:80]}")
            else:
                print(f"[Rhetoric RSS] {source_name}: XML parse error: {e}")
            return []
        for item in root.findall('.//item')[:max_items]:
            title_elem = item.find('title')
            link_elem  = item.find('link')
            pub_elem   = item.find('pubDate')
            desc_elem  = item.find('description')
            if title_elem is None:
                continue
            pub_date = ''
            if pub_elem is not None and pub_elem.text:
                try:
                    pub_date = parsedate_to_datetime(pub_elem.text).isoformat()
                except:
                    pub_date = datetime.now(timezone.utc).isoformat()
            desc = ''
            if desc_elem is not None and desc_elem.text:
                desc = re.sub(r'<[^>]+>', '', desc_elem.text)[:500]
            articles.append({
                'title': title_elem.text or '',
                'description': desc,
                'url': link_elem.text if link_elem is not None else '',
                'publishedAt': pub_date,
                'source': source_name,
                'content': desc,
            })
    except Exception as e:
        print(f"[Rhetoric RSS] {source_name} error: {str(e)[:100]}")
    return articles


# Corpus denominator for the tempo emitter. The feed table lives INSIDE
# fetch_lebanon_articles() as a local, so the emitter's len(RHETORIC_RSS_FEEDS)
# referenced a name that never existed -- raising NameError on every scan,
# swallowed by a non-fatal except, meaning tempo:hezbollah:counts was NEVER
# written and the hezbollah baseline never accumulated a single day.
# Set at first fetch so the denominator is real rather than guessed.
RHETORIC_FEED_COUNT = 0


# Dec 26 2026: the L5 rule needs airport news, and no search below asks for it. On Dec 26
# at least eight outlets reported that Beirut airport would stop flights; the scan held none.
# Free searches. Only the airport rule reads them, so they change no other level or score.
# Dec 27 2026: two more for Qlayaat (Rene Mouawad), the second airport. L5 needs both to be out.
AIRPORT_NEWS = {
    'Beirut airport news':      'https://news.google.com/rss/search?q=%22Beirut+airport%22&hl=en&gl=US&ceid=US:en',
    'Beirut airport news (AR)': 'https://news.google.com/rss/search?q=%22%D9%85%D8%B7%D8%A7%D8%B1+%D8%A8%D9%8A%D8%B1%D9%88%D8%AA%22&hl=ar&gl=LB&ceid=LB:ar',
    'Qlayaat airport news':      'https://news.google.com/rss/search?q=%28%22Qlayaat+airport%22+OR+%22Rene+Mouawad+airport%22+OR+%22Qleiat+airport%22+OR+%22Kleyat+airport%22%29&hl=en&gl=US&ceid=US:en',
    'Qlayaat airport news (AR)': 'https://news.google.com/rss/search?q=%28%22%D9%85%D8%B7%D8%A7%D8%B1+%D8%A7%D9%84%D9%82%D9%84%D9%8A%D8%B9%D8%A7%D8%AA%22+OR+%22%D9%85%D8%B7%D8%A7%D8%B1+%D8%B1%D9%8A%D9%86%D9%8A%D9%87+%D9%85%D8%B9%D9%88%D8%B6%22%29&hl=ar&gl=LB&ceid=LB:ar',
}


def fetch_airport_news():
    out = []
    for name, url in AIRPORT_NEWS.items():
        try:
            out.extend(_fetch_rss(_ER.fresh_url(url, 2), name, 60))
        except Exception as e:
            print(f"[Lebanon Rhetoric] {name} skipped: {str(e)[:80]}")
    return out


# Dec 28 2026: blasts, seized explosives, plots and blocked inspections inside Lebanon
# (lebanon_weapons_watch.py). Two free searches. Only that card reads them, and it sets no level.
WEAPONS_NEWS = {
    'Lebanon explosives news':      'https://news.google.com/rss/search?q=%28Beirut+OR+Lebanon%29+%28explosion+OR+blast+OR+explosives+OR+%22car+bomb%22+OR+%22arms+depot%22+OR+%22assassination+plot%22%29&hl=en&gl=US&ceid=US:en',
    'Lebanon explosives news (AR)': 'https://news.google.com/rss/search?q=%28%D9%84%D8%A8%D9%86%D8%A7%D9%86+OR+%D8%A8%D9%8A%D8%B1%D9%88%D8%AA+OR+%D8%A7%D9%84%D8%B6%D8%A7%D8%AD%D9%8A%D8%A9%29+%28%D8%A7%D9%86%D9%81%D8%AC%D8%A7%D8%B1+OR+%D9%85%D8%AA%D9%81%D8%AC%D8%B1%D8%A7%D8%AA+OR+%22%D8%B3%D9%8A%D8%A7%D8%B1%D8%A9+%D9%85%D9%81%D8%AE%D8%AE%D8%A9%22+OR+%22%D9%85%D8%AE%D8%B2%D9%86+%D8%A3%D8%B3%D9%84%D8%AD%D8%A9%22+OR+%22%D9%81%D9%88%D8%AC+%D8%A7%D9%84%D9%87%D9%86%D8%AF%D8%B3%D8%A9%22+OR+%22%D9%85%D8%AE%D8%B7%D8%B7+%D8%A7%D8%BA%D8%AA%D9%8A%D8%A7%D9%84%22%29&hl=ar&gl=LB&ceid=LB:ar',
}


def read_weapons_watch(fresh_articles):
    """The card "hidden explosives inside Lebanon". Its week of reports is stored apart from the level evidence."""
    try:
        found = []
        for name, url in WEAPONS_NEWS.items():
            found += _fetch_rss(_ER.fresh_url(url, 2), name, 60)
        reports = []
        for a in list(fresh_articles) + _ER.fresh(found, 'Lebanon explosives news')[0]:
            outlet = _ER.outlet_of(a)
            reports.append(_ARMS.report(_ER.headline_of(a), a.get('url'), _parse_pub_date(a.get('publishedAt')), outlet, _outlet_display(a, outlet)))
        stored = _redis_get(_ARMS.STORE_KEY) or {}
        kept = _ARMS.keep(stored.get('reports'), reports)
        card = _ARMS.state(kept, starts=stored.get('starts'))
        _redis_set(_ARMS.STORE_KEY, {'reports': kept, 'starts': _ARMS.remember(stored.get('starts'), card), 'saved_at': datetime.now(timezone.utc).isoformat()}, ttl=_ARMS.DAYS * 24 * 3600)
        return card
    except Exception as e:
        print(f"[Lebanon Rhetoric] weapons watch skipped: {str(e)[:120]}")
        return {'on': False, 'level_effect': 'none', 'error': str(e)[:120]}


def read_north_strike(fresh_articles):
    """Dec 31 2026: an Israeli strike in north Lebanon (lebanon_north_watch.py): what was hit, who claims what, why it
    matters. It reads the news that this scan already has, and sets no level."""
    try:
        reports = []
        for a in fresh_articles:
            outlet = _ER.outlet_of(a)
            reports.append(_NORTH.report(_ER.headline_of(a), a.get('url'), _parse_pub_date(a.get('publishedAt')), outlet, _outlet_display(a, outlet)))
        stored = _redis_get(_NORTH.STORE_KEY) or {}
        kept = _NORTH.keep(stored.get('reports'), reports)
        card = _NORTH.state(kept, starts=stored.get('starts'))
        _redis_set(_NORTH.STORE_KEY, {'reports': kept, 'starts': _NORTH.remember(stored.get('starts'), card), 'saved_at': datetime.now(timezone.utc).isoformat()}, ttl=2 * _NORTH.DAYS * 24 * 3600)
        return card
    except Exception as e:
        print(f"[Lebanon Rhetoric] north strike skipped: {str(e)[:120]}")
        return dict(_NORTH.OFF, error=str(e)[:120])


def read_strike_map(fresh_articles, weapons_card):
    """Jan 1 2027: strikes and explosions by area and day (lebanon_strike_map.py), for a card with a map. It reads the
    news that this scan already has, and sets no level."""
    try:
        reports = []
        for a in fresh_articles:
            outlet = _ER.outlet_of(a)
            reports.append(_MAP.report(_ER.headline_of(a), a.get('url'), _parse_pub_date(a.get('publishedAt')), outlet, _outlet_display(a, outlet)))
        stored = _redis_get(_MAP.STORE_KEY) or {}
        kept, blasts = _MAP.keep(stored.get('reports'), reports), _MAP.blasts(weapons_card, stored.get('blasts'))
        card = _MAP.state(kept, blasts, card=weapons_card, read_news=bool(fresh_articles))
        _redis_set(_MAP.STORE_KEY, {'reports': kept, 'blasts': blasts, 'saved_at': datetime.now(timezone.utc).isoformat()}, ttl=(_MAP.DAYS + 5) * 24 * 3600)
        return card
    except Exception as e:
        print(f"[Lebanon Rhetoric] strike map skipped: {str(e)[:120]}")
        return {'on': False, 'level_effect': 'none', 'error': str(e)[:120]}


def read_for_l5(article, scan_ev):
    """One headline for the airport and army rule (lebanon_l5_rule.py), kept with its cause.
    A headline can give a fact about each of Lebanon's two airports."""
    outlet, dt = _ER.outlet_of(article), _parse_pub_date(article.get('publishedAt'))
    head, own = _ER.headline_of(article), _L5.own_date(article.get('url'), dt)      # own: not Google's date
    for thread, cause, more in _L5.read(head, article.get('description'), (dt or datetime.now(timezone.utc)).year, outlet, dt):
        put_evidence(scan_ev, thread, _L5.LEVEL if thread in (_L5.ARMED, _L5.QLAYAAT_OUT) else 4, outlet,
                     dict(_evidence_item(article, outlet), cause=cause, own=own, now=_L5.says_now(head), **more))
    # Dec 27 2026: six more events that bring L5 (lebanon_war_rules.py): an invasion, war,
    # 100 killed in a day, Iranian or Syrian forces fighting in Lebanon, fighting in Beirut.
    for thread, _, _ in _WAR.read(head, article.get('description'), (dt or datetime.now(timezone.utc)).year, outlet, dt):
        put_evidence(scan_ev, thread, _WAR.LEVEL, outlet, dict(_evidence_item(article, outlet), own=own))
    line = _WAR.read_litani(head, (dt or datetime.now(timezone.utc)).year)      # a red line, not a level
    if line:
        put_evidence(scan_ev, line, 3, outlet, dict(_evidence_item(article, outlet), own=own))
    # Dec 31 2026: the UN force. Its planned departure is no alarm; this keeps the reports that are. A red line, no level.
    line = _UNIFIL.read(head, dt)
    if line and line != _UNIFIL.GONE:
        put_evidence(scan_ev, line, 3, outlet, dict(_evidence_item(article, outlet), own=own))
    # Dec 28 2026: attacks on senior officials, foreign ambassadors and the UN's top people in Lebanon.
    for thread, who in _OFFICIAL.read(head, article.get('description'), (dt or datetime.now(timezone.utc)).year, outlet, dt):
        put_evidence(scan_ev, thread, _OFFICIAL.LEVELS[thread], outlet, dict(_evidence_item(article, outlet), own=own, official=who))


def fetch_lebanon_articles(days=3):
    global RHETORIC_FEED_COUNT
    all_articles = []

    # RSS Feeds — expanded for France, Cyprus, Syria border
    rss_feeds = {
        # ── Lebanese domestic sources (NEW) ──────────────────────
        # Naharnet/LBCI/Lebanon24 direct RSS endpoints return HTML challenges,
        # not XML. Routed via Google News RSS for reliability — same pattern
        # as Barak Ravid bylines below.
        'Naharnet':           'https://news.google.com/rss/search?q=site:naharnet.com&hl=en&gl=US&ceid=US:en',
        'LBCI (EN)':          'https://news.google.com/rss/search?q=site:lbcgroup.tv&hl=en&gl=US&ceid=US:en',
        # Nov 11 2026: these three direct feeds never delivered an item (feed
        # health: 50 checks, 0 items). Google News route, same as Naharnet.
        'MTV Lebanon':        'https://news.google.com/rss/search?q=site:mtv.com.lb&hl=en&gl=US&ceid=US:en',
        'L\'Orient Today':    'https://news.google.com/rss/search?q=site:today.lorientlejour.com&hl=en&gl=US&ceid=US:en',
        'The961':             'https://news.google.com/rss/search?q=site:the961.com&hl=en&gl=US&ceid=US:en',
        'An-Nahar (AR)':      'https://www.annahar.com/rss',
        # ── Regional Arabic (NEW) ─────────────────────────────────
        'Lebanon24 (AR)':     'https://news.google.com/rss/search?q=site:lebanon24.com&hl=ar&gl=LB&ceid=LB:ar',
        'NNA Lebanon':        'https://news.google.com/rss/search?q=site:nna-leb.gov.lb&hl=en&gl=US&ceid=US:en',
        # v2.4.2 (Dec 26 2026): two free Gulf outlets that report Israeli strikes
        # on Hizballah, so the two-outlet rule can see a strike that only
        # Naharnet carried before (the Dec 23 Bekaa strike).
        'Asharq Al-Awsat':    'https://news.google.com/rss/search?q=site:english.aawsat.com+lebanon+OR+hezbollah&hl=en&gl=US&ceid=US:en',
        'Al Arabiya':         'https://news.google.com/rss/search?q=site:english.alarabiya.net+lebanon+OR+hezbollah&hl=en&gl=US&ceid=US:en',
        # ── Existing sources ──────────────────────────────────────
        'Al-Manar (EN)':      'https://news.google.com/rss/search?q=site:english.almanar.com.lb&hl=en&gl=US&ceid=US:en',
        'Al-Manar (AR)':      'https://news.google.com/rss/search?q=site:almanar.com.lb&hl=ar&gl=LB&ceid=LB:ar',
        'UN News (Lebanon)':  'https://news.un.org/feed/subscribe/en/news/region/middle-east/feed/rss.xml',
        'MEMRI':              'https://news.google.com/rss/search?q=site:memri.org&hl=en&gl=US&ceid=US:en',
        'Iran Wire (EN)':     'https://iranwire.com/en/feed/',
        'Times of Israel':    'https://news.google.com/rss/search?q=site:timesofisrael.com&hl=en&gl=US&ceid=US:en',
        # i24NEWS direct RSS returns HTML — routed via Google News
        'i24NEWS':            'https://news.google.com/rss/search?q=site:i24news.tv&hl=en&gl=US&ceid=US:en',
        'Jerusalem Post':     'https://news.google.com/rss/search?q=site:jpost.com&hl=en&gl=US&ceid=US:en',
        'Le Monde (FR)':      'https://www.lemonde.fr/rss/une.xml',
        'France24 (EN)':      'https://www.france24.com/en/rss',
        # ── Barak Ravid — first-mover Lebanon/Hezbollah journalist (v2.1) ──
        # Google News RSS targeting his bylines + Hebrew translations.
        # Ravid consistently breaks Lebanon ceasefire / Hezbollah / US-Lebanon
        # diplomatic scoops hours before wire services pick them up.
        'Ravid — Axios General':      'https://news.google.com/rss/search?q=%22Barak+Ravid%22+Axios&hl=en&gl=US&ceid=US:en',
        'Ravid — Hezbollah Lebanon':  'https://news.google.com/rss/search?q=%22Barak+Ravid%22+Hezbollah+Lebanon&hl=en&gl=US&ceid=US:en',
        'Ravid — Ceasefire':          'https://news.google.com/rss/search?q=%22Barak+Ravid%22+ceasefire&hl=en&gl=US&ceid=US:en',
        'Ravid — Trump Lebanon':      'https://news.google.com/rss/search?q=%22Barak+Ravid%22+Trump+Lebanon&hl=en&gl=US&ceid=US:en',
        'Ravid — Hebrew Lebanon':     'https://news.google.com/rss/search?q=%22%D7%91%D7%A8%D7%A7+%D7%A8%D7%91%D7%99%D7%93%22+%D7%9C%D7%91%D7%A0%D7%95%D7%9F&hl=iw&gl=IL&ceid=IL:iw',
    }
    if not RHETORIC_FEED_COUNT:
        RHETORIC_FEED_COUNT = len(rss_feeds)

    for name, url in rss_feeds.items():
        # v2.4.0: Google News searches ask for this week only (evidence_rules.fresh_url)
        articles = _fetch_rss(_ER.fresh_url(url), name)
        all_articles.extend(articles)
        time.sleep(0.3)

    print(f"[Rhetoric] RSS: {len(all_articles)} articles from {len(rss_feeds)} feeds")

    # GDELT — expanded with Syria border + France + Cyprus queries
    gdelt_queries = {
        'eng': [
            'hezbollah OR lebanon OR "southern lebanon"',
            'hezbollah OR nasrallah OR "naim qassem"',
            'israel hezbollah OR idf lebanon',
            'unifil OR "resolution 1701"',
            # v2.2: Direct Israel-Lebanon talks (April 2026 breakthrough)
            'israel lebanon direct talks washington',
            'leiter issa hamadeh state department lebanon',
            'israel lebanon negotiations peace washington',
            'hezbollah rockets volley barrage israel',
            'israel infrastructure strike lebanon threat',
            'israel warns lebanon government posture',
            'lebanon ceasefire violation rockets',
            'israel northern border rockets galilee',
            'beirut strike israel warns',
            # v2.0: Syria border
            'syria border lebanon buildup hts',
            'weapons smuggling hezbollah syria lebanon',
            'hts advance lebanon border',
            'bekaa valley weapons transfer',
            # v2.0: France + Cyprus diplomacy
            'france lebanon ceasefire macron',
            'cyprus talks lebanon negotiations',
            'france mediates hezbollah israel',
            'paris initiative lebanon peace',
            # v2.2: Direct talks
            'israel lebanon direct talks state department',
            'ambassador leiter lebanon talks',
            'michel issa lebanon negotiations',
            'nawaf hamadeh washington talks',
            'israel open peace negotiations lebanon',
            'netanyahu authorize direct talks lebanon',
        ],
        'ara': [
            'حزب الله OR لبنان',
            'المقاومة الإسلامية لبنان',
            'سوريا لبنان حدود',
            'فرنسا لبنان',
            # v2.1: Arabic ground ops — Israeli forces in south Lebanon
            'قوات إسرائيلية جنوب لبنان',
            'توغل إسرائيلي لبنان',
            'جنود إسرائيليون لبنان',
            'اجتياح إسرائيلي لبنان',
            'تمركز إسرائيلي لبنان',
            'نقاط إسرائيلية جنوب لبنان',
            'قوات الاحتلال لبنان',
            'الجيش الإسرائيلي داخل لبنان',
            # v2.2: Internal security / coup plot signals (NEW)
            'انقلاب لبنان حزب الله',
            'السراي الحكومي بيروت حصار',
            'نواف سلام اغتيال OR اعتقال',
            'الحرس الثوري بيروت',
            'حزب الله بيروت احتلال',
            'أمن الدولة لبنان تواطؤ',
            'جوزيف عون استقالة OR اغتيال',
            'انتفاضة شيعية لبنان',
            'فرنجية الحرس الثوري رئاسة',
        ],
        'heb': [
            'חיזבאללה OR לבנון',
            'גבול צפון OR פיקוד צפון',
            # v2.1: Hebrew ground ops — IDF positions/presence in Lebanon
            'כוחות צה"ל בלבנון',
            'חיילים בלבנון',
            'נקודות עמידה לבנון',
            'כוחות בדרום לבנון',
            'התמקמות בלבנון',
            'עמדות בלבנון',
            'פעילות קרקעית לבנון',
            'כיבוש דרום לבנון',
            'נוכחות צבאית לבנון',
            'צה"ל שוהה בלבנון',
            # v2.2: Beirut strikes — IDF airstrikes on Beirut/Dahiyeh
            'תקיפה בביירות',
            'ביירות הפצצה',
            'צה"ל תקף ביירות',
            'פגיעה בדהיה',
            'ביירות מרכז תקיפה',
            # v2.2: Casualties + healthcare (Hebrew MoPH reporting via Hebrew OSINT)
            'הרוגים ופצועים לבנון',
            'קורבנות לבנון',
            'בית חולים לבנון תקיפה',
            'עובדי בריאות נהרגו',
            # v2.2: Ceasefire / negotiations Hebrew signals
            'הפסקת אש לבנון',
            'שיחות ישירות ישראל לבנון',
            'הסכם לבנון ישראל',
            'נסיגת צה"ל לבנון',
            # v2.2: Hezbollah rockets into Israel (Hebrew alert sources)
            'רקטות מלבנון לישראל',
            'ירי מלבנון',
            'קריית שמונה רקטות',
            'אזעקות בצפון',
        ],
        'fas': [
            # v2.0: original
            'حزب‌الله OR لبنان',
            # v2.2: IRGC direction + Quds Force Lebanon signals
            'سپاه قدس لبنان',           # Quds Force Lebanon
            'سپاه پاسداران لبنان',      # IRGC Lebanon
            'فرماندهی حزب‌الله',         # Hezbollah command
            'محور مقاومت لبنان',         # Axis of Resistance Lebanon
            # v2.2: Operational direction signals
            'دستور ایران حزب‌الله',      # Iran orders Hezbollah
            'هدایت ایران لبنان',          # Iran directing Lebanon
            'عملیات لبنان ایران',         # Lebanon Iran operations
            'پشتیبانی ایران مقاومت',     # Iran support resistance
            # v2.2: Martyrdom / commander killed signals (IDF kills IRGC in Lebanon)
            'شهادت فرمانده قدس',         # Martyrdom Quds commander
            'فرمانده سپاه لبنان',         # IRGC commander Lebanon
            'شهید لبنان سپاه',            # Martyr Lebanon IRGC
            # v2.2: Ceasefire / negotiations Iranian framing
            'آتش‌بس لبنان',              # Lebanon ceasefire
            'مذاکرات لبنان ایران',        # Lebanon Iran negotiations
            'حمایت ایران لبنان',          # Iran support Lebanon
            # v2.2: Hezbollah rearmament / resupply signals
            'تسلیح حزب‌الله',            # Hezbollah arming
            'تجهیز مقاومت لبنان',        # Equipping Lebanon resistance
        ],
    }

    # Oct 18 2026 -- ROUTED THROUGH gdelt_gateway. This loop fired every query
    # directly (60s timeout, 2 attempts, 0.5s apart) from the same IP as every
    # other module. The queries are now REGISTERED with the trickle, which keeps
    # them warm in the shared cache; the scan mostly READS. Language is passed
    # as a code and the gateway puts sourcelang:<name> INSIDE the query, where
    # GDELT reads it (the old URL parameter was ignored -- no filtering at all).
    if _trickle_register and _GDELT_GATEWAY:
        try:
            _trickle_register('lebanon', [{'query': q, 'language': l, 'timespan': f'{days}d', 'maxrecords': 30}
                                            for l, qs in gdelt_queries.items() for q in qs])
        except Exception as _e:
            print(f"[Lebanon Rhetoric] trickle registration failed (non-fatal): {str(_e)[:80]}")
    gdelt_count = 0
    _gd_total = _gd_sensed = _gd_cached = 0
    _gd_not = {}
    for lang, queries in (gdelt_queries.items() if _GDELT_GATEWAY else []):
        for query in queries:
            _gd_total += 1
            try:
                raw, probe = _gw_fetch_probed(query, language=lang, timespan=f'{days}d',
                                              maxrecords=30, label=f'lebanon/{lang}')
                if probe.get('sensed'):
                    _gd_sensed += 1
                    _gd_cached += 1 if probe.get('cached') else 0
                else:
                    r = probe.get('reason') or 'unknown'
                    _gd_not[r] = _gd_not.get(r, 0) + 1
                for art in raw or []:
                    all_articles.append({
                        'title': art.get('title', ''),
                        'description': art.get('title', ''),
                        'url': art.get('url', ''),
                        'publishedAt': art.get('published', ''),
                        'source': f'GDELT ({lang})',
                        'content': art.get('title', ''),
                    })
                    gdelt_count += 1
            except Exception as e:
                print(f"[Lebanon Rhetoric] GDELT {lang} error: {str(e)[:80]}")

    print(f"[Lebanon Rhetoric] GDELT: {gdelt_count} articles (sensed {_gd_sensed}/{_gd_total} queries, "
          f"{_gd_cached} from cache" + (f"; NOT sensed: {_gd_not}" if _gd_not else '') + ")")

    # NewsAPI
    if NEWSAPI_KEY:
        newsapi_queries = [
            'hezbollah OR "southern lebanon" OR "Naim Qassem"',
            'Israel Lebanon border OR IDF Lebanon',
            'UNIFIL Lebanon OR "resolution 1701"',
            'France Lebanon ceasefire OR Cyprus Lebanon talks',
            'Syria Lebanon border HTS weapons',
        ]
        from_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        newsapi_count = 0
        for query in newsapi_queries:
            try:
                resp = requests.get('https://newsapi.org/v2/everything', params={
                    'q': query, 'from': from_date, 'sortBy': 'publishedAt',
                    'language': 'en', 'apiKey': NEWSAPI_KEY, 'pageSize': 30,
                }, timeout=10)
                if resp.status_code == 200:
                    for art in resp.json().get('articles', []):
                        all_articles.append({
                            'title': art.get('title', ''),
                            'description': art.get('description', ''),
                            'url': art.get('url', ''),
                            'publishedAt': art.get('publishedAt', ''),
                            'source': art.get('source', {}).get('name', 'NewsAPI'),
                            'content': art.get('content', ''),
                        })
                        newsapi_count += 1
            except:
                pass
            time.sleep(0.3)
        print(f"[Rhetoric] NewsAPI: {newsapi_count} articles")

    # Telegram
    if TELEGRAM_AVAILABLE:
        try:
            telegram_msgs = fetch_telegram_signals(hours_back=72, include_extended=True)
            if telegram_msgs:
                for msg in telegram_msgs:
                    all_articles.append({
                        'title': msg.get('title', '')[:300],
                        'description': msg.get('body', msg.get('title', ''))[:500],
                        'url': msg.get('url', ''),
                        'publishedAt': msg.get('published', ''),
                        'source': msg.get('source', 'Telegram'),
                        'content': msg.get('body', msg.get('title', ''))[:500],
                        'views': msg.get('views', 0),
                        'forwards': msg.get('forwards', 0),
                    })
                print(f"[Rhetoric] Telegram: {len(telegram_msgs)} messages")
        except Exception as e:
            print(f"[Rhetoric] Telegram error: {str(e)[:100]}")

    if direct_feeds:
        all_articles += direct_feeds.fill('lebanon', all_articles, days)
    # Deduplicate by URL
    seen = set()
    unique = []
    for a in all_articles:
        if a.get('url') and a['url'] not in seen:
            seen.add(a['url'])
            unique.append(a)

    tg_c  = sum(1 for a in unique if 'Telegram' in str(a.get('source', '')))
    rss_c = len(unique) - tg_c
    print(f"[Lebanon Rhetoric] Total unique articles: {len(unique)} ({rss_c} RSS + {tg_c} TG)")

    # Dec 19 2026 -- Article Reader: title-only items get the article's
    # opening paragraphs. Google News links are skipped. See article_reader.py.
    try:
        from article_reader import enrich_thin_articles
        enrich_thin_articles(unique, label='lebanon')
    except Exception as e:
        print(f"[Lebanon Rhetoric] article reader skipped: {str(e)[:80]}")
    return unique


# ========================================
# CLASSIFICATION ENGINE
# ========================================

def classify_actor(article):
    """Determine which Lebanon-theatre actor(s) an article relates to — multi-match.
    v2.4.0: read from the headline without the publisher plus the description,
    in whole words, so "... - Al-Manar TV Lebanon" no longer puts every story on
    Hizballah and the government. A story about UN peacekeepers sits with the
    UNIFIL actor only when it places them in Lebanon: UNDOF and the Golan are Syria,
    and "UN peacekeepers" alone names no country."""
    text = _ER.match_text(article).lower()
    un_place = None
    matched = []
    for actor_id, actor_data in LEBANON_ACTORS.items():
        for kw in actor_data['keywords']:
            if kw in text and _ER.phrase_in(kw, text):
                if actor_id == 'unifil':
                    un_place = un_place or un_mission_place(text) or 'none'
                    if un_place != 'lebanon':
                        break
                matched.append(actor_id)
                break
    # v2.4.0: a headline placed in Lebanon by a street or district name that
    # Lebanese outlets use without saying "Lebanon" ("airport road", "Serail")
    # sits with the host state, as a story naming "Lebanon" already does.
    if not matched and lebanon_headline(_ER.headline_of(article).lower()):
        matched.append('lebanese_government')
    return matched


# ============================================================================
# RECENCY DECAY (Jun 2026) -- old articles fade as live signals.
# News RSS hands back articles months/years old regardless of the day window;
# without decay an old headline pins the theatre at a live high level. A fresh
# article scores at full strength; its contribution fades linearly to zero by
# RECENCY_ZERO_DAYS. Estimative doctrine: stale is context, not a present-tense
# signal. Undated items default to full weight so real-time posts are not
# suppressed. Tunable via the two constants below. Ported from the Libya tracker.
# ============================================================================
RECENCY_FULL_DAYS = 7
RECENCY_ZERO_DAYS = 45


def _parse_pub_date(published):
    """Parse RSS/NewsAPI ISO dates and GDELT seendate; return aware datetime or None."""
    if not published or not isinstance(published, str):
        return None
    val = published.strip()
    try:
        dt = datetime.fromisoformat(val.replace('Z', '+00:00'))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    try:
        return datetime.strptime(val, '%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _recency_weight(published, now=None):
    """Recency decay weight in [0.0, 1.0] for live signal scoring."""
    dt = _parse_pub_date(published)
    if dt is None:
        return 1.0
    now = now or datetime.now(timezone.utc)
    age_days = (now - dt).total_seconds() / 86400.0
    if age_days <= RECENCY_FULL_DAYS:
        return 1.0
    if age_days >= RECENCY_ZERO_DAYS:
        return 0.0
    return 1.0 - (age_days - RECENCY_FULL_DAYS) / (RECENCY_ZERO_DAYS - RECENCY_FULL_DAYS)


def _decay_level(level, weight):
    """Apply a recency weight to a 0-5 escalation/vector level (rounded int)."""
    return int(round((level or 0) * weight))


# ── PEACEKEEPING AND VERIFIER STORIES ARE NOT ESCALATION (v2.3.6, Dec 24 2026) ──
# A story about verifiers, monitors or a peacekeeping force (Greece offering
# verifiers under the framework, UNIFIL leaving, a new international force) is
# diplomacy. Its "troops", "deploy", "force", "mission" and "contingent" must not
# read as an Israeli incursion: "verifier troops remain in Lebanon" is not
# 'troops remain in lebanon' (L5). In such a story, trigger phrases built only
# from those words are skipped on the escalation vectors. Phrases that name
# Israel, the IDF, Hezbollah, Syria or the Lebanese army still count, and a story
# that reports an attack on, or harassment of, peacekeepers is not skipped at all.
PEACEKEEPING_STORY_WORDS = [
    'verifier', 'verifiers', 'verification', 'peacekeep', 'unifil', 'international force',
    'multinational force', 'stabilisation force', 'stabilization force', 'third-party', 'third party',
    'monitoring mission', 'observer mission', 'observers', 'monitors', 'help enforce',
    'enforce the agreement', 'enforce agreement', 'monitoring mechanism', 'verification mechanism',
    'قوات حفظ السلام', 'اليونيفيل', 'التحقق', 'مراقبين', 'כוח בינלאומי', 'יוניפי"ל', 'משקיפים',
]
PEACEKEEPING_ATTACK_WORDS = [
    'attacked', 'attack on', 'attacks on', 'under fire', 'fired on', 'fired at', 'shot at', 'shot dead',
    'killed', 'wounded', 'injured', 'ambush', 'harass', 'blocked', 'obstruct', 'struck', 'targeted',
    'shelled', 'shelling', 'explosion', 'blast', 'kidnapped', 'abducted', 'hostage',
    'استهداف', 'اعتداء', 'إصابة', 'مقتل', 'הותקף', 'נפצע', 'נהרג',
]
_PK_PHRASE_WORDS = ('troop', 'deploy', 'force', 'mission', 'contingent', 'unifil', 'peacekeep',
                    'un forces', 'monitor', 'observer', 'verif')
_PK_STATE_WORDS = ('israel', 'idf', 'hezbollah', 'syria', 'hts', 'lebanese', 'laf', 'army')


def _is_peacekeeping_story(title, desc=''):
    """A verifier / monitor / peacekeeping-force story that reports no attack."""
    text = f"{title or ''} {desc or ''}".lower()
    return (any(w in text for w in PEACEKEEPING_STORY_WORDS)
            and not any(w in text for w in PEACEKEEPING_ATTACK_WORDS))


def _peacekeeping_phrase(kw):
    """A trigger phrase made only of deployment / peacekeeping words."""
    k = kw.lower()
    return any(w in k for w in _PK_PHRASE_WORDS) and not any(w in k for w in _PK_STATE_WORDS)


# ── THE SHARED SCORING RULE, FOR LEBANON (v2.4.0, Dec 24 2026) ──────────────
# The rule every tracker now follows (evidence_rules.py, PR #73 for Iraq/Oman):
#   1. only this week's news sets a level (fresh_url, fresh)
#   2. whole words (phrase_in), read from the headline without the publisher's
#      name plus the description (match_text, headline_of)
#   3. L3 or higher needs two different outlets at that level (outlet_of: the
#      real publisher, so every GDELT item is no longer one "GDELT (eng)" outlet)
#   4. volume alone stops at L2 (level_gate.py)
#   5. a story about two OTHER parties, or one that names Lebanon only in
#      passing, does not set Lebanon's level: an L3+ phrase counts only when the
#      HEADLINE names Lebanon, and an L4+ phrase must sit in the headline itself.
# WHY (Dec 18-24 2026): Lebanon swung between L2 and L5. The L5 days were the
# days the UNIFIL/UN actor read L5 from "Four Nepalese peacekeepers killed after
# Israeli military strikes UN position in the Golan" (UN News, Dec 16): a strike
# in SYRIA, on UNDOF, counted as Lebanon news. Every GDELT article counted as one
# outlet, so the level fell back to L2/L3 whenever GDELT's copy left the feed.
import evidence_rules as _ER
import lebanon_l5_rule as _L5     # both airports out, or armed Hizballah fights the army
import lebanon_strike_map as _MAP       # strikes and explosions by area and day: a card with a map, no level
import lebanon_north_watch as _NORTH    # an Israeli strike in north Lebanon: text, no level
import lebanon_weapons_watch as _ARMS   # hidden explosives inside Lebanon: a card, no level
import lebanon_officials_rule as _OFFICIAL   # a senior official killed: L5. A failed attempt or a confirmed plot: L4
import unifil_exit as _UNIFIL      # the UN force leaves in 2027: an attack, a sudden exit or a vacuum, no level
import lebanon_war_rules as _WAR  # invasion, war, 100 killed in a day, Iran, Syria, Beirut
import strike_denials as _DENIALS     # "not an Israeli strike" is not a strike
import strike_place as _PLACE         # "protests in Beirut, Israeli strikes in Gaza" is no strike in Lebanon

# Words that put a HEADLINE on Lebanon. Places are kept apart from people and
# parties, because "Israel strikes Hezbollah in Syria" names Hizballah but is
# not a strike in Lebanon.
LEBANON_PLACE_WORDS = [
    'lebanon', 'lebanese', 'beirut', 'dahiyeh', 'dahieh', 'dahiya', 'dahiyah', 'south lebanon',
    'southern lebanon', 'bekaa', 'beqaa', 'biqa', 'nabatieh', 'nabatiyeh', 'tyre', 'sidon', 'saida',
    'baalbek', 'hermel', 'marjayoun', 'bint jbeil', 'khiam', 'naqoura', 'litani', 'jezzine',
    'hasbaya', 'shebaa', 'kfarchouba', 'kfar shuba', 'aitaroun', 'aita al-shaab', 'mais al-jabal',
    'iqlim al-tuffah', 'zahle', 'akkar', 'jbeil', 'blue line', 'unifil',
    # Beirut street names Lebanese outlets use without saying "Lebanon"
    'airport road', 'grand serail', 'serail', 'riad al-solh', 'martyrs square', 'hamra', 'achrafieh',
    'ashrafieh', 'tariq al-jdideh', 'khaldeh', 'ouzai', 'baabda', 'laf',
    'لبنان', 'اللبناني', 'اللبنانية', 'بيروت', 'الضاحية', 'جنوب لبنان', 'الجنوب اللبناني', 'البقاع',
    'النبطية', 'صيدا', 'بعلبك', 'الهرمل', 'مرجعيون', 'بنت جبيل', 'الخيام', 'الناقورة', 'الليطاني',
    'جزين', 'حاصبيا', 'شبعا', 'اليونيفيل',
    'לבנון', 'ביירות', 'דרום לבנון', 'הבקאע', 'בקאע', 'נבטייה', 'דאחייה', 'הדאחייה', 'ליטני', 'יוניפי"ל',
]
LEBANON_PARTY_WORDS = [
    'hezbollah', 'hizballah', 'hizbullah', 'hezballah', 'hizbollah', 'islamic resistance',
    'radwan', 'qassem', 'nawaf salam', 'joseph aoun', 'berri', 'amal movement',
    'حزب الله', 'المقاومة الإسلامية', 'قاسم', 'نواف سلام', 'جوزيف عون', 'بري',
    'חיזבאללה', 'חזבאללה', 'קאסם',
]
# Words that put a story somewhere else: the Golan and UNDOF are SYRIA.
# (UNIFIL is Lebanon; UNDOF watches the Golan line between Israel and Syria.)
ELSEWHERE_WORDS = [
    'golan', 'undof', 'quneitra', 'in syria', 'syrian side', 'southern syria', 'south syria',
    'الجولان', 'القنيطرة', 'في سوريا', 'جنوب سوريا', 'הגולן', 'גולן', 'קוניטרה', 'בסוריה',
]
# Trigger phrases about an attack ON peacekeepers. They count for Lebanon only
# when the story places the peacekeepers in Lebanon (UNIFIL, a Lebanese place)
# and does not name the Golan or UNDOF. "Peacekeepers killed" alone names no place.
_PEACEKEEPER_ATTACK_RX = re.compile(r'peacekeep|unifil|un forces|un position|blue helmet')


def _has_any(words, text):
    return any(w in text and _ER.phrase_in(w, text) for w in words)


def lebanon_headline(head):
    """The headline (without the publisher, lower-cased) names Lebanon."""
    return _has_any(LEBANON_PLACE_WORDS, head) or _has_any(LEBANON_PARTY_WORDS, head)


def story_elsewhere(head):
    """The headline is about the Golan / UNDOF / Syria and names no Lebanese place."""
    return _has_any(ELSEWHERE_WORDS, head) and not _has_any(LEBANON_PLACE_WORDS, head)


def un_mission_place(text):
    """'golan' for an UNDOF/Golan story, 'lebanon' for a UNIFIL story or one that
    names a Lebanese place, None when no place is named (a UN story alone)."""
    golan = _has_any(['golan', 'undof', 'quneitra', 'الجولان', 'أندوف', 'גולן', 'הגולן'], text)
    if _has_any(['unifil', 'interim force in lebanon', 'اليونيفيل', 'יוניפי"ל'], text):
        return 'lebanon'
    if golan or _has_any(ELSEWHERE_WORDS, text):
        return 'golan'
    if _has_any(LEBANON_PLACE_WORDS, text):
        return 'lebanon'
    return None


def leb_trigger(kw, level, text, head, head_leb=True, elsewhere=False, un_place='lebanon'):
    """Does trigger phrase `kw` at `level` fire on this story?
      - whole words only, read from match_text (headline without publisher + description)
      - a Golan/UNDOF/Syria story counts at L1 at most
      - an attack-on-peacekeepers phrase needs the peacekeepers placed in Lebanon
      - L3+: the headline must name Lebanon
      - L4+: the headline itself must carry the phrase (the Iraq rule)"""
    if kw not in text or not _ER.phrase_in(kw, text):
        return False
    if elsewhere and level >= 2:
        return False
    if _PEACEKEEPER_ATTACK_RX.search(kw) and level >= 2 and un_place != 'lebanon':
        return False
    if level >= 3 and not head_leb:
        return False
    if level >= 4 and not _ER.phrase_in(kw, head):
        return False
    return True


# ── REAL STRIKES AND REAL ATTACKS COUNT (v2.4.0) ──
# The rockets vector read "Israel says launched new strikes on Hezbollah's
# 'weapons site' in east Bekaa" (Naharnet, Dec 23) as L1: its only match was the
# word "strikes". Headlines about events are not written like the phrase lists.
# This reads the HEADLINE for the event itself: who acted, what they did, where.
#   Israeli strike in Lebanon .......................... L3 (confrontation)
#   Israeli strike on Beirut / Dahiyeh, or 10+ killed .. L4
#   Hizballah (or fire from Lebanon) attacks Israel .... L4
#   a Hizballah barrage / salvo / dozens of rockets .... L5
# Like every L3+ reading, it still needs two outlets.
_ISRAEL_ACTOR = ['israel', 'israeli', 'idf', 'israeli army', 'israeli military', 'israeli jets',
                 'israeli warplanes', 'israeli drone', 'israeli forces', 'israeli air force',
                 'إسرائيل', 'إسرائيلي', 'إسرائيلية', 'الاحتلال', 'العدو الإسرائيلي', 'الجيش الإسرائيلي',
                 'צה"ל', 'ישראל', 'חיל האוויר']
_STRIKE_WORDS = ['strike', 'struck', 'airstrike', 'air strike', 'air raid', 'raids', 'drone attack',
                 'shelling', 'shelled', 'bombed', 'bombing', 'bombard', 'pounds', 'pounded', 'warplanes hit',
                 'غارة', 'غارات', 'قصف', 'استهدف', 'استهداف', 'مسيرة إسرائيلية',
                 'תקיפה', 'תקיפות', 'תקף', 'הפציץ', 'הפצצה']
_BEIRUT_WORDS = ['beirut', 'dahiyeh', 'dahieh', 'dahiya', 'dahiyah', 'southern suburbs',
                 'بيروت', 'الضاحية', 'ביירות', 'דאחייה', 'הדאחייה']
_HEZ_WORDS = ['hezbollah', 'hizballah', 'hizbullah', 'hezballah', 'hizbollah', 'islamic resistance',
              'حزب الله', 'المقاومة الإسلامية', 'חיזבאללה', 'חזבאללה']
_FIRE_WORDS = ['fires', 'fired', 'launches', 'launched', 'rocket fire', 'rockets at', 'rockets into',
               'rockets toward', 'missile at', 'missiles at', 'drone attack', 'drones at', 'anti-tank',
               'attacks israeli', 'attack on israeli', 'attacked israeli', 'targets israeli',
               'targeted israeli', 'claims attack', 'claims strike', 'shells israeli',
               'تستهدف', 'استهدفت', 'صواريخ على',
               # v2.4.2: Hebrew is matched as written, so a bare 'ירי' also found
               # 'יריות' (gunshots) and 'ירידה' (a fall). Fire means fire AT something.
               'ירי רקטות', 'ירי טילים', 'ירי לעבר', 'ירי נ"ט', 'ירי נגד', 'שיגור', 'שיגורים', 'רקטות']
_ISRAEL_TARGET = ['israel', 'israeli', 'northern israel', 'galilee', 'idf', 'kiryat shmona', 'metula',
                  'nahariya', 'shlomi', 'margaliot', 'israeli troops', 'israeli forces', 'israeli position',
                  'haifa', 'tel aviv', 'safed', 'karmiel', 'tiberias', 'حيفا', 'تل أبيب', 'الجليل', 'كريات شمونة', 'نهاريا', 'المطلة', 'חיפה', 'תל אביב', 'צפת',
                  'الاحتلال', 'إسرائيل', 'الإسرائيلي', 'ישראל', 'הגליל', 'קריית שמונה', 'מטולה', 'נהריה']
_FROM_LEBANON = ['from lebanon', 'מלבנון', 'من لبنان']
_BARRAGE_WORDS = ['barrage', 'salvo', 'volley', 'dozens of rockets', 'hundreds of rockets', 'rocket swarm',
                  'رشقة صاروخية', 'מטח']
# Not an event this week: threats, denials, history, analysis.
_NOT_EVENT = ['will strike', 'would strike', 'could strike', 'may strike', 'threatens', 'threat to',
              'warns', 'vows', 'denies', 'denied', 'anniversary', 'years after', 'years ago',
              'remembering', 'explainer', 'what we know', 'analysis:', 'opinion', 'if israel', 'if hezbollah',
              ]
# v2.4.2: the same in Hebrew and Arabic. "If Hizballah takes over the state,
# Israel will destroy it" is a threat, not an attack. These are matched as
# WHOLE words: phrase_in reads other scripts as written, so a bare 'إذا' (if)
# would also find 'إذاعة' (radio, as in Israeli Army Radio), 'איים' (threatened)
# would find 'האיים' (the islands) and 'هدد' would find 'مهددة' (at risk).
_NOT_EVENT_WHOLE = ['אם החיזבאללה', 'אם חיזבאללה', 'אם ישראל', 'תשמיד', 'ישמיד', 'נשמיד',
                    'מאיים', 'מאיימת', 'איים', 'إذا', 'إن لم', 'يهدد', 'تهدد', 'هدد']
_NOT_EVENT_WHOLE_RX = re.compile(
    r'(?<!\w)(?:' + '|'.join(re.escape(w) for w in _NOT_EVENT_WHOLE) + r')(?!\w)')


def _not_event(head):
    """True when the headline is a threat, denial, history or analysis, not an event."""
    return _has_any(_NOT_EVENT, head) or bool(_NOT_EVENT_WHOLE_RX.search(head))
_KILLED_RX = re.compile(r'(?:kill(?:s|ed|ing)?|dead|deaths?|toll)\D{0,25}?(\d{2,4})|(\d{2,4})\D{0,15}?(?:killed|dead)')


_PLACE_KEYS = [  # (word in the headline, place key for the level line)
    ('beirut', 'beirut'), ('dahiyeh', 'beirut'), ('dahieh', 'beirut'), ('dahiya', 'beirut'), ('dahiyah', 'beirut'), ('dahye', 'beirut'),
    ('haret hreik', 'beirut'), ('southern suburbs', 'beirut'), ('hariri airport', 'beirut'), ('hariri international', 'beirut'),
    # Dec 31 2026: the larger towns, for a strike like that of Dec 30 on a bus near Tripoli
    ('tripoli', 'tripoli'), ('northern lebanon', 'north lebanon'), ('north lebanon', 'north lebanon'), ('akkar', 'akkar'),
    ('zahle', 'zahle'), ('zahleh', 'zahle'), ('aley', 'aley'), ('chouf', 'chouf'), ('choueifat', 'choueifat'), ('khaldeh', 'khaldeh'), ('jbeil', 'jbeil'), ('byblos', 'jbeil'),
    ('jounieh', 'jounieh'), ('batroun', 'batroun'), ('zgharta', 'zgharta'), ('arsal', 'arsal'), ('qana', 'qana'), ('nabatiyeh', 'nabatieh'), ('saida', 'sidon'), ('eastern lebanon', 'east lebanon'),
    ('طرابلس', 'tripoli'), ('شمال لبنان', 'north lebanon'), ('شمالي لبنان', 'north lebanon'), ('عكار', 'akkar'), ('زحلة', 'zahle'), ('عاليه', 'aley'), ('الشوف', 'chouf'), ('الشويفات', 'choueifat'),
    ('خلدة', 'khaldeh'), ('جبيل', 'jbeil'), ('جونية', 'jounieh'), ('البترون', 'batroun'), ('زغرتا', 'zgharta'), ('عرسال', 'arsal'), ('טריפולי', 'tripoli'), ('צפון לבנון', 'north lebanon'), ('צידון', 'sidon'), ('בעלבכ', 'baalbek'),
    ('south lebanon', 'south lebanon'), ('southern lebanon', 'south lebanon'),
    ('bekaa', 'bekaa'), ('beqaa', 'bekaa'), ('nabatieh', 'nabatieh'), ('tyre', 'tyre'), ('sidon', 'sidon'),
    ('baalbek', 'baalbek'), ('hermel', 'hermel'), ('marjayoun', 'marjayoun'), ('bint jbeil', 'bint jbeil'),
    ('khiam', 'khiam'), ('naqoura', 'naqoura'), ('jezzine', 'jezzine'), ('hasbaya', 'hasbaya'),
    ('بيروت', 'beirut'), ('الضاحية', 'beirut'), ('جنوب لبنان', 'south lebanon'), ('الجنوب', 'south lebanon'),
    ('البقاع', 'bekaa'), ('النبطية', 'nabatieh'), ('صيدا', 'sidon'), ('بعلبك', 'baalbek'), ('الهرمل', 'hermel'),
    ('مرجعيون', 'marjayoun'), ('بنت جبيل', 'bint jbeil'),
    ('ביירות', 'beirut'), ('דאחייה', 'beirut'), ('דרום לבנון', 'south lebanon'), ('בקאע', 'bekaa'),
    ('נבטי', 'nabatieh'),
]


def _first_pos(words, text):
    """Where the first of `words` (whole words) appears in `text`, or -1."""
    best = -1
    for w in words:
        if w not in text or not _ER.phrase_in(w, text):
            continue
        i = text.find(w)
        if i >= 0 and (best < 0 or i < best):
            best = i
    return best


# v2.4.1 (Dec 26 2026): is Hizballah the TARGET of the strike? "Israel launches
# new strikes on Hezbollah amid Lebanon protests" names Hizballah as the target;
# "Israel launches strikes on Lebanon amid Hezbollah protests" does not. A name
# counts when a strike word comes just before it, or a target word just after
# it, and never when a protest word follows it.
_HEZ_RX = r"(?:hezbollah|hizballah|hizbullah|hezballah|hizbollah|islamic resistance|حزب الله|חיזבאללה|חזבאללה)"
_HIT_BEFORE_RX = re.compile(
    r"(?:strike[sd]?|struck|striking|airstrikes?|air strikes?|raids?|raided|hit|hits|hitting|target(?:s|ed|ing)?|"
    r"bomb(?:s|ed|ing)?|pound(?:s|ed)?|kill(?:s|ed|ing)?|attack(?:s|ed)?|on|against|"
    r"غارة|غارات|قصف|استهدف|استهداف|ضربة|تقصف|תקיפה|תקיפות|תקף|הפציץ)"
    r"\s+(?:\S+\s+){0,4}?(?:a\s+|an\s+|the\s+|two\s+|three\s+|several\s+|\d+\s+)?" + _HEZ_RX)
_TARGET_AFTER_RX = re.compile(
    _HEZ_RX + r"(?:'s|\u2019s)?\s+(?:\S+\s+)?(?:targets?|sites?|members?|operatives?|commanders?|fighters?|"
    r"militants?|depots?|weapons|arms|infrastructure|positions?|facilit(?:y|ies)|storage|launchers?|"
    r"launch sites?|cells?|units?|compound|tunnels?|warehouses?|missile|rocket|drone|official killed)")
_PROTEST_AFTER_RX = re.compile(
    _HEZ_RX + r"(?:'s|\u2019s)?\s+(?:protest\w*|rall(?:y|ies)|supporters|demonstrat\w*|march\w*|sit-in|crowds?|"
    r"street|campaign\w*|تظاهر\S*|احتجاج\S*|مظاهر\S*|مناصر\S*|הפגנ\S*|מפגינ\S*)")


def hez_targeted(text):
    """True when `text` (lower-cased) names Hizballah as the target of a strike."""
    if not text:
        return False
    t = _PROTEST_AFTER_RX.sub(' ', text)
    return bool(_HIT_BEFORE_RX.search(t) or _TARGET_AFTER_RX.search(t))


# v2.4.6 (Dec 27 2026): who fired? "Who is Bilal Abu Issa ... Hizballah's chief of
# staff, whom Israel targets?" (An-Nahar) and "Hezbollah says Israeli drone attack
# killed two" name Hizballah first, but Israel acts. The part of a headline where
# Israel acts is taken out before the headline is read for an attack BY Hizballah.
_ISR_AR = r"(?:(?:ال)?(?:غار|ضرب)(?:ة|ات)\s+)?(?:ال)?(?:إ|ا)سرائيل(?:ي(?:ة)?)?|الاحتلال|العدو|(?:ال)?جيش\s+ال(?:إ|ا)سرائيلي"
_ISRAEL_ACTS_RX = re.compile(
    r"(?<!\bat )(?<!\bon )(?<!\binto )(?<!\btoward )(?<!\btowards )(?<!\bagainst )(?<!\bnorthern )(?<!\bin )(?<!\bacross )"
    r"(?<!attacks )(?<!attacked )(?<!targets )(?<!targeted )(?<!shells )(?<!shelled )(?<!hits )(?<!strikes )"
    r"\b(?:israel(?:i|['\u2019]s)?|idf)\s+(?:(?!israel|idf|after|as|and|while|amid)\w+\s+){0,3}?(?:drone attacks?|attacks?|fires|fired|launches|launched)\b"
    r"|\bin\s+(?:an?\s+)?(?:suspected\s+)?israeli?\s+(?:drone\s+)?attacks?\b"
    # Dec 30 2026: "the attack launched by the Israeli enemy" is Israel's attack.
    r"|\b(?:launched|fired|carried out|conducted|committed)\s+by\s+(?:the\s+)?(?:israel\w*|idf|zionist)\b(?:\s+(?:enemy|army|forces|military|occupation))?"
    # Arabic puts the verb first. "Whom Israel targets" is one word plus Israel; "targeted
    # Israel" has Israel as the target only when rockets, drones or the like come first.
    r"|\S*ستهدف(?:ت)?(?:ه|ها|هم|هما)\s+(?:" + _ISR_AR + r")"
    r"|(?<!على )(?<!ضد )(?<!نحو )(?<!باتجاه )(?<!لعبر )(?<!\S)(?:" + _ISR_AR + r")\s+(?:\S+\s+){0,2}?(?:تستهدف|استهدفت)\S*"
    r"|(?:تستهدف|استهدفت)\s+(?:" + _ISR_AR + r")(?=\s|$)")
_AR_WEAPON_RX = re.compile(r"صواريخ|صاروخ|مسي(?:ّ)?ر(?:ة|ات)|المقاومة|عملي(?:ة|ات)|هجم(?:ة|ات)|قذائف|رشق(?:ة|ات)|طائرات")


# Dec 30 2026: "Hezbollah rejects Israel's claims strike targeted arms" (Daily Sabah) is a statement about
# Israel's strike. What Hizballah rejects or condemns, and what Israel claims, is not Hizballah's act. The
# next clause is read: "Hezbollah rejects ceasefire, launches drones at northern Israel" stays an attack.
_CLAUSE = r"(?:(?!\s+and\s+(?:then\s+)?(?:fires?|fired|launch\w*|attack\w*|target\w*|shells?|shelled|hits?|strikes)\b)[^,;:.!?])*"
_ANSWERS_RX = re.compile(
    _HEZ_RX + r"\s+(?:\w+\s+)?(?:reject|den(?=y|ies|ied)|dismiss|refut|disput|condemn|slam|denounc|decr(?=y|ies|ied)|blast|contradict)\w*\b" + _CLAUSE
    + r"|\bisrael(?:i|['\u2019]?s)?\s+(?:\w+\s+)?(?:claims?|allegations?|accusations?)\b" + _CLAUSE
    # ... and what it has not done, or is only able to do: "has not fired rockets", "ready to fire rockets"
    + r"|" + _HEZ_RX + r"\s+(?:\w+\s+){0,2}?(?:not|never|hasn['\u2019]t|didn['\u2019]t|has yet to|(?:ready|prepar\w+|plan\w*|able|unable|set|expected|likely) to|capable of)\b" + _CLAUSE
    + r"|" + _HEZ_RX + r"\s+(?:\w+\s+){0,3}?(?:who|that|which)\s+(?:had\s+)?(?:fired|launched)\b" + _CLAUSE)


def _without_israel_acting(head):
    """The headline without the parts where Israel is the one that attacks, or where Hizballah only
    answers what Israel did or said."""
    head = _LAUNCHES_WORDS_RX.sub(' ', _ANSWERS_RX.sub(' ', head))

    def cut(m):
        by_verb = m.group(0).startswith(('تستهدف ', 'استهدفت '))
        return m.group(0) if by_verb and _AR_WEAPON_RX.search(head[:m.start()]) else ' '
    return _ISRAEL_ACTS_RX.sub(cut, head)


# A Hizballah weapon that hits Israel is a Hizballah attack, whatever Israel does next:
# "Hezbollah rockets hit Israel, IDF launches strikes in response". The words must stand
# next to each other, so "Hezbollah rocket depot struck by Israel" does not match.
_W = r"[^\s,;:.!?]+"
_EN_ARM = r"(?:rockets?|missiles?|drones?|uavs?|projectiles?|mortars?|shells?)(?:\s+(?:fire|attack|barrage|salvo|volley))?"
_EN_LANDS = (r"(?:hits?|lands?|landed|strikes?|struck|slams?|slammed|explodes?|exploded|crash(?:es|ed)?|falls?|fell|impacts?|impacted|"
             r"kill(?:s|ed)?|wound(?:s|ed)?|injur(?:es|ed)|damage[sd]?)")
_EN_ISR = (r"(?:israeli?|galilee|kiryat shmona|metula|nahariya|shlomi|margaliot|haifa|tel aviv|safed)\b(?:['\u2019]s)?"
           r"(?!\s+(?:air ?)?(?:strikes?|raids?|attacks?(?! helicopter)|bombing|operation|says?|fears?|warns?|could|may|might)\b)")
_EN_NEAR = (r"(?:(?:in|on|at|into|inside|near|the|a|an|northern|southern|central|upper|western|occupied|town of|city of|"
            r"\d+|one|two|three|four|five|six|several|dozens|soldiers?|troops|people|civilians|man|woman|and|other|others)\s+){0,5}")
_AR_HEZ = r"(?:ل)?حزب\s+الله[\"»”]?"
_AR_ISR = r"\S{0,3}(?:إسرائيل|اسرائيل|احتلال|الجليل|جليل|كريات شمونة|المطلة|نهاريا|حيفا|تل أبيب)\S*"
_AR_GAP = r"(?:(?!\S*غار|\S*قصف|بعد|إثر|ردا|رداً|بسبب|من\s)" + _W + r"\s+)"
_AR_SITE = (r"(?:ال|ب|ل)?(?:قاعدة|قواعد|موقع|موقعا|موقعاً|مواقع|موقعين|ثكنة|ثكنات|تجمع|تجمعا|تجمعاً|تجمعات|دبابة|دبابات|آلية|آليات|جنود|جنودا|قوة|قوات|"
            r"مستوطنة|مستوطنات|مقر|مقرا|هدف|هدفا|أهداف|أهدافا|رادار|منظومة|مرابض|نقطة|مبنى|بلدة|شمال)")
_HE_ISR = r"[בלהמ]{0,2}(?:ישראל\S*|גליל|צפון|קריית שמונה|מטולה|נהריה|חיפה|שלומי|צפת)"
_HIZ_HITS_RX = re.compile(
    _HEZ_RX + r"(?:['\u2019]s)?\s+(?:(?!israel|idf|say|claim|unit|hail|prais|welcom|condemn|mourn|houthi|iran|hamas|yemen|iraq|den(?:y|ies))\w+\s+){0,2}?" + _EN_ARM
    + r"(?:\s+(?:fired\s+)?from\s+(?:south(?:ern)?\s+)?lebanon)?\s+" + _EN_LANDS + r"\s+" + _EN_NEAR + _EN_ISR
    + r"|" + _EN_ARM + r"\s+(?:fired\s+|launched\s+)?from\s+(?:south(?:ern)?\s+)?lebanon\s+" + _EN_LANDS + r"\s+" + _EN_NEAR + _EN_ISR
    + r"|\b(?:israeli?|galilee|kiryat shmona|metula|nahariya)\s+(?:(?!hezbollah|hizballah|says?|strikes?|raids?)" + _W + r"\s+){0,3}?(?:hit|struck)\s+by\s+(?:"
    + _W + r"\s+){0,2}?" + _HEZ_RX + r"(?:['\u2019]s)?\s+(?:" + _W + r"\s+)?" + _EN_ARM
    + r"|" + _HEZ_RX + r"\s+(?:(?:rocket|drone|missile|mortar|sniper|cross-border|deadly|new|launches|claims)\s+){0,2}attacks?\s+(?:on|against)\s+" + _EN_NEAR + _EN_ISR
    + r"|" + _HEZ_RX + r"\s+(?:strikes|struck|hits)\s+" + _EN_NEAR + r"israeli\s+(?:\w+\s+)?(?:posts?|bases?|troops|soldiers|tanks?|positions?|barracks|"
    r"forces|sites?|towns?|vehicles?|convoys?|outposts?)\b(?!\s+(?:says?|carried|launched|hit)\b)"
    # Arabic: Hizballah's rocket hits Israel; Hizballah attacks an Israeli base; it says that it targeted one.
    + r"|(?:صواريخ|صاروخ|مسي(?:ّ)?ر(?:ة|ات)|قذائف|قذيفة)\s+(?:" + _W + r"\s+)?(?:" + _AR_HEZ + r"|من لبنان)\s+"
    r"(?:تصيب|يصيب|أصابت|أصاب|تضرب|يضرب|ضربت|ضرب|تسقط|يسقط|سقطت|سقط)\s+" + _AR_GAP + r"{0,2}?" + _AR_ISR
    + r"|" + _AR_HEZ + r"\s+(?:يستهدف|يقصف|يضرب)\s+" + _AR_GAP + r"{0,2}?" + _AR_ISR
    + r"|" + _AR_HEZ + r"\s+(?:يهاجم|هاجم|استهدف|قصف)\s+" + _AR_SITE + r"\s+" + _AR_GAP + r"{0,2}?" + _AR_ISR
    + r"|" + _AR_HEZ + r"\s*:?\s+(?:يعلن|أعلن|يتبنى|تبنى)\s+(?:" + _W + r"\s+)?(?:استهداف|استهدافه|قصف|مهاجمة|ضرب|هجوم(?:ا|اً)? على|الهجوم على)\s+"
    + _AR_SITE + r"\s+" + _AR_GAP + r"{0,2}?" + _AR_ISR
    # Hebrew: a Hizballah rocket or drone hit, fell in or landed in Israel.
    + r"|(?:רקט(?:ה|ות)|טיל(?:ים)?|כטב[\"״]?מ?ם?(?:ים)?|מל[\"״]?ט(?:ים)?|רחפ(?:ן|נים)|פצמ[\"״]?ר(?:ים)?)\s+(?:של\s+)?(?:חיזבאללה|חזבאללה|מלבנון)\s+"
    r"(?:פגע(?:ה|ו)?|פוגע(?:ת|ים|ות)?|נפל(?:ה|ו)?|נחת(?:ה|ו)?|התפוצ(?:ץ|צה|צו)|התרסק(?:ה|ו)?)\s+(?:" + _W + r"\s+){0,2}?" + _HE_ISR)


# Dec 31 2026: "Israel bombs building in central Beirut", "Hezbollah blasts Israeli tank with missile" and
# "Hezbollah blasts northern Israel with rockets" were read as nothing. "Hezbollah blasts Israel over strike"
# is only words: for the verbs that can be words or fire, the weapon must be named.
_ISRAEL_BOMBS_RX = re.compile(
    r"\b(?:israel|idf|israeli\s+(?:army|military|forces|(?:fighter\s+)?jets?|warplanes?|planes?|aircraft|air force|drones?))\s+(?:(?!not|never|says?|to|could|may)\w+\s+){0,2}?"
    r"(?:(?:bombs?|pound)(?!\s+(?:found|left|still|that|remain\w*|defused|discovered))|(?:attacks?|targets?)(?=(?:\s+[\w'\u2019-]+){0,4}?\s+(?:commanders?|fighters?|operatives?|cars?|vehicles?|bus|trucks?|van|motorcycle|"
    r"house|home|buildings?|apartment|sites?|depots?|warehouses?|bridge|villages?|towns?|positions?|launchers?|infrastructure)\b))(?=\s)")
_ONLY_MONEY_RX = re.compile(r"\b(?:sanction\w*|financ\w*|funding|funds|bank\w*|bounty|reward|warrants?|cyber\w*|website|budget)\b")
_HIZ_FIRES_RX = re.compile(
    _HEZ_RX + r"\s+(?:(?!not|never|no|who|that|which|israel\w*|idf|say\w*|claim\w*)\w+\s+){0,4}?(?:blast|pound|shell|bombard|hammer|pepper|hit|strike|attack|target)(?:s|ed|es)?\s+" + _EN_NEAR
    + _EN_ISR + r"(?:\s+(?!over|after|on|about|as|and|for|with|says?)[\w'\u2019-]+){0,4}?\s+with\s+(?:(?!words|statement|speech|threat\w*|warning|on|over|about|after|of)[\w-]+\s+){0,3}?" + _EN_ARM + r"\b"
    + r"|" + _HEZ_RX + r"\s+(?:(?!not|never|no|who|that|which|israel\w*|idf|say\w*|claim\w*)\w+\s+){0,4}?(?:fires|fired|launches|launched|shoots|shot|sends|sent|lobs|lobbed)\s+(?:[\w-]+\s+){0,4}?" + _EN_ARM
    + r"\s+(?:at|into|toward|towards|on|against|over)\s+" + _EN_NEAR + _EN_ISR)
_ISRAEL_SAYS_RX = re.compile(r"\b(?:israel\w*|idf|netanyahu|katz)\b[^,;]*\Z")
_LAUNCHES_WORDS_RX = re.compile(r"\blaunch(?:es|ed)\s+(?:[\w-]+\s+){0,3}?(?:campaign|boycott|website|channel|app|book|appeal|petition|complaint|lawsuit|probe|investigation|initiative|fundraiser|film|exhibition)\b")


def _hizballah_fires(head):
    """Hizballah fires on Israel, with the weapon named. Not when Israel is the one that says so."""
    m = _HIZ_FIRES_RX.search(head)
    return bool(m) and not _ISRAEL_SAYS_RX.search(head[:m.start()])


# Dec 30 2026: the strike of Dec 26 hit an apartment south of Beirut. That is not a strike in Beirut.
_OUTSIDE_BEIRUT_RX = re.compile(
    r"\b(?:(?:just\s+)?(?:south|north|east|south-?east|north-?east)\s+of|(?:km|kilomet(?:er|re)s?|miles?)\s+from)\s+(?:central\s+)?beirut\b|\bbeirut[- ]area\b"
    r"|\b(?:near|outside(?:\s+of)?|close to|(?:south|north|east)\s+of|from)\s+(?:the\s+)?leban(?:ese|on['\u2019]?s)\s+capital\b"
    # ... but "near Beirut airport", "outside Beirut port" and "near Beirut's southern suburbs" are in Beirut.
    r"|\b(?:outside(?:\s+of)?|near|close to|on the outskirts of)\s+(?:central\s+)?beirut\b(?!(?:['\u2019]s)?\s+(?:(?:international|main|only|rafi[ck]|hariri|al-hariri|sea|southern|south)\s+)*(?:airport|port|seaport|harbou?r|suburbs?|dah\w+|stadium|hospital|embassy|city cent(?:er|re)|downtown))"
    r"|(?:جنوبي?|قرب|خارج|بالقرب من)\s+(?:العاصمة\s+)?بيروت|(?:מדרום|דרומית|מצפון|צפונית|ליד|סמוך)\s+ל?ביירות")


_NEAR_TRIPOLI_RX = re.compile(r"\b(?:near|close to|outside(?:\s+of)?|on the outskirts of|(?:north|south|east)\s+of|(?:road|highway)\s+to|(?:km|kilomet(?:er|re)s?|miles?)\s+from)\s+tripoli\b|(?:قرب|بالقرب من|خارج)\s+(?:مدينة\s+)?طرابلس|(?:ליד|סמוך)\s+ל?טריפולי")


# Dec 31 2026: "Hezbollah buries military chief in Beirut after Israeli strike" is no strike in Beirut. The
# funeral, the protests and the blocked roads were there. For the level line, the strike must be tied to Beirut.
_B_EN = (r"(?:(?:the|central|south|southern|downtown|west|east|lebanon['\u2019]s|lebanese|capital|hezbollah['\u2019]s|hezbollah|stronghold|in|of|airport)\s+){0,4}(?:beirut|dahi(?:yeh?|yah|eh|ya)|dahye|haret hreik|southern suburbs|hariri (?:international )?airport)\b"
         r"(?!(?:['\u2019]s)?\s+(?:\w+\s+){0,2}?(?:funeral|protests?|rally|talks|meeting|cemetery|government|condemns?|says?|protests|residents))")
_B_STOP = r"(?!(?:after|before|as|while|amid|when|following|despite|since|until|for|funeral|bur(?:y|ies|ied|ial)|mourn\w*|protest\w*|roads?|block\w*|gather\w*|condemn\w*|rall(?:y|ies)|clash\w*|visit\w*|arriv\w*|meet\w*|talks|warns?|says?|vows?)\b)"
_B_GAP = r"(?:" + _B_STOP + r"[\w'\u2019\"\u201c\u201d\u2018-]+\s+)"
_B_STRIKE = r"(?:(?:air|drone)?[- ]?(?:strikes?|raids?|attacks?)|airstrikes?|bombings?|bombardments?|shelling)"
_B_HITS = r"(?:hit|hits|hitting|strikes?|struck|striking|bombs?|bombed|bombing|pounds?|pounded|targets?|targeted|targeting|attacks?|attacked|raids?|raided|rocks?|rocked|kills?|killed|shuts?|closes?|destroys?|destroyed|levels?|shells?|shelled|launch(?:es|ed))"
_STRUCK_BEIRUT_RX = re.compile(
    r"\b" + _B_STRIKE + r"\s+" + _B_GAP + r"{0,6}?(?:on|in|at|against|near|outside|over|across|close to)\s+" + _B_EN
    + r"|\b" + _B_HITS + r"\s+" + _B_GAP + r"{0,7}?" + _B_EN
    + r"|" + _B_EN + r"(?:['\u2019]s)?\s+" + _B_GAP + r"{0,3}?(?:(?:hit|struck|bombed|targeted|attacked|rocked|raided)\b|" + _B_STRIKE + r"\b)"
    r"|\S{0,3}(?:غار[ةا]|قصف|ضرب[ةا]|هجوم|استهد|ستهدف|هاجم)\S*\s+(?:(?!بعد|عقب|إثر|تشييع|يشيع|احتج|قطع|خلال|وسط|يدين|تدين)\S+\s+){0,5}?\S{0,3}(?:ضاحية|بيروت|حارة حريك)"
    r"|(?:ضاحية|بيروت)\S*\s*(?::|(?:ت|ي)تعرض\S*|تحت)\s*(?:\S+\s+){0,2}?\S{0,3}(?:غار[ةا]|قصف|ضرب[ةا])"
    r"|\S{0,2}(?:תקיפ|תקפ|תקף|הפצצ|הפציצ|חיסול|מותקפ)\S*\s+(?:(?!אחרי|לאחר|הלווי|הפגנ|בעקבות)\S+\s+){0,6}?\S{0,2}(?:ביירות|דאחי)"
    r"|(?:انفجار|انفجارات|دمار|حريق|قتلى|قتيل|شهداء|شهيد|جرحى)\s+(?:\S+\s+){0,2}?\S{0,3}(?:ضاحية|بيروت)\S*\s+(?:\S+\s+){0,2}?(?:نتيجة|جراء|إثر|بسبب|بعد)\s+(?:\S+\s+)?\S{0,3}(?:غار[ةا]|قصف)"
    r"|(?:ביירות|דאחי\S*)\s*:?\s+(?:\S+\s+){0,2}?\S{0,2}(?:תקיפ|תקפ|הפצצ|הותקפ)")
# "Israeli strikes on Baalbek, Tyre and Beirut suburbs": Beirut is the last in a list of places
_STRUCK_LIST_RX = re.compile(r"\b(?:" + _B_STRIKE + r"\s+(?:on|in|at|against|across)|" + _B_HITS + r")\s+(?:" + _B_GAP + r"{0,3}?[\w'-]+,\s+){0,4}" + _B_GAP + r"{1,3}?and\s+" + _B_EN)


def _beirut_struck(head):
    """True when the headline says that a strike hit Beirut itself."""
    head = _OUTSIDE_BEIRUT_RX.sub(' ; ', str(head or '').lower())
    return bool(_STRUCK_LIST_RX.search(head)) or any(_STRUCK_BEIRUT_RX.search(p) for p in re.split(r"[;|\n]+|,\s|\s[-\u2013\u2014]\s", head))


def _struck_places(head, places):
    """The places that were struck, for the level line. "Israeli strikes hit the Bekaa; road blockades
    disrupt Beirut airport" is the Bekaa. The level itself is read as before."""
    hit = ' ; '.join(_PLACE.in_lebanon(head))
    if 'beirut' in places and not _beirut_struck(head):
        places = [p for p in places if p != 'beirut']
    hit = _OUTSIDE_BEIRUT_RX.sub(' ', hit)
    return [key for key in places if key == 'north lebanon' and _NEAR_TRIPOLI_RX.search(hit) or any(k == key and w in hit and _ER.phrase_in(w, hit) for w, k in _PLACE_KEYS)] if hit else places


_BLASTS_RX = re.compile(r"\b(?:blasts|explosions?|mysterious)\b|انفجار|פיצוצ")
_NEW_HIT_RX = re.compile(r"\b(?:strikes?|raids?|jets|drones?)\s+(?:hits?|kills?|targets?|pounds?|destroys?|levels?|rocks?)\b|\b(?:israel|idf)\s+(?:strikes|struck|hits|bombs|targets|attacks|raids)\b")


def _near_beirut(head):
    """True for a strike that the headline puts near Beirut and not in it."""
    head = _DENIALS.without_denied(str(head or '').lower())
    return bool(_OUTSIDE_BEIRUT_RX.search(head)) and not _has_any([w for w, k in _PLACE_KEYS if k == 'beirut'], _OUTSIDE_BEIRUT_RX.sub(' ', head))


def _beirut_doubtful(standing):
    """The outlets whose "strike in Beirut" the other outlets put near the city.
    The strike of Dec 26 2026 hit a town south of Beirut. Most outlets said so, but some wrote "strike on
    Beirut", and one of them was enough for "Israel struck targets in Beirut". When outlets put a strike
    of this week near the city, "in Beirut" needs three outlets within a day, and more than say "near"."""
    at, near = [], []
    for by_l in (standing or {}).values():
        for by_o in by_l.values():
            for outlet, i in by_o.items():
                if i.get('kind') != 'israeli_strike':
                    continue
                room = _L5._newsroom(outlet)
                if 'beirut' in (i.get('places') or []):
                    at.append((room, _parse_pub_date((i.get('where') or {}).get('beirut')), _same_words(i.get('in_beirut') or i.get('title'))))
                if i.get('near'):
                    near.append((room, _parse_pub_date(i['near']), _same_words(i.get('title'))))
    if not near:
        return set()

    def count(rows, t):
        """Newsrooms with a headline of their own: forty sites that carry one agency's text are one."""
        rows = [r for r in rows if t and r[1] and abs(r[1] - t) <= timedelta(hours=24)]
        return min(len({r[0] for r in rows}), len({r[2] for r in rows}))
    return {(room, t) for room, t, _ in at if count(at, t) < 3 or count(at, t) <= count(near, t)}


def _same_words(title):
    return re.sub(r'\W+', ' ', str(title or '').lower()).strip()[:80]


def beirut_reports(standing, told):
    """Which reports put a strike in Beirut, and does the level line name it. For checks: the API shows it."""
    rows, near = {}, set()
    for by_l in (standing or {}).values():
        for by_o in by_l.values():
            for outlet, i in by_o.items():
                if i.get('kind') == 'israeli_strike' and 'beirut' in (i.get('places') or []):
                    rows.setdefault(_same_words(i.get('in_beirut') or i.get('title')), {
                        'title': str(i.get('in_beirut') or i.get('title') or '')[:160], 'source': _outlet_label(dict(i, outlet=outlet)), 'published': (i.get('where') or {}).get('beirut') or ''})
                if i.get('kind') == 'israeli_strike' and i.get('near'):
                    near.add(_L5._newsroom(outlet))
    named = any('beirut' in (i.get('places') or []) for by_l in (told or {}).values() for by_o in by_l.values() for i in by_o.values() if i.get('kind') == 'israeli_strike')
    return {'named': named, 'headlines': len(rows), 'near_outlets': len(near), 'reports': sorted(rows.values(), key=lambda r: r['published'], reverse=True)[:8]}


def without_disputed_strikes(standing, card):
    """The week's evidence for the level LINE, without first reports of a strike on Beirut that Israel
    denied (the blasts of Dec 28 2026), and without "Beirut" for a strike that most outlets put near the
    city. The level is not read from this. When no other strike or attack is left, no report is taken out."""
    # The first reports can leave the card, so the day of the event in Beirut counts too.
    nights, later = [], []
    for e in (card or {}).get('events') or []:
        seen, noon = _parse_pub_date(e.get('first_seen')), _parse_pub_date(e.get('first_report'))
        if ('Beirut' in str(e.get('area')) and any(c.get('claim') == 'not_strike' and 'Israel' in str(c.get('who')) for c in e.get('claims') or [])) and seen:
            nights.append((min(seen, noon - timedelta(hours=12) if noon else seen) - timedelta(hours=1), seen + timedelta(hours=18)))
            later.append((nights[-1][0], seen + timedelta(days=8)))

    def that_night(at):
        return bool(at) and any(a <= at <= b for a, b in nights)

    def disputed(item):
        at = _parse_pub_date(item.get('pub'))
        head = str(item.get('title') or '').lower()
        told = _PLACE.in_lebanon(head)[:1] or [head]
        # after that night: only what looks back at the blasts ("... behind south Beirut blasts")
        about = that_night(at) or bool(at) and any(a <= at <= b for a, b in later) and bool(_BLASTS_RX.search(head)) and not _NEW_HIT_RX.search(head)
        return (item.get('kind') == 'israeli_strike' and about
                and bool(told) and _has_any(_BEIRUT_WORDS + ['dahye'], told[0]) and not re.search(r'kill|assassinat|اغتيال|مقتل', told[0]))

    def undisputed(item):
        """An outlet's kept report is its newest, with the places of its earlier ones. Beirut leaves
        when the outlet named it only that night."""
        named = (item.get('where') or {}).get('beirut')
        if item.get('kind') != 'israeli_strike' or not named or named == item.get('pub') or not that_night(_parse_pub_date(named)):
            return item
        return dict(item, places=[p for p in item.get('places') or [] if p != 'beirut'])
    out = {th: {l: {o: undisputed(i) for o, i in by_o.items() if not disputed(i)} for l, by_o in by_l.items()} for th, by_l in (standing or {}).items()} if nights else standing
    left = [i for by_l in (out or {}).values() for by_o in by_l.values() for i in by_o.values() if i.get('kind')]
    out = out if left else standing
    doubtful = _beirut_doubtful(out)
    if not doubtful:
        return out

    def named(outlet, i):
        if (_L5._newsroom(outlet), _parse_pub_date((i.get('where') or {}).get('beirut'))) not in doubtful:
            return i
        return dict(i, places=[p for p in i.get('places') or [] if p != 'beirut'])
    return {th: {l: {o: named(o, i) for o, i in by_o.items()} for l, by_o in by_l.items()} for th, by_l in out.items()}


# Dec 31 2026: "إسرائيل تستهدف حافلة في طرابلس" (Israel hits a bus in Tripoli) was read as nothing: the list has
# only the noun and the past tense. Israel must be the subject, with at most two words between.
_ISRAEL_HITS_AR_RX = re.compile(r"(?<!على )(?<!ضد )(?<!نحو )(?<!من )(?:(?<!\w)(?:إسرائيل|اسرائيل|الاحتلال|العدو)|(?:ال)?(?:إ|ا)سرائيلي(?:ة)?)\s+(?:(?!(?:لم|لن|لا|قد|سوف|يهدد|تهدد)\s)\S+\s+){0,2}?(?:ت|ي)(?:ستهدف|قصف|ضرب|غير على)(?!\w)")


def kinetic_event(head, desc=''):
    """(level, kind, places) for a headline that reports a real strike or attack
    this week, or (0, None, []). `head` is the lower-cased headline without the
    publisher's name. Who acted is read from the headline's order: "Israel says
    it struck Hezbollah..." is an Israeli strike; "Hezbollah fires rockets at
    Israel" is a Hizballah attack; "rockets fired from Lebanon" is an attack.
    v2.4.1: an Israeli strike on Hizballah is L4. Hizballah must be the target
    (hez_targeted) in the headline or in `desc`, the article's summary."""
    # Dec 28 2026: "Israeli army says did not conduct 'any strikes overnight' in Beirut" is
    # not a strike. The part that denies one is not read (strike_denials.py).
    head, desc = _DENIALS.without_denied(head), _DENIALS.without_denied(desc)
    head = re.sub(r'\b([ns])\. lebanon\b', lambda m: {'n': 'north', 's': 'south'}[m.group(1)] + ' lebanon', head)
    head = _PLACE.without_elsewhere(head)      # Dec 30 2026: a strike in Gaza is not one in Lebanon
    if not head or _not_event(head):
        return 0, None, []
    places = []
    for w, key in _PLACE_KEYS:
        if key not in places and w in head and _ER.phrase_in(w, head):
            places.append(key)
    # "الضاحية الجنوبية" is Beirut's southern suburbs, not the south of Lebanon
    if 'south lebanon' in places and not _ER.phrase_in('الجنوب', head.replace('الضاحية الجنوبية', ' ')) and not _has_any([w for w, k in _PLACE_KEYS if k == 'south lebanon' and w != 'الجنوب'], head):
        places.remove('south lebanon')
    if 'jbeil' in places and 'bint jbeil' in places:        # the name of one town in the name of another
        places.remove('jbeil')
    if 'tripoli' in places and re.search(r'\b(?:libya\w*|haftar|dbeibah|misrata|benghazi)\b|ليبيا|الليبي|לוב', head):
        places.remove('tripoli')
    if 'tripoli' in places and _NEAR_TRIPOLI_RX.search(head):      # Dec 30 2026: the bus was near the city, not in it
        places = [p for p in places if p not in ('tripoli', 'north lebanon')] + ['north lebanon']
    leb_place = _has_any(LEBANON_PLACE_WORDS, head) or bool(places)
    hez_at = _first_pos(_HEZ_WORDS, head)
    isr_at = _first_pos(_ISRAEL_ACTOR, head)
    from_leb = _has_any(_FROM_LEBANON, head)
    elsewhere = story_elsewhere(head)
    # Hizballah, or fire from Lebanon, attacking Israel: Hizballah is named
    # before Israel, or the fire comes "from Lebanon".
    # v2.4.6: read without the parts where Israel is the one that attacks.
    theirs = _without_israel_acting(head)
    attack = ((from_leb or (hez_at >= 0 and (isr_at < 0 or hez_at < isr_at)))
              and _has_any(_FIRE_WORDS, theirs) and _has_any(_ISRAEL_TARGET, theirs) and not elsewhere)
    attack = attack or (bool(_HIZ_HITS_RX.search(head) or _hizballah_fires(head)) and not elsewhere)
    if attack:
        return (5 if _has_any(_BARRAGE_WORDS, head) else 4), 'hizballah_attack', places
    # An Israeli strike in Lebanon: Israel acts, on a Lebanese place, or on a
    # Hizballah target with no other country named.
    # v2.4.1: "Israel says it hit Hezbollah arms storage site" is a strike too;
    # "Israel hit by rockets" is not.
    struck = _has_any(_STRIKE_WORDS, head) or (_has_any(['hit', 'hits'], head) and 'hit by' not in head)
    struck = struck or bool(_ISRAEL_BOMBS_RX.search(head) and not _ONLY_MONEY_RX.search(head)) or bool(_ISRAEL_HITS_AR_RX.search(head))
    if isr_at >= 0 and struck and not elsewhere:
        if leb_place or (hez_at >= 0 and not _has_any(['syria', 'iraq', 'yemen', 'iran', 'gaza',
                                                       'سوريا', 'סוריה'], head)):
            m = _KILLED_RX.search(head)
            many = bool(m and int(m.group(1) or m.group(2)) >= 10) or _has_any(
                ['dozens killed', 'kills dozens', 'massacre', 'مجزرة', 'טבח'], head)
            # v2.4.1 (Rachel, Dec 26): an IDF strike on Hizballah is L4. The
            # target may be named in the headline or only in the summary.
            on_hez = hez_targeted(head) or (bool(desc) and hez_targeted(desc) and not story_elsewhere(desc))
            told = _struck_places(head, places)
            if 'beirut' in places or many or on_hez:
                return 4, 'israeli_strike', told
            return 3, 'israeli_strike', told
    return 0, None, []


# ── STEADINESS: THIS WEEK'S OUTLET EVIDENCE IS KEPT BETWEEN SCANS (v2.4.0) ──
# On Dec 24 the level read L5 at 11:01 UTC and L3 at 15:10 UTC with no new rule
# and no new news: one of two outlets had left the feed (GDELT returned 316
# articles, then 177). A level is about this week's news, not about which copies
# one fetch happened to return. Every L3+ reading that passed all the rules above
# is kept here, by thread, level and outlet, until its story is 7 days old.
# Each scan judges the two-outlet rule on this week's evidence: this scan's plus
# the kept. A story that leaves the feed still counts until it is a week old; a
# level still falls when the stories age out. Stored with the rule version, so a
# rule change never inherits evidence read under the old rule.
WEEK_EVIDENCE_KEY = 'rhetoric:lebanon:evidence:week'
WEEK_EVIDENCE_RULE = 'lebanon-2.4.2'
WEEK_EVIDENCE_DAYS = 7


def _ev_when(item, now):
    for f in ('pub', 'seen'):
        dt = _parse_pub_date(item.get(f)) if item.get(f) else None
        if dt:
            return dt
    return now


def _outlet_display(article, outlet):
    """The outlet's name as people write it ("Naharnet", "L'Orient Today"): the
    headline's " - Outlet" ending, else the feed's own name, else the web host.
    A feed label ("GDELT (eng)") is never shown as an outlet."""
    title = str(article.get('title') or '')
    if ' - ' in title:
        tail = title.rsplit(' - ', 1)[1].strip()
        if 0 < len(tail) <= 60 and len(tail.split()) <= 6:
            return tail
    src = article.get('source')
    if isinstance(src, dict):
        src = src.get('name')
    src = str(src or '').strip()
    if src and not src.lower().startswith(('gdelt', 'gnews', 'googlenews', 'newsapi')):
        return src
    return re.sub(r':\d+$', '', str(outlet))      # "naharnet.com:443"


def _evidence_item(article, outlet, kind=None, places=None):
    return {'title': _ER.headline_of(article)[:160], 'url': article.get('url', ''),
            'pub': str(article.get('publishedAt') or article.get('published') or ''),
            'seen': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'outlet_name': _outlet_display(article, outlet), 'kind': kind, 'places': list(places or []),
            'where': {p: str(article.get('publishedAt') or article.get('published') or '') for p in places or []},      # when the outlet last named each place
            'in_beirut': _ER.headline_of(article)[:160] if kind == 'israeli_strike' and 'beirut' in (places or []) else '',
            'near': str(article.get('publishedAt') or article.get('published') or '') if kind == 'israeli_strike' and _near_beirut(_ER.headline_of(article)) else ''}      # ... or a place near Beirut


_OLD = datetime(2000, 1, 1, tzinfo=timezone.utc)


def put_evidence(scan_ev, thread, level, outlet, item):
    """Keep one item per thread, level and outlet: the newest report, with the
    places of all that outlet's reports at that level (for the level line)."""
    by_outlet = scan_ev.setdefault(thread, {}).setdefault(str(level), {})
    old = by_outlet.get(outlet)
    if old:
        places = list(old.get('places') or [])
        places += [p for p in (item.get('places') or []) if p not in places]
        newest = item if str(item.get('pub') or '') >= str(old.get('pub') or '') else old
        where = dict(old.get('where') or {})
        for p, pub in (item.get('where') or {}).items():
            if p not in where or (_parse_pub_date(pub) or _OLD) >= (_parse_pub_date(where[p]) or _OLD):
                where[p] = pub
        near = max((str(i.get('near') or '') for i in (old, item)), key=lambda t: _parse_pub_date(t) or _OLD)
        said = max((i for i in (old, item) if i.get('in_beirut')), key=lambda i: _parse_pub_date((i.get('where') or {}).get('beirut')) or _OLD, default={}).get('in_beirut') or ''
        item = dict(newest, places=places, where=where, near=near, in_beirut=said, kind=newest.get('kind') or old.get('kind') or item.get('kind'),
                    own=_L5._own(old) or _L5._own(item))      # one of its reports has its own link and date
    by_outlet[outlet] = item


def corroborated_evidence(week_ev, final_levels):
    """Only the readings that stand: for each thread whose level (after the
    two-outlet rule) is L3+, its evidence at or above that level."""
    out = {}
    for thread, lv in (final_levels or {}).items():
        if (lv or 0) < 3:
            continue
        for l, by_outlet in (week_ev.get(thread) or {}).items():
            if int(l) >= lv:
                out.setdefault(thread, {})[l] = by_outlet
    return out


def who_acted(week_ev, min_level=3):
    """{'israeli_strike' / 'hizballah_attack': {'level', 'outlets', 'sources'}} from
    every report kept this week. level_evidence shows only eight reports, so on a day
    with many Israeli strikes it could leave out the one attack by Hizballah."""
    out = {}
    for by_level in (week_ev or {}).values():
        for l, by_outlet in by_level.items():
            for outlet, item in by_outlet.items():
                kind = item.get('kind')
                if kind and int(l) >= min_level:
                    row = out.setdefault(kind, {'level': 0, 'sources': set()})
                    row['level'] = max(row['level'], int(l))
                    row['sources'].add(outlet)
    # Al-Manar's site and its Telegram channel are one outlet, not two.
    return {k: {'level': v['level'], 'outlets': len({_L5._newsroom(o) for o in v['sources']}), 'sources': sorted(v['sources'])[:6]}
            for k, v in out.items()}


def merge_week_evidence(scan_ev, stored, now=None):
    """scan_ev / stored: {thread: {level(str): {outlet: item}}}; item has 'pub',
    'seen', 'title', 'url', 'kind'. Returns the merged map with stories older than
    7 days dropped. For the same outlet and level the newest report is kept."""
    now = now or datetime.now(timezone.utc)
    out = {}
    for src in (stored or {}, scan_ev or {}):
        for thread, by_level in (src or {}).items():
            if not isinstance(by_level, dict):
                continue
            # Dec 30 2026: the news that an airport reopened is kept longer than the closure reports. Else
            # the reopening ages out first, and a late or re-dated story of the closure closes the airport again.
            cutoff = now - timedelta(days=WEEK_EVIDENCE_DAYS * (2 if thread in (_L5.AIRPORT_OPEN, _L5.QLAYAAT_OPEN) else 1))
            for lvl, by_outlet in by_level.items():
                if not isinstance(by_outlet, dict):
                    continue
                for outlet, item in by_outlet.items():
                    if not isinstance(item, dict) or _ev_when(item, now) < cutoff:
                        continue
                    put_evidence(out, thread, lvl, outlet, item)
    return out


def week_sources(merged, thread):
    """{level(int): set(outlets)} for one thread, the shape _two_outlet_level reads."""
    out = {}
    for l, by_outlet in (merged.get(thread) or {}).items():
        # Dec 27 2026: Google News can give an old story a new date. L5 needs one report with the
        # outlet's own link and date. Without it these reports count at L4.
        level = min(int(l), 4) if not _L5._own_rooms(by_outlet) else int(l)
        if by_outlet:
            out.setdefault(level, set()).update(by_outlet)
    return out


_THEIR_DEAD_RX = re.compile(r"\b(?:martyrdom of|condolences|mourns?|(?:killing|assassination|death) of)\b|استشهاد|تعزية|اغتيال")


def _misread(item):
    """True for a kept report that today's rules do not read as the event it was kept for."""
    title = str(item.get('title') or '')
    head = title.lower()
    if item.get('kind') == 'israeli_strike' or 'strike' in str(item.get('kw') or ''):
        # Dec 28 2026: a headline that denies the strike, and reports no other one
        # or whose strike is in Gaza, Syria or another place (strike_place.py)
        return (_DENIALS.denies_strike(head) or _PLACE.elsewhere_only(head)) and kinetic_event(head)[1] != 'israeli_strike'
    return (item.get('kind') == 'hizballah_attack' and kinetic_event(head)[1] != 'hizballah_attack'
            and (len(title) < 160                      # a cut title cannot be read again
                 or bool(_THEIR_DEAD_RX.search(head))))      # ... but this one tells of Hizballah's own dead


def drop_misread_attacks(threads):
    """Read the kept strike and attack reports again, so a report that an older
    version misread leaves now and not when its story is 7 days old."""
    for by_level in (threads or {}).values():
        for by_outlet in (by_level.values() if isinstance(by_level, dict) else ()):
            for outlet in [o for o, i in by_outlet.items() if isinstance(i, dict) and _misread(i)]:
                print('[Lebanon Rhetoric] misread report dropped: %s' % by_outlet[outlet].get('title'))
                del by_outlet[outlet]
            for i in by_outlet.values():       # kept before Dec 31 2026: its places are read again from its headline
                if isinstance(i, dict) and i.get('kind') == 'israeli_strike' and 'where' not in i:
                    i['places'] = kinetic_event(str(i.get('title') or '').lower())[2]
                    i['where'] = {p: str(i.get('pub') or '') for p in i['places']}
                if isinstance(i, dict) and i.get('kind') == 'israeli_strike' and 'in_beirut' not in i:
                    # kept before the headline was: "Beirut" stays only when the kept headline says it
                    said = 'beirut' in (i.get('places') or []) and _beirut_struck(i.get('title'))
                    i['in_beirut'] = str(i.get('title') or '') if said else ''
                    i['places'] = [p for p in i.get('places') or [] if p != 'beirut' or said]
                    i['where'] = {p: w for p, w in (i.get('where') or {}).items() if p != 'beirut' or said}
                    i['near'] = i.get('near') or (str(i.get('pub') or '') if _near_beirut(i.get('title')) else '')
    return threads


def load_week_evidence():
    try:
        got = _redis_get(WEEK_EVIDENCE_KEY) or {}
        if isinstance(got, dict) and got.get('rule') == WEEK_EVIDENCE_RULE:
            return drop_misread_attacks(got.get('threads') or {})
    except Exception as e:
        print(f"[Lebanon Rhetoric] week evidence read failed (non-fatal): {str(e)[:80]}")
    return {}


def save_week_evidence(merged):
    try:
        _redis_set(WEEK_EVIDENCE_KEY, {'rule': WEEK_EVIDENCE_RULE, 'threads': merged,
                                       'saved_at': datetime.now(timezone.utc).isoformat()},
                   ttl=WEEK_EVIDENCE_DAYS * 24 * 3600)
    except Exception as e:
        print(f"[Lebanon Rhetoric] week evidence write failed (non-fatal): {str(e)[:80]}")


# ── THE REASON SHOWN FOR THE LEVEL (v2.4.0) ──
# The level line quoted "Iran Army Commander: War Not Over, Any New Aggression
# Will Draw More Devastating Response" (Telegram @ManarNewsEN) as the reason for
# Lebanon's L3: a story about Iran. The line now names the news that sets the
# level, in Minto order (the answer, then the reason) and in ASD-STE100 Simplified
# Technical English: short sentences, one idea each, active voice, common words.
_PLACE_NAMES = {'south lebanon': 'south Lebanon', 'bekaa': 'the Bekaa', 'beirut': 'Beirut', 'nabatieh': 'Nabatieh',
                'tyre': 'Tyre', 'sidon': 'Sidon', 'baalbek': 'Baalbek', 'hermel': 'Hermel',
                'marjayoun': 'Marjayoun', 'bint jbeil': 'Bint Jbeil', 'khiam': 'Khiam', 'naqoura': 'Naqoura',
                'jezzine': 'Jezzine', 'hasbaya': 'Hasbaya', 'tripoli': 'Tripoli', 'north lebanon': 'north Lebanon', 'east lebanon': 'east Lebanon', 'akkar': 'Akkar',
                'zahle': 'Zahle', 'aley': 'Aley', 'chouf': 'the Chouf', 'choueifat': 'Choueifat', 'khaldeh': 'Khaldeh', 'jbeil': 'Jbeil', 'jounieh': 'Jounieh',
                'batroun': 'Batroun', 'zgharta': 'Zgharta', 'arsal': 'Arsal', 'qana': 'Qana'}
_THREAD_WORDS = {
    'ground_ops': 'Reports describe Israeli ground activity in Lebanon this week.',
    'crossborder': 'Leaders in the Lebanon conflict made direct threats this week.',
    'internal_fracture': 'Reports describe street confrontation inside Lebanon this week.',
    'rockets': 'Reports describe rocket or missile activity this week.',
}


_NORTH_PLACES = ('tripoli', 'north lebanon', 'akkar', 'zgharta', 'batroun')


def _join(names, most=3):
    names = [n for i, n in enumerate(names) if n and n not in names[:i]][:most]
    if len(names) <= 1:
        return ''.join(names)
    return ', '.join(names[:-1]) + ' and ' + names[-1]


def _outlet_label(item):
    return re.sub(r'(?<=\w):\d+$', '', str(item.get('outlet_name') or item.get('outlet') or '').strip())


def lebanon_reason(level, merged, held_from=None, north=None):
    """{'sentence', 'headline', 'outlet', 'thread'} for the level shown.
    merged: this week's evidence map. Only what the headlines say is used."""
    lv = max(0, min(6, int(level or 0)))
    try:
        from level_gate import PLATFORM_LADDER
        label = PLATFORM_LADDER[lv][0]
    except Exception:
        label = ESCALATION_LEVELS.get(min(lv, 5), {}).get('label', '')
    first = 'Lebanon is at L%d, %s %s posture.' % (lv, 'an' if label[:1].lower() in 'aeiou' else 'a', label.lower())
    # The evidence at or above the level shown, strongest kind first:
    # Hizballah attacks, Israeli strikes, then the other threads.
    items = []
    for thread, by_level in (merged or {}).items():
        for l, by_outlet in by_level.items():
            if int(l) >= lv:
                for outlet, it in by_outlet.items():
                    items.append(dict(it, thread=thread, level=int(l), outlet=outlet))
    order = {'hizballah_attack': 0, 'israeli_strike': 1}
    # v2.4.6: "Hizballah attacked Israel" needs two outlets, like the red line. One
    # outlet's report comes after the news that two outlets carry, and is named as one.
    attacks = who_acted(merged, max(lv, 3)).get('hizballah_attack', {}).get('outlets', 0)
    if attacks < 2:
        order['hizballah_attack'] = 4
    items.sort(key=lambda it: str(it.get('pub') or ''), reverse=True)          # newest first ...
    items.sort(key=lambda it: (order.get(it.get('kind'), 2 if it['thread'].startswith('v:') else 3),
                               -it['level']))                                 # ... within kind and level
    if not items:
        if lv <= 0:
            second = ' Nothing in this week\u2019s reporting rises above normal.'
        elif lv <= 2:
            second = (' Reports this week name Lebanon, but no two outlets report the same strike, '
                      'attack or direct threat.')
        else:
            second = ' Two or more outlets carry this week\u2019s reporting at this level.'
        tail = ''
        if held_from is not None and held_from > lv:
            tail = ' The tracker read L%d. The shared level rule holds it at L%d.' % (held_from, lv)
        return {'sentence': first + second + tail, 'headline': '', 'outlet': '', 'thread': ''}
    top = items[0]
    kind = top.get('kind')
    same = [it for it in items if it.get('kind') == kind and (kind or it['thread'] == top['thread'])]
    outlets = _join([_outlet_label(it) for it in same])
    if kind == 'israeli_strike':
        struck = [p for it in same for p in (it.get('places') or [])]
        if 'tripoli' in struck and 'north lebanon' in struck:        # one of the two: the one that more outlets give
            less = 'tripoli' if struck.count('tripoli') <= struck.count('north lebanon') else 'north lebanon'
            struck = [p for p in struck if p != less]
        places = _join([_PLACE_NAMES.get(p, '') for p in sorted(struck, key=lambda p: p != 'beirut')])      # Beirut first: only three are named
        second = ' Israel struck targets in %s this week.' % (places or 'Lebanon')
        if (north or {}).get('on'):        # Dec 31 2026: a strike in the north is told first, with what was hit and the day
            rest = [_PLACE_NAMES.get(p, '') for p in sorted(struck, key=lambda p: p != 'beirut') if p not in _NORTH_PLACES]
            if 'beirut' in struck:         # ... but after a strike in the capital
                second = ' Israel struck targets in %s this week. %s' % (_join(rest), north['act'])
            else:
                second = ' ' + north['act'] + (' It also struck targets in %s this week.' % _join(rest) if _join(rest) else '')
        third = (' %s reported the strikes.' % outlets) if outlets else ''
    elif kind == 'hizballah_attack':
        second = ' Hizballah attacked Israel this week.' if attacks >= 2 else ' One outlet reports a Hizballah attack on Israel this week.'
        third = (' %s reported the attack%s.' % (outlets, 's' if attacks >= 2 else '')) if outlets else ''
    else:
        second = ' ' + _THREAD_WORDS.get(top['thread'].split(':', 1)[-1],
                                         'Two or more outlets report direct threats this week.')
        title = str(top.get('title') or '').strip()
        third = (' The main report is "%s" (%s).' % (title[:140], _outlet_label(top))) if title else ''
    tail = ''
    if held_from is not None and held_from > lv:
        tail = ' The tracker read L%d. The shared level rule holds it at L%d.' % (held_from, lv)
    # Dec 28 2026: the act in one sentence, with its reports, for the regional summary (lebanon_strike_act.py)
    act = second.strip() if kind == 'israeli_strike' or (kind == 'hizballah_attack' and attacks >= 2) else ''
    return {'sentence': first + second + third + tail, 'headline': str(top.get('title') or ''),
            'outlet': _outlet_label(top), 'thread': top['thread'], 'url': top.get('url', ''),
            'published': top.get('pub', ''), 'first': first, 'act': act,
            'act_items': [dict(it, outlet_name=_outlet_label(it)) for it in same] if act else []}


def l5_reason(rule):
    """The level line when an event inside Lebanon sets L5 (lebanon_l5_rule.py)."""
    top = (rule.get('reports') or [{}])[0]
    return {'sentence': ' '.join(x for x in ('Lebanon is at L5, an active conflict posture. %s %s reported this.' % (rule['reason'], _join(rule['outlets'])),
                                             rule.get('official_watch'), rule['comes_down']) if x),
            'headline': str(top.get('title') or ''), 'outlet': str(top.get('source') or ''),
            'thread': 'l5:' + rule['event'], 'url': top.get('url', ''), 'published': top.get('published', '')}


def score_vectors(text, skip_peacekeeping=False, head=None, elsewhere=False, un_place='lebanon'):
    """
    Score article against all 4 vectors.
    Returns dict of {vector: (level, trigger_phrase)}.
    skip_peacekeeping (v2.3.6): the article is a peacekeeping/verifier story, so
    deployment-only phrases do not count on the escalation vectors.
    v2.4.0: `text` is match_text (headline without publisher + description),
    phrases match as whole words, and leb_trigger() applies the place rule.
    `head` is the lower-cased headline without the publisher; None keeps the
    old behaviour (no headline checks). A real strike or attack named in the
    headline (kinetic_event) scores the rockets vector.
    """
    head_leb = True if head is None else lebanon_headline(head)
    if head is not None:                   # Dec 28 2026: a strike that is denied is not a strike
        text, head = _DENIALS.without_denied(text), _DENIALS.without_denied(head)
        text, head = _PLACE.without_elsewhere(text, head), _PLACE.without_elsewhere(head)
    _head = text if head is None else head
    results = {}
    for vector, triggers in [
        ('ground_ops',   GROUND_OPS_TRIGGERS),
        ('rockets',      ROCKETS_TRIGGERS),
        ('ceasefire',    CEASEFIRE_TRIGGERS),
        ('crossborder',  CROSSBORDER_TRIGGERS),
        ('internal_fracture', INTERNAL_FRACTURE_TRIGGERS),
    ]:
        for level in range(5, 0, -1):
            found = False
            for kw in triggers.get(level, []):
                if skip_peacekeeping and vector != 'ceasefire' and _peacekeeping_phrase(kw):
                    continue
                if leb_trigger(kw, level, text, _head, head_leb, elsewhere, un_place):
                    results[vector] = (level, kw)
                    found = True
                    break
            if found:
                break
        if vector not in results:
            results[vector] = (0, None)
    # v2.4.0: real strikes and attacks, read from the headline
    if head is not None:
        k_lvl, k_kind, _places = kinetic_event(head)
        if k_lvl > results['rockets'][0]:
            results['rockets'] = (k_lvl, k_kind.replace('_', ' '))
    return results


# Actors that primarily REPORT ON or COMMENT ON events.
# Their escalation score is downgraded if reporting language is detected.
# Cap is NOT applied if they use their own genuinely threatening language
# (e.g. LAF deploying, GOL issuing ultimatum to Hezbollah).
REPORTING_ACTORS = {
    'lebanese_government', 'unifil', 'france', 'cyprus'
}

# Phrases that indicate an actor is reporting, condemning, or mourning —
# not threatening. Presence + reporting actor = cap at level 2 (Warning).
REPORTING_LANGUAGE = [
    # Condemning / denouncing
    'condemns', 'condemned', 'denounces', 'denounced',
    'rejects the attack', 'rejects the strike',
    'protests the', 'protested the',
    # Mourning / victim language
    'mourns', 'mourning', 'mourned', 'condolences',
    'victims of', 'casualties in', 'killed in the attack',
    'civilian casualties', 'civilian deaths',
    # Calling on others to act
    'calls on', 'calls for', 'urges', 'urged',
    'demands ceasefire', 'demands halt', 'demands end to',
    'international community must', 'must stop the',
    'calls for investigation', 'calls for restraint',
    'calls for de-escalation',
    # Reporting framing
    'in response to the attack', 'following the attack',
    'after the strike', 'following the strike',
    'in the wake of', 'following the bombardment',
    'reports that israeli', 'confirmed that israeli',
    'acknowledges the attack',
    # Expressing concern
    'expressed concern', 'deeply concerned about the',
    'expresses condemnation', 'condemns israeli',
    'condemns hezbollah',
    # Arabic equivalents
    'يستنكر', 'استنكر', 'يدين', 'أدان',
    'يطالب بوقف', 'يطالب بإنهاء',
    'يعزي', 'ضحايا الهجوم', 'في أعقاب',
    # Hebrew equivalents
    'מגנה', 'גינה', 'קורא ל', 'דורש הפסקה',
    'קורבנות', 'בעקבות התקיפה',
]


def score_escalation(article, actor_id=None, skip_peacekeeping=False, rules=True):
    """
    Single-score escalation for per-actor escalation_level field.
    v2.1: Reporting actors (GOL, UNIFIL, France, Cyprus) get capped
    at level 2 if reporting/condemning language is detected —
    prevents GOL from scoring Active Conflict just from reporting
    on Kiryat Shmona. Cap does NOT apply if they use their own
    genuinely threatening language without reporting context.
    """
    if rules:
        # v2.4.0: the shared rule -- headline without publisher + description,
        # whole words, the place rule (leb_trigger) and real events (kinetic_event)
        text = _ER.match_text(article).lower()
        head = _ER.headline_of(article).lower()
        head_leb, elsewhere, un_place = lebanon_headline(head), story_elsewhere(head), un_mission_place(text)
        text, head = _DENIALS.without_denied(text), _DENIALS.without_denied(head)      # Dec 28 2026
        text, head = _PLACE.without_elsewhere(text, head), _PLACE.without_elsewhere(head)
    else:
        title   = (article.get('title') or '').lower()
        desc    = (article.get('description') or '').lower()
        content = (article.get('content') or '').lower()
        text    = f"{title} {desc} {content}"
        head, head_leb, elsewhere, un_place = text, True, False, 'lebanon'

    # Score normally first
    raw_level = 1
    trigger = None
    for level in range(5, 0, -1):
        for kw_dict in [ROCKETS_TRIGGERS, GROUND_OPS_TRIGGERS, CROSSBORDER_TRIGGERS]:
            for kw in kw_dict.get(level, []):
                if skip_peacekeeping and _peacekeeping_phrase(kw):
                    continue
                if (leb_trigger(kw, level, text, head, head_leb, elsewhere, un_place) if rules
                        else kw in text):
                    raw_level = level
                    trigger = kw
                    break
            if trigger:
                break
        if trigger:
            break
    if rules:
        k_lvl, k_kind, _places = kinetic_event(head, str(article.get('description') or '').lower())
        if k_lvl > raw_level:
            raw_level, trigger = k_lvl, k_kind.replace('_', ' ')
        if elsewhere:                      # a Golan / UNDOF / Syria story
            raw_level = min(raw_level, 1)

    # Reporting language downgrade — only for reporting actors at level 3+
    if actor_id in REPORTING_ACTORS and raw_level >= 3:
        is_reporting = any(phrase in text for phrase in REPORTING_LANGUAGE)
        if is_reporting:
            print(f"[Rhetoric] 📰 Reporting downgrade: {actor_id} "
                  f"capped at L2 (was L{raw_level}, trigger: '{trigger}')")
            return 2, trigger

    return raw_level, trigger


def detect_spokesperson(article, actor_id):
    title = (article.get('title') or '').lower()
    desc  = (article.get('description') or '').lower()
    text  = f"{title} {desc}"
    actor_data = LEBANON_ACTORS.get(actor_id, {})
    for person in actor_data.get('spokespersons', []):
        if person.lower() in text:
            return person
    return None


def extract_topics(article):
    title = (article.get('title') or '').lower()
    desc  = (article.get('description') or '').lower()
    text  = f"{title} {desc}"

    topic_keywords = {
        'ceasefire':      ['ceasefire', 'cease-fire', 'truce', 'وقف إطلاق النار', 'הפסקת אש'],
        'rearmament':     ['rearm', 'weapons', 'arms shipment', 'smuggling', 'تسليح', 'חימוש'],
        'border_incident':['blue line', 'border violation', 'border incident', 'خط أزرق'],
        'rockets':        ['rocket', 'missile', 'projectile', 'صاروخ', 'רקטה'],
        'negotiations':   ['negotiation', 'talks', 'diplomacy', 'france', 'cyprus', 'مفاوضات'],
        'ground_ops':     ['incursion', 'ground operation', 'troops', 'invasion'],
        'syria_border':   ['syria border', 'hts', 'bekaa', 'weapons transfer', 'smuggling'],
        'displacement':   ['displaced', 'refugees', 'return home', 'نازحين', 'פליטים'],
        'sovereignty':    ['sovereignty', 'resolution 1701', 'سيادة', 'ריבונות'],
        'humanitarian':   ['humanitarian', 'aid', 'relief', 'إنساني', 'הומניטרי'],
        'reconstruction': ['reconstruction', 'rebuild', 'recovery', 'إعادة إعمار'],
    }

    topics = []
    for topic, keywords in topic_keywords.items():
        if any(kw in text for kw in keywords):
            topics.append(topic)
    return topics


# ========================================
# COORDINATION DETECTION
# ========================================

def _detect_coordination(coordination_timeline):
    """Detect temporal clustering of threatening statements across resistance axis actors."""
    alerts = []
    axis_actors = {'hezbollah_political', 'hezbollah_military', 'iran_lebanon'}

    axis_statements = [
        e for e in coordination_timeline
        if e['actor'] in axis_actors and e['level'] >= 3
    ]

    if len(axis_statements) < 2:
        return alerts

    for i, stmt_a in enumerate(axis_statements):
        for stmt_b in axis_statements[i+1:]:
            if stmt_a['actor'] == stmt_b['actor']:
                continue
            try:
                time_a = datetime.fromisoformat(str(stmt_a['timestamp']).replace('Z', '+00:00'))
                time_b = datetime.fromisoformat(str(stmt_b['timestamp']).replace('Z', '+00:00'))
                gap = abs((time_b - time_a).total_seconds()) / 3600
                if gap <= 48:
                    alert = {
                        'type': 'coordination',
                        'severity': 'high',
                        'actors': [stmt_a['actor'], stmt_b['actor']],
                        'time_gap_hours': round(gap, 1),
                        'message': (
                            f"Coordinated escalation: "
                            f"{LEBANON_ACTORS[stmt_a['actor']]['name']} and "
                            f"{LEBANON_ACTORS[stmt_b['actor']]['name']} "
                            f"issued threatening statements within {gap:.0f}h"
                        ),
                    }
                    actor_set = frozenset(alert['actors'])
                    if not any(frozenset(a['actors']) == actor_set for a in alerts):
                        alerts.append(alert)
            except:
                continue

    return alerts


# ========================================
# SCORING
# ========================================

def _calculate_rhetoric_score(actor_results, coordination_alerts,
                               ground_ops_level, rockets_level,
                               ceasefire_level, crossborder_level):
    """
    0-100 rhetoric tension score.
    Weighted combination of vector scores + actor escalation + coordination,
    minus diplomatic track modifier (active negotiations REDUCE pressure).
    """
    score = 0

    # Vector contributions (max 75) — threat-only vectors
    score += ground_ops_level * 5    # max 25
    score += rockets_level * 7       # max 35 — rockets are the most acute signal
    score += crossborder_level * 3   # max 15

    # Cap threat vector contribution at 75
    score = min(score, 75)

    # Actors at level 3+: 5 pts each (max 20)
    hot_actors = sum(
        1 for ar in actor_results.values()
        if ar.get('max_escalation_level', 0) >= 3
    )
    score += min(hot_actors * 5, 20)

    # Coordination: 10 pts per alert (max 15)
    score += min(len(coordination_alerts) * 10, 15)

    # Silence bonus (ominous): 5 pts each (max 5)
    silence_count = sum(
        1 for ar in actor_results.values()
        if ar.get('silence_alert', False)
    )
    score += min(silence_count * 5, 5)

    # ── DIPLOMATIC TRACK MODIFIER ──
    # Active negotiations reduce the threat score. Agreements reduce it more.
    # Floor at 0 — we never go negative even during full ceasefire signing.
    diplomatic_modifier_map = {
        0: 0,    # Quiet
        1: -1,   # Background diplomatic mentions
        2: -3,   # Diplomatic push
        3: -6,   # Mediator activity / envoy visits
        4: -10,  # Active negotiations / direct talks
        5: -15,  # Agreement reached / signed
    }
    diplomatic_modifier = diplomatic_modifier_map.get(ceasefire_level, 0)
    score += diplomatic_modifier

    return max(0, min(score, 100))


def _build_alerts(actor_results, coordination_alerts):
    alerts = []

    for actor_id, ar in actor_results.items():
        level = ar.get('max_escalation_level', 0)
        if level >= 4:
            alerts.append({
                'type': 'escalation', 'severity': 'critical',
                'actor': ar['name'],
                'message': f"🔴 {ar['name']}: Operational language — \"{ar.get('max_escalation_phrase','')}\"",
            })
        elif level >= 3:
            alerts.append({
                'type': 'escalation', 'severity': 'high',
                'actor': ar['name'],
                'message': f"🟠 {ar['name']}: Threatening rhetoric — \"{ar.get('max_escalation_phrase','')}\"",
            })

    for actor_id, ar in actor_results.items():
        if ar.get('silence_alert'):
            alerts.append({
                'type': 'silence', 'severity': 'warning',
                'actor': ar['name'],
                'message': f"⚠️ {ar['name']}: Unusual silence ({ar.get('statement_count',0)} statements, below baseline)",
            })

    for coord in coordination_alerts:
        alerts.append({
            'type': 'coordination', 'severity': coord['severity'],
            'message': f"🔗 {coord['message']}",
        })

    severity_order = {'critical': 0, 'high': 1, 'warning': 2}
    alerts.sort(key=lambda a: severity_order.get(a['severity'], 3))
    return alerts


def _empty_at_rest():
    """A scan with no articles. Lebanon still rests at L3 while its war goes on (war_floor.py)."""
    result = _build_empty_result()
    try:
        import war_floor
        result = war_floor.hold(result, 'lebanon', [], _redis_get, _redis_set, ladder=ESCALATION_LEVELS)
    except Exception as _wf_err:
        print(f"[War Floor] lebanon skipped: {str(_wf_err)[:80]}")
    return result


def _build_empty_result():
    return {
        'success': True,
        'theatre': 'Lebanon',
        'scanned_at': datetime.now(timezone.utc).isoformat(),
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'total_articles': 0,
        'articles_classified': 0,
        'theatre_escalation_level': 0,
        'theatre_escalation_label': 'Monitoring',
        'theatre_escalation_color': '#6b7280',
        'theatre_level': 0,
        'theatre_score': 0,
        'rhetoric_score': 0,
        'ground_ops_level': 0, 'ground_ops_label': 'Monitoring',
        'rockets_level': 0, 'rockets_label': 'Monitoring',
        'ceasefire_level': 0, 'ceasefire_label': 'Monitoring',
        'crossborder_level': 0, 'crossborder_label': 'Monitoring',
        'specificity_score': 0,
        'delta': None,
        'silence_anomalies': [],
        'conditional_threats': [],
        'crosstheater_coordination': [],
        'actors': {
            actor_id: {
                'name': data['name'], 'flag': data['flag'],
                'icon': data['icon'], 'color': data.get('color','#6b7280'),
                'role': _UNIFIL.role() if actor_id == 'unifil' else data.get('role',''),
                'statement_count': 0, 'max_escalation_level': 0,
                'escalation_level': 0, 'escalation_label': 'Monitoring',
                'escalation_color': '#6b7280', 'escalation_phrase': None,
                'silence_alert': False, 'top_articles': [], 'topics': {},
            }
            for actor_id, data in LEBANON_ACTORS.items()
        },
        'coordination_alerts': [],
        'alerts': [],
        'awaiting_scan': True,
        'message': 'No data yet — scan in progress',
        'version': '2.3.5',
    }


# NITTER -- RETIRED 18 Oct 2026. Every public mirror (poast.org, privacydev.net,
# woodland.cafe) has been dead since X closed guest access; each scan spent
# accounts x 3 mirrors x 8s timeouts for zero posts. Removed, not disabled --
# Telegram and BlueSky carry the primary-source social layer.


# ========================================
# CORE SCAN FUNCTION
# ========================================

# ============================================================================
# v1.2.0 FRAMEWORK ARTICLE POOL (Slice 1b)
# ----------------------------------------------------------------------------
# The Trilateral Framework signals the interpreter needs -- acceptance/rejection
# postures, the Berri/Amal swing, Treasury "sticks" -- are often DE-ESCALATORY,
# so they get squeezed out of the escalation-ranked top_articles (which keeps the
# first 5, then only escalation >= 3). This dedicated, escalation-BLIND pool
# collects any article matching framework vocabulary in EN/AR/HE so that
# _detect_framework_signals() has a reliable feed. Collection-only: it does NOT
# touch vector/escalation scoring (no double-count). Absence-honest: the pool is
# empty when no framework articles are present.
# ============================================================================
FRAMEWORK_ARTICLE_KEYWORDS = [
    # -- Framework event / mechanism (EN) --
    'framework agreement', 'trilateral framework', 'washington agreement',
    'security annex', 'mcg4l', 'military coordination group',
    'pilot zone', 'pilot area', 'litani sector', '14-point', '14 point',
    'disarmament', 'disarm hezbollah', 'hand over weapons', 'lay down arms',
    'no normalization', 'no normalisation', 'unconditional withdrawal',
    # -- Key swing actors / sticks (EN) --
    'berri', 'nabih berri', 'amal movement', 'speaker berri',
    'frangieh', 'sleiman frangieh', 'treasury', 'ofac', 'sanction',
    'us sanctions', 'designated', 'designation',
    # -- v2.3.3: reported international support initiative + Friends of Lebanon --
    'sovereignty initiative', 'coordinated international initiative', 'international initiative to support',
    'friends of lebanon', 'مبادرة السيادة', 'مبادرة سيادة لبنان', 'יוזמת הריבונות',
    'مبادرة دولية منسقة', 'مبادرة دولية لدعم', 'مبادرة أميركية لدعم', 'مبادرة أمريكية لدعم', 'أصدقاء لبنان',
    'יוזמה בינלאומית', 'ידידי לבנון',
    # -- Arabic --
    'اتفاق الإطار', 'الإطار الثلاثي', 'اتفاق واشنطن', 'الملحق الأمني',
    'نزع السلاح', 'تسليم السلاح', 'لا تطبيع', 'الانسحاب غير المشروط',
    'بري', 'نبيه بري', 'حركة أمل', 'فرنجية', 'عقوبات', 'عقوبات الخزانة',
    # -- Hebrew --
    'הסכם המסגרת', 'מסגרת משולשת', 'פירוז', 'פירוק חיזבאללה',
    'ברי', 'נביה ברי', 'סנקציות', 'עיצומים',
]


# ============================================================================
# TRILATERAL FRAMEWORK IMPLEMENTATION STATE  (v1.3.0, Aug 2026)
# ----------------------------------------------------------------------------
# The Framework (signed 26 Jun 2026) plus its leaked security annex is not a
# mood to be scored -- it is a CONDITIONAL SEQUENCE with named, observable
# gates. Each gate must clear before the next can:
#
#   0  framework signed .................. DONE (26 Jun 2026)
#   1  pilot zone designated ............. DONE (announced during Aoun's DC visit)
#   2  IDF withdrawal from the zone ...... observable
#   3  LAF deployment into the zone ...... DONE
#   4  CLEARANCE of fighters and weapons . the blocking gate
#   5  THIRD-PARTY VERIFICATION .......... required by the annex; absent
#   6  aid and reconstruction flow ....... downstream of 4 and 5
#   7  zone expansion .................... downstream of 6
#
# THE MEASUREMENT, and the reason this is trackable at all: the framework's
# failure mode is a DECLARED-vs-ACTUAL SPREAD. Every gate has an announcement
# and a verification, and they have come apart. "LAF deployed" is declared and
# true. "Weapons handed over" is not happening. "Aid pledged" is declared;
# "aid delivered" is not. A high declared count against a zero actual count at
# the same gate IS the stall signature -- and it is machine-readable in a way
# that "the process is going badly" is not.
#
# This is the same primitive as the emplacement-precursor assertion/denial gap,
# pointed at implementation rather than capability.
#
# DOCTRINE: reports WHICH gate is blocking and whether the spread is widening
# or closing. It does NOT forecast whether the framework succeeds. Direction of
# a stalled gate is a convergence read; outcome is not ours to call.

FRAMEWORK_GATES = ['signed', 'zone_designated', 'idf_withdrawal', 'laf_deployment',
                   'clearance', 'verification', 'aid_flow', 'zone_expansion']

# Paired vocabulary. DECLARED = it was announced, asserted, pledged, intended.
# ACTUAL  = it was observed, verified, delivered, handed over.
FRAMEWORK_GATE_TRIGGERS = {
    'clearance': {
        'declared': [
            'laf deployed', 'army deployed south', 'laf takes control',
            'laf assumes control', 'army control south litani',
            'checkpoints established', 'laf checkpoints', 'army positions',
            'الجيش انتشر', 'انتشار الجيش', 'حواجز الجيش',
            'צה"ל נסוג', 'הצבא הלבנוני נפרס',
        ],
        'actual': [
            'weapons handed over', 'handover of weapons', 'weapons cache seized',
            'arms cache found', 'tunnels destroyed', 'tunnel network cleared',
            'rockets confiscated', 'launchers seized', 'disarmament completed',
            'hezbollah withdrew from', 'fighters withdrew',
            'تسليم السلاح', 'مصادرة أسلحة', 'تدمير الأنفاق', 'ضبط مخزن أسلحة',
            'פירוק נשק', 'תפיסת אמצעי לחימה', 'הריסת מנהרות',
        ],
    },
    'verification': {
        'declared': [
            'verification mechanism', 'third-party verifier', 'third party verifier',
            'monitoring mechanism', 'verification body', 'observers proposed',
            'verifier discussed', 'monitoring committee',
            'آلية التحقق', 'طرف ثالث', 'لجنة المراقبة',
            'מנגנון אימות', 'גורם מאמת',
        ],
        'actual': [
            'verifier appointed', 'verification team deployed', 'observers deployed',
            'monitors arrived', 'verification mission began', 'inspectors deployed',
            'certified cleared', 'verified clearance',
            'تعيين المراقبين', 'وصول المراقبين', 'بدء مهمة التحقق',
            'פריסת משקיפים',
        ],
    },
    'aid_flow': {
        'declared': [
            'aid pledged', 'reconstruction funds pledged', 'donors pledged',
            'reconstruction plan', 'funds allocated', 'aid package announced',
            'world bank loan', 'reconstruction conference',
            'تعهدات المانحين', 'خطة إعادة الإعمار', 'مساعدات موعودة',
        ],
        'actual': [
            'aid delivered', 'reconstruction began', 'rebuilding started',
            'funds disbursed', 'first convoy', 'construction under way',
            'homes rebuilt', 'compensation paid',
            'وصول المساعدات', 'بدء إعادة الإعمار', 'صرف الأموال',
        ],
    },
    'zone_expansion': {
        'declared': [
            'expand pilot zone', 'additional zones', 'second pilot zone',
            'next phase', 'extend the model', 'more villages',
            'توسيع المنطقة', 'مرحلة ثانية', 'مناطق إضافية',
        ],
        'actual': [
            'second zone established', 'new zone activated', 'zone expanded to',
            'additional villages transferred', 'phase two began',
            'تفعيل منطقة جديدة', 'تسليم قرى إضافية',
        ],
    },
}

# The named site where the contradiction concentrates. Abu al-Duhur played the
# same role for the emplacement pattern: a specific place is more trackable than
# a general condition, and reporting clusters around it.
ALI_AL_TAHER_TRIGGERS = [
    'ali al-taher', 'ali al taher', 'ali taher', 'jabal ali al-taher',
    'علي الطاهر', 'جبل علي الطاهر', 'وادي علي الطاهر',
    'עלי א-טאהר', 'אלי א-טאהר',
]

# RUMINT ONLY. Rachel flagged the AQAH gold reporting as rumour-tier and it is
# carried as rumour-tier: counted, never asserted, and reported with its own
# label so it can never be read as an established finding. Al-Qard al-Hassan is
# a real, US-designated entity; the claim about stored gold under this specific
# site is not established and must not be laundered into fact by aggregation.
AQAH_RUMINT_TRIGGERS = [
    'al-qard al-hassan', 'al qard al hassan', 'aqah', 'qard hassan',
    'gold reserves hezbollah', 'hezbollah gold', 'bullion',
    'القرض الحسن', 'ذهب حزب الله',
]

# ── TERMINAL-SCENARIO WATCH ─────────────────────────────────────────────────
# Two tails, watched asymmetrically on purpose.
#
# The DURABLE-PEACE tail is the framework's own stated end-state, so its
# vocabulary is ordinary diplomatic language and a modest bar is appropriate.
#
# The COLLAPSE tail -- Lebanese government failure plus permanent Israeli
# presence in the south -- is high-consequence and low-frequency. A tracker
# that shouts "annexation" off one settler op-ed is worse than no tracker,
# because it burns the reader's trust in exactly the signal they would most
# need to believe. It therefore requires MULTIPLE INDEPENDENT MARKERS, not
# volume on one.
#
# THE FALSE-POSITIVE TRAP, and it is a live one: Israel's annexation
# vocabulary is overwhelmingly WEST BANK -- rhetoric_tracker_israel.py carries
# annexation_bloc, annexation vote, settlement expansion, 38 hits, effectively
# all of it Judea/Samaria. Bare "annexation" terms would import that
# high-volume chatter straight into a Lebanon tail-risk read. Every trigger
# below is therefore scoped to Lebanese geography, and West Bank markers are
# actively excluded.

DURABLE_PEACE_TRIGGERS = [
    'permanent ceasefire', 'comprehensive agreement', 'border demarcation',
    'blue line demarcation', 'normalization talks lebanon', 'peace treaty lebanon',
    'security arrangement signed', 'phased withdrawal agreed',
    'prisoner exchange agreed', 'maritime border lebanon',
    'اتفاق دائم', 'ترسيم الحدود', 'انسحاب مرحلي',
    'הסכם קבע', 'תיחום גבול',
]

COLLAPSE_TAIL_TRIGGERS = {
    'government_failure': [
        'government collapse lebanon', 'cabinet resigns', 'government resigned',
        'salam resigns', 'aoun resigns', 'political vacuum lebanon',
        'state collapse lebanon', 'parliament paralysed', 'unable to govern',
        'استقالة الحكومة', 'انهيار الدولة', 'الفراغ السياسي',
    ],
    'laf_failure': [
        'laf withdraws', 'army withdraws from south', 'laf refuses',
        'army cannot disarm', 'laf unable', 'soldiers desert',
        'army split', 'laf defections',
        'انسحاب الجيش', 'الجيش يرفض', 'عجز الجيش',
    ],
    'permanent_presence': [
        'permanent israeli presence lebanon', 'permanent security zone lebanon',
        'buffer zone southern lebanon', 'security belt lebanon',
        'indefinite presence south lebanon', 'israel to remain in lebanon',
        'annex southern lebanon', 'annexation of southern lebanon',
        'lebanese territory annexation', 'south lebanon annexation',
        'israeli settlement lebanon',
        'منطقة عازلة جنوب لبنان', 'ضم جنوب لبنان', 'الحزام الأمني',
        'סיפוח דרום לבנון', 'רצועת ביטחון בלבנון', 'נוכחות קבע בלבנון',
    ],
}

# Hard exclusion. If an article is about the West Bank it cannot count toward
# the Lebanon collapse tail, however much annexation language it contains.
WEST_BANK_EXCLUSIONS = [
    'west bank', 'judea and samaria', 'judea & samaria', 'settlement bloc',
    'maale adumim', "ma'ale adumim", 'jordan valley', 'area c', 'e1 ',
    'الضفة الغربية', 'يهودا والسامرة',
    'יהודה ושומרון', 'הגדה המערבית',
]

# The collapse tail requires markers from at least this many INDEPENDENT
# categories before it is reported as a convergence rather than as chatter.
COLLAPSE_MIN_CATEGORIES = 2

def _detect_framework_gates(articles):
    """Which Trilateral Framework gate is blocking, and is the spread widening?

    NAMING: deliberately NOT 'framework_implementation'. That key is already
    owned by the signal interpreter's Slice 4 sovereignty-band card, which
    rhetoric-lebanon.html reads as interp.framework_implementation and gates on
    a `band` field this dict does not have. Colliding on the name would either
    blank that card or silently render nothing. The two are complementary:
    Slice 4 answers "is the framework ACCEPTED"; this answers "where is
    implementation physically STUCK".


    Returns a state dict. Reports the blocking gate and the direction of the
    declared/actual spread; does NOT forecast whether the framework succeeds.
    """
    def _txt(a):
        return ((a.get('title') or '') + ' ' + (a.get('description') or '')).lower()

    def _count(triggers, pool=None):
        n, hits = 0, []
        for a in (pool if pool is not None else (articles or [])):
            blob = _txt(a)
            m = [t for t in triggers if t.lower() in blob]
            if m:
                n += 1
                hits.append(m[0])
        return n, hits[:3]

    # ── Gate ladder: DELEGATED to the shared primitive (Slice 2) ──
    # The gate maths and the freeze coupling now live in framework_gates.py,
    # shared with the Gaza Board of Peace roadmap, which has the identical
    # architecture. The local FRAMEWORK_GATE_TRIGGERS above are retained as a
    # fallback so this tracker still functions if the shared module is absent
    # on a backend -- absence-honest rather than hard-failing.
    _shared = None
    try:
        from framework_gates import evaluate_gates
        _shared = evaluate_gates('lebanon_trilateral', articles)
    except ImportError:
        print('[Lebanon Rhetoric] framework_gates unavailable -- local gate fallback')
    except Exception as _e:
        print(f'[Lebanon Rhetoric] shared gate eval failed ({str(_e)[:90]}) -- local fallback')

    if _shared and _shared.get('gates'):
        gates = _shared['gates']
        ordered = _shared.get('gate_order') or list(gates.keys())
        blocking = _shared.get('blocking_gate')
        moving = _shared.get('moving_gates') or []
    else:
        gates = {}
        for gate, pair in FRAMEWORK_GATE_TRIGGERS.items():
            dec, dec_hits = _count(pair['declared'])
            act, act_hits = _count(pair['actual'])
            gates[gate] = {
                'declared': dec, 'actual': act,
                'spread': dec - act,
                'declared_examples': dec_hits, 'actual_examples': act_hits,
                # Silence on BOTH sides is 'quiet', never 'blocked'. A quiet week
                # is no information; calling it a block would manufacture one.
                'state': ('blocked' if (dec >= 2 and act == 0) else
                          'moving' if act > 0 else 'quiet'),
            }
        ordered = ['clearance', 'verification', 'aid_flow', 'zone_expansion']
        blocking = next((g for g in ordered if gates.get(g, {}).get('state') == 'blocked'), None)
        moving = [g for g in ordered if gates.get(g, {}).get('state') == 'moving']

    # ── Named-site concentration ──
    taher_n, taher_hits = _count(ALI_AL_TAHER_TRIGGERS)
    aqah_n, _ = _count(AQAH_RUMINT_TRIGGERS)

    # ── Terminal tails ──
    peace_n, peace_hits = _count(DURABLE_PEACE_TRIGGERS)

    # Collapse tail: exclude West Bank articles BEFORE counting, then require
    # markers from >=2 independent categories.
    lebanon_pool = [a for a in (articles or [])
                    if not any(x in _txt(a) for x in WEST_BANK_EXCLUSIONS)]
    excluded_wb = len(articles or []) - len(lebanon_pool)

    collapse_cats, collapse_hits = {}, []
    for cat, trig in COLLAPSE_TAIL_TRIGGERS.items():
        n, hits = _count(trig, pool=lebanon_pool)
        if n:
            collapse_cats[cat] = n
            collapse_hits.extend(hits)
    collapse_active = len(collapse_cats) >= COLLAPSE_MIN_CATEGORIES

    # ── Read ──
    if blocking:
        g = gates[blocking]
        headline = ('Framework implementation stalled at %s: %d declared signals, '
                    '%d verified' % (blocking.replace('_', ' '), g['declared'], g['actual']))
        state = 'stalled'
    elif moving:
        headline = ('Framework implementation advancing at %s'
                    % ', '.join(m.replace('_', ' ') for m in moving))
        state = 'advancing'
    else:
        headline = 'No Trilateral Framework implementation signals this cycle'
        state = 'quiet'

    note = ''
    if state == 'stalled':
        note = ('The blocking gate is being ANNOUNCED but not VERIFIED. That spread is the '
                'measurement: deployment without clearance, pledges without disbursement, '
                'or a verification mechanism discussed but never appointed. Because clearance '
                'and third-party verification both sit UPSTREAM of aid and of zone expansion, '
                'a block at either one holds the entire sequence regardless of activity '
                'downstream. ')
    elif state == 'quiet':
        note = ('Absence of implementation reporting is NOT evidence of progress or of failure. '
                'Quiet weeks are ordinary and the framework was never expected to generate '
                'continuous coverage. ')

    if taher_n:
        note += ('Ali al-Taher appears in %d article(s) this cycle. The site is where the '
                 'framework contradiction concentrates: it sits inside the clearance gate and '
                 'is the location most reported as retaining fighters and materiel. '
                 'Reporting volume there is a proxy for how contested the clearance gate is. '
                 % taher_n)
    if aqah_n:
        note += ('RUMINT (%d mention(s)): claims regarding al-Qard al-Hassan holdings at this '
                 'site are RUMOUR-TIER and are counted, not asserted. AQAH is a real designated '
                 'entity; the specific storage claim is unestablished and must not be treated '
                 'as a finding. ' % aqah_n)
    if collapse_active:
        note += ('COLLAPSE-TAIL WATCH ACTIVE: markers present across %d independent categories '
                 '(%s). This is a low-frequency, high-consequence tail and requires multiple '
                 'categories precisely so it cannot fire on chatter. %d West Bank article(s) '
                 'were excluded before counting, since Israeli annexation vocabulary is '
                 'overwhelmingly Judea/Samaria and would otherwise contaminate this read. '
                 % (len(collapse_cats), ', '.join(sorted(collapse_cats)), excluded_wb))
    elif collapse_cats:
        note += ('Collapse-tail markers present in only %d category (%s) -- below the %d-category '
                 'threshold, reported as chatter rather than convergence. '
                 % (len(collapse_cats), ', '.join(sorted(collapse_cats)), COLLAPSE_MIN_CATEGORIES))
    if peace_n:
        note += ('Durable-peace vocabulary in %d article(s). ' % peace_n)

    # Freeze coupling (Slice 2): the same stall means opposite things depending on
    # whether an Israeli government is positioned to conclude anything.
    _freeze = (_shared or {}).get('freeze') or {}
    _freeze_reading = (_shared or {}).get('freeze_reading', 'unknown')
    if state == 'stalled' and _shared and _shared.get('note'):
        for _marker in ('READ AS PARKED', 'No Israeli decision freeze',
                        'Israeli coalition survival is contested',
                        'Israeli electoral-cycle state is UNAVAILABLE'):
            _i = _shared['note'].find(_marker)
            if _i >= 0:
                note += _shared['note'][_i:_shared['note'].find('This is a CONVERGENCE')].strip() + ' '
                break

    note += ('This is a CONVERGENCE indicator, NOT a probability of action. Which gate is '
             'blocking is observable; whether the framework holds is not.')

    return {
        'freeze': _freeze,
        'freeze_reading': _freeze_reading,
        'state': state,
        'headline': headline,
        'blocking_gate': blocking,
        'moving_gates': moving,
        'gates': gates,
        'ali_al_taher_mentions': taher_n,
        'ali_al_taher_examples': taher_hits,
        'aqah_rumint_mentions': aqah_n,
        'durable_peace_signals': peace_n,
        'collapse_categories': collapse_cats,
        'collapse_tail_active': collapse_active,
        'west_bank_articles_excluded': excluded_wb,
        'note': note,
    }


# ── GREECE AS A VERIFIER (v2.3.6, Dec 24 2026) ──
# Lebanon asked Greece to help enforce its agreement with Israel (Al Jazeera,
# 31 Aug 2026). Greek troops or civilians serving as third-party verifiers is a
# diplomatic, de-escalatory step under the framework's verification gate. This
# line shows it; it never raises a level, and stays hidden until there is news.
GREECE_ANCHOR = ['greece', 'greek', 'athens', 'hellenic', 'اليونان', 'يوناني', 'יוון', 'יווני']
GREECE_VERIFY_WORDS = PEACEKEEPING_STORY_WORDS + ['monitor', 'monitoring', 'observer', 'verify', 'enforce']


def _detect_greece_verifier_line(articles):
    stories, outlets, seen = [], set(), set()
    for a in articles or []:
        if _recency_weight(a.get('publishedAt')) < 1.0:   # this week only
            continue
        t, d = a.get('title') or '', a.get('description') or ''
        text = f"{t} {d}".lower()
        if not any(g in text for g in GREECE_ANCHOR):
            continue
        if not any(w in text for w in GREECE_VERIFY_WORDS):
            continue
        if any(w in text for w in PEACEKEEPING_ATTACK_WORDS):
            continue   # an attack is not the diplomatic line
        key = a.get('url') or t
        if key in seen:
            continue
        seen.add(key)
        src = a.get('source') or 'Unknown'
        if isinstance(src, dict):
            src = src.get('name') or 'Unknown'
        outlets.add(str(src).strip().lower())
        stories.append({'title': t[:160], 'url': a.get('url', ''), 'source': str(src),
                        'published': a.get('publishedAt', '')})
    n = len(outlets)
    return {
        'active': bool(stories),
        'headline': ('Greece as a verifier: reported by %d outlets this week' % n if n >= 2 else
                     'Greece as a verifier: one report this week' if stories else ''),
        'outlets': n,
        'stories': stories[:3],
        'direction': 'de-escalation',
        'level_effect': 'none',
        'note': ('Greek verifiers under the framework would serve its third-party verification '
                 'gate. A diplomatic step; it does not raise a level.') if stories else '',
    }


def run_rhetoric_scan(days=3):
    """
    Execute full Lebanon rhetoric scan.
    Returns structured v2.0 analysis data with vectors, delta, specificity,
    baselines, silence anomalies, conditional threats, cross-theater coordination.
    """
    print(f"\n[Rhetoric Scan] Starting Lebanon theatre scan ({days}-day window)...")
    scan_start = time.time()

    articles = fetch_lebanon_articles(days)

    if not articles:
        print("[Rhetoric Scan] No articles fetched, returning empty result")
        return _empty_at_rest()

    # v2.1.0 (Dec 5 2026): DROP articles past the recency horizon before they are
    # counted. They already scored zero, but they still filled actor statement
    # counts and top_articles -- on 5 Dec the Hezbollah (Military) card showed
    # year-old Al-Manar evergreen pages ("Broadcast Frequencies") as its top
    # evidence. Undated items are kept and counted.
    _n_before = len(articles)
    _undated = sum(1 for a in articles if _parse_pub_date(a.get('publishedAt')) is None)
    articles = [a for a in articles if _recency_weight(a.get('publishedAt')) > 0]
    recency_dropped = _n_before - len(articles)
    print(f"[Rhetoric Scan] Recency gate: kept {len(articles)}/{_n_before} "
          f"(dropped {recency_dropped} older than {RECENCY_ZERO_DAYS}d; {_undated} undated kept)")
    # v2.4.0: ONLY THIS WEEK'S NEWS SETS A LEVEL (evidence_rules.fresh, the shared
    # recency_gate rule: older than 7 days plus one is out, undated is kept).
    # Older stories stay for the collection-only reads (framework pool, internal
    # layers, actor counts) but score zero on every vector and actor.
    _fresh_list, fresh_stats = _ER.fresh(list(articles), 'Lebanon Rhetoric')
    _fresh_ids = {id(a) for a in _fresh_list}
    scan_ev = {}          # this scan's L3+ evidence: {thread: {level: {outlet: item}}}
    # US spoke (Dec 24 2026): reads the articles above, no fetch of its own.
    try:
        import us_spoke_countries
        us_spoke_countries.run('lebanon', articles)
    except Exception as _us_err:
        print(f"[US spokes] lebanon skipped: {str(_us_err)[:80]}")

    # Per-actor analysis state
    actor_results = {}
    for actor_id, actor_data in LEBANON_ACTORS.items():
        actor_results[actor_id] = {
            'name': actor_data['name'],
            'flag': actor_data['flag'],
            'icon': actor_data['icon'],
            'color': actor_data.get('color', '#6b7280'),
            'role': _UNIFIL.role() if actor_id == 'unifil' else actor_data.get('role', ''),
            'statement_count': 0,
            'max_escalation_level': 0,
            'max_escalation_phrase': None,
            'escalation_label': 'Monitoring',
            'escalation_color': ESCALATION_LEVELS[0]['color'],
            'silence_alert': False,
            'topics': defaultdict(int),
            'top_articles': [],
            'escalation_history': [],
        }

    # Theatre vector accumulators
    theatre_vectors = {
        'ground_ops_max': 0,
        'rockets_max': 0,
        'ceasefire_max': 0,
        'crossborder_max': 0,
        'internal_fracture_max': 0,
        'coordination_signals': [],
        'conditional_threats': [],
        'specificity_scores': [],
    }

    total_classified = 0
    coordination_timeline = []
    framework_articles = []   # v1.2.0 (Slice 1b): escalation-blind framework pool
    # v2.1.0: outlets behind every L3+ reading (two-outlet rule) + internal layers
    _vec_src = {vk: {} for vk in ('ground_ops', 'rockets', 'ceasefire',
                                  'crossborder', 'internal_fracture')}
    _actor_src = {aid: {} for aid in actor_results}
    internal_layers = {k: {'outlets': set(), 'examples': []}
                       for k in list(INTERNAL_LAYERS) + list(BERRI_WATCH) + ['shift_' + x for x in RHETORIC_SHIFTS]
                       + ['opponents_targeted']}

    for article in articles:
        # v1.2.0 (Slice 1b): escalation-blind framework pool -- runs BEFORE actor
        # classification so framework articles are caught even when they don't
        # match an actor keyword. The de-escalatory acceptance / Berri / sanctions
        # signals that the escalation-ranked top_articles squeezes out live here.
        # Collection-only -- no vector/escalation scoring impact.
        _fw_text = (f"{article.get('title') or ''} {article.get('description') or ''} "
                    f"{article.get('content') or ''}").lower()
        # v2.3.0: undo Telegram filter-dodging ("حـ.ـزب الله", "المقـ.ـاومة"):
        # drop tatweel and dots sitting inside Arabic words before matching.
        _fw_text = re.sub(r'(?<=[\u0600-\u06FF])\.(?=[\u0600-\u06FF])', '', _fw_text.replace('\u0640', ''))
        _src_name = (article.get('source') or 'Unknown')
        if isinstance(_src_name, dict):
            _src_name = _src_name.get('name') or 'Unknown'
        _src_key = str(_src_name).strip().lower()
        _berri_on = (any(_a in _fw_text for _a in BERRI_ANCHORS)
                     and not any(_ff in _fw_text for _ff in BERRI_FALSE_FRIENDS))
        _shift_on = any(_a in _fw_text for _a in SHIFT_ANCHOR)
        _opp_hit = (any(_w in _fw_text for _w in OPPONENT_ATTACK_WORDS)
                    and any(_w in _fw_text for _w in OPPONENT_TARGET_WORDS)
                    and any(_w in _fw_text for _w in OPPONENT_PLACE_WORDS)
                    and not any(_w in _fw_text for _w in OPPONENT_EXCLUDE))
        for _layer, _kws in (list(INTERNAL_LAYERS.items())
                             + (list(BERRI_WATCH.items()) if _berri_on else [])
                             + ([('shift_' + _k, _v) for _k, _v in RHETORIC_SHIFTS.items()] if _shift_on else [])
                             + ([('opponents_targeted', OPPONENT_TARGET_WORDS)] if _opp_hit else [])):
            if any(_k in _fw_text for _k in _kws):
                if _layer == 'armed_hezbollah_vs_state' and not _armed_anchor_ok(_fw_text):
                    continue
                if _layer in ANCHORED_LAYERS and not any(_a in _fw_text for _a in LEBANON_ANCHOR):
                    continue
                _L = internal_layers[_layer]
                if _src_key not in _L['outlets'] and len(_L['examples']) < 3:
                    _L['examples'].append({'title': (article.get('title') or '')[:160],
                                           'source': str(_src_name),
                                           'url': article.get('url', ''),
                                           'published': article.get('publishedAt', '')})
                _L['outlets'].add(_src_key)
        if (any(_fk in _fw_text for _fk in FRAMEWORK_ARTICLE_KEYWORDS)
                and '/sport' not in (article.get('url') or '').lower()
                and 'مباراة' not in _fw_text):   # v2.1.0: football is not diplomacy
            framework_articles.append({
                'title':     article.get('title', '')[:160],
                'url':       article.get('url', ''),
                'source':    article.get('source', 'Unknown'),
                'published': article.get('publishedAt', ''),
            })

        # v2.4.4: the L5 rule reads every fresh headline, whether or not it names an actor
        if id(article) in _fresh_ids:
            read_for_l5(article, scan_ev)

        actors = classify_actor(article)
        # v2.4.0: a real strike or attack belongs to the side that acted, even
        # when the headline does not use that actor's set phrases.
        _kl, _kk, _kp = kinetic_event(_ER.headline_of(article).lower(),
                                      str(article.get('description') or '').lower())
        if _kk == 'israeli_strike' and 'israel_lebanon' not in actors:
            actors.append('israel_lebanon')
        elif _kk == 'hizballah_attack' and 'hezbollah_military' not in actors:
            actors.append('hezbollah_military')
        if not actors:
            continue
        total_classified += 1

        title   = (article.get('title') or '').lower()
        desc    = (article.get('description') or '').lower()
        content = (article.get('content') or '').lower()
        text    = f"{title} {desc} {content}"
        # v2.4.0: a level is set from the headline without the publisher plus
        # the description, in whole words (evidence_rules.match_text, phrase_in)
        _mtext  = _ER.match_text(article).lower()
        _head   = _ER.headline_of(article).lower()
        _outlet = _ER.outlet_of(article)
        _elsewhere = story_elsewhere(_head)
        _is_fresh = id(article) in _fresh_ids

        # Score vectors (v2.3.6: a peacekeeping/verifier story's deployment
        # words are not escalation)
        _pk_story = _is_peacekeeping_story(article.get('title'), article.get('description'))
        vectors = score_vectors(_mtext, skip_peacekeeping=_pk_story, head=_head,
                                elsewhere=_elsewhere, un_place=un_mission_place(_mtext))
        if not _is_fresh:                  # v2.4.0: last week's news sets no level
            vectors = {_vk: (0, None) for _vk in vectors}
        elif _elsewhere:                   # v2.4.0: a Golan / UNDOF / Syria story
            vectors = {_vk: (min(_l, 1), _k) for _vk, (_l, _k) in vectors.items()}
        _k_lvl, _k_kind, _k_places = (kinetic_event(_head, desc) if _is_fresh and not _elsewhere
                                      else (0, None, []))
        # v2.4.1: the summary can name Hizballah as the strike's target when the
        # headline does not, so the strike can read L4 here too.
        if _k_lvl > vectors['rockets'][0]:
            vectors['rockets'] = (_k_lvl, _k_kind.replace('_', ' '))

        # Recency decay -- old articles fade as live signals (stale != current)
        _rec_w = _recency_weight(article.get('publishedAt'))
        if _rec_w < 1.0:
            for _vk in ('ground_ops', 'rockets', 'ceasefire', 'crossborder', 'internal_fracture'):
                _lvl, _kw = vectors[_vk]
                vectors[_vk] = (_decay_level(_lvl, _rec_w), _kw)

        # v2.1.0: remember which outlets stand behind each L3+ vector reading.
        # v2.4.0: the outlet is the real publisher (evidence_rules.outlet_of), and
        # the reading is kept for the week (merge_week_evidence) -- see below.
        _ev_item = None
        for _vk in _vec_src:
            _lv = vectors[_vk][0]
            if _lv >= 3:
                _vec_src[_vk].setdefault(_lv, set()).add(_outlet)
                _ev_item = _ev_item or _evidence_item(article, _outlet, _k_kind if _vk == 'rockets' else None,
                                                      _k_places)
                _it = dict(_ev_item, kw=vectors[_vk][1],
                           kind=(_k_kind if _vk == 'rockets' and _k_kind and _lv == _k_lvl else None))
                put_evidence(scan_ev, 'v:' + _vk, _lv, _outlet, _it)

        # Update theatre vector maxes
        if vectors['ground_ops'][0] > theatre_vectors['ground_ops_max']:
            theatre_vectors['ground_ops_max'] = vectors['ground_ops'][0]
        if vectors['rockets'][0] > theatre_vectors['rockets_max']:
            theatre_vectors['rockets_max'] = vectors['rockets'][0]
        if vectors['ceasefire'][0] > theatre_vectors['ceasefire_max']:
            theatre_vectors['ceasefire_max'] = vectors['ceasefire'][0]
        if vectors['crossborder'][0] > theatre_vectors['crossborder_max']:
            theatre_vectors['crossborder_max'] = vectors['crossborder'][0]
        if vectors['internal_fracture'][0] > theatre_vectors['internal_fracture_max']:
            theatre_vectors['internal_fracture_max'] = vectors['internal_fracture'][0]

        # Specificity score (once per article, on first matched actor)
        if actors[0] == actors[0]:  # Always runs — explicit for clarity
            spec_score, spec_breakdown = _score_specificity(text)
            article['_specificity_score'] = spec_score
            if spec_score > 0:
                theatre_vectors['specificity_scores'].append(spec_score)

        # Conditional threat detection
        for level in range(3, 0, -1):
            for kw in CONDITIONAL_TRIGGERS.get(level, []):
                if kw in text:
                    theatre_vectors['conditional_threats'].append({
                        'phrase': kw,
                        'level': level,
                        'article': article.get('title', '')[:100],
                        'published': article.get('publishedAt', ''),
                        'specificity': article.get('_specificity_score', 0),
                    })
                    break

        # Per-actor scoring — each actor scored individually so
        # reporting actors get their own downgraded score
        topics = extract_topics(article)
        pub_date = article.get('publishedAt', '')

        for actor_id in actors:
            ar = actor_results[actor_id]
            ar['statement_count'] += 1

            # Score with actor context (v2.1 reporting downgrade)
            escalation_level, trigger_phrase = score_escalation(article, actor_id,
                                                                skip_peacekeeping=_pk_story)
            escalation_level = _decay_level(escalation_level, _rec_w)  # recency decay
            if not _is_fresh:                  # v2.4.0: last week's news sets no level
                escalation_level = min(escalation_level, 1)
            if escalation_level >= 3:
                _actor_src[actor_id].setdefault(escalation_level, set()).add(_outlet)
                _ev_item = _ev_item or _evidence_item(article, _outlet, None, _k_places)
                _ak = _k_kind if (_k_kind and trigger_phrase == _k_kind.replace('_', ' ')) else None
                put_evidence(scan_ev, 'a:' + actor_id, escalation_level, _outlet,
                             dict(_ev_item, kw=trigger_phrase, kind=_ak))

            if escalation_level > ar['max_escalation_level']:
                ar['max_escalation_level'] = escalation_level
                ar['max_escalation_phrase'] = trigger_phrase
                ar['escalation_label'] = ESCALATION_LEVELS[escalation_level]['label']
                ar['escalation_color'] = ESCALATION_LEVELS[escalation_level]['color']

            ar['escalation_history'].append({
                'timestamp': pub_date,
                'level': escalation_level,
                'phrase': trigger_phrase,
            })

            for topic in topics:
                ar['topics'][topic] += 1

            spec_score = article.get('_specificity_score', 0)
            if len(ar['top_articles']) < 5 or escalation_level >= 3:
                ar['top_articles'].append({
                    'title': article.get('title', '')[:120],
                    'url': article.get('url', ''),
                    'source': article.get('source', 'Unknown'),
                    'published': pub_date,
                    'escalation_level': escalation_level,
                    'escalation_label': ESCALATION_LEVELS[escalation_level]['label'],
                    'trigger_phrase': trigger_phrase,
                    'specificity_score': spec_score,
                    # v2.0 vector scores
                    'ground_ops_level': vectors['ground_ops'][0],
                    'rockets_level': vectors['rockets'][0],
                    'ceasefire_level': vectors['ceasefire'][0],
                })

            coordination_timeline.append({
                'timestamp': pub_date,
                'actor': actor_id,
                'level': escalation_level,
            })

        # Coordination signal: Hezbollah + Iran in same article
        if ('hezbollah_political' in actors or 'hezbollah_military' in actors) \
                and 'iran_lebanon' in actors:
            theatre_vectors['coordination_signals'].append({
                'message': 'Iran-Hezbollah coordination signal detected',
                'article': article.get('title', '')[:100],
                'published': pub_date,
            })

    # Post-processing
    print(f"[Rhetoric] Classification: {total_classified}/{len(articles)} articles matched")

    # v2.1.0: two-outlet rule -- vectors and actors at L3+ need 2 distinct outlets
    # v2.4.0: judged on THIS WEEK'S evidence (this scan's plus the readings kept
    # from earlier scans until their stories are 7 days old), so one outlet
    # leaving the feed between two scans no longer moves the level.
    for article in _ER.fresh(fetch_airport_news(), 'Beirut airport news')[0]:
        read_for_l5(article, scan_ev)
    week_ev = merge_week_evidence(scan_ev, load_week_evidence())
    save_week_evidence(week_ev)
    two_outlet = {'vectors': {}, 'actors': {}}
    for _vk in _vec_src:
        _src = week_sources(week_ev, 'v:' + _vk)
        _raw = max([theatre_vectors[_vk + '_max']] + list(_src))
        _lvl, _held = _two_outlet_level(_raw, _src)
        theatre_vectors[_vk + '_max'] = _lvl
        if _held:
            two_outlet['vectors'][_vk] = {'raw': _raw, 'held_at': _lvl}
    for _aid, _ar in actor_results.items():
        _src = week_sources(week_ev, 'a:' + _aid)
        _raw = max([_ar['max_escalation_level']] + list(_src))
        _lvl, _held = _two_outlet_level(_raw, _src)
        if _lvl > _ar['max_escalation_level']:          # kept from an earlier scan this week
            _ar['max_escalation_level'] = _lvl
            _ar['max_escalation_phrase'] = next((it.get('kw') for it in
                                                 (week_ev.get('a:' + _aid, {}).get(str(_lvl)) or {}).values()
                                                 if it.get('kw')), _ar['max_escalation_phrase'])
            _ar['escalation_label'] = ESCALATION_LEVELS[_lvl]['label']
            _ar['escalation_color'] = ESCALATION_LEVELS[_lvl]['color']
        if _held:
            two_outlet['actors'][_aid] = {'raw': _raw, 'held_at': _lvl,
                                          'phrase': _ar['max_escalation_phrase']}
            _ar['max_escalation_level'] = _lvl
            _ar['escalation_label'] = ESCALATION_LEVELS[_lvl]['label']
            _ar['escalation_color'] = ESCALATION_LEVELS[_lvl]['color']
            _ar['held_by_two_outlet_rule'] = True
    if two_outlet['vectors'] or two_outlet['actors']:
        print(f"[Rhetoric] Two-outlet rule held: {two_outlet}")
    internal_layers_out = {
        k: {'outlets': len(v['outlets']), 'examples': v['examples'],
            # v2.2.1: outlets that are NOT Telegram channels -- an alert needs one
            'non_telegram': len([o for o in v['outlets'] if not o.startswith('telegram')])}
        for k, v in internal_layers.items()
    }
    # v2.3.0: first-seen dates for rhetoric shifts (2 Redis commands per scan)
    try:
        _seen = _redis_get(SHIFT_SEEN_KEY) or {}
        _now_iso = datetime.now(timezone.utc).isoformat()
        _changed = False
        for _k in RHETORIC_SHIFTS:
            if internal_layers_out.get('shift_' + _k, {}).get('outlets', 0) >= 1 and _k not in _seen:
                _seen[_k] = _now_iso
                _changed = True
        for _k in RHETORIC_SHIFTS:
            if 'shift_' + _k in internal_layers_out:
                internal_layers_out['shift_' + _k]['first_seen'] = _seen.get(_k)
        if _changed:
            _redis_set(SHIFT_SEEN_KEY, _seen, ttl=30 * 24 * 3600)
    except Exception as _e:
        print(f"[Lebanon Rhetoric] shift first-seen error (non-fatal): {_e}")

    for actor_id, ar in actor_results.items():
        # Silence detection (static baseline, Redis-backed in future scans)
        baseline = LEBANON_ACTORS[actor_id].get('baseline_statements_per_week', 3)
        expected = baseline * (days / 7.0)
        if ar['statement_count'] < (expected * 0.25) and expected > 0:
            ar['silence_alert'] = True
            print(f"[Rhetoric] ⚠️ SILENCE: {ar['name']} — {ar['statement_count']} vs {expected:.1f} expected")

        # Sort top articles
        ar['top_articles'] = sorted(
            ar['top_articles'], key=lambda x: x['escalation_level'], reverse=True
        )[:5]

        ar['topics'] = dict(ar['topics'])

        print(f"[Rhetoric]   {ar['name']}: {ar['statement_count']} articles, "
              f"max level: {ar['max_escalation_level']} ({ar['escalation_label']})")

    # Post archive (Dec 19 2026): keep a copy of flagged Telegram / Bluesky / Lemmy posts
    # shown as evidence on this tracker, before a channel deletes them.
    try:
        import post_archive
        post_archive.flag_from_actors(actor_results, 'lebanon', pool=articles)
    except Exception as _pa_err:
        print(f"[PostArchive] lebanon hook skipped: {str(_pa_err)[:80]}")

    # Coordination detection
    coordination_alerts = _detect_coordination(coordination_timeline)

    # Vector levels
    ground_ops_level  = theatre_vectors['ground_ops_max']
    rockets_level     = theatre_vectors['rockets_max']
    ceasefire_level   = theatre_vectors['ceasefire_max']
    crossborder_level = theatre_vectors['crossborder_max']
    internal_fracture_level = theatre_vectors['internal_fracture_max']

    # Overall theatre level = max of non-ceasefire vectors
    max_actor_level = max(
        (ar['max_escalation_level'] for ar in actor_results.values()), default=0
    )
    # v2.1.0: internal fracture now counts toward the theatre level. A state-vs-
    # Hizballah confrontation in Beirut is a Lebanon stability event, not a
    # sidebar. theatre_driver says which vector set the level.
    # v2.5.0 (Dec 27 2026): L5 when two outlets report that both airports are out, or that
    # armed Hizballah members fight the army. Beirut out with Qlayaat working is L4.
    # See lebanon_l5_rule.py. Six more events bring L5 in the same way: lebanon_war_rules.py.
    # v2.7.0 (Dec 28 2026): a senior official killed is L5, a failed attempt or a confirmed plot is L4.
    l5_rule = _OFFICIAL.state(week_ev, _WAR.state(week_ev, _L5.state(week_ev)))
    # An event that is on shows L5 in its own box too. The boxes read an older list of phrases,
    # so "Ground operations" could show 1 while the level line said that Israel invades.
    _boxes = {_WAR.BOXES.get('war:' + _e) for _e in l5_rule['war']}
    ground_ops_level = _WAR.LEVEL if 'ground_ops' in _boxes else ground_ops_level
    rockets_level = _WAR.LEVEL if 'rockets' in _boxes else rockets_level
    crossborder_level = _WAR.LEVEL if 'crossborder' in _boxes else crossborder_level
    _drivers = {'ground operations': ground_ops_level, 'rockets': rockets_level,
                'cross-border': crossborder_level, 'internal fracture': internal_fracture_level,
                'actor rhetoric': max_actor_level, 'event inside Lebanon': l5_rule['level']}
    theatre_level = max(_drivers.values())
    theatre_level = min(theatre_level, 5)
    theatre_driver = [k for k, v in _drivers.items() if v == theatre_level and v > 0]
    theatre_info  = ESCALATION_LEVELS[theatre_level]

    # Rhetoric score
    rhetoric_score = _calculate_rhetoric_score(
        actor_results, coordination_alerts,
        ground_ops_level, rockets_level, ceasefire_level, crossborder_level
    )

    # Theatre specificity
    spec_scores = theatre_vectors['specificity_scores']
    theatre_specificity = round(sum(spec_scores) / len(spec_scores), 1) if spec_scores else 0

    scan_time = round(time.time() - scan_start, 1)

    result = {
        'success': True,
        'theatre': 'Lebanon',
        'scanned_at': datetime.now(timezone.utc).isoformat(),
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'scan_time_seconds': scan_time,
        'days_analyzed': days,
        'total_articles': len(articles),
        'articles_classified': total_classified,

# Theatre-level summary — dual field names for backward compat
        'theatre_escalation_level': theatre_level,
        'theatre_escalation_label': theatre_info['label'],
        'theatre_escalation_color': theatre_info['color'],
        'theatre_level': theatre_level,          # for index page
        'theatre_score': rhetoric_score,         # for index page (mirrors Yemen)
        'theatre_color': theatre_info['color'],  # for index page
        'rhetoric_score': rhetoric_score,
        # Vectors
        'ground_ops_level':  ground_ops_level,
        'ground_ops_label':  ESCALATION_LEVELS[ground_ops_level]['label'],
        'rockets_level':     rockets_level,
        'rockets_label':     ESCALATION_LEVELS[rockets_level]['label'],
        'ceasefire_level':   ceasefire_level,
        'ceasefire_label':   ESCALATION_LEVELS[ceasefire_level]['label'],
        'crossborder_level': crossborder_level,
        'crossborder_label': ESCALATION_LEVELS[crossborder_level]['label'],
        # ── INTERNAL FRACTURE / CIVIL WAR PRESSURE (Slice 1) ──
        'internal_fracture_level': internal_fracture_level,
        'internal_fracture_label': ESCALATION_LEVELS[internal_fracture_level]['label'],
        # v2.1.0 (Dec 5 2026)
        'internal_layers': internal_layers_out,
        'theatre_driver': theatre_driver,
        'two_outlet_rule': two_outlet,
        'recency_dropped': recency_dropped,
        # ── DIPLOMATIC TRACK FIELDS ──
        # Active negotiations REDUCE the threat score (see _calculate_rhetoric_score).
        # These fields expose the diplomatic posture to the frontend sidebar
        # and to other trackers via the cross-theater fingerprint.
        'diplomatic_track_active':   ceasefire_level >= 2,
        'diplomatic_modifier':       {0:0, 1:-1, 2:-3, 3:-6, 4:-10, 5:-15}.get(ceasefire_level, 0),
        'diplomatic_label_detailed': {
            0: 'Quiet',
            1: 'Background Mentions',
            2: 'Diplomatic Push',
            3: 'Mediator Activity',
            4: 'Active Negotiations',
            5: 'Agreement Reached',
        }.get(ceasefire_level, 'Quiet'),

        # v2.0 enriched fields
        'specificity_score': theatre_specificity,
        'conditional_threats': theatre_vectors['conditional_threats'][:8],
        'coordination_signals': theatre_vectors['coordination_signals'][:5],

        # Per-actor breakdown
        'actors': {
            actor_id: {
                'name': ar['name'],
                'flag': ar['flag'],
                'icon': ar['icon'],
                'color': ar['color'],
                'role': ar['role'],
                'statement_count': ar['statement_count'],
                'escalation_level': ar['max_escalation_level'],
                'max_escalation_level': ar['max_escalation_level'],
                'escalation_label': ar['escalation_label'],
                'escalation_color': ar['escalation_color'],
                'escalation_phrase': ar['max_escalation_phrase'],
                'silence_alert': ar['silence_alert'],
                'topics': ar['topics'],
                'top_articles': ar['top_articles'],
            }
            for actor_id, ar in actor_results.items()
        },

        'coordination_alerts': coordination_alerts,
        'alerts': _build_alerts(actor_results, coordination_alerts),
        'version': '2.8.0',   # Jan 1 2027: strikes and explosions by area and day, for a card with a map (lebanon_strike_map.py) | Dec 31 2026: a strike in north Lebanon is told with what was hit, who claims what and why it matters (lebanon_north_watch.py) | Dec 31 2026: a funeral or a protest in Beirut after a strike is no strike in Beirut, and beirut_reports shows the reports | one outlet's "strike on Beirut" does not outweigh the many that say "near Beirut" | the level line can name Tripoli and other towns; "Israel bombs" and "Hezbollah blasts ... with rockets" are read; a strike south of Beirut is not one in Beirut, and what Hizballah rejects or condemns is not its attack | Dec 30 2026: the box of an L5 event shows L5, and the Litani red line needs Hizballah's own men or weapons there | Dec 28 2026: attacks on senior officials (lebanon_officials_rule.py) | Dec 27 2026: six more events bring L5 (lebanon_war_rules.py), and L5 needs a report with the outlet's own link and date | Lebanon has two airports: Beirut out = L4, both out = L5 | an Israeli act in a headline that names Hizballah first is not a Hizballah attack; that line needs two outlets | Dec 26 2026: airport searches for the L5 rule, which now gives the cause of a closure | L5 rule (airport stops all flights, armed Hizballah vs army) | who_acted lists strikes and attacks by outlet | threats and gunshots in Hebrew/Arabic are not attacks | IDF strikes on Hizballah = L4 | Dec 24 2026: shared scoring rule (fresh, whole words, two outlets, place); Golan/UNDOF is Syria; real strikes count; week evidence; level line
        # v2.3.6: peacekeeping/verifier stories are not escalation; Greece verifier line
    }

    # Dec 23 2026: the shared level rule (level_gate.py) has the last word on
    # the theatre level, before anything is cached or written for other
    # trackers: volume reaches L2; L3 needs changing rhetoric or converging
    # threads; L4+ needs two kinds of support. The raw level stays in
    # result['level_gate'].
    # v2.4.0: the evidence that stands behind the level (this week, two outlets),
    # so the level line and the daily record quote it -- not the hottest actor's
    # first article (on Dec 24 that was an Iranian commander's quote).
    _final_threads = {'v:' + _vk: theatre_vectors[_vk + '_max'] for _vk in _vec_src}
    _final_threads.update({'a:' + _aid: _ar['max_escalation_level'] for _aid, _ar in actor_results.items()})
    _standing = corroborated_evidence(week_ev, _final_threads)
    result['weapons_watch'] = read_weapons_watch(_fresh_list)      # Dec 28 2026: a card, no level
    _before = _standing
    _standing = without_disputed_strikes(_standing, result['weapons_watch'])      # Dec 30 2026: for the text only
    result['beirut_reports'] = beirut_reports(_before, _standing)
    result['north_strike'] = read_north_strike(_fresh_list)      # Dec 31 2026: text, no level
    result['strike_map'] = read_strike_map(_fresh_list, result['weapons_watch'])      # Jan 1 2027: a card with a map, no level
    _lead = lebanon_reason(theatre_level, _standing)
    level_evidence = []
    for _th, _by_l in _standing.items():
        for _l, _by_o in _by_l.items():
            for _o, _it in _by_o.items():
                level_evidence.append({'title': _it.get('title', ''), 'url': _it.get('url', ''),
                                       'source': _it.get('outlet_name') or _o, 'published': _it.get('pub', ''),
                                       'level': int(_l), 'thread': _th, 'kind': _it.get('kind')})
    if l5_rule['on']:
        level_evidence += [dict(_r, level=_L5.LEVEL, thread='l5:' + l5_rule['event'], kind=l5_rule['event'])
                           for _r in l5_rule['reports']]
    elif l5_rule['official_line']:
        level_evidence += [dict(_r, level=4, thread='official:' + l5_rule['official_event'], kind='official_' + l5_rule['official_event'])
                           for _r in l5_rule['official_rows']]
    level_evidence.sort(key=lambda e: (-e['level'], 0 if e['title'] == _lead.get('headline') else 1))
    _seen_titles = set()
    level_evidence = [e for e in level_evidence
                      if not (e['title'] in _seen_titles or _seen_titles.add(e['title']))][:8]
    result['level_evidence'] = level_evidence
    result['who_acted'] = who_acted(week_ev)     # read by the red line and the two-front test
    result['litani'] = _WAR.litani_state(week_ev)        # read by the red line south of the Litani
    result['unifil_watch'] = _UNIFIL.state(week_ev)      # read by the red line on the UN force
    if level_evidence:
        result['top_headlines'] = level_evidence[:3]
    result['l5_rule'] = l5_rule
    result['week_evidence'] = {
        'rule': WEEK_EVIDENCE_RULE, 'days': WEEK_EVIDENCE_DAYS,
        'threads': {th: {l: sorted(o) for l, o in by_l.items()} for th, by_l in week_ev.items()},
        'note': ('L3+ readings that passed the rules, kept by outlet until the story is 7 days old. '
                 'The two-outlet rule is judged on this week, not on one fetch.'),
    }
    result['fresh_news'] = fresh_stats
    result['scoring_rule'] = {
        'evidence_rules': getattr(_ER, '__version__', ''), 'only_this_week': True, 'whole_words': True,
        'two_outlets_for_l3': True, 'headline_must_name_lebanon_for_l3': True,
        'golan_undof_is_syria': True,
    }

    try:
        import level_gate
        result = level_gate.apply(result, 'lebanon', ladder=ESCALATION_LEVELS,
                                  floor=l5_rule['level'] or None, floor_reason=l5_rule['reason'] or l5_rule['official_line'] or l5_rule['l4_line'], articles=_fresh_list)
        theatre_level = result.get('theatre_escalation_level', theatre_level)
        theatre_info = ESCALATION_LEVELS.get(theatre_level, theatre_info)
    except Exception as _lg_err:
        print(f"[Lebanon Rhetoric] level gate skipped: {str(_lg_err)[:80]}")

    # v2.4.0: the level line names the news that sets the level (Minto, ASD-STE100).
    _killed = None
    try:
        _lg = result.get('level_gate') or {}
        _raw_lv = _lg.get('raw_level')
        _why = lebanon_reason(theatre_level, _standing,
                              held_from=_raw_lv if (_raw_lv or 0) > theatre_level else None, north=result.get('north_strike'))
        if l5_rule['on'] and theatre_level == _L5.LEVEL:
            _why = l5_reason(l5_rule)
        elif l5_rule['other_cause']:
            _why['sentence'] += ' ' + l5_rule['other_cause']
        elif l5_rule['l4_line']:           # Beirut airport is out, Qlayaat works: named with its cause
            _why['sentence'] = (_why['sentence'].replace(" Two or more outlets carry this week\u2019s reporting at this level.", '')
                                + ' ' + l5_rule['l4_line'])
        if l5_rule.get('resumed_line') and not l5_rule['on'] and not l5_rule['l4_line']:    # flights are back: said with the day
            _why['sentence'] += ' ' + l5_rule['resumed_line']
        if l5_rule['official_line'] and not l5_rule['on'] and theatre_level == 4:
            _why['sentence'] = (_why['sentence'].replace(" Two or more outlets carry this week\u2019s reporting at this level.", '')
                                + ' ' + l5_rule['official_line'])
        _old = result.get('level_explainer') if isinstance(result.get('level_explainer'), dict) else {}
        # Dec 28 2026: the strike behind the level is saved as an event, with its own report. No level moves.
        try:
            import lebanon_strike_act as _SA
            _killed = _SA.killing(_fresh_list, _redis_get, _redis_set)
            _official = (l5_rule.get('official_line') or '').split('. ')[0].rstrip('.')
            _told = _SA.save(result, theatre_level, _killed, _why.get('act', ''), _SA.newsroom(_why.get('act_items') or []),
                             _official + '.' if _official else '', (l5_rule.get('official_rows') or [None])[0])
            if _told:                          # the page's level line names it first
                _why['sentence'] = _why['sentence'].replace(_why.get('first') or '\0', (_why.get('first') or '') + ' ' + _told, 1)
                _why['headline'], _why['outlet'] = _killed['item'].get('title', ''), _killed['item'].get('outlet', '')
            if l5_rule.get('on') and l5_rule.get('event') == 'official_killed' and theatre_level == _L5.LEVEL:
                _top = (l5_rule.get('reports') or [{}])[0]          # the regional summary tells the same event as the page
                result['level_act'] = {'by': 'act_watch', 'at': _L5.LEVEL, 'say': ' '.join(x for x in (l5_rule['reason'], l5_rule.get('official_watch')) if x),
                                       'item': {'title': _top.get('title') or '', 'url': _top.get('url') or '', 'outlet': _top.get('source') or ''}, 'killed': 'official', 'last': '', 'outlets': l5_rule.get('outlets') or []}
        except Exception as _sa_err:
            print(f"[Lebanon Rhetoric] strike event not saved: {str(_sa_err)[:80]}")
        result['level_explainer'] = dict(_old, level=theatre_level, sentence=_why['sentence'],
                                         headline=_why.get('headline', ''), outlet=_why.get('outlet', ''),
                                         thread=_why.get('thread', ''), tracker='lebanon',
                                         written='lebanon_reason v2.4.0')
    except Exception as _le_err:
        print(f"[Lebanon Rhetoric] level line kept from level_gate: {str(_le_err)[:80]}")
    # Dec 28 2026, the site owner's rule: a country at war rests at L3. L4 and L5 keep their own
    # rules. L2 needs a peace between the two sides and then 30 quiet days (war_floor.py).
    # Israel's troops in the south keep Lebanon at L3 on their own, so L2 also needs them to leave.
    try:
        import war_floor
        import act_watch
        import l4_memory
        _own_rule = (GROUND_OPS_TRIGGERS, ROCKETS_TRIGGERS, CROSSBORDER_TRIGGERS)
        result = war_floor.hold(result, 'lebanon', _fresh_list, _redis_get, _redis_set, ladder=ESCALATION_LEVELS,
                                # Jan 1 2027: a confirmed L4 stays for 48 hours through a scan that lost it (l4_memory.py)
                                own=act_watch.as_act(_killed, 4), reads=l4_memory.phrases(*_own_rule),
                                rule=_own_rule + (_WAR, _L5, _OFFICIAL))
        theatre_level = result.get('theatre_escalation_level', theatre_level)
        theatre_info = ESCALATION_LEVELS.get(theatre_level, theatre_info)
        if l5_rule['other_cause'] and l5_rule['other_cause'] not in result['level_explainer']['sentence']:
            result['level_explainer']['sentence'] += ' ' + l5_rule['other_cause']      # an airport closed by a storm stays named
        elif l5_rule.get('resumed_line') and theatre_level < 4 and l5_rule['resumed_line'] not in result['level_explainer']['sentence']:
            result['level_explainer']['sentence'] += ' ' + l5_rule['resumed_line']     # and so does an airport that opened again
    except Exception as _wf_err:
        print(f"[War Floor] lebanon skipped: {str(_wf_err)[:80]}")

    # ── Save to Redis cache ──
    _redis_set(RHETORIC_CACHE_KEY, result, ttl=24 * 3600)

    # ── History snapshot (lpush pattern matching Yemen/Iraq/Syria) ──
    try:
        import urllib.parse as _urlparse
        snapshot = json.dumps({
            'ts': datetime.now(timezone.utc).isoformat(),
            'score': rhetoric_score,
            'level': theatre_level,
            'label': theatre_info['label'],
            'ground_ops': ground_ops_level,
            'rockets': rockets_level,
            'ceasefire': ceasefire_level,
            'specificity': theatre_specificity,
        }, default=str)

        if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
            enc = _urlparse.quote(snapshot, safe='')
            requests.post(
                f"{UPSTASH_REDIS_URL}/lpush/{RHETORIC_HISTORY_KEY}/{enc}",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                timeout=5
            )
            requests.post(
                f"{UPSTASH_REDIS_URL}/ltrim/{RHETORIC_HISTORY_KEY}/0/119",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                timeout=5
            )
            # Also write to legacy intraday key for backward compat
            requests.post(
                f"{UPSTASH_REDIS_URL}/lpush/{RHETORIC_LEGACY_HISTORY_KEY}/{enc}",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                timeout=5
            )
            requests.post(
                f"{UPSTASH_REDIS_URL}/ltrim/{RHETORIC_LEGACY_HISTORY_KEY}/0/119",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                timeout=5
            )
            print(f"[Lebanon Rhetoric] 📈 History snapshot saved")
    except Exception as e:
        print(f"[Lebanon Rhetoric] History append error (non-fatal): {e}")

    # ── Daily snapshot (legacy trend system — kept for backward compat) ──
    _save_daily_snapshot(result)

    # ── Actor baselines + silence anomalies ──
    _corpus_n = result.get('articles_classified') or 0
    baselines = _update_actor_baselines(actor_results, _corpus_n)
    result['silence_anomalies'] = _detect_silence_anomalies(actor_results, baselines, _corpus_n)

    # ── TEMPO EMITTER — Hezbollah actor slice ──
    # Hezbollah CLAIMS its operations, so it is a mode='actor' target: silence
    # from a claiming actor is the signal. We emit the actor slice, not the
    # theatre -- because the question was never "did Lebanon go quiet," it was
    # "did Hezbollah go quiet."
    if TEMPO_EMIT_AVAILABLE:
        try:
            _hez = actor_results.get('hezbollah', {}) or {}
            _arts = result.get('articles_analyzed') or result.get('total_articles') or 0
            _sources_seen = len({(a.get('source') or '') for a in (result.get('articles') or [])
                                 if a.get('source')})
            _tempo_emit(
                'hezbollah',
                streams={'statements': _hez.get('statement_count', 0)},
                corpus={
                    'articles':      _arts,
                    'sources_live':  _sources_seen,
                    # was len(RHETORIC_RSS_FEEDS) -- an undefined name. See
                    # RHETORIC_FEED_COUNT above; falls back to observed sources
                    # so a cold first scan still emits rather than raising.
                    'sources_total': RHETORIC_FEED_COUNT or _sources_seen or 1,
                },
            )
        except Exception as _e:
            print(f"[Lebanon Rhetoric] Tempo emit failed (non-fatal): {str(_e)[:100]}")

    # ── Trilateral Framework implementation state (v1.3.0) ──
    # Runs on the escalation-BLIND framework pool where available, since
    # implementation signals are frequently de-escalatory and would otherwise
    # be squeezed out of the escalation-ranked article list.
    try:
        _fw_pool = result.get('framework_articles') or result.get('articles') or []
        result['framework_gates'] = _detect_framework_gates(_fw_pool)
        _fi = result['framework_gates']
        # Publish for the Israel tracker's three-theatre policy-branch summary
        # (Slice 5). Small dict only -- the branch read needs the lean, not the
        # evidence, and shipping the evidence would just duplicate it.
        try:
            _redis_set('rhetoric:lebanon:framework_gates', {
                'state': _fi.get('state'),
                'headline': _fi.get('headline'),
                'blocking_gate': _fi.get('blocking_gate'),
                'collapse_tail_active': _fi.get('collapse_tail_active'),
                'freeze_reading': _fi.get('freeze_reading'),
            }, ttl=3 * 24 * 3600)
        except Exception:
            pass
        print(f"[Lebanon Rhetoric] Framework: {_fi['state']} "
              f"(blocking={_fi.get('blocking_gate')}, taher={_fi.get('ali_al_taher_mentions')}, "
              f"collapse_tail={_fi.get('collapse_tail_active')})")
    except Exception as _e:
        print(f"[Lebanon Rhetoric] Framework implementation read failed: {str(_e)[:120]}")
        result['framework_gates'] = {'state': 'error', 'note': str(_e)[:200]}

    # ── Greece as a verifier (v2.3.6): diplomatic line, never a level ──
    try:
        result['greece_verifier_line'] = _detect_greece_verifier_line(articles)
    except Exception as _e:
        print(f"[Lebanon Rhetoric] Greece verifier line failed (non-fatal): {str(_e)[:100]}")
        result['greece_verifier_line'] = {'active': False}

    # ── US envoy voice signals (Slice 4.5) ──
    # Issa, Barrack and Ortagus all carry the Lebanon file. The finding is
    # DEVIATION from each speaker's own posture, not what they said: Issa
    # pressing on disarmament is baseline and near-zero signal, Issa
    # criticising Israel is not.
    try:
        from us_voice_signals import detect_voice_signals
        result['us_voice_signals'] = detect_voice_signals(
            articles, voices=['issa', 'barrack', 'ortagus', 'boulos', 'witkoff'])
        _uv = result['us_voice_signals']
        print(f"[Lebanon Rhetoric] US voices: {_uv['deviation_count']} deviation(s) — {_uv['headline']}")
    except ImportError:
        pass
    except Exception as _e:
        print(f"[Lebanon Rhetoric] US voice read failed: {str(_e)[:120]}")

    # ── Delta ──
    result['delta'] = _compute_delta()

    # ── Supply exposure (Oct 4 2026) ──
    # Computed BEFORE the cross-theater write so the fingerprint carries it.
    result['supply_exposure'] = _read_supply_exposure()

    # ── Cross-theater coordination ──
    _write_crosstheater_signal(result)
    result['crosstheater_coordination'] = _detect_crosstheater_coordination()

    # -- Turkey swing-state read (Jun 11 2026): the Lebanon-vector
    # playbook ladder, read from Turkey's cross-theater entry. Bands:
    # dormant/rhetoric/soft_power/economic/security/kinetic_risk.
    try:
        _tk = (_redis_get(CROSSTHEATER_KEY) or {}).get('turkey', {})
        result['turkey_lebanon_vector']       = _tk.get('lebanon_vector', 'dormant')
        result['turkey_lebanon_vector_stage'] = _tk.get('lebanon_vector_stage', 0)
        result['turkey_mediation_active']     = _tk.get('mediation_active', False)
    except Exception:
        result['turkey_lebanon_vector']       = 'dormant'
        result['turkey_lebanon_vector_stage'] = 0
        result['turkey_mediation_active']     = False

    # v1.2.0 (Slice 1b): escalation-blind framework article pool for the
    # interpreter (newest first, capped). Feeds _detect_framework_signals so the
    # acceptance / Berri / sanctions signals are not lost to the top_articles cap.
    try:
        framework_articles.sort(key=lambda a: a.get('published', '') or '', reverse=True)
    except Exception:
        pass
    result['framework_articles'] = framework_articles[:30]

    # Signal interpretation -- So What, Red Lines, Historical Patterns
    if INTERPRETER_AVAILABLE:
        try:
            result['interpretation'] = lebanon_interpret_signals(result)
            _write_crosstheater_framework(result)   # Slice 3: spoke de-linking fingerprint
            best = result['interpretation']['historical_matches']
            best_pct = best[0]['similarity'] if best else 'none'
            laf_gap = result['interpretation']['so_what'].get('laf_enforcement_gap', False)
            iran_dir = result['interpretation']['so_what'].get('iran_directing', False)
            print(f"[Lebanon Rhetoric] Interpreter: {result['interpretation']['red_lines']['breached_count']} red lines breached, best match: {best_pct}%"
                  f"{' | LAF GAP' if laf_gap else ''}{' | IRAN DIRECTING' if iran_dir else ''}")
        except Exception as e:
            print(f"[Lebanon Rhetoric] Warning: Interpreter error (non-fatal): {e}")

    # Canonical top_signals[] for regional BLUF + GPI consumption
    if lebanon_build_top_signals:
        try:
            result['top_signals'] = lebanon_build_top_signals(result)
            print(f"[Lebanon Rhetoric] Built {len(result['top_signals'])} top_signals for BLUF/GPI")
        except Exception as e:
            print(f"[Lebanon Rhetoric] build_top_signals error: {str(e)[:120]}")
            result['top_signals'] = []
    else:
        result['top_signals'] = []

    # v2.3.5: crisis cadence (decides when the next scan runs)
    _update_scan_cadence(result)

    # ── Re-save with all enriched fields ──
    _redis_set(RHETORIC_CACHE_KEY, result, ttl=24 * 3600)

    print(f"[Rhetoric Scan] Complete in {scan_time}s -- "
          f"level: {theatre_info['label']} ({theatre_level}), "
          f"score: {rhetoric_score}, specificity: {theatre_specificity}/10, "
          f"delta: {result.get('delta', {}).get('direction', 'n/a') if result.get('delta') else 'n/a'}")

    return result


# ========================================
# DAILY SNAPSHOT (legacy trend system — backward compat)
# ========================================

def _save_daily_snapshot(result):
    try:
        today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
        snapshot = {
            'date': today,
            'rhetoric_score': result.get('rhetoric_score', 0),
            'theatre_level': result.get('theatre_level', 0),
            'actors': {}
        }
        for actor_id, actor_data in result.get('actors', {}).items():
            snapshot['actors'][actor_id] = {
                'escalation_level': actor_data.get('escalation_level', 0),
                'statement_count': actor_data.get('statement_count', 0),
                'silence_alert': actor_data.get('silence_alert', False),
            }

        history = _redis_get('rhetoric:lebanon:history:daily') or {}
        if 'snapshots' not in history:
            history['snapshots'] = {}
        history['snapshots'][today] = snapshot

        all_dates = sorted(history['snapshots'].keys())
        if len(all_dates) > 90:
            for old_date in all_dates[:-90]:
                del history['snapshots'][old_date]

        history['last_updated'] = datetime.now(timezone.utc).isoformat()
        _redis_set('rhetoric:lebanon:history:daily', history, ttl=24 * 91 * 3600)
        print(f"[Rhetoric] Saved daily snapshot for {today}")
    except Exception as e:
        print(f"[Rhetoric] Snapshot save error: {e}")


def get_rhetoric_trends(days=30):
    try:
        history = _redis_get('rhetoric:lebanon:history:daily')
        if not history or 'snapshots' not in history:
            return {'success': False, 'message': 'No trend data yet', 'days_collected': 0}

        snapshots = history['snapshots']
        sorted_dates = sorted(snapshots.keys())[-days:]

        trends = {
            'dates': [], 'rhetoric_score': [], 'theatre_level': [],
            'actors': {actor_id: [] for actor_id in LEBANON_ACTORS},
        }

        for date in sorted_dates:
            snap = snapshots[date]
            trends['dates'].append(date)
            trends['rhetoric_score'].append(snap.get('rhetoric_score', 0))
            trends['theatre_level'].append(snap.get('theatre_level', 0))
            for actor_id in LEBANON_ACTORS:
                actor_snap = snap.get('actors', {}).get(actor_id, {})
                trends['actors'][actor_id].append(actor_snap.get('escalation_level', 0))

        return {'success': True, 'days_collected': len(sorted_dates), 'trends': trends}
    except Exception as e:
        return {'success': False, 'message': str(e), 'days_collected': 0}


# ========================================
# FLASK ENDPOINT REGISTRATION
# ========================================

def register_rhetoric_endpoints(app):
    from flask import request as flask_request, jsonify, make_response

    def _cors_response(data, status=200):
        resp = make_response(jsonify(data), status)
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = 'Content-Type'
        return resp

    @app.route('/api/rhetoric/lebanon', methods=['GET'])
    def api_rhetoric_lebanon():
        try:
            refresh = flask_request.args.get('refresh', 'false').lower() == 'true'
            force   = flask_request.args.get('force', 'false').lower() == 'true'

            if not refresh and not force:
                cached = _redis_get(RHETORIC_CACHE_KEY)
                # v2.3.5: the cache carries its own cadence -- the instance serving
                # this request may not be the one that scans
                _iv = ((cached or {}).get('scan_cadence') or {}).get('interval_hours') or SCAN_INTERVAL_HOURS
                if cached and is_cache_fresh(cached, max_age_hours=_iv):
                    cached['cached'] = True
                    return _cors_response(cached)

                if cached:
                    cached['cached'] = True
                    cached['stale'] = True
                    _trigger_rhetoric_scan()
                    return _cors_response(cached)

                print("[Rhetoric] Cold start — running synchronous scan")
                try:
                    result = run_rhetoric_scan(days=3)
                    return _cors_response(result)
                except Exception as e:
                    print(f"[Rhetoric] Cold start scan failed: {e}")
                    _trigger_rhetoric_scan()
                    return _cors_response(_empty_at_rest())

            _trigger_rhetoric_scan()
            cached = _redis_get(RHETORIC_CACHE_KEY)
            if cached:
                cached['refresh_triggered'] = True
                return _cors_response(cached)
            return _cors_response(_empty_at_rest())

        except Exception as e:
            print(f"[Rhetoric API] Error: {e}")
            return _cors_response({'success': False, 'error': str(e)[:200]}, 500)

    @app.route('/api/rhetoric/lebanon/summary', methods=['GET'])
    def api_rhetoric_lebanon_summary():
        """
        Compact summary — includes v2.0 fields (theatre_score, delta, specificity)
        for rhetoric-index.html and stability page card.
        """
        try:
            cached = _redis_get(RHETORIC_CACHE_KEY)
            if not cached:
                return _cors_response({
                    'success': False,
                    'rhetoric_score': 0,
                    'theatre_score': 0,
                    'theatre_level': 0,
                    'theatre_label': 'Awaiting scan',
                    'theatre_color': '#6b7280',
                    'theatre_escalation_level': 0,
                    'theatre_escalation_label': 'Awaiting scan',
                    'theatre_escalation_color': '#6b7280',
                    'alerts': [],
                    'awaiting_scan': True,
                })

            return _cors_response({
                'success': True,
                # Legacy fields (backward compat)
                'rhetoric_score':          cached.get('rhetoric_score', 0),
                'theatre_escalation_level':cached.get('theatre_escalation_level', 0),
                'theatre_escalation_label':cached.get('theatre_escalation_label', 'Monitoring'),
                'theatre_escalation_color':cached.get('theatre_escalation_color', '#6b7280'),
                # v2.0 unified fields (matches Yemen/Iraq/Syria pattern)
                'theatre_score':  cached.get('rhetoric_score', 0),
                'theatre_level':  cached.get('theatre_level', 0),
                'theatre_label':  cached.get('theatre_escalation_label', 'Monitoring'),
                'theatre_color':  cached.get('theatre_color', cached.get('theatre_escalation_color', '#6b7280')),
                # Vectors
                'ground_ops_level':  cached.get('ground_ops_level', 0),
                'rockets_level':     cached.get('rockets_level', 0),
                'ceasefire_level':   cached.get('ceasefire_level', 0),
                'crossborder_level': cached.get('crossborder_level', 0),
                'internal_fracture_level': cached.get('internal_fracture_level', 0),
                # v2.0 enriched
                'specificity_score': cached.get('specificity_score', 0),
                'delta':             cached.get('delta'),
                'silence_anomalies': cached.get('silence_anomalies', []),
                'total_articles':    cached.get('total_articles', 0),
                # ── DIPLOMATIC TRACK (v2.3) ──
                # Active negotiations reduce the threat score; these fields
                # expose the modifier and label to the frontend sidebar.
                'diplomatic_track_active':   cached.get('diplomatic_track_active', False),
                'diplomatic_modifier':       cached.get('diplomatic_modifier', 0),
                'diplomatic_label_detailed': cached.get('diplomatic_label_detailed', 'Quiet'),
                # Alerts
                'alerts':      cached.get('alerts', [])[:3],
                'scanned_at':  cached.get('scanned_at', ''),
                'timestamp':   cached.get('timestamp', cached.get('scanned_at', '')),
            })

        except Exception as e:
            return _cors_response({'error': str(e)[:200]}, 500)

    @app.route('/api/rhetoric/lebanon/strikes', methods=['GET'])
    def api_rhetoric_lebanon_strikes():
        """Jan 1 2027: the card with the map alone, for the stability page. It reads the last scan and never starts one."""
        try:
            cached = _redis_get(RHETORIC_CACHE_KEY) or {}
            return _cors_response({'success': bool(cached.get('strike_map')), 'strike_map': cached.get('strike_map') or {'on': False}, 'scanned_at': cached.get('scanned_at', '')})
        except Exception as e:
            return _cors_response({'success': False, 'strike_map': {'on': False}, 'error': str(e)[:200]}, 500)

    @app.route('/api/rhetoric/lebanon/trends', methods=['GET'])
    def api_rhetoric_lebanon_trends():
        try:
            days = int(flask_request.args.get('days', 30))
            days = min(days, 90)
            return _cors_response(get_rhetoric_trends(days))
        except Exception as e:
            return _cors_response({'success': False, 'error': str(e)[:200]}, 500)

    @app.route('/api/rhetoric/lebanon/history', methods=['GET'])
    def api_rhetoric_lebanon_history():
        """
        Rolling history normalized to match Yemen/Syria/Iraq /history shape.
        Reads from lpush key (rhetoric:lebanon:history) first,
        falls back to daily snapshot system.
        """
        try:
            limit = int(flask_request.args.get('limit', 120))
            limit = max(1, min(limit, 120))
            entries = []

            # Try lpush history first (v2.0 pattern)
            if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
                resp = requests.get(
                    f"{UPSTASH_REDIS_URL}/lrange/{RHETORIC_HISTORY_KEY}/0/{limit - 1}",
                    headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                    timeout=5
                )
                raw = resp.json().get('result', [])
                for item in raw:
                    try:
                        entries.append(json.loads(item))
                    except Exception:
                        pass

            # If lpush history is empty, fall back to daily snapshots
            if not entries:
                days = min(30, limit)
                trends = get_rhetoric_trends(days)
                if trends.get('success') and trends.get('trends'):
                    t = trends['trends']
                    dates  = t.get('dates', [])
                    scores = t.get('rhetoric_score', [])
                    levels = t.get('theatre_level', [])
                    level_labels = {
                        0: 'Monitoring', 1: 'Rhetoric', 2: 'Warning',
                        3: 'Direct Threat', 4: 'Incident', 5: 'Active Conflict'
                    }
                    for i, date in enumerate(dates):
                        score = scores[i] if i < len(scores) else 0
                        level = levels[i] if i < len(levels) else 0
                        entries.append({
                            'ts':    date + 'T12:00:00+00:00',
                            'score': score,
                            'level': level,
                            'label': level_labels.get(level, 'Unknown'),
                        })

            entries.reverse()  # oldest first for chart rendering
            return _cors_response({
                'success': True,
                'theatre': 'Lebanon',
                'history_key': RHETORIC_HISTORY_KEY,
                'count': len(entries),
                'entries': entries,
            })
        except Exception as e:
            return _cors_response({'success': False, 'error': str(e)[:200]}, 500)

    print("[Rhetoric Tracker] ✅ Endpoints registered: "
          "/api/rhetoric/lebanon, /api/rhetoric/lebanon/summary, "
          "/api/rhetoric/lebanon/trends, /api/rhetoric/lebanon/history")

    if os.environ.get('RHETORIC_SCAN_DISABLED'):
        print("[Rhetoric Tracker] ✅ Cache-read only mode (scan disabled)")
        return

    def _periodic_rhetoric_scan():
        # Sep 27 2026 -- ONE instance scans. Render runs two instances of this
        # backend and each started its own copy of this thread, so every cycle
        # ran twice against the same sources.
        try:
            from instance_lock import own_this_job as _own_job
        except ImportError:
            _own_job = None
            print("[Rhetoric Tracker] instance_lock not installed -- "
                  "this thread scans on EVERY instance (duplicated work)")
        time.sleep(180)
        first = True
        while True:
            if _own_job and not _own_job('lebanon_rhetoric_scan'):
                time.sleep(300)     # standby: take over if the owner dies
                continue
            print("[Rhetoric Tracker] %s scan starting..."
                  % ('Initial' if first else 'Periodic'))
            _run_rhetoric_scan_safe()
            first = False
            print(f"[Rhetoric Tracker] Sleeping {_CURRENT_INTERVAL_HOURS}h until next scan...")
            time.sleep(_CURRENT_INTERVAL_HOURS * 3600)   # v2.3.5: 6h in crisis, 12h otherwise

    thread = threading.Thread(target=_periodic_rhetoric_scan, daemon=True)
    thread.start()
    print(f"[Rhetoric Tracker] ✅ Periodic scan thread started ({SCAN_INTERVAL_HOURS}h cycle)")


def _trigger_rhetoric_scan():
    global _scan_running
    if os.environ.get('RHETORIC_SCAN_DISABLED'):
        return      # this service only reads the saved scan
    with _scan_lock:
        if _scan_running:
            print("[Rhetoric] Scan already in progress, skipping")
            return
        _scan_running = True

    def _do_scan():
        global _scan_running
        try:
            run_rhetoric_scan(days=3)
        except Exception as e:
            print(f"[Rhetoric] Background scan error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            with _scan_lock:
                _scan_running = False

    thread = threading.Thread(target=_do_scan, daemon=True)
    thread.start()


def _run_rhetoric_scan_safe():
    global _scan_running
    with _scan_lock:
        if _scan_running:
            return
        _scan_running = True
    try:
        run_rhetoric_scan(days=3)
    except Exception as e:
        print(f"[Rhetoric] Periodic scan error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        with _scan_lock:
            _scan_running = False


# ── Nov 5 2026 (URL sweep): every fetch here now reports to feed_health, so the
# /api/census link can see these feeds. Before, they could die silently: a dark
# feed makes a country look quiet when it is only unread. Never raises.
# Reports each feed at most once every 2h per process (2 Upstash commands per
# report): enough to tell healthy from dead, without multiplying Redis traffic.
try:
    from feed_health import record_fetch as _fh_record
    _fh_inner__fetch_rss = _fetch_rss
    _fh_last__fetch_rss = {}

    def _fetch_rss(*a, **k):
        _t0 = time.time()
        try:
            _url, _label = a[0], a[1]
        except Exception:
            _url, _label = None, None
        if _url and time.time() - _fh_last__fetch_rss.get(_url, 0) < 7200:
            _url = None                                    # reported recently: skip
        elif _url:
            _fh_last__fetch_rss[_url] = time.time()
        try:
            _out = _fh_inner__fetch_rss(*a, **k)
        except Exception as _e:
            try:
                if _url:
                    _fh_record('me', _url, error=_e, label=_label,
                               duration_ms=(time.time() - _t0) * 1000)
            except Exception:
                pass
            raise
        try:
            if _url:
                _n = len(_out) if isinstance(_out, (list, tuple)) else (
                    len(_out.get('articles') or []) if isinstance(_out, dict) else (1 if _out else 0))
                if _n:
                    _fh_record('me', _url, items=_n, http_status=200, label=_label,
                               duration_ms=(time.time() - _t0) * 1000)
                else:
                    # Nov 6 2026: an empty result is "reached, nothing kept" -- many
                    # trackers drop off-topic or >7-day-old items on purpose. A feed
                    # that never delivers anything still surfaces as never_worked.
                    _fh_record('me', _url, items=0, label=_label,
                               duration_ms=(time.time() - _t0) * 1000)
        except Exception:
            pass
        return _out
except ImportError:
    pass
