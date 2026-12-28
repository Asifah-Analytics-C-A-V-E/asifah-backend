"""Run: python tests/test_war_rest.py. No network. The peace that ends a war is made by its two sides (war_floor.py).
The same file on every backend that has war_floor.py."""
import contextlib
import io
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with contextlib.redirect_stdout(io.StringIO()):
    import level_gate
    import war_floor as W

NOW = datetime.now(timezone.utc)
bad = 0


def check(name, ok, got=''):
    global bad
    bad += not ok
    print('   [%s] %s %s' % ('PASS' if ok else 'FAIL', name, '' if ok else got))


def art(title, outlet, when=None):
    return {'title': '%s - %s' % (title, outlet), 'source': outlet, 'outlet': outlet, 'url': 'https://%s/%d' % (outlet.lower().replace(' ', ''), abs(hash(title)) % 10 ** 8),
            'published': (when or NOW - timedelta(hours=5)).isoformat(), 'description': '', 'language': 'en', 'feed_type': 'rss'}


class Store(dict):
    def set_(self, k, v, ttl=None):
        self[k] = v
        return True


print('1. A peace between the two sides')
YES = {
    'mali': ['Mali and Algeria sign peace agreement with Tuareg rebels', 'Mali government and JNIM sign peace agreement as rebels in the north look on'],
    'burkina_faso': ['Burkina Faso junta and JNIM sign peace deal', "Burkina Faso : le gouvernement et le JNIM signent un accord de paix"],
    'niger': ['Niger: war between government and jihadists has ended', 'Niger junta signs peace agreement with jihadists', 'Ceasefire between Niger army and Islamic State fighters takes effect'],
    'drc': ['Congo signs peace deal with Rwanda-backed M23 rebels', 'Congo and M23 rebels sign peace agreement in Doha', 'DR Congo signs peace deal with M23', 'La RDC et le M23 signent un accord de paix', 'Ceasefire between Congo government and FRN takes effect'],
    'mozambique': ['Mozambique government signs peace deal with insurgents'],
    'somalia': ['Somali government and al-Shabaab sign peace agreement', 'Somalia, al-Shabaab agree to nationwide ceasefire'],
    'yemen': ["Yemen's government and Houthis sign peace agreement", "Yemen's warring sides sign peace deal", 'Yemen government, Houthis agree to permanent ceasefire'],
    'saudi_arabia': ['Saudi Arabia and Houthis sign peace agreement', 'Saudi-led coalition signs ceasefire with Houthis', 'Saudi-Houthi ceasefire takes effect', 'Oman says Saudi Arabia and Houthis agreed to ceasefire'],
    'israel': ['Israel and Hamas sign permanent ceasefire', 'Israel, Lebanon sign peace agreement', 'Israel and Iran agree to ceasefire', 'Trump announces ceasefire between Israel and Iran'],
    'lebanon': ['Israel and Lebanon sign peace agreement', 'Ceasefire between Israel and Hizballah takes effect', 'Trump announces Israel-Lebanon ceasefire', 'Israel, Hezbollah agree to ceasefire'],
    'iran': ['War between US and Iran ends', 'Trump says war is over as US and Iran sign peace agreement', 'US and Iran sign peace agreement', 'Iran, US agree to ceasefire', 'US-Iran ceasefire takes effect', "Les États-Unis et l'Iran signent un accord de paix", 'Pakistan-brokered ceasefire between Iran and the United States takes effect'],
    'pakistan': ['Pakistan and Afghanistan agree to ceasefire', 'Islamabad, Kabul sign peace agreement', 'Qatar says Pakistan, Afghan Taliban agreed to ceasefire'],
    'afghanistan': ['Afghanistan and Pakistan sign ceasefire in Doha'],
}
for k, heads in YES.items():
    for t in heads:
        check('%s: %s' % (k, t), W.peace_made(k, t))

