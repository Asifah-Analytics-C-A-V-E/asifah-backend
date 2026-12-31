"""Lebanon's line on the Hizballah wheel shows a headline, its outlet and its link, and Lebanon's level is only
read. Run: python3 tests/test_lebanon_hizballah_line.py  (No network. The headlines are written for the test.)"""
import contextlib
import io
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
with contextlib.redirect_stdout(io.StringIO()):
    import rhetoric_tracker as RT

NOW = datetime.now(timezone.utc)


def art(title, outlet, n, days=1):
    return {'title': '%s - %s' % (title, outlet), 'url': 'https://paper.example/%d' % n, 'source': outlet, 'published': (NOW - timedelta(days=days)).isoformat()}


def line(level, arts):
    keys = {}
    result = {'theatre_escalation_level': 4, 'actors': {'hezbollah_military': {'max_escalation_level': level, 'top_articles': arts}, 'hezbollah_political': {'max_escalation_level': 1, 'top_articles': []}}}
    with mock.patch.object(RT, '_redis_get', lambda *a, **k: None), mock.patch.object(RT, '_redis_set', lambda k, v, *a, **kw: keys.__setitem__(k, v) or True), \
            contextlib.redirect_stdout(io.StringIO()):
        RT._write_crosstheater_signal(result)
    return keys['spoke:hizballah:lebanon'], result


class Line(unittest.TestCase):
    def test_headline_outlet_link(self):
        got, _ = line(3, [art('Beirut airport road reopens', 'Outlet A', 1), art('Hezbollah threatens to block the government in Lebanon', 'Outlet B', 2)])
        self.assertEqual((got['level'], got['signal_url']), (3, 'https://paper.example/2'))
        self.assertEqual(got['top_signal'], 'Lebanon: "Hezbollah threatens to block the government in Lebanon" (Outlet B)')

    def test_no_headline(self):
        got, result = line(3, [art('Hezbollah threatens to block the government in Lebanon', 'Outlet B', 2, days=30)])
        self.assertEqual((got['level'], got['theatre_level'], result['theatre_escalation_level']), (1, 4, 4))


if __name__ == '__main__':
    unittest.main()
