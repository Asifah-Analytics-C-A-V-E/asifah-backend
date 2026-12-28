"""
shock_voice.py -- Asifah Analytics -- ME backend
v1.2.2 -- 28 December 2026: a bad second sentence no longer costs the reader the whole text. On the last try it is
                             left out, and the first sentence stays. "i24NEWS" may open a sentence, and its 24 is a name
v1.2.1 -- 28 December 2026: "why it matters" explains the event of the first sentence, and code checks it. The
                             short alert never pairs a headline with the reason of another event
v1.2.0 -- 28 December 2026: the parts of a text go out one by one (happened, why, led_up), so that the world page
                             can be short and the country page long. The same saved text, no new call
v1.1.4 -- 28 December 2026: the steps of one advance may stand in one sentence ("took Sange and moved toward
                             Uvira"). A newer report that another outlet denies is not shown
v1.1.3 -- 28 December 2026: after the third live read. An act that another report denies does not open the text.
                             The first sentence rests on two outlets that tell one event. "US hits Cuba with
                             sanctions" is no strike. The name of a saved search is no outlet
v1.1.2 -- 28 December 2026: after the second live read. "December 25 and 26" is two dates, not the number 26. A
                             later event needs two outlets that name its place, and it is not the same offensive that
                             the days of the jump already told. When two outlets tell the act and only one the place,
                             code words the act with the country's name. An act that is left out shows as a newer report
v1.1.1 -- 28 December 2026: after the first live texts. "Not clear" is sent back when three outlets tell of a
                             threat or an act; a text that is too long hears by how much; no doubled name
v1.1.0 -- 28 December 2026: the newest confirmed event opens the text, also when it came after the jump.
                             The cause of the jump is second, and code writes that it came first
v1.0.0 -- 28 December 2026
================================================================================
WHAT HAPPENED, WHEN THE WORLD SUDDENLY LOOKS AT A COUNTRY

THE QUESTION
  shock_watch.py says THAT many people suddenly read about a country. A reader
  asks what happened. This module answers in plain prose: what happened, why it
  matters, and only then the attention figure as the evidence.

WHERE THE WORDS COME FROM
  Claude writes them (Haiku 5.5, as on the country pages), from a fact sheet
  that holds only what Asifah already saved: the country's dated headlines and
  the tracker's own context. The number, the dates of the jump and the closing
  sentence are written by code, so the writer cannot get them wrong.

THE RULES, CHECKED BY CODE AFTER EVERY WRITE-UP
  1. DATES. Only reports from the jump or the two days before it can say what
     have caused it. (Cuba: the jumps were on December 26 and 27. The US strike
     was on December 28, so it did not cause them.) But a bigger event after the
     jump is what a reader needs first. So it opens the text, with its date, and
     the next sentence, written by code, says that the readers came before it:
     "Readers had begun to look up Cuba two days before, after US threats."
  2. TWO OUTLETS. The writer names the reports behind EACH sentence. Two
     separate outlets carry it, or the sentence names its one outlet. State
     media and social posts are not counted.
  3. NO GUESS. When two outlets do not tell one story from those days, the text
     says that the cause is not clear yet. With no report at all, there is no
     call: code says it. The first live text called Cuba "not clear" while six
     outlets told of US threats. So code sends "not clear" back when three
     outlets tell of a threat or an act.
  4. NO CAUSAL CLAIM. The text never says that an event made people read.
  A write-up that breaks a rule is sent back once with the reason, and then
  dropped. The page then shows the last valid text or today's fixed sentence.

COST GUARDRAILS (the same as gpi_voice and country_voice)
  * A rewrite only when the facts change: the jump, the main reports of those
    days, or a new act since.
  * A page view never makes a call.
  * Caps a day: 8 calls a country and version, 35 for all countries, 4 for the lead lines.
    (A new version may correct a text on the day when the old one used the 8.)
  * About 0.04 cent a call. The worst day (39 calls, all at the longest text)
    is about 3 cents. The Console's cap stays the outer fence.

IT CHANGES NO LEVEL, starts no scan and makes no news search.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import hashlib
import json
import os
import re
import time
import unicodedata
from datetime import datetime, timedelta, timezone

__version__ = '1.2.2'
PROMPT_VERSION = 'shock-v4'          # part of the fingerprint: a new prompt rewrites once

MODEL = os.environ.get('SHOCK_VOICE_MODEL', 'claude-haiku-5-5')
COUNTRY_CAP = int(os.environ.get('SHOCK_VOICE_COUNTRY_CAP', '8'))
TOTAL_CAP = int(os.environ.get('SHOCK_VOICE_TOTAL_CAP', '35'))
LEAD_CAP = int(os.environ.get('SHOCK_VOICE_LEAD_CAP', '4'))
MAX_TOKENS = 700
DAYS_BEFORE = 2                      # people read on the day of an event, or soon after it
MAX_THEN, MAX_SINCE = 14, 8

VOICE_KEY, REPORTS_KEY, LEAD_KEY = 'shock:voice:%s', 'shock:reports:%s', 'shock:voice:lead'
CALLS_KEY = 'shock:voice:calls:%s:%s'            # % (country | all | lead, day)
KEEP = 14 * 86400

CLOSING = 'This is attention, not proof of an event, and it changes no level.'
NOT_CLEAR = 'It is not clear yet why so many people read about %s on %s.'
NO_REPORT = 'The news reports that Asifah saved from those days do not explain it.'

# Outlets that carry what a government or an armed group wants said.
_STATE = re.compile(r"^(?:rt|rt .*|russia today|sputnik.*|tass|ria(?: novosti)?|press ?tv.*|tasnim.*|fars.*|irna|mehr.*|al[- ]?manar.*|al[- ]?masirah.*|"
                    r"prensa latina.*|granma.*|cubadebate.*|radio rebelde.*|telesur.*|xinhua.*|global times.*|cgtn.*|kcna.*|sana|african initiative)$")


# ── small helpers ───────────────────────────────────────────────────────
def _fold(t):
    t = unicodedata.normalize('NFKD', str(t or '')).lower()
    return ' '.join(re.sub(r"[^\w\s]", ' ', ''.join(c for c in t if not unicodedata.combining(c))).split())


def outlet_key(name):
    """One name for one outlet: 'Al Arabiya English' and 'Al Arabiya' are the same, and so are 'dw.com' and 'DW'."""
    n = str(name or '').lower().strip()
    n = re.sub(r"\([^)]*\)", ' ', n)
    n = re.sub(r"^www\.|\.(?:com|org|net|co|be|cd|fr|info|news)(?:\.\w\w)?$", '', n.strip())
    n = re.sub(r"\b(?:english|en espanol|online|news network|media network|the)\b", ' ', _fold(n))
    return ''.join(n.split())


def outlet_words(name):
    """The outlet as a reader knows it: 'infobae' -> 'Infobae', 'dw.com' -> 'DW', 'Univision (univision.com)' -> 'Univision'."""
    n = ' '.join(re.sub(r"\([^)]*\)", ' ', str(name or '')).split())
    short = re.sub(r"\.(?:com|org|net)$", '', n)
    if len(short) <= 3:
        return short.upper()
    if n == n.lower() and '.' not in n:
        n = ' '.join(w if i and len(w) <= 3 else w[:1].upper() + w[1:] for i, w in enumerate(n.split()))
    return re.sub(r'(?i)^(?:cnn|bbc|rfi|afp|nbc|cbs|abc)\b', lambda m: m.group(0).upper(), n)


def is_state(name):
    return bool(_STATE.match(_fold(name)))


def _day(iso):
    return datetime.strptime(iso[:10], '%Y-%m-%d').replace(tzinfo=timezone.utc)


def day_words(iso):
    d = _day(iso)
    return '%s %d' % (d.strftime('%B'), d.day)


def _parse(v):
    try:
        d = datetime.fromisoformat(str(v).replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


# ── the reports ─────────────────────────────────────────────────────────
# Names that gpi_countries.names_country does not know, seen in saved headlines on December 28.
_ALSO = {'drc': re.compile(r"\b(?:rdc|rd congo|frn|uvira|nord kivu|sud kivu|kinshasa)\b"), 'cuba': re.compile('\u53e4\u5df4|\u043a\u0443\u0431(?:\u0430|\u0435|\u0443|\u044b|\u0438\u043d)')}


def _subject(item):
    """Words that tie a report to the article that people read ('Hezbollah', 'M23 campaign (2022-present)')."""
    skip = {'campaign', 'present', 'militant', 'group', 'republic', 'country', 'the', 'war', 'and'}
    return {w for w in _fold(item.get('article')).split() if len(w) > 2 and not w.isdigit() and w not in skip}


def reports(item, payload, records=(), saved=()):
    """Every dated news report on this country that Asifah holds: [{title, outlet, link, date}], oldest first."""
    import gpi_countries as g
    import lead_story
    c, words = item['country'], _subject(item)
    rid = {'usa': 'us', 'united_kingdom': 'uk', 'ivory_coast': 'cote_d_ivoire'}.get(c, c)
    start = _day(item['first_day']) - timedelta(days=DAYS_BEFORE)
    found = {}

    def add(title, outlet, link, when):
        k = _fold(title)[:80]
        if re.search(r'\s\u2014\s', str(outlet or '')):       # 'Ravid \u2014 Hezbollah Lebanon' is the name of a saved search
            return
        if title and outlet and when and when >= start and (k not in found or not found[k].get('link')):
            found[k] = {'title': title[:170], 'outlet': outlet_words(outlet), 'link': link or '', 'date': when.isoformat(timespec='seconds')}

    for r in saved or ():
        add(r.get('title'), r.get('outlet'), r.get('link'), _parse(r.get('date')))
    for rec in records or ():
        h = ((rec.get('countries') or {}).get(rid) or {}).get('headline') or {}
        add(h.get('title'), h.get('outlet'), h.get('link'), _parse(h.get('date')))
    for a in g._articles(payload or {}):
        if not a['when'] or a['when'] < start:
            continue
        bare = g._bare_title(a['title'])
        named = g.names_country(rid, bare) or words & set(_fold(bare).split()) or (c in _ALSO and _ALSO[c].search(_fold(bare)))
        if not named or g._not_a_report(rid, a):
            continue
        if lead_story.fit(dict(a['node'], title=a['title'], url=a['link'])) == 0 or _opinion(bare, a['link']):
            continue
        title, outlet = g._title_outlet(a['node'])
        add(title, outlet, a['link'], a['when'])
    return sorted((r for r in found.values() if not _opinion(r['title'], r['link'])), key=lambda r: r['date'])


def _opinion(title, link):
    from lead_story import _OPINION
    return bool(_OPINION.search(title) or _OPINION.search(link or '') or re.search(r'(?i)^the blogs?\b|\bblogs?\.', title + ' ' + (link or '')))


def _weight(r):
    import lead_story
    return lead_story._weight({'title': r['title']})


def split(item, rows):
    """(reports of the jump and the two days before it, later reports). The later ones cannot have caused it."""
    end = _day(item['last_day']) + timedelta(days=1)
    words = _subject(item)
    rank = lambda r: (_weight(r), bool(words & set(_fold(r['title']).split())), r['date'])
    then = [r for r in rows if _parse(r['date']) < end]
    since = [r for r in rows if _parse(r['date']) >= end]
    then = sorted(sorted(then, key=rank, reverse=True)[:MAX_THEN], key=lambda r: r['date'])
    since = sorted(sorted(since, key=rank, reverse=True)[:MAX_SINCE], key=lambda r: r['date'])
    return then, since


# ── the fact sheet ──────────────────────────────────────────────────────
def pack(item, payload, then, since, page=None):
    import country_voice as cv
    p = payload or {}

    def rows(rs, letter):
        return [dict({'id': '%s%d' % (letter, i + 1), 'day': day_words(r['date']), 'outlet': r['outlet'], 'headline': r['title']},
                     **({'state_media': True} if is_state(r['outlet']) else {})) for i, r in enumerate(rs)]
    act = p.get('level_act') if isinstance(p.get('level_act'), dict) else {}
    seen = [act.get('say'), (page or {}).get('headline'), (page or {}).get('so_what')]
    return {
        'country': item['name'],
        'jump': {'first_day': day_words(item['first_day']), 'last_day': day_words(item['last_day']),
                 'biggest_day': day_words(item['peak_day']), 'article_that_people_read': item['article']},
        'reports_then': rows(then, 'b'), 'reports_since': rows(since, 's'),
        'context': [x for x in [cv._summary(p)] + cv._so_what_lines(p) if x][:4],
        'ripples': [cv._txt(' '.join(str(x.get(k) or '') for k in ('country', 'region', 'globe')), 300) for x in (p.get('ripples_lit') or [])[:2]],
        'already_on_this_page': [cv._txt(x, 900) for x in seen if x],
    }


def fingerprint(item, then, since, payload):
    top = sorted(then, key=lambda r: (_weight(r), r['date']), reverse=True)[:4]
    days = {}
    for r in since:
        if _weight(r) == 2:
            days.setdefault(r['date'][:10], set()).add(outlet_key(r['outlet']))
    act_day = max([d for d, outlets in days.items() if len(outlets) >= 2] or [''])      # a new big event rewrites the text
    act = (payload or {}).get('level_act') or {}
    core = [PROMPT_VERSION, item['article'], item['first_day'], item['last_day'], item['peak_day'],
            sorted(_fold(r['title'])[:60] for r in top), act_day,
            act.get('at'), (act.get('item') or {}).get('trigger_phrase')]
    return hashlib.sha256(json.dumps(core, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


# ── the writer's instructions ───────────────────────────────────────────
STYLE = """PLAIN ENGLISH (ASD-STE100 STYLE)
- One idea in a sentence. At most 24 words in a sentence. Active voice, with a named actor.
- Common words. No semicolon, no dash between clauses, no question, no hype.
- Write in English. Translate headlines from other languages. Spell it "Hizballah". Write "the United States" or "US", never "Us".
- Explain a short name the first time, unless every newspaper reader knows it: "the FRN rebels", "the M23 rebels".
- Do not name Asifah, a level, a score, a fact sheet, a headline or a report id in the text."""

SYSTEM = """You write for Asifah Analytics, an open-source geopolitical monitor. On some days far more people than usual look up one country. Your job: tell a general reader what happened there, from the fact sheet only.

