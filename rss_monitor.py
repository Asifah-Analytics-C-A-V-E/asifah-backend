"""
RSS Monitor for Asifah Analytics
Comprehensive RSS feed monitoring for Middle East intelligence

Version lives in RSS_MONITOR_VERSION below (v3.9.0, November 5, 2026).

v3.9.0 (Nov 5 2026) -- SOURCE CENSUS (claude/HANDOVER_2026-11-05_CENSUS_B16.md)
  The Oct 4 consolidation (v3.7.0) swapped Times of Israel and i24 from their
  Google News 'site:' queries to the papers' own feeds -- which block Render:
  Times of Israel 403 x1971, i24 returns an HTML challenge x1971. Both went
  dark on Oct 4 and stayed dark. Haaretz's feed path 404s and Ynet's has never
  returned one item in 2275 checks. Israel's first-party RSS was JPost alone.
  Rule adopted: a first-party feed that blocks a datacenter is replaced by its
  Google News 'site:' query -- a subset with some lag, but a working subset
  beats a complete feed that returns nothing. Rudaw (HTML challenge) likewise.
  baghdad_post dropped: 416 checks, never one item (the site is gone).

v3.8.0 (Nov 1 2026) -- ME audit (claude/ME_APP_AUDIT_2026-11-01.md):
  - Flight cache moved from /tmp to Redis (Upstash REST). /tmp is per instance:
    the standby instance had an empty cache, so its visitors saw "scan in
    progress" AND each of those requests launched an unlocked ~100-query
    Google News scan -- the double scanning instance_lock v1.1.0 was built to
    stop. Now only the leader's periodic thread scans; requests only read.
    /tmp is kept as a fallback when Redis is not configured.
  - Leader names current as of Nov 2026: Mojtaba Khamenei (Supreme Leader since
    Mar 2026), Israel Katz (Defence Minister), Eyal Zamir (IDF Chief of Staff).
    Gallant/Halevi retired. Generic titles narrowed ("Defense Minister" alone
    used to tag ANY country's defence minister as an Israeli leader quote).
  - Michel Issa relabelled: US Ambassador to Lebanon (was tagged Lebanese).

Monitors:
1. Leadership Rhetoric (MEMRI, Al-Manar, Iran Wire)

2. Israeli News Sources (Ynet, Times of Israel, JPost, i24NEWS, Haaretz)
3. Regional Arab News Sources (Arab News)
4. Airline Flight Disruptions — Redis-cached, leader-only refresh every 6h

Leaders monitored:
- Naim Qassem (Hizballah Secretary-General)
- Mojtaba Khamenei (Iran Supreme Leader, since Mar 2026)
- Abdul-Malik al-Houthi (Houthi leader)
- Israeli leadership (Netanyahu, Defence Minister Israel Katz, CoS Eyal Zamir)
"""

import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path
import threading
import json
import time
import re

# ── Feed health (Sep 27 2026) ─────────────────────────────────────────
# Every feed reports its own outcome, so a retired feed announces itself
# instead of quietly shrinking the corpus. Reuters Africa was dead for
# days before anyone read the log; these 35 feeds now keep their own
# history in Upstash. Import is optional: no module, no behaviour change.
try:
    from feed_health import record_fetch as _feed_record, feed_report as _feed_report
    _FEED_HEALTH = True
except ImportError:
    _feed_record = None
    _feed_report = None
    _FEED_HEALTH = False
    print("[RSS] feed_health not installed -- feed deaths will stay silent")


# ── v3.6.0 (Oct 4 2026) ONE version, ONE User-Agent ──────────────────
# Found by the standing rule adopted Oct 3: every .py we open gets a UA and
# version check. The Oct 3 sweep audited the five app.py files and MISSED
# this one, which is imported BY ME app.py -- so three spoofed Chrome strings
# survived in a module the audit had effectively walked past.
#
# Version drift here was the worse half. The docstring says v3.2.0 / February
# 2026, while the file itself documents v3.3.0 (April), v3.4.0 (May) and
# v3.5.0 (September). The flight-cancellations endpoint reported '3.2.0' to
# callers in four places. Seven months of releases, invisible from outside.
RSS_MONITOR_VERSION = '3.9.0'
RSS_USER_AGENT = (f'AsifahAnalytics-ME-RSS/{RSS_MONITOR_VERSION} '
                  f'(OSINT monitoring tool; +https://asifahanalytics.com)')


_BAD_XML_CHARS = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')
_BARE_AMP = re.compile(r'&(?!#?[A-Za-z0-9]+;)')


def _lenient_root(content):
    """v3.9.0: parse a feed, tolerating a BOM / blank line before <?xml,
    control characters and bare '&' -- the faults behind several census
    'ParseError' feeds. Still raises ET.ParseError on HTML block pages."""
    try:
        return ET.fromstring(content)
    except ET.ParseError:
        text = content.decode('utf-8', 'replace') if isinstance(content, bytes) else content
        text = _BAD_XML_CHARS.sub('', text.lstrip('\ufeff \r\n\t'))
        text = _BARE_AMP.sub('&amp;', text)
        return ET.fromstring(text.encode('utf-8'))


def get_feed_health_report():
    """Feed-by-feed status for /health. 'needs_attention' is the list to read."""
    if not _feed_report:
        return {'state': 'could_not_assess',
                'reason': 'feed_health module not installed'}
    return _feed_report('me')


# ========================================
# RSS FEEDS - LEADERSHIP & NEWS
# ========================================
LEADERSHIP_RSS_FEEDS = {
    'memri': 'https://news.google.com/rss/search?q=site:memri.org&hl=en&gl=US&ceid=US:en',
    'al_manar_en': 'https://news.google.com/rss/search?q=site:english.almanar.com.lb&hl=en&gl=US&ceid=US:en',
    'al_manar_ar': 'https://news.google.com/rss/search?q=site:almanar.com.lb&hl=ar&gl=LB&ceid=LB:ar',
    'iran_wire_en': 'https://iranwire.com/en/feed/',
    'iran_wire_fa': 'https://iranwire.com/fa/feed/',
}

# v3.7.0 (Oct 4 2026) -- SINGLE SOURCE OF TRUTH for Israeli feeds.
# app.py carried its own fetch_israel_news_rss() with a THIRD set of URLs for
# the same publishers. Which set a scan actually used depended on which target
# triggered it: _refresh_target('iran') reached these via fetch_all_rss(),
# _refresh_target('israel') reached app.py's copy. Two definitions, two
# behaviours, one publisher.
#
# Consolidated here, keeping the BETTER url in each case:
#   times_of_israel  Google News site: query  ->  the paper's own feed
#   i24news          Google News site: query  ->  the paper's own feed
# A Google 'site:' query returns only what Google has indexed, as a subset and
# with lag. The native feed is first-party and complete. Deduplicating toward
# the proxy would have been a quiet downgrade dressed as housekeeping.
#
# jpost_frontpage is NOT a duplicate of jpost. app.py pointed at
# /rssfeedsfrontpage.aspx and this file at /rssfeedsheadlines.aspx -- two
# genuinely different JPost feeds. Both kept; this is a coverage gain, not a
# dedupe.
ISRAELI_RSS_FEEDS = {
    'ynet': 'https://news.google.com/rss/search?q=site:ynetnews.com&hl=en&gl=US&ceid=US:en',
    'times_of_israel': 'https://news.google.com/rss/search?q=site:timesofisrael.com&hl=en&gl=US&ceid=US:en',
    'jpost': 'https://www.jpost.com/rss/rssfeedsheadlines.aspx',
    'jpost_frontpage': 'https://www.jpost.com/rss/rssfeedsfrontpage.aspx',
    'i24news': 'https://news.google.com/rss/search?q=site:i24news.tv&hl=en&gl=US&ceid=US:en',
    'haaretz': 'https://news.google.com/rss/search?q=site:haaretz.com&hl=en&gl=US&ceid=US:en',
}

