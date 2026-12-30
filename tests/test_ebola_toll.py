"""Run: python tests/test_ebola_toll.py   (no network, no Redis)

Dec 28 2026: DR Congo's line read "14,000 deaths, 14,000 cases". The reports give
about 14,000 cases and 7,000 deaths. A case count must never be read as deaths.
"""
import os, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import humanitarian_convergence_detector as h

fails = []
def check(name, got, want):
    if got != want:
        fails.append('%s: got %r, want %r' % (name, got, want))

G = "Congo's Ebola Outbreak Surpasses 14,000 Cases with Over 7,000 Deaths Amid Violence"   # GDELT, Dec 28
U = "Ebola cases surpass 14,000 in the DRC as death toll tops 7,000 - upi"                # Google News, Dec 28
TOLLS = [
    # real (Dec 27-28); GDELT repeats the title as its description
    (G + ' ' + G, (7000, 14000)),
    (U, (7000, 14000)),
    # invented: both numbers, either order, words between
    ('Congo Ebola outbreak tops 14,000 cases, 7,000 dead', (7000, 14000)),
    ('14,000 infected, more than 7,000 have died in DR Congo Ebola outbreak', (7000, 14000)),
    ('Ebola death toll in Congo nears 7,000 as cases top 14,000', (7000, 14000)),
    ('Ebola: 14,032 cases and 7,070 deaths in DR Congo', (7070, 14032)),
    ('Death toll at 7,070 among 14,032 cases', (7070, 14032)),
    ('Ebola outbreak has left 14,000 people infected and 7,000 dead', (7000, 14000)),
    ('Ebola deaths rise as cases reach 14,000 in Congo', (0, 14000)),
    ('death toll tops 14,000 confirmed cases', (0, 14000)),
    # unchanged readings
    ('Hurricane kills 230 in Haiti', (230, 0)),
    ('Ebola has claimed 40 lives in Kasai', (40, 0)),
    ('Death toll from earthquake rises to 1,200', (1200, 0)),
    ('Kenya confirms ninth Ebola case', (0, 9)),
    ('Uganda: first Ebola case dies', (0, 1)),
    # suspected cases are not confirmed cases
    ('Congo reports 14,032 confirmed Ebola cases and 16,879 suspected cases', (0, 14032)),
    ('Cholera: 1,200 suspected cases and 30 deaths in Kasai', (30, 1200)),
    ('16,879 confirmed and suspected cases of Ebola in Congo', (0, 16879)),
]
for text, want in TOLLS:
    check(text[:60], h._reported_toll(text), want)

# History repair: the stored day with 14,000 deaths goes back to the last figure.
def day(d, deaths, cases):
    return {'date': '2026-12-%02d' % d, 'deaths': deaths, 'cases': cases}
hist = {'_meta': {'tracking_since': '2026-11-01'},
        'countries': {'drc': {'first_seen': '2026-10-01', 'daily':
                              [day(20, 6700, 13900), day(25, 6900, 14000), day(27, 7070, 14032), day(28, 14000, 14032)]}}}
sig = {'category': 'health_emergency', 'country': 'drc', 'reported_deaths': 7070, 'reported_cases': 14032,
       'deaths_outlets': 2, 'short_text': 'DR Congo: 7,070 deaths, 14,032 cases reported'}
now = datetime(2026, 12, 28, 12, tzinfo=timezone.utc)
h.apply_toll_trend([sig], hist, now=now)
daily = hist['countries']['drc']['daily']
check('repaired today', daily[-1]['deaths'], 7070)
check('no false growth', '+7,' in sig.get('short_text', ''), False)
check('delta', (sig.get('trend') or {}).get('deaths_delta'), 370)

# A doubling on ONE outlet is held; on TWO outlets it stands.
hist2 = {'_meta': {'tracking_since': '2026-11-01'},
         'countries': {'x': {'first_seen': '2026-10-01', 'daily': [day(27, 500, 2000)]}}}
