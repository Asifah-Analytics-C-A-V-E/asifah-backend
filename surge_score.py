"""
Asifah Analytics -- SURGE SCORECARD  (ME backend, all countries)
v1.0.1  (Dec 28 2026)  after the first live pass: a late copy of a report does not give an event a later day; the
        total of a long outbreak is no event; "not known" where the news of those days was not saved
v1.0.0  (Dec 28 2026)

THE QUESTION
  On December 26 2026 far more people than usual began to read about Cuba on
  Wikipedia. Two days later the United States struck Cuba. Was that a clue, or
  luck? One case cannot say. This file keeps score: every surge, and what
  happened in the seven days after it. It feeds the future newsletter. No page
  shows it.

WHAT IS SAVED
  1. SURGES. The flag's own rule (shock_watch.py: 2.5 times the usual English
     readers of one day, 1,000 or more). Saved once, at its first day: the
     article, how many times the usual, the day when Asifah could first see it
     (the counts come a day late), the level, and what the saved news already
     told by then: "act", "threat", "nothing", or "not saved". Jumps less than
     eight days apart are one surge.
  2. EVENTS, in EVERY watched country, surge or not. Two outlets report one
     event: an attack, a coup, a leader's fall, a disaster with many deaths, a
     big protest, a closed airport, port, strait or border. "other" is a grave
     story on three outlets that fits no kind: room for the unexpected.
  3. LEVEL RISES to L4 or L5. A rise counts when the daily record calls it news,
     or when a new scoring rule went live near it but an event on two outlets
     stands behind it. A rise from a rule alone is kept and not counted.
  4. DAYS: which countries were read on each day. Without that, a quiet week and
     a week that nobody read look the same.

HOW THE SCORE STAYS HONEST
  * An event on the day of the surge, or before it, is never "what followed".
    The readers may have reacted to it.
  * A surge after which nothing happened is saved too. So is a rise to L4 or L5
    that no surge came before (a miss).
  * THE BASE RATE: how often the same kind of event follows an ordinary week in
    the same country. In a war it follows every week, so there a surge that is
    "right" says nothing. The score is only as good as its distance from this.
  * How many times the usual is saved, to test if a bigger surge is a better clue.
  * What was filled in from older data is marked "backfilled". It is left out of
    the base rate. A surge is left out of the score when the news of its days was
    not saved, because then "nothing followed" may only mean that nobody looked.
  * The totals say "too early" until there are 30 finished surges and 8 weeks.

LIMITS
  Headlines only, in English, Spanish, French, Portuguese and, for attacks,
  Arabic. The date of an event is the date of its first saved report, so it can
  be a day late. A country without a page here (Gaza) is not scored.

STORAGE, as the daily country record (gpi_countries.py)
  shock:score:month:<YYYY-MM>   one JSON record a month, no expiry
  If the saved record cannot be read first, nothing is written.

COST
  $0. No AI call, no news search, no scan, no level change. Once a day it reads
  what the trackers saved, in the same pass as the silent press check.

ROUTE
  /api/shock-watch/scorecard?months=3
"""

import json
import re
from datetime import datetime, timedelta, timezone

__version__ = '1.0.1'
RECORD_VERSION = 1
RULES = 2                             # raise it when kind_of() changes: saved events that no longer pass are taken out
MONTH_KEY = 'shock:score:month:%s'
START = '2026-12'                     # the first month with a record
FOLLOW_DAYS = 7
SAME_SURGE_DAYS = 7                   # a jump this soon after the last one belongs to the same surge
BEFORE_DAYS = 2                       # as shock_voice.py: people read on the day of an event, or soon after it
SAME_EVENT_DAYS = 2
KNOWN_DAYS = 5                        # a condemnation this soon after an event is about that event
BIG_LEVEL = 4
LOOK_BACK = 3
ENOUGH_SURGES, ENOUGH_DAYS = 30, 56
BANDS = ((2.5, 4), (4, 8), (8, None))
NAMED = ('coup', 'leader', 'attack', 'disaster', 'closure', 'protest')


# ── small helpers ───────────────────────────────────────────────────────
def _d(iso):
    return datetime.strptime(iso[:10], '%Y-%m-%d').date()


def _plus(iso, n):
    return (_d(iso) + timedelta(days=n)).isoformat()


def _gap(a, b):
    """Days from a to b."""
    return (_d(b) - _d(a)).days


def _record_id(c):
    import shock_watch
    return shock_watch._RECORD_ID.get(c, c)


# ── events in the headlines ─────────────────────────────────────────────
_LEADER = (r"(?:president|prime minister|premier|\bpm\b|supreme leader|chancellor|king|emir|sultan|junta (?:chief|leader)|presidente|primer ministro|primeiro.ministro|"
           r"président|premier ministre|government|gobierno|governo|gouvernement)")
_GONE = (r"(?:resigns?|resigned|steps? down|stepped down|quits?|ousted|toppled|overthrown|deposed|removed from office|impeached|assassinated|killed|dies|died|dead|flees|fled|"
         r"collapses?|collapsed|falls|fell|renuncia|renunció|dimite|dimitió|destituido|derrocado|asesinado|démissionne|destitué|renversé|assassiné|destituído|deposto|assassinado)")
