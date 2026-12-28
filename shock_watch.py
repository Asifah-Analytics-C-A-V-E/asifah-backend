"""
Asifah Analytics -- SHOCK WATCH  (ME backend, all countries)
v1.3.0  (Dec 28 2026)  surge_score.py keeps score: every surge, and what followed in seven days
v1.2.1  (Dec 28 2026)  the texts are looked at every 2 hours, not only after a read of the counts
v1.2.0  (Dec 28 2026)  alert_until: how long a new jump may show as the purple alert above the summary
v1.1.0  (Dec 28 2026)  shock_voice.py writes what happened; a headline says whether it is newer than the jump
v1.0.0  (Dec 27 2026)

WHY THIS EXISTS
  The trackers read events that somebody wrote a rule for. A replay of 35
  invented shocks through the real trackers lifted no country to L3 by itself.
  A longer list of events does not help: a list that caught most of those
  shocks caught 1 of 19 new ones. So this file does not ask WHAT happened. It
  asks whether the world is suddenly looking.

CHECK 1, THE PUBLIC (shown on the pages)
  One day of English Wikipedia readers at 2.5 times the usual or more. The
  usual is the median of the days 7 to 30 days earlier.
  Tested on ten real shocks (Beirut 2020, Suez 2021, Haiti 2021, Kazakhstan
  2022, Abe 2022, Turkey 2023, Libya 2023, Oct 7, South Korea 2024, Chile's
  blackout 2025): nine showed on the first day, Chile's blackout did not. The
  127 ordinary days before them gave no false flag.
  The flag stays seven days after the last jump and then fades by itself.

TWO FORMS ON THE PAGES (Dec 28 2026)
  The purple alert, above the summary: the jump is under 48 hours old, and two
  outlets report the event behind it (shock_voice.py: "explained"). The quiet
  line, below the summary: every other flag. The page decides from two fields,
  alert_until and prose. Reader counts are for whole days (UTC), so the 48 hours
  start when the day of the jump ends. They come from the counts themselves, so
  a new scan or a restart never starts them again. Only a new jump does: a day
  with twice the readers of every jump in the seven days before it.

CHECK 2, THE PRESS (measured, never shown)
  Three or more outlets on one new, grave story. It is faster, but in war
  zones it flags most days. Its daily count goes to its own record, so that
  it can be judged before anyone sees it.

WHAT A FLAG DOES
  It shows one line. It never raises, lowers or holds a level, and it never
  says that something bad happened: a sports final can cause a jump too.

COST
  $0. Check 1 uses the reader counts that wikipedia_attention.py already
  downloads. The headline and check 2 use what the trackers already saved.
  No new news search, no scan. The prose is the one AI call: shock_voice.py
  writes it only when the facts change, under its own daily caps. It looks
  every 2 hours (write_again), because news does not wait for the next read
  of the counts. That look reads saved data only.

ROUTES
  /api/shock-watch           the active flags, for the pages
  /api/shock-watch/trial     the silent press check, day by day
  /api/shock-watch/scorecard surges and what followed (surge_score.py), for the record
"""

import json
import re
import statistics
from datetime import datetime, timedelta, timezone

__version__ = '1.3.0'

JUMP_RATIO = 2.5
MIN_READERS = 1000        # below this a day's count means little
SHOW_DAYS = 7
ALERT_HOURS = 48          # a new jump may stand above the summary this long
NEW_JUMP = 2.0            # inside a running flag, a day this many times bigger is a new jump
USUAL_FROM, USUAL_TO = 31, 7      # the usual: 30 to 7 days before the day that is judged
LATEST_KEY = 'shock:watch'
TRIAL_KEY = 'shock:press:day:%s'
TRIAL_TTL = 45 * 86400

# the page file names that belong to each country, where they differ from its id
PAGES = {
    'usa': ['us'], 'united_kingdom': ['uk'], 'dprk': ['dprk', 'north_korea'], 'ivory_coast': ['cote_d_ivoire'],
    'syria': ['syria', 'syria_conflicts'], 'iran': ['iran', 'iran_protests'],
    'estonia': ['estonia', 'baltics'], 'latvia': ['latvia', 'baltics'], 'lithuania': ['lithuania', 'baltics'],
}
_RECORD_ID = {'usa': 'us', 'united_kingdom': 'uk', 'ivory_coast': 'cote_d_ivoire',
              'estonia': 'baltics', 'latvia': 'baltics', 'lithuania': 'baltics'}


