"""Tests for flight_reasons v1.0.0 and flight_watch v1.1.0: "Here's why", and one card per disruption.
The headlines dated Dec 26 2026 and before are the ones the Middle East page showed that day.
No network. Run: python tests/test_flight_reasons.py"""
import os
import sys
import types
from datetime import datetime, timezone
from email.utils import format_datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import requests  # noqa: F401
except ImportError:
    sys.modules['requests'] = types.SimpleNamespace(get=None, post=None)

import flight_reasons as R
import flight_watch as F

NOW = datetime(2026, 12, 26, 17, 45, tzinfo=timezone.utc)

BOARD = """Beirut airport road blocked by Hezbollah protesters as airline cancels flight|The National|12-26 16:41
Najaf airport resumes departing flights to Iran after hours-long halt|Video News Agency|12-26 11:44
Iraq suspends all Beirut flights|Rudaw|12-26 09:33
UAE-Saudi travel alert: Etihad cancels Riyadh and Dammam flights as IndiGo extends suspension|Gulf Business|12-25 17:47
Mahan Air cancels Phuket–Tehran flight, affecting nearly 300 passengers|Khaosod English|12-25 11:55
Air India resumes direct Mumbai-Israel flights after seven years of suspension|The Uttam Hindu|12-25 06:42
IndiGo extends Riyadh flight suspension until January 15: Latest Saudi travel updates from Air India, Akasa|Gulf News|12-24 14:15
Dubai and Middle East flight disruption: airlines extend route suspensions as Saudi Arabia faces fresh attacks|Condé Nast Traveller India|12-24 11:30
Iran extends flights ban to UK over virus strain|Yeni Safak English|12-24 09:07
Saudi Arabia flight cancellations: Indigo, Cathay Pacific and KLM extend suspensions|The National|12-24 08:00
United Airlines Flight From Tel Aviv Cancelled After Passenger Gets into Argument About Switching Their Phone to 'Flight Safe' Mode|PYOK|12-21 03:54
Flights between Turkey, Iraq suspended over coronavirus|Yeni Safak English|12-21 01:42
Delta Air Lines Resumes Atlanta-Tel Aviv Route Halted for Three Years|Haaretz|12-20 11:52
Middle East flights: Singapore Airlines and Cathay Pacific extend suspensions|The National|12-16 08:00
SIA extends Singapore-Dubai flight cancellations to May 2027|The Straits Times|12-15 08:00
Singapore Airlines Extends Dubai Flight Cancellations Through March 2027|Moomoo|12-15 02:32
Flights suspended in western Iran: State media|Rudaw|12-12 11:26
Beirut airport cancels two flights amid Hezbollah protests|The New Arab|12-10 08:00
Saudi-Led coalition attacks kill civilians in Yemen, Dammam Airport flights suspended|www.taghribnews.com|12-06 08:00
Cathay extends Middle East flight suspension to March 27 as war grinds on|South China Morning Post|12-04 08:00
EgyptAir resumes flights to Syria after nearly 14-year suspension|Arab News|12-04 08:00
Norse Atlantic files for bankruptcy, halts flights as Iran war drives up fuel costs|Reuters|11-30 08:00
Iran says Turkey has suspended flights by some Iranian airlines under political pressure|Iran International|11-30 08:00
Travel Advisory: Riyadh Flights PR654 and PR655 Remain Suspended Until February 28, 2027|Philippine Airlines|11-30 08:00
Turkey suspends flights by some Iranian airlines, Tehran says|Al Arabiya English|11-30 08:00
India's Akasa Air extends suspension of Riyadh, Jeddah flights until January|Middle East Eye|11-29 08:00
Flights suspended or operations ceased: Five airlines hit by Iran war fuel shock|The Independent|11-26 08:00
American Airlines flights from New York to Israel canceled through March 2027|The Jerusalem Post|08-02 07:00"""


def story(title, source, when, url='https://example.org/a'):
    return {'title': title, 'source': source, 'published': when, 'url': url}


