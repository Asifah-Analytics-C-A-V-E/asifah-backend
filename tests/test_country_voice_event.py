"""The top paragraph of a country page gets the event that sets the level (December 28, 2026).
On the day of a US strike it said "armed incidents" and "no decisive break is confirmed".
Run: python tests/test_country_voice_event.py. No network, no AI call."""
import contextlib
import io
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with contextlib.redirect_stdout(io.StringIO()):
    import country_voice as V
NOW = datetime(2027, 3, 1, 12, tzinfo=timezone.utc)
fails = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  -> %s' % (got,)))
    if not ok:
        fails.append(name)


def payload(level=4, say='Two or more outlets report a US strike on Cuba. In Cuba: one outlet reports injured people.', at=None, title='US strikes Havana'):
    p = {'country_display': 'Cuba', 'theatre_level': level, 'top_signals': [{'category': 'x', 'level': level, 'short_text': 'Fuel blockade'}], 'so_what': {'scenario': 's'}, 'scanned_at': NOW.isoformat()}
    if say:
        p['level_act'] = {'at': at or level, 'say': say, 'item': {'title': title, 'outlet': 'Reuters'}}
    return p


facts = lambda **k: V.pack('cuba', payload(**k), {'signals': {}, 'levels': [[NOW.isoformat(), k.get('level', 4)]]}, NOW)[0]
f = facts()
check('the facts carry the event, a report and the outlet', f['deciding_event']['what'].startswith('Two or more outlets report a US strike on Cuba.') and f['deciding_event']['report'] == 'US strikes Havana' and f['deciding_event']['outlet'] == 'Reuters', f['deciding_event'])
check('an event for another level is left out', facts(at=3)['deciding_event'] is None)
check('L2 and lower have no deciding event', facts(level=2)['deciding_event'] is None)
check('no event: none', facts(say='')['deciding_event'] is None)
for bad in ('x', {'at': 4}, {'at': 4, 'say': 'A.', 'item': 'x'}, {'at': 4, 'say': None}):
    p = dict(payload(), level_act=bad)
    check('odd shapes do not break it: %s' % str(bad)[:40], isinstance(V.pack('cuba', p, {}, NOW)[0], dict))
none = facts(say='')
old = dict(none)
old.pop('deciding_event')
check('a page with no event is not written again', V.fingerprint(none) == V.fingerprint(old))
check('a new event writes the page again', V.fingerprint(f) != V.fingerprint(none))
check('a new headline on the same event does not', V.fingerprint(facts(title='Havana port hit by US jets')) == V.fingerprint(f))
check('new details on the same event do not', V.fingerprint(facts(say='Two or more outlets report a US strike on Cuba. In Cuba: two outlets report injured people.')) == V.fingerprint(f))
check('a second strike does', V.fingerprint(facts(say='Two or more outlets report a second US strike on Cuba.')) != V.fingerprint(f))
check('the writer is told to name it', 'deciding_event' in V.SYSTEM_PROMPT and 'no decisive break' in V.SYSTEM_PROMPT)

store, calls = {}, []
V._gv._rget = lambda k: store.get(k)
V._gv._rset = lambda k, v, ttl=None: store.update({k: v})
V._gv.style_flags = lambda x: []
V._call = lambda facts: (calls.append(facts) or ({'headline': 'h'}, {'input_tokens': 1, 'output_tokens': 1, 'est_cost_usd': 0.001}))
V.COUNTRY_MIN_GAP = 0
os.environ['ANTHROPIC_API_KEY'] = 'test'
day = V._today()


def write(facts_, n, total=0):
    store[V.CALLS_KEY % ('cuba', day)], store[V.CALLS_KEY % ('all', day)] = {'n': n}, {'n': total}
    with contextlib.redirect_stdout(io.StringIO()):
        return V._write('cuba', facts_, True, 'organic')['status']


check('two writes used, no event: the cap holds', write(none, V.COUNTRY_DAILY_CAP) == 'daily_cap_reached')
check('two writes used, a new event: one more write', write(f, V.COUNTRY_DAILY_CAP) == 'written' and calls[-1]['deciding_event']['report'] == 'US strikes Havana')
check('the same event again: the cap holds', write(dict(f, level=5), V.COUNTRY_DAILY_CAP) == 'daily_cap_reached')
check('a third event the same day: the cap holds', write(facts(say='Another event.'), V.COUNTRY_DAILY_CAP + 1) == 'daily_cap_reached')
check('the total cap always holds', write(facts(say='Another event.'), 0, V.COUNTRY_TOTAL_CAP) == 'total_cap_reached')
print('\n%d failed' % len(fails) if fails else '\nall passed')
sys.exit(1 if fails else 0)
