"""Jan 1 2027: the US and Israel struck Iran. Does the Iran tracker say so, and only on good evidence?
Headlines of that night, quiet days, and old stories with a new date. Run: python tests/test_strikes_begun.py"""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import iran_strike_window_detector as D  # noqa: E402
import own_news as O  # noqa: E402
import us_iran_state as S  # noqa: E402

NOW = datetime(2027, 1, 2, 0, 30, tzinfo=timezone.utc)
fails = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  -> %s' % (got,)))
    if not ok:
        fails.append(name)


def story(title, url, hours=2, source='RSS', now=NOW):
    return {'title': title, 'url': url, 'source': source, 'published': (now - timedelta(hours=hours)).isoformat()}


def google(title, outlet, hours=2, now=NOW):
    return {'title': '%s - %s' % (title, outlet), 'url': 'https://news.google.com/rss/articles/%d' % abs(hash((title, outlet))),
            'source': 'Iran+US+war', 'published': (now - timedelta(hours=hours)).isoformat()}


class Store:
    def __init__(self):
        self.value = None

    def get(self, key):
        return True, self.value

    def put(self, key, value, ttl=None):
        self.value = value


def run(rows, now=NOW, st=None):
    st = st or Store()
    return S.state(rows, st.get, st.put, now)


AX = story('U.S. and Israel launch major strikes against Iran', 'https://www.axios.com/2027/01/01/us-strikes-iran-major-combat', source='Axios')
MEE = story('US and Israel launch major strikes on Iran', 'https://www.middleeasteye.net/news/explosions-heard-irans-mashhad')
MEE2 = dict(MEE, source='Middle East Eye')
JP = story('US, Israel launch joint airstrikes on Iran as explosions rock Tehran, Mashhad', 'https://www.jpost.com/middle-east/iran-news/article-920067')
VIA_GOOGLE = [google('U.S. and Israel launch major strikes against Iran', 'Axios'),
              google('US and Israel launch fresh strikes on Tehran, several other Iranian cities', 'Iran International'),
              google('Jan. 1: US and Israel launch fresh round of major airstrikes on Iran as explosions heard in several cities', 'The Times of Israel'),
              google('U.S. and Israel Resume Large-Scale Airstrikes Across Iran', 'Chosun')]

# 1. tonight
p = run(VIA_GOOGLE + [AX, MEE])
check('tonight: two own links among the Google copies start it', p['state'] == 'war', p)
check('Iran L5, the US L4', S.floor('iran', p, NOW).get('floor') == 5 and S.floor('us', p, NOW).get('floor') == 4)
check('the quote has the outlet\'s own link', 'google' not in p['newest']['url'], p['newest'])
check('two of the tracker\'s own "RSS" feeds are two outlets', run([JP, MEE])['state'] == 'war')

# 2. never from one outlet, and never from Google alone
check('Google alone moves nothing', run(VIA_GOOGLE)['state'] != 'war')
check('one own link and many Google copies move nothing', run(VIA_GOOGLE + [AX])['state'] != 'war')
check('one outlet under two names is one outlet', run(VIA_GOOGLE[:1] + [MEE, MEE2])['state'] != 'war')
check('one outlet with two stories is one outlet', run([AX, dict(AX, title='US and Israel bomb Tehran and other Iranian cities', url='https://www.axios.com/2027/01/01/b')])['state'] != 'war')

# 3. the February war told again
OLD = ['U.S. and Israel launch major strikes against Iran', 'US and Israel launch massive strikes across Iran', "Khamenei killed as US, Israel launch major strikes on Tehran and Isfahan"]
check('February stories that Google dates today move nothing', run([google(t, o) for t, o in zip(OLD, ('CNN', 'BBC', 'Reuters'))])['state'] != 'war')
check('February stories whose own link shows the old date move nothing',
      run([story(OLD[0], 'https://www.axios.com/2026/02/28/iran-strikes', source='Axios'), story(OLD[1], 'https://www.aljazeera.com/news/2026/2/28/us-israel-strikes', source='Al Jazeera')])['state'] != 'war')
LOOK_BACK = ['Israel Says It Carried Out 10,800 Strikes in Iran in 2026 War', 'The massive 2026 strikes on Iran: what the US and Israel hit', 'US and Israel struck hundreds of targets across Iran in 2026',
             'A year of war: when US and Israel launched major strikes on Iran', "Trump says Iran was weeks away from a nuclear weapon until B-2 bombers attacked in Operation Midnight Hammer"]
