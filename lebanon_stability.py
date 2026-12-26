"""
Lebanon Stability v4.0.0 -- served by the Middle East backend (app.py)

CHANGELOG v4.0.0 (Dec 26 2026):
- MOVED: this file used to be its own small Flask app on its own Render
  service (lebanon-stability-backend). It is now a module like every other
  country: app.py calls register_lebanon_stability_endpoints(app).
- ONE READER OF THE NEWS: one refresh every 4 hours on the background leader,
  plus one when a visitor opens the page and the data is over 30 minutes old.
  A Redis lock keeps two servers from refreshing at the same time.
- FIXED: the daily history now has its own Redis key. It used to sit inside
  the payload key, which every refresh overwrote, so /api/lebanon-trends was
  always empty.
- The old service still starts from this file until it is deleted. It only
  READS the saved data there (see the bottom of this file).

CHANGELOG v2.9.0:
- FIXED: Cache now uses Upstash Redis (persistent!) instead of /tmp (ephemeral)
- FIXED: Expanded Hezbollah activity keyword matchingstability 
- FIXED: Currency 24h change now compares to yesterday's cached rate
- FIXED: beautifulsoup4 import moved to top level with graceful fallback
- ADDED: /api/bey-flights stub endpoint for future Aviation Edge integration

Tracks:
- Currency collapse (LBP/USD)
- Bond yields (Eurobonds)
- Hezbollah activity
- Gold reserves valuation
- Political stability
"""

from flask import jsonify, request
import requests
import json
import os
import time
import re
import threading
from datetime import datetime, timezone, timedelta

# Optional: BeautifulSoup for bond scraping
try:
    from bs4 import BeautifulSoup
    BS4_AVAILABLE = True
except ImportError:
    BS4_AVAILABLE = False
    print("[WARNING] beautifulsoup4 not installed - bond scraping will use fallback")

# Telegram signal source (v3.0.0)
try:
    from telegram_signals import fetch_telegram_signals
    TELEGRAM_AVAILABLE = True
    print("[Lebanon] ✅ Telegram signals module loaded")
except ImportError:
    TELEGRAM_AVAILABLE = False
    print("[Lebanon] ⚠️ Telegram signals not available (telegram_signals.py not found)")

# ========================================
# CONFIGURATION
# ========================================

# Upstash Redis (persistent cache - replaces /tmp file!)
UPSTASH_URL = os.environ.get('UPSTASH_REDIS_REST_URL') or os.environ.get('UPSTASH_REDIS_URL')
UPSTASH_TOKEN = os.environ.get('UPSTASH_REDIS_REST_TOKEN') or os.environ.get('UPSTASH_REDIS_TOKEN')

REDIS_CACHE_KEY = 'lebanon_cache'                    # the whole page answer
REDIS_HISTORY_KEY = 'lebanon_stability:history'     # {date: snapshot}, 90 days, for the trend lines
REDIS_REFRESH_LOCK = 'lebanon_stability:refreshing'

REFRESH_INTERVAL_SECONDS = 4 * 3600   # the background read
REVALIDATE_SECONDS = 30 * 60          # a visitor finds data older than this -> refresh behind them
REFRESH_LOCK_SECONDS = 15 * 60        # a refresh takes about 2 minutes; the lock clears itself

# The old lebanon-stability-backend service only reads what the Middle East
# backend saves. It never scans, so the news is read once, not twice.
READ_ONLY = os.environ.get('RENDER_SERVICE_NAME') == 'lebanon-stability-backend'

# ========================================
# GOLD PRICE FETCHING (CASCADING FALLBACK)
# ========================================

