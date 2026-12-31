"""
voice_levels.py -- Asifah Analytics -- ME backend
v1.5.0 -- 31 December 2026: a level that moves no longer throws away the whole longer read
v1.4.0 -- 30 December 2026: a level that comes from a subject shows its main report; a sum over years is never this week's toll
v1.3.2 -- 28 December 2026: a count of outlets is not a part of the event; what an event can set off stays apart from what followed it
v1.3.1 -- 28 December 2026: the description of a red line is never told as news; countries past the limit get their own level
v1.3.0 -- 28 December 2026: the event is named once in full, then with a short name, and no phrase stands three times in a paragraph
v1.2.0 -- 28 December 2026: every sentence of the short read names its event or its place (EVERY SENTENCE IS CLEAR, below)
v1.1.0 -- 28 December 2026: the short read says what happened, not only the levels
v1.0.0 -- 24 December 2026

THE HEADLINE MUST AGREE WITH THE LEVELS BESIDE IT.

Why this exists: on Dec 24 the Middle East page said "Lebanon newly up from L3
to L5" for hours after Lebanon had gone back to L3. The write-up is made at most
twice a day per region (cost cap), and only after a full GPI build, so nothing
could correct it until the next day.

What it does, when a page asks for a write-up:
  * compares the country levels at the time of writing with the levels in the
    regional summary that is already saved in Redis;
  * REGIONAL read: if the headline or the So What names a country whose level
    moved, or three or more countries moved at L3 or higher, the page gets a
    short read instead. Code builds it from the reason that each tracker saved
    with its level (theatre_summary[...]['level_reason']): what happened comes
    first, then why it matters, then the next countries. If only the longer read
    names one, only that part and its watch items are replaced;
  * WORLD read: the words stay (they lead with events, not with levels) and the
    freshness line names the countries that moved.

EVERY SENTENCE IS CLEAR (the owner's ruling of Dec 28: "make sure our write ups
are clear for all readers"). regional_voice.py holds the AI writer to the same rules:
  1. A sentence names the event or the place that it is about. The headline or the first sentence
     gives the full name ("the US strike on Cuba"). After that a short name is enough ("the strike"),
     as long as it can mean only that event. Three full names in a row read like a form, and so does
     any phrase that comes three times: countries that did the same, or that share a level, share a sentence.
  2. No words about our own work ("this scan", "unread"), and no label with a colon
     ("In Cuba:") in front of a sentence.
  3. A reaction says what it is: condemns, backs, offers aid, warns. Never "answered".
  4. The same event is told once, also when it moved the level of two countries.
  5. The event comes before the level, in one sentence where it fits: "Honduras rose
     from L2 to L3 (confrontation) after more than one outlet reported a mass killing."

What it never does: no scan, no feed, no call to Claude, no write to Redis. The
stored write-up is untouched, so it returns by itself if the level goes back.
Every function fails OPEN: on any problem the stored write-up is served as is.
"""

import re
import time
from datetime import datetime, timezone

__version__ = '1.5.2'

REGIONS = ('me', 'asia', 'europe', 'wha', 'africa')
BLUF_KEY = 'rhetoric:%s:regional_bluf'
MEMORY_KEY = 'regional_voice:memory'
CACHE_SEC = 120
MANY_MOVED = 3

# Names used in mid-sentence, and the other names a write-up may use.
NAMES = {
    'us': 'the United States', 'uk': 'the United Kingdom', 'uae': 'the UAE',
    'dprk': 'North Korea', 'drc': 'DR Congo', 'car': 'the Central African Republic',
    'cote_d_ivoire': "Côte d'Ivoire", 'turkey': 'Türkiye', 'philippines': 'the Philippines',
    'baltics': 'the Baltic states',
}
ALIASES = {
    'philippines': ('Philippines',), 'baltics': ('Baltic', 'Baltics'),
    'us': ('United States',), 'uk': ('United Kingdom', 'UK', 'Britain'),
    'uae': ('UAE', 'United Arab Emirates', 'Emirates'), 'turkey': ('Türkiye', 'Turkey'),
    'dprk': ('North Korea', 'DPRK'), 'drc': ('DR Congo', 'DRC', 'Democratic Republic of the Congo'),
    'car': ('Central African Republic',), 'cote_d_ivoire': ("Côte d'Ivoire", 'Ivory Coast'),
}
REGION_WORDS = {'me': 'the Middle East and North Africa', 'asia': 'Asia-Pacific', 'europe': 'Europe',
                'wha': 'the Western Hemisphere', 'africa': 'Africa'}
