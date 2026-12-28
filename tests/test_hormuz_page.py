"""Run: python tests/test_hormuz_page.py   (no network, no Redis)

Dec 28 2026: the Iran page showed a typed "30% of normal" for the Strait of Hormuz while the
Military Tracker's ship count was 4%. The card now shows the count, with its date, and what
the week's headlines say. The stability score does not move.
"""
import os
import re
import sys
import types
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.dont_write_bytecode = True
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_TOKEN'):
    os.environ.pop(k, None)
try:
    import flask                                            # noqa: F401
except ImportError:                                         # the maths needs no web server
    sys.modules['flask'] = types.SimpleNamespace(jsonify=lambda x: x, request=None, Flask=object, Blueprint=object)

import hormuz_page as P       # noqa: E402
import hormuz_signal as HZ    # noqa: E402

NOW = datetime(2026, 12, 28, 13, 0, tzinfo=timezone.utc)
SHIPS = {'latest_date': '2026-12-20', 'ratio_pct': 4, 'avg_7d': 3.7, 'baseline_avg': 85.5, 'avg_7d_tanker': 0.6,
         'standing_since': '2026-07-03', 'step_change': None, 'band': 'near_halted'}
NONE = lambda key: None


def story(title, source, days=1, url=None):
    return {'title': title, 'source': source, 'published': (NOW - timedelta(days=days)).isoformat(), 'url': url or 'https://%s.example/%s' % (re.sub(r'\W', '', source.lower()), re.sub(r'\W+', '-', title.lower())[:60])}


def google(title, source, days=1):
    return story('%s - %s' % (title, source), 'Iran+strait+hormuz+when:7d', days, 'https://news.google.com/rss/articles/CBMi' + re.sub(r'\W+', '', title)[:30])


def card(articles, ships=SHIPS, now=NOW, signal=None, get=NONE):
    rec = P.save_reports(articles, signal, now, get=NONE, put=lambda *a: True)
    return P.view(now=now, ships=ships, rec=rec, get=get)


def test_every_headline():
    bad = []
    for line in open(os.path.join(HERE, 'hormuz_headlines.tsv'), encoding='utf-8'):
        if line.startswith('#') or not line.strip():
            continue
        kind, by, title = line.rstrip('\n').split('\t')[:3]
        got = P.classify(title)
        if got != ('' if kind == 'none' else kind, by):
            bad.append((kind, by, got, title))
    assert not bad, bad


def test_fresh_count_shows_number_and_date():
    v = card([])
    assert v['traffic_level_pct'] == 4 and v['status_text'] == '4% OF NORMAL SHIP TRAFFIC'
    for words in ('About 3.7 ships a day', 'week to Dec 20', 'about 86 a day', 'since Jul 3', 'hide their position'):
        assert words in v['status_detail'], (words, v['status_detail'])


def test_the_number_moves_with_the_count():
    up = card([], dict(SHIPS, latest_date='2026-12-27', ratio_pct=62, avg_7d=53, step_change='rise'), NOW + timedelta(days=6))
    assert up['traffic_level_pct'] == 62 and up['emoji'] == '🟡' and 'Traffic doubled' in up['status_detail'] and 'Dec 27' in up['status_detail']


def test_old_count_says_so_and_gives_no_number():
    v = card([], SHIPS, NOW + timedelta(days=20))
    assert v['traffic_level_pct'] is None and v['status'] == 'count_old' and 'week to Dec 20' in v['status_detail'] and '%' not in v['status_text'] + v['status_detail']


def test_missing_count_gives_no_number():
    v = card([], {})
    assert v['traffic_level_pct'] is None and v['status'] == 'no_count' and not re.search(r'\d', v['status_text'] + v['status_detail'])


def test_missing_count_uses_the_last_saved_one_with_its_date():
    kept = {}
    P.remember_count(SHIPS, put=lambda k, v, d: kept.update({k: v}) or True)
    late = NOW + timedelta(days=30)
    assert 'week to Dec 20' in card([], {}, late, get=kept.get)['status_detail']
    assert card([], {}, NOW, get=kept.get)['traffic_level_pct'] == 4


