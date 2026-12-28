"""
hormuz_signal.py -- Asifah Analytics -- Middle East backend
v1.3.0 -- 28 December 2026 (one story copied by many sites counts once).

ONE ANSWER TO ONE QUESTION: is the Strait of Hormuz under pressure right now?

Before this, each reader worked it out alone from Iran's score, with two
different bars. On Dec 27 2026 the strait carried a small share of its normal
traffic and tankers were burning, and China, Japan, Taiwan, India and Vietnam
all read "no pressure", because Iran's score stood at 56 and their bar was 60.

THE SIGNAL IS ON WHEN EITHER IS TRUE
  ships     fewer than half the normal number of ships crossed in the latest
            week counted (IMF PortWatch, already read by chokepoint_transits.py)
  attacks   two outlets this week report a trade ship hit, seized or on fire there
            (from the articles the Iran scan has already fetched; warships and
            social posts do not count)

The Iran scan writes the answer into its own fingerprint, as
iran_hormuz_pressure and hormuz{...}. Every reader takes it from there.

IT NEVER MOVES A LEVEL. Hormuz is context for the countries that buy oil
through it. Their own news sets their level (the Dec 24 2026 rule).
No ship count and no reports on file means "unread", never "calm".

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re
from datetime import date, datetime, timedelta, timezone

import confirmed_act as _act
import leader_voices as _lv

__version__ = '1.3.0'

SHARE = 50              # percent of normal traffic
COUNT_MAX_AGE = 21      # days; PortWatch runs about a week behind
_PLACE = re.compile(r'\bhormuz\b', re.I)
_OTHER_SEA = re.compile(r'\b(?:red sea|black sea|baltic|mediterranean|bab[ -]el[ -]mandeb|gulf of aden|yemen|somalia|caribbean|venezuela|taiwan|south china sea)\b', re.I)

# WHAT COUNTS (Dec 27 2026). The ship must be the thing that was hit, seized or
# burning. "Tankers avoid Hormuz as missiles fly" names a ship and a missile, and
# no ship was touched. So each part of a headline is read alone, and the words
# must stand in one of the orders in _HURT.
# Trade ships only. A warship hit by a strike is the war, and it says nothing about
# whether oil can pass. "Iranian vessels" with no more detail are read as warships.
_W = r"(?:[\w'’.$%-]+\s+)"
_STOP = r"(?!(?:as|while|after|near|off|in|on|at|over|from|for|with|by|and|but|amid|despite|against|back|out|navy|naval|war|patrol|military|warships?|aircraft|insurers?|iran|to|let|lets|deal|leaves?|left|leaving|strand\w*|forc\w+|keeps?|sends?|sent|blocks?|stops?|stopp\w+|turns?|that|which|who|says?)\b)"
_SHIP = r"(?<!navy )(?<!naval )(?<!patrol )(?<!military )(?<!guard )(?<!war )(?:tankers?|(?:(?<!iranian )(?<!iran's )(?<!iran’s )(?<!iran )(?<!to-)(?:ships?|vessels?))|(?:lng|gas|bulk|car|ore|crude) carriers?|vlccs?|freighters?|bulkers?|containerships?)(?![-'’])(?!\s+(?:owners?|crews?|insur\w*|traffic|firms?|compan\w*|operators?|trade|talks|escorts?|rates?|data|pay|routes?|stocks?|lanes?|captains?|industry|brokers?|track\w*|transits?|movements?|deals?|markets?|parts)\b)"
_BE = r"(?:(?:was|were|is|are|been|being|has|have|had|reportedly|also|again|again,|both)\s+){0,3}"
_TAIL = r"(?!\s+by\s+(?:[\w-]+\s+){0,2}(?:delays?|sanctions|storms?|weather|fees|costs?|rates?|crisis|tolls?|tariffs?|shortages?|closure|blockade|war|rules?|traffic|jamming)\b)(?=\s*(?:$|[,.;:!)]|(?:by|near|in|off|at|as|after|with|while|on|from|outside|close|during|over|and|amid|today|overnight|again|for|crossing|passing|trying|leaving|entering)\b))"
_HURT = [re.compile(x, re.I) for x in (
    # Tanker ablaze / two tankers explode / ships sunk
    r"\b%s\s+%s(?:ablaze|aflame|on fire|burn(?:s|ing)|catch(?:es)? fire|caught fire|explodes?|exploded|exploding|blows? up|blew up|sinks?|sank|sunk|sinking|seized|boarded|hijacked|torpedoed|set (?:ablaze|on fire))\b" % (_SHIP, _BE),
    # Tanker hit near ... / vessel damaged by ... / ships attacked in ...  ("tankers hit record rates" is not this)
    r"\b%s\s+%s(?:hit|struck|attacked|damaged|bombed|targeted|shelled|blast|under attack|under fire)\b%s" % (_SHIP, _BE, _TAIL),
    # Two tankers ... hit mines
    r"\b%s\s+%s{0,6}?['‘\"“]?(?:hit|hits|hitting|struck|strikes?|striking|collided? with|collides with|ran into)\s+(?:an?\s+|sea\s+|naval\s+|the\s+|iranian\s+){0,3}mines?\b" % (_SHIP, _W),
    # Drone hits cargo ship / Iran seizes tanker / attacks on ships
    r"\b(?:hits?|hitting|str(?:ikes?|uck|iking)|attack(?:s|ed|ing)?|seiz(?:es?|ed|ing)|boards?|boarded|rocks|rocked|hijack(?:s|ed)|sinks?|sank|torpedo(?:es|ed)|bomb(?:s|ed)|damag(?:es|ed)|target(?:s|ed)|shell(?:s|ed)|(?:fires?|fired|firing) (?:on|at)|sets? fire to|(?:attacks?|strikes?|fire|explosions?|blasts?) (?:on|aboard)|seizure of|struck and halted)\s+(?:%s%s){0,5}?%s\b" % (_STOP, _W, _SHIP),
    # tanker blasts / ship attack
    r"\b(?:tanker|ship|vessel) (?:attacks?|blasts?|explosions?|seizures?|strikes?|fire)\b%s" % _TAIL,
)]
# In the same part of the headline: it has not happened, or somebody says it did not.
_NOT_YET = re.compile(r"\b(?:could|may|might|would|will|if|unless|should|can|cannot|can't|plans?|planned|vows?|threat(?:s|ens?|ened)?|warns?|warned|den(?:y|ies|ied)|avoid(?:s|ed|ing)?|stop(?:s|ped)|risks?|fears?|feared|"
                      r"foiled|thwart\w*|prevent\w*|repel\w*|avert\w*|no|not|never|drills?|exercises?|simulat\w*|to (?:hit|strike|attack|seize|board|target|sink|bomb))\b|\?", re.I)
# Anywhere in the headline: old news, an aftermath story, or a money story.
_OLD = re.compile(r"\b(?:anniversary|years? ago|months? ago|weeks? ago|(?:last|previous) (?:month|year|spring|summer|autumn|fall|winter)|earlier this year|(?:months?|weeks?|years?) (?:after|since|on)|since (?:the )?(?:war|start)|"
                  r"recall\w*|remember\w*|timeline|history|explainer|explained|how|why|what|releas\w*|frees|freed|returns? home|salvag\w*|tow(?:s|ed|ing)?|lawsuit|trial|sentenc\w*|insurance|insurers?|premiums?|"
                  r"clear(?:s|ed|ing)? mines?|mine[- ]?(?:clear\w*|hunt\w*|sweep\w*)|19\d\d|20[01]\d|202[0-5])\b", re.I)
_MONTHS = ('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december')
_PART = re.compile(r"\s*(?:;|\s[-–—|]\s|:\s|\?\s|,\s|\b(?:as|while|amid|despite|whereas|after|before|when|until|once)\b)\s*", re.I)


def _old_month(title, at):
    """'Tanker seized in June' in a December story is not this week's attack."""
    near = {_MONTHS[at.month - 1], _MONTHS[(at - timedelta(days=8)).month - 1]}
    return any(m not in near for m in re.findall(r"\b(?:in|on|since|from|last)\s+(%s)\b" % '|'.join(_MONTHS), title.lower()))


