"""An attack from Iraq on another country: the level, the lines and the text."""
import os
import sys
import time
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import iraq_hold as H
import iraq_launch as L
import me_regional_bluf as B
import spoke_wheel_reader as W

NOW = datetime(2026, 12, 27, 18, tzinfo=timezone.utc)
CLAIM = ("Kataib Hezbollah claims drone attack on US base in Kuwait", "Iraq's Kataib Hezbollah claims responsibility for drone attack on Kuwait")
STRIKE = ('US strike on vehicle kills four in southern Iraq', 'Iraq condemns U.S. strike that killed 3 Iranians', 'Iraq condemns US airstrike as breach of sovereignty')


def art(title, outlet, days=1.0):
    return {'title': '%s - %s' % (title, outlet), 'published': (NOW - timedelta(days=days)).isoformat(), 'url': 'https://example.org/' + outlet.replace(' ', ''), 'source': 'Google News'}


def arts(*titles, **kw):
    return [art(t, 'Outlet %d' % i, kw.get('days', 1.0)) for i, t in enumerate(titles)]


def scan(items, store=None, now=NOW):
    store = {} if store is None else store
    out = H.state(items, store.get, lambda k, v, ttl=None: store.__setitem__(k, v) or True, now=now)
    return out['level'], out['info']


class Harm(unittest.TestCase):
    def test_what_counts_as_harm(self):
        for place, heads in {
            'kuwait': ['Drone attack from Iraq injures two in Kuwait', 'Kuwait: drones from Iraq hit border post, damage but no casualties', 'Kuwait airport damaged in drone attack',
                       'Pro-Iran militia drone attack wounds three US troops in Kuwait', 'إصابة جنديين في هجوم بمسيرات على الكويت', 'أضرار في قاعدة بالكويت جراء هجوم بمسيرات من العراق'],
            'jordan': ['Drone launched by Iraqi militia kills US soldier in Jordan'],
        }.items():
            for h in heads:
                self.assertTrue(H.harm_in(h, place), h)

    def test_what_does_not(self):
        for h in ('Kuwait says no damage or injuries in drone attack from Iraq', 'Iranian missile attack on Kuwait kills two', 'Kataib Hezbollah says it destroyed radar in Kuwait drone attack',
                  'Two Italians killed in Kuwait drone attack last month', 'Four killed in US strike in Iraq after Kuwait drone attack', 'US strike kills four after Kuwait attack',
                  'Five killed in Iraq attack, drones target Kuwait, tankers struck off Oman', 'US drone strike kills four in Iraq; Kuwait condemns attack',
                  'الكويت تتصدى لهجوم مسيرات دون إصابات أو أضرار', 'مقتل أربعة في غارة أمريكية بالعراق بعد الهجوم على الكويت'):
            self.assertFalse(H.harm_in(h, 'kuwait'), h)


class Answers(unittest.TestCase):
    def test_an_answer_is_about_this_attack(self):
        for h in ('Kuwait condemns drone attacks launched from Iraqi territory', 'Kuwait condemns drone attack on its territory', '\u0627\u0644\u0643\u0648\u064a\u062a \u062a\u062f\u064a\u0646 \u0627\u0644\u0647\u062c\u0645\u0627\u062a \u0628\u0645\u0633\u064a\u0631\u0627\u062a \u0645\u0646 \u0627\u0644\u0639\u0631\u0627\u0642'):
            self.assertTrue(H.answer_of(h, 'kuwait'), h)
        for h in ('Kuwait condemns attack on military patrol in Chad', '\u0627\u0644\u0643\u0648\u064a\u062a \u062a\u062f\u064a\u0646 \u0627\u0644\u0647\u062c\u0648\u0645 \u0639\u0644\u0649 \u062f\u0648\u0631\u064a\u0629 \u0639\u0633\u0643\u0631\u064a\u0629 \u0641\u064a \u062a\u0634\u0627\u062f'):
            self.assertFalse(H.answer_of(h, 'kuwait'), h)

    def test_a_fact_check_is_no_attack(self):
        self.assertFalse(H.iran_hits('Old Video Does Not Depict Iranian Strikes on U.S. Bases in Kuwait', 'kuwait'))
        self.assertTrue(H.iran_hits('Iran fires missiles at US base in Kuwait', 'kuwait'))


