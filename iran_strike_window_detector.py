"""
iran_strike_window_detector.py
================================================================
ASIFAH ANALYTICS — Iran Strike Window Detector v1.5.0
================================================================

Updated Dec 31 2026 (v1.5.0): US FORCES THAT MOVE IN are a sign of their own (bombers, carriers,
  tankers, fighters). The military tracker looks for fixed phrases, so "B-2 bombers deploy to Diego
  Garcia" lit nothing. Full weight needs the same kind of force on two outlets, one of them a
  newsroom. The watch also makes two free Google News searches of its own for each Iran scan.

Updated Dec 31 2026 (v1.4.0):
  (1) IT RUNS WITH EVERY IRAN SCAN. Before, it ran only when someone opened a page and no saved
      result was left, so the Iran page read an empty box most of the time. The scan now hands over
      the stories it already has. No new searches.
  (2) IT READS THE NEWS, not only Telegram and Bluesky.
  (3) THREE SIGNS IT COULD NOT READ (iran_strike_signs.py): reported plans for strikes, US aircraft or
      staff that leave a Gulf base, and Israeli cities that open shelters. Posts alone are a rumor
      and weigh half. Posts alone never lift the watch above normal: a news outlet has to show a sign.
  (4) WHO SPEAKS. "Our forces are locked and loaded" from Iran's foreign minister counted as US
      preparation, six times. Iran's own warnings are out, and one story counts once.
  (5) THE ISRAELI GATE HAS PASSED: Eisenkot was sworn in on Dec 10 2026. The text said "pending".

Updated Dec 5 2026 (v1.3.0):
  (1) MULTI-DAY RELIGIOUS WINDOWS. Hanukkah was stored as one day, so on its
      second day the detector said "ended 2 days ago". Holidays now have a
      start AND an end (Hanukkah 4-12 Dec 2026, Hajj, Ramadan, Passover) and
      read "during" while they run. Day counts use calendar dates.
  (2) DECISION GATE. A principal can name a precondition for action. On
      3 Dec 2026 the US President said renewed Israeli strikes on Iran "would
      certainly make sense" once a new Israeli government is formed; Eisenkot
      planned to announce his government on Sun 6 Dec, swearing-in expected
      by Wed 9 Dec. The gate is tracked through its stages (forming ->
      announced -> confidence vote -> sworn in) and scores only when a
      principal has tied action to it AND the gate is passing.
  (3) ON-RECORD IS NOT RUMOUR. A presidential statement relayed by an OSINT
      influencer channel was counted as a 0.5 "rumoured" signal. Statements
      with on-record attribution ("Trump said") are now excluded from the
      rumour count and read by the decision gate instead.
  (4) HOSTILITIES ALREADY UNDER WAY. Aircraft downed near Hormuz, tankers
      hit, Iranian boats destroyed were matching "air defenses" in the
      PREPARATION list. They are now a separate context flag
      (hostilities_active, two-outlet rule) and are kept out of the
      preparation signal. The composite measures conditions for a RETURN TO
      STRIKES ON IRANIAN TERRITORY, not whether fighting is happening at sea.
  (5) US LEADERSHIP CHURN (context, never scored) from us_principal_watch.

Built May 22 2026.
Updated Oct 31 2026 (v1.2.0): (1) CALENDAR HONESTY -- the religious-date
list ended in September 2026, so the multiplier had silently read "no window"
for six weeks. Extended to mid-2027 (incl. Nowruz, Ramadan, Eid, Hanukkah)
and the result now says when the list runs out (calendar_coverage) instead
of reading 'inactive'. (2) PREPARATION FROM THE ARTICLE POOL -- the
pre-strike signal only fired when the military tracker matched one of a few
exact phrases ("pentagon orders deployment"); late-Oct reporting (strike
options briefed, cargo planes into Nevatim/Ovda, munitions and air defences
moved, plans "after the midterms") matched none. The detector now also
scans its own pool, Iran-context-gated. (3) Diplomatic suppression learns
the late-Oct channel: Qatari mediators, the Vance letter, offers of direct
talks.
Updated May 24 2026 (v1.1.0): Added DIPLOMATIC SUPPRESSION FACTOR —
a negative multiplier that reduces composite score when active Iran-US
diplomatic-track signals are detected. Reads Iran rhetoric ceasefire_level
and Pakistan rhetoric proxy_mediation_level fingerprints from Redis, plus
scans article pool for Trump 'largely negotiated' / Munir mediation /
14-clause MOU language. Cap: max -25% suppression. Does NOT drive
composite to zero — kept honest per convergence-not-prediction discipline
(strikes have happened during active diplomacy historically, e.g. 1973
Yom Kippur). Architectural mirror of diplomatic_modifier in Iran tracker.
PURPOSE
-------
Detects "operational window" conditions for potential US/Israel kinetic
action against Iran. Pulls signals from:
  - GDELT / RSS / News articles (passed in by caller)
  - Telegram via fetch_telegram_signals_iran() AND fetch_telegram_signals_israel()
  - Bluesky ME via fetch_bluesky_for_target('iran') and 'israel'
  - Existing military_tracker fingerprints (read from Redis)

SIGNAL CLASSES
--------------
  OSINT signals (verifiable, weight 1.0 each):
    1. Iran airspace closures (Tehran, Mehrabad, Imam Khomeini)
    2. Regional NOTAM cluster (UAE, Iraq, Jordan, Bahrain, Kuwait,
       Qatar, Israel, Saudi) — 2+ regional = high confidence
    3. Pre-strike posture — reads military_tracker iran_kinetic prose
    4. Embassy posture — reads base_evacuation signals from MIL
    5. Adversary defensive — IRGC dispersal, Iranian internal alerts,
       Iran civil defense activation (via Iranian Telegram channels)
    6. Principal-to-principal friction — Trump-Bibi calls, NSC
       activity, Israeli war cabinet meetings

  Rumored signals (weight 0.5 each, flagged):
    7. OSINT-Defender / WarTranslated / ClashReport / IntelSlava
       Iran-specific claims (from their Telegram + Bluesky channels)

  Calendar multipliers (act as amplifiers, NOT standalone signals):
    A. Market timing — US long weekend / holiday (x0.20)
    B. Religious calendar — Eid al-Adha, Hajj, Yom Kippur (x0.20)
    C. Lunar phase — new moon +/- 3 days = stealth-ops window (x0.15)
    D. POTUS location — DC vs Mar-a-Lago anomaly on weekend (x0.20)

  Final score = sum(OSINT signals) * (1.0 + sum(active multipliers))

ANALYTICAL PHILOSOPHY
---------------------
Reports WHAT signals are present, NOT WHETHER action is imminent.
Composite score is a *convergence* indicator. Frontend prose includes
explicit disclaimer.

Calendar signals are MULTIPLIERS, not standalone — otherwise we'd
generate monthly false positives.

BANDS
-----
  0.0-2.9   normal       (no convergence pattern)
  3.0-4.4   elevated     (early convergence — 2-3 weak signals)
  4.5-5.9   high         (clear convergence — 3-4 signals)
  6.0+      critical     (multi-signal convergence — 4+ OSINT signals)
================================================================
"""

import os
import json
import re
import threading
from datetime import datetime, timezone, timedelta
from math import cos, pi

try:
    import requests
except ImportError:
    requests = None

# ── Optional ingestion modules (graceful degrade) ──────────────────────
try:
    from telegram_signals import (
        fetch_telegram_signals_iran,
        fetch_telegram_signals_israel,
    )
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False
    print("[Strike Window] Telegram unavailable — degrading gracefully")

try:
    from bluesky_signals_me import fetch_bluesky_for_target as fetch_bluesky_me
    BLUESKY_ME_AVAILABLE = True
except ImportError:
    BLUESKY_ME_AVAILABLE = False
    print("[Strike Window] Bluesky ME unavailable — degrading gracefully")

try:
    import iran_strike_signs as iss
except ImportError as _iss_err:
    iss = None
    print("[Strike Window] iran_strike_signs unavailable: %s" % str(_iss_err)[:80])

# Optional: pattern memory module
try:
    from strike_window_history import save_snapshot, find_similar_events
    HISTORY_AVAILABLE = True
except ImportError:
    HISTORY_AVAILABLE = False


# ════════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ════════════════════════════════════════════════════════════════════════

UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL')   or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')

STRIKE_WINDOW_CACHE_KEY  = 'iran_strike_window:current'
STRIKE_WINDOW_CACHE_TTL  = 13 * 3600   # two Iran scans (every 6h) and an hour

DETECTOR_VERSION = '1.6.0'
DEFAULT_HOURS_BACK = 48   # 2-day look-back for environmental signals

OSINT_SIGNAL_WEIGHT  = 1.0
RUMORED_SIGNAL_WEIGHT = 0.5

BAND_THRESHOLDS = {
    'normal':   0.0,
    'elevated': 3.0,
    'high':     4.5,
    'critical': 6.0,
}


# ════════════════════════════════════════════════════════════════════════
# IRAN AIRSPACE KEYWORDS
# ════════════════════════════════════════════════════════════════════════
IRAN_AIRSPACE_KEYWORDS = [
    'tehran airspace closed', 'iran airspace closed', 'iranian airspace closed',
    'closed airspace over tehran', 'closed airspace iran',
    'tehran airport closed', 'imam khomeini airport closed',
    'mehrabad airport closed', 'mehrabad closed',
    'iran flight ban', 'iran no-fly', 'iranian flight ban',
    'iran airspace notam', 'tehran notam',
    'flights diverted iran', 'flights cancelled iran',
    'air corridor closed iran',
]


