"""
rhetoric_pattern.py -- Asifah Analytics -- SHARED MODULE (the same file on the
Middle East and Europe backends; Asia, Africa and the Americas may copy it as is)
v1.0.1 -- 24 December 2026 (a normal scan's health note no longer blocks a lift; warnings are not called threats)

NEIGHBOR NEWS COUNTS ONLY WHEN IT IS AIMED AT THE COUNTRY.

Rachel's rule (Dec 24 2026): "keep in mind these are called RHETORIC trackers,
and part of what we monitor is spoken (or social posted) rhetoric, especially
from bad actors like the Houthis. If we track a pattern - more violent threats
against Saudi or more frequent, or coordinated rhetoric with Iran, etc., that
could be enough for a flag in the pages, and even a level rise."

What this file does (the rule is written out in SCORING_NOTES.md):
  * finds STATEMENTS by one actor aimed at one country -- threats, warnings,
    ultimatums -- in the headline and description, never in the publisher's
    name (evidence_rules.match_text / headline_of);
  * counts each statement once, however many outlets carry it; the actor's own
    channel (Telegram, its TV station) can be the only source of a statement;
  * keeps acts apart from words: "Houthis fire missiles at Riyadh" is an act and
    the tracker's own act rules score it; this file counts words only;
  * compares this week with the actor's own earlier baseline toward that
    country (a daily record in Redis, about 30 days), on three tests:
    frequency, severity, and coordination with an ally (the Houthis echoing Iran);
  * returns a flag -- none, watch or pattern -- with the statements, the
    baseline and a page line (Minto order, ASD-STE100 Simplified English);
  * a pattern may lift the country to L3 AT MOST. L4 and up still need an act
    carried by two outlets this week. Without 7 days of history it says so and
    lifts nothing.

PUBLIC API
    read(articles, actor, target, ally=None, now=None, store=None, record=True)  -> dict
    read_target(articles, target, pairs, now=None, store=None, record=True)    -> dict
    apply_lift(result, rp, tracker, level_keys=('theatre_level',), ladder=None, name=None) -> result
`actor` / `target` are ids in ACTORS / TARGETS below, or dicts of the same shape.
Fails open: on any error it returns flag 'none' and changes no level.

No paid data. No new fetch: it reads the articles the tracker already has.
One Redis GET and one SET per actor-country pair per scan.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import hashlib
import json
import os
import re
from datetime import datetime, timezone, timedelta

try:
    import evidence_rules as _ER
except Exception:          # pragma: no cover -- every backend ships evidence_rules
    _ER = None

__version__ = '1.0.2'

WINDOW_DAYS = 7            # "this week", the house scan window
BASELINE_DAYS = 30         # how far back the record goes
MIN_HISTORY_DAYS = 7       # baseline days needed before a pattern can be called
MAX_LIFT = 3               # a pattern of words can lift a country to L3, never higher
MERGE_HOURS = 48           # copies of one statement fall within two days
KEY_PREFIX = 'rhetoric_pattern:v1:'

# ── WHO SPEAKS ─────────────────────────────────────────────────────────────
# names: words that name the actor in a sentence. channels: the actor's own
# outlets (Telegram channels, TV, news agency); a post there is the actor
# speaking even when the post does not name it. not_names: phrases that look
# like the actor but are not it speaking ("Iran-backed Houthis").
ACTORS = {
    'houthis': {
        'name': 'the Houthis', 'adj': 'Houthi',
        'names': ['houthi', 'houthis', 'ansar allah', 'ansarallah', 'ansarullah', 'yahya saree', 'saree',
                  'al-houthi', 'bukhaiti', 'yemeni armed forces',
                  '\u0627\u0644\u062d\u0648\u062b\u064a', '\u0623\u0646\u0635\u0627\u0631 \u0627\u0644\u0644\u0647',
                  '\u0627\u0646\u0635\u0627\u0631 \u0627\u0644\u0644\u0647', '\u064a\u062d\u064a\u0649 \u0633\u0631\u064a\u0639'],
        'channels': ['army21ye', 'almasirah', 'al-masirah', 'masirahtv', 'sabanew', 'saba.ye'],
        'not_names': [],
    },
    'iran': {
        'name': 'Iran', 'adj': 'Iranian',
        'names': ['iran', 'iranian', 'tehran', 'irgc', 'revolutionary guard', 'quds force', 'khamenei',
                  'araghchi', 'pezeshkian', '\u0625\u064a\u0631\u0627\u0646', '\u0627\u064a\u0631\u0627\u0646',
                  '\u0627\u0644\u062d\u0631\u0633 \u0627\u0644\u062b\u0648\u0631\u064a', '\u062e\u0627\u0645\u0646\u0626\u064a',
                  '\u0627\u06cc\u0631\u0627\u0646', '\u0633\u067e\u0627\u0647'],
        'channels': ['presstv', 'press tv', 'tasnim', 'farsnews', 'fars news', 'irna', 'mehrnews', 'mehr news',
                     'khamenei.ir', 'sepahnews'],
        'not_names': [r"iran(?:ian)?[\s-]+(?:backed|aligned|allied|supported|sponsored|funded|armed)",
                      r"iran'?s\s+(?:proxies|allies|proxy)"],
    },
    'hizballah': {
        'name': 'Hizballah', 'adj': 'Hizballah',
        'names': ['hizballah', 'hezbollah', 'hizbullah', 'hizbollah', 'naim qassem', 'qassem',
                  'islamic resistance in lebanon', '\u062d\u0632\u0628 \u0627\u0644\u0644\u0647',
                  '\u0646\u0639\u064a\u0645 \u0642\u0627\u0633\u0645'],
        'channels': ['almanar', 'al-manar', 'manarnews'],
        'not_names': [],
    },
}

# ── WHO IS AIMED AT ────────────────────────────────────────────────────────
TARGETS = {
    'saudi_arabia': {'name': 'Saudi Arabia',
                     'names': ['saudi', 'saudis', 'saudi arabia', 'riyadh', 'jeddah', 'aramco', 'mohammed bin salman',
                               'jizan', 'jazan', 'abha', 'yanbu', 'najran', 'the kingdom',
                               '\u0627\u0644\u0633\u0639\u0648\u062f\u064a\u0629', '\u0627\u0644\u0633\u0639\u0648\u062f\u064a',
                               '\u0627\u0644\u0631\u064a\u0627\u0636', '\u062c\u062f\u0629', '\u0623\u0631\u0627\u0645\u0643\u0648',
                               '\u062c\u064a\u0632\u0627\u0646', '\u062c\u0627\u0632\u0627\u0646']},
    'israel': {'name': 'Israel',
               'names': ['israel', 'israeli', 'israelis', 'tel aviv', 'haifa', 'eilat', 'zionist', 'netanyahu',
                         'eisenkot', 'idf', '\u0625\u0633\u0631\u0627\u0626\u064a\u0644', '\u0627\u0633\u0631\u0627\u0626\u064a\u0644',
                         '\u0627\u0644\u0635\u0647\u064a\u0648\u0646\u064a', '\u062a\u0644 \u0623\u0628\u064a\u0628',
                         '\u062d\u064a\u0641\u0627', '\u0625\u064a\u0644\u0627\u062a', '\u05d9\u05e9\u05e8\u05d0\u05dc']},
    'egypt': {'name': 'Egypt',
              'names': ['egypt', 'egyptian', 'egyptians', 'cairo', 'sisi', 'el-sisi', 'suez',
                        '\u0645\u0635\u0631', '\u0627\u0644\u0642\u0627\u0647\u0631\u0629', '\u0627\u0644\u0633\u064a\u0633\u064a']},
    'oman': {'name': 'Oman',
             'names': ['oman', 'omani', 'muscat', 'salalah', 'duqm', 'musandam',
                       '\u0633\u0644\u0637\u0646\u0629 \u0639\u0645\u0627\u0646', '\u0645\u0633\u0642\u0637',
                       '\u0635\u0644\u0627\u0644\u0629', '\u0627\u0644\u062f\u0642\u0645']},
    'uae': {'name': 'the UAE',
            'names': ['uae', 'emirates', 'emirati', 'abu dhabi', 'dubai', '\u0627\u0644\u0625\u0645\u0627\u0631\u0627\u062a']},
}

# ── WORDS, BY SEVERITY ─────────────────────────────────────────────────────
# 3 = a violent or specific threat; 2 = a threat; 1 = a warning or hostile words.
_SEV3 = re.compile(
    r"(?<![a-z0-9])(?:legitimate targets?|(?:will|would|shall|going to|ready to|prepared to)\s+(?:\w+\s+){0,2}"
    r"(?:strike|target|hit|attack|bomb|burn|destroy|wipe|annihilate|obliterate|flatten)|"
    r"threat\w*\s+to\s+(?:\w+\s+){0,2}(?:strike|target|hit|attack|bomb|burn|destroy|wipe|close|block)|"
    r"vow\w*\s+to\s+(?:\w+\s+){0,2}(?:strike|target|hit|attack|destroy|burn)|evacuate|evacuation warning|"
    r"pay (?:a|the) (?:heavy |high )?price|pay dearly|no (?:safe|secure) place|ultimatum|"
    r"\u0647\u062f\u0641 \u0645\u0634\u0631\u0648\u0639|\u0623\u0647\u062f\u0627\u0641 \u0645\u0634\u0631\u0648\u0639\u0629|"
    r"\u0633\u0646\u0633\u062a\u0647\u062f\u0641|\u0633\u0646\u0636\u0631\u0628|\u0625\u062e\u0644\u0627\u0621)(?![a-z0-9])")
_SEV2 = re.compile(
    r"(?<![a-z0-9])(?:threat\w*|vow\w*\s+(?:to\s+)?(?:retaliat\w*|revenge|respond|response)|will respond|"
    r"retaliat\w*|red lines?|grave consequences|dire consequences|serious consequences|warn\w* of (?:a )?"
    r"(?:response|retaliation|consequences|escalation|war)|"
    r"\u064a\u0647\u062f\u062f|\u062a\u0647\u062f\u064a\u062f|\u0646\u062d\u0630\u0631|\u0633\u0646\u0631\u062f)(?![a-z0-9])")
_SEV1 = re.compile(
    r"(?<![a-z0-9])(?:warn\w*|condemn\w*|denounc\w*|accus\w*|blam\w*|demand\w*|aggression|"
    r"\u064a\u062d\u0630\u0631|\u062a\u062d\u0630\u064a\u0631|\u064a\u062f\u064a\u0646)(?![a-z0-9])")
# A speaker marker after the actor's name: "..., the Houthis said".
_SAYS = re.compile(r"(?<![a-z0-9])(?:say|says|said|statement|spokesman|spokesperson|leader|chief|official|"
                   r"tells|told|according to)(?![a-z0-9])")
# Coordination in the sentence itself: the actor speaks with its ally.
_COORD = re.compile(r"(?<![a-z0-9])(?:axis of resistance|in coordination with|coordinated with|jointly|joint "
                    r"(?:statement|operation|warning)|resistance axis|\u0645\u062d\u0648\u0631 \u0627\u0644\u0645\u0642\u0627\u0648\u0645\u0629)"
                    r"(?![a-z0-9])")
_SENT = re.compile(r'(?<=[.!?\u061f])\s+|\n+|\s+[\u2014\u2013]\s+')
_STOP = {'that', 'this', 'with', 'from', 'have', 'will', 'would', 'their', 'they', 'them', 'said', 'says', 'after',
         'over', 'into', 'about', 'amid', 'against', 'which', 'were', 'been', 'what', 'when', 'than', 'also', 'more',
         'news', 'report', 'reports', 'video', 'watch', 'live', 'update', 'breaking', 'today', 'yesterday', 'week'}


# ── text helpers ───────────────────────────────────────────────────────────
def _spec(x, table):
    if isinstance(x, dict):
        return x
    return table.get(str(x)) or {'name': str(x).replace('_', ' ').title(), 'names': [str(x).replace('_', ' ')]}


def _norm(text):
    return ' '.join(str(text or '').lower().replace('\u2019', "'").split())


def _positions(names, text):
    """Start offsets of every name in text (whole words for Latin names)."""
    out = []
    for n in names or ():
        n = n.lower()
        if not n:
            continue
        if re.match(r'^[\x00-\x7f]+$', n):
            last = re.split(r'[^a-z0-9]+', n.strip())[-1]
            tail = r"(?:s|i|is|ian|ians|'s)?(?![a-z0-9])" if len(last) >= 4 else r"(?![a-z0-9])"
            for m in re.finditer(r'(?<![a-z0-9])' + re.escape(n) + tail, text):
                out.append(m.start())
        else:
            i = text.find(n)
            while i >= 0:
                out.append(i)
                i = text.find(n, i + 1)
    return sorted(out)


def _strip_not_names(spec, text):
    for rx in spec.get('not_names') or ():
        text = re.sub(rx, lambda m: ' ' * len(m.group(0)), text)
    return text


def _severity(sent):
    """(severity, position of the first threat word) or (0, -1)."""
    for lv, rx in ((3, _SEV3), (2, _SEV2), (1, _SEV1)):
        m = rx.search(sent)
        if m:
            first = min([r.search(sent).start() for r in (_SEV3, _SEV2, _SEV1) if r.search(sent)])
            return lv, first
    return 0, -1


def _tokens(text, drop=()):
    words = re.findall(r"[a-z\u0600-\u06ff\u0590-\u05ff]{4,}", text)
    drop = set(drop)
    return sorted({w[:7] for w in words if w not in _STOP and w[:7] not in drop})


def _name_words(*specs):
    return {w[:7] for sp in specs for n in sp.get('names') or () for w in re.split(r'[^a-z\u0600-\u06ff\u0590-\u05ff]+', n.lower()) if w}


def _similar(a, b):
    a, b = set(a), set(b)
    if not a or not b:
        return False
    if a == b:
        return True
    inter = len(a & b)
    if inter < 2:
        return False
    return inter / len(a | b) >= 0.3 or (min(len(a), len(b)) >= 3 and inter / min(len(a), len(b)) >= 0.5) \
        or inter >= 5


def _when(a, now):
    for f in ('published', 'publishedAt', 'published_at', 'pubDate', 'date', 'seendate'):
        v = a.get(f)
        if not v:
            continue
        t = str(v).strip()
        try:
            d = datetime.fromisoformat(t.replace('Z', '+00:00'))
        except ValueError:
            try:
                if re.match(r'^\d{8}T\d{6}Z$', t):
                    d = datetime.strptime(t, '%Y%m%dT%H%M%SZ')
                else:
                    from email.utils import parsedate_to_datetime
                    d = parsedate_to_datetime(t)
            except Exception:
                continue
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    return None


def _outlet(a):
    if _ER is not None:
        try:
            return _ER.outlet_of(a)
        except Exception:
            pass
    return str(a.get('source') or 'unknown').lower()


def _texts(a):
    """(headline, sentences): the headline without the publisher's name, then the
    description's sentences. Long posts are read to 700 characters."""
    if _ER is not None:
        head = _ER.headline_of(a)
        body = _ER.match_text(a)[len(head):] if _ER.match_text(a).startswith(head) else _ER.match_text(a)
    else:
        head, body = str(a.get('title') or ''), str(a.get('description') or '')
    head = _norm(head)[:700]
    sents = [_norm(s) for s in _SENT.split(head) if s.strip()]
    sents += [_norm(s) for s in _SENT.split(str(body)[:700]) if s.strip()]
    return head, sents


