"""
Asifah Analytics — Iran Rhetoric & Command Node Tracker
v1.9.0 — November 1, 2026 (v1.0.0 April 4, 2026)
v1.9.0 — Israel / US INBOUND pressure scored into the israel_iran / us_iran buckets
         (were always L0 -- only Iranian trigger lists ever ran over them).
v1.8.0 — October 31, 2026
ANALYTICAL FRAME:
Iran is not just an actor — it is the COMMAND NODE of the resistance axis.
This tracker answers two questions:
  1. Is Iran activating or directing its proxy network?
  2. Is Iran preparing to launch new or different strikes itself?

Unlike other trackers that detect what actors SAY, this tracker detects
COMMAND SIGNALS — the patterns that precede proxy activation or direct
Iranian military operations.

KEY INNOVATION — PROXY COORDINATION INDEX:
Reads the shared `rhetoric:crosstheater:fingerprints` Redis key (written by
Yemen, Lebanon, Iraq, Syria trackers) and uses simultaneous proxy elevation
as a direct INPUT to Iran's own score. High cross-theater coordination =
Iran command node likely active.

Iran writes `is_command_node: True` in its own fingerprint so other
trackers can distinguish Iran elevation from proxy elevation.

ACTORS:
- Khamenei / Supreme Leader Office — directive language, fatwa signals
- IRGC / Quds Force — operation announcements, numbered waves, proxy direction
- Iranian Government (Pezeshkian / MFA) — diplomatic cover, escalation framing
- Iranian People / Civil Signals — domestic pressure, protest, economic collapse
- Hezbollah (Iran-directed) — Lebanon proxy activation signals
- Houthi / Ansar Allah (Iran-directed) — Yemen proxy activation signals
- PMF Iraq (Iran-directed) — Iraq proxy activation signals
- Israel (re: Iran) — Israeli strike posture, rhetoric about Iran
- US / CENTCOM (re: Iran) — US strike posture, force movements

FIVE THREAT VECTORS:
1. IRGC DIRECT — IRGC/Quds Force statements, numbered operations, direct strikes
2. PROXY ACTIVATION — Cross-theater coordination index (reads Redis live)
3. NUCLEAR ESCALATION — Natanz, Fordow, enrichment, red lines, ambiguity signals
4. DOMESTIC PRESSURE — Protests, economic collapse, regime stability signals
5. REGIONAL RETALIATION — Hormuz, Gulf states, energy infrastructure threats

SCORING:
  IRGC Direct         weight 3.0 (max 15 pts per level)
  Proxy Activation    weight 2.5 (reads cross-theater Redis — novel input)
  Nuclear Escalation  weight 2.0
  Domestic Pressure   weight 1.0
  Regional Retaliation weight 1.5
  Coordination bonus: +15 if 3+ proxies simultaneously elevated
  Command node bonus: +10 if Iran level >= 4 AND any proxy >= 3

SOURCE STRATEGY:
  Primary:   Telegram (IRAN_CHANNELS — Persian + Arabic + OSINT)
  Secondary: RSS (EN/AR — Iranian state media, opposition, CENTCOM)
  Tertiary:  GDELT (fas: 2-3 focused queries only — GDELT Farsi errors under load)
             GDELT (ara: 3-4 queries), GDELT (eng: standard)
  Reddit:    r/iran (domestic pressure), r/geopolitics, r/CredibleDefense

REDIS KEYS:
  Cache:      rhetoric:iran:latest
  Legacy:     iran_rhetoric_cache
  History:    rhetoric:iran:history
  Baselines:  rhetoric_baseline:iran
  Cross-theater: rhetoric:crosstheater:fingerprints (READS + WRITES)

ENDPOINTS:
  GET /api/rhetoric/iran
  GET /api/rhetoric/iran/summary
  GET /api/rhetoric/iran/history

CHANGELOG:
  Dec 27 2026: the US-Iran state is live (us_iran_state.py). It replaces the typed ceasefire date.
  v1.8.0 (2026-10-31): CEASEFIRE PHASE + DIRECTION. The Jun 2026 "60-day
    ceasefire" read is re-anchored to the real ceasefire (8 Apr 2026, extended
    indefinitely, day count shown) and split into four lanes -- Iranian threat
    rhetoric, US/Israeli preparation, incidents, mediation -- with a 7-day
    direction (building / easing / steady / unread) from a daily memory.
    New vocabulary from late-Oct reporting ("geographically unrestricted",
    Qatari mediators, Vance letter, naval mines, strike options briefed).
    SCRUB: Supreme Leader actor names Mojtaba (and the Mujtaba spelling);
    retrospective "Khamenei killed" stories no longer count as his statements;
    the Russia-Iran axis needs Russia in the article (bare Araghchi/Mojtaba/
    Witkoff matches removed); Google News feeds use when:7d instead of a
    hardcoded "2026" (which would have gone stale on Jan 1); 'snapback' only
    as a new trigger.
  v1.0.0 (2026-03-21): Initial build — command node architecture

COPYRIGHT © 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re   # v1.9.0: inbound-pressure matchers
import json
import threading
import time
import requests
import us_iran_state       # Dec 27 2026: does a US-Iran ceasefire hold? One answer for every page
import xml.etree.ElementTree as ET
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from flask import jsonify, request
try:
    import direct_feeds                 # Dec 27 2026: outlets' own feeds, read only when Google refuses a search
except Exception:
    direct_feeds = None

# Signal interpreter — So What, Red Lines, Historical Patterns + canonical top_signals
try:
    from iran_signal_interpreter import (
        interpret_signals as iran_interpret_signals,
        build_top_signals as iran_build_top_signals,
    )
    INTERPRETER_AVAILABLE = True
    print("[Iran Rhetoric] ✅ Signal interpreter loaded (incl. build_top_signals v2.0)")
except Exception as e:
    import traceback as _tb
    INTERPRETER_AVAILABLE = False
    iran_build_top_signals = None
    print(f"[Iran Rhetoric] ⚠️ Signal interpreter not available: {e}")
    _tb.print_exc()

# ============================================
# CONFIG
# ============================================
UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
NEWSAPI_KEY         = os.environ.get('NEWSAPI_KEY')
GDELT_BASE_URL      = 'https://api.gdeltproject.org/api/v2/doc/doc'

# ── Shared GDELT gateway (Jul 23 2026) ────────────────────────────────
# Iran runs the widest ME language sweep (eng/ara/fas). Its own comments note
# "GDELT Farsi errors under load" -- the load being the rest of this backend
# calling GDELT at the same time. The gateway serialises them.
try:
    from gdelt_gateway import gdelt_fetch as _gw_fetch
    _GDELT_GATEWAY = True
except ImportError:
    print("[Iran Rhetoric] gdelt_gateway not available -- using direct GDELT calls")
    _GDELT_GATEWAY = False

try:
    from telegram_signals import fetch_telegram_signals_iran
    TELEGRAM_AVAILABLE = True
    print("[Iran Rhetoric] ✅ Telegram signals available")
except ImportError:
    TELEGRAM_AVAILABLE = False
    print("[Iran Rhetoric] ⚠️ Telegram signals not available — RSS/GDELT only")

RHETORIC_CACHE_KEY        = 'rhetoric:iran:latest'
RHETORIC_CACHE_KEY_LEGACY = 'iran_rhetoric_cache'
HISTORY_KEY               = 'rhetoric:iran:history'
BASELINE_KEY              = 'rhetoric_baseline:iran'
CROSSTHEATER_KEY          = 'rhetoric:crosstheater:fingerprints'
COMMODITY_CACHE_KEY       = 'commodity_tracker_cache'  # Phase 2B: read-only

RHETORIC_CACHE_TTL  = 6 * 3600
SCAN_INTERVAL_HOURS = 6

_rhetoric_running = False
_rhetoric_lock    = threading.Lock()


# ============================================
# ESCALATION LEVELS
# ============================================
ESCALATION_LEVELS = {
    0: {'label': 'Baseline',       'color': '#6b7280', 'description': 'No significant signals'},
    1: {'label': 'Rhetoric',       'color': '#3b82f6', 'description': 'Standard state/IRGC statements'},
    2: {'label': 'Warning',        'color': '#f59e0b', 'description': 'Escalatory language, proxy warnings'},
    3: {'label': 'Directive',      'color': '#f97316', 'description': 'Command signals, proxy activation language'},
    4: {'label': 'Operational',    'color': '#ef4444', 'description': 'Strike posture, imminent action signals'},
    5: {'label': 'Active Command', 'color': '#dc2626', 'description': 'Confirmed operations, numbered waves'},
}


# ============================================
# ACTORS
# ============================================
ACTORS = {
    'khamenei': {
        'name': 'Supreme Leader (Mojtaba Khamenei)',
        'flag': '🇮🇷',
        'icon': '👁️',
        'color': '#dc2626',
        'role': 'Supreme Command Authority',
        'description': 'Supreme Leader — final authority on IRGC operations and proxy activation',
        'keywords': [
            'khamenei', 'supreme leader', 'rahbar', 'khamenei says',
            'khamenei warns', 'khamenei orders', 'khamenei statement',
            'office of the supreme leader', 'leader of the revolution',
            'ayatollah khamenei', 'mojtaba khamenei', 'mujtaba khamenei',
            'mojtaba', 'mujtaba', 'مجتبی خامنه‌ای', 'مجتبى خامنئي',
            'خامنه‌ای', 'رهبر انقلاب', 'مقام معظم رهبری',
            'بیانات رهبری', 'فرمان رهبری',
            'خامنئي', 'المرشد الأعلى', 'ولي الفقيه',
        ],
        'baseline_statements_per_week': 5,
    },
    'irgc': {
        'name': 'IRGC / Quds Force',
        'flag': '🇮🇷',
        'icon': '⚔️',
        'color': '#b91c1c',
        'role': 'Military Command / Proxy Director',
        'description': 'Islamic Revolutionary Guard Corps — conducts direct strikes and directs proxy network',
        'keywords': [
            'irgc', 'revolutionary guard', 'quds force', 'pasdaran',
            'irgc statement', 'irgc announces', 'irgc launches',
            'irgc strikes', 'irgc missile', 'irgc drone',
            'operation true promise', 'true promise', 'wave of attacks',
            'irgc aerospace force', 'irgc navy',
            'esmail qaani', 'qaani', 'irgc commander',
            'sepah', 'سپاه پاسداران', 'نیروی قدس', 'قاسم سلیمانی',
            'عملیات وعده صادق', 'موشک سپاه', 'پهپاد سپاه',
            'حرس الثوري', 'فيلق القدس', 'عملية الوعد الصادق',
            'صواريخ الحرس الثوري',
        ],
        'baseline_statements_per_week': 12,
    },
    'iran_gov': {
        'name': 'Iranian Government / MFA',
        'flag': '🇮🇷',
        'icon': '🏛️',
        'color': '#7c3aed',
        'role': 'Diplomatic Cover / Escalation Framing',
        'description': 'Pezeshkian government and MFA — diplomatic framing, often lags behind IRGC action',
        'keywords': [
            'iran foreign ministry', 'iranian foreign minister',
            'pezeshkian', 'araghchi', 'iran government',
            'tehran says', 'tehran warns', 'tehran threatens',
            'iran official', 'iran state', 'iran president',
            'iran nuclear talks', 'iran diplomacy',
            # IAEA / inspection-status keywords (v1.1 — May 17 — Grossi/Isfahan)
            'grossi', 'rafael grossi', 'iaea', 'iaea director general',
            'iaea inspectors', 'iaea inspection', 'iaea seals',
            'iaea verification', 'nuclear watchdog', 'un nuclear chief',
            'un nuclear agency', 'iaea board of governors',
            'inspection blackout', 'inspectors expelled iran',
            'iran nuclear inspection', 'iran iaea cooperation',
            'iaea isfahan', 'iaea natanz', 'iaea fordo', 'iaea fordow',
            'enriched uranium iran', 'iran uranium stockpile',
            '60% enriched', 'highly enriched uranium iran',
            # Persian + Arabic
            'آژانس بین‌المللی انرژی اتمی', 'بازرسان آژانس',
            'الوكالة الدولية للطاقة الذرية', 'مفتشي الوكالة',
            # Sulfur + cascade commodity (v1.1 -- May 17 -- Andy Home Reuters cascade thesis)
            # Iran is a top-5 global sulfur producer (byproduct of South Pars gas refining).
            # Hormuz closure trapped Gulf sulfur; ripples through copper/nickel/fertilizer.
            'iran sulfur', 'iran sulfuric acid', 'iranian sulfur',
            'gulf sulfur', 'gulf sulfuric acid', 'hormuz sulfur',
            'sulfur export', 'sulfur shortage', 'sulfuric acid shortage',
            'sulfur cascade', 'sulfur trapped', 'gulf sulfur exports',
            'south pars sulfur', 'bandar abbas sulfur', 'asaluyeh sulfur',
            'iran natural gas refining', 'iran refining byproduct',
            # Persian
            'گوگرد ایران', 'صادرات گوگرد', 'پارس جنوبی گوگرد',
            'وزارت خارجه ایران', 'پزشکیان', 'عراقچی',
            'وزارة الخارجية الإيرانية', 'الحكومة الإيرانية',
            'طهران تحذر', 'إيران الرسمية',
        ],
        'baseline_statements_per_week': 8,
    },
    'iran_people': {
        'name': 'Iranian People / Civil Signals',
        'flag': '🇮🇷',
        'icon': '✊',
        'color': '#0ea5e9',
        'role': 'Domestic Pressure Signal',
        'description': 'Street-level sentiment, protest activity, economic pressure — regime stability indicators',
        'keywords': [
            'iran protests', 'iran protest', 'iranians protest',
            'tehran protest', 'iran demonstrations', 'iran unrest',
            'iran economy', 'iran rial', 'iran inflation',
            'iran sanctions impact', 'iran fuel prices',
            'iran internet shutdown', 'iran dissent',
            'woman life freedom', 'mahsa amini',
            'iran opposition', 'mek iran', 'zan zendegi azadi',
            'اعتراضات ایران', 'اعتراض مردم', 'بحران اقتصادی ایران',
            'تورم ایران', 'احتجاجات إيران', 'الشعب الإيراني',
        ],
        'baseline_statements_per_week': 4,
    },
    'hezbollah_iran': {
        'name': 'Hezbollah (Iran-directed)',
        'flag': '🇱🇧',
        'icon': '🔗',
        'color': '#16a34a',
        'role': 'Lebanon Proxy — Activation Signal',
        'description': 'Hezbollah as Iran proxy — when Hezbollah escalates, Iran likely directed it',
        'keywords': [
            'hezbollah iran', 'iran hezbollah', 'iran directs hezbollah',
            'iran orders hezbollah', 'hezbollah on orders',
            'hezbollah coordination iran', 'nasrallah iran',
            'naim qassem iran', 'iran resistance lebanon',
            'hezbollah operation', 'hezbollah launches', 'hezbollah fires',
            'islamic resistance lebanon', 'resistance axis lebanon',
            'حزب الله وإيران', 'توجيهات إيران لحزب الله',
            'المقاومة الإسلامية لبنان بأوامر إيرانية',
        ],
        'baseline_statements_per_week': 10,
    },
    'houthi_iran': {
        'name': 'Houthi / Ansar Allah (Iran-directed)',
        'flag': '🇾🇪',
        'icon': '🔗',
        'color': '#f59e0b',
        'role': 'Yemen Proxy — Activation Signal',
        'description': 'Houthis as Iran proxy — escalation signals coordinated with IRGC',
        'keywords': [
            # Iran-Houthi coordination
            'houthi iran', 'iran houthi', 'iran directs houthi',
            'iran ansar allah', 'houthi coordination iran',
            'iran red sea', 'iran shipping attacks',
            'houthi missile iran', 'houthi drone iran',
            'iran proxy yemen', 'houthi operation',
            'ansar allah iran coordination',
            # Standalone Houthi operational signals
            'houthi missile', 'houthi ballistic', 'houthi attack',
            'houthi launches', 'houthi fired', 'houthi strike',
            'houthi drone attack', 'houthi targets israel',
            'houthi targets red sea', 'houthi ship attack',
            'ansar allah missile', 'ansar allah attack',
            'ansar allah launches', 'ansar allah strike',
            'houthi israel', 'houthi tel aviv', 'houthi ben gurion',
            'houthi hypersonic', 'houthi ballistic missile israel',
            'true promise', 'wave 84', 'operation yemen',
            'yemen missile israel', 'yemen attack israel',
            'red sea attack', 'bab el-mandeb attack',
            'houthi navy', 'houthi naval', 'houthi blockade',
            # Arabic
            'الحوثيون وإيران', 'توجيهات إيران للحوثيين',
            'إيران والبحر الأحمر', 'عمليات الحوثيين بدعم إيراني',
            'الحوثيون يطلقون', 'صاروخ الحوثيين',
            'هجوم الحوثيين', 'أنصار الله يهاجم',
        ],
        'baseline_statements_per_week': 8,
        'tripwires': [
            'houthi ballistic missile israel',
            'houthi targets tel aviv',
            'houthi hypersonic missile',
            'ansar allah declares war',
            'wave 84',
            'true promise 4',
        ],
    },
    'pmf_iran': {
        'name': 'PMF Iraq (Iran-directed)',
        'flag': '🇮🇶',
        'icon': '🔗',
        'color': '#f97316',
        'role': 'Iraq Proxy — Activation Signal',
        'description': 'PMF/Hashd as Iran proxy — IRGC Quds Force directing Iraq militia operations',
        'keywords': [
            'pmf iran', 'iran pmf', 'iran hashd',
            'iran directs pmf', 'irgc pmf coordination',
            'quds force iraq', 'iran militia iraq',
            'kataib iran', 'iran proxy iraq',
            'islamic resistance iraq iran',
            'الحشد الشعبي وإيران', 'توجيه إيران للحشد',
            'فيلق القدس يوجه الفصائل العراقية',
            'المقاومة الإسلامية في العراق بدعم إيراني',
        ],
        'baseline_statements_per_week': 8,
    },
    # ============================================
    # v1.2.0 (April 2026) — Axis actors SPLIT.
    # Previous single 'china_russia_axis' actor has been split
    # into two dedicated actors because China and Russia play
    # architecturally different roles in supporting Iran:
    #   - China: ISR/logistics enabler (satellites, ground stations,
    #     dual-use components). More covert, harder to detect.
    #   - Russia: Strategic partner (satellite launches, arms,
    #     military coordination). More overt, publicly signaled.
    # Splitting allows accurate attribution and separate
    # cross-theater fingerprint fields per partner.
    # ============================================
    'china_iran_axis': {
        'name': 'China → Iran (Axis Support)',
        'flag': '🇨🇳',
        'icon': '🛰️',
        'color': '#dc2626',
        'role': 'External Military Supporter — China (ISR / Logistics)',
        'description': (
            'China as active supporter of Iran. Sub-categorized across '
            'four dimensions: weapons transfer, ISR/satellite cooperation, '
            'dual-use components, and diplomatic cover. The ISR dimension '
            '(e.g. TEE-01B satellite, Emposat ground stations — FT Apr 2026) '
            'is particularly consequential as it enables kinetic targeting.'
        ),
        'keywords': [
            # China → Iran — weapons / hardware
            'china iran missiles', 'china ships missiles iran',
            'china manpads iran', 'chinese missiles iran',
            'china arms iran', 'china weapons iran',
            'china military aid iran', 'china supplies iran war',
            'china iran shipment', 'chinese shoulder fired iran',
            # China → Iran — ISR / satellite / space cooperation
            'china satellite iran', 'chinese satellite iran',
            'tee-01b', 'emposat', 'earth eye co',
            'chinese spy satellite iran', 'china ground station iran',
            'irgc chinese satellite', 'chinese imagery iran',
            'china targeting data iran', 'chinese isr iran',
            'china space cooperation iran', 'in-orbit transfer iran',
            'chinese satellite irgc', 'belt and road iran space',
            # China → Iran — dual-use
            'china dual use iran', 'china components iran',
            'china chemicals iran military', 'china fuel iran military',
            'china electronics iran', 'china semiconductor iran military',
            # China → Iran — diplomatic cover
            'china intelligence iran', 'beijing tehran military',
            'china iran military cooperation', 'china iran axis',
            'china backs iran', 'beijing backs tehran',
            'china shields iran un', 'china blocks iran sanctions',
            # ============================================================
            # China <-> Iran -- diplomatic mediation + pre-summit shuttle
            # + sanctions defiance (v1.1 May 17 -- Bloomberg May 5 Araghchi
            # Beijing visit; precedes Trump-Xi summit by 1 week)
            # ============================================================
            # Iran FM Beijing shuttle diplomacy
            'araghchi beijing', 'araghchi china', 'araghchi wang yi',
            'iran fm beijing', 'iran fm china', 'iran foreign minister beijing',
            'iran foreign minister china', 'wang yi araghchi',
            'wang yi iran', 'china foreign minister iran',
            'beijing meeting iran', 'beijing talks iran',
            'iran china talks', 'tehran beijing diplomacy',
            # China mediator positioning re: Iran
            'china mediator iran', 'beijing mediator iran',
            'china brokered iran', 'beijing brokered iran',
            'china brokered ceasefire iran', 'china secured iran acceptance',
            'china pushed iran ceasefire', 'last minute china iran',
            'china diplomatic push iran', 'beijing diplomatic push iran',
            # Pre-summit shuttle dynamics (China positioning between Iran + Trump)
            'pre-summit china iran', 'pre trump summit iran',
            'before trump xi summit', 'before xi trump summit',
            'china shuttle iran', 'iran briefs china',
            'iran briefs beijing', 'china between iran trump',
            'china straddle iran trump', 'xi trump summit iran',
            # China sanctions defiance / refiner protection
            'china defies sanctions iran', 'china unprecedented defiance',
            'china ignores us sanctions iran', 'china refiner sanctions',
            'china protects refiners', 'teapot refiners china iran',
            'china orders companies ignore sanctions', 'china private refiners',
            'china refiners iranian oil', 'sanctions defiance china iran',
            # US asks of China re: Hormuz / Iran
            'bessent china hormuz', 'us asks china hormuz',
            'china mediate hormuz', 'china open hormuz',
            'escort ships hormuz china', 'china escort operation',
            'china pressure iran hormuz', 'us pressure china iran',
            # Arabic / Farsi / Chinese
            'الصين تسلح إيران', 'الصين تدعم إيران',
            'چین ایران موشک', 'چین ماهواره ایران',
            'وانگ یی', 'عراقچی پکن', 'پکن میانجی',
            '王毅', '阿拉格齐', '中国调解伊朗',
        ],
        'baseline_statements_per_week': 3,
    },

    'russia_iran_axis': {
        'name': 'Russia → Iran (Axis Support)',
        'flag': '🇷🇺',
        'icon': '🚀',
        'color': '#dc2626',
        'role': 'External Military Supporter — Russia (Launch / Arms / Coordination / Mediation)',
        'description': (
            'Russia as active supporter of Iran. Sub-categorized across '
            'five dimensions: launch partnership (Russian rockets carrying '
            'Iranian satellites), arms/hardware, intelligence sharing, '
            'strategic coordination, and diplomatic / mediation cover '
            '(top-level meetings, UN Security Council vetoes, mediation '
            'channel substitution when other tracks stall). Russia has '
            'launched several Iranian satellites in recent years, provides '
            'targeting data for IRGC strikes on US installations, and '
            'increasingly provides diplomatic cover at the UN.'
        ),
        'keywords': [
            # Russia → Iran — launch partnership / space
            'russia launches iranian satellite', 'russian rocket iran',
            'russia iran satellite launch', 'soyuz iran satellite',
            'iranian satellite russian launch', 'noor russia launch',
            # Russia → Iran — intelligence / targeting
            'russia satellite iran', 'russia targeting iran',
            'russia intelligence iran', 'russia helps iran',
            'russia iran targeting us ships', 'russia satellite irgc',
            'russia targets us iran', 'russian targeting data iran',
            'russia satellite imagery iran', 'satellite imagery warship',
            'russia warship locations iran',
            # Russia → Iran — arms / hardware
            'russia arms iran', 'russia weapons iran',
            'russia supplies iran', 'russia iran military supplies',
            'russia air defense iran', 'russian s-400 iran',
            'russian jets iran', 'sukhoi iran',
            'advanced drones russia iran', 'shahed russia iran',
            'russia drone delivery iran',
            # Russia → Iran — strategic coordination
            'moscow tehran military', 'russia iran military coordination',
            'russia backs iran war', 'russia iran cooperation war',
            'russia food aid iran', 'russia nonlethal iran',
            'russia iran defense pact', 'comprehensive partnership iran russia',
            # ── v2.4 — TOP-LEVEL DIPLOMATIC COORDINATION (Apr 2026) ──
            # Single-word + short-phrase triggers that match real article text.
            # NYT writes "Abbas Araghchi ... met with President Vladimir V Putin"
            # so "araghchi putin" as adjacent text rarely appears -- need both
            # standalone names + short phrases that DO appear adjacent.
            'araghchi',           # Foreign Minister name (rare in non-coordination context)
            'mojtaba khamenei',   # New supreme leader - names appear adjacent
            'mojtaba',            # Standalone (only one Mojtaba in this domain)
            'iran foreign minister',
            'iranian foreign minister',
            'iran fm',
            'foreign minister moscow',
            'foreign minister russia',
            'foreign minister putin',
            # ── v2.4 — UN / DIPLOMATIC COVER ──
            'russia veto', 'russia vetoes', 'russia vetoed',
            'hormuz resolution', 'hormuz veto',
            'vetoing a resolution', 'diplomatic cover for iran',
            'russia un cover', 'russia security council iran',
            # ── v2.4 — URANIUM / NUCLEAR HANDOVER ──
            'take iranian uranium', 'take that uranium',
            'iranian uranium', 'uranium russia',
            'kremlin uranium', 'iranian stockpile',
            'enriched uranium russia', 'readiness to take',
            # ── v2.4 — CASPIAN TRADE WORKAROUND ──
            'caspian sea', 'caspian trade', 'caspian shipping',
            'caspian transit', 'via the caspian',
            # ── v2.4 — MEDIATION SUBSTITUTION ──
            'moscow mediation', 'putin mediates',
            'russia mediation', 'russia broker',
            'phased approach hormuz', 'reopening the strait of hormuz',
            'phased hormuz', 'mediation channel',
            'witkoff', 'kushner pakistan',
            'called off the trip', 'cancelled the trip',
            'trump abruptly called', 'trump cancels iran',
            'pakistan and oman', 'pakistan talks',
            # ── v2.4 — INTELLIGENCE / WEAPONS SUPPLY (specific) ──
            'satellite imagery showing', 'warships and military',
            'advanced drones to iran', 'deliver advanced drones',
            'shahed flow', 'uranium and shahed',
            # Arabic / Farsi
            'روسيا تدعم إيران', 'روسیه ایران حمایت',
            'پرتاب ماهواره ایرانی روسیه',
            'عراقچی', 'مجتبی خامنه‌ای',  # Araghchi / Mojtaba Khamenei
            'وتو روسيا',                     # Russia veto
        ],
        'baseline_statements_per_week': 3,
    },

    'israel_iran': {
        'name': 'Israel (re: Iran)',
        'flag': '🇮🇱',
        'icon': '🔷',
        'color': '#3b82f6',
        'role': 'Adversary / Strike Actor',
        'description': 'Israeli government and IDF — strike posture, shadow war ops, nuclear red lines',
        'keywords': [
            # Direct kinetic / strike language
            'israel iran', 'israel strikes iran', 'idf iran',
            'netanyahu iran', 'israel nuclear iran', 'israel attack iran',
            'israel warns iran', 'israel threatens iran',
            'israel operation iran', 'f-35 iran', 'israeli jets iran',
            'dimona', 'natanz israel', 'israel iran nuclear',
            'israel operation rising lion',
            # Shadow war / covert operations (v2.1)
            'mossad iran', 'mossad operation iran',
            'israel sabotage iran', 'explosion iran israel',
            'iran scientist killed', 'iran nuclear scientist assassinated',
            'israel all options iran', 'israel red line iran',
            'israel preemptive iran', 'israel strike capability iran',
            'iran enrichment israel', 'israel 90 percent iran',
            'israel weapons grade iran', 'israel prevent iran bomb',
            'gallant iran', 'katz iran', 'israel defense minister iran',
            'israel will not allow iran nuclear',
            'israel iran deal opposition', 'israel opposes iran deal',
            'iran deal bad for israel', 'israel nuclear threshold iran',
            # Hebrew
            'מוסד איראן', 'ישראל קו אדום', 'ישראל מניעה איראן',
            'ישראל איראן', 'צה"ל איראן', 'ישראל תוקפת',
            # Arabic
            'إسرائيل إيران', 'الغارات الإسرائيلية على إيران',
            'إسرائيل تضرب إيران', 'الموساد إيران',
            'إسرائيل الخط الأحمر النووي', 'إسرائيل تعارض الاتفاق',
        ],
        'baseline_statements_per_week': 12,
    },
    'us_iran': {
        'name': 'US / CENTCOM (re: Iran)',
        'flag': '🇺🇸',
        'icon': '🛡️',
        'color': '#2563eb',
        'role': 'Adversary / Strike Actor',
        'description': 'US military, Trump, and government — strike posture, deal signals, Iran pressure',
        'keywords': [
            # Military / CENTCOM
            'us strikes iran', 'us attack iran', 'centcom iran',
            'us iran war', 'pentagon iran', 'us military iran',
            'us iran operation', 'us forces iran', 'b-2 iran',
            'carrier iran', 'b-52 iran', 'us bombers iran',
            'us carrier strike group iran', 'us destroys iran',
            # Trump direct statements (v2.1)
            'trump iran', 'trump warns iran', 'trump threatens iran',
            'trump iran deal', 'trump maximum pressure iran',
            'trump bomb iran', 'trump attack iran',
            'trump iran nuclear', 'trump iran sanctions',
            'trump iran 60 days', 'trump iran ultimatum',
            'trump iran letter', 'trump envoy iran',
            'steve witkoff iran', 'witkoff iran deal',
            'rubio iran', 'rubio iran deal', 'rubio iran sanctions',
            # Deal / diplomatic pressure
            'us iran deal', 'us iran nuclear deal', 'us iran talks',
            'us iran negotiations', 'us iran agreement',
            'us iran sanctions', 'snapback iran',
            # ── v1.5.0 (May 24, 2026) Trump Truth Social deal framing ──
            'trump truth social iran', 'trump truth iran deal',
            'trump post iran deal', 'trump iran deal truth social',
            'trump iran largely negotiated', 'largely negotiated iran',
            'trump iran final details', 'trump iran final agreement',
            'trump iran peace deal', 'trump iran peace agreement',
            'trump iran framework', 'trump iran hormuz reopen',
            'trump iran hormuz', 'trump iran heu',
            'us demands iran heu', 'us demands iran dismantle',
            'us iran natanz fordow', 'us iran nuclear sites dismantle',
            'witkoff iran shuttle', 'witkoff iran mediation',
            'us formal response iran', 'us response iran proposal',
            'us iran 14-clause framework', 'us iran mou',
            'us iran memorandum understanding',
            # Arabic
            'القوات الأمريكية في إيران', 'سنتكوم إيران',
            'الضربات الأمريكية على إيران', 'ترامب إيران',
            'ترامب يهدد إيران', 'أمريكا إيران نووي',
        ],
        'baseline_statements_per_week': 10,
    },
}


# ============================================
# REPORTING ACTOR DOWNGRADE
# ============================================
# iran_gov and iran_people report ON events more than threaten.
# israel_iran and us_iran are adversaries — their language about
# Iran is reporting/analysis, not Iran-directed threats.
REPORTING_ACTORS = {'iran_gov', 'iran_people', 'israel_iran', 'us_iran'}

REPORTING_LANGUAGE = [
    'condemns', 'condemned', 'denounces', 'denounced',
    'calls on', 'calls for', 'urges', 'urged',
    'protests', 'mourns', 'condolences',
    'in response to', 'following the attack',
    'expressed concern', 'deeply concerned',
    'according to', 'reports that', 'confirms that',
    'iran says it will', 'iran claims', 'iran denies',
    'يستنكر', 'استنكر', 'يدين', 'أدان',
    'في أعقاب', 'بعد الهجوم',
    'محکوم می‌کند', 'واکنش نشان داد',
]


# ============================================
# THREAT VECTORS
# ============================================

# Vector 1: IRGC Direct (operation announcements, numbered waves, direct strikes)
IRGC_DIRECT_TRIGGERS = {
    5: [
        'operation true promise', 'wave of attacks iran',
        'irgc launches missiles', 'irgc fires ballistic',
        'iran ballistic missile strike', 'iran drone swarm',
        'iran direct attack', 'iran strikes israel',
        'iran strikes us', 'iran strikes base',
        'عملية الوعد الصادق', 'الموجة الصاروخية', 'موجة صاروخية', 'موجة من الصواريخ',
        'سپاه موشک شلیک',
        'حمله مستقیم ایران',
    ],
    4: [
        'irgc operation announced', 'irgc on full alert',
        'quds force deployed', 'iran readying strike',
        'iran strike imminent', 'iran military exercise',
        'iran missile test', 'iran threatens direct attack',
        'iran warns of consequences', 'iran prepares response',
        'سپاه آماده', 'فيلق القدس ينتشر',
        'إيران تستعد للرد',
    ],
    3: [
        'irgc warns', 'quds force warns', 'iran will respond',
        'iran retaliation', 'iran red line crossed',
        'iran will not tolerate', 'we will strike',
        'resistance axis will respond',
        'سپاه هشدار داد', 'الحرس الثوري يحذر',
        'إيران ستنتقم', 'محور المقاومة سيرد',
    ],
    2: [
        'irgc statement', 'iran military statement',
        'iran military drill', 'iran defense posture',
        'iran arms shipment', 'iran weapons transfer',
        'بیانیه سپاه', 'بیانیه نظامی ایران',
        'بيان الحرس الثوري',
    ],
    1: [
        'irgc', 'quds force', 'revolutionary guard',
        'iran military', 'iran missile', 'iran drone',
        'سپاه', 'فيلق القدس', 'حرس الثوري',
    ],
}

# Vector 2: Proxy Activation (computed from Redis cross-theater data — see function below)
# Trigger levels computed dynamically in _compute_proxy_activation_index()

# Vector 3: Nuclear Escalation
NUCLEAR_TRIGGERS = {
    # ══ REBUILT Sep 2026 -- DIRECTIONAL ═══════════════════════════════════
    # THE BUG: this ladder conflated "Iran's nuclear POSTURE" with "events
    # involving Iran's nuclear FACILITIES". L4 contained 'natanz attacked',
    # 'fordow attacked', 'iran nuclear facility struck' -- Iran being ATTACKED.
    # Under Operation Epic Fury that is the dominant news story, so the vector
    # sat at L4 permanently, which is exactly the GPI's nuclear threshold. The
    # platform was reading inbound kinetic action as Iranian intent. Being
    # bombed is not signalling; the causality runs the other way.
    #
    # WHY IRAN IS NOT RUSSIA: Russia's fault was too much signal from too
    # little -- constant nuclear rhetoric that means nothing, so the job was
    # filtering. Iran's is the inverse. A state that formally denies pursuing
    # weapons does not DO nuclear rhetoric; officials say "we have no
    # intention". So there is little to filter and the real indicators are not
    # statements at all. They are DOCTRINE-BOUNDARY MOVES, SAFEGUARDS ACCESS,
    # ENRICHMENT THRESHOLDS and WEAPONISATION-ADJACENT WORK -- administrative
    # and technical acts, individually deniable, that no one announces.
    #
    # This ladder now scores ONLY outbound Iranian posture. Attacks on Iranian
    # nuclear infrastructure moved to NUCLEAR_INBOUND_TRIGGERS below: still a
    # real and important signal, but a KINETIC one, and it must not masquerade
    # as Iranian nuclear signalling.

    # ── L5: weaponisation, or a declared change of nuclear status. ──
    5: [
        'iran nuclear bomb', 'iran nuclear weapon ready',
        'iran weaponizes uranium', 'iran nuclear breakout',
        'iran has nuclear weapon', 'iran detonates',
        'iran nuclear test', 'iran withdraws from npt',
        'iran leaves npt', 'iran npt withdrawal',
        '\u0627\u06cc\u0631\u0627\u0646 \u0628\u0645\u0628 \u0647\u0633\u062a\u0647\u200c\u0627\u06cc',
        '\u0625\u064a\u0631\u0627\u0646 \u062a\u0645\u062a\u0644\u0643 \u0642\u0646\u0628\u0644\u0629 \u0646\u0648\u0648\u064a\u0629',
    ],

    # ── L4: DOCTRINE BOUNDARY + WEAPONS-GRADE THRESHOLD.
    #        The fatwa is the single highest-value signal available here: it is
    #        a religious-legal story, not a military one, and revisiting it
    #        would precede any technical move. Safeguards withdrawal is where a
    #        decision shows up administratively before it shows up physically.
    4: [
        'iran 90 percent enrichment', 'iran weapons grade',
        'iran weapons-grade uranium', 'enriched to 90',
        'fatwa revisited', 'fatwa reconsidered', 'nuclear fatwa review',
        'khamenei fatwa nuclear', 'revise nuclear fatwa',
        'iran expels inspectors', 'expels iaea inspectors',
        'iran ends additional protocol', 'iran suspends cooperation iaea',
        'iaea cameras removed', 'iran bars inspectors',
        'iran undeclared material', 'undeclared nuclear material iran',
        'iran moves enriched stockpile', 'stockpile relocated iran',
        'parchin activity', 'neutron initiator', 'implosion testing iran',
        'hydrodynamic testing iran', 'warhead integration iran',
        'iran majlis nuclear bill', 'iran parliament nuclear law',
        '\u0627\u062e\u0631\u0627\u062c \u0628\u0627\u0632\u0631\u0633\u0627\u0646',
        '\u0637\u0631\u062f \u0627\u0644\u0645\u0641\u062a\u0634\u064a\u0646',
    ],

    # ── L3: threshold movement and declared intent short of weaponisation. ──
    3: [
        'iran nuclear threshold', 'iran breakout timeline',
        'iran breakout time', 'iran enrichment increased',
        'iran raises enrichment', 'iran 60 percent enrichment',
        'iran new centrifuges', 'iran advanced centrifuges installed',
        'iran nuclear ambiguity policy', 'iran reconsiders nuclear doctrine',
        'iran nuclear deterrent', 'iran may seek nuclear',
        'iran nuclear capability statement',
        '\u0622\u0633\u062a\u0627\u0646\u0647 \u0647\u0633\u062a\u0647\u200c\u0627\u06cc \u0627\u06cc\u0631\u0627\u0646',
        '\u0627\u0644\u062e\u0637 \u0627\u0644\u0623\u062d\u0645\u0631 \u0627\u0644\u0646\u0648\u0648\u064a',
    ],

    # ── L2: routine programme activity and diplomacy. Context, not signal. ──
    2: [
        'iran nuclear talks', 'iran nuclear negotiations',
        'iran nuclear deal', 'jcpoa', 'iran centrifuges',
        'iran enriches uranium', 'iran iaea', 'iaea iran report',
        'iran nuclear deal collapsed', 'snapback sanctions iran',
        '\u0645\u0630\u0627\u06a9\u0631\u0627\u062a \u0647\u0633\u062a\u0647\u200c\u0627\u06cc',
        '\u0645\u0641\u0627\u0648\u0636\u0627\u062a \u0646\u0648\u0648\u064a\u0629 \u0625\u064a\u0631\u0627\u0646',
    ],

    # ── L1: the programme exists. Standing descriptors, true every day. ──
    1: [
        'nuclear iran', 'iran nuclear', 'natanz', 'fordow',
        'arak reactor', 'iran enrichment', 'iran nuclear program',
        'iran uranium', 'iran nuclear facility', 'iran nuclear site',
        '\u0647\u0633\u062a\u0647\u200c\u0627\u06cc \u0627\u06cc\u0631\u0627\u0646',
        '\u0646\u0648\u0648\u064a \u0625\u064a\u0631\u0627\u0646',
    ],
}

# ── RUMINT GATING FOR THE NUCLEAR AXIS ──────────────────────────────────
# Telegram and Reddit are already merged into the SAME article pool as wire
# copy, with only a `source` field to tell them apart -- so they score on the
# same rungs. On most vectors that is acceptable and useful. On the nuclear
# axis it is not: a single anonymous Telegram post reading "Iran expels
# inspectors" would reach L4, which is the GPI's nuclear threshold and the
# platform's highest-stakes signal class.
#
# Rachel's RUMINT rule applies: corroboration before assertion. Persian-language
# channels and r/CredibleDefense are exactly where a fatwa-revision or
# doctrine-change rumour surfaces FIRST, so excluding them would lose the early
# warning -- but a rumour must not be able to move the axis on its own.
#
# THE RULE:
#   social-only match         -> capped at L3 (below the GPI threshold),
#                                reported as RUMINT with its sources named
#   >= RUMINT_CORROBORATION   -> may reach its natural level; independent
#     distinct social sources    channels saying the same thing is evidence
#   any non-social source     -> ungated; wire copy stands on its own
#
# Counted, labelled, never asserted. The signal is preserved and its
# provenance travels with it.

RUMINT_CORROBORATION = 3          # distinct social sources to lift the cap
RUMINT_SOCIAL_CAP    = 3          # max level a social-only match may reach

# Anchor sources: higher-confidence OSINT. One of these among the corroborating
# set is worth more than three anonymous channels agreeing with each other,
# which is how rumour cascades look from the outside.
RUMINT_ANCHORS = (
    'credibledefense', 'r/credibledefense', 'osintdefender',
    'clashreport', 'al-monitor', 'almonitor', 'iranintl', 'iran international',
    'bbcpersian', 'radiofarda', 'iranwire',
)


def _is_social_source(src):
    """True for Telegram channels and Reddit subs -- unverified by default."""
    s = str(src or '').lower()
    return (s.startswith('r/') or 'telegram' in s or s.startswith('@')
            or 'reddit' in s)


def _is_rumint_anchor(src):
    s = str(src or '').lower()
    return any(a in s for a in RUMINT_ANCHORS)


# ── INBOUND: attacks ON Iranian nuclear infrastructure ──────────────────
# Moved out of NUCLEAR_TRIGGERS Sep 2026. This is a real signal and a serious
# one -- striking a nuclear facility is an escalation event in its own right --
# but it is KINETIC and INBOUND. Scoring it as Iranian nuclear signalling
# inverts the causality and, during an active air campaign, pins the nuclear
# vector at threshold permanently on someone else's actions.
#
# Consumed by the kinetic vector. Kept separate so both readings stay
# available: "Iran's facilities were struck" and "Iran is moving toward a
# weapon" are different findings that happen to share vocabulary.
NUCLEAR_INBOUND_TRIGGERS = {
    5: [
        'natanz destroyed', 'fordow destroyed',
        'iran nuclear program destroyed', 'enrichment site destroyed',
    ],
    4: [
        'natanz attacked', 'fordow attacked', 'natanz struck', 'fordow struck',
        'iran nuclear facility struck', 'iran nuclear site struck',
        'strike on iranian nuclear', 'strikes iranian nuclear facilities',
        'iran enrichment halted', 'isfahan nuclear struck',
        '\u0646\u0637\u0646\u0632 \u062a\u0639\u0631\u0636 \u0644\u0647\u062c\u0648\u0645',
        '\u0641\u0631\u062f\u0648 \u062a\u0639\u0631\u0636 \u0644\u0647\u062c\u0648\u0645',
        '\u062a\u0623\u0633\u06cc\u0633\u0627\u062a \u0647\u0633\u062a\u0647\u200c\u0627\u06cc \u0627\u06cc\u0631\u0627\u0646 \u0645\u0648\u0631\u062f \u062d\u0645\u0644\u0647',
    ],
    3: [
        'threat to strike iranian nuclear', 'plans to strike nuclear sites',
        'targeting iranian nuclear', 'iran nuclear sites targeted',
    ],
}

# Vector 4: Domestic Pressure (regime stability signals)
DOMESTIC_TRIGGERS = {
    5: [
        'iran regime collapse', 'iran revolution',
        'iran government falls', 'iran uprising',
        'سقوط رژیم', 'انقلاب ایران',
        'انهيار النظام الإيراني',
    ],
    4: [
        'iran massive protests', 'iran widespread unrest',
        'iran security forces open fire', 'iran crackdown',
        'iran internet blackout', 'iran generals arrested',
        'اعتراضات گسترده ایران', 'سرکوب ایران',
        'احتجاجات واسعة في إيران',
    ],
    3: [
        'iran protests', 'iran demonstrations',
        'iran economic crisis', 'iran rial collapse',
        'iran fuel shortage', 'iran power cuts',
        'iran dissent', 'iran opposition',
        'اعتراض ایران', 'بحران اقتصادی',
        'احتجاجات إيران', 'الأزمة الاقتصادية الإيرانية',
    ],
    2: [
        'iran inflation', 'iran sanctions', 'iran economy',
        'iran currency', 'iran unemployment',
        'تورم ایران', 'تحریم‌های ایران',
        'اقتصاد إيران', 'العقوبات على إيران',
    ],
    1: [
        'iran economy', 'iran people', 'iran society',
        'iran civil', 'iran domestic',
        'مردم ایران', 'الشعب الإيراني',
    ],
}

# Vector 5: Regional Retaliation (Hormuz, Gulf states, energy infrastructure)
# Vector 6: Diplomatic Track (de-escalation signals — REDUCES pressure)
# Catches Araghchi shuttles, Pakistan/Oman/Russia mediation, Trump waivers,
# Witkoff envoy activity, JCPOA / nuclear deal language.
# v1.5.0 (May 24, 2026): Expanded for the May 22-24 "largely negotiated"
# weekend — Munir mediation shuttle, Trump Truth Social deal framing,
# 14-clause MOU framework, Hormuz reopening language, Natanz/Fordow/
# Isfahan dismantle demands, 440kg HEU stockpile concession framing.
DIPLOMATIC_TRIGGERS = {
    5: [
        # Active deal / agreement / FINAL framework
        'iran us deal signed', 'iran nuclear deal signed',
        'iran ceasefire signed', 'jcpoa restored',
        'iran agreement reached', 'iran us framework agreed',
        # ── v1.5.0 May 24 2026 — "largely negotiated" cycle ──
        'iran deal announced', 'iran us peace deal',
        'iran us peace agreement', 'iran peace agreement reached',
        'final understanding iran', 'iran us final agreement',
        'iran us deal finalized', 'iran nuclear agreement signed',
        'iran hormuz deal signed', 'hormuz reopening agreement',
        'iran dismantles natanz', 'iran dismantles fordow',
        'iran dismantles isfahan', 'iran surrenders heu',
        'iran heu stockpile surrendered', 'iran 440kg surrendered',
        'iran enrichment halted permanently',
        # ── v1.6.0 Jun 14 2026 — Islamabad MOU cycle (SIGNED/final; substring-robust) ──
        'mou signed', 'memorandum signed', 'mou is signed',
        'cessation of hostilities signed', 'cessation of hostilities agreement',
        'iran war ends', 'iran war over', 'iran war ended',
        'ending the iran war', 'end the iran war', 'war-ending agreement signed',
        'lifts naval blockade', 'naval blockade lifted', 'lifts the blockade',
        'blockade on iran lifted', 'iran blockade lifted',
        'frozen assets released', 'iran assets unfrozen',
        'iran nuclear program dismantled',
        # -- v1.7.0 Jun 18 2026 - June 16 MOU: all-fronts end-of-war (signed) --
        'end of war all fronts', 'end war on all fronts',
        'war on all fronts ends', 'all fronts ceasefire signed',
        'iran peace deal signed',
        'توافق ایران آمریکا', 'اتفاق نووي إيران أمريكا',
        'توافق نهایی ایران', 'اتفاق نهائي إيران أمريكا',
    ],
    4: [
        # -- v1.8.0 Oct 31 2026: the Qatar/Vance track (letter delivered Oct 26,
        #    Qatari mediators in Tehran Oct 30). Generic phrasing so it keeps
        #    working after this news cycle. --
        'vance letter', 'vance iran', 'vance offered', 'vance proposes',
        'direct talks proposal', 'offer of direct talks', 'qatar delivers letter',
        'mediators return to tehran', 'doha channel', 'rezaei vance',
        # Active negotiations / direct talks / framework momentum
        'araghchi pakistan', 'araghchi oman', 'araghchi russia',
        'iran second round talks', 'iran direct talks us',
        'iran nuclear deal talks', 'iran us negotiations',
        'witkoff iran', 'witkoff tehran', 'witkoff araghchi',
        'iran ceasefire negotiations', 'iran us second round',
        'us iran ceasefire talks', 'iran us framework',
        'pakistan iran us mediator', 'oman iran us mediator',
        # ── v1.5.0 May 24 2026 — Munir mediation + Trump framing ──
        'largely negotiated', 'iran deal largely negotiated',
        'iran us deal largely negotiated', 'final details iran deal',
        'iran us memorandum of understanding', 'iran 14-clause framework',
        'iran 14 clause mou', 'iran us framework agreement',
        # ── v1.6.0 Jun 14 2026 — Islamabad MOU cycle (active/imminent; substring-robust) ──
        'us-iran mou', 'iran-us mou', 'iran us mou', 'us iran mou', 'iran mou',
        'islamabad mou', 'islamabad memorandum', 'memorandum of understanding',
        'sign the mou', 'mou signing', 'mou draft', 'mou framework',
        'open to all', 'hormuz strait open', 'strait of hormuz open',
        'hormuz reopen', 'reopening the strait', 'reopen the strait', 'reopen hormuz',
        'cessation of hostilities',
        'qatari negotiators', 'qatar negotiators', 'qatari delegation',
        'qatari mediation', 'qatari mediators',
        'dilute highly enriched', 'dilute enriched uranium', 'dilute heu',
        'uranium dilution', 'heu dilution', 'no new enrichment',
        'enrich no new uranium', 'enrichment freeze', 'nuclear commitments',
        'frozen assets', 'assets unfrozen', 'asset release',
        'waive oil sanctions', 'waive iran sanctions', 'oil sanctions waived',
        'iran sanctions waiver',
        'war ending agreement', 'war-ending agreement', 'war ending accord',
        'war-ending accord', '60-day framework', '60-day period',
        '60 day negotiation', '60-day negotiation',
        'مذكرة تفاهم', 'وقف الأعمال العدائية',
        'iran us framework progress', 'iran us draft agreement',
        'iran us draft proposal', 'iran formal response',
        'us formal response iran', 'iran proposal trump',
        'iran handed proposal pakistan', 'iran mou pakistan',
        'pakistan delivers iran proposal', 'pakistan delivered iran proposal',
        # Munir-specific (Pakistan army chief, lead mediator)
        'munir tehran', 'munir iran', 'munir pezeshkian',
        'asim munir iran', 'asim munir tehran',
        'field marshal munir iran', 'munir mediates iran',
        'munir mediation iran', 'munir shuttle iran',
        'munir departs tehran', 'munir leaves tehran',
        'pakistan army chief tehran', 'pakistan army chief iran',
        # Pezeshkian + Qalibaf negotiation roles
        'pezeshkian munir', 'qalibaf munir', 'qalibaf negotiations',
        'qalibaf mediates iran', 'pezeshkian negotiations',
        'iran pakistan diplomatic breakthrough',
        'encouraging progress iran', 'final understanding talks',
        'trend toward rapprochement', 'rapprochement iran us',
        # Trump Truth Social framing (key source per Coco)
        'trump truth social iran deal', 'trump truth social iran',
        'trump iran deal post', 'trump announces iran deal',
        'trump iran deal close', 'trump iran deal imminent',
        'trump iran agreement near',
        # -- v1.7.0 Jun 18 2026 - June 16 MOU framework clauses (promised) --
        'all fronts ceasefire', 'ceasefire on all fronts',
        'reconstruction fund', 'iran reconstruction fund',
        '300 billion reconstruction', '300b reconstruction', 'rehabilitation fund iran',
        'treasury waiver', 'treasury issues waiver', 'ofac waiver iran',
        'unsc binding', 'unsc resolution iran', 'security council binding',
        'binding final deal', 'un security council iran deal',
        '30-day withdrawal', 'thirty day withdrawal',
        'us forces withdraw iran', 'us withdraws from iran',
        'iran clears mines', 'iran agrees clear mines', 'clear gulf mines',
        'demine hormuz', 'demine the gulf', 'restore gulf traffic',
        'مذاکرات ایران آمریکا', 'مفاوضات إيران أمريكا',
        'توافق چارچوبی ایران', 'اتفاق إطار إيران',
        'پیشرفت چشمگیر', 'تقدم مشجع',
    ],
    3: [
        # Mediator activity
        'pakistan mediates iran', 'oman mediates iran',
        'russia mediates iran', 'pakistan brokers iran',
        'envoy visits tehran', 'us envoy iran', 'iran nuclear envoy',
        'islamabad iran us', 'oman shuttle iran',
        'iran nuclear talks resume', 'iran nuclear talks restart',
        'trump extends iran ceasefire', 'trump 90-day waiver',
        'trump iran ceasefire extension', 'jones act waiver',
        'us extends iran ceasefire', 'iran ceasefire extension',
        'iran nuclear envoy', 'special envoy iran',
        # ── v1.5.0 May 24 2026 — sustained mediation tempo ──
        'pakistan iran us shuttle', 'pakistan iran us channel',
        'qatar iran us mediator', 'qatar mediates iran',
        'pakistan multination iran us', 'pakistan facilitates iran us',
        'pakistan iran us facilitation',
        'pakistan iran us channel open', 'islamabad iran us shuttle',
        'iran us back channel', 'iran us backchannel active',
        'witkoff envoy iran', 'witkoff mediation iran',
        'us envoy iran mediation', 'iran sticking points',
        'iran us sticking points', 'iran us negotiating progress',
        'iran us framework draft', 'iran nuclear framework discussion',
        'iran hormuz negotiations', 'hormuz reopening talks',
        # ── v1.6.0 Jun 14 2026 — MOU mediation tempo (substring-robust) ──
        'qatar shuttle', 'qatari shuttle', 'qatar mediates',
        'mou negotiations', 'mou talks', 'memorandum talks',
        'could be signed', 'deal could be signed',
        'dilution talks', 'sanctions relief', 'assets negotiation',
        'پاکستان وساطت', 'وساطة باكستانية',
        'قناة دبلوماسية إيرانية أمريكية',
    ],
    2: [
        # Diplomatic push
        'iran nuclear talks', 'iran nuclear negotiations',
        'iran us diplomacy', 'iran nuclear diplomacy',
        'iran diplomatic outreach', 'iran ceasefire offer',
        'pakistan iran diplomacy', 'oman iran diplomacy',
        'tehran offers talks', 'iran open to talks',
        # ── v1.5.0 May 24 2026 — softer signaling ──
        'iran us trend rapprochement', 'iran nuclear program negotiations',
        'iran multinational diplomatic effort',
        'iran us message exchange', 'iran us proposal exchange',
        'iran us draft proposal exchange', 'iran us interlocutor',
        'مذاکرات هسته‌ای ایران', 'دبلوماسية إيرانية',
    ],
    1: [
        # Background diplomatic mentions
        'iran diplomacy', 'jcpoa', 'iran deal',
        'iran nuclear program negotiation',
        # ── v1.5.0 May 24 2026 ──
        'iran us talks ongoing', 'iran proposal ongoing',
        'iran mediator', 'iran us channel',
        'دیپلماسی ایران', 'دبلوماسية إيران',
    ],
}


# ════════════════════════════════════════════════════════════════════════
# DE-ESCALATION CONTRADICTION TRIGGERS  (v1.7.0 - Jun 18 2026)
# ------------------------------------------------------------------------
# Signals that CONTRADICT the MOU's "end of war on ALL fronts incl. Lebanon"
# clause. These do NOT add escalation on their own - they CAP how deep the
# diplomatic de-escalation modifier may read (soft cap: -1 level), because a
# live contradiction means the all-fronts off-ramp is less real than the deal
# text claims. Doctrine: "contradiction is often a clue."
#
# Two families:
#   israel_lebanon  - Israel rejecting / undercutting the Lebanon-front
#                     ceasefire (incl. ongoing Israeli kinetic action in Lebanon)
#   syria_hezbollah - third-party pressure on the Lebanon front: advocacy or
#                     action urging Syria to move against Hezbollah
#
# Gating (applied in the scan, not here): the soft cap fires only when 2+
# articles match across these families ("convergence of one source is an echo").
# Because the cap subtracts from diplomatic_max, it is harmless when no
# de-escalation is present (max(0, 0 - 1) == 0).
# ════════════════════════════════════════════════════════════════════════
DEESCALATION_CONTRADICTION_TRIGGERS = {
    'israel_lebanon': [
        'israel will not leave lebanon', 'israel stays in lebanon',
        'israel remains in lebanon', 'idf remains in lebanon',
        'idf stays in lebanon', 'israel rejects lebanon withdrawal',
        'israel refuses lebanon withdrawal', 'no israeli withdrawal lebanon',
        'israel continues operations lebanon', 'israel kills four in lebanon',
        'israel strikes lebanon', 'israel attacks lebanon',
        'israeli strike lebanon', 'israeli strikes lebanon',
        'israel kills in lebanon', 'israel bombs lebanon',
        # -- v1.7.1 (Jun 18 2026): Tehran-side all-fronts contradiction (Araghchi pattern) --
        # Iran itself saying the war will not end while Israel remains in Lebanon
        # is the cleanest statement of the all-fronts contradiction -- count it.
        'israel halting lebanon', 'halting lebanon attacks',
        'israel halt lebanon', 'war will not end without israel',
        'israel occupation lebanon', 'israeli occupation lebanon',
        'israel continues lebanon attacks', 'israel lebanon occupation',
    ],
    'syria_hezbollah': [
        'take care of hezbollah', 'syria take care of hezbollah',
        'syria should take care of hezbollah', 'syria come in and take care',
        'syria to take care of hezbollah', 'syria handle hezbollah',
        'syria against hezbollah', 'syria move against hezbollah',
        'syria confront hezbollah', 'syria disarm hezbollah',
        'syria deal with hezbollah', 'trump syria hezbollah',
        'syrian forces against hezbollah', 'syria troops hezbollah',
        'syria deploy against hezbollah',
    ],
}


# ════════════════════════════════════════════════════════════════════════
# IMPLEMENTATION MILESTONE TRIGGERS  (v1.7.0 - Jun 18 2026)
# ------------------------------------------------------------------------
# DELIVERED (not merely promised) de-escalation events. The MOU *promising*
# sanctions relief is a framework signal; Treasury *issuing* the waiver is an
# implementation milestone. These do NOT change the score (Coco's call: trust
# the diplomatic keywords for depth). They set the de_escalation_maturity TAG
# used by the analyst layer (BLUF/GPI prose) so a *promised* outcome is never
# narrated as an *achieved* one. The deepest "war is structurally over" framing
# waits for milestones here; if the 60-day track stalls, they simply never fire
# (absence stays honest).
# ════════════════════════════════════════════════════════════════════════
IMPLEMENTATION_MILESTONE_TRIGGERS = {
    'sanctions_relief_delivered': [
        'treasury waiver issued', 'sanctions waiver granted',
        'iran sanctions lifted', 'oil sanctions lifted',
        'sanctions formally lifted', 'iran sanctions removed',
        'ofac iran waiver issued',
    ],
    'funds_released': [
        'iran funds released', 'frozen funds released',
        'iran assets released', 'reconstruction fund disbursed',
        'reconstruction funds disbursed', 'iran assets returned',
    ],
    'hormuz_reopened': [
        'hormuz reopened', 'strait of hormuz reopened',
        'gulf traffic restored', 'gulf shipping restored',
        'mines cleared hormuz', 'iran mines cleared',
    ],
    'forces_withdrawn': [
        'us forces withdrawn iran', 'us troops withdrawn iran',
        'us withdrawal complete', 'forces withdrawn from gulf',
    ],
}


REGIONAL_TRIGGERS = {
    5: [
        'iran closes hormuz', 'iran blockades hormuz',
        'iran attacks saudi', 'iran attacks uae',
        'iran gulf state attack', 'iran oil field attack',
        'iran attacks qatar', 'iran gulf war',
        'ایران تنگه هرمز را می‌بندد',
        'إيران تغلق مضيق هرمز',
    ],
    4: [
        'iran threatens hormuz', 'iran mining hormuz',
        'iran threatens gulf', 'iran threatens saudi',
        'iran oil embargo', 'iran energy attack',
        'iran attacks tanker', 'iran seizes ship',
        'ایران تهدید هرمز', 'إيران تهدد بإغلاق هرمز',
        'إيران تهاجم ناقلة',
    ],
    3: [
        'iran hormuz warning', 'iran gulf tension',
        'iran saudi tension', 'iran uae tension',
        'iran energy weapon', 'iran oil threat',
        'iran shipping disruption',
        'هشدار هرمز', 'تنش خلیج فارس',
        'تحذير مضيق هرمز', 'توتر الخليج',
    ],
    2: [
        'hormuz tension', 'gulf iran', 'iran gulf',
        'iran shipping', 'iran tanker',
        'هرمز', 'خلیج فارس', 'مضيق هرمز',
    ],
    1: [
        'strait of hormuz', 'persian gulf', 'gulf',
        'hormuz', 'iran energy', 'iran oil',
        'تنگه هرمز', 'خلیج', 'النفط الإيراني',
    ],
}

# Operation True Promise detection — numbered wave language
# Dec 24 2026: the old list matched the Persian/Arabic word for "wave" as a
# substring, so "موجود" (exists), "موجع" (painful), a flu wave and a
# "spiritual wave" all counted as missile waves (28 "signals", 0 real wave
# announcements on Dec 24). Named-operation phrases still count on their own;
# a bare "wave" word now counts only as a whole word, next to a military term,
# and never in a non-military context. See _otp_hits().
OPERATION_TRUE_PROMISE_PATTERNS = [
    'operation true promise', 'true promise', 'وعده صادق', 'عملیات وعده صادق',
    'عملية الوعد الصادق', 'الوعد الصادق',
]
_OTP_WAVE_RX = re.compile(
    r'\bwave\s+(?:no\.?\s*)?\d{1,3}\b|\b(?:new|fresh|another|second|third|latest) wave of (?:missile|drone|strike|attack)s?'
    r'|(?<![\u0600-\u06FF])(?:ال)?موجة(?![\u0600-\u06FF])'
    r'|(?<![\u0600-\u06FF])موج(?![\u0600-\u06FF])', re.IGNORECASE)
_OTP_MILITARY_RX = re.compile(
    r'missile|drone|strike|attack|launch|irgc|barrage|ballistic|rocket|'
    r'موشک|پهپاد|حمله|سپاه|شلیک|عملیات|'
    r'صاروخ|صواريخ|مسيرة|مسيّرة|هجوم|ضربة|الحرس|إطلاق|عملية', re.IGNORECASE)
_OTP_NOT_MILITARY_RX = re.compile(
    r'flu|influenza|covid|corona|heat ?wave|cold ?wave|protest|price|inflation|'
    r'آنفولانزا|کرونا|گرما|سرما|اعتراض|معنوی|گرانی|تورم|'
    r'إنفلونزا|كورونا|موجة حر|موجة الحر|موجة برد|موجة البرد|احتجاج|غلاء', re.IGNORECASE)


def _otp_hits(text):
    """Operation True Promise phrases in one article's text. Named-operation
    phrases count as is; a 'wave' word counts only as a whole word beside a
    military term and outside a non-military context."""
    hits = [p for p in OPERATION_TRUE_PROMISE_PATTERNS if p in text]
    if hits:
        return hits
    m = _OTP_WAVE_RX.search(text)
    if m and _OTP_MILITARY_RX.search(text) and not _OTP_NOT_MILITARY_RX.search(text):
        return [m.group(0)]
    return []


# Proxy activation language — Iran directing proxies
PROXY_DIRECTIVE_LANGUAGE = [
    'on orders from iran', 'directed by iran', 'iran ordered',
    'at iran direction', 'iran commanded', 'quds force ordered',
    'irgc directed', 'iran activated', 'iran green light',
    'resistance axis coordinated', 'axis of resistance activates',
    'بأوامر إيران', 'بتوجيه إيران', 'الحرس الثوري وجّه',
    'تنسيق المحور', 'به دستور ایران', 'با هماهنگی سپاه',
]

# ── Iran coordination default (Dec 24 2026, Rachel's rule) ──
# IRGC coordination of Hezbollah, the Houthis (and Kataib Hezbollah) is the
# DEFAULT. The coordination banner falls only if (a) all proxy fronts are
# quiet, or (b) Hezbollah or the Houthis explicitly break with Iran. A break
# counts only when 2+ outlets report it, or the group's own outlet does --
# one keyword match is never enough.
_BREAK_GROUPS = {
    'hezbollah': {
        'name': 'Hezbollah',
        'rx': re.compile(r"(?<!kataib )(?<!kata'ib )(?<!kata\u2019ib )\b(?:hezbollah|hizbullah|hizballah)\b|(?<!كتائب )حزب الله"),
        'official': ('almanar', 'al-manar', 'al manar', 'المنار'),
    },
    'houthis': {
        'name': 'the Houthis',
        'rx': re.compile(r"\bhouthis?\b|\bansar ?allah\b|الحوثي|أنصار الله|انصار الله"),
        'official': ('saba.ye', 'saba news', 'sabanew', 'almasirah', 'al-masirah', 'al masirah', 'المسيرة'),
    },
}
_BREAK_RX = re.compile(
    r"\b(?:breaks?|broke|breaking) (?:away )?(?:with|from) (?:iran|tehran)\b"
    r"|\bsplits? (?:with|from) (?:iran|tehran)\b"
    r"|\bdistanc(?:e|es|ed|ing) (?:itself|themselves) from (?:iran|tehran)\b"
    r"|\b(?:cuts?|severs?|severed|cutting|severing) (?:its |their )?ties (?:with|to) (?:iran|tehran)\b"
    r"|\bdisavows? (?:iran|tehran)\b"
    r"|\bdef(?:ies|ied|y) (?:iran|tehran)\b"
    r"|ينأى بنفسه عن إيران|نأى بنفسه عن إيران|فك (?:الارتباط|ارتباطه|ارتباطها) (?:مع |ب)إيران"
    r"|قطع (?:العلاقات|علاقاته|علاقاتها) مع إيران|الانفصال عن إيران|انشقاق عن إيران"
)
# Denials, questions, calls and hypotheticals are not breaks.
_BREAK_NOT_RX = re.compile(
    r"\b(?:den(?:y|ies|ied)|refutes?|rejects? reports?|rumou?rs?|false|fake|no break|not break"
    r"|never break|won'?t break|will not break|urges?|urged|calls? on|called on|demands?|must|should"
    r"|could|may|might|would|pressure[sd]? (?:on )?|push(?:es|ed)? (?:for|to)|if )\b"
    r"|ينفي|نفى|تنفي|شائعات|يطالب|تطالب|يجب|\?"
)
# Phrases that every proxy statement uses; sharing them is not evidence.
_GENERIC_SYNC_PHRASES = {'in response to', 'in retaliation', 'in retaliation for', 'in solidarity',
                         'the zionist enemy', 'the american enemy', 'resistance'}


def _article_outlet(article):
    title = str(article.get('title', '') or '')
    if ' - ' in title:
        tail = title.rsplit(' - ', 1)[1].strip().lower()
        if 0 < len(tail) <= 40:
            return tail
    url = str(article.get('url', '') or article.get('link', '') or '')
    try:
        host = urllib.parse.urlparse(url).netloc.lower()
        if host.startswith('www.'):
            host = host[4:]
        if host and 'news.google' not in host:
            return host
    except Exception:
        pass
    return str(article.get('source', '') or '').strip().lower()


def _break_hits(article, text):
    """[(group_id, phrase)] for an article that reports Hezbollah or the
    Houthis breaking with Iran -- not a denial, question or call to."""
    m = _BREAK_RX.search(text)
    if not m:
        return []
    window = text[max(0, m.start() - 120): m.end() + 40]
    if _BREAK_NOT_RX.search(window):
        return []
    return [(gid, m.group(0)) for gid, g in _BREAK_GROUPS.items()
            if g['rx'].search(window)]


def _iran_coordination_state(proxy_detail, theatre_summary, actor_results):
    """Rachel's rule: coordination is assumed unless all fronts are quiet or
    Hezbollah / the Houthis break with Iran. Also says whether this scan
    shows FRESH signs, so the page can tell the default from new evidence."""
    proxy_detail = proxy_detail or {}
    theatre_summary = theatre_summary or {}
    actor_results = actor_results or {}
    try:
        def _lv(a):
            r = actor_results.get(a) or {}
            return int(r.get('escalation_level') or r.get('max_level') or 0)

        elevated = {k: int(v or 0) for k, v in (proxy_detail.get('elevated_proxies') or {}).items()}
        fronts = sorted(k for k, v in elevated.items() if v >= 2)
        proxy_actors = [a for a in IRAN_DIRECTED_PROXY_ACTORS if _lv(a) >= 2]
        quiet = not fronts and not proxy_actors

        # explicit breaks: 2+ outlets, or the group's own outlet
        by_group = {}
        for sig in theatre_summary.get('proxy_break_signals') or []:
            by_group.setdefault(sig['group'], []).append(sig)
        breaks = []
        for gid, sigs in by_group.items():
            outlets = sorted({s['outlet'] for s in sigs if s.get('outlet')})
            official = [o for o in outlets
                        if any(k in o for k in _BREAK_GROUPS[gid]['official'])]
            if len(outlets) >= 2 or official:
                breaks.append({'group': gid, 'name': _BREAK_GROUPS[gid]['name'],
                               'outlets': outlets[:5], 'official': bool(official),
                               'headline': sigs[0].get('title', '')[:140]})

        fresh = []
        directives = theatre_summary.get('proxy_directive_signals') or []
        if directives:
            fresh.append('directive language ("%s")' % str(directives[0].get('phrase', ''))[:50])
        shared = [p for p in (proxy_detail.get('shared_phrases') or [])
                  if str(p).strip().lower() not in _GENERIC_SYNC_PHRASES]
        if proxy_detail.get('synchronized_language') and shared:
            fresh.append('the same wording across proxy fronts ("%s")' % str(shared[0])[:40])
        if proxy_detail.get('shared_target_convergence'):
            fresh.append('proxies naming the same targets')
        if len(proxy_actors) >= 2:
            fresh.append('%d of the 3 proxy groups active in this scan' % len(proxy_actors))

        names = ' and '.join(b['name'] for b in breaks)
        if breaks:
            status, active = 'break', False
            text = ('%s broke with Iran publicly, so coordination is no longer assumed (%s).'
                    % (names[0].upper() + names[1:],
                       ', '.join(breaks[0]['outlets'][:3]) or 'reported'))
        elif quiet:
            status, active = 'fronts_quiet', False
            text = 'All proxy fronts are quiet in this scan, so the coordination banner is down.'
        elif fresh:
            status, active = 'fresh', True
            text = ('IRGC coordination of Hezbollah, the Houthis and Kataib Hezbollah, '
                    'with fresh signs in this scan: %s.' % '; '.join(fresh))
        else:
            status, active = 'assumed', True
            text = ('IRGC coordination of Hezbollah, the Houthis and Kataib Hezbollah is the '
                    'standing assumption. This scan shows no new orders; it holds until all '
                    'fronts go quiet or Hezbollah or the Houthis break with Iran.')
        return {'status': status, 'active': active, 'text': text,
                'fresh_evidence': fresh, 'breaks': breaks,
                'active_fronts': fronts, 'active_proxy_actors': proxy_actors}
    except Exception as e:
        return {'status': 'assumed', 'active': True,
                'text': ('IRGC coordination of Hezbollah, the Houthis and Kataib Hezbollah is the '
                         'standing assumption.'),
                'fresh_evidence': [], 'breaks': [], 'error': str(e)[:80]}


SOFT_POWER_KEYWORDS = {
    4: [
        'iran lego', 'iran rap video', 'iran music video',
        'iranian soft power', 'iran viral video', 'iran meme',
        'iran propaganda video', 'iran influence operation',
        'anti-war iran video', 'iran creative campaign',
    ],
    3: [
        'resistance narrative', 'iran western audience',
        'presstv viral', 'iran social media campaign',
        'iran information war', 'iran narrative control',
        'us aggressor iran', 'iran war crimes us',
        'american imperialism iran', 'iran self defense',
    ],
    2: [
        'resistance framing', 'zionist aggressor',
        'us war criminal', 'martyred iran',
        'iran innocent victims', 'iran civilians',
        'axis of resistance message', 'iran anti-war',
    ],
    1: [
        'resistance', 'oppressor', 'arrogance',
        'great satan', 'zionist entity',
        'iranian people resilient',
    ],
}


# ============================================
# REGIME SIGNALS (May 7 2026)
# Six sub-detection ladders for structural shifts in the international system.
# Distinct from kinetic/nuclear/proxy axes — these measure the post-1971 dollar
# order, sanctions architecture, OPEC discipline, and arms-trade flows.
# Each fires from Iran-origin content and writes to the cross-theater
# fingerprint for the convergence registry to consume.
# ============================================

# Sub-signal 1: Gold-for-Oil / Sanctions Evasion Behavior
# Feeds: sanctions_evasion_cluster, financial_system_fragmentation
# FIRING TODAY (5/7/2026): Iran gold market SURGE — L4 economic
GOLD_FOR_OIL_TRIGGERS = {
    5: [
        'gold for oil settlement confirmed', 'iran oil settled gold',
        'tehran bourse surge gold', 'iranian oil paid gold',
        'gold-backed oil trade iran',
        'تسویه طلا نفت', 'النفط بالذهب إيران',
    ],
    4: [
        'iran gold market surge', 'gold for oil iran',
        'tehran bourse gold', 'sepah bank gold',
        'iran sanctions evasion gold', 'iranian gold reserves',
        'gold-denominated oil iran', 'iran circumvent sanctions gold',
        'shadow fleet gold payment', 'iran gold yuan settlement',
        'بازار طلا ایران', 'بانک سپه طلا',
        'الذهب الإيراني', 'إيران تتحايل العقوبات',
    ],
    3: [
        'iran gold reserves growing', 'iran central bank gold',
        'iranian gold accumulation', 'iran gold purchase',
        'sanctions evasion iran', 'iran circumvents sanctions',
        'iran shadow oil trade', 'iran sanctions workaround',
        'تجارت طلا ایران', 'دور زدن تحریم',
        'تجارة الذهب الإيرانية', 'الالتفاف على العقوبات',
    ],
    2: [
        'iran sanctions impact', 'iran sanctions evasion',
        'iran gold trade', 'iran reserves',
        'iran financial pressure',
        'تحریم ایران طلا', 'العقوبات الإيرانية',
    ],
    1: [
        'iran sanctions', 'iran gold', 'tehran bourse',
        'تحریم', 'الذهب', 'بورس تهران',
    ],
}

# Sub-signal 2: Dedollarization Rhetoric (Iranian leadership / MFA / state media)
# Feeds: financial_system_fragmentation, dedollarization_drumbeat
DEDOLLARIZATION_TRIGGERS = {
    5: [
        'iran abandons dollar', 'iran dollar trade banned',
        'iran exits dollar system', 'iran dollar-free trade',
        'ایران ترک دلار', 'إيران تتخلى عن الدولار',
    ],
    4: [
        'iran non-dollar trade', 'iran de-dollarization',
        'iran dollar replacement', 'iran resistance economy',
        'iran swift alternative', 'iran economic sovereignty',
        'iran financial independence west',
        'اقتصاد مقاومتی', 'اقتصاد المقاومة',
        'استقلال مالی ایران', 'الاستقلال المالي',
    ],
    3: [
        'iran swift sanctions', 'iran payment alternative',
        'iran non-western trade', 'iran multipolar economy',
        'iran financial sovereignty', 'iran sanctions-resistant',
        'iran trade in national currencies',
        'سوئیفت ایران', 'سويفت إيران',
        'استقلال اقتصادی', 'الاستقلال الاقتصادي',
    ],
    2: [
        'iran economic resistance', 'iran trade sanctions',
        'iran financial system', 'iran swift',
        'مقاومت اقتصادی', 'الاقتصاد المقاوم',
    ],
    1: [
        'iran economy', 'iran trade', 'resistance economy',
        'اقتصاد ایران', 'الاقتصاد الإيراني',
    ],
}

# Sub-signal 3: Yuan Settlement (China-Iran specific trade behavior)
# Feeds: financial_system_fragmentation, dedollarization_drumbeat
# Distinct from rhetoric: this is BEHAVIOR (actual yuan-denominated trade)
YUAN_SETTLEMENT_TRIGGERS = {
    5: [
        'iran china oil yuan confirmed', 'iran sells oil yuan settled',
        'iran-china yuan trade scaled', 'petroyuan iran china',
        'پتروپوآن ایران چین', 'البترويوان الإيراني',
    ],
    4: [
        'iran yuan settlement', 'iran china yuan trade',
        'iran oil yuan', 'iran-china rmb',
        'iran cips integration', 'iran china currency swap',
        'cross-border interbank payment iran', 'iran yuan oil',
        'تسویه یوآن', 'التسوية باليوان',
        'یوآن ایران چین', 'اليوان الإيراني الصيني',
    ],
    3: [
        'iran china currency', 'iran yuan trade',
        'iran rmb settlement', 'iran-china financial',
        'iran china non-dollar', 'china iran payment',
        'یوآن چین ایران', 'اليوان الصيني إيران',
    ],
    2: [
        'iran china trade', 'iran china financial',
        'iran china oil', 'china iran economy',
        'تجارت ایران چین', 'التجارة الإيرانية الصينية',
    ],
    1: [
        'iran china', 'china iran', 'yuan iran',
        'ایران چین', 'إيران الصين',
    ],
}

# Sub-signal 4: BRICS Alignment (multilateral system signaling)
# Feeds: financial_system_fragmentation, dedollarization_drumbeat
BRICS_ALIGNMENT_TRIGGERS = {
    5: [
        'iran brics formal member', 'iran brics integration complete',
        'iran brics pay activated', 'iran ndb member',
        'عضویت بریکس ایران', 'إيران بريكس عضوية',
    ],
    4: [
        'iran brics summit', 'iran brics expansion',
        'iran brics pay', 'iran brics payment system',
        'iran new development bank', 'iran brics currency',
        'iran brics financial', 'iran brics trade',
        'بریکس ایران', 'بريكس إيران',
    ],
    3: [
        'iran brics partnership', 'iran brics cooperation',
        'iran multipolar order', 'iran shanghai cooperation',
        'iran sco brics', 'iran multilateral trade',
        'سازمان شانگهای ایران', 'منظمة شنغهاي إيران',
    ],
    2: [
        'iran brics', 'iran sco',
        'iran emerging economies', 'iran multipolar',
        'بریکس', 'بريكس',
    ],
    1: [
        'brics iran', 'shanghai cooperation',
        'برکس', 'شنغهاي',
    ],
}

# Sub-signal 5: OPEC Realignment (energy-bloc fragmentation)
# Feeds: energy_bloc_consolidation
# Anchored to UAE-leaving-OPEC story (per memory: 4/28/2026 Mamdouh Salameh signal)
OPEC_REALIGNMENT_TRIGGERS = {
    5: [
        'iran exits opec', 'iran leaves opec',
        'opec collapse iran', 'opec dissolved iran',
        'خروج ایران اوپک', 'إيران تغادر أوبك',
    ],
    4: [
        'iran outside opec quota', 'iran non-opec oil',
        'iran china oil non-opec', 'iran defies opec',
        'opec fragmentation iran', 'iran opec discipline',
        'uae opec departure', 'uae leaves opec',
        'gcc opec rift', 'saudi iran opec',
        'iran opec realignment', 'iran energy bloc',
        'اوپک ایران', 'أوبك إيران',
        'تشکیل بلوک انرژی', 'كتلة الطاقة',
    ],
    3: [
        'iran opec tension', 'iran opec quota',
        'iran oil discipline', 'iran energy alliance',
        'opec plus iran', 'iran russia oil cooperation',
        'تنش اوپک ایران', 'توتر أوبك إيران',
    ],
    2: [
        'iran opec', 'iran oil quota',
        'iran energy market', 'opec iran',
        'اوپک', 'أوبك',
    ],
    1: [
        'iran oil market', 'opec', 'oil exporters',
        'صادرکنندگان نفت', 'مصدري النفط',
    ],
}

# Sub-signal 6: Iranian Arms Export (parallel arms trade ecosystem)
# Feeds: arms_trade_realignment
# Iran as SUPPLIER to Russia/Venezuela/proxy networks (Shahed exports primary signal)
ARMS_EXPORT_TRIGGERS = {
    5: [
        'iran exports advanced missiles', 'iran ships ballistic missiles abroad',
        'iran arms major non-state actor confirmed',
        'صادرات موشک ایران', 'صواريخ إيرانية مصدرة',
    ],
    4: [
        'iran shahed export', 'iran drone export russia',
        'iran weapons russia ukraine', 'iran arms venezuela',
        'iran missile export', 'irgc export drones',
        'iran arms transfer confirmed', 'shahed-136 export',
        'iran ballistic export', 'iran weapons supplier',
        'صادرات شاهد', 'تصدير شاهد',
        'صادرات تسلیحات ایران', 'تصدير الأسلحة الإيرانية',
    ],
    3: [
        'iran arms supplier', 'iran weapons supply',
        'iran drone transfer', 'iran missile transfer',
        'iran defense export', 'iran arms deal',
        'iran weapons proliferation', 'iran arms partner',
        'تامین تسلیحات ایران', 'توريد الأسلحة الإيرانية',
    ],
    2: [
        'iran defense industry', 'iran arms cooperation',
        'iran military export', 'iran defense partnership',
        'صنایع دفاعی ایران', 'الصناعات الدفاعية الإيرانية',
    ],
    1: [
        'iran weapons', 'iran arms', 'iran defense',
        'تسلیحات ایران', 'الأسلحة الإيرانية',
    ],
}


# ============================================
# SPECIFICITY SCORER
# ============================================
SPECIFIC_GEOGRAPHIES_IRAN = [
    # Iranian nuclear sites
    'natanz', 'fordow', 'arak', 'isfahan', 'bushehr',
    'parchin', 'khondab',
    # Iranian cities / military
    'tehran', 'mashhad', 'isfahan', 'shiraz', 'tabriz',
    'kharg island', 'bandar abbas', 'chabahar',
    # Proxy theater geographies (when Iran mentions these it's directive)
    'strait of hormuz', 'persian gulf', 'red sea',
    'bab el-mandeb', 'gulf of aden',
    # Israeli targets Iran mentions
    'dimona', 'tel aviv', 'haifa', 'eilat',
    'nevatim', 'ramon airbase',
    # US targets Iran mentions
    'al asad', 'ain al-asad', 'us embassy baghdad',
    'diego garcia', 'us carrier',
    # Omani targets — added v2.4 for cross-theater Oman tracker
    'salalah', 'duqm', 'muscat', 'dhofar', 'sohar',
]

SPECIFIC_ASSETS_IRAN = [
    'ballistic missile', 'hypersonic missile', 'shahab',
    'fateh', 'emad', 'ghadr', 'kheibar shekan',
    'shahed drone', 'shahed-136', 'shahed-238',
    'suicide drone', 'loitering munition',
    'cruise missile iran', 'iran f-14', 'iran navy',
    'ir-6 centrifuge', 'ir-8 centrifuge', '60 percent enriched',
    '90 percent enriched', 'weapons grade uranium',
]

TIME_BOUNDED_IRAN = [
    'within 24 hours', 'within 48 hours', 'within 72 hours',
    'by tomorrow', 'imminent', 'tonight', 'this week',
    'in the coming hours', 'before the end of',
    'ultimatum expires', 'deadline',
    'در ساعات آینده', 'به زودی',
    'خلال ساعات', 'قريباً',
]

OPERATIONAL_FRAMING_IRAN = [
    'preparing to launch', 'positioned to strike', 'ready to fire',
    'forces deployed', 'on combat footing', 'full readiness',
    'ordered to strike', 'strike authorized',
    'all options on the table iran', 'iran will act',
    'آماده حمله', 'دستور حمله صادر شد',
    'مستعد للضرب', 'الأمر صدر بالضرب',
]


def _score_specificity(text):
    score = 0
    breakdown = {'named_geographies': [], 'named_assets': [],
                 'time_bounded': [], 'operational_framing': []}
    for geo in SPECIFIC_GEOGRAPHIES_IRAN:
        if geo in text:
            breakdown['named_geographies'].append(geo)
            score += 1
    for asset in SPECIFIC_ASSETS_IRAN:
        if asset in text:
            breakdown['named_assets'].append(asset)
            score += 1
    for tb in TIME_BOUNDED_IRAN:
        if tb in text:
            breakdown['time_bounded'].append(tb)
            score += 2
    for op in OPERATIONAL_FRAMING_IRAN:
        if op in text:
            breakdown['operational_framing'].append(op)
            score += 2
    return min(score, 10), breakdown


# ============================================
# REGIME SIGNAL SUB-SCORER (May 7 2026)
# Mirrors china tracker's _score_china_iran_axis_subscores pattern.
# Runs all six regime-signal ladders against the article corpus and
# returns per-dimension max levels. Output flows to (a) the
# cross-theater fingerprint write, and (b) the score modifier.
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


def _score_iran_regime_signals(articles):
    """
    Score each regime-signal dimension separately.
    Returns dict: {
        'gold_for_oil':       0-5,
        'dedollarization':    0-5,
        'yuan_settlement':    0-5,
        'brics_alignment':    0-5,
        'opec_realignment':   0-5,
        'arms_export':        0-5,
        'max':                0-5,  # highest across all dimensions
        'active_count':       int,  # count of dimensions at L3+
    }
    Active count is what feeds the score modifier (capped at +5 in
    _calculate_rhetoric_score). Per-dimension levels are written to the
    cross-theater fingerprint so the convergence registry can read them.
    """
    dimensions = {
        'gold_for_oil':     GOLD_FOR_OIL_TRIGGERS,
        'dedollarization':  DEDOLLARIZATION_TRIGGERS,
        'yuan_settlement':  YUAN_SETTLEMENT_TRIGGERS,
        'brics_alignment':  BRICS_ALIGNMENT_TRIGGERS,
        'opec_realignment': OPEC_REALIGNMENT_TRIGGERS,
        'arms_export':      ARMS_EXPORT_TRIGGERS,
    }
    scores = {dim: 0 for dim in dimensions}

    for article in articles:
        title = (article.get('title', '') or '').lower()
        desc  = (article.get('description', '') or '').lower()
        text  = f"{title} {desc}"
        _rec_w = _recency_weight(article.get('published'))

        for dim, ladder in dimensions.items():
            # Find highest level matched in this article for this dimension
            for level in range(5, 0, -1):
                phrases = ladder.get(level, [])
                if any(phrase.lower() in text for phrase in phrases):
                    _dl = _decay_level(level, _rec_w)
                    if _dl > scores[dim]:
                        scores[dim] = _dl
                    break

    scores['max'] = max(scores.values()) if scores else 0
    scores['active_count'] = sum(1 for dim in dimensions if scores[dim] >= 3)
    return scores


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
        print(f"[Iran Rhetoric Redis] GET error: {e}")
    return None


def _redis_set(key, value, ttl=RHETORIC_CACHE_TTL):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return False
    try:
        payload = json.dumps(value, default=str)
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
        print(f"[Iran Rhetoric Redis] SET error: {e}")
    return False


# ============================================
# COMMODITY PRESSURE READER (Phase 2B)
# ============================================
# Reads the shared commodity_tracker_cache Redis key (written by
# commodity_tracker.py's periodic scan) and extracts Iran's exposure
# summary in a shape the signal interpreter can consume.
#
# Iran has 5 commodity exposures (defined in commodity_tracker.py):
#   oil, natural_gas, uranium, gold, wheat.
#
# Returns a dict with the Iran-specific summary, suitable for direct
# injection as scan_data['commodity_pressure'].  Returns None on
# failure or if Iran isn't found in the bundle.
# ============================================

def _read_iran_commodity_pressure():
    """
    Read commodity-pressure data for Iran from the shared
    commodity_tracker_cache Redis key.

    Returns a dict shaped like:
        {
            'commodity_pressure': float,       # Iran-specific score
            'alert_level':        str,         # normal|elevated|high|surge
            'commodity_summaries': [           # Iran's 5 commodities
                {
                    'commodity':           str,
                    'name':                str,
                    'icon':                str,
                    'role':                str,
                    'rank':                int|None,
                    'note':                str,
                    'signal_count':        int,
                    'global_alert_level':  str,
                    'global_signal_count': int,
                    'global_total_score':  float,
                },
                ...
            ],
            'last_updated':       str,         # iso8601
        }

    Returns None on any failure -- callers should treat None as "no
    commodity data available, skip the feature".
    """
    try:
        bundle = _redis_get(COMMODITY_CACHE_KEY)
        if not bundle or not isinstance(bundle, dict):
            return None

        country_summaries  = bundle.get('country_summaries', {}) or {}
        commodity_summary  = bundle.get('commodity_summaries', {}) or {}
        iran_country       = country_summaries.get('iran') or {}
        if not iran_country:
            # Iran not in the bundle yet (commodity tracker may have just
            # started; commodity_tracker.py adds Iran in Phase 2A).
            return None

        # Iran-specific overall score + alert level
        iran_score   = float(iran_country.get('total_score', 0) or 0)
        iran_alert   = str(iran_country.get('alert_level', 'normal') or 'normal')

        # Per-commodity breakdown for Iran (oil/natural_gas/uranium/gold/wheat)
        iran_breakdown   = iran_country.get('commodity_signals', {}) or {}

        commodity_summaries_out = []
        for commodity_id, breakdown in iran_breakdown.items():
            full = commodity_summary.get(commodity_id, {}) or {}
            commodity_summaries_out.append({
                'commodity':           commodity_id,
                'name':                full.get('name', commodity_id.title()),
                'icon':                full.get('icon', '📊'),
                'role':                breakdown.get('role'),
                'rank':                breakdown.get('rank'),
                'note':                breakdown.get('note'),
                'signal_count':        int(breakdown.get('signal_count', 0) or 0),
                # Global pressure on this commodity (matters even when Iran
                # itself is quiet -- e.g. global wheat surge → Iran the
                # consumer feels it regardless of Iranian-actor language)
                'global_alert_level':  str(full.get('alert_level', 'normal') or 'normal'),
                'global_signal_count': int(full.get('signal_count', 0) or 0),
                'global_total_score':  float(full.get('total_score', 0) or 0),
            })

        return {
            'commodity_pressure':  iran_score,
            'alert_level':         iran_alert,
            'commodity_summaries': commodity_summaries_out,
            'last_updated':        bundle.get('last_updated', bundle.get('cached_at')),
        }

    except Exception as e:
        print(f"[Iran Rhetoric Commodity] Read error (non-fatal): {str(e)[:120]}")
        return None


# ============================================
# PROXY ACTIVATION INDEX — reads cross-theater Redis live
# ============================================
IRAN_DIRECTED_PROXY_ACTORS = ('hezbollah_iran', 'houthi_iran', 'pmf_iran')


def _proxy_direction_evidence(theatre_summary, actor_results):
    """(active, reason). Iran's coordination of its proxies is assumed (see
    _iran_coordination_state). This asks a narrower question: are the proxy
    GROUPS themselves acting in this scan -- directive language, or 2+ of the
    Iran-directed proxy actors at L2 or higher -- rather than their theatres
    just being busy (e.g. Israeli strikes on Lebanon)? Kept under the
    'proxy_directed' key for older readers."""
    try:
        directives = (theatre_summary or {}).get('proxy_directive_signals') or []
        if directives:
            return True, 'directive language: "%s"' % str(directives[0].get('phrase', ''))[:60]
        active = [a for a in IRAN_DIRECTED_PROXY_ACTORS
                  if int(((actor_results or {}).get(a) or {}).get('escalation_level')
                         or ((actor_results or {}).get(a) or {}).get('max_level') or 0) >= 2]
        if len(active) >= 2:
            return True, 'proxy groups active: %s' % ', '.join(active)
        return False, ('proxy theatres are elevated, but the proxy groups\' own statements are quiet '
                       '(%d of 3 at L2+, no directive language)' % len(active))
    except Exception as e:
        return False, 'direction check failed: %s' % str(e)[:60]


def _compute_proxy_activation_index():
    """
    THE CORE INNOVATION — reads shared cross-theater fingerprints
    and computes a 0-5 proxy activation index.

    1 proxy elevated at L2+ = 1
    2 proxies elevated       = 2
    3 proxies elevated       = 4  (non-linear — very significant)
    4 proxies elevated       = 5  (full activation signal)

    Also detects synchronized language across proxies.
    Returns (level, detail_dict).
    """
    try:
        fingerprints = _redis_get(CROSSTHEATER_KEY) or {}
        if not fingerprints:
            return 0, {'reason': 'No cross-theater data available', 'proxies': {}}

        now = datetime.now(timezone.utc)
        # Proxy set (post-Dec-2024): Syria REMOVED -- it is the ruptured corridor,
        # not a live limb (its L2+ now reflects HTS/Sharaa/Turkey-Gulf forces hostile
        # to Tehran). Gaza + West Bank added (slices written by the Israel tracker).
        # Aligns this altitude-1 index with the GPI Iran-axis recompute.
        proxy_theaters = ['yemen', 'lebanon', 'iraq', 'gaza', 'west_bank']
        fresh_proxies = {}

        for name in proxy_theaters:
            fp = fingerprints.get(name, {})
            if not fp:
                continue
            try:
                age = (now - datetime.fromisoformat(fp['ts'])).total_seconds() / 3600
                if age <= 24:  # Fresh within 24 hours — covers all proxy scan cycles
                    fresh_proxies[name] = fp
            except Exception:
                pass

        if not fresh_proxies:
            return 0, {'reason': 'No fresh proxy theater data', 'proxies': {}}

        elevated_proxies = {
            k: v for k, v in fresh_proxies.items()
            if v.get('level', 0) >= 2
        }

        # -- Lebanon spoke de-linking (consumes the framework fingerprint) --
        # When Lebanon's signed-framework implementation is genuinely advancing, the
        # spoke is LEAVING the Axis arena -- its loud rhetoric reflects the disarmament
        # debate, not Iran-proxy coordination. Mirror the Syria ruptured-corridor logic:
        #   'active'  -> de-linking spoke, counted OUT (surfaced, not counted)
        #   'partial' -> counted but flagged wobbling (potential off-ramp)
        #   'none'    -> full proxy (CURRENT Stalled reality -- Hezbollah rejects)
        leb_fp = fresh_proxies.get('lebanon', {})
        lebanon_delinking = str(leb_fp.get('spoke_delinking', 'none') or 'none').lower()
        if lebanon_delinking == 'active' and 'lebanon' in elevated_proxies:
            del elevated_proxies['lebanon']

        n = len(elevated_proxies)
        if n == 0:
            level = 0
        elif n == 1:
            level = 1
        elif n == 2:
            level = 2
        elif n == 3:
            level = 4  # Non-linear jump — 3 simultaneous is very significant
        else:
            level = 5  # Full activation signal

        # Check for synchronized language across proxies
        all_phrases = {}
        for name, fp in fresh_proxies.items():
            for phrase in fp.get('top_phrases', []):
                phrase_key = phrase[:30].lower()
                all_phrases.setdefault(phrase_key, []).append(name)
        shared_phrases = {p: t for p, t in all_phrases.items() if len(t) >= 2}

        # Check for shared targets (very significant)
        all_targets = {}
        for name, fp in fresh_proxies.items():
            for target in fp.get('named_targets', []):
                all_targets.setdefault(target, []).append(name)
        shared_targets = {t: ts for t, ts in all_targets.items() if len(ts) >= 2}

        # Boost level if shared phrases or targets detected
        if shared_phrases and level < 5:
            level = min(level + 1, 5)
        if shared_targets and level < 5:
            level = min(level + 1, 5)

        # Syria = ruptured corridor: read SEPARATELY, surfaced not counted. A fresh
        # L2+ Syria signal now means the severed land bridge is active with forces
        # hostile to Tehran -- the honest read is "N proxies active WHILE the Syrian
        # corridor is severed," never "N+1 proxies active."
        syria_fp = fingerprints.get('syria', {})
        syria_ruptured = False
        try:
            if syria_fp and (now - datetime.fromisoformat(syria_fp['ts'])).total_seconds() / 3600 <= 24 \
               and syria_fp.get('level', 0) >= 2:
                syria_ruptured = True
        except Exception:
            pass

        detail = {
            'elevated_proxies': {k: v.get('level', 0) for k, v in elevated_proxies.items()},
            'fresh_proxies': list(fresh_proxies.keys()),
            'missing_proxies': [p for p in proxy_theaters if p not in fresh_proxies],
            'syria_ruptured': syria_ruptured,
            'syria_status': ('severed land bridge -- active but counted OUT of Axis activation'
                             if syria_ruptured else 'no fresh ruptured-corridor signal'),
            'lebanon_delinking': lebanon_delinking,
            'lebanon_status': {
                'active':  'framework implementing -- de-linking spoke, counted OUT of Axis activation',
                'partial': 'framework contested -- counted but spoke wobbling (potential off-ramp)',
                'none':    'framework stalled/rejected -- full active proxy',
            }.get(lebanon_delinking, 'full active proxy'),
            'shared_phrases': list(shared_phrases.keys())[:5],
            'shared_targets': list(shared_targets.keys())[:5],
            'synchronized_language': len(shared_phrases) > 0,
            'shared_target_convergence': len(shared_targets) > 0,
            'n_elevated': n,
            'disclaimer': ('CONVERGENCE indicator, NOT a probability of action. '
                           'Simultaneous proxy elevation indicates co-activation; it '
                           'does not predict whether or when kinetic action will occur.'),
        }

        print(f"[Iran Rhetoric] 🔗 Proxy Activation Index: L{level} "
              f"({n} proxies elevated: {list(elevated_proxies.keys())})")
        return level, detail

    except Exception as e:
        print(f"[Iran Rhetoric] Proxy activation index error: {e}")
        return 0, {'reason': str(e), 'proxies': {}}


# ============================================
# UNITY OF FRONTS VECTOR  (وحدة الساحات)
# v1.0 — June 2026
# ============================================
# The proxy-activation index above answers "HOW MANY proxies are elevated."
# The Unity of Fronts vector answers the deeper question: "are they elevated
# for the SAME CAUSE." This is the wahdat al-saahaat / وحدة الساحات doctrine
# made measurable — cross-theater GRIEVANCE convergence, not just co-elevation.
#
# CONVERGENCE indicator, NOT a prediction of coordinated action. When 3 fronts
# invoke "support for Lebanon" simultaneously, that is a true and useful
# analytical claim about narrative convergence — it does NOT forecast whether
# or when any kinetic action will occur.
#
# Grievance taxonomy: each cause → keyword patterns (EN + AR). A proxy is
# considered to be invoking a grievance if ANY pattern appears in its
# fingerprint's top_phrases / named_targets, OR if the proxy wrote an explicit
# grievance_tags field (write-time tagging — more precise, rolling out per proxy).
#
# Each grievance may declare a subject_theater that is EXCLUDED from its own
# supporter count (Lebanon defending itself is not "solidarity for Lebanon").

GRIEVANCE_TAGS = {
    'lebanon_solidarity': {
        'label':          'Lebanon Solidarity Front',
        'subject_theater': 'lebanon',   # Lebanon itself excluded from supporter count
        'icon':           '🇱🇧',
        'patterns': [
            'lebanon', 'hezbollah', 'nasrallah', 'beirut', 'dahiyeh',
            'unity of fronts', 'unity of arenas',
            'إسناد لبنان', 'نصرة لبنان', 'نصرة للبنان', 'دعم لبنان',
            'وحدة الساحات', 'العدوان على لبنان', 'حزب الله',
        ],
    },
    'gaza_solidarity': {
        'label':          'Gaza Solidarity Front',
        'subject_theater': 'gaza',       # Gaza proxy slice now exists (Jun 2026) -- exclude self from its own solidarity count
        'icon':           '🇵🇸',
        'patterns': [
            'gaza', 'palestine', 'palestinian', 'rafah', 'al-aqsa', 'aqsa',
            'إسناد غزة', 'نصرة غزة', 'دعم غزة', 'فلسطين', 'القدس',
            'support gaza', 'solidarity with gaza', 'for gaza',
        ],
    },
    'iran_defense': {
        'label':          'Iran Defense Front',
        'subject_theater': 'iran',      # handled separately (Iran is command node)
        'icon':           '🇮🇷',
        'patterns': [
            'defend iran', 'avenge iran', 'retaliate for iran',
            'response to aggression on iran', 'strike on iran',
            'الرد على العدوان على إيران', 'نصرة إيران', 'دفاعا عن إيران',
            'attack on iran will', 'any strike on iran',
        ],
    },
}


def _infer_proxy_grievances(fp):
    """
    Given a single proxy fingerprint, return the set of grievance tags it is
    invoking. Prefers explicit write-time `grievance_tags` (precise); falls
    back to scanning `top_phrases` + `named_targets` for grievance keywords
    (resilient — works for proxies not yet upgraded to write-time tagging).
    """
    grievances = set()

    # ① Write-time tags (precise) — proxy declared its own grievances
    explicit = fp.get('grievance_tags') or []
    for tag in explicit:
        if tag in GRIEVANCE_TAGS:
            grievances.add(tag)

    # ② Read-time inference (resilient fallback)
    haystack_parts = []
    haystack_parts.extend(fp.get('top_phrases', []) or [])
    haystack_parts.extend(fp.get('named_targets', []) or [])
    haystack = ' '.join(str(p) for p in haystack_parts).lower()
    if haystack:
        for tag, spec in GRIEVANCE_TAGS.items():
            if tag in grievances:
                continue  # already tagged explicitly
            for pat in spec['patterns']:
                # Arabic patterns are case-preserved; English already lowered
                needle = pat if any('\u0600' <= c <= '\u06ff' for c in pat) else pat.lower()
                if needle in haystack:
                    grievances.add(tag)
                    break
    return grievances


def _compute_unity_of_fronts(fingerprints=None, iran_result=None):
    """
    Unity of Fronts detector — cross-theater GRIEVANCE convergence.

    Reads all fresh proxy fingerprints, determines which grievance each proxy
    is invoking, and detects when 2+ proxies converge on the SAME grievance.

    Scoring (per converging grievance):
        2 supporters  = L2 (Warning)    — convergence emerging
        3 supporters  = L4 (High)       — significant multi-front convergence
        4+ supporters = L5 (Critical)   — full unity-of-fronts activation
        +1 if Iran command node also invoking the same grievance (directing)

    Returns (level, detail_dict). CONVERGENCE indicator — never a forecast.
    """
    try:
        if fingerprints is None:
            fingerprints = _redis_get(CROSSTHEATER_KEY) or {}
        if not fingerprints:
            return 0, {'reason': 'No cross-theater data available', 'fronts': {}}

        now = datetime.now(timezone.utc)
        # Syria REMOVED from the Axis front-set (post-Dec-2024 ruptured corridor);
        # Gaza + West Bank added. A severed Syria cannot be a unity-of-fronts supporter.
        proxy_theaters = ['yemen', 'lebanon', 'iraq', 'gaza', 'west_bank']

        # Collect fresh proxies (within 24h) and their invoked grievances
        proxy_grievances = {}   # theater -> set(grievance tags)
        for name in proxy_theaters:
            fp = fingerprints.get(name, {})
            if not fp:
                continue
            try:
                age = (now - datetime.fromisoformat(fp['ts'])).total_seconds() / 3600
                if age > 24:
                    continue
            except Exception:
                continue
            # Only count proxies that are at least somewhat elevated (L2+) —
            # a baseline-quiet theater mentioning "lebanon" in passing is noise.
            if fp.get('level', 0) < 2:
                continue
            g = _infer_proxy_grievances(fp)
            if g:
                proxy_grievances[name] = g

        # Does Iran (command node) itself invoke each grievance?
        iran_fp = fingerprints.get('iran', {})
        iran_grievances = set()
        if iran_result is not None:
            # Prefer live result if provided
            iran_fp_like = {
                'top_phrases':   iran_result.get('_uof_top_phrases', []),
                'named_targets': iran_result.get('_uof_named_targets', []),
                'grievance_tags': [],
            }
            iran_grievances = _infer_proxy_grievances(iran_fp_like)
        elif iran_fp:
            iran_grievances = _infer_proxy_grievances(iran_fp)

        # Group supporters by grievance (excluding each grievance's subject theater)
        fronts = {}
        for tag, spec in GRIEVANCE_TAGS.items():
            subject = spec.get('subject_theater')
            supporters = [
                t for t, gs in proxy_grievances.items()
                if tag in gs and t != subject
            ]
            if len(supporters) >= 2:
                n = len(supporters)
                if n == 2:
                    lvl = 2
                elif n == 3:
                    lvl = 4
                else:
                    lvl = 5
                iran_directing = tag in iran_grievances
                if iran_directing and lvl < 5:
                    lvl += 1
                fronts[tag] = {
                    'label':          spec['label'],
                    'icon':           spec['icon'],
                    'supporters':     supporters,
                    'supporter_count': n,
                    'iran_directing': iran_directing,
                    'level':          lvl,
                }

        if not fronts:
            return 0, {
                'reason': 'No grievance convergence (need 2+ fronts on same cause)',
                'fronts': {},
                'proxy_grievances': {k: sorted(v) for k, v in proxy_grievances.items()},
            }

        # Headline grievance = highest level, then most supporters
        headline_tag = max(fronts, key=lambda t: (fronts[t]['level'], fronts[t]['supporter_count']))
        headline = fronts[headline_tag]
        level = headline['level']

        detail = {
            'headline_grievance':       headline_tag,
            'headline_label':           headline['label'],
            'headline_icon':            headline['icon'],
            'headline_supporters':      headline['supporters'],
            'headline_supporter_count': headline['supporter_count'],
            'iran_directing':           headline['iran_directing'],
            'fronts':                   fronts,
            'proxy_grievances':         {k: sorted(v) for k, v in proxy_grievances.items()},
            'disclaimer': ('CONVERGENCE indicator, NOT a probability of action. '
                           'Multiple fronts invoking the same grievance indicate '
                           'narrative convergence; this does not predict whether or '
                           'when kinetic action will occur.'),
        }
        print(f"[Iran Rhetoric] 🤝 Unity of Fronts: L{level} — "
              f"{headline['label']} ({headline['supporter_count']} fronts: "
              f"{headline['supporters']}{', Iran directing' if headline['iran_directing'] else ''})")
        return level, detail

    except Exception as e:
        print(f"[Iran Rhetoric] Unity of Fronts error: {e}")
        return 0, {'reason': str(e), 'fronts': {}}


# ============================================
# DELTA CALCULATION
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
        prior_avg_score = round(sum(e.get('score', 0) for e in prior) / len(prior), 1)
        prior_avg_level = round(sum(e.get('level', 0) for e in prior) / len(prior), 2)
        score_change = current.get('score', 0) - prior_avg_score
        return {
            'direction': 'rising' if score_change > 10 else 'falling' if score_change < -10 else 'stable',
            'score_change': round(score_change, 1),
            'level_change': round(current.get('level', 0) - prior_avg_level, 2),
            'current_score': current.get('score', 0),
            'prior_avg_score': prior_avg_score,
            'prior_avg_level': prior_avg_level,
            'vs_period': f'{len(prior)}-scan average',
        }
    except Exception as e:
        print(f"[Iran Rhetoric] Delta error: {e}")
        return None


# ============================================
# ACTOR BASELINES
# ============================================
def _update_actor_baselines(actor_results):
    try:
        existing = _redis_get(BASELINE_KEY) or {}
        updated = {}
        alpha = 0.2
        for actor_id, ar in actor_results.items():
            current_statements = ar.get('statement_count', 0)
            current_level = ar.get('max_level', 0)
            prev = existing.get(actor_id, {})
            if not prev:
                updated[actor_id] = {'avg_statements': current_statements,
                                     'avg_level': current_level, 'scans': 1}
            else:
                updated[actor_id] = {
                    'avg_statements': round(alpha * current_statements + (1 - alpha) * prev.get('avg_statements', current_statements), 2),
                    'avg_level': round(alpha * current_level + (1 - alpha) * prev.get('avg_level', current_level), 3),
                    'scans': min(prev.get('scans', 1) + 1, 999),
                }
        _redis_set(BASELINE_KEY, updated, ttl=30 * 24 * 3600)
        print(f"[Iran Rhetoric] ✅ Actor baselines updated")
        return updated
    except Exception as e:
        print(f"[Iran Rhetoric] Baseline error: {e}")
        return {}


def _detect_silence_anomalies(actor_results, baselines):
    anomalies = []
    try:
        for actor_id, ar in actor_results.items():
            baseline = baselines.get(actor_id, {})
            avg_statements = baseline.get('avg_statements', 0)
            scans = baseline.get('scans', 0)
            if scans < 5 or avg_statements < 3:
                continue
            actual = ar.get('statement_count', 0)
            if actual < avg_statements * 0.30:
                pct_below = round((1 - actual / avg_statements) * 100)
                actor_info = ACTORS.get(actor_id, {})
                anomalies.append({
                    'actor_id': actor_id,
                    'actor_name': actor_info.get('name', actor_id),
                    'actor_flag': actor_info.get('flag', ''),
                    'expected_statements': round(avg_statements),
                    'actual_statements': actual,
                    'deviation': f'{pct_below}% below baseline',
                    'signal': 'Unusual quiet — possible operational security',
                })
                # IRGC silence is especially significant
                if actor_id == 'irgc':
                    print(f"[Iran Rhetoric] 🔇 IRGC SILENCE ANOMALY — {actual} vs avg {avg_statements:.1f}")
                else:
                    print(f"[Iran Rhetoric] 🔇 Silence: {actor_id} ({actual} vs avg {avg_statements:.1f})")
    except Exception as e:
        print(f"[Iran Rhetoric] Silence detection error: {e}")
    return anomalies


# ============================================
# CROSS-THEATER — Iran writes as command node
# ============================================
def _write_crosstheater_signal(result):
    """
    Iran writes to shared fingerprints with is_command_node: True.
    Other trackers will detect this and display differently.
    """
    try:
        existing = _redis_get(CROSSTHEATER_KEY) or {}

        actors = result.get('actors', {})
        top_phrases = []
        for sig in result.get('operation_true_promise_signals', [])[:3]:
            top_phrases.append(sig.get('phrase', '')[:60])
        for actor_id in ['irgc', 'khamenei']:
            for art in actors.get(actor_id, {}).get('top_articles', [])[:2]:
                title = art.get('title', '')[:60]
                if title:
                    top_phrases.append(title)

        named_targets = []
        for actor_id in ['irgc', 'khamenei']:
            for art in actors.get(actor_id, {}).get('top_articles', [])[:3]:
                title_lower = art.get('title', '').lower()
                for geo in SPECIFIC_GEOGRAPHIES_IRAN:
                    if geo in title_lower and geo not in named_targets:
                        named_targets.append(geo)

        # Axis levels — split into per-partner fields (v1.2.0, April 2026)
        china_iran_level  = actors.get('china_iran_axis',  {}).get('max_level', 0)
        russia_iran_level = actors.get('russia_iran_axis', {}).get('max_level', 0)
        # Combined level for readers that want aggregate (highest wins)
        axis_level = max(china_iran_level, russia_iran_level)

        # ── v2.4: Oman-specific signal extraction (for Oman tracker reads) ──
        # Detect Iran rhetoric specifically targeting Omani territory/logistics.
        # Salalah = US/UK logistics hub on Indian Ocean coast.
        # Duqm = expanding UK base + dry dock + outside Hormuz, strategically critical.
        # Muscat = capital, MOFA hosts US-Iran back-channel.
        salalah_targeted = False
        duqm_logistics_active = False
        oman_diplomatic_active = False
        for actor_id in ['khamenei', 'irgc', 'iran_gov']:
            for art in actors.get(actor_id, {}).get('top_articles', [])[:5]:
                title_lower = art.get('title', '').lower()
                desc_lower = art.get('description', '').lower()
                full_text = f"{title_lower} {desc_lower}"
                # Hostile signals toward Omani territory
                if 'salalah' in full_text and any(kw in full_text for kw in
                        ['threat', 'strike', 'target', 'missile', 'attack', 'mining', 'mine',
                         'تهديد', 'استهداف', 'ضربة', 'تهدید', 'هدف', 'حمله']):
                    salalah_targeted = True
                if 'duqm' in full_text and any(kw in full_text for kw in
                        ['british', 'uk', 'logistics', 'base', 'naval',
                         'بريطاني', 'بریتانیا', 'لوجستي', 'قاعدة']):
                    duqm_logistics_active = True
                # Oman as diplomatic channel signal (de-escalatory)
                if 'muscat' in full_text and any(kw in full_text for kw in
                        ['talks', 'mediation', 'channel', 'back-channel', 'witkoff',
                         'محادثات', 'وساطة', 'مفاوضات', 'گفتگو']):
                    oman_diplomatic_active = True

        existing['iran'] = {
            'ts': datetime.now(timezone.utc).isoformat(),
            'theatre': 'Iran',
            'is_command_node': True,               # ← Key flag for other trackers
            'level': result.get('theatre_escalation_level', 0),
            'score': result.get('theatre_score', 0),
            'theatre_score': result.get('theatre_score', 0),
            'irgc_level': result.get('irgc_direct_level', 0),
            'proxy_activation_level': result.get('proxy_activation_level', 0),
            # ── Unity of Fronts fingerprint (وحدة الساحات) ──
            'unity_of_fronts_level':     result.get('unity_of_fronts_level', 0),
            'unity_of_fronts_grievance': result.get('unity_of_fronts_detail', {}).get('headline_grievance'),
            'unity_of_fronts_supporters': result.get('unity_of_fronts_detail', {}).get('headline_supporters', []),
            'unity_of_fronts_active':    result.get('unity_of_fronts_level', 0) >= 2,
            'nuclear_level': result.get('nuclear_level', 0),
            'operation_true_promise_active': result.get('operation_true_promise_count', 0) > 0,
            'top_phrases': top_phrases[:5],
            'named_targets': named_targets[:8],
            # Dec 27 2026 (hormuz_signal.py): context for oil buyers, never a level.
            'iran_hormuz_pressure': bool((result.get('hormuz') or {}).get('active')),
            'hormuz': {k: (result.get('hormuz') or {}).get(k) for k in ('active', 'why', 'text', 'share_pct', 'ships_a_day', 'normal_a_day', 'counted_to', 'attack_outlets')},
            'actor_levels': {
                aid: actors.get(aid, {}).get('max_level', 0)
                for aid in ['khamenei', 'irgc', 'iran_gov']
            },
            'specificity_score': result.get('specificity_score', 0),
            'proxy_detail': result.get('proxy_activation_detail', {}),
            'ceasefire_trajectory': result.get('ceasefire_trajectory', {}),
            'us_iran_state': result.get('us_iran_state', {}),       # read by the US tracker's L5 rule on two servers
            # ── v1.2.0 Axis fingerprint (SPLIT — April 2026) ──
            # Written from Iran's perspective: what Iran is RECEIVING.
            # Severity levels (0-5) per partner:
            'china_iran_perspective_level':  china_iran_level,
            'russia_iran_perspective_level': russia_iran_level,
            # Binary flags preserved for backwards-compat with existing consumers:
            'china_iran_active':  china_iran_level >= 2,
            'russia_iran_active': russia_iran_level >= 2,
            'axis_support_level': axis_level,  # combined MAX — legacy consumers
            # ── v1.1: Diplomatic Track Fingerprint ──
            # Israel's tracker reads these to factor Iran's diplomatic posture
            # into its inbound score (mirrors Lebanon pattern).
            'diplomatic_active':   result.get('diplomatic_track_active', False),
            'ceasefire_level':     result.get('ceasefire_level', 0),
            'diplomatic_modifier': result.get('diplomatic_modifier', 0),
            'diplomatic_label':    result.get('diplomatic_label_detailed', 'Quiet'),
            # ── v2.4 Oman cross-theater signals ──
            'salalah_targeted':       salalah_targeted,
            'duqm_logistics_active':  duqm_logistics_active,
            'oman_diplomatic_active': oman_diplomatic_active,

            # ── Regime Signals (May 7 2026) — Convergence Registry Consumer Surface ──
            # Per-dimension max levels for the 6 regime-signal sub-detection ladders.
            # Read by convergence_registry entries: financial_system_fragmentation,
            # dedollarization_drumbeat, sanctions_evasion_cluster, energy_bloc_consolidation,
            # arms_trade_realignment. Active flag = level >= 3 (Directive or above).
            'iran_gold_for_oil_level':     result.get('regime_signals', {}).get('gold_for_oil', 0),
            'iran_gold_for_oil_active':    result.get('regime_signals', {}).get('gold_for_oil', 0) >= 3,
            'iran_dedollarization_level':  result.get('regime_signals', {}).get('dedollarization', 0),
            'iran_dedollarization_active': result.get('regime_signals', {}).get('dedollarization', 0) >= 3,
            'iran_yuan_settlement_level':  result.get('regime_signals', {}).get('yuan_settlement', 0),
            'iran_yuan_settlement_active': result.get('regime_signals', {}).get('yuan_settlement', 0) >= 3,
            'iran_brics_alignment_level':  result.get('regime_signals', {}).get('brics_alignment', 0),
            'iran_brics_alignment_active': result.get('regime_signals', {}).get('brics_alignment', 0) >= 3,
            'iran_opec_realignment_level': result.get('regime_signals', {}).get('opec_realignment', 0),
            'iran_opec_realignment_active': result.get('regime_signals', {}).get('opec_realignment', 0) >= 3,
            'iran_arms_export_level':      result.get('regime_signals', {}).get('arms_export', 0),
            'iran_arms_export_active':     result.get('regime_signals', {}).get('arms_export', 0) >= 3,
            # Aggregate flags for convergence registry simple-AND logic
            'iran_regime_signals_max':     result.get('regime_signals', {}).get('max', 0),
            'iran_regime_signals_active':  result.get('regime_signals', {}).get('active_count', 0),
        }
        _redis_set(CROSSTHEATER_KEY, existing, ttl=8 * 3600)

        # ── Rim Emission Pass (Jul 2026): canonical hub-agnostic key ──
        # Iran predates the canonical schema (collective registry only). The
        # Russia wheel reads crosstheater:iran:fingerprint -- promote the same
        # registry slice. node_class = aligned_partner (Shahed pipeline,
        # sanctions-evasion axis); is_command_node rides along.
        try:
            _canon = dict(existing.get('iran', {}))
            _canon['country'] = 'iran'
            _canon['node_class'] = 'aligned_partner'
            _redis_set('crosstheater:iran:fingerprint', _canon)
            print('[Iran Rhetoric] Canonical spoke fingerprint written (crosstheater:iran:fingerprint)')
        except Exception as _ce:
            print(f'[Iran Rhetoric] Canonical fingerprint write failed: {_ce}')
        print(f"[Iran Rhetoric] ✅ Command node fingerprint written (is_command_node: True)")
        if salalah_targeted or duqm_logistics_active or oman_diplomatic_active:
            print(f"[Iran Rhetoric] 🇴🇲 Oman signals: salalah={salalah_targeted}, "
                  f"duqm={duqm_logistics_active}, diplomatic={oman_diplomatic_active}")
    except Exception as e:
        print(f"[Iran Rhetoric] Cross-theater write error: {e}")


def _write_us_iran_spoke(result, articles=None):
    """v1.10.0 (Nov 11 2026) -- the US-Iran line, ONE line for both directions.

    Iran sits on the US wheel as a PEER. Its level is the higher of:
      * the talks: the tracker's diplomatic depth (3 mediator activity,
        4 active negotiations / direct talks, 5 agreement)
      * the pressure: US-on-Iran headlines (inbound_pressure['us'], already
        under the 2-outlet rule)
    When the talks are at least as loud as the pressure, the line is drawn as
    a DIPLOMATIC back channel and kept out of convergence counts.
    """
    try:
        talks = int(result.get('ceasefire_level', 0) or 0)
        ip = (result.get('inbound_pressure') or {}).get('us') or {}
        pressure = int(ip.get('level', 0) or 0)
        lvl = max(talks, pressure)
        track = 'diplomatic' if (talks >= 3 and talks >= pressure) else 'pressure'
        label = {3: 'talks running through mediators', 4: 'active negotiations',
                 5: 'an agreement reported'}.get(talks, '')
        parts = []
        if label:
            parts.append(label + ' (L%d)' % talks)
        if pressure >= 2:
            parts.append('US pressure on Iran at L%d (%s)' % (pressure, ip.get('reason', '')))
        if parts:
            top = 'US-Iran: ' + '; '.join(parts) + '.'
        elif talks or pressure:
            top = 'US-Iran: background coverage only this cycle.'
        else:
            top = 'No US-Iran talks or pressure reporting reached the scanners this cycle -- unread, not calm.'
        prev = _redis_get('spoke:us:iran') or {}
        try:
            p = int(prev.get('level'))
            direction = 'expanding' if lvl > p else ('contracting' if lvl < p else 'holding')
        except (TypeError, ValueError):
            direction = 'holding'
        payload = {
            'ts': datetime.now(timezone.utc).isoformat(), 'hub': 'us', 'country': 'iran',
            'level': lvl, 'channel_level': talks, 'pressure_level': pressure, 'track': track,
            'relationship': 'adversary_talks', 'top_signal': top[:180],
            'trajectory': {'direction': direction, 'level': lvl,
                           'confidence': 'corroborated' if pressure >= 3 or talks >= 3 else 'reported'},
            'source': 'rhetoric_tracker_iran',
        }
        # Dec 24 2026: a sourced headline, a plain sentence and why it matters.
        # The level above is this tracker's own and is not changed here.
        try:
            import us_spokes
            payload['why'] = ('Washington and Tehran are each other\u2019s main adversary in the region. Whether they are talking or '
                              'trading threats sets the risk for the Gulf, Hormuz and every Iran-backed group.')
            payload = us_spokes.enrich(
                payload, 'iran', articles or [], keep_level=True, hostile=True,
                lean='talks' if track == 'diplomatic' else 'pressure',
                lines={'talks': 'The US and Iran are talking, directly or through go-betweens.'})
        except Exception as _us_err:
            print(f"[US spokes] iran skipped: {str(_us_err)[:80]}")
        _redis_set('spoke:us:iran', payload, ttl=30 * 3600)
        print(f"[Iran Rhetoric] spoke:us:iran written (L{lvl}, talks={talks}, pressure={pressure}, track={track})")
    except Exception as e:
        print(f"[Iran Rhetoric] US-Iran spoke write error: {e}")


def _detect_crosstheater_coordination(proxy_activation_level, proxy_detail, coordination=None):
    """
    Iran's cross-theater view — it looks at proxy data as signals
    of its own command effectiveness, not just coordination.
    Dec 24 2026: the first finding is the coordination default (Rachel's
    rule): shown unless all fronts are quiet or a group breaks with Iran.
    """
    findings = []
    coordination = coordination or {}
    try:
        status = coordination.get('status')
        if status in ('assumed', 'fresh'):
            findings.append({
                'type': 'iran_coordination',
                'message': ('IRGC coordinating Hezbollah, the Houthis and Kataib Hezbollah'
                            + (' — fresh signs this scan' if status == 'fresh' else ' — standing assumption')),
                'signal': coordination.get('text', ''),
                'confidence': 90 if status == 'fresh' else None,
                'is_command_node': True,
            })
        elif status == 'break':
            findings.append({
                'type': 'iran_coordination_break',
                'message': 'Coordination no longer assumed: a proxy group broke with Iran',
                'signal': coordination.get('text', ''),
                'is_command_node': False,
            })
        elevated_proxies = proxy_detail.get('elevated_proxies', {})
        n_elevated = proxy_detail.get('n_elevated', 0)

        if n_elevated >= 2:
            findings.append({
                'type': 'proxy_activation',
                'message': f"Iran proxy network activation — {n_elevated} theater(s) simultaneously elevated",
                'elevated_proxies': elevated_proxies,
                'proxy_activation_level': proxy_activation_level,
                'confidence': min(n_elevated * 25 + proxy_activation_level * 5, 95),
                'signal': 'Multiple Iran-directed theaters elevated simultaneously',
                'is_command_node': status != 'break',
            })

        if proxy_detail.get('synchronized_language'):
            findings.append({
                'type': 'proxy_language_sync',
                'message': 'Synchronized language detected across proxy theaters',
                'shared_phrases': proxy_detail.get('shared_phrases', []),
                'confidence': 75,
                'signal': 'Proxies using similar framing within 14h — narrative coordination from Iran likely',
                'is_command_node': True,
            })

        if proxy_detail.get('shared_target_convergence'):
            findings.append({
                'type': 'proxy_target_convergence',
                'message': 'Proxies converging on same target sets',
                'shared_targets': proxy_detail.get('shared_targets', []),
                'confidence': 80,
                'signal': 'Multiple proxy theaters referencing same targets — possible coordinated targeting directive',
                'is_command_node': True,
            })

    except Exception as e:
        print(f"[Iran Rhetoric] Cross-theater detection error: {e}")

    return findings


# ============================================
# RSS FEEDS
# ============================================
RHETORIC_RSS_FEEDS = [
    # Iranian state media (English)
    ("https://news.google.com/rss/search?q=site:presstv.ir&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://en.mehrnews.com/rss", 1.0),
    ("https://news.google.com/rss/search?q=IRGC+Iran+missile+drone+when:7d&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Khamenei+statement+when:7d&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Iran+Quds+Force+proxy+when:7d&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Operation+True+Promise+Iran&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Iran+nuclear+natanz+when:7d&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=Iran+strait+hormuz+when:7d&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=Iran+protests+economy+when:7d&hl=en&gl=US&ceid=US:en", 0.9),
    ("https://news.google.com/rss/search?q=Iran+US+war+when:7d&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Iran+Israel+war+when:7d&hl=en&gl=US&ceid=US:en", 1.0),
    # Iran International (opposition — domestic pressure signals)
    ("https://news.google.com/rss/search?q=site:iranintl.com/en&hl=en&gl=US&ceid=US:en", 0.95),
    # CENTCOM
    ("https://news.google.com/rss/search?q=CENTCOM+Iran+strikes+when:7d&hl=en&gl=US&ceid=US:en", 0.95),
    # Arabic — Iranian state/proxy framing
    ("https://news.google.com/rss/search?q=إيران+الحرس+الثوري+when:7d&hl=ar&gl=SA&ceid=SA:ar", 1.0),
    ("https://news.google.com/rss/search?q=خامنئي+بيان+when:7d&hl=ar&gl=SA&ceid=SA:ar", 1.0),
    ("https://news.google.com/rss/search?q=عملية+الوعد+الصادق+إيران&hl=ar&gl=SA&ceid=SA:ar", 1.0),
    ("https://news.google.com/rss/search?q=إيران+محور+المقاومة+when:7d&hl=ar&gl=SA&ceid=SA:ar", 0.95),
    # Farsi — 2-3 focused queries only (GDELT Farsi errors under load)
    ("https://news.google.com/rss/search?q=سپاه+پاسداران+عملیات+when:7d&hl=fa&gl=IR&ceid=IR:fa", 0.95),
    ("https://news.google.com/rss/search?q=خامنه‌ای+بیانیه+when:7d&hl=fa&gl=IR&ceid=IR:fa", 0.95),
    # Hebrew — Israeli perspective on Iran
    ("https://news.google.com/rss/search?q=איראן+תקיפה+when:7d&hl=iw&gl=IL&ceid=IL:iw", 0.9),
    # Israeli shadow war / nuclear red line signals (v2.1)
    ("https://news.google.com/rss/search?q=Israel+Iran+nuclear+red+line+when:7d&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=Mossad+Iran+operation+when:7d&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=Israel+Iran+deal+opposition+when:7d&hl=en&gl=US&ceid=US:en", 0.9),
    # Trump / US Iran pressure signals (v2.1)
    ("https://news.google.com/rss/search?q=Trump+Iran+nuclear+deal+when:7d&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Trump+warns+Iran+when:7d&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Trump+maximum+pressure+Iran+when:7d&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=Witkoff+Iran+deal+when:7d&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=Rubio+Iran+sanctions+when:7d&hl=en&gl=US&ceid=US:en", 0.9),
    # Truth Social — Trump direct statements (public RSS, no auth required)
    ("https://truthsocial.com/@realDonaldTrump.rss", 1.1),
    # Nitter deprecated platform-wide. Trump direct still captured via
    # Truth Social RSS (above, weight 1.1). Leaving this commented out
    # as a marker — replace with Bluesky mirror (@realdonaldtrump.govmirrors.com)
    # in a future session when we port Bluesky to the ME backend.
    # ("https://nitter.poast.org/realDonaldTrump/rss", 1.0),
    # ============================================
    # v2.2.0 (April 2026) — Israeli + ME investigative feeds
    # Same augmentation as China/Taiwan trackers. Catches stories
    # like FT TEE-01B satellite fusion story that Iranian state
    # media will NEVER break but IDF-adjacent press and premier
    # investigative outlets surface first.
    # ============================================
    # Israeli press — breaks China/Russia-Iran cooperation stories first
    # Dec 24 2026: rss.jpost.com's headlines feed stopped in June 2025; this one is current.
    ("https://www.jpost.com/rss/rssfeedsfrontpage.aspx", 0.95),
    ("https://news.google.com/rss/search?q=site:timesofisrael.com&hl=en&gl=US&ceid=US:en", 0.95),
    # ME regional analysis — China/Russia engagement in Gulf & Levant
    ("https://www.al-monitor.com/rss", 0.90),
    ("https://www.middleeasteye.net/rss.xml", 0.85),
    # Premier investigative — intelligence/finance scoops (FT, Reuters)
    ("https://www.ft.com/world?format=rss", 1.0),
    ("https://feeds.reuters.com/Reuters/worldNews", 1.0),
    # Targeted queries for China-Iran axis specifically
    ("https://news.google.com/rss/search?q=China+Iran+military+OR+satellite+OR+MANPADS+when:7d&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=IRGC+Chinese+satellite+OR+IRGC+Chinese+weapons+when:7d&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Russia+satellite+Iran+targeting+when:7d&hl=en&gl=US&ceid=US:en", 1.0),
    # ── v2.4 — Targeted queries for Iran-Russia DIPLOMATIC coordination ──
    # Catches NYT/Reuters analytical framing on top-level meetings,
    # mediation substitution, UN cover, uranium handover. Iranian state
    # media reports the meeting fact; Western OSINT reports the substance.
    ("https://news.google.com/rss/search?q=Araghchi+Putin+OR+%22Iran+foreign+minister%22+Russia+when:7d&hl=en&gl=US&ceid=US:en", 1.05),
    ("https://news.google.com/rss/search?q=Russia+veto+Iran+OR+%22Hormuz+resolution%22+when:7d&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Russia+uranium+Iran+OR+%22Caspian%22+Iran+trade+when:7d&hl=en&gl=US&ceid=US:en", 0.95),
    # Barak Ravid — first-mover Israel/Iran OSINT journalist (v2.3)
    # 2 queries — Ravid covers Iran less centrally than Israel/Lebanon
    # but his US-Iran ceasefire + nuclear deal scoops are high-value
    ('https://news.google.com/rss/search?q=%22Barak+Ravid%22+Iran&hl=en&gl=US&ceid=US:en', 1.2),
    ('https://news.google.com/rss/search?q=%22%D7%91%D7%A8%D7%A7+%D7%A8%D7%91%D7%99%D7%93%22+%D7%90%D7%99%D7%A8%D7%90%D7%9F&hl=iw&gl=IL&ceid=IL:iw', 1.2),
]

# ============================================
# NITTER -- Primary source Twitter/X accounts
# Iran-specific: Trump, Rubio, CENTCOM, IDF, Witkoff
# Mirror fallback — no API key required.
# ============================================
NITTER_MIRRORS = [
    "nitter.poast.org",
    "nitter.privacydev.net",
    "nitter.woodland.cafe",
]

NITTER_ACCOUNTS_IRAN = [
    ("realDonaldTrump", 1.3, "Trump — Iran ultimatum, deal, maximum pressure direct statements"),
    ("SecRubio",        1.2, "US SecState — Iran sanctions, deal signals, red lines"),
    ("CENTCOM",         1.1, "CENTCOM — force posture, Houthi strikes, carrier deployments"),
    ("POTUS",           1.0, "White House — executive Iran policy"),
    ("StateDept",       1.0, "State Dept — diplomatic signals, sanctions"),
    ("Witkoff",         1.1, "Steve Witkoff — Iran nuclear deal envoy"),
    ("IDF",             1.1, "IDF — strike posture, Iran targeting language"),
    ("AvichayAdraee",   1.0, "IDF Arabic spokesperson — strike claims vs Iran/proxies"),
    ("IsraeliPM",       1.1, "Israeli PM — Iran red line statements"),
    ("IranIntl",        1.0, "Iran International — opposition, domestic signals"),
    ("AlinejadMasih",   0.9, "Iranian activist — domestic pressure signals"),
    ("ElintNews",       0.9, "ELINT News — Iran missile/nuclear OSINT"),
    ("LongWarJournal",  0.9, "Long War Journal — proxy network analysis"),
]


def _fetch_nitter_iran(username, weight=1.0, timeout=8):
    import re as _re
    headers = {"User-Agent": "Mozilla/5.0 (compatible; AsifahAnalytics/1.0)"}
    for mirror in NITTER_MIRRORS:
        url = f"https://{mirror}/{username}/rss"
        try:
            resp = requests.get(url, headers=headers, timeout=timeout)
            if resp.status_code != 200:
                continue
            root = ET.fromstring(resp.content)
            posts = []
            for item in root.findall(".//item")[:20]:
                title_el   = item.find("title")
                link_el    = item.find("link")
                pubdate_el = item.find("pubDate")
                desc_el    = item.find("description")
                if title_el is None:
                    continue
                title = title_el.text or ""
                link  = link_el.text if link_el is not None else ""
                pub   = ""
                if pubdate_el is not None and pubdate_el.text:
                    try:
                        pub = parsedate_to_datetime(pubdate_el.text).isoformat()
                    except Exception:
                        pub = pubdate_el.text
                desc = ""
                if desc_el is not None and desc_el.text:
                    desc = _re.sub(r"<[^>]+>", "", desc_el.text)[:300]
                posts.append({
                    "title":       title,
                    "url":         link,
                    "published":   pub,
                    "description": desc,
                    "source":      f"Nitter @{username}",
                    "weight":      weight,
                })
            if posts:
                print(f"[Iran Rhetoric/Nitter] @{username}: {len(posts)} posts via {mirror}")
                return posts
        except Exception as e:
            print(f"[Iran Rhetoric/Nitter] @{username} {mirror} failed: {str(e)[:60]}")
            continue
    print(f"[Iran Rhetoric/Nitter] @{username}: all mirrors failed")
    return []


def fetch_nitter_iran(days=3):
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    all_posts = []
    seen = set()
    for username, weight, desc in NITTER_ACCOUNTS_IRAN:
        posts = _fetch_nitter_iran(username, weight=weight)
        for p in posts:
            if p["url"] in seen:
                continue
            try:
                pub = datetime.fromisoformat(p["published"].replace("Z", "+00:00"))
                if pub.tzinfo is None:
                    pub = pub.replace(tzinfo=timezone.utc)
                if pub < cutoff:
                    continue
            except Exception:
                pass
            seen.add(p["url"])
            all_posts.append(p)
        time.sleep(0.3)
    print(f"[Iran Rhetoric/Nitter] Total: {len(all_posts)} posts")
    return all_posts


REDDIT_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
IRAN_SUBREDDITS = ['iran', 'geopolitics', 'CredibleDefense', 'worldnews', 'IRG']
IRAN_REDDIT_KEYWORDS = [
    'irgc', 'iran missile', 'iran strike', 'khamenei',
    'iran nuclear', 'iran protests', 'iran war', 'quds force',
    'operation true promise', 'iran proxy', 'iran hezbollah',
]

ACTOR_KEYWORDS = {
    'khamenei':     ['khamenei', 'supreme leader', 'mojtaba', 'mujtaba', 'مجتبی',
                     'خامنه‌ای', 'المرشد', 'خامنئي'],
    'irgc':         ['irgc', 'revolutionary guard', 'quds force', 'pasdaran',
                     'سپاه', 'فيلق القدس', 'حرس الثوري', 'operation true promise'],
    'iran_gov':     ['iran foreign ministry', 'pezeshkian', 'araghchi',
                     'tehran says', 'iran official', 'وزارت خارجه', 'وزارة الخارجية الإيرانية'],
    'iran_people':  ['iran protests', 'iran demonstrations', 'iran economy',
                     'iran rial', 'iran unrest', 'اعتراضات ایران', 'احتجاجات إيران'],
    'hezbollah_iran': ['hezbollah iran', 'iran hezbollah', 'iran directs hezbollah',
                       'حزب الله وإيران', 'resistance axis lebanon'],
    'houthi_iran':  ['houthi iran', 'iran houthi', 'iran ansar allah',
                     'الحوثيون وإيران', 'iran red sea'],
    'pmf_iran':     ['pmf iran', 'iran pmf', 'quds force iraq', 'iran militia iraq',
                     'الحشد الشعبي وإيران', 'فيلق القدس يوجه'],
    # v1.2.0 — Axis actors split into China and Russia tracks
    'china_iran_axis': [
        # Direct mentions (both orders)
        'china iran', 'iran china', 'chinese iran', 'iran chinese',
        'beijing tehran', 'tehran beijing', 'china tehran', 'beijing iran',
        # Material/capability transfers
        'china arms iran', 'china backs iran', 'china supplies iran',
        'china military aid iran', 'china iran axis',
        # ISR / satellite (multiple word orders for FT-style headlines)
        'chinese satellite', 'chinese spy satellite', 'china satellite iran',
        'chinese satellite iran', 'iran chinese satellite',
        'irgc chinese', 'chinese isr', 'china ground station iran',
        # Named entities from TEE-01B story
        'tee-01b', 'tee01b', 'emposat', 'earth eye co', 'earth eye',
        # Cross-language
        'چین ایران', 'ایران چین',
        'الصين إيران', 'إيران الصين',
    ],
    'russia_iran_axis': ['russia iran', 'moscow tehran', 'russian iran',
                         'russia arms iran', 'russia backs iran',
                         'russian satellite iran', 'russia launches iran',
                         'russia supplies iran', 'russia iran military',
                         'russian targeting iran', 'russian rocket iran',
                         # v2.4 — top-level diplomatic / mediation
                         # (v1.8.0: bare 'araghchi' / 'mojtaba' / 'iran foreign
                         # minister' / 'witkoff' / 'pakistan and oman' removed --
                         # every Araghchi or Mojtaba story counted as Russia-Iran
                         # coordination. Names now need a Russia co-term; see
                         # RUSSIA_COTERMS in classify_articles.)
                         'araghchi lavrov', 'araghchi moscow', 'araghchi putin',
                         'foreign minister moscow', 'foreign minister putin',
                         'russia veto', 'hormuz resolution',
                         'iranian uranium', 'kremlin uranium',
                         'caspian sea', 'via the caspian',
                         'moscow mediation',
                         'روسیه ایران', 'روسيا إيران',
                         'عراقچی', 'مجتبی خامنه‌ای'],
    'israel_iran':  ['israel iran', 'israel strikes iran', 'idf iran',
                     'netanyahu iran', 'mossad iran', 'israel red line iran',
                     'israel nuclear iran', 'israel sabotage iran',
                     'ישראל איראן', 'מוסד איראן', 'إسرائيل إيران', 'الموساد إيران',
                     # v1.3.0 Hebrew expansion. IRAN_CHANNELS carries four Hebrew-language
                     # sources (AbuAliExpress, kann_news, amitsegal, ramreports), and Israeli
                     # channels are consistently first to report strikes inside Iran. Only two
                     # Hebrew tokens existed here, so that reporting matched almost nothing.
                     # Geresh/apostrophe forms deliberately omitted: they break string
                     # literals and Hebrew media uses both spellings anyway.
                     'איראן',                     # Iran
                     'טהרן',                      # Tehran
                     'משמרות המהפכה',             # Revolutionary Guard (IRGC)
                     'כוח קודס',                  # Quds Force
                     'תקיפה באיראן',              # strike in Iran
                     'תקיפות באיראן',             # strikes in Iran
                     'צה"ל תקף באיראן',           # IDF struck in Iran
                     'חיל האוויר באיראן',         # air force in Iran
                     'הפצצה באיראן',              # bombing in Iran
                     'חיסול באיראן',              # assassination in Iran
                     'מתקן גרעיני',               # nuclear facility
                     'הגרעין האיראני',            # the Iranian nuclear programme
                     'נתנז',                      # Natanz
                     'פורדו',                     # Fordow
                     'העשרת אורניום',             # uranium enrichment
                     'שיגור מאיראן',              # launch from Iran
                     'מטח מאיראן',                # barrage from Iran
                     'טילים איראניים',            # Iranian missiles
                     'כטבם איראני',               # Iranian UAV (no-geresh form)
                     'איום איראני',               # Iranian threat
                     'קו אדום איראן',             # red line Iran
                     'הסכם הגרעין',               # the nuclear deal
                     'חמינאי',                    # Khamenei
                     'משטר האייתולות',            # regime of the ayatollahs
                     'חיזבאללה איראן',            # Hezbollah Iran
                     'שלוחי איראן',               # Iran proxies
                     'ציר ההתנגדות',              # axis of resistance
                     'החותים איראן',              # the Houthis Iran
                     ],
    'us_iran':      ['us strikes iran', 'centcom iran', 'us iran war',
                     'pentagon iran', 'trump iran', 'trump warns iran',
                     'trump threatens iran', 'trump maximum pressure',
                     'witkoff iran', 'rubio iran',
                     'القوات الأمريكية إيران', 'ترامب إيران'],
}


def fetch_reddit_iran(days=3):
    # v-Dec19-2026: Reddit closed its public feeds (see reddit_status.py).
    from reddit_status import reddit_off
    if reddit_off('Iran Rhetoric'):
        return []
    time_filter = 'day' if days <= 1 else 'week' if days <= 7 else 'month'
    query = ' OR '.join(IRAN_REDDIT_KEYWORDS[:4])
    posts = []
    for subreddit in IRAN_SUBREDDITS:
        try:
            time.sleep(2)
            url = f'https://www.reddit.com/r/{subreddit}/search.json'
            params = {'q': query, 'restrict_sr': 'true', 'sort': 'new',
                      't': time_filter, 'limit': 25}
            resp = requests.get(url, params=params,
                                headers={'User-Agent': REDDIT_USER_AGENT}, timeout=10)
            if resp.status_code != 200:
                continue
            children = resp.json().get('data', {}).get('children', [])
            count = 0
            for post in children:
                pd = post.get('data', {})
                title = pd.get('title', '')
                text_lower = f"{title} {pd.get('selftext','')}".lower()
                if not any(kw in text_lower for kw in IRAN_REDDIT_KEYWORDS):
                    continue
                posts.append({
                    'title': title[:200],
                    'url': f"https://www.reddit.com{pd.get('permalink','')}",
                    'published': datetime.fromtimestamp(
                        pd.get('created_utc', 0), tz=timezone.utc).isoformat(),
                    'description': pd.get('selftext', '')[:300],
                    'source': f'r/{subreddit}',
                    'weight': 0.9,
                })
                count += 1
            print(f"[Iran Rhetoric/Reddit] r/{subreddit}: {count} posts")
        except Exception as e:
            print(f"[Iran Rhetoric/Reddit] r/{subreddit} error: {e}")
    return posts


# ============================================
# ARTICLE FETCHING
# ============================================
def fetch_rhetoric_articles(days=3):
    articles = []
    since = datetime.now(timezone.utc) - timedelta(days=days)

    # RSS
    for feed_url, weight in RHETORIC_RSS_FEEDS:
        try:
            resp = requests.get(feed_url, timeout=12,
                                headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                continue
            root = ET.fromstring(resp.content)
            for item in root.findall('.//item'):
                title = item.findtext('title', '')
                url   = item.findtext('link', '')
                pub   = item.findtext('pubDate', '')
                desc  = item.findtext('description', '')
                # Dec 24 2026: some feeds (Jerusalem Post) open the summary with a picture
                # tag whose caption fills the 300 characters kept below. Drop the picture,
                # so the summary itself is read and an old photo's caption is not.
                desc  = re.sub(r'<img\b[^>]*>', ' ', desc or '').strip()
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
                    'title': title,
                    'url': url,
                    'published': pub_str if isinstance(pub_str, str) else '',
                    'description': desc[:300],
                    'source': feed_url.split('q=')[1].split('&')[0] if 'q=' in feed_url else 'RSS',
                    'weight': weight,
                })
        except Exception as e:
            print(f"[Iran Rhetoric RSS] Error: {str(e)[:80]}")

    print(f"[Iran Rhetoric] RSS: {len(articles)} articles")

    # Telegram — primary Persian/Arabic signal source
    if TELEGRAM_AVAILABLE:
        try:
            tg_messages = fetch_telegram_signals_iran(hours_back=days * 24)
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
                    'weight': 1.3,  # Telegram gets highest boost — real-time Persian/Arabic
                    'views': msg.get('views', 0),
                    'forwards': msg.get('forwards', 0),
                })
                tg_count += 1
            print(f"[Iran Rhetoric] Telegram: {tg_count} messages (primary Persian/Arabic source)")
        except Exception as e:
            print(f"[Iran Rhetoric] Telegram error: {e}")

    # Reddit — domestic pressure signals
    try:
        reddit_posts = fetch_reddit_iran(days=days)
        articles.extend(reddit_posts)
        print(f"[Iran Rhetoric] Reddit: {len(reddit_posts)} posts")
    except Exception as e:
        print(f"[Iran Rhetoric] Reddit error: {e}")

    # GDELT — balanced, Farsi limited to avoid overload
    gdelt_queries = {
        'eng': [
            'IRGC Iran missile strike',
            'Khamenei statement warns',
            'Iran proxy coordination hezbollah houthi',
            'Operation True Promise Iran wave',
            'Iran nuclear natanz enrichment',
            'Iran strait hormuz threat',
        ],
        'ara': [
            'إيران الحرس الثوري عملية',
            'خامنئي بيان تحذير',
            'محور المقاومة إيران تنسيق',
            'عملية الوعد الصادق',
        ],
        'fas': [
            # Only 2 focused Farsi queries — GDELT Farsi errors under load
            'سپاه پاسداران عملیات موشکی',
            'خامنه‌ای بیانیه هشدار',
        ],
    }

    gdelt_count = 0
    for lang, queries in gdelt_queries.items():
        for query in queries:
            try:
                if _GDELT_GATEWAY:
                    # Gateway owns retry, pacing and timeout. Iran already used
                    # a generous 45s here -- the problem was never this call's
                    # patience, it was a dozen other callers racing it.
                    for art in _gw_fetch(query, language=lang,
                                         timespan=f'{days}d', maxrecords=25,
                                         label=f'iran/{lang}'):
                        articles.append({
                            'title': art.get('title', ''),
                            'url': art.get('url', ''),
                            'published': art.get('published', ''),
                            'description': art.get('title', ''),
                            'source': f'GDELT ({lang})',
                            'weight': 0.9,
                        })
                        gdelt_count += 1
                    continue

                params = {
                    'query': query, 'mode': 'artlist', 'maxrecords': 25,
                    'timespan': f'{days}d', 'format': 'json', 'sourcelang': lang,
                }
                resp = None
                for attempt in range(2):
                    try:
                        resp = requests.get(GDELT_BASE_URL, params=params, timeout=45)
                        if resp.status_code == 200:
                            break
                    except requests.Timeout:
                        if attempt == 0:
                            time.sleep(3)
                            continue
                        raise
                if resp and resp.status_code == 200:
                    try:
                        data = resp.json()
                    except Exception:
                        continue
                    for art in data.get('articles', []):
                        articles.append({
                            'title': art.get('title', ''),
                            'url': art.get('url', ''),
                            'published': art.get('seendate', ''),
                            'description': art.get('title', ''),
                            'source': f'GDELT ({lang})',
                            'weight': 0.9,
                        })
                        gdelt_count += 1
            except Exception as e:
                print(f"[Iran Rhetoric GDELT] {lang} error: {str(e)[:60]}")
            time.sleep(0.8)  # Slightly longer delay — GDELT is under load

    print(f"[Iran Rhetoric] GDELT: {gdelt_count} articles")

    if direct_feeds:
        articles += direct_feeds.fill('iran', articles, days)
    # Deduplicate
    seen = set()
    unique = []
    for a in articles:
        u = a.get('url', '')
        if u and u not in seen:
            seen.add(u)
            unique.append(a)

    # Nitter — primary source accounts (v2.1)
    try:
        nitter_posts = fetch_nitter_iran(days=days)
        for p in nitter_posts:
            u = p.get('url', '')
            if u and u not in seen:
                seen.add(u)
                unique.append(p)
    except Exception as e:
        print(f"[Iran Rhetoric] Nitter error: {e}")

    tg_c  = sum(1 for a in unique if 'Telegram' in str(a.get('source', '')))
    nit_c = sum(1 for a in unique if 'Nitter' in str(a.get('source', '')))
    red_c = sum(1 for a in unique if str(a.get('source', '')).startswith('r/'))
    rss_c = len(unique) - tg_c - nit_c - red_c
    print(f"[Iran Rhetoric] Total unique: {len(unique)} ({rss_c} RSS/GDELT + {tg_c} TG + {nit_c} Nitter + {red_c} Reddit)")

    # Dec 19 2026 -- Article Reader: title-only items (GDELT, one-line feeds)
    # get the opening paragraphs of the article itself. Google News links are
    # skipped (they cannot be opened directly). See article_reader.py.
    try:
        from article_reader import enrich_thin_articles
        enrich_thin_articles(unique, label='iran')
    except Exception as e:
        print(f"[Iran Rhetoric] article reader skipped: {str(e)[:80]}")
    return unique


# ============================================
# CLASSIFY ARTICLES
# ============================================
RUSSIA_COTERMS = ('russia', 'russian', 'moscow', 'kremlin', 'putin', 'lavrov',
                  'روسیه', 'روسيا', 'مسکو', 'موسكو')
IRAN_PRINCIPALS = ('araghchi', 'mojtaba', 'mujtaba', 'pezeshkian', 'larijani', 'rezaei',
                   'iran foreign minister', 'iranian foreign minister')
KHAMENEI_RETROSPECTIVE = ('khamenei was killed', 'killing of khamenei', 'khamenei killed',
                          'killed khamenei', 'late supreme leader', 'death of khamenei',
                          "khamenei's death", 'assassination of khamenei',
                          'since khamenei', 'after khamenei', 'ali khamenei, who')


def classify_articles(articles, proxy_activation_level):
    """
    Classify articles. Reporting actors get downgraded.
    Operation True Promise patterns detected separately.
    Proxy directive language tracked as coordination signal.
    """
    actor_results = {
        actor_id: {
            'name': info['name'],
            'flag': info['flag'],
            'icon': info['icon'],
            'color': info['color'],
            'role': info['role'],
            'statement_count': 0,
            'irgc_direct_score': 0,
            'nuclear_score': 0,
            'domestic_score': 0,
            'regional_score': 0,
            'soft_power_score': 0,
            'max_level': 0,
            'top_articles': [],
            'silence_alert': False,
            'specificity_scores': [],
        }
        for actor_id, info in ACTORS.items()
    }

    theatre_summary = {
        'irgc_direct_max': 0,
        'nuclear_max': 0,
        # Attacks ON Iranian nuclear infrastructure. Tracked separately from
        # nuclear_max so "Iran's facilities were struck" and "Iran is moving
        # toward a weapon" stay distinguishable -- they share vocabulary but
        # are opposite findings, and during an air campaign the first would
        # otherwise pin the second at threshold indefinitely.
        'nuclear_inbound_max': 0,
        'nuclear_inbound_trigger': '',
        # RUMINT provenance for the nuclear axis. Populated during the scan and
        # resolved AFTER it -- a cap can only be applied once all sources for a
        # given level are known, since corroboration is a property of the set.
        '_nuc_by_level': {},        # level -> {'social': set(), 'hard': set()}
        '_leads': [],               # every story with a level of its own; lead_stories() picks from it
        'nuclear_rumint': {},
        'domestic_max': 0,
        'regional_max': 0,
        'soft_power_max': 0,
        'diplomatic_max': 0,   # v1.1: De-escalation signals
        'total_articles': len(articles),
        'operation_true_promise_signals': [],
        'proxy_directive_signals': [],
        'proxy_break_signals': [],
        'all_specificity_scores': [],
    }

    for article in articles:
        text = f"{article.get('title', '')} {article.get('description', '')}".lower()
        pub_date = article.get('published', '')
        _rec_w = _recency_weight(pub_date)  # recency decay weight for this article

        # Operation True Promise detection
        otp_hits = _otp_hits(text)
        if otp_hits:
            theatre_summary['operation_true_promise_signals'].append({
                'phrase': otp_hits[0],
                'article': article.get('title', '')[:100],
                'published': pub_date,
                'source': article.get('source', ''),
            })

        # Proxy directive language
        directive_hits = [p for p in PROXY_DIRECTIVE_LANGUAGE if p in text]
        if directive_hits:
            theatre_summary['proxy_directive_signals'].append({
                'phrase': directive_hits[0],
                'article': article.get('title', '')[:100],
                'published': pub_date,
            })

        # Hezbollah / Houthis breaking with Iran (coordination default)
        for _gid, _phrase in _break_hits(article, text):
            theatre_summary['proxy_break_signals'].append({
                'group': _gid, 'phrase': _phrase,
                'outlet': _article_outlet(article),
                'title': article.get('title', '')[:140],
                'published': pub_date,
            })

        # Specificity
        spec_score, _ = _score_specificity(text)
        if spec_score > 0:
            theatre_summary['all_specificity_scores'].append(spec_score)

        # Reporting language check
        is_reporting_context = any(phrase in text for phrase in REPORTING_LANGUAGE)

        # Multi-actor matching
        matched_actors = []
        for actor_id in ACTORS:
            for kw in ACTOR_KEYWORDS.get(actor_id, []):
                if kw.lower() in text:
                    matched_actors.append(actor_id)
                    break
        # v1.8.0 (Oct 31 2026) -- two gates on actor attribution:
        #  (1) Russia-Iran axis needs Russia IN the article. Without it, any
        #      story naming Iran's FM or leader lifted the Russia axis.
        #  (2) A story ABOUT Ali Khamenei's killing is history, not a statement
        #      by the Supreme Leader -- unless the current leader is named too.
        if 'russia_iran_axis' in matched_actors and not any(c in text for c in RUSSIA_COTERMS):
            matched_actors.remove('russia_iran_axis')
        # ...and an Iranian principal named WITH Russia in the same article is
        # the top-level coordination the v2.4 name keywords were reaching for.
        if 'russia_iran_axis' not in matched_actors and \
                any(n in text for n in IRAN_PRINCIPALS) and \
                any(c in text for c in RUSSIA_COTERMS):
            matched_actors.append('russia_iran_axis')
        if 'khamenei' in matched_actors and any(r in text for r in KHAMENEI_RETROSPECTIVE) \
                and not any(m in text for m in ('mojtaba', 'mujtaba', 'مجتبی', 'مجتبى')):
            matched_actors.remove('khamenei')

        if not matched_actors:
            continue

        _head = str(article.get('title', '') or '').lower()
        _own = (0, False)           # this story's own level, and whether its headline shows why
        for actor_id in matched_actors:
            ar = actor_results[actor_id]
            ar['statement_count'] += 1
            if spec_score > 0:
                ar['specificity_scores'].append(spec_score)

            if len(ar['top_articles']) < 5:
                ar['top_articles'].append({
                    'title': article.get('title', '')[:120],
                    'url': article.get('url', ''),
                    'source': article.get('source', ''),
                    'published': pub_date,
                    'specificity_score': spec_score,
                })

            # Score vectors with reporting downgrade
            for level in range(5, 0, -1):
                # IRGC Direct
                for kw in IRGC_DIRECT_TRIGGERS.get(level, []):
                    if kw in text:
                        effective_level = level
                        if actor_id in REPORTING_ACTORS and level >= 3 and is_reporting_context:
                            effective_level = 2
                        effective_level = _decay_level(effective_level, _rec_w)
                        _dl = _decay_level(level, _rec_w)
                        _own = max(_own, (effective_level, kw in _head))
                        if effective_level > ar['irgc_direct_score']:
                            ar['irgc_direct_score'] = effective_level
                        if _dl > theatre_summary['irgc_direct_max']:
                            theatre_summary['irgc_direct_max'] = _dl
                        break

                # Nuclear -- INBOUND (attacks on Iranian nuclear infrastructure).
                # Scored on its own ladder; feeds the kinetic reading, never the
                # nuclear-posture one.
                for kw in NUCLEAR_INBOUND_TRIGGERS.get(level, []):
                    if kw in text:
                        _dl_in = _decay_level(level, _rec_w)
                        if _dl_in > theatre_summary['nuclear_inbound_max']:
                            theatre_summary['nuclear_inbound_max'] = _dl_in
                            theatre_summary['nuclear_inbound_trigger'] = kw
                        break

                # Nuclear -- OUTBOUND posture
                for kw in NUCLEAR_TRIGGERS.get(level, []):
                    if kw in text:
                        # Record WHO said it before recording the level. The cap
                        # is resolved after the scan because corroboration is a
                        # property of the whole source set, not of one article.
                        _src = article.get('source', '') or ''
                        _bucket = theatre_summary['_nuc_by_level'].setdefault(
                            level, {'social': set(), 'hard': set()})
                        if _is_social_source(_src):
                            _bucket['social'].add(_src)
                        else:
                            _bucket['hard'].add(_src)
                        effective_level = level
                        if actor_id in REPORTING_ACTORS and level >= 4 and is_reporting_context:
                            effective_level = 3
                        effective_level = _decay_level(effective_level, _rec_w)
                        _dl = _decay_level(level, _rec_w)
                        _own = max(_own, (effective_level, kw in _head))
                        if effective_level > ar['nuclear_score']:
                            ar['nuclear_score'] = effective_level
                        if _dl > theatre_summary['nuclear_max']:
                            theatre_summary['nuclear_max'] = _dl
                        break

                # Domestic
                for kw in DOMESTIC_TRIGGERS.get(level, []):
                    if kw in text:
                        _dl = _decay_level(level, _rec_w)
                        _own = max(_own, (_dl, kw in _head))
                        if _dl > ar['domestic_score']:
                            ar['domestic_score'] = _dl
                        if _dl > theatre_summary['domestic_max']:
                            theatre_summary['domestic_max'] = _dl
                        break

                # Regional
                for kw in REGIONAL_TRIGGERS.get(level, []):
                    if kw in text:
                        effective_level = level
                        if actor_id in REPORTING_ACTORS and level >= 3 and is_reporting_context:
                            effective_level = 2
                        effective_level = _decay_level(effective_level, _rec_w)
                        _dl = _decay_level(level, _rec_w)
                        _own = max(_own, (effective_level, kw in _head))
                        if effective_level > ar['regional_score']:
                            ar['regional_score'] = effective_level
                        if _dl > theatre_summary['regional_max']:
                            theatre_summary['regional_max'] = _dl
                        break

                # Soft Power / Influence Operations
                for kw in SOFT_POWER_KEYWORDS.get(level, []):
                    if kw in text:
                        _dl = _decay_level(level, _rec_w)
                        if _dl > ar['soft_power_score']:
                            ar['soft_power_score'] = _dl
                        if _dl > theatre_summary['soft_power_max']:
                            theatre_summary['soft_power_max'] = _dl
                        break

                # ── v1.1: Diplomatic Track (de-escalation, REDUCES pressure) ──
                for kw in DIPLOMATIC_TRIGGERS.get(level, []):
                    if kw in text:
                        _dl = _decay_level(level, _rec_w)
                        if _dl > theatre_summary['diplomatic_max']:
                            theatre_summary['diplomatic_max'] = _dl
                        break
        if _own[0]:
            theatre_summary['_leads'].append((_own[0], _own[1], article))

    # Per-actor finalization
    for actor_id, ar in actor_results.items():
        ar['max_level'] = max(
            ar['irgc_direct_score'], ar['nuclear_score'],
            ar['domestic_score'], ar['regional_score'],
            ar['soft_power_score']
        )
        ar['escalation_level'] = ar['max_level']
        ar['escalation_label'] = ESCALATION_LEVELS.get(ar['max_level'], {}).get('label', 'Baseline')
        ar['escalation_color'] = ESCALATION_LEVELS.get(ar['max_level'], {}).get('color', '#6b7280')

        baseline = ACTORS[actor_id].get('baseline_statements_per_week', 3)
        expected = baseline * (3 / 7.0)
        ar['silence_alert'] = ar['statement_count'] == 0 and expected >= 2

        specs = ar.pop('specificity_scores', [])
        ar['specificity_score'] = round(sum(specs) / len(specs), 1) if specs else 0

    return actor_results, theatre_summary


# ============================================
# THE STORY BEHIND THE LEVEL (Dec 27 2026)
# ============================================
# The level line says "the strongest reporting is ...". level_gate.py took the first story in
# the busiest actor's list. That list is in feed order, so on Dec 27 the line quoted a press
# conference for the anniversary of Soleimani's death. result['top_headlines'] now names the
# story (rhetoric_tracker.py does the same for Lebanon). It changes no level.
_CEREMONY_RX = re.compile(r"\banniversar|\bcommemorat|\bmemorial\b|\bmartyrdom\b|\bfuneral|\bin pictures\b|^(?:photos?|video)\b"
                          r"|سالگرد|سالروز|یادبود|ذكرى|תמונות", re.I)
LEAD_ACT_LEVEL = 4        # an attack between the US and Iran; only a story read at L5 is stronger
LEAD_UNDATED_CAP = 3      # Google gives old stories new dates: without the outlet's own date, a story counts as L3 at most


def lead_stories(leads, us_iran=None, now=None, keep=3):
    """The strongest stories of the week, best first: [{'title', 'url', 'source', 'published', 'level'}].

    1. The newest attack between the US and Iran, from us_iran_state.py (it has checked the date).
    2. The story with the highest level of its own. Then: its headline shows why, a news outlet
       before a social post, a date from the outlet itself, the newest.
    A ceremony or a story older than a week never leads."""
    now = now or datetime.now(timezone.utc)
    rows = []
    e = us_iran.get('newest') if isinstance(us_iran, dict) else None
    if isinstance(e, dict) and e.get('title') and us_iran.get('state') in ('strikes', 'war'):
        when = _parse_pub_date(e.get('when'))
        if when and now - when <= timedelta(days=RECENCY_FULL_DAYS):
            rows.append(((LEAD_ACT_LEVEL + 0.5, True, True, True, when.timestamp()),
                         {'title': e['title'], 'url': e.get('url', ''), 'source': e.get('outlet', ''),
                          'published': e['when'], 'level': LEAD_ACT_LEVEL}))
    for level, in_head, a in leads or []:
        title = ' '.join(str(a.get('title', '') or '').split())
        when = _parse_pub_date(a.get('published', ''))
        if not title or _CEREMONY_RX.search(title) or not when or now - when > timedelta(days=RECENCY_FULL_DAYS):
            continue
        if us_iran_state._sf._redated(a):       # the outlet itself shows an older date
            continue
        source = str(a.get('source', '') or '')
        news = not _is_social_source(source) and 't.me/' not in str(a.get('url', ''))
        dated = us_iran_state.article_dated(a, now)
        # A post on social media backs a report. It never leads while an outlet has a story.
        rank = 0 if not news else level if dated else min(level, LEAD_UNDATED_CAP)
        rows.append(((rank, in_head, news, dated, when.timestamp()),
                     {'title': title[:200], 'url': a.get('url', ''), 'source': source,
                      'published': a.get('published', ''), 'level': level}))
    rows.sort(key=lambda r: r[0], reverse=True)
    out, seen = [], set()
    for _, row in rows:
        k = row['title'].lower()[:60]
        if k not in seen:
            seen.add(k)
            out.append(row)
    return out[:keep]


# ============================================
# INBOUND PRESSURE -- Israel / US pressure ON Iran (v1.9.0, Nov 1 2026)
# ============================================
# The israel_iran and us_iran actor buckets were built to answer "how hard are
# Israel and the US pressing on Iran?" -- the interpreter reads their levels as
# "strike posture language" (US) and "nuclear red line language" (Israel). But
# the scorer only ran IRANIAN trigger lists over them, behind a reporting
# downgrade, so both read L0 on a day the bucket held "US Weighs Fresh Iran
# Strikes; CENTCOM Chief Briefs Trump On Military Options" and "Trump Warns 'US
# Can Strike Iran In 10 Minutes'". This scores them on their own terms.
#
# Direction-aware: the actor must appear BEFORE Iran in the headline ("Iran
# warns Israel" is Iranian rhetoric, not Israeli pressure). Ladder (cap L4 --
# a keyword count never asserts L5, L5_ASSERTION_RULE):
#   L4  strike on Iran by that actor (kinetic verb)            needs 2+ outlets
#   L3  decision / preparation (options briefed, date set,
#       forces deploying, "readies", "approves")                 needs 2+ outlets
#   L2  threat / warning / ultimatum
#   L1  actor + Iran in the same headline, 3+ times
# De-escalation headlines (talks, ceasefire, deal, letter) never count.
# These levels feed the two adversary buckets. They never raise the theatre level
# by themselves, but 3+ outlets at L4 are one of the two supports that let a
# reading of L4 stand (level_gate.py), so a wrong L4 here can lift Iran.
#
# Dec 27 2026: L4 is read by us_iran_state.classify(), the one house reader for
# "did the US or Israel strike Iran?". Before, three misreads lifted Iran from L3
# to L4: a threat ("US will hit"), a Telegram post counted as an outlet, and
# Israeli news from Lebanon that named Iran only in the outlet, Iran International.

_INB_ACTORS = {
    'israel': re.compile(r"\b(israel|israeli|idf|iaf|netanyahu|bibi|katz|zamir|mossad|dermer)\b|"
                         r"ישראל|צה\"?ל|נתניהו|כ\"ץ|إسرائيل|الاحتلال|اسرائیل|رژیم صهیونیستی|صهیونیست", re.I),
    'us': re.compile(r"\b(us|u\.s\.|usa|united states|american|america|washington|trump|pentagon|centcom|"
                     r"hegseth|rubio|vance|white house)\b|ארה\"?ב|טראמפ|הבית הלבן|אמריקה|أمريكا|الأمريكي|ترامب|"
                     r"واشنطن|آمریکا|ترامپ|واشنگتن|کاخ سفید", re.I),
}
_INB_IRAN = re.compile(r"\b(iran|iranian|tehran|isfahan|natanz|fordow|bushehr|kharg|irgc)\b|"
                       r"איראן|באיראן|טהרן|إيران|طهران|ایران|تهران", re.I)
_INB_KINETIC = re.compile(r"\b(strikes|struck|bombs|bombed|bombing|attacks|attacked|hits|hit|raids|raided|"
                          r"pounds|pounded|destroys|destroyed|airstrikes?)\b|תקף|תקפה|הפציץ|הפציצו|"
                          r"قصف|غارات|استهدف|حمله کرد|بمباران", re.I)
_INB_PREP = re.compile(r"\b(weighs?|weighing|considers?|considering|options|prepar\w*|readies|readying|plans?|"
                       r"planning|deploy\w*|carrier|bombers?|approv\w*|green.?light\w*|target list|"
                       r"briefs?|briefed|date set|countdown|mobiliz\w*|positions?)\b|תקיפה|לקראת|היערכות|"
                       r"החלטה|התאריך|יעדים|استعداد|تحضير|آماده|بررسی گزینه", re.I)
_INB_THREAT = re.compile(r"\b(warns?|warned|threat\w*|ultimatum|vows?|vowed|can strike|will strike|"
                         r"(?:will|would|could|may|might|can|going to) (?:\w+ )?(?:hit|bomb|attack|target)|retaliat\w*|consequences|red line)\b|מאיים|איום|אזהרה|"
                         r"يهدد|تهديد|يحذر|تهدید|هشدار", re.I)
_INB_DEESC = re.compile(r"\b(talks|negotiat\w*|ceasefire|cease-fire|truce|deal|agreement|letter|mediat\w*|"
                        r"diplomac\w*|de-escalat\w*|indirect)\b|מגעים|הפסקת אש|مفاوضات|هدنة|مذاکره|آتش‌بس", re.I)


_INB_SOCIAL = re.compile(r"(?:^|[\W_])(?:t\.me|telegram|reddit|youtube|x\.com|twitter|bsky|bluesky|facebook|instagram)(?:\W|$)", re.I)
_INB_OTHER_SCRIPT = re.compile(r"[\u0590-\u05ff\u067e\u0686\u0698\u06af\u06a9\u06cc]")      # Hebrew, and letters that only Persian uses


def _inb_outlet(article):
    """Distinct-outlet key: Google News titles end ' - Publisher'; else URL host; else source."""
    title = article.get('title', '') or ''
    if ' - ' in title:
        tail = title.rsplit(' - ', 1)[-1].strip()
        if 2 <= len(tail) <= 60:
            return tail.lower()
    url = article.get('url', '') or ''
    m = re.match(r'https?://([^/]+)/', url)
    if m and 'news.google' not in m.group(1):
        return m.group(1).lower().replace('www.', '')
    return (str(article.get('source', '')) or title[:40]).lower()


def _score_inbound_pressure(articles):
    """-> {'israel': {...}, 'us': {...}} each with level, label, outlets, evidence."""
    out = {}
    for actor, actor_rx in _INB_ACTORS.items():
        kinds = {}
        tiers = {4: {}, 3: {}, 2: {}, 1: {}}   # level -> {outlet: title}
        own4 = set()                           # L4 outlets whose story has the outlet's own date
        seen = set()
        for a in articles or []:
            title = (a.get('title', '') or '').strip()
            if not title or title in seen:
                continue
            seen.add(title)
            outlet = _inb_outlet(a)
            head = title.rsplit(' - ', 1)[0].strip() if ' - ' in title and outlet == title.rsplit(' - ', 1)[-1].strip().lower() else title
            t = head.lower()                  # without the outlet: "Iran International" is not Iran
            am, im = actor_rx.search(t), _INB_IRAN.search(t)
            if head not in kinds:
                kinds[head] = us_iran_state.classify(head) if actor_rx.search(t) else ('', '')
            kind, by = kinds[head]
            struck = kind in ('act', 'war') and by == actor       # also when the headline names only the Guards or a place
            if not struck and (not (am and im) or am.start() > im.start()):
                continue
            if not struck and _INB_DEESC.search(t):
                continue
            social = bool(_INB_SOCIAL.search('%s %s %s' % (outlet, a.get('url') or '', a.get('source') or '')))
            # Order matters: "weighs strikes" / "briefs on strike options" is
            # preparation, not a strike -- the planning verb wins over the noun.
            if struck:
                lvl = 4
            elif _INB_PREP.search(t):
                lvl = 3
            elif _INB_KINETIC.search(t) and not _INB_THREAT.search(t):
                lvl = 4 if _INB_OTHER_SCRIPT.search(t) else 1     # the house reader reads no Hebrew or Persian
            elif _INB_THREAT.search(t):
                lvl = 2
            else:
                lvl = 1
            if social:
                lvl = min(lvl, 2)             # a post is not an outlet: L3 and L4 need two outlets
            if lvl == 4 and us_iran_state.article_dated(a):
                own4.add(outlet)
            tiers[lvl].setdefault(outlet, title[:140])
        level, reason = 0, 'no actor-on-Iran headlines this cycle'
        for lv in (4, 3):
            if lv == 4 and len(tiers[4]) >= 2 and not own4:      # Google can put a new date on a story from July
                level, reason = 3, f'{len(tiers[4])} outlets report a strike, but only Google gives the date, so this stays at L3'
                break
            if len(tiers[lv]) >= 2:
                level, reason = lv, f'{len(tiers[lv])} outlets'
                break
            if len(tiers[lv]) == 1 and level < 2:
                level, reason = 2, f'single-outlet L{lv} held at L2 (needs 2+ outlets)'
        if level == 0 and tiers[2]:
            level, reason = 2, f'{len(tiers[2])} outlet(s) with threat language'
        if level == 0 and sum(len(v) for v in tiers.values()) >= 3:
            level, reason = 1, 'actor-on-Iran coverage without threat or preparation language'
        evidence = []
        for lv in (4, 3, 2, 1):
            for outlet, title in tiers[lv].items():
                if len(evidence) < 5:
                    evidence.append({'level': lv, 'outlet': outlet, 'title': title})
        out[actor] = {'level': level, 'label': ESCALATION_LEVELS.get(level, {}).get('label', 'Baseline'),
                      'reason': reason, 'outlets_by_level': {lv: len(v) for lv, v in tiers.items()},
                      'evidence': evidence}
    return out


# ============================================
# SCORING — Proxy Activation is a weighted input
# ============================================
# ════════════════════════════════════════════════════════════════════════
# IRAN STRIKE WINDOW INTEGRATION (May 22 2026)
# ────────────────────────────────────────────────────────────────────────
# Reads the iran_strike_window:current cache (written by
# iran_strike_window_detector.py) and surfaces convergence state into:
#   1. _calculate_rhetoric_score as a modifier (capped, severity-scaled)
#   2. Cross-theater fingerprint for downstream consumers
#   3. result dict for frontend rendering
#
# Framing discipline: CONVERGENCE, not prediction. Severity contributes to
# score the same way diplomatic/regime modifiers do — additive, capped,
# never dominant.
# ════════════════════════════════════════════════════════════════════════

def _read_strike_window_state():
    """Read the latest strike window detector cache. Returns dict or None."""
    try:
        return _redis_get('iran_strike_window:current')
    except Exception as e:
        print(f"[Iran Rhetoric] Strike window read error: {str(e)[:100]}")
        return None


def _strike_window_score_modifier(sw_state):
    """Convert strike-window severity to a score modifier.

    Mirrors the diplomatic/regime modifier pattern: additive, capped,
    severity-scaled. Convergence indicators contribute to score the same
    way other dimensional signals do — they nudge it, they don't dominate it.

      critical = +12
      high     = +8
      elevated = +4
      normal/missing = 0
    """
    if not sw_state:
        return 0
    severity = (sw_state.get('severity') or 'normal').lower()
    return {'critical': 12, 'high': 8, 'elevated': 4, 'normal': 0}.get(severity, 0)


def _calculate_rhetoric_score(theatre_summary, proxy_activation_level,
                               actor_results, operation_true_promise_count,
                               regime_signals=None):
    """
    Weighted score with proxy activation as a direct input.

    v1.2 (May 7 2026) — adds optional regime_signals parameter. When 3+ regime
    signals fire at L3+, applies a capped +5 modifier reflecting that Iran is
    contributing to structural-system fragmentation (parallel financial
    infrastructure, OPEC realignment, arms trade realignment). The cap prevents
    rhetoric noise from inflating the score; only L3+ (Directive level) signals
    count toward the modifier.
    """
    irgc    = theatre_summary['irgc_direct_max']
    nuclear = theatre_summary['nuclear_max']
    domestic = theatre_summary['domestic_max']
    regional = theatre_summary['regional_max']
    proxy   = proxy_activation_level

    weighted = (
        irgc    * 3.0 +
        proxy   * 2.5 +   # ← Cross-theater Redis input
        nuclear * 2.0 +
        regional * 1.5 +
        domestic * 1.0
    )
    max_possible = 5 * (3.0 + 2.5 + 2.0 + 1.5 + 1.0)
    base = (weighted / max_possible) * 75

    # Coordination bonus
    if proxy >= 3:
        base += 15  # 3+ proxies simultaneously elevated
    elif proxy >= 2:
        base += 8

    # Command node bonus
    max_actor_level = max((ar['max_level'] for ar in actor_results.values()), default=0)
    if max_actor_level >= 4 and proxy >= 3:
        base += 10  # Iran at Operational + 3+ proxies = clear command signal

    # Operation True Promise bonus
    if operation_true_promise_count > 0:
        base += min(operation_true_promise_count * 3, 12)

    # ── v1.1: Diplomatic Track Modifier (active negotiations REDUCE pressure) ──
    diplomatic_level = theatre_summary.get('diplomatic_max', 0)
    diplomatic_modifier_map = {
        0: 0,    # Quiet
        1: -1,   # Background diplomatic mentions
        2: -3,   # Diplomatic push
        3: -6,   # Mediator activity (Pakistan/Oman/Russia shuttle)
        4: -10,  # Active negotiations / direct talks
        5: -15,  # Agreement reached / signed
    }
    base += diplomatic_modifier_map.get(diplomatic_level, 0)

    # ── v1.2 (May 7 2026): Regime Signal Modifier (capped +5) ──
    # When Iran is contributing to structural-system fragmentation
    # (gold-for-oil, yuan settlement, OPEC realignment, arms exports),
    # bump the score modestly. Capped so rhetoric noise can't dominate.
    if regime_signals:
        active_count = regime_signals.get('active_count', 0)
        # +1 per active dimension (L3+), capped at +5
        regime_modifier = min(active_count, 5)
        if regime_modifier > 0:
            base += regime_modifier
            print(f"[Iran Rhetoric] 🌐 Regime signal modifier: +{regime_modifier} "
                  f"({active_count} dimensions at L3+)")

    # ── v1.3 (May 22 2026): Strike Window Convergence Modifier ──
    # When the iran_strike_window_detector reports operational-window
    # convergence, contribute to score. Framing: convergence detected,
    # NOT prediction of action. Capped at +12 (critical severity).
    sw_state = _read_strike_window_state()
    sw_modifier = _strike_window_score_modifier(sw_state)
    if sw_modifier > 0:
        base += sw_modifier
        sev = (sw_state or {}).get('severity', 'unknown')
        n_signals = (sw_state or {}).get('active_signal_count', 0)
        print(f"[Iran Rhetoric] 🌙 Strike Window modifier: +{sw_modifier} "
              f"(severity: {sev}, {n_signals} signals active)")

    return max(0, min(100, int(base)))


def _detect_deescalation_context(articles, diplomatic_max_raw):
    """De-escalation maturity + contradiction analysis (v1.7.0 - Jun 18 2026).

    Reads the article pool for (a) implementation milestones (DELIVERED, not
    merely promised) and (b) contradictions of the all-fronts off-ramp.

    Score effect (the ONLY one): if 2+ articles match a contradiction trigger,
    the diplomatic depth used for the modifier is soft-capped one level lower
    (floor 0). Coco's rule: trust the keywords for depth, but a live, multi-source
    contradiction means the all-fronts off-ramp is less real than the text claims.

    Maturity is descriptive ONLY (drives BLUF/GPI prose, never the score):
      framework    - diplomatic signals present, MOU being negotiated (L2-4)
      signed       - signing-level diplomatic language present (L5)
      implementing - at least one DELIVERED milestone observed
    The deepest "war is structurally over" prose waits for 'implementing'.
    """
    # --- Contradictions: count DISTINCT articles matching any family ---
    contradiction_articles = 0
    family_hits = {fam: 0 for fam in DEESCALATION_CONTRADICTION_TRIGGERS}
    for article in articles:
        text = f"{article.get('title','')} {article.get('description','')}".lower()
        matched = False
        for fam, kws in DEESCALATION_CONTRADICTION_TRIGGERS.items():
            if any(kw in text for kw in kws):
                family_hits[fam] += 1
                matched = True
        if matched:
            contradiction_articles += 1
    contradiction_active = contradiction_articles >= 2   # 2+ article gate
    contradiction_flags = [fam for fam, n in family_hits.items() if n > 0]

    # --- Implementation milestones: which DELIVERED events appear ---
    milestones = []
    for fam, kws in IMPLEMENTATION_MILESTONE_TRIGGERS.items():
        for article in articles:
            text = f"{article.get('title','')} {article.get('description','')}".lower()
            if any(kw in text for kw in kws):
                milestones.append(fam)
                break

    # --- Maturity tag (descriptive only - never touches the score) ---
    if milestones:
        maturity = 'implementing'
    elif diplomatic_max_raw >= 5:
        maturity = 'signed'
    elif diplomatic_max_raw >= 2:
        maturity = 'framework'
    else:
        maturity = 'none'

    # --- Soft cap (the only score effect) ---
    diplomatic_max_effective = (
        max(0, diplomatic_max_raw - 1) if contradiction_active else diplomatic_max_raw
    )

    return {
        'contradiction_active':        contradiction_active,
        'contradiction_article_count': contradiction_articles,
        'contradiction_flags':         contradiction_flags,
        'contradiction_family_hits':   family_hits,
        'milestones':                  sorted(set(milestones)),
        'maturity':                    maturity,
        'diplomatic_max_raw':          diplomatic_max_raw,
        'diplomatic_max_effective':    diplomatic_max_effective,
    }


# ============================================
# CEASEFIRE PHASE + TRAJECTORY  (v1.8.0, Oct 31 2026)
# --------------------------------------------------------------------
# Two questions, and the page answers them in this order:
#   1. Does a US-Iran ceasefire hold? us_iran_state.py reads that from the news (Dec 27 2026).
#      The day count that stood here ("in effect since 8 Apr") was typed in, and it stayed on
#      the pages for months after that ceasefire ended in July.
#   2. Do the signs point to talks, or to a wider war? That is the weighing below.
#
# v1.8.0 answers in four LANES, each from the article pool, each counted:
#   RHETORIC     -- Iranian leadership/IRGC threat language (e.g. a "geographically
#                   unrestricted" response; "beyond the region")
#   PREPARATION  -- US/Israeli readiness reporting (strike options briefed,
#                   airlift into Israeli/Gulf bases, munitions and air defences
#                   moved in, plans "after the midterms") + the strike-window
#                   detector's severity
#   INCIDENTS    -- things that actually happened at sea or in the air
#                   (mines, tanker explosions/seizures, strikes)
#   DIPLOMACY    -- mediation actually moving (Qatar/Oman/Pakistan mediators,
#                   letters, offers of direct talks, extensions)
# plus the existing consolidation/breach weighing. Then a 7-day DIRECTION from
# a daily memory (rhetoric:iran:ceasefire_history): building / easing / steady
# / unread. A direction needs at least 3 prior days; until then it says
# unread rather than guessing.
#
# The text names patterns in the news. It gives no probability and no forecast.
# ============================================
CEASEFIRE_HISTORY_KEY = 'rhetoric:iran:ceasefire_history'
CEASEFIRE_HISTORY_TTL = 60 * 24 * 3600

CEASEFIRE_BREACH_TRIGGERS = [
    'ceasefire violated', 'ceasefire breach', 'ceasefire collapse', 'truce collapses',
    'truce breaks down', 'talks collapse', 'talks break down', 'negotiations collapse',
    'walks away from talks', 'deal collapses', 'mou collapse', 'deal in jeopardy',
    'iran resumes enrichment', 'resumes enrichment', 'snapback triggered', 'new snapback',
    'reimpose sanctions',
    'strikes resume', 'israel strikes iran', 'us strikes iran', 'war resumes', 'back to war',
    'iran retaliates', 'iran vows revenge', 'iran threatens retaliation',
    'iran attacks ship', 'iran seizes tanker', 'attack on shipping', 'tanker seized',
    'iran strikes vessel', 'cargo ship attacked', 'hormuz mining',
    'israel will not leave lebanon', 'israel strikes lebanon',
    'irgc threatens', 'iran threatens to resume',
    # v1.8.0 -- late-Oct breach drivers
    'tanker hit a mine', 'tanker struck a mine', 'hit a naval mine', 'mine explosion',
    'blockade enforcement', 'enforcing the blockade', 'strike options',
    'geographically unrestricted', 'after the midterms',
]
CEASEFIRE_CONSOLIDATION_TRIGGERS = [
    'ceasefire holds', 'truce holds', 'ceasefire extended', 'ceasefire extension',
    'talks progress', 'negotiations advance', 'diplomatic breakthrough', 'breakthrough in talks',
    'prisoner exchange', 'prisoner swap', 'hostage release',
    'sanctions relief', 'sanctions waiver', 'sanctions lifted', 'hormuz reopened',
    'reconstruction fund', 'funds released', 'frozen funds released',
    'withdrawal begins', 'forces withdrawn', 'israeli withdrawal', 'us withdrawal',
    'mou signed', 'framework signed', 'deal signed', 'iran us agreement', 'agreement reached',
    'de-escalation', 'off-ramp',
]

# ── v1.8.0 lanes ──────────────────────────────────────────────────────
# Each lane is a list of phrases. An article counts once per lane.
CEASEFIRE_LANES = {
    'rhetoric': [
        'geographically unrestricted', 'geographic boundaries', 'geographical boundaries',
        'beyond the region', 'far beyond the region', 'broader geographical',
        'engulf the region', 'open new fronts', 'new fronts against',
        'crushing response', 'crushing blow', 'devastating response', 'regret it',
        'target database', 'targets updated', 'all american bases', 'us bases in the region',
        'will not remain silent', 'iran warns us', 'iran warns israel', 'khamenei warns',
        'irgc warns', 'irgc threatens', 'iran threatens', 'supreme leader warns',
        'many more surprises',
    ],
    'preparation': [
        'options for renewed', 'military options', 'strike options', 'options briefed',
        'plans to attack iran', 'plans to strike iran', 'joint plans', 'strike plans',
        'after the midterms', 'after the midterm', 'cargo planes', 'airlift',
        'nevatim', 'ovda', 'munitions', 'air defenses', 'air defences', 'thaad',
        'patriot batteries', 'carrier strike group', 'bombers deployed', 'b-2',
        'troops moved', 'repositioned', 'prepare for possible action',
        'locked and loaded', 'pre-strike', 'centcom briefed',
    ],
    'incidents': [
        'naval mine', 'hit a mine', 'struck a mine', 'strikes mine', 'mines in the strait',
        'tanker explosion', 'tanker caught fire', 'tanker ablaze', 'supertanker',
        'tanker seized', 'vessel seized', 'ship attacked', 'drone attack', 'missile attack',
        'airstrike', 'air strike', 'strike on', 'shot down', 'intercepted',
    ],
    'diplomacy': [
        'qatari mediators', 'qatar mediation', 'qatari mediation', 'omani mediators',
        'oman mediation', 'pakistani mediation', 'munir', 'mediator', 'mediators',
        'vance letter', 'vance offered', 'direct talks', 'proposal to iran',
        'iran response to', 'talks in doha', 'talks in muscat', 'talks in islamabad',
        'ceasefire extended', 'back-channel', 'negotiations resume', 'talks resume',
        'envoy', 'seven conditions',
    ],
}

_CEASEFIRE_DISCLAIMER = ' This shows patterns in the news. It is not a forecast.'


# Preparation and incident vocabulary is generic ("munitions", "airstrike");
# the Iran pool also carries Lebanon/Yemen coverage. Those two lanes count an
# article only when it is about Iran, the Gulf or Hormuz.
_IRAN_CONTEXT = ('iran', 'tehran', 'irgc', 'hormuz', 'persian gulf', 'gulf of oman',
                 'khamenei', 'islamic republic')
_CONTEXT_LANES = ('preparation', 'incidents')


def _lane_counts(pool):
    out, examples = {}, {}
    for lane, kws in CEASEFIRE_LANES.items():
        n, ex = 0, []
        for title, full in pool:
            if lane in _CONTEXT_LANES and not any(c in full for c in _IRAN_CONTEXT):
                continue
            hit = next((kw for kw in kws if kw in full), None)
            if hit:
                n += 1
                if len(ex) < 2 and title:
                    ex.append(title[:140])
        out[lane], examples[lane] = n, ex
    return out, examples


def _ceasefire_direction(today_rec):
    """Store today's lane counts and compare with the previous 7 days.
    'building' = pressure toward breaking (breach up and/or diplomacy down);
    'easing'   = the reverse. Needs 3+ prior days; otherwise 'unread'.
    Never overwrites the history if it could not be read (a failed read is
    not day zero)."""
    # Dec 27 2026: an empty store and a failed read are two different things. The old test took
    # both for a failed read, so the history never started and the direction was never read.
    read_ok, hist = us_iran_state.redis_read(CEASEFIRE_HISTORY_KEY)
    hist = hist if isinstance(hist, list) else []
    today = today_rec['date']
    prior = [h for h in hist if isinstance(h, dict) and h.get('date') != today][-7:]

    direction, detail = 'unread', 'fewer than 3 days of history, so no direction yet'
    if len(prior) >= 3:
        def _pressure(h):
            ln = h.get('lanes') or {}
            return (h.get('breach', 0) + min(ln.get('rhetoric', 0), 4)
                    + min(ln.get('preparation', 0), 4) + min(ln.get('incidents', 0), 4)
                    - h.get('forward', 0) - min(ln.get('diplomacy', 0), 4))
        base = sum(_pressure(h) for h in prior) / float(len(prior))
        now_p = _pressure(today_rec)
        delta = round(now_p - base, 1)
        if delta >= 2:
            direction = 'building'
        elif delta <= -2:
            direction = 'easing'
        else:
            direction = 'steady'
        detail = 'net pressure %+.1f against the %d-day average' % (delta, len(prior))

    if read_ok:
        hist = [h for h in hist if isinstance(h, dict) and h.get('date') != today] + [today_rec]
        _redis_set(CEASEFIRE_HISTORY_KEY, hist[-30:], ttl=CEASEFIRE_HISTORY_TTL)
    else:
        direction, detail = 'unread', 'the history could not be read in this scan'
    return direction, detail


def _compute_ceasefire_trajectory(articles, deesc_ctx, escalation_level,
                                  regional_level, strike_severity, state=None):
    """Ceasefire PHASE (how it stands) + TRAJECTORY (which way it is moving).
    Always returns a dict; lean='quiet' when neither side carries signal."""
    pool = []
    for a in (articles or []):
        title = (a.get('title') or '')
        pool.append((title, (title + ' ' + (a.get('description') or '')).lower()))

    def _hits(triggers):
        return sum(1 for _t, full in pool if any(kw in full for kw in triggers))

    breach_hits = _hits(CEASEFIRE_BREACH_TRIGGERS)
    consol_hits = _hits(CEASEFIRE_CONSOLIDATION_TRIGGERS)
    lanes, lane_examples = _lane_counts(pool)

    maturity   = deesc_ctx.get('maturity', 'none')
    milestones = deesc_ctx.get('milestones', []) or []
    flags      = deesc_ctx.get('contradiction_flags', []) or []
    contra     = deesc_ctx.get('contradiction_active', False)
    MATURITY_WEIGHT = {'none': 0, 'framework': 1, 'signed': 2, 'implementing': 3}

    forward = MATURITY_WEIGHT.get(maturity, 0) + len(milestones) + min(consol_hits, 3)
    breach = len(flags) + min(breach_hits, 3)
    if contra:
        breach += 1
    if regional_level >= 4:                       # Hormuz/Gulf attack vocabulary
        breach += 1
    if strike_severity in ('high', 'critical'):   # acute pre-strike convergence
        breach += 2
    elif strike_severity == 'elevated':
        breach += 1
    if escalation_level >= 5:
        breach += 1
    # v1.8.0 -- preparation and incidents are breach-side evidence in their own
    # right (capped so one busy news day cannot swamp the read).
    if lanes.get('preparation', 0) >= 3:
        breach += 1
    if lanes.get('incidents', 0) >= 2:
        breach += 1
    # ...and mediation that is actually moving is forward-side evidence.
    if lanes.get('diplomacy', 0) >= 2:
        forward += 1

    net = forward - breach
    if forward == 0 and breach == 0 and not any(lanes.values()):
        lean = 'quiet'
    elif net >= 3:
        lean = 'consolidating'
    elif net >= 1:
        lean = 'holding'
    elif net <= -3:
        lean = 'breach_risk'
    elif net <= -1:
        lean = 'fraying'
    else:
        lean = 'strained' if (forward > 0 and breach > 0) else ('holding' if forward else 'fraying')

    state = state or us_iran_state.payload(None)
    today_rec = {'date': datetime.now(timezone.utc).strftime('%Y-%m-%d'),
                 'breach': breach, 'forward': forward, 'lanes': lanes, 'lean': lean}
    try:
        direction, direction_detail = _ceasefire_direction(today_rec)
    except Exception as _de:
        direction, direction_detail = 'unread', 'direction error: %s' % str(_de)[:80]

    def _n(k):
        c = lanes.get(k, 0)
        return '%d report%s' % (c, '' if c == 1 else 's')
    lane_bits = []
    if lanes.get('rhetoric'):
        lane_bits.append('threats from Iran (%s)' % _n('rhetoric'))
    if lanes.get('preparation'):
        lane_bits.append('US or Israeli preparation (%s)' % _n('preparation'))
    if lanes.get('incidents'):
        lane_bits.append('incidents at sea or in the air (%s)' % _n('incidents'))
    if lanes.get('diplomacy'):
        lane_bits.append('mediation (%s)' % _n('diplomacy'))
    dir_txt = {'building': 'Compared with the past week, the pressure is growing.',
               'easing': 'Compared with the past week, the pressure is lower.',
               'steady': 'The pressure is about the same as in the past week.',
               'unread': 'There is not enough history yet to compare with the past week.'}[direction]
    holds = us_iran_state.holds(state)
    danger = 'the end of the ceasefire' if holds else 'a wider war'
    calm = 'a stronger ceasefire' if holds else 'talks'
    weigh = {'consolidating': 'Signs of %s clearly outnumber signs of %s.' % (calm, danger),
             'holding':       'Signs of %s slightly outnumber signs of %s.' % (calm, danger),
             'strained':      'There are about as many signs of %s as of %s.' % (calm, danger),
             'fraying':       'Signs of %s slightly outnumber signs of %s.' % (danger, calm),
             'breach_risk':   'Signs of %s clearly outnumber signs of %s.' % (danger, calm),
             'quiet':         'This scan found no new signs in either direction.'}[lean]
    headline = us_iran_state.lean_words(lean, state)
    detail = ' '.join(x for x in (
        state.get('headline') or 'This scan could not read whether a US-Iran ceasefire holds.', state.get('text'), weigh,
        ('The signs in this scan: %s.' % ', '.join(lane_bits)) if lane_bits else '', dir_txt) if x)

    return {
        'lean':                  lean,
        'state':                 state.get('state'),
        'title':                 us_iran_state.question(state),
        'phase_since':           state.get('since'),        # set only while a ceasefire holds
        'phase_day':             state.get('day'),
        'direction':             direction,
        'direction_detail':      direction_detail,
        'lanes':                 lanes,
        'lane_examples':         lane_examples,
        'forward_signal':        forward,
        'breach_signal':         breach,
        'net':                   net,
        'maturity':              maturity,
        'breach_drivers':        flags,
        'consolidation_drivers': milestones,
        'headline':              headline,
        'detail':                detail + _CEASEFIRE_DISCLAIMER,
        'disclaimer':            _CEASEFIRE_DISCLAIMER.strip(),
    }


# ============================================
# MAIN SCAN
# ============================================
def run_iran_rhetoric_scan(days=3):
    """
    Full Iran command node scan.
    Reads proxy theater data from Redis as INPUT to scoring.
    """
    print(f"\n[Iran Rhetoric] ═══ Starting command node scan v1.0 (days={days}) ═══")
    start = datetime.now(timezone.utc)

    # ── Step 1: Read proxy activation BEFORE fetching articles ──
    print(f"[Iran Rhetoric] 🔗 Reading cross-theater proxy data...")
    proxy_activation_level, proxy_detail = _compute_proxy_activation_index()
    print(f"[Iran Rhetoric] 🔗 Proxy Activation Index: L{proxy_activation_level}")

    # ── Step 1b: Unity of Fronts — grievance convergence (وحدة الساحات) ──
    unity_level, unity_detail = _compute_unity_of_fronts()

    # ── Step 2: Fetch and classify articles ──
    articles = fetch_rhetoric_articles(days)
    try:                            # Dec 26 2026: year-end lists are not this week's news
        from look_back import drop_look_backs
        articles, _look_backs = drop_look_backs(articles)
        print('[Iran Rhetoric] Year-end lists left out: %d' % _look_backs)
    except Exception as e:
        print('[Iran Rhetoric] look back rule skipped: %s' % str(e)[:80])
    try:                            # Dec 27 2026: who said what, from the articles above
        import leader_voices
        leader_voices.run('iran', articles)
    except Exception as _lv_err:
        print(f"[Leader voices] iran skipped: {str(_lv_err)[:80]}")
    actor_results, theatre_summary = classify_articles(articles, proxy_activation_level)

    # Post archive (Dec 19 2026): keep a copy of flagged Telegram / Bluesky / Lemmy posts
    # shown as evidence on this tracker, before a channel deletes them.
    try:
        import post_archive
        post_archive.flag_from_actors(actor_results, 'iran', pool=articles)
    except Exception as _pa_err:
        print(f"[PostArchive] iran hook skipped: {str(_pa_err)[:80]}")

    # -- v1.9.0 (Nov 1 2026): inbound pressure on the two adversary buckets.
    # escalation_level / label / colour only; max_level (score, command-node
    # bonus, baselines) is deliberately left alone.
    try:
        inbound_pressure = _score_inbound_pressure(articles)
        for _actor_key, _bucket in (('israel', 'israel_iran'), ('us', 'us_iran')):
            _ip = inbound_pressure.get(_actor_key, {})
            _ar = actor_results.get(_bucket)
            if _ar is not None and _ip.get('level', 0) > _ar.get('escalation_level', 0):
                _ar['escalation_level'] = _ip['level']
                _ar['escalation_label'] = ESCALATION_LEVELS.get(_ip['level'], {}).get('label', 'Baseline')
                _ar['escalation_color'] = ESCALATION_LEVELS.get(_ip['level'], {}).get('color', '#6b7280')
                _ar['inbound_pressure'] = _ip
        print(f"[Iran Rhetoric] Inbound pressure: Israel L{inbound_pressure.get('israel', {}).get('level', 0)} "
              f"({inbound_pressure.get('israel', {}).get('reason', '')}), "
              f"US L{inbound_pressure.get('us', {}).get('level', 0)} ({inbound_pressure.get('us', {}).get('reason', '')})")
    except Exception as _e:
        inbound_pressure = {'error': f'{type(_e).__name__}: {str(_e)[:120]}'}
        print(f"[Iran Rhetoric] Inbound pressure scoring failed: {_e}")

    # -- v1.7.0 (Jun 18 2026): De-escalation maturity + contradiction soft-cap --
    # Trust the diplomatic keywords for depth (Coco's call); but if 2+ articles
    # carry a live contradiction of the all-fronts off-ramp (Israel won't leave
    # Lebanon / Syria urged against Hezbollah), soft-cap the depth one level.
    # Maturity (framework/signed/implementing) is descriptive only - it never
    # touches the score; it tells the analyst layer how real the off-ramp is.
    deesc_ctx = _detect_deescalation_context(articles, theatre_summary['diplomatic_max'])
    theatre_summary['diplomatic_max_raw']   = deesc_ctx['diplomatic_max_raw']
    theatre_summary['diplomatic_max']       = deesc_ctx['diplomatic_max_effective']
    theatre_summary['deescalation_context'] = deesc_ctx
    if deesc_ctx['contradiction_active']:
        print(f"[Iran Rhetoric] (cap) Contradiction soft-cap: diplomatic_max "
              f"{deesc_ctx['diplomatic_max_raw']} -> {deesc_ctx['diplomatic_max_effective']} "
              f"({deesc_ctx['contradiction_article_count']} articles, "
              f"flags={deesc_ctx['contradiction_flags']})")
    if deesc_ctx['maturity'] != 'none':
        print(f"[Iran Rhetoric] (maturity) {deesc_ctx['maturity']} "
              f"(milestones={deesc_ctx['milestones']})")

    # ── Step 3: Compute theatre levels ──
    max_irgc     = theatre_summary['irgc_direct_max']
    # ── RESOLVE THE RUMINT CAP (Sep 2026) ───────────────────────────────
    # Applied here, after the scan, because corroboration is a property of the
    # SOURCE SET for a level -- not of any single article. A level carried only
    # by social sources is capped below the GPI's nuclear threshold and
    # reported as RUMINT with its channels named; the same level with any wire
    # source, or with enough independent social sources, stands ungated.
    _nuc_prov = theatre_summary.get('_nuc_by_level', {}) or {}
    _rumint_notes, _capped_from = [], 0
    _max_allowed = 0
    for _lvl in sorted(_nuc_prov.keys()):
        _b = _nuc_prov[_lvl]
        _social, _hard = _b.get('social', set()), _b.get('hard', set())
        if _hard:
            _max_allowed = max(_max_allowed, _lvl)          # wire copy: ungated
            continue
        _anchored = any(_is_rumint_anchor(x) for x in _social)
        # An anchor source counts double toward corroboration: three anonymous
        # channels repeating each other is what a rumour cascade looks like
        # from outside, whereas one anchor plus two others is independent.
        _weight = len(_social) + (1 if _anchored else 0)
        if _weight >= RUMINT_CORROBORATION:
            _max_allowed = max(_max_allowed, _lvl)
            _rumint_notes.append(
                'L%d corroborated across %d social source(s)%s: %s'
                % (_lvl, len(_social), ' incl. anchor' if _anchored else '',
                   ', '.join(sorted(_social)[:4])))
        else:
            _allowed = min(_lvl, RUMINT_SOCIAL_CAP)
            _max_allowed = max(_max_allowed, _allowed)
            if _lvl > _allowed:
                _capped_from = max(_capped_from, _lvl)
                _rumint_notes.append(
                    'L%d claim held at L%d -- social sources only (%s), below the '
                    '%d-source corroboration bar. Counted, not asserted.'
                    % (_lvl, _allowed, ', '.join(sorted(_social)[:3]),
                       RUMINT_CORROBORATION))

    max_nuclear  = theatre_summary['nuclear_max']
    if _nuc_prov and max_nuclear > _max_allowed:
        print('[Iran Rhetoric] nuclear axis capped L%d -> L%d (RUMINT gate)'
              % (max_nuclear, _max_allowed))
        max_nuclear = _max_allowed
    theatre_summary['nuclear_rumint'] = {
        'notes': _rumint_notes[:4],
        'capped_from': _capped_from,
        'gate': '%d distinct social sources (anchor counts double)' % RUMINT_CORROBORATION,
    }
    max_nuclear_inbound = theatre_summary.get('nuclear_inbound_max', 0)
    max_domestic = theatre_summary['domestic_max']
    max_regional = theatre_summary['regional_max']

    otp_count = len(theatre_summary['operation_true_promise_signals'])

    # Dec 24 2026: the proxy index counts how many proxy theatres are
    # elevated, for any reason (Israeli strikes on Lebanon, Houthi fronts).
    # Coordination by Iran is assumed (Rachel's rule), but the theatres alone
    # carry Iran's OWN level to L4 at most; L5 needs the proxy groups
    # themselves acting: directive language, or 2+ of the proxy actors in
    # this tracker at L2+.
    proxy_directed, proxy_directed_reason = _proxy_direction_evidence(theatre_summary, actor_results)
    iran_coordination = _iran_coordination_state(proxy_detail, theatre_summary, actor_results)
    proxy_for_level = proxy_activation_level if proxy_directed else min(proxy_activation_level, 4)

    # Overall level = max of all vectors including proxy activation
    max_level = max(max_irgc, max_nuclear, max_domestic, max_regional, proxy_for_level)
    max_level = min(max_level, 5)

    # ── Regime Signals (May 7 2026) ──
    # Computed BEFORE _calculate_rhetoric_score so the score modifier
    # can reference active_count. Six sub-detection ladders for structural
    # shifts in the international system. Output feeds (a) score modifier,
    # (b) cross-theater fingerprint, (c) result dict for frontend.
    regime_signals = _score_iran_regime_signals(articles)

    # Dec 24 2026: Iran's place on China's wheel, from the articles above (hub_spokes.py, shared).
    try:
        import hub_spoke_countries
        hub_spoke_countries.run('china', 'iran', articles)
    except Exception as _hub_err:
        print(f"[Hub spokes] iran skipped: {str(_hub_err)[:80]}")
    if regime_signals.get('active_count', 0) > 0:
        active_dims = [d for d in
                       ['gold_for_oil', 'dedollarization', 'yuan_settlement',
                        'brics_alignment', 'opec_realignment', 'arms_export']
                       if regime_signals.get(d, 0) >= 3]
        print(f"[Iran Rhetoric] 🌐 Regime signals: {regime_signals['active_count']} active "
              f"({', '.join(active_dims)}) — max L{regime_signals['max']}")

    # Dec 31 2026: the strike watch reads this scan's own stories, so its result is never older than the
    # scan. Before, it ran only when a page asked for it, and this scan mostly found nothing.
    try:
        from iran_strike_window_detector import run_from_scan
        run_from_scan(articles)
    except Exception as _sw_err:
        print(f"[Iran Rhetoric] strike watch skipped: {str(_sw_err)[:100]}")

    rhetoric_score = _calculate_rhetoric_score(
        theatre_summary, proxy_activation_level, actor_results, otp_count,
        regime_signals=regime_signals
    )

    # ── v1.3 (May 22 2026): Read strike window state for result dict ──
    # Already factored into rhetoric_score via the modifier in
    # _calculate_rhetoric_score. Here we surface it for the frontend.
    strike_window_state = _read_strike_window_state() or {}
    if strike_window_state.get('severity') in ('elevated', 'high', 'critical'):
        print(f"[Iran Rhetoric] 🌙 Strike Window state: "
              f"severity={strike_window_state.get('severity')}, "
              f"composite={strike_window_state.get('composite_score')}, "
              f"signals={strike_window_state.get('active_signal_count', 0)}")

    # ── Ceasefire phase + trajectory (v1.8.0, Oct 31 2026; was the Jun 2026 60-day read) ──
    # ── Does a US-Iran ceasefire hold? (us_iran_state.py, Dec 27 2026) One answer for every page. ──
    try:
        try:
            import own_news                # Jan 1 2027: a few outlets' own feeds, for this answer only
            _own_links = own_news.stories()
        except Exception as _one:
            print(f"[Own News] skipped: {str(_one)[:80]}")
            _own_links = []
        us_iran = us_iran_state.state(articles + _own_links, us_iran_state.redis_read, _redis_set)
    except Exception as _use:
        print(f"[US-Iran State] error: {str(_use)[:120]}")
        us_iran = us_iran_state.payload(None)
    print(f"[US-Iran State] {us_iran['state']}: {us_iran['text'][:220]}")
    # Jan 1 2027: the strike watch can say that strikes have begun.
    try:
        from iran_strike_window_detector import mark_begun
        strike_window_state = mark_begun(us_iran_state.begun(us_iran)) or strike_window_state
    except Exception as _mb_err:
        print(f"[Iran Rhetoric] strike watch note skipped: {str(_mb_err)[:80]}")
    ceasefire_trajectory = _compute_ceasefire_trajectory(
        articles, deesc_ctx, max_level, max_regional,
        strike_window_state.get('severity'), us_iran)
    print(f"[Iran Rhetoric] (ceasefire) state {ceasefire_trajectory.get('state')}: "
          f"{ceasefire_trajectory['lean']}, {ceasefire_trajectory['direction']} "
          f"(forward={ceasefire_trajectory['forward_signal']}, "
          f"breach={ceasefire_trajectory['breach_signal']}, lanes={ceasefire_trajectory['lanes']})")

    # Theatre specificity
    all_specs = theatre_summary.get('all_specificity_scores', [])
    theatre_specificity = round(sum(all_specs) / len(all_specs), 1) if all_specs else 0

    scan_time = round((datetime.now(timezone.utc) - start).total_seconds(), 1)

    result = {
        'success': True,
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'scanned_at': datetime.now(timezone.utc).isoformat(),
        'days_analyzed': days,
        'total_articles': len(articles),
        'theatre': 'Iran',
        'is_command_node': True,

        # Theatre summary
        'theatre_score': rhetoric_score,
        'theatre_level': max_level,
        'theatre_escalation_level': max_level,
        'theatre_escalation_label': ESCALATION_LEVELS.get(max_level, {}).get('label', 'Baseline'),
        'theatre_escalation_color': ESCALATION_LEVELS.get(max_level, {}).get('color', '#6b7280'),
        'theatre_escalation_description': ESCALATION_LEVELS.get(max_level, {}).get('description', ''),

        # Vectors
        'irgc_direct_level':      max_irgc,
        'irgc_direct_label':      ESCALATION_LEVELS.get(max_irgc, {}).get('label', 'Baseline'),
        'proxy_activation_level': proxy_activation_level,
        'proxy_activation_label': ESCALATION_LEVELS.get(proxy_activation_level, {}).get('label', 'Baseline'),
        'proxy_activation_detail': proxy_detail,
        'proxy_directed':         proxy_directed,
        'proxy_directed_reason':  proxy_directed_reason,
        'proxy_actors_active':    proxy_directed,
        'iran_coordination':      iran_coordination,
        # ── Unity of Fronts vector (وحدة الساحات) — grievance convergence ──
        'unity_of_fronts_level':  unity_level,
        'unity_of_fronts_label':  ESCALATION_LEVELS.get(unity_level, {}).get('label', 'Baseline'),
        'unity_of_fronts_detail': unity_detail,
        'nuclear_level':          max_nuclear,
        'nuclear_label':          ESCALATION_LEVELS.get(max_nuclear, {}).get('label', 'Baseline'),
        'domestic_level':         max_domestic,
        'domestic_label':         ESCALATION_LEVELS.get(max_domestic, {}).get('label', 'Baseline'),
        'regional_level':         max_regional,
        'regional_label':         ESCALATION_LEVELS.get(max_regional, {}).get('label', 'Baseline'),
        'soft_power_level':       theatre_summary['soft_power_max'],
        'soft_power_label':       ESCALATION_LEVELS.get(theatre_summary['soft_power_max'], {}).get('label', 'Baseline'),

        # ── v1.1: Diplomatic Track (de-escalation signals) ──
        'ceasefire_level':           theatre_summary['diplomatic_max'],
        'ceasefire_label':           ESCALATION_LEVELS.get(theatre_summary['diplomatic_max'], {}).get('label', 'Baseline'),
        'diplomatic_track_active':   theatre_summary['diplomatic_max'] >= 2,
        'ceasefire_trajectory':      ceasefire_trajectory,
        'us_iran_state':             us_iran,
        'diplomatic_modifier':       {0:0, 1:-1, 2:-3, 3:-6, 4:-10, 5:-15}.get(theatre_summary['diplomatic_max'], 0),
        'diplomatic_label_detailed': {
            0: 'Quiet',
            1: 'Background Mentions',
            2: 'Diplomatic Push',
            3: 'Mediator Activity',
            4: 'Active Negotiations',
            5: 'Agreement Reached',
        }.get(theatre_summary['diplomatic_max'], 'Quiet'),

        # -- v1.7.0 (Jun 18 2026): De-escalation maturity + contradiction cap --
        # Surfaced for the strike-window suppressor, ME BLUF, and GPI prose.
        # ceasefire_level above is already the CAPPED (effective) depth; the raw
        # keyword depth is preserved here for transparency. Maturity is
        # descriptive (framework/signed/implementing); contradiction_* records
        # the live all-fronts contradiction that drove the soft cap.
        'diplomatic_max_raw':          deesc_ctx['diplomatic_max_raw'],
        'de_escalation_maturity':      deesc_ctx['maturity'],
        'implementation_milestones':   deesc_ctx['milestones'],
        'contradiction_active':        deesc_ctx['contradiction_active'],
        'contradiction_flags':         deesc_ctx['contradiction_flags'],
        'contradiction_article_count': deesc_ctx['contradiction_article_count'],

        # Special signals
        'operation_true_promise_count': otp_count,
        'operation_true_promise_signals': theatre_summary['operation_true_promise_signals'][:5],
        'proxy_directive_signals': theatre_summary['proxy_directive_signals'][:5],
        'proxy_break_signals': theatre_summary['proxy_break_signals'][:5],

        # v2.0 enriched
        'specificity_score': theatre_specificity,
        'delta': None,
        'silence_anomalies': [],
        'crosstheater_coordination': [],

        # ── Regime Signals (May 7 2026) ──
        # Per-dimension max levels for cross-theater fingerprint + GPI consumption.
        'regime_signals': regime_signals,
        'regime_signals_active_count': regime_signals.get('active_count', 0),
        'regime_signals_max_level':    regime_signals.get('max', 0),

        # Actors
        'actors': actor_results,
        # v1.9.0: Israel / US pressure ON Iran (also written into the two adversary buckets)
        'inbound_pressure': inbound_pressure,
        'scan_time_seconds': scan_time,
        'version': '1.10.0-iran-command-node',
    }

    # Dec 23 2026: the shared level rule (level_gate.py) has the last word on
    # the theatre level, before anything is cached or written for other
    # trackers: volume reaches L2; L3 needs changing rhetoric or converging
    # threads; L4+ needs two kinds of support. The raw level stays in
    # result['level_gate'].
    # Dec 24 2026 (Rachel: "Build the fixes"): US and Israeli pressure ON Iran
    # counts toward Iran's level. When either reads L4+ from 3 or more
    # different outlets, the gate gets one confirmed-by-several-outlets
    # support. It never sets the level by itself; it only lets a reading the
    # threads already support stand at L4.
    try:
        _op = {}
        for _who in ('us', 'israel'):
            _ip = (inbound_pressure or {}).get(_who) or {}
            _obl = _ip.get('outlets_by_level') or {}
            # outlets_by_level uses int keys in the live result (str only after JSON)
            _n4 = sum(int(_obl.get(_k, _obl.get(str(_k), 0)) or 0) for _k in (4, 5))
            if int(_ip.get('level') or 0) >= 4 and _n4 >= 3:
                _op[_who] = {'level': int(_ip.get('level') or 0), 'outlets_at_l4_plus': _n4}
        if _op:
            result['outside_pressure'] = {'evidence': 'corroborated', 'by': _op,
                                          'note': 'US/Israeli pressure on Iran at L4+ from 3+ outlets'}
    except Exception as _op_err:
        print(f"[Iran Rhetoric] outside-pressure check skipped: {str(_op_err)[:80]}")

    try:
        result['top_headlines'] = lead_stories(theatre_summary.get('_leads'), us_iran)
        if result['top_headlines']:
            _tl = result['top_headlines'][0]
            print(f"[Iran Rhetoric] Strongest story: L{_tl['level']} {_tl['title'][:110]} ({_tl['source'][:40]})")
    except Exception as _tl_err:
        print(f"[Iran Rhetoric] strongest story skipped: {str(_tl_err)[:80]}")

    try:
        import level_gate
        # Large US or Israeli operations on Iranian soil, on two outlets, put Iran at L5 (us_iran_state.py).
        result = level_gate.apply(result, 'iran', ladder=ESCALATION_LEVELS, articles=articles, **us_iran_state.floor('iran', us_iran))
        max_level = result.get('theatre_escalation_level', max_level)
    except Exception as _lg_err:
        print(f"[Iran Rhetoric] level gate skipped: {str(_lg_err)[:80]}")
    # Dec 28 2026, the site owner's rule: a country at war rests at L3. L4 and L5 keep their own
    # rules. L2 needs a peace between the two sides and then 30 quiet days (war_floor.py).
    try:
        import war_floor
        import l4_memory
        _own_rule = (IRGC_DIRECT_TRIGGERS, NUCLEAR_INBOUND_TRIGGERS, REGIONAL_TRIGGERS)
        result = war_floor.hold(result, 'iran', articles, _redis_get, _redis_set, ladder=ESCALATION_LEVELS,
                                # Jan 1 2027: a confirmed L4 stays for 48 hours through a scan that lost it (l4_memory.py)
                                reads=l4_memory.phrases(*_own_rule), rule=_own_rule + (us_iran_state,))
        max_level = result.get('theatre_escalation_level', max_level)
    except Exception as _wf_err:
        print(f"[War Floor] iran skipped: {str(_wf_err)[:80]}")

    # Save initial cache
    _redis_set(RHETORIC_CACHE_KEY, result)
    _redis_set(RHETORIC_CACHE_KEY_LEGACY, result)

    # History snapshot
    try:
        snapshot = json.dumps({
            'ts':         datetime.now(timezone.utc).isoformat(),
            'score':      rhetoric_score,
            'level':      max_level,
            'label':      ESCALATION_LEVELS.get(max_level, {}).get('label', 'Baseline'),
            'irgc':       max_irgc,
            'proxy':      proxy_activation_level,
            'nuclear':    max_nuclear,
            # Kept alongside so a consumer can see both directions. The GPI's
            # nuclear-signaling narrative must read `nuclear` only.
            'nuclear_inbound':         max_nuclear_inbound,
            'nuclear_rumint':          theatre_summary.get('nuclear_rumint', {}),
            'nuclear_inbound_trigger': theatre_summary.get('nuclear_inbound_trigger', ''),
            'regional':   max_regional,
            'domestic':   max_domestic,
            'otp_count':  otp_count,
            'specificity': theatre_specificity,
        })
        if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
            enc = urllib.parse.quote(snapshot, safe='')
            requests.post(
                f"{UPSTASH_REDIS_URL}/lpush/{HISTORY_KEY}/{enc}",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                timeout=5
            )
            requests.post(
                f"{UPSTASH_REDIS_URL}/ltrim/{HISTORY_KEY}/0/119",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                timeout=5
            )
            print(f"[Iran Rhetoric] 📈 History snapshot saved")
    except Exception as e:
        print(f"[Iran Rhetoric] History error (non-fatal): {e}")

    # Baselines + silence anomalies
    baselines = _update_actor_baselines(actor_results)
    result['silence_anomalies'] = _detect_silence_anomalies(actor_results, baselines)

    # Delta
    result['delta'] = _compute_delta()

    # ── v1.3 (May 22 2026): Surface strike window state for frontend ──
    if strike_window_state and strike_window_state.get('severity') in ('elevated', 'high', 'critical'):
        result['strike_window'] = {
            'severity':              strike_window_state.get('severity'),
            'label':                 strike_window_state.get('label'),       # "Strikes have begun", or None
            'begun':                 strike_window_state.get('begun'),
            'composite_score':       strike_window_state.get('composite_score', 0),
            'active_signal_count':   strike_window_state.get('active_signal_count', 0),
            'active_signals':        strike_window_state.get('active_signals', []),
            'active_multipliers':    strike_window_state.get('active_multipliers', []),
            'rationale':             strike_window_state.get('rationale', ''),
            'disclaimer':            strike_window_state.get('disclaimer', ''),
            'timestamp':             strike_window_state.get('timestamp', ''),
        }
    else:
        result['strike_window'] = None

    # Dec 27 2026: one shared Hormuz answer, for every country that buys oil through it.
    try:
        import hormuz_signal
        result['hormuz'] = hormuz_signal.read(articles)
        print(f"[Iran Rhetoric] Hormuz signal: {'ON' if result['hormuz']['active'] else 'off'} ({', '.join(result['hormuz']['why']) or 'nothing over the bar'})")
    except Exception as e:
        print(f"[Iran Rhetoric] Hormuz signal skipped: {str(e)[:80]}")
    # Dec 28 2026: what this week's headlines say about the strait, for the Iran page's card. Same articles, no new search.
    try:
        import hormuz_page
        _kept = hormuz_page.save_reports(articles, result.get('hormuz'))['reports']
        print(f"[Iran Rhetoric] Hormuz reports kept for the page: {len(_kept)}")
    except Exception as e:
        print(f"[Iran Rhetoric] Hormuz reports skipped: {str(e)[:80]}")

    # Write command node fingerprint THEN detect coordination
    _write_crosstheater_signal(result)
    _write_us_iran_spoke(result, articles)
    result['crosstheater_coordination'] = _detect_crosstheater_coordination(
        proxy_activation_level, proxy_detail, result.get('iran_coordination')
    )

    # ── Commodity pressure (Phase 2B) ──
    # Read from shared commodity_tracker_cache Redis key. Inject into
    # scan_data BEFORE interpreter + build_top_signals so they can
    # emit canonical commodity_pressure / dual_chokepoint / nuclear_signaling
    # signals derived from oil/gas/uranium/gold/wheat exposure.
    try:
        commodity_data = _read_iran_commodity_pressure()
        if commodity_data:
            result['commodity_pressure'] = commodity_data
            n_summaries = len(commodity_data.get('commodity_summaries', []))
            iran_alert  = commodity_data.get('alert_level', 'normal')
            print(f"[Iran Rhetoric] 🌾 Commodity pressure: alert={iran_alert}, {n_summaries} exposures")
        else:
            print(f"[Iran Rhetoric] ℹ️ Commodity pressure: no data (cache cold or Iran not in bundle yet)")
    except Exception as e:
        print(f"[Iran Rhetoric] ⚠️ Commodity read error (non-fatal): {str(e)[:120]}")

    # Signal interpretation — So What, Red Lines, Historical Patterns
    if INTERPRETER_AVAILABLE:
        try:
            result['interpretation'] = iran_interpret_signals(result)
            best = result['interpretation']['historical_matches']
            best_pct = best[0]['similarity'] if best else 'none'
            print(f"[Iran Rhetoric] ✅ Interpreter: {result['interpretation']['red_lines']['breached_count']} red lines breached, best match: {best_pct}%")
        except Exception as e:
            print(f"[Iran Rhetoric] ⚠️ Interpreter error (non-fatal): {e}")

    # Canonical top_signals[] for ME regional BLUF + GPI consumption
    if iran_build_top_signals:
        try:
            result['top_signals'] = iran_build_top_signals(result)
            print(f"[Iran Rhetoric] ✅ Built {len(result['top_signals'])} top_signals for BLUF/GPI")
        except Exception as e:
            print(f"[Iran Rhetoric] ⚠️ build_top_signals error: {str(e)[:120]}")
            result['top_signals'] = []
    else:
        result['top_signals'] = []

    # Re-save with all enriched fields
    _redis_set(RHETORIC_CACHE_KEY, result)
    _redis_set(RHETORIC_CACHE_KEY_LEGACY, result)

    print(f"[Iran Rhetoric] ✅ Command node scan complete in {scan_time}s")
    print(f"[Iran Rhetoric]    Level: {result['theatre_escalation_label']} ({max_level})")
    print(f"[Iran Rhetoric]    Score: {rhetoric_score}/100")
    print(f"[Iran Rhetoric]    IRGC Direct: L{max_irgc} | Proxy Activation: L{proxy_activation_level}")
    print(f"[Iran Rhetoric]    Nuclear: L{max_nuclear} | Regional: L{max_regional}")
    print(f"[Iran Rhetoric]    Operation True Promise signals: {otp_count}")
    print(f"[Iran Rhetoric]    Specificity: {theatre_specificity}/10")
    return result


def _bg_scan():
    global _rhetoric_running
    try:
        run_iran_rhetoric_scan()
    except Exception as e:
        print(f"[Iran Rhetoric] Background scan error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        with _rhetoric_lock:
            _rhetoric_running = False


# ============================================
# ROUTE REGISTRATION
# ============================================
def register_iran_rhetoric_routes(app):

    # Periodic scan thread
    def _periodic_scan():
        time.sleep(90)  # Stagger startup
        # Oct 18 2026 -- one instance runs this (instance_lock v1.1.0 leader;
        # the other Render instance serves pages and stands by).
        try:
            from instance_lock import my_turn as _my_turn
        except ImportError:
            _my_turn = lambda job: True   # no lock module: run (fail-open)
        while True:
            if not _my_turn('iran_rhetoric_scan'):
                continue
            print("[Iran Rhetoric] Starting scan...")
            _bg_scan()
            print(f"[Iran Rhetoric] Sleeping {SCAN_INTERVAL_HOURS}h until next scan...")
            time.sleep(SCAN_INTERVAL_HOURS * 3600)

    thread = threading.Thread(target=_periodic_scan, daemon=True)
    thread.start()
    print(f"[Iran Rhetoric] ✅ Periodic scan thread started ({SCAN_INTERVAL_HOURS}h cycle)")

    @app.route('/api/rhetoric/iran', methods=['GET'])
    def iran_rhetoric():
        force = request.args.get('force', '').lower() in ('true', '1', 'yes')
        if force:
            print("[Iran Rhetoric] Force refresh requested — running with 25s gateway-safe timeout")
            # Iran scans take ~6 minutes; Render's gateway times out at 30s.
            # Run scan in background thread with 25s ceiling. If it finishes in time,
            # return fresh data. Otherwise return last cached response with a flag
            # indicating a fresh scan is in progress — Render won't 502.
            executor = ThreadPoolExecutor(max_workers=1)
            future = executor.submit(run_iran_rhetoric_scan)
            executor.shutdown(wait=False)  # Let scan continue in background after timeout
            try:
                result = future.result(timeout=25)
                return jsonify(result)
            except FuturesTimeoutError:
                print("[Iran Rhetoric] Force scan exceeded 25s — returning cached + scan_triggered flag")
                cached = _redis_get(RHETORIC_CACHE_KEY) or _redis_get(RHETORIC_CACHE_KEY_LEGACY)
                if cached:
                    cached['cached'] = True
                    cached['scan_triggered'] = True
                    cached['scan_status'] = 'in_progress'
                    cached['message'] = 'Fresh scan in progress (background). Cached data shown — refresh in 3-5 min for updated regime signals.'
                    return jsonify(cached)
                return jsonify({
                    'success': False,
                    'awaiting_scan': True,
                    'scan_triggered': True,
                    'message': 'Fresh scan triggered, no cached data available yet. Check back in 3-5 min.',
                }), 503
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
                t = threading.Thread(target=_bg_scan, daemon=True)
                t.start()

        return jsonify({
            'success': True,
            'awaiting_scan': True,
            'theatre': 'Iran',
            'is_command_node': True,
            'theatre_score': 0,
            'theatre_escalation_level': 0,
            'theatre_escalation_label': 'Scanning...',
            'theatre_escalation_color': '#6b7280',
            'actors': {},
            'message': 'First scan in progress — check back in 3-4 minutes',
            'version': '1.10.0-iran-command-node',
        })

    @app.route('/api/rhetoric/iran/us-state', methods=['GET'])
    def us_iran_state_route():
        """Does a US-Iran ceasefire hold? One answer for every page (us_iran_state.py)."""
        out = jsonify(us_iran_state.current())
        out.headers['Cache-Control'] = 'public, max-age=300'
        return out

    @app.route('/api/rhetoric/iran/summary', methods=['GET'])
    def iran_rhetoric_summary():
        """Lightweight summary — includes all v2.0 fields + Iran-specific signals."""
        cached = _redis_get(RHETORIC_CACHE_KEY) or _redis_get(RHETORIC_CACHE_KEY_LEGACY)
        if cached:
            return jsonify({
                'success': True,
                'is_command_node': True,
                # Core
                'theatre_score':            cached.get('theatre_score', 0),
                'theatre_level':            cached.get('theatre_level', 0),
                'theatre_escalation_level': cached.get('theatre_escalation_level', 0),
                'theatre_escalation_label': cached.get('theatre_escalation_label', 'Baseline'),
                'theatre_escalation_color': cached.get('theatre_escalation_color', '#6b7280'),
                'theatre_label':            cached.get('theatre_escalation_label', 'Baseline'),
                'theatre_color':            cached.get('theatre_escalation_color', '#6b7280'),
                # Vectors
                'irgc_direct_level':      cached.get('irgc_direct_level', 0),
                'irgc_direct_label':      cached.get('irgc_direct_label', 'Baseline'),
                'proxy_activation_level': cached.get('proxy_activation_level', 0),
                'proxy_activation_label': cached.get('proxy_activation_label', 'Baseline'),
                'proxy_activation_detail': cached.get('proxy_activation_detail', {}),
                'nuclear_level':          cached.get('nuclear_level', 0),
                'nuclear_label':          cached.get('nuclear_label', 'Baseline'),
                'domestic_level':         cached.get('domestic_level', 0),
                'domestic_label':         cached.get('domestic_label', 'Baseline'),
                'regional_level':         cached.get('regional_level', 0),
                'regional_label':         cached.get('regional_label', 'Baseline'),
                # ── v1.1: Diplomatic Track ──
                'ceasefire_level':           cached.get('ceasefire_level', 0),
                'ceasefire_label':           cached.get('ceasefire_label', 'Baseline'),
                'diplomatic_track_active':   cached.get('diplomatic_track_active', False),
                'diplomatic_modifier':       cached.get('diplomatic_modifier', 0),
                'diplomatic_label_detailed': cached.get('diplomatic_label_detailed', 'Quiet'),
                # Iran-specific
                'operation_true_promise_count':   cached.get('operation_true_promise_count', 0),
                'operation_true_promise_signals': cached.get('operation_true_promise_signals', [])[:3],
                'proxy_directive_signals':        cached.get('proxy_directive_signals', [])[:3],
                # v2.0
                'specificity_score':  cached.get('specificity_score', 0),
                'delta':              cached.get('delta'),
                'silence_anomalies':  cached.get('silence_anomalies', []),
                'total_articles':     cached.get('total_articles', 0),
                # ── v1.3 (May 22 2026): Strike Window convergence — surface to summary ──
                'strike_window':      cached.get('strike_window'),
                'timestamp':  cached.get('timestamp'),
                'scanned_at': cached.get('scanned_at', cached.get('timestamp', '')),
                'cached': True,
            })
        return jsonify({
            'success': False,
            'message': 'No cached data yet — scan in progress',
            'awaiting_scan': True,
            'is_command_node': True,
        })

    @app.route('/api/rhetoric/iran/history', methods=['GET'])
    def iran_rhetoric_history():
        try:
            limit = int(request.args.get('limit', 120))
            limit = max(1, min(limit, 120))
            entries = []
            if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
                resp = requests.get(
                    f"{UPSTASH_REDIS_URL}/lrange/{HISTORY_KEY}/0/{limit - 1}",
                    headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                    timeout=5
                )
                raw = resp.json().get('result', [])
                for item in raw:
                    try:
                        entries.append(json.loads(item))
                    except Exception:
                        pass
            entries.reverse()
            return jsonify({
                'success': True,
                'theatre': 'Iran',
                'is_command_node': True,
                'history_key': HISTORY_KEY,
                'count': len(entries),
                'entries': entries,
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    print("[Iran Rhetoric] ✅ Command node routes registered: "
          "/api/rhetoric/iran, /api/rhetoric/iran/summary, /api/rhetoric/iran/history")
