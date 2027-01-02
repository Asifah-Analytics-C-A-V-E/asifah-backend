"""
regional_voice.py -- Asifah Analytics -- ME backend
v2.8.4 -- 1 January 2027: a text that tells of a leader's or a government's exit goes when the tracker takes that report back. The page
          shows the short read at once, and the next look writes a new text. Before, it could stay for a day.
v2.6.0 -- 28 December 2026: after the third check of the live texts. The report that tells of the most deaths comes first, and a
          denial last. No text says "without Baghdad's approval": no report does. A country that a sentence only names has its level too.
v2.5.0 -- 28 December 2026: after the second check of the live texts. Every country at L3 or higher has its level, the
                             first country at a level is never "also" at it, "so_what" tells of the first event only, and
                             a country with a subject only gets the act that its own tracker saved ("Israel struck ...")
v2.4.0 -- 28 December 2026: after five live texts were checked against their reports. No country at L4 or L5 is left
                             out (code adds it), "quiet" is only for L1 or lower, a fall gets no invented cause, "so_what"
                             stays with the event of the headline, and nothing says how many countries Asifah read
v2.3.0 -- 28 December 2026: after the first live texts. Code takes out a sentence that still breaks a rule after
                             the second try. New writing rules have their own daily limit, and until a region has its
                             new text the page shows the short read, never the text by the old rules
v2.2.0 -- 28 December 2026: the event is named once in full, then with a short name (the rules are in voice_levels.py)
v2.1.0 -- 28 December 2026: every sentence names its event or its place
v2.0.0 -- 28 December 2026
================================================================================
THE TOP TEXT OF THE FIVE REGIONAL PAGES
(Middle East & North Africa, Asia-Pacific, Europe, Western Hemisphere, Africa)

WHAT A READER GETS, IN THIS ORDER (Minto: the answer first)
  headline   what happened, and where
  so_what    why it matters: to the people there, the neighbours, the world
  read       the next developments, each with its country and its level
  watch      what would change the picture
in ASD-STE100 style: short sentences, active voice, common words.

WHY v2 (the owner's ruling of Dec 28: this standard is always the default)
  Before, the writer never got the event. The fact sheet gave it "Cuba is at L4,
  a coercion posture" and not the US strike behind it, so the text could only
  talk about pressure and levels. The instructions asked for "about 80%" of the
  standard, and nothing checked the result. The writer also stopped after two
  write-ups a day, so a page could show the levels only from 3 AM on.
  Now:
  1. THE EVENT comes first in the fact sheet: the reason that each tracker saves
     with its level (level_reason), the reports behind it, and why it matters.
  2. CODE CHECKS EVERY TEXT (check()): sentence length, banned words, the lead
     event in the headline, no list of levels, each level and each number as in
     the fact sheet. A text that breaks a rule goes back once with the reasons.
     If it still breaks a hard rule, it is dropped, and the page shows the text
     that voice_levels.py builds from the same reasons.
  3. A CHANGE IS WRITTEN UP AT ANY HOUR. A loop on one instance looks at the five
     saved summaries every 30 minutes. A level that moved to or from L3 or
     higher, or a new main event, starts a new write-up (an "event" write).
     Other changes wait until the text is 20 hours old (a "page" write).

COST (Sonnet 5.5, about 1.3 cents a write-up)
  * A page view never makes a call, and ?force=true never does.
  * Event writes: 3 a region and 8 in all a day, and one more a region (two in all)
    that only a rise to L4 or higher may use. Only one a region may be for a new
    main event without a level move.
  * A move between L2 and L3 must stand in two looks (30 minutes) first: small
    moves often go back.
  * voice_budget.py holds all writers together under the month's budget.

FRESHNESS
  This module keeps its own memory (regional_voice:memory): when each signal was
  first seen, and when each country reached its level. If the memory cannot be
  read, nothing is called new, and the memory is not written over.

THE RULING OF OCT 30 STAYS: a keyword alert is not active conflict. The writer
says that people fight, strike or attack only when a report in the fact sheet
says so.

It changes no level and starts no scan.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
import json
import time
import hashlib
import threading
from datetime import datetime, timezone

import requests

import gpi_voice as _gv
import voice_levels as _vl

__version__ = '2.8.4'
PROMPT_VERSION = 'regional-v12'   # a prompt upgrade rewrites each region once

REGIONS = ('me', 'asia', 'europe', 'wha', 'africa')
REGION_NAMES = {
    'me':     'Middle East & North Africa',
    'asia':   'Asia-Pacific',
    'europe': 'Europe',
    'wha':    'Western Hemisphere',
    'africa': 'Africa',
}
# Countries that belong to a region's read even when that region has no
# dedicated tracker for them. Everything else is dropped from the region's fact
# sheet. Found Oct 30: the ME BLUF carries ~70 humanitarian rows for the WHOLE
# WORLD (Benin, Haiti, Kiribati...) because it feeds the convergence registry;
# a Middle East read must not lead with Ebola in Kenya.
REGION_EXTRA = {
    'me': {'gaza', 'palestine', 'west_bank', 'jordan', 'egypt', 'libya', 'tunisia',
           'algeria', 'morocco', 'bahrain'},
    'asia': set(), 'europe': set(), 'wha': set(), 'africa': set(),
}

EVENT_REGION_CAP = int(os.environ.get('REGION_VOICE_EVENT_CAP', '5'))        # a region a day. Dec 31 2026: 4 and 10 left three pages on the short read by noon
EVENT_TOTAL_CAP  = int(os.environ.get('REGION_VOICE_EVENT_TOTAL_CAP', '14'))   # all regions a day. The monthly stop in voice_budget.py is unchanged
STORY_CAP        = 1                                                         # of those, for a new main event only
STORY_AGE_SEC    = 4 * 3600
OLDEST_SEC       = 26 * 3600                                                 # past this the page shows the short read, not the stored text
PAGE_AGE_SEC     = 20 * 3600                                                 # other changes: about once a day
PAGE_TOTAL_CAP   = 7                                                         # five regions and two spare
UPGRADE_CAP      = 8                                                        # for each set of writing rules: every region once, and three spare
MIN_GAP_SEC      = 900
WATCH_SEC        = 30 * 60
REGION_MAX_TOKENS = 1200
NEW_HOURS              = 72
FORGET_DAYS            = 30

LATEST_KEY = 'regional_voice:%s:latest'        # % region
FACTS_KEY  = 'regional_voice:%s:facts'         # % region -- for the manual refresh
CALLS_KEY  = 'regional_voice:calls:%s:%s'      # % (region|all, YYYY-MM-DD)
MEMORY_KEY = 'regional_voice:memory'
VOICE_TTL  = 14 * 24 * 3600
MEMORY_TTL = 60 * 24 * 3600

_lock = threading.Lock()
_running = {'busy': False}


# ════════════════════════════════════════════════════════════════════════
# THE WRITER'S INSTRUCTIONS (v6: Minto order, ASD-STE100 style, checked by code)
# ════════════════════════════════════════════════════════════════════════
SYSTEM_PROMPT = """You write the top text of a regional page of Asifah Analytics, an open-source geopolitical monitor. Your reader is a general reader who has not followed the region. After ten seconds, this reader must know what happened, where, and why it matters. Use only the fact sheet.

THE ORDER (MINTO): the answer first, then the support.
- "headline": what happened, and where. One sentence, 16 words at most. Name the actor, the act and the place. Tell the event of the first country in "countries". You may add the event of the second one, but only if it is as big as the first. Tell an act (a drone hit a town), not the words about it (a vow, a warning), when a report tells the act. Use the place that "what_happened" gives. If "what_happened" is vague and two reports tell the same act more exactly, tell it their way: "A Russian drone crashed in Poland", not "Drones or missiles crossed into Poland". A place, a number or a name that only one report gives does not belong here. Do not give a level, a count of countries, or a word such as "pressure" or "tension" in place of the event.
- "so_what": why the event in the headline matters. Two or three sentences, 60 words at most. Every sentence is about that first event and what it can change. Say nothing about levels here. Start with the people there, then the neighbours, then the world: people who leave, ships, oil, gas, allies, a deal at risk. Say how one leads to the other ("Kuwait sends all of its oil through the strait, so ..."). If "since_then" is there, tell that news first. Then use "why_it_matters" and "background". Stop at the last step that the facts support. News of another country belongs in "read". Leave out a fact that changes nothing. Do not repeat the headline.
- "read": the next two to four developments, the most important first. 70 to 130 words. For each: what happened, then the country's level in this form: "Haiti is at L4, a coercion posture." The next country at that level is only "also at L4". If "level_change" is there, give the event and the move in one sentence: "Honduras rose from L2 to L3 after more than one outlet reported a mass killing." Give a level in at most four sentences: join the countries that share a level. Name every country at L4 or L5, with its event. For a country at L5, say who attacks whom, not "the conflict continues". Name the countries at L3 too, in one sentence if there is no room. Group countries that share one event. You may end with the countries in "quiet". A country at L2 has a warning, so it is not quiet. When a level fell, give the move alone: the fact sheet does not say why it fell.
- "watch": two or three items, 18 words at most each. Each starts with "Whether" and names the place and the event that would change the picture. If you give a level, name its country: never "it".

FACTS
- "what_happened" is what the tracker found this week. State it as it stands. Keep its caution: "more than one outlet reports" stays a report.
- "topic" means that the tracker found news on a subject, but saved no single act. Then use a headline in "reports" that tells an act, and name its outlet: "CNN reports that a Houthi missile killed two women in Riyadh". If no headline tells an act, say what the news is about.
- If the name of an outlet is a web address ("news.az"), write "one news site reports".
- Give a person the title that the report gives: a president is not a candidate. Say whose soldiers died.
- "without Baghdad's approval" is our finding, and no report says it. Do not write it. Write what the report says: "Baghdad condemned the strike". A government says only what a report quotes.
- "reports" gives the headline with the act and the most deaths first. If it tells more than "what_happened" (who died, how many), give that in "read" and name its outlet.
- Take the place and the number of dead from one and the same report. Do not join the place of one attack to the deaths of another.
- Write "more than one outlet" only for the exact fact that has it in the fact sheet.
- Do not say what a group is not ("It is not Somalia's al-Shabaab"). Say in a few words what it is.
- Every country at L4 or L5 gets its event, not only its level: "A drone hit a ship near Qatar. Qatar is also at L4." When "what_happened" tells the act, state it with no outlet.
- A ceasefire that begins is a main event. Say who agreed on it and until when, if a report says so.
- If no report says who did it, do not put the name of an armed group beside it.
- A level rises after an event, not "after one news site reported" it.
- A headline that does not fit the topic or the country is noise. Leave it out.
- What a government or an armed group says is a claim. Name who says it. A headline that starts with "Moscow says:" is Moscow's claim, and not a finding of the outlet.
- Write only the finished text. Never correct yourself in it, and never write about the text or its rules. Copy the two levels of a move from "level_change".
- A level is not an event, and a high level is not news. Something is new only if "new" is true or "level_change" is there. Say that a long war goes on, briefly.
- Say that people fight, attack or strike only when "what_happened" or a report says so.
- Never add a fact, a name, a number, a date or a cause that the fact sheet does not give. Never write that something will happen, could spread or is likely. Give no advice.
- "why_it_matters" and "background" are standing facts. They were true before this week. Use them to explain, and never as this week's news. Nobody "prepares", "responds" or "rushes" unless "what_happened", "since_then" or a report says so.
- Take no side. Never say what a government must, should, has to or needs to do. Show an open choice as a choice: "The US has a choice between more defenses, a strike back or a deal." If a person said it, name the speaker and quote the words.
- "could", "may" and "might" are guesses. Use one only where the fact sheet uses it for the same thing.
- "wider_pattern" and "traders" are extra. Use at most one sentence for one of them, in "read" only, and only if it adds something. Say "Traders on prediction markets", give the date in "until", and never treat a bet as an event. Never put one in "watch".
- "not_read" lists countries with no fresh scan. That does not mean calm. Say it in one sentence, such as "Asifah could not read the newest reports on Nigeria." If the list is empty, say nothing about it.

