"""
Asifah Analytics -- DAILY COUNTRY RECORD  (Newsletter Slice 3)
v1.6.0 -- 30 December 2026  |  ME backend (runs right after gpi_snapshot.py)
  (v1.6.0: a rule explains only the moves it can make, a move that a rule made is
  'rule', and a rise that a new rule read from a new event is 'news', with a note.)
  (v1.5.1: a move that crosses a rule change on a score of 0 or 100 is 'unclear',
   not 'the rule', because such a score can't show a move)
  (v1.5.0, after the first live day-to-day comparison: no Facebook posts, no
   Britannica pages, no tag pages, and Algiers in New Orleans is not Algeria. A
   one-step level move on the same score is called borderline, not news)
  (v1.4.0: readings listed in reading_notes.py are marked 'unreliable' when they
   are read back, and a move that starts or ends on one is never called news.
   The saved days are not changed)
  (v1.3.0: when a scoring rule goes live during the day, today's record is read
   again for the countries it touches, so the day does not keep a level that the
   rule has already corrected)
  (v1.2.0, after reading the first live record: no social posts, namesakes,
   reference pages or outlet names taken for the country; 'driver' only for a
   report from the thread that set the level; two scales are never compared)
  (v1.1.0 adds compare(): what moved between two days, and whether a scoring
   rule changed in between)

WHY THIS EXISTS
gpi_snapshot.py saves the world once a day, but nothing per country beyond its
wheel lines. So a newsletter could say that something moved and not say why:
the headline, its link and the Pressure Index were overwritten by the next scan
and are gone for good. This file keeps them, one record a day.

WHAT ONE COUNTRY'S LINE HOLDS
  level, raw      the level shown, and what the tracker read before the shared
                  level rule (raw only where the tracker reports it)
  influence       the second axis, where a tracker has one (Oman's mediation)
  score, at       the tracker's score, and when it scanned
  headline        {title, outlet, link, date, thread, role}
                  role 'driver' = it sits in the hottest thread of a country at
                  L2 or higher; 'latest' = the newest on-topic report, with no
                  claim that it set the level
  driver_from     the date of the newest report in the hottest thread, when that
                  is more than seven days ago: the level rests on older news
  no_headline     said in words when there is no dated, on-topic report
  pressure        the Pressure Index, and pressure_at
  advisory        the State Department level

A HEADLINE IS KEPT ONLY IF it names the country itself (its outlet's name does
not count), carries a date no more than seven days old, has a link or an
outlet, and is a news report: no social posts and no reference pages. Otherwise the record says there
was none. One is never borrowed from another country or from an earlier day.

WHERE IT READS FROM
Only what is already saved: each tracker's latest read, each landing card's
latest read, the five regional summaries, and the State Department list in
memory. It starts no scan and calls no news source.

STORAGE
  gpi:countries:day:<YYYY-MM-DD>   one JSON record per UTC day, no expiry
  Its own keys, not inside gpi:history:daily, because pages load that list.
  * A second run on the same day fills gaps, or refreshes a record older than
    six hours. A field that the new read lacks keeps the earlier value.
  * It also reads a country again when a scoring rule has changed for it since
    its saved reading and its tracker has scanned again.
  * If the day's record cannot be read first, nothing is written.
  * Past days are never rewritten.

ONE-TIME RECOVERY
The trackers keep their own short lists of past levels (about two to eight
weeks). backfill_levels() copies the last reading of each past day into the
same keys, only where a day has no record yet, marked 'recovered'. It brings
back levels and scores from before the Dec 23 2026 rule change. It cannot bring
back headlines or the Pressure Index, which were never saved.

ENDPOINTS
  GET /api/gpi/countries?days=1&country=iran&date=2026-12-24
  GET /api/gpi/countries/changes?days=7
"""

import json
import re
from datetime import datetime, timezone, timedelta

import reading_notes
import scoring_rules

__version__ = '1.6.0'
RECORD_VERSION = 1
PICK_VERSION = 3             # raise it when the headline test changes: today's picks are then made again, past days stay

DAY_KEY = 'gpi:countries:day:%s'
BACKFILL_KEY = 'gpi:countries:recovered:v1'
REFRESH_AFTER_HOURS = 6
HEADLINE_MAX_AGE_DAYS = 7
MAX_DAYS_PER_REQUEST = 31
LINK_MAX = 1200

BLUF_KEYS = {r: 'rhetoric:%s:regional_bluf' % r for r in ('me', 'europe', 'asia', 'wha', 'africa')}
CARD_KEYS = {
    'me': 'threat:%s', 'europe': 'europe_threat_%s_7d', 'asia': 'asia_threat_%s_7d',
    'wha': 'wha:threat:%s', 'africa': 'africa_country:%s',
}

# region: (countries with a rhetoric tracker, countries with a landing card only)
_ROSTER = {
    'me': ('lebanon iran iraq israel syria yemen libya egypt oman qatar saudi_arabia uae kuwait',
           'jordan bahrain algeria morocco tunisia hezbollah houthis'),
    'europe': ('armenia azerbaijan baltics belarus bulgaria cyprus finland greece greenland hungary '
               'kazakhstan moldova poland romania russia turkey uk ukraine',
               'albania belgium lithuania latvia estonia turkmenistan'),
    'asia': ('afghanistan australia china dprk india japan pakistan philippines south_korea taiwan vietnam', ''),
    'wha': ('argentina bolivia brazil canada chile colombia cuba el_salvador haiti honduras mexico nicaragua panama paraguay peru us venezuela', ''),
    'africa': ('burkina_faso car cote_d_ivoire drc ethiopia ghana mali mozambique niger nigeria rwanda somalia south_africa sudan',
               'uganda south_sudan kenya tanzania chad equatorial_guinea '
               'guinea madagascar'),
}
# One tracker for three countries' cards; and the landing page's cards for
# Lebanon and Yemen are Hezbollah's and the Houthis', saved under those names.
_NO_CARD = {'baltics', 'lebanon', 'yemen'}
_CARD_NAME = {'dprk': 'north_korea'}        # the card and the advisory use another name

COUNTRIES = {}
for _region, (_tracked, _cards) in _ROSTER.items():
    for _c in _tracked.split():
        COUNTRIES[_c] = {'region': _region, 'tracker': True, 'card': _c not in _NO_CARD}
    for _c in _cards.split():
        COUNTRIES[_c] = {'region': _region, 'tracker': False, 'card': True}

