"""
Syria Rhetoric Tracker — Asifah Analytics
v2.0.0 — April 4, 2026

Upgraded to Yemen/Lebanon/Iraq gold standard:
  - Multi-actor matching (was single first-match)
  - Delta calculation vs prior scan history
  - Specificity scoring (0-10)
  - Actor baselines (Redis EMA)
  - Silence anomaly detection (Redis-backed)
  - Cross-theater coordination fingerprints (shared key)
  - Reporting actor downgrade (iran_proxies capped when reporting context)
  - Hezbollah cross-pollination coordination signal
  - Israel-Hezbollah-Syria nexus tracking

Actors monitored:
- HTS (Hay'at Tahrir al-Sham) — governing authority, Idlib/Damascus
- SDF (Syrian Democratic Forces) — Kurdish-led, northeast Syria
- SNA (Syrian National Army) — Turkish-backed, northern Syria
- Israel — active airstrikes southern Syria, Golan proximity
- ISIS — desert resurgence signals, Badia/Deir ez-Zor
- Iran Proxies — degraded but persistent, Deir ez-Zor corridor
- Turkey — diplomatic + military pressure on SDF/Rojava

Special monitoring:
- Druze / Suwayda — independent community signals + Israel coordination
- Hezbollah (Lebanon) cross-pollination — Israel strikes Syria while
  Hezbollah rhetoric spikes = coordinated pressure signal

Three threat vectors:
1. FACTIONAL CONFLICT — HTS vs SNA vs SDF territorial friction
2. ISRAELI STRIKE ACTIVITY — southern Syria, Golan, Hezbollah arms
3. ISIS RESURGENCE — Badia desert attack signals, sleeper cells

CHANGELOG:
  v2.1.0 (2026-12-26):
    - Six flashpoints (syria_flashpoints.py): Suwayda, Israel in the south, ISIS, Turkey,
      the Kurds, and Syrian forces on the Lebanon border. Read from this week's articles
      (7 days; the older vectors still read 3 days).
    - Eight searches that repeated others now look for the flashpoints. The number of
      searches is the same.
  v2.0.0 (2026-03-21):
    - Multi-actor matching
    - Delta, specificity, baselines, silence anomalies, cross-theater
    - Reporting downgrade (iran_proxies)
    - Hezbollah cross-pollination signal
    - Unified Redis key pattern (rhetoric:syria:latest)
    - Summary endpoint v2.0 fields
  v1.0.0 (2026-03): Initial Syria rhetoric tracker

Registers on ME backend (asifah-backend.onrender.com)
Endpoints: GET /api/rhetoric/syria
           GET /api/rhetoric/syria/summary
           GET /api/rhetoric/syria/history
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

# ── Shared trajectory reader (v1.0.0, Jul 25 2026) ────────────────────
# Byte-identical across ALL backends. Answers the directional question the
# wheel panel could not: is this hub GAINING or LOSING ground here?
try:
    from trajectory_reader import read_multi_hub as _read_multi_hub
    _TRAJECTORY_AVAILABLE = True
except ImportError:
    _TRAJECTORY_AVAILABLE = False
    print("[Syria Rhetoric] trajectory_reader not available -- no directional read")
import xml.etree.ElementTree as ET
import urllib.parse
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from flask import jsonify, request
import evidence_rules as _ER   # Dec 24 2026: fresh, whole words, two outlets (shared rules)
import peace_mission as _PM    # Dec 24 2026: a peace / verifier mission is not escalation
import syria_flashpoints       # Dec 26 2026: the six flashpoints, read from the same articles

# ============================================
# CONFIG
# ============================================
UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')

try:
    from telegram_signals import fetch_telegram_signals_syria
    TELEGRAM_AVAILABLE = True
    print("[Syria Rhetoric] ✅ Telegram signals available")
except ImportError:
    TELEGRAM_AVAILABLE = False
    print("[Syria Rhetoric] ⚠️ Telegram signals not available — RSS only")

# Signal interpreter -- So What, Red Lines, Historical Patterns
try:
    from syria_signal_interpreter import (
        interpret_signals as syria_interpret_signals,
        build_top_signals as syria_build_top_signals,
    )
    INTERPRETER_AVAILABLE = True
    print("[Syria Rhetoric] Signal interpreter loaded (incl. build_top_signals v2.0)")
except ImportError as e:
    INTERPRETER_AVAILABLE = False
    syria_build_top_signals = None
    print(f"[Syria Rhetoric] Warning: Signal interpreter not available: {e}")

RHETORIC_CACHE_KEY        = 'rhetoric:syria:latest'      # v2.0 unified key
RHETORIC_CACHE_KEY_LEGACY = 'syria_rhetoric_cache'        # backward compat
HISTORY_KEY               = 'rhetoric:syria:history'
BASELINE_KEY              = 'rhetoric_baseline:syria'
CROSSTHEATER_KEY          = 'rhetoric:crosstheater:fingerprints'  # shared


# ============================================================
# CANONICAL SPOKE FINGERPRINT (Rim Emission Pass -- Jul 2026)
# node_class = ruptured_node: post-Assad, Russia's Syria corridor (Tartus /
# Khmeimim) is severed-to-uncertain -- the wheel reads a phantom limb, not a
# live spoke. PLUS the convergence slice: Syria is the square where THREE
# hubs (Turkey / Iran / Russia) press simultaneously -- the triple-meddle
# read the Regional BLUFs and GPI should surface. Hub-agnostic key: the
# Russia wheel reads it today; Turkey/Iran wheels read the SAME key later.
# ============================================================

def _write_canonical_spoke_fingerprint(result):
    actors = result.get('actors') or {}
    def _alvl(aid):
        a = actors.get(aid) or {}
        return a.get('escalation_level', a.get('level', 0))
    tk, ir = _alvl('sna'), _alvl('iran_proxies')
    ru = max(_alvl('russia'), _alvl('russia_syria'))   # absence-honest 0 if no Russia actor
    il = _alvl('israel')
    hubs = {'turkey': tk, 'iran': ir, 'russia': ru}
    active = [h for h, l in hubs.items() if l >= 2]
    _tj = (result.get('trajectories') or {})
    fingerprint = {
        'ts':          datetime.now(timezone.utc).isoformat(),
        'country':     'syria',
        'node_class':  'ruptured_node',
        'level':       result.get('theatre_level', 0),
        'score':       result.get('theatre_score', result.get('rhetoric_score', 0)),
        'rupture': {
            'corridor_status': 'severed_uncertain',   # Tartus/Khmeimim post-Assad
            'russia_level':    ru,
        },
        'convergence': {
            'turkey_level': tk, 'iran_level': ir, 'russia_level': ru,
            'israel_level': il,
            'hubs_active':  active,
            'triple_meddle': len(active) == 3,
        },
        # ── Per-hub spoke blocks WITH DIRECTION (Jul 25 2026) ──
        # Named `{hub}_spoke` because spoke_wheel_reader._extract_hub_detail
        # already resolves that pattern -- no reader change needed.
        'russia_spoke': {'level': ru,
                         'trajectory': _tj.get('russia', {}).get('direction', 'holding'),
                         'confidence': _tj.get('russia', {}).get('confidence', 'no_evidence'),
                         'note': 'Post-Assad: Tartus/Khmeimim status is the read'},
        'turkey_spoke': {'level': tk,
                         'trajectory': _tj.get('turkey', {}).get('direction', 'holding'),
                         'confidence': _tj.get('turkey', {}).get('confidence', 'no_evidence')},
        'iran_spoke':   {'level': ir,
                         'trajectory': _tj.get('iran', {}).get('direction', 'holding'),
                         'confidence': _tj.get('iran', {}).get('confidence', 'no_evidence'),
                         'note': 'Land-bridge status drives this'},
        'israel_spoke': {'level': il,
                         'trajectory': _tj.get('israel', {}).get('direction', 'holding'),
                         'confidence': _tj.get('israel', {}).get('confidence', 'no_evidence')},
        'trajectories': _tj,
        'contested_theatre': _tj.get('_contested', {}),
    }
    try:
        _redis_set('crosstheater:syria:fingerprint', fingerprint)
        print('[Syria Rhetoric] Canonical spoke fingerprint written (crosstheater:syria:fingerprint)')
    except Exception as e:
        print(f'[Syria Rhetoric] Canonical fingerprint write failed: {e}')

RHETORIC_CACHE_TTL = 13 * 3600  # 13h -- covers 12h scan cycle + 1h buffer

_rhetoric_running = False
_rhetoric_lock    = threading.Lock()


# ============================================
# ESCALATION LEVELS
# ============================================
ESCALATION_LEVELS = {
    0: {'label': 'Baseline',       'color': '#6b7280', 'description': 'No significant signals'},
    1: {'label': 'Rhetoric',       'color': '#3b82f6', 'description': 'Standard factional statements'},
    2: {'label': 'Tension',        'color': '#f59e0b', 'description': 'Warnings, territorial disputes'},
    3: {'label': 'Confrontation',  'color': '#f97316', 'description': 'Direct threats, troop movements'},
    4: {'label': 'Incident',       'color': '#ef4444', 'description': 'Clashes confirmed, strikes reported'},
    5: {'label': 'Active Conflict','color': '#991b1b', 'description': 'Ongoing operations, multiple fronts'},
}


# ============================================
# ACTORS
# ============================================
ACTORS = {
    'hts': {
        'name': 'HTS / Interim Government',
        'flag': '🇸🇾',
        'icon': '🏛️',
        'color': '#16a34a',
        'role': 'Governing Authority',
        'description': 'Hay\'at Tahrir al-Sham — de facto governing authority post-Assad',
        'spokespersons': [
            'ahmed al-sharaa', 'abu mohammad al-jolani', 'al-jolani',
            'hts spokesperson', 'syrian salvation government',
            'hayat tahrir al-sham', 'ministry of interior syria',
            'syrian interim government', 'hts statement',
            'أحمد الشرع', 'هيئة تحرير الشام', 'حكومة الإنقاذ السورية',
        ],
        'keywords': [
            'hts', 'hayat tahrir al-sham', 'hay\'at tahrir', 'jolani', 'al-jolani',
            'ahmed al-sharaa', 'syrian interim government', 'syrian salvation government',
            'hts government', 'hts forces', 'hts fighters', 'hts controls',
            'hts security', 'hts administration', 'hts statement',
            'idlib', 'aleppo government', 'damascus new government',
            'new syrian government', 'post-assad syria', 'transitional syria',
            'هيئة تحرير الشام', 'أبو محمد الجولاني', 'أحمد الشرع',
            'حكومة الإنقاذ', 'إدلب', 'الحكومة السورية الجديدة',
        ],
        'baseline_statements_per_week': 10,
    },
    'sdf': {
        'name': 'SDF / AANES',
        'flag': '🟡',
        'icon': '⭐',
        'color': '#f59e0b',
        'role': 'Kurdish-led Forces',
        'description': 'Syrian Democratic Forces — Kurdish-led, US-backed, NE Syria',
        'spokespersons': [
            'mazloum abdi', 'mazloum kobani', 'sdf commander',
            'sdf spokesperson', 'sdf statement',
            'autonomous administration of north and east syria', 'aanes',
            'ypg', 'ypj', 'qsd',
            'مظلوم عبدي', 'قوات سوريا الديمقراطية', 'الإدارة الذاتية',
        ],
        'keywords': [
            'sdf', 'syrian democratic forces', 'kurdish forces syria',
            'ypg', 'ypj', 'qsd', 'mazloum abdi', 'mazloum kobani',
            'aanes', 'autonomous administration', 'rojava',
            'northeast syria', 'kobane', 'qamishli', 'hasakah',
            'deir ez-zor sdf', 'manbij sdf', 'raqqa sdf',
            'sdf hts agreement', 'sdf integration', 'sdf ceasefire',
            'us-backed kurds', 'us-backed forces syria',
            'قوات سوريا الديمقراطية', 'الإدارة الذاتية لشمال',
            'وحدات حماية الشعب', 'كوباني', 'قامشلي',
        ],
        'baseline_statements_per_week': 8,
    },
    'sna': {
        'name': 'SNA / Turkish-backed Factions',
        'flag': '🇹🇷',
        'icon': '⚔️',
        'color': '#dc2626',
        'role': 'Turkish-backed Forces',
        'description': 'Syrian National Army — Turkish-backed, northern Syria operations',
        'spokespersons': [
            'sna commander', 'sna spokesperson', 'turkish-backed factions',
            'national front for liberation', 'sultan murad division',
            'hamza division', 'suleiman shah brigade',
        ],
        'keywords': [
            'syrian national army', 'sna', 'turkish-backed', 'turkey-backed',
            'turkish proxy syria', 'turkish forces syria',
            'euphrates shield', 'olive branch', 'peace spring', 'spring shield',
            'afrin', 'tal abyad', 'ras al-ayn', 'serekaniye',
            'turkish operation syria', 'turkey syria offensive',
            'sultan murad', 'hamza division', 'north syria factions',
            'turkish military syria', 'turkish troops syria',
            'turkey sdf', 'turkey kurds syria', 'turkey hts',
            'الجيش الوطني السوري', 'الفصائل المدعومة تركياً',
            'درع الفرات', 'غصن الزيتون', 'عفرين',
        ],
        'baseline_statements_per_week': 6,
    },
    'israel': {
        'name': 'Israel (re: Syria)',
        'flag': '🇮🇱',
        'icon': '🔷',
        'color': '#3b82f6',
        'role': 'Strike Actor',
        'description': 'Israeli airstrikes in southern Syria — weapons depots, Golan proximity, Hezbollah arms interdiction',
        'spokespersons': [
            'idf syria', 'idf strikes syria', 'israeli airstrike syria',
            'netanyahu syria', 'katz syria', 'idf spokesperson syria',
            'צה"ל סוריה', 'ישראל סוריה',
        ],
        'keywords': [
            'israel strikes syria', 'israeli airstrike syria', 'idf strikes syria',
            'israel syria', 'israeli operation syria', 'idf syria',
            'israel bombs syria', 'israel targets syria',
            'golan heights', 'golan buffer zone', 'golan syria',
            'israel quneitra', 'israel daraa', 'israel suwayda',
            'israel weapons depot syria', 'israel arms syria',
            'israel hezbollah syria', 'israel iran syria',
            'israel druze syria', 'druze israel coordination',
            'israeli jets syria', 'israeli aircraft syria',
            'buffer zone syria israel', 'mount hermon israel',
            'ישראל סוריה', 'צה"ל תוקף בסוריה', 'רמת הגולן',
            'إسرائيل سوريا', 'الغارات الإسرائيلية سوريا',
            'هضبة الجولان', 'درعا', 'السويداء', 'القنيطرة',
        ],
        'baseline_statements_per_week': 8,
    },
    'isis': {
        'name': 'ISIS / Remnants',
        'flag': '⚫',
        'icon': '💀',
        'color': '#374151',
        'role': 'Resurgent Threat',
        'description': 'ISIS remnants — Badia desert, Deir ez-Zor, sleeper cell activity',
        'spokespersons': [
            'isis spokesman', 'islamic state statement', 'isis claims',
            'amaq news agency', 'isis media',
        ],
        'keywords': [
            'isis syria', 'islamic state syria', 'isil syria', 'daesh syria',
            'isis attack syria', 'isis ambush syria', 'isis claims syria',
            'badia desert', 'syrian desert isis', 'palmyra isis',
            'deir ez-zor isis', 'isis resurgence', 'isis sleeper cells',
            'isis checkpoint attack', 'isis ied syria',
            'hts isis', 'sdf isis', 'counter-isis syria',
            'operation inherent resolve', 'us strikes isis syria',
            'isis comeback', 'isis revival syria',
            'داعش سوريا', 'تنظيم الدولة سوريا', 'البادية السورية',
            'داعش يهاجم', 'خلايا نائمة سوريا',
        ],
        'baseline_statements_per_week': 4,
    },
    'iran_proxies': {
        'name': 'Iran Proxies (Syria)',
        'flag': '🇮🇷',
        'icon': '🕌',
        'color': '#7c3aed',
        'role': 'Degraded Presence',
        'description': 'IRGC/proxy remnants — Deir ez-Zor corridor, degraded but monitoring',
        'spokespersons': [
            'irgc syria', 'quds force syria', 'iranian backed syria',
            'hezbollah syria', 'iranian militia syria',
        ],
        'keywords': [
            'iran syria', 'iranian forces syria', 'irgc syria',
            'quds force syria', 'iran proxies syria', 'iranian militia syria',
            'hezbollah syria', 'iranian withdrawal syria',
            'iran influence syria', 'tehran syria',
            'deir ez-zor iran', 'bukamal iran', 'abu kamal iran',
            'iranian corridor syria', 'land bridge iran',
            'iran hts', 'iran new syria government',
            'إيران سوريا', 'الحرس الثوري سوريا', 'حزب الله سوريا',
            'الميليشيات الإيرانية سوريا', 'ممر إيران',
        ],
        'baseline_statements_per_week': 5,
    },
    'turkey': {
        'name': 'Turkey',
        'flag': '🇹🇷',
        'icon': '🦅',
        'color': '#dc2626',
        'role': 'Regional Power',
        'description': 'Turkish government — diplomatic + military pressure on SDF/Rojava',
        'spokespersons': [
            'erdogan syria', 'erdogan kurds', 'turkish foreign ministry syria',
            'fidan syria', 'hakan fidan', 'turkish defense ministry',
            'turkish military spokesperson',
            'türkiye suriye', 'erdoğan suriye',
        ],
        'keywords': [
            'turkey syria', 'erdogan syria', 'turkish policy syria',
            'turkey hts', 'turkey sdf', 'turkey kurds',
            'turkish military syria', 'turkey operation syria',
            'ankara syria', 'turkish foreign policy syria',
            'turkey safe zone syria', 'turkey border syria',
            'hakan fidan syria', 'turkey pkk syria',
            'turkey new syrian government', 'turkey hts relations',
            'تركيا سوريا', 'أردوغان سوريا', 'القوات التركية سوريا',
            'السياسة التركية سوريا',
        ],
        'baseline_statements_per_week': 7,
    },
    'us_envoy': {
        'name': 'US Envoy / CENTCOM (Syria)',
        'flag': '🇺🇸',
        'icon': '🤝',
        'color': '#0369a1',
        'role': 'US Policy / Diplomatic Signal',
        'description': 'Tom Barrack (Special Envoy), CENTCOM, State Dept — US Syria policy, SDF support, HTS engagement',
        'spokespersons': [
            'tom barrack', 'barrack syria', 'us special envoy syria',
            'centcom syria', 'state department syria', 'rubio syria',
            'trump syria', 'us envoy syria',
        ],
        'keywords': [
            # Tom Barrack — Special Envoy, primary signal source
            'tom barrack', 'barrack syria', 'barrack hts', 'barrack damascus',
            'barrack jolani', 'barrack sharaa', 'barrack envoy',
            'us special envoy syria', 'trump envoy syria',
            # US policy / CENTCOM
            'centcom syria', 'us forces syria', 'us troops syria',
            'us military syria', 'operation inherent resolve',
            'us sdf syria', 'us kurds syria', 'us backed sdf',
            'us sanctions syria', 'us lift sanctions syria',
            'us recognize syria', 'us engage hts', 'us hts designation',
            'rubio syria', 'trump syria policy', 'us syria strategy',
            'state department syria', 'us embassy syria',
            'us aid syria', 'us reconstruction syria',
            # Arabic
            'توم باراك سوريا', 'المبعوث الأمريكي سوريا',
            'القوات الأمريكية سوريا', 'السياسة الأمريكية سوريا',
        ],
        'baseline_statements_per_week': 5,
    },
}



# ============================================
# DRUZE / SUWAYDA SPECIAL MONITOR
# ============================================
DRUZE_KEYWORDS = [
    'druze', 'suwayda', 'sweida', 'jabal al-arab', 'druze community syria',
    'druze leaders syria', 'druze militia', 'men of dignity',
    'druze israel', 'israel druze syria', 'druze coordination israel',
    'druze protection israel', 'israel protect druze',
    'druze flag', 'druze self-defense',
    'hts druze', 'druze hts', 'druze resist hts',
    'druze autonomy', 'druze independence',
    'السويداء', 'الدروز سوريا', 'جبل العرب',
    'رجال الكرامة', 'الدروز وإسرائيل',
]

# Hezbollah-Syria nexus keywords — Israeli strikes on Hezbollah arms in Syria
HEZBOLLAH_SYRIA_NEXUS = [
    'hezbollah weapons syria', 'hezbollah arms depot syria',
    'hezbollah transfer syria', 'hezbollah corridor syria',
    'israel hezbollah syria', 'idf hezbollah syria',
    'hezbollah smuggling syria', 'hezbollah syria strike',
    'arms for hezbollah', 'weapons for hezbollah syria',
    'حزب الله سوريا أسلحة', 'ضربات إسرائيل حزب الله سوريا',
]

# Gulf reconstruction-contest keywords - Saudi/Qatar/UAE influence competition
# with Turkey over the shape of post-Assad Syria. Reconstruction financing is the
# primary lever of external influence now that the military phase has receded.
GULF_CONTEST_KEYWORDS = [
    'saudi syria', 'saudi arabia syria', 'riyadh syria',
    'saudi reconstruction', 'saudi investment syria',
    'qatar syria', 'qatari syria', 'doha syria',
    'qatar reconstruction', 'qatar funding syria',
    'uae syria', 'emirati syria', 'abu dhabi syria',
    'uae reconstruction', 'emirates syria',
    'gulf states syria', 'gulf reconstruction', 'gulf investment syria',
    'gulf funding syria', 'gulf influence syria',
    'السعودية سوريا', 'قطر سوريا', 'الإمارات سوريا', 'إعمار الخليج',
]

# Foreign-fighter / ex-AQ legitimacy keywords - foreign jihadist factions being
# folded into the new defense ministry. HTS's core emerged from al-Qaeda's Syrian
# affiliate; formalizing these units institutionalizes an ex-jihadist force as the
# state's army - the central legitimacy question for recognition and sanctions relief.
FOREIGN_FIGHTER_KEYWORDS = [
    'foreign fighter', 'foreign fighters', 'muhajir', 'muhajireen', 'muhajiroun',
    'uyghur', 'uighur', 'turkistan islamic', 'turkestan islamic',
    'uzbek fighters', 'tajik fighters', 'chechen fighters', 'central asian fighters',
    'foreign brigade', 'foreign commanders syria', 'foreign fighters army',
    'jihadist integration', 'defense ministry foreign',
    'al-qaeda legacy', 'former al-qaeda', 'ex-al-qaeda', 'nusra legacy',
    'jolani al-qaeda', 'sharaa al-qaeda',
    'المهاجرين', 'مقاتلون أجانب', 'الحزب الإسلامي التركستاني',
]

# Syria-into-Lebanon / Hezbollah-disarmament keywords - US-pushed dynamic for
# Syria to assist Hezbollah disarmament or assert a Lebanon role; opposed by both
# Beirut and Jerusalem. Historically precedes Syrian-Lebanese friction.
SYRIA_LEBANON_KEYWORDS = [
    'disarm hezbollah', 'hezbollah disarmament', 'syria disarm hezbollah',
    'syria lebanon border', 'syrian forces lebanon', 'syrian army lebanon',
    'syria role lebanon', 'syria enter lebanon', 'syria lebanon security',
    'syria pressure hezbollah', 'damascus lebanon role',
    'نزع سلاح حزب الله', 'سوريا لبنان حزب الله',
]


# ============================================
# REPORTING ACTOR DOWNGRADE (v2.0)
# ============================================
# iran_proxies is the primary reporting actor — they report on Israel strikes
# rather than threatening them. HTS is NOT in this list — they govern and can
# genuinely threaten. Turkey is NOT in this list — they issue real threats.
REPORTING_ACTORS = {'iran_proxies'}

REPORTING_LANGUAGE = [
    'condemns', 'condemned', 'denounces', 'denounced',
    'rejects the strike', 'protests the',
    'mourns', 'condolences', 'victims of',
    'calls on', 'calls for', 'urges', 'urged',
    'in response to the strike', 'following the airstrike',
    'after the bombing', 'in the wake of',
    'expressed concern', 'deeply concerned',
    'iran condemns', 'condemns israeli',
    'يستنكر', 'استنكر', 'يدين', 'أدان',
    'يطالب', 'في أعقاب الغارة',
]


# ============================================
# THREAT VECTORS
# ============================================

# Vector 1: Factional Conflict
FACTIONAL_TRIGGERS = {
    5: [
        'hts attacks sdf', 'sna offensive', 'hts sdf clashes',
        'full-scale offensive', 'multi-front attack',
        'hts advances on', 'sna captures', 'sdf overrun',
        'factional war', 'inter-faction fighting',
    ],
    4: [
        'hts sdf clashes', 'sna sdf fighting', 'hts moves on',
        'troops massing', 'forces deployed', 'military buildup',
        'ultimatum issued', 'deadline to withdraw',
        'hts arrests sdf', 'sdf detained', 'forces surrounded',
        'sna pushes into', 'crossing into territory',
    ],
    3: [
        'hts warns sdf', 'turkey threatens sdf', 'hts demands',
        'red line', 'will not tolerate', 'must withdraw',
        'territorial dispute', 'border friction', 'incident reported',
        'troops at border', 'forces on alert', 'heightened tensions',
        'hts sna coordination', 'joint operation planned',
    ],
    2: [
        'hts sdf tensions', 'factional tensions', 'disagreement',
        'rival factions', 'competing claims', 'disputed territory',
        'negotiations stalled', 'talks broke down',
        'integration rejected', 'autonomy dispute',
    ],
    1: [
        'hts', 'sdf', 'sna', 'factional', 'factions',
        'syrian forces', 'armed groups', 'militia',
    ],
}

# Vector 2: Israeli Strike Activity (includes Hezbollah arms interdiction)
ISRAELI_STRIKE_TRIGGERS = {
    5: [
        'israel strikes damascus', 'israel bombs aleppo',
        'massive israeli strike', 'idf ground operation syria',
        'israel targets multiple sites', 'wave of airstrikes syria',
        'israel expands operations syria',
    ],
    4: [
        'israeli airstrike confirmed', 'idf strikes', 'israel bombs',
        'israel targets weapons', 'israel hits depot',
        'israel strikes near golan', 'israel strikes quneitra',
        'israel strikes daraa', 'israel strikes suwayda',
        'israel hits hezbollah syria', 'israel destroys arms',
        'israel hezbollah weapons', 'israel interdicts arms',
        'israel destroys hezbollah depot', 'idf hezbollah syria',
    ],
    3: [
        'israel warns syria', 'israel threatens strike',
        'israel monitoring', 'idf on alert syria',
        'golan incursion', 'buffer zone violation',
        'weapons transfer warning', 'arms smuggling warning',
        'israel will act', 'israel right to strike',
        'hezbollah arms route', 'weapons pipeline syria',
    ],
    2: [
        'israel watching syria', 'golan tensions', 'buffer zone',
        'weapons smuggling syria', 'arms transfer concern',
        'iranian weapons syria', 'hezbollah arms syria',
        'hezbollah corridor', 'arms for hezbollah',
    ],
    1: [
        'israel syria', 'golan', 'israeli', 'idf',
        'airspace violation', 'overflight syria',
        'hezbollah syria', 'arms depot',
    ],
}

# Vector 3: ISIS Resurgence
ISIS_RESURGENCE_TRIGGERS = {
    5: [
        'isis controls territory', 'isis captures town',
        'isis overruns checkpoint', 'isis mass attack',
        'isis offensive launched', 'isis takes over',
    ],
    4: [
        'isis ambush kills', 'isis attack kills',
        'isis ied kills', 'isis claims attack',
        'isis executes', 'isis massacre',
        'large isis cell', 'isis complex attack',
    ],
    3: [
        'isis attack', 'isis strikes', 'isis claims',
        'isis threat', 'isis active', 'isis resurgent',
        'sleeper cell activated', 'isis checkpoint',
        'isis ambush', 'isis ied', 'isis kidnapping',
    ],
    2: [
        'isis activity', 'isis presence', 'isis spotted',
        'isis movement', 'counter-isis operation',
        'isis threat elevated', 'badia attacks',
        'desert insurgency', 'isis financing',
    ],
    1: [
        'isis', 'islamic state', 'isil', 'daesh',
        'badia', 'palmyra', 'deir ez-zor',
    ],
}


# ============================================
# ACTOR KEYWORD MAPPING
# ============================================
ACTOR_KEYWORDS = {
    'hts': [
        'hts', 'hayat tahrir', 'jolani', 'al-sharaa', 'ahmed al-sharaa',
        'syrian interim government', 'syrian salvation', 'idlib',
        'هيئة تحرير الشام', 'الحكومة السورية الجديدة',
    ],
    'sdf': [
        'sdf', 'syrian democratic forces', 'ypg', 'ypj', 'mazloum',
        'aanes', 'rojava', 'kobane', 'qamishli', 'hasakah',
        'قوات سوريا الديمقراطية', 'الإدارة الذاتية',
    ],
    'sna': [
        'syrian national army', 'sna', 'turkish-backed', 'euphrates shield',
        'olive branch', 'afrin', 'sultan murad', 'hamza division',
        'الجيش الوطني السوري', 'درع الفرات',
    ],
    'israel': [
        'israel', 'idf', 'israeli', 'golan', 'netanyahu syria',
        'ישראל', 'צה"ל', 'إسرائيل سوريا',
    ],
    'isis': [
        'isis', 'islamic state', 'isil', 'daesh', 'amaq',
        'badia', 'داعش', 'تنظيم الدولة',
    ],
    'iran_proxies': [
        'iran syria', 'irgc syria', 'iranian militia', 'hezbollah syria',
        'quds force syria', 'iranian backed', 'إيران سوريا', 'الحرس الثوري سوريا',
    ],
    'turkey': [
        'turkey syria', 'erdogan syria', 'turkish', 'ankara syria',
        'hakan fidan', 'تركيا سوريا', 'أردوغان',
    ],
    'us_envoy': [
        'tom barrack', 'barrack syria', 'us special envoy syria',
        'centcom syria', 'us forces syria', 'rubio syria',
        'trump syria', 'us sdf', 'us sanctions syria',
        'us hts', 'توم باراك', 'المبعوث الأمريكي سوريا',
    ],
}


# ============================================
# SPECIFICITY SCORER (v2.0)
# ============================================
SPECIFIC_GEOGRAPHIES_SYRIA = [
    # Cities / regions
    'damascus', 'aleppo', 'idlib', 'homs', 'hama', 'deir ez-zor',
    'raqqa', 'hasakah', 'qamishli', 'kobane', 'manbij', 'afrin',
    'daraa', 'suwayda', 'quneitra', 'palmyra',
    # Southern Syria / Golan
    'golan heights', 'mount hermon', 'buffer zone', 'blue line syria',
    # Hezbollah corridor
    'bukamal', 'abu kamal', 'deir ez-zor corridor', 'al-tanf',
    # Druze areas
    'jabal al-arab', 'sweida', 'suwayda',
    # Badia desert
    'badia desert', 'syrian desert', 'tadmur',
]

SPECIFIC_ASSETS_SYRIA = [
    'weapons depot', 'arms depot', 'missile depot', 'ammunition depot',
    'hezbollah convoy', 'arms shipment', 'weapons transfer',
    'airbase syria', 'tiyas airbase', 't4 airbase',
    'radwan force syria', 'quds force position',
    'isis sleeper cell', 'isis checkpoint',
]

TIME_BOUNDED_SYRIA = [
    'within 24 hours', 'within 48 hours', 'within 72 hours',
    'by tomorrow', 'imminent', 'tonight', 'this week',
    'in the coming hours', 'before the end of',
    'ultimatum expires', 'deadline',
]

OPERATIONAL_FRAMING_SYRIA = [
    'preparing to launch', 'positioned to strike', 'ready to fire',
    'forces massing', 'troops deploying', 'multi-front',
    'joint operation', 'coordinated attack',
    'saturation strike', 'ground operation imminent',
]


def _score_specificity(text):
    """Score 0-10 operational specificity. Returns (score, breakdown)."""
    score = 0
    breakdown = {
        'named_geographies': [],
        'named_assets': [],
        'time_bounded': [],
        'operational_framing': [],
    }
    for geo in SPECIFIC_GEOGRAPHIES_SYRIA:
        if geo in text:
            breakdown['named_geographies'].append(geo)
            score += 1
    for asset in SPECIFIC_ASSETS_SYRIA:
        if asset in text:
            breakdown['named_assets'].append(asset)
            score += 1
    for tb in TIME_BOUNDED_SYRIA:
        if tb in text:
            breakdown['time_bounded'].append(tb)
            score += 2
    for op in OPERATIONAL_FRAMING_SYRIA:
        if op in text:
            breakdown['operational_framing'].append(op)
            score += 2
    return min(score, 10), breakdown


# ============================================
# DELTA CALCULATION (v2.0)
# ============================================
def _compute_delta():
    """Compare most recent history entry to prior average."""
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
        prior_scores = [e.get('score', 0) for e in prior]
        prior_levels = [e.get('level', 0) for e in prior]
        prior_avg_score = round(sum(prior_scores) / len(prior_scores), 1)
        prior_avg_level = round(sum(prior_levels) / len(prior_levels), 2)
        score_change = current.get('score', 0) - prior_avg_score
        level_change = round(current.get('level', 0) - prior_avg_level, 2)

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
        print(f"[Syria Rhetoric] Delta compute error: {e}")
        return None


# ============================================
# ACTOR BASELINES (v2.0)
# ============================================
def _update_actor_baselines(actor_results):
    """EMA of statement_count and max_level per actor. 30-day TTL."""
    try:
        existing = _redis_get(BASELINE_KEY) or {}
        updated = {}
        alpha = 0.2
        for actor_id, ar in actor_results.items():
            current_statements = ar.get('statement_count', 0)
            current_level = ar.get('max_level', 0)
            prev = existing.get(actor_id, {})
            if not prev:
                updated[actor_id] = {
                    'avg_statements': current_statements,
                    'avg_level': current_level,
                    'scans': 1,
                }
            else:
                updated[actor_id] = {
                    'avg_statements': round(
                        alpha * current_statements + (1 - alpha) * prev.get('avg_statements', current_statements), 2
                    ),
                    'avg_level': round(
                        alpha * current_level + (1 - alpha) * prev.get('avg_level', current_level), 3
                    ),
                    'scans': min(prev.get('scans', 1) + 1, 999),
                }
        _redis_set(BASELINE_KEY, updated, ttl=30 * 24 * 3600)
        print(f"[Syria Rhetoric] ✅ Actor baselines updated")
        return updated
    except Exception as e:
        print(f"[Syria Rhetoric] Baseline update error: {e}")
        return {}


def _detect_silence_anomalies(actor_results, baselines):
    """Flag actors significantly below their Redis baseline. Needs 5+ scans."""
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
                print(f"[Syria Rhetoric] 🔇 Silence anomaly: {actor_id} ({actual} vs avg {avg_statements:.1f})")
    except Exception as e:
        print(f"[Syria Rhetoric] Silence detection error: {e}")
    return anomalies


# ============================================
# CROSS-THEATER COORDINATION (v2.0)
# ============================================
# ============================================================
# MEDIATED DE-ESCALATION  (Slice C, Aug 2026)
# ============================================================
# Syria was a CONSUMER-ONLY node in the diplomatic track: the Israel tracker
# already reads `diplomatic_active` / `ceasefire_level` / `diplomatic_modifier`
# off each theatre's fingerprint and aggregates them into a downward modifier
# capped at -25 -- but Syria never wrote them. So when Amman happened, the
# de-escalation had nowhere to enter the platform. This is the producer half.
#
# THE LADDER, and why the rungs are not evenly spaced:
#   Everyone calls for de-escalation. Calls are cheap and near-constant, so the
#   bottom rung is worth almost nothing. What is scarce is a mediator actually
#   convening both parties in a room. The modifier therefore stays small until
#   talks are HELD, and only reaches its floor when a follow-up mechanism is
#   agreed -- because a mechanism is the thing that survives the news cycle.
#
# THE ALLY-CRITICISM MARKER: after Abu al-Duhur the sharpest public rebuke of
# the strike came from Washington -- the striking party's own principal ally --
# not from an adversary. Adversary condemnation is free and tells you nothing;
# an ally publicly constraining its partner is costly and materially raises the
# odds of an off-ramp being taken. It is scored as a MULTIPLIER on the ladder
# rather than as its own rung, because alone it de-escalates nothing.
#
# DOCTRINE: this is a downward modifier on pressure, never a peace prediction.
# Talks failing is a normal outcome and the modifier decays with the fingerprint
# TTL rather than persisting as though the de-escalation held.

MEDIATED_DEESCALATION_TRIGGERS = {
    5: [  # Mechanism agreed -- the rung that survives the news cycle
        'deconfliction mechanism agreed', 'security mechanism agreed',
        'agreed to establish a mechanism', 'joint committee agreed',
        'security arrangement signed', 'follow-up talks scheduled',
        'آلية تنسيق أمني', 'اتفاق على آلية',        # AR: security coordination mechanism, agreement on a mechanism
    ],
    4: [  # Talks actually HELD, both parties in the room
        'talks in amman', 'amman talks', 'held talks', 'meeting in amman',
        'us-mediated talks', 'us mediated talks', 'mediated talks',
        'direct talks', 'syria israel talks', 'israel syria talks',
        'delegations met', 'convened talks',
        'محادثات في عمان', 'مباحثات مباشرة',         # AR: talks in Amman, direct talks
        'שיחות בעמאן', 'מגעים ישירים',                # HE: talks in Amman, direct contacts
    ],
    3: [  # Mediator actively engaged / talks scheduled
        'mediation effort', 'shuttle diplomacy', 'envoy travels',
        'talks scheduled', 'agreed to meet', 'will host discussions',
        'hosted discussions', 'deconfliction channel',
        'وساطة أمريكية', 'جولة مكوكية',              # AR: American mediation, shuttle round
        'תיווך אמריקאי',                              # HE: American mediation
    ],
    2: [  # Channel open, contacts acknowledged
        'security channel', 'back channel', 'contacts under way',
        'communication channel', 'quiet contacts',
        'قناة اتصال', 'ערוץ תקשורת',
    ],
    1: [  # Calls for de-escalation -- cheap, near-constant, worth almost nothing
        'calls for de-escalation', 'urged restraint', 'called for calm',
        'unnecessary escalation', 'does not advance regional stability',
        'دعوات للتهدئة', 'קריאות להרגעה',
    ],
}

# Multiplier, not a rung. An ally publicly constraining its own partner.
ALLY_CONSTRAINT_TRIGGERS = [
    'us envoy criticized', 'washington criticized', 'ally criticized strike',
    'unnecessary escalation that does not advance', 'barrack said',
    'barrack criticized', 'us deeply concerned', 'called for stronger deconfliction',
    'lack of warning', 'did not warn washington',
]

# Ladder -> downward modifier on theatre pressure. Deliberately back-loaded,
# and sized so that ladder + ally multiplier lands ON the -15 per-theatre floor
# rather than through it. The consumer aggregates across theatres and caps at
# -25; a single theatre reaching -21 would consume most of that budget alone
# and crowd out genuine multi-theatre de-escalation, which is the thing the
# aggregate exists to measure.
DEESCALATION_MODIFIER = {0: 0, 1: -1, 2: -2, 3: -5, 4: -8, 5: -11}
DEESCALATION_FLOOR = -15   # per-theatre, after the ally multiplier


def _compute_mediated_deescalation(articles):
    """Producer half of the diplomatic track. Returns the three fields the
    Israel tracker (and any other consumer) already knows how to read."""
    def _hits(triggers):
        n = 0
        for a in (articles or []):
            blob = ((a.get('title') or '') + ' ' + (a.get('description') or '')).lower()
            if any(t.lower() in blob for t in triggers):
                n += 1
        return n

    level, evidence = 0, []
    for lvl in sorted(MEDIATED_DEESCALATION_TRIGGERS, reverse=True):
        n = _hits(MEDIATED_DEESCALATION_TRIGGERS[lvl])
        if n:
            evidence.append(f'L{lvl}: {n} article(s)')
            if lvl > level:
                level = lvl

    ally = _hits(ALLY_CONSTRAINT_TRIGGERS)
    modifier = DEESCALATION_MODIFIER.get(level, 0)

    # Ally constraint deepens an existing off-ramp by 40%; it cannot create one.
    # An ally objecting while no channel exists is friction, not de-escalation.
    if ally and modifier < 0:
        modifier = max(DEESCALATION_FLOOR, int(round(modifier * 1.4)))
        evidence.append(f'ally-constraint signal x{ally} (modifier deepened 40%)')

    note = ''
    if level == 0:
        note = ('No mediated de-escalation track detected this cycle. Absence here is not '
                'evidence that tensions are unmanaged -- quiet channels are quiet by design.')
    elif level <= 2:
        note = ('A channel is acknowledged but no convening is reported. Calls for restraint '
                'are near-constant and carry little weight on their own.')
    elif level == 3:
        note = 'A mediator is actively engaged; talks are reported as intended, not held.'
    elif level == 4:
        note = ('Both parties have been convened by a third party. Talks held is the scarce '
                'signal in this ladder -- calls for talks are not.')
    else:
        note = ('A follow-up mechanism is reported agreed. That is the rung that outlives the '
                'news cycle; it is also the rung most often announced and least often built.')

    return {
        'diplomatic_active': level >= 2,
        'ceasefire_level': level,
        'diplomatic_modifier': modifier,
        'ally_constraint': bool(ally),
        'diplomatic_evidence': evidence[:5],
        'diplomatic_note': note,
    }


def _write_crosstheater_signal(result):
    """Write Syria fingerprint to shared cross-theater Redis key."""
    try:
        existing = _redis_get(CROSSTHEATER_KEY) or {}

        top_phrases = []
        for sig in result.get('coordination_signals', [])[:3]:
            msg = sig.get('message', '')
            if msg:
                top_phrases.append(msg[:60])

        named_targets = []
        actors = result.get('actors', {})
        for actor_id in ['israel', 'hts', 'isis']:
            for art in actors.get(actor_id, {}).get('top_articles', [])[:3]:
                title_lower = art.get('title', '').lower()
                for geo in SPECIFIC_GEOGRAPHIES_SYRIA:
                    if geo in title_lower and geo not in named_targets:
                        named_targets.append(geo)

        existing['syria'] = {
            'ts': datetime.now(timezone.utc).isoformat(),
            'theatre': 'Syria',
            'level': result.get('theatre_escalation_level', 0),
            'score': result.get('theatre_score', 0),
            'theatre_score': result.get('theatre_score', 0),
            'israeli_strike_level': result.get('israeli_strike_level', 0),
            'factional_level': result.get('factional_level', 0),
            'isis_level': result.get('isis_level', 0),
            'druze_signals_count': len(result.get('druze_signals', [])),
            'hezbollah_nexus_count': result.get('hezbollah_nexus_count', 0),
            'top_phrases': top_phrases[:5],
            'named_targets': named_targets[:8],
            'actor_levels': {
                aid: actors.get(aid, {}).get('max_level', 0)
                for aid in ['israel', 'hts', 'iran_proxies', 'isis']
            },
            'specificity_score': result.get('specificity_score', 0),
            # ── Diplomatic track (Slice C) — the Israel tracker already reads
            # these three off every theatre fingerprint and aggregates them
            # into inbound_diplomatic_modifier (capped -25). Syria was silent
            # on all three until now, so Amman had no way in.
            'diplomatic_active':    (result.get('mediated_deescalation') or {}).get('diplomatic_active', False),
            'ceasefire_level':      (result.get('mediated_deescalation') or {}).get('ceasefire_level', 0),
            'diplomatic_modifier':  (result.get('mediated_deescalation') or {}).get('diplomatic_modifier', 0),
            'ally_constraint':      (result.get('mediated_deescalation') or {}).get('ally_constraint', False),
            'diplomatic_note':      (result.get('mediated_deescalation') or {}).get('diplomatic_note', ''),
        }

        _redis_set(CROSSTHEATER_KEY, existing, ttl=8 * 3600)
        print(f"[Syria Rhetoric] ✅ Cross-theater fingerprint written")
    except Exception as e:
        print(f"[Syria Rhetoric] Cross-theater write error: {e}")


def _detect_crosstheater_coordination():
    """Read all theater fingerprints and detect coordination signals."""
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

        expected = ['yemen', 'iraq', 'lebanon', 'syria', 'iran', 'israel']
        missing = [t for t in expected if t not in fresh]
        if missing:
            print(f"[CrossTheater/Syria] Note: {missing} not yet active")

        # Check 1: Simultaneous elevation across proxy theaters
        proxy_theaters = {k: v for k, v in fresh.items() if k in ['yemen', 'iraq', 'lebanon', 'syria']}
        if len(proxy_theaters) >= 2:
            elevated = {k: v for k, v in proxy_theaters.items() if v.get('level', 0) >= 2}
            if len(elevated) >= 2:
                avg_level = round(sum(v['level'] for v in elevated.values()) / len(elevated), 1)
                findings.append({
                    'type': 'simultaneous_elevation',
                    'message': f"Simultaneous elevated rhetoric across {len(elevated)} theaters",
                    'theaters': list(elevated.keys()),
                    'avg_level': avg_level,
                    'confidence': min(len(elevated) * 25, 90),
                    'signal': 'Multi-theater elevation — watch for coordinated operations',
                    'missing_theaters': missing,
                })

        # Check 2: Israel-Hezbollah nexus — Syria strikes coincide with Lebanon elevation
        if 'syria' in fresh and 'lebanon' in fresh:
            syria_strike_level = fresh['syria'].get('israeli_strike_level', 0)
            leb_level = fresh['lebanon'].get('level', 0)
            if syria_strike_level >= 3 and leb_level >= 3:
                findings.append({
                    'type': 'israel_hezbollah_nexus',
                    'message': 'Israel-Hezbollah cross-theater pressure — Syria strikes + Lebanon elevation simultaneous',
                    'syria_strike_level': syria_strike_level,
                    'lebanon_level': leb_level,
                    'confidence': min((syria_strike_level + leb_level) * 10, 85),
                    'signal': 'Israeli strikes on Hezbollah arms in Syria coincide with Lebanon rhetoric spike — possible coordinated pressure campaign',
                    'missing_theaters': missing,
                })

        # Check 3: Named target convergence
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
                'signal': 'Multiple theaters referencing same targets',
                'missing_theaters': missing,
            })

    except Exception as e:
        print(f"[Syria Rhetoric] Cross-theater detection error: {e}")

    return findings


# ============================================
# RSS FEEDS
# ============================================
RHETORIC_RSS_FEEDS = [
    # HTS / Post-Assad governance
    ("https://news.google.com/rss/search?q=HTS+Syria+governance+Sharaa+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Ahmad+al-Sharaa+Syria+Jolani+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Syria+Lebanon+border+smuggling+weapons&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Suwayda+clashes+National+Guard+Syria&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Hasakah+Qamishli+Kurdish+forces+Damascus&hl=en&gl=US&ceid=US:en", 0.95),
    # Israeli strikes on Syria
    ("https://news.google.com/rss/search?q=Israel+strikes+Syria&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Israel+Hezbollah+weapons+Syria&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Israeli+forces+Quneitra+Daraa+Syria&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Syrian+army+Lebanon+border+Hezbollah&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Golan+Heights+Israel+Syria+2026&hl=en&gl=US&ceid=US:en", 0.95),
    # Turkey / SDF / Kurdish
    ("https://news.google.com/rss/search?q=Turkey+SDF+Syria+Rojava&hl=en&gl=US&ceid=US:en", 0.9),
    ("https://news.google.com/rss/search?q=Turkey+SDF+Syria+Kurdish+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Turkish+forces+northern+Syria&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Syria+Kurdish+forces+2026&hl=en&gl=US&ceid=US:en", 0.85),
    ("https://news.google.com/rss/search?q=Erdogan+Syria+2026&hl=en&gl=US&ceid=US:en", 0.9),
    # ISIS resurgence
    ("https://news.google.com/rss/search?q=Islamic+State+attack+Syria&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=ISIS+Deir+ez-Zor+Syria+desert+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Syria+war+2026+factions&hl=en&gl=US&ceid=US:en", 0.85),
    # Iran expulsion / re-entry
    ("https://news.google.com/rss/search?q=Iran+Syria+IRGC+expelled+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Iran+proxy+Syria+Hezbollah+corridor+2026&hl=en&gl=US&ceid=US:en", 1.0),
    # Druze / Suwayda
    ("https://news.google.com/rss/search?q=Druze+Suwayda+Syria&hl=en&gl=US&ceid=US:en", 0.9),
    ("https://news.google.com/rss/search?q=Druze+Suwayda+Syria+autonomy+2026&hl=en&gl=US&ceid=US:en", 1.0),
    # Normalization / sanctions
    ("https://news.google.com/rss/search?q=Syria+Israel+normalization+recognition+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Syria+sanctions+Caesar+Act+US+2026&hl=en&gl=US&ceid=US:en", 1.0),
    # US Envoy / Barrack
    ("https://news.google.com/rss/search?q=Tom+Barrack+Syria+2026&hl=en&gl=US&ceid=US:en", 1.1),
    ("https://news.google.com/rss/search?q=US+special+envoy+Syria+2026&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=CENTCOM+Syria+SDF+2026&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=US+Syria+sanctions+HTS+2026&hl=en&gl=US&ceid=US:en", 0.95),
    # Arabic
    ("https://news.google.com/rss/search?q=\u0647\u064a\u0626\u0629+\u062a\u062d\u0631\u064a\u0631+\u0627\u0644\u0634\u0627\u0645+\u0633\u0648\u0631\u064a\u0627&hl=ar&gl=SA&ceid=SA:ar", 0.95),
    ("https://news.google.com/rss/search?q=\u0623\u062d\u0645\u062f+\u0627\u0644\u0634\u0631\u0639+\u0633\u0648\u0631\u064a\u0627+2026&hl=ar&gl=SA&ceid=SA:ar", 1.0),
    ("https://news.google.com/rss/search?q=\u062f\u0627\u0639\u0634+\u0633\u0648\u0631\u064a\u0627+2026&hl=ar&gl=SA&ceid=SA:ar", 0.9),
    ("https://news.google.com/rss/search?q=\u0625\u0633\u0631\u0627\u0626\u064a\u0644+\u063a\u0627\u0631\u0627\u062a+\u0633\u0648\u0631\u064a\u0627&hl=ar&gl=SA&ceid=SA:ar", 0.95),
    ("https://news.google.com/rss/search?q=\u0627\u0644\u0633\u0648\u064a\u062f\u0627\u0621+\u0627\u0644\u062f\u0631\u0648\u0632+\u0633\u0648\u0631\u064a\u0627&hl=ar&gl=SA&ceid=SA:ar", 0.9),
    ("https://news.google.com/rss/search?q=\u062d\u0632\u0628+\u0627\u0644\u0644\u0647+\u0633\u0648\u0631\u064a\u0627+\u0623\u0633\u0644\u062d\u0629&hl=ar&gl=SA&ceid=SA:ar", 0.9),
    # Hebrew
    ("https://news.google.com/rss/search?q=\u05d9\u05e9\u05e8\u05d0\u05dc+\u05e1\u05d5\u05e8\u05d9\u05d4+\u05ea\u05e7\u05d9\u05e4\u05d4&hl=iw&gl=IL&ceid=IL:iw", 0.95),
    ("https://news.google.com/rss/search?q=\u05d7\u05d9\u05d6\u05d1\u05d0\u05dc\u05dc\u05d4+\u05e0\u05e9\u05e7+\u05e1\u05d5\u05e8\u05d9\u05d4&hl=iw&gl=IL&ceid=IL:iw", 0.95),
    # Direct sources
    ("https://syriadirect.org/feed/", 1.0),
    ("https://www.syriahr.com/en/feed/", 1.0),
]

# NITTER -- RETIRED 18 Oct 2026. Every public mirror (poast.org, privacydev.net,
# woodland.cafe) has been dead since X closed guest access; each scan spent
# accounts x 3 mirrors x 8s timeouts for zero posts. Removed, not disabled --
# Telegram and BlueSky carry the primary-source social layer.


REDDIT_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
SYRIA_SUBREDDITS = ['syriancivilwar', 'geopolitics', 'CredibleDefense', 'worldnews', 'Syria']
SYRIA_REDDIT_KEYWORDS = [
    'hts', 'hayat tahrir', 'sdf syria', 'sna syria',
    'israel strikes syria', 'isis syria', 'druze suwayda',
    'syria conflict', 'jolani', 'rojava',
]


def fetch_reddit_syria(days=3):
    # v-Dec19-2026: Reddit closed its public feeds (see reddit_status.py).
    from reddit_status import reddit_off
    if reddit_off('Syria Rhetoric'):
        return []
    time_filter = 'day' if days <= 1 else 'week' if days <= 7 else 'month'
    query = ' OR '.join(SYRIA_REDDIT_KEYWORDS[:4])
    posts = []
    for subreddit in SYRIA_SUBREDDITS:
        try:
            time.sleep(2)
            url = f'https://www.reddit.com/r/{subreddit}/search.json'
            params = {'q': query, 'restrict_sr': 'true', 'sort': 'new', 't': time_filter, 'limit': 25}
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
                if not any(kw in text_lower for kw in SYRIA_REDDIT_KEYWORDS):
                    continue
                posts.append({
                    'title': title[:200],
                    'url': f"https://www.reddit.com{pd.get('permalink','')}",
                    'published': datetime.fromtimestamp(
                        pd.get('created_utc', 0), tz=timezone.utc).isoformat(),
                    'description': pd.get('selftext', '')[:300],
                    'source': f'r/{subreddit}',
                    'weight': 0.8,
                })
                count += 1
            print(f"[Syria Rhetoric/Reddit] r/{subreddit}: {count} posts")
        except Exception as e:
            print(f"[Syria Rhetoric/Reddit] r/{subreddit} error: {e}")
    return posts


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
        print(f"[Syria Rhetoric Redis] GET error: {e}")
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
        print(f"[Syria Rhetoric Redis] SET error: {e}")
    return False


# ============================================
# ARTICLE FETCHING
# ============================================
def fetch_rhetoric_articles(days=3, week=None):
    """This scan's articles. Stories older than `days` but inside the week go to the
    `week` list when one is given: the flashpoints read 7 days, the vectors `days`."""
    articles = []
    week_start = datetime.now(timezone.utc) - timedelta(days=7)
    since = datetime.now(timezone.utc) - timedelta(days=days)

    for feed_url, weight in RHETORIC_RSS_FEEDS:
        try:
            resp = requests.get(_ER.fresh_url(feed_url), timeout=10, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                continue
            root = ET.fromstring(resp.content)
            for item in root.findall('.//item'):
                title = item.findtext('title', '')
                url   = item.findtext('link', '')
                pub   = item.findtext('pubDate', '')
                desc  = item.findtext('description', '')
                try:
                    pub_dt = parsedate_to_datetime(pub)
                    if pub_dt.tzinfo is None:
                        pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                    if pub_dt < since and (week is None or pub_dt < week_start):
                        continue
                    pub_str = pub_dt.isoformat()
                    into = articles if pub_dt >= since else week
                except Exception:
                    pub_str = pub
                    into = articles
                into.append({
                    'title': title,
                    'url': url,
                    'published': pub_str if isinstance(pub_str, str) else '',
                    'description': desc[:300],
                    'source': feed_url.split('q=')[1].split('&')[0] if 'q=' in feed_url else 'RSS',
                    'weight': weight,
                })
        except Exception as e:
            print(f"[Syria Rhetoric RSS] Error: {e}")

    print(f"[Syria Rhetoric] RSS: {len(articles)} articles")

    if TELEGRAM_AVAILABLE:
        try:
            tg_messages = fetch_telegram_signals_syria(hours_back=days * 24)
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
                    'description': msg.get('title', '')[:300],
                    'source': msg.get('source', 'Telegram'),
                    'weight': 1.1,
                    'views': msg.get('views', 0),
                    'forwards': msg.get('forwards', 0),
                })
                tg_count += 1
            print(f"[Syria Rhetoric] Telegram: {tg_count} messages")
        except Exception as e:
            print(f"[Syria Rhetoric] Telegram error: {e}")

    try:
        reddit_posts = fetch_reddit_syria(days=days)
        articles.extend(reddit_posts)
        print(f"[Syria Rhetoric] Reddit: {len(reddit_posts)} posts")
    except Exception as e:
        print(f"[Syria Rhetoric] Reddit error: {e}")

    if direct_feeds:
        articles += direct_feeds.fill('syria', articles, days)
    seen = set()
    unique = []
    for a in articles:
        u = a.get('url', '')
        if u and u not in seen:
            seen.add(u)
            unique.append(a)

    # Dec 24 2026: old stories never set a level (recency_gate.py, shared with Africa and Asia).
    unique, _recency = _ER.fresh(unique, 'Syria Rhetoric')

    tg_c  = sum(1 for a in unique if 'Telegram' in str(a.get('source', '')))
    red_c = sum(1 for a in unique if str(a.get('source', '')).startswith('r/'))
    rss_c = len(unique) - tg_c - red_c
    print(f"[Syria Rhetoric] Total unique: {len(unique)} ({rss_c} RSS + {tg_c} TG + {red_c} Reddit)")
    return unique


# ============================================
# CLASSIFY ARTICLES (v2.0 — multi-actor + reporting downgrade)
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
RECENCY_FULL_DAYS = 7      # full strength within a week
RECENCY_ZERO_DAYS = 45     # no live contribution past ~6 weeks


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


# Dec 24 2026 (the Iraq/Oman rule, PR #73): what puts a story on Syria at L3
# or higher. A trigger phrase at L3+ counts only when the HEADLINE (without the
# publisher's name) names Syria, a Syrian place or a Syrian armed group. An
# Israeli strike in Lebanon, an ISIS attack in Iraq or "troops massing" on the
# Russia-Ukraine border carry the same phrases and name Syria in passing, if
# at all.
SYRIA_HEADLINE_ANCHORS = [
    'syria', 'syrian', 'damascus', 'aleppo', 'idlib', 'homs', 'hama', 'latakia', 'tartus',
    'deir ez-zor', 'deir ezzor', 'deir al-zor', 'raqqa', 'hasakah', 'qamishli', 'kobane',
    'manbij', 'afrin', 'daraa', 'deraa', 'suwayda', 'sweida', 'quneitra', 'palmyra', 'tadmur',
    'golan', 'mount hermon', 'jabal al-sheikh', 'bukamal', 'abu kamal', 'al-tanf', 'badia',
    'tel rifaat', 'khmeimim', 'jableh', 'baniyas', 'qardaha',
    'hts', 'hayat tahrir', 'sharaa', 'jolani', 'sdf', 'syrian democratic forces', 'ypg',
    'mazloum', 'rojava', 'aanes', 'sna', 'syrian national army', 'druze',
    'سوريا', 'السوري', 'السورية', 'دمشق', 'حلب', 'إدلب', 'ادلب', 'حمص', 'حماة', 'اللاذقية',
    'طرطوس', 'دير الزور', 'الرقة', 'الحسكة', 'القامشلي', 'درعا', 'السويداء', 'القنيطرة',
    'الجولان', 'تدمر', 'البادية', 'الشرع', 'قسد', 'هيئة تحرير الشام', 'الدروز',
    'סוריה', 'דמשק', 'הגולן', 'החרמון',
]


def _syria_trigger(kw, level, text, head, head_syria):
    """Does trigger phrase `kw` at `level` fire on this story? Below L3, as
    before. L3+: the headline must name Syria (head_syria), and a force-movement
    phrase in a peace / monitoring / verification story does not count. L4+:
    the headline itself must also carry the phrase, because a story's body often
    uses the same words about another story (the Iraq rule)."""
    if not _ER.phrase_in(kw, text):
        return False
    if level >= 3 and not head_syria:
        return False
    if level >= 3 and _PM.blocks(kw, text):
        return False
    if level >= 4 and not _ER.phrase_in(kw, head):
        return False
    return True


def classify_articles(articles):
    """Classify articles. v2.0: multi-actor matching, reporting downgrade."""

    actor_results = {
        actor_id: {
            'name': info['name'],
            'flag': info['flag'],
            'icon': info['icon'],
            'color': info['color'],
            'role': info['role'],
            'statement_count': 0,
            'factional_score': 0,
            'israeli_strike_score': 0,
            'isis_score': 0,
            'max_level': 0,
            'top_articles': [],
            'escalation_history': [],
            'spokespersons': [],
            'silence_alert': False,
            'specificity_scores': [],
        }
        for actor_id, info in ACTORS.items()
    }

    theatre_summary = {
        'factional_max_level': 0,
        'israeli_strike_max_level': 0,
        'isis_max_level': 0,
        'total_articles': len(articles),
        'coordination_signals': [],
        'druze_signals': [],
        'hezbollah_nexus_signals': [],
        'gulf_contest_signals': [],
        'foreign_fighter_signals': [],
        'syria_lebanon_signals': [],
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
        # description, so "... - Syrian Observer" never puts a story on Syria.
        text = _ER.match_text(article).lower()
        head = _ER.headline_of(article).lower()
        head_syria = any(_ER.phrase_in(k, head) for k in SYRIA_HEADLINE_ANCHORS)
        outlet = _ER.outlet_of(article)
        pub_date = article.get('published', '')
        # Dec 24 2026: the 7-day window (_ER.fresh in the fetch) replaces the
        # 45-day fade; a story inside the window scores at full strength.
        _rec_w = 1.0

        # Druze signal detection
        druze_hits = [kw for kw in DRUZE_KEYWORDS if _ER.phrase_in(kw, text)]
        if druze_hits:
            theatre_summary['druze_signals'].append({
                'message': f"Druze/Suwayda signal: {druze_hits[0]}",
                'article': article.get('title', '')[:100],
                'published': pub_date if isinstance(pub_date, str) else '',
            })

        # Hezbollah-Syria nexus signal
        hezbollah_hits = [kw for kw in HEZBOLLAH_SYRIA_NEXUS if _ER.phrase_in(kw, text)]
        if hezbollah_hits:
            theatre_summary['hezbollah_nexus_signals'].append({
                'message': f"Hezbollah arms/Syria nexus: {hezbollah_hits[0]}",
                'article': article.get('title', '')[:100],
                'published': pub_date if isinstance(pub_date, str) else '',
            })

        # Gulf reconstruction-contest signal
        gulf_hits = [kw for kw in GULF_CONTEST_KEYWORDS if _ER.phrase_in(kw, text)]
        if gulf_hits:
            theatre_summary['gulf_contest_signals'].append({
                'message': f"Gulf reconstruction/influence signal: {gulf_hits[0]}",
                'article': article.get('title', '')[:100],
                'published': pub_date if isinstance(pub_date, str) else '',
            })

        # Foreign-fighter / ex-AQ integration signal
        ff_hits = [kw for kw in FOREIGN_FIGHTER_KEYWORDS if _ER.phrase_in(kw, text)]
        if ff_hits:
            theatre_summary['foreign_fighter_signals'].append({
                'message': f"Foreign-fighter/ex-AQ integration signal: {ff_hits[0]}",
                'article': article.get('title', '')[:100],
                'published': pub_date if isinstance(pub_date, str) else '',
            })

        # Syria-into-Lebanon / Hezbollah-disarmament signal
        syrleb_hits = [kw for kw in SYRIA_LEBANON_KEYWORDS if _ER.phrase_in(kw, text)]
        if syrleb_hits:
            theatre_summary['syria_lebanon_signals'].append({
                'message': f"Syria-Lebanon / Hezbollah-disarm signal: {syrleb_hits[0]}",
                'article': article.get('title', '')[:100],
                'published': pub_date if isinstance(pub_date, str) else '',
            })

        # Specificity score
        spec_score, _ = _score_specificity(text)
        if spec_score > 0:
            theatre_summary['all_specificity_scores'].append(spec_score)

        # Reporting language check
        is_reporting_context = any(_ER.phrase_in(phrase, text) for phrase in REPORTING_LANGUAGE)

        # Multi-actor matching (v2.0 — all matched actors, not just first)
        matched_actors = []
        for actor_id in ACTORS:
            for kw in ACTOR_KEYWORDS.get(actor_id, []):
                if _ER.phrase_in(kw.lower(), text):
                    matched_actors.append(actor_id)
                    break

        if not matched_actors:
            continue

        for actor_id in matched_actors:
            ar = actor_results[actor_id]
            ar['statement_count'] += 1

            if spec_score > 0:
                ar['specificity_scores'].append(spec_score)

            # Spokesperson detection
            actor_info = ACTORS.get(actor_id, {})
            for sp in actor_info.get('spokespersons', []):
                if _ER.phrase_in(sp.lower(), text) and sp not in ar['spokespersons']:
                    ar['spokespersons'].append(sp)

            # Score vectors with reporting downgrade
            for level in range(5, 0, -1):

                # Factional
                for kw in FACTIONAL_TRIGGERS.get(level, []):
                    if _syria_trigger(kw, level, text, head, head_syria):
                        effective_level = level
                        if actor_id in REPORTING_ACTORS and level >= 3 and is_reporting_context:
                            effective_level = 2
                        effective_level = _decay_level(effective_level, _rec_w)
                        _dlevel = _decay_level(level, _rec_w)
                        if effective_level > ar['factional_score']:
                            ar['factional_score'] = effective_level
                            ar['escalation_history'].append({
                                'timestamp': pub_date if isinstance(pub_date, str) else '',
                                'level': effective_level,
                                'vector': 'factional',
                                'phrase': kw,
                            })
                        if _dlevel > theatre_summary['factional_max_level']:
                            theatre_summary['factional_max_level'] = _dlevel
                        _carried(actor_id, 'factional_score', effective_level, outlet)
                        _carried('theatre', 'factional_max_level', _dlevel, outlet)
                        break

                # Israeli strikes
                for kw in ISRAELI_STRIKE_TRIGGERS.get(level, []):
                    if _syria_trigger(kw, level, text, head, head_syria):
                        effective_level = level
                        if actor_id in REPORTING_ACTORS and level >= 3 and is_reporting_context:
                            effective_level = 2
                        effective_level = _decay_level(effective_level, _rec_w)
                        _dlevel = _decay_level(level, _rec_w)
                        if effective_level > ar['israeli_strike_score']:
                            ar['israeli_strike_score'] = effective_level
                        if _dlevel > theatre_summary['israeli_strike_max_level']:
                            theatre_summary['israeli_strike_max_level'] = _dlevel
                        _carried(actor_id, 'israeli_strike_score', effective_level, outlet)
                        _carried('theatre', 'israeli_strike_max_level', _dlevel, outlet)
                        break

                # ISIS
                for kw in ISIS_RESURGENCE_TRIGGERS.get(level, []):
                    if _syria_trigger(kw, level, text, head, head_syria):
                        effective_level = level
                        if actor_id in REPORTING_ACTORS and level >= 3 and is_reporting_context:
                            effective_level = 2
                        effective_level = _decay_level(effective_level, _rec_w)
                        _dlevel = _decay_level(level, _rec_w)
                        if effective_level > ar['isis_score']:
                            ar['isis_score'] = effective_level
                        if _dlevel > theatre_summary['isis_max_level']:
                            theatre_summary['isis_max_level'] = _dlevel
                        _carried(actor_id, 'isis_score', effective_level, outlet)
                        _carried('theatre', 'isis_max_level', _dlevel, outlet)
                        break

            # Top articles
            max_level = max(ar['factional_score'], ar['israeli_strike_score'], ar['isis_score'])
            if len(ar['top_articles']) < 5 or max_level >= 3:
                ar['top_articles'].append({
                    'title': article.get('title', '')[:120],
                    'url': article.get('url', ''),
                    'source': article.get('source', 'Unknown'),
                    'published': pub_date if isinstance(pub_date, str) else '',
                    'factional_level': ar['factional_score'],
                    'israeli_strike_level': ar['israeli_strike_score'],
                    'isis_level': ar['isis_score'],
                    'specificity_score': spec_score,
                })

        # Coordination signals
        # HTS + SNA coordinated against SDF
        if 'hts' in matched_actors and 'sna' in matched_actors:
            theatre_summary['coordination_signals'].append({
                'type': 'coordination',
                'message': 'HTS-SNA coordination signal — joint pressure on SDF',
                'article': article.get('title', '')[:100],
                'published': pub_date if isinstance(pub_date, str) else '',
            })

        # Iran proxies + ISIS co-occurrence
        if 'iran_proxies' in matched_actors and 'isis' in matched_actors:
            theatre_summary['coordination_signals'].append({
                'type': 'warning',
                'message': 'Iran proxy + ISIS co-occurrence — contested Deir ez-Zor',
                'article': article.get('title', '')[:100],
                'published': pub_date if isinstance(pub_date, str) else '',
            })

        # Israel + Hezbollah nexus signal
        if 'israel' in matched_actors and hezbollah_hits:
            theatre_summary['coordination_signals'].append({
                'type': 'nexus',
                'message': 'Israel-Hezbollah arms interdiction signal in Syria',
                'article': article.get('title', '')[:100],
                'published': pub_date if isinstance(pub_date, str) else '',
            })

    # Dec 24 2026, the shared evidence rule: a vector reaches L3 or higher only
    # when two different outlets carry it at that level; one outlet stops at L2.
    for (owner, vector), by_outlet in vector_outlets.items():
        held = _ER.corroborated_level(by_outlet)
        if owner == 'theatre':
            theatre_summary[vector] = min(theatre_summary[vector], held)
        else:
            actor_results[owner][vector] = min(actor_results[owner][vector], held)

    # Per-actor finalization
    for actor_id, ar in actor_results.items():
        ar['max_level'] = max(ar['factional_score'], ar['israeli_strike_score'], ar['isis_score'])
        ar['escalation_level'] = ar['max_level']
        ar['escalation_label'] = ESCALATION_LEVELS.get(ar['max_level'], {}).get('label', 'Baseline')
        ar['escalation_color'] = ESCALATION_LEVELS.get(ar['max_level'], {}).get('color', '#6b7280')

        # Static silence detection (Redis-backed in subsequent scans)
        actor_info = ACTORS[actor_id]
        baseline = actor_info.get('baseline_statements_per_week', 3)
        expected = baseline * (3 / 7.0)
        ar['silence_alert'] = ar['statement_count'] == 0 and expected >= 2

        # Actor specificity
        specs = ar.pop('specificity_scores', [])
        ar['specificity_score'] = round(sum(specs) / len(specs), 1) if specs else 0

    return actor_results, theatre_summary


# ============================================
# RHETORIC SCORE
# ============================================
def _calculate_rhetoric_score(actor_results, theatre_summary):
    factional = theatre_summary['factional_max_level']
    strikes   = theatre_summary['israeli_strike_max_level']
    isis      = theatre_summary['isis_max_level']

    raw = (factional * 14) + (strikes * 12) + (isis * 10)
    raw += min(len(theatre_summary['coordination_signals']) * 3, 12)
    raw += min(len(theatre_summary['druze_signals']) * 2, 8)
    raw += min(len(theatre_summary['hezbollah_nexus_signals']) * 2, 6)

    if actor_results.get('hts', {}).get('silence_alert'):
        raw += 5  # HTS silence = warning signal

    return min(raw, 100)


# ============================================
# MAIN SCAN (v2.0)
# ============================================
# ============================================================================
# PROJECTION NODE -- Syria is SPOKE #2 of the Erdogan wheel (Libya = spoke #1).
# This theater tracker WRITES what Turkey is DOING in Syria to the shared
# turkey:theater_footprints key. The Turkey tracker READS footprints across
# theaters to detect a coordinated projection playbook (convergence detector
# fires when >=2 theaters share an objective tag).
# DISTINCT from CROSSTHEATER_KEY['turkey'] (the swing-state READ below) and from
# fingerprint:turkey:* (Turkey writing ABOUT itself).
# Shared hard-power tags (drone_export / mercenary_flow / base_access) use the
# SAME names as the Libya spoke so the node can match objectives across theaters.
# ============================================================================
TURKEY_FOOTPRINTS_KEY = 'turkey:theater_footprints'
TURKEY_OBJECTIVE_TAGS = {
    'anti_pkk_sdf':    ['operation against sdf', 'anti-pkk', 'turkey strikes sdf',
                        'turkish operation northeast', 'pkk targets', 'turkey sdf offensive',
                        'tel rifaat', 'manbij operation', 'sdf disarm', 'ypg'],
    'safe_zone':       ['safe zone', 'buffer zone', 'security corridor',
                        'safe zone syria', 'turkish buffer'],
    'mercenary_flow':  ['syrian national army', 'sna deployment', 'turkish-backed factions',
                        'sna fighters', 'sna offensive'],
    'base_access':     ['turkish base syria', 'turkish military base', 'observation post',
                        'turkish outpost', 'turkish forces idlib'],
    'drone_export':    ['bayraktar', 'tb2', 'turkish drones', 'akinci syria', 'drone strike sdf'],
    'reconstruction':  ['reconstruction syria', 'turkey rebuild syria', 'voluntary return',
                        'refugee return syria', 'economic integration north syria'],
    'damascus_backing':['turkey new syria', 'ankara damascus', 'turkey backs sharaa',
                        'ankara backs', 'turkey backs damascus', 'turkish support damascus',
                        'erdogan syria government', 'turkey hts', 'sharaa', 'turkey damascus',
                        'new syrian government'],
}
TURKEY_MODE_BY_TAG = {
    'anti_pkk_sdf': 'hard_power', 'safe_zone': 'hard_power', 'mercenary_flow': 'hard_power',
    'base_access': 'hard_power', 'drone_export': 'hard_power',
    'reconstruction': 'economic',
    'damascus_backing': 'diplomatic',
}


def _write_turkey_footprint(result, articles):
    """
    PROJECTION NODE -- spoke #2. Write Turkey's Syria footprint to the shared
    turkey:theater_footprints key so the Turkey tracker reads it across theaters
    (Libya = spoke #1) to answer 'what is Erdogan up to?'.

    Folds BOTH the 'turkey' actor and its 'sna' proxy (Syrian National Army)
    into Turkey's footprint, since SNA activity IS Turkish hard-power projection.
    Schema: { ts, theater, level, top_phrases[], objective_tags[], mode }
    """
    try:
        actors = result.get('actors', {})
        tk  = actors.get('turkey', {})
        sna = actors.get('sna', {})
        level = max(tk.get('max_level', 0), sna.get('max_level', 0))

        tk_text = ''
        for src in (tk, sna):
            for art in src.get('top_articles', [])[:8]:
                tk_text += ' ' + (art.get('title', '') + ' ' + art.get('description', '')).lower()
        if not tk_text.strip():
            for art in articles:
                t = "%s %s" % (art.get('title', ''), art.get('description', ''))
                t = t.lower()
                if any(w in t for w in ('turkey', 'turkish', 'ankara', 'erdogan',
                                        'turkish-backed', 'sna ')):
                    tk_text += ' ' + t

        objective_tags = [tag for tag, kws in TURKEY_OBJECTIVE_TAGS.items()
                          if any(k in tk_text for k in kws)]

        mode = 'dormant'
        for pref in ('hard_power', 'economic', 'diplomatic'):
            if any(TURKEY_MODE_BY_TAG.get(t) == pref for t in objective_tags):
                mode = pref
                break

        top_phrases = []
        for src in (tk, sna):
            for art in src.get('top_articles', [])[:3]:
                ttl = art.get('title', '')
                if ttl and len(top_phrases) < 3:
                    top_phrases.append(ttl[:80])

        existing = _redis_get(TURKEY_FOOTPRINTS_KEY) or {}
        existing['syria'] = {
            'ts': datetime.now(timezone.utc).isoformat(),
            'theater': 'syria',
            'level': level,
            'top_phrases': top_phrases,
            'objective_tags': objective_tags,
            'mode': mode,
        }
        _redis_set(TURKEY_FOOTPRINTS_KEY, existing, ttl=24 * 3600)
        print("[Syria Rhetoric] \u2705 Turkey footprint written "
              "(level %s, mode %s, tags %s)" % (level, mode, objective_tags))
    except Exception as e:
        print("[Syria Rhetoric] Turkey footprint write error: %s" % e)


def _save_reason(headline, outlet, level, read=None, write=None):
    """The world page (level_jump.py) quotes the headline in Syria's last good scan. The shared level rule
    saves the first strong headline of the scan, before the flashpoint that set the level is named. On
    Dec 30 2026 it named a strike on a bus in Lebanon as the report behind Syria's L4."""
    try:
        import level_gate
        import scan_health
        key = scan_health._key('syria')
        memo = (read or level_gate._redis_get)(key)
        good = memo.get('good') if isinstance(memo, dict) else None
        if not headline or not isinstance(good, dict) or good.get('level') != level:
            return False
        memo['good'] = dict(good, headline=str(headline), outlet=str(outlet or ''))
        (write or level_gate._redis_set)(key, memo, scan_health.KEY_TTL)
        return True
    except Exception as e:
        print(f"[Syria Rhetoric] reason not saved: {str(e)[:80]}")
        return False


def run_syria_rhetoric_scan(days=3):
    """Full Syria rhetoric scan. v2.0: delta, specificity, baselines, cross-theater."""
    print(f"[Syria Rhetoric Scan] Starting v2.0 scan ({days}-day window)...")
    start = datetime.now(timezone.utc)

    week_only = []                      # 3 to 7 days old: for the flashpoints only
    articles = fetch_rhetoric_articles(days, week=week_only)
    # US spoke (Dec 24 2026): reads the articles above, no fetch of its own.
    try:
        import us_spoke_countries
        us_spoke_countries.run('syria', articles)
    except Exception as _us_err:
        print(f"[US spokes] syria skipped: {str(_us_err)[:80]}")
    # Armed-group lines (Dec 26 2026): Islamic State, al-Qaeda, Hizballah. The same articles, no fetch.
    try:
        import network_spokes
        network_spokes.run('syria', articles)
    except Exception as _net_err:
        print(f"[Network spokes] syria skipped: {str(_net_err)[:80]}")
    actor_results, theatre_summary = classify_articles(articles)
    # The six flashpoints (Dec 26 2026): the same articles plus the rest of the week, no fetch.
    flashpoints = {}
    try:
        flashpoints = syria_flashpoints.read(articles + _ER.fresh(week_only, 'Syria flashpoints')[0])
        print('[Syria flashpoints] ' + ', '.join('%s %s (%d)' % (l['id'], l['status'], l['outlets']) for l in flashpoints['lines']))
    except Exception as _fp_err:
        print(f"[Syria flashpoints] skipped: {str(_fp_err)[:80]}")

    # ── TRAJECTORY (Jul 25 2026) ──────────────────────────────────────
    # Syria carries FOUR hubs. Post-Assad it is the platform's clearest case
    # of a hub CONTRACTING -- Tartus and Khmeimim are the reference event for
    # what Russian withdrawal actually looks like, which is why the extra
    # vocabulary below is basing-specific.
    _trajectories = {}
    if _TRAJECTORY_AVAILABLE:
        try:
            _trajectories = _read_multi_hub(
                articles, hubs=['russia', 'turkey', 'iran', 'israel'], country='syria',
                extra_evidence={
                    'russia': {'contracting': {'basing_lost': [
                                   'evacuates tartus', 'tartus withdrawal',
                                   'khmeimim handover', 'leaves khmeimim',
                                   'naval facility vacated', 'lease not renewed']},
                               'expanding': {'new_basing': [
                                   'tartus renewed', 'khmeimim expanded',
                                   'russia retains base']}},
                    'iran':   {'contracting': {'corridor_severed': [
                                   'land bridge severed', 'corridor cut',
                                   'irgc withdraws', 'militia disbanded']}},
                    'turkey': {'expanding': {'new_basing': [
                                   'turkish base syria', 'buffer zone expanded',
                                   'joint training agreement']}},
                })
        except Exception as _e:
            print(f"[Syria Rhetoric] Trajectory read failed (non-fatal): {str(_e)[:110]}")

    max_factional = theatre_summary['factional_max_level']
    max_strikes   = theatre_summary['israeli_strike_max_level']
    max_isis      = theatre_summary['isis_max_level']
    # The site owner's rule of Dec 26 2026 (syria_flashpoints.USE_FOR_LEVEL): an event that two outlets
    # report this week raises its own reading, its actor and the country level.
    _fl = syria_flashpoints.for_level(flashpoints)
    max_factional = max(max_factional, _fl['vectors'].get('factional', 0))
    max_strikes   = max(max_strikes, _fl['vectors'].get('israeli_strike', 0))
    max_isis      = max(max_isis, _fl['vectors'].get('isis', 0))
    for _aid, _lv in _fl['actors'].items():
        _ar = actor_results.get(_aid)
        if _ar and _lv > _ar['max_level']:
            _ar['max_level'] = _ar['escalation_level'] = _lv
            _ar[{'israel': 'israeli_strike_score', 'isis': 'isis_score'}.get(_aid, 'factional_score')] = _lv   # the pill on its card
            _ar['escalation_label'] = ESCALATION_LEVELS[_lv]['label']
            _ar['escalation_color'] = ESCALATION_LEVELS[_lv]['color']
    max_level     = max(max_factional, max_strikes, max_isis)

    rhetoric_score = _calculate_rhetoric_score(actor_results, theatre_summary)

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
        'theatre': 'Syria',
        'theatre_score': rhetoric_score,
        'trajectories': _trajectories,
        'theatre_level': max_level,
        'theatre_escalation_level': max_level,
        'theatre_escalation_label': ESCALATION_LEVELS.get(max_level, {}).get('label', 'Unknown'),
        'theatre_escalation_color': ESCALATION_LEVELS.get(max_level, {}).get('color', '#6b7280'),
        'theatre_escalation_description': ESCALATION_LEVELS.get(max_level, {}).get('description', ''),
        # Vectors
        'factional_level': max_factional,
        'factional_label': ESCALATION_LEVELS.get(max_factional, {}).get('label', 'Baseline'),
        'israeli_strike_level': max_strikes,
        'israeli_strike_label': ESCALATION_LEVELS.get(max_strikes, {}).get('label', 'Baseline'),
        'isis_level': max_isis,
        'isis_label': ESCALATION_LEVELS.get(max_isis, {}).get('label', 'Baseline'),
        # v2.0 enriched
        'specificity_score': theatre_specificity,
        'delta': None,
        'silence_anomalies': [],
        'crosstheater_coordination': [],
        'hezbollah_nexus_count': len(theatre_summary['hezbollah_nexus_signals']),
        'gulf_contest_count': len(theatre_summary['gulf_contest_signals']),
        'foreign_fighter_count': len(theatre_summary['foreign_fighter_signals']),
        'syria_lebanon_count': len(theatre_summary['syria_lebanon_signals']),
        # Signals
        'actors': actor_results,
        'flashpoints': flashpoints,
        'coordination_signals': theatre_summary['coordination_signals'][:5],
        'druze_signals': theatre_summary['druze_signals'][:5],
        'hezbollah_nexus_signals': theatre_summary['hezbollah_nexus_signals'][:3],
        'gulf_contest_signals': theatre_summary['gulf_contest_signals'][:3],
        'foreign_fighter_signals': theatre_summary['foreign_fighter_signals'][:3],
        'syria_lebanon_signals': theatre_summary['syria_lebanon_signals'][:3],
        'scan_time_seconds': scan_time,
        'version': '2.1.0-syria-rhetoric',
    }

    # Dec 23 2026: the shared level rule (level_gate.py) has the last word on
    # the theatre level, before anything is cached or written for other
    # trackers: volume reaches L2; L3 needs changing rhetoric or converging
    # threads; L4+ needs two kinds of support. The raw level stays in
    # result['level_gate'].
    try:
        import level_gate
        result = level_gate.apply(result, 'syria', ladder=ESCALATION_LEVELS,
                                  floor=_fl['level'] or None, floor_reason=_fl['reason'], leader_news=articles)
        max_level = result.get('theatre_escalation_level', max_level)
        result['theatre_escalation_description'] = ESCALATION_LEVELS.get(max_level, {}).get('description', '')
    except Exception as _lg_err:
        print(f"[Syria Rhetoric] level gate skipped: {str(_lg_err)[:80]}")
    # The level sentence leads the page, so it also says that quiet is not the same as safe.
    try:
        _says = result.get('level_explainer') or {}
        # The flashpoint that holds the level is the reason, not the first story of an actor.
        if _says.get('sentence') and _fl['level'] >= 3 and max_level == _fl['level']:
            _says = dict(_says, headline=_fl['headline'], outlet=_fl['outlet'],
                         sentence="%s It's at L%d because %s." % (_says['sentence'].split(" It's at ")[0].split(' It stays at ')[0], max_level, _fl['reason']))
            result['level_explainer'] = _says
            _save_reason(_fl['headline'], _fl['outlet'], max_level)      # the world page quotes the same headline
        if _says.get('sentence') and max_level <= 2 and syria_flashpoints.QUIET_NOTE not in _says['sentence']:
            result['level_explainer'] = dict(_says, sentence=_says['sentence'] + ' ' + syria_flashpoints.QUIET_NOTE)
    except Exception as _qn_err:
        print(f"[Syria Rhetoric] quiet note skipped: {str(_qn_err)[:80]}")

    # Save to both keys
    _redis_set(RHETORIC_CACHE_KEY, result)
    _redis_set(RHETORIC_CACHE_KEY_LEGACY, result)
    _write_canonical_spoke_fingerprint(result)   # Rim Emission Pass

    # History snapshot
    try:
        snapshot = json.dumps({
            'ts':         datetime.now(timezone.utc).isoformat(),
            'score':      rhetoric_score,
            'level':      max_level,
            'label':      ESCALATION_LEVELS.get(max_level, {}).get('label', 'Unknown'),
            'factional':  max_factional,
            'strikes':    max_strikes,
            'isis':       max_isis,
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
            print(f"[Syria Rhetoric] 📈 History snapshot saved")
    except Exception as e:
        print(f"[Syria Rhetoric] History append error (non-fatal): {e}")

    # Actor baselines + silence anomalies
    baselines = _update_actor_baselines(actor_results)
    result['silence_anomalies'] = _detect_silence_anomalies(actor_results, baselines)

    # Delta
    result['delta'] = _compute_delta()

    # Cross-theater
    result['mediated_deescalation'] = _compute_mediated_deescalation(articles)
    _write_crosstheater_signal(result)
    result['crosstheater_coordination'] = _detect_crosstheater_coordination()

    # -- Turkey swing-state read (Jun 11 2026): Syria is Turkey's LEAD
    # INDICATOR vector -- Turkish escalation language about Syria has
    # historically preceded broader regional ambition. Read in its own lane.
    try:
        _tk = (_redis_get(CROSSTHEATER_KEY) or {}).get('turkey', {})
        result['turkey_syria_escalation'] = _tk.get('syria_escalation', 'normal')
        result['turkey_nato_divergence']  = _tk.get('nato_divergence', 'anchored')
        result['turkey_lebanon_vector']   = _tk.get('lebanon_vector', 'dormant')
    except Exception:
        result['turkey_syria_escalation'] = 'normal'
        result['turkey_nato_divergence']  = 'anchored'
        result['turkey_lebanon_vector']   = 'dormant'

    # Projection Node -- spoke #2: WRITE Turkey's Syria footprint (Libya = spoke #1).
    # Folds the SNA proxy in; node's convergence detector matches shared tags.
    _write_turkey_footprint(result, articles)

    # Signal interpretation -- So What, Red Lines, Historical Patterns
    if INTERPRETER_AVAILABLE:
        try:
            result['interpretation'] = syria_interpret_signals(result)
            best = result['interpretation']['historical_matches']
            best_pct = best[0]['similarity'] if best else 'none'
            low_sig = result['interpretation']['so_what'].get('low_signal_is_positive', False)
            iran_exp = result['interpretation']['so_what'].get('iran_expelled', False)
            print(f"[Syria Rhetoric] Interpreter: {result['interpretation']['red_lines']['breached_count']} red lines breached, "
                  f"best match: {best_pct}%"
                  f"{' | LOW-SIG-POSITIVE' if low_sig else ''}"
                  f"{' | IRAN-EXPELLED' if iran_exp else ''}")

            # v2.0: emit canonical top_signals[] for ME BLUF + GPI consumption
            if syria_build_top_signals:
                try:
                    result['top_signals'] = syria_build_top_signals(result)
                    print(f"[Syria Rhetoric] Built {len(result['top_signals'])} top_signals for BLUF/GPI")
                except Exception as e:
                    print(f"[Syria Rhetoric] build_top_signals error: {str(e)[:120]}")
                    result['top_signals'] = []
            else:
                result['top_signals'] = []
        except Exception as e:
            print(f"[Syria Rhetoric] Warning: Interpreter error (non-fatal): {e}")
            result['top_signals'] = []
    else:
        result['top_signals'] = []

    # Re-save with enriched fields
    _redis_set(RHETORIC_CACHE_KEY, result)
    _redis_set(RHETORIC_CACHE_KEY_LEGACY, result)
    _write_canonical_spoke_fingerprint(result)   # Rim Emission Pass

    print(f"[Syria Rhetoric] ✅ v2.0 complete in {scan_time}s — "
          f"Level: {result['theatre_escalation_label']} ({max_level}) | "
          f"Score: {rhetoric_score}/100 | "
          f"Specificity: {theatre_specificity}/10 | "
          f"Hezbollah nexus signals: {result['hezbollah_nexus_count']}")
    return result


def _bg_rhetoric_scan():
    global _rhetoric_running
    try:
        run_syria_rhetoric_scan()
    except Exception as e:
        print(f"[Syria Rhetoric] Background scan error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        with _rhetoric_lock:
            _rhetoric_running = False


def _start_periodic_scan(interval_hours=12):
    def _loop():
        time.sleep(120)  # Stagger startup -- give backend time to stabilize
        # Oct 18 2026 -- one instance runs this (instance_lock v1.1.0 leader;
        # the other Render instance serves pages and stands by).
        try:
            from instance_lock import my_turn as _my_turn
        except ImportError:
            _my_turn = lambda job: True   # no lock module: run (fail-open)
        while True:
            if not _my_turn('syria_rhetoric_scan'):
                continue
            try:
                run_syria_rhetoric_scan()
            except Exception as e:
                print(f"[Syria Rhetoric] Periodic scan error: {e}")
            time.sleep(interval_hours * 3600)
    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    print(f"[Syria Rhetoric] ✅ Periodic scan thread started ({interval_hours}h cycle)")


# ============================================
# ROUTE REGISTRATION
# ============================================
def register_syria_rhetoric_routes(app):

    _start_periodic_scan(interval_hours=12)

    @app.route('/api/rhetoric/syria', methods=['GET'])
    def syria_rhetoric():
        force = request.args.get('force', 'false').lower() == 'true'
        days  = int(request.args.get('days', 3))
        global _rhetoric_running

        if not force:
            # Try unified key first, fall back to legacy
            cached = _redis_get(RHETORIC_CACHE_KEY) or _redis_get(RHETORIC_CACHE_KEY_LEGACY)
            if cached and cached.get('timestamp'):
                try:
                    age = (datetime.now(timezone.utc) -
                           datetime.fromisoformat(cached['timestamp'])).total_seconds()
                    if age < RHETORIC_CACHE_TTL:
                        cached['cached'] = True
                        cached['cache_age_minutes'] = round(age / 60, 1)
                        return jsonify(cached)
                except Exception:
                    pass

            with _rhetoric_lock:
                if not _rhetoric_running:
                    _rhetoric_running = True
                    t = threading.Thread(target=_bg_rhetoric_scan, daemon=True)
                    t.start()

            return jsonify({
                'success': True,
                'cached': False,
                'scan_in_progress': True,
                'message': 'Syria rhetoric scan in progress. Refresh in 60 seconds.',
                'theatre': 'Syria',
                'theatre_score': 0,
                'theatre_escalation_level': 0,
                'theatre_escalation_label': 'Scanning...',
                'version': '2.1.0-syria-rhetoric',
            })

        result = run_syria_rhetoric_scan(days=days)
        return jsonify(result)

    @app.route('/api/rhetoric/syria/summary', methods=['GET'])
    def syria_rhetoric_summary():
        """Lightweight summary — v2.0: includes delta, specificity, silence_anomalies."""
        cached = _redis_get(RHETORIC_CACHE_KEY) or _redis_get(RHETORIC_CACHE_KEY_LEGACY)
        if cached:
            return jsonify({
                'success': True,
                # Core
                'theatre_score':            cached.get('theatre_score', 0),
                'theatre_level':            cached.get('theatre_level', cached.get('theatre_escalation_level', 0)),
                'theatre_escalation_level': cached.get('theatre_escalation_level', 0),
                'theatre_escalation_label': cached.get('theatre_escalation_label', 'Unknown'),
                'theatre_escalation_color': cached.get('theatre_escalation_color', '#6b7280'),
                'theatre_label':            cached.get('theatre_escalation_label', 'Unknown'),
                'theatre_color':            cached.get('theatre_escalation_color', '#6b7280'),
                # Vectors
                'factional_level':      cached.get('factional_level', 0),
                'factional_label':      cached.get('factional_label', 'Baseline'),
                'israeli_strike_level': cached.get('israeli_strike_level', 0),
                'israeli_strike_label': cached.get('israeli_strike_label', 'Baseline'),
                'isis_level':           cached.get('isis_level', 0),
                'isis_label':           cached.get('isis_label', 'Baseline'),
                # v2.0
                'specificity_score':      cached.get('specificity_score', 0),
                'delta':                  cached.get('delta'),
                'silence_anomalies':      cached.get('silence_anomalies', []),
                'druze_signals_count':    len(cached.get('druze_signals', [])),
                'hezbollah_nexus_count':  cached.get('hezbollah_nexus_count', 0),
                'total_articles':         cached.get('total_articles', 0),
                'timestamp':  cached.get('timestamp'),
                'scanned_at': cached.get('scanned_at', cached.get('timestamp', '')),
                'cached': True,
            })
        return jsonify({
            'success': False,
            'message': 'No cached data yet — scan in progress',
            'awaiting_scan': True,
        })

    @app.route('/api/rhetoric/syria/history', methods=['GET'])
    def syria_rhetoric_history():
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
                'theatre': 'Syria',
                'history_key': HISTORY_KEY,
                'count': len(entries),
                'entries': entries,
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    print("[Syria Rhetoric] ✅ v2.0 routes registered: "
          "/api/rhetoric/syria, /api/rhetoric/syria/summary, /api/rhetoric/syria/history")