# What the Lebanon tracker held on Dec 26 2026, 17:31 UTC (its own shape, cut down).
LEBANON = {
    'theatre_level': 4,
    'internal_layers': {
        'state_paralysis': {'outlets': 4, 'examples': [
            story('Hezbollah militia supporters block Beirut airport road, burn tyres', 'GDELT (eng)', '20261226T144500Z',
                  'https://sana.sy/en/middle-east/2371731/'),
            story('Live News | Committee Organizing Popular Mobilizations: Peaceful Sit-in in Front of Airport Road',
                  'Telegram @ManarNewsEN', '2026-12-26T15:47:51+00:00', 'https://t.me/ManarNewsEN/35057'),
            story('Organizers of Beirut airport sit-in urge airlines to adjust schedules as standoff with Lebanese authorities '
                  'deepens', 'Telegram @thecradlemedia', '2026-12-26T14:53:31+00:00', 'https://t.me/thecradlemedia/72846')]}},
    'level_evidence': [story('Israel launches new strikes on Hezbollah amid Lebanon protests', 'Al Arabiya English',
                             '2026-12-23T12:32:00+00:00')],
    'actors': {'iran_lebanon': {'top_articles': [
        story("Iraq's Kataib Hezbollah warns residents near US embassy to move away", 'GDELT (eng)', '20261226T154500Z',
              'https://thefrontierpost.com/x')]}},
}


def items(text):
    out = []
    for i, line in enumerate(text.strip().splitlines()):
        head, src, d = line.split('|')
        dt = datetime.strptime('2026-' + d, '%Y-%m-%d %H:%M').replace(tzinfo=timezone.utc)
        out.append((f'{head} - {src}', f'https://news.google.com/rss/articles/{i}', format_datetime(dt)))
    return out


def scan(text, trackers=None, backend='me'):
    feed = [items(text)]
    store = {f'rhetoric:{k}:latest': v for k, v in (trackers or {}).items()}
    return F.run_scan(backend, fetch=lambda q: feed.pop() if feed else [], sleep=0, now=NOW, read=store.get)


def one(text, trackers=None, backend='me'):
    r = scan(text, trackers, backend)
    assert len(r['active']) == 1, [x['headline'] for x in r['active']]
    return r['active'][0]


# ---- the board of Dec 26 ---------------------------------------------------------
def test_board_counts_real_disruptions():
    r = scan(BOARD, {'lebanon': LEBANON})
    assert r['count'] == len(r['active']) == 19, r['count']
    assert len(r['resumptions']) == 4
    heads = ' '.join(x['headline'] for x in r['active'])
    for gone in ('coronavirus', 'virus strain', 'bankruptcy', 'fuel shock', 'Resumes', 'resumes'):
        assert gone not in heads, gone


def test_todays_beirut_card():
    r = scan(BOARD, {'lebanon': LEBANON})
    card = next(x for x in r['active'] if x['source'] == 'The National' and x['country'] == 'Lebanon')
    why = card['why']
    assert why['basis'] == 'stated' and why['page'] == 'rhetoric-lebanon.html'
    assert why['sentence'] == 'Hizballah supporters blocked the road to Beirut airport.'
    assert card['route'] == 'Flights to or from Beirut'
    assert why['examples'][0]['source'] == 'sana.sy'


def test_old_story_with_a_new_date_gets_no_reason():
    # Rudaw printed this on Sept 27 2024; Google dated it Dec 26 2026.
    r = scan(BOARD, {'lebanon': LEBANON})
    card = next(x for x in r['active'] if x['headline'] == 'Iraq suspends all Beirut flights')
    assert card['country'] == 'Lebanon' and card['route'] == 'Iraq → Beirut' and 'why' not in card
    assert sum(x['headline'] == 'Iraq suspends all Beirut flights' for x in r['active']) == 1


# ---- stated or likely -------------------------------------------------------------
MEA = 'Middle East Airlines cancels Beirut-Doha flight|Naharnet|12-26 13:00'


def test_likely_when_the_flight_story_names_no_cause():
    w = one(MEA, {'lebanon': LEBANON})['why']
    assert w['basis'] == 'likely' and w['sentence'] == 'Hizballah supporters blocked the road to Beirut airport.'
    assert 'does not say' in w['note'] and w['outlets'] == 2


def test_a_level_is_not_a_cause():
    assert 'why' not in one(MEA, {'lebanon': {'theatre_level': 5, 'level_evidence': LEBANON['level_evidence']}})
    assert 'why' not in one(MEA, {})