THE ORDER (MINTO): what happened comes first, then why it matters. Another line, which you do not write, gives the attention figure as evidence.

WHAT HAPPENED
- "reports_then" are news headlines from the days of the jump and the two days before it. "what" states the main event or crisis that they tell, with its date.
- "explained" is true when at least two different outlets in "reports_then" report the same event or the same crisis. A threat of force, a warship off the coast or a warning of war is a crisis, also when each headline tells another part of it. You do not have to prove that it made people read: "explained" only says that two outlets tell of the same trouble in those days. Reactions to a threat (a protest note, an offer to mediate) count as reports of the threat. With fewer than two outlets, it is false. Reports with "state_media": true do not count.
- "what" is a list of one or two sentences, 40 words at most together. Each has "text" and "ids", the reports behind that sentence. The first sentence tells one event, and two different outlets in its "ids" report that same event. The steps of one advance or one crisis count as one event, when the same side acts in the same area: "The FRN rebels took Sange and moved toward Uvira". Never join other separate events or comments in one sentence. A plea, an opinion or a risk that somebody names is not an event. Each sentence needs reports from two different outlets. If only one outlet tells it, the sentence names that outlet: "Naharnet reports that ...". An outlet reports, it does not accuse: say who accuses whom, or leave it out.
- Lead with the act or the threat itself, not with a reaction to it (a condemnation, an offer to mediate, a comment). If the reports show a threat only through the reactions, say who threatens whom first, and then date the reaction.
- When "explained" is false, never guess. If one report from those days tells an event that could be news far outside the country (an attack, a death, an arrest, a disaster, a vote), "what" holds one sentence that says so and names the outlet: "One outlet, Garowe Online, reported on December 25 that ...". A routine visit, a meeting or an agreement is no such event. Otherwise "what" is an empty list.

DATES
- "reports_since" came after the jump. They can never be part of "what". If two or more outlets tell a later act that changes the situation (a strike, a town that fell, a coup, a truce, many deaths), "since" gives the biggest one in one full sentence with its date: "Israel struck Beirut on December 28." The page opens with this sentence, so it names the actor, the act and the place. "since_ids" lists the reports. An accusation, a statement or a handover is no such act. Nor is an offensive, a siege or fighting that "reports_then" already tell: it was under way before, so put it in "what". Every report in "since_ids" tells the act itself and names its place. An act that another report denies ("the army said it conducted no strikes") is no such act either, and "since" never tells of a dispute. When the parties say that explosions were no attack, never tie them to an earlier strike. Without such an act, or when "explained" is false, "since", "since_ids" and "before" are empty.
- "before" is needed only with "since". It is a phrase of two to eight words that names what "what" tells, and it ends the sentence "Readers had begun to look up Cuba two days before, after ...": "US threats of military action". It never names the later act, and it has no date.
- Use a date only when a report carries it.

