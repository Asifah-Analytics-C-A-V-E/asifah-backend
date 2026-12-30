"""
hormuz_page.py -- Asifah Analytics -- Middle East backend
v1.2.0 -- 28 December 2026 (the week's attack reports are kept, so the outlet count does not fall when one search fails).

THE STRAIT OF HORMUZ CARD ON THE IRAN PAGE: ONE LIVE COUNT, AND WHAT THE NEWS SAYS.

Before this, the card showed "30% of normal" and "about 21 tankers a day". Both were
typed in, one fixed number for each status word. The word itself came from a count of
phrases, and it did not change from Nov 10 to Dec 28 2026. The Military Tracker, which
reads real ship counts, showed 4% on the same day.

TWO LIVE PARTS
  count()    the ship count that the Military Tracker shows (IMF PortWatch, read by
             chokepoint_transits.py). It has a date, and it misses ships that hide their
             position, so the text always says both. A count older than 21 days is not
             shown as a number. The card says that it is old, and gives its last date.
  reports    what this week's headlines say: opened, closed, limits on ships, traffic up
             or down, a new count from a monitor (UKMTO, IEA and others). The Iran scan
             already has these articles, so there is no new search. save_reports() keeps
             them for the page.

RULES FOR THE REPORTS
  * "Opened" or "closed" needs two outlets, and one of them must have its own date.
    Google News puts new dates on old stories, and this strait has opened and closed
    many times in 2026.
  * When a side says it ("Iran says the strait is closed"), the card says who says it.
  * Plans, threats, demands, questions and "if" are not reports that it happened.
  * One outlet counts once.

NOTHING HERE MOVES A LEVEL OR A SCORE, and no number is typed in. The old phrase count
stays in iran_protests.py as an input to the stability score only.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone

import confirmed_act as _act
import hormuz_signal as _hs
import leader_voices as _lv
import us_iran_state as _ui

__version__ = '1.2.0'

DAYS = 7                 # a report is this week's news
COUNT_DAYS = 21          # a monitor's count stays useful longer, and it shows its date
SHOWN = 5
REPORTS_KEY = 'hormuz:reports:v1'
LAST_COUNT_KEY = 'hormuz:last_count:v1'
READ_MAX_AGE = 3         # days without a scan before the card says that the news is not read

LABEL = {'open': 'Reported open', 'closed': 'Reported closed', 'limits': 'Limits on ships',
         'count': 'New count', 'up': 'Traffic up', 'down': 'Traffic down', 'attack': 'Ships hit'}

# ── What does a headline say? ────────────────────────────────────────────
_H = r"(?:the\s+)?(?:strait of hormuz|hormuz(?:\s+strait)?|strait)"
_PLACE = re.compile(r"\bhormuz\b", re.I)
_GAP = r"(?:\s+(?:is|are|declared|was|has|been|now|again|fully|officially|partly|partially|still|remains?|stays?|kept|being|will remain|to remain|would remain|to stay|will stay|effectively|largely|completely|briefly|tightly)){0,5}"
_OPEN = [re.compile(x, re.I) for x in (
    r"\b%s%s\s+(?:re-?opens|re-?opened|re-?opening (?:begins|starts|under way)|open(?:ed)?|opens)\b(?!\s+(?:fire|talks|door|question|to\s+(?:attack|question|debate)))" % (_H, _GAP),
    r"\b(?:re-?opens|re-?opened|opens|opened|declares?|declared|announces?|announced)\s+(?:the\s+)?(?:full\s+|partial\s+)?(?:re-?opening of\s+)?%s\b(?!\s+(?:corridor|route|lane|office|talks|front|mission|toll|crisis|summit))(?:\s+(?:fully\s+)?(?:re-?)?open(?:ed)?\b)?" % _H,
    r"\b%s\s+['‘“\"]?(?:fully |completely )?open\b" % _H,
)]
_CLOSED = [re.compile(x, re.I) for x in (
    r"\b%s%s\s+(?:closed|shut|sealed|blocked|closes|shuts)\b(?!\s+(?:to|for)\s+(?!(?:all|any|commercial)\b)(?:[\w-]+\s+){0,4}(?:ships?|vessels?|tankers?|carriers?)\b)" % (_H, _GAP),
    r"\b(?:closes|closed|shuts|shut|seals|sealed|blocks|blocked|re-?closes|re-?closed)\s+(?:down\s+|off\s+)?%s\b(?!\s+(?:to|for)\s+(?!(?:all|any|commercial)\b)(?:[\w-]+\s+){0,4}(?:ships?|vessels?|tankers?|carriers?)\b)" % _H,
    r"\b(?:keeps?|kept|keeping)\s+%s\s+(?:closed|shut|sealed|blocked)\b" % _H,
    r"\b%s\s+(?:will\s+not|won['’]t|is\s+not|isn['’]t|not\s+to\s+be)\s+(?:be\s+)?re-?open(?:ed)?\b" % _H,
)]
_LIMITS = [re.compile(x, re.I) for x in (
    r"\b(?:closes|closed|shuts|bars|bans|blocks|barred|banned|restricts?|restricted|limits|curbs|tightens)\b.*\b(?:ships?|vessels?|tankers?|carriers?|passage|transits?|shipping|traffic|crossings?|navigation)\b",
    r"\b(?:re-?)?open(?:s|ed)?\b.*\bto\b.*\b(?:ships?|vessels?|tankers?|carriers?)\b",
    r"\b(?:only|exempt\w*|allows?|permits?|lets?|waves?|eases|loosens)\b.*\b(?:ships?|vessels?|tankers?|flagged|transits?|passage)\b|\bone by one\b|\b(?:remains?|stays?|still) (?:heavily |tightly )?(?:restricted|limited)\b",
    r"\b(?:charges?|imposes?|collects?|demands?|agree\w*)\b.*\b(?:tolls?|fees?|permits?)\b|\bwithout (?:permission|authori[sz]ation|a permit)\b",
)]
# A headline about money is not about how many ships cross.
_MONEY = re.compile(r"\b(?:brent|wti|barrels?|rates?|prices?|costs?|premiums?|insur\w*|freight|shares|stocks?|\$|€|earnings|profits?|tariffs?|crude exports?|exports?|production|output|demand|attacks?|incidents?|strikes?)\b|[$€]", re.I)
_FLOW = r"(?:traffic|transits?|crossings?|passages?|shipping|flows?|throughput|(?:lng |oil |gas )?(?:tankers?|ships?|vessels?|carriers?))"
_UP = re.compile(r"\b%s\b(?:\s+[\w'’]+){0,4}?\s+(?:rises?|rose|rising|recover\w*|resum\w*|picks? up|picked up|increas\w+|grows?|grew|climbs?|climbed|rebounds?|rebounded|returns?|returned|returning|creep\w* back|(?:keep|keeps|kept|carry|carried) (?:on )?(?:moving|sailing|crossing|on through|through)|(?:move|moved|pass|passed|cross|crossed) through|doubles?|doubled|sail\w* (?:again|freely)|normali[sz]\w*|(?:show\w*|see) ['‘“\"]?signs? of recovery|gains? pace|pick(?:s|ed)? up pace)\b" % _FLOW, re.I)
_ENTER = re.compile(r"\b(?:brings?|sends?|moves?|sails?|gets?)\s+(?:[\w-]+\s+){0,3}(?:tankers?|ships?|vessels?|carriers?|cargo(?:es)?)\s+(?:back\s+)?(?:into|through)\s+(?:the\s+)?(?:strait of\s+)?hormuz\b", re.I)
_DOWN = re.compile(r"\b%s\b(?:\s+[\w'’]+){0,5}?\s+(?:falls?|fell|falling|drops?|dropped|slumps?|slumped|plung\w+|plummet\w*|sinks to|stalls?|stalled|halts?|halted|stops?|stopped|slows?|slowed|shrinks?|dries up|dried up|collapses?|collapsed|subdued|paraly[sz]ed|declin\w+|dwindl\w+|(?:near[- ])?standstill|(?:multi-month|record|near-record|new) lows?|turn(?:s|ed)? back|nearly comes to a halt|grinds? to (?:a )?halt|(?:way|sharply|well) down|avoid\w*)\b" % _FLOW, re.I)
_TRAF = r"(?:traffic|transits?|crossings?|passages?|shipping|flows?|throughput)"
_PCT = r"\d{1,3}(?:\.\d+)?\s?(?:%|percent|per cent|pct\b)"
_N = r"(?:\d[\d,.]*|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozens?)"
_COUNT = [re.compile(x, re.I) for x in (
    r"\b%s\b[^;:]*?\b%s(?=\W|$)" % (_TRAF, _PCT),
    r"\b%s\s+(?:(?!and\b)[\w'’-]+\s+){0,4}%s\b" % (_PCT, _TRAF),
    r"\b\d[\d,]*\s+(?:\w+\s+){0,3}(?:transits|crossings|passages)\b",
    r"\b%s\s+(?:\w+\s+)?(?:ships|vessels|tankers|carriers|transits|crossings)\s+(?:a day|per day|each day|daily|a week|per week)\b" % _N,
    r"\b%s\s+(?:\w+\s+){0,2}(?:ships|vessels|tankers|carriers)\s+(?:have\s+|had\s+)?(?:cross(?:ed)?|transit(?:ed)?|pass(?:ed)?|sail(?:ed)? through)\b.*\b(?:\w*day|week|month|hours|since|daily)\b" % _N,
)]
# Not a report that it happened: a plan, a threat, a demand, a condition, a denial.
_NOT_YET = re.compile(r"\b(?:could|may|might|would|can|should|must|if|unless|when|once|threat\w*|warns?|warned|vows?|vowed|plans?|planned|plan to|wants?|urges?|calls? (?:for|on)|demands?|seeks?|hopes?|expects?|expected|ready to|prepar\w+|aims?|offers?|offered|proposes?|"
                      r"proposal|talks?|deal to|terms|conditions? (?:for|to)|pressure to|push(?:es)? to|bid to|efforts? to|race to|resolution|to (?:re-?open|open|close|shut|block|seal|resume|restore|restrict|ban|limit|impose|charge)|den(?:y|ies|ied)|lie|false|myth|"
                      r"insurance|toll road|simulat\w*|drills?|exercises?)\b", re.I)
_STILL_SHUT = re.compile(r"\b(?:will|to|would) (?:remain|stay|keep|be kept)\b|\b(?:will not|won['’]t|not to be) (?:be )?re-?open", re.I)
_NEG = r"not|never|no|isn['’]t|hasn['’]t|won['’]t|without|unlikely|yet to|far from|refus\w+"
_NEG_OPEN = re.compile(r"\b(?:%s)\b" % _NEG, re.I)
_NEG_CLOSED = re.compile(r"\b(?:%s)\b(?!\s+(?:to\s+)?(?:be\s+)?re-?open)" % _NEG, re.I)
# Which side of "after"? "Hormuz reopens after ceasefire" is an event. "Output returns after Hormuz reopens" is not:
# there the reopening is only a time. So these words count only when they stand in front of the opening or closing.
_TIME = re.compile(r"\b(?:before|after|until|till|since|following|by the time)\b", re.I)
# One exception: a market that has already moved. "Oil falls after Iran reopens Hormuz" says that it happened.
_MOVED = re.compile(r"^(?:(?:global|world|asian|european|us|gulf|brent|wti|crude|oil|gas|lng|fuel|petrol|stock|share|tanker|freight)\s+)*(?:oil|brent|wti|crude|gas|prices?|futures|stocks?|shares|markets?|rates|gold)\s+(?:\w+\s+)?"
                    r"(?:falls?|fell|drops?|dropped|slides?|slid|slips?|slipped|sinks?|sank|tumbles?|tumbled|plunges?|plunged|eases?|eased|retreats?|jumps?|jumped|surges?|surged|soars?|soared|spikes?|spiked|rises?|rose|climbs?|climbed|rall(?:y|ies|ied)|gains?|gained)\b"
                    r"(?:\s+(?!(?:days?|weeks?|months?|years?)\b)\S+){0,4}\s+(?:after|following)\s+", re.I)
# What follows "after" is the cause or the background, so "talks" or "deal to" there says nothing about the event.
_CAUSE = re.compile(r"\b(?:after|following|before|since|under|thanks to)\b.*$", re.I)
_SOME = re.compile(r"\s+(?:only|to\s+(?!(?:all|any|commercial|merchant|global|world|international|normal|civilian)\b)(?:[\w-]+,?\s+){1,4}(?:ships?|vessels?|tankers?|carriers?))\b", re.I)
_SPAN = re.compile(r"(?:\b(?:hours|days|weeks|months)\s+)?\bafter\b.*$", re.I)
_OLD = re.compile(r"\b(?:year in review|look(?:ing)? back|anniversary|years? ago|months? ago|(?:last|previous) (?:month|year|spring|summer|autumn|fall|winter)|earlier this year|in 20(?:[01]\d|2[0-5])|what we know|what to know|live updates?|timeline|history|"
                  r"here['’]?s|map|quiz|book|film|movie|scenario|year of|months? (?:after|since|into)|lessons)\b", re.I)
_BASE_YEAR = re.compile(r"\b(?:of|from|than|below|versus|vs\.?|in) (?:the |its |their )?2025(?= (?:levels?|average|flows?|total))", re.I)
_WIDE = re.compile(r"\s*(?:;|\s[-–—|]\s|\?\s|\.\s|\b(?:as|while|amid|despite|but|yet|though|although|whereas)\b)\s*", re.I)      # keeps "Indian, Chinese ships" together
_PART = re.compile(r"\s*(?:;|\s[-–—|]\s|,\s|\?\s|\b(?:as|while|amid|despite|even as|but|yet|though|although|whereas|with)\b)\s*", re.I)

# ── Who says it? ─────────────────────────────────────────────────────────
_SAY = r"(?:says?|said|claims?|claimed|insists?|insisted|declares?|declared|announces?|announced|asserts?|asserted|tells?|suggests?|confirms?|boasts?)"
_IRAN = r"(?:iran(?:['’]s)?|iranian|tehran|irgc|(?:revolutionary )?guards?|araghchi|ghalibaf|qalibaf|pezeshkian|khamenei|larijani|baghaei|rezaei|vahidi)"
_US = r"(?:trump|us|u\.s\.|united states|washington|white house|pentagon|centcom|hegseth|rubio|vance|american)"


def _speaker(before, title):
    """'Iran', 'The US' or ''. The one who speaks, not the one who is spoken about.
    before: the words in front of the report ("Iran says", "According to Tehran").
    title: the whole headline, for a speaker at its end ("..., says IRGC", "..., Trump says", "...: Iran")."""
    tail = r"(?:[\s'’]+[\w.-]+){0,4}"
    found = []
    for name, who in (('Iran', _IRAN), ('The US', _US)):
        for m in re.finditer(r"\b%s\b%s?\s+%s\b|\baccording to (?:the )?%s\b|^(?:[\w'’.-]+\s+){0,2}?%s%s\s*:" % (who, tail, _SAY, who, who, tail), before, re.I):
            found.append((m.start(), name))
    if found:
        return max(found)[1]                    # the one nearest to the report: "Oil falls after Trump says ..."
    for name, who in (('Iran', _IRAN), ('The US', _US)):
        if re.match(r"(?:according to|as per)\s+(?:the\s+)?%s\b[^,]*," % who, title, re.I) or \
           re.search(r"(?:,|:|\s[-–—])\s*%s%s(?:\s+%s)?\s*$" % (who, tail, _SAY), title, re.I) or \
           re.search(r"(?:\b%s|\baccording to)\s+(?:the\s+|an?\s+)?(?:senior\s+|top\s+)?%s%s\s*$" % (_SAY, who, tail), title, re.I):
            return name
    return ''


def _event(patterns, neg, p):
    """The match when this part of a headline reports that it happened, or None."""
    for rx in patterns:
        for m in rx.finditer(p):
            front, back = p[:m.start()], p[m.end():]
            if _TIME.search(front) and not _MOVED.match(front):
                continue
            if patterns is _OPEN and _SOME.match(back):
                continue                            # open to some ships is a limit, not an opening
            said_so = front + m.group(0) + ' ' + _CAUSE.sub('', back)
            if neg.search(said_so) or _NOT_YET.search(_ONLY_REOPEN.sub(' ', said_so) if patterns is _CLOSED else said_so):
                continue
            if re.search(r"\bwill\b", said_so, re.I) and not (patterns is _CLOSED and _STILL_SHUT.search(said_so)):
                continue
            return m
    return None


def classify(title):
    """(kind, by) for one headline, or ('', ''). kind is a key of LABEL."""
    t = re.sub(r"\s+", ' ', str(title or '')).strip()
    if not _PLACE.search(t) or _lv._SKIP.search(_BASE_YEAR.sub(' ', t)) or _OLD.search(_SPAN.sub(' ', t) if _PLACE.search(_SPAN.sub(' ', t)) else t):
        return '', ''
    parts = [p for p in _PART.split(t) if p and p.strip()]
    both = re.match(r"^(?:%s(?:,| and) (?:the )?%s|%s(?:,| and) %s)\s+(?:%s)\b" % (_IRAN, _US, _US, _IRAN, _SAY[3:-1]), t, re.I)
    # A count is the most useful report, so it is read first.
    for p in parts:
        if any(rx.search(p) for rx in _COUNT) and not _MONEY.search(p) and not re.search(r"\b(?:could|may|might|would|if|will|global|world['’]?s?)\b", p, re.I):
            return 'count', ''
    for p in parts:
        if not (_PLACE.search(p) or re.search(r"\bstrait\b", p, re.I)):
            continue
        for kind, patterns, neg in (('closed', _CLOSED, _NEG_CLOSED), ('open', _OPEN, _NEG_OPEN)):
            m = _event(patterns, neg, p)
            if m:
                return kind, '' if both else _speaker(p[:m.start()] + (re.match(r"%s\b" % _SAY, m.group(0), re.I) or re.match('', '')).group(0), t)
    p = _CAUSE.sub('', _WIDE.split(t)[0])
    if _PLACE.search(p) and any(rx.search(p) for rx in _LIMITS) and not _MONEY.search(re.sub(r"\btolls?|fees?\b", ' ', p)) and \
            not _NOT_YET.search(re.sub(r"\bwarns?\b(?=.*without)|\bdemands?\b(?=.*\b(?:tolls?|fees?)\b)", ' ', p, flags=re.I)):
        return 'limits', ''
    for p in parts:
        if _MONEY.search(p) or re.search(r"\b(?:could|may|might|would|if|will|unless|to (?:resume|return|recover))\b", p, re.I):
            continue
        if _DOWN.search(p):
            return 'down', ''
        if (_UP.search(p) or _ENTER.search(p)) and not re.search(r"\bto (?:port|sea|base|home)\b|\bhome\b|\bcrews?\b", p, re.I):
            return 'up', ''
    return '', ''


# "will not reopen until the US meets its conditions": these words belong to the closed report itself.
_ONLY_REOPEN = re.compile(r"\bto be re-?opened\b|\b(?:until|till|pending)\b.*$", re.I)


# ── Reading the scan's articles ──────────────────────────────────────────
def read_reports(articles, now=None):
    """[{kind, by, headline, outlet, url, date, own}], newest first. One bad article is skipped."""
    now = now or datetime.now(timezone.utc)
    out, seen = [], set()
    for a in articles or []:
        try:
            if not isinstance(a, dict) or _ui._sf._redated(a):
                continue
            at = _lv.when(a)
            if at is None or not timedelta(hours=-3) <= now - at <= timedelta(days=DAYS):
                continue
            outlet = _hs.outlet_of(a)
            if not outlet:
                continue
            title = _hs.title_of(a)
            kind, by = classify(title)
            if not kind:
                continue
            key = (kind, _act._brand(outlet), re.sub(r'\W+', '', title.lower())[:80])
            if key in seen:
                continue
            seen.add(key)
            url = _ui._sf._safe_url(str(a.get('url') or a.get('link') or '').strip())
            out.append({'kind': kind, 'by': by, 'headline': title[:180], 'outlet': outlet[:50], 'url': url,
                        'date': min(at, now).isoformat(), 'own': bool(_ui.own_date(url, at))})
        except Exception:
            continue
    out.sort(key=lambda r: r['date'], reverse=True)
    return out


def _at(r):
    return datetime.fromisoformat(r['date'])


def merge(old, new, now=None):
    """This scan's reports plus the ones an earlier scan kept. A search does not return the same list twice."""
    now = now or datetime.now(timezone.utc)
    out, seen = [], set()
    for r in list(new or []) + list(old or []):
        try:
            keep = COUNT_DAYS if r['kind'] == 'count' else DAYS
            key = (r['kind'], _act._brand(r['outlet']), re.sub(r'\W+', '', r['headline'].lower())[:80])
            if key in seen or now - _at(r) > timedelta(days=keep) or r['kind'] not in LABEL:
                continue
            seen.add(key)
            out.append(r)
        except Exception:
            continue
    out.sort(key=lambda r: r['date'], reverse=True)
    return out[:60]