CLEAR TO EVERY READER, AND NOT LIKE A FORM
- Name the main event once in full, in the headline: "a US strike on Cuba". After that use a short name that can mean only that event: "the strike". If the text tells of two strikes, say which one: "the Cuba strike".
- Each sentence still says which event or place it is about. Not "No deaths are reported" but "No two outlets have reported deaths from the strike so far".
- Use no phrase more than twice in a paragraph. Join the countries that did the same: "Russia and China condemn the strike, and Mexico opposes it." Join the countries that share a level: "Mali and Sudan are at L4, a coercion posture." Explain the posture of a level only the first time.
- A reaction says what it is: condemns, opposes, backs, offers aid, warns. Never only "answered", "reacted" or "responded". Use only the reaction that the fact sheet gives.
- Tell each event once. If one event moved the level of two countries, say it once and name both countries.
- The event comes before the level.
- Nothing about how Asifah works: no scan, no "unread". No label in front of a sentence, such as "In Cuba:".
- "since_then" is this week's news on what followed the event. It is news, not background.

PLAIN ENGLISH (ASD-STE100 STYLE)
- One idea in a sentence. 20 words is the aim, and 24 is the most.
- Active voice, with a named actor: "Gunmen killed 30 people", not "30 people were killed".
- Simple tenses. Common words: "use", "start", "stop", "about", "because".
- One word for one thing. Do not switch between "fighting", "clashes" and "hostilities".
- No more than three nouns in a row. No idiom, no metaphor, no hype.
- No semicolon, no dash between clauses, no colon, no question, no "we".
- Write in English. Translate headlines. Spell it "Hizballah". Explain a group's name in two to four words the first time: "the RSF militia".

NEVER WRITE these words: signal, rhetoric score, vector, theatre, tripwire, convergence, red line, spoke, wheel, tracker, fact sheet, composite, inbound pressure, standoff hardening, pressure building, armed incident, war footing, unprecedented.