def fetch_gold_goldprice_org():
    """Try GoldPrice.org JSON endpoint (FREE, no auth required)"""
    try:
        print("[Gold Price] Trying GoldPrice.org...")
        
        url = "https://data-asg.goldprice.org/dbXRates/USD"
        
        response = requests.get(url, timeout=10, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
        if response.status_code != 200:
            print(f"[Gold Price] GoldPrice.org HTTP error: {response.status_code}")
            return None
        
        data = response.json()
        
        if 'items' in data and len(data['items']) > 0:
            price = float(data['items'][0].get('xauPrice', 0))
            
            if price > 1000 and price < 10000:
                print(f"[Gold Price] ✅ GoldPrice.org: ${price:.2f}/oz")
                
                return {
                    'price': round(price, 2),
                    'currency': 'USD',
                    'unit': 'troy_oz',
                    'source': 'GoldPrice.org',
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }
        
        return None
        
    except Exception as e:
        print(f"[Gold Price] GoldPrice.org error: {str(e)[:100]}")
        return None


def fetch_gold_price():
    """
    Fetch spot gold price with fallback
    Returns price per troy ounce in USD
    """
    print("[Gold Price] Starting cascade...")
    
    # Try GoldPrice.org
    result = fetch_gold_goldprice_org()
    if result:
        return result
    
    # Fallback estimate
    print("[Gold Price] ❌ All APIs failed, using fallback estimate")
    
    fallback_price = 2750
    
    return {
        'price': fallback_price,
        'currency': 'USD',
        'unit': 'troy_oz',
        'source': 'Estimated',
        'estimated': True,
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'note': 'Approximate - gold APIs unavailable'
    }


def calculate_lebanon_gold_reserves():
    """
    Calculate current market value of Lebanon's gold reserves
    
    Lebanon holds 286.8 metric tons (9.22 million troy oz)
    Returns current USD valuation based on spot gold price
    """
    try:
        print("[Lebanon Gold] Calculating reserve value...")
        
        LEBANON_GOLD_TONS = 286.8
        TROY_OZ_PER_METRIC_TON = 32150.7466
        
        total_troy_oz = LEBANON_GOLD_TONS * TROY_OZ_PER_METRIC_TON
        
        print(f"[Lebanon Gold] Holdings: {LEBANON_GOLD_TONS} tons = {total_troy_oz:,.0f} troy oz")
        
        gold_price_data = fetch_gold_price()
        
        if gold_price_data:
            price_per_oz = gold_price_data['price']
            
            total_value_usd = total_troy_oz * price_per_oz
            total_value_billions = total_value_usd / 1_000_000_000
            
            LEBANON_GDP_BILLIONS = 20
            gdp_percentage = (total_value_billions / LEBANON_GDP_BILLIONS) * 100
            
            print(f"[Lebanon Gold] Value: ${total_value_billions:.1f}B @ ${price_per_oz:.2f}/oz")
            
            return {
                'tons': LEBANON_GOLD_TONS,
                'troy_ounces': int(total_troy_oz),
                'price_per_oz': price_per_oz,
                'total_value_usd': int(total_value_usd),
                'total_value_billions': round(total_value_billions, 1),
                'display_value': f"${total_value_billions:.1f}B",
                'gdp_percentage': int(gdp_percentage),
                'source': gold_price_data.get('source', 'Unknown'),
                'last_updated': gold_price_data.get('timestamp', ''),
                'estimated': gold_price_data.get('estimated', False),
                'rank_middle_east': 2,
                'protected_by_law': True,
                'law_year': 1986,
                'held_since': '1960s',
                'note': '60% in Beirut vaults, 40% in USA'
            }
        
        print("[Lebanon Gold] Using estimated value (price fetch failed)")
        
        return {
            'tons': LEBANON_GOLD_TONS,
            'troy_ounces': int(total_troy_oz),
            'total_value_billions': 45,
            'display_value': '~$40-50B',
            'estimated': True,
            'note': 'Value estimated - gold price unavailable',
            'rank_middle_east': 2,
            'protected_by_law': True
        }
        
    except Exception as e:
        print(f"[Lebanon Gold] ❌ Error: {str(e)}")
        
        return {
            'tons': 286.8,
            'display_value': '~$40-50B',
            'estimated': True,
            'error': str(e)[:100]
        }

# ========================================
# CURRENCY FETCHING
# ========================================

def fetch_lebanon_currency():
    """Fetch LBP/USD rate with 24h change from cache"""
    try:
        print("[Lebanon Currency] Fetching LBP/USD...")
        
        url = "https://open.exchangerate-api.com/v6/latest/USD"
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            current_rate = data.get('rates', {}).get('LBP')
            
            if current_rate:
                print(f"[Lebanon Currency] ✅ Current USD/LBP: {current_rate:,.0f}")
                
                # v2.9.0: Compare to yesterday's cached rate for real 24h change
                yesterday_rate = current_rate  # Default: no change
                try:
                    history = load_lebanon_history()
                    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
                    cached_yesterday = history.get(yesterday, {})
                    if cached_yesterday.get('currency_rate', 0) > 0:
                        yesterday_rate = cached_yesterday['currency_rate']
                        print(f"[Lebanon Currency] Yesterday's rate from cache: {yesterday_rate:,.0f}")
                except Exception as cache_err:
                    print(f"[Lebanon Currency] Cache lookup failed (using current as baseline): {str(cache_err)[:80]}")
                
                # Calculate actual change
                if yesterday_rate > 0:
                    estimated_change = ((current_rate - yesterday_rate) / yesterday_rate) * 100
                else:
                    estimated_change = 0
                
                if estimated_change > 0.1:
                    trend = "weakening"
                    pressure = "SELLING"
                elif estimated_change < -0.1:
                    trend = "strengthening"
                    pressure = "BUYING"
                else:
                    trend = "stable"
                    pressure = "NEUTRAL"
                
                return {
                    'usd_to_lbp': current_rate,
                    'official_rate': 1500,
                    'devaluation_pct': ((current_rate - 1500) / 1500) * 100,
                    'last_updated': data.get('time_last_update_utc', ''),
                    'source': 'ExchangeRate-API',
                    'change_24h': round(estimated_change, 2),
                    'trend': trend,
                    'pressure': pressure,
                    'yesterday_rate': yesterday_rate
                }
        
        print("[Lebanon Currency] Using estimated rate")
        return {
            'usd_to_lbp': 90000,
            'official_rate': 1500,
            'devaluation_pct': ((90000 - 1500) / 1500) * 100,
            'source': 'Estimated',
            'last_updated': datetime.now(timezone.utc).isoformat(),
            'change_24h': 0,
            'trend': 'stable',
            'pressure': 'NEUTRAL'
        }
        
    except Exception as e:
        print(f"[Lebanon Currency] ❌ Error: {str(e)[:200]}")
        return None

# ========================================
# BOND SCRAPING
# ========================================

def scrape_lebanon_bonds():
    """
    Enhanced Lebanon bond/debt tracking (v2.9.1)
    
    Tracks yield, bond price (cents/$), restructuring status,
    and debt-related news via Google News RSS.
    """
    try:
        print("[Lebanon Bonds] Starting enhanced scan...")
        
        # ── 1. Try to scrape yield from WorldGovernmentBonds.com ──
        bond_yield = None
        yield_source = 'Estimated'
        
        if BS4_AVAILABLE:
            try:
                url = "https://www.worldgovernmentbonds.com/country/lebanon/"
                response = requests.get(url, timeout=10, headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                })
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    # Look for yield data in the page
                    for elem in soup.find_all(['td', 'span', 'div']):
                        text = elem.get_text().strip()
                        match = re.search(r'(\d+\.?\d+)\s*%', text)
                        if match:
                            val = float(match.group(1))
                            if 10 <= val <= 200:  # Reasonable range for Lebanon
                                bond_yield = val
                                yield_source = 'WorldGovernmentBonds.com'
                                print(f"[Lebanon Bonds] ✅ WGB yield: {bond_yield}%")
                                break
            except Exception as e:
                print(f"[Lebanon Bonds] WGB scrape failed: {str(e)[:80]}")
        
        # Fallback: try Investing.com
        if bond_yield is None and BS4_AVAILABLE:
            try:
                url = "https://www.investing.com/rates-bonds/lebanon-10-year-bond-yield"
                response = requests.get(url, timeout=10, headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                })
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    value_elem = soup.find('span', {'data-test': 'instrument-price-last'})
                    if value_elem:
                        text = value_elem.get_text().strip()
                        match = re.search(r'(\d+\.?\d*)', text)
                        if match:
                            val = float(match.group(1))
                            if 10 <= val <= 200:
                                bond_yield = val
                                yield_source = 'Investing.com'
                                print(f"[Lebanon Bonds] ✅ Investing.com yield: {bond_yield}%")
            except Exception as e:
                print(f"[Lebanon Bonds] Investing.com failed: {str(e)[:80]}")
        
        # Final fallback
        if bond_yield is None:
            bond_yield = 45.0
            yield_source = 'Estimated'
            print("[Lebanon Bonds] Using fallback yield: 45.0%")
        
        # ── 2. Default timeline ──
        default_date = datetime(2020, 3, 9, tzinfo=timezone.utc)
        days_in_default = (datetime.now(timezone.utc) - default_date).days
        
        # ── 3. Bond price from cache comparison ──
        # Track the price trend via cached yield data
        yesterday_yield = bond_yield
        try:
            history = load_lebanon_history()
            yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
            cached = history.get(yesterday, {})
            if cached.get('bond_yield', 0) > 0:
                yesterday_yield = cached['bond_yield']
        except:
            pass
        
        yield_change = round(bond_yield - yesterday_yield, 1)
        if yield_change > 0.5:
            yield_trend = 'rising'
            yield_arrow = '↑'
        elif yield_change < -0.5:
            yield_trend = 'falling'
            yield_arrow = '↓'
        else:
            yield_trend = 'stable'
            yield_arrow = '→'
        
        # ── 4. Restructuring news scanner ──
        restructuring_articles = []
        restructuring_keywords = [
            'Lebanon Eurobond restructuring',
            'Lebanon IMF program',
            'Lebanon creditors debt'
        ]
        
        for keyword in restructuring_keywords:
            try:
                import xml.etree.ElementTree as ET
                query = keyword.replace(' ', '+')
                ceid = f"{lang.upper()}-{gl}"
                url = f"https://news.google.com/rss/search?q={query}&hl={lang}&gl={gl}&ceid={ceid}"
                response = requests.get(url, timeout=10, headers={'User-Agent': 'Mozilla/5.0'})
                if response.status_code == 200:
                    root = ET.fromstring(response.content)
                    items = root.findall('.//item')
                    for item in items[:3]:
                        title_elem = item.find('title')
                        link_elem = item.find('link')
                        pub_elem = item.find('pubDate')
                        if title_elem is not None:
                            # Filter to last 30 days
                            include = True
                            pub_str = pub_elem.text if pub_elem is not None else ''
                            if pub_str:
                                try:
                                    from email.utils import parsedate_to_datetime
                                    pub_date = parsedate_to_datetime(pub_str)
                                    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
                                    if pub_date < cutoff:
                                        include = False
                                except:
                                    pass
                            if include:
                                restructuring_articles.append({
                                    'title': title_elem.text or '',
                                    'url': link_elem.text if link_elem is not None else '',
                                    'published': pub_str,
                                    'keyword': keyword
                                })
            except:
                continue
        
        # Deduplicate by title
        seen_titles = set()
        unique_articles = []
        for a in restructuring_articles:
            if a['title'] not in seen_titles:
                seen_titles.add(a['title'])
                unique_articles.append(a)
        restructuring_articles = unique_articles[:5]
        
        # ── 5. Determine restructuring status ──
        has_imf_news = any('imf' in a['title'].lower() for a in restructuring_articles)
        has_creditor_news = any('creditor' in a['title'].lower() or 'restructur' in a['title'].lower() for a in restructuring_articles)
        
        if has_imf_news and has_creditor_news:
            restructuring_status = 'Active Talks'
            restructuring_icon = '🟡'
        elif has_imf_news or has_creditor_news:
            restructuring_status = 'Early Stages'
            restructuring_icon = '🟠'
        else:
            restructuring_status = 'Stalled'
            restructuring_icon = '🔴'
        
        print(f"[Lebanon Bonds] Yield: {bond_yield}% | Default: {days_in_default}d | Restructuring: {restructuring_status}")
        print(f"[Lebanon Bonds] Found {len(restructuring_articles)} restructuring articles")
        
        return {
            'yield': bond_yield,
            'source': yield_source,
            'date': datetime.now(timezone.utc).isoformat(),
            'note': 'Distressed debt (defaulted March 2020)',
            # Enhanced fields (v2.9.1)
            'yield_change': yield_change,
            'yield_trend': yield_trend,
            'yield_arrow': yield_arrow,
            'default_date': '2020-03-09',
            'days_in_default': days_in_default,
            'eurobond_price_cents': 28.5,  # Latest known price — TODO: scrape dynamically
            'price_note': 'Last updated from market reports',
            'implied_recovery_pct': 28.5,
            'comparison': {
                'argentina_post_default': 35,
                'sri_lanka': 50,
                'venezuela': 8,
                'lebanon': 28.5
            },
            'restructuring': {
                'status': restructuring_status,
                'icon': restructuring_icon,
                'imf_target': 'End-2026',
                'gs_base_case': '28c recovery',
                'gs_bull_case': '40c recovery',
                'gs_bear_case': '17c recovery',
                'articles': restructuring_articles
            },
            'total_defaulted_debt_billions': 30,
            'litigation_deadline': '2025 (NY courts 5-year limit)'
        }
        
    except Exception as e:
        print(f"[Lebanon Bonds] ❌ Error: {str(e)[:200]}")
        return {
            'yield': 45.0,
            'source': 'Estimated',
            'date': datetime.now(timezone.utc).isoformat(),
            'note': 'Estimated - Lebanon defaulted March 2020',
            'yield_change': 0,
            'yield_trend': 'stable',
            'yield_arrow': '→',
            'default_date': '2020-03-09',
            'days_in_default': (datetime.now(timezone.utc) - datetime(2020, 3, 9, tzinfo=timezone.utc)).days,
            'restructuring': {
                'status': 'Unknown',
                'icon': '⚪'
            }
        }

# ========================================
# HEZBOLLAH ACTIVITY TRACKING
# ========================================

