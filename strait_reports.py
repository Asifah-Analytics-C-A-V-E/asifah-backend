"""
strait_reports.py -- Asifah Analytics -- mines laid, and ships hit, in a watched strait
v1.1.0 -- 1 January 2027

On Dec 31 2026 the Saudi-led coalition said that the Houthis had laid naval mines in
the southern Red Sea. Bab el-Mandeb still read Open, because a strait was scored only
on reports that also name a watched country's forces.

THE RULE (every strait the military tracker knows)
  * Two different outlets, inside 72 hours, report mines laid in a strait, or a ship
    hit there: the strait reads at least CONTESTED. Social posts do not count.
  * It never sets DISRUPTED. That stays for ships that stop (chokepoint_transits.py)
    and for the older reporting score.
  * The text names who says it. It stays a claim until a second side says the same.

THE WAY BACK
  * Seven days with no new two-outlet report: Watched. Fourteen days: no effect.
  * Two outlets report that all the mines are gone, or that the claim was withdrawn:
    the claim ends at once. Only reports that are newer than that can start it again.
  * A denial by the side that is accused does not end it. The text shows the denial.
  * "Coalition removes 26 mines" is neither: it is not new mining, and not an all-clear.

THE BLACK SEA (v1.1.0)
  * Mines have drifted there since 2022, and three navies clear them. So a found mine is not
    a laid mine, and "may have hit a mine" is not a hit. black_sea_mines.py reads these headlines.

Headlines only. Redis keeps the last report between scans. Without Redis the rule still
works on the week of news that the scan holds. Pure functions, and none of them raises.
"""

import re
from datetime import datetime, timedelta, timezone

import black_sea_mines
from banner_gate import is_social, outlet_of

__version__ = '1.1.0'

REDIS_KEY = 'military:strait_reports:v1'
TTL_SECONDS = 30 * 24 * 3600
WINDOW_HOURS = 72
CONTESTED_DAYS = 7
WATCHED_DAYS = 14
RANK = {'open': 0, 'monitored': 1, 'contested': 2, 'disrupted': 3}

NAMES = {
    'hormuz': 'the Strait of Hormuz', 'bab_el_mandeb': 'the Red Sea', 'suez': 'the Suez Canal',
    'taiwan_strait': 'the Taiwan Strait', 'south_china_sea': 'the South China Sea', 'luzon_strait': 'the Luzon Strait',
    'malacca': 'the Strait of Malacca', 'sunda_strait': 'the Sunda Strait', 'bosporus': 'the Turkish Straits',
    'gibraltar': 'the Strait of Gibraltar', 'sicily_strait': 'the Strait of Sicily', 'panama_canal': 'the Panama Canal',
    'magellan': 'the Strait of Magellan', 'baltic': 'the Baltic Sea', 'arctic': 'the Arctic', 'bering_strait': 'the Bering Strait',
    'black_sea': 'the Black Sea', 'mediterranean': 'the eastern Mediterranean', 'caribbean': 'the Caribbean',
}
# Cities and islands in the tracker's own list: a mine or a ship beside these names is often not in the strait.
_NOT_WATER = {'taipei', 'sicily', 'levantine', 'lampedusa', 'pantelleria', 'thule', 'crimea naval'}
_MORE_PLACES = {'bab_el_mandeb': ('jizan', 'jazan', 'hodeidah', 'hodeida', 'hudaydah', 'off yemen',
                                  '\u0627\u0644\u0628\u062d\u0631 \u0627\u0644\u0623\u062d\u0645\u0631', '\u0628\u0627\u0628 \u0627\u0644\u0645\u0646\u062f\u0628'),
                'hormuz': ('\u0645\u0636\u064a\u0642 \u0647\u0631\u0645\u0632',), 'baltic': ('the baltic',)}

