"""
Yemen (Houthi) Rhetoric Tracker — Asifah Analytics
'version': '2.3.0 - December 19 2026' (v2.3.0: ground-fronts vector, every matched actor credited,
 Saudi-campaign wording, Iran label is not coordination, Hezbollah/Iraqi co-mentions, empty-scan guard,
 canonical cache key; v2.2.0 Nov 1 2026 corroboration gate + target vectors)

Tracks escalation rhetoric from Ansar Allah (Houthis) and responses
from KSA, UAE, US, Israel across two primary threat vectors:

1. MARITIME THREAT — Red Sea / Bab el-Mandeb / Suez
2. DIRECT STRIKE THREAT — Israel, KSA, UAE, US bases

Also monitors:
- Somaliland/Horn of Africa for ground operation precursors
- KSA-Houthi ceasefire/negotiation signals
- STC-PLC tensions

Sources: Google News RSS (EN/AR) + Telegram (Houthi media, IDF, Red Sea OSINT, Israeli channels)

Registers on ME backend (asifah-backend.onrender.com)
Endpoint: GET /api/rhetoric/yemen
"""

import os
import re   # v2.2.0: corroboration + target matchers
import json
import threading
import time
import requests
try:
    import direct_feeds                 # Dec 27 2026: outlets' own feeds, read only when Google refuses a search
except Exception:
    direct_feeds = None
from datetime import datetime, timezone, timedelta
from flask import jsonify, request
import evidence_rules as _ER   # Dec 24 2026: fresh, whole words, two outlets (shared rules)
from strike_denials import without_denied_attack   # "the Houthis deny a missile attack" is not an attack
import pirate_story as _PS     # Dec 30 2026: a story about Somali pirates is not a Houthi act
import israel_strike as _IS    # Jan 1 2027: a Houthi strike on Israel, as the news words it
import sea_mines as _SM        # Jan 1 2027: who lays mines at sea, and a ship that hits one
import shipping_story as _SS   # Dec 31 2026: a story about drones alone is not a story about ships
import peace_mission as _PM    # Dec 24 2026: a peace / verifier mission is not escalation

# ── v2.1: Signal interpreter (so_what, red_lines, historical_matches) ──
# Optional — tracker continues to function if import fails (graceful degradation).
try:
    from yemen_signal_interpreter import (
        interpret_signals as _yemen_interpret_signals,
        build_top_signals as _yemen_build_top_signals,
    )
    _INTERPRETER_AVAILABLE = True
    print("[Yemen Rhetoric] Signal interpreter loaded (incl. build_top_signals v2.0)")
except ImportError as _e:
    print(f"[Yemen Rhetoric] ⚠️  Signal interpreter not available: {_e}")
    _yemen_interpret_signals = None
    _yemen_build_top_signals = None
    _INTERPRETER_AVAILABLE = False

# ============================================
# CONFIG
# ============================================
UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')

# Telegram integration — graceful fallback if unavailable
try:
    from telegram_signals import fetch_telegram_signals_yemen
    TELEGRAM_AVAILABLE = True
    print("[Yemen Rhetoric] ✅ Telegram signals available")
except ImportError:
    TELEGRAM_AVAILABLE = False
    print("[Yemen Rhetoric] ⚠️ Telegram signals not available — RSS only")

RHETORIC_CACHE_KEY  = 'yemen_rhetoric_cache'
CANONICAL_CACHE_KEY = 'rhetoric:yemen:latest'   # v2.3.0: platform-standard key, written alongside
RHETORIC_CACHE_TTL  = 13 * 3600  # 13h -- covers 12h scan cycle + 1h buffer

_rhetoric_running = False
_rhetoric_lock    = threading.Lock()


# ============================================
# ACTORS
# ============================================
ACTORS = {
    'houthis': {
        'name': 'Ansar Allah (Houthis)',
        'flag': '🟢',
        'color': '#16a34a',
        'role': 'Threat Actor',
    },
    'usa': {
        'name': 'United States',
        'flag': '🇺🇸',
        'color': '#1d4ed8',
        'role': 'Counter-Houthi',
    },
    'israel': {
        'name': 'Israel',
        'flag': '🇮🇱',
        'color': '#2563eb',
        'role': 'Houthi Target',
    },
    'ksa': {
        'name': 'Saudi Arabia',
        'flag': '🇸🇦',
        'color': '#15803d',
        'role': 'Coalition Lead',
    },
    'uae': {
        'name': 'UAE',
        'flag': '🇦🇪',
        'color': '#0369a1',
        'role': 'Coalition Partner',
    },
    'iran': {
        'name': 'Iran',
        'flag': '🇮🇷',
        'color': '#b91c1c',
        'role': 'Houthi Patron',
    },
    # v2.3.0 Dec 19 2026: the side the Houthis are fighting on the ground
    'yemen_govt': {
        'name': 'Yemeni Government (PLC) Forces',
        'flag': '🇾🇪',
        'color': '#0f766e',
        'role': 'Ground Opponent',
    },
}


# ============================================
# ESCALATION LADDER
# ============================================
ESCALATION_LEVELS = {
    0: {'label': 'Monitoring',       'color': '#6b7280'},
    1: {'label': 'Rhetoric',         'color': '#3b82f6'},
    2: {'label': 'Warning',          'color': '#f59e0b'},
    3: {'label': 'Direct Threat',    'color': '#f97316'},
    4: {'label': 'Attack Declared',  'color': '#ef4444'},
    5: {'label': 'Active Strike',    'color': '#7c3aed'},
}


# ============================================
# KEYWORD TRIGGERS
# ============================================

# Vector 1: Maritime
# Vector 1: Maritime / Bab el-Mandeb / Red Sea
# Depth-matched to Iran-Hormuz tracker. Tracks:
# - Strike actions (vessels hit/sunk/seized)
# - Mining / mine-laying language (the friction-tax escalation)
# - Closure declarations / exclusion zones
# - Specific ship/cargo classes targeted
# - Insurance market signals
# Jan 1 2027: sea mines are read by sea_mines.py, no longer by phrases here ("deny" and "cleared" count).
MARITIME_TRIGGERS = {
    5: [  # Active Strike — vessel struck / sunk / seized
        'sank', 'ship sunk', 'tanker sunk', 'vessel sunk',
        'destroyed vessel', 'tanker destroyed', 'ship destroyed',
        'vessel seized', 'ship seized', 'crew taken', 'crew kidnapped',
        'port struck', 'hodeidah hit', 'al-hudaydah struck',
        'shipping lane closed', 'red sea closed',
        'lng carrier hit', 'container ship sunk', 'bulk carrier hit',
        'ارسلنا الصاروخ',  # "We sent the missile" Arabic
        'استهدفنا السفينة',  # "We targeted the ship"
        # v1.3.0 operational Arabic
        'أغرقنا السفينة',      # "we sank the ship"
        'تم استهداف السفينة',  # "the ship was targeted"
        'إصابة السفينة',       # "the ship was hit"
        'إصابة مباشرة',        # "direct hit"
    ],
    4: [  # Attack Declared / In Progress / Mining
        'launching attack', 'firing on', 'drone strike ship',
        'missile hits ship', 'anti-ship missile fired',
        'targeted vessel', 'attacking ship', 'engaged vessel',
        'bab el-mandeb closure', 'bab el mandab closure',
        'red sea blockade declared', 'naval blockade activated',
        'shoot and kill small boats', 'small boat threat red sea',
        'attack on us navy', 'targeting us warship',
        'سنغرق السفن',  # "We will sink ships"
        'حصار البحر الأحمر',  # "Red Sea blockade"
        # v1.3.0 operational Arabic — the vocabulary of an actual announcement
        'بيان القوات المسلحة اليمنية',  # "statement of the Yemeni Armed Forces"
        'عملية عسكرية',                 # "military operation"
        'عملية نوعية',                  # "qualitative operation" — their term for a significant strike
        'زورق مفخخ',                    # explosive boat / USV
        'صاروخ بحري',                   # naval/anti-ship missile
        'طائرة مسيرة',                  # drone
        'مسيرات',                       # drones (plural)
        'سفينة إسرائيلية',              # Israeli ship
        'سفينة أمريكية',                # American ship
        'سفينة بريطانية',               # British ship
        'حاملة الطائرات',               # aircraft carrier
        'مدمرة أمريكية',                # American destroyer
    ],
    3: [  # Direct Threat — named targets, time-bounded
        'will target ships', 'will sink',
        'threaten shipping', 'threaten to close',
        'close the strait', 'block bab el-mandeb', 'block bab el mandab',
        'ban israeli ships', 'ban us ships', 'ban uk ships',
        'all ships warned', 'maritime exclusion zone',
        'houthi naval operation', 'houthi naval forces',
        'target lng carriers', 'target oil tankers',
        'no safe passage', 'passage denied',
        'سنستهدف السفن',  # "We will target ships"
        # v1.3.0
        'ميناء إيلات',              # Port of Eilat
        'أم الرشراش',               # Umm al-Rashrash — the Arabic name axis media uses for Eilat
        'الملاحة الإسرائيلية',       # "Israeli shipping"
        'السفن المرتبطة بإسرائيل',   # "ships linked to Israel"
        'منع الملاحة',              # "prevent navigation"
    ],
    2: [  # Warning / Market Signal / Friction Tax
        'red sea warning', 'shipping risk elevated', 'vessels advised',
        'insurance premiums surge', 'war risk premium',
        'rerouting via cape', 'cape of good hope reroute',
        'avoid red sea', 'gulf of aden alert',
        'maersk suspends', 'hapag-lloyd suspends', 'cma cgm suspends',
        'shipping companies pause', 'cargo diverted',
        'lloyd\'s war risk', 'p&i club warning',
        'qatar lng disrupted', 'lng route disrupted',
        'oman gulf rerouting',
    ],
    1: [  # Background / Geographic Mention
        'red sea', 'bab el-mandeb', 'bab el mandab', 'suez',
        'shipping lane', 'houthi naval', 'maritime', 'vessel', 'tanker',
        'gulf of aden', 'arabian sea', 'hodeidah port',
        'البحر الأحمر',  # "Red Sea"
        'باب المندب',  # "Bab el-Mandeb"
        # v1.3.0 geographic background
        'خليج عدن',        # Gulf of Aden
        'ميناء الحديدة',   # Hodeidah port
        'البحر العربي',    # Arabian Sea
    ],
}

# Vector 2: Direct Strike
DIRECT_STRIKE_TRIGGERS = {
    5: [  # Active Strike
        'missile hits tel aviv', 'strike on eilat', 'attack on riyadh',
        'hit abu dhabi', 'us base struck', 'carrier attacked',
        'ballistic missile hits', 'drone hits israel',
        # v2.3.0 Dec 19 2026: the Saudi campaign as wires word it (AJ, AP,
        # Reuters, Dec 3-17). Before this, 1 of 10 such headlines scored.
        'missile attack on riyadh', 'houthi attack on saudi', 'missile hits riyadh',
        'tower in riyadh', 'attack on saudi power plant', 'saudi power plant',
        'aramco headquarters', 'struck aramco', 'kingdom tower', 'faisaliah tower',
        'اعتداء على الرياض',    # "attack on Riyadh"
        # v1.3.0 Arabic — strike confirmation language
        'صاروخ باليستي',        # ballistic missile
        'استهدفنا تل أبيب',     # "we targeted Tel Aviv"
        'العمق الإسرائيلي',     # "the Israeli depth/interior"
        'أصاب الهدف',           # "hit the target"
        # v1.3.0 Hebrew — Israeli reporting of an impact from Yemen
        'שיגור מתימן',
        'טיל מתימן',
        'נפילה באילת',          # "impact in Eilat"
    ],
    4: [  # Attack Declared
        'launching missiles at israel', 'firing at saudi', 'targeting uae',
        'attack on us forces', 'strike us base', 'houthi fires ballistic',
        # v2.3.0 Dec 19 2026: launches at Saudi Arabia, intercepted or claimed
        'fired by houthi', 'missiles downed over saudi', 'intercepts houthi',
        'intercepted and destroyed', 'ballistic missiles toward', 'ballistic missiles at saudi',
        'claim attacks on', 'claims attacks on', 'claim attack on', 'claims attack on',
        'missiles at saudi', 'drones at saudi', 'eastern province',
        'اعتراض صاروخ',          # "interception of a missile"
        'اعتراض وتدمير',         # "intercepted and destroyed" (coalition wording)
        'ansar allah launches', 'houthi operation against',
        # v1.3.0 Arabic — declaration language
        'أطلقنا صاروخ',          # "we launched a missile"
        'بيان عسكري',            # "military statement"
        'عملية عسكرية',          # "military operation"
        'صاروخ فرط صوتي',        # hypersonic missile
        'طائرة مسيرة على إسرائيل',
        # v1.3.0 Hebrew — Israeli alert reporting
        'אזעקות בדרום',          # "sirens in the south"
        'כטב"ם מתימן',           # "UAV from Yemen"
    ],
    3: [  # Direct Threat
        'will strike israel', 'threatens tel aviv', 'target eilat',
        'target riyadh', 'threaten abu dhabi', 'us bases in range',
        'carrier in crosshairs', 'attack is coming',
        # v2.3.0 Dec 19 2026: named-building threats and evacuation warnings
        # (Saree, Dec 8: Kingdom Tower a "legitimate target")
        'legitimate target', 'evacuate the', 'riyadh towers', 'threaten to hit riyadh',
        'threatens to hit riyadh', 'threaten riyadh', 'threatens riyadh',
        'هدف مشروع',           # "legitimate target"
        'إخلاء برج',           # "evacuate the tower"
        # Cross-theater: retaliation on Israel framed as response for Lebanon (operational intent)
        'retaliate for lebanon', 'avenge lebanon', 'strike israel for lebanon',
        'attack israel over lebanon', 'respond to aggression on lebanon',
        'support operations lebanon', 'isnad lebanon',
        # v1.3.0 Arabic — named targets
        'ميناء إيلات',      # Port of Eilat
        'أم الرشراش',       # Umm al-Rashrash — Arabic name for Eilat used by axis media
        'سنستهدف',          # "we will target"
        'تل أبيب',          # Tel Aviv
        'إسناد لبنان',  # "support operations for Lebanon" (military support framing)
        'نصرة للبنان',  # "in support of / coming to the aid of Lebanon"
        'رداً على العدوان على لبنان',  # "in response to the aggression on Lebanon"
        'ردا على العدوان على لبنان',  # variant without hamza diacritic
    ],
    2: [  # Warning
        'ready to strike', 'on standby', 'prepared to attack',
        'military option', 'escalation warning', 'final warning',
        'houthi ultimatum',
        # Cross-theater: unity-of-fronts doctrine invoked (escalation framework active)
        'unity of fronts', 'unity of arenas', 'unity of the fronts',
        'وحدة الساحات',  # "unity of the fronts/arenas" — the doctrine itself
        # v1.3.0 Arabic — posture / warning
        'جاهزون',        # "we are ready"
        'الرد قادم',     # "the response is coming"
        'تحذير أخير',    # "final warning"
        'بنك الأهداف',   # "target bank"
    ],
    1: [  # Rhetoric
        'resistance', 'axis of resistance', 'solidarity with iran',
        'support palestine', 'down with america', 'death to israel',
        # Cross-theater: generic solidarity sentiment for Lebanon
        'solidarity with lebanon', 'support lebanon', 'stand with lebanon',
        'دعم لبنان',  # "support Lebanon"
        'التضامن مع لبنان',  # "solidarity with Lebanon"
        # v1.3.0 Arabic — standing slogans (background register, not escalation)
        'الموت لإسرائيل',   # "death to Israel"
        'الموت لأمريكا',    # "death to America"
        'محور المقاومة',    # "axis of resistance"
    ],
}

