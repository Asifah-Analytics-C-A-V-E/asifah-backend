"""The regional summary is built again after a scan that moved a level, and only then.
Run: python tests/test_summary_refresh.py. No network."""
import contextlib
import glob
import io
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import summary_refresh as S

fails = 0


def check(what, ok):
    global fails
    fails += not ok
    print('[%s] %s' % ('PASS' if ok else 'FAIL', what))


reads, built = [], []
summary = {'theatre_summary': {'argentina': {'level': 3}, 'cuba': {'level': 4}, 'chile': {'level': None}}}


def look(now):
    with contextlib.redirect_stdout(io.StringIO()):
        return S.step(lambda: reads.append(now) or summary, lambda: built.append(now), now=now)


check('no scan: no read, no rebuild', look(10000) == [] and not reads and not built)
S.scanned('argentina', 2, now=10000)
check('a scan that just ended: wait for its result to be saved', look(10060) == [] and not reads)
check('two minutes later: the summary says L3, the scan L2, so it is built again',
      look(10130) == [('argentina', 3, 2)] and built == [10130])
summary['theatre_summary']['argentina']['level'] = 2
S.scanned('argentina', 2, now=10200)
S.scanned('cuba', 5, now=10200)
check('at most one extra rebuild in ten minutes', look(10400) == [] and built == [10130])
check('the scans are not forgotten: only the country that moved counts', look(10800) == [('cuba', 4, 5)] and built == [10130, 10800])
n = len(reads)
S.scanned('argentina', 2, now=12000)
check('a scan with the same level: one read, no rebuild', look(12130) == [] and len(reads) == n + 1 and len(built) == 2)
check('... and no second look at the same scan', look(12200) == [] and len(reads) == n + 1)
S.scanned('atlantis', 5, now=13000)
S.scanned('chile', 1, now=13000)
check('a country that the summary does not hold, or holds without a level: nothing', look(13200) == [] and len(built) == 2)
S.scanned('cuba', None)
check('a scan without a level is ignored', not S._marks)

# The real level rule reports each scan.
S._marks.clear()
with contextlib.redirect_stdout(io.StringIO()):
    import level_gate
    level_gate._redis_get = lambda *a, **k: None
    level_gate._redis_set = lambda *a, **k: None
    out = level_gate.apply({'theatre_level': 1, 'theatre_escalation_level': 1}, 'argentina')
check('level_gate.apply() reports the scan and its final level',
      S._marks.get('argentina', (0, None))[1] == int(out.get('theatre_level')))

code = open(glob.glob(os.path.join(HERE, '*_regional_bluf.py'))[0], encoding='utf-8').read()
check('the regional summary starts the loop', 'summary_refresh.start(' in code)
sys.exit(bool(fails))