WHY IT MATTERS
- "why" is one sentence of 24 words at most, with one idea. Do not add a second idea after a comma or after "so" ("..., disrupting ..."). It says what the event of the first sentence can change for the people there, the neighbours or the world. The first sentence is "since" when there is one, and otherwise the first sentence of "what". A world page prints only that sentence and "why", so the two have to fit together without the rest.
- Begin "why" with that event: "The strike can ...", "The killing of the commander can ...", "The advance on Uvira can ...", "The threat of war can ...". Never give the reason of a second event: after a strike, do not explain a road blockade. The subject is never a product or a market.
- Use "context" and "ripples". State a risk as a risk ("can", "raises the risk that"), never as a forecast.
- "already_on_this_page" is text that the reader sees on the same page. Agree with it, and do not repeat its sentences or its point. Give another reason.
- When "explained" is false, "why" is empty.

NEVER
- Never say or imply that an event made people read, search or look. You do not know that.
- Never add a fact, a name, a number or a cause that no listed report or context line gives. The only exception: two to four words that explain a group's name, such as "the Caribbean bloc CARICOM". No forecast, no advice.
- What a government or an armed group says is a claim: name who says it.

THE SHORT CLAUSE
- "clause" goes after the country's name and a colon on a world page. The page writes the name and the colon, so do not write them. After "Lebanon:" the clause is "Israel killed a Hizballah commander near Beirut". 16 words at most, no full stop. It tells the main act or threat. If "since" is there, it tells that act, with its date. When "explained" is false, "clause" is empty.

""" + STYLE + """

OUTPUT: only the JSON object with the keys explained, what, why, since, since_ids, before, clause."""

SCHEMA = {'type': 'object', 'additionalProperties': False,
          'required': ['explained', 'what', 'why', 'since', 'since_ids', 'before', 'clause'],
          'properties': {'explained': {'type': 'boolean'}, 'why': {'type': 'string'}, 'since': {'type': 'string'}, 'before': {'type': 'string'},
                         'clause': {'type': 'string'},
                         'what': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['text', 'ids'],
                                                             'properties': {'text': {'type': 'string'}, 'ids': {'type': 'array', 'items': {'type': 'string'}}}}},
                         'since_ids': {'type': 'array', 'items': {'type': 'string'}}}}

LEAD_SYSTEM = """You write one opening sentence for a world page or a region page of Asifah Analytics, an open-source geopolitical monitor. The page then lists countries that far more people than usual look up this week, each with a short clause on what happened.

For each group in the input, write one sentence of 18 words at most that gives the reader the main point: what these events have in common, or the most serious one. Name the kind of event (strikes, a threat of force, fighting), not a number of readers.
- Use only the clauses, and name each country.
- Never say that the events made people read or look. Never forecast. If the events have nothing in common, name the two most serious ones.

""" + STYLE + """