OUTPUT: only the JSON object with the keys headline, so_what, read, watch."""

OUTPUT_SCHEMA = {
    'type': 'object',
    'properties': {
        'headline': {'type': 'string'},
        'so_what':  {'type': 'string'},
        'read':     {'type': 'string'},
        'watch':    {'type': 'array', 'items': {'type': 'string'}},
    },
    'required': ['headline', 'so_what', 'read', 'watch'],
    'additionalProperties': False,
}


# ════════════════════════════════════════════════════════════════════════
# THE CHECKS (after every write-up)
# ════════════════════════════════════════════════════════════════════════
class Broken(ValueError):
    """A write-up that breaks a rule. .rules goes back to the writer once."""
    def __init__(self, rules, view=None):
        ValueError.__init__(self, '; '.join(rules)[:600])
        self.rules, self.view = rules, view


_BANNED_RX = re.compile(
    r"\bsignals?\b(?! (?:to|that)\b)|\bvectors?\b|\btheat(?:re|er)s?\b|\btripwires?\b|\bconvergence\b|\bred lines?\b|\bspokes?\b|\bwheels?\b"
    r"|\btrackers?\b|fact[- ]sheet|\bcomposite\b|\binbound pressure\b|standoff hardening|pressure[- ]building|armed incident|war footing"
    r"|\brhetorical signalling\b|\bunprecedented\b|\bscores?\b|\bcurrent levels\b|\bwe (?:assess|read|see|would|judge)\b|\bAsifah (?:assesses|reads|sees)\b"
    r"|\bchecklists?\b|\bscan(?:s|ned|ners?)?\b|\bunread\b|\bthis cycle\b"
    r"|\bhigh[- ]pressure\b|\bpressure (?:front|level)s?\b", re.I)
_MARKS_RX = re.compile(r";|\u2014| \u2013 | -- | - |\?")
_FORECAST_RX = re.compile(r"\b(?:will|won.t|is going to|are going to|is set to|are set to|is likely to|are likely to|could spread|inevitabl\w+)\b", re.I)
_HARM_RX = re.compile(r"\b(?:deaths?|casualties|injuries|death toll)\b", re.I)
_EVENT_RX = re.compile(r"\b(?:strikes?|airstrikes?|attack(?:s|ed|ing)?|fighting|war|battles?|clash\w*|killings?|bomb\w*|explosions?|blasts?|missiles?|drones?|raids?|fires?|outbreak|ebola|"
                       r"cholera|disease|flood\w*|earthquake|storm|hurricane|crash|protests?|shooting|massacre|famine|hunger|landmines?)\b", re.I)
_LEVEL_RX = re.compile(r"\bL([0-6])\b")
_QUOTE_RX = re.compile(r'\u201c[^\u201d]*\u201d|"[^"]*"')
_SPEAKER_RX = re.compile(r"\b(?:says?|said|told|according to|wrote|warns?|warned)\b", re.I)
_MAYBE_RX = re.compile(r"\b(could|may|might)\s+(?:(?:not|also|soon|still|now|even|then)\s+)*([a-z]+)", re.I)
# Acts that a writer likes to invent for a government. Each needs a report this week.
_INVENTED_RX = re.compile(r"\b(prepar|brac(?=e[sd]?\b|ing\b)|mobili[sz]|evacuat|condemn|retaliat|respond|rush(?=e[sd]\b|ing\b)|scrambl)\w*", re.I)
_WORDS_TO_DIGITS = {'one': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5', 'six': '6', 'seven': '7', 'eight': '8',
                    'nine': '9', 'ten': '10', 'eleven': '11', 'twelve': '12'}


def _digits(text):
    t = re.sub(r'(?<=\d)[,.](?=\d{3}\b)', '', str(text))
    return set(re.findall(r'\d+(?:\.\d+)?', t)) | {d for w, d in _WORDS_TO_DIGITS.items() if re.search(r'\b%s\b' % w, t, re.I)}


def _rows(facts):
    return [dict(c, id=c.get('id') or c['country'].lower().replace(' ', '_')) for c in facts.get('countries') or []]


def _named_in(text, rows):
    return [c for c in rows if _vl._named(c['id'], text) or re.search(r'(?<!\w)%s(?!\w)' % re.escape(c['country']), text)]


def _told_of(headline, rows):
    """The countries that a headline is on. "... in a strike outside Beirut" names Lebanon for the reader, so a place counts as its country."""
    return [c for c in rows if _named_in(headline, [c]) or _act_there(c['id'], headline)]


_SMALL = {'the', 'and', 'for', 'from', 'with', 'after', 'that', 'this', 'more', 'than', 'two', 'one', 'outlet', 'outlets', 'say', 'says', 'week', 'its',
          'their', 'has', 'have', 'are', 'was', 'were', 'rose', 'fell', 'posture', 'report', 'reports', 'reported'}


def _same_event(one, headline):
    """The sentence holds nearly every content word of the headline and adds little."""
    stem = lambda t: {re.sub(r"(?:ed|es|s|e)$", '', w) for w in re.findall(r"[a-z]{3,}", t.lower()) if w not in _SMALL}
    a, b = stem(headline), stem(one)
    return len(a) >= 2 and len(a & b) >= 0.8 * len(a) and len(b - a) <= 1 and not _LEVEL_RX.search(one)


def _us(t):
    """'the U.S. Navy' -> 'the US Navy': the points would end a sentence."""
    return re.sub(r"\bU\.S\.(?=\s+[a-z]|\s+[A-Z][a-z]+\b(?!\s+(?:is|are|was|were|has|have|says?|said)\b)|['\u2019,])", 'US', t)


_MOVE_RX = re.compile(r"\bfrom L\d to (?=L\d)|(?<=L\d),? from L\d\b")            # one move is one level
_BOOKS_RX = re.compile(r",? and (?:all (?:\w+ )?countries (?:were|are|have been) read|Asifah (?:has )?read all (?:\w+ )?countries)(?: this week)?(?=[.,])", re.I)
_BOOKS_LINE_RX = re.compile(r"^(?:Asifah (?:has )?read (?:all|every)\b|All (?:\w+ )?countries (?:were|are|have been) read\b)", re.I)
_QUIET_RX = re.compile(r"\b(?:quiet|calm)\b(?! (?:days?|weeks?)\b)", re.I)               # "until a truce holds for 7 quiet days" calls nobody quiet
_IS_NOT_RX = re.compile(r"^(?:It|They|This group|The group) (?:is|are) not\b")          # "It is not Somalia's al-Shabaab" explains nothing to a general reader
_APPROVAL_RX = re.compile(r"\bwithout (?:[\w-]+['\u2019]s|the (?:[\w-]+ )?government['\u2019]s) (?:approval|consent|permission)\b", re.I)
_MANY_RX = re.compile(r"\b(?:more than one|several|two or more)(?: outlets?)? (?:have )?report(?:s|ed)?\b", re.I)
_FEW_RX = re.compile(r"(?<!than )\bone outlet (?:reports?|says?)\b|\bno two outlets\b", re.I)
_HURT_RX = re.compile(r"\b(?:injur|wound|dead|death|died|kill|damage)\w*", re.I)
_FELL_WHY_RX = re.compile(r"\bfell\b(?: from L\d)? to L\d\b.{0,25}\b(?:after|because|when|as|following)\b(?! did\b)")
_IT_LEVEL_RX = re.compile(r"\b(?:it|them)\b[^.]{0,25}\bL\d\b", re.I)
_NO_NEWS_RX = re.compile(r"\b(?:active |open |armed )?(?:conflict|fighting|war) (?:continues|goes on|remains)\b", re.I)
_SITE_RX = re.compile(r"\b[a-z0-9-]+\.(?:com|net|org|info|az|co|news|tv|eu|ro|pl)(?:\.[a-z]{2})?\b", re.I)
_THE_EVENT_RX = re.compile(r"\b(?:the|this|that|these|those|each|both|such)\s+(?:[\w\u2019'-]+\s+){0,2}(?:operation|incident|blockade|siege|landing|offensive|insurgency|%s)" % _EVENT_RX.pattern.replace('\\b(?:', '(?:', 1), re.I)


def _plain(t):
    """Without the lines about how many countries were read."""
    return ' '.join(x for x in _vl.sentences(_BOOKS_RX.sub('', t)) if not _BOOKS_LINE_RX.match(x))


# Dec 30 2026: "Poland fell from L3 to L3 is wrong, so to be exact, Poland fell from L4 to L3" stood on the Europe page.
_SELF_RX = re.compile(r"\bis (?:wrong|incorrect|not right),? (?:so|and|but)\b|\b(?:wrong|incorrect)[,:] (?:so )?to be\b|(?:^|[,:] |\bso )to be (?:more )?(?:exact|precise|clear|accurate)(?=[,:])|\bshould read (?:L\d|[\"\u201c])"
                      r"|^Correction\b|\bcorrection:|\bscratch that\b|\bor rather\b|\bmore exactly\b|\blet me\b|\bas an AI\b|\bmy (?:mistake|error|apologies)\b"
                      r"|\bI(?: (?:mean|meant|am|was|have|had|will|would|can|cannot|could|should|must|need|wrote|apologi[sz]e|correct)\b|['\u2019](?:m|ve|ll|d)\b)"
                      r"|\bthis (?:paragraph|write-up|JSON)\b|\bword (?:limit|count)\b", re.I)
_FROM_TO_RX = re.compile(r"\b(?:(rose|climbed|went up|fell|dropped|went down)\b[^.]{0,20}?)?\bfrom L(\d) to L(\d)\b")
_WEB_RX = re.compile(r"(?<![\w@/.])(?:www\.)?[A-Za-z][\w-]{2,}(?:\.(?:com|net|org|info|news|media|press|online|co|gov|edu|tv|[a-z]{2}))+(?![\w/])")
_OUR_MOVE_TAIL_RX = re.compile(r",? (?:after|as|since|now that|while|when) (?:[\w'\u2019-]+ ){1,4}(?:rose|fell|moved|went)(?: from L\d)? to L\d(?: on \w+ \d+)?$")
_ONE_REPORT_RX = re.compile(r"(\b(?:rose|went up) from L\d to L([0-2])\b(?: on \w+ \d+)?),? after (?!more than one|two or more|several|many)(?:[\w.'\u2019-]+ ){1,5}report(?:s|ed)\b[^.]*(?:\.(?=\w)[^.]*)*")


def _site(t):
    """'Globalpost.com reports' -> 'One news site reports'. A web address tells a general reader nothing."""
    t = re.sub(r"(\b[A-Z]\w+ [A-Z]\w+)\.(?:com|net|org|[a-z]{2})\b", r"\1", t)                  # 'Le Monde.fr' has a name
    return _WEB_RX.sub(lambda m: ('One' if not m.start() or re.search(r'[.!?]\s+$', t[:m.start()]) else 'one') + ' news site', t)


def _slips(v, many):
    """Small faults that code can put right without a second call and without a new fact."""
    fix = lambda t: re.sub(r'(?<![Aa]nti-)\bgang force\b', 'anti-gang force', t)            # "the UN-backed gang force" reads as if the troops join the gangs
    if many:                                     # a country page links its reports, a regional text does not
        fix = lambda t, one=fix: _ONE_REPORT_RX.sub(r'\1', _site(one(t)))
    out = {f: [fix(x) for x in t] if isinstance(t, list) else fix(t) for f, t in v.items()}
    out['watch'] = [_OUR_MOVE_TAIL_RX.sub('', w) for w in out['watch']]                     # our level is no event in the world
    return out


def _says_will(one, news):
    """'Poland will respond, its minister says' is news when a report has it. A 'will' with no speaker is our forecast."""
    own = _QUOTE_RX.sub(' ', one)
    said = _SPEAKER_RX.search(own) and not re.search(r'\bAsifah\b', own)
    verbs = re.findall(r"\bwill (?:not |also |soon )?([a-z]{3,})", own)
    return bool(said and verbs and not re.search(r"\b(?:won.t|going to|set to|likely to|could spread|inevitabl\w+)\b", own, re.I) and all(re.search(r'\b%s' % re.escape(x[:6]), news) for x in verbs))


_VERB_RX = re.compile(r"\b(?:is|are|was|were|has|have|had|rose|fell|struck|hit|hits|says?|said|\w{3,}(?:ed|es|ts|ks|ns|ms))\b")


def _split_long(t):
    """'Officials say a missile killed two women, and Saudi Arabia also shot down drones after ...' is two sentences."""
    out = []
    for one in _vl.sentences(t):
        cut = None
        if len(one.split()) > 24 and not re.search('[\u201c"]', one):
            for m in re.finditer(r', and (?=[A-Z]|the |(?:officials|police|troops|soldiers|gunmen|militants|rebels|people|residents|authorities|protesters|fighters|investigators|drones|missiles) )', one):
                a, b = one[:m.start()], one[m.end():]
                if len(a.split()) >= 6 and len(b.split()) >= 6 and _VERB_RX.search(' '.join(a.split()[1:])) and _VERB_RX.search(' '.join(b.split()[1:7])):
                    cut = [a + '.', _vl._cap(b)]
        out += cut or [one]
    return ' '.join(out)


def _names_in(text, names):
    return [x for x in names or [] if re.search(r'(?<!\w)%s(?!\w)' % re.escape(re.sub(r'^the ', '', x)), text)]


def check(obj, facts):
    """(clean view, [hard rules broken], [soft rules broken]). Raises ValueError when there is no text at all."""
    if not isinstance(obj, dict):
        raise ValueError('not an object')
    v = {}
    for f in ('headline', 'so_what', 'read'):
        v[f] = ' '.join(str(obj.get(f) or '').split())
        if not v[f]:
            raise ValueError('%s empty' % f)
    v['headline'] = v['headline'].rstrip('.')
    v['watch'] = [' '.join(str(w).split()).rstrip('.') for w in (obj.get('watch') or []) if str(w).strip()][:3]
    v = _gv.fix_terms(v)
    v = {f: [_us(x) for x in t] if isinstance(t, list) else _us(t) for f, t in v.items()}
    rows = _rows(facts)
    v = _slips(v, len(rows) > 1)
    v['so_what'], v['read'] = _plain(v['so_what']) or v['so_what'], _plain(v['read']) or v['read']
    v['so_what'], v['read'] = _split_long(v['so_what']), _split_long(v['read'])
    kept = [x for x in _vl.sentences(v['so_what']) if not _IS_NOT_RX.search(x)]
    if kept:
        v['so_what'] = ' '.join(kept)
    hard, soft = [], []
    n = lambda t: len(t.split())
    if n(v['headline']) > 20:
        hard.append('the headline has %d words, and 16 is the most' % n(v['headline']))
    elif n(v['headline']) > 16:
        soft.append('the headline has %d words, and 16 is the most' % n(v['headline']))
    if _LEVEL_RX.search(v['headline']) or re.search(r'\b(?:high(?:est)?|top) level\b', v['headline'], re.I):
        hard.append('the headline gives a level. It must say what happened')
    # Jan 1 2027: seven countries at L4 stood in the order of the alphabet, and a headline on Lebanon's main event was refused three times.
    if rows and not _told_of(v['headline'], rows[:3] + [c for c in rows[3:] if c['level'] >= 4]):
        hard.append('the headline does not name %s' % ' or '.join(c['country'] for c in rows[:3]))
    if n(v['so_what']) > 75:
        hard.append('"so_what" has %d words, and 60 is the most' % n(v['so_what']))
    elif n(v['so_what']) > 62:
        soft.append('"so_what" has %d words, and 60 is the most' % n(v['so_what']))
    if _gv._restates_headline(v):
        soft.append('"so_what" repeats the headline. It must say why the event matters')
    if n(v['read']) > 175:
        hard.append('"read" has %d words, and 130 is the most' % n(v['read']))
    elif n(v['read']) > 140 or n(v['read']) < 45:
        soft.append('"read" has %d words. It needs 70 to 130' % n(v['read']))
    if not v['watch']:
        soft.append('"watch" is empty')
    sheet = json.dumps(facts, ensure_ascii=False, default=str)
    news = json.dumps([[c.get(k) for k in ('what_happened', 'since_then', 'topic', 'reports')] for c in rows], ensure_ascii=False, default=str).lower()
    given = _digits(sheet)
    for f, text in [('headline', v['headline']), ('so_what', v['so_what']), ('read', v['read'])] + [('watch', w) for w in v['watch']]:
        bad = _BANNED_RX.search(text)
        if bad:
            hard.append('"%s" uses "%s"' % (f, bad.group(0)))
        mark = _MARKS_RX.search(text)
        if mark:
            soft.append('"%s" uses "%s". Write two sentences' % (f, mark.group(0).strip()))
        for one in _vl.sentences(text):
            guess = _FORECAST_RX.search(one)
            if guess and f != 'watch' and not _says_will(one, news):
                hard.append('"%s" makes a forecast ("%s")' % (f, guess.group(0)))
            slip = _SELF_RX.search(_QUOTE_RX.sub(' ', one))
            if slip:
                hard.append('"%s" corrects or talks about itself ("%s"). Write only the right sentence: "%s"' % (f, slip.group(0), one[:90]))
            for m in _FROM_TO_RX.finditer(one):
                a, b = int(m.group(2)), int(m.group(3))
                up = {'rose': 1, 'climbed': 1, 'went up': 1, 'fell': -1, 'dropped': -1, 'went down': -1}.get(m.group(1), 0)
                who = _named_in(one, rows)
                if a == b or up * (b - a) < 0 or who and not any((c.get('was'), c['level']) == (a, b) for c in who):
                    hard.append('"%s" gives a wrong move (L%d to L%d). Copy "level_change": "%s"' % (f, a, b, one[:90]))
            if _vl.LABEL_RX.match(one):
                hard.append('"%s" puts a label in front of a sentence: "%s". Write a full sentence' % (f, one[:40]))
            empty = _vl.NO_CONTENT_RX.search(one)
            if empty and f != 'watch':
                hard.append('"%s" says "%s" and not what the reaction is (condemns, backs, offers aid, warns): "%s"' % (f, empty.group(0), one[:90]))
            if _HARM_RX.search(one) and not _EVENT_RX.search(one):
                (soft if f == 'watch' else hard).append('"%s" gives deaths or injuries without the event: "%s"' % (f, one[:90]))
            own = _QUOTE_RX.sub(' ', one) if _SPEAKER_RX.search(one) else one      # a quote with its speaker may say it
            order = _vl.ORDERS_RX.search(own)
            if order and re.search(r"\b(?:says?|said|told|wrote|warns?|warned)\b", own[:order.start()]):      # "the minister says elections must stay out of the talks": the speaker is named
                order = None
            if order:
                hard.append('"%s" says what someone "%s" do: "%s". Show a choice, or quote the speaker' % (f, order.group(0), one[:90]))
            for m in _MAYBE_RX.finditer(own):
                if re.search(r'\bAsifah could not (?:yet )?(?:read|reach|check)\b', own) and m.group(0).lower().startswith('could not'):
                    continue                     # "Asifah could not read the reports on Nigeria" is a fact, not a guess
                if f != 'watch' and not re.search(r'\b%s\s+(?:\w+\s+)?%s' % (m.group(1), m.group(2)), sheet, re.I):
                    hard.append('"%s" guesses ("%s"), and the fact sheet does not' % (f, m.group(0)))
            if _APPROVAL_RX.search(one):
                hard.append('"%s" says "%s", and no report does. Say who condemned the act: "%s"' % (f, _APPROVAL_RX.search(one).group(0), one[:90]))
            clause = next((y for y in re.split(r', (?:but|and) ', one) if _MANY_RX.search(y)), one)         # "no two outlets report deaths, but two or more report injured people"
            clause = re.sub(r'\b(?:but|and)?\s*no (?:\w+ )?(?:deaths?|dead|injur\w+)\b', '', clause)
            many, hurt = _MANY_RX.search(one), {x.group(0).lower()[:4] for x in _HURT_RX.finditer(clause)}
            if many and hurt:
                said = re.split(r'(?<=[.])\s|, (?:but|and) ', ' '.join(str(z) for c in rows for k in ('what_happened', 'since_then') for z in c.get(k) or []))
                words = lambda rx: {x.group(0).lower()[:4] for y in said if rx.search(y) for x in _HURT_RX.finditer(y)}
                if hurt & (words(_FEW_RX) - words(_MANY_RX)):              # the facts say that one outlet has it
                    hard.append('"%s" says "%s", and the fact sheet says that only one does: "%s"' % (f, many.group(0), one[:90]))
            act = _INVENTED_RX.search(own)
            if act and f != 'watch' and act.group(1).lower() not in news:
                hard.append('"%s" gives "%s" as news, and no report says it' % (f, act.group(0)))
            if n(one) > 28:
                hard.append('"%s" has a sentence of %d words: "%s..."' % (f, n(one), ' '.join(one.split()[:6])))
            elif n(one) > 24:
                soft.append('"%s" has a sentence of %d words: "%s..."' % (f, n(one), ' '.join(one.split()[:6])))
            if _QUIET_RX.search(one) and f != 'watch':
                loud = [c['country'] for c in _named_in(one, rows) if c['level'] >= 2] + _names_in(one, (facts.get('at_L2_or_lower') or {}).get('at_L2'))
                if loud:
                    hard.append('"%s" calls %s quiet, and it is at L2 or higher' % (f, loud[0]))
            if _FELL_WHY_RX.search(one):
                hard.append('"%s" says why a level fell, and the fact sheet does not: "%s"' % (f, one[:90]))
            if f == 'watch' and _IT_LEVEL_RX.search(one):
                hard.append('"watch" gives a level to "it". Name the country: "%s"' % one[:90])
            if re.search(r'\bcandidate', one, re.I) and not re.search(r'candidat', sheet, re.I):
                hard.append('"%s" says "candidate", and no report does' % f)
            if f == 'watch' and re.search(r'\b(?:traders|prediction markets?|odds)\b', one, re.I):
                hard.append('"watch" speaks of a bet. Name the event: "%s"' % one[:90])
            if f == 'headline' and re.search(r"\b(?:conflict|fighting|war)\b[^,;:]{0,40}\b(?:continues|goes on|remains|rages on|drags on)\b", one, re.I):
                soft.append('the headline says that a war goes on. Tell an act or a decision of this week')
            if re.search(r'\bvoted\.$', one):
                soft.append('"%s" does not say what the vote was about: "%s"' % (f, one[:90]))
            if _NO_NEWS_RX.search(one) and any(c['level'] >= 5 for c in _named_in(one, rows)):
                soft.append('"%s" says that a conflict goes on. Say who attacks whom: "%s"' % (f, one[:90]))
            if len(rows) > 1 and _SITE_RX.search(one):      # a country page links its reports, a regional text does not
                soft.append('"%s" names an outlet by a web address (%s). Write "one news site reports"' % (f, _SITE_RX.search(one).group(0)))
            if f == 'so_what' and len(rows) > 1 and re.search(r"(?:['\u2019]s|\bits|\bthe) level (?:rose|fell|is|was|stays|went)\b", one):
                hard.append('"so_what" speaks of a level. Say what the event can change: "%s"' % one[:90])
            if re.search(r'\bL\d\b.{0,30}\bafter (?:one|a) (?:news site|outlet|website) report', one):
                soft.append('"%s" says that a level rose after a report. It rose after the event: "%s"' % (f, one[:90]))
            if f == 'so_what' and rows and not _THE_EVENT_RX.search(one) and not _vl._POINTS_BACK.match(one):
                about = [c for c in _named_in(one, rows) if c['level'] >= 3]
                first = _told_of(v['headline'].split(', and ')[0], rows) or rows[:1]
                if about and not any(c['id'] in {x['id'] for x in first} for c in about):
                    soft.append('"so_what" leaves the event of the headline: "%s". Put it in "read"' % one[:90])
            levels = [int(x) for x in _LEVEL_RX.findall(one)]
            if levels:
                named = _named_in(one, rows)
                right = {x for c in named for x in (c['level'], c.get('was')) if x is not None}
                if named and not set(levels) <= right:
                    hard.append('"%s" gives a wrong level: "%s"' % (f, one[:90]))
                placed = {x for x, _lv in _at_level(one, rows)}
                if len(placed) > 3 or len(named) > 3 and not placed or len(_LEVEL_RX.findall(_MOVE_RX.sub('', one))) > 2:
                    hard.append('"%s" lists countries by level. Say what happened in them' % f)
            if f in ('so_what', 'read') and _same_event(one, v['headline']):
                soft.append('"%s" tells the event of the headline again: "%s"' % (f, one[:90]))
        extra = sorted(d for d in re.findall(r'\d+(?:\.\d+)?', re.sub(r'(?<=\d)[,.](?=\d{3}\b)', '', _LEVEL_RX.sub(' ', text))) if d not in given)
        if extra:
            hard.append('"%s" gives the number %s, which the fact sheet does not have' % (f, extra[0]))
    for f in ('so_what', 'read'):
        again = _vl.repeated(v[f])
        if again:
            soft.append('"%s" uses the phrase "%s" more than twice. Use a short name, or join the sentences' % (f, again))
    held = len(_LEVEL_RX.findall(_MOVE_RX.sub('', v['read'])))         # each sentence is checked above. Here: levels in most of the text
    if held > len(_vl.sentences(v['read'])):
        hard.append('"read" is a list of levels')
    elif held > 8:
        soft.append('"read" gives %d levels. Join the countries that share a level, and leave the smaller ones out' % held)
    out = _left_out(v, rows, 4)
    if out:
        soft.append('no word on %s. Say what happened there' % ' and '.join('%s (L%d)' % (c['country'], c['level']) for c in out))
    whole = _vl.sentences(' '.join([v['headline'] + '.', v['so_what'], v['read']]))
    bare = [c['country'] for c in rows if len(rows) > 1 and c['level'] >= 4 and c not in out and _has_event(c)
            and not any(_named_in(x, [c]) and any(rx.search(_NO_NEWS_RX.sub('', x)) for rx in (_EVENT_RX, _DEAD_RX, _ACT_RX, _TRUCE_RX)) for x in whole)]
    if bare:
        soft.append('%s: the text gives the level and no event. Say what happened there' % ' and '.join(bare))
    if len(_LEVEL_RX.findall(v['so_what'])) > 1:
        soft.append('"so_what" gives levels. It must say why the event matters')
    if any(not w.startswith('Whether ') or n(w) > 22 for w in v['watch']):
        soft.append('each "watch" item starts with "Whether" and has 18 words at most')
    return v, hard, soft


def _has_event(c):
    """The facts hold an act in this country: the tracker's own sentence, or a headline that tells one."""
    return any(not _LEVEL_RX.search(x) for x in c.get('what_happened') or []) or any(_tells(str(r.get('headline')))[0] <= 1 for r in c.get('reports') or [])