# ---- who speaks, and for which side ----
_SIDES = [      # side, name in a sentence, plural verb, pattern
    ('saudi', 'The Saudi-led coalition', False, r"(?:saudi[- ]led |arab |saudi )?coalition"),
    ('saudi', 'Saudi Arabia', False, r"saudi(?: arabia)?|saudis|riyadh"),
    ('saudi', "Yemen's government", False, r"yemen(?:i|'s)? government|yemeni (?:army|forces)"),
    ('houthi', 'The Houthis', True, r"houthis?|ansar ?allah"),
    ('neutral', 'UKMTO, the UK office that warns ships,', False, r"ukmto|uk maritime(?: trade operations)?"),
    ('neutral', 'The Joint Maritime Information Center', False, r"jmic|joint maritime information cent(?:er|re)"),
    ('neutral', "The EU's naval mission", False, r"aspides|eunavfor"),
    ('us', 'The US military', False, r"centcom|u\.s\.|us (?:navy|military|central command|officials?)|pentagon"),
    ('iran', 'Iran', False, r"iran(?:ian)?(?:'s)?|irgc|tehran"),
    ('israel', 'Israel', False, r"israel(?:i)?|idf"),
    ('ukraine', 'Ukraine', False, r"ukrain(?:e|ian)(?:'s)?|kyiv"),
    ('russia', 'Russia', False, r"russia(?:n)?(?:'s)?|moscow|kremlin"),
    ('china', 'China', False, r"chin(?:a|ese)(?:'s)?|beijing"),
    ('taiwan', 'Taiwan', False, r"taiwan(?:ese)?(?:'s)?"),
]
_SAY = r"(?:says?|said|claims?|claimed|accuses?|accused|reports?|reported|announces?|announced|confirms?|confirmed|blames?|alleges?|detects?|detected|warns? of|warned of)"
_BETWEEN = r"(?:[ -](?:military|navy|army|forces|command|officials?|spokes\w+|defen[cs]e|ministry|arabia|media|rebels?|movement)){0,2}"
_SPEAKS = [(side, name, plural, re.compile(r"(?<![\w-])(?:%s)%s:? %s\b|\b(?:according to|per) (?:the )?(?:%s)\b" % (rx, _BETWEEN, _SAY, rx)))
           for side, name, plural, rx in _SIDES]
_PARTY = [(side, name, re.compile(r"(?<![\w-])(?:%s)(?![\w])" % rx)) for side, name, _, rx in _SIDES if side != 'neutral']

_NEUTRAL_FIRST = re.compile(r"ukmto:")       # "UKMTO: Tanker struck ..."

# ---- mines ----
_LAY = (r"(?:lays?|laid|laying|deploys?|deployed|deploying|plants?|planted|planting|positions?|positioned|positioning|"
        r"places?|placed|placing|drops?|dropped|scatter\w*|sow\w*|seed(?:s|ed|ing))")
_LAID = (
    re.compile(r"\b%s\b(?:\W+[\w'-]+){0,4}?\W+mines\b" % _LAY),
    re.compile(r"\bmines\b(?:\W+[\w'-]+){0,3}?\W+(?:laid|planted|deployed|positioned|placed|found|detected|discovered|spotted)\b"),
    re.compile(r"\b(?:mining|mined|mines) (?:of )?(?:the )?(?:southern |northern |key |vital )?(?:red sea|bab |strait|black sea|baltic|persian gulf|hormuz|shipping lanes?)"),
    re.compile(r"\b(?:naval|sea|houthi|iranian|russian) mines (?:in|near|off|at|across)\b"),
    re.compile(r"(?:\u0632\u0631\u0639|\u0632\u0631\u0639\u062a|\u0628\u0632\u0631\u0639|\u0646\u0634\u0631) [^.]{0,30}\u0623\u0644\u063a\u0627\u0645|\u0623\u0644\u063a\u0627\u0645 \u0628\u062d\u0631\u064a\u0629"),
)
_SWEEP = re.compile(r"\b(?:clears?|cleared|clearing|clearance|remov\w+|sweep\w*|swept|destroys?|destroyed|defus\w+|neutrali\w+|dispos\w+|"
                    r"minesweep\w*|mine-?sweep\w*|mine-?hunt\w*|de-?min\w+|dismantl\w+|recover\w*|intercept\w*)\b|\u0625\u0632\u0627\u0644\u0629|\u062a\u062f\u0645\u064a\u0631")
