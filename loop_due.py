"""
loop_due.py -- Asifah Analytics -- a writer's loop that keeps its place through a restart
v1.0.0 -- 28 December 2026

THE PROBLEM
  Each writer's loop slept first (country_voice.py: 15 minutes) and looked after that. A restart
  started the sleep again. On the morning of December 28 the server restarted every few minutes, so
  the country texts could not be written for more than an hour after the news.
  instance_lock.my_turn() then added a second wait of up to 18 minutes, so that 37 jobs do not start
  together. A restart started that one again too.

WHAT IT DOES
  The time of the next look is saved in Redis, with the time of the last one. After a restart the loop
  waits only for what is left, and never less than FLOOR, so that the first scans can load. It never
  waits longer than it did before: the first wait after a restart is still the limit. It takes no place
  in the line of my_turn(): the saved times already keep these few jobs apart.

ONE WRITER
  Only the leader looks (instance_lock.py). Before it looks, it claims that one planned look in Redis
  (SET NX). A second server that takes over in the same minute finds the claim, or a next look that is
  still to come, and waits. A claim ends after CLAIM_TTL, so a look that a restart stopped is done again.

It decides WHEN a loop looks. It changes no daily limit, no budget and no rule on what is written.
Without Redis each loop runs on its own clock, as before.
"""
import os
import time

try:
    import requests
except ImportError:
    requests = None

__version__ = '1.0.0'

FLOOR = 150                  # seconds: the least wait after a restart
CLAIM_TTL = 900              # a look that did not finish in this time may be done again
STANDBY = 300                # another server leads: ask again after this
KEEP = 7 * 24 * 3600
KEY = 'loop_due:%s'
CLAIM_KEY = 'loop_due:%s:claim:%d'

_now, _sleep = time.time, time.sleep         # the tests replace these


def _claim(job, slot):
    """True when this server may do the look that was planned for `slot`. Without Redis: True, as before."""
    url = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
    token = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
    if not (url and token and requests):
        return True
    try:
        r = requests.post(url, headers={'Authorization': 'Bearer %s' % token}, timeout=5,
                          json=['SET', CLAIM_KEY % (job, slot), str(os.getpid()), 'NX', 'EX', str(CLAIM_TTL)])
        return r.json().get('result') == 'OK' if r.status_code == 200 else True
    except Exception:
        return True


def _store():
    import gpi_voice as gv
    return gv._rget, gv._rset


def _due(job, rget):
    """The saved time of the next look, or None."""
    try:
        return float((rget(KEY % job) or {}).get('due') or 0) or None
    except Exception:
        return None


def start(job, first, rget, rset):
    """After a restart: when is the next look? The saved time, or `first` seconds from now when that is sooner."""
    now, saved = _now(), _due(job, rget)
    due = min(saved, now + first) if saved else now + first
    if due != saved:
        rset(KEY % job, {'due': due, 'last': (rget(KEY % job) or {}).get('last')}, KEEP)
    return due


def step(job, work, every, due, rget, rset, leads, claim=None):
    """One round. Returns (when to look next, seconds to sleep now)."""
    if not leads(job):
        return due, STANDBY
    now, saved = _now(), _due(job, rget)
    due = saved or due
    if due - now > 1:                                   # the look is done, or it is not time yet
        return due, min(due - now, every)
    if not (claim or _claim)(job, int(due)):            # another server does this look now
        return due, 60
    try:
        work()
    except Exception as e:
        print('[Loop] %s: look failed (non-fatal): %s: %s' % (job, type(e).__name__, str(e)[:160]))
    due = _now() + every
    rset(KEY % job, {'due': due, 'last': _now()}, KEEP)
    return due, every


def run(job, work, every, first, floor=FLOOR):
    """The loop: work() every `every` seconds, on one server. Run it in a thread; it does not return."""
    try:
        from instance_lock import own_this_job
    except ImportError:
        def own_this_job(_job):
            return True
    rget, rset = _store()
    due = start(job, first, rget, rset)
    nap = max(floor, due - _now())
    print('[Loop] %s: next look in %d seconds' % (job, nap))
    while True:
        if nap > 0:
            _sleep(nap)
        try:
            due, nap = step(job, work, every, due, rget, rset, own_this_job)
        except Exception as e:
            print('[Loop] %s: %s' % (job, str(e)[:160]))
            nap = 60
