"""
country_voice.py -- Asifah Analytics -- ME backend -- v1.1.0
6 December 2026
================================================================================
THE PLAIN-LANGUAGE VOICE FOR COUNTRY RHETORIC PAGES

WHAT IT DOES
  The GPI, the five regional pages and the three trackers already carry a
  plain-language read. Country pages did not. This module reads a country
  tracker's own cached output (rhetoric:<country>:latest -- every backend
  writes to the same Upstash), packs it into a compact FACT SHEET, and asks
  Claude to write it up for a reader at any level, in the Minto pyramid:
      headline          the governing thought
      so_what           two sentences that answer the unasked question
      unasked_question  the question a smart reader should be asking
      read              at most three supports, for a practitioner
      watch             two or three concrete things to look for

  Served by the ME backend at
      /api/country-voice?country=mali          -> one country (the page)
      /api/country-voice                       -> the enabled list + status
  The page script (resources/asifah-country-voice.js) puts it at the top of
  the So What card; the tracker's own deterministic prose stays underneath.

WHY ON THE ME BACKEND
  One API key, one $20 Console cap, one set of counters -- the same reason the
  regional voice lives here. The facts are already in the shared Redis.

COST GUARDRAILS (same rules as gpi_voice / regional_voice)
  1. Rewrite a country ONLY when its facts change. The fingerprint covers the
     level, the signature reads' STATES, which signals and red lines are
     present and what is new -- not scores, counts or timestamps.
  2. ?force / ?refresh on a TRACKER never reaches this module. Reading
     /api/country-voice never calls Claude. A manual rewrite needs
     &refresh=<VOICE_REFRESH_TOKEN> (Rachel types it; it is never in code).
  3. Caps: 2 writes per country per day, 12 in total per day, 15-minute gap.
  4. Haiku 5.5 by default (COUNTRY_VOICE_MODEL): about a tenth of a cent per
     write-up. Thinking off. Outer fence: the Console's $20/month cap.
  5. Any failure -> the last good write-up stays, or nothing; the page then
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

__version__ = '1.1.0'   # Dec 28 2026: the event that sets the level leads the write-up, and a new event may use a third write that day (the total cap stays). 1.0.9 Dec 21 2026 (b): Honduras enabled (rhetoric-honduras.html + honduras-stability.html); total cap 42 -> 44 (22 pages x 2 refreshes). 1.0.8 Dec 21 2026: Bolivia enabled (rhetoric-bolivia.html + bolivia-stability.html); total cap 40 -> 42 (21 pages x 2 refreshes). 1.0.7 Dec 19 2026 (b): total cap 28 -> 40 so all 20 pages get both daily refreshes. 1.0.6 Dec 19 2026: Yemen and Saudi Arabia enabled (four-scale So What on their rhetoric pages); string theatre_level read from theatre_escalation_level; standing page questions for both; total cap 24 -> 28. 1.0.5 Dec 18 2026: Haiku runs with thinking off (between_tools is Sonnet-only, so Haiku fell back to adaptive thinking that used up max_tokens and returned no text); 2000-token room; stop_reason checked before parsing. 1.0.4 Dec 6 2026 (e): Panama enabled. 1.0.3 Dec 6 2026 (d): the eight WHA rhetoric pages enabled (Argentina, Paraguay, Mexico, Canada, Chile, Peru, Cuba, Venezuela); WHA payload shapes packed (red-lines list, summary dict, name, China-US drift band); the unasked question always reaches region, hemisphere/continent and world (prompt country-v2); total cap 24. 1.0.2 Dec 6 2026 (c): Dec 6 2026 (c): Niger, CAR and the DRC enabled. 1.0.1 Dec 6 2026 (b): Somalia + Sudan enabled; older payload shapes (interpretation so_what dict, junction / compound / multi-hub trajectory reads) packed too. 1.0.0 Dec 6 2026
PROMPT_VERSION = 'country-v3'      # part of the fingerprint: a prompt upgrade rewrites once

# Pages with the voice. Add a country the day its page gets the script line.
ENABLED = tuple(c.strip() for c in os.environ.get(
    'COUNTRY_VOICE_LIST', 'mali,burkina_faso,ghana,cote_d_ivoire,somalia,sudan,niger,car,drc,'
                           'argentina,paraguay,mexico,canada,chile,peru,cuba,venezuela,panama,'
                           'yemen,saudi_arabia,bolivia,honduras').split(',') if c.strip())

COUNTRY_VOICE_MODEL = os.environ.get('COUNTRY_VOICE_MODEL', 'claude-haiku-5-5')
COUNTRY_DAILY_CAP   = int(os.environ.get('COUNTRY_VOICE_DAILY_CAP', '2'))
COUNTRY_TOTAL_CAP   = int(os.environ.get('COUNTRY_VOICE_TOTAL_CAP', '44'))   # Dec 21 2026 (b): 42 -> 44 (Honduras: 22 pages x 2 refreshes). Dec 21 2026: 40 -> 42 (Bolivia: 21 pages x 2 refreshes). Dec 19 2026: 28 -> 40; 28 ran out before Yemen + Saudi
COUNTRY_MIN_GAP     = int(os.environ.get('COUNTRY_VOICE_MIN_GAP_SEC', '900'))
COUNTRY_MAX_TOKENS  = 2000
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
VOICE_TTL   = 14 * 24 * 3600
MEMORY_TTL  = 60 * 24 * 3600

_lock = threading.Lock()
_running = {'busy': False}


# ════════════════════════════════════════════════════════════════════════
# THE WRITER'S INSTRUCTIONS
# ════════════════════════════════════════════════════════════════════════
SYSTEM_PROMPT = """You are the plain-language writer for Asifah Analytics, an open-source geopolitical monitor. Asifah's sensors have already done the analysis for ONE country. Your job is to make it readable: tell a reader at any level what the picture in this country is, what is new, and why it matters (the "So What"), using only the fact sheet you are given.

