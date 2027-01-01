"""
l4_memory.py -- Asifah Analytics -- SHARED MODULE (the same file on every backend that has it)
v1.0.0 -- 1 January 2027

A CONFIRMED L4 DOES NOT FALL BECAUSE ONE SCAN LOST THE STORY.

On Jan 1 2027 Pakistan went from L4 to L3 eight hours after five outlets had confirmed an attack.
Nothing had changed there. The next scan did not find the stories again. war_floor.py could keep
such an L4 for 48 hours, but only Mali used that. Now all 13 countries at war do.

WHAT IS KEPT (both)
  * An attack inside the country that two or more outlets report as the same event
    (confirmed_act.py), while the page reads L4 or higher.
  * It is strong enough for L4: two outlets say that it killed ten or more people, or two of its
    headlines read L4 by the country's own rule. An act that the country's own rule found (a city
    falls, a salvo lands) counts as well.

WHAT ENDS IT, before the 48 hours are over
  1. A CORRECTION on two outlets: it was an accident, the report is withdrawn, or the toll is now
     under ten. One side's denial is not a correction.
  2. A PEACE on two outlets, newer than the attack.
  3. A CHANGED RULE: the record keeps a fingerprint of the country's own rule for L4. When that
     rule changes, the memory starts empty.
war_floor.rest() holds the record and the clock. This file only reads headlines.

No fetch, no AI call. On any error nothing is kept, and the newest scan decides.
"""

import ast
import hashlib
import inspect
import re
import textwrap
from datetime import timedelta

__version__ = '1.0.0'

TITLES = 8                      # headlines of the event that the record keeps, to know it again
VOID_DAYS = 7                   # a corrected event does not come back while its old reports are in the news
WINDOW_HOURS = 72

# ── Ten or more people killed ─────────────────────────────────────────────
_TEN = r"(?:1\d|[2-9]\d|[1-9]\d\d|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|dezenas de|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ]\w+)?|(?:a |two )?dozens?|scores|hundreds)(?![\w,.%-]*\d)(?!-|%)"
_SOME = r"(?:(?:at least|more than|over|nearly|almost|about|around|some|up to|as many as|au moins|plus de|al menos|pelo menos|mais de) )?"
_NOT_DEAD = r"(?:injur\w*|wound\w*|hurt|attacks?|hostages?|missing|others|percent|years?|days?|months?|weeks?|hours?|km|houses?|homes|vehicles?|trucks?|locations?|sites?|targets?|bless\w+|drones?|missiles?|rockets?)"
_FIGHTERS = r"(?:militants?|terrorists?|insurgents?|jihadis?t?s?|fighters?|gunmen|bandits?|rebels?|extremists?|khawarij|terroristes?|djihadistes?)"
_KILLED_TEN = re.compile(
    r"\b(?:kill(?:s|ed|ing)?|massacre[sd]?|behead(?:s|ed)?|slaughter(?:s|ed)?|gun(?:s|ned)? down|shot dead|claims?(?= (?:at least |over |more than )?\S+ (?:more )?lives)|leaves?|tue|tuent|tué|fait|mata|matam|mataram|decapita|decapitam|decapitaram) (?:off )?" + _SOME + _TEN + r"(?! (?:(?!and\b|as\b|in\b|at\b)\w+ )?(?:" + _NOT_DEAD + r"|" + _FIGHTERS + r")\b)"
    r"|\b" + _TEN + r" (?:(?!" + _NOT_DEAD + r"\b|" + _FIGHTERS + r"\b)[\w'-]+ ){0,4}?(?:killed|dead|die|died|slain|massacred|martyred|beheaded|slaughtered|gunned down|shot dead|lose their lives|tu[ée]e?s|morts|décapité\w*|mort[oa]s|decapitad[oa]s)\b"
    r"|\bdeath toll\b(?: \w+){0,6}? (?:to|at|hits|reaches|passes) " + _SOME + _TEN, re.I)