def track_hezbollah_activity(days=7):
    """Track Hezbollah rearmament indicators with expanded keyword matching"""
    try:
        print("[Hezbollah] Scanning activity...")

        keyword_sets = {
            'english': [
                'Hezbollah rearmament', 'Hezbollah weapons',
                'Israeli strike Lebanon', 'UNIFIL Lebanon',
                'Iran weapons Lebanon', 'Lebanon IDF operation',
                'Lebanon ceasefire', 'Lebanon war 2026',
                'Hezbollah rocket attack', 'Lebanon hostilities'
            ],
            'arabic': [
                'حزب الله لبنان', 'غارة إسرائيلية لبنان',
                'قصف لبنان', 'جنوب لبنان',
                'اليونيفيل لبنان'
            ],
            'hebrew': [
                'חיזבאללה לבנון', 'תקיפה לבנון',
                'צבא לבנון', 'רקטות חיזבאללה'
            ],
            'reddit': [
                'Lebanon war site:reddit.com',
                'Hezbollah site:reddit.com'
            ]
        }

        categorized_articles = {k: [] for k in keyword_sets}
        all_articles = []

        for category, keywords in keyword_sets.items():
            lang = 'ar' if category == 'arabic' else 'iw' if category == 'hebrew' else 'en'
            gl = 'IL' if category == 'hebrew' else 'US'
            for keyword in keywords:
                try:
                    query = keyword.replace(' ', '+')
                    url = f"https://news.google.com/rss/search?q={query}&hl=en&gl=US&ceid=US:en"

                    response = requests.get(url, timeout=10, headers={
                        'User-Agent': 'Mozilla/5.0'
                    })

                    if response.status_code == 200:
                        import xml.etree.ElementTree as ET

                        root = ET.fromstring(response.content)
                        items = root.findall('.//item')

                        for item in items[:5]:
                            title_elem = item.find('title')
                            link_elem = item.find('link')
                            pubDate_elem = item.find('pubDate')

                            if title_elem is not None:
                                include = True
                                pub_date_str = pubDate_elem.text if pubDate_elem is not None else ''
                                if pub_date_str:
                                    try:
                                        from email.utils import parsedate_to_datetime
                                        pub_date = parsedate_to_datetime(pub_date_str)
                                        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
                                        if pub_date < cutoff:
                                            include = False
                                    except:
                                        pass
                                if include:
                                    article = {
                                        'title': title_elem.text or '',
                                        'url': link_elem.text if link_elem is not None else '',
                                        'published': pub_date_str,
                                        'keyword': keyword
                                    }
                                    categorized_articles[category].append(article)
                                    all_articles.append(article)
                except:
                    continue

        # v2.9.0: Expanded keyword matching for more accurate scoring
        rearmament_keywords = [
            'rearm', 'weapon', 'missile', 'rocket', 'arsenal', 'munition',
            'smuggl', 'arms transfer', 'military capabilit', 'drone',
            'precision guided', 'weapons depot', 'arms shipment', 'iranian supply'
        ]
        strike_keywords = [
            'strike', 'bomb', 'attack', 'shell', 'raid', 'airstrike',
            'operation', 'offensive', 'idf', 'incursion', 'bombardment',
            'targeted killing', 'air raid', 'military operation'
        ]

        rearmament_count = sum(1 for a in all_articles
            if any(kw in a['title'].lower() for kw in rearmament_keywords))
        strike_count = sum(1 for a in all_articles
            if any(kw in a['title'].lower() for kw in strike_keywords))

        activity_score = min((rearmament_count * 5 + strike_count * 3), 100)

        print(f"[Hezbollah] Rearmament mentions: {rearmament_count}, Strike mentions: {strike_count}")
        print(f"[Hezbollah] Activity score: {activity_score}/100")

        return {
            'articles': all_articles[:20],
            'articles_by_tab': {
                'english': categorized_articles['english'][:15],
                'arabic': categorized_articles['arabic'][:15],
                'hebrew': categorized_articles['hebrew'][:15],
                'reddit': categorized_articles['reddit'][:10],
            },
            'total_articles': len(all_articles),
            'rearmament_mentions': rearmament_count,
            'strike_mentions': strike_count,
            'activity_score': activity_score
        }

    except Exception as e:
        print(f"[Hezbollah] Error: {str(e)[:200]}")
        return {
            'articles': [],
            'total_articles': 0,
            'rearmament_mentions': 0,
            'strike_mentions': 0,
            'activity_score': 0
        }
"""
Lebanon Security Situation Scanner v3.0.0
New module for lebanon_stability.py

Adds dynamic scanning for:
1. Israeli Military Presence (tiered)
2. Ceasefire Status (dynamic, replaces hardcoded True)
3. UNIFIL Status
4. Hezbollah Leadership Status

Paste this ENTIRE block into lebanon_stability.py
ABOVE the existing calculate_lebanon_stability() function.
"""

# ========================================
# SECURITY SITUATION SCANNER (v3.0.0)
# ========================================

# Israeli military presence tier keywords
ISRAEL_PRESENCE_TIERS = {
    # Hybrid schema (v3.4.0):
    #   actor_keywords    — at least one must match (Israeli actor)
    #   location_keywords — at least one must match (Lebanon location)
    #   activity_keywords — at least one must match (the actual activity)
    #   threshold         — minimum number of articles meeting all 3 groups
    # An article triggers a tier only if it contains keywords from ALL THREE groups.
    # The tier triggers only if at least `threshold` articles match.
    # Highest matching tier wins.
    'full_invasion': {
        'actor_keywords': [
            'idf', 'israeli forces', 'israeli army', 'israeli military',
            'israel ', 'israeli ',
        ],
        'location_keywords': [
            'lebanon', 'beirut', 'litani', 'bekaa',
        ],
        'activity_keywords': [
            'full ground invasion', 'full scale invasion',
            'invades lebanon', 'invasion of lebanon',
            'major ground offensive', 'large-scale invasion',
            'multi-division invasion', 'pushes north of litani',
            'crosses litani', 'crossing the litani',
            # Hebrew
            'פלישה מלאה', 'פלישה רחבת היקף',
            # Arabic
            'غزو شامل', 'اجتياح بري واسع',
        ],
        'threshold': 2,  # Conservative — full invasion needs strong signal
        'level': 5,
        'label': 'Full Ground Invasion',
        'color': '#7f1d1d',
        'badge_color': '#450a0a',
        'description': 'Large-scale IDF ground offensive across southern Lebanon, advancing past Litani'
    },
    'occupation_5_points': {
        'actor_keywords': [
            'idf', 'israeli forces', 'israeli army', 'israeli military',
            'israel ', 'israeli ', 'israel air force',
            'avichay adraee', 'adraee',
            'israel kills', 'israel strikes', 'israel says',
            'israel hits', 'israel responds',
            # Hebrew
            'צה״ל', 'צבא ישראל', 'אדרעי',
            # Arabic
            'الجيش الإسرائيلي', 'إسرائيل', 'أدرعي',
        ],
        'location_keywords': [
            'southern lebanon', 'south lebanon', 'south of lebanon',
            'in lebanon', 'across lebanon', 'lebanese town',
            "lebanon's", 'lebanon,', 'lebanon ',
            # specific towns/areas in current ops
            'bint jbeil', 'beirut suburbs', 'bekaa', 'litani',
            'maroun al-ras', 'maroun al ras', 'aitaroun',
            'beaufort', 'shebaa', 'mount dov',
            'ayta ash-shab', 'ayta ash shab',
            'khiam', 'nabatieh', 'tyre', 'sidon',
            'jabal blat', 'labbouneh',
            # Hebrew
            'דרום לבנון', 'לבנון',
            # Arabic
            'جنوب لبنان', 'لبنان',
        ],
        'activity_keywords': [
            # Demolitions / structural ops
            'demolish', 'demolishes', 'demolition', 'demolitions',
            'wiped out', 'destruction', 'destroyed', 'destroying',
            'dismantles', 'dismantled', 'dismantling',
            # Evacuation / displacement orders
            'evacuation orders', 'evacuation order', 'evacuation warning',
            'displacement orders', 'displacement order',
            'evacuate', 'evacuating', 'evacuation',
            # Strikes/attacks despite ceasefire (occupation tell)
            'despite ceasefire', 'strikes despite', 'attacks despite',
            'continues to operate', 'continued strikes', 'daily strikes',
            'post-ceasefire strikes', 'ceasefire violations',
            # Occupation language
            'occupation', 'occupies', 'occupy', 'occupied',
            'remains in', 'remain in', 'will stay', 'staying in',
            'stationed in', 'continued presence', 'indefinite occupation',
            # 5-points specific
            'five points', 'five posts', 'five strategic',
            'five hilltops', 'five positions',
            'security zone', 'yellow line', 'buffer zone',
            'forward defense line', 'forward defense posture',
            # Tunnel / weapons / ground ops
            'tunnel network', 'tunnel operation', 'uncovers',
            'finds weapons', 'finds over', 'targets hit',
            'launches strike', 'launches largest strike',
            'struck buildings', 'strikes hezbollah', 'kills hezbollah',
            'air force strikes', 'airstrikes on',
            # Adraee evacuation orders
            'arabic spokesperson',
            # Annexation talk
            'annex', 'occupy or annex', 'annexation',
            # Divisions deployed during March-April 2026 escalation
            '36th division', '91st division', '98th division',
            '146th division', '162nd division',
            'five divisions', 'multiple divisions',
            # Specific named operations / ground actions in this state
            'bint jbeil battle', 'fighting in bint jbeil',
            'khiam fighting', 'battle of khiam',
            'rab el thalathine', 'qaouzah',
            # Hebrew activity verbs
            'הריסה', 'הריסת', 'תקיפ', 'פינוי', 'כיבוש', 'אזור ביטחון',
            # Arabic activity verbs
            'هدم', 'تدمير', 'قصف', 'إخلاء', 'احتلال', 'المنطقة العازلة',
        ],
        'threshold': 3,  # 3+ articles meeting all 3 groups = solid signal
        'level': 4,
        'label': 'Occupation (5 Points + Buffer Zone)',
        'color': '#dc2626',
        'badge_color': '#991b1b',
        'description': 'IDF retains 5 strategic positions in southern Lebanon with active buffer zone, ongoing strikes and demolitions despite ceasefire'
    },
    'active_ground_ops': {
        'actor_keywords': [
            'idf', 'israeli forces', 'israeli army', 'israeli military',
            'israel ', 'israeli ',
        ],
        'location_keywords': [
            'lebanon', 'southern lebanon', 'south lebanon', 'litani',
            'bekaa', 'border',
        ],
        'activity_keywords': [
            'ground operation', 'ground troops', 'operating inside',
            'ground incursion', 'ground forces', 'ground maneuver',
            'troops in lebanon', 'troops inside', 'forces inside',
            'soldiers in lebanon', 'soldiers killed in lebanon',
            'idf casualties', 'armored vehicles', 'tank',
            'tunnel operation', 'engineering',
            # Hebrew
            'פעולה קרקעית', 'כוחות יבשתיים',
            # Arabic
            'عملية برية', 'جنود إسرائيليون',
        ],
        'threshold': 2,
        'level': 3,
        'label': 'Active Ground Operations',
        'color': '#ea580c',
        'badge_color': '#9a3412',
        'description': 'IDF conducting active ground operations in southern Lebanon border zone'
    },
    'limited_incursions': {
        'actor_keywords': [
            'idf', 'israeli forces', 'israeli army', 'israeli military',
            'israel ', 'israeli ', 'special forces', 'commando',
        ],
        'location_keywords': [
            'lebanon', 'southern lebanon', 'south lebanon', 'border',
        ],
        'activity_keywords': [
            'cross border raid', 'limited incursion', 'brief incursion',
            'commando raid', 'targeted raid', 'crossed border',
            'border skirmish', 'special operation',
        ],
        'threshold': 1,
        'level': 2,
        'label': 'Limited Incursions',
        'color': '#f59e0b',
        'badge_color': '#92400e',
        'description': 'Periodic IDF cross-border raids and special operations'
    },
    'no_presence': {
        # Fallback tier — no keywords needed; reached when no other tier triggers
        'actor_keywords': [],
        'location_keywords': [],
        'activity_keywords': [],
        'threshold': 999,  # never triggers via matching; only via fallback
        'level': 1,
        'label': 'No Ground Presence',
        'color': '#10b981',
        'badge_color': '#065f46',
        'description': 'No reported IDF ground forces inside Lebanon'
    }
}