print('2. Not that peace')
NO = {
    'mali': ['Mali and Algeria sign peace agreement as rebels look on', 'Mali and Algeria sign peace agreement on Tuareg rebels', 'Mali, Niger sign peace agreement after rebels attack'],
    'burkina_faso': ['Burkina Faso and Ivory Coast sign peace agreement', 'Mali government and JNIM sign peace deal', 'Village elders in Burkina Faso sign truce with JNIM', 'JNIM announces ceasefire in Burkina Faso'],
    'niger': ['Niger and Mali sign peace accord with rebels of Chad', "Niger signs peace deal with Chad's rebels", 'Niger army signs ceasefire with rebels in Mali', 'Niger and Benin sign peace deal after rebel attacks', 'Niger State government signs peace deal with bandits', 'Nigeria government and Boko Haram sign ceasefire', 'Niger : le JNIM annonce une trêve'],
    'drc': ['Congo and Rwanda sign peace agreement', 'Congo and Rwanda sign peace deal on M23 rebels', 'Rwanda, DR Congo sign peace agreement as M23 advances', 'M23 declares unilateral ceasefire in Congo', 'Congo, M23 sign framework for peace talks',
            "Congo's M23 and AFC sign peace pact", 'Congo and Uganda sign peace agreement despite rebels'],
    'mozambique': ['Mozambique government and Renamo sign peace agreement', 'Mozambique president and opposition sign peace deal', 'Mozambique, Tanzania sign agreement on insurgents'],
    'somalia': ['Somalia and Jubaland sign peace agreement', 'Somali government, opposition sign peace deal', 'Somalia and Ethiopia sign peace agreement as al-Shabaab attacks', 'Al-Shabaab announces ceasefire in Somalia for Eid'],
    'yemen': ['Saudi Arabia and Houthis sign peace agreement', 'Yemen tribes and Houthis sign local truce', "Yemen's Houthis declare ceasefire", 'Yemen government and southern separatists sign peace deal', 'Yemen: prisoner swap agreed by government and Houthis'],
    'saudi_arabia': ['Saudi Arabia and Iran sign peace agreement', 'Yemen government and Houthis sign peace agreement', 'Houthis announce ceasefire with Saudi Arabia', 'Saudi Arabia declares unilateral ceasefire in Yemen', 'Saudi Arabia, Pakistan sign defence pact as Houthis attack',
                     'Saudi Arabia hosts signing of Sudan peace agreement, Houthis condemn'],
    'israel': ['Netanyahu: the war in Gaza has ended, Hamas is defeated', 'Israel says war with Hamas is over', 'Israel and Syria sign peace agreement', 'Israel and Saudi Arabia sign peace agreement', 'US and Taliban sign peace agreement', 'Israel to sign ceasefire with Hamas', 'Israel, Hamas agree 72-hour ceasefire', 'Hamas announces ceasefire with Israel'],
    'lebanon': ['Israel says the war with Hizballah has ended', 'Lebanon and Syria sign ceasefire', 'Israel and Hamas sign ceasefire', 'Israel and Syria sign peace agreement as Lebanon waits', 'Lebanon army and Hizballah sign agreement', 'Israel violates ceasefire with Lebanon', 'Lebanon, Israel extend ceasefire talks'],
    'iran': ['Trump says Iran war ends when he decides', 'Trump says the Iran war is over', 'Trump claims war with Iran has ended', 'Trump: Iran war is over', 'Iran war is over, Trump tells reporters', 'US-Iran war is over \u2013 Trump',
             "Trump: 'The war with Iran is over'", 'Iran war ends when US leaves the Gulf', 'Iran war is over for US troops', 'US war powers vote on Iran ends in defeat', 'Iran war enters third year as US truce ends', 'Trump ends war with Iran', 'Iran and Pakistan sign peace agreement', 'US announces ceasefire between Israel and Hamas, Iran says', 'Iran and Israel agree to ceasefire', 'Trump announces ceasefire with Iran', 'US and Russia sign peace deal as Iran watches', 'US, Iran agree to 2-week ceasefire',
             'Iran ceasefire deal is near, US says', 'Iran and E3 sign agreement'],
    'pakistan': ['Pakistan and India agree to ceasefire', 'Pakistan signs peace deal with TTP', 'Pakistani Taliban and Pakistan agree to ceasefire', 'Pakistan, Afghanistan agree 48-hour ceasefire', 'Afghanistan and Iran sign peace agreement, Pakistan welcomes it',
                 'Pakistan and Afghanistan resume talks on ceasefire', 'US and Taliban signed peace deal in 2020, Pakistan recalls'],
    'afghanistan': ['Taliban and resistance front sign ceasefire', 'Afghanistan and Iran sign peace agreement', 'Afghan elders and Pakistan sign local ceasefire'],
}
for k, heads in NO.items():
    for t in heads:
        check('%s: %s' % (k, t), not W.peace_made(k, t))

