# The L5 rule inside a whole Lebanon scan, with saved data in memory and no network.
# Run: python3 -I tests/test_lebanon_l5_scan.py
import contextlib, io, os, sys, types
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True


def no_network(*a, **k):
    raise OSError('no network in this test')


for name in ('requests', 'flask', 'feedparser'):
    sys.modules[name] = x = types.ModuleType(name)
    x.get = x.post = x.request = x.parse = no_network
    x.jsonify = x.Flask = None
    x.Session = x.exceptions = types.SimpleNamespace(RequestException=OSError, Timeout=OSError)
with contextlib.redirect_stdout(io.StringIO()):
    import level_gate
    import rhetoric_tracker as RT

store, fails, NOW = {}, 0, datetime.now(timezone.utc)
RT._redis_get = level_gate._redis_get = lambda k, *a, **kw: store.get(k)
RT._redis_set = level_gate._redis_set = lambda k, v, *a, **kw: store.__setitem__(k, v) or True


def check(name, ok, note=''):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -> %s' % (note,)))


def art(title, source, hours=2, desc=''):
    return {'title': title, 'description': desc or title, 'content': desc or title, 'source': source,
            # seven digits: eight can look like a date (20220413), and the story then counts as old
            'url': 'https://%s.example/%d' % (source.lower().replace(' ', ''), abs(hash(title)) % 10 ** 7),
            'publishedAt': (NOW - timedelta(hours=hours)).isoformat()}


STRIKES = [art("Israel says launched new strikes on Hezbollah's 'weapons site' in east Bekaa", 'Naharnet', 70),
           art('Israel launches new strikes on Hezbollah amid Lebanon protests', 'Al Arabiya', 70)]
ROADS = [art('Beirut airport road blocked by Hezbollah protesters as airline cancels flight', 'The National', 5),
         art('Hezbollah supporters block Beirut airport as anti-govt protests resume', 'Naharnet', 5),
         art('Hezbollah supporters keep up Beirut airport roads blockade in fresh protests', 'France 24', 4),
         art('MEA: 36 Flights Canceled', 'MTV Lebanon', 1)]
CLOSED = [art('Beirut airport suspends all flights as Hezbollah blockade continues', 'Reuters', 1),
          art('إغلاق مطار بيروت بالكامل', 'An-Nahar (AR)', 1)]


AIRPORT_FEED = []
QLAYAAT = [art('Qlayaat airport closed as storm hits north Lebanon', 'AP', 1), art('إقفال مطار القليعات بسبب العاصفة', 'LBCI', 1)]


def scan(articles, keep=False):
    if not keep:
        store.clear()
    RT.fetch_lebanon_articles = lambda days=3: [dict(a) for a in articles]
    RT._fetch_rss = lambda url, name, n=20: [dict(a) for a in AIRPORT_FEED] if name == 'Beirut airport news' else []
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        r = RT.run_rhetoric_scan()
    for word in ('level gate skipped', 'Interpreter error', 'interpreter error'):
        if word in log.getvalue():
            print([l for l in log.getvalue().splitlines() if word in l][:2])
    return r


