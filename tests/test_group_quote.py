"""Tests for group_quote.py. Run: python3 tests/test_group_quote.py
Lines marked REAL are headlines published in December 2026. The others are written for the test."""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import group_quote as g

NOW = datetime.now(timezone.utc)


def art(title, outlet='Reuters', days=1, desc='', url='', **more):
    return dict({'title': title, 'source': outlet, 'url': url or 'https://example.org/%d' % (abs(hash(title)) % 10 ** 9),
                 'published': (NOW - timedelta(days=days)).isoformat(), 'description': desc}, **more)


def line(level=2):
    return {'level': level, 'top_signal': 'Niger: group named in 1 report(s), kinetic L2'}


class Pick(unittest.TestCase):
    def test_mozambique_real(self):
        got = g.best([
            art('Mozambique faces renewed insurgency concerns after attack in Niassa', 'EWN'),                       # REAL
            art('34 killed in attack on church in Mozambique', 'Report.az'),                                          # REAL, names no group
            art('Mozambique: ISIS-linked militants behead 34 Christians abducted from church, burn homes', 'The Daily Jagran', 2),   # REAL
        ], 'is_mozambique', 'mozambique')
        self.assertIn('ISIS-linked militants', got['title'])
        self.assertEqual(got['outlet'], 'The Daily Jagran')

    def test_group_named_only_in_the_text(self):
        a = art('At least 30 civilians killed by armed men in eastern Burkina Faso, local sources say', 'Africanews', desc='JNIM, linked to al-Qaeda, is active there.')   # REAL headline
        self.assertEqual(g.best([a], 'jnim', 'burkina_faso')['title'], a['title'])
        self.assertIsNone(g.best([dict(a, description='')], 'jnim', 'burkina_faso'))
        named = art('JNIM fighters kill 12 soldiers near Djibo', 'RFI', 3)
        self.assertEqual(g.best([a, named], 'jnim', 'burkina_faso')['title'], named['title'])

    def test_right_country(self):
        for title, group, country, ok in (
                ('Islamic State attack kills 20 in Tillaberi', 'is_sahel', 'niger', True),
                ('ISWAP fighters attack army base in Borno', 'is_sahel', 'niger', False),
                ('Islamic State fighters raid villages in Niger State', 'is_sahel', 'niger', False),
                ('Al-Shabaab attack kills six police officers in Kenya', 'shabaab', 'somalia', False),
                ('Somalia says airstrike killed al-Shabaab bomb commander', 'shabaab', 'somalia', True),              # REAL
                ('Hezbollah cell broken up in Kuwait', 'hizballah', 'lebanon', False),
                ('Hezbollah vows to answer the strike', 'hizballah', 'lebanon', True),
                ("Israel strikes bus carrying 'Hezbollah weapons' near Tripoli", 'hizballah', 'lebanon', True),       # REAL
                ('Kataib Hezbollah fires drones at a US base', 'hizballah', 'lebanon', False),
                ('Polícia Federal prende no RJ suspeito de ligação com Hezbollah no Brasil', 'hizballah', 'brazil', True),
                ('ADF rebels kill 10 villagers in Ituri', 'adf', 'drc', True),
                ('Insurgentes atacam aldeia em Cabo Delgado', 'is_mozambique', 'mozambique', True)):
            with self.subTest(title):
                self.assertEqual(bool(g.best([art(title)], group, country)), ok)

    def test_text_that_names_the_country_does_not_save_a_headline_about_another(self):
        self.assertIsNone(g.best([art('JNIM attacks army post in Benin', desc='The group is based in Burkina Faso and Mali.')], 'jnim', 'mali'))

    def test_never_quoted(self):
        t = 'Al-Shabaab attack kills 12 in Mogadishu'
        good = art(t)
        for bad in (art(t, days=9), dict(good, published=''), dict(good, url=''), dict(good, source='Google News - somalia attack'), art(t, 'Telegram/africa'),
                    dict(good, url='https://t.me/abc/1'), dict(good, voice='voice_of_shabaab'), dict(good, url='javascript:alert(1)')):
            self.assertIsNone(g.best([bad], 'shabaab', 'somalia'), bad)
        self.assertTrue(g.best([good], 'shabaab', 'somalia'))
        for junk in (None, [], [None, 3, {}, {'title': None}], [{'title': 'x', 'url': 5}]):
            self.assertIsNone(g.best(junk, 'shabaab', 'somalia'))

    def test_the_trackers_rating_then_the_act(self):
        got = g.best([art('Hezbollah lawmaker warns Beirut government', escalation_level=2, days=0), art("Israel strikes bus carrying 'Hezbollah weapons' near Tripoli", 'Naharnet', escalation_level=4)], 'hizballah', 'lebanon')
        self.assertEqual(got['outlet'], 'Naharnet')
        got = g.best([art('Al-Shabaab threatens Mogadishu', days=0), art('Al-Shabaab bomb kills 9 in Mogadishu', days=2)], 'shabaab', 'somalia')
        self.assertIn('kills 9', got['title'])

    def test_the_groups_own_act_first(self):
        got = g.best([art('Puntland forces kill ISIS fighters in Cal Miskaad, Somalia', days=0), art('ISIS attack on Puntland base in Somalia kills 6 soldiers', 'Hiiraan', days=2)], 'is_somalia', 'somalia')
        self.assertEqual(got['outlet'], 'Hiiraan')
        got = g.best([art('Somalia says airstrike killed al-Shabaab bomb commander', days=1)], 'shabaab', 'somalia')
        self.assertTrue(got)                                # an act against the group is still news about it

    def test_a_fact_check_is_not_the_event(self):
        self.assertIsNone(g.best([art('Fact check: video does not show Islamic State attack in Niger')], 'is_sahel', 'niger'))

    def test_outlets_and_titles(self):
        a = art('Al-Shabaab attack kills 12 in Mogadishu - Garowe Online', 'GoogleNews')
        got = g.best([a], 'shabaab', 'somalia')
        self.assertEqual((got['title'], got['outlet']), ('Al-Shabaab attack kills 12 in Mogadishu', 'Garowe Online'))
        self.assertEqual(g.outlet({'title': 'X happens - Reuters', 'outlet': 'reuters'}), 'Reuters')
        long = ('Hezbollah says it will not give up its weapons while Israel keeps its soldiers in the south of Lebanon and strikes the - Naharnet')[:120]
        self.assertLess(len(long), 121)
        self.assertNotIn('Naha', g.headline({'title': long, 'source': 'Naharnet'}))
        self.assertTrue(g.headline({'title': 'word ' * 23 + 'abcde', 'source': 'Naharnet'}).endswith('\u2026'))

    def test_gdelt_dates(self):
        a = dict(art('Al-Shabaab attack kills 12 in Mogadishu'), published=NOW.strftime('%Y%m%dT%H%M%SZ'))
        self.assertTrue(g.best([a], 'shabaab', 'somalia'))
        self.assertIsNone(g.best([dict(a, published='20250101T000000Z')], 'shabaab', 'somalia'))