def _own_channel(spec, a):
    hay = (_outlet(a) + ' ' + str(a.get('url') or a.get('link') or '') + ' ' + str(a.get('channel') or '')).lower()
    return any(c in hay for c in spec.get('channels') or ())


_PAST_RX = re.compile(r'(?<![a-z0-9])(?:anniversary|years ago|a year ago|in 20[01]\d|in 202[0-5]|back in)(?![a-z0-9])')


def _past(text):
    """The sentence tells of an earlier year (an anniversary, "in 2019")."""
    if _PAST_RX.search(text):
        return True
    try:
        from tracker_discipline import historical
        return bool(historical(text))
    except Exception:
        return False


# ── statements ─────────────────────────────────────────────────────────────
def statements(articles, actor, target, now=None):
    """Every statement by `actor` aimed at `target`, one row per copy.
    Words only: a sentence with no threat or warning word is not a statement."""
    a_spec, t_spec = _spec(actor, ACTORS), _spec(target, TARGETS)
    now = now or datetime.now(timezone.utc)
    rows = []
    for art in articles or []:
        if not isinstance(art, dict):
            continue
        try:
            head, sents = _texts(art)
        except Exception:
            continue
        own = _own_channel(a_spec, art)
        when = _when(art, now)
        for sent in sents:
            s = _strip_not_names(a_spec, sent)
            tpos = _positions(t_spec['names'], s)
            if not tpos:
                continue
            apos = _positions(a_spec['names'], s)
            if not apos and not own:
                continue
            sev, wpos = _severity(s)
            if not sev:
                continue
            # The actor must be the speaker: named before the threat word and
            # before the target, or tagged as speaking ("..., the Houthis said"),
            # or posting on its own channel. "Saudi Arabia warns the Houthis" is
            # not a Houthi statement.
            speaker = own or (apos and apos[0] < wpos and apos[0] <= tpos[0]) or any(
                _SAYS.search(s[p:p + 60]) for p in apos)
            if not speaker:
                continue
            if _past(s):
                continue
            rows.append({'sentence': s[:300], 'headline': head[:200], 'title': str(art.get('title') or '')[:200],
                         'url': art.get('url') or art.get('link') or '', 'outlet': _outlet(art), 'own_channel': own,
                         'severity': sev, 'coord_words': bool(_COORD.search(s)), 'when': when,
                         'tokens': _tokens(s, drop=_name_words(a_spec, t_spec))})
            break                       # one statement per article copy
    return rows


