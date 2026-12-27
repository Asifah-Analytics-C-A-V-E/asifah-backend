"""
leader_voices.py -- Asifah Analytics -- SHARED MODULE
v1.0.0 -- 27 December 2026.
The same file on the Middle East, Western Hemisphere, Asia and Europe backends.

WHO SAID WHAT, WHEN, AND WHERE WE READ IT.

The leaders whose words can move a market, read from the articles a tracker has
ALREADY fetched. No extra scans. One feed is added: the US Federal Reserve's own
free list of speeches, one request inside the US scan.

  us      Donald Trump; Federal Reserve chair
  iran    Revolutionary Guards, the speaker of parliament and the supreme leader,
          on Hormuz and oil
  yemen   Houthi military spokesman, on Red Sea shipping and Gulf oil
  china   commerce ministry, on rare earths and export controls
  russia  Vladimir Putin, on gas and oil

WHAT COUNTS AS A STATEMENT
  The headline must say that THIS person said it: "Putin says ...",
  "..., says Putin", "Putin: ...", or an entry in the speaker's own feed.
  A story ABOUT a leader does not count. "Trump envoy says ..." is the envoy.
  "House votes to tighten chip rules" is nobody's statement.
  It must carry a date, be 7 days old at most, and be about the market topic.

WHAT A READER SEES
  Quotation marks only round words the headline itself puts in quotation marks,
  next to one speaker. Everything else is shown as the outlet's headline.

WHAT IT NEVER DOES
  It never touches a country's level or score, and it never predicts a price.
  The market's move that day is added on the Middle East backend
  (leader_voices_api.py), always with the note that other news moves prices too.

Every function fails quietly: this must never stop a scan.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import html
import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests

VERSION = '1.0.0'
WINDOW_DAYS = 7
KEEP_PER_TOPIC = 6
SHOWN = 220
KEY = 'leadervoice:v1:%s'
TTL = 9 * 86400
FED_SPEECHES = 'https://www.federalreserve.gov/feeds/speeches.xml'

_URL = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')


# ── The speakers ────────────────────────────────────────────────────────
# `names`: (name as headlines write it, who we show). The first match wins, so a
#   person comes before the body they speak for. A name that holds only for part
#   of the calendar carries from / until dates: a new office holder is one line.
# `titles`: words that may stand between the name and the verb.
# `topics`: (id, label a reader sees, market id or None, words to look for).
_GUARDS = "Iran's Revolutionary Guards"
_LEADER = "Mojtaba Khamenei, Iran's supreme leader"
NO_OFFICE = '(the headline names no office)'
_IRAN = 'Iran ' + NO_OFFICE
_CHINA = 'China ' + NO_OFFICE

VOICES = {
    'trump': {
        'tracker': 'us', 'country': 'us', 'name': 'Donald Trump', 'role': 'US president', 'page': 'rhetoric-us.html',
        'names': [('donald trump', 'Donald Trump'), ('trump', 'Donald Trump')],
        'topics': [
            ('trump_on_iran', 'Iran', 'brent', r'iran\w*|tehran|hormuz|khamenei'),
            ('trump_on_oil', 'Oil prices', 'brent', r'oil|opec\+?|gasoline|gas prices|crude|petroleum|drill(?:ing)?'),
            ('trump_on_fed', 'The Fed and interest rates', 'us10y', r"fed|fed's|federal reserve|warsh|interest rates?|rate cuts?|rate hikes?|lower rates"),
            ('trump_on_tariffs', 'Tariffs', 'sp500', r'tariffs?|section 232|section 301|trade (?:deal|war)|levy|levies'),
            ('trump_on_china', 'China', 'sp500', r'china|chinese|beijing|xi|taiwan|rare earths?|chips?|semiconductors?'),
            ('trump_on_russia_ukraine', 'Russia and Ukraine', 'eugas', r'russian?|ukrainian?|ukraine|putin|zelensky\w*|kyiv|moscow|nato'),
            ('trump_on_saudi', 'Saudi Arabia', 'brent', r'saudi\w*|riyadh|mbs|bin salman'),
            ('trump_on_mexico', 'Mexico', None, r'mexic\w+|sheinbaum'),
            ('trump_on_cuba', 'Cuba', None, r'cuban?|havana'),
            ('trump_on_greenland', 'Greenland', None, r'greenland\w*|denmark|danish'),
            ('trump_on_companies', 'Named companies', None, r'boeing|apple|nvidia|intel|tesla|pfizer|drugmakers?|pharma\w*|big tech|automakers?|oil companies'),
        ]},
    'fed_chair': {
        'tracker': 'us', 'country': 'us', 'name': 'Kevin Warsh', 'role': 'Chair of the US Federal Reserve', 'page': 'rhetoric-us.html',
        'names': [('kevin warsh', 'Kevin Warsh'), ('warsh', 'Kevin Warsh')],
        'topics': [('fed_rates', 'Interest rates and the economy', 'us10y',
                    r'rates?|inflation|fed|economy|economic|monetary|policy|jobs|labou?r market|balance sheet|prices|dollar|tariffs?|hikes?|cuts?|growth')]},
    'iran_guards': {
        'tracker': 'iran', 'country': 'iran', 'name': "Iran's Revolutionary Guards, Speaker Ghalibaf and the supreme leader",
        'role': 'They decide and announce what passes through the Strait of Hormuz', 'page': 'rhetoric-iran.html',
        'names': [("iran's supreme leader", _LEADER), ('iranian supreme leader', _LEADER), ('iran supreme leader', _LEADER), ('mojtaba khamenei', _LEADER),
                  ('mohammad bagher ghalibaf', 'Mohammad Bagher Ghalibaf, speaker of parliament'), ('ghalibaf', 'Mohammad Bagher Ghalibaf, speaker of parliament'),
                  ('qalibaf', 'Mohammad Bagher Ghalibaf, speaker of parliament'), ('irgc', _GUARDS), ("iran's guards", _GUARDS), ('iran guards', _GUARDS),
                  ('iranian guards', _GUARDS), ('revolutionary guards', _GUARDS), ('revolutionary guard corps', _GUARDS), ('revolutionary guard', _GUARDS),
                  ('iran', _IRAN), ('tehran', _IRAN)],
        'titles': r'navy|naval|force|forces|commander|chief|spokes(?:man|person|woman)|general|corps|(?:-|–)?aligned',
        'topics': [('iran_hormuz', 'The Strait of Hormuz and oil', 'brent',
                    r'hormuz|strait|tankers?|oil|vessels?|ships?|shipping|blockade|crude|gulf (?:exports?|waters)')]},
    'houthis': {
        'tracker': 'yemen', 'country': 'yemen', 'name': 'Yahya Saree', 'role': 'Houthi military spokesman', 'page': 'rhetoric-yemen.html',
        'names': [('yahya saree', 'Yahya Saree'), ("yahya sare'e", 'Yahya Saree'), ('yahya sarea', 'Yahya Saree'), ('yahya saria', 'Yahya Saree'), ('saree', 'Yahya Saree'),
                  ('houthi military spokesman', 'Yahya Saree'), ('houthi military spokesperson', 'Yahya Saree'),
                  ('houthi rebels', 'The Houthis'), ("yemen's houthis", 'The Houthis'), ('houthis', 'The Houthis')],
        'titles': r'military|spokes(?:man|person)|group|movement|rebels',
        'topics': [('houthi_shipping', 'Red Sea shipping and Gulf oil', 'brent',
                    r'red sea|bab[ -]?(?:al|el)[ -]?mand[ae]b|ships?|shipping|vessels?|tankers?|oil|aramco|saudi\w*|jazan|jizan|yanbu|gas plant|refiner(?:y|ies)|ports?|blockade')]},
    'china_commerce': {
        'tracker': 'china', 'country': 'china', 'name': "China's commerce ministry", 'role': 'It announces export controls, rare earths included', 'page': 'rhetoric-china.html',
        'names': [("china's commerce ministry", "China's commerce ministry"), ("china's ministry of commerce", "China's commerce ministry"),
                  ('chinese commerce ministry', "China's commerce ministry"), ('mofcom', "China's commerce ministry"),
                  ('wang wentao', "Wang Wentao, China's commerce minister"), ('china', _CHINA), ('beijing', _CHINA)],
        'titles': r'spokes(?:man|person|woman)|ministry|minister|commerce',
        'topics': [('china_rare_earths', 'Rare earths and export controls', 'rare_earths',
                    r'rare[- ]earths?|critical minerals?|export (?:controls?|curbs?|bans?|restrictions?)|countermeasures?|gallium|germanium|antimony|graphite|chips?|semiconductors?|trade truce|entity list|unreliable entit\w+')]},
    'putin': {
        'tracker': 'russia', 'country': 'russia', 'name': 'Vladimir Putin', 'role': "Russia's president", 'page': 'rhetoric-russia.html',
        'names': [('vladimir putin', 'Vladimir Putin'), ('putin', 'Vladimir Putin')],
        'topics': [('putin_gas', 'Gas and pipelines', 'eugas', r"gas|lng|pipelines?|nord stream|turk ?stream|gazprom|power of siberia"),
                   ('putin_oil', 'Oil and energy', 'brent', r'oil|opec\+?|energy|fuel|refiner(?:y|ies)|diesel|petrol')]},
}


# ── Reading one headline ────────────────────────────────────────────────
_SAYS = (r"says|said|say|warns?|warned|threatens?|threatened|vows?|vowed|claims?|claimed|announces?|announced|declares?|declared|insists?|insisted"
         r"|promises|promised|pledges|pledged|denies|deny|denied|hints?|hinted|signals?|signal(?:l)?ed|suggests?|suggested|reiterates?|reiterated|repeats|repeated"
         r"|urges?|urged|demands?|demanded|calls (?:for|on)|called (?:for|on)|tells?|told|rejects?|rejected|dismiss(?:es|ed)?|downplays?|downplayed|plays down|played down"
         r"|rules? out|ruled out|boasts?|boasted|floats?|floated|muses?|mused|predicts?|predicted|confirms?|confirmed|blasts|slams|praises|hails|posts|posted|writes|wrote|adds|added|asks|reports?|reported|refuses to say")
# "Trump told to ...", "Putin accused of ...": the verb is about the person, not by them.
_PASSIVE = re.compile(r"^\s*(?:said to\b|(?:told|warned|urged|asked|threatened|claimed|dismissed|rejected|reported)\s+(?:to|by|of|over|about|after|with|as|in|for|on)\b(?!\s+(?:truth|x\b)))", re.I)
_BETWEEN = r"(?:\s+(?:again|also|now|still|just|publicly|repeatedly|falsely|once|himself|today|yesterday|later|and\s+[A-Z][\w'’-]+|(?:in|on|at|during|via)\s+(?:[\w'’-]+\s+){0,3}?[\w'’-]+)){0,2}"
_OFFICE = (r"(?:the|us|u\.s\.|american|russian?|iranian|iran's|iran’s|russia's|russia’s|chinese|houthi|yemen's|yemen’s|president|president-elect|presidential|fed|federal reserve|"
           r"fed's|fed’s|chair|chairman|parliament|speaker|minister|commerce|military|spokesman|spokesperson|navy)")
_SKIP = re.compile(r"\?\s*$|^\s*(?:why|how|what|opinion|analysis|explainer|explained|fact[- ]check|factbox|timeline|watch live|podcast|review|editorial|letters?)\b"
                   r"|\b(?:years? ago|anniversary|book|documentary|parody|satire|deepfake|fake)\b|\b(?:19\d\d|20(?:0\d|1\d|2[0-5]))\b", re.I)
_QUOTE = re.compile(r"[“\"]([^“”\"]{6,200})[”\"]|(?<![\w’'])[‘']([^‘’]{6,200}?)[’'](?!\w)")


def _norm(text):
    return re.sub(r'\s+', ' ', html.unescape(str(text or ''))).strip()


def _name_rx(name):
    return re.escape(name).replace("'", "['’]").replace(r'\ ', r'\s+')


def headline(article):
    """(headline without the outlet, outlet)."""
    title = _norm(re.sub(r'<[^>]+>', ' ', str(article.get('title') or '')))
    src = article.get('source')
    src = _norm(src.get('name') if isinstance(src, dict) else src)
    m = re.match(r'^(.{15,}?)\s+[-–|]\s+([^-–|]{2,45})$', title)
    # Some trackers name the search or "RSS" as the source. Neither is an outlet.
    query = bool(re.search(r'[+%=]|\bwhen:|^(?:rss|gnews|google ?news|gdelt|newsapi|brave|feed|news|web|unknown)$', src, re.I))
    feed = (not src) or query or re.search(r'google|gnews|^rss/|^gdelt|^newsapi|^brave|news$', src, re.I)
    if m and (feed or m.group(2).lower() == src.lower() or m.group(2).lower() in src.lower()):
        title, tail = m.group(1), m.group(2).strip()
        src = tail if feed else src
    elif query or not src:
        host = re.match(r'https?://(?:www\.)?([^/:?#]+)', str(article.get('url') or article.get('link') or ''))
        src = '' if not host or 'news.google.' in host.group(1) else host.group(1)
    src = re.sub(r'^(?:rss|gdelt|newsapi|brave)/|\s*\(via google news\)', '', src, flags=re.I)
    return title.strip(), src.strip() or 'Source not named'


def when(article):
    """The article's own date in UTC, or None. An undated story never counts."""
    raw = str(article.get('publishedAt') or article.get('published') or '').strip()
    if not raw:
        return None
    dt = None
    for read in (lambda s: datetime.fromisoformat(s.replace('Z', '+00:00')), parsedate_to_datetime,
                 lambda s: datetime.strptime(s[:15], '%Y%m%dT%H%M%S'), lambda s: datetime.strptime(s[:14], '%Y%m%d%H%M%S')):
        try:
            dt = read(raw)
            break
        except Exception:
            continue
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def said_by(title, names, titles=None):
    """Who the headline says is speaking, from `names`, or None.

    names: [(name, who to show), ...]. Whole words only: 'xi' is not in 'bauxite'."""
    t = _norm(title)
    if not t or _SKIP.search(t):
        return None
    extra = r'(?:\s+(?:%s)){0,3}' % titles if titles else ''
    for name, who in names:
        n = r"(?<![\w'’-])" + _name_rx(name) + extra
        if NO_OFFICE in who:
            # A country's name alone must be the subject: "envoy to Iran says" is not Iran.
            n = r"(?:(?<=^)|(?<=\bas )|(?<=\bafter )|(?<=\bwhile )|(?<=\band )|(?<=[;:,] ))" + _name_rx(name)
        # "Putin says ..."
        for m in re.finditer(n + r"(?P<gap>%s)\s+(?P<verb>(?:%s)\b)" % (_BETWEEN, _SAYS), t, re.I):
            if not _PASSIVE.match(t[m.start('verb'):]):
                return who
        # "Putin: ..."  "Putin on gas: ..."
        if re.search(r"^(?:%s\s+){0,4}%s(?:\s+on\s+(?:[\w'’-]+\s*){1,3})?:\s+\S" % (_OFFICE, n), t, re.I):
            return who
        # "..., says Putin"   "...: Putin"   "..., according to Putin"
        end = r"(?:%s\s+){0,4}%s\s*[.!]?$" % (_OFFICE, n)
        if re.search(r"(?:[,”\"'’]\s*(?:says|said|warns|claims|insists|vows|according to)|:|\s[-–])\s+" + end, t, re.I):
            return who
    return None