def _left_out(v, rows, least):
    """The countries at this level or higher that no part of the text names."""
    text = ' '.join([v['headline'], v['so_what'], v['read']])
    return [c for c in rows if c['level'] >= least and c not in _named_in(text, rows)]


def _not_also(v):
    """The first country at a level is not "also" at it: a sentence before it was taken out."""
    parts, seen = _vl.sentences(v['read']), set()
    for i, one in enumerate(parts):
        for lv in _LEVEL_RX.findall(_MOVE_RX.sub('', one)):
            if lv not in seen:
                seen.add(lv)
                if re.search(r'\bL%s\b.*\balso at L%s\b' % (lv, lv), one):
                    continue                     # "Taiwan rose to L4, and China is also at L4"
                word = _vl._label(int(lv))
                parts[i] = re.sub(r'\balso at L%s\b(?!, an? )' % lv, 'at L%s, %s %s posture' % (lv, 'an' if word[:1] in 'aeiou' else 'a', word), parts[i], count=1)
    return dict(v, read=' '.join(parts))


_LEVEL_VERB_RX = re.compile(r"\b(?:is|are|rose|fell|stays?|remains?|went|moved)\b")


def _at_level(one, rows):
    """The countries that this sentence puts at a level: 'Qatar rose from L3 to L4 after it accused Iran' is Qatar alone."""
    out = []
    one = re.sub(r',? (?:which|where|who|whose) [^,]+,', '', _MOVE_RX.sub('', one))
    for m in _LEVEL_RX.finditer(one):
        verbs = [x for x in _LEVEL_VERB_RX.finditer(one[:m.start()])]
        if not verbs:
            out += [(c['id'], int(m.group(1))) for c in _named_in(one[:m.start()], rows)]      # "L4 countries", a rare form
            continue
        parts = re.split(r',? and |, ', one[:verbs[-1].start()])
        if not parts[-1].strip() and len(parts) > 1:                 # "Iran struck Kuwait and is at L4"
            first = sorted(_named_in(parts[-2], rows), key=lambda c: parts[-2].find(c['country']))
            out += [(c['id'], int(m.group(1))) for c in first[:1]]
            continue
        who = _named_in(parts[-1], rows)
        for part in reversed(parts[:-1]):        # "Iran, Egypt, Syria and Israel": back to the first part that is more than a name
            here = _named_in(part, rows)
            if not here or len(part.split()) > 4 or _VERB_RX.search(re.sub(r'\b(?:United States|United Arab Emirates|Baltic states)\b', 'X', part)):
                break
            who += here
        out += [(c['id'], int(m.group(1))) for c in who]
        like = re.search(r',? as (?:is|are) ([^.]+)', one[m.end():])                # "Mozambique is at L4, as is Burkina Faso"
        if like:
            out += [(c['id'], int(m.group(1))) for c in _named_in(like.group(1), rows)]
    return out


def complete(v, facts):
    """Code adds the countries that the writer left out, in the trackers' own words: at L4 or L5 with what happened
    there, at L3 in one sentence. A reader must not think that nothing happens in a country because the text is short."""
    v = _not_also(v)
    rows, add = _rows(facts), []
    out = _left_out(v, rows, 3)
    given = {x for one in _vl.sentences(v['read'] + ' ' + v['so_what']) if _LEVEL_RX.search(one) for x in _at_level(one, rows)}
    told = _vl.sentences(v['read'])              # "Both countries are at L4" speaks of the two countries in the sentences before it
    for i, one in enumerate(told):
        m = re.match(r'(?:Both|The two)(?: countries| of them)? (?:are|stay|remain)\b.*?\bL(\d)\b', one)
        if m:
            given |= {(c['id'], c['level']) for c in _named_in(' '.join(told[max(0, i - 2):i]), rows) if c['level'] == int(m.group(1))}
    bare = [c for c in rows if c['level'] >= 3 and c not in out and (c['id'], c['level']) not in given]      # named, with no level
    for lv in sorted({c['level'] for c in out + bare}, reverse=True):
        ids = [c for c in rows if c['level'] == lv and c in out + bare]
        for c in [c for c in ids if c in out] if lv >= 4 else []:
            act = (c.get('what_happened') or [''])[0]
            if act:
                add.append(_vl.placed(c['id'], act))
            elif c.get('topic'):
                add.append('In %s, the news is about %s.' % (c['country'], _vl._about(c['id'], c['topic'])))
        known = bool(re.search(r'\bL%d\b' % lv, _MOVE_RX.sub('', v['read'])))
        for k in range(0, len(ids), 3):          # three countries in a sentence is the most
            some = ids[k:k + 3]
            if known or k:
                add.append('%s %s also at L%d.' % (_vl._cap(_vl._join([c['country'] for c in some])), 'is' if len(some) == 1 and some[0]['id'] != 'baltics' else 'are', lv))
            else:
                add.append(_vl._posture([c['id'] for c in some], lv) + '.')
    said = [x for x in _vl.sentences(' '.join([v['headline'] + '.', v['so_what'], v['read']])) if _EVENT_RX.search(_NO_NEWS_RX.sub('', x))]
    for c in rows:                               # an L5 with its level and no event tells a reader nothing
        if c['level'] >= 5 and c not in out and c.get('topic') and not any(_named_in(x, [c]) for x in said):
            add.insert(0, 'In %s, the news is about %s.' % (c['country'], _vl._about(c['id'], c['topic'])))
    if not add:
        return v
    parts = _vl.sentences(v['read'])
    at = len(parts) - 1 if len(parts) > 1 and re.search(r'\bquiet\b|\bL2 or lower\b|^Asifah could not', parts[-1]) else len(parts)
    return dict(v, read=' '.join(parts[:at] + add + parts[at:]))


