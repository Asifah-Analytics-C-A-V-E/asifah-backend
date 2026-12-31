"""
level_gate.py -- Asifah Analytics -- SHARED MODULE (byte-identical on all 5 backends)
v1.1.0 -- 23 December 2026 (floors and plain-English explainer added)
v1.1.1 -- 23 December 2026 (explainer names the real outlet, not a feed label;
          plainer sentence on why a reading was held)
v1.2.0 -- 24 December 2026 (a scan that comes back nearly empty keeps the last
          good level for up to 48 hours: scan_health.py)
v1.3.0 -- 26 December 2026 (an attack inside the country that two outlets
          confirm holds the level alone, up to L4: confirmed_act.py)
v1.4.0 -- 27 December 2026 (a leader's exit that two outlets report sets the
          country's own level for it: leader_exit.py)
v1.4.1 -- 27 December 2026 (a level does not fall on a scan that lost a news search:
          scan_health.py v1.4.0)
v1.4.2 -- 27 December 2026 (the level line quotes a headline that explains the level:
          lead_story.py. No level changes)
v1.4.3 -- 31 December 2026 (shadow counts for three proposed fixes, kept in the data as
          result['level_gate']['shadow']: shadow_count.py. No level changes)

ONE LEVEL RULE FOR EVERY RHETORIC TRACKER.

Rachel's standing rule (Dec 21 2026): "Volume can bring a line to L2, but L3
needs changing rhetoric or converging threads." The Dec 23 review found the
trackers enforcing three different versions of it, and many enforcing none
(one keyword could set Iran, Iraq, Syria or Libya at L3-5; article volume
alone pushed China, Japan, Taiwan, North Korea, the Gulf trio, Poland,
Moldova, Ukraine, Belarus and Turkey to L3-4).

THE RULE THIS FILE ENFORCES, LAST, ON EVERY TRACKER'S FINAL LEVEL
  * L0-L2: the tracker's own reading stands. Volume alone can reach L2.
  * L3 needs ONE of:
        - CHANGING RHETORIC: the level is higher than a week ago, or the
          tracker itself reports the trend as rising; or
        - CONVERGING THREADS: two or more separate threads (vectors, actors,
          spokes) each at L2 or higher.
  * L4 and above need TWO of: changing rhetoric, converging threads, or
    corroborated evidence (the tracker marks a tripwire as confirmed by 2+
    outlets, or raises its own black-swan flag). Three or more converging
    threads also count as two.
  * A CONFIRMED ACT is enough by itself (v1.3.0): an attack inside the country,
    the same event in two or more outlets, this week. The tracker's reading then
    stands, up to L4. Before, Mali fell from L4 to L2 while four outlets still
    reported a drone strike, because a side topic went quiet. The act never
    raises a level, L5 still needs two kinds of support, and a cap still holds.
  * Anything the tracker cannot back this way is HELD at the highest level
    it can back (never below L2 when the tracker read L3+).
  * Boosts borrowed from another tracker do not count as a thread here.

The tracker's own number is never thrown away: result['level_gate'] keeps
the raw level, the level shown, and a plain-English reason.

HOW TRACKERS USE IT
    import level_gate
    result = level_gate.apply(result, 'iran', ladder=ESCALATION_LEVELS)

  Call it once, after the result dict is complete and BEFORE the tracker
  caches it or writes its fingerprints, so every reader sees the same level.

Week-ago readings live in Redis (level_gate:history:<tracker>, one small
list, written at most every 6 hours). With no history yet, a tracker's own
"rising" trend flag stands in. Every function fails OPEN: if anything goes
wrong the tracker's own result is returned unchanged.

FLOORS (v1.1.0)
  A tracker may pass floor=4 for a standing condition that is itself the
  evidence (Ukraine: a hot interstate war). The gate never holds the level
  below the floor unless the tracker reports, with floor_lifted=True, the
  news that negates it (a signed peace agreement, a declared ceasefire),
  corroborated by its own sources. result['level_gate'] records which.

A LEADER'S EXIT (v1.4.0)
  When 2 or more outlets report that a leader died, was killed, resigned or was
  removed, or that the government fell or the army took power, leader_exit.py
  gives the level that this country's exit has, by how far it is felt abroad.
  It can raise the level, never lower it. result['leader_exit'] names the event.

PLAIN-ENGLISH EXPLAINER (v1.1.0)
  Every gated result carries result['level_explainer']:
    "Iran is at L3, which means a confrontation posture: direct and mutual,
     both sides engaged. It's at L3 because <headline> (<outlet>)."
  The words come from the platform ladder the site's levels guide uses, so
  the sentence and the guide always agree.

PUBLIC API
  apply(result, tracker, ladder=None, level_keys=None, cap=None,
        floor=None, floor_reason='', floor_lifted=False, floor_lift_reason='',
        name=None, articles=None, act=None, leader_news=None)     -> result
        articles: this scan's stories, read for a confirmed act (confirmed_act.py)
              and for a leader's exit (leader_exit.py)
        leader_news: the same stories, from a tracker that keeps confirmed_act out (Syria)
        act: an act the tracker has confirmed by its own rule
             ({'outlets': [two or more], 'title', 'url', 'outlet'}; volume_hold.py)
  decide(raw_level, threads, changed, corroborated, cap=None, act=None)
                                                                  -> (level, basis)
  rule_level(count, live, kinetic_outlets, black_swan=False, cap=4,
             volume_for_l2=5)                                     -> (level, basis)
"""

