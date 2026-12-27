"""
Asifah Analytics -- ME Actor Matrix v3.3.0 (first written as v3.0.0)
November 1, 2026

Replaces the v2 "multi-actor threat matrix" (/api/threat-matrix/<target>), which
was a seventh keyword scanner speaking in "strike probability %". v3 is a
READER: it scans nothing. Every cell is a directed pair (actor -> target) whose
level comes from the rhetoric trackers that already run, corroborate and gate
their own reads.

HOW A CELL IS READ
  1. Trackers are read through me_regional_bluf._read_all_trackers() -- the same
     reader the regional BLUF uses (live -> fallback key -> last-known-good), so
     the matrix and the BLUF can never disagree about what a tracker said.
  2. Each pair names its SOURCES: (tracker, match tokens, exclude tokens). A
     tracker vector matches when one of its name tokens is a match token and
     none is an exclude token (e.g. Israel's tracker: 'outbound' vectors feed
     Israel -> X, 'inbound' vectors feed X -> Israel).
  3. Cell level = highest matched vector level, CAPPED at that tracker's own
     theatre level. The theatre level is the gated, corroborated figure (L5
     reservation contract, 2+ source rule); a vector may not out-shout its own
     tracker.
  4. No tracker -> 'unread'. Tracker present but no vector matched -> 'not
     sensed'. Neither is ever shown as L0.

v3.1.0 (Nov 1 2026, after the first live /debug):
  - The Israel and Lebanon trackers expose no directional vectors (Israel: only
    government_formation / gaza_framework_gates; Lebanon: framework_gates), so every
    Israel pair read 'not sensed'. The Israel CARD (/api/israel-threat, the 6x6
    incoming/outgoing panel Rachel keeps) already carries those directions as
    keyword %. v3.1 reads it as a second source type: ('card:israel', 'path').
    Card % -> level: <10 L0, <25 L1, <45 L2, <65 L3, else L4. Capped at L4 -- a
    keyword count never asserts L5 (L5 assertion rule).
  - Gulf trackers' real names wired in: Saudi kinetic_inbound, UAE kinetic_inbound,
    Qatar gas_infrastructure -> Iran -> Gulf; Qatar base_posture -> Iran -> US forces.
  - New pairs: Iran -> Iraq (Iraq tracker iran_iraq), Israel -> Gaza, Hamas -> Israel.
  - Known tracker-side gap: the Iran tracker scores israel_iran and us_iran at 0
    while its theatre reads L5 -- tracker tuning, not matrix. (Fixed in Iran
    tracker v1.9.0: those buckets now carry inbound pressure.)

v3.2.0 (Nov 1 2026): Yemen tracker v2.2.0 emits corroborated, target-split vectors
  (maritime, strike_israel/saudi/uae/us, inbound_israel/us/saudi). Wired with
  all-token matches ('strike+israel'). Saudi 'kinetic_inbound' REMOVED from
  Iran -> Gulf: the live Yemen read attributes this autumn's strikes on Saudi
  Arabia to the Houthis (strike_saudi L5, 8 outlets). New pairs: Houthis -> US
  forces, Houthis -> UAE, US -> Houthis, Saudi-led coalition -> Houthis.

v3.3.0 (Dec 23 2026): 11 of 23 pairs read "not sensed" after the shared level
  gate shipped. level_gate.py adds result['level_gate'] and ['level_explainer']
  to every tracker; both carry a 'level', so the shared vector extractor took
  them for the only two "vectors" of Iran, Iraq, Lebanon, Syria, Libya, Oman and
  Israel -- and stopped there, never reaching the actors. Fixes:
  - META_KEYS (level_gate, level_explainer, scan_cadence, framework_gates,
    gaza_framework_gates, government_formation, two_outlet_rule, internal_layers,
    banner_gate, feed_health) are removed before any vector read.
  - Explicit source kinds, like the Africa matrix:
      ('actor',   tracker, id)  payload['actors'][id]['escalation_level']
      ('vector',  tracker, id)  payload['vector_levels'][id], else the flat
                                '<id>_level' integer (ground_ops_level ...)
      ('summary', tracker, id)  payload['actor_summaries'][id]['level'] (low..surge
                                -> 0-4); validation.status 'unvalidated' skipped
      ('front',   tracker, id)  payload['fronts'][id]['level']
    Same cap: never above the tracker's own gated theatre level. Israel's cap is
    its overall gated level (the BLUF's Israel 'threat' is the inbound dashboard).
  - The 11 pairs now read named actors and vectors the trackers really publish:
      israel>lebanon    lebanon actor israel_lebanon, lebanon vector ground_ops, card
      hizballah>israel  lebanon actor hezbollah_military, israel actor hezbollah_threat, card
      israel>iran       iran actor israel_iran (carries inbound_pressure), card
      iran>israel       israel actor iran_threat, card
      us>iran           iran actor us_iran (carries inbound_pressure)
      iran>iraq         iraq actor iran_iraq
      militias>us       iraq actor kataib, iraq vector us_base
      israel>syria      syria actor israel, syria vector israeli_strike, card
      turkey>syria      syria actor turkey
      israel>gaza       Israel card only (no tracker reads Israel-on-Gaza)
      hamas>israel      israel actor hamas_gaza, card
    iran>us_forces swaps its loose Iraq token match ('us' also hit the US
    CENTCOM actor, the wrong direction) for iraq vectors iran_strike and us_base.
    Yemen, Gulf and Egypt pairs are unchanged.
  - Israel card: the twice-daily background refresh (app.py) stored threat:israel
    WITHOUT incoming_threats / outgoing_operations, overwriting the route's read,
    so every card path read null. app.py now builds the panels in one helper used
    by both. A card stored without its panel now counts as 'unread', not 'not sensed'.

The vector names differ tracker to tracker. /api/threat-matrix-v3/debug lists
every tracker's vectors and which pair each one fed, so the token lists can be
tuned from what the trackers actually emit instead of from guesses.

ENDPOINTS
  /api/threat-matrix-v3               all pairs + headline + So What lines
  /api/threat-matrix-v3?actor=iran    pairs where iran is actor or target (for a country card)
  /api/threat-matrix-v3/debug         tracker vectors -> pair matching

Cost: Redis reads only (~12 trackers), cached 15 min. No external fetch, ever.
"""