# Regional Arab News Sources
REGIONAL_ARAB_RSS_FEEDS = {
    'arab_news': 'https://news.google.com/rss/search?q=site:arabnews.com+middle+east&hl=en&gl=US&ceid=US:en',
}

# Iraq-specific feeds — PMF, KRG, ISF, Iran-Iraq nexus
IRAQ_RSS_FEEDS = {
    # Kurdish / KRG — best English Iraq security coverage
    'rudaw':            'https://news.google.com/rss/search?q=site:rudaw.net+iraq&hl=en&gl=US&ceid=US:en',
    'kurdistan24':      'https://www.kurdistan24.net/en/rss.xml',
    # Iraqi English OSINT
    'shafaq_news':      'https://news.google.com/rss/search?q=site:shafaq.com+iraq&hl=en&gl=US&ceid=US:en',
    'nina_iraq':        'https://news.google.com/rss/search?q=site:ninanews.com&hl=en&gl=US&ceid=US:en',
    # PMF / militia activity — via Al-Monitor and MEMRI Iraq
    'almonitor_iraq':   'https://news.google.com/rss/search?q=site:al-monitor.com+iraq+PMF+OR+hashd&hl=en&gl=US&ceid=US:en',
    'memri_iraq':       'https://news.google.com/rss/search?q=site:memri.org+iraq&hl=en&gl=US&ceid=US:en',
    # US/CENTCOM Iraq ops
    'centcom_iraq':     'https://news.google.com/rss/search?q=CENTCOM+iraq+OR+%22US+forces+iraq%22&hl=en&gl=US&ceid=US:en',
    # Iran-Iraq nexus
    'iran_iraq_nexus':  'https://news.google.com/rss/search?q=iran+iraq+%22PMF%22+OR+%22Hashd%22+OR+%22Kata%27ib%22&hl=en&gl=US&ceid=US:en',
    # Kirkuk / disputed territories
    'kirkuk_now':       'https://news.google.com/rss/search?q=%22Kirkuk%22+OR+%22disputed+territories%22+iraq&hl=en&gl=US&ceid=US:en',
}

# ========================================
# v3.3.0 — Diplomatic + Journalist Signal Feeds (April 2026)
# These amplify the network by catching articles referencing key
# diplomats and first-mover journalists across the ME.
# All feeds use Google News RSS (proven-working pattern).
# ========================================
DIPLOMATIC_RSS_FEEDS = {
    # ── Barak Ravid (Axios, CNN, Channel 12) — first-mover OSINT journalist ──
    'ravid_general':        'https://news.google.com/rss/search?q=%22Barak+Ravid%22+Axios&hl=en&gl=US&ceid=US:en',
    'ravid_israel_iran':    'https://news.google.com/rss/search?q=%22Barak+Ravid%22+Israel+Iran&hl=en&gl=US&ceid=US:en',
    'ravid_hezbollah':      'https://news.google.com/rss/search?q=%22Barak+Ravid%22+Hezbollah+Lebanon&hl=en&gl=US&ceid=US:en',
    'ravid_ceasefire':      'https://news.google.com/rss/search?q=%22Barak+Ravid%22+ceasefire&hl=en&gl=US&ceid=US:en',
    'ravid_hebrew':         'https://news.google.com/rss/search?q=%22%D7%91%D7%A8%D7%A7+%D7%A8%D7%91%D7%99%D7%93%22&hl=iw&gl=IL&ceid=IL:iw',
    # ── US ME diplomatic corps ──
    'huckabee_israel':      'https://news.google.com/rss/search?q=%22Mike+Huckabee%22+ambassador+Israel&hl=en&gl=US&ceid=US:en',
    'barrack_diplomatic':   'https://news.google.com/rss/search?q=%22Tom+Barrack%22+ambassador+Lebanon+OR+Syria+OR+Turkey&hl=en&gl=US&ceid=US:en',
    'boulos_me':            'https://news.google.com/rss/search?q=%22Massad+Boulos%22+Lebanon+OR+%22Middle+East%22&hl=en&gl=US&ceid=US:en',
    # ── Israeli diplomatic voices ──
    'dermer_strategic':     'https://news.google.com/rss/search?q=%22Ron+Dermer%22+Israel+strategic&hl=en&gl=US&ceid=US:en',
    'leiter_ambassador':    'https://news.google.com/rss/search?q=%22Yechiel+Leiter%22+ambassador&hl=en&gl=US&ceid=US:en',
    # ── Lebanese diplomatic voices ──
    'issa_ambassador':      'https://news.google.com/rss/search?q=%22Michel+Issa%22+ambassador+Lebanon&hl=en&gl=US&ceid=US:en',
    'hamadeh_ambassador':   'https://news.google.com/rss/search?q=%22Nada+Hamadeh%22+ambassador&hl=en&gl=US&ceid=US:en',
    'karam_lebanon':        'https://news.google.com/rss/search?q=%22Simon+Karam%22+Lebanon&hl=en&gl=US&ceid=US:en',
}

