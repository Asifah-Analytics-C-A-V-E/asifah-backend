"""Run: python tests/test_official_toll.py   (no network, no Redis)

Dec 28 2026: one way of measuring everywhere. Where WHO's live count exists for
a country and an outbreak, the health row shows it, named and dated, and the
news figure stays in the long text as news. Runs the real trend and ladder and
prints the level before and after: it must not move.
"""
import os, sys, copy
from datetime import datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import humanitarian_convergence_detector as h

fails = []
def check(name, got, want):
    if got != want:
        fails.append('%s: got %r, want %r' % (name, got, want))

NOW = datetime(2026, 12, 28, 19, tzinfo=timezone.utc)
WHO = {'ok': True, 'confirmed_cases': 13392, 'deaths': 6710, 'as_of': '2026-12-15',
       'source': 'WHO Disease Outbreak News', 'title': 'Ebola disease caused by Bundibugyo virus- Democratic Republic of the Congo',
       'url': 'https://www.who.int/emergencies/disease-outbreak-news/item/2026-DON636'}
def drc():
    return {'category': 'health_emergency', 'country': 'drc', 'diseases': ['ebola'], 'level': 5,
            'reported_deaths': 7021, 'reported_cases': 14000, 'deaths_outlets': 2, 'cases_outlets': 2,
            'cases_basis': 'confirmed or as printed',
            'short_text': '\U0001F9A0 DR Congo: health emergency / outbreak \u2014 7,021 deaths, 14,000 cases reported (ebola death toll, ebola)',
            'long_text': 'Largest figures reported this cycle: 7,021 deaths per "Daily Sabah".'}
def hist():
    return {'_meta': {'tracking_since': '2026-11-01'}, 'countries': {'drc': {'first_seen': '2026-10-01',
            'daily': [{'date': '2026-12-20', 'deaths': 6700, 'cases': 0}, {'date': '2026-12-27', 'deaths': 7021, 'cases': 14000}]}}}

def run(readings):
    s = drc()
    h.apply_toll_trend([s], hist(), now=NOW)
    h.apply_outbreak_ladder([s], history_ok=True)
    h.apply_official_tolls([s], readings, now=NOW)
    return s

before, after = run({}), run({('drc', 'ebola'): WHO})
print('BEFORE L%s  %s' % (before['level'], before['short_text']))
print('AFTER  L%s  %s' % (after['level'], after['short_text']))
check('level unchanged', (before['level'], after['level']), (4, 4))
check('short text', after['short_text'],
      '\U0001F9A0 DR Congo: health emergency / outbreak \u2014 WHO confirms 6,710 deaths and 13,392 cases as of Dec 15 (ebola death toll, ebola)')
check('news kept in long text', after['long_text'].startswith('WHO confirms 6,710 deaths and 13,392 cases as of Dec 15 (WHO Disease Outbreak News, https://www.who.int/')
      and 'News reports this cycle: Largest figures reported this cycle: 7,021 deaths' in after['long_text'], True)
check('reason says news', after['level_basis'], 'outbreak_ladder: news reports: 7,021 deaths, 321 of them since Dec 20; no new spread reported this week')
check('trend figures unchanged', (after['reported_deaths'], after['reported_cases']), (7021, 14000))
check('official field', (after['official_toll']['deaths'], after['official_toll']['confirmed_cases'], after['official_toll']['as_of']), (6710, 13392, '2026-12-15'))
# No official count: unchanged row.
check('no reading', 'official_toll' in before, False)
# Another country or disease never takes DR Congo's count.
other = dict(drc(), country='uganda')
h.apply_official_tolls([other], {('drc', 'ebola'): WHO}, now=NOW)
check('other country', 'official_toll' in other, False)
# A stale or broken reading is not shown.
old = dict(WHO, as_of='2026-10-01')
s = drc(); h.apply_official_tolls([s], {('drc', 'ebola'): old}, now=NOW)
check('too old', 'official_toll' in s, False)
bad = dict(WHO, deaths=20000)
s = drc(); h.apply_official_tolls([s], {('drc', 'ebola'): bad}, now=NOW)
check('deaths above cases', 'official_toll' in s, False)
# A growth tag on the row is marked as news.
s = drc(); s['short_text'] = s['short_text'] + ' \u2014 \u25b2 +900 deaths since Dec 20'
h.apply_official_tolls([s], {('drc', 'ebola'): WHO}, now=NOW)
check('growth marked as news', s['short_text'].endswith('\u2014 \u25b2 news reports: +900 deaths since Dec 20'), True)

for f in fails:
    print('FAIL', f)
print('ALL PASS' if not fails else '%d failed' % len(fails))
sys.exit(1 if fails else 0)
