"""
Israel Stability Backend v1.0.0
Standalone microservice for Israel Stability Index

Deployed on: asifah-backend (Render) — same service as app.py
Redis: Same Upstash instance as ME/Europe backends (key: israel_cache)

MODULES:
- Economic indicators: NIS/USD (Yahoo Finance + fallback), TASE TA-35 index
- Conflict scanning: Google News RSS (ToI, Haaretz, JPost, Ynet, JPost)
- Strike/incident tracker: ACLED API (with RSS fallback when key unavailable)
- Knesset/coalition politics scanner
- Leadership status badges: Netanyahu, Bennett, Gallant, Smotrich, Ben Gvir
- Stability score: Active-war calibrated (not chronic-collapse like Lebanon)

SCORING MODEL (active war baseline):
  base = 50
  + economic_health (NIS stability, TASE performance)     max +10
  - war_intensity (conflict scan score)                   max -25
  - coalition_fragility                                   max -15
  - regional_threat_level (Iran, Hezbollah, Houthi)       max -15
  + hostage_deal_bonus (if active deal/ceasefire)         max +8
  - humanitarian_pressure (ICJ/ICC/intl isolation)        max -5
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import requests
import json

# curl_cffi: TLS/JA3 fingerprint impersonation for RSS feeds blocked by Cloudflare
# at the network layer. v1.5.0 (May 29 2026 — cascaded from us_stability.py).
try:
    from curl_cffi import requests as curl_requests
    CURL_CFFI_AVAILABLE = True
except ImportError:
    curl_requests = None
    CURL_CFFI_AVAILABLE = False
    print("[Israel Stability] WARNING: curl_cffi not installed — TLS impersonation unavailable")
import os
import time
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlparse
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
import threading
import central_bank      # Dec 28 2026: the governor's early exit, and outlets' English names
import evidence_rules as _ER            # the shared seven-day search and the outlets' names
import gaza_ceasefire    # Dec 28 2026: the Gaza ceasefire has its own source
from recency_gate import filter_recent  # the shared date limit
from market_day_change import previous_close as _previous_close   # one-day changes (Dec 24 2026)

try:
    from telegram_signals import fetch_telegram_signals
    TELEGRAM_AVAILABLE = True
    print("[Israel] ✅ Telegram signals available")
except ImportError:
    TELEGRAM_AVAILABLE = False
    print("[Israel] ⚠️ Telegram signals not available")
# ========================================
# CONFIGURATION
# ========================================

# v2.4.1 (Oct 28 2026) -- accept BOTH naming conventions. This module only
# read the *_REST_* names; every other ME-backend module (me_regional_bluf,
# rhetoric_tracker_israel, ...) reads UPSTASH_REDIS_URL / UPSTASH_REDIS_TOKEN.
# If Render only carries the short names, this file has been running with
# Redis silently OFF: no cache, no history, no rhetoric penalty, and no
# election-cycle state for the rhetoric tracker to read.
UPSTASH_URL   = (os.environ.get('UPSTASH_REDIS_REST_URL')
                 or os.environ.get('UPSTASH_REDIS_URL'))
UPSTASH_TOKEN = (os.environ.get('UPSTASH_REDIS_REST_TOKEN')
                 or os.environ.get('UPSTASH_REDIS_TOKEN'))
ACLED_API_KEY = os.environ.get('ACLED_API_KEY')       # Optional — falls back to RSS
ACLED_EMAIL   = os.environ.get('ACLED_EMAIL')          # Required with ACLED key
TASE_API_KEY  = os.environ.get('TASE_API_KEY')         # TASE Data Hub — indices online
REDIS_CACHE_KEY = 'israel_cache'
# v2.4.1 -- the 90-day history used to share REDIS_CACHE_KEY with the payload
# cache, so each one overwrote the other (and the history inherited the 4-hour
# payload TTL). Separate key, long TTL.
REDIS_HISTORY_KEY = 'israel_history'
HISTORY_TTL_SECONDS = 120 * 24 * 3600
CACHE_TTL_SECONDS = 4 * 60 * 60  # 4 hours

# Political figures — status is semi-static, updated via news scan heuristics.
# Date-stamped so the page can flag the grid as due for review once it ages.
POLITICAL_FIGURES_REVIEWED = '2026-12-23'
# v2.5.0 (Dec 23 2026) -- the Eisenkot government (38th) was sworn in on
# Dec 10 2026. Roles below are checked against Times of Israel / AJC / JNS
# reporting of Dec 10-21. Keys kept stable ('netanyahu', 'ben_gvir', ...)
# because build_leadership_status() and older pages read them by key.
POLITICAL_FIGURES = {
    'eisenkot': {
        'name': 'Gadi Eisenkot',
        'title': 'Prime Minister (since Dec 10 2026)',
        'party': 'Yashar',
        'flag': '🇮🇱',
        'icon': '🏛️',
        'status': 'IN OFFICE',
        'status_color': '#4ade80',
        'note': 'Minority government, won confidence 58-50 with Ra\'am voting yes from outside'
    },
    'netanyahu': {
        'name': 'Benjamin Netanyahu',
        'title': 'Opposition leader (Likud)',
        'party': 'Likud',
        'flag': '🇮🇱',
        'icon': '📣',
        'status': 'OPPOSITION',
        'status_color': '#fb923c',
        'note': 'Has pledged to bring the government down; calling weekly street protests. On trial (bribery/fraud)'
    },
    'liberman': {
        'name': 'Avigdor Liberman',
        'title': 'Defense Minister and acting PM',
        'party': 'Yisrael Beytenu',
        'flag': '🇮🇱',
        'icon': '🛡️',
        'status': 'ACTIVE',
        'status_color': '#4ade80',
        'note': 'Runs the Lebanon, Gaza and Iran files day to day'
    },
    'lapid': {
        'name': 'Yair Lapid',
        'title': 'Foreign Minister',
        'party': 'Yesh Atid',
        'flag': '🇮🇱',
        'icon': '🌐',
        'status': 'ACTIVE',
        'status_color': '#4ade80',
        'note': 'Yesh Atid (5 seats) inside the coalition'
    },
    'golan': {
        'name': 'Yair Golan',
        'title': 'National Security Minister (police)',
        'party': 'The Democrats',
        'flag': '🇮🇱',
        'icon': '🚓',
        'status': 'ACTIVE',
        'status_color': '#4ade80',
        'note': 'Owns the police response to the right-wing protests'
    },
    'abbas': {
        'name': 'Mansour Abbas',
        'title': "Ra'am leader (outside support)",
        'party': "Ra'am",
        'flag': '🇮🇱',
        'icon': '🗝️',
        'status': 'KINGMAKER',
        'status_color': '#22c55e',
        'note': "8 seats vote with the government from outside; says support is conditional and wants to join"
    },
    'bennett': {
        'name': 'Naftali Bennett',
        'title': "B'Yachad chairman (opposition)",
        'party': "B'Yachad",
        'flag': '🇮🇱',
        'icon': '🌟',
        'status': 'OPPOSITION',
        'status_color': '#facc15',
        'note': 'Six of his MKs left to join Yashar; he voted against the government'
    },
    'ben_gvir': {
        'name': 'Itamar Ben Gvir',
        'title': 'Otzma Yehudit leader (opposition)',
        'party': 'Otzma Yehudit',
        'flag': '🇮🇱',
        'icon': '🔥',
        'status': 'OPPOSITION',
        'status_color': '#f87171',
        'note': 'Joined protesters on the Ayalon highway Dec 12'
    },
    'smotrich': {
        'name': 'Bezalel Smotrich',
        'title': 'Religious Zionist Party leader (opposition)',
        'party': 'Religious Zionism',
        'flag': '🇮🇱',
        'icon': '💰',
        'status': 'OPPOSITION',
        'status_color': '#facc15',
        'note': 'Co-filed the Dec 21 no-confidence motion with Otzma Yehudit'
    },
}

# ========================================
# REDIS HELPERS (same pattern as Lebanon)
# ========================================

def _redis_available():
    return bool(UPSTASH_URL and UPSTASH_TOKEN)

def _redis_get(key):
    try:
        response = requests.get(
            f"{UPSTASH_URL}/get/{key}",
            headers={"Authorization": f"Bearer {UPSTASH_TOKEN}"},
            timeout=5
        )
        data = response.json()
        if data.get('result'):
            return json.loads(data['result'])
        return None
    except Exception as e:
        print(f"[Redis] GET error: {str(e)[:100]}")
        return None

def _redis_set(key, value, ex=None):
    try:
        cmd = ["SET", key, json.dumps(value)]
        if ex:
            cmd += ["EX", ex]
        response = requests.post(
            f"{UPSTASH_URL}",
            headers={
                "Authorization": f"Bearer {UPSTASH_TOKEN}",
                "Content-Type": "application/json"
            },
            json=cmd,
            timeout=5
        )
        result = response.json()
        if result.get('result') == 'OK':
            print(f"[Redis] ✅ Saved key: {key}")
            return True
        return False
    except Exception as e:
        print(f"[Redis] SET error: {str(e)[:100]}")
        return False

def load_israel_cache():
    if _redis_available():
        data = _redis_get(REDIS_HISTORY_KEY)
        if data:
            print(f"[Cache] ✅ Loaded israel_cache from Redis")
            return data
    return {
        'last_updated': None,
        'history': {},
        'metadata': {'storage': 'tmp_fallback'}
    }

def save_israel_cache(cache_data):
    cache_data['last_updated'] = datetime.now(timezone.utc).isoformat()
    if _redis_available():
        _redis_set(REDIS_HISTORY_KEY, cache_data, ex=HISTORY_TTL_SECONDS)
        return
    # /tmp fallback (ephemeral on Render — warns)
    print("[Cache] ⚠️ Redis not available — data will not persist across deploys")

def update_israel_history(snapshot: dict):
    """Append today's snapshot to rolling 90-day history."""
    try:
        cache = load_israel_cache()
        today = datetime.now(timezone.utc).date().isoformat()
        cache['history'][today] = snapshot
        # Keep 90 days max
        if len(cache['history']) > 90:
            for old in sorted(cache['history'].keys())[:-90]:
                del cache['history'][old]
        save_israel_cache(cache)
        print(f"[Cache] ✅ History updated for {today} ({len(cache['history'])} days)")
    except Exception as e:
        print(f"[Cache] History update error: {str(e)}")

# ========================================
# ECONOMIC INDICATORS
# ========================================

def fetch_nis_usd():
    """
    Fetch NIS/USD exchange rate.
    Primary: Yahoo Finance (ILS=X)
    Fallback: exchangerate-api open endpoint
    """
    print("[Israel Econ] Fetching NIS/USD...")
    try:
        url = "https://query1.finance.yahoo.com/v8/finance/chart/ILS=X?interval=1d&range=5d"
        r = requests.get(url, timeout=10, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        if r.status_code == 200:
            data = r.json()
            result = data.get('chart', {}).get('result', [{}])[0]
            meta = result.get('meta', {})
            price = meta.get('regularMarketPrice')
            prev  = _previous_close(result, 'ILS=X')   # Dec 24 2026: was the close a week back
            if price and price > 0:
                change_pct = ((price - prev) / prev * 100) if prev else 0
                trend = 'weakening' if change_pct > 0.1 else ('strengthening' if change_pct < -0.1 else 'stable')

                # v2.1.0 — Extract 5-day sparkline series from same response
                # (was previously discarded — Yahoo returns it for free with ?range=5d)
                sparkline = []
                try:
                    timestamps = result.get('timestamp') or []
                    closes = (result.get('indicators', {}) or {}).get('quote', [{}])[0].get('close') or []
                    for ts, close in zip(timestamps, closes):
                        if close is not None:
                            sparkline.append({
                                'time':  datetime.fromtimestamp(ts, tz=timezone.utc).isoformat(),
                                'value': round(float(close), 4),
                            })
                    print(f"[Israel Econ] ✅ NIS sparkline: {len(sparkline)} datapoints")
                except Exception as e:
                    print(f"[Israel Econ] NIS sparkline parse error: {str(e)[:80]}")

                print(f"[Israel Econ] ✅ NIS/USD: {price:.4f} ({change_pct:+.2f}%)")
                return {
                    'usd_to_ils': round(price, 4),
                    'change_pct_24h': round(change_pct, 3),
                    'trend': trend,
                    'source': 'Yahoo Finance',
                    'sparkline': sparkline,        # v2.1.0
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }
    except Exception as e:
        print(f"[Israel Econ] Yahoo Finance NIS error: {str(e)[:80]}")

    # Fallback
    try:
        r = requests.get("https://open.exchangerate-api.com/v6/latest/USD", timeout=10)
        if r.status_code == 200:
            rate = r.json().get('rates', {}).get('ILS')
            if rate:
                print(f"[Israel Econ] ✅ NIS/USD fallback: {rate:.4f}")
                return {
                    'usd_to_ils': round(rate, 4),
                    'change_pct_24h': 0,
                    'trend': 'stable',
                    'source': 'ExchangeRate-API',
                    'sparkline': [],   # v2.1.0 — fallback has no historical series
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }
    except Exception as e:
        print(f"[Israel Econ] Fallback NIS error: {str(e)[:80]}")

    print("[Israel Econ] Using NIS estimate")
    return {
        'usd_to_ils': 3.70,
        'change_pct_24h': 0,
        'trend': 'stable',
        'source': 'Estimated',
        'estimated': True,
        'sparkline': [],   # v2.1.0
        'timestamp': datetime.now(timezone.utc).isoformat()
    }


def fetch_tase_index():
    """
    Fetch Tel Aviv Stock Exchange TA-35 index.
    Primary:  TASE Data Hub API (datawise.tase.co.il) — last-rate + intraday
    Fallback: Yahoo Finance (^TA35 / ^TA125)
    """
    print("[Israel Econ] Fetching TASE TA-35...")

    # ── Check if TASE is open (Sun–Thu, Israel time) ──
    israel_tz = timezone(timedelta(hours=3))  # IST = UTC+3
    now_israel = datetime.now(israel_tz)
    tase_closed = now_israel.weekday() in (4, 5)  # 4=Friday, 5=Saturday
    if tase_closed:
        print(f"[Israel Econ] TASE closed (weekday={now_israel.weekday()}) — skipping to Yahoo fallback")

    # ── Primary: TASE official API (only when market may be open) ──
    if TASE_API_KEY and not tase_closed:
        try:
            headers = {
                "accept": "application/json",
                "accept-language": "en-US",
                "apikey": TASE_API_KEY
            }
            # Last rate — current index value
            r = requests.get(
                "https://datawise.tase.co.il/v1/tase-indices-online-data/last-rate",
                params={"indexId": 22},
                headers=headers,
                timeout=10
            )
            if r.status_code == 200:
                data = r.json()
                # Response is a list; find indexId=22
                entries = data if isinstance(data, list) else data.get('result', [data])
                entry = next((e for e in entries if str(e.get('indexId', '')) == '22'), entries[0] if entries else {})
                value = entry.get('lastIndexRate') or entry.get('indexRate') or entry.get('rate')
                change = entry.get('change') or entry.get('changeRate') or 0
                if value:
                    value = float(str(value).replace(',', ''))
                    change_pct = float(str(change).replace(',', '')) if change else 0
                    print(f"[Israel Econ] ✅ TASE API TA-35: {value:,.2f} ({change_pct:+.2f}%)")

                    # ── Intraday sparkline ──
                    sparkline = []
                    try:
                        open_time = "09:40:00"
                        r2 = requests.get(
                            "https://datawise.tase.co.il/v1/tase-indices-online-data/intraday",
                            params={"indexId": 22, "startTime": open_time},
                            headers=headers,
                            timeout=10
                        )
                        if r2.status_code == 200:
                            intraday_data = r2.json()
                            entries2 = intraday_data if isinstance(intraday_data, list) else intraday_data.get('result', [])
                            sparkline = [
                                {
                                    'time': e.get('lastSaleTime', ''),
                                    'value': float(str(e.get('lastIndexRate', 0)).replace(',', ''))
                                }
                                for e in entries2
                                if e.get('lastIndexRate')
                            ]
                            print(f"[Israel Econ] ✅ Intraday: {len(sparkline)} datapoints")
                    except Exception as e2:
                        print(f"[Israel Econ] Intraday error: {str(e2)[:80]}")

                    return {
                        'index': 'TA35',
                        'value': round(value, 2),
                        'change_pct_24h': round(change_pct, 3),
                        'trend': 'rising' if change_pct > 0.3 else ('falling' if change_pct < -0.3 else 'flat'),
                        'source': 'TASE Data Hub',
                        'sparkline': sparkline,
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    }
            print(f"[Israel Econ] TASE API returned {r.status_code} — falling back to Yahoo")
        except Exception as e:
            print(f"[Israel Econ] TASE API error: {str(e)[:80]}")

   # ── Yahoo Finance fallback ──
    TASE_LAST_KNOWN_KEY = 'tase_last_known'
    print("[Israel Econ] Using Yahoo Finance fallback for TASE...")
    for ticker in ['^TA35', '^TA125', 'TA35.TA', 'TA125.TA']:
        try:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d&range=5d"
            r = requests.get(url, timeout=10, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })
            if r.status_code == 200:
                data = r.json()
                result = data.get('chart', {}).get('result', [{}])[0]
                meta   = result.get('meta', {})
                price  = meta.get('regularMarketPrice')
                prev   = _previous_close(result, ticker)   # Dec 24 2026: was the close a week back
                if price and price > 0:
                    change_pct = ((price - prev) / prev * 100) if prev else 0
                    print(f"[Israel Econ] ✅ Yahoo {ticker}: {price:,.2f} ({change_pct:+.2f}%)")
                    # Cache this good value for use when market is closed
                    try:
                        if _redis_available():
                            _redis_set(TASE_LAST_KNOWN_KEY, json.dumps({'value': round(price, 2), 'change_pct_24h': round(change_pct, 3)}), ex=7*24*3600)
                    except Exception:
                        pass
                    return {
                        'index': ticker.replace('^', ''),
                        'value': round(price, 2),
                        'change_pct_24h': round(change_pct, 3),
                        'trend': 'rising' if change_pct > 0.3 else ('falling' if change_pct < -0.3 else 'flat'),
                        'source': 'Yahoo Finance',
                        'sparkline': [],
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    }
        except Exception as e:
            print(f"[Israel Econ] Yahoo {ticker} error: {str(e)[:80]}")
            continue

    # Last resort: serve cached last-known value
    try:
        if _redis_available():
            cached_tase = _redis_get(TASE_LAST_KNOWN_KEY)
            if cached_tase:
                last = json.loads(cached_tase)
                print(f"[Israel Econ] Using last-known TASE value: {last['value']}")
                return {
                    'index': 'TA35',
                    'value': last['value'],
                    'change_pct_24h': last.get('change_pct_24h', 0),
                    'trend': 'unknown',
                    'source': 'Yahoo Finance (last known)',
                    'sparkline': [],
                    'estimated': True,
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }
    except Exception as e:
        print(f"[Israel Econ] Last-known cache read failed: {e}")

    return {
        'index': 'TA35',
        'value': None,
        'change_pct_24h': 0,
        'trend': 'unknown',
        'source': 'Unavailable',
        'estimated': True,
        'sparkline': [],
        'timestamp': datetime.now(timezone.utc).isoformat()
    }