import json
import re
import time
from datetime import datetime, timezone

MATRIX_VERSION = '3.4.0'
CACHE_KEY = 'threat_matrix_v3:latest'
PREV_KEY = 'threat_matrix_v3:previous_levels'
CACHE_SEC = 15 * 60

# Platform ladder words (severity_canon). Colours are the page's job (window.AsifahLadder).
LADDER = {0: 'Monitoring', 1: 'Rhetoric', 2: 'Warning', 3: 'Confrontation',
          4: 'Coercion', 5: 'Active Conflict', 6: 'Red Line Breached'}

# ----------------------------------------------------------------------------
# PAIRS -- the Nov 2026 board. 'keys' are the country/actor ids a card filter
# (?actor=) matches on. 'sources' = [(tracker, match_tokens, exclude_tokens)].
# ----------------------------------------------------------------------------
def _P(pid, actor, a_flag, target, t_flag, keys, sources, note=''):
    return {'id': pid, 'actor': actor, 'actor_flag': a_flag, 'target': target,
            'target_flag': t_flag, 'keys': keys, 'sources': sources, 'note': note}


ISR, LEB, IRN, USA, YEM, SYR, IRQ, SAU, EGY, TUR, GULF, SEA, KWT = (
    '🇮🇱', '🇱🇧', '🇮🇷', '🇺🇸', '🇾🇪', '🇸🇾', '🇮🇶', '🇸🇦', '🇪🇬', '🇹🇷', '🌐', '🚢', '🇰🇼')

