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


def test_a_search_or_a_feed_is_never_shown_as_the_outlet():
    gn = 'https://news.google.com/rss/articles/x'
    assert LV.headline(story('IRGC claims two tankers hit mines near Hormuz - Rudaw', 'Khamenei+statement+when:7d', url=gn))[1] == 'Rudaw'
    assert LV.headline(story('Two violating oil tankers blast in Hormuz', 'RSS', url='https://en.mehrnews.com/news/1'))[1] == 'en.mehrnews.com'
    assert LV.headline(story('Trump says oil will fall fast', 'Trump+Iran+when:7d', url=gn))[1] == 'Source not named'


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


def test_last_look_at_each_row():
    # Real rows from the first live day, Dec 27 2026.
    t = API.tidy
    assert t({'topic': 'trump_on_iran', 'headline': "Iran, his watches and 'Home Alone 2.' What Trump told kids and service members on Christmas Eve", 'quote': 'Home Alone 2', 'source': 'AP News'}) is None
    assert t({'topic': 'iran_hormuz', 'headline': 'Iranian Guards Say Two Tankers Catch Fire After Hitting Mines in Hormuz: how 28 outlets framed it', 'source': 'NewsCord'}) is None
    assert t({'topic': 'houthi_shipping', 'headline': 'Saudi Arabia Kills Civilians Across Yemen, Yahya Saree Says: 8 outlets compared', 'source': 'NewsCord'}) is None
    assert t({'topic': 'houthi_shipping', 'headline': 'Iran-backed Houthis Say Saudi Strikes Hit Presidential Palace, Power Plant in Sanaa', 'source': 'Arab Times'}) is None
    for keep in ("Yemen's Houthis claim new attacks against Saudi Arabia", 'Houthis threaten Saudi ports after air strike hits fuel vessel',
                 "Yemen's Ras Isa port hit in air attack, Houthis say two killed in Saudi strike"):
        assert t({'topic': 'houthi_shipping', 'headline': keep, 'source': 'x'})['headline'] == keep
    r = t({'topic': 'iran_hormuz', 'headline': 'Two tankers suffer explosions in Hormuz; IRGC Navy warns against unauthorized passage', 'source': 'GDELT (eng)', 'url': 'https://www.presstv.co.uk/Detail/1'})
    assert r['source'] == 'presstv.co.uk'
    r = t({'topic': 'iran_hormuz', 'headline': 'Iran’s Revolutionary Guards Say They Destroyed US Unmanned Vessel in Strait of Hormuz - ASHARQ AL-AWSAT English', 'source': 'Source not named'})
    assert r['source'] == 'ASHARQ AL-AWSAT English' and r['headline'].endswith('Hormuz')
    g = 'https://news.google.com/rss/articles/x'
    for head, feed, outlet in (("Trump says he'll sign chip export control bill that Congress passed unanimously - ABC News - Breaking News, Latest News and Videos", 'Semiconductor Supply', 'ABC News'),
                               ('Trump says he’ll sign chip export bill, but ‘details’ are up to him - The Hill', 'Semiconductor Supply', 'The Hill'),
                               ("Rare Earth Stocks Jump As China Vows Payback For Chip Law - Investor's Business Daily", 'China REE', "Investor's Business Daily")):
        r = t({'topic': 'trump_on_china', 'headline': head, 'source': feed, 'url': g})
        assert r['source'] == outlet and r['headline'] == head.split(' - ')[0], r
    assert t({'topic': 'trump_on_iran', 'headline': 'After "great meeting" with Eisenkot, Trump tells Axios Iran strikes "not urgent"', 'source': 'Axios', 'url': 'https://www.axios.com/x'})['source'] == 'Axios'
    long = '❗️IRGC warns US AI hubs and Gulf oil flows face ruin ' + 'if war restarts ' * 20
    r = t({'topic': 'iran_hormuz', 'headline': long[:220], 'source': 'Telegram @x'})
    assert r['headline'].startswith('IRGC warns') and r['headline'].endswith('…')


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


