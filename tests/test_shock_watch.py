"""Run: python tests/test_shock_watch.py   (no network, no Redis)

Real daily readers of ten countries around ten shocks (Wikimedia pageviews,
people only, read Dec 27 2026), plus made-up edge cases."""
import os, sys
from datetime import date, datetime, timedelta, timezone
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_TOKEN'):
    os.environ.pop(k, None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import shock_watch as S
import wikipedia_attention as W
import attention_layer as A

fails = []


def check(name, got, want=True):
    ok = got == want
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -- got %r, want %r' % (got, want)))
    fails.extend([] if ok else [name])


def days(n, last=date(2026, 12, 26)):
    return [(last - timedelta(days=n - 1 - i)).strftime('%Y%m%d') for i in range(n)]


REAL = {      # ordinary days before, then the first three days
    'Beirut 2020': ([5825, 6422, 6108, 5934, 5882, 6006, 6354, 6639, 6746, 6228, 5689, 5874, 6195, 5933, 6560, 7499, 6823, 6526,
                     6185, 5999, 6153, 6333, 6763, 7631, 6994, 6136, 6613, 5559, 5544, 5838, 7282], [273233, 685244, 335949]),
    'South Korea 2024': ([8370, 7875, 7906, 7459, 7976, 8212, 8492, 8516, 8191, 7691, 7135, 7905, 8522], [122440, 89784, 32160]),
    'Oct 7 2023': ([12169, 11763, 11703, 11446, 10886, 10840, 11808, 11023, 11492, 10786, 11034, 10721], [418707, 712528, 824992]),
    'Haiti 2021': ([4302, 4436, 4622, 4595, 4369, 4354, 4348, 4716, 5166, 5438, 4664, 4583], [204243, 142095, 88864]),
    'Turkey 2023': ([19766, 18397, 17612, 17039, 18789, 18392, 17489, 16900, 16464, 16272, 15219, 16203], [154721, 170579, 106342]),
    'Chile 2025': ([4463, 4800, 4594, 5073, 4634, 4348, 4634, 4602, 4258, 4009, 4022, 4568], [5043, 6782, 4773]),
    'Libya 2023': ([6519, 5336, 4739, 4524, 4184, 4165, 4065, 4993, 4771, 4263, 3907, 4388, 5244], [11583, 55995, 72291]),
    'Suez 2021': ([3697, 3653, 3437, 3665, 4666, 4156, 3917, 3949, 3617, 3338, 3430, 3871, 3686], [10370, 245649, 326573]),
    'Kazakhstan 2022': ([6269, 6295, 6297, 6079, 5942, 6079, 6741, 6781, 6556, 7112, 7582, 6045, 5897, 6538, 6513, 11176],
                        [120179, 209695, 191867]),
    'Abe 2022': ([19091, 20580, 19609, 19488, 18157, 17305, 17280, 17780, 18900, 18826, 18662, 17829], [101880, 43433, 29406]),
}


def long_run(before):
    """The sample repeated until it fills the 40 days that a live read holds."""
    out = list(before)
    while len(out) < 40:
        out = list(before) + out
    return out[-40:]


first = {}
quiet = 0
for name, (before, event) in REAL.items():
    run = long_run(before)
    quiet += S.judge(run, days(40)) is not None
    first[name] = S.judge(run + event[:1], days(41)) is not None
check('nine of ten real shocks show on the first day', sum(first.values()), 9)
check('the one that is missed is the Chile blackout', [n for n, v in first.items() if not v], ['Chile 2025'])
check('no flag in the ordinary weeks before them', quiet, 0)
b = S.judge(long_run(REAL['Beirut 2020'][0]) + REAL['Beirut 2020'][1][:1], days(41))
check('Beirut: about 44 times the usual on day one', 42 <= b['ratio'] <= 46)

flat = [2000] * 34
check('a jump shows for seven days', S.judge(flat + [9000] + [2000] * 6, days(41))['peak_day'], '2026-12-20')
check('and is gone on the eighth', S.judge(flat[1:] + [9000] + [2000] * 7, days(41)), None)
check('a double jump is not enough', S.judge([2000] * 40 + [4900], days(41)), None)
check('too few readers say nothing', S.judge([100] * 40 + [900], days(41)), None)
check('a missing day is not a jump', S.judge([2000] * 39 + [0, 2000], days(41)), None)
check('a hole in the history says nothing', S.judge([0] * 40 + [5000], days(41)), None)
two = S.judge([2000] * 36 + [8000, 2000, 2000, 6000, 2000], days(41))
check('two jumps: the bigger one is told, both days are kept', (two['ratio'], two['first_day'], two['last_day']),
      (4.0, '2026-12-22', '2026-12-25'))
# ── how long a jump is new (the purple alert) ──
hours = lambda j: (datetime.fromisoformat(S.alert_until(j)) - datetime(2026, 12, 27, tzinfo=timezone.utc)).total_seconds() / 3600 if S.alert_until(j) else None
one = S.judge([2000] * 40 + [9000], days(41))
check('a jump yesterday: new for 48 hours after that day ends', (one['new_day'], hours(one)), ('2026-12-26', 48))
check('the next scans do not start the 48 hours again', [S.judge([2000] * (40 - k) + [9000] + [2000 + 10 * k] * k, days(41))['new_day'] for k in range(3)],
      ['2026-12-26', '2026-12-25', '2026-12-24'])
check('high readers for days are one jump', S.judge([2000] * 37 + [9000, 9500, 11000, 9000], days(41))['new_day'], '2026-12-23')
check('twice the readers of the days before: a new event', S.judge([2000] * 37 + [6000, 5500, 5200, 16000], days(41))['new_day'], '2026-12-26')
long_one = S.judge([2000] * 31 + [9000] * 10, days(41))
check('a jump older than the seven days that still goes on is not new', (long_one.get('new_day'), S.alert_until(long_one)), (None, None))
gap = S.judge([2000] * 32 + [9000] + [2000] * 5 + [9000, 2000, 2000], days(41))
check('the same number again after some quiet days: not new', gap.get('new_day'), None)
check('only English articles raise a flag', S.of_country([{'project': 'fa.wikipedia', 'title': 'x', 'shock': two}]), None)
check('no articles', S.of_country([]), None)

# ── every country with a page is watched ──
import gpi_countries as G
missing = sorted(c for c in G.COUNTRIES if c not in ('hezbollah', 'houthis', 'baltics') and A.canon(c) not in W.WATCHLIST)
check('every country with a page is watched', missing, [])
check('every watched country has a region', sorted(c for c in W.WATCHLIST if c not in A.REGION_OF), [])

# ── the list, its words, and the other flags ──
jump = dict(S.judge([4300] * 40 + [16340], days(41)), article='Cuba')
line = {'cuba': {'level': 3, 'headline': {'title': 'US warship seen near Cuba', 'outlet': 'La Patilla', 'role': 'driver',
                                         'link': 'https://example.org/a', 'date': '2026-12-25'}}}
out = S.build({'cuba': {'shock': jump}, 'peru': {'shock': None}}, '2026-12-26', lines=lambda ids: line)
a = out['active'][0]
check('one flag, two watched', (len(out['active']), out['watched']), (1, 2))
check('the text', a['text'], 'Sudden attention: on December 26, 3.8 times as many people as usual read about Cuba on Wikipedia. '
      'It shows that the world is looking, not that something bad happened. It does not change the level.')
check('the headline comes along, without its role', sorted(a['headline']), ['date', 'link', 'outlet', 'title'])
check('the page gets the end of the 48 hours', a['alert_until'], '2026-12-29T00:00:00+00:00')
check('level and region', (a['level'], a['region'], a['pages']), (3, 'wha', ['cuba']))
check('no headline, no error', 'headline' in S.build({'cuba': {'shock': jump}}, lines=lambda ids: {})['active'][0], False)
check('another article is named in quotes', 'read about "Suez Canal" on' in S.sentence('Egypt', dict(jump, article='Suez Canal')))
src = {'markets': None, 'commentary': None, 'wiki': None, 'shock': out}
check('the flag joins the regional and global voices', [f['kind'] for f in A.country('cuba', src)['flags']], ['shock_watch'])
check('and only for its own country', A.country('peru', src)['flags'], [])
check('no list yet: no flag, no error', A.country('cuba', dict(src, shock=None))['flags'], [])

# ── the silent press check ──
now = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)
h = lambda n: now - timedelta(hours=n)
story = [('Blast destroys port in capital, dozens dead', 'Reuters', h(3)), ('Port blast flattens capital district', 'AP News', h(4)),
         ('Capital port blast leaves hundreds missing', 'BBC News', h(5))]
