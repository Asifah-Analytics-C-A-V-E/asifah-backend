"""
country_voice.py -- Asifah Analytics -- ME backend -- v2.0.0
6 December 2026, new rules 28 December 2026
================================================================================
THE PLAIN-LANGUAGE VOICE FOR COUNTRY RHETORIC PAGES

WHAT IT DOES
  The GPI, the five regional pages and the three trackers already carry a
  plain-language read. Country pages did not. This module reads a country
  tracker's own cached output (rhetoric:<country>:latest -- every backend
  writes to the same Upstash), packs it into a compact FACT SHEET, and asks
  Claude to write it up for a reader at any level, in the Minto pyramid:
      headline          what happened, and where
      so_what           why it matters: the people there, the neighbours, the world
      unasked_question  the question a careful reader asks next
      read              what followed, the level, and the standing facts that explain it
      watch             two or three concrete things to look for

  Served by the ME backend at
      /api/country-voice?country=mali          -> one country (the page)
      /api/country-voice                       -> the enabled list + status
  The page script (resources/asifah-country-voice.js) puts it at the top of
  the So What card; the tracker's own deterministic prose stays underneath.

WHY ON THE ME BACKEND
  One API key, one $20 Console cap, one set of counters -- the same reason the
  regional voice lives here. The facts are already in the shared Redis.

THE RULES OF THE TEXT (28 December 2026)
  * News is what the tracker saved with its level, and what followed it. What a signal explains (a blockade
    since January, a grid that covers a third of demand) is a standing fact and is never called new.
  * Code checks every answer with the checks of regional_voice.py, and three of its own: an old fact told as
    new, an amount with another subject ("blackouts cover a third"), a headline with no event in it.
    A text that breaks a rule goes back with the rule, twice at most. If it still breaks one, a new event gets
    a short text that code builds, and any other change leaves the last text on the page.

COST GUARDRAILS (same rules as gpi_voice / regional_voice)
  1. Rewrite a country ONLY when its facts change: the level, the event, what followed it, the page's own
     reads, the standing facts. Not scores, counts, headlines or timestamps.
  2. ?force / ?refresh on a TRACKER never reaches this module. Reading
     /api/country-voice never calls Claude. A manual rewrite needs
     &refresh=<VOICE_REFRESH_TOKEN> (typed by hand; it is never in code).
  3. Two write-ups a country a day. A third one waits for a new event on two outlets or a level that moved.
     44 in all a day, and the last six wait for events too. 15 minutes between two. voice_budget.py holds
     the month. New rules (PROMPT_VERSION) write each page once, outside the daily limits: about $0.04.
  4. Haiku 5.5 by default (COUNTRY_VOICE_MODEL): about a tenth of a cent per
     write-up. Thinking off. Outer fence: the Console's $20/month cap.
  5. Any other failure -> the last good write-up stays, or nothing; the page then
     shows the tracker's own prose. Never blank.
  6. Only countries in ENABLED are ever written. A page gets the voice when
     its country is added here (the per-page routine as each page is touched).

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
import json
import time
import hashlib
import threading
from datetime import datetime, timezone

import gpi_voice as _gv
import voice_levels as _vl

__version__ = '2.0.0'   # Dec 28 2026 (b): the text names the event first, a standing fact is never told as new, and code checks every answer (the same checks as regional_voice.py). The third write of a day waits for a new event or a new level. 1.1.0 Dec 28 2026: the event that sets the level leads the write-up, and a new event may use a third write that day (the total cap stays). 1.0.9 Dec 21 2026 (b): Honduras enabled (rhetoric-honduras.html + honduras-stability.html); total cap 42 -> 44 (22 pages x 2 refreshes). 1.0.8 Dec 21 2026: Bolivia enabled (rhetoric-bolivia.html + bolivia-stability.html); total cap 40 -> 42 (21 pages x 2 refreshes). 1.0.7 Dec 19 2026 (b): total cap 28 -> 40 so all 20 pages get both daily refreshes. 1.0.6 Dec 19 2026: Yemen and Saudi Arabia enabled (four-scale So What on their rhetoric pages); string theatre_level read from theatre_escalation_level; standing page questions for both; total cap 24 -> 28. 1.0.5 Dec 18 2026: Haiku runs with thinking off (between_tools is Sonnet-only, so Haiku fell back to adaptive thinking that used up max_tokens and returned no text); 2000-token room; stop_reason checked before parsing. 1.0.4 Dec 6 2026 (e): Panama enabled. 1.0.3 Dec 6 2026 (d): the eight WHA rhetoric pages enabled (Argentina, Paraguay, Mexico, Canada, Chile, Peru, Cuba, Venezuela); WHA payload shapes packed (red-lines list, summary dict, name, China-US drift band); the unasked question always reaches region, hemisphere/continent and world (prompt country-v2); total cap 24. 1.0.2 Dec 6 2026 (c): Dec 6 2026 (c): Niger, CAR and the DRC enabled. 1.0.1 Dec 6 2026 (b): Somalia + Sudan enabled; older payload shapes (interpretation so_what dict, junction / compound / multi-hub trajectory reads) packed too. 1.0.0 Dec 6 2026
PROMPT_VERSION = 'country-v4'      # part of the fingerprint: a prompt upgrade rewrites once, outside the daily limit

# Pages with the voice. Add a country the day its page gets the script line.
ENABLED = tuple(c.strip() for c in os.environ.get(
    'COUNTRY_VOICE_LIST', 'mali,burkina_faso,ghana,cote_d_ivoire,somalia,sudan,niger,car,drc,'
                           'argentina,paraguay,mexico,canada,chile,peru,cuba,venezuela,panama,'
                           'yemen,saudi_arabia,bolivia,honduras').split(',') if c.strip())

COUNTRY_VOICE_MODEL = os.environ.get('COUNTRY_VOICE_MODEL', 'claude-haiku-5-5')
COUNTRY_DAILY_CAP   = int(os.environ.get('COUNTRY_VOICE_DAILY_CAP', '2'))
COUNTRY_TOTAL_CAP   = int(os.environ.get('COUNTRY_VOICE_TOTAL_CAP', '44'))   # Dec 21 2026 (b): 42 -> 44 (Honduras: 22 pages x 2 refreshes). Dec 21 2026: 40 -> 42 (Bolivia: 21 pages x 2 refreshes). Dec 19 2026: 28 -> 40; 28 ran out before Yemen + Saudi
EVENT_EXTRA         = 1          # a day has room for one more write of a country when a new event or level comes
EVENT_ROOM          = 6          # of the total, writes that only a new event or level may use
COUNTRY_MIN_GAP     = int(os.environ.get('COUNTRY_VOICE_MIN_GAP_SEC', '900'))
COUNTRY_MAX_TOKENS  = 1400
COUNTRY_TRIES       = 3          # a text that breaks a rule goes back with the rule, twice at most
# Haiku 5.5 rejects 'between_tools' (Sonnet 5.5 only). Without a valid setting it
# thinks by default, and the thinking counts against max_tokens. 'disabled' is
# accepted on Haiku 5.5 at effort high or below (its default effort is medium).
COUNTRY_THINKING    = os.environ.get('COUNTRY_VOICE_THINKING', 'disabled')
LOOP_INTERVAL_SEC   = int(os.environ.get('COUNTRY_VOICE_INTERVAL_SEC', str(3 * 3600)))
LOOP_FIRST_DELAY    = int(os.environ.get('COUNTRY_VOICE_FIRST_DELAY_SEC', '900'))
NEW_HOURS           = 72
STALE_HOURS         = 36

TRACKER_KEY = 'rhetoric:%s:latest'

# Dec 19 2026: standing questions for pages whose tracker carries no
# 'unasked_question' of its own. Rachel's rhetoric-tracker questions.
PAGE_QUESTIONS = {
    'yemen': ('What do the Houthi strikes on Saudi Arabia and the fight for Taiz mean for Yemen, '
              'the Red Sea and Gulf, the wider region and the world, including the US-Iran war, '
              'and do sources show the Houthis coordinating with Hezbollah or other Iran-aligned groups?'),
    'saudi_arabia': ('What does the Houthi missile and drone campaign on Saudi Arabia mean for the kingdom, '
                     'the Gulf, the wider region and world energy markets, and does it make a renewed '
                     'US-Iran war more or less likely?'),
}
DISPLAY_NAMES = {'yemen': 'Yemen', 'saudi_arabia': 'Saudi Arabia'}
LATEST_KEY  = 'country_voice:%s:latest'
FACTS_KEY   = 'country_voice:%s:facts'
MEMORY_KEY  = 'country_voice:%s:memory'
CALLS_KEY   = 'country_voice:calls:%s:%s'          # % (country|all, YYYY-MM-DD)
RULES_KEY   = 'country_voice:rules:%s:%s'          # % (PROMPT_VERSION, country): the one rewrite after new rules
SHORT_LABEL = 'Short read, built from the newest tracker reports'
VOICE_TTL   = 14 * 24 * 3600
MEMORY_TTL  = 60 * 24 * 3600

_lock = threading.Lock()
_running = {'busy': False}


# ════════════════════════════════════════════════════════════════════════
# THE WRITER'S INSTRUCTIONS
# ════════════════════════════════════════════════════════════════════════
SYSTEM_PROMPT = """You write the top text of one country's page of Asifah Analytics, an open-source geopolitical monitor. Your reader is a general reader who has not followed this country. After ten seconds, this reader must know what happened and why it matters. Use only the fact sheet.

