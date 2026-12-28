"""A writer's loop keeps its place through a restart, and one planned look is done once (loop_due.py).
Run: python tests/test_loop_due.py"""
import contextlib
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import loop_due as L

fails = []
clock = {'t': 1_800_000_000.0}
L._now = lambda: clock['t']


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  -> %s' % (got,)))
    if not ok:
        fails.append(name)


class Redis:
    def __init__(self):
        self.kv, self.claims, self.up = {}, {}, True

    def get(self, k):
        return dict(self.kv[k]) if self.up and k in self.kv else None

    def set(self, k, v, ttl):
        if self.up:
            self.kv[k] = dict(v)

    def claim(self, job, slot):
        if not self.up:
            return True
        if self.claims.get((job, slot), 0) > clock['t']:
            return False
        self.claims[(job, slot)] = clock['t'] + L.CLAIM_TTL
        return True


class Server:
    """One server: it starts, then lives until `run_until` stops it."""
    def __init__(self, db, looks, every=10800, first=900, leader=True, name='A', takes=90):
        self.db, self.looks, self.every, self.name, self.takes, self.leader = db, looks, every, name, takes, leader
        self.due = L.start('job', first, db.get, db.set)
        self.wake = clock['t'] + max(L.FLOOR, self.due - clock['t'])

    def leads(self, job):
        return self.leader

    def work(self):
        self.looks.append((clock['t'], self.name))

    def tick(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.due, nap = L.step('job', self.work, self.every, self.due, self.db.get, self.db.set, self.leads, self.db.claim)
        self.wake = clock['t'] + max(1, nap)


def run_until(end, *servers):
    while True:
        s = min(servers, key=lambda s: s.wake)
        if s.wake > end:
            clock['t'] = end
            return
        clock['t'] = max(clock['t'], s.wake)
        s.tick()


def fresh():
    clock['t'] = 1_800_000_000.0
    return Redis(), [], clock['t']


print('A busy morning')
db, looks, t0 = fresh()
for _ in range(12):                                     # a restart every 6 minutes for 72 minutes
    s = Server(db, looks)
    run_until(clock['t'] + 360, s)
check('restarts every 6 minutes: the look comes within 20 minutes', looks and looks[0][0] - t0 <= 1200, [t - t0 for t, _ in looks])
check('and each later look waits its 15 minutes at least', all(b[0] - a[0] >= 900 for a, b in zip(looks, looks[1:])), [t - t0 for t, _ in looks])

print('A quiet day')
db, looks, t0 = fresh()
s = Server(db, looks)
run_until(t0 + 24 * 3600, s)
check('the first look is after 15 minutes, as before', looks[0][0] - t0 == 900, looks[:1])
check('eight looks a day, three hours apart, as before', len(looks) == 8 and looks[1][0] - looks[0][0] == 10800, len(looks))
db, looks, t0 = fresh()
s = Server(db, looks)
run_until(t0 + 3600, s)
s = Server(db, looks)                                   # one restart between two looks
run_until(clock['t'] + 1800, s)
check('one restart: a look 15 minutes later, as before', len(looks) == 2 and looks[1][0] - (t0 + 3600) == 900, [t - t0 for t, _ in looks])

print('Never too early')
db, looks, t0 = fresh()
db.set('loop_due:job', {'due': t0 - 9999}, 1)            # the server was down for hours
s = Server(db, looks)
run_until(t0 + 600, s)
check('an overdue look still waits the floor', looks[0][0] - t0 == L.FLOOR, looks)
check('the floor is two to three minutes', 120 <= L.FLOOR <= 180)

print('Two servers')
db, looks, t0 = fresh()
a = Server(db, looks, name='A'); clock['t'] += 3
b = Server(db, looks, name='B', leader=False)
run_until(t0 + 4 * 3600, a, b)
check('the standby makes no look', {n for _, n in looks} == {'A'} and len(looks) == 2, looks)
db, looks, t0 = fresh()
a, b = Server(db, looks, name='A'), Server(db, looks, name='B')      # the lease check failed: both think they lead
run_until(t0 + 24 * 3600, a, b)
check('both think that they lead: each planned look is done once', len(looks) == 8 and all(y[0] - x[0] >= 10800 for x, y in zip(looks, looks[1:])), looks)
db, looks, t0 = fresh()
a, b = Server(db, looks, name='A'), Server(db, looks, name='B', leader=False)
run_until(t0 + 960, a, b)
a.leader, b.leader = False, True                        # the standby takes over just after a look
run_until(t0 + 6000, a, b)
check('a server that takes over does not look again', len(looks) == 1, looks)
run_until(t0 + 12600, a, b)
check('and it makes the next one on time', len(looks) == 2 and looks[1][1] == 'B' and 0 <= looks[1][0] - t0 - 11700 <= 300, [(t - t0, n) for t, n in looks])
db, looks, t0 = fresh()
a = Server(db, looks, name='A', leader=False)           # the server before a restart still holds the lease
run_until(t0 + 1000, a)
a.leader = True
run_until(t0 + 2400, a)
check('standby at the first look: it looks minutes later, not three hours later', len(looks) == 1 and looks[0][0] - t0 <= 1500, [t - t0 for t, _ in looks])

print('A restart in the middle of a look')
db, looks, t0 = fresh()
db.set('loop_due:job', {'due': t0}, 1)
db.claims[('job', int(t0))] = t0 + L.CLAIM_TTL          # claimed, and then the server stopped
s = Server(db, looks)
run_until(t0 + 3600, s)
check('the look is done again after the claim ends, once', len(looks) == 1 and L.CLAIM_TTL <= looks[0][0] - t0 <= L.CLAIM_TTL + 120, [t - t0 for t, _ in looks])

print('A server that stops in the middle of a look: the real claim, renewal and give-back')


class Claims:
    """Redis for the claims, on the test clock: SET NX EX, and the two scripts that compare the token first."""
    def __init__(self):
        self.kv, self.up = {}, True

    def get(self, k):
        v = self.kv.get(k)
        return v[0] if v and v[1] > clock['t'] else None

    def __call__(self, p, timeout=5):
        if not self.up:
            raise RuntimeError('down')
        if p[0] == 'SET':
            assert p[3] == 'NX' and p[4] == 'EX'
            if self.get(p[1]):
                return None
            self.kv[p[1]] = (p[2], clock['t'] + p[5])
            return 'OK'
        assert p[0] == 'EVAL' and p[1] in (L._RENEW_LUA, L._GIVE_BACK_LUA) and p[2] == 1, p
        if self.get(p[3]) != p[4]:
            return 0
        if p[1] == L._RENEW_LUA:
            self.kv[p[3]] = (p[4], clock['t'] + p[5])
        else:
            del self.kv[p[3]]
        return 1


class Dead(BaseException):
    pass


class Desk(Server):
    """A server whose look takes `takes` seconds. It can stop in the middle: 'clean' (the exit function runs) or 'crash'.
    The other servers go on in the meantime. `paid` holds each text that was paid for."""
    others, dies_after, how, renews = (), None, None, True

    def begin(self, others=(), dies_after=None, how=None, renews=True):
        self.others, self.dies_after, self.how, self.renews = others, dies_after, how, renews
        return self

    def work(self):
        t0, before = clock['t'], set(L._held)
        self.token = next(iter(before - {getattr(o, 'token', None) for o in self.others}), None)
        self.looks.append((t0, self.name, 'start'))
        while clock['t'] < t0 + self.takes:
            clock['t'] += 10
            if self.dies_after is not None and clock['t'] - t0 >= self.dies_after:
                self.wake = float('inf')
                if self.how == 'clean':
                    L._give_back(self.token)
                raise Dead()
            if self.renews and (clock['t'] - t0) % L.BEAT == 0:
                L._renew(self.token)
            for o in self.others:
                if o.wake <= clock['t']:
                    o.tick()
        self.looks.append((clock['t'], self.name, 'done'))

    def tick(self):
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                self.due, nap = L.step('job', self.work, self.every, self.due, self.db.get, self.db.set, self.leads)
                self.wake = clock['t'] + max(1, nap)
            except Dead:
                pass


def setting():
    db, looks, t0 = fresh()
    L._cmd, L._held = Claims(), {}
    L._stopping.clear()
    db.set('loop_due:job', {'due': t0}, 1)
    return db, looks, t0


def done(looks):
    return [(t, n) for t, n, what in looks if what == 'done']


def overlap(looks):
    """True when a second look starts while the first still runs."""
    running = set()
    for t, n, what in sorted(looks, key=lambda x: x[0]):
        if what == 'start':
            if running:
                return True
            running.add(n)
        else:
            running.discard(n)
    return False


real_cmd, real_held = L._cmd, L._held
db, looks, t0 = setting()                               # 1. a normal deploy: the old server stops 20 seconds into its look
new = Desk(db, looks, every=1800, first=60, name='new')
old = Desk(db, looks, every=1800, first=60, name='old').begin((new,), 20, 'clean')
old.wake, new.wake = t0 + 150, t0 + 160
run_until(t0 + 1700, old, new)
check('a normal deploy: the new server does the look within a minute or two, once', len(done(looks)) == 1 and done(looks)[0][1] == 'new' and looks[1][0] - looks[0][0] <= 100, looks)

db, looks, t0 = setting()                               # 2. two deploys in a row
c = Desk(db, looks, every=1800, first=60, name='C')
b = Desk(db, looks, every=1800, first=60, name='B').begin((c,), 30, 'clean')
a = Desk(db, looks, every=1800, first=60, name='A').begin((b, c), 20, 'clean')
a.wake, b.wake, c.wake = t0 + 150, t0 + 155, t0 + 400
run_until(t0 + 1700, a, b, c)
check('two deploys in a row: the third server does the look, once', [n for _, n in done(looks)] == ['C'] and looks[-2][0] - t0 <= 500, looks)

db, looks, t0 = setting()                               # 3. a crash: no exit function runs
new = Desk(db, looks, every=1800, first=60, name='new')
old = Desk(db, looks, every=1800, first=60, name='old').begin((new,), 50, 'crash')
old.wake, new.wake = t0 + 150, t0 + 160
run_until(t0 + 1700, old, new)
check('a crash: the claim ends by itself, and the look comes within four minutes, once', len(done(looks)) == 1 and 60 < looks[1][0] - looks[0][0] <= 240, looks)

db, looks, t0 = setting()                               # 4. a late give-back
slot = 'loop_due:job:claim:%d' % int(t0)
mine = L._claim('job', int(t0))
clock['t'] += L.CLAIM_TTL + 1                           # the old server hung, and its claim ended
theirs = L._claim('job', int(t0))
check('after a dead claim another server gets the look', bool(mine and theirs) and mine != theirs)
check('a late renewal by the old server is refused', L._renew(mine) is False and L._cmd.get(slot) == theirs)
check('a late give-back does not end the claim of the new server', L._give_back(mine) is False and L._cmd.get(slot) == theirs)
check('so a third server still gets nothing', L._claim('job', int(t0)) is None)
check('the new server can give back its own', L._give_back(theirs) is True and L._cmd.get(slot) is None)

db, looks, t0 = setting()                               # 5. a long look: the claim is renewed
b = Desk(db, looks, every=1800, first=60, name='B')
a = Desk(db, looks, every=1800, first=60, name='A', takes=1000).begin((b,))
a.wake, b.wake = t0 + 150, t0 + 160
run_until(t0 + 1700, a, b)
check('a look of 16 minutes: a second server that thinks it leads does not write the same text', done(looks) and [n for _, n, w in looks if w == 'start'] == ['A'], looks)

db, looks, t0 = setting()                               # 6. the claim of a look that is done
b = Desk(db, looks, every=1800, first=60, name='B')
a = Desk(db, looks, every=1800, first=60, name='A').begin((b,))
run_until(t0 + 1500, a, b)
check('two servers that both think they lead: one look, never two at a time', len(done(looks)) == 1 and not overlap(looks), looks)

db, looks, t0 = setting()                               # 7. the look was done between the reading of the time and the claim
reads = []


def rget(k):
    reads.append(k)
    return {'due': t0} if len(reads) == 1 else {'due': t0 + 1800}


got = L.step('job', lambda: looks.append('x'), 1800, t0, rget, db.set, lambda j: True)
check('the look is already done when the claim comes: it is not paid again', looks == [] and got[0] == t0 + 1800, (looks, got))

db, looks, t0 = setting()                               # 8. the exit function
tok = L._claim('job', int(t0))
with contextlib.redirect_stdout(io.StringIO()):
    L._on_exit()
check('a shutdown gives the claim back', L._cmd.kv == {} and L._held == {})
check('and a server that stops makes no new claim', L._claim('job', int(t0)) is None)
L._stopping.clear()


def cut():
    L._stopping.set()
    raise RuntimeError('cannot schedule new futures after shutdown')


with contextlib.redirect_stdout(io.StringIO()):
    L.step('job', cut, 1800, t0, db.get, db.set, lambda j: True)
check('a look that a shutdown cut short is not saved as done', db.get('loop_due:job') == {'due': t0}, db.kv)
L._stopping.clear()

db, looks, t0 = setting()                               # 9. Redis is down
L._cmd.up = False
check('no Redis: the look is done, as before', L._claim('job', 1) is True and L._held == {})
L._cmd.up = True
tok = L._claim('job', 1)
L._cmd.up = False
check('a give-back without Redis fails quietly', L._give_back(tok) is False)
L._cmd, L._held = real_cmd, real_held
import atexit
import subprocess
code = ("import sys, threading, time; sys.path.insert(0, %r); import loop_due as L; seen = []\n"
        "L._cmd = lambda p, timeout=5: (print(p[0], 'back' if p[1] == L._GIVE_BACK_LUA else '', flush=True), 'OK' if p[0] == 'SET' else 1)[1]\n"
        "threading.Thread(target=lambda: L.step('job', lambda: time.sleep(30), 9, 1.0, lambda k: None, lambda *a: print('SAVED', flush=True), lambda j: True), daemon=True).start()\n"
        "time.sleep(0.5); sys.exit(0)") % os.path.dirname(L.__file__)
out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=60).stdout.split()
check('a real process that stops in the middle of a look gives its claim back', out[:3] == ['SET', 'EVAL', 'back'] and 'SAVED' not in out, out)

