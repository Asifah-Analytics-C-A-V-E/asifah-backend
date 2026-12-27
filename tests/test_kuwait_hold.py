"""kuwait_hold.py: the agreed level rules for Kuwait, on real headlines of December 2026 and on
invented ones for each rule and each trap. Run: python3 -m unittest tests.test_kuwait_hold"""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import kuwait_hold as K  # noqa: E402

NOW = datetime(2026, 12, 27, 18, 0, tzinfo=timezone.utc)
FAR = datetime(2027, 6, 1, 12, 0, tzinfo=timezone.utc)          # the first attacks have left the record


def art(title, outlet, at=None, days=0.5, now=NOW):
    at = at or now - timedelta(days=days)
    return {'title': title, 'source': outlet, 'url': 'https://example.org/%d' % (abs(hash((title, outlet))) % 10 ** 9), 'published': at.isoformat()}


def pair(*titles, days=0.5, now=FAR):
    return [art(t, 'Outlet %d' % i, days=days, now=now) for i, t in enumerate(titles)]


class Box(dict):
    """A small stand-in for Redis."""
    def read(self, key):
        return self.get(key)

    def write(self, key, value, ttl=None):
        self[key] = value
        return True


def scan(arts, box=None, now=FAR):
    box = Box() if box is None else box
    return K.state(arts, box.read, box.write, now)


def day(d, h):
    return datetime(2026, 12, d, h, tzinfo=timezone.utc)


WEEK = [
    ('Kuwaiti air defences respond to hostile missile, drone attacks', 'Gulf News', day(22, 1)), ('Kuwait says air defenses responding to hostile missile, drone attacks', 'Anadolu', day(22, 1)),
    ('Kuwait intercepts Iranian drone, missiles over one week after last attack', 'Khaleej Times', day(22, 4)), ("Kuwait intercepts missile attack as Iran's Guards say targeted US Patriot system", 'Ahram', day(22, 9)),
    ('Kuwait condemns Iran attacks after IRGC says it hit US Patriot missile site', 'Al Jazeera', day(22, 14)), ('Iran hits Kuwaiti air base, Iranians killed in Iraq strike', 'The New Arab', day(23, 8)),
    ('الكويت تدين بأشد العبارات تكرار الاعتداءات الإيرانية الآثمة عليها', 'Youm7', day(22, 15)), ('UAE strongly condemns hostile Iranian attack on Kuwait', 'WAM', day(22, 19)),
    ("Kuwait's air defenses respond to new drone attacks", 'Shafaq', day(24, 20)), ("Kuwait's air defenses engage hostile drones: Army", 'Anews', day(24, 21)),
    ('الدفاعات الكويتية تتصدى لهجمات بمسيرات معادية', 'Al Khaleej', day(24, 21)), ('Kataib Hezbollah Claims Drone Attack on US Base in Kuwait', 'Defense Post', day(25, 10)),
    ('Iran-Backed Iraqi Militia Says It Struck U.S. Base in Kuwait', 'Haaretz', day(25, 12)), ('Kuwait condemns drone attacks from Iraq, urges Baghdad to act', 'AA', day(25, 13)),
    ('كتائب حزب الله العراقية تتبنى هجوماً بالمسيرات ضد الكويت', 'Asharq', day(25, 9)), ('GCC Secretary-General condemns drone attacks on Kuwait from Iraqi territory', 'WAM', day(26, 9)),
    ('Kuwait Ground Forces Deputy Commander Dies of Heart Attack', 'Arab Times', day(26, 9)), ('Kuwait Condemns Drone Attack on Saudi Arabia Launched from Iraq', 'Asharq Al-Awsat', day(26, 9)),
]
WEEK = [art(t, o, at) for t, o, at in WEEK]


