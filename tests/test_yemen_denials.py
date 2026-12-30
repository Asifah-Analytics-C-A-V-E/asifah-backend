"""A headline in which somebody denies an attack of their own does not report one (strike_denials.py v1.2.0).
Run: python3 tests/test_yemen_denials.py   (no network, no Redis)

On Dec 30 2026 "the Houthis deny that they hit Taiz with a ballistic missile", on one news site and two Houthi
channels, read as three reports of a Houthi strike at L5. The headlines marked * are from that day."""
import contextlib
import io
import os
import sys
import types
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
for name in ('requests', 'flask', 'feedparser'):
    try:
        __import__(name)
    except ImportError:
        sys.modules[name] = types.ModuleType(name)
        sys.modules[name].jsonify = sys.modules[name].request = None

with contextlib.redirect_stdout(io.StringIO()):
    import level_reasons as L
    import rhetoric_tracker_yemen as Y
from strike_denials import denies_own_attack, without_denied_attack

FAILS = []
SITE, C1, C2 = 'https://x.example/a', 'https://t.me/C_Military1/1', 'https://t.me/army21ye/1'

DENIED = """\
*الحوثيون ينفون استهداف مدينة تعز بصاروخ باليستي
*تنفي القوات المسلحة اليمنية نفياً قاطعا ما يدعيه العدو من استهداف لمدينة تعز بصاروخ باليستي وتؤكد أنها لم تطلق أي صاروخ
الحوثيون: لم نستهدف تعز بصاروخ باليستي
جماعة الحوثي تنفي مسؤوليتها عن قصف سوق في تعز
نفى الحوثيون إطلاق صاروخ باليستي على تعز
الحوثيون ينفون الهجوم على تعز
Houthis deny missile attack on Riyadh
Houthis deny firing ballistic missile at Taiz
Houthis deny targeting Taiz market with missile
Houthis deny attack on Taiz
Houthi spokesman denies missile attack on Riyadh airport
Yemen's Houthis reject accusations of missile attack on Riyadh
Houthis say they did not launch missile attack on Riyadh
We did not target Taiz with ballistic missile, Houthis say
Houthis deny responsibility for attack on Taiz
Houthis deny being behind missile attack on Riyadh
Houthis not behind attack on Riyadh, spokesman says
Saudi-led coalition denies strike on Yemen market
Saudi Arabia denies striking Yemen market
Riyadh blast was not a Houthi missile attack, officials say
Saudi Arabia rules out missile attack in Riyadh gas leak""".splitlines()

# These report an attack, whatever else they deny.
REPORTED = """\
Houthis deny Taiz strike, claim attack on Riyadh
Houthis deny attack on Taiz as missile attack on Riyadh kills two
Houthis deny targeting civilians in missile attack on Riyadh
Iran denies role in Houthi attack on Riyadh
Iran denies supplying missiles for Houthi attack on Riyadh
Houthis do not deny missile attack on Riyadh
Houthis neither confirm nor deny attack on Riyadh
Saudi Arabia condemns Houthi missile attack on Riyadh
Pakistan assails Houthi missile attack on Riyadh
Houthis deny missile attack on Riyadh was intercepted
Houthi missile attack on Riyadh kills two; group denies wrongdoing
Houthis deny truce talks after missile attack on Riyadh
Saudi Arabia denies damage from Houthi attack on Riyadh
Houthis reject ceasefire after attack on Riyadh
Houthi attack on Riyadh was not the first this week
Saudi Arabia does not rule out response to Houthi attack on Riyadh
Houthis deny Taiz market strike hours after attack on Riyadh
التحالف: اعتراض وتدمير صاروخ باليستي أطلقه الحوثيون باتجاه الشقيق
الحوثيون ينفون استهداف المدنيين بصاروخ باليستي في الرياض
إيران تنفي علاقتها بإطلاق الحوثيين صاروخ باليستي على الرياض
الحوثيون ينفون استهداف تعز ويتبنون إطلاق صاروخ باليستي على الرياض
الحوثيون لا ينفون إطلاق صاروخ باليستي على الرياض""".splitlines()


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name[:120], got, want))
    if not ok:
        FAILS.append(name)


def art(title, outlet, url=SITE):
    now = datetime.now(timezone.utc).isoformat()
    return {'title': title if 't.me' in url else '%s - %s' % (title, outlet), 'source': outlet, 'description': title, 'published': now, 'url': url}


def read(arts):
    with contextlib.redirect_stdout(io.StringIO()):
        split, (_, summary) = Y._corroborate_and_split(arts), Y.classify_articles(arts)
    return split['vectors'], summary['direct_strike_max_level'], summary['ground_max_level']


for h in DENIED:
    h = h.lstrip('*')
    vectors, strike, ground = read([art(h, 'Outlet 1')])
    check('denied: ' + h, (denies_own_attack(h.lower()), strike, ground, max(vectors.get(v) or 0 for v in ('direct_strike', 'ground', 'inbound_saudi'))), (True, 0, 0, 0))
for h in REPORTED:
    check('reported: ' + h, read([art(h, 'Outlet 1')])[1], 5)

THREE = [art(DENIED[0][1:], 'Al-Mahriah', SITE), art(DENIED[1][1:], 'C_Military1', C1), art(DENIED[1][1:] + '.', 'army21ye', C2)]
REAL = [art('Pakistan assails Houthi missile attack on Riyadh', 'Business Recorder'), art('التحالف: اعتراض وتدمير صاروخ باليستي أطلقه الحوثيون باتجاه الشقيق', 'Al-Marsad')]
check('three denials: no strike', read(THREE)[0]['direct_strike'], 0)
check('two real reports: L5', read(REAL)[0]['direct_strike'], 5)
both = read(REAL + THREE)
check('real reports and denials: L5, and the same as without the denials', both, read(REAL))
check('the body of a story is read apart from its headline',
      without_denied_attack('Houthis deny attack on Taiz. Houthi missile attack on Riyadh killed two').strip().endswith('Houthi missile attack on Riyadh killed two'), True)
check('a denial is never the headline to quote', [L._denial(h) for h in ('Houthis deny missile attack on Riyadh', 'Pakistan assails Houthi missile attack on Riyadh')], [True, False])

print('%d failed' % len(FAILS))
sys.exit(1 if FAILS else 0)