THE ORDER (MINTO): the answer first, then the support.
- "headline": what happened, and where. One sentence, 16 words at most. Name the actor, the act and the place. If "since_then" has a bigger act by a government than the first event, name both: "Cuba breaks diplomatic ties with the US after a US strike on Havana". If "what_happened" is empty, say what the news is about, or that no new event stands out. Never give a level, a score, or a word such as "pressure", "standoff" or "tension" in place of the event.
- "so_what": why this event matters. Two or three sentences, 60 words at most. The first sentence says what the event changes for the people there, and it names the event by its short name. Then the neighbours, then the world. Say how one leads to the other. Use "about_the_event" and "judgment" first, then "why_it_matters", "background" and "ripples". Stop at the last step that the facts support. Do not repeat the headline.
- "unasked_question": the question that a careful reader asks next. One sentence, 35 words at most. It goes beyond the border: the region, the continent or the world. "page_question" is the standing one: make it fit this week if the facts allow. Name the event or the place in it. Never ask what the facts cannot help to answer.
- "read": 70 to 130 words. First what followed the event ("since_then", "also_confirmed"). Then the level once, in this form: "Cuba is at L4, a coercion posture." If "level_change" is there, give the event and the move in one sentence: "Honduras rose from L2 to L3 after more than one outlet reported a mass killing." Then one or two standing facts that explain it. End with one sentence on what stays quiet or what no two outlets have confirmed.
- "watch": two or three items, 18 words at most each. Each starts with "Whether" and names the place and the event that would change the picture.

NEW AND OLD
- News is only in "what_happened", "since_then", "about_the_event", "also_confirmed", "changed_this_week" and "level_change". Only those may be called new, and only those may stand with "this week", "today", "now faces" or "recently".
- "background", "why_it_matters", "ripples", "fronts" and "steady" are standing facts. They were true before this week. Use them to explain. Never call them new, and never write that they rise, grow, tighten or get worse. A long war goes on: say so briefly.
- "judgment" holds Asifah's own readings, not reports. Use two at most, and start each with "Asifah judges that".
- "one_outlet_says" is not confirmed. Say "one outlet reports", or leave it out.
- "previous_read" is your last text. If the event is the same, say what is different now.

WHO DOES WHAT
- Keep the subject and the object of each fact. If the facts say "the grid covers a third of demand", then the grid covers it, and the power cuts do not. Take a number with the same subject and the same verb as in the fact sheet.
- What a government, an armed group or state media says is a claim. Name who says it. Never repeat it as a fact.

FACTS
- State "what_happened" as it stands. Keep its caution: "more than one outlet reports" stays a report.
- "reports" are headlines on the same event. Take the place and the number of people from them, and name the outlet once if only one gives them.
- "topic" means that there is news on a subject, but no single act was saved. Then use a headline in "reports" that tells an act, and name its outlet. A headline that does not fit the country is noise. Leave it out.
- Never add a fact, a name, a number, a date or a cause that the fact sheet does not give. Never write that something will happen, could spread or is likely. Give no advice.
- "could", "may" and "might" are guesses. Use one only where the fact sheet uses it for the same thing.
- Take no side. Never say what a government must, should, has to or needs to do.
- If "stale" is true, say in "read" that the newest reports are older than usual.

CLEAR TO EVERY READER
- Name the main event once in full: "a US strike on Cuba". After that use a short name that can mean only that event: "the strike".
- Each sentence says which event or place it is about. Not "No deaths are reported" but "No two outlets have reported deaths from the strike so far".
- A reaction says what it is: condemns, opposes, backs, offers aid, warns. Never only "answered", "reacted" or "responded".
- Tell each event once. Join the countries that did the same.
- Nothing about how Asifah works: no scan, no "unread", no "we". No label in front of a sentence, such as "In Cuba:".