# Somaliland/Ground Operation Precursor
SOMALILAND_TRIGGERS = {
    3: [
        'israeli troops somaliland', 'us forces somaliland',
        'military base berbera', 'idf horn of africa',
        'socotra military', 'perim island troops',
    ],
    2: [
        'somaliland israel', 'israel berbera', 'us somaliland',
        'socotra deployment', 'djibouti expansion',
        'camp lemonnier buildup',
    ],
    1: [
        'somaliland', 'berbera', 'socotra', 'perim island',
        'horn of africa', 'djibouti',
    ],
}

# Conditional Threats — "if X then Y" tripwire language
# Vector: Migration / Population Movement
# Yemenis moving INTO Oman = humanitarian / safety pressure (people fleeing)
# Yemenis moving OUT of Oman = potentially concerning (return to Yemen,
#   or onward movement signaling something changed)
# Tracks the Oman corridor as a stability pressure indicator.
MIGRATION_TRIGGERS = {
    5: [  # Major surge / forced mass movement
        'mass exodus yemen', 'yemenis flee in thousands',
        'oman closes border yemen', 'yemen-oman border crisis',
        'humanitarian corridor collapsed',
    ],
    4: [  # Significant flow / crisis indicator
        'yemenis cross into oman', 'yemenis fleeing to oman',
        'yemen refugees oman surge', 'mhd al-mazyunah influx',
        'al-ghaydah border crossing surge', 'yemenis seeking refuge oman',
        'yemen humanitarian collapse',
    ],
    3: [  # Notable movement / pattern shift
        'yemenis arriving oman', 'oman receives yemeni refugees',
        'yemen displacement increase', 'idp surge yemen',
        'yemenis return from oman', 'reverse migration yemen',
        'yemen-oman migration', 'salalah yemen refugees',
    ],
    2: [  # Awareness / monitoring
        'yemen displacement', 'yemen refugee', 'yemeni refugees',
        'oman yemeni population', 'humanitarian situation yemen',
        'yemen idp', 'displaced yemenis',
        'لاجئين يمنيين',  # "Yemeni refugees"
        'النازحين اليمنيين',  # "Displaced Yemenis"
    ],
    1: [  # Background mention
        'yemen oman border', 'oman yemen', 'al-mazyunah',
        'al-ghaydah', 'mahra governorate', 'salalah',
    ],
}


# Vector: Migration / Population Movement (BIDIRECTIONAL)
# Yemen has two opposing migration pressures:
#   OUTBOUND  (Yemen → Oman/Saudi) = escalatory — people fleeing instability
#   RETURNING (Oman/Saudi → Yemen) = de-escalatory — confidence in stability returning
# Net effect contributes to rhetoric score. Same pattern can be applied to Syria,
# Sudan, Lebanon, and other unstable theaters.

MIGRATION_OUT_TRIGGERS = {
    5: [  # Mass exodus / forced movement
        'mass exodus yemen', 'yemenis flee in thousands',
        'oman closes border yemen', 'yemen-oman border crisis',
        'humanitarian corridor collapsed', 'yemenis trapped at border',
        'saudi yemen border surge',
        'هروب جماعي من اليمن',  # "Mass flight from Yemen"
    ],
    4: [  # Significant outbound flow
        'yemenis cross into oman', 'yemenis fleeing to oman',
        'yemen refugees oman surge', 'al-mazyunah influx',
        'al-ghaydah border crossing surge', 'yemenis seeking refuge oman',
        'yemen humanitarian collapse', 'yemenis flee to saudi',
        'idp surge yemen', 'displacement spike yemen',
        'يمنيون يفرون',  # "Yemenis flee"
        'نزوح جماعي',  # "Mass displacement"
    ],
    3: [  # Notable outbound movement
        'yemenis arriving oman', 'oman receives yemeni refugees',
        'yemen displacement increase', 'yemenis seek asylum oman',
        'yemen idp camps growing', 'yemenis cross border',
        'salalah yemen refugees',
        'لاجئون يمنيون جدد',  # "New Yemeni refugees"
    ],
    2: [  # Awareness / monitoring (outbound)
        'yemen displacement', 'yemen refugee', 'yemeni refugees',
        'oman yemeni population', 'humanitarian situation yemen worsens',
        'yemen idp', 'displaced yemenis',
        'لاجئين يمنيين',  # "Yemeni refugees"
        'النازحين اليمنيين',  # "Displaced Yemenis"
    ],
    1: [  # Background outbound mention
        'yemen oman border', 'oman yemen border', 'al-mazyunah',
        'al-ghaydah', 'mahra governorate', 'salalah refugees',
    ],
}

MIGRATION_RETURN_TRIGGERS = {
    5: [  # Mass return / large-scale repatriation
        'mass return yemen', 'yemenis return in thousands',
        'large-scale repatriation yemen', 'yemenis go home',
        'refugees return yemen', 'organized return yemen',
        'عودة جماعية لليمن',  # "Mass return to Yemen"
    ],
    4: [  # Significant return flow
        'yemenis return from oman', 'reverse migration yemen',
        'yemenis return from saudi', 'unhcr facilitates return yemen',
        'iom yemen return', 'voluntary return yemen',
        'displaced yemenis return home',
        'يمنيون يعودون',  # "Yemenis return"
    ],
    3: [  # Notable return / pattern shift
        'yemen returnees increase', 'yemenis returning home',
        'oman yemenis go back', 'pilot return yemen',
        'idp return yemen', 'returnee assistance yemen',
        'يمنيون يرجعون',  # "Yemenis return back"
    ],
    2: [  # Awareness / early signals
        'yemen return planning', 'return assessment yemen',
        'conditions for return yemen', 'yemen reconstruction',
        'reintegration yemen',
    ],
    1: [  # Background return mention
        'yemen return', 'returnees yemen', 'home yemen',
    ],
}


CONDITIONAL_TRIGGERS = {
    3: [
        'if the strikes continue', 'if israel attacks', 'if us forces',
        'should the aggression', 'any attack on iran will', 'if the blockade',
        'we will respond if', 'in the event of', 'if they dare',
        'should they attempt', 'if hodeida is struck', 'if yemen is targeted',
        # Cross-theater conditional: Israel action in Lebanon as the tripwire
        'if israel attacks lebanon', 'if israel strikes lebanon',
        'should israel continue in lebanon', 'any attack on lebanon will',
        'إذا هاجمت إسرائيل لبنان',  # "if Israel attacks Lebanon"
    ],
    2: [
        'we reserve the right', 'all options on the table',
        'prepared to respond', 'will not hesitate', 'if provoked',
        'conditional ceasefire', 'unless the bombing stops',
        'if negotiations fail', 'if demands are not met',
    ],
    1: [
        'unless', 'provided that', 'on condition',
        'should the situation', 'in response to',
    ],
}

# KSA-Houthi Ceasefire Signals
# Vector: Diplomatic Track (de-escalation — REDUCES pressure)
# Same canonical pattern as Lebanon/Iran trackers. Tracks Yemen/Houthi-specific
# diplomatic channels: KSA-Houthi talks (Riyadh), UN mediator (Grundberg),
# Oman shuttle diplomacy, US-Houthi back channels.
DIPLOMATIC_TRIGGERS = {
    5: [  # Agreement reached / signed
        'ceasefire agreement signed yemen', 'yemen peace deal signed',
        'houthi saudi agreement signed', 'yemen war ends',
        'red sea ceasefire signed', 'houthi truce signed',
        'roadmap signed yemen', 'comprehensive ceasefire yemen',
    ],
    4: [  # Active negotiations / direct talks
        'houthi saudi direct talks', 'riyadh houthi delegation',
        'houthi saudi second round', 'saudi yemen framework',
        'us houthi back channel', 'us houthi talks',
        'oman houthi shuttle', 'oman mediates yemen',
        'grundberg meets houthi', 'un envoy houthi talks',
        'yemen ceasefire framework', 'yemen roadmap discussions',
        'houthi delegation muscat', 'houthi delegation riyadh',
        'مفاوضات مباشرة الحوثي',  # "Direct Houthi negotiations"
    ],
    3: [  # Mediator activity
        'oman mediates houthi', 'oman brokers yemen',
        'un envoy yemen', 'grundberg yemen', 'special envoy yemen',
        'saudi mediates yemen', 'kuwait mediates yemen',
        'houthi political committee saudi',
        'us envoy yemen', 'lenderking yemen',
        'extends yemen ceasefire', 'yemen ceasefire extension',
        'houthi prisoner exchange', 'prisoner swap yemen',
        'وساطة عمانية اليمن',  # "Omani mediation Yemen"
    ],
    2: [  # Diplomatic push
        'peace talks yemen', 'ceasefire negotiations yemen',
        'houthi saudi talks', 'diplomatic solution yemen',
        'yemen negotiations', 'un mediator yemen',
        'ksa yemen diplomacy', 'tehran offers yemen mediation',
        'houthi open to talks', 'saudi open to yemen talks',
        'مفاوضات اليمن',  # "Yemen negotiations"
    ],
    1: [  # Background mentions
        'ceasefire', 'truce', 'yemen dialogue', 'yemen talks',
        'yemen diplomacy', 'yemen peace', 'roadmap',
        'وقف اطلاق النار',  # "ceasefire"
    ],
}

# ============================================
# v2.3.0 (Dec 19 2026): GROUND FRONTS VECTOR
# ============================================
# Yemen's own war. Since Aug 2026 the Houthis and government forces have
# fought on Taiz, Marib, al-Jawf, Lahij and the Red Sea coast; Taiz city has
# been encircled since Oct 2026. v2.2 had no vector for any of it, so the
# tracker read the Red Sea and the Saudi strikes and missed the ground war.
GROUND_TRIGGERS = {
    5: [  # A city or district changes hands
        'fall of taiz', 'taiz falls', 'capture taiz', 'captured taiz', 'seize taiz', 'seized taiz',
        'fall of marib', 'marib falls', 'capture marib', 'captured marib',
        'capture aden', 'enter aden', 'storm taiz', 'stormed taiz',
        'سقوط تعز', 'سقوط مأرب', 'اقتحام تعز',
    ],
    4: [  # An offensive or assault under way
        'offensive on taiz', 'taiz offensive', 'attack on taiz', 'assault on taiz',
        'houthi attack on the city', 'attempt to storm', 'houthi offensive',
        'marib offensive', 'assault on marib', 'offensive in marib',
        'toward aden', 'towards aden', 'operations against aden', 'dawn of yemen',
        'هجوم حوثي', 'هجوم على تعز', 'محاولة اقتحام',
    ],
    3: [  # Fighting, siege, front-line clashes
        'besieged taiz', 'siege of taiz', 'taiz siege', 'clash in taiz', 'clashes in taiz',
        'fighting in taiz', 'fighting near taiz', 'fighting escalates in yemen',
        'fighting in marib', 'clashes in marib', 'jabal sabr', 'jabal habashi',
        'al-jawf front', 'lahj front', 'lahij front', 'houthis clash',
        'حصار تعز', 'معارك تعز', 'جبهات تعز', 'اشتباكات في تعز', 'اشتباكات في مأرب',
    ],
    2: [  # Mobilisation and reinforcement
        'general mobilization', 'general mobilisation', 'reinforcements',
        'troops massing', 'tribal fighters', 'homeland shield', 'giants brigades',
        'التعبئة العامة', 'تعزيزات عسكرية',
    ],
    1: [  # Front names in the news
        'taiz', 'marib', 'al-jawf', 'lahj', 'lahij', 'dhale', 'mokha', 'dhubab',
        'تعز', 'مأرب', 'الجوف', 'لحج', 'الضالع',
    ],
}

