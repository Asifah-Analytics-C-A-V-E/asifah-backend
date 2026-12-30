"""python tests/test_china_gulf_lines.py -- China's lines to Saudi Arabia, the Houthis, the UAE, Iraq and Oman."""
import copy
import os
import sys
import time
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import china_gulf_lines as C
import hub_spoke_countries
import hub_spokes

NOW = datetime(2026, 12, 27, 21, 30, tzinfo=timezone.utc)


def art(title, outlet='Reuters', days=1.0):
    return {'title': '%s - %s' % (title, outlet), 'source': outlet, 'url': 'https://news.google.com/rss/articles/%d' % abs(hash((title, outlet))),
            'published': (NOW - timedelta(days=days)).isoformat()}


class Box(dict):
    def put(self, k, v, ttl=None):
        self[k] = copy.deepcopy(v)
        return True


def scan(line, arts, box=None, now=NOW, more=()):
    box = Box() if box is None else box
    return C.run(line, arts, box.get, box.put, lambda c: list(more), now)


# Real headlines of Dec 17 to 27 2026.
WEEK = [
    art('China calls for stronger military ties as Saudi defence minister visits Beijing', 'Reuters', 3.5),
    art('Saudi Defense Minister Discusses De-escalation Efforts in Beijing', 'Asharq Al-Awsat', 3.3),
    art('Saudi defense minister delivers letter from King Salman to Chinese president', 'Saudi Gazette', 3.2),
    art('China and Houthis Traded Red Sea Safe Passage for Arms Parts', 'gCaptain', 9.9),
    art('China sought safe transit from Houthis for Red Sea oil shipments: Report', 'Middle East Eye', 6.5),
    art('China agreed to let more arms components be shipped to the Iran-backed Houthis in Yemen in exchange for safe passage for oil tankers through the Red Sea, Bloomberg reports, citing Western security officials', 'Newsquawk', 5),
    art('Western Officials: China Permits Weapons Parts to Houthis for Tanker Safety', 'Archyde', 5),
    art('Iraqi oil exports to China surge 51% in November', 'Al-Hathalyoum', 5),
    art('Chinese firm pushes eco-friendly oil fields in Iraq', 'Iraqi News', 1),
    art('US Sanctions Firms In India, China, UAE And Pakistan in Crackdown On Iranian Oil Trade', 'NDTV', 4),
    art('Did the UAE Pass Sensitive US Military Technology to China?', 'The National Interest', 3),
    art('Marsa LNG\u2019s first bunkering vessel, Monte Shams, delivered in China for service at Oman\u2019s Sohar Port', 'Oil & Gas Middle East', 3),
    art('China warns Japan to \u2018stop crossing the line\u2019 on Taiwan', 'Inquirer.net', 1),
]


class Headlines(unittest.TestCase):
    def test_every_line_of_the_three_sets(self):
        wrong = []
        with open(os.path.join(ROOT, 'tests', 'china_gulf_headlines.tsv'), encoding='utf-8') as f:
            rows = f.read().splitlines()
        for row in rows:
            if row.startswith('#') or not row.strip():
                continue
            line, level, head = row.rstrip('\n').split('\t')
            got = {k: C.level_of(k, v) for k, v in C.classify(head).items()}
            want = {} if line == 'none' else set(line.split('+'))
            if (not want and got) or (want and (set(got) != want or got[line.split('+')[0]] != int(level))):
                wrong.append((line, level, head, got))
        self.assertEqual(wrong, [])

    def test_parts_for_the_houthis_are_not_arms_for_riyadh(self):
        """The first live scan, Dec 27 2026. A stored report is read again by today's rules."""
        head = art('Khalid bin Salman\u2019s Smile in Beijing: Saudi Oil Flows to China, Missile Parts Flow to the Houthis', 'Yemen Online', 1)
        box = Box({C.REPORTS_KEY % 'saudi_arabia': {'rows': [{'line': 'saudi_arabia', 'kind': 'arms', 'title': head['title'].rpartition(' - ')[0], 'outlet': 'Yemen Online', 'url': '', 'when': head['published']}]}})
        p = scan('saudi_arabia', WEEK + [head], box)
        self.assertEqual((p['level'], p['live_threads']), (2, ['military']))
        self.assertNotIn('Houthis', p['top_signal'])
        self.assertEqual(scan('yemen', [head], box)['level'], 2)

    def test_a_long_headline_does_not_stall_the_scan(self):
        t = time.time()
        for w in ('China Saudi missiles deal ', 'Chinese ship hit by drone Houthi tanker ', 'US warns UAE over Chinese port base chips '):
            C.classify((w * 12)[:260])
        self.assertLess(time.time() - t, 1.5)


