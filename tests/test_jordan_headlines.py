"""Jordan the country, not the name (Dec 27 2026). Runs without a server or network:
python3 tests/test_jordan_headlines.py"""
import ast, os, re, sys, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import pressure_index

ns = {'re': re, 'unicodedata': unicodedata, 'pressure_index': pressure_index}
for node in ast.parse(open(os.path.join(ROOT, 'app.py'), encoding='utf-8').read()).body:
    name = getattr(node, 'name', '') or (getattr(node.targets[0], 'id', '') if isinstance(node, ast.Assign) else '')
    if name.startswith('_JORDAN_') or name == '_is_jordan_the_country':
        exec(compile(ast.Module([node], []), 'app.py', 'exec'), ns)

COUNTRY = [
    # Real rows from Jordan's page, Dec 30 2026
    "EAM Jaishankar likely to visit Jordan, Palestine, Israel in January 2027: Sources",
    "US soldier the third to die this month in 'non-combat vehicle accident' in Jordan",
    'Cyprus funds repair of Christian churches, schools in Jordan, Palestine and Syria - Roya News English',
    'Jordanian Women\u2019s League expresses solidarity with Cuba - Prensa Latina - Latin American News Agency',
    '2026 lookback: Jordan make their mark at historic World Cup debut - Roya News English',
    'King Abdullah II ratifies 2027 budget, three key laws - Roya News English',
    'After a 3-Year Hiatus, Tkiyet Um Ali Dispatches 2026 Udhiyah Meat Convoys from Jordan to West Bank - Roya News English',
    'From Karak to Amman, Jordan looks back on year of rare terrorist attacks in 2026 - Roya News English',
    'US soldier dies in non-tactical vehicle crash in Jordan - Roya News English',
    'Bus partially sinks as road collapses in Jordan\u2019s Naour - Roya News English',
    'Jordanian Innovator Launches $500K Fund to Fuel Arab Inventions - Arageek',
    'Jordan vs Iraq: fans clash in Amman after qualifier',
    'Flights resume at Queen Alia airport in Amman after airspace closure',
    'Amman and Baghdad sign mineral deal',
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
    # Rows that reached Jordan's page on Dec 30 2026
    "Amman Mineral Internasional ADR Research & Ratings | AMNMY - Barron's",
    "I'm flying to Amman. Track my flight on Flightradar24 - Flightradar24",
    '\u300e\U0001d40b\U0001d408\U0001d415\U0001d404 \U0001d40d\U0001d40e\U0001d416\u300fAl Hussein vs Al Arabi \u2013 Jordanian Football - Steady',
    'Amman Queen Alia International (AMM) (OJAI) live arrivals - Flightradar24',
    'Thousands attend Mari Amman temple festival in Chennai',
    'Amman Valley hospital to close beds',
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
# The names used above come from app.py's own imports, so check that they are there.
top = [a.name for n in ast.parse(open(os.path.join(ROOT, 'app.py'), encoding='utf-8').read()).body
       if isinstance(n, ast.Import) for a in n.names]
assert {'re', 'unicodedata', 'pressure_index'} <= set(top), 'app.py lacks an import'
for want, titles in ((True, COUNTRY), (False, NOT_COUNTRY)):
    for t in titles:
        got = ns['_is_jordan_the_country']({'title': t, 'description': '', 'content': ''})
        assert got is want, (want, t)
print('ok: %d kept, %d left out' % (len(COUNTRY), len(NOT_COUNTRY)))