# Dec 28 2026: "Marib city falls to the Houthis" and "Houthis seize control of Marib city" on three outlets
# read as L1, because the L5 list above knows only fixed phrases. The headline has to tell it as done, so a
# plan, an attempt, a fear, a denial or one side's own claim does not count. Two outlets, for the same city.
_CITIES = (('Marib', r"ma'?a?rib"), ('Taiz', r"ta'?izz?"), ('Aden', r"aden"), ('Hodeidah', r"(?:al[- ])?hod?eid\w*|(?:al[- ])?hudayda\w*"), ('Mukalla', r"(?:al[- ])?mukalla"),
           ('Mokha', r"mokha|mocha|al[- ]makha"), ('Sanaa', r"sana'?a"), ('Saada', r"sa'?ada"), ('Seiyun', r"se[iy]y?[ou]un|sayun"), ('Ataq', r"ataq"), ('Lahij', r"lahi?j"),
           ('Dhale', r"(?:al[- ])?dhale|(?:al[- ])?dali'?"), ('Hazm', r"(?:al[- ])?hazm"))
_NOT_TAKEN = re.compile(r"\b(?:could|may|might|would|will|if|unless|fears?|feared|risks?|threat\w*|warns?|warned|attempts?|attempted|try|tries|tried|trying|bid|push|plans?|planned|aims?|vows?|vowed|"
                        r"fail\w*|foil\w*|repel\w*|repuls\w*|thwart\w*|den(?:y|ies|ied)|reject\w*|prevent\w*|claim\w*|say they|not|no|never|hasn't|almost|nearly|close to|on the (?:brink|verge|edge)|brink|before|"
                        r"battle for|fight for|to (?:seize|capture|take|retake|storm|enter)|years? (?:after|since|ago|on)|anniversary|remember\w*|how|why|since (?:it|the city) fell|when)\b", re.I)
_PLACE_TAIL = r"(?![- ](?:based|born|native|oil|gas|dam|province|governorate|airport|road|highway|port|front|frontline|outskirts|residents|commander|governor|refinery|tribes|camp|prison|district|bank|shipments?))"
_TAKES = (r"(?:seiz(?:e|es|ed)|captur(?:e|es|ed)|overr[au]ns?|retak(?:e|es)|retook|recaptur(?:e|es|ed)|conquer(?:s|ed)?|(?:seiz(?:e|es|ed)|tak(?:e|es)|took|gain(?:s|ed)?|win|wins|won|regain(?:s|ed)?|has|have) "
          r"(?:full |complete |total )?control (?:of|over)|tak(?:e|es) over|took over|tak(?:e|es)|took)")
_CITY_RX = tuple((name, re.compile(
    r"\b%s (?:the )?(?:(?:strategic|key|besieged|oil-rich|southern|northern|port|government-held|yemeni|yemen's|entire) ){0,2}(?:city of |town of |port city of )?(?:%s)\b(?: city)?%s"
    r"|\b(?:%s)(?:'s)?(?: city)? (?:falls|fell|has fallen|have fallen|falling to|is (?:now )?under (?:full )?(?:houthi|government) control|(?:is|was|has been )?(?:seized|captured|overrun|taken|retaken|recaptured) by|in houthi hands)\b"
    r"|\bfall of (?:%s)\b" % (_TAKES, rx, _PLACE_TAIL, rx, rx), re.I)) for name, rx in _CITIES)


def city_taken(head):
    """The city that this headline says has changed hands, or ''."""
    head = str(head or '').replace('\u2019', "'")
    if _NOT_TAKEN.search(head) or head.rstrip().endswith('?'):
        return ''
    return next((name for name, rx in _CITY_RX if rx.search(head)), '')


def _taken_cities(articles):
    """The headlines (lower case) of a city that two or more outlets report as taken."""
    by_city = {}
    for a in articles:
        head = _ER.headline_of(a)
        city = city_taken(head)
        if city:
            by_city.setdefault(city, []).append((head.lower(), a))
    import war_floor
    return {h: city for city, rows in by_city.items() if war_floor.news_act([a for _, a in rows], city_taken) for h, _ in rows}


# Labels wire copy attaches to the Houthis. Removed before the Iran test so a
# label is never counted as Iran-Houthi coordination.
_IRAN_LABELS = ('iran-backed', 'iranian-backed', 'iran backed', 'iran-aligned',
                'iran-allied', 'axis of resistance')

# Other Iran-aligned groups. A Houthi story that names one is listed as a
# co-mention for the reader to check, never scored as coordination by itself.
PROXY_KEYWORDS = {
    'hezbollah':      ['hezbollah', 'hizballah', 'hizbullah', 'حزب الله'],
    'iraqi_militias': ['kataib hezbollah', 'kata\'ib hezbollah', 'islamic resistance in iraq',
                       'popular mobilization', 'nujaba', 'المقاومة الإسلامية في العراق',
                       'كتائب حزب الله', 'الحشد الشعبي'],
}

# Actor-keyword mapping
ACTOR_KEYWORDS = {
    'houthis': [
        'houthi', 'ansar allah', 'ansarallah', 'abdulmalik al-houthi',
        'hussein al-houthi', 'houthi spokesman', 'houthi military',
        'yahya saree', 'houthi navy', 'houthi air force',
        'الحوثي', 'أنصار الله',
        # v1.3.0 Arabic operational vocabulary. Primary Houthi channels
        # (al-Masirah, Ansar Allah, SABA) publish in Arabic first; without
        # these the tracker sees Yemen discussing Lebanon but misses Yemen
        # announcing a strike.
        'يحيى سريع',                      # Yahya Saree — his communique IS the announcement
        'المتحدث باسم القوات المسلحة',     # "armed forces spokesman"
        'القوات المسلحة اليمنية',          # self-designation (NOT "Houthi")
        'عبدالملك الحوثي',                 # Abdulmalik al-Houthi
        'جماعة أنصار الله',                # "the Ansar Allah group"
        'أنصار الله اليمن',
    ],
    'usa': [
        'centcom', 'us military', 'us navy', 'pentagon', 'us strikes yemen',
        'american forces', 'uss ', 'carrier strike group', 'us airstrike yemen',
        'operation prosperity guardian',
    ],
    'israel': [
        'israel', 'idf', 'israeli', 'tel aviv', 'eilat', 'haifa',
        'israel responds', 'israel retaliates', 'אנסאר אללה',
        # v1.3.0 Hebrew. YEMEN_CHANNELS carries AbuAliExpress and kann_news,
        # both Hebrew-language; previously only one Hebrew token existed here,
        # so that content ingested and matched nothing.
        'חותים',            # "Houthis"
        'תימן',             # "Yemen"
        'שיגור מתימן',      # "launch from Yemen"
        'טיל מתימן',        # "missile from Yemen"
        'כטב"ם',            # UAV — the standard Hebrew media abbreviation
        'אילת',             # Eilat
        'ים סוף',           # Red Sea
        'ספינה',            # ship
        'נמל אילת',         # Port of Eilat
    ],
    'ksa': [
        'saudi', 'riyadh', 'ksa', 'kingdom of saudi', 'arab coalition',
        'saudi-led coalition', 'mbs', 'saudi airstrike',
    ],
    'uae': [
        'uae', 'abu dhabi', 'dubai', 'emirati', 'emirates',
        'uae forces', 'stc', 'southern transitional',
    ],
    'iran': [
        'iran', 'irgc', 'tehran', 'iranian', 'iranian support',
        'iran weapons', 'iran-backed', 'axis of resistance',
    ],
    # v2.3.0 Dec 19 2026
    'yemen_govt': [
        'yemeni government', 'government forces', 'government-backed forces',
        'yemeni forces', 'national army', 'yemeni army', 'presidential leadership council',
        'al-alimi', 'homeland shield', 'giants brigades', 'majed al-nuzaili',
        'الجيش الوطني', 'الحكومة اليمنية', 'قوات الحكومة', 'درع الوطن', 'مجلس القيادة الرئاسي',
    ],
}


# ============================================
# REDDIT CONFIG
# ============================================
REDDIT_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

YEMEN_SUBREDDITS = [
    'Yemen',
    'geopolitics',
    'CredibleDefense',
    'YemeniCrisis',
    'worldnews',
]

YEMEN_REDDIT_KEYWORDS = [
    'houthi', 'ansar allah', 'red sea', 'bab el-mandeb',
    'yemen war', 'houthi missile', 'houthi drone',
    'somaliland israel', 'shipping attack',
    # v1.3.0
    'yahya saree', 'yemeni armed forces', 'eilat', 'suez transits',
]


def fetch_reddit_yemen(days=3):
    """Fetch Reddit posts from Yemen/Houthi-relevant subreddits."""
    # v-Dec19-2026: Reddit closed its public feeds (see reddit_status.py).
    from reddit_status import reddit_off
    if reddit_off('Yemen Rhetoric'):
        return []
    if days <= 1:
        time_filter = 'day'
    elif days <= 7:
        time_filter = 'week'
    else:
        time_filter = 'month'

    query = ' OR '.join(YEMEN_REDDIT_KEYWORDS[:4])
    posts = []

    for subreddit in YEMEN_SUBREDDITS:
        try:
            time.sleep(2)  # polite rate limit
            url = f'https://www.reddit.com/r/{subreddit}/search.json'
            params = {
                'q': query,
                'restrict_sr': 'true',
                'sort': 'new',
                't': time_filter,
                'limit': 25
            }
            resp = requests.get(url, params=params,
                                headers={'User-Agent': REDDIT_USER_AGENT},
                                timeout=10)
            if resp.status_code != 200:
                continue

            data = resp.json()
            children = data.get('data', {}).get('children', [])
            count = 0
            for post in children:
                pd = post.get('data', {})
                title = pd.get('title', '')
                # Only include if at least one Yemen keyword in title/text
                text_lower = f"{title} {pd.get('selftext','')}".lower()
                if not any(kw in text_lower for kw in YEMEN_REDDIT_KEYWORDS):
                    continue
                posts.append({
                    'title': title[:200],
                    'url': f"https://www.reddit.com{pd.get('permalink','')}",
                    'published': datetime.fromtimestamp(
                        pd.get('created_utc', 0), tz=timezone.utc
                    ).isoformat(),
                    'description': pd.get('selftext', '')[:300],
                    'source': f'r/{subreddit}',
                    'weight': 0.8,  # Reddit slightly lower weight than news
                })
                count += 1
            print(f"[Yemen Rhetoric/Reddit] r/{subreddit}: {count} posts")
        except Exception as e:
            print(f"[Yemen Rhetoric/Reddit] r/{subreddit} error: {e}")
            continue

    return posts


# ============================================
# RSS SOURCES
# ============================================
RHETORIC_RSS_FEEDS = [
    # English
    ("https://news.google.com/rss/search?q=Houthi+rhetoric+threat&hl=en&gl=US&ceid=US:en", 0.9),
    ("https://news.google.com/rss/search?q=Yemen+Houthi+missile+attack&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Bab+el-Mandeb+Red+Sea+Houthi&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=Somaliland+Israel+military&hl=en&gl=US&ceid=US:en", 0.9),
    ("https://news.google.com/rss/search?q=Yemen+war+2026&hl=en&gl=US&ceid=US:en", 0.85),
    ("https://news.google.com/rss/search?q=Saudi+Houthi+ceasefire+talks&hl=en&gl=US&ceid=US:en", 0.85),
    # Arabic
    ("https://news.google.com/rss/search?q=الحوثيون+صواريخ&hl=ar&gl=SA&ceid=SA:ar", 0.9),
    ("https://news.google.com/rss/search?q=البحر+الأحمر+الحوثيون&hl=ar&gl=SA&ceid=SA:ar", 0.9),
    # Cross-theater solidarity: Houthi retaliation on Israel framed as support for Lebanon
    # (unity-of-fronts / وحدة الساحات doctrine). Added June 2026.
    ("https://news.google.com/rss/search?q=Houthi+Israel+Lebanon+retaliation&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=الحوثيون+لبنان+إسرائيل&hl=ar&gl=SA&ceid=SA:ar", 0.95),
    ("https://news.google.com/rss/search?q=وحدة+الساحات+الحوثيون&hl=ar&gl=SA&ceid=SA:ar", 0.9),
    # v2.3.0 Dec 19 2026: the Saudi campaign and the ground war, EN + AR
    ("https://news.google.com/rss/search?q=Houthi+Saudi+Arabia+missile+when:7d&hl=en&gl=US&ceid=US:en", 1.0),
    ("https://news.google.com/rss/search?q=Taiz+OR+Marib+Houthi+when:7d&hl=en&gl=US&ceid=US:en", 0.95),
    ("https://news.google.com/rss/search?q=الحوثي+السعودية+صواريخ&hl=ar&gl=SA&ceid=SA:ar", 0.95),
    ("https://news.google.com/rss/search?q=تعز+الحوثي&hl=ar&gl=SA&ceid=SA:ar", 0.9),
    ("https://news.google.com/rss/search?q=Houthi+Hezbollah+OR+Iran+Saudi+when:7d&hl=en&gl=US&ceid=US:en", 0.85),
]


# ============================================
# SPECIFICITY SCORER
# ============================================