LABEL = 'Short read, built from the newest tracker reports'

_cache = {}


def _rget(key):
    """One Redis read, kept two minutes so page views do not re-read it."""
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SEC:
        return hit[1]
    import gpi_voice as _gv
    val = _gv._rget(key)
    if val is not None:
        _cache[key] = (time.time(), val)
    return val


def _dt(iso):
    try:
        d = datetime.fromisoformat(str(iso).replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _name(th):
    return NAMES.get(th) or str(th).replace('_', ' ').title()


def _cap(t):
    return t[:1].upper() + t[1:]


def _join(items):
    items = list(items)
    return items[0] if len(items) == 1 else ', '.join(items[:-1]) + ' and ' + items[-1]


def _label(lv):
    try:
        from level_gate import PLATFORM_LADDER
        return PLATFORM_LADDER[lv][0].lower()
    except Exception:
        return ''


def levels_of(bluf):
    """{country id: whole-number level} from a regional summary."""
    out = {}
    for th, t in ((bluf or {}).get('theatre_summary') or {}).items():
        lv = (t or {}).get('level')
        if isinstance(lv, (int, float)) and not isinstance(lv, bool):
            out[th] = int(lv)
    return out


def _levels_then(region, rec):
    """Levels when the write-up was made: stored with a regional read (v1.0.0
    onward), or worked out from the level memory (older reads, the world read)."""
    then = rec.get('levels_at_write')
    if isinstance(then, dict) and then:
        return then, True
    written = _dt(rec.get('generated_at'))
    mem = ((_rget(MEMORY_KEY) or {}).get('regions') or {}).get(region) or {}
    out = {}
    for th, m in (mem.get('theatres') or {}).items():
        since = _dt(m.get('since'))
        lv = m.get('level') if (written and since and since <= written) else m.get('prev')
        if isinstance(lv, int):
            out[th] = lv
    return out, False


def moved(region, rec):
    """([{id, was, now}], summary, exact). Empty when the summary is older than
    the write-up, or either side cannot be read. Moves below L3 are left out:
    they come and go with news volume."""
    bluf = _rget(BLUF_KEY % region)
    written, built = _dt(rec.get('generated_at')), _dt((bluf or {}).get('generated_at'))
    if not (written and built and built > written):
        return [], bluf, False
    now = levels_of(bluf)
    then, exact = _levels_then(region, rec)
    out = [{'id': th, 'was': then[th], 'now': lv} for th, lv in now.items()
           if th in then and then[th] != lv and max(then[th], lv) >= 3]
    out.sort(key=lambda m: (-abs(m['now'] - m['was']), -max(m['now'], m['was']), m['id']))
    return out, bluf, exact


def _named(th, text):
    for nm in ALIASES.get(th) or (_name(th),):
        if re.search(r'(?<!\w)' + re.escape(nm) + r'(?!\w)', str(text or ''), re.I):
            return True
    return False


# ── what happened, in the words that the trackers saved ─────────────────
# Lines about the level rule itself. They are right on a country page; here they are not news.
_RULE_LINE = re.compile(r"do(?:es)? not change the level|^L\d stays|^The level (?:rests|rule|holds)|^The newest report is from"
                        r"|^This week.s reports together|^No single event|^A higher level needs|^This pattern lifts"
                        r"|keeps (?:it|[A-Z][a-z]+) at L\d or higher|^Reports show talk|^No report shows|takes the levels of the groups|levels? lifts? it", re.I)
_TOPIC = re.compile(r"^The level comes from news on (.+?)\.?$")
_WHY = re.compile(r"^In (?:the region|the world|Europe|Africa|Asia|the Americas)\b", re.I)


# What a government must or should do is not Asifah's to say. Saved sentences that say it stay out of the summaries.
ORDERS_RX = re.compile(r"\b(?:must|should|ought to|ha(?:s|ve|d) to|needs? to)\b", re.I)


# Words about our own work, and a reaction that does not say what it is. A general reader learns nothing from them.
OWN_WORDS_RX = re.compile(r"\b(?:this|the last|the latest|a fresh|no fresh|the new) scan\b|\breached (?:this scan|the scanners)\b|\bunread\b|\bthis cycle\b", re.I)
NO_CONTENT_RX = re.compile(r"\b(?:answered|reacted|responded|answers|reacts|responds)(?=\s*(?:[.;,]|$|and\b))", re.I)
LABEL_RX = re.compile(r"^((?:In|On|At) [^,.:]{2,40}): (?=\w)")
_POINTS_BACK = re.compile(r"^(?:It|This|That|These|Those|They|He|She|Its|Their|Others?)\b")


# "A US strike hit Iraq, and 2 outlets report it." The count is our bookkeeping. One outlet is a caution, and it stays.
_COUNT_TAIL = re.compile(r",? and (?:\d+|two or more|more than one|several) outlets report (?:it|the newest \w+)(?=\.?$)", re.I)


def clear(lines):
    """The saved sentences that a general reader understands. A label becomes a part of the sentence."""
    out = []
    for x in lines:
        m = LABEL_RX.match(x)
        if m:
            x = '%s, %s' % (m.group(1), _low(x[m.end():]))
        if not OWN_WORDS_RX.search(x) and not NO_CONTENT_RX.search(x):
            out.append(x)
    return out


# "Officials had not said by 23 December who launched it" goes stale: a standing note must be true on any day.
STALE_RX = re.compile(r"\b(?:had|has|have) not (?:yet )?(?:said|named|confirmed|commented)\b|\bnot yet\b|\bso far\b|\bas of\b|\b(?:by|until) (?:\d{1,2} [A-Z][a-z]+|[A-Z][a-z]+ \d{1,2})\b")

# Dec 30 2026: "Cabo Delgado passes 6.600 dead and 1.3 million displaced" is the toll since 2017, and the page said "Attackers killed 6.600 people this week".
_WEEK_TOLL_RX = re.compile(r"\b(?:kill(?:s|ed)|dead|died|deaths)\b[^.]*?\b(\d{1,3}(?:[.,]\d{3})+|\d+)\b|\b(\d{1,3}(?:[.,]\d{3})+|\d+)\b[^.]*?\b(?:killed|dead|died|deaths)\b", re.I)
_TIME_RX = re.compile(r"\b(?:this year|last year|so far|in total|total of|since|desde|depuis|(?:in|over|past|last|after|em|en) (?:\w+ ){0,2}(?:years?|a[\u00f1n]os|ans|months|meses|mois)|(?:war|conflict)(?:['\u2019]s)? (?:death )?toll)\b", re.I)
_PASSES_RX = re.compile(r"\b(?:ultrapassa\w*|supera\w*|d[\u00e9e]pass\w*|surpass\w*|exceed\w*|pass(?:es|ed)|tops|topped)\b", re.I)
_ONE_EVENT_RX = re.compile(r"\btoll (?:from|of|in|after) .*\b(?:attack|raid|strike|quake|earthquake|flood\w*|blast|crash|massacre|storm|cyclone)\b|\b(?:deadliest|worst|biggest|highest|first)\b", re.I)


def is_total(act, headline):
    """A toll 'this week' that the headline behind it gives as a sum over a longer time."""
    plain = lambda t: re.sub(r'(?<=\d)[.,](?=\d{3}\b)', '', str(t or ''))
    m, head = _WEEK_TOLL_RX.search(plain(act)), plain(headline)
    if not m or 'this week' not in act or _ONE_EVENT_RX.search(head):
        return False
    n = int(m.group(1) or m.group(2))
    return bool(re.search(r'(?<!\d)%d(?!\d)' % n, head) and (_TIME_RX.search(head) or n >= 100 and _PASSES_RX.search(head)))


_FILLER = frozenset('a an the of in on at to for from by with and or but no not is are was were be been has have had it its their they this that these those as after '
                    'so far more than one two three other others also outlet outlets report reports reported say says said week'.split())


def repeated(text, most=2):
    """A phrase of three words or more that stands more than twice in a paragraph, or ''. Two of its words carry meaning."""
    w = re.findall(r"[^\W_]+(?:[\u2019'][^\W_]+)*", str(text or '').lower())
    found = ''
    for size in range(3, 8):
        count = {}
        for i in range(len(w) - size + 1):
            k = tuple(w[i:i + size])
            if k[0] not in ('and', 'or', 'but') and sum(x not in _FILLER for x in k) >= 2:
                count[k] = count.get(k, 0) + 1
        found = next((' '.join(k) for k, n in count.items() if n > most), found)
    return found


def sentences(text):
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z\u201c])", ' '.join(str(text or '').split())) if x.strip()]