# ════════════════════════════════════════════════════════════════════════
# REGIONAL NOTAM KEYWORDS
# ════════════════════════════════════════════════════════════════════════
REGIONAL_NOTAM_KEYWORDS = {
    'uae': [
        'uae airspace closed', 'uae closes airspace', 'dubai airspace closed',
        'abu dhabi airspace closed', 'dubai airport closed', 'dxb closed',
        'uae notam', 'uae flight ban', 'emirates flights suspended',
    ],
    'iraq': [
        'iraq airspace closed', 'baghdad airspace closed', 'baghdad airport closed',
        'iraq closes airspace', 'iraq notam', 'iraq flight ban',
        'iraqi airspace closed', 'erbil airspace closed',
    ],
    'jordan': [
        'jordan airspace closed', 'amman airspace closed', 'jordanian airspace closed',
        'jordan closes airspace', 'jordan notam', 'queen alia airport closed',
    ],
    'bahrain': [
        'bahrain airspace closed', 'bahrain closes airspace', 'manama airspace',
        'bahrain notam', 'bahrain flight ban',
    ],
    'kuwait': [
        'kuwait airspace closed', 'kuwait closes airspace', 'kuwait notam',
        'kuwait flight ban', 'kuwait airport closed',
    ],
    'qatar': [
        'qatar airspace closed', 'qatar closes airspace', 'doha airspace closed',
        'qatar notam', 'qatar airways suspended', 'doha airport closed',
    ],
    'israel': [
        'israel airspace closed', 'ben gurion closed', 'ben gurion airport closed',
        'israel notam', 'tel aviv airspace closed', 'israeli flight ban',
    ],
    'saudi_arabia': [
        'saudi airspace closed', 'saudi arabia closes airspace', 'riyadh airspace closed',
        'jeddah airspace closed', 'saudi notam',
    ],
}


# ════════════════════════════════════════════════════════════════════════
# ADVERSARY DEFENSIVE KEYWORDS
# ════════════════════════════════════════════════════════════════════════
ADVERSARY_DEFENSIVE_KEYWORDS = [
    # IRGC mobilization
    'irgc dispersal', 'irgc mobilization', 'irgc forces mobilized',
    'sepah mobilized', 'sepah dispersal', 'sepah pasdaran alert',
    'basij mobilization', 'basij activated',
    # Air defense
    'iranian air defense activated', 'iranian air defense alert',
    'iran air defense scrambled', 'bavar 373 activated',
    'iran tor m1 deployed', 'iranian s-300 active',
    'khordad 15 active', '15 khordad active',
    # Internal/civil defense
    'iran internal alert', 'iran nationwide alert',
    'iran civil defense', 'iranian civil defense drill',
    'iran shelter drill', 'iran preparedness',
    # Comms/cyber
    'iranian military communications', 'iranian military blackout',
    'iran cyber blackout', 'iran internet shutdown',
    'iran communications jammed',
    # Nuclear sites
    'iranian missile bases dispersed', 'iran hardened sites alert',
    'fordow active', 'fordow alert', 'natanz alert', 'parchin alert',
    'iran nuclear facility lockdown', 'isfahan facility alert',
    'arak alert', 'bushehr alert',
    # General
    'iran forces dispersal', 'iran military prepositioning',
    'iran combat readiness', 'iran armed forces alert',
]


# ════════════════════════════════════════════════════════════════════════
# PRINCIPAL FRICTION KEYWORDS
# ════════════════════════════════════════════════════════════════════════
PRINCIPAL_FRICTION_KEYWORDS = [
    # Trump-Netanyahu direct
    'trump bibi call', 'trump netanyahu call', 'trump-netanyahu call',
    'trump-bibi call', 'trump calls bibi', 'trump calls netanyahu',
    'trump bibi heated', 'trump netanyahu heated',
    'trump netanyahu disagree', 'trump bibi disagree',
    'trump netanyahu argument', 'trump bibi argument',
    'trump rebuffs netanyahu', 'trump pushes back netanyahu',
    'netanyahu pushes trump', 'bibi pushes trump',
    'trump israel friction', 'trump israel disagree',
    'trump warns netanyahu', 'trump warns bibi',
    # NSC / Situation Room
    'nsc meeting iran', 'national security council iran',
    'situation room iran', 'sit room iran',
    'principals committee iran', 'deputies committee iran',
    'oval office iran meeting',
    'emergency nsc meeting', 'urgent nsc meeting',
    'urgent national security meeting',
    # Cabinet movement
    'secdef pentagon late', 'cabinet officials gather',
    'cabinet meeting iran', 'urgent cabinet meeting',
    # Israeli war cabinet
    'netanyahu war cabinet', 'israeli war cabinet meeting',
    'idf chief of staff statement', 'mossad chief meeting',
    'gallant emergency meeting',
    # Intelligence
    'cia director iran briefing', 'dni iran briefing',
]


# ════════════════════════════════════════════════════════════════════════
# DIPLOMATIC SUPPRESSION KEYWORDS (v1.1.0 — May 24 2026)
# ────────────────────────────────────────────────────────────────────────
# These keywords are scanned in the article pool to detect ACTIVE Iran-US
# diplomatic-track signals. When 2+ fire, they trigger a negative
# multiplier capped at -25% on the composite score.
#
# IMPORTANT: This is NOT a prediction of no strike. It is HONEST
# acknowledgment that operational windows narrow when diplomatic windows
# widen. Strikes have occurred during active diplomacy historically
# (e.g. 1973 Yom Kippur). The suppression is capped at -25% so the
# composite is never driven to zero by diplomacy alone.
#
# Reads from THREE sources:
#   1. Article-pool keyword scan (this list)
#   2. Iran rhetoric tracker fingerprint: ceasefire_level >= 3
#   3. Pakistan rhetoric tracker fingerprint: proxy_mediation_level >= 3
# ════════════════════════════════════════════════════════════════════════
DIPLOMATIC_SUPPRESSION_KEYWORDS = [
    # Trump Truth Social deal framing (May 22-24 2026)
    'largely negotiated', 'iran deal largely negotiated',
    'iran us deal largely negotiated', 'iran us peace deal',
    'iran us peace agreement', 'iran agreement reached',
    'iran us framework agreed', 'iran deal announced',
    'iran us final agreement', 'iran us framework agreement',
    'iran us memorandum of understanding', 'iran us mou',
    'iran 14-clause framework', 'iran 14 clause mou',
    'iran us draft agreement', 'iran formal response',
    'us formal response iran',
    # Munir mediation specific
    'munir tehran', 'munir iran', 'asim munir tehran',
    'field marshal munir', 'pakistan army chief tehran',
    'pakistan delivers iran proposal', 'pakistan iran us mediation',
    'munir mediates iran', 'munir shuttle iran',
    # Witkoff envoy activity
    'witkoff islamabad', 'witkoff tehran', 'witkoff iran shuttle',
    'witkoff envoy iran', 'witkoff mediation iran',
    # Iran-side framing (positive signals)
    'trend toward rapprochement', 'rapprochement iran us',
    'iran us encouraging progress', 'final understanding iran',
    'iran nuclear talks resume', 'iran nuclear talks restart',
    'iran ceasefire extension', 'trump extends iran ceasefire',
    # v1.2.0 (Oct 31 2026) -- the late-Oct channel: Qatar carries the Vance
    # letter (delivered Oct 26), Qatari mediators back in Tehran Oct 30.
    'qatari mediators', 'qatari mediation', 'qatar mediates iran',
    'mediators return to tehran', 'vance letter', 'vance offered direct talks',
    'vance proposes direct talks', 'direct talks with iran', 'rezaei vance',
    'oman mediation iran', 'iran responds to us proposal',
    # Hormuz reopening agreement language
    'hormuz reopening agreement', 'iran hormuz deal',
    'iran agrees hormuz', 'iran us hormuz agreement',
    # Nuclear concession framing
    'iran dismantles natanz', 'iran dismantles fordow',
    'iran dismantles isfahan', 'iran surrenders heu',
    'iran heu stockpile surrendered',
]


# ════════════════════════════════════════════════════════════════════════
# RUMORED SIGNALS
# ════════════════════════════════════════════════════════════════════════
RUMORED_OSINT_HANDLES = [
    'osintdefender', 'osint defender', 'sentdefender',
    'wartranslated', 'war translated',
    'clashreport', 'clash report',
    'intelslava', 'intel slava',
    'noelreports', 'noel reports',
    'rageintel', 'rage intel', 'geopwatch', 'geopolitics watch',
]

RUMORED_IRAN_KEYWORDS = [
    'iran strike imminent', 'iran kinetic imminent',
    'iran action this weekend', 'iran strike weekend',
    'us preparing strike iran', 'israel preparing strike iran',
    'iran nuclear strike planning', 'iran target list',
    'b-2 sortie iran', 'iran kinetic operation',
    'sources iran strike', 'sources iran action',
    'aircraft positioning iran', 'naval positioning iran strike',
    'sources iran imminent', 'reports iran imminent',
    'breaking iran strike', 'iran operation imminent',
    'final preparations iran', 'final preparations israel',
]


# ════════════════════════════════════════════════════════════════════════
# REDIS HELPERS
# ════════════════════════════════════════════════════════════════════════

def _redis_get(key):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN and requests):
        return None
    try:
        resp = requests.get(
            f"{UPSTASH_REDIS_URL}/get/{key}",
            headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
            timeout=5,
        )
        data = resp.json()
        if data.get("result"):
            return json.loads(data["result"])
    except Exception as e:
        print(f"[Strike Window] Redis get error ({key}): {str(e)[:100]}")
    return None


def _redis_set(key, value, ttl=STRIKE_WINDOW_CACHE_TTL):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN and requests):
        return False
    try:
        from urllib.parse import quote
        payload = quote(json.dumps(value), safe='')
        url = f"{UPSTASH_REDIS_URL}/set/{key}/{payload}"
        if ttl:
            url += f"?EX={ttl}"
        resp = requests.post(
            url,
            headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
            timeout=5,
        )
        return resp.status_code == 200
    except Exception as e:
        print(f"[Strike Window] Redis set error ({key}): {str(e)[:100]}")
        return False


# ════════════════════════════════════════════════════════════════════════
# ARTICLE TEXT HELPERS
# ════════════════════════════════════════════════════════════════════════

def _article_text(art, raw=False):
    if not isinstance(art, dict):
        return ''
    pieces = [
        art.get('title') or '',
        art.get('description') or '',
        art.get('content') or '',
    ]
    # v1.5.2: what somebody denies is no report, in any list of this watch.
    return ' '.join(iss.told(x) if iss and not raw else x for x in pieces if x).lower()