OUTPUT: only a JSON object with one key for each group id, and the sentence as its value."""


# ── the checks ──────────────────────────────────────────────────────────
MOST = {'what': (40, 55), 'why': (24, 32), 'clause': (16, 21)}     # words: (what the writer is told, what passes)


# Words that lead_story.py does not weigh: "confrontacion militar", "les rebelles prennent".
_CRISIS = re.compile(r"\b(?:military (?:action|intervention|strike|operation)|militar(?:es)?|militaires?|warships?|buques? de guerra|navires? de guerre|"
                     r"invasi\w+|offensi\w+|ofensiva|rebels|rebelles|rebeldes|amenaza\w*|menace\w*|combats|combates)\b|вторж|угроз|удар")


def _heard(rows):
    """The outlets that tell of a threat or an act: {outlet}. Rows of the fact sheet, or saved reports."""
    title = lambda r: r.get('headline') or r.get('title') or ''
    return {outlet_key(r['outlet']) for r in rows if not (r.get('state_media') or is_state(r['outlet']))
            and (_weight({'title': title(r)}) >= 1 or _CRISIS.search(_fold(title(r))))}


_MONTHS = 'January February March April May June July August September October November December'.split()
_DATES = re.compile(r'\b(%s) (\d{1,2})\b' % '|'.join(_MONTHS))
_READERS = r"(?:readers?|reading|attention|interest|wikipedia|look(?:ed|s|ing)? (?:up|at)|search\w*|the jump|this jump|the surge|curiosity)"
_CAUSED = re.compile(r"(?i)\b(?:because|caus\w+|drove|driv\w+|spark\w*|prompt\w*|trigger\w*|led to|made people|drew|draws|explains?|fuel\w*)\b[^.]{0,70}\b" + _READERS +
                     r"|\b" + _READERS + r"\b[^.]{0,50}\b(?:because|due to|caused by|driven by|sparked by|prompted by|triggered by)\b")
_BANNED = re.compile(r"(?i)\bL[0-6]\b|\basifah\b|fact[- ]sheet|\bheadlines?\b|\bshock watch\b|\bexplained\b|\breports_|\bunprecedented\b|;|\u2014| -- |\?")
_FORECAST = re.compile(r"(?i)\b(?:will|is going to|are going to|is set to|inevitabl\w+)\b")
_ID = re.compile(r"\b[bs]\d{1,2}\b")
_NONLATIN = re.compile(r'[\u0370-\u1fff\u2e80-\ud7af\uf900-\ufaff]')
_WORD_NUMBERS = {'one': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5', 'six': '6', 'seven': '7', 'eight': '8', 'nine': '9', 'ten': '10'}


# Words for an act. "Readers looked up Cuba two days before, after the US strike" would turn the order around.
_ACT = re.compile(r"(?i)\b(?:str(?:ikes?|uck|iking)|air ?strikes?|attack\w*|bomb\w*|raids?|invasion|landing|kill\w*|deaths?|coup|fall|capture|truce|ceasefire)\b")
_ONLY_WORDS = re.compile(r"(?i)\b(?:threat\w*|warn\w*|fears?|talk|plans?)\b")


def _before(text, what, since):
    """The cause of the jump as a short phrase, or '' when it is not safe to print. Then the page shows "what"."""
    t = _clean(text).rstrip('.')
    t = re.sub(r'(?i)^after\s+', '', t)
    if not 1 < len(t.split()) <= 10 or _DATES.search(t) or _FORECAST.search(t) or _BANNED.search(t) or _NONLATIN.search(t) or _CAUSED.search(t) or '.' in t.replace('U.S.', 'US'):
        return ''
    if _ACT.search(t) and not _ONLY_WORDS.search(t) and not all(w.lower()[:5] in what.lower() for w in _ACT.findall(t)):
        return ''
    return '' if re.search(r'\d', t) and not set(re.findall(r'\d+', t)) <= set(re.findall(r'\d+', what)) else t


class Broken(ValueError):
    """A write-up that breaks a rule. The message goes back to the writer once."""


def _sentences(t):
    return [s for s in re.split(r'(?<=[.!])\s+(?=[A-Z"\u201c]|i24)', t) if s.strip()]      # i24NEWS opens a sentence in lower case


def _clean(t):
    """One line of text, with 'the U.S. Navy' as 'the US Navy': the points would end a sentence."""
    t = ' '.join(str(t or '').split())
    t = re.sub(r"\bU\.S\.$", 'US.', t)
    return re.sub(r"\bU\.S\.(?=\s+[a-z]|\s+[A-Z][a-z]+\b(?!\s+(?:is|are|was|were|has|have|says?|said)\b)|['\u2019,-])", 'US', t)


def _cited(ids, known, what):
    rows = []
    for i in dict.fromkeys(ids or []):
        if i not in known:
            raise Broken('%s cites %s, which is not in the list it may use' % (what, i))
        rows.append(known[i])
    return rows


def _overlap(text, seen):
    """True when six words in a row already stand on the page."""
    w = _fold(text).split()
    pool = ' %s ' % ' '.join(_fold(x) for x in seen)
    return any(' %s ' % ' '.join(w[i:i + 6]) in pool for i in range(len(w) - 5))


def _outlets(rows):
    return {outlet_key(r['outlet']) for r in rows if not r.get('state_media')}


def _names(text, rows):
    """True when the text names an outlet of these reports."""
    t = ' %s ' % _fold(text)
    return any(' %s ' % _fold(re.sub(r'\.(?:com|org|net|be|cd|fr|info)\b', '', r['outlet'])) in t or ' %s ' % _fold(r['outlet']) in t for r in rows)


_PAIR = re.compile(r'\b(%s) (\d{1,2})(,? and|,? to|,? through|,| ?[-\u2013]) ?(\d{1,2})(?=$|[.,;)]|,? (?:and|as|in|on|near|after|before|when|while|with|that|by|against|amid|the)\b)' % '|'.join(_MONTHS))


def _dates_in_full(text):
    """'December 25 and 26' -> 'December 25 and December 26', for the checks only."""
    return _PAIR.sub(lambda m: '%s %s%s %s %s' % (m.group(1), m.group(2), m.group(3), m.group(1), m.group(4)), text)


def _check_dates(text, rows, field):
    text = _dates_in_full(text)
    ok = set()
    for r in rows:
        m, d = r['day'].split()
        base = datetime(2024 if m == 'February' else 2023, _MONTHS.index(m) + 1, int(d))
        ok |= {'%s %d' % (x.strftime('%B'), x.day) for x in (base, base - timedelta(days=1))}      # a report often runs the day after
    for m, d in _DATES.findall(text):
        if '%s %d' % (m, int(d)) not in ok:
            raise Broken('"%s" gives %s %s, a date that its reports do not carry' % (field, m, d))


def _check_numbers(text, sources, field):
    have = set(re.findall(r'\d+', re.sub(r'(?<=\d)[,.](?=\d{3}\b)', '', sources)))
    have |= {v for k, v in _WORD_NUMBERS.items() if re.search(r'\b%s\b' % k, sources.lower())}
    for n in re.findall(r'\d+', re.sub(r'(?<=\d)[,.](?=\d{3}\b)', '', _DATES.sub(' ', _dates_in_full(text)))):
        if n not in have:
            raise Broken('"%s" gives the number %s, which no report carries' % (field, n))


_UNDER_WAY = re.compile(r"(?i)\b(?:offensives?|advanc\w+|push\w*|fight\w*|battles?|clash\w*|sieges?|campaigns?)\b")
_TAKEN = re.compile(r"(?i)\b(?:captur\w+|seiz\w+|took|taken|fell|fall|withdr\w+|recaptur\w+)\b")
# Names that tell WHO, not where: every country and nationality, and the groups in the news.
_WHO = set("""united states america american americans kingdom britain british english scotland wales ireland irish france french germany german spain spanish
    italy italian netherlands dutch belgium belgian denmark danish sweden swedish norway norwegian finland finnish switzerland swiss austria austrian poland polish
    czech slovakia slovak slovenia croatia serbia serbian kosovo montenegro macedonia portugal portuguese iceland malta georgia georgian turkish turks greek greeks
    india indian indians china chinese japan japanese korea korean north south east west myanmar burma burmese thailand thai laos cambodia cambodian malaysia indonesia
    singapore bangladesh nepal bhutan maldives filipino filipinos mongolia uzbekistan tajikistan kyrgyzstan zealand papua guinea arab arabia arabian emirates emirati
    kurdish kurds palestinian palestinians gaza houthi houthis hizballah hezbollah hamas taliban islamic state jihad qaeda guards guard revolutionary shabaab boko haram
    wagner european europe african africa asian western nato union nations council trump biden putin zelensky netanyahu khamenei cameroon benin togo senegal gambia liberia
    sierra leone angola zambia zimbabwe malawi botswana namibia congo congolese gabon burundi burundian eritrea djibouti mauritania sahel ecuador uruguay guatemala
    nicaragua dominican jamaica bahamas trinidad caribbean president minister defense defence ministry army navy air force coast central bank""".split())
_NO_NAME = set((' '.join(_MONTHS) + ' monday tuesday wednesday thursday friday saturday sunday').lower().split())
_WHERE = re.compile(r"\b(?:in|near|at|on|of|to|towards?|around|outside|from|over|into|across|captur\w+|seiz\w+|struck|hit|attacked|bombed|shelled|took|entered|reached)\s+"
                    r"(?:the\s+)?(?:(?:capital|port|border|city|town|village|province|region|state)\s+)*(?:of\s+)?((?:[A-Z][\w'\u2019-]+)(?:\s+(?:de|del|la|el|al)?\s?[A-Z][\w'\u2019-]+)*)"
                    r"|^((?:[A-Z][\w'\u2019-]+)(?:\s+[A-Z][\w'\u2019-]+)*)\s+(?:fell|falls)\b")


def _lands():
    """The first letters of every country that Asifah follows: 'isra' for Israel, Israeli and Israelis."""
    from gpi_countries import _ROSTER
    return {w[:4] for two in _ROSTER.values() for names in two for c in names.split() for w in c.split('_') if len(w) > 3 and c not in ('burkina_faso', 'cote_d_ivoire')} | {'burk', 'ivor'}


def _places(text, facts):
    """The names that tell WHERE something happened: 'Uvira', 'Havana'. Not the country, an actor or a date."""
    skip, lands, out = _WHO | _NO_NAME | set(_fold(facts['country']).split()), _lands(), []
    for m in _WHERE.finditer(text):
        for w in _fold(m.group(1) or m.group(2)).split():
            if len(w) > 3 and w not in skip and w[:4] not in lands and w not in out:
                out.append(w)
    return out


# One act in the words of several languages. Two outlets tell the same act when both use one of these families.
_FAMILY = {
    'strike': re.compile(r"\b(?:air ?strikes?|strikes?|struck|striking|hits?|bomb(?:s|ed|ing|ings)?|raids?|attack(?:s|ed)?|ataca\w*|ataques?|atacou|bombarde\w*|frappes?|frappent|attaques?|attaquent)\b|удар"),
    'coup': re.compile(r"\b(?:coup|golpe de estado|coup d etat|putsch|seiz\w+ power|takes? power|took power|junta)\b"),
    'quake': re.compile(r"\b(?:earthquakes?|quakes?|terremotos?|sismos?|seismes?|tsunami|hurricanes?|cyclones?|floods?|flooding|inundaciones|inondations)\b"),
    'truce': re.compile(r"\b(?:ceasefire|cease fire|truce|alto el fuego|tregua|cessez le feu|treve)\b")}
_ONLY_SAID = re.compile(r"\b(?:threat\w*|threaten\w*|amenaz\w*|menac\w*|could|would|may|might|if|plans?|weigh\w*|consider\w*|warns?|warned|fears?|den(?:y|ies|ied)|did not|not|no|"
                        r"rumou?rs?|possible|posible|podria\w*|pourrait|avert\w*|foil\w*|urges?|calls? for|hunger|labou?r|workers?|unions?|general|huelga|cyber\w*|heart)\b")
_AT_SEA = re.compile(r"\b(?:ships?|tankers?|vessels?|boats?|buques?|petroleros?|lanchas?|navires?|off)\b")
_US = re.compile(r"\b(?:us|u s|usa|eeuu|ee uu|eua|united states|estados unidos|estadounidenses?|etats unis|americans?|americaines?)\b|сша")
_DID_STRIKE = re.compile(r"^(?:On [A-Z][a-z]+ \d{1,2}, )?((?:[Tt]he )?[A-Z][\w.]*(?: [A-Z][\w.]*)?(?: (?:forces|army|military|warplanes|jets|troops|missiles|drones))?)(?: also)? "
                         r"(?:struck|hit|attacked|bombed|(?:launched|carried out|conducted)(?: \w+){0,3} (?:air ?)?(?:strikes?|attacks?|raids?))\b")


_NO_ATTACK = re.compile(r"\b(?:sanction\w*|sancion\w*|tariffs?|arancel\w*|tarifas?|visas?|embargo|travel ban|lawsuits?|fines?|strik\w+ (?:\w+ ){0,3}(?:deals?|agreements?|accords?|pacts?))\b")
_DENIED = re.compile(r"\b(?:den(?:y|ies|ied)|did not|didn t|does not|conducted no|no strikes?|not (?:an? )?(?:\w+ )?(?:strike|attack)|niegan?|desmiente\w*|dement\w*|refut\w*)\b")
_DISPUTE = re.compile(r"(?i)\b(?:although|though|denie[sd]|denying|disputed|unconfirmed|not confirm\w*|not all reports|conducted no|did not)\b")
_OUTLET_ACTS = re.compile(r'(?i)\baccording to\b[^,.]*, which\b')


def _denied(kind, days, facts):
    """The outlets that report a denial of such an act on those days."""
    return _outlets([r for r in facts['reports_since'] if r['day'] in days and _FAMILY[kind].search(_fold(r['headline'])) and _DENIED.search(_fold(r['headline']))])


def _who(words):
    """The pattern that finds this country as an actor in a headline, or None when the words name no country."""
    t = _fold(words)
    if _US.search(t):
        return _US
    w = next((w for w in t.split() if len(w) > 3 and w[:4] in _lands()), None)
    return re.compile(r'\b%s' % w[:4]) if w else None


def _tell(since, facts):
    """(the family, the later reports that tell the act of this sentence). The act has to be done, not threatened."""
    m = _DATES.search(since)
    kind = next((k for k in ('coup', 'quake', 'truce', 'strike') if _FAMILY[k].search(_fold(since))), None)
    if not m or not kind:
        return None, []
    d = datetime.strptime('%s %s 2024' % m.groups(), '%B %d %Y')
    days = {'%s %d' % (x.strftime('%B'), x.day) for x in (d, d + timedelta(days=1))}
    actor = target = None
    if kind == 'strike':
        did = _DID_STRIKE.search(since)
        actor = _who(did.group(1)) if did else None
        own = [w for w in _fold(facts['country']).split() if len(w) > 3]
        if not actor or not own or _AT_SEA.search(_fold(since)) or actor.search(_fold(facts['country'])):
            return kind, []
        target = re.compile(r'\b%s' % own[-1][:4])
    rows = []
    for r in facts['reports_since']:
        t = _fold(r['headline'])
        if r['day'] in days and not r.get('state_media') and _FAMILY[kind].search(t) and not _ONLY_SAID.search(t) and not (kind == 'strike' and _NO_ATTACK.search(t)):
            if kind != 'strike' or (actor.search(t) and target.search(t) and not _AT_SEA.search(t)):
                rows.append(r)
    if len(_outlets(rows)) <= 2 * len(_denied(kind, days, facts)):       # one denial: three outlets have to tell the act
        return kind, []
    return kind, rows


def _lost(facts):
    """True when two outlets tell a new act on one day and nobody denies it: the text is then behind the news."""
    for day in {r['day'] for r in facts['reports_since']}:
        rows = [(r, _fold(r['headline'])) for r in facts['reports_since'] if r['day'] == day and _weight({'title': r['headline']}) == 2]
        no = _outlets([r for r, t in rows if _DENIED.search(t)])
        yes = _outlets([r for r, t in rows if not (_DENIED.search(t) or _ONLY_SAID.search(t) or _NO_ATTACK.search(t))])
        if len(yes) >= 2 and len(yes) > 2 * len(no):
            return True
    return False


def _plain_act(since, facts):
    """(a sentence that two outlets carry, its reports), or None. 'The United States struck a site near Havana on
    December 28.' becomes 'The United States struck Cuba on December 28.' Code writes it, from the actor, the act,
    the country and the date."""
    kind, rows = _tell(since, facts)
    if len(_outlets(rows)) < 2:
        return None
    country = facts['country']
    if kind == 'strike':
        who = _DID_STRIKE.search(since).group(1)
        return '%s struck %s on %s %s.' % ((who[:1].upper() + who[1:], country) + _DATES.search(since).groups()), rows
    t = since
    for place in _places(since, facts):
        there = '' if country in t else r' in %s' % country
        t = re.sub(r"\s(?:in|near|at|around|outside|across)\s(?:the\s)?(?:(?:capital|city|town|province|region)\s)*(?:of\s)?[A-Z][\w'\u2019-]*(?:\s[A-Z][\w'\u2019-]*)*",
                   lambda m: there if place in _fold(m.group(0)).split() else m.group(0), t)
    return (t, rows) if t != since and not _places(t, facts) else None


class Known(Broken):
    """The later event is fighting that the days of the jump already told: no newer event is lost without it."""


def _check_since(v, later, facts):
    """The event after the jump: two outlets, its date, its place in two reports, and not the news of the jump again."""
    if not later:
        raise Broken('"since" needs "since_ids"')
    if len(_outlets(later)) < 2:
        raise Broken('"since" needs reports from two outlets')
    if not _DATES.search(v['since']) or len(_sentences(v['since'])) > 1:
        raise Broken('"since" must be one sentence with the date of the act')
    if len(v['since'].split()) > 28:
        raise Broken('"since" is too long')
    if _DISPUTE.search(v['since']):
        raise Broken('"since" tells of an act that somebody denies or nobody confirms. Use an act that is certain, or leave "since" empty')
    sure = [r for r in later if not _DENIED.search(_fold(r['headline']))]
    if len(_outlets(sure)) < 2:
        raise Broken('a report in "since_ids" denies the act in "since", and only one outlet tells it. Leave "since" empty')
    day = '%s %s' % _DATES.search(v['since']).groups()
    if _FAMILY['strike'].search(_fold(v['since'])) and len(_outlets(sure)) <= 2 * len(_denied('strike', {day}, facts)):
        raise Broken('other reports of that day deny the strike in "since". Leave "since" empty')
    _check_dates(v['since'], later, 'since')
    _check_numbers(v['since'], ' '.join(r['headline'] for r in later), 'since')
    names = lambda place, rows: [r for r in rows if place in _fold(r['headline']).split()]
    places = _places(v['since'], facts)
    if _UNDER_WAY.search(v['since']) and not _TAKEN.search(v['since']):
        for place in places:
            if any(_heard([r]) for r in names(place, facts['reports_then'])):
                raise Known('"since" tells of fighting for %s that "reports_then" already tell. Put it in "what" and leave "since" empty' % place.title())
    for place in places:
        tell = names(place, later)
        if tell and len(_outlets(tell)) < 2:
            if _plain_act(v['since'], facts):
                raise Broken('only one outlet names %s, but two or more tell the act in "since". Keep "since" and its date. Write "%s" as the place, '
                             'or a place that two outlets name' % (place.title(), facts['country']))
            raise Broken('"since" names %s, but only one outlet in "since_ids" does. Use an act that two outlets tell, or leave "since" empty' % place.title())


# What kind of event a sentence tells. The reason has to begin with the same kind.
_KINDS = {
    'strike': r"str(?:ikes?|uck|iking)|air ?strikes?|hit|bomb\w*|raids?|attack\w*|missiles?|drones?|shell\w*|kill\w*|deaths?|died|dead|assassinat\w*|loss",
    'combat': r"fight\w*|clash\w*|battles?|offensives?|advanc\w+|push\w*|captur\w+|seiz\w+|took|fall|fell|moved|front|rebels?|siege",
    'protest': r"protest\w*|block\w*|demonstrat\w*|riot\w*|unrest|supporters|strikers",
    'threat': r"threat\w*|warn\w*|pressure|warships?|ultimatum|build-?up|deploy\w*|standoff",
    'power': r"coup|junta|resign\w*|oust\w*|arrest\w*|election\w*|vote\w*|takeover",
    'disaster': r"quakes?|earthquakes?|floods?|flooding|hurricanes?|cyclones?|storms?|explosions?|blasts?|fires?|outbreak\w*|epidemic|ebola|cholera|crash\w*|collapse\w*|blackouts?|outages?",
    'deal': r"truce|ceasefire|deal|agreement|accord|treaty|talks"}
_KINDS = {k: re.compile(r'(?i)\b(?:%s)\b' % v) for k, v in _KINDS.items()}
_ANY_CRISIS = re.compile(r"(?i)\b(?:crisis|conflict|war|escalation|confrontation|violence|this event|it)\b")
_COMMON = set('state states country people their there with from that this into after before over near around between region world other these those could would military armed'.split())


def _kinds(t):
    return {k for k, rx in _KINDS.items() if rx.search(t)}


def _stems(t):
    return {w[:5] for w in _fold(t).split() if len(w) > 3 and w not in _COMMON and w not in _NO_NAME}


def _why_fits(why, first, others=()):
    """True when "why" is about the event of the first sentence: 'Clashes between supporters and the state can ...' is
    not the reason of 'Israel struck south of Beirut'. Its subject, the words before 'can', tells the same kind of event,
    or only says 'the crisis' and takes no word from another sentence."""
    head = re.split(r"(?i)\b(?:can|could|may|might|raises?|risks?|puts?|makes?|threatens?|adds?|pulls?|gives?|leaves?|opens?|tests?)\b", why, maxsplit=1)[0]
    if len(head.split()) < 2:
        head = ' '.join(why.split()[:8])
    if _kinds(head) & _kinds(first):
        return True
    alien = _stems(head) & set().union(*[_stems(o) for o in others]) - _stems(first) if others else set()
    return bool(_ANY_CRISIS.search(head)) and not alien and not _kinds(head)


def _first_and_rest(what, since):
    said = _sentences(what)
    return (since, said) if since else ((said or [''])[0], said[1:])


def _sound(text, rows):
    """True when a sentence after the first can stand: two outlets or the name of its one outlet, short, in English, no forecast."""
    return bool(rows) and (len(_outlets(rows)) >= 2 or _names(text, rows)) and not (_names(text, rows) and _OUTLET_ACTS.search(text)) and \
        all(len(s.split()) <= 28 for s in _sentences(text)) and not any(rx.search(text) for rx in (_BANNED, _ID, _NONLATIN, _CAUSED, _FORECAST))


def check(obj, facts, last=False):
    """The clean write-up, or Broken with the reason. On the last try code words a later act that two outlets tell.
    Only when they do not tell it, the act is left out: what happened in the days of the jump still stands."""
    if not isinstance(obj, dict):
        raise Broken('not a JSON object')
    from gpi_voice import fix_terms
    said = [x for x in (obj.get('what') or []) if isinstance(x, dict) and _clean(x.get('text'))]
    v = fix_terms({k: _clean(obj.get(k)) for k in ('why', 'since', 'clause')})
    v['what'] = fix_terms({'t': ' '.join(_clean(x['text']) for x in said)})['t']
    v['clause'] = re.sub(r'^(?:%s|the country)\s*:\s*' % re.escape(facts['country']), '', v['clause'], flags=re.I)      # the page writes the name
    v['clause'] = v['clause'][:1].upper() + v['clause'][1:].rstrip('.')
    v['explained'] = obj.get('explained') is True
    v['since'] = re.sub(r'^Later, (\w)', lambda m: m.group(1).upper(), v['since'])
    known = {r['id']: r for r in facts['reports_then']}
    parts = [(_clean(x['text']), _cited(x.get('ids'), known, '"what"')) for x in said]
    if last and v['explained'] and len(parts) > 1:                 # a bad second sentence does not cost the reader the first one
        good = parts[:1] + [p for p in parts[1:] if _sound(*p)]
        if len(good) < len(parts):
            parts, v['what'] = good, fix_terms({'t': ' '.join(t for t, _ in good)})['t']
    if last and v['explained'] and not v['clause'] and parts and len(parts[0][0].split()) <= MOST['clause'][1]:
        v['clause'] = fix_terms({'t': parts[0][0]})['t'].rstrip('.')
    then = list({r['id']: r for _, rows in parts for r in rows}.values())
    later = _cited(obj.get('since_ids'), {r['id']: r for r in facts['reports_since']}, '"since"')
    context = ' '.join(facts['context'] + facts['ripples'])
    for f in ('what', 'why', 'since', 'clause'):
        t = v[f]
        bad = _BANNED.search(t) or _ID.search(t)
        if bad:
            raise Broken('"%s" contains "%s"' % (f, bad.group(0)))
        if _NONLATIN.search(t):
            raise Broken('"%s" is not in English' % f)
        if _CAUSED.search(t):
            raise Broken('"%s" says that an event made people read. Nobody knows that' % f)
        if _FORECAST.search(t):
            raise Broken('"%s" makes a forecast' % f)
        if any(len(s.split()) > 28 for s in _sentences(t)):
            raise Broken('"%s" has a sentence of more than 24 words' % f)
    if v['explained']:
        if not v['what'] or not v['why'] or not v['clause']:
            raise Broken('"what", "why" and "clause" are needed when "explained" is true')
        if len(_outlets(then)) < 2:
            raise Broken('"explained" is true, but "what_ids" names fewer than two outlets that count')
        if len(_outlets(parts[0][1])) < 2:
            raise Broken('the first sentence of "what" needs one event that two different outlets report. Put that event first. When two outlets '
                         'each tell a step of the same advance or crisis, tell both steps in that sentence, with both ids. Use only ids that start with "b" in "what"')
        for text, rows in parts:
            if _names(text, rows) and _OUTLET_ACTS.search(text):
                raise Broken('"%s..." says that an outlet does something. An outlet only reports' % text[:50])
            if len(_outlets(rows)) < 2 and not _names(text, rows):
                raise Broken('"%s..." rests on fewer than two outlets, so it must name its outlet' % text[:50])
        for f, (told, most) in MOST.items():
            if len(v[f].split()) > most:
                raise Broken('"%s" has %d words%s. Write it with %d words at most' % (f, len(v[f].split()), ' in total' if f == 'what' else '', told))
        if _overlap(v['why'], facts['already_on_this_page']):
            raise Broken('"why" repeats text that is already on the page')
    else:
        if len(_heard(facts['reports_then'])) >= 3:
            raise Broken('"explained" is false, but %d outlets in "reports_then" tell of a threat or an act. Find the event or the crisis that two or more of them '
                         'share, set "explained" to true, and tell it in "what"' % len(_heard(facts['reports_then'])))
        v['why'] = v['clause'] = v['since'] = ''
        later = []
        if v['what']:
            if len(_sentences(v['what'])) > 1 or not then:
                raise Broken('"what" must be one sentence with its report when "explained" is false')
            if _outlets(then) and not _names(v['what'], then):
                raise Broken('"what" rests on one outlet and must name it')
            if not _outlets(then):
                v['what'], then = '', []
    if v['since']:
        try:
            _check_since(v, later, facts)
        except Broken as e:
            if not last:
                raise
            plain = None if isinstance(e, Known) else _plain_act(v['since'], facts)
            if plain:                                     # two outlets do tell the act: code words it
                v['since'], later = plain
                _check_since(v, later, facts)
            else:                                         # the clause told the later event too
                v['since'], v['clause'] = '', (_sentences(v['what']) or [''])[0].rstrip('.')
                v['dropped'] = not isinstance(e, Known) and _lost(facts)
    if v['since']:
        if len(v['since'].split()) <= 19:
            v['clause'] = v['since'].rstrip('.')              # the lists open with the same event
    else:
        later = []
    if v['explained'] and not last and not _why_fits(v['why'], *_first_and_rest(v['what'], v['since'])):
        raise Broken('"why" does not explain the event of the first sentence, "%s". Begin "why" with that event, and say what it can change'
                     % _first_and_rest(v['what'], v['since'])[0][:90])
    v['before'] = _before(fix_terms({'t': _clean(obj.get('before'))})['t'], v['what'], v['since']) if v['since'] else ''
    jump = [{'day': facts['jump'][k]} for k in ('first_day', 'last_day')]
    _check_dates(v['what'], then + jump, 'what')
    _check_dates(v['clause'], then + later + jump, 'clause')
    _check_dates(v['why'], then + later + jump, 'why')
    heads = lambda rs: ' '.join('%s %s' % (r['headline'], r['outlet']) for r in rs)      # the 24 of 'i24NEWS' and 'France 24' is a name
    _check_numbers(v['what'], heads(then), 'what')
    _check_numbers(v['clause'], heads(then + later) + ' ' + context, 'clause')
    _check_numbers(v['why'], heads(then + later) + ' ' + context, 'why')
    order = [rows[0] for _, rows in parts if rows] + then        # the page links one report of each sentence first
    v['what_ids'], v['since_ids'] = list(dict.fromkeys(r['id'] for r in order if r in then)), [r['id'] for r in later]
    return v


def check_leads(obj, groups):
    out = {}
    for gid, rows in groups.items():
        t = _clean((obj or {}).get(gid))
        from gpi_voice import fix_terms
        t = fix_terms({'t': t})['t']
        if not t or len(t.split()) > 22 or len(_sentences(t)) != 1 or not t.endswith('.'):
            raise Broken('the sentence for "%s" must be one sentence of 18 words at most' % gid)
        bad = _BANNED.search(t) or _CAUSED.search(t) or _FORECAST.search(t) or _NONLATIN.search(t)
        if bad:
            raise Broken('the sentence for "%s" contains "%s"' % (gid, bad.group(0)))
        _check_numbers(t, ' '.join(r['clause'] for r in rows), gid)
        out[gid] = t
    return out


# ── the call ────────────────────────────────────────────────────────────
def _ask(system, facts, schema=None, earlier=None):
    """(object, usage). One Messages API call, with the settings that country_voice.py proved on Haiku 5.5."""
    import anthropic
    import gpi_voice as gv
    key = os.environ.get('ANTHROPIC_API_KEY')
    if not key:
        raise RuntimeError('ANTHROPIC_API_KEY not set')
    msgs = [{'role': 'user', 'content': json.dumps(facts, separators=(',', ':'), ensure_ascii=False, default=str)}]
    if earlier:
        msgs += [{'role': 'assistant', 'content': json.dumps(earlier[0], ensure_ascii=False)},
                 {'role': 'user', 'content': 'This breaks a rule: %s. Write the whole object again and keep every rule.' % earlier[1]}]
    client = anthropic.Anthropic(api_key=key, timeout=gv.VOICE_TIMEOUT_SEC, max_retries=1)
    kw = dict(model=MODEL, max_tokens=MAX_TOKENS, messages=msgs,
              system=[{'type': 'text', 'text': system, 'cache_control': {'type': 'ephemeral'}}],
              output_config={'format': {'type': 'json_schema', 'schema': schema}})
    try:
        msg = client.messages.create(thinking={'type': 'disabled'}, **kw)
    except Exception as e:
        if 'thinking' not in str(e).lower():        # a refused setting is not billed; try once without it
            raise
        msg = client.messages.create(**kw)
    text = ''.join(getattr(b, 'text', '') for b in msg.content if getattr(b, 'type', '') == 'text')
    if msg.stop_reason in ('refusal', 'max_tokens') or not text.strip():
        raise RuntimeError('no usable text: %s' % msg.stop_reason)
    u, (pin, pout) = msg.usage, gv._PRICES.get(MODEL, (0.10, 0.50))
    n = lambda k: getattr(u, k, 0) or 0
    cost = (n('input_tokens') * pin + n('output_tokens') * pout + n('cache_read_input_tokens') * pin * 0.1
            + n('cache_creation_input_tokens') * pin * 1.25) / 1e6
    try:
        import voice_budget
        voice_budget.add('shock', cost)
    except ImportError:
        pass
    return json.loads(text), {'in': n('input_tokens') + n('cache_read_input_tokens') + n('cache_creation_input_tokens'),
                              'out': n('output_tokens'), 'usd': round(cost, 6)}


def _room(rget, rset, who, cap, day):
    """True when one more call is allowed today, and counts it."""
    try:
        import voice_budget
        if not voice_budget.allow('shock'):
            return False
    except ImportError:
        pass
    n = int((rget(CALLS_KEY % (who, day)) or {}).get('n', 0))
    total = int((rget(CALLS_KEY % ('all', day)) or {}).get('n', 0)) if who != 'lead' else 0
    if n >= cap or total >= TOTAL_CAP:
        return False
    rset(CALLS_KEY % (who, day), {'n': n + 1}, 2 * 86400)
    if who != 'lead':
        rset(CALLS_KEY % ('all', day), {'n': total + 1}, 2 * 86400)
    return True


def _write(system, facts, schema, test, room, ask):
    """(checked result, usage) or (None, reason). A broken text goes back once."""
    earlier, spent = None, {'in': 0, 'out': 0, 'usd': 0.0, 'calls': 0}
    for last in (False, True):
        if not room():
            return None, 'daily cap reached' + (' after: %s' % earlier[1] if earlier else '')
        obj, u = ask(system, facts, schema, earlier)
        spent = {'in': spent['in'] + u['in'], 'out': spent['out'] + u['out'], 'usd': round(spent['usd'] + u['usd'], 6), 'calls': spent['calls'] + 1}
        try:
            return test(obj, last), spent
        except Broken as e:
            earlier = (obj, str(e))
            print('[Shock Voice] refused, %s: %s | %s' % (facts.get('country') or 'opening lines', e, json.dumps(obj, ensure_ascii=False)[:900]))
    return None, 'broken twice: %s' % earlier[1]


# ── what the page gets ──────────────────────────────────────────────────
def _subject_words(item):
    """'Cuba', or the article's own name without its brackets: 'Al-Shabaab', 'the M23 campaign'."""
    a = re.sub(r"\s*\([^)]*\)", '', item['article']).strip()
    a = 'the ' + a if re.search(r'(?i)\b(?:campaign|war|conflict|crisis|canal|protests)$', a) and not a.lower().startswith('the ') else a
    from gpi_voice import fix_terms
    return item['name'] if item['article'] == item['name'] else fix_terms({'t': a})['t']