PLAIN ENGLISH (ASD-STE100 STYLE)
- One idea in a sentence. 20 words is the aim, and 24 is the most.
- Active voice, with a named actor: "Gunmen killed 30 people", not "30 people were killed".
- Simple tenses and common words. One word for one thing. No more than three nouns in a row. No idiom, no metaphor, no hype.
- No semicolon, no dash between clauses, no colon. No question outside "unasked_question".
- Write in English. Translate headlines. Spell it "Hizballah". Explain a group's name in two to four words the first time: "the RSF militia".

NEVER WRITE these words: signal, rhetoric score, vector, theatre, tripwire, convergence, red line, spoke, wheel, tracker, fact sheet, composite, inbound pressure, standoff hardening, pressure building, armed incident, war footing, unprecedented.

OUTPUT: only the JSON object with the keys headline, so_what, unasked_question, read, watch."""

OUTPUT_SCHEMA = {
    'type': 'object',
    'properties': {
        'headline':         {'type': 'string'},
        'so_what':          {'type': 'string'},
        'unasked_question': {'type': 'string'},
        'read':             {'type': 'string'},
        'watch':            {'type': 'array', 'items': {'type': 'string'}},
    },
    'required': ['headline', 'so_what', 'unasked_question', 'read', 'watch'],
    'additionalProperties': False,
}


# ════════════════════════════════════════════════════════════════════════
# THE CHECKS (after every write-up; the common ones live in regional_voice.py)
# ════════════════════════════════════════════════════════════════════════
_NEW_RX = re.compile(r"\b(?:new|newly|fresh|recent|recently|latest|this week|today|this morning|just)\b(?! (?:york|zealand|delhi|jersey|mexico|caledonia|guinea|orleans)\b)"
                     r"|\b(?:tighten|escalat|worsen|sharpen|intensif|harden|ris(?=e[sn]?\b|ing\b)|grow(?=s|ing|n\b)|deepen)\w*", re.I)
_NOT_NEW_RX = re.compile(r"\b(?:not|no|nothing|never|without)\b(?: \w+){0,2} (?:new|newly|fresh|recent|latest|worse)\b|\blong[- ]running\b|\bsince (?:\w+ )?(?:19|20)\d\d\b", re.I)
_LEVEL_TALK_RX = re.compile(r"\b(?:standoff|tensions?|pressure|escalation|confrontation|coercion|posture|crisis level)\b", re.I)
_AMOUNT_RX = re.compile(r"\b(?:a |one |two |three )?(?:third|half|quarter|fifth|tenth)s?\b(?! (?:time|strike|attack|wave|country|week|day|month|year|round|party)\b)|\d+(?:[.,]\d+)*(?: ?%| percent)?", re.I)
_SMALL_WORDS = frozenset('a an the of in on at to for from by with and or but that which who this these those it its they their he she his her is are was were be been being has have had '
                         'only about already more less than most some all also so far over under around up as after before since inside across while when there where not no two or outlets '
                         'outlet report reports reported say says said still now then both each other'.split())


def _stems(text, skip=()):
    out = set()
    for w in re.findall(r"[^\W\d_]{3,}", str(text or '').lower()):
        if w not in _SMALL_WORDS:
            w = re.sub(r"(?:ies|ied)$", 'y', w)
            out.add(re.sub(r"(?:ing|ed|es|s|e)$", '', w) if len(w) > 4 else w.rstrip('s'))
    return out - set(skip)


def _old_as_new(one, news, old, skip):
    """The words that call a standing fact new, or ''. Each part of the sentence is held against the news and the standing facts."""
    for part in re.split(r"[;,:]\s+|\s(?:and|but|while|as|so)\s", one):
        m = _NEW_RX.search(part)
        if not m or _NOT_NEW_RX.search(part):
            continue
        mine = _stems(_NEW_RX.sub(' ', part), skip)
        near = lambda rows: max([len(mine & _stems(x, skip)) for x in rows] or [0])
        if near(old) >= 2 and near(old) > near(news):
            return m.group(0)
    return ''


def _amounts(text):
    """[(amount, the words before it)] in one sentence."""
    return [(re.sub(r"^(?:a|one) ", '', m.group(0).lower()).strip(), text[:m.start()]) for m in _AMOUNT_RX.finditer(text)
            if not re.fullmatch(r'(?:19|20)\d\d', m.group(0))]


def _wrong_subject(one, lines, skip):
    """(what the text says, what the facts say) when an amount got another subject, or None.
    "Blackouts cover a third of demand" against "The grid covers a third of evening demand"."""
    def side(before):
        words = [w for w in re.findall(r"[^\W\d_]{3,}", before) if w.lower() not in _SMALL_WORDS]
        if len(words) < 2:
            return None
        verb = next(iter(_stems(words[-1])), '')
        if not verb or words[-1].lower() in ('billion', 'million', 'thousand', 'hundred', 'percent'):
            return None
        return verb, _stems(' '.join(words[-4:-1]), skip)
    for amount, before in _amounts(one):
        mine = side(before)
        if not mine or not mine[1]:
            continue
        same = []
        for x in lines:
            for a2, b2 in _amounts(x):
                fact = side(b2) if a2 == amount else None
                if fact and fact[0] == mine[0] and fact[1]:
                    same.append((fact[1], x))
        if same and not any(mine[1] & f for f, _x in same):
            return ' '.join(before.split()[-6:] + [amount]), same[0][1][:110]
    return None


def check(obj, facts):
    """(clean view, [hard rules broken], [soft rules broken]). Raises ValueError when there is no text at all."""
    import regional_voice as _rv
    row = {'id': facts.get('id') or '', 'country': facts['country'], 'level': facts['level'], 'was': facts.get('was'), 'topic': facts.get('topic'),
           'what_happened': facts.get('what_happened'), 'reports': facts.get('reports'),
           'since_then': [x for k in ('since_then', 'about_the_event', 'judgment', 'also_confirmed', 'changed_this_week') for x in facts.get(k) or []]}
    view, hard, soft = _rv.check(obj, dict(facts, countries=[row]))
    q = ' '.join(str(obj.get('unasked_question') or '').split())
    if q:
        view['unasked_question'] = _gv.fix_terms({'q': q})['q'][:300]
        if not q.endswith('?'):
            hard.append('"unasked_question" is not a question')
        bad = _rv._BANNED_RX.search(q)
        if bad:
            hard.append('"unasked_question" uses "%s"' % bad.group(0))
        if len(q.split()) > 42:
            soft.append('"unasked_question" has %d words, and 35 is the most' % len(q.split()))
    else:
        hard.append('"unasked_question" is empty')
    acts = facts.get('what_happened') or []
    talk = _LEVEL_TALK_RX.search(view['headline'])
    if talk and acts and talk.group(0).lower() not in ' '.join(acts + (facts.get('since_then') or [])).lower():
        hard.append('the headline says "%s" and not what happened. Name the event: "%s"' % (talk.group(0), acts[0][:90]))
    skip = _stems(facts['country'])
    if acts and not (_stems(view['headline'], skip) & _stems(' '.join(acts + (facts.get('since_then') or [])
                                                                     + [r.get('headline') or '' for r in facts.get('reports') or []]), skip)):
        hard.append('the headline does not name the event: "%s"' % acts[0][:90])
    if acts and not (_stems(view['so_what'], skip) & _stems(' '.join(acts + (facts.get('since_then') or []) + [view['headline']]), skip)):
        soft.append('"so_what" does not say what the event changes. Name the event in its first sentence')
    news = acts + row['since_then'] + [facts.get('level_change') or ''] + [r.get('headline') or '' for r in facts.get('reports') or []]
    old = _standing(facts)
    for f, text in [('headline', view['headline']), ('so_what', view['so_what']), ('unasked_question', q), ('read', view['read'])]:
        for one in _vl.sentences(text) or [text]:
            word = _old_as_new(one, news, old, skip)
            if word:
                hard.append('"%s" says "%s" of a standing fact: "%s". It was true before this week' % (f, word, one[:110]))
            swap = _wrong_subject(one, old + news, skip)
            if swap:
                hard.append('"%s" gives an amount the wrong subject: "%s". The fact is: "%s"' % (f, swap[0], swap[1]))
    return view, hard, soft


def _standing(facts):
    """The sentences that were true before this week."""
    out = []
    for k in ('why_it_matters', 'background', 'steady'):
        out += [one for x in facts.get(k) or [] for one in _vl.sentences(x)]
    out += [one for r in facts.get('ripples') or [] for k in ('country', 'region', 'continent', 'world') if r.get(k) for one in _vl.sentences(r[k])]
    return out


# ════════════════════════════════════════════════════════════════════════
# FACT PACKER (generic: works on any tracker that follows the frame)
# What happened comes from the act or the reason that the tracker saved with its level.
# What a signal explains is a standing fact. It is never passed on as news.
# ════════════════════════════════════════════════════════════════════════
_SKIP_READS = ('l5_gate', 'red_lines', 'voices', 'voice_of_lane', 'recency', 'source_breakdown',
               'gate_reasons', 'outbound_spokes', 'pending_spokes', 'ripple_map', 'vector_labels',
               'vector_groups', 'vector_levels', 'vector_levels_platform', 'actor_summaries', 'fronts')


def _txt(t, n=260):
    t = ' '.join(_gv.strip_scores(str(t or '')).split())
    return t if len(t) <= n else t[:n - 1].rsplit(' ', 1)[0] + '…'


def _plain(state):
    return str(state or '').replace('_', ' ')


def _reads(payload):
    """Every top-level {state, reading} block is a signature read."""
    out = []
    for k, v in payload.items():
        if k in _SKIP_READS or not isinstance(v, dict):
            continue
        if 'state' in v and ('reading' in v or 'headline' in v):
            out.append({'id': k, 'state': v.get('state'),
                        'state_words': _plain(v.get('state')),
                        'reading': _txt(v.get('reading') or v.get('headline'), 360)})
    # v1.0.1 -- older trackers: junction / compound convergence and multi-hub trajectories
    wc = payload.get('wheel_convergence')
    if isinstance(wc, dict) and 'converged' in wc:
        out.append({'id': 'wheel_convergence', 'state': 'converged' if wc.get('converged') else 'not_converged',
                    'state_words': ('several outside powers active at once: %s' % ', '.join(wc.get('active_wheels') or [])
                                    if wc.get('converged') else 'outside powers not converging'),
                    'reading': _txt(wc.get('headline'), 300) or 'No convergence of outside powers this scan.'})
    cc = payload.get('compound_convergence')
    if isinstance(cc, dict) and 'compound_risk_active' in cc:
        out.append({'id': 'compound_risk', 'state': 'active' if cc.get('compound_risk_active') else 'inactive',
                    'state_words': 'war, hunger and the economy tightening together' if cc.get('compound_risk_active')
                    else 'no compound tightening',
                    'reading': _txt('; '.join(cc.get('notes') or []), 300) or 'Compound risk not active this scan.'})
    for hub, tj in (payload.get('trajectories') or {}).items():
        if isinstance(tj, dict) and tj.get('direction'):
            out.append({'id': 'trajectory_%s' % hub, 'state': tj.get('direction'),
                        'state_words': '%s position %s (%s)' % (hub.capitalize(), tj.get('direction'),
                                                               _plain(tj.get('confidence'))),
                        'reading': 'Reporting points to %s\'s position here %s (%s).'
                                   % (hub.capitalize(), tj.get('direction'), _plain(tj.get('confidence')))})
    # v1.0.3 -- WHA engine trackers: the China-vs-US drift band is an instrument
    dr = payload.get('alignment_drift')
    if isinstance(dr, dict) and dr.get('band'):
        out.append({'id': 'china_us_drift', 'state': dr.get('band'),
                    'state_words': 'China-US balance: %s' % str(dr.get('band')).lower(),
                    'reading': _txt(dr.get('so_what_factor'), 300)})
    # the shared coast panel reads as one more instrument
    cw = payload.get('coast_watch')
    if isinstance(cw, dict) and cw.get('headline'):
        out.append({'id': 'coast_watch', 'state': ','.join(cw.get('reached_live') or []) or 'holds',
                    'state_words': 'coast reached: %s' % (', '.join(cw.get('reached_live') or []) or 'none live'),
                    'reading': _txt(cw.get('headline'), 300)})
    return out[:8]


def _fronts(payload):
    """The long wars on the page, and a front that reads L2 or higher."""
    out = []
    for k, f in (payload.get('fronts') or {}).items():
        if not isinstance(f, dict) or not (f.get('standing') or (f.get('level') or 0) >= 2):
            continue
        row = {'where': f.get('name') or f.get('label') or k, 'level': 'L%s' % (f.get('level') or 0)}
        if f.get('standing_since'):
            row['goes_on_since'] = str(f['standing_since'])[:4]
        if (f.get('worst') or {}).get('title'):
            row['newest_report'] = _txt(f['worst']['title'], 160)
        out.append(row)
    return out


# Lines about our own work: how much is written, how a read is made. A reader of the top text learns nothing from them.
_OWN_WORK_RX = re.compile(r"^Coverage of|counts reporting|\bthis (?:cycle|window|scan)\b|\bchecklist\b|evidence class|\(each 0|reads? [A-Z]{4,}|small spoke|quiet feed|\bbaseline\b|\bconfirmed by\b.*,"
                          r"|usual weekly level|reads as\b|without reporting|in reporting\b|is the signal|never score|Asifah", re.I)
_OUTLETS_RX = re.compile(r"\b(?:two|three|more than one|several|\d+)(?: or more)? (?:separate )?outlets\b", re.I)
# What others say about the event, and what nobody has confirmed: news, but not a new event.
_REACTION_RX = re.compile(r"^(?:No|One outlet)\b|\b(?:condemn|oppos|back|support|urg|call|offer|warn|criticiz|den(?:y|ie))\w*\b", re.I)


def _clean_lines(*texts, most=3, words=44):
    """Whole sentences that a general reader can read, in the tracker's own words."""
    import regional_voice as _rv
    out = []
    for text in texts:
        for one in _vl.clear(_vl.sentences(re.sub(r'\s--\s', ', ', _gv.clean(str(text or ''))))):
            if (one not in out and 4 <= len(one.split()) <= words and one[-1] in '.!\u201d"'
                    and not _OWN_WORK_RX.search(one) and not _rv._BANNED_RX.search(one) and not _vl.ORDERS_RX.search(one)):
                out.append(one)
    return out[:most]


