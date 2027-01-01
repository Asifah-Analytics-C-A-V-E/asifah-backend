# Strikes and explosions in Lebanon by area and day (lebanon_strike_map.py): headlines, days, the card, a whole scan.
# Run: python3 -I tests/test_lebanon_strike_map.py
import json, os, sys
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
sys.dont_write_bytecode = True
import test_lebanon_l5_scan as T
import lebanon_strike_map as M
RT, check = T.RT, T.check

# ── One headline: areas (+ = several), kind, "echo" when it looks back. "-" = not read.  * = published
for line in open(os.path.join(HERE, 'lebanon_strike_map_headlines.txt'), encoding='utf-8'):
    if line.strip() and line[0] != '#':
        want, head = [x.strip() for x in line.rstrip('\n').split('|', 1)]
        r = M.read(head.lstrip('*'))
        got = '-' if not r else ' '.join(['+'.join(sorted({a for a, _ in r['at']})), r['kind']] + ['echo'] * r['echo'])
        check('%s: %s' % (want, head), got == want, (got, r))

NOW = datetime(2027, 1, 6, 12, tzinfo=timezone.utc)


def rep(head, outlet, day, hour=10, own=True, telegram=False):
    when = datetime(2027, 1, day, hour, tzinfo=timezone.utc)
    url = 'https://t.me/x/1' if telegram else 'https://%s.example/a' % outlet.replace(' ', '').lower() if own else 'https://news.google.com/rss/articles/x'
    return M.report(head, url, when, ('telegram @' if telegram else '') + outlet.lower(), outlet)


def show(*reports, now=NOW, blasts=None, card=None):
    return M.state(M.keep([], reports, now), blasts, now, card)


def days(s, area):
    return sorted(e['day'][5:] for e in s['events'] if e['area'] == area and not e['by_hand'])


none = show()
check('no new report: the entries by hand are there, and no more', len(none['events']) == len(M.BY_HAND) and all(e['sources'][0]['url'].startswith('https://') for e in none['events']))
check('... every one is in an area, with a label and who says so', all(e['area'] in M.ORDER and e['label'] in M.LABELS and e['what'] and e['who'] for e in none['events']))
check('... seven days: one north, one Beirut area', none['areas'][0]['days'] == {'7': 1, '30': 1} or none['areas'][0]['days']['30'] == 1, none['areas'])
later = M.state([], [], datetime(2027, 2, 20, tzinfo=timezone.utc))
check('a month with no report: the card says that this is no proof of quiet, and shows no day', not later['events'] and 'no proof of quiet' in later['text']['30']['detail'] and later['text']['30']['answer'].startswith('No new strike') and not later['by_hand'], later['text'])
check('... each area has no latest day', not any(a['latest'] for a in later['areas']))
check('a scan with no news at all says so', 'new events can be missing' in M.state([], [], NOW, None, False)['warning'] and not none['warning'])

