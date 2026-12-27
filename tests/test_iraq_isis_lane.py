"""Run: python tests/test_iraq_isis_lane.py   (no network, no Redis)

Dec 27 2026: Iraq's page showed ISIS at L2 with 0 ISIS stories. The only cause was
the Arabic name of Iraq's Counter-Terrorism Service, in stories about its operation
against Kataib Hizballah. These checks keep the ISIS lane on stories about ISIS.
"""
import contextlib
import io
import os
import sys
import unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
try:
    with contextlib.redirect_stdout(io.StringIO()):
        import rhetoric_tracker_iraq as iraq
except ImportError as e:                       # flask or requests is not installed here
    iraq, WHY = None, str(e)


def art(title, outlet):
    return {'title': '%s - %s' % (title, outlet), 'url': 'https://example.com/a', 'source': 'gnews',
            'published': 'Sun, 27 Dec 2026 12:00:00 GMT', 'description': ''}


def read(*arts):
    with contextlib.redirect_stdout(io.StringIO()):
        actors, lanes = iraq.classify_articles(list(arts))
    return lanes['isis_max_level'], actors['isis_iraq']['statement_count']


@unittest.skipIf(iraq is None, 'the Iraq tracker cannot be imported here')
class IsisLane(unittest.TestCase):
    def test_the_counter_terrorism_service_is_not_isis(self):
        # REAL headline: the Service deploys against Kataib Hizballah.
        t = 'انتشار قوات مكافحة الإرهاب في جميع المحافظات العراقية وسط تصاعد التوتر مع كتائب حزب الله'
        self.assertEqual(read(art(t, 'A'), art(t, 'B')), (0, 0))

    def test_a_place_is_not_isis(self):
        self.assertEqual(read(art('Floods close roads in Anbar and Diyala, Iraq', 'A')), (0, 0))

    def test_a_lit_lane_always_has_its_stories(self):
        level, stories = read(art('ISIS attack kills 3 soldiers in Diyala, Iraq', 'Reuters'),
                              art('ISIS attack kills three Iraqi soldiers in Diyala', 'Rudaw'))
        self.assertEqual((level, stories), (3, 2))
        self.assertEqual(read(art('Daesh activity: نشاط داعش في العراق', 'A')), (2, 1))

    def test_one_outlet_stops_at_l2(self):
        self.assertEqual(read(art('ISIS attack kills 3 soldiers in Diyala, Iraq', 'Reuters')), (2, 1))

    def test_an_isis_story_from_syria_is_not_iraqs(self):
        level, stories = read(art('ISIS attack kills 4 in Homs, Syria', 'Reuters'), art('ISIS attack in Homs, Syria', 'BBC'))
        self.assertLess(level, 2)
        self.assertEqual(stories, 0)

    def test_old_totals_and_leftover_weapons_stay_low(self):
        for t in ('Iraq: 90 ISIS attack plots foiled in 2026', 'العراق يعلن ضبط 74 صاروخا من مخلفات تنظيم "داعش" نشاط داعش'):
            self.assertLess(read(art(t, 'A'), art(t, 'B'))[0], 2, t)


if __name__ == '__main__':
    unittest.main()