if __name__ == '__main__':
    r = scan(STRIKES + ROADS)
    check("today's headlines: L4 from the Israeli strikes, the rule is off",
          r['theatre_level'] == 4 and not r['l5_rule']['on'] and 'Israel struck' in r['level_explainer']['sentence'], r['level_explainer'])
    r = scan(ROADS)
    check('blocked roads alone never reach L5', r['theatre_level'] <= 4 and not r['l5_rule']['on'], r['theatre_level'])
    r = scan(STRIKES + ROADS + CLOSED[:1])
    check('one outlet says all flights stopped: still L4, and the page says that it waits for a second',
          r['theatre_level'] == 4 and not r['l5_rule']['on'], r['theatre_level'])
    r = scan(STRIKES + ROADS + CLOSED)
    says = r['level_explainer']['sentence']
    check('Beirut stopped, Qlayaat works: L4, and the level line names the cause and what L5 needs',
          r['theatre_level'] == 4 and 'Israel struck' in says and 'Beirut airport has stopped all flights, because of protests' in says and 'only when Qlayaat airport' in says, says)
    r = scan(CLOSED)
    says = r['level_explainer']['sentence']
    check('nothing else going on: Beirut stopped is L4 by itself, and the line does not say it twice',
          r['theatre_level'] == 4 and says.count('Beirut airport has stopped all flights') == 1, says)
    r = scan(STRIKES + QLAYAAT)
    check('Qlayaat out, Beirut works: L4 from the strikes alone, and the page names it',
          r['theatre_level'] == 4 and not r['l5_rule']['level'] and r['interpretation']['so_what']['key_indicators'][0].startswith('QLAYAAT AIRPORT -- '), r['l5_rule'])
    r = scan(QLAYAAT)       # Dec 28 2026: Lebanon rests at L3 while the war goes on (war_floor.py)
    check('... and with nothing else going on it raises nothing: Lebanon stays at the L3 where it rests',
          r['theatre_level'] == 3 and r['war_floor']['news_level'] < 3 and r['level_gate']['floor_applied'], (r['theatre_level'], r['war_floor']))
    r = scan(STRIKES + CLOSED + QLAYAAT[:1])
    check('Beirut stopped, one outlet says that Qlayaat is out: L4, waits for a second',
          r['theatre_level'] == 4 and 'second outlet is needed' in r['interpretation']['so_what']['key_indicators'][0], r['l5_rule'])
    r = scan(STRIKES + ROADS + QLAYAAT)
    check('Beirut only blocked by road, Qlayaat out: L5', r['theatre_level'] == 5 and r['l5_rule']['beirut'] == 'blocked', r['l5_rule'])
    r = scan(STRIKES + ROADS + CLOSED + QLAYAAT)
    says = r['level_explainer']['sentence']
    check('both airports out: L5 on every level field', {r[k] for k in ('theatre_level', 'theatre_escalation_level')} == {5} and r['level_gate']['level'] == 5, r['level_gate'])
    check('... and the level line says why, who and what brings it down',
          'Both airports in Lebanon are out. Beirut airport has stopped all flights, because' in says and 'cannot operate, because of bad weather' in says and 'Reuters' in says and 'either airport works again' in says, says)
    check('... and the score is not touched', r['rhetoric_score'] == scan(STRIKES + ROADS)['rhetoric_score'])
    check('nothing else going on: the shared level rule still lets L5 through', scan(CLOSED + QLAYAAT)['theatre_level'] == 5)
    scan(STRIKES + CLOSED + QLAYAAT)
    r = scan(STRIKES, keep=True)
    check('the next scan misses the reports: L5 holds, because the week is kept', r['theatre_level'] == 5, r['theatre_level'])
    r = scan(STRIKES + [art('Flights resume at Beirut airport', 'Naharnet', 0), art('Beirut airport reopens', 'Al Jazeera', 0)], keep=True)
    check('two outlets say flights resumed: back to L4', r['theatre_level'] == 4 and not r['l5_rule']['on'], r['l5_rule'])
    scan(STRIKES + CLOSED + QLAYAAT)
    r = scan(STRIKES + [art('Qlayaat airport reopens after storm', 'Naharnet', 0), art('استئناف الرحلات في مطار القليعات', 'MTV', 0)], keep=True)
    check('two outlets say that Qlayaat works again, Beirut still out: back to L4', r['theatre_level'] == 4 and r['l5_rule']['qlayaat'] == 'open', r['l5_rule'])
    r = scan(STRIKES + [art('Beirut airport to suspend all flights tomorrow morning', 'Reuters', 1),
                                art('Beirut airport suspends flights for six hours due to road closures', 'WAM', 1), art('Beirut airport closes: 36 flights cancelled', 'Naharnet', 1)])
    check('announced for tomorrow: still L4, and the page says when it starts',
          r['theatre_level'] == 4 and 'will stop all flights' in r['interpretation']['so_what']['key_indicators'][0], (r['theatre_level'], r['l5_rule']))
    base = scan(STRIKES)
    AIRPORT_FEED.extend(ROADS)
    r = scan(STRIKES)
    check('the airport search changes no level, score or actor count by itself',
          all(r[k] == base[k] for k in ('theatre_level', 'rhetoric_score', 'total_articles', 'internal_fracture_level') if k in base)
          and {k: v['statement_count'] for k, v in r['actors'].items()} == {k: v['statement_count'] for k, v in base['actors'].items()})
    check('... and blocked roads are named on the page as what they are',
          r['interpretation']['so_what']['key_indicators'][0].startswith('BEIRUT AIRPORT -- Protesters who back Hizballah block the roads'), r['l5_rule'])
    AIRPORT_FEED.extend(CLOSED)
    r = scan(STRIKES)
    check('a closure that only the airport search finds: L4, with its cause',
          r['theatre_level'] == 4 and 'because of protests' in r['level_explainer']['sentence'], (r['theatre_level'], r['l5_rule']))
    AIRPORT_FEED.clear()
    r = scan([art('Beirut airport suspends all flights as storm hits', 'Reuters', 1), art('Storm shuts Beirut airport', 'Naharnet', 1)])
    check('a storm: not L5, and the level line names the storm',
          r['theatre_level'] < 5 and 'bad weather' in r['level_explainer']['sentence'], (r['theatre_level'], r['level_explainer']['sentence']))
    r = scan([art('Hezbollah gunmen clash with Lebanese army in Beirut', 'Reuters', 1), art('Lebanese army exchanges fire with Hezbollah fighters', 'AFP', 1)])
    check('armed Hizballah members fight the army: L5', r['theatre_level'] == 5 and 'fighting the Lebanese army' in r['level_explainer']['sentence'], r['level_explainer'])
    print('%d failed' % fails)
    sys.exit(1 if fails else 0)