# Ceasefire status keywords
CEASEFIRE_KEYWORDS = {
    'collapsed': [
        'ceasefire collapsed', 'ceasefire broken', 'ceasefire violated',
        'ceasefire ended', 'ceasefire over', 'end of ceasefire',
        'ceasefire falls apart', 'no longer ceasefire',
        'resumed hostilities lebanon', 'resumed fighting lebanon',
        'war resumes lebanon', 'full scale war lebanon israel',
        'israel breaks ceasefire lebanon', 'ceasefire dead',
        'ceasefire in tatters', 'ceasefire crumbled',
        'strikes beirut', 'bombing beirut', 'airstrikes beirut',
        'strikes lebanon', 'bombing lebanon', 'airstrikes lebanon',
        'israel strikes beirut', 'israel bombs beirut',
        'israel strikes lebanon', 'israel bombs lebanon',
        'beirut evacuation warning', 'beirut evacuation order',
        'heavy price lebanon', 'death toll lebanon',
        'killed in israeli', 'killed in air attacks lebanon',
        'killed in strikes lebanon', 'bekaa strikes',
        'bekaa air attacks', 'bekaa bombing',
        'southern lebanon strikes', 'southern lebanon bombardment',
        'idf operation lebanon resumed', 'israel resumes operations lebanon',
        'warns lebanon heavy price',
        # Hebrew
        'הפסקת אש קרסה', 'הפסקת האש הופרה',
        'חידוש לחימה בלבנון', 'תקיפות בביירות',
        'הפצצות בלבנון',
        # Arabic
        'انهيار وقف إطلاق النار', 'انتهاك وقف النار',
        'قصف بيروت', 'غارات على لبنان',
        'ضربات إسرائيلية لبنان',
    ],
    'deteriorating': [
        'ceasefire violations', 'ceasefire under strain',
        'ceasefire shaky', 'ceasefire fragile', 'ceasefire tested',
        'ceasefire at risk', 'threatens ceasefire',
        'ceasefire breaches', 'repeated violations',
        'ceasefire hanging by thread', 'despite ceasefire',
        'ceasefire increasingly fragile',
        'violations on all sides', 'concerned over ceasefire',
        'ceasefire violations on all sides',
        'both sides violating', 'ceasefire not holding',
        'ceasefire undermined', 'erosion of ceasefire',
    ],
    'holding': [
        'ceasefire holds', 'ceasefire holding', 'ceasefire intact',
        'ceasefire maintained', 'respecting ceasefire',
        'ceasefire in place', 'calm along border',
        'ceasefire stable', 'ceasefire observed',
    ]
}

# UNIFIL status keywords
UNIFIL_KEYWORDS = {
    'withdrawn': [
        'unifil withdrawn', 'unifil leaves', 'unifil departed',
        'unifil pullout complete', 'unifil withdrawal complete',
        'peacekeepers left lebanon', 'unifil mission ended',
    ],
    'withdrawing': [
        'unifil withdrawing', 'unifil drawdown', 'unifil pullout',
        'unifil withdrawal', 'unifil leaving', 'unifil departure',
        'unifil reduces', 'unifil scaling down',
        'peacekeepers withdrawing', 'unifil mandate expires',
        'unifil end of mission', 'unifil scheduled departure',
    ],
    'under_attack': [
        'unifil attacked', 'unifil hit', 'unifil struck',
        'unifil bunker hit', 'unifil base attacked',
        'unifil shelled', 'unifil personnel injured',
        'unifil peacekeepers killed', 'unifil casualties',
        'unifil convoy attacked', 'fired on unifil',
        'unifil position struck', 'attack on peacekeepers',
        'unifil targeted', 'unifil under fire',
        'peacekeepers wounded', 'peacekeepers hurt',
        'peacekeepers injured', 'peacekeepers critically',
        'un peacekeepers wounded', 'un peacekeepers hurt',
        'un peacekeepers injured', 'missile attack peacekeepers',
        'strike wounds unifil', 'strike wounds peacekeepers',
        'israeli strike unifil', 'israeli strike peacekeepers',
        'condemns attack peacekeepers', 'condemns attack unifil',
        # Hebrew
        'כוח יוניפיל הותקף', 'שומרי שלום נפצעו',
        # Arabic
        'هجوم على يونيفيل', 'إصابة جنود حفظ السلام',
        'قصف مواقع يونيفيل',
    ],
    'operational': [
        'unifil patrol', 'unifil operational', 'unifil monitoring',
        'unifil presence', 'unifil mandate renewed',
        'unifil deployed', 'unifil blue line',
    ]
}

