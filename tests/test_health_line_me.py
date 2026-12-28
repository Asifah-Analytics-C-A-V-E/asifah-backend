"""Run: python tests/test_health_line_me.py   (no network, no Redis)

Dec 28 2026: a corrected humanitarian figure redoes the humanitarian rows of the
Middle East summary, by code, once per correction. The summary carries rows only
for Middle East countries (DR Congo is not one), so the test uses Yemen with
made-up figures.
"""
import os, sys, copy
from datetime import datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import health_line_refresh as hl
import me_regional_bluf as mb

fails = []
def check(name, got, want):
    if got != want:
        fails.append('%s: got %r, want %r' % (name, got, want))

NOW = datetime(2026, 12, 28, 18, 17, tzinfo=timezone.utc)
def hum(deaths, cases, corrections=None):
    return {'updated_at': NOW.isoformat(), 'toll_corrections': corrections or [],
            'signals': [{'category': 'health_emergency', 'country': 'yemen', 'level': 4,
                         'country_label': 'Yemen', 'reported_deaths': deaths, 'reported_cases': cases,
                         'short_text': 'Yemen: health emergency / outbreak \u2014 %s deaths, %s cases reported (cholera)'
                                       % (f'{deaths:,}', f'{cases:,}'),
                         'long_text': 'x', 'source': 'test'}]}

store = {}
mb._redis_get = lambda k: copy.deepcopy(store.get(k))
mb._redis_set = lambda k, v, ttl=0: store.__setitem__(k, copy.deepcopy(v))
store[mb._HUM_CACHE_KEY] = hum(14000, 14000)
old_rows = mb._build_humanitarian_country_signals()
old_drc = [s for s in old_rows if s['category'].endswith('yemen')]
check('old row built', len(old_drc), 1)
saved = {'generated_at': '2026-12-28T18:00:00+00:00', 'bluf': 'Top line. ' + old_drc[0]['short_text'] + ' End.',
         'bluf_v2': [{'label': 'x', 'text': old_drc[0]['short_text']}],
         'signals': [{'category': 'iran_pressure', 'short_text': 'keep'}] + old_rows,
         'top_signals': list(old_rows)}
store[mb.BLUF_CACHE_KEY] = saved

c1 = hl.corrections(hum(14000, 14000), hum(7021, 14000), now=NOW)
store[mb._HUM_CACHE_KEY] = hum(7021, 14000, corrections=c1)
step = lambda: hl.step(lambda: mb._redis_get(mb._HUM_CACHE_KEY), lambda: mb._redis_get(mb.BLUF_CACHE_KEY),
                       mb._patch_humanitarian_rows, lambda s: mb._redis_set(mb.BLUF_CACHE_KEY, s), label='test')
check('applied', step(), ['yemen:reported_deaths:14000>7021'])
out = store[mb.BLUF_CACHE_KEY]
drc_rows = [s for s in out['signals'] if s.get('category', '').endswith('yemen')]
check('row fixed', '7,021 deaths' in drc_rows[0]['short_text'], True)
check('top row fixed', '7,021 deaths' in [s for s in out['top_signals'] if s['category'].endswith('yemen')][0]['short_text'], True)
check('other row kept', out['signals'][0], {'category': 'iran_pressure', 'short_text': 'keep'})
check('prose fixed', '14,000 deaths' not in out['bluf'] and out['bluf'].startswith('Top line. ') and out['bluf'].endswith(' End.'), True)
check('block fixed', '7,021 deaths' in out['bluf_v2'][0]['text'], True)
check('build time kept', out['generated_at'], saved['generated_at'])
check('once', step(), [])

for f in fails:
    print('FAIL', f)
print('ALL PASS' if not fails else '%d failed' % len(fails))
sys.exit(1 if fails else 0)