# ========================================
# v3.4.0 — OPEC + Gulf Energy Signal Feeds (May 2026)
# ========================================
# Built around UAE's OPEC departure (May 1, 2026) and the Hormuz energy crisis.
# Captures: OPEC institutional signals, Saudi-UAE bilateral dynamics,
# Aramco / ADNOC infrastructure rhetoric, Hormuz / Fujairah chokepoint
# coverage, OPEC quota negotiations, and Gulf energy diplomacy.
#
# Pattern: Google News RSS for editorial coverage (proven-working),
# plus OPEC's institutional feed for first-party press releases.
# Serves: UAE, Saudi Arabia stability pages + GPI economic axis signals.
OPEC_GULF_RSS_FEEDS = {
    # ── OPEC institutional + cartel dynamics ──
    # Note: OPEC's direct RSS at opec.org/opec_web/en/feeds.htm has shifted URLs over time.
    # Using Google News site-search as a stable fallback that captures opec.org press releases.
    'opec_press':            'https://news.google.com/rss/search?q=site:opec.org+press+release+OR+statement&hl=en&gl=US&ceid=US:en',
    'opec_news':             'https://news.google.com/rss/search?q=%22OPEC%22+OR+%22OPEC%2B%22+OR+%22OPEC+plus%22&hl=en&gl=US&ceid=US:en',
    'opec_quotas':           'https://news.google.com/rss/search?q=OPEC+quota+OR+%22OPEC%2B+quota%22+OR+%22production+cut%22&hl=en&gl=US&ceid=US:en',

    # ── UAE OPEC departure + post-departure dynamics ──
    'uae_opec_exit':         'https://news.google.com/rss/search?q=%22UAE%22+OPEC+OR+%22United+Arab+Emirates%22+OPEC&hl=en&gl=US&ceid=US:en',
    'adnoc_news':            'https://news.google.com/rss/search?q=%22ADNOC%22+OR+%22Abu+Dhabi+National+Oil%22&hl=en&gl=US&ceid=US:en',

    # ── Saudi Arabia / Aramco infrastructure + KSA energy signals ──
    'saudi_opec':            'https://news.google.com/rss/search?q=%22Saudi+Arabia%22+OPEC+OR+%22Saudi%22+oil+production&hl=en&gl=US&ceid=US:en',
    'aramco_news':           'https://news.google.com/rss/search?q=%22Saudi+Aramco%22+OR+%22Aramco%22&hl=en&gl=US&ceid=US:en',
    'saudi_uae_bilateral':   'https://news.google.com/rss/search?q=%22Saudi%22+%22UAE%22+OR+%22Saudi-UAE%22+OR+%22MBS%22+%22MBZ%22&hl=en&gl=US&ceid=US:en',

    # ── Hormuz + Fujairah chokepoint coverage ──
    'hormuz_strait':         'https://news.google.com/rss/search?q=%22Strait+of+Hormuz%22+OR+%22Hormuz+blockade%22&hl=en&gl=US&ceid=US:en',
    'fujairah_pipeline':     'https://news.google.com/rss/search?q=%22Fujairah%22+OR+%22Habshan-Fujairah%22+pipeline&hl=en&gl=US&ceid=US:en',

    # ── Energy markets + Gulf oil pricing ──
    'gulf_oil_pricing':      'https://news.google.com/rss/search?q=%22Brent%22+OR+%22WTI%22+%22Gulf%22+OR+%22Middle+East%22+oil+price&hl=en&gl=US&ceid=US:en',
    'oilprice_gulf':         'https://news.google.com/rss/search?q=site:oilprice.com+OPEC+OR+UAE+OR+Saudi&hl=en&gl=US&ceid=US:en',

    # ── Al-Monitor Gulf editorial (regional analyst voice) ──
    'almonitor_gulf':        'https://news.google.com/rss/search?q=site:al-monitor.com+OPEC+OR+UAE+OR+Saudi+OR+Gulf&hl=en&gl=US&ceid=US:en',

    # ── Trump OPEC rhetoric (US-Gulf-OPEC nexus) ──
    'trump_opec':            'https://news.google.com/rss/search?q=%22Trump%22+OPEC+OR+%22Trump%22+%22oil+prices%22&hl=en&gl=US&ceid=US:en',
}

# ========================================
# FEED LANGUAGES — explicit, not guessed from the name
# ========================================
# Only non-English feeds need an entry. Anything absent is 'en'.
FEED_LANGUAGES = {
    'al_manar_ar':   'ar',
    'arab_news':     'ar',
    'iran_wire_fa':  'fa',
    'ravid_hebrew':  'he',   # hl=iw&gl=IL feed -- was silently tagged English
}

# ========================================
# v3.5.0 — US Press (Sep 20 2026)
# ========================================
# US papers covering foreign affairs. Distinct from the DIPLOMATIC feeds,
# which are Google News queries ABOUT named people -- these are first-party
# newsroom feeds.
#
# NOTE ON URLS: use the bare feed path. The link Rachel had in hand carried
# a ?_gl=... Google Analytics cross-domain linker token from her own browser
# session -- it has a timestamp in it, decays, and would have produced a feed
# that worked on day one and quietly died later.
US_PRESS_RSS_FEEDS = {
    'washington_sun': 'https://www.washingtonsun.com/index.rss',
}

# Combine all feeds
ALL_RSS_FEEDS = {**LEADERSHIP_RSS_FEEDS, **ISRAELI_RSS_FEEDS, **REGIONAL_ARAB_RSS_FEEDS, **DIPLOMATIC_RSS_FEEDS, **OPEC_GULF_RSS_FEEDS, **US_PRESS_RSS_FEEDS}


# ========================================
# LEADERSHIP NAMES (Multi-language)
# ========================================
LEADERSHIP_NAMES = {
    'naim_qassem': {
        'names': [
            'Naim Qassem', 'Naim Kassem', 'نعيم قاسم',
            'Sheikh Naim Qassem', 'Qassem'
        ],
        'titles': ['Secretary-General', 'Hezbollah leader', 'Hezbollah chief'],
        'organization': 'hezbollah'
    },
    'khamenei': {
        # Key kept (weights + downstream readers use it). Since Mar 2026 the
        # Supreme Leader is Mojtaba Khamenei; bare 'Khamenei' now means him.
        'names': [
            'Mojtaba Khamenei', 'Ayatollah Mojtaba Khamenei', 'مجتبی خامنه‌ای',
            'Supreme Leader Mojtaba', 'Supreme Leader Khamenei', 'Ayatollah Khamenei',
            'خامنه‌ای'
        ],
        'titles': ['Supreme Leader', 'Iran\'s leader'],
        'organization': 'iran'
    },
    'abdul_malik_houthi': {
        'names': [
            'Abdul-Malik al-Houthi', 'Abdulmalik al-Houthi',
            'عبدالملك الحوثي', 'Abdul Malik Houthi'
        ],
        'titles': ['Houthi leader', 'Ansar Allah leader'],
        'organization': 'houthis'
    },
    'netanyahu': {
        'names': [
            'Benjamin Netanyahu', 'Netanyahu', 'ביבי', 'Bibi',
            'Prime Minister Netanyahu'
        ],
        'titles': ['Prime Minister', 'PM Netanyahu', 'Israeli PM'],
        'organization': 'israel'
    },
    'katz': {
        'names': [
            'Israel Katz', 'Defense Minister Katz', 'Defence Minister Katz',
            'ישראל כ"ץ'
        ],
        'titles': ['Israeli Defense Minister', 'Israeli Defence Minister'],
        'organization': 'israel'
    },
    'zamir': {
        'names': [
            'Eyal Zamir', 'Lt. Gen. Zamir', 'IDF Chief Zamir', 'אייל זמיר'
        ],
        'titles': ['IDF Chief of Staff'],
        'organization': 'israel'
    },
    # ========================================
    # v3.3.0 (April 2026) — Diplomatic corps + first-mover journalist
    # These amplify the scoring network via the existing leadership-
    # quote detection + weight-multiplier pipeline.
    # ========================================
    # ── Barak Ravid (journalist — first-mover OSINT) ──
    'barak_ravid': {
        'names': [
            'Barak Ravid', 'Ravid (Axios)',
            'ברק רביד',    # Hebrew
        ],
        'titles': [
            'Axios correspondent', 'CNN analyst',
            'Channel 12 Washington correspondent', 'Walla correspondent',
        ],
        'organization': 'journalist_axios'
    },
    # ── US ME diplomatic corps ──
    'huckabee': {
        'names': [
            'Mike Huckabee', 'Huckabee',
            'Ambassador Huckabee',
        ],
        'titles': [
            'US Ambassador to Israel', 'Ambassador to Israel',
        ],
        'organization': 'us_diplomatic'
    },
    'barrack': {
        'names': [
            'Tom Barrack', 'Thomas Barrack', 'Barrack',
            'Ambassador Barrack',
        ],
        'titles': [
            'US Ambassador', 'Ambassador to Turkey',
            'Special envoy',
        ],
        'organization': 'us_diplomatic'
    },
    'boulos': {
        'names': [
            'Massad Boulos', 'Boulos',
        ],
        'titles': [
            'Senior advisor', 'Middle East advisor',
            'Trump advisor',
        ],
        'organization': 'us_diplomatic'
    },
    # ── Israeli diplomatic voices ──
    'dermer': {
        'names': [
            'Ron Dermer', 'Dermer',
            'רון דרמר',    # Hebrew
        ],
        'titles': [
            'Strategic Affairs Minister', 'Minister for Strategic Affairs',
            'Strategic Affairs',
        ],
        'organization': 'israel_diplomatic'
    },
    'leiter': {
        'names': [
            'Yechiel Leiter', 'Leiter',
            'Ambassador Leiter',
            'יחיאל לייטר',    # Hebrew
        ],
        'titles': [
            'Israeli Ambassador to the United States',
            'Israeli Ambassador to Washington',
            'Ambassador to the US',
        ],
        'organization': 'israel_diplomatic'
    },
    # ── Lebanese diplomatic voices ──
    'issa': {
        'names': [
            'Michel Issa', 'Ambassador Issa',
        ],
        'titles': [
            'US Ambassador to Lebanon',
        ],
        'organization': 'us_diplomatic'
    },
    'hamadeh': {
        'names': [
            'Nada Hamadeh', 'Ambassador Hamadeh',
        ],
        'titles': [
            'Lebanese Ambassador',
        ],
        'organization': 'lebanon_diplomatic'
    },
    'karam': {
        'names': [
            'Simon Karam',
        ],
        'titles': [
            'Former Lebanese Ambassador', 'Lebanese Ambassador',
        ],
        'organization': 'lebanon_diplomatic'
    }
}