def happened(th, why):
    """{'acts', 'effects', 'why', 'topic'} from one country's level_reason. Nothing is added to what the tracker saved.
    acts: what happened. effects: this week's news on what followed it. why: standing facts."""
    out = {'acts': [], 'effects': [], 'why': [], 'topic': ''}
    if (why or {}).get('lifted_by'):             # Iran: the groups it backs set its level, not an act of its own
        return out
    out['effects'] = [x for x in clear((why or {}).get('effects') or []) if not ORDERS_RX.search(x)]
    lines = [_COUNT_TAIL.sub('', x) for x in clear(sentences((why or {}).get('reason')))]
    about = re.compile(r'^In (?:the )?%s\b' % re.escape(re.sub('^the ', '', _name(th))), re.I)
    for i, x in enumerate(lines):
        if out['effects'] and out['acts'] and (_WHY.search(x) or about.search(x) or any(x in e for e in out['effects'])):
            # the tracker saved what followed the event on its own; the rest says what the event can set off
            out['why'] = [y for y in lines[i:] if not any(y in e or e in y for e in out['effects']) and not _RULE_LINE.search(y) and not ORDERS_RX.search(y)
                          and not re.search(r'\b(?:condemns?|opposes?|backs?|outlets)\b', y)]
            break
        pair = i and _RULE_LINE.search(x) and x.lower().startswith(('this does', 'these statements'))
        if pair and out['acts']:
            out['acts'].pop()                    # "China warned Japan. This does not change the level."
        topic = _TOPIC.match(x)
        if topic:
            out['topic'] = topic.group(1)
        elif _WHY.search(x) or about.search(x) and out['acts']:
            if not ORDERS_RX.search(x):
                out['why'].append(x)
        elif not _RULE_LINE.search(x):
            out['acts'].append(x)
    out['acts'] = [x for x in out['acts'] if not is_total(x, (why or {}).get('headline'))]
    return out