check('three outlets on one new grave story', S.press(story, set(), now)['outlets'], 3)
check('two outlets are not enough', S.press(story[:2], set(), now), None)
check('the same outlet three times is one', S.press([(t, 'Reuters', w) for t, _, w in story], set(), now), None)
check('an old story is not new', S.press([(t, o, h(80)) for t, o, _ in story], set(), now), None)
check('a story that ran all last week is not new', S.press(story + [(t, o, h(90)) for t, o, _ in story], set(), now), None)
check('a drill is not a blast', S.press([(t + ' in drill', o, w) for t, o, w in story], set(), now), None)
check('no dates, no story', S.press([(t, o, None) for t, o, _ in story], set(), now), None)
pay = {'rhetoric:chile:latest': {'theatre_level_platform': 1, 'top_articles': [
    {'title': 'Chile: ' + t, 'url': 'https://example.org/%d' % i, 'source': o, 'published': w.isoformat()}
    for i, (t, o, w) in enumerate(story)]}}
rec = S.press_trial(now=now, read=lambda keys: [(k, pay[k]) for k in keys if k in pay], jumped=['cuba'])
check('the trial reads what the trackers saved', (rec['read'], list(rec['flagged']), rec['public_flags']), (1, ['chile'], ['cuba']))

# ── one read end to end ──
store = {}
W._rset = lambda k, v, ttl: store.__setitem__(k, v)
W._rget = lambda k: store.get(k)
W.time.sleep = lambda s: None
W.WATCHLIST = {'cuba': [('en.wikipedia', 'Cuba')], 'peru': [('en.wikipedia', 'Peru')]}
S._lines = lambda ids: line
S.build.__defaults__ = (None, S._lines, None)
S.press_trial = lambda now=None, read=None, jumped=(), also=None: {'read': 1, 'flagged': {}, 'public_flags': list(jumped)}


