"""
level_jump.py -- Asifah Analytics -- ME backend
v1.0.0 -- 28 December 2026

WHEN A COUNTRY RISES TO L4, THE WORLD SUMMARY MUST SAY SO SOON.

Why this exists: on Dec 28 the US struck Havana and Cuba rose to L4. The world summary is built every
six hours, so it said nothing about it for hours.

What it does, on the leader only, every five minutes:
  1. Reads the last good level of every tracker, on all five backends (scan_health.py saves them), in
     ONE Redis command. It compares them with the levels that it saw last time.
  2. A country that was below L4 and is now at L4 or higher is a jump. Several jumps at once are one job.
  3. If the regional summary does not show the new level yet, it asks that region to build its summary
     again from the saved scans. That is free.
  4. It builds the world index again. The writer (gpi_voice.py) then writes one new text, and
     regional_voice.py may write that region's.
  From the scan to the new text: 30 minutes at most. Until the new text is there, note() puts one free
  line under the old one: which country rose, when, and the report behind it.

COST GUARDRAILS
  * One paid world text for each job, about $0.07, inside the same daily cap of six. The cap does not
    grow. The routine updates stop at five, so that one stays free for a jump.
  * A country counts once in 24 hours. A level that goes up and down does not pay twice.
  * The 15-minute gap between two texts stays.
  * Nothing here runs on a page view. note() only reads.
  * The first look after a start with no memory only remembers. It never pays.
"""
import threading
import time
from datetime import datetime, timedelta, timezone

__version__ = '1.0.0'

LEVEL = 4
LOOK_SEC = 300
HOLD_HOURS = 24                 # one country counts once in this time
WAIT_LOOKS = 3                  # looks that a job waits for the regional summary
SEEN_KEY = 'gpi:level_jump:seen'
JUMPS_KEY = 'gpi:level_jump:recent'
TTL = 14 * 86400

SERVICES = {'me': ('asifah-backend',), 'wha': ('asifah-wha-backend',), 'asia': ('asifah-asia-backend',),
            'africa': ('asifah-africa-backend',), 'europe': ('asifah-europe-backend', 'asifa-europe-backend')}
OTHER_NAMES = {'dprk': ('north_korea',), 'car': ('central_african_republic',), 'cote_d_ivoire': ('ivory_coast',), 'turkey': ('turkiye',)}