def _says(text, kw):
    """v1.5.2: the words are there, and not only as "no direct talks with Iran"."""
    return iss.says(text, kw) if iss else kw in text


def _article_title(art):
    return str(art.get('title') or art.get('text') or '') if isinstance(art, dict) else ''


def _one_each(hits):
    """v1.4.0: a forwarded post, or one headline in two papers, is one report."""
    if not iss:
        return hits
    seen, out = [], []
    for h in hits:
        t = iss.S.fold(_article_title(h['article']))
        if iss._forward(t, seen):
            continue
        seen.append(iss.S._bag(t))
        out.append(h)
    return out


def _article_source(art):
    if not isinstance(art, dict):
        return ''
    src = art.get('source')
    if isinstance(src, dict):
        return (src.get('name') or '').lower()
    return str(src or '').lower()


def _scan_keywords(articles, keyword_list, max_matches=10):
    matches = []
    for art in articles or []:
        if len(matches) >= max_matches:
            break
        text = _article_text(art)
        if not text:
            continue
        for kw in keyword_list:
            if kw in text and _says(text, kw):
                matches.append({'article': art, 'keyword': kw})
                break
    return matches


# ════════════════════════════════════════════════════════════════════════
# CALENDAR MULTIPLIERS
# ════════════════════════════════════════════════════════════════════════

def _first_weekday_of_month(year, month, weekday):
    d = datetime(year, month, 1, tzinfo=timezone.utc)
    days_forward = (weekday - d.weekday()) % 7
    return d + timedelta(days=days_forward)


def _nth_weekday_of_month(year, month, weekday, n):
    first = _first_weekday_of_month(year, month, weekday)
    return first + timedelta(days=7 * (n - 1))


def _is_us_long_weekend(now=None):
    now = now or datetime.now(timezone.utc)
    year = now.year

    may_last = datetime(year, 5, 31, tzinfo=timezone.utc)
    days_back = (may_last.weekday() - 0) % 7
    memorial_day = may_last - timedelta(days=days_back)

    holidays = [
        ('Memorial Day',     memorial_day),
        ('Independence Day', datetime(year, 7, 4, tzinfo=timezone.utc)),
        ('Labor Day',        _first_weekday_of_month(year, 9, 0)),
        ('Thanksgiving',     _nth_weekday_of_month(year, 11, 3, 4)),
        ('Christmas',        datetime(year, 12, 25, tzinfo=timezone.utc)),
        ('New Years Eve',    datetime(year, 12, 31, tzinfo=timezone.utc)),
    ]

    for name, h_date in holidays:
        days_diff = abs((now - h_date).days)
        if days_diff <= 3:
            return {
                'active': True,
                'name': f'US {name}',
                'days_offset': (h_date - now).days,
                'rationale': (
                    f'Within +/- 3 days of US {name} — markets closed/long weekend window. '
                    f'Operational discretion historically favors low-attention windows.'
                ),
            }
    return {'active': False}


# v1.2.0 -- one dated list, extended to mid-2027. Islamic dates depend on moon
# sighting and can shift by a day; Nowruz (20/21 Mar) matters for Iran in its
# own right. EXTEND THIS LIST before RELIGIOUS_CALENDAR_ENDS -- the result
# reports calendar_coverage so an expired list is visible, not silent.
# v1.3.0: (name, start, end) -- end == start for one-day observances.
_U = timezone.utc
RELIGIOUS_WINDOWS = [
    ('Hajj',              datetime(2026, 5, 24, tzinfo=_U), datetime(2026, 5, 29, tzinfo=_U)),
    ('Eid al-Adha',       datetime(2026, 5, 27, tzinfo=_U), datetime(2026, 5, 27, tzinfo=_U)),
    ('Ashura',            datetime(2026, 6, 26, tzinfo=_U), datetime(2026, 6, 26, tzinfo=_U)),
    ("Tisha B'Av",        datetime(2026, 7, 23, tzinfo=_U), datetime(2026, 7, 23, tzinfo=_U)),
    ('Mawlid al-Nabi',    datetime(2026, 8, 25, tzinfo=_U), datetime(2026, 8, 25, tzinfo=_U)),
    ('Rosh Hashanah',     datetime(2026, 9, 12, tzinfo=_U), datetime(2026, 9, 13, tzinfo=_U)),
    ('Yom Kippur',        datetime(2026, 9, 21, tzinfo=_U), datetime(2026, 9, 21, tzinfo=_U)),
    ('Hanukkah',          datetime(2026, 12, 4, tzinfo=_U), datetime(2026, 12, 12, tzinfo=_U)),
    ('Ramadan',           datetime(2027, 2, 8, tzinfo=_U),  datetime(2027, 3, 9, tzinfo=_U)),
    ('Eid al-Fitr',       datetime(2027, 3, 10, tzinfo=_U), datetime(2027, 3, 10, tzinfo=_U)),
    ('Nowruz',            datetime(2027, 3, 21, tzinfo=_U), datetime(2027, 3, 21, tzinfo=_U)),
    ('Passover',          datetime(2027, 4, 21, tzinfo=_U), datetime(2027, 4, 29, tzinfo=_U)),
    ('Hajj',              datetime(2027, 5, 14, tzinfo=_U), datetime(2027, 5, 19, tzinfo=_U)),
    ('Eid al-Adha',       datetime(2027, 5, 16, tzinfo=_U), datetime(2027, 5, 16, tzinfo=_U)),
    ('Ashura',            datetime(2027, 6, 15, tzinfo=_U), datetime(2027, 6, 15, tzinfo=_U)),
]
# Kept for anything that still reads the old one-date list.
RELIGIOUS_DATES_LEGACY = [
    ('Eid al-Adha',       datetime(2026, 5, 27, tzinfo=timezone.utc)),
    ('Hajj (begins)',     datetime(2026, 5, 24, tzinfo=timezone.utc)),
    ('Hajj (ends)',       datetime(2026, 5, 29, tzinfo=timezone.utc)),
    ('Ashura',            datetime(2026, 6, 26, tzinfo=timezone.utc)),   # was Jul 15 (wrong)
    ("Tisha B'Av",        datetime(2026, 7, 23, tzinfo=timezone.utc)),
    ('Rosh Hashanah',     datetime(2026, 9, 12, tzinfo=timezone.utc)),
    ('Yom Kippur',        datetime(2026, 9, 21, tzinfo=timezone.utc)),
    ('Mawlid al-Nabi',    datetime(2026, 8, 25, tzinfo=timezone.utc)),   # was Sep 23 (wrong)
    ('Hanukkah (begins)', datetime(2026, 12, 4, tzinfo=timezone.utc)),
    ('Ramadan (begins)',  datetime(2027, 2, 8, tzinfo=timezone.utc)),
    ('Eid al-Fitr',       datetime(2027, 3, 10, tzinfo=timezone.utc)),
    ('Nowruz',            datetime(2027, 3, 21, tzinfo=timezone.utc)),
    ('Passover (begins)', datetime(2027, 4, 21, tzinfo=timezone.utc)),
    ('Hajj (begins)',     datetime(2027, 5, 14, tzinfo=timezone.utc)),
    ('Eid al-Adha',       datetime(2027, 5, 16, tzinfo=timezone.utc)),
    ('Ashura',            datetime(2027, 6, 15, tzinfo=timezone.utc)),
]
RELIGIOUS_DATES = [(n, st) for n, st, _e in RELIGIOUS_WINDOWS]
RELIGIOUS_CALENDAR_ENDS = max(e for _n, _s, e in RELIGIOUS_WINDOWS)


def _calendar_coverage(now=None):
    now = now or datetime.now(timezone.utc)
    days_left = (RELIGIOUS_CALENDAR_ENDS - now).days
    return {'list_ends': RELIGIOUS_CALENDAR_ENDS.strftime('%Y-%m-%d'),
            'days_left': days_left,
            'status': ('expired -- religious window UNREAD' if days_left < 0
                       else 'extend soon' if days_left < 45 else 'ok')}


def _is_religious_window(now=None):
    now = now or datetime.now(timezone.utc)
    if now > RELIGIOUS_CALENDAR_ENDS + timedelta(days=3):
        return {'active': False, 'unread': True,
                'rationale': 'Religious calendar list ended %s -- window unread, not inactive.'
                             % RELIGIOUS_CALENDAR_ENDS.strftime('%Y-%m-%d')}

    today = now.date()
    # v1.3.0: DURING a multi-day observance comes first.
    for name, start, end in RELIGIOUS_WINDOWS:
        if start.date() <= today <= end.date():
            day_n = (today - start.date()).days + 1
            length = (end.date() - start.date()).days + 1
            return {
                'active': True,
                'name': f'{name} (under way)' if length > 1 else name,
                'phase': 'during',
                'day': day_n, 'of_days': length,
                'ends': end.strftime('%Y-%m-%d'),
                'rationale': (f"{name} is under way (day {day_n} of {length}, ends "
                              f"{end.strftime('%d %b')}) -- religious-calendar operational consideration."
                              if length > 1 else
                              f"{name} today -- religious-calendar operational consideration."),
            }
    for name, start, end in RELIGIOUS_WINDOWS:
        days_diff = (start.date() - today).days
        if 0 < days_diff <= 7:
            return {
                'active': True, 'phase': 'upcoming',
                'name': name,
                'days_until': days_diff,
                'rationale': (
                    f"{name} begins in {days_diff} day(s) — "
                    f"strategic operational consideration to act before/after religious window."
                ),
            }
        since = (today - end.date()).days
        if 0 < since <= 3:
            return {
                'active': True, 'phase': 'just_ended',
                'name': f'{name} (just ended)',
                'days_since': since,
                'rationale': (
                    f"{name} ended {since} day(s) ago — "
                    f"post-religious window operational consideration."
                ),
            }
    return {'active': False}


