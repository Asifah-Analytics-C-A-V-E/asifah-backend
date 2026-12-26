"""Run: python tests/test_syria_flashpoints.py   (no network, no Redis)

The six Syria flashpoints. The first list holds real headlines of Dec 20-26 2026.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_TOKEN'):
    os.environ.pop(k, None)
from datetime import datetime, timezone, timedelta
import syria_flashpoints as F
import syria_signal_interpreter as SI

NOW = datetime.now(timezone.utc)
FAILS = []


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name[:110], got, want))
    if not ok:
        FAILS.append(name)


_n = [0]


def item(title, days=1):
    _n[0] += 1
    return {'title': title, 'source': 'Syria+search', 'published': (NOW - timedelta(days=days)).isoformat(),
            'url': 'https://news.google.com/rss/articles/%d' % _n[0], 'description': title}


# ── 1. Real headlines, Dec 20-26 2026 ──
REAL = [
    ('Israeli army stages fresh incursion into southern Syria - Anadolu Ajansı', 'israel', 'act'),
    ('Israeli Forces Bulldoze Farmland, Fruit Trees in Northern Quneitra in Syria - ASHARQ AL-AWSAT English', 'israel', 'act'),
    ('Shafaq News..Israeli forces carry out fresh incursions in southern Syria - شفق نيوز', 'israel', 'act'),
    ('Israeli forces raid village, search homes in southwestern Syria amid territory violations - Middle East Monitor', 'israel', 'act'),
    ('Separate incursions in southern Syria | Israeli forces bring in digging machinery to Daraa and detain shepherd in Al-Quneitra - المرصد السوري لحقوق الإنسان', 'israel', 'act'),
    ('Israeli forces abduct 3 people in southern Syria, state media report - Anadolu Ajansı', 'israel', 'act'),
    ('Israel Detains Quneitra Shepherd, Plans to Charge Hadar Resident - Enab Baladi - Enab Baladi', 'israel', None),
    ('Israeli forces arrest three Syrians in Quneitra incursion - وكالة سبأ', 'israel', 'act'),
    ('Israel Denies Agreeing to Withdraw From Southern Syria - Enab Baladi - Enab Baladi', 'israel', 'talk'),
    ('Israel weighs Mount Hermon withdrawal in potential security agreement with Syria - The Jerusalem Post', 'israel', 'talk'),
    ('Israel, Syria set to revive talks under US mediation - Israel Hayom', 'israel', 'talk'),
    ('Somalia condemns Israeli military presence in Syria, calls for immediate withdrawal - Hiiraan Online', None, None),
    ('Suwayda: Armed Clashes Between Local Groups Tied to al-Hijri - Enab Baladi', 'suwayda', 'act'),
    ('Suwayda Clashes Resume as Security Forces and “National Guard” Trade Blame - Enab Baladi', 'suwayda', 'act'),
    ('Eisenkot: Protecting Syria’s Druze is an Israeli commitment - شبكة يافا الإخبارية', 'suwayda', 'talk'),
    ('A step from the Druze leader that will destabilize Syria! Work has begun for an independent state - Haber', 'suwayda', 'talk'),
    ('Eisenkot says rumors of Israeli abandonment of Syria’s Druze a ‘blood libel’ - JNS', 'suwayda', 'talk'),
    ('شيخ عقل الدروز في لبنان يرفض مشاريع انفصال السويداء - منصة تأكد', None, None),
    ('Turkish Forces ‘Neutralize’ 12 YPG Members in Northwestern Syria - The Media Line', None, 'not an act'),
    ('Israeli Study Warns Turkish Air Defenses in Syria Could Threaten Israel’s Air Superiority - شبكة يافا الإخبارية', None, 'not an act'),
    ('Turkish air defence systems in Syria could challenge Israel’s air superiority, study warns - Daijiworld', None, 'not an act'),
    ('Shafaq News..Syria’s Azaz traders balk at three-day switch from Turkish lira - شفق نيوز', None, None),
    ('Syria’s state system would take 11 of 44 departments at Kurdish-run Rojava University, report says - CASRAI', None, None),
    ('«داعش» يغيّر أولوياته ويسعى لرفع «تكلفة الحكم» في سوريا - الشرق الأوسط', 'isis', 'talk'),
    ('Syria arrests Islamic State commander linked to killing Americans, Jordanian pilot - FDD', 'isis', 'talk'),
    ('Syrian security force member killed in operation against Islamic State in Aleppo - Reuters', 'isis', None),
    ("Lebanese analyst says Barrack's moves aim to disarm Hezbollah and reshape Lebanon's politics - وكالة", None, None),
    ('3 smuggling attempts foiled along Syria-Lebanon border - ANHA', 'lebanon_border', 'talk'),
    ('In Syria’s Idlib, a Christmas mass signals a village’s comeback - Egyptian Gazette', None, None),
    ('Tom Barrack says Iraq’s future belongs to Iraqis as US backs Baghdad’s push for stability - Business Upturn', None, None),
]
for t, fid, tier in REAL:
    got = F.classify(F.headline(item(t)))
    if tier == 'not an act':
        check(t, got[1] in ('act', 'grave'), False)
    elif tier is None and fid:
        check(t, got[0], fid)
    elif fid is None:
        check(t, got[1] in ('act', 'grave'), False)
    else:
        check(t, got, (fid, tier))

# ── 2. What each red line looks like when it is crossed, and near misses ──
MADE = [
    ('Israeli airstrikes hit Syrian army barracks near Homs - Reuters', 'israel', 'grave'),
    ('Israel bombs Damascus after Suwayda clashes - BBC', 'israel', 'grave'),
    ('Israel strikes deal with Damascus on Hermon - Axios', 'israel', 'talk'),
    ('Israeli drone strike kills one in Quneitra - AFP', 'israel', 'act'),
    ('Syrian army enters Suwayda city - AP', 'suwayda', 'grave'),
    ('Seven killed in Suwayda fighting between Druze and government forces - AFP', 'suwayda', 'grave'),
    ('Two killed in clashes in Sweida countryside - AFP', 'suwayda', 'act'),
    ('Druze leaders reject talks with Damascus - AP', 'suwayda', 'talk'),
    ('Fears grow that fighting could return to Suwayda - Al Jazeera', 'suwayda', 'talk'),
    ('ISIS attack kills 11 Syrian soldiers in Deir ez-Zor - Rudaw', 'isis', 'grave'),
    ('ISIS attack kills Syrian soldier in Raqqa - Rudaw', 'isis', 'act'),
    ('Syrian forces kill six ISIS fighters in Badia raid - SANA', 'isis', 'talk'),
    ('ISIS prisoners escape in Hasakah prison break - AFP', 'isis', 'grave'),
    ('ISIS attack in Iraq kills six - AFP', None, None),
    ('Turkey launches ground operation in northeast Syria - Reuters', 'turkey', 'grave'),
    ('Turkish artillery shells villages near Kobani - ANHA', 'turkey', 'act'),
    ('Turkey masses troops on Syrian border - Al-Monitor', 'turkey', 'act'),
    ('Turkey could launch operation in Syria, Fidan warns - Reuters', 'turkey', 'talk'),
    ('Clashes erupt between Syrian army and Kurdish forces in Hasakah - Reuters', 'kurds', 'act'),
    ('Kurdish leaders declare autonomy in northeast Syria - Reuters', 'kurds', 'grave'),
    ('Kurdish parties call for a federal Syria - Rudaw', 'kurds', 'talk'),
    ('Syria wins recognition from Kurdish academics - X', None, None),
    ('Syrian army and Hezbollah exchange fire on Lebanon border - Naharnet', 'lebanon_border', 'act'),
    ('Syrian troops cross into Lebanon near Hermel - AFP', 'lebanon_border', 'grave'),
    ('Syria deploys more troops on Lebanon border to stop smuggling - The National', 'lebanon_border', 'talk'),
    ('Five Syrian soldiers killed in clash with Hezbollah at border - AP', 'lebanon_border', 'grave'),
    ('Israel strikes Hezbollah in south Lebanon - AFP', None, None),
    ('Ten years after the fall of Aleppo - BBC', None, None),
    ('Suwayda massacre anniversary marked in Paris: 1,000 killed - RFI', None, None),
    ('Syrian man killed in Berlin attack - DW', None, None),
    ('اشتباكات بين الحرس الوطني وقوات الأمن في السويداء - عنب بلدي', 'suwayda', 'act'),
    ('قوات الاحتلال تتوغل في ريف القنيطرة وتعتقل راعياً - سانا', 'israel', 'act'),
]
for t, fid, tier in MADE:
    got = F.classify(F.headline(item(t)))
    check(t, got if fid else (got[1] if got[1] in ('act', 'grave') else None), (fid, tier) if fid else None)


# ── 3. One outlet, two outlets, old stories, one story once ──
def st(items, fid):
    return F.line(F.read(items), fid).get('status')


A, B = MADE[0][0], 'Israel strikes Syrian army positions in Daraa - AP'
check('one outlet, grave: reported', st([item(A)], 'israel'), 'reported')
check('two outlets, grave: breached', st([item(A), item(B)], 'israel'), 'breached')
check('same outlet twice: reported', st([item(A), item('Israel strikes Syrian army positions in Daraa - Reuters')], 'israel'), 'reported')
check('two outlets, a raid: active', st([item(REAL[0][0]), item(REAL[3][0])], 'israel'), 'active')
check('older than a week: quiet', st([item(REAL[0][0], days=9), item(REAL[3][0], days=9)], 'israel'), 'quiet')
check('six days old still counts', st([item(REAL[0][0], days=6), item(REAL[3][0], days=6)], 'israel'), 'active')
undated = dict(item(REAL[0][0]), published='')
check('no date: does not count', st([undated], 'israel'), 'quiet')
check('re-dated outlet: does not count', st([item('Turkey launches ground operation in Syria - Yeni Safak English')], 'turkey'), 'quiet')
check('nothing at all: quiet, never a crash', [l['status'] for l in F.read([None, {}, {'title': None}])['lines']], ['quiet'] * 6)

week = F.read([item(t) for t, _, _ in REAL])
got = {l['id']: l['status'] for l in week['lines']}
print(week['top_line'])
check('this week', (got['israel'], got['turkey'], got['kurds'], got['lebanon_border']), ('active', 'quiet', 'quiet', 'talk'))
check('the top line says that quiet is not low risk', 'not a low risk' in F.read([])['top_line'], True)
check('six flashpoints, each with neighbors and a red line',
      all(l['neighbors'] and l['spark'] and l['now'] for l in week['lines']) and len(week['lines']) == 6, True)


# ── 4. The red lines need the event in a headline, from two outlets ──
def lines(items, **extra):
    base = {'actors': {}, 'flashpoints': F.read(items)}
    base.update(extra)
    return {r['id']: r['status'] for r in SI._score_red_lines(base)}


def art(*titles):
    return {'escalation_level': 2, 'statement_count': len(titles), 'top_articles': [item(t) for t in titles]}


loose = {'sdf': art('Kurdish parties call for a federal Syria - Rudaw', 'France hails recognition of Kurdish rights - RFI'),
         'hts': art('Building collapse in Aleppo kills two - SANA', 'Sharaa appointed new ministers - Reuters'),
         'israel': art('Israeli troops hold drill in Negev - Ynet')}
druze3 = [{'message': 'druze'}] * 5
check('loose words light no line', {k for k in lines([], actors=loose, druze_signals=druze3, hezbollah_nexus_count=4, syria_lebanon_count=2, foreign_fighter_count=1)}
      & {'kurdish_partition_declaration', 'hts_governance_collapse', 'israel_escalation_beyond_strikes', 'druze_armed_uprising',
         'iran_reentry_syria', 'syria_lebanon_pressure', 'foreign_fighter_integration', 'syria_lebanon_border'}, set())
check('one outlet: approaching', lines([item(MADE[4][0])]).get('druze_armed_uprising'), 'APPROACHING')
check('two outlets: breached', lines([item(MADE[4][0]), item(MADE[5][0])]).get('druze_armed_uprising'), 'BREACHED')
check('raids alone: approaching, not breached', lines([item(t) for t, _, _ in REAL]).get('israel_escalation_beyond_strikes'), 'APPROACHING')
check('border clash on two outlets of five dead', lines([item(MADE[25][0]), item(MADE[23][0])]).get('syria_lebanon_border'), 'BREACHED')
check('Turkey: an offensive on two outlets', lines([item(MADE[14][0]), item('Turkey launches ground offensive in northern Syria - BBC')]).get('turkish_major_offensive'), 'BREACHED')
check('collapse: one outlet approaching', lines([item('Syrian president killed in Damascus blast - Reuters')]).get('hts_governance_collapse'), 'APPROACHING')
check('collapse: two outlets breached', lines([item('Syrian president killed in Damascus blast - Reuters'), item('Sharaa assassinated - AP')]).get('hts_governance_collapse'), 'BREACHED')

# ── 5. The country level: off means no change; on means two outlets this week ──
on = F.USE_FOR_LEVEL
F.USE_FOR_LEVEL = False
check('off: nothing for the level', F.for_level(week)['level'], 0)
F.USE_FOR_LEVEL = True
check('on: raids on six outlets', (F.for_level(week)['level'], F.for_level(week)['vectors']), (3, {'israeli_strike': 3}))
check('on: one outlet does not count', F.for_level(F.read([item(MADE[0][0])]))['level'], 0)
check('on: a red line on two outlets', F.for_level(F.read([item(A), item(B)]))['level'], 4)
check('on: talk never counts', F.for_level(F.read([item(MADE[7][0]), item(MADE[20][0]), item(MADE[17][0]), item('Turkey may attack Syria - AP')]))['level'], 0)
F.USE_FOR_LEVEL = on

print()
print('ALL PASS' if not FAILS else '%d FAILED: %s' % (len(FAILS), '\n  '.join(FAILS)))
sys.exit(1 if FAILS else 0)