s1 = {'category': 'health_emergency', 'country': 'x', 'reported_deaths': 1200, 'reported_cases': 3000,
      'deaths_outlets': 1, 'short_text': 'X: 1,200 deaths, 3,000 cases reported',
      'level_basis': 'outbreak_ladder: mass casualties (1200 deaths) with change this week'}
h.apply_toll_trend([s1], hist2, now=now)
check('held shown', s1['reported_deaths'], 500)
check('held text', s1['short_text'].startswith('X: 500 deaths'), True)
check('held basis', '(500 deaths)' in s1['level_basis'], True)
check('held stored', hist2['countries']['x']['daily'][-1]['deaths'], 500)
hist3 = {'_meta': {'tracking_since': '2026-11-01'},
         'countries': {'x': {'first_seen': '2026-10-01', 'daily': [day(27, 500, 2000)]}}}
s2 = dict(s1, reported_deaths=1200, deaths_outlets=2, short_text='X: 1,200 deaths, 3,000 cases reported')
h.apply_toll_trend([s2], hist3, now=now)
check('two outlets stand', s2['reported_deaths'], 1200)
check('confirmed kept', hist3['countries']['x']['daily'][-1].get('deaths_confirmed'), True)
h.apply_toll_trend([dict(s2)], hist3, now=datetime(2026, 12, 29, 12, tzinfo=timezone.utc))
check('confirmed not repaired later', hist3['countries']['x']['daily'][-2]['deaths'], 1200)
# A small early outbreak may double: 5 -> 12 deaths is not held.
hist4 = {'_meta': {'tracking_since': '2026-11-01'},
         'countries': {'y': {'first_seen': '2026-10-01', 'daily': [day(27, 5, 30)]}}}
s3 = {'category': 'health_emergency', 'country': 'y', 'reported_deaths': 12, 'reported_cases': 40, 'deaths_outlets': 1}
h.apply_toll_trend([s3], hist4, now=now)
check('small doubling stands', s3['reported_deaths'], 12)

# The suspected-only reading says so.
check('suspected flag', h._toll_detail('16,879 confirmed and suspected cases of Ebola in Congo')[2], True)
check('confirmed flag', h._toll_detail('14,032 confirmed cases')[2], False)
check('phrase', h._toll_phrase(30, 1200, True), '30 deaths, 1,200 suspected cases')

# Stored cases that mixed suspected cases (16,879 on Dec 20) go to "not read"
# once two outlets agree on a confirmed count, so the case trend is not stuck.
hist5 = {'_meta': {'tracking_since': '2026-11-01'},
         'countries': {'drc': {'first_seen': '2026-10-01', 'daily': [
             day(20, 6700, 16879), day(26, 7021, 16879), day(27, 14000, 16879), day(28, 14000, 16879)]}}}
s5 = {'category': 'health_emergency', 'country': 'drc', 'reported_deaths': 7000, 'reported_cases': 14000,
      'deaths_outlets': 2, 'cases_outlets': 2, 'cases_basis': 'confirmed or as printed', 'level': 5,
      'short_text': 'DR Congo: health emergency / outbreak — 7,000 deaths, 14,000 cases reported (ebola)'}
h.apply_toll_trend([s5], hist5, now=datetime(2026, 12, 28, 18, tzinfo=timezone.utc))
d5 = hist5['countries']['drc']['daily']
check('deaths repaired', [e['deaths'] for e in d5], [6700, 7021, 7021, 7021])
check('cases repaired', [e['cases'] for e in d5], [0, 0, 0, 14000])
check('no growth line', '▲' in s5['short_text'], False)
check('level kept', s5['level'], 5)

for f in fails:
    print('FAIL', f)
print('ALL PASS (%d headlines)' % len(TOLLS) if not fails else '%d failed' % len(fails))
sys.exit(1 if fails else 0)