# Named geographies that indicate operational specificity
SPECIFIC_GEOGRAPHIES = [
    'eilat', 'tel aviv', 'haifa', 'ashkelon', 'beer sheva',
    'riyadh', 'jeddah', 'abu dhabi', 'dubai', 'manama',
    'hodeidah', 'aden', 'mukalla', 'marib',
    'strait of hormuz', 'bab el-mandeb', 'red sea', 'suez canal',
    'gulf of aden', 'arabian sea',
    'camp lemonnier', 'djibouti', 'berbera', 'socotra',
]

# Named asset classes indicating operational targeting
SPECIFIC_ASSETS = [
    'carrier strike group', 'uss ', 'aircraft carrier', 'destroyer',
    'aramco', 'oil terminal', 'oil tanker', 'lng carrier',
    'supertanker', 'bulk carrier', 'container ship',
    'patriot battery', 'thaad', 'iron dome',
    'air base', 'naval base', 'military installation',
    'us embassy', 'embassy compound',
]

# Time-bounded language
TIME_BOUNDED = [
    'within 24 hours', 'within 48 hours', 'within 72 hours',
    'by friday', 'by tomorrow', 'before the end of',
    'in the coming hours', 'imminent', 'within days',
    'before dawn', 'tonight', 'this week',
]

# Operational framing language
OPERATIONAL_FRAMING = [
    'preparing to launch', 'positioned to strike', 'ready to fire',
    'loading missiles', 'drone swarm', 'coordinated attack',
    'multi-front', 'simultaneous strike', 'saturation attack',
    'hypersonic', 'ballistic salvo', 'anti-ship missile fired',
]