def _is_religious_window_legacy(now=None):
    now = now or datetime.now(timezone.utc)
    for name, date in RELIGIOUS_DATES_LEGACY:
        days_diff = (date - now).days
        if 0 <= days_diff <= 7:
            return {
                'active': True,
                'name': name,
                'days_until': days_diff,
                'rationale': (
                    f"{name} begins in {days_diff} day(s) — "
                    f"strategic operational consideration to act before/after religious window."
                ),
            }
        if -3 <= days_diff < 0:
            return {
                'active': True,
                'name': f'{name} (just passed)',
                'days_since': abs(days_diff),
                'rationale': (
                    f"{name} ended {abs(days_diff)} day(s) ago — "
                    f"post-religious window operational consideration."
                ),
            }
    return {'active': False}


def _is_dark_lunar_window(now=None):
    now = now or datetime.now(timezone.utc)
    reference = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
    synodic_month = 29.530588853

    days_since_ref = (now - reference).total_seconds() / 86400.0
    moons_since_ref = days_since_ref / synodic_month
    phase = moons_since_ref - int(moons_since_ref)

    if phase <= 0.5:
        days_from_new = phase * synodic_month
    else:
        days_from_new = (1.0 - phase) * synodic_month

    illuminated = round(0.5 * (1 - cos(phase * 2 * pi)), 2)

    if days_from_new <= 3:
        return {
            'active': True,
            'phase_days_from_new_moon': round(days_from_new, 1),
            'phase_fraction_illuminated': illuminated,
            'rationale': (
                f"Within +/- 3 days of new moon ({round(days_from_new, 1)} days). "
                f"Stealth-ops operational preference window."
            ),
        }
    return {
        'active': False,
        'phase_days_from_new_moon': round(days_from_new, 1),
        'phase_fraction_illuminated': illuminated,
    }


def _detect_potus_location_anomaly(articles):
    if not articles:
        return {'active': False, 'note': 'no articles to analyze'}

    text_combined = ' '.join(_article_text(a) for a in articles[:300])

    in_dc_signals = [
        'trump in dc', 'trump in washington', 'trump remained in washington',
        'trump stays in dc', 'trump stayed in washington',
        'potus white house weekend', 'trump white house weekend',
        'trump in d.c.', 'cabinet at white house weekend',
    ]
    mar_a_lago_signals = [
        'mar-a-lago', 'mar a lago', 'maralago',
        'trump bedminster', 'trump golf weekend',
    ]
    camp_david_signals = ['camp david']

    in_dc = any(s in text_combined for s in in_dc_signals)
    at_retreat = any(s in text_combined for s in mar_a_lago_signals)
    at_camp_david = any(s in text_combined for s in camp_david_signals)

    now = datetime.now(timezone.utc)
    is_weekend = now.weekday() >= 5

    if in_dc and not at_retreat and is_weekend:
        return {
            'active': True,
            'location': 'Washington DC (anomalous for weekend)',
            'rationale': (
                'POTUS reported in Washington DC during weekend window — '
                'anomalous vs typical Mar-a-Lago/Bedminster retreat pattern. '
                'Decision-maker positioning indicator.'
            ),
        }
    if at_camp_david:
        return {
            'active': True,
            'location': 'Camp David',
            'rationale': (
                'POTUS at Camp David — operational retreat venue, '
                'historically associated with active national-security deliberations.'
            ),
        }
    if at_retreat:
        return {'active': False, 'location': 'Mar-a-Lago / Bedminster (typical)'}
    return {'active': False, 'note': 'no POTUS location signal in current scan'}


# ════════════════════════════════════════════════════════════════════════
# CROSS-READ FROM MILITARY_TRACKER FINGERPRINTS
# ════════════════════════════════════════════════════════════════════════

def _read_iran_kinetic_fingerprint():
    cache = _redis_get('military_tracker_cache') or {}
    interp = cache.get('interpretation') or {}
    iran_kinetic = interp.get('iran_kinetic_prose') or {}

    if iran_kinetic.get('active'):
        return {
            'present': True,
            'severity': iran_kinetic.get('severity', 'elevated'),
            'pattern': iran_kinetic.get('pattern_detected', ''),
            'matched_phrases': iran_kinetic.get('matched_phrases', [])[:5],
            'rationale': iran_kinetic.get('prose', '')[:300],
        }
    return {'present': False}


def _read_embassy_evacuation_fingerprint():
    cache = _redis_get('military_tracker_cache') or {}
    evac_alerts = cache.get('evacuation_alerts') or []

    me_targets = ['iran', 'iraq', 'jordan', 'bahrain', 'kuwait', 'qatar',
                  'lebanon', 'israel', 'saudi_arabia', 'uae']
    me_alerts = []
    for alert in evac_alerts:
        actor = (alert.get('actor') or '').lower()
        title = (alert.get('title') or '').lower()
        if actor in me_targets or any(t in title for t in me_targets):
            me_alerts.append(alert)

    if me_alerts:
        return {
            'present': True,
            'count': len(me_alerts),
            'top_alerts': me_alerts[:3],
            'rationale': (
                f'{len(me_alerts)} active ME embassy/evacuation alert(s) '
                f'cross-read from military_tracker fingerprints.'
            ),
        }
    return {'present': False}


# ════════════════════════════════════════════════════════════════════════
# SIGNAL DETECTORS
# ════════════════════════════════════════════════════════════════════════

def detect_iran_airspace(articles):
    matches = _scan_keywords(articles, IRAN_AIRSPACE_KEYWORDS, max_matches=5)
    if not matches:
        return {'active': False}
    return {
        'active': True,
        'confidence': 'osint',
        'weight': OSINT_SIGNAL_WEIGHT,
        'match_count': len(matches),
        'top_matches': [
            {
                'title': (m['article'].get('title') or '')[:140],
                'url':   m['article'].get('url', ''),
                'source': _article_source(m['article']),
                'keyword': m['keyword'],
            }
            for m in matches[:3]
        ],
        'rationale': (
            f'{len(matches)} signal(s) reporting Iranian airspace closures '
            f'(Tehran, Mehrabad, Imam Khomeini, or corridors).'
        ),
    }


def detect_regional_notams(articles):
    countries_with_signals = {}
    for country, keywords in REGIONAL_NOTAM_KEYWORDS.items():
        matches = _scan_keywords(articles, keywords, max_matches=3)
        if matches:
            countries_with_signals[country] = matches

    if not countries_with_signals:
        return {'active': False}

    country_list = sorted(countries_with_signals.keys())
    n = len(country_list)
    if n >= 3:
        weight_modifier = 1.3
        rationale_prefix = 'REGIONAL NOTAM CLUSTER — HIGH SIGNAL'
    elif n == 2:
        weight_modifier = 1.0
        rationale_prefix = 'Regional NOTAM cluster forming'
    else:
        weight_modifier = 0.7
        rationale_prefix = 'Single regional NOTAM'

    top_matches = []
    for country in country_list:
        m = countries_with_signals[country][0]
        top_matches.append({
            'country': country.upper(),
            'title':   (m['article'].get('title') or '')[:140],
            'url':     m['article'].get('url', ''),
            'source':  _article_source(m['article']),
            'keyword': m['keyword'],
        })

    return {
        'active': True,
        'confidence': 'osint',
        'weight': OSINT_SIGNAL_WEIGHT * weight_modifier,
        'countries_with_notams': country_list,
        'country_count': n,
        'top_matches': top_matches[:5],
        'rationale': (
            f'{rationale_prefix}: {n} regional countries reporting airspace closures '
            f'({", ".join(country_list).upper()}). UAE/Iraq/Jordan/Bahrain/Kuwait/Qatar '
            f'rarely close airspace — clustering is a high-fidelity indicator.'
        ),
    }


# v1.2.0 -- preparation vocabulary read straight from the pool (Iran-context
# gated), so the signal no longer depends on the military tracker matching a
# handful of exact phrases.
PREPARATION_KEYWORDS = [
    'options for renewed', 'military options', 'strike options', 'options briefed',
    'plans to attack iran', 'plans to strike iran', 'joint plans', 'strike plans',
    'after the midterms', 'cargo planes', 'nevatim', 'ovda', 'munitions',
    'air defenses', 'air defences', 'thaad', 'patriot batteries', 'carrier strike group',
    'bombers deployed', 'troops moved', 'repositioned', 'prepare for possible action',
    'locked and loaded',
]
_IRAN_CTX = ('iran', 'tehran', 'irgc', 'hormuz', 'persian gulf')


def _preparation_from_pool(articles):
    hits = []
    for art in articles or []:
        t = _article_text(art)
        if not t or not any(c in _article_text(art, raw=True) for c in _IRAN_CTX):
            continue
        if _is_hostility_article(t, _article_text(art, raw=True)):
            continue   # v1.3.0: a downed jet is fighting, not preparation
        if iss and iss.says_no(_article_title(art)):
            t = iss.without_denials(_article_title(art))   # v1.5.1: "no imminent plans to strike" is not preparation
        elif iss and iss.says_no(t):
            t = iss.without_denials(t)                      # v1.5.2: nor is it in the text under the headline
        if iss and iss.iran_speaks(_article_title(art)):
            continue   # v1.4.0: Iran's warning about its own forces is not US preparation
        if iss and iss.is_buildup(iss.S.fold(iss.S.headline(art) if isinstance(art, dict) else '')):
            continue   # v1.5.0: forces that move in have a sign of their own
        kw = next((k for k in PREPARATION_KEYWORDS if k in t and _says(t, k)), None)
        if kw:
            hits.append({'article': art, 'keyword': kw})
    return _one_each(hits)


def detect_pre_strike_posture(articles=None):
    got = _pre_strike_posture(articles)
    # v1.4.0: reported plans for strikes, each newsroom with its own sources, count as preparation.
    plan = None
    if iss:
        try:
            plan = iss.strike_planning(articles)
        except Exception as e:
            print('[Strike Window] planning read skipped: %s' % str(e)[:100])
    if plan:
        got['planning'] = {'sure': plan['sure'], 'reports_by': plan['reports_by'], 'outlets': plan['outlets']}
        if not got.get('active') or got.get('weight', 0) < plan['weight']:
            got.update(active=True, confidence='osint', weight=OSINT_SIGNAL_WEIGHT * plan['weight'], severity='high' if plan['sure'] else 'elevated',
                       pattern='reported_planning', matched_phrases=plan['reports_by'][:6], rationale=plan['say'],
                       top_matches=[{'title': (a.get('title') or '')[:140], 'url': a.get('url', ''), 'source': a.get('outlet', ''), 'keyword': 'planning'} for a in plan['items'][:4]])
    return got