def fetch_eis_etf():
    """
    Fetch iShares MSCI Israel ETF (EIS) — proxy for foreign institutional
    confidence in Israeli equity markets. Trades on NYSE (so it tracks US
    investor sentiment toward Israel risk, NOT local TASE prices).

    Polarity: standard (rising EIS = global confidence; falling = stress).
    Source: Yahoo Finance v8 chart endpoint (free, no key).
    Returns same shape as fetch_tase_index() / fetch_nis_usd().

    v1.0.0 — added May 29 2026 for Financial Pulse Card spec.
    """
    print("[Israel Econ] Fetching EIS ETF (foreign institutional confidence)...")
    try:
        url = "https://query1.finance.yahoo.com/v8/finance/chart/EIS"
        r = requests.get(url, params={'interval': '1d', 'range': '1mo'},
                         timeout=10,
                         headers={'User-Agent': 'Mozilla/5.0 (AsifahAnalytics/1.0)'})
        if r.status_code != 200:
            print(f"[Israel Econ] EIS HTTP {r.status_code} — returning unavailable")
            return {
                'index': 'EIS',
                'value': None,
                'change_pct_24h': 0,
                'trend': 'unknown',
                'source': 'Yahoo Finance (unavailable)',
                'sparkline': [],
                'timestamp': datetime.now(timezone.utc).isoformat(),
            }
        data = r.json()
        result = (data.get('chart', {}).get('result') or [{}])[0]
        meta = result.get('meta', {})
        price = meta.get('regularMarketPrice')
        prev_close = _previous_close(result, 'EIS')   # Dec 24 2026: was the close a month back
        if price is None or prev_close in (None, 0):
            print("[Israel Econ] EIS: empty price field")
            return {
                'index': 'EIS',
                'value': None,
                'change_pct_24h': 0,
                'trend': 'unknown',
                'source': 'Yahoo Finance (no data)',
                'sparkline': [],
                'timestamp': datetime.now(timezone.utc).isoformat(),
            }
        change_pct = ((price - prev_close) / prev_close) * 100

        # ── 30-day sparkline from same response ──
        sparkline = []
        try:
            timestamps = result.get('timestamp', []) or []
            closes = (result.get('indicators', {}).get('quote') or [{}])[0].get('close', []) or []
            for i, ts in enumerate(timestamps):
                if i < len(closes) and closes[i] is not None:
                    sparkline.append({
                        'time':  datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat(),
                        'value': round(float(closes[i]), 2),
                    })
            print(f"[Israel Econ] ✅ EIS sparkline: {len(sparkline)} datapoints")
        except Exception as e:
            print(f"[Israel Econ] EIS sparkline parse error: {str(e)[:80]}")

        print(f"[Israel Econ] ✅ EIS: ${price:.2f} ({change_pct:+.2f}%)")
        return {
            'index': 'EIS',
            'value': round(float(price), 2),
            'change_pct_24h': round(change_pct, 2),
            'trend': 'rising' if change_pct > 0.3 else ('falling' if change_pct < -0.3 else 'flat'),
            'source': 'Yahoo Finance',
            'sparkline': sparkline,
            'timestamp': datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        print(f"[Israel Econ] EIS fetch error: {str(e)[:120]}")
        return {
            'index': 'EIS',
            'value': None,
            'change_pct_24h': 0,
            'trend': 'unknown',
            'source': 'Error',
            'sparkline': [],
            'timestamp': datetime.now(timezone.utc).isoformat(),
        }


def _compute_market_status_tase():
    """Compute TASE market status: 'open' / 'closed' / 'pre-market' / 'after-hours'.

    TASE hours: Sunday–Thursday, 09:30–17:24 Israel time (IST = UTC+3,
    DST UTC+3, simplification OK for status display).
    Friday/Saturday: closed (Shabbat).
    Pre-market: 08:30–09:30
    After-hours: 17:24–19:00
    """
    israel_tz = timezone(timedelta(hours=3))
    now_israel = datetime.now(israel_tz)
    weekday = now_israel.weekday()  # Mon=0 ... Sun=6
    hour = now_israel.hour
    minute = now_israel.minute
    minutes_since_midnight = hour * 60 + minute

    # Friday=4, Saturday=5: Shabbat, market closed
    if weekday in (4, 5):
        return 'closed'

    # Normal trading day windows (Sun-Thu = weekday 6,0,1,2,3)
    if 510 <= minutes_since_midnight <= 570:        # 08:30–09:30
        return 'pre-market'
    if 570 < minutes_since_midnight <= 1044:        # 09:30–17:24
        return 'open'
    if 1044 < minutes_since_midnight <= 1140:       # 17:24–19:00
        return 'after-hours'
    return 'closed'


def _compute_market_status_us():
    """Compute US market status for EIS (NYSE-listed): same logic as us_stability.

    US market: Mon–Fri, 09:30–16:00 ET (approximated as UTC-4).
    """
    now_utc = datetime.now(timezone.utc)
    et_hour = (now_utc.hour - 4) % 24
    weekday = now_utc.weekday()
    if weekday >= 5:    # Sat/Sun
        return 'closed'
    if 9 <= et_hour < 16:
        return 'open'
    if 4 <= et_hour < 9:
        return 'pre-market'
    if 16 <= et_hour < 20:
        return 'after-hours'
    return 'closed'


def _compute_market_status_aggregate(statuses):
    """Compute card-header aggregate status from a list of per-tile statuses.

    Rules:
      - All 'open' → 'open'
      - All 'closed' → 'closed'
      - Mixed open/closed (or open/pre-market/after-hours) → 'partial'
      - Mixed pre-market or after-hours when none open → use most-trading state
    """
    if not statuses:
        return 'closed'
    unique = set(statuses)
    if unique == {'open'}:
        return 'open'
    if unique == {'closed'}:
        return 'closed'
    if 'open' in unique:
        return 'partial'    # any market open while others aren't
    if 'pre-market' in unique:
        return 'pre-market'
    if 'after-hours' in unique:
        return 'after-hours'
    return 'closed'


def build_israel_financial_pulse(nis_data, tase_data, eis_data):
    """Assemble the canonical Financial Pulse Card payload for Israel.

    Three tiles: TASE TA-35, NIS/USD, EIS ETF.
    Per-tile market_status + aggregate card-level status.
    Polarity-aware tier coloring (NIS inverted: rising USD/ILS = weakening shekel = stress).

    v1.0.0 — Financial Pulse Card spec (May 29 2026).
    """
    tase_status = _compute_market_status_tase()
    nis_status  = 'open'   # FX trades 24/5 globally; treat as always open during weekdays
    now_utc     = datetime.now(timezone.utc)
    if now_utc.weekday() >= 5:    # Sat/Sun: FX effectively closed
        nis_status = 'closed'
    eis_status  = _compute_market_status_us()

    aggregate = _compute_market_status_aggregate([tase_status, nis_status, eis_status])

    def _tier(chg, inverted=False):
        """Polarity-aware tier. Inverted=True for NIS (higher rate = bad)."""
        if inverted:
            chg = -chg
        if chg <= -2:  return 'stress'
        if chg <= -1:  return 'warning'
        if chg >= 2:   return 'rally'
        return 'stable'

    # TASE tile
    tase_value = tase_data.get('value')
    tase_chg = tase_data.get('change_pct_24h', 0) or 0
    tase_tile = {
        'name':           'TASE TA-35',
        'ticker':         'TA35',
        'value':          tase_value,
        'change_pct_24h': tase_chg,
        'trend':          tase_data.get('trend', 'flat'),
        'tier':           _tier(tase_chg),
        'source':         tase_data.get('source', 'TASE'),
        'market_status':  tase_status,
        'timestamp':      tase_data.get('timestamp'),
        'sparkline':      tase_data.get('sparkline', []),
    }

    # NIS/USD tile — inverted polarity (high rate = weak shekel = stress)
    # The NIS field is usd_to_ils (so value of 3.7 means 1 USD = 3.7 ILS, i.e. weak shekel)
    nis_value = nis_data.get('usd_to_ils')
    nis_chg = nis_data.get('change_pct_24h', 0) or 0
    nis_tile = {
        'name':           'NIS / USD',
        'ticker':         'ILS',
        'value':          nis_value,
        'change_pct_24h': nis_chg,
        'trend':          nis_data.get('trend', 'flat'),
        'tier':           _tier(nis_chg, inverted=True),
        'source':         nis_data.get('source', 'Yahoo Finance'),
        'market_status':  nis_status,
        'timestamp':      nis_data.get('timestamp'),
        'sparkline':      nis_data.get('sparkline', []),
    }

    # EIS tile — standard polarity (high price = global confidence)
    eis_value = eis_data.get('value')
    eis_chg = eis_data.get('change_pct_24h', 0) or 0
    eis_tile = {
        'name':           'iShares MSCI Israel',
        'ticker':         'EIS',
        'value':          eis_value,
        'change_pct_24h': eis_chg,
        'trend':          eis_data.get('trend', 'flat'),
        'tier':           _tier(eis_chg),
        'source':         eis_data.get('source', 'Yahoo Finance'),
        'market_status':  eis_status,
        'timestamp':      eis_data.get('timestamp'),
        'sparkline':      eis_data.get('sparkline', []),
    }

    return {
        'country':        'IL',
        'card_label':     'Israel Financial Pulse',
        'market_status':  aggregate,
        'last_refreshed': datetime.now(timezone.utc).isoformat(),
        'tiles': {
            'TASE':    tase_tile,
            'NIS_USD': nis_tile,
            'EIS':     eis_tile,
        },
    }


# ========================================
# CONFLICT & NEWS SCANNING
# ========================================

WAR_KEYWORDS = [
    # ── Active hostilities (war) ──
    'IDF strike', 'Israeli airstrike', 'Gaza offensive', 'IDF operation',
    'Hamas attack', 'missile attack Israel', 'drone Israel', 'ballistic missile Israel',
    'Iron Dome intercept', 'Ben Gurion Airport closed', 'Hezbollah fire',
    'Houthi missile', 'Iran attack Israel',
    # ── Hostage situation ──
    'hostage deal', 'hostage release', 'Gaza ceasefire', 'ceasefire collapse',
    'hostage negotiations', 'Sinwar', 'Hamas ceasefire',
    # ── Coalition crisis signals ──
    'Ben Gvir resign', 'Ben Gvir threatens', 'Smotrich coalition',
    'Netanyahu coalition', 'no confidence Netanyahu', 'coalition collapse',
    'Netanyahu resign', 'Netanyahu indictment',
    # ── Opposition signals (legacy index — kept for backward compat) ──
    'Bennett prime minister', 'Bennett challenge Netanyahu', 'Bennett coalition'
]

# v2.1.0 (April 2026) — Named keyword sets to replace error-prone slice indexing.
# The old [:14] / [14:22] / [22:30] / [30:] slices were OFF-BY-ONE and only
# detected ONE Bennett keyword instead of three. These sets are now the source
# of truth for the classifier; WAR_KEYWORDS list above is kept for backward
# compatibility with anything else that imports it.

WAR_KW_WAR = [
    'IDF strike', 'Israeli airstrike', 'Gaza offensive', 'IDF operation',
    'Hamas attack', 'missile attack Israel', 'drone Israel', 'ballistic missile Israel',
    'Iron Dome intercept', 'Ben Gurion Airport closed', 'Hezbollah fire',
    'Houthi missile', 'Iran attack Israel',
]

WAR_KW_HOSTAGE = [
    'hostage deal', 'hostage release', 'Gaza ceasefire', 'ceasefire collapse',
    'hostage negotiations', 'Sinwar', 'Hamas ceasefire',
]

WAR_KW_COALITION = [
    # v2.5.0 (Dec 23 2026) -- the sitting coalition is Eisenkot's. The old
    # Ben Gvir / Smotrich exit-threat terms now describe the opposition.
    'Eisenkot coalition', 'Eisenkot government', 'no confidence Eisenkot',
    'leaves the coalition', 'quits the coalition', "Ra'am support", 'UTJ coalition',
    'coalition collapse', 'Netanyahu indictment',
    # New in v2.1.0
    'coalition crisis Israel', 'haredi draft', 'ultra-Orthodox draft',
    'Knesset dissolved', 'Knesset vote no confidence', 'Likud rebellion',
    'budget vote Israel', 'Otzma Yehudit', 'Religious Zionism Israel',
]

# ── OPPOSITION KEYWORDS — the big expansion ──
# Captures Bennett, Lapid, Eisenkot, Gantz, Liberman + the new "Together" party
# + bloc dynamics + early-elections signals. This is what fills the Opposition
# Watch card (formerly Bennett Watch).
OPPOSITION_KW = [
    # Bennett — full name + role variants
    'Bennett', 'Naftali Bennett', 'former PM Bennett', 'Bennett 2026',
    'Bennett polling', 'Bennett party', 'Bennett opposition', 'Bennett Knesset',
    'Bennett warned', 'Bennett criticized', 'Bennett to launch', 'Bennett new party',
    # Lapid
    'Lapid', 'Yair Lapid', 'Yesh Atid', 'Lapid opposition',
    'Lapid Bennett', 'opposition leader Lapid',
    # Together party (April 26, 2026 merger)
    'Together party', 'Together led by Bennett', 'Bennett Lapid alliance',
    'Bennett Lapid merger', 'Bennett Lapid unite', 'Bennett Lapid party',
    'opposition merger Israel', 'opposition unite Israel',
    # Eisenkot / Yashar
    'Eisenkot', 'Gadi Eisenkot', 'Yashar party', 'Yashar Israel',
    'Eisenkot Bennett', 'Eisenkot join', 'Yashar Eisenkot',
    # Gantz / National Unity
    'Gantz', 'Benny Gantz', 'National Unity Israel', 'Gantz party',
    'Gantz opposition', 'Gantz Knesset',
    # Liberman / Yisrael Beiteinu
    'Liberman', 'Avigdor Liberman', 'Yisrael Beiteinu',
    # Bloc dynamics
    'anti-Netanyahu bloc', 'opposition bloc Israel', 'Zionist opposition',
    'change bloc', 'opposition coalition Israel',
    # Early elections / electoral pressure
    # v2.2.0 (Sep 27 2026): hardcoded '2026' / 'by October' removed -- year
    # variants are generated at scan time by elections_proximity_keywords().
    'early elections Israel', 'Knesset election', 'snap election Israel',
    'dissolve Knesset', 'Israel goes to elections',
    # Hebrew opposition + electoral pressure (Israeli politics breaks in
    # Hebrew first; the English wires follow by a day)
    'בחירות מוקדמות', 'פיזור הכנסת', 'ממשלת מעבר', 'הצבעת אי אמון',
    'בנט', 'לפיד', 'איזנקוט', 'גנץ', 'ליברמן', 'האופוזיציה',
    # v2.5.0 (Dec 23 2026) -- after Dec 10 the opposition is Netanyahu's bloc.
    'opposition leader Netanyahu', 'Netanyahu opposition', 'Likud opposition',
    'right-wing protest Israel', 'Kaplan protest', 'Ayalon protest',
    'נתניהו האופוזיציה', 'הפגנת הימין',
    # Polling signals
    'Israel poll', 'Channel 12 poll Israel', 'Channel 13 poll Israel',
    'Maariv poll', 'Walla poll Israel', 'Israeli poll seats',
]

# ── ELECTIONS PROXIMITY signals — high-priority subset ──
# These specifically trigger the Elections Vector. When these surface,
# elections are imminent / called / being debated.
#
# v2.2.0 (Sep 27 2026) — THREE FIXES
#   1. NO HARDCODED YEARS. The old list carried 'October 2026 elections',
#      'Israel election 2026' and 'Israel election by October'. Those go stale
#      the moment the cycle moves, and Israel's cycle does not end at the
#      vote: formation, failure to form, and a re-run in the FOLLOWING year
#      are the bigger instability window. Year variants are now generated at
#      scan time for the current year AND the next one.
#   2. HEBREW + ARABIC. Israeli political breaks happen in Hebrew first;
#      Palestinian coverage of an Israeli election runs in Arabic. An
#      English-only net finds both a day late, or not at all.
#   3. See the scoring change in scan_israel_conflict() — the old
#      hits * 10 saturated at ten articles.
ELECTIONS_PROXIMITY_BASE_EN = [
    'early elections Israel', 'snap election Israel', 'dissolve Knesset',
    'Israel goes to elections', 'Knesset dissolved', 'no confidence Eisenkot',
    'Eisenkot government falls', '2027 budget deadline',
    'no confidence vote Israel', 'budget vote fails', 'coalition collapse',
    'caretaker government Israel', 'election date set Israel',
    'mandate to form a government', 'unable to form a government',
    'coalition talks collapse',
]

ELECTIONS_PROXIMITY_HE = [
    'בחירות מוקדמות',        # early elections
    'פיזור הכנסת',           # dissolution of the Knesset
    'חוק פיזור',             # dissolution bill
    'ממשלת מעבר',            # caretaker/transition government
    'הצבעת אי אמון',         # no-confidence vote
    'אי אמון בממשלה',        # no confidence in the government
    'מועד הבחירות',          # the election date
    'הרכבת הממשלה',          # forming the government
    'לא הצליח להרכיב',       # failed to form
    'קריסת הקואליציה',       # coalition collapse
]

ELECTIONS_PROXIMITY_AR = [
    'انتخابات مبكرة',         # early elections
    'حل الكنيست',             # dissolving the Knesset
    'حكومة انتقالية',          # transitional government
    'سحب الثقة',              # withdrawal of confidence
    'فشل تشكيل الحكومة',      # failure to form the government
    'أزمة الائتلاف',           # coalition crisis
]


def elections_proximity_keywords(now=None):
    """Elections-proximity keyword net, with year variants derived at CALL time.

    Called from the scan (not frozen at import) so a process that stays up
    across New Year does not keep hunting last year's election. Covers the
    current year and the next one, because in Israel the vote is the middle
    of the story, not the end of it.
    """
    y = (now or datetime.now(timezone.utc)).year
    kws = (list(ELECTIONS_PROXIMITY_BASE_EN)
           + list(ELECTIONS_PROXIMITY_HE)
           + list(ELECTIONS_PROXIMITY_AR))
    for yr in (y, y + 1):
        kws += [
            f'Israel election {yr}', f'{yr} Israel elections',
            f'Knesset election {yr}', f'Israeli elections {yr}',
            f'בחירות {yr}', f'انتخابات إسرائيل {yr}',
        ]
    return kws


# Back-compat: anything importing the old constant still works. The scan
# itself calls elections_proximity_keywords() so the years stay live.
ELECTIONS_PROXIMITY_KW = elections_proximity_keywords()

SEVERITY_HIGH = [
    'war', 'explosion', 'killed', 'dead', 'casualties', 'attack', 'strike',
    'fired', 'launched', 'intercepted', 'ceasefire collapse', 'escalation',
    'ground operation', 'invasion', 'offensive', 'missile', 'ballistic'
]

# The government, coalition, budget, defense, Eisenkot, "Bank of Israel", governor, Iran, Lebanon,
# Gaza, Haredim. rhetoric_tracker_israel.py reads the same search.
CALCALIST_SEARCH = ('https://news.google.com/rss/search?q=site:calcalist.co.il+%D7%9E%D7%9E%D7%A9%D7%9C%D7%94+OR+%D7%A7%D7%95%D7%90%D7%9C%D7%99%D7%A6%D7%99%D7%94+OR+%D7%AA%D7%A7%D7%A6%D7%99%D7%91+OR+%D7%91%D7%99%D7%98%D7%97%D7%95%D7%9F+OR+%D7%90%D7%99%D7%96%D7%A0%D7%A7%D7%95%D7%98+OR+%22%D7%91%D7%A0%D7%A7+%D7%99%D7%A9%D7%A8%D7%90%D7%9C%22+OR+%D7%A0%D7%92%D7%99%D7%93+OR+%D7%90%D7%99%D7%A8%D7%90%D7%9F+OR+%D7%9C%D7%91%D7%A0%D7%95%D7%9F+OR+%D7%A2%D7%96%D7%94+OR+%D7%97%D7%A8%D7%93%D7%99%D7%9D')

RSS_SOURCES = [
    # Times of Israel
    ('https://news.google.com/rss/search?q=site:timesofisrael.com&hl=en&gl=US&ceid=US:en', 'Times of Israel'),
    # Jerusalem Post
    ('https://www.jpost.com/rss/rssfeedsfrontpage.aspx', 'Jerusalem Post'),
    # Haaretz (English)
    ('https://www.haaretz.com/cmlink/1.628765', 'Haaretz'),
    # Google News — Israel war
    ('https://news.google.com/rss/search?q=Israel+IDF+Gaza+war&hl=en&gl=US&ceid=US:en', 'Google News - War'),
    # Google News — coalition
    ('https://news.google.com/rss/search?q=Netanyahu+coalition+Knesset&hl=en&gl=US&ceid=US:en', 'Google News - Coalition'),
    # Google News — Bennett
    ('https://news.google.com/rss/search?q=Naftali+Bennett+Israel+politics&hl=en&gl=US&ceid=US:en', 'Google News - Bennett'),
    # Google News — hostages
    ('https://news.google.com/rss/search?q=Israel+hostage+deal+Gaza+ceasefire&hl=en&gl=US&ceid=US:en', 'Google News - Hostages'),
    # Ynet (English via Google)
    ('https://news.google.com/rss/search?q=Ynet+Israel&hl=en&gl=US&ceid=US:en', 'Ynet'),

    # ── v2.2.0 (Sep 27 2026) HEBREW + ARABIC SOURCING ──
    # Hebrew and Arabic KEYWORDS are inert without Hebrew and Arabic SOURCES:
    # a keyword net that can never fire reads as 'quiet' forever, which is the
    # failure mode this platform spent two weekends removing. Keywords and
    # sources ship together or not at all.
    ('https://news.google.com/rss/search?q=%D7%91%D7%97%D7%99%D7%A8%D7%95%D7%AA%20%D7%9B%D7%A0%D7%A1%D7%AA%20OR%20%D7%A4%D7%99%D7%96%D7%95%D7%A8%20%D7%94%D7%9B%D7%A0%D7%A1%D7%AA&hl=iw&gl=IL&ceid=IL:iw',
     'Google News HE - Elections'),
    ('https://news.google.com/rss/search?q=%D7%A7%D7%95%D7%90%D7%9C%D7%99%D7%A6%D7%99%D7%94%20%D7%A0%D7%AA%D7%A0%D7%99%D7%94%D7%95%20OR%20%D7%9E%D7%9E%D7%A9%D7%9C%D7%AA%20%D7%9E%D7%A2%D7%91%D7%A8&hl=iw&gl=IL&ceid=IL:iw',
     'Google News HE - Coalition'),
    ('https://news.google.com/rss/search?q=%D8%A7%D9%86%D8%AA%D8%AE%D8%A7%D8%A8%D8%A7%D8%AA%20%D8%A5%D8%B3%D8%B1%D8%A7%D8%A6%D9%8A%D9%84%20OR%20%D8%AD%D9%84%20%D8%A7%D9%84%D9%83%D9%86%D9%8A%D8%B3%D8%AA&hl=ar&gl=EG&ceid=EG:ar',
     'Google News AR - Israeli Politics'),

    # Second Haaretz path. rss_monitor.py uses this URL; this file has used
    # cmlink/1.628765. One of them is probably dead -- feed_health will say
    # which, and then the dead one gets pulled with a dated comment (standing
    # source rule). Until then, keep both rather than guess.
    ('https://news.google.com/rss/search?q=site:haaretz.com&hl=en&gl=US&ceid=US:en', 'Haaretz (alt path)'),

    # ── v2.3.0 (Oct 3 2026) PALESTINIAN FINANCIAL ACCESS SOURCING ──
    # The correspondent-banking and clearance decisions are covered in the
    # Israeli business press and the Arabic Palestinian press days before the
    # English wires carry them. Shipping the lane keywords without these feeds
    # would produce a net that can never fire, which reads as 'quiet' forever.
    ('https://news.google.com/rss/search?q=%D7%9B%D7%A1%D7%A4%D7%99%20%D7%94%D7%9E%D7%A1%D7%99%D7%9D%20%D7%94%D7%A4%D7%9C%D7%A1%D7%98%D7%99%D7%A0%D7%99%D7%9D%20OR%20%D7%9B%D7%AA%D7%91%20%D7%A9%D7%99%D7%A4%D7%95%D7%99%20%D7%91%D7%A0%D7%A7%D7%99%D7%9D%20OR%20%D7%A1%D7%9C%D7%99%D7%A7%D7%94%20%D7%A4%D7%9C%D7%A1%D7%98%D7%99%D7%A0%D7%99%D7%AA&hl=iw&gl=IL&ceid=IL:iw',
     'Google News HE - Palestinian Finance'),
    ('https://news.google.com/rss/search?q=%D8%A3%D9%85%D9%88%D8%A7%D9%84%20%D8%A7%D9%84%D9%85%D9%82%D8%A7%D8%B5%D8%A9%20OR%20%D8%B1%D9%88%D8%A7%D8%AA%D8%A8%20%D8%A7%D9%84%D9%85%D9%88%D8%B8%D9%81%D9%8A%D9%86%20%D8%A7%D9%84%D9%81%D9%84%D8%B3%D8%B7%D9%8A%D9%86%D9%8A%D9%8A%D9%86%20OR%20%D8%A7%D9%84%D8%A8%D9%86%D9%88%D9%83%20%D8%A7%D9%84%D9%81%D9%84%D8%B3%D8%B7%D9%8A%D9%86%D9%8A%D8%A9&hl=ar&gl=EG&ceid=EG:ar',
     'Google News AR - Clearance & Salaries'),
    ('https://news.google.com/rss/search?q=%D8%A5%D8%B9%D9%85%D8%A7%D8%B1%20%D8%BA%D8%B2%D8%A9%20%D8%AA%D9%85%D9%88%D9%8A%D9%84%20OR%20%D9%85%D8%AC%D9%84%D8%B3%20%D8%A7%D9%84%D8%B3%D9%84%D8%A7%D9%85%20%D8%BA%D8%B2%D8%A9&hl=ar&gl=EG&ceid=EG:ar',
     'Google News AR - Gaza Reconstruction Finance'),
    ('https://news.google.com/rss/search?q=Palestinian%20Authority%20clearance%20revenue%20OR%20correspondent%20banking%20waiver%20OR%20PA%20salaries&hl=en&gl=US&ceid=US:en',
     'Google News - Palestinian Financial Access'),

    # Dec 28 2026 -- Calcalist, Israel's Hebrew financial daily. Its own feeds have been
    # dead since January 2026 (HTTP 404), so this is a free Google News search held to
    # its site and to public affairs, which leaves out shopping, cars and company news.
    (CALCALIST_SEARCH + '+when:7d&hl=iw&gl=IL&ceid=IL:iw', 'Calcalist'),
]


# ── THE NEWS WINDOW (Dec 28 2026) ───────────────────────────────────────────
# The page is about this week. Its date limit never worked: an XML element with no children
# counts as False, so the "or" lines below found no date in any story, and a story with no
# date is kept. Old stories (a March 2012 report was one) were counted and shown.
#
# False: the page still counts as before. Once, after a scan, window_check() counts the same
#        page with the limit on, and writes both sets of numbers to the log. The page does not
#        change.
# True:  the limit works. Google is asked for this week only, as the other trackers do, and
#        recency_gate.filter_recent leaves out what is old.
# Only dates are read. Summaries stay out, as before: Google's are HTML links, and short words
# such as "war" would match inside the addresses.
NEWS_WINDOW_LIVE = False
NEWS_WINDOW_CHECK_KEY = 'israel:news_window:check:v1'


def _parse_rss_articles(url, source_name, days=7, dated=None):
    """Fetch and parse RSS feed, returning articles within date window.

    dated: True reads the dates and holds the stories to the window. None follows
    NEWS_WINDOW_LIVE.

    v1.5.2 (May 29 2026 — cascaded from us_stability.py):
      - Chrome 130 + Client Hints fingerprint (defeats most bot detection)
      - Firefox UA fallback on 403 (defeats Chrome-specific blocks)
      - curl_cffi TLS impersonation on persistent 403 (defeats Cloudflare network layer)
      - {*} namespace wildcard XML parser (handles RSS 2.0, RSS 1.0/RDF, Atom uniformly)
    """
    articles = []
    dated = NEWS_WINDOW_LIVE if dated is None else dated
    if dated:
        url = _ER.fresh_url(url, days)
    headers = {
        'User-Agent': (
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) '
            'Chrome/130.0.0.0 Safari/537.36'
        ),
        'Accept': ('text/html,application/xhtml+xml,application/xml;q=0.9,'
                   'application/rss+xml;q=0.9,image/avif,image/webp,*/*;q=0.8'),
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate',
        'Cache-Control': 'max-age=0',
        'Sec-Ch-Ua': '"Chromium";v="130", "Google Chrome";v="130", "Not?A_Brand";v="99"',
        'Sec-Ch-Ua-Mobile': '?0',
        'Sec-Ch-Ua-Platform': '"Windows"',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Upgrade-Insecure-Requests': '1',
        'Referer': 'https://www.google.com/',
        'DNT': '1',
    }
    try:
        r = requests.get(url, timeout=10, headers=headers, allow_redirects=True)
        # Tier 2: Firefox UA on 403
        if r.status_code == 403:
            print(f"[RSS] {source_name}: HTTP 403 — retrying with Firefox UA")
            firefox_headers = {
                'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) '
                               'Gecko/20100101 Firefox/130.0'),
                'Accept': ('text/html,application/xhtml+xml,application/xml;q=0.9,'
                           'image/avif,image/webp,*/*;q=0.8'),
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'DNT': '1',
                'Upgrade-Insecure-Requests': '1',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Sec-Fetch-User': '?1',
                'Referer': 'https://duckduckgo.com/',
            }
            time.sleep(1.2)
            r = requests.get(url, timeout=10, headers=firefox_headers, allow_redirects=True)
        # Tier 3: curl_cffi TLS impersonation on persistent 403
        if r.status_code == 403 and CURL_CFFI_AVAILABLE:
            print(f"[RSS] {source_name}: HTTP 403 — retrying with curl_cffi TLS impersonation")
            try:
                time.sleep(0.8)
                cc_resp = curl_requests.get(url, impersonate='chrome',
                                            timeout=10, allow_redirects=True)
                if cc_resp.status_code == 200:
                    class _CCWrapper:
                        def __init__(self, cc):
                            self.status_code = cc.status_code
                            self.content = cc.content
                            self.text = cc.text
                    r = _CCWrapper(cc_resp)
                    print(f"[RSS] {source_name}: ✅ curl_cffi rescued (TLS impersonation)")
                else:
                    print(f"[RSS] {source_name}: curl_cffi also got HTTP {cc_resp.status_code}")
            except Exception as cc_err:
                print(f"[RSS] {source_name}: curl_cffi error {str(cc_err)[:100]}")
        if r.status_code != 200:
            return articles

        # {*} wildcard namespace parser — handles RSS 2.0, RSS 1.0/RDF, Atom uniformly
        root = ET.fromstring(r.content)
        all_items = (root.findall('.//{*}item') or
                     root.findall('.//{*}entry'))
        for item in all_items:
            title_el = item.find('{*}title')
            link_el  = item.find('{*}link')
            pub_el   = (item.find('{*}pubDate') or
                        item.find('{*}published') or
                        item.find('{*}updated'))
            desc_el  = (item.find('{*}description') or
                        item.find('{*}summary'))
            if title_el is None:
                continue
            if dated:
                pub_el = next((x for x in (item.find('{*}pubDate'), item.find('{*}published'),
                                           item.find('{*}updated')) if x is not None), None)
            pub_str = pub_el.text if (pub_el is not None and pub_el.text) else ''
            # Link handling — Atom <link href="..."/> vs RSS <link>...</link>
            link_text = ''
            if link_el is not None:
                link_text = (link_el.text or link_el.get('href') or '').strip()
            articles.append({
                'title': central_bank.english_outlet((title_el.text or '').strip()),
                'url': link_text,
                'published': pub_str,
                'source': source_name,
                'description': (desc_el.text or '')[:200] if (desc_el is not None and desc_el.text) else ''
            })
        if dated:
            articles, _window = filter_recent(articles, days)
        # Diagnostic (May 29 2026 — cascaded from us_stability.py): log success/empty
        # so we can verify which feeds are populating cleanly after hardening.
        if articles:
            print(f"[RSS] {source_name}: ✅ {len(articles)} items")
        else:
            # Only log "0 items" if we actually got a 200 — otherwise the HTTP error
            # already logged. all_items count tells us whether parse succeeded.
            try:
                if r.status_code == 200:
                    raw_count = len(all_items) if 'all_items' in locals() else 0
                    if raw_count == 0:
                        print(f"[RSS] {source_name}: ⚠️ 200 OK but 0 items parsed (check feed format)")
                    else:
                        print(f"[RSS] {source_name}: ⚠️ {raw_count} items parsed but all filtered out (date window)")
            except Exception:
                pass
    except Exception as e:
        print(f"[RSS] {source_name} error: {str(e)[:80]}")
    return articles


