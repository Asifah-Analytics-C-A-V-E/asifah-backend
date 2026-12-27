"""python tests/test_whole_words.py  --  the strict count that runs beside the live commodity rule."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import commodity_tracker as ct


def a(title, desc=''):
    return {'title': title, 'description': desc, 'source': {'name': 'x'}, 'url': 'https://example.com'}


def test_words():
    n = ct._strictly_about
    assert not n(a('Oil price falls as traders eye OPEC'), 'rice') and n(a('India lifts rice export ban'), 'rice')
    assert not n(a('Fed holds rates', '<a href="https://news.google.com/rss/articles/CBMirice9rice">Fed holds rates</a>'), 'rice')
    assert n(a('Copper miners strike in Chile'), 'copper') and n(a('Nvidia chips blocked'), 'semiconductors')
    assert not n(a('Goldman cuts its forecast'), 'gold') and n(a('Gold hits a record'), 'gold')
    for cid, words in ct.COMMODITY_KEYWORDS.items():
        for k in words:
            assert n(a('News: %s today' % k), cid), (cid, k)


def test_log_only():
    goods, countries = ct._log_whole_word_check({'rice': 50, 'oil': 60}, {'india': 45}, [('rice', 0.7, [('india', 1.0)])] * 10 + [('oil', 1.0, [('india', 1.0)])] * 60)
    assert round(goods['rice'], 1) == 7.0 and goods['oil'] == 60 and round(countries['india'], 1) == 67.0


if __name__ == '__main__':
    test_words()
    test_log_only()
    print('ok')