# ========================================
# CONTEXT DETECTION
# ========================================
CONTEXT_INDICATORS = {
    'domestic': [
        'مقاومة', 'شعب', 'أمة', 'إخوان', 'شهداء',
        'resistance', 'our people', 'our nation', 'brothers', 'martyrs',
        'internal', 'domestic', 'lebanese people', 'iranian people',
        'friday prayers', 'sermon', 'israeli public', 'security cabinet'
    ],
    'international': [
        'israel', 'israeli', 'إسرائيل', 'zionist', 'صهيوني',
        'america', 'american', 'أمريكا', 'united states', 'us forces',
        'washington', 'tel aviv', 'واشنطن', 'تل أبيب',
        'hezbollah', 'hamas', 'iran', 'tehran', 'lebanon', 'beirut',
        'will strike', 'سنضرب', 'will attack', 'سنهاجم',
        'retaliate', 'revenge', 'response', 'انتقام', 'رد'
    ],
    'operational': [
        'prepared to', 'ready to', 'מוכנים', 'مستعدون', 'جاهزون',
        'target', 'targets', 'أهداف', 'هدف', 'מטרות',
        'missile', 'missiles', 'صواريخ', 'صاروخ', 'טילים',
        'drone', 'drones', 'طائرة مسيرة', 'طائرات', 'כטב"מ',
        'military operation', 'عملية عسكرية', 'מבצע צבאי',
        'if they strike', 'إذا ضربوا', 'if attacked', 'אם יתקפו',
        'idf announces', 'idf strikes', 'idf operation'
    ]
}


# ========================================
# THREAT LANGUAGE DETECTION
# ========================================
THREAT_KEYWORDS = {
    'explicit_threat': [
        'will strike', 'will attack', 'will retaliate', 'will respond',
        'سنضرب', 'سنهاجم', 'سنرد', 'سننتقم',
        'promised to strike', 'vowed to attack', 'pledged to respond',
        'נתקוף', 'נגיב'
    ],
    'conditional_threat': [
        'if israel', 'if america', 'if they attack', 'if violated',
        'إذا ضربت', 'إذا هاجمت', 'لو ضربوا',
        'should israel', 'were israel to', 'אם ישראל'
    ],
    'capability_signal': [
        'our missiles', 'our weapons', 'our capabilities',
        'صواريخنا', 'أسلحتنا', 'قدراتنا', 'הטילים שלנו',
        'can reach', 'able to strike', 'within range',
        'idf capable', 'israeli capability'
    ]
}


# ========================================
# LEADERSHIP CONTEXT WEIGHTS
# ========================================
LEADERSHIP_WEIGHTS = {
    'naim_qassem': {
        'domestic': 1.3,
        'international': 1.8,
        'operational': 2.2
    },
    'khamenei': {
        'domestic': 1.2,
        'international': 2.0,
        'operational': 2.5
    },
    'abdul_malik_houthi': {
        'domestic': 1.1,
        'international': 1.5,
        'operational': 2.0
    },
    'netanyahu': {
        'domestic': 1.2,
        'international': 1.7,
        'operational': 2.3
    },
    'katz': {
        'domestic': 1.1,
        'international': 1.6,
        'operational': 2.4
    },
    'zamir': {
        'domestic': 1.0,
        'international': 1.5,
        'operational': 2.5
    }
}


# ========================================
# RSS FETCHING FUNCTIONS
# ========================================
_RSS_MEMO = {}            # Dec 18 audit: feed-set -> (fetched_at, articles)
_RSS_MEMO_TTL_SEC = 900  # one background cycle reuses one fetch (was 14x in 12 min)