_ENGLISH_RX = re.compile(r"\b(?:the|of|in|on|at|to|and|after|as|for|with|by|from|over|near|says?|kills?|hits?|strikes?)\b", re.I)


def main_report(th, why, most=2):
    """(headline, outlet) behind a level that comes from a subject: an act in this country, told in English. Or None.
    'The news is about Israel and Syria' tells a reader nothing, and the tracker saved the headline."""
    try:
        import regional_voice as _rv             # it knows an act from a denial, and an outlet from a search term
        t = re.sub(r'\s+', ' ', str((why or {}).get('headline') or '')).strip().rstrip('.')
        t = _rv.title_of(t, (why or {}).get('outlet'))
        if not t or not 5 <= len(t.split()) <= 20 or not t.isascii() and re.search(r'[^\x00-\u024f\u2010-\u2027]', t) or not _ENGLISH_RX.search(t) \
                or (why or {}).get('language') not in (None, '', 'en') or _rv._tells(t)[0] > most or '?' in t or not (_named(th, t) or _rv._act_there(th, t)) or ORDERS_RX.search(t):
            return None
        outlet = _rv._site(_rv._outlet((why or {}).get('outlet')))
        return t, '' if 'news site' in outlet else outlet
    except Exception:
        return None


def _low(t):
    return t[:1].lower() + t[1:] if re.match(r'(?:More|Two|The|There|A|An|No|One|Several|Many|At least|Thousands|Police|Gangs|Armed|Attackers|Fighting|Violence|Roadblocks|Protesters'
                                             r'|Soldiers|Militants|Rebels|Troops|Drones|Missiles|Workers|Investigators|People)\b', t) else t


def placed(th, act):
    """The act with its country in the sentence: 'In Honduras, more than one outlet reports a mass killing.'"""
    return act if _named(th, act) else 'In %s, %s' % (_name(th), _low(act))


_NOUN = re.compile(r"\b(airstrikes|strikes?|attacks?|killings?|operation|fighting|landing|protests?|launch|plot|blockade)\b", re.I)