def polish(view, facts):
    """After the last try: code takes away what still breaks a small rule, and adds no word. A headline that is too long
    keeps its first event. A sentence of "so_what" that tells the headline again goes, and one on another country moves to "read"."""
    v, bad = dict(view), lambda x: sum(map(len, check(x, facts)[1:]))
    now = bad(v)
    if len(v['headline'].split()) > 16:
        for m in reversed(list(re.finditer(r', (?:and|with|as|while|after|but) ', v['headline']))):
            a = v['headline'][:m.start()]
            if 6 <= len(a.split()) <= 16 and _VERB_RX.search(a) and bad(dict(v, headline=a)) < now:
                v['headline'] = a
                now = bad(v)
                break
    for one in _vl.sentences(v['so_what']):
        parts = _vl.sentences(v['so_what'])
        i = parts.index(one) if one in parts else -1
        if i < 0 or len(parts) < 2 or i + 1 < len(parts) and (_vl._POINTS_BACK.match(parts[i + 1]) or re.search(r'\b(?:it|they)\b', parts[i + 1])):
            continue
        new = dict(v, so_what=' '.join(parts[:i] + parts[i + 1:]))
        if not _same_event(one, v['headline']) and not _vl._POINTS_BACK.match(one):
            here = _vl.sentences(v['read'])
            at = len(here) - 1 if len(here) > 1 and re.search(r'\bquiet\b|^Asifah could not', here[-1]) else len(here)
            new['read'] = ' '.join(here[:at] + [one] + here[at:])
        if bad(new) < now:
            v, now = new, bad(new)
    # "Seven countries are at L2: the Baltic states, Belarus ..." counts three states as one. The list alone says it
    new = dict(v, read=re.sub(r'(?<![\w-])(?:\d+|%s) countries are (also )?at (L\d): ([^.:;]*\bBaltic states\b[^.:;]*)\.' % '|'.join(_NUMBERS),
                              lambda m: '%s are %sat %s.' % (m.group(3)[:1].upper() + m.group(3)[1:], m.group(1) or '', m.group(2)), v['read'], flags=re.I))
    return new if new['read'] != v['read'] and bad(new) <= bad(v) else v


def _headline_faults(v, facts):
    return [h for h in check(v, facts)[1] if h.startswith(('the headline', '"headline"'))]


def repair(view, facts, spare=()):
    """A text that still breaks a hard rule after the second try: code takes out the sentences that break it.
    None when too little would be left. It adds no words of its own. A headline that breaks a rule gives way to the
    writer's other headline (spare), or else to the tracker's own event. "so_what" explains the headline, so it comes
    with it from the same draft, and the old headline stays as a sentence of "read" when only its place was wrong."""
    v = dict(view)
    rows = _rows(facts)
    faults = _headline_faults(v, facts)
    if faults:
        event = next((x for x in (rows[0].get('what_happened') or []) if len(x.split()) <= 20), '') if rows else ''
        for other in list(spare) + ([_vl.placed(rows[0]['id'], event).rstrip('.')] if event else []):
            line = other['headline'] if isinstance(other, dict) else other
            if not _headline_faults(dict(v, headline=line), facts):
                if isinstance(other, dict):
                    v['so_what'] = other['so_what']
                    told = dict(v, headline=line, read=v['headline'] + '. ' + v['read'])
                    if all('does not name' in x for x in faults) and len(check(told, facts)[1]) <= len(check(dict(v, headline=line), facts)[1]):
                        v = told
                v['headline'] = line
                break
        else:
            return None
    least = {'so_what': 1, 'read': 3, 'watch': 1}
    for _ in range(6):
        hard = check(v, facts)[1]
        if not hard:
            if view['so_what'] != v['so_what']:  # "Cuba also stopped the flights" after the sentence before it went
                first = _vl.sentences(v['so_what'])[0]
                v['so_what'] = v['so_what'].replace(first, first.replace(' also ', ' ', 1), 1)
            return v
        best = None
        for f, few in least.items():
            parts = list(v[f]) if f == 'watch' else _vl.sentences(v[f])
            for i in range(len(parts) - 1, -1, -1):
                j = i + 1
                while f != 'watch' and j < len(parts) and _vl._POINTS_BACK.match(parts[j]):
                    j += 1                       # "It ..." after the sentence that goes would point at nothing
                rest = parts[:i] + parts[j:]
                if len(rest) < few:
                    continue
                new = dict(v, **{f: rest if f == 'watch' else ' '.join(rest)})
                left = len(check(new, facts)[1])
                if left < len(hard) and (best is None or left < best[0]):
                    best = (left, new)
        if best is None:
            return None
        v = best[1]
    return None


# ════════════════════════════════════════════════════════════════════════
# FACT PACKER
# ════════════════════════════════════════════════════════════════════════
# Word levels on a signal are news-volume readings: at most a watch (L3).
_LEVEL_WORD_MAP = {'surge': 3, 'high': 3, 'elevated': 3, 'normal': 1, 'low': 1, 'baseline': 0}


def _num_level(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v or '').strip().lower()
    if s.isdigit():
        return int(s)
    return _LEVEL_WORD_MAP.get(s)


def _txt(t, n=None):
    t = _gv.clean(str(t or '')).replace('**', '')
    t = _gv._HEZ_RX.sub('Hizballah', t)
    return t[:n] if n else t




def _allowed_theatres(region, bluf):
    ts = set((bluf.get('theatre_summary') or {}).keys())
    return ts | REGION_EXTRA.get(region, set()) | {'regional', region}


def _signals(region, bluf):
    allowed = _allowed_theatres(region, bluf)
    pool = bluf.get('signals') or bluf.get('top_signals') or []
    out = []
    for s in pool:
        if not isinstance(s, dict):
            continue
        th = str(s.get('theatre') or '').strip().lower() or 'regional'
        if th not in allowed:
            continue
        lvl = _num_level(s.get('level'))
        if lvl is not None and lvl <= 0:
            continue
        out.append(s)
    return out


def _update_memory(region, bluf, mem, now):
    """Stamp when each country reached its level and when its main event was first seen. Mutates mem."""
    now_iso = now.isoformat()
    reg = mem.setdefault('regions', {}).setdefault(region, {})
    first = not reg.get('began')
    reg.setdefault('began', now_iso)
    reg.pop('signals', None)                     # v1 kept every signal here; v2 does not need them
    ths = reg.setdefault('theatres', {})
    new_events = 'events' not in reg
    evs = reg.setdefault('events', {})
    levels = {}
    for th, t in (bluf.get('theatre_summary') or {}).items():
        lvl = _num_level((t or {}).get('level')) or 0
        rec = ths.get(th)
        if rec is None:
            rec = {'level': lvl, 'since': reg['began'] if first else now_iso, 'floor': first, 'prev': None}
        elif rec.get('level') != lvl:
            rec = {'level': lvl, 'since': now_iso, 'floor': False, 'prev': rec.get('level')}
        ths[th] = levels[th] = rec
        key = event_key(th, (t or {}).get('level_reason'))
        if key and (evs.get(th) or {}).get('key') != key:
            evs[th] = {'key': key, 'since': now_iso, 'floor': new_events}
    return evs, levels


def _hours(rec, now):
    try:
        return (now - datetime.fromisoformat(rec.get('since'))).total_seconds() / 3600
    except Exception:
        return 1e9


def _day_words(iso):
    try:
        d = datetime.fromisoformat(str(iso))
        return '%s %d' % (d.strftime('%B'), d.day)
    except ValueError:
        return ''


def event_key(th, why):
    """The main act in words, without its numbers: 'attackers killed people in niassa province'."""
    h = _vl.happened(th, why)
    t = (h['acts'] or [h['topic']])[0]
    return ' '.join(re.sub(r"[^a-z ]+", ' ', re.sub(r'\bthis week\b', '', str(t).lower())).split())[:90]


# Of the reports on one country, the writer sees first the newsrooms that a general reader knows.
_KNOWN_RX = re.compile(r"\b(?:reuters|associated press|ap news|afp|bbc|cnn|nbc|cbs|abc news|npr|pbs|bloomberg|axios|politico|al jazeera|al arabiya|asharq al-awsat|arab news|the new arab"
                       r"|middle east eye|al-monitor|france 24|rfi|deutsche welle|dw|guardian|financial times|new york times|washington post|wall street journal|euronews|sky news|times of israel"
                       r"|haaretz|jerusalem post|l.orient today|naharnet|the defense post|kyiv independent|ukrinform|notes from poland|yle|focus taiwan|south china morning post|nikkei|kyodo|nhk"
                       r"|manila standard|rappler|dawn|yonhap|the diplomat|long war journal|voa|rfe/rl|le monde|el pa[i\u00ed]s|infobae|el nuevo herald|miami herald|la prensa|semana|folha|o globo"
                       r"|africanews|punch|hiiraan online|garowe online|sudan tribune|radio dabanga|upi|the national)\b|^ap$", re.I)


_DEAD_RX = re.compile(r"\b(?:toll (?:rises|climbs|reaches|hits|passes|tops|jumps|grows)|kill(?:s|ed|ing)?|dead|deaths?|die[sd]?|behead\w*|massacre\w*|slain)\b", re.I)
_ACT_RX = re.compile(r"\b(?:struck|strikes?|sho(?:o)?ts? down|shooting down|downs|downed|hit(?:s|ting)?|attack(?:s|ed|ing)?|bomb(?:s|ed)?|shell(?:s|ed)?|fire[sd]|shot|crash(?:es|ed)?|seiz(?:e|es|ed)|captur(?:e|es|ed)|target(?:s|ed)|intercept(?:s|ed)?|abduct(?:s|ed)?)\b", re.I)
_DENY_RX = re.compile(r"\b(?:den(?:y|ies|ied)|(?:did not|didn['\u2019]t)(?: [\w'\u2019-]+){0,2}? (?:strike|carry out|conduct|attack|hit|target|bomb|launch|shell)|not an?\b|not [A-Z]\w+ (?:strike|attack)|claims?(?! (?:responsibility|credit|attack|strike|drone|(?!the |that |no )\w+ (?:attacks|strikes|drone|missile))))\b", re.I)
_TOTAL_RX = re.compile(r"\b(?:this year|last year|so far|in total|total of|a year|(?:war|conflict|genocide)(?:['\u2019]s)? (?:death )?toll|toll\b[^,;]*\b(?:war|conflict|genocide|since)|in (?:19|20)\d\d|since (?:the|january|february|march|april|may|june|july|august|september|october|november|december|(?:19|20)\d\d)|(?:killed|dead|deaths) in (?:the (?:past|last) )?[\w-]+ (?:months|years))\b", re.I)
_PLACES = {'saudi_arabia': re.compile(r'\bSaudi\b'), 'lebanon': re.compile(r"\b(?:beirut|bekaa|beqaa|baalbek|tyre|sidon|nabatieh|dahiyeh|dahieh|tripoli port|south lebanon|southern lebanon)\b", re.I)}
_THERE_RX = re.compile(r"\b(?:in|on|near|inside|outside|across|over|into|hits?|strikes?|struck|bombs?|bombed|shells?|shelled|attacks?|attacked)\s+((?:[\w'\u2019-]+\s*){1,4})", re.I)


def _act_there(th, t):
    """The headline puts the act in this country: 'targeted in Lebanon', 'strike near Beirut'. A group's name is not enough:
    'Israel hits Hizballah arms in Syria' is news on Syria, and 'Lebanon condemns the strike on Syria' is too."""
    return any(_vl._named(th, m.group(1)) or th in _PLACES and _PLACES[th].search(m.group(1)) for m in _THERE_RX.finditer(t))


