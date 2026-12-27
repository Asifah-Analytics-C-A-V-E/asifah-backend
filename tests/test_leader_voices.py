"""Dec 27 2026: who said what (leader_voices.py), what the market did that day
(leader_voices_api.py), and the shared Hormuz answer (hormuz_signal.py)."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import hormuz_signal as HZ  # noqa: E402
import leader_voices as LV  # noqa: E402
import leader_voices_api as API  # noqa: E402

STORE = {}
LV._get = lambda k: STORE.get(k)
LV._set = lambda k, v, ttl=0: STORE.__setitem__(k, v) or True
NOW = datetime(2026, 12, 27, 16, 0, tzinfo=timezone.utc)


def story(title, source='Google News', at=NOW, url='https://example.org/a'):
    return {'title': title, 'publishedAt': at.isoformat(), 'source': source, 'url': url}


# (voice, headline, does the headline say this speaker said it?)
SAID = [
    ('trump', 'European Gas Slumps as Trump Plays Down Prospect of Iran Strikes', True),
    ('trump', 'Trump: We may have to give Iran another hit. I am not sure', True),
    ('trump', "Oil will fall 'very fast', says Trump", True),
    ('trump', 'Trump on Truth Social says oil price too high', True),
    ('trump', 'Trump Says He Will Sign AI Chip Exports Control Bill Despite His Reservations', True),
    ('trump', 'China Considers Rare Earth Export Ban As Trump Declines To Comment', False),
    ('trump', 'House Unanimously Votes to Tighten Chip Export Restrictions', False),
    ('trump', 'Trump envoy Witkoff says Iran talks to resume', False),
    ('trump', 'Trump administration says tariffs to rise', False),
    ('trump', 'Senator says Trump will attack Iran', False),
    ('trump', 'Trump told to drop Iran plan by allies', False),
    ('trump', 'Trump is said to weigh Iran strike', False),
    ('trump', 'What Trump said about Iran', False),
    ('putin', 'Russia could halt gas to Europe now: Putin', True),
    ('putin', 'Kremlin says Putin to discuss gas with Xi', False),
    ('fed_chair', "Fed's Warsh says rate hikes may continue", True),
    ('fed_chair', 'Trump says Warsh should cut rates', False),
    ('fed_chair', 'Fed Chair Warsh warned by senators over rates', False),
    ('iran_guards', 'IRGC Navy Claims It Struck and Halted Three Tankers in Strait of Hormuz', True),
    ('iran_guards', 'No one else will be able to export oil either: Ghalibaf', True),
    ('iran_guards', 'Iran warns against Hormuz crossings without authorisation', True),
    ('iran_guards', 'US says Iran attacked tanker near Hormuz', False),
    ('iran_guards', 'UK envoy to Iran says oil talks stalled', False),
    ('houthis', 'Houthi military spokesman Yahya Saree says group hit Saudi gas plant', True),
    ('houthis', 'Israel strikes Houthis, says port hit', False),
    ('china_commerce', "China's commerce ministry spokesperson says rare earth export controls lawful", True),
    ('china_commerce', 'China threatens countermeasures over US chip Bill, but analysts say Beijing may bide its time', True),
    ('china_commerce', 'China weighs broader rare earth export curbs in showdown over US chip bill, sources say', False),
    ('china_commerce', "India's commerce ministry says chip exports up", False),
    ('china_commerce', 'Guinea bauxite output jumps 25%', False),
]


def test_only_the_speakers_own_words_count():
    for voice, title, want in SAID:
        assert bool(LV.read(voice, [story(title)], NOW)) is want, (voice, title)


def test_quotation_marks_only_round_quoted_words():
    q = LV.read('trump', [story('Trump says China chip bill "is a very bad deal for us" - Reuters')], NOW)[0]
    assert q['quote'] == 'is a very bad deal for us' and q['source'] == 'Reuters'
    plain = LV.read('trump', [story('Trump says China chip bill is a bad deal - Reuters')], NOW)[0]
    assert plain['quote'] is None
    two = LV.read('trump', [story('Trump says deal is close as Tehran insists "there are no talks" on Iran - AP')], NOW)[0]
    assert two['quote'] is None          # someone else may be the one quoted


def test_old_and_undated_stories_do_not_count():
    assert not LV.read('putin', [story('Putin says gas will flow', at=NOW - timedelta(days=8))], NOW)
    assert not LV.read('putin', [{'title': 'Putin says gas will flow', 'source': 'x'}], NOW)


def test_same_remark_is_one_row_with_its_outlets():
    rows = LV.read('putin', [story('Putin says Russia could stop gas flows to Europe - Reuters', url='u1'),
                             story('Russia could stop gas flows to Europe, says Putin - BBC', url='u2')], NOW)
    assert len(rows) == 1 and rows[0]['outlets'] == 2


def test_fed_feed_keeps_the_chair_only():
    xml = ('<rss><channel><item><title>Warsh, Opening Remarks</title><link>https://www.federalreserve.gov/w.htm</link>'
           '<pubDate>Sat, 26 Dec 2026 17:00:00 GMT</pubDate></item><item><title>Bowman, Outlook</title></item></channel></rss>')
    items = LV.fed_items(xml)
    assert len(items) == 1
    assert LV.read('fed_chair', items, NOW)[0]['headline'] == 'Speech: Opening Remarks'


# ── The market line ─────────────────────────────────────────────────────
def test_move_is_for_the_day_the_words_could_reach():
    STORE.clear()
    API.bank([('brent', '2026-12-22', 3.6, True), ('brent', '2026-12-23', -3.5, True), ('us10y', '2026-12-09', -8.0, True)], NOW)
    m = STORE[API.MOVES_KEY]
    noon = '2026-12-22T17:00:00+00:00'
    night = '2026-12-23T01:30:00+00:00'          # 8:30 PM in New York on Dec 22
    assert API.market_line('brent', noon, m, NOW)['text'] == 'Brent oil rose 3.6% on Dec 22.'
    assert API.market_line('brent', night, m, NOW)['text'] == 'Brent oil fell 3.5% on Dec 23, the next trading day.'
    assert API.market_line('us10y', '2026-12-09T20:00:00+00:00', m, NOW)['text'] == 'US 10-year government bond yield fell 0.08 points on Dec 9.'
    assert API.market_line('brent', noon, m, NOW)['note'] == API.NOTE


def test_no_price_is_no_line_and_a_weekend_waits():
    m = {'brent': {'2026-12-22': {'v': 3.6, 'final': True}}}
    assert API.market_line('brent', '2026-12-16T17:00:00+00:00', m, NOW) is None
    assert API.market_line('brent', '2026-12-27T15:00:00+00:00', m, NOW)['state'] == 'waiting'
    assert API.market_line(None, '2026-12-22T17:00:00+00:00', m, NOW) is None


def test_a_futures_roll_is_never_kept():
    STORE.clear()
    raw = {'brent': ([('2026-12-22', 93.9), ('2026-12-23', 90.65), ('2026-12-24', 88.45), ('2026-12-28', 89.0)], 'BZ=F', None),
           'wti': ([('2026-12-22', 89.0), ('2026-12-23', 86.0), ('2026-12-24', 85.8), ('2026-12-28', 86.4)], 'CL=F', None),
           'tnx': ([('2026-12-22', 4.55), ('2026-12-23', 4.50)], '^TNX', None)}
    API.bank_market_week(raw)
    b = STORE[API.MOVES_KEY]['brent']
    assert b['2026-12-23']['v'] == -3.46 and '2026-12-24' not in b and '2026-12-28' not in b
    assert STORE[API.MOVES_KEY]['us10y']['2026-12-23'] == {'v': -5.0, 'final': False}


def test_quiet_is_not_the_same_as_unread():
    STORE.clear()
    assert {v['state'] for v in API.build(now=NOW)['voices']} == {'unread'}
    LV.run('russia', [story('Snow in Moscow')])
    assert {v['id']: v['state'] for v in API.build(now=NOW)['voices']}['putin'] == 'quiet'


# ── Leader card on the Commodities page ─────────────────────────────────
def test_commodity_page_credits_the_right_person():
    import commodity_tracker as CT
    now = datetime.now(timezone.utc)
    CT.load_sparkline_cache = lambda: {}
    for t in ('Guinea bauxite output jumps 25% before export ban', 'Nasdaq ends over 1% lower as export curbs weigh on chips',
              "World's top bauxite producer considers export curbs to lift price"):
        assert CT.detect_leader_intervention(story(t, at=now)) is None, t
    hit = CT.detect_leader_intervention(story('Putin says Russia will halt exports of gasoline to protect oil supply - TASS', at=now))
    assert hit['speaker'] == 'Vladimir Putin' and hit['date'] == now.isoformat() and hit['source_title'] == 'TASS'
    assert CT.detect_leader_intervention(story('Putin says Russia will halt exports of oil', at=now - timedelta(days=30))) is None
    assert CT._match_commodity_in_text('price of a flight rises') != 'rice'
    names = ' '.join(CT.KNOWN_SPEAKERS)
    assert 'powell' not in names and 'ali khamenei' not in names.replace('mojtaba khamenei', '') and 'kevin warsh' in names


# ── One Hormuz answer ───────────────────────────────────────────────────
SHIPS = {'latest_date': '2026-12-20', 'avg_7d': 3.7, 'baseline_avg': 85.5, 'ratio_pct': 4}


def test_hormuz_is_on_when_few_ships_cross():
    r = HZ.read([], SHIPS, NOW)
    assert r['active'] and r['why'] == ['ships']
    assert r['text'].startswith('About 4 ships a day crossed the Strait of Hormuz in the week to Dec 20.')
    assert not HZ.read([], dict(SHIPS, ratio_pct=90, avg_7d=77), NOW)['active']
    assert not HZ.read([], dict(SHIPS, latest_date='2026-11-01'), NOW)['active']      # too old to use


def test_hormuz_needs_two_outlets_for_attacks():
    a = story('Two more ships attacked in Hormuz as Iran remains defiant - Al Jazeera')
    b = story("IRGC: four oil tankers explode near Strait of Hormuz - Press TV")
    assert not HZ.read([a], {}, NOW)['active']
    assert HZ.read([a, b], {}, NOW)['why'] == ['attacks']
    for t in ('Iran threatens to attack ships in Hormuz - A', 'Ships could be hit in Hormuz - B', 'Insurers lift premiums after Hormuz ship attack - C'):
        assert not HZ.attacks([story(t)], NOW), t


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