PAIRS = [
    _P('israel>lebanon', 'Israel', ISR, 'Lebanon / Hizballah', LEB, ['israel', 'lebanon', 'hezbollah'],
       [('actor', 'lebanon', 'israel_lebanon'), ('vector', 'lebanon', 'ground_ops'),
        ('card:israel', 'outgoing_operations.vs_lebanon', None)],
       note='Lebanon tracker: Israel\'s statements and strikes on Lebanon, plus its IDF ground-operations ladder.'),
    _P('hizballah>israel', 'Hizballah', LEB, 'Israel', ISR, ['israel', 'lebanon', 'hezbollah'],
       [('actor', 'lebanon', 'hezbollah_military'), ('actor', 'israel', 'hezbollah_threat'),
        ('card:israel', 'incoming_threats.hezbollah', None)],
       note='Hizballah\'s military wing (Lebanon tracker) and the northern threat as Israel\'s tracker reads it. '
            'The political wing is left out: it also carries Lebanese domestic politics and street protests.'),
    _P('israel>iran', 'Israel', ISR, 'Iran', IRN, ['israel', 'iran'],
       [('actor', 'iran', 'israel_iran'),
        ('card:israel', 'outgoing_operations.vs_iran', None)]),
    _P('iran>israel', 'Iran', IRN, 'Israel', ISR, ['israel', 'iran'],
       [('actor', 'israel', 'iran_threat'),
        ('card:israel', 'incoming_threats.iran_direct', None)]),
    _P('us>iran', 'United States', USA, 'Iran', IRN, ['iran'],
       [('actor', 'iran', 'us_iran')]),
    _P('iran>us_forces', 'Iran & partners', IRN, 'US forces / Gulf bases', USA, ['iran', 'iraq'],
       [('iran', ['hormuz', 'bases', 'proxy', 'proxies'], []),
        ('vector', 'iraq', 'iran_strike'), ('vector', 'iraq', 'us_base'),
        ('qatar', ['base'], [])]),
    _P('iran>gulf', 'Iran', IRN, 'Gulf states', GULF, ['iran', 'saudi_arabia', 'uae', 'qatar', 'oman', 'bahrain', 'kuwait'],
       [('saudi_arabia', ['iran', 'iranian'], []), ('uae', ['iran', 'iranian', 'kinetic'], []),
        ('qatar', ['iran', 'iranian', 'gas'], []), ('oman', ['iran', 'iranian', 'hormuz'], [])],
       note='UAE "kinetic inbound" is read as Iran-led; Saudi inbound strikes are attributed to the Houthis by the Yemen tracker.'),
    # Dec 27 2026: Kuwait has a tracker (rhetoric_tracker_kuwait.py), so its own reads feed two pairs.
    _P('iran>kuwait', 'Iran & partners', IRN, 'Kuwait', KWT, ['iran', 'kuwait'],
       [('actor', 'kuwait', 'iran')],
       note='Iran\'s own attacks and threats, and those of the armed groups in Iraq that it backs.'),
    _P('militias>kuwait', 'Iraqi armed factions', IRQ, 'Kuwait / US bases there', KWT, ['iraq', 'kuwait'],
       [('actor', 'kuwait', 'militias')]),
    _P('houthis>shipping', 'Houthis', YEM, 'Red Sea shipping / Suez', SEA, ['yemen', 'houthis', 'egypt'],
       [('yemen', ['maritime', 'shipping', 'mandeb'], []),
        ('egypt', ['suez'], [])]),
    _P('houthis>israel', 'Houthis', YEM, 'Israel', ISR, ['yemen', 'houthis', 'israel'],
       [('yemen', ['strike+israel'], []),
        ('israel', ['yemen', 'houthi', 'houthis'], ['outbound']),
        ('card:israel', 'incoming_threats.houthis', None)]),
    _P('israel>houthis', 'Israel', ISR, 'Houthis', YEM, ['yemen', 'houthis', 'israel'],
       [('israel', ['yemen', 'houthi', 'houthis'], ['inbound']),
        ('yemen', ['inbound+israel'], []),
        ('card:israel', 'outgoing_operations.vs_houthis', None)]),
    _P('us>houthis', 'United States', USA, 'Houthis', YEM, ['yemen', 'houthis'],
       [('yemen', ['inbound+us'], [])]),
    _P('coalition>houthis', 'Saudi-led coalition', SAU, 'Houthis', YEM, ['yemen', 'houthis', 'saudi_arabia'],
       [('yemen', ['inbound+saudi'], [])]),
    _P('houthis>us_forces', 'Houthis', YEM, 'US forces / ships', USA, ['yemen', 'houthis'],
       [('yemen', ['strike+us'], [])]),
    _P('houthis>uae', 'Houthis', YEM, 'UAE', '🇦🇪', ['yemen', 'houthis', 'uae'],
       [('yemen', ['strike+uae'], [])]),
    _P('houthis>saudi', 'Houthis', YEM, 'Saudi Arabia', SAU, ['yemen', 'houthis', 'saudi_arabia'],
       [('saudi_arabia', ['houthi', 'houthis', 'yemen'], []),
        ('yemen', ['strike+saudi'], [])]),
    _P('israel>syria', 'Israel', ISR, 'Syria', SYR, ['israel', 'syria'],
       [('actor', 'syria', 'israel'), ('vector', 'syria', 'israeli_strike'),
        ('card:israel', 'outgoing_operations.vs_syria', None)]),
    _P('israel>gaza', 'Israel', ISR, 'Gaza', '🇵🇸', ['israel'],
       [('card:israel', 'outgoing_operations.vs_gaza', None)],
       note='Read from the Israel card only: no tracker carries an Israel-on-Gaza read of its own.'),
    _P('hamas>israel', 'Hamas', '🇵🇸', 'Israel', ISR, ['israel'],
       [('actor', 'israel', 'hamas_gaza'), ('card:israel', 'incoming_threats.hamas', None)]),
    _P('iran>iraq', 'Iran', IRN, 'Iraq (influence & proxies)', IRQ, ['iran', 'iraq'],
       [('actor', 'iraq', 'iran_iraq')]),
    _P('turkey>syria', 'Türkiye', TUR, 'Syria (north / SDF)', SYR, ['syria'],
       [('actor', 'syria', 'turkey')],
       note='Türkiye\'s own tracker lives on the Europe backend; this cell reads the Syria tracker only.'),
    _P('militias>us', 'Iraqi armed factions', IRQ, 'US forces in Iraq / Syria', USA, ['iraq'],
       [('actor', 'iraq', 'kataib'), ('vector', 'iraq', 'us_base')]),
    _P('sudan>egypt', 'Sudan war', '🇸🇩', 'Egypt (southern flank)', EGY, ['egypt'],
       [('egypt', ['southern'], [])]),
    _P('gaza>egypt', 'Gaza / Israel border', ISR, 'Egypt (eastern flank)', EGY, ['egypt', 'israel'],
       [('egypt', ['eastern'], [])]),
]