# Hezbollah leadership database
HEZBOLLAH_LEADERSHIP = {
    'naim_qassem': {
        'name': 'Naim Qassem',
        'title': 'Secretary-General',
        'title_ar': 'الأمين العام',
        'since': '2024-10-29',
        'note': 'Replaced Hassan Nasrallah after assassination Sep 27, 2024. Declared "marked target" by Israel Defense Minister Katz Mar 2, 2026. Lebanese govt considering legal action.',
        'keywords_alive': ['naim qassem speech', 'qassem statement', 'qassem addresses',
                           'qassem says', 'qassem warns', 'qassem vows',
                           'hezbollah leader says', 'hezbollah chief',
                           'qassem marked target', 'qassem targeted',
                           # Arabic
                           'نعيم قاسم يخطب', 'كلمة نعيم قاسم', 'الأمين العام لحزب الله',
                           # Hebrew
                           'נעים קאסם נאום', 'נעים קאסם הצהרה'],
        'keywords_killed': ['naim qassem killed', 'qassem assassinated', 'qassem dead',
                            'qassem eliminated', 'hezbollah leader killed',
                            'hezbollah secretary general killed',
                            # Arabic
                            'مقتل نعيم قاسم', 'اغتيال نعيم قاسم', 'نعيم قاسم قتل',
                            'مقتل أمين عام حزب الله',
                            # Hebrew
                            'נעים קאסם חוסל', 'נעים קאסם נהרג',
                            'מנהיג חיזבאללה חוסל', 'מנהיג חיזבאללה נהרג'],
        'keywords_unknown': ['qassem whereabouts', 'qassem missing', 'qassem unconfirmed'],
    },
    'hashem_safieddine': {
        'name': 'Hashem Safieddine',
        'title': 'Former Head of Executive Council',
        'title_ar': 'رئيس المجلس التنفيذي',
        'since': None,
        'confirmed_status': 'killed',
        'note': 'Killed in an Israeli strike in Beirut in early October 2024; Hezbollah confirmed it on Oct 23, 2024. Was the expected successor to Nasrallah.',
        'keywords_alive': ['safieddine alive', 'safieddine speech', 'safieddine statement',
                           'safieddine appears', 'safieddine resurfaces'],
        'keywords_killed': ['safieddine killed', 'safieddine dead', 'safieddine eliminated',
                            'safieddine assassinated', 'safieddine struck'],
        'keywords_unknown': ['safieddine fate', 'safieddine status unknown', 'safieddine missing',
                             'safieddine unconfirmed'],
    },
    'hussein_makled': {
        'name': 'Hussein Makled',
        'title': 'Intelligence Chief',
        'title_ar': 'رئيس جهاز الاستخبارات',
        'since': None,
        'confirmed_status': 'killed',
        'note': 'Killed in IDF overnight strike in Beirut, Mar 2, 2026. Headed Hezbollah intelligence HQ. Responsible for intel collection and assessments on IDF.',
        'keywords_alive': ['makled alive', 'makled statement'],
        'keywords_killed': ['makled killed', 'hussein makled killed', 'hezbollah intel chief killed',
                            'hezbollah intelligence killed', 'makled eliminated',
                            'مقتل حسين مكلد', 'رئيس استخبارات حزب الله قتل'],
        'keywords_unknown': ['makled status'],
    },
    'mohammad_raad': {
        'name': 'Mohammad Raad',
        'title': 'Head of Parliamentary Faction',
        'title_ar': 'رئيس كتلة الوفاء للمقاومة',
        'since': None,
        'confirmed_status': 'alive',
        'note': 'Reports of death on March 2, 2026 were false. Remains head of the Loyalty to the Resistance Bloc (in post Dec 2026). Son was killed in previous war.',
        'keywords_alive': ['raad alive', 'raad speech', 'raad parliament', 'raad statement',
                           'raad votes', 'raad attends', 'raad appears'],
        'keywords_killed': ['mohammad raad killed', 'raad killed', 'hezbollah parliament killed',
                            'raad eliminated', 'raad dead',
                            'مقتل محمد رعد', 'رعد قتل'],
        'keywords_unknown': ['raad status', 'raad unconfirmed'],
    },
    'abu_hussein_raab': {
        'name': 'Abu Hussein Raab',
        'title': 'Nasr Unit Commander',
        'title_ar': 'قائد وحدة النصر',
        'since': None,
        'confirmed_status': 'killed',
        'note': 'Killed in targeted IDF strike, Mar 8-9, 2026. Commanded Hezbollah Nasr Unit. Confirmed by Israeli Defense Minister.',
        'keywords_alive': ['nasr unit commander', 'nasr unit active'],
        'keywords_killed': ['abu hussein raab killed', 'nasr unit commander killed',
                            'nasr commander eliminated', 'raab killed',
                            'مقتل قائد وحدة النصر'],
        'keywords_unknown': ['nasr unit status', 'nasr commander unknown'],
    },
    'ibrahim_aqil_successor': {
        'name': 'Radwan Force Commander',
        'title': 'Radwan Force (Elite Unit)',
        'title_ar': 'قائد قوة الرضوان',
        'since': None,
        'note': 'Ibrahim Aqil killed Sep 2024 along with ~20 Radwan commanders. Successor identity unclear. Unit retains operational capability.',
        'keywords_alive': ['radwan force commander', 'new radwan commander',
                           'radwan force operations', 'radwan force active'],
        'keywords_killed': ['radwan commander killed', 'radwan force decimated',
                            'radwan force destroyed', 'radwan leadership eliminated'],
        'keywords_unknown': ['radwan force status', 'radwan commander unknown',
                             'radwan force reorganizing'],
    },
    'fuad_shukr_successor': {
        'name': 'Senior Military Commander',
        'title': 'Military Operations Chief',
        'title_ar': 'رئيس العمليات العسكرية',
        'since': None,
        'note': 'Fuad Shukr killed Jul 2024. Abu Ali Tabatabai (successor) killed Nov 2025. Deep leadership vacuum in military command.',
        'keywords_alive': ['hezbollah military chief', 'hezbollah military commander',
                           'hezbollah military operations'],
        'keywords_killed': ['hezbollah commander killed', 'senior hezbollah military killed',
                            'hezbollah military chief eliminated'],
        'keywords_unknown': ['hezbollah military command uncertain', 'hezbollah command structure',
                             'hezbollah reorganizing military'],
    }
}


