"""
rhetoric_tracker_kuwait.py -- Asifah Analytics -- Middle East backend
v1.0.2 -- 27 December 2026

KUWAIT RHETORIC TRACKER. The analyst layer behind kuwait-stability.html.

THE LEVEL comes from kuwait_hold.py and nowhere else (the rules are written there). The
volume of news never moves it, no line below can lift the country by itself, and no other
country's level lifts it. A line goes above L2 only when it carries an event of the rules.

THE QUESTION: can Kuwait stay out of a war that is fought over its soil?

LINES
  iran             Iran's own attacks and threats, and those of its partners (kuwait_hold.py)
  militias         armed groups in Iraq that Iran backs
  us               US forces in Kuwait: a shield and a target (us_spokes.py, kuwait_hold.py)
  answer           what Kuwait says and does about it
  baghdad          Iraq's government, the border on land and at sea
  gulf             the Gulf states and other partners
  oil              oil, power, water, ports and the airport
  home             the emir, the suspended parliament, lost citizenships

LANGUAGES: English and Arabic.

EMITS
    rhetoric:kuwait:latest            full payload (12h)   <- me_regional_bluf, global index
    rhetoric:kuwait:history           rolling snapshots
    crosstheater:kuwait:fingerprint   slice for other trackers
    spoke:iran:kuwait, spoke:us:kuwait  (this file is their only writer)

READS   iraq:hold_state, iraq:launch_story: the attacks from Iraq that iraq_hold.py found, so
        that one launch counts once in each country.

ENDPOINTS
    GET /api/rhetoric/kuwait[?refresh=true]      GET /api/rhetoric/kuwait/debug

Convergence, not prediction. No AI call.
COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import json
import os
import re
import threading
import time
from datetime import datetime, timezone

import requests
try:
    import direct_feeds                 # Dec 27 2026: outlets' own feeds, read only when Google refuses a search
except Exception:
    direct_feeds = None

import kuwait_hold as hold
import tracker_discipline

try:
    import feedparser
except ImportError:
    feedparser = None
    print('[Kuwait Rhetoric] feedparser unavailable -- RSS disabled')

MODULE_VERSION = '1.0.2'

UPSTASH_REDIS_URL = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')

CACHE_TTL_HOURS = 12
BACKGROUND_REFRESH_HOURS = 12
INITIAL_SCAN_DELAY_SECONDS = 780     # after the Iraq and Syria scans, so two trackers never hold their articles at once
SPOKE_TTL_HOURS = 30
MAX_PER_FEED = 40

REDIS_KEY_LATEST = 'rhetoric:kuwait:latest'
HISTORY_KEY = 'rhetoric:kuwait:history'
FINGERPRINT_KEY = 'crosstheater:kuwait:fingerprint'
CACHE_FILE = '/tmp/kw_rhetoric_cache.json'

_scan_running = False
_scan_lock = threading.Lock()
_last_scan_started_at = None
_RECENCY = {'last': None}

FLAG = '\U0001F1F0\U0001F1FC'
PLATFORM_LABELS = {0: 'Monitoring', 1: 'Rhetoric', 2: 'Warning', 3: 'Confrontation', 4: 'Coercion', 5: 'Active Conflict'}
SIG_COLOR = {0: '#6b7280', 1: '#3b82f6', 2: '#f59e0b', 3: '#f97316', 4: '#ef4444', 5: '#7c3aed'}


def _c(p):
    return re.compile(p, re.I)


# ── The lines ───────────────────────────────────────────────────────────
ACTORS = {
    'iran': {'name': 'Iran', 'icon': '\U0001F1EE\U0001F1F7', 'vector': 'pressure', 'baseline': 10,
             'role': 'It attacks US sites in Kuwait, and it backs armed groups in Iraq that do the same. This line counts both, because coordination is the standing assumption.'},
    'militias': {'name': 'Armed groups in Iraq', 'icon': '\U0001F1EE\U0001F1F6', 'vector': 'pressure', 'baseline': 6,
                 'role': 'Kataib Hizballah and other groups that Iran backs. They launch drones across the border from southern Iraq.'},
    'us': {'name': 'US forces in Kuwait', 'icon': '\U0001F1FA\U0001F1F8', 'vector': 'pressure', 'baseline': 6,
           'role': 'The US uses Camp Arifjan, Camp Buehring and Ali Al Salem Air Base. They protect Kuwait, and they are the reason that Iran aims at it.'},
    'answer': {'name': 'Kuwait\u2019s answer', 'icon': '\U0001F6E1\uFE0F', 'vector': 'response', 'baseline': 8,
               'role': 'What the state says and does: air defense, protests to Tehran and Baghdad, the claim of self-defense, new defense deals.'},
    'baghdad': {'name': 'Baghdad and the border', 'icon': '\U0001F91D', 'vector': 'response', 'baseline': 6,
                'role': 'Iraq\u2019s government, the land border and the sea channel of Khor Abdullah. The two states still disagree on the sea border.'},
    'gulf': {'name': 'The Gulf states and partners', 'icon': '\U0001F54C', 'vector': 'response', 'baseline': 6,
             'role': 'The Gulf Cooperation Council, its joint defense, and partners such as Pakistan, France and Britain.'},
    'oil': {'name': 'Oil, power and water', 'icon': '\U0001F6E2\uFE0F', 'vector': 'economy', 'baseline': 8,
            'role': 'All of Kuwait\u2019s oil leaves through the Strait of Hormuz, and about 90% of its drinking water comes from desalination plants.'},
    'home': {'name': 'The state at home', 'icon': '\U0001F3DB\uFE0F', 'vector': 'home', 'baseline': 8,
             'role': 'The emir rules without a parliament since May 2024. Tens of thousands of people have lost their citizenship.'},
}
VECTOR_LABELS = {'pressure': 'Attacks and Threats', 'response': 'Kuwait, Its Neighbors and Its Partners', 'economy': 'Oil, Power and Water', 'home': 'The State at Home'}
VECTOR_GROUPS = {v: [a for a, m in ACTORS.items() if m['vector'] == v] for v in VECTOR_LABELS}
# The line that carries each event of kuwait_hold.py. Attacks go to the side that made them.
EVENT_LINE = {'held': 'iran', 'war': 'iran', 'landing': 'iran', 'plot': 'iran', 'threat': 'iran', 'strikes': 'answer', 'cutoff': 'oil', 'rupture': 'answer', 'embassy': 'us', 'standoff': 'baghdad'}

# What a lit line means, at three scales. Shown on the page beside the line. Judgment, not reports.
MEANING = {
    'iran': {'kuwait': 'A small state has to absorb attacks that are aimed at its guest. Each one makes neutrality harder to claim.',
             'region': 'What works against Kuwait can be tried on Bahrain, Qatar and the UAE, which host US forces too.',
             'world': 'Iran shows that it can reach US forces from two directions, its own coast and southern Iraq. That keeps the price of risk in oil high.'},
    'militias': {'kuwait': 'The threat now comes over the land border too, from a neighbor that invaded in 1990.',
                 'region': 'Baghdad has to answer for groups that it does not control. If it cannot, Kuwait looks for help elsewhere.',
                 'world': 'Tehran can press the US through others and deny an order. A truce with Iran alone would not stop it.'},
    'us': {'kuwait': 'The bases bring protection and attacks at the same time. The state must defend that choice to its own people.',
           'region': 'Air defense that stays in Kuwait cannot cover ships, Saudi oil sites or Israel.',
           'world': 'Washington has to add defenses, hit back or make a deal. Each choice moves the war with Iran.'},
    'answer': {'kuwait': 'Claiming self-defense keeps the door to force open. Using it would end Kuwait\u2019s place outside the war.',
               'region': 'If Kuwait hardens, the other Gulf states find it harder to stay in the middle.',
               'world': 'Kuwait has long been a quiet go-between. One mediator fewer makes every deal in the region harder.'},
    'baghdad': {'kuwait': 'Trade, water and the sea border all need a neighbor that keeps its word.',
                'region': 'Khor Abdullah is Iraq\u2019s way to its ports. A quarrel there touches Iraq\u2019s trade as well as Kuwait\u2019s coast.',
                'world': 'Iraq and Kuwait both ship their oil through the head of the Gulf. Trouble there reaches buyers in Asia first.'},
    'gulf': {'kuwait': 'Words of support cost little. Shared radar, interceptors and money would change what Kuwait can stop.',
             'region': 'Each attack is a test of whether the Gulf states defend one another or stand alone.',
             'world': 'New defense ties, for example with Pakistan, spread the crisis to states far from the Gulf.'},
    'oil': {'kuwait': 'Oil pays for almost everything the state does. Water comes from the sea through power plants, so one hit can stop both.',
            'region': 'Neighbors share a power grid with Kuwait and would have to send electricity and water.',
            'world': 'Before the war Kuwait had become Europe\u2019s largest supplier of jet fuel, and it sells crude to Asia. A stop would show at airports and pumps.'},
    'home': {'kuwait': 'With no parliament, anger has no place to go but the street or silence. War makes both more likely.',
             'region': 'Kuwait had the Gulf\u2019s strongest parliament. Its neighbors watch what happens without one.',
             'world': 'Few direct effects, as long as the ruling family settles succession calmly.'},
}

# Dated facts for the page. Read again when a date passes.
DATES = {
    'as_of': '2026-12-27',
    'items': [
        {'date': '2026-03-01', 'text': 'An Iranian drone hit an operations center at Port Shuaiba and killed six US soldiers. The US embassy suspended its work days later.'},
        {'date': '2026-05-01', 'text': 'Armed men landed on Bubiyan island. Kuwait arrested four of them and said that they belong to Iran\u2019s Revolutionary Guards.'},
        {'date': '2026-06-03', 'text': 'Drones hit Kuwait International Airport. One person was killed and 63 were injured, the health ministry said.'},
        {'date': '2026-06-24', 'text': 'The US State Department said that its embassy in Kuwait works again.'},
        {'date': '2026-07-17', 'text': 'A strike damaged a power and water plant and started a fire. About 90% of Kuwait\u2019s drinking water comes from such plants.'},
        {'date': '2026-11-17', 'text': 'Kuwait reported drone attacks while Iran and the US traded strikes. The UAE blamed Iran.'},
        {'date': '2026-11-26', 'text': 'A drone attack killed two Italian technicians. Kuwait and Italy blame Iran. Iran denies it.'},
        {'date': '2026-12-14', 'text': 'Missiles and drones at Ali Al Salem Air Base. Iran\u2019s Revolutionary Guards claimed damage, and a US official called that false. On the same day Iraq\u2019s prime minister visited Kuwait.'},
        {'date': '2026-12-22', 'text': 'Missiles and drones again. Iran\u2019s Revolutionary Guards said that they aimed at a US Patriot system.'},
        {'date': '2026-12-24', 'text': 'Drones from Iraq. Kataib Hizballah claimed the attack. Kuwait cited its right of self-defense.'},
        {'date': '2028-05-10', 'text': 'The suspension of parliament ends at the latest, four years after the emir\u2019s order.', 'vague': 'By May 2028'},
    ],
    'sources': 'Al Jazeera; Khaleej Times; The Defense Post; Al Arabiya; Al-Araby Al-Jadeed; USNI News; The National; Dawn; The Peninsula; AP.',
}

# ── Feeds ───────────────────────────────────────────────────────────────
_GN = 'https://news.google.com/rss/search?q=%s+when:7d&hl=en&gl=US&ceid=US:en'
_GN_AR = 'https://news.google.com/rss/search?q=%s+when:7d&hl=ar&gl=KW&ceid=KW:ar'
_KW_AR = '%D8%A7%D9%84%D9%83%D9%88%D9%8A%D8%AA'                       # الكويت
RSS_FEEDS = {
    'gn_attacks': (_GN % 'Kuwait+(drone+OR+missile+OR+attack+OR+%22air+defenses%22+OR+%22air+defences%22)', 'en'),
    'gn_iran_us': (_GN % 'Kuwait+(Iran+OR+IRGC+OR+%22US+base%22+OR+Patriot+OR+Arifjan+OR+%22Ali+Al+Salem%22+OR+embassy)', 'en'),
    'gn_iraq': (_GN % 'Kuwait+(Iraq+OR+Baghdad+OR+militia+OR+%22Khor+Abdullah%22+OR+border)', 'en'),
    'gn_oil': (_GN % 'Kuwait+(oil+OR+KPC+OR+refinery+OR+Hormuz+OR+desalination+OR+%22jet+fuel%22+OR+Durra)', 'en'),
    'gn_state': (_GN % 'Kuwait+(emir+OR+citizenship+OR+cabinet+OR+GCC+OR+%22defense+agreement%22+OR+%22foreign+minister%22)', 'en'),
    'ar_attacks': (_GN_AR % (_KW_AR + '+(%D9%85%D8%B3%D9%8A%D8%B1%D8%A7%D8%AA+OR+%D8%B5%D9%88%D8%A7%D8%B1%D9%8A%D8%AE+OR+%D9%87%D8%AC%D9%88%D9%85+OR+%D8%A7%D9%84%D8%AF%D9%81%D8%A7%D8%B9%D8%A7%D8%AA)'), 'ar'),     # مسيرات صواريخ هجوم الدفاعات
    'ar_state': (_GN_AR % (_KW_AR + '+(%D8%A5%D9%8A%D8%B1%D8%A7%D9%86+OR+%D8%A7%D9%84%D8%B9%D8%B1%D8%A7%D9%82+OR+%D8%A7%D9%84%D8%AE%D8%A7%D8%B1%D8%AC%D9%8A%D8%A9+OR+%D8%A7%D9%84%D8%AC%D9%86%D8%B3%D9%8A%D8%A9)'), 'ar'),     # إيران العراق الخارجية الجنسية
}
GDELT_QUERIES = ['kuwait (drone OR missile OR attack)', 'kuwait (iran OR iraq OR militia)']
BACKUP_QUERIES = ['Kuwait drone missile attack', 'Kuwait Iran Iraq']


# ── Redis ───────────────────────────────────────────────────────────────
def _redis(cmd):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        r = requests.post(UPSTASH_REDIS_URL, headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN}, json=cmd, timeout=8)
        return r.json() if r.status_code == 200 else None
    except Exception as e:
        print('[Kuwait Rhetoric] redis %s: %s' % (cmd[0], str(e)[:100]))
        return None


def _redis_get(key):
    try:
        raw = (_redis(['GET', key]) or {}).get('result')
        return json.loads(raw) if raw else None
    except Exception:
        return None


def _redis_set(key, value, ttl=CACHE_TTL_HOURS * 3600):
    return _redis(['SET', key, json.dumps(value, default=str), 'EX', str(int(ttl))]) is not None


def load_cache():
    cached = _redis_get(REDIS_KEY_LATEST)
    if cached:
        return cached
    try:
        with open(CACHE_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def save_cache(data):
    data['cached_at'] = datetime.now(timezone.utc).isoformat()
    _redis_set(REDIS_KEY_LATEST, data, ttl=(CACHE_TTL_HOURS + 2) * 3600)     # a little longer than the scan gap, so the page never finds nothing
    try:
        with open(CACHE_FILE, 'w') as f:
            json.dump(data, f, default=str)
    except Exception:
        pass


def is_cache_fresh(data):
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(data['cached_at'])).total_seconds() < CACHE_TTL_HOURS * 3600
    except Exception:
        return False


# ── Fetching ────────────────────────────────────────────────────────────
def _row(title, desc, url, published, source, feed, lang='en'):
    return {'title': str(title or '')[:300], 'description': re.sub(r'<[^>]+>', ' ', str(desc or ''))[:400], 'url': str(url or ''),
            'published': str(published or ''), 'source': str(source or ''), 'feed_id': feed, 'feed_type': feed, 'language': lang}


def fetch_rss(feed_id, url, lang):
    if feedparser is None:
        return []
    out = []
    try:
        for e in feedparser.parse(url).entries[:MAX_PER_FEED]:
            title, source = e.get('title', ''), 'Google News'
            if ' - ' in title:                       # Google News signs each story with its outlet
                title, source = title.rsplit(' - ', 1)
            source = re.sub(r'^https?://(www\.)?', '', source.strip()).strip('/')
            out.append(_row(title, e.get('summary', ''), e.get('link', ''), e.get('published', ''), source, 'rss', lang))
    except Exception as e:
        print('[Kuwait Rhetoric] RSS %s: %s' % (feed_id, str(e)[:100]))
    return out


def _source(a):
    return (a.get('source') or {}).get('name') if isinstance(a.get('source'), dict) else a.get('source')


def _gather(days):
    n = {}
    rss = [a for fid, (url, lang) in RSS_FEEDS.items() for a in fetch_rss(fid, url, lang)]
    n['rss'] = len(rss)
    gdelt = []
    try:
        from gdelt_gateway import gdelt_fetch
        for q in GDELT_QUERIES:
            gdelt += [_row(a.get('title'), '', a.get('url'), a.get('published'), a.get('source') or 'GDELT', 'gdelt')
                      for a in gdelt_fetch(q, language='eng', timespan='%dd' % days, maxrecords=50, label='rhetoric/kuwait') or []]
    except Exception as e:
        print('[Kuwait Rhetoric] GDELT: %s' % str(e)[:100])
    n['gdelt'] = len(gdelt)
    more = []
    if n['rss'] + n['gdelt'] < 40:                   # back-up searches only when the free ones came back thin
        try:
            from newsapi_gateway import newsapi_fetch
            for q in BACKUP_QUERIES:
                more += [_row(a.get('title'), a.get('description'), a.get('url'), a.get('publishedAt') or a.get('published'), _source(a), 'newsapi')
                         for a in newsapi_fetch(q, days=days, page_size=30, label='rhetoric/kuwait') or []]
        except Exception as e:
            print('[Kuwait Rhetoric] NewsAPI: %s' % str(e)[:100])
        try:
            from brave_gateway import brave_fetch
            for q in BACKUP_QUERIES[:1]:
                more += [_row(a.get('title'), a.get('description'), a.get('url'), a.get('published'), _source(a), 'brave')
                         for a in brave_fetch(q, count=20, freshness='pw', label='rhetoric/kuwait') or []]
        except Exception as e:
            print('[Kuwait Rhetoric] Brave: %s' % str(e)[:100])
    n['backup'] = len(more)
    if direct_feeds:
        more += direct_feeds.fill('kuwait', rss + gdelt + more, days)
    seen, out = set(), []
    for a in rss + gdelt + more:
        key = (a['source'].lower(), re.sub(r'\W+', '', a['title'].lower())[:80])
        if a['title'] and a['url'] and a['url'] not in seen and key not in seen:
            seen.update((a['url'], key))
            out.append(a)
    return out, n


# ── Which line a headline belongs to ────────────────────────────────────
_US = _c(r"\bu\.s\.|\bunited states\b|\bamericans?\b|\bwashington\b|\btrump\b|\bpentagon\b|\bcentcom\b|\bstate department\b|\bpatriots?\b|\barifjan\b|\bbuehring\b|\bali al.?salem\b|أمريك|أميرك|واشنطن|البنتاغون|باتريوت|عريفجان|علي السالم")
_US_CASED = re.compile(r"(?<![A-Za-z.$])U\.?S\.?(?![A-Za-z$])")
_STATE = _c(r"^\W*kuwait(?:i|'s)?\b(?:\W+[\w'-]+){0,4}?\W+(?:condemn\w*|slam\w*|summon\w*|protest\w*|says?|warns?|vows?|urges?|calls?|demands?|reserves?|respond\w*|intercept\w*|engag\w*|repel\w*|down(?:s|ed)|counter\w*|confront\w*|expel\w*|recall\w*|signs?|buys?|deploys?|raises?|tightens?|closes?|sends?)\b|"
            r"\bkuwait\w*\b.*\b(?:self-?defen[cs]e|article 51|security council|sovereignty|air defen[cs]es?|defen[cs]e (?:minister|ministry|deal|pact|agreement)|foreign minist\w+|armed forces|army|national guard)\b|"
            r"(?:الكويت|الخارجية|الجيش الكويتي|الدفاعات)\s+(?:\S+\s+){0,3}?(?:تدين|تستنكر|تستدعي|تحتج|تطالب|تتصدى|يتصدى|تعترض|تعلن|يعلن|تؤكد|تحتفظ)")
_ANSWER_MOVE = _c(r"\bcondemn\w*|\bslam\w*|\bsummon\w*|\bprotest\w*|\bself-?defen[cs]e\b|\barticle 51\b|\bsecurity council\b|\bexpel\w*|\brecall\w*|\bintercept\w*|\bair defen[cs]es?\b|\brespond\w*|\bdeploy\w*|\b(?:defen[cs]e|security) (?:deal|pact|agreement|cooperation)\b|\bwarn\w*|\baccus\w*|\bblam\w*|\bdemand\w*|\bvow\w*|تدين|تستنكر|تستدعي|تحتج|تطالب|تتصدى|يتصدى|تعترض|الدفاع عن")
_BAGHDAD = _c(r"\biraqi?\b|\bbaghdad\b|\bbasra\b|\bzaidi\b|\bkhor abdull?ah\b|\bumm qasr\b|\bfaw\b|العراق|بغداد|خور عبد ?الله|البصرة|الزيدي")
_BAGHDAD_MOVE = _c(r"\bborders?\b|\bkhor abdull?ah\b|\bcommittee\b|\btalks\b|\bagree\w*|\breject\w*|\barrest\w*|\bvisit\w*|\bmeet\w*|\bsummon\w*|\bcondemn\w*|\binvestigat\w*|\bpledge\w*|\bdemand\w*|\burg\w*|\bsovereignty\b|\bprotest\w*|الحدود|خور|لجنة|يدين|تدين|تحقيق|اعتقال|زيارة|يلتقي|استدعاء")
_GULF = _c(r"\bgcc\b|\bgulf (?:cooperation council|states?|arab states|leaders|summit)\b|\bsaudi\w*|\buae\b|\bemirat\w*|\bqatar\w*|\bbahrain\w*|\boman\w*\b|\barab league\b|\bpakistan\w*|\bturk\w+|\bfrance\b|\bfrench\b|\bbrit\w+|\buk\b|\bjordan\w*|\begypt\w*|مجلس التعاون|الخليج|السعودية|الإمارات|قطر|البحرين|الجامعة العربية|باكستان|الأردن|مصر")
_GULF_MOVE = _c(r"\bcondemn\w*|\bsolidarity\b|\bsupport\w*|\bstand\w* with\b|\bdefen[cs]e\b|\bsummit\b|\bjoint\b|\bpact\b|\bagreement\b|\bcalls?\b|\bmeet\w*|\btroops\b|\bdeploy\w*|تدين|يدين|تدينان|تضامن|دعم|قمة|اتفاق|دفاع|مشترك")
_OIL = _c(r"\boil\b|\bcrude\b|\bkpc\b|\bknpc\b|\bkoc\b|\bkufpec\b|\brefiner\w+|\bbarrels?\b|\bopec\w*|\bjet fuel\b|\bdiesel\b|\blng\b|\bgas (?:field|supply|imports?)\b|\bdurra\b|\bdorra\b|\bal-?zour\b|\bmina (?:al.?ahmadi|abdull?ah)\b|\bshuaiba\b|\bhormuz\b|\bdesalinat\w+|\bpower (?:cuts?|plants?|stations?|grid|outages?)\b|\belectricity\b|\bwater (?:supply|plant|stocks?|reserve\w*)\b|\bairport\b|\bairways\b|\bshuwaikh\b|\btankers?\b|النفط|نفط|مصفاة|البترول|الدرة|الزور|هرمز|الكهرباء|تحلية|المياه|المطار|ناقلة|ميناء")
_OIL_MOVE = _c(r"\bhalt\w*|\bcut(?:s|ting)?\b|\bshut\w*|\bstop\w*|\bfall(?:s|ing)?\b|\bfell\b|\bdrop\w*|\brise\w*|\brecover\w*|\bresum\w*|\breroute\w*|\bforce majeure\b|\bshortage\b|\bstrike\w*|\bstruck\b|\bhit\b|\battack\w*|\bfire\b|\bdamag\w*|\boutage\w*|\bclos\w*|\bdivert\w*|\bsuspend\w*|\bcancel\w*|\bdispute\w*|\binsurance\b|\breserves?\b|توقف|تعليق|انخفاض|ارتفاع|حريق|هجوم|استهداف|إغلاق|أضرار|تراجع")
_HOME = _c(r"\bemir\b|\bamir\b|\bsheikh (?:mishal|sabah|ahmad)\b|\bcrown prince\b|\bcitizenships?\b|\bnationality\b|\bparliament\b|\bnational assembly\b|\bcabinet\b|\bdecree\w*|\bbidoo?n\b|\bshi[ai']\w*|\bopposition\b|\bconstitution\w*|\bactivists?\b|\barrest\w*|\bprime minister\b|أمير|الأمير|ولي العهد|الجنسية|مجلس الأمة|مجلس الوزراء|مرسوم|البدون|الدستور")
_HOME_MOVE = _c(r"\brevok\w*|\bstrip\w*|\bwithdr\w*|\bsuspend\w*|\bdissol\w*|\barrest\w*|\bdetain\w*|\bprotest\w*|\bdecree\w*|\breshuffl\w*|\bresign\w*|\bdies\b|\bdeath of\b|\bill\b|\bhospital\w*|\bsentenc\w*|\bcritic\w*|\bappoint\w*|سحب|إسقاط|فقد|مرسوم|اعتقال|استقالة|تعديل|وفاة|تعيين")
_ROUTINE = _c(r"\bcongratulat\w*|\bcables?\b|\bcondolences?\b|\bgreetings?\b|\bnational day\b|\btemperatures?\b|\bweather\b|\bexchange rate\b|\bprayer\b|\brecipe\w*|\btourism\b|\bfestival\b|\bmall\b|\bconcert\b|\breal estate\b|تهنئة|يهنئ|برقية|تعزية|الطقس|مهرجان|أسعار صرف")


_NOT_A_NEWSROOM = _c(r"\bbritannica\b|\bwikipedia\b|\bfootball\.com\b|\bsofascore\b|\bflashscore\b")


def headline(a):
    return hold._norm(hold._ER.headline_of(a))


def passes_country_gate(a):
    """'kuwait', 'wider' (a story next door that the rules read) or ''. The headline decides."""
    t = headline(a)
    if hold.classify(t) in ('standoff', 'us_iran_deal'):
        return 'kuwait' if hold._KUWAIT.search(t) else 'wider'
    if not hold._KUWAIT.search(t) or hold._NOT_NEWS.search(t) or _ROUTINE.search(t) or hold._EMIR_KNOWN.search(t) or _NOT_A_NEWSROOM.search(str(a.get('title') or '') + ' ' + str(a.get('source') or '')):
        return ''
    return 'kuwait'


def lines_of(a):
    """Every line that a story belongs to."""
    t, raw = headline(a), str(a.get('title') or '')
    got, hit, kind = [], hold.attack_in(t), hold.classify(t)
    side = (hit or {}).get('side') or (hold.side_of(t) if kind in ('threat', 'vague_threat', 'plot', 'landing', 'held', 'war') else '')
    if side == 'iran' or hold._IRAN.search(hold._PRO_IRAN.sub(' ', t)):
        got.append('iran')
    if side == 'iraq' and hold._MILITIA.search(t) or hold._MILITIA.search(t):
        got.append('militias')
    if _US.search(t) or _US_CASED.search(raw) or (hit or {}).get('us'):
        got.append('us')
    if _STATE.search(t) or kind in ('strikes', 'rupture', 'plot'):
        got.append('answer')
    if _BAGHDAD.search(t) and not (hold._MILITIA.search(t) and not _BAGHDAD_MOVE.search(t)) or kind in ('talks', 'talks_fail', 'launchers', 'standoff'):
        got.append('baghdad')
    if _GULF.search(t):
        got.append('gulf')
    if _OIL.search(t) or kind == 'cutoff':
        got.append('oil')
    if _HOME.search(t) and not hit and not re.search(r"\biraq\w*\W+(?:\w+\W+)?prime minister\b", t, re.I) or kind == 'succession':
        got.append('home')
    return got


# ── How strong one report is ────────────────────────────────────────────
def rung(aid, t):
    """1 a mention, 2 a move, a threat or an attack. The level rules decide anything higher."""
    if aid in ('iran', 'militias'):
        return 2 if hold.attack_in(t) or hold.classify(t) in ('threat', 'vague_threat', 'plot', 'landing', 'held', 'war', 'rupture', 'stand_down') else 1
    rx = {'us': _c(r"\battack\w*|\bstrike\w*|\bstruck\b|\bhit\b|\btarget\w*|\bdeploy\w*|\btroops\b|\bpatriots?\b|\bembassy\b|\balert\b|\bdrone\w*|\bmissile\w*|هجوم|استهداف|قاعدة|باتريوت|السفارة"),
          'answer': _ANSWER_MOVE, 'baghdad': _BAGHDAD_MOVE, 'gulf': _GULF_MOVE, 'oil': _OIL_MOVE, 'home': _HOME_MOVE}[aid]
    return 2 if rx.search(t) else 1


def _outlet(a):
    return hold._shown(a, hold._sf._outlet_name(a) or '') or str(a.get('source') or '')


def _item(a):
    return {'title': str(a.get('title') or ''), 'url': str(a.get('url') or ''), 'source': _outlet(a), 'outlet': _outlet(a), 'published': str(a.get('published') or ''), 'language': a.get('language') or 'en'}


def _of(i):
    """An item of the hold file, in the shape that the page reads."""
    return dict(i or {}, source=(i or {}).get('outlet', ''), language='ar' if re.search(r'[\u0600-\u06ff]', (i or {}).get('title', '')) else 'en') if i else None


def _when(a):
    try:
        return hold._sf._when(a, datetime.now(timezone.utc)).timestamp()
    except Exception:
        return 0


def attack_level(info, side):
    """What the attacks of one side read, by the same rules: harm L4, a launch L3."""
    best = 0
    now = hold._ts(info.get('now')) or datetime.now(timezone.utc)
    for a in info.get('attacks') or []:
        if a['side'] == side and (now - hold._ts(a['last'])).days < hold.KEEP_DAYS:
            best = max(best, 4 if a['harm'] else 3)
    return best


def read_line(aid, articles, info):
    """One line: its level, its outlets and its headlines. L2 needs two outlets. Above L2, the level rules decide."""
    mine = [e for e in info['events'] if EVENT_LINE.get(e['id']) == aid]
    top = max([e['level'] for e in mine] or [0])
    if aid == 'militias':
        top = max(top, attack_level(info, 'iraq'))
    rated = [(rung(aid, headline(a)), _outlet(a).lower(), a) for a in articles]
    two = len({p for r, p, _ in rated if r >= 2}) >= 2
    out = {'level': max(top, 2 if two else 1 if rated else 0), 'raw_max': max([r for r, _, _ in rated] or [0]), 'outlets_at_level': len({p for r, p, _ in rated if r >= 2}), 'held_by_two_outlet_rule': any(r >= 2 for r, _, _ in rated) and not two and not top}
    ranked = sorted(rated, key=lambda x: (-x[0], not hold.attack_in(headline(x[2])), x[2].get('language') != 'en', -_when(x[2])))
    items = [_of(e['item']) for e in mine] + [_item(a) for _, _, a in ranked]
    seen, tops = set(), []
    for i in items:
        k = re.sub(r'\W+', '', i['title'].lower())[:70]
        if k not in seen:
            seen.add(k)
            tops.append(i)
    return out, tops[:8]


# ── Red lines, early warnings, green lines ──────────────────────────────
RED = [
    ('held', 'A foreign force holds Kuwaiti ground', 'It has not happened since 1991. Every Gulf state and the US would have to answer.'),
    ('war', 'Kuwait and Iran or Iraq fight openly', 'Kuwait has a small army and large partners. Its war would become theirs.'),
    ('mass', 'Attacks kill 20 or more people in a week', 'This would show that the air defenses no longer hold.'),
    ('cutoff', 'Attacks stop most oil exports, or cut power or water to most of the country', 'L4 at once, and L5 after three days. Water and power come from the same plants.'),
    ('harm', 'An attack kills or injures, or hits a working site', 'On November 26 two Italian technicians were killed. That ended the idea that the attacks only pass overhead.'),
    ('landing', 'Armed men land on Kuwaiti soil, or clash with Kuwait at sea', 'It happened in May 2026 on Bubiyan island, when Kuwait accused Iran\u2019s Revolutionary Guards.'),
    ('strikes', 'Kuwait confirms that it struck another country', 'Kuwait would no longer stand outside the war.'),
    ('campaign', 'A third attack within 30 days', 'One stopped launch is a scare. Three are a campaign, even when nobody is hurt.'),
    ('launch', 'A launch at Kuwait, stopped or without reported harm', 'Sirens sound and flights divert. The next one may get through.'),
    ('threat', 'Iran or a named militia threatens a named target in Kuwait', 'A named target turns words into a warning that people must act on.'),
    ('plot', 'An armed plot with a foreign hand is stopped', 'It moves the conflict inside the borders.'),
    ('rupture', 'Kuwait or a neighbor expels an ambassador or cuts ties', 'It closes a channel that calms crises.'),
    ('embassy', 'The US embassy suspends its work', 'Companies and airlines follow such a step.'),
    ('standoff', 'A naval standoff in Khor Abdullah or at the Durra gas field', 'Three states claim parts of these waters: Kuwait, Iraq and Iran. Saudi Arabia shares the gas field.'),
]
WARNINGS = [
    ('vague_threat', 'Iran or a militia threatens Kuwait with no named target', 'This is an early warning. It does not move the level.'),
    ('recall', 'Kuwait or a neighbor calls its ambassador home', 'A recall is one step short of an expulsion, because the ambassador can return. It does not move the level.'),
    ('launchpad', 'Reports say that strikes were launched from Kuwaiti soil', 'Iran and the militias use this as their reason to attack. It does not move the level.'),
    ('reported_strike', 'Outlets report a Kuwaiti strike abroad that Kuwait does not confirm', 'The level moves only when Kuwait confirms it.'),
    ('talks_fail', 'Iraq or Kuwait rejects a border deal', 'Border disputes stay at L2 until ships or soldiers face each other.'),
    ('leave', 'A government tells its citizens to leave Kuwait', 'Embassies see intelligence that the public does not.'),
    ('succession', 'A change of emir', 'A lawful succession keeps the level at L2. The crown prince is named, so the state goes on.'),
]
GREEN = [
    ('stand_down', 'Armed groups in Iraq are told to stop their attacks', 'Orders matter only when the launches stop.'),
    ('launchers', 'Iraq arrests people who launched attacks', 'It would show that Baghdad can act against the groups.'),
    ('talks', 'Kuwait and Iraq make progress on the border', 'A settled sea border would remove the oldest quarrel.'),
    ('us_iran_deal', 'The US and Iran agree a truce', 'It would take away the main reason for the attacks.'),
]


def red_rows(info):
    live = {e['id']: e for e in info['events']}
    rows = []
    for rid, label, why in RED:
        one = (info.get('watch') or {}).get('one_' + rid)
        if rid in live:
            status, items = 'BREACHED', [_of(live[rid]['item'])]
            if rid == 'campaign':
                why = 'Kuwait was attacked %d times in 30 days: %s.' % (live[rid]['n'], live[rid]['days'])
        elif rid == 'launch' and info.get('single'):
            status, items = 'APPROACHING', [_of(info['single'][0]['item'])]
        else:
            status, items = ('APPROACHING', [_of(one['item'])]) if one else ('WATCHING', [])
        if status == 'APPROACHING':
            why = 'One outlet reports it. The rule needs two. ' + why
        rows.append({'id': rid, 'level': live[rid]['level'] if rid in live else hold.LEVEL_OF[rid], 'label': label, 'why': why, 'status': status, 'items': items})
    return rows


def soft_rows(table, found):
    rows = []
    for rid, label, why in table:
        hit = (found or {}).get(rid)
        n = (hit or {}).get('outlets', 0)
        rows.append({'id': rid, 'label': label, 'status': 'ACTIVE' if n >= 2 else 'REPORTED' if n else 'WATCHING', 'items': [_of(hit['item'])] if hit else [],
                     'why': why + ' ' + ('%d outlets report it this week.' % n if n >= 2 else 'One outlet reports it this week.' if n else 'No report this week.')})
    return rows


# ── Words for the page and the regional summary ─────────────────────────
# The regional summary reads 'diplomatic' as a step toward calm, so no pressure is tagged that way.
AXIS = {'iran': 'kinetic', 'militias': 'kinetic', 'us': 'kinetic', 'answer': 'governance', 'baghdad': 'governance', 'gulf': 'governance', 'oil': 'economic', 'home': 'governance'}
SHORT = {'baghdad': 'the border with Iraq and Baghdad\u2019s part are in the news.', 'oil': 'oil, power or transport is in the news.', 'home': 'the state at home is in the news.', 'gulf': 'the Gulf states and partners take a position.', 'answer': 'the state answers the attacks.'}


def _signals(level, info, A, watch, good):
    sigs = []

    def add(lv, kind, icon, short, long_, prio, axis='kinetic', mean='', sources=()):
        # The regional page and the GPI show one text only, so it has to say what happened (Dec 27 2026).
        whole = 'Kuwait: ' + short[11:] if short.startswith('Kuwait was ') else short if short.startswith('Kuwait') else 'Kuwait: ' + short
        sigs.append({'level': lv, 'type': kind, 'priority': prio, 'category': kind, 'pressure_type': axis, 'theatre': 'kuwait', 'icon': icon, 'color': SIG_COLOR.get(lv, '#6b7280'),
                     'short_text': ('%s %s' if short.startswith('Kuwait') else '%s Kuwait: %s') % (FLAG, short), 'long_text': long_, 'feed_text': (whole + ' ' + long_).strip(), 'meaning': mean, 'sources': [s for s in sources if s and s.get('title')][:3]})
    red = {r[0]: r for r in RED}
    events = info['events'][:3]
    if any(e['id'] in ('campaign', 'harm') for e in events):                 # the launch is inside them
        events = [e for e in events if e['id'] != 'launch']
    for i, e in enumerate(events):
        add(e['level'], 'tripwire', '\U0001F6A8', e['say'] + '.', '%d outlets report the newest event.' % e['outlets'], 13 - i, 'economic' if e['id'] == 'cutoff' else 'governance' if e['id'] in ('rupture', 'embassy') else 'kinetic',
            info.get('ripple') or red[e['id']][2], [_of(e['item'])])
    for aid in ('iran', 'us'):
        if A[aid]['level'] >= 2 and A[aid].get('plain'):
            top = (A[aid]['top_articles'] or [{}])[0]
            add(A[aid]['level'], 'actor_signal', ACTORS[aid]['icon'], A[aid]['plain'], '\u201c%s\u201d (%s).' % (top.get('title', '')[:180], top.get('source', '')) if top else '', 9, 'kinetic', MEANING[aid]['kuwait'], A[aid]['top_articles'][:2])
    for w in watch:
        if w['status'] == 'ACTIVE':
            add(2, 'actor_signal', '\u26A0\uFE0F', w['label'][0].lower() + w['label'][1:] + '.', w['why'], 8, 'kinetic', '', w['items'])
    for aid in ('oil', 'baghdad', 'answer', 'home'):
        if A[aid]['level'] >= 2 and A[aid]['top_articles']:
            top = A[aid]['top_articles'][0]
            add(A[aid]['level'], 'actor_signal', ACTORS[aid]['icon'], SHORT[aid], '\u201c%s\u201d (%s).' % (top['title'][:180], top['source']), 6 if aid == 'oil' else 5, AXIS[aid], MEANING[aid]['kuwait'], A[aid]['top_articles'][:2])
    for g in good:
        if g['status'] == 'ACTIVE':
            add(2, 'actor_signal', '\U0001F54A\uFE0F', g['label'][0].lower() + g['label'][1:] + '.' if not g['label'].startswith(('Iraq', 'Kuwait', 'The US')) else g['label'] + '.', g['why'], 6, 'diplomatic', '', g['items'])
    sigs.sort(key=lambda s: (-s['priority'], -s['level']))
    return sigs[:10]


def _summary(level, H):
    info, word = H['info'], PLATFORM_LABELS[level].lower()
    top = (info['events'] or [None])[0]
    say = top['say'] if top else H['reason']
    parts = ['Kuwait is at L%d, which means %s \u201c%s\u201d posture, because %s.' % (level, 'an' if word[0] in 'aeiou' else 'a', word, say)]
    if top and top['id'] == 'campaign':
        sides = set(top.get('sides') or [])
        who = 'Iran itself and a militia in Iraq that Iran backs are both named as attackers.' if sides >= {'iran', 'iraq'} else 'Iran is named as the attacker.' if 'iran' in sides else 'A militia in Iraq that Iran backs is named as the attacker.' if sides else ''
        newest = (info['attacks'] or [{}])[0]
        parts += [who, 'No two outlets report damage, injuries or deaths from the newest attack.' if not newest.get('harm') else 'The newest attack did harm.']
    elif len(info['events']) > 1 and info['events'][1]['id'] != 'launch':
        parts.append('Also: %s.' % info['events'][1]['say'])
    return ' '.join(p for p in parts if p)


def _so_what(level, info, A, watch, good):
    """The bullets of the page's "So what" card, the most important first. Judgment, in plain words."""
    out = []

    def add(w, text, **kw):
        out.append(dict({'weight': w, 'bullet': text}, **kw))
    ids = {e['id'] for e in info['events']}
    sides = {a['side'] for a in info['attacks'] if a['side'] and (hold._ts(info['now']) - hold._ts(a['last'])).days < hold.KEEP_DAYS}
    if info.get('trigger'):
        add(1.0, next(r[2] for r in RED if r[0] == info['trigger']) + ' ' + info['line'])
    elif level == 1:
        add(1.0, 'A month passed with no attack, threat or standoff. The bases and the border dispute are still there.')
    else:
        add(0.95, 'Nothing new hit Kuwait this week. It stays at L2 because the reasons for an attack have not gone: US bases, no final deal between the US and Iran, and an open sea border with Iraq.')
    if sides >= {'iran', 'iraq'}:
        add(0.97, 'Kuwait is under fire from two directions in one week: from Iran, and from Iraq. Its radar and interceptors were set up for the first. A drone from southern Iraq flies a short way and gives little warning.')
    elif sides:
        add(0.9, 'The attack came from %s. Watch whether the other side joins in, because two directions stretch the same air defenses.' % ('Iran' if 'iran' in sides else 'Iraq'))
    if ids & {'launch', 'campaign', 'harm'}:
        add(0.94, 'For US readiness: air defense that guards bases in Kuwait cannot guard ships or other allies. Washington can add more, hit the launch sites or look for a truce that also covers the groups in Iraq.')
        add(0.92, 'For Kuwait: it calls the attacks a breach of its sovereignty and claims self-defense, and it still leaves Baghdad a way out. The sign of a real change would be an expelled ambassador, a strike of its own, or bases closed to US attacks.')
    if A['oil']['level'] >= 2:
        add(0.85, 'Oil is the way that this reaches the rest of the world. Kuwait has no pipeline around Hormuz, and before the war it had become Europe\u2019s largest supplier of jet fuel.')
    if any(g['id'] == 'stand_down' and g['status'] != 'WATCHING' for g in good):
        add(0.83, 'An order to stop attacks from Iraq is reported. It counts when launches stop, not when it is announced.')
    if any(w['id'] == 'launchpad' and w['status'] != 'WATCHING' for w in watch):
        add(0.82, 'Reports of strikes from Kuwaiti soil give Iran and the militias a reason to aim here. Kuwait\u2019s claim to stand outside the war depends on that point.')
    if A['home']['level'] >= 2:
        add(0.6, 'War gives the state a reason for hard decisions at home. With no parliament, the courts and the ruling family are the only brakes left.')
    add(0.3, 'Can Kuwait stay out of a war that is fought over its soil? Watch three things: who the next attack kills, what Baghdad does about the launch sites, and what the US fires from Kuwaiti bases.', standing=True)
    out.sort(key=lambda b: -b['weight'])
    return out[:6]


