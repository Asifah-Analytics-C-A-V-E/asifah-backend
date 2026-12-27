"""
iran_stability.py - Iran Stability Index & Protests Analytics
Asifah Analytics v3.3.0 - October 31, 2026 (v3.1.0 February 2026)

CHANGELOG v3.3.0 (Oct 31 2026) -- STALENESS SCRUB:
- GOVERNMENT CARDS refreshed and DATED. Salami (killed Jun 2025) was shown
  as IRGC commander "status unknown"; Pezeshkian "alive (unconfirmed)";
  Ghalibaf "status unknown"; the summary read "Hormuz closed" as of Mar 14.
  Each card now carries 'verified' (the date the status was last checked)
  and a runtime 'status_stale' flag once it is older than GOVT_REVIEW_DAYS,
  so a card that nobody re-checked says so instead of looking current.
  Added: Armed Forces Chief of Staff, SNSC Secretary, Foreign Minister.
- The regime summary is dated and appends the live ceasefire read from the
  Iran tracker (rhetoric:iran:latest) when it is available.
- FALLBACKS ARE NOT READINGS: the static USD/IRR rate and the static Brent
  price are no longer stamped with today's date or marked 'success'; they
  carry stale=True and no fake 24h/7d/6m changes.
- War casualty extractor requires Iran context (it could take a Lebanon or
  Gaza toll) and dates its figure; the March "24 of 31 provinces" / "2,000+
  strikes" strings are labelled as of their date.
- Hormuz: the US naval blockade of Iranian ports is tracked separately from
  an Iranian closure of the strait ("hormuz blockade" conflated the two).

Consolidated module handling ALL Iran dashboard data:
- Regime Stability Index (multi-component scoring)
- Protest analytics with HRANA/IranWire/GDELT/Reddit
- Oil prices, OPEC reserves, production status
- USD/IRR exchange rate tracking
- Casualty extraction and tracking
- Government status card
- Upstash Redis caching (persistent across Render cold starts)
- /tmp file fallback (survives within a single deploy)

CHANGELOG v3.1.0:
- FIX: scan_iran_protests_handler() NEVER runs synchronous scan
  → Returns empty skeleton if no cache exists (background thread populates)
  → This was blocking Gunicorn workers and causing port scan timeout on Render
- FIX: Added /tmp file fallback cache (same pattern as military_tracker.py)
  → Even without Upstash credentials, cache persists between requests
  → Prevents re-scanning on every request when Redis is unavailable
- FIX: Added _iran_scan_running lock to prevent duplicate concurrent scans
- FIX: Background thread checks for stale cache before scanning
- FIX: Reduced initial delay from 30s to 15s for faster first-boot population

Replaces: iran_protests.py + Iran-specific code from app.py
"""

import requests
import us_iran_state       # Dec 27 2026: does a US-Iran ceasefire hold? One answer for every page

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
    print('[Iran] gdelt_gateway unavailable -- GDELT disabled this process (no direct fallback, by design)')
import json
import os
import re
import time
import xml.etree.ElementTree as ET
import threading
from datetime import datetime, timezone, timedelta
from flask import jsonify, request

try:
    from telegram_signals import fetch_telegram_signals
    TELEGRAM_AVAILABLE = True
    print("[Iran] ✅ Telegram signals available")
except ImportError:
    TELEGRAM_AVAILABLE = False
    print("[Iran] ⚠️ Telegram signals not available")

# ============================================
# CONFIGURATION
# ============================================
NEWSAPI_KEY = os.environ.get('NEWSAPI_KEY')
ALPHA_VANTAGE_KEY = os.environ.get('ALPHA_VANTAGE_KEY')   # Nov 1 2026: hardcoded default removed (was in public history); env var only
GDELT_BASE_URL = "https://api.gdeltproject.org/api/v2/doc/doc"

# Upstash Redis (persistent cache across Render cold starts)
UPSTASH_REDIS_URL = os.environ.get('UPSTASH_REDIS_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN')

REDDIT_USER_AGENT = "AsifahAnalytics/3.1.0 (OSINT monitoring tool)"

# Cache config
IRAN_CACHE_FILE = '/tmp/iran_stability_cache.json'
IRAN_CACHE_TTL_HOURS = 6

# Background scan lock — prevents duplicate concurrent scans
_iran_scan_running = False
_iran_scan_lock = threading.Lock()
_iran_scan_thread = None


# ============================================
# COMMODITY PRESSURE CONFIG (Phase 3, May 5 2026)
# ============================================
# Reads commodity_tracker_cache Redis key (written by commodity_tracker.py).
# Iran has 5 commodity exposures: oil, natural_gas, uranium, gold, wheat.
#
# Stability penalty is dict-driven so it stays flexible — to add penalties
# for other commodities later, just add entries here. Per-commodity tuning:
#   {
#     'commodity_id': {
#         'penalty_high':  -X,   # subtracted from stability when global=high
#         'penalty_surge': -Y,   # subtracted from stability when global=surge
#         'rationale':     str,  # for logs / audit trail
#     }
#   }
#
# CURRENT POLICY (May 5 2026): Wheat-only.
#   - Oil/gas: already captured via Hormuz traffic in economic component
#   - Uranium: already captured via Geopolitical (nuclear language)
#   - Gold: indirect — sanctions evasion not a regime-stability lever
#   - Wheat: NEW signal — bread/regime stability (1979 echo). Iran is
#            net importer ~5-7M tonnes/yr, ~25-30% from imports.
COMMODITY_REDIS_KEY = 'commodity_tracker_cache'

COMMODITY_PENALTY_CONFIG = {
    'wheat': {
        'penalty_high':  -3,
        'penalty_surge': -8,
        'rationale':     'Wheat surge → bread inflation → 1979 stability lever',
    },
    # Future-flex (commented out, ready to enable):
    # 'gold':        {'penalty_high': -2, 'penalty_surge': -5,
    #                 'rationale': 'Gold surge → reserves stress → economic war'},
    # 'oil':         {'penalty_high': 0,  'penalty_surge': 0,
    #                 'rationale': 'Already captured via Hormuz traffic in economic'},
    # 'natural_gas': {'penalty_high': 0,  'penalty_surge': 0,
    #                 'rationale': 'Already captured via Hormuz traffic in economic'},
    # 'uranium':     {'penalty_high': 0,  'penalty_surge': 0,
    #                 'rationale': 'Already captured via Geopolitical nuclear vector'},
}


# ============================================
# CACHE: Upstash Redis + /tmp fallback
# (v3.1.0: same pattern as military_tracker.py)
# ============================================
def load_cache():
    """Load cache from Upstash Redis, fallback to /tmp file"""
    if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
        try:
            resp = requests.get(
                f"{UPSTASH_REDIS_URL}/get/iran_cache",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                timeout=5
            )
            data = resp.json()
            if data.get("result"):
                cache = json.loads(data["result"])
                print(f"[Iran Cache] Loaded from Redis ({len(cache)} keys)")
                return cache
            print("[Iran Cache] No existing cache in Redis")
        except Exception as e:
            print(f"[Iran Cache] Redis load error: {e}")
    else:
        print("[Iran Cache] No Upstash credentials, trying /tmp fallback")

    try:
        from pathlib import Path
        if Path(IRAN_CACHE_FILE).exists():
            with open(IRAN_CACHE_FILE, 'r') as f:
                cache = json.load(f)
                print("[Iran Cache] Loaded from /tmp fallback")
                return cache
    except Exception as e:
        print(f"[Iran Cache] /tmp load error: {e}")

    return {}


def save_cache(cache_data):
    """Save cache to Upstash Redis + /tmp fallback"""
    if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
        try:
            slim_data = {k: v for k, v in cache_data.items() if not k.startswith('articles_')}
            for key in ['articles_en', 'articles_fa', 'articles_ar',
                        'articles_he', 'articles_reddit',
                        'articles_iranwire', 'articles_hrana']:
                slim_data[key] = cache_data.get(key, [])[:20]
            payload = json.dumps(slim_data, default=str)
            requests.post(
                f"{UPSTASH_REDIS_URL}/set/iran_cache",
                headers={
                    "Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}",
                    "Content-Type": "application/json"
                },
                data=payload,
                params={"EX": IRAN_CACHE_TTL_HOURS * 3600},
                timeout=10
            )
            print(f"[Iran Cache] ✅ Saved to Redis ({len(payload)} bytes)")
        except Exception as e:
            print(f"[Iran Cache] Redis save error: {e}")

    try:
        with open(IRAN_CACHE_FILE, 'w') as f:
            json.dump(cache_data, f, indent=2, default=str)
        print("[Iran Cache] Saved /tmp fallback")
    except Exception as e:
        print(f"[Iran Cache] /tmp save error: {e}")
      
def is_cache_fresh(cache):
    """Check if cached response is within TTL"""
    if not cache or "last_full_fetch" not in cache:
        return False
    try:
        fetch_time = datetime.fromisoformat(cache["last_full_fetch"])
        age = datetime.now() - fetch_time
        is_fresh = age.total_seconds() < (IRAN_CACHE_TTL_HOURS * 3600)
        if is_fresh:
            age_min = age.total_seconds() / 60
            print(f"[Iran Cache] Fresh ({age_min:.0f}min old)")
        return is_fresh
    except:
        return False


def _build_empty_skeleton():
    """Return a valid but empty Iran response while scan is in progress."""
    return {
        'success': True,
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'days_analyzed': 7,
        'total_articles': 0,
        'intensity': 0,
        'regime_stability': {
            'stability_score': 0,
            'risk_level': 'Scan in progress...',
            'trend': 'unknown',
            'trend_day_count': 0,
            'components': {},
            'weights': {},
            'composite_raw': 0,
            'methodology': 'Multi-component: Protest(30%) + Economic(25%) + Security(20%) + Geopolitical(15%) + Cohesion(10%)'
        },
        'exchange_rate': {},
        'casualties': {
            'deaths': 0, 'deaths_under_investigation': 0,
            'injuries': 0, 'arrests': 0,
            'verified_sources': [], 'details': [],
            'hrana_verified': False, 'hrana_source': None, 'hrana_updated': None
        },
        'casualties_enhanced': None,
        'cities': [],
        'num_cities_affected': 0,
        'oil_data': {
            'hormuz_status': {
                'success': True,
                'status': 'unknown',
                'emoji': '⚪',
                'status_text': 'SCANNING...',
                'status_detail': 'Scan in progress',
                'traffic_level_pct': 0,
                'insurance_status': 'Unknown',
                'closure_signals': 0,
                'restriction_signals': 0,
                'suspended_carriers': [],
                'key_facts': {
                    'global_oil_share': '20% of world daily oil supply',
                    'normal_daily_tankers': '~60-80 tankers/day',
                    'current_estimate': 'Scanning...',
                    'lng_impact': 'Scanning...',
                },
                'source_article': None,
                'live_tracker_url': 'https://www.marinetraffic.com/en/ais/home/centerx:56.3/centery:26.5/zoom:9',
                'last_updated': None
            }
        },
        'government': get_government_status(),
        'articles_en': [], 'articles_fa': [], 'articles_ar': [],
        'articles_he': [], 'articles_reddit': [],
        'articles_iranwire': [], 'articles_hrana': [],
        'cached': False,
        'scan_in_progress': True,
        'message': 'Initial scan in progress. Data will appear shortly.',
        'version': '3.2.0'
    }


# ============================================
# COMMODITY PRESSURE READER (Phase 3, May 5 2026)
# ============================================
# Reads shared commodity_tracker_cache Redis key and extracts Iran's
# exposure summary in a shape the stability scorer + frontend can consume.
# Returns None on failure — callers degrade gracefully.

