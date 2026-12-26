"""Dec 26 2026: an act confirmed by two outlets sets L4 without volume (volume_hold v1.2.0)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import volume_hold as VH  # noqa: E402


def tw(sev, outlets, act_outlets=None):
    return {'severity': sev, 'outlets': set(outlets),
            'act_outlets': set(outlets if act_outlets is None else act_outlets), 'evidence': []}


def check(name, got, want):
    ok = got == want
    print('%s %s: got %r want %r' % ('PASS' if ok else 'FAIL', name, got, want))
    return ok


def main():
    ok = True
    acts = ('qatari_vessel_attack',)
    ship = {'qatari_vessel_attack': tw('high', ['anadolu', 'ship & bunker', 'the defense post'])}
    # Dec 26 Qatar: volume read L3, the Dec 23 ship attack confirmed by three outlets.
    ok &= check('Qatar Dec 26: L3 volume + confirmed act -> L4', VH.hold(3, ship, acts=acts)[0], 4)
    ok &= check('quiet volume + confirmed act -> L4', VH.hold(1, ship, acts=acts)[0], 4)
    ok &= check('surge volume + act -> L4 (unchanged)', VH.hold(4, ship, acts=acts)[0], 4)
    one = {'qatari_vessel_attack': tw('high', ['anadolu'])}
    ok &= check('act on one outlet -> no lift, held at L2 as before', VH.hold(3, one, acts=acts)[0], 2)
    talk = {'qatari_vessel_attack': tw('high', ['anadolu', 'jordan news'], act_outlets=[])}
    ok &= check('only talk of the act -> no lift', VH.hold(3, talk, acts=acts)[0], 3)
    ok &= check('not named as an act -> no lift', VH.hold(3, ship, acts=())[0], 3)
    words = {'mediation_collapse': tw('high', ['a', 'b'])}
    ok &= check('words tripwire still tops out at L3', VH.hold(4, words, acts=acts)[0], 3)
    ok &= check('no evidence: volume held at L2', VH.hold(4, {}, acts=acts)[0], 2)
    print('ALL PASS' if ok else 'SOME FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
