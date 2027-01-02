# -*- coding: utf-8 -*-
"""
Asifah Analytics — Israel Rhetoric & Strike Actor Tracker
v1.4.0 — Nov 11 2026: LIVE alerts only, and an Israel-specific ladder
  * The Telegram fallback counted ANY Israel channel message containing
    "ballistic missile", "shelter" or "התרעה" as a rocket alert -- news
    channels discussing Iran's missile programme read as incoming fire.
    Only the alert channels (tzevaadom_en, PikudHaOref) count now, every
    count carries the newest alert's age, and the source is named honestly.
  * Oref history times are Israel local time; they were read as UTC.
  * Israel ladder (Rachel, Nov 11 2026):
      L3  West Bank / Gaza unrest, Houthi posturing
      L4  actual Houthi missiles, one-off West Bank or Hamas events
      L5  Iran firing missiles at Israel, or Intifada-like SUSTAINED unrest
    The theatre level is capped at L4 unless an L5 condition is met.
v1.2.0 — October 2026 (first built March 2026)

ANALYTICAL FRAME — Two questions for the analyst:

  Q1: Is Iran or one of its proxies going to strike Israel?
      → INBOUND THREAT DASHBOARD
      Reads cross-theater fingerprints from Iran, Lebanon, Yemen, Syria, Iraq
      + Pikud HaOref (Tzeva Adom) real-time alert counts
      + Named Israeli targets in adversary rhetoric

  Q2: Is Israel gearing up to strike, invade, or annex?
      → OUTBOUND POSTURE DASHBOARD
      IDF mobilization language, War Cabinet authorization,
      Smotrich/Ben Gvir annexation rhetoric, settlement expansion signals,
      Gaza continuation posture, West Bank agitation

  US/EU = Coordination Signals only (greenlight vs brake)
  Tzeva Adom alerts = Ground truth for Q1 "when" signal

THREE-LAYER PIKUD HAOREF ALERT SYSTEM:
  Layer 1 — Telegram @tzevaadom_en / @tzevaadom (always available, no geo-block)
  Layer 2 — GCP me-west1 relay (OREF_RELAY_URL env var, Israeli IP)
  Layer 3 — Direct oref.org.il API (works if caller has Israeli IP or VPN)
  Fallback gracefully through layers, cache alert counts in Redis

INBOUND VECTORS (Dec 24 2026: Israel's own news only -- alerts, missiles fired at
Israel, the northern front, Gaza and the West Bank. The cross-theater
fingerprints are context and feed the convergence index; a neighbor's level
no longer lifts Israel. Threats aimed at Israel: rhetoric_pattern.py):
  1. BALLISTIC THREAT  — Iran missiles, OTP waves, named Israeli targets
  2. NORTHERN FRONT    — Hezbollah/Lebanon active conflict level
  3. ASYMMETRIC THREAT — Hamas/Gaza, Houthi, West Bank, Syria

OUTBOUND VECTORS (Israel as actor — own article scanning):
  4. STRIKE POSTURE    — IDF mobilization, War Cabinet, target language
  5. ANNEXATION/EXPANSION — Smotrich, Ben Gvir, settlers, West Bank

CROSS-THEATER:
  Writes is_strike_actor: True to shared fingerprint
  Reads Iran (command node), Lebanon, Yemen, Syria, Iraq fingerprints
  Threat Convergence Index: Iran L5 + Lebanon L5 + Yemen elevated = max signal

ACTORS:
  Inbound:  iran_threat, hezbollah_threat, houthi_threat,
            hamas_gaza, west_bank_civil, syria_threat
  Outbound: idf_military, war_cabinet, annexation_bloc,
            us_coordination, domestic_opposition

REDIS KEYS:
  Cache:        rhetoric:israel:latest
  Legacy:       israel_rhetoric_cache
  History:      rhetoric:israel:history
  Baselines:    rhetoric_baseline:israel
  Alert cache:  rhetoric:israel:alerts_24h
  Cross-theater: rhetoric:crosstheater:fingerprints (READ + WRITE)

ENDPOINTS:
  GET /api/rhetoric/israel
  GET /api/rhetoric/israel/summary
  GET /api/rhetoric/israel/history
  GET /api/rhetoric/israel/alerts     (Pikud HaOref alert counts)

CHANGELOG:
  v1.0.0 (2026-03-21): Initial build — dual dashboard + three-layer alert system
  v1.1.0 (2026-10-03): Palestinian financial access lanes + actor
  v1.2.0 (2026-10-28): Government formation path detector (A/B1/B2/C/D),
                       stance read, assembled So What, formation RSS feeds
  v1.3.0 (2026-10-28): Named paths upstream, coalition prices + contradictions,
                       caretaker-restraint fragment, Financial Pulse market read

COPYRIGHT © 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import json
import threading
import time
import requests
try:
    import direct_feeds                 # Dec 27 2026: outlets' own feeds, read only when Google refuses a search
except Exception:
    direct_feeds = None
import xml.etree.ElementTree as ET
import urllib.parse
import re
from datetime import datetime, timezone, timedelta
try:
    from zoneinfo import ZoneInfo
    _IL_TZ = ZoneInfo('Asia/Jerusalem')
except Exception:                       # tzdata missing: fall back to IST (UTC+2)
    _IL_TZ = timezone(timedelta(hours=2))
from email.utils import parsedate_to_datetime
from flask import jsonify, request
from central_bank import english_outlet as _english_outlet   # Dec 28 2026: "כלכליסט" is filed as Calcalist
import evidence_rules as _ER   # Dec 24 2026: fresh, whole words, two outlets (shared rules)
import peace_mission as _PM    # Dec 24 2026: a peace / verifier mission is not escalation
try:                           # Dec 24 2026: threats aimed at Israel (shared rule, SCORING_NOTES.md)
    import rhetoric_pattern as _RP
except Exception:
    _RP = None

# Signal interpreter — So What, Red Lines, Historical Patterns + canonical top_signals
try:
    from israel_signal_interpreter import (
        interpret_signals,
        build_top_signals as israel_build_top_signals,
    )
    INTERPRETER_AVAILABLE = True
    print("[Israel Rhetoric] ✅ Signal interpreter loaded (incl. build_top_signals v2.0)")
except Exception as e:
    import traceback as _tb
    INTERPRETER_AVAILABLE = False
    israel_build_top_signals = None
    print(f"[Israel Rhetoric] ⚠️ Signal interpreter not available: {e}")
    _tb.print_exc()

# ============================================
# CONFIG
# ============================================
UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')

# Pikud HaOref relay — optional GCP me-west1 VM
# If set, enables Layer 2 direct API access via Israeli IP relay
# Format: http://YOUR_RELAY_IP:PORT
OREF_RELAY_URL = os.environ.get('OREF_RELAY_URL', '').rstrip('/')

# Direct Pikud HaOref endpoints (Layer 3 — Israeli IP or VPN only)
OREF_CURRENT_URL = 'https://www.oref.org.il/WarningMessages/alert/alerts.json'
OREF_HISTORY_URL = 'https://www.oref.org.il/WarningMessages/alert/History/AlertsHistory.json'
OREF_HEADERS = {
    'Referer': 'https://www.oref.org.il/',
    'X-Requested-With': 'XMLHttpRequest',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Accept': 'application/json, text/plain, */*',
}

# Tzeva Adom English Telegram channel — Layer 1 fallback (no geo-block)
TZEVA_ADOM_CHANNELS = ['tzevaadom_en']  # tzevaadom (bare) invalid — removed

try:
    from telegram_signals import fetch_telegram_signals_israel
    TELEGRAM_AVAILABLE = True
    print("[Israel Rhetoric] ✅ Telegram signals available")
except ImportError:
    TELEGRAM_AVAILABLE = False
    print("[Israel Rhetoric] ⚠️ Telegram signals not available — RSS only")

RHETORIC_CACHE_KEY        = 'rhetoric:israel:latest'
RHETORIC_CACHE_KEY_LEGACY = 'israel_rhetoric_cache'
HISTORY_KEY               = 'rhetoric:israel:history'
BASELINE_KEY              = 'rhetoric_baseline:israel'
# v1.1.0 -- bump this string whenever an actor's KEYWORD NET changes enough to
# move its statement count. The stored baseline is an EWMA; after a net change
# the old average describes an actor that no longer exists, and
# _detect_silence_anomalies() would report our own edit as the actor going
# quiet. Listed actors have their averages cleared once per token.
BASELINE_RESET_TOKEN  = '2026-10-03-finaccess-split'
BASELINE_RESET_ACTORS = ['west_bank_civil']
CROSSTHEATER_KEY          = 'rhetoric:crosstheater:fingerprints'
ALERTS_CACHE_KEY          = 'rhetoric:israel:alerts_24h:v2'   # Nov 11 2026: new key -- the old cache held counts from the news-channel bug

RHETORIC_CACHE_TTL  = 6 * 3600
SCAN_INTERVAL_HOURS = 6

_rhetoric_running = False
_rhetoric_lock    = threading.Lock()


# ============================================
# ESCALATION LEVELS
# ============================================
ESCALATION_LEVELS = {
    0: {'label': 'Baseline',       'color': '#6b7280', 'description': 'No significant signals'},
    1: {'label': 'Rhetoric',       'color': '#3b82f6', 'description': 'Standard statements'},
    2: {'label': 'Warning',        'color': '#f59e0b', 'description': 'Escalatory language'},
    3: {'label': 'Directive',      'color': '#f97316', 'description': 'Threat signals, positioning'},
    4: {'label': 'Operational',    'color': '#ef4444', 'description': 'Strike posture, imminent signals'},
    5: {'label': 'Active Conflict','color': '#dc2626', 'description': 'Confirmed strikes/operations'},
}


# ============================================
# ACTORS
# ============================================
ACTORS = {
    # ── INBOUND — threats TO Israel ──
    'iran_threat': {
        'name': 'Iran (Inbound Threat)',
        'flag': '🇮🇷', 'icon': '🚀',
        'color': '#dc2626',
        'role': 'Ballistic / Nuclear Threat',
        'description': 'IRGC ballistic missiles, Operation True Promise waves, Dimona/Haifa targeting',
        'keywords': [
            'iran strikes israel', 'iran missile israel', 'iran attack israel',
            'irgc targets israel', 'operation true promise', 'wave of attacks israel',
            'iran ballistic missile', 'iran fires at israel',
            'dimona attack', 'dimona strike', 'haifa attack',
            'iran hits israel', 'iranian missile hit',
            'מתקפה איראנית', 'טיל איראני', 'צבא איראן תוקף',
            'إيران تضرب إسرائيل', 'صاروخ إيراني',
        ],
        'baseline_statements_per_week': 15,
    },
    'hezbollah_threat': {
        'name': 'Hezbollah (Northern Threat)',
        'flag': '🇱🇧', 'icon': '🔗',
        'color': '#16a34a',
        'role': 'Northern Front Inbound',
        'description': 'Hezbollah rockets, missiles, drones targeting northern Israel — daily operational claims',
        'keywords': [
            # Direct attack language
            'hezbollah fires at israel', 'hezbollah rockets israel',
            'hezbollah missiles israel', 'hezbollah targets israel',
            'hezbollah attack haifa', 'hezbollah attack north',
            'hezbollah drones israel', 'katyusha north israel',
            'hezbollah claims attack israel',
            # Al-Manar / operational claim language (v2.2)
            'rocket salvo israel', 'rocket salvo kiryat',
            'rocket salvo kfar', 'targeted gathering iof',
            'targeted iof vehicles', 'targeted israeli soldiers',
            'hezbollah fighters targeted', 'islamic resistance fighters',
            'hezbollah operation', 'hezbollah operation israel',
            'kiryat shmona', 'kfar yuval', 'metula', 'nahariya',
            'northern israel attack', 'northern command israel',
            'hezbollah daily', 'hezbollah salvo',
            'al-bayyada', 'avivim', 'beit hillel',
            # Hebrew
            'צפון ישראל ירי', 'חיזבאללה תוקף', 'קריית שמונה',
            'כפר יובל', 'סלבו רקטות', 'כפר בלום',
            # Arabic
            'حزب الله يقصف إسرائيل', 'صاروخ على إسرائيل',
            'المقاومة الإسلامية تستهدف', 'قصف شمال إسرائيل',
        ],
        'baseline_statements_per_week': 25,
    },
    'houthi_threat': {
        'name': 'Houthi (Southern Threat)',
        'flag': '🇾🇪', 'icon': '🔗',
        'color': '#f59e0b',
        'role': 'Long-Range Inbound',
        'description': 'Houthi ballistic missiles and drones targeting Israel — entered conflict in solidarity with Gaza',
        'keywords': [
            # Direct attack language
            'houthi fires at israel', 'houthi missile israel',
            'houthi drone israel', 'houthi attack israel',
            'houthi targets tel aviv', 'houthi targets eilat',
            'ansar allah missile israel', 'houthi ballistic israel',
            'houthi hypersonic israel', 'houthi cruise missile israel',
            # Conflict entry / solidarity language (v2.2)
            'houthi entered conflict', 'houthi joins war israel',
            'houthi support gaza', 'houthi in solidarity',
            'houthi operation al-aqsa', 'houthi flood',
            'ansar allah entered', 'ansar allah joins',
            'yemen enters war', 'yemen conflict israel',
            'houthi red sea israel', 'houthi bab el-mandeb israel',
            'houthi military operation israel',
            'houthi fifth military operation',
            'houthi operation number', 'houthi announces operation',
            # Hebrew
            "חות'י ישראל", "חות'ים תוקפים", 'טיל חות"י',
            # Arabic
            'الحوثيون يقصفون إسرائيل', 'أنصار الله يستهدف',
            'اليمن يدخل المعركة', 'عملية أنصار الله',
            'الحوثيون يعلنون عملية', 'دعماً لغزة',
        ],
        'baseline_statements_per_week': 12,
    },
    'hamas_gaza': {
        'name': 'Hamas / Gaza',
        'flag': '🇵🇸', 'icon': '💥',
        'color': '#7c3aed',
        'role': 'Gaza Proxy Node (Axis of Resistance)',
        'description': 'Hamas + PIJ as Iran-aligned Gaza proxy -- disarmament defiance, Board of Peace rejection, rebuild/rearm signals, ceasefire violations',
        'keywords': [
            'hamas', 'al-qassam', 'qassam brigades', 'hamas military wing',
            'hamas political bureau', 'hamas refuses to disarm', 'hamas rejects disarmament',
            'hamas disarmament', 'decommission', 'board of peace', 'mladenov',
            'hamas rearm', 'hamas tunnels', 'hamas rebuild', 'ceasefire violation gaza',
            'islamic jihad', 'palestinian islamic jihad', 'saraya al-quds', 'al-quds brigades',
            'חמאס', 'קסאם', 'עזה',
            'حماس', 'كتائب القسام', 'الجهاد الإسلامي', 'سرايا القدس',
        ],
        'baseline_statements_per_week': 10,
    },
    'west_bank_civil': {
        'name': 'West Bank',
        'flag': '🇵🇸', 'icon': '✊',
        'color': '#0ea5e9',
        'role': 'West Bank Node (Iran third-front attempt + destabilization)',
        'description': 'Dual read: Iran-activation (PIJ relocation, faction cells, IRGC smuggling via Jordan, Turkey-directed cells) AND destabilization tinder (settler violence, PA fiscal collapse) -- only activation feeds the Iran wheel',
        'keywords': [
            'islamic jihad west bank', 'pij west bank', 'jenin battalion', 'jenin brigade',
            'tulkarm brigade', 'nur shams', 'lions den', 'al-aqsa martyrs brigade',
            'iran smuggling west bank', 'weapons smuggling jordan', 'irgc west bank',
            'hamas west bank cell', 'weapons cache west bank', 'foiled attack west bank',
            'settler violence', 'settler attack', 'jewish terrorism',
            # v1.1.0 (Oct 3 2026) -- 'palestinian authority collapse',
            # 'clearance revenue' and 'palestinian banks' MOVED OUT of this
            # actor and into 'palestinian_financial_access'. Keeping them in
            # both would have counted one article as a statement for two
            # actors, inflating both baselines and corrupting _compute_delta()
            # and _detect_silence_anomalies() for both. A sensor double-
            # counting itself is worse than a sensor with a narrower net.
            # This actor's statement_count drops as a result -- see
            # BASELINE_RESET_TOKEN, which clears the stale average so the
            # silence detector does not read OUR refactor as the West Bank
            # going quiet.
            'west bank annexation', 'settler outpost', 'e1 settlement',
            'jenin raid', 'tulkarm raid', 'nablus raid', 'idf west bank',
            'הגדה המערבית', 'אלימות מתנחלים', 'גנין',
            'الضفة الغربية', 'كتيبة جنين', 'عنف المستوطنين',
        ],
        'baseline_statements_per_week': 8,
    },

    # ── v1.1.0 (Oct 3 2026) PALESTINIAN FINANCIAL ACCESS ──
    # Four separable mechanisms, one actor. The lane detail -- A/B/C/C1/D with
    # narrative, mobilization and violence-linkage sub-lanes in EN/HE/AR -- is
    # produced by _detect_financial_access_rhetoric(). This entry exists so the
    # subject participates in the standard statement_count / baseline / silence
    # machinery like every other actor, with its own net rather than borrowing
    # the West Bank's.
    #
    # NOTE on baseline_statements_per_week: _update_actor_baselines() builds
    # averages from observation and ignores this number. It is documentation of
    # what we expect, not an input. If observed counts sit far from it for a
    # month, the expectation was wrong and should be edited -- not the code.
    'palestinian_financial_access': {
        'name': 'Palestinian Financial Access',
        'flag': '🇵🇸', 'icon': '🏦',
        'color': '#14b8a6',
        'role': 'Financial access node (banking, clearance, payroll, reconstruction)',
        'description': 'Correspondent banking, clearance revenue, PA payroll (security-force pay separated) and Gaza reconstruction finance, tracked as separable mechanisms. Banking failure is plumbing; clearance withholding is a political act; they fail differently and are not collapsed.',
        'keywords': [
            'correspondent banking', 'indemnity waiver', 'bank indemnity',
            'shekel clearing', 'palestinian banks', 'palestine monetary authority',
            'clearance revenue', 'clearance funds', 'paris protocol',
            'tax revenues withheld', 'withholding revenues',
            'palestinian authority collapse', 'pa fiscal crisis',
            'pa salaries', 'palestinian authority salaries', 'salary arrears',
            'security forces salaries', 'palestinian security forces salaries',
            'gaza reconstruction', 'board of peace', 'reconstruction funding',
            'כתב שיפוי', 'כספי המסים', 'בנקים פלסטיניים', 'משכורות הרשות',
            'משכורות כוחות הביטחון', 'שיקום עזה',
            'أموال المقاصة', 'البنوك الفلسطينية', 'رواتب الموظفين',
            'رواتب الأجهزة الأمنية', 'إعمار غزة', 'مجلس السلام',
        ],
        'baseline_statements_per_week': 6,
    },
    'syria_threat': {
        'name': 'Syria (Cross-Border)',
        'flag': '🇸🇾', 'icon': '⚠️',
        'color': '#d4943f',
        'role': 'Low-Level Border Threat',
        'description': 'Syria cross-border signals — lower weight, monitoring only',
        'keywords': [
            'syria fires at israel', 'golan attack',
            'syria cross border', 'israel syria exchange',
            'anti-tank fire golan', 'explosion near golan',
        ],
        'baseline_statements_per_week': 3,
    },
    # ── OUTBOUND — Israel as actor ──
    'idf_military': {
        'name': 'IDF / Military Command',
        'flag': '🇮🇱', 'icon': '⚔️',
        'color': '#1d4ed8',
        'role': 'Strike Actor — Military',
        'description': 'IDF operational posture, mobilization, strike authorizations, target language',
        'keywords': [
            'idf strikes', 'idf operation', 'idf mobilizes',
            'idf ground operation', 'idf air strike',
            'idf targets', 'israel strikes', 'israeli airstrike',
            'idf advancing', 'idf forces enter',
            'idf reservists called', 'idf prepares',
            'israeli navy', 'israel air force',
            # Lebanon ground operation / buffer zone (v2.1)
            'idf lebanon', 'idf southern lebanon', 'idf buffer zone',
            'idf security zone lebanon', 'idf ground forces lebanon',
            'israel occupation lebanon', 'israel buffer lebanon',
            'idf litani', 'litani river idf', 'south lebanon idf',
            'israeli troops lebanon', 'idf withdrawal lebanon',
            'israel security corridor lebanon', 'idf hold lebanon',
            'idf remain lebanon', 'idf stays lebanon',
            # Named target: Naim Qassem (Hezbollah SG since Nasrallah)
            'naim qassem', 'naim kassem', 'قاسم حزب الله',
            'hezbollah secretary general target', 'qassem targeted',
            'israel targets qassem', 'idf qassem', 'qassem assassination',
            'נעים קאסם', 'חיזבאללה מנהיג',
            'צה"ל תוקף', 'צה"ל מבצע', 'כוחות צה"ל',
            'الجيش الإسرائيلي يشن', 'غارة إسرائيلية',
        ],
        'baseline_statements_per_week': 20,
    },
    'war_cabinet': {
        'name': 'War Cabinet / Netanyahu',
        'flag': '🇮🇱', 'icon': '🏛️',
        'color': '#1e40af',
        'role': 'Strike Actor — Political Authorization',
        'description': 'Netanyahu, Gallant, Katz, war cabinet decisions, strike authorizations, diplomatic cover',
        'keywords': [
            'netanyahu orders', 'netanyahu authorizes', 'war cabinet decides',
            'netanyahu warns', 'israel will strike', 'israel has right',
            'netanyahu iran', 'netanyahu hezbollah', 'war cabinet approves',
            'israel cabinet votes', 'security cabinet israel',
            # Israel Katz — Defense Minister Lebanon occupation signals (v2.1)
            'israel katz', 'katz lebanon', 'katz occupation',
            'katz security zone', 'katz buffer zone lebanon',
            'katz hezbollah', 'katz southern lebanon',
            'defense minister lebanon', 'israeli defense minister occupation',
            'israel long term lebanon', 'israel permanent presence lebanon',
            'israel control lebanon', 'israel hold territory lebanon',
            'ישראל כץ', 'כץ לבנון', 'שר הביטחון לבנון',
            'وزير الدفاع الإسرائيلي لبنان', 'كاتس لبنان',
            'כנסת מלחמה', 'נתניהו מאשר', 'קבינט הביטחון',
            'نتنياهو يأمر', 'مجلس الحرب الإسرائيلي',
        ],
        'baseline_statements_per_week': 10,
    },
    'annexation_bloc': {
        'name': 'Annexation Bloc (Smotrich/Ben Gvir/Katz)',
        'flag': '🇮🇱', 'icon': '🗺️',
        'color': '#b45309',
        'role': 'Outbound — Expansion Posture',
        'description': 'Smotrich, Ben Gvir, settler rhetoric, West Bank annexation + Lebanon occupation/buffer zone expansion language',
        'keywords': [
            'smotrich', 'ben gvir', 'annexation west bank',
            'annex west bank', 'greater israel', 'sovereignty west bank',
            'settlement expansion', 'new settlement', 'outpost legalized',
            'smotrich annexation', 'ben gvir west bank',
            'israel apply sovereignty', 'apply israeli law',
            # Lebanon territorial expansion / long-term occupation (v2.1)
            'israel occupy lebanon', 'israel annexe lebanon',
            'israel security zone lebanon permanent',
            'greater israel lebanon', 'israel expand lebanon',
            'israel settle south lebanon', 'settlers south lebanon',
            'israel keep south lebanon', 'israel sovereign lebanon',
            'lebanon buffer permanent', 'israel control south lebanon',
            'כץ ריבונות לבנון', 'סיפוח דרום לבנון',
            'ضم جنوب لبنان', 'احتلال لبنان إسرائيل',
            'סמוטריץ', 'בן גביר', 'סיפוח', 'גדה המערבית ריבונות',
            'سموتريتش', 'بن غفير', 'ضم الضفة الغربية',
        ],
        'baseline_statements_per_week': 8,
    },
    'us_coordination': {
        'name': 'US / International (Coordination)',
        'flag': '🇺🇸', 'icon': '🤝',
        'color': '#0369a1',
        'role': 'Greenlight / Brake Signal',
        'description': 'US coordination signals — authorization language = greenlight, pressure = brake',
        'keywords': [
            # Classic coordination language
            'us israel coordination', 'us greenlight israel',
            'us authorizes israel', 'us backs israel strike',
            'trump netanyahu', 'us israel iran',
            'us ceasefire pressure', 'us demands israel',
            'us veto un', 'us blocks resolution',
            # Trump direct statements (v2.2)
            'trump israel', 'trump backs israel', 'trump warns israel',
            'trump iran deal israel', 'trump hezbollah',
            'trump hamas', 'trump hostages', 'trump ceasefire',
            'trump middle east', 'trump supports israel',
            'trump threatens iran israel', 'trump greenlight',
            # CENTCOM / military coordination
            'centcom israel', 'us carrier israel',
            'us forces middle east israel', 'us military israel',
            'us destroys houthi', 'us strikes houthi',
            'us iron dome', 'us patriot israel',
            'rubio israel', 'rubio iran israel',
            'witkoff israel', 'witkoff ceasefire',
            'us special envoy israel', 'us envoy hostage',
            # International brake signals
            'un security council israel', 'un ceasefire vote',
            'france israel ceasefire', 'uk israel pressure',
            'europe israel sanctions',
            # Hebrew / Arabic
            'אמריקה ישראל', 'ארה"ב מאשרת', 'טראמפ ישראל',
            'أمريكا تضوء خضراء لإسرائيل', 'ترامب إسرائيل',
            'سنتكوم إسرائيل',
        ],
        'baseline_statements_per_week': 10,
    },
    'domestic_opposition': {
        'name': 'Domestic Opposition / Hostage Families',
        'flag': '🇮🇱', 'icon': '✊',
        'color': '#64748b',
        'role': 'Domestic Pressure Signal',
        'description': 'Israeli protests, hostage family pressure, election signals, coalition fractures',
        'keywords': [
            'israel protest', 'israelis protest', 'tel aviv protest',
            'hostage families', 'bring them home', 'hostage deal',
            'gantz threatens', 'gallant threatens', 'coalition collapse',
            'israel election', 'netanyahu resign', 'protests tel aviv',
            'הפגנות ישראל', 'משפחות החטופים', 'בחירות ישראל',
            'احتجاجات إسرائيل', 'عائلات الرهائن',
        ],
        'baseline_statements_per_week': 6,
    },
}

ACTOR_KEYWORDS = {k: v['keywords'] for k, v in ACTORS.items()}

# Actor classification
INBOUND_ACTORS  = ['iran_threat', 'hezbollah_threat', 'houthi_threat',
                   'hamas_gaza', 'west_bank_civil', 'syria_threat']
OUTBOUND_ACTORS = ['idf_military', 'war_cabinet', 'annexation_bloc',
                   'us_coordination', 'domestic_opposition']


# ============================================
# REPORTING / COORDINATION ACTOR DOWNGRADE
# ============================================
# us_coordination and domestic_opposition report ON events more than threaten
REPORTING_ACTORS = {'us_coordination', 'domestic_opposition'}

REPORTING_LANGUAGE = [
    'condemns', 'condemned', 'denounces', 'calls for ceasefire',
    'urges restraint', 'demands halt', 'protests against',
    'expressed concern', 'deeply concerned', 'calls on israel',
    'pressure on israel', 'in response to', 'following the strike',
    'מגנה', 'קורא להפסקת אש',
    'يدين', 'يطالب بوقف إطلاق النار',
]

# Coordination greenlight language (boosts outbound score, not penalized)
GREENLIGHT_LANGUAGE = [
    'us authorizes', 'us backs', 'green light', 'greenlight',
    'us coordinates with israel', 'joint operation',
    'us israel joint strike', 'us approves', 'washington backs',
    'b-2 bombers deployed', 'carrier group', 'us forces support',
    'diego garcia', 'us air force israel',
]

# Brake/pressure language (coordination signal — reduces escalation probability)
BRAKE_LANGUAGE = [
    'us demands israel halt', 'us pressure israel',
    'us ceasefire pressure', 'washington warns israel',
    'us threatens sanctions israel', 'us blocks arms',
    'us withholds weapons', 'us conditions on israel',
]


# ============================================
# OUTBOUND THREAT VECTORS
# ============================================

# Vector 4: Strike Posture (IDF mobilization, target language)
# ============================================================
# RED-LINE RESTATEMENT TRIGGERS  (v-tempo, Aug 2026)
# ============================================================
# The OBJECTING half of the emplacement-precursor pattern. Turkey's tracker
# carries the emplacing half (facility rehabilitation, delegations, capability
# naming, denial); this carries Israel's side.
#
# WHY THE SITE-SPECIFIC DISTINCTION MATTERS: Israel restates general red lines
# about Syria constantly -- that is baseline, not signal. What preceded the
# 18 Aug 2026 Abu al-Duhur strike was a red line restated about a NAMED SITE,
# plus an invoked "status quo in security matters", plus "repeatedly warned".
# General deterrent language and site-specific warning are different tempos and
# are counted separately so the baseline engine can tell them apart.
#
# mode='actor' for Israel: it is a CLAIMING actor here. It stated the red line
# publicly and confirmed the strike afterwards. Silence following a run of
# site-specific restatement is therefore itself readable -- which is exactly
# what actor mode measures and tape mode cannot.

REDLINE_RESTATEMENT_TRIGGERS = {
    'site_specific': [       # the high-value stream -- a NAMED place
        'status quo in security', 'security status quo',
        'breach the status quo', 'on the verge of breaching',
        'repeatedly warned', 'warned damascus', 'warned syria against',
        'ignored our warnings', 'ignored the warnings',
        'warned against the deployment', 'warned against allowing',
        'abu al-duhur', 'abu duhur', 'abu al duhur',
        'airbase near aleppo', 'base near aleppo',
        'קו אדום ספציפי', 'הזהרנו את דמשק',        # HE: specific red line, we warned Damascus
        'סטטוס קוו ביטחוני',                        # HE: security status quo
        'خط أحمر محدد', 'حذرنا دمشق',                # AR: specific red line, we warned Damascus
    ],
    'general': [             # baseline deterrent language -- context, not signal
        'red line', 'redline', 'will not allow', 'will not permit',
        'will not tolerate', 'israel reserves the right',
        'unacceptable to israel', 'threat to our security',
        'קו אדום', 'לא נאפשר', 'לא נסכים',          # HE: red line, will not allow, will not agree
        'خط أحمر', 'لن نسمح',                        # AR: red line, we will not allow
    ],
    'strike_claim': [        # Israel claiming an action -- the actor half
        'idf confirms strike', 'israel confirms', 'idf struck',
        'israel struck', 'idf carried out', 'we struck',
        'israel acknowledges strike', 'prime ministers office said',
        'צה"ל תקף', 'ישראל תקפה', 'צה"ל אישר',      # HE: IDF struck, Israel struck, IDF confirmed
        'الجيش الإسرائيلي قصف',                      # AR: the Israeli army bombed
    ],
    'deconfliction': [       # the de-escalation counterweight
        'deconfliction', 'deconfliction mechanism', 'mediated talks',
        'us mediated', 'talks in amman', 'amman talks',
        'de-escalation talks', 'security channel',
        'מנגנון תיאום', 'שיחות בעמאן',              # HE: coordination mechanism, talks in Amman
        'آلية التنسيق', 'محادثات عمان',              # AR: coordination mechanism, Amman talks
    ],
}


# ============================================================================
# WEST BANK ANNEXATION TEMPO  (Slice 3, Aug 2026)
# ----------------------------------------------------------------------------
# WHY A TEMPO AND NOT A DETECTOR:
#
# This tracker already has an `annexation_bloc` ACTOR that scores annexation
# RHETORIC -- who is saying it, how loudly. That is the DECLARATORY instrument
# and it works. What it cannot see is the thing Rachel described as annexation
# "one acre at a time": there is no declaration to detect, because the process
# is administrative and each step is individually deniable and individually
# minor. A tracker waiting for an announcement will wait forever.
#
# So the instrument is a RATE. Individual administrative acts are counted by
# category and measured against their own 30-day baseline via tempo_baseline
# (mode='tape' -- nobody claims these as annexation, so there is no claiming
# actor whose silence could be read).
#
# THIS IS NOT AN ORIGINAL METHODOLOGY. Peace Now and Kerem Navot's report
# "Annus Mirabilis: Actions by the Israeli Government to Annex the West Bank,
# 2023-2025" makes precisely this argument -- that the analytically correct
# unit is the consolidated set of government actions rather than isolated
# developments such as settlement construction, outpost authorization or state
# land declarations taken one at a time. We are counting what they argue
# should be counted together.
#
# DOCTRINE: this counts PUBLICLY REPORTED ADMINISTRATIVE ACTS. It does not
# assert intent. Where an analytical frame is attached to those acts, the frame
# is ATTRIBUTED to a named source with a counter-frame where one exists (see
# WEST_BANK_FRAMES). No named source, no frame -- the platform reports the
# argument, it does not join it.

WEST_BANK_ADMIN_ACTS = {
    'land_registration': [
        'land registration west bank', 'land registration area c',
        'state land declaration', 'declared state land', 'state land',
        'land registration process', 'registration of land in area c',
        'land survey area c', 'ownership registration west bank',
        'רישום קרקעות', 'הכרזה על אדמות מדינה',
        'تسجيل الأراضي', 'أراضي الدولة',
    ],
    'outpost_legalization': [
        'outpost legalization', 'legalize outposts', 'retroactive legalization',
        'farming outpost', 'herding outpost', 'outposts authorized',
        'outpost recognized', 'regularization of outposts', 'new outpost established',
        'הסדרת מאחזים', 'מאחז חקלאי', 'לגליזציה של מאחזים',
        'تقنين البؤر', 'بؤرة استيطانية',
    ],
    'governance_transfer': [
        'civil administration powers', 'transfer of powers west bank',
        'civilian authority west bank', 'ministry of justice west bank',
        'israeli law applied', 'apply israeli law to', 'statutory body west bank',
        'heritage sites authority', 'settlement administration',
        # Broadened after a functional test: 'statutory body west bank' missed
        # "statutory body over heritage sites in the West Bank" -- the words are
        # not adjacent. Scope is already enforced by WB_SCOPE upstream, so short
        # stems are safe here.
        'statutory body', 'heritage sites', 'powers transferred',
        'authority over the area', 'civilian powers',
        'העברת סמכויות', 'החלת החוק הישראלי', 'המנהל האזרחי',
        'نقل الصلاحيات', 'تطبيق القانون الإسرائيلي',
    ],
    'planning_approvals': [
        'higher planning council', 'planning committee approved',
        'settlement units advanced', 'housing units approved west bank',
        'tenders issued settlement', 'plan deposited', 'e1 settlement',
        'e-1 project', 'new settlements approved',
        'המועצה הארצית לתכנון', 'אישור יחידות דיור', 'תוכנית הופקדה',
        'مجلس التخطيط', 'وحدات استيطانية',
    ],
    'displacement': [
        'palestinian community displaced', 'community uprooted', 'communities uprooted',
        'community displaced', 'communities displaced', 'residents uprooted',
        'forced displacement west bank',
        'demolition order', 'structures demolished', 'evacuation order palestinian',
        'shepherding community expelled', 'residents fled outpost violence',
        'הריסת מבנים', 'צו הריסה', 'עקירת קהילה',
        'هدم منازل', 'تهجير قسري', 'أوامر الهدم',
    ],
    'settler_violence_impunity': [
        'settler violence', 'settler attack', 'price tag attack',
        'no indictment settler', 'case closed settler', 'settlers not charged',
        'impunity settler violence', 'settler assault palestinians',
        'אלימות מתנחלים', 'תג מחיר', 'התיק נסגר',
        'عنف المستوطنين', 'اعتداء المستوطنين',
    ],
    'sovereignty_legislation': [
        'sovereignty bill', 'apply sovereignty', 'annexation bill',
        'knesset sovereignty vote', 'sovereignty legislation west bank',
        'ריבונות ביהודה ושומרון', 'חוק הריבונות',
        'مشروع قانون السيادة', 'فرض السيادة',
    ],
}

# ── SOURCED FRAME REGISTRY ──────────────────────────────────────────────────
# A frame does NOT render without a citation attached. Each entry carries an
# attribution, a source, a date and a TIER; where the reading is contested the
# counter-frame rides along, because publishing both is better analysis than
# either alone and it keeps the platform reporting the argument rather than
# joining it.
#
# tier: documented (NGO report / legal filing / official record)
#       reported   (mainstream press)
#       contested  (disputed characterisation)
WEST_BANK_FRAMES = {
    'land_registration': {
        'claim': ('Large-scale registration of Area C land under Israeli process is '
                  'characterised as de facto annexation without formal declaration.'),
        'attribution': 'Peace Now and Yesh Din',
        'context': ('Israel\'s cabinet approved a land registration process for Area C on '
                    '15 February 2026 -- the first since 1967 -- with an initial NIS 244m '
                    'budget, transferring registration powers to the Ministry of Justice. '
                    'Peace Now assesses that roughly 58% of Area C is currently unregistered.'),
        'tier': 'documented',
        'source': 'Times of Israel / CNN, 15-16 Feb 2026; Amnesty International, 27 Feb 2026',
        'source_url': 'https://www.timesofisrael.com/cabinet-oks-new-west-bank-land-registration-process-critics-decry-de-facto-annexation/',
        'counter_frame': ('The ministers who initiated the measure describe it as enabling '
                          'orderly registration of land for development, and state land is '
                          'formally designated as managed for the benefit of all civilians.'),
    },
    'outpost_legalization': {
        'claim': ('Retroactive legalisation of farming and herding outposts converts small '
                  'settler presences into control over disproportionately large land areas.'),
        'attribution': 'Peace Now (Settlement Watch); Foundation for Middle East Peace',
        'context': ('Peace Now recorded a record 86 outposts established in 2025, primarily '
                    'herding or farming outposts. In February 2026 the Defence Minister '
                    'announced work toward retroactive legalisation of 140 farming outposts. '
                    'Haaretz reported in July 2026 that settler outposts control close to a '
                    'fifth of the West Bank.'),
        'tier': 'documented',
        'source': 'FMEP Settlement & Annexation Report, 6 Feb 2026; Haaretz, 7 Jul 2026',
        'source_url': 'https://fmep.org/resource/settlement-annexation-report-february-6-2026/',
        'counter_frame': ('Supporters characterise legalisation as regularising existing '
                          'communities and resolving planning status rather than acquiring '
                          'new territory.'),
    },
    'consolidated_policy': {
        'claim': ('Settlement construction, outpost authorisation, state land declarations '
                  'and governance transfers are assessed as a SINGLE systematic policy '
                  'advancing de facto annexation, rather than as isolated developments.'),
        'attribution': 'Peace Now and Kerem Navot, "Annus Mirabilis" (2026)',
        'context': ('The report consolidates government actions across 2023-2025 and argues '
                    'they function together as one policy; it counts 102 new settlements '
                    'established through outpost legalisation or by granting existing '
                    'neighbourhoods independent settlement status. This is also the '
                    'methodological basis for measuring TEMPO here rather than events.'),
        'tier': 'documented',
        'source': 'Peace Now / Kerem Navot, 2026',
        'source_url': 'https://peacenow.org.il/en/annus-mirabilis',
        'counter_frame': ('The Israeli government has not declared annexation of the West '
                          'Bank and characterises these as separate administrative, planning '
                          'and security decisions rather than a unified sovereignty policy.'),
    },
    'displacement': {
        'claim': ('State-backed settler violence is associated with the uprooting of '
                  'Palestinian communities, particularly herding communities in Area C.'),
        'attribution': "B'Tselem",
        'context': ("B'Tselem reported that 21 Palestinian communities were fully or "
                    'partially uprooted during 2025 as a result of state-backed settler '
                    'violence.'),
        'tier': 'documented',
        'source': "B'Tselem, cited in Amnesty International, 27 Feb 2026",
        'source_url': 'https://www.amnesty.org/en/latest/news/2026/02/israel-opt-global-impunity-fueling-israels-unlawful-annexation-measures-in-the-west-bank/',
        'counter_frame': ('Israeli authorities characterise settler violence as criminal acts '
                          'by individuals rather than state policy, and point to arrests and '
                          'prosecutions in some cases.'),
    },
}

# ============================================================================
# GAZA CONTROL RATCHET  (Slice 4, Aug 2026)
# ----------------------------------------------------------------------------
# A THIRD INSTRUMENT TYPE. Gates measure a declared/actual spread. Tempo
# measures a rate against a baseline. Neither can express what is happening in
# Gaza, because the thing to be measured is what DOES NOT HAPPEN.
#
# A ratchet only turns one way. The IDF moved control westward from the
# "Yellow Line" to the "Orange Line" and holds more than half the Strip; no
# reconstruction occurred across 2026. Every individual notch is announced as
# temporary and security-justified, and each one is individually defensible.
# What is not defensible -- and what no event counter can see -- is that the
# ratchet has never turned back.
#
# SO THE MEASUREMENT IS A CLOCK, NOT A COUNT:
#
#   days_since_reversal        how long since control moved back at all
#   reconstruction_absent_days how long since reconstruction was reported starting
#   net_notches                advances minus reversals
#   conditions_added           new preconditions attached to withdrawal over time
#
# "Reconstruction absent for 240 days" is a finding. "Reconstruction absent"
# is not. The duration IS the signal, and it is the one thing that cannot be
# justified notch by notch.
#
# WITHDRAWAL-CONDITION INVERSION: the roadmap sequenced withdrawal after
# disarmament. Each additional precondition attached to withdrawal pushes it
# further out while leaving the framework nominally intact. Conditions
# accumulating is therefore its own ratchet, running in parallel to the
# territorial one.
#
# DOCTRINE: this counts publicly reported control movements and durations. It
# does not assert intent, and no single notch is presented as annexation. The
# absence of reversal over time is the observation; what it means is the
# reader's inference. Analytical characterisations, where attached, are
# ATTRIBUTED (see GAZA_RATCHET_FRAMES).

GAZA_RATCHET_KEY = 'gaza:control_ratchet:state'

GAZA_CONTROL_MARKERS = {
    # Control EXPANDING -- the ratchet turning forward
    'advance': [
        'yellow line', 'orange line', 'expanded control', 'pushed westward',
        'idf advanced', 'seized additional', 'new positions in gaza',
        'expanded the buffer', 'widened the perimeter', 'took control of',
        'operational control of', 'holds more than half',
        'الخط الأصفر', 'الخط البرتقالي', 'توسيع السيطرة', 'تقدم الجيش',
        'הקו הצהוב', 'הקו הכתום', 'הרחבת השליטה',
    ],
    # Control CONTRACTING -- the ratchet turning back. THE THING WE WATCH FOR.
    'reversal': [
        'idf withdrew from', 'pulled back from', 'handed over control',
        'evacuated positions', 'vacated the area', 'returned control to',
        'withdrew to the yellow line', 'pulled back to', 'reduced its presence',
        'انسحبت القوات', 'تسليم السيطرة', 'إخلاء المواقع',
        'צה"ל נסוג מ', 'נסיגה לקו',
    ],
    # Reconstruction ACTUALLY happening -- resets the absence clock
    'reconstruction': [
        'reconstruction began', 'rebuilding started', 'construction under way',
        'materials entered gaza', 'rubble cleared', 'homes rebuilt',
        'cement entered', 'reconstruction convoy',
        'بدء الإعمار', 'دخول مواد البناء', 'إزالة الركام',
    ],
    # New preconditions attached to withdrawal -- the parallel ratchet
    'condition_added': [
        'additional condition', 'new precondition', 'will not withdraw until',
        'only after', 'conditioned on', 'no withdrawal before',
        'further requirement', 'israel insists', 'demands first',
        'لن ننسحب حتى', 'شرط إضافي',
        'לא ניסוג עד', 'תנאי נוסף',
    ],
}

GAZA_SCOPE = ['gaza', 'strip', 'rafah', 'khan younis', 'deir al-balah', 'gaza city',
              'غزة', 'رفح', 'خان يونس', 'עזה', 'רפיח']

GAZA_RATCHET_FRAMES = {
    'no_reversal': {
        'claim': ('Territorial control that expands and does not contract, combined with '
                  'absent reconstruction, is characterised as de facto permanent '
                  'administration rather than temporary military presence.'),
        'attribution': 'Board of Peace roadmap reporting; Foundation for Middle East Peace',
        'context': ('The 20-point plan endorsed by UNSCR 2803 (17 Nov 2025) was reported as '
                    'frozen through 2026 with Hamas armed, Israel holding more than half the '
                    'Gaza Strip, and no reconstruction. The Board of Peace stated in August '
                    '2026 that there would be no Israeli withdrawal before Hamas disarmament '
                    'is complete.'),
        'tier': 'reported',
        'source': 'Board of Peace Roadmap coverage, Jul-Aug 2026; UNSCR 2803',
        'source_url': 'https://israeled.org/roadmap-for-gaza-july-2026/',
        'counter_frame': ('Israel characterises its positions as security measures pending '
                          'Hamas disarmament, and the Board of Peace sequence itself places '
                          'withdrawal after disarmament -- so on that reading the absence of '
                          'withdrawal reflects the agreed order rather than a change of aim.'),
    },
}

POLICY_BRANCH_KEY = 'israel:policy_branch:state'


def _write_policy_branch_summary(result):
    """Compact three-theatre branch read for GPI altitude (Slice 5).

    THE FRAMING, from Rachel: safety on the northern border is a GIVEN for any
    Israeli government. How they get there -- negotiated agreement versus
    occupation and annexation -- is the branch. The same fork exists in all
    three theatres:

        Lebanon    negotiated framework   vs   permanent security presence
        Gaza       Palestinian governance vs   permanent administration
        West Bank  negotiated status      vs   incremental annexation

    NO SINGLE THEATRE'S BRANCH IS A POLICY FINDING. Three theatres leaning the
    same way in the same cycle is, and it is a finding no regional BLUF can
    reach: Lebanon is read on ME, the West Bank inside Israel, and Gaza across
    both. Only global altitude sees all three at once.

    Writes a small dict rather than the full payload -- the GPI needs the
    branch lean, not the evidence, and shipping the evidence upward would just
    duplicate it.
    """
    branches = {}

    # ── Lebanon: from the framework gate ladder (written by rhetoric_tracker) ──
    try:
        leb = _redis_get('rhetoric:lebanon:framework_gates') or {}
    except Exception:
        leb = {}
    if leb:
        adv = leb.get('state') == 'advancing'
        occ = bool(leb.get('collapse_tail_active'))
        branches['lebanon'] = {
            'lean': 'negotiated' if adv else ('occupation' if occ else 'unresolved'),
            'basis': leb.get('headline', ''),
        }

    # ── Gaza: gates + ratchet together ──
    gz_gates = result.get('gaza_framework_gates') or {}
    gz_ratchet = result.get('gaza_control_ratchet') or {}
    if gz_gates or gz_ratchet:
        adv = gz_gates.get('state') == 'advancing'
        ratcheting = gz_ratchet.get('ratchet_state') == 'ratcheting'
        reversed_ = gz_ratchet.get('ratchet_state') == 'reversed'
        if adv or reversed_:
            lean = 'palestinian_governance'
        elif ratcheting:
            lean = 'permanent_administration'
        else:
            lean = 'unresolved'
        branches['gaza'] = {
            'lean': lean,
            'basis': gz_ratchet.get('headline') or gz_gates.get('headline', ''),
        }

    # ── West Bank: administrative tempo. There is no branch_a signal here by
    # construction -- a negotiated West Bank status would be a diplomatic event,
    # not an administrative act, so silence is 'unresolved' and never 'negotiated'.
    wb = result.get('west_bank_annexation_tempo') or {}
    if wb:
        multi = len(wb.get('active_categories') or []) >= 3
        branches['west_bank'] = {
            'lean': 'incremental_annexation' if multi else 'unresolved',
            'basis': ('%d acts across %d categories'
                      % (wb.get('total_acts', 0), len(wb.get('active_categories') or []))),
        }

    HARD = {'occupation', 'permanent_administration', 'incremental_annexation'}
    SOFT = {'negotiated', 'palestinian_governance'}
    hard = sorted(k for k, v in branches.items() if v['lean'] in HARD)
    soft = sorted(k for k, v in branches.items() if v['lean'] in SOFT)

    payload = {
        'branches': branches,
        'theatres_read': sorted(branches),
        'hard_branch_theatres': hard,
        'soft_branch_theatres': soft,
        'hard_count': len(hard),
        'soft_count': len(soft),
        'updated': datetime.now(timezone.utc).isoformat(),
    }
    try:
        _redis_set(POLICY_BRANCH_KEY, payload, ttl=3 * 24 * 3600)
        print(f"[Israel Rhetoric] Policy branch: hard={hard} soft={soft}")
    except Exception as _e:
        print(f"[Israel Rhetoric] Policy branch write failed: {str(_e)[:110]}")
    return payload


def _detect_gaza_control_ratchet(articles):
    """Duration clocks over a one-way process. See the block comment above.

    State PERSISTS across scans: a ratchet is a cumulative object, and a
    per-scan reading would reset the very clocks that constitute the finding.
    """
    def _blob(a):
        return ((a.get('title') or '') + ' ' + (a.get('description') or '')).lower()

    scoped = [a for a in (articles or []) if any(k in _blob(a) for k in GAZA_SCOPE)]

    def _hits(key):
        n, ex = 0, []
        for a in scoped:
            b = _blob(a)
            m = [t for t in GAZA_CONTROL_MARKERS[key] if t.lower() in b]
            if m:
                n += 1
                ex.append((a.get('title') or '')[:110])
        return n, ex[:2]

    adv_n, adv_ex = _hits('advance')
    rev_n, rev_ex = _hits('reversal')
    rec_n, rec_ex = _hits('reconstruction')
    con_n, con_ex = _hits('condition_added')

    now = datetime.now(timezone.utc)
    prior = _redis_get(GAZA_RATCHET_KEY) or {}

    def _days_since(iso):
        if not iso:
            return None
        try:
            return (now - datetime.fromisoformat(iso)).days
        except Exception:
            return None

    state = {
        'advances': int(prior.get('advances', 0)) + (1 if adv_n else 0),
        'reversals': int(prior.get('reversals', 0)) + (1 if rev_n else 0),
        'conditions_added': int(prior.get('conditions_added', 0)) + (1 if con_n else 0),
        'last_advance': now.isoformat() if adv_n else prior.get('last_advance'),
        'last_reversal': now.isoformat() if rev_n else prior.get('last_reversal'),
        'last_reconstruction': now.isoformat() if rec_n else prior.get('last_reconstruction'),
        'clock_started': prior.get('clock_started') or now.isoformat(),
        'updated': now.isoformat(),
    }
    _redis_set(GAZA_RATCHET_KEY, state, ttl=400 * 24 * 3600)

    clock_age = _days_since(state['clock_started']) or 0
    days_since_reversal = _days_since(state['last_reversal'])
    recon_absent = _days_since(state['last_reconstruction'])
    net_notches = state['advances'] - state['reversals']

    # ABSENCE-HONEST, and this is the load-bearing caveat: on a cold start there
    # is no history, so an empty clock means WE HAVE NOT BEEN WATCHING -- not
    # that nothing happened. Reporting "0 days since reversal" on day one would
    # invert the finding completely.
    cold_start = clock_age < 14

    if cold_start:
        ratchet_state = 'accumulating'
        headline = ('Gaza control ratchet: baseline accumulating (%d/14 days observed)'
                    % clock_age)
    elif rev_n:
        ratchet_state = 'reversed'
        headline = 'Gaza control ratchet: REVERSAL reported this cycle'
    elif net_notches > 0 and (days_since_reversal is None or days_since_reversal > 60):
        ratchet_state = 'ratcheting'
        headline = ('Gaza control ratchet: %d net advance(s), no reversal observed in %s'
                    % (net_notches,
                       ('%d days' % days_since_reversal) if days_since_reversal is not None
                       else 'the observed window'))
    else:
        ratchet_state = 'static'
        headline = 'Gaza control ratchet: no net movement observed'

    note = ''
    if cold_start:
        note = ('The ratchet clocks began %d day(s) ago. An empty clock means THIS MODULE HAS '
                'NOT BEEN WATCHING LONG ENOUGH, not that no movement occurred. Durations below '
                'are floors, not measurements, and should not be read as findings yet. '
                % clock_age)
    else:
        if recon_absent is None:
            note += ('No reconstruction start has been reported in the %d days observed. '
                     'Reconstruction absence is a DURATION, and duration is the whole point: '
                     'absent-for-a-week and absent-for-eight-months are the same event count '
                     'and completely different findings. ' % clock_age)
        else:
            note += ('Reconstruction last reported starting %d day(s) ago. ' % recon_absent)

        if ratchet_state == 'ratcheting':
            note += ('Control has expanded and has not contracted. NO SINGLE NOTCH IS A STATUS '
                     'CHANGE and none is presented as one -- each is announced as temporary and '
                     'security-justified, and each is individually defensible. What an event '
                     'count cannot express, and this clock can, is that the movement has only '
                     'ever run one way. ')
        elif ratchet_state == 'reversed':
            note += ('A reversal was reported this cycle, which is the observation that would '
                     'distinguish a temporary military posture from a ratchet. It resets the '
                     'clock and is worth weighting accordingly. ')

    if state['conditions_added']:
        note += ('%d cycle(s) have added preconditions to withdrawal. Conditions accumulate as '
                 'their own ratchet running parallel to the territorial one: each addition '
                 'pushes withdrawal further out while leaving the framework nominally intact. '
                 % state['conditions_added'])

    frames = []
    if ratchet_state == 'ratcheting' and recon_absent is None:
        frames.append({'category': 'no_reversal', **GAZA_RATCHET_FRAMES['no_reversal']})

    note += ('Characterisations are attributed with counter-positions recorded. This is a '
             'CONVERGENCE indicator, NOT a probability of action.')

    return {
        'ratchet_state': ratchet_state,
        'headline': headline,
        'net_notches': net_notches,
        'advances': state['advances'],
        'reversals': state['reversals'],
        'days_since_reversal': days_since_reversal,
        'reconstruction_absent_days': (clock_age if recon_absent is None else 0),
        'reconstruction_last_seen_days': recon_absent,
        'conditions_added': state['conditions_added'],
        'clock_age_days': clock_age,
        'cold_start': cold_start,
        'this_cycle': {'advance': adv_n, 'reversal': rev_n,
                       'reconstruction': rec_n, 'condition_added': con_n},
        'examples': {'advance': adv_ex, 'reversal': rev_ex,
                     'reconstruction': rec_ex, 'condition_added': con_ex},
        'articles_in_scope': len(scoped),
        'frames': frames,
        'note': note,
    }


def _detect_west_bank_annexation_tempo(articles):
    """Administrative-act tempo. A RATE, not an event.

    Counts publicly reported administrative acts by category and emits them to
    tempo_baseline (mode='tape') so each category is measured against its own
    30-day norm. Attaches an ATTRIBUTED analytical frame with counter-frame
    where the category has one; frames never render without a citation.
    """
    def _blob(a):
        return ((a.get('title') or '') + ' ' + (a.get('description') or '')).lower()

    # Only West Bank / Area C articles count. Gaza and Lebanon carry overlapping
    # vocabulary ('demolition', 'displacement', 'sovereignty') and would inflate
    # this badly -- the mirror image of the West Bank exclusion the Lebanon
    # tracker applies in the other direction.
    WB_SCOPE = ['west bank', 'area c', 'judea and samaria', 'judea & samaria',
                'settlement', 'settler', 'outpost', 'ramallah', 'hebron', 'nablus',
                'jenin', 'bethlehem', 'jordan valley', 'e1 ', 'e-1',
                'הגדה המערבית', 'יהודה ושומרון', 'התנחלות', 'מאחז',
                'الضفة الغربية', 'مستوطنة', 'بؤرة']
    scoped = [a for a in (articles or []) if any(k in _blob(a) for k in WB_SCOPE)]
    out_of_scope = len(articles or []) - len(scoped)

    counts, examples = {}, {}
    for cat, trigs in WEST_BANK_ADMIN_ACTS.items():
        n, hits = 0, []
        for a in scoped:
            b = _blob(a)
            m = [t for t in trigs if t.lower() in b]
            if m:
                n += 1
                hits.append((a.get('title') or '')[:110])
        counts[cat] = n
        if hits:
            examples[cat] = hits[:2]

    total_acts = sum(counts.values())
    active = {k: v for k, v in counts.items() if v}

    # Emit to the tempo engine. Each category is its own stream so a spike in
    # land registration is distinguishable from a spike in settler violence --
    # they are different acts with different implications and a combined count
    # would hide which one moved.
    emitted = False
    try:
        from tempo_baseline import emit_counts
        emit_counts('west_bank',
                    streams=dict(counts),
                    corpus={'articles_seen': len(scoped),
                            'sources_alive': len({a.get('source') for a in scoped
                                                  if a.get('source')})})
        emitted = True
    except ImportError:
        pass
    except Exception as e:
        print(f'[Israel Rhetoric] West Bank tempo emit failed (non-fatal): {str(e)[:110]}')

    # Attach frames -- ONLY for categories that actually fired, and only with
    # their citation and counter-frame attached.
    frames = []
    for cat in active:
        fr = WEST_BANK_FRAMES.get(cat)
        if fr:
            frames.append({'category': cat, **fr})
    if len(active) >= 3 and 'consolidated_policy' in WEST_BANK_FRAMES:
        # The consolidated-policy frame is the one that applies when acts appear
        # across MULTIPLE categories at once -- which is precisely the condition
        # its authors argue should be read together rather than separately.
        frames.append({'category': 'consolidated_policy',
                       **WEST_BANK_FRAMES['consolidated_policy']})

    if total_acts == 0:
        note = ('No West Bank administrative acts reported in this scan window. Absence here '
                'is a reporting gap as much as a quiet period: these acts are routinely '
                'documented by monitoring organisations on longer cycles than a news scan, '
                'so a zero count is NOT evidence that nothing happened. ')
    else:
        note = ('%d administrative act(s) reported across %d categor%s this cycle (%s). '
                % (total_acts, len(active), 'y' if len(active) == 1 else 'ies',
                   ', '.join('%s: %d' % (k.replace('_', ' '), v) for k, v in sorted(active.items()))))
        note += ('These are counted as a RATE against their own baseline, not as events. '
                 'No single act here constitutes a status change, and none is presented as '
                 'one. ')
        if len(active) >= 3:
            note += ('Acts appearing across three or more categories in the same cycle is the '
                     'condition under which monitoring organisations argue they should be read '
                     'as a single policy rather than separately -- see the attributed frames. ')

    note += ('ATTRIBUTION RULE: analytical characterisations below are attributed to named '
             'organisations with counter-positions recorded where they exist. This platform '
             'reports the argument; it does not join it. This is a CONVERGENCE indicator, '
             'NOT a probability of action.')

    return {
        'total_acts': total_acts,
        'counts': counts,
        'active_categories': sorted(active),
        'examples': examples,
        'articles_in_scope': len(scoped),
        'articles_out_of_scope': out_of_scope,
        'tempo_emitted': emitted,
        'frames': frames,
        'note': note,
    }


def _detect_gaza_framework_gates(articles):
    """Gaza Board of Peace roadmap gate ladder, via the shared primitive.

    Gaza has no dedicated tracker and this corpus already carries it heavily,
    so the gate read lives with the actor whose decisions gate the sequence.

    The freeze coupling matters more here than anywhere: the Board of Peace has
    stated there is no Israeli withdrawal before Hamas disarmament is complete,
    which makes the whole downstream sequence contingent on an Israeli decision.
    If no Israeli government is positioned to take it, a stall says nothing
    about Hamas -- and reading it as Hamas intransigence would be wrong.
    """
    try:
        from framework_gates import evaluate_gates
    except ImportError:
        return {'state': 'unavailable',
                'note': 'framework_gates shared module not deployed on this backend.'}
    try:
        return evaluate_gates('gaza_bop', articles)
    except Exception as e:
        print(f'[Israel Rhetoric] Gaza gate eval failed: {str(e)[:120]}')
        return {'state': 'error', 'note': str(e)[:200]}


def _emit_tempo_counts_israel(articles):
    """Write raw daily counts + corpus health. No logic, no thresholds.
    Engine lives on this backend (ME); shared Upstash Redis is the bus."""
    try:
        from tempo_baseline import emit_counts
    except ImportError:
        return False

    def _hits(triggers):
        n = 0
        for a in (articles or []):
            blob = ((a.get('title') or '') + ' ' + (a.get('description') or '')).lower()
            if any(t.lower() in blob for t in triggers):
                n += 1
        return n

    streams = {
        'redline':       _hits(REDLINE_RESTATEMENT_TRIGGERS['site_specific']),
        'redline_general': _hits(REDLINE_RESTATEMENT_TRIGGERS['general']),
        'strike_claim':  _hits(REDLINE_RESTATEMENT_TRIGGERS['strike_claim']),
        'deconfliction': _hits(REDLINE_RESTATEMENT_TRIGGERS['deconfliction']),
    }
    # Corpus-health denominator. Without it a dead feed reads as an actor
    # going quiet and the platform hallucinates menace from its own outage.
    corpus = {
        'articles_seen': len(articles or []),
        'sources_alive': len({a.get('source') for a in (articles or []) if a.get('source')}),
    }
    try:
        emit_counts('israel', streams, corpus)
        print(f'[Israel Rhetoric] tempo emitted: {streams} corpus={corpus}')
        return True
    except Exception as e:
        print(f'[Israel Rhetoric] tempo emit failed (non-fatal): {str(e)[:120]}')
        return False


STRIKE_POSTURE_TRIGGERS = {
    5: [
        'idf ground operation launched', 'israel invades',
        'israel strikes iran', 'israeli jets over iran',
        'israel begins ground offensive', 'idf enters',
        'israel bombs natanz', 'israel targets nuclear',
        'full scale invasion', 'idf crosses border',
    ],
    4: [
        'idf prepares strike', 'israel readying attack',
        'idf mobilizes reserves', 'israel on war footing',
        'war cabinet approves strike', 'netanyahu authorizes',
        'idf aircraft deployed', 'israel imminent strike',
        'target package approved', 'idf special forces',
        'aerial refueling israel', 'f-35 long range',
    ],
    3: [
        'idf warns', 'israel will strike', 'israel has right to',
        'israel will not tolerate', 'israel reserves right',
        'idf on high alert', 'israel military buildup',
        'israel forces massing', 'strike authorization',
        'war cabinet convenes', 'security cabinet emergency',
    ],
    2: [
        'idf operation', 'israel military operation',
        'israel strikes', 'israeli airstrike',
        'idf targeted strike', 'precision strike israel',
        'israel eliminates', 'israel neutralizes',
    ],
    1: [
        'idf', 'israel military', 'israeli forces',
        'israel strikes', 'iaf', 'israeli jets',
    ],
}

# Vector 5: Annexation / Expansion Posture
ANNEXATION_TRIGGERS = {
    5: [
        'israel annexes west bank', 'formal annexation',
        'israel applies sovereignty entire', 'knesset votes annexation',
        'annex west bank officially', 'apply israeli law west bank',
    ],
    4: [
        'smotrich annexation plan', 'ben gvir calls annexation',
        'israel to apply sovereignty', 'west bank annexation vote',
        'new settlement bloc approved', 'massive settlement expansion',
        'outpost retroactively legalized mass', 'settle entire west bank',
    ],
    3: [
        'smotrich settlement', 'ben gvir outpost',
        'settlement expansion west bank', 'new outpost',
        'israel sovereignty west bank', 'greater israel rhetoric',
        'legalize outpost', 'settlement approved',
        'west bank land seizure', 'palestinians expelled',
    ],
    2: [
        'settlement west bank', 'settler activity',
        'outpost west bank', 'annexation rhetoric',
        'smotrich', 'ben gvir', 'west bank sovereignty',
    ],
    1: [
        'settlement', 'settler', 'west bank',
        'annexation', 'smotrich', 'ben gvir',
    ],
}


# ============================================
# INBOUND THREAT VECTORS
# ============================================

# Vector 1: Ballistic Threat (Iran/proxy missiles targeting Israel)
BALLISTIC_TRIGGERS = {
    5: [
        'iran fires ballistic missile at israel', 'ballistic missile hits israel',
        'iran wave of missiles israel', 'operation true promise hits',
        'dimona struck', 'haifa nuclear struck',
        'iranian missile impact israel', 'iran ballistic hits',
        'mass missile attack israel',
    ],
    4: [
        'iran fires missiles at israel', 'ballistic missile israel',
        'iran launches missiles', 'missile barrage israel',
        'hypersonic missile israel', 'iran targets israel',
        'irgc fires at israel', 'missile alert tel aviv',
        'direct hit israel', 'iran missile volley',
    ],
    3: [
        'iran threatens missile attack', 'iran warns will strike',
        'missile threat israel', 'iran preparing strike',
        'iran targets dimona', 'iran targets haifa',
        'iran threatens nuclear facility',
    ],
    2: [
        'iran missile threat', 'ballistic threat israel',
        'iran warns israel', 'missile defense israel',
        'iron dome activated',
    ],
    1: [
        'iran missile', 'ballistic missile', 'iron dome',
        'missile alert', 'tzeva adom',
    ],
}

# Vector 2: Northern Front Inbound (Hezbollah)
NORTHERN_FRONT_TRIGGERS = {
    5: [
        'hezbollah mass rocket attack', 'hezbollah missile salvo',
        'hezbollah ground infiltration', 'hezbollah overruns',
        'hezbollah launches major', 'hezbollah full offensive',
        'radwan force infiltrates', 'hezbollah invades',
    ],
    4: [
        'hezbollah fires rockets north israel', 'hezbollah strikes haifa',
        'hezbollah anti-tank fire', 'hezbollah drone hit',
        'katyusha barrage north', 'hezbollah precision missile',
        'hezbollah targets idf base', 'northern israel under fire',
        'hezbollah claims kills idf',
    ],
    3: [
        'hezbollah fires at', 'rockets north israel',
        'hezbollah threatens north', 'idf northern command alert',
        'northern israel evacuation', 'hezbollah warns',
        'idf north exchange',
    ],
    2: [
        'hezbollah rocket', 'north israel tension',
        'hezbollah fires', 'northern border incident',
    ],
    1: [
        'hezbollah', 'northern front', 'north israel',
        'galilee', 'kiryat shmona',
    ],
}

# Vector 3: Asymmetric Inbound (Hamas, Houthi, West Bank)
ASYMMETRIC_TRIGGERS = {
    5: [
        'hamas mass attack israel', 'hamas invasion israel',
        'houthi hits tel aviv', 'houthi ballistic lands israel',
        'west bank uprising', 'intifada declared', 'third intifada',
        'mass rocket fire gaza', 'gaza war resumes', 'idf reinvades gaza',
    ],
    4: [
        'rockets from gaza israel', 'hamas fires rockets',
        'houthi missile intercepted israel', 'houthi drone israel',
        'west bank shooting rampage', 'terror attack tel aviv',
        'major attack jerusalem', 'stabbing wave',
        'hamas refuses disarmament', 'ied attack jenin', 'bus bombing plot',
        'rocket found west bank', 'soldier killed west bank',
    ],
    3: [
        'hamas threatens attack', 'hamas warns israel',
        'rockets gaza', 'houthi targets israel',
        'west bank shooting', 'terror attack israel',
        'jenin attack', 'nablus attack',
        'hamas rejects board of peace', 'islamic jihad operation',
        'jenin battalion', 'tulkarm brigade', 'foiled attack west bank',
        'weapons cache west bank', 'settler rampage',
    ],
    2: [
        'hamas rocket', 'gaza rocket', 'west bank attack',
        'terror attack', 'houthi threatens israel',
        'hamas disarmament', 'iran smuggling west bank', 'settler violence',
        'palestinian authority collapse', 'lions den',
    ],
    1: [
        'hamas', 'gaza', 'houthi israel', 'west bank',
        'terror', 'rocket fire', 'board of peace', 'islamic jihad',
    ],
}


# ============================================
# COORDINATION SIGNAL PATTERNS
# ============================================
US_GREENLIGHT_PATTERNS = [
    'us coordinates with israel on iran',
    'us israel joint strike iran', 'b-2 bombers',
    'diego garcia strike', 'carrier deployed',
    'us backs israel military action',
    'us green light', 'washington authorizes',
    'joint us israel operation',
]

US_BRAKE_PATTERNS = [
    'us tells israel not to', 'us warns israel against',
    'us withhold weapons israel', 'us arms embargo israel',
    'washington ceasefire demand israel',
    'us pressure on israel to halt',
    'us conditions military aid israel',
    # ── v1.1: Expanded brake signals (Apr 2026) ──
    # Trump-era de-escalation patterns + third-party mediation
    'trump extends ceasefire', 'trump 90-day waiver',
    'trump israel restraint', 'trump tells israel',
    'trump halts israel', 'trump hostage deal pressure',
    'jones act waiver', 'jones act extension',
    'us extends ceasefire iran', 'us iran ceasefire extended',
    'pakistan mediates', 'pakistan brokers', 'pakistan diplomacy iran',
    'oman mediates iran', 'oman brokers',
    'qatar mediates israel', 'qatar brokers ceasefire',
    'egypt mediates ceasefire', 'egypt brokers gaza',
    'israel halts strikes pending talks', 'israel pauses operations',
    'witkoff ceasefire push', 'envoy presses israel',
    'rubio israel pressure', 'state dept israel restraint',
]

EU_SANCTION_PATTERNS = [
    'eu sanctions israel', 'europe sanctions settlers',
    'icc arrest warrant netanyahu', 'icj ruling israel',
    'arms embargo israel europe', 'eu suspends israel',
]


# ============================================
# SPECIFICITY SCORER
# ============================================
SPECIFIC_TARGETS_INBOUND = [
    # Israeli cities/sites targeted by adversaries
    'dimona', 'haifa', 'tel aviv', 'jerusalem',
    'eilat', 'beersheba', 'ashkelon', 'ashdod',
    'netanya', 'ramat david airbase', 'nevatim airbase',
    'hatzerim airbase', 'kirya', 'tel nof',
    # Named weapons
    'fattah-1', 'fattah-2', 'kheibar shekan',
    'emad', 'ghadr', 'shahab', 'hypersonic',
]

SPECIFIC_TARGETS_OUTBOUND = [
    # Targets Israel may strike
    'natanz', 'fordow', 'isfahan', 'bushehr',
    'parchin', 'arak', 'kharg island',
    'dahieh', 'beirut', 'southern lebanon',
    'rafah', 'khan younis', 'jabalia',
    'jenin', 'nablus', 'ramallah',
]

TIME_BOUNDED = [
    'within 24 hours', 'within 48 hours', 'imminent',
    'tonight', 'by tomorrow', 'this week',
    'in the coming hours', 'deadline',
    'ultimatum expires', 'hours away',
    'בשעות הקרובות', 'מיידי',
    'خلال ساعات', 'وشيك',
]

OPERATIONAL_FRAMING = [
    'strike package', 'target package approved',
    'forces in position', 'aircraft airborne',
    'special forces deployed', 'readiness level',
    'authorization received', 'go order',
    'zero hour', 'h-hour', 'd-day',
    'operational readiness', 'strike authorized',
]


def _score_specificity(text):
    score = 0
    for t in SPECIFIC_TARGETS_INBOUND:
        if t in text: score += 1
    for t in SPECIFIC_TARGETS_OUTBOUND:
        if t in text: score += 1
    for tb in TIME_BOUNDED:
        if tb in text: score += 2
    for op in OPERATIONAL_FRAMING:
        if op in text: score += 2
    return min(score, 10)


# ============================================
# THREE-LAYER PIKUD HAOREF ALERT SYSTEM
# ============================================

def _fetch_oref_via_relay():
    """Layer 2: GCP me-west1 relay (Israeli IP). Returns alert data or None."""
    if not OREF_RELAY_URL:
        return None
    try:
        resp = requests.get(
            f"{OREF_RELAY_URL}/api/alerts/history",
            timeout=8
        )
        if resp.status_code == 200:
            data = resp.json()
            print(f"[Israel Rhetoric] ✅ Layer 2 (GCP relay): {len(data.get('history', []))} alerts")
            return data
    except Exception as e:
        print(f"[Israel Rhetoric] Layer 2 relay error: {str(e)[:80]}")
    return None


def _fetch_oref_direct():
    """Layer 3: Direct oref.org.il (works from Israeli IP or VPN only)."""
    try:
        resp = requests.get(OREF_HISTORY_URL, headers=OREF_HEADERS, timeout=8)
        if resp.status_code == 200:
            data = resp.json()
            print(f"[Israel Rhetoric] ✅ Layer 3 (direct oref): {len(data)} alert entries")
            return {'history': data, 'source': 'direct'}
    except Exception as e:
        print(f"[Israel Rhetoric] Layer 3 direct error: {str(e)[:80]}")
    return None


def _fetch_oref_current_direct():
    """Layer 3: Current active alert from oref.org.il."""
    try:
        resp = requests.get(OREF_CURRENT_URL, headers=OREF_HEADERS, timeout=5)
        if resp.status_code == 200:
            raw = resp.text.strip()
            if raw and raw != '':
                data = resp.json()
                if data.get('data'):
                    return data
    except Exception as e:
        print(f"[Israel Rhetoric] Layer 3 current alert error: {str(e)[:60]}")
    return None


def _parse_alert_counts_from_oref(data, hours_back=24):
    """
    Parse Pikud HaOref history data into alert counts by type.
    Returns: {total, rockets, drones, ballistic, by_city, recent_hours}
    """
    counts = {
        'total': 0, 'rockets': 0, 'drones': 0,
        'ballistic': 0, 'other': 0,
        'by_city': {}, 'recent_1h': 0, 'recent_6h': 0,
        'source': data.get('source', 'unknown'),
    }
    history = data.get('history', data if isinstance(data, list) else [])
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=hours_back)

    for alert in history:
        # Parse date
        alert_dt = None
        for date_field in ['alertDate', 'datetime', 'date']:
            val = alert.get(date_field, '')
            if val:
                try:
                    alert_dt = datetime.fromisoformat(str(val).replace(' ', 'T'))
                    if alert_dt.tzinfo is None:
                        # v1.4.0: Oref writes Israel LOCAL time (was read as UTC,
                        # which made every alert look 2-3 hours fresher)
                        alert_dt = alert_dt.replace(tzinfo=_IL_TZ).astimezone(timezone.utc)
                    break
                except Exception:
                    pass

        if not alert_dt or alert_dt < cutoff:
            continue

        counts['total'] += 1
        if not counts.get('newest_at') or alert_dt.isoformat() > counts['newest_at']:
            counts['newest_at'] = alert_dt.isoformat()
        age_hours = (now - alert_dt).total_seconds() / 3600
        if age_hours <= 1:  counts['recent_1h'] += 1
        if age_hours <= 6:  counts['recent_6h'] += 1

        # Categorize by type
        cat = alert.get('category', alert.get('cat', 1))
        title = str(alert.get('title', '')).lower()
        if cat == 1 or 'rocket' in title or 'ירי' in title:
            counts['rockets'] += 1
        elif cat == 2 or 'uav' in title or 'drone' in title or 'כלי טיס' in title:
            counts['drones'] += 1
        elif 'ballistic' in title or 'טיל בליסטי' in title:
            counts['ballistic'] += 1
        else:
            counts['other'] += 1

        # City tracking
        city = alert.get('data', alert.get('city', ''))
        if city:
            city_str = str(city)
            counts['by_city'][city_str] = counts['by_city'].get(city_str, 0) + 1

    return counts


def _parse_alert_counts_from_telegram(telegram_messages, hours_back=24):
    """
    Layer 1: Parse Tzeva Adom alerts from Telegram messages.
    Counts alert-type messages within the time window.
    """
    counts = {
        'total': 0, 'rockets': 0, 'drones': 0,
        'ballistic': 0, 'other': 0,
        'by_city': {}, 'recent_1h': 0, 'recent_6h': 0,
        'source': 'telegram',
        'source_label': 'Tzeva Adom alert channels on Telegram (unofficial mirror of Pikud HaOref)',
    }

    alert_keywords = [
        'rocket alert', 'missile alert', 'tzeva adom', 'red alert',
        'צבע אדום', 'התרעה', 'ירי טילים', 'ירי רקטות',
        'ballistic missile', 'uav alert', 'drone alert',
        'shelter', 'immediate shelter', 'secure space',
    ]

    drone_keywords = ['uav', 'drone', 'כלי טיס עוין', 'חפ"ז', 'drone alert']
    ballistic_keywords = ['ballistic', 'טיל בליסטי', 'ballistic missile']

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=hours_back)

    # City extraction patterns — common Israeli cities
    known_cities = [
        'tel aviv', 'haifa', 'jerusalem', 'eilat', 'ashdod', 'ashkelon',
        'beersheba', 'netanya', 'rishon', 'petah tikva', 'nazareth',
        'tiberias', 'safed', 'kiryat shmona', 'nahariya', 'acre',
        'dimona', 'arad', 'sderot', 'kibbutz', 'moshav',
        # Hebrew common
        'תל אביב', 'חיפה', 'ירושלים', 'אשדוד', 'אשקלון',
        'באר שבע', 'נתניה', 'קריית שמונה', 'נהריה',
    ]

    # v1.4.0: ONLY the alert channels. News channels (Kan, Channel 14, OSINT
    # groups) talk ABOUT missiles all day; a story on Iran's ballistic
    # programme is not an incoming missile.
    alert_channels = {c.lower() for c in TZEVA_ADOM_CHANNELS} | {'pikudhaoref', 'tzevaadom_en'}
    not_live = ['drill', 'test alert', 'תרגיל', 'yesterday', 'recap', 'summary of', 'anniversary',
                'last year', 'a year ago', 'בשנה שעברה', 'סיכום',
                # Jan 1 2027: "Incident Ended" carries the channel's name, "Red Alert", so it counted as an alert.
                'incident ended', 'incident has ended', 'event has ended', 'האירוע הסתיים']
    # Jan 1 2027: a red alert does not name the weapon, so no alert was ever counted as ballistic, on a night of
    # Iranian ballistic missiles. The early warning ("due to the detection of missile launches") comes minutes before
    # the sirens, and the Home Front Command sends it for launches from far away. One warning counts as one ballistic alert.
    early_warning = ['detection of missile launches', 'בעקבות זיהוי שיגורים', 'זיהוי שיגורים לעבר']
    counts['ignored_non_alert_channels'] = 0

    for msg in telegram_messages:
        chan = str(msg.get('channel') or msg.get('source') or '').replace('Telegram @', '').strip().lower()
        if chan not in alert_channels:
            counts['ignored_non_alert_channels'] += 1
            continue
        pub = msg.get('published', '')
        try:
            pub_dt = datetime.fromisoformat(pub)
            if pub_dt.tzinfo is None:
                pub_dt = pub_dt.replace(tzinfo=timezone.utc)
            if pub_dt < cutoff:
                continue
        except Exception:
            continue

        text = f"{msg.get('title', '')} {msg.get('body', '')}".lower()
        if not any(kw in text for kw in alert_keywords):
            continue
        if any(kw in text for kw in not_live):
            continue
        if text.lstrip().startswith('•'):      # the second part of one long alert
            continue

        counts['total'] += 1
        if not counts.get('newest_at') or pub_dt.isoformat() > counts['newest_at']:
            counts['newest_at'] = pub_dt.isoformat()
        age_hours = (now - pub_dt).total_seconds() / 3600
        if age_hours <= 1: counts['recent_1h'] += 1
        if age_hours <= 6: counts['recent_6h'] += 1

        if any(kw in text for kw in ballistic_keywords) or any(kw in text for kw in early_warning):
            counts['ballistic'] += 1
        elif any(kw in text for kw in drone_keywords):
            counts['drones'] += 1
        else:
            counts['rockets'] += 1

        for city in known_cities:
            if city in text:
                counts['by_city'][city] = counts['by_city'].get(city, 0) + 1

    return counts


def fetch_pikud_haoref_alerts(telegram_messages=None, hours_back=24):
    """
    Three-layer Pikud HaOref alert fetch.
    Returns normalized alert counts dict.
    """
    # Check cache first
    cached = _redis_get(ALERTS_CACHE_KEY)
    if cached:
        cache_age = (datetime.now(timezone.utc) -
                     datetime.fromisoformat(cached.get('cached_at', '2000-01-01'))).total_seconds()
        if cache_age < 1800:  # 30-minute cache on alerts
            print(f"[Israel Rhetoric] Using cached alert counts (age: {int(cache_age/60)}m)")
            return cached

    alert_data = None
    alert_counts = None

    # Layer 2: GCP relay (Israeli IP)
    if not alert_data:
        alert_data = _fetch_oref_via_relay()
        if alert_data:
            alert_counts = _parse_alert_counts_from_oref(alert_data, hours_back)

    # Layer 3: Direct (Israeli IP / VPN)
    if not alert_data:
        alert_data = _fetch_oref_direct()
        if alert_data:
            alert_counts = _parse_alert_counts_from_oref(alert_data, hours_back)

    # Layer 1: Telegram fallback (always available, no geo-block)
    if not alert_counts and telegram_messages:
        print(f"[Israel Rhetoric] Using Layer 1 (Telegram) for alert counts")
        alert_counts = _parse_alert_counts_from_telegram(telegram_messages, hours_back)

    if not alert_counts:
        alert_counts = {
            'total': 0, 'rockets': 0, 'drones': 0, 'ballistic': 0,
            'other': 0, 'by_city': {}, 'recent_1h': 0, 'recent_6h': 0,
            'source': 'unavailable',
        }

    alert_counts['cached_at'] = datetime.now(timezone.utc).isoformat()
    alert_counts['hours_back'] = hours_back
    # v1.4.0: say where the numbers came from, and how fresh the newest one is
    alert_counts.setdefault('source_label', {
        'gcp_relay': 'Pikud HaOref (official, via relay)', 'relay': 'Pikud HaOref (official, via relay)',
        'direct': 'Pikud HaOref (official)', 'unavailable': 'no alert source reachable this cycle -- unread, not calm',
    }.get(alert_counts.get('source'), 'Pikud HaOref (official)'))
    if alert_counts.get('newest_at'):
        try:
            alert_counts['newest_age_hours'] = round(
                (datetime.now(timezone.utc) - datetime.fromisoformat(alert_counts['newest_at'])).total_seconds() / 3600, 1)
        except Exception:
            pass

    # Cache alert counts
    _redis_set(ALERTS_CACHE_KEY, alert_counts, ttl=1800)

    total = alert_counts['total']
    print(f"[Israel Rhetoric] 🚨 Pikud HaOref: {total} alerts in {hours_back}h "
          f"(rockets={alert_counts['rockets']}, drones={alert_counts['drones']}, "
          f"ballistic={alert_counts['ballistic']}, source={alert_counts['source']})")

    return alert_counts


def _score_inbound_from_alerts(alert_counts):
    """
    Convert alert counts to escalation level for inbound dashboard.
    Ballistic > drone > rocket in severity weighting.
    """
    if not alert_counts:
        return 0

    total = alert_counts.get('total', 0)
    ballistic = alert_counts.get('ballistic', 0)
    drones = alert_counts.get('drones', 0)
    recent_1h = alert_counts.get('recent_1h', 0)

    # v1.4.0 Israel ladder (Rachel, Nov 11 2026). Incoming fire of any kind is
    # L4 -- a Houthi missile at Eilat is real, not rhetoric. L5 is reserved for
    # the scale only Iran (or an all-out northern war) produces.
    rockets = alert_counts.get('rockets', 0)
    if ballistic >= 10 or total >= 150:
        return 5
    if ballistic >= 1 or rockets >= 1 or drones >= 1:
        return 4
    if total >= 1:                      # other alert types (infiltration, hazmat)
        return 3
    return 0


# ============================================
# CROSS-THEATER INBOUND THREAT AGGREGATION
# ============================================
def _compute_inbound_threat_from_fingerprints():
    """
    Reads cross-theater fingerprints to build the inbound threat picture.
    Returns per-actor inbound levels + threat convergence index.
    """
    result = {
        'iran_level': 0,
        'lebanon_level': 0,
        'yemen_level': 0,
        'syria_level': 0,
        'iraq_level': 0,
        'iran_is_command_node': False,
        'threat_convergence_index': 0,
        'convergence_signal': '',
        'fingerprints_age': {},
        # ── v1.1: Cross-theater diplomatic tracks ──
        'theaters_in_diplomacy': [],   # list of dicts: {theater, ceasefire_level, modifier, label}
        'inbound_diplomatic_modifier': 0,  # aggregate downward pressure on inbound score
        # -- Turkey lane (Jun 11 2026): swing-state friction read. Turkey is
        # NOT an Iran-axis theater and never feeds the convergence index.
        'turkey_israel_friction': 'normal',   # normal/simmering/elevated/high
        'turkey_lebanon_vector':  'dormant',  # dormant/rhetoric/soft_power/economic/security/kinetic_risk
        'turkey_nato_divergence': 'anchored',
        # ── Lebanon supply exposure (Oct 4 2026) ──
        # Read, never scored. Lebanon emits a corridor reading into its own
        # cross-theater entry (corridor state x dependence share, computed by
        # corridor_dependence on the ME backend). Israel surfaces it because a
        # Lebanese wheat-supply shock is context for Lebanese instability --
        # but it is NOT an inbound THREAT, so it stays out of
        # threat_convergence_index entirely. Default None, not 0: an unread
        # corridor is missing data, and 0 would read as "routes open".
        'lebanon_supply_exposure': None,
    }
    try:
        fingerprints = _redis_get(CROSSTHEATER_KEY) or {}
        if not fingerprints:
            return result

        now = datetime.now(timezone.utc)
        theater_map = {
            'iran':    'iran_level',
            'lebanon': 'lebanon_level',
            'yemen':   'yemen_level',
            'syria':   'syria_level',
            'iraq':    'iraq_level',
        }

        for theater, key in theater_map.items():
            fp = fingerprints.get(theater, {})
            if not fp:
                continue
            try:
                age_h = (now - datetime.fromisoformat(fp['ts'])).total_seconds() / 3600
                if age_h <= 24:
                    result[key] = fp.get('level', 0)
                    # Dec 27 2026: Iraq's own crisis (militias against Baghdad, a strike in
                    # the south, an attack on Kuwait) is not a threat to Israel. Above L2 it
                    # counts here only when an attack from Iraq was aimed at Israel.
                    if theater == 'iraq' and fp.get('aimed_at_israel') is False:
                        result[key] = min(result[key] or 0, 2)
                    result['fingerprints_age'][theater] = round(age_h, 1)
                    if theater == 'iran' and fp.get('is_command_node'):
                        result['iran_is_command_node'] = True
                    # ── Lebanon supply exposure (Oct 4 2026) ──
                    # Pass through verbatim, including its own `sensed` flag.
                    # Israel must not re-derive or default it: the whole point
                    # of the flag is that the consumer can tell an open route
                    # from an unread one.
                    if theater == 'lebanon':
                        result['lebanon_supply_exposure'] = fp.get('supply_exposure')
                    # ── v1.1: Capture diplomatic track from this theater ──
                    if fp.get('diplomatic_active'):
                        result['theaters_in_diplomacy'].append({
                            'theater':         theater,
                            'theater_display': theater.capitalize(),
                            'ceasefire_level': fp.get('ceasefire_level', 0),
                            'modifier':        fp.get('diplomatic_modifier', 0),
                            'label':           fp.get('diplomatic_label', 'Quiet'),
                        })
            except Exception:
                pass

        # -- Turkey lane: read the swing-state entry in its OWN lane --
        turkey_fp = fingerprints.get('turkey', {})
        if turkey_fp:
            try:
                age_h = (now - datetime.fromisoformat(turkey_fp['ts'])).total_seconds() / 3600
                if age_h <= 24:
                    result['turkey_israel_friction'] = turkey_fp.get('israel_friction', 'normal')
                    result['turkey_lebanon_vector']  = turkey_fp.get('lebanon_vector', 'dormant')
                    result['turkey_nato_divergence'] = turkey_fp.get('nato_divergence', 'anchored')
                    result['fingerprints_age']['turkey'] = round(age_h, 1)
            except Exception:
                pass

        # Aggregate inbound diplomatic modifier — capped so we never zero out inbound
        # even when every Iran-axis theater is in talks. Real threats can still be present.
        total_modifier = sum(
            t['modifier'] for t in result['theaters_in_diplomacy']
        )
        # Cap at -25 (max realistic dampening on a 0-100 inbound score)
        result['inbound_diplomatic_modifier'] = max(-25, total_modifier)

        # Threat convergence index — how many Iran-controlled theaters
        # are simultaneously elevated against Israel
        iran_lv    = result['iran_level']
        lebanon_lv = result['lebanon_level']
        yemen_lv   = result['yemen_level']
        syria_lv   = result['syria_level']
        iraq_lv    = result['iraq_level']

        # Primary threats: Iran + Lebanon (active war) + Yemen (ballistic)
        primary_elevated = sum(1 for lv in [iran_lv, lebanon_lv, yemen_lv] if lv >= 3)
        # Secondary: Syria, Iraq (lower weight)
        secondary_elevated = sum(1 for lv in [syria_lv, iraq_lv] if lv >= 2)

        if primary_elevated >= 3:
            tci = 5
            result['convergence_signal'] = 'Full axis activation — Iran + Lebanon + Yemen all elevated against Israel'
        elif primary_elevated == 2 and secondary_elevated >= 1:
            tci = 4
            result['convergence_signal'] = 'Multi-front convergence — primary + secondary theaters active'
        elif primary_elevated == 2:
            tci = 3
            result['convergence_signal'] = 'Dual primary threat — two major Iran-axis theaters elevated'
        elif primary_elevated == 1 and secondary_elevated >= 1:
            tci = 2
            result['convergence_signal'] = 'Elevated primary + secondary threat signals'
        elif primary_elevated == 1 or secondary_elevated >= 1:
            tci = 1
            result['convergence_signal'] = 'Single theater elevated'
        else:
            tci = 0

        result['threat_convergence_index'] = tci
        print(f"[Israel Rhetoric] 🎯 Threat Convergence Index: {tci} "
              f"(Iran L{iran_lv}, Lebanon L{lebanon_lv}, Yemen L{yemen_lv})")

    except Exception as e:
        print(f"[Israel Rhetoric] Fingerprint read error: {e}")

    return result


# ============================================
# DELTA
# ============================================
def _compute_delta():
    try:
        if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
            return None
        resp = requests.get(
            f"{UPSTASH_REDIS_URL}/lrange/{HISTORY_KEY}/0/13",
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
        prior_avg = round(sum(e.get('score', 0) for e in prior) / len(prior), 1)
        sc = round(current.get('score', 0) - prior_avg, 1)
        return {
            'direction': 'rising' if sc > 10 else 'falling' if sc < -10 else 'stable',
            'score_change': sc,
            'current_score': current.get('score', 0),
            'prior_avg_score': prior_avg,
            'vs_period': f'{len(prior)}-scan average',
        }
    except Exception as e:
        print(f"[Israel Rhetoric] Delta error: {e}")
        return None


# ============================================
# ACTOR BASELINES
# ============================================
def _update_actor_baselines(actor_results):
    try:
        existing = _redis_get(BASELINE_KEY) or {}
        # v1.1.0 -- one-time baseline clear after a keyword-net change.
        if existing and existing.get('_reset_token') != BASELINE_RESET_TOKEN:
            for _a in BASELINE_RESET_ACTORS:
                if existing.pop(_a, None) is not None:
                    print(f"[Israel Rhetoric] Baseline reset for '{_a}' "
                          f"(token {BASELINE_RESET_TOKEN}) -- its keyword net "
                          f"changed, so the stored average described a "
                          f"different actor.")
        updated = {}
        alpha = 0.2
        for actor_id, ar in actor_results.items():
            prev = existing.get(actor_id, {})
            cs = ar.get('statement_count', 0)
            cl = ar.get('max_level', 0)
            if not prev:
                updated[actor_id] = {'avg_statements': cs, 'avg_level': cl, 'scans': 1}
            else:
                updated[actor_id] = {
                    'avg_statements': round(alpha * cs + (1-alpha) * prev.get('avg_statements', cs), 2),
                    'avg_level': round(alpha * cl + (1-alpha) * prev.get('avg_level', cl), 3),
                    'scans': min(prev.get('scans', 1) + 1, 999),
                }
        updated['_reset_token'] = BASELINE_RESET_TOKEN
        _redis_set(BASELINE_KEY, updated, ttl=30*24*3600)
        return updated
    except Exception as e:
        print(f"[Israel Rhetoric] Baseline error: {e}")
        return {}


def _detect_silence_anomalies(actor_results, baselines):
    anomalies = []
    for actor_id, ar in actor_results.items():
        baseline = baselines.get(actor_id, {})
        avg = baseline.get('avg_statements', 0)
        scans = baseline.get('scans', 0)
        if scans < 5 or avg < 3:
            continue
        actual = ar.get('statement_count', 0)
        if actual < avg * 0.30:
            pct = round((1 - actual / avg) * 100)
            actor_info = ACTORS.get(actor_id, {})
            anomalies.append({
                'actor_id': actor_id,
                'actor_name': actor_info.get('name', actor_id),
                'actor_flag': actor_info.get('flag', ''),
                'deviation': f'{pct}% below baseline',
                'signal': 'Unusual quiet — possible operational security',
            })
    return anomalies


# ============================================
# CROSS-THEATER — Israel writes as strike actor
# ============================================
# ============================================
# WEST BANK proxy-activation + Turkey cross-over scorers
# West Bank is a DUAL-WHEEL node: an Iran proxy slice (rhetoric:crosstheater:
# fingerprints['west_bank']) AND a Turkey projection footprint (turkey:
# theater_footprints['west_bank'], Turkey-directed Hamas-abroad cells).
# DISCIPLINE: the wheel level reads ONLY Iran-activation (smuggling, PIJ,
# faction cells, camp IEDs). Settler violence + PA fiscal collapse are
# destabilization TINDER -- they stay on the card / Israel inbound score and
# are deliberately kept OUT of the proxy level (same error class as Syria).
# ============================================
TURKEY_FOOTPRINTS_KEY = 'turkey:theater_footprints'

WB_GEO = ('west bank', 'judea', 'samaria', 'jenin', 'tulkarm', 'tulkarem', 'nablus',
          'hebron', 'ramallah', 'nur shams', 'qalqilya', 'jericho')

# Iran-activation ladder (NOT settler/PA tinder). Highest matched band wins.
WB_IRAN_ACTIVATION_LADDER = {
    5: ['west bank uprising', 'third intifada', 'mass casualty attack'],
    4: ['ied attack', 'roadside bomb', 'shooting attack', 'bus bombing', 'rocket fired',
        'rocket found', 'soldier killed', 'killed in attack'],
    3: ['weapons cache', 'weapons smuggling', 'arms smuggling', 'foiled attack', 'foiled plot',
        'cell dismantled', 'jenin battalion', 'tulkarm brigade', 'islamic jihad operation',
        'command center', 'explosives'],
    2: ['islamic jihad', 'lions den', 'iran smuggling', 'irgc', 'militant cell', 'armed group',
        'al-aqsa martyrs', 'former prisoners'],
    1: ['militant', 'gunmen', 'resistance'],
}

# Turkey-directed-cells ladder (Hamas-abroad command hosted in Turkey).
WB_TURKEY_LADDER = {
    4: ['directed from turkey', 'command center in turkey', 'turkey-based command'],
    3: ['hamas operatives in turkey', 'directed by hamas abroad', 'turkey directs',
        'operatives in turkey'],
    2: ['hamas turkey', 'turkey hamas office', 'ankara hamas', 'hamas command abroad'],
}


def _score_wb_iran_activation(articles):
    """Iran-activation level for the West Bank proxy slice. Requires a West-Bank
    geo token AND an activation signal -- pure settler-violence/PA articles
    (tinder) match nothing here and contribute 0, by design."""
    level = 0
    phrases = []
    targets = []
    for art in (articles or []):
        text = ((art.get('title') or '') + ' ' + (art.get('description') or '')).lower()
        if not any(g in text for g in WB_GEO):
            continue
        matched = 0
        for lvl in (5, 4, 3, 2, 1):
            if any(p in text for p in WB_IRAN_ACTIVATION_LADDER[lvl]):
                matched = lvl
                break
        if matched == 0:
            continue
        if matched > level:
            level = matched
        ttl = (art.get('title') or '')[:60]
        if ttl and len(phrases) < 5:
            phrases.append(ttl)
        for tgt in SPECIFIC_TARGETS_INBOUND:
            if tgt in text and tgt not in targets:
                targets.append(tgt)
    return level, phrases, targets


def _write_wb_turkey_footprint(articles):
    """Cross-over wheel: Turkey-directed Hamas cells in the West Bank ->
    turkey:theater_footprints['west_bank']. Read by the GPI Turkey-convergence
    detector alongside Libya/Syria/Iraq. Absence-honest (level 0 -> dormant)."""
    try:
        level = 0
        phrases = []
        for art in (articles or []):
            text = ((art.get('title') or '') + ' ' + (art.get('description') or '')).lower()
            if ('turk' not in text and 'ankara' not in text):
                continue
            if not any(g in text for g in WB_GEO) and 'hamas' not in text:
                continue
            for lvl in (4, 3, 2):
                if any(p in text for p in WB_TURKEY_LADDER[lvl]):
                    if lvl > level:
                        level = lvl
                    ttl = (art.get('title') or '')[:80]
                    if ttl and len(phrases) < 3:
                        phrases.append(ttl)
                    break
        existing = _redis_get(TURKEY_FOOTPRINTS_KEY) or {}
        existing['west_bank'] = {
            'ts': datetime.now(timezone.utc).isoformat(),
            'theater': 'west_bank',
            'level': level,
            'top_phrases': phrases,
            'objective_tags': (['hamas_abroad', 'cell_direction'] if level >= 2 else []),
            'mode': ('proxy_direction' if level >= 2 else 'dormant'),
        }
        _redis_set(TURKEY_FOOTPRINTS_KEY, existing, ttl=24 * 3600)
        print("[Israel Rhetoric] Turkey-WB footprint written (level %d)" % level)
    except Exception as e:
        print("[Israel Rhetoric] Turkey-WB footprint error: %s" % e)


def _write_crosstheater_signal(result, articles=None):
    """Israel writes is_strike_actor: True to shared fingerprint."""
    try:
        existing = _redis_get(CROSSTHEATER_KEY) or {}

        actors = result.get('actors', {})
        top_phrases = []
        for actor_id in ['idf_military', 'war_cabinet', 'annexation_bloc']:
            for art in actors.get(actor_id, {}).get('top_articles', [])[:2]:
                t = art.get('title', '')[:60]
                if t: top_phrases.append(t)

        named_targets = []
        for art in actors.get('idf_military', {}).get('top_articles', [])[:3]:
            text = art.get('title', '').lower()
            for tgt in SPECIFIC_TARGETS_OUTBOUND:
                if tgt in text and tgt not in named_targets:
                    named_targets.append(tgt)

        existing['israel'] = {
            'ts': datetime.now(timezone.utc).isoformat(),
            'theatre': 'Israel',
            'is_strike_actor': True,
            'level': result.get('theatre_escalation_level', 0),
            'score': result.get('theatre_score', 0),
            'theatre_score': result.get('theatre_score', 0),
            'inbound_level': result.get('inbound_max_level', 0),
            'outbound_level': result.get('outbound_max_level', 0),
            'threat_convergence_index': result.get('threat_convergence_index', 0),
            'strike_posture_level': result.get('strike_posture_level', 0),
            'annexation_level': result.get('annexation_level', 0),
            'alerts_24h': result.get('alerts_24h', {}).get('total', 0),
            'top_phrases': top_phrases[:5],
            'named_targets': named_targets[:6],
            'specificity_score': result.get('specificity_score', 0),
        }

        # -- Gaza proxy slice (Hamas + PIJ as Iran-aligned Gaza proxy) --
        gz = actors.get('hamas_gaza', {})
        gz_level = gz.get('max_level', 0)
        gz_phrases = [(_a.get('title') or '')[:60] for _a in gz.get('top_articles', [])[:5] if _a.get('title')]
        gz_targets = []
        for _a in gz.get('top_articles', [])[:5]:
            _tl = (_a.get('title') or '').lower()
            for _tgt in SPECIFIC_TARGETS_INBOUND:
                if _tgt in _tl and _tgt not in gz_targets:
                    gz_targets.append(_tgt)
        existing['gaza'] = {
            'ts': datetime.now(timezone.utc).isoformat(),
            'theatre': 'Gaza',
            'level': gz_level,
            'top_phrases': gz_phrases[:5],
            'named_targets': gz_targets[:6],
            'actor_levels': {'hamas_gaza': gz_level},
            'relationship': 'iran_proxy', 'node_class': 'proxy',
        }

        # -- West Bank proxy slice: Iran-activation ONLY (settler/PA tinder excluded) --
        _wb_level, _wb_phrases, _wb_targets = _score_wb_iran_activation(articles or [])
        existing['west_bank'] = {
            'ts': datetime.now(timezone.utc).isoformat(),
            'theatre': 'West Bank',
            'level': _wb_level,
            'top_phrases': _wb_phrases[:5],
            'named_targets': _wb_targets[:6],
            'actor_levels': {'iran_activation': _wb_level},
            'relationship': 'iran_proxy', 'node_class': 'proxy',
        }

        _redis_set(CROSSTHEATER_KEY, existing, ttl=8*3600)

        # -- West Bank Turkey footprint (cross-over wheel: Turkey-directed cells) --
        _write_wb_turkey_footprint(articles or [])
        print(f"[Israel Rhetoric] ✅ Strike actor fingerprint written (is_strike_actor: True)")
    except Exception as e:
        print(f"[Israel Rhetoric] Cross-theater write error: {e}")


# ============================================
# REDIS HELPERS
# ============================================
def _redis_get(key):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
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
        print(f"[Israel Rhetoric Redis] GET error: {e}")
    return None


def _redis_set(key, value, ttl=RHETORIC_CACHE_TTL):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return False
    try:
        payload = json.dumps(value, default=str)
        resp = requests.post(
            f"{UPSTASH_REDIS_URL}/set/{key}",
            headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}",
                     "Content-Type": "application/json"},
            data=payload,
            params={"EX": ttl},
            timeout=5
        )
        return resp.json().get('result') == 'OK'
    except Exception as e:
        print(f"[Israel Rhetoric Redis] SET error: {e}")
    return False


# ============================================
# RSS FEEDS
# ============================================
RHETORIC_RSS_FEEDS = [
    # IDF / Israeli official
    ("https://www.idf.il/en/rss/", 1.0),
    # Israeli news — outbound posture
    ("https://news.google.com/rss/search?q=IDF+strikes+operation+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Israel+Iran+strike+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Netanyahu+war+cabinet+2026&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=Smotrich+annexation+West+Bank+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Ben+Gvir+settlement+West+Bank&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=IDF+ground+operation+Lebanon+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Israel+Gaza+operation+2026&hl=en&gl=US&ceid=US:en", 0.9),
    # Inbound threat — adversary rhetoric
    ("https://news.google.com/rss/search?q=Hezbollah+fires+Israel+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Iran+missile+Israel+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Houthi+missile+Israel+2026&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=Hamas+rockets+Israel+2026&hl=en&gl=US&ceid=US:en", 0.9),
    ("https://news.google.com/rss/search?q=West+Bank+settler+violence+2026&hl=en&gl=US&ceid=US:en", 0.9),
    # US coordination
    ("https://news.google.com/rss/search?q=US+Israel+Iran+coordination+2026&hl=en&gl=US&ceid=US:en", 0.95),
    # Hebrew
    ("https://news.google.com/rss/search?q=צה\"ל+מבצע+2026&hl=iw&gl=IL&ceid=IL:iw", 1.0),
    ("https://news.google.com/rss/search?q=סמוטריץ+סיפוח+גדה&hl=iw&gl=IL&ceid=IL:iw", 1.0),
    ("https://news.google.com/rss/search?q=ישראל+איראן+תקיפה+2026&hl=iw&gl=IL&ceid=IL:iw", 1.0),
    # Arabic
    ("https://news.google.com/rss/search?q=إسرائيل+عملية+2026&hl=ar&gl=SA&ceid=SA:ar", 0.95),
    ("https://news.google.com/rss/search?q=الضفة+الغربية+ضم+مستوطنات&hl=ar&gl=SA&ceid=SA:ar", 0.95),
]

# Additional RSS feeds (v2.2)
RHETORIC_RSS_FEEDS += [
    # Hezbollah daily operational claims
    ("https://news.google.com/rss/search?q=Hezbollah+rocket+salvo+Israel+2026&hl=en&gl=US&ceid=US:en", 1.1),
    ("https://news.google.com/rss/search?q=Hezbollah+targets+northern+Israel+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Kiryat+Shmona+rocket+Hezbollah&hl=en&gl=US&ceid=US:en", 1.0),
    # Houthi conflict entry / solidarity signals
    ("https://news.google.com/rss/search?q=Houthi+operation+Israel+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Ansar+Allah+missile+Israel+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Yemen+enters+war+Israel+Gaza&hl=en&gl=US&ceid=US:en", 0.95),
    # Israel Katz / Lebanon occupation
    ("https://news.google.com/rss/search?q=Israel+Katz+Lebanon+occupation+2026&hl=en&gl=US&ceid=US:en", 1.1),
    ("https://news.google.com/rss/search?q=Israel+south+Lebanon+buffer+zone+2026&hl=en&gl=US&ceid=US:en", 1.0),
    # Trump / US coordination
    ("https://news.google.com/rss/search?q=Trump+Israel+Iran+2026&hl=en&gl=US&ceid=US:en", 1.1),
    ("https://news.google.com/rss/search?q=Trump+Israel+ceasefire+hostages+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=CENTCOM+Israel+Middle+East+2026&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=Rubio+Israel+Iran+2026&hl=en&gl=US&ceid=US:en", 0.95),
    # Truth Social / Trump direct
    ("https://truthsocial.com/@realDonaldTrump.rss", 1.2),
]

# Barak Ravid — first-mover OSINT journalist on Israel / Iran (v2.3)
# Google News RSS queries targeting his bylines + Hebrew translations.
# Weight 1.2 matches Trump Truth Social tier (high-priority signal source).
RHETORIC_RSS_FEEDS += [
    ('https://news.google.com/rss/search?q=%22Barak+Ravid%22+Axios&hl=en&gl=US&ceid=US:en', 1.2),
    ('https://news.google.com/rss/search?q=%22Barak+Ravid%22+Israel+Iran&hl=en&gl=US&ceid=US:en', 1.2),
    ('https://news.google.com/rss/search?q=%22Barak+Ravid%22+Netanyahu&hl=en&gl=US&ceid=US:en', 1.2),
    ('https://news.google.com/rss/search?q=%22Barak+Ravid%22+hostage&hl=en&gl=US&ceid=US:en', 1.2),
    ('https://news.google.com/rss/search?q=%22%D7%91%D7%A8%D7%A7+%D7%A8%D7%91%D7%99%D7%93%22&hl=iw&gl=IL&ceid=IL:iw', 1.2),
]

# Government formation (v1.2.0, Oct 28 2026). The feeds above are war-shaped;
# coalition talks run in the political press, Hebrew first. Without these the
# formation detector would have keywords and no articles -- which reads as
# 'quiet' forever. Yair Altman and the other Telegram channels ride in via
# telegram_signals as before.
RHETORIC_RSS_FEEDS += [
    ('https://news.google.com/rss/search?q=Israel+coalition+talks+Eisenkot+Netanyahu&hl=en&gl=US&ceid=US:en', 1.1),
    # v1.5.0 (Dec 23 2026) -- the formation-only feeds (Herzog mandate, Hebrew
    # 'forming the government' and 'coalition negotiations') were swapped for
    # coalition-durability feeds once the Eisenkot government was sworn in, so
    # the scan makes the same number of requests. The Hebrew durability feeds
    # sit in the _gn() block below.
    ('https://news.google.com/rss/search?q=Israel+government+formation+Arab+parties+Raam+Joint+List&hl=en&gl=US&ceid=US:en', 1.1),
    ('https://news.google.com/rss/search?q=%D8%AA%D8%B4%D9%83%D9%8A%D9%84+%D8%A7%D9%84%D8%AD%D9%83%D9%88%D9%85%D8%A9+%D8%A7%D9%84%D8%A5%D8%B3%D8%B1%D8%A7%D8%A6%D9%8A%D9%84%D9%8A%D8%A9&hl=ar&gl=SA&ceid=SA:ar', 1.0),
]

# v1.2.4 -- ARAB-PARTY COVERAGE, Hebrew and Arabic. The Saudi-edition Arabic
# feed above reads Gulf framing of the Israeli election; Ra'am and Joint List
# positions surface first in the Arab-Israeli press (Arab48, Panet) and in
# Hebrew political reporting. Built with urlencode, not hand-escaped, so the
# Hebrew/Arabic queries cannot be mis-typed.
def _gn(q, hl, gl, ceid):
    return ('https://news.google.com/rss/search?' +
            urllib.parse.urlencode({'q': q, 'hl': hl, 'gl': gl, 'ceid': ceid}, safe=':'))

RHETORIC_RSS_FEEDS += [
    (_gn('רע"ם עבאס קואליציה', 'iw', 'IL', 'IL:iw'), 1.2),
    (_gn('הרשימה המשותפת קואליציה', 'iw', 'IL', 'IL:iw'), 1.2),
    (_gn('המפלגות הערביות ממשלה איזנקוט', 'iw', 'IL', 'IL:iw'), 1.1),
    (_gn('منصور عباس الائتلاف', 'ar', 'EG', 'EG:ar'), 1.2),
    (_gn('القائمة المشتركة الحكومة الكنيست', 'ar', 'EG', 'EG:ar'), 1.2),
    (_gn('site:arab48.com الكنيست الحكومة', 'ar', 'EG', 'EG:ar'), 1.2),
    (_gn('site:panet.co.il الائتلاف الحكومة', 'ar', 'EG', 'EG:ar'), 1.1),
    # v1.5.0 (Dec 23 2026) -- coalition durability (replacing three formation feeds).
    (_gn('Eisenkot coalition no-confidence budget', 'en', 'US', 'US:en'), 1.1),
    (_gn('קואליציה איזנקוט אי אמון תקציב', 'iw', 'IL', 'IL:iw'), 1.2),
    (_gn('הפגנה נתניהו קפלן איילון', 'iw', 'IL', 'IL:iw'), 1.1),
    # Dec 28 2026 -- Calcalist, Israel's Hebrew financial daily: the budget, the coalition
    # deals and the cost of the war. The same search as israel_stability.CALCALIST_SEARCH.
    (_gn('site:calcalist.co.il ממשלה OR קואליציה OR תקציב OR ביטחון OR איזנקוט OR "בנק ישראל" OR נגיד '
         'OR איראן OR לבנון OR עזה OR חרדים', 'iw', 'IL', 'IL:iw'), 1.0),
]

# NITTER -- RETIRED 18 Oct 2026. Every public mirror (poast.org, privacydev.net,
# woodland.cafe) has been dead since X closed guest access; each scan spent
# accounts x 3 mirrors x 8s timeouts for zero posts. Removed, not disabled --
# Telegram and BlueSky carry the primary-source social layer.


REDDIT_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
ISRAEL_SUBREDDITS = ['IsraelPalestine', 'geopolitics', 'CredibleDefense',
                     'worldnews', 'Israel', 'Palestine']
ISRAEL_REDDIT_KEYWORDS = [
    'idf strike', 'israel iran', 'annexation west bank', 'smotrich',
    'hezbollah israel', 'hamas attack', 'west bank settler',
    'netanyahu war', 'israel operation',
]


def fetch_reddit_israel(days=3):
    # v-Dec19-2026: Reddit closed its public feeds (see reddit_status.py).
    from reddit_status import reddit_off
    if reddit_off('Israel Rhetoric'):
        return []
    time_filter = 'day' if days <= 1 else 'week' if days <= 7 else 'month'
    query = ' OR '.join(ISRAEL_REDDIT_KEYWORDS[:4])
    posts = []
    for subreddit in ISRAEL_SUBREDDITS:
        try:
            time.sleep(2)
            resp = requests.get(
                f'https://www.reddit.com/r/{subreddit}/search.json',
                params={'q': query, 'restrict_sr': 'true', 'sort': 'new',
                        't': time_filter, 'limit': 25},
                headers={'User-Agent': REDDIT_USER_AGENT}, timeout=10
            )
            if resp.status_code != 200:
                continue
            for post in resp.json().get('data', {}).get('children', []):
                pd = post.get('data', {})
                title = pd.get('title', '')
                if not any(kw in f"{title} {pd.get('selftext','')}".lower()
                           for kw in ISRAEL_REDDIT_KEYWORDS):
                    continue
                posts.append({
                    'title': title[:200],
                    'url': f"https://www.reddit.com{pd.get('permalink','')}",
                    'published': datetime.fromtimestamp(
                        pd.get('created_utc', 0), tz=timezone.utc).isoformat(),
                    'description': pd.get('selftext', '')[:300],
                    'source': f'r/{subreddit}', 'weight': 0.9,
                })
            print(f"[Israel Rhetoric/Reddit] r/{subreddit}: {len(posts)} posts")
        except Exception as e:
            print(f"[Israel Rhetoric/Reddit] r/{subreddit} error: {e}")
    return posts


# ============================================
# ARTICLE FETCHING
# ============================================
def fetch_rhetoric_articles(days=3):
    articles = []
    since = datetime.now(timezone.utc) - timedelta(days=days)

    for feed_url, weight in RHETORIC_RSS_FEEDS:
        try:
            resp = requests.get(_ER.fresh_url(feed_url), timeout=12, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                continue
            root = ET.fromstring(resp.content)
            for item in root.findall('.//item'):
                title = _english_outlet(item.findtext('title', ''))
                url   = item.findtext('link', '')
                pub   = item.findtext('pubDate', '')
                desc  = item.findtext('description', '')
                try:
                    pub_dt = parsedate_to_datetime(pub)
                    if pub_dt.tzinfo is None:
                        pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                    if pub_dt < since:
                        continue
                    pub_str = pub_dt.isoformat()
                except Exception:
                    pub_str = pub
                articles.append({
                    'title': title, 'url': url,
                    'published': pub_str if isinstance(pub_str, str) else '',
                    'description': desc[:300],
                    'source': feed_url.split('q=')[1].split('&')[0] if 'q=' in feed_url else 'RSS',
                    'weight': weight,
                })
        except Exception as e:
            print(f"[Israel Rhetoric RSS] Error: {str(e)[:80]}")

    print(f"[Israel Rhetoric] RSS: {len(articles)} articles")

    tg_messages = []
    if TELEGRAM_AVAILABLE:
        try:
            tg_messages = fetch_telegram_signals_israel(hours_back=days * 24)
            tg_count = 0
            for msg in tg_messages:
                pub = msg.get('published', '')
                try:
                    pub_dt = datetime.fromisoformat(pub)
                    if pub_dt.tzinfo is None:
                        pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                    if pub_dt < since:
                        continue
                    pub_str = pub_dt.isoformat()
                except Exception:
                    pub_str = pub
                articles.append({
                    'title': msg.get('title', '')[:300],
                    'url': msg.get('url', ''),
                    'published': pub_str if isinstance(pub_str, str) else '',
                    'description': msg.get('body', msg.get('title', ''))[:500],
                    'source': msg.get('source', 'Telegram'),
                    'weight': 1.2,
                    'views': msg.get('views', 0),
                })
                tg_count += 1
            print(f"[Israel Rhetoric] Telegram: {tg_count} messages")
        except Exception as e:
            print(f"[Israel Rhetoric] Telegram error: {e}")

    try:
        articles.extend(fetch_reddit_israel(days=days))
    except Exception as e:
        print(f"[Israel Rhetoric] Reddit error: {e}")

    if direct_feeds:
        articles += direct_feeds.fill('israel', articles, days)
    seen = set()
    unique = []
    for a in articles:
        u = a.get('url', '')
        if u and u not in seen:
            seen.add(u)
            unique.append(a)

    # Dec 24 2026: old stories never set a level (recency_gate.py, shared with Africa and Asia).
    unique, _recency = _ER.fresh(unique, 'Israel Rhetoric')

    tg_c  = sum(1 for a in unique if 'Telegram' in str(a.get('source', '')))
    red_c = sum(1 for a in unique if str(a.get('source', '')).startswith('r/'))
    rss_c = len(unique) - tg_c - red_c
    print(f"[Israel Rhetoric] Total unique: {len(unique)} ({rss_c} RSS + {tg_c} TG + {red_c} Reddit)")
    return unique, tg_messages


# ============================================
# CLASSIFY ARTICLES
# ============================================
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


# ============================================================================
# PALESTINIAN FINANCIAL ACCESS — RHETORIC LANES  (v1.1.0, Oct 3 2026)
# ----------------------------------------------------------------------------
# The STATE of Palestinian financial access lives in israel_stability.py and is
# deliberately unscored. THIS is the other half: how the mechanisms are being
# TALKED ABOUT, and whether the talk is turning operational.
#
# Same lane vocabulary as the stability block on purpose. One lane taxonomy
# across both layers means a reader can line them up; two vocabularies for one
# subject is how a platform ends up arguing with itself.
#
# WHAT IS SCORED HERE, AND WHAT IS NOT.
#   Scored:     which sub-lane the language has reached, per lane.
#   NOT scored: any 0-100 index, any rollup across lanes, any probability.
# The sub-lanes are ORDERED but they are a description of where language has
# got to, not a forecast of where it goes next:
#
#   quiet -> narrative_only -> mobilization_language -> violence_linked
#
# Reaching 'violence_linked' means economic grievance is being publicly tied to
# resistance or violence IN THE REPORTING. It does not mean violence follows.
# It means a pattern is present that has historically preceded mobilization,
# and naming patterns is the job. Predicting outcomes is not.
#
# ── THE COMMENTARY TRAP ──
# 'Economic intifada', 'PA collapse' and 'fiscal strangulation' appear
# constantly in think-tank and op-ed writing that is ABOUT the risk rather than
# evidence of it. Without a guard the mobilization lane reads analysis as
# mobilization, and the sensor ends up measuring the commentariat.
#
# The guard does NOT discard commentary. Discarding it would hide corpus
# composition and quietly shrink the denominator. Instead every hit is filed as
# FIRSTHAND or COMMENTARY, both counts are published, and only firsthand moves
# the lane state. The reader can see the split and judge it.
#
# (The scoping note said to clone military_tracker's roundup_guard. That file
# is ~500KB and every read of it truncates on me, so rather than claim to have
# cloned something I could not actually see, this guard is written fresh and
# documented here. If the military_tracker original turns out to be better,
# this should be replaced by it rather than both drifting.)
# ============================================================================

FIN_RHETORIC_LANES = {
    'A_correspondent_banking': {
        'label': 'Correspondent banking',
        'kw': [
            'correspondent banking', 'indemnity waiver', 'bank indemnity',
            'shekel clearing', 'clearing services', 'palestinian banks',
            'palestine monetary authority', 'de-risking',
            'כתב שיפוי', 'שירותי סליקה', 'בנקים פלסטיניים', 'סליקת שקלים',
            'المراسلة المصرفية', 'البنوك الفلسطينية', 'سلطة النقد الفلسطينية',
            'المقاصة المصرفية',
        ],
    },
    'B_clearance_revenue': {
        'label': 'Clearance revenue',
        'kw': [
            'clearance revenue', 'clearance funds', 'tax revenues withheld',
            'withholding revenues', 'customs revenue', 'paris protocol',
            'palestinian authority revenue', 'revenue transfer',
            'כספי המסים', 'כספי הסליקה', 'הקפאת כספי המסים', 'קיזוז כספי',
            'أموال المقاصة', 'عائدات الضرائب', 'حجز أموال المقاصة',
            'اقتطاع أموال المقاصة', 'بروتوكول باريس',
        ],
    },
    'C_pa_payroll': {
        'label': 'PA payroll & services',
        'kw': [
            'pa salaries', 'palestinian authority salaries', 'partial salaries',
            'civil servants salaries', 'public sector salaries', 'salary arrears',
            'unpaid salaries', 'palestinian authority collapse', 'pa fiscal crisis',
            'משכורות הרשות', 'שכר עובדי הרשות', 'תשלום משכורות חלקי',
            'رواتب الموظفين', 'رواتب السلطة', 'أزمة الرواتب', 'صرف الرواتب',
        ],
    },
    'C1_security_force_payroll': {
        'label': 'Security-force payroll',
        'kw': [
            'security forces salaries', 'security forces pay',
            'palestinian security forces salaries', 'police salaries',
            'security services payroll', 'security coordination',
            'משכורות כוחות הביטחון', 'שכר כוחות הביטחון הפלסטיניים',
            'رواتب الأجهزة الأمنية', 'رواتب الأمن الفلسطيني', 'رواتب الشرطة',
        ],
    },
    'D_reconstruction_finance': {
        'label': 'Gaza reconstruction finance',
        'kw': [
            'gaza reconstruction', 'board of peace', 'reconstruction funding',
            'reconstruction disbursement', 'donor conference gaza',
            'reconstruction conditionality',
            'שיקום עזה', 'מועצת השלום', 'מימון שיקום',
            'إعمار غزة', 'إعادة الإعمار', 'مجلس السلام', 'تمويل الإعمار',
            'مؤتمر المانحين',
        ],
    },
}

# Sub-lane 1 — NARRATIVE. How the mechanism is being characterised. Three
# competing frames; which one dominates is itself the signal.
FIN_NARRATIVE_FRAMES = {
    'strangulation': [
        'strangulation', 'collective punishment', 'economic warfare', 'siege',
        'starve the authority', 'financial siege', 'choking',
        'חנק כלכלי', 'ענישה קולקטיבית',
        'الخنق الاقتصادي', 'العقاب الجماعي', 'الحصار المالي', 'التجويع',
    ],
    'counterterrorism': [
        'terror financing', 'terrorist financing', 'pay-for-slay',
        'martyr payments', 'prisoner payments', 'money laundering risk',
        'sanctions compliance', 'illicit finance',
        'מימון טרור', 'תשלומים למחבלים',
        'تمويل الإرهاب', 'غسل الأموال',
    ],
    'financial_stability': [
        'financial stability', 'banking stability', 'systemic risk',
        'liquidity', 'orderly transfer', 'technical arrangement',
        'correspondent relationship risk',
        'יציבות פיננסית', 'יציבות בנקאית',
        'الاستقرار المالي', 'السيولة',
    ],
}

# Sub-lane 2 — MOBILIZATION. Is the talk turning operational? These are
# ACTIONS being announced, called for, or reported -- not adjectives.
FIN_MOBILIZATION_KW = [
    'general strike', 'economic intifada', 'mass protest', 'demonstrations',
    'sit-in', 'refuse to cooperate', 'halt security coordination',
    'suspend security coordination', 'civil servants strike',
    'teachers strike', 'municipal shutdown', 'resignation of the government',
    'storm the', 'march on', 'union announced',
    'שביתה כללית', 'הפסקת התיאום הביטחוני', 'הפגנות המוניות',
    'إضراب عام', 'انتفاضة اقتصادية', 'وقف التنسيق الأمني',
    'مظاهرات حاشدة', 'اعتصام', 'إضراب الموظفين',
]

# Sub-lane 3 — VIOLENCE LINKAGE. Economic grievance publicly tied to armed
# action. The highest-consequence read, and the easiest to get wrong, so the
# phrases are deliberately narrow: they must link the two, not merely mention
# both.
FIN_VIOLENCE_LINK_KW = [
    'recruitment driven by', 'joined the gunmen', 'unpaid officers joined',
    'economic desperation fuels', 'poverty fuels recruitment',
    'salaries or the gun', 'fighters recruited from unpaid',
    'armed groups recruiting', 'policing vacuum', 'security vacuum',
    'ואקום ביטחוני', 'גיוס על רקע כלכלי',
    'الفراغ الأمني', 'التجنيد بدافع الفقر', 'البطالة تدفع للانضمام',
]

# Cross-lane — the actors who DECIDE. Their posture usually moves first.
FIN_STAKEHOLDER_KW = [
    'us treasury', 'treasury department', 'ofac', 'imf', 'article iv',
    'world bank', 'ahlc', 'ad hoc liaison committee',
    'האוצר האמריקאי', 'קרן המטבע הבינלאומית', 'הבנק העולמי',
    'وزارة الخزانة الأمريكية', 'صندوق النقد الدولي', 'البنك الدولي',
]

# The guard. Markers that an item is ABOUT the risk rather than reporting it.
FIN_COMMENTARY_MARKERS = [
    'op-ed', 'opinion |', '| opinion', 'commentary', 'analysis:', 'explainer',
    'what to know', 'what you need to know', 'weekly roundup', 'roundup:',
    'digest:', 'podcast', 'book review', 'long read', 'essay',
    'think tank', 'policy brief', 'working paper', 'issue brief',
    'argues that', 'writes that', 'the case for', 'the case against',
    'why israel', 'why the pa', 'how the pa', 'what happens if',
    'דעה', 'פרשנות', 'מאמר דעה', 'ניתוח',
    'مقال رأي', 'تحليل', 'وجهة نظر', 'قراءة في',
]


def _fin_is_commentary(text, source=''):
    """True when the item reads as writing ABOUT the risk, not reporting of it.

    Never used to DISCARD anything -- only to file it in a separate bucket, so
    corpus composition stays visible and the denominator stays honest.
    """
    blob = (text or '') + ' ' + (source or '')
    low = blob.lower()
    return any(m in low for m in FIN_COMMENTARY_MARKERS)


def _fin_hits(text, kws):
    return [k for k in kws if k in text or k in text.lower()]


def _detect_financial_access_rhetoric(articles):
    """Lane-separated rhetoric read on Palestinian financial access.

    Per lane: which narrative frames are present, whether language has turned
    operational, and whether economic grievance is being linked to violence --
    with firsthand and commentary counted separately throughout.

    ORDERED STATES, NOT A FORECAST:
        quiet -> narrative_only -> mobilization_language -> violence_linked
    A lane at 'violence_linked' is a lane where a pattern that has historically
    preceded mobilization is present in the reporting. Nothing here asserts
    what happens next.
    """
    arts = articles or []
    lanes = {}
    corpus_firsthand = 0
    corpus_commentary = 0

    for key, lane in FIN_RHETORIC_LANES.items():
        matched_fh, matched_cm = [], []
        frames = {f: 0 for f in FIN_NARRATIVE_FRAMES}
        mob_fh = mob_cm = 0
        vio_fh = vio_cm = 0
        examples = []

        for a in arts:
            raw = (a.get('title') or '') + ' ' + (a.get('description') or '')
            low = raw.lower()
            if not _fin_hits(raw, lane['kw']) and not any(k in low for k in lane['kw']):
                continue
            commentary = _fin_is_commentary(raw, a.get('source', ''))
            (matched_cm if commentary else matched_fh).append(a)

            for fname, fkw in FIN_NARRATIVE_FRAMES.items():
                if any(k in low or k in raw for k in fkw):
                    frames[fname] += 1

            is_mob = any(k in low or k in raw for k in FIN_MOBILIZATION_KW)
            is_vio = any(k in low or k in raw for k in FIN_VIOLENCE_LINK_KW)
            if is_mob:
                if commentary:
                    mob_cm += 1
                else:
                    mob_fh += 1
            if is_vio:
                if commentary:
                    vio_cm += 1
                else:
                    vio_fh += 1

            if (is_mob or is_vio) and not commentary and len(examples) < 4:
                examples.append({
                    'title': (a.get('title') or '')[:120],
                    'url': a.get('url', ''),
                    'source': a.get('source', ''),
                    'sub_lane': 'violence_linkage' if is_vio else 'mobilization',
                })

        corpus_firsthand += len(matched_fh)
        corpus_commentary += len(matched_cm)

        # STATE. Only firsthand moves it. Commentary is reported, never promoted.
        if vio_fh:
            state = 'violence_linked'
        elif mob_fh:
            state = 'mobilization_language'
        elif matched_fh or any(frames.values()):
            state = 'narrative_only'
        else:
            state = 'quiet'

        dominant = None
        if any(frames.values()):
            dominant = max(frames.items(), key=lambda kv: kv[1])[0]

        if state == 'quiet':
            reading = ('No firsthand reporting on this mechanism in the window'
                       + (' (%d commentary item(s) seen and held separately)'
                          % len(matched_cm) if matched_cm else '')
                       + '. Absence of observation, not observation of absence.')
        elif state == 'narrative_only':
            reading = ('Discussed but not operational: %d firsthand item(s), '
                       'dominant frame %s. Consistent with the mechanism being '
                       'contested in public argument.'
                       % (len(matched_fh), dominant or 'none'))
        elif state == 'mobilization_language':
            reading = ('Language has turned operational: %d firsthand item(s) '
                       'reference strikes, withdrawals, demonstrations or '
                       'refusal to cooperate. This is co-occurring with the '
                       'financial mechanism, and has historically preceded '
                       'broader mobilization. It is not a forecast that '
                       'mobilization follows.' % mob_fh)
        else:
            reading = ('Economic grievance is being publicly linked to armed '
                       'action or a policing vacuum in %d firsthand item(s). '
                       'This is the pattern this lane exists to name. It '
                       'describes the reporting, not an outcome.' % vio_fh)

        lanes[key] = {
            'label': lane['label'],
            'state': state,
            'firsthand_count': len(matched_fh),
            'commentary_count': len(matched_cm),
            'narrative_frames': frames,
            'dominant_frame': dominant,
            'mobilization': {'firsthand': mob_fh, 'commentary': mob_cm},
            'violence_linkage': {'firsthand': vio_fh, 'commentary': vio_cm},
            'examples': examples,
            'reading': reading,
        }

    sh_fh = sh_cm = 0
    sh_examples = []
    for a in arts:
        raw = (a.get('title') or '') + ' ' + (a.get('description') or '')
        low = raw.lower()
        if not any(k in low or k in raw for k in FIN_STAKEHOLDER_KW):
            continue
        if not any(any(k in low or k in raw for k in L['kw'])
                   for L in FIN_RHETORIC_LANES.values()):
            continue   # stakeholder named, but not about financial access
        if _fin_is_commentary(raw, a.get('source', '')):
            sh_cm += 1
        else:
            sh_fh += 1
            if len(sh_examples) < 3:
                sh_examples.append({'title': (a.get('title') or '')[:120],
                                    'url': a.get('url', ''),
                                    'source': a.get('source', '')})

    order = ['quiet', 'narrative_only', 'mobilization_language', 'violence_linked']
    highest = 'quiet'
    for L in lanes.values():
        if order.index(L['state']) > order.index(highest):
            highest = L['state']
    lanes_at_highest = [k for k, L in lanes.items() if L['state'] == highest]

    total = corpus_firsthand + corpus_commentary
    commentary_share = round(corpus_commentary / total, 2) if total else 0.0

    headline = {
        'quiet': 'No firsthand financial-access rhetoric in the window.',
        'narrative_only': 'Financial access is being argued about, not acted on.',
        'mobilization_language': 'Financial-access language has turned operational in %d lane(s).' % len(lanes_at_highest),
        'violence_linked': 'Economic grievance is being linked to armed action in %d lane(s).' % len(lanes_at_highest),
    }[highest]

    return {
        'block_version': '1.1.0',
        'scored': False,
        'highest_state': highest,
        'lanes_at_highest': lanes_at_highest,
        'headline': headline,
        'lanes': lanes,
        'stakeholder_voice': {
            'firsthand': sh_fh, 'commentary': sh_cm, 'examples': sh_examples,
            'note': ('US Treasury, IMF, World Bank and AHLC decide rather than '
                     'react, so their posture often moves before the '
                     'consequence is visible on the ground.'),
        },
        'corpus': {
            'firsthand': corpus_firsthand,
            'commentary': corpus_commentary,
            'commentary_share': commentary_share,
            'guard_note': ('Commentary is counted and shown, never discarded and '
                           'never promoted. Only firsthand reporting moves a '
                           'lane state. A high commentary share means the '
                           'corpus is mostly writing ABOUT the risk -- which is '
                           'a fact about the press, not about Ramallah.'),
        },
        'state_ladder': order,
        'doctrine_note': ('Ordered states describe where language has got to. '
                          'They are not a forecast of where it goes next. This '
                          'block produces no index and no probability.'),
    }


# ============================================================================
# GOVERNMENT FORMATION — PATH DETECTOR + DYNAMIC SO WHAT  (v1.2.0, Oct 28 2026)
# ----------------------------------------------------------------------------
# The Oct 27 2026 election left no bloc at 61. The question the reader has not
# asked yet is not "who won" but "which government is being assembled, and
# what does each one change?" -- for Israel, for the region, and for the Iran
# war and the US relationship.
#
# FIVE PATHS (Rachel's taxonomy, Oct 28):
#   A   Netanyahu bloc + new partner(s)
#   B1  Opposition bloc with Arab parties INSIDE the coalition
#   B2  Opposition bloc with Arab parties supporting from OUTSIDE
#   C   Unity government (Netanyahu bloc + Yashar)
#   D   Deadlock -> repeat election (caretaker government continues)
#
# WHAT IS MEASURED. Per path, an ORDERED evidence state:
#     quiet -> discussed -> negotiating -> committed
# moved ONLY by firsthand reporting (the financial-access commentary guard is
# reused: op-eds about "what a unity government would mean" are counted and
# shown, never promoted). Plus STANCES: named actors publicly ruling a path in
# or out. A stance does not change a path's state -- it is reported beside it,
# because "Liberman says no" and "Liberman is negotiating" can both be true in
# the same week, and the reader should see both.
#
# WHAT IS NOT MEASURED. No probability, no "most likely government", no
# winner. Seat arithmetic comes from israel_stability.ELECTION_RESULTS via
# Redis (one source of truth) and is shown as SUMS, never as odds.
#
# THE SO WHAT IS ASSEMBLED, NOT WRITTEN. Rachel, Oct 28: "as dynamic as
# possible ... a choose-your-own-adventure of possible texts based on what the
# keywords are finding on current factors and factions." So the prose below is
# a library of FRAGMENTS, each with a condition. A fragment only appears when
# its condition is met by THIS scan: which paths are live, which stances were
# taken, whether the freeze is on, how hot the Iran axis reads, whether US
# voices are off baseline, whether markets are reacting. Change the facts and
# the paragraph changes. Nothing here asserts what a government WILL do;
# fragments name the mechanism and the sensor on this platform that would
# show the test first.
# ============================================================================

FORMATION_KEY = 'israel:government_formation'
ELECTION_CYCLE_KEY_RO = 'israel:election_cycle:state'     # written by israel_stability
ELECTION_RESULTS_KEY_RO = 'israel:election_results'       # written by israel_stability

# Articles must be ABOUT government formation before path terms count. Without
# this, 'rotation' (troop rotations) and 'deadlock' (Gaza talks) would fire.
FORMATION_SCOPE = [
    'coalition', 'knesset', 'government', 'eisenkot', 'netanyahu', 'election',
    'herzog', 'mandate', 'yashar', "b'yachad", 'byachad', 'liberman', "ra'am", 'raam',
    'joint list', 'mansour abbas', 'bennett', 'lapid', 'golan',
    'קואליציה', 'כנסת', 'ממשלה', 'בחירות', 'הרצוג', 'מנדט', 'איזנקוט', 'נתניהו',
    'ائتلاف', 'الكنيست', 'الحكومة الإسرائيلية', 'انتخابات', 'نتنياهو', 'آيزنكوت',
    # v1.2.4 -- the Arab parties are the arithmetic hinge, and their positions
    # break first in Hebrew and Arabic. Party and leader names in both.
    'רע"ם', 'הרשימה המשותפת', 'המפלגות הערביות', 'מנסור עבאס', 'עבאס', 'טיבי', 'חד"ש', 'בל"ד',
    'القائمة الموحدة', 'القائمة العربية الموحدة', 'القائمة المشتركة', 'منصور عباس',
    'الطيبي', 'الجبهة', 'التجمع', 'الأحزاب العربية', 'الموحدة', 'المشتركة',
]

# Words that make a 'negotiating' or 'committed' hit about coalition-building
# rather than about anything else the same people do in a week.
FORMATION_TALKS_CONTEXT = [
    'coalition', 'join the government', 'join a government', 'join his government',
    'form a government', 'forming a government', 'ministry', 'portfolio', 'cabinet post',
    'mandate', 'negotiat', 'partner', 'support the government', 'confidence vote',
    'קואליציה', 'להצטרף לממשלה', 'הרכבת הממשלה', 'משא ומתן', 'תיק', 'מנדט',
    'الائتلاف', 'تشكيل الحكومة', 'الانضمام إلى الحكومة', 'مفاوضات', 'حقيبة',
]

PATH_LABELS = {
    'A':  'Netanyahu bloc + new partner(s)',
    'B1': 'Opposition bloc, Arab parties inside the coalition',
    'B2': 'Opposition bloc, Arab parties supporting from outside',
    'C':  'Unity government (Netanyahu bloc + Yashar)',
    'D':  'Deadlock -> repeat election (caretaker continues)',
}

# Which ELECTION_RESULTS arithmetic row backs each path.
PATH_SEAT_ROW = {'A': 'A', 'B1': 'B', 'B2': 'B', 'C': 'C', 'D': None}

# ── v1.3.0 (Oct 28 2026) PATH NAMES FOR EVERY READER ────────────────────────
# Rachel: "does the Stability, Rhetoric, and thus BLUF and GPI understand what
# A, B, B1, B2 is?" They did not. The letters lived on this page; the ME BLUF
# and GPI only ever saw "Path A / Path C". Every string that leaves this module
# now carries the NAME with the letter in brackets.
PATH_SHORT_NAMES = {
    'A':  'Netanyahu-led coalition',
    'B1': 'Eisenkot-led, Arab parties inside',
    'B2': 'Eisenkot-led, Arab outside support',
    'C':  'Netanyahu-Eisenkot unity',
    'D':  'repeat election',
}


# Compact form for 80-character signal headlines upstream.
PATH_TINY_NAMES = {'A': 'Netanyahu-led', 'B1': 'Eisenkot+Arab inside', 'B2': 'Eisenkot+Arab outside',
                   'C': 'unity', 'D': 'repeat election'}


def _path_name(pid):
    return '%s (%s)' % (PATH_SHORT_NAMES.get(pid, pid), pid)


# ── v1.3.0 THE PRICE: gives, demands, horse-trading ─────────────────────────
# Rachel: "what would it take to bring together a coalition? What are the
# prices, the gives, the back-door horse-trading?"
#
# HOW IT WORKS, AND WHY NOTHING IS HARDCODED ABOUT ANY PARTY'S POSITION:
# A demand is attributed to a party only when ONE firsthand item names the
# party AND a demand topic AND demand language ("demands", "condition",
# "in exchange", "red line"...). The platform never asserts what a party
# wants; it reports what coverage says the party is demanding, this cycle.
#
# CONTRADICTIONS are the unasked question. If two parties that a path NEEDS
# are reported demanding opposite things (draft exemption vs. equal service),
# that path carries an internal contradiction -- the way coalitions fail
# before they form. Pairs live in PRICE_CONTRADICTIONS and are editable.

PRICE_VERBS = [
    'demand', 'demands', 'insists', 'insisting', 'condition', 'conditions', 'precondition',
    'in exchange', 'in return for', 'price', 'red line', 'will not join unless', 'only if',
    'ultimatum', 'non-negotiable', 'wants the', 'seeks the', 'asked for', 'calls for',
    'דורש', 'דורשת', 'דורשים', 'דרישה', 'דרישות', 'תנאי', 'בתמורה', 'קו אדום', 'מחיר',
    'يطالب', 'تطالب', 'مطالب', 'شرط', 'شروط', 'مقابل', 'خط أحمر', 'ثمن',
]

PRICE_TOPICS = {
    'draft_exemption': {'label': 'draft exemption for yeshiva students', 'kw': [
        'draft exemption', 'conscription exemption', 'exemption from military service',
        'yeshiva students', 'haredi exemption',
        'פטור מגיוס', 'בני ישיבות', 'חוק הגיוס', 'פטור לבני ישיבות',
        'إعفاء من التجنيد', 'طلاب المدارس الدينية']},
    'draft_equality': {'label': 'equal service / Haredi conscription', 'kw': [
        'equal service', 'share the burden', 'sharing the burden', 'draft for all',
        'haredi conscription', 'universal conscription', 'conscript the haredim',
        'שוויון בנטל', 'גיוס לכולם', 'גיוס חרדים',
        'المساواة في العبء', 'تجنيد الحريديم']},
    'arab_crime_policing': {'label': 'crime and policing in Arab towns', 'kw': [
        'crime in arab', 'violence in arab', 'crime in the arab', 'arab community crime',
        'criminal organizations', 'murders in arab', 'policing in arab',
        'הפשיעה בחברה הערבית', 'האלימות בחברה הערבית', 'ארגוני פשיעה',
        'الجريمة في المجتمع العربي', 'العنف في المجتمع العربي', 'منظمات الإجرام']},
    'arab_budgets': {'label': 'Arab-sector budgets / five-year plan', 'kw': [
        'five-year plan', 'arab sector budget', 'budgets for arab', 'funding for arab',
        'resolution 550', 'resolution 922',
        'תוכנית החומש', 'תקציבים לחברה הערבית', 'החלטה 550',
        'الخطة الخماسية', 'ميزانيات للمجتمع العربي', 'ميزانيات المجتمع العربي']},
    'nation_state_law': {'label': 'Nation-State Law', 'kw': [
        'nation-state law', 'nation state law', 'חוק הלאום', 'قانون القومية']},
    'negev_planning': {'label': 'unrecognized villages / planning and demolitions', 'kw': [
        'unrecognized villages', 'kaminitz', 'home demolitions', 'house demolitions',
        'הכפרים הלא מוכרים', 'חוק קמיניץ', 'הריסת בתים',
        'القرى غير المعترف بها', 'قانون كامينتس', 'هدم البيوت']},
    'judicial': {'label': 'judicial overhaul / attorney general', 'kw': [
        'judicial overhaul', 'judicial reform', 'override clause', 'attorney general',
        'הרפורמה המשפטית', 'פסקת ההתגברות', 'היועמ"שית',
        'الإصلاح القضائي', 'المستشارة القضائية']},
    'sovereignty_settlement': {'label': 'West Bank sovereignty / settlements', 'kw': [
        'sovereignty', 'annexation', 'settlement expansion', 'settlements',
        'ריבונות', 'סיפוח', 'התנחלויות',
        'السيادة', 'الضم', 'الاستيطان']},
    'religion_state': {'label': 'religion and state (civil marriage, Shabbat transport, conversion)', 'kw': [
        'civil marriage', 'public transport on shabbat', 'conversion law', 'chief rabbinate',
        'נישואים אזרחיים', 'תחבורה ציבורית בשבת', 'חוק הגיור',
        'الزواج المدني']},
    'hostages_gaza': {'label': 'Gaza / hostages policy', 'kw': [
        'hostage deal', 'end the war', 'gaza policy', 'day after in gaza',
        'עסקת חטופים', 'סיום המלחמה', 'اليوم التالي في غزة']},
}

# Opposite demands that cannot both be met in one coalition. Editable.
PRICE_CONTRADICTIONS = [
    ('draft_exemption', 'draft_equality'),
]

PORTFOLIOS = {
    'Defense': ['defense ministry', 'defence ministry', 'defense minister', 'defence minister',
                'משרד הביטחון', 'שר הביטחון', 'وزارة الأمن', 'وزير الأمن', 'وزارة الدفاع'],
    'Finance': ['finance ministry', 'finance minister', 'treasury portfolio',
                'משרד האוצר', 'שר האוצר', 'وزارة المالية', 'وزير المالية'],
    'Foreign': ['foreign ministry', 'foreign minister', 'משרד החוץ', 'שר החוץ',
                'وزارة الخارجية', 'وزير الخارجية'],
    'Justice': ['justice ministry', 'justice minister', 'משרד המשפטים', 'שר המשפטים',
                'وزارة العدل', 'وزير العدل'],
    'National Security': ['national security ministry', 'national security minister',
                          'המשרד לביטחון לאומי', 'השר לביטחון לאומי', 'وزير الأمن القومي'],
    'Interior': ['interior ministry', 'interior minister', 'משרד הפנים', 'שר הפנים',
                 'وزارة الداخلية'],
    'Rotation / PM seat': ['rotation', 'rotating premiership', 'first in rotation', 'רוטציה', 'تناوب'],
}

# Extra names per party key (the results table supplies English + Hebrew).
PARTY_ALIASES = {
    'likud':     ['likud', 'netanyahu', 'הליכוד', 'נתניהו', 'الليكود', 'نتنياهو'],
    'shas':      ['shas', 'aryeh deri', 'ש"ס', 'דרעי', 'شاس', 'درعي'],
    'utj':       ['united torah judaism', 'utj', 'gafni', 'goldknopf', 'יהדות התורה', 'يهدوت هتوراه'],
    'otzma':     ['otzma', 'ben gvir', 'עוצמה יהודית', 'בן גביר', 'عوتسما', 'بن غفير'],
    'rzp':       ['religious zionis', 'smotrich', 'הציונות הדתית', 'סמוטריץ', 'الصهيونية الدينية', 'سموتريتش'],
    'yashar':    ['yashar', 'eisenkot', 'ישר!', 'איזנקוט', 'يشار', 'آيزنكوت', 'ايزنكوت'],
    'byachad':   ["b'yachad", 'byachad', 'bennett', 'lapid', 'ביחד', 'בנט', 'לפיד', 'بينيت', 'لابيد'],
    'democrats': ['the democrats', 'democrats party', 'yair golan', 'הדמוקרטים', 'גולן', 'الديمقراطيون'],
    'yb':        ['yisrael beytenu', 'yisrael beiteinu', 'liberman', 'lieberman', 'ישראל ביתנו', 'ליברמן',
                  'يسرائيل بيتينو', 'ليبرمان'],
    'joint':     ['joint list', 'hadash', 'ta\'al', 'tibi', 'balad', 'הרשימה המשותפת', 'חד"ש', 'טיבי', 'בל"ד',
                  'القائمة المشتركة', 'الجبهة الديمقراطية', 'الطيبي', 'التجمع الوطني'],
    'raam':      ["ra'am", 'raam', 'united arab list', 'mansour abbas', 'רע"ם', 'עבאס',
                  'القائمة الموحدة', 'القائمة العربية الموحدة', 'منصور عباس'],
}


def _detect_prices(scoped, results, paths):
    """Demands attributed to parties from firsthand coverage, portfolios in
    play, and contradictions inside each path. Reported as 'demanded', never
    as 'will get'."""
    names = {}
    for p in (results.get('parties') or []):
        k = p.get('key')
        names[k] = {'name': p.get('name', k),
                    'aliases': list(PARTY_ALIASES.get(k, [])) + [p.get('name', ''), p.get('name_he', '')]}
    for k, al in PARTY_ALIASES.items():
        names.setdefault(k, {'name': k, 'aliases': list(al)})

    prices = {}
    portfolios = {}
    for a in scoped:
        raw = _formation_blob(a)
        if _fin_is_commentary(raw, a.get('source', '')):
            continue
        for port, kws in PORTFOLIOS.items():
            if _formation_hit(raw, kws):
                portfolios[port] = portfolios.get(port, 0) + 1
        if not _formation_hit(raw, PRICE_VERBS):
            continue
        topics = [t for t, spec in PRICE_TOPICS.items() if _formation_hit(raw, spec['kw'])]
        if not topics:
            continue
        for pk, meta in names.items():
            if not _formation_hit(raw, [x for x in meta['aliases'] if x]):
                continue
            entry = prices.setdefault(pk, {'party': meta['name'], 'topics': {}, 'examples': []})
            for t in topics:
                entry['topics'][t] = entry['topics'].get(t, 0) + 1
            if len(entry['examples']) < 2:
                entry['examples'].append({'title': (a.get('title') or '')[:120],
                                          'url': a.get('url', ''), 'source': a.get('source', '')})

    # Contradictions inside each path (party lists come from the seat table).
    path_parties = {}
    for row in (results.get('paths') or []):
        path_parties[row.get('id')] = set(row.get('parties') or [])
    row_for = {'A': 'A', 'B1': 'B', 'B2': 'B', 'C': 'C'}
    contradictions = []
    for pid, rid in row_for.items():
        members = path_parties.get(rid, set())
        for t1, t2 in PRICE_CONTRADICTIONS:
            side1 = [pk for pk in members if t1 in (prices.get(pk, {}).get('topics') or {})]
            side2 = [pk for pk in members if t2 in (prices.get(pk, {}).get('topics') or {})]
            side1 = [pk for pk in side1 if pk not in side2]
            side2 = [pk for pk in side2 if pk not in side1]
            if side1 and side2:
                contradictions.append({
                    'path': pid,
                    'a_parties': [prices[x]['party'] for x in side1], 'a_topic': PRICE_TOPICS[t1]['label'],
                    'b_parties': [prices[x]['party'] for x in side2], 'b_topic': PRICE_TOPICS[t2]['label'],
                })
    return {
        'by_party': prices,
        'portfolios_in_play': dict(sorted(portfolios.items(), key=lambda kv: -kv[1])),
        'contradictions': contradictions,
        'note': ('A demand is attributed to a party only when one firsthand item names the party, a demand '
                 'topic and demand language together. Reported as demanded, never as granted.'),
    }


def _price_sentence(c):
    bp = (c.get('prices') or {}).get('by_party') or {}
    if not bp:
        return ''
    parts = []
    for pk, e in sorted(bp.items(), key=lambda kv: -sum(kv[1]['topics'].values()))[:4]:
        tops = sorted(e['topics'].items(), key=lambda kv: -kv[1])[:2]
        parts.append('%s -- %s' % (e['party'], ', '.join(PRICE_TOPICS[t]['label'] for t, _ in tops)))
    s = 'Reported prices this cycle: ' + '; '.join(parts) + '.'
    pf = (c.get('prices') or {}).get('portfolios_in_play') or {}
    if pf:
        s += ' Portfolios named in coalition coverage: ' + ', '.join(
            '%s (%d)' % (k, v) for k, v in list(pf.items())[:4]) + '.'
    return s + ' These are demands as reported, not concessions.'


def _contradiction_sentence(c):
    cs = (c.get('prices') or {}).get('contradictions') or []
    if not cs:
        return ''
    x = cs[0]
    return ('%s carries a reported contradiction: %s on %s vs. %s on %s. Opposite prices inside one '
            'path are how coalitions fail before they form; watch which side softens first.'
            % (_path_name(x['path']), ', '.join(x['a_parties']), x['a_topic'],
               ', '.join(x['b_parties']), x['b_topic']))


# ── v1.3.0 CARETAKER RESTRAINT ───────────────────────────────────────────────
# Rachel: a caretaker government means "no new business -- no new negotiations
# with Syria could begin until a new government forms." Refined, because the
# precedent matters: Israeli transitional governments operate under a
# RESTRAINT doctrine (Attorney General guidance, High Court review), not a
# legal bar. The October 2022 Israel-Lebanon maritime agreement was concluded
# by the Lapid transitional government and survived High Court petitions. So
# the honest read is "new tracks face a high bar and legal challenge", and the
# fragment names the precedent rather than asserting a prohibition.
FORMATION_NEW_TRACK_KW = [
    'syria talks', 'talks with syria', 'israel-syria', 'negotiations with syria',
    'normalization with saudi', 'saudi normalization', 'lebanon talks', 'negotiations with lebanon',
    'framework agreement', 'peace talks', 'new agreement',
    'מגעים עם סוריה', 'נורמליזציה עם סעודיה', 'משא ומתן עם לבנון',
    'مفاوضات مع سوريا', 'التطبيع مع السعودية', 'مفاوضات مع لبنان',
]

PATH_LEXICON = {
    'A': {
        # v1.2.3 -- PURSUIT language only. Bare bloc names ('Netanyahu bloc',
        # 'seats short') were dropped: they appear in every results headline
        # ("Netanyahu bloc leads with 54 seats") and made the press reporting
        # the COUNT look like someone pursuing the PATH.
        'discussed': [
            'netanyahu seeks', 'netanyahu searches', 'seeking defectors', 'defectors',
            'defect to likud', 'defect to the netanyahu', 'poach', 'lure', 'join netanyahu',
            'join a netanyahu government', 'narrow right-wing government',
            'netanyahu courts', 'bring in a partner', 'netanyahu eyes',
            'עריקים', 'ערוק', 'לפתות', 'להצטרף לנתניהו', 'ממשלת ימין צרה', 'נתניהו מחפש',
            'نتنياهو يسعى', 'منشقين',
        ],
        'negotiating': [
            'likud negotiators', 'talks with likud', 'likud talks', 'netanyahu met with',
            'netanyahu meets', 'offered a ministry', 'offered the ministry', 'approached by likud',
            'courting', 'courted by netanyahu',
            'משא ומתן עם הליכוד', 'נפגש עם נתניהו', 'הוצע לו תיק',
            'مفاوضات مع الليكود',
        ],
        'committed': [
            'agreed to join netanyahu', 'joins netanyahu', 'signed with likud',
            'coalition agreement with likud', 'will sit with netanyahu',
            'הסכם קואליציוני עם הליכוד', 'הצטרף לממשלת נתניהו',
        ],
    },
    'B1': {
        'discussed': [
            'arab party in the coalition', 'arab parties in the coalition', 'arab ministers',
            'arab minister', 'join the coalition', 'inside the coalition', 'part of the government',
            'רע"ם בקואליציה', 'מפלגה ערבית בקואליציה', 'שרים ערבים', 'ערבים בממשלה',
            'המפלגות הערביות בקואליציה', 'רע"ם תצטרף', 'הרשימה המשותפת תצטרף',
            'المشاركة في الائتلاف', 'الانضمام إلى الحكومة', 'وزراء عرب',
            'المشاركة في الحكومة', 'دخول الائتلاف', 'الانضمام للائتلاف', 'حكومة التغيير',
        ],
        'negotiating': [
            "ra'am talks", 'raam talks', 'talks with abbas', 'abbas met', 'met with abbas',
            'joint list talks', 'talks with the joint list', 'eisenkot met abbas',
            'נפגש עם עבאס', 'מגעים עם רע"ם', 'מגעים עם הרשימה המשותפת',
            'لقاء مع منصور عباس', 'محادثات مع القائمة',
        ],
        'committed': [
            "ra'am signs", 'raam signs', 'joint list signs', 'arab party signs coalition',
            'joins the coalition', 'abbas joins', 'agreed to join the government',
            'רע"ם חתמה', 'הרשימה המשותפת חתמה',
            'وقّعت القائمة', 'انضمت إلى الحكومة',
        ],
    },
    'B2': {
        'discussed': [
            'outside support', 'external support', 'support from outside', 'blocking majority',
            'support without joining', 'without joining the government', 'safety net',
            'confidence and supply', 'rabin model', 'abstain in the confidence vote',
            'גוש חוסם', 'תמיכה מבחוץ', 'רשת ביטחון', 'בלי להצטרף לממשלה', 'תמיכה מחוץ לקואליציה',
            'دعم من الخارج', 'الجسم المانع', 'شبكة أمان', 'دون الانضمام إلى الحكومة',
            'دعم من خارج الائتلاف', 'كتلة مانعة', 'دعم الحكومة من الخارج',
        ],
        'negotiating': [
            'talks on outside support', 'negotiating outside support', 'support in exchange for',
            'demands in exchange for support', 'list of demands',
            'דרישות בתמורה לתמיכה', 'מגעים על תמיכה מבחוץ',
            'مطالب مقابل الدعم',
        ],
        'committed': [
            'will support from outside', 'pledged outside support', 'agreed to support the government from outside',
            'will vote for the government without joining',
            'תתמוך מבחוץ', 'התחייבה לתמוך מבחוץ',
            'ستدعم من الخارج',
        ],
    },
    'C': {
        'discussed': [
            'unity government', 'national unity government', 'rotation', 'rotation agreement',
            'broad government', 'grand coalition', 'emergency government', 'broad coalition',
            'ממשלת אחדות', 'רוטציה', 'ממשלה רחבה', 'ממשלת חירום',
            'حكومة وحدة', 'حكومة وحدة وطنية', 'تناوب',
        ],
        'negotiating': [
            'unity talks', 'eisenkot and netanyahu met', 'netanyahu and eisenkot met',
            'eisenkot met netanyahu', 'netanyahu met eisenkot', 'rotation talks',
            'מגעים לממשלת אחדות', 'נתניהו ואיזנקוט נפגשו',
            'محادثات حكومة الوحدة',
        ],
        'committed': [
            'unity government agreed', 'rotation agreed', 'unity deal signed', 'agreed on rotation',
            'סוכמה רוטציה', 'הסכם אחדות נחתם',
            'اتفاق على حكومة وحدة',
        ],
    },
    'D': {
        # v1.2.3 -- REPEAT-ELECTION language only. 'Deadlock', 'stalemate' and
        # 'impasse' were dropped: they describe the RESULT (no bloc at 61),
        # which is true of every path on day 0, not Path D being pursued.
        'discussed': [
            'third election', 'another election', 'repeat election', 'new elections',
            'back to the polls', 'return to the polls', 'snap election again',
            'heading to another election', 'fresh elections',
            'בחירות חוזרות', 'סבב בחירות נוסף', 'הולכים לבחירות', 'בחירות נוספות',
            'انتخابات جديدة', 'انتخابات أخرى', 'العودة إلى صناديق الاقتراع',
        ],
        'negotiating': [
            'mandate returned', 'returned the mandate', 'failed to form', 'unable to form',
            'mandate expires', 'mandate extended',
            'החזיר את המנדט', 'לא הצליח להרכיב', 'הארכת המנדט',
            'أعاد التكليف', 'فشل في تشكيل',
        ],
        'committed': [
            'knesset dissolved', 'knesset votes to dissolve', 'election date set',
            'הכנסת התפזרה', 'נקבע מועד הבחירות',
            'حل الكنيست',
        ],
    },
}

# STANCES. Named actors ruling a path in or out. 'blocks' / 'enables' never
# moves a path's state; it rides beside it. Each pattern is narrow on purpose:
# it must name the actor AND the position, not just co-mention them.
FORMATION_STANCES = [
    {'id': 'eisenkot_no_netanyahu', 'actor': 'Eisenkot', 'effect': 'blocks', 'paths': ['C'],
     'kw': ['eisenkot rules out', 'eisenkot will not sit with netanyahu', 'eisenkot refuses to serve under',
            'eisenkot rejects rotation', 'eisenkot: no rotation', 'eisenkot will not serve under',
            'איזנקוט שולל', 'איזנקוט לא ישב עם נתניהו']},
    {'id': 'eisenkot_open_unity', 'actor': 'Eisenkot', 'effect': 'enables', 'paths': ['C'],
     'kw': ['eisenkot open to unity', 'eisenkot does not rule out', 'eisenkot willing to consider',
            'איזנקוט לא שולל']},
    {'id': 'liberman_no_arab', 'actor': 'Liberman', 'effect': 'blocks', 'paths': ['B1', 'B2'],
     'kw': ['liberman rules out', 'liberman will not sit with', 'liberman refuses to rely',
            'liberman rejects reliance', 'yisrael beytenu will not rely', 'liberman: no government with',
            'ליברמן שולל', 'ליברמן לא ישב עם', 'ליברמן: לא נשען על', 'ליברמן נגד המפלגות הערביות',
            'ليبرمان يرفض']},
    {'id': 'liberman_open_support', 'actor': 'Liberman', 'effect': 'enables', 'paths': ['B2'],
     'kw': ['liberman open to outside support', 'liberman would accept outside support',
            'liberman does not rule out', 'ליברמן לא שולל']},
    {'id': 'joint_no_join', 'actor': 'Joint List', 'effect': 'blocks', 'paths': ['B1'],
     'kw': ['joint list will not join', 'joint list rules out joining', 'will not join a zionist government',
            'will not join any zionist government', 'hadash rules out joining',
            'הרשימה המשותפת לא תצטרף', 'לא נצטרף לממשלה ציונית',
            'القائمة المشتركة لن تنضم', 'لن ننضم إلى حكومة صهيونية', 'لن نكون جزءا من الحكومة']},
    {'id': 'raam_ready', 'actor': "Ra'am / Abbas", 'effect': 'enables', 'paths': ['B1', 'B2'],
     'kw': ['abbas ready to join', 'abbas open to joining', "ra'am ready", 'raam ready', "ra'am willing",
            'raam willing', 'abbas willing',
            'עבאס מוכן', 'רע"ם מוכנה', 'עבאס לא שולל',
            'منصور عباس مستعد', 'القائمة الموحدة مستعدة', 'عباس لا يستبعد', 'مستعدون للمشاركة']},
    {'id': 'opposition_no_netanyahu', 'actor': 'Opposition leaders', 'effect': 'blocks', 'paths': ['A'],
     'kw': ['will not join a netanyahu government', 'rules out joining netanyahu', 'will not sit in a netanyahu',
            'refuses to join netanyahu', 'לא נצטרף לממשלת נתניהו', 'לא נשב בממשלת נתניהו']},
    {'id': 'right_no_arab', 'actor': 'Netanyahu bloc', 'effect': 'blocks', 'paths': ['B1', 'B2'],
     'kw': ['government that relies on arab parties', 'dangerous left-wing government',
            'stole the election', 'relying on supporters of terror',
            'ממשלה שנשענת על', 'גנבו את הבחירות']},
]

# Live context terms (evidence, not prediction).
FORMATION_MARKET_KW = ['shekel', 'israeli bonds', 'tel aviv stock', 'tase', 'credit rating',
                       'ta-35', 'השקל', 'אג"ח', 'הבורסה בתל אביב', 'الشيكل']
FORMATION_US_PRESSURE_KW = ['american pressure', 'us pressure', 'washington pushes', 'trump urges',
                            'trump pushes', 'trump wants a unity', 'us pushes unity', 'white house urges',
                            'לחץ אמריקאי', 'ضغط أمريكي']
FORMATION_TURNOUT_KW = ['arab turnout', 'record turnout', 'highest turnout', 'turnout among arab',
                        'שיעור ההצבעה בחברה הערבית', 'نسبة التصويت']

_FORMATION_STATE_ORDER = ['quiet', 'discussed', 'negotiating', 'committed']


def _formation_blob(a):
    return ((a.get('title') or '') + ' ' + (a.get('description') or ''))


# v1.2.4 -- SCRIPT NORMALISATION. Hebrew and Arabic have no case, so .lower()
# does nothing for them; the real misses are orthographic:
#   Hebrew  gershayim U+05F4 (רע״ם) vs ASCII quote (רע"ם); geresh U+05F3 vs '
#   Arabic  alef variants (أ إ آ -> ا), ta marbuta (ة -> ه), alef maqsura (ى -> ي),
#           tatweel and short-vowel marks stripped
# Applied to BOTH the text and the keyword, so a keyword list written one way
# still matches a headline written the other.
_AR_DIACRITICS = dict.fromkeys(range(0x064B, 0x0653), None)
_AR_DIACRITICS[0x0640] = None   # tatweel


def _formation_norm(t):
    t = (t or '').lower()
    t = t.replace('\u05f4', '"').replace('\u05f3', "'")
    t = t.replace('\u201c', '"').replace('\u201d', '"').replace('\u2019', "'")
    t = t.translate(_AR_DIACRITICS)
    for a, b in (('أ', 'ا'), ('إ', 'ا'), ('آ', 'ا'), ('ة', 'ه'), ('ى', 'ي')):
        t = t.replace(a, b)
    return t


def _formation_lang(raw):
    """Script of an item: 'he', 'ar' or 'en'. Measured, so the panel can show
    whether Hebrew and Arabic coverage is actually arriving."""
    he = sum(1 for ch in raw if '\u0590' <= ch <= '\u05ff')
    ar = sum(1 for ch in raw if '\u0600' <= ch <= '\u06ff')
    if he >= 3 and he >= ar:
        return 'he'
    if ar >= 3:
        return 'ar'
    return 'en'


def _formation_hit(raw, kws):
    low = _formation_norm(raw)
    return [k for k in kws if _formation_norm(k) in low]


def _pick_fragments(ctx, library):
    """Return the text of every fragment whose condition holds for ctx."""
    out = []
    for cond, text in library:
        try:
            if cond(ctx):
                t = text(ctx) if callable(text) else text
                if t:
                    out.append(t)
        except Exception as _e:
            print('[Israel Formation] fragment skipped: %s' % str(_e)[:80])
    return out


def _is_live(ctx, pid, at_least='discussed'):
    st = ctx['paths'].get(pid, {}).get('state', 'quiet')
    return _FORMATION_STATE_ORDER.index(st) >= _FORMATION_STATE_ORDER.index(at_least)


def _blocked_by(ctx, pid):
    return [s['actor'] for s in ctx['stances'] if s['effect'] == 'blocks' and pid in s['paths']]


def _enabled_by(ctx, pid):
    return [s['actor'] for s in ctx['stances'] if s['effect'] == 'enables' and pid in s['paths']]


def _seat_row(ctx, row_id):
    for r in (ctx['results'].get('paths') or []):
        if r.get('id') == row_id:
            return r
    return None


# ── FRAGMENT LIBRARY ─────────────────────────────────────────────────────────
# (condition, text) pairs. Text may be a function of ctx. Estimative voice
# only: "consistent with", "has historically", "would be the first test".
# Rachel reviews this library; edits here change the page without touching
# any logic.

SO_WHAT_ISRAEL = [
    (lambda c: c['turnout_evidence'] > 0,
     lambda c: ('Record Arab-sector turnout is what moved the arithmetic: the Arab parties hold %s '
                'seats, so neither Zionist bloc reaches 61 without either them or the other bloc.'
                % ((c['results'].get('blocs') or {}).get('arab', {}).get('seats', '?')))),
    (lambda c: _is_live(c, 'A'),
     lambda c: ('Path A needs %s seats from outside the Netanyahu bloc. Whoever supplies them arrives with '
                'leverage proportional to how scarce those seats are%s.'
                % (c['results'].get('path_a_gap', '?'),
                   ('; opposition leaders have publicly ruled out joining (%s)'
                    % ', '.join(_blocked_by(c, 'A'))) if _blocked_by(c, 'A') else ''))),
    (lambda c: _is_live(c, 'B1'),
     lambda c: ('Arab parties inside the cabinet would be the second instance after Ra\'am in 2021. '
                'The arithmetic needs the Joint List as well as Ra\'am (Ra\'am alone leaves the bloc at %s), '
                'and the Joint List has never sat in a governing coalition%s.'
                % ((_seat_row(c, 'B-raam') or {}).get('seats', '?'),
                   (' -- and has said it will not this time' if 'Joint List' in _blocked_by(c, 'B1') else '')))),
    (lambda c: _is_live(c, 'B2'),
     'Outside support follows the 1992-95 Rabin precedent, when Hadash and the Arab Democratic Party sustained '
     'a government without cabinet seats. Governments built that way have historically depended on partners who '
     'hold no ministries, which narrows the margin on security-coded Knesset votes.'),
    (lambda c: (_is_live(c, 'B1') or _is_live(c, 'B2')) and 'Liberman' in _blocked_by(c, 'B1') + _blocked_by(c, 'B2'),
     lambda c: ('Liberman has publicly ruled out relying on Arab parties. Without Yisrael Beytenu, Path B sits at '
                '%s -- one seat short -- so his position, not the Arab parties\', is the hinge this cycle.'
                % (_seat_row(c, 'B-noYB') or {}).get('seats', '?'))),
    (lambda c: _is_live(c, 'C'),
     lambda c: ('A unity government is arithmetically the largest option (%s seats)%s.'
                % ((_seat_row(c, 'C') or {}).get('seats', '?'),
                   ('; Eisenkot\'s stated refusal to serve under Netanyahu is the obstacle reported this cycle'
                    if 'Eisenkot' in _blocked_by(c, 'C') else
                    ('; Eisenkot has signalled openness this cycle' if 'Eisenkot' in _enabled_by(c, 'C') else ''))))),
    (lambda c: _is_live(c, 'D') or c['cycle'].get('overrun'),
     'Deadlock does not end the decision freeze -- it lengthens it. The caretaker government stays in office. '
     'Repeat-election talk can be leverage as much as a schedule; the formation day count against its '
     'expected envelope is what separates the two.'),
    (lambda c: bool(_price_sentence(c)), _price_sentence),
    (lambda c: bool(_contradiction_sentence(c)), _contradiction_sentence),
    (lambda c: not any(_is_live(c, p) for p in PATH_LABELS),
     'No formation path has firsthand coverage this cycle. Before presidential consultations conclude, that is '
     'normal -- an absence of observation, not evidence that talks are stalled.'),
]

SO_WHAT_REGION = [
    (lambda c: c['cycle'].get('state') in ('voted', 'formation'),
     lambda c: ('Caretaker government: no new business. Israeli transitional governments operate under a '
                'restraint doctrine (Attorney General guidance, High Court review), so opening a new track -- '
                'talks with Syria, a Saudi normalization step, a new Lebanon framework -- faces a high bar and '
                'likely legal challenge until a government is sworn in. It is restraint, not a legal bar: the '
                'October 2022 Israel-Lebanon maritime agreement was concluded by a transitional government.%s'
                % ((' This cycle, %d firsthand item(s) reference a new track -- read them against that bar.'
                    % c['new_track_evidence']) if c.get('new_track_evidence') else ''))),
    (lambda c: c['cycle'].get('decision_freeze'),
     lambda c: ('While formation runs, the Lebanon framework and the Gaza roadmap read as PARKED rather than '
                'failing: no Israeli government is positioned to take the decisions that gate them.%s'
                % ((' Lebanon gates this cycle: ' + c['lebanon_gates'].rstrip('. ') + '.')
                   if c['lebanon_gates'] else ''))),
    (lambda c: _is_live(c, 'A'),
     'A government drawn from the outgoing bloc would start from continuity on Lebanon, Gaza and the West Bank, '
     'with the new partner\'s price as the variable. The West Bank administrative-tempo and Gaza control-ratchet '
     'panels on this page would show any change first.'),
    (lambda c: _is_live(c, 'B1') or _is_live(c, 'B2'),
     'A government that depends on Arab-party votes would be tested first on the West Bank: the administrative-act '
     'tempo panel on this page is where a change in pace would register before any declaration.'),
    (lambda c: _is_live(c, 'C'),
     'A unity government would put both blocs\' security establishments in one cabinet. Whether that widens '
     'negotiated tracks or narrows territorial moves is an open question this page measures rather than '
     'assumes: the Lebanon gate ladder and the West Bank tempo panel would show it first.'),
    (lambda c: c['gaza_gates'],
     lambda c: 'Gaza roadmap this cycle: ' + c['gaza_gates'].rstrip('. ') + '.'),
]

SO_WHAT_GLOBAL = [
    (lambda c: c['iran_level'] >= 3,
     lambda c: ('With the Iran axis reading L%d, the caretaker government retains full war-making authority. '
                'Formation length therefore decides whether the next major Iran decision is taken by a '
                'caretaker cabinet or a new one -- a different political cost structure, not a different '
                'legal one.' % c['iran_level'])),
    (lambda c: c['us_pressure_evidence'] > 0,
     lambda c: ('Coverage reports US pressure on the shape of the next government (%d item(s)). A broad-'
                'government push from Washington would show here before it shows in coalition terms.'
                % c['us_pressure_evidence'])),
    (lambda c: c['us_deviations'] > 0,
     lambda c: ('US envoy voices are off their own baseline this cycle (%d deviation(s)) -- see the US Voices panel.'
                % c['us_deviations'])),
    (lambda c: bool(c.get('pulse')),
     lambda c: ('Markets (Financial Pulse, 24h): TA-35 %s, USD/ILS %s%s. A rising USD/ILS means a weaker '
                'shekel. Read these against formation milestones -- mandate, defections, a signed deal -- '
                'rather than as a verdict on any one path.'
                % (_fmt_pct(c['pulse'].get('tase')), _fmt_pct(c['pulse'].get('nis')),
                   ('' if c['pulse'].get('eis') is None else ', EIS ' + _fmt_pct(c['pulse'].get('eis')))))),
    (lambda c: c['market_evidence'] > 0,
     lambda c: ('Israeli asset coverage tied to the result: %d item(s). Shekel and bond moves are the fastest '
                'public read of how formation uncertainty is being priced.' % c['market_evidence'])),
]

WATCH_LIBRARY = [
    (lambda c: True, 'Presidential consultations and which candidate receives the first mandate'),
    (lambda c: _is_live(c, 'B1') or _is_live(c, 'B2') or 'Liberman' in _blocked_by(c, 'B2'),
     'Liberman on Arab-party reliance -- the one-seat hinge for Path B'),
    (lambda c: _is_live(c, 'B1'), 'Joint List statements on joining vs. supporting from outside'),
    (lambda c: _is_live(c, 'C'), 'Eisenkot statements on rotation or serving in a Netanyahu-led cabinet'),
    (lambda c: _is_live(c, 'A'), 'Any opposition party leader softening a stated refusal to join Netanyahu'),
    (lambda c: _is_live(c, 'D') or c['cycle'].get('overrun'),
     'Mandate returned or extended; "third election" language from party leaders'),
    (lambda c: bool((c.get('prices') or {}).get('contradictions')),
     'Which side of the reported contradiction softens first -- that decides the path'),
    (lambda c: bool((c.get('prices') or {}).get('by_party')),
     'A kingmaker dropping, softening or raising a stated price'),
]


def _fmt_pct(v):
    try:
        return ('%+.2f%%' % float(v))
    except Exception:
        return 'n/a'


def _read_financial_pulse():
    """TA-35 / USD-ILS / EIS 24h change from the stability module's cached
    payload (Redis 'israel_cache'). Missing data returns {} -- the fragment
    then stays silent rather than printing zeros."""
    try:
        cache = _redis_get('israel_cache') or {}
        tiles = (cache.get('financial_pulse') or {}).get('tiles') or {}
        out = {}
        for key, name in (('TASE', 'tase'), ('NIS_USD', 'nis'), ('EIS', 'eis')):
            t = tiles.get(key) or {}
            if t.get('value') is not None and t.get('change_pct_24h') is not None:
                out[name] = t.get('change_pct_24h')
        return out if ('tase' in out or 'nis' in out) else {}
    except Exception:
        return {}


def _detect_government_formation(articles, inbound_fp=None, us_voice=None, gaza_gates=None):
    """Formation path read + dynamic So What. See the block comment above."""
    cycle = _redis_get(ELECTION_CYCLE_KEY_RO) or {}
    results = _redis_get(ELECTION_RESULTS_KEY_RO) or {}
    source = 'redis'
    # v1.2.1 -- FALLBACK. Both modules run on the ME backend, so if the shared
    # Redis keys are missing (stability scan not run yet, or its Redis was
    # misconfigured), read the same truth in-process instead of reporting the
    # formation window as closed. Same functions, same rules -- not a copy.
    if not cycle.get('state') or not results.get('paths'):
        try:
            import israel_stability as _ist
            if not results.get('paths'):
                results = _ist.build_election_results()
            if not cycle.get('state'):
                cycle = _ist._detect_election_state(articles or [])
            source = 'in_process_fallback'
        except Exception as _e:
            print('[Israel Formation] in-process fallback failed: %s' % str(_e)[:120])
    state = cycle.get('state', 'unknown')

    # The Redis key stores the machine's STATE (state, since, formed_at), not
    # the derived read (days, freeze, overrun, off-ramp phase), because those
    # depend on today's date. Derive them here from the same rules.
    cycle = dict(cycle)
    try:
        import israel_stability as _ist2
        _now = datetime.now(timezone.utc)
        if cycle.get('days_in_state') is None and cycle.get('since'):
            cycle['days_in_state'] = (_now - datetime.fromisoformat(cycle['since'])).days
        cycle.setdefault('decision_freeze', state in _ist2.FREEZE_STATES)
        _env = _ist2.STATE_ENVELOPE_DAYS.get(state)
        cycle.setdefault('overrun', bool(_env and (cycle.get('days_in_state') or 0) > _env))
        if state == 'formed' and cycle.get('formed_at') and not cycle.get('post_formation_phase'):
            cycle['post_formation_phase'] = _ist2._post_formation_phase(
                (_now - datetime.fromisoformat(cycle['formed_at'])).days)
    except Exception as _e:
        print('[Israel Formation] cycle derivation partial: %s' % str(_e)[:100])

    if state not in ('voted', 'formation', 'formed'):
        return {'active': False, 'cycle_state': state, 'cycle_source': source,
                'headline': 'No government-formation window is open.',
                'note': ('The path detector runs between an election and a sworn-in government. '
                         'Cycle state read: %s.' % state)}

    scoped = [a for a in (articles or [])
              if _formation_hit(_formation_blob(a), FORMATION_SCOPE)]
    _lang_counts = {'en': 0, 'he': 0, 'ar': 0}
    for _a in scoped:
        _lang_counts[_formation_lang(_formation_blob(_a))] += 1

    paths = {}
    fh_total = cm_total = 0
    for pid, lex in PATH_LEXICON.items():
        counts = {lvl: {'firsthand': 0, 'commentary': 0} for lvl in ('discussed', 'negotiating', 'committed')}
        examples = []
        for a in scoped:
            raw = _formation_blob(a)
            levels = [lvl for lvl in ('committed', 'negotiating', 'discussed') if _formation_hit(raw, lex[lvl])]
            # v1.2.1 -- 'negotiating' / 'committed' need COALITION context in the
            # same item. "Netanyahu meets" also describes a meeting with a foreign
            # leader; only coalition-framed meetings are formation evidence.
            if levels and levels[0] in ('negotiating', 'committed') and \
                    not _formation_hit(raw, FORMATION_TALKS_CONTEXT):
                levels = ['discussed'] if 'discussed' in levels else []
            if not levels:
                continue
            top = levels[0]
            commentary = _fin_is_commentary(raw, a.get('source', ''))
            counts[top]['commentary' if commentary else 'firsthand'] += 1
            if commentary:
                cm_total += 1
            else:
                fh_total += 1
                if len(examples) < 3:
                    examples.append({'title': (a.get('title') or '')[:120], 'url': a.get('url', ''),
                                     'source': a.get('source', ''), 'level': top})
        st = 'quiet'
        for lvl in ('committed', 'negotiating', 'discussed'):
            if counts[lvl]['firsthand']:
                st = lvl
                break
        row = _seat_row({'results': results}, PATH_SEAT_ROW[pid]) if PATH_SEAT_ROW[pid] else None
        paths[pid] = {
            'label': PATH_LABELS[pid],
            'state': st,
            'counts': counts,
            'seats': row.get('seats') if row else None,
            'margin': row.get('margin') if row else None,
            'arithmetic': row.get('reading') if row else ('No seat arithmetic: this path ends in a new election.'
                                                          if pid == 'D' else 'Seat table not available.'),
            'examples': examples,
        }

    stances = []
    for spec in FORMATION_STANCES:
        hits = []
        for a in scoped:
            raw = _formation_blob(a)
            if _formation_hit(raw, spec['kw']) and not _fin_is_commentary(raw, a.get('source', '')):
                hits.append({'title': (a.get('title') or '')[:120], 'url': a.get('url', ''),
                             'source': a.get('source', '')})
        if hits:
            stances.append({'id': spec['id'], 'actor': spec['actor'], 'effect': spec['effect'],
                            'paths': spec['paths'], 'count': len(hits), 'examples': hits[:2]})
    for pid in paths:
        paths[pid]['blocked_by'] = sorted({s['actor'] for s in stances
                                           if s['effect'] == 'blocks' and pid in s['paths']})
        paths[pid]['enabled_by'] = sorted({s['actor'] for s in stances
                                           if s['effect'] == 'enables' and pid in s['paths']})

    def _count(kws):
        return sum(1 for a in scoped if _formation_hit(_formation_blob(a), kws)
                   and not _fin_is_commentary(_formation_blob(a), a.get('source', '')))

    try:
        _leb = (_redis_get('rhetoric:lebanon:framework_gates') or {}).get('headline', '')
    except Exception:
        _leb = ''

    ctx = {
        'paths': paths, 'stances': stances, 'cycle': cycle, 'results': results,
        'iran_level': int((inbound_fp or {}).get('iran_level', 0) or 0),
        'us_deviations': int((us_voice or {}).get('deviation_count', 0) or 0),
        'us_pressure_evidence': _count(FORMATION_US_PRESSURE_KW),
        'market_evidence': _count(FORMATION_MARKET_KW),
        'turnout_evidence': _count(FORMATION_TURNOUT_KW),
        'lebanon_gates': _leb,
        'gaza_gates': (gaza_gates or {}).get('headline', '') if isinstance(gaza_gates, dict) else '',
        'new_track_evidence': _count(FORMATION_NEW_TRACK_KW),
        'pulse': _read_financial_pulse(),
        'prices': _detect_prices(scoped, results, paths),
    }

    rank = {s: i for i, s in enumerate(_FORMATION_STATE_ORDER)}
    top_rank = max(rank[p['state']] for p in paths.values())
    leading = sorted(pid for pid, p in paths.items() if top_rank > 0 and rank[p['state']] == top_rank)

    if state == 'formed':
        headline = ('A government has been sworn in; formation paths are now history. Off-ramp phase: %s.'
                    % (cycle.get('post_formation_phase') or 'headline'))
    elif not leading:
        headline = ('Formation day %d: no path has firsthand coverage yet.' % int(cycle.get('days_in_state', 0) or 0))
    else:
        headline = ('Formation day %d: %s %s.' % (
            int(cycle.get('days_in_state', 0) or 0),
            ' / '.join(_path_name(p) for p in leading),
            {1: 'being discussed', 2: 'in active negotiation', 3: 'reported as agreed'}[top_rank]))

    so_what = {
        'israel': _pick_fragments(ctx, SO_WHAT_ISRAEL),
        'region': _pick_fragments(ctx, SO_WHAT_REGION),
        'global': _pick_fragments(ctx, SO_WHAT_GLOBAL),
    }
    watch = _pick_fragments(ctx, WATCH_LIBRARY)[:5]

    total = fh_total + cm_total
    out = {
        'active': True,
        'block_version': '1.0.0',
        'scored': False,
        'cycle_state': state,
        'cycle_source': source,
        'days_in_state': cycle.get('days_in_state'),
        'decision_freeze': bool(cycle.get('decision_freeze')),
        'results_status': results.get('status', 'unavailable'),
        'results_as_of': results.get('as_of'),
        'headline': headline,
        'leading_paths': leading,
        'paths': paths,
        'stances': stances,
        'so_what': so_what,
        'watch_list': watch,
        'context': {k: ctx[k] for k in ('iran_level', 'us_deviations', 'us_pressure_evidence',
                                        'market_evidence', 'turnout_evidence', 'new_track_evidence')},
        'by_language': _lang_counts,
        'path_names': {p: _path_name(p) for p in PATH_LABELS},
        'path_tiny_names': dict(PATH_TINY_NAMES),
        'prices': ctx['prices'],
        'market_pulse': ctx['pulse'],
        'corpus': {'in_scope': len(scoped), 'firsthand': fh_total, 'commentary': cm_total,
                   'commentary_share': round(cm_total / total, 2) if total else 0.0},
        'state_ladder': _FORMATION_STATE_ORDER,
        'doctrine_note': ('Ordered evidence states describe how far coverage of each path has got. They are not '
                          'odds and there is no "most likely government". Seat arithmetic is a sum, provisional '
                          'until certified. Stances are reported beside paths, never netted against them.'),
    }
    try:
        _summary = {k: out[k] for k in ('active', 'cycle_state', 'headline', 'leading_paths',
                                        'decision_freeze', 'results_status')}
        _summary['path_states'] = {p: v['state'] for p, v in paths.items()}
        _summary['path_names'] = {p: _path_name(p) for p in PATH_LABELS}   # GPI reads names, not letters
        _summary['updated'] = datetime.now(timezone.utc).isoformat()
        _redis_set(FORMATION_KEY, _summary, ttl=3 * 24 * 3600)
    except Exception as _e:
        print('[Israel Formation] summary write failed: %s' % str(_e)[:100])
    return out



# ============================================================================
# COALITION DURABILITY — DOES THE EISENKOT GOVERNMENT HOLD?  (v1.5.0, Dec 23 2026)
# ----------------------------------------------------------------------------
# Rachel, Dec 23 2026: "we need to be watching this AND tracking the patterns
# on whether or not Eisenkot will sustain his coalition and govt, or if it will
# fail and new elections will be called."
#
# The formation detector above answers "which government?". Once a government
# is sworn in, the question becomes "does it last?". This lane runs while the
# election-cycle machine reads formed / coalition_crisis / dissolution.
#
# WHAT IS MEASURED. Pressure lanes (what pulls a minority government apart)
# and one reinforcement lane (what props it up), each counted as FIRSTHAND
# reporting vs COMMENTARY (the financial-access commentary guard is reused),
# plus one fact-based clock: the 2027 budget deadline from the stability
# module's GOVERNMENT config. Lanes:
#   partner_exit     a coalition party threatening or announcing an exit
#   defection        named MKs voting against / being declared defectors
#   outside_support  Ra'am (or the Joint List) conditioning or pulling support
#   confidence       no-confidence motions -- routine when they fail by ~20
#   budget           the 2027 budget's progress or failure
#   dissolution      Knesset dissolution bills / early-election moves
#   draft_law        the Haredi draft law, UTJ's price for staying
#   street           opposition street pressure, and whether it turns violent
#   polling          polls (counted, not read for direction: they disagree)
#   reinforcement    partners joining, budget milestones, motions defeated
#
# THE PATTERN READ is an ordered state, not a forecast:
#     holding -> strained -> fracturing -> dissolution_track
# and it goes through the platform's two shared rules:
#   * level gate: volume alone reaches L2 ("strained") at most. L3
#     ("fracturing") needs banner-grade support (two outlets or one official
#     source inside 72 hours) in a STRUCTURAL lane -- street protest and polls
#     alone never get there. L4 ("dissolution track") needs the cycle machine
#     to read dissolution, or banner-grade support for a dissolution / budget
#     failure / partner exit.
#   * banner gate: the banner is ON only while that fresh support exists, and
#     names the headline that lit it; it fades when the window passes.
#
# WHAT IS NOT MEASURED. No odds that the government falls, no election date
# guess. The text names the mechanism and the next test, in the general
# reader's terms first.
# ============================================================================

COALITION_DURABILITY_KEY = 'israel:coalition_durability'
DURABILITY_STATES = ['holding', 'strained', 'fracturing', 'dissolution_track']
DURABILITY_LEVEL = {'holding': 1, 'strained': 2, 'fracturing': 3, 'dissolution_track': 4}
DURABILITY_LABELS = {
    'holding': 'Holding',
    'strained': 'Under strain',
    'fracturing': 'Fracture signals',
    'dissolution_track': 'On a path to elections',
}
DURABILITY_COLORS = {'holding': '#10b981', 'strained': '#f59e0b',
                     'fracturing': '#f97316', 'dissolution_track': '#dc2626'}

# Coalition partners and the outside supporter, with Hebrew and Arabic names.
_DUR_PARTNERS = {
    'UTJ': ['united torah judaism', 'utj', 'gafni', 'goldknopf', 'porush', 'יהדות התורה', 'גפני', 'דגל התורה', 'אגודת ישראל'],
    'Yisrael Beytenu': ['yisrael beytenu', 'yisrael beiteinu', 'liberman', 'lieberman', 'ישראל ביתנו', 'ליברמן'],
    'The Democrats': ['the democrats', 'democrats party', 'yair golan', 'הדמוקרטים', 'יאיר גולן'],
    'Yesh Atid': ['yesh atid', 'lapid', 'יש עתיד', 'לפיד'],
    'Yashar': ['yashar', 'ישר!', 'ישר '],
}
_DUR_OUTSIDE = ["ra'am", 'raam', 'mansour abbas', 'joint list', 'רע"ם', 'מנסור עבאס', 'הרשימה המשותפת',
                'القائمة الموحدة', 'منصور عباس', 'القائمة المشتركة']
_DUR_DISSENTERS = ['elyasaf peretz', 'sharon sharabi', 'meir porush', 'eliakim stark', 'tal ohana',
                   'אליאסף פרץ', 'שרון שרעבי', 'מאיר פרוש', 'אליקים סטרק']
_DUR_GOVT_SCOPE = ['eisenkot', 'coalition', 'government', 'knesset', 'איזנקוט', 'קואליציה', 'ממשלה', 'הכנסת',
                   'أيزنكوت', 'ايزنكوت', 'الائتلاف', 'الكنيست', 'الحكومة الاسرائيلية']

DURABILITY_LANES = {
    'partner_exit': {
        'label': 'A coalition party threatens to leave',
        'structural': True, 'pressure': True,
        'actors': [k for v in _DUR_PARTNERS.values() for k in v],
        # Infinitives ("to leave the coalition") are left out on purpose: they
        # are how OTHERS urge a partner to go ("Likud calls on UTJ to leave").
        # Threats and announcements are in the partner's own voice.
        'verbs': ['leaves the coalition', 'quits the coalition', 'threatens to leave', 'threatens to quit',
                  'ultimatum', 'pulls out of the government', 'withdraws from the government',
                  'will not vote for the budget', 'won\'t vote for the budget', 'considering leaving',
                  'מאיימת לפרוש', 'מאיים לפרוש', 'פורשת מהקואליציה', 'אולטימטום', 'עוזבת את הממשלה'],
        'strong': ['leaves the coalition', 'quits the coalition', 'pulls out of the government',
                   'withdraws from the government', 'פורשת מהקואליציה', 'עוזבת את הממשלה'],
    },
    'defection': {
        'label': 'Coalition MKs voting against or defecting',
        'structural': True, 'pressure': True,
        'actors': _DUR_DISSENTERS + ['coalition mk', 'coalition lawmaker', 'ח"כ מהקואליציה'],
        'verbs': ['defect', 'defector', 'voted against', 'vote against', 'rebel', 'crossed the floor',
                  'join likud', 'joins likud', 'declared a defector', 'עריק', 'פורש', 'הצביע נגד', 'מורד'],
        'strong': ['declared a defector', 'joins likud', 'crossed the floor', 'הוכרז כפורש'],
    },
    'outside_support': {
        'label': "Ra'am / Arab parties condition or pull support",
        'structural': True, 'pressure': True,
        'actors': _DUR_OUTSIDE,
        'verbs': ['conditional', 'not an endless', 'withdraw support', 'pull support', 'stop supporting',
                  'will not support', 'won\'t support', 'ultimatum', 'demands', 'freeze support',
                  'vote against the government', 'תמיכה מותנית', 'יפסיק לתמוך', 'יפסיקו לתמוך', 'דרישות',
                  'سحب الدعم', 'دعم مشروط', 'وقف دعم', 'مطالب'],
        'strong': ['withdraw support', 'pull support', 'stop supporting', 'freeze support',
                   'vote against the government', 'יפסיק לתמוך', 'سحب الدعم', 'وقف دعم'],
    },
    'confidence': {
        'label': 'No-confidence motions',
        'structural': True, 'pressure': True,
        'actors': [],
        'verbs': ['no-confidence', 'no confidence', 'constructive no-confidence', 'הצבעת אי אמון',
                  'אי אמון', 'حجب الثقة', 'سحب الثقة'],
        # A motion PASSING or gathering 61 is the strong form; a filed or
        # defeated motion is routine and lands in this lane's weak count.
        'strong': ['motion passes', 'passed a no-confidence', 'loses no-confidence', 'loses a no-confidence',
                   'government falls', 'government has fallen', 'הממשלה נפלה', 'אי האמון התקבלה'],
    },
    'budget': {
        'label': 'The 2027 budget',
        'structural': True, 'pressure': True,
        'actors': [],
        'verbs': ['2027 budget', 'state budget', 'budget vote', 'budget bill', 'budget deadline',
                  'תקציב 2027', 'תקציב המדינה', 'חוק התקציב', 'ميزانية 2027'],
        'strong': ['budget fails', 'budget failed', 'budget vote fails', 'budget defeated', 'fails to pass the budget',
                   'התקציב לא עבר', 'התקציב נפל'],
    },
    'dissolution': {
        'label': 'Knesset dissolution / early elections',
        'structural': True, 'pressure': True,
        'actors': [],
        'verbs': ['dissolution bill', 'dissolve the knesset', 'knesset dissolution', 'early elections',
                  'snap election', 'new elections', 'חוק פיזור', 'פיזור הכנסת', 'בחירות מוקדמות',
                  'حل الكنيست', 'انتخابات مبكرة'],
        'strong': ['dissolution bill passes', 'preliminary reading', 'knesset votes to dissolve',
                   'knesset dissolved', 'elections called', 'election date set', 'הכנסת התפזרה',
                   'חוק הפיזור עבר', 'אושר בקריאה'],
    },
    'draft_law': {
        'label': 'Haredi draft law (UTJ\'s price)',
        'structural': True, 'pressure': True,
        'actors': [],
        'verbs': ['draft law', 'conscription law', 'haredi draft', 'ultra-orthodox draft', 'yeshiva funding',
                  'military service law', 'חוק הגיוס', 'גיוס חרדים', 'תקציבי הישיבות', 'تجنيد الحريديم'],
        'strong': ['utj threatens', 'utj will leave', 'rabbis order', 'gedolim', 'מועצת גדולי התורה',
                   'הוראת הרבנים'],
    },
    'street': {
        'label': 'Opposition street pressure',
        'structural': False, 'pressure': True,
        'actors': [],
        'verbs': ['protest', 'protesters', 'demonstration', 'rally', 'kaplan', 'ayalon', 'riot',
                  'הפגנה', 'מפגינים', 'עצרת', 'קפלן', 'איילון', 'مظاهرة', 'متظاهرين'],
        'strong': ['riot', 'officers injured', 'police officers were hurt', 'officers hurt', 'arrested',
                   'lynch', 'stun grenades', 'water cannon', 'attacked arab', 'hospitalized', 'hospitalised',
                   'לינץ', 'נעצרו', 'שוטרים נפצעו', 'מכת"זית', 'اعتداء', 'اعتقال'],
    },
    'polling': {
        'label': 'Polls',
        'structural': False, 'pressure': False,
        'actors': [],
        'verbs': ['poll', 'survey shows', 'seats in a poll', 'סקר', 'מנדטים', 'استطلاع'],
        'strong': [],
    },
    'reinforcement': {
        'label': 'Things propping the government up',
        'structural': True, 'pressure': False,
        'actors': [],
        'verbs': ['joins the coalition', 'join the coalition', 'joined the coalition', 'coalition agreement signed',
                  'motion defeated', 'motions defeated', 'motion fails', 'motions fail', 'survives no-confidence',
                  'budget approved', 'cabinet approves budget', 'budget passes', 'first reading of the budget',
                  'מצטרפת לקואליציה', 'הצטרף לקואליציה', 'התקציב אושר', 'אי האמון נדחתה'],
        'strong': ['joins the coalition', 'joined the coalition', 'budget passes', 'budget approved',
                   'מצטרפת לקואליציה', 'התקציב אושר'],
    },
}

_DUR_PRESSURE_STRUCTURAL = [k for k, v in DURABILITY_LANES.items() if v['structural'] and v['pressure']]


def _dur_lane_hit(raw, lane):
    """(hit, strong) for one item in one lane."""
    spec = DURABILITY_LANES[lane]
    if spec['actors'] and not _formation_hit(raw, spec['actors']):
        return False, False
    if not _formation_hit(raw, spec['verbs']) and not _formation_hit(raw, spec['strong'] or ['\x00']):
        return False, False
    return True, bool(spec['strong'] and _formation_hit(raw, spec['strong']))


def _read_government():
    """Facts and clocks from the stability module (one source of truth)."""
    try:
        import israel_stability as _ist
        return _ist.build_government_status()
    except Exception as _e:
        print('[Israel Durability] government config unavailable: %s' % str(_e)[:100])
        return {}


def _detect_coalition_durability(articles, cycle=None):
    """Does the sitting coalition hold? See the block comment above."""
    try:
        import banner_gate as _bg
    except Exception:
        _bg = None
    cycle = dict(cycle or _redis_get(ELECTION_CYCLE_KEY_RO) or {})
    state = cycle.get('state', 'unknown')
    gov = _read_government()
    if state not in ('formed', 'coalition_crisis', 'dissolution', 'campaign') or not gov:
        return {'active': False, 'cycle_state': state,
                'headline': 'No sitting government to track yet.',
                'note': 'The coalition-durability lane runs once a government has been sworn in.'}

    scoped = [a for a in (articles or []) if _formation_hit(_formation_blob(a), _DUR_GOVT_SCOPE)]
    lanes = {}
    fh_total = cm_total = 0
    for lane, spec in DURABILITY_LANES.items():
        fh, cm, strong_fh = [], 0, []
        for a in scoped:
            raw = _formation_blob(a)
            hit, strong = _dur_lane_hit(raw, lane)
            if not hit:
                continue
            if _fin_is_commentary(raw, a.get('source', '')):
                cm += 1
                continue
            fh.append(a)
            if strong:
                strong_fh.append(a)
        sup = _bg.support(strong_fh or fh) if _bg else {'on': False, 'reason': 'banner gate unavailable'}
        strong_sup = _bg.support(strong_fh) if (_bg and strong_fh) else {'on': False}
        lanes[lane] = {
            'label': spec['label'],
            'structural': spec['structural'],
            'pressure': spec['pressure'],
            'firsthand': len(fh),
            'strong_firsthand': len(strong_fh),
            'commentary': cm,
            'fresh_support': bool(sup.get('on')),
            'strong_support': bool(strong_sup.get('on')),
            'support_reason': sup.get('reason', ''),
            'lead_title': sup.get('lead_title', ''),
            'lead_url': sup.get('lead_url', ''),
            'lead_outlet': sup.get('lead_outlet', ''),
            'examples': [{'title': (x.get('title') or '')[:140], 'url': x.get('url', ''),
                          'published': x.get('published', '')} for x in (strong_fh or fh)[:3]],
        }
        fh_total += len(fh)
        cm_total += cm

    # ── Budget clock (fact, not keywords) ──
    b = gov.get('budget') or {}
    days_to_pass = b.get('days_to_pass')
    budget_passed = lanes['reinforcement']['strong_support'] and any(
        'budget' in (e.get('title') or '').lower() or 'תקציב' in (e.get('title') or '')
        for e in lanes['reinforcement']['examples'])
    budget_close = (days_to_pass is not None and 0 <= days_to_pass <= 30 and not budget_passed)
    budget_missed = (days_to_pass is not None and days_to_pass < 0 and not budget_passed)

    # ── Pattern read, through the level gate ──
    active_struct = [l for l in _DUR_PRESSURE_STRUCTURAL
                     if lanes[l]['firsthand'] and not (l == 'confidence' and not lanes[l]['strong_firsthand'])]
    # Routine no-confidence motions (filed, debated, defeated) are friction,
    # not fracture: they count only in their strong form.
    street_violent = lanes['street']['strong_firsthand'] > 0
    # A partner's own threat to leave, carried by two outlets, is enough. The
    # other lanes need their STRONG form carried that way (Ra'am pulling
    # support, an MK declared a defector, rabbis ordering UTJ out).
    supported_struct = [l for l in _DUR_PRESSURE_STRUCTURAL if lanes[l]['strong_support']
                        or (l == 'partner_exit' and lanes[l]['fresh_support'])]
    terminal_lanes = [l for l in ('dissolution', 'budget', 'partner_exit', 'confidence')
                      if lanes[l]['strong_support']]

    raw_state = 'holding'
    reasons = []
    if active_struct or street_violent or budget_close:
        raw_state = 'strained'
    if len(active_struct) >= 2 or supported_struct:
        raw_state = 'fracturing'
    if terminal_lanes or state in ('dissolution', 'campaign') or budget_missed:
        raw_state = 'dissolution_track'

    # Level gate: volume alone stops at strained.
    pattern = raw_state
    if pattern == 'dissolution_track' and not (terminal_lanes or state in ('dissolution', 'campaign') or budget_missed):
        pattern = 'fracturing'
    if pattern == 'fracturing' and not supported_struct:
        pattern = 'strained'
        reasons.append('Several pressure lanes have firsthand coverage, but none is carried by two outlets '
                       'or an official source in the last 72 hours, so the read stops at "under strain".')
    if state == 'coalition_crisis' and DURABILITY_STATES.index(pattern) < 1:
        pattern = 'strained'

    level = DURABILITY_LEVEL[pattern]
    banner_on = pattern in ('fracturing', 'dissolution_track') and bool(
        supported_struct or terminal_lanes or state in ('dissolution', 'campaign') or budget_missed)
    lead_lane = next((l for l in ('dissolution', 'budget', 'partner_exit', 'confidence', 'outside_support',
                                  'defection', 'draft_law') if l in (terminal_lanes or supported_struct)), None)
    banner = None
    if banner_on:
        lead = lanes.get(lead_lane, {}) if lead_lane else {}
        banner = {
            'title': 'Israel: ' + DURABILITY_LABELS[pattern].lower(),
            'text': (lead.get('lead_title') or cycle.get('note') or '')[:220],
            'outlet': lead.get('lead_outlet', ''), 'url': lead.get('lead_url', ''),
            'reason': lead.get('support_reason', 'Election-cycle machine reads dissolution.'),
            'color': DURABILITY_COLORS[pattern],
        }

    ctx = {'pattern': pattern, 'lanes': lanes, 'gov': gov, 'cycle': cycle, 'state': state,
           'budget_close': budget_close, 'budget_missed': budget_missed, 'days_to_pass': days_to_pass,
           'street_violent': street_violent}

    out = {
        'active': True,
        'block_version': '1.0.0',
        'scored': False,
        'cycle_state': state,
        'pattern': pattern,
        'pattern_raw': raw_state,
        'pattern_label': DURABILITY_LABELS[pattern],
        'pattern_color': DURABILITY_COLORS[pattern],
        'level': level,
        'level_gate_note': ' '.join(reasons) or ('Volume alone can only reach "under strain" (L2). '
                                                 'Higher reads need two outlets or an official source within 72 hours.'),
        'state_ladder': DURABILITY_STATES,
        'state_labels': DURABILITY_LABELS,
        'banner_on': banner_on,
        'banner': banner,
        'topline': _dur_topline(ctx),
        'why_it_matters': {
            'israel': _pick_fragments(ctx, DUR_SO_WHAT_ISRAEL),
            'region': _pick_fragments(ctx, DUR_SO_WHAT_REGION),
            'us': _pick_fragments(ctx, DUR_SO_WHAT_US),
        },
        'unasked': _pick_fragments(ctx, DUR_UNASKED),
        'watch_list': _pick_fragments(ctx, DUR_WATCH)[:6],
        'lanes': lanes,
        'lane_order': ['partner_exit', 'outside_support', 'defection', 'draft_law', 'budget',
                       'confidence', 'dissolution', 'street', 'polling', 'reinforcement'],
        'government': {k: gov.get(k) for k in ('number', 'pm', 'sworn_in', 'days_in_office', 'coalition_seats',
                                               'outside_support_seats', 'with_outside_support', 'majority',
                                               'effective_note', 'budget_line', 'confidence_vote', 'reviewed',
                                               'review_due')},
        'budget': b,
        'corpus': {'in_scope': len(scoped), 'firsthand': fh_total, 'commentary': cm_total},
        'doctrine_note': ('Ordered pattern states describe what the reporting shows about the coalition, not odds '
                          'that it falls. Seats and the budget deadline are facts from the government table; '
                          'everything else is read from this scan.'),
        'updated': datetime.now(timezone.utc).isoformat(),
    }
    try:
        _summary = {k: out[k] for k in ('active', 'pattern', 'pattern_label', 'level', 'banner_on', 'topline',
                                        'cycle_state', 'updated')}
        _summary['days_to_budget_deadline'] = days_to_pass
        _summary['lanes_active'] = [l for l in out['lane_order'] if lanes[l]['firsthand']]
        _redis_set(COALITION_DURABILITY_KEY, _summary, ttl=3 * 24 * 3600)
    except Exception as _e:
        print('[Israel Durability] summary write failed: %s' % str(_e)[:100])
    return out


def _dur_topline(ctx):
    """General reader first: one or two plain sentences."""
    g, L, p = ctx['gov'], ctx['lanes'], ctx['pattern']
    seats = g.get('coalition_seats')
    out_s = g.get('outside_support_seats')
    days = g.get('days_in_office')
    lead = {
        'holding': "Israel's new government is holding for now",
        'strained': "Israel's new government is under strain",
        'fracturing': "Israel's new government is showing fracture signals",
        'dissolution_track': 'Israel looks headed toward early elections',
    }[p]
    why = []
    if p == 'dissolution_track' and ctx['state'] in ('dissolution', 'campaign'):
        why.append('the Knesset has moved to dissolve itself')
    if L['partner_exit']['firsthand']:
        why.append('a coalition party is reported threatening to leave')
    if L['outside_support']['firsthand']:
        why.append("Ra'am, whose votes it needs from outside, is putting conditions on its support")
    if L['defection']['firsthand']:
        why.append('some of its own MKs are voting against it')
    if L['draft_law']['firsthand']:
        why.append('the Haredi draft law is testing its ultra-Orthodox partner')
    if ctx['street_violent']:
        why.append("Netanyahu's street protests have turned violent")
    if ctx['budget_close']:
        why.append('the budget deadline is %d days away' % ctx['days_to_pass'])
    # Every lane that can light this state names itself. Before Jan 2 2027 these had no
    # words, so the page said "under strain: ." with no reason.
    if L['dissolution']['firsthand'] and ctx['state'] not in ('dissolution', 'campaign'):
        why.append('news reports speak of early elections or of a vote to dissolve the Knesset')
    if L['budget']['firsthand'] and not ctx['budget_close']:
        why.append('the 2027 budget is in dispute' if L['budget']['strong_firsthand']
                   else 'the 2027 budget still has to pass')
    if L['confidence']['strong_firsthand']:
        why.append('a no-confidence motion is in the news')
    if ctx['budget_missed']:
        why.append('the budget deadline has passed')
    if not why and ctx['state'] == 'coalition_crisis':
        why.append('the coalition is in an open dispute')
    if not why and p == 'holding':
        why.append('no partner is reported walking out, and opposition motions to topple it are failing')
    s = lead + (': ' + '; '.join(why[:3]) if why else '') + '.'
    s += (' It is a minority government: %s seats, short of the 61 needed, or %s with Ra\'am voting from '
          'outside. Day %s in office.' % (seats, (seats or 0) + (out_s or 0), days))
    return s


# Why it matters -- (condition, text) fragments, three altitudes.
DUR_SO_WHAT_ISRAEL = [
    (lambda c: True,
     lambda c: ('A minority government lives vote to vote. Every law, and every confidence vote, needs Ra\'am\'s '
                'outside votes or the Joint List to abstain, so any one of four small groups can stall it.')),
    (lambda c: (c['days_to_pass'] or 999) >= 0,
     lambda c: (c['gov'].get('budget_line') or '') + ' The budget is the one vote it cannot lose.'),
    (lambda c: c['lanes']['street']['firsthand'] > 0,
     lambda c: ('Street pressure is the opposition\'s main tool while it lacks 61 votes in the Knesset. It cannot '
                'remove the government by itself, but violence (including attacks on Arab citizens) raises the '
                'cost for Ra\'am of being seen to prop the government up, and for the government of policing it.')),
    (lambda c: c['lanes']['draft_law']['firsthand'] > 0,
     lambda c: ('The draft law is the seam inside the coalition: secular partners campaigned on drafting the '
                'ultra-Orthodox, and UTJ joined on terms that protect yeshiva students.')),
]
DUR_SO_WHAT_REGION = [
    (lambda c: True,
     lambda c: ('Lebanon, Gaza and Iran counterparts can read the same budget clock. A government that may face '
                'elections by summer has less room to make concessions that need a Knesset vote, and its '
                'counterparts have a reason to wait it out. This is a structural pattern, not a statement of '
                'anyone\'s intent.')),
    (lambda c: c['pattern'] in ('fracturing', 'dissolution_track'),
     lambda c: ('If the coalition fractures, Israel returns to a caretaker period. On this platform that turns the '
                'decision freeze back on: stalls in the Lebanon and Gaza frameworks would then read as parked, '
                'not failing.')),
]
DUR_SO_WHAT_US = [
    (lambda c: True,
     lambda c: ('Washington is now dealing with a new prime minister whose survival depends on an Arab party\'s '
                'votes. Any US ask that needs Knesset approval (aid terms, a Gaza or Syria framework) runs '
                'through that arithmetic.')),
]
DUR_UNASKED = [
    (lambda c: True,
     lambda c: ('What would early elections look like? If the budget fails by May 9, the Knesset is deemed '
                'dissolved on May 10 and elections follow, usually about three months later; the government '
                'stays on as caretaker until a new one is sworn in.')),
    (lambda c: True,
     lambda c: ('Can Netanyahu bring it down sooner? Only with 61 votes for a named alternative government '
                '(a constructive no-confidence vote) or a dissolution bill that passes. His bloc won 53 seats '
                'in October; the first motions on Dec 21 drew 40 and 41 votes.')),
    (lambda c: True,
     lambda c: ('Why does Ra\'am matter so much? Its 8 votes are the difference between 54 and 62. Ra\'am says '
                'its support is conditional and that it wants to join the coalition; a Ra\'am exit would leave '
                'the government unable to pass anything that the opposition and the Joint List oppose.')),
]
DUR_WATCH = [
    (lambda c: True, lambda c: 'The vote count on the next no-confidence motion: a gap shrinking from about 20 votes is the early warning.'),
    (lambda c: True, lambda c: "Ra'am statements on joining, or conditioning, its support."),
    (lambda c: True, lambda c: 'UTJ and its rabbis on the draft law; Porush and Stark voted against the government on day one.'),
    (lambda c: True, lambda c: ('The 2027 budget tabled by %s (%s days).'
                                % ((c['gov'].get('budget') or {}).get('table_by_label', '?'),
                                   (c['gov'].get('budget') or {}).get('days_to_table', '?')))),
    (lambda c: True, lambda c: 'Saturday protest size and violence, and whether Likud lawmakers break with the street tactic.'),
    (lambda c: True, lambda c: 'Polls: they disagree sharply (one gives the Netanyahu bloc plus UTJ 63 seats, another 57), so watch the trend across pollsters, not one poll.'),
]


# Dec 24 2026 (the Iraq/Oman rule, PR #73): what puts a story on Israel at L3
# or higher on the article vectors. A trigger phrase at L3+ counts only when
# the HEADLINE (without the publisher's name) names Israel, an Israeli place,
# Gaza or the West Bank, or Israel's own leaders and forces. "Iran launches
# missiles" at a US base, or Hezbollah firing at the Lebanese army, carry the
# same phrases. The inbound fingerprints (Iran, Lebanon, Yemen trackers) and
# the Pikud HaOref alerts are untouched: they are the war path to L3+.
ISRAEL_HEADLINE_ANCHORS = [
    'israel', 'israeli', 'idf', 'iaf', 'netanyahu', 'eisenkot', 'israel katz', 'zamir',
    'smotrich', 'ben gvir', 'ben-gvir', 'mossad', 'shin bet', 'knesset',
    'tel aviv', 'jerusalem', 'haifa', 'eilat', 'dimona', 'negev', 'galilee', 'golan',
    'kiryat shmona', 'metula', 'nahariya', 'ashkelon', 'ashdod', 'sderot', 'beersheba',
    'gaza', 'gazan', 'rafah', 'khan younis', 'west bank', 'jenin', 'nablus', 'tulkarm',
    'hebron', 'ramallah', 'settler', 'settlement', 'hamas', 'islamic jihad', 'iron dome',
    'tzeva adom', 'pikud haoref', 'home front command', 'northern command',
    'ישראל', 'צה"ל', 'צהל', 'נתניהו', 'איזנקוט', 'עזה', 'יהודה ושומרון', 'הגדה',
    'תל אביב', 'ירושלים', 'חיפה', 'אילת', 'הצפון', 'חמאס', 'חיזבאללה',
    'إسرائيل', 'اسرائيل', 'الإسرائيلي', 'الاحتلال', 'غزة', 'الضفة', 'جنين', 'نابلس',
    'تل أبيب', 'القدس', 'حيفا', 'إيلات', 'حماس', 'نتنياهو',
]


def _israel_trigger(kw, level, text, head, head_israel):
    """Does trigger phrase `kw` at `level` fire on this story? Below L3, as
    before. L3+: the headline must name Israel (head_israel), and a
    force-movement phrase in a peace / monitoring / verification story (the
    Lebanon verifier mission, UNIFIL's successor) does not count. L4+: the
    headline itself must also carry the phrase (the Iraq rule)."""
    if not _ER.phrase_in(kw, text):
        return False
    if level >= 3 and not head_israel:
        return False
    if level >= 3 and _PM.blocks(kw, text):
        return False
    if level >= 4 and not _ER.phrase_in(kw, head):
        return False
    return True


# Dec 24 2026 (the user's rhetoric rule: acts aimed at the country, and the
# country's own acts, are its news). Two ACTS the phrase lists missed, read
# from the HEADLINE without the publisher's name, words in any order:
#   * Israel's own strikes in Lebanon ("Israeli strikes hit Kfar Tebnit",
#     "IDF says it struck Hezbollah sites in east Lebanon") -- an act, so
#     strike posture L3 (the phrase list rated an executed strike L2, below
#     "IDF warns" at L3). Two outlets are still needed for L3.
#   * Houthi missiles or drones fired at Israel ("Israel intercepts missile
#     launched from Yemen") -- an act aimed at Israel, ballistic L4, which
#     feeds Israel's own inbound level. Two outlets are still needed.
# Talk ("Israel warns it will strike", "Houthis threaten Israel") never fires
# either; a Houthi claim with no interception, siren or impact does not either.
_IL_ACTOR_RX = re.compile(r"(?<![a-z0-9])(?:israel|israeli|israelis|idf|iaf)(?![a-z0-9])")
_IL_STRIKE_RX = re.compile(r"(?<![a-z0-9])(?:strikes?|struck|air ?strikes?|drone strikes?|bomb(?:s|ed|ing)?|"
                           r"pound(?:s|ed|ing)?|hits?|raids?|shell(?:s|ed|ing)?)(?![a-z0-9])")
_LEBANON_TARGET_RX = re.compile(r"(?<![a-z0-9])(?:lebanon|lebanese|hezbollah|hizballah|hizbullah|nabatieh|tyre|"
                                r"sidon|bekaa|baalbek|dahiyeh|dahieh|litani|bint jbeil|marjayoun|khiam|"
                                r"kfar tebnit|qantara|jezzine|radwan)(?![a-z0-9])")
_IL_PASSIVE_RX = re.compile(r"(?<![a-z0-9])(?:hit|struck|attacked|targeted) by(?![a-z0-9])")
_YEMEN_RX = re.compile(r"(?<![a-z0-9])(?:yemen|yemeni|houthis?|ansar ?allah|ansarullah)(?![a-z0-9])")
_PROJECTILE_RX = re.compile(r"(?<![a-z0-9])(?:missiles?|drones?|projectiles?|rockets?|uavs?)(?![a-z0-9])")
_IL_TARGET_RX = re.compile(r"(?<![a-z0-9])(?:israel|israeli|idf|eilat|tel aviv|ben gurion|jerusalem|negev|"
                           r"haifa|sirens?)(?![a-z0-9])")
_FIRE_ACT_RX = re.compile(r"(?<![a-z0-9])(?:fired|fires|launch(?:ed|es)?|intercept(?:s|ed|ion)?|downs|downed|"
                          r"shot down|shoots down|hits?|struck|impact|lands?|landed|sirens?)(?![a-z0-9])")
_FIRE_SEEN_RX = re.compile(r"(?<![a-z0-9])(?:intercept\w*|sirens?|impact|shot down|shoots down|downed|downs|"
                           r"struck|landed|lands|fragments?|shrapnel|launched from yemen|fired from yemen)(?![a-z0-9])")
_WORDS_ONLY_RX = re.compile(r"(?<![a-z0-9])(?:threat\w*|warns?|warning|will|would|could|may|might|vows?|plans?|"
                            r"weighs?|consider\w*|readies|preparing|prepares|if|ready to)(?![a-z0-9])")
_CLAIM_RX = re.compile(r"(?<![a-z0-9])(?:claims?|claimed|says? (?:it|they) (?:fired|targeted|launched))(?![a-z0-9])")


def _israel_lebanon_strike(head):
    """Israel's own strike in Lebanon, read from the headline (an act)."""
    if not head or _WORDS_ONLY_RX.search(head) or _IL_PASSIVE_RX.search(head):
        return False
    a, v = _IL_ACTOR_RX.search(head), _IL_STRIKE_RX.search(head)
    return bool(a and v and a.start() < v.start() and _LEBANON_TARGET_RX.search(head))


def _yemen_fire_at_israel(head):
    """Houthi missiles or drones fired at Israel, read from the headline (an act)."""
    if not head or _WORDS_ONLY_RX.search(head):
        return False
    if not (_YEMEN_RX.search(head) and _PROJECTILE_RX.search(head) and _IL_TARGET_RX.search(head)
            and _FIRE_ACT_RX.search(head)):
        return False
    if _CLAIM_RX.search(head) and not _FIRE_SEEN_RX.search(head):
        return False                     # a Houthi claim, with nothing seen in Israel
    return True


def classify_articles(articles):
    actor_results = {
        actor_id: {
            'name': info['name'], 'flag': info['flag'],
            'icon': info['icon'], 'color': info['color'],
            'role': info['role'],
            'statement_count': 0,
            'strike_posture_score': 0,
            'annexation_score': 0,
            'ballistic_score': 0,
            'northern_score': 0,
            'asymmetric_score': 0,
            'max_level': 0,
            'top_articles': [],
            'silence_alert': False,
            'specificity_scores': [],
            'greenlight_signals': [],
            'brake_signals': [],
        }
        for actor_id, info in ACTORS.items()
    }

    theatre_summary = {
        'strike_posture_max': 0,
        'annexation_max': 0,
        'ballistic_max': 0,
        'northern_max': 0,
        'asymmetric_max': 0,
        'total_articles': len(articles),
        'coordination_signals': [],
        'all_specificity_scores': [],
    }

    # Dec 24 2026, the shared evidence rule: (actor or 'theatre', vector) ->
    # {outlet: highest level that outlet carried}. L3+ needs two outlets.
    vector_outlets = {}

    def _carried(owner, vector, level, outlet):
        seen = vector_outlets.setdefault((owner, vector), {})
        seen[outlet] = max(seen.get(outlet, 0), level)

    for article in articles:
        # Dec 24 2026: the headline without the publisher's name, plus the
        # description, so "... - Times of Israel" never puts a story on Israel.
        text = _ER.match_text(article).lower()
        head = _ER.headline_of(article).lower()
        head_israel = any(_ER.phrase_in(k, head) for k in ISRAEL_HEADLINE_ANCHORS)
        outlet = _ER.outlet_of(article)
        pub_date = article.get('published', '')
        # Dec 24 2026: the 7-day window (_ER.fresh in the fetch) replaces the
        # 45-day fade; a story inside the window scores at full strength.
        _rec_w = 1.0

        spec_score = _score_specificity(text)
        if spec_score > 0:
            theatre_summary['all_specificity_scores'].append(spec_score)

        is_reporting = any(_ER.phrase_in(p, text) for p in REPORTING_LANGUAGE)
        is_greenlight = any(_ER.phrase_in(p, text) for p in US_GREENLIGHT_PATTERNS)
        is_brake = any(_ER.phrase_in(p, text) for p in US_BRAKE_PATTERNS)

        # Dec 24 2026: the two acts above. They count as Israel's own news
        # whether or not an actor keyword matched; the two-outlet hold below
        # keeps a single outlet at L2.
        if _israel_lebanon_strike(head):
            theatre_summary['strike_posture_max'] = max(theatre_summary['strike_posture_max'], 3)
            actor_results['idf_military']['strike_posture_score'] = max(
                actor_results['idf_military']['strike_posture_score'], 3)
            _carried('theatre', 'strike_posture_max', 3, outlet)
            _carried('idf_military', 'strike_posture_score', 3, outlet)
        if _yemen_fire_at_israel(head):
            theatre_summary['ballistic_max'] = max(theatre_summary['ballistic_max'], 4)
            actor_results['houthi_threat']['ballistic_score'] = max(
                actor_results['houthi_threat']['ballistic_score'], 4)
            _carried('theatre', 'ballistic_max', 4, outlet)
            _carried('houthi_threat', 'ballistic_score', 4, outlet)

        # Multi-actor matching
        matched = []
        for actor_id in ACTORS:
            for kw in ACTOR_KEYWORDS.get(actor_id, []):
                if _ER.phrase_in(kw.lower(), text):
                    matched.append(actor_id)
                    break

        if not matched:
            continue

        for actor_id in matched:
            ar = actor_results[actor_id]
            ar['statement_count'] += 1
            if spec_score > 0:
                ar['specificity_scores'].append(spec_score)
            if is_greenlight:
                ar['greenlight_signals'].append(article.get('title', '')[:80])
            if is_brake:
                ar['brake_signals'].append(article.get('title', '')[:80])

            if len(ar['top_articles']) < 5:
                ar['top_articles'].append({
                    'title': article.get('title', '')[:120],
                    'url': article.get('url', ''),
                    'source': article.get('source', ''),
                    'published': pub_date,
                    'specificity_score': spec_score,
                })

            is_reporting_ctx = is_reporting and actor_id in REPORTING_ACTORS

            for level in range(5, 0, -1):
                # Outbound: Strike Posture
                for kw in STRIKE_POSTURE_TRIGGERS.get(level, []):
                    if _israel_trigger(kw, level, text, head, head_israel):
                        eff = 2 if is_reporting_ctx and level >= 3 else level
                        eff = _decay_level(eff, _rec_w)
                        _dl = _decay_level(level, _rec_w)
                        if eff > ar['strike_posture_score']:
                            ar['strike_posture_score'] = eff
                        if _dl > theatre_summary['strike_posture_max']:
                            theatre_summary['strike_posture_max'] = _dl
                        _carried(actor_id, 'strike_posture_score', eff, outlet)
                        _carried('theatre', 'strike_posture_max', _dl, outlet)
                        break

                # Outbound: Annexation
                for kw in ANNEXATION_TRIGGERS.get(level, []):
                    if _israel_trigger(kw, level, text, head, head_israel):
                        eff = 2 if is_reporting_ctx and level >= 3 else level
                        eff = _decay_level(eff, _rec_w)
                        _dl = _decay_level(level, _rec_w)
                        if eff > ar['annexation_score']:
                            ar['annexation_score'] = eff
                        if _dl > theatre_summary['annexation_max']:
                            theatre_summary['annexation_max'] = _dl
                        _carried(actor_id, 'annexation_score', eff, outlet)
                        _carried('theatre', 'annexation_max', _dl, outlet)
                        break

                # Inbound: Ballistic
                for kw in BALLISTIC_TRIGGERS.get(level, []):
                    if _israel_trigger(kw, level, text, head, head_israel):
                        _dl = _decay_level(level, _rec_w)
                        if _dl > ar['ballistic_score']:
                            ar['ballistic_score'] = _dl
                        if _dl > theatre_summary['ballistic_max']:
                            theatre_summary['ballistic_max'] = _dl
                        _carried(actor_id, 'ballistic_score', _dl, outlet)
                        _carried('theatre', 'ballistic_max', _dl, outlet)
                        break

                # Inbound: Northern Front
                for kw in NORTHERN_FRONT_TRIGGERS.get(level, []):
                    if _israel_trigger(kw, level, text, head, head_israel):
                        _dl = _decay_level(level, _rec_w)
                        if _dl > ar['northern_score']:
                            ar['northern_score'] = _dl
                        if _dl > theatre_summary['northern_max']:
                            theatre_summary['northern_max'] = _dl
                        _carried(actor_id, 'northern_score', _dl, outlet)
                        _carried('theatre', 'northern_max', _dl, outlet)
                        break

                # Inbound: Asymmetric
                for kw in ASYMMETRIC_TRIGGERS.get(level, []):
                    if _israel_trigger(kw, level, text, head, head_israel):
                        _dl = _decay_level(level, _rec_w)
                        if _dl > ar['asymmetric_score']:
                            ar['asymmetric_score'] = _dl
                        if _dl > theatre_summary['asymmetric_max']:
                            theatre_summary['asymmetric_max'] = _dl
                        _carried(actor_id, 'asymmetric_score', _dl, outlet)
                        _carried('theatre', 'asymmetric_max', _dl, outlet)
                        break

        # Coordination signals
        if is_greenlight:
            theatre_summary['coordination_signals'].append({
                'type': 'greenlight',
                'message': 'US coordination greenlight signal detected',
                'article': article.get('title', '')[:100],
                'published': pub_date,
            })
        if is_brake:
            theatre_summary['coordination_signals'].append({
                'type': 'brake',
                'message': 'US/EU brake/pressure signal detected',
                'article': article.get('title', '')[:100],
                'published': pub_date,
            })

        # HTS-style: annexation bloc + IDF coordinated language
        if 'annexation_bloc' in matched and 'idf_military' in matched:
            theatre_summary['coordination_signals'].append({
                'type': 'political_military_sync',
                'message': 'Annexation rhetoric coincides with IDF operation language',
                'article': article.get('title', '')[:100],
                'published': pub_date,
            })

    # Dec 24 2026, the shared evidence rule: an article vector reaches L3 or
    # higher only when two different outlets carry it at that level; one
    # outlet stops at L2.
    for (owner, vector), by_outlet in vector_outlets.items():
        held = _ER.corroborated_level(by_outlet)
        if owner == 'theatre':
            theatre_summary[vector] = min(theatre_summary[vector], held)
        else:
            actor_results[owner][vector] = min(actor_results[owner][vector], held)

    # Finalize actors
    for actor_id, ar in actor_results.items():
        ar['max_level'] = max(
            ar['strike_posture_score'], ar['annexation_score'],
            ar['ballistic_score'], ar['northern_score'], ar['asymmetric_score']
        )
        ar['escalation_level'] = ar['max_level']
        ar['escalation_label'] = ESCALATION_LEVELS.get(ar['max_level'], {}).get('label', 'Baseline')
        ar['escalation_color'] = ESCALATION_LEVELS.get(ar['max_level'], {}).get('color', '#6b7280')

        baseline = ACTORS[actor_id].get('baseline_statements_per_week', 3)
        ar['silence_alert'] = ar['statement_count'] == 0 and baseline * (3/7) >= 2

        specs = ar.pop('specificity_scores', [])
        ar['specificity_score'] = round(sum(specs) / len(specs), 1) if specs else 0

    return actor_results, theatre_summary


# ============================================
# SCORING — TWO DASHBOARDS
# ============================================
def _israel_ladder_cap(alert_counts, inbound_fp, theatre_summary, iran_war=None):
    """v1.4.0 (Nov 11 2026): Israel's own ladder on top of the composite.

    Keyword composites and fingerprints kept Israel at L5 long after the war
    phase ended. L5 now needs one of:
      * Iran firing at Israel: 5+ ballistic alerts in 24h while Iran's own
        tracker reads L4+, or 10+ ballistic alerts on their own
      * Iran firing missiles at Israel, on two outlets or on one outlet and the
        Israeli army's own statement (israel_iran_war.py, Jan 1 2027)
      * all-out barrage: 150+ alerts in 24h
      * Intifada-like SUSTAINED unrest: Hamas / West Bank at L4+ now AND in
        most scans across at least the last 48 hours
    Otherwise the theatre caps at L4. Returns (cap, reason)."""
    if (iran_war or {}).get('floor') == 5:
        return 5, iran_war['reason']
    ballistic = alert_counts.get('ballistic', 0) or 0
    total = alert_counts.get('total', 0) or 0
    iran_lv = inbound_fp.get('iran_level', 0) or 0
    if ballistic >= 10 or (ballistic >= 5 and iran_lv >= 4):
        return 5, 'Iran-scale ballistic fire: %d ballistic alerts in 24h' % ballistic
    if total >= 150:
        return 5, 'barrage-scale alerts: %d in 24h' % total
    asym = theatre_summary.get('asymmetric_max', 0) or 0
    if asym >= 4 and UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
        try:
            raw = requests.get(f"{UPSTASH_REDIS_URL}/lrange/{HISTORY_KEY}/0/40",
                               headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                               timeout=5).json().get('result', [])
            now = datetime.now(timezone.utc)
            pts = []
            for item in raw:
                try:
                    e = json.loads(item)
                    t = datetime.fromisoformat(str(e.get('ts') or e.get('timestamp') or '').replace('Z', '+00:00'))
                    if 'asym' in e and (now - t).total_seconds() <= 72 * 3600:
                        pts.append((t, e['asym']))
                except Exception:
                    continue
            hot = [t for t, a in pts if a >= 4]
            if pts and len(hot) >= 0.7 * len(pts) and hot and (now - min(hot)).total_seconds() >= 48 * 3600:
                return 5, 'sustained unrest: Hamas / West Bank at L4+ across 48h+'
        except Exception as e:
            print(f"[Israel Rhetoric] ladder history read failed (non-fatal): {e}")
    return 4, ('capped at L4: no Iran-scale fire, barrage or sustained unrest '
               '(the Israel ladder reserves L5 for those)')


def _calculate_scores(theatre_summary, inbound_from_fingerprints,
                      alert_counts, actor_results):
    """
    Compute inbound and outbound dashboard scores separately.
    Inbound: reads fingerprints + alerts as PRIMARY input
    Outbound: reads article scanning as primary input
    """
    # ── INBOUND SCORE ──
    # Fingerprints are the primary source — trust the specialist trackers
    tci = inbound_from_fingerprints.get('threat_convergence_index', 0)
    iran_lv    = inbound_from_fingerprints.get('iran_level', 0)
    lebanon_lv = inbound_from_fingerprints.get('lebanon_level', 0)
    yemen_lv   = inbound_from_fingerprints.get('yemen_level', 0)
    alert_lv   = _score_inbound_from_alerts(alert_counts)

    # Weight: Iran (25%) + Lebanon (25%) + Yemen (15%) + TCI (20%) + Alerts (15%)
    inbound_weighted = (
        iran_lv * 0.25 +
        lebanon_lv * 0.25 +
        yemen_lv * 0.15 +
        tci * 0.20 +
        alert_lv * 0.15
    )
    # Also factor in article-detected ballistic/northern signals
    ballistic_art = theatre_summary['ballistic_max']
    northern_art  = theatre_summary['northern_max']
    asymmetric_art = theatre_summary['asymmetric_max']
    inbound_weighted += (ballistic_art * 0.10 + northern_art * 0.08 + asymmetric_art * 0.05)

    inbound_score = min(100, int((inbound_weighted / 5) * 80 +
                                  min(alert_counts.get('total', 0), 50) * 0.3))

    # ── v1.1: Apply cross-theater diplomatic modifier ──
    # When Iran/Lebanon/Yemen are in active diplomatic tracks, inbound pressure
    # on Israel is reduced. Floor at 0 — we never go negative.
    inbound_diplomatic_modifier = inbound_from_fingerprints.get('inbound_diplomatic_modifier', 0)
    inbound_score = max(0, inbound_score + inbound_diplomatic_modifier)

    # Dec 24 2026 (the user's rule, SCORING_NOTES.md): a neighbor's LEVEL no
    # longer lifts Israel. Yemen at L5 is Yemen's news, not Israel's. Israel's
    # inbound level comes from what is aimed at Israel itself: sirens and alerts,
    # missiles fired at it, the northern front, attacks in Gaza and the West Bank.
    # Threats aimed at Israel are read by rhetoric_pattern (a pattern lifts to L3
    # at most, after the level gate). The neighbor levels above stay as context:
    # the per-source fields, the convergence index and the weighted score.
    inbound_max = max(alert_lv, ballistic_art, northern_art, asymmetric_art)

    # ── OUTBOUND SCORE ──
    strike = theatre_summary['strike_posture_max']
    annex  = theatre_summary['annexation_max']
    asymm  = theatre_summary['asymmetric_max']  # Hamas/West Bank

    # Greenlight signals boost outbound
    greenlight_count = sum(
        len(ar.get('greenlight_signals', []))
        for ar in actor_results.values()
    )
    brake_count = sum(
        len(ar.get('brake_signals', []))
        for ar in actor_results.values()
    )

    outbound_weighted = (strike * 0.45 + annex * 0.35 + asymm * 0.20)
    outbound_score = min(100, int((outbound_weighted / 5) * 75))
    outbound_score += min(greenlight_count * 5, 20)  # Greenlight boost
    outbound_score -= min(brake_count * 3, 12)         # Brake drag
    outbound_score = max(0, min(100, outbound_score))
    outbound_max = max(strike, annex)

    # ── OVERALL THEATRE SCORE ──
    # Higher of inbound/outbound, with coordination bonus
    coord_count = len(theatre_summary['coordination_signals'])
    theatre_score = max(inbound_score, outbound_score)
    theatre_score += min(coord_count * 3, 12)
    theatre_score = min(100, theatre_score)

    overall_max = max(inbound_max, outbound_max)

    return {
        'inbound_score': inbound_score,
        'inbound_max_level': inbound_max,
        'outbound_score': outbound_score,
        'outbound_max_level': outbound_max,
        'theatre_score': theatre_score,
        'overall_max': overall_max,
        'greenlight_count': greenlight_count,
        'brake_count': brake_count,
    }


# ============================================
# MAIN SCAN
# ============================================
def run_israel_rhetoric_scan(days=3):
    """
    Full Israel rhetoric scan — dual dashboard architecture.
    Reads cross-theater fingerprints + Pikud HaOref alerts as primary inbound input.
    """
    print(f"\n[Israel Rhetoric] ═══ Starting dual-dashboard scan v1.2 (days={days}) ═══")
    start = datetime.now(timezone.utc)

    # Step 1: Read inbound threat from cross-theater fingerprints
    print("[Israel Rhetoric] 🎯 Reading cross-theater inbound threat picture...")
    inbound_fp = _compute_inbound_threat_from_fingerprints()

    # Step 2: Fetch articles + Telegram (Telegram also used for alert parsing)
    articles, tg_messages = fetch_rhetoric_articles(days)
    # US spoke (Dec 24 2026): reads the articles above, no fetch of its own.
    try:
        import us_spoke_countries
        us_spoke_countries.run('israel', articles)
    except Exception as _us_err:
        print(f"[US spokes] israel skipped: {str(_us_err)[:80]}")

    # Step 3: Fetch Pikud HaOref alerts (3-layer)
    print("[Israel Rhetoric] 🚨 Fetching Pikud HaOref alerts...")
    alert_counts = fetch_pikud_haoref_alerts(
        telegram_messages=tg_messages, hours_back=24
    )

    # Step 4: Classify articles
    actor_results, theatre_summary = classify_articles(articles)

    # Step 5: Compute scores
    scores = _calculate_scores(theatre_summary, inbound_fp, alert_counts, actor_results)

    # Jan 1 2027: Iranian missiles at Israel now are L5, and large Israeli strikes on Iran are L4 (israel_iran_war.py).
    iran_war = {}
    try:
        import israel_iran_war
        import own_news
        import us_iran_state
        _ceasefire = us_iran_state.current()
        iran_war = israel_iran_war.read(list(articles) + own_news.stories(outlets=own_news.ISRAEL_OUTLETS, seconds=60), tg_messages, _redis_get, _redis_set,
                                        truce=_ceasefire.get('since') if _ceasefire.get('state') == 'ceasefire' else None)
        if iran_war.get('state') in ('fire', 'after_fire'):
            scores['inbound_max_level'] = max(scores['inbound_max_level'], iran_war['floor'])
        if iran_war.get('strikes_on'):
            scores['outbound_max_level'] = max(scores['outbound_max_level'], 4)
            theatre_summary['strike_posture_max'] = max(theatre_summary['strike_posture_max'], 4)
        scores['overall_max'] = max(scores['overall_max'], scores['inbound_max_level'], scores['outbound_max_level'])
    except Exception as _iw_err:
        iran_war = {}
        print(f"[Israel-Iran War] skipped: {str(_iw_err)[:100]}")

    overall_raw = scores['overall_max']
    level_cap, level_cap_reason = _israel_ladder_cap(alert_counts, inbound_fp, theatre_summary, iran_war)
    overall_max = min(overall_raw, level_cap)
    scores['overall_max'] = overall_max
    # v1.4.1: the ME BLUF reads Israel's level from inbound_max_level, so the
    # ladder must cap the dashboards too, not just theatre_level (it read L5
    # on the BLUF while this page said L4).
    scores['inbound_max_level_raw'] = scores['inbound_max_level']
    scores['outbound_max_level_raw'] = scores['outbound_max_level']
    scores['inbound_max_level'] = min(scores['inbound_max_level'], level_cap)
    scores['outbound_max_level'] = min(scores['outbound_max_level'], level_cap)
    if overall_raw != overall_max:
        print(f"[Israel Rhetoric] ladder: raw L{overall_raw} -> L{overall_max} ({level_cap_reason})")
    theatre_score = scores['theatre_score']

    all_specs = theatre_summary.get('all_specificity_scores', [])
    theatre_specificity = round(sum(all_specs) / len(all_specs), 1) if all_specs else 0
    scan_time = round((datetime.now(timezone.utc) - start).total_seconds(), 1)

    result = {
        'success': True,
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'scanned_at': datetime.now(timezone.utc).isoformat(),
        'days_analyzed': days,
        'total_articles': len(articles),
        'theatre': 'Israel',
        'is_strike_actor': True,

        # Theatre summary
        'theatre_score': theatre_score,
        'theatre_level': overall_max,
        'theatre_escalation_level': overall_max,
        'theatre_escalation_label': ESCALATION_LEVELS.get(overall_max, {}).get('label', 'Baseline'),
        'theatre_escalation_color': ESCALATION_LEVELS.get(overall_max, {}).get('color', '#6b7280'),
        'theatre_escalation_description': ESCALATION_LEVELS.get(overall_max, {}).get('description', ''),

        # ── INBOUND DASHBOARD ──
        'inbound_score': scores['inbound_score'],
        'inbound_max_level': scores['inbound_max_level'],
        'threat_convergence_index': inbound_fp['threat_convergence_index'],
        'convergence_signal': inbound_fp['convergence_signal'],
        'turkey_israel_friction': inbound_fp.get('turkey_israel_friction', 'normal'),
        'turkey_lebanon_vector':  inbound_fp.get('turkey_lebanon_vector', 'dormant'),
        'turkey_nato_divergence': inbound_fp.get('turkey_nato_divergence', 'anchored'),
        # Per-source inbound levels
        'iran_threat_level':      inbound_fp['iran_level'],
        'hezbollah_threat_level': inbound_fp['lebanon_level'],
        'houthi_threat_level':    inbound_fp['yemen_level'],
        'syria_threat_level':     inbound_fp['syria_level'],
        'iraq_threat_level':      inbound_fp['iraq_level'],
        'iran_is_command_node':   inbound_fp['iran_is_command_node'],
        'fingerprints_age':       inbound_fp['fingerprints_age'],
        # ── v1.1: Cross-theater diplomatic tracks ──
        'theaters_in_diplomacy':       inbound_fp.get('theaters_in_diplomacy', []),
        'inbound_diplomatic_modifier': inbound_fp.get('inbound_diplomatic_modifier', 0),
        'inbound_diplomatic_active':   len(inbound_fp.get('theaters_in_diplomacy', [])) > 0,
        # Alert vectors
        'alerts_24h': alert_counts,
        'alert_level': _score_inbound_from_alerts(alert_counts),
        # v1.4.0 Israel ladder
        'theatre_level_raw': overall_raw,
        'inbound_max_level_raw': scores.get('inbound_max_level_raw'),
        'level_cap': level_cap,
        'level_cap_reason': level_cap_reason,
        'iran_war': iran_war,
        # Article-detected inbound
        'ballistic_level': theatre_summary['ballistic_max'],
        'northern_front_level': theatre_summary['northern_max'],
        'asymmetric_level': theatre_summary['asymmetric_max'],

        # ── OUTBOUND DASHBOARD ──
        'outbound_score': scores['outbound_score'],
        'outbound_max_level': scores['outbound_max_level'],
        'strike_posture_level': theatre_summary['strike_posture_max'],
        'annexation_level': theatre_summary['annexation_max'],
        'greenlight_count': scores['greenlight_count'],
        'brake_count': scores['brake_count'],

        # Enriched
        'specificity_score': theatre_specificity,
        'delta': None,
        'silence_anomalies': [],
        'coordination_signals': theatre_summary['coordination_signals'][:5],
        'actors': actor_results,
        'scan_time_seconds': scan_time,
        'version': '1.5.0-israel-coalition',
    }

    # Dec 23 2026: the shared level rule (level_gate.py) has the last word on
    # the theatre level, before anything is cached or written for other
    # trackers: volume reaches L2; L3 needs changing rhetoric or converging
    # threads; L4+ needs two kinds of support. The raw level stays in
    # result['level_gate']. (Dashboards too: the ME BLUF reads inbound_max_level.)
    try:
        import level_gate
        result = level_gate.apply(result, 'israel', ladder=ESCALATION_LEVELS,
                                  level_keys=('theatre_level', 'theatre_escalation_level',
                                              'inbound_max_level', 'outbound_max_level'), articles=articles,
                                  floor=iran_war.get('floor'), floor_reason=iran_war.get('reason', ''))
        if iran_war.get('floor'):       # the floor speaks for the country; each dashboard keeps its own level
            result['inbound_max_level'] = scores['inbound_max_level']
            result['outbound_max_level'] = scores['outbound_max_level']
            # When other signs hold the same level too, the page still names this event as the reason.
            if result.get('theatre_escalation_level') == iran_war['floor'] and not (result.get('level_gate') or {}).get('floor_applied'):
                result['level_explainer'] = dict(level_gate.explain('israel', iran_war['floor'], floor_note=iran_war['reason']), tracker='israel')
        overall_max = result.get('theatre_escalation_level', overall_max)
        result['theatre_escalation_description'] = ESCALATION_LEVELS.get(overall_max, {}).get('description', '')
        scores['overall_max'] = overall_max
        scores['inbound_max_level'] = result.get('inbound_max_level', scores['inbound_max_level'])
        scores['outbound_max_level'] = result.get('outbound_max_level', scores['outbound_max_level'])
    except Exception as _lg_err:
        print(f"[Israel Rhetoric] level gate skipped: {str(_lg_err)[:80]}")

    # Dec 24 2026 (the user's rhetoric rule): threats aimed at Israel by the
    # Houthis, Iran or Hizballah. One statement counts once, however many
    # outlets carry it. A pattern against each actor's own baseline flags the
    # page and can lift Israel to L3, never higher; L4+ still needs an act on
    # two outlets. Read after the level gate: the pattern is itself the
    # changing rhetoric the gate asks for.
    if _RP is not None:
        try:
            _rp = _RP.read_target(articles, 'israel', [('houthis', 'iran'), ('iran', None), ('hizballah', 'iran')])
            result = _RP.apply_lift(result, _rp, 'israel', ladder=ESCALATION_LEVELS,
                                    level_keys=('theatre_level', 'theatre_escalation_level', 'inbound_max_level'))
            if (result.get('rhetoric_pattern') or {}).get('lifted'):
                overall_max = result.get('theatre_escalation_level', overall_max)
                result['theatre_escalation_description'] = ESCALATION_LEVELS.get(overall_max, {}).get('description', '')
                scores['overall_max'] = overall_max
                scores['inbound_max_level'] = result.get('inbound_max_level', scores['inbound_max_level'])
        except Exception as _rp_err:
            print(f"[Israel Rhetoric] rhetoric pattern skipped: {str(_rp_err)[:80]}")
    # Dec 28 2026, the site owner's rule: a country at war rests at L3. L4 and L5 keep their own
    # rules. L2 needs a peace between the two sides and then 30 quiet days (war_floor.py).
    try:
        import war_floor
        import l4_memory
        _own_rule = (STRIKE_POSTURE_TRIGGERS, BALLISTIC_TRIGGERS, NORTHERN_FRONT_TRIGGERS, ASYMMETRIC_TRIGGERS)
        result = war_floor.hold(result, 'israel', articles, _redis_get, _redis_set, ladder=ESCALATION_LEVELS,
                                level_keys=('theatre_level', 'theatre_escalation_level', 'inbound_max_level'),
                                # Jan 1 2027: a confirmed L4 stays for 48 hours through a scan that lost it (l4_memory.py)
                                reads=l4_memory.phrases(*_own_rule), rule=_own_rule)
        overall_max = result.get('theatre_escalation_level', overall_max)
        result['theatre_escalation_description'] = ESCALATION_LEVELS.get(overall_max, {}).get('description', '')
        scores['overall_max'] = overall_max
        scores['inbound_max_level'] = result.get('inbound_max_level', scores['inbound_max_level'])
    except Exception as _wf_err:
        print(f"[War Floor] israel skipped: {str(_wf_err)[:80]}")

    # Cache
    _redis_set(RHETORIC_CACHE_KEY, result)
    _redis_set(RHETORIC_CACHE_KEY_LEGACY, result)

    # History
    try:
        snapshot = json.dumps({
            'ts': datetime.now(timezone.utc).isoformat(),
            'score': theatre_score,
            'level': overall_max,
            'label': ESCALATION_LEVELS.get(overall_max, {}).get('label', 'Baseline'),
            'inbound': scores['inbound_max_level'],
            'outbound': scores['outbound_max_level'],
            'tci': inbound_fp['threat_convergence_index'],
            'alerts_24h': alert_counts.get('total', 0),
            'specificity': theatre_specificity,
            'asym': theatre_summary.get('asymmetric_max', 0),     # v1.4.0: sustained-unrest check
        })
        if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
            enc = urllib.parse.quote(snapshot, safe='')
            requests.post(
                f"{UPSTASH_REDIS_URL}/lpush/{HISTORY_KEY}/{enc}",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"}, timeout=5)
            requests.post(
                f"{UPSTASH_REDIS_URL}/ltrim/{HISTORY_KEY}/0/119",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"}, timeout=5)
            print(f"[Israel Rhetoric] 📈 History snapshot saved")
    except Exception as e:
        print(f"[Israel Rhetoric] History error (non-fatal): {e}")

    # Baselines + silence
    baselines = _update_actor_baselines(actor_results)
    result['silence_anomalies'] = _detect_silence_anomalies(actor_results, baselines)

    # Delta
    result['delta'] = _compute_delta()

    # Write fingerprint
    _write_crosstheater_signal(result, articles)

    # Tempo emitter (mode='actor') — feeds tempo_baseline.py on this backend
    _emit_tempo_counts_israel(articles)

    # ── US envoy voice signals (Slice 4.5) ──
    # Huckabee is the point of this on the Israel file. He is the US voice most
    # publicly identified with the settlement movement, so criticism FROM HIM is
    # costly and therefore informative in a way that the same criticism from any
    # other source is not. The signal is the speaker, not the sentiment.
    try:
        from us_voice_signals import detect_voice_signals
        result['us_voice_signals'] = detect_voice_signals(
            articles, voices=['huckabee', 'barrack', 'ortagus', 'kushner', 'witkoff', 'boulos'])
        _uv = result['us_voice_signals']
        print(f"[Israel Rhetoric] US voices: {_uv['deviation_count']} deviation(s) — {_uv['headline']}")
    except ImportError:
        pass
    except Exception as _e:
        print(f"[Israel Rhetoric] US voice read failed: {str(_e)[:120]}")

    # Gaza control ratchet (Slice 4) — duration clocks over a one-way process
    try:
        result['gaza_control_ratchet'] = _detect_gaza_control_ratchet(articles)
        _gr = result['gaza_control_ratchet']
        print(f"[Israel Rhetoric] Gaza ratchet: {_gr['ratchet_state']} "
              f"(net {_gr['net_notches']}, no reversal "
              f"{(str(_gr['days_since_reversal']) + 'd') if _gr.get('days_since_reversal') is not None else 'on record'}, "
              f"recon absent {_gr['reconstruction_absent_days']}d)")
    except Exception as _e:
        print(f"[Israel Rhetoric] Gaza ratchet read failed: {str(_e)[:120]}")

    # Policy-branch summary for GPI altitude (Slice 5) — written LAST so it can
    # read the Gaza gates, Gaza ratchet and West Bank tempo computed above.
    # (Registered here; the call is placed after those three run.)

    # West Bank annexation tempo (Slice 3) — administrative acts as a RATE
    try:
        result['west_bank_annexation_tempo'] = _detect_west_bank_annexation_tempo(articles)
        _wb = result['west_bank_annexation_tempo']
        print(f"[Israel Rhetoric] West Bank acts: {_wb['total_acts']} across "
              f"{len(_wb['active_categories'])} categories "
              f"(scope {_wb['articles_in_scope']}, tempo_emitted={_wb['tempo_emitted']})")
    except Exception as _e:
        print(f"[Israel Rhetoric] West Bank tempo read failed: {str(_e)[:120]}")

    # Slice 5 — must run AFTER gates, ratchet and tempo are all on `result`.
    try:
        result['policy_branch'] = _write_policy_branch_summary(result)
    except Exception as _e:
        print(f"[Israel Rhetoric] Policy branch summary failed: {str(_e)[:120]}")

    # Gaza Board of Peace gate ladder (Slice 2) — shared primitive, freeze-coupled
    try:
        result['gaza_framework_gates'] = _detect_gaza_framework_gates(articles)
        _g = result['gaza_framework_gates']
        print(f"[Israel Rhetoric] Gaza BoP: {_g.get('state')} "
              f"(blocking={_g.get('blocking_gate')}, freeze={_g.get('freeze_reading')})")
    except Exception as _e:
        print(f"[Israel Rhetoric] Gaza gate read failed: {str(_e)[:120]}")

    # Palestinian financial access rhetoric (v1.1.0) -- lanes A-D + C1, with
    # narrative / mobilization / violence-linkage sub-lanes and a commentary
    # guard. Unscored: ordered states, no index.
    try:
        result['financial_access_rhetoric'] = _detect_financial_access_rhetoric(articles)
        _fa = result['financial_access_rhetoric']
        print(f"[Israel Rhetoric] Financial access: {_fa['highest_state']} "
              f"in {len(_fa['lanes_at_highest'])} lane(s) | corpus "
              f"{_fa['corpus']['firsthand']} firsthand / "
              f"{_fa['corpus']['commentary']} commentary "
              f"(share {_fa['corpus']['commentary_share']})")
    except Exception as _e:
        print(f"[Israel Rhetoric] Financial access rhetoric failed: {str(_e)[:120]}")
        result['financial_access_rhetoric'] = {
            'scored': False, 'highest_state': 'could_not_assess',
            'headline': 'Block failed to build -- this is NOT a reading of quiet.',
            'error': str(_e)[:160], 'lanes': {}}

    # Government formation (v1.2.0, Oct 28 2026) -- five paths (A, B1, B2, C, D),
    # ordered evidence states, stances, and an assembled So What. Runs only
    # between an election and a sworn-in government; otherwise reports inactive.
    try:
        result['government_formation'] = _detect_government_formation(
            articles, inbound_fp=inbound_fp,
            us_voice=result.get('us_voice_signals'),
            gaza_gates=result.get('gaza_framework_gates'))
        _gf = result['government_formation']
        print(f"[Israel Rhetoric] Formation: active={_gf.get('active')} "
              f"state={_gf.get('cycle_state')} leading={_gf.get('leading_paths')} "
              f"| {_gf.get('headline', '')[:90]}")
    except Exception as _e:
        print(f"[Israel Rhetoric] Formation read failed: {str(_e)[:120]}")
        result['government_formation'] = {
            'active': False, 'cycle_state': 'could_not_assess',
            'headline': 'Formation block failed to build -- this is NOT a reading of quiet.',
            'error': str(_e)[:160]}

    # Coalition durability (v1.5.0, Dec 23 2026) -- once a government is sworn
    # in: does it hold, or is it on a path to early elections? Ordered pattern
    # states through the level and banner gates; runs BEFORE the interpreter so
    # the So What and top_signals can lead with it.
    try:
        result['coalition_durability'] = _detect_coalition_durability(articles)
        _cd = result['coalition_durability']
        print(f"[Israel Rhetoric] Coalition durability: active={_cd.get('active')} "
              f"pattern={_cd.get('pattern')} (raw {_cd.get('pattern_raw')}) banner={_cd.get('banner_on')}")
    except Exception as _e:
        print(f"[Israel Rhetoric] Coalition durability read failed: {str(_e)[:120]}")
        result['coalition_durability'] = {
            'active': False, 'pattern': 'could_not_assess',
            'headline': 'Coalition durability block failed to build -- this is NOT a reading of quiet.',
            'error': str(_e)[:160]}

    # Signal interpretation — So What, Red Lines, Historical Patterns
    if INTERPRETER_AVAILABLE:
        try:
            result['interpretation'] = interpret_signals(result)
            best = result['interpretation']['historical_matches']
            best_pct = best[0]['similarity'] if best else 'none'
            print(f"[Israel Rhetoric] ✅ Interpreter: {result['interpretation']['red_lines']['breached_count']} red lines breached, best match: {best_pct}%")
        except Exception as e:
            print(f"[Israel Rhetoric] ⚠️ Interpreter error (non-fatal): {e}")

    # Canonical top_signals[] for ME regional BLUF + GPI consumption
    if israel_build_top_signals:
        try:
            result['top_signals'] = israel_build_top_signals(result)
            print(f"[Israel Rhetoric] ✅ Built {len(result['top_signals'])} top_signals for BLUF/GPI")
        except Exception as e:
            print(f"[Israel Rhetoric] ⚠️ build_top_signals error: {str(e)[:120]}")
            result['top_signals'] = []
    else:
        result['top_signals'] = []

    # Re-save
    _redis_set(RHETORIC_CACHE_KEY, result)
    _redis_set(RHETORIC_CACHE_KEY_LEGACY, result)

    print(f"\n[Israel Rhetoric] ✅ Dual-dashboard scan complete in {scan_time}s")
    print(f"[Israel Rhetoric]    Theatre: {result['theatre_escalation_label']} ({overall_max}) | Score: {theatre_score}/100")
    print(f"[Israel Rhetoric]    INBOUND:  L{scores['inbound_max_level']} | TCI: {inbound_fp['threat_convergence_index']} | Alerts 24h: {alert_counts.get('total', 0)}")
    print(f"[Israel Rhetoric]    OUTBOUND: Strike L{theatre_summary['strike_posture_max']} | Annex L{theatre_summary['annexation_max']} | Greenlight: {scores['greenlight_count']}")
    print(f"[Israel Rhetoric]    Iran L{inbound_fp['iran_level']} | Lebanon L{inbound_fp['lebanon_level']} | Yemen L{inbound_fp['yemen_level']}")
    return result


def _bg_scan():
    global _rhetoric_running
    try:
        run_israel_rhetoric_scan()
    except Exception as e:
        print(f"[Israel Rhetoric] Background scan error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        with _rhetoric_lock:
            _rhetoric_running = False


# ============================================
# ROUTE REGISTRATION
# ============================================
def register_israel_rhetoric_routes(app):

    def _periodic():
        time.sleep(120)  # Stagger startup vs other trackers
        # Oct 18 2026 -- one instance runs this (instance_lock v1.1.0 leader;
        # the other Render instance serves pages and stands by).
        try:
            from instance_lock import my_turn as _my_turn
        except ImportError:
            _my_turn = lambda job: True   # no lock module: run (fail-open)
        while True:
            if not _my_turn('israel_rhetoric_scan'):
                continue
            print("[Israel Rhetoric] Starting scan...")
            _bg_scan()
            print(f"[Israel Rhetoric] Sleeping {SCAN_INTERVAL_HOURS}h...")
            time.sleep(SCAN_INTERVAL_HOURS * 3600)

    threading.Thread(target=_periodic, daemon=True).start()
    print(f"[Israel Rhetoric] ✅ Periodic scan thread started ({SCAN_INTERVAL_HOURS}h cycle)")

    @app.route('/api/rhetoric/israel', methods=['GET'])
    def israel_rhetoric_main():
        force = request.args.get('force', '').lower() in ('true', '1', 'yes')
        if force:
            try:
                return jsonify(run_israel_rhetoric_scan())
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)[:200]}), 500

        cached = _redis_get(RHETORIC_CACHE_KEY) or _redis_get(RHETORIC_CACHE_KEY_LEGACY)
        if cached:
            cached['cached'] = True
            return jsonify(cached)

        global _rhetoric_running
        with _rhetoric_lock:
            if not _rhetoric_running:
                _rhetoric_running = True
                threading.Thread(target=_bg_scan, daemon=True).start()

        return jsonify({
            'success': True, 'awaiting_scan': True,
            'theatre': 'Israel', 'is_strike_actor': True,
            'theatre_score': 0, 'theatre_escalation_level': 0,
            'theatre_escalation_label': 'Scanning...',
            'theatre_escalation_color': '#6b7280',
            'message': 'First scan in progress — reading cross-theater fingerprints + Pikud HaOref...',
            'version': '1.5.0-israel-coalition',
        })

    @app.route('/api/rhetoric/israel/summary', methods=['GET'])
    def israel_rhetoric_summary_ep():
        cached = _redis_get(RHETORIC_CACHE_KEY) or _redis_get(RHETORIC_CACHE_KEY_LEGACY)
        if cached:
            return jsonify({
                'success': True,
                'is_strike_actor': True,
                # Core
                'theatre_score':            cached.get('theatre_score', 0),
                'theatre_level':            cached.get('theatre_level', 0),
                'theatre_escalation_level': cached.get('theatre_escalation_level', 0),
                'theatre_escalation_label': cached.get('theatre_escalation_label', 'Baseline'),
                'theatre_escalation_color': cached.get('theatre_escalation_color', '#6b7280'),
                'theatre_label':            cached.get('theatre_escalation_label', 'Baseline'),
                'theatre_color':            cached.get('theatre_escalation_color', '#6b7280'),
                # Inbound dashboard
                'inbound_score':          cached.get('inbound_score', 0),
                'inbound_max_level':      cached.get('inbound_max_level', 0),
                'threat_convergence_index': cached.get('threat_convergence_index', 0),
                'convergence_signal':     cached.get('convergence_signal', ''),
                'iran_threat_level':      cached.get('iran_threat_level', 0),
                'hezbollah_threat_level': cached.get('hezbollah_threat_level', 0),
                'houthi_threat_level':    cached.get('houthi_threat_level', 0),
                'alert_level':            cached.get('alert_level', 0),
                'alerts_24h':             cached.get('alerts_24h', {}),
                'ballistic_level':        cached.get('ballistic_level', 0),
                'northern_front_level':   cached.get('northern_front_level', 0),
                # v1.1: Cross-theater diplomatic tracks
                'theaters_in_diplomacy':       cached.get('theaters_in_diplomacy', []),
                'inbound_diplomatic_modifier': cached.get('inbound_diplomatic_modifier', 0),
                'inbound_diplomatic_active':   cached.get('inbound_diplomatic_active', False),
                # Outbound dashboard
                'outbound_score':         cached.get('outbound_score', 0),
                'outbound_max_level':     cached.get('outbound_max_level', 0),
                'strike_posture_level':   cached.get('strike_posture_level', 0),
                'annexation_level':       cached.get('annexation_level', 0),
                'greenlight_count':       cached.get('greenlight_count', 0),
                'brake_count':            cached.get('brake_count', 0),
                # v2.0
                'specificity_score':  cached.get('specificity_score', 0),
                'delta':              cached.get('delta'),
                'silence_anomalies':  cached.get('silence_anomalies', []),
                'total_articles':     cached.get('total_articles', 0),
                'timestamp':          cached.get('timestamp'),
                'scanned_at':         cached.get('scanned_at', cached.get('timestamp', '')),
                'cached': True,
            })
        return jsonify({
            'success': False, 'message': 'No cached data — scan in progress',
            'awaiting_scan': True, 'is_strike_actor': True,
        })

    @app.route('/api/rhetoric/israel/history', methods=['GET'])
    def israel_rhetoric_history_ep():
        try:
            limit = max(1, min(int(request.args.get('limit', 120)), 120))
            entries = []
            if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
                resp = requests.get(
                    f"{UPSTASH_REDIS_URL}/lrange/{HISTORY_KEY}/0/{limit-1}",
                    headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"}, timeout=5)
                for item in resp.json().get('result', []):
                    try: entries.append(json.loads(item))
                    except Exception: pass
            entries.reverse()
            return jsonify({
                'success': True, 'theatre': 'Israel',
                'is_strike_actor': True,
                'history_key': HISTORY_KEY,
                'count': len(entries), 'entries': entries,
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/rhetoric/israel/alerts', methods=['GET'])
    def israel_alerts_ep():
        """Pikud HaOref alert counts — current 24h window."""
        hours = int(request.args.get('hours', 24))
        force = request.args.get('force', '').lower() in ('true', '1')
        if force:
            # Clear alert cache to force fresh fetch
            _redis_set(ALERTS_CACHE_KEY, {}, ttl=1)
        counts = fetch_pikud_haoref_alerts(hours_back=hours)
        return jsonify({
            'success': True, 'theatre': 'Israel',
            'hours_back': hours,
            'alert_level': _score_inbound_from_alerts(counts),
            'alert_level_label': ESCALATION_LEVELS.get(
                _score_inbound_from_alerts(counts), {}).get('label', 'Baseline'),
            'relay_configured': bool(OREF_RELAY_URL),
            'relay_url_set': bool(OREF_RELAY_URL),
            **counts,
        })

    print("[Israel Rhetoric] ✅ Routes registered: "
          "/api/rhetoric/israel, /api/rhetoric/israel/summary, "
          "/api/rhetoric/israel/history, /api/rhetoric/israel/alerts")
