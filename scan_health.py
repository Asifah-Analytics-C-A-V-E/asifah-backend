"""
scan_health.py -- Asifah Analytics -- SHARED MODULE (byte-identical on all 5 backends)
v1.0.0 -- 24 December 2026
v1.1.0 -- 26 December 2026: a scan whose Google News searches failed is a failed
          scan, however many articles its other feeds brought (search_health.py).
v1.2.0 -- 26 December 2026: one log line per scan: Google News searches made,
          refused, retried, and whether the scan's level was held.
v1.3.0 -- 26 December 2026: year-end lists that look_back.py left out still count as
          articles that came in, so they never make a scan look thin.
v1.4.0 -- 27 December 2026: a level never falls on a scan that lost even one Google
          News search. On Dec 27 Google refused Afghanistan's main search, one of five.
          That is under a third, so the scan passed as healthy and L4 fell to L2.
v1.5.0 -- 27 December 2026: a scan that direct_feeds.py filled is judged on the news it
          holds. Only a real gap holds a level.

A FAILED SCAN IS NOT A QUIET COUNTRY.

On Dec 21 2026 Google News refused the Africa backend for one scan. Niger went
from L4 to L0 on one usable article, ten minutes after it read L4 from 74. Mali,
Burkina Faso, Ivory Coast, Rwanda, Ghana, Mozambique and the Central African
Republic fell with it. On Dec 19 Canada and Panama read L0 from no articles at all.

WHAT THIS FILE DOES
level_gate.apply() calls it on every tracker's final result. It compares the
number of articles in this scan with the usual number for that tracker (the
median of its good scans in the last 10 days):

  ok      half the usual number or more.   The scan stands, up or down.
  thin    35% to 50% of the usual number.  A lower level waits until three thin
          scans in a row, over 12 hours or more, agree. Then it stands.
  failed  under 35%, or no articles.       A lower level never stands.
          v1.1.0: also a scan that lost its Google News searches (a third or
          more of them failed), whatever its article count. A search that
          worked and found nothing is not a failure. If such a scan finds the
          last good level again, that level stands and its date is refreshed.

  partial v1.4.0: any other scan that lost one or more Google News searches. A lower
          level waits for the next scan with every search read, for about a day at
          most (PART_HOURS). Then the lower level stands, because most searches worked.
          v1.5.0: not when the gap is filled. It is filled when two or more of the
          country's own outlets had news of it in place of the refused search (direct_feeds.py)
          and the scan holds 90% of its usual number of articles or more (FULL_SHARE).
          A search that Google answered on the second try is not a refused search.

While a scan is thin or failed, the tracker keeps its last good level, and its
level sentence says when that reading was taken.

THE GUARDS
  * A level is never kept more than 48 hours. After that the country has "no
    reading": its sentence says so, the regional summary lists it as missing and
    the daily record leaves its level blank.
  * A quiet week with a healthy scan lowers the level at once. This file looks at
    how much news came in, never at how calm it is.
  * A higher level always stands, however few articles there are. Reports are
    evidence; missing reports are not.
  * A tracker with a floor (Ukraine: L4 while the war is hot, and the seven-day
    truce rule) is left exactly as it was.
  * A thin or failed scan is not used as the "a week ago" reading either, so a
    false L0 can't make next week look like a rise.
  * A tracker that changes how it picks its news gets a new usual number. When the
    tracker's file changes and its scans get smaller, two scans an hour apart
    settle the new size. A tracker that keeps coming back small for four days,
    with some articles each time, also gets a new usual number.
  * With no usual number yet (first scans, or none in 10 days) it does nothing.

It starts no scan and calls no news source. It keeps one small Redis value per
tracker (one read and one write a scan). Every function fails OPEN.

PUBLIC API
  assess(result, tracker, now)                       -> health
  settle(result, tracker, health, level, keys, floor, now, name) -> result
  keep_words(result, tracker, level)                 -> result (trackers with word levels)
  week_ago_fit(health, level)                        -> bool (level_gate's weekly record)
  no_reading(result)                                 -> bool
  reading_time(result)                               -> ISO time of a kept level, or None
"""