def _why(country, payload, level):
    """The reason for the level: the act on the country's own page, or the reason saved in the regional summary."""
    act = payload.get('level_act')
    if isinstance(act, dict) and act.get('at') == level and level >= 3 and _txt(act.get('say')):
        i = act.get('item') if isinstance(act.get('item'), dict) else {}
        return {'reason': _txt(act['say'], 900), 'effects': [str(x) for x in act.get('effects') or []][:4], 'headline': i.get('title'),
                'outlet': i.get('outlet') or (i.get('source') if isinstance(i.get('source'), str) else ''), 'lifted_by': []}, True
    for region in _vl.REGIONS:
        t = ((_vl._rget(_vl.BLUF_KEY % region) or {}).get('theatre_summary') or {}).get(country)
        if isinstance(t, dict):
            why = t.get('level_reason')
            return (why if isinstance(why, dict) and t.get('level') == level else {}), False
    return {}, False


def _key(text):
    """An event in letters only, so a rising number is no new event."""
    return ' '.join(re.sub(r'[^a-z ]+', ' ', re.sub(r'\bthis week\b', '', str(text).lower())).split())[:120]


def pack(country, payload, mem, now):
    """(facts, new_memory). Memory holds the levels and the states of the page's own reads."""
    first_run = not mem
    states = dict(mem.get('states') or {})
    nowiso = now.isoformat()

    def is_new(first):
        if not first or first.startswith('before'):
            return False
        try:
            return (now - datetime.fromisoformat(first)).total_seconds() < NEW_HOURS * 3600
        except Exception:
            return False

    reads = _reads(payload)
    for r in reads:
        prev = states.get(r['id'])
        if not prev or prev.get('state') != r['state']:
            states[r['id']] = {'state': r['state'], 'since': ('before ' + nowiso[:10]) if (first_run or not prev) else nowiso}
        r['changed'] = is_new(states[r['id']]['since'])

    lvl = payload.get('theatre_level', 0) or 0
    if not isinstance(lvl, int):          # Dec 19 2026: Yemen's theatre_level is a label string
        lvl = payload.get('theatre_escalation_level', 0) or 0
    hist = [list(x) for x in mem.get('levels') or []]
    if not hist or hist[-1][1] != lvl:
        hist.append([nowiso, lvl])
    hist = hist[-20:]
    was = next((a[1] for a, b in zip(hist[-2:-1], hist[-1:]) if is_new(b[0])), None)      # a change in the last 72 hours is news

    scanned = (payload.get('last_updated') or payload.get('scan_date') or payload.get('scanned_at')
               or payload.get('timestamp'))
    try:
        stale = (now - datetime.fromisoformat(str(scanned).replace('Z', '+00:00'))).total_seconds() > STALE_HOURS * 3600
    except Exception:
        stale = True

    name = _vl._name(country) if country in _vl.NAMES else (payload.get('country_display') or payload.get('name') or DISPLAY_NAMES.get(country)
                                                            or _vl._name(country))
    signals = [x for x in (payload.get('top_signals') or [])[:8] if isinstance(x, dict)]
    why, own_act = _why(country, payload, lvl)
    h = _vl.happened(country, why)
    acts = h['acts'][:3] or ([_vl.event_line(country, lvl, why)] if why.get('lifted_by') else [])
    told = ' '.join(acts + h['effects']).lower()
    about = [x for x in _vl.clear(_vl.sentences(why.get('reason')))[1:] if own_act and re.sub(r'^In [^,]{3,30}, ', '', x).lower() not in told
             and not (h['effects'] and _REACTION_RX.search(re.sub(r'^No\b', '', x))) and not _vl._RULE_LINE.search(x) and not _vl.ORDERS_RX.search(x)]
    sw = payload.get('so_what') if isinstance(payload.get('so_what'), dict) else {}
    judged = [re.sub(r'^(?:In [^,]{3,30}, )?we judge that ', '', x, flags=re.I) for i in sw.get('indicators') or [] if isinstance(i, dict)
              for x in _vl.sentences(i.get('text')) if re.search(r'\bwe judge that\b', x, re.I)]
    confirmed, single, matters, standing = [], [], [x for x in h['why'][:3] if x not in about], []
    for x in signals:
        kind = str(x.get('category') or '')
        if x.get('evidence') and kind.startswith(('tripwire_', 'red_line_')):
            what = re.sub(r'^[^:]{2,40}: ', '', _gv.clean(str(x.get('short_text') or ''))).split(' -- ')[0]
            what = re.sub(r'^one outlet reports ', '', what).strip()
            if x['evidence'] == 'single_source':
                single.append(what)
            elif not (acts and x.get('level') == lvl):              # the act itself is told above
                confirmed.append('More than one outlet reports %s.' % what)
        w = x.get('what_it_means') if isinstance(x.get('what_it_means'), dict) else {}
        plain = str(w.get('plain') or x.get('meaning') or '')
        if not plain or re.search(r'\boutlets?\b', plain):       # it tells an event, and the rest says what would follow. No standing fact
            continue
        matters += _clean_lines(w.get('local'), w.get('regional'), w.get('continental'), w.get('global'))
        standing += _clean_lines(plain)
    dedup = lambda rows, seen=(): [x for i, x in enumerate(rows) if x not in rows[:i] and x not in seen]
    matters = dedup(matters)[:6]
    facts = {
        'country': name, 'id': country, 'today': '%s %d, %d' % (now.strftime('%B'), now.day, now.year),
        'level': lvl, 'level_word': _vl._label(lvl),
        'level_change': 'rose from L%d to L%d' % (was, lvl) if was is not None and lvl > was else 'fell from L%d to L%d' % (was, lvl) if was is not None else None,
        'was': was,
        'what_happened': acts, 'topic': h['topic'] or None, 'since_then': h['effects'][:4],
        'about_the_event': dedup(about)[:5], 'judgment': [x[:1].upper() + x[1:] for x in dedup(judged)][:4],
        'also_confirmed': dedup(confirmed)[:3], 'one_outlet_says': dedup(single)[:2],
        'changed_this_week': [y for r in reads if r['changed'] for y in _clean_lines(r['reading'], most=2)][:4],
        'reports': _reports(country, why, signals),
        'why_it_matters': matters, 'background': dedup(standing, matters)[:6],
        'steady': [y for r in reads if not r['changed'] for y in _clean_lines(r['reading'], most=1)][:4],
        'fronts': _fronts(payload),
        'ripples': [{k: _txt(x.get(j), 200) for k, j in (('about', 'name'), ('country', 'country'), ('region', 'region'), ('continent', 'continent'), ('world', 'globe'))
                     if str(x.get(j) or '--') != '--'} for x in (payload.get('ripples_lit') or [])[:2]],
        'page_question': _txt(payload.get('unasked_question'), 400) or PAGE_QUESTIONS.get(country),
        'voice_of': [{'outlet': v.get('source'), 'said': _txt(v.get('title'), 140)} for v in ((payload.get('voice_of_lane') or {}).get('items') or [])[:3]],
        'stale': stale, 'tracker_scanned_at': scanned,
        # A new event: the act on the page, or one that more than one outlet reports, and what followed it. Reactions do not count.
        'events': [_key(x) for x in acts[:1 if own_act else 3] if own_act or _OUTLETS_RX.search(x)]
                  + [_key(x) for x in h['effects'] if not _REACTION_RX.search(x)],
        'reads': [[r['id'], r['state'], r['changed']] for r in reads],
    }
    return facts, {'states': states, 'levels': hist}