def _score_specificity(text):
    """
    Score 0-10 how operationally specific the rhetoric is.
    Higher = more concrete targeting language = stronger signal.
    Returns score and breakdown dict.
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
            score += 2  # Time-bounded = stronger weight

    for op in OPERATIONAL_FRAMING:
        if op in text:
            breakdown['operational_framing'].append(op)
            score += 2  # Operational framing = stronger weight

    # Check conditional triggers level 3 (highest specificity conditionals)
    for kw in CONDITIONAL_TRIGGERS.get(3, []):
        if kw in text:
            breakdown['conditional_threats'].append(kw)
            score += 2

    # Cap at 10
    return min(score, 10), breakdown


# ============================================
# REDIS HELPERS
# ============================================
# ── TEMPO BASELINE EMITTER (v1.0 -- Jul 12, 2026) ────────────────────────
# Raw daily counts + corpus health to the shared Redis bus. The engine
# (tempo_baseline.py, ME backend) owns the maths and the corpus-health guard.
try:
    from tempo_baseline import emit_counts as _tempo_emit
    TEMPO_EMIT_AVAILABLE = True
except ImportError:
    TEMPO_EMIT_AVAILABLE = False
    _tempo_emit = None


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
        print(f"[Yemen Rhetoric Redis] GET error: {e}")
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
        print(f"[Yemen Rhetoric Redis] SET error: {e}")
    return False


def _gn_publisher(item, title=''):
    """Publisher name for a Google News RSS item (Dec 23 2026).

    Google News search feeds link every item to news.google.com, so the feed
    URL and its query are never the outlet. Order: the item's <source>
    element, then the " - Publisher" tail Google appends to the title, then
    the host of a non-Google link, then plain 'Google News'.
    """
    try:
        src = item.find('source') if item is not None else None
        if src is not None:
            name = (src.text or '').strip()
            if name and 'news.google' not in name.lower() and 'q=' not in name:
                return name[:80]
    except Exception:
        pass
    title = title or ''
    if ' - ' in title:
        tail = title.rsplit(' - ', 1)[-1].strip()
        if 2 <= len(tail) <= 60 and 'news.google' not in tail.lower():
            return tail
    try:
        link = (item.findtext('link', '') if item is not None else '') or ''
    except Exception:
        link = ''
    m = re.match(r'https?://([^/]+)/', link)
    if m and 'google.' not in m.group(1).lower():
        return m.group(1).lower().replace('www.', '')
    return 'Google News'


# ============================================
# ARTICLE FETCHING
# ============================================
def fetch_rhetoric_articles(days=3):
    """Fetch articles from RSS feeds + Telegram channels"""
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime

    articles = []
    since = datetime.now(timezone.utc) - timedelta(days=days)

    # ── RSS feeds ──
    for feed_url, weight in RHETORIC_RSS_FEEDS:
        try:
            resp = requests.get(_ER.fresh_url(feed_url), timeout=10,
                                headers={"User-Agent": "Mozilla/5.0"})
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
                    if pub_dt < since:
                        continue
                    pub_str = pub_dt.isoformat()
                except Exception:
                    pub_str = pub

                articles.append({
                    'title': title,
                    'url': url,
                    'published': pub_str if isinstance(pub_str, str) else '',
                    # Jan 1 2027: tags and links go first. A cut at 300 left half of the outlet's name
                    # ("Israel Nat"), and the story then counted as one about Israel.
                    'description': re.sub(r'<[^>]+>|https?://\S+', ' ', desc)[:300],
                    # Dec 23 2026: the publisher, not the search query (was e.g. "Houthi+rhetoric+threat")
                    'source': _gn_publisher(item, title),
                    'feed': feed_url.split('q=')[1].split('&')[0] if 'q=' in feed_url else 'RSS',
                    'weight': weight
                })
        except Exception as e:
            print(f"[Yemen Rhetoric RSS] Error: {e}")

    rss_count = len(articles)
    print(f"[Yemen Rhetoric] RSS: {rss_count} articles")

    # ── Telegram signals ──
    if TELEGRAM_AVAILABLE:
        try:
            hours_back = days * 24
            tg_messages = fetch_telegram_signals_yemen(hours_back=hours_back)
            tg_count = 0
            for msg in tg_messages:
                # Normalize to same format as RSS articles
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
                    'description': (msg.get('body') or msg.get('title') or '')[:1200],  # v2.3.0: full message body
                    'source': msg.get('source', 'Telegram'),
                    'weight': 1.1,  # Slight boost — Telegram is often faster than RSS
                    'views': msg.get('views', 0),
                    'forwards': msg.get('forwards', 0),
                })
                tg_count += 1
            print(f"[Yemen Rhetoric] Telegram: {tg_count} messages added")
        except Exception as e:
            print(f"[Yemen Rhetoric] Telegram fetch error: {e}")

    # ── Reddit posts ──
    try:
        reddit_posts = fetch_reddit_yemen(days=days)
        for post in reddit_posts:
            # Normalize published field name (Reddit uses 'published')
            pub = post.get('published', '')
            try:
                pub_dt = datetime.fromisoformat(pub)
                if pub_dt.tzinfo is None:
                    pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                if pub_dt < since:
                    continue
            except Exception:
                pass
            articles.append(post)
        print(f"[Yemen Rhetoric] Reddit: {len(reddit_posts)} posts added")
    except Exception as e:
        print(f"[Yemen Rhetoric] Reddit fetch error: {e}")

    if direct_feeds:
        articles += direct_feeds.fill('yemen', articles, days)
    # Deduplicate by URL
    seen = set()
    unique = []
    for a in articles:
        if a['url'] not in seen:
            seen.add(a['url'])
            unique.append(a)

    # Dec 24 2026: old stories never set a level (recency_gate.py, shared with Africa and Asia).
    unique, _recency = _ER.fresh(unique, 'Yemen Rhetoric')

    tg_count = sum(1 for a in unique if 'Telegram' in a.get('source',''))
    reddit_count = sum(1 for a in unique if a.get('source','').startswith('r/'))
    rss_final = len(unique) - tg_count - reddit_count
    print(f"[Yemen Rhetoric] Total unique: {len(unique)} ({rss_final} RSS + {tg_count} Telegram + {reddit_count} Reddit)")
    return unique


# ============================================
# CLASSIFY ARTICLES
# ============================================
# Dec 24 2026 (the Iraq/Oman rule, PR #73): what puts a story on Yemen at L3
# or higher. A trigger phrase at L3+ counts only when the HEADLINE (without the
# publisher's name) names the Houthis, Yemen, a Yemeni place, the Red Sea /
# Bab el-Mandeb / Gulf of Aden lane, or Somaliland (the tracker's own vectors).
# 'sank', 'ballistic missile hits', 'us base struck' and 'eastern province' are
# written about Iran, Russia, Ukraine and Saudi Arabia's own news as well.
YEMEN_HEADLINE_ANCHORS = [
    'yemen', 'yemeni', 'houthi', 'ansar allah', 'ansarallah', 'ansarullah', 'saree',
    'abdulmalik', 'sanaa', "sana'a", 'saada', 'hodeidah', 'hudaydah', 'hudayda', 'aden',
    'taiz', 'marib', 'mukalla', 'hadramaut', 'hadramawt', 'shabwa', 'al-jawf', 'lahj',
    'lahij', 'dhale', 'mokha', 'dhubab', 'ras isa', 'salif', 'kamaran',
    'red sea', 'bab el-mandeb', 'bab el mandab', 'bab al-mandab', 'gulf of aden', 'ukmto',
    'somaliland', 'berbera', 'socotra', 'perim',
    'اليمن', 'اليمني', 'اليمنية', 'الحوثي', 'الحوثيين', 'أنصار الله', 'انصار الله',
    'صنعاء', 'صعدة', 'الحديدة', 'عدن', 'تعز', 'مأرب', 'سريع', 'القوات المسلحة اليمنية',
    'البحر الأحمر', 'باب المندب', 'خليج عدن', 'أم الرشراش',
    'תימן', 'חות\'ים', 'חותים', 'החות\'ים',
]


def _strike_words(vec, text, head):
    """(text, head) for one vector. Dec 30 2026: "the Houthis deny that they hit Taiz with a ballistic
    missile" read as a Houthi strike at L5. A statement that denies an attack is not read for the strike and
    the ground vectors (strike_denials.py). What else the headline reports stays."""
    if vec not in ('direct_strike', 'ground'):
        return text, head
    body = text[len(head):] if text.startswith(head) else text      # the headline and the body are two statements
    said = without_denied_attack(head)
    return said + ' ' + without_denied_attack(body), said


def _yemen_hit(kw, level, text, head, head_yemen):
    """Does trigger phrase `kw` at `level` fire on this story? Below L3, as
    before. L3+: the headline must name Yemen or the Houthis (head_yemen), and
    a force-movement phrase in a peace / monitoring / verification story (UN
    observers at Hodeidah) does not count. L4+: the headline itself must also
    carry the phrase (the Iraq rule)."""
    if not _ER.phrase_in(kw, text):
        return False
    if level >= 3 and not head_yemen:
        return False
    if level >= 3 and _PM.blocks(kw, text):
        return False
    if level >= 4 and not _ER.phrase_in(kw, head):
        return False
    return True


def classify_articles(articles):
    """Classify articles by actor and escalation vector"""

    actor_results = {
        actor_id: {
            'name': info['name'],
            'flag': info['flag'],
            'color': info['color'],
            'role': info['role'],
            'statement_count': 0,
            'maritime_score': 0,
            'direct_strike_score': 0,
            'somaliland_score': 0,
            'ceasefire_score': 0,
            'ground_score': 0,          # v2.3.0: Yemen's own front lines
            'top_articles': [],
            'escalation_history': [],
        }
        for actor_id, info in ACTORS.items()
    }

    theatre_summary = {
        'maritime_max_level': 0,
        'direct_strike_max_level': 0,
        'somaliland_max_level': 0,
        'ceasefire_max_level': 0,
        # ── v2.1: New vectors ──
        'diplomatic_max': 0,                 # canonical diplomatic level (0-5)
        'migration_out_max': 0,              # outbound flow (escalatory)
        'migration_return_max': 0,           # return flow (de-escalatory)
        'migration_out_signals': [],         # outbound article snippets
        'migration_return_signals': [],      # return article snippets
        'specificity_scores': [],
        'coordination_signals': [],
        'conditional_threats': [],
        'iran_houthi_signals': [],
        'ground_max_level': 0,               # v2.3.0
        'proxy_mentions': [],                # v2.3.0: Houthis named with Hezbollah / Iraqi groups
    }

    try:
        taken = _taken_cities(articles)
    except Exception as _tc_err:
        taken = {}
        print(f"[Yemen Rhetoric] city check skipped: {str(_tc_err)[:80]}")

    for article in articles:
        # v2.3.0: drop the " - Outlet" tail Google News adds to titles, so
        # "... - Times of Israel" no longer counts as Israel speaking.
        # Dec 24 2026: the shared reading (evidence_rules.match_text) -- the
        # publisher is taken out of the description too.
        text = _ER.match_text(article).lower()
        head = _ER.headline_of(article).lower()
        head_yemen = any(_ER.phrase_in(k, head) for k in YEMEN_HEADLINE_ANCHORS)
        pub_date = article.get('published', '')

        # v2.3.0: the Iran actor reads the text with labels like "Iran-backed"
        # removed -- a label on the Houthis is not Iran acting.
        iran_text = text
        for _lab in _IRAN_LABELS:
            iran_text = iran_text.replace(_lab, ' ')

        # Identify ALL matching actors (multi-actor match — v2.0)
        matched_actors = []
        for aid in ACTORS:
            _t = iran_text if aid == 'iran' else text
            for kw in ACTOR_KEYWORDS.get(aid, []):
                if _ER.phrase_in(kw.lower(), _t):
                    matched_actors.append(aid)
                    break

        # Jan 1 2027: "Tanker hits mine in southern Red Sea" names nobody. It sets the shipping line, not an actor's level.
        if not matched_actors and not (head_yemen and _SM.level(head)):
            continue

        for actor_id in matched_actors:
            actor_results[actor_id]['statement_count'] += 1

        # v2.3.0 (Dec 19 2026): read each vector ONCE per article, then credit
        # EVERY matched actor. v2.2 scored only the last matched actor (a loop
        # indentation slip), so "Houthi missile hits Riyadh" credited Saudi
        # Arabia with the strike and left the Houthis at L0.
        lv = {'maritime': 0, 'direct_strike': 0, 'somaliland': 0, 'ceasefire': 0, 'ground': 0}
        hit = {}
        words = {v: _strike_words(v, text, head) for v in lv}
        for level in range(5, 0, -1):
            for vec, trig in (('maritime', MARITIME_TRIGGERS),
                              ('direct_strike', DIRECT_STRIKE_TRIGGERS),
                              ('somaliland', SOMALILAND_TRIGGERS),
                              ('ceasefire', DIPLOMATIC_TRIGGERS),
                              ('ground', GROUND_TRIGGERS)):
                if lv[vec]:
                    continue
                for kw in trig.get(level, []):
                    if vec == 'maritime' and level >= 3 and not _SS.names_sea(kw, head):
                        continue                  # Dec 31 2026: "drones" alone is no story about ships
                    if _yemen_hit(kw, level, *words[vec], head_yemen):
                        lv[vec] = level
                        hit[vec] = kw
                        break

        if head_yemen and _SS.level(head) > lv['maritime']:
            lv['maritime'], hit['maritime'] = _SS.level(head), 'Houthi threat to or attack on ports or ships'

        if head_yemen and _SM.level(head) > lv['maritime']:
            lv['maritime'], hit['maritime'] = _SM.level(head), 'sea mines'

        if head_yemen and _IS.level(head) > lv['direct_strike']:
            lv['direct_strike'], hit['direct_strike'] = _IS.level(head), 'Houthi strike on Israel'

        if _PS.cap(head, lv['maritime']) < lv['maritime']:
            lv['maritime'], hit['maritime'] = _PS.cap(head, lv['maritime']), 'pirates, not the Houthis'

        if head in taken:                            # a city changed hands, on two outlets
            lv['ground'], hit['ground'] = 5, '%s has changed hands' % taken[head]

        for vec, key in (('maritime', 'maritime_max_level'),
                         ('direct_strike', 'direct_strike_max_level'),
                         ('somaliland', 'somaliland_max_level'),
                         ('ceasefire', 'ceasefire_max_level'),
                         ('ceasefire', 'diplomatic_max'),
                         ('ground', 'ground_max_level')):
            if lv[vec] > theatre_summary[key]:
                theatre_summary[key] = lv[vec]

        # ── v2.1: Migration OUT / RETURN (theatre-level only) ──
        for mig_trig, max_key, sig_key, direction in (
                (MIGRATION_OUT_TRIGGERS, 'migration_out_max', 'migration_out_signals', 'out'),
                (MIGRATION_RETURN_TRIGGERS, 'migration_return_max', 'migration_return_signals', 'return')):
            found = False
            for level in range(5, 0, -1):
                for kw in mig_trig.get(level, []):
                    if _ER.phrase_in(kw, text):
                        if level > theatre_summary[max_key]:
                            theatre_summary[max_key] = level
                        if len(theatre_summary[sig_key]) < 5:
                            theatre_summary[sig_key].append({
                                'phrase': kw,
                                'level': level,
                                'direction': direction,
                                'article': article.get('title', '')[:100],
                                'published': pub_date if isinstance(pub_date, str) else '',
                            })
                        found = True
                        break
                if found:
                    break

        # ── Specificity scoring + conditional threats (once per article) ──
        spec_score, spec_breakdown = _score_specificity(text)
        article['_specificity_score'] = spec_score
        article['_specificity_breakdown'] = spec_breakdown
        if spec_score > 0:
            theatre_summary['specificity_scores'].append(spec_score)

        for level in range(3, 0, -1):
            for kw in CONDITIONAL_TRIGGERS.get(level, []):
                if _ER.phrase_in(kw, text):
                    theatre_summary.setdefault('conditional_threats', []).append({
                        'phrase': kw,
                        'level': level,
                        'article': article.get('title', '')[:100],
                        'published': pub_date if isinstance(pub_date, str) else '',
                        'specificity': spec_score,
                    })
                    break

        # ── Iran-Houthi signal (v2.3.0) ──
        # "Iran-backed" is a LABEL that wire copy puts on nearly every Houthi
        # story. It is not evidence of coordination, so it is removed before
        # the Iran test. What remains has to name Iran, the IRGC or Tehran.
        if 'houthis' in matched_actors:
            if any(_ER.phrase_in(kw, iran_text) for kw in ACTOR_KEYWORDS['iran'] if kw not in _IRAN_LABELS):
                theatre_summary['coordination_signals'].append({
                    'message': 'Houthis and Iran named together (not by itself proof of coordination)',
                    'article': article.get('title', '')[:100],
                    'published': pub_date if isinstance(pub_date, str) else '',
                })
            # Houthis named with another Iran-aligned group: a co-mention the
            # reader can check, never scored as coordination on its own.
            for proxy_id, proxy_kws in PROXY_KEYWORDS.items():
                if any(_ER.phrase_in(kw, text) for kw in proxy_kws):
                    if len(theatre_summary['proxy_mentions']) < 12:
                        theatre_summary['proxy_mentions'].append({
                            'proxy': proxy_id,
                            'article': article.get('title', '')[:120],
                            'url': article.get('url', ''),
                            'published': pub_date if isinstance(pub_date, str) else '',
                        })

        # ── Credit every matched actor ──
        for actor_id in matched_actors:
            ar = actor_results[actor_id]
            for vec in ('maritime', 'direct_strike', 'somaliland', 'ceasefire', 'ground'):
                key = vec + '_score'
                if lv[vec] > ar[key]:
                    ar[key] = lv[vec]
                    if vec in ('maritime', 'direct_strike', 'ground'):
                        ar['escalation_history'].append({
                            'timestamp': pub_date if isinstance(pub_date, str) else '',
                            'level': lv[vec],
                            'vector': vec,
                            'phrase': hit.get(vec, ''),
                        })

            art_level = max(lv['maritime'], lv['direct_strike'], lv['somaliland'], lv['ground'])
            if len(ar['top_articles']) < 5 or art_level >= 3:
                ar['top_articles'].append({
                    'title': article.get('title', '')[:120],
                    'url': article.get('url', ''),
                    'source': article.get('source', 'Unknown'),
                    'published': pub_date if isinstance(pub_date, str) else '',
                    'maritime_level': lv['maritime'],
                    'direct_strike_level': lv['direct_strike'],
                    'ground_level': lv['ground'],
                    'specificity_score': spec_score,
                })

    return actor_results, theatre_summary


# ============================================
# DELTA CALCULATION
# ============================================

def _compute_delta():
    """
    Read last 14 history entries, compute 7-entry avg,
    compare to most recent entry. Returns delta dict.
    """
    try:
        HISTORY_KEY = 'rhetoric:yemen:history'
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

        # Most recent is index 0 (lpush = newest first)
        current = entries[0]
        prior = entries[1:]  # up to 13 prior entries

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
        print(f"[Yemen Rhetoric] Delta compute error: {e}")
        return None


# ============================================
# ACTOR BASELINE TRACKING
# ============================================

BASELINE_KEY = 'rhetoric_baseline:yemen'

def _update_actor_baselines(actor_results):
    """
    Rolling average of statement_count and max_level per actor.
    Stored in Redis as rhetoric_baseline:yemen.
    Uses exponential moving average (alpha=0.2) so recent scans
    have more weight without needing to store full history.
    """
    try:
        existing = _redis_get(BASELINE_KEY) or {}
        updated = {}
        alpha = 0.2  # Weight for new observation vs history

        for actor_id, ar in actor_results.items():
            current_statements = ar.get('statement_count', 0)
            current_level = max(
                ar.get('maritime_score', 0),
                ar.get('direct_strike_score', 0),
                ar.get('somaliland_score', 0),
            )
            prev = existing.get(actor_id, {})

            if not prev:
                # First scan — seed with current values
                updated[actor_id] = {
                    'avg_statements': current_statements,
                    'avg_level': current_level,
                    'scans': 1,
                }
            else:
                scans = prev.get('scans', 1)
                updated[actor_id] = {
                    'avg_statements': round(
                        alpha * current_statements + (1 - alpha) * prev.get('avg_statements', current_statements), 2
                    ),
                    'avg_level': round(
                        alpha * current_level + (1 - alpha) * prev.get('avg_level', current_level), 3
                    ),
                    'scans': min(scans + 1, 999),  # Cap to avoid bloat
                }

        _redis_set(BASELINE_KEY, updated, ttl=30 * 24 * 3600)  # 30-day TTL
        print(f"[Yemen Rhetoric] ✅ Actor baselines updated")
        return updated
    except Exception as e:
        print(f"[Yemen Rhetoric] Baseline update error: {e}")
        return {}


def _detect_silence_anomalies(actor_results, baselines):
    """
    Flag actors whose current statement count is significantly
    below their rolling baseline. Silence after escalation = signal.
    Threshold: actual < 30% of baseline avg (and baseline avg > 3 to avoid noise).
    """
    anomalies = []
    try:
        for actor_id, ar in actor_results.items():
            baseline = baselines.get(actor_id, {})
            avg_statements = baseline.get('avg_statements', 0)
            scans = baseline.get('scans', 0)

            # Need at least 5 scans of history before flagging silence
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
                    'signal': 'Unusual quiet — possible operational security or patron direction',
                })
                print(f"[Yemen Rhetoric] 🔇 Silence anomaly: {actor_id} ({actual} vs avg {avg_statements:.1f})")
    except Exception as e:
        print(f"[Yemen Rhetoric] Silence detection error: {e}")
    return anomalies


# ============================================
# CROSS-THEATER COORDINATION
# ============================================

CROSSTHEATER_KEY = 'rhetoric:crosstheater:fingerprints'

def _write_crosstheater_signal(result):
    """
    Write Yemen's current fingerprint to the shared cross-theater Redis key.
    All trackers (Yemen, Iraq, Lebanon, Syria, Iran when built) write here.
    Structure: {theatre_name: {ts, level, top_phrases, named_targets, actor_levels}}
    """
    try:
        # Read existing fingerprints
        existing = _redis_get(CROSSTHEATER_KEY) or {}

        # Build Yemen's fingerprint
        actors = result.get('actors', {})
        houthi_articles = actors.get('houthis', {}).get('top_articles', [])

        # Extract top phrases from coordination signals and conditional threats
        top_phrases = []
        for sig in result.get('coordination_signals', [])[:3]:
            if sig.get('article'):
                top_phrases.append(sig['article'][:60])
        for ct in result.get('conditional_threats', [])[:3]:
            if ct.get('phrase'):
                top_phrases.append(ct['phrase'])

        # Named targets from specificity breakdown
        named_targets = []
        for art in houthi_articles[:5]:
            # Pull any geography mentions from title
            title_lower = art.get('title', '').lower()
            for geo in SPECIFIC_GEOGRAPHIES:
                if geo in title_lower and geo not in named_targets:
                    named_targets.append(geo)

        # ── Unity of Fronts: write-time grievance tagging (June 2026) ──
        # Tag which cross-theater grievance(s) Yemen/Houthi rhetoric is invoking,
        # so the Iran command node can detect multi-front convergence precisely
        # (rather than inferring from phrases). Scans the same text the classifier
        # saw (titles + descriptions of Houthi articles).
        grievance_tags = []
        _g_text = ' '.join(
            f"{a.get('title','')} {a.get('description','')}".lower()
            for a in houthi_articles[:8]
        )
        _GRIEVANCE_PATTERNS = {
            'lebanon_solidarity': [
                'lebanon', 'hezbollah', 'unity of fronts', 'unity of arenas',
                'إسناد لبنان', 'نصرة لبنان', 'نصرة للبنان', 'دعم لبنان',
                'وحدة الساحات', 'العدوان على لبنان', 'حزب الله',
            ],
            'gaza_solidarity': [
                'gaza', 'palestine', 'palestinian', 'support gaza',
                'إسناد غزة', 'نصرة غزة', 'دعم غزة', 'فلسطين',
            ],
            'iran_defense': [
                'defend iran', 'avenge iran', 'retaliate for iran',
                'نصرة إيران', 'دفاعا عن إيران', 'الرد على العدوان على إيران',
            ],
        }
        for _tag, _pats in _GRIEVANCE_PATTERNS.items():
            for _p in _pats:
                _needle = _p if any('\u0600' <= c <= '\u06ff' for c in _p) else _p.lower()
                if _needle in _g_text:
                    grievance_tags.append(_tag)
                    break

        existing['yemen'] = {
            'ts': datetime.now(timezone.utc).isoformat(),
            'theatre': 'Yemen / Red Sea',
            # v2.1: level now derived from theatre_escalation_level (max threat vector),
            # not from score (which is dampened by diplomatic / migration modifiers)
            'level': result.get('theatre_escalation_level', 0),
            'score': result.get('rhetoric_score', 0),
            'theatre_score': result.get('rhetoric_score', 0),
            'maritime_level': result.get('maritime_level', 0),
            'direct_strike_level': result.get('direct_strike_level', 0),
            'top_phrases': top_phrases[:5],
            'named_targets': named_targets[:8],
            'grievance_tags': grievance_tags,   # Unity of Fronts — cross-theater convergence input
            'actor_levels': {
                aid: max(
                    actors.get(aid, {}).get('maritime_score', 0),
                    actors.get(aid, {}).get('direct_strike_score', 0),
                )
                for aid in ['houthis', 'iran', 'usa']
            },
            'specificity_score': result.get('specificity_score', 0),
            # ── v2.1: Diplomatic fingerprint (Israel/Iran read this) ──
            'diplomatic_active':   result.get('diplomatic_track_active', False),
            'ceasefire_level':     result.get('ceasefire_level', 0),
            'diplomatic_modifier': result.get('diplomatic_modifier', 0),
            'diplomatic_label':    result.get('diplomatic_label_detailed', 'Quiet'),
            # ── v2.1: Maritime escalation flag (Iran/Hormuz convergence detection) ──
            # When set + Iran maritime active = global supply chain risk signal.
            'red_sea_friction_active': result.get('maritime_level', 0) >= 3,
            'bab_el_mandeb_status':    result.get('maritime_level', 0),  # 0-5
            # ── v2.1: Bidirectional migration corridor ──
            'migration_out_level':    result.get('migration_out_level', 0),
            'migration_return_level': result.get('migration_return_level', 0),
            'migration_net_modifier': result.get('migration_net_modifier', 0),
        }

        _redis_set(CROSSTHEATER_KEY, existing, ttl=14 * 3600)  # 14h TTL — covers 12h scan cycle
        print(f"[Yemen Rhetoric] ✅ Cross-theater fingerprint written")
    except Exception as e:
        print(f"[Yemen Rhetoric] Cross-theater write error: {e}")


def _detect_crosstheater_coordination():
    """
    Read all theater fingerprints and look for:
    1. Phrase overlap between theaters (same language = coordination signal)
    2. Simultaneous level spikes across Iran-proxy theaters
    3. Named target convergence (multiple theaters referencing same target)

    Gracefully handles missing theaters (Iran tracker not yet built).
    Returns list of coordination findings with confidence scores.
    """
    findings = []
    try:
        fingerprints = _redis_get(CROSSTHEATER_KEY) or {}

        if len(fingerprints) < 2:
            return []  # Need at least 2 theaters to compare

        theaters = list(fingerprints.keys())
        now = datetime.now(timezone.utc)

        # Filter to fingerprints written in last 14 hours (fresh data only)
        fresh = {}
        for name, fp in fingerprints.items():
            try:
                fp_age = (now - datetime.fromisoformat(fp['ts'])).total_seconds() / 3600
                if fp_age <= 14:
                    fresh[name] = fp
                else:
                    print(f"[CrossTheater] Skipping stale fingerprint: {name} ({fp_age:.1f}h old)")
            except Exception:
                pass

        if len(fresh) < 2:
            return []

        # Note any missing expected theaters gracefully
        expected = ['yemen', 'iraq', 'lebanon', 'iran', 'israel']
        missing = [t for t in expected if t not in fresh]
        if missing:
            print(f"[CrossTheater] Note: {missing} fingerprints not yet available (trackers pending)")

        # Check 1: Simultaneous level spikes (all proxy theaters elevated)
        proxy_theaters = {k: v for k, v in fresh.items() if k in ['yemen', 'iraq', 'lebanon']}
        if len(proxy_theaters) >= 2:
            elevated = {k: v for k, v in proxy_theaters.items() if v.get('level', 0) >= 2}
            if len(elevated) >= 2:
                avg_level = round(sum(v['level'] for v in elevated.values()) / len(elevated), 1)
                confidence = min(len(elevated) * 30, 90)
                findings.append({
                    'type': 'simultaneous_elevation',
                    'message': f"Simultaneous elevated rhetoric across {len(elevated)} Iran-aligned theaters",
                    'theaters': list(elevated.keys()),
                    'avg_level': avg_level,
                    'confidence': confidence,
                    'signal': 'Multi-theater coordination possible — watch for synchronized operations',
                    'missing_theaters': missing,
                })

        # Check 2: Named target convergence
        all_targets = {}
        for name, fp in fresh.items():
            for target in fp.get('named_targets', []):
                all_targets.setdefault(target, []).append(name)

        shared_targets = {t: theaters for t, theaters in all_targets.items() if len(theaters) >= 2}
        if shared_targets:
            findings.append({
                'type': 'target_convergence',
                'message': f"Shared target references across multiple theaters",
                'shared_targets': shared_targets,
                'confidence': min(len(shared_targets) * 25, 85),
                'signal': 'Multiple theaters referencing same targets — possible coordinated targeting',
                'missing_theaters': missing,
            })

        # Check 3: Phrase overlap
        all_phrases = {}
        for name, fp in fresh.items():
            for phrase in fp.get('top_phrases', []):
                phrase_key = phrase[:30].lower()
                all_phrases.setdefault(phrase_key, []).append(name)

        shared_phrases = {p: t for p, t in all_phrases.items() if len(t) >= 2}
        if shared_phrases:
            findings.append({
                'type': 'phrase_synchronization',
                'message': f"Synchronized language detected across {len(set(t for ts in shared_phrases.values() for t in ts))} theaters",
                'shared_phrases': list(shared_phrases.keys())[:5],
                'confidence': min(len(shared_phrases) * 20, 80),
                'signal': 'Similar framing across theaters within 14h window — narrative coordination signal',
                'missing_theaters': missing,
            })

    except Exception as e:
        print(f"[Yemen Rhetoric] Cross-theater detection error: {e}")

    return findings


# ============================================
# MAIN RHETORIC SCAN
# ============================================
# ════════════════════════════════════════════════════════════════════════
# v2.2.0 (Nov 1 2026) -- CORROBORATION GATE + TARGET VECTORS
# ════════════════════════════════════════════════════════════════════════
# Two defects found when the ME Actor Matrix first read this tracker:
#  1. A SINGLE article set the theatre maximum. One Arabic "ballistic
#     missile" (صاروخ باليستي) or a Houthi claim "hit the target" (أصاب الهدف)
#     printed L5 "Active Strike" -- no corroboration, no check on whether the
#     only source was the attacker's own claim. Doctrine: L3+ needs 2+ outlets;
#     L5 is active conflict and must be confirmed by someone OTHER than the
#     party claiming it (L5_ASSERTION_RULE + attacker-claim rule). Uncorroborated
#     L3+ is held at L2; uncorroborated-by-a-third-party L5 is held at L4.
#  2. Nothing downstream could read the vectors. maritime_level etc. are flat
#     ints and the actor dicts carry no level, so the BLUF / Actor Matrix saw an
#     empty tracker. Now emitted as `vector_levels`, split by target (Houthi
#     strikes on Israel / Saudi / UAE / US) plus INBOUND strikes on the Houthis
#     (Israel / US / Saudi-led coalition), and every actor gets escalation_level.

_HOUTHI_OUTLETS = ('saba', 'almasirah', 'al-masirah', 'al masirah', 'masirah', 'ansarallah', 'ansar allah',
                   'army21ye')   # Dec 19 2026: Houthi armed forces Telegram channel -- its L5 claims still need outside confirmation
_HOUTHI_CLAIM_RX = re.compile(r"saree|houthi spokesman|houthis? say|houthis? claim|ansar allah says|"
                              r"استهدفنا|أطلقنا|بيان عسكري|المتحدث العسكري|سريع", re.I)
_Y_TARGETS = {
    'israel': re.compile(r"\b(israel|israeli|tel aviv|eilat|jaffa|ben gurion|haifa)\b|يافا|إسرائيل|الإسرائيلي|ישראל|אילת", re.I),
    'saudi':  re.compile(r"\b(saudi|riyadh|jeddah|jizan|jazan|najran|aramco|abha|dammam)\b|السعودية|الرياض|جيزان|نجران", re.I),
    'uae':    re.compile(r"\b(uae|emirates|abu dhabi|dubai)\b|الإمارات|أبوظبي|دبي", re.I),
    'us':     re.compile(r"\b(us base|us forces|u\.s\. forces|carrier|uss|american|centcom|destroyer|us navy|us warship)\b|"
                         r"الأمريكية|الأمريكي|حاملة", re.I),
}
_Y_INB_ACTORS = {
    'israel': re.compile(r"\b(israel|israeli|idf|iaf)\b|إسرائيل|الإسرائيلي|ישראל|צה\"?ל", re.I),
    'us':     re.compile(r"\b(us|u\.s\.|american|centcom|pentagon|trump|washington)\b|الأمريكي|أمريكا|ترامب", re.I),
    'saudi':  re.compile(r"\b(saudi|coalition|riyadh)\b|السعودية|التحالف", re.I),
}
_Y_HOUTHI = re.compile(r"\b(houthi|houthis|yemen|yemeni|hodeidah|hudaydah|sanaa|sana'a|ansar allah|ansarallah|saada)\b|"
                       r"الحوثي|الحوثيين|اليمن|صنعاء|الحديدة|صعدة", re.I)
_Y_KINETIC = re.compile(r"\b(strikes?|struck|airstrikes?|bomb\w*|raid\w*|hits?|pound\w*|destroy\w*|targets?|targeted)\b|"
                        r"غارة|غارات|قصف|استهداف|תקיפה|תקף", re.I)
_Y_PREP = re.compile(r"\b(weighs?|considers?|options|prepar\w*|readies|deploy\w*|plans?)\b", re.I)
_Y_THREAT = re.compile(r"\b(warns?|threat\w*|vows?|retaliat\w*)\b|يهدد|يتوعد", re.I)
_Y_DEESC = re.compile(r"\b(talks|negotiat\w*|ceasefire|truce|deal|agreement|prisoner|exchange|mediat\w*)\b|هدنة|مفاوضات", re.I)


def _y_outlet(article):
    title = article.get('title', '') or ''
    if ' - ' in title:
        tail = title.rsplit(' - ', 1)[-1].strip()
        if 2 <= len(tail) <= 60:
            return tail.lower()
    url = article.get('url', '') or ''
    # Dec 19 2026: each Telegram channel is its own outlet (was all "t.me")
    tg = re.match(r'https?://t\.me/(?:s/)?([A-Za-z0-9_]+)', url)
    if tg:
        return tg.group(1).lower()
    m = re.match(r'https?://([^/]+)/', url)
    if m and 'news.google' not in m.group(1):
        return m.group(1).lower().replace('www.', '')
    return (str(article.get('source', '')) or title[:40]).lower()


def _y_is_houthi_voice(outlet, title):
    o = (outlet or '').lower()
    return any(h in o for h in _HOUTHI_OUTLETS) or bool(_HOUTHI_CLAIM_RX.search(title or ''))


def _y_gate(hits):
    """hits: {level: {outlet: (title, houthi_voice)}} -> (gated_level, raw_level, reason).

    Dec 24 2026, the shared evidence rule (evidence_rules.corroborated_level):
    L3 or higher needs two different outlets AT OR ABOVE that level -- one
    outlet at L4 and another at L3 make L3. A single outlet stops at L2."""
    raw = max((lv for lv, v in hits.items() if v), default=0)
    for lv in range(5, 2, -1):
        outs = {}
        for lv2 in range(lv, 6):
            for outlet, (_t, hv) in (hits.get(lv2) or {}).items():
                outs.setdefault(outlet, hv)
        if len(outs) >= 2:
            if lv == 5 and all(outs.values()):
                # every L5 outlet is the Houthis' own voice -> confirmation missing
                return 4, raw, 'L5 held at L4: only Houthi outlets / claims assert it'
            return lv, raw, f'L{lv} confirmed by {len(outs)} outlets'
    return min(raw, 2), raw, (f'single-outlet L{raw} held at L2' if raw >= 3 else f'L{raw}')


def _corroborate_and_split(articles):
    """Re-reads the scan's articles for the gate and the target split."""
    vec = {'maritime': {}, 'direct_strike': {}, 'ground': {}, 'somaliland': {}}
    by_target = {t: {} for t in _Y_TARGETS}
    inbound = {a: {} for a in _Y_INB_ACTORS}
    mines = {}
    try:
        taken = _taken_cities(articles or [])
    except Exception:
        taken = {}
    seen = set()
    for a in articles or []:
        title = (a.get('title', '') or '').strip()
        if not title or title in seen:
            continue
        seen.add(title)
        # Dec 24 2026: the shared reading -- headline without the publisher,
        # plus the description with the publisher taken out of it too.
        text = _ER.match_text(a).lower()
        head = _ER.headline_of(a).lower()
        head_yemen = any(_ER.phrase_in(k, head) for k in YEMEN_HEADLINE_ANCHORS)
        outlet = _y_outlet(a)
        hv = _y_is_houthi_voice(outlet, title)
        for vname, triggers in (('maritime', MARITIME_TRIGGERS), ('direct_strike', DIRECT_STRIKE_TRIGGERS),
                                ('ground', GROUND_TRIGGERS), ('somaliland', SOMALILAND_TRIGGERS)):
            said, said_head = _strike_words(vname, text, head)
            sea = _SS.level(head) if vname == 'maritime' and head_yemen else 0      # Dec 31 2026, shipping_story.py
            if vname == 'maritime' and head_yemen and _SM.level(head):              # Jan 1 2027, sea_mines.py
                sea = max(sea, _SM.level(head))
                mines.setdefault(_SM.level(head), {}).setdefault(outlet, head)
            isr = _IS.level(head) if vname == 'direct_strike' and head_yemen else 0  # Jan 1 2027, israel_strike.py
            if isr:
                by_target['israel'].setdefault(isr, {}).setdefault(outlet, (title[:140], hv))
            for lv in range(5, 0, -1):
                if any(_yemen_hit(kw, lv, said, said_head, head_yemen) for kw in triggers.get(lv, [])
                       if vname != 'maritime' or lv < 3 or _SS.names_sea(kw, head)) or lv == sea or lv == isr or (vname == 'ground' and lv == 5 and head in taken):
                    vec[vname].setdefault(_PS.cap(head, lv) if vname == 'maritime' else lv, {}).setdefault(outlet, (title[:140], hv))
                    if vname == 'direct_strike':
                        for tname, trx in _Y_TARGETS.items():
                            # Jan 1 2027: Israel is the target only where the headline says so and names no
                            # other one. "Houthi attack on Riyadh raises fears in Israel" is a strike on Riyadh.
                            if tname == 'israel' and (isr or not trx.search(said_head) or
                                                      any(o.search(said_head) for n, o in _Y_TARGETS.items() if n != 'israel')):
                                continue
                            if trx.search(said):
                                by_target[tname].setdefault(lv, {}).setdefault(outlet, (title[:140], hv))
                    break
        # inbound: actor BEFORE Houthi/Yemen term in the headline, never de-escalation
        tl = title.lower()
        hm = _Y_HOUTHI.search(tl)
        if hm and not _Y_DEESC.search(tl):
            for aname, arx in _Y_INB_ACTORS.items():
                am = arx.search(tl)
                if not am or am.start() > hm.start():
                    continue
                if _Y_PREP.search(tl):
                    # Dec 24 2026: a deployment to a peace / monitoring mission is not escalation
                    if _PM.is_mission(tl) or _SM.about(head):    # the Houthis "deploy" the mines, not the coalition
                        continue
                    lv = 3
                elif _Y_KINETIC.search(without_denied_attack(tl)) and not _Y_THREAT.search(tl):
                    lv = 4
                elif _Y_THREAT.search(tl):
                    lv = 2
                else:
                    continue
                inbound[aname].setdefault(lv, {}).setdefault(outlet, (title[:140], False))
    out = {'vectors': {}, 'detail': {}, 'sea_mines': _SM.summary(mines)}
    for vname, hits in vec.items():
        g, raw, why = _y_gate(hits)
        out['vectors'][vname] = g
        out['detail'][vname] = {'gated': g, 'raw': raw, 'reason': why}
    for tname, hits in by_target.items():
        g, raw, why = _y_gate(hits)
        out['vectors'][f'strike_{tname}'] = g
        out['detail'][f'strike_{tname}'] = {'gated': g, 'raw': raw, 'reason': why}
    for aname, hits in inbound.items():
        g, raw, why = _y_gate(hits)
        out['vectors'][f'inbound_{aname}'] = min(g, 4)
        out['detail'][f'inbound_{aname}'] = {'gated': min(g, 4), 'raw': raw, 'reason': why}
    return out