print('3. Israel leaves Lebanon')
for t, want in (('Israel completes withdrawal from southern Lebanon', True), ('Last Israeli troops leave Lebanon', True), ('Israel withdraws from Lebanese village of Khiam', False), ('Israel begins withdrawal from southern Lebanon', False),
                ('Israel must leave Lebanon, says Aoun', False), ('Israel withdraws from five points in Lebanon', False), ('Israel refuses to leave Lebanon', False), ('Israel pulls out of southern Lebanon', True), ('Israeli strike in Lebanon leaves three dead', False)):
    check('%s: %s' % ('left' if want else 'not left', t), W.israel_left_lebanon(t) is want)

print('4. Every resting war: a quiet week, a failed scan, a peace, an attack')
FOE = {'burkina_faso': ('Burkina Faso government', 'JNIM'), 'niger': ('Niger government', 'jihadists'), 'drc': ('Congo', 'M23'), 'mozambique': ('Mozambique government', 'insurgents'), 'somalia': ('Somali government', 'al-Shabaab'),
       'yemen': ('Yemen government', 'Houthis'), 'saudi_arabia': ('Saudi Arabia', 'Houthis'), 'lebanon': ('Israel', 'Lebanon'), 'iran': ('US', 'Iran'), 'pakistan': ('Pakistan', 'Afghanistan'), 'afghanistan': ('Afghanistan', 'Pakistan'),
       'mali': ('Mali government', 'JNIM')}
ladder = {i: {'label': 'x%d' % i} for i in range(7)}


def result(level, scan='ok', state='current'):
    return {'theatre_level': level, 'theatre_label': 'x%d' % level, 'level_gate': {'raw_level': level, 'level': level, 'floor': None, 'floor_applied': False},
            'level_explainer': {'level': level, 'sentence': 'old', 'scan_health': {'scan': scan, 'state': state, 'note': 'No reading' if state == 'no_reading' else ''}}}


def deal(k, when):
    a, b = FOE[k]
    out = [art('%s and %s sign peace agreement' % (a, b), 'Reuters', when), art('%s, %s sign peace deal' % (a, b), 'AFP', when)]
    if k == 'lebanon':
        out += [art('Israel completes withdrawal from southern Lebanon', 'Reuters', when), art('Israel has withdrawn from Lebanon, army says', 'AFP', when)]
    return out


def many(k, days, first, later=(), at=None, level=0):
    st, r = Store(), None
    t0 = NOW - timedelta(days=days)
    for h in range(0, days * 24 + 1, 12):
        t = t0 + timedelta(hours=h)
        news = [art('School year ends in %s' % k, 'BBC', t)] + (first(t0) if h < 72 else [])
        if at is not None and at * 24 <= h < at * 24 + 48:
            news += list(later(t0 + timedelta(days=at)))
        r = W.hold(result(level), k, news, st.get, st.set_, ladder=ladder, now=t)
    return r