# ============================================================================
# PALESTINIAN FINANCIAL ACCESS — STATE BLOCK  (v2.3.0, Oct 3 2026)
# ----------------------------------------------------------------------------
# WHAT THIS IS, AND WHAT IT DELIBERATELY IS NOT.
#
# This block reports the STATE of Palestinian financial access: is the banking
# indemnity waiver in force, are clearance revenues moving, are salaries being
# paid, is reconstruction money flowing. Those are facts about the world, and
# they come from state sources -- PMA statements, Israeli finance ministry
# decisions, World Bank AHLC reporting, IMF Article IV.
#
# WE DO NOT HAVE THOSE SOURCES WIRED YET. So this block does NOT assert them.
# Every verified-state field reports sensed=False and names the source that
# would settle it. That is the honest position and it is the whole point:
#
#   A keyword count measures how much JOURNALISM exists about salary delays.
#   It tracks news cycles, not salaries. A sensor built on article counts
#   would rise when a think tank publishes and fall over Christmas, and it
#   would be reporting the press, not the Palestinian economy.
#
# What this block DOES do is surface EVIDENCE: reporting in EN/HE/AR that
# touches each mechanism, lane-separated, for an analyst to verify. Sensors
# below, analyst above. The reader completes the inference.
#
# THEREFORE: NO SCORE. Not a 0-100, not a weighted index, not a rollup. A
# score here would be prediction smuggled in as plumbing.
#
# LANE SEPARATION IS LOAD-BEARING. A and B fail differently: correspondent
# banking failure is PLUMBING -- it freezes trade finance and remittances even
# if the PA is solvent. Clearance withholding is a POLITICAL ACT that hits
# payroll directly. Collapsing them yields one blurred number that cannot tell
# a banking crisis from a coercion decision.
#
# C1 (security-force payroll) is separated from C on purpose. It is the lane
# where fiscal stress converts most directly into a policing vacuum, and the
# conversion is not about headcount. A force nominally at strength whose
# members work second jobs to eat is a force at a fraction of its capability,
# and no roster will show it. Averaging that into "PA payroll" alongside
# municipal services would hide the one number that changes the ground.
# ============================================================================

FINANCIAL_ACCESS_LANES = {
    'A_correspondent_banking': {
        'label': 'Correspondent banking',
        'mechanism': ('Israeli bank indemnity waiver; shekel clearing for '
                      'Palestinian banks'),
        'actors': 'Israeli finance ministry, Israeli banks, PMA, US Treasury',
        'failure_mode': ('Shekel clearing stops -> cash economy, trade finance '
                         'and remittance rails freeze even if the PA is solvent'),
        'kw_en': [
            'correspondent banking', 'indemnity waiver', 'bank indemnity',
            'shekel clearing', 'clearing services', 'palestinian banks',
            'palestine monetary authority', 'de-risking', 'banking channel',
        ],
        'kw_he': [
            'כתב שיפוי', 'שירותי סליקה', 'בנקים פלסטיניים', 'סליקת שקלים',
            'הקשר הבנקאי',
        ],
        'kw_ar': [
            'المراسلة المصرفية', 'البنوك الفلسطينية', 'سلطة النقد الفلسطينية',
            'المقاصة المصرفية', 'خطاب الضمان',
        ],
        'state_fields': {
            'waiver_in_force': 'Israeli finance ministry decision / Knesset record',
            'waiver_expiry': 'Israeli finance ministry decision text',
            'clearing_operational': 'PMA statement; Israeli banking supervision',
        },
    },
    'B_clearance_revenue': {
        'label': 'Clearance revenue',
        'mechanism': 'Israel collects and transfers PA customs/VAT (Paris Protocol)',
        'actors': 'Israeli cabinet, PA finance ministry, donors',
        'failure_mode': 'Withholding -> payroll gap -> service failure',
        'kw_en': [
            'clearance revenue', 'clearance funds', 'tax revenues withheld',
            'withholding revenues', 'customs revenue', 'paris protocol',
            'palestinian authority revenue', 'revenue transfer',
        ],
        'kw_he': [
            'כספי המסים', 'כספי הסליקה', 'הקפאת כספי המסים',
            'העברת כספי המסים', 'קיזוז כספי',
        ],
        'kw_ar': [
            'أموال المقاصة', 'عائدات الضرائب', 'حجز أموال المقاصة',
            'اقتطاع أموال المقاصة', 'بروتوكول باريس',
        ],
        'state_fields': {
            'transfer_status': 'PA finance ministry monthly statement',
            'amount_withheld': 'PA finance ministry / World Bank AHLC report',
            'months_in_arrears': 'PA finance ministry statement',
        },
    },
    'C_pa_payroll': {
        'label': 'PA payroll & services',
        'mechanism': 'Civil service salaries; municipal services',
        'actors': 'PA, unions, municipalities',
        'failure_mode': 'Partial or deferred salaries -> service degradation',
        'kw_en': [
            'pa salaries', 'palestinian authority salaries', 'partial salaries',
            'civil servants salaries', 'public sector salaries', 'salary arrears',
            'unpaid salaries', 'percentage of salaries',
        ],
        'kw_he': [
            'משכורות הרשות', 'שכר עובדי הרשות', 'תשלום משכורות חלקי',
        ],
        'kw_ar': [
            'رواتب الموظفين', 'رواتب السلطة', 'أزمة الرواتب',
            'صرف الرواتب', 'رواتب جزئية',
        ],
        'state_fields': {
            'salary_payment_ratio': 'PA finance ministry monthly payroll announcement',
            'months_since_full_salary': 'PA finance ministry announcements (derived)',
        },
    },
    'C1_security_force_payroll': {
        'label': 'Security-force payroll',
        'mechanism': 'Pay for PA security forces and police, specifically',
        'actors': 'PA security forces, PA interior ministry, donor security assistance',
        'failure_mode': (
            'Pay failure -> second jobs, reduced presence, selective enforcement '
            '-> POLICING VACUUM. The force remains on the roster at full strength '
            'while delivering a fraction of its function, which no headcount '
            'reports. Compare the LAF at $200-300/month: nominally intact, '
            'functionally present two or three days a week.'),
        'kw_en': [
            'security forces salaries', 'security forces pay',
            'palestinian security forces salaries', 'police salaries',
            'security personnel salaries', 'security services payroll',
        ],
        'kw_he': [
            'משכורות כוחות הביטחון', 'שכר כוחות הביטחון הפלסטיניים',
        ],
        'kw_ar': [
            'رواتب الأجهزة الأمنية', 'رواتب الأمن الفلسطيني',
            'الأجهزة الأمنية الفلسطينية رواتب', 'رواتب الشرطة',
        ],
        'state_fields': {
            'security_payroll_status': 'PA interior ministry / donor security assistance reporting',
            'reported_attendance_effect': 'ANALYST-VERIFIED ONLY — no automated source',
        },
    },
    'D_reconstruction_finance': {
        'label': 'Gaza reconstruction finance',
        'mechanism': 'Board of Peace disbursement, conditionality, aid-payment rails',
        'actors': 'Board of Peace, donors, Hamas, Israel, Egypt, Qatar',
        'failure_mode': ('Conditionality deadlock -> reconstruction stall tied to '
                         'the disarmament question'),
        'kw_en': [
            'gaza reconstruction', 'board of peace', 'reconstruction funding',
            'reconstruction disbursement', 'donor conference gaza',
            'reconstruction conditionality', 'rebuilding gaza funds',
        ],
        'kw_he': [
            'שיקום עזה', 'מועצת השלום', 'מימון שיקום',
        ],
        'kw_ar': [
            'إعمار غزة', 'إعادة الإعمار', 'مجلس السلام', 'تمويل الإعمار',
            'مؤتمر المانحين',
        ],
        # Rachel's call, Oct 3 2026: lane D launches RHETORIC/EVIDENCE ONLY.
        # Board of Peace disbursement data is not public enough to sense, and
        # reporting zero disbursement would assert a fact we have not got.
        # Unknown and zero are different claims.
        'state_fields': {
            'disbursement_status': 'NOT SENSED — no public BoP disbursement feed wired',
        },
        'state_note': ('Lane D is evidence-only at launch by decision, not by '
                       'oversight. Board of Peace disbursement is not publicly '
                       'sensed; this lane reports what is being SAID about '
                       'reconstruction finance, and asserts nothing about what '
                       'has been PAID.'),
    },
}