def test_no_change_reported():
    v = card([story('Hormuz tanker traffic rises this month even as attacks increase', 'gCaptain')])
    assert v['news_text'].startswith('No two outlets reported this week')
    assert [(r['label'], r['outlet'], r['day']) for r in v['reports']] == [('Traffic up', 'gCaptain', 'Dec 27')]


def test_one_outlet_cannot_open_the_strait():
    v = card([story('Strait of Hormuz reopens to all ships', 'Example Post')])
    assert 'No two outlets' in v['news_text'] and v['reports'] == []


def test_two_google_dates_cannot_open_it_either():
    v = card([google('Strait of Hormuz reopens to all ships', 'Gulf News'), google('Iran reopens Strait of Hormuz', 'Al Jazeera')])
    assert 'No two outlets' in v['news_text'] and v['reports'] == []


def test_two_outlets_open_it_and_the_count_is_still_shown():
    v = card([google('Strait of Hormuz reopens to all ships', 'Gulf News'), story('Iran reopens Strait of Hormuz', 'Al Jazeera')])
    assert v['news_text'] == '2 outlets report this week that the strait is open. The ship count does not show an opening yet. It is about a week behind.'
    assert v['status_text'] == '4% OF NORMAL SHIP TRAFFIC' and v['reports'][0]['label'] == 'Reported open' and v['reports'][0]['more_outlets'] == 1


def test_one_side_says_it():
    v = card([story('Iran says Hormuz strait still closed', 'Iran International'), google('Iran says Strait of Hormuz will remain closed until its conditions are met', 'Euronews'),
              story('Trump says Strait of Hormuz is open', 'CNN'), story('US says Hormuz is fully open', 'BBC')])
    assert v['news_text'].startswith('The US says that the strait is open (2 outlets). ') and 'Iran says that the strait is closed (2 outlets).' in v['news_text']


def test_the_usual_words_on_the_day_it_reopens():
    v = card([google('Strait of Hormuz reopens after ceasefire', 'Gulf News'), story('Oil falls 9% after Iran reopens Strait of Hormuz', 'Example Wire')])
    assert v['news_text'].startswith('2 outlets report this week that the strait is open.')


def test_says_the_guards_is_a_claim_by_iran():
    v = card([story('Strait of Hormuz remains closed, says IRGC', 'A News'), story("Hormuz still closed, according to Iran's navy", 'B Post')])
    assert v['news_text'] == 'Iran says that the strait is closed (2 outlets).'


def test_outlets_that_disagree():
    v = card([story('Hormuz reopens', 'A News'), story('Strait of Hormuz reopens', 'B News'), story('Iran closes Strait of Hormuz again', 'C Post'), story('Hormuz closed again', 'D Post')])
    assert v['news_text'].startswith('Outlets disagree. 2 outlets report')


def test_a_monitor_count_stays_three_weeks_and_goes():
    rec = P.save_reports([story('Hormuz shipping traffic remained 80% below pre-war levels last week - UKMTO', 'Iran International', 1)], None, NOW, get=NONE, put=lambda *a: True)
    late = NOW + timedelta(days=15)
    again = P.save_reports([], None, late, get=lambda k: rec, put=lambda *a: True)
    assert [r['label'] for r in P.view(late, SHIPS, again, NONE)['reports']] == ['New count']
    gone = P.save_reports([], None, NOW + timedelta(days=25), get=lambda k: rec, put=lambda *a: True)
    assert gone['reports'] == []


def test_ships_hit_row_and_gdelt_name():
    arts = [story('Tanker hit by projectile in Strait of Hormuz, UKMTO reports crew safe', 'GDELT (eng)', 0, 'http://www.oklahomacitysun.com/news/279529383/tanker-hit'),
            story('Iran reports two oil tankers hit mines in Strait of Hormuz', 'AzerNews')]
    sig = HZ.read(arts, ships=SHIPS, now=NOW)
    assert sorted(a['outlet'] for a in sig['attacks']) == ['AzerNews', 'oklahomacitysun.com']
    row = card(arts, signal=sig)['reports'][0]
    assert row['label'] == 'Ships hit, 2 outlets this week' and row['more_outlets'] == 0