check('looking back is not a new strike', not [t for t in LOOK_BACK if S.classify(t)[0] == 'war'], [t for t in LOOK_BACK if S.classify(t)[0] == 'war'])

# 4. quiet days, with own links: the headlines of Dec 31 and Jan 1 before the strikes
QUIET = ['Iran fortifies Pickaxe Mountain against commando raid, US think tank says', 'Trump says no imminent strikes on Iran, warns Tehran is \u2018misbehaving\u2019', 'Trump: No imminent US strikes on Iran',
         'Trump says new Iran strikes are not imminent, accuses Tehran of \u2018misbehaving\u2019', 'Trump decides to renew airstrikes on Iran with Rubio, Miller backing move \u2013 report',
         'US strikes may not permanently destroy Iran\u2019s Pickaxe Mountain nuclear site \u2013 WP', 'Renewed strikes would not destroy Iran\u2019s nuclear or missile programs, US senator says',
         'Israel cannot strike Iran alone if US opts out, senior defense officials tell \'Post\'', 'UK pulls Tehran embassy staff as Trump weighs renewed strikes',
         'Iran war in 2027: Will the US blockade force a deal or spark new fighting?', 'Trump threatens to obliterate Iran\'s energy and economy if it attacks regional energy',
         'نيويورك تايمز: ترامب يدرس بجدية استئناف هجمات عسكرية واسعة على إيران']
bad = [(S.classify(t), t) for t in QUIET if S.classify(t)[0]]
check('%d headlines of the quiet days are no strike' % len(QUIET), not bad, bad)
p = run([story(t, 'https://site%d.example/a' % i, source='Outlet %d' % i) for i, t in enumerate(QUIET)])
check('a quiet day stays at "limited attacks", with the last good quote', p['state'] == 'strikes' and 'think tank' not in p['text'] and S.floor('iran', p, NOW) == {}, p)
saved = {'record': dict(S.FIRST, act={'when': '2026-12-31T12:00:00+00:00', 'by': 'us', 'outlets': 2, 'title': QUIET[0], 'outlet': 'clevelandjewishnews.com', 'url': 'https://www.clevelandjewishnews.com/x'}),
         'state': 'strikes', 'ts': (NOW - timedelta(hours=6)).isoformat()}
st = Store()
st.value = saved
p = run([], st=st)
check('the saved think tank quote goes', 'think tank' not in p['text'] and 'Kuwait' in p['text'], p['text'])

# 5. how it ends
st = Store()
p = run([AX, MEE], st=st)
check('the watch says it', S.begun(p, NOW)['text'].startswith('Strikes have begun.') and 'US and Israeli' in S.begun(p, NOW)['text'], S.begun(p, NOW))
for d in range(1, 17):
    now = NOW + timedelta(days=d)
    p = run([], now, st)
    if d == 2:
        check('two days later: the watch still says it', bool(S.begun(p, now)))
    if d == 4:
        check('four days later: the watch goes back to the signs, Iran still L5', not S.begun(p, now) and S.floor('iran', p, now).get('floor') == 5, p['state'])
    if d == 13:
        check('13 days later: Iran still L5', S.floor('iran', p, now).get('floor') == 5)
check('after 14 days with no such report the floor is gone', p['state'] != 'war' and S.floor('iran', p, now) == {} and S.floor('us', p, now) == {}, p)
st = Store()
run([AX, MEE], st=st)
later = NOW + timedelta(days=3)
p = run([story('US and Iran agree to ceasefire', 'https://www.axios.com/2027/01/04/x', source='Axios', now=later), story('US-Iran ceasefire takes effect', 'https://www.middleeasteye.net/news/y', now=later)], later, st)
check('a ceasefire on two outlets ends it at once', p['state'] == 'ceasefire' and S.floor('iran', p, later) == {} and not S.begun(p, later), p)
check('bad input is no strike', all(S.begun(v) == {} for v in (None, {}, 'x', {'state': 'war'}, {'state': 'war', 'newest': {'when': 'x', 'title': 'y'}})))