def readers(item, named=False):
    """'On the busiest day, December 27, Cuba's Wikipedia page had about 10 times its usual readers.'"""
    r = item['ratio']
    times = '%d' % round(r) if r >= 3 else ('%.1f' % r).rstrip('0').rstrip('.')
    if named:                       # the sentence before it has named the day and the subject
        return 'That day, this Wikipedia page had about %s times its usual readers.' % times
    who = _subject_words(item)
    page = "%s\u2019s Wikipedia page" % who if who == item['name'] and who[-1:] != 's' else 'the Wikipedia page on %s' % who
    return 'On the busiest day, %s, %s had about %s times its usual readers.' % (day_words(item['peak_day']), page, times)


_COUNT = ('', 'the day', 'two days', 'three days', 'four days', 'five days', 'six days', 'seven days', 'eight days', 'nine days', 'ten days')


def _came_first(item, v):
    """'Readers had begun to look up Cuba two days before, after US threats of military action.' Or '' when the
    later event did not come after every day of the jump: then the order is not certain."""
    m = _DATES.search(v['since'])
    if not m:
        return ''
    first, last = _day(item['first_day']), _day(item['last_day'])
    when = datetime.strptime('%s %s %d' % (m.group(1), m.group(2), last.year), '%B %d %Y').replace(tzinfo=timezone.utc)
    if when < last - timedelta(days=180):
        when = when.replace(year=last.year + 1)
    gap = (when - first).days
    if when <= last or not 1 <= gap < len(_COUNT):
        return ''
    return 'Readers had begun to look up %s %s before%s.' % (_subject_words(item), _COUNT[gap], ', after ' + v['before'] if v.get('before') else '')


