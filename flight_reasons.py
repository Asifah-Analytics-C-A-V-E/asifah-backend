"""
flight_reasons.py -- Asifah Analytics -- SHARED MODULE (the same file on every backend)
v1.1.0 -- 26 December 2026 (evening): the reason names the country where the event is, not the country
          of the airport. "Coalition attacks in Yemen, Dammam flights suspended" is about Yemen.

WHY WAS THE FLIGHT CANCELLED?

flight_watch.py lists the disruptions. This module adds the "Here's why" line when
the event behind a disruption also shows on that country's Rhetoric page.

TWO CASES, NEVER MIXED
  stated   The flight headline itself names the cause ("airline cancels flight as
           protesters block the airport road"). The tracker of the country where the
           event is must also hold a fresh story that puts the same kind of event in
           that country.
  likely   The flight headline names no cause, but the tracker holds an event that
           can stop flights in the same place on the same days. This needs all of:
             - an event at the airport, in the airspace or over flights (or a coup)
             - two outlets for the event, one of them not a Telegram channel
             - a new cancellation or suspension (not an extension)
             - a named airline, or two outlets for the disruption
           The page says that the flight report does not give this as the cause.

WHEN THERE IS NO LINE
  * The headline names another cause: weather, a staff strike, a technical fault,
    money, health, a passenger. An event in the same city does not change that.
  * The headline says "strike" and does not say which kind.
  * No tracker story fits, or the country has no Rhetoric page.
  A country's level is never read here. A level is not a cause.

COST
  No scan and no news search. It reads the tracker's stored result (one read per
  country with a live disruption, every 6 hours) and lets it go.
  It writes nothing back, so it cannot move a level or a score.
"""

import re
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse

FLIGHT_REASONS_VERSION = '1.1.0'

# Destination label (flight_watch.PROFILES) -> tracker id. The page is
# rhetoric-<id>.html and the stored result is rhetoric:<id>:latest.
TRACKERS = {
    # Middle East
    'Israel': 'israel', 'Lebanon': 'lebanon', 'Syria': 'syria', 'Iran': 'iran', 'Iraq': 'iraq',
    'Yemen': 'yemen', 'UAE': 'uae', 'Saudi Arabia': 'saudi_arabia', 'Qatar': 'qatar', 'Oman': 'oman',
    'Egypt': 'egypt', 'Turkey': 'turkey',
    # Africa
    'Sudan': 'sudan', 'Somalia': 'somalia', 'DR Congo': 'drc', 'Mali': 'mali', 'Burkina Faso': 'burkina_faso',
    'Niger': 'niger', 'Central African Republic': 'car', 'Libya': 'libya', 'Mozambique': 'mozambique',
    'Rwanda': 'rwanda', 'Ghana': 'ghana',
    # Asia-Pacific
    'Taiwan': 'taiwan', 'China': 'china', 'North Korea': 'dprk', 'South Korea': 'south_korea', 'Japan': 'japan',
    'Philippines': 'philippines', 'Vietnam': 'vietnam', 'India': 'india', 'Pakistan': 'pakistan',
    'Afghanistan': 'afghanistan', 'Kazakhstan': 'kazakhstan',
    # Europe
    'Ukraine': 'ukraine', 'Russia': 'russia', 'Belarus': 'belarus', 'Moldova': 'moldova', 'Lithuania': 'baltics',
    'Latvia': 'baltics', 'Estonia': 'baltics', 'Finland': 'finland', 'Poland': 'poland', 'Armenia': 'armenia',
    'Azerbaijan': 'azerbaijan', 'Cyprus': 'cyprus', 'Greece': 'greece', 'United Kingdom': 'uk',
    'Hungary': 'hungary', 'Romania': 'romania', 'Greenland': 'greenland',
    # Western Hemisphere
    'Venezuela': 'venezuela', 'Cuba': 'cuba', 'Haiti': 'haiti', 'Honduras': 'honduras',
    'El Salvador': 'el_salvador', 'Colombia': 'colombia', 'Peru': 'peru', 'Bolivia': 'bolivia', 'Chile': 'chile',
    'Argentina': 'argentina', 'Mexico': 'mexico', 'Panama': 'panama', 'Canada': 'canada', 'United States': 'us',
}
THE = {'UAE', 'Philippines', 'Central African Republic', 'United Kingdom', 'United States'}
PAGE_NAME = {'baltics': 'Baltics'}

