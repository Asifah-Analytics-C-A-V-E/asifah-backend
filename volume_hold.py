"""
volume_hold.py -- Asifah Analytics -- Middle East backend -- v1.0.0 (24 December 2026)

VOLUME TOPS OUT AT L2; L3 OR HIGHER NEEDS AN EVENT CARRIED BY TWO OUTLETS
The Gulf trackers (UAE, Qatar, Saudi Arabia) and the US tracker set their
country level from how much is being written against each actor's baseline
('high' = L3, 'surge' = L4). That is article volume, and under the house rule
(evidence_rules.hold_to_evidence, Rachel Dec 21 2026) volume alone stops at
L2. Their tripwires are the events: a level of L3 or higher stands only when
a tripwire of at least that severity is carried by two different outlets in
this week's news.

    tripwire_outlets(articles, check)  -> {tripwire_id: {'severity', 'outlets', 'evidence'}}
    hold(raw_level, tw_map, exclude, acts) -> (level, evidence_level, confirmed_ids, note)
    explain_act(result, tracker, tw_map, ids, acts) -> result (level_explainer names the act)

v1.1.0 (24 Dec 2026), ACTS: `acts` names the tripwires that are acts -- missiles
or drones fired at the country, an attack on its ships, a strike on its soil --
as opposed to words. An act carried by two different outlets this week can
hold the level at L4 even when the tripwire's own severity word is 'high'
(L3). Words alone still reach L3 at most. A one-outlet act holds nothing.

`check(text)` is the tracker's own tripwire matcher, returning
[(tripwire_id, severity_word), ...]. Text is evidence_rules.match_text(), so
an outlet's name never fires a tripwire, and outlets are counted by
evidence_rules.outlet_of() (the publisher, not the feed).

v1.2.0 (26 Dec 2026), AN ACT DOES NOT NEED VOLUME: the shared rule is that L4
needs an act, two outlets and fresh news. Volume is not part of it. Before,
an act could only keep a level that volume had already reached ('surge'), so
Qatar's Dec 23 gas-ship attack read L4 on a busy day and L3 when the news
thinned, with the same two-outlet confirmation. Now a confirmed act (two
outlets reporting the act itself this week) sets the level to at least L4
whatever the volume. It holds while two outlets that report the act are
inside the 7-day window, as on the other trackers. Words still reach L3 at
most, and the shared level gate still checks the result.

v1.3.0 (26 Dec 2026), ONE RULE FOR A CONFIRMED ACT: the shared level gate still
wanted a second topic, so it could pull a confirmed attack on Qatar back to L2.
confirmed_act() hands the act to the gate, which now lets it stand (level_gate.py
v1.3.0, the same rule for every country).

No network calls, no Redis, no cost.
"""

import re

import evidence_rules as _ER

__version__ = '1.3.0'   # Dec 26 2026: hands its confirmed act to level_gate.py (1.2.0: a confirmed act sets L4 without volume)

SEVERITY_INT = {'low': 0, 'normal': 1, 'elevated': 2, 'high': 3, 'surge': 4, 'rupture': 5}


# v1.1.0: talk about an act is not the act. A headline or sentence that only
# threatens, warns or speaks of what may happen never counts toward an ACT's
# outlets ("Houthis threaten to strike Riyadh airport", "Iran warns it could
# attack Qatari tankers").
_WORDS_RX = re.compile(r"(?<![a-z0-9])(?:threat\w*|warns?|warned|warning|vows?|vowed|could|would|will|may|"
                       r"might|if|plans? to|ready to|readies)(?![a-z0-9])")


def is_words(text):
    """True when the text only threatens or speaks of what may happen."""
    return bool(_WORDS_RX.search(str(text or '').lower()))


def tripwire_outlets(articles, check):
    """Every tripwire fired in `articles`, with the outlets that carried it.
    'act_outlets' (v1.1.0) leaves out headlines that are only talk."""
    out = {}
    for a in articles or []:
        try:
            hits = check(_ER.match_text(a)) or []
        except Exception:
            continue
        outlet = _ER.outlet_of(a)
        words = is_words(_ER.headline_of(a))
        for hit in hits:
            tw_id, sev = hit[0], hit[1]
            rec = out.setdefault(tw_id, {'severity': sev, 'outlets': set(), 'act_outlets': set(),
                                         'evidence': []})
            if outlet != 'unknown':
                rec['outlets'].add(outlet)
                if not words:
                    rec['act_outlets'].add(outlet)
            if len(rec['evidence']) < 3:
                rec['evidence'].append({'title': str(a.get('title') or '')[:200],
                                        'url': a.get('url') or a.get('link') or '',
                                        'outlet': outlet})
    return out


def confirmed(tw_map, exclude=()):
    """Tripwire ids carried by two or more different outlets."""
    return sorted(i for i, r in (tw_map or {}).items()
                  if i not in set(exclude or ()) and len(r.get('outlets') or ()) >= 2)