def _noun(act):
    """'strike' from 'Two or more outlets report a US strike on Cuba.', for 'after the strike'."""
    m = _NOUN.search(act or '')
    return m.group(1).lower() if m else 'attacks' if re.search(r'\battacked\b', act or '') else 'event'


def _after(act):
    """'after more than one outlet reported a mass killing', or '' when the act is no short past event."""
    a = _low(act.rstrip('.'))
    a = re.sub(r"^((?:more than one|two or more|one|\d+) outlets?) reports?\b", r"\1 reported", a)
    past = re.search(r"\b(?:\w{2,}ed|killed|broke|struck|hit|put|shot|fell|took|began|sent|drove|made|fought|won|lost|blew|seized)\b", a)
    if not past or len(a.split()) > 16 or re.search(r"[,;:\u201c]|\b(?:is|are|has|have|goes on|continues?|says?)\b", a):
        return ''
    return ' after ' + a


def _step(m, exact):
    """'Honduras rose from L2 to L3 (confrontation)'."""
    name = _cap(_name(m['id']))
    if not exact:
        return '%s %s now at L%d (%s)' % (name, 'are' if m['id'] == 'baltics' else 'is', m['now'], _label(m['now']))
    return '%s %s from L%d to L%d (%s)' % (name, 'rose' if m['now'] > m['was'] else 'fell', m['was'], m['now'], _label(m['now']))


def _moves_together(moves, exact):
    """'Cuba rose from L3 to L4, a coercion posture, and the United States rose from L1 to L3.'"""
    out = []
    for m in moves:
        name = _name(m['id'])
        step = '%s %s now at L%d' % (name, 'are' if m['id'] == 'baltics' else 'is', m['now']) if not exact else \
            '%s %s from L%d to L%d' % (name, 'rose' if m['now'] > m['was'] else 'fell', m['was'], m['now'])
        out.append(step if out else '%s, %s %s posture' % (step, 'an' if _label(m['now'])[:1] in 'aeiou' else 'a', _label(m['now'])))
    return out[0] if len(out) == 1 else ', and '.join([out[0], _join(out[1:])])


def _move_line(m, exact, why):
    """A level that moved, with the event behind a rise in the same sentence where it fits."""
    step = _step(m, exact)
    if m['now'] < m['was']:
        return step + '.'
    h = happened(m['id'], why)
    if (why or {}).get('lifted_by'):
        return '%s because of the groups that it backs in %s.' % (step, _join([_name(x) for x in why['lifted_by']]))
    if h['acts']:
        tail = _after(h['acts'][0])
        return step + tail + '.' if tail else '%s %s.' % (placed(m['id'], h['acts'][0]), step)
    if h['topic']:
        return '%s. %s' % (step, event_line(m['id'], m['now'], why)) if main_report(m['id'], why) else '%s because of news on %s.' % (step, h['topic'])
    return step + '.'


def event_line(th, level, why):
    """One sentence that says what happened and where, or '' when the tracker saved no reason."""
    h = happened(th, why)
    if (why or {}).get('lifted_by'):
        return '%s is at L%d because of the groups that it backs in %s.' % (
            _cap(_name(th)), level, _join([_name(x) for x in why['lifted_by']]))
    if h['acts']:
        return placed(th, h['acts'][0])
    told = main_report(th, why) if h['topic'] else None
    if told:
        t, outlet = told
        return 'The main report on %s this week: \u201c%s\u201d%s.' % (_name(th), t, ' (%s)' % outlet if outlet else '')
    if h['topic']:
        return '%s %s at L%d because of news on %s.' % (_cap(_name(th)), 'are' if th == 'baltics' else 'is', level, h['topic'])
    return ''


def matters(bluf, th, most=2):
    """Why it matters, in the sentences that the country's own tracker saved with its signals."""
    rows = [x for x in ((bluf or {}).get('signals') or (bluf or {}).get('top_signals') or [])
            if isinstance(x, dict) and str(x.get('theatre') or '').lower() == th]
    rows.sort(key=lambda x: -(x.get('priority') or 0))
    out = []
    for x in rows:
        w = x.get('what_it_means') if isinstance(x.get('what_it_means'), dict) else {}
        for text in (x.get('meaning'), w.get('global'), w.get('region')):
            if 'Record:' in str(text or ''):
                continue                         # "A Houthi missile hits a Saudi city (not only intercepted). Record: ..." describes a red line. It is not news
            for one in sentences(re.sub(r'\s--\s', ', ', str(text or ''))):
                if one not in out and clear([one]) == [one] and not STALE_RX.search(one) and not _POINTS_BACK.match(one) and 5 <= len(one.split()) <= 32 and not re.search(r'\bL\d\b|[;:()]', one) and not ORDERS_RX.search(one):
                    out.append(one)
    return out[:most]