def own_quote(title, names):
    """The words the headline puts in quotation marks, or None.
    None too when a second speaker is quoted in the same headline."""
    t = _norm(title)
    found = [(a or b).strip() for a, b in _QUOTE.findall(t)]
    found = [q for q in found if len(q.split()) >= 3]
    if len(found) != 1:
        return None
    outside = t.replace(found[0], ' ')
    if len(re.findall(r'\b(?:%s)\b' % _SAYS, outside, re.I)) > 1:
        return None
    return found[0].strip(' ,.')


def _latin(t):
    letters = [c for c in t if c.isalpha()]
    return bool(letters) and sum(c.isascii() for c in letters) / len(letters) > 0.85


def _tokens(t):
    return {w for w in re.findall(r"[a-z0-9]{3,}", t.lower()) if w not in ('the', 'and', 'for', 'that', 'with', 'says', 'said', 'will', 'over', 'after')}


def _same(a, b):
    x, y = _tokens(a), _tokens(b)
    return bool(x and y) and len(x & y) / float(min(len(x), len(y))) >= 0.6


def read(voice_id, articles, now=None):
    """[{topic, who, headline, quote, source, url, date, outlets}, ...], newest first."""
    now = now or datetime.now(timezone.utc)
    v = VOICES[voice_id]
    topics = [(tid, re.compile(r"(?<![\w-])(?:%s)(?![\w])" % rx, re.I)) for tid, _, _, rx in v['topics']]
    out = []
    for a in articles or []:
        try:
            at = when(a)
            if at is None or at > now + timedelta(hours=3) or now - at > timedelta(days=WINDOW_DAYS):
                continue
            title, outlet = headline(a)
            if not title or len(title) > 400 or not _latin(title):
                continue
            who = a.get('_own_voice') if a.get('_own_voice') else said_by(title, v['names'], v.get('titles'))
            if not who:
                continue
            topic = v['topics'][0][0] if a.get('_own_voice') else next((tid for tid, rx in topics if rx.search(title)), None)
            if not topic:
                continue
            row = {'topic': topic, 'who': who, 'headline': title[:SHOWN], 'quote': own_quote(title, v['names']),
                   'source': outlet[:60], 'url': str(a.get('url') or a.get('link') or ''), 'date': at.isoformat(), 'outlets': 1,
                   'kind': 'own_feed' if a.get('_own_voice') else 'reported'}
            twin = next((o for o in out if o['topic'] == topic and abs((datetime.fromisoformat(o['date']) - at).total_seconds()) < 36 * 3600
                         and _same(o['headline'], title)), None)
            if twin:
                if outlet.lower() not in twin['_seen']:
                    twin['_seen'].add(outlet.lower())
                    twin['outlets'] += 1
                # Keep the earliest date, and the version that carries the words themselves.
                first = min(twin['date'], row['date'])
                if row['quote'] and not twin['quote']:
                    twin.update({k: row[k] for k in ('headline', 'quote', 'source', 'url', 'who')})
                twin['date'] = first
                continue
            row['_seen'] = {outlet.lower()}
            out.append(row)
        except Exception:
            continue
    for o in out:
        o.pop('_seen', None)
    out.sort(key=lambda o: o['date'], reverse=True)
    return out