print('Without Redis, and with errors')
db, looks, t0 = fresh(); db.up = False
s = Server(db, looks)
run_until(t0 + 4 * 3600, s)
check('no Redis: 15 minutes, then every three hours, as before', [t - t0 for t, _ in looks] == [900, 11700], [t - t0 for t, _ in looks])
db, looks, t0 = fresh()
s = Server(db, looks)
s.work = lambda: (looks.append((clock['t'], 'x')), 1 / 0)
run_until(t0 + 3600, s)
check('a look that fails does not run again at once', len(looks) == 1, looks)
db, looks, t0 = fresh()
db.kv['loop_due:job'] = {'due': 'x'}
check('a broken saved time is ignored', Server(db, looks).due == t0 + 900)

print('The real clock and the real leader check')
slept = []


class Stop(Exception):
    pass


def nap(s):
    slept.append(s)
    clock['t'] += s
    if len(slept) > 3:
        raise Stop()


import instance_lock
db, looks, t0 = fresh()
L._sleep, L._store, L._claim, instance_lock.own_this_job = nap, lambda: (db.get, db.set), db.claim, lambda job: True
try:
    with contextlib.redirect_stdout(io.StringIO()):
        L.run('job', lambda: looks.append(clock['t']), 10800, 900)
except Stop:
    pass