def merge_attacks(old, new, now=None):
    """The week's reports of ships hit: this scan's, plus the ones an earlier scan kept. One per outlet and per story,
    as in hormuz_signal.attacks(). Without this, the week's total fell from 30 to 7 when Google refused one search."""
    now = now or datetime.now(timezone.utc)
    out, seen, texts = [], set(), set()
    for r in sorted(list(new or []) + list(old or []), key=lambda r: (not _hs._KNOWN.search(str(r.get('outlet') or '')), str(r.get('date') or ''))):
        try:
            key, text = _act._brand(r['outlet']), re.sub(r'\W+', '', r['headline'].lower())
            if key in seen or now - _at(r) > timedelta(days=DAYS) or (len(text) >= _hs.COPY_LEN and text in texts):
                continue
            seen.add(key)
            texts.add(text)
            out.append(r)
        except Exception:
            continue
    out.sort(key=lambda r: r['date'], reverse=True)
    out.sort(key=lambda r: not _hs._KNOWN.search(r['outlet']))
    return out


# ── The small store ──────────────────────────────────────────────────────
def _get(key):
    try:
        ok, val = _ui.redis_read(key)
        return val if ok else None
    except Exception:
        return None


def _put(key, value, days):
    url = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
    tok = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
    if not (url and tok):
        return False
    try:
        import requests
        r = requests.post('%s/set/%s' % (url, key), headers={'Authorization': 'Bearer %s' % tok, 'Content-Type': 'application/json'},
                          data=json.dumps(value, default=str), params={'EX': int(days * 86400)}, timeout=5)
        return r.status_code == 200
    except Exception as e:
        print('[Hormuz page] not saved: %s' % str(e)[:80])
        return False