_NOT_NAVAL = re.compile(r"\b(?:gold|coal|lithium|copper|cobalt|coltan|iron|salt|silver|diamond|uranium|potash|phosphate|nickel|zinc|tin|sulfur|"
                        r"minerals?|metals?|nodules?|deposits?|ore|seabed|deep-sea|bitcoin|crypto\w*|miners?|land ?mines?|anti-personnel|"
                        r"drifting|floating|stray|wwii|ww2|world war|second world war)\b")
_ALL_GONE = re.compile(r"\b(?:all|last(?! (?:week|month|year|night))|final|every)\b(?: \w+){0,3} mines?\b[^.]{0,30}\b(?:clear\w*|remov\w*|destroy\w*|gone)|"
                       r"\b(?:clear\w*|remov\w*|destroy\w*)\b(?: of)? (?:the )?(?:all|last(?! (?:week|month|year|night))|final|every)\b(?: \w+){0,3} mines?\b|"
                       r"\b(?:free|clear) of (?:\w+ )?mines\b|\bmine-free\b|\bmine threat (?:is )?over\b")
_NOT_GONE = re.compile(r"\b(?:not|un|never|yet to|until|before|weeks|months|days|vows?|to) (?:\w+ ){0,2}(?:clear|free|all|remove|destroy)|\bhow long\b")
_TAKEN_BACK = re.compile(r"\bno (?:\w+ )?mines?\b[^.]{0,20}\b(?:found|detected|seen|located)|\bf(?:ou|i)nds? no (?:\w+ ){0,2}mines?\b|"
                         r"\bno (?:sign|evidence|trace|proof)s? of [^.]{0,25}\b(?:mines?|mining)\b|"
                         r"\b(?:retract\w*|withdr[ae]w\w*|walks? back|took back|takes back) [^.]{0,40}\b(?:mines?|mining)\b")
_DENIES = re.compile(r"\b(?:den(?:y|ies|ied)|rejects?|rejected|dismiss(?:es|ed)?)\b[^.]{0,50}\b(?:lay\w*|laid|plant\w*|deploy\w*|mining|mines?|attack\w*|strik\w*|hitting|claims?|accusations?|responsib\w+|role)\b")

# ---- ships ----
_SHIP = r"(?:ships?|tankers?|vessels?|freighters?|bulkers?|bulk carrier|cargo carrier|container ?ships?|merchantm[ae]n|warships?|frigate|destroyer|corvette)"
_STRUCK = r"(?:hit|struck|attacked|damaged|sunk|torpedoed|ablaze|on fire|targeted)"
_STRIKES = r"(?:hits?|strikes?|struck|attacks?|attacked|attacking|sinks?|sank|torpedo\w*|damages?|damaged|targets?|targeted)"
_WEAPON = re.compile(r"\b(?:missiles?|drones?|mines?|projectiles?|rockets?|torpedo\w*|explosives?|bombs?|limpet|explosive boat|sea drone|usv|"
                     r"gunfire|shelling|attack\w*|strikes?|houthis?|ukmto|irgc|targeted)\b")
_SHIP_HIT = (
    re.compile(r"\b%s\b(?:\W+(?!(?:by|near|as)\b)[\w'-]+){0,3}?\W+%s\b" % (_SHIP, _STRUCK)),
    re.compile(r"\b%s\b(?:\W+(?:on|a|an|the|two|three|four|five|\d+|more|oil|cargo|saudi|us|u\.s\.|russian|ukrainian|iranian|greek|chinese|"
               r"commercial|merchant|container|bulk|navy|[\w'-]+-(?:flagged|owned|linked))){0,4}\W+%s\b" % (_STRIKES, _SHIP)),
    re.compile(r"\b%s\b(?:\W+[\w'-]+){0,2}?\W+(?:hits?|strikes?) (?:\w+ ){0,2}mine\b" % _SHIP),
    re.compile(r"\bmines?\b (?:hits?|strikes?|struck|damages?|damaged|sinks?|sank)\b(?:\W+[\w'-]+){0,3}?\W+%s\b" % _SHIP),
)
# Not an attack on shipping, or not the strait's shipping.
_NOT_SHIP_HIT = re.compile(r"\b(?:bridge|collid\w*|collision|storm|waves?|reef|aground|sanction\w*|tariffs?|fees?|drug\w*|narco\w*|smuggl\w*|cartel\w*|"
                           r"migrants?|cyber\w*|hack\w*|by (?:delays|costs)|friendship|relationship|spaceships?|whale|strike action|workers|crew strike)\b")