# 6. the strike watch box
box = {'now': {'severity': 'elevated', 'composite_score': 3.5, 'active_signal_count': 2, 'active_signals': ['shelters', 'buildup'], 'rationale': 'ELEVATED', 'reads_news': True}}
D._redis_get = lambda key: box['now']
D._redis_set = lambda key, value, ttl=None: box.update(now=value) or True
p = run([AX, MEE])
r = D.mark_begun(S.begun(p, NOW))
check('the box opens with it, is saved, and keeps the score', r['rationale'].startswith('Strikes have begun.') and r['label'] == 'Strikes have begun' and r['severity'] == 'critical' and r['composite_score'] == 3.5 and box['now'] is r, r)
box['now'] = None
check('it shows with no saved signs too', D.mark_begun(S.begun(p, NOW))['severity'] == 'critical')
check('nothing to say, nothing changed', D.mark_begun({}) is None and D.mark_begun(None) is None)

# 7. the feeds
FEED = b'''<rss><channel><item><title>US and Israel launch major strikes on Iran</title><link>https://a.example/1</link><pubDate>Fri, 01 Jan 2027 23:14:50 +0000</pubDate></item>
<item><title>Storm hits California</title><link>https://a.example/2</link><pubDate>Fri, 01 Jan 2027 23:14:50 +0000</pubDate></item>
<item><title>US bombs Tehran</title><link>https://a.example/3</link><pubDate>Sat, 28 Feb 2026 23:14:50 +0000</pubDate></item></channel></rss>'''
import direct_feeds as DF  # noqa: E402
DF._record = lambda *a, **k: None
got = O.stories(download=lambda url: (200, FEED), now=NOW)
check('only fresh stories about Iran, from each feed', len(got) == len(O.OUTLETS) and {g['title'] for g in got} == {'US and Israel launch major strikes on Iran'}, got[:2])


def broken(url):
    raise OSError('no answer')


check('dead feeds cost nothing', O.stories(download=broken, now=NOW) == [])

# 8. the stories that the live scans really read (v1.3.1). "own" and "google" as the scan logged them.
REAL = [r.rstrip('\n').split('\t') for r in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'strikes_jan1_headlines.tsv'), encoding='utf-8') if r.strip() and r[0] != '#']
HOST = {'Axios': 'www.axios.com', 'Middle East Eye': 'www.middleeasteye.net', 'Al Jazeera': 'www.aljazeera.com'}


def rows(kind, own=None):
    out = []
    for i, (k, how, outlet, title) in enumerate(REAL):
        if k == kind:
            is_own = how == 'own' if own is None else own
            out.append(story(title, 'https://%s/news/story-%d' % (HOST.get(outlet, outlet if '.' in outlet else 'site%d.example' % i), i), source='RSS' if '.' in outlet else outlet) if is_own else google(title, outlet))
    return out


tonight = rows('live')
war = [x for x in S.read(tonight, NOW)['war']]
mine = sorted({S._who(x['outlet']) for x in war if x['own']})
check('the live list: five outlets count with their own story', len(mine) == 5, mine)
print('     ', mine, '|', len(war), 'of', len(tonight), 'stories read as large')
p = run(tonight)
check('the live list: Iran L5, the US L4', p['state'] == 'war' and S.floor('iran', p, NOW).get('floor') == 5 and S.floor('us', p, NOW).get('floor') == 4, p)
check('the live list: L5 holds without Axios and without the story that quotes Axios', run([a for a in tonight if 'axios' not in (a['url'] + a['title']).lower()])['state'] == 'war')
check('the live list with Google links only moves nothing', run(rows('live', own=False))['state'] != 'war')
check('the live list with February links moves nothing', run([dict(a, url=a['url'].replace('/news/', '/2026/02/28/')) for a in tonight])['state'] != 'war')
quiet = rows('quiet')
check('Dec 31 and Jan 1 before the strikes, %d stories: no L5' % len(quiet), run(quiet)['state'] != 'war' and not S.floor('iran', run(quiet), NOW))
p = run(rows('quiet', own=True))
check('the same stories, even if every one were an own link of today: no L5', p['state'] != 'war' and not S.floor('iran', p, NOW), p)
bad = [r[3] for r in REAL if r[0] == 'no' and S.classify(r[3])[0] == 'war']
check('%d look-alikes (plans, drills, Iraq, the UN, look-backs) are no war' % len([r for r in REAL if r[0] == 'no']), not bad, bad)
bad = [r[3] for r in REAL if r[0] == 'yes' and S.classify(r[3])[0] != 'war']
check('joint strikes told as news of now are large', not bad, bad)

print('\n%d failed' % len(fails) if fails else '\nall passed')
sys.exit(1 if fails else 0)
