"""The top text of a country page (country_voice.py 2.0, December 28, 2026): the event comes first, an old fact is never
told as new, each amount keeps its subject, and one write a day waits for big news.
Run: python tests/test_country_voice_event.py. No network, no AI call."""
import contextlib
import copy
import io
import os
import re
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
with contextlib.redirect_stdout(io.StringIO()):
    import country_payloads_dec28 as P
    import country_voice as V
    import voice_budget as B
NOW = datetime(2026, 12, 28, 15, 30, tzinfo=timezone.utc)
fails = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  -> %s' % (got,)))
    if not ok:
        fails.append(name)


BLUFS = {'wha': {'honduras': P.REASONS['honduras']}, 'africa': {'mali': P.REASONS['mali']}}
V._vl._rget = lambda k: {'theatre_summary': {c: {'level': r['level'], 'level_reason': r} for c, r in BLUFS.get(k.split(':')[1], {}).items()}}
LEVELS = {'cuba': (3, 4), 'honduras': (2, 3), 'mali': (2, 4)}


def facts(name, payload=None, was=True):
    c = name.split('_')[0]
    a, b = LEVELS[c]
    mem = {'levels': ([[(NOW - timedelta(days=9)).isoformat(), a]] if was else []) + [[(NOW - timedelta(hours=8)).isoformat(), b]], 'states': {}}
    return V.pack(c, payload or getattr(P, name.upper()), mem, NOW)[0]


print('The fact sheet: news on one side, standing facts on the other')
f, t, h, m = (facts(n) for n in ('cuba', 'cuba_ties', 'honduras', 'mali'))
news = lambda x: ' '.join(y for k in ('what_happened', 'since_then', 'about_the_event', 'also_confirmed', 'changed_this_week') for y in x[k])
check('the strike is what happened, with its report', f['what_happened'][0] == 'Two or more outlets report a US strike on Cuba.' and f['reports'][0]['outlet'] == 'wchstv.com', f['what_happened'])
check('the blockade of January is a standing fact, and not news', 'January 2026' in ' '.join(f['background']) and 'blockade' not in news(f) and 'oil' not in news(f))
check('the break in ties is news once the tracker saves it', 'Cuba broke off diplomatic ties with the US.' in t['since_then'])
check('our own readings stand apart from the reports', len(t['judgment']) == 4 and not any('judge' in x for x in t['judgment']) and 'direct channel' not in news(t), t['judgment'])
check('Honduras gets its act from the regional summary', h['what_happened'] == ['More than one outlet reports a mass killing.'] and len(h['reports']) == 2, h['what_happened'])
check('one outlet is marked as one outlet', h['one_outlet_says'] == ['a decision on Temporary Protected Status'], h['one_outlet_says'])
check('nothing about our own work goes to the writer', not re.search(r'usual weekly|this window|counts reporting|HOLDING|\bscan\b', str([{k: v for k, v in x.items() if k != 'reads'} for x in (h, m)]), re.I))
check('a level that moved is told with both levels', f['level_change'] == 'rose from L3 to L4' and facts('cuba', was=False)['level_change'] is None)
check('an act for another level is left out', facts('cuba', dict(P.CUBA, level_act=dict(P.CUBA['level_act'], at=3)))['what_happened'] == [])
check('a summary at another level gives no act', facts('mali', dict(P.MALI, theatre_level=2))['what_happened'] == [])
for bad in ('x', {'at': 4}, {'at': 4, 'say': 'A.', 'item': 'x'}, {'at': 4, 'say': None}, {'at': 4, 'say': 'A.', 'effects': None}):
    check('odd shapes do not break it: %s' % str(bad)[:40], isinstance(facts('cuba', dict(P.CUBA, level_act=bad)), dict))
check('an empty page does not break it', isinstance(V.pack('peru', {'theatre_level': 0}, {}, NOW)[0], dict))

