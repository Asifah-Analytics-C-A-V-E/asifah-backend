"""
voice_levels.py -- Asifah Analytics -- ME backend
v1.0.0 -- 24 December 2026

THE HEADLINE MUST AGREE WITH THE LEVELS BESIDE IT.

Why this exists: on Dec 24 the Middle East page said "Lebanon newly up from L3
to L5" for hours after Lebanon had gone back to L3. The write-up is made at most
twice a day per region (cost cap), and only after a full GPI build, so nothing
could correct it until the next day.

What it does, when a page asks for a write-up:
  * compares the country levels at the time of writing with the levels in the
    regional summary that is already saved in Redis;
  * REGIONAL read: if the headline or the So What names a country whose level
    moved, or three or more countries moved at L3 or higher, the page gets a
    short read built from the current levels instead. If only the longer read
    names one, only that part and its watch items are replaced;
  * WORLD read: the words stay (they lead with events, not with levels) and the
    freshness line names the countries that moved.

What it never does: no scan, no feed, no call to Claude, no write to Redis. The
stored write-up is untouched, so it returns by itself if the level goes back.
Every function fails OPEN: on any problem the stored write-up is served as is.
"""

import re
import time
from datetime import datetime, timezone

__version__ = '1.0.0'

REGIONS = ('me', 'asia', 'europe', 'wha', 'africa')
BLUF_KEY = 'rhetoric:%s:regional_bluf'
MEMORY_KEY = 'regional_voice:memory'
CACHE_SEC = 120
MANY_MOVED = 3

# Names used in mid-sentence, and the other names a write-up may use.
NAMES = {
    'us': 'the United States', 'uk': 'the United Kingdom', 'uae': 'the UAE',
    'dprk': 'North Korea', 'drc': 'DR Congo', 'car': 'the Central African Republic',
    'cote_d_ivoire': "Côte d'Ivoire", 'turkey': 'Türkiye',
}
ALIASES = {
    'us': ('United States',), 'uk': ('United Kingdom', 'UK', 'Britain'),
    'uae': ('UAE', 'United Arab Emirates', 'Emirates'), 'turkey': ('Türkiye', 'Turkey'),
    'dprk': ('North Korea', 'DPRK'), 'drc': ('DR Congo', 'DRC', 'Democratic Republic of the Congo'),
    'car': ('Central African Republic',), 'cote_d_ivoire': ("Côte d'Ivoire", 'Ivory Coast'),
}
REGION_WORDS = {'me': 'the Middle East and North Africa', 'asia': 'Asia-Pacific', 'europe': 'Europe',
                'wha': 'the Western Hemisphere', 'africa': 'Africa'}
LABEL = 'Short read, built from the current tracker levels'

_cache = {}


def _rget(key):
    """One Redis read, kept two minutes so page views do not re-read it."""
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SEC:
        return hit[1]
    import gpi_voice as _gv
    val = _gv._rget(key)
    if val is not None:
        _cache[key] = (time.time(), val)
    return val