def order(levels, reasons, moves=()):
    """Country ids, the most important first: the level, then a rise, then an event that two outlets carry."""
    up = {m['id'] for m in moves if m['now'] > m['was']}

    def rank(th):
        why = reasons.get(th) or {}
        return (-(levels[th] * 10 + (8 if th in up and levels[th] >= 3 else 0)
                  + (3 if happened(th, why)['acts'] and not why.get('lifted_by') else
                     2 if not why.get('lifted_by') and main_report(th, why, 1) else 0)), th)
    return sorted((t for t in levels if levels[t] >= 2), key=rank)


def _together(th, levels, reasons, pool):
    """This country and the others in the pool that are at the same level for the same act."""
    act = (happened(th, reasons.get(th))['acts'] or [''])[0]
    return [th] + [t for t in pool if t != th and act and levels[t] == levels[th]
                   and (happened(t, reasons.get(t))['acts'] or [None])[0] == act]


def _posture(ids, level):
    word = _label(level)
    many = len(ids) > 1 or ids[0] == 'baltics'
    return '%s %s at L%d, %s %s posture' % (_cap(_join([_name(t) for t in ids])), 'are' if many else 'is', level,
                                            'an' if word[:1] in 'aeiou' else 'a', word)


def _headline(region, levels, reasons=None, moves=()):
    top = max(levels.values())
    where = REGION_WORDS.get(region, region)
    if top <= 1:
        return 'All countries tracked in %s are quiet, at L%d or lower' % (where, max(top, 1))
    for th in order(levels, reasons or {}, moves):
        why, told = (reasons or {}).get(th) or {}, None
        if not happened(th, why)['acts'] and not why.get('lifted_by'):
            told = main_report(th, why, 1)
        if told and len(told[0].split()) <= 16:
            return '\u201c%s,\u201d %s reports' % (told[0], told[1] or 'one news site')
        h = happened(th, why)
        line = event_line(th, levels[th], why).rstrip('.')
        if h['topic'] and not h['acts'] and not why.get('lifted_by'):          # the report is too long for a headline
            line = '%s %s at L%d because of news on %s' % (_cap(_name(th)), 'are' if th == 'baltics' else 'is', levels[th], h['topic'])
        if len(line.split()) > 18 and ',' in line and len(line.split(',')[0].split()) >= 6:
            line = line.split(',')[0]
        if line and len(line.split()) <= 22:
            return line
    at = sorted(_name(t) for t, lv in levels.items() if lv == top)
    who = _join(at) if len(at) <= 3 else '%d countries' % len(at)
    return '%s %s at the highest level in %s now: L%d, %s' % (
        _cap(who), 'is' if len(at) == 1 else 'are', where, top, _label(top))


def _about(th, topic):
    """'its gas fields and gas exports' for Qatar, from 'Qatar\u2019s gas fields and gas exports'."""
    name = '|'.join(re.escape(x) for x in ALIASES.get(th) or (_name(th),))
    return re.sub(r"^(?:%s)[\u2019']s?\s" % name, 'its ', topic)


