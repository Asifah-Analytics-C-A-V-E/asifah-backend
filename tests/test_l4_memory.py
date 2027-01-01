"""Run: python tests/test_l4_memory.py. No network. A confirmed L4 stays for 48 hours through a scan that lost its story (l4_memory.py)."""
import contextlib
import io
import os
import re
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import handover
import l4_memory as L
import level_gate
import war_floor as W

NOW = datetime.now(timezone.utc)
bad = 0


def check(name, ok, got=''):
    global bad
    bad += not ok
    print('   [%s] %s %s' % ('PASS' if ok else 'FAIL', name, '' if ok else got))


def art(title, outlet, hours=5, now=NOW):
    return {'title': title, 'source': outlet, 'url': 'https://%s/%d' % (outlet.lower().replace(' ', ''), abs(hash(title)) % 10 ** 8), 'published': (now - timedelta(hours=hours)).isoformat()}


class Store(dict):
    def set_(self, k, v, ttl=None):
        self[k] = v
        return True


RULE = ({4: ['overrun']},)
PLACE = {'pakistan': ('Pakistan', 'Peshawar'), 'afghanistan': ('Afghanistan', 'Kabul'), 'mali': ('Mali', 'Mopti'), 'burkina_faso': ('Burkina Faso', 'Djibo'), 'niger': ('Niger', 'Tillaberi'),
         'drc': ('DR Congo', 'Goma'), 'mozambique': ('Mozambique', 'Palma'), 'somalia': ('Somalia', 'Mogadishu'), 'yemen': ('Yemen', 'Taiz'), 'saudi_arabia': ('Saudi Arabia', 'Riyadh'),
         'iran': ('Iran', 'Isfahan'), 'israel': ('Israel', 'Haifa'), 'lebanon': ('Lebanon', 'Beirut')}


def page(level, k='pakistan'):
    return {'theatre_level': level, 'theatre_escalation_level': level, 'level_gate': {'raw_level': level}, 'level_explainer': {'sentence': '', 'headline': 'Top story', 'outlet': 'X'}}


def scan(st, k, level, rows, now=NOW, rule=RULE, **kw):
    with contextlib.redirect_stdout(io.StringIO()):
        return W.hold(page(level), k, rows, st.get, st.set_, now=now, rule=rule, **kw)


def hit(k, n=18, hours=5, now=NOW):
    land, town = PLACE[k]
    return [art('Attack on army post in %s, %s kills %d soldiers' % (town, land, n), 'Reuters', hours, now), art('%s: %d soldiers killed in attack in %s' % (land, n, town), 'AFP', hours, now)]


def quiet(k, hours=1, now=NOW):
    return [art('School year starts in %s' % PLACE[k][0], 'BBC', hours, now)]


def kept(k='pakistan', rows=None, later=(), hours=8, second=3, **kw):
    """An L4 scan, then a scan that lost it. Returns the second page."""
    st = Store()
    scan(st, k, 4, hit(k) if rows is None else rows, **kw)
    later_now = NOW + timedelta(hours=hours)
    return scan(st, k, second, quiet(k, 1, later_now) + list(later), later_now, **kw), st


print('1. Every country at war keeps a confirmed attack')
for k in PLACE:
    if k not in W.RESTS:
        continue
    r, _ = kept(k)
    town = PLACE[k][1]
    say = r['level_explainer']['sentence']
    check('%s: L4 eight hours later, and the page names the attack' % k, r['theatre_level'] == 4 and town in say and 'up to 48 hours' in say and 'Top story' not in say and r['level_act']['item']['title'], (r['theatre_level'], say))
    r, _ = kept(k, hours=49)
    check('%s: L3 after 48 hours' % k, r['theatre_level'] == 3, r['theatre_level'])
print('      ', say)
check('a tracker that gives no rule keeps nothing', kept(rule=None)[0]['theatre_level'] == 3)
check('an L3 page keeps nothing', (lambda st: (scan(st, 'pakistan', 3, hit('pakistan')), scan(st, 'pakistan', 3, quiet('pakistan')))[1])(Store())['theatre_level'] == 3)
st = Store()
scan(st, 'pakistan', 4, hit('pakistan'))
for h in (10, 40, 70, 100, 130, 160, 190):
    t = NOW + timedelta(hours=h)
    rows = hit('pakistan', hours=5 + h, now=t)
    r = scan(st, 'pakistan', 4 if h < 160 else 3, rows if h < 160 else quiet('pakistan', 1, t), t)
    if h == 160:
        check('an attack that the scans still find is kept from the last one that found it', r['theatre_level'] == 4, r['theatre_level'])