def save_reports(articles, signal=None, now=None, get=None, put=None):
    """The Iran rhetoric scan calls this with the articles that it has already fetched. `signal` is not read any more:
    its list holds four attack reports, and the card needs the week's."""
    now = now or datetime.now(timezone.utc)
    get, put = get or _get, put or _put
    old = get(REPORTS_KEY) or {}
    hits = merge_attacks(old.get('attacks'), _hs.attacks(articles, now), now)
    rec = {'reports': merge(old.get('reports'), read_reports(articles, now), now), 'read_at': now.isoformat(), 'version': __version__,
           'attacks': hits[:120], 'attack_outlets': len(hits)}
    put(REPORTS_KEY, rec, COUNT_DAYS)
    return rec


def add_reports(articles, who='', now=None, get=None, put=None):
    """Other scans that already read about the strait call this with their own articles: the shared RSS list
    (it has a search for the strait), Qatar, and the commodity tracker. No new search. It keeps the rest of the
    record, the scan time included, as the Iran scan left it, and it writes only when there is something new. It never raises."""
    try:
        now = now or datetime.now(timezone.utc)
        new, hits = read_reports(articles, now), _hs.attacks(articles, now)
        if not new and not hits:
            named = [x for x in articles or [] if isinstance(x, dict) and re.search(r'hormuz', str(x.get('title') or ''), re.I)]
            week = [x for x in named if (_lv.when(x) or now - timedelta(days=99)) >= now - timedelta(days=DAYS)]
            print('[Hormuz page] %s: no report about the strait. %d headline(s) name it, %d from this week' % (who or 'scan', len(named), len(week)))
            return 0
        rec = (get or _get)(REPORTS_KEY) or {}
        old = rec.get('reports') or []
        both = merge(old, new, now)
        kept = merge_attacks(rec.get('attacks'), [], now)
        week = merge_attacks(rec.get('attacks'), hits, now)
        added = max(0, len(both) - len(merge(old, [], now))) + max(0, len(week) - len(kept))
        if added:
            (put or _put)(REPORTS_KEY, dict(rec, reports=both, attacks=week[:120], attack_outlets=len(week)), COUNT_DAYS)
        print('[Hormuz page] %s: %d new report(s) about the strait' % (who or 'scan', added))
        return added
    except Exception as e:
        print('[Hormuz page] %s: reports skipped: %s' % (who or 'scan', str(e)[:80]))
        return 0