def test_likely_needs_two_outlets_and_one_that_is_not_telegram():
    ex = LEBANON['internal_layers']['state_paralysis']['examples']
    assert 'why' not in one(MEA, {'lebanon': {'a': [ex[0]]}})
    tg = [dict(ex[2], source='Telegram @one'), dict(ex[2], source='Telegram @two')]
    assert 'why' not in one(MEA, {'lebanon': {'a': tg}})


def test_likely_needs_the_same_days():
    late = 'Middle East Airlines cancels Beirut-Doha flight|Naharnet|12-15 13:00'
    assert 'why' not in one(late, {'lebanon': LEBANON})


def test_stated_needs_the_event_on_the_rhetoric_page():
    t = 'Beirut airport cancels two flights amid Hezbollah protests|The New Arab|12-26 08:00'
    assert one(t, {'lebanon': LEBANON})['why']['sentence'] == 'Hizballah supporters are holding protests in Lebanon.'
    assert 'why' not in one(t, {})


def test_extension_of_an_old_suspension_is_not_linked_to_todays_event():
    t = 'Lufthansa extends Beirut flight suspension until March 1|Reuters|12-26 10:00'
    assert 'why' not in one(t, {'lebanon': LEBANON})


# ---- another cause -----------------------------------------------------------------
def test_unrelated_causes_get_no_line():
    for head in ('Middle East Airlines cancels Beirut flights due to storm',
                 'Middle East Airlines cancels Beirut flights as heavy rain floods runway',
                 'Middle East Airlines pilots strike, Beirut flights cancelled',
                 'Beirut flights cancelled as airport workers walk out',
                 'Beirut airport staff protest over pay, flights suspended',
                 'Middle East Airlines cancels Beirut flight over technical fault',
                 'Radar failure halts flights at Beirut airport',
                 'Middle East Airlines cancels Beirut flights because of fuel shortage',
                 'Middle East Airlines cancels Beirut flights after strike',
                 'Air France cancels Beirut flight after passenger gets into argument'):
        r = scan(f'{head}|Naharnet|12-26 13:00', {'lebanon': LEBANON})
        assert r['active'], head
        assert all('why' not in x for x in r['active']), head


def test_two_kinds_of_strike():
    assert R.other_cause('Israeli strikes near airport halt flights') is None
    assert R.cause_kind('Israeli strikes near airport halt flights') == 'attack'
    assert R.other_cause('Pilots strike halts flights') == 'staff strike'
    assert R.other_cause('Protesters storm airport, flights halted') is None
    assert R.other_cause('Flights halted after outbreak of war') is None


def test_a_drone_near_an_airport_is_not_called_an_attack():
    t = {'x': [story('Balloons from Belarus close Vilnius airport again', 'LRT', '2026-12-25T06:00:00+00:00')]}
    c = one("""Vilnius Airport halts flights as balloons from Belarus enter airspace|Reuters|12-25 12:00
Vilnius airport closes over balloons, flights diverted|LRT|12-25 11:00""", {'baltics': t}, 'europe')
    assert c['outlet_count'] == 2
    assert c['why']['sentence'] == 'Drones or balloons were reported in or near Lithuania.'
    assert c['why']['page'] == 'rhetoric-baltics.html' and 'Baltics' in c['why']['link_text']
    assert R.cause_kind('Drone strike hits airport') == 'attack'
    assert R.other_cause('Cyber attack halts flights') == 'technical fault'


def test_iraqi_kataib_hezbollah_is_not_lebanese_hizballah():
    t = {'x': [story('Kataib Hezbollah supporters block road to Baghdad airport', 'Rudaw', '2026-12-26T10:00:00+00:00')]}
    w = one('Baghdad airport suspends flights as Kataib Hezbollah supporters block road|INA|12-26 11:00', {'iraq': t})['why']
    assert w['sentence'] == 'Protesters blocked the road to Baghdad airport.' and w['page'] == 'rhetoric-iraq.html'