class ThisWeek(unittest.TestCase):
    def test_two_lines_light_and_three_stay_quiet(self):
        box = Box()
        got = {line: scan(line, WEEK, box) for line in C.LINES}
        self.assertEqual({k: v['level'] for k, v in got.items()}, {'saudi_arabia': 2, 'yemen': 2, 'uae': 1, 'iraq': 1, 'oman': 1})
        self.assertIn('Asharq Al-Awsat', got['saudi_arabia']['top_signal'])
        self.assertTrue(got['yemen']['plain'].startswith('Reports link Chinese arms or parts to the Houthis.'))
        for p in got.values():
            self.assertLessEqual(len(p['why']), 240)
            self.assertEqual(bool(p['signal_url']), p['level'] >= 2)           # a lit line always has a headline to open

    def test_the_trackers_articles_are_never_touched(self):
        arts = copy.deepcopy(WEEK)
        scan('saudi_arabia', arts, more=[art('China sells missiles to Saudi Arabia', 'X')])
        self.assertEqual(arts, WEEK)


class TwoOutlets(unittest.TestCase):
    HIT = 'Houthi missile hits Chinese-owned tanker in Red Sea'

    def test_one_outlet_is_l2_and_two_are_l3(self):
        one = scan('yemen', [art(self.HIT, 'Reuters')])
        self.assertEqual(one['level'], 2)
        self.assertIn('Only one source', one['plain'])
        self.assertEqual(scan('yemen', [art(self.HIT, 'Reuters'), art('Chinese tanker struck by Houthi drone', 'BBC')])['level'], 3)

    def test_outlets_that_repeat_one_report_count_as_one(self):
        same = [art(self.HIT, o) for o in ('Reuters', 'Arab News', 'MSN')]
        self.assertEqual(scan('yemen', same)['level'], 2)
        relayed = [art('Saudi Arabia received Chinese fighter jets, Bloomberg reports', 'MSN'), art('Bloomberg: Chinese fighter jets delivered to Saudi Arabia', 'Haaretz')]
        self.assertEqual(scan('saudi_arabia', relayed)['level'], 2)

    def test_two_reports_far_apart_do_not_confirm_each_other(self):
        self.assertEqual(scan('yemen', [art(self.HIT, 'Reuters', 0.5), art('Chinese tanker struck by Houthi drone', 'BBC', 5)])['level'], 2)

    def test_a_death_on_one_outlet_still_confirms_the_hit(self):
        got = scan('yemen', [art(self.HIT, 'Reuters'), art('Three Chinese sailors killed in Houthi attack on tanker', 'BBC')])
        self.assertEqual(got['level'], 3)

    def test_an_event_stays_seven_days_after_its_newest_report(self):
        box = Box()
        scan('yemen', [art(self.HIT, 'Reuters', 3), art('Chinese tanker struck by Houthi drone', 'BBC', 1)], box)
        self.assertEqual(scan('yemen', [], box, NOW + timedelta(days=5.9))['level'], 3)      # the first report is nine days old by now
        self.assertLess(scan('yemen', [], box, NOW + timedelta(days=6.2))['level'], 2)


