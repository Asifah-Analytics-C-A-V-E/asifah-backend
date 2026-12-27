"""Run: python tests/test_level_reasons.py   (no network, no Redis)

A reason never gives one subject as two lines of news (Qatar, Dec 27 2026)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import level_reasons as lr

GAS = {'title': 'Nakilat LNG carrier Al Shamal hit by unidentified object in Arabian Gulf', 'source': 'Doha News'}
qatar = {'actor_summaries': {'qatarenergy_lng': {'level': 3, 'article_count': 13, 'top_articles': [GAS]},
                             'iran_qatar': {'level': 1, 'top_articles': []}},
         'vector_levels': {'gas_infrastructure': 3}}
r = lr.build('qatar', qatar, 4)
assert r['level'] == 4 and r['basis'] == 'converging'
assert r['reason'] == 'The level comes from news on Qatar\u2019s gas fields and gas exports.', r['reason']
assert r['topics'] == ['Qatar\u2019s gas fields and gas exports']

# With a second subject, both are named, and the repeat does not push it out.
qatar['vector_levels']['gcc_cohesion'] = 2
r = lr.build('qatar', qatar, 4)
assert r['reason'].startswith('Two lines of news point the same way.') and len(set(r['topics'])) == 2, r['reason']

# No tracker can say one subject twice, whichever two of its lines are lit.
pairs = 0
for key in lr.TOPICS:
    if ':' not in key:
        continue
    t, a = key.split(':', 1)
    for other in [k.split(':', 1)[1] for k in lr.TOPICS if k.startswith(t + ':') and k != key]:
        got = lr.build(t, {'vector_levels': {a: 3, other: 3}}, 4)
        if got and got['basis'] == 'converging':
            pairs += 1
            assert len(set(got['topics'])) == len(got['topics']) == (2 if 'Two lines' in got['reason'] else 1), got['reason']
assert pairs > 100
print('ok  %d pairs of lines, no subject named twice' % pairs)