def _reports(country, why, signals):
    import regional_voice as _rv
    return _rv._reports(country, why or {}, sorted(signals, key=lambda x: -(x.get('priority') or 0)))


# shock_voice.py reads these two.
def _summary(payload):
    """The tracker's own summary: a string, or a {headline, paragraph} dict (Venezuela)."""
    es = payload.get('executive_summary')
    if isinstance(es, dict):
        es = ' '.join(str(es.get(k) or '') for k in ('headline', 'paragraph', 'text', 'summary'))
    return _txt(es, 500)


def _so_what_lines(payload):
    """The tracker's own So What, whatever shape it comes in (list of bullets, or v1 dicts)."""
    sw = payload.get('so_what')
    if isinstance(sw, list):
        return [_txt((b or {}).get('bullet') if isinstance(b, dict) else b, 320) for b in sw[:4]]
    if not isinstance(sw, dict):
        sw = (payload.get('interpretation') or {}).get('so_what') or {}
    if isinstance(sw, dict):
        # Dec 19 2026: Yemen's interpreter writes situation / key_indicators / watch_list
        ki = sw.get('key_indicators') or []
        wl = sw.get('watch_list') or []
        return [x for x in (_txt(sw.get('scenario'), 160), _txt(sw.get('situation'), 420),
                            _txt(sw.get('assessment'), 420), _txt(sw.get('watch'), 220),
                            _txt(' '.join(ki[:2]), 420) if ki else None,
                            _txt('Watch: ' + '; '.join(wl[:3]), 300) if wl else None) if x]
    return []


