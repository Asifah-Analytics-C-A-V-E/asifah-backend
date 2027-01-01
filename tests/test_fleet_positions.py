"""Run: python tests/test_fleet_positions.py   (no network, no Redis)

Jan 1 2027: the Military page's ship map came from headlines. It now comes from the US Naval
Institute's weekly list. These lists are made up; they keep the shape of the real one.
"""
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.dont_write_bytecode = True
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_TOKEN'):
    os.environ.pop(k, None)

import fleet_positions as F      # noqa: E402

BODY = '''<p>These are the approximate positions.</p>
<h2><strong>In Japan</strong></h2>
<p>USS <em>Tripoli</em> (LHA-7) is in port in Sasebo, Japan.</p>
<figure><img src="x"><figcaption>USS Nimitz (CVN-68) steams in the Pacific in 2024.</figcaption></figure>
<p>Aircraft carrier USS <em>George Washington</em> (CVN-73) is in port in Yokosuka, Japan. The ship is homeported at Yokosuka.</p>
<h2>In the Gulf of Thailand</h2>
<p>The group departed on Dec. 26 from Map Ta Phut. It includes:</p><ul><li>USS <em>Boxer</em> (LHD-4), homeported at San Diego, Calif.</li></ul>
<h2>In the Arabian Sea</h2>
<p>The George H.W. Bush Carrier Strike Group is operating in the Arabian Sea.&nbsp;USS Theodore Roosevelt (CVN-71) is operating in the Arabian Sea.</p>
<h3>Carrier Strike Group 10</h3>
<p>USS <em>George H.W. Bush</em> (CVN&#8209;77), homeported at Naval Station Norfolk, Va.</p>
<h2>In the Labrador Sea</h2>
<p>USS Wasp (LHD-1) is underway.</p>
<h2>In the Eastern Pacific</h2>
<p>USS Carl Vinson (CVN-70) departed Pearl Harbor after a visit in port and is underway.</p>
<h2>Related Posts</h2><p>USS Gerald R. Ford (CVN-78) returned.</p>'''


def feed(*items):
    return ('<?xml version="1.0"?><rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>' + ''.join(
        '<item><title>%s</title><link>https://news.usni.org/x</link><pubDate>%s</pubDate>'
        '<content:encoded><![CDATA[%s]]></content:encoded></item>' % i for i in items) + '</channel></rss>').encode()


D28 = ('USNI News Fleet and Marine Tracker: Dec. 28, 2026', 'Mon, 28 Dec 2026 19:00:00 +0000', BODY)
D21 = ('USNI News Fleet and Marine Tracker: Dec. 21, 2026', 'Mon, 21 Dec 2026 19:00:00 +0000',
       '<h2>In the Red Sea</h2><p>USS Theodore Roosevelt (CVN-71) is operating in the Red Sea.</p>')
NEWS = ('Report on China', 'Tue, 29 Dec 2026 19:00:00 +0000', '<h2>In Norfolk</h2><p>USS Nimitz (CVN-68) is in port.</p>')
NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)


def ships(p):
    return {s['hull']: s for s in p['ships']}


def test_each_ship_is_where_the_list_puts_it():
    s = ships(F.read_feed(feed(NEWS, D28, D21)))
    assert (s['CVN-77']['place'], s['CVN-77']['in_port']) == ('Arabian Sea', False)
    assert s['CVN-71']['place'] == 'Arabian Sea'
    assert (s['CVN-73']['place'], s['CVN-73']['in_port'], s['CVN-73']['lon']) == ('Yokosuka, Japan', True, 139.7)
    assert (s['LHA-7']['place'], s['LHA-7']['in_port']) == ('Sasebo, Japan', True)
    assert (s['LHD-4']['place'], s['LHD-4']['in_port']) == ('Gulf of Thailand', False), 'not its home port'


def test_a_port_the_ship_has_left_is_not_its_place():
    s = ships(F.read_feed(feed(D28)))
    assert (s['CVN-70']['place'], s['CVN-70']['in_port'], s['CVN-70']['lon']) == ('Eastern Pacific', False, -122.5)


def test_captions_and_other_posts_place_nothing():
    s = ships(F.read_feed(feed(NEWS, D28)))
    assert 'CVN-68' not in s and 'CVN-78' not in s


def test_a_ship_left_out_is_named_as_left_out():
    p = F.read_feed(feed(D28))
    left = {x['hull'] for x in p['not_listed']}
    assert {'CVN-68', 'CVN-78'} <= left and 'CVN-77' not in left
    assert len(left) + sum(s['kind'] == 'carrier' for s in p['ships']) == len(F.CARRIERS)


def test_an_unknown_sea_is_listed_without_a_point():
    s = ships(F.read_feed(feed(D28)))
    assert s['LHD-1']['place'] == 'Labrador Sea' and s['LHD-1']['lat'] is None


def test_the_newest_list_wins_and_an_older_one_never_replaces_it():
    F._state['served'] = None
    F.take_feed(feed(D21, D28))
    assert F.latest(NOW)['as_of'] == '2026-12-28'
    F.take_feed(feed(D21))
    got = F.latest(NOW)
    assert (got['as_of'], got['age_days'], got['status']) == ('2026-12-28', 4, 'ok')


def test_an_old_list_is_marked_old():
    assert F.latest(datetime(2027, 1, 25, tzinfo=timezone.utc))['status'] == 'old'


def test_a_broken_feed_keeps_the_stored_list():
    assert F.take_feed(b'<html>blocked') is None
    assert F.take_feed(feed(NEWS)) is None
    assert F.latest(NOW)['as_of'] == '2026-12-28'


if __name__ == '__main__':
    for n, f in list(globals().items()):
        if n.startswith('test_'):
            f()
            print('ok', n)