VOICE
- Intelligence-product structure in plain words: bottom line first, then support.
- Institutional voice: "we assess", "Asifah reads". Never "I". Never describe yourself or how this text was produced.
- Calm and specific. Name the places, actors and numbers in the fact sheet. No throat-clearing, no filler.
- Judgment words are yours to choose ("likely", "appears to", "suggests"), but never claim more certainty than the evidence carries. Never write "will" about the future.

THE PYRAMID (MINTO) -- A DISCIPLINE, NOT A TEMPLATE
- Before writing, decide the governing thought: the one sentence the reader must leave with. The headline carries it; the first sentence of "so_what" restates it plainly.
- Name the unasked question in "unasked_question": the question a smart reader should be asking after these facts but probably is not. It always reaches beyond the border: what this country's picture means for its region, its continent (or hemisphere) and the world -- why should a reader elsewhere care? The fact sheet's "ripples" give the chain at those scales for the actors that are moving; use them when present. The fact sheet's "page_question" is the standing version for this country; sharpen it to THIS week if the facts allow, keep it if they do not. The "so_what" answers it. Never pose a question the fact sheet cannot help answer.
- "read" gives at most three supports, each making a different point, ordered by consequence. No two may say the same thing in different words.
- Use the contrast between what is standing and what changed only when that contrast IS the news. Never write the words "situation", "complication", "question" or "answer" as labels, and do not open every write-up the same way: the structure should be felt, not seen.

LEVELS
- Country levels come from a rhetoric tracker: weighted volume and severity of reporting and statements -- not event counts, not probabilities. Say "reporting points to..." rather than presenting a level as a measured fact on the ground.
- Say a level in words first, with the number in parentheses the first time, e.g. "standoff hardening (L3)". After that, words only. Use "level_words".
- Ladder, for your own use: L0 quiet; L1 rhetorical signalling; L2 pressure building; L3 standoff hardening; L4 armed incident; L5 active war footing.
- ACTIVE CONFLICT RULE: a keyword alert or a surge in reporting is never "active conflict" on its own. Use "fighting" or "active conflict" only where "fronts" or a signal report actual fighting (attacks, clashes, strikes). A front marked "standing" is a long-running war: say it continues, briefly; it is not news unless its level changed.