def _fits(rec, item):
    """A saved text belongs to this jump, also when the jump has grown by a day since."""
    if not rec or not rec.get('view') or rec.get('article') != item['article'] or rec.get('first_day') != item['first_day']:
        return False
    late = [s['date'][:10] for s in rec.get('sources') or [] if s.get('since')]
    return rec.get('last_day') == item['last_day'] or not late or min(late) > item['last_day']


def _why_for(why, event, rest):
    """The reason that may stand next to this event on a page that shows no more. The reason of another event brings its own
    sentence with it. When no sentence is its own, a space: the page then shows the event and the link."""
    if _why_fits(why, event, rest):
        return why
    own = max(rest, key=lambda s: (len(_kinds(s) & _kinds(why)), len(_stems(s) & _stems(why))), default='')
    return '%s %s' % (own, why) if own and _why_fits(why, own) else ' '


def prose(item, rec):
    """The finished text in parts, or None when no valid text is saved."""
    if not _fits(rec, item):
        return None
    v = rec['view']
    parts = {}
    if v['explained']:
        since = re.sub(r'^Later, (\w)', lambda m: m.group(1).upper(), v['since'])
        first = _came_first(item, v) if since else ''
        if first:                   # the newest event opens the text; the cause of the jump is second
            said = [since, first, '' if v.get('before') else v['what'], v['why']]
        else:
            said = [v['what'], v['why'], since]
        # The world page shows the first two. The country page also shows what led up to it, when the text above leaves it out.
        event, rest = _first_and_rest(v['what'], since)
        parts = {'happened': event, 'why': _why_for(v['why'], event, rest), 'led_up': v['what'] if first and v.get('before') else ''}
    else:
        said = [NOT_CLEAR % (_subject_words(item), day_words(item['peak_day'])), v['what'] or NO_REPORT]
    said = ' '.join(x for x in said if x)
    count = readers(item, not v['explained'] and not v['what'])
    proof = '%s %s' % (count, CLOSING)
    return {'explained': v['explained'], 'said': said, 'readers': count, 'evidence': proof, 'plain': '%s %s' % (said, proof),
            'clause': v['clause'] or 'The cause is not clear yet', 'sources': (rec.get('sources') or [])[:5],
            'written_at': rec.get('generated_at'), 'by_ai': bool(rec.get('model')),
            **parts, **({'newer': rec['newer']} if rec.get('newer') and not v['since'] else {})}