check('and never for more than seven days after the attack', r['theatre_level'] == 3, r['theatre_level'])

print('2. What is strong enough to keep')
small = [art('Attack on army post in Peshawar, Pakistan kills three soldiers', 'Reuters'), art('Pakistan: 3 soldiers killed in attack in Peshawar', 'AFP')]
check('three killed: not kept', kept(rows=small)[0]['theatre_level'] == 3)
check('three killed, and the country\'s own rule reads L4 on two outlets: kept', kept(rows=small, reads=lambda t: 4 if 'soldiers' in t else 0)[0]['theatre_level'] == 4)
check('own rule on one outlet only: not kept', kept(rows=small, reads=lambda t: 4 if 'three' in t else 0)[0]['theatre_level'] == 3)
check('one outlet: not kept', kept(rows=hit('pakistan')[:1])[0]['theatre_level'] == 3)
check('ten or more on one outlet only: not kept', kept(rows=[hit('pakistan')[0], art('Pakistan: soldiers killed in attack in Peshawar', 'AFP')])[0]['theatre_level'] == 3)
fighters = [art('Army raid in Peshawar, Pakistan kills 18 militants', 'Reuters'), art('Pakistan: 18 militants killed in raid in Peshawar', 'AFP')]
check('18 fighters whom the army killed: not kept', kept(rows=fighters)[0]['theatre_level'] == 3)
big_small = small + [art('Market bombing in Peshawar, Pakistan kills three', 'BBC')] + [art('Attack on convoy in Bannu, Pakistan kills 21 soldiers', 'AP'), art('Pakistan: 21 soldiers killed in Bannu convoy attack', 'Dawn')]
r, _ = kept(rows=big_small)
check('a larger attack is found behind a busier small one', r['theatre_level'] == 4 and 'Bannu' in r['level_explainer']['sentence'], r['level_explainer'])
own = {'level': 4, 'title': 'Pakistani troops enter Afghanistan', 'url': 'u', 'outlets': ['AP', 'BBC'], 'count': 2}
r, _ = kept(rows=[art('Pakistani troops enter Afghanistan', 'AP')], own=own)
check('an act that the country\'s own rule found: kept', r['theatre_level'] == 4 and 'troops enter' in r['level_explainer']['sentence'], r['level_explainer'])
for t, want in [('23 soldiers martyred, 56 terrorists killed in operations', 1), ('Jihadists kill 12 in Mali', 1), ('Une attaque fait 15 morts au Niger', 1), ('Dozens killed in attack on village', 1), ('Army kills 23 militants in raid', 0),
                ('45 militants killed in operations', 0), ('400 killed in Sudan this year', 0), ('Attack wounds 20', 0), ('Three soldiers killed, 12 wounded in blast', 0), ('Strikes kill nine in Nabatieh', 0)]:
    check('%s: %s' % ('ten or more' if want else 'not ten', t), L.ten_killed(t) == bool(want))

# Real headlines from Dec 26 2026 to Jan 1 2027
REAL = [('Crux', 'At least 34 Christians beheaded in Mozambique after attack on church'), ('BBC', 'Mozambique condemns attacks as Catholic bishop says 34 worshippers beheaded'), ('Church in Need', 'Mozambique: New massacre as 34 Christians beheaded in Niassa'),
        ('South China Morning Post', 'Gunmen in Mozambique kill at least 8 in Christmas Day attack')]
r, _ = kept('mozambique', rows=[art(h, o, 20) for o, h in REAL])
check('real headlines, Mozambique: the church massacre is kept', r['theatre_level'] == 4 and '34' in r['level_explainer']['sentence'], r['level_explainer'])
RIYADH = [art('2 women killed, 24 injured after debris from Houthi missile falls in Saudi Arabia\'s Riyadh', 'Khaleej Times', 20), art('Two Killed, 24 Injured in Riyadh After Houthi Missile Attack', 'Deccan Chronicle', 20)]
check('real headlines, Saudi Arabia: two dead alone are not kept', kept('saudi_arabia', rows=RIYADH)[0]['theatre_level'] == 3)
check('... and are kept when the Saudi rule reads them as a Houthi attack', kept('saudi_arabia', rows=RIYADH, own={'level': 4, 'title': RIYADH[0]['title'], 'outlets': ['a', 'b']})[0]['theatre_level'] == 4)
for t, want in [('18 soldiers martyred, 23 terrorists killed in Balochistan clearance operations', 1), ('23 terrorists killed, 18 soldiers martyred in Balochistan operations', 1), ('23 terrorists killed in Balochistan operations: ISPR', 0),
                ('12 killed in Pakistani airstrike on Afghanistan, Taliban govt says', 1), ('Pakistan claims to have killed at least 70 militants in strikes along the Afghan border', 0), ('US strikes kill seven in Iran including four IRGC aerospace personnel', 0),
                ('New jihadist attack in Burkina kills at least 14 soldiers', 1), ('Iran executes 12 prisoners', 0)]:
    check('real headline, %s: %s' % ('ten or more' if want else 'not ten', t), L.ten_killed(t) == bool(want))