with contextlib.redirect_stdout(io.StringIO()):
    level_gate._redis_get, level_gate._redis_set = (lambda k: None), (lambda *a: True)
    rows = []
    for k in [k for k in W.RESTS if k != 'israel']:
        st = Store()
        quiet = W.hold(result(0), k, [art('Harvest starts', 'BBC')], st.get, st.set_, ladder=ladder)
        rows.append(('%s: a quiet week reads L3 and says why' % k, quiet['theatre_level'] == 3 and quiet['theatre_label'] == 'x3' and quiet['level_gate']['floor_applied'] and W.RESTS[k]['line'] in quiet['level_explainer']['sentence'], quiet))
        rows.append(('%s: an empty scan reads L3' % k, W.hold(result(0, 'failed'), k, [], st.get, st.set_)['theatre_level'] == 3, ''))
        gone = W.hold(result(0, 'failed', 'no_reading'), k, [], st.get, st.set_)
        rows.append(('%s: after 48 hours with no reading, L3 and no blank page' % k, gone['theatre_level'] == 3 and not gone['level_explainer']['scan_health']['note'], gone))
        for lv in (3, 4, 5):
            same = result(lv)
            rows.append(('%s: L%d stays L%d' % (k, lv, lv), W.hold(same, k, [], st.get, st.set_)['theatre_level'] == lv and not same['level_gate']['floor_applied'], same))
        rows.append(('%s: a peace, day 29: L3' % k, many(k, 29, lambda t: deal(k, t))['theatre_level'] == 3, ''))
        two = many(k, 31, lambda t: deal(k, t))
        rows.append(('%s: a peace and 30 quiet days: L2' % k, two['theatre_level'] == 2 and 'A peace has held for' in two['level_explainer']['sentence'], two.get('war_floor')))
        a, b = FOE[k]
        fight = lambda t: [art('%s attacks %s, 12 killed' % (b, a), 'Reuters', t), art('Fighting between %s and %s kills 12' % (a, b), 'AFP', t)]
        back = many(k, 40, lambda t: deal(k, t), fight, 20)
        rows.append(('%s: fighting on day 20 starts the count again: L3' % k, back['theatre_level'] == 3 and back['war_floor']['quiet_days'] < 25, back.get('war_floor')))
        rows.append(('%s: a tracker that reads L3 or more is not quiet' % k, many(k, 40, lambda t: deal(k, t), level=3)['war_floor']['quiet_days'] == 0, ''))
    # Lebanon: a peace alone is not enough while the troops stay
    leb = many('lebanon', 45, lambda t: deal('lebanon', t)[:2])
    rows.append(('lebanon: a peace, and Israeli troops stay: L3', leb['theatre_level'] == 3 and 'must also leave Lebanon' in leb['level_explainer']['sentence'], leb['level_explainer']))
    one = many('israel', 45, lambda t: [art('Israel and Hamas sign peace agreement', 'Reuters', t), art('Israel, Hamas sign peace deal', 'AFP', t)])
    rows.append(('israel: a peace with Hamas alone: L3', one['theatre_level'] == 3 and 'with Hamas is reported' in one['level_explainer']['sentence'] and 'Iran' in one['level_explainer']['sentence'], one['level_explainer']))
    al = lambda t: [art(h, o, t) for h in ('Israel and Hamas sign peace agreement', 'Israel and Lebanon sign peace agreement', 'Israel and Iran sign peace agreement') for o in ('Reuters', 'AFP')]
    rows.append(('israel: a peace in all three wars and 30 quiet days: L2', many('israel', 32, al)['theatre_level'] == 2, ''))
    solo = many('niger', 45, lambda t: [art('Niger government and jihadists sign peace agreement', 'Reuters', t)])
    rows.append(('one outlet reports a peace: L3', solo['theatre_level'] == 3 and not solo['war_floor']['truce_since'], solo['war_floor']))
    err = W.hold(result(0), 'niger', [], lambda k: 1 / 0, lambda *a: False)
    rows.append(('an error in the record: L3', err['theatre_level'] == 3, err))
    rows.append(('a country that is not at war stays as it is', W.hold(result(0), 'ghana', [], dict().get, lambda *a: True)['theatre_level'] == 0, ''))
    signed = many('niger', 20, lambda t: [art('Niger government and jihadists sign peace agreement', o, t) for o in ('Reuters', 'AFP')])
    say = signed['level_explainer']['sentence']
    rows.append(('a peace on record: the page does not say that the war goes on', signed['theatre_level'] == 3 and 'goes on' not in say and 'reported a peace deal in the war between the army and jihadist groups' in say, say))
    putin = {}
    rows.append(('russia, a failed scan while the war goes on: L4', W.hold(result(0), 'russia', [], putin.get, lambda *a: True)['theatre_level'] == 4, ''))
    putin['rhetoric:ukraine:latest'] = {'war_floor': {'floor': 3, 'truce_since': '2027-01-01T00:00:00+00:00', 'quiet_days': 9}}
    rows.append(("russia, when Ukraine's truce has held: L3", W.hold(result(0), 'russia', [], putin.get, lambda *a: True)['theatre_level'] == 3, ''))
    rows.append(('russia at L5 stays at L5', W.hold(result(5), 'russia', [], putin.get, lambda *a: True)['theatre_level'] == 5, ''))
    why = W.on_reason({'label': 'confrontation', 'lead': 'Niger is at L3, a confrontation posture.', 'reason': 'The level comes from news on trade.', 'source': 'Source: x', 'headline': 'x'}, quiet, 3)
    rows.append(('the regional reason names the war, not the top story of a quiet week', 'goes on' in why['text'] and 'trade' not in why['text'] and not why['headline'], why))
for r in rows:
    check(*r)

print('ALL PASS' if not bad else '%d FAILED' % bad)
sys.exit(bool(bad))