s = show(rep('Israeli drone strike kills two in Khiam', 'Reuters', 3), rep('Israeli strike on Khiam kills two', 'AFP', 3, 12), rep('Lebanon mourns two killed in Israeli strike on Khiam', 'Naharnet', 4), rep('Two bodies recovered after Israeli strike on Khiam', 'LBCI', 5))
e = next(e for e in s['events'] if e['day'] == '2027-01-03')
check('one strike and its echoes: one day', days(s, 'south') == ['01-03'], days(s, 'south'))
check('... confirmed by two outlets, with the town and the toll', e['label'] == 'confirmed' and e['place'] == 'Khiam' and 'Two people were killed.' in e['what'], e)
check('... each source has its link', len(e['sources']) >= 2 and all(x['url'].startswith('https://') for x in e['sources']), e['sources'])
SHARAF = M.report('Report: Israel purposely killed Sharaf outside Beirut and Dahieh', 'https://naharnet.example/a', datetime(2026, 12, 30, 13, 27, tzinfo=timezone.utc), 'naharnet', 'Naharnet')
s = M.state(M.keep([], [SHARAF], NOW), None, NOW)
e = next(e for e in s['events'] if e['day'] == '2026-12-28')
check('a report on an Israeli strike is no source for the explosion of Dec 28', SHARAF and e['kind'] == 'explosion' and [x['source'] for x in e['sources']] == ['Al Jazeera', 'The National'], e['sources'])
s = show(rep('Israeli strike hits Beirut', 'Reuters', 3), rep('Israeli strikes kill 10 in Gaza, Beirut condemns', 'AFP', 3, 12))
e = next(e for e in s['events'] if e['day'] == '2027-01-03')
check('a strike on Gaza that Beirut condemns is no second source for a strike on Beirut', e['label'] == 'one source' and len(e['sources']) == 1, e)
s = show(rep('Israeli strike hits Khiam', 'Reuters', 3), rep('Israeli warplanes strike Tyre', 'AFP', 4), rep('Israeli artillery shells Naqoura', 'Naharnet', 5))
check('three towns on three days: three days in the south', days(s, 'south') == ['01-03', '01-04', '01-05'], days(s, 'south'))
check('... one outlet each: one source', {e['label'] for e in s['events'] if not e['by_hand']} == {'one source'})
check('... shells are told as shelling', next(e for e in s['events'] if e['day'] == '2027-01-05')['type'] == 'Shelling')
s = show(rep('Israeli strike hits Khiam', 'Reuters', 3), rep('Israeli strikes hit southern Lebanon', 'AFP', 3, 15), rep('Israel strikes south Lebanon', 'Al Jazeera', 4, 9))
check('a headline with no town the next morning: the same day, not a new one', days(s, 'south') == ['01-03'], days(s, 'south'))
s = show(rep('Israel strikes Hezbollah in Bekaa', 'Reuters', 3), rep('Israel strikes Hezbollah in Bekaa', 'AFP', 3, 11), rep('Israeli strike hits Baalbek', 'Blog', 5))
check('outside the south, one outlet two days later is no new day', days(s, 'bekaa') == ['01-03'], days(s, 'bekaa'))
s = show(rep('Israel strikes Hezbollah in Bekaa', 'Reuters', 3), rep('New Israeli strikes hit Baalbek', 'AFP', 5), rep('Israel strikes Baalbek again', 'Reuters', 5, 12))
check('... two outlets are', days(s, 'bekaa') == ['01-03', '01-05'], days(s, 'bekaa'))
s = show(rep('Israeli strike hits Tyre', 'x', 3, telegram=True), rep('Israeli strike hits Tyre now', 'y', 3, telegram=True))
check('Telegram alone: nothing', days(s, 'south') == [])
s = show(rep('Israeli strike hits Tyre', 'Reuters', 3, own=False))
check('one outlet with only Google\'s date: nothing', days(s, 'south') == [])
s = show(rep('Israeli strikes hit Khiam, state media says', 'AFP', 3), rep('Israeli strike hits Khiam: NNA', 'Anadolu', 3, 11))
e = next(e for e in s['events'] if not e['by_hand'])
check('two outlets that cite the same agency: one source, and the card says which', e['label'] == 'one source' and 'state news agency' in e['who'], e)
s = show(rep('Israeli strikes hit Beirut suburbs and Baalbek, 12 killed', 'Reuters', 4), rep('Israel bombs Dahiyeh and Baalbek', 'AFP', 4))
check('two areas in one headline: one day in each, and no toll for either', days(s, 'beirut') == days(s, 'bekaa') == ['01-04'] and not any('killed' in e['what'] for e in s['events'] if not e['by_hand']), s['events'][:2])
s = show(rep('Israeli strike hits truck in Akkar', 'Reuters', 5), rep('Israel says it struck truck with Hezbollah weapons in Akkar', 'Times of Israel', 5), rep('Lebanese army finds no weapons in truck hit by Israel in Akkar', 'LBCI', 5, 15))
e = next(e for e in s['events'] if e['day'] == '2027-01-05')
check('a second strike in the north: its own day, with what was hit and who says what', e['area'] == 'north' and e['what'].startswith('A truck') and 'Israel says that it hit weapons' in e['who'] and 'army says that it found no weapons' in e['who'], e)
check('... and the text above names the north', 'The north was hit on Jan 5' in s['text']['7']['detail'], s['text'])