# A ship was hit, seized or burning. Many are real headlines from Dec 21 to 27 2026.
SHIP_HURT = [
    'Two tankers explode after hitting mines in Strait of Hormuz',
    'Tanker ablaze in Hormuz after blast',
    'Iran seizes tanker in Hormuz',
    'Drone hits cargo ship in Hormuz',
    'Vessel damaged by missile near Strait of Hormuz',
    'Two violating oil tankers blast in Hormuz after hitting mines',
    'Iran’s IRGC claims two oil tankers involved in ship-to-ship transfers ‘hit mines’ near Hormuz',
    'Iran Army reports more tanker blasts in Strait of Hormuz',
    'IRGC Navy Claims It Struck and Halted Three Tankers in Strait of Hormuz',
    'Two more ships attacked in Hormuz as Iran remains defiant',
    'IRGC: four oil tankers explode near Strait of Hormuz',
    'Two more oil tankers explode on naval mines near the Strait of Hormuz',
    'US warns shippers after tanker hit in Hormuz',
    'Oil jumps as LNG carrier struck near Hormuz',
    'Iran attacks two Greek-owned tankers in Strait of Hormuz',
    "Iran's navy seizes oil tanker in Hormuz",
    'Iran denies role as tanker burns off Hormuz',
    'Attacks on ships in Hormuz leave three dead',
    'IRGC boats fire on container ship in Strait of Hormuz, UKMTO says',
    'Tanker sinks in Strait of Hormuz',
    'Ships attacked near Hormuz, two crew missing',
    'Two tankers were hit by drones in the Strait of Hormuz',
    'IRGC reports explosions aboard two more tankers in Strait of Hormuz',
    'Iran Says Four ‘Violating’ Oil Tankers Explode After Hitting Mines In Hormuz Strait',
    "Iran says 4 'violating' oil tankers explode after hitting mines in the Strait of Hormuz",
    'Four vessels struck off Iraq and in Strait of Hormuz',
    'US-Iran escalation shatters fragile Hormuz recovery after missile strike on tankers',
    "Strait of Hormuz Latest: Two More Ships Struck and Set Ablaze as Attacks Choke World's Vital Oil Route",
    'Strait of Hormuz Latest News Update: Iran Claims Tankers Ablaze After Mine Strikes as Oil Holds Near $90',
    'Strait of Hormuz Latest News Update: Mine Blasts Set Tankers Ablaze as Iraq Sends Team to Tehran Over Attacks',
    'Iran keeps up pressure hitting another tanker as US asserts Hormuz is open',
    'Oil tanker on fire in Strait of Hormuz, UK navy agency says',
    'Projectile strikes bulk carrier in Strait of Hormuz',
    'Iranian forces board tanker in Hormuz, UKMTO says',
    'Three sailors killed as tanker struck in Hormuz',
    'Maersk container ship hit by drone in Strait of Hormuz',
    'Iran’s Guards seize South Korean tanker in Hormuz',
    'Brent climbs 3% after two ships hit in Hormuz',
    'Explosion rocks tanker in Strait of Hormuz',
    'Mine hits tanker in Strait of Hormuz',
    'Iran says it fired on tanker that ignored warnings in Hormuz',
    'Hormuz: tanker struck by missile, crew safe',
    'US seizes Iranian tanker near Hormuz',
    'Freighter sinks after mine blast in Hormuz',
    'Iran missile hits LNG tanker in Hormuz',
]
# A ship and a missile in one headline, and no trade ship was touched. Or old, planned, denied or stopped.
NO_SHIP_HURT = [
    'Oil tankers avoid Hormuz as missiles fly',
    'Oil tankers avoid Hormuz over drones',
    'US strikes Iranian missile sites near Hormuz as ships wait',
    'Iran strikes back as tankers queue at Hormuz',
    'Tankers carry on through Hormuz despite missile strikes on Iran',
    'Ship insurers hit by Hormuz crisis',
    'Iranian warships hit by US strikes near Hormuz',
    'Tanker seized in Hormuz last month returns home',
    'Two years after Iran seized tanker in Hormuz, crew speak',
    'Iran seized a tanker in Hormuz in June: what we know',
    'How tankers were hit in Hormuz',
    'Tankers hit record rates as Hormuz stays shut',
    'Iran threatens to attack ships in Hormuz',
    'Ships could be hit in Hormuz',
    'Insurers lift premiums after Hormuz ship attack',
    'Iran releases seized tanker in Hormuz',
    'Iranian navy ships hit in US strike near Hormuz',
    'US hits Iranian vessels near Hormuz',
    'Tanker hit in Red Sea as Hormuz stays shut',
    '8 US-Escorted Tankers Hit? IRGC Mines Trap Oil Tankers In New Hormuz Explosions',
    'Iran denies it hit tanker in Hormuz',
    'Shipping stocks hit as Hormuz tanker traffic stalls',
    'US aircraft carrier near Hormuz hit by drone, Iran claims',
    'Iran fires missiles near ships in Hormuz',
    'Drones shot down near tankers in Hormuz',
    'US strikes on Iran leave tankers stranded at Hormuz',
    'Iran strikes deal to let tankers through Hormuz',
    'Tankers hit by delays in Hormuz',
    'China-bound tankers hit by sanctions in Hormuz',
    'Iran targets oil revenue as tankers cross Hormuz',
    'Trump: any attack on ships in Hormuz will be answered',
    'Oil prices strike new high; tanker traffic in Hormuz halts',
    "Israel strikes Iran's ports, tankers wait near Hormuz",
    'Iran drone strike on US base as ship crosses Hormuz',
    'Oil Tankers Keep Sailing Through Hormuz Despite Attacks',
    'Tankers Fear Hormuz Transits as Iran Stops Vessels',
    'Three Chinese tankers U-turn in Hormuz as risks remain high',
    'Tankers navigate Strait of Hormuz despite threats from Iran’s Revolutionary Guard',
    'Iran strikes back at US over tankers in Hormuz',
    "US attacks Iran's mines and drones near Hormuz, ships told to wait",
    'Missiles hit Bandar Abbas port near Hormuz, tankers unharmed',
    'Iran attacks US base after Hormuz ship talks fail',
    'Hormuz crisis hits ship owners',
    'Iran attack hits ship crew pay in Hormuz',
    'Iran fires on US drone near ships in Hormuz',
    'IRGC drills target mock ship in Hormuz',
    'No ships hit in Hormuz today, says US navy',
    'Iran frees ship seized in Hormuz',
    'Shipowners struck by Hormuz closure',
    'US seizes on tanker data to press Iran on Hormuz',
    'Iran hits out at US tanker escorts in Hormuz',
    'US navy sinks Iranian speedboats in Hormuz',
    'Iran drones hit UAE port as ships leave Hormuz',
    'Hit by drones, Iran port near Hormuz halts tanker loading',
    'Tankers turn back from Hormuz after mines found',
    'US destroys mines in Hormuz so ships can pass',
    'India tankers cross Hormuz safely after strikes',
    "Iran strikes US ships' supply base near Hormuz",
    'Record number of tankers cross Hormuz',
    'Iran and Oman agree ship toll in Hormuz',
    'US Navy ship attacked in Hormuz by Iranian boats',
    'Tanker market hit as Hormuz reopens',
    'Tanker rates hit $400,000 as Hormuz risk grows',
    'Iran ready to attack ships in Hormuz, commander says',
    'US says it stopped Iranian attack on tanker in Hormuz',
    'Iran strikes near Hormuz: ships rerouted',
    'Missile strikes near ships in Hormuz raise alarm',
    'Oil tanker crews strike over Hormuz danger pay',
    'China tanker passes Hormuz under fire from critics',
]


def test_the_ship_must_be_what_was_hit():
    for t in SHIP_HURT:
        assert HZ.ship_hurt(t, NOW), t
    for t in NO_SHIP_HURT:
        assert not HZ.ship_hurt(t, NOW), t


def test_hormuz_needs_two_outlets_for_attacks():
    a = story('Two more ships attacked in Hormuz as Iran remains defiant - Al Jazeera')
    b = story('Two violating oil tankers blast in Hormuz after hitting mines', 'RSS', url='https://en.mehrnews.com/news/1')
    post = story('Two more oil tankers explode on naval mines near the Strait of Hormuz', 'Telegram @SomeChannel', url='https://t.me/x/1')
    twin = story('Tanker ablaze in Hormuz after blast - Al Jazeera English')
    assert not HZ.read([a, post, twin], {}, NOW)['active']       # a post is not an outlet, and one outlet counts once
    r = HZ.read([a, b, post], {}, NOW)
    assert r['why'] == ['attacks'] and r['text'] == '2 outlets this week reported trade ships hit, seized or on fire there.'
    assert not HZ.read([a, story(b['title'], 'RSS', at=NOW - timedelta(days=9), url=b['url'])], {}, NOW)['active']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