def _rest(levels, reasons, done, limit=10, region='', told=None):
    """The next countries at L3 or higher: what happened there, and then one sentence with the level for all of
    them. Never a bare list of levels. told: the event of the headline. A country that is at its level for the
    same event does not tell it again."""
    out, seen, left, n_told = [], set(done), [], 0
    pool = [t for t in order(levels, reasons) if levels[t] >= 3 and t not in seen]
    for level in sorted({levels[t] for t in pool}, reverse=True):
        acts, topics, own, same = [], [], [], []       # sentences; sentences that hold their level; for the last sentence
        for th in [t for t in pool if levels[t] == level]:
            if th in seen:
                continue
            why = reasons.get(th) or {}
            line, h = event_line(th, level, why), happened(th, why)
            if not line or n_told >= limit:
                left.append(th)
                continue
            n_told += 1
            ids = _together(th, levels, reasons, [t for t in pool if t not in seen])
            seen.update(ids)
            act = (h['acts'] or [''])[0]
            if act and act == told:
                own.append('%s %s at L%d because of the same %s.' % (_cap(_join([_name(t) for t in ids])), 'is' if len(ids) == 1 else 'are', level, _noun(act)))
            elif act:
                acts.append(line)
                same += ids
            elif h['topic'] and not why.get('lifted_by') and main_report(th, why):
                acts.append(line)
                same.append(th)
            elif h['topic'] and not why.get('lifted_by'):
                topics.append((th, _about(th, h['topic'])))
                same.append(th)
            else:
                own.append(line)
        for i, (th, topic) in enumerate(topics):
            acts.append('In %s, %s about %s.' % (_name(th), 'the news is' if not i else 'it is', topic))
        out += acts + ([_posture(same, level) + '.'] if same else []) + own
    for level in sorted({levels[t] for t in left}, reverse=True):
        ids = sorted(t for t in left if levels[t] == level)
        out.append('%s %s also at L%d.' % (_cap(_join([_name(t) for t in ids])), 'is' if len(ids) == 1 and ids[0] != 'baltics' else 'are', level))
    n = sum(1 for t in levels if levels[t] <= 2 and t not in done)
    if n:
        where = ' that Asifah follows in %s' % REGION_WORDS[region] if region in REGION_WORDS else ''
        out.append('%s%s %s at L2 or lower.' % (('The other country' if out else 'One country') if n == 1 else
                                                'The other %d countries' % n if out else '%d countries' % n, where, 'is' if n == 1 else 'are'))
    return ' '.join(out)


def amended(read, moves, exact, levels, reasons):
    """The longer read of the AI writer with only the moved countries put right, or '' when too little of it would stay.
    Dec 31 2026: the Philippines went from L3 to L2 three minutes after the text was written, and code replaced all of it."""
    import regional_voice as _rv
    rows = [{'id': t, 'country': _cap(_name(t)) if not _name(t).startswith('the ') else _name(t)[4:], 'level': lv} for t, lv in levels.items()]
    gone, keep, again = {m['id'] for m in moves}, [], {}
    for one in sentences(read):
        at = _rv._at_level(one, rows)
        if gone & {t for t, _lv in at}:
            for t, lv in at:
                if t not in gone and levels.get(t) == lv:
                    again.setdefault(lv, []).append(t)
            drop = True
        else:
            drop = _POINTS_BACK.match(one) and drop if keep or again else False
            if not drop:
                keep.append(one)
    if len(keep) < 3:
        return ''
    add = []
    for lv in sorted(again, reverse=True):
        ids = sorted(set(again[lv]))
        known = re.search(r'\bL%d\b' % lv, ' '.join(keep))
        add.append('%s %s also at L%d.' % (_cap(_join([_name(t) for t in ids])), 'is' if len(ids) == 1 and ids[0] != 'baltics' else 'are', lv) if known else _posture(ids, lv) + '.')
    add += [_move_line(m, exact, reasons.get(m['id'])) for m in moves]
    last = len(keep) - 1 if re.search(r'\bquiet\b|\bL2 or lower\b|^Asifah could not', keep[-1]) else len(keep)
    return ' '.join(keep[:last] + add + keep[last:])


def _why_line(lead, levels, reasons, moves, exact, bluf):
    """(sentences, country ids that they cover) under the headline: what followed the event, or why it
    matters, and then the levels that moved with it."""
    h = happened(lead, reasons.get(lead))
    act = (h['acts'] or [''])[0]
    ids = _together(lead, levels, reasons, order(levels, reasons, moves))
    text = h['effects'][:3] or h['why'][:3] or matters(bluf, lead) or [placed(lead, x) for x in h['acts'][1:3] if not _POINTS_BACK.match(x)]
    same = [m for m in moves if m['now'] > m['was'] and (m['id'] == lead or act and (happened(m['id'], reasons.get(m['id']))['acts'] or [None])[0] == act)]
    same.sort(key=lambda m: (m['id'] != lead, -m['now']))
    still = [t for t in ids if t not in {m['id'] for m in same}]
    if same and act:
        steps = _moves_together(same, exact)             # after news of the event, the levels need no "After the strike"
        text.append('%s.' % _cap(steps) if h['effects'] else 'After the %s, %s.' % (_noun(act), steps))
    elif same:
        text += [_step(m, exact) + '.' for m in same]
    if still and act:
        text.append(_posture(still, levels[lead]) + '.')
    return text, set(ids) | {m['id'] for m in same}