# ── Check 1: the public ─────────────────────────────────────────────────
def judge(series, days):
    """The newest jump in the last SHOW_DAYS days, or None.

    series: daily readers, oldest first; days: 'YYYYMMDD' for each."""
    hit, jumps = None, {}                       # jumps: {place in the series: readers}
    n = len(series)
    for i in range(max(0, n - 2 * SHOW_DAYS), n):       # the week before counts too: it says which jump is new
        before = series[max(0, i - USUAL_FROM + 1):max(0, i - USUAL_TO + 1)]
        if len(before) < 14:
            continue
        usual = statistics.median(before)
        if usual <= 0 or series[i] < MIN_READERS or series[i] < JUMP_RATIO * usual:
            continue
        earlier = [v for k, v in jumps.items() if k >= i - SHOW_DAYS]
        jumps[i] = series[i]
        new = not earlier or series[i] >= NEW_JUMP * max(earlier)
        if i < n - SHOW_DAYS:
            continue
        ratio = series[i] / float(usual)
        day = '%s-%s-%s' % (days[i][:4], days[i][4:6], days[i][6:8])
        if hit is None:
            hit = {'first_day': day, 'ratio': 0.0}
        hit['last_day'] = day
        if new:
            hit['new_day'] = day
        if ratio > hit['ratio']:
            hit.update(ratio=round(ratio, 1), peak_day=day, readers=int(series[i]), usual=int(round(usual)))
    return hit


def jump_days(series, days):
    """Every day at JUMP_RATIO times the usual or more, as far back as the series can say: [{day, ratio, readers, usual}]."""
    out = []
    for i in range(len(series)):
        before = series[max(0, i - USUAL_FROM + 1):max(0, i - USUAL_TO + 1)]
        usual = statistics.median(before) if len(before) >= 14 else 0
        if usual > 0 and series[i] >= MIN_READERS and series[i] >= JUMP_RATIO * usual:
            out.append({'day': '%s-%s-%s' % (days[i][:4], days[i][4:6], days[i][6:8]), 'ratio': round(series[i] / float(usual), 1),
                        'readers': int(series[i]), 'usual': int(round(usual))})
    return out


def of_country(articles):
    """The biggest jump among a country's English articles. Only English was
    tested, so other languages do not raise a flag."""
    best = None
    for a in articles or []:
        j = a.get('shock')
        if j and str(a.get('project', '')).startswith('en.') and (best is None or j['ratio'] > best['ratio']):
            best = dict(j, article=a.get('title'))
    return best


# ── Words ───────────────────────────────────────────────────────────────
def _day_words(iso):
    d = datetime.strptime(iso, '%Y-%m-%d')
    return '%s %d' % (d.strftime('%B'), d.day)


def sentence(name, jump):
    # "Cuba" for the country's own article, otherwise the article is named
    what = name if jump['article'] == name else '"%s"' % jump['article']
    return ('Sudden attention: on %s, %s times as many people as usual read about %s on Wikipedia. '
            'It shows that the world is looking, not that something bad happened. It does not change the level.'
            % (_day_words(jump['peak_day']), ('%.1f' % jump['ratio']).rstrip('0').rstrip('.'), what))


def alert_until(jump):
    """The moment when this jump stops being new, or None (a jump that only goes on is not new)."""
    if not jump.get('new_day'):
        return None
    ends = datetime.strptime(jump['new_day'], '%Y-%m-%d').replace(tzinfo=timezone.utc) + timedelta(days=1)
    return (ends + timedelta(hours=ALERT_HOURS)).isoformat()


# ── Building the list ───────────────────────────────────────────────────
def _ids():
    from attention_layer import REGION_OF, label
    return REGION_OF, label


def _lines(ids):
    """{canonical id: that country's level and headline}, from what is saved."""
    try:
        import gpi_countries
        want = {c: _RECORD_ID.get(c, c) for c in ids}
        got = gpi_countries.build_countries(sorted(set(want.values())))
        return {c: got.get(r) or {} for c, r in want.items()}
    except Exception as e:
        print('[Shock Watch] headlines not read: %s' % str(e)[:120])
        return {}


