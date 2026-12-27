"""After a restart the regional summary is built twice: soon, and again when the first scans are in.
Run: python tests/test_summary_after_restart.py. No network."""
import contextlib
import io
import os
import sys
import threading
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
real, threading.Thread.start = threading.Thread.start, lambda self: None
with contextlib.redirect_stdout(io.StringIO()):
    import me_regional_bluf as B


class Stop(Exception):
    pass


waits, built, loops = [], [], []


def sleep(seconds):
    waits.append(seconds)
    if len(waits) == 4:
        raise Stop


sys.modules['instance_lock'] = types.SimpleNamespace(my_turn=lambda job: True)
B._swr_time = types.SimpleNamespace(sleep=sleep, time=lambda: 0)
B._swr_threading = types.SimpleNamespace(Thread=lambda target, daemon=True: types.SimpleNamespace(start=lambda: loops.append(target)))
B._rebuild_in_background = lambda: built.append(len(waits))
B._swr_timer['v'] = False
with contextlib.redirect_stdout(io.StringIO()):
    B._start_timer()
try:
    loops[0]()
except Stop:
    pass
ok = waits == [90, 25 * 60, 2 * 3600, 2 * 3600] and built == [1, 2, 3]
print('[%s] waits %s, built after each: %s' % ('PASS' if ok else 'FAIL', waits, built))
sys.exit(not ok)