def merge(rows):
    """Copies of one statement become one statement. Two copies are the same
    statement when they fall within MERGE_HOURS and share most of their words."""
    out = []
    for r in sorted(rows, key=lambda x: x['when'] or datetime.max.replace(tzinfo=timezone.utc)):
        hit = None
        for s in out:
            close = (r['when'] is None or s['when'] is None
                     or abs((r['when'] - s['when']).total_seconds()) <= MERGE_HOURS * 3600)
            if close and (_similar(r['tokens'], s['tokens']) or r['headline'] == s['headline']):
                hit = s
                break
        if hit is None:
            out.append(dict(r, outlets={r['outlet']}, copies=1))
        else:
            hit['copies'] += 1
            hit['outlets'].add(r['outlet'])
            hit['severity'] = max(hit['severity'], r['severity'])
            hit['coord_words'] = hit['coord_words'] or r['coord_words']
            hit['own_channel'] = hit['own_channel'] or r['own_channel']
    for s in out:
        s['id'] = hashlib.sha1(' '.join(s['tokens']).encode('utf-8')).hexdigest()[:12]
    return out


# ── the record (Redis) ─────────────────────────────────────────────────────
class _Upstash:
    """The Upstash REST instance the trackers already use."""
    def __init__(self):
        self.url = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
        self.token = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')

    def ok(self):
        return bool(self.url and self.token)

    def get(self, key):
        import requests
        r = requests.get('%s/get/%s' % (self.url, key), headers={'Authorization': 'Bearer %s' % self.token}, timeout=5)
        raw = (r.json() or {}).get('result')
        return json.loads(raw) if raw else None

    def set(self, key, value, ttl):
        import requests
        requests.post('%s/set/%s?EX=%d' % (self.url, key, int(ttl)), data=json.dumps(value),
                      headers={'Authorization': 'Bearer %s' % self.token}, timeout=5)


