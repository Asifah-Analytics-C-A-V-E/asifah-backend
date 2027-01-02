"""
israel_iran_war.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 1 January 2027

IS IRAN FIRING AT ISRAEL, AND IS ISRAEL STRIKING IRAN?

On the night of Jan 1 2027 Israel and the US struck Iran, and Iran fired missiles at Israel. Israel's page
read L4. Its L5 needed a count of ballistic alerts, but the public alerts do not name the weapon, so the
count was 0. And the page had no rule for Israel's own strikes on Iran.

TWO RULES, WITH A SWITCH FOR EACH
  1. FIRE (L5). Iran fires missiles at Israel now: two outlets' own stories, or one of them and a statement
     by the Israeli army on its own channel. L5 holds until 72 hours pass with no new report of Iranian fire.
  2. STRIKES (L4). Two outlets' own stories report large Israeli strikes on Iran (the strict reading of
     us_iran_state.py). L4 holds for 14 days after the last report.
  After the 72 hours, fire too holds L4 until day 14. A confirmed US-Iran ceasefire ends every L4 here.

WHAT DOES NOT COUNT
  Threats, plans, drills, old attacks, totals, fire at other countries, fire from Lebanon, Yemen or Iraq,
  Google links alone (Google can put a new date on an old story), and social posts, except the army's own.

It reads the articles and messages that the Israel scan already has, and a few free public feeds. It never
raises. Saved in Redis, so one scan is enough, and a scan that misses the news does not drop the level.
"""

import re
from datetime import datetime, timedelta, timezone

import us_iran_state as S

__version__ = '1.0.0'

FIRE_RULE = True                 # rule 1: Iranian missiles at Israel, L5
STRIKE_RULE = True               # rule 2: large Israeli strikes on Iran, L4. False takes this rule out.

KEY = 'israel:iran_war'
TTL = 30 * 86400
FIRE_HOURS = 72
L4_DAYS = 14
READ_DAYS = 3
ARMY = 'the Israeli army'
ARMY_CHANNELS = {'idfofficial'}  # checked Jan 1 2027. Other names that look like the army can belong to anyone.

_I = r"(?:iran|tehran|irgc|revolutionary guards?|islamic republic)"
_ISR = r"(?:israel(?!i)|(?:central|northern|southern) israel|tel aviv|jerusalem|haifa|be['\u2019]?er ?sheva|beersheba|dimona|eilat|ashdod|negev|israeli (?:cities|city|territory|towns?|soil|bases?|air ?bases?))"
_ROUND = r"(?:missiles?|barrages?|salvos?|volleys?|waves? of (?:\w+ )?(?:missiles|attacks))"
_AIM = r"(?:at|on|onto|toward|towards|against|into|across|over)"
_W = r"(?:[\w'\u2019-]+ ){0,%d}?"


def _rx(*p):
    return re.compile('|'.join(p), re.I)