def _read_iran_commodity_pressure():
    """
    Read commodity-pressure data for Iran from shared Redis cache.

    Returns a dict shaped like:
        {
            'commodity_pressure': float,       # Iran-specific score
            'alert_level':        str,         # normal|elevated|high|surge
            'commodity_summaries': [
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
                    'sparkline':           dict|None,  # for frontend rendering
                },
                ...
            ],
            'last_updated':       str,
        }
    Returns None if cache cold, Iran not in bundle, or any error.
    """
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return None
    try:
        resp = requests.get(
            f"{UPSTASH_REDIS_URL}/get/{COMMODITY_REDIS_KEY}",
            headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
            timeout=5
        )
        data = resp.json()
        if not data.get('result'):
            return None
        bundle = json.loads(data['result'])
        if not isinstance(bundle, dict):
            return None

        country_summaries = bundle.get('country_summaries', {}) or {}
        commodity_summary = bundle.get('commodity_summaries', {}) or {}
        iran_country = country_summaries.get('iran') or {}
        if not iran_country:
            return None

        iran_score = float(iran_country.get('total_score', 0) or 0)
        iran_alert = str(iran_country.get('alert_level', 'normal') or 'normal')
        iran_breakdown = iran_country.get('commodity_signals', {}) or {}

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
                'global_alert_level':  str(full.get('alert_level', 'normal') or 'normal'),
                'global_signal_count': int(full.get('signal_count', 0) or 0),
                'global_total_score':  float(full.get('total_score', 0) or 0),
                'sparkline':           full.get('sparkline'),  # for frontend
            })

        return {
            'commodity_pressure':  iran_score,
            'alert_level':         iran_alert,
            'commodity_summaries': commodity_summaries_out,
            'last_updated':        bundle.get('last_updated', bundle.get('cached_at')),
        }
    except Exception as e:
        print(f"[Iran Commodity] Read error (non-fatal): {str(e)[:120]}")
        return None


# ============================================
# GOVERNMENT STATUS (static, DATED -- v3.3.0)
# ============================================
# Hand-maintained. Every card carries 'verified': the date its status was
# last checked against reporting. At runtime a card older than
# GOVT_REVIEW_DAYS is flagged status_stale and the page says so -- a card
# nobody re-checked must not look current. To update: change the fact AND
# the 'verified' date together.
GOVT_REVIEW_DAYS = 45
GOVT_LAST_REVIEW = '2026-12-24'


def _govt_static():
    return {
        "supreme_leader": {
            "name": "Ayatollah Ali Khamenei",
            "title": "Former Supreme Leader",
            "since": "1989-06-04",
            "note": "Killed in US-Israel strike on Feb 28, 2026.",
            "status": "KILLED",
            "status_color": "red",
            "status_date": "2026-02-28",
            "verified": "2026-10-31",
            "historical": True,
            "status_detail": "Death confirmed. Mojtaba Khamenei chosen Supreme Leader by surviving Assembly of Experts members (Mar 2026).",
        },
        "mujtaba_khamenei": {       # key kept for the page; spelling is Mojtaba (common English usage)
            "name": "Mojtaba Khamenei",
            "title": "Supreme Leader",
            "since": "2026-03-08",
            "note": "Son of Ali Khamenei; chosen by surviving Assembly of Experts members.",
            "status": "ACTIVE",
            "status_color": "red",
            "status_date": "2026-12-13",
            "verified": "2026-12-24",
            "status_detail": ("Dec 13: declined the top clerical rank (marja) in a written statement. "
                              "Dec 7: Iran's nuclear chief said the Supreme Leader has not authorised "
                              "nuclear talks. Rules through written statements; has not been seen "
                              "or heard in public since being chosen."),
            "source": "Al Jazeera (Dec 8 and Dec 14 2026); Iran International (Mar 8 2026)",
        },
        "president": {
            "name": "Masoud Pezeshkian",
            "title": "President",
            "since": "2024-07-28",
            "faction": "Reformist",
            "note": "9th President; government functioning under wartime conditions.",
            "status": "ACTIVE",
            "status_color": "yellow",
            "status_date": "2026-12-17",
            "verified": "2026-12-24",
            "status_detail": "Dec 17: said Tehran wants to end the 'neither war nor peace' state with the US.",
            "source": "Middle East Monitor (Dec 17 2026)",
        },
        "speaker_of_parliament": {
            "name": "Mohammad Bagher Ghalibaf",
            "title": "Speaker of the Islamic Consultative Assembly",
            "since": "2024-05-28",
            "note": "Former Tehran mayor; conservative; prominent voice on negotiations.",
            "status": "ACTIVE",
            "status_color": "yellow",
            "status_date": "2026-12-03",
            "verified": "2026-12-24",
            "status_detail": ("Early Dec: said Iran will not reopen the Strait of Hormuz unless the "
                              "US lifts its naval blockade."),
            "source": "CBS News (Dec 3 2026)",
        },
        "irgc_commander": {
            "name": "Maj. Gen. Ahmad Vahidi",
            "title": "Commander-in-Chief, IRGC",
            "since": "2026-03-01",
            "note": "Took over on Mar 1 after Mohammad Pakpour was killed in the Feb 28 strikes; confirmed by decree and promoted on Aug 10.",
            "status": "ACTIVE",
            "status_color": "red",
            "status_date": "2026-08-10",
            "verified": "2026-10-31",
            "source": "Iran International (Mar 1 2026); The National (Aug 11 2026)",
        },
        "armed_forces_chief": {
            "name": "Maj. Gen. Ali Abdollahi",
            "title": "Chief of Staff, Armed Forces",
            "since": "2026-08-10",
            "note": "Appointed in the Aug 10 decrees, replacing Abdolrahim Mousavi, killed in the Feb 28 strikes.",
            "status": "ACTIVE",
            "status_color": "red",
            "status_date": "2026-12-19",
            "verified": "2026-12-24",
            "status_detail": "Dec 19: warned that US troops would face greater risks if the war resumes.",
            "source": "Iran International (Dec 19 2026); The National (Aug 11 2026)",
        },
        "snsc_secretary": {
            "name": "Mohsen Rezaei",
            "title": "Secretary, Supreme National Security Council",
            "since": "2026-08-09",
            "note": "Replaced Mohammad Bagher Zolghadr. Addressee of the US Vice President's letter proposing direct talks (delivered via Qatar, Oct 26).",
            "status": "ACTIVE",
            "status_color": "yellow",
            "status_date": "2026-10-30",
            "verified": "2026-10-31",
            "source": "Al Jazeera (Oct 30 2026), citing NYT/WaPo",
        },
        "foreign_minister": {
            "name": "Abbas Araghchi",
            "title": "Foreign Minister",
            "since": "2024-08-21",
            "note": "Lead diplomatic voice; engaged with Qatari mediators.",
            "status_detail": "Dec 5-7: said there is only a negotiated solution, and that no fatwa against nuclear weapons now applies after Ali Khamenei's death.",
            "source": "Al Jazeera (Dec 8 2026)",
            "status": "ACTIVE",
            "status_color": "yellow",
            "status_date": "2026-12-07",
            "verified": "2026-12-24",
        },
        "quds_force_commander": {
            "name": "Brig. Gen. Esmail Qaani",
            "title": "Commander, IRGC Quds Force",
            "since": "2020-01-03",
            "note": "Succeeded Qasem Soleimani.",
            "status": "REPORTED ACTIVE",
            "status_color": "orange",
            "status_date": "2026-11-17",
            "verified": "2026-12-24",
            "status_detail": "Unnamed sources told Al Arabiya English that Qaani led an Iranian delegation to Baghdad on Nov 16. No official confirmation found.",
            "source": "Al Arabiya English (Nov 17 2026)",
        },
        "ali_shamkhani": {
            "name": "Ali Shamkhani",
            "title": "Former Secretary, Supreme National Security Council",
            "since": "N/A",
            "note": "Senior security official.",
            "status": "KILLED",
            "status_color": "red",
            "status_date": "2026-02-28",
            "verified": "2026-10-31",
            "historical": True,
            "status_detail": "Killed in US-Israel strikes on Feb 28, 2026.",
        },
        "assembly_of_experts": {
            "name": "Assembly of Experts",
            "title": "Supreme Leader Selection Body",
            "since": "N/A",
            "note": "88-member body responsible for selecting the Supreme Leader.",
            "status": "STRUCK DURING SESSION",
            "status_color": "red",
            "status_date": "2026-03-02",
            "verified": "2026-10-31",
            "historical": True,
            "status_detail": "Session struck on Mar 2, 2026; surviving members chose Mojtaba Khamenei.",
        },
    }


def _ceasefire_line():
    """Which way the signs point, from the Iran tracker's last scan, or None."""
    try:
        fp = _iran_rhetoric_cache_read()
        tr = (fp or {}).get('ceasefire_trajectory') or {}
        if not tr.get('state') or tr.get('lean') in (None, '', 'quiet'):
            return None
        dirw = {'building': 'and the pressure grows', 'easing': 'and the pressure is lower than last week',
                'steady': 'and the pressure is about the same as last week'}.get(tr.get('direction'), '')
        return '%s%s.' % (tr.get('headline', ''), (', ' + dirw) if dirw else '')
    except Exception:
        return None


def _iran_rhetoric_cache_read():
    url = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
    tok = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
    if not (url and tok):
        return None
    try:
        r = requests.get(f"{url}/get/rhetoric:iran:latest",
                         headers={"Authorization": f"Bearer {tok}"}, timeout=5)
        res = r.json().get('result') if r.status_code == 200 else None
        return json.loads(res) if res else None
    except Exception:
        return None


def get_government_status():
    """Iranian leadership, each card dated; stale cards flagged at runtime."""
    now = datetime.now(timezone.utc)
    out = _govt_static()
    for key, card in out.items():
        try:
            v = datetime.strptime(card.get('verified', ''), '%Y-%m-%d').replace(tzinfo=timezone.utc)
            age = (now - v).days
        except Exception:
            age = None
        card['verified_age_days'] = age
        card['status_stale'] = (age is None) or (age > GOVT_REVIEW_DAYS and not card.get('historical'))
    out["days_pezeshkian_in_office"] = (datetime.now() - datetime(2024, 7, 28)).days
    summary = ("Ali Khamenei was killed Feb 28; Mojtaba Khamenei has been Supreme Leader since "
               "Mar 8. The US naval blockade was "
               "still in force in mid-December, and Iran says it will not reopen the strait until "
               "the blockade ends. Qatar and Pakistan are mediating.")
    # Dec 27 2026: whether a ceasefire holds is read from the news (us_iran_state.py), never typed in.
    state = us_iran_state.current()
    live = _ceasefire_line()
    out["regime_status_summary"] = {
        "overall": ("WARTIME LEADERSHIP — " + state['label'].upper()) if state['state'] != 'unread' else "WARTIME LEADERSHIP",
        "color": "red",
        "summary": ' '.join(x for x in (state['headline'], state['text'], live, summary) if x),
        "us_iran_state": state,
        "last_updated": GOVT_LAST_REVIEW,
        "as_of_label": "As of %s" % GOVT_LAST_REVIEW,
        "review_overdue": (now - datetime.strptime(GOVT_LAST_REVIEW, '%Y-%m-%d')
                           .replace(tzinfo=timezone.utc)).days > GOVT_REVIEW_DAYS,
    }
    return out


# ============================================
# USD/IRR EXCHANGE RATE
# ============================================
def get_exchange_rate():
    """Fetch USD/IRR exchange rate — black market is the real indicator"""
    # v3.3.0 -- the fallback is a reference number for the stability score,
    # NOT a reading: no timestamp of "now", no invented 24h/7d/6m changes.
    fallback_rate = {
        "usd_to_irr": 1641000,
        "change_24h": None,
        "change_7d": None,
        "change_6m": None,
        "pressure": None,
        "source": "static fallback (live bonbast unreachable)",
        "timestamp": None,
        "fallback_as_of": "2026-06 (hand-entered reference)",
        "is_fallback": True,
        "stale": True,
        "note": "Black market rate; official rate (~42,000) is symbolic"
    }

    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json',
            'Referer': 'https://bonbast.com/'
        }
        resp = requests.get("https://bonbast.com/json", headers=headers, timeout=8)
        if resp.status_code == 200:
            data = resp.json()
            usd_sell = int(data.get("usd_sell", "0").replace(",", "")) * 10
            if usd_sell > 100000:
                fallback_rate["usd_to_irr"] = usd_sell
                fallback_rate["is_fallback"] = False
                fallback_rate["stale"] = False
                fallback_rate["timestamp"] = datetime.now(timezone.utc).isoformat()
                fallback_rate["source"] = "bonbast.com (live)"
                print(f"[Exchange Rate] Live bonbast rate: {usd_sell} IRR/USD")
    except Exception as e:
        print(f"[Exchange Rate] Bonbast fetch failed: {e}, using fallback")

    return fallback_rate