def _dt(x):
    try:
        d = datetime.fromisoformat(str(x).replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def keys():
    """[(country, region, Redis key)] for every tracker."""
    import gpi_countries
    import scan_health
    return [(c, m['region'], scan_health.KEY % (s, name)) for c, m in gpi_countries.COUNTRIES.items() if m['tracker']
            for s in SERVICES[m['region']] for name in (c,) + OTHER_NAMES.get(c, ())]


def _mget(names):
    """The values, in order, in one Redis command. None when Redis does not answer."""
    import json
    import requests
    import gpi_voice as gv
    if not gv.UPSTASH_REDIS_URL or not gv.UPSTASH_REDIS_TOKEN:
        return None
    r = requests.post(gv.UPSTASH_REDIS_URL, headers={'Authorization': 'Bearer %s' % gv.UPSTASH_REDIS_TOKEN},
                      json=['MGET'] + list(names), timeout=15)
    got = r.json().get('result') if r.status_code == 200 else None
    return [json.loads(x) if x else None for x in got] if isinstance(got, list) else None


def levels(mget=_mget):
    """{country: {'level', 'at', 'region', 'headline', 'outlet'}} from the trackers' last good scans. None when unread."""
    want = keys()
    got = mget([k for _, _, k in want])
    if got is None:
        return None
    out = {}
    for (c, region, _), memo in zip(want, got):
        g = (memo or {}).get('good') if isinstance(memo, dict) else None
        if not isinstance(g, dict) or not isinstance(g.get('level'), (int, float)):
            continue
        row = {'level': int(g['level']), 'at': g.get('at') or '', 'region': region, 'headline': g.get('headline') or '', 'outlet': g.get('outlet') or ''}
        if c not in out or row['at'] > out[c]['at']:
            out[c] = row
    return out


def find(now_levels, seen, recent, now):
    """The new jumps: [{'country', 'region', 'was', 'now', 'at', 'headline', 'outlet'}]."""
    out = []
    for c, row in sorted(now_levels.items()):
        was = (seen or {}).get(c)
        if was is None or was >= LEVEL or row['level'] < LEVEL or c in recent:
            continue
        out.append({'country': c, 'region': row['region'], 'was': int(was), 'now': row['level'], 'at': row['at'] or now.isoformat(),
                    'found_at': now.isoformat(), 'headline': row['headline'][:200], 'outlet': row['outlet'][:60]})
    return out


def _summary_level(summary, country):
    try:
        return int(((summary or {}).get('theatre_summary') or {}).get(country, {}).get('level'))
    except (TypeError, ValueError, AttributeError):
        return None


def look(state, build, rget=None, rset=None, mget=_mget, rebuild_region=None, now=None):
    """One look. state keeps the waiting job between looks. Returns what it did, for the log and the tests."""
    import gpi_voice as gv
    import voice_levels
    rget, rset, now = rget or gv._rget, rset or gv._rset, now or datetime.now(timezone.utc)
    current = levels(mget)
    if not current:
        return 'unread'
    seen = rget(SEEN_KEY)
    recent = {c: j for c, j in (rget(JUMPS_KEY) or {}).items()
              if _dt(j.get('found_at')) and now - _dt(j['found_at']) < timedelta(hours=HOLD_HOURS)}
    if not isinstance(seen, dict) or not seen:
        rset(SEEN_KEY, {c: r['level'] for c, r in current.items()}, TTL)
        silent = sorted({c for c, _, _ in keys()} - set(current))
        return 'first look: %d countries%s' % (len(current), '. No reading yet: ' + ', '.join(silent) if silent else '')
    new = find(current, seen, recent, now)
    after = dict(seen, **{c: r['level'] for c, r in current.items()})
    if after != seen:
        rset(SEEN_KEY, after, TTL)
    if new:
        recent.update({j['country']: j for j in new})
        rset(JUMPS_KEY, recent, TTL)
        voice_levels._cache.pop(JUMPS_KEY, None)
        for j in new:
            print('[Level jump] %s: L%d -> L%d (%s)' % (j['country'], j['was'], j['now'], j['headline'][:90]))
        state['wait'], state['looks'] = [j['country'] for j in new] + state.get('wait', []), 0
    if not state.get('wait'):
        return 'quiet'
    late = []
    for c in list(state['wait']):
        j = recent.get(c) or {}
        if not j or current.get(c, {}).get('level', 0) < LEVEL:      # it went back before the text was written
            state['wait'].remove(c)
            continue
        if (_summary_level(rget(voice_levels.BLUF_KEY % j['region']), c) or 0) < LEVEL:
            late.append(j['region'])
    if not state['wait']:
        return 'gone again'
    state['looks'] += 1
    if late and state['looks'] <= WAIT_LOOKS:
        for region in sorted(set(late)):
            if rebuild_region:
                rebuild_region(region)
        late = [c for c in state['wait'] if (_summary_level(rget(voice_levels.BLUF_KEY % recent[c]['region']), c) or 0) < LEVEL]
        if late and state['looks'] < WAIT_LOOKS:
            return 'waits for the regional summary'
    names, state['wait'] = state['wait'], []
    build(sorted({recent[c]['region'] for c in names}))
    return 'built for %s' % ', '.join(names)


def start(build, rebuild_region):
    """The loop. build(regions) builds the world index and lets the writers write."""
    try:
        from instance_lock import my_turn
    except ImportError:
        my_turn = lambda job: True

    def loop():
        state, last = {}, ''
        time.sleep(LOOK_SEC)
        while True:
            try:
                if my_turn('gpi_level_jump'):
                    did = look(state, build, rebuild_region=rebuild_region)
                    if did != last:
                        print('[Level jump] %s' % did)
                    last = did
            except Exception as e:
                print('[Level jump] look skipped (non-fatal): %s: %s' % (type(e).__name__, str(e)[:120]))
            time.sleep(LOOK_SEC)
    threading.Thread(target=loop, daemon=True, name='gpi-level-jump').start()


# ── For the writer and the page: reads only ──────────────────────────────
def recent(rget=None, now=None):
    """The jumps of the last 24 hours, newest first."""
    import voice_levels
    got, now = (rget or voice_levels._rget)(JUMPS_KEY) or {}, now or datetime.now(timezone.utc)
    rows = [j for j in got.values() if isinstance(j, dict) and _dt(j.get('found_at')) and now - _dt(j['found_at']) < timedelta(hours=HOLD_HOURS)]
    return sorted(rows, key=lambda j: j['found_at'], reverse=True)


def untold(rec, rget=None, now=None):
    """The jumps that the stored text was not told about."""
    told = set((rec or {}).get('jumps_told') or [])
    return [j for j in recent(rget, now) if '%s %s' % (j['country'], j['found_at']) not in told]


def told(jumps):
    return ['%s %s' % (j['country'], j['found_at']) for j in jumps]


def _clock(at):
    try:
        from zoneinfo import ZoneInfo
        d = _dt(at).astimezone(ZoneInfo('America/New_York'))
        return '%s ET on %s %d' % (d.strftime('%I:%M %p').lstrip('0'), d.strftime('%B'), d.day)
    except Exception:
        return 'today'


def note(rec, freshness, status='', rget=None, now=None):
    """One line under the text: a country rose to L4 after it was written. Free, and it fails open."""
    try:
        import voice_levels as vl
        now = now or datetime.now(timezone.utc)
        jumps = untold(rec, rget, now)
        # A country that is below L4 again needs no line.
        jumps = [j for j in jumps if (_summary_level((rget or vl._rget)(vl.BLUF_KEY % j['region']), j['country']) or LEVEL) >= LEVEL]
        if not jumps:
            return freshness
        say = ['%s rose to L%d at %s.' % (vl._cap(vl._name(j['country'])), j['now'], _clock(j['at'])) +
               (' The report behind it: "%s"%s.' % (j['headline'], ' (%s)' % j['outlet'] if j['outlet'] else '') if j['headline'] else '')
               for j in jumps[:2]]
        if len(jumps) > 2:
            say.append('%d more rose to L4 or higher.' % (len(jumps) - 2))
        coming = now - _dt(jumps[0]['found_at']) < timedelta(minutes=30) and status not in ('daily_cap_reached', 'call_failed', 'disabled_no_key')
        end = 'The text above is from before that. ' + ('A new text comes within 30 minutes.' if coming else 'A new text comes with the next update.')
        return dict(freshness or {}, state='stale', plain=' '.join(say + [end]), level_jumps=[j['country'] for j in jumps])
    except Exception as e:
        print('[Level jump] note skipped: %s' % str(e)[:100])
        return freshness