class Put(unittest.TestCase):
    def test_lit_line(self):
        out = g.put(line(3), [art('Islamic State attack kills 20 in Tillaberi', 'AFP', url='https://afp.example/1')], 'is_sahel', 'niger', 'Niger', 'The Islamic State')
        self.assertEqual((out['level'], out['signal_url']), (3, 'https://afp.example/1'))
        self.assertEqual(out['top_signal'], 'Niger: "Islamic State attack kills 20 in Tillaberi" (AFP)')
        self.assertEqual(out['plain'], 'The Islamic State is in the news in Niger this week.')

    def test_no_headline_no_light(self):
        out = g.put(line(4), [], 'is_sahel', 'niger', 'Niger', 'The Islamic State')
        self.assertEqual((out['level'], out['held_from'], out['signal_url'], out['plain']), (1, 4, '', ''))
        self.assertIn('stays quiet', out['top_signal'])

    def test_quiet_line_is_left_alone(self):
        self.assertEqual(g.put({'level': 1, 'top_signal': 'x'}, [art('Islamic State attack kills 20 in Tillaberi')], 'is_sahel', 'niger', 'Niger', 'IS'), {'level': 1, 'top_signal': 'x'})

    def test_sourced(self):
        a = art('Rwanda sends 300 more police officers to Mozambique', 'KT Press', url='https://ktpress.example/2')
        said = {'level': 2, 'top_signal': 'Mozambique: Rwanda force at L2 -- "%s"' % a['title'][:110]}
        out = g.sourced(dict(said), a)
        self.assertEqual((out['level'], out['signal_url'], out['top_signal']), (2, 'https://ktpress.example/2', 'Mozambique: "%s" (KT Press)' % a['title']))
        other = {'level': 2, 'top_signal': 'Mali: mines exports hit -- the state took over the mine'}
        self.assertEqual(g.sourced(dict(other), a), other)
        self.assertEqual(g.sourced(dict(said), {}), said)

    def test_line_survives_the_reader(self):
        """The wheel shows the headline whole, and its link."""
        import spoke_wheel_reader as r
        out = g.put(line(2), [art('Islamic State attack kills 20 in Tillaberi ' + 'and more words ' * 12, 'A very long outlet name indeed, of Niamey')], 'is_sahel', 'niger', 'Niger', 'The Islamic State')
        self.assertLessEqual(len(out['top_signal']), 240)
        self.assertEqual(r._spoke_signal('isis', 'niger', out, 'lit'), out['top_signal'])
        self.assertEqual(r._character(out, 'lit')['signal_url'], out['signal_url'])


if __name__ == '__main__':
    unittest.main()