# ============================================
# OIL PRICE DATA (BRENT CRUDE)
# ============================================
def get_brent_oil_price():
    """Fetch current Brent crude oil price from Yahoo Finance (no API key required)"""
    try:
        # BZ=F = Brent Crude Futures on Yahoo Finance
        url = "https://query1.finance.yahoo.com/v8/finance/chart/BZ=F"
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=10)
        data = response.json()

        result = data.get("chart", {}).get("result", [])
        if not result:
            raise ValueError("No chart data returned")

        meta = result[0].get("meta", {})
        current_price = meta.get("regularMarketPrice") or meta.get("previousClose")
        previous_price = meta.get("chartPreviousClose") or meta.get("previousClose")

        if not current_price:
            raise ValueError("No price in meta")

        price_change = round(current_price - previous_price, 2) if previous_price else 0.0
        percent_change = round((price_change / previous_price) * 100, 2) if previous_price else 0.0

        if price_change > 0.01:
            arrow, trend = "↑", "up"
        elif price_change < -0.01:
            arrow, trend = "↓", "down"
        else:
            arrow, trend = "→", "flat"

        # Build sparkline from historical closes if available
        sparkline_data = []
        timestamps = result[0].get("timestamp", [])
        closes = result[0].get("indicators", {}).get("quote", [{}])[0].get("close", [])
        for ts, price in zip(timestamps[-90:], closes[-90:]):
            if price:
                from datetime import datetime as dt
                sparkline_data.append({
                    "date": dt.utcfromtimestamp(ts).strftime("%Y-%m-%d"),
                    "price": round(price, 2)
                })

        print(f"[Oil Price] Yahoo Finance: Brent ${current_price} ({arrow}{abs(percent_change)}%)")
        return {
            "success": True,
            "current_price": round(current_price, 2),
            "price_change": price_change,
            "percent_change": percent_change,
            "arrow": arrow, "trend": trend,
            "timestamp": datetime.now().strftime("%Y-%m-%d"),
            "currency": "USD", "unit": "bbl",
            "source": "yahoo_finance",
            "sparkline": sparkline_data
        }

    except Exception as e:
        print(f"[Oil Price] Yahoo Finance error: {e} — using fallback")
        return get_fallback_oil_price()


def get_fallback_oil_price():
    """Fallback oil price data when API is unavailable"""
    # v3.3.0 -- a frozen price is not today's price and not a "success".
    return {
        "success": False,
        "stale": True,
        "current_price": 103.14,
        "price_change": None, "percent_change": None,
        "arrow": "", "trend": "unknown",
        "timestamp": None,
        "fallback_as_of": "2026-06 (hand-entered reference)",
        "currency": "USD", "unit": "bbl",
        "source": "static fallback (Yahoo unreachable)", "sparkline": []
    }


# ============================================
# OPEC RESERVES (static reference data)
# ============================================
def get_iran_oil_reserves():
    """Iran's proven oil and gas reserves from OPEC ASB 2025"""
    return {
        "success": True,
        "oil_reserves": {
            "amount": 208.6, "unit": "billion barrels",
            "global_rank": 3, "context": "#3 globally (after Venezuela, Saudi Arabia)"
        },
        "gas_reserves": {
            "amount": 33.988, "unit": "trillion cubic meters",
            "global_rank": 2, "context": "#2 globally (after Russia)"
        },
        "opec_membership": {"member_since": 1960, "founding_member": True},
        "economic_data": {
            "population": 88.5, "population_unit": "million",
            "gdp_per_capita": 4200, "currency": "USD",
            "note": "GDP per capita estimated; heavily impacted by sanctions and war"
        },
        "source": {
            "name": "OPEC Annual Statistical Bulletin 2025",
            "date": "July 2, 2025",
            "url": "https://www.opec.org/annual-statistical-bulletin.html"
        }
    }

# ============================================
# STRAIT OF HORMUZ STATUS (v3.2.0)
# ============================================
# v3.3.0 -- the US naval blockade of IRANIAN PORTS is not an Iranian closure
# of the strait; it is tracked separately (US_BLOCKADE_KEYWORDS).
US_BLOCKADE_KEYWORDS = [
    'blockade of iranian ports', 'naval blockade of iran', 'us naval blockade',
    'us blockade of iran', 'blockade on iranian ports', 'blockade of iran\'s ports',
    'enforcing the blockade', 'blockade enforcement', 'ending the us naval blockade',
]
HORMUZ_CLOSURE_KEYWORDS = [
    'strait of hormuz closed', 'hormuz closed', 'iran blockade of hormuz',
    'hormuz shut', 'hormuz standstill', 'hormuz halt',
    'hormuz near standstill', 'hormuz traffic stopped',
    'hormuz traffic dropped', 'hormuz 90%', 'hormuz effectively closed',
    'irgc closed strait', 'irgc hormuz', 'irgc threatens ships',
    'no tankers hormuz', 'tanker traffic halted hormuz',
    'shipping halted hormuz', 'shipping suspended hormuz',
    'oil tanker traffic dropped', 'oil tanker traffic halted',
    'maersk suspend gulf', 'hapag-lloyd suspend gulf',
    'cma cgm suspend gulf', 'msc suspend gulf',
    'insurance pulled hormuz', 'war risk insurance hormuz',
    'p&i cover withdrawn', 'insurance withdrawn strait',
    'fire on ships', 'iran fire on ships', 'iran threatens ships',
    'tanker struck near strait', 'tanker attacked hormuz',
    'vessel hit hormuz', 'ship attacked strait',
]

HORMUZ_RESTRICTED_KEYWORDS = [
    'hormuz tensions', 'hormuz military', 'hormuz patrol',
    'hormuz escort', 'navy escort hormuz', 'hormuz warning',
    'hormuz advisory', 'hormuz risk', 'hormuz insurance premium',
    'irgc exercise hormuz', 'iran drill hormuz',
    'shipping disruption gulf', 'gulf shipping delays',
    'tanker reroute', 'tanker divert fujairah',
]

# Reopening keywords -- ONLY these step the persisted state DOWN.
# Silence preserves state: closure is a STATE, not a news cycle
# (Jun 12 2026 fix -- mention-decay was flipping the card back to
# OPEN while the strait stayed shut).
HORMUZ_REOPENING_KEYWORDS = [
    'hormuz reopened', 'strait reopened', 'hormuz reopen',
    'hormuz traffic resumed', 'hormuz traffic normal',
    'shipping resumes hormuz', 'shipping resumed strait',
    'tankers return hormuz', 'tanker traffic resumes',
    'hormuz open to traffic', 'strait open to shipping',
    'insurance restored hormuz', 'war risk premiums fall',
    'reopen strait of hormuz', 'agreement reopen hormuz',
    'hormuz corridor agreement', 'hormuz deal reached',
]

# Sticky-state machine (Redis-persisted). Severity ladder:
HORMUZ_STATE_RANK = {
    'open': 0, 'restricted': 1, 'severely_restricted': 2,
    'closed_with_leakage': 3, 'closed': 4,
}
HORMUZ_STATE_LADDER = ['open', 'restricted', 'severely_restricted',
                       'closed_with_leakage', 'closed']
# Default reflects ground truth as of June 12, 2026: closed with
# leakage flows only; reopening is an active US-Iran negotiation point.
HORMUZ_DEFAULT_STATE = 'closed_with_leakage'
HORMUZ_STATE_KEY = 'hormuz_state'


def _hormuz_state_get():
    if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
        try:
            resp = requests.get(
                f"{UPSTASH_REDIS_URL}/get/{HORMUZ_STATE_KEY}",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                timeout=8)
            if resp.status_code == 200:
                raw = resp.json().get('result')
                if raw:
                    state = json.loads(raw)
                    if state.get('status') in HORMUZ_STATE_RANK:
                        return state
        except Exception as e:
            print(f"[Hormuz] state GET failed: {e}")
    return {'status': HORMUZ_DEFAULT_STATE,
            'set_at': 'default (Jun 12 2026 ground truth)'}


def _hormuz_state_set(status, reason):
    state = {'status': status, 'reason': reason,
             'set_at': datetime.now(timezone.utc).isoformat()}
    if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
        try:
            requests.post(
                f"{UPSTASH_REDIS_URL}/set/{HORMUZ_STATE_KEY}",
                headers={
                    "Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}",
                    "Content-Type": "application/json"
                },
                data=json.dumps(state, default=str),
                timeout=8)
            print(f"[Hormuz] state -> {status} ({reason})")
        except Exception as e:
            print(f"[Hormuz] state SET failed: {e}")
    return state


SUSPENDED_CARRIERS = [
    'Maersk', 'MSC', 'CMA CGM', 'Hapag-Lloyd', 'COSCO',
    'Emirates SkyCargo', 'ONE', 'Evergreen'
]


def get_hormuz_status(all_articles=None):
    """Determine Strait of Hormuz operational status from OSINT articles."""
    articles = all_articles or []

    closure_hits = 0
    restricted_hits = 0
    reopen_hits = 0
    best_closure_article = None
    best_restricted_article = None
    suspended_carriers_found = []

    for article in articles:
        text = f"{article.get('title', '')} {article.get('description', '')} {article.get('content', '')}".lower()

        # Check closure keywords
        for kw in HORMUZ_CLOSURE_KEYWORDS:
            if kw in text:
                closure_hits += 1
                if not best_closure_article:
                    best_closure_article = {
                        'title': article.get('title', ''),
                        'url': article.get('url', ''),
                        'source': article.get('source', {}).get('name', 'Unknown')
                    }
                break

        # Check restricted keywords
        for kw in HORMUZ_RESTRICTED_KEYWORDS:
            if kw in text:
                restricted_hits += 1
                if not best_restricted_article:
                    best_restricted_article = {
                        'title': article.get('title', ''),
                        'url': article.get('url', ''),
                        'source': article.get('source', {}).get('name', 'Unknown')
                    }
                break

        # Check reopening keywords (sticky-state step-down signals)
        for kw in HORMUZ_REOPENING_KEYWORDS:
            if kw in text:
                reopen_hits += 1
                break

        # Check carrier suspensions
        for carrier in SUSPENDED_CARRIERS:
            if carrier.lower() in text and any(kw in text for kw in ['suspend', 'halt', 'pause', 'cancel', 'stop']):
                if carrier not in suspended_carriers_found:
                    suspended_carriers_found.append(carrier)

    # ── What does THIS SCAN's article batch suggest? (None = silence) ──
    if closure_hits >= 3:
        scan_status = 'closed'
    elif closure_hits >= 1 or restricted_hits >= 5:
        scan_status = 'severely_restricted'
    elif restricted_hits >= 2:
        scan_status = 'restricted'
    else:
        scan_status = None

    # ── Sticky-state merge (Jun 12 2026): closure ESCALATES the
    #    persisted state, reopening keywords (2+) step it DOWN one
    #    band, and silence PRESERVES it. Status is a state, not a
    #    news cycle. ──
    persisted = _hormuz_state_get()
    current = persisted.get('status', HORMUZ_DEFAULT_STATE)

    if scan_status and HORMUZ_STATE_RANK[scan_status] > HORMUZ_STATE_RANK.get(current, 0):
        current = scan_status
        persisted = _hormuz_state_set(
            current, f'{closure_hits} closure / {restricted_hits} restriction signals')
    elif reopen_hits >= 2:
        idx = max(0, HORMUZ_STATE_RANK.get(current, 0) - 1)
        current = HORMUZ_STATE_LADDER[idx]
        persisted = _hormuz_state_set(
            current, f'{reopen_hits} reopening signals -- stepped down one band')
    # else: silence -> persisted state untouched

    status = current
    _HORMUZ_PRESENTATION = {
        'closed': ('🔴', 'EFFECTIVELY CLOSED',
                   'Strait closed to commercial traffic. Insurance withdrawn.',
                   10, 'P&I coverage withdrawn'),
        'closed_with_leakage': ('🔴', 'CLOSED — LEAKAGE FLOWS ONLY',
                   'Closed to normal commercial traffic; limited leakage flows transiting. Reopening is an active US-Iran negotiation point.',
                   15, 'Withdrawn; case-by-case war-risk cover only'),
        'severely_restricted': ('🔴', 'SEVERELY RESTRICTED',
                   'Major traffic reduction across the strait.',
                   30, 'War risk premiums surging'),
        'restricted': ('🟡', 'RESTRICTED',
                   'Elevated tensions; partial traffic.',
                   60, 'Elevated premiums'),
        'open': ('🟢', 'OPEN', 'Normal shipping operations',
                 100, 'Normal'),
    }
    status_emoji, status_text, status_detail, traffic_level, insurance_status = _HORMUZ_PRESENTATION[status]
    if scan_status is None and status != 'open':
        status_detail += (f' (State persisted: no fresh closure or reopening '
                          f'signals this scan -- {reopen_hits} reopening keywords detected.)')

    blockade_hits = sum(1 for a in articles
                        if any(kw in f"{a.get('title', '')} {a.get('description', '')}".lower()
                               for kw in US_BLOCKADE_KEYWORDS))
    result = {
        'success': True,
        'us_blockade_reported': blockade_hits > 0,
        'us_blockade_signals': blockade_hits,
        'status': status,
        'emoji': status_emoji,
        'status_text': status_text,
        'status_detail': status_detail,
        'traffic_level_pct': traffic_level,
        'insurance_status': insurance_status,
        'closure_signals': closure_hits,
        'restriction_signals': restricted_hits,
        'reopening_signals': reopen_hits,
        'scan_signal': scan_status or 'silent',
        'persisted_state': persisted,
        'state_basis': 'sticky state machine -- closure escalates, reopening steps down, silence preserves',
        'suspended_carriers': suspended_carriers_found if suspended_carriers_found else SUSPENDED_CARRIERS if closure_hits >= 3 else [],
        'key_facts': {
            'global_oil_share': '20% of world daily oil supply',
            'normal_daily_tankers': '~60-80 tankers/day',
            'current_estimate': f'~{max(1, int(70 * traffic_level / 100))} tankers/day' if traffic_level < 100 else '~60-80 tankers/day',
            'lng_impact': 'Significant LNG disruption (Qatar exports)',
        },
        'source_article': best_closure_article or best_restricted_article,
        'live_tracker_url': 'https://www.marinetraffic.com/en/ais/home/centerx:56.3/centery:26.5/zoom:9',
        'last_updated': datetime.now(timezone.utc).isoformat()
    }

    print(f"[Hormuz] Status: {status_text} | Closure signals: {closure_hits} | "
          f"Restriction signals: {restricted_hits} | Traffic: ~{traffic_level}%")

    return result
  