# ── The count ────────────────────────────────────────────────────────────
def _day(iso):
    d = date.fromisoformat(str(iso)[:10])
    return '%s %d' % (d.strftime('%b'), d.day)


def _num(x):
    return '%d' % round(x) if x >= 10 else ('%.1f' % x).rstrip('0').rstrip('.')


def count(ships=None, now=None, get=None):
    """{'state': 'fresh' | 'old' | 'missing', ...}. A number is given only when the state is 'fresh'."""
    now, get = now or datetime.now(timezone.utc), get or _get
    try:
        s = _hs._ships() if ships is None else ships
    except Exception as e:
        print('[Hormuz page] ship count not read: %s' % str(e)[:80])
        s = {}
    if not (s or {}).get('latest_date') or s.get('ratio_pct') is None:
        s = get(LAST_COUNT_KEY) or {}
    try:
        age = (now.date() - date.fromisoformat(s['latest_date'])).days
        s['ratio_pct'] + s['avg_7d'] + s['baseline_avg']
    except Exception:
        return {'state': 'missing', 'counted_to': None}
    out = {'counted_to': s['latest_date'], 'age_days': age, 'source': 'IMF PortWatch', 'source_url': 'https://portwatch.imf.org/'}
    if age > _hs.COUNT_MAX_AGE:
        return dict(out, state='old')
    return dict(out, state='fresh', share_pct=s['ratio_pct'], ships_a_day=s['avg_7d'], normal_a_day=s['baseline_avg'],
                tankers_a_day=s.get('avg_7d_tanker'), since=s.get('standing_since'), step=s.get('step_change'))