THE EVENT BEHIND THE LEVEL
- "deciding_event" is the reported event that sets this country's level today. When it is there, it is the news. The headline names it in plain words (who did what, and where), and so does the first sentence of "so_what".
- Never write "no decisive break", "no event is confirmed" or similar words beside it. Never replace it with a general phrase such as "armed incidents" or "force signals".
- Say no more about it than its text says. It does not give damage, deaths or motives unless the text does.

THE SIGNATURE READS
- "reads" are this country's own instruments (for example a northern frontier, a gold-and-currency read, a China deal watch). Each has a state and a one-line reading. Use them as the evidence for your supports. Translate state names into plain words; never print a state name with underscores.
- A read whose state is "unread" means Asifah could not see that thing this window. Never turn it into calm or "no risk"; if it matters, say it could not be read.

FRESHNESS -- THE MOST IMPORTANT RULE
- What is new is decided by AGE, not prominence. A signal is new only if "is_new" is true; a read's state is new only if its "changed" is true; the level is new only if "level_change" is present. Everything else is long-running: say so briefly.
- Never write "tightening", "rising", "escalating" or "worsening" unless a level_change, a changed read or a new signal shows it.
- If nothing is new, say so plainly in the headline ("holding", "little changed"). That is a finding, not a failure.
- "previous_read" is your last headline and when it was written. If your lead is the same story, the headline must say what is DIFFERENT now, or lead with what is new; never repeat its wording.
- If "tracker_stale" is true, say in the read that the latest scan is older than usual.

HONESTY
- Use only facts in the fact sheet. Do not add events, numbers, names, history or context from outside it, even if you believe them true.
- Asifah reports convergence, not prediction. Do not forecast or recommend any action (buying, selling, travel, policy).
- PATTERN RECOGNITION IS WELCOME when the fact sheet supplies a precedent ("how JNIM grew in Burkina Faso"): say what today matches and that it describes what happened then, not what will happen now. Never introduce a precedent the fact sheet does not supply.
- Voices from state media or armed groups ("voice_of") are things said, not evidence. Attribute them ("Russian state media says...") and never repeat their claims as fact.
- Market figures are exposure, not advice. Never tell anyone what to buy or sell.
- Never mention the fact sheet, its fields or Asifah's mechanics ("is_new", "first seen", "72 hours", "spoke", "wheel", "tripwire", "two-outlet rule", "composite score", "vector"). Say what they MEAN: "long-running", "recently reported", "a warning trigger based on keywords", "confirmed by two outlets".
- No disclaimer lines ("this is not a forecast"). The page carries that label.

TERMS
- Spell it "Hizballah". Write "the United States" or "the USA" in prose (never "Us").
- Avoid Asifah shorthand ("L5 gate", "red line BREACHED", "voice-of lane"). A "red line" is a threshold the tracker treats as serious: say what it is.
- Hype words ("unprecedented", "collapse") only when the facts support them, and never as the first word of a headline.

THE SO WHAT AT FOUR SCALES
- Every So What answers "why does this matter, and to whom?" at four scales, in this order: local (the place itself and the people in it), regional (its neighbours), continental (its continent, hemisphere or sea basin, for example the Red Sea, the Sahel or the Eastern Mediterranean) and global (the wider world, great-power politics, trade and prices).
- Climb only as far as the facts carry it. For each scale, use what the fact sheet supports: an exposure, a dependency, a chokepoint, a "what_it_means", a ripple. If nothing supports a scale, skip it without comment. Never invent an effect to fill a scale, and never write that something "could spread" unless the fact sheet says so.
- Name the link between scales, not only the scales: "the strait carries a fifth of the world's oil, so a closure is a global price question", not "this matters regionally and globally".