def fake(project, title, start, end):
    first_day = datetime.strptime(start[:8], '%Y%m%d')
    return {(first_day + timedelta(days=i)).strftime('%Y%m%d'): (16340 if title == 'Cuba' and i == 40 else 4300) for i in range(41)}, None


W._fetch = fake
W.scan()
check('a scan stores the flags', [x['country'] for x in store['shock:watch']['active']], ['cuba'])
check('and the usual reader record as before', store['wiki:latest']['countries']['peru']['state'], 'normal')
check('the press check is stored once a day', sum(k.startswith('shock:press') for k in store), 1)

# ── a new text between two reads ──
import shock_voice
seen = []


def voice(out, rget, rset):
    seen.append([x['country'] for x in out['active']])
    out['active'][0]['prose'] = {'said': 'new text'}
    return out


old_voice, shock_voice.refresh = shock_voice.refresh, voice
check('the look between two reads saves the new text', (S.write_again(W._rget, W._rset), seen, store['shock:watch']['active'][0]['prose']['said']), (True, [['cuba']], 'new text'))
listed = store['shock:watch']
store['shock:watch'] = dict(listed, generated_at=(datetime.now(timezone.utc) - timedelta(hours=13)).isoformat())
check('an old list is not kept alive', S.write_again(W._rget, W._rset), False)
store['shock:watch'] = {'active': [], 'generated_at': listed['generated_at']}
check('no flag, no look', (S.write_again(W._rget, W._rset), len(seen)), (False, 1))
store['shock:watch'] = dict(listed)


def slow(out, rget, rset):
    store['shock:watch'] = {'active': [], 'generated_at': 'newer'}
    return out


shock_voice.refresh = slow
check('a newer read is not overwritten', (S.write_again(W._rget, W._rset), store['shock:watch']['generated_at']), (False, 'newer'))
shock_voice.refresh = old_voice

print('\n%d failed' % len(fails))
sys.exit(1 if fails else 0)
