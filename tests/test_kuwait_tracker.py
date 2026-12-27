"""rhetoric_tracker_kuwait.py and its wiring: one level everywhere, lines that lift nothing, and the
regional summary. No network, no Redis. Run: python3 -m unittest tests.test_kuwait_tracker"""
import copy
import os
import re
import sys
import time
import unittest
from datetime import timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import kuwait_hold as K  # noqa: E402
import rhetoric_tracker_kuwait as R  # noqa: E402
from tests.test_kuwait_hold import FAR, NOW, WEEK, Box, art, pair  # noqa: E402


def build(arts, now=NOW, box=None):
    box = box if box is not None else Box()
    S = R.score_articles(arts, now=now, redis_get=box.read, redis_set=box.write)
    hubs = R.wheel_lines(S, box.read, box.write)
    return R.build_result(S, arts, {}, {}, hubs, 7, time.time()), box


class Result(unittest.TestCase):
    def test_this_week(self):
        r, box = build(WEEK)
        self.assertEqual((r['theatre_level'], r['theatre_label'], r['composite_level'], r['kinetic_level']), (4, 'Coercion', 4, 4))
        self.assertTrue(r['executive_summary'].startswith('Kuwait is at L4, which means a \u201ccoercion\u201d posture, because Kuwait was attacked 4 times in 30 days'))
        self.assertEqual({k: r['actor_summaries'][k]['level'] for k in ('iran', 'militias', 'us', 'home')}, {'iran': 4, 'militias': 3, 'us': 4, 'home': 0})
        self.assertEqual([x['id'] for x in r['red_line_rows'] if x['status'] == 'BREACHED'], ['campaign', 'launch'])
        self.assertEqual((box['spoke:iran:kuwait']['level'], box['spoke:us:kuwait']['node_class']), (4, 'base_host'))
        self.assertIsInstance(r['so_what'], dict)                # the regional summary calls .get on it
        self.assertGreaterEqual(len(r['so_what_bullets']), 4)

    def test_quiet_week(self):
        arts = pair('Kuwait oil output rises in October', 'Kuwait cabinet approves decree on citizenship', 'Iraq and Kuwait agree to resume border demarcation talks')
        r, box = build(arts, FAR)
        self.assertEqual((r['theatre_level'], r['red_lines']['breached_count']), (2, 0))
        self.assertLessEqual(max(a['level'] for a in r['actor_summaries'].values()), 2)
        self.assertEqual(box['spoke:iran:kuwait']['level'], 0)

    def test_sport_and_old_pages_stay_out(self):
        for title in ('Kuwait SC vs Al-Fahaheel: Emir Cup Preview and Tips - Football.com', 'Sheikh J\u0101bir al-A\u1e25mad al-J\u0101bir al-\u1e62ab\u0101\u1e25 | Kuwaiti Ruler & Emir - Britannica',
                      "Sheikh Mishal Al-Ahmad Al-Jaber Al-Sabah Ascends as Kuwait's New Emir - The Media Line"):
            self.assertEqual(R.passes_country_gate({'title': title, 'source': 'Google News'}), '', title)
        self.assertEqual(R.passes_country_gate({'title': 'Emir of Kuwait, King of Jordan discuss regional developments - Asharq', 'source': 'Google News'}), 'kuwait')

    def test_loud_news_never_lifts_the_level(self):
        arts = [art('Iran threatens Kuwait over US presence, part %d' % i, 'Outlet %d' % i, now=FAR) for i in range(40)]
        self.assertEqual(build(arts, FAR)[0]['theatre_level'], 2)

    def test_harm_text_and_flag(self):
        r, _ = build(pair('Drone attack injures two in Kuwait', 'Falling debris from intercepted drone injures three in Kuwait City'), FAR)
        self.assertEqual((r['theatre_level'], r['level_hold']['trigger']), (4, 'harm'))
        self.assertIn('killed or injured people', r['executive_summary'])

    def test_no_bad_text(self):
        for arts, now in ((WEEK, NOW), ([], FAR), (pair("Iranian forces seize Kuwait's Bubiyan island", 'IRGC commandos occupy Failaka island in Kuwait'), FAR)):
            r, _ = build(arts, now)
            words = ' '.join([r['executive_summary'], r['l5_gate']['reason'], r['level_hold']['line']] + [b['bullet'] for b in r['so_what_bullets']] + [s['short_text'] + s['long_text'] for s in r['top_signals']]
                             + [w for m in R.MEANING.values() for w in m.values()] + [a['role'] for a in R.ACTORS.values()] + list(K.RIPPLE.values()))
            self.assertNotRegex(words, r'\u2014|\bNone\b|\{\w*\}|Kuwait: Kuwait|Hezbollah(?!\S*\u201d)|\bembassy (?:is|was) closed')

    def test_every_line_and_rule_has_its_words(self):
        self.assertEqual(set(R.MEANING), set(R.ACTORS))
        self.assertEqual({r[0] for r in R.RED}, set(K.KINDS))
        self.assertEqual({r[0] for r in R.WARNINGS} | {r[0] for r in R.GREEN}, set(K.WATCHED) | set(K.GOOD))
        self.assertEqual((set(K.SAY), set(K.RIPPLE)), (set(K.KINDS), set(K.KINDS)))
        self.assertEqual(set(K.LEVEL_OF), set(K.KINDS))