def remember_count(ships=None, put=None):
    """Keep the last count and its date, so that the card can name the date when the count stops."""
    try:
        s = _hs._ships() if ships is None else ships
        if s.get('latest_date') and s.get('ratio_pct') is not None:
            keep = ('latest_date', 'ratio_pct', 'avg_7d', 'baseline_avg', 'avg_7d_tanker', 'standing_since', 'step_change')
            return (put or _put)(LAST_COUNT_KEY, {k: s.get(k) for k in keep}, 365)
    except Exception as e:
        print('[Hormuz page] last count not kept: %s' % str(e)[:80])
    return False


def _count_words(c):
    """(emoji, first line, text)"""
    if c['state'] == 'missing':
        return '⚪', 'NO SHIP COUNT NOW', 'The ship count did not load. This card shows no number until it does.'
    if c['state'] == 'old':
        return '⚪', 'SHIP COUNT IS OLD', 'The last ship count is for the week to %s. It is too old to show as the number for today.' % _day(c['counted_to'])
    pct = c['share_pct']
    emoji = '🔴' if pct < 25 else '🟠' if pct < 50 else '🟡' if pct < 75 else '🟢'
    top = '%s OF NORMAL SHIP TRAFFIC' % ('%d%%' % pct if pct >= 1 else 'LESS THAN 1%')
    ships = _num(c['ships_a_day'])
    text = 'About %s ship%s a day crossed the strait in the week to %s. The 2025 average was about %s a day.' % (ships, '' if ships == '1' else 's', _day(c['counted_to']), _num(c['normal_a_day']))
    if c.get('step') == 'rise':
        text += ' Traffic doubled compared with the four weeks before.'
    elif c.get('step') == 'drop':
        text += ' Traffic fell by half or more compared with the four weeks before.'
    elif c.get('since') and pct < 75:
        text += ' Traffic has been at about this level since %s.' % _day(c['since'])
    return emoji, top, text + ' This count misses ships that hide their position, so the real number is higher.'