DAYS_BEFORE = 3        # a "likely" event may start this long before the flight report
DAYS_AFTER = 1
FRESH_DAYS = 7         # a "stated" cause needs a tracker story at most this old


# ========================================
# WORDS
# ========================================
def _rx(p):
    return re.compile(p, re.I)


# Causes that have nothing to do with a Rhetoric page.
_KINETIC_STRIKE = (r'(?:air|missile|rocket|drone|military|israeli?|u\.?s\.?|american|russian?|ukrainian|ukraine|iranian|iran|saudi|'
                   r'turkish|pakistani|indian|houthi|coalition|idf|nato|retaliatory|deadly)[- ]?strikes?')
_OTHER = [
    ('staff strike', _rx(r'\b(?:pilots?|crews?|staff|workers?|unions?|controllers?|handlers?|employees|ground services)\b'
                         r'[^.]{0,40}\b(?:strik\w+|walk\w* out|walkouts?|stoppage|protest\w*)\b'
                         r'|\b(?:strik\w+|walkouts?|stoppage)\b[^.]{0,30}\b(?:pilots?|crews?|staff|workers?|unions?|'
                         r'controllers?|handlers?|employees)\b'
                         r'|\b(?:general|national|nationwide|transport|airport|airline|rail|24-hour|48-hour|one-day|two-day)'
                         r' strikes?\b|\bstrike action\b|\bindustrial action\b|\blabou?r (?:dispute|action|unrest)\b'
                         r'|\bwalkouts?\b|\bstrikes? over (?:pay|wages)\b|\bstaff(?:ing)? shortages?\b')),
    ('weather', _rx(r'\b(?:weather|(?:winter|tropical|snow|thunder|sand|dust|ice|severe|geomagnetic|solar)[- ]?storms?|'
                    r'(?:amid|due to|after|as|over|by|because of) (?:an? |the )?storms?(?! (?:the|airports?|parliament|embassy|runway|into))|'
                    r'storm (?:hits|batters|forces|disrupts|grounds|warning)|snow\w*|blizzard|fog|smog|typhoon|hurricane|cyclone|tornado|'
                    r'haze|heavy rains?|rainfall|flood\w*|high winds?|strong winds?|gales?|lightning|icy|ice storm|'
                    r'monsoon|low visibility|poor visibility|visibility (?:drops|falls|plunges|dips|down)|heatwave)\b')),
    ('natural event', _rx(r'\b(?:volcan\w*|ash cloud|earthquake|tsunami|wildfires?|bird strikes?)\b')),
    ('technical fault', _rx(r'\b(?:technical|cyber[- ]?attack\w*|hack(?:ed|ers|ing)|glitch\w*|outage|software|system failure|radar (?:fault|failure)|it failure|'
                            r'engine|maintenance|safety check\w*|inspections?|grounded? (?:boeing|airbus)|recall|'
                            r'runway (?:repair|work|excursion)\w*|crash\w*)\b')),
    ('business', _rx(r'\b(?:fuel (?:costs?|prices?|shock|shortages?)|jet fuel|bankrupt\w*|insolven\w*|(?:low|weak|falling|poor|lack of) demand|'
                     r'unprofitable|loss-making|aircraft shortage|restructur\w*|merger|cost[- ]cutting|unpaid)\b')),
    ('health', _rx(r'\b(?:ebola|cholera|measles|mpox|outbreak(?! of (?:war|fighting|violence|hostilities|conflict))|quarantine|virus|pandemic|coronavirus|covid\w*|plague)\b')),
    ('passenger', _rx(r'\b(?:passenger gets|unruly|drunk\w*|argument|smell|heart attack|medical emergency|bomb (?:hoax|threat|scare))\b')),
]
_KINETIC_RX = _rx(r'\b' + _KINETIC_STRIKE + r'\b|\bstrikes? (?:on|against|hits?|near|targets?)\b')
_BARE_STRIKE_RX = _rx(r'\bstrikes?\b|\bstriking\b')

