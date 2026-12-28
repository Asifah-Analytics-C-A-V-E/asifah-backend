"""
loop_due.py -- Asifah Analytics -- a writer's loop that keeps its place through a restart
v1.1.0 -- 28 December 2026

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
  still to come, and waits.

A SERVER THAT STOPS IN THE MIDDLE OF A LOOK (v1.1.0)
  Render stops the old server about two minutes after the new one is live. On December 28 the old one
  claimed the look of the regional texts 20 to 30 seconds before it stopped, twice in 20 minutes, and
  each claim then blocked the new server for 15 minutes.
  * A claim is now short (CLAIM_TTL) and carries a token of its own. The server that works renews it
    every BEAT seconds. When a server dies, its claim ends within CLAIM_TTL.
  * A server that shuts down gives the claim back at once, makes no new one, and does not save the
    look as done.
  * A server gives back or renews only its own claim: Redis compares the token and acts in one step.
  * After the claim, the server reads the saved time again. If another server did the look in the
    meantime, it does not look. So one planned look is not paid twice.

It decides WHEN a loop looks. It changes no daily limit, no budget and no rule on what is written.
Without Redis each loop runs on its own clock, as before.
"""
import atexit
import os
import threading
import time
import uuid

try:
    import requests
except ImportError:
    requests = None

__version__ = '1.1.0'

FLOOR = 150                  # seconds: the least wait after a restart
CLAIM_TTL = 120              # a claim that nobody renews ends after this: its server is dead
BEAT = 30                    # the server that works renews its claim this often
MAX_HOLD = 1800              # a look that hangs is not renewed for ever
STANDBY = 120                # another server leads: ask again after this (no Redis call)
KEEP = 7 * 24 * 3600
KEY = 'loop_due:%s'
CLAIM_KEY = 'loop_due:%s:claim:%d'

_now, _sleep = time.time, time.sleep         # the tests replace these


_RENEW_LUA = ("if redis.call('get', KEYS[1]) == ARGV[1] then "
              "return redis.call('expire', KEYS[1], ARGV[2]) else return 0 end")
_GIVE_BACK_LUA = ("if redis.call('get', KEYS[1]) == ARGV[1] then "
                  "return redis.call('del', KEYS[1]) else return 0 end")
_held = {}                   # token -> claim key: the looks that this process does now
_stopping = threading.Event()


def _cmd(payload, timeout=5):
    """One Redis command. Raises when Redis cannot be reached or refuses it."""
    url = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
    token = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
    if not (url and token and requests):
        raise RuntimeError('no Redis')
    r = requests.post(url, headers={'Authorization': 'Bearer %s' % token}, timeout=timeout, json=[str(p) for p in payload])
    if r.status_code != 200:
        raise RuntimeError('Redis: %s' % r.status_code)
    return r.json().get('result')


def _ending():
    """True from the moment this process begins to stop. The main thread ends before the exit functions run."""
    return _stopping.is_set() or not threading.main_thread().is_alive()


def _claim(job, slot):
    """A token when this server may do the look that was planned for `slot`, else None. Without Redis: True, as before."""
    if _ending():
        return None
    key, token = CLAIM_KEY % (job, slot), uuid.uuid4().hex
    try:
        got = _cmd(['SET', key, token, 'NX', 'EX', CLAIM_TTL]) == 'OK'
    except Exception:
        return True
    if not got:
        return None
    _held[token] = key
    return token


def _renew(token):
    """Keep the claim alive. False when it is not ours any more."""
    key = _held.get(token)
    return bool(key) and int(_cmd(['EVAL', _RENEW_LUA, 1, key, token, CLAIM_TTL]) or 0) == 1


def _give_back(token):
    """End our claim now, so that another server can do the look. It never ends the claim of another server."""
    key = _held.pop(token, None)
    if not key:
        return False
    try:
        return int(_cmd(['EVAL', _GIVE_BACK_LUA, 1, key, token], timeout=3) or 0) == 1
    except Exception:
        return False                             # the claim ends by itself, within CLAIM_TTL


def _keep_alive(job, token):
    """Renew the claim in a thread while the look runs. Returns the event that ends the thread."""
    done = threading.Event()

    def beat():
        for _ in range(int(MAX_HOLD / BEAT)):
            if done.wait(BEAT):
                return
            try:
                if not _renew(token):
                    print('[Loop] %s: the claim is not ours any more' % job)
                    return
            except Exception:
                pass                             # one lost beat: the claim lives for three more
    threading.Thread(target=beat, daemon=True, name='loop-due-claim').start()
    return done


def _on_exit():
    """The server stops: no new claim, and the open ones go back."""
    _stopping.set()
    for token in list(_held):
        if _give_back(token):
            print('[Loop] a look was stopped by a shutdown: its claim is given back')


atexit.register(_on_exit)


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
    token = (claim or _claim)(job, int(due))
    if not token:                                       # another server does this look now
        return due, 60
    moved = _due(job, rget)
    if moved and moved - _now() > 1:                    # another server did it just before our claim
        _held.pop(token, None)
        return moved, min(moved - _now(), every)
    alive = _keep_alive(job, token) if token in _held else None
    try:
        work()
    except Exception as e:
        print('[Loop] %s: look failed (non-fatal): %s: %s' % (job, type(e).__name__, str(e)[:160]))
    finally:
        if alive:
            alive.set()
    if _ending():                                       # a look that a shutdown cut short is not done: the next server does it
        return due, 60
    due = _now() + every
    rset(KEY % job, {'due': due, 'last': _now()}, KEEP)
    _held.pop(token, None)                              # the look is done and its next time is saved: the claim ends by itself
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