print('3. A corrected report ends it at once')


def after(*heads, **kw):
    t = NOW + timedelta(hours=8)
    return kept(later=[art(h, o, 2, t) for h, o in heads], **kw)[0]['theatre_level']


check('two outlets say it was an accident: L3', after(('Peshawar blast that killed 18 was an accident, Pakistan army says', 'Reuters'), ('Pakistan: Peshawar explosion was not an attack, police say', 'AFP')) == 3)
check('two outlets lower the toll to six: L3', after(('Pakistan revises Peshawar attack toll to six', 'Reuters'), ('Death toll in Peshawar attack in Pakistan lowered to 6', 'AFP')) == 3)
check('one outlet corrects it: L4 stays', after(('Peshawar blast that killed 18 was an accident, Pakistan army says', 'Reuters')) == 4)
check('the same outlet twice: L4 stays', after(('Peshawar blast that killed 18 was an accident, Pakistan army says', 'Reuters'), ('Pakistan: Peshawar explosion was not an attack', 'Reuters')) == 4)
check('one side denies it: L4 stays', after(('Pakistan denies Peshawar attack killed 18 soldiers', 'Reuters'), ('Pakistan rejects report of Peshawar attack', 'AFP')) == 4)
check('"not an accident": L4 stays', after(('Peshawar attack was not an accident, Pakistan says', 'Reuters'), ('Peshawar blast in Pakistan was no accident, minister says', 'AFP')) == 4)
check('a higher toll: L4 stays', after(('Death toll in Peshawar attack in Pakistan revised up to 25', 'Reuters'), ('Pakistan raises Peshawar attack toll to 25', 'AFP')) == 4)
check('another event, a bus crash in another town: L4 stays', after(('Bus crash that killed 18 in Karachi, Pakistan was caused by an accident', 'Reuters'), ('Karachi blast was a gas explosion, Pakistan police say', 'AFP')) == 4)
check('a national report with the same toll and no town takes it back', after(('Pakistan blast that killed 18 was an accident, army says', 'Reuters'), ('Pakistan: explosion that killed 18 was not an attack', 'AFP')) == 3)
t8 = NOW + timedelta(hours=8)
fix = [art('Peshawar blast that killed 18 was an accident, Pakistan army says', 'Reuters', 2, t8), art('Pakistan: Peshawar explosion was not an attack, police say', 'AFP', 2, t8)]
_, st = kept(later=fix)
t9, t20 = NOW + timedelta(hours=9), NOW + timedelta(hours=20)
scan(st, 'pakistan', 4, hit('pakistan', hours=14, now=t9), t9)
check('the old reports do not bring the corrected attack back', scan(st, 'pakistan', 3, quiet('pakistan', 1, t20), t20)['theatre_level'] == 3)
new = [art('Attack on convoy in Bannu, Pakistan kills 21 soldiers', 'AP', 1, t9), art('Pakistan: 21 soldiers killed in Bannu convoy attack', 'Dawn', 1, t9)]
scan(st, 'pakistan', 4, new, t9)
check('a new attack is kept all the same', scan(st, 'pakistan', 3, quiet('pakistan', 1, t20), t20)['theatre_level'] == 4)

print('4. A peace ends it at once')
FOE = {'pakistan': ('Pakistan', 'Afghanistan'), 'afghanistan': ('Afghanistan', 'Pakistan'), 'lebanon': ('Lebanon', 'Israel'), 'iran': ('Iran', 'US'), 'yemen': ('Yemen government', 'Houthis'), 'saudi_arabia': ('Saudi Arabia', 'Houthis'),
       'mali': ('Mali government', 'JNIM'), 'burkina_faso': ('Burkina Faso government', 'JNIM'), 'niger': ('Niger government', 'jihadists'), 'drc': ('DR Congo', 'M23'), 'mozambique': ('Mozambique government', 'insurgents'), 'somalia': ('Somalia government', 'al-Shabaab')}