# Words that mark a headline as about a country, beyond its own name. Single
# words first, separated by spaces; then phrases, each after a '|'.
_WORDS = {
    'lebanon': 'lebanese beirut hezbollah|south lebanon',
    'iran': 'iranian tehran irgc khamenei hormuz pezeshkian araghchi', 'iraq': 'iraqi baghdad erbil',
    'israel': 'israeli idf netanyahu eisenkot knesset|tel aviv', 'syria': 'syrian damascus aleppo',
    'yemen': 'yemeni houthi houthis sanaa aden', 'libya': 'libyan tripoli benghazi haftar',
    'egypt': 'egyptian cairo sisi suez', 'oman': 'omani muscat', 'qatar': 'qatari doha',
    'saudi_arabia': 'saudi riyadh', 'uae': 'emirati emirates dubai|abu dhabi',
    'jordan': 'jordanian amman', 'kuwait': 'kuwaiti arifjan|ali al salem', 'bahrain': 'bahraini manama',
    'algeria': 'algerian algiers', 'morocco': 'moroccan rabat', 'tunisia': 'tunisian tunis',
    'hezbollah': 'hizballah hizbullah hizbollah', 'houthis': 'houthi ansarallah|ansar allah',
    'armenia': 'armenian yerevan pashinyan', 'azerbaijan': 'azerbaijani azeri baku aliyev',
    'baltics': 'baltic estonia estonian latvia latvian lithuania lithuanian tallinn riga vilnius',
    'belarus': 'belarusian minsk lukashenko', 'bulgaria': 'bulgarian sofia', 'cyprus': 'cypriot nicosia',
    'finland': 'finnish helsinki stubb', 'greece': 'greek athens mitsotakis',
    'greenland': 'greenlandic nuuk', 'hungary': 'hungarian budapest orban magyar',
    'kazakhstan': 'kazakh astana tokayev', 'moldova': 'moldovan chisinau transnistria sandu',
    'poland': 'polish warsaw tusk', 'romania': 'romanian bucharest',
    'russia': 'russian moscow kremlin putin', 'turkey': 'turkish turkiye ankara erdogan',
    'uk': 'britain british|united kingdom|downing street', 'ukraine': 'ukrainian kyiv zelensky zelenskyy',
    'albania': 'albanian tirana', 'belgium': 'belgian', 'lithuania': 'lithuanian vilnius',
    'latvia': 'latvian riga', 'estonia': 'estonian tallinn', 'turkmenistan': 'turkmen ashgabat',
    'afghanistan': 'afghan kabul taliban',
    'australia': 'australian australians canberra aukus naoero|one nation party|pine gap|anthony albanese', 'china': 'chinese beijing pla|xi jinping',
    'dprk': 'pyongyang|north korea|north korean|kim jong un', 'india': 'indian|new delhi|modi',
    'japan': 'japanese tokyo', 'pakistan': 'pakistani islamabad',
    'philippines': 'philippine filipino manila marcos', 'taiwan': 'taiwanese taipei',
    'vietnam': 'vietnamese hanoi', 'south_korea': 'seoul kospi|south korea|south korean|korean won|lee jae myung',
    'argentina': 'argentine argentinian milei|buenos aires', 'bolivia': 'bolivian|la paz',
    'canada': 'canadian ottawa carney', 'chile': 'chilean', 'cuba': 'cuban havana',
    'honduras': 'honduran tegucigalpa', 'mexico': 'mexican sheinbaum', 'panama': 'panamanian',
    'paraguay': 'paraguayan asuncion', 'peru': 'peruvian', 'venezuela': 'venezuelan caracas maduro',
    'brazil': 'brazilian brasilia lula embraer|comando vermelho|planalto', 'colombia': 'colombian bogota|de la espriella|clan del golfo|catatumbo', 'haiti': 'haitian|port-au-prince|viv ansanm',
    'el_salvador': 'salvadoran bukele|san salvador',
    'nicaragua': 'nicaraguan nicaraguans managua|daniel ortega|rosario murillo',
    'burkina_faso': 'burkinabe ouagadougou|burkina', 'car': 'bangui|central african',
    'cote_d_ivoire': 'ivorian abidjan|ivory coast', 'drc': 'congo congolese kinshasa goma m23',
    'ghana': 'ghanaian accra', 'mali': 'malian bamako', 'mozambique': 'mozambican maputo|cabo delgado',
    'niger': 'nigerien niamey', 'rwanda': 'rwandan kigali kagame', 'somalia': 'somali mogadishu shabaab',
    'sudan': 'sudanese khartoum rsf darfur', 'uganda': 'ugandan kampala museveni',
    'south_sudan': 'juba', 'kenya': 'kenyan nairobi', 'tanzania': 'tanzanian',
    'ethiopia': 'ethiopian ethiopians tigray abiy amhara|addis ababa', 'nigeria': 'nigerian abuja tinubu borno zamfara', 'south_africa': 'pretoria ramaphosa|south african|south africans',
    'chad': 'chadian ndjamena|n\'djamena', 'equatorial_guinea': 'malabo', 'guinea': 'conakry',
    'madagascar': 'malagasy antananarivo',
}
# Phrases that contain a country's name but mean somewhere or something else.
_NOT_THIS = {
    'sudan': ('south sudan',), 'guinea': ('equatorial guinea', 'papua new guinea', 'guinea-bissau', 'guinea bissau'),
    'jordan': ('michael jordan', 'air jordan', 'jordan brand', 'jordan peterson'),
    'india': ('indian ocean', 'american indian'), 'mexico': ('new mexico', 'gulf of mexico'),
    'turkey': ('thanksgiving turkey',), 'oman': (), 'south_korea': ('north korean',),
    'panama': ('panama city beach', 'panama-linked', 'panama-flagged', 'panama flagged', 'panamanian-flagged'), 'hungary': ('magyar telekom',), 'cuba': ('mark cuban', 'cuban sandwich'),
    'bulgaria': ('sofia vergara', 'sofia coppola'), 'chile': ('chile pepper',),
}
# Names that are also first names. The bare word counts only beside a word that
# makes it the country ("to Jordan", "Jordan's king", "Jordan intercepts").
_FIRST_NAMES = {'jordan', 'chad'}
_PLACE_BEFORE = re.compile(r"(?<![A-Za-z])(?:[Ii]n|[Ii]nto|[Tt]o|[Ff]rom|[Aa]cross|[Bb]etween|[Ii]nside|[Nn]ear) (?:Jordan|Chad)(?![A-Za-z'\u2019-])(?! [A-Z0-9])")
_PLACE_CUES = re.compile(
    r"(?<![a-z])(?:jordan|chad)(?:'s|\u2019s)? (?:king|queen|crown|army|military|armed|border|government|minister|"
    r"foreign|prime|parliament|valley|river|times|refugees?|airspace|embassy|president|junta|economy|police|"
    r"intercepts?|shoots down|downs|condemns?|summons|denies|deploys|expels)(?![a-z])"
    r"|(?<![a-z])(?:king abdullah|west bank|israeli?|syrian?|iraqi?|iranian?|egypt|egyptian|saudi|gaza|palestin[a-z]*|"
    r"sudan|sudanese|darfur|libyan?|sahel|cameroon|nigerian?|boko haram|deby|refugees?|airspace|missiles?|unhcr)(?![a-z])")
