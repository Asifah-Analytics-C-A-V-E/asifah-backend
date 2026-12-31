"""A death that is known already is not a new attack on Kuwait (kuwait_hold.py v1.1.3).
Run: python3 -m unittest tests.test_kuwait_known_dead   (no network, no Redis)

On Dec 30 2026 "Minnesota highway dedicated to soldier killed in Kuwait drone strike" counted as the newest
report of the attack of Dec 24, and as harm. L4 was to stay until seven days after that story."""
import copy
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import kuwait_hold as K  # noqa: E402
from tests.test_kuwait_hold import Box, art, scan  # noqa: E402

KNOWN = """\
Minnesota highway dedicated to soldier killed in Kuwait drone strike
Highway in Minnesota named for soldier killed in Kuwait drone attack
Iowa bridge renamed after sergeant killed in Kuwait attack
Town names park for Army reservist killed in Iranian strike on Kuwait
Bill would rename post office for soldier killed in Kuwait
Scholarship honors soldier killed in Kuwait drone strike
Vigil held for soldiers killed in Kuwait drone strike
Statue unveiled for fallen soldier killed in drone attack in Kuwait
Governor meets with family of soldier killed in Kuwait drone strike
Iowa lawmakers pay tribute to soldiers killed in Kuwait attack
A year of grief for the mother of a soldier killed in Kuwait
Quilt given to widow of guardsman killed in Kuwait drone strike
Oil rebounds from four-month low amid Hormuz, Kuwait attacks
تسمية شارع باسم الجندي الذي قتل في هجوم الكويت
Minnesota road to be named in honor of soldier killed in Kuwait strike
Hometown school gym named for Marine killed in Kuwait
Stretch of highway named for Jane Doe, killed in Kuwait drone strike
Minnesota names highway after soldier killed in Kuwait attack
Memorial to six soldiers killed in Kuwait opens in Iowa""".splitlines()

NEW_DEAD = """\
US soldier killed in Kuwait drone strike
Two soldiers killed in drone attack on US base in Kuwait
Pentagon identifies soldier killed in Kuwait drone strike
Pentagon releases names of soldiers killed in Kuwait attack
Death toll rises to 3 soldiers killed in Kuwait strike
Drone strike in Kuwait kills US soldier, wounds four
Army reports 3 soldiers killed in Kuwait drone attack
Drone hits highway near Kuwait airport, two killed
Two Italian technicians killed in Kuwait drone attack
Six US troops dead after Iranian drone hits Port Shuaiba in Kuwait
Missile kills three workers at Kuwait power plant
Drone hits bridge in Kuwait after strike killed three
Road closed near Kuwait airport after drone attack killed two""".splitlines()

ATTACK = """\
Oil jumps as drones hit Kuwait
Cabinet condemns drone attacks, asserts Kuwait’s right to self-defense
Oil rises after Kuwait intercepts drones""".splitlines()


def at(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute, tzinfo=timezone.utc)


HIGHWAY = ('Minnesota highway dedicated to soldier killed in Kuwait drone strike', 'weareiowa.com', at(30, 14, 59))
WEEK = [art(*r) for r in (
    ('Kuwait condemns drone attacks from Iraq, urges Baghdad to act', 'Anadolu', at(25, 17)), ('GCC condemns drone attacks on Kuwait launched from Iraq', 'Sharjah24', at(27, 11)),
    ("Cabinet condemns drone attacks, asserts Kuwait\u2019s right to self-defense", 'Kuwait Times', at(29, 20, 6)), ('Oil rebounds from four-month low amid Hormuz, Kuwait attacks', 'Al-Monitor', at(30, 3, 32)))]


def live_record():
    """The record as the old rules left it on Dec 30."""
    log = copy.deepcopy(K.SEEDS)
    last = HIGHWAY[2].isoformat()
    item = {'title': HIGHWAY[0], 'outlet': HIGHWAY[1], 'url': '', 'published': last, 'rank': 2}
    log[-1].update(last=last, harm={HIGHWAY[1]: 1}, harm_last=last, harm_item=item, seen=log[-1]['seen'] + [HIGHWAY[1]], firm=log[-1]['firm'] + [HIGHWAY[1]])
    return Box({K.KEY: {'attacks': log, 'events': {}, 'last_event': last, 'quiet_from': last, 'last_scan': at(30, 20).isoformat(), 'version': '1.1.2'}})


class KnownDead(unittest.TestCase):
    def test_headlines(self):
        self.assertEqual([h for h in KNOWN if K.attack_in(h)], [])
        self.assertEqual([h for h in NEW_DEAD if not (K.attack_in(h) or {}).get('harm')], [])
        self.assertEqual([h for h in ATTACK if not K.attack_in(h)], [])

    def test_two_such_stories_are_no_attack(self):
        r = scan([art(HIGHWAY[0], 'Outlet 1', HIGHWAY[2]), art('Highway named for soldier killed in Kuwait drone strike', 'Outlet 2', at(30, 22))], now=at(31, 2))
        self.assertNotIn('harm', [e['id'] for e in r['info']['events']])

    def test_the_kept_record_is_read_again_once(self):
        for feeds in (WEEK, WEEK + [art(*HIGHWAY)]):
            box = live_record()
            r = scan(feeds, box, at(31, 2))
            self.assertEqual((r['level'], r['info']['trigger'], r['info']['until'][:16]), (4, 'campaign', '2027-01-05T20:06'))
            self.assertIn('December 29', r['info']['line'])
            newest = box[K.KEY]['attacks'][-1]
            self.assertEqual((newest['harm'], newest.get('harm_item'), HIGHWAY[1] in newest['seen'], box[K.KEY]['version']), ({}, None, False, K.__version__))
            self.assertEqual(scan(feeds, box, at(31, 8))['info']['until'], r['info']['until'])
            self.assertEqual(scan(feeds, box, at(31, 8) + timedelta(days=6))['level'], 2)

    def test_empty_feeds_change_nothing_yet(self):
        box = live_record()
        self.assertEqual(scan([], box, at(31, 2))['level'], 4)
        self.assertEqual(box[K.KEY]['version'], '1.1.2')
        self.assertIn('December 29', scan(WEEK, box, at(31, 8))['info']['line'])

    def test_a_real_death_stays(self):
        box = live_record()
        r = scan(WEEK + [art('US soldier killed in Kuwait drone strike', 'Outlet 1', at(30, 21)), art('Drone strike in Kuwait kills US soldier, wounds four', 'Outlet 2', at(30, 22))], box, at(31, 2))
        self.assertEqual((r['level'], r['info']['trigger'], r['info']['until'][:13]), (4, 'harm', '2027-01-06T22'))


if __name__ == '__main__':
    unittest.main()