_NUMBERS = 'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
_TENS = {'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50, 'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90, 'hundred': 100, 'dozens': 24, 'scores': 40, 'hundreds': 200}
_N = r"(\d[\d,]*|%s)" % '|'.join(_NUMBERS + list(_TENS))
_DIE = r"(?:kill(?:s|ed|ing)?|dead|die[sd]?|behead(?:s|ed)?|massacred?|slain)"
_TOLL_RX = re.compile(r"\b%s\b(?: (?!and |or |but |abduct|kidnap|injur|wound|hours?\b|days?\b|weeks?\b|months?\b|years?\b|attacks?\b|strikes?\b)[\w'\u2019-]+){0,4}? %s\b|\b%s(?: (?:at least|more than|over|about|around|some|up to|nearly))? %s\b" % (_N, _DIE, _DIE, _N), re.I)


# "Death toll from Niassa attack rises to 34": the newest count of one event. The toll of a war or "since ..." is a total (_TOTAL_RX).
_RISES_RX = re.compile(r"\btoll\b[^,;]*?\b(?:to|of|at|is|now|reaches|reached|hits|passes|passed|tops|nears|exceeds|above|over)(?: (?:at least|more than|over|about|around|nearly|almost))? %s\b(?![ -](?:hours?|days?|weeks?|months?|years?)\b)" % _N, re.I)


def _count_of(x):
    x = x.lower().replace(',', '')
    return int(x) if x.isdigit() else _TENS.get(x) or _NUMBERS.index(x) + 1


# "New year ceasefire in Ukraine follows massive strikes" is the main event of a war. Talk about one, or its end, is other news.
_TRUCE_RX = re.compile(r"\b(?:ceasefire|cease-fire|truce|peace (?:deal|agreement|treaty))\b", re.I)
_TRUCE_ON_RX = re.compile(r"\b(?:begins?|began|starts?|started|(?:takes?|took|comes?|came|goes|went) into (?:effect|force)|takes? effect|took effect|agrees? (?:to|on)|agreed|signs?|signed|follows)\b|\breports? an? (?:[\w-]+ ){0,4}(?:truce|ceasefire|cease-fire) this week\b", re.I)
_TRUCE_NOT_RX = re.compile(r"\b(?:calls?|urges?|propos\w+|offers?|talks?|negotiat\w+|demands?|rejects?|rejected|refus\w+|breach\w*|violat\w+|br[eo]ak\w*|collaps\w+|ends?|ended|expir\w+|hopes?|could|may|might|if|before|no|not|nothing|near|close to|plan\w*|ago|years? (?:after|on)|anniversar\w+|since|still|remains?|continues?|last (?:week|month|year)|months?|that|which|faces?|fragile|shaky|possible|likely|strain\w*|(?:second|third|fourth|fifth|\d+(?:st|nd|rd|th)) (?:day|week))\b", re.I)


def _truce(t):
    """A truce that begins now. Not one that holds, one of an earlier year, or one in a line that tells of deaths:
    "Truce signed, 12 killed hours later" ranks by its dead, so an old truce never hides a deadly strike."""
    old = any(int(y) < datetime.now(timezone.utc).year for y in re.findall(r"\b((?:19|20)\d\d)\b", t))
    return bool(_TRUCE_RX.search(t) and _TRUCE_ON_RX.search(t) and not _TRUCE_NOT_RX.search(t) and not _DEAD_RX.search(t) and not old)


def _tells(t):
    """How much a headline tells: 0 deaths, 1 an act, 2 other news, 3 a denial. Then the number of dead, the highest first.
    A total ('more than 200 dead this year') is no event, so its number does not count."""
    if _truce(t):
        return 0, -10 ** 6
    deny, dead = _DENY_RX.search(t), _DEAD_RX.search(t)
    if deny and not (dead and dead.start() < deny.start()):          # "Strike kills four, Israel denies it" still tells of deaths
        return 3, 0
    now = [x for x in re.split(r'[,;:.](?=\s)|\s[\u2013\u2014-]\s', t) if not _TOTAL_RX.search(x)]
    if any(_DEAD_RX.search(x) for x in now):
        return 0, -max([0] + [_count_of(x) for one in now for rx in (_TOLL_RX, _RISES_RX) for m in rx.finditer(one) for x in m.groups() if x])
    return (1 if any(_ACT_RX.search(x) for x in now) else 2), 0


def _outlet(x):
    """A search term ('IDF+strikes+operation+2026') or a feed name ('GoogleNews-EN') is no outlet."""
    x = _txt(x, 40)
    return '' if '+' in x or re.match(r'GoogleNews|Google News', x) else x


def _near(lv, by, why, th):
    """Headlines under other countries that may tell an act in this one. Only from a country at L3 or higher, and only
    from a newsroom that a general reader knows. Dec 31 2026: an L2 record held a story of March with no date. It named
    Russia's Primorsk, so it stood under Russia, and it became the headline of the Europe page."""
    out = [(x.get('title'), x.get('source') or x.get('outlet')) for t, ss in by.items() if t != th and lv.get(t, 0) >= 3
           for z in ss for x in (z.get('sources') or [])[:3] if isinstance(x, dict)]
    out += [(w.get('headline'), w.get('outlet')) for t, w in why.items() if t != th and lv.get(t, 0) >= 3]
    return [(t, o) for t, o in out if _KNOWN_RX.search(_outlet(o))]


_SPEAKER_TAIL_RX = re.compile(r"^(?:Moscow|Kremlin|Kyiv|Kiev|Tehran|Beijing|Washington|White House|Pentagon|Ankara|Pyongyang|NATO|UN|EU|IDF|IRGC|Hamas|Hezbollah|Hizballah|Houthis"
                              r"|(?:[\w.'\u2019-]+ ){0,4}(?:president|ministry|minister|officials?|police|army|military|governor|spokes(?:man|woman|person)|sources?|mayor|embassy|state media|office|lawmaker|diplomat|envoy|PM|FM))$", re.I)


def title_of(title, outlet=''):
    """A headline without the outlet at its end. Dec 31 2026: "Sandu hiding failures ... - Moscow" lost its last word and the
    page said "One news site reports that Sandu is hiding failures". A speaker at the end stays: "Moscow says: ..."."""
    t = str(title or '').strip()
    m = re.search(r'\s+[-|\u2013\u2014]\s+([^-|\u2013\u2014]{2,40})$', t)
    if not m:
        return t
    tail, squash = m.group(1).strip(), lambda x: re.sub(r'\W+|^the ', '', str(x or '').lower())
    if _SPEAKER_TAIL_RX.match(tail) and squash(tail) != squash(outlet):
        return '%s %s: %s' % (tail[:1].upper() + tail[1:], 'say' if re.search(r'(?:officials|sources|police|Houthis)$', tail, re.I) else 'says', t[:m.start()])
    return t[:m.start()] if t[m.start():].strip()[0] in '-|' else t


def _reports(th, why, own, others=()):
    """[{outlet, headline}]: the headline behind the level, then the sources of the country's own signals, then a headline
    under another country that puts an act in this one. The one that tells the most comes first."""
    out, seen = [], set()
    rows = [(why.get('headline'), why.get('outlet'))]
    for s in own:
        rows += [((x or {}).get('title'), (x or {}).get('source') or (x or {}).get('outlet'))
                 for x in (s.get('sources') or [])[:3] if isinstance(x, dict)]
    near = [(t, o) for t, o in others if t and _outlet(o) and _tells(str(t))[0] <= 1 and _act_there(th, str(t))]
    for title, outlet in rows + near[:4]:
        t = title_of(_txt(title, 170), outlet)
        tail = re.search(r'\s-\s([^-]{2,40})$', _txt(title, 170))
        k = re.sub(r'\W+', '', t.lower())[:60]
        if t and k not in seen:
            seen.add(k)
            out.append({'outlet': _outlet(outlet) or (tail.group(1).strip() if tail else ''), 'headline': t})
    return sorted(out, key=lambda r: (_tells(r['headline']), not _KNOWN_RX.search(r['outlet'])))[:4]


def _saved_act(th, own):
    """'Israel struck targets in Lebanon this week.' When the level comes from a subject and not from one act, the
    country's strongest signal often holds the act in a sentence of its own."""
    for s in own[:3]:
        for one in _vl.sentences(_txt(s.get('long_text'))):
            if one.endswith('this week.') and 5 <= len(one.split()) <= 24 and _vl._named(th, one) and not _BANNED_RX.search(one) and not re.search(r'\bL\d\b|[:;()]|--', one) \
                    and re.search(r'\b(?:struck|hit|killed|attacked|fired|shot|seized|launched|bombed|entered|crossed|shelled)\b', one):
                return one
    return ''


def _background(bluf, th, most=3):
    """Standing facts on this country from the hub wheels: what it hosts, sells or depends on."""
    cp = bluf.get('convergence_panel') or {}
    notes = [x for x in (cp.get('emanating') or []) if isinstance(x, dict)]
    for w in cp.get('resident_wheels') or []:
        notes += [x for x in (w.get('spokes') or []) if isinstance(x, dict)]
    notes = [x for x in notes if x.get('country') == th and x.get('state') == 'lit' and x.get('relationship_note')]
    notes.sort(key=lambda x: -(_num_level(x.get('level')) or 0))
    out = []
    for x in notes:
        for one in _vl.sentences(_txt(x['relationship_note']))[:2]:
            if one not in out and 6 <= len(one.split()) <= 34 and not _vl.STALE_RX.search(one) and not re.search(r'\bL\d\b|;|\u2026|spoke|\bwheel|checklist', one) \
                    and not _vl.ORDERS_RX.search(one):
                out.append(one)
    return out[:most]


def _tidy(name, th):
    """'BALTIC STATES' and 'the UAE' as they stand in a sentence."""
    n = _vl._name(th)
    return n if n != str(th).replace('_', ' ').title() else (_txt(name).title() if str(name or '').isupper() else _txt(name) or n)