_REFERENCE = re.compile(r'^(?:map of|where is|history of|geography of|flag of|list of|.{0,40}\bfacts\b.{0,20}$)|\bbritannica\b|\bwikipedia\b')
# Social sites, by the host of the link (subdomains too), and by the source's own name in
# whole words. Never as loose text: 'x.com' is also inside vox.com.
_SOCIAL_HOSTS = ('t.me', 'telegram.me', 'telegram.org', 'reddit.com', 'redd.it', 'bsky.app', 'bsky.social', 'twitter.com',
                 'x.com', 'facebook.com', 'fb.com', 'fb.watch', 'instagram.com', 'tiktok.com', 'youtube.com', 'youtu.be')
_SOCIAL_NAMES = re.compile(r'(?<![\w.-])(?:reddit|bsky|bluesky|lemmy|twitter|facebook|instagram|tiktok|youtube|%s)(?!\w)'
                           r'|^\W*(?:telegram|x)(?:\W*$|\W*[@:/(])|^\W*telegram (?:channel|post)\b|^r/\w'
                           % '|'.join(re.escape(h) for h in _SOCIAL_HOSTS))
_REFERENCE_HOSTS = ('britannica.com', 'wikipedia.org')
_WORD_LEVELS = {'normal': 0, 'elevated': 1, 'high': 2, 'critical': 4}   # as europe_regional_bluf reads them

_LEVEL_FIELDS = ('theatre_level_platform', 'theatre_level', 'theatre_escalation_level', 'overall_level',
                 'escalation_level', 'theater_level')
_SCORE_FIELDS = ('theatre_score', 'pressure_score', 'rhetoric_score', 'overall_score', 'composite_score', 'score')
_TIME_FIELDS = ('scanned_at', 'cached_at', 'timestamp', 'last_updated', 'scan_completed_at', 'ts', 'date')
_THREAD_BOXES = ('vectors', 'actors', 'actor_results', 'actor_summaries', 'fronts', 'spokes', 'axes', 'lanes')
_THREAD_LEVELS = ('level', 'escalation_level', 'max_level', 'current_level', 'alert_level')
_THREAD_WORDS = {'low': 1, 'watch': 1, 'elevated': 2, 'medium': 2, 'moderate': 2, 'warning': 2, 'high': 3,
                 'severe': 3, 'surge': 4, 'critical': 4}


# ── small helpers ───────────────────────────────────────────────────────
def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return v


def _fold(text):
    try:
        from pressure_index import _fold as fold
        return fold(text)
    except Exception:
        return str(text or '').lower()


def _date(value):
    """A timezone-aware datetime from the date shapes the trackers store."""
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 1e9:
        return datetime.fromtimestamp(value / 1000 if value > 1e12 else value, timezone.utc)
    text = str(value or '').strip()
    if len(text) < 8:
        return None
    dt = None
    try:
        dt = datetime.fromisoformat(text.replace('Z', '+00:00'))
    except ValueError:
        for fmt in ('%Y%m%dT%H%M%S', '%Y%m%d%H%M%S', '%Y-%m-%d %H:%M:%S'):
            try:
                dt = datetime.strptime(text.rstrip('Z').split('+')[0], fmt)
                break
            except ValueError:
                continue
        if dt is None:
            try:
                from email.utils import parsedate_to_datetime
                dt = parsedate_to_datetime(text)
            except Exception:
                return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _unwrap(raw):
    """A saved JSON object, also when an old writer wrapped it as {"value": "..."}."""
    try:
        obj = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
        if isinstance(obj, dict) and set(obj) == {'value'}:
            obj = json.loads(obj['value']) if isinstance(obj['value'], str) else obj['value']
        return obj
    except Exception:
        return None


_rx_cache = {}


def names_country(country, text):
    """True when the text names this country (accents ignored, whole words)."""
    raw = str(text or '')
    low = _fold(raw)
    for phrase in _NOT_THIS.get(country, ()):
        low = low.replace(phrase, ' ')
    if country in _FIRST_NAMES and not (_PLACE_CUES.search(low) or _PLACE_BEFORE.search(raw)):
        low = re.sub(r'(?<![a-z])%s(?![a-z])' % country, ' ', low)
    if country == 'us':
        return bool(re.search(r'(?<![A-Za-z])U\.?S\.?A?\.?(?![A-Za-z])', raw)
                    or re.search(r'(?<![a-z])(?:united states|american|americans|washington|trump|pentagon|'
                                 r'white house|congress)(?![a-z])', low))
    rx = _rx_cache.get(country)
    if rx is None:
        words = {country.replace('_', ' ')}
        for i, part in enumerate(_WORDS.get(country, '').split('|')):
            words.update([part] if i else part.split())     # after a '|' the part is one phrase
        words.discard('car')                # the vehicle, not the country code
        alts = sorted({_fold(w).strip() for w in words if w.strip()}, key=len, reverse=True)
        rx = _rx_cache[country] = re.compile(r'(?<![a-z])(?:%s)(?![a-z])' % '|'.join(re.escape(a) for a in alts))
    return bool(rx.search(low))