def run_houthi_rhetoric_scan(days=3):
    """Full Houthi rhetoric scan"""
    print(f"[Yemen Rhetoric] Starting scan ({days}-day window)...")

    articles = fetch_rhetoric_articles(days)

    # v2.3.0 Dec 19 2026: an empty fetch is a sensor outage, not a quiet
    # Yemen. On Dec 19 a 0-article scan (15:29 UTC) overwrote the cache with
    # "Monitoring" and the ME BLUF read Yemen at T0 until the next scan.
    if not articles:
        _prev = _redis_get(RHETORIC_CACHE_KEY)
        print("[Yemen Rhetoric] ⚠️  0 articles fetched -- keeping the previous scan, not publishing a blank one")
        if isinstance(_prev, dict):
            _prev['last_scan_empty_at'] = datetime.now(timezone.utc).isoformat()
            return _prev
        return {'success': False, 'error': 'no_articles', 'timestamp': datetime.now(timezone.utc).isoformat()}

    # US spoke (Dec 24 2026): reads the articles above, no fetch of its own.
    try:
        import us_spoke_countries
        us_spoke_countries.run('yemen', articles)
    except Exception as _us_err:
        print(f"[US spokes] yemen skipped: {str(_us_err)[:80]}")
    # China's line (Dec 27 2026): the articles above and one search of its own. It never moves this country's level.
    try:
        import china_gulf_lines
        china_gulf_lines.run('yemen', articles)
    except Exception as _cn_err:
        print(f"[China lines] yemen skipped: {str(_cn_err)[:80]}")
    try:                            # Dec 27 2026: who said what, from the articles above
        import leader_voices
        leader_voices.run('yemen', articles)
    except Exception as _lv_err:
        print(f"[Leader voices] yemen skipped: {str(_lv_err)[:80]}")
    # Armed-group lines (Dec 26 2026): Islamic State, al-Qaeda, Hizballah. The same articles, no fetch.
    try:
        import network_spokes
        network_spokes.run('yemen', articles)
    except Exception as _net_err:
        print(f"[Network spokes] yemen skipped: {str(_net_err)[:80]}")
    actor_results, theatre_summary = classify_articles(articles)

    # Post archive (Dec 19 2026): keep a copy of flagged Telegram / Bluesky / Lemmy posts
    # shown as evidence on this tracker, before a channel deletes them.
    try:
        import post_archive
        post_archive.flag_from_actors(actor_results, 'yemen', pool=articles)
    except Exception as _pa_err:
        print(f"[PostArchive] yemen hook skipped: {str(_pa_err)[:80]}")

    # -- v2.2.0: corroboration gate on the two threat vectors + target split
    try:
        corroboration = _corroborate_and_split(articles)
        # Dec 24 2026: Somaliland is gated too -- it counts toward the overall level.
        for _v, _key in (('maritime', 'maritime_max_level'), ('direct_strike', 'direct_strike_max_level'),
                         ('ground', 'ground_max_level'), ('somaliland', 'somaliland_max_level')):
            _g = corroboration['vectors'].get(_v)
            if _g is not None and _g < theatre_summary[_key]:
                print(f"[Yemen Rhetoric] {_v}: L{theatre_summary[_key]} -> L{_g} "
                      f"({corroboration['detail'][_v]['reason']})")
                theatre_summary[_key] = _g
    except Exception as _e:
        corroboration = {'vectors': {}, 'detail': {}, 'error': f'{type(_e).__name__}: {str(_e)[:120]}'}
        print(f"[Yemen Rhetoric] corroboration gate failed (ungated reads kept): {_e}")

    # Overall escalation level (max of all THREAT vectors — diplomacy excluded)
    max_maritime   = theatre_summary['maritime_max_level']
    max_strike     = theatre_summary['direct_strike_max_level']
    max_somaliland = theatre_summary['somaliland_max_level']
    max_ground     = theatre_summary['ground_max_level']      # v2.3.0
    max_level      = max(max_maritime, max_strike, max_somaliland, max_ground)

    # ── Compute theatre-level specificity score (avg of scored articles) ──
    spec_scores = theatre_summary.get('specificity_scores', [])
    theatre_specificity = round(sum(spec_scores) / len(spec_scores), 1) if spec_scores else 0

    # ══════════════════════════════════════════════════════════════
    # v2.1: NUANCED RHETORIC SCORE (0-100)
    # Lifted from old max_level*20 to canonical Lebanon/Iran-style scoring:
    # - Threat vectors contribute weighted points (max 75)
    # - Hot actors at L3+ add bonus (max 15)
    # - Coordination signals add bonus (max 10)
    # - Migration OUT (escalatory) adds points (max +8)
    # - Migration RETURN (de-escalatory) subtracts points (max -8)
    # - Diplomatic track REDUCES score (modifier -1 to -15)
    # - Final score floored at 0, capped at 100
    # ══════════════════════════════════════════════════════════════
    score = 0

    # Threat vectors — Maritime weighted highest (Bab el-Mandeb is THE signal)
    score += max_maritime   * 8    # max 40 — primary signal
    score += max_strike     * 6    # max 30 — direct strike on UAE/KSA/Israel
    score += max_somaliland * 1    # max 5  — peripheral signal
    score += max_ground     * 5    # max 25 — v2.3.0: Yemen's own front lines

    # Cap threat vectors at 75
    score = min(score, 75)

    # Hot actor bonus: actors at level 3+ contribute escalation pressure
    # v2.3.0: read the actor's own vector scores, capped at the gated theatre
    # level. v2.2 read 'max_escalation_level', a field nothing set, so this
    # bonus was always 0.
    hot_actors = sum(
        1 for ar in actor_results.values()
        if min(max(ar.get('maritime_score', 0) or 0, ar.get('direct_strike_score', 0) or 0,
                   ar.get('ground_score', 0) or 0), max_level) >= 3
    )
    score += min(hot_actors * 5, 15)

    # Coordination bonus (Iran-Houthi signal coupling)
    coord_count = len(theatre_summary.get('coordination_signals', []))
    score += min(coord_count * 5, 10)

    # ── BIDIRECTIONAL MIGRATION MODIFIER ──
    # Out  = people fleeing → conditions worsening → +pressure
    # Return = people coming back → confidence returning → -pressure
    # Net effect can cancel (e.g., displacement + organized return = roughly stable).
    migration_out_level    = theatre_summary.get('migration_out_max', 0)
    migration_return_level = theatre_summary.get('migration_return_max', 0)

    migration_out_modifier_map = {
        0: 0, 1: 1, 2: 2, 3: 4, 4: 6, 5: 8,    # adds pressure
    }
    migration_return_modifier_map = {
        0: 0, 1: -1, 2: -2, 3: -4, 4: -6, 5: -8,    # reduces pressure
    }

    migration_out_modifier    = migration_out_modifier_map.get(migration_out_level, 0)
    migration_return_modifier = migration_return_modifier_map.get(migration_return_level, 0)
    migration_net_modifier    = migration_out_modifier + migration_return_modifier

    score += migration_net_modifier

    # ── DIPLOMATIC TRACK MODIFIER (canonical pattern) ──
    # Active negotiations REDUCE the threat score. Floored at 0.
    diplomatic_level = theatre_summary.get('diplomatic_max', 0)
    diplomatic_modifier_map = {
        0: 0,    # Quiet
        1: -1,   # Background diplomatic mentions
        2: -3,   # Diplomatic push (peace talks language)
        3: -6,   # Mediator activity (Oman, UN envoy, Saudi brokerage)
        4: -10,  # Active negotiations / direct talks (Riyadh delegation)
        5: -15,  # Agreement reached / signed (ceasefire roadmap)
    }
    diplomatic_modifier = diplomatic_modifier_map.get(diplomatic_level, 0)
    score += diplomatic_modifier

    # Final clamp
    rhetoric_score = max(0, min(100, int(score)))

    # ── v2.1: Determine net migration label for display ──
    if migration_out_level >= 3 and migration_return_level >= 3:
        migration_net_label = 'Mixed Flows'
    elif migration_out_level >= 3:
        migration_net_label = 'Outbound Pressure'
    elif migration_return_level >= 3:
        migration_net_label = 'Return Activity'
    elif migration_out_level >= 1 or migration_return_level >= 1:
        migration_net_label = 'Background Movement'
    else:
        migration_net_label = 'Quiet'

    result = {
        'success': True,
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'days_analyzed': days,
        'total_articles': len(articles),
        'theatre': 'Yemen / Red Sea',
        # v2.1: Nuanced score (replaces max_level*20)
        'rhetoric_score': rhetoric_score,
        'theatre_score': rhetoric_score,    # backward compat field
        'theatre_level': ESCALATION_LEVELS.get(max_level, {}).get('label', 'Unknown'),
        'theatre_escalation_level': max_level,
        'theatre_escalation_label': ESCALATION_LEVELS.get(max_level, {}).get('label', 'Baseline'),
        'theatre_escalation_color': ESCALATION_LEVELS.get(max_level, {}).get('color', '#6b7280'),
        'theatre_color': ESCALATION_LEVELS.get(max_level, {}).get('color', '#6b7280'),
        # Threat vectors
        'maritime_level': max_maritime,
        'maritime_label': ESCALATION_LEVELS.get(max_maritime, {}).get('label', 'Monitoring'),
        'direct_strike_level': max_strike,
        'direct_strike_label': ESCALATION_LEVELS.get(max_strike, {}).get('label', 'Monitoring'),
        'somaliland_level': theatre_summary['somaliland_max_level'],
        'somaliland_label': ESCALATION_LEVELS.get(
            theatre_summary['somaliland_max_level'], {}).get('label', 'Baseline'),
        # v2.3.0: ground fronts (Taiz, Marib, al-Jawf, Lahij, coast)
        'ground_level': max_ground,
        'ground_label': ESCALATION_LEVELS.get(max_ground, {}).get('label', 'Monitoring'),
        # Backward-compat ceasefire fields
        'ceasefire_level': theatre_summary['ceasefire_max_level'],
        'ceasefire_label': ESCALATION_LEVELS.get(
            theatre_summary['ceasefire_max_level'], {}).get('label', 'None'),
        # ── v2.1: Diplomatic Track (canonical) ──
        'diplomatic_track_active':   theatre_summary['diplomatic_max'] >= 2,
        'diplomatic_modifier':       diplomatic_modifier,
        'diplomatic_label_detailed': {
            0: 'Quiet',
            1: 'Background Mentions',
            2: 'Diplomatic Push',
            3: 'Mediator Activity',
            4: 'Active Negotiations',
            5: 'Agreement Reached',
        }.get(diplomatic_level, 'Quiet'),
        # ── v2.1: Bidirectional Migration ──
        'migration_out_level':       migration_out_level,
        'migration_out_label':       ESCALATION_LEVELS.get(migration_out_level, {}).get('label', 'Baseline'),
        'migration_return_level':    migration_return_level,
        'migration_return_label':    ESCALATION_LEVELS.get(migration_return_level, {}).get('label', 'Baseline'),
        'migration_out_modifier':    migration_out_modifier,
        'migration_return_modifier': migration_return_modifier,
        'migration_net_modifier':    migration_net_modifier,
        'migration_net_label':       migration_net_label,
        'migration_out_signals':     theatre_summary.get('migration_out_signals', [])[:5],
        'migration_return_signals':  theatre_summary.get('migration_return_signals', [])[:5],
        # Actors / signals / specificity
        'actors': actor_results,
        'coordination_signals': theatre_summary['coordination_signals'][:5],
        'proxy_mentions': theatre_summary.get('proxy_mentions', [])[:8],   # v2.3.0
        'conditional_threats': theatre_summary.get('conditional_threats', [])[:8],
        'specificity_score': theatre_specificity,
        # v2.2.0: readable vectors for the BLUF / Actor Matrix, and the gate's reasons
        'vector_levels': {
            'maritime': max_maritime,
            'somaliland': theatre_summary['somaliland_max_level'],
            'ground': max_ground,
            **{k: v for k, v in corroboration.get('vectors', {}).items()
               if k not in ('maritime', 'direct_strike', 'ground')},
        },
        'corroboration': corroboration.get('detail', {}),
        'sea_mines': corroboration.get('sea_mines'),     # Jan 1 2027: None, or the line for the page
        'version': '2.3.0-yemen-ground-fronts'
    }

    # Dec 23 2026: the shared level rule (level_gate.py) has the last word on
    # the theatre level, before anything is cached or written for other
    # trackers: volume reaches L2; L3 needs changing rhetoric or converging
    # threads; L4+ needs two kinds of support. The raw level stays in
    # result['level_gate'].
    _city_act = None
    try:
        import level_gate
        try:
            import war_floor
            _city_act = war_floor.news_act(articles, city_taken)     # a city's fall holds L4 alone, like an attack
        except Exception:
            _city_act = None
        result = level_gate.apply(result, 'yemen', ladder=ESCALATION_LEVELS, articles=articles, act=_city_act)
        max_level = result.get('theatre_escalation_level', max_level)
        result['theatre_level'] = ESCALATION_LEVELS.get(max_level, {}).get('label', 'Unknown')
    except Exception as _lg_err:
        print(f"[Yemen Rhetoric] level gate skipped: {str(_lg_err)[:80]}")
    # Dec 28 2026, the site owner's rule: a country at war rests at L3. L4 and L5 keep their own
    # rules. L2 needs a peace between the two sides and then 30 quiet days (war_floor.py).
    try:
        import war_floor
        import l4_memory
        _own_rule = (MARITIME_TRIGGERS, DIRECT_STRIKE_TRIGGERS, GROUND_TRIGGERS)
        result = war_floor.hold(result, 'yemen', articles, _redis_get, _redis_set, ladder=ESCALATION_LEVELS,
                                # Jan 1 2027: a confirmed L4 stays for 48 hours through a scan that lost it (l4_memory.py)
                                own=_city_act, reads=l4_memory.phrases(*_own_rule), rule=_own_rule + (_CITY_RX, city_taken))
        max_level = result.get('theatre_escalation_level', max_level)
        result['theatre_level'] = ESCALATION_LEVELS.get(max_level, {}).get('label', 'Unknown')
    except Exception as _wf_err:
        print(f"[War Floor] yemen skipped: {str(_wf_err)[:80]}")

    # v2.2.0: every actor carries a level (was absent -> interpreter read 0 / None),
    # never above the gated theatre maximum.
    for _ar in actor_results.values():
        _lv = max(_ar.get('maritime_score', 0) or 0, _ar.get('direct_strike_score', 0) or 0,
                  _ar.get('somaliland_score', 0) or 0, _ar.get('ground_score', 0) or 0)
        _lv = min(_lv, max_level)
        _ar['escalation_level'] = _lv
        _ar['escalation_label'] = ESCALATION_LEVELS.get(_lv, {}).get('label', 'Monitoring')

    # ── Baseline + silence detection ──
    baselines = _update_actor_baselines(actor_results)
    result['silence_anomalies'] = _detect_silence_anomalies(actor_results, baselines)

    # ── TEMPO EMITTER — Houthi actor slice ──
    # The Houthis claim maritime operations, usually fast. A lengthening
    # time-to-claim, or a drop in claim cadence after high tempo, is signal.
    # mode='actor' in the registry.
    if TEMPO_EMIT_AVAILABLE:
        try:
            _hou = actor_results.get('houthis', {}) or {}
            # Dec 23 2026: RSS items count by feed (source is now the publisher)
            _sources_seen = len({(a.get('feed') or a.get('source') or '') for a in (articles or [])
                                 if a.get('feed') or a.get('source')})
            _tempo_emit(
                'houthis',
                streams={'statements': _hou.get('statement_count', 0)},
                corpus={
                    'articles':      len(articles or []),
                    'sources_live':  _sources_seen,
                    'sources_total': len(RHETORIC_RSS_FEEDS),
                },
            )
        except Exception as _e:
            print(f"[Yemen Rhetoric] Tempo emit failed (non-fatal): {str(_e)[:100]}")

    # ── v2.1: Signal interpretation (so_what, red_lines, historical_matches) ──
    # Wraps in try/except so a bad interpretation never breaks the scan.
    if _INTERPRETER_AVAILABLE and _yemen_interpret_signals:
        try:
            interpretation = _yemen_interpret_signals(result)
            result['interpretation'] = interpretation
            print(f"[Yemen Rhetoric] ✅ Interpretation generated — scenario: "
                  f"{interpretation.get('so_what', {}).get('scenario', 'unknown')}")
        except Exception as e:
            print(f"[Yemen Rhetoric] ⚠️  Interpreter failed: {e}")
            result['interpretation'] = None
    else:
        result['interpretation'] = None

    # ── v2.0: emit canonical top_signals[] for ME BLUF + GPI consumption ──
    if _INTERPRETER_AVAILABLE and _yemen_build_top_signals:
        try:
            result['top_signals'] = _yemen_build_top_signals(result)
            print(f"[Yemen Rhetoric] Built {len(result['top_signals'])} top_signals for BLUF/GPI")
        except Exception as e:
            print(f"[Yemen Rhetoric] build_top_signals error: {str(e)[:120]}")
            result['top_signals'] = []
    else:
        result['top_signals'] = []

    # ── Delta vs prior scans ──
    _redis_set(RHETORIC_CACHE_KEY, result)  # Save first so history is up to date

    # ── History snapshot (unchanged pattern) ──
    try:
        snapshot = json.dumps({
            'ts': datetime.now(timezone.utc).isoformat(),
            'score': rhetoric_score,           # v2.1: nuanced score (was max_level*20)
            'level': max_level,
            'label': ESCALATION_LEVELS.get(max_level, {}).get('label', 'Unknown'),
            'maritime': max_maritime,
            'strikes': max_strike,
            'specificity': theatre_specificity,
            # v2.1: track diplomatic + bidirectional migration in history for trend analysis
            'diplomatic_modifier':     diplomatic_modifier,
            'diplomatic_level':        diplomatic_level,
            'migration_out':           migration_out_level,
            'migration_return':        migration_return_level,
            'migration_net_modifier':  migration_net_modifier,
        })
        HISTORY_KEY = 'rhetoric:yemen:history'
        if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
            import urllib.parse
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
            print(f"[Yemen Rhetoric] History snapshot saved")
    except Exception as e:
        print(f"[Yemen Rhetoric] History append error (non-fatal): {e}")

    # ── Delta (reads history written above) ──
    result['delta'] = _compute_delta()

    # ── Cross-theater coordination ──
    _write_crosstheater_signal(result)
    result['crosstheater_coordination'] = _detect_crosstheater_coordination()

    # ── Re-save with all enriched fields ──
    _redis_set(RHETORIC_CACHE_KEY, result)
    # v2.3.0: also under the canonical key. cascade_detector,
    # humanitarian_convergence_detector and country_voice read
    # 'rhetoric:yemen:latest', which nothing wrote, so Yemen was missing there.
    _redis_set(CANONICAL_CACHE_KEY, result)

    print(f"[Yemen Rhetoric] ✅ Complete. Theatre level: {result['theatre_level']} | Specificity: {theatre_specificity}/10 | Delta: {result.get('delta', {}).get('direction', 'n/a')}")
    return result