def test_outlet_names():
    for title, source, want in (('Iran Claims Two More Oil Tankers Hit Naval Mines in Hormuz - Crude Oil Prices Today | OilPrice.com', 'x+when:7d', 'OilPrice.com'),
                                ('US targets mine-laying vessels in Hormuz - ABC News - Breaking News, Latest News and Videos', 'x+when:7d', 'ABC News'),
                                ('Hormuz reopens - BBC', 'x+when:7d', 'BBC')):
        a = story(title, source, 1, 'https://news.google.com/rss/articles/x')
        assert HZ.outlet_of(a) == want, (HZ.outlet_of(a), want)
        assert want not in HZ.title_of(a), HZ.title_of(a)
    assert HZ.outlet_of(story('Hormuz reopens', 'Telegram @x')) == ''


def test_unread_news_says_so():
    assert P.view(NOW, SHIPS, {}, NONE)['news_text'].startswith('The news about the strait is not read yet')
    old = P.save_reports([], None, NOW - timedelta(days=5), get=NONE, put=lambda *a: True)
    assert 'last read on Dec 23' in P.view(NOW, SHIPS, old, NONE)['news_text']


def test_bad_articles_do_not_stop_it():
    assert P.read_reports([None, {}, {'title': None}, 5, {'title': 'Hormuz reopens', 'published': 'x'}], NOW) == []


def test_no_number_is_typed_in_the_card():
    import iran_protests as I
    src = open(I.__file__, encoding='utf-8').read()
    for old in ('60-80 tankers', 'STRAIT CLOSED\'', 'P&I coverage', 'War risk premiums surging', 'SUSPENDED_CARRIERS', 'Normal operations'):
        assert old not in src, old


def test_score_input_is_unchanged_and_apart_from_the_card():
    import iran_protests as I
    store = {}
    I._hormuz_state_get = lambda: store.get('s', {'status': 'severely_restricted'})
    I._hormuz_state_set = lambda status, reason: store.update(s={'status': status})
    quiet = [{'title': 'Nothing here', 'description': None}]
    assert I.hormuz_score_input(quiet) == 30                      # the stored state on Dec 28 2026
    assert I.hormuz_score_input([{'title': 'Strait of Hormuz closed'}] * 3) == 10
    assert I.hormuz_score_input([{'title': 'Hormuz reopened'}] * 2) == 15
    store.clear()
    # The card can show 4% while the score still uses 30.
    assert P.view(NOW, SHIPS, {}, NONE)['traffic_level_pct'] == 4 and I.hormuz_score_input(quiet) == 30


def test_production_text_has_no_closed_strait():
    import iran_protests as I
    p = I.get_iran_oil_production_status([], card([]))
    assert p['status_text'] == 'OUTPUT: 3.19 MILLION BARRELS A DAY (DEC 2025)' and '4% of normal' in p['status_detail']
    assert '%' not in I.get_iran_oil_production_status([], card([], {}))['status_detail']


def test_related_news_is_not_a_social_post():
    import iran_protests as I
    post = {'title': 'Iran oil exports stopped', 'url': 'https://t.me/somechannel/1', 'source': {'name': 'Telegram @somechannel'}}
    page = {'title': 'Iran oil exports stopped', 'url': 'https://example.com/a', 'source': {'name': 'Example Wire'}}
    assert I.get_iran_oil_production_status([post], card([]))['news_link'] is None
    assert I.get_iran_oil_production_status([post, page], card([]))['news_link'] == 'https://example.com/a'


def test_other_scans_add_reports_and_change_nothing_else():
    store, writes = {}, []
    put = lambda k, v, d: (writes.append(k), store.update({k: v}))
    hit = [story('Tanker hit by missile in Strait of Hormuz', 'Reuters'), story('Second tanker struck by drone near Hormuz', 'BBC')]
    P.save_reports(hit, HZ.read(hit, ships=SHIPS, now=NOW), NOW, get=store.get, put=put)
    before = dict(store[P.REPORTS_KEY])
    shared = [google("Qatar's LNG ships are creeping back through Hormuz despite fresh attacks", 'Startup Fortune'), google('Weather in Doha', 'Gulf News')]
    assert P.add_reports(shared, 'qatar', NOW, store.get, put) == 1
    assert P.add_reports(shared, 'qatar', NOW, store.get, put) == 0 and len(writes) == 2      # nothing new, nothing written
    after = store[P.REPORTS_KEY]
    assert (after['read_at'], after['attacks']) == (before['read_at'], before['attacks'])
    assert [r['label'] for r in P.view(NOW, SHIPS, after, NONE)['reports']] == ['Ships hit, 2 outlets this week', 'Traffic up']
    # Before the first Iran scan, the card still says that the news is not read.
    alone = {}
    P.add_reports(shared, 'qatar', NOW, alone.get, lambda k, v, d: alone.update({k: v}))
    assert 'not read yet' in P.view(NOW, SHIPS, alone[P.REPORTS_KEY], NONE)['news_text']