print('\nThe checks: the texts of that morning')
found = {n: V.check(P.OLD_TEXTS[n], facts(n)) for n in P.OLD_TEXTS}
said = lambda n, x: any(x in y for y in found[n][1])
check('Cuba: "the blockade is also new" is refused', said('cuba', 'of a standing fact'), found['cuba'][1])
check('Cuba: "blackouts cover a third of demand" is refused', said('cuba', 'wrong subject') and said('cuba', "The fact is: \"Cuba's grid"), found['cuba'][1])
check('Cuba: "moved to armed incident" is refused', said('cuba', 'armed incident') and said('cuba', 'and not what happened'))
check('Honduras and Mali: a level in the headline is refused', said('honduras', 'the headline gives a level') and said('mali', 'the headline gives a level'))
for n, text in P.NEW_TEXTS.items():
    v, hard, soft = V.check(text, facts(n))
    check('a text by the present rules passes: ' + n, not hard and not soft and v['unasked_question'].endswith('?'), (hard, soft))


def one(sentence, name='cuba_ties', field='read'):
    text = copy.deepcopy(P.NEW_TEXTS[name])
    text[field] = sentence if field == 'headline' else text[field] + ' ' + sentence
    return V.check(text, facts(name))[1]


for s in ('The US fuel blockade on Cuba is new.', 'Washington has recently blocked oil shipments to Cuba.', 'Power cuts on the Cuban grid worsen in many areas.', 'This week Washington indicted Raul Castro.'):
    check('old told as new: ' + s, any('standing fact' in x for x in one(s)), one(s))
for s in ('The US strike on Cuba is new.', 'This week Cuba broke off diplomatic ties with the US.', 'The US fuel blockade is not new.', 'Washington has blocked oil shipments since January 2026.', 'Cuba recently stopped the flights that return Cuban migrants.'):
    check('no fault: ' + s, not any('standing fact' in x for x in one(s)), one(s))
check('no fault: New York', not any('standing fact' in x for x in one('Remittances to Honduras come from New York.', 'honduras')))
for s in ('Power cuts cover a third of evening demand.', 'Shortages have been covering about a third of demand.'):
    check('wrong subject: ' + s, any('wrong subject' in x for x in one(s)), one(s))
for s in ("The grid covers a third of evening demand.", 'It covers only a third of demand.', 'The US strike came a third time.'):
    check('right subject: ' + s, not any('wrong subject' in x for x in one(s)), one(s))
for s in ('Cuba faces a standoff with the US', 'Tension rises in Cuba', 'Cuba stays under heavy strain'):
    check('a headline with no event is refused: ' + s, any('headline' in x for x in one(s, field='headline')), one(s, field='headline'))
check('no question is refused', any('unasked_question' in x for x in V.check(dict(P.NEW_TEXTS['cuba'], unasked_question=''), f)[1]))

print('\nThe short text that code builds')
s = V.short_view(t)
check('the bigger news leads, and the strike stands under it', s['headline'] == 'Cuba broke off diplomatic ties with the US' and s['so_what'].startswith('Two or more outlets report a US strike on Cuba.'), s)
check('it gives the level once', len(re.findall(r'\bL4\b', ' '.join(str(x) for x in s.values()))) == 1, s)
check('no event, no short text', V.short_view(dict(t, what_happened=[])) is None)

print('\nWhen the page is written again')
store, calls = {}, []
V._gv._rget = lambda k: copy.deepcopy(store.get(k))
V._gv._rset = lambda k, v, ttl=None: store.update({k: copy.deepcopy(v)})
V.COUNTRY_MIN_GAP = 0
os.environ['ANTHROPIC_API_KEY'] = 'test'
B.allow = lambda *a, **k: True
answers = []


def fake(facts_, earlier=None):
    calls.append((facts_, earlier))
    return copy.deepcopy(answers.pop(0) if answers else P.NEW_TEXTS['cuba_ties' if facts_['since_then'] else 'cuba']), {'input_tokens': 1, 'output_tokens': 1, 'est_cost_usd': 0.001}


V._call = fake
day = V._today()
C, ALL, LATEST = V.CALLS_KEY % ('cuba', day), V.CALLS_KEY % ('all', day), V.LATEST_KEY % 'cuba'


def write(facts_, n=0, total=0, page=None, reason='organic'):
    store[C], store[ALL] = {'n': n}, {'n': total}
    if page is not None:
        store[LATEST] = page
    with contextlib.redirect_stdout(io.StringIO()):
        return V._write('cuba', facts_, True, reason)