# ── Scoring (pure: the tests run it on a fixed list) ────────────────────
def score_articles(articles, now=None, redis_get=None, redis_set=None):
    now = now or datetime.now(timezone.utc)
    kept = [(passes_country_gate(a), a) for a in articles]
    gated = [a for g, a in kept if g]
    H = hold.state(gated, redis_get or (lambda k: None), redis_set or (lambda *a, **k: True), now)
    H['info']['now'] = now.isoformat()
    by = {k: [] for k in ACTORS}
    for a, g in ((a, g) for g, a in kept if g == 'kuwait' or g == 'wider' and hold.classify(headline(a)) == 'standoff'):
        for aid in lines_of(a):
            by[aid].append(a)
    A = {}
    for aid, meta in ACTORS.items():
        lad, tops = read_line(aid, by[aid], H['info'])
        A[aid] = {'name': meta['name'], 'icon': meta['icon'], 'flag': meta['icon'], 'role': meta['role'], 'vector': meta['vector'], 'level': lad['level'], 'ladder': lad, 'plain': '',
                  'article_count': len(by[aid]), 'outlet_count': len({_outlet(a).lower() for a in by[aid]}), 'baseline': meta['baseline'], 'top_articles': tops, 'tripwires': [], 'meaning': MEANING[aid]}
    return {'gated': gated, 'rejected': len(articles) - len(gated), 'hold': H, 'actors': A, 'by': by, 'now': now}