def pack(region, bluf, events=None, levels=None, now=None):
    """(facts for the writer, meta for the rewrite rule)."""
    now = now or datetime.now(timezone.utc)
    events, levels = events or {}, levels or {}
    ts = bluf.get('theatre_summary') or {}
    lv = {th: (_num_level((t or {}).get('level')) or 0) for th, t in ts.items()}
    why = {th: (t or {}).get('level_reason') or {} for th, t in ts.items()}
    moves = [{'id': th, 'was': r['prev'], 'now': lv[th]} for th, r in levels.items()
             if th in lv and r.get('prev') is not None and not r.get('floor') and _hours(r, now) <= NEW_HOURS and r['prev'] != lv[th]]
    was = {m['id']: m['was'] for m in moves}
    by = {}
    for s in _signals(region, bluf):
        by.setdefault(str(s.get('theatre') or '').lower(), []).append(s)
    rows, lower = [], []
    for th in _vl.order(lv, why, moves):
        h = _vl.happened(th, why[th])
        if lv[th] < 3 and (not h['acts'] or len(rows) >= 9):
            lower.append(_tidy((ts[th] or {}).get('display'), th))
            continue
        own = sorted(by.get(th, []), key=lambda s: -(s.get('priority') or 0))
        row = {'id': th, 'country': _tidy((ts[th] or {}).get('display'), th), 'level': lv[th], 'level_word': _vl._label(lv[th])}
        if h['acts']:
            row['what_happened'] = [_APPROVAL_RX.sub('', x).replace('  ', ' ').replace(' ,', ',').replace(' .', '.') for x in h['acts'][:3]]
            if h['effects']:
                row['since_then'] = h['effects'][:4]
        elif why[th].get('lifted_by'):
            row['what_happened'] = [_vl.event_line(th, lv[th], why[th])]
        elif _saved_act(th, own):
            row['what_happened'] = [_saved_act(th, own)]
        if h['topic']:
            row['topic'] = h['topic']
        if th in was:
            row['was'] = was[th]
            row['level_change'] = '%s from L%d to L%d on %s' % ('rose' if lv[th] > was[th] else 'fell', was[th], lv[th],
                                                                _day_words(levels[th].get('since')))
        ev = events.get(th) or {}
        row['new'] = bool(th in was or (ev and not ev.get('floor') and _hours(ev, now) <= NEW_HOURS))
        if len(rows) < 7:
            row['reports'] = _reports(th, why[th], own, _near(lv, by, why, th))
            for r in row['reports']:
                r['outlet'] = r['outlet'] or 'one outlet'                       # a search term stood there. Without a name, the writer told the headline as a fact
            for r in row['reports']:             # the writer sees no web address, and AFP is a news agency to most readers
                r['outlet'] = _site(r['outlet'])
                if th == 'philippines' and r['outlet'].upper() != 'AFP':
                    r['headline'] = re.sub(r'\bAFP\b(?! (?:photo|reports?)\b)', 'the Philippine military', r['headline'])
            matters = (h['why'] + [x for x in _vl.matters(bluf, th, 3) if x not in h['why']])[:5 if not rows else 3]
            if matters:
                row['why_it_matters'] = matters
            standing = _background(bluf, th) if len(rows) < 5 else []
            if re.match(r'(?:Armed men|Attackers|Gunmen|Unknown|Unidentified|People were)\b', (h['acts'] or [''])[0]):
                told = ' '.join(r['headline'] for r in row['reports'])          # nobody named the attacker, so the text gets no group to put beside the act
                keep = lambda x: not any(g.lower() not in told.lower() for g in re.findall(r"\b(?:JNIM|ISIS|ISWAP|IS [A-Z][a-z]+|Islamic State|al-Qaeda|al-Shabaab|Boko Haram|ADF|M23|ELN|FARC|RSF)\b", x))
                standing = [x for x in standing if keep(x)]
                if row.get('why_it_matters'):
                    row['why_it_matters'] = [x for x in row['why_it_matters'] if keep(x)]
            if standing:
                row['background'] = standing
        rows.append(row)
    quiet = [_tidy((ts[th] or {}).get('display'), th) for th in sorted(lv) if lv[th] < 2]      # L0 and L1. A country at L2 is not quiet
    facts = {
        'region': REGION_NAMES.get(region, region),
        'today': '%s %d, %d' % (now.strftime('%B'), now.day, now.year),
        'countries': rows,
        'at_L2_or_lower': {'count': sum(1 for x in lv.values() if x <= 2), 'at_L2': lower, 'quiet': quiet},
        'not_read': sorted({_vl._name(str(x)) for x in (bluf.get('trackers_missing') or []) + (bluf.get('trackers_stale') or [])}),
    }
    if not levels:
        facts['ages_unread'] = 'Ages could not be read. Call nothing new.'
    wide = [{'hub': _txt(w.get('title') or w.get('hub')).replace(' WHEEL', '').title(), 'countries_with_reports': w.get('rim_lit_count') or w.get('lit_count'),
             'regions': sorted(((w.get('breadth') or {}).get('regions_lit') or {}).keys())}
            for w in ((bluf.get('convergence_panel') or {}).get('resident_wheels') or []) if w.get('converged')]
    if wide:
        facts['wider_pattern'] = wide[:1]
    meta = {'levels': lv, 'events': {r['id']: event_key(r['id'], why[r['id']]) for r in rows if r['level'] >= 3},
            'lead': rows[0]['id'] if rows else '', 'exits': exits(bluf)}
    return facts, meta