import hashlib
import os
import re
from datetime import datetime, timezone, timedelta

__version__ = '1.5.0'

FAILED_SHARE = 0.35
THIN_SHARE = 0.50
KEEP_HOURS = 48
PART_HOURS = 26         # two scans of a 12-hour tracker: how long a partial scan can hold a level
FULL_SHARE = 0.9        # v1.5.0: a scan this close to its usual size has no gap left
THIN_SCANS, THIN_HOURS = 3, 12
NEW_CODE_SCANS, NEW_CODE_HOURS = 2, 1       # small scans that settle a new size after the tracker's file changed
LONG_SCANS, LONG_HOURS = 3, 96              # and after any other lasting drop
USUAL_DAYS, USUAL_SCANS = 10, 24
MIN_USUAL = 20          # a tracker that reads fewer articles than this is judged only on "none at all"
KEY = 'scan_health:%s:%s'
KEY_TTL = 30 * 86400

# The widest count a tracker reports comes first: articles fetched, then articles
# read, then articles on the subject.
_COUNT_FIELDS = ('articles_fetched', 'articles_scanned', 'total_articles_scanned', 'total_articles',
                 'article_count')
_WINDOW_FIELDS = ('days_analyzed', 'window_days')
_SECONDS_FIELDS = ('scan_time_seconds', 'scan_seconds', 'scan_duration_seconds', 'duration_seconds')
_WORD_KEYS = re.compile(r'(^|_)(label|color)$|^(alert_level|composite_level)$')
_SCORE_KEYS = re.compile(r'(^|_)score$')


def _num(v):
    return None if isinstance(v, bool) or not isinstance(v, (int, float)) else v


def _time(v):
    try:
        t = datetime.fromisoformat(str(v).replace('Z', '+00:00'))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def article_count(result):
    """How many articles this scan read, or None when the tracker doesn't say."""
    cov = result.get('coverage')
    if isinstance(cov, dict) and _num(cov.get('articles_total')) is not None:
        return int(cov['articles_total'])
    for f in _COUNT_FIELDS:
        if _num(result.get(f)) is not None:
            return int(result[f])
    # China, Taiwan, India and Vietnam pass only their actors to the level rule.
    actors = result.get('actors')
    if isinstance(actors, dict):
        ns = [_num(a.get('article_count')) for a in actors.values() if isinstance(a, dict)]
        ns = [n for n in ns if n is not None]
        if ns:
            return int(sum(ns))
    return None


def _look_backs(result):
    """v1.3.0: year-end lists this scan left out (look_back.py). 'articles_fetched' is
    counted before they go, so nothing is added to it. Never raises."""
    try:
        import look_back
        n = look_back.take_left_out()
        cov = result.get('coverage')
        total = isinstance(cov, dict) and _num(cov.get('articles_total')) is not None
        return 0 if not total and _num(result.get('articles_fetched')) is not None else n
    except Exception:
        return 0


_CODE = {}


def code_of(frame):
    """A short fingerprint of the tracker file that called the level rule, or None."""
    try:
        path = frame.f_code.co_filename
        if path not in _CODE:
            with open(path, 'rb') as f:
                _CODE[path] = hashlib.md5(f.read()).hexdigest()[:8]
        return _CODE[path]
    except Exception:
        return None


