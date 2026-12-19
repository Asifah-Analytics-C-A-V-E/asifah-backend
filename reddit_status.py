"""
reddit_status.py -- one switch for every Reddit fetcher in this backend.
v1.0.0 -- Dec 19, 2026

WHY THIS EXISTS
  Reddit closed its public RSS feeds on Nov 13, 2026, stopped taking new
  public API access requests on Oct 31, 2026, and ends the remaining public
  Data API in March 2027 (press reports of Reddit's Sep 30, 2026 posts:
  TechCrunch, CPO Magazine). Render's logs on Dec 19 showed HTTP 403 on
  every subreddit, every tracker. Asifah has no approved access and will not
  buy a data contract while it earns no money (Rachel, Dec 19).

  Before this file, each tracker kept asking anyway: dozens of refused calls
  per cycle, and at least one health check that read the refusals as
  "reachable_but_empty" -- the exact lie the platform's absence-honest
  doctrine forbids. A closed source is not a quiet source.

HOW IT WORKS
  Every Reddit fetcher starts with `if reddit_off(): return <its empty value>`.
  No request leaves the server. Health reports say 'closed_by_platform'.

  To turn Reddit back on (e.g. an approved Data API app or a partner
  agreement), set REDDIT_ENABLED=true on Render. Nothing else changes; the
  old fetch code is still in place underneath the switch.
"""
import os

REDDIT_ENABLED = os.getenv('REDDIT_ENABLED', '').strip().lower() in ('1', 'true', 'yes', 'on')

REDDIT_STATE = 'closed_by_platform'
REDDIT_CLOSED_SINCE = '2026-11-13'
REDDIT_CLOSED_NOTE = ('Reddit closed public RSS on 2026-11-13 and ends public Data API '
                      'access in March 2027. Asifah has no approved access, so this lane '
                      'is off. Missing data, not an absent conversation.')

_logged = set()


def reddit_off(caller=None):
    """True when Reddit fetching is switched off (the default).

    Prints one line per caller per process, so the log says why Reddit is
    silent without repeating it every cycle.
    """
    if REDDIT_ENABLED:
        return False
    if caller and caller not in _logged:
        _logged.add(caller)
        print(f'[Reddit] {caller}: lane closed by platform since {REDDIT_CLOSED_SINCE} '
              f'-- not fetching (set REDDIT_ENABLED=true to retry)')
    return True


def closed_probe():
    """Probe dict for fetchers that return (posts, probe)."""
    # Carries every key the existing probes use (Europe trackers: ok/blocked/
    # status; Syria humanitarian: reached/failed/failures/per_sub/sensed), so
    # callers that read any of them keep working.
    return {'attempted': 0, 'ok': 0, 'reached': 0, 'blocked': 0, 'failed': 0,
            'status': {}, 'failures': [], 'per_sub': {}, 'sensed': False,
            'state': REDDIT_STATE, 'note': REDDIT_CLOSED_NOTE}


def health_block():
    """Small dict for /health and source-health payloads."""
    return {'state': REDDIT_STATE if not REDDIT_ENABLED else 'enabled',
            'enabled': REDDIT_ENABLED,
            'closed_since': REDDIT_CLOSED_SINCE,
            'note': REDDIT_CLOSED_NOTE if not REDDIT_ENABLED else ''}


if __name__ == '__main__':
    assert reddit_off('self-test') is (not REDDIT_ENABLED)
    p = closed_probe()
    assert p['ok'] == 0 and p['state'] == 'closed_by_platform'
    assert health_block()['closed_since'] == '2026-11-13'
    print('reddit_status self-test ok; enabled =', REDDIT_ENABLED)