def _pre_strike_posture(articles=None):
    fp = _read_iran_kinetic_fingerprint()
    pool_hits = _preparation_from_pool(articles)
    if not fp.get('present'):
        if len(pool_hits) >= 2:
            return {
                'active': True, 'confidence': 'osint',
                'weight': OSINT_SIGNAL_WEIGHT * (1.0 if len(pool_hits) >= 4 else 0.7),
                'severity': 'high' if len(pool_hits) >= 4 else 'elevated',
                'pattern': 'reported_preparation',
                'matched_phrases': sorted({h['keyword'] for h in pool_hits})[:6],
                'top_matches': [{'title': (h['article'].get('title') or '')[:140],
                                 'url': h['article'].get('url', ''),
                                 'source': _article_source(h['article']),
                                 'keyword': h['keyword']} for h in pool_hits[:4]],
                'rationale': ('%d reports of US/Israeli preparation for possible action against '
                              'Iran (strike options, airlift into regional bases, munitions or '
                              'air defences moved). Military tracker fingerprint not lit.'
                              % len(pool_hits)),
            }
        return {'active': False}

    severity = fp.get('severity', 'elevated')
    weight_map = {'elevated': 0.7, 'high': 1.0, 'surge': 1.3}
    weight = OSINT_SIGNAL_WEIGHT * weight_map.get(severity, 0.7)

    return {
        'active': True,
        'confidence': 'osint',
        'weight': weight,
        'severity': severity,
        'pattern': fp.get('pattern', ''),
        'matched_phrases': fp.get('matched_phrases', []),
        'rationale': (
            f'Military tracker detecting Iran kinetic posture at {severity.upper()} severity '
            f'({fp.get("pattern", "multi-pattern")}). Cross-reads B-2/B-21 staging, '
            f'Ben Gurion launch language, troop surge, or Diego Garcia bomber signals.'
        ),
    }


def detect_embassy_posture():
    fp = _read_embassy_evacuation_fingerprint()
    if fp.get('present'):
        return {
            'active': True,
            'confidence': 'osint',
            'weight': OSINT_SIGNAL_WEIGHT,
            'count': fp.get('count', 0),
            'rationale': fp.get('rationale', 'ME embassy alerts active'),
        }
    return {'active': False}


def detect_adversary_defensive(articles):
    matches = _scan_keywords(articles, ADVERSARY_DEFENSIVE_KEYWORDS, max_matches=8)
    if not matches:
        return {'active': False}

    iranian_official_sources = [
        'nour_news', 'nour news', 'sepah_pasdaran', 'sepah pasdaran',
        'iribnews', 'irib news', 'khamenei_ir',
        'tasnim', 'fars news', 'press tv', 'mashregh',
    ]
    has_iranian_source = any(
        any(ir_src in _article_source(m['article']) for ir_src in iranian_official_sources)
        for m in matches
    )

    weight_modifier = 1.3 if has_iranian_source else 1.0

    return {
        'active': True,
        'confidence': 'osint',
        'weight': OSINT_SIGNAL_WEIGHT * weight_modifier,
        'match_count': len(matches),
        'iranian_sourced': has_iranian_source,
        'top_matches': [
            {
                'title': (m['article'].get('title') or '')[:140],
                'url':   m['article'].get('url', ''),
                'source': _article_source(m['article']),
                'keyword': m['keyword'],
            }
            for m in matches[:4]
        ],
        'rationale': (
            f'{len(matches)} adversary-defensive signal(s) detected'
            + (' (Iranian state/IRGC channels reporting own posture — HIGH CONFIDENCE)' if has_iranian_source else '')
            + '. Patterns include IRGC dispersal, civil defense activation, '
            'air defense alerts, or nuclear-site lockdown language.'
        ),
    }


def detect_principal_friction(articles):
    matches = _scan_keywords(articles, PRINCIPAL_FRICTION_KEYWORDS, max_matches=8)
    if not matches:
        return {'active': False}

    return {
        'active': True,
        'confidence': 'osint',
        'weight': OSINT_SIGNAL_WEIGHT,
        'match_count': len(matches),
        'top_matches': [
            {
                'title': (m['article'].get('title') or '')[:140],
                'url':   m['article'].get('url', ''),
                'source': _article_source(m['article']),
                'keyword': m['keyword'],
            }
            for m in matches[:4]
        ],
        'rationale': (
            f'{len(matches)} principal-friction signal(s) — Trump-Netanyahu communications, '
            f'NSC/Situation Room activity, or Israeli war cabinet meetings.'
        ),
    }


def detect_rumored_signals(articles):
    matches = _scan_keywords(articles, RUMORED_IRAN_KEYWORDS, max_matches=10)

    influencer_matches = []
    for art in articles or []:
        src = _article_source(art)
        if any(handle in src for handle in RUMORED_OSINT_HANDLES):
            text = _article_text(art)
            if iss and iss.says_no(text):
                text = iss.without_denials(text)   # v1.5.2: "Nothing imminent, but Iran is misbehaving" is no rumor of a strike
            if 'iran' in _article_text(art, raw=True) and any(w in text for w in ['strike', 'kinetic', 'imminent',
                                                          'positioning', 'staging', 'sortie']):
                influencer_matches.append({
                    'article': art,
                    'keyword': '(influencer + iran context)',
                })

    # v1.4.0: a post that a sign of its own reads (aircraft leave a base) is not counted here again,
    # and Iran's own warning is no rumor of a strike.
    def _elsewhere(a):
        t = iss.S.fold(_article_title(a)) if iss else ''
        return bool(iss) and (iss.is_clearing(t.split('. ')[0]) or iss.is_shelters(t) or iss.iran_speaks(t) or iss.is_buildup(t.split('. ')[0]))
    all_matches = _one_each([m for m in (matches + influencer_matches)
                             if not any(p in _article_text(m['article']) for p in ON_RECORD_PATTERNS) and not _elsewhere(m['article'])])
    if not all_matches:
        return {'active': False}

    seen = set()
    unique = []
    for m in all_matches:
        url = m['article'].get('url', '')
        if url and url not in seen:
            seen.add(url)
            unique.append(m)

    return {
        'active': True,
        'confidence': 'rumored',
        'weight': RUMORED_SIGNAL_WEIGHT,
        'match_count': len(unique),
        'top_matches': [
            {
                'title': (m['article'].get('title') or '')[:140],
                'url':   m['article'].get('url', ''),
                'source': _article_source(m['article']),
                'keyword': m['keyword'],
            }
            for m in unique[:5]
        ],
        'rationale': (
            f'{len(unique)} rumored signal(s) from OSINT influencer accounts '
            f'(OSINTdefender, ClashReport, WarTranslated, IntelSlava, Rage Intel, Geopolitics Watch). '
            f'RUMORED CONFIDENCE — flagged accordingly, weight 0.5.'
        ),
    }


# ════════════════════════════════════════════════════════════════════════
# v1.3.0 (Dec 5 2026) -- DECISION GATE, ON-RECORD STATEMENTS, HOSTILITIES
# ════════════════════════════════════════════════════════════════════════
# On-record attribution: these mark a statement as a principal's own words,
# not an influencer's claim, whatever channel relayed it.
ON_RECORD_PATTERNS = [
    'trump said', 'trump says', 'trump told', 'president donald trump said',
    'president trump said', 'the president said', 'netanyahu said', 'eisenkot said',
    'hegseth said', 'rubio said', 'vance said', 'white house said', 'pentagon said',
    'centcom said', 'centcom announced', 'idf said', 'said in an interview',
]

# A decision gate = a precondition a principal has named in public. Dated, so it
# expires instead of lingering. Add new gates here as they appear.
DECISION_GATES = [
    {
        'id': 'israel_new_government_dec2026',
        'label': 'New Israeli government (Eisenkot)',
        'opened': '2026-12-03',
        'expires': '2027-02-15',
        # Met: sworn in on Dec 10 2026 (Times of Israel, Al Jazeera). It scored for a week. Now it is context.
        'passed_on': '2026-12-10',
        'principal_statement': ('3 Dec 2026, US President (NewsNation): renewed Israeli strikes on Iran '
                                'once a new Israeli government is formed "would certainly make sense".'),
        'context': ('On 3 Dec 2026 the US President said renewed Israeli strikes on Iran "would certainly '
                    'make sense" once a new Israeli government is formed. Eisenkot planned to announce his '
                    'government on Sun 6 Dec; swearing-in was expected by Wed 9 Dec, subject to a Knesset '
                    'confidence vote. Eisenkot had said in November he opposed strikes before a new '
                    'government forms (attributed).'),
        'subject': ['eisenkot', 'new israeli government', 'new government in israel', "israel's next government",
                    'israeli government', 'אייזנקוט', 'ממשלה חדשה'],
        'stages': [
            # (stage, weight, patterns) -- highest matching stage wins
            ('sworn_in', 1.0, ['sworn in as prime minister', 'was sworn in', 'were sworn in',
                               'has been sworn in', 'new government sworn in', 'government is sworn in',
                               'wins confidence vote', 'won the confidence vote', 'won a confidence vote',
                               'takes office', 'took office', 'השבעת הממשלה']),
            ('confidence_vote', 0.6, ['confidence vote', 'vote of confidence', 'knesset vote on the government']),
            ('announced', 0.5, ['informed herzog', 'informs herzog', 'notified herzog', 'notify president',
                                'notifies president', 'has formed a government', 'formed a government',
                                'announces new government', 'announced a new government', 'presents his government']),
            ('forming', 0.0, ['coalition', 'form a government', 'forming a government', 'mandate']),
        ],
        'not_yet': ['expected to be sworn', 'could be sworn', 'will be sworn', 'to be sworn in', 'aims to see',
                    'by wednesday', 'next week'],
        'linkage': ['would certainly make sense', 'make sense', 'once a new government', 'after a new government',
                    'new government is formed', 'until a new government', 'until its next government',
                    'delay new iran strikes', 'hold off on'],
    },
]