# ── one tracker's level ─────────────────────────────────────────────────
def level_block(tracker, summary):
    """{'level','raw','score','at'} from a tracker's latest read, falling back
    to the regional summary (which is what word-level trackers show)."""
    t = tracker if isinstance(tracker, dict) else {}
    s = summary if isinstance(summary, dict) else {}
    try:
        import scan_health
        if scan_health.no_reading(t):       # no healthy scan for 48 hours: blank, not L0
            return {}
        kept_from = scan_health.reading_time(t)
    except Exception:
        kept_from = None
    gate = t.get('level_gate') if isinstance(t.get('level_gate'), dict) else {}
    level = _num(t.get('theatre_level_platform'))
    two_axes = _num(t.get('threat_level')) is not None and _num(t.get('influence_level')) is not None
    if level is None and two_axes:
        level = _num(t.get('threat_level'))     # Oman: busy mediation is not a threat level
    if level is None:
        level = _num(gate.get('level'))
    if level is None:
        for f in _LEVEL_FIELDS:
            level = _num(t.get(f))
            if level is not None:
                break
    if level is None:
        level = _num(s.get('threat_level', s.get('level')))
    if level is None:
        level = _WORD_LEVELS.get(str(t.get('alert_level') or '').lower())
    if level is None:
        return {}
    out = {'level': int(level)}
    raw = _num(gate.get('raw_level'))
    if raw is not None and _num(gate.get('level')) == level:
        out['raw'] = int(raw)
    if two_axes:
        out['influence'] = int(_num(t.get('influence_level')))
    for src, fields in ((t, _SCORE_FIELDS), (s, ('score',))):
        score = next((_num(src.get(f)) for f in fields if _num(src.get(f)) is not None), None)
        if score is not None:
            out['score'] = round(score, 1)
            break
    at = next((_date(t.get(f)) for f in _TIME_FIELDS if _date(t.get(f))), None) or _date(s.get('timestamp'))
    if kept_from and _date(kept_from):      # a failed scan kept the last good level: this is when it was read
        at, out['kept'] = _date(kept_from), True
    if at:
        out['at'] = at.isoformat(timespec='seconds')
    return out


_TAG_PAGE = re.compile(r'https?://[^/]+/(?:[a-z-]+/)?tags?/')      # a list of stories, not a story
# A place of the same name somewhere else, told apart by the title, the link or the outlet.
_ELSEWHERE = {'algeria': re.compile(r'\bnola\.com|new orleans|louisiana|\bwdsu|\bwwl|\bwgno|fox8live|algiers point')}


def _host(link):
    """The link's own host name, without a port or a leading www."""
    m = re.match(r'(?:https?:)?//(?:[^/?#@]*@)?([^/?#:]+)', str(link or '').strip().lower())
    return re.sub(r'^www\.', '', m.group(1).rstrip('.')) if m else ''


def _on(host, sites):
    return any(host == s or host.endswith('.' + s) for s in sites)


def _not_a_report(country, a):
    """True for a social post, a reference page, a tag page or a namesake elsewhere."""
    host = _host(a['link'])
    names = [str(n).lower() for n in (a['node'].get('source'), _title_outlet(a['node'])[1]) if n]
    if isinstance(a['node'].get('source'), dict):
        names[0] = str(a['node']['source'].get('name') or '').lower()
    if (_on(host, _SOCIAL_HOSTS) or host.startswith('lemmy.') or any(_SOCIAL_NAMES.search(n) for n in names)
            or _TAG_PAGE.match(a['link'].lower())):
        return True
    if (_REFERENCE.search(_fold(a['title'])) or _on(host, _REFERENCE_HOSTS)
            or any(re.search(r'\b(?:britannica|wikipedia)\b', n) for n in names)):
        return True
    other = _ELSEWHERE.get(country)
    return bool(other and country not in _fold(a['title']) and other.search(' '.join([_fold(a['title']), host] + names)))


# ── the headline ────────────────────────────────────────────────────────
def _thread_level(item):
    for f in _THREAD_LEVELS:
        v = item.get(f)
        n = _num(v)
        if n is None and isinstance(v, str):
            n = _THREAD_WORDS.get(v.strip().lower())
        if n is not None:
            return int(n)
    return None


def _own_level(node):
    """The level the tracker gave this one article, where it says."""
    n = next((_num(node.get(f)) for f in ('escalation_level', 'article_level') if _num(node.get(f)) is not None), None)
    return None if n is None else int(n)


def _published(value):
    """The article's own date. Fractions of a second mean the scan's clock was
    stored in place of a missing date, so that is no date."""
    if isinstance(value, str) and re.search(r':\d\d\.\d*[1-9]', value):
        return None
    return _date(value)


def _bare_title(title):
    """The title without its ' - Outlet' or ' | Outlet' ending."""
    return re.sub(r'\s+[-|\u2013\u2014]\s+[^-|\u2013\u2014]{2,60}$', '', ' '.join(str(title or '').split())) or str(title or '')


def _articles(node, thread=None, level=None, depth=0, out=None, place=0):
    """Every dated-or-not article in a payload, with the thread it sits in."""
    out = [] if out is None else out
    if depth > 6 or len(out) > 600:
        return out
    if isinstance(node, dict):
        title = node.get('title') or node.get('headline') or node.get('article_title')
        link = node.get('url') or node.get('link') or node.get('article_url')
        if isinstance(title, str) and title.strip() and isinstance(link, str):
            when = next((_published(node.get(f)) for f in ('published', 'publishedAt', 'published_at', 'pubDate',
                                                      'date', 'seendate', 'feed_date', 'timestamp')
                         if _published(node.get(f))), None)
            out.append({'node': node, 'title': title, 'link': link, 'when': when, 'thread': thread, 'level': level,
                        'own': _own_level(node), 'place': place})
            return out
        for key, val in node.items():
            if key in _THREAD_BOXES and isinstance(val, dict):
                for name, item in val.items():
                    if isinstance(item, dict):
                        _articles(item, str(name), _thread_level(item), depth + 1, out)
            elif isinstance(val, (dict, list)):
                _articles(val, thread, level, depth + 1, out)
    elif isinstance(node, list):
        for i, item in enumerate(node[:60]):
            if isinstance(item, (dict, list)):
                _articles(item, thread, level, depth + 1, out, i)
    return out


def _title_outlet(node):
    try:
        from level_gate import _headline_of
        got = _headline_of(node)
        if got:
            return got
    except Exception:
        pass
    return ' '.join(str(node.get('title') or node.get('headline') or '').split())[:140], ''