def _newer(since):
    """The report of an act that came after the jump and is not in the text: the page shows it as a newer report."""
    no = {(r['date'][:10], k) for r in since for k in _FAMILY if _DENIED.search(_fold(r['title'])) and _FAMILY[k].search(_fold(r['title']))}
    acts = [r for r in since if _weight(r) == 2 and not is_state(r['outlet']) and not _ONLY_SAID.search(_fold(r['title']))
            and not any(day == r['date'][:10] and _FAMILY[k].search(_fold(r['title'])) for day, k in no)]
    return {k: acts[-1][k] for k in ('title', 'outlet', 'link', 'date')} if acts else None


def _against_rules(view):
    """A saved text that tells of a disputed act, or in which an outlet accuses somebody. The other texts stay."""
    v = view or {}
    return bool(_DISPUTE.search(v.get('since') or '') or _OUTLET_ACTS.search(v.get('what') or ''))


def _refresh_country(item, rget, rset, now, ask, records, log):
    c, day = item['country'], now.date().isoformat()
    slug = {'usa': 'us', 'united_kingdom': 'uk', 'ivory_coast': 'cote_d_ivoire', 'estonia': 'baltics', 'latvia': 'baltics', 'lithuania': 'baltics'}.get(c, c)
    payload = rget('rhetoric:%s:latest' % slug)
    payload = payload if isinstance(payload, dict) else {}
    rows = reports(item, payload, records, (rget(REPORTS_KEY % c) or {}).get('rows'))
    then, since = split(item, rows)
    rset(REPORTS_KEY % c, {'rows': (then + since)}, KEEP)        # the trackers forget after a few days; the flag stays seven
    rec = rget(VOICE_KEY % c) or {}
    fp = fingerprint(item, then, since, payload)
    if _against_rules(rec.get('view')):
        rec.pop('view')                      # a saved text that a newer rule bars: write it again, and do not show it until then
    old = rec.get('view') or {}
    wrong = bool(old.get('explained') and rec.get('why_seen') != __version__ and not _why_fits(old['why'], *_first_and_rest(old['what'], old['since'])))
    if rec.get('fingerprint') == fp and _fits(rec, item) and not wrong:
        if rec.get('newer') != _newer(since):                     # the text stays, the newer report below it follows the news
            rset(VOICE_KEY % c, dict(rec, newer=_newer(since)), KEEP)
        return 'reused'
    base = {'country': c, 'article': item['article'], 'first_day': item['first_day'], 'last_day': item['last_day'], 'fingerprint': fp,
            'generated_at': now.isoformat(timespec='seconds'), 'version': __version__}
    if not any(not is_state(r['outlet']) for r in then):
        rset(VOICE_KEY % c, dict(base, view={'explained': False, 'what': '', 'why': '', 'since': '', 'clause': ''}, sources=[]), KEEP)
        return 'no report from those days'
    facts = pack(item, payload, then, since, page=(rget('country_voice:%s:latest' % slug) or {}).get('view'))
    view, info = _write(SYSTEM, facts, SCHEMA, lambda o, last: check(o, facts, last), lambda: _room(rget, rset, '%s:%s' % (c, __version__), COUNTRY_CAP, day), ask)
    if view is None:
        rec = dict(rec, last_error=info, last_error_at=base['generated_at'], **({'why_seen': __version__} if wrong and 'cap' not in info else {}))
        if not (rec.get('view') or {}).get('explained') and len(_heard(then)) >= 3:
            rec.pop('view', None)            # an old "not clear" is wrong when the reports do tell something: the plain sentence is right
        rset(VOICE_KEY % c, rec, KEEP)
        return 'not written (%s)' % info
    by_id = {**{'b%d' % (i + 1): r for i, r in enumerate(then)}, **{'s%d' % (i + 1): dict(r, since=True) for i, r in enumerate(since)}}
    src, used = [], set()
    for i in view['what_ids'] + view['since_ids']:
        k = (outlet_key(by_id[i]['outlet']), i[0])
        if k not in used:
            used.add(k)
            src.append(by_id[i])
    src = [s for s in src if not s.get('since')][:3] + [s for s in src if s.get('since')][:2]
    src.sort(key=lambda s: s['date'])
    rset(VOICE_KEY % c, dict(base, view=view, sources=src, newer=_newer(since), why_seen=__version__, model=MODEL, usage=info), KEEP)
    log.append(info['usd'])
    return 'written, $%.5f' % info['usd']