def fingerprint(meta):
    """What matters: each country's level, and the main event of those at L3 or higher."""
    blob = json.dumps([PROMPT_VERSION, sorted((meta.get('levels') or {}).items()), sorted((meta.get('events') or {}).items())],
                      ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()[:16]


# ════════════════════════════════════════════════════════════════════════
# MEMORY (strict read: a failed read must not look like day zero)
# ════════════════════════════════════════════════════════════════════════
def _rget_checked(key):
    url, tok = _gv.UPSTASH_REDIS_URL, _gv.UPSTASH_REDIS_TOKEN
    if not (url and tok):
        return None, False
    try:
        r = requests.get(f'{url}/get/{key}', headers={'Authorization': f'Bearer {tok}'}, timeout=5)
        if r.status_code != 200:
            return None, False
        res = r.json().get('result')
        return (json.loads(res) if res else None), True
    except Exception:
        return None, False


def _today():
    return datetime.now(timezone.utc).strftime('%Y-%m-%d')


def _count(key):
    return int((_gv._rget(key) or {}).get('n', 0))


# ════════════════════════════════════════════════════════════════════════
# REFRESH
# ════════════════════════════════════════════════════════════════════════
def _region_markets(region):
    """Flagged prediction markets on this region (Redis read only)."""
    try:
        import prediction_markets as _pm
        p = _pm.latest() or {}
    except Exception:
        return [], []
    rows, fp = [], []
    for it in p.get('items') or []:
        if 'region:%s' % region not in (it.get('pages') or []) or not it.get('flags'):
            continue
        h = it.get('headline') or {}
        try:                                     # odds of a question that ends in hours say nothing about what comes
            if (datetime.fromisoformat(h['ends']) - datetime.now(timezone.utc)).total_seconds() < 48 * 3600:
                continue
        except (KeyError, TypeError, ValueError):
            pass
        rows.append({'question': it.get('label'), 'exact_question': h.get('question') or h.get('option'), 'until': h.get('ends_label'), 'traders_odds_now': h.get('odds'),
                     'flags': [f.get('text') for f in it['flags']],
                     'settled': ['"%s" settled %s' % (s.get('question') or s.get('option'), s.get('settled_label'))
                                 for s in (it.get('settled_recent') or [])[:1]],
                     'contract_note': it.get('note')})
        fp += ['%s:%s' % (it.get('id'), f.get('kind')) for f in it['flags']
               if f.get('kind') in ('settled', 'consensus', 'divergence')]
    return rows[:5], fp


def _moves(then, now_levels):
    """Moves to, from or above L3 since the text was written."""
    return [{'id': th, 'was': then[th], 'now': lv} for th, lv in sorted(now_levels.items())
            if isinstance(then.get(th), int) and then[th] != lv and max(then[th], lv) >= 3]


# The sentences of leader_exit.py, as a tracker saves them and as event_key() keeps them.
_EXIT_RX = re.compile(r"\btwo or more outlets report that\b[^.]*?\b(?:died|was killed|resigned|was removed from office|impeached|the army took power in|the government of [\w ]+ fell|an early election was called in)\b", re.I)


def exits(bluf):
    """The countries whose saved reason tells of a leader's or a government's exit."""
    return sorted(th for th, t in ((bluf or {}).get('theatre_summary') or {}).items()
                  if _EXIT_RX.search(re.sub(r"[,'\u2019]", ' ', str(((t or {}).get('level_reason') or {}).get('reason') or ''))))


def withdrawn(latest, now_exits):
    """The countries whose exit the stored text was given and the trackers no longer report."""
    told = latest.get('exits_at_write')
    if not isinstance(told, list):
        told = [th for th, key in (latest.get('events_at_write') or {}).items() if _EXIT_RX.search(str(key))]
        view = latest.get('view') or {}          # a text from before this rule: its own words, if the exit was not the main event
        if not told and not now_exits and re.search(r"\boutlets report that (?:its|the) government (?:of [\w ]+ )?fell\b", '%s %s' % (view.get('so_what'), view.get('read'))):
            return ['the government']
    return sorted(set(told) - set(now_exits))


def decide(latest, meta, now):
    """('reuse' | 'upgrade' | 'event' | 'story' | 'page' | 'wait', the reason in words). No Redis, no call."""
    if not latest.get('view') or latest.get('prompt_version') != PROMPT_VERSION or not isinstance(latest.get('levels_at_write'), dict):
        return 'upgrade', 'no text by the present rules yet'
    if latest.get('voice_version') != __version__ and any(str(x).startswith('code took out') for x in latest.get('style_flags') or []):
        return 'upgrade', 'code mended this text, and the rules are newer now'        # two regions of Jan 1 2027, not all five
    gone = withdrawn(latest, meta['exits']) if isinstance(meta.get('exits'), list) else []
    if gone:
        return 'event', 'a report on an exit was taken back: %s' % ', '.join(gone)
    if latest.get('fingerprint') == fingerprint(meta):
        return 'reuse', ''
    moves = _moves(latest['levels_at_write'], meta['levels'])
    words = ', '.join('%s L%d to L%d' % (m['id'], m['was'], m['now']) for m in moves)
    if any(max(m['was'], m['now']) >= 4 for m in moves):
        return 'event', words
    if moves:
        seen = latest.get('pending') or {}
        if seen.get('moves') == words and now - (seen.get('at') or now) >= WATCH_SEC * 0.6:
            return 'event', words
        return 'wait', words
    age = now - (latest.get('written_epoch') or 0)
    lead = meta.get('lead')
    if (meta['levels'].get(lead, 0) >= 4 and age >= STORY_AGE_SEC
            and (lead != latest.get('lead_at_write') or meta['events'].get(lead) != (latest.get('events_at_write') or {}).get(lead))):
        return 'story', 'the main event is new: %s' % lead
    if age >= PAGE_AGE_SEC:
        return 'page', 'the text is %d hours old' % (age // 3600)
    return 'wait', ''


def _caps(kind, region, rise=False):
    """[(counter, its cap)] for one more write-up of this kind. One write a region and two in all stay
    free for a country that rises to L4 or higher (level_jump.py starts it, or the next look does)."""
    if kind == 'page':
        return [('page', PAGE_TOTAL_CAP)]
    if kind == 'upgrade':
        return [('upgrade:%s' % PROMPT_VERSION, UPGRADE_CAP)]
    out = [('%s:event' % region, EVENT_REGION_CAP - (not rise)), ('event', EVENT_TOTAL_CAP - (0 if rise else 2))]
    return out + ([('%s:story' % region, STORY_CAP)] if kind == 'story' else [])


def _ask(facts):
    """(view, soft rules still broken, usage). A text that breaks a rule goes back once."""
    seen, total = [], {'input_tokens': 0, 'output_tokens': 0, 'est_cost_usd': 0.0, 'calls': 0}

    def test(obj):
        view, hard, soft = check(obj, facts)
        seen.append((obj, view, hard, soft))
        return view
    earlier = None
    sheet = dict(facts, countries=[{k: x for k, x in c.items() if k not in ('id', 'was')} for c in facts.get('countries') or []])
    for _ in range(2):
        _view, usage = _gv._call_claude(sheet, system=SYSTEM_PROMPT, schema=OUTPUT_SCHEMA, validate=test,
                                        max_tokens=REGION_MAX_TOKENS, writer='regional', earlier=earlier)
        for k in ('input_tokens', 'output_tokens', 'est_cost_usd'):
            total[k] = round(total[k] + (usage.get(k) or 0), 4)
        total['calls'] += 1
        obj, view, hard, soft = seen[-1]
        if not hard and not soft:
            return complete(view, facts), [], total
        earlier = (obj, '; '.join(hard + soft)[:900])
    good = [x for x in seen if not x[2]]
    if not good:
        kept = []
        for obj, view, hard, soft in reversed(seen):
            print('[Regional voice] %s refused text (%s): %s' % (facts.get('region'), '; '.join(hard)[:300], json.dumps(view, ensure_ascii=False)[:1500]))
            fixed = repair(view, facts, [x[1] for x in seen if x[1] is not view])
            if fixed:
                fixed = polish(fixed, facts)
                kept.append((sum(len(_vl.sentences(view[f])) - len(_vl.sentences(fixed[f])) for f in ('so_what', 'read')) + len(check(fixed, facts)[2]), len(kept), fixed, hard))
        if kept:                                 # the draft that loses the least and has the fewest small faults
            _n, _i, fixed, hard = min(kept, key=lambda x: x[:2])
            return complete(fixed, facts), check(fixed, facts)[2] + ['code took out: %s' % '; '.join(hard)[:200]], total
        raise Broken(seen[-1][2], seen[-1][1])
    done = [polish(x[1], facts) for x in good]
    best = min(done, key=lambda x: len(check(x, facts)[2]))
    return complete(best, facts), check(best, facts)[2], total


def _short_read(region, latest, on):
    """The page shows the text that code builds while the stored one is out of date."""
    if bool(latest.get('needs_short_read')) != on:
        latest['needs_short_read'] = on
        _gv._rset(LATEST_KEY % region, latest, VOICE_TTL)


def _write_region(region, facts, meta, allow_call, reason):
    now = time.time()
    latest = _gv._rget(LATEST_KEY % region) or {}
    kind, why = decide(latest, meta, now)
    if reason == 'manual':
        kind, why = 'event', 'asked for by hand'
    fp = fingerprint(meta)
    if kind == 'reuse':
        _short_read(region, latest, False)
        return {'status': 'reused', 'fingerprint': fp}
    if kind == 'wait':
        if why and (latest.get('pending') or {}).get('moves') != why:
            latest['pending'] = {'moves': why, 'at': now}
            _gv._rset(LATEST_KEY % region, latest, VOICE_TTL)
        return {'status': 'waits', 'why': why or 'small changes, the text is less than a day old'}
    if not allow_call:
        return {'status': 'facts_changed_call_not_allowed', 'fingerprint': fp}
    if not os.environ.get('ANTHROPIC_API_KEY'):
        return {'status': 'disabled_no_key'}
    if reason != 'manual' and now - (latest.get('last_attempt_epoch') or 0) < MIN_GAP_SEC:
        return {'status': 'min_gap'}
    if reason != 'manual' and latest.get('broken_fingerprint') == fp and latest.get('broken_by') == __version__ and now - (latest.get('last_attempt_epoch') or 0) < 6 * 3600:
        return {'status': 'broken_text', 'error': latest.get('last_error')}
    day = _today()
    rise = any(m['now'] >= 4 > m['was'] for m in _moves(latest.get('levels_at_write') or {}, meta['levels']))
    counts = [(k, _count(CALLS_KEY % (k, day)), cap) for k, cap in _caps(kind, region, rise)]
    full = next((k for k, n, cap in counts if n >= cap), None)
    if full:
        latest['held_by'] = 'daily limit: %s' % full
        latest['needs_short_read'] = kind != 'page'
        _gv._rset(LATEST_KEY % region, latest, VOICE_TTL)
        return {'status': 'daily_cap_reached', 'cap': full, 'kind': kind}
    try:
        import voice_budget
        if not voice_budget.allow('regional', event=kind not in ('page', 'upgrade')):
            latest['held_by'] = "the month's budget"
            latest['needs_short_read'] = kind != 'page'
            _gv._rset(LATEST_KEY % region, latest, VOICE_TTL)
            return {'status': 'month_budget_wait', 'kind': kind}
    except ImportError:
        pass
    for k, n, _cap in counts:
        _gv._rset(CALLS_KEY % (k, day), {'n': n + 1}, 2 * 24 * 3600)
    latest['last_attempt_epoch'] = now
    _gv._rset(LATEST_KEY % region, latest, VOICE_TTL)
    try:
        t0 = time.time()
        call_facts = dict(facts)
        traders, _flags = _region_markets(region)
        if traders:
            call_facts['traders'] = traders[:2]
        view, soft, usage = _ask(call_facts)
        rec = {
            'region': region, 'region_name': REGION_NAMES.get(region, region),
            'view': view, 'fingerprint': fp, 'prompt_version': PROMPT_VERSION,
            'generated_at': datetime.now(timezone.utc).isoformat(), 'written_epoch': now,
            'bluf_generated_at': meta.get('as_of'),
            # voice_levels.py compares these with the current levels
            'levels_at_write': meta['levels'], 'events_at_write': meta['events'], 'lead_at_write': meta['lead'], 'exits_at_write': meta.get('exits') or [],
            'model': _gv.VOICE_MODEL, 'voice_version': __version__,
            'usage': usage, 'seconds': round(time.time() - t0, 1), 'reason': reason, 'kind': kind, 'why': why,
            'last_attempt_epoch': now, 'needs_short_read': False,
            'label': 'Plain-language read, AI-drafted from Asifah signals',
            'style_flags': soft,
        }
        _gv._rset(LATEST_KEY % region, rec, VOICE_TTL)
        print('[Regional voice] %s written (%s: %s) in %.0fs, %d call(s), ~$%.3f'
              % (region, kind, why, rec['seconds'], usage['calls'], usage['est_cost_usd']))
        if soft:
            print('[Regional voice] %s small style faults, published: %s' % (region, '; '.join(soft)[:300]))
        return {'status': 'written', 'kind': kind, 'fingerprint': fp, 'usage': usage}
    except Exception as e:
        print('[Regional voice] %s no new text (non-fatal): %s' % (region, str(e)[:300]))
        latest['last_error'], latest['error_rules'] = str(e)[:300], PROMPT_VERSION
        latest.pop('held_by', None)
        latest['last_error_at'] = datetime.now(timezone.utc).isoformat()
        if isinstance(e, Broken):
            latest['broken_fingerprint'], latest['broken_by'] = fp, __version__       # a corrected checker may ask again
        latest['needs_short_read'] = True
        _gv._rset(LATEST_KEY % region, latest, VOICE_TTL)
        return {'status': 'broken_text' if isinstance(e, Broken) else 'call_failed', 'error': str(e)[:300]}


def refresh_all(blufs, allow_call=True, reason='organic', only=None):
    """Pack every region (always: memory stays current even on ?force), then
    write the regions whose facts changed (only when allow_call). Never raises."""
    report = {}
    with _lock:
        if _running['busy']:
            return {'status': 'already_running'}
        _running['busy'] = True
    try:
        now = datetime.now(timezone.utc)
        mem, ok = _rget_checked(MEMORY_KEY)
        mem = mem if isinstance(mem, dict) else {}
        for region in REGIONS:
            if only and region != only:
                continue
            bluf = (blufs or {}).get(region)
            if not isinstance(bluf, dict):
                report[region] = {'status': 'no_bluf'}
                continue
            try:
                events, levels = _update_memory(region, bluf, mem, now) if ok else ({}, {})
                facts, meta = pack(region, bluf, events, levels, now)
                meta['as_of'] = bluf.get('generated_at')
                _gv._rset(FACTS_KEY % region, {'facts': facts, 'meta': meta}, VOICE_TTL)
                report[region] = _write_region(region, facts, meta, allow_call, reason)
            except Exception as e:
                report[region] = {'status': 'pack_failed', 'error': str(e)[:160]}
        if ok:
            _gv._rset(MEMORY_KEY, mem, MEMORY_TTL)
        else:
            report['_memory'] = 'unread -- ages marked unread, memory not overwritten'
        return report
    finally:
        with _lock:
            _running['busy'] = False


def refresh_async(blufs, allow_call=True, reason='organic'):
    """Fire-and-forget after the GPI build; the GPI response never waits."""
    try:
        threading.Thread(target=refresh_all, args=(blufs, allow_call, reason),
                         daemon=True, name='regional-voice').start()
    except Exception as e:
        print('[Regional voice] could not start thread: %s' % str(e)[:120])


# ════════════════════════════════════════════════════════════════════════
# THE LOOP: a level that moves late in the day gets its text late in the day
# ════════════════════════════════════════════════════════════════════════
def look():
    """One look at the five saved summaries (Redis reads only)."""
    blufs = {r: _gv._rget(_vl.BLUF_KEY % r) for r in REGIONS}
    rep = refresh_all({r: b for r, b in blufs.items() if isinstance(b, dict) and b.get('theatre_summary')}, True, 'watch')
    done = {r: s.get('status') for r, s in rep.items() if isinstance(s, dict) and s.get('status') not in ('reused', 'waits', 'no_bluf')}
    if done:
        print('[Regional voice] look: %s' % done)
    return rep


def start_watch():
    if _running.get('watch'):
        return
    _running['watch'] = True

    def loop():
        import loop_due                          # a restart does not start the wait again
        first = 12 * 60                          # the first summaries after a restart come first
        try:                                     # new writing rules do not wait: the look reads saved summaries only
            if any((_gv._rget(LATEST_KEY % r) or {}).get('prompt_version') != PROMPT_VERSION for r in REGIONS):
                first = 60
        except Exception:
            pass
        loop_due.run('regional_voice_watch', look, WATCH_SEC, first)
    threading.Thread(target=loop, daemon=True, name='regional-voice-watch').start()
    print('[Regional voice] v%s: a look every %d minutes' % (__version__, WATCH_SEC // 60))


def refresh_from_stored(region):
    """The manual button: rewrite one region from its last stored facts
    (no GPI rebuild, no regional fetch). Daily caps still apply."""
    kept = _gv._rget(FACTS_KEY % region)
    if not isinstance(kept, dict) or not kept.get('meta'):
        return {'status': 'no_stored_facts', 'note': 'Load /api/gpi once so the facts are packed.'}
    return _write_region(region, kept['facts'], kept['meta'], True, 'manual')


def latest(region=None):
    """Stored write-up(s). Reading never calls Claude."""
    def one(r):
        rec = _gv._rget(LATEST_KEY % r) or {}
        if not rec.get('view'):
            return {'region': r, 'available': False, 'last_error': rec.get('last_error')}
        hide = ('last_attempt_epoch', 'written_epoch', 'pending', 'broken_fingerprint', 'events_at_write', 'lead_at_write', 'exits_at_write')
        out = {k: v for k, v in rec.items() if k not in hide}
        out['available'] = True
        old = rec.get('prompt_version') != PROMPT_VERSION or time.time() - (rec.get('written_epoch') or 0) > OLDEST_SEC
        if old:                                  # by older rules, or from yesterday: the page shows the short read from today's reports
            out['needs_short_read'] = True
        elif rec.get('exits_at_write') != [] and withdrawn(rec, ()):   # the text tells of an exit: does the newest summary still report it?
            bluf = _vl._rget(_vl.BLUF_KEY % r)
            if (bluf or {}).get('theatre_summary') and withdrawn(rec, exits(bluf)):
                out['needs_short_read'] = True
        # Dec 24 2026: a headline may not name a level a country has since left
        return _vl.current_region(r, out)
    if region:
        return one(region)
    regions = {r: one(r) for r in REGIONS}
    return {'regions': regions, 'status': status_of(regions)}


def status_of(regions):
    """For a check after a change of the rules: which regions have their AI text by the present rules, and what holds the others."""
    def why(x):
        if x.get('prompt_version') == PROMPT_VERSION and not x.get('rebuilt'):
            return ''
        return (x.get('held_by') or ('refused: %s' % x['last_error'] if x.get('error_rules') == PROMPT_VERSION else 'waits for the next look'))[:300]
    waits = {r: why(x) for r, x in regions.items() if why(x)}
    return {'rules': PROMPT_VERSION, 'all_written_by_ai': not waits, 'written_by_ai': [r for r in regions if r not in waits], 'short_read': waits}
