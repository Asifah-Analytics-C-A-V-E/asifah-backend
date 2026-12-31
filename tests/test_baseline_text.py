"""Dec 31 2026: no "baseline" text on a country at L3 or higher (baseline_text.py v1.0.0,
level_gate.py v1.4.4, rhetoric_pattern.py v1.0.2, war_floor.py v1.2.1). The interpreters
write their text before the level rules set the final level. The fix changes text only,
never a level. The same test on every backend."""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import baseline_text as BT  # noqa: E402
import level_gate as LG  # noqa: E402

LG._redis_get = lambda key: None
LG._redis_set = lambda *a, **k: True
os.environ['SHADOW_COUNT'] = '0'

FAILS = []


def check(name, got, want):
    ok = got == want
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ': got %r, want %r' % (got, want)))
    if not ok:
        FAILS.append(name)


SUDAN = ("Signals are at baseline for this cycle. No compound convergence, no patron-axis hardening, "
         "and no claiming-actor anomaly detected. Watch for kinetic tempo.")


def sudan_result(level):
    return {'theatre_escalation_level': level,
            'interpretation': {'so_what': {'scenario': 'Baseline monitoring', 'assessment': SUDAN}},
            'articles': [{'title': 'Signals are at baseline for this cycle.', 'source': 'x'}],
            'top_signals': [{'long_text': 'All four vectors at baseline this scan.'}]}


def main():
    # 1. The Sudan page of Dec 31: L5 with a baseline sentence.
    r = BT.fix(sudan_result(5), 'sudan')
    sw = r['interpretation']['so_what']
    check('sudan sentence replaced', sw['assessment'],
          'No new compound signal stands out in this scan, but this is not a calm period: '
          'Sudan is at L5. Watch for kinetic tempo.')
    check('sudan label replaced', sw['scenario'], 'No new signal this scan')
    check('news text untouched', r['articles'][0]['title'], 'Signals are at baseline for this cycle.')
    check('list text replaced', r['top_signals'][0]['long_text'], 'No vector rose in this scan, but Sudan is at L5.')
    check('note says how many', r['baseline_text'], {'version': BT.__version__, 'level': 5, 'replaced': 3})
    check('level unchanged', r['theatre_escalation_level'], 5)

    # 2. Below L3 nothing changes.
    for lv in (0, 1, 2):
        r = sudan_result(lv)
        before = copy.deepcopy(r)
        check('L%d unchanged' % lv, BT.fix(r, 'sudan'), before)

    # 3. Safe to call twice.
    r = BT.fix(sudan_result(4), 'sudan')
    once = copy.deepcopy(r)
    check('second call changes nothing', BT.fix(r, 'sudan'), once)

    # 4. Names inside a sentence.
    r = BT.fix({'theatre_level': 3, 's': 'All four vectors at baseline this scan. Baseline for the hub.'}, 'uae')
    check('the UAE', r['s'], 'No vector rose in this scan, but the UAE is at L3. Baseline for the hub.')
    us = ("U.S. rhetoric across all branches is at baseline. Coherent posture, low partisan divergence, "
          "allies aligned with messaging. The view from DC may feel quieter than usual; the view from "
          "the rest of the country is normalcy.")
    r = BT.fix({'theatre_level': 4, 'factor': 'Quiet Week', 'description': us}, 'us')
    check('the United States', r['description'],
          'U.S. rhetoric across the branches shows no new rise in this scan, but the United States is at L4.')
    check('US label', r['factor'], 'No new rise this scan')
    oman = ("Oman's default state. The Sultanate's stability anchor function is operating normally. "
            "Noteworthy mostly for what is NOT happening.")
    r = BT.fix({'theatre_level': 3, 'scenario': 'QUIET STABILITY', 'assessment': oman}, 'oman')
    check('Oman start of sentence', r['assessment'],
          'Oman is at L3, so this is not its default state. Noteworthy mostly for what is NOT happening.')
    check('Oman label', r['scenario'], 'NO NEW SIGNAL THIS SCAN')

    # 5. Every sentence in the table is caught at L3 and left alone at L2.
    samples = [
        "Signals are at baseline. No cross-wheel convergence and no claiming-actor anomaly detected this cycle; watch.",
        "Signals are at baseline for this cycle. No directional movement.",
        "All vectors at baseline.",
        "Threat and influence vectors at baseline. Oman is in quiet stable mode \u2014 no major signals, no kinetic "
        "concerns, no active mediation visibility above noise.",
        "Japan's posture is at baseline. No actionable signals above routine institutional traffic.",
        "Japan posture at baseline \u2014 no significant defense rhetoric spike.",
        "No active escalation; routine institutional rhetoric.",
        "No high-priority indicators above baseline. Routine institutional rhetoric only.",
        "Afghanistan's rhetoric environment is at baseline across all four analytical vectors (domestic stability, "
        "resource-sector politics, US alignment, China alignment). No structural pressure events detected this scan.",
        "Inbound pressure on the Cyprus status quo at baseline; the Republic of Cyprus holds as the calm anchor, "
        "no vector converging.",
        "Inbound pressure on the Cyprus status quo is at baseline this cycle; no vector is converging.",
        "All wheels at baseline intensity; Baku holding active-balancer equilibrium with no wheel converging.",
        "Baku is routine. Azerbaijan remains in active-balancer equilibrium.",
    ]
    for i, s in enumerate(samples):
        hi = BT.fix({'theatre_level': 3, 't': s}, 'x')['t']
        lo = BT.fix({'theatre_level': 2, 't': s}, 'x')['t']
        check('sample %d replaced at L3' % i, ('baseline' not in hi.lower() and 'equilibrium' not in hi
                                                and 'routine institutional' not in hi and 'L3' in hi), True)
        check('sample %d kept at L2' % i, lo, s)

    # 6. A per-vector line is not a country claim: left alone.
    for s in ('Gagauzia at baseline this cycle.', 'Resolve at baseline.', "Baseline"):
        check('vector line kept: %s' % s, BT.fix({'theatre_level': 4, 't': s}, 'x')['t'], s)

    # 7. level_gate.apply runs the fix after a floor lifts the level.
    res = {'theatre_escalation_level': 2, 'interpretation': {'so_what': {'assessment': SUDAN}}}
    out = LG.apply(res, 'sudan', floor=4, floor_reason='the war goes on')
    check('gate lifted to floor', out['theatre_escalation_level'], 4)
    check('gate text fixed', out['interpretation']['so_what']['assessment'].startswith(
        'No new compound signal stands out in this scan, but this is not a calm period: Sudan is at L4.'), True)

    # 8. Without a level the fix changes nothing.
    r = {'t': SUDAN}
    check('no level, no change', BT.fix(r, 'sudan'), {'t': SUDAN})

    print('\n%d failed' % len(FAILS) if FAILS else '\nall passed')
    sys.exit(1 if FAILS else 0)


if __name__ == '__main__':
    main()