# Cross-lane. These actors frequently move FIRST, because they are the ones who
# decide -- a US Treasury posture shift or an IMF Article IV finding lands
# before the consequence shows up in Ramallah.
FINANCIAL_ACCESS_STAKEHOLDERS = {
    'label': 'International stakeholder voice',
    'kw_en': [
        'us treasury', 'treasury department', 'ofac', 'imf', 'article iv',
        'world bank', 'ahlc', 'ad hoc liaison committee', 'eu funding palestinian',
        'donor funding palestinian', 'un ocha funding',
    ],
    'kw_he': ['האוצר האמריקאי', 'קרן המטבע הבינלאומית', 'הבנק העולמי'],
    'kw_ar': ['وزارة الخزانة الأمريكية', 'صندوق النقد الدولي', 'البنك الدولي',
              'لجنة الارتباط'],
}


def _fin_access_lane_hits(articles, lane):
    """Evidence matching for one lane. Returns (matched_articles, per-language counts).

    Matching is case-folded for Latin script and left alone for Hebrew and
    Arabic, which have no case. A hit is EVIDENCE that the mechanism is being
    discussed -- never evidence of the mechanism's state.
    """
    matched = []
    counts = {'en': 0, 'he': 0, 'ar': 0}
    for a in articles:
        blob = ((a.get('title') or '') + ' ' + (a.get('description') or ''))
        low = blob.lower()
        hit_lang = None
        if any(kw in low for kw in lane.get('kw_en', [])):
            hit_lang = 'en'
        elif any(kw in blob for kw in lane.get('kw_he', [])):
            hit_lang = 'he'
        elif any(kw in blob for kw in lane.get('kw_ar', [])):
            hit_lang = 'ar'
        if hit_lang:
            counts[hit_lang] += 1
            matched.append(a)
    return matched, counts


def scan_financial_access(all_articles):
    """Palestinian financial access STATE block. Informational. No score.

    Consumes the article corpus scan_israel_conflict already fetched, so this
    costs no extra network calls.

    Returns a block whose verified-state fields are honestly unsensed and whose
    evidence is lane-separated. Steps 3-5 of the build (rhetoric actor,
    compound interpreter, canonical emission) reference the field names set
    here, so they are the contract.
    """
    articles = all_articles or []
    lanes_out = {}
    total_evidence = 0
    langs_seen = {'en': 0, 'he': 0, 'ar': 0}

    for key, lane in FINANCIAL_ACCESS_LANES.items():
        matched, counts = _fin_access_lane_hits(articles, lane)
        total_evidence += len(matched)
        for k in langs_seen:
            langs_seen[k] += counts[k]

        if matched:
            reading = (
                '%d item(s) in this scan window reference this mechanism '
                '(EN %d / HE %d / AR %d). This is CO-OCCURRENCE in reporting. '
                'It is consistent with the mechanism being in play and asserts '
                'nothing about its state -- the verified-state fields below '
                'remain unsensed.'
                % (len(matched), counts['en'], counts['he'], counts['ar']))
        else:
            reading = (
                'No reporting matched this lane in the scan window. This is an '
                'ABSENCE OF OBSERVATION, not an observation of absence. It is '
                'not evidence that the mechanism is functioning.')

        lanes_out[key] = {
            'label':         lane['label'],
            'mechanism':     lane['mechanism'],
            'actors':        lane['actors'],
            'failure_mode':  lane['failure_mode'],
            'verified_state': {
                field: {'value': None, 'sensed': False, 'source_needed': src}
                for field, src in lane['state_fields'].items()
            },
            'evidence_count':     len(matched),
            'evidence_by_language': counts,
            'evidence_articles':  matched[:4],
            'reading':            reading,
        }
        if lane.get('state_note'):
            lanes_out[key]['state_note'] = lane['state_note']

    sh_matched, sh_counts = _fin_access_lane_hits(
        articles, FINANCIAL_ACCESS_STAKEHOLDERS)

    # Honest completeness: how much of what this block WANTS to know it
    # actually knows. Right now: none of it, and it says so.
    total_fields = sum(len(l['state_fields']) for l in FINANCIAL_ACCESS_LANES.values())

    return {
        'block_version': '1.0.0',
        'state': 'evidence_only',
        'scored': False,
        'doctrine_note': (
            'This block carries STATE and EVIDENCE, and produces no score. '
            'Verified-state fields come from state sources and are currently '
            'unsensed; evidence counts come from reporting and measure how '
            'much is being WRITTEN about a mechanism, never how that mechanism '
            'is behaving. Treating the second as the first would produce a '
            'number that rises when a think tank publishes.'),
        'lanes': lanes_out,
        'stakeholder_voice': {
            'label': FINANCIAL_ACCESS_STAKEHOLDERS['label'],
            'why_it_matters': (
                'These actors decide rather than react, so their posture often '
                'moves before the consequence is visible on the ground.'),
            'evidence_count': len(sh_matched),
            'evidence_by_language': sh_counts,
            'evidence_articles': sh_matched[:4],
        },
        'evidence_total': total_evidence,
        'evidence_by_language': langs_seen,
        'data_completeness': {
            'verified_state_fields_total': total_fields,
            'verified_state_fields_sensed': 0,
            'pct_sensed': 0,
            'note': ('No verified state source is wired yet. Every state field '
                     'reports sensed=False and names what would settle it. '
                     'Articles are evidence for an analyst to verify, not a '
                     'substitute for the fact.'),
            'next_sources': [
                'PMA (Palestine Monetary Authority) statements',
                'Israeli finance ministry waiver decisions',
                'PA finance ministry monthly payroll announcements',
                'World Bank AHLC reports',
                'IMF Article IV',
            ],
        },
        'language_coverage_warning': (
            None if (langs_seen['he'] or langs_seen['ar']) else
            'No Hebrew or Arabic evidence matched in this window. If this '
            'persists across scans, check the HE/AR feeds in feed_health '
            'before reading it as quiet -- inert keywords look exactly like '
            'a calm week.'),
    }


# The Telegram messages of the last scan, by hours. window_check() reads them again instead of
# asking Telegram a second time, and then lets them go.
_TELEGRAM_HELD = {}


def _telegram(hours, held=False):
    if held:
        return _TELEGRAM_HELD.get(hours) or []
    messages = fetch_telegram_signals(hours_back=hours, include_extended=True)
    if not NEWS_WINDOW_LIVE:
        _TELEGRAM_HELD[hours] = messages
    return messages


def scan_israel_conflict(days=7, check=False):
    """
    Scan RSS feeds + Telegram for conflict, coalition, and hostage indicators.
    Returns scored conflict data + article list.
    check=True: the same count with the news window on. It stores nothing.
    """
    dated = True if check else None
    print("[Israel Conflict] Starting scan...")
    all_articles = []

    for url, name in RSS_SOURCES:
        fetched = _parse_rss_articles(url, name, days=days, dated=dated)
        all_articles.extend(fetched)
        print(f"[Israel Conflict] {name}: {len(fetched)} articles")

    if TELEGRAM_AVAILABLE:
        try:
            telegram_msgs = _telegram(days * 24, held=check)
            if telegram_msgs:
                for msg in telegram_msgs:
                    all_articles.append({
                        'title': msg.get('title', '')[:200],
                        'url': msg.get('url', ''),
                        'published': msg.get('published', ''),
                        'source': msg.get('source', 'Telegram'),
                        'description': msg.get('title', '')[:200]
                    })
                print(f"[Israel Conflict] Telegram: {len(telegram_msgs)} messages")
        except Exception as e:
            print(f"[Israel Conflict] Telegram error: {str(e)[:100]}")

    # Deduplicate by title
    seen = set()
    unique = []
    for a in all_articles:
        key = a['title'].strip().lower()[:80]
        if key not in seen:
            seen.add(key)
            unique.append(a)
    all_articles = unique

    # Score each article
    war_hits       = 0
    coalition_hits = 0
    hostage_hits   = 0
    bennett_hits   = 0   # v2.1.0 — now counts ALL opposition mentions, not just Bennett
    elections_hits = 0   # v2.1.0 — early-elections proximity signals
    high_severity  = 0

    war_articles       = []
    coalition_articles = []
    hostage_articles   = []
    bennett_articles   = []   # v2.1.0 — opposition articles (Bennett, Lapid, Eisenkot, Gantz, Together, etc.)
    elections_articles = []   # v2.1.0 — articles specifically mentioning early elections / dissolution / etc.

    # v2.2.0 -- derive the year-bearing keywords once per scan, not at import
    _elections_kw = elections_proximity_keywords()

    for a in all_articles:
        t = a['title'].lower()
        d = a.get('description', '').lower()
        combined = t + ' ' + d

        # v2.1.0 — Use named keyword sets (was: error-prone slice indexing)
        is_war        = any(kw.lower() in combined for kw in WAR_KW_WAR)
        is_hostage    = any(kw.lower() in combined for kw in WAR_KW_HOSTAGE)
        is_coalition  = any(kw.lower() in combined for kw in WAR_KW_COALITION)
        is_opposition = any(kw.lower() in combined for kw in OPPOSITION_KW)
        is_elections  = any(kw.lower() in combined for kw in _elections_kw)
        is_severe     = any(kw in combined for kw in SEVERITY_HIGH)

        if is_war:
            war_hits += 1
            war_articles.append(a)
        if is_coalition:
            coalition_hits += 1
            coalition_articles.append(a)
        if is_hostage:
            hostage_hits += 1
            hostage_articles.append(a)
        if is_opposition:
            bennett_hits += 1
            bennett_articles.append(a)
        if is_elections:
            elections_hits += 1
            elections_articles.append(a)
        if is_severe:
            high_severity += 1

    # Conflict intensity score 0-100
    conflict_score = min(100,
        war_hits * 4 +
        high_severity * 3 +
        coalition_hits * 2 +
        hostage_hits * 1
    )

    # Coalition fragility score 0-100
    # v2.1.0 — Now factors in ALL opposition mentions (was: only Bennett's narrow set)
    coalition_score = min(100, coalition_hits * 8 + bennett_hits * 3 + elections_hits * 5)

    # v2.1.0 — Elections proximity score 0-100 (separate from coalition fragility)
    # Powers the new Elections Vector — reflects how imminent / publicly debated
    # an early dissolution actually is. Different from coalition fragility because
    # a coalition can be fragile WITHOUT election triggers firing yet.
    # v2.2.0 -- was hits * 10, which pinned at 100 from ten articles, so a
    # dissolution crisis and a chatty news week read identically. This curve
    # rises fast at the low end and never quite saturates:
    #   1 hit -> 8 | 5 -> 34 | 10 -> 57 | 20 -> 81 | 40 -> 96
    elections_proximity_score = int(round(100 * (1 - (0.92 ** elections_hits))))

    # Dec 28 2026 -- the Gaza ceasefire is no longer read from these headlines, where any old
    # "deal" kept it on. gaza_ceasefire.py answers it.

    print(f"[Israel Conflict] War:{war_hits} | Coalition:{coalition_hits} | Hostage:{hostage_hits} | Opposition:{bennett_hits} | Elections:{elections_hits}")
    print(f"[Israel Conflict] Conflict: {conflict_score}/100 | Coalition fragility: {coalition_score}/100 | Elections proximity: {elections_proximity_score}/100")

    # Slice 1: electoral cycle stage + decision freeze. Informational; the
    # rhetoric layer does the coupling.
    try:
        election_cycle = _detect_election_state(all_articles, save=not check)
        print(f"[Israel Conflict] Election cycle: {election_cycle['state']} "
              f"({election_cycle['days_in_state']}d) freeze={election_cycle['decision_freeze']} "
              f"overrun={election_cycle['overrun']}")
    except Exception as _e:
        print(f"[Israel Conflict] Election state detect failed: {str(_e)[:120]}")
        election_cycle = {'state': 'unknown', 'decision_freeze': False,
                          'note': 'detection failed', 'days_in_state': 0}

    # v2.3.0 -- Palestinian financial access state block. Reuses the corpus
    # already fetched above, so it costs no extra network calls.
    try:
        financial_access = scan_financial_access(all_articles)
        print('[Israel Conflict] Financial access: %d evidence items '
              '(EN %d / HE %d / AR %d), 0%% verified state sensed'
              % (financial_access['evidence_total'],
                 financial_access['evidence_by_language']['en'],
                 financial_access['evidence_by_language']['he'],
                 financial_access['evidence_by_language']['ar']))
    except Exception as _e:
        print('[Israel Conflict] Financial access block failed: %s' % str(_e)[:120])
        financial_access = {
            'state': 'could_not_assess', 'scored': False,
            'error': str(_e)[:160],
            'doctrine_note': ('Block failed to build. This is NOT a reading of '
                              'zero financial stress -- it is no reading at all.')}

    return {
        'election_cycle': election_cycle,
        'financial_access': financial_access,
        'conflict_score': conflict_score,
        'coalition_score': coalition_score,
        'elections_proximity_score': elections_proximity_score,
        'war_article_count': war_hits,
        'coalition_article_count': coalition_hits,
        'hostage_article_count': hostage_hits,
        'bennett_mentions': bennett_hits,         # legacy field name kept for backward compat
        'opposition_mentions': bennett_hits,      # v2.1.0 — preferred new name
        'elections_mentions': elections_hits,     # v2.1.0
        'high_severity_count': high_severity,
        'news_story_count': sum(1 for a in all_articles if 't.me/' not in str(a.get('url'))),
        'articles': {
            'war': war_articles[:10],
            'coalition': coalition_articles[:8],
            'hostage': hostage_articles[:8],
            'bennett': bennett_articles[:8],      # legacy bucket (now contains all opposition)
            'opposition': bennett_articles[:8],   # v2.1.0 — preferred new bucket name
            'elections': elections_articles[:6],  # v2.1.0
        },
        'all_articles': all_articles[:40]
    }

# ============================================================================
# ELECTION CYCLE STATE MACHINE + DECISION FREEZE  (Slice 1, Aug 2026)
# ----------------------------------------------------------------------------
# WHY THIS EXISTS, and it is not really about elections:
#
# While Israel is between a dissolution and a formed government, large
# externally-facing decisions -- a Lebanon peace framework, a Gaza withdrawal
# sequence, a West Bank status change -- do not get made. Not because anyone
# refuses, but because there is no government positioned to make them.
#
# That matters because the Lebanon framework gate ladder will report
# "stalled at clearance" in BOTH worlds, and they are opposite findings:
#
#   stalled because Hizballah will not disarm      -> the framework is FAILING
#   stalled because Israel structurally cannot act -> the framework is PARKED
#
# Without a freeze state the platform reads those identically and would call a
# dying process when it is a waiting one. Same trap for the Gaza roadmap.
#
# THE FREEZE ALSO HAS AN EXPECTED DURATION, which makes OVERRUN a signal in its
# own right. Formation running past its envelope is not a pause any more; it is
# a different condition, and it is observable without predicting an outcome.
#
# THIS MODULE IS INFORMATIONAL ONLY. It reports which stage the cycle is in and
# how long it has been there. It does NOT forecast a winner, model coalition
# arithmetic, or attribute policy positions to parties -- that is the rhetoric
# layer's job, and polling-to-seats projection is modelling, not observation.

ELECTION_STATES = ['stable', 'coalition_crisis', 'dissolution',
                   'campaign', 'voted', 'formation', 'formed']

# Approximate envelopes in days. These are TUNABLE and deliberately generous.
# Israeli formation: the President tasks a candidate with 28 days, extendable by
# 14 (42 max); on failure another candidate may receive 28; then the Knesset has
# a further window to nominate. Realistic total therefore runs well past 42 days
# and has historically failed outright into repeat elections. Campaign length is
# set by the dissolution law and typically runs about three months.
# Treat these as ORDERS OF MAGNITUDE for overrun detection, not legal advice.
STATE_ENVELOPE_DAYS = {
    'stable':           None,     # no envelope — this is the resting state
    'coalition_crisis': 60,
    'dissolution':      14,
    'campaign':         95,
    'voted':            10,       # election to presidential consultations
    'formation':        45,       # first mandate incl. extension
    'formed':           None,
}
FORMATION_HARD_OVERRUN_DAYS = 100   # past this, repeat elections become live

# States in which large external decisions do not get made.
FREEZE_STATES = {'dissolution', 'campaign', 'voted', 'formation'}
PARTIAL_FREEZE_STATES = {'coalition_crisis'}

