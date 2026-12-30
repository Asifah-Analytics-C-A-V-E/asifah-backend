"""Run: python tests/test_surge_score.py   (no network, no Redis)

Real headlines and reader counts of December 2026, plus made-up edge cases."""
import json, os, sys
from datetime import date, datetime, timedelta, timezone
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_TOKEN'):
    os.environ.pop(k, None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import gpi_countries as g
import shock_watch as S
import surge_score as Z

fails = []


def check(name, got, want=True):
    ok = got == want
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -- got %r, want %r' % (got, want)))
    fails.extend([] if ok else [name])


NOW = datetime(2026, 12, 28, 19, tzinfo=timezone.utc)


def art(*rows):
    """(month-day hour, outlet, title) -> articles as gpi_countries._articles gives them"""
    out = []
    for when, outlet, title in rows:
        node = {'title': title, 'outlet': outlet, 'published': '2026-%s:00:00+00:00' % when.replace(' ', 'T'), 'url': 'https://example.org/' + str(len(title))}
        out.append({'node': node, 'title': title, 'link': node['url'], 'when': datetime.fromisoformat(node['published'])})
    return out


def short(events):
    return [(e['day'], e['kind'], e['outlets']) for e in events]


# ── one headline ────────────────────────────────────────────────────────
KINDS = [
    ('cuba', 'U.S. Strikes Havana to Destroy Drones: What the Released Photos Show', 'attack'),
    ('cuba', 'Estados Unidos ataca objetivos militares en Cuba', 'attack'),
    ('cuba', 'As the US threatens Cuba, what are the possible scenarios?', None),
    ('cuba', 'CARICOM alerta sobre una posible intervención militar de EE.UU. en Cuba y ofrece mediar', None),
    ('lebanon', "Israel says struck Hezbollah 'chief of staff' south of Beirut", 'attack'),
    ('lebanon', "Israeli army says did not conduct 'any strikes overnight' in Beirut", None),
    ('lebanon', 'Lebanon: Hezbollah claims chemical reaction, not Israeli strike, led to factory fire in Beirut', None),
    ('lebanon', 'Beirut airport suspends Sunday morning flights as Hezbollah supporters blockade roads', 'closure'),
    ('lebanon', 'Berri convinced Hezbollah to reopen airport road prior to army intervention', None),
    ('lebanon', 'Iran says no talks with US unless sanctions lifted, naval blockade ended', None),
    ('israel', 'Photos: Israel protests leave 31 officers hurt, 100 arrested as Eisenkot convenes cabinet', 'protest'),
    ('drc', 'At least 115 people killed in DR Congo after days of flooding in Kinshasa', 'disaster'),
    ('drc', 'Ebola deaths top 7,000 in DR Congo as violence hinders response', None),
    ('drc', 'DR Congo declares new Ebola outbreak in Kasai', 'disaster'),
    ('drc', 'Two people killed in DR Congo floods', None),
    ('niger', 'Russia helps foil Niger coup', None),
    ('niger', 'Soldiers seize power in Niger, dissolve parliament', 'coup'),
    ('niger', 'Military coup in Niger: president detained', 'coup'),
    ('mali', 'Mali marks five years since the coup', None),
    ('bolivia', "Bolivia's president resigns after weeks of protests", 'leader'),
    ('peru', 'Presidente de Perú renuncia tras protestas', 'leader'),
    ('peru', 'Opposition calls for Peru president to resign', None),
    ('iran', "Iran's supreme leader dies, state media say", 'leader'),
    ('kenya', 'Thousands protest in Nairobi, Kenya, as police clash with crowds', 'protest'),
    ('kenya', 'Kenya teachers protest over pay', None),
    ('pakistan', 'Pakistan closes border with Afghanistan', 'closure'),
    ('kuwait', 'Kuwait oil exports halted as Hormuz strait closed', 'closure'),
    ('poland', 'Poland could close border with Belarus', None),
    ('turkey', 'Earthquake in Turkey: dozens dead', 'disaster'),
    ('mexico', 'Sheinbaum descarta que EU intervenga militarmente en México tras ataque a Cuba', None),
    ('colombia', 'Un ataque con drones explosivos golpea un batallón del Ejército en Tibú durante combates con el ELN', 'attack'),
    ('nigeria', 'Boko Haram kills 56 Chad soldiers near Niger border, army says', None),
    ('nigeria', 'Gunmen kill 10 in fresh Benue attack', 'attack'),
    ('afghanistan', 'Afghan forces carry out strikes in Pakistan, ministry says', None),
    ('pakistan', 'Afghan forces carry out strikes in Pakistan, ministry says', 'attack'),
    ('turkey', 'Bosphorus Strait reopens after damaged BARRA cargo ship completes transit', None),
    ('bolivia', 'Bolivia’s Arce Calls Self-Coup Allegations “Lies” After Failed Coup Attempt', None),
    ('us', 'Khanna calls for Democrats to impeach Trump after Cuba strikes', None),
    ('chile', 'Chile beat Peru as strikes from Vidal hit the net in cup match', None),
    ('us', 'US hits Chile with tariffs', None),
    ('chile', 'US hits Chile with tariffs', None),
]
for c, t, want in KINDS:
    k = Z.kind_of(t, c)
    check('%s: %s' % (c, t[:60]), k and k[0], want)

# ── two outlets, one event ──────────────────────────────────────────────
CUBA = art(('12-26 12', 'Al Jazeera', 'As the US threatens Cuba, what are the possible scenarios?'),
           ('12-28 08', 'El Nuevo Herald', 'Irán condena el ataque estadounidense contra Cuba, según el Ministerio de Exteriores'),
           ('12-28 08', 'Marti Noticias', 'Estados Unidos ataca objetivos militares en Cuba'),
           ('12-28 09', 'DroneXL', 'U.S. Strikes Havana to Destroy Drones: What the Released Photos Show'))
check('Cuba: the strike of Dec 28 is one event', short(Z.find_events(CUBA, 'cuba', NOW)), [('2026-12-28', 'attack', 3)])
check('its headline is a report of the strike, not a reaction', Z.find_events(CUBA, 'cuba', NOW)[0]['title'], 'Estados Unidos ataca objetivos militares en Cuba')
check('one outlet is no event', Z.find_events(CUBA[:1] + CUBA[2:3], 'cuba', NOW), [])
check('the same outlet twice is no event', Z.find_events(art(('12-28 08', 'DW', 'Military coup in Niger'), ('12-28 09', 'dw.com', 'Niger: soldiers seize power')), 'niger', NOW), [])
check('state media do not confirm', Z.find_events(art(('12-28 08', 'DW', 'US strikes Havana'), ('12-28 09', 'TASS', 'US strikes Havana, Cuba')), 'cuba', NOW), [])
check('Telegram does not confirm', Z.find_events(art(('12-28 08', 'DW', 'US strikes Havana'), ('12-28 09', 'Telegram @x', 'US strikes Havana, Cuba')), 'cuba', NOW), [])
LEB = art(('12-26 20', 'Naharnet', "Israel says struck Hezbollah 'chief of staff' south of Beirut"),
          ('12-26 21', "L'Orient Today", 'Israel strikes south of Beirut: What’s at stake in this escalation'),
          ('12-27 05', 'i24NEWS', 'Hezbollah Confirms Chief Of Staff Killed In Israeli Strike South Of Beirut'),
          ('12-28 00', 'Hindustan Times', "Fresh Israeli strikes reported in Beirut day after Hezbollah commander's killing"),
          ('12-28 01', 'Naharnet', "Israeli army says did not conduct 'any strikes overnight' in Beirut"))
check('Lebanon: the strike of Dec 26, and no strike on Dec 28', short(Z.find_events(LEB, 'lebanon', NOW)), [('2026-12-26', 'attack', 3)])
KW = art(('12-24 18', 'Shafaq News', 'Kuwait’s air defenses respond to new drone attacks'), ('12-24 20', 'The Jerusalem Post', 'Five killed in Iraq attack, drones target Kuwait'),
         ('12-25 17', 'Anadolu', 'Kuwait condemns drone attacks from Iraq, urges Baghdad to act'), ('12-26 17', 'Kuwait Times', 'GCC condemns drone attacks on Kuwait'),
         ('12-27 11', 'Sharjah24', 'GCC condemns drone attacks on Kuwait launched from Iraq'), ('12-27 12', 'Gulf Today', 'GCC chief condemns drone attacks on Kuwait'))
check('Kuwait: three days of condemnations are no new attack', [e[0] for e in short(Z.find_events(KW, 'kuwait', NOW))], ['2026-12-24'])
check('an old report is left out', Z.find_events(art(('12-10 08', 'DW', 'US strikes Havana'), ('12-10 09', 'BBC', 'US strikes Havana, Cuba')), 'cuba', NOW), [])


# ── jump days ───────────────────────────────────────────────────────────
def series(tail, usual=4300, n=41):
    return [usual + (i % 5) * 30 for i in range(n - len(tail))] + list(tail)


def day_list(n=41, last=date(2026, 12, 27)):
    return [(last - timedelta(days=n - 1 - i)).strftime('%Y%m%d') for i in range(n)]


cuba_series = series([8262, 8858, 8976, 8631, 8845, 8420, 7797, 8106, 27846, 44259])
jumps = S.jump_days(cuba_series, day_list())
check('Cuba jumps on Dec 26 and 27', [(j['day'], j['ratio'] > 5) for j in jumps], [('2026-12-26', True), ('2026-12-27', True)])
check('the last jump day is the flag\'s last day', jumps[-1]['day'], S.judge(cuba_series, day_list())['last_day'])
check('a quiet country has none', S.jump_days(series([]), day_list()), [])
en = lambda jumps, title='Cuba': {'project': 'en.wikipedia', 'title': title, 'jumps': jumps}
J = lambda d, r=3.0: {'day': d, 'ratio': r, 'readers': int(r * 1000), 'usual': 1000}
one = Z.surges_of([en(jumps)])
check('one surge, first day Dec 26, peak Dec 27', [(s['first_day'], s['peak_day'], s['last_day']) for s in one], [('2026-12-26', '2026-12-27', '2026-12-27')])
check('two jumps a week apart are one surge', len(Z.surges_of([en([J('2026-12-01'), J('2026-12-08')])])), 1)
check('eight days apart are two', len(Z.surges_of([en([J('2026-12-01'), J('2026-12-09')])])), 2)
check('only English counts', Z.surges_of([{'project': 'es.wikipedia', 'title': 'Cuba', 'jumps': [J('2026-12-01')]}]), [])
two = Z.surges_of([en([J('2026-12-01', 3)], 'Lebanon'), en([J('2026-12-02', 5)], 'Hezbollah')])[0]
check('two articles of one country are one surge', (two['article'], two['peak_article'], two['times'], two['first_times']), ('Lebanon', 'Hezbollah', 5, 3))

# ── what the news told, and what followed ───────────────────────────────
rows = [{'title': 'Rusia pide a Estados Unidos poner fin a las amenazas contra Cuba', 'outlet': 'Yahoo', 'date': '2026-12-24T16:00:00+00:00'},
        {'title': 'China exige a EEUU detener las amenazas militares contra Cuba', 'outlet': 'Periodico Cubano', 'date': '2026-12-25T20:00:00+00:00'}]
strike = {'day': '2026-12-28', 'kind': 'attack', 'title': 'US strikes Havana', 'outlet': 'DW', 'outlets': 3}
check('Cuba: a threat was in the news before', Z.told(rows, [strike], '2026-12-26'), 'threat')
check('an act on the day itself', Z.told(rows, [dict(strike, day='2026-12-26')], '2026-12-26'), 'act')
check('nothing in the saved news', Z.told([{'title': 'Cuba opens a new museum', 'outlet': 'DW', 'date': '2026-12-26T10:00:00+00:00'}], [], '2026-12-26'), 'nothing')
check('no saved news is not "nothing"', Z.told([], [], '2026-12-26'), 'not saved')
s = {'first_day': '2026-12-26'}
f = Z.followed(s, [strike], '2026-12-28')
check('Cuba: the strike came two days after', (f['result'], f['event']['days_after'], f['finished']), ('event', 2, False))
check('an event on the same day is kept apart', (Z.followed(s, [dict(strike, day='2026-12-26')], '2026-12-28')['result'], Z.followed(s, [dict(strike, day='2026-12-26')], '2026-12-28')['same_day']),
      ('still open', ['attack']))
check('day eight is too late', Z.followed(s, [dict(strike, day='2027-01-03')], '2027-01-05')['result'], 'nothing followed')
check('day seven still counts', Z.followed(s, [dict(strike, day='2027-01-02')], '2027-01-05')['result'], 'event')
check('a rise from a new rule does not count', Z.followed(s, [{'day': '2026-12-28', 'kind': 'level', 'from': 2, 'to': 4, 'counted': False}], '2027-01-05')['result'], 'nothing followed')


# ── the monthly record ──────────────────────────────────────────────────
class Redis:
    def __init__(self):
        self.d, self.down, self.sets = {}, False, []

    def __call__(self, c, timeout=0):
        if self.down:
            return False, None
        if c[0] == 'GET':
            return True, self.d.get(c[1])
        if c[0] == 'SET':
            self.sets.append(c)
            self.d[c[1]] = c[2]
            return True, 'OK'
        raise AssertionError(c)


def record(day, recovered=False, **levels):
    return dict({'date': day, 'captured_at': day + 'T12:00:00+00:00', 'countries': {c: {'level': v, 'score': v * 20, 'at': day + 'T11:00:00+00:00'} for c, v in levels.items()}},
                **({'recovered': True} if recovered else {}))


real_compare = g.compare
CAUSE = {'v': 'news'}
g.compare = lambda a, b: {'moves': [{'country': c, 'level': {'from': a['countries'][c]['level'], 'to': b['countries'][c]['level'], 'cause': CAUSE['v']}}
                                   for c in b['countries'] if c in a['countries'] and a['countries'][c]['level'] != b['countries'][c]['level']]}
redis, wiki = Redis(), {'cuba': {'articles': [en(jumps)]}, 'gaza': {'articles': [en([J('2026-12-27')], 'Gaza Strip')]}}
saved = {'rhetoric:cuba:latest': {'articles': [a['node'] for a in CUBA]},
         'shock:reports:cuba': {'rows': [dict(r, link='') for r in rows]}}
DAYS = {d['date']: d for d in [record('2026-12-23', True, cuba=2, yemen=3), record('2026-12-24', cuba=2, yemen=5), record('2026-12-26', cuba=2, yemen=3),
                               record('2026-12-27', cuba=2, yemen=3), record('2026-12-28', cuba=4, yemen=4)]}


def go(now=NOW, closing=True, flagged=None, articles=CUBA):
    b = Z.Book(now, redis)
    due = b.day_is_due()
    if closing and due:
        for c in g.COUNTRIES:
            b.collect(c, articles if c == 'cuba' else [])
    return Z.run(wiki, saved.get, flagged=flagged, book=b, read_day=lambda ds: {d: DAYS[d] for d in ds if d in DAYS}, closing=closing and due), due


CAUSE['v'] = 'unclear'
_, due = go(flagged={'oman': {'title': 'Tanker breaks in two', 'outlets': 3, 'level': 1}, 'cuba': {'title': 'x', 'outlets': 5}})
rec = json.loads(redis.d[Z.MONTH_KEY % '2026-12'])
cu = rec['surges']['cuba:2026-12-26']
check('the first pass is due', due)
check('Cuba is saved with threat before, strike two days after', (cu['told_before'], cu['followed']['event']['days_after'], cu['level']), ('threat', 2, 2))
check('it was seen in time, so it is not backfilled', 'backfilled' in cu, False)
check('how many times the usual is saved', cu['times'] > 9 and cu['first_times'] > 5)
check('Gaza is kept but not scored', (rec['surges']['gaza:2026-12-27']['scored'], 'followed' in rec['surges']['gaza:2026-12-27']), (False, False))
check('the unexpected is kept for Oman, not for Cuba', [c for c, es in rec['events'].items() if any(e['kind'] == 'other' for e in es)], ['oman'])
lv = {c: [(e['day'], e['counted']) for e in es if e['kind'] == 'level'] for c, es in rec['events'].items()}
check('an unclear rise counts with a strike behind it, and not without', (lv['cuba'], lv['yemen']), ([('2026-12-28', True)], [('2026-12-28', False)]))
check('no expiry', all('EX' not in c for c in redis.sets))
check('the day says who was read', (rec['days']['2026-12-28']['read'], rec['days']['2026-12-28']['missing']), (len(g.COUNTRIES), []))
n = len(redis.sets)
_, due = go()
check('a second read on the same day writes nothing', (due, len(redis.sets)), (False, n))
wiki['cuba']['articles'][0]['jumps'] = jumps[1:] + [J('2026-12-28', 12.0)]
LATER = art(('12-28 09', 'DroneXL', 'U.S. Strikes Havana to Destroy Drones: What the Released Photos Show'), ('12-29 08', 'BBC', 'US strikes Havana: Cuba counts the damage'))
go(now=NOW + timedelta(days=1), articles=LATER)
rec = json.loads(redis.d[Z.MONTH_KEY % '2026-12'])
check('a later jump joins the same surge', (sorted(k for k in rec['surges'] if k.startswith('cuba')), rec['surges']['cuba:2026-12-26']['times'], rec['surges']['cuba:2026-12-26']['last_day']),
      (['cuba:2026-12-26'], 12.0, '2026-12-28'))
check('the strike is not counted twice', [e['day'] for e in rec['events']['cuba'] if e['kind'] == 'attack'], ['2026-12-28'])
redis.down = True
n = len(redis.sets)
b = Z.Book(NOW + timedelta(days=2), redis)
check('nothing is written when the record cannot be read', (b.ok, b.day_is_due(), b.save(), len(redis.sets)), (False, False, False, n))
redis.down = False
wiki['cuba']['articles'][0]['jumps'] = []
go(now=datetime(2027, 1, 4, 5, tzinfo=timezone.utc), articles=[])
rec = json.loads(redis.d[Z.MONTH_KEY % '2026-12'])
check('after the new year the December surge is finished', rec['surges']['cuba:2026-12-26']['followed']['finished'])
check('January has its own record', sorted(json.loads(redis.d[Z.MONTH_KEY % '2027-01'])['days']), ['2027-01-04'])
g.compare = real_compare

# ── the whole way, as the server runs it ────────────────────────────────
import shock_voice
store = {}


def fake(c, timeout=0):
    if c[0] == 'MGET':
        return True, [store.get(k) for k in c[1:]]
    if c[0] == 'GET':
        return True, store.get(c[1])
    store[c[1]] = c[2]
    return True, 'OK'


today = datetime.now(timezone.utc)
ago = lambda d, h=0: (today - timedelta(days=d, hours=h)).isoformat()
store['rhetoric:cuba:latest'] = json.dumps({'theatre_level': 4, 'articles': [
    {'title': 'U.S. Strikes Havana to Destroy Drones', 'outlet': 'DW', 'url': 'https://example.org/1', 'published': ago(0, 2).split('.')[0] + '+00:00'},
    {'title': 'Estados Unidos ataca objetivos militares en Cuba', 'outlet': 'BBC Mundo', 'url': 'https://example.org/2', 'published': ago(0, 1).split('.')[0] + '+00:00'}]})
rget = lambda k: json.loads(store[k]) if store.get(k) else None
rset = lambda k, v, ttl=0: store.__setitem__(k, json.dumps(v, default=str))
last = (today - timedelta(days=1)).date()
raw = series([27846, 44259])
arts = [{'project': 'en.wikipedia', 'title': 'Cuba', 'state': 'spike', 'ratio': 5, 'series': raw[-30:], 'shock': S.judge(raw, day_list(last=last)), 'jumps': S.jump_days(raw, day_list(last=last))}]
kept = g._cmd, shock_voice.refresh, shock_voice.attach
g._cmd, shock_voice.refresh, shock_voice.attach = fake, lambda *a, **k: None, lambda out, rget: out
S.refresh({'countries': {'cuba': {'articles': arts, 'shock': S.of_country(arts)}}, 'through_day': last.isoformat()}, rget, rset)
first = (last - timedelta(days=1)).isoformat()
got = {}
for k in [k for k in store if k.startswith('shock:score:month:')]:
    got.update(json.loads(store[k])['surges'])
check('the server run saves the surge', list(got), ['cuba:' + first])
check('and the silent press check still runs', any(k.startswith('shock:press:day:') for k in store))
check('and the flags too', len(rget('shock:watch')['active']), 1)
n = {k: v for k, v in store.items() if k.startswith('shock:score')}
S.refresh({'countries': {'cuba': {'articles': arts, 'shock': S.of_country(arts)}}, 'through_day': last.isoformat()}, rget, rset)
check('a second run on the day changes nothing', {k: v for k, v in store.items() if k.startswith('shock:score')} == n)
g._cmd, shock_voice.refresh, shock_voice.attach = kept


# ── the score ───────────────────────────────────────────────────────────
def day(i):
    return (date(2026, 12, 1) + timedelta(days=i)).isoformat()


def ev(i, kind='attack', **k):
    return dict({'day': day(i), 'kind': kind, 'title': 't', 'outlet': 'o', 'outlets': 2}, **k)


def sg(c, i, told='nothing', times=3.0, events=()):
    x = {'country': c, 'record': c, 'scored': True, 'first_day': day(i), 'last_day': day(i), 'times': times, 'told_before': told}
    x['followed'] = Z.followed(x, list(events), day(80))
    return x


war = [ev(i) for i in range(0, 80, 3)]                                   # an attack every third day
calm = [ev(42), ev(42, 'level', **{'from': 2, 'to': 4, 'counted': True}), ev(70, 'level', **{'from': 2, 'to': 4, 'counted': True})]
month = {'events': {'mali': war, 'cuba': calm}, 'days': {day(i): {'read': 79, 'missing': []} for i in range(75)},
         'surges': {'a': sg('mali', 20, events=war), 'b': sg('cuba', 40, events=calm, times=9.0), 'c': sg('cuba', 10, events=calm), 'd': sg('mali', 50, told='act', events=war)}}
t = Z.totals([month], day(80))
check('too early to say', (t['ready'], t['say'].startswith('Too early: 3 of 30')), (False, True))
check('a surge after an act in the news is left out', (t['finished'], t['news_already_told_an_act'], t['no_act_before']['surges']), (4, 1, 3))
only = lambda *k: Z.totals([dict(month, surges={x: month['surges'][x] for x in k})], day(80))['no_act_before']
check('in a war an event follows every week, so the base rate is 100', (only('a')['event_followed_pct'], only('a')['base_rate_pct']), (100, 100))
check('in a calm country it is near zero', (only('b')['event_followed_pct'], only('b')['base_rate_pct'] <= 10), (100, True))
check('a miss is listed', (t['rises_to_L4_or_L5']['surge before']['count'], [x['day'] for x in t['rises_to_L4_or_L5']['no surge']['list']]), (1, [day(70)]))
check('bigger surges are counted apart', (t['by_size']['8 times or more']['surges'], t['by_size']['2.5 to 4 times']['surges']), (1, 2))
late = Z.totals([dict(month, days={day(i): {'missing': []} for i in range(30, 75)})], day(80))
check('surges from before the first pass are listed and not scored', (late['finished'], late['not_enough_saved_news'], late['no_act_before']['surges']), (4, 2, 1))
check('no saved news before the surge: not scored', Z.totals([dict(month, surges={'b': sg('cuba', 40, told='not saved', events=calm)})], day(80))['no_act_before']['surges'], 0)
quiet = Z.totals([dict(month, days={day(i): {'missing': ['cuba', 'mali']} for i in range(75)})], day(80))
check('days on which a country was not read are no ordinary days', quiet['no_act_before']['base_rate_pct'], None)
check('an empty record gives no score', Z.totals([], day(80))['no_act_before']['event_followed_pct'], None)

print('\n%s' % ('%d FAILED: %s' % (len(fails), fails) if fails else 'all passed'))
sys.exit(1 if fails else 0)