import json
import os
import sys
from datetime import datetime, timezone, timedelta

__version__ = '1.4.4'

LEVEL_KEYS = ('theatre_level', 'theatre_escalation_level', 'overall_level',
              'escalation_level', 'theater_level')
# Numeric fields that describe the country as a whole, never a thread.
_NOT_THREADS = set(LEVEL_KEYS) | {
    'alert_level', 'max_level', 'composite_level', 'platform_level', 'theatre_level_platform',
    'inbound_max_level', 'outbound_max_level', 'peak_level', 'regional_level', 'level',
    'raw_level', 'previous_level', 'baseline_level', 'display_level', 'target_level',
}
_THREAD_CONTAINERS = ('vectors', 'actors', 'actor_results', 'vector_levels', 'actor_levels',
                      'actor_summaries', 'fronts', 'spokes', 'axes', 'lanes')
_THREAD_LEVEL_FIELDS = ('level', 'max_level', 'escalation_level', 'current_level', 'alert_level')
# Word levels some trackers use for vectors and actors.
_WORD_LEVELS = {'quiet': 0, 'none': 0, 'baseline': 0, 'normal': 0, 'low': 1, 'watch': 1,
                'monitoring': 1, 'elevated': 2, 'medium': 2, 'moderate': 2, 'warning': 2,
                'high': 3, 'severe': 3, 'surge': 4, 'critical': 4, 'breached': 4}
# Threads that pull DOWN (anchors, talks, ceasefires) are not escalation threads.
_CALMING_WORDS = ('anchor', 'diplomat', 'mediation', 'deesc', 'de_esc', 'ceasefire', 'peace',
                  'green', 'stability', 'resilience', 'cohesion', 'talks', 'negotiat')
_RISING = ('rising', 'increasing', 'escalating', 'up', 'surging', 'climbing', 'worsening')
_TREND_FIELDS = ('trajectory', 'trend', 'momentum', 'direction', 'theatre_trend',
                 'level_trend', 'trajectory_label')

HISTORY_PREFIX = 'level_gate:history:'
HISTORY_DAYS = 21
HISTORY_MIN_GAP_HOURS = 6
_WEEK_WINDOW = (4, 10)          # "a week ago" = readings 4 to 10 days old


# ── Redis (Upstash REST); every call fails quietly ──────────────────────
def _redis_cfg():
    url = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
    tok = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
    return (url, tok) if url and tok else (None, None)


def _redis_get(key):
    url, tok = _redis_cfg()
    if not url:
        return None
    try:
        import requests
        r = requests.get('%s/get/%s' % (url, key), headers={'Authorization': 'Bearer %s' % tok},
                         timeout=4)
        if r.ok:
            data = r.json().get('result')
            if data:
                return json.loads(data) if isinstance(data, str) else data
    except Exception:
        pass
    return None


def _redis_set(key, value, ttl):
    url, tok = _redis_cfg()
    if not url:
        return False
    try:
        import requests
        r = requests.post('%s/set/%s' % (url, key),
                          headers={'Authorization': 'Bearer %s' % tok,
                                   'Content-Type': 'application/json'},
                          params={'EX': int(ttl)}, data=json.dumps(value), timeout=4)
        return r.ok
    except Exception:
        return False