_KIND = (
    ('coup', re.compile(r"(?i)\b(?:(?:military |attempted |army )?coup(?: d.[eé]tat| attempt)?|golpe (?:de estado|militar)|coup d.[ée]tat|"
                        r"(?:army|military|soldiers|junta|ejército|armée) (?:seizes?|seized|takes?|took) (?:power|control of the (?:country|capital|government))|"
                        r"(?:declares?|declared|imposes?|imposed) martial law)\b")),
    ('leader', re.compile(r"(?i)\b%s\b(?:'s)?(?:[\s,]+[\w.\u00c0-\u017f'-]+){0,4}?[\s,]+(?:has |have |is |was |been |ha |sido |a été )*%s\b" % (_LEADER, _GONE))),
)
_DISASTER = re.compile(r"(?i)\b(earthquake|quake|terremoto|sismo|séisme|flood|inundaci|inondation|landslide|mudslide|cyclone|hurricane|typhoon|tornado|tsunami|volcan|wildfire|"
                       r"explosion|explosión|blast|fire|incendi|collapse|derrumbe|dam |crash|capsiz|shipwreck|sinks|sank|sinking|derail|stampede)")
_OUTBREAK = re.compile(r"(?i)\b(?:declares?|declared|confirms?|confirmed)\b.{0,40}\b(?:outbreak|epidemic|public health emergency)\b")
_DEAD = re.compile(r"(?i)\b(?:kill\w*|dead|deaths?|dies?|died|death toll|muert\w+|morts?|mort[oa]s?|victims|fatalities)\b")
_MANY = re.compile(r"(?i)\b(?:dozens|scores|hundreds|thousands|decenas|cientos|dizaines|centaines|dezenas|centenas)\b")
MANY_DEAD = 10
_CLOSE = r"(?:clos(?:e|es|ed|ure)|shut(?:s|down)?|suspend\w*|halt(?:s|ed)?|block(?:s|ed|ade[ds]?|ades)?|ground(?:s|ed)|cierr\w+|cerrad\w+|suspende\w*|bloque\w+|ferm\w+|suspend\w+|fecha\w*|fechad\w+)"
_GATE = r"(airport|airspace|flights?|seaport|ports?|strait|canal|borders?|border crossing|aeropuerto|espacio aéreo|frontera|aéroport|frontière|aeroporto|fronteira)"
_CLOSURE = re.compile(r"(?i)\b%s\b[^.;|]{0,45}\b%s\b|\b%s\b[^.;|]{0,45}\b%s\b" % (_GATE, _CLOSE, _CLOSE, _GATE))
_OPEN_AGAIN = re.compile(r"(?i)\b(?:re-?open\w*|resum\w*|lift(?:s|ed|ing)?|reabr\w+|reanud\w+|rouvr\w*|eas(?:e|es|ed|ing)|unblock\w*|convinc\w+|creep\w*|blood|closer?|close to|closed-door|port services)\b")
_PROTEST = re.compile(r"(?i)\b(?:protest(?:s|ers|as|os|ations?)?|demonstrat\w+|manifestacion\w*|manifestations?|manifestaç\w+|riot(?:s|ers|ing)?|uprising|unrest|disturbios|émeutes)\b")
_BIG_CROWD = re.compile(r"(?i)\b(?:thousands|hundreds of thousands|millions?|mass|massive|nationwide|anti-government|violent|turn(?:s|ed)? (?:violent|deadly)|deadly|kill\w*|dead|clash\w*|storm(?:s|ed)?|curfew|"
                        r"state of emergency|erupt\w*|paraly[sz]\w*|arrested|hurt|injured|miles|masiv\w+|milliers|massives?|milhares)\b")
_UNSURE = re.compile(r"(?i)\b(?:fears?|risks? of|plot(?:s|ted)?|alleged|rumou?rs?|could|would|might|may|if|why|how|what|unless|den(?:y|ies|ied)|did not|not conduct|foil\w*|thwart\w*|averted|anniversary|"
                     r"years? (?:ago|after|since|on)|calls? (?:for|on)|urges?|demands?|threat\w*|warn\w*|vows?|plans? to|to avoid|must|illegitimate|allegations?|history|film|review|opinion|blogs?|trial|sentenc\w+|jailed|court|recall\w*|"
                     r"drills?|exercises?|former|ex-|opposition|candidate|match|cup|league|shares?|stocks?|market cap)\b")
_REACTION = re.compile(r"(?i)\b(?:condemn\w*|denounc\w*|deplor\w*|assails?|slams?|rebuk\w*|mourn\w*|celebrat\w*|cheers?|stocks|oil prices|aplaud\w*|respald\w*|funerals?|offers? condolences|condolences|reacts?|claims? (?:responsibility|attacks?|drone|\w+day)|commends?|tras el ataque|"
                       r"reserves? right|sharp rebuke|condena\w*|repudia\w*|condamn\w*|dénonc\w*|lament\w*|what we know|fallout|latest news|need to know|this month|says? it did|convinc\w+)\b|تدين|يدين|تخاطب|شكوى")