def fetch_all_rss(feed_dict=None):
    """
    Fetch all RSS feeds (leadership + Israeli + regional Arab + any additional)

    Args:
        feed_dict: Optional custom feed dictionary, defaults to ALL_RSS_FEEDS

    Returns: List of articles
    """
    if feed_dict is None:
        feed_dict = ALL_RSS_FEEDS

    import copy as _copy
    _memo_key = tuple(sorted(feed_dict.keys()))
    _hit = _RSS_MEMO.get(_memo_key)
    if _hit and (time.time() - _hit[0]) < _RSS_MEMO_TTL_SEC:
        print(f"[RSS] Reusing fetch from {int(time.time() - _hit[0])}s ago "
              f"({len(_hit[1])} articles, {len(feed_dict)} feeds)")
        return _copy.deepcopy(_hit[1])

    all_articles = []

    for feed_name, feed_url in feed_dict.items():
        try:
            print(f"[RSS] Fetching {feed_name}...")

            headers = {
                'User-Agent': RSS_USER_AGENT,
                'Accept': 'application/rss+xml, application/xml, text/xml, application/atom+xml, */*',
                'Accept-Language': 'en-US,en;q=0.9,ar;q=0.7,he;q=0.5,fa;q=0.3',
                'Cache-Control': 'no-cache',
            }

            _t0 = time.time()
            response = requests.get(feed_url, headers=headers, timeout=15)

            if response.status_code != 200:
                print(f"[RSS] {feed_name} HTTP {response.status_code}")
                if _feed_record:
                    _feed_record('me', feed_url, items=0, label=feed_name,
                                 http_status=response.status_code,
                                 duration_ms=(time.time() - _t0) * 1000)
                continue

            try:
                root = _lenient_root(response.content)
            except ET.ParseError as e:
                # When the response isn't valid XML, peek at the first bytes
                # to identify the cause — HTML page (likely a block/challenge)
                # vs. genuinely malformed XML
                preview = response.text[:120].replace('\n', ' ').strip()
                if '<html' in preview.lower() or '<!doctype' in preview.lower():
                    _why = 'returned HTML not RSS (likely blocked/challenged)'
                    print(f"[RSS] {feed_name}: {_why} — preview: {preview[:80]}")
                else:
                    _why = f'XML parse error: {e}'
                    print(f"[RSS] {feed_name}: {_why} — preview: {preview[:80]}")
                if _feed_record:
                    # HTTP 200 + unparseable is its own failure mode: the host
                    # is alive and serving something that is not our feed.
                    _feed_record('me', feed_url, items=0, label=feed_name,
                                 http_status=200, error=_why,
                                 duration_ms=(time.time() - _t0) * 1000)
                continue

            items = root.findall('.//item')

            for item in items[:15]:
                title_elem = item.find('title')
                link_elem = item.find('link')
                pubDate_elem = item.find('pubDate')
                description_elem = item.find('description')
                content_elem = item.find('{http://purl.org/rss/1.0/modules/content/}encoded')

                if title_elem is None or link_elem is None:
                    continue

                pub_date = pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat()

                description = ''
                if description_elem is not None and description_elem.text:
                    description = description_elem.text[:500]
                elif content_elem is not None and content_elem.text:
                    description = content_elem.text[:500]

                # Determine language
                # Sep 20 2026: this was a SUBSTRING match on the feed name, so
                # any name containing 'ar' was tagged Arabic -- including
                # al_manar_EN, aramco_news, barrack_diplomatic, karam_lebanon
                # and haaretz. Worse, 'haaretz' contains 'ar', so the first
                # branch always fired and the elif tagging it Hebrew was
                # UNREACHABLE: Haaretz has never once been labelled 'he'.
                # shafaq_news was likewise tagged Farsi. Explicit map now;
                # anything unlisted is English, which is the honest default.
                lang = FEED_LANGUAGES.get(feed_name, 'en')
                # Determine source display name
                source_names = {
                    'ynet': 'Ynet',
                    'times_of_israel': 'Times of Israel',
                    'jpost': 'Jerusalem Post',
                    'jpost_frontpage': 'Jerusalem Post',
                    'i24news': 'i24NEWS',
                    'haaretz': 'Haaretz',
                    'memri': 'MEMRI',
                    'al_manar_en': 'Al-Manar (EN)',
                    'al_manar_ar': 'Al-Manar (AR)',
                    'iran_wire_en': 'Iran Wire',
                    'iran_wire_fa': 'Iran Wire (FA)',
                    'arab_news': 'Arab News',
                    'washington_sun': 'Washington Sun',
                }
                source_display = source_names.get(feed_name, feed_name.upper().replace('_', ' '))

                all_articles.append({
                    'title': title_elem.text or '',
                    'description': description,
                    'url': link_elem.text or '',
                    'publishedAt': pub_date,
                    'source': {'name': source_display},
                    'content': description,
                    'language': lang
                })

            print(f"[RSS] ✅ {feed_name}: {len(items)} articles")
            if _feed_record:
                # A 200 carrying zero items is a SUCCESS that delivered
                # nothing -- feed_health keeps those apart, and only calls it
                # 'silent' once it has been empty for days.
                _feed_record('me', feed_url, items=len(items), label=feed_name,
                             http_status=200,
                             duration_ms=(time.time() - _t0) * 1000)

        except Exception as e:
            print(f"[RSS] {feed_name} error: {str(e)[:100]}")
            if _feed_record:
                _feed_record('me', feed_url, items=0, label=feed_name, error=e)
            continue

    print(f"[RSS] Total fetched: {len(all_articles)} articles from {len(feed_dict)} feeds")
    _RSS_MEMO[_memo_key] = (time.time(), _copy.deepcopy(all_articles))
    if 'hormuz_strait' in feed_dict:                 # Dec 28 2026: the strait's card on the Iran page reads this search too
        try:
            import hormuz_page
            hormuz_page.add_reports(all_articles, 'shared RSS')
        except Exception as e:
            print(f"[RSS] Hormuz reports skipped: {str(e)[:80]}")
    return all_articles


def fetch_leadership_rss():
    """Fetch only leadership RSS feeds"""
    return fetch_all_rss(LEADERSHIP_RSS_FEEDS)


def fetch_israeli_rss():
    """Fetch only Israeli news RSS feeds"""
    return fetch_all_rss(ISRAELI_RSS_FEEDS)


def fetch_iraq_rss():
    """Fetch Iraq-specific RSS feeds — PMF, KRG, ISF, Iran-Iraq nexus, CENTCOM."""
    return fetch_all_rss(IRAQ_RSS_FEEDS)


# ========================================
# AIRLINE FLIGHT DISRUPTION MONITORING
# Cached in Redis — leader-only background refresh every 6h
# ========================================

FLIGHT_CACHE_FILE = '/tmp/flight_disruptions_cache.json'   # fallback only (no Redis)
FLIGHT_REDIS_KEY = 'flight_disruptions:latest'
import os as _os
_UPSTASH_URL = _os.environ.get('UPSTASH_REDIS_URL')
_UPSTASH_TOKEN = _os.environ.get('UPSTASH_REDIS_TOKEN')
_flight_scan_running = False
_flight_scan_lock = threading.Lock()

# Comprehensive airline list
MONITORED_AIRLINES = [
    # Star Alliance
    'Lufthansa', 'United Airlines', 'United', 'Air Canada', 'Turkish Airlines',
    'Swiss', 'SWISS', 'Austrian Airlines', 'Austrian', 'Singapore Airlines',
    'LOT Polish', 'ANA', 'Air India', 'Scandinavian Airlines', 'SAS',
    'TAP Air Portugal',
    # SkyTeam
    'Air France', 'KLM', 'Delta', 'Delta Airlines', 'Korean Air',
    'ITA Airways', 'Alitalia', 'Aeroflot', 'Vietnam Airlines',
    'China Airlines',
    # Oneworld
    'British Airways', 'American Airlines', 'American', 'Cathay Pacific',
    'Qantas', 'Japan Airlines', 'JAL', 'Iberia', 'Finnair', 'Qatar Airways',
    # Middle East carriers
    'Emirates', 'Etihad', 'flydubai', 'Air Arabia',
    'Saudia', 'Saudi Arabian Airlines', 'Gulf Air', 'Kuwait Airways',
    'Royal Jordanian', 'Oman Air', 'Middle East Airlines', 'MEA',
    # Israeli carriers
    'El Al', 'Arkia', 'Israir',
    # Low-cost carriers
    'Wizz Air', 'Ryanair', 'EasyJet', 'Pegasus Airlines', 'IndiGo',
    'AirAsia', 'Jetstar', 'Norwegian', 'Vueling', 'Transavia',
    # Regional carriers
    'Air Astana', 'Azerbaijan Airlines', 'Georgian Airways', 'Belavia',
    'Ukraine International', 'Aegean Airlines', 'Croatia Airlines',
    # Other major carriers
    'Ethiopian Airlines', 'EgyptAir', 'Egypt Air', 'Air New Zealand',
    'South African Airways', 'Kenya Airways', 'Royal Air Maroc',
]

# Airline group mappings — if headline says "Lufthansa Group", resolve to primary airline
AIRLINE_GROUPS = {
    'Lufthansa Group': 'Lufthansa',
    'IAG': 'British Airways',
    'Air France-KLM': 'Air France',
}