check('run() looks after its first wait, with no second wait in a line', looks[0] - t0 == 900 and slept[:3] == [900, 10800, 10800], slept)

print('Who uses it')
src = {f: open(os.path.join(os.path.dirname(L.__file__), f + '.py'), encoding='utf-8').read() for f in ('country_voice', 'regional_voice', 'level_jump', 'wikipedia_attention', 'tracker_voice')}
for f, words in (('country_voice', "loop_due.run('country_voice', _look, LOOP_INTERVAL_SEC, LOOP_FIRST_DELAY)"), ('regional_voice', "loop_due.run('regional_voice_watch', look, WATCH_SEC, first)"),
                 ('level_jump', "loop_due.run('gpi_level_jump', once, LOOK_SEC, LOOK_SEC)"), ('wikipedia_attention', "loop_due.run('wiki_attention', scan, REFRESH_HOURS * 3600, 600)"),
                 ('tracker_voice', "loop_due.run('tracker_voice', _look, LOOP_INTERVAL_SEC, LOOP_FIRST_DELAY_SEC)")):
    check(f + ' uses the shared loop', words in src[f])
import country_voice
check('no daily limit changed', (country_voice.COUNTRY_DAILY_CAP, country_voice.COUNTRY_TOTAL_CAP) == (2, 44))

print('\nall passed' if not fails else '\nFAILED: %s' % fails)
sys.exit(1 if fails else 0)