ELECTION_STATE_TRIGGERS = {
    # v2.4.0 -- 'formed' now requires the swearing-in / confidence vote itself.
    # 'new israeli government' and 'coalition deal reached' were removed: both
    # appear in SPECULATIVE coverage ("a new Israeli government could...") and
    # would end the freeze weeks early. A signed coalition agreement precedes
    # the Knesset vote, so it is formation, not formed.
    'formed': [
        'new government sworn in', 'government sworn in', 'cabinet sworn in',
        'government was sworn in', 'won a confidence vote', 'wins confidence vote',
        'knesset approved the new government', 'knesset approves new government',
        'ממשלה חדשה הושבעה', 'הממשלה הושבעה', 'הכנסת אישרה את הממשלה',
        'أدت الحكومة الإسرائيلية الجديدة اليمين',
    ],
    'formation': [
        'coalition agreement signed', 'coalition deal reached', 'coalition deal signed',
        'tasked with forming', 'mandate to form a government', 'coalition talks',
        'coalition negotiations', 'president tasks', 'forming a government',
        'mandate extended', 'coalition talks stall', 'unable to form',
        'הרכבת הממשלה', 'מו"מ קואליציוני', 'הטיל את מלאכת ההרכבה',
    ],
    'voted': [
        'israelis vote', 'polls close israel', 'election results israel',
        'exit polls israel', 'votes counted israel', 'israel election result',
        'תוצאות הבחירות', 'מדגמים',
    ],
    'campaign': [
        'election campaign israel', 'campaigning ahead of', 'election date set',
        'israel goes to elections', 'election slate', 'party list submitted',
        'ahead of the election', 'candidate list',
        'מערכת בחירות', 'רשימות המפלגות',
    ],
    'dissolution': [
        'knesset dissolved', 'dissolve knesset', 'knesset dissolution bill',
        'dissolution bill passes', 'knesset votes to dissolve',
        'הכנסת התפזרה', 'פיזור הכנסת',
    ],
    # v2.5.0 (Dec 23 2026) -- bare 'no confidence' / 'הצבעת אי אמון' removed.
    # Israeli oppositions file no-confidence motions almost weekly and they
    # usually fail by twenty votes (Dec 21 2026: 40 and 41 of 61 needed). A
    # FILED motion is routine; a partner LEAVING, a motion PASSING, or a budget
    # FAILING is a crisis. The coalition-durability lane on the rhetoric page
    # reads the routine motions as one pattern among several.
    'coalition_crisis': [
        'coalition crisis', 'coalition collapse', 'coalition collapses',
        'threatens to leave the coalition', 'quits the coalition', 'leaves the coalition',
        'bolts the coalition', 'pulls out of the coalition', 'coalition loses',
        'no-confidence motion passes', 'loses no-confidence', 'loses a no-confidence',
        'budget vote fails', 'haredi draft crisis', 'likud rebellion',
        'משבר קואליציוני', 'פרישה מהקואליציה', 'עוזבת את הקואליציה', 'פורשת מהקואליציה',
    ],
}

ELECTION_STATE_KEY = 'israel:election_cycle:state'

# ── v2.4.0 (Oct 28 2026) TRANSITION RULES ───────────────────────────────────
# The cycle runs FORWARD. v2.3 let any detected stage overwrite the stored one,
# so a single scan in which formation coverage happened to say "coalition
# crisis" dropped the machine back a stage and reset the day counter. These are
# the only backward moves the real cycle makes:
#   formation -> dissolution / campaign   (formation failed: repeat election)
#   formed    -> coalition_crisis / dissolution   (the new government wobbles)
BACKWARD_TRANSITIONS_ALLOWED = {
    ('formation', 'dissolution'), ('formation', 'campaign'),
    ('formed', 'coalition_crisis'), ('formed', 'dissolution'),
}
# 'formed' ends the freeze, and a backward move rewrites the cycle, so both need
# corroboration: one stray headline must not do either.
FORMED_MIN_HITS = 2
BACKWARD_MIN_HITS = 2
# A brand-new government is not "in crisis" because a profile piece says the
# word. Regression out of 'formed' waits at least this long.
MIN_DAYS_FORMED_BEFORE_REGRESSION = 14
# v2.5.1 (Dec 24 2026) -- WHAT IT TAKES TO SAY A SITTING GOVERNMENT HAS FALLEN.
# On day 14 the wait above ran out, and two stories that mentioned in passing
# how the last Knesset was dissolved moved the page from 'formed' to
# 'dissolution', then to 'formation' day 0. The decision freeze came back on
# with a government in office. Background sentences stay in the news for
# months, so more waiting does not fix it. Once a government has been sworn in,
# leaving 'formed' (or 'coalition_crisis') needs HEADLINES that say so from at
# least this many different outlets, and the next stage can only be a crisis or
# a dissolution: a campaign, a vote or coalition talks come after those.
GOVERNMENT_FALL_MIN_OUTLETS = 3


# Dec 28 2026 -- talk of a dissolution is not one. A bill is filed almost every week, and
# background headlines name the last dissolution for months.
_DISSOLUTION_TALK = re.compile(
    r"\?|n't\b|\b(?:could|may|might|would|should|if|unless|threat\w*|calls?|urges?|vows?|seeks?|wants?|plans?|tries|bid|"
    r"files?|filed|submits?|submitted|tables?|tabled|preliminary|first reading|fails?|failed|rejects?|rejected|withdraws?|withdrawn|"
    r"delays?|delayed|postpon\w+|avoids?|averts?|last|previous|former|since|months? (?:ago|after)|202[0-5])\b"
    r"|\u05d8\u05e8\u05d5\u05de\u05d9\u05ea|\u05e0\u05e4\u05dc\u05d4|\u05e0\u05d3\u05d7|\u05d0\u05d9\u05d5\u05dd|\u05de\u05d0\u05d9\u05d9\u05dd|\u05ea\u05d2\u05d9\u05e9|\u05d4\u05d2\u05d9\u05e9", re.I)


def _headline_outlets(articles, state):
    """How many different outlets carry this stage's words in the HEADLINE.

    Dec 28 2026: two counts, and the lower one holds. The first counts feeds, where one paper
    in three searches is three. The second counts the papers that the headlines name."""
    trigs = [t.lower() for t in ELECTION_STATE_TRIGGERS.get(state, [])]
    outlets, papers = set(), set()
    for a in (articles or []):
        head = _ER.headline_of(a)
        if not any(t in head.lower() for t in trigs) or (state == 'dissolution' and _DISSOLUTION_TALK.search(head)):
            continue
        papers.add(_ER.outlet_of(a))
        host = re.sub(r'^www\.', '', (urlparse(a.get('url') or a.get('link') or '').netloc or '').lower())
        src = a.get('source')
        name = str((src.get('name') if isinstance(src, dict) else src) or '').strip().lower()
        # Aggregator links all share one host, so the outlet's name counts there.
        if name and (not host or host.endswith('google.com') or host.endswith('reddit.com')
                     or host in ('t.me', 'bsky.app')):
            host = name
        if host:
            outlets.add(host)
    return min(len(outlets), len(papers))
# v2.4.3 (Oct 28 2026) -- RETROSPECTIVE DISSOLUTION. Post-election coverage is
# full of "the Knesset dissolved in June, triggering this vote" and every Hebrew
# explainer says פיזור הכנסת. Two such articles were enough to drag the machine
# from 'formation' to 'dissolution' ONE DAY after the vote, which switched the
# formation detector off and silently removed the formation signal from the
# ME BLUF and GPI. A newly elected Knesset cannot dissolve before it is sworn in
# (~2 weeks), and the fastest real collapse (May 2019) came ~7 weeks after the
# vote, after a full mandate period failed. So a repeat-election move out of
# voted/formation is refused inside this window, whatever the keywords say.
MIN_DAYS_AFTER_ELECTION_BEFORE_DISSOLUTION = 28

# ── POST-FORMATION OFF-RAMP (Rachel, Oct 28 2026) ───────────────────────────
# After a government is sworn in, the page does not snap straight back to
# "normal". Three phases, all derived from formed_at, none hardcoded to a date:
#   headline   days 0-30   : "new government" leads the page
#   alignment  days 31-100 : is the government doing what it said it would?
#   normal     day 100+    : ordinary leadership cards
NEW_GOVT_HEADLINE_DAYS = 30
ALIGNMENT_WINDOW_DAYS = 100


def _post_formation_phase(days_since_formed):
    if days_since_formed is None:
        return None
    if days_since_formed <= NEW_GOVT_HEADLINE_DAYS:
        return 'headline'
    if days_since_formed <= ALIGNMENT_WINDOW_DAYS:
        return 'alignment'
    return 'normal'


def _transition_allowed(prior_state, new_state, hits, prior_days_in_state,
                        days_since_election=None):
    """Return (allowed, reason). Pure function so it can be tested offline."""
    if not prior_state or prior_state == new_state:
        return True, 'no prior state'
    order = ELECTION_STATES
    if new_state not in order or prior_state not in order:
        return False, 'unknown state'
    n = hits.get(new_state, 0)
    if new_state == 'formed':
        if prior_state not in ('voted', 'formation'):
            return False, 'formed only reachable from voted/formation'
        if n < FORMED_MIN_HITS:
            return False, 'formed needs %d corroborating items, saw %d' % (FORMED_MIN_HITS, n)
        return True, 'formed corroborated'
    if order.index(new_state) > order.index(prior_state):
        return True, 'forward'
    if (prior_state, new_state) in BACKWARD_TRANSITIONS_ALLOWED:
        if (prior_state in ('voted', 'formation') and new_state in ('dissolution', 'campaign')
                and days_since_election is not None
                and days_since_election < MIN_DAYS_AFTER_ELECTION_BEFORE_DISSOLUTION):
            return False, ('repeat-election move refused %dd after the vote (minimum %dd): '
                           'dissolution coverage this early is retrospective'
                           % (days_since_election, MIN_DAYS_AFTER_ELECTION_BEFORE_DISSOLUTION))
        if n < BACKWARD_MIN_HITS:
            return False, 'backward move needs %d items, saw %d' % (BACKWARD_MIN_HITS, n)
        if prior_state == 'formed' and prior_days_in_state < MIN_DAYS_FORMED_BEFORE_REGRESSION:
            return False, 'government too new to regress (%dd)' % prior_days_in_state
        return True, 'allowed backward move'
    return False, 'backward move not permitted (%s -> %s)' % (prior_state, new_state)


def _detect_election_state(articles, save=True):
    """Which stage of the electoral cycle, and how long has it been there?

    State is detected from published reporting, then PERSISTED -- because an
    election cycle is a state you remain in, not an event that recurs daily.
    A quiet news week during coalition talks does not mean formation ended.
    save=False works out the answer and stores nothing.
    """
    def _blob(a):
        return ((a.get('title') or '') + ' ' + (a.get('description') or '')).lower()

    hits = {}
    for state, trigs in ELECTION_STATE_TRIGGERS.items():
        n = sum(1 for a in (articles or []) if any(t.lower() in _blob(a) for t in trigs))
        if n:
            hits[state] = n

    # Latest stage wins. The cycle only runs forwards, so if both 'campaign' and
    # 'formation' appear, formation is the live stage and campaign is retrospect.
    detected = None
    for state in reversed(ELECTION_STATES):
        if state in hits and state != 'stable':
            detected = state
            break

    prior = _redis_get(ELECTION_STATE_KEY) or {}
    prior_state = prior.get('state')
    prior_since = prior.get('since')

    now = datetime.now(timezone.utc)

    # PERSISTENCE, and the reason for it: absence of election reporting is not
    # evidence the cycle ended. Only a NEW detected stage advances the machine.
    #
    # v2.4.0 -- and only an ALLOWED one. Candidates are tried latest-first; the
    # first that passes _transition_allowed() wins. So a lone 'sworn in'
    # headline that fails corroboration does not hide genuine formation
    # coverage underneath it.
    # ONE-TIME REPAIR (v2.4.0). The v2.3 'formed' triggers fired on speculative
    # coverage, so a stored 'formed' WITHOUT a formed_at field (v2.3 never wrote
    # one) is untrustworthy. If the configured election is recent, treat it as
    # a false positive and re-anchor at 'voted'. Self-retiring: every state
    # written by v2.4 carries formed_at when it is genuinely 'formed'.
    try:
        _ed = datetime.fromisoformat(ELECTION_RESULTS['election_date']).replace(tzinfo=timezone.utc)
        if (prior_state == 'formed' and not prior.get('formed_at')
                and timedelta(0) <= (now - _ed) <= timedelta(days=60)):
            print('[Israel Election] Discarding v2.3 formed state without formed_at '
                  '(likely speculative-coverage false positive); re-anchoring to voted.')
            prior_state, prior_since = 'voted', _ed.isoformat()
            prior = dict(prior, state='voted', since=prior_since)
    except Exception:
        pass

    # v2.4.3 -- days since the configured election, for the dissolution guard.
    try:
        _ed2 = datetime.fromisoformat(ELECTION_RESULTS['election_date']).replace(tzinfo=timezone.utc)
        days_since_election = (now - _ed2).days if now >= _ed2 else None
    except Exception:
        _ed2, days_since_election = None, None

    # v2.4.3 REPAIR -- undo a repeat-election move that the guard above would now
    # refuse (the Oct 28 false 'dissolution'). Restores the state the machine was
    # in before the bad move, with its ORIGINAL start date, and drops the bad
    # history entry. Self-retiring: it only fires inside the guard window, on a
    # move that came out of voted/formation for THIS election.
    try:
        _hist = list(prior.get('history') or [])
        if (prior_state in ('dissolution', 'campaign') and _hist
                and days_since_election is not None
                and days_since_election < MIN_DAYS_AFTER_ELECTION_BEFORE_DISSOLUTION
                and _hist[-1].get('to') == prior_state
                and _hist[-1].get('from') in ('voted', 'formation')
                and _ed2 is not None
                and datetime.fromisoformat(_hist[-1]['at']) >= _ed2):
            _bad = _hist.pop()
            _restore = _bad['from']
            _restore_since = next((h.get('at') for h in reversed(_hist)
                                   if h.get('to') == _restore), None) or _ed2.isoformat()
            print('[Israel Election] REPAIR: discarding %s -> %s recorded %dd after the vote '
                  '(retrospective dissolution coverage); restoring %s since %s'
                  % (_bad['from'], _bad['to'], days_since_election, _restore, _restore_since[:10]))
            prior_state, prior_since = _restore, _restore_since
            prior = dict(prior, state=_restore, since=_restore_since, history=_hist,
                         anchored_election=ELECTION_RESULTS['election_date'])
    except Exception as _rep_err:
        print('[Israel Election] repair check skipped: %s' % str(_rep_err)[:120])

    # v2.5.1 REPAIR -- the government in GOVERNMENT was already anchored as
    # 'formed', and the machine then left 'formed' under the old rule (no
    # 'basis' on the history entry). Put it back, dated from the swearing-in.
    # Self-retiring: every exit written from here on carries a 'basis'.
    try:
        _hist = list(prior.get('history') or [])
        _exit = next((i for i in range(len(_hist) - 1, -1, -1)
                      if _hist[i].get('from') == 'formed'), None)
        if (prior_state != 'formed' and _exit is not None and not _hist[_exit].get('basis')
                and prior.get('anchored_government') == GOVERNMENT['sworn_in']
                and str(_hist[_exit].get('at'))[:10] > GOVERNMENT['sworn_in']):
            _back = datetime.fromisoformat(GOVERNMENT['sworn_in']).replace(tzinfo=timezone.utc).isoformat()
            print('[Israel Election] REPAIR: %s was reached from background mentions of the last '
                  'dissolution; restoring formed since %s' % (prior_state, _back[:10]))
            prior_state, prior_since = 'formed', _back
            prior = dict(prior, state='formed', since=_back, formed_at=_back, history=_hist[:_exit])
    except Exception as _rep_err:
        print('[Israel Election] government repair skipped: %s' % str(_rep_err)[:120])

    try:
        prior_days = (now - datetime.fromisoformat(prior_since)).days if prior_since else 0
    except Exception:
        prior_days = 0

    in_office = bool(prior.get('formed_at')) and prior_state in ('formed', 'coalition_crisis')
    accepted, blocked = None, []
    for cand in reversed(ELECTION_STATES):
        if cand == 'stable' or cand not in hits or cand == prior_state:
            continue
        ok, why = _transition_allowed(prior_state, cand, hits, prior_days,
                                      days_since_election=days_since_election)
        if ok and in_office:
            if cand not in ('coalition_crisis', 'dissolution'):
                ok, why = False, 'a government is in office: %s needs a dissolution first' % cand
            else:
                _outlets = _headline_outlets(articles, cand)
                if _outlets < GOVERNMENT_FALL_MIN_OUTLETS:
                    ok, why = False, ('a government is in office: %s needs headlines from %d outlets, saw %d'
                                      % (cand, GOVERNMENT_FALL_MIN_OUTLETS, _outlets))
        if ok:
            accepted = cand
            break
        blocked.append({'candidate': cand, 'reason': why})

    # ANCHOR FROM THE RESULTS CONFIG. A vote that has been held and counted is a
    # fact, not a keyword. If the machine is still upstream of 'voted' once the
    # configured election date has passed, it moves to 'voted' dated FROM the
    # election day -- so the day counter is right even if the first scan after
    # the vote ran late.
    try:
        _edate = datetime.fromisoformat(ELECTION_RESULTS['election_date']).replace(tzinfo=timezone.utc)
        _upstream = (prior_state in (None, 'stable', 'coalition_crisis', 'dissolution', 'campaign'))
        # One-shot per election: once this election has been anchored (or the
        # machine has reached voted/formation/formed on its own), a later
        # dissolution is a NEW cycle and must not be pulled back to 'voted'.
        _already = prior.get('anchored_election') == ELECTION_RESULTS['election_date']
        if (_edate <= now and _upstream and not _already
                and accepted in (None, 'coalition_crisis', 'dissolution', 'campaign')):
            accepted = 'voted'
            anchored_since = _edate.isoformat()
        else:
            anchored_since = None
    except Exception:
        anchored_since = None

    # v2.5.0 (Dec 23 2026) -- ANCHOR 'formed' FROM THE GOVERNMENT CONFIG. A
    # confidence vote that has happened is a fact, not a keyword. If the
    # machine is still in voted/formation once GOVERNMENT['sworn_in'] has
    # passed (and it postdates this election), it moves to 'formed' dated FROM
    # the swearing-in, so the 30/100-day off-ramp counts from the real day. If
    # keywords already reached 'formed' on a different day, formed_at is
    # corrected to the swearing-in date. One-shot per government.
    gov_anchor_since = None
    try:
        _sw = datetime.fromisoformat(GOVERNMENT['sworn_in']).replace(tzinfo=timezone.utc)
        _ed3 = datetime.fromisoformat(ELECTION_RESULTS['election_date']).replace(tzinfo=timezone.utc)
        _anch = prior.get('anchored_government') == GOVERNMENT['sworn_in']
        if _sw <= now and _sw > _ed3 and not _anch:
            if prior_state in ('voted', 'formation') and accepted in (None, 'voted', 'formation', 'formed'):
                accepted = 'formed'
                gov_anchor_since = _sw.isoformat()
            elif prior_state == 'formed' and not accepted:
                prior = dict(prior, formed_at=_sw.isoformat(), since=_sw.isoformat())
                prior_since = _sw.isoformat()
    except Exception as _ga_err:
        print('[Israel Election] government anchor skipped: %s' % str(_ga_err)[:100])

    history = list(prior.get('history') or [])
    formed_at = prior.get('formed_at')

    if accepted and accepted != prior_state:
        state, changed = accepted, True
        since = gov_anchor_since or anchored_since or now.isoformat()
        history.append({'from': prior_state, 'to': state, 'at': since,
                        'basis': 'headlines' if in_office else 'coverage'})
        history = history[-12:]
        if state == 'formed':
            formed_at = since
        elif state in ('dissolution', 'campaign'):
            formed_at = None      # repeat election: the old formation is void
    elif prior_state:
        state, since, changed = prior_state, (prior_since or now.isoformat()), False
    else:
        state, since, changed = 'stable', now.isoformat(), False

    try:
        days_in_state = (now - datetime.fromisoformat(since)).days
    except Exception:
        days_in_state, since = 0, now.isoformat()

    try:
        days_since_formed = (now - datetime.fromisoformat(formed_at)).days if formed_at else None
    except Exception:
        days_since_formed = None
    post_phase = _post_formation_phase(days_since_formed) if state == 'formed' else None

    envelope = STATE_ENVELOPE_DAYS.get(state)
    overrun = bool(envelope and days_in_state > envelope)
    hard_overrun = bool(state == 'formation' and days_in_state > FORMATION_HARD_OVERRUN_DAYS)

    freeze = state in FREEZE_STATES
    partial = state in PARTIAL_FREEZE_STATES

    # TTL raised 90 -> 400 days: the alignment window alone is 100 days, and a
    # state key that expires mid-cycle would silently restart the machine.
    anchored_election = prior.get('anchored_election')
    if state in ('voted', 'formation', 'formed'):
        anchored_election = ELECTION_RESULTS['election_date']
    if save:
        _redis_set(ELECTION_STATE_KEY,
               {'state': state, 'since': since, 'detected': detected,
                'hits': hits, 'updated': now.isoformat(),
                'formed_at': formed_at, 'history': history,
                'anchored_election': anchored_election,
                'anchored_government': (GOVERNMENT['sworn_in'] if state == 'formed' and formed_at
                                        and formed_at[:10] == GOVERNMENT['sworn_in']
                                        else prior.get('anchored_government')),
                # v2.4.2 -- the freeze flags travel WITH the state, so readers
                # (framework_gates, the GPI policy-branch narrative) do not
                # each have to re-derive which states freeze decisions.
                'decision_freeze': state in FREEZE_STATES,
                'partial_freeze': state in PARTIAL_FREEZE_STATES},
               ex=400 * 24 * 3600)

    if freeze:
        note = ('Israel is between dissolution and a formed government. Large externally-'
                'facing decisions -- a Lebanon framework, a Gaza withdrawal sequence, a West '
                'Bank status change -- are not being made in this window, and a stall in any '
                'of those theatres during it should be read as PARKED rather than FAILING. '
                'This is a structural observation about who is positioned to decide, not a '
                'claim about anyone\'s intentions.')
    elif partial:
        note = ('Coalition survival is contested. Decisions are not frozen but become hostage '
                'to coalition arithmetic, which narrows the range of what is politically '
                'available rather than stopping decisions outright.')
    elif state == 'formed':
        note = ('A government has formed. The freeze lifts, but policy continuity should NOT '
                'be assumed: a new coalition is a policy discontinuity, and the terms on which '
                'it was assembled are what determine theatre posture. Prior-government '
                'positions are not a baseline for the new one.')
        if post_phase == 'headline':
            note += (' Day %d of %d of the new-government window.'
                     % (days_since_formed or 0, NEW_GOVT_HEADLINE_DAYS))
        elif post_phase == 'alignment':
            note += (' Day %d: the read now is whether the government\'s actions match '
                     'its own stated guidelines, through day %d.'
                     % (days_since_formed or 0, ALIGNMENT_WINDOW_DAYS))
    else:
        note = ('No active electoral cycle detected. Decision-making capacity is nominal.')

    if overrun:
        note += (' OVERRUN: this stage has run %d days against an expected envelope of ~%d. '
                 'A stage past its envelope is a different condition from a stage inside it.'
                 % (days_in_state, envelope))
    if hard_overrun:
        note += (' Formation past ~%d days is the range in which repeat elections have '
                 'historically become live. The freeze does not end; it extends.'
                 % FORMATION_HARD_OVERRUN_DAYS)

    return {
        'state': state,
        'state_changed_this_cycle': changed,
        'detected_this_cycle': detected,
        'since': since,
        'days_in_state': days_in_state,
        'expected_envelope_days': envelope,
        'overrun': overrun,
        'formation_hard_overrun': hard_overrun,
        'decision_freeze': freeze,
        'partial_freeze': partial,
        'evidence_hits': hits,
        # v2.4.0 -- off-ramp + transition audit trail
        'formed_at': formed_at,
        'days_since_formed': days_since_formed,
        'post_formation_phase': post_phase,
        'headline_days': NEW_GOVT_HEADLINE_DAYS,
        'alignment_window_days': ALIGNMENT_WINDOW_DAYS,
        'transitions_blocked': blocked[:4],
        'history': history,
        'note': note,
        'disclaimer': ('Observational only. This reports which stage of the electoral cycle '
                       'is under way and how long it has run. It does not forecast a result, '
                       'model coalition arithmetic, or attribute policy positions to parties.'),
    }