def build(countries, through_day=None, lines=_lines, now=None):
    region_of, label = _ids()
    jumps = {c: r['shock'] for c, r in (countries or {}).items() if r.get('shock')}
    saved = lines(list(jumps)) if jumps else {}
    active = []
    for c, j in jumps.items():
        name, line = label(c), saved.get(c) or {}
        item = {'country': c, 'name': name, 'region': region_of.get(c), 'pages': PAGES.get(c, [c]),
                'level': line.get('level'), 'text': sentence(name, j)}
        item.update(j)
        item['alert_until'] = alert_until(j)
        h = line.get('headline')
        if h and h.get('title'):
            item['headline'] = {k: h[k] for k in ('title', 'outlet', 'link', 'date') if h.get(k)}
            # Dec 28 2026: news from after the jump must not read as its cause
            if str(h.get('date') or '')[:10] > j['last_day']:
                item['headline']['after_jump'] = True
        active.append(item)
    active.sort(key=lambda x: -x['ratio'])
    return {'version': __version__, 'active': active, 'watched': len(countries or {}), 'through_day': through_day,
            'generated_at': (now or datetime.now(timezone.utc)).isoformat(),
            'rule': ('A flag needs one day at %.1f times the usual readers. It fades %d days after the last jump. '
                     'It never changes a level.' % (JUMP_RATIO, SHOW_DAYS))}


# ── Check 2: the press, measured only ───────────────────────────────────
_GRAVE = re.compile(
    r"(?i)\b(?:kill\w*|dead|deadl\w*|dies|died|deaths?|assassinat\w*|shot|massacre\w*|hostages?|gunm[ae]n|bomb\w*|blasts?|"
    r"explo(?:sions?|des?|ded)|ablaze|destroy\w*|collaps\w*|bursts?|breach\w*|sinks|sank|crash\w*|swept|wipes? out|knocks? out|"
    r"goes dark|offline|fail(?:s|ed|ure)|blackout|without power|halt(?:s|ed)|stop(?:s|ped)|shut(?:s|down)?|closed?|closes|"
    r"blocked|grounded|freezes|defaults?|severed|lost|seiz\w+|captur\w+|falls|fallen|flees?|fled|quits?|ousted|detain\w*|"
    r"arrested|coup|mutiny|dissolved|resigns|storm|takes? (?:over|power)|taken|independence|breaks away|martial law|emergency|"
    r"curfew|lockdown|quarantin\w*|radiation|meltdown|virus|outbreak|infiltrat\w*|invad\w*|strikes?|attack\w*|missiles?|missing)\b")
_NOT_DONE = re.compile(
    r"(?i)\b(?:drills?|exercise|simulat\w+|anniversary|years? (?:on|ago|after|since)|commemorat\w+|film|movie|series|novel|"
    r"documentary|could|would|might|may|if|fears?|risk of|threat\w*|warn(?:s|ed)|plans? to|considers?|calls? for|urges?|vows?|"
    r"averted|foiled|thwart\w*|den(?:ies|ied)|rumou?rs?|hoax|how|why|what|analysis|opinion|review|history|"
    r"match|cup|league|goal|coach|striker|tournament|box office|album|concert|shares?|stocks?|profit|earnings)\b")
_STOP = set('that with from over into after says said this have been more than about amid their they were will news update live '
            'breaking killed dead dies people least world government president minister'.split())
OUTLETS, FRESH_HOURS = 3, 36


def _words(title, skip):
    return {w[:6] for w in re.findall(r'[a-z]{4,}', title.lower()) if w not in _STOP} - skip


def press(rows, skip, now):
    """rows: (title, outlet, when). The biggest new, grave story, or None."""
    fresh, older = [], {}
    for title, outlet, when in rows:
        if when is None or not outlet:
            continue
        w = _words(title, skip)
        if timedelta(days=-1) <= now - when <= timedelta(hours=FRESH_HOURS):
            if _GRAVE.search(title) and not _NOT_DONE.search(title):
                fresh.append((title, outlet.lower(), w))
        elif now - when <= timedelta(days=9):
            for x in w:
                older[x] = older.get(x, 0) + 1
    best = None
    for title, _, w in fresh:
        same = [f for f in fresh if len(f[2] & w) >= 2]
        outlets = {f[1] for f in same}
        if len(outlets) < OUTLETS:
            continue
        core = [x for x in w if sum(x in f[2] for f in same) >= OUTLETS]
        if core and all(older.get(x, 0) >= 2 for x in core):
            continue                        # last week's story
        if best is None or len(outlets) > best['outlets']:
            best = {'outlets': len(outlets), 'title': title[:160]}
    return best