# Present tense only: a headline of now. "Iran fired missiles at Israel" can look back, so it needs a word of time.
_FIRE = _rx(
    r"\b" + _I + r"(?:ian|['\u2019]s)? " + _W % 3 + r"(?:launch(?:es)?|fires?|unleash(?:es)?|rains?|lobs?|sends?|firing|launching|has (?:fired|launched)) " + _W % 6 + _ROUND + r"\b " + _W % 4 + _AIM + r" " + _W % 2 + _ISR + r"\b",
    r"\b" + _I + r" " + _W % 2 + r"(?:hits?|strikes?|targets?|pounds?|attacks?) " + _W % 2 + _ISR + r" " + _W % 3 + r"with " + _W % 3 + _ROUND + r"\b",
    r"\b(?:iranian|iran['\u2019]s) " + _W % 2 + _ROUND + r" " + _W % 2 + r"(?:hits?|strikes?|slams? into|lands? in|kills?|wounds?|injures?|pounds?|targets?|rains? (?:down )?on|(?:fired|launched) (?:at|toward|towards)) " + _W % 4 + _ISR + r"\b",
    r"\bmissiles? " + _W % 2 + r"(?:launched|fired) (?:from|by) " + _I + r" (?:at|toward|towards|against) " + _W % 4 + _ISR + r"\b",
    r"\bsirens? " + _W % 4 + _ISR + r" .*\b" + _I + r"(?:ian)? (?:launches|fires|missiles?|barrage)\b",
    r"\b" + _I + r" " + _W % 2 + r"(?:fired|launched) " + _W % 5 + _ROUND + r" " + _AIM + r" " + _W % 2 + _ISR + r"\b.*\b(?:overnight|tonight|today|this morning|minutes ago|hours ago)\b",
    # "Strikes on Iran live: Trump confirms, Tehran fires missiles" does not say at whom, so it does not count.
    r"(?:שיגור|ירי|מטחי?)(?: של)?(?: טילים)?(?: בליסטיים)? מאיראן (?:לעבר|ל)\s*(?:שטח )?ישראל",
    r"איראן (?:משגרת|יורה)(?: \S+){0,2}? טילים (?:\S+ ){0,2}?(?:לעבר |ל|אל |על )ישראל",
    r"إيران ت(?:طلق|قصف)(?: \S+){0,4}? (?:صواريخ|صاروخية|صاروخا)(?: \S+){0,3}? (?:باتجاه|على|نحو|تجاه)(?: \S+)? ?إسرائيل",
    r"إسرائيل \S* ?بعد رصد إطلاق صواريخ من إيران")
_NOT = _rx(
    r"\?", r"\b(?:why|how|what|whether|opinion|analysis|explainer|explained|timeline|review|history|lessons?|anniversar\w*|remember\w*|look(?:s|ing)? back|recall\w*|on this day|documentary|film|book)\b",
    r"\b(?:could|may|might|would|will|to (?:launch|fire)|if|unless|should|when|before|until|plans?|planning|prepar\w*|ready|readies|set to|poised|brac\w*|fear\w*|expect\w*|possib\w*|potential|likely|imminent|vows?|vowed|threat\w*|warn\w*|promis\w*|pledg\w*|urges?|able to|capable|capabilit\w*|within range)\b",
    r"\b(?:drills?|exercise|simulat\w*|test(?:s|ed|ing)?|unveil\w*|program(?:me)?|stockpiles?|arsenal|production)\b",
    r"\b(?:no|not|n['\u2019]t|never|den(?:y|ies|ied)|false\w*|fake|hoax|rumou?rs?|claims?|claimed|alleg\w*|unconfirmed|reportedly|(?<!non-)stops?|stopped|halts?|halted|ends|ended|paus\w*|ceasefire|truce)\b",
    r"\b20(?:1\d|2[0-6])\b", r"\b(?:january|february|march|april|may \d|june|july|august|september|october|november|december) (?:attack|war|strikes?|barrage)\b", r"\blast (?:year|month|week|spring|summer|june|march)\b", r"\b(?:during|from|in|since) the (?:\w+ )?war\b",
    r"\b(?:verbal|diplomatic|legal|cyber\w*|media|propaganda|words?|insults?|embassy|consulate|court|sanctions?|economy|oil|stocks?|markets?|investigat\w*|inquiry|probe|lawsuit|sues?|intelligence|spy|spies)\b",
    r"\b(?:iran-? ?backed|iran-? ?aligned|iran-? ?made|iranian-? ?made|iran-? ?supplied|houthis?|yemen\w*|hezbollah|hizbollah|hizballah|lebanon|hamas|gaza|militias?|iraqi)\b",
    r"אימון|תרגיל|איום|איימה|אם |בשנה|חשש|אפשרי|לא |תימן|לבנון",
    r"قد |ست|تهديد|تهدد|احتمال|مناور|تدريب|ذكرى|العام الماضي|لم |تنفي|اليمن|الحوثي|حزب الله|لبنان|هل ")
