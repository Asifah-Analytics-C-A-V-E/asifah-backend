"""Run: python tests/test_yemen_city.py   (no network, no Redis)

"Marib city falls to the Houthis" on three outlets read as L1. A city that changes hands is L5 on the
page's own ladder. One outlet, an attempt, a fear or one side's own claim is not enough.
"""
import contextlib
import io
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True

with contextlib.redirect_stdout(io.StringIO()):
    import rhetoric_tracker_yemen as Y
    import war_floor as W

FAILS = []


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name[:120], got, want))
    if not ok:
        FAILS.append(name)


def arts(*rows):
    now = datetime.now(timezone.utc).isoformat()
    return [{'title': '%s - %s' % (t, o), 'source': {'name': o}, 'description': t, 'published': now, 'publishedAt': now, 'url': 'https://x%d.example/a' % i}
            for i, (t, o) in enumerate(rows)]


def ground(*rows):
    with contextlib.redirect_stdout(io.StringIO()):
        out = Y.classify_articles(arts(*rows))
    summary = next(x for x in (out if isinstance(out, tuple) else (out,)) if isinstance(x, dict) and 'ground_max_level' in x)
    return summary['ground_max_level']


YES = {'Marib': ['Houthis seize control of Marib city after weeks of fighting', 'Marib city falls to the Houthis', 'Houthi forces take over Marib city, residents say',
                 'Houthis capture Marib in blow to Yemeni government', "Yemen's Marib falls as government troops flee", 'Marib is now under Houthi control, officials say'],
       'Taiz': ['Houthis take control of the besieged city of Taiz', 'Taiz captured by Houthi forces after siege'], 'Aden': ['Houthis seize the southern port city of Aden'],
       'Hodeidah': ['Yemeni government forces retake Hodeidah from Houthis']}
NO = ['Houthis try to seize Marib city', 'Marib could fall to the Houthis within days', 'Fears grow that Marib falls to the Houthis', 'Yemeni army repels Houthi push to capture Marib',
      'Houthis claim to have seized Marib', 'Government denies that Marib city fell to the Houthis', 'Houthis seize oil tanker near Aden', 'Houthis capture Marib commander in raid',
      'Houthis seize districts south of Marib', 'Five years after Houthis seized Sanaa, life goes on', 'Will Marib fall to the Houthis?', 'Houthis take Aden airport talks to Oman',
      'Houthi leader vows to take Aden', 'Rain takes over Marib camp for displaced people', 'Houthis advance toward Marib city']
for city, heads in YES.items():
    for h in heads:
        check(h, Y.city_taken(h), city)
for h in NO:
    check(h, Y.city_taken(h), '')
check('Marib taken, on three outlets: the ground line reads L5', ground((YES['Marib'][0], 'Reuters'), (YES['Marib'][1], 'AP'), (YES['Marib'][2], 'AFP')), 5)
check('Marib taken, on one outlet: not L5', ground((YES['Marib'][1], 'AP')) < 5, True)
check('two outlets, two cities: not L5', ground((YES['Marib'][1], 'AP'), ('Houthis take control of the besieged city of Taiz', 'AFP')) < 5, True)
check('an attempt on two outlets: not L5', ground((NO[0], 'Reuters'), (NO[0], 'AP')) < 5, True)
with contextlib.redirect_stdout(io.StringIO()):
    seen = Y._corroborate_and_split(arts((YES['Marib'][0], 'Reuters'), (YES['Marib'][1], 'AP')))
check('the two-outlet check reads it too', seen['vectors']['ground'], 5)
act = W.news_act(arts((YES['Marib'][0], 'Reuters'), (YES['Marib'][1], 'AP')), Y.city_taken)
check('the fall of a city is an act on two outlets', bool(act) and len(act['outlets']), 2)

print('ALL PASS' if not FAILS else '%d FAILED' % len(FAILS))
sys.exit(bool(FAILS))