# ── What the reports add up to ───────────────────────────────────────────
def _groups(reports):
    """{(kind, by): one row for each outlet, newest first}"""
    out = {}
    for r in reports:
        g = out.setdefault((r['kind'], r['by']), [])
        if _act._brand(r['outlet']) not in [_act._brand(x['outlet']) for x in g]:
            g.append(r)
    return out


def _outlets(n):
    return 'One outlet' if n == 1 else '%d outlets' % n


def news(rec, c, now=None):
    """(text, rows, read) for the card."""
    now = now or datetime.now(timezone.utc)
    rec = rec if isinstance(rec, dict) else {}
    try:
        read_at = datetime.fromisoformat(rec['read_at'])
    except Exception:
        return 'The news about the strait is not read yet. It loads with the next scan.', [], False
    if now - read_at > timedelta(days=READ_MAX_AGE):
        return 'The news about the strait was last read on %s. This card shows no reports until the next scan.' % _day(read_at.date().isoformat()), [], False
    reports = merge(rec.get('reports'), [], now)
    groups = _groups(reports)
    sure = {}
    for (kind, by), rows in groups.items():
        if kind in ('open', 'closed') and len(rows) >= 2 and any(r['own'] for r in rows):
            sure[(kind, by)] = len(rows)
    said = []
    word = {'open': 'open', 'closed': 'closed'}
    both = ('open', '') in sure and ('closed', '') in sure
    if both:
        said.append('Outlets disagree. %s report this week that the strait is open, and %s report that it is closed.' % (_outlets(sure[('open', '')]), _outlets(sure[('closed', '')])))
    for kind in ('open', 'closed'):
        if (kind, '') in sure and not both:
            said.append('%s report this week that the strait is %s.' % (_outlets(sure[(kind, '')]), word[kind]))
        for by in ('Iran', 'The US'):
            if (kind, by) in sure:
                said.append('%s says that the strait is %s (%d outlets).' % (by, word[kind], sure[(kind, by)]))
    if not said:
        said.append('No two outlets reported this week that the strait opened or closed.')
    if any(k == 'open' for k, _ in sure) and c['state'] == 'fresh' and c['share_pct'] < 50:
        said.append('The ship count does not show an opening yet. It is about a week behind.')
    shown = []
    for r in reports:
        if r['kind'] in ('open', 'closed') and (r['kind'], r['by']) not in sure:
            continue                                   # one outlet, or no outlet with its own date
        shown.append(r)
    hit = merge_attacks(rec.get('attacks'), [], now)
    if len(hit) >= 2:
        # The best-known outlet's report, and the newest one if it is another. The outlets report several attacks, not
        # one, so the row gives the week's total in its label and never as "and N more outlets" for one headline.
        newest = max(hit, key=lambda r: r['date'])
        rows = [hit[0]] + ([newest] if newest['date'][:10] > hit[0]['date'][:10] else [])
        for i, r in enumerate(rows):
            shown.append(dict(r, kind='attack', by='', url=_ui._sf._safe_url(r.get('url')), first=i == 0,
                              label='%s, %d outlets this week' % (LABEL['attack'], len(hit)) if i == 0 else LABEL['attack']))
    order = {'open': 0, 'closed': 0, 'count': 1, 'limits': 2, 'attack': 2, 'down': 3, 'up': 3}
    picked, per, brands = [], {}, set()
    for r in sorted(shown, key=lambda r: (order[r['kind']], not r.get('first', True), not r.get('own', True), -_at(r).timestamp())):
        b = (r['kind'], _act._brand(r['outlet']))
        if per.get(r['kind'], 0) >= 2 or b in brands or len(picked) >= SHOWN:
            continue
        per[r['kind']] = per.get(r['kind'], 0) + 1
        brands.add(b)
        picked.append({'kind': r['kind'], 'label': r.get('label') or LABEL[r['kind']], 'headline': r['headline'], 'outlet': r['outlet'], 'url': r.get('url') or '',
                       'date': r['date'], 'day': _day(_at(r).date().isoformat()), 
                       # Only "open" and "closed" are one claim that many outlets can share.
                       'more_outlets': len(groups.get((r['kind'], r['by']), [1])) - 1 if r['kind'] in ('open', 'closed') else 0})
    return ' '.join(said), picked, True