CARD_ALIASES = {'hezbollah': 'lebanon', 'houthis': 'yemen', 'saudi': 'saudi_arabia'}


def _now():
    return datetime.now(timezone.utc)


def _tokens(name):
    return set(t for t in re.split(r'[^a-z0-9]+', str(name).lower()) if t)


def _match(vector_name, match, exclude):
    """Any match item hits. An item written 'a+b' needs ALL of its tokens (v3.2:
    'strike+israel' must not fire on 'inbound_israel')."""
    tk = _tokens(vector_name)
    if tk & set(exclude or []):
        return False
    for m in match:
        parts = m.split('+')
        if all(p in tk for p in parts):
            return True
    return False


# ----------------------------------------------------------------------------
# TRACKER READ (shared with the regional BLUF)
# ----------------------------------------------------------------------------
def _bluf():
    import me_regional_bluf as b
    return b


# v3.3.0: blocks a tracker publishes ABOUT its reading (the level gate, its plain-
# English explainer, scan cadence, framework / formation trackers, the two-outlet
# audit). They carry a 'level' or 'state' field, so the shared vector extractor
# took them for vectors -- and because it stops at the first shape that yields
# anything, it then never reached the actors. Never vectors, never pair sources.
META_KEYS = {
    'level_explainer', 'level_gate', 'scan_cadence', 'framework_gates', 'gaza_framework_gates',
    'government_formation', 'two_outlet_rule', 'internal_layers', 'banner_gate', 'feed_health',
}

# Tracker volume words -> platform bands (the actor_summaries convention; same map
# as the Africa matrix).
WORD_LEVEL = {'low': 0, 'normal': 1, 'elevated': 2, 'high': 3, 'surge': 4}

# Explicit source kinds (v3.3.0). Anything else in a pair's sources is the older
# (tracker, match_tokens, exclude_tokens) token match, or a ('card:<name>', path).
SOURCE_KINDS = {'actor': 'actors', 'vector': 'vector_ids', 'summary': 'summaries', 'front': 'fronts'}

# Trackers whose BLUF 'threat' is one dashboard, not the theatre. The Israel BLUF
# reads inbound_max_level; outbound pairs must be capped by the gated overall level.
THEATRE_LEVEL_OVERRIDE = {'israel': ('theatre_escalation_level', 'theatre_level')}

# Whole-country numbers that are never a vector (for the flat '<name>_level' read).
_NOT_VECTOR_LEVELS = {
    'theatre', 'theatre_escalation', 'theatre_level', 'inbound_max', 'outbound_max', 'alert',
    'max', 'composite', 'platform', 'overall', 'threat', 'influence', 'regime_signals_max',
    'theatre_level_raw', 'inbound_max_level_raw',
}