# ========================================
# ACLED STRIKE TRACKER (with RSS fallback)
# ========================================

def fetch_acled_strikes(check=False):
    """
    Fetch recent strike/conflict events from ACLED API.
    Requires ACLED_API_KEY + ACLED_EMAIL env vars.
    Falls back to RSS strike mentions if key unavailable.
    """
    print("[ACLED] Fetching Israel strikes...")

    if ACLED_API_KEY and ACLED_EMAIL:
        try:
            # ACLED API v2 — events in Israel/Gaza/Lebanon last 30 days
            since = (datetime.now(timezone.utc) - timedelta(days=30)).strftime('%Y-%m-%d')
            params = {
                'key': ACLED_API_KEY,
                'email': ACLED_EMAIL,
                'country': 'Israel|Palestine|Lebanon',
                'event_date': since,
                'event_date_where': 'BETWEEN',
                'event_date_to': datetime.now(timezone.utc).strftime('%Y-%m-%d'),
                'event_type': 'Explosions/Remote violence|Battles|Strategic developments',
                'limit': 200,
                'fields': 'event_date|event_type|sub_event_type|actor1|actor2|country|location|latitude|longitude|fatalities|notes',
                'format': 'json'
            }
            r = requests.get('https://api.acleddata.com/acled/read', params=params, timeout=15)
            if r.status_code == 200:
                data = r.json()
                events = data.get('data', [])
                print(f"[ACLED] ✅ {len(events)} events retrieved")
                return {
                    'source': 'ACLED',
                    'event_count': len(events),
                    'events': events[:100],
                    'last_updated': datetime.now(timezone.utc).isoformat(),
                    'acled_available': True
                }
        except Exception as e:
            print(f"[ACLED] API error: {str(e)[:100]}")

    # === FALLBACK: RSS + Telegram strike mentions ===
    print("[ACLED] No API key — using RSS + Telegram strike fallback")
    strike_articles = []
    strike_queries = [
        'IDF airstrike Gaza today',
        'Israeli strike Lebanon Syria',
        'Houthi missile Israel',
        'Iran attack Israel strike'
    ]
    for q in strike_queries:
        url = f"https://news.google.com/rss/search?q={q.replace(' ', '+')}&hl=en&gl=US&ceid=US:en"
        strike_articles.extend(_parse_rss_articles(url, 'Google News - Strikes', days=7, dated=True if check else None))

    if TELEGRAM_AVAILABLE:
        try:
            telegram_msgs = _telegram(168, held=check)
            if telegram_msgs:
                for msg in telegram_msgs:
                    strike_articles.append({
                        'title': msg.get('title', '')[:200],
                        'url': msg.get('url', ''),
                        'published': msg.get('published', ''),
                        'source': msg.get('source', 'Telegram'),
                        'description': msg.get('title', '')[:200]
                    })
                print(f"[ACLED Fallback] Telegram: {len(telegram_msgs)} messages added")
        except Exception as e:
            print(f"[ACLED Fallback] Telegram error: {str(e)[:100]}")

    # Deduplicate
    seen = set()
    unique_strikes = []
    for a in strike_articles:
        k = a['title'].strip().lower()[:80]
        if k not in seen:
            seen.add(k)
            unique_strikes.append(a)

    return {
        'source': 'RSS_fallback',
        'event_count': len(unique_strikes),
        'events': [],  # No lat/lng without ACLED
        'articles': unique_strikes[:15],
        'acled_available': False,
        'acled_note': 'Register at acleddata.com for free research API key. Set ACLED_API_KEY and ACLED_EMAIL env vars.',
        'last_updated': datetime.now(timezone.utc).isoformat()
    }

# ========================================
# KNESSET / COALITION POLITICS
# ========================================

# Static coalition data — update as needed.
# v2.5.0 (Dec 23 2026): the 38th government (Eisenkot), sworn in Dec 10 2026.
# Seat-by-seat detail, the budget clock and the confidence vote live in
# GOVERNMENT below; this dict keeps the legacy shape older readers expect.
COALITION_DATA = {
    'pm': 'Gadi Eisenkot',
    'president': 'Isaac Herzog',
    'defense_minister': 'Avigdor Liberman (since Dec 10 2026)',
    'coalition_seats': 54,              # on paper; see GOVERNMENT['effective_note']
    'knesset_total': 120,
    'majority_threshold': 61,
    'coalition_parties': [
        {'name': 'Yashar', 'seats': 27, 'leader': 'Eisenkot'},
        {'name': 'The Democrats', 'seats': 8, 'leader': 'Golan'},
        {'name': 'Yisrael Beytenu', 'seats': 7, 'leader': 'Liberman'},
        {'name': 'United Torah Judaism', 'seats': 7, 'leader': ''},
        {'name': 'Yesh Atid', 'seats': 5, 'leader': 'Lapid'},
    ],
    'outside_support': [{'name': "Ra'am", 'seats': 8, 'leader': 'Abbas'}],
    'opposition_leader': 'Benjamin Netanyahu (Likud)',
    'opposition_party': 'Likud',
    'opposition_other_blocs': [
        'Shas', 'Otzma Yehudit', 'Religious Zionist Party', "B'Yachad (Bennett)",
        'Joint List (abstained on the confidence vote)',
    ],
    'formed': '2026-12-10',
    'next_election': 'Due by late 2030; early if the 2027 budget fails by May 9 2027 or the Knesset dissolves itself',
    'war_cabinet_active': False,
    'icc_warrants': ['Netanyahu', 'Gallant (former)'],
    'criminal_trial': 'Netanyahu — bribery, fraud, breach of trust (ongoing; now opposition leader)',
    'status': 'governing_minority',
}


# ============================================================================
# THE 38th GOVERNMENT  (v2.5.0, Dec 23 2026)
# ----------------------------------------------------------------------------
# WHY A CONFIG: who sits in a government, the confidence vote and the legal
# budget deadline are published FACTS. Keyword scanning cannot produce them.
# The day counters and the budget countdown are computed from the dates, so
# nothing here goes stale by itself except the facts, and `reviewed` nags when
# those age. Party moves (a defection, a partner leaving, Ra'am joining) are
# exactly what the rhetoric page's coalition-durability lane watches for; when
# one is CONFIRMED, update the table here.
#
# Sources (read Dec 23 2026): Times of Israel Dec 11 + Dec 12 (vote, coalition
# 54 on paper, five MKs voting against), AJC (ministers), JNS Dec 3 (B'Yachad
# split), JNS Dec 15 (Ra'am conditional support), Jerusalem Post Dec 16 and
# Knesset legal adviser (budget deadline), JNS / IBTimes Dec 21-22
# (no-confidence motions 40 and 41 votes).
# ============================================================================
GOVERNMENT = {
    'number': 38,
    'pm': 'Gadi Eisenkot',
    'pm_party': 'Yashar',
    'sworn_in': '2026-12-10',
    'reviewed': '2026-12-23',
    'review_every_days': 14,
    'confidence_vote': {'for': 58, 'against': 50, 'abstain': 11, 'absent': 1,
                        'note': "Ra'am's 8 voted yes from outside; the Joint List's 11 abstained."},
    'majority': 61,
    'coalition': [
        {'key': 'yashar',    'name': 'Yashar',               'seats': 27, 'note': "21 elected + 6 who left B'Yachad"},
        {'key': 'democrats', 'name': 'The Democrats',        'seats': 8,  'note': ''},
        {'key': 'yb',        'name': 'Yisrael Beytenu',      'seats': 7,  'note': ''},
        {'key': 'utj',       'name': 'United Torah Judaism', 'seats': 7,  'note': 'coalition deal covers draft law and yeshiva funding'},
        {'key': 'yesh_atid', 'name': 'Yesh Atid',            'seats': 5,  'note': ''},
    ],
    'outside_support': [
        {'key': 'raam', 'name': "Ra'am", 'seats': 8,
         'note': 'Votes with the government; Abbas says support is conditional and wants to join'},
    ],
    'abstaining': [{'key': 'joint', 'name': 'Joint List', 'seats': 11}],
    # MKs inside coalition parties who voted AGAINST on Dec 10. Bennett is
    # listed separately: his faction left him, so he is opposition, not a rebel.
    'dissenters': [
        {'name': 'Elyasaf Peretz', 'party': 'Yashar'},
        {'name': 'Sharon Sharabi', 'party': 'Yisrael Beytenu'},
        {'name': 'Meir Porush', 'party': 'United Torah Judaism'},
        {'name': 'Eliakim Stark', 'party': 'United Torah Judaism'},
    ],
    'effective_note': ('54 seats on paper. Four of them voted against on Dec 10, so the reliable core '
                       "is about 50, and every confidence vote and law needs Ra'am's 8 or Joint List abstentions."),
    'ministers': {
        'Prime Minister': 'Gadi Eisenkot (Yashar)',
        'Defense / acting PM': 'Avigdor Liberman (Yisrael Beytenu)',
        'Foreign': 'Yair Lapid (Yesh Atid)',
        'Finance': 'Liran Avishar Ben Horin (Yashar)',
        'Justice': 'Oded Forer (Yisrael Beytenu)',
        'National Security': 'Yair Golan (The Democrats)',
        'Deputy PM': 'Yoram Cohen (Yashar)',
        'Education': 'Adi Altschuler (Yashar)',
    },
    # Basic Law budget clock, as set out by the Knesset legal adviser (Dec 16):
    # tabled by Mar 6 2027; passed by May 9 2027 (day 145 fell on a Saturday);
    # otherwise the Knesset is deemed dissolved on May 10 2027.
    'budget': {
        'year': 2027,
        'table_by': '2027-03-06',
        'pass_by': '2027-05-09',
        'auto_dissolve_on': '2027-05-10',
        'source': 'Knesset legal adviser Sagit Afik, as reported by the Jerusalem Post, Dec 16 2026',
    },
    'opposition_leader': 'Benjamin Netanyahu (Likud)',
}


def build_government_status(now=None):
    """Day counters, budget countdown and seat margins from GOVERNMENT.

    Informational: facts and clocks, no score. The read of whether the
    coalition is holding lives on the rhetoric page (coalition durability).
    """
    g = GOVERNMENT
    now = now or datetime.now(timezone.utc)
    today = now.date()

    def _d(iso):
        try:
            return datetime.fromisoformat(iso).date()
        except Exception:
            return None

    sworn = _d(g['sworn_in'])
    coalition_seats = sum(int(p['seats']) for p in g['coalition'])
    outside = sum(int(p['seats']) for p in g.get('outside_support', []))
    b = g.get('budget') or {}
    table_by, pass_by, dissolve = _d(b.get('table_by', '')), _d(b.get('pass_by', '')), _d(b.get('auto_dissolve_on', ''))

    def _left(d):
        return (d - today).days if d else None

    reviewed = _d(g.get('reviewed', ''))
    review_age = (today - reviewed).days if reviewed else None
    days_in_office = (today - sworn).days if sworn else None

    pass_left = _left(pass_by)
    table_left = _left(table_by)

    def _fmt(d):
        return ('%s %d, %d' % (d.strftime('%b'), d.day, d.year)) if d else '?'
    if pass_left is not None and pass_left < 0:
        budget_line = ('The %d budget deadline (%s) has passed. If no budget passed, the Knesset was '
                       'deemed dissolved on %s.' % (b.get('year', 0), _fmt(pass_by), _fmt(dissolve)))
    elif table_left is not None and table_left >= 0:
        budget_line = ('The %d budget must be tabled by %s (%d days) and passed by %s (%d days), '
                       'or the Knesset dissolves itself and elections follow.'
                       % (b.get('year', 0), _fmt(table_by), table_left, _fmt(pass_by), pass_left))
    else:
        budget_line = ('The %d budget must pass by %s (%d days), or the Knesset dissolves itself '
                       'on %s and elections follow.' % (b.get('year', 0), _fmt(pass_by), pass_left or 0,
                                                       _fmt(dissolve)))

    return {
        'number': g['number'],
        'pm': g['pm'],
        'pm_party': g['pm_party'],
        'sworn_in': g['sworn_in'],
        'days_in_office': days_in_office,
        'confidence_vote': g['confidence_vote'],
        'majority': g['majority'],
        'coalition': g['coalition'],
        'coalition_seats': coalition_seats,
        'coalition_short_of_majority': max(0, g['majority'] - coalition_seats),
        'outside_support': g.get('outside_support', []),
        'outside_support_seats': outside,
        'with_outside_support': coalition_seats + outside,
        'abstaining': g.get('abstaining', []),
        'dissenters': g.get('dissenters', []),
        'effective_note': g.get('effective_note', ''),
        'ministers': g.get('ministers', {}),
        'budget': dict(b, days_to_table=table_left, days_to_pass=pass_left, days_to_auto_dissolve=_left(dissolve),
                       table_by_label=_fmt(table_by), pass_by_label=_fmt(pass_by),
                       auto_dissolve_label=_fmt(dissolve)),
        'budget_line': budget_line,
        'opposition_leader': g.get('opposition_leader', ''),
        'reviewed': g.get('reviewed'),
        'review_due': bool(review_age is not None and review_age > g.get('review_every_days', 14)),
        'note': ('Minority government: %d seats on paper against %d needed, %d with Ra\'am voting from outside. '
                 'Seats are reviewed by hand when a party move is confirmed.' %
                 (coalition_seats, g['majority'], coalition_seats + outside)),
    }