def _gate_words(g):
    return 'met on %s' % g['passed_on'] if g.get('passed_on') else g['stage'].replace('_', ' ')


def detect_decision_gate(articles, now=None):
    """v1.3.0 -- is a publicly named precondition for action being met?

    Scores only when BOTH (a) a principal has tied action to the gate in this
    pool or in the gate's dated context, and (b) the gate is passing (announced
    or later). Reports the stage either way, so a pending gate is visible."""
    now = now or datetime.now(timezone.utc)
    out = []
    for g in DECISION_GATES:
        try:
            if now.date() > datetime.strptime(g['expires'], '%Y-%m-%d').date():
                continue
        except Exception:
            pass
        best = ('pending', 0.0)
        stage_src = {}
        linked = []
        examples = []
        order = [st[0] for st in g['stages']]
        for art in articles or []:
            t = _article_text(art)
            if not t or not any(k in t for k in g['subject']):
                continue
            src = _article_source(art)
            if any(l in t for l in g['linkage']) and ('iran' in t or 'strike' in t):
                linked.append(src)
                # v1.3.1: an article ABOUT the principal's conditional ("strikes would make
                # sense once a government is formed") is not evidence of the stage itself.
                continue
            for stage, weight, pats in g['stages']:
                if any(p in t for p in pats):
                    if stage == 'sworn_in' and any(n in t for n in g['not_yet']):
                        continue   # "expected to be sworn in by Wednesday" is not a swearing-in
                    stage_src.setdefault(stage, set()).add(src)
                    if len(examples) < 4:
                        examples.append({'title': (art.get('title') or '')[:140], 'source': src,
                                         'url': art.get('url', ''), 'stage': stage})
                    break
        # highest stage confirmed by 2 outlets (or 1 for forming/announced, which are public filings)
        for stage, weight, _p in g['stages']:
            need = 2 if stage == 'sworn_in' else 1
            if len(stage_src.get(stage, ())) >= need:
                best = (stage, weight)
                break
        # v1.4.0: a gate that has passed stays passed when its news is old, and it scores for a week only.
        passed = g.get('passed_on')
        if passed and now.date() >= datetime.strptime(passed, '%Y-%m-%d').date():
            week = (now.date() - datetime.strptime(passed, '%Y-%m-%d').date()).days <= 7
            best = ('sworn_in', dict((st[0], st[1]) for st in g['stages'])['sworn_in'] if week else 0.0)
        # The gate exists BECAUSE a principal tied action to it on the record (dated in
        # 'principal_statement'); pool linkage is shown as corroboration, not required.
        principal_linked = bool(g.get('principal_statement')) or bool(linked)
        active = principal_linked and best[1] > 0
        out.append({
            'id': g['id'], 'label': g['label'], 'stage': best[0], 'passed_on': passed,
            'stages_order': [st for st in order],
            'outlets_by_stage': {k: len(v) for k, v in stage_src.items()},
            'principal_linkage_in_pool': len(set(linked)),
            'active': active, 'weight': best[1] if active else 0.0,
            'context': g['context'], 'principal_statement': g.get('principal_statement'),
            'examples': examples,
        })
    live = [g for g in out if g['active']]
    if not live:
        return {'active': False, 'gates': out,
                'rationale': '; '.join('%s: %s' % (g['label'], _gate_words(g)) for g in out)}
    top = max(live, key=lambda g: g['weight'])
    return {
        'active': True, 'confidence': 'osint', 'weight': OSINT_SIGNAL_WEIGHT * top['weight'],
        'gates': out,
        'rationale': ('Decision gate passing: %s -- stage "%s". A principal has publicly tied action to this '
                      'precondition. %s' % (top['label'], top['stage'].replace('_', ' '), top['context'])),
    }


HOSTILITIES_PATTERNS = [
    'shot down', 'brought down', 'downed', 'f-16', 'f-15', 'f-35', 'mq-9', 'reaper drone',
    'tanker struck', 'tanker hit', 'vessel struck', 'ship struck', 'struck by a projectile',
    'hit by a projectile', 'unknown projectile', 'ukmto', 'maritime trade operations',
    'unmanned surface vessel', 'usv', 'destroyed an iranian', 'centcom announced',
    'sank', 'boarded', 'seized a tanker',
    'مقذوف مجهول', 'عمليات التجارة البحرية البريطانية', 'إسقاط',
]
_HOSTILITY_CTX = ('iran', 'hormuz', 'persian gulf', 'gulf of oman', 'fujairah', 'iranian', 'إيران', 'هرمز', 'الفجيرة')


def _is_hostility_article(t, whole=None):
    return bool(t) and any(c in (whole or t) for c in _HOSTILITY_CTX) and any(p in t for p in HOSTILITIES_PATTERNS)


def detect_active_hostilities(articles):
    """v1.3.0 -- context flag, NOT added to the composite. Two-outlet rule."""
    srcs, ex = set(), []
    for art in articles or []:
        t = _article_text(art)
        if _is_hostility_article(t, _article_text(art, raw=True)):
            src = _article_source(art)
            if src not in srcs and len(ex) < 5:
                ex.append({'title': (art.get('title') or '')[:140], 'source': src, 'url': art.get('url', '')})
            srcs.add(src)
    active = len(srcs) >= 2
    return {
        'active': active, 'outlets': len(srcs), 'examples': ex,
        'scored': False,
        'rationale': ('Hostilities already under way at sea and in the air around Hormuz (%d outlets: aircraft '
                      'lost, ships hit, Iranian boats destroyed). This detector measures the conditions for a '
                      'RETURN TO STRIKES ON IRANIAN TERRITORY; the at-sea fighting is context, not one of its '
                      'signals.' % len(srcs)) if active else
                     ('%d outlet(s) on at-sea hostilities -- below the two-outlet rule.' % len(srcs)),
    }


def _read_leadership_churn():
    try:
        from us_principal_watch import get_cached_principal_watch
        w = get_cached_principal_watch() or {}
    except Exception:
        return {'available': False, 'scored': False}
    return {'available': bool(w), 'scored': False,
            'headline': w.get('headline', ''), 'changes': (w.get('changes') or [])[:6],
            'as_of': w.get('checked_at')}


# ════════════════════════════════════════════════════════════════════════
# DIPLOMATIC SUPPRESSION DETECTOR (v1.1.0 — May 24 2026)
# ────────────────────────────────────────────────────────────────────────
# Reads three sources to detect active diplomatic-track signals:
#   1. Iran rhetoric tracker fingerprint (ceasefire_level >= 3)
#   2. Pakistan rhetoric tracker fingerprint (proxy_mediation_level >= 3)
#   3. Article-pool keyword scan (DIPLOMATIC_SUPPRESSION_KEYWORDS)
#
# Returns suppression_factor in range [0.0, 0.25].
# Multiplier total in run_strike_window_detection is reduced by this
# factor (multiplier_total -= suppression_factor, with hard floor at 1.0
# so composite cannot go below base_score regardless).
#
# Convergence-not-prediction discipline preserved: the factor is capped
# and transparent in output. Reader sees both the kinetic signals AND
# the diplomatic context, draws their own conclusion.
# ════════════════════════════════════════════════════════════════════════

def _read_iran_ceasefire_fingerprint():
    """Read Iran tracker's ceasefire_level + diplomatic_modifier.

    Returns dict with: ceasefire_level (int 0-5), diplomatic_active (bool),
    diplomatic_modifier (int), diplomatic_label (str), source (str).
    Graceful fallback on Redis miss.
    """
    fp = _redis_get('rhetoric:iran:latest') or {}
    if not isinstance(fp, dict):
        return {'ceasefire_level': 0, 'diplomatic_active': False,
                'diplomatic_modifier': 0, 'diplomatic_label': 'baseline',
                'source': 'iran_fingerprint_missing'}
    return {
        'ceasefire_level':     int(fp.get('ceasefire_level', 0) or 0),
        'diplomatic_active':   bool(fp.get('diplomatic_active', False)),
        'diplomatic_modifier': int(fp.get('diplomatic_modifier', 0) or 0),
        'diplomatic_label':    str(fp.get('ceasefire_label', 'baseline') or 'baseline'),
        'source':              'iran_fingerprint',
    }


def _read_pakistan_mediation_fingerprint():
    """Read Pakistan tracker's proxy_mediation_level.

    Returns dict with: proxy_mediation_level (int 0-5),
    pakistan_mediating_iran_us (bool), source (str).
    """
    fp = _redis_get('rhetoric:pakistan:latest') or {}
    if not isinstance(fp, dict):
        return {'proxy_mediation_level': 0,
                'pakistan_mediating_iran_us': False,
                'source': 'pakistan_fingerprint_missing'}
    return {
        'proxy_mediation_level':       int(fp.get('proxy_mediation_level', 0) or 0),
        'pakistan_mediating_iran_us':  bool(fp.get('pakistan_mediating_iran_us', False)),
        'source':                      'pakistan_fingerprint',
    }