def _day(d):
    return d.strftime('%Y-%m-%d')


def _update_record(rec, merged, now, record=True):
    """Add this scan's statements to the record (each once) and mark this
    week's days as read. Old days fall off after BASELINE_DAYS."""
    rec = rec if isinstance(rec, dict) else {}
    days = rec.get('days') if isinstance(rec.get('days'), dict) else {}
    covered = set(rec.get('covered') or [])
    if record:
        for i in range(WINDOW_DAYS + 1):
            covered.add(_day(now - timedelta(days=i)))
        for s in merged:
            d = _day(s['when'] or now)
            near = [x for k in (_day((s['when'] or now) + timedelta(days=j)) for j in (-2, -1, 0, 1, 2))
                    for x in days.get(k, [])]
            if any(x[0] == s['id'] or _similar(s['tokens'], x[3]) for x in near):
                continue
            days.setdefault(d, []).append([s['id'], s['severity'], int(bool(s.get('coordinated'))), s['tokens'][:12]])
    cut = _day(now - timedelta(days=BASELINE_DAYS))
    days = {k: v for k, v in days.items() if k >= cut}
    covered = sorted(c for c in covered if c >= cut)
    return {'v': 1, 'days': days, 'covered': covered, 'updated': now.isoformat()}


def _baseline(rec, now):
    """Statements per week, the strongest severity and the coordinated share in
    the days BEFORE this week, over the days the record actually read."""
    start, end = _day(now - timedelta(days=BASELINE_DAYS)), _day(now - timedelta(days=WINDOW_DAYS + 1))
    cov = [c for c in (rec.get('covered') or []) if start <= c <= end]
    rows = [x for k, v in (rec.get('days') or {}).items() if start <= k <= end for x in v]
    n = len(cov)
    per_week = round(len(rows) / n * 7, 1) if n else None
    return {'days': n, 'statements': len(rows), 'per_week': per_week,
            'max_severity': max([x[1] for x in rows] + [0]),
            'violent_per_week': round(sum(1 for x in rows if x[1] >= 3) / n * 7, 1) if n else None,
            'coordinated_per_week': round(sum(1 for x in rows if x[2]) / n * 7, 1) if n else None,
            'enough': n >= MIN_HISTORY_DAYS}