def scan_security_situation(days=7):
    """
    Scan news for Lebanon security situation indicators.
    Returns structured data for:
    - Israeli military presence tier
    - Ceasefire status
    - UNIFIL status
    - Hezbollah leadership status

    Uses Google News RSS (same pattern as existing Hezbollah activity tracker).
    """
    import xml.etree.ElementTree as ET

    print("[Security Situation] Starting scan...")

    # ── 1. Gather articles ──
    search_queries = [
        # Military / security
        'Israel ground troops Lebanon',
        'IDF operation southern Lebanon',
        # ── NEW: Civil unrest / protests ──
        'Lebanon protests demonstrations 2026',
        'Lebanon street protests political',
        'Lebanon civil unrest demonstrations Beirut',
        'Lebanon anti-government protest',
        'Lebanon economic protest march',
        'Lebanon parliament protest',
        'ceasefire Lebanon Israel',
        'UNIFIL Lebanon',
        'UNIFIL attacked OR wounded peacekeepers Lebanon',
        'Hezbollah leadership',
        'Naim Qassem',
        'Lebanon border Israel military',
        'IDF buffer zone Lebanon',
        'Lebanon ceasefire violated OR collapsed OR broken',
        'IDF evacuation warning Lebanon OR Beirut',
        'Avichay Adraee Lebanon warning',
        'Israel strikes Beirut OR Bekaa OR southern Lebanon',
        'Ron Arad Lebanon',
        'Israel warns residents evacuate Lebanon',
    ]

    all_articles = []
    for query in search_queries:
        try:
            time.sleep(2)  # Rate limit courtesy — avoid Google News blocking
            q = query.replace(' ', '+')
            url = f"https://news.google.com/rss/search?q={q}&hl=en&gl=US&ceid=US:en"
            response = requests.get(url, timeout=10, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            })
            if response.status_code == 200:
                root = ET.fromstring(response.content)
                items = root.findall('.//item')

                for item in items[:8]:
                    title_elem = item.find('title')
                    link_elem = item.find('link')
                    pub_elem = item.find('pubDate')

                    if title_elem is not None:
                        include = True
                        pub_str = pub_elem.text if pub_elem is not None else ''
                        if pub_str:
                            try:
                                from email.utils import parsedate_to_datetime
                                pub_date = parsedate_to_datetime(pub_str)
                                cutoff = datetime.now(timezone.utc) - timedelta(days=days)
                                if pub_date < cutoff:
                                    include = False
                            except:
                                pass

                        if include:
                            all_articles.append({
                                'title': title_elem.text or '',
                                'url': link_elem.text if link_elem is not None else '',
                                'published': pub_str,
                                'query': query
                            })
        except Exception as e:
            print(f"[Security Situation] RSS error for '{query}': {str(e)[:80]}")
            continue

    print(f"[Security Situation] Gathered {len(all_articles)} articles from Google News RSS")

    # ── Telegram signals (v3.0.0) ──
    if TELEGRAM_AVAILABLE:
        try:
            telegram_messages = fetch_telegram_signals(hours_back=48)
            if telegram_messages:
                all_articles.extend(telegram_messages)
                print(f"[Security Situation] ✅ Added {len(telegram_messages)} Telegram messages (total: {len(all_articles)})")
            else:
                print(f"[Security Situation] ⚠️ No Telegram messages returned")
        except Exception as e:
            print(f"[Security Situation] ❌ Telegram error: {str(e)[:100]}")
    else:
        print(f"[Security Situation] Telegram signals not available — using RSS only")

    # Build combined text corpus for matching
    all_titles_lower = ' '.join(a['title'].lower() for a in all_articles)

    # ── 2. Israeli Military Presence (v3.4.0 — hybrid actor+location+activity matcher) ──
    # An article matches a tier only if it contains keywords from ALL THREE groups.
    # The tier triggers if at least `threshold` distinct articles match.
    # We walk tiers from highest level to lowest; the first tier to trigger wins.
    israel_presence = ISRAEL_PRESENCE_TIERS['no_presence'].copy()
    israel_presence['indicators'] = []
    israel_presence['matched_keywords'] = []

    def _article_matches_tier(article_title_lower, tier):
        """True if title contains at least one keyword from each of the 3 groups."""
        actor_kws    = tier.get('actor_keywords', [])
        location_kws = tier.get('location_keywords', [])
        activity_kws = tier.get('activity_keywords', [])
        # Empty group lists are treated as "no requirement" (fallback tier safety)
        has_actor    = (not actor_kws)    or any(kw in article_title_lower for kw in actor_kws)
        has_location = (not location_kws) or any(kw in article_title_lower for kw in location_kws)
        has_activity = (not activity_kws) or any(kw in article_title_lower for kw in activity_kws)
        return has_actor and has_location and has_activity

    for tier_key in ['full_invasion', 'occupation_5_points', 'active_ground_ops', 'limited_incursions']:
        tier = ISRAEL_PRESENCE_TIERS[tier_key]
        threshold = tier.get('threshold', 1)
        matched_articles = []
        for a in all_articles:
            title_lower = (a.get('title') or '').lower()
            if _article_matches_tier(title_lower, tier):
                matched_articles.append(a)
        if len(matched_articles) >= threshold:
            # Build indicators (capped at 5 for UI)
            indicators = []
            for a in matched_articles[:5]:
                indicators.append({
                    'title':     a['title'][:120],
                    'url':       a['url'],
                    'published': a.get('published', '')
                })
            israel_presence = {
                'level':       tier['level'],
                'label':       tier['label'],
                'color':       tier['color'],
                'badge_color': tier['badge_color'],
                'description': tier['description'],
                'matched_articles_count': len(matched_articles),
                'threshold':   threshold,
                'indicators':  indicators,
            }
            print(f"[Security Situation] {tier_key}: {len(matched_articles)} articles matched (threshold {threshold}) — TIER TRIGGERED")
            break  # Highest tier wins
        else:
            print(f"[Security Situation] {tier_key}: {len(matched_articles)} articles matched (threshold {threshold}) — not enough to trigger")

    print(f"[Security Situation] Israeli presence: {israel_presence['label']} (level {israel_presence['level']})")

    # ── 3. Ceasefire Status ──
    ceasefire_scores = {'collapsed': 0, 'deteriorating': 0, 'holding': 0}
    ceasefire_indicators = []

    for status, keywords in CEASEFIRE_KEYWORDS.items():
        for kw in keywords:
            if kw in all_titles_lower:
                ceasefire_scores[status] += 1
                for a in all_articles:
                    if kw in a['title'].lower():
                        ceasefire_indicators.append({
                            'status': status,
                            'phrase': kw,
                            'title': a['title'][:120],
                            'url': a['url']
                        })
                        break

    # Determine ceasefire status (highest score wins, with priority weighting)
    if ceasefire_scores['collapsed'] >= 2 or (ceasefire_scores['collapsed'] >= 1 and ceasefire_scores['holding'] == 0):
        ceasefire_status = 'collapsed'
        ceasefire_label = 'Collapsed'
        ceasefire_color = '#dc2626'
        ceasefire_icon = '💥'
        ceasefire_active = False
    elif ceasefire_scores['deteriorating'] >= 2 or (ceasefire_scores['deteriorating'] >= 1 and ceasefire_scores['holding'] == 0):
        ceasefire_status = 'deteriorating'
        ceasefire_label = 'Deteriorating'
        ceasefire_color = '#ea580c'
        ceasefire_icon = '⚠️'
        ceasefire_active = False  # No bonus if deteriorating
    elif ceasefire_scores['holding'] >= 1:
        ceasefire_status = 'holding'
        ceasefire_label = 'Holding'
        ceasefire_color = '#10b981'
        ceasefire_icon = '✅'
        ceasefire_active = True
    else:
        # Default: if active ground ops or invasion detected, ceasefire is collapsed
        if israel_presence['level'] >= 3:
            ceasefire_status = 'collapsed'
            ceasefire_label = 'Collapsed'
            ceasefire_color = '#dc2626'
            ceasefire_icon = '💥'
            ceasefire_active = False
        else:
            ceasefire_status = 'unknown'
            ceasefire_label = 'Unknown'
            ceasefire_color = '#6b7280'
            ceasefire_icon = '❓'
            ceasefire_active = False  # Conservative: no bonus if unknown

    print(f"[Security Situation] Ceasefire: {ceasefire_label} (scores: {ceasefire_scores})")

    # ── 4. UNIFIL Status ──
    unifil_scores = {'withdrawn': 0, 'withdrawing': 0, 'under_attack': 0, 'operational': 0}
    unifil_indicators = []

    for status, keywords in UNIFIL_KEYWORDS.items():
        for kw in keywords:
            if kw in all_titles_lower:
                unifil_scores[status] += 1
                for a in all_articles:
                    if kw in a['title'].lower():
                        unifil_indicators.append({
                            'status': status,
                            'phrase': kw,
                            'title': a['title'][:120],
                            'url': a['url']
                        })
                        break

    if unifil_scores['withdrawn'] >= 1:
        unifil_status = 'withdrawn'
        unifil_label = 'Withdrawn'
        unifil_color = '#6b7280'
        unifil_icon = '🚫'
    elif unifil_scores['under_attack'] >= 1:
        unifil_status = 'under_attack'
        unifil_label = 'Under Attack'
        unifil_color = '#dc2626'
        unifil_icon = '🔴'
    elif unifil_scores['withdrawing'] >= 1:
        unifil_status = 'withdrawing'
        unifil_label = 'Withdrawing'
        unifil_color = '#f59e0b'
        unifil_icon = '⏳'
    else:
        unifil_status = 'operational'
        unifil_label = 'Operational'
        unifil_color = '#10b981'
        unifil_icon = '🟢'

    print(f"[Security Situation] UNIFIL: {unifil_label} (scores: {unifil_scores})")

    # ── 5. Hezbollah Leadership ──
    leadership_results = {}

    for key, leader in HEZBOLLAH_LEADERSHIP.items():
        status = 'unknown'
        status_label = 'STATUS UNKNOWN'
        status_color = '#6b7280'
        matched_indicator = None

        # Check for confirmed status override (analyst-verified intel)
        if leader.get('confirmed_status') == 'killed':
            status = 'killed'
            status_label = 'KILLED'
            status_color = '#dc2626'

        # Check killed from news (highest priority)
        for kw in leader['keywords_killed']:
            if kw in all_titles_lower:
                status = 'killed'
                status_label = 'KILLED'
                status_color = '#dc2626'
                for a in all_articles:
                    if kw in a['title'].lower():
                        matched_indicator = {'phrase': kw, 'title': a['title'][:120], 'url': a['url']}
                        break
                break

        # Then check alive
        if status == 'unknown':
            for kw in leader['keywords_alive']:
                if kw in all_titles_lower:
                    status = 'alive'
                    status_label = 'ACTIVE'
                    status_color = '#10b981'
                    for a in all_articles:
                        if kw in a['title'].lower():
                            matched_indicator = {'phrase': kw, 'title': a['title'][:120], 'url': a['url']}
                            break
                    break

        # A checked 'alive' stands when no headline speaks either way, so the
        # badge does not contradict the note under it.
        if status == 'unknown' and leader.get('confirmed_status') == 'alive':
            status = 'alive'
            status_label = 'ACTIVE'
            status_color = '#10b981'

        leadership_results[key] = {
            'name': leader['name'],
            'title': leader['title'],
            'title_ar': leader['title_ar'],
            'since': leader['since'],
            'note': leader['note'],
            'status': status,
            'status_label': status_label,
            'status_color': status_color,
            'indicator': matched_indicator
        }

        print(f"[Security Situation] {leader['name']}: {status_label}")

    # ── 6. Build response ──
    result = {
        'israeli_presence': israel_presence,
        'ceasefire': {
            'status': ceasefire_status,
            'label': ceasefire_label,
            'color': ceasefire_color,
            'icon': ceasefire_icon,
            'active': ceasefire_active,
            'scores': ceasefire_scores,
            'indicators': ceasefire_indicators[:5],
            'original_ceasefire_date': '2024-11-27',
        },
        'unifil': {
            'status': unifil_status,
            'label': unifil_label,
            'color': unifil_color,
            'icon': unifil_icon,
            'scores': unifil_scores,
            'indicators': unifil_indicators[:5],
            'mandate_note': 'Mandate ends Dec 31, 2026. The Security Council (Dec 18, 2026) allowed limited tasks during a drawdown that finishes at the end of 2027.',
        },
        'hezbollah_leadership': leadership_results,
        'total_articles_scanned': len(all_articles),
        'scan_timestamp': datetime.now(timezone.utc).isoformat()
    }

    print(f"[Security Situation] ✅ Scan complete")
    return result
    
# ========================================
# STABILITY CALCULATION
# ========================================