# The act has not happened, is practice, or is old.
_NOT_YET = re.compile(r"\b(?:to|will|would|could|may|might|can|if|plans?|planning|threatens?|threatened|threat(?: of)?|vows?|vowed|fears?(?: of| over)?|feared|"
                      r"risks?(?: of)?|prepar\w+|ready|readies|foils?|foiled|thwart\w*|prevents?|prevented|stops?|stopped|against|attempts?|attempted|tried|tries|"
                      r"warns? (?:against|over)|averts?|averted|never|not|no|without|avoids?|avoided|narrowly|misses)\W+(?:[\w'-]+\W+){0,3}$")
_OTHER_TALK = re.compile(r"\b(?:drills?|exercises?|war ?games?|simulat\w+|rehears\w+|anniversar\w+|history of|explained|explainer|what (?:is|are|if)|how (?:the|do|does|would|could)|"
                         r"years? ago|look back|documentary|museum|film|novel)\b")
_TAIL = re.compile(r"\s[-\u2013\u2014|]\s([^|]{2,60}?)$")


def _headline(article):
    """The headline in lower case, without the outlet's name at its end."""
    t = ' '.join(str((article or {}).get('title') or '').split())
    m = _TAIL.search(t)
    if m:
        t = t[:m.start()]
    return t.lower().replace('\u2019', "'").replace('\u2018', "'")


def _outlet(article):
    """One key for one outlet: "The Jerusalem Post" and "jpost.com" are the same paper."""
    o = outlet_of(article)
    o = re.sub(r"^www\.|^the |\.(?:com|net|org|co|news|tv)\b.*$| english$| news$| newspaper$", '', o)
    o = re.sub(r"[^a-z0-9]", '', re.sub(r"^the ", '', o))
    return {'jpost': 'jerusalempost', 'aljazeeraenglish': 'aljazeera', 'thenationalnews': 'national', 'arabnews': 'arab'}.get(o, o)


def _real(rx, title):
    """The first match that the words before it do not call a plan, a threat or a failed try."""
    for m in rx.finditer(title):
        if not _NOT_YET.search(title[:m.start()]):
            return m
    return None


def _speakers(title):
    out, seen = [], set()
    for side, name, plural, rx in _SPEAKS:
        m = rx.search(title) or (_NEUTRAL_FIRST.match(title) if side == 'neutral' and name.startswith('UKMTO') else None)
        if m and side not in seen:
            seen.add(side)
            out.append({'side': side, 'name': name, 'plural': plural, 'at': m.start()})
    return out