# "US and Israel launch joint attack on Iran, Tehran retaliates with missiles" does not name the target. It counts
# only when the headline or the outlet's own summary names an Israeli city, because Iran also fires at the Gulf.
_BACK = _rx(r"\b" + _I + r" (?:retaliates|responds|fires back|hits back|strikes back|answers) with " + _W % 3 + _ROUND + r"\b", r"\b" + _I + r" (?:launches|fires) " + _W % 3 + _ROUND + r"\b(?! " + _AIM + r"\b)")
_CITY = _rx(r"\b(?:tel aviv|jerusalem|haifa|be['\u2019]?er ?sheva|beersheba|eilat|ashdod|across israel)\b")
# "after US, Israel strikes" gives the reason, so the words after "after" are cut before _NOT reads the headline.
_REASON = _rx(r"\b(?:after|following|in (?:response|retaliation) (?:to|for)|as) .*$")
# The army's own words. It says "identified missiles launched from Iran toward the territory of the State of Israel".
_ARMY_SAYS = _rx(r"\b(?:identif(?:ied|ies)|detect(?:ed|s)) (?:\w+ ){0,3}?(?:missiles?|launches)(?: \w+){0,2}? from iran\b(?: \w+){0,8}? (?:israel|israeli)\b",
                 r"זיהה (?:\S+ ){0,2}?(?:טילים|שיגורי?ם?)(?: \S+){0,3}? מאיראן")


def fires(title, summary=''):
    """True when the headline says that Iran fires missiles at Israel now."""
    h = re.sub(r"\s+", ' ', str(title or '')).strip()
    m = _FIRE.search(h)
    if not m and _CITY.search('%s. %s' % (h, str(summary or '')[:400])):
        m = _BACK.search(h)
    if not m:
        return False
    # The reason after the event can hold any word. What stands before it, and in the event, must be clean.
    tail = _REASON.sub(' ', h[m.end():])
    return not _NOT.search(h[:m.end()] + tail)


def army_rows(messages, now):
    """The army's own statements of the last days, as reports of one outlet."""
    out = []
    for m in messages or []:
        try:
            chan = str(m.get('channel') or '').strip().lstrip('@').lower()
            if chan not in ARMY_CHANNELS:
                continue
            when = datetime.fromisoformat(str(m.get('published')).replace('Z', '+00:00'))
            when = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
            text = str(m.get('body') or m.get('title') or '')
            hit = _ARMY_SAYS.search(text)
            if hit and now - timedelta(days=READ_DAYS) <= when <= now + timedelta(minutes=10):
                out.append({'title': 'The army identified missiles launched from Iran toward Israel', 'outlet': ARMY, 'by': 'iran', 'own': True,
                            'when': min(when, now), 'url': str(m.get('url') or '')})
        except Exception:
            continue
    return out


def fire_rows(articles, now):
    """Reports of Iranian missiles at Israel, one for each outlet and headline."""
    out, seen = [], set()
    for a in articles or []:
        try:
            if not isinstance(a, dict) or S._sf._redated(a):
                continue
            head, outlet = S._named(a)
            if not head or not outlet or outlet == 'unknown' or S._H._SOCIAL.search(outlet) or S._H._SOCIAL.search(str(a.get('source') or '')) or a.get('channel'):
                continue
            when = S._sf._when(a, now)
            if when is None or when < now - timedelta(days=READ_DAYS) or when > now + timedelta(days=1) or not fires(head, a.get('description')):
                continue
            key = (re.sub(r'\W+', '', head.lower())[:90], S._who(outlet))
            if key not in seen:
                seen.add(key)
                link = S._sf._safe_url(str(a.get('url') or '').strip())
                out.append({'title': head[:160], 'outlet': outlet, 'url': link, 'when': min(when, now), 'by': 'iran', 'own': S.own_date(link, when)})
        except Exception:
            continue
    return out