def pick_headline(country, payload, level, now, stated=''):
    """The report behind the level, or the newest on-topic one, or None.

    `stated` is the headline the tracker's own level line quotes. It wins when
    it passes the same checks as any other."""
    stated = _fold(stated)[:60].strip()
    rows, everything = [], _articles(payload)
    for a in everything:
        when = a['when']
        if when is None or not (timedelta(days=-1) <= now - when <= timedelta(days=HEADLINE_MAX_AGE_DAYS)):
            continue
        if not names_country(country, _bare_title(a['title'])) or _not_a_report(country, a):
            continue
        rows.append(a)
    if not rows:
        return None
    # A copy of an article outside the threads takes the level of the copy inside.
    best_level = {}
    for a in rows:
        k = _fold(a['title'])[:80]
        if a['level'] is not None and a['level'] > best_level.get(k, (-1, None))[0]:
            best_level[k] = (a['level'], a['thread'])
    # The hottest thread counts even when its own reports are too old to quote:
    # a milder thread's headline must not stand in as the reason for the level.
    hottest = max([a['level'] for a in everything if a['level'] is not None] or [0])
    own = {}
    for a in rows:
        if a['own'] is not None:
            k = _fold(a['title'])[:80]
            own[k] = max(own.get(k, 0), a['own'])

    def rank(a):
        k = _fold(a['title'])[:80]
        lv = best_level.get(k, (0, None))[0]
        try:
            from pressure_index import looks_non_english
            foreign = looks_non_english(a['title'])
        except Exception:
            foreign = False
        foreign = foreign or len(re.findall(r'[^\x00-\u024f\u2000-\u206f]', a['title'])) > len(a['title']) / 4
        # Within a thread the tracker lists the report that weighed most first.
        return (bool(stated) and k.startswith(stated), lv, own.get(k, 1), not foreign,
                _num(a['node'].get('specificity_score')) or 0, -min(a['place'], 9) if lv else 0, a['when'])

    a = max(rows, key=rank)
    title, outlet = _title_outlet(a['node'])
    lv, thread = best_level.get(_fold(a['title'])[:80], (0, None))
    is_stated = rank(a)[0]
    mild = own.get(_fold(a['title'])[:80], 2) < 2     # the tracker itself read this one as routine
    driver = (level or 0) >= 2 and lv >= 2 and (lv >= hottest or is_stated) and not mild
    out = {'title': title, 'date': a['when'].isoformat(timespec='seconds'), 'role': 'driver' if driver else 'latest'}
    if outlet:
        out['outlet'] = outlet
    if a['link'].startswith(('http://', 'https://')) and len(a['link']) <= LINK_MAX:
        out['link'] = a['link']
    if driver and thread:
        out['thread'] = thread
    return out if (out.get('link') or out.get('outlet')) else None


def old_driver(payload, level, now):
    """The date of the newest report in the hottest thread, when that is older
    than a headline may be: the level rests on news from back then."""
    rows = [a for a in _articles(payload) if a['level'] is not None and a['when'] and a['when'] <= now + timedelta(days=1)]
    top = max([a['level'] for a in rows] or [0])
    if (level or 0) < 3 or top < 3:
        return None
    newest = max(a['when'] for a in rows if a['level'] == top)
    return newest.date().isoformat() if now - newest > timedelta(days=HEADLINE_MAX_AGE_DAYS) else None


# ── reading what is already saved ───────────────────────────────────────
def _cmd(cmd, timeout=15):
    from gpi_snapshot import _redis_cmd
    return _redis_cmd(cmd, timeout=timeout)


def _read_many(keys, group=4):
    """{key: object}. Reads a few keys at a time to keep memory small, and one
    at a time if a group fails. A missing key is simply absent."""
    for i in range(0, len(keys), group):
        part = keys[i:i + group]
        ok, res = _cmd(['MGET'] + part)
        if not ok or not isinstance(res, list):
            res = [_cmd(['GET', k])[1] for k in part]
        for k, raw in zip(part, res):
            obj = _unwrap(raw) if raw else None
            if isinstance(obj, dict):
                yield k, obj


def _advisories(names):
    try:
        import travel_advisories
        got = travel_advisories.payload(names).get('advisories') or {}
        return {k: v.get('level') for k, v in got.items() if _num(v.get('level')) and not v.get('stale')}
    except Exception as e:
        print('[Country Record] advisories not read: %s' % str(e)[:80])
        return {}


def build_countries(ids=None, now=None, read=_read_many, advisories=_advisories):
    """{country: line} for the given ids (default: all)."""
    now = now or datetime.now(timezone.utc)
    ids = [c for c in (ids or COUNTRIES) if c in COUNTRIES]
    out = {c: {} for c in ids}
    summaries = {}
    regions = {COUNTRIES[c]['region'] for c in ids}
    for _, bluf in read([BLUF_KEYS[r] for r in sorted(regions)]):
        for c, s in (bluf.get('theatre_summary') or {}).items():
            summaries[{'saudi': 'saudi_arabia', 'north_korea': 'dprk'}.get(c, c)] = s

    tracker_keys = {'rhetoric:%s:latest' % c: c for c in ids if COUNTRIES[c]['tracker']}
    for key, obj in read(list(tracker_keys)):
        c = tracker_keys[key]
        line = out[c]
        line.update(level_block(obj, summaries.get(c)))
        explainer = obj.get('level_explainer') if isinstance(obj.get('level_explainer'), dict) else {}
        head = pick_headline(c, obj, line.get('level'), now, stated=explainer.get('headline') or '')
        if head:
            line['headline'] = head
        if (head or {}).get('role') != 'driver':
            since = old_driver(obj, line.get('level'), now)
            if since:
                line['driver_from'] = since
    for c in tracker_keys.values():         # the tracker's own read has expired
        if 'level' not in out[c]:
            out[c].update(level_block(None, summaries.get(c)))

    card_keys = {CARD_KEYS[COUNTRIES[c]['region']] % _CARD_NAME.get(c, c): c for c in ids if COUNTRIES[c]['card']}
    for key, obj in read(list(card_keys)):
        c = card_keys[key]
        value = _num(obj.get('probability'))
        if value is None:
            value = _num(obj.get('conflict_probability'))
        if value:
            out[c]['pressure'] = int(round(value))
            at = next((_date(obj.get(f)) for f in ('cached_at', 'last_updated') if _date(obj.get(f))), None)
            if at:
                out[c]['pressure_at'] = at.isoformat(timespec='seconds')
        if 'headline' not in out[c]:
            head = pick_headline(c, obj, 0, now)
            if head:
                out[c]['headline'] = head

    levels = advisories([_CARD_NAME.get(c, c) for c in ids])
    for c in ids:
        adv = levels.get(_CARD_NAME.get(c, c))
        if adv:
            out[c]['advisory'] = int(adv)
        if 'headline' not in out[c]:
            out[c]['no_headline'] = 'No dated report naming the country in the last %d days.' % HEADLINE_MAX_AGE_DAYS
    return out