# ── the reading ────────────────────────────────────────────────────────────
def _empty(actor, target, why=''):
    return {'version': __version__, 'actor': actor, 'target': target, 'flag': 'none', 'lift': 0,
            'statements': [], 'count': 0, 'baseline': None, 'tests': {}, 'page_line': '', 'short_line': '',
            'note': why}


def read(articles, actor, target, ally=None, now=None, store=None, record=True):
    """One actor, one country. Returns the flag, the statements and a page line."""
    a_id = actor if isinstance(actor, str) else actor.get('id', 'actor')
    t_id = target if isinstance(target, str) else target.get('id', 'target')
    try:
        now = now or datetime.now(timezone.utc)
        a_spec, t_spec = _spec(actor, ACTORS), _spec(target, TARGETS)
        week_start = now - timedelta(days=WINDOW_DAYS)
        rows = [r for r in statements(articles, actor, target, now)
                if r['when'] is None or week_start <= r['when'] <= now + timedelta(hours=6)]
        merged = merge(rows)
        # Coordination: the sentence names the axis, or the ally made a matching
        # statement at the same country within three days (an echo).
        ally_rows = merge(statements(articles, ally, target, now)) if ally else []
        for s in merged:
            echo = next((x for x in ally_rows if _similar(s['tokens'], x['tokens']) and (
                s['when'] is None or x['when'] is None or abs((s['when'] - x['when']).total_seconds()) <= 72 * 3600)),
                None)
            s['coordinated'] = bool(s['coord_words'] or echo)
            s['coord_basis'] = 'axis words' if s['coord_words'] else ('echoes %s' % _spec(ally, ACTORS)['name']
                                                                      if echo else '')
        store = store if store is not None else _Upstash()
        key = '%s%s:%s' % (KEY_PREFIX, a_id, t_id)
        rec, readable = {}, False
        try:
            if store is not None and (not hasattr(store, 'ok') or store.ok()):
                rec = store.get(key) or {}
                readable = True
        except Exception as e:
            print('[Rhetoric pattern] %s: history read failed (%s)' % (key, str(e)[:80]))
        base = _baseline(rec, now)
        if readable:
            try:
                store.set(key, _update_record(rec, merged, now, record=record), ttl=(BASELINE_DAYS + 3) * 86400)
            except Exception as e:
                print('[Rhetoric pattern] %s: history write failed (%s)' % (key, str(e)[:80]))
        n = len(merged)
        violent = sum(1 for s in merged if s['severity'] >= 3)
        threats = sum(1 for s in merged if s['severity'] >= 2)
        coord = sum(1 for s in merged if s['coordinated'])
        tests = {}
        if base['enough']:
            pw = base['per_week'] or 0.0
            tests['frequency'] = n >= 3 and n >= 2 * pw + 1
            tests['severity'] = violent >= 2 and (base['max_severity'] < 3 or violent >= 2 * (base['violent_per_week'] or 0) + 1)
            tests['coordination'] = coord >= 2 and coord > 2 * (base['coordinated_per_week'] or 0)
            sharp = n >= 6 and n >= 4 * pw + 2
            met = sum(1 for v in tests.values() if v)
            flag = 'none' if n == 0 else ('pattern' if (n >= 3 and met >= 2) or sharp else 'watch')
        else:
            flag = 'none' if n == 0 else 'watch'
        lift = MAX_LIFT if flag == 'pattern' else 0
        out = {
            'version': __version__, 'actor': a_id, 'target': t_id, 'ally': ally if isinstance(ally, str) else None,
            'flag': flag, 'lift': lift, 'count': n, 'threats': threats, 'violent': violent, 'coordinated': coord,
            'copies': sum(s['copies'] for s in merged), 'history_readable': readable,
            'baseline': base, 'tests': tests,
            'statements': [{'id': s['id'], 'headline': s['headline'], 'title': s['title'], 'url': s['url'],
                            'outlet': s['outlet'], 'outlets': sorted(s['outlets'])[:8], 'copies': s['copies'],
                            'own_channel': s['own_channel'], 'severity': s['severity'],
                            'coordinated': s['coordinated'], 'coord_basis': s['coord_basis'],
                            'date': s['when'].isoformat() if s['when'] else None}
                           for s in sorted(merged, key=lambda s: (-s['severity'], -s['copies']))][:8],
        }
        out['page_line'], out['short_line'] = _lines(out, a_spec, t_spec, ally)
        return out
    except Exception as e:
        print('[Rhetoric pattern] %s -> %s skipped: %s' % (a_id, t_id, str(e)[:120]))
        return _empty(a_id, t_id, 'skipped: %s' % str(e)[:80])