class Level(unittest.TestCase):
    def test_no_damage_is_l3_and_damage_on_two_outlets_is_l4(self):
        self.assertEqual(scan(arts(*CLAIM))[0], 3)
        hurt = arts(*CLAIM) + [art('Drone attack from Iraq injures two in Kuwait', 'X')]
        self.assertEqual(scan(hurt)[0], 3)                                  # one outlet reports harm
        self.assertEqual(scan(hurt + [art('Kuwait airport damaged in drone attack', 'Y')])[0], 4)

    def test_the_attackers_word_is_a_launch_and_never_harm(self):
        for t in ('Kataib Hezbollah claims it destroyed US radar in Kuwait drone attack', 'Kataib Hezbollah claims damage to US base in Kuwait', 'كتائب حزب الله تعلن تدمير رادار أمريكي في الكويت'):
            self.assertEqual(scan([art(t, 'A'), art(t, 'B')])[0], 3, t)

    def test_harm_must_belong_to_this_attack(self):
        old = [art('Kuwait airport damaged in drone attack', 'X', 5), art('Drone attack wounds two in Kuwait', 'Y', 5)]
        self.assertEqual(scan(arts(*CLAIM) + old)[0], 3)                    # four days earlier, no attacker named

    def test_two_countries_do_not_confirm_each_other(self):
        one = [art('Kataib Hezbollah attacks US base in Kuwait', 'A'), art('Iraqi militia launches drones at Jordan', 'B')]
        lv, info = scan(one)
        self.assertEqual((lv, sorted((e['place'], e['level']) for e in info['launches'])), (2, [('jordan', 2), ('kuwait', 2)]))

    def test_a_country_that_condemns_or_stands_with_the_target_is_no_target(self):
        for h in ('Jordan condemns drone attack on Kuwait from Iraq', 'Jordan stands with Kuwait after drone attack from Iraq', 'Kuwait attacked by drones from Iraq; Jordan, Saudi Arabia, UAE condemn',
                  'الأردن يؤكد تضامنه مع الكويت بعد استهدافها بمسيرات من العراق', "Jordan's king calls Kuwait emir after Kataib Hezbollah drone attack"):
            self.assertEqual(H.targets_of(h), ['kuwait'], h)
        self.assertEqual(H.targets_of('Iraqi militias attack US bases in Kuwait and Jordan'), ['kuwait', 'jordan'])

    def test_a_withdrawn_report_or_a_fact_check_is_no_event(self):
        for h in ('Iraq reports deaths in airstrike blamed on US, Israel then backtracks', 'العراق يتراجع عن إعلان مقتل جنود في غارة أمريكية', 'Old Video Does Not Depict Iranian Strikes on U.S. Bases in Kuwait'):
            self.assertEqual((H.classify(h), H.iran_hits(h, 'kuwait')), ('', False), h)
        self.assertTrue(H.iran_hits('Iran launches missiles at US base in Kuwait', 'kuwait'))

    def test_the_answer_is_about_this_attack(self):
        self.assertFalse(H.answer_of('الكويت تدين الهجوم على دورية عسكرية في تشاد', 'kuwait'))
        self.assertFalse(H.answer_of('Kuwait condemns attack on military patrol in Chad', 'kuwait'))
        for h in ('Kuwait condemns drone attack launched from Iraq, cites right to self-defense', 'الكويت تدين استهداف أراضيها بطائرات مسيرة'):
            self.assertTrue(H.answer_of(h, 'kuwait'), h)

    def test_the_page_says_when_it_began_and_quotes_baghdads_no(self):
        items = [art('US strike on vehicle kills four in southern Iraq', 'Reuters', 5), art('Iraq reports deaths in airstrike blamed on US, Israel then backtracks', 'Ynetnews', 3),
                 art('US airstrike kills three in Iraq', 'Blog', 3), art('Iraq condemns US airstrike as breach of sovereignty', 'The National', 4.8), art('Iraq condemns U.S. strike that killed 3 Iranians', 'Small Site', 4.5)]
        lv, info = scan(items)
        self.assertEqual((lv, info['trigger'], info['since'][:10], info['item']['outlet']), (4, 'strike', '2026-12-22', 'The National'))

    def test_a_change_of_the_rules_reads_the_week_again(self):
        store = {H.KEY: {'version': '1.0.0', 'last_scan': (NOW - timedelta(hours=6)).isoformat(), 'events': {'strike': {'since': NOW.isoformat(), 'last': NOW.isoformat(), 'refused': True, 'outlets': 2, 'items': [], 'item': {'title': 'old', 'outlet': 'x', 'url': ''}}}}}
        self.assertEqual(scan(arts(*CLAIM), store)[0], 3)

    def test_the_us_strike_alone_keeps_iraq_at_l4(self):
        self.assertEqual(scan(arts(*STRIKE, days=5) + arts(*CLAIM))[0], 4)

    def test_iran_attacks_on_kuwait_never_touch_iraq(self):
        lv, info = scan(arts('Iran launches missiles at Kuwait', "Iran's IRGC says it hits US Patriot missile site at Kuwait military base", 'Kuwait intercepts Iranian drone, missiles', 'Iranian missile attack on Kuwait kills two'))
        self.assertEqual((lv, info['launches'], info['iran_hits']['kuwait']['level'], info['iran_hits']['kuwait']['us']), (2, [], 3, True))

    def test_seven_days(self):
        s = {}
        scan(arts(*CLAIM, days=0.1), s)
        self.assertEqual([scan([], s, NOW + timedelta(days=d))[0] for d in (6.5, 7.1)], [3, 2])


