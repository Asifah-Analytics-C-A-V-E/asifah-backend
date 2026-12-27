"""python tests/test_whole_words.py  --  a commodity counts when its word stands alone."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import commodity_tracker as ct


def goods(title, desc=''):
    a = {'title': title, 'description': desc, 'source': {'name': 'x'}, 'url': 'https://example.com'}
    return {s['commodity'] for s in ct.analyze_article_commodity(a)['signals']}


def test_part_of_another_word():
    assert goods('Global prices ease as traders eye the holidays') == set()
    assert 'rice' not in goods('Copper price falls') and 'copper' in goods('Copper price falls')
    assert 'lithium' not in goods('Food security is a priority - Coalition For A Prosperous America')
    assert 'gold' not in goods('Goldman cuts its forecast')
    assert goods('The noisiest London Underground journeys, measured') == set()


def test_letters_inside_a_link():
    link = '<a href="https://news.google.com/rss/articles/CBMihAFBVVlngHpqDapRice9gcl?oc=5">The noisiest journeys</a>&nbsp;<font color="#6f6f6f">FT</font>'
    assert goods('The noisiest journeys', link) == set()
    assert goods('The noisiest journeys', 'see https://news.google.com/x/lng/rice') == set()
    assert goods('Quiet day', '<a href="https://x.com/1">India lifts its rice export ban</a>') == {'rice'}


def test_forms_that_still_count():
    for text, good in (('India lifts its rice export ban', 'rice'), ('Non-basmati shipments resume', 'rice'), ('Rice: what to know', 'rice'),
                       ('LNG-fuelled ships order book grows', 'natural_gas'), ("Qatar's LNG output", 'natural_gas'), ('LNG', 'natural_gas'),
                       ('Chinese chipmakers seek exemption', 'semiconductors'), ('Microchips smuggled in fish crates', 'semiconductors'),
                       ('Nvidia chips blocked', 'semiconductors'), ('TSMC to build a third plant', 'semiconductors'), ('Rival 3nm node delayed', 'semiconductors'),
                       ('Goldfields shut after attack', 'gold'), ('Coalmine collapse in Shanxi', 'coal'), ('Sugarcane growers strike', 'sugar'),
                       ('Diamonds from Botswana', 'diamonds'), ('Fertilizers held at the border', 'potash'), ('OPEC+ agrees a cut', 'oil'),
                       ('Copper, gold and silver rally', 'silver'), ('Газпром остановил поставки', 'natural_gas'), ('природный газ дорожает', 'natural_gas'),
                       ('中国天然气进口', 'natural_gas'), ('中国锂电池出口', 'lithium'), ('Precio del litio sube en Chile', 'lithium')):
        assert good in goods(text), (text, good)


def test_every_search_word_finds_itself():
    for cid, words in ct.COMMODITY_KEYWORDS.items():
        for k in words:
            for text in ('News: %s today' % k, k, '"%s"' % k, '(%s),' % k):
                assert cid in goods(text), (cid, k, text)


def test_never_finds_more_than_before():
    import random
    rnd, words = random.Random(3), [w for v in ct.COMMODITY_KEYWORDS.values() for w in v]
    bits = words + ['price', 'coalition', 'goldman', 'buckwheat', 'platform', 'mapping', 'chipotle', 'uncoalesced']
    for _ in range(1500):
        t = ' '.join(rnd.choice(bits) + rnd.choice(('', 's', 'es', 'makers', '-led', 'x')) for _ in range(4))
        old = {c for c, v in ct.COMMODITY_KEYWORDS.items() if any(k.lower() in t.lower() for k in v)}
        assert goods(t) <= old, t


if __name__ == '__main__':
    for name, f in list(globals().items()):
        if name.startswith('test_'):
            f()
    print('ok')