class Headlines(unittest.TestCase):
    def test_every_headline_in_the_list(self):
        rows, events, wrong = [], [], []
        with open(os.path.join(ROOT, 'tests', 'kuwait_headlines.tsv'), encoding='utf-8') as f:
            into = rows
            for line in f:
                if line.startswith('# events'):
                    into = events
                if line.strip() and not line.startswith('#'):
                    into.append(line.rstrip('\n').split('\t', 1))
        self.assertGreater(len(rows), 80)
        self.assertGreater(len(events), 45)
        for want, h in rows:
            r = K.attack_in(h)
            got = '-' if not r else 'H' if r['harm'] else 'A' if r['alarm'] else 'C' if r['claim'] else 'F' if r['firm'] else 'f'
            if got != want:
                wrong.append((want, got, h))
        for want, h in events:
            if (K.classify(h) or 'none') != want:
                wrong.append((want, K.classify(h), h))
        self.assertEqual(wrong, [])

    def test_the_second_round_of_headlines(self):
        """Eight files of lines, with the attacker's own words, deaths, ground held, landings, broken ties, cuts, accidents and traps."""
        wrong, n = [], 0
        for k in (2, 3, 4, 5, 6, 7, 8, 9):
            with open(os.path.join(ROOT, 'tests', 'kuwait_headlines_%d.tsv' % k), encoding='utf-8') as f:
                for line in f:
                    if line.startswith('#') or not line.strip():
                        continue
                    attack, kind, dead, h = line.rstrip('\n').split('\t')
                    r, n = K.attack_in(h), n + 1
                    got = 'none' if not r else 'harm' if r['harm'] else 'claim' if r['claim'] else 'attack'
                    if attack not in ('*', got) or kind != (K.classify(h) or 'none') or attack != '*' and int(dead) != (r['dead'] if r else 0):
                        wrong.append((attack, got, kind, K.classify(h), dead, r and r['dead'], h))
        self.assertGreater(n, 225)
        self.assertEqual(wrong, [])

    def test_the_level_that_two_outlets_lead_to(self):
        """The whole rule, with the attacks of November and December taken out."""
        cases = (
            (3, 'launch', ("Iran's Guards say missiles destroyed Patriot at Kuwait air base", 'IRGC claims it destroyed US radar at Kuwait base')),
            (3, 'launch', ('Dozens of US troops killed in Kuwait strike, claims Iran\'s Guards', 'Militia boasts of killing 12 Americans at Kuwait camp')),
            (5, 'mass', ('At least 27 killed in Iranian attack on Kuwait', '27 dead as missiles strike Kuwait City')),
            (5, 'held', ('Iran captures Bubiyan Island from Kuwait', "Kuwait's Bubiyan island falls to Iranian forces")),
            (4, 'landing', ('Armed Iranians land on Bubiyan Island, Kuwait says', 'Gunmen come ashore on Bubiyan island in Kuwait')),
            (4, 'cutoff', ('Iranian strikes cut power and water to most of Kuwait', 'Drone strikes leave three million people in Kuwait without water')),
            (3, 'rupture', ("Kuwait orders Iran's ambassador to leave", 'Kuwait gives Iranian ambassador 48 hours to leave')),
            (3, 'embassy', ('US suspends operations at Kuwait embassy', 'State Department shuts Kuwait embassy')),
            (3, 'launch', ('Kuwait air defenses down three missiles', 'Three drones brought down over Kuwait')),
            (2, '', ('Kuwait recalls ambassador from Tehran', 'Kuwait calls its ambassador home from Iran')),
        )
        seeds, K.SEEDS = K.SEEDS, []
        try:
            for level, trigger, heads in cases:
                out = scan([art(h, o, day(27, 8)) for h, o in zip(heads, ('Reuters', 'AP'))], now=NOW)
                self.assertEqual((out['level'], out['info']['trigger']), (level, trigger), heads)
                if 'claim' in ' '.join(heads).lower():
                    self.assertIn('nobody else confirms an attack', out['reason'])
        finally:
            K.SEEDS = seeds

    def test_a_record_with_no_start_of_the_quiet_time_recovers(self):
        seeds, K.SEEDS = K.SEEDS, []
        try:
            box = {K.KEY: {'last_scan': (NOW - timedelta(hours=8)).isoformat()}}
            out = K.state([], box.get, lambda k, v, ttl=None: box.__setitem__(k, v) or True, NOW)
            self.assertEqual((out['level'], out['info']['quiet_days']), (2, 0))
            self.assertEqual(box[K.KEY]['quiet_from'], NOW.isoformat())
            for d in range(1, 31):
                out = K.state([], box.get, lambda k, v, ttl=None: box.__setitem__(k, v) or True, NOW + timedelta(days=d))
            self.assertEqual(out['level'], 1)
        finally:
            K.SEEDS = seeds

    def test_who_attacked(self):
        for h, side in (('Iran-Backed Iraqi Militia Says It Struck U.S. Base in Kuwait', 'iraq'), ('Iran hits Kuwaiti air base, Iranians killed in Iraq strike', 'iran'), ('Kuwait intercepts drones', ''),
                        ('Iraqi Delegation In Tehran As Militia Claims Attack On Kuwait', 'iraq'), ('الغدر الإيراني يضرب الكويت بالمسيّرات والصواريخ', 'iran'), ('السعودية والإمارات تدينان استهداف الكويت بمسيّرات من العراق', 'iraq')):
            self.assertEqual(K.attack_in(h)['side'], side, h)

    def test_tolls(self):
        for h, n in (("Two Italians killed by 'drone strike debris' in Kuwait", 2), ('Iranian missile attack on Kuwait kills 23', 23), ('Missile strike on Kuwait port leaves 12 dead, 30 wounded', 12), ('Drone attack injures five in Kuwait', 0),
                     ('Kuwait downs 13 drones as attack hits power and desalination facility', 0)):
            self.assertEqual(K.attack_in(h)['dead'], n, h)