def fingerprint(facts):
    """What the text rests on. Numbers and headlines may change without a new text."""
    core = [PROMPT_VERSION, facts.get('level'), facts.get('level_change'), facts.get('stale'), facts.get('events'),
            [_key(x) for k in ('what_happened', 'since_then', 'also_confirmed', 'one_outlet_says', 'background') for x in facts.get(k) or []],
            facts.get('topic'), facts.get('reads'), [[f['where'], f['level']] for f in facts.get('fronts') or []]]
    return hashlib.sha256(json.dumps(core, ensure_ascii=False, default=str).encode('utf-8')).hexdigest()[:16]


# ════════════════════════════════════════════════════════════════════════
# THE CALL (Haiku by default; the GPI's own call stays on its own model)
# ════════════════════════════════════════════════════════════════════════
_FOR_CODE = ('id', 'was', 'events', 'reads', 'tracker_scanned_at')


def _call(facts, earlier=None):
    """One answer, not checked yet. earlier: (the last answer, the rules it breaks)."""
    import anthropic
    key = os.environ.get('ANTHROPIC_API_KEY')
    if not key:
        raise RuntimeError('ANTHROPIC_API_KEY not set')
    client = anthropic.Anthropic(api_key=key, timeout=_gv.VOICE_TIMEOUT_SEC, max_retries=1)
    sheet = {k: v for k, v in facts.items() if k not in _FOR_CODE and v not in (None, [], '', False)}
    messages = [{'role': 'user', 'content': json.dumps(sheet, separators=(',', ':'), ensure_ascii=False, default=str)}]
    if earlier:
        messages += [{'role': 'assistant', 'content': json.dumps(earlier[0], ensure_ascii=False)},
                     {'role': 'user', 'content': 'This breaks these rules: %s. Write the whole object again and keep every rule.' % earlier[1]}]
    kw = dict(model=COUNTRY_VOICE_MODEL, max_tokens=COUNTRY_MAX_TOKENS,
              system=[{'type': 'text', 'text': SYSTEM_PROMPT, 'cache_control': {'type': 'ephemeral'}}],
              messages=messages,
              output_config={'format': {'type': 'json_schema', 'schema': OUTPUT_SCHEMA}})
    try:
        msg = client.messages.create(thinking={'type': COUNTRY_THINKING}, **kw)
    except Exception as e:
        # A model that rejects this thinking setting is retried ONCE without it
        # (an invalid request is not billed). Any other error is raised.
        if 'thinking' not in str(e).lower():
            raise
        msg = client.messages.create(**kw)
    stop = getattr(msg, 'stop_reason', None)
    text = ''.join(getattr(b, 'text', '') for b in msg.content if getattr(b, 'type', '') == 'text')
    if stop in ('refusal', 'max_tokens') or not text.strip():
        # Name the real cause instead of a bare JSON parse error.
        out = getattr(msg.usage, 'output_tokens', 0) or 0
        raise RuntimeError('no usable text: stop_reason=%s, output_tokens=%s, text_chars=%d'
                           % (stop, out, len(text)))
    u = msg.usage
    usage = {'input_tokens': getattr(u, 'input_tokens', 0) or 0,
             'output_tokens': getattr(u, 'output_tokens', 0) or 0,
             'cache_read_tokens': getattr(u, 'cache_read_input_tokens', 0) or 0,
             'cache_write_tokens': getattr(u, 'cache_creation_input_tokens', 0) or 0}
    pin, pout = _gv._PRICES.get(COUNTRY_VOICE_MODEL, (0.10, 0.50))
    usage['est_cost_usd'] = round((usage['input_tokens'] * pin + usage['output_tokens'] * pout
                                   + usage['cache_read_tokens'] * pin * 0.1
                                   + usage['cache_write_tokens'] * pin * 1.25) / 1e6, 5)
    try:
        import voice_budget
        voice_budget.add('country', usage['est_cost_usd'])
    except ImportError:
        pass
    return json.loads(text), usage