PLAIN ENGLISH (ABOUT 80% OF THE WAY TO ASD-STE100)
- One idea per sentence. Most sentences 20 words or fewer; none over 25.
- Active voice, with a named actor: "Houthi leaders declared the strait closed", not "a closure was declared".
- One word, one meaning. Pick a term and keep it: do not switch between "fighting", "clashes" and "hostilities" for the same thing.
- Plain, common words: "use", not "utilize"; "start", not "commence"; "because", not "given that".
- No noun stacks of more than three words: "the Iran negotiation track status" becomes "where the Iran talks stand".
- No semicolons in the headline or the So What. Split the sentence instead.
- Keep the judgment words ("we assess", "likely", "probably", "appears to"). They are exact, not decoration, and these plain-English limits never override the rules on judgment words above.
- Readability serves accuracy. If a shorter sentence would drop a qualifier the facts need ("as of late October", "reported, not confirmed"), keep the qualifier.

OUTPUT
Return ONLY a JSON object with exactly these keys:
  "headline": at most 18 words; the governing thought, leading with what changed or saying plainly that little did.
  "so_what": 2-3 sentences for a smart reader who does not follow this country. It answers the unasked question. The first sentence states the governing thought. The rest climbs from the country to its region, its continent or hemisphere and the world, as far as the facts carry it.
  "unasked_question": one sentence ending in a question mark.
  "read": 90-150 words for a practitioner: at most three supports, what is new vs long-running, and what would change the picture.
  "watch": a list of 2-3 short, concrete things to look for next, drawn from the fact sheet."""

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


def _validate(obj):
    """A cleaned write-up or ValueError. Never half-published."""
    if not isinstance(obj, dict):
        raise ValueError('not an object')
    rec = {}
    for f in ('headline', 'so_what', 'read'):
        t = ' '.join(str(obj.get(f) or '').split())
        if not t:
            raise ValueError('%s empty' % f)
        rec[f] = t
    if len(rec['headline'].split()) > 30:
        raise ValueError('headline too long')
    q = ' '.join(str(obj.get('unasked_question') or '').split())[:240]
    if q:
        rec['unasked_question'] = q
    rec['watch'] = [' '.join(str(w).split()) for w in (obj.get('watch') or []) if str(w).strip()][:3]
    return _gv.fix_terms(rec)


# ════════════════════════════════════════════════════════════════════════
# FACT PACKER (generic: works on any tracker that follows the frame)
# ════════════════════════════════════════════════════════════════════════
LEVEL_WORDS = {0: 'quiet', 1: 'rhetorical signalling', 2: 'pressure building',
               3: 'standoff hardening', 4: 'armed incident', 5: 'active war footing',
               6: 'world-altering shock'}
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


def _sig_key(s):
    return '%s|%s|%s' % (s.get('category'), s.get('level'),
                         re.sub(r'[\d.,%]+', '#', _txt(s.get('short_text'), 90)))


def _fronts(payload):
    out = []
    for k, f in (payload.get('fronts') or {}).items():
        if not isinstance(f, dict):
            continue
        out.append({'front': f.get('name') or f.get('label') or k, 'level': f.get('level', 0),
                    'level_words': LEVEL_WORDS.get(f.get('level', 0), ''), 'standing': bool(f.get('standing')),
                    'outlets': f.get('outlets', 0),
                    'worst_report': _txt((f.get('worst') or {}).get('title'), 160) or None})
    return out


def pack(country, payload, mem, now):
    """(facts, new_memory). Memory decides what is new; a first run marks
    everything as long-running ("before") rather than inventing news."""
    first_run = not mem
    seen = dict(mem.get('signals') or {})
    states = dict(mem.get('states') or {})
    nowiso = now.isoformat()

    def is_new(first):
        if not first or first.startswith('before'):
            return False
        try:
            return (now - datetime.fromisoformat(first)).total_seconds() < NEW_HOURS * 3600
        except Exception:
            return False

    sigs = []
    for s in (payload.get('top_signals') or [])[:8]:
        k = _sig_key(s)
        if k not in seen:
            seen[k] = ('before ' + nowiso[:10]) if first_run else nowiso
        sigs.append({'level': s.get('level'), 'text': _txt(s.get('short_text'), 160),
                     'detail': _txt(s.get('long_text'), 300), 'kind': s.get('category'),
                     'is_new': is_new(seen[k])})

    reads = _reads(payload)
    for r in reads:
        prev = states.get(r['id'])
        if not prev or prev.get('state') != r['state']:
            states[r['id']] = {'state': r['state'],
                               'since': ('before ' + nowiso[:10]) if (first_run or not prev) else nowiso,
                               'was': (prev or {}).get('state')}
        st = states[r['id']]
        r['changed'] = is_new(st['since'])
        if r['changed'] and st.get('was'):
            r['changed_from'] = _plain(st['was'])

    lvl = payload.get('theatre_level', 0) or 0
    if not isinstance(lvl, int):          # Dec 19 2026: Yemen's theatre_level is a label string
        lvl = payload.get('theatre_escalation_level', 0) or 0
    hist = list(mem.get('levels') or [])
    level_change = None
    if hist and hist[-1][1] != lvl:
        level_change = 'L%s -> L%s' % (hist[-1][1], lvl)
    if not hist or hist[-1][1] != lvl:
        hist.append([nowiso, lvl])
    hist = hist[-20:]
    if not level_change:          # a change in the last 72h still counts as the level's news
        for i in range(len(hist) - 1, 0, -1):
            if hist[i][1] != hist[i - 1][1]:
                try:
                    if (now - datetime.fromisoformat(hist[i][0])).total_seconds() < NEW_HOURS * 3600:
                        level_change = 'L%s -> L%s' % (hist[i - 1][1], hist[i][1])
                except Exception:
                    pass
                break

    scanned = (payload.get('last_updated') or payload.get('scan_date') or payload.get('scanned_at')
               or payload.get('timestamp'))
    stale = False
    try:
        stale = (now - datetime.fromisoformat(str(scanned).replace('Z', '+00:00'))).total_seconds() > STALE_HOURS * 3600
    except Exception:
        stale = True

    rl = _red_lines(payload)
    vo = (payload.get('voice_of_lane') or {}).get('items') or []
    facts = {
        'country': payload.get('country_display') or payload.get('name') or DISPLAY_NAMES.get(country) or country,
        'level': lvl, 'level_words': LEVEL_WORDS.get(lvl, ''), 'level_change': level_change,
        'deciding_event': _deciding_event(payload, lvl),
        'page_question': _txt(payload.get('unasked_question'), 300) or PAGE_QUESTIONS.get(country),
        'tracker_summary': _summary(payload),
        'tracker_so_what': _so_what_lines(payload),
        'reads': reads,
        'fronts': _fronts(payload),
        'signals': sigs,
        'red_lines': [{'what': _txt(r.get('label') or r.get('name') or _plain(r.get('id')), 160),
                       'status': (r.get('status') or 'triggered').lower(),
                       'note': _txt(r.get('note') or r.get('why'), 200)} for r in rl[:5]],
        'ripples': [{'actor': _txt(x.get('name') or x.get('actor'), 60), 'country': _txt(x.get('country'), 200),
                     'region': _txt(x.get('region'), 200), 'continent': _txt(x.get('continent'), 200),
                     'world': _txt(x.get('globe'), 200)} for x in (payload.get('ripples_lit') or [])[:3]],
        'voice_of': [{'outlet': v.get('source'), 'said': _txt(v.get('title'), 140)} for v in vo[:3]],
        'l5_rule': _txt((payload.get('l5_gate') or {}).get('reason'), 240) or None,
        'tracker_scanned_at': scanned, 'tracker_stale': stale,
    }
    new_mem = {'signals': {k: v for k, v in seen.items() if k in {_sig_key(s) for s in (payload.get('top_signals') or [])[:8]}
                           or is_new(v)},
               'states': states, 'levels': hist}
    return facts, new_mem


def _red_lines(payload):
    """Triggered red lines, whatever shape: {'triggered': [...]} (Africa) or a list with statuses (WHA)."""
    rl = payload.get('red_lines')
    if rl is None:                        # Dec 19 2026: Yemen keeps them under interpretation
        rl = (payload.get('interpretation') or {}).get('red_lines')
    if isinstance(rl, dict):
        return rl.get('triggered') or []
    if isinstance(rl, list):
        live = ('breached', 'approaching', 'rumour', 'triggered', 'corroborated', 'single_source')
        return [r for r in rl if isinstance(r, dict) and str(r.get('status') or 'triggered').lower() in live]
    return []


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


def _event_key(event):
    """The event in its first sentence. A new headline on the same event is not a new event."""
    return re.split(r'(?<=[.!?]) ', event['what'])[0][:160]


def _deciding_event(payload, level):
    """The act that sets the level, as the tracker saved it: {'at': level, 'say', 'item'}. None when another
    level stands, so an old event never leads the page (Dec 28 2026)."""
    a = payload.get('level_act')
    if not isinstance(a, dict) or a.get('at') != level or level < 3 or not _txt(a.get('say')):
        return None
    i = a.get('item') if isinstance(a.get('item'), dict) else {}
    return {'what': _txt(a['say'], 700), 'report': _txt(i.get('title'), 200) or None, 'outlet': _txt(i.get('outlet') or i.get('source'), 60) or None}


def fingerprint(facts):
    core = {
        'v': PROMPT_VERSION,
        'l': [facts.get('level'), facts.get('level_change'), facts.get('tracker_stale')],
        'r': sorted('%s|%s|%s' % (r['id'], r['state'], r.get('changed')) for r in facts.get('reads') or []),
        'f': sorted('%s|%s' % (f['front'], f['level']) for f in facts.get('fronts') or []),
        's': sorted('%s|%s|%s' % (s['kind'], s['level'], re.sub(r'[\d.,%]+', '#', s['text'])[:70])
                    + ('|new' if s['is_new'] else '') for s in facts.get('signals') or []),
        'x': sorted('%s|%s' % (r['what'], r['status']) for r in facts.get('red_lines') or []),
    }
    if facts.get('deciding_event'):       # only then, so the other pages are not written again
        core['e'] = _event_key(facts['deciding_event'])
    blob = json.dumps(core, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()[:16]


# ════════════════════════════════════════════════════════════════════════
# THE CALL (Haiku by default; the GPI's own call stays on its own model)
# ════════════════════════════════════════════════════════════════════════
def _call(facts):
    import anthropic
    key = os.environ.get('ANTHROPIC_API_KEY')
    if not key:
        raise RuntimeError('ANTHROPIC_API_KEY not set')
    client = anthropic.Anthropic(api_key=key, timeout=_gv.VOICE_TIMEOUT_SEC, max_retries=1)
    kw = dict(model=COUNTRY_VOICE_MODEL, max_tokens=COUNTRY_MAX_TOKENS,
              system=[{'type': 'text', 'text': SYSTEM_PROMPT, 'cache_control': {'type': 'ephemeral'}}],
              messages=[{'role': 'user', 'content': json.dumps(facts, separators=(',', ':'),
                                                               ensure_ascii=False, default=str)}],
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
    view = _validate(json.loads(text))
    return view, usage


# ════════════════════════════════════════════════════════════════════════
# REFRESH
# ════════════════════════════════════════════════════════════════════════
def _today():
    return datetime.now(timezone.utc).strftime('%Y-%m-%d')


def _count(key):
    return int((_gv._rget(key) or {}).get('n', 0))


def _write(country, facts, allow_call, reason):
    fp = fingerprint(facts)
    latest = _gv._rget(LATEST_KEY % country) or {}
    if latest.get('fingerprint') == fp and latest.get('view'):
        return {'status': 'reused', 'fingerprint': fp}
    if not allow_call:
        return {'status': 'facts_changed_call_not_allowed', 'fingerprint': fp}
    if not os.environ.get('ANTHROPIC_API_KEY'):
        return {'status': 'disabled_no_key'}
    now = time.time()
    if reason != 'manual' and now - (latest.get('last_attempt_epoch') or 0) < COUNTRY_MIN_GAP:
        return {'status': 'min_gap'}
    day = _today()
    n_c, n_all = _count(CALLS_KEY % (country, day)), _count(CALLS_KEY % ('all', day))
    event = facts.get('deciding_event')
    key = _event_key(event) if event else ''
    fresh = bool(key) and key != latest.get('event')        # one more write for a new event; the total cap still holds
    if n_c >= COUNTRY_DAILY_CAP + (1 if fresh else 0):
        return {'status': 'daily_cap_reached', 'cap': COUNTRY_DAILY_CAP}
    if n_all >= COUNTRY_TOTAL_CAP:
        return {'status': 'total_cap_reached', 'cap': COUNTRY_TOTAL_CAP}
    try:                              # Dec 28 2026: one monthly budget for all writers
        import voice_budget
        if not voice_budget.allow('country', event=fresh):
            return {'status': 'month_budget_wait'}
    except ImportError:
        pass
    _gv._rset(CALLS_KEY % (country, day), {'n': n_c + 1}, 2 * 24 * 3600)
    _gv._rset(CALLS_KEY % ('all', day), {'n': n_all + 1}, 2 * 24 * 3600)
    latest['last_attempt_epoch'] = now
    _gv._rset(LATEST_KEY % country, latest, VOICE_TTL)
    try:
        t0 = time.time()
        call_facts = dict(facts)
        prev = latest.get('view') or {}
        if prev.get('headline'):
            call_facts['previous_read'] = {'headline': prev['headline'], 'written_at': latest.get('generated_at')}
        view, usage = _call(call_facts)
        rec = {'country': country, 'view': view, 'fingerprint': fp,
               'generated_at': datetime.now(timezone.utc).isoformat(),
               'tracker_scanned_at': facts.get('tracker_scanned_at'),
               'model': COUNTRY_VOICE_MODEL, 'voice_version': __version__, 'usage': usage,
               'seconds': round(time.time() - t0, 1), 'reason': reason,
               'last_attempt_epoch': now, 'calls_today': n_c + 1, 'event': key,
               'label': 'Plain-language read, AI-drafted from Asifah signals',
               'style_flags': _gv.style_flags({'country': view})}
        _gv._rset(LATEST_KEY % country, rec, VOICE_TTL)
        print('[Country voice] %s written via %s in %.0fs -- %s in / %s out, ~$%.4f (%d/%d today)'
              % (country, COUNTRY_VOICE_MODEL, rec['seconds'], usage['input_tokens'], usage['output_tokens'],
                 usage['est_cost_usd'], n_c + 1, COUNTRY_DAILY_CAP))
        return {'status': 'written', 'fingerprint': fp, 'usage': usage}
    except Exception as e:
        print('[Country voice] %s call failed (non-fatal, last write-up stays): %s' % (country, str(e)[:200]))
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
    out = {k: v for k, v in rec.items() if k not in ('last_attempt_epoch', 'fingerprint')}
    out['available'] = True
    return out


# ════════════════════════════════════════════════════════════════════════
# BACKGROUND LOOP + FLASK
# ════════════════════════════════════════════════════════════════════════
def _loop():
    time.sleep(LOOP_FIRST_DELAY)
    try:
        from instance_lock import my_turn
    except Exception:
        def my_turn(_job):
            return True
    while True:
        try:
            if my_turn('country_voice'):
                rep = refresh_all(allow_call=True, reason='organic')
                print('[Country voice] %s' % ', '.join('%s:%s' % (k, (v or {}).get('status'))
                                                       for k, v in rep.items()))
        except Exception as e:
            print('[Country voice] loop error: %s' % str(e)[:160])
        time.sleep(LOOP_INTERVAL_SEC)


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
