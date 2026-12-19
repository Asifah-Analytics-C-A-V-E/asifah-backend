"""
us_principal_watch.py -- Asifah Analytics, ME backend
v1.0.0  (Dec 5 2026)
v1.0.4  (Dec 5 2026) -- a US STATE's secretary of state ("she's not stepping
        away", Frederick News-Post) filed as Rubio; "Navy chief he fired"
        (pronoun agent) counted as a Hegseth exit.
v1.0.3  (Dec 5 2026) -- second live run: "Westhampton Beach trustee Rob Rubio
        steps down" filed as the Secretary (bare surname); "Naval officer fired
        BY Hegseth" counted as a Hegseth exit (passive agent); "calling for"
        missed by the pressure list; question headlines ("Resign to Rise?")
        and aggregator pages (NewsBreak, Facebook) counted as firm.
v1.0.2  (Dec 5 2026) -- first live run called three wrong "confirmed"s:
        * "Top Rubio aide resigns" filed as the SECRETARY leaving -> aide guard
          routes staff stories to the staff role;
        * "Hegseth fired her from the Navy" filed as Hegseth fired -> agent
          guard (principal as the one doing the firing is not a departure);
        * "Trump gives Hegseth vote of confidence" counted as a firing ->
          denial bucket (report + on-record denial = speculation, flagged);
        * "Congressmen call for Witkoff to be removed" -> pressure, not exit;
        * a prison-sentence story about a FORMER NSA -> historical, skipped;
        * Waltz UN -> press secretary is now a MOVE with to_role, not an exit.

WHY THIS EXISTS
---------------
Who is in the room matters most when a decision window is open. In the week of
5 Dec 2026 -- a possible return to strikes on Iran, Lebanon's state facing
Hizballah in the street -- the question of who holds the top US national-
security jobs, and whether that is changing, is part of the picture.

This module watches PUBLIC REPORTING of departures, firings and appointments at
the top of the US national-security apparatus. It never uses anything that has
not been reported publicly, and it never scores: it is CONTEXT, read by the
strike-window detector and shown beside it.

STATES PER ROLE
---------------
  confirmed     a departure or appointment reported by 2+ outlets
  reported      reported by one outlet
  speculation   only "could", "considering", "expected to" coverage
  (absent)      nothing this week -- quiet, not proof of stability

SO WHAT
-------
A change at the top during an open decision window changes who frames the
options; a departure of the official who owns a file (a negotiation, a
framework) changes its continuity. Churn is a signal about process, not about
intent.

ENDPOINTS
  GET /api/us-principal-watch              (cached 6h)
  GET /api/us-principal-watch?refresh=true (re-reads public RSS; no Claude calls)

Redis: us:principal_watch:latest (6h). Costs: a handful of free Google News RSS
reads per refresh, one Redis SET.

Convergence, not prediction.
COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import json
import re
import threading
import time
from datetime import datetime, timezone
from urllib.parse import quote_plus

import requests

try:
    import feedparser
    FEEDPARSER_AVAILABLE = True
except ImportError:
    FEEDPARSER_AVAILABLE = False

VERSION = '1.0.4'
UPSTASH_REDIS_URL = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
CACHE_KEY = 'us:principal_watch:latest'
CACHE_TTL = 6 * 3600
REFRESH_SECONDS = 6 * 3600
INITIAL_DELAY = 240

# Roles watched. Names are aliases AS OF the date given -- titles carry the
# weight, so the watch keeps working when a name changes.
ROLES_AS_OF = '2026-12-05'
ROLES = [
    {'id': 'secstate', 'label': 'Secretary of State',
     'match': ['marco rubio', 'secretary rubio', 'sec. rubio', 'rubio as secretary', 'u.s. secretary of state',
               'us secretary of state', "america's top diplomat", 'top us diplomat', 'top u.s. diplomat'],
     'why': 'Owns the diplomatic track with Iran and the Lebanon framework.'},
    {'id': 'secdef', 'label': 'Secretary of Defense / War',
     'match': ['secretary of defense', 'secretary of war', 'defense secretary', 'war secretary',
               'pentagon chief', 'hegseth'],
     'why': 'Frames and executes the military options.'},
    {'id': 'nsa', 'label': 'National Security Adviser',
     'match': ['national security adviser', 'national security advisor'],
     'why': 'Runs the process by which strike options reach the President.'},
    {'id': 'wh_cos', 'label': 'White House Chief of Staff',
     'match': ['white house chief of staff'],
     'why': 'Controls access to the President.'},
    {'id': 'cjcs', 'label': 'Chairman of the Joint Chiefs',
     'match': ['chairman of the joint chiefs', 'joint chiefs chairman'],
     'why': "The President's principal military adviser."},
    {'id': 'centcom', 'label': 'CENTCOM Commander',
     'match': ['centcom commander', 'central command commander', 'head of centcom', 'centcom chief'],
     'why': 'Commands US forces in the Gulf and the Levant.'},
    {'id': 'dni_cia', 'label': 'DNI / CIA Director',
     'match': ['director of national intelligence', 'cia director', 'gabbard', 'ratcliffe'],
     'why': 'Owns the intelligence picture behind any decision.'},
    {'id': 'state_seventh_floor', 'label': 'State Department senior staff (Counselor, Chief of Staff, Spokesperson)',
     'match': ['state department counselor', 'counselor to the secretary', 'counselor of the state department',
               'state department chief of staff', 'state department spokesperson',
               'state department spokesman', 'state department spokeswoman',
               'rubio aide', 'aide to rubio', "rubio's chief of staff", 'holler'],
     'why': "The Secretary's inner circle; departures often precede or follow wider change."},
    {'id': 'envoys', 'label': 'Special envoys (Middle East, Lebanon, Syria, Iran)',
     'match': ['witkoff', 'special envoy', 'barrack', 'boulos', 'ortagus'],
     'why': 'Carry the live negotiating channels.'},
    {'id': 'un_amb', 'label': 'Ambassador to the UN',
     'match': ['ambassador to the united nations', 'un ambassador', 'waltz'],
     'why': 'The Security Council voice on Iran and Lebanon.'},
]

DEPARTURE = ['resigns', 'resigned', 'resignation', 'steps down', 'stepped down', 'stepping down',
             'fired', 'ousted', 'out as', 'leaves post', 'to leave', 'departure', 'departs', 'quits', 'quit',
             'removed', 'dismissed', 'sacked', ' fire ', 'firing', ' oust', 'replace ']
APPOINTMENT = ['named', 'nominated', 'nominates', 'tapped', 'appointed', 'appoints', 'returns as', 'return as',
               'to replace', 'replaces', 'replaced by', 'successor', 'acting secretary', 'sworn in']
SPECULATION = ['could', 'considering', 'considers', 'weighs', 'weighing', 'expected to', 'may ', 'might',
               'on thin ice', 'rumor', 'rumour', 'reportedly considering', 'frustration with', 'speculation',
               'mulls', 'would be', 'shortlist']

QUERIES = [
    '"Secretary of State" resigns OR resignation OR fired OR "steps down"',
    'Rubio resign OR resignation OR "steps down"',
    'Hegseth fired OR resigns OR ousted OR replaced',
    '"national security adviser" named OR resigns OR fired OR replaced',
    '"State Department" counselor OR spokesperson OR "chief of staff" resigns OR named OR "steps down"',
    'CENTCOM commander replaced OR named OR fired',
    'Waltz spokesperson OR "United Nations" ambassador named OR returns',
    '"special envoy" resigns OR replaced OR named Witkoff OR Barrack OR Boulos OR Ortagus',
]

# v1.0.1 (Dec 5 2026): direct feeds. Axios broke the Dec 2026 State departures
# first; the President announces appointments on Truth Social (the same RSS the
# Iran and Israel trackers already read). X/Twitter is not scraped (cost).
DIRECT_FEEDS = [
    ('https://api.axios.com/feed/', 'Axios'),
    ('https://truthsocial.com/@realDonaldTrump.rss', 'Truth Social (@realDonaldTrump)'),
]
# A principal's own post is on the record: one is enough to call it confirmed.
ON_RECORD_SOURCES = ('truth social',)

_lock = threading.Lock()
_running = False


def _redis_get(key):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        r = requests.get('%s/get/%s' % (UPSTASH_REDIS_URL, key),
                         headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN}, timeout=6)
        raw = r.json().get('result') if r.status_code == 200 else None
        return json.loads(raw) if raw else None
    except Exception:
        return None


def _redis_set(key, value, ttl=CACHE_TTL):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return False
    try:
        r = requests.post(UPSTASH_REDIS_URL, headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN},
                          json=['SET', key, json.dumps(value, default=str), 'EX', str(int(ttl))], timeout=6)
        return r.status_code == 200
    except Exception:
        return False


def _fetch():
    if not FEEDPARSER_AVAILABLE:
        return []
    out, seen = [], set()
    for q in QUERIES:
        url = ('https://news.google.com/rss/search?q=%s+when:7d&hl=en-US&gl=US&ceid=US:en' % quote_plus(q))
        try:
            feed = feedparser.parse(url)
            for e in feed.entries[:25]:
                title = e.get('title', '')
                src = ''
                if ' - ' in title:
                    title, src = title.rsplit(' - ', 1)
                link = e.get('link', '')
                if link in seen:
                    continue
                seen.add(link)
                out.append({'title': title.strip(), 'source': (src or 'Google News').strip(),
                            'url': link, 'published': e.get('published', '')})
        except Exception as ex:
            print('[Principal Watch] RSS error: %s' % str(ex)[:100])
        time.sleep(0.4)
    for url, name in DIRECT_FEEDS:
        try:
            feed = feedparser.parse(url)
            for e in feed.entries[:40]:
                link = e.get('link', '')
                if link in seen:
                    continue
                seen.add(link)
                summary = e.get('summary', '') or e.get('description', '')
                import re as _re
                summary = _re.sub(r'<[^>]+>', ' ', summary)
                out.append({'title': (e.get('title') or summary[:200]).strip(), 'summary': summary[:600],
                            'source': name, 'url': link, 'published': e.get('published', '')})
        except Exception as ex:
            print('[Principal Watch] feed %s error: %s' % (name, str(ex)[:100]))
    return out


# ── v1.0.2 classifier guards ─────────────────────────────────────────────
AIDE_WORDS = [' aide', ' aides', "'s chief of staff", ' deputy ', ' top adviser', ' top advisor',
              ' adviser to', ' advisor to', ' senior official', ' staffer']
# Principal -> the staff role a story about their aide belongs to.
STAFF_ROLE_FOR = {'secstate': 'state_seventh_floor'}
AGENT_VERBS = r'(?:fired|fires|ousted|ousts|removed|removes|dismissed|dismisses|sacked|sacks|replaced|replaces|purged|purges)'
AGENT_STOP = r'(?:by|as|amid|after|over|in|on|following|from|for|at|and|or|today|yesterday)'
DENIAL = ['vote of confidence', 'denies', 'denied', 'dismisses report', 'rebuk', 'not going anywhere',
          'full confidence', 'fake news', 'no plans to', 'is not leaving', 'isn\'t leaving', 'stands by']
PRESSURE = ['call for', 'calls for', 'called for', 'calling for', 'calls to remove', 'urged to', 'urge', 'urges', 'demand', 'demands', 'petition',
            'should resign', 'should be fired', 'must go']
HISTORICAL = ['former ', 'prison', 'sentence', 'sentenced', 'memoir', 'last year', 'first term',
              'years ago', 'in 2025', 'in 2024', 'anniversary', 'ex-']
NEW_TITLES = [('white house press secretary', 'White House press secretary'),
              ('press secretary', 'White House press secretary'),
              ('chief of staff', 'chief of staff'), ('national security adviser', 'National Security Adviser'),
              ('secretary of state', 'Secretary of State'), ('spokesperson', 'spokesperson')]
WAVE = ['latest senior official', 'latest official to', 'exodus', 'string of departures', 'wave of departures',
        'latest to leave', 'latest departure']


# Aggregators / social reposts: never count as a firm outlet.
LOW_QUALITY_SOURCES = ('newsbreak', 'facebook', 'instagram', 'tiktok', 'reddit', 'msn')


def _agent_of_firing(t, terms):
    """True when the principal is the one DOING the firing ("Hegseth fired her",
    "officer fired by Hegseth")."""
    if re.search(r'\b(?:he|she|who)\s+%s\b' % AGENT_VERBS, t):
        return True
    for m in terms:
        if re.search(r'%s\s+by\s+(?:defense secretary |secretary |pete |marco )?%s' % (AGENT_VERBS, re.escape(m.strip())), t):
            return True
        if re.search(r'\b%s\s+%s\s+(?!%s\b)[a-z0-9]' % (re.escape(m.strip()), AGENT_VERBS, AGENT_STOP), t):
            return True
    return False


def _to_role(t, own_terms):
    for k, label in NEW_TITLES:
        if k in t and not any(k in o or o in k for o in own_terms):
            return label
    return None


def classify(articles):
    """Pure function (testable): group articles into role -> state."""
    roles = {}
    role_by_id = {r['id']: r for r in ROLES}
    for a in articles:
        t = ' %s %s ' % ((a.get('title') or '').lower(), (a.get('summary') or '').lower())
        kind = ('departure' if any(w in t for w in DEPARTURE)
                else 'appointment' if any(w in t for w in APPOINTMENT) else None)
        if not kind:
            continue
        if any(w in t for w in HISTORICAL):
            continue
        denial = any(w in t for w in DENIAL)
        pressure = any(w in t for w in PRESSURE)
        title_q = '?' in (a.get('title') or '')
        low_q = (a.get('source') or '').strip().lower().startswith(LOW_QUALITY_SOURCES)
        spec = denial or pressure or title_q or low_q or any(w in t for w in SPECULATION)
        for role in ROLES:
            if not any(m in t for m in role['match']):
                continue
            if _agent_of_firing(t, role['match']):
                break                       # the principal fired someone else
            target = role
            if any(w in t for w in AIDE_WORDS) and role['id'] in STAFF_ROLE_FOR:
                target = role_by_id[STAFF_ROLE_FOR[role['id']]]
            elif any(w in t for w in AIDE_WORDS) and role['id'] != 'state_seventh_floor':
                break                       # an aide's exit, not the principal's
            k = kind
            to_role = _to_role(t, target['match'])
            if kind == 'appointment' and to_role:
                k = 'move'
            R = roles.setdefault(target['id'], {'role': target['label'], 'why': target['why'],
                                                'firm_outlets': set(), 'spec_outlets': set(),
                                                'kinds': set(), 'examples': [], 'denied': False,
                                                'pressure': False, 'to_role': None, 'wave': False})
            (R['spec_outlets'] if spec else R['firm_outlets']).add(a.get('source', '?').lower())
            R['kinds'].add(k)
            R['denied'] = R['denied'] or denial
            R['pressure'] = R['pressure'] or pressure
            R['wave'] = R['wave'] or any(w in t for w in WAVE)
            if k == 'move' and to_role:
                R['to_role'] = to_role
            if len(R['examples']) < 3:
                R['examples'].append({'title': a.get('title', '')[:160], 'source': a.get('source', ''),
                                      'url': a.get('url', ''), 'speculative': spec,
                                      'denial': denial, 'pressure': pressure})
            break
    changes = []
    for rid, R in roles.items():
        firm = len(R['firm_outlets'])
        on_record = any(o.startswith(ON_RECORD_SOURCES) for o in R['firm_outlets'])
        state = ('confirmed' if (firm >= 2 or on_record) else 'reported' if firm == 1 else 'speculation')
        kind = ('move' if 'move' in R['kinds'] else 'departure' if 'departure' in R['kinds'] else 'appointment')
        c = {'role_id': rid, 'role': R['role'], 'state': state, 'kind': kind,
             'outlets': firm + len(R['spec_outlets']), 'firm_outlets': firm,
             'why_it_matters': R['why'], 'examples': R['examples']}
        if R['to_role']:
            c['to_role'] = R['to_role']
        if R['denied'] and state != 'confirmed':
            c['qualifier'] = 'reported, then denied on the record'
        elif R['pressure'] and state != 'confirmed':
            c['qualifier'] = 'public pressure to remove, no exit reported'
        if R['wave']:
            c['wave'] = True
        changes.append(c)
    order = {'confirmed': 0, 'reported': 1, 'speculation': 2}
    changes.sort(key=lambda c: (order[c['state']], -c['outlets']))
    return changes


def build(force=False):
    global _running
    if not force:
        c = _redis_get(CACHE_KEY)
        if c:
            c['cached'] = True
            return c
    with _lock:
        if _running:
            return _redis_get(CACHE_KEY) or {'status': 'refreshing'}
        _running = True
    try:
        arts = _fetch()
        changes = classify(arts)
        firm = [c for c in changes if c['state'] in ('confirmed', 'reported')]
        if firm:
            headline = '%d reported change(s) at the top: %s' % (
                len(firm), '; '.join('%s (%s%s, %s)' % (c['role'], c['kind'],
                    (' to ' + c['to_role']) if c.get('to_role') else '', c['state']) for c in firm[:4]))
        elif changes:
            headline = 'No confirmed changes; speculation about: %s' % ', '.join(c['role'] for c in changes[:4])
        else:
            headline = 'No reported changes at the top this week (quiet, not proof of stability).'
        out = {'version': VERSION, 'checked_at': datetime.now(timezone.utc).isoformat(),
               'roles_as_of': ROLES_AS_OF, 'articles_read': len(arts), 'changes': changes,
               'headline': headline, 'scored': False,
               'note': ('Public reporting only. Never scored. A change at the top during an open decision '
                        'window changes who frames the options; churn is a signal about process, not intent.')}
        _redis_set(CACHE_KEY, out)
        return out
    finally:
        with _lock:
            _running = False


def get_cached_principal_watch():
    return _redis_get(CACHE_KEY)


def _loop():
    time.sleep(INITIAL_DELAY)
    # Dec 19 2026 -- one instance runs this (instance_lock leader); the other
    # Render instance serves the page from the same Redis cache.
    try:
        from instance_lock import my_turn as _my_turn
    except ImportError:
        _my_turn = lambda job: True   # no lock module: run (fail-open)
    while True:
        if not _my_turn('us_principal_watch_refresh'):
            continue
        try:
            build(force=True)
        except Exception as e:
            print('[Principal Watch] error: %s' % str(e)[:120])
        time.sleep(REFRESH_SECONDS)


def register_principal_watch_endpoints(app, start_background=True):
    from flask import jsonify, request

    @app.route('/api/us-principal-watch', methods=['GET'])
    def api_us_principal_watch():
        force = request.args.get('refresh', '').lower() in ('true', '1', 'yes')
        return jsonify(build(force=force))

    if start_background:
        threading.Thread(target=_loop, daemon=True, name='PrincipalWatch').start()
    print('[Principal Watch] /api/us-principal-watch registered')