def _cap(t):
    return t[:1].upper() + t[1:] if t else t


def _times(n, threats=None):
    """'3 separate threats', or, when some are only warnings or condemnations,
    '4 separate statements (2 threats, 2 warnings or condemnations)'."""
    if threats is None or threats >= n:
        return 'one separate threat' if n == 1 else '%d separate threats' % n
    if threats <= 0:
        return ('one warning or condemnation' if n == 1
                else '%d separate warnings or condemnations' % n)
    rest = n - threats
    return '%d separate statements (%s, %s)' % (
        n, 'one threat' if threats == 1 else '%d threats' % threats,
        'one warning or condemnation' if rest == 1 else '%d warnings or condemnations' % rest)


def _lines(r, a_spec, t_spec, ally):
    """(page_line, short_line). Minto order: the answer first, then the facts.
    ASD-STE100: short sentences, one idea in each, active voice, common words."""
    who, tgt, n = a_spec['name'], t_spec['name'], r['count']
    th = r.get('threats')
    noun = 'threats' if th is None or th >= n else 'hostile statements'
    if r['flag'] == 'none':
        return '', ''
    base = r['baseline'] or {}
    ally_adj = _spec(ally, ACTORS).get('adj', '') if ally else ''
    if r['flag'] == 'pattern':
        parts = ['%s %s against %s are rising.' % (_cap(a_spec.get('adj') or who), noun, tgt),
                 'This week, %s made %s.' % (who, _times(n, th)),
                 'Their usual rate is about %s a week.' % _fmt(base.get('per_week'))]
        if r['violent']:
            parts.append('%d of them are violent or name a target.' % r['violent'])
        if r['coordinated'] and ally_adj:
            parts.append('%d of them repeat %s words.' % (r['coordinated'], ally_adj))
        parts.append('This pattern lifts %s to L3. A higher level needs an attack that two outlets report.' % tgt)
        short = '%s %s against %s are rising (%s this week). This pattern lifts %s to L3.' % (
            _cap(a_spec.get('adj') or who), noun, tgt, _times(n, th), tgt)
        return ' '.join(parts), short
    first = '%s made %s against %s this week.' % (_cap(who), _times(n, th), tgt)
    if not r.get('history_readable'):
        tail = 'We cannot read the history now, so we cannot compare. These statements do not change the level.'
    elif not base.get('enough'):
        tail = ('We do not have enough history to compare yet (%d of %d days). These statements do not change the level.'
                % (base.get('days') or 0, MIN_HISTORY_DAYS))
    else:
        tail = 'Their usual rate is about %s a week. These statements do not change the level.' % _fmt(base.get('per_week'))
    return first + ' ' + tail, first + ' These statements do not change the level.'