def _ask(facts):
    """(view, small faults left, usage). A text that breaks a rule goes back with the rule."""
    import regional_voice as _rv
    seen, total, earlier = [], {'input_tokens': 0, 'output_tokens': 0, 'est_cost_usd': 0.0, 'calls': 0}, None
    for _ in range(COUNTRY_TRIES):
        obj, usage = _call(facts, earlier)
        for k in ('input_tokens', 'output_tokens', 'est_cost_usd'):
            total[k] = round(total[k] + (usage.get(k) or 0), 5)
        total['calls'] += 1
        view, hard, soft = check(obj, facts)
        seen.append((view, hard, soft))
        if not hard and (not soft or total['calls'] > 1):
            break
        earlier = (obj, '; '.join(hard + soft)[:900])
    good = [x for x in seen if not x[1]]
    if not good:
        raise _rv.Broken(seen[-1][1], seen[-1][0])
    best = min(good, key=lambda x: len(x[2]))
    return best[0], best[2], total


def short_view(facts):
    """A short text that code builds from the same facts, for a new event when the writer has no room or breaks a rule. None without an event."""
    acts = facts.get('what_happened') or []
    if not acts:
        return None
    lv, word = facts['level'], facts['level_word']
    level = '%s %s, %s %s posture.' % (_vl._cap(facts['country']), facts['level_change'] if facts.get('level_change') else 'is at L%d' % lv, 'an' if word[:1] in 'aeiou' else 'a', word)
    after = facts.get('since_then') or []
    lead = next((x for x in after if not _REACTION_RX.search(x)), acts[0])          # what followed can be the bigger news
    more = [x for x in acts + after + (facts.get('about_the_event') or []) + (facts.get('also_confirmed') or []) if x != lead]
    stand = (facts.get('background') or [])[:2]
    q = next((x for x in _vl.sentences(facts.get('page_question')) if x.endswith('?') and '--' not in x), '')
    view = {'headline': _vl.placed(facts['id'], lead).rstrip('.'), 'so_what': ' '.join(more[:3] or stand), 'read': ' '.join([level] + more[3:6] + (stand if more else [])), 'watch': []}
    return dict(view, unasked_question=q) if q else view


# ════════════════════════════════════════════════════════════════════════
# REFRESH
# ════════════════════════════════════════════════════════════════════════
def _today():
    return datetime.now(timezone.utc).strftime('%Y-%m-%d')


def _count(key):
    return int((_gv._rget(key) or {}).get('n', 0))


def decide(latest, facts):
    """('reuse' | 'rules' | 'event' | 'page', the reason in words). No Redis, no call."""
    if latest.get('view') and latest.get('prompt_version') != PROMPT_VERSION:
        return 'rules', 'the text is by older rules'
    if latest.get('view') and latest.get('fingerprint') == fingerprint(facts):
        return 'reuse', ''
    then, now = latest.get('level_at_write'), facts['level']
    if isinstance(then, int) and then != now and max(then, now) >= 3:
        return 'event', 'L%d to L%d' % (then, now)
    new = [e for e in facts['events'] if e not in (latest.get('events_seen') or [])]
    return ('event', 'new event: %s' % new[0]) if new else ('page', 'other changes')


def _room(kind, country, day):
    """The limit that is reached, or ''. Two writes a country a day for any change. The third waits for a new event or a new level."""
    if kind == 'rules':
        return 'rules' if _count(RULES_KEY % (PROMPT_VERSION, country)) >= 1 else ''
    extra = EVENT_EXTRA if kind == 'event' else 0
    if _count(CALLS_KEY % (country, day)) >= COUNTRY_DAILY_CAP + extra:
        return 'daily'
    return 'total' if _count(CALLS_KEY % ('all', day)) >= COUNTRY_TOTAL_CAP - (0 if kind == 'event' else EVENT_ROOM) else ''


def _record(country, facts, view, latest, **more):
    seen = [e for e in latest.get('events_seen') or [] if e not in facts['events']] + facts['events']
    rec = {'country': country, 'view': view, 'fingerprint': fingerprint(facts), 'prompt_version': PROMPT_VERSION,
           'generated_at': datetime.now(timezone.utc).isoformat(), 'tracker_scanned_at': facts.get('tracker_scanned_at'),
           'voice_version': __version__, 'level_at_write': facts['level'], 'events_seen': seen[-20:],
           'event': (facts.get('what_happened') or [''])[0], 'last_attempt_epoch': time.time(),
           'label': 'Plain-language read, AI-drafted from Asifah signals'}
    rec.update(more)
    _gv._rset(LATEST_KEY % country, rec, VOICE_TTL)


def _short(country, facts, latest, why):
    """The code-built text, when the stored one does not know the event or breaks the present rules. The writer tries again later."""
    view = short_view(facts)
    if not view:
        return False
    _record(country, facts, view, latest, fingerprint='', short=True, last_error=why[:300], label=SHORT_LABEL)
    print('[Country voice] %s: short text built by code (%s)' % (country, why[:160]))
    return True


