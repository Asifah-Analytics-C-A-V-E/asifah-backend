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
    hold(raw_level, tw_map, exclude)   -> (level, evidence_level, confirmed_ids, note)

`check(text)` is the tracker's own tripwire matcher, returning
[(tripwire_id, severity_word), ...]. Text is evidence_rules.match_text(), so
an outlet's name never fires a tripwire, and outlets are counted by
evidence_rules.outlet_of() (the publisher, not the feed).

No network calls, no Redis, no cost.
"""

import evidence_rules as _ER

__version__ = '1.0.0'

SEVERITY_INT = {'low': 0, 'normal': 1, 'elevated': 2, 'high': 3, 'surge': 4, 'rupture': 5}


def tripwire_outlets(articles, check):
    """Every tripwire fired in `articles`, with the outlets that carried it."""
    out = {}
    for a in articles or []:
        try:
            hits = check(_ER.match_text(a)) or []
        except Exception:
            continue
        outlet = _ER.outlet_of(a)
        for hit in hits:
            tw_id, sev = hit[0], hit[1]
            rec = out.setdefault(tw_id, {'severity': sev, 'outlets': set(), 'evidence': []})
            if outlet != 'unknown':
                rec['outlets'].add(outlet)
            if len(rec['evidence']) < 3:
                rec['evidence'].append({'title': str(a.get('title') or '')[:200],
                                        'url': a.get('url') or a.get('link') or '',
                                        'outlet': outlet})
    return out


def confirmed(tw_map, exclude=()):
    """Tripwire ids carried by two or more different outlets."""
    return sorted(i for i, r in (tw_map or {}).items()
                  if i not in set(exclude or ()) and len(r.get('outlets') or ()) >= 2)


def hold(raw_level, tw_map, exclude=()):
    """Hold a volume-derived level to the evidence. Returns
    (level, evidence_level, confirmed_ids, note)."""
    raw = int(raw_level or 0)
    ids = confirmed(tw_map, exclude)
    ev = max([SEVERITY_INT.get(str(tw_map[i].get('severity')).lower(), 0) for i in ids] + [0])
    if raw <= 2:
        return raw, ev, ids, 'L%d needs no evidence hold (volume can reach L2).' % raw
    level = min(raw, max(2, ev))
    if level >= raw:
        note = 'L%d stands: a tripwire of that severity is carried by two or more outlets (%s).' % (
            raw, ', '.join(ids)[:120])
    elif ev >= 3:
        note = ('Held at L%d (volume read L%d): the strongest event carried by two outlets is '
                'L%d.' % (level, raw, ev))
    else:
        note = ('Held at L2 (volume read L%d): article volume alone tops out at L2, and no '
                'tripwire at L3 or higher is carried by two different outlets this week.' % raw)
    return level, ev, ids, note