_AIRPORT_RX = _rx(r'\bairports?\b')
_FLIGHT_WORD_RX = _rx(r'\b(?:airports?|airspace|flights?|airlines?|aviation)\b')
_BLOCK_RX = _rx(r'\bblock\w*\b|\broadblocks?\b|\bsit-ins?\b|\bprotest\w*\b|\bdemonstrat\w+\b|\bbarricad\w+\b|\bbesieg\w+\b|'
                r'\bburn\w* tyres\b|\bburn\w* tires\b|\bhighway cut\b|\broads? (?:closed|cut)\b')
_ROAD_RX = _rx(r'\broads?\b|\bhighway\b|\baccess\b|\broadblocks?\b')
_HEZ_RX = _rx(r'\b(?:hezbollah|hizballah|hizbullah)\b')
_KATAIB_RX = _rx(r"\bkata.?ib[- ](?:hezbollah|hizballah|hizbullah)\b")   # the Iraqi group, not the Lebanese one

_ATTACK_RX = _rx(r"\b(?:missiles?|rockets?|air ?raids?|airstrikes?|air strikes?|attack(?:s|ed)?|bomb(?:s|ed|ing|ings)?|"
                 r"shell(?:ing|ed)|explosions?|(?:bomb|car|deadly|huge|twin) blasts?|blasts? (?:near|at|in|rocks?|hits?)|"
                 r"drones? (?:strikes?|struck|hits?|kills?|explo\w+|slam\w*|crash\w*)|(?:hit|struck|targeted|bombed|killed) by (?:\w+ )?drones?)\b")
# A drone or a balloon seen near an airport stops flights, but it is not an attack.
_INTRUSION_RX = _rx(r'\b(?:drones?|balloons?|uavs?)\b')
_FIGHT_RX = _rx(r'\b(?:(?<!trade )(?<!price )(?<!fare )war|fighting|clash(?:es|ed)?|offensive|hostilities|invasion|gunfire|gunfight|battles?|siege|militants?|jihadists?|insurgents?|rebels|gangs?)\b')
_UNREST_RX = _rx(r'\b(?:protest\w*|demonstrat\w+|riot\w*|unrest|sit-ins?|roadblocks?|(?:road )?blockades?)\b')
_COUP_RX = _rx(r'\b(?:coup|putsch|mutiny|military takeover)\b')
_AIRSPACE_RX = _rx(r'\bclos(?:es|ed|ing|ure)\b[^.]{0,30}\bairspace\b|\bairspace\b[^.]{0,30}\b(?:clos(?:ed|ure|ures)|shut\w*|restrict\w+)\b')
_SANCTION_RX = _rx(r'\bsanctions?\b|\bpolitical pressure\b|\bdiplomatic (?:row|rift|dispute|crisis)\b')
# "sanctions relief" or "after sanctions were lifted" is a reason to fly, not to stop
_SANCTION_OFF_RX = _rx(r'\bsanctions? (?:relief|lifted|eased|waiver)\b|\b(?:lift|ease|end)\w* (?:of )?sanctions?\b')


def other_cause(text):
    """The name of an unrelated cause that the headline gives, or None."""
    t = _KINETIC_RX.sub(' ', text or '')
    for name, rx in _OTHER:
        if rx.search(t):
            return name
    return None


def _strike_unclear(text):
    t = _KINETIC_RX.sub(' ', text or '')
    return bool(_BARE_STRIKE_RX.search(t))