OLD = {'view': P.OLD_TEXTS['cuba'], 'fingerprint': 'x', 'calls_today': 3, 'event': 'two or more outlets report a us strike on cuba.'}
r = write(t, 3, 44, OLD)
check('new rules write the page once, with both limits used up', r['status'] == 'written' and r['kind'] == 'rules' and store[C]['n'] == 3 and store[ALL]['n'] == 44, r)
check('and only once', write(t, 3, 44)['status'] == 'reused' and write(t, 3, 44, OLD)['status'] == 'daily_cap_reached')
page = lambda x, **k: dict({'view': P.NEW_TEXTS['cuba'], 'prompt_version': V.PROMPT_VERSION, 'fingerprint': V.fingerprint(x), 'level_at_write': x['level'], 'events_seen': x['events']}, **k)
check('same facts: no call', write(f, 0, 0, page(f))['status'] == 'reused')
check('new numbers and headlines are no new facts', V.fingerprint(dict(f, reports=[], about_the_event=[])) == V.fingerprint(f))
other = dict(f, background=f['background'][:1])
check('another change: two writes a day', write(other, 1, 0, page(f))['status'] == 'written' and write(other, 2, 0, page(f))['status'] == 'daily_cap_reached')
r = write(t, 2, 0, page(f))
check('the break in ties: the third write is free for it', r['status'] == 'written' and r['kind'] == 'event', r)
check('the same event later is no new event', V.decide(store[LATEST], dict(t, background=[]))[0] == 'page')
check('a new level is an event', V.decide(page(f, level_at_write=3, fingerprint='x'), f)[0] == 'event')
check('a move below L3 is not', V.decide(page(dict(f, level=2), level_at_write=1), dict(f, level=2))[0] != 'event')
check('a reaction is no new event', not any('condemn' in e or e.startswith('no ') for e in t['events']), t['events'])
check('one outlet makes no event', facts('mali')['events'] == [], facts('mali')['events'])
check('the last six of the day wait for events', write(other, 0, 38, page(f))['status'] == 'total_cap_reached' and write(t, 0, 43, page(f))['status'] == 'written')
r = write(t, 3, 0, page(f))
check('no room at all: the page still names the new event', r['status'] == 'short_text' and store[LATEST]['view']['headline'] == 'Cuba broke off diplomatic ties with the US' and store[LATEST]['label'] == V.SHORT_LABEL, r)
check('and the writer tries again when there is room', write(t, 0, 0)['status'] == 'written' and not store[LATEST].get('short'))

print('\nA text that breaks a rule')
calls.clear()
answers[:] = [P.OLD_TEXTS['cuba']]
r = write(t, 0, 0, page(f))
check('it goes back once with the rules, and the good one is shown', r['status'] == 'written' and len(calls) == 2 and 'standing fact' in calls[1][1][1] and store[LATEST]['view']['headline'].startswith('Cuba breaks'), r)
answers[:] = [P.OLD_TEXTS['cuba']] * 3
calls.clear()
r = write(t, 0, 0, page(f))
check('three bad answers: the short text, and no bad one', r['status'] == 'short_text' and len(calls) == 3 and 'armed incident' not in str(store[LATEST]['view']), r)
answers[:] = [P.OLD_TEXTS['cuba']] * 3
before = page(f)
r = write(other, 0, 0, before)
check('three bad answers for a small change: the last good text stays', r['status'] == 'call_failed' and store[LATEST]['view'] == before['view'], r)

print('\nWhat it can cost')
pin, pout = V._gv._PRICES['claude-haiku-5-5']
sheet = max(len(str(x)) for x in (f, t, h, m)) / 3.2
call = (len(V.SYSTEM_PROMPT) / 3.6 * pin * 1.25 + (sheet + 700) * pin + 650 * pout) / 1e6      # the most: no cached prompt, the last answer sent back
month = V.COUNTRY_TOTAL_CAP * V.COUNTRY_TRIES * 31 * call
once = len(V.ENABLED) * V.COUNTRY_TRIES * call
print('     a call $%.5f, the busiest month $%.2f, new rules once $%.2f' % (call, month, once))
check('the busiest month stays under $4', month < 4, month)
check('the budget for all writers still ends below $20', B.ROUTINE_USD + B.ABOVE_LINE['event'] <= 19.5 and B.KIND['country'] == 'page')
print('\n%d failed' % len(fails) if fails else '\nall passed')
sys.exit(1 if fails else 0)