# Attacks that confirmed_act.is_act does not know, because it looks for the attack that holds a level: a strike that names only
# its target ("Israel strikes south of Beirut", "U.S. strikes Havana"), and the same in Spanish, Portuguese and French.
_MAYBE = re.compile(r"(?i)\b(?:could|would|might|may|if|unless|fears?|risks?|riesgo|risque|possible|posible|possível|eventual|potential|scenarios?|rumou?rs?|rumores|threat\w*|amenaz\w*|ameaç\w*|menac\w*|"
                    r"warn\w*|advert\w*|plans? to|consider\w*|weigh\w*|prepar\w*|foil\w*|thwart\w*|averted|stop|halt|end|against a|den(?:y|ies|ied)|niega\w*|did not|not conduct\w*|no strikes?|not israeli|accus\w*|acus\w*|"
                    r"evit\w*|descart\w*|rechaz\w*|reject\w*|calls? (?:for|on)|urges?|vows?|likely|years? (?:ago|after|on)|anniversary|this month|new round of retaliatory)\b")
_DENIED = re.compile(r"(?i)\b(?:den(?:y|ies|ied)|did not|not conduct\w*|no strikes?|not israeli|accus\w*|acus\w*)\b")
_HIT_ABROAD = r"\b(?:ataques?|ataca(?:n|ron|ram|m)?|atac[oó]u?|bombarde\w+|bombarda\w*|frappe\w*|attaque\w*)\b[^;:]{0,60}?(?<!\w)(?:a|al|contra|en|em|no|na|sur|à|au|contre)\s+(?:l[ae]s?\s+)?(?:%s)(?!\w)"
_HIT_GROUP = re.compile(r"(?i)\b(?:struck|strikes?|air ?strikes?|kill(?:s|ed)|bombs|bombed)\b.{0,40}?(?<!\w)(?:hezbollah|hizballah|hamas|isis|islamic state|houthis?|al-?shabaab|al-?qaeda|taliban|militants?|rebels?|commanders?)(?!\w)")
# Two headlines on one day that name the same attacker tell of one attack, also in two languages.
_ATTACKER = {'us': r"(?-i:US|EUA|EE\.? ?UU\.?|EEUU)|u\.s\.|united states|american|estados unidos|estadounidens\w+|états-unis|américain\w*", 'israel': r"israel\w*|idf|israël\w*", 'russia': r"russia\w*|rusia|russie|russes?",
             'ukraine': r"ukrain\w+|ucrania\w*", 'iran': r"iran\w*|irgc|irán", 'saudi': r"saudi\w*", 'houthi': r"houthis?|hutíes", 'hizballah': r"hezbollah|hizballah", 'rwanda': r"rwanda\w*|m23|frn",
             'turkey': r"turkey|turkish|türkiye", 'pakistan': r"pakistan\w*", 'india': r"indian?", 'islamic state': r"islamic state|isis|isil|daesh|état islamique|estado islámico", 'al-qaeda': r"jnim|al-?qaeda",
             'al-shabaab': r"al-?shabaab", 'boko haram': r"boko haram|iswap", 'china': r"chin(?:a|ese)", 'rsf': r"rsf|fsr"}
_ATTACKER = {k: re.compile(r'(?i)(?<!\w)(?:%s)(?!\w)' % x) for k, x in _ATTACKER.items()}
_FEED = re.compile(r"(?i)^(?:gdelt|google ?news|rss|site:)")


def _outlet(a):
    import confirmed_act as ca
    name = ca._publisher(a)
    if name and _FEED.search(name):
        m = re.match(r"https?://(?:www\.)?([^/:?#]+)", str(a.get('url') or a.get('link') or ''))
        name = m.group(1).lower() if m and 'news.google.' not in m.group(1) else ''
    return name


def _here(title, rid):
    """True when the headline places the event in this country."""
    import confirmed_act as ca
    import gpi_countries as g
    if rid not in ca._P:
        return g.names_country(rid, title)
    if rid + ' near' not in ca._RX:
        ca._RX[rid + ' near'] = re.compile(r"(?i)\b(?:south|north|east|west|outskirts|suburbs?|center|centre|outside)(?: of)? (?:%s)(?!\w)" % '|'.join(ca._P[rid][i] for i in (2, 3)))
    return ca.inside(title, rid) or bool(ca._RX[rid + ' near'].search(title))


def _attacked(t, rid):
    """True when the headline reports an attack in this country that happened."""
    import confirmed_act as ca
    from shock_voice import _NO_ATTACK
    if _DENIED.search(t):
        return False
    if ca.is_act(t):
        return True
    if _MAYBE.search(t) or rid not in ca._P or _NO_ATTACK.search(t.lower()) or ca._NOT_ACT.search(re.sub(r"(?i)\b(?:what|why|how|analysis|explained|explainer)\b.*$", ' ', t)) or (ca._TOTAL.search(t) and not ca._RECORD.search(t)):
        return False
    if rid + ' abroad' not in ca._RX:
        ca._RX[rid + ' abroad'] = re.compile('(?i)' + _HIT_ABROAD % '|'.join(ca._P[rid][i] for i in (0, 2, 3)))
    return bool(ca._rx(rid)['target'].search(t) or ca._RX[rid + ' abroad'].search(t) or _HIT_GROUP.search(t))