def cause_kind(text):
    """What kind of event the words describe: airport_blockade | coup | attack |
    fighting | intrusion | airspace | unrest | sanctions | None. The most specific one wins."""
    t = text or ''
    if _AIRPORT_RX.search(t) and _BLOCK_RX.search(t) and not _ATTACK_RX.search(t):
        return 'airport_blockade' if (_ROAD_RX.search(t) or re.search(r'\bblock\w*|\bsit-in', t, re.I)) else 'unrest'
    if _COUP_RX.search(t):
        return 'coup'
    if _ATTACK_RX.search(t) or _KINETIC_RX.search(t):
        return 'attack'
    if _UNREST_RX.search(t):
        return 'unrest'
    if _FIGHT_RX.search(t):
        return 'fighting'
    if _INTRUSION_RX.search(t):
        return 'intrusion'
    if _AIRSPACE_RX.search(t):
        return 'airspace'
    if _SANCTION_RX.search(t) and not _SANCTION_OFF_RX.search(t):
        return 'sanctions'
    return None


# ========================================
# WHERE THE EVENT IS
# "Russian missile attack on Ukraine" is in Ukraine, whichever airport closed for it.
# ========================================
LOCATED = {'attack', 'fighting', 'unrest', 'coup', 'intrusion'}     # kinds that happen in one country
_ADJ = {'Israel': ['Israeli'], 'Lebanon': ['Lebanese'], 'Syria': ['Syrian'], 'Iran': ['Iranian'], 'Iraq': ['Iraqi'],
        'Yemen': ['Yemeni'], 'UAE': ['Emirati'], 'Qatar': ['Qatari'], 'Egypt': ['Egyptian'], 'Turkey': ['Turkish'],
        'Ukraine': ['Ukrainian', 'Odesa', 'Kharkiv', 'Lviv'], 'Russia': ['Russian'], 'Poland': ['Polish'], 'Romania': ['Romanian'],
        'Moldova': ['Moldovan'], 'Pakistan': ['Pakistani'], 'Afghanistan': ['Afghan'], 'India': ['Indian'],
        'Sudan': ['Sudanese', 'Darfur', 'El Fasher'], 'Somalia': ['Somali'], 'Libya': ['Libyan'], 'Haiti': ['Haitian'],
        'Venezuela': ['Venezuelan'], 'Colombia': ['Colombian'], 'Cuba': ['Cuban'], 'Bolivia': ['Bolivian']}
_EVENT = (r"(?:missiles?|rockets?|drones?|balloons?|uavs?|air ?raids?|air ?strikes?|strikes?|attack(?:s|ed|ing)?|"
          r"bomb(?:s|ed|ing|ings)?|shell(?:s|ing|ed)|explosions?|blasts?|war|fighting|clash(?:es|ed)?|offensive|hostilities|"
          r"invasion|invades?|gunfire|gunfight|battles?|siege|militants?|jihadists?|insurgents?|rebels|gangs?|violence|"
          r"protests?|protesters|demonstrat\w+|riot\w*|unrest|sit-ins?|roadblocks?|blockades?|coup|putsch|mutiny|military takeover)")
_EVENT_RX = _rx(r'\b' + _EVENT + r'\b')
_ACT_RX = _rx(r'^(?:attack(?:s|ed)|strikes|bomb(?:s|ed)|shell(?:s|ed)|invades?)$')
_PREP_END_RX = _rx(r"(?:^|\s)(?:on|in|into|against|at|near|over|inside|across|targets?|targeting|hits?|rocks?|kills?|"
                   r"strikes?|struck|bombs?|bombed|shells|clos(?:e|es|ed)|shuts?|halts?|reach(?:es)?|enters?|violates?)\s+(?:the\s+)?"
                   r"(?:(?:north|south|east|west|central)\w*\s+|capital\s+|key\s+|several\s+|occupied\s+)?(?:city of\s+)?$")
_GAP_STOP_RX = _rx(r"[,;:|]|\b(?:flights?|airlines?|airports?|routes?|by|as|after|before|says?|said|claims?|warns?|over fears)\b")
_HIT_RX = _rx(r"^(?:'s)?\s+(?:(?:is|was|were|has been|have been|comes?|came|again|capital|airport|port|city)\s+){0,3}"
              r"(?:hit|struck|attacked|bombed|targeted|shelled|rocked|under (?:\w+ )?(?:attack|fire)|fac(?:es|ing)|suffers?|repels?|"
              r"intercepts?|shoots? down|downs)\b")