def press_trial(now=None, read=None, jumped=(), also=None):
    """One silent look at every country's saved headlines. also(country, articles): a second reader of the same articles."""
    import gpi_countries as g
    now = now or datetime.now(timezone.utc)
    read = read or g._read_many
    keys = {}
    for c, info in g.COUNTRIES.items():
        if info['tracker']:
            keys['rhetoric:%s:latest' % c] = c
        elif info['card']:
            keys[g.CARD_KEYS[info['region']] % c] = c
    flagged, seen = {}, 0
    for key, obj in read(list(keys)):
        c = keys[key]
        seen += 1
        skip = {w[:6] for part in [c.replace('_', ' '), g._WORDS.get(c, '')] for w in re.findall(r'[a-z]{4,}', part)}
        rows, articles = [], g._articles(obj)
        if also:
            try:
                also(c, articles)
            except Exception as e:
                print('[Surge Score] %s: skipped (%s)' % (c, str(e)[:100]))
        for a in articles:
            if g.names_country(c, g._bare_title(a['title'])) and not g._not_a_report(c, a):
                title, outlet = g._title_outlet(a['node'])
                rows.append((title, outlet, a['when']))
        hit = press(rows, skip, now)
        if hit:
            level = (g.level_block(obj, None) or {}).get('level') if g.COUNTRIES[c]['tracker'] else None
            flagged[c] = dict(hit, level=level)
    return {'date': now.date().isoformat(), 'at': now.isoformat(timespec='seconds'), 'read': seen,
            'flagged': flagged, 'public_flags': sorted(jumped)}


# ── Running it ──────────────────────────────────────────────────────────
def write_again(rget, rset):
    """Between two reads: the same flags, with a new text where the saved news has changed. No count is read."""
    import shock_voice
    out = rget(LATEST_KEY)
    if not isinstance(out, dict) or not out.get('active'):
        return False
    at = out.get('generated_at')
    if not at or datetime.now(timezone.utc) - datetime.fromisoformat(at) > timedelta(hours=12):
        return False                                     # an old list must fade, not be saved again
    shock_voice.refresh(out, rget, rset)
    if (rget(LATEST_KEY) or {}).get('generated_at') != at:
        return False                                     # a new read came in between: its list is the right one
    rset(LATEST_KEY, out, 14 * 3600)
    return True


def refresh(wiki_payload, rget, rset):
    """Called by wikipedia_attention.py after each of its reads."""
    out = build(wiki_payload.get('countries'), wiki_payload.get('through_day'))
    try:
        import shock_voice
        rset(LATEST_KEY, shock_voice.attach(out, rget), 14 * 3600)      # the flags first, with the texts that are saved
        shock_voice.refresh(out, rget, rset)
    except Exception as e:
        print('[Shock Watch] prose skipped: %s' % str(e)[:150])
    rset(LATEST_KEY, out, 14 * 3600)
    print('[Shock Watch] %d flag(s) of %d watched: %s' % (len(out['active']), out['watched'],
          ', '.join('%s %.1fx' % (a['country'], a['ratio']) for a in out['active']) or 'none'))
    key = TRIAL_KEY % datetime.now(timezone.utc).date().isoformat()
    new_day, book, due, rec = rget(key) is None, None, False, None
    try:
        import surge_score
        book = surge_score.Book()
        due = book.day_is_due()
    except Exception as e:
        print('[Surge Score] not opened: %s' % str(e)[:150])
    if new_day or due:                      # once a day
        rec = press_trial(jumped=[a['country'] for a in out['active']], also=book.collect if due else None)
        if new_day and rec['read']:
            rset(key, rec, TRIAL_TTL)
            print('[Shock Watch] silent press check: %d of %d countries' % (len(rec['flagged']), rec['read']))
    if book:
        try:
            surge_score.run(wiki_payload.get('countries'), rget, flagged=(rec or {}).get('flagged'), book=book, closing=bool(due and rec and rec['read']))
        except Exception as e:
            print('[Surge Score] not updated: %s' % str(e)[:150])
    return out


def active_for(country, latest):
    """This country's flag from a stored list, or None."""
    return next((a for a in (latest or {}).get('active') or [] if a.get('country') == country), None)


def register_shock_routes(app, rget):
    from flask import jsonify

    @app.route('/api/shock-watch')
    def _shock_all():
        return jsonify(rget(LATEST_KEY) or {'version': __version__, 'active': [], 'available': False})

    @app.route('/api/shock-watch/trial')
    def _shock_trial():
        today = datetime.now(timezone.utc).date()
        days = [rget(TRIAL_KEY % (today - timedelta(days=i)).isoformat()) for i in range(21)]
        return jsonify({'version': __version__, 'days': [d for d in days if d],
                        'note': 'Measured only. Nothing on the site reads this list.'})

    try:
        import surge_score
        surge_score.register_score_routes(app)
    except Exception as e:
        print('[Surge Score] route not registered: %s' % str(e)[:120])
    print('[Shock Watch] routes registered: /api/shock-watch, /api/shock-watch/trial (v%s)' % __version__)