def test_attack_named_for_a_neighbour():
    t = {'x': [story('Drone attack on Riyadh injures four', 'Reuters', '2026-12-24T06:00:00+00:00')]}
    r = scan(BOARD, {'saudi_arabia': t})
    w = next(x for x in r['active'] if 'fresh attacks' in x['headline'])['why']
    assert w['sentence'] == 'There are attacks in or near Saudi Arabia.' and w['page'] == 'rhetoric-saudi_arabia.html'


def test_works_on_the_other_backends():
    t = {'x': [story('Drones attack Khartoum airport', 'Reuters', '2026-12-26T06:00:00+00:00'),
               story('Khartoum airport hit by drone strike', 'AFP', '2026-12-26T07:00:00+00:00')]}
    assert one('Badr Airlines suspends Khartoum flights|Sudan Tribune|12-26 10:00', {'sudan': t}, 'africa')['why']['basis'] == 'likely'
    assert one('Badr Airlines suspends Khartoum flights after drone attack|Sudan Tribune|12-26 10:00', {'sudan': t},
               'africa')['why']['basis'] == 'stated'


# ---- one disruption, one card ---------------------------------------------------------
def test_several_outlets_one_event():
    c = one("""Beirut airport road blocked by Hezbollah protesters as airline cancels flight|The National|12-26 16:41
Flights cancelled at Beirut airport as Hezbollah supporters block road|Al Jazeera|12-26 15:00
Hezbollah sit-in blocks Beirut airport, flights suspended|Times of Israel|12-26 12:00""", {'lebanon': LEBANON})
    assert c['outlet_count'] == 3


def test_unnamed_report_joins_the_named_airline():
    c = one("""Beirut airport road blocked by Hezbollah protesters as airline cancels flight|The National|12-26 16:41
Middle East Airlines cancels Beirut-Doha flight as Hezbollah protesters block airport road|Naharnet|12-26 13:00""",
            {'lebanon': LEBANON})
    assert c['airline'] == 'Middle East Airlines' and c['outlet_count'] == 2 and c['why']['basis'] == 'stated'


def test_two_airlines_stay_two():
    r = scan("""Lufthansa cancels Tel Aviv flights|Reuters|12-26 10:00
Air France cancels Tel Aviv flights|Reuters|12-26 11:00""")
    assert r['count'] == 2


def test_two_places_stay_two():
    r = scan('Lufthansa suspends Tel Aviv and Beirut flights|Reuters|12-26 10:00')
    assert sorted(x['country'] for x in r['active']) == ['Israel', 'Lebanon']


def test_status():
    for head, want in (('Najaf airport resumes departing flights to Iran after hours-long halt', 'Resumed'),
                       ('Delta Air Lines Resumes Atlanta-Tel Aviv Route Halted for Three Years', 'Resumed'),
                       ('Airline resumes flights suspended over war', 'Resumed'),
                       ('Emirates resumes Dubai flights, suspends Tehran', 'Suspended'),
                       ('KLM delays resumption of Tel Aviv flights', 'Extended'),
                       ('Lufthansa cancels Beirut flights', 'Cancelled')):
        assert F.classify_status(head) == want, (head, F.classify_status(head))


def test_airline_names():
    r = scan(BOARD)
    names = {x['airline'] for x in r['active']}
    assert {'Singapore Airlines', 'Cathay Pacific', 'Philippine Airlines', 'Akasa Air'} <= names
    assert 'Air India' not in names                        # only in a side note
    et = next(x for x in r['active'] if x['airline'] == 'Etihad Airways')
    assert et['status'] == 'Cancelled'


def test_scan_survives_a_bad_tracker():
    def boom(k):
        raise RuntimeError('redis down')
    feed = [items(BOARD)]
    r = F.run_scan('me', fetch=lambda q: feed.pop() if feed else [], sleep=0, now=NOW, read=boom)
    assert r['count'] == 19 and r['reasons']['stated'] == 0


def test_labels_match_the_destinations():
    labels = {e['label'] for p in F.PROFILES.values() for e in p['destinations']}
    assert set(R.TRACKERS) <= labels, set(R.TRACKERS) - labels


if __name__ == '__main__':
    bad = 0
    for k, f in list(globals().items()):
        if k.startswith('test_') and callable(f):
            try:
                f()
                print('ok  ', k)
            except AssertionError as e:
                bad += 1
                print('FAIL', k, repr(e)[:300])
    sys.exit(1 if bad else 0)