# ============================================================================
# ELECTION RESULTS — 26th KNESSET  (v2.4.0, Oct 28 2026)
# ----------------------------------------------------------------------------
# WHY A CONFIG AND NOT A SCRAPER: seat counts are a published FACT with one
# authoritative source (the Central Elections Committee). Keyword scanning
# cannot produce them, and a fragile scraper that silently fails would show
# stale seats as if they were live. So: a date-stamped table, labelled
# provisional until certified, with a review clock that nags when it ages.
#
# HOW TO UPDATE (Rachel): change the seat numbers, `as_of`, and `source`.
# When the CEC certifies, set status to 'official'. Everything downstream --
# bloc totals, path arithmetic, the stability page cards, the rhetoric
# tracker's path read -- recomputes from this table. Nothing else needs
# touching.
#
# Party `bloc` is how each party campaigned. It is NOT a claim about who will
# sit with whom; the paths below test exactly that.
# ============================================================================
ELECTION_RESULTS = {
    'knesset': 26,
    'election_date': '2026-10-27',
    'status': 'official',                     # 'provisional' -> 'official'
    # v2.5.0 (Dec 23 2026): final CEC count. Changes from the Oct 28
    # provisional table: Likud 26->27, Shas 7->6, Joint List 12->11, Ra'am 7->8.
    'as_of': '2026-10-30',
    'source': 'Central Elections Committee final results as reported by the Times of Israel, 30 Oct 2026 (turnout 77.9%)',
    'review_every_days': {'provisional': 2, 'official': 60},
    'majority': 61,
    'total_seats': 120,
    'blocs': {
        'netanyahu': {'label': 'Netanyahu bloc', 'color': '#3b82f6'},
        'change':    {'label': 'Eisenkot bloc (as campaigned)', 'color': '#a78bfa'},
        'arab':      {'label': 'Arab parties', 'color': '#22c55e'},
    },
    'parties': [
        {'key': 'likud',    'name': 'Likud',                   'name_he': 'הליכוד',            'leader': 'Netanyahu', 'seats': 27, 'bloc': 'netanyahu'},
        {'key': 'shas',     'name': 'Shas',                    'name_he': 'ש"ס',               'leader': 'Deri',      'seats': 6,  'bloc': 'netanyahu'},
        {'key': 'utj',      'name': 'United Torah Judaism',    'name_he': 'יהדות התורה',       'leader': '',          'seats': 7,  'bloc': 'netanyahu'},
        {'key': 'otzma',    'name': 'Otzma Yehudit',           'name_he': 'עוצמה יהודית',      'leader': 'Ben Gvir',  'seats': 7,  'bloc': 'netanyahu'},
        {'key': 'rzp',      'name': 'Religious Zionist Party', 'name_he': 'הציונות הדתית',     'leader': 'Smotrich',  'seats': 6,  'bloc': 'netanyahu'},
        {'key': 'yashar',   'name': 'Yashar',                  'name_he': 'ישר!',              'leader': 'Eisenkot',  'seats': 21, 'bloc': 'change'},
        {'key': 'byachad',  'name': "B'Yachad",                'name_he': 'ביחד',              'leader': 'Bennett / Lapid', 'seats': 12, 'bloc': 'change'},
        {'key': 'democrats','name': 'The Democrats',           'name_he': 'הדמוקרטים',         'leader': 'Golan',     'seats': 8,  'bloc': 'change'},
        {'key': 'yb',       'name': 'Yisrael Beytenu',         'name_he': 'ישראל ביתנו',       'leader': 'Liberman',  'seats': 7,  'bloc': 'change'},
        {'key': 'joint',    'name': 'Joint List',              'name_he': 'הרשימה המשותפת',    'leader': '',          'seats': 11, 'bloc': 'arab'},
        {'key': 'raam',     'name': "Ra'am",                   'name_he': 'רע"ם',              'leader': 'Abbas',     'seats': 8,  'bloc': 'arab'},
    ],
    # Path arithmetic. Each variant is a list of members ('bloc:<k>' or a party
    # key) minus an optional exclude list. These are SUMS, not forecasts: the
    # arithmetic says what a structure would add up to, never whether anyone
    # will agree to it. Path B1 and B2 share arithmetic by design -- they
    # differ in STRUCTURE (Arab parties inside the cabinet vs. supporting from
    # outside), which the rhetoric tracker reads from coverage.
    'paths': [
        {'id': 'A',  'label': 'Netanyahu bloc + new partner(s)',
         'members': ['bloc:netanyahu'], 'exclude': []},
        {'id': 'B',  'label': 'Opposition bloc + Arab parties (B1 inside / B2 outside support)',
         'members': ['bloc:change', 'bloc:arab'], 'exclude': []},
        {'id': 'B-raam', 'label': "Opposition bloc + Ra'am only",
         'members': ['bloc:change', 'raam'], 'exclude': []},
        {'id': 'B-noYB', 'label': 'Path B if Yisrael Beytenu will not rely on Arab parties',
         'members': ['bloc:change', 'bloc:arab'], 'exclude': ['yb']},
        {'id': 'C',  'label': 'Unity: Netanyahu bloc + Yashar',
         'members': ['bloc:netanyahu', 'yashar'], 'exclude': []},
    ],
}

ELECTION_RESULTS_REDIS_KEY = 'israel:election_results'


def build_election_results(now=None):
    """Bloc totals, path arithmetic, and a review clock, from ELECTION_RESULTS.

    Also publishes the result to Redis so the rhetoric tracker (Slice 2) reads
    one source of truth instead of keeping its own copy of the seat table.
    """
    cfg = ELECTION_RESULTS
    now = now or datetime.now(timezone.utc)
    parties = cfg['parties']
    by_key = {p['key']: p for p in parties}
    majority = cfg['majority']

    bloc_totals = {}
    for p in parties:
        bloc_totals[p['bloc']] = bloc_totals.get(p['bloc'], 0) + int(p['seats'])

    def _sum(members, exclude):
        keys = []
        for m in members:
            if m.startswith('bloc:'):
                keys += [p['key'] for p in parties if p['bloc'] == m[5:]]
            elif m in by_key:
                keys.append(m)
        keys = [k for k in dict.fromkeys(keys) if k not in (exclude or [])]
        return sum(int(by_key[k]['seats']) for k in keys), keys

    paths = []
    for spec in cfg.get('paths', []):
        seats, keys = _sum(spec['members'], spec.get('exclude'))
        gap = majority - seats
        paths.append({
            'id': spec['id'],
            'label': spec['label'],
            'seats': seats,
            'margin': seats - majority,
            'clears_majority': seats >= majority,
            'parties': keys,
            'reading': (('Clears %d by %d.' % (majority, seats - majority)) if gap <= 0
                        else ('Short of %d by %d.' % (majority, gap))),
        })

    # Single opposition parties that would close Path A's gap on their own.
    # Arithmetic only -- listed so the reader sees the size of the ask.
    a_seats = bloc_totals.get('netanyahu', 0)
    a_gap = majority - a_seats
    a_closers = [p['name'] for p in parties
                 if p['bloc'] != 'netanyahu' and a_gap > 0 and int(p['seats']) >= a_gap]

    total = sum(int(p['seats']) for p in parties)
    try:
        age_days = (now.date() - datetime.fromisoformat(cfg['as_of']).date()).days
    except Exception:
        age_days = None
    review_every = (cfg.get('review_every_days') or {}).get(cfg['status'], 30)

    out = {
        'knesset': cfg['knesset'],
        'election_date': cfg['election_date'],
        'status': cfg['status'],
        'as_of': cfg['as_of'],
        'source': cfg['source'],
        'age_days': age_days,
        'review_due': bool(age_days is not None and age_days > review_every),
        'majority': majority,
        'total_seats': total,
        'seat_total_ok': total == cfg['total_seats'],
        'blocs': {k: dict(v, seats=bloc_totals.get(k, 0)) for k, v in cfg['blocs'].items()},
        'parties': sorted(parties, key=lambda p: -int(p['seats'])),
        'paths': paths,
        'path_a_gap': max(0, a_gap),
        'path_a_single_party_closers': a_closers,
        'largest_party': max(parties, key=lambda p: int(p['seats']))['name'],
        'note': ('Seat counts are %s as of %s. Path arithmetic shows what each structure '
                 'would add up to; it does not say whether anyone will agree to it.'
                 % (cfg['status'].upper(), cfg['as_of'])),
    }
    if not out['seat_total_ok']:
        out['note'] += (' WARNING: party seats sum to %d, not %d -- the table needs checking.'
                        % (total, cfg['total_seats']))
    try:
        if _redis_available():
            _redis_set(ELECTION_RESULTS_REDIS_KEY, out, ex=400 * 24 * 3600)
    except Exception as _e:
        print(f"[Israel] election_results publish failed (non-fatal): {str(_e)[:100]}")
    return out


def scan_knesset_news(check=False):
    """Scan for Knesset/coalition/election news."""
    print("[Knesset] Scanning political news...")
    # v2.5.0 (Dec 23 2026) -- queries follow the Eisenkot government, not the
    # outgoing Netanyahu coalition.
    knesset_queries = [
        'Eisenkot coalition Knesset',
        'Israel early election budget 2027',
        'Netanyahu opposition protest Eisenkot government',
        "Ra'am UTJ Eisenkot government support",
    ]
    articles = []
    for q in knesset_queries:
        url = f"https://news.google.com/rss/search?q={q.replace(' ','+')}+Israel&hl=en&gl=US&ceid=US:en"
        articles.extend(_parse_rss_articles(url, 'Google News - Politics', days=14, dated=True if check else None))

    if TELEGRAM_AVAILABLE:
        try:
            telegram_msgs = _telegram(336, held=check)
            if telegram_msgs:
                for msg in telegram_msgs:
                    articles.append({
                        'title': msg.get('title', '')[:200],
                        'url': msg.get('url', ''),
                        'published': msg.get('published', ''),
                        'source': msg.get('source', 'Telegram'),
                        'description': msg.get('title', '')[:200]
                    })
                print(f"[Knesset] Telegram: {len(telegram_msgs)} messages added")
        except Exception as e:
            print(f"[Knesset] Telegram error: {str(e)[:100]}")

    # Deduplicate
    seen = set()
    unique = []
    for a in articles:
        k = a['title'].strip().lower()[:80]
        if k not in seen:
            seen.add(k)
            unique.append(a)

    # Check for election signals
    election_keywords = ['early election', 'snap election', 'coalition collapse', 'dissolve the knesset',
                         'knesset dissolution', 'new election', 'leaves the coalition', 'quits the coalition']
    election_signals  = [a for a in unique if any(kw in a['title'].lower() for kw in election_keywords)]

    print(f"[Knesset] {len(unique)} political articles | {len(election_signals)} election signals")
    return {
        'articles': unique[:20],
        'election_signal_count': len(election_signals),
        'election_signals': election_signals[:5],
        'coalition_data': COALITION_DATA
    }

# ========================================
# LEADERSHIP STATUS (dynamic update from news)
# ========================================

def build_leadership_status(conflict_data, knesset_data):
    """
    Return leadership badges with dynamically updated notes
    based on recent news scan hits.
    """
    figures = {k: dict(v) for k, v in POLITICAL_FIGURES.items()}

    all_titles = [
        a['title'].lower()
        for a in (
            knesset_data.get('articles', []) +
            conflict_data.get('articles', {}).get('coalition', []) +
            conflict_data.get('articles', {}).get('bennett', [])
        )
    ]

    # v2.5.0 (Dec 23 2026) -- statuses follow the new roles. A filed
    # no-confidence motion is routine and does not move the PM badge; a partner
    # walking out or the Knesset dissolving does.
    if any(('leaves the coalition' in t or 'quits the coalition' in t or 'coalition collapse' in t
            or 'dissolve the knesset' in t or 'knesset dissolution' in t) for t in all_titles):
        figures['eisenkot']['status'] = 'UNDER PRESSURE'
        figures['eisenkot']['status_color'] = '#fb923c'

    if any(('netanyahu' in t and ('protest' in t or 'rally' in t or 'riot' in t)) for t in all_titles):
        figures['netanyahu']['status'] = 'MOBILIZING'
        figures['netanyahu']['status_color'] = '#f87171'

    if any(('abbas' in t or "ra'am" in t or 'raam' in t) and ('withdraw' in t or 'pull support' in t
            or 'ultimatum' in t or 'stop supporting' in t) for t in all_titles):
        figures['abbas']['status'] = 'WAVERING'
        figures['abbas']['status_color'] = '#fb923c'

    if conflict_data.get('bennett_mentions', 0) > 2:
        figures['bennett']['status'] = 'ACTIVE'
        figures['bennett']['status_color'] = '#6495ED'

    return figures

# ========================================
# STABILITY SCORE CALCULATION
# ========================================

# ============================================
# COMMODITY PRESSURE CONFIG (Phase 3, May 5 2026)
# ============================================
# Reads commodity_tracker_cache Redis key (written by commodity_tracker.py).
# Israel has 6 commodity exposures: potash + natural_gas (producer side),
# wheat + corn + soybeans + oil (consumer side).
#
# Stability penalty is dict-driven so it stays flexible — to add penalties
# for other commodities later, just add entries here.
#
# CURRENT POLICY (May 5 2026): Wheat-only.
#   - Wheat: bread inflation = coalition stress lever. Israel imports ~80%
#            of wheat consumption (Black Sea + US). Penalty magnitude lower
#            than Iran's because Israel = stronger institutions, not regime risk.
#   - Other commodities tracked but not yet penalty-enabled.
COMMODITY_REDIS_KEY = 'commodity_tracker_cache'

COMMODITY_PENALTY_CONFIG = {
    'wheat': {
        'penalty_high':  -2,
        'penalty_surge': -5,
        'rationale':     'Wheat surge → bread inflation → coalition stress (Netanyahu fragile)',
    },
    # Future-flex (commented out, ready to enable):
    # 'oil':          {'penalty_high': -2, 'penalty_surge': -4,
    #                  'rationale': 'Oil surge → fuel inflation + military operations cost'},
    # 'corn':         {'penalty_high': -1, 'penalty_surge': -2,
    #                  'rationale': 'Corn surge → livestock + food prices'},
    # 'soybeans':     {'penalty_high': -1, 'penalty_surge': -2,
    #                  'rationale': 'Soy surge → food + feed cost stress'},
    # 'natural_gas':  {'penalty_high': 0,  'penalty_surge': 0,
    #                  'rationale': 'Israel is producer; surge = export revenue boost (no penalty)'},
    # 'potash':       {'penalty_high': 0,  'penalty_surge': 0,
    #                  'rationale': 'Israel is producer (ICL); surge benefits export revenue'},
}


def _read_israel_commodity_pressure():
    """
    Read commodity-pressure data for Israel from shared Redis cache.

    Returns a dict shaped like:
        {
            'commodity_pressure': float,       # Israel-specific score
            'alert_level':        str,         # normal|elevated|high|surge
            'commodity_summaries': [...],
            'last_updated':       str,
        }
    Returns None if cache cold, Israel not in bundle, or any error.
    """
    if not (UPSTASH_URL and UPSTASH_TOKEN):
        return None
    try:
        resp = requests.get(
            f"{UPSTASH_URL}/get/{COMMODITY_REDIS_KEY}",
            headers={"Authorization": f"Bearer {UPSTASH_TOKEN}"},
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
        israel_country = country_summaries.get('israel') or {}
        if not israel_country:
            return None

        israel_score = float(israel_country.get('total_score', 0) or 0)
        israel_alert = str(israel_country.get('alert_level', 'normal') or 'normal')
        israel_breakdown = israel_country.get('commodity_signals', {}) or {}

        commodity_summaries_out = []
        for commodity_id, breakdown in israel_breakdown.items():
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
                'sparkline':           full.get('sparkline'),
            })

        return {
            'commodity_pressure':  israel_score,
            'alert_level':         israel_alert,
            'commodity_summaries': commodity_summaries_out,
            'last_updated':        bundle.get('last_updated', bundle.get('cached_at')),
        }
    except Exception as e:
        print(f"[Israel Commodity] Read error (non-fatal): {str(e)[:120]}")
        return None