def wheel_lines(S, redis_get=None, redis_set=None):
    """Iran's line and the US line. This file is the only writer of both."""
    now, info, out = S['now'], S['hold']['info'], {}
    get = redis_get or (lambda k: None)
    try:
        out['iran'] = hold.iran_line(info, get('spoke:iran:kuwait'), now)
    except Exception as e:
        print('[Kuwait Rhetoric] Iran line skipped: %s' % str(e)[:120])
    try:
        import us_spoke_countries
        import us_spokes
        built = us_spokes.build('kuwait', S['gated'], source='rhetoric_tracker_kuwait', now=now, **us_spoke_countries.COUNTRIES['kuwait'])
        out['us'] = hold.us_line(info, built, get('spoke:us:kuwait'), now)
    except Exception as e:
        print('[Kuwait Rhetoric] US line skipped: %s' % str(e)[:120])
    for hub, p in out.items():
        p['theatre_level'] = S['hold']['level']
        if redis_set:
            redis_set('spoke:%s:kuwait' % hub, p, ttl=SPOKE_TTL_HOURS * 3600)
    return out


# ── The result ──────────────────────────────────────────────────────────
RULE_TEXT = ('Kuwait rests at L2. Two or more outlets are needed for L3 and up, and an event stays for seven days after its newest report. L3: a launch at Kuwait that is stopped or does no reported harm, a threat by Iran or a named '
             'militia against a named target, a foiled armed plot with a foreign hand, an expelled ambassador or cut ties, a US embassy that suspends work, or a naval standoff. L4: an attack that kills, injures or hits a working site, armed '
             'men who land or clash at sea, a Kuwaiti strike abroad that Kuwait confirms, or a third attack in 30 days. L5: a foreign force holds Kuwaiti ground, attacks stop most oil exports or cut power or water to most of the country for '
             'three days, attacks kill 20 or more people in a week, or open war with Iran or Iraq. L1: 30 days with none of these. The attacker\u2019s own words about damage or deaths do not count, so a claim makes L3 at most. An ambassador who is only called home does not count. The number of stories never moves the level, and no '
             'other country\u2019s level lifts it.')