_A_TOTAL = re.compile(r"\b(?:this|last|past) (?:year|month|decade)\b|\bin (?:20\d\d|january|february|march|april|may|june|july|august|september|october|november|december|(?:\w+|\d+) (?:weeks|months|years))\b|\bso far\b|\bsince\b", re.I)


def ten_killed(headline):
    """True when the headline says that ten or more people were killed. Dead fighters whom an army
    killed do not count, and neither does a year's total."""
    h = ' '.join(str(headline or '').replace('\u2019', "'").split())
    return bool(_KILLED_TEN.search(h) and not _A_TOTAL.search(h))


# ── A correction ──────────────────────────────────────────────────────────
_FIX = re.compile(
    r"\b(?:was|were|is)(?: not|n't) (?:an? |the )?(?:\w+ ){0,2}?(?:attacks?|ambush|air ?strikes?|strikes?|bomb\w*|terror\w*)\b|\bnot (?:an? )(?:\w+ )?(?:attack|ambush|air ?strike|strike|bombing)\b"
    r"|\b(?:was|were|caused by|blamed on|due to|turns? out to be|turned out to be|found to be|ruled|called|reveal\w*|est|était|provoquée? par) (?:an? |un |une )?(?:[\w'-]+ ){0,3}?(?:accident(?:al|ally|el(?:le)?)?|gas (?:leak|blast|explosion)|misfire|friendly fire)\b"
    r"|\b(?:retract(?:s|ed|ion|ing)?|withdr(?:aws?|ew|awn) (?:\w+ ){0,2}?(?:reports?|claims?|stor(?:y|ies))|walks? back|walked back|backtracks?|corrects? (?:\w+ ){0,3}?(?:reports?|tolls?|claims?|stor(?:y|ies))|correction:|corrected:|rectificatif)"
    r"|\b(?:reports?|claims?|stor(?:y|ies)|news|video)\b(?: of [\w' -]{3,60}?)? (?:was|were|is|are|proves?|proved|turns? out(?: to be)?) (?:false|untrue|wrong|fake|unfounded|a hoax|incorrect|mistaken)\b"
    r"|\b(?:did not happen|never happened|did not take place|never took place|misreported|wrongly reported|false (?:report|alarm)s?)\b", re.I)
_TOLL_CUT = re.compile(r"\b(?:death )?toll\b(?: \w+){0,6}? (?:revised|lowered|cut|corrected|reduced|amended|revu|ramené)(?: down| à la baisse)?(?: \w+){0,2}? (?:to|à) (\w+)|\b(?:revises?|lowers?|cuts?|corrects?|reduces?|amends?) (?:the |its )?(?:\w+ ){0,3}?(?:death )?toll\b(?: \w+){0,4}? to (\w+)", re.I)
_ONE_SIDE = re.compile(r"\b(?:den(?:y|ies|ied|ying)|reject\w*|dismiss\w*|refut\w*|disput\w*|dément\w*|rejette\w*)\b", re.I)
_NO_ACCIDENT = re.compile(r"\b(?:not|no|n't|never|hardly) (?:an? |the )?(?:\w+ )?accident", re.I)
_SMALL = {w: i for i, w in enumerate('zero one two three four five six seven eight nine'.split())}
_SMALL.update({'no': 0, 'un': 1, 'deux': 2, 'trois': 3, 'quatre': 4, 'cinq': 5, 'sept': 7, 'huit': 8, 'neuf': 9})


def corrects(headline, by_toll=True):
    """True when the headline takes an attack back. by_toll: the event is kept for its ten dead, so a
    toll under ten takes it back too."""
    h = ' '.join(str(headline or '').replace('\u2019', "'").split())
    m = _TOLL_CUT.search(h)
    if m:                                       # a new number: under ten, or the event stands
        w = (m.group(1) or m.group(2) or '').lower()
        n = int(w) if w.isdigit() else _SMALL.get(w)
        return bool(by_toll and n is not None and n < 10)
    return bool(_FIX.search(h) and not _ONE_SIDE.search(h) and not _NO_ACCIDENT.search(h))


