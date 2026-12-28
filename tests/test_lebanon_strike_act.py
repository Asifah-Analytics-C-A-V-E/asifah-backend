"""Run: python3 -I tests/test_lebanon_strike_act.py   (no network, no Redis)

The Israeli strike behind Lebanon's L4 is saved as an event (lebanon_strike_act.py). Real headlines of
Dec 26 to 28 2026 unless marked."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import lebanon_strike_act as K  # noqa: E402

bad = 0


def ok(name, cond, got=''):
    global bad
    if not cond:
        bad += 1
        print('FAIL', name, got)


HEADS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lebanon_strike_act_headlines.txt'), encoding='utf-8').read().splitlines()
for line in HEADS:
    if line and not line.startswith('#'):
        want, title = line.split('\t', 1)
        got = K.rank_killed(title) or '-'
        ok('reads: ' + title, got == want, '%s, not %s' % (got, want))

NOW = datetime(2026, 12, 28, 18, 57, tzinfo=timezone.utc)


def art(title, outlet, hours=10):
    return {'title': title, 'source': outlet, 'url': 'https://%s/x' % outlet, 'published': (NOW - timedelta(hours=hours)).isoformat()}


class Store(dict):
    def put(self, k, v, ttl=None):
        self[k] = v


WEEK = [art('Israeli air strike near Beirut kills Hezbollah military chief', 'morningstaronline.co.uk', 1),
        art("Hezbollah Confirms Its Military Chief Was Killed in Israeli Strike Near Beirut", 'thedefensepost.com', 30),
        art('Lebanon: Hezbollah claims chemical reaction, not Israeli strike, led to factory fire in Beirut', 'news.webindia123.com', 6)]
db = Store()
ev = K.killing(WEEK, db.get, db.put, now=NOW)
ok('two newsrooms make the event', ev and ev['id'] == 'chief', ev)
ok('one sentence', K.killing_line(ev) == 'An Israeli strike near Beirut killed Hizballah\u2019s military chief.', K.killing_line(ev))
ok('one newsroom is not enough', K.killing(WEEK[1:], Store().get, Store().put, now=NOW) is None)
ok('two social posts are not enough', K.killing([dict(a, url='https://t.me/x/1', source='Telegram @x%d' % i) for i, a in enumerate(WEEK[:2])], Store().get, Store().put, now=NOW) is None)
ok('it stays for the week', K.killing([], db.get, db.put, now=NOW + timedelta(days=6)) is not None)
ok('and then leaves', K.killing([], db.get, db.put, now=NOW + timedelta(days=9)) is None)

# The tracker's own reason line and the regional summary
import rhetoric_tracker as R  # noqa: E402
import level_reasons  # noqa: E402
import act_watch  # noqa: E402
import voice_levels  # noqa: E402

DENIAL = 'Lebanon: Hezbollah claims chemical reaction, not Israeli strike, led to factory fire in Beirut'
item = lambda t, o, p: {'title': t, 'url': 'https://%s/x' % o, 'pub': p, 'kind': 'israeli_strike', 'places': ['beirut'], 'outlet_name': o}
merged = {'v:rockets': {'4': {'a': item('Israeli air strike near Beirut kills Hezbollah military chief', 'morningstaronline.co.uk', '2026-12-28T17:45:00'),
                              'b': item('Israel strikes south of Beirut: What\u2019s at stake in this escalation', "L'Orient Today", '2026-12-26T21:50:00')}}}
why = R.lebanon_reason(4, merged)
ok('the week in one sentence', why['act'] == 'Israel struck targets in Beirut this week.', why.get('act'))
res = {}
told = K.save(res, 4, ev, why['act'], K.newsroom(why['act_items']))
ok('saved', res['level_act']['say'] == 'An Israeli strike near Beirut killed Hizballah\u2019s military chief. Israel struck targets in Beirut this week.', res)
for lv in (0, 2, 3, 5):
    r2 = {}
    ok('nothing at L%d' % lv, K.save(r2, lv, ev, why['act'], None) == '' and not r2)
r3 = {}
K.save(r3, 4, None, why['act'], K.newsroom(why['act_items']))
ok('strikes without a killing are an event too', r3['level_act']['say'] == why['act'] and 'morningstar' in r3['level_act']['item']['url'], r3)
r4 = {}
K.save(r4, 4, ev, why['act'], None, 'A car bomb wounded a minister.', {'title': 'Minister wounded', 'url': 'https://a.b/c', 'source': 'A'})
ok('an attack on an official is told first', r4['level_act']['say'].startswith('A car bomb wounded a minister. An Israeli strike') and r4['level_act']['item']['title'] == 'Minister wounded')
ok('a denial is never the source', K.newsroom([item(DENIAL, 'news.webindia123.com', 'x')]) is None)

raw = dict(res, rockets_level=4, theatre_level=4, actors={'hezbollah_military': {'escalation_level': 4, 'top_articles': [
    {'title': DENIAL, 'url': 'https://news.webindia123.com/x', 'source': 'GDELT (eng)', 'published': NOW.isoformat(), 'escalation_level': 4},
    {'title': 'Israeli air strike near Beirut kills Hezbollah military chief', 'url': 'https://morningstaronline.co.uk/x', 'source': 'GDELT (eng)', 'published': (NOW - timedelta(hours=9)).isoformat(), 'escalation_level': 4}]}})
before = level_reasons.build('lebanon', {k: v for k, v in raw.items() if k != 'level_act'}, 4, now=NOW)
ok('without the event: a subject, and never the denial', 'chemical' not in before['headline'], before['headline'])
after = act_watch.on_reason(before, raw, 4)
ok('with it: the event', voice_levels.happened('lebanon', after)['acts'][0] == 'An Israeli strike near Beirut killed Hizballah\u2019s military chief.', after)
ok('no subject line left', not voice_levels.happened('lebanon', after)['topic'])
only = {'rockets_level': 4, 'actors': {'x': {'escalation_level': 4, 'top_articles': raw['actors']['hezbollah_military']['top_articles'][:1]}}}
ok('a denial alone gives no source', level_reasons.build('lebanon', only, 4, now=NOW)['headline'] == '')
real = 'Israel denies strike on Beirut after factory fire, kills three in south Lebanon'
only['actors']['x']['top_articles'] = [{'title': real, 'url': 'https://a.b/x', 'source': 'A', 'published': NOW.isoformat(), 'escalation_level': 4}]
ok('a denial with a real strike in it stays', level_reasons.build('lebanon', only, 4, now=NOW)['headline'] == real)

print('lebanon_strike_act: %s' % ('ALL PASS' if not bad else '%d FAILED' % bad))
sys.exit(1 if bad else 0)