def groups_of(active):
    """{'all': [...], 'africa': [...]}: the groups with two or more told events. Only they need an opening sentence."""
    out = {}
    for a in active:
        if (a.get('prose') or {}).get('explained'):
            for g in ('all', a.get('region') or '?'):
                out.setdefault(g, []).append({'country': a['name'], 'clause': a['prose']['clause']})
    out.pop('?', None)
    return {g: rows for g, rows in out.items() if len(rows) >= 2}


def _refresh_leads(active, rget, rset, now, ask):
    groups = groups_of(active)
    if not groups:
        return {}
    fp = hashlib.sha256(json.dumps([PROMPT_VERSION, groups], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    rec = rget(LEAD_KEY) or {}
    if rec.get('fingerprint') == fp and rec.get('leads'):
        return rec['leads']
    schema = {'type': 'object', 'additionalProperties': False, 'required': sorted(groups), 'properties': {g: {'type': 'string'} for g in groups}}
    try:
        leads, info = _write(LEAD_SYSTEM, groups, schema, lambda o, last: check_leads(o, groups),
                             lambda: _room(rget, rset, 'lead', LEAD_CAP, now.date().isoformat()), ask)
    except Exception as e:
        leads, info = None, str(e)[:120]
    if not leads:
        print('[Shock Voice] lead lines not written: %s' % info)
        return {}                                    # an old lead may speak of a country that is gone
    rset(LEAD_KEY, {'leads': leads, 'fingerprint': fp, 'generated_at': now.isoformat(timespec='seconds'), 'model': MODEL, 'usage': info}, KEEP)
    return leads


def attach(out, rget):
    """Put the saved texts on the list. No call."""
    for item in out['active']:
        try:
            p = prose(item, rget(VOICE_KEY % item['country']))
        except Exception as e:
            print('[Shock Voice] %s not shown: %s' % (item['country'], str(e)[:100]))
            p = None
        if item.get('new_day'):          # the purple alert may not open with older news when a newer act was left out
            from shock_watch import alert_until
            item['alert_until'] = None if p and (rget(VOICE_KEY % item['country']) or {}).get('view', {}).get('dropped') else alert_until(item)
        if p:
            item['prose'] = p
        else:
            item.pop('prose', None)
    return out


def refresh(out, rget, rset, now=None, ask=None):
    """Called by shock_watch.py after each read (every 6 hours) and between two reads (every 2 hours), on one instance."""
    now, ask, log = now or datetime.now(timezone.utc), ask or _ask, []
    if not out['active']:
        return out
    try:
        import gpi_countries as g
        first = min(_day(a['first_day']) for a in out['active']) - timedelta(days=DAYS_BEFORE)
        days = [(first + timedelta(days=i)).strftime('%Y-%m-%d') for i in range((now - first).days + 1)]
        records = list(g.read_days(days).values())
    except Exception as e:
        print('[Shock Voice] day records not read: %s' % str(e)[:100])
        records = []
    t0 = time.time()
    for item in out['active']:
        try:
            status = _refresh_country(item, rget, rset, now, ask, records, log)
        except Exception as e:
            status = 'failed: %s' % str(e)[:140]
        print('[Shock Voice] %s: %s' % (item['country'], status))
    attach(out, rget)
    out['leads'] = _refresh_leads(out['active'], rget, rset, now, ask)
    print('[Shock Voice] %d text(s), $%.5f, %.0fs' % (sum('prose' in a for a in out['active']), sum(log), time.time() - t0))
    return out