def kind_of(title, rid):
    """(kind, what it touched) of the event that one headline reports, or None."""
    import confirmed_act as ca
    t = ca._fold(title)
    if not _here(t, rid):
        return None
    sure = not _UNSURE.search(t)
    for kind, rx in _KIND:
        if sure and rx.search(t):
            return kind, ''
    if _attacked(t, rid):
        return 'attack', ''
    if not sure:
        return None
    m = _DISASTER.search(t)
    if m and _DEAD.search(t) and (_MANY.search(t) or max(ca._numbers(t) or [0]) >= MANY_DEAD) and not ca._TOTAL.search(t):
        return 'disaster', m.group(1).lower()[:5]
    if _OUTBREAK.search(t):
        return 'disaster', 'outbre'
    m = _CLOSURE.search(t)
    if m and not _OPEN_AGAIN.search(t):
        gate = (m.group(1) or m.group(2)).lower()
        return 'closure', 'air' if re.match(r'a[eé]?[ir]|flight|espacio', gate) else gate.rstrip('s')[:6]
    if _PROTEST.search(t) and _BIG_CROWD.search(t):
        return 'protest', ''
    return None


def _marks(title, rid):
    """What ties two headlines on one attack together (confirmed_act._event, also for a country that it does not list)."""
    import confirmed_act as ca
    if rid in ca._P:
        return ca._event(title, rid)
    t = ca._fold(re.sub(r'(?i)\b%s\w*' % re.escape(rid.replace('_', ' ')), ' ', title))
    return {'n': ca._numbers(t), 'towns': set(), 'kinds': {k for k, r in ca._KIND_RX if r.search(t)},
            'words': {ca._plain(w)[:7] for w in re.findall(r"(?<!\w)[A-Z\u00c0-\u00de][\w'-]{3,}", t) if ca._plain(w) not in ca._PLAINSET},
            'stems': {w[:5] for w in (ca._plain(x) for x in re.findall(r"[^\W\d_]{4,}", t)) if w not in ca._SMALL}}


def _one_attack(a, b):
    """True when two headlines tell of the same attack."""
    import confirmed_act as ca
    if ca._same(a['marks'], b['marks']):
        return True
    if a['late'] and b['late']:
        return a['marks']['kinds'] == b['marks']['kinds']
    return b['when'] - a['when'] <= timedelta(days=1) and bool(a['by'] & b['by'])


def _alike(a, b, rid):
    """True when two saved events tell of one attack: any headline of one against any headline of the other."""
    import confirmed_act as ca
    first, second = ([_marks(t, rid) for t in [e['title']] + list(e.get('more') or ())] for e in (a, b))
    return any(ca._same(x, y) for x in first for y in second)


def find_events(articles, rid, now):
    """Every event that two outlets report in this country: [{day, kind, title, outlet, outlets, link}], oldest first.

    articles: the rows of gpi_countries._articles, or {title, outlet, link, date}. At most one of a kind for a day."""
    import confirmed_act as ca
    import evidence_rules as er
    import gpi_countries as g
    from shock_voice import is_state
    rows, seen = [], set()
    for a in articles or ():
        node = a.get('node') or dict(a, url=a.get('link'))
        when = a['when'] if 'when' in a else g._published(a.get('date'))
        if when is None or when > now + timedelta(hours=1) or now - when > timedelta(days=FOLLOW_DAYS + 3):
            continue
        if ca._SOCIAL.search(' '.join(str(node.get(k) or '') for k in ('source_type', 'feed_type', 'platform', 'kind', 'source') if isinstance(node.get(k), str))) or \
                ca._SOCIAL.search(str(node.get('url') or node.get('link') or '')[:60]):
            continue
        outlet = _outlet(node)
        if not outlet or ca._SOCIAL.search(outlet) or outlet.startswith('@') or is_state(outlet):
            continue
        title = ca._fold(er.headline_of(node))
        key = (ca._brand(outlet), title.lower())
        if key in seen:
            continue
        seen.add(key)
        k = kind_of(title, rid)
        if k:
            rows.append({'kind': k[0], 'thing': k[1], 'title': title, 'brand': key[0], 'outlet': outlet, 'when': when,
                         'link': str(node.get('url') or node.get('link') or ''), 'late': bool(_REACTION.search(title)),
                         'marks': _marks(title, rid) if k[0] == 'attack' else None,
                         'by': {n for n, rx in _ATTACKER.items() if n != rid and rx.search(title)}})
    rows.sort(key=lambda r: (r['when'], r['title']))
    out, used = [], set()
    for first in (False, True):                    # reports of the event itself, then events that only reactions tell of
        for i, r in enumerate(rows):
            if i in used or r['late'] != first:
                continue
            group = [i]
            for j, q in enumerate(rows):
                if j == i or j in used or q['kind'] != r['kind'] or q['thing'] != r['thing']:
                    continue
                if not timedelta(0) <= q['when'] - r['when'] <= timedelta(days=SAME_EVENT_DAYS):
                    continue
                if r['marks'] is None or _one_attack(r, q):
                    group.append(j)
            brands = {rows[j]['brand'] for j in group}
            if len(brands) < 2:
                continue
            day = r['when'].astimezone(timezone.utc).date().isoformat()
            if first and any(e['kind'] == r['kind'] and 0 <= _gap(e['day'], day) <= KNOWN_DAYS for e in out):
                continue
            used.update(group)
            e = {'day': day, 'kind': r['kind'], 'title': r['title'][:170], 'outlet': r['outlet'][:50], 'outlets': len(brands), 'rules': RULES}
            more = [rows[j]['title'][:170] for j in group[1:] if rows[j]['brand'] != r['brand']][:2]
            if more and r['marks'] is not None:
                e['more'] = more                       # so that a late copy of any of them is known again
            if r['link'].startswith('http') and len(r['link']) <= 900:
                e['link'] = r['link']
            if first:
                e['from_reactions'] = True
            old = next((x for x in out if x['day'] == day and x['kind'] == e['kind']), None)
            if old is None:
                out.append(e)
            elif e['outlets'] > old['outlets']:
                old.clear()
                old.update(e)
    return sorted(out, key=lambda e: (e['day'], e['kind']))