_OWN_RX = _rx(r"^(?:'s)?\s+(?:\w+\s+)?(?:war|gangs?|fighting|clashes|violence|unrest|protests?|demonstrations?|riots?|coup|"
              r"mutiny|offensive|insurgency|blockades?|roadblocks?)\b")
# The words are there and the event is not: it was stopped, planned, feared, or it is an anniversary.
_NOT_HERE_RX = _rx(r"\b(?:foil(?:s|ed)?|thwart(?:s|ed)?|prevent(?:s|ed)?|averted|plann(?:ed|ing)|plot(?:s|ted)?|solidarity|condemn\w*|"
                   r"anniversary|exercises?|drills?|would|could|might|fears? of|threat(?:en\w*|s)? (?:to|of)|if)\b")


def event_country(text, aliases=None):
    """The country where the headline puts the event, or None where it does not say."""
    text = text or ''
    events = list(_EVENT_RX.finditer(text))
    if not events:
        return None
    places = []
    for label, names in (aliases or {c: [c] for c in TRACKERS}).items():
        for n in [a.lstrip('*') for a in names] + _ADJ.get(label, []):
            for m in re.finditer(r'(?<!\w)' + re.escape(n) + r'(?!\w)', text, 0 if n.isupper() else re.I):
                places.append((m.start(), -len(n), m.end(), label))
    places.sort()
    taken, best = 0, []
    for a, _, b, label in places:
        if a < taken:
            continue                            # "South Sudan" is not also "Sudan"
        taken = b
        after = text[b:]
        if re.match(r'-(?:led|backed|linked|based|bound|born)', after, re.I):
            continue
        rank = 0
        for e in events:
            gap = text[e.end():a]
            if e.end() > a or len(gap.split()) > 7 or _GAP_STOP_RX.search(gap):
                continue
            if _PREP_END_RX.search(gap) or (not gap.strip() and _ACT_RX.match(e.group(0))):
                rank = max(rank, 3)
        if _HIT_RX.match(after):
            rank = max(rank, 2)
        if _OWN_RX.match(after):
            rank = max(rank, 1)
        if rank:
            best.append((-rank, a, label))
    return min(best)[2] if best else None


# Which tracker stories can stand behind which stated cause.
SUPPORTS = {
    'airport_blockade': {'airport_blockade', 'unrest'},
    'unrest': {'unrest', 'airport_blockade'},
    'coup': {'coup'},
    'attack': {'attack'},
    'fighting': {'fighting', 'attack'},
    'intrusion': {'intrusion', 'attack', 'airspace'},
    'airspace': {'airspace', 'attack', 'intrusion'},
    'sanctions': {'sanctions'},
}


