"""python tests/test_kept_searches.py  --  a refused search keeps its last stories, with their date, for a day."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import commodity_tracker as ct
import kept_searches as ks

NOW = datetime(2026, 12, 27, 17, 30, tzinfo=timezone.utc)
LINK = '<a href="https://news.google.com/rss/articles/CBMiRice?oc=5" target="_blank">%s</a>&nbsp;&nbsp;<font color="#6f6f6f">Reuters</font>'
FEEDS = {'Potash News': 'https://news.google.com/rss/search?q=potash+OR+nutrien&hl=en',
         'Phosphate News': 'https://news.google.com/rss/search?q=phosphate+OR+phosphate+rock&hl=en'}


def story(title, feed):
    d = LINK % title
    return {'title': title, 'description': d, 'content': d, 'url': 'https://x.com/1', 'publishedAt': '2026-12-26T10:00:00+00:00',
            'source': {'name': feed}, 'feed_type': 'commodity_rss'}


class Store:
    def __init__(self, value=None, broken=False):
        self.value, self.broken, self.saves = value, broken, 0

    def load(self):
        if self.broken:
            raise RuntimeError('down')
        return self.value

    def save(self, v):
        self.value, self.saves = v, self.saves + 1


def tidy(d):
    return ' '.join(ct._readable(d).split())


def scan(store, potash, phosphate, now=NOW):
    return ks.stand_in({'Potash News': potash, 'Phosphate News': phosphate}, store.load, store.save, now, tidy)


POTASH = [story('Potash prices rise', 'Potash News')]
PHOS = [story('Morocco phosphate exports fall', 'Phosphate News'), story('Phosphate rock tightens', 'Phosphate News')]


def score(stories):
    hits = [s for a in stories for s in ct.analyze_article_commodity(a)['signals']]
    return {c: sum(s['weight'] for s in hits if s['commodity'] == c) for c in {s['commodity'] for s in hits}}


def test_refused_search_scores_as_if_read():
    st = Store()
    before, failed = scan(st, POTASH, PHOS)
    assert failed == {} and before == POTASH + PHOS
    after, failed = scan(st, POTASH, None, NOW + timedelta(hours=4))
    assert failed == {'Phosphate News': NOW.isoformat()}
    assert score(after) == score(before) and score(after)['phosphate'] == 2
    assert [a['publishedAt'] for a in after] == [a['publishedAt'] for a in before]


def test_date_stays_and_runs_out():
    st = Store()
    scan(st, POTASH, PHOS)
    for h in (6, 12, 18, 24):         # refused again and again: the date must not creep forward
        _, failed = scan(st, POTASH, None, NOW + timedelta(hours=h))
        assert failed == {'Phosphate News': NOW.isoformat()}, h
    out, failed = scan(st, POTASH, None, NOW + timedelta(hours=24, minutes=1))
    assert failed == {'Phosphate News': None} and out == POTASH and 'Phosphate News' not in st.value


def test_quiet_is_not_failed():
    st = Store()
    scan(st, POTASH, PHOS)
    out, failed = scan(st, POTASH, [], NOW + timedelta(hours=4))     # read, and nothing there
    assert failed == {} and out == POTASH and st.value['Phosphate News']['stories'] == []


def test_store_down():
    st = Store(broken=True)
    out, failed = scan(st, POTASH, None)
    assert out == POTASH and failed == {'Phosphate News': None} and st.saves == 0
    assert scan(st, POTASH, PHOS)[1] == {} and st.saves == 1


def test_bad_record():
    for bad in ({'Phosphate News': {}}, {'Phosphate News': {'read_at': 'x', 'stories': []}},
                {'Phosphate News': {'read_at': (NOW + timedelta(hours=1)).isoformat(), 'stories': []}}):
        assert scan(Store(bad), POTASH, None)[1] == {'Phosphate News': None}


def test_notes():
    a, b = NOW.isoformat(), (NOW - timedelta(hours=4)).isoformat()
    n = ks.notes({'Phosphate News': a}, FEEDS, ct._goods_named)
    assert n == {'phosphate': {'searches': ['Phosphate News'], 'stories_from': a}}
    real = ct.COMMODITY_RSS_FEEDS
    n = ks.notes({'Bauxite & Alumina': None, 'Cobalt News': a, 'Battery Metals News': b}, real, ct._goods_named)
    assert n['bauxite']['stories_from'] is None and n['cobalt']['stories_from'] == b
    assert ks.notes({'Cobalt News': None, 'Battery Metals News': b}, real, ct._goods_named)['cobalt']['stories_from'] is None
    assert ks.notes({}, real, ct._goods_named) == {}


def test_fetch_tells_failed_from_empty():
    class R:
        def __init__(self, code, body=b''):
            self.status_code, self.content = code, body
    real = ct.requests.get
    try:
        for reply, want in ((R(429), None), (R(200, b'<html>sorry'), None), (R(200, b'<rss><channel/></rss>'), [])):
            ct.requests.get = lambda *a, **k: reply
            assert ct.fetch_commodity_rss('x', 'https://x.com') == want
    finally:
        ct.requests.get = real


if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