def build_result(S, articles, counts, recency, hubs, days, started):
    now, H, A = S['now'], S['hold'], S['actors']
    level, info = H['level'], H['info']
    for aid in ('iran', 'us'):
        p = (hubs or {}).get(aid)
        if isinstance(p, dict) and p.get('level') is not None:
            A[aid]['level'], A[aid]['plain'], A[aid]['lean'] = int(p['level']), p.get('plain') or '', p.get('lean') or ''
            first = [_of(e) for e in p.get('evidence') or []]
            A[aid]['top_articles'] = (first + [t for t in A[aid]['top_articles'] if t['title'] not in {f['title'] for f in first}])[:8]
    vectors = {v: max(A[m]['level'] for m in members) for v, members in VECTOR_GROUPS.items()}
    red, watch, good = red_rows(info), soft_rows(WARNINGS, info['watch']), soft_rows(GREEN, info['good'])
    lit = [r for r in red if r['status'] != 'WATCHING']
    kinetic = {'held', 'war', 'mass', 'harm', 'landing', 'strikes', 'campaign', 'launch', 'cutoff'}
    top = (info['events'] or [None])[0]
    iso = now.isoformat()
    result = {
        'success': True, 'country': 'kuwait', 'country_display': 'Kuwait', 'module': 'rhetoric_tracker_kuwait', 'version': MODULE_VERSION,
        'theatre_level': level, 'theatre_label': PLATFORM_LABELS[level], 'theatre_score': min(100, level * 20), 'composite_level': level,
        'kinetic_level': max([e['level'] for e in info['events'] if e['id'] in kinetic] or [0]), 'level_hold': info,
        'level_act': {'at': level, 'say': (top['say'] if top else H['reason']) + '.', 'item': _of(top['item']) if top else {}},
        'vectors_meta': [{'id': v, 'name': VECTOR_LABELS[v], 'actors': m} for v, m in VECTOR_GROUPS.items()],
        'vector_levels': {k: 'L%d' % v for k, v in vectors.items()}, 'vector_levels_platform': vectors, 'vector_labels': VECTOR_LABELS,
        'actor_order': list(ACTORS), 'actor_summaries': A, 'actors': {k: {'name': v['name'], 'escalation_level': v['level']} for k, v in A.items()},
        'attacks': [dict(a, item=_of(a['item']), items=[_of(i) for i in a['items']], harm_item=_of(a['harm_item'])) for a in info['attacks']],
        'red_line_rows': red, 'early_warnings': watch, 'green_lines': good,
        'red_lines': {'triggered': [{'id': r['id'], 'status': r['status'], 'severity': 'surge' if r['level'] >= 4 else 'high', 'label': r['label'], 'note': r['label'] + '.'} for r in lit],
                      'breached_count': sum(r['status'] == 'BREACHED' for r in lit), 'approaching_count': sum(r['status'] == 'APPROACHING' for r in lit)},
        'dates': dict(DATES, items=[dict(d, ahead=datetime.fromisoformat(d['date']).date() >= now.date()) for d in DATES['items']]),
        'l5_gate': {'kinetic': level >= 5, 'any': level >= 5, 'fired': [info['trigger']] if level >= 5 else [], 'reason': RULE_TEXT},
        'spokes': {k: {'level': A[k]['level'], 'node_class': ((hubs or {}).get(k) or {}).get('node_class', '')} for k in ('iran', 'us')},
        'ripple_lines': [dict({'id': k, 'name': ACTORS[k]['name'], 'icon': ACTORS[k]['icon'], 'level': A[k]['level'], 'lit': A[k]['level'] >= 2, 'plain': A[k].get('plain', ''),
                               'item': (A[k]['top_articles'] or [None])[0] if A[k]['level'] >= 2 else None}, **MEANING[k]) for k in ACTORS],
        'article_count': len(S['gated']), 'total_articles': len(S['gated']), 'total_articles_scanned': len(S['gated']), 'articles_scanned': len(articles), 'articles_rejected_by_gate': S['rejected'],
        'evidence_rules': {'stale_dropped': (recency or {}).get('dropped_stale', 0), 'not_about_country': S['rejected']},
        'source_breakdown': counts, 'recency': recency, 'days_analyzed': days, 'scan_date': iso, 'last_updated': iso, 'scanned_at': iso, 'cached': False,
        'scan_time_seconds': round(time.time() - started, 1),
    }
    result['top_signals'] = _signals(level, info, A, watch, good)
    result['so_what_bullets'] = _so_what(level, info, A, watch, good)
    result['so_what'] = {'factor': result['so_what_bullets'][0]['bullet']}       # the shape that the regional summary reads
    result['executive_summary'] = _summary(level, H)
    try:
        import level_gate
        result = level_gate.apply(result, 'kuwait', ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()}, floor=level, cap=level, floor_reason=H['reason'].rstrip('.'), name='Kuwait')
    except Exception as e:
        print('[Kuwait Rhetoric] level gate skipped: %s' % str(e)[:80])
    # kuwait_hold.py has the last word on the level.
    for k in ('theatre_level', 'composite_level'):
        result[k] = level
    result['theatre_label'] = PLATFORM_LABELS[level]
    item = info.get('item') or {}
    result['level_explainer'] = dict(result.get('level_explainer') or {}, level=level, label=PLATFORM_LABELS[level], sentence=result['executive_summary'], headline=item.get('title', ''), outlet=item.get('outlet', ''))
    return result