_MEMO = {'at': 0.0, 'rec': None}


def _saved_reports():
    """One read of the store every five minutes at most."""
    if _MEMO['rec'] is not None and time.time() - _MEMO['at'] < 300:
        return _MEMO['rec']
    rec = _get(REPORTS_KEY)
    if rec:
        _MEMO.update(at=time.time(), rec=rec)
    return rec or {}


def view(now=None, ships=None, rec=None, get=None):
    """The hormuz_status block of the Iran page. Every number comes from the count."""
    now = now or datetime.now(timezone.utc)
    c = count(ships, now, get)
    emoji, top, text = _count_words(c)
    said, rows, read = news(_saved_reports() if rec is None else rec, c, now)
    fresh = c['state'] == 'fresh'
    return {
        'success': True, 'version': __version__,
        'status': {'fresh': 'counted', 'old': 'count_old', 'missing': 'no_count'}[c['state']],
        'emoji': emoji, 'status_text': top, 'status_detail': text,
        'traffic_level_pct': c['share_pct'] if fresh else None,
        'count': c, 'news_text': said, 'news_read': read, 'reports': rows,
        # The page that was live before Dec 28 2026 reads these two.
        'insurance_status': '', 'key_facts': {'current_estimate': ('%s ships a day, week to %s' % (_num(c['ships_a_day']), _day(c['counted_to']))) if fresh else 'no ship count now'},
        'live_tracker_url': 'https://www.marinetraffic.com/en/ais/home/centerx:56.3/centery:26.5/zoom:9',
        'last_updated': now.isoformat(),
    }