def _fmt(x):
    if x is None:
        return 'unknown'
    return str(int(x)) if float(x).is_integer() else ('%.1f' % x)


def read_target(articles, target, pairs, now=None, store=None, record=True):
    """Several actors aimed at one country: pairs = [(actor, ally or None), ...].
    The flag and the lift are the strongest of the actors'."""
    now = now or datetime.now(timezone.utc)
    reads = [read(articles, a, target, ally=al, now=now, store=store, record=record) for a, al in pairs]
    order = {'none': 0, 'watch': 1, 'pattern': 2}
    top = max(reads, key=lambda r: (order.get(r['flag'], 0), r['count'])) if reads else _empty('', target)
    lit = [r for r in reads if r['flag'] != 'none']
    lit.sort(key=lambda r: (-order.get(r['flag'], 0), -r['count']))
    return {'version': __version__, 'target': target if isinstance(target, str) else target.get('id'),
            'flag': top['flag'], 'lift': max([r['lift'] for r in reads] + [0]),
            'page_line': ' '.join(r['page_line'] for r in lit if r['page_line']),
            'short_line': ' '.join(r['short_line'] for r in lit if r['short_line']),
            'actors': {r['actor']: r for r in reads}, 'lifted': False, 'checked_at': now.isoformat()}


def apply_lift(result, rp, tracker, level_keys=('theatre_level',), ladder=None, name=None):
    """Store the reading on the result and, when it is a pattern, lift the
    level to L3 at most. Call it AFTER level_gate.apply: the pattern is itself
    the "changing rhetoric" the gate asks for, measured against the actor's own
    baseline, so the gate must not hold it back. Never lowers a level. Fails open."""
    if not isinstance(result, dict) or not isinstance(rp, dict):
        return result
    try:
        keep = dict(rp)
        keep['actors'] = {k: dict(v, statements=(v.get('statements') or [])[:5])
                          for k, v in (rp.get('actors') or {}).items()}
        result['rhetoric_pattern'] = keep
        lift = min(MAX_LIFT, int(rp.get('lift') or 0))
        ex = result.get('level_explainer') if isinstance(result.get('level_explainer'), dict) else {}
        # scan_health.py leaves a note on EVERY scan (state 'current' on a normal
        # one). Stop only when it kept an older level or has no reading: a thin
        # scan must not lift on top of a level it did not measure.
        health = ex.get('scan_health') if isinstance(ex.get('scan_health'), dict) else {}
        if lift <= 0 or health.get('state') in ('kept', 'no_reading'):
            return result
        present = [k for k in level_keys if isinstance(result.get(k), (int, float)) and not isinstance(result.get(k), bool)]
        if not present:
            return result
        before = max(int(result[k]) for k in present)
        if before >= lift:
            return result
        for k in present:
            if int(result[k]) < lift:
                result[k] = lift
        keep['lifted'] = True
        keep['lifted_from'] = before
        basis = ('Lifted to L%d (it read L%d): a pattern of threats aimed at it. %s'
                 % (lift, before, rp.get('short_line') or ''))
        lg = result.get('level_gate')
        if isinstance(lg, dict):
            lg['level'] = max(int(lg.get('level') or 0), lift)
            lg['basis'] = (str(lg.get('basis') or '') + ' ' + basis).strip()
            lg['rhetoric_pattern_lift'] = {'from': before, 'to': lift}
        try:
            import level_gate
            if ladder is not None:
                level_gate._relabel(result, lift, ladder)
            top = next((s for r in (rp.get('actors') or {}).values() if r.get('flag') == 'pattern'
                        for s in r.get('statements') or []), None)
            head = None
            if top:
                head = level_gate._headline_of({'title': top.get('title'), 'url': top.get('url'), 'source': ''})
            result['level_explainer'] = dict(level_gate.explain(tracker, lift, basis, head, name=name),
                                             tracker=str(tracker), rhetoric_pattern=True)
        except Exception:
            pass
        try:                              # Dec 31 2026: no "baseline" text at L3 or higher
            import baseline_text
            result = baseline_text.fix(result, tracker, name=name)
        except Exception:
            pass
        print('[Rhetoric pattern] %s: L%d -> L%d (%s)' % (tracker, before, lift, (rp.get('short_line') or '')[:100]))
    except Exception as e:
        print('[Rhetoric pattern] %s: lift skipped (%s)' % (tracker, str(e)[:80]))
    return result