def watch_threats(result, articles):
    """Threats by Iran and by the groups in Iraq, counted against their own past: a flag for the page.
    A named target is an event of the level rules. A pattern of vague words is shown and lifts nothing."""
    try:
        import rhetoric_pattern as rp
        target = {'name': 'Kuwait', 'names': ['kuwait', 'kuwaiti', 'ali al salem', 'arifjan', '\u0627\u0644\u0643\u0648\u064a\u062a', '\u0643\u0648\u064a\u062a\u064a']}
        militias = {'name': 'armed groups in Iraq', 'adj': 'militia', 'names': ['kataib hezbollah', 'kataib hizballah', 'islamic resistance in iraq', 'iraqi militia', 'iraqi militias', 'nujaba', '\u0643\u062a\u0627\u0626\u0628 \u062d\u0632\u0628 \u0627\u0644\u0644\u0647', '\u0627\u0644\u0641\u0635\u0627\u0626\u0644'], 'channels': [], 'not_names': []}
        rp.TARGETS.setdefault('kuwait', target)
        rp.ACTORS.setdefault('iraqi_militias', militias)
        read = rp.read_target(articles, 'kuwait', [('iran', None), ('iraqi_militias', 'iran')])
        if isinstance(read, dict):
            read = dict(read, lift=0)
            result['rhetoric_pattern'] = dict(read, actors={k: dict(v, statements=(v.get('statements') or [])[:5]) for k, v in (read.get('actors') or {}).items()})
    except Exception as e:
        print('[Kuwait Rhetoric] threat reading skipped: %s' % str(e)[:80])
    return result


