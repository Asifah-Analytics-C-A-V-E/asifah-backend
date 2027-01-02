"""python3 tests/test_israel_strain_reason.py -- no network.
The top line on Israel's government always gives its reason, or ends without a colon."""
import ast
import os

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(here, 'rhetoric_tracker_israel.py'), encoding='utf-8').read()
tree = ast.parse(src)
env = {}
for node in tree.body:
    if isinstance(node, ast.FunctionDef) and node.name == '_dur_topline':
        exec(compile(ast.Module([node], []), 'topline', 'exec'), env)
    if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'DURABILITY_LANES':
        lanes_def = {k.value: {kk.value: getattr(vv, 'value', None) for kk, vv in zip(v.keys, v.values)}
                     for k, v in zip(node.value.keys, node.value.values)}
topline = env['_dur_topline']
LANES = list(lanes_def)
PRESSURE = [k for k, v in lanes_def.items() if v.get('pressure') and v.get('structural')]
assert len(PRESSURE) >= 7, PRESSURE

bad = []


def line(pattern, on=(), strong=(), state='government', **kw):
    lanes = {k: {'firsthand': int(k in on or k in strong), 'strong_firsthand': int(k in strong)} for k in LANES}
    ctx = dict(pattern=pattern, lanes=lanes, state=state, street_violent=False, budget_close=False,
               budget_missed=False, days_to_pass=80,
               gov={'coalition_seats': 58, 'outside_support_seats': 5, 'days_in_office': 30})
    ctx.update(kw)
    return topline(ctx)


def check(name, s):
    if ': .' in s or ':.' in s or '::' in s:
        bad.append('%s: %s' % (name, s))
    return s


# each pressure line alone, routine and strong form
for lane in PRESSURE:
    if lane != 'confidence':                   # a routine motion does not count, so it never lights the state alone
        s = check(lane, line('strained', on=[lane]))
        if ': ' not in s.split('.')[0]:
            bad.append('no reason for ' + lane)
    s = check(lane + ' strong', line('strained', strong=[lane]))
    if ': ' not in s.split('.')[0]:
        bad.append('no reason for strong ' + lane)
check('street', line('strained', street_violent=True))
check('budget close', line('strained', budget_close=True))
check('crisis', line('strained', state='coalition_crisis'))
check('missed', line('dissolution_track', budget_missed=True))
check('holding', line('holding'))
# nothing known: the sentence ends, with no colon
s = check('unknown', line('strained'))
if not s.startswith("Israel's new government is under strain. It is"):
    bad.append(s)

print('\n'.join(bad) or 'OK: the top line always gives its reason')
raise SystemExit(1 if bad else 0)
