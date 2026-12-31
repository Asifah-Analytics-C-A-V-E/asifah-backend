"""
evidence_rules.py -- Asifah Analytics -- v1.1.0 (24 December 2026)
The same file on the Middle East and Europe backends.

ONLY FRESH NEWS SETS A LEVEL, AND L3 OR HIGHER NEEDS TWO OUTLETS
These are the rules the Africa and Asia backends already use (Asia #33,
asia_signal_matcher.py v1.1.0), lifted out unchanged so the Middle East and
Europe trackers measure the same way:
  fresh_url()        a Google News search asks for this week only (when:7d)
  fresh()            stories older than the scan window are dropped before
                     scoring (recency_gate.filter_recent, copied unchanged)
  phrase_in()        whole words, not fragments ("isis" is not in "crisis")
  tripwire_outlets() a tripwire phrase forces a level only with 2+ outlets,
                     and last year's event does not count as this year's
  hold_to_evidence() volume tops out at L2; L3+ needs two outlets at that level
  corroborated_level() the same rule for a {outlet: level} map
  headline_of()      v1.1.0: the headline without the publisher's name, so an
                     outlet's name never puts a story on a country (Asia #37,
                     asia_signal_matcher.py v1.2.0, copied word for word)
  match_text()       v1.1.0: the text a level is set from -- headline without
                     the publisher, plus the description with the publisher's
                     name taken out of it too. Outlets are still counted by
                     outlet_of(), which reads the publisher's name.
  v1.1.1 (31 December 2026): tripwire_outlets() and hold_to_evidence() also
                     work out, in the shadow only, what they would return if one
                     paper read two ways counted once (shadow_count.py). What
                     they return does not change.

No network calls, no Redis, no cost.
"""

import re
from urllib.parse import urlparse

__version__ = '1.1.1'

SCAN_WINDOW_DAYS = 7
_ASCII_ONLY = re.compile(r'^[\x00-\x7f]+$')
_PHRASE_RX = {}


def phrase_in(phrase, text):
    """True when `phrase` appears in lower-cased `text` as words, not as a
    fragment. The last word may carry an ending when it is long enough to be
    safe ('pakistan' finds 'pakistani'); a short one must stand alone ('pla'
    does not find 'place'). Other scripts match as written."""
    if not phrase:
        return False
    if not _ASCII_ONLY.match(phrase):
        return phrase in text
    rx = _PHRASE_RX.get(phrase)
    if rx is None:
        last = re.split(r'[^a-z0-9]+', phrase.strip())[-1]
        tail = '' if len(last) >= 5 else r"(?:s|ian|ians)?(?![a-z0-9])" if len(last) == 4 else r'(?![a-z0-9])'
        rx = re.compile(r'(?<![a-z0-9])' + re.escape(phrase) + tail)
        _PHRASE_RX[phrase] = rx
    return bool(rx.search(text))


# A tracker's phrase list ('north korea fired', 'pakistan airstrike afghan') was
# read letter for letter, and headlines are never written that way. loose_in()
# asks for the same words, in any order and with their usual endings, inside ONE
# headline or sentence. Phrases that turn on a small word (no, not, without)
# stay literal.


def fresh_url(url, days=SCAN_WINDOW_DAYS):
    """A Google News search URL that asks for this week only. Google sorts by
    relevance, so without it most of the 15 to 20 items read are months old.
    Same number of fetches."""
    m = re.match(r'(https?://news\.google\.com/rss/search\?(?:[^#]*&)?q=)([^&#]*)(.*)$', str(url or ''))
    if not m or 'when:' in m.group(2) or 'when%3A' in m.group(2):
        return url
    return '%s%s+when:%dd%s' % (m.group(1), m.group(2), days, m.group(3))


def fresh(articles, tracker, days=SCAN_WINDOW_DAYS):
    """(articles inside the window, stats). recency_gate.filter_recent, the
    shared rule: older than the window plus a day is dropped, undated is kept
    and counted. Fails open."""
    try:
        from recency_gate import filter_recent
        for a in articles:
            if not a.get('published'):
                a['published'] = str(a.get('publishedAt') or '')
        kept, stats = filter_recent(articles, days)
        print('[%s] recency gate: %d kept, %d too old, %d undated' % (
            tracker, stats['kept'], stats['dropped_stale'], stats['undated_kept']))
        return kept, stats
    except Exception as e:
        return articles, {'error': 'recency gate failed open: %s' % str(e)[:100]}


