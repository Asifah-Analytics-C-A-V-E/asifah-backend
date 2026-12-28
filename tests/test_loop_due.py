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
for f, words in (('country_voice', "loop_due.run('country_voice', _look, LOOP_INTERVAL_SEC, LOOP_FIRST_DELAY)"), ('regional_voice', "loop_due.run('regional_voice_watch', look, WATCH_SEC, 12 * 60)"),
                 ('level_jump', "loop_due.run('gpi_level_jump', once, LOOK_SEC, LOOK_SEC)"), ('wikipedia_attention', "loop_due.run('wiki_attention', scan, REFRESH_HOURS * 3600, 600)"),
                 ('tracker_voice', "loop_due.run('tracker_voice', _look, LOOP_INTERVAL_SEC, LOOP_FIRST_DELAY_SEC)")):
    check(f + ' uses the shared loop', words in src[f])
import country_voice
check('no daily limit changed', (country_voice.COUNTRY_DAILY_CAP, country_voice.COUNTRY_TOTAL_CAP) == (2, 44))

print('\nall passed' if not fails else '\nFAILED: %s' % fails)
sys.exit(1 if fails else 0)