# ── Reading a tracker's result ──────────────────────────────────────────
def _int(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(v)
    return None


def _raw_level(result, level_keys):
    vals = [(_int(result.get(k)), k) for k in level_keys if k in result]
    vals = [(v, k) for v, k in vals if v is not None]
    return (max(v for v, _ in vals), [k for _, k in vals]) if vals else (None, [])


def _level_of(value):
    lv = _int(value)
    if lv is None and isinstance(value, str):
        lv = _WORD_LEVELS.get(value.strip().lower())
    return lv


def _skip_name(name, exclude):
    n = str(name).lower()
    return (n in exclude or n.startswith('raw_') or 'peak' in n or n.endswith('max_level')
            or any(w in n for w in _CALMING_WORDS))


def _threads(result, exclude=()):
    """Separate escalation threads (vectors, actors, spokes) at L2 or higher.

    Containers (vectors/actors/spokes) are read first. Only when a tracker has
    none are its top-level <thread>_level fields used, so one thread is never
    counted twice. Copies of the country level, peaks, raw readings and
    calming threads (anchors, talks) never count."""
    exclude = set(_NOT_THREADS) | set(exclude or ())
    lit = {}
    for ck in _THREAD_CONTAINERS:
        box = result.get(ck)
        if not isinstance(box, dict):
            continue
        for name, item in box.items():
            if _skip_name(name, exclude):
                continue
            lv = _level_of(item)
            if lv is None and isinstance(item, dict):
                for f in _THREAD_LEVEL_FIELDS:
                    lv = _level_of(item.get(f))
                    if lv is not None:
                        break
            if lv is not None and lv >= 2:
                lit.setdefault(str(name), lv)
    if lit:
        return lit
    for key, val in result.items():
        if not key.endswith('_level') or _skip_name(key, exclude):
            continue
        lv = _int(val)
        if lv is not None and lv >= 2:
            lit[key[:-6]] = lv
    return lit


def _rising(result):
    for f in _TREND_FIELDS:
        v = result.get(f)
        if isinstance(v, dict):
            v = v.get('direction') or v.get('label') or v.get('trend')
        if isinstance(v, str) and any(w in v.lower() for w in _RISING):
            return True
    return False


def _corroborated(obj, depth=0):
    """True when the tracker itself marks evidence as confirmed by 2+ outlets
    (evidence/grade 'corroborated', a confirmed tripwire) or raises a black-swan flag."""
    if depth > 3:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in ('evidence', 'grade', 'evidence_grade', 'corroboration') and \
                    isinstance(v, str) and v.lower() == 'corroborated':
                return True
            if kl in ('black_swan', 'confirmed_tripwires') and v:
                return True
            if isinstance(v, (dict, list)) and _corroborated(v, depth + 1):
                return True
    elif isinstance(obj, list):
        return any(_corroborated(x, depth + 1) for x in obj[:40])
    return False


# ── History: was the level lower a week ago? ────────────────────────────
def _changed_vs_week(tracker, raw, now, record=True):
    """(changed: bool|None, week_ago_level). None = no reading from a week ago yet.
    Also records today's raw reading (at most every 6 hours), unless record is
    False: a scan that failed is not a reading."""
    key = HISTORY_PREFIX + str(tracker)
    hist = _redis_get(key)
    hist = hist if isinstance(hist, list) else []
    rows = []
    for row in hist:
        try:
            ts = datetime.fromisoformat(str(row.get('ts')))
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            rows.append((ts, int(row.get('raw', 0))))
        except Exception:
            continue
    lo, hi = _WEEK_WINDOW
    week = [lv for ts, lv in rows if timedelta(days=lo) <= now - ts <= timedelta(days=hi)]
    changed = None if not week else raw > min(week)
    if record and (not rows or (now - max(ts for ts, _ in rows)) >= timedelta(hours=HISTORY_MIN_GAP_HOURS)):
        keep = [{'ts': ts.isoformat(), 'raw': lv} for ts, lv in rows
                if now - ts <= timedelta(days=HISTORY_DAYS)]
        keep.append({'ts': now.isoformat(), 'raw': int(raw)})
        _redis_set(key, keep[-200:], ttl=(HISTORY_DAYS + 2) * 86400)
    return changed, (min(week) if week else None)


# ── The rule ────────────────────────────────────────────────────────────
ACT_LEVEL = 4   # L4 needs an act, two outlets and fresh news. A confirmed act holds no more.


def _confirmed(act):
    return isinstance(act, dict) and len({str(o).strip().lower() for o in act.get('outlets') or () if o}) >= 2


def decide(raw_level, threads, changed, corroborated, cap=None, act=None):
    """Apply the house rule to a raw level. Returns (level, basis)."""
    raw = int(raw_level or 0)
    n = len(threads or {})
    names = ', '.join(sorted(threads or {}))[:160]
    if raw <= 2:
        return raw, 'L%d needs no gate (volume can reach L2).' % raw
    supports = []
    if changed:
        supports.append('the rhetoric has risen since last week')
    if n >= 2:
        supports.append('%d threads are converging (%s)' % (n, names))
    if corroborated:
        supports.append('the tracker has evidence confirmed by two or more outlets')
    strength = len(supports) + (1 if n >= 3 else 0)
    if strength >= 2:
        allowed = raw
    elif strength == 1:
        allowed = min(raw, 3)
    else:
        allowed = 2
    by_act = _confirmed(act) and min(raw, ACT_LEVEL) > allowed
    if by_act:
        # v1.3.0: the act counts once, by itself. It is not added to the topics it lights up.
        allowed = min(raw, ACT_LEVEL)
        outs = [str(o) for o in act.get('outlets') or () if o]
        supports = ['an attack in the country is confirmed by %d outlets (%s)' % (
            max(len(outs), int(act.get('count') or 0)), ', '.join(outs[:4])[:120])]
    if cap is not None:
        allowed = min(allowed, int(cap))
    if allowed >= raw:
        return raw, 'L%d stands: %s.' % (raw, '; '.join(supports))
    if by_act and allowed == ACT_LEVEL:
        return allowed, ('Held at L4 (tracker read L%d): %s. Above L4 needs two kinds of support.'
                         % (raw, '; '.join(supports)))
    if allowed == 2:
        return 2, ('Held at L2 (tracker read L%d): fewer than two threads are active and nothing shows '
                   'the rhetoric rising since last week. Without that, a reading tops out at L2.' % raw)
    if by_act and cap is not None:
        return allowed, ("Held at L%d, this country's own limit (tracker read L%d): %s." % (allowed, raw, '; '.join(supports)))
    return allowed, ('Held at L%d (tracker read L%d): %s, but L4 and above need two kinds of support.'
                     % (allowed, raw, '; '.join(supports)))


def rule_level(count, live, kinetic_outlets, black_swan=False, cap=4, volume_for_l2=5):
    """The same rule, for spoke builders that count items and live threads
    directly (russia_front_spokes.py). Returns (level, basis)."""
    live = list(live or [])
    if black_swan:
        return min(cap, 4), 'tracker black-swan flag (e.g. casualties)'
    if kinetic_outlets >= 3 and len(live) >= 2:
        return min(cap, 4), 'kinetic incident on %d outlets plus %s' % (
            kinetic_outlets, ', '.join(k for k in live if k != 'kinetic'))
    if 'kinetic' in live:
        return min(cap, 3), 'kinetic incident reported by %d outlets' % kinetic_outlets
    if len(live) >= 2:
        return min(cap, 3), 'converging threads: %s' % ', '.join(live)
    if count >= volume_for_l2:
        return 2, 'volume only (%d items) -- volume tops out at L2' % count
    if count >= 1:
        return 1, 'rhetoric present (%d items)' % count
    return 0, 'no item named Russia and this country this cycle'


def _relabel(result, level, ladder):
    """Keep label/colour fields in step with a held level, when the tracker's
    ladder ({level: {'label':..., 'color':...}}) is given."""
    if not isinstance(ladder, dict):
        return
    rung = ladder.get(level) or ladder.get(str(level))
    if not isinstance(rung, dict):
        return
    for lk in ('overall_label', 'theatre_label', 'theatre_escalation_label', 'level_label',
               'escalation_label'):
        if lk in result and rung.get('label'):
            result[lk] = rung['label']
    for ck in ('overall_color', 'theatre_color', 'theatre_escalation_color', 'level_color',
               'escalation_color'):
        if ck in result and rung.get('color'):
            result[ck] = rung['color']


# The platform ladder, word for word as the site's levels guide shows it.
PLATFORM_LADDER = {
    0: ('Monitoring', 'nothing above normal; the scan is running'),
    1: ('Rhetoric', 'talk, with no named target'),
    2: ('Warning', 'talk directed at a named target'),
    3: ('Confrontation', 'direct and mutual, with both sides engaged'),
    4: ('Coercion', 'pressure applied to extract a concession'),
    5: ('Active Conflict', 'open hostilities underway'),
    6: ('Red Line Breached', 'a stated red line has been crossed'),
}
_DISPLAY_NAMES = {
    'us': 'The United States', 'uk': 'The United Kingdom', 'uae': 'The UAE',
    'dprk': 'North Korea', 'drc': 'The DR Congo', 'car': 'The Central African Republic',
    'cote_d_ivoire': "Côte d'Ivoire", 'lebanon': 'Lebanon', 'saudi_arabia': 'Saudi Arabia',
    'burkina_faso': 'Burkina Faso', 'south_sudan': 'South Sudan', 'south_africa': 'South Africa',
}
_HEADLINE_LISTS = ('top_articles', 'articles', 'evidence', 'top_signals', 'signals', 'items')


def _display_name(tracker, name=None):
    if name:
        return str(name)
    t = str(tracker or '')
    return _DISPLAY_NAMES.get(t, t.replace('_', ' ').title())


_GENERIC_OUTLETS = {'rss', 'gnews', 'gdelt', 'google news', 'google_news', 'googlenews', 'google',
                    'newsapi', 'brave', 'feed', 'news', 'web', 'unknown', 'n/a', 'none'}


def _outlet_from_url(url):
    try:
        from urllib.parse import urlparse
        host = (urlparse(str(url or '')).netloc or '').lower().split(':')[0]
    except Exception:
        return ''
    if not host or 'news.google.' in host or 'gdelt' in host:
        return ''
    for pre in ('www.', 'en.', 'english.', 'm.', 'amp.'):
        if host.startswith(pre):
            host = host[len(pre):]
    return host


def _headline_of(item):
    """(title, outlet). The outlet is the publisher: a feed label ("RSS") or a
    search string ("Khamenei+statement+when:7d") is never shown as one; the
    title's " - Outlet" suffix or the article's own domain is used instead."""
    if not isinstance(item, dict):
        return None
    title = item.get('title') or item.get('headline') or item.get('article_title')
    if not title:
        return None
    outlet = item.get('outlet') or item.get('source') or ''
    if isinstance(outlet, dict):
        outlet = outlet.get('name') or ''
    outlet = ' '.join(str(outlet or '').split())
    title = ' '.join(str(title).split())
    suffix = ''
    if ' - ' in title:
        head, tail = title.rsplit(' - ', 1)
        if head and 0 < len(tail) <= 60 and len(tail.split()) <= 6:
            title, suffix = head, tail
    if (not outlet or outlet.lower() in _GENERIC_OUTLETS or outlet.lower().startswith(('google news', 'googlenews', 'gdelt'))
            or any(c in outlet for c in ('+', ':', '%', '='))):
        outlet = suffix or _outlet_from_url(item.get('url') or item.get('link'))
    if len(title) > 140:
        title = title[:140].rsplit(' ', 1)[0] + '...'
    return title, outlet


def _best_headline(result, level=None):
    """The strongest headline the result carries (lead_story.py): its top signals first, then
    the hottest thread's own articles, and never a social post, a date or a ceremony."""
    try:
        import lead_story
        return _headline_of(lead_story.pick(result, level))
    except Exception as e:
        print('[Level Gate] lead story skipped (%s)' % str(e)[:80])
    for key in ('top_signals', 'top_headlines', 'evidence'):
        for item in (result.get(key) or [])[:5] if isinstance(result.get(key), list) else []:
            h = _headline_of(item)
            if h:
                return h
    best, best_lv = None, -1
    for ck in _THREAD_CONTAINERS:
        box = result.get(ck)
        if not isinstance(box, dict):
            continue
        for name, item in box.items():
            if not isinstance(item, dict) or _skip_name(name, ()):
                continue
            lv = None
            for f in _THREAD_LEVEL_FIELDS:
                lv = _level_of(item.get(f))
                if lv is not None:
                    break
            for lk in _HEADLINE_LISTS:
                lst = item.get(lk)
                if isinstance(lst, list) and lst:
                    h = _headline_of(lst[0])
                    if h and (lv or 0) > best_lv:
                        best, best_lv = h, lv or 0
                    break
    return best


def explain(tracker, level, basis='', headline=None, name=None, held_from=None, floor_note='', leader=None):
    """'X is at L3, which means a confrontation posture: ... It's at L3 because ...'"""
    lv = max(0, min(6, int(level or 0)))
    label, gloss = PLATFORM_LADDER[lv]
    who = _display_name(tracker, name)
    article = 'an' if label[0].lower() in 'aeiou' else 'a'
    first = '%s is at L%d, which means %s %s posture: %s.' % (who, lv, article, label.lower(), gloss)
    if floor_note:
        why = None
    elif headline and lv > 0:
        title, outlet = headline
        why = 'the strongest reporting is "%s"%s' % (title, (' (%s)' % outlet) if outlet else '')
    elif lv == 0:
        why = 'nothing in the current reporting rises above normal'
    else:
        why = 'of the reporting in this scan'
    if floor_note:
        second = " It stays at L%d or above because %s." % (lv, floor_note.rstrip('.'))
    else:
        second = " It's at L%d because %s." % (lv, why.rstrip('.'))
    if leader and int(leader.get('level') or 0) == lv:
        # v1.4.0: the exit is the reason. Say what happened, then who feels it.
        second = " It's at L%d because %s %s" % (lv, leader['say'][0].lower() + leader['say'][1:] if leader['say'].startswith(('Two ', 'The ')) else leader['say'], leader['why'])
        headline, held_from = _headline_of(leader.get('item')) or headline, None
    elif leader:
        second += ' Also: %s %s' % (leader['say'][0].lower() + leader['say'][1:] if leader['say'].startswith(('Two ', 'The ')) else leader['say'], leader['why'])
    third = ''
    if held_from is not None and held_from > lv:
        third = (' The tracker read L%d, but a reading only goes above L2 when the rhetoric is rising, '
                 'two threads converge or two outlets confirm an attack in the country. This scan had none of them.' % held_from) if lv == 2 else \
                (' The tracker read L%d. Going above L3 takes two signs at once, such as rhetoric rising '
                 'since last week, several threads converging or other outlets confirming it, and this '
                 'scan showed only one.' % held_from) if lv == 3 else \
                (' The tracker read L%d, but going higher takes more confirmation than this scan showed.'
                 % held_from)
    return {'level': lv, 'label': label, 'meaning': gloss, 'sentence': first + second + third,
            'headline': headline[0] if headline else '', 'outlet': headline[1] if headline else ''}


def apply(result, tracker, ladder=None, level_keys=None, cap=None, now=None,
          floor=None, floor_reason='', floor_lifted=False, floor_lift_reason='', name=None,
          articles=None, act=None, leader_news=None):
    """Gate a tracker's final result in place and return it. Fails open."""
    if not isinstance(result, dict):
        return result
    try:
        keys = tuple(level_keys or LEVEL_KEYS)
        raw, present = _raw_level(result, keys)
        if raw is None:
            return result
        now = now or datetime.now(timezone.utc)
        threads = _threads(result, exclude=keys)
        try:
            import scan_health
            health = scan_health.assess(result, tracker, now, code=scan_health.code_of(sys._getframe(1)))
        except Exception:
            scan_health, health = None, {'state': 'unknown'}
        changed, week_ago = _changed_vs_week(tracker, raw, now,
                                             record=scan_health is None or scan_health.week_ago_fit(health, raw))
        trend_rising = _rising(result)
        changed_any = bool(changed) or (changed is None and trend_rising)
        corroborated = _corroborated(result)
        old_level, _ = decide(raw, threads, changed_any, corroborated, cap=cap)
        if not _confirmed(act):
            act = None
            if articles and old_level < min(raw, ACT_LEVEL):
                try:
                    import confirmed_act
                    act = confirmed_act.find(articles, str(tracker), now=now)
                except Exception as _act_err:
                    print('[Level Gate] %s: act check skipped (%s)' % (tracker, str(_act_err)[:80]))
        level, basis = decide(raw, threads, changed_any, corroborated, cap=cap, act=act)
        by_act = level > old_level
        if by_act:
            print('[Level Gate] %s: L%d stands on a confirmed act (without it L%d). %s' % (tracker, level, old_level, basis))
        floor_note = ''
        floor_applied = False
        if floor is not None:
            if floor_lifted:
                floor_note = ''
                basis += ' Wartime floor of L%d lifted: %s' % (int(floor), floor_lift_reason or 'negating news')
            elif level < int(floor):
                level = min(int(floor), max(raw, int(floor)))
                floor_applied = True
                floor_note = floor_reason or ('a standing condition holds it at L%d' % int(floor))
                basis = 'Held at its floor of L%d: %s.' % (int(floor), floor_note)
        leader, raised = None, False
        try:
            import leader_exit
            leader = leader_exit.check(str(tracker), articles if leader_news is None else leader_news, now=now, redis_get=_redis_get, redis_set=_redis_set)
        except Exception as _exit_err:
            print('[Level Gate] %s: leader check skipped (%s)' % (tracker, str(_exit_err)[:80]))
        if leader and leader['level'] > level:
            level, raised = leader['level'], True
            basis = 'Raised to L%d: %s' % (level, leader['say'])
            for k in present:
                v = _int(result.get(k))
                if v is not None and v != level and k in LEVEL_KEYS:
                    result[k] = level
            _relabel(result, level, ladder)
            print('[Level Gate] %s: L%d -> L%d. %s' % (tracker, raw, level, basis))
        elif level < raw or floor_applied:
            for k in present:
                v = _int(result.get(k))
                if v is not None and ((floor_applied and v != level) or (not floor_applied and v > level)):
                    result[k] = level
            _relabel(result, level, ladder)
            print('[Level Gate] %s: L%d -> L%d. %s' % (tracker, raw, level, basis))
        result['level_gate'] = {
            'version': __version__,
            'raw_level': raw,
            'level': level,
            'held': level < raw,
            'basis': basis,
            'threads_at_l2_plus': threads,
            'changed_vs_week': changed,
            'week_ago_level': week_ago,
            'trend_rising': trend_rising,
            'corroborated': corroborated,
            'confirmed_act': act,
            'held_by_act': by_act,
            'leader_exit': leader,
            'raised_by_leader_exit': raised,
            'floor': floor,
            'floor_applied': floor_applied,
            'floor_lifted': bool(floor is not None and floor_lifted),
            'checked_at': now.isoformat(),
        }
        try:                              # Dec 31 2026: measure three fixes; changes nothing
            import shadow_count
            try:
                import lead_story
                _lead = lead_story.pick(result, level)
            except Exception:
                _lead = None
            _shadow = shadow_count.gate(result, tracker, raw=raw, threads=threads, changed=changed_any,
                                        corroborated=corroborated, cap=cap, act=act, level=level,
                                        decide=decide, now=now, lead=_lead)
            if _shadow:
                result['level_gate']['shadow'] = _shadow
        except Exception as _sh_err:
            print('[Level Gate] %s: shadow count skipped (%s)' % (tracker, str(_sh_err)[:80]))
        result['level_explainer'] = dict(
            explain(tracker, level, basis, (by_act and _headline_of(act)) or _best_headline(result, level), name=name,
                    held_from=raw if level < raw else None, floor_note=floor_note, leader=leader),
            tracker=str(tracker))
        if leader:
            result['leader_exit'] = leader
            if leader['level'] == level:
                result['level_act'] = {'at': level, 'say': leader['say'] + ' ' + leader['why'], 'item': leader['item']}
        if scan_health is not None:
            result = scan_health.settle(result, tracker, health, level, present, now=now, name=name,
                                       floor=level if leader and leader['level'] == level and level >= 3 else floor)
    except Exception as e:
        try:
            print('[Level Gate] %s: skipped (%s)' % (tracker, str(e)[:80]))
        except Exception:
            pass
    try:                                  # Dec 31 2026: no "baseline" text at L3 or higher
        import baseline_text
        result = baseline_text.fix(result, tracker, name=name)
    except Exception:
        pass
    try:                                  # Dec 28 2026: the regional summary follows a level that moved
        import summary_refresh
        summary_refresh.scanned(tracker, _raw_level(result, tuple(level_keys or LEVEL_KEYS))[0])
    except Exception:
        pass
    return result