class TheAttackersLine(unittest.TestCase):
    KUWAIT = [art('Iranian strike hits Chinese firm\u2019s building in Kuwait, killing worker', 'Arab News'), art('Kuwait says Iranian drone attack killed Chinese worker', 'AFP')]

    def test_an_iranian_strike_in_kuwait_goes_to_iran(self):
        box = Box()
        self.assertIsNone(scan('kuwait', self.KUWAIT, box))                    # Kuwait has no line to China
        self.assertNotIn('spoke:china:kuwait', box)
        quiet = {'level': 2, 'hub': 'china', 'country': 'iran', 'plain': 'loosening', 'node_class': 'peer'}
        got = C.for_iran(quiet, [], box.get, box.put, NOW)
        self.assertEqual((got['level'], got['node_class']), (3, 'peer'))
        self.assertIn('Kuwait', got['top_signal'])

    def test_a_weaker_event_leaves_irans_own_reading_alone(self):
        quiet = {'level': 2, 'hub': 'china', 'country': 'iran', 'plain': 'loosening'}
        self.assertIs(C.for_iran(quiet, [art('Iran says facilitated Chinese ships\u2019 passage through Hormuz')], Box().get, Box().put, NOW), quiet)

    def test_a_us_strike_lights_nothing(self):
        self.assertEqual(C.classify('US strike in Iraq kills two Chinese engineers'), {})


class Safe(unittest.TestCase):
    def test_a_broken_store_never_stops_a_scan(self):
        def down(*a, **k):
            raise RuntimeError('down')
        self.assertIsNone(C.run('iraq', WEEK, down, down, lambda c: [], NOW))
        self.assertIsNone(C.run('iraq', [None, 5, {}], Box().get, down, lambda c: [], NOW))

    def test_the_search_waits_out_a_refusal_in_a_scan_but_not_on_a_page(self):
        import threading
        names, kept = [], C._search

        def fake(line, out):
            t = threading.current_thread()
            names.append(t.name.startswith('ThreadPoolExecutor'))
            out.append({'title': 'x'})
        C._search = fake
        try:
            got = []
            t = threading.Thread(target=lambda: got.extend(C.search('saudi_arabia')))   # a tracker's own scan thread
            t.start()
            t.join(5)
            C.search('saudi_arabia')                                                    # the main thread, like a page request
        finally:
            C._search = kept
        self.assertEqual((names, len(got)), ([False, True], 1))
        import search_health
        self.assertGreater(C.SEARCH_WAIT, search_health.WAIT_MAX + 2 * 12)

    def test_a_refused_search_says_so_in_the_log(self):
        import contextlib
        import io
        import types
        kept, log, got = sys.modules.get('requests'), io.StringIO(), []
        sys.modules['requests'] = types.SimpleNamespace(get=lambda *a, **k: types.SimpleNamespace(status_code=503, content=b''))
        try:
            with contextlib.redirect_stdout(log):
                C._search('saudi_arabia', got)
        finally:
            sys.modules.pop('requests')
            if kept:
                sys.modules['requests'] = kept
        self.assertEqual(got, [])
        self.assertIn('saudi_arabia search refused: status 503', log.getvalue())

    def test_social_posts_and_old_stories_do_not_count(self):
        self.assertEqual(scan('yemen', [{'title': 'Houthi missile hits Chinese tanker', 'source': 'Telegram @x', 'url': 'https://t.me/x/1', 'published': NOW.isoformat()}])['level'], 0)
        self.assertEqual(scan('yemen', [art('Houthi missile hits Chinese tanker', 'BBC', 12)])['level'], 0)

    def test_the_wheel_knows_all_five(self):
        import spoke_wheel_reader as W
        classes = W.HUB_REGISTRY['china']['node_classes']
        self.assertEqual({k: classes.get(k) for k in C.LINES}, C.CLASSES)

    def test_iran_line_is_saved_once(self):
        saved, real = [], (hub_spokes.save, C.for_iran)
        hub_spokes.save, C.for_iran = saved.append, lambda p, a: dict(p, level=3)
        try:
            hub_spoke_countries.run('china', 'iran', [art('China buys Iranian oil')])
        finally:
            hub_spokes.save, C.for_iran = real
        self.assertEqual([p['level'] for p in saved], [3])


if __name__ == '__main__':
    unittest.main()