# All Middle East destinations to monitor
MONITORED_DESTINATIONS = [
    # High priority (conflict zones)
    'Tel Aviv', 'Israel', 'Beirut', 'Lebanon', 'Damascus', 'Syria',
    'Tehran', 'Iran', 'Baghdad', 'Iraq', 'Sanaa', 'Yemen',
    # Regional capitals
    'Amman', 'Jordan', 'Dubai', 'UAE', 'Riyadh', 'Saudi Arabia',
    'Cairo', 'Egypt', 'Istanbul', 'Turkey', 'Doha', 'Qatar',
    'Muscat', 'Oman', 'Kuwait', 'Bahrain', 'Jeddah', 'Erbil',
]

DISRUPTION_SEARCH_KEYWORDS = [
    'airline suspended flights',
    'airline cancelled flights',
    'flight cancellation',
    'suspend service',
    'cancel flights',
    'resume flights',
    'flights suspended until',
    'halt flights',
]


def _load_flight_cache():
    """v3.8.0: Redis first (shared by both instances), /tmp only as fallback."""
    if _UPSTASH_URL and _UPSTASH_TOKEN:
        try:
            r = requests.get(f"{_UPSTASH_URL}/get/{FLIGHT_REDIS_KEY}",
                             headers={"Authorization": f"Bearer {_UPSTASH_TOKEN}"}, timeout=8)
            res = r.json().get('result')
            if res:
                return json.loads(res)
        except Exception as e:
            print(f"[Flight Cache] Redis load error: {str(e)[:120]}")
    try:
        if Path(FLIGHT_CACHE_FILE).exists():
            with open(FLIGHT_CACHE_FILE, 'r') as f:
                return json.load(f)
    except Exception as e:
        print(f"[Flight Cache] Load error: {e}")
    return {}


def _save_flight_cache(data):
    """v3.8.0: write Redis (shared) and /tmp (local fallback)."""
    if _UPSTASH_URL and _UPSTASH_TOKEN:
        try:
            requests.post(f"{_UPSTASH_URL}/set/{FLIGHT_REDIS_KEY}",
                          headers={"Authorization": f"Bearer {_UPSTASH_TOKEN}",
                                   "Content-Type": "application/json"},
                          data=json.dumps(data, default=str), timeout=10)
        except Exception as e:
            print(f"[Flight Cache] Redis save error: {str(e)[:120]}")
    try:
        with open(FLIGHT_CACHE_FILE, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"[Flight Cache] ✅ Saved {len(data.get('cancellations', []))} disruptions to cache")
    except Exception as e:
        print(f"[Flight Cache] Save error: {e}")


def _is_flight_cache_fresh(cache_data, max_age_hours=12):
    """Check if flight cache is fresh enough"""
    if not cache_data or 'cached_at' not in cache_data:
        return False
    try:
        cached_at = datetime.fromisoformat(cache_data['cached_at'])
        age = datetime.now(timezone.utc) - cached_at
        return age.total_seconds() < (max_age_hours * 3600)
    except Exception:
        return False


def _extract_airline_from_title(title):
    """Extract airline name from news headline"""
    title_lower = title.lower()

    # Check airline groups first (e.g. "Lufthansa Group" → "Lufthansa")
    for group_name, primary_airline in AIRLINE_GROUPS.items():
        if group_name.lower() in title_lower:
            return primary_airline

    # Check individual airlines
    for airline in MONITORED_AIRLINES:
        if airline.lower() in title_lower:
            return airline

    # Try sentence pattern: "[Airline] suspends/cancels"
    pattern = re.search(
        r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+(?:suspend|cancel|halt|resume|restart)',
        title, re.IGNORECASE
    )
    if pattern:
        potential = pattern.group(1)
        if len(potential) > 3 and potential not in ['United States', 'Middle East', 'European Union']:
            return potential

    # Pattern 2: Capitalized word before action verb
    words = title.split()
    for i, word in enumerate(words):
        if len(word) > 3 and word[0].isupper() and i < len(words) - 1:
            next_word = words[i + 1].lower()
            if next_word in ['suspend', 'suspends', 'cancel', 'cancels', 'halt',
                             'halts', 'resume', 'resumes', 'pause', 'pauses']:
                return word

    return "Unknown Airline"


def _extract_status_from_title(title):
    """Extract flight status from headline"""
    title_lower = title.lower()

    if 'resume' in title_lower or 'restart' in title_lower or 'return' in title_lower:
        return 'Resumed'
    elif 'cancel' in title_lower:
        return 'Cancelled'
    elif 'suspend' in title_lower or 'halt' in title_lower or 'stop' in title_lower:
        return 'Suspended'
    return 'Disrupted'


def _extract_duration_from_title(title):
    """Extract duration from headline"""
    # "until [date]"
    until_match = re.search(r'until\s+([A-Za-z]+\s+\d{1,2}(?:,?\s+\d{4})?)', title, re.IGNORECASE)
    if until_match:
        return f"Until {until_match.group(1)}"

    # Specific months
    months = ['January', 'February', 'March', 'April', 'May', 'June',
              'July', 'August', 'September', 'October', 'November', 'December']
    for month in months:
        if month.lower() in title.lower():
            year_match = re.search(r'\b(202[4-9])\b', title)
            if year_match:
                return f"Until {month} {year_match.group(1)}"
            return f"Until {month}"

    # "for X days/weeks/months"
    for_match = re.search(r'for\s+(\d+)\s+(day|week|month)s?', title, re.IGNORECASE)
    if for_match:
        num = for_match.group(1)
        unit = for_match.group(2)
        return f"For {num} {unit}{'s' if int(num) > 1 else ''}"

    if 'indefinite' in title.lower():
        return 'Indefinite'

    return 'Unknown'


def _parse_rss_date(pub_date):
    """Parse RSS pub date to ISO format"""
    try:
        if pub_date:
            from email.utils import parsedate_to_datetime
            date_obj = parsedate_to_datetime(pub_date)
            return date_obj.isoformat()
    except Exception:
        pass
    return datetime.now(timezone.utc).isoformat()