def _past_event(phrase, text, now=None):
    """The text tells of an earlier year: an anniversary, or a named drill with
    last year's date on it ('Justice Mission 2025')."""
    from datetime import datetime, timezone
    year = (now or datetime.now(timezone.utc)).year
    try:
        from tracker_discipline import historical
        if historical(text):
            return True
    except Exception:
        pass
    for m in re.finditer(re.escape(phrase) + r"[\s\-'\u2019\u201d\"]*(?:exercises?|drills?)?[\s\-]*(20\d\d)", text):
        if int(m.group(1)) < year:
            return True
    return bool(re.search(r'\b%d\s+%s' % (year - 1, re.escape(phrase)), text))


def tripwire_outlets(phrase, articles, fold=None):
    """The outlets carrying a tripwire phrase as this week's news. The phrase
    may force a level only when there are two or more of them. v1.1.0: read
    from match_text(), so the publisher's name is not part of the story."""
    fold = fold or (lambda t: (t or '').lower())
    want, out = fold(phrase), set()
    for a in articles:
        text = fold(match_text(a))
        if phrase_in(want, text) and not _past_event(want, text):
            out.add(outlet_of(a))
    out.discard('unknown')
    _shadow_tripwire(phrase, out)
    return out


def _shadow_tripwire(phrase, outlets):
    """Shadow only: note a tripwire that has two outlets now but one paper under the key."""
    try:
        import shadow_count
        if len(outlets) >= 2 and len(shadow_count.distinct(outlets)) < 2:
            shadow_count.note('tripwire', phrase=str(phrase)[:60], outlets=sorted(outlets)[:6])
    except Exception:
        pass


def hold_to_evidence(level, hits, tripwire=False):
    """Hold a summed level to what the stories say (the house rule: volume tops
    out at L2, and L3 or higher needs two outlets at that level).
    hits: every scored story, each with 'level', 'title' and 'source'."""
    out = _hold(level, hits, tripwire, outlet_of)
    if level > 2:
        try:                                   # v1.1.1: shadow only, the return value is unchanged
            import shadow_count
            if shadow_count.enabled():
                new = _hold(level, hits, tripwire, lambda h: shadow_count.outlet_key(outlet_of(h)) or outlet_of(h))
                if new != out:
                    shadow_count.note('hold', level_now=out, level_with_key=new,
                                      outlets=sorted({outlet_of(h) for h in hits if (h.get('level') or 0) >= 3})[:6])
        except Exception:
            pass
    return out


def _hold(level, hits, tripwire, name_of):
    if level <= 2:
        return min(level, max([h.get('level') or 0 for h in hits] + [0])) if hits else level
    for lv in range(level, 2, -1):
        if len({name_of(h) for h in hits if (h.get('level') or 0) >= lv}) >= 2:
            return lv
    return max(4 if tripwire else 0, min(2, max([h.get('level') or 0 for h in hits] + [0])))


def outlet_of(a):
    title = str(a.get('title') or '')
    if ' - ' in title:
        tail = title.rsplit(' - ', 1)[1].strip()
        if 0 < len(tail) <= 60:
            return tail.lower()
    src = a.get('source')
    if isinstance(src, dict):
        src = src.get('name')
    src = str(src or '').strip()
    if src and not src.lower().startswith(('gnews:', 'googlenews', 'gdelt')):
        return src.lower()
    host = urlparse(str(a.get('url') or '')).netloc.lower().replace('www.', '')
    return host or 'unknown'


def headline_of(a):
    """The headline without the publisher's name: "US, China extend trade truce -
    Pajhwok Afghan News" says nothing about Afghanistan."""
    title = str(a.get('title') or '')
    if ' - ' in title:
        head, tail = title.rsplit(' - ', 1)
        if head.strip() and 0 < len(tail.strip()) <= 60:
            return head
    return title


def match_text(a, fields=('description',)):
    """The text a level is set from: headline_of(a) plus the description (or the
    other `fields` named). Feeds repeat the publisher after the headline in the
    body, so the publisher's name is taken out of the body too. Tags and links
    are dropped. Not lower-cased: callers fold it as they already do."""
    head, full = headline_of(a), str(a.get('title') or '')
    body = re.sub(r'<[^>]+>|https?://\S+', ' ', ' '.join(str(a.get(f) or '') for f in fields))
    if head != full:
        body = body.replace(full.rsplit(' - ', 1)[1].strip(), ' ')
    return re.sub(r'<[^>]+>|https?://\S+', ' ', head) + ' ' + body


def corroborated_level(levels_by_outlet):
    for L in range(5, 0, -1):
        n = sum(1 for v in levels_by_outlet.values() if v >= L)
        if n >= (2 if L >= 3 else 1):
            return L
    return 0