class ThisWeek(unittest.TestCase):
    def test_december_reads_l4_through_the_third_attack(self):
        out = scan(WEEK, now=NOW)
        self.assertEqual((out['level'], out['info']['trigger']), (4, 'campaign'))
        top = out['info']['events'][0]
        self.assertEqual((top['n'], top['days'], top['sides']), (4, 'November 26, December 14, December 22 and December 24', ['iran', 'iraq']))
        self.assertNotIn('harm', [e['id'] for e in out['info']['events']])
        self.assertEqual([(a['first'][:10], a['side'], a['confirmed'], a['harm']) for a in out['info']['attacks']],
                         [('2026-12-24', 'iraq', True, False), ('2026-12-22', 'iran', True, False), ('2026-12-14', 'iran', True, False), ('2026-11-26', 'iran', True, True), ('2026-11-17', 'iran', True, False)])

    def test_an_old_condemnation_with_a_new_date_is_no_new_attack(self):
        # The Gulf Daily News printed the words of December 22 with the date December 27.
        late = [art('Kuwait condemns repeated Iranian attacks, reserves right to self-defense', 'Gulf Daily News', day(27, 8)), art('Cabinet condemns Iranian attacks', 'Kuwait Times', day(27, 9)),
                art('Kuwait Cabinet Condemns Repeated Iranian Drone Attacks, Reaffirms Right to Self-Defense', 'Arab Times', day(27, 9))]
        for rows in (late, WEEK + late):
            self.assertEqual([a['first'][:10] for a in scan(rows, now=NOW)['info']['attacks']], ['2026-12-24', '2026-12-22', '2026-12-14', '2026-11-26', '2026-11-17'])
        # Twelve days later, with no attack near, such words open nothing.
        later = [art('Kuwait condemns repeated Iranian attacks', o, NOW + timedelta(days=20)) for o in ('KUNA', 'Arab Times')]
        self.assertEqual([a['first'][:10] for a in scan(later, now=NOW + timedelta(days=20, hours=4))['info']['attacks']][0], '2026-12-24')

    def test_days_are_days_in_kuwait(self):
        # The first alarms of December 22 came at 1 AM in Kuwait. In UTC that was still December 21.
        out = scan(WEEK + [art('Kuwait says air defenses responding to hostile missile, drone attacks', 'Anadolu', day(21, 22))], now=NOW)
        self.assertEqual(out['info']['events'][0]['days'], 'November 26, December 14, December 22 and December 24')
        self.assertEqual([a['day'] for a in out['info']['attacks']][:2], ['2026-12-24', '2026-12-22'])

    def test_an_inquiry_into_old_deaths_is_no_new_harm(self):
        # The record of the first live scan held this line as a report of deaths on December 22.
        old = "Army made \u2018every effort\u2019 to prevent deaths from Iranian drone in Kuwait, report obtained by AP says"
        box = Box()
        scan(WEEK, box, NOW)
        a = next(a for a in box[K.KEY]['attacks'] if a['first'][:10] == '2026-12-22')
        a.update(harm={'newsbreak': 1}, harm_item={'title': old, 'outlet': 'NewsBreak', 'url': 'https://example.org/n', 'published': day(26, 18).isoformat()}, harm_last=day(26, 18).isoformat())
        out = scan(WEEK + [art(old, 'Another Outlet', day(27, 8))], box, NOW)
        self.assertNotIn('harm', [e['id'] for e in out['info']['events']])
        self.assertEqual(next(a for a in box[K.KEY]['attacks'] if a['first'][:10] == '2026-12-22')['harm'], {})

    def test_the_same_scan_twice_counts_nothing_twice(self):
        box = Box()
        first = scan(WEEK, box, NOW)
        again = scan(WEEK, box, NOW + timedelta(hours=8))
        self.assertEqual([(a['first'], a['outlets']) for a in first['info']['attacks']], [(a['first'], a['outlets']) for a in again['info']['attacks']])
        self.assertEqual(again['info']['events'][0]['n'], 4)

    def test_reports_from_the_iraq_scan_are_not_a_new_attack(self):
        box = Box({'iraq:hold_state': {'launches': [{'place': 'kuwait', 'items': [{'title': 'Kataib Hezbollah Claims Drone Attack on US Base in Kuwait', 'outlet': 'Defense Post', 'url': 'https://example.org/x', 'published': day(25, 10).isoformat()},
                                                                                    {'title': 'Iraqi militia launches drones at Kuwait', 'outlet': 'Rudaw', 'url': 'https://example.org/y', 'published': day(25, 11).isoformat()}]}]}})
        out = scan(WEEK, box, NOW)
        self.assertEqual((out['info']['events'][0]['n'], len(out['info']['attacks'])), (4, 5))

    def test_it_falls_after_seven_quiet_days(self):
        box = Box()
        scan(WEEK, box, NOW)
        self.assertEqual(scan([], box, day(31, 12))['level'], 4)
        later = scan([], box, datetime(2027, 1, 4, 12, tzinfo=timezone.utc))
        self.assertEqual((later['level'], later['reason']), (2, K.REST))

    def test_the_two_lines(self):
        info = scan(WEEK, now=NOW)['info']
        line = K.iran_line(info, {'level': 3}, NOW)
        self.assertEqual((line['level'], line['trajectory']['direction'], line['node_class']), (4, 'expanding', 'friction'))
        self.assertIn('two sides', line['plain'])
        us = K.us_line(info, {'level': 1, 'trajectory': {}}, None, NOW)
        self.assertEqual((us['level'], us['node_class']), (4, 'base_host'))
        quiet = scan([])['info']
        self.assertEqual((K.iran_line(quiet)['level'], K.us_line(quiet, {'level': 5, 'trajectory': {'confidence': 'reported'}})['level']), (0, 3))