def _run_flight_disruption_scan():
    """
    Full scan for flight disruptions across all destinations.
    This is the heavy operation — runs in background thread.

    Searches Google News RSS for airline disruptions to Middle East.
    Returns list of disruption dicts.
    """
    print(f"\n[Flight Scan] Starting full disruption scan at {datetime.now(timezone.utc).isoformat()}")
    start_time = time.time()

    all_disruptions = []
    seen_urls = set()

    # Strategy: search each destination with disruption keywords
    for destination in MONITORED_DESTINATIONS:
        for keyword in DISRUPTION_SEARCH_KEYWORDS[:3]:  # Top 3 keywords per destination
            query = f'{keyword} {destination}'

            try:
                url = f"https://news.google.com/rss/search?q={query.replace(' ', '+')}&hl=en&gl=US&ceid=US:en"

                response = requests.get(url, timeout=10, headers={
                    'User-Agent': RSS_USER_AGENT
                })

                if response.status_code != 200:
                    continue

                try:
                    root = ET.fromstring(response.content)
                except ET.ParseError:
                    continue

                items = root.findall('.//item')

                for item in items[:5]:  # Top 5 per query
                    title_elem = item.find('title')
                    link_elem = item.find('link')
                    pubDate_elem = item.find('pubDate')

                    if title_elem is None or link_elem is None:
                        continue

                    title = title_elem.text or ''
                    link = link_elem.text or ''
                    pub_date = pubDate_elem.text if pubDate_elem is not None else ''

                    if link in seen_urls:
                        continue
                    seen_urls.add(link)

                    # Verify the headline is actually about a disruption
                    title_lower = title.lower()
                    if not any(kw in title_lower for kw in
                               ['suspend', 'cancel', 'halt', 'resume', 'restart',
                                'stop', 'disrupt', 'ground', 'delay']):
                        continue

                    # Extract origin city if mentioned
                    origin = 'Various'
                    origin_cities = [
                        'Frankfurt', 'Paris', 'London', 'New York', 'Dubai', 'Istanbul',
                        'Munich', 'Vienna', 'Warsaw', 'Amsterdam', 'Madrid', 'Rome',
                        'Zurich', 'Geneva', 'Delhi', 'Mumbai', 'Singapore', 'Hong Kong',
                        'Athens', 'Toronto', 'Chicago', 'Los Angeles', 'Berlin',
                        'Stockholm', 'Copenhagen', 'Helsinki', 'Lisbon', 'Brussels',
                        'Milan', 'Doha', 'Abu Dhabi', 'Seoul', 'Tokyo', 'Bangkok',
                    ]
                    for city in origin_cities:
                        if city.lower() in title_lower:
                            origin = city
                            break

                    disruption = {
                        'airline': _extract_airline_from_title(title),
                        'route': f"{origin} → {destination}",
                        'origin': origin,
                        'destination': destination,
                        'date': _parse_rss_date(pub_date),
                        'duration': _extract_duration_from_title(title),
                        'status': _extract_status_from_title(title),
                        'source_url': link,
                        'headline': title[:150]
                    }

                    all_disruptions.append(disruption)

            except Exception as e:
                print(f"[Flight Scan] Error for {destination}: {str(e)[:100]}")
                continue

        # Small delay between destinations to be polite to Google
        time.sleep(0.5)

    # Also search by specific airline name (catches airline-first headlines)
    for airline in MONITORED_AIRLINES[:15]:  # Top 15 airlines
        query = f'{airline} suspend cancel flights Middle East'
        try:
            url = f"https://news.google.com/rss/search?q={query.replace(' ', '+')}&hl=en&gl=US&ceid=US:en"
            response = requests.get(url, timeout=10, headers={
                'User-Agent': RSS_USER_AGENT
            })
            if response.status_code != 200:
                continue

            root = ET.fromstring(response.content)
            items = root.findall('.//item')

            for item in items[:3]:
                title_elem = item.find('title')
                link_elem = item.find('link')
                pubDate_elem = item.find('pubDate')

                if title_elem is None or link_elem is None:
                    continue

                title = title_elem.text or ''
                link = link_elem.text or ''
                pub_date = pubDate_elem.text if pubDate_elem is not None else ''

                if link in seen_urls:
                    continue
                seen_urls.add(link)

                title_lower = title.lower()
                if not any(kw in title_lower for kw in
                           ['suspend', 'cancel', 'halt', 'resume', 'restart', 'stop']):
                    continue

                # Try to detect destination from title
                dest_found = 'Middle East'
                for dest in MONITORED_DESTINATIONS:
                    if dest.lower() in title_lower:
                        dest_found = dest
                        break

                disruption = {
                    'airline': airline,
                    'route': f"Various → {dest_found}",
                    'origin': 'Various',
                    'destination': dest_found,
                    'date': _parse_rss_date(pub_date),
                    'duration': _extract_duration_from_title(title),
                    'status': _extract_status_from_title(title),
                    'source_url': link,
                    'headline': title[:150]
                }
                all_disruptions.append(disruption)

        except Exception:
            continue
        time.sleep(0.3)

    # ========================================
    # POST-PROCESSING
    # ========================================

    # Filter to last 30 days
    thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
    recent = []
    for d in all_disruptions:
        try:
            d_date = datetime.fromisoformat(d['date'].replace('Z', '+00:00'))
            if d_date >= thirty_days_ago:
                recent.append(d)
        except Exception:
            recent.append(d)  # Include if date parse fails

    # Sort by date (newest first)
    recent.sort(key=lambda x: x.get('date', ''), reverse=True)

    # Deduplicate by airline + destination (keep newest)
    unique = []
    seen_combos = set()
    for d in recent:
        combo = f"{d['airline']}_{d['destination']}"
        if combo not in seen_combos:
            seen_combos.add(combo)
            unique.append(d)

    elapsed = time.time() - start_time
    print(f"[Flight Scan] ✅ Complete in {elapsed:.1f}s — {len(unique)} unique disruptions (from {len(all_disruptions)} raw)")

    return unique