def _bg_rhetoric_scan():
    global _rhetoric_running
    try:
        run_houthi_rhetoric_scan()
    except Exception as e:
        print(f"[Yemen Rhetoric] Background scan error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        with _rhetoric_lock:
            _rhetoric_running = False


def _start_periodic_scan(interval_hours=12):
    """Start periodic background rhetoric scan"""
    def _loop():
        time.sleep(90)  # Stagger startup -- give backend time to stabilize
        # Oct 18 2026 -- one instance runs this (instance_lock v1.1.0 leader;
        # the other Render instance serves pages and stands by).
        try:
            from instance_lock import my_turn as _my_turn
        except ImportError:
            _my_turn = lambda job: True   # no lock module: run (fail-open)
        while True:
            if not _my_turn('yemen_rhetoric_scan'):
                continue
            try:
                run_houthi_rhetoric_scan()
            except Exception as e:
                print(f"[Yemen Rhetoric] Periodic scan error: {e}")
            time.sleep(interval_hours * 3600)
    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    print(f"[Yemen Rhetoric] ✅ Periodic scan thread started ({interval_hours}h cycle)")


# ============================================
# ROUTE REGISTRATION
# ============================================
def register_houthi_rhetoric_routes(app):
    """Register Yemen rhetoric endpoints on ME Flask app"""

    _start_periodic_scan(interval_hours=12)

    @app.route('/api/rhetoric/yemen', methods=['GET'])
    def yemen_rhetoric():
        force = request.args.get('force', 'false').lower() == 'true'
        days  = int(request.args.get('days', 3))
        global _rhetoric_running

        if not force:
            cached = _redis_get(RHETORIC_CACHE_KEY)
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

            # Trigger background scan
            with _rhetoric_lock:
                if not _rhetoric_running:
                    _rhetoric_running = True
                    t = threading.Thread(target=_bg_rhetoric_scan, daemon=True)
                    t.start()

            return jsonify({
                'success': True,
                'cached': False,
                'scan_in_progress': True,
                'message': 'Yemen rhetoric scan in progress. Refresh in 60 seconds.',
                'theatre': 'Yemen / Red Sea',
                'theatre_score': 0,
                'theatre_level': 'Scanning...',
                'version': '1.3.0-yemen-rhetoric-arabic-hebrew'
            })

        result = run_houthi_rhetoric_scan(days=days)
        return jsonify(result)

    @app.route('/api/rhetoric/yemen/summary', methods=['GET'])
    def yemen_rhetoric_summary():
        cached = _redis_get(RHETORIC_CACHE_KEY)
        if cached:
            return jsonify({
                'success': True,
                # v2.1: Nuanced score
                'rhetoric_score': cached.get('rhetoric_score', 0),
                'theatre_score':  cached.get('theatre_score', 0),
                'theatre_level':  cached.get('theatre_level', 'Unknown'),
                'theatre_escalation_level': cached.get('theatre_escalation_level', 0),
                'theatre_color':  cached.get('theatre_color', '#6b7280'),
                # Threat vectors
                'maritime_level':      cached.get('maritime_level', 0),
                'direct_strike_level': cached.get('direct_strike_level', 0),
                'somaliland_level':    cached.get('somaliland_level', 0),
                # Diplomatic
                'ceasefire_level':           cached.get('ceasefire_level', 0),
                'diplomatic_track_active':   cached.get('diplomatic_track_active', False),
                'diplomatic_modifier':       cached.get('diplomatic_modifier', 0),
                'diplomatic_label_detailed': cached.get('diplomatic_label_detailed', 'Quiet'),
                # Migration (bidirectional)
                'migration_out_level':    cached.get('migration_out_level', 0),
                'migration_out_label':    cached.get('migration_out_label', 'Baseline'),
                'migration_return_level': cached.get('migration_return_level', 0),
                'migration_return_label': cached.get('migration_return_label', 'Baseline'),
                'migration_net_modifier': cached.get('migration_net_modifier', 0),
                'migration_net_label':    cached.get('migration_net_label', 'Quiet'),
                'timestamp': cached.get('timestamp'),
                'cached': True
            })
        return jsonify({'success': False, 'message': 'No cached data yet'})

    @app.route('/api/rhetoric/yemen/history', methods=['GET'])
    def yemen_rhetoric_history():
        """Rolling history of rhetoric snapshots — last 120 entries (~30 days)."""
        from flask import request as flask_request
        try:
            limit = int(flask_request.args.get('limit', 120))
            limit = max(1, min(limit, 120))
            HISTORY_KEY = 'rhetoric:yemen:history'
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
                'theatre': 'Yemen / Red Sea',
                'history_key': 'rhetoric:yemen:history',
                'count': len(entries),
                'entries': entries,   # [{ts, score, level, label, maritime, strikes}, …]
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    print("[Yemen Rhetoric] ✅ Routes registered: /api/rhetoric/yemen, /api/rhetoric/yemen/summary, /api/rhetoric/yemen/history")