def calculate_lebanon_stability(currency_data, bond_data, hezbollah_data, security_data=None):
    """
    Calculate Lebanon stability score (0-100)
    
    v2.9.1 RECALIBRATED:
    - Currency: penalizes RATE OF CHANGE, not absolute level (cap -15)
    - Bonds: reduced cap to -10 (default is priced in since 2020)
    - NEW: Ceasefire bonus +8
    - NEW: Humanitarian floor -5 (chronic crisis baseline)
    - President +10, Election +5, Hezbollah 0 to -20 unchanged
    """
    
    base_score = 50
    
    print("[Lebanon Stability] Calculating score (v2.9.1 recalibrated)...")
    
    # ── Currency: rate of CHANGE, not absolute level ──
    # Lebanon's 5900% devaluation is structural, not an ongoing shock.
    # Penalize based on whether it's getting worse.
    currency_impact = 0
    if currency_data:
        current_rate = currency_data.get('usd_to_lbp', 89500)
        change_24h = abs(currency_data.get('change_24h', 0))
        
        if change_24h > 5:
            currency_impact = 15   # Rapid deterioration
        elif change_24h > 2:
            currency_impact = 10   # Moderate deterioration
        elif change_24h > 0.5:
            currency_impact = 5    # Slow drift
        else:
            currency_impact = 2    # Stable (still some drag — it's Lebanon)
        
        print(f"[Lebanon Stability] Currency impact: -{currency_impact} (24h change: {change_24h:.2f}%)")
    
    # ── Bonds: reduced weight — default priced in since 2020 ──
    bond_impact = 0
    if bond_data:
        bond_yield = bond_data.get('yield', 0)
        if bond_yield > 80:
            bond_impact = 10       # Extreme distress
        elif bond_yield > 40:
            bond_impact = 7        # Severe (current ~45%)
        elif bond_yield > 20:
            bond_impact = 4        # Elevated
        else:
            bond_impact = 2        # Recovering
        print(f"[Lebanon Stability] Bond impact: -{bond_impact} (yield: {bond_yield}%)")
    
    # ── Hezbollah activity (unchanged) ──
    hezbollah_impact = 0
    if hezbollah_data:
        activity_score = hezbollah_data.get('activity_score', 0)
        hezbollah_impact = (activity_score / 100) * 20
        print(f"[Lebanon Stability] Hezbollah impact: -{hezbollah_impact:.1f}")
    
    # ── Presidential bonus ──
    presidential_bonus = 10
    president_elected_date = datetime(2025, 1, 9, tzinfo=timezone.utc)
    days_with_president = (datetime.now(timezone.utc) - president_elected_date).days
    
    # ── Election proximity bonus ──
    election_bonus = 0
    # Parliament extended its term to May 2028 (vote of Mar 9, 2026; upheld Apr 7). No polling day
    # is set: the 10th is a placeholder for the month, so pages must show 'due May 2028', not a day.
    election_date = datetime(2028, 5, 10, tzinfo=timezone.utc)
    days_until_election = (election_date - datetime.now(timezone.utc)).days
    
    if 0 <= days_until_election <= 90:
        election_bonus = 5
    
    # ── Ceasefire bonus (v3.0.0 — dynamic!) ──
    if security_data and 'ceasefire' in security_data:
        ceasefire_active = security_data['ceasefire'].get('active', False)
        ceasefire_status = security_data['ceasefire'].get('status', 'unknown')
    else:
        ceasefire_active = False
        ceasefire_status = 'unknown'
    
    if ceasefire_active:
        ceasefire_bonus = 8
    elif ceasefire_status == 'deteriorating':
        ceasefire_bonus = 3  # Partial credit — still somewhat restraining
    else:
        ceasefire_bonus = 0  # Collapsed or unknown — no bonus
    
    # ── Israeli ground presence penalty (v3.3.0 — expanded ladder) ──
    # Ladder: L5 full invasion, L4 occupation/5 points, L3 active ops, L2 incursions, L1 none
    ground_ops_penalty = 0
    if security_data and 'israeli_presence' in security_data:
        presence_level = security_data['israeli_presence'].get('level', 1)
        if presence_level >= 5:
            ground_ops_penalty = 18  # Full invasion
        elif presence_level >= 4:
            ground_ops_penalty = 13  # Occupation / 5 points + buffer zone
        elif presence_level >= 3:
            ground_ops_penalty = 10  # Active ground ops
        elif presence_level >= 2:
            ground_ops_penalty = 5   # Limited incursions
    
    # ── UNIFIL penalty (v3.0.0) ──
    unifil_penalty = 0
    if security_data and 'unifil' in security_data:
        unifil_status_val = security_data['unifil'].get('status', 'operational')
        if unifil_status_val == 'withdrawn':
            unifil_penalty = 8
        elif unifil_status_val == 'under_attack':
            unifil_penalty = 6
        elif unifil_status_val == 'withdrawing':
            unifil_penalty = 4
    
    # ── NEW: Humanitarian floor ──
    # Chronic crisis drag: power, water, healthcare, brain drain
    humanitarian_drag = -5

    # ── Civil unrest / protest penalty (v3.2.0) ──
    # Lebanon street protests are a leading indicator of political collapse
    protest_penalty = 0
    if security_data and 'protest_signals' in security_data:
        protest_level = security_data['protest_signals'].get('level', 0)
        if protest_level >= 3:
            protest_penalty = 12   # Mass protests — systemic signal
        elif protest_level >= 2:
            protest_penalty = 7    # Significant demonstrations
        elif protest_level >= 1:
            protest_penalty = 3    # Scattered protests — watch signal
        print(f"[Lebanon Stability] Protest penalty: -{protest_penalty} (level {protest_level})")

    # ── Rhetoric penalty (v3.1.0) ──
    RHETORIC_PENALTY = {0: 0, 1: -2, 2: -5, 3: -10, 4: -18, 5: -25}
    rhetoric_penalty = 0
    try:
        from rhetoric_tracker import RHETORIC_CACHE_KEY, cache_get
        rhetoric_cache = cache_get(RHETORIC_CACHE_KEY)
        if rhetoric_cache:
            theatre_level = rhetoric_cache.get('theatre_escalation_level', 0)
            rhetoric_penalty = RHETORIC_PENALTY.get(theatre_level, 0)
            print(f"[Lebanon Stability] Rhetoric penalty: {rhetoric_penalty} (level {theatre_level})")
    except Exception as e:
        print(f"[Lebanon Stability] Rhetoric penalty skipped: {e}")

    # ── Final score (v3.1.0 — includes rhetoric penalty) ──
    stability_score = (base_score 
                      - currency_impact 
                      - bond_impact 
                      - hezbollah_impact 
                      - ground_ops_penalty
                      - unifil_penalty
                      - protest_penalty
                      + presidential_bonus 
                      + election_bonus
                      + ceasefire_bonus
                      + humanitarian_drag
                      + rhetoric_penalty)
    
    stability_score = max(0, min(100, stability_score))
    stability_score = int(stability_score)
    
    # Risk level
    if stability_score >= 70:
        risk_level = "Stable"
        risk_color = "green"
    elif stability_score >= 40:
        risk_level = "Moderate Risk"
        risk_color = "yellow"
    elif stability_score >= 20:
        risk_level = "High Risk"
        risk_color = "orange"
    else:
        risk_level = "Critical"
        risk_color = "red"
    
    # Trend — smarter logic (v3.0.0)
    trend = "stable"
    if security_data and security_data.get('israeli_presence', {}).get('level', 1) >= 3:
        trend = "worsening"
    elif security_data and security_data.get('ceasefire', {}).get('status') == 'collapsed':
        trend = "worsening"
    elif hezbollah_data and hezbollah_data.get('activity_score', 0) > 50:
        trend = "worsening"
    elif currency_data and currency_data.get('change_24h', 0) > 2:
        trend = "worsening"
    elif days_until_election <= 90 and days_with_president > 180:
        trend = "improving"
    
    print(f"[Lebanon Stability] ✅ Score: {stability_score}/100 ({risk_level})")
    print(f"[Lebanon Stability] Components: base={base_score}, currency=-{currency_impact}, bonds=-{bond_impact}, hez=-{hezbollah_impact:.0f}, ground_ops=-{ground_ops_penalty}, unifil=-{unifil_penalty}, president=+{presidential_bonus}, election=+{election_bonus}, ceasefire=+{ceasefire_bonus}, humanitarian={humanitarian_drag}, rhetoric={rhetoric_penalty}")

    return {
        'score': stability_score,
        'risk_level': risk_level,
        'risk_color': risk_color,
        'trend': trend,
        'components': {
            'base': base_score,
            'currency_impact': -currency_impact,
            'bond_impact': -bond_impact,
            'hezbollah_impact': round(-hezbollah_impact, 1),
            'ground_ops_penalty': -ground_ops_penalty,
            'unifil_penalty': -unifil_penalty,
            'presidential_bonus': presidential_bonus,
            'election_bonus': election_bonus,
            'ceasefire_bonus': ceasefire_bonus,
            'humanitarian_drag': humanitarian_drag,
            'rhetoric_penalty': rhetoric_penalty
        },
        'days_with_president': days_with_president,
        'days_until_election': days_until_election,
        'ceasefire_active': ceasefire_active,
        'version': '3.1.0-rhetoric'
    }

# ========================================
# CACHE MANAGEMENT (Upstash Redis)
# ========================================

def _redis_available():
    """Check if Upstash Redis is configured"""
    return bool(UPSTASH_URL and UPSTASH_TOKEN)


def _redis_command(*parts):
    """One Upstash command. Returns its result; raises if Redis cannot be read,
    so "nothing saved" is never confused with "could not look"."""
    response = requests.post(
        UPSTASH_URL,
        headers={"Authorization": f"Bearer {UPSTASH_TOKEN}"},
        json=list(parts),
        timeout=5
    )
    body = response.json()
    if response.status_code != 200 or body.get('error'):
        raise RuntimeError(f"Upstash: {body.get('error') or response.status_code}")
    return body.get('result')


def _redis_get(key):
    """The saved value, or None when there is none or Redis cannot be read."""
    if not _redis_available():
        return None
    try:
        raw = _redis_command("GET", key)
        return json.loads(raw) if raw else None
    except Exception as e:
        print(f"[Lebanon Redis] GET error: {str(e)[:100]}")
        return None


def _redis_set(key, value):
    if not _redis_available():
        return False
    try:
        return _redis_command("SET", key, json.dumps(value)) == 'OK'
    except Exception as e:
        print(f"[Lebanon Redis] SET error: {str(e)[:100]}")
        return False


def load_lebanon_history():
    """{date: snapshot} for the last 90 days; {} when there is none."""
    return _redis_get(REDIS_HISTORY_KEY) or {}