def read_title(title):
    """What one headline reports, or None.
    kind: mines_laid, ship_hit, all_clear, taken_back, denied."""
    t = title
    if not t or _OTHER_TALK.search(t):
        return None
    says = _speakers(t)
    out = {'says': says, 'by': None, 'weapon': ''}
    about_mines = ' mine' in ' ' + t or ' mining' in t or '\u0623\u0644\u063a\u0627\u0645' in t
    if about_mines and not _NOT_NAVAL.search(t):
        if _DENIES.search(t):
            who = [p for p in _PARTY if p[2].search(t[:_DENIES.search(t).start()])]
            return dict(out, kind='denied', by=who[-1][1] if who else None, side=who[-1][0] if who else None)
        if _TAKEN_BACK.search(t):
            if [s for s in says if s['side'] in ('houthi', 'iran', 'russia')]:      # the accused side speaks for itself
                return dict(out, kind='denied', by=says[0]['name'], side=says[0]['side'])
            return dict(out, kind='taken_back')
        if _ALL_GONE.search(t) and not _NOT_GONE.search(t):
            return dict(out, kind='all_clear')
    elif _DENIES.search(t) and re.search(r"\b%s\b" % _SHIP, t):
        who = [p for p in _PARTY if p[2].search(t[:_DENIES.search(t).start()])]
        return dict(out, kind='denied', by=who[-1][1] if who else None, side=who[-1][0] if who else None)
    if not _NOT_SHIP_HIT.search(t) and _WEAPON.search(t):
        for rx in _SHIP_HIT:
            m = _real(rx, t)
            if m:
                return dict(out, kind='ship_hit', weapon='mine' if re.search(r"\bmines?\b", m.group(0)) else '')
    if about_mines and not _NOT_NAVAL.search(t):
        sweep = _SWEEP.search(t)
        for rx in _LAID:
            m = _real(rx, t)
            if m and not (sweep and sweep.start() < m.end()):
                speaking = {s['side'] for s in says}
                before = [(p[2].search(t).start(), p[1], p[0]) for p in _PARTY if p[2].search(t) and p[0] not in speaking]
                if before:
                    out['by'] = min(before)[1]
                elif [s for s in says if s['side'] in ('houthi', 'iran', 'russia')]:
                    out['by'] = says[0]['name']
                return dict(out, kind='mines_laid')
    return None


def strait_of(title, places):
    """The strait that this headline names, or None. The longest name wins."""
    hits = [(len(w), s) for w, s in places.items() if w in title]
    return max(hits)[1] if hits else None


_PARTY_NAME = {'russia': 'Russia', 'ukraine': 'Ukraine'}
_KEEP = ('denied', 'all_clear', 'taken_back')
_OTHER_WEAPON = re.compile(r"\b(?:drones?|missiles?|usv|torpedo\w*|shelling|airstrikes?)\b")


def black_sea_reading(title, strait, got):
    """(strait, reading) for a headline about sea mines in the Black Sea or the Turkish Straits. Others come back
    as they are. A headline that also names a drone or a missile keeps the usual reading."""
    if strait not in (None, 'black_sea', 'bosporus') or not black_sea_mines.about(title):
        return strait, got
    strait = strait or 'black_sea'
    if got and (got['kind'] in _KEEP or got['kind'] == 'ship_hit' and _OTHER_WEAPON.search(title)):
        return strait, got
    r = black_sea_mines.read(title)
    kind = {'ship_hit': 'ship_hit', 'navy_hit': 'ship_hit', 'laid': 'mines_laid'}.get(r['kind']) if r else None
    if not kind:
        return strait, None
    says = _speakers(title)
    for side in r['says']:                            # "Ukraine: Russian jets drop sea mines"
        if side not in {s['side'] for s in says}:
            says.append({'side': side, 'name': _PARTY_NAME[side], 'plural': False, 'at': 0})
    if r['by']:                                       # the side that lays the mines is not the side that reports it
        says = [s for s in says if s['side'] != r['by'] or s['side'] in r['says']]
    return strait, {'says': says, 'by': _PARTY_NAME.get(r['by']), 'kind': kind,
                    'weapon': 'mine' if kind == 'ship_hit' else ''}


def places_from(location_map):
    out = {}
    for strait, words in (location_map or {}).items():
        for w in tuple(words) + _MORE_PLACES.get(strait, ()):
            if w not in _NOT_WATER:
                out[w.lower()] = strait
    return out


def _iso(dt):
    return dt.astimezone(timezone.utc).isoformat()


def _dt(value):
    try:
        d = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def collect(articles, location_map, parse_date=_dt, now=None):
    """Dated headlines from real outlets: {strait: [report, ...]}, oldest first."""
    now = now or datetime.now(timezone.utc)
    places = places_from(location_map)
    out = {}
    for a in articles or []:
        try:
            title = _headline(a)
            strait = strait_of(title, places)
            got = read_title(title) if strait else None
            strait, got = black_sea_reading(title, strait, got)          # v1.1.0
            if not strait or is_social(a):
                continue
            when = parse_date(a.get('publishedAt'))
            if when is None or when > now + timedelta(hours=6):
                continue
            outlet = _outlet(a)
            if not got or not outlet:
                continue
            got.update(when=when, outlet=outlet, title=' '.join(str(a.get('title')).split())[:200], url=a.get('url') or '',
                       source=outlet_of(a), south='southern red sea' in title)
            out.setdefault(strait, []).append(got)
        except Exception:
            continue
    for rows in out.values():
        rows.sort(key=lambda r: r['when'])
    return out