def current_region(region, rec):
    """The regional write-up as the page should show it now."""
    try:
        view = rec.get('view') or {}
        moves, bluf, exact = moved(region, rec)
        force = bool(rec.get('needs_short_read')) and bool(levels_of(bluf))
        if not view or not (moves or force):
            return rec
        top_text = '%s %s' % (view.get('headline') or '', view.get('so_what') or '')
        low_text = '%s %s' % (view.get('read') or '', ' '.join(view.get('watch') or []))
        in_top = [m for m in moves if _named(m['id'], top_text)]
        in_low = [m for m in moves if _named(m['id'], low_text)]
        if not force and not in_top and not in_low and len(moves) < MANY_MOVED:
            return rec
        levels = levels_of(bluf)
        reasons = {t: (x or {}).get('level_reason') or {} for t, x in (bluf.get('theatre_summary') or {}).items()}
        out, new = dict(rec), dict(view)
        gone = {m['id'] for m in moves}
        patched = '' if force or in_top or len(moves) >= MANY_MOVED else amended(view.get('read') or '', moves, exact, levels, reasons)
        new['read'] = patched or _rest(levels, reasons, set(), region=region)
        new['watch'] = [w for w in (view.get('watch') or []) if not any(_named(t, w) for t in gone)]
        out['levels_moved'] = moves
        if force or in_top or len(moves) >= MANY_MOVED:
            say = (in_top + [m for m in moves if m not in in_top])[:3]
            lead = next((t for t in order(levels, reasons, moves)
                         if event_line(t, levels[t], reasons.get(t))), None)
            new['headline'] = _headline(region, levels, reasons, moves)
            text, ids = _why_line(lead, levels, reasons, moves, exact, bluf) if lead else ([], set())
            for m in say:
                if m['id'] not in ids:
                    text.append(_move_line(m, exact, reasons.get(m['id'])))
            ids |= {m['id'] for m in say}
            if not text:                         # the headline has a subject and no single event: the next event comes here
                nxt = next((t for t in order(levels, reasons, moves) if t not in ids and happened(t, reasons.get(t))['acts']), None)
                if nxt:
                    text, more = _why_line(nxt, levels, reasons, moves, exact, bluf)
                    text.insert(0, event_line(nxt, levels[nxt], reasons.get(nxt)))
                    ids |= more
            told = (happened(lead, reasons.get(lead))['acts'] or [''])[0] if lead else ''
            new['so_what'] = ' '.join(text)
            new['read'] = _rest(levels, reasons, ids, region=region, told=told) or new['read']
            out.update(label=LABEL, generated_at=bluf.get('generated_at'),
                       read_written_at=rec.get('generated_at'), rebuilt=True)
        out['view'] = new
        return out
    except Exception as e:
        print('[Voice levels] %s check skipped, stored read served: %s' % (region, str(e)[:120]))
        return rec


def world_note(rec, freshness):
    """The world read keeps its words; its freshness line names what moved."""
    try:
        text = ' '.join(str(p) for v in (rec.get('views') or {}).values() if isinstance(v, dict)
                        for p in (v.get('headline'), v.get('so_what'), v.get('read')))
        say = []
        for region in REGIONS:
            moves, _b, exact = moved(region, rec)
            say += [dict(m, exact=exact) for m in moves
                    if _named(m['id'], text)]
        if not say:
            return freshness
        say.sort(key=lambda m: (-abs(m['now'] - m['was']), -max(m['now'], m['was']), m['id']))
        bits = ['%s is now at L%d%s' % (_cap(_name(m['id'])), m['now'],
                                        ' (it was L%d)' % m['was'] if m['exact'] else '') for m in say[:3]]
        more = len(say) - 3
        plain = 'Some levels changed after this was written. ' + '. '.join(bits) + '.'
        if more > 0:
            plain += ' %d more changed.' % more
        return dict(freshness, state='stale', plain=plain + ' The regional pages show the current levels.')
    except Exception as e:
        print('[Voice levels] world check skipped: %s' % str(e)[:120])
        return freshness