# ============================================
# OIL PRODUCTION STATUS
# ============================================
def get_iran_oil_production_status(all_articles=None):
    """Track Iran's oil production/export status"""
    try:
        latest_production = {
            "barrels_per_day": 3187000,
            "date": "2025-12-01",
            "source": "OPEC Monthly Oil Market Report",
            "source_url": "https://www.opec.org/opec_web/en/publications/338.htm"
        }
        baseline_production = 2000000
        halt_news = scan_iran_oil_news(all_articles or [])
        bpd = latest_production["barrels_per_day"]

        # Jun 12 2026: export status DERIVES from the Hormuz sticky state --
        # one source of truth, no second keyword detector to decay.
        # Hormuz closed => exports cannot read "Normal operations".
        hormuz_state = _hormuz_state_get().get('status', 'open')

        if hormuz_state in ('closed', 'closed_with_leakage'):
            status, status_emoji = "throttled", "🔴"
            status_text = "EXPORTS THROTTLED"
            status_detail = (f"Nameplate ~{round(bpd/1000000, 2)}M bpd; effective exports "
                             f"constrained to leakage flows by Hormuz closure and Kharg "
                             f"Island damage. Export capacity is a central US-Iran "
                             f"negotiation lever.")
            news_link = halt_news["url"] if halt_news.get("halt_detected") else None
        elif halt_news["halt_detected"]:
            status, status_emoji = "halted", "🔴"
            status_text = "EXPORT HALT REPORTED"
            status_detail = halt_news["summary"]
            news_link = halt_news["url"]
        elif bpd >= baseline_production:
            status, status_emoji = "exporting", "🟢"
            status_text = "EXPORTING OIL"
            status_detail = f"{round(bpd/1000000, 2)}M bpd (Normal operations)"
            news_link = None
        elif bpd >= 1000000:
            status, status_emoji = "reduced", "🟡"
            status_text = "REDUCED EXPORTS"
            status_detail = f"{round(bpd/1000000, 2)}M bpd (Sanctions impact)"
            news_link = None
        else:
            status, status_emoji = "minimal", "🔴"
            status_text = "MINIMAL EXPORTS"
            status_detail = f"{round(bpd/1000000, 2)}M bpd (Heavy sanctions)"
            news_link = None

        return {
            "success": True, "status": status, "emoji": status_emoji,
            "status_text": status_text, "status_detail": status_detail,
            "production_bpd": bpd, "production_date": latest_production["date"],
            "production_source": latest_production["source"],
            "production_source_url": latest_production["source_url"],
            "news_link": news_link, "last_updated": datetime.now().isoformat(),
            "kharg_island": {
                "status": "STRUCK",
                "status_color": "red",
                "emoji": "🔴",
                "note": "Kharg Island handles ~90% of Iran's crude oil exports",
                "status_detail": "Kharg Island oil terminal struck March 14, 2026; export capacity severely degraded",
                "coords": [29.2397, 50.3247],
                "live_tracker_url": "https://www.marinetraffic.com/en/ais/home/centerx:50.3/centery:29.2/zoom:11"
            }
        }
    except Exception as e:
        print(f"[Oil Production Status Error]: {e}")
        return {
            "success": False, "status": "unknown", "emoji": "⚪",
            "status_text": "STATUS UNKNOWN",
            "status_detail": "Error fetching production data", "error": str(e)
        }


def scan_iran_oil_news(articles):
    """Scan articles for Iran oil export halts/shutdowns"""
    halt_keywords = [
        "iran oil halt", "iran stops oil exports", "iran oil shutdown",
        "iran suspends oil", "iran oil production cut", "oil embargo iran",
        "iran oil sanctions enforcement", "iran tanker seized",
        "strait of hormuz closed", "hormuz blockade",
        "iran oil exports stopped", "iran oil supply disruption"
    ]
    try:
        for article in articles:
            text = f"{article.get('title', '')} {article.get('description', '')}".lower()
            for keyword in halt_keywords:
                if keyword in text:
                    return {
                        "halt_detected": True,
                        "summary": article.get('title', 'Oil disruption detected'),
                        "url": article.get('url'),
                        "source": article.get('source', {}).get('name', 'Unknown')
                    }
        return {"halt_detected": False, "summary": None, "url": None, "source": None}
    except Exception as e:
        print(f"[Oil News Scan Error]: {e}")
        return {"halt_detected": False, "summary": None, "url": None}


# ============================================
# NEWS FETCHING (GDELT, NewsAPI, Reddit, RSS)
# ============================================
def fetch_newsapi_articles(query, days=7):
    """Fetch articles from NewsAPI"""
    if not NEWSAPI_KEY:
        print("[Iran] NewsAPI: No API key")
        return []

    from_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
    url = "https://newsapi.org/v2/everything"
    params = {
        'q': query, 'from': from_date, 'sortBy': 'publishedAt',
        'language': 'en', 'apiKey': NEWSAPI_KEY, 'pageSize': 100
    }

    try:
        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 200:
            articles = response.json().get('articles', [])
            for a in articles:
                a['language'] = 'en'
            print(f"[Iran] NewsAPI: {len(articles)} articles")
            return articles
        print(f"[Iran] NewsAPI: HTTP {response.status_code}")
        return []
    except Exception as e:
        print(f"[Iran] NewsAPI error: {e}")
        return []


def fetch_gdelt_articles(query, days=7, language='eng'):
    """Fetch articles from GDELT -- through the shared gateway (Oct 18 2026).
    Was a direct caller (2 attempts, 30s) and printed 'Failed after retries'
    for a 429 -- a rate limit read as a GDELT outage."""
    try:
        if not _GDELT_GATEWAY:
            return []
        wrapped_query = f"({query})" if ' OR ' in query else query
        raw, probe = _gw_fetch_probed(wrapped_query, language=language,
                                      timespan=f'{days}d', maxrecords=75,
                                      label=f'iran_protests/{language}')
        if not probe.get('sensed'):
            print(f"[Iran] GDELT {language}: not sensed ({probe.get('reason')}) -- "
                  f"we did not get to look; this is not 'no protests'")
            return []

        lang_code = {'eng': 'en', 'ara': 'ar', 'heb': 'he', 'fas': 'fa'}.get(language, 'en')
        standardized = []
        for article in raw or []:
            standardized.append({
                'title': article.get('title', ''),
                'description': article.get('title', ''),
                'url': article.get('url', ''),
                'publishedAt': article.get('published', ''),
                'source': {'name': article.get('source') or 'GDELT'},
                'content': article.get('title', ''),
                'language': lang_code
            })

        before_count = len(standardized)
        standardized = [a for a in standardized if validate_article_language(a, lang_code)]
        filtered = before_count - len(standardized)
        if filtered > 0:
            print(f"[Iran] GDELT {language}: Filtered {filtered} misclassified articles")

        print(f"[Iran] GDELT {language}: {len(standardized)} articles")
        return standardized

    except Exception as e:
        print(f"[Iran] GDELT {language} error: {e}")
        return []


def validate_article_language(article, expected_lang):
    """Basic validation that article content matches expected language."""
    text = f"{article.get('title', '')} {article.get('description', '')}".strip()
    if not text:
        return False

    if expected_lang == 'ar':
        arabic_chars = sum(1 for c in text if '\u0600' <= c <= '\u06FF')
        return arabic_chars >= len(text) * 0.15
    elif expected_lang == 'he':
        hebrew_chars = sum(1 for c in text if '\u0590' <= c <= '\u05FF')
        return hebrew_chars >= len(text) * 0.15
    elif expected_lang == 'fa':
        farsi_chars = sum(1 for c in text if '\u0600' <= c <= '\u06FF' or '\uFB50' <= c <= '\uFDFF')
        return farsi_chars >= len(text) * 0.15
    if expected_lang == 'en':
        latin_chars = sum(1 for c in text if 'A' <= c <= 'Z' or 'a' <= c <= 'z')
        return latin_chars >= len(text) * 0.30
    return True


def fetch_reddit_posts(days=7):
    """Fetch Reddit posts about Iran from relevant subreddits"""
    # v-Dec19-2026: Reddit closed its public feeds (see reddit_status.py).
    from reddit_status import reddit_off
    if reddit_off('Iran Protests'):
        return []
    subreddits = ["Iran", "NewIran", "Israel", "geopolitics"]
    keywords = ['Iran', 'protest', 'IRGC', 'Tehran', 'sanctions', 'nuclear']
    all_posts = []
    time_filter = "week" if days <= 7 else ("month" if days <= 30 else "year")

    for subreddit in subreddits:
        try:
            query = " OR ".join(keywords[:3])
            url = f"https://www.reddit.com/r/{subreddit}/search.json"
            params = {
                "q": query, "restrict_sr": "true", "sort": "new",
                "t": time_filter, "limit": 25
            }
            headers = {"User-Agent": REDDIT_USER_AGENT}
            time.sleep(2)
            response = requests.get(url, params=params, headers=headers, timeout=10)

            if response.status_code == 200:
                data = response.json()
                if "data" in data and "children" in data["data"]:
                    for post in data["data"]["children"]:
                        pd = post.get("data", {})
                        all_posts.append({
                            "title": pd.get("title", "")[:200],
                            "description": pd.get("selftext", "")[:300],
                            "url": f"https://www.reddit.com{pd.get('permalink', '')}",
                            "publishedAt": datetime.fromtimestamp(
                                pd.get("created_utc", 0), tz=timezone.utc
                            ).isoformat(),
                            "source": {"name": f"r/{subreddit}"},
                            "content": pd.get("selftext", ""),
                            "language": "en"
                        })
                    print(f"[Iran] Reddit r/{subreddit}: {len(data['data']['children'])} posts")
        except Exception as e:
            print(f"[Iran] Reddit r/{subreddit} error: {e}")
            continue

    print(f"[Iran] Reddit total: {len(all_posts)} posts")
    return all_posts