def detect_diplomatic_suppression(articles):
    """Detect active Iran-US diplomatic track and compute suppression factor.

    Returns dict:
      active:              bool — True if 2+ component signals fire
      factor:              float — multiplier reduction in [0.0, 0.25]
      component_count:     int — how many components fired
      components:          dict — per-source signal state
      keyword_matches:     int — article-pool keyword match count
      rationale:           str — explanation for output
    """
    iran_dip      = _read_iran_ceasefire_fingerprint()
    pakistan_dip  = _read_pakistan_mediation_fingerprint()
    keyword_hits  = _scan_keywords(articles, DIPLOMATIC_SUPPRESSION_KEYWORDS,
                                   max_matches=20)
    keyword_count = len(keyword_hits)

    # Component 1: Iran ceasefire_level >= 3 (mediator activity or higher)
    iran_active = iran_dip['ceasefire_level'] >= 3

    # Component 2: Pakistan proxy_mediation_level >= 3
    pak_active = pakistan_dip['proxy_mediation_level'] >= 3

    # Component 3: Article-pool keyword scan >= 3 hits (multiple sources)
    kw_active = keyword_count >= 3

    component_count = sum([iran_active, pak_active, kw_active])

    # Scoring ladder:
    #   0 components: 0.00 suppression
    #   1 component:  0.00 suppression (single weak signal not enough)
    #   2 components: 0.15 suppression (clear diplomatic track)
    #   3 components: 0.25 suppression (cap — full diplomatic-track active)
    if component_count >= 3:
        factor = 0.25
    elif component_count >= 2:
        factor = 0.15
    else:
        factor = 0.0

    active = factor > 0.0

    if active:
        parts = []
        if iran_active:
            parts.append(f"US-Iran talks L{iran_dip['ceasefire_level']} ({iran_dip['diplomatic_label']})")
        if pak_active:
            parts.append(f"Pakistan mediation L{pakistan_dip['proxy_mediation_level']}")
        if kw_active:
            parts.append(f"{keyword_count} diplomatic keywords in article pool")
        rationale = (
            f"Active diplomatic-track suppression "
            f"({component_count}/3 components, -{int(factor*100)}% to multiplier): "
            f"{'; '.join(parts)}. "
            f"NOTE: This factor does NOT predict no strike — it honestly reflects "
            f"that operational windows narrow when diplomatic windows widen. "
            f"Cap -25%; composite never driven to zero by diplomacy alone."
        )
    else:
        rationale = (
            f"No diplomatic-track suppression "
            f"({component_count}/3 components active). "
            f"US-Iran talks L{iran_dip['ceasefire_level']}, "
            f"Pakistan mediation L{pakistan_dip['proxy_mediation_level']}, "
            f"keyword matches: {keyword_count}."
        )

    return {
        'active':           active,
        'factor':           factor,
        'component_count':  component_count,
        'components': {
            'iran_ceasefire': {
                'active':              iran_active,
                'ceasefire_level':     iran_dip['ceasefire_level'],
                'diplomatic_active':   iran_dip['diplomatic_active'],
                'diplomatic_modifier': iran_dip['diplomatic_modifier'],
                'diplomatic_label':    iran_dip['diplomatic_label'],
            },
            'pakistan_mediation': {
                'active':                       pak_active,
                'proxy_mediation_level':        pakistan_dip['proxy_mediation_level'],
                'pakistan_mediating_iran_us':   pakistan_dip['pakistan_mediating_iran_us'],
            },
            'keyword_scan': {
                'active':       kw_active,
                'match_count':  keyword_count,
                'top_matches': [
                    {
                        'title':   (m['article'].get('title') or '')[:140],
                        'url':     m['article'].get('url', ''),
                        'source':  _article_source(m['article']),
                        'keyword': m['keyword'],
                    }
                    for m in keyword_hits[:5]
                ],
            },
        },
        'keyword_matches':  keyword_count,
        'rationale':        rationale,
    }


# ════════════════════════════════════════════════════════════════════════
# ARTICLE INGESTION
# ════════════════════════════════════════════════════════════════════════

