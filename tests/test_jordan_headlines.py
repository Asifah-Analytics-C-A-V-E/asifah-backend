"""Jordan the country, not the name (Dec 27 2026). Runs without a server or network:
python3 tests/test_jordan_headlines.py"""
import ast, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import pressure_index

ns = {'re': re, 'pressure_index': pressure_index}
for node in ast.parse(open(os.path.join(ROOT, 'app.py'), encoding='utf-8').read()).body:
    name = getattr(node, 'name', '') or (getattr(node.targets[0], 'id', '') if isinstance(node, ast.Assign) else '')
    if name.startswith('_JORDAN_') or name == '_is_jordan_the_country':
        exec(compile(ast.Module([node], []), 'app.py', 'exec'), ns)

COUNTRY = [
    'Jordan executes nine men convicted of terrorism offences',
    'Jordan executes three men for deadly church attack',
    'Jordan hangs nine convicted of terrorism offenses',
    'Jordan sentences three men to death by hanging after deadly church attack',
    "Jordan's 2027 budget sets investment spending at JD 2.4B, up 18%",
    'Jordan declares official holidays for Christmas and New Year\u2019s Day',
    'Southern Military Zone Foils Major Drug Smuggling Operation Using a Drone - Jordan News',
    'Jordan intercepts drones overnight',
    'Israeli army foils smuggling across Jordan River',
    'Jordan steps up border security amid rising drug-smuggling attempts from Israel',
]
NOT_COUNTRY = [
    'Jordan Love throws 2 TDs, 2 INTs in loss to Bears',
    "'Bin 23' Air Jordan 4, and Other Sneakers Releasing This Week",
    'House GOP elects Jim Jordan as next leader in major shakeup',
    'Jordan slams FBI director over subpoena',
    'Jordan hangs 30 on Lakers in classic game',
    'Judge Jordan sentences man to 10 years for robbery',
    'Crash in West Jordan kills one after car sinks into water',
    'West Jordan evacuates homes after gas leak',
    'West Jordan water shortage prompts limits',
    'South Jordan unemployment lowest in Utah',
    'Jordan River Parkway trail reopens in Utah',
    "Jordan River: Israel's Sacred Waterway And Biblical Baptismal Site",
]
for want, titles in ((True, COUNTRY), (False, NOT_COUNTRY)):
    for t in titles:
        got = ns['_is_jordan_the_country']({'title': t, 'description': '', 'content': ''})
        assert got is want, (want, t)
print('ok: %d kept, %d left out' % (len(COUNTRY), len(NOT_COUNTRY)))