# ── Store ───────────────────────────────────────────────────────────────
def _get(key):
    if not (_URL and _TOKEN):
        return None
    try:
        r = requests.get('%s/get/%s' % (_URL, key), headers={'Authorization': 'Bearer %s' % _TOKEN}, timeout=6)
        res = r.json().get('result') if r.status_code == 200 else None
        return json.loads(res) if res else None
    except Exception:
        return None


def _set(key, value, ttl=TTL):
    if not (_URL and _TOKEN):
        return False
    try:
        r = requests.post('%s/set/%s' % (_URL, key), headers={'Authorization': 'Bearer %s' % _TOKEN},
                          data=json.dumps(value, ensure_ascii=False).encode('utf-8'), params={'EX': int(ttl)}, timeout=8)
        return r.status_code == 200
    except Exception:
        return False


def merge(old, new, now=None):
    """This scan's statements plus the ones already stored this week."""
    now = now or datetime.now(timezone.utc)
    rows = []
    for r in list(new) + [o for o in (old or []) if isinstance(o, dict)]:
        try:
            if now - datetime.fromisoformat(r['date']) > timedelta(days=WINDOW_DAYS):
                continue
        except Exception:
            continue
        twin = next((x for x in rows if x['topic'] == r['topic'] and (x['url'] == r['url'] or _same(x['headline'], r['headline']))), None)
        if twin:
            twin['outlets'] = max(twin['outlets'], r.get('outlets', 1))
            twin['date'] = min(twin['date'], r['date'])
            continue
        rows.append(dict(r))
    rows.sort(key=lambda o: o['date'], reverse=True)
    kept, per = [], {}
    for r in rows:
        day = (r['topic'], r['date'][:10])
        # At most two a day on one topic, so one busy day does not push the week out.
        if per.get(r['topic'], 0) >= KEEP_PER_TOPIC or per.get(day, 0) >= 2:
            continue
        per[r['topic']] = per.get(r['topic'], 0) + 1
        per[day] = per.get(day, 0) + 1
        kept.append(r)
    return kept