def scan_kuwait_rhetoric(force=False, days=7):
    global _last_scan_started_at
    _last_scan_started_at = datetime.now(timezone.utc)
    t0 = time.time()
    print('[Kuwait Rhetoric] === scan start (force=%s days=%s) ===' % (force, days))
    articles, counts = _gather(days)
    try:
        from recency_gate import filter_recent
        articles, recency = filter_recent(articles, days)
    except Exception as e:
        recency = {'error': str(e)[:100]}
    _RECENCY['last'] = recency
    try:
        articles, voices = tracker_discipline.split_voice(articles, {})
    except Exception:
        voices = []
    S = score_articles(articles, redis_get=_redis_get, redis_set=_redis_set)
    hubs = wheel_lines(S, _redis_get, _redis_set)
    try:                            # Dec 27 2026: an attack here on Chinese workers belongs to the attacker's line, not to Kuwait
        import china_gulf_lines
        china_gulf_lines.run('kuwait', articles)
    except Exception as e:
        print('[China lines] kuwait skipped: %s' % str(e)[:80])
    result = watch_threats(build_result(S, articles, counts, recency, hubs, days, t0), articles)
    result['voice_of_lane'] = {'label': 'State media, watched and never scored', 'items': voices[:8]}
    save_cache(result)
    level, now, trig = result['theatre_level'], result['last_updated'], result['level_hold']['trigger']
    _redis_set(FINGERPRINT_KEY, {'ts': now, 'theatre': 'kuwait', 'country': 'kuwait', 'theatre_level': level, 'kinetic_level': result['kinetic_level'], 'spokes': result['spokes'], 'trigger': trig,
                                 'attacks_30_days': next((e['n'] for e in result['level_hold']['events'] if e['id'] == 'campaign'), None)}, ttl=14 * 3600)
    _redis(['LPUSH', HISTORY_KEY, json.dumps({'scanned_at': now, 'theatre_level': level, 'kinetic_level': result['kinetic_level'], 'trigger': trig, 'red_lines_count': result['red_lines']['breached_count'], **result['vector_levels_platform']})])
    _redis(['LTRIM', HISTORY_KEY, '0', '335'])
    print('[Kuwait Rhetoric] done in %ss -- L%s (%s), %d of %d articles about Kuwait. Iran line L%s, US line L%s, %d attacks on record. Newest: %s'
          % (result['scan_time_seconds'], level, trig or 'resting level', result['article_count'], len(articles), result['spokes']['iran']['level'], result['spokes']['us']['level'], len(result['attacks']),
             (result['level_hold']['item'] or {}).get('title', 'none')[:90]))
    return result