def _two_outlets(rows):
    """The newest moment at which two outlets had carried it inside the window, with those reports."""
    for i in range(len(rows) - 1, -1, -1):
        end = rows[i]['when']
        near = [r for r in rows[:i + 1] if end - r['when'] <= timedelta(hours=WINDOW_HOURS)]
        if len({r['outlet'] for r in near}) >= 2:
            return end, near
    return None, []


def _first_two(rows):
    """The moment at which a second outlet first carried it."""
    for i in range(len(rows)):
        end = rows[i]['when']
        near = [r for r in rows[:i + 1] if end - r['when'] <= timedelta(hours=WINDOW_HOURS)]
        if len({r['outlet'] for r in near}) >= 2:
            return end
    return None


def update(reports, state=None, now=None):
    """Join this scan's headlines with the stored state. Returns the new state:
    {strait: {kind: {last_report, first_report, says, denied_by, by, outlets, top, south, ended_at}}}"""
    now = now or datetime.now(timezone.utc)
    state = state if isinstance(state, dict) else {}
    new = {}
    for strait in set(state) | set(reports or {}):
        rows = (reports or {}).get(strait, [])
        for kind in ('mines_laid', 'ship_hit'):
            old = dict((state.get(strait) or {}).get(kind) or {})
            ended = _dt(old.get('ended_at'))
            last = _dt(old.get('last_report'))
            if kind == 'mines_laid':
                gone = [r for r in rows if r['kind'] in ('all_clear', 'taken_back') and (not ended or r['when'] > ended)]
                fresh_end = _first_two(gone)
                if fresh_end and (ended is None or fresh_end > ended):
                    ended = fresh_end
            if ended and last and last <= ended:
                old, last = {}, None
            mine = [r for r in rows if r['kind'] == kind and (not ended or r['when'] > ended)]
            at, near = _two_outlets(mine)
            rec = {}
            if at and (last is None or at >= last):
                says = {s['side']: {'name': s['name'], 'plural': s['plural']} for r in near for s in r['says']}
                says = dict(old.get('says') or {}, **says)
                rec = {
                    'last_report': _iso(at),
                    'first_report': old.get('first_report') or _iso(near[0]['when']),
                    'says': says,
                    'by': next((r['by'] for r in near if r['by']), old.get('by')),
                    'south': bool(old.get('south')) or any(r['south'] for r in near),
                    'weapon': next((r['weapon'] for r in near if r['weapon']), old.get('weapon') or ''),
                    'outlets': sorted({r['source'] for r in near})[:8],
                    'top': [{'title': r['title'], 'url': r['url'], 'source': r['source']} for r in reversed(near)][:3],
                }
            elif last:
                rec = old
            if rec:
                denied = [r['by'] for r in rows if r['kind'] == 'denied' and r.get('by')]
                rec['denied_by'] = denied[-1] if denied else old.get('denied_by')
                if now - _dt(rec['last_report']) > timedelta(days=WATCHED_DAYS):
                    rec = {}
            if ended and now - ended <= timedelta(days=WATCHED_DAYS):
                rec['ended_at'] = _iso(ended)
            if rec:
                new.setdefault(strait, {})[kind] = rec
    return new


def _the(name):
    return name[0].lower() + name[1:] if name.startswith('The ') else name


def _day(iso):
    d = _dt(iso)
    return '%s %d' % (d.strftime('%b'), d.day)