def calculate_israel_stability(economic_data, tase_data, conflict_data, knesset_data, strike_data):
    """
    Israel Stability Score (0–100)

    Active-war calibrated model. Unlike Lebanon (chronic collapse),
    Israel has a functioning state under severe war stress.
    A score of 50-60 = "stressed but functional" during active war.
    """
    print("[Israel Stability] Calculating score (v1.0.0 active-war model)...")

    base = 50

    # ── Economic component (+10 max) ──
    econ_bonus = 0
    nis = economic_data.get('usd_to_ils', 3.7)
    nis_change = abs(economic_data.get('change_pct_24h', 0))
    tase_change = tase_data.get('change_pct_24h', 0) if tase_data else 0

    # NIS: pre-war ~3.45; war stress ~3.6-3.9; severe pressure >4.0
    if nis < 3.60:
        econ_bonus += 5   # Relatively stable
    elif nis < 3.80:
        econ_bonus += 2   # Mild war pressure
    elif nis < 4.00:
        econ_bonus += 0   # Elevated pressure
    else:
        econ_bonus -= 3   # Severe pressure

    # TASE performance
    if tase_change > 0.5:
        econ_bonus += 3
    elif tase_change > 0:
        econ_bonus += 1
    elif tase_change < -1.5:
        econ_bonus -= 3
    elif tase_change < -0.5:
        econ_bonus -= 1

    econ_bonus = max(-8, min(10, econ_bonus))
    print(f"[Israel Stability] Economic: {econ_bonus:+d} (NIS={nis:.3f}, TASE={tase_change:+.2f}%)")

    # ── War intensity (-25 max) ──
    conflict_score = conflict_data.get('conflict_score', 0)
    war_impact = int((conflict_score / 100) * 25)
    print(f"[Israel Stability] War impact: -{war_impact} (conflict_score={conflict_score})")

    # ── Coalition fragility (-15 max) ──
    # v2.1.0 — Now incorporates elections_proximity_score: when articles are
    # explicitly discussing early elections / dissolution / no-confidence votes,
    # the coalition isn't just fragile, it's in active electoral pressure mode.
    coalition_score = conflict_data.get('coalition_score', 0)
    elections_proximity = conflict_data.get('elections_proximity_score', 0)
    election_signals = knesset_data.get('election_signal_count', 0)
    coalition_impact = int((coalition_score / 100) * 10) \
                     + int((elections_proximity / 100) * 4) \
                     + min(election_signals * 2, 3)
    coalition_impact = min(coalition_impact, 15)
    print(f"[Israel Stability] Coalition impact: -{coalition_impact} (coalition_score={coalition_score}, elections_proximity={elections_proximity}, election_signals={election_signals})")

    # ── Regional threat (-15 max) ──
    # Static baseline — Iran/Hezbollah/Houthi ongoing
    # Will be made dynamic with ACLED when key is available
    event_count = strike_data.get('event_count', 0)
    if event_count > 50:
        regional_impact = 15
    elif event_count > 20:
        regional_impact = 10
    elif event_count > 5:
        regional_impact = 7
    else:
        # RSS fallback: use conflict scan as proxy
        regional_impact = 8  # Baseline: Iran/Hezbollah/Houthi threats always present
    print(f"[Israel Stability] Regional impact: -{regional_impact} (events={event_count})")

    # ── Hostage/ceasefire deal bonus (+8 max) ──
    hostage_bonus = 0
    if conflict_data.get('ceasefire_active', False):
        hostage_bonus = 8
    elif conflict_data.get('hostage_article_count', 0) > 3:
        hostage_bonus = 3  # Active negotiations signal
    print(f"[Israel Stability] Hostage bonus: +{hostage_bonus}")

    # ── Humanitarian/ICC pressure (-5 max) ──
    # ICJ/ICC proceedings, international isolation — static for now
    humanitarian_drag = -4
    print(f"[Israel Stability] Humanitarian drag: {humanitarian_drag}")

    # ── Rhetoric penalty (v1.1.0 — dual dashboard) ──
    # Inbound: when Iran/Hezbollah are actively striking Israel,
    # regional_impact increases dynamically beyond the static baseline.
    # Outbound: annexation rhetoric at L3+ adds coalition pressure drag.
    INBOUND_PENALTY  = {0:0, 1:0, 2:-2, 3:-5, 4:-12, 5:-20}
    OUTBOUND_PENALTY = {0:0, 1:0, 2:0,  3:-3, 4:-6,  5:-10}
    ALERT_PENALTY    = {0:0, 1:-1, 2:-2, 3:-4, 4:-7, 5:-10}
    rhetoric_inbound  = 0
    rhetoric_outbound = 0
    rhetoric_alerts   = 0
    try:
        if UPSTASH_URL and UPSTASH_TOKEN:
            resp = requests.get(
                f"{UPSTASH_URL}/get/rhetoric:israel:latest",
                headers={"Authorization": f"Bearer {UPSTASH_TOKEN}"},
                timeout=5
            )
            rdata = resp.json()
            if rdata.get('result'):
                rc = json.loads(rdata['result'])
                inbound_lv  = rc.get('inbound_max_level', 0)
                outbound_lv = rc.get('annexation_level', 0)
                alert_lv    = rc.get('alert_level', 0)
                rhetoric_inbound  = INBOUND_PENALTY.get(inbound_lv, 0)
                rhetoric_outbound = OUTBOUND_PENALTY.get(outbound_lv, 0)
                rhetoric_alerts   = ALERT_PENALTY.get(alert_lv, 0)
                print(f"[Israel Stability] Rhetoric: inbound={rhetoric_inbound} (L{inbound_lv}), outbound={rhetoric_outbound} (L{outbound_lv}), alerts={rhetoric_alerts} (L{alert_lv})")
    except Exception as e:
        print(f"[Israel Stability] Rhetoric penalty skipped: {e}")

    # ── Commodity penalty (Phase 3 — May 5 2026) ──
    # Per-commodity stability penalties driven by COMMODITY_PENALTY_CONFIG.
    # Currently wheat-only (bread → coalition stress lever).
    commodity_pressure_data = _read_israel_commodity_pressure()
    commodity_penalty = 0
    commodity_penalty_detail = {}
    try:
        if commodity_pressure_data and commodity_pressure_data.get('commodity_summaries'):
            for summary in commodity_pressure_data['commodity_summaries']:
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
                print(f"[Israel Stability] Commodity penalty: {commodity_penalty} (detail: {commodity_penalty_detail})")
    except Exception as e:
        print(f"[Israel Stability] Commodity penalty skipped: {e}")

    # ── Final score ──
    score = (
        base
        + econ_bonus
        - war_impact
        - coalition_impact
        - regional_impact
        + hostage_bonus
        + humanitarian_drag
        + rhetoric_inbound
        + rhetoric_outbound
        + rhetoric_alerts
        + commodity_penalty
    )
    score = max(0, min(100, int(score)))

    if score >= 70:
        risk_level = 'Stressed but Functional'
        risk_color = 'yellow'
    elif score >= 50:
        risk_level = 'Moderate War Stress'
        risk_color = 'orange'
    elif score >= 30:
        risk_level = 'High War Stress'
        risk_color = 'red'
    else:
        risk_level = 'Crisis Level'
        risk_color = 'red'

    # Trend
    trend = 'stable'
    if conflict_data.get('conflict_score', 0) > 60 or coalition_impact > 8:
        trend = 'worsening'
    elif hostage_bonus >= 8 and econ_bonus > 0:
        trend = 'improving'

    print(f"[Israel Stability] ✅ Score: {score}/100 ({risk_level})")
    print(f"[Israel Stability] Components: base={base}, econ={econ_bonus:+}, war=-{war_impact}, coalition=-{coalition_impact}, regional=-{regional_impact}, hostage=+{hostage_bonus}, humanitarian={humanitarian_drag}")

    print(f"[Israel Stability] ✅ Score: {score}/100 ({risk_level}) | rhetoric_inbound={rhetoric_inbound} outbound={rhetoric_outbound} alerts={rhetoric_alerts}")

    return {
        'score': score,
        'risk_level': risk_level,
        'risk_color': risk_color,
        'trend': trend,
        'components': {
            'base': base,
            'economic_bonus': econ_bonus,
            'war_impact': -war_impact,
            'coalition_impact': -coalition_impact,
            'regional_impact': -regional_impact,
            'hostage_bonus': hostage_bonus,
            'humanitarian_drag': humanitarian_drag,
            'rhetoric_inbound': rhetoric_inbound,
            'rhetoric_outbound': rhetoric_outbound,
            'rhetoric_alerts': rhetoric_alerts,
            # v2.1.0 — elections proximity surfaced for frontend's new Elections Vector card
            'elections_proximity_score': conflict_data.get('elections_proximity_score', 0),
            'election_cycle': conflict_data.get('election_cycle', {}),
            'opposition_mentions': conflict_data.get('opposition_mentions', 0),
            'elections_mentions': conflict_data.get('elections_mentions', 0),
            # v2.2.0 — commodity penalty exposure for frontend stability breakdown
            'commodity_penalty': commodity_penalty,
            'commodity_penalty_detail': commodity_penalty_detail,
        },
        '_commodity_pressure_for_payload': commodity_pressure_data,
        'version': '2.2.0-commodity-aware'
    }

# ========================================
# TRENDS
# ========================================

def get_israel_trends(days=30):
    """Return sparkline-ready trend data from Redis history."""
    try:
        cache = load_israel_cache()
        history = cache.get('history', {})
        if not history:
            return {'success': False, 'message': 'Building trend data...', 'days_collected': 0}

        dates = sorted(history.keys(), reverse=True)[:days]
        dates.reverse()

        trends = {
            'dates': [],
            'stability': [],
            'nis_rate': [],
            'tase': [],
            'conflict_score': [],
            'coalition_score': []
        }
        for d in dates:
            snap = history[d]
            trends['dates'].append(d)
            trends['stability'].append(snap.get('stability_score', 0))
            trends['nis_rate'].append(snap.get('nis_usd', 0))
            trends['tase'].append(snap.get('tase_value', 0))
            trends['conflict_score'].append(snap.get('conflict_score', 0))
            trends['coalition_score'].append(snap.get('coalition_score', 0))

        return {
            'success': True,
            'days_collected': len(dates),
            'trends': trends,
            'storage': 'redis' if _redis_available() else 'tmp_file'
        }
    except Exception as e:
        return {'success': False, 'message': str(e), 'days_collected': 0}

# ========================================
# API ENDPOINTS
# ========================================

CENTRAL_BANK_KEY = 'israel:central_bank:exit'


def read_central_bank_exit():
    """The central bank line for the governance card, or None. Information only."""
    try:
        prior = _redis_get(CENTRAL_BANK_KEY) if _redis_available() else None
        stories = []
        for url, name in central_bank.SEARCHES['israel']:
            stories += _parse_rss_articles(url, name, days=7, dated=True)
        card, stage = central_bank.build('israel', stories, prior)
        # 'leaving' is where every record starts. It is not stored, so that one failed
        # read of the store can't wipe out a successor that is already reported.
        if _redis_available() and stage and stage != prior and stage['stage'] != 'leaving':
            _redis_set(CENTRAL_BANK_KEY, stage, ex=400 * 24 * 3600)
        print('[Israel] Central bank line: %s (%d stories read)' % ((stage or {}).get('stage'), len(stories)))
        return card
    except Exception as e:
        print('[Israel] Central bank line skipped: %s' % str(e)[:120])
        return None


_CEASEFIRE_HELD = {}


def read_gaza_ceasefire():
    """The Gaza ceasefire line. One search, and the record stands when it fails."""
    prior = None
    try:
        prior = (_redis_get(gaza_ceasefire.KEY) if _redis_available() else None) or _CEASEFIRE_HELD.get('change')
        stories = _parse_rss_articles(gaza_ceasefire.SEARCH, 'Gaza ceasefire', days=7, dated=True)
        change = gaza_ceasefire.read(stories, prior)
        if change and change != prior and _redis_available():
            _redis_set(gaza_ceasefire.KEY, change, ex=400 * 24 * 3600)
        _CEASEFIRE_HELD['change'] = change
        card = gaza_ceasefire.card(change)
        print('[Israel] Gaza ceasefire: %s (%d stories read)' % (card['state'], len(stories)))
        return card
    except Exception as e:
        print('[Israel] Gaza ceasefire: the record stands (%s)' % str(e)[:120])
        return gaza_ceasefire.card(None)


def _window_numbers(conflict, knesset, strikes, stability):
    cycle = conflict.get('election_cycle') or {}
    return {
        'news stories read': conflict.get('news_story_count'),
        'strike events': strikes.get('event_count'),
        'high-severity events': conflict.get('high_severity_count'),
        'war stories': conflict.get('war_article_count'),
        'coalition stories': conflict.get('coalition_article_count'),
        'hostage-deal stories': conflict.get('hostage_article_count'),
        'opposition mentions': conflict.get('opposition_mentions'),
        'election mentions': conflict.get('elections_mentions'),
        'election signals': knesset.get('election_signal_count'),
        'dissolved-Knesset stories': (cycle.get('evidence_hits') or {}).get('dissolution', 0),
        'conflict score': conflict.get('conflict_score'),
        'coalition score': conflict.get('coalition_score'),
        'elections proximity': conflict.get('elections_proximity_score'),
        'government stage': cycle.get('state'),
        'stability score': stability.get('score'),
    }


def window_check(before, economic, tase, ceasefire_active):
    """Count the page again with the news window on, and log both sets of numbers.
    The page, its cache, its history and the election record are not touched."""
    try:
        conflict = scan_israel_conflict(days=7, check=True)
        conflict['ceasefire_active'] = ceasefire_active
        knesset, strikes = scan_knesset_news(check=True), fetch_acled_strikes(check=True)
        if not conflict.get('news_story_count'):
            print('[Israel] 7-day limit check: no news came back, so it runs again after the next scan')
            return
        after = _window_numbers(conflict, knesset, strikes,
                                calculate_israel_stability(economic, tase, conflict, knesset, strikes))
        for name in before:
            print('[Israel] 7-day limit check: %s: %s now, %s with the limit' % (name, before[name], after[name]))
        heads = [a['title'][:120] for a in conflict['articles']['elections'][:3] + conflict['articles']['hostage'][:3]
                 + (strikes.get('articles') or [])[:4]]
        for h in heads:
            print('[Israel] 7-day limit check: would show: %s' % h)
        _redis_set(NEWS_WINDOW_CHECK_KEY, {'at': datetime.now(timezone.utc).isoformat(), 'now': before,
                                           'with_limit': after, 'would_show': heads}, ex=60 * 24 * 3600)
    except Exception as e:
        print('[Israel] 7-day limit check failed (the page is not affected): %s' % str(e)[:120])
    finally:
        _TELEGRAM_HELD.clear()


def _start_window_check(before, economic, tase, ceasefire_active):
    if NEWS_WINDOW_LIVE or not _redis_available() or _redis_get(NEWS_WINDOW_CHECK_KEY):
        _TELEGRAM_HELD.clear()
        return
    threading.Thread(target=window_check, args=(before, economic, tase, ceasefire_active), daemon=True).start()


def scan_israel_stability():
    """Main Israel stability endpoint — runs all modules and returns full payload."""
    try:
        force_refresh = request.args.get('refresh', '').lower() == 'true'
        print(f"[Israel] Starting full scan (refresh={force_refresh})...")

        # Check cache unless forced refresh
        if not force_refresh and _redis_available():
            cached = _redis_get(REDIS_CACHE_KEY)
            if cached and cached.get('last_updated'):
                age = (datetime.now(timezone.utc) - datetime.fromisoformat(cached['last_updated'])).total_seconds()
                if age < CACHE_TTL_SECONDS:
                    print(f"[Israel] ✅ Returning cached data ({int(age/60)}m old)")
                    cached['from_cache'] = True
                    return jsonify(cached)

        # Run all modules
        economic  = fetch_nis_usd()
        tase      = fetch_tase_index()
        eis       = fetch_eis_etf()   # v1.0.0 — Financial Pulse Card (May 29 2026)
        conflict  = scan_israel_conflict(days=7)
        knesset   = scan_knesset_news()
        strikes   = fetch_acled_strikes()
        leadership = build_leadership_status(conflict, knesset)
        bank_exit = read_central_bank_exit()    # its stories stay out of every score
        ceasefire = read_gaza_ceasefire()
        conflict['ceasefire_active'] = ceasefire['active']
        stability = calculate_israel_stability(economic, tase, conflict, knesset, strikes)

        # Build canonical Financial Pulse Card payload (3 tiles + market_status)
        financial_pulse = build_israel_financial_pulse(economic, tase, eis)

        # Build today's history snapshot
        snapshot = {
            'stability_score': stability['score'],
            'nis_usd': economic.get('usd_to_ils', 0),
            'tase_value': tase.get('value', 0),
            'eis_value': eis.get('value', 0),    # v1.0.0 — Financial Pulse
            'conflict_score': conflict.get('conflict_score', 0),
            'coalition_score': conflict.get('coalition_score', 0),
            'hostage_articles': conflict.get('hostage_article_count', 0),
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        update_israel_history(snapshot)

        # Pull commodity pressure off stability (private handoff key from calc)
        commodity_pressure_for_response = stability.pop('_commodity_pressure_for_payload', None)

        payload = {
            'success': True,
            'stability': stability,
            'commodity_pressure': commodity_pressure_for_response,
            'economic': {
                'nis': economic,
                'tase': tase,
                'eis': eis,                          # v1.0.0 — Financial Pulse
            },
            'financial_pulse': financial_pulse,      # v1.0.0 canonical 3-tile card payload
            'conflict': {
                'score': conflict.get('conflict_score', 0),
                'coalition_score': conflict.get('coalition_score', 0),
                # v2.1.0 — new fields
                'elections_proximity_score': conflict.get('elections_proximity_score', 0),
                # Slice 1 — electoral cycle stage + decision freeze. Consumed by
                # the rhetoric layer (analysis) and the Israel stability page
                # (informational). Also read by the Lebanon/Gaza gate ladders so
                # a stall during a freeze is labelled PARKED, not FAILING.
                'election_cycle': conflict.get('election_cycle', {}),
                # v2.3.0 -- Palestinian financial access: lanes A-D plus C1
                # (security-force payroll, separated). Informational, unscored,
                # verified-state fields honestly unsensed. Steps 3-5 of the
                # build reference these field names, so they are the contract.
                'financial_access': conflict.get('financial_access', {}),
                'opposition_mentions': conflict.get('opposition_mentions', 0),
                'elections_mentions': conflict.get('elections_mentions', 0),
                'opposition_articles': conflict.get('articles', {}).get('opposition', [])[:6],
                'elections_articles': conflict.get('articles', {}).get('elections', [])[:6],
                # Other content
                'war_articles': conflict.get('articles', {}).get('war', [])[:8],
                'coalition_articles': conflict.get('articles', {}).get('coalition', [])[:5],
                'hostage_articles': conflict.get('articles', {}).get('hostage', [])[:5],
                'bennett_articles': conflict.get('articles', {}).get('bennett', [])[:4],     # legacy, kept for backward compat
                'ceasefire_active': ceasefire['active'],
                'gaza_ceasefire': ceasefire,          # Dec 28 2026 -- its own source (gaza_ceasefire.py)
                'high_severity_count': conflict.get('high_severity_count', 0),
                'bennett_mentions': conflict.get('bennett_mentions', 0)                       # legacy, kept for backward compat
            },
            'strikes': {
                'source': strikes.get('source'),
                'event_count': strikes.get('event_count', 0),
                'events': strikes.get('events', [])[:50],
                'articles': strikes.get('articles', [])[:10],
                'acled_available': strikes.get('acled_available', False),
                'acled_note': strikes.get('acled_note', '')
            },
            'knesset': {
                'coalition': knesset.get('coalition_data', {}),
                'election_signal_count': knesset.get('election_signal_count', 0),
                'election_signals': knesset.get('election_signals', []),
                'articles': knesset.get('articles', [])[:10]
            },
            'leadership': leadership,
            # v2.4.0 -- 26th Knesset seats + path arithmetic (provisional until
            # certified), and the date the leadership grid was last reviewed.
            'election_results': build_election_results(),
            'leadership_reviewed': POLITICAL_FIGURES_REVIEWED,
            # v2.5.0 -- the sitting government: seats, confidence vote, budget clock.
            'government': build_government_status(),
            # Dec 28 2026 -- the central bank governor's early exit (central_bank.py).
            'central_bank': bank_exit,
            'all_articles': conflict.get('all_articles', [])[:30],
            'last_updated': datetime.now(timezone.utc).isoformat(),
            'version': '2.5.0-israel',
            'from_cache': False
        }

        # Cache the full payload — but only if TASE data is valid
        # If TASE is unavailable, use shorter TTL so it retries sooner
        tase_ok = payload.get('economic', {}).get('tase', {}).get('value') is not None
        cache_ttl = CACHE_TTL_SECONDS if tase_ok else 30 * 60  # 30 min retry if TASE failed
        if _redis_available():
            _redis_set(REDIS_CACHE_KEY, payload, ex=cache_ttl)
        if not tase_ok:
            print("[Israel] ⚠️ TASE unavailable — cache TTL set to 30min for retry")

        _start_window_check(_window_numbers(conflict, knesset, strikes, stability), economic, tase, ceasefire['active'])
        return jsonify(payload)

    except Exception as e:
        print(f"[Israel] ❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500


def api_israel_trends():
    """Sparkline trend data endpoint."""
    try:
        days = min(int(request.args.get('days', 30)), 90)
        return jsonify(get_israel_trends(days))
    except Exception as e:
        return jsonify({'success': False, 'message': str(e), 'days_collected': 0}), 500


def api_israel_leadership():
    """Leadership status badges — lightweight, no full scan."""
    return jsonify({
        'success': True,
        'figures': POLITICAL_FIGURES,
        'figures_reviewed': POLITICAL_FIGURES_REVIEWED,
        'election_results': build_election_results(),
        'coalition': COALITION_DATA,
        'government': build_government_status(),
        'last_updated': datetime.now(timezone.utc).isoformat()
    })


def api_israel_strikes():
    """Strike/incident data for heatmap."""
    try:
        data = fetch_acled_strikes()
        return jsonify({'success': True, **data})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


def robots():
    return "User-agent: *\nDisallow: /\n", 200, {'Content-Type': 'text/plain'}


def register_israel_stability_endpoints(flask_app):
    flask_app.add_url_rule('/scan-israel-stability', view_func=scan_israel_stability, methods=['GET'])
    flask_app.add_url_rule('/api/israel-trends', view_func=api_israel_trends, methods=['GET'])
    flask_app.add_url_rule('/api/israel-leadership', view_func=api_israel_leadership, methods=['GET'])
    flask_app.add_url_rule('/api/israel-strikes', view_func=api_israel_strikes, methods=['GET'])
    flask_app.add_url_rule('/robots.txt', view_func=robots)
    print("[Israel Stability] ✅ Routes registered")