def fetch_iranwire_rss():
    """Fetch articles from Iran Wire RSS feeds"""
    articles = []
    feeds = {'en': 'https://iranwire.com/en/feed/', 'fa': 'https://iranwire.com/fa/feed/'}

    for lang, feed_url in feeds.items():
        try:
            print(f"[Iran] IranWire {lang}: Fetching RSS...")
            response = requests.get(feed_url, timeout=15, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })
            if response.status_code != 200:
                print(f"[Iran] IranWire {lang}: HTTP {response.status_code}")
                continue

            root = ET.fromstring(response.content)
            items = root.findall('.//item')

            for item in items[:15]:
                title_elem = item.find('title')
                link_elem = item.find('link')
                pubDate_elem = item.find('pubDate')
                description_elem = item.find('description')
                content_elem = item.find('{http://purl.org/rss/1.0/modules/content/}encoded')

                if title_elem is not None and link_elem is not None:
                    pub_date = pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat()
                    description = ''
                    if description_elem is not None and description_elem.text:
                        description = description_elem.text[:500]
                    elif content_elem is not None and content_elem.text:
                        description = content_elem.text[:500]

                    articles.append({
                        'title': title_elem.text or '', 'description': description,
                        'url': link_elem.text or '', 'publishedAt': pub_date,
                        'source': {'name': 'Iran Wire'}, 'content': description,
                        'language': lang
                    })

            print(f"[Iran] IranWire {lang}: ✓ {len([a for a in articles if a.get('language') == lang])} articles")
        except Exception as e:
            print(f"[Iran] IranWire {lang} error: {str(e)[:100]}")

    return articles


def fetch_hrana_rss():
    """Fetch articles from HRANA RSS feed"""
    articles = []
    feed_urls = [
        'https://www.en-hrana.org/feed/',
        'https://en-hrana.org/feed/',
        'https://en.hrana.org/feed/',
    ]

    for feed_url in feed_urls:
        try:
            print(f"[Iran] HRANA: Trying {feed_url}...")
            headers = {
                'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive', 'Cache-Control': 'no-cache',
            }
            response = requests.get(feed_url, headers=headers, timeout=20)

            if response.status_code != 200:
                print(f"[Iran] HRANA: HTTP {response.status_code} on {feed_url}")
                continue

            root = ET.fromstring(response.content)
            items = root.findall('.//item')
            for item in items[:15]:
                title_elem = item.find('title')
                link_elem = item.find('link')
                pubDate_elem = item.find('pubDate')
                description_elem = item.find('description')
                content_elem = item.find('{http://purl.org/rss/1.0/modules/content/}encoded')

                if title_elem is not None and link_elem is not None:
                    pub_date = pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat()
                    description = ''
                    if description_elem is not None and description_elem.text:
                        description = description_elem.text[:500]
                    elif content_elem is not None and content_elem.text:
                        description = content_elem.text[:500]

                    articles.append({
                        'title': title_elem.text or '', 'description': description,
                        'url': link_elem.text or '', 'publishedAt': pub_date,
                        'source': {'name': 'HRANA'}, 'content': description,
                        'language': 'en'
                    })
            print(f"[Iran] HRANA: ✓ {len(articles)} articles")
            if articles:
                return articles

        except requests.Timeout:
            print(f"[Iran] HRANA: Timeout on {feed_url}")
            continue
        except Exception as e:
            print(f"[Iran] HRANA error on {feed_url}: {str(e)[:100]}")
            continue

    if not articles:
        print("[Iran] HRANA: All feed URLs failed")
    return articles


# ============================================
# HRANA STRUCTURED DATA EXTRACTION
# ============================================
def extract_hrana_structured_data(articles):
    """Extract structured protest statistics from HRANA articles"""
    structured_data = {
        'confirmed_deaths': 0, 'deaths_under_investigation': 0,
        'seriously_injured': 0, 'total_arrests': 0,
        'cities_affected': 0, 'provinces_affected': 0,
        'protest_gatherings': 0, 'source_article': None,
        'last_updated': None, 'is_hrana_verified': False
    }

    patterns = {
        'confirmed_deaths': [
            r'confirmed\s+deaths?\s*:?\s*(\d{1,3}(?:,\d{3})*)',
            r'number\s+of\s+confirmed\s+deaths?\s*:?\s*(\d{1,3}(?:,\d{3})*)',
            r'(\d{1,3}(?:,\d{3})*)\s+(?:people\s+)?(?:have\s+been\s+)?killed'
        ],
        'deaths_under_investigation': [
            r'deaths?\s+under\s+(?:review|investigation)\s*:?\s*(\d{1,3}(?:,\d{3})*)',
        ],
        'seriously_injured': [
            r'seriously?\s+injured\s*:?\s*(\d{1,3}(?:,\d{3})*)',
            r'(\d{1,3}(?:,\d{3})*)\s+people\s+have\s+sustained\s+serious\s+injuries'
        ],
        'total_arrests': [
            r'total\s+(?:number\s+of\s+)?arrests?\s*(?:has\s+risen\s+to)?\s*:?\s*(\d{1,3}(?:,\d{3})*)',
            r'(\d{1,3}(?:,\d{3})*)\s+people?\s+(?:have\s+been\s+)?(?:arrested|detained)'
        ],
        'cities_affected': [
            r'(\d{1,3})\s+cities\s+(?:affected|involved)',
            r'protests?\s+in\s+(\d{1,3})\s+cities'
        ],
        'provinces_affected': [r'(?:all\s+)?(\d{1,2})\s+provinces'],
        'protest_gatherings': [r'(\d{1,3}(?:,\d{3})*)\s+protest\s+gatherings?']
    }

    hrana_articles = [a for a in articles if a.get('source', {}).get('name') == 'HRANA']

    for article in hrana_articles:
        title = article.get('title', '').lower()
        content = article.get('content', '').lower()
        is_summary = 'day ' in title and ('protest' in title or 'aggregated data' in content)

        if is_summary or 'aggregated data' in content or 'killed' in content or 'arrested' in content:
            full_text = f"{title} {content}"
            for key, pattern_list in patterns.items():
                for pattern in pattern_list:
                    match = re.search(pattern, full_text, re.IGNORECASE)
                    if match:
                        number_str = match.group(1).replace(',', '')
                        try:
                            number = int(number_str)
                            if number > structured_data[key]:
                                structured_data[key] = number
                                structured_data['source_article'] = article.get('url')
                                structured_data['last_updated'] = article.get('publishedAt')
                                structured_data['is_hrana_verified'] = True
                        except:
                            pass

    if structured_data['is_hrana_verified']:
        print(f"[Iran] HRANA Structured: deaths={structured_data['confirmed_deaths']}, "
              f"injured={structured_data['seriously_injured']}, arrests={structured_data['total_arrests']}")

    return structured_data

# ============================================
# WAR CASUALTY EXTRACTION (v3.2.0)
# Separate from protest casualties — tracks US-Israel strike deaths
# ============================================
WAR_CASUALTY_CAPS = {'deaths': 10000, 'injuries': 50000}

WAR_CASUALTY_KEYWORDS = {
    'deaths': [
        'killed in strikes', 'killed in airstrikes', 'killed in bombing',
        'dead in iran', 'dead in strikes', 'death toll iran strikes',
        'iran casualties', 'iran death toll', 'iranians killed',
        'civilians killed iran', 'soldiers killed iran',
        'irgc killed', 'military killed iran',
        'killed in us strikes', 'killed in israeli strikes',
        'preliminary figures', 'confirmed dead iran',
        'کشته در حمله', 'تلفات حمله',
    ],
    'injuries': [
        'wounded in strikes', 'injured in airstrikes', 'injured in bombing',
        'iran wounded', 'iranians injured', 'casualties iran strikes',
        'hospitalized iran strikes', 'civilian injuries iran',
        'مجروحان حمله', 'زخمی در حمله',
    ]
}

KNOWN_STRIKE_LOCATIONS = {
    'Tehran': {
        'coords': [35.6892, 51.3890],
        'targets': [
            {'name': 'Leadership House (Supreme Leader compound)', 'status': 'DESTROYED', 'date': '2026-02-28'},
            {'name': 'IRIB State Broadcasting HQ', 'status': 'DESTROYED', 'date': '2026-03-03'},
            {'name': 'Parliament Building (Majles)', 'status': 'STRUCK', 'date': '2026-03-02'},
            {'name': 'Assembly of Experts session venue', 'status': 'STRUCK', 'date': '2026-03-02'},
            {'name': 'IRGC Malek-Ashtar Building', 'status': 'DESTROYED', 'date': '2026-03-02'},
        ]
    },
    'Isfahan': {
        'coords': [32.6546, 51.6680],
        'targets': [
            {'name': 'Nuclear facilities (nearby)', 'status': 'STRUCK — IAEA reports no confirmed nuclear site damage', 'date': '2026-02-28'},
            {'name': 'Military installations', 'status': 'STRUCK', 'date': '2026-02-28'},
        ]
    },
    'Natanz': {
        'coords': [33.7225, 51.7266],
        'targets': [
            {'name': 'Natanz Nuclear Enrichment Facility', 'status': 'STATUS UNCLEAR — IAEA investigating', 'date': '2026-02-28'},
        ]
    },
    'Fordow': {
        'coords': [34.8800, 51.9900],
        'targets': [
            {'name': 'Fordow Underground Enrichment Facility', 'status': 'STATUS UNCLEAR — deeply buried', 'date': '2026-02-28'},
        ]
    },
    'Qom': {
        'coords': [34.6401, 50.8764],
        'targets': [
            {'name': 'Government/religious sites', 'status': 'STRUCK', 'date': '2026-02-28'},
        ]
    },
    'Karaj': {
        'coords': [35.8400, 50.9391],
        'targets': [
            {'name': 'Military/industrial sites', 'status': 'STRUCK', 'date': '2026-02-28'},
        ]
    },
    'Kermanshah': {
        'coords': [34.3142, 47.0650],
        'targets': [
            {'name': 'Military targets', 'status': 'STRUCK', 'date': '2026-02-28'},
        ]
    },
    'Bandar Abbas': {
        'coords': [27.1865, 56.2808],
        'targets': [
            {'name': 'IRGC Naval Base — 17 ships destroyed per CENTCOM', 'status': 'DESTROYED', 'date': '2026-02-28'},
        ]
    },
    'Bushehr': {
        'coords': [28.9234, 50.8203],
        'targets': [
            {'name': 'Naval/port facilities', 'status': 'STRUCK', 'date': '2026-02-28'},
        ]
    },
    'Shiraz': {
        'coords': [29.5918, 52.5837],
        'targets': [
            {'name': 'Military airfield', 'status': 'STRUCK', 'date': '2026-02-28'},
        ]
    },
    'Tabriz': {
        'coords': [38.0800, 46.2919],
        'targets': [
            {'name': 'Air defense installations', 'status': 'STRUCK', 'date': '2026-02-28'},
        ]
    },
}


