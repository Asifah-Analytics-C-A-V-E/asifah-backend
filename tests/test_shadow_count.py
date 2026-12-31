"""Dec 31 2026: shadow counts for three proposed fixes (shadow_count.py v1.0.0,
level_gate.py v1.4.3, evidence_rules.py v1.1.1). Nothing in the shadow may change
a level. The same test on every backend."""
import copy
import os
import sys
import types
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import evidence_rules as ER  # noqa: E402
import level_gate as LG  # noqa: E402
import shadow_count as SC  # noqa: E402

LG._redis_get = lambda key: None
LG._redis_set = lambda *a, **k: True
NOW = datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc)

FAILS = []


def check(name, got, want):
    ok = got == want
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ': got %r, want %r' % (got, want)))
    if not ok:
        FAILS.append(name)


def strip_time(res):
    res = copy.deepcopy(res)
    res.get('level_gate', {}).pop('checked_at', None)
    res.get('level_gate', {}).pop('shadow', None)
    return res


def main():
    os.environ.pop('SHADOW_COUNT', None)
    os.environ['SHADOW_DATE_PAGES'] = '0'

    # 1. one key per outlet
    check('port and www', SC.outlet_key('www.naharnet.com:443'), 'naharnet')
    check('name', SC.outlet_key('Naharnet'), 'naharnet')
    check('scheme and path', SC.outlet_key('https://www.naharnet.com/stories/en/1'), 'naharnet')
    check('two-part ending', SC.outlet_key('bbc.co.uk'), 'bbc')
    check('subdomain', SC.outlet_key('english.aawsat.com'), 'aawsat')
    check('the and spaces', SC.outlet_key('The Times of Israel'), SC.outlet_key('timesofisrael.com'))
    check('language tag', SC.outlet_key('France24 (EN)'), 'france24')
    check('two papers stay two', len(SC.distinct(['The Jerusalem Post', "L'Orient Today"])), 2)
    check('one paper two ways', SC.merged(['naharnet', 'naharnet.com:443', 'jerusalem post']),
          [['naharnet', 'naharnet.com:443']])
    check('unknown left out', len(SC.distinct(['unknown', '', None])), 0)

    # 2. evidence_rules: the answer is unchanged, the shadow notes the difference
    SC.drain()
    hits = [{'level': 3, 'title': 'Israel strikes bus near Tripoli - Naharnet'},
            {'level': 3, 'title': 'Hezbollah says it had no weapons on bus', 'source': 'GDELT (eng)',
             'url': 'https://www.naharnet.com:443/stories/en/324761'}]
    check('hold: two names count as two today', ER.hold_to_evidence(3, hits), 3)
    notes = SC.drain()
    check('hold: shadow says one paper', [(n['kind'], n['level_now'], n['level_with_key']) for n in notes],
          [('hold', 3, 2)])
    hits2 = hits + [{'level': 3, 'title': 'IDF strikes bus - The Jerusalem Post'}]
    check('hold: a real second paper', ER.hold_to_evidence(3, hits2), 3)
    check('hold: no note when nothing changes', SC.drain(), [])
    arts = [{'title': 'Israeli drone strike hits bus in north Lebanon - Naharnet'},
            {'title': 'Israeli drone strike hits bus in north Lebanon', 'source': 'GDELT (eng)',
             'url': 'https://www.naharnet.com:443/stories/en/1'}]
    check('tripwire: two outlets today', len(ER.tripwire_outlets('drone strike', arts)), 2)
    check('tripwire: shadow note', [n['kind'] for n in SC.drain()], ['tripwire'])
    os.environ['SHADOW_COUNT'] = '0'
    ER.hold_to_evidence(3, hits)
    check('off switch: no note', SC.drain(), [])
    os.environ.pop('SHADOW_COUNT')

    # 3. level_gate: same level with the shadow on or off; the shadow says what the key would do
    def result():
        return {'theatre_level': 4, 'fronts': {'north': {'level': 4}, 'south': {'level': 3}},
                'tripwires': [{'id': 'strike', 'grade': 'corroborated', 'outlets': ['naharnet', 'naharnet.com:443']}]}
    on = LG.apply(result(), 'lebanon', now=NOW)
    os.environ['SHADOW_COUNT'] = '0'
    off = LG.apply(result(), 'lebanon', now=NOW)
    os.environ.pop('SHADOW_COUNT')
    check('gate: level the same with the shadow on and off', on['theatre_level'], off['theatre_level'])
    check('gate: everything else the same too', strip_time(on), strip_time(off))
    check('gate: no shadow when off', 'shadow' in off['level_gate'], False)
    sh = on['level_gate'].get('shadow') or {}
    check('gate: level now', sh.get('level_now'), 4)
    check('gate: with the key', (sh.get('outlet_key') or {}).get('gate_level_with_key'), 3)
    check('gate: joined names', (sh.get('outlet_key') or {}).get('joined'), [['naharnet', 'naharnet.com:443']])
    two = result()
    two['tripwires'][0]['outlets'] = ['naharnet', 'the jerusalem post']
    sh2 = LG.apply(two, 'lebanon', now=NOW)['level_gate']['shadow']['outlet_key']
    check('gate: two papers keep L4', sh2['gate_level_with_key'], 4)

    # 4. the page date
    pages = {'https://example.org/a': b'<meta property="article:published_time" content="2026-03-25T10:00:00Z">',
             'https://example.org/b': b'<meta property="article:published_time" content="2026-12-30T10:00:00Z">',
             'https://example.org/c': None}
    fake_reader = types.ModuleType('article_reader')
    fake_reader.can_open = lambda u: 'news.google.com' not in u
    fake_reader._fetch_html = lambda u, timeout=None: (pages.get(u), 200 if pages.get(u) else 'HTTP 404')

    class _Lock:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    fake_reader._PARSE_LOCK = _Lock()
    fake_date = types.ModuleType('htmldate')

    def find_date(body, original_date=True, outputformat='%Y-%m-%d'):
        s = body.decode() if isinstance(body, bytes) else body
        i = s.find('content="')
        return s[i + 9:i + 19] if i >= 0 else None
    fake_date.find_date = find_date
    real_reader = sys.modules.get('article_reader')
    real_date = sys.modules.get('htmldate')
    sys.modules['article_reader'], sys.modules['htmldate'] = fake_reader, fake_date
    try:
        SC._DATES.clear()
        got = SC.date_check([('lead story', {'title': 'Drones hit Estonian power plant', 'url': 'https://example.org/a'}),
                             ('confirmed act', {'title': 'New strike', 'url': 'https://example.org/b'}),
                             ('x', {'title': 'Missing page', 'url': 'https://example.org/c'}),
                             ('y', {'title': 'Google copy', 'url': 'https://news.google.com/rss/articles/CBMi'}),
                             ('z', {'title': 'No link'})], now=NOW, pages=5)
        check('date: old page', (got[0]['status'], got[0]['page_date']), ('old', '2026-03-25'))
        check('date: fresh page', got[1]['status'], 'fresh')
        check('date: page not read', got[2]['status'], 'page not read (HTTP 404)')
        check('date: google link not opened', got[3]['status'], 'google news link, not opened')
        check('date: no link', got[4]['status'], 'no link')
        SC._DATES.clear()
        lim = SC.date_check([('a', {'title': 'A', 'url': 'https://example.org/a'}),
                             ('b', {'title': 'B', 'url': 'https://example.org/b'})], now=NOW, pages=1)
        check('date: page limit', [x['status'] for x in lim], ['old', 'not read (page limit)'])
    finally:
        for name, mod in (('article_reader', real_reader), ('htmldate', real_date)):
            if mod is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = mod

    # 5. notes from an earlier scan are not counted
    SC.note('hold', level_now=3, level_with_key=2)
    SC._TL.items[-1]['_at'] -= 3600
    check('old notes dropped', SC.drain(), [])

    os.environ.pop('SHADOW_DATE_PAGES', None)
    print('%d failed' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