# ========================================
# THE TRACKER'S STORIES
# ========================================
def _when(s):
    s = str(s or '').strip()
    if not s:
        return None
    if re.fullmatch(r'\d{8}T\d{6}Z', s):
        return datetime.strptime(s, '%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc)
    try:
        d = datetime.fromisoformat(s.replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime
        d = parsedate_to_datetime(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _outlet(item):
    src = item.get('source') or item.get('outlet') or ''
    if isinstance(src, dict):
        src = src.get('name') or ''
    src = str(src).strip()
    url = str(item.get('url') or item.get('link') or '')
    host = (urlparse(url).hostname or '').lower() if url.startswith('http') else ''
    if not src or src.lower().startswith(('gdelt', 'google news', 'newsapi', 'brave', 'unknown')):
        return re.sub(r'^(?:www|amp|english|en)\.', '', host)
    return re.sub(r'\s*\((?:en|ar|fr|es|he|eng|ara)\)$', '', src.lower())


def tracker_stories(payload, limit=600):
    """Every dated headline in a tracker's stored result, whatever block it sits in."""
    out, seen, stack = [], set(), [payload]
    while stack and len(out) < limit:
        o = stack.pop()
        if isinstance(o, dict):
            title = o.get('title') or o.get('headline')
            when = o.get('published') or o.get('publishedAt') or o.get('published_at') or o.get('date')
            if isinstance(title, str) and title.strip() and isinstance(when, str):
                d, outlet = _when(when), _outlet(o)
                key = (re.sub(r'\W+', '', title.lower())[:80], outlet)
                if d and outlet and key not in seen:
                    seen.add(key)
                    url = str(o.get('url') or o.get('link') or '')
                    src = o.get('source')
                    if isinstance(src, dict):
                        src = src.get('name')
                    src = str(src or '').strip()
                    out.append({'title': re.sub(r'\s+', ' ', title).strip()[:160], 'when': d, 'outlet': outlet,
                                'source': outlet if not src or src.lower().startswith('gdelt') else src,
                                'url': url if url.startswith('http') else ''})
            stack.extend(v for v in o.values() if isinstance(v, (dict, list)))
        elif isinstance(o, list):
            stack.extend(v for v in o if isinstance(v, (dict, list)))
    return out


def _is_telegram(outlet):
    return outlet.startswith('telegram')


# ========================================
# THE LINE
# ========================================
def _the(country):
    return f'the {country}' if country in THE else country


def sentence(kind, country, place, texts):
    """One plain sentence on the event. texts: the headlines it rests on."""
    joined = ' | '.join(texts)
    hez = country == 'Lebanon' and _HEZ_RX.search(_KATAIB_RX.sub(' ', joined))
    who = 'Hizballah supporters' if hez else 'Protesters'
    c = _the(country)
    if kind == 'airport_blockade':
        at = f'{place} airport' if place and place != country else f'an airport in {c}'
        if re.search(r'\bblock\w*|\broadblock|\bcut\b|\bclosed\b', joined, re.I):
            return (f'{who} blocked the road to {at}.' if _ROAD_RX.search(joined)
                    else f'{who} blocked {at}.')
        return f'{who} are holding a sit-in at {at}.' if re.search(r'sit-in', joined, re.I) else f'{who} are at {at}.'
    return {
        'unrest': f'Hizballah supporters are holding protests in {c}.' if hez else f'There are protests in {c}.',
        'coup': f'There is a coup, or an attempt at one, in {c}.',
        'attack': f'There are attacks in {c}.',
        'fighting': f'There is fighting in {c}.',
        'intrusion': f'Drones or balloons were reported in or near {c}.',
        'airspace': f'Airspace is closed in or near {c}.',
        'sanctions': f'Sanctions or a political dispute affect flights to {c}.',
    }[kind]


def _city(country, place, aliases):
    """The city to name: the place in the headline, or the country's first alias."""
    if place and place != country:
        return place
    al = [a.lstrip('*') for a in (aliases or {}).get(country, [])]
    return al[0] if al and al[0] != country else ''


def explain(record, stories_for, aliases=None, now=None):
    """record: one flight_watch record. stories_for(tracker_id) -> list from tracker_stories().
    aliases: {country label: [place names]}. -> the 'why' block, or None."""
    now = now or datetime.now(timezone.utc)
    if record.get('status') == 'Resumed':
        return None
    heads = [h for h in [record.get('headline')] + list(record.get('related') or []) if h]
    if any(other_cause(h) for h in heads):
        return None
    pub = _when(record.get('date'))
    if not pub:
        return None
    countries = [c for c in [record.get('country')] + list(record.get('also') or []) if c in TRACKERS]
    head = next((h for h in heads if cause_kind(h)), '')
    kind = cause_kind(head)
    if kind:
        if kind in LOCATED:
            where = event_country(head, aliases)
            countries = [c for c in ([where] if where else countries[:1]) if c in TRACKERS]
        for c in countries:
            hits = [s for s in stories_for(TRACKERS[c]) if cause_kind(s['title']) in SUPPORTS[kind]
                    and not other_cause(s['title']) and _happens_in(c, s['title'], aliases)
                    and timedelta(0) <= now - s['when'] + timedelta(hours=6) <= timedelta(days=FRESH_DAYS)
                    and _names(c, s['title'], aliases)]
            if hits:
                place = _city(c, record.get('destination') if c == record.get('country') else '', aliases)
                return _block('stated', kind, c, place, [head], hits)
        return None
    if any(_strike_unclear(h) for h in heads):
        return None
    if record.get('status') not in ('Cancelled', 'Suspended', 'Rerouted'):
        return None
    named = record.get('airline') not in ('Not named', 'Several carriers', None, '')
    if not named and int(record.get('outlet_count') or 1) < 2:
        return None
    for c in countries[:1]:                    # the same place only
        near = [s for s in stories_for(TRACKERS[c])
                if pub - timedelta(days=DAYS_BEFORE) <= s['when'] <= pub + timedelta(days=DAYS_AFTER)
                and not other_cause(s['title']) and not _strike_unclear(s['title']) and _names(c, s['title'], aliases)
                and _happens_in(c, s['title'], aliases, strict=False)]
        for k in ('airport_blockade', 'airspace', 'intrusion', 'coup', 'attack'):
            hits = [s for s in near if (cause_kind(s['title']) == k or (k == 'airspace' and _AIRSPACE_RX.search(s['title'])))
                    and (k == 'coup' or _FLIGHT_WORD_RX.search(s['title']))]
            outs = {s['outlet'] for s in hits}
            if len(outs) >= 2 and any(not _is_telegram(o) for o in outs):
                place = _city(c, record.get('destination'), aliases)
                return _block('likely', k, c, place, [s['title'] for s in hits], hits)
    return None


def _happens_in(country, text, aliases, strict=True):
    """The story puts the event in this country. strict: it says so; else: it does not say another."""
    if _NOT_HERE_RX.search(text):
        return False
    if cause_kind(text) not in LOCATED:
        return True
    where = event_country(text, aliases)
    return where == country or (where is None and not strict)


def _names(country, text, aliases):
    names = [a.lstrip('*') for a in (aliases or {}).get(country, [])] + _ADJ.get(country, []) or [country]
    return any(re.search(r'(?<!\w)' + re.escape(n) + r'(?!\w)', text, 0 if n.isupper() else re.I) for n in names)


def _block(basis, kind, country, place, texts, hits):
    tid = TRACKERS[country]
    hits = sorted(hits, key=lambda s: (_is_telegram(s['outlet']), cause_kind(s['title']) != kind, -s['when'].timestamp()))
    ex, seen = [], set()
    for s in hits:
        if s['outlet'] in seen or not s['url']:
            continue
        seen.add(s['outlet'])
        ex.append({'title': s['title'], 'source': s['source'], 'url': s['url'], 'published': s['when'].isoformat()})
        if len(ex) == 2:
            break
    return {
        'basis': basis,
        'kind': kind,
        'country': country,
        'sentence': sentence(kind, country, place, texts),
        'note': ('The flight report names this cause.' if basis == 'stated' else
                 'Same place, same days. The flight report does not say that this is the cause.'),
        'page': f'rhetoric-{tid}.html',
        'link_text': f"See the {PAGE_NAME.get(tid, country)} Rhetoric page",
        'outlets': len({s['outlet'] for s in hits}),
        'examples': ex,
        'version': FLIGHT_REASONS_VERSION,
    }


def attach(records, read, aliases=None, now=None):
    """Adds record['why'] where one holds. read(key) -> a stored result or None.
    Each tracker is read once, at most, and is not kept. Returns the counts."""
    cache, n = {}, {'stated': 0, 'likely': 0, 'trackers_read': 0}

    def stories_for(tid):
        if tid not in cache:
            try:
                payload = read(f'rhetoric:{tid}:latest')
            except Exception:
                payload = None
            n['trackers_read'] += 1
            cache[tid] = tracker_stories(payload) if payload else []
        return cache[tid]

    for r in records:
        r.pop('why', None)
        try:
            why = explain(r, stories_for, aliases=aliases, now=now)
        except Exception as e:
            print(f"[Flights] why skipped: {type(e).__name__}: {str(e)[:100]}")
            why = None
        if why:
            r['why'] = why
            n[why['basis']] += 1
    return n