# ── the day's record ────────────────────────────────────────────────────
_UNITS = (('level', 'raw', 'influence', 'score', 'at'), ('headline', 'driver_from'), ('pressure', 'pressure_at'), ('advisory',))


def merge(old, new):
    """New values win. Where the new read lacks one, the earlier one stays.
    Fields read together move together, so a level never sits beside another
    scan's score."""
    out = {}
    for c in set(old) | set(new):
        a, b = old.get(c) or {}, new.get(c) or {}
        line = {}
        for unit in _UNITS:
            src = b if unit[0] in b or (unit[0] == 'headline' and 'driver_from' in b) else a
            line.update({f: src[f] for f in unit if f in src})
        if 'headline' not in line:
            line['no_headline'] = b.get('no_headline') or a.get('no_headline') or 'No report saved.'
        out[c] = line
    return out


def gaps(countries):
    """Countries still missing a level (where one is tracked) or a Pressure Index."""
    return sorted(c for c, meta in COUNTRIES.items()
                  if (meta['tracker'] and 'level' not in (countries.get(c) or {}))
                  or (meta['card'] and 'pressure' not in (countries.get(c) or {})))


def behind_rules(countries, now):
    """Countries whose saved reading is older than a scoring rule that has since
    gone live for them. Dec 24 2026: three Asian levels were saved a few minutes
    before the fix that corrected them, and the day would have kept them."""
    def old(line, stamp, scope, c):
        return bool(line.get(stamp) and scoring_rules.changed_between(line[stamp], now, scope, c))
    return sorted(c for c, line in countries.items() if c in COUNTRIES
                  and (old(line, 'at', 'levels', c) or old(line, 'pressure_at', 'pressure', c)))