def _usual(counts):
    ns = sorted(c['n'] for c in counts)
    return ns[len(ns) // 2] if len(ns) >= 2 else None


def searches_lost(result, now=None, check=None):
    """v1.1.0: did this scan lose its Google News searches? (search_health.py)
    Returns the check, or None when it can't be told. Never raises."""
    try:
        if check is None:
            import search_health
            check = search_health.check
        secs = next((result.get(f) for f in _SECONDS_FIELDS if _num(result.get(f)) is not None), None)
        window = max(300, min(3600, float(secs) + 120)) if secs is not None else None
        stamp = now.timestamp() if isinstance(now, datetime) else None
        got = check(window, stamp)
        return got if isinstance(got, dict) else None
    except Exception as e:
        print('[Scan Health] searches not checked (%s)' % str(e)[:80])
        return None


def _scan_line(tracker, searches, held, direct=None):
    """One log line per scan, so the logs show how often Google refuses us. Never raises."""
    try:
        if not isinstance(searches, dict) or not searches.get('searches'):
            return
        print('[Scan Health] %s: %d Google News searches, %d refused, %d retried (%d worked on retry)%s%s; held: %s'
              % (tracker, searches.get('searches', 0), searches.get('failed', 0), searches.get('retried', 0),
                 searches.get('recovered', 0), '' if searches.get('scope') == 'own' else ' [backend, same minutes]',
                 '; %d stories from %d outlets\' own feeds' % (direct['stories'], direct['outlets']) if direct else '',
                 held))
    except Exception:
        pass


def _direct(searches, take=None):
    """v1.5.0: what direct_feeds.py read in place of this scan's refused searches, or None."""
    try:
        if take is None:
            import direct_feeds
            take = direct_feeds.take_filled
        got = take()
        return got if got and isinstance(searches, dict) and searches.get('failed') else None
    except Exception:
        return None


def assess(result, tracker, now=None, read=None, code=None, searches=None, direct=None):
    """Was this a healthy scan? Never raises. state: 'ok', 'thin', 'failed' or 'unknown'.
    `code` identifies the tracker's file: a changed file may read news differently.
    `searches` and `direct` (tests) stand in for search_health.check and direct_feeds.take_filled."""
    health = {'state': 'unknown', 'articles': None, 'usual': None, 'memo': None}
    try:
        now = now or datetime.now(timezone.utc)
        n = article_count(result)
        look_backs = _look_backs(result)
        if n is not None:
            n += look_backs
        lost = searches_lost(result, now, searches)
        health['searches'] = lost
        health['direct'] = _direct(lost, direct)
        lost = bool(lost and lost.get('lost'))
        if n is None:
            _scan_line(tracker, health['searches'], 'no (no article count)')
            return health
        if read is None:
            import level_gate
            read = level_gate._redis_get
        memo = read(_key(tracker))
        memo = memo if isinstance(memo, dict) else {}
        window = next((result.get(f) for f in _WINDOW_FIELDS if _num(result.get(f)) is not None), None)
        counts = [c for c in memo.get('counts') or []
                  if isinstance(c, dict) and _num(c.get('n')) is not None and _time(c.get('ts'))
                  and now - _time(c['ts']) <= timedelta(days=USUAL_DAYS)]
        same = [c for c in counts if c.get('w') == window]
        usual = _usual([c for c in same if c.get('c') == code])
        new_code = usual is None            # no usual number yet for this version of the tracker
        if new_code:
            usual = _usual(same)
        state = 'unknown'
        if usual is not None and usual >= 5 and n == 0:
            state = 'failed'
        elif usual is not None:
            share = n / usual if usual >= MIN_USUAL else 1
            state = 'failed' if share < FAILED_SHARE else 'thin' if share < THIN_SHARE else 'ok'
        if lost:
            # v1.1.0: the searches failed, so the article count says nothing about how
            # quiet the country is. Leave the thin and small-scan counts as they were.
            state = 'failed'
        thin = list(memo.get('thin') or []) if state in ('thin', 'failed') else []
        if state == 'thin':
            thin = (thin + [now.isoformat()])[-12:]
            first = _time(thin[0])
            if len(thin) >= THIN_SCANS and first and now - first >= timedelta(hours=THIN_HOURS):
                state = 'ok'                # it keeps coming back this size: this is the new usual
        # Small scans in a row that did find news. The tracker may simply read less now.
        small = memo.get('small') if lost else None
        if state in ('thin', 'failed') and n and not lost:
            old = memo.get('small') if isinstance(memo.get('small'), dict) else {}
            if old.get('c') != code or not _time(old.get('since')):
                old = {'since': now.isoformat(), 'scans': 0, 'c': code}
            small = dict(old, scans=int(old['scans']) + 1)
        if small:
            lasted = now - _time(small['since'])
            if (new_code and small['scans'] >= NEW_CODE_SCANS and lasted >= timedelta(hours=NEW_CODE_HOURS)) or \
                    (small['scans'] >= LONG_SCANS and lasted >= timedelta(hours=LONG_HOURS)):
                state = 'ok'
                print('[Scan Health] %s: %s articles is the new usual size (it was %s)' % (tracker, n, usual))
                counts = []                 # start again from this size
        health.update(state=state, articles=n, usual=usual, window=window, code=code,
                      memo={'counts': counts, 'thin': thin, 'small': small if state != 'ok' else None,
                            'good': memo.get('good')}, lost=lost)
    except Exception as e:
        print('[Scan Health] %s: not checked (%s)' % (tracker, str(e)[:80]))
        health['memo'] = None
    return health


def _key(tracker):
    # The US tracker runs on two backends that read different feeds, so each keeps its own.
    return KEY % (os.environ.get('RENDER_SERVICE_NAME') or 'local', tracker)


def when_words(iso):
    """'Dec 21 at 5:27 PM ET'"""
    t = _time(iso)
    if t is None:
        return 'an earlier scan'
    zone = 'UTC'
    try:
        from zoneinfo import ZoneInfo
        t, zone = t.astimezone(ZoneInfo('America/New_York')), 'ET'
    except Exception:
        t = t.astimezone(timezone.utc)
    return '%s %d at %d:%02d %s %s' % (t.strftime('%b'), t.day, t.hour % 12 or 12, t.minute,
                                       'AM' if t.hour < 12 else 'PM', zone)


def _gap_filled(health):
    """v1.5.0: did the country's own outlets fill what the refused searches left out?
    Two outlets, because one outlet alone can't confirm an event."""
    direct, n, usual = health.get('direct'), health.get('articles'), health.get('usual')
    return bool(isinstance(direct, dict) and (direct.get('outlets') or 0) >= 2
                and n and usual and n >= FULL_SHARE * usual)


def _part_lost(health):
    """v1.4.0: some of this scan's Google News searches failed, but not enough to call it failed.
    v1.5.0: and nothing else filled the gap."""
    searches = (health or {}).get('searches')
    return bool(isinstance(searches, dict) and (searches.get('failed') or 0) >= 1 and not health.get('lost')
                and health.get('state') in ('ok', 'unknown') and not _gap_filled(health))


def _good_level(health):
    good = ((health or {}).get('memo') or {}).get('good')
    return _num(good.get('level')) if isinstance(good, dict) else None


def week_ago_fit(health, level):
    """Can this scan serve as "a week ago" later? Not when it is thin or failed, and not when
    it reads lower than the last good level with a search missing. Never raises."""
    try:
        if health.get('state') in ('thin', 'failed'):
            return False
        good = _good_level(health)
        return not (_part_lost(health) and good is not None and int(level) < int(good))
    except Exception:
        return True


def _part_words(searches):
    if searches.get('scope') == 'own':
        n, bad = searches.get('searches', 0), searches.get('failed', 0)
        return 'Google News refused %d of our %d searches in the newest scan' % (bad, n)
    return 'Google News refused some of our searches in the newest scan'


def _kept_sentence(who, good, ladder, lost=False, part=None):
    lv = max(0, min(6, int(good['level'])))
    word = ladder[lv][0].lower()
    why = ('%s, so the level did not fall. It can fall when a scan reads every search.' % _part_words(part) if part
           else 'Some news searches failed in the newest scan, so it did not change the level.' if lost
           else 'The newest scan found too few articles to change it.')
    text = ('%s stays at L%d, %s %s posture. This reading is from %s. %s'
            % (who, lv, 'an' if word[0] in 'aeiou' else 'a', word, when_words(good['at']), why))
    if good.get('headline'):
        text += ' The main report was "%s"%s.' % (str(good['headline']).rstrip('.'),
                                                  ' (%s)' % good['outlet'] if good.get('outlet') else '')
    return text


def _blank_sentence(who, good, lost=False):
    return ('%s has no current reading. %s since %s. The last good '
            'reading was L%d. It is more than %d hours old, so we no longer show it.'
            % (who, 'Our news searches have failed' if lost else 'Our scans have found too few articles',
               when_words(good['at']), int(good['level']), KEEP_HOURS))


def settle(result, tracker, health, level, keys, floor=None, now=None, name=None, write=None):
    """Keep the last good level when the scan was thin or failed. Changes result in place."""
    memo = (health or {}).get('memo')
    if not isinstance(memo, dict):
        return result
    try:
        import level_gate
        now = now or datetime.now(timezone.utc)
        good = memo.get('good') if isinstance(memo.get('good'), dict) else None
        state, note, reading_at = health['state'], '', None
        weak = state in ('thin', 'failed')
        says = result.get('level_explainer') if isinstance(result.get('level_explainer'), dict) else {}
        who = level_gate._display_name(tracker, name)
        shown = 'current'
        # Searches failed but the scan found the good level again: the reading is still
        # true, so it stands and refreshes the good reading's date.
        again = bool(health.get('lost') and good and _num(good.get('level')) is not None
                     and int(level) == int(good['level']))
        # v1.4.0: one refused search can hide the story that set the level.
        part = bool(_part_lost(health) and floor is None and good and _good_level(health) is not None
                    and int(level) < int(good['level']) and _time(good.get('at'))
                    and now - _time(good['at']) <= timedelta(hours=PART_HOURS))
        if part:
            state = 'partial'
        if (weak or part) and floor is None and good and not again and _time(good.get('at')) \
                and int(level) <= int(good['level']):
            if now - _time(good['at']) > timedelta(hours=KEEP_HOURS):
                shown, note, reading_at = 'no_reading', _blank_sentence(who, good, health.get('lost')), good['at']
                says = dict(says, label='No reading', meaning='no current reading', sentence=note, no_reading=True)
            elif int(level) < int(good['level']):
                shown, note, reading_at = 'kept', _kept_sentence(who, good, level_gate.PLATFORM_LADDER,
                                                                 health.get('lost'),
                                                                 health['searches'] if part else None), good['at']
                for k, v in (good.get('fields') or {}).items():
                    if k in result:
                        result[k] = v
                gate = result.get('level_gate')
                if isinstance(gate, dict):
                    searches = health.get('searches') or {}
                    gate.update(level=int(good['level']), held=False, kept_from=good['at'],
                                basis=('Kept from the last good scan. %d of this scan\'s %d Google News searches '
                                       'failed.' % (searches.get('failed', 0), searches.get('searches', 0)))
                                if health.get('lost') or part else
                                'Kept from the last good scan. This scan read %s articles; %s.'
                                % (health['articles'], '%s is usual' % health['usual']
                                   if health.get('usual') is not None else 'no usual size is known yet'))
                lv = max(0, min(6, int(good['level'])))
                label, meaning = level_gate.PLATFORM_LADDER[lv]
                says = dict(says, level=lv, label=label, meaning=meaning, sentence=note,
                            headline=good.get('headline') or '', outlet=good.get('outlet') or '')
            if shown != 'current':
                print('[Scan Health] %s: %s scan (%s articles, usual %s%s). %s' % (
                    tracker, state, health['articles'], health['usual'],
                    ', searches failed' if health.get('lost') or part else '',
                    'Kept L%d from %s' % (good['level'], good['at']) if shown == 'kept' else 'No reading for 48 h'))
        _scan_line(tracker, health.get('searches'),
                   'yes, kept L%d' % int(good['level']) if shown == 'kept' else
                   'yes, no reading' if shown == 'no_reading' else 'no', health.get('direct'))
        info = {'state': shown, 'scan': state, 'articles': health['articles'], 'usual': health['usual'],
                'reading_at': reading_at, 'note': note, 'version': __version__}
        if health.get('searches'):
            info['searches'] = {k: health['searches'].get(k)
                                for k in ('searches', 'failed', 'retried', 'recovered', 'scope', 'lost')}
        if health.get('direct'):
            info['direct'] = dict(health['direct'], filled=_gap_filled(health))
        # Kept inside level_explainer: the regional summaries read a tracker's other
        # blocks for a 'state' or a 'level', and would take this one for a thread.
        result['level_explainer'] = dict(says, scan_health=info)
        # Learn from healthy scans, and from a weak one that found something higher.
        if state in ('ok', 'unknown') and health['articles']:
            memo['counts'] = (memo['counts'] + [{'ts': now.isoformat(), 'n': health['articles'],
                                                 'w': health.get('window'),
                                                 'c': health.get('code')}])[-USUAL_SCANS:]
        if (state in ('ok', 'unknown') and health['articles']) or \
                (weak and shown == 'current' and good and (int(level) > int(good['level']) or again)):
            memo['good'] = {
                'level': int(level), 'at': now.isoformat(),
                'headline': says.get('headline') or '', 'outlet': says.get('outlet') or '',
                'fields': {k: v for k, v in result.items()
                           if k in keys or (_WORD_KEYS.search(k) and isinstance(v, (str, int)))
                           or (_SCORE_KEYS.search(k) and _num(v) is not None)},
            }
        (write or level_gate._redis_set)(_key(tracker), memo, KEY_TTL)
    except Exception as e:
        print('[Scan Health] %s: not settled (%s)' % (tracker, str(e)[:80]))
    return result


def keep_words(result, tracker, level, name=None, now=None, code=None):
    """The same guard for a tracker that reads in words ('high', 'critical') and does
    not use the shared level rule: Belarus and Poland. `level` is the level the
    regional summary reads from this result. A healthy scan leaves the result as it
    was. A kept level goes in theatre_level_platform, which the summary reads first."""
    try:
        import sys
        import level_gate
        now = now or datetime.now(timezone.utc)
        health = assess(result, tracker, now, code=code or code_of(sys._getframe(1)))
        best = level_gate._best_headline(result) or ('', '')
        result['level_explainer'] = {'tracker': str(tracker), 'headline': best[0], 'outlet': best[1]}
        settle(result, tracker, health, int(level or 0), (), now=now, name=name)
        info = _info(result)
        if info.get('state') not in ('kept', 'no_reading'):
            result.pop('level_explainer', None)
        elif info['state'] == 'kept':
            result['theatre_level_platform'] = result['level_explainer']['level']
        else:
            result['level_explainer']['level'] = 0
    except Exception as e:
        result.pop('level_explainer', None)
        print('[Scan Health] %s: words not checked (%s)' % (tracker, str(e)[:80]))
    return result


def _info(result):
    says = result.get('level_explainer') if isinstance(result, dict) else None
    box = says.get('scan_health') if isinstance(says, dict) else None
    return box if isinstance(box, dict) else {}


def no_reading(result):
    """True when the country has had no healthy scan for 48 hours."""
    return _info(result).get('state') == 'no_reading'


def reading_time(result):
    """When a kept level was read (ISO time), or None for a current one."""
    info = _info(result)
    return info.get('reading_at') if info.get('state') == 'kept' else None