# ── surges ──────────────────────────────────────────────────────────────
def surges_of(articles):
    """The surges in one country's reader counts: jump days of its English articles, grouped. Oldest first."""
    best = {}
    for a in articles or ():
        if not str(a.get('project', '')).startswith('en.'):
            continue
        for j in a.get('jumps') or ():
            if j['day'] not in best or j['ratio'] > best[j['day']]['ratio']:
                best[j['day']] = dict(j, article=a.get('title'))
    out = []
    for day in sorted(best):
        j = best[day]
        if out and _gap(out[-1]['last_day'], day) <= SAME_SURGE_DAYS:
            _extend(out[-1], j)
        else:
            out.append({'first_day': day, 'last_day': day, 'article': j['article'], 'first_times': j['ratio'], 'times': j['ratio'],
                        'peak_day': day, 'readers': j['readers'], 'usual': j['usual'], 'jump_days': {day: j['ratio']}})
    return out


def _extend(s, j):
    s['last_day'] = max(s['last_day'], j['day'])
    s['jump_days'][j['day']] = j['ratio']
    if j['ratio'] > s['times']:
        s.update(times=j['ratio'], peak_day=j['day'], readers=j['readers'], usual=j['usual'], peak_article=j['article'])


def told(rows, events, first_day):
    """What the saved news told by the first day: 'act', 'threat', 'nothing', or 'not saved'."""
    from shock_voice import _heard
    start = _plus(first_day, -BEFORE_DAYS)
    if any(start <= e['day'] <= first_day and e['kind'] != 'level' for e in events):
        return 'act'
    then = [r for r in rows if start <= str(r['date'])[:10] <= first_day]
    if not then:
        return 'not saved'
    return 'threat' if len(_heard(then)) >= 2 else 'nothing'


def followed(surge, events, today, seen_from=None):
    """What came in the seven days after the first day. Same-day events are kept apart: the readers may have reacted to them.
    seen_from: the first day whose news was read. An empty week before it is "not known"."""
    first = surge['first_day']
    mine = [e for e in events if e['kind'] != 'level' or e.get('counted')]
    after = [e for e in mine if 0 < _gap(first, e['day']) <= FOLLOW_DAYS]
    view = lambda e: dict({k: e[k] for k in ('kind', 'day', 'title', 'outlet', 'link', 'outlets', 'from', 'to') if k in e}, days_after=_gap(first, e['day']))
    named = [e for e in after if e['kind'] in NAMED]
    out = {'finished': _gap(first, today) > FOLLOW_DAYS,
           'event': view(min(named, key=lambda e: (e['day'], -e['outlets']))) if named else None,
           'other': next((view(e) for e in after if e['kind'] == 'other'), None),
           'level': next((view(e) for e in after if e['kind'] == 'level'), None),
           'same_day': sorted({e['kind'] for e in mine if e['day'] == first})}
    hit = [k for k in ('event', 'level', 'other') if out[k]]
    blind = seen_from is not None and _plus(first, 1) < seen_from
    out['result'] = hit[0] if hit else 'not known' if blind else 'nothing followed' if out['finished'] else 'still open'
    return out


# ── level rises ─────────────────────────────────────────────────────────
def level_rises(days, events):
    """{country: [rise]}: every rise to L4 or L5 between two daily records that were saved on the day itself."""
    import gpi_countries as g
    out = {}
    for d in sorted(days):
        a, b = days.get(_plus(d, -1)), days[d]
        if not a or a.get('recovered') or b.get('recovered'):
            continue
        for m in g.compare(a, b)['moves']:
            lv = m.get('level') or {}
            if not (lv.get('to', 0) >= BIG_LEVEL and lv['to'] > lv.get('from', 0)):
                continue
            c, cause = m['country'], lv.get('cause')
            backed = any(e['kind'] in NAMED and abs(_gap(e['day'], d)) <= 1 for e in events.get(c, ()))
            e = {'day': d, 'kind': 'level', 'from': lv['from'], 'to': lv['to'], 'cause': cause,
                 'counted': cause == 'news' or (cause == 'unclear' and backed)}
            h = m.get('headline') or {}
            e.update({k: h[k] for k in ('title', 'outlet') if h.get(k)})
            out.setdefault(c, []).append(e)
    return out