def _names_israel(title):
    return bool(re.search(r"\bisrael|\bidf\b|ישראל|إسرائيل|اسرائيل", str(title or ''), re.I))


def _newer(saved, hit, by):
    """The saved event, or the new one when it is newer."""
    if hit and (not saved or hit['last'] > S._H._ts(saved['when'])):
        return S._event(hit, by)
    return saved


def _still(e, ok):
    """A saved event is read again with the rules of today."""
    try:
        return e if isinstance(e, dict) and e.get('when') and ok(e) else None
    except Exception:
        return None


def read(articles, messages, get, put, now=None, truce=None):
    """{'fire', 'strikes', 'floor', 'reason', 'state'}. get(key) and put(key, value, ttl=) are the tracker's own."""
    now = now or datetime.now(timezone.utc)
    try:
        rec = get(KEY)
    except Exception:
        rec = None
    rec = rec if isinstance(rec, dict) else {}
    fire = _still(rec.get('fire'), lambda e: e.get('outlet') == ARMY or fires(e['title'], 'Tel Aviv'))
    strikes = _still(rec.get('strikes'), lambda e: S.classify(e['title'])[0] == 'war' and _names_israel(e['title']))
    rows = fire_rows(articles, now) + army_rows(messages, now)
    for r in rows[:12]:
        print('[Israel-Iran War] read fire: %s (%s, %s%s)' % (r['title'][:120], r['outlet'], r['when'].strftime('%b %d %H:%M'), '' if r['own'] else ', date from Google'))
    if FIRE_RULE:
        fire = _newer(fire, S._backed(rows, own=2), 'iran')
    if STRIKE_RULE:
        war = [x for x in S.read([a for a in articles or [] if isinstance(a, dict) and not a.get('channel')], now)['war'] if _names_israel(x['title'])]
        strikes = _newer(strikes, S._backed(war, own=2), 'israel')
    try:
        put(KEY, {'fire': fire, 'strikes': strikes, 'ts': now.isoformat(), 'version': __version__}, ttl=TTL)
    except Exception as e:
        print('[Israel-Iran War] not saved: %s' % str(e)[:80])
    out = payload(fire if FIRE_RULE else None, strikes if STRIKE_RULE else None, now, truce)
    print('[Israel-Iran War] fire: %s, strikes: %s, floor: %s' % ((fire or {}).get('when'), (strikes or {}).get('when'), out['floor']))
    return out


def _cite(e):
    return '\u201c%s\u201d (%s)' % (e['title'], e['outlet']) if e.get('outlet') != ARMY else '%s said that it identified missiles launched from Iran toward Israel' % ARMY


def payload(fire, strikes, now, truce=None):
    """What the page and the level gate use. truce: when a confirmed US-Iran ceasefire began, or None."""
    ts = S._H._ts
    over = lambda e: bool(truce and ts(truce) > ts(e['when']))
    day = lambda e: S._day(e['when'], now) if hasattr(S, '_day') else e['when'][:10]
    out = {'version': __version__, 'ts': now.isoformat(), 'fire': fire, 'strikes': strikes, 'floor': None, 'reason': '', 'state': 'none',
           'strikes_on': bool(strikes and not over(strikes) and now - ts(strikes['when']) <= timedelta(days=L4_DAYS))}
    if fire and now - ts(fire['when']) <= timedelta(hours=FIRE_HOURS):
        out.update(floor=5, state='fire', reason='Iran is firing missiles at Israel, and at least two sources confirm it. The newest report, from %s: %s' % (day(fire), _cite(fire)))
        return out
    for e, state, words in ((strikes, 'strikes', 'two outlets report large Israeli strikes on Iran'), (fire, 'after_fire', 'Iran fired missiles at Israel in the last %d days' % L4_DAYS)):
        if e and not over(e) and now - ts(e['when']) <= timedelta(days=L4_DAYS):
            out.update(floor=4, state=state, reason='%s. The newest report, from %s: %s' % (words, day(e), _cite(e)))
            return out
    return out