def write_day(now=None, cmd=None, build=None):
    """Save today's country record. Safe to call again the same day."""
    cmd, build = cmd or _cmd, build or build_countries
    now = now or datetime.now(timezone.utc)
    date = now.strftime('%Y-%m-%d')
    key = DAY_KEY % date
    ok, raw = cmd(['GET', key])
    if not ok:
        print('[Country Record] could not read %s first -- nothing written' % date)
        return {'success': False, 'error': 'read failed', 'date': date}
    held = _unwrap(raw) if raw else None
    if raw and not isinstance(held, dict):
        return {'success': False, 'error': 'saved record unreadable, left alone', 'date': date}
    old = (held or {}).get('countries') or {}
    ids, late = None, []
    repick = bool(old) and (held.get('picks') or 1) < PICK_VERSION     # today's headlines came from an older test
    if old and not repick:
        at = _date(held.get('captured_at'))
        if at and now - at < timedelta(hours=REFRESH_AFTER_HOURS):
            late = behind_rules(old, now)
            ids = sorted(set(gaps(old)) | set(late))
            if not ids:
                return {'success': True, 'written': False, 'date': date, 'gaps': []}
    fresh = build(ids=ids, now=now)
    if not any('level' in v or 'pressure' in v for v in fresh.values()):
        print('[Country Record] nothing readable for %s -- the saved record stays' % date)
        return {'success': False, 'error': 'nothing readable', 'date': date}
    # nothing new since the rule: the tracker has not scanned again, so its line stays as it was
    waiting = {c for c in late if (fresh.get(c) or {}).get('at') == (old.get(c) or {}).get('at')
               and (fresh.get(c) or {}).get('pressure_at') == (old.get(c) or {}).get('pressure_at')}
    if late:
        fresh = {c: v for c, v in fresh.items() if c not in waiting}
        if not fresh:
            return {'success': True, 'written': False, 'date': date, 'gaps': gaps(old), 'waiting': sorted(waiting)}
    if repick or late:      # a country that was read again answers for itself; one that was not keeps its headline
        old = {c: ({k: v for k, v in line.items() if k not in ('headline', 'driver_from')}
                   if (repick or c in late) and ('level' in (fresh.get(c) or {}) or 'pressure' in (fresh.get(c) or {}))
                   else line)
               for c, line in old.items()}
    countries = merge(old, fresh)
    left, behind = gaps(countries), behind_rules(countries, now)
    record = {
        'v': RECORD_VERSION, 'date': date,
        'captured_at': (held['captured_at'] if ids is not None else now.isoformat(timespec='seconds')),
        'rules': (held.get('rules') if ids is not None and behind else scoring_rules.version_at(now)),
        'picks': PICK_VERSION,
        'countries': dict(sorted(countries.items())),
        'gaps': left,
    }
    payload = json.dumps(record, ensure_ascii=False, separators=(',', ':'))
    ok, _ = cmd(['SET', key, payload])
    print('[Country Record] %s %s: %d countries, %d with a level, %d with a headline, %d with a Pressure Index, '
          '%d gaps, %d behind a new rule, %d KB' % ('SAVED' if ok else 'FAILED', date, len(countries),
                              sum('level' in v for v in countries.values()),
                              sum('headline' in v for v in countries.values()),
                              sum('pressure' in v for v in countries.values()), len(left), len(behind),
                              len(payload) // 1024))
    return {'success': bool(ok), 'written': bool(ok), 'date': date, 'gaps': left, 'behind': behind,
            'bytes': len(payload)}


# ── one-time recovery of past levels ────────────────────────────────────
def _past_line(entry):
    e = _unwrap(entry)
    if not isinstance(e, dict):
        return None
    at = next((_date(e.get(f)) for f in _TIME_FIELDS if _date(e.get(f))), None)
    if at is None:
        return None
    level = next((_num(e.get(f)) for f in ('theatre_level', 'overall_level', 'theatre_escalation_level', 'level')
                  if _num(e.get(f)) is not None), None)
    line = {'at': at.isoformat(timespec='seconds')}
    if level is None:
        word = str(e.get('alert_level') or '').lower()
        level = _WORD_LEVELS.get(word)
        if level is not None:
            line['word'] = word
    if level is not None:
        line['level'] = int(level)
    score = next((_num(e.get(f)) for f in _SCORE_FIELDS if _num(e.get(f)) is not None), None)
    if score is not None:
        line['score'] = round(score, 1)
    return (at, line) if ('level' in line or 'score' in line) else None


def backfill_levels(now=None, cmd=None):
    """Once: copy past daily levels out of the trackers' own short lists."""
    cmd = cmd or _cmd
    now = now or datetime.now(timezone.utc)
    ok, done = cmd(['GET', BACKFILL_KEY])
    if not ok or done:
        return {'success': bool(ok), 'written': 0, 'already_done': bool(done)}
    today = now.strftime('%Y-%m-%d')
    days = {}
    for c, meta in COUNTRIES.items():
        if not meta['tracker']:
            continue
        key = 'rhetoric:%s:history' % c
        if c == 'hungary':                      # saved as one value, not a list
            ok, raw = cmd(['GET', key])
            rows = _unwrap(raw) if raw else []
            rows = rows if isinstance(rows, list) else []
        else:
            ok, rows = cmd(['LRANGE', key, '0', '-1'])
        if not ok:
            print('[Country Record] recovery stopped at %s (read failed); it will try again' % c)
            return {'success': False, 'error': 'read failed', 'at': c}
        for entry in rows or []:
            got = _past_line(entry)
            if not got:
                continue
            at, line = got
            date = at.astimezone(timezone.utc).strftime('%Y-%m-%d')
            if date >= today:
                continue
            slot = days.setdefault(date, {})
            if c not in slot or at > slot[c][0]:
                slot[c] = (at, line)
    written = 0
    for date, slot in sorted(days.items()):
        countries = {c: line for c, (_, line) in slot.items()}
        last = max(at for at, _ in slot.values())
        record = {'v': RECORD_VERSION, 'date': date, 'recovered': True,
                  'captured_at': last.isoformat(timespec='seconds'),
                  'rules': scoring_rules.version_at(last),
                  'note': ('Recovered on %s from the trackers\' own lists: levels and scores only. Headlines and '
                           'the Pressure Index were not saved on this day.' % today),
                  'countries': dict(sorted(countries.items()))}
        ok, res = cmd(['SET', DAY_KEY % date, json.dumps(record, ensure_ascii=False, separators=(',', ':')), 'NX'])
        if not ok:
            return {'success': False, 'error': 'write failed', 'written': written}
        written += 1 if res else 0
    cmd(['SET', BACKFILL_KEY, json.dumps({'done': now.isoformat(timespec='seconds'), 'days': written})])
    print('[Country Record] recovered %d past days (%s to %s)'
          % (written, min(days) if days else '-', max(days) if days else '-'))
    return {'success': True, 'written': written}


# ── reading back ────────────────────────────────────────────────────────
def read_days(dates, cmd=None):
    """{date: record} for the dates that have one."""
    dates = list(dates)
    if not dates:
        return {}
    ok, res = (cmd or _cmd)(['MGET'] + [DAY_KEY % d for d in dates])
    if not ok or not isinstance(res, list):
        return {}
    return {d: rec for d, rec in ((d, _unwrap(r)) for d, r in zip(dates, res) if r) if isinstance(rec, dict)}


# ── what moved, and whether it was news ─────────────────────────────────
SAME_SCORE = 5          # a score this close is the same reading
BORDERLINE_SCORE = 2         # a one-step move on a score this close is not news


def _day_words(iso):
    d = _date(iso)
    return '%s %d' % (d.strftime('%b'), d.day) if d else ''


def _cause(country, was, now_line, then_at=None, now_at=None):
    """('news'|'rule'|'unclear', rules, plain sentence) for a level that moved."""
    start, end = was.get('at') or then_at, now_line.get('at') or now_at
    up = now_line['level'] > was['level']
    rules = scoring_rules.changed_between(start, end, 'levels', country, 'up' if up else 'down',
                                          to=now_line['level'], raw=now_line.get('raw'))
    if not rules and ('word' in was) != ('word' in now_line):
        return 'scale', [], ('Not comparable: that day was saved on the tracker\'s old word scale (%s), and today\'s '
                             'level is on L0 to L6.' % (was.get('word') or now_line.get('word')))
    if not rules:
        a, b = was.get('score'), now_line.get('score')
        # A score of 0 or 100 can't show a move, so those are left as they are.
        if (a is not None and b is not None and 0 < a < 100 and 0 < b < 100 and abs(b - a) <= BORDERLINE_SCORE
                and abs(now_line['level'] - was['level']) == 1):
            return 'borderline', [], ('L%d to L%d on about the same score (%g then, %g now): the country sits on the '
                                      'line between two levels.' % (was['level'], now_line['level'], a, b))
        return 'news', [], ''
    days = ' and '.join(dict.fromkeys(_day_words(r['at']) for r in rules))
    a, b = was.get('score'), now_line.get('score')
    moved = 'L%d to L%d' % (was['level'], now_line['level'])
    ids = [r['id'] for r in rules]
    # Dec 30 2026: the US struck Cuba on Dec 28, and the rule that reads such a strike on
    # the US page went live hours later. The strike is the news, not the rule.
    events = [scoring_rules.event_read(i, start, end) for i in ids] if up else []
    if events and all(events):
        return 'news', ids, '%s is news: %s on %s. The scoring rule that reads it changed on %s.' % (
            moved, events[0]['what'], _day_words(events[0]['at']), days)
    if scoring_rules.made_by(ids, country, was['level'], now_line['level']):
        return 'rule', ids, ('%s is the scoring rule that changed on %s, not news: the last scan before it read L%d and '
                             'the first scan after it read L%d.' % (moved, days, was['level'], now_line['level']))
    # Before the shared rule a tracker showed its own reading, so the old level
    # compares with today's raw one.
    raw = now_line.get('raw', now_line['level'])
    if raw == was['level']:
        return 'rule', ids, '%s is the scoring rule that changed on %s, not news: the tracker itself still reads L%d.' % (
            moved, days, raw)
    # A score of 0 or 100 can't show a move, so 'the same score' says nothing there.
    if a is not None and b is not None and 0 < a < 100 and 0 < b < 100 and abs(b - a) <= SAME_SCORE:
        return 'rule', ids, ('%s is the scoring rule that changed on %s, not news: the score is about the same '
                             '(%g then, %g now).' % (moved, days, a, b))
    return 'unclear', ids, 'The scoring rules changed on %s, so %s may be partly the new rule.' % (days, moved)


def compare(then, now_rec):
    """What moved per country between two day records. A country without a level
    on both days is not compared; it is listed as not comparable."""
    a, b = (then or {}).get('countries') or {}, (now_rec or {}).get('countries') or {}
    moves, not_comparable = [], []
    for c in sorted(set(a) | set(b)):
        if c not in COUNTRIES:
            continue
        was, cur = a.get(c) or {}, b.get(c) or {}
        row = {'country': c, 'region': COUNTRIES[c]['region']}
        if 'level' in was and 'level' in cur:
            if was['level'] != cur['level']:
                doubt = (reading_notes.note_for(c, was.get('at') or then.get('captured_at'))
                         or reading_notes.note_for(c, cur.get('at') or now_rec.get('captured_at')))
                cause, rules, why = (('unreliable', [], doubt['why']) if doubt else
                                     _cause(c, was, cur, then.get('captured_at'), now_rec.get('captured_at')))
                row['level'] = {'from': was['level'], 'to': cur['level'], 'cause': cause}
                if doubt:
                    row['level']['note'] = why
                elif rules:
                    row['level'].update(rules=rules, note=why)
                elif cause == 'borderline':
                    row['level']['note'] = why
                elif why:
                    not_comparable.append(c)        # two scales: no move to report
                    del row['level']
        elif COUNTRIES[c]['tracker']:
            not_comparable.append(c)
        if 'pressure' in was and 'pressure' in cur and abs(cur['pressure'] - was['pressure']) >= SAME_SCORE:
            row['pressure'] = {'from': was['pressure'], 'to': cur['pressure']}
            if scoring_rules.changed_between(was.get('pressure_at'), cur.get('pressure_at'), 'pressure', c):
                row['pressure']['crosses_rule_change'] = True
        if 'advisory' in was and 'advisory' in cur and was['advisory'] != cur['advisory']:
            row['advisory'] = {'from': was['advisory'], 'to': cur['advisory']}
        if len(row) > 2:
            if cur.get('headline'):
                row['headline'] = cur['headline']
            elif cur.get('no_headline'):
                row['no_headline'] = cur['no_headline']
            moves.append(row)
    size = lambda r: abs((r.get('level') or {}).get('to', 0) - (r.get('level') or {}).get('from', 0))
    moves.sort(key=lambda r: (-size(r), r['country']))
    return {
        'from_date': (then or {}).get('date'), 'to_date': (now_rec or {}).get('date'),
        'from_is_recovered': bool((then or {}).get('recovered')),
        'rules_changed': scoring_rules.changed_between((then or {}).get('captured_at'),
                                                       (now_rec or {}).get('captured_at'), 'levels'),
        'moved_on_news': [r['country'] for r in moves if (r.get('level') or {}).get('cause') == 'news'],
        'moved_on_rule_change': [r['country'] for r in moves if (r.get('level') or {}).get('cause') == 'rule'],
        'moved_unclear': [r['country'] for r in moves if (r.get('level') or {}).get('cause') == 'unclear'],
        'moved_borderline': [r['country'] for r in moves if (r.get('level') or {}).get('cause') == 'borderline'],
        'moved_unreliable': [r['country'] for r in moves if (r.get('level') or {}).get('cause') == 'unreliable'],
        'moves': moves, 'not_comparable': not_comparable,
    }


def with_notes(record):
    """A copy of a day record with its unreliable readings marked. The saved
    record itself is never changed."""
    out = {}
    for c, line in (record.get('countries') or {}).items():
        doubt = 'level' in line and reading_notes.note_for(c, line.get('at') or record.get('captured_at'))
        out[c] = dict(line, unreliable=doubt) if doubt else line
    return dict(record, countries=out)


def changes(windows, now=None, cmd=None):
    """{days: compare()} for each window, from one read. If the exact day has no
    record, a neighbour within a fifth of the window stands in, and says so."""
    now = now or datetime.now(timezone.utc)
    day = lambda n: (now - timedelta(days=n)).strftime('%Y-%m-%d')
    order = {w: [w + s for k in range(0, max(1, round(w * 0.2)) + 1) for s in ((k, -k) if k else (0,)) if w + s > 0]
             for w in windows}
    found = read_days(sorted({day(0), day(1)} | {day(n) for ns in order.values() for n in ns}), cmd=cmd)
    newest = found.get(day(0)) or found.get(day(1))
    out = {}
    for w, ns in order.items():
        then = next((found[day(n)] for n in ns if day(n) in found and found[day(n)] is not newest), None)
        if not newest or not then:
            out[w] = {'available': False, 'reason': 'no country record that far back yet'}
        else:
            out[w] = dict(compare(then, newest), available=True, requested_days=w, exact=then['date'] == day(w))
    return out


def register_gpi_countries_routes(app):
    from flask import jsonify, request

    @app.route('/api/gpi/countries', methods=['GET'])
    def gpi_countries():
        try:
            days = max(1, min(int(request.args.get('days', 1)), MAX_DAYS_PER_REQUEST))
        except (TypeError, ValueError):
            days = 1
        end = _date(request.args.get('date')) or datetime.now(timezone.utc)
        dates = [(end - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(days)]
        country = str(request.args.get('country') or '').strip().lower()
        if country and country not in COUNTRIES:
            return jsonify({'success': False, 'error': 'unknown country', 'countries': sorted(COUNTRIES)}), 404
        found = read_days(dates)
        records = [with_notes(found[d]) for d in dates if d in found]
        if country:
            records = [dict({k: v for k, v in r.items() if k not in ('countries', 'gaps')},
                            reading=(r.get('countries') or {}).get(country)) for r in records]
        return jsonify({'success': True, 'count': len(records), 'missing_days': [d for d in dates if d not in found],
                        'country': country or None, 'days': records})

    @app.route('/api/gpi/countries/changes', methods=['GET'])
    def gpi_countries_changes():
        try:
            days = max(1, min(int(request.args.get('days', 7)), 90))
        except (TypeError, ValueError):
            days = 7
        return jsonify(dict(changes([days])[days], success=True))

    print('[Country Record] \u2705 Routes registered: /api/gpi/countries, /api/gpi/countries/changes')