def _int(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return max(0, min(6, int(v)))
    return None


def _unvalidated(rec):
    val = rec.get('validation') if isinstance(rec, dict) else None
    return isinstance(val, dict) and val.get('status') == 'unvalidated'


def normalise(raw, bluf_threat=0, theatre=None):
    """One tracker payload -> the blocks a pair can read. Never raises on odd shapes."""
    raw = raw if isinstance(raw, dict) else {}
    # Actors: payload['actors'][id]['escalation_level'] (ME trackers' per-actor read).
    actors = {}
    for aid, rec in (raw.get('actors') or {}).items() if isinstance(raw.get('actors'), dict) else ():
        if not isinstance(rec, dict) or _unvalidated(rec):
            continue
        lv = None
        for f in ('escalation_level', 'max_escalation_level', 'max_level', 'level'):
            lv = _int(rec.get(f))
            if lv is not None:
                break
        if lv is None:
            lv = WORD_LEVEL.get(str(rec.get('level') or '').strip().lower())
        if lv is not None:
            actors[aid] = lv
    # Named vectors: vector_levels[name], else the flat '<name>_level' integers most
    # ME trackers publish (ground_ops_level, israeli_strike_level, us_base_level ...).
    vector_ids = {}
    vl = raw.get('vector_levels')
    if isinstance(vl, dict):
        for k, v in vl.items():
            lv = _int(v)
            if lv is not None and k not in META_KEYS:
                vector_ids[k] = lv
    for k, v in raw.items():
        if not k.endswith('_level') or k in META_KEYS:
            continue
        name = k[:-len('_level')]
        if name in _NOT_VECTOR_LEVELS or k in _NOT_VECTOR_LEVELS or name in vector_ids:
            continue
        lv = _int(v)
        if lv is not None:
            vector_ids[name] = lv
    summaries = {}
    sm = raw.get('actor_summaries')
    if isinstance(sm, dict):
        for aid, rec in sm.items():
            if not isinstance(rec, dict) or _unvalidated(rec):
                continue
            lv = WORD_LEVEL.get(str(rec.get('level') or '').strip().lower())
            if lv is None:
                lv = _int(rec.get('level'))
            if lv is not None:
                summaries[aid] = lv
    fronts = {}
    fr = raw.get('fronts')
    if isinstance(fr, dict):
        for fid, rec in fr.items():
            lv = _int(rec.get('level')) if isinstance(rec, dict) else None
            if lv is not None:
                fronts[fid] = lv
    threat = _int(bluf_threat) or 0
    for f in THEATRE_LEVEL_OVERRIDE.get(theatre, ()):
        lv = _int(raw.get(f))
        if lv is not None:
            threat = lv
            break
    return {'threat': threat, 'actors': actors, 'vector_ids': vector_ids,
            'summaries': summaries, 'fronts': fronts}


def _legacy_vectors(b, raw):
    """The token-matched vectors (v3.0-v3.2 sources), with metadata blocks removed
    BEFORE extraction so the extractor falls through to the real vectors/actors."""
    clean = {k: v for k, v in raw.items() if k not in META_KEYS} if isinstance(raw, dict) else {}
    vecs = {}
    for k, v in (b._extract_vector_levels(clean) or {}).items():
        if k in META_KEYS or b._is_multiplier_vector(k):
            continue
        lvl = v
        if isinstance(v, str):
            try:
                import severity_canon as _canon
                lvl = _canon.to_platform('rhetoric_band', v.strip().lower())
            except Exception:
                lvl = None
        if isinstance(lvl, (int, float)) and not isinstance(lvl, bool):
            vecs[k] = max(0, min(6, int(lvl)))
    return vecs


def read_trackers():
    """-> {theatre: {'threat': int, 'freshness': str, 'vectors': {name: level},
                     'actors', 'vector_ids', 'summaries', 'fronts': {id: level},
                     'so_what': str, 'scanned_at': str}}, missing list"""
    b = _bluf()
    results, missing, _stale = b._read_all_trackers()
    out = {}
    for th, n in results.items():
        raw = n.get('raw') or {}
        sw = n.get('so_what') or {}
        t = normalise(raw, (n.get('levels') or {}).get('threat') or 0, th)
        t.update({
            'freshness': n.get('freshness', 'live'),
            'vectors': _legacy_vectors(b, raw),
            'so_what': (sw.get('factor') if isinstance(sw, dict) else str(sw)) or '',
            'scanned_at': n.get('scanned_at', ''),
        })
        out[th] = t
    return out, list(missing)


# ----------------------------------------------------------------------------
# CARD SOURCES (v3.1) -- the ME page's own country cards, cached by app.py
# under threat:<target>. Keyword %, so capped at L4.
# ----------------------------------------------------------------------------
CARD_STALE_HOURS = 48


def pct_to_level(p):
    p = float(p or 0)
    return 0 if p < 10 else 1 if p < 25 else 2 if p < 45 else 3 if p < 65 else 4


def read_cards(redis_get, names=('israel',)):
    out = {}
    for n in names:
        try:
            c = redis_get(f'threat:{n}')
        except Exception:
            c = None
        if isinstance(c, str):
            try:
                c = json.loads(c)
            except ValueError:
                c = None
        if isinstance(c, dict):
            fresh = 'live'
            try:
                age = (_now() - datetime.fromisoformat(str(c.get('cached_at')).replace('Z', '+00:00'))).total_seconds()
                if age > CARD_STALE_HOURS * 3600:
                    fresh = 'stale'
            except Exception:
                pass
            out[n] = {'data': c, 'freshness': fresh}
    return out


def _dig(d, path):
    for k in path.split('.'):
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


# ----------------------------------------------------------------------------
# CELL + MATRIX
# ----------------------------------------------------------------------------
def _explicit(src):
    return isinstance(src, (tuple, list)) and len(src) == 3 and src[0] in SOURCE_KINDS \
        and isinstance(src[2], str)


def read_pair(pair, trackers, cards=None):
    best = None
    tried, unread = [], []
    for src in pair['sources']:
        if _explicit(src):
            # v3.3.0: ('actor' | 'vector' | 'summary' | 'front', tracker, id)
            kind, th, sid = src
            t = trackers.get(th)
            if not t:
                unread.append(th)
                continue
            tried.append(th)
            lv = (t.get(SOURCE_KINDS[kind]) or {}).get(sid)
            if lv is None:
                continue
            capped = min(lv, t['threat'])
            cand = {'level': capped, 'raw_level': lv, 'tracker': th, 'vector': f'{kind} {sid}',
                    'source_kind': kind, 'source_id': sid,
                    'capped': capped < lv, 'freshness': t['freshness'],
                    'tracker_so_what': t['so_what'], 'kind': 'tracker'}
            if best is None or cand['level'] > best['level']:
                best = cand
            continue
        th, match, exclude = src
        if th.startswith('card:'):
            name = th.split(':', 1)[1]
            card = (cards or {}).get(name)
            root = match.split('.', 1)[0]
            # A card stored without its directional panel is unread, not quiet.
            if not card or not isinstance((card.get('data') or {}).get(root), dict):
                unread.append(f'{name} card')
                continue
            node = _dig(card['data'], match)
            tried.append(f'{name} card')
            if not isinstance(node, dict) or node.get('probability') is None:
                continue
            pct = float(node.get('probability') or 0)
            lvl = pct_to_level(pct)
            cand = {'level': lvl, 'raw_level': lvl, 'tracker': f'{name} card', 'vector': f"{match.split('.')[-1]} ({pct:.0f}%)",
                    'capped': False, 'freshness': card['freshness'], 'tracker_so_what': '', 'kind': 'card'}
            if best is None or cand['level'] > best['level']:
                best = cand
            continue
        t = trackers.get(th)
        if not t:
            unread.append(th)
            continue
        tried.append(th)
        for vname, vlvl in t['vectors'].items():
            if not _match(vname, match, exclude):
                continue
            capped = min(vlvl, t['threat'])
            cand = {'level': capped, 'raw_level': vlvl, 'tracker': th, 'vector': vname,
                    'capped': capped < vlvl, 'freshness': t['freshness'],
                    'tracker_so_what': t['so_what'], 'kind': 'tracker'}
            if best is None or cand['level'] > best['level']:
                best = cand
    cell = {k: pair[k] for k in ('id', 'actor', 'actor_flag', 'target', 'target_flag', 'keys', 'note')}
    if best:
        cell.update(state='read', level=best['level'], word=LADDER[best['level']], source=best)
    elif tried:
        cell.update(state='not_sensed', level=None, word='Not sensed',
                    source={'trackers_read': sorted(set(tried)),
                            'reason': 'tracker read; this actor / vector absent from its output'})
    else:
        cell.update(state='unread', level=None, word='Unread',
                    source={'trackers_missing': sorted(set(unread))})
    return cell


def build_lines(cells, prev):
    lines = []
    read = [c for c in cells if c['state'] == 'read']
    by = {c['id']: c for c in cells}
    if read:
        top = max(c['level'] for c in read)
        tops = [c for c in read if c['level'] == top]
        if top >= 3:
            names = '; '.join(f"{c['actor']} → {c['target']}" for c in tops[:3])
            lines.append(f"Highest pressure: {names} at L{top} {LADDER[top]}.")
        else:
            lines.append(f"No directed pair above L{top} {LADDER[top]} -- pressure is rhetorical, not yet confrontational.")
    a, b = by.get('israel>iran'), by.get('us>iran')
    if a and b and a['state'] == b['state'] == 'read' and a['level'] >= 3 and b['level'] >= 3:
        lines.append("Israeli and US pressure on Iran are both at Confrontation or above -- the coordinated-pressure "
                     "pattern that preceded the 2026 strikes. Watch Iran → Israel and Iran → US forces for the reply.")
    for x, y in [('israel>lebanon', 'hizballah>israel'), ('israel>iran', 'iran>israel'),
                 ('houthis>israel', 'israel>houthis'), ('israel>syria', None)]:
        cx, cy = by.get(x), by.get(y) if y else None
        if cx and cy and cx['state'] == cy['state'] == 'read' and cx['level'] >= 3 and cy['level'] <= 1:
            lines.append(f"One-way pressure: {cx['actor']} → {cx['target']} at L{cx['level']} while "
                         f"{cy['actor']} → {cy['target']} sits at L{cy['level']} -- absorbing, or holding fire.")
    moved = []
    for c in read:
        p = (prev or {}).get(c['id'])
        if isinstance(p, int) and c['level'] - p >= 2:
            moved.append(f"{c['actor']} → {c['target']} (L{p}→L{c['level']})")
    if moved:
        lines.append('Sharp moves since the last read: ' + '; '.join(moved[:3]) + '.')
    gaps = [c for c in cells if c['state'] != 'read']
    if gaps:
        lines.append(f"{len(gaps)} of {len(cells)} pairs not read this cycle "
                     f"({', '.join(c['actor'] + ' → ' + c['target'] for c in gaps[:3])}"
                     f"{'…' if len(gaps) > 3 else ''}) -- shown as gaps, not as calm.")
    return lines


def build_matrix(redis_get, redis_set):
    trackers, missing = read_trackers()
    cards = read_cards(redis_get)
    cells = [read_pair(p, trackers, cards) for p in PAIRS]
    prev = redis_get(PREV_KEY) or {}
    if isinstance(prev, str):
        try:
            prev = json.loads(prev)
        except ValueError:
            prev = {}
    for c in cells:
        p = prev.get(c['id'])
        c['previous_level'] = p if isinstance(p, int) else None
        c['delta'] = (c['level'] - p) if (c['state'] == 'read' and isinstance(p, int)) else None
    read = [c for c in cells if c['state'] == 'read']
    head = max(read, key=lambda c: c['level']) if read else None
    payload = {
        'success': True, 'version': MATRIX_VERSION, 'built_at': _now().isoformat(),
        'headline': ({'pair': f"{head['actor']} → {head['target']}", 'level': head['level'],
                      'word': head['word']} if head else None),
        'pairs': cells,
        'lines': build_lines(cells, prev),
        'trackers_read': sorted(trackers), 'trackers_missing': sorted(missing),
        'stale_trackers': sorted(t for t, v in trackers.items() if v['freshness'] != 'live'),
        'cards_read': sorted(cards),
        'method': ('Each pair reads the rhetoric tracker(s) that watch it, plus the Israel card\'s incoming/outgoing '
                   'panel; the cell takes the highest reading. Tracker actors and vectors are capped at their tracker\'s '
                   'corroborated level; card percentages convert to levels and are capped at L4. Nothing here is '
                   'scanned separately. Unread and not-sensed pairs are shown as gaps, never as L0.'),
    }
    redis_set(PREV_KEY, {c['id']: c['level'] for c in read})
    return payload, trackers


def filter_for_actor(payload, actor):
    a = CARD_ALIASES.get(actor, actor)
    pairs = [c for c in payload.get('pairs', []) if a in c['keys'] or actor in c['keys']]
    out = dict(payload)
    out['pairs'] = pairs
    out['actor'] = a
    read = [c for c in pairs if c['state'] == 'read']
    head = max(read, key=lambda c: c['level']) if read else None
    out['headline'] = ({'pair': f"{head['actor']} → {head['target']}", 'level': head['level'],
                        'word': head['word']} if head else None)
    # Lines about THIS card's pairs -- the region-wide lines belong to the regional panel.
    out['lines'] = build_lines(pairs, {c['id']: c.get('previous_level') for c in pairs}) if pairs else []
    return out


# ----------------------------------------------------------------------------
# FLASK
# ----------------------------------------------------------------------------
def register_threat_matrix_v3(app, redis_client=None):
    from flask import jsonify, request

    def rget(k):
        if not redis_client:
            return None
        try:
            v = redis_client.get(k)
            return json.loads(v) if v else None
        except Exception:
            return None

    def rset(k, v, ttl=7 * 86400):
        if not redis_client:
            return
        try:
            redis_client.setex(k, ttl, json.dumps(v, default=str))
        except Exception:
            pass

    _mem = {'payload': None, 'at': 0}

    def current():
        cached = rget(CACHE_KEY)
        if cached and time.time() - cached.get('_at', 0) < CACHE_SEC:
            return cached
        if _mem['payload'] and time.time() - _mem['at'] < CACHE_SEC:
            return _mem['payload']
        payload, _ = build_matrix(rget, rset)
        payload['_at'] = time.time()
        rset(CACHE_KEY, payload, ttl=CACHE_SEC * 4)
        _mem.update(payload=payload, at=time.time())
        return payload

    def api_matrix():
        try:
            data = current()
            actor = (request.args.get('actor') or '').strip().lower()
            return jsonify(filter_for_actor(data, actor) if actor else data)
        except Exception as e:
            return jsonify({'success': False, 'version': MATRIX_VERSION, 'state': 'unread',
                            'error': f'{type(e).__name__}: {str(e)[:200]}', 'pairs': []}), 200

    def api_debug():
        try:
            trackers, missing = read_trackers()
        except Exception as e:
            return jsonify({'error': f'{type(e).__name__}: {e}'}), 200
        rows = {}
        for th, t in trackers.items():
            feeds = {}
            for vname in t['vectors']:
                feeds[vname] = [p['id'] for p in PAIRS for src in p['sources']
                                if not _explicit(src) and src[0] == th and _match(vname, src[1], src[2])]
            explicit = {}
            for p in PAIRS:
                for src in p['sources']:
                    if _explicit(src) and src[1] == th:
                        explicit.setdefault(f'{src[0]} {src[2]}', {'level': (t.get(SOURCE_KINDS[src[0]]) or {}).get(src[2]),
                                                                    'pairs': []})['pairs'].append(p['id'])
            rows[th] = {'theatre_level': t['threat'], 'freshness': t['freshness'],
                        'vectors': t['vectors'], 'vector_feeds_pairs': feeds,
                        'unused_vectors': sorted(k for k, v in feeds.items() if not v),
                        'actors': t['actors'], 'named_vectors': t['vector_ids'],
                        'actor_summaries': t['summaries'], 'fronts': t['fronts'],
                        'explicit_sources': explicit}
        cards = read_cards(rget)
        card_rows = {n: {'freshness': c['freshness'],
                         'cached_at': c['data'].get('cached_at'), 'card_version': c['data'].get('version'),
                         'has_panels': {k: isinstance(c['data'].get(k), dict)
                                        for k in ('incoming_threats', 'outgoing_operations')},
                         'paths': {s[1]: (_dig(c['data'], s[1]) or {}).get('probability')
                                   for p in PAIRS for s in p['sources'] if s[0] == f'card:{n}'}}
                     for n, c in cards.items()}
        return jsonify({'version': MATRIX_VERSION, 'trackers': rows, 'cards': card_rows, 'missing': missing,
                        'pairs_by_source': {p['id']: [(s[1] if _explicit(s) else s[0]) for s in p['sources']] for p in PAIRS}})

    app.add_url_rule('/api/threat-matrix-v3', 'threat_matrix_v3', api_matrix, methods=['GET'])
    app.add_url_rule('/api/threat-matrix-v3/debug', 'threat_matrix_v3_debug', api_debug, methods=['GET'])
    print(f"[Matrix v3] ✅ /api/threat-matrix-v3 (+ /debug) -- {len(PAIRS)} pairs, reader only")