# ── Background and endpoints ────────────────────────────────────────────
def _run_once():
    """One scan at a time. Returns None when another one is running."""
    global _scan_running
    with _scan_lock:
        if _scan_running:
            return None
        _scan_running = True
    try:
        return scan_kuwait_rhetoric(force=True)
    finally:
        with _scan_lock:
            _scan_running = False


def _background_loop():
    time.sleep(INITIAL_SCAN_DELAY_SECONDS)
    while True:
        try:
            cached = load_cache()
            if not (cached and is_cache_fresh(cached) and cached.get('version') == MODULE_VERSION):
                _run_once()
            time.sleep(BACKGROUND_REFRESH_HOURS * 3600)
        except Exception as e:
            print('[Kuwait Rhetoric] background error: %s' % str(e)[:150])
            time.sleep(600)


def register_kuwait_rhetoric_routes(app, start_background=True):
    from flask import jsonify, request

    @app.route('/api/rhetoric/kuwait', methods=['GET', 'OPTIONS'])
    def api_kw_rhetoric():
        if request.method == 'OPTIONS':
            return ('', 204)
        force = request.args.get('refresh', '').lower() in ('true', '1', 'yes')
        cached = load_cache()
        if cached and not force:
            cached['cached'] = True
            if not is_cache_fresh(cached):
                cached['stale'] = True
                threading.Thread(target=_run_once, daemon=True).start()
            return jsonify(cached)
        fresh = _run_once()
        if fresh is None:
            return jsonify(dict(cached, cached=True) if cached else {'success': True, 'pending': True, 'country': 'kuwait'})
        return jsonify(fresh)

    @app.route('/api/rhetoric/kuwait/debug', methods=['GET'])
    def api_kw_rhetoric_debug():
        cached = load_cache() or {}
        return jsonify({'module': 'rhetoric_tracker_kuwait v%s' % MODULE_VERSION, 'hold': hold.__version__, 'level_hold': cached.get('level_hold'), 'hold_record': _redis_get(hold.KEY),
                        'recency_gate': _RECENCY['last'], 'source_breakdown': cached.get('source_breakdown'), 'cache_present': bool(cached), 'cache_fresh': is_cache_fresh(cached),
                        'redis_wired': bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN), 'background_running': _scan_running,
                        'last_scan_started_at': _last_scan_started_at.isoformat() if _last_scan_started_at else None})

    print('[Kuwait Rhetoric] endpoints registered: /api/rhetoric/kuwait, /api/rhetoric/kuwait/debug')
    if start_background:
        threading.Thread(target=_background_loop, daemon=True, name='KWRhetoricBG').start()
        print('[Kuwait Rhetoric] background thread started (initial delay %ss)' % INITIAL_SCAN_DELAY_SECONDS)


print('[Kuwait Rhetoric] module loaded -- v%s' % MODULE_VERSION)