s = show(rep('Israel strikes Khiam and Tyre', 'Reuters', 1, 18), rep('Israeli raids on Khiam', 'AFP', 1, 19))
check('a report on a day that is listed by hand adds to it, and makes no second entry', sum(e['day'] == '2027-01-01' for e in s['events']) == 1 and len([e for e in s['events'] if e['day'] == '2027-01-01'][0]['sources']) == 3, [e for e in s['events'] if e['day'] == '2027-01-01'])

# ── Explosions come from the explosions card
SITE = {'on': True, 'events': [{'kind': 'site', 'area': "Beirut's southern suburbs", 'short': "Explosion in Beirut's southern suburbs: the cause is not confirmed", 'answer': 'Nobody has proved what exploded.', 'detail': 'Hizballah says that a fire caused it.',
                                'first_report': '2027-01-04T10:00:00+00:00', 'first_seen': '2027-01-04T01:00:00+00:00', 'claims': [{'claim': 'not_strike'}], 'reports': [{'source': 'Reuters', 'url': 'https://reuters.example/b', 'title': 't', 'published': '2027-01-04T02:00:00+00:00'}]}]}
b = M.blasts(SITE, [], NOW)
s = show(rep('Three Israeli strikes on Dahiyeh', 'Al Mamlaka', 4, 2), blasts=b, card=SITE)
e = next(e for e in s['events'] if e['day'] == '2027-01-04')
check('a blast that is not explained: "cause not proved", and the card below has more', e['label'] == 'cause not proved' and e.get('more') and e['kind'] == 'explosion', e)
check('... a first report that calls it a strike does not count, when a side denies it', sum(e['day'] == '2027-01-04' for e in s['events']) == 1, s['events'][:3])
check('... the explosion stays a month after the explosions card is gone', any(e['day'] == '2027-01-04' for e in M.state([], M.blasts({'on': False}, b, NOW + timedelta(days=20)), NOW + timedelta(days=20))['events']))
OLD = {'on': True, 'events': [dict(SITE['events'][0], first_report='2026-12-28T10:00:00+00:00', first_seen='2026-12-27T22:20:00+00:00')]}
s = show(blasts=M.blasts(OLD, [], NOW), card=OLD)
check('the blasts of Dec 28 are told once, with a way to the full card', [e.get('more') for e in s['events'] if e['kind'] == 'explosion'] == [True], [e for e in s['events'] if e['kind'] == 'explosion'])
check('a building that the state may not enter is no explosion', not M.blasts({'on': True, 'events': [dict(SITE['events'][0], short='The state was kept from a site in Beirut')]}, [], NOW))

# ── The store stays small
many = [rep('Israeli strike hits Khiam, report %d' % n, 'Outlet %d' % n, 3, n % 20) for n in range(300)]
check('300 reports of one day: %d stay' % M.MOST_A_DAY, len(M.keep([], many, NOW)) == M.MOST_A_DAY)
check('a report is gone after 31 days', not M.keep([], many, NOW + timedelta(days=40)))

# ── In a whole scan
import contextlib, io
R1 = T.scan(T.STRIKES)
store_before = {k: v for k, v in T.store.items()}
card = R1['strike_map']
check('the scan gives the card', card['on'] and card['level_effect'] == 'none' and card['events'])
json.dumps(card)
keep_state = M.state
M.state = lambda *a, **k: 1 / 0
R2 = T.scan(T.STRIKES)
M.state = keep_state
check('the reader fails: the scan goes on without the card', R2['strike_map'].get('on') is False and R2['theatre_level'] == R1['theatre_level'])
check('... level, score, actors, level line and signals are the same with and without it',
      all(json.dumps(R1.get(k), sort_keys=True, default=str) == json.dumps(R2.get(k), sort_keys=True, default=str) for k in ('theatre_level', 'rhetoric_score', 'level_explainer', 'level_act', 'level_evidence', 'top_signals', 'who_acted', 'weapons_watch', 'north_strike', 'beirut_reports')))
print('%d failed' % T.fails)
sys.exit(1 if T.fails else 0)