def extract_war_casualties(articles):
    """Extract war casualty numbers from articles — separate from protest casualties."""
    war_cas = {'deaths': 0, 'injuries': 0, 'sources': set(), 'details': []}

    for article in articles:
        title = (article.get('title') or '').lower()
        description = (article.get('description') or '').lower()
        content = (article.get('content') or '').lower()
        text = f"{title} {description} {content}"
        source = article.get('source', {}).get('name', 'Unknown')
        url = article.get('url', '')

        # Only process war-related articles
        war_context = any(kw in text for kw in [
            'strike', 'airstrike', 'bombing', 'operation epic fury',
            'us attack iran', 'israel attack iran', 'combat operations iran',
            'iran war', 'iran casualties', 'iran death toll',
        ])
        if not war_context:
            continue
        # v3.3.0 -- a toll must be about IRAN. "Killed in Israeli strikes" in a
        # Lebanon or Gaza story was being counted as Iran's war dead.
        if 'iran' not in text and 'tehran' not in text:
            continue
        if any(x in text for x in ('lebanon', 'gaza', 'hezbollah', 'yemen')) and \
                'iran' not in title:
            continue

        sentences = re.split(r'[.!?]\s+', text)
        for sentence in sentences:
            if is_false_positive(sentence):
                continue

            for category, keywords in WAR_CASUALTY_KEYWORDS.items():
                for keyword in keywords:
                    if keyword not in sentence:
                        continue

                    # Extract numbers
                    patterns = [
                        r'(\d{1,6}(?:,\d{3})*)\s+(?:people\s+)?(?:were\s+|have\s+been\s+)?' + re.escape(keyword),
                        r'(?:more than|over|at least|nearly|approximately)\s+(\d{1,6}(?:,\d{3})*)\s+' + re.escape(keyword),
                        re.escape(keyword) + r'\s*(?::|to|rose to|reached)\s*(?:more than\s+)?(\d{1,6}(?:,\d{3})*)',
                        r'(\d{1,6}(?:,\d{3})*)\s+(?:dead|killed|died)',
                    ]

                    best_num = 0
                    for pattern in patterns:
                        match = re.search(pattern, sentence, re.IGNORECASE)
                        if match:
                            try:
                                num = int(match.group(1).replace(',', ''))
                                cap = WAR_CASUALTY_CAPS.get(category, 50000)
                                if num <= cap and num > best_num:
                                    best_num = num
                            except (ValueError, IndexError):
                                pass

                    if best_num > 0 and best_num > war_cas[category]:
                        war_cas[category] = best_num
                        war_cas['sources'].add(source)
                        war_cas['details'].append({
                            'type': category, 'count': best_num,
                            'source': source, 'url': url,
                            'published': article.get('publishedAt') or article.get('published') or '',
                            'sentence': sentence[:200]
                        })

    war_cas['sources'] = list(war_cas['sources'])

    # Build strike locations with article-detected cities
    strike_locations = []
    for city, data in KNOWN_STRIKE_LOCATIONS.items():
        city_mentioned = any(
            city.lower() in f"{a.get('title', '')} {a.get('description', '')}".lower()
            for a in articles
        )
        strike_locations.append({
            'name': city,
            'coords': data['coords'],
            'targets': data['targets'],
            'confirmed_in_articles': city_mentioned,
            'target_count': len(data['targets']),
        })

    war_cas['strike_locations'] = strike_locations
    war_cas['total_sites_struck'] = sum(
        len(d['targets']) for d in KNOWN_STRIKE_LOCATIONS.values()
    )
    war_cas['provinces_struck'] = '24 of 31 (per IDF statement, March 2026)'
    war_cas['total_munitions'] = '2,000+ strikes (per ISW/CENTCOM, March 2026)'
    war_cas['static_figures_as_of'] = '2026-03'
    war_cas['figure_note'] = ('Highest Iran-specific toll found in this scan\'s articles; '
                              'see details[].published for the date of each figure.')
    war_cas['operation_name'] = 'Operation Epic Fury (US) / Operation Roaring Lion (Israel)'
    war_cas['start_date'] = '2026-02-28'

    print(f"[Iran] War casualties: deaths={war_cas['deaths']}, injuries={war_cas['injuries']}, "
          f"strike locations={len(strike_locations)}")

    return war_cas
  
# ============================================
# CASUALTY EXTRACTION (from article text)
# ============================================
CASUALTY_CAPS = {'deaths': 500, 'injuries': 2000, 'arrests': 5000}

FALSE_POSITIVE_PATTERNS = [
    r'iran[- ]iraq war', r'world war', r'earthquake', r'flood',
    r'covid', r'pandemic', r'historical', r'since \d{4}',
    r'over the past \d+ years', r'in the \d{4}s',
    r'decades? ago', r'anniversary', r'commemorate',
]

CASUALTY_KEYWORDS = {
    'deaths': [
        'killed', 'dead', 'died', 'death toll', 'fatalities', 'deaths',
        'shot dead', 'gunned down', 'protesters killed',
        'کشته', 'مرگ', 'قتل'
    ],
    'injuries': [
        'injured', 'wounded', 'hurt', 'injuries', 'casualties',
        'hospitalized', 'gunshot wounds', 'injured protesters',
        'مجروح', 'زخمی', 'آسیب'
    ],
    'arrests': [
        'arrested', 'detained', 'detention', 'arrest', 'arrests',
        'taken into custody', 'apprehended', 'rounded up',
        'imprisoned', 'people have been arrested',
        'بازداشت', 'دستگیر', 'زندان'
    ]
}


def is_false_positive(sentence):
    """Check if a sentence is a historical/unrelated reference"""
    for pattern in FALSE_POSITIVE_PATTERNS:
        if re.search(pattern, sentence, re.IGNORECASE):
            return True
    return False


def extract_casualty_data(articles):
    """Extract casualty numbers from articles with false-positive filtering and caps."""
    casualties = {
        'deaths': 0, 'injuries': 0, 'arrests': 0,
        'sources': set(), 'details': []
    }

    number_before_kw = [
        r'(\d{{1,6}})\s+(?:people\s+)?(?:were\s+|have\s+been\s+)?{keyword}',
        r'(?:more than|over|at least|nearly|approximately|about|around)\s+(\d{{1,6}})\s+(?:people\s+)?(?:were\s+|have\s+been\s+)?{keyword}',
        r'(\d{{1,6}})\s+(?:people|protesters?|demonstrators?|citizens?|iranians?)\s+(?:were\s+|have\s+been\s+)?{keyword}',
    ]
    kw_before_number = [
        r'{keyword}\s+(?:of\s+)?(?:more than\s+|at least\s+|over\s+)?(\d{{1,6}})',
        r'{keyword}\s*(?::|to|rose to|reached|climbed to|stands at)\s*(?:more than\s+|at least\s+)?(\d{{1,6}})',
    ]

    for article in articles:
        title = article.get('title') or ''
        description = article.get('description') or ''
        content = article.get('content') or ''
        text = (title + ' ' + description + ' ' + content).lower()
        source = article.get('source', {}).get('name', 'Unknown')
        url = article.get('url', '')

        sentences = re.split(r'[.!?]\s+', text)

        for sentence in sentences:
            if is_false_positive(sentence):
                continue

            for category, keywords in CASUALTY_KEYWORDS.items():
                for keyword in keywords:
                    if keyword not in sentence:
                        continue

                    best_num = 0
                    for tmpl in number_before_kw:
                        pattern = tmpl.format(keyword=re.escape(keyword))
                        match = re.search(pattern, sentence, re.IGNORECASE)
                        if match:
                            try:
                                num = int(match.group(1).replace(',', ''))
                                if num > best_num:
                                    best_num = num
                            except (ValueError, IndexError):
                                pass

                    for tmpl in kw_before_number:
                        pattern = tmpl.format(keyword=re.escape(keyword))
                        match = re.search(pattern, sentence, re.IGNORECASE)
                        if match:
                            try:
                                num = int(match.group(1).replace(',', ''))
                                if num > best_num:
                                    best_num = num
                            except (ValueError, IndexError):
                                pass

                    cap = CASUALTY_CAPS.get(category, 5000)
                    if best_num > cap:
                        print(f"[Iran] Casualty cap hit: {category}={best_num} from '{source}' "
                              f"(cap={cap}), sentence: '{sentence[:150]}...'")
                        continue

                    if best_num > 0 and best_num > casualties[category]:
                        casualties[category] = best_num
                        casualties['sources'].add(source)
                        casualties['details'].append({
                            'type': category, 'count': best_num,
                            'source': source, 'url': url,
                            'sentence': sentence[:200]
                        })

    if casualties['deaths'] > 500:
        casualties['deaths'] = 0
    if casualties['injuries'] > 2000:
        casualties['injuries'] = 0
    if casualties['arrests'] > 5000:
        casualties['arrests'] = 0

    casualties['sources'] = list(casualties['sources'])
    print(f"[Iran] Casualties: deaths={casualties['deaths']}, "
          f"injuries={casualties['injuries']}, arrests={casualties['arrests']}")
    return casualties


# ============================================
# CITY EXTRACTION
# ============================================
IRAN_CITIES = [
    'tehran', 'isfahan', 'shiraz', 'tabriz', 'mashhad', 'ahvaz', 'kerman',
    'rasht', 'hamadan', 'yazd', 'sanandaj', 'zahedan', 'bandar abbas',
    'qom', 'arak', 'zanjan', 'gorgan', 'birjand', 'bushehr', 'karaj',
    'urmia', 'ardabil', 'ilam', 'khorramabad', 'bojnurd', 'semnan',
    'sari', 'yasuj', 'shahr-e kord', 'mahabad', 'marivan', 'piranshahr',
    'bukan', 'saqqez', 'javanrud', 'oshnavieh', 'divandarreh',
    'abadan', 'qazvin', 'babol', 'kish', 'chabahar'
]


def extract_cities_from_articles(articles):
    """Dynamically extract mentioned Iranian cities from articles"""
    city_counts = {}
    city_sources = {}

    for article in articles:
        text = f"{article.get('title', '')} {article.get('description', '')} {article.get('content', '')}".lower()
        source = article.get('source', {}).get('name', 'Unknown')
        url = article.get('url', '')

        for city in IRAN_CITIES:
            if city in text:
                city_counts[city] = city_counts.get(city, 0) + 1
                if city not in city_sources:
                    city_sources[city] = []
                if len(city_sources[city]) < 3:
                    city_sources[city].append({'name': source, 'url': url})

    sorted_cities = sorted(city_counts.items(), key=lambda x: x[1], reverse=True)
    return [
        {'name': city_name.title(), 'count': count, 'sources': city_sources.get(city_name, [])}
        for city_name, count in sorted_cities[:15]
    ]


