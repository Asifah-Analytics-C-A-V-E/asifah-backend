# The UN force leaves Lebanon in 2027: the dates, the headlines, the red line, the card. Run: python3 -I tests/test_unifil_exit.py
import contextlib, io, os, sys, types
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
for name in ('requests', 'flask', 'feedparser'):
    try:
        __import__(name)
    except ImportError:
        sys.modules[name] = x = types.ModuleType(name)
        x.jsonify = x.request = x.Flask = None
with contextlib.redirect_stdout(io.StringIO()):
    import unifil_exit as U
    import lebanon_signal_interpreter as LSI
    import rhetoric_tracker as RT

fails = 0


def check(name, ok, more=''):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  ' + str(more)))


utc = lambda *a: datetime(*a, tzinfo=timezone.utc)
JAN = utc(2027, 1, 20, 12)

# ── The date switch, in Lebanon's time ──
for when, want in ((utc(2026, 12, 31, 21, 59), 'mandate'), (utc(2026, 12, 31, 22, 1), 'leaving'), (utc(2027, 12, 31, 21, 0), 'leaving'), (utc(2027, 12, 31, 22, 1), 'after')):
    check('%s reads %s' % (when, want), U.phase(when) == want, U.phase(when))
before, during, after = U.card(now=utc(2026, 12, 31, 12)), U.card(now=JAN), U.card(now=utc(2028, 1, 5))
check('Dec 31: "ends on December 31, 2026"', 'ends on December 31, 2026' in before['mandate_note'] and before['label'] == 'Mandate Ends Dec 31')
check('2027: "ended on", withdrawing in 2027', 'ended on December 31, 2026' in during['mandate_note'] and during['label'] == 'Withdrawing in 2027')
check('2028: due to leave, and no claim that it left', 'was due to leave Lebanon by December 31, 2027' in after['mandate_note'] and after['label'] == 'Withdrawal Year Over')
check('the UN decision date changes tense', 'plans to decide by March 31, 2027' in during['watch_note'] and 'was due to decide' in U.card(now=utc(2027, 4, 2))['watch_note'])
check('no text calls the force operational', not any('perational' in str(c) for c in (before, during, after)))

check('one sentence for other texts', U.plan_sentence(JAN) == "The UN force's mandate ended on December 31, 2026, and its troops leave during 2027.")
check('the row on the rhetoric page', (U.role(utc(2026, 12, 31, 12)), U.role(JAN)) == ('Peacekeeping Force', 'UN Force, Leaving During 2027'))