def test_outlets_are_never_credited_with_another_headline():
    hit = [story('Tanker hit by drone in Strait of Hormuz', 'Local Site', 0), story('Iran says 4 oil tankers hit naval mines near Strait of Hormuz', 'Reuters', 2)]
    counts = [story('Only 9 ships crossed the Strait of Hormuz on Friday, Lloyd’s List says', 'Lloyd’s List', 1), story('Just 5 vessels crossed Strait of Hormuz on Sunday, Kpler data shows', 'Bloomberg', 0)]
    rec = {}
    P.save_reports(hit + counts, HZ.read(hit, ships=SHIPS, now=NOW), NOW, get=lambda k: None, put=lambda k, v, d: rec.update(v))
    rows = P.view(NOW, SHIPS, rec, NONE)['reports']
    assert [(r['label'], r['outlet']) for r in rows if r['kind'] == 'attack'] == [('Ships hit, 2 outlets this week', 'Reuters'), ('Ships hit', 'Local Site')]
    assert len([r for r in rows if r['kind'] == 'count']) == 2 and all(r['more_outlets'] == 0 for r in rows)


def test_the_week_total_does_not_fall_when_a_search_fails():
    store = {}
    put = lambda k, v, d: store.update({k: v})
    many = [story('Tanker hit by drone in Strait of Hormuz, version %d' % i, 'Outlet %s' % n, 1) for i, n in enumerate(['Alpha', 'Bravo', 'Charlie', 'Delta', 'Echo'])]
    P.save_reports(many, None, NOW, store.get, put)
    P.save_reports(many[:1], None, NOW + timedelta(hours=1), store.get, put)                       # Google refused the rest
    label = lambda at: [r['label'] for r in P.view(at, SHIPS, store[P.REPORTS_KEY], NONE)['reports'] if r['kind'] == 'attack'][:1]
    assert label(NOW + timedelta(hours=1)) == ['Ships hit, 5 outlets this week']
    # Another scan's attack report counts too, and the time of the Iran scan stays.
    read_at = store[P.REPORTS_KEY]['read_at']
    assert P.add_reports([story('Oil tanker struck by missile near Hormuz', 'Reuters', 0)], 'shared RSS', NOW + timedelta(hours=1), store.get, put) == 1
    assert label(NOW + timedelta(hours=1)) == ['Ships hit, 6 outlets this week'] and store[P.REPORTS_KEY]['read_at'] == read_at
    # After a week, the old reports do not count.
    P.save_reports([], None, NOW + timedelta(days=9), store.get, put)
    assert label(NOW + timedelta(days=9)) == [] and store[P.REPORTS_KEY]['attack_outlets'] == 0


def test_one_story_on_many_sites_counts_once():
    copied = 'Tanker hit by projectile in Strait of Hormuz, UKMTO reports crew safe'
    arts = [story(copied, 'GDELT (eng)', 0, 'http://www.%s/news/279529383/tanker-hit' % s) for s in ('afghanistannews.net', 'oklahomacitysun.com', 'nigeriasun.com')]
    got = HZ.attacks(arts + [story('Tanker struck by projectile in Hormuz, crew safe, says UKMTO', 'Reuters', 2)], NOW)
    assert [a['outlet'] for a in got] == ['Reuters', 'afghanistannews.net']


if __name__ == '__main__':
    fails = 0
    for name, fn in sorted((n, f) for n, f in globals().items() if n.startswith('test_')):
        try:
            fn()
            print('ok  ', name)
        except AssertionError as e:
            fails += 1
            print('FAIL', name, str(e)[:900])
    print('ALL PASS' if not fails else '%d failed' % fails)
    sys.exit(1 if fails else 0)