class Lines(unittest.TestCase):
    def test_every_line_is_lit(self):
        got = L.lines(scan(arts(*CLAIM))[1], NOW)
        self.assertEqual({k: v['level'] for k, v in got.items()}, {'iran:iraq': 3, 'iran:kuwait': 3, 'us:iraq': 3, 'us:kuwait': 3})
        for v in got.values():
            self.assertTrue(v['signal_url'].startswith('https://') and v['plain'] and v['why'] and '"' in v['top_signal'])

    def test_one_outlet_lights_a_line_and_sets_no_level(self):
        lv, info = scan(arts(CLAIM[0]))
        self.assertEqual((lv, {v['level'] for v in L.lines(info, NOW).values()}), (2, {2}))
        self.assertEqual(H.iran_line(info, now=NOW)['level'], 2)
        self.assertIsNone(L.story(info, NOW))

    def test_no_us_line_without_a_us_target(self):
        got = L.lines(scan(arts('Iraqi militia launches drones at Saudi oil site', 'Saudi Arabia intercepts drones launched from Iraq'))[1], NOW)
        self.assertEqual(sorted(got), ['iran:iraq', 'iran:saudi_arabia'])

    def test_reader_takes_the_stronger_line_and_quiet_otherwise(self):
        store = {'spoke:us:iraq': {'level': 4, 'ts': datetime.now(timezone.utc).isoformat(), 'top_signal': 'Iraq: "own" (A)'}, W.EVENT_LINES_KEY: L.lines(scan(arts(*CLAIM))[1], datetime.now(timezone.utc))}
        keep, W._redis_get_json = W._redis_get_json, store.get
        try:
            W._event_lines.update(at=0.0, lines={})
            self.assertEqual(W._resolve_spoke('us', 'iraq', {})[1], 'spoke_key')
            self.assertEqual([(W._resolve_spoke(h, 'kuwait', {})[0]['level'], W._resolve_spoke(h, 'kuwait', {})[1]) for h in ('us', 'iran')], [(3, 'event')] * 2)
            self.assertNotEqual(W._resolve_spoke('isis', 'kuwait', {})[1], 'event')
            store[W.EVENT_LINES_KEY] = {}
            W._event_lines.update(at=0.0, lines={})
            self.assertIsNone(W._resolve_spoke('iran', 'kuwait', {})[0])
        finally:
            W._redis_get_json = keep
            W._event_lines.update(at=time.time(), lines={})
        self.assertEqual((W._node_class('iran', 'kuwait'), W._node_class('us', 'kuwait')), ('friction', 'base_host'))

    def test_kuwaits_own_tracker_is_the_only_writer_of_its_lines(self):
        store = {}
        L.run(scan(arts(*CLAIM))[1], arts(*CLAIM), store.get, lambda k, v, ttl=None: store.__setitem__(k, v), NOW)
        self.assertEqual(sorted(store), [L.STORY_KEY, L.LINES_KEY])       # no spoke:iran:kuwait, no spoke:us:kuwait
        self.assertIn('iran:kuwait', store[L.LINES_KEY])                  # the event still lights the line on the wheel


class Text(unittest.TestCase):
    def story(self, *more):
        return L.story(scan(arts(*(CLAIM + more)))[1], NOW)

    def test_it_reports_only_what_is_reported(self):
        t = self.story()
        self.assertIn('Kataib Hizballah says that it attacked', t['iraq']['reported'])
        self.assertIn('group\u2019s own claim', t['iraq']['reported'])
        self.assertIn('No two outlets report damage', t['iraq']['reported'])
        self.assertIn('found no headline with an answer', t['kuwait']['means'][0]['text'])
        self.assertIn('Kuwait condemns drone attacks launched from Iraq', self.story('Kuwait condemns drone attacks launched from Iraq')['kuwait']['means'][0]['text'])

    def test_every_page_has_its_part(self):
        t = self.story()
        self.assertEqual([m['who'] for m in t['iraq']['means']], ['In Iraq', 'Iran and its partners', 'US forces', 'Kuwait', 'The Gulf and oil'])
        self.assertTrue(t['iran']['headline'] and t['kuwait']['headline'] and t['region'] and len(t['iraq']['watch']) == 6)
        self.assertNotIn('\u2014', str(t))

    def test_region_block(self):
        raw = {'level_hold': {'launch': self.story()}}
        md = B._build_bluf_prose_v2({'label': 'X', 'peak_level': 4}, {'iraq': {'raw': raw, 'levels': {'threat': 4}}})
        self.assertIn('Across the Borders', [b['label'] for b in B._me_prose_v2_to_blocks(md)])
        self.assertIn('Baghdad can stop the next launch', md)


if __name__ == '__main__':
    unittest.main()