def update_lebanon_history(currency_data, bond_data, hezbollah_data, stability_score, gold_data=None):
    """Write today's snapshot. Returns the number of days saved.

    If the saved history cannot be read, nothing is written: a failed read
    must never replace 90 days with one.
    """
    if not _redis_available():
        return 0
    try:
        raw = _redis_command("GET", REDIS_HISTORY_KEY)
        history = json.loads(raw) if raw else {}
    except Exception as e:
        print(f"[Lebanon] History not read, so not written: {str(e)[:100]}")
        return 0

    today = datetime.now(timezone.utc).date().isoformat()
    history[today] = {
        'currency_rate': currency_data.get('usd_to_lbp', 0) if currency_data else 0,
        'bond_yield': bond_data.get('yield', 0) if bond_data else 0,
        'hezbollah_activity': hezbollah_data.get('activity_score', 0) if hezbollah_data else 0,
        'stability_score': stability_score,
        'gold_price_per_oz': gold_data.get('price_per_oz', 0) if gold_data else 0,
        'gold_value_billions': gold_data.get('total_value_billions', 0) if gold_data else 0,
        'timestamp': datetime.now(timezone.utc).isoformat()
    }
    for old_date in sorted(history)[:-90]:      # keep the last 90 days
        del history[old_date]

    _redis_set(REDIS_HISTORY_KEY, history)
    print(f"[Lebanon] History updated for {today} ({len(history)} days)")
    return len(history)


def get_lebanon_trends(days=30):
    """Trend data for the page's small charts"""
    history = load_lebanon_history()
    if not history:
        return {
            'success': False,
            'message': 'Building trend data...',
            'days_collected': 0
        }

    dates = sorted(history)[-days:]

    def _series(field):
        return [history[d].get(field, 0) for d in dates]

    return {
        'success': True,
        'days_collected': len(dates),
        'trends': {
            'dates': dates,
            'currency': _series('currency_rate'),
            'bonds': _series('bond_yield'),
            'hezbollah': _series('hezbollah_activity'),
            'stability': _series('stability_score'),
            'gold_price': _series('gold_price_per_oz'),
            'gold_value': _series('gold_value_billions')
        },
        'storage': 'redis'
    }

# ========================================
# THE REFRESH
# ========================================

def _read_security_situation():
    """Scan the security situation; keep the last good read if the scan comes back empty or fails."""
    try:
        security_data = scan_security_situation(days=7)
        if security_data.get('total_articles_scanned', 0) > 0:
            return security_data
        print("[Lebanon] ⚠️ Security scan returned 0 articles -- keeping the last good read")
    except Exception as e:
        print(f"[Lebanon] ❌ Security scan failed: {str(e)[:150]}")
        security_data = None
    saved = (_redis_get(REDIS_CACHE_KEY) or {}).get('security_situation')
    return saved or security_data


def _build_lebanon_payload(security_data):
    """Read every source, score, save today's snapshot. Returns the page's answer."""
    currency_data = fetch_lebanon_currency()
    bond_data = scrape_lebanon_bonds()
    hezbollah_data = track_hezbollah_activity(days=30)
    try:
        gold_data = calculate_lebanon_gold_reserves()
    except Exception as e:
        print(f"[Lebanon] ❌ Gold failed: {str(e)[:100]}")
        gold_data = None

    stability = calculate_lebanon_stability(currency_data, bond_data, hezbollah_data, security_data)
    days_saved = update_lebanon_history(
        currency_data, bond_data, hezbollah_data, stability.get('score', 0), gold_data)

    return {
        'success': True,
        'stability': stability,
        'currency': currency_data,
        'bonds': bond_data,
        'hezbollah': hezbollah_data,
        'gold_reserves': gold_data,
        'security_situation': security_data,
        'government': {
            'has_president': True,
            'president': 'Joseph Aoun',
            'days_with_president': stability.get('days_with_president', 0),
            'president_elected_date': '2025-01-09',
            'parliamentary_election_date': '2028-05-10',
            'parliamentary_election_label': 'Due May 2028 (no date set)',
            'days_until_election': stability.get('days_until_election', 0)
        },
        'cache_status': {
            'storage': 'redis' if _redis_available() else 'none',
            'days_collected': days_saved,
            'persistent': _redis_available()
        },
        'last_updated': datetime.now(timezone.utc).isoformat(),
        'version': '3.0.0-lebanon'
    }


def _age_seconds(payload):
    """How old a saved answer is; None when it carries no readable time."""
    try:
        saved_at = datetime.fromisoformat(payload['last_updated'])
        return (datetime.now(timezone.utc) - saved_at).total_seconds()
    except (KeyError, TypeError, ValueError):
        return None


def _claim_refresh():
    """True if this server may refresh now. One refresh at a time across servers."""
    if READ_ONLY:
        return False
    if not _redis_available():
        return True
    try:
        return _redis_command("SET", REDIS_REFRESH_LOCK, "1", "NX", "EX", REFRESH_LOCK_SECONDS) == 'OK'
    except Exception as e:
        print(f"[Lebanon] Refresh lock could not be read, skipping this refresh: {str(e)[:100]}")
        return False


def _refresh_now():
    """Run one full refresh, if nobody else is running one."""
    if not _claim_refresh():
        return
    try:
        print("[Lebanon] Refresh started")
        payload = _build_lebanon_payload(_read_security_situation())
        _redis_set(REDIS_CACHE_KEY, payload)
        print(f"[Lebanon] ✅ Refresh complete: score {payload['stability'].get('score')}, "
              f"{payload['cache_status']['days_collected']} days of history")
    except Exception as e:
        print(f"[Lebanon] ❌ Refresh failed: {str(e)[:200]}")
    finally:
        if _redis_available():
            try:
                _redis_command("DEL", REDIS_REFRESH_LOCK)
            except Exception:
                pass    # the lock clears itself after REFRESH_LOCK_SECONDS


def _refresh_in_background():
    if not READ_ONLY:
        threading.Thread(target=_refresh_now, daemon=True, name='LebanonStabilityRefresh').start()


def _background_loop():
    """Keep the data under 4 hours old. Runs on the background leader only."""
    time.sleep(240)     # let the backend finish starting
    try:
        from instance_lock import my_turn as _my_turn
    except ImportError:
        _my_turn = lambda job: True   # no lock module: run (fail-open)
    while True:
        if not _my_turn('lebanon_stability_refresh'):
            continue
        # A visitor may have refreshed it already: wait out what is left.
        age = _age_seconds(_redis_get(REDIS_CACHE_KEY) or {})
        if age is not None and age < REFRESH_INTERVAL_SECONDS:
            time.sleep(max(60, REFRESH_INTERVAL_SECONDS - age))
            continue
        _refresh_now()
        time.sleep(REVALIDATE_SECONDS)

# ========================================
# API ENDPOINTS
# ========================================

def register_lebanon_stability_endpoints(app):
    """Register Lebanon's stability routes on a Flask app and start the background read."""

    @app.route('/scan-lebanon-stability', methods=['GET'])
    def scan_lebanon_stability():
        """The stability page's answer: always the saved one, refreshed behind the visitor.

        ?refresh=true asks for a refresh whatever the age. The answer is still
        the saved one; the new one is ready about two minutes later.
        """
        try:
            force = request.args.get('refresh', '').lower() == 'true'
            # An uptime monitor asks with HEAD. It checks that the page is up;
            # it must not set off a read of the news every half hour.
            is_visit = request.method != 'HEAD'

            saved = _redis_get(REDIS_CACHE_KEY)
            age = _age_seconds(saved or {})
            if saved and age is not None:
                if is_visit and (force or age > REVALIDATE_SECONDS):
                    _refresh_in_background()
                saved['from_cache'] = True
                saved['cache_age_minutes'] = int(age / 60)
                return jsonify(saved)

            if READ_ONLY or not is_visit:
                return jsonify({'success': False, 'error': 'No saved data yet'}), 503

            # Nothing saved at all: answer with a quick read, and run the full
            # one (security scan included) behind it.
            print("[Lebanon] Nothing saved -- quick read now, full read in the background")
            payload = _build_lebanon_payload(None)
            _refresh_in_background()
            return jsonify(payload)

        except Exception as e:
            print(f"[Lebanon] ❌ Error: {str(e)[:200]}")
            return jsonify({'success': False, 'error': str(e)[:200]}), 500

    @app.route('/api/lebanon-trends', methods=['GET'])
    def api_lebanon_trends():
        """Daily history for the page's small charts. ?days=30 (1 to 90)"""
        try:
            days = max(1, min(int(request.args.get('days', 30)), 90))
            return jsonify(get_lebanon_trends(days))
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)[:200], 'days_collected': 0}), 500

    if READ_ONLY:
        print("[Lebanon] Stability routes registered (read only)")
        return
    threading.Thread(target=_background_loop, daemon=True, name='LebanonStabilityBG').start()
    print("[Lebanon] ✅ Stability routes registered, one refresh every "
          f"{REFRESH_INTERVAL_SECONDS // 3600}h")


# ========================================
# THE OLD SERVICE (remove once lebanon-stability-backend is deleted)
# ========================================
# Its start command is `gunicorn lebanon_stability:app`, so this file must
# still offer an `app` there. It serves the same routes from the same saved
# data and scans nothing. On the Middle East backend this block does not run.
if READ_ONLY:
    os.environ['RHETORIC_SCAN_DISABLED'] = '1'
    from flask import Flask
    from flask_cors import CORS
    from rhetoric_tracker import register_rhetoric_endpoints
    from lebanon_humanitarian import register_humanitarian_endpoints
    from lebanon_events import register_events_endpoints

    app = Flask(__name__)
    CORS(app)
    register_rhetoric_endpoints(app)
    register_humanitarian_endpoints(app)
    register_events_endpoints(app)
    register_lebanon_stability_endpoints(app)

    @app.route('/', methods=['GET'])
    def home():
        return jsonify({
            'status': 'Retiring: read only',
            'moved_to': 'https://asifah-backend.onrender.com'
        })