# ============================================
# REGIME STABILITY INDEX
# ============================================
def calculate_regime_stability(all_articles, casualties, exchange_rate, oil_price,
                                num_cities, hrana_data, cache):
    """Multi-component Regime Stability Index: 100 = Stable, 0 = Collapse"""
    scores = {}

    # 1. PROTEST ACTIVITY (30%)
    protest_keywords = [
        'protest', 'demonstration', 'rally', 'strike', 'uprising',
        'unrest', 'riot', 'bazaar strike', 'shutdown', 'civil disobedience',
        'اعتراض', 'تظاهرات', 'اعتصاب'
    ]
    protest_articles = sum(1 for a in all_articles
                          if any(kw in f"{a.get('title', '')} {a.get('description', '')}".lower()
                                 for kw in protest_keywords))

    if protest_articles >= 50: protest_score = 15
    elif protest_articles >= 30: protest_score = 30
    elif protest_articles >= 15: protest_score = 45
    elif protest_articles >= 5: protest_score = 60
    else: protest_score = 80

    if num_cities >= 20: protest_score -= 15
    elif num_cities >= 10: protest_score -= 10
    elif num_cities >= 5: protest_score -= 5
    scores['protest_activity'] = max(0, min(100, protest_score))

    # 2. ECONOMIC PRESSURE (25%)
    irr_rate = exchange_rate.get('usd_to_irr', 1641000)
    if irr_rate >= 2000000: econ_score = 10
    elif irr_rate >= 1500000: econ_score = 25
    elif irr_rate >= 1000000: econ_score = 40
    elif irr_rate >= 700000: econ_score = 55
    elif irr_rate >= 500000: econ_score = 70
    else: econ_score = 85

    current_oil = oil_price.get('current_price', 74)
    if current_oil >= 90: econ_score += 10
    elif current_oil >= 75: econ_score += 5
    elif current_oil < 60: econ_score -= 10

    # Hormuz closure impact on economic score (v3.2.0)
    # Strait closure = Iran cannot export oil = economic collapse accelerates
    hormuz_traffic = cache.get('_hormuz_traffic_pct', 100)
    if hormuz_traffic <= 15:
        econ_score -= 20  # Effectively closed — exports halted
    elif hormuz_traffic <= 40:
        econ_score -= 12  # Severely restricted
    elif hormuz_traffic <= 70:
        econ_score -= 5   # Restricted

    scores['economic_pressure'] = max(0, min(100, econ_score))

    # 3. SECURITY RESPONSE (20%)
    total_casualties = casualties.get('deaths', 0) + casualties.get('injuries', 0)
    total_arrests = casualties.get('arrests', 0)

    if total_casualties >= 100: security_score = 20
    elif total_casualties >= 30: security_score = 35
    elif total_casualties >= 10: security_score = 50
    else: security_score = 65

    if total_arrests >= 1000: security_score -= 10
    elif total_arrests >= 100: security_score -= 5
    scores['security_response'] = max(0, min(100, security_score))

    # 4. GEOPOLITICAL TENSION (15%)
    geo_keywords_critical = [
        'war with iran', 'strike iran', 'attack iran', 'bomb iran',
        'carrier group', 'uss abraham lincoln', 'centcom',
        'strait of hormuz', 'hormuz drill', 'nuclear strike',
        'total war', 'military option',
        # Active war (v3.2.0)
        'operation epic fury', 'us strikes iran', 'israel strikes iran',
        'us israel joint strike', 'regime change iran',
        'khamenei killed', 'iran retaliates', 'iran fires missiles',
        'iran attacks israel', 'ballistic missile', 'cruise missile',
        'iran war', 'combat operations iran', 'iran under attack',
        'iran navy destroyed', 'iran air defense destroyed',
    ]
    geo_keywords_elevated = [
        'sanctions iran', 'iran threat', 'iran tensions',
        'iran nuclear', 'enrichment', 'iaea', 'iran israel', 'iran us'
    ]

    geo_critical = 0
    geo_elevated = 0
    for a in all_articles:
        text = f"{a.get('title', '')} {a.get('description', '')}".lower()
        if any(kw in text for kw in geo_keywords_critical): geo_critical += 1
        elif any(kw in text for kw in geo_keywords_elevated): geo_elevated += 1

    if geo_critical >= 10: geo_score = 15
    elif geo_critical >= 5: geo_score = 25
    elif geo_critical >= 2: geo_score = 40
    elif geo_elevated >= 10: geo_score = 45
    elif geo_elevated >= 5: geo_score = 55
    else: geo_score = 70
    scores['geopolitical_tension'] = max(0, min(100, geo_score))

    # 5. INTERNAL COHESION (10%)
    fracture_keywords = [
        'irgc vs', 'reformist', 'pezeshkian criticized', 'resign',
        'power struggle', 'factional', 'infighting', 'split',
        'khamenei successor', 'succession crisis', 'elite divide',
        # Wartime leadership decapitation (v3.2.0)
        'khamenei killed', 'khamenei dead', 'khamenei assassinated',
        'supreme leader killed', 'supreme leader dead',
        'assembly of experts struck', 'assembly of experts bombed',
        'shamkhani killed', 'regime collapse', 'regime change',
        'government continuity', 'chain of command disrupted',
        'leadership vacuum', 'no successor', 'mujtaba khamenei',
        'irgc command destroyed', 'c2 degraded', 'command and control',
    ]
    fracture_count = sum(1 for a in all_articles
                         if any(kw in f"{a.get('title', '')} {a.get('description', '')}".lower()
                                for kw in fracture_keywords))

    if fracture_count >= 10: cohesion_score = 25
    elif fracture_count >= 5: cohesion_score = 40
    elif fracture_count >= 2: cohesion_score = 55
    else: cohesion_score = 70
    scores['internal_cohesion'] = max(0, min(100, cohesion_score))

    # WEIGHTED COMPOSITE
    weights = {
        'protest_activity': 0.30, 'economic_pressure': 0.25,
        'security_response': 0.20, 'geopolitical_tension': 0.15,
        'internal_cohesion': 0.10
    }
    composite = sum(scores[k] * weights[k] for k in weights)

    # ── Rhetoric penalty (command node — v3.3.0) ──
    # Iran rhetoric tracker is a command node — IRGC/Khamenei escalation
    # directly reflects regime externalizing pressure, which destabilizes
    # the domestic stability picture. Penalty is stronger than Lebanon's
    # because proxy activation signals regime is in active-war posture.
    RHETORIC_PENALTY = {0: 0, 1: -2, 2: -5, 3: -10, 4: -18, 5: -28}
    rhetoric_penalty = 0
    proxy_penalty = 0
    try:
        if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
            import json as _json
            resp = requests.get(
                f"{UPSTASH_REDIS_URL}/get/rhetoric:iran:latest",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                timeout=5
            )
            rdata = resp.json()
            if rdata.get('result'):
                rhetoric_cache = _json.loads(rdata['result'])
                theatre_level = rhetoric_cache.get('theatre_escalation_level', 0)
                rhetoric_penalty = RHETORIC_PENALTY.get(theatre_level, 0)
                # Additional penalty if proxy activation index is elevated
                # — means Iran is actively directing proxies (wartime posture)
                PROXY_PENALTY = {0: 0, 1: 0, 2: -3, 3: -8, 4: -15, 5: -20}
                proxy_level = rhetoric_cache.get('proxy_activation_level', 0)
                proxy_penalty = PROXY_PENALTY.get(proxy_level, 0)
                print(f"[Iran Stability] Rhetoric penalty: {rhetoric_penalty} (theatre L{theatre_level}) | Proxy penalty: {proxy_penalty} (proxy L{proxy_level})")
    except Exception as e:
        print(f"[Iran Stability] Rhetoric penalty skipped: {e}")

    # ── Commodity penalty (Phase 3, v3.4.0 — May 5 2026) ──
    # Per-commodity stability penalties driven by COMMODITY_PENALTY_CONFIG.
    # Currently wheat-only (bread → regime stability lever). Architecture
    # is dict-driven so future commodities can be added without code changes.
    commodity_penalty = 0
    commodity_penalty_detail = {}
    commodity_data_for_response = cache.get('_iran_commodity_data')
    try:
        if commodity_data_for_response and commodity_data_for_response.get('commodity_summaries'):
            for summary in commodity_data_for_response['commodity_summaries']:
                cid = str(summary.get('commodity', '')).lower()
                config = COMMODITY_PENALTY_CONFIG.get(cid)
                if not config:
                    continue
                global_alert = str(summary.get('global_alert_level', 'normal')).lower()
                if global_alert == 'surge':
                    delta = config.get('penalty_surge', 0)
                elif global_alert == 'high':
                    delta = config.get('penalty_high', 0)
                else:
                    delta = 0
                if delta != 0:
                    commodity_penalty += delta
                    commodity_penalty_detail[cid] = {
                        'penalty':   delta,
                        'alert':     global_alert,
                        'rationale': config.get('rationale', ''),
                    }
            if commodity_penalty:
                print(f"[Iran Stability] Commodity penalty: {commodity_penalty} (detail: {commodity_penalty_detail})")
    except Exception as e:
        print(f"[Iran Stability] Commodity penalty skipped: {e}")

    stability_score = int(max(5, min(95, composite + rhetoric_penalty + proxy_penalty + commodity_penalty)))

    if stability_score >= 70: risk_level = "STABLE - Low Risk"
    elif stability_score >= 50: risk_level = "MODERATE RISK - Elevated Tensions"
    elif stability_score >= 30: risk_level = "HIGH RISK - Significant Instability"
    else: risk_level = "CRITICAL - Severe Instability"

    # Trend tracking
    today = datetime.now().strftime("%Y-%m-%d")
    trend_history = cache.get("stability_trend", [])
    if not trend_history or trend_history[-1].get("date") != today:
        trend_history.append({"date": today, "score": stability_score})
        trend_history = trend_history[-30:]
        cache["stability_trend"] = trend_history

    if len(trend_history) >= 2:
        diff = trend_history[-1]["score"] - trend_history[-2]["score"]
        trend = "increasing" if diff > 3 else ("decreasing" if diff < -3 else "stable")
    else:
        trend = "stable"

    print(f"[Iran Stability] ✅ Score: {stability_score}/100 ({risk_level}) | rhetoric={rhetoric_penalty} proxy={proxy_penalty}")

    return {
        "stability_score": stability_score, "risk_level": risk_level,
        "trend": trend, "trend_day_count": len(trend_history),
        "components": scores, "weights": weights,
        "composite_raw": round(composite, 1),
        "rhetoric_penalty": rhetoric_penalty,
        "proxy_penalty": proxy_penalty,
        "methodology": "Multi-component: Protest(30%) + Economic(25%) + Security(20%) + Geopolitical(15%) + Cohesion(10%) + Rhetoric + Proxy",
        "version": "3.3.0-command-node-rhetoric"
    }


# ============================================
# ENHANCED CASUALTIES (7d/30d/cumulative)
# ============================================
def build_enhanced_casualties(casualties, hrana_data, cache):
    """Build casualties_enhanced with recent, cumulative, trends."""
    today = datetime.now().strftime("%Y-%m-%d")
    casualty_history = cache.get("casualty_history", [])

    today_entry = {
        "date": today,
        "deaths": casualties.get('deaths', 0),
        "injuries": casualties.get('injuries', 0),
        "arrests": casualties.get('arrests', 0)
    }
    if not casualty_history or casualty_history[-1].get("date") != today:
        casualty_history.append(today_entry)
        casualty_history = casualty_history[-60:]
        cache["casualty_history"] = casualty_history

    cumulative_deaths = hrana_data.get('confirmed_deaths', 0) or "1,500+"
    cumulative_injuries = hrana_data.get('seriously_injured', 0) or "Unknown"
    cumulative_arrests = hrana_data.get('total_arrests', 0) or "30,000+"

    def calc_trend(key):
        if len(casualty_history) < 2:
            return 0
        recent = casualty_history[-1].get(key, 0)
        prev = casualty_history[-2].get(key, 0)
        return round(((recent - prev) / prev) * 100, 1) if prev > 0 else 0

    weeks_since = max(1, (datetime.now() - datetime(2022, 9, 16)).days / 7)

    return {
        "recent_7d": {
            "deaths": casualties.get('deaths', 0),
            "injuries": casualties.get('injuries', 0),
            "arrests": casualties.get('arrests', 0)
        },
        "recent_30d": {
            "deaths": casualties.get('deaths', 0) * 4,
            "injuries": casualties.get('injuries', 0) * 4,
            "arrests": casualties.get('arrests', 0) * 4
        },
        "trends": {
            "deaths": calc_trend('deaths'),
            "injuries": calc_trend('injuries'),
            "arrests": calc_trend('arrests')
        },
        "cumulative": {
            "deaths": cumulative_deaths,
            "injuries": cumulative_injuries,
            "arrests": cumulative_arrests
        },
        "averages": {
            "deaths_per_week": round(cumulative_deaths / weeks_since, 1) if isinstance(cumulative_deaths, (int, float)) else "--",
            "injuries_per_week": "--",
            "arrests_per_week": round(cumulative_arrests / weeks_since, 1) if isinstance(cumulative_arrests, (int, float)) else "--"
        },
        "hrana_verified": hrana_data.get('is_hrana_verified', False)
    }