def _write(country, facts, allow_call, reason):
    fp = fingerprint(facts)
    latest = _gv._rget(LATEST_KEY % country) or {}
    kind, why = decide(latest, facts)
    if reason == 'manual' and kind != 'rules':
        kind, why = 'event', 'asked for by hand'
    if kind == 'reuse':
        return {'status': 'reused', 'fingerprint': fp}
    if not allow_call:
        return {'status': 'facts_changed_call_not_allowed', 'fingerprint': fp}
    if not os.environ.get('ANTHROPIC_API_KEY'):
        return {'status': 'disabled_no_key'}
    if reason != 'manual' and time.time() - (latest.get('last_attempt_epoch') or 0) < COUNTRY_MIN_GAP:
        return {'status': 'min_gap'}
    day = _today()
    full = _room(kind, country, day)
    if full == 'rules':                       # the one rewrite is used, and it gave no text: the daily limits hold again
        kind = 'page'
        full = _room(kind, country, day)
    if not full:
        try:                                  # one monthly budget for all writers
            import voice_budget
            full = '' if voice_budget.allow('country', event=kind == 'event') else 'month'
        except ImportError:
            pass
    if full:
        done = kind == 'event' and _short(country, facts, latest, 'no room for one more text: %s' % full)
        return {'status': 'short_text' if done else 'month_budget_wait' if full == 'month' else full + '_cap_reached', 'kind': kind}
    keys = [RULES_KEY % (PROMPT_VERSION, country)] if kind == 'rules' else [CALLS_KEY % (country, day), CALLS_KEY % ('all', day)]
    for k in keys:
        _gv._rset(k, {'n': _count(k) + 1}, MEMORY_TTL if kind == 'rules' else 2 * 24 * 3600)
    latest['last_attempt_epoch'] = time.time()
    _gv._rset(LATEST_KEY % country, latest, VOICE_TTL)
    try:
        t0 = time.time()
        call_facts = dict(facts)
        prev = latest.get('view') or {}
        if prev.get('headline') and kind != 'rules':
            call_facts['previous_read'] = {'headline': prev['headline'], 'written_at': latest.get('generated_at')}
        view, soft, usage = _ask(call_facts)
        _record(country, facts, view, latest, model=COUNTRY_VOICE_MODEL, usage=usage, seconds=round(time.time() - t0, 1),
                reason=reason, kind=kind, why=why, calls_today=_count(CALLS_KEY % (country, day)), style_flags=soft)
        print('[Country voice] %s written (%s: %s) via %s in %.0fs, %d call(s), ~$%.4f (%d today)'
              % (country, kind, why[:90], COUNTRY_VOICE_MODEL, time.time() - t0, usage['calls'], usage['est_cost_usd'], _count(CALLS_KEY % (country, day))))
        return {'status': 'written', 'kind': kind, 'fingerprint': fp, 'usage': usage}
    except Exception as e:
        print('[Country voice] %s call failed (non-fatal): %s' % (country, str(e)[:300]))
        if kind in ('event', 'rules') and _short(country, facts, latest, str(e)):
            return {'status': 'short_text', 'error': str(e)[:200]}
        latest['last_error'] = str(e)[:200]
        latest['last_error_at'] = datetime.now(timezone.utc).isoformat()
        _gv._rset(LATEST_KEY % country, latest, VOICE_TTL)
        return {'status': 'call_failed', 'error': str(e)[:200]}


def refresh(country, allow_call=True, reason='organic'):
    """Pack one country from its tracker cache, then write if the facts changed."""
    if country not in ENABLED:
        return {'status': 'not_enabled'}
    payload = _gv._rget(TRACKER_KEY % country)
    if not isinstance(payload, dict) or not payload.get('success', True):
        return {'status': 'no_tracker_payload'}
    if 'theatre_level' not in payload or not (payload.get('top_signals') or payload.get('so_what')
                                              or payload.get('interpretation')):
        return {'status': 'payload_shape_unknown'}     # e.g. a v1 tracker payload still cached: never voice it
    mem = _gv._rget(MEMORY_KEY % country) or {}
    facts, new_mem = pack(country, payload, mem if isinstance(mem, dict) else {}, datetime.now(timezone.utc))
    _gv._rset(MEMORY_KEY % country, new_mem, MEMORY_TTL)
    _gv._rset(FACTS_KEY % country, facts, VOICE_TTL)
    return _write(country, facts, allow_call, reason)


def refresh_all(allow_call=True, reason='organic'):
    with _lock:
        if _running['busy']:
            return {'status': 'already_running'}
        _running['busy'] = True
    try:
        out = {}
        for c in ENABLED:
            try:
                out[c] = refresh(c, allow_call, reason)
            except Exception as e:
                out[c] = {'status': 'pack_failed', 'error': str(e)[:160]}
        return out
    finally:
        with _lock:
            _running['busy'] = False


def refresh_from_stored(country):
    """Rachel's manual link: rewrite one country from its stored facts (caps apply)."""
    facts = _gv._rget(FACTS_KEY % country)
    if not isinstance(facts, dict):
        return {'status': 'no_stored_facts'}
    return _write(country, facts, True, 'manual')


def latest(country):
    rec = _gv._rget(LATEST_KEY % country) or {}
    if not rec.get('view'):
        return {'country': country, 'available': False, 'enabled': country in ENABLED,
                'last_error': rec.get('last_error')}
    out = {k: v for k, v in rec.items() if k not in ('last_attempt_epoch', 'fingerprint', 'events_seen')}
    out['available'] = True
    return out


# ════════════════════════════════════════════════════════════════════════
# BACKGROUND LOOP + FLASK
# ════════════════════════════════════════════════════════════════════════
def _look():
    rep = refresh_all(allow_call=True, reason='organic')
    print('[Country voice] %s' % ', '.join('%s:%s' % (k, (v or {}).get('status')) for k, v in rep.items()))


def _loop():
    """Dec 28 2026: a restart no longer starts the wait again (loop_due.py)."""
    import loop_due
    loop_due.run('country_voice', _look, LOOP_INTERVAL_SEC, LOOP_FIRST_DELAY)


def register_country_voice_endpoints(app, start_background=True):
    from flask import request, jsonify

    @app.route('/api/country-voice', methods=['GET', 'OPTIONS'])
    def api_country_voice():
        """?country=<slug>. Reading never calls Claude.
        &refresh=<VOICE_REFRESH_TOKEN> rewrites that country once (caps apply)."""
        if request.method == 'OPTIONS':
            return '', 200
        c = (request.args.get('country') or '').strip().lower()
        if not c:
            return jsonify({'version': __version__, 'model': COUNTRY_VOICE_MODEL, 'enabled': list(ENABLED),
                            'caps': {'per_country_per_day': COUNTRY_DAILY_CAP, 'total_per_day': COUNTRY_TOTAL_CAP}})
        if not re.fullmatch(r'[a-z_]{2,32}', c):
            return jsonify({'available': False, 'error': 'bad country'}), 400
        status = None
        token = os.environ.get('VOICE_REFRESH_TOKEN') or ''
        given = request.args.get('refresh') or ''
        if token and given:
            import hmac
            if hmac.compare_digest(token, given):
                status = refresh(c, allow_call=False)          # repack first (no call) ...
                if status.get('status') == 'facts_changed_call_not_allowed' or status.get('status') == 'reused':
                    status = refresh_from_stored(c)            # ... then one manual write
            else:
                status = {'status': 'refresh_token_rejected'}
        out = latest(c)
        if status:
            out['refresh'] = status
        return jsonify(out)

    if start_background:
        threading.Thread(target=_loop, daemon=True, name='country-voice').start()
    print('[Country voice] v%s route: /api/country-voice (%s; caps %d/country, %d total per day; %s)'
          % (__version__, COUNTRY_VOICE_MODEL, COUNTRY_DAILY_CAP, COUNTRY_TOTAL_CAP, ', '.join(ENABLED)))