def ship_hurt(title, at=None):
    """Does this headline report that a trade ship near Hormuz was hit, seized or burning?"""
    if not _PLACE.search(title) or _OLD.search(title) or _lv._SKIP.search(title) or (at and _old_month(title, at)):
        return False
    title = title.replace('?', '? ')
    at_char = 0
    for part in _PART.split(title):
        at_char = title.find(part, at_char) + len(part)
        if title[at_char:at_char + 1] == '?' or _NOT_YET.search(part) or (_OTHER_SEA.search(part) and not _PLACE.search(part)):
            continue
        if any(rx.search(part) for rx in _HURT):
            return True
    return False


# Some publishers put a slogan after their name in Google News: "... - ABC News - Breaking News, Latest News and Videos".
_SLOGAN = re.compile(r"\s[-–|]\s(?:[^-–|]*\b(?:breaking news|latest news|top stories|news and videos)\b[^-–|]*)$", re.I)


def outlet_of(a):
    """The outlet's name, or '' for a social post or a story with no outlet.
    GDELT is a search service, so its stories go by the name of the site."""
    a = dict(a, title=_SLOGAN.sub('', str(a.get('title') or '')))
    url = str(a.get('url') or a.get('link') or '')
    src = a.get('source')
    src = str((src.get('name') if isinstance(src, dict) else src) or '')
    if re.match(r'\s*gdelt\b', src, re.I):
        a['source'] = ''
    name = _act._publisher(a)
    if re.match(r'\s*gdelt\b', name, re.I):
        name = ''
    name = name.rsplit('|', 1)[-1].strip()
    if not name or _act._SOCIAL.search(name) or _act._SOCIAL.search(src) or name.startswith('@') or 't.me/' in url:
        return ''
    return name