# ── Headlines ──
wrong = []
rows = [l.rstrip('\n').split(' | ', 1) for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lebanon_unifil_headlines.txt'), encoding='utf-8') if l.strip() and not l.startswith('#')]
for want, head in rows:
    got = (U.read(head, JAN) or '-').replace('line:unifil_', '')
    if got != want:
        wrong.append((want, got, head))
check('%d headlines' % len(rows), not wrong, '\n     ' + '\n     '.join(map(str, wrong)))


# ── The red line ──
def week(*news):
    ev = {}
    for i, (head, outlet) in enumerate(news):
        art = {'title': head, 'description': '', 'url': 'https://%s/2027/%d' % (outlet.lower().replace(' ', ''), i), 'source': outlet, 'publishedAt': '2027-01-20T0%d:00:00+00:00' % i}
        line = U.read(head, JAN)
        if line:
            RT.put_evidence(ev, line, 3, outlet, dict(RT._evidence_item(art, outlet), own=True))
    return ev


def red(ev, now=JAN, level=1):
    s = {'unifil_watch': U.state(ev, now), 'actors': {'unifil': {'escalation_level': level, 'top_articles': [{'title': 'UN peacekeepers begin withdrawing from southern Lebanon'}]}}}
    with contextlib.redirect_stdout(io.StringIO()):
        return next((r for r in LSI._score_red_lines(s) if r['id'] == 'unifil_withdrawal'), None)


planned = [h for w, h in rows if w == '-']
check('a year of planned-departure news: no red line', red(week(*[(h, 'Outlet %d' % (i % 9)) for i, h in enumerate(planned)])) is None)
r = red(week(('Two UNIFIL peacekeepers killed in south Lebanon blast', 'Reuters'), ('UNIFIL patrol attacked in south Lebanon', 'AP')))
check('an attack on two outlets breaks it', r and r['status'] == 'BREACHED' and 'attack on UN peacekeepers' in r['trigger'], r)
r = red(week(('UNIFIL patrol attacked in south Lebanon', 'AP')))
check('one outlet: approaching', r and r['status'] == 'APPROACHING', r)
r = red(week(('Hezbollah takes over former UNIFIL post in south Lebanon', 'Reuters'), ('Hezbollah fighters move into base vacated by UNIFIL near Khiam', 'AFP')))
check('an armed side in an empty post breaks it', r and r['status'] == 'BREACHED' and 'armed side' in r['trigger'], r)
r = red(week(('UNIFIL suspends patrols in south Lebanon', 'Reuters'), ('UNIFIL evacuates base in south Lebanon after shelling', 'AP')))
check('a sudden exit breaks it', r and r['status'] == 'BREACHED' and 'sudden exit' in r['trigger'], r)
r = red(week(('IDF says Hezbollah took over former UNIFIL post', 'Times of Israel'), ('IDF says Hezbollah took over former UNIFIL post', 'Ynet')))
check("Israel's word alone: approaching", r and r['status'] == 'APPROACHING' and 'One side' in r['trigger'], r)
r = red(week(('Residents block UNIFIL patrol from entering village in south Lebanon', 'Naharnet'), ('Hezbollah supporters stop UNIFIL patrol in south Lebanon', 'AP')))
check('a blocked patrol never breaks it', r and r['status'] == 'APPROACHING', r)
check('an Israeli strike elsewhere that lifts the UN row to L4 does not break it', red({}, level=4) is None)
check('a scan saved before this field: no line, no error', next((r for r in LSI._score_red_lines({'actors': {}}) if r['id'] == 'unifil_withdrawal'), None) is None)

# ── No level ──
for h in planned:
    art = {'title': h + ' - Reuters', 'description': '', 'source': 'Reuters', 'published': '2027-01-20T10:00:00+00:00'}
    if 'UNIFIL' in h and not any(w in h.lower() for w in ('strike', 'kill', 'firing', 'israel', 'hezbollah')):      # no other event in it
        with contextlib.redirect_stdout(io.StringIO()):
            lv = RT.score_escalation(art, 'unifil', RT._is_peacekeeping_story(h))[0]
        if lv > 1:
            check('planned departure stays at L1: ' + h, False, lv)

# ── The card ──
g = lambda head, outlet: {'title': '%s - %s' % (head, outlet), 'url': 'https://news.google.com/x'}
line, n, heads = U.from_news([g('UNIFIL begins withdrawal from southern Lebanon', 'Reuters'), g('UNIFIL leaves base in south Lebanon', 'AP')], JAN)
check('planned news: the date sets the card', (line, n) == ('', 0) and len(heads) == 2 and U.card(line, n, JAN)['status'] == 'withdrawing')
line, n, heads = U.from_news([g('UNIFIL patrol attacked in south Lebanon', 'Reuters'), g('UNIFIL patrol attacked in south Lebanon', 'Reuters')], JAN)
check('the same outlet twice counts once', n == 1 and U.card(line, n, JAN)['label'] == 'Attack Reported')
line, n, heads = U.from_news([g('UNIFIL patrol attacked in south Lebanon', 'Reuters'), g('Two UNIFIL peacekeepers killed in south Lebanon blast', 'AP')], JAN)
c = U.card(line, n, JAN)
check('two outlets: under attack while leaving', c['status'] == 'under_attack' and c['label'] == 'Under Attack While Leaving' and c['mandate_note'].startswith('Two or more outlets report an attack') and 'ended on' in c['mandate_note'], c)
check('one outlet cannot say that the force is gone', U.from_news([g('UNIFIL completes withdrawal from Lebanon', 'Reuters')], JAN)[0] == '')
check('two outlets can', U.card(*U.from_news([g('UNIFIL completes withdrawal from Lebanon', 'Reuters'), g('Last UNIFIL troops leave south Lebanon', 'AP')], JAN)[:2], now=JAN)['label'] == 'Withdrawn')
check('every source is dated and linked', all(s['url'].startswith('https://') and s['date'] for s in c['sources']))

print('\n%s' % ('ALL PASS' if not fails else '%d FAILED' % fails))
sys.exit(1 if fails else 0)