def _fed_feed():
    """The Fed's own list of speeches: 'Warsh, Title of the speech'. Free, no key."""
    try:
        r = requests.get(FED_SPEECHES, timeout=12, headers={'User-Agent': 'Mozilla/5.0 (compatible; AsifahAnalytics/1.0)'})
        if r.status_code != 200:
            print('[Leader voices] Fed speeches: HTTP %s' % r.status_code)
            return []
        return fed_items(r.content)
    except Exception as e:
        print('[Leader voices] Fed speeches: %s' % str(e)[:80])
        return []


def fed_items(xml):
    out = []
    last = VOICES['fed_chair']['name'].split()[-1]
    for it in ET.fromstring(xml).iter('item'):
        title = _norm(it.findtext('title'))
        if not title.lower().startswith(last.lower() + ','):
            continue                      # other Fed officials speak for themselves
        about = _norm(it.findtext('description'))
        out.append({'title': 'Speech: %s' % title.split(',', 1)[1].strip(), 'description': about, 'url': (it.findtext('link') or '').strip(),
                    'publishedAt': (it.findtext('pubDate') or '').strip(), 'source': {'name': 'Federal Reserve'}, '_own_voice': VOICES['fed_chair']['name']})
    return out


def run(tracker, articles):
    """Called once inside a tracker's own scan, with the articles it already has.
    'commodities' is the commodity scan: market news names every speaker, so it reads all of them."""
    done = {}
    for vid, v in VOICES.items():
        if tracker not in (v['tracker'], 'commodities'):
            continue
        try:
            pool = list(articles or [])
            if not pool:
                continue                  # an empty fetch is an outage, not a quiet week
            if vid == 'fed_chair' and tracker == 'us':
                pool += _fed_feed()
            old = _get(KEY % vid) or {}
            rows = merge(old.get('statements'), read(vid, pool))
            scans = dict(old.get('scans') or {})
            scans[tracker] = {'at': datetime.now(timezone.utc).isoformat(), 'stories': len(pool)}
            _set(KEY % vid, {'voice': vid, 'version': VERSION, 'statements': rows, 'scans': scans})
            done[vid] = len(rows)
        except Exception as e:
            print('[Leader voices] %s skipped: %s' % (vid, str(e)[:100]))
    if done:
        print('[Leader voices] %s: %s' % (tracker, ', '.join('%s %d this week' % kv for kv in done.items())))
    return done