class Wiring(unittest.TestCase):
    def summary(self, kuwait=None):
        """The regional summary on a made-up region: Yemen L5, Saudi Arabia L4, Iraq L4, Oman L0."""
        import me_regional_bluf as B
        now = NOW.isoformat()
        store = {k: {'theatre_level': lv, 'theatre_escalation_level': lv, 'theatre_score': lv * 20, 'timestamp': now, 'last_updated': now, 'actors': {}} for k, lv in
                 (('yemen_rhetoric_cache', 5), ('rhetoric:saudi_arabia:latest', 4), ('rhetoric:iraq:latest', 4), ('rhetoric:oman:latest', 0))}
        if kuwait:
            store['rhetoric:kuwait:latest'] = kuwait
        keep = {n: getattr(B, n) for n in ('_redis_get', '_redis_set', '_build_lebanon_humanitarian_signal', '_build_humanitarian_country_signals', '_build_convergence_panel')}
        try:
            B._redis_get = lambda k: copy.deepcopy(store.get(k))
            B._redis_set = lambda *a, **k: True
            B._build_lebanon_humanitarian_signal = lambda force=False: None
            B._build_humanitarian_country_signals = lambda: []
            B._build_convergence_panel = lambda: {}
            return B._build_fresh_impl(force=True)
        finally:
            for n, f in keep.items():
                setattr(B, n, f)

    def test_the_regional_summary_reads_it(self):
        before, after = self.summary(), self.summary(build(WEEK)[0])
        self.assertIn('kuwait', before['trackers_missing'])
        row = after['theatre_summary']['kuwait']
        self.assertEqual((row['level'], row['display']), (4, 'Kuwait'))
        self.assertIn('attacked 4 times in 30 days', row['level_reason']['text'])
        self.assertEqual((before['max_level'], after['max_level'], after['theatres_at_l3plus'] - before['theatres_at_l3plus']), (5, 5, 1))
        self.assertEqual({t: v['level'] for t, v in before['theatre_summary'].items()}, {t: v['level'] for t, v in after['theatre_summary'].items() if t != 'kuwait'})

    def test_the_regional_line_says_what_happened(self):
        """The regional page and the GPI show long_text alone: "38 outlets report the newest event." is not enough."""
        raw = build(WEEK)[0]
        rows = [s for s in self.summary(raw)['top_signals'] if s.get('theatre') == 'kuwait' and s.get('feed_text')]
        self.assertTrue(rows)
        self.assertTrue(rows[0]['long_text'].startswith('Kuwait: attacked 4 times in 30 days, on November 26'), rows[0]['long_text'])
        self.assertIn('outlets report the newest event.', rows[0]['long_text'])
        self.assertNotIn('attacked', raw['top_signals'][0]['long_text'])    # Kuwait's own page shows both texts, once each

    def test_actor_pairs(self):
        import threat_matrix_v3 as M
        raw = build(WEEK)[0]
        t = dict(M.normalise(raw, 4, 'kuwait'), freshness='live', vectors={}, so_what='')
        cells = {p['id']: M.read_pair(p, {'kuwait': t}) for p in M.PAIRS if p['id'].endswith('>kuwait')}
        self.assertEqual({k: c['level'] for k, c in cells.items()}, {'iran>kuwait': 4, 'militias>kuwait': 3})

    def test_lists_name_kuwait_once(self):
        import commodity_tracker
        import gpi_countries
        import military_tracker as M
        import scoring_rules
        import spoke_wheel_reader as W
        import us_spoke_countries
        self.assertTrue(gpi_countries.COUNTRIES['kuwait']['tracker'])
        self.assertEqual(sum('kuwait' in ' '.join(v).split() for v in gpi_countries._ROSTER.values()), 1)
        self.assertIn('kuwait', commodity_tracker.COMMODITY_TYPES['oil']['top_producers'])
        self.assertIn('Hormuz', commodity_tracker.COUNTRY_COMMODITY_EXPOSURE['kuwait']['oil']['note'])
        self.assertEqual((W._node_class('iran', 'kuwait'), W._node_class('us', 'kuwait'), us_spoke_countries.COUNTRIES['kuwait']['node_class']), ('friction', 'base_host', 'base_host'))
        self.assertLessEqual({'2026-12-27ka', '2026-12-27kb', '2026-12-27kc'}, {r['id'] for r in scoring_rules.RULES})
        self.assertEqual(M.WAR_FOOTING_SEED_MERGES['3.28.0'], ['kuwait'])
        with open(os.path.join(ROOT, 'app.py'), encoding='utf-8') as f:
            app = f.read()
        self.assertEqual(app.count('register_kuwait_rhetoric_routes(app)'), 1)
        self.assertNotIn('US embassy closed', app)

    def test_military_words(self):
        import military_tracker as M

        def on_card(t):
            return any(s['actor'] == 'kuwait' for s in M.analyze_article_military({'title': t, 'description': t, 'content': t, 'source': {'name': 'test'}})['signals'])
        for t in ("Kuwait's air defenses respond to new drone attacks", 'Iran hits Kuwaiti air base, Iranians killed in Iraq strike', 'GCC Secretary-General condemns drone attacks on Kuwait from Iraqi territory', "Two Italians killed by 'drone strike debris' in Kuwait"):
            self.assertTrue(on_card(t), t)
        for t in ('Kuwait Ground Forces Deputy Commander Dies of Heart Attack', 'Kuwait Condemns Drone Attack on Saudi Arabia Launched from Iraq', 'Kuwait stocks rise', 'Kuwaiti tanker hit in drone attack off Oman', 'Kuwait marks liberation day with air base show'):
            self.assertFalse(on_card(t), t)

    def test_routes_answer(self):
        from flask import Flask
        app = Flask('t')
        R.register_kuwait_rhetoric_routes(app, start_background=False)
        keep = R.load_cache
        try:
            R.load_cache = lambda: {'theatre_level': 4, 'cached_at': R.datetime.now(R.timezone.utc).isoformat()}
            got = app.test_client().get('/api/rhetoric/kuwait').get_json()
        finally:
            R.load_cache = keep
        self.assertEqual((got['theatre_level'], got['cached']), (4, True))


if __name__ == '__main__':
    unittest.main()