class Rules(unittest.TestCase):
    def check(self, level, trigger, *titles, **kw):
        out = scan(pair(*titles), **kw)
        self.assertEqual((out['level'], out['info']['trigger']), (level, trigger), titles)
        return out

    def test_one_outlet_is_not_enough(self):
        self.check(2, '', 'Drone attack on Kuwait kills five')
        self.assertEqual(scan([art('Drone attack on Kuwait kills five', 'A', now=FAR), art('Drone attack on Kuwait kills five', 'B', now=FAR)])['level'], 2)       # one agency story in two places

    def test_l3(self):
        self.check(3, 'launch', 'Kuwait intercepts hostile drones', 'Kuwaiti air defences shoot down drones, no casualties')
        self.check(3, 'launch', 'Kataib Hezbollah claims drone attack on US base in Kuwait', 'Iraqi militia says it struck US base in Kuwait, destroying radar')
        self.check(3, 'threat', 'IRGC warns it will strike US bases in Kuwait', 'Iran threatens Ali Al Salem base in Kuwait')
        self.check(3, 'plot', 'Kuwait foils plot by cell linked to Iran', 'Kuwait arrests armed cell linked to Hezbollah planning attacks')
        self.check(3, 'rupture', "Kuwait expels Iran's ambassador", 'Kuwait orders Iranian ambassador to leave, expels envoy')
        self.check(3, 'embassy', 'US embassy in Kuwait suspends operations', 'US closes embassy in Kuwait: American embassy suspends work')
        self.check(3, 'standoff', 'Iraqi and Kuwaiti patrol boats in standoff in Khor Abdullah', 'Kuwait navy confronts Iraqi boats in Khor Abdullah')

    def test_l4(self):
        self.check(4, 'harm', 'Drone attack injures two in Kuwait', 'Falling debris from intercepted drone injures three in Kuwait City')
        self.check(4, 'harm', 'Drone hits Kuwait airport', 'Iranian drones struck a refinery in Kuwait')
        self.check(4, 'landing', 'Gunmen land on Bubiyan island, Kuwait army says', 'Kuwait says security forces clash with boat-borne assailants linked to Iran')
        self.check(4, 'strikes', 'Kuwait says it struck militia launch sites in Iraq', 'Kuwait army announces air strikes on militia positions in Iraq')
        self.check(4, 'cutoff', 'Kuwait halts oil exports after drone strikes on Mina al-Ahmadi', 'Attack stops Kuwait crude exports')

    def test_l5(self):
        self.check(5, 'held', "Iranian forces seize Kuwait's Bubiyan island", 'IRGC commandos occupy Failaka island in Kuwait')
        self.check(5, 'war', 'Kuwait declares war on Iran', 'Iraqi and Kuwaiti forces in heavy fighting at border')
        self.check(5, 'mass', 'Iranian missile attack on Kuwait kills 23', 'Missile strike on Kuwait kills at least 21')
        long = pair('Kuwait halts oil exports after drone strikes', 'Attack stops Kuwait crude exports', days=5) + pair('Kuwait crude exports still halted after strikes', 'Drone attack keeps Kuwait oil exports suspended', days=1)
        self.assertEqual((scan(long)['level'], scan(long)['info']['trigger']), (5, 'cutoff'))

    def test_the_higher_toll_needs_a_second_outlet(self):
        self.check(4, 'harm', 'Iranian missile attack on Kuwait kills 40', 'Missile strike on Kuwait kills three')

    def test_claims_alone_do_not_make_a_campaign(self):
        box, t = Box(), FAR
        for i in range(3):
            out = scan(pair('Kataib Hezbollah claims drone attack on US base in Kuwait', 'Iraqi militia says it struck US base in Kuwait', now=t), box, t)
            t += timedelta(days=9)
        self.assertEqual((out['level'], out['info']['trigger']), (3, 'launch'))

    def test_three_confirmed_attacks_make_a_campaign_and_two_do_not(self):
        box, got = Box(), []
        for i in range(3):
            t = FAR + timedelta(days=9 * i)
            got.append(scan(pair('Kuwait intercepts hostile drones', 'Kuwaiti air defences engage drones', now=t), box, t)['info']['trigger'])
        self.assertEqual(got, ['launch', 'launch', 'campaign'])

    def test_l2_things(self):
        for titles in (('Kuwait revokes citizenship of 2,000 people', 'Kuwait strips citizenship from hundreds'), ("Kuwait's emir Sheikh Mishal dies at 86", 'Emir of Kuwait dead, crown prince succeeds him'),
                       ('Iraq and Kuwait agree to resume border demarcation talks', 'Iraq, Kuwait joint committee meets on border'), ('Iran threatens Kuwait over US presence', 'Tehran warns Kuwait'),
                       ('Kuwait condemns drone attack on Saudi Arabia', 'Kuwait condemns Iranian attack on UAE oil terminal'), ('Kuwaiti tanker hit near Strait of Hormuz, crew injured', 'Drone strikes Kuwaiti tanker off Oman')):
            self.assertEqual(scan(pair(*titles))['level'], 2, titles)
        self.assertIn('succession', scan(pair("Kuwait's emir Sheikh Mishal dies at 86", 'Emir of Kuwait dead, crown prince succeeds him'))['info']['watch'])

    def test_l1_needs_thirty_watched_days(self):
        box, t = Box(), FAR
        for _ in range(16):
            out = scan([], box, t)
            t += timedelta(days=2)
        self.assertEqual(out['level'], 1)
        self.assertEqual(scan([], box, t + timedelta(days=10))['level'], 2)          # ten days with no scan are not quiet days

    def test_redis_down_fails_closed(self):
        def broken(*a, **k):
            raise RuntimeError('down')
        self.assertEqual(K.state(WEEK, broken, broken, NOW)['level'], 2)

    def test_social_posts_and_old_stories_do_not_count(self):
        arts = [art('Kuwait intercepts hostile drones', 'Telegram', now=FAR), art('Kuwaiti air defences engage drones', 'r/worldnews', now=FAR), art('Kuwait air defences respond to drones', 'BBC', days=9, now=FAR)]
        self.assertEqual(scan(arts)['level'], 2)


if __name__ == '__main__':
    unittest.main()