# ============================================
# MAIN SCAN (called by background thread only)
# ============================================
def _run_iran_scan(days=7):
    """Core scan logic — called by background thread, NEVER by request handler."""
    cache = load_cache()
    print("[Iran] === Starting fresh data fetch ===")

    # Fetch all data sources
    newsapi_articles = []
    try:
        newsapi_articles = fetch_newsapi_articles('Iran protests OR Iran demonstrations OR Iran unrest', days)
    except Exception as e:
        print(f"[Iran] NewsAPI error: {e}")

    gdelt_query = 'iran protest OR iran demonstrations OR iran unrest OR iran crisis'
    gdelt_en = fetch_gdelt_articles(gdelt_query, days, 'eng')
    gdelt_ar = fetch_gdelt_articles(gdelt_query, days, 'ara')
    gdelt_fa = fetch_gdelt_articles(gdelt_query, days, 'fas')
    gdelt_he = fetch_gdelt_articles(gdelt_query, days, 'heb')

    reddit_posts = fetch_reddit_posts(days)
    iranwire_articles = fetch_iranwire_rss()
    hrana_articles = fetch_hrana_rss()

    # Google News RSS for active war coverage (v3.2.0)
    google_war_articles = []
    war_rss_queries = [
        'Iran+war+strait+hormuz+closed+shipping',
        'Iran+regime+change+khamenei+killed',
        'Iran+oil+exports+halted+sanctions',
    ]
    for wq in war_rss_queries:
        try:
            feed_url = f"https://news.google.com/rss/search?q={wq}&hl=en&gl=US&ceid=US:en"
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
            resp = requests.get(feed_url, timeout=10, headers=headers)
            if resp.status_code == 200:
                root = ET.fromstring(resp.content)
                for item in root.findall('.//item')[:10]:
                    title_elem = item.find('title')
                    link_elem = item.find('link')
                    pubDate_elem = item.find('pubDate')
                    if title_elem is not None and link_elem is not None:
                        google_war_articles.append({
                            'title': title_elem.text or '',
                            'description': title_elem.text or '',
                            'url': link_elem.text or '',
                            'publishedAt': pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat(),
                            'source': {'name': 'Google News'},
                            'content': title_elem.text or '',
                            'language': 'en'
                        })
        except Exception as e:
            print(f"[Iran] Google News RSS error: {e}")

    print(f"[Iran] Google News war RSS: {len(google_war_articles)} articles")

    telegram_articles = []
    if TELEGRAM_AVAILABLE:
        try:
            telegram_msgs = fetch_telegram_signals(hours_back=days*24, include_extended=True)
            if telegram_msgs:
                for msg in telegram_msgs:
                    telegram_articles.append({
                        'title': msg.get('title', '')[:200],
                        'description': msg.get('title', '')[:500],
                        'url': msg.get('url', ''),
                        'publishedAt': msg.get('published', ''),
                        'source': {'name': msg.get('source', 'Telegram')},
                        'content': msg.get('title', '')[:500],
                        'language': 'multi'
                    })
                print(f"[Iran] Telegram: {len(telegram_articles)} messages")
        except Exception as e:
            print(f"[Iran] Telegram error: {str(e)[:100]}")

    all_articles = (newsapi_articles + gdelt_en + gdelt_ar + gdelt_fa +
                    gdelt_he + reddit_posts + iranwire_articles + hrana_articles +
                    google_war_articles + telegram_articles)
    print(f"[Iran] Total articles: {len(all_articles)}")

    # Extract structured data
    hrana_data = extract_hrana_structured_data(hrana_articles)
    casualties_regex = extract_casualty_data(all_articles)
    war_casualties = extract_war_casualties(all_articles)

    if hrana_data['is_hrana_verified']:
        casualties = {
            'deaths': max(hrana_data['confirmed_deaths'], casualties_regex['deaths']),
            'deaths_under_investigation': hrana_data['deaths_under_investigation'],
            'injuries': max(hrana_data['seriously_injured'], casualties_regex['injuries']),
            'arrests': max(hrana_data['total_arrests'], casualties_regex['arrests']),
            'sources': list(set(['HRANA (verified)'] + casualties_regex['sources'])),
            'details': casualties_regex['details'],
            'hrana_verified': True,
            'hrana_source': hrana_data['source_article'],
            'hrana_updated': hrana_data['last_updated']
        }
    else:
        casualties = casualties_regex
        casualties['hrana_verified'] = False

    cities = extract_cities_from_articles(all_articles)
    num_cities = len(cities) if cities else (hrana_data.get('cities_affected') or 0)

    exchange_rate = get_exchange_rate()
    oil_data = get_brent_oil_price()
    reserves = get_iran_oil_reserves()
    hormuz_status = get_hormuz_status(all_articles)
    production_status = get_iran_oil_production_status(all_articles)

    # If Hormuz is closed, override production status to halted
    if hormuz_status['status'] in ('closed', 'severely_restricted'):
        production_status['status'] = 'halted'
        production_status['emoji'] = '🔴'
        production_status['status_text'] = 'EXPORTS HALTED — STRAIT CLOSED'
        production_status['status_detail'] = f"Strait of Hormuz {hormuz_status['status_text'].lower()}. ~{hormuz_status['traffic_level_pct']}% of normal traffic."
        production_status['news_link'] = (hormuz_status.get('source_article') or {}).get('url')

    # Store Hormuz traffic level in cache for stability calculation
    cache['_hormuz_traffic_pct'] = hormuz_status.get('traffic_level_pct', 100)

    # Read commodity pressure (Phase 3) — feeds stability penalty + frontend card
    commodity_pressure = _read_iran_commodity_pressure()
    if commodity_pressure:
        cache['_iran_commodity_data'] = commodity_pressure
        n_summaries = len(commodity_pressure.get('commodity_summaries', []))
        c_alert = commodity_pressure.get('alert_level', 'normal')
        print(f"[Iran] 🌾 Commodity pressure: alert={c_alert}, {n_summaries} exposures")
    else:
        cache['_iran_commodity_data'] = None
        print(f"[Iran] ℹ️ Commodity pressure: no data (cache cold or Iran not in bundle yet)")

    stability = calculate_regime_stability(
        all_articles, casualties, exchange_rate, oil_data,
        num_cities, hrana_data, cache
    )
    casualties_enhanced = build_enhanced_casualties(casualties, hrana_data, cache)
    government = get_government_status()

    articles_per_day = len(all_articles) / days if days > 0 else 0
    intensity_score = min(
        articles_per_day * 2 + num_cities * 4 +
        casualties['deaths'] * 0.5 + casualties['injuries'] * 0.2 +
        casualties['arrests'] * 0.1, 100
    )

    response_data = {
        'success': True,
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'days_analyzed': days,
        'total_articles': len(all_articles),
        'intensity': int(intensity_score),
        'regime_stability': stability,
        'exchange_rate': exchange_rate,
        'casualties': {
            'deaths': casualties.get('deaths', 0),
            'deaths_under_investigation': casualties.get('deaths_under_investigation', 0),
            'injuries': casualties.get('injuries', 0),
            'arrests': casualties.get('arrests', 0),
            'verified_sources': casualties.get('sources', []),
            'details': casualties.get('details', []),
            'hrana_verified': casualties.get('hrana_verified', False),
            'hrana_source': casualties.get('hrana_source'),
            'hrana_updated': casualties.get('hrana_updated')
        },
        'casualties_enhanced': casualties_enhanced,
        'war_casualties': war_casualties,
        'cities': cities,
        'num_cities_affected': num_cities,
        'oil_data': {
            'oil_price': oil_data, 'reserves': reserves,
            'sparkline': {
                'success': True,
                'data': oil_data.get('sparkline', []),
                'source': 'alpha_vantage' if oil_data.get('sparkline') else 'unavailable'
            },
            'production_status': production_status,
            'hormuz_status': hormuz_status
        },
        'commodity_pressure': commodity_pressure,
        'government': government,
        'articles_en': [a for a in all_articles if a.get('language') == 'en'
                        and not a.get('source', {}).get('name', '').startswith('r/')][:20],
        'articles_fa': [a for a in all_articles if a.get('language') == 'fa'][:20],
        'articles_ar': [a for a in all_articles if a.get('language') == 'ar'][:20],
        'articles_he': [a for a in all_articles if a.get('language') == 'he'][:20],
        'articles_reddit': [a for a in all_articles
                            if a.get('source', {}).get('name', '').startswith('r/')][:20],
        'articles_iranwire': iranwire_articles[:20],
        'articles_hrana': hrana_articles[:20],
        'cached': False,
        'version': '3.1.0'
    }

    cache["cached_response"] = response_data
    cache["last_full_fetch"] = datetime.now().isoformat()
    save_cache(cache)
    print(f"[Iran] Scan complete. Stability: {stability['stability_score']}, "
          f"Risk: {stability['risk_level']}")

    return response_data


# ============================================
# BACKGROUND SCAN TRIGGER (non-blocking)
# v3.1.0: Same pattern as military_tracker.py
# ============================================
def _trigger_iran_background_scan(app, days=7):
    """Start a background scan if one isn't already running."""
    global _iran_scan_running

    with _iran_scan_lock:
        if _iran_scan_running:
            print("[Iran] Background scan already in progress, skipping")
            return
        _iran_scan_running = True

    def _do_scan():
        global _iran_scan_running
        try:
            print("[Iran] Background scan starting...")
            _run_iran_scan(days=days)
        except Exception as e:
            print(f"[Iran] Background scan error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            with _iran_scan_lock:
                _iran_scan_running = False

    thread = threading.Thread(target=_do_scan, daemon=True)
    thread.start()


# ============================================
# ENDPOINT HANDLER (NEVER blocks)
# v3.1.0: Returns cache or skeleton, never runs synchronous scan
# ============================================
def scan_iran_protests_handler(app):
    """
    Endpoint handler — ALWAYS returns immediately.
    - Fresh cache → return it
    - Stale cache → return it + trigger background refresh
    - No cache → return empty skeleton + trigger background refresh
    NEVER runs _run_iran_scan() synchronously in the request handler.
    """
    from iran_protests import load_cache, save_cache, is_cache_fresh
    try:
        cache = load_cache()

        if "cached_response" in cache:
            last_fetch = cache.get("last_full_fetch", "unknown")
            try:
                fetch_time = datetime.fromisoformat(last_fetch)
                age_minutes = (datetime.now() - fetch_time).total_seconds() / 60
            except:
                age_minutes = -1

            cached = cache["cached_response"]
            cached["cached"] = True
            cached["cache_age_minutes"] = round(age_minutes, 1)

            # If stale, trigger background refresh
            if not is_cache_fresh(cache):
                cached["stale"] = True
                _trigger_iran_background_scan(app, days=7)
                print(f"[Iran] Serving stale cache ({age_minutes:.0f}min old), background refresh triggered")
            else:
                print(f"[Iran] Serving fresh cache ({age_minutes:.0f}min old)")

            return jsonify(cached)

        # No cache at all — return skeleton, background thread will populate
        print("[Iran] No cache found, returning skeleton. Background scan will populate.")
        _trigger_iran_background_scan(app, days=7)
        return jsonify(_build_empty_skeleton())

    except Exception as e:
        print(f"[Iran] ERROR in scan_iran_protests: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False, 'error': str(e),
            'intensity': 0,
            'regime_stability': {'stability_score': 0, 'risk_level': 'Error', 'trend': 'unknown'},
            'casualties': {'deaths': 0, 'injuries': 0, 'arrests': 0, 'sources': [],
                           'details': [], 'hrana_verified': False},
            'casualties_enhanced': None,
            'war_casualties': {
                'deaths': 0, 'injuries': 0, 'sources': [],
                'details': [], 'strike_locations': [],
                'total_sites_struck': 0, 'provinces_struck': 'Scanning...',
                'total_munitions': 'Scanning...', 'operation_name': 'Operation Epic Fury / Operation Roaring Lion',
                'start_date': '2026-02-28'
            },
            'exchange_rate': {}, 'oil_data': {}, 'government': {},
            'cities': [], 'num_cities_affected': 0,
            'articles_en': [], 'articles_fa': [], 'articles_ar': [],
            'articles_he': [], 'articles_reddit': [],
            'articles_iranwire': [], 'articles_hrana': [],
            'total_articles': 0
        }), 500


# ============================================
# OIL DATA ENDPOINT (backward compat)
# ============================================
def get_iran_oil_data_handler():
    """Handler for /api/iran-oil-data endpoint"""
    try:
        oil_price = get_brent_oil_price()
        reserves = get_iran_oil_reserves()
        production_status = get_iran_oil_production_status()

        return jsonify({
            "success": True, "oil_price": oil_price, "reserves": reserves,
            "sparkline": {
                "success": True, "data": oil_price.get("sparkline", []),
                "source": "alpha_vantage" if oil_price.get("sparkline") else "unavailable"
            },
            "production_status": production_status,
            "timestamp": datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ============================================
# PERIODIC BACKGROUND SCAN
# v3.1.0: Uses _trigger_iran_background_scan with lock
# ============================================
def start_iran_periodic_scan(app):
    """Launch background thread that refreshes Iran data every 6 hours"""
    global _iran_scan_thread
    if _iran_scan_thread is not None:
        print("[Iran] Periodic scan already running, skipping duplicate")
        return

    def periodic_scan():
        INTERVAL = 6 * 60 * 60  # 6 hours

        # Initial delay — let Gunicorn finish booting
        time.sleep(15)

        # Oct 18 2026 -- one instance runs this (instance_lock v1.1.0 leader;
        # the other Render instance serves pages and stands by).
        try:
            from instance_lock import my_turn as _my_turn
        except ImportError:
            _my_turn = lambda job: True   # no lock module: run (fail-open)
        while True:
            if not _my_turn('iran_protests_scan'):
                continue
            try:
                print(f"[Iran] Periodic scan starting at {datetime.now(timezone.utc).isoformat()}")
                _trigger_iran_background_scan(app, days=7)
                # Wait for scan to complete before sleeping
                time.sleep(60)
                while _iran_scan_running:
                    time.sleep(30)
                print(f"[Iran] Periodic scan complete. Sleeping {INTERVAL}s until next refresh.")
            except Exception as e:
                print(f"[Iran] Periodic scan error: {e}")
                import traceback
                traceback.print_exc()

            time.sleep(INTERVAL)

    _iran_scan_thread = threading.Thread(target=periodic_scan, daemon=True)
    _iran_scan_thread.start()
    print("[Iran] ✅ Periodic scan thread started (6-hour interval, 15s initial delay)")


# ============================================
# FLASK ROUTE REGISTRATION
# ============================================
def register_iran_routes(app):
    """
    Register Iran routes with Flask app.
    Call this from app.py: register_iran_routes(app)
    """
    @app.route('/scan-iran-protests', methods=['GET'])
    def scan_iran_protests():
        return scan_iran_protests_handler(app)

    @app.route('/api/iran-oil-data', methods=['GET'])
    def iran_oil_data():
        return get_iran_oil_data_handler()

    print("[Iran] ✅ Routes registered: /scan-iran-protests, /api/iran-oil-data")

    # Start background scan thread
    start_iran_periodic_scan(app)