# ── the book: the monthly records ───────────────────────────────────────
class Book:
    """The records of this month and the one before it. Nothing is written when one of them could not be read."""

    def __init__(self, now=None, cmd=None):
        import gpi_countries as g
        self.now, self.cmd = now or datetime.now(timezone.utc), cmd or g._cmd
        self.today = self.now.date().isoformat()
        this = self.today[:7]
        self.months = [m for m in (_plus(this + '-01', -1)[:7], this) if m >= START]
        self.ok, self.rec, self.was = True, {}, {}
        for m in self.months:
            ok, raw = self.cmd(['GET', MONTH_KEY % m])
            rec = g._unwrap(raw) if raw else {}
            if not ok or not isinstance(rec, dict):
                print('[Surge Score] could not read %s first -- nothing written' % m)
                self.ok = False
                return
            self.was[m] = json.dumps(rec, sort_keys=True)
            for box in ('surges', 'events', 'days'):
                rec.setdefault(box, {})
            self.rec[m] = rec
            for rid in list(rec['events']):            # an event that a newer rule bars
                rec['events'][rid] = [e for e in rec['events'][rid] if e['kind'] not in NAMED or e.get('rules', 1) >= RULES
                                      or ((kind_of(e['title'], rid) or ('',))[0] == e['kind'] and (e.get('from_reactions') or not _REACTION.search(e['title'])))]
                if not rec['events'][rid]:
                    del rec['events'][rid]
        self.found, self.read = {}, set()

    def day_is_due(self):
        return self.ok and self.today not in self.rec[self.today[:7]]['days']

    def first_run(self):
        return not any(r['days'] for r in self.rec.values())

    def month(self, day):
        return self.rec.get(day[:7])

    def events(self, rid):
        return [e for m in self.months for e in self.rec[m]['events'].get(rid, ())]

    def collect(self, rid, articles):
        """One country's saved articles, handed over by the daily pass (shock_watch.press_trial)."""
        self.read.add(rid)
        found = find_events(articles, rid, self.now)
        if found:
            self.found[rid] = found

    def _add(self, rid, e, backfilled):
        box = self.month(e['day'])
        if box is None:
            return
        mine = [x for x in self.events(rid) if x['kind'] == e['kind']]
        if e['kind'] == 'attack':
            known = next((x for x in mine if abs(_gap(x['day'], e['day'])) <= SAME_EVENT_DAYS + 1 and _alike(x, e, rid)), None)
            if known and e['day'] < known['day'] and e['day'][:7] == known['day'][:7]:       # the saved day came from a late copy
                known.update({k: e[k] for k in ('day', 'title', 'outlet', 'link', 'more') if k in e})
                twins = [x for x in mine if x is not known and x['day'] == e['day']]
                box['events'][rid] = [x for x in box['events'][rid] if not any(x is t for t in twins)]
        else:
            known = next((x for x in mine if abs(_gap(x['day'], e['day'])) <= 3), None)
        known = known or next((x for x in mine if x['day'] == e['day']), None)
        if known:
            known['outlets'] = max(known.get('outlets', 0), e.get('outlets', 0))
            return
        if e.get('from_reactions') and any(0 <= _gap(x['day'], e['day']) <= KNOWN_DAYS for x in mine):
            return
        box['events'].setdefault(rid, []).append(dict(e, **({'backfilled': True} if backfilled else {})))

    def close_day(self, flagged, days):
        """After the daily pass: the events, the unexpected, the level rises, and who was read."""
        import gpi_countries as g
        first = self.first_run()
        for rid, found in self.found.items():
            for e in found:
                self._add(rid, e, first and e['day'] < self.today)
        for rid, hit in (flagged or {}).items():
            if rid in self.read and not any(e['kind'] in NAMED and _gap(e['day'], self.today) <= 2 for e in self.events(rid)):
                self._add(rid, {'day': self.today, 'kind': 'other', 'title': hit['title'], 'outlets': hit['outlets']}, False)
        for rid, rises in level_rises(days, {c: self.events(c) for c in g.COUNTRIES}).items():
            for e in rises:
                old = next((x for x in self.events(rid) if x['kind'] == 'level' and x['day'] == e['day']), None)
                if old:
                    old['counted'] = old.get('counted') or e['counted']
                elif self.month(e['day']) is not None:
                    self.month(e['day'])['events'].setdefault(rid, []).append(dict(e, **({'backfilled': True} if first and e['day'] < self.today else {})))
        self.rec[self.today[:7]]['days'][self.today] = {'read': len(self.read), 'missing': sorted(set(g.COUNTRIES) - self.read)}

    def add_surges(self, countries, reports_of, days):
        """The surges of this read, and what came before and after the open ones. reports_of(country, surge) -> (saved reports, events in them)."""
        import gpi_countries as g
        new = []
        for c, r in (countries or {}).items():
            for s in surges_of(r.get('articles')):
                rid = _record_id(c)
                old = next((x for m in self.months for x in self.rec[m]['surges'].values()
                            if x['country'] == c and -SAME_SURGE_DAYS <= _gap(x['last_day'], s['first_day']) and _gap(s['last_day'], x['first_day']) <= 0), None)
                if old:
                    for day, ratio in s['jump_days'].items():
                        if day not in old['jump_days']:
                            _extend(old, {'day': day, 'ratio': ratio, 'article': s.get('peak_article') or s['article'],
                                          'readers': s['readers'], 'usual': s['usual']})
                    continue
                box = self.month(s['first_day'])
                if box is None or _gap(s['first_day'], self.today) > 3 * FOLLOW_DAYS:
                    continue
                line = ((days.get(s['first_day']) or {}).get('countries') or {}).get(rid) or {}
                s = dict(s, country=c, record=rid, scored=rid in g.COUNTRIES, seen_day=self.today, told_before='not saved')
                if 'level' in line and not (days.get(s['first_day']) or {}).get('recovered'):
                    s['level'] = line['level']
                if _gap(s['first_day'], self.today) > 2:            # the counts are one day late: older ones were not seen in time
                    s['backfilled'] = True
                box['surges']['%s:%s' % (c, s['first_day'])] = s
                new.append(c)
        live = [d for m in self.months for d in self.rec[m]['days']]
        seen_from = _plus(min(live), -LOOK_BACK) if live else self.today
        rank = ('not saved', 'nothing', 'threat', 'act')
        for m in self.months:
            for s in self.rec[m]['surges'].values():
                if not s['scored']:
                    continue
                if not (s.get('followed') or {}).get('finished'):     # an open week: the saved news may know more than on the first day
                    rows, events = reports_of(s['country'], s)
                    for e in events:
                        self._add(s['record'], e, e['day'] < seen_from)
                    s['told_before'] = max(s['told_before'], told(rows, self.events(s['record']), s['first_day']), key=rank.index)
                    heads = [x for x in rows if str(x['date'])[:10] <= s['first_day']][-3:]
                    if heads and not s.get('reports'):
                        s['reports'] = [{k: x[k] for k in ('title', 'outlet', 'date') if x.get(k)} for x in heads]
                s['followed'] = followed(s, self.events(s['record']), self.today, seen_from)
        return new

    def save(self):
        if not self.ok:
            return False
        done = True
        for m, rec in self.rec.items():
            rec.update(v=RECORD_VERSION, month=m)
            if json.dumps(rec, sort_keys=True) == self.was[m] or not (rec['surges'] or rec['events'] or rec['days']):
                continue
            payload = json.dumps(rec, ensure_ascii=False, separators=(',', ':'))
            ok, _ = self.cmd(['SET', MONTH_KEY % m, payload])
            done = done and bool(ok)
            print('[Surge Score] %s %s: %d surges, %d events in %d countries, %d days, %d KB'
                  % ('SAVED' if ok else 'FAILED', m, len(rec['surges']), sum(len(v) for v in rec['events'].values()), len(rec['events']),
                     len(rec['days']), len(payload) // 1024))
        return done


def run(countries, rget, flagged=None, book=None, read_day=None, closing=False):
    """Called by shock_watch.py after each read of the reader counts. closing: the daily pass has just run."""
    import gpi_countries as g
    import shock_voice as v
    book = book or Book()
    if not book.ok:
        return None
    dates = [_plus(book.today, -i) for i in range(3 * FOLLOW_DAYS + 2)]
    days = (read_day or (lambda ds: g.read_days(ds, cmd=book.cmd)))(dates)
    if closing:
        book.close_day(flagged, days)

    def reports_of(c, s):
        rid = _record_id(c)
        meta = g.COUNTRIES.get(rid)
        if not meta:
            return [], []
        payload = rget('rhetoric:%s:latest' % rid if meta['tracker'] else g.CARD_KEYS[meta['region']] % rid) or {}
        item = {'country': c, 'article': s['article'], 'first_day': s['first_day'], 'last_day': s['last_day']}
        rows = v.reports(item, payload, list(days.values()), (rget(v.REPORTS_KEY % c) or {}).get('rows') or ())
        return rows, find_events(g._articles(payload) + rows, rid, book.now)       # the tracker forgets the first reports; the saved ones stay
    book.add_surges(countries, reports_of, days)
    book.save()
    return book


# ── the score: worked out when it is read, never saved ──────────────────
def _share(part, whole):
    return round(100.0 * part / whole) if whole else None


def totals(months, today):
    """The score from the monthly records."""
    surges = [s for m in months for s in (m.get('surges') or {}).values()]
    events, live = {}, {}
    for m in months:
        for rid, es in (m.get('events') or {}).items():
            events.setdefault(rid, []).extend(es)
        for d, x in (m.get('days') or {}).items():
            live[d] = set(x.get('missing') or ())
    mine = {}
    for s in surges:
        mine.setdefault(s['record'], []).append(s)

    def base(rid):
        """(ordinary days, those with an event in the next seven days, those with a counted rise to L4 or L5)."""
        all_e = events.get(rid, ())
        named, rises = [e for e in all_e if e['kind'] in NAMED], [e for e in all_e if e['kind'] == 'level' and e.get('counted')]
        n = hit = big = 0
        for d, missing in live.items():
            window = [_plus(d, i) for i in range(1, FOLLOW_DAYS + 1)]
            if rid in missing or not all(w in live and rid not in live[w] for w in window):
                continue
            if any(s['first_day'] <= d and _gap(s['last_day'], d) <= FOLLOW_DAYS for s in mine.get(rid, ())):
                continue                                   # a surge, or the week after one: not an ordinary day
            n += 1
            hit += any(e['day'] in window for e in named)
            big += any(e['day'] in window for e in rises)
        return n, hit, big
    bases = {rid: base(rid) for rid in {s['record'] for s in surges if s.get('scored')}}
    done = [s for s in surges if s.get('scored') and (s.get('followed') or {}).get('finished')]
    seen = set(live) | ({_plus(min(live), -i) for i in range(1, LOOK_BACK + 1)} if live else set())     # the first pass also saw the days just before it
    watched = [s for s in done if s['told_before'] != 'not saved' and all(_plus(s['first_day'], i) in seen for i in range(1, FOLLOW_DAYS + 1))]
    fresh = [s for s in watched if s['told_before'] != 'act']

    def score(group):
        rates = [bases[s['record']] for s in group if bases[s['record']][0]]
        return {'surges': len(group),
                'event_followed': sum(1 for s in group if s['followed'].get('event')),
                'event_followed_pct': _share(sum(1 for s in group if s['followed'].get('event')), len(group)),
                'base_rate_pct': round(100.0 * sum(b[1] / float(b[0]) for b in rates) / len(rates)) if rates else None,
                'level_rise_followed': sum(1 for s in group if s['followed'].get('level')),
                'level_rise_base_rate_pct': round(100.0 * sum(b[2] / float(b[0]) for b in rates) / len(rates)) if rates else None,
                'only_other_followed': sum(1 for s in group if s['followed'].get('other') and not s['followed'].get('event'))}
    big = {'surge before': [], 'surge the same day or after': [], 'no surge': []}
    for rid, es in events.items():
        for e in es:
            if e['kind'] != 'level' or not e.get('counted'):
                continue
            gaps = [_gap(s['first_day'], e['day']) for s in mine.get(rid, ())]
            if any(0 < x <= FOLLOW_DAYS for x in gaps):
                box = 'surge before'
            elif any(-2 <= x <= 0 for x in gaps):
                box = 'surge the same day or after'
            elif _gap(e['day'], today) <= 3:
                continue                                    # the reader counts of that day are not all in yet
            else:
                box = 'no surge'
            big[box].append({'country': rid, 'day': e['day'], 'to': e['to'], 'title': e.get('title', '')})
    enough = len(fresh) >= ENOUGH_SURGES and len(live) >= ENOUGH_DAYS
    return {
        'ready': enough,
        'say': ('A surge counts as a clue only when "event_followed_pct" is clearly above "base_rate_pct".' if enough else
                'Too early: %d of %d finished surges with no act in the news before them, and %d of %d days.' % (len(fresh), ENOUGH_SURGES, len(live), ENOUGH_DAYS)),
        'surges': len(surges), 'finished': len(done), 'not_enough_saved_news': len(done) - len(watched), 'news_already_told_an_act': len(watched) - len(fresh),
        'no_act_before': score(fresh),
        'no_act_or_threat_before': score([s for s in fresh if s['told_before'] == 'nothing']),
        'by_size': {('%g to %g times' % b if b[1] else '%g times or more' % b[0]): score([s for s in fresh if s['times'] >= b[0] and (b[1] is None or s['times'] < b[1])])
                    for b in BANDS},
        'rises_to_L4_or_L5': {k: {'count': len(x), 'list': x} for k, x in big.items()},
        'days_read': len(live),
    }


def register_score_routes(app):
    from flask import jsonify, request

    @app.route('/api/shock-watch/scorecard')
    def _shock_scorecard():
        import gpi_countries as g
        today = datetime.now(timezone.utc).date().isoformat()
        try:
            back = max(1, min(int(request.args.get('months', 3)), 24))
        except (TypeError, ValueError):
            back = 3
        keys, m = [], today[:7]
        while m >= START and len(keys) < 60:
            keys.append(m)
            m = _plus(m + '-01', -1)[:7]
        ok, res = g._cmd(['MGET'] + [MONTH_KEY % k for k in keys])
        if not ok or not isinstance(res, list):
            return jsonify({'version': __version__, 'available': False, 'error': 'the saved records could not be read'}), 503
        months = [r for r in (g._unwrap(x) for x in res if x) if isinstance(r, dict)]
        return jsonify({'version': __version__, 'available': bool(months), 'score': totals(months, today), 'months': months[:back],
                        'note': 'Kept for the record. No page shows it, and it changes no level.'})

    print('[Surge Score] route registered: /api/shock-watch/scorecard (v%s)' % __version__)