def claim_text(strait, kind, rec, level):
    """One claim in plain words: who says it, if a second side agrees, and the date."""
    place = NAMES.get(strait, strait.replace('_', ' '))
    if strait == 'bab_el_mandeb' and rec.get('south'):
        place = 'the southern Red Sea'
    says = list((rec.get('says') or {}).items())
    order = {'neutral': 0}
    says.sort(key=lambda kv: order.get(kv[0], 1))
    by = rec.get('by')
    if kind == 'mines_laid':
        act = '%s laid naval mines in %s' % (_the(by), place) if by else 'naval mines were laid in %s' % place
    else:
        act = 'a ship was hit%s in %s' % (' by a mine' if rec.get('weapon') == 'mine' else '', place)
    if says:
        side, who = says[0]
        verb = 'say' if who.get('plural') else 'says'
        if by and who['name'] == by:
            act = 'they laid naval mines in %s' % place if who.get('plural') else 'it laid naval mines in %s' % place
        out = '%s %s %s.' % (who['name'], verb, act)
        if len(says) > 1:
            second = says[1][1]
            out += ' %s %s the same.' % (second['name'], 'report' if second.get('plural') else 'reports')
        elif side != 'neutral':
            out += ' No second side has confirmed it.'
    else:
        out = 'News reports say that %s. The headlines do not name who confirmed it.' % act
    if rec.get('denied_by'):
        out += ' %s %s it.' % (rec['denied_by'], 'deny' if rec['denied_by'] == 'The Houthis' else 'denies')
    if level == 'monitored':
        out += ' There is no new report since %s.' % _day(rec['last_report'])
    return out


def levels(state, now=None):
    """{strait: {level, text, kind, last_report, outlets, top}} for the claims that still count."""
    now = now or datetime.now(timezone.utc)
    out = {}
    for strait, kinds in (state or {}).items():
        live = []
        for kind, rec in kinds.items():
            last = _dt(rec.get('last_report'))
            if not last:
                continue
            age = now - last
            level = 'contested' if age <= timedelta(days=CONTESTED_DAYS) else 'monitored' if age <= timedelta(days=WATCHED_DAYS) else None
            if level:
                live.append((RANK[level], kind == 'mines_laid', kind, rec, level))
        if not live:
            continue
        live.sort(key=lambda x: (x[0], x[1]), reverse=True)
        top = live[0]
        out[strait] = {
            'level': top[4],
            'text': ' '.join(claim_text(strait, k, r, lv) for _, _, k, r, lv in live),
            'kinds': [x[2] for x in live],
            'last_report': top[3]['last_report'],
            'outlets': top[3].get('outlets', []),
            'top': [t for x in live for t in x[3].get('top', [])][:4],
        }
    return out


def apply_levels(postures, claims, thresholds):
    """Raise a strait to its claim's level. Never lowers one. Never raises an error."""
    for strait, c in (claims or {}).items():
        try:
            p = postures.get(strait)
            if p is None:
                p = postures[strait] = {'chokepoint': strait, 'alert_level': 'open', 'signal_count': 0,
                                        'critical_signal_count': 0, 'score': 0.0, 'top_signals': []}
            p['strait_claim'] = {k: c[k] for k in ('level', 'text', 'kinds', 'last_report', 'outlets')}
            p.pop('note', None)
            have = {t.get('title') for t in p.get('top_signals') or []}
            p['top_signals'] = ([dict(t, actor='', base_weight=0, multiplier=1.0, final_weight=0) for t in c['top'] if t['title'] not in have]
                                + list(p.get('top_signals') or []))[:5]
            if RANK[c['level']] > RANK.get(p.get('alert_level', 'open'), 0):
                lv = c['level']
                p.update(alert_level=lv, alert_label=thresholds[lv]['label'], alert_icon=thresholds[lv]['icon'])
        except Exception:
            continue
    return postures


def read(articles, location_map, parse_date=_dt, load=None, save=None, now=None):
    """One call for the scan. load() returns (state, ok) and save(state) stores it. When the
    store cannot be read, nothing is written, so a short outage does not erase the record."""
    try:
        state, ok = load() if load else ({}, False)
    except Exception:
        state, ok = {}, False
    try:
        state = update(collect(articles, location_map, parse_date, now), state, now)
        if ok and save:
            save(state)
        return levels(state, now)
    except Exception as e:
        print('[Strait reports] skipped: %s' % str(e)[:120])
        return {}