def _trigger_flight_background_scan():
    """Trigger a background scan if one isn't already running"""
    global _flight_scan_running
    with _flight_scan_lock:
        if _flight_scan_running:
            print("[Flight Scan] Background scan already in progress, skipping")
            return
        _flight_scan_running = True

    def _do_scan():
        global _flight_scan_running
        try:
            disruptions = _run_flight_disruption_scan()

            cache_data = {
                'success': True,
                'cancellations': disruptions,
                'count': len(disruptions),
                'last_updated': datetime.now(timezone.utc).isoformat(),
                'cached_at': datetime.now(timezone.utc).isoformat(),
                'version': RSS_MONITOR_VERSION
            }

            _save_flight_cache(cache_data)

        except Exception as e:
            print(f"[Flight Scan] Background scan error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            with _flight_scan_lock:
                _flight_scan_running = False

    threading.Thread(target=_do_scan, daemon=True).start()
    print("[Flight Scan] Background scan thread started")


def _flight_periodic_scan_thread():
    """
    Background thread — scans every 6 hours (leader instance only).
    First scan after 20s delay (let app boot first).
    """
    SCAN_INTERVAL = 6 * 60 * 60  # 6 hours — war footing
    INITIAL_DELAY = 20  # seconds

    print(f"[Flight Scan] Periodic thread started — {SCAN_INTERVAL // 3600}h interval, {INITIAL_DELAY}s initial delay")
    time.sleep(INITIAL_DELAY)

    # Oct 18 2026 -- one instance runs this (instance_lock v1.1.0 leader;
    # the other Render instance serves pages and stands by).
    try:
        from instance_lock import my_turn as _my_turn
    except ImportError:
        _my_turn = lambda job: True   # no lock module: run (fail-open)
    while True:
        if not _my_turn('flight_scan'):
            continue
        try:
            print(f"\n[Flight Scan] Periodic scan starting at {datetime.now(timezone.utc).isoformat()}")
            disruptions = _run_flight_disruption_scan()

            cache_data = {
                'success': True,
                'cancellations': disruptions,
                'count': len(disruptions),
                'last_updated': datetime.now(timezone.utc).isoformat(),
                'cached_at': datetime.now(timezone.utc).isoformat(),
                'version': RSS_MONITOR_VERSION
            }

            _save_flight_cache(cache_data)

        except Exception as e:
            print(f"[Flight Scan] Periodic scan error: {e}")
            import traceback
            traceback.print_exc()

        print(f"[Flight Scan] Next scan in {SCAN_INTERVAL // 3600} hours")
        time.sleep(SCAN_INTERVAL)


def fetch_airline_disruptions():
    """
    Public API — returns cached disruptions (non-blocking).
    If no cache exists, triggers background scan and returns empty list.

    This is the function imported by app.py.
    """
    cache = _load_flight_cache()

    if cache and 'cancellations' in cache:
        if _is_flight_cache_fresh(cache, max_age_hours=12):
            print(f"[Flight Cache] Returning {len(cache['cancellations'])} cached disruptions (fresh)")
            return cache['cancellations']
        else:
            # Stale but usable. v3.8.0: no request-triggered scan -- the leader's
            # periodic thread refreshes; a request on the standby must not scan.
            return cache['cancellations']

    print("[Flight Cache] No cache yet -- the leader's periodic scan will fill it")
    return []


def register_flight_scan_thread():
    """
    Start the periodic flight scan background thread.
    Call this from app.py after app initialization.
    """
    thread = threading.Thread(target=_flight_periodic_scan_thread, daemon=True)
    thread.start()
    print("[Flight Scan] ✅ Periodic scan thread registered (6h cycle, leader only)")


def get_flight_cache_for_endpoint():
    """
    Returns the full cache response for the /flight-cancellations endpoint.
    Non-blocking — returns cache or empty skeleton.
    """
    cache = _load_flight_cache()

    if cache and 'cancellations' in cache:
        fresh = _is_flight_cache_fresh(cache, max_age_hours=12)
        # v3.8.0: stale is reported, never fixed by the request (see docstring)

        return {
            'success': True,
            'cancellations': cache.get('cancellations', [])[:20],
            'count': cache.get('count', 0),
            'last_updated': cache.get('last_updated', ''),
            'cached': True,
            'stale': not fresh,
            'version': RSS_MONITOR_VERSION
        }

    # No cache yet -- the leader's periodic thread fills it (first run ~20s after boot)
    return {
        'success': True,
        'cancellations': [],
        'count': 0,
        'last_updated': None,
        'cached': False,
        'scan_in_progress': True,
        'state': 'unread',
        'message': 'Not read yet -- the first scan runs shortly after a deploy. This is not the same as "no disruptions".',
        'version': RSS_MONITOR_VERSION
    }


# ========================================
# LEADERSHIP DETECTION
# ========================================
def detect_leadership_quote(article):
    """
    Detect if article contains leadership quote

    Returns dict with has_leadership, leader, context, weight_multiplier, etc.
    """
    title = article.get('title') or ''
    description = article.get('description') or ''
    content = article.get('content') or ''
    full_text = f"{title} {description} {content}".lower()

    result = {
        'has_leadership': False,
        'leader': None,
        'leader_name': None,
        'organization': None,
        'context': 'domestic',
        'weight_multiplier': 1.0,
        'threat_level': 'none',
        'quote_snippet': ''
    }

    # Check for leadership names
    for leader_key, leader_data in LEADERSHIP_NAMES.items():
        for name in leader_data['names']:
            if name.lower() in full_text:
                result['has_leadership'] = True
                result['leader'] = leader_key
                result['leader_name'] = leader_data['names'][0]
                result['organization'] = leader_data['organization']
                break

        if not result['has_leadership']:
            for title_word in leader_data['titles']:
                if title_word.lower() in full_text:
                    result['has_leadership'] = True
                    result['leader'] = leader_key
                    result['leader_name'] = leader_data['names'][0]
                    result['organization'] = leader_data['organization']
                    break

        if result['has_leadership']:
            break

    if not result['has_leadership']:
        return result

    result['context'] = classify_context(full_text)
    result['threat_level'] = detect_threat_level(full_text)
    result['weight_multiplier'] = calculate_leadership_weight(
        result['leader'], result['context'], result['threat_level']
    )

    for name in LEADERSHIP_NAMES[result['leader']]['names']:
        if name.lower() in full_text:
            idx = full_text.lower().find(name.lower())
            snippet_start = max(0, idx - 20)
            snippet_end = min(len(full_text), idx + 100)
            result['quote_snippet'] = full_text[snippet_start:snippet_end].strip()
            break

    return result


def classify_context(text):
    """Classify statement as domestic, international, or operational"""
    if not text:
        return 'domestic'

    text_lower = text.lower()

    operational_score = sum(1 for keyword in CONTEXT_INDICATORS['operational'] if keyword in text_lower)
    if operational_score >= 2:
        return 'operational'

    international_score = sum(1 for keyword in CONTEXT_INDICATORS['international'] if keyword in text_lower)
    if international_score >= 2:
        return 'international'

    domestic_score = sum(1 for keyword in CONTEXT_INDICATORS['domestic'] if keyword in text_lower)
    if domestic_score >= 2:
        return 'domestic'

    if any(word in text_lower for word in ['israel', 'america', 'united states', 'hezbollah', 'iran']):
        return 'international'

    return 'domestic'


def detect_threat_level(text):
    """Detect threat level: explicit, conditional, capability, or none"""
    if not text:
        return 'none'

    text_lower = text.lower()

    for keyword in THREAT_KEYWORDS['explicit_threat']:
        if keyword in text_lower:
            return 'explicit'

    for keyword in THREAT_KEYWORDS['conditional_threat']:
        if keyword in text_lower:
            return 'conditional'

    for keyword in THREAT_KEYWORDS['capability_signal']:
        if keyword in text_lower:
            return 'capability'

    return 'none'


def calculate_leadership_weight(leader_key, context, threat_level):
    """Calculate final weight multiplier for leadership statement"""
    base_weight = LEADERSHIP_WEIGHTS.get(leader_key, {}).get(context, 1.0)

    threat_multipliers = {
        'explicit': 1.3,
        'conditional': 1.15,
        'capability': 1.1,
        'none': 1.0
    }

    threat_multiplier = threat_multipliers.get(threat_level, 1.0)
    final_weight = base_weight * threat_multiplier

    return round(final_weight, 2)


# ========================================
# INTEGRATION WITH EXISTING SCORING
# ========================================
def enhance_article_with_leadership(article):
    """Add leadership detection data to article object"""
    leadership_data = detect_leadership_quote(article)

    if leadership_data['has_leadership']:
        print(f"[Leadership] ✅ Detected: {leadership_data['leader_name']} "
              f"({leadership_data['context']}, {leadership_data['threat_level']}) "
              f"weight: {leadership_data['weight_multiplier']}x")

    return leadership_data


def apply_leadership_multiplier(base_score, article):
    """Apply leadership multiplier to article's base score"""
    if 'leadership' not in article:
        return base_score

    leadership = article['leadership']

    if not leadership['has_leadership']:
        return base_score

    multiplier = leadership['weight_multiplier']
    return base_score * multiplier


# ========================================
# TESTING
# ========================================
if __name__ == "__main__":
    print("\n" + "=" * 60)
    print(f"TESTING RSS MONITOR v{RSS_MONITOR_VERSION}")
    print("=" * 60 + "\n")

    print("Fetching ALL RSS feeds...\n")
    articles = fetch_all_rss()
    print(f"\nTotal articles fetched: {len(articles)}")

    sources = {}
    for article in articles:
        source = article.get('source', {}).get('name', 'Unknown')
        sources[source] = sources.get(source, 0) + 1

    print("\nArticles by source:")
    for source, count in sorted(sources.items(), key=lambda x: x[1], reverse=True):
        print(f"  {source}: {count}")

    print("\nTesting flight disruption scan...\n")
    disruptions = _run_flight_disruption_scan()
    print(f"\nFound {len(disruptions)} disruptions")
    for d in disruptions[:5]:
        print(f"  • [{d['status']}] {d['airline']} → {d['destination']}: {d['headline'][:80]}...")