def _brand_of(a):
    import confirmed_act as c
    o = c._publisher(a)
    return c._brand(o) if o and not c._SOCIAL.search(o) and not o.startswith('@') and not c._SOCIAL.search(' '.join(str(a.get(k) or '') for k in ('source_type', 'feed_type', 'platform', 'kind'))) else ''


def _head(a):
    import confirmed_act as c
    import evidence_rules
    return c._fold(evidence_rules.headline_of(a))


def _names_it(headline, item, slug):
    """A correction names the event by a place or a number that the kept reports have."""
    import confirmed_act as c
    e = c._event(headline, slug)
    for t in item.get('titles') or [item.get('title') or '']:
        k = c._event(t, slug)
        if e['towns'] and k['towns'] and not e['towns'] & k['towns']:
            continue                            # the same toll in another town is another event
        if e['towns'] & k['towns'] or {n for n in e['n'] & k['n'] if n >= 5} or len(e['words'] & k['words']) >= 2:
            return True
    return False


def corrected(item, articles, slug, now):
    """The headline that takes the kept event back, on two outlets, or ''."""
    import confirmed_act as c
    born, found = item.get('first') or item.get('published'), {}
    for a in articles or []:
        if not isinstance(a, dict) or not a.get('title'):
            continue
        t, when, brand = _head(a), c._when(a), _brand_of(a)
        if not brand or not when or now - when > timedelta(hours=WINDOW_HOURS) or (born and when.isoformat() < born and when < _time(born)):
            continue
        if corrects(t, item.get('why') != 'rule') and c._rx(slug)['named'].search(t) and _names_it(t, item, slug):
            found.setdefault(brand, t)
    return next(iter(found.values())) if len(found) >= 2 else ''


def _time(s):
    from datetime import datetime, timezone
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


# ── The attack to keep ────────────────────────────────────────────────────
def _read_l4(result):
    """The headlines that the tracker's own rule reads at L4 or higher, as its result lists them."""
    out, todo, n = set(), [result], 0
    while todo and n < 20000:
        x, n = todo.pop(), n + 1
        if isinstance(x, dict):
            lv = x.get('level')
            if isinstance(lv, int) and not isinstance(lv, bool) and lv >= 4 and isinstance(x.get('title'), str):
                out.add(_key(x['title']))
            todo.extend(v for k, v in x.items() if isinstance(v, (dict, list)) and k not in ('level_gate', 'level_act', 'level_explainer', 'war_floor'))
        elif isinstance(x, list):
            todo.extend(v for v in x if isinstance(v, (dict, list)))
    return {k for k in out if len(k) >= 20}


def _key(title):
    return re.sub(r"[\W_]+", '', str(title or '').lower())[:60]