_KNOWN = re.compile(r"\b(?:reuters|associated press|ap news|afp|bbc|cnn|nbc news|cbs news|abc news|npr|bloomberg|axios|politico|al jazeera|al arabiya|the national|arab news|al-monitor|rudaw|france 24|the guardian|financial times|"
                    r"new york times|washington post|wall street journal|euronews|sky news|times of israel|haaretz|jerusalem post|anadolu\w*|khaleej times|gulf news|voa|lloyd['’]?s list|gcaptain|tradewinds|maritime executive|usni news)\b|^ap$", re.I)
COPY_LEN = 50           # letters and digits from which the same headline on two sites is a copy


def _known(a):
    try:
        return bool(_KNOWN.search(outlet_of(a)))
    except Exception:
        return False


def title_of(a):
    """The headline without the outlet's name."""
    title = _SLOGAN.sub('', str(a.get('title') or ''))
    title = re.sub(r'\s[-–]\s[^-–|]{2,45}\|[^-–|]{2,45}$', '', title)
    title, _ = _lv.headline(dict(a, title=title))
    tail = ' - ' + (outlet_of(a) or ' ')
    plain = title.replace('’', "'").lower()
    return title[:-len(tail)].strip() if plain.endswith(tail.replace('’', "'").lower()) else title


def attacks(articles, now=None):
    """[{headline, outlet, url, date}], one per outlet and per story: well-known outlets first, then the newest."""
    now = now or datetime.now(timezone.utc)
    seen, texts, out = set(), set(), []
    # Well-known outlets first, so that they are the ones kept when many sites copy one story.
    for a in sorted((x for x in articles or [] if isinstance(x, dict)), key=lambda x: not _known(x)):
        try:
            at = _lv.when(a)
            if at is None or not timedelta(hours=-3) <= now - at <= timedelta(days=7):
                continue
            title = title_of(a)
            if not ship_hurt(title, at):
                continue
            # Social posts are not outlets, and an outlet counts once (confirmed_act.py's rule).
            outlet = outlet_of(a)
            if not outlet:
                continue
            key = _act._brand(outlet)
            # The same long headline on many sites is one report, copied (the house rule in us_iran_state.py).
            text = re.sub(r'\W+', '', title.lower())
            if key in seen or (len(text) >= COPY_LEN and text in texts):
                continue
            seen.add(key)
            texts.add(text)
            out.append({'headline': title[:180], 'outlet': outlet[:50], 'url': str(a.get('url') or a.get('link') or ''), 'date': at.isoformat()})
        except Exception:
            continue
    out.sort(key=lambda r: r['date'], reverse=True)
    out.sort(key=lambda r: not _KNOWN.search(r['outlet']))
    return out


def _ships():
    """PortWatch's figure from the shared store. No fetch of its own."""
    import chokepoint_transits
    return ((chokepoint_transits.get_transits(allow_fetch=False) or {}).get('chokepoints') or {}).get('hormuz') or {}


def _n(x):
    return str(int(round(x))) if x >= 1.5 else ('1' if x >= 0.5 else 'fewer than 1')


def read(articles, ships=None, now=None):
    now = now or datetime.now(timezone.utc)
    try:
        s = _ships() if ships is None else ships
    except Exception as e:
        print('[Hormuz signal] ship count not read: %s' % str(e)[:80])
        s = {}
    fresh = False
    try:
        fresh = bool(s) and (now.date() - date.fromisoformat(s['latest_date'])).days <= COUNT_MAX_AGE
    except Exception:
        pass
    few = fresh and s.get('ratio_pct') is not None and s['ratio_pct'] < SHARE
    hits = attacks(articles, now)
    hit = len(hits) >= 2
    parts = []
    if fresh:
        day = date.fromisoformat(s['latest_date'])
        parts.append('About %s ships a day crossed the Strait of Hormuz in the week to %s %d. The 2025 average was about %s a day. Ships that hide their position are not counted.'
                     % (_n(s['avg_7d']), day.strftime('%b'), day.day, _n(s['baseline_avg'])))
    if hit:
        parts.append('%d outlets this week reported trade ships hit, seized or on fire there.' % len(hits))
    return {'active': bool(few or hit), 'state': 'read' if (fresh or articles) else 'unread',
            'why': [w for w, on in (('ships', few), ('attacks', hit)) if on],
            'ships_a_day': s.get('avg_7d') if fresh else None, 'normal_a_day': s.get('baseline_avg') if fresh else None,
            'share_pct': s.get('ratio_pct') if fresh else None, 'counted_to': s.get('latest_date') if fresh else None,
            'attacks': hits[:4], 'attack_outlets': len(hits), 'text': ' '.join(parts), 'version': __version__, 'read_at': now.isoformat()}