ACT_LEVEL = 4   # an act carried by two outlets this week can hold L4


def hold(raw_level, tw_map, exclude=(), acts=()):
    """Hold a volume-derived level to the evidence. Returns
    (level, evidence_level, confirmed_ids, note)."""
    raw = int(raw_level or 0)
    ids = confirmed(tw_map, exclude)
    acts = set(acts or ())

    def _is_act(i):
        # An act needs two outlets that report the act itself, not talk of it.
        r = tw_map[i]
        return i in acts and len(r.get('act_outlets', r.get('outlets')) or ()) >= 2

    def _sev(i):
        lv = SEVERITY_INT.get(str(tw_map[i].get('severity')).lower(), 0)
        return max(lv, ACT_LEVEL) if _is_act(i) else lv
    ev = max([_sev(i) for i in ids] + [0])
    act_ids = [i for i in ids if _is_act(i)]
    if act_ids and raw < ACT_LEVEL:
        # v1.2.0: an act confirmed by two outlets sets L4 whatever the volume.
        return ACT_LEVEL, ev, ids, ('L%d: an act (%s) is carried by two or more outlets this week '
                                    '(volume read L%d).' % (ACT_LEVEL, ', '.join(act_ids)[:120], raw))
    if raw <= 2:
        return raw, ev, ids, 'L%d needs no evidence hold (volume can reach L2).' % raw
    level = min(raw, max(2, ev))
    if level >= raw:
        if act_ids and ev >= raw:
            note = ('L%d stands: an act (%s) is carried by two or more outlets this week.' % (
                raw, ', '.join(act_ids)[:120]))
        else:
            note = 'L%d stands: a tripwire of that severity is carried by two or more outlets (%s).' % (
                raw, ', '.join(ids)[:120])
    elif ev >= 3:
        note = ('Held at L%d (volume read L%d): the strongest event carried by two outlets is '
                'L%d.' % (level, raw, ev))
    else:
        note = ('Held at L2 (volume read L%d): article volume alone tops out at L2, and no '
                'tripwire at L3 or higher is carried by two different outlets this week.' % raw)
    return level, ev, ids, note


def act_headline(tw_map, ids, acts):
    """(tripwire_id, {'title', 'url', 'outlet'}) for the first act carried by two
    outlets, from its confirming evidence; (None, None) when there is none."""
    acts = set(acts or ())
    for i in ids or ():
        r = tw_map.get(i) or {}
        if i not in acts or len(r.get('act_outlets', r.get('outlets')) or ()) < 2:
            continue
        for e in r.get('evidence') or []:
            if not isinstance(e, dict) or e.get('basis') == 'claim' or not e.get('title') \
                    or is_words(_ER.headline_of(e)):
                continue
            return i, e
    return None, None


def confirmed_act(tw_map, ids, acts):
    """v1.3.0: the act carried by two outlets, in the form level_gate.apply(act=...)
    reads, so that this file and confirmed_act.py go through one rule. None when no
    act has two outlets."""
    acts = set(acts or ())
    best = None
    for i in ids or ():
        r = (tw_map or {}).get(i) or {}
        outs = sorted(r.get('act_outlets', r.get('outlets')) or ())
        if i in acts and len(outs) >= 2 and (best is None or len(outs) > len(best[1])):
            best = (i, outs)
    if not best:
        return None
    _, ev = act_headline(tw_map, [best[0]], acts)
    ev = ev or {}
    return {'level': ACT_LEVEL, 'outlets': best[1][:8], 'count': len(best[1]), 'act': best[0],
            'title': ev.get('title') or '', 'url': ev.get('url') or '', 'source': ev.get('source') or ''}


def explain_act(result, tracker, tw_map, ids, acts, name=None):
    """When an act holds the final level at L4 or higher, the plain-English
    reason (result['level_explainer']) cites the act's own headline, not the
    busiest thread's top story. Changes no level. Fails open."""
    try:
        level = int(result.get('theatre_level') or 0)
        _ex = result.get('level_explainer') if isinstance(result.get('level_explainer'), dict) else {}
        if level < ACT_LEVEL or _ex.get('scan_health'):
            return result                # a failed scan's own note stands (scan_health.py)
        act_id, ev = act_headline(tw_map, ids, acts)
        if not ev:
            return result
        import level_gate
        # The publisher's own name: the feed's source, else the headline's
        # " - Outlet" tail (level_gate._headline_of), never a lower-cased key.
        head = level_gate._headline_of({'title': ev.get('title'), 'url': ev.get('url'),
                                        'source': ev.get('source') or ''})
        if not head:
            return result
        basis = (result.get('level_gate') or {}).get('basis', '')
        result['level_explainer'] = dict(level_gate.explain(tracker, level, basis, head, name=name),
                                         tracker=str(tracker), act=act_id)
    except Exception as e:
        print('[Volume hold] %s: act explainer skipped (%s)' % (tracker, str(e)[:80]))
    return result