def pick(articles, slug, now, own=None, reads=None, result=None, void=None):
    """The attack that holds L4 by itself, as a small record, or None.
      own     an act that the country's own rule found, in the form of level_gate.apply(act=...)
      reads   the level that the country's own rule gives to one headline
      result  the tracker's result, which lists the headlines that it reads at L4
      void    an event that two outlets took back: it is not kept again"""
    import confirmed_act as c
    rows, seen = [], set()
    for a in articles or []:
        if not isinstance(a, dict) or not a.get('title'):
            continue
        brand, t, when = _brand_of(a), _head(a), c._when(a)
        if not brand or not when or (brand, t.lower()) in seen or now - when > timedelta(days=c.WINDOW_DAYS) or when - now > timedelta(days=1):
            continue
        seen.add((brand, t.lower()))
        rows.append((t, brand, when, a))
    if isinstance(own, dict) and own.get('title') and len(own.get('outlets') or []) >= 2:
        k = _key(c._fold(own['title']))
        r = next((r for r in rows if k and (_key(r[0]).startswith(k[:40]) or k.startswith(_key(r[0])[:40]))), None)
        if r:
            return dict(_item([r], r, 'rule', now, own['title'], own.get('url')), titles=[r[0][:200]] + [c._fold(t)[:200] for t in own.get('titles') or []][:TITLES - 1])
    if slug not in c._P:
        return None
    gone = [c._event(t, slug) for t in (void or {}).get('titles') or []]
    acts = [(t, b, w, a, c._event(t, slug)) for t, b, w, a in rows if c.is_act(t) and c.inside(t, slug)]
    at_four, best = _read_l4(result) if result else set(), None
    for i, r in enumerate(acts):
        group = [r] + [q for j, q in enumerate(acts) if j != i and c._same(r[4], q[4]) and abs(r[2] - q[2]) <= timedelta(days=c.SAME_EVENT_DAYS)]
        if len({q[1] for q in group}) < 2 or any(c._same(r[4], g) for g in gone):
            continue
        ten = {q[1] for q in group if ten_killed(q[0])}
        rule = {q[1] for q in group if (reads and _level(reads, q[0]) >= 4) or _key(q[0]) in at_four}
        why = 'ten' if len(ten) >= 2 else 'rule' if len(rule) >= 2 else ''
        if why and (best is None or len({q[1] for q in group}) > best[0]):
            best = (len({q[1] for q in group}), group, why)
    if not best:
        return None
    strong = [q for q in best[1] if best[2] != 'ten' or ten_killed(q[0])]
    return _item(best[1], max(strong, key=lambda q: q[2]), best[2], now)


def phrases(*ladders):
    """reads for a tracker whose rule is {level: [phrases]}: the highest level of a phrase in the headline."""
    rows = [(lv, str(p).lower()) for d in ladders for lv, words in d.items() if isinstance(lv, int) and lv >= 4 for p in words]

    def reads(title):
        t = str(title or '').lower()
        return max((lv for lv, p in rows if p in t), default=0)
    return reads


def _level(reads, title):
    try:
        return int(reads(title) or 0)
    except Exception:
        return 0


def _item(group, lead, why, now, title=None, url=None):
    import confirmed_act as c
    a = lead[3]
    return {'title': str(title or a.get('title') or '')[:240], 'url': url or a.get('url') or a.get('link') or '', 'source': c._publisher(a), 'language': str(a.get('language') or 'en')[:2],
            'published': min(lead[2], now).isoformat(), 'first': min(q[2] for q in group).isoformat(), 'titles': [q[0][:200] for q in group][:TITLES], 'why': why}


# ── The country's own rule, as a fingerprint ──────────────────────────────
def _code(text):
    """Code without its comments and docstrings: a note that changes is not a rule that changes."""
    tree = ast.parse(text)
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], 'value', None), ast.Constant):
            n.body = n.body[1:] or [ast.Pass()]
    return ast.dump(tree)


def _flat(x):
    if hasattr(x, 'pattern') and hasattr(x, 'flags'):
        return '/%s/%s' % (x.pattern, x.flags)
    if isinstance(x, dict):
        return '{%s}' % ','.join('%s:%s' % (k, v) for k, v in sorted((_flat(k), _flat(v)) for k, v in x.items()))
    if isinstance(x, (set, frozenset)):
        return '<%s>' % ','.join(sorted(_flat(v) for v in x))
    if isinstance(x, (list, tuple)):
        return '[%s]' % ','.join(_flat(v) for v in x)
    if inspect.ismodule(x) or inspect.isfunction(x):
        text = inspect.getsource(x)
        try:
            return _code(textwrap.dedent(text))
        except SyntaxError:                     # a lambda inside a list: its line, without the spaces
            return ''.join(text.split())
    return repr(x)


def fingerprint(parts):
    """Eight letters for the country's own rule for L4: its word lists, patterns, functions or files."""
    return hashlib.md5('|'.join(_flat(p) for p in parts or ()).encode('utf-8')).hexdigest()[:8]