def _ingest_signals(hours_back=DEFAULT_HOURS_BACK, extra_articles=None):
    all_articles = list(extra_articles or [])

    if TELEGRAM_AVAILABLE:
        try:
            iran_tg = fetch_telegram_signals_iran(hours_back=hours_back) or []
            all_articles.extend(iran_tg)
            print(f"[Strike Window] Iran Telegram: {len(iran_tg)} messages")
        except Exception as e:
            print(f"[Strike Window] Iran Telegram error: {str(e)[:150]}")

        try:
            israel_tg = fetch_telegram_signals_israel(hours_back=hours_back) or []
            all_articles.extend(israel_tg)
            print(f"[Strike Window] Israel Telegram: {len(israel_tg)} messages")
        except Exception as e:
            print(f"[Strike Window] Israel Telegram error: {str(e)[:150]}")

    if BLUESKY_ME_AVAILABLE:
        try:
            iran_bsky = fetch_bluesky_me('iran', days=max(1, hours_back // 24)) or []
            all_articles.extend(iran_bsky)
            print(f"[Strike Window] Iran Bluesky: {len(iran_bsky)} posts")
        except Exception as e:
            print(f"[Strike Window] Iran Bluesky error: {str(e)[:150]}")

        try:
            israel_bsky = fetch_bluesky_me('israel', days=max(1, hours_back // 24)) or []
            all_articles.extend(israel_bsky)
            print(f"[Strike Window] Israel Bluesky: {len(israel_bsky)} posts")
        except Exception as e:
            print(f"[Strike Window] Israel Bluesky error: {str(e)[:150]}")

    seen = set()
    unique = []
    for art in all_articles:
        url = art.get('url', '') if isinstance(art, dict) else ''
        if url and url not in seen:
            seen.add(url)
            unique.append(art)
        elif not url:
            unique.append(art)

    print(f"[Strike Window] Total deduped articles: {len(unique)}")
    return unique


# ════════════════════════════════════════════════════════════════════════
# MAIN DETECTION FUNCTION
# ════════════════════════════════════════════════════════════════════════

def _news_backs_it(articles, now):
    """v1.4.0: does a news outlet, or a reading that is no post (the military tracker, an embassy level),
    show at least one sign? Posts alone, however many, never lift the watch above normal."""
    import banner_gate
    news = [a for a in articles or [] if not banner_gate.is_social(a)]
    reads = [lambda: detect_iran_airspace(news), lambda: detect_pre_strike_posture(news), detect_embassy_posture,
             lambda: detect_adversary_defensive(news), lambda: detect_principal_friction(news)]
    if iss:
        reads += [lambda: iss.base_clearing(news, now), lambda: iss.shelters(news, now),
                  lambda: {'active': (iss.buildup(news, now) or {}).get('sure')}]
    return any((read() or {}).get('active') for read in reads)


def run_from_scan(articles, hours_back=72):
    """v1.4.0: the Iran scan hands over its own stories. v1.5.0: two small searches of the watch's own
    are added here, for the watch only. Never raises."""
    try:
        import banner_gate
        now = datetime.now(timezone.utc)
        fresh = [a for a in list(articles or []) + (iss.own_news() if iss else []) if banner_gate.is_fresh(a, hours_back, now)]
        return run_strike_window_detection(hours_back=hours_back, extra_articles=fresh, fetch=False)
    except Exception as e:
        print('[Strike Window] scan read skipped: %s' % str(e)[:150])
        return None


def run_strike_window_detection(hours_back=DEFAULT_HOURS_BACK, extra_articles=None, fetch=True):
    print(f"[Strike Window] Running detection ({hours_back}h look-back)")
    now = datetime.now(timezone.utc)

    articles = _ingest_signals(hours_back=hours_back, extra_articles=extra_articles) if fetch else list(extra_articles or [])

    signals = {
        'iran_airspace':       detect_iran_airspace(articles),
        'regional_notams':     detect_regional_notams(articles),
        'pre_strike_posture':  detect_pre_strike_posture(articles),
        'embassy_posture':     detect_embassy_posture(),
        'adversary_defensive': detect_adversary_defensive(articles),
        'principal_friction':  detect_principal_friction(articles),
        'rumored':             detect_rumored_signals(articles),
        'decision_gate':       detect_decision_gate(articles, now),
    }
    for _name in ('base_clearing', 'shelters', 'buildup'):          # v1.4.0, v1.5.0
        try:
            signals[_name] = getattr(iss, _name)(articles, now) if iss else {'active': False}
        except Exception as e:
            print('[Strike Window] %s read skipped: %s' % (_name, str(e)[:100]))
            signals[_name] = {'active': False}
    # v1.5.0: the military tracker can read the same bombers. They count once.
    if signals['buildup'].get('active') and signals['pre_strike_posture'].get('pattern') == 'bomber_posture':
        signals['buildup'].update(weight=0.0, note='Counted in the military posture sign.')
    hostilities = detect_active_hostilities(articles)
    leadership_churn = _read_leadership_churn()

    calendar_multipliers = {
        'us_long_weekend':   _is_us_long_weekend(now),
        'religious_window':  _is_religious_window(now),
        'dark_lunar_window': _is_dark_lunar_window(now),
        'potus_anomaly':     _detect_potus_location_anomaly(articles),
    }

    # v1.1.0 (May 24 2026) — Detect diplomatic-track suppression
    # Reads Iran rhetoric ceasefire_level + Pakistan rhetoric mediation_level
    # + article-pool keyword scan. Returns suppression factor in [0.0, 0.25].
    diplomatic_suppression = detect_diplomatic_suppression(articles)

    base_score = sum(
        s.get('weight', 0) for s in signals.values() if s.get('active')
    )

    multiplier_weights = {
        'us_long_weekend':   0.20,
        'religious_window':  0.20,
        'dark_lunar_window': 0.15,
        'potus_anomaly':     0.20,
    }
    multiplier_total = 1.0
    for k, m in calendar_multipliers.items():
        if m.get('active'):
            multiplier_total += multiplier_weights.get(k, 0.0)

    # v1.1.0 (May 24 2026) — Apply diplomatic suppression
    # Reduces multiplier_total by up to 0.25, but never drives below 1.0
    # (so composite cannot go below base_score regardless of diplomacy).
    pre_suppression_multiplier = multiplier_total
    if diplomatic_suppression['active']:
        multiplier_total = max(1.0, multiplier_total - diplomatic_suppression['factor'])

    composite_score = round(base_score * multiplier_total, 2)

    if composite_score >= BAND_THRESHOLDS['critical']:
        severity = 'critical'
    elif composite_score >= BAND_THRESHOLDS['high']:
        severity = 'high'
    elif composite_score >= BAND_THRESHOLDS['elevated']:
        severity = 'elevated'
    else:
        severity = 'normal'

    held_at_normal = False
    if severity != 'normal':
        try:
            held_at_normal = not _news_backs_it(articles, now)
        except Exception as e:
            print('[Strike Window] news check failed, posts count as posts: %s' % str(e)[:100])
            held_at_normal = True
        if held_at_normal:
            severity = 'normal'

    active_signals = [k for k, s in signals.items() if s.get('active')]
    active_multipliers = [k for k, m in calendar_multipliers.items() if m.get('active')]

    if severity == 'critical':
        rationale = (
            f"CRITICAL CONVERGENCE — {len(active_signals)} active signals"
            f"{' with calendar amplifiers active' if active_multipliers else ''}. "
            f"Multiple operational-window "
            f"indicators aligned simultaneously."
        )
    elif severity == 'high':
        rationale = (
            f"HIGH CONVERGENCE — {len(active_signals)} active signals. "
            f"Clear convergence pattern forming."
        )
    elif severity == 'elevated':
        rationale = (
            f"ELEVATED — {len(active_signals)} active signals. "
            f"Early convergence pattern detected."
        )
    else:
        rationale = (
            f"Normal — {len(active_signals)} active signal(s). "
            f"No convergence pattern detected."
        )
        if held_at_normal:
            rationale = (f"Normal: {len(active_signals)} sign(s), all of them from posts. "
                         f"No news outlet reports one yet, so the watch does not rise.")

    disclaimer = (
        "ANALYTICAL DISCLAIMER: This composite score is a CONVERGENCE indicator, "
        "NOT a probability of action. Active signals indicate that operational-window "
        "CONDITIONS are present; they do not predict whether or when kinetic action "
        "will occur. Reader should form independent judgment from underlying signals."
    )

    # v1.1.0: Append diplomatic suppression context to rationale when active
    if diplomatic_suppression['active']:
        rationale = (
            f"{rationale} | DIPLOMATIC CONTEXT: "
            f"{diplomatic_suppression['rationale']}"
        )
    # v1.3.0: say plainly when fighting is already happening at sea
    if hostilities.get('active'):
        rationale = f"AT SEA: {hostilities['rationale']} | {rationale}"
    _dg = signals.get('decision_gate') or {}
    if _dg.get('gates'):
        rationale = f"{rationale} | GATE: " + '; '.join(
            '%s -- %s' % (g['label'], _gate_words(g)) for g in _dg['gates'])

    result = {
        'timestamp': now.isoformat(),
        'version': DETECTOR_VERSION,
        'signals': signals,
        'calendar_multipliers': calendar_multipliers,
        # v1.1.0 — diplomatic suppression transparency
        'diplomatic_suppression': diplomatic_suppression,
        'calendar_coverage': _calendar_coverage(now),
        'base_score': round(base_score, 2),
        'pre_suppression_multiplier': round(pre_suppression_multiplier, 2),
        'multiplier_total': round(multiplier_total, 2),
        'composite_score': composite_score,
        'severity': severity,
        'active_signal_count': len(active_signals),
        'active_multiplier_count': len(active_multipliers),
        'active_signals': active_signals,
        'active_multipliers': active_multipliers,
        'rationale': rationale,
        'disclaimer': disclaimer,
        'articles_analyzed': len(articles),
        'reads_news': not fetch,               # v1.4.0: True when the Iran scan handed over its news
        'held_at_normal': held_at_normal,      # v1.4.0: posts alone reached a band
        # v1.3.0 context (never scored)
        'hostilities_active': hostilities,
        'leadership_churn': leadership_churn,
    }

    # v1.4.0: a run that a page starts reads posts only. It must not replace a scan result that read the news.
    saved = (get_cached_strike_window() or {}) if fetch else {}
    if not saved.get('reads_news'):
        _redis_set(STRIKE_WINDOW_CACHE_KEY, result, ttl=STRIKE_WINDOW_CACHE_TTL)

    if HISTORY_AVAILABLE and severity in ('elevated', 'high', 'critical'):
        try:
            save_snapshot(result)
            print(f"[Strike Window] Snapshot saved (severity: {severity})")
        except Exception as e:
            print(f"[Strike Window] Snapshot save error: {str(e)[:150]}")

    if HISTORY_AVAILABLE:
        try:
            similar = find_similar_events(active_signals, limit=5)
            result['similar_historical_events'] = similar
        except Exception as e:
            print(f"[Strike Window] Similarity search error: {str(e)[:150]}")
            result['similar_historical_events'] = []
    else:
        result['similar_historical_events'] = []

    print(f"[Strike Window] DONE. Severity: {severity.upper()}, "
          f"composite {composite_score}, {len(active_signals)} signals, "
          f"{len(active_multipliers)} multipliers active")
    return result


def mark_begun(begun):
    """v1.6.0 (Jan 1 2027): the watch measures the signs BEFORE strikes. When us_iran_state.begun() says that
    two outlets report large strikes, the saved result says so first, and it stays on the page. The score and
    the signs stay as they were read. The Iran scan calls this after each run, so the next run starts clean.
    Returns the result, or None when there is nothing to mark. Never raises."""
    try:
        if not begun:
            return None
        r = dict(get_cached_strike_window() or {'timestamp': datetime.now(timezone.utc).isoformat(), 'version': DETECTOR_VERSION,
                                                'composite_score': 0, 'active_signal_count': 0, 'active_signals': [], 'active_multipliers': [], 'reads_news': True})
        r['severity_before'] = r.get('severity', 'normal')
        n = r.get('active_signal_count', 0)
        r.update(severity='critical', label=begun['headline'], begun=begun,
                 rationale='%s %s' % (begun['text'], ('The signs below are the signs that came before or with them (%d in this scan). They do not measure what comes next.' % n) if n else 'This scan found no other signs.'),
                 disclaimer='This box reports strikes that two outlets confirm. It does not predict how long they last or what comes next.')
        _redis_set(STRIKE_WINDOW_CACHE_KEY, r, ttl=STRIKE_WINDOW_CACHE_TTL)
        print('[Strike Window] strikes have begun: %s' % begun['text'][:200])
        return r
    except Exception as e:
        print('[Strike Window] begun note skipped: %s' % str(e)[:120])
        return None


def get_cached_strike_window():
    return _redis_get(STRIKE_WINDOW_CACHE_KEY)


# ════════════════════════════════════════════════════════════════════════
# FLASK ENDPOINTS REGISTRATION
# ════════════════════════════════════════════════════════════════════════

_scan_running_lock = threading.Lock()
_scan_in_progress = False


def register_strike_window_endpoints(app):
    from flask import request, jsonify

    @app.route('/api/iran-strike-window', methods=['GET'])
    def iran_strike_window():
        global _scan_in_progress

        force = request.args.get('force', '').lower() in ('true', '1', 'yes')
        hours = int(request.args.get('hours_back', DEFAULT_HOURS_BACK))

        if force:
            print("[Strike Window] Force refresh requested")
            try:
                result = run_strike_window_detection(hours_back=hours)
                return jsonify(result)
            except Exception as e:
                import traceback
                traceback.print_exc()
                return jsonify({'success': False, 'error': str(e)[:300]}), 500

        cached = get_cached_strike_window()
        if cached:
            cached['cached'] = True
            return jsonify(cached)

        with _scan_running_lock:
            if not _scan_in_progress:
                _scan_in_progress = True

                def _bg():
                    global _scan_in_progress
                    try:
                        run_strike_window_detection(hours_back=hours)
                    except Exception as e:
                        print(f"[Strike Window] BG scan error: {str(e)[:200]}")
                    finally:
                        _scan_in_progress = False

                threading.Thread(target=_bg, daemon=True).start()

        return jsonify({
            'awaiting_scan': True,
            'version': DETECTOR_VERSION,
            'message': 'First scan in progress — check back in 2-3 minutes',
            'severity': 'unknown',
            'composite_score': 0,
        })

    @app.route('/api/iran-strike-window/history', methods=['GET'])
    def iran_strike_window_history():
        if not HISTORY_AVAILABLE:
            return jsonify({
                'available': False,
                'message': 'strike_window_history module not loaded',
            })
        from strike_window_history import get_all_snapshots, get_labeled_events
        try:
            limit = int(request.args.get('limit', 20))
            return jsonify({
                'available': True,
                'snapshots': get_all_snapshots(limit=limit),
                'labeled_events': get_labeled_events(),
            })
        except Exception as e:
            return jsonify({'error': str(e)[:200]}), 500

    @app.route('/api/iran-strike-window/log-event', methods=['POST'])
    def iran_strike_window_log_event():
        if not HISTORY_AVAILABLE:
            return jsonify({
                'success': False,
                'message': 'strike_window_history module not loaded',
            }), 503
        from strike_window_history import log_labeled_event
        try:
            data = request.get_json(force=True) or {}
            event_id    = data.get('event_id')
            event_label = data.get('event_label', '')
            event_type  = data.get('event_type', 'kinetic_action')
            notes       = data.get('notes', '')

            if not event_id:
                return jsonify({'success': False, 'error': 'event_id required'}), 400

            saved = log_labeled_event(
                event_id=event_id,
                event_label=event_label,
                event_type=event_type,
                notes=notes,
            )
            return jsonify({'success': True, 'event': saved})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:200]}), 500

    print("[Strike Window] Endpoints registered: /api/iran-strike-window, /history, /log-event")


# ════════════════════════════════════════════════════════════════════════
# SELF-TEST
# ════════════════════════════════════════════════════════════════════════

if __name__ == '__main__':
    print(f"[Strike Window] Self-test running...")
    result = run_strike_window_detection(hours_back=24)
    print()
    print(f"  Severity:        {result['severity']}")
    print(f"  Composite score: {result['composite_score']}")
    print(f"  Base score:      {result['base_score']}")
    print(f"  Multiplier:      {result['multiplier_total']}")
    print(f"  Active signals:  {', '.join(result['active_signals'])}")
    print(f"  Active multipliers: {', '.join(result['active_multipliers'])}")
    print(f"  Rationale:       {result['rationale']}")
