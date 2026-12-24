"""
tracker_discipline.py -- Asifah Analytics Africa Backend -- v1.0.1
6 December 2026

THE NEW PLUMBING, AS A RETROFIT. The coastal frame (Côte d'Ivoire, Ghana, Mali,
Burkina Faso) was built with these rules inside each tracker. The two oldest
and most connected trackers -- Somalia (a junction of four wheels) and Sudan
(a hub of four) -- keep their own vector ladders, interpreters and junction
reads, and call this module for the rules instead:

  1. RECENCY      old stories (Google News / Brave reruns) never score
                  (recency_gate.filter_recent).
  2. VOICE-OF     Russian state media and armed-group channels are LISTED,
                  weight 0, never scored, never an outlet.
  3. HISTORY      a story naming a past year (2024 or earlier) cannot push a
                  vector to L3+ -- an anniversary is not an attack.
  4. TWO OUTLETS  a vector at L3 or higher needs two different outlets at that
                  rung; otherwise it is HELD at the highest level two outlets
                  support (never above 2). Applied BEFORE the co-occurrence
                  matcher, which only raises -- and has its own two-outlet rule.
  5. L5 GATE      only the kinetic vectors named by the tracker may put the
                  country at L5; everything else (diplomacy, patrons, money)
                  stops at L4.

Nothing here calls Claude. Pure functions, except prepare() which uses the
shared recency gate.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re

__version__ = '1.0.1'   # Dec 6 2026 (b): split_voice() and historical() for trackers that already run their own recency gate (Niger, CAR, DRC)

VOICE_OF_DEFAULT = {
    'rt': 'voice_of_russia', 'rt france': 'voice_of_russia', 'rt en français': 'voice_of_russia',
    'rt arabic': 'voice_of_russia', 'sputnik': 'voice_of_russia', 'sputnik afrique': 'voice_of_russia',
    'sputnik arabic': 'voice_of_russia', 'tass': 'voice_of_russia', 'african initiative': 'voice_of_russia',
}
VOICE_OF_LABELS = {'voice_of_russia': 'voice of Moscow', 'voice_of_shabaab': 'voice of al-Shabaab',
                   'voice_of_rsf': 'voice of the RSF', 'voice_of_saf': 'voice of the SAF (army)'}
_HISTORICAL_YEAR = re.compile(r'(?<!\d)(?:20(?:0[0-9]|1[0-9]|2[0-4])|19[5-9][0-9])(?!\d)')


def _src(a):
    return str(a.get('source') or a.get('feed_id') or '?').strip().lower()


def prepare(articles, days, extra_voice=None):
    """(scoring_pool, voice_of_items, recency_stats). Never raises."""
    recency = {'note': 'recency gate not installed'}
    try:
        from recency_gate import filter_recent
        articles, recency = filter_recent(articles, days)
    except Exception as e:
        recency = {'error': 'recency gate failed open: %s' % str(e)[:100]}
    voices = dict(VOICE_OF_DEFAULT)
    voices.update(extra_voice or {})
    pool, voice_of = [], []
    for a in articles or []:
        v = voices.get(_src(a)) or (a.get('voice') if str(a.get('voice', '')).startswith('voice_of') else None)
        if v:
            voice_of.append({'title': str(a.get('title', ''))[:200], 'url': a.get('url', ''),
                             'source': a.get('source', ''), 'published': a.get('published', ''), 'voice': v,
                             'voice_label': VOICE_OF_LABELS.get(v, v.replace('_', ' '))})
        else:
            pool.append(a)
    return pool, voice_of[:10], recency


def article_level(text, triggers):
    """Highest trigger level found in one article (historical guard applied)."""
    lv = 0
    for level in sorted(triggers.keys(), reverse=True):
        if any(kw.lower() in text for kw in triggers.get(level, [])):
            lv = level
            break
    if lv >= 3 and _HISTORICAL_YEAR.search(text):
        return 1
    return lv


def gate_vectors(articles, vector_defs, theatre_summary, actor_results=None, actor_score_fields=None):
    """Apply the two-outlet rule (and the historical guard) to each vector max.

    vector_defs: [(max_field, score_field_or_None, triggers), ...]
    Lowers theatre_summary[max_field] (and each actor's score_field) to the gated
    level when the raw max came from one outlet. Returns a report per vector."""
    report = {}
    texts = [('%s %s' % (a.get('title', ''), a.get('description', ''))).lower() for a in articles]
    srcs = [_src(a) for a in articles]
    for max_field, score_field, triggers in vector_defs:
        rated = [(article_level(t, triggers), s, a) for t, s, a in zip(texts, srcs, articles)]
        rated = [r for r in rated if r[0] > 0]
        raw_max = max([r[0] for r in rated] + [0])
        gated = min(raw_max, 2)
        for lv in (5, 4, 3):
            if len({s for r, s, _ in rated if r >= lv}) >= 2:
                gated = lv
                break
        before = theatre_summary.get(max_field, 0) or 0
        after = min(before, max(gated, 0)) if before > gated else before
        held = before > after
        theatre_summary[max_field] = after
        if held and actor_results and score_field:
            for ar in actor_results.values():
                if (ar.get(score_field) or 0) > after:
                    ar[score_field] = after
        worst = max(rated, key=lambda x: x[0])[2] if rated else None
        report[max_field.replace('_max', '')] = {
            'level_before': before, 'level': after, 'raw_max': raw_max, 'held_by_two_outlet_rule': held,
            'outlets_at_level': len({s for r, s, _ in rated if r >= max(after, 1)}) if rated else 0,
            'worst': {'title': str(worst.get('title', ''))[:160], 'source': worst.get('source', ''),
                      'url': worst.get('url', '')} if worst else None,
        }
    if actor_results and actor_score_fields:
        for ar in actor_results.values():
            ar['escalation_level'] = max([ar.get(f, 0) or 0 for f in actor_score_fields] + [0])
    return report


def l5_gate(kinetic_levels, other_levels, country_label, what_counts):
    """(theatre_level, gate). Only kinetic vectors may reach L5; the rest stop at L4."""
    k = max(list(kinetic_levels.values()) + [0])
    o = min(4, max(list(other_levels.values()) + [0]))
    level = max(k, o)
    gate = {'kinetic': k >= 5, 'any': level >= 5,
            'reason': (('A kinetic ladder reached L5 on two or more outlets (%s).' % what_counts) if k >= 5 else
                       ('No L5. For %s, L5 needs %s, reported by two or more outlets. Diplomacy, patrons, money and '
                        'red lines stop at L4.' % (country_label, what_counts)))}
    return level, gate


def lit_ripples(ripples, actor_results, lit_level=3):
    """Ripple chains for actors whose escalation level is at or above lit_level."""
    out = []
    for aid, rp in (ripples or {}).items():
        lv = (actor_results.get(aid) or {}).get('escalation_level', 0) or 0
        if lv >= lit_level:
            out.append(dict(rp, actor=aid, name=(actor_results.get(aid) or {}).get('name', aid), platform_level=lv))
    out.sort(key=lambda r: -r['platform_level'])
    return out


def split_voice(articles, extra_voice=None):
    """(scoring_pool, voice_of_items) -- the voice-of split alone, for trackers that run their own recency gate."""
    voices = dict(VOICE_OF_DEFAULT)
    voices.update(extra_voice or {})
    pool, voice_of = [], []
    for a in articles or []:
        v = voices.get(_src(a)) or (a.get('voice') if str(a.get('voice', '')).startswith('voice_of') else None)
        if v:
            voice_of.append({'title': str(a.get('title', ''))[:200], 'url': a.get('url', ''),
                             'source': a.get('source', ''), 'published': a.get('published', ''), 'voice': v,
                             'voice_label': VOICE_OF_LABELS.get(v, v.replace('_', ' '))})
        else:
            pool.append(a)
    return pool, voice_of[:10]


def historical(text):
    """True when a story names a past year (2024 or earlier): it cannot push a rung to L3+."""
    return bool(_HISTORICAL_YEAR.search(text or ''))