def deal(k, hours, now):
    a, b = FOE[k]
    return [art('%s and %s sign peace agreement' % (a, b), 'Reuters', hours, now), art('%s, %s sign peace deal' % (a, b), 'AFP', hours, now)]


for k in FOE:
    if k in W.RESTS:
        r, _ = kept(k, later=deal(k, 2, t8))
        check('%s: two outlets report a signed peace: L3' % k, r['theatre_level'] == 3 and r['war_floor'].get('memory_ended') == 'peace', (r['theatre_level'], r['war_floor'].get('memory_ended')))
k = next(k for k in FOE if k in W.RESTS)
check('one outlet reports a peace: L4 stays', kept(k, later=deal(k, 2, t8)[:1])[0]['theatre_level'] == 4)
check('a peace OLDER than the attack does not end it', kept(k, rows=deal(k, 30, NOW) + hit(k))[0]['theatre_level'] == 4)
if 'israel' in W.RESTS:
    t = NOW + timedelta(hours=8)
    one = [art('Israel and Hamas sign peace agreement', 'Reuters', 2, t), art('Israel, Hamas sign peace deal', 'AFP', 2, t)]
    check('israel: a peace in one of its three wars: L4 stays', kept('israel', later=one)[0]['theatre_level'] == 4)

print('5. A changed rule starts empty')
st = Store()
scan(st, 'pakistan', 4, hit('pakistan'))
r = scan(st, 'pakistan', 3, quiet('pakistan', 1, t8), t8, rule=({4: ['overrun', 'stormed']},))
check('the rule changed: L3', r['theatre_level'] == 3 and r['war_floor'].get('memory_ended') == 'rule', r['war_floor'])
st['pakistan:truce_state'] = {'four': {'item': {'title': 'x', 'published': NOW.isoformat()}, 'seen': NOW.isoformat()}}
check('a record from before this file, with no fingerprint: L3', scan(st, 'pakistan', 3, quiet('pakistan'))['theatre_level'] == 3)
check('the same rule, read twice, has one fingerprint', L.fingerprint((RULE[0], re.compile('a+'), handover)) == L.fingerprint(({4: ['overrun']}, re.compile('a+'), handover)))
check('another word list has another one', L.fingerprint(({4: ['a']},)) != L.fingerprint(({4: ['b']},)))
check('a comment or a docstring is no change', L._code('"""a"""\nx = 1  # one\n') == L._code('"""b"""\nx = 1\n') != L._code('x = 2\n'))

print('6. A broken record or an error: the newest scan decides')
check('no store: L3', scan(type('S', (), {'get': lambda s, k: 1 / 0, 'set_': lambda s, *a: False})(), 'pakistan', 3, quiet('pakistan'))['theatre_level'] == 3)
check('a reader that fails: the toll still decides', kept(reads=lambda t: 1 / 0)[0]['theatre_level'] == 4)

print('7. Every tracker on this server is connected')
TRACKER = {'lebanon': 'rhetoric_tracker.py'}
found = 0
for k in PLACE:
    f = os.path.join(ROOT, TRACKER.get(k, 'rhetoric_tracker_%s.py' % k))
    src = open(f, encoding='utf-8').read() if os.path.exists(f) else ''
    calls = re.findall(r"war_floor\.(?:hold|rest)\(\s*(?:result, )?'%s'.*?\n    except" % k, src, re.S)
    if calls:
        found += 1
        check('%s gives its own rule' % k, any('rule=' in c for c in calls), calls[0][:200])
check('this server has at least two', found >= 2, found)

print('8. An attack and its funerals in one headline')
for h, body in [('18 soldiers killed in Balochistan attack, funerals held in Quetta', 0), ('Funerals held in Quetta as 18 soldiers killed in Balochistan attack', 0), ('At least 23 killed in attack in Pakistan; funerals held', 0),
                ('12 dead in Kabul bombing, victims buried', 0), ('Funeral held for six men killed in Israeli strike', 1), ('Syria receives bodies of six men, killed by Israeli forces on Dec 4', 1),
                ('Six men killed by Israeli forces, bodies returned to Syria', 1), ('Funerals held in Quetta for 18 soldiers, killed in Balochistan attack', 1), ('Six killed by Israeli fire mourned in Beirut, funeral held Friday', 1)]:
    check('%s: %s' % ('only a funeral or a return' if body else 'an attack', h), handover.is_handover(h) == bool(body))

print('\n%s' % ('ALL PASS' if not bad else '%d FAILED' % bad))
sys.exit(1 if bad else 0)