def _dt(iso):
    try:
        d = datetime.fromisoformat(str(iso).replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _name(th):
    return NAMES.get(th) or str(th).replace('_', ' ').title()


def _cap(t):
    return t[:1].upper() + t[1:]


def _join(items):
    items = list(items)
    return items[0] if len(items) == 1 else ', '.join(items[:-1]) + ' and ' + items[-1]


def _label(lv):
    try:
        from level_gate import PLATFORM_LADDER
        return PLATFORM_LADDER[lv][0].lower()
    except Exception:
        return ''


def levels_of(bluf):
    """{country id: whole-number level} from a regional summary."""
    out = {}
    for th, t in ((bluf or {}).get('theatre_summary') or {}).items():
        lv = (t or {}).get('level')
        if isinstance(lv, (int, float)) and not isinstance(lv, bool):
            out[th] = int(lv)
    return out


def _levels_then(region, rec):
    """Levels when the write-up was made: stored with a regional read (v1.0.0
    onward), or worked out from the level memory (older reads, the world read)."""
    then = rec.get('levels_at_write')
    if isinstance(then, dict) and then:
        return then, True
    written = _dt(rec.get('generated_at'))
    mem = ((_rget(MEMORY_KEY) or {}).get('regions') or {}).get(region) or {}
    out = {}
    for th, m in (mem.get('theatres') or {}).items():
        since = _dt(m.get('since'))
        lv = m.get('level') if (written and since and since <= written) else m.get('prev')
        if isinstance(lv, int):
            out[th] = lv
    return out, False


def moved(region, rec):
    """([{id, was, now}], summary, exact). Empty when the summary is older than
    the write-up, or either side cannot be read. Moves below L3 are left out:
    they come and go with news volume."""
    bluf = _rget(BLUF_KEY % region)
    written, built = _dt(rec.get('generated_at')), _dt((bluf or {}).get('generated_at'))
    if not (written and built and built > written):
        return [], bluf, False
    now = levels_of(bluf)
    then, exact = _levels_then(region, rec)
    out = [{'id': th, 'was': then[th], 'now': lv} for th, lv in now.items()
           if th in then and then[th] != lv and max(then[th], lv) >= 3]
    out.sort(key=lambda m: (-abs(m['now'] - m['was']), -max(m['now'], m['was']), m['id']))
    return out, bluf, exact


def _named(th, text):
    for nm in ALIASES.get(th) or (_name(th),):
        if re.search(r'(?<!\w)' + re.escape(nm) + r'(?!\w)', str(text or ''), re.I):
            return True
    return False


def _change_line(m, exact):
    line = '%s is now at L%d (%s)' % (_cap(_name(m['id'])), m['now'], _label(m['now']))
    if exact:
        line += ', %s from L%d' % ('up' if m['now'] > m['was'] else 'down', m['was'])
    return line + '.'


def _headline(region, levels):
    top = max(levels.values())
    where = REGION_WORDS.get(region, region)
    if top <= 1:
        return 'All countries tracked in %s are quiet, at L%d or lower' % (where, max(top, 1))
    at = sorted(_name(t) for t, lv in levels.items() if lv == top)
    who = _join(at) if len(at) <= 3 else '%d countries' % len(at)
    return '%s %s at the highest level in %s now: L%d, %s' % (
        _cap(who), 'is' if len(at) == 1 else 'are', where, top, _label(top))


def _listing(levels):
    parts = []
    for lv in sorted({v for v in levels.values() if v >= 2}, reverse=True):
        parts.append('L%d, %s: %s.' % (lv, _label(lv),
                                       _join(sorted(_cap(_name(t)) for t, v in levels.items() if v == lv))))
    quiet = sum(1 for v in levels.values() if v <= 1)
    if quiet:
        parts.append('%d %s at L1 or lower.' % (quiet, 'country is' if quiet == 1 else 'countries are'))
    return ' '.join(parts)


def current_region(region, rec):
    """The regional write-up as the page should show it now."""
    try:
        view = rec.get('view') or {}
        moves, bluf, exact = moved(region, rec)
        if not moves or not view:
            return rec
        top_text = '%s %s' % (view.get('headline') or '', view.get('so_what') or '')
        low_text = '%s %s' % (view.get('read') or '', ' '.join(view.get('watch') or []))
        in_top = [m for m in moves if _named(m['id'], top_text)]
        in_low = [m for m in moves if _named(m['id'], low_text)]
        if not in_top and not in_low and len(moves) < MANY_MOVED:
            return rec
        levels = levels_of(bluf)
        out, new = dict(rec), dict(view)
        gone = {m['id'] for m in moves}
        new['read'] = 'Current levels. ' + _listing(levels)
        new['watch'] = [w for w in (view.get('watch') or []) if not any(_named(t, w) for t in gone)]
        out['levels_moved'] = moves
        if in_top or len(moves) >= MANY_MOVED:
            say = (in_top + [m for m in moves if m not in in_top])[:3]
            new['headline'] = _headline(region, levels)
            new['so_what'] = ' '.join([_change_line(m, exact) for m in say]
                                      + ['%s changed after the last full read was written. The next full read '
                                         'comes with a scheduled update.'
                                         % ('This level' if len(say) == 1 else 'These levels')])
            out.update(label=LABEL, generated_at=bluf.get('generated_at'),
                       read_written_at=rec.get('generated_at'), rebuilt=True)
        out['view'] = new
        return out
    except Exception as e:
        print('[Voice levels] %s check skipped, stored read served: %s' % (region, str(e)[:120]))
        return rec


def world_note(rec, freshness):
    """The world read keeps its words; its freshness line names what moved."""
    try:
        text = ' '.join(str(p) for v in (rec.get('views') or {}).values() if isinstance(v, dict)
                        for p in (v.get('headline'), v.get('so_what'), v.get('read')))
        say = []
        for region in REGIONS:
            moves, _b, exact = moved(region, rec)
            say += [dict(m, exact=exact) for m in moves
                    if _named(m['id'], text)]
        if not say:
            return freshness
        say.sort(key=lambda m: (-abs(m['now'] - m['was']), -max(m['now'], m['was']), m['id']))
        bits = ['%s is now at L%d%s' % (_cap(_name(m['id'])), m['now'],
                                        ' (it was L%d)' % m['was'] if m['exact'] else '') for m in say[:3]]
        more = len(say) - 3
        plain = 'Some levels changed after this was written. ' + '. '.join(bits) + '.'
        if more > 0:
            plain += ' %d more changed.' % more
        return dict(freshness, state='stale', plain=plain + ' The regional pages show the current levels.')
    except Exception as e:
        print('[Voice levels] world check skipped: %s' % str(e)[:120])
        return freshness
