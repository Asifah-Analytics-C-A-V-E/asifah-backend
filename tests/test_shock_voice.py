"""shock_voice.py on the five countries that were flagged on December 28, 2026. No call to a model.
Run: python tests/test_shock_voice.py"""
import copy
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import gpi_countries as G  # noqa: E402
import shock_voice as V  # noqa: E402

fails = []


def check(name, got, want=True):
    ok = got == want
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ': got %r, want %r' % (got, want)))
    if not ok:
        fails.append(name)


def item(c, name, region, article, day, ratio, last=None):
    return {'country': c, 'name': name, 'region': region, 'article': article, 'first_day': day, 'last_day': last or day,
            'peak_day': last or day, 'ratio': ratio, 'level': 4, 'text': 'fixed sentence'}


def payload(rows, **more):
    return dict(more, top_articles=[{'title': t, 'outlet': o, 'published': d + ':00+00:00',
                                     'url': ('https://t.me/x/%d' if o.startswith('Telegram') else 'https://example.org/%d') % i}
                                    for i, (d, o, t) in enumerate(rows)])


CUBA = item('cuba', 'Cuba', 'wha', 'Cuba', '2026-12-26', 10.2, '2026-12-27')
LEB = item('lebanon', 'Lebanon', 'me', 'Hezbollah', '2026-12-27', 4.3)
DRC = item('drc', 'DR Congo', 'africa', 'M23 campaign (2022\u2013present)', '2026-12-21', 4.7)
NIGER = item('niger', 'Niger', 'africa', 'Niger', '2026-12-21', 3.0)
SOM = item('somalia', 'Somalia', 'africa', 'Al-Shabaab (militant group)', '2026-12-25', 2.5)
P = {
    'cuba': payload([
        ('2026-12-24T16:10', 'Yahoo (es-us.noticias.yahoo.com)', 'Rusia se suma a China y pide a Estados Unidos poner fin a las amenazas contra Cuba'),
        ('2026-12-25T20:18', 'peri\u00f3dico cubano', 'China exige a EEUU detener las amenazas militares contra Cuba tras las advertencias de Trump'),
        ('2026-12-26T12:25', 'al jazeera (aljazeera.com)', 'As the US threatens Cuba, what are the possible scenarios?'),
        ('2026-12-27T16:26', 'infobae', 'La Caricom ofrece mediar entre Cuba y Estados Unidos ante el riesgo de una confrontaci\u00f3n militar regional - Infobae'),
        ('2026-12-27T19:24', 'icn diario', 'CARICOM alerta sobre una posible intervenci\u00f3n militar de EE.UU. en Cuba y ofrece mediar para evitar un conflicto'),
        ('2026-12-28T08:09', 'Marti Noticias (US-funded)', 'Estados Unidos ataca objetivos militares en Cuba - Mart\u00ed Noticias'),
        ('2026-12-28T09:07', 'DroneXL', 'U.S. Strikes Havana to Destroy Drones: What the Released Photos Show'),
        ('2026-12-28T10:42', 'Diario de Cuba (Dissident)', "EEUU lanza un 'ataque de precisi\u00f3n' en Cuba")],
        level_act={'at': 4, 'say': 'Two or more outlets report a US strike on Cuba. In Cuba, people are in danger and the government fights to survive.'}),
    'lebanon': payload([
        ('2026-12-26T14:03', 'Naharnet', 'Beirut airport suspends Sunday morning flights as Hezbollah supporters blockade roads - Naharnet'),
        ('2026-12-26T19:46', "L'Orient Today", "Hezbollah vows to continue protests after lifting airport road blockade for military chief's funeral"),
        ('2026-12-26T20:56', 'Naharnet', "Israel says struck Hezbollah 'chief of staff' south of Beirut - Naharnet"),
        ('2026-12-27T05:11', 'i24NEWS', 'Hezbollah Confirms Chief Of Staff Killed In Israeli Strike South Of Beirut - i24NEWS'),
        ('2026-12-27T23:31', 'Telegram @Middle_East_Spectator', 'BREAKING: Israeli airstrikes in Dahye, southern Beirut, Lebanon'),
        ('2026-12-28T01:09', 'Naharnet', "Israeli army says did not conduct 'any strikes overnight' in Beirut - Naharnet")]),
    'drc': payload([
        ('2026-12-20T12:00', 'SOS M\u00e9dias Burundi', 'RDC \u2013 Sud-Kivu : Sange tombe aux mains du FRN, le Burundi accus\u00e9'),
        ('2026-12-21T17:34', 'La Libre.be', "Violences dans l'est de la RDC - Les rebelles du FRN tentent de nouveau de prendre Uvira"),
        ('2026-12-21T18:06', 'Actualite.cd', 'RDC : alors que le FRN poursuit ses offensives vers Uvira, l\u2019ONU ouvre la voie \u00e0 une pr\u00e9sence de la MONUSCO au Sud-Kivu')]),
    'niger': payload([('2026-12-22T05:40', 'Africa Intelligence', 'Spotlight Algeria, Niger Oil dispute between Niamey and Beijing puts Algiers in a corner')]),
    'somalia': payload([
        ('2026-12-23T10:00', 'Dawan Africa', 'UN Experts Say Al Shabaab Took Part in Baidoa Attacks'),
        ('2026-12-25T17:00', 'Dawan Africa', "Opinion | Al-Shabaab's Scheme and the Illusions of Its Political Allies - Dawan Africa")]),
}


def sheet(it, page=None):
    then, since = V.split(it, V.reports(it, P[it['country']]))
    return V.pack(it, P[it['country']], then, since, page), then, since


# ── what counts as a report, and on which side of the jump ──
f, then, since = sheet(CUBA)
check('Cuba: the strike of December 28 is after the jump', (len(since), all('2026-12-28' in r['date'] for r in since)), (3, True))
check('Cuba: the threats are from the days of the jump', [r['day'] for r in f['reports_then']][-1], 'December 27')
check('an outlet reads as a reader knows it', [r['outlet'] for r in f['reports_then']][:3], ['Yahoo', 'Peri\u00f3dico Cubano', 'Infobae'])
check('the page text goes in, so that it is not repeated', f['already_on_this_page'][0].startswith('Two or more outlets'))
f_leb, then_leb, _ = sheet(LEB)
check('Lebanon: the false Telegram alert is out', any('Dahye' in r['title'] for r in then_leb), False)
check('DR Congo: French reports count', len(sheet(DRC)[1]), 3)
check('Somalia: an opinion piece is no report', [r['title'][:10] for r in sheet(SOM)[1]], ['UN Experts'])
day = {'countries': {'cuba': {'headline': {'title': 'Avistan frente a Cuba un buque de guerra', 'outlet': 'El Nuevo Herald', 'link': 'https://e.org/h', 'date': '2026-12-26T01:38:00+00:00'}}}}
check('the day record adds its headline', sum('buque' in r['title'] for r in V.reports(CUBA, P['cuba'], [day])), 1)
check('saved reports stay when the tracker forgets them', len(V.reports(CUBA, {}, saved=then)), len(then))
check('one outlet, two spellings', (V.outlet_key('Al Arabiya English'), V.outlet_key('dw.com')), (V.outlet_key('Al Arabiya'), V.outlet_key('DW')))
check('state media', [V.is_state(x) for x in ('Press TV', 'TASS', 'Reuters', 'Prensa Latina', 'Art News')], [True, True, False, True, False])

# ── the checks on a write-up ──
ids = {r['headline'][:12]: r['id'] for r in f['reports_then'] + f['reports_since']}
GOOD = {'explained': True, 'why': 'Cuba already has long power cuts, so a military conflict can make daily life much harder.',
        'what': [{'text': 'The United States threatened Cuba with military action, and on December 25 China demanded that the threats stop.', 'ids': ['b1', 'b2']},
                 {'text': 'On December 27, the Caribbean bloc CARICOM warned of a possible US military intervention.', 'ids': ['b3', 'b4']}],
        'since': 'The United States struck military targets in Cuba on December 28.', 'since_ids': ['s1', 's2', 's3'], 'before': 'US threats of military action',
        'clause': 'The United States threatened military action'}


def breaks(name, word, facts=f, base=GOOD, **change):
    o = dict(copy.deepcopy(base), **change)
    try:
        V.check(o, facts)
        check(name, 'passed', 'broken')
    except V.Broken as e:
        check(name, word in str(e) or str(e))


view = V.check(GOOD, f)
check('a good write-up passes', view['explained'])
two = GOOD['what'][1]
breaks('the later strike cannot be what happened', 'not in the list', what=[{'text': 'The United States struck Cuba on December 28.', 'ids': ['s1', 's2']}])
breaks('one outlet must be named', 'must name its outlet', what=[two, {'text': 'China demanded on December 25 that the threats stop.', 'ids': ['b2']}])
check('one outlet that is named passes', V.check(dict(GOOD, what=[two, {'text': 'Peri\u00f3dico Cubano reports that China demanded an end to the threats.', 'ids': ['b2']}]), f)['explained'])
breaks('one outlet alone does not explain', 'fewer than two outlets', what=[{'text': 'Yahoo reports a threat.', 'ids': ['b1']}])
breaks('no claim that an event made people read', 'made people read', why='The threats drove the surge in readers.')
breaks('no forecast', 'forecast', why='The conflict will spread to Florida.')
breaks('no level', 'contains', why='This can keep Cuba at L4.')
breaks('no invented number', 'number 40', why='A conflict can hurt 40 towns.')
breaks('no date without a report', 'December 22', what=[{'text': 'The United States threatened Cuba on December 22.', 'ids': ['b1', 'b2']}, two])
breaks('not the text that is on the page', 'already on the page', why='In Cuba, people are in danger and the government fights to survive.')
breaks('later news carries its date', 'date of the act', since='The United States struck Cuba.')
breaks('later news needs two outlets', 'two outlets', since_ids=['s1'])
breaks('English only', 'English', why='\u041a\u0440\u0438\u0437\u0438\u0441 can grow.')
f_som = sheet(SOM)[0]
none = {'explained': False, 'what': [], 'why': '', 'since': '', 'since_ids': [], 'clause': ''}
lead = dict(none, what=[{'text': 'One outlet, Dawan Africa, reported on December 23 that UN experts say Al-Shabaab took part in attacks in Baidoa.', 'ids': ['b1']}])
check('an unclear cause may name one lead', V.check(lead, f_som)['what'].startswith('One outlet, Dawan'))
breaks('but must name its outlet', 'must name it', f_som, none, what=[{'text': 'UN experts say Al-Shabaab took part in attacks.', 'ids': ['b1']}])
check('and never explains', V.check(dict(lead, why='It matters.', clause='x'), f_som)['why'], '')

# ── the second live texts, December 28 ──
pair = [{'text': 'China and other states demanded on December 25 and 26 that the US threats stop.', 'ids': ['b1', 'b2']}, two]
check('"December 25 and 26" is two dates, not the number 26', V.check(dict(GOOD, what=pair), f)['explained'])
breaks('and the second date needs its report too', 'December 22',
       what=[dict(pair[0], text='China demanded on December 25 and 22 that the US threats stop.'), two])
breaks('"December 25 and 12 people" stays a number', 'number 12', what=[dict(pair[0], text='China demanded an end to the threats on December 25 and 12 people protested.'), two])
row = lambda i, day, outlet, head: {'id': i, 'day': day, 'outlet': outlet, 'headline': head}
f_uv = dict(f, country='DR Congo', context=[], ripples=[], already_on_this_page=[], jump={'first_day': 'December 21', 'last_day': 'December 21', 'biggest_day': 'December 21'},
            reports_then=[row('b1', 'December 20', 'SOS M\u00e9dias Burundi', 'RDC : Sange tombe aux mains du FRN'),
                          row('b2', 'December 21', 'Actualite.cd', 'RDC : alors que le FRN poursuit ses offensives vers Uvira'),
                          row('b3', 'December 21', 'La Libre', 'Les rebelles du FRN tentent de nouveau de prendre Uvira')],
            reports_since=[row('s1', 'December 25', 'Le Monde', "Dans l'est de la RDC, les rebelles m\u00e8nent une nouvelle offensive vers Uvira"),
                           row('s2', 'December 25', 'Antigua News', 'DR Congo army accuses Rwandan troops of killing 12 civilians in Sange'),
                           row('s3', 'December 26', 'Jeune Afrique', 'RDC : offensive des rebelles sur Uvira'),
                           row('s4', 'December 27', 'Reuters', 'Rebels capture Uvira in eastern Congo'), row('s5', 'December 27', 'RFI', 'RDC : les rebelles prennent Uvira')])
UV = {'explained': True, 'what': [{'text': 'The FRN rebels advanced on Uvira on December 21.', 'ids': ['b2', 'b3']}], 'why': 'Fighting near Uvira can push more families over the border.',
      'since': 'Rebels launched a new offensive toward Uvira on December 25.', 'since_ids': ['s1', 's2'], 'before': 'a rebel advance on Uvira', 'clause': 'Rebels launched a new offensive'}
breaks('DR Congo: a report on another town does not confirm the place', 'only one outlet', f_uv, UV, since='Rebels captured Uvira on December 25.')
breaks('DR Congo: the same offensive is not a new event', 'already tell', f_uv, UV, since_ids=['s1', 's3'])
check('but the fall of the town is', V.check(dict(UV, since='Rebels captured Uvira on December 27.', since_ids=['s4', 's5']), f_uv)['clause'], 'Rebels captured Uvira on December 27')
v2 = V.check(UV, f_uv, True)
check('on the last try the weak later event is left out, not the text', (v2['since'], v2['clause'], v2['since_ids'], v2['before']), ('', 'The FRN rebels advanced on Uvira on December 21', [], ''))

# ── a later act that two outlets tell stays, when only one of them names the city ──
def act(country, since, *heads, then=None):
    """(the text of the first try or its reason, the later act on the last try, was an act left out)"""
    g = dict(f_uv, country=country, reports_since=[row('s%d' % (i + 1), 'December 28', o, h) for i, (o, h) in enumerate(heads)])
    o = dict(UV, since=since, since_ids=[r['id'] for r in g['reports_since']], why='The crisis can push more families over the border.')
    try:
        first = V.check(o, g)['since']
    except V.Broken as e:
        first = str(e)
    end = V.check(o, g, True)
    return first, end['since'], end.get('dropped', False), end['clause']


HAV = [('Reuters', 'US strikes Cuba military site'), ('CNN', 'Explosions as US hits Cuban base near Havana'), ('BBC', 'US strikes Cuba, Diaz-Canel vows response')]
got = act('Cuba', 'The United States struck a military site near Havana on December 28.', *HAV)
check('Havana on one outlet: the writer hears how to keep the strike', 'Write "Cuba" as the place' in got[0], True)
check('and on the last try code words the strike', got[1:], ('The United States struck Cuba on December 28.', False, 'The United States struck Cuba on December 28'))
check('"The U.S. Navy struck" is one sentence', act('Cuba', 'The U.S. Navy struck military sites in Cuba on December 28.', *HAV)[0], 'The US Navy struck military sites in Cuba on December 28.')
check('a text may end with the US', V._clean('Cuba blamed the U.S.'), 'Cuba blamed the US.')
check('the date may come first', act('Cuba', 'On December 28, the U.S. military carried out precision strikes near Havana.', *HAV)[1], 'The US military struck Cuba on December 28.')
BEI = [('Naharnet', 'Israel strikes Beirut'), ('Reuters', 'Israeli strike hits Beirut suburb Dahieh, killing Lebanon commander'), ('AFP', 'Israel strikes Lebanon capital')]
got = act('Lebanon', 'Israel struck Dahieh in Beirut on December 28.', *BEI)
check('Israel is an actor, Dahieh is the place', ('Dahieh' in got[0], 'names Israel' in got[0], got[1]), (True, False, 'Israel struck Lebanon on December 28.'))
check('a place that two outlets name passes', act('Lebanon', 'Israeli forces struck Beirut on December 28.', *BEI)[0], 'Israeli forces struck Beirut on December 28.')
for who in ('The Rwandan army', 'Turkish jets', 'French forces', 'Russia', 'Saudi Arabia', 'The Houthis'):
    check('no actor is read as a place: %s' % who, V._places('%s attacked targets in Uvira on December 28.' % who, f_uv), ['uvira'])
got = act('Cuba', 'The United States struck a military site near Havana on December 28.', ('CNN', 'US hits base near Havana, Cuba'), ('BBC', 'US could strike Cuba within days'))
check('one outlet and a threat: the strike is left out', got[1:3], ('', False))
got = act('Cuba', 'The United States struck a tanker near Havana on December 28.', ('CNN', 'US strikes tanker near Havana, Cuba'), ('BBC', 'US strikes tanker off Cuba'))
check('a ship at sea is not "struck Cuba"', got[1:3], ('', True))
got = act('Niger', 'Soldiers seized power in Niamey on December 28.', ('RFI', 'Niger: coup in Niamey'), ('Reuters', 'Niger army announces coup'))
check('a coup keeps its words, with the country as the place', got[1], 'Soldiers seized power in Niger on December 28.')
got = act('DR Congo', 'Rebels captured Goma on December 28.', ('RFI', 'Rebels capture Goma'), ('Reuters', 'DR Congo rebels capture Bukavu'))
check('two towns are two events', got[1:3], ('', True))
check('the same offensive again is no newer act that was left out', V.check(UV, f_uv, True).get('dropped'), False)

# ── what the page gets when the act is left out ──
late = [{'title': 'US strikes Havana', 'outlet': 'CNN', 'link': 'https://e.org/n', 'date': '2026-12-28T09:00:00+00:00'}]
check('the newer report', (V._newer(late)['outlet'], V._newer([dict(late[0], title='US could strike Havana')])), ('CNN', None))
rec = {'view': dict(V.check(UV, f_uv, True), dropped=True), 'article': 'Cuba', 'first_day': CUBA['first_day'], 'last_day': CUBA['last_day'], 'sources': [], 'newer': V._newer(late)}
new = dict(CUBA, new_day='2026-12-27')
out = V.attach({'active': [dict(new)]}, lambda k: rec)['active'][0]
check('it goes with the text, and the purple alert waits', (out['prose']['newer']['title'], out['alert_until']), ('US strikes Havana', None))
out = V.attach({'active': [out]}, lambda k: dict(rec, view=dict(rec['view'], dropped=False)))['active'][0]
check('the alert comes back with the next good text', out['alert_until'], '2026-12-30T00:00:00+00:00')

# ── the reason belongs to the event of the first sentence ──
LEB1 = "Israel struck south of Beirut on December 26, and Israel says it killed Hizballah's chief of staff."
LEB2 = 'Hizballah supporters blockaded roads to Beirut airport, and flights were suspended.'
STATE = 'Clashes between Hizballah supporters and the state can paralyse government and disrupt travel through Beirut, affecting civilians and neighbours.'
CUB1, CUB2 = 'The United States struck Cuba on December 28.', ['Russia, China and Iran back Cuba as US warships appear off its coast and US threats of military action grow.',
                                                              'China demands the US stop military threats against Cuba, and Brazil warns of a humanitarian tragedy if force is used.']
UV1 = 'The FRN rebels took Sange in South Kivu and moved toward the city of Uvira.'
for want, why, first, rest in [
        (False, STATE, LEB1, [LEB2]), (False, 'The road blockades raise the risk of a clash between Hizballah and the state.', LEB1, [LEB2]),
        (True, 'Israeli strikes on Hizballah figures can pull Lebanon further into open conflict.', LEB1, [LEB2]),
        (True, "The killing of Hizballah's top commander can bring a wider war with Israel.", LEB1, [LEB2]),
        (True, 'A crisis over Cuba can change migration routes and military posture across the Florida Straits and the Caribbean.', CUB1, CUB2),
        (True, 'A military confrontation can end the chance to restart the stalled talks between Washington and Havana.', CUB1, CUB2),
        (False, 'The support of Russia and China can harden the government in Havana.', CUB1, CUB2),
        (True, 'Fighting near Uvira and Sange can displace families and disrupt food and health services in the east.', UV1, []),
        (False, 'Cobalt from this region feeds battery supply chains, so any quota or price change there can reach car plants.', UV1, []),
        (False, 'Ebola cases in the war zone can spread to the neighbours.', UV1, [])]:
    check('the reason %s: %s' % ('fits' if want else 'is of another event', why[:60]), V._why_fits(why, first, rest), want)
breaks('Cuba: a reason of the reaction goes back', 'does not explain the event', f, GOOD, why='The support of Russia and China can harden the government in Havana.')
check('the short alert never pairs a headline with the reason of another event', V._why_for(STATE, LEB1, [LEB2]), LEB2 + ' ' + STATE)
check('and shows the headline alone when no sentence is its own', V._why_for('Cobalt from this region can cost more.', LEB1, [LEB2]).strip(), '')
check('a reason that fits stays as it is', V._why_for('The strike can start a wider war.', LEB1, [LEB2]), 'The strike can start a wider war.')
EXPL = [('Naharnet', 'Israeli army denies strikes after explosions near Beirut'), ('AFP', 'Hezbollah denies Israeli attack after blasts in Beirut'), ('Reuters', 'Israeli strikes reported in Beirut'),
        ('AP', 'Israel strikes Beirut, residents say')]
got = act('Lebanon', 'Israel struck Beirut on December 28.', *EXPL)
check('explosions that the parties call no attack are no strike', (got[0][:25], got[1:3]), ('other reports of that day', ('', False)))

# ── the third live texts, December 28 ──
DEN = [('Hindustan Times', "Fresh Israeli strikes reported in Beirut day after Hezbollah commander's killing"), ('Naharnet', "Israeli army says did not conduct 'any strikes overnight' in Beirut")]
got = act('Lebanon', 'Israel struck Beirut on December 28.', *DEN)
check('a denial is no second outlet, and the news of the jump may still open the alert', ('denies the act' in got[0], got[1:3]), (True, ('', False)))
got = act('Lebanon', 'Fresh Israeli strikes were reported in Beirut on December 28, though the Israeli army said it conducted no strikes overnight.', *DEN)
check('a dispute does not open the text', ('somebody denies' in got[0], got[1]), (True, ''))
check('one denial does not hide what many tell', act('Cuba', 'The United States struck a military site near Havana on December 28.', *HAV, ('AP', 'US denies that strikes hit a hospital in Cuba'))[1], 'The United States struck Cuba on December 28.')
for head in ('US hits Cuba with new sanctions', 'US hits Cuba with new tariffs', 'US strikes deal with Cuba on migrants'):
    got = act('Cuba', 'The United States struck a military site near Havana on December 28.', ('CNN', 'US hits base near Havana, Cuba'), ('BBC', head))
    check('no strike: %s' % head, got[1:3], ('', False))
breaks('the first sentence needs one event on two outlets', 'one event that two different outlets', f_uv, dict(UV, since='', since_ids=[], before=''),
       what=[{'text': 'SOS M\u00e9dias Burundi reports that Sange fell to the FRN rebels.', 'ids': ['b1']}, {'text': 'The FRN rebels advanced on Uvira on December 21.', 'ids': ['b2', 'b3']}])
breaks('an outlet does not accuse', 'An outlet only reports', f_uv, dict(UV, since='', since_ids=[], before=''),
       what=[UV['what'][0], {'text': 'The FRN took Sange, according to SOS M\u00e9dias Burundi, which accuses Burundi of support.', 'ids': ['b1']}])
ravid = dict(P['cuba'], top_articles=P['cuba']['top_articles'] + [{'title': 'US warship seen off Cuba', 'outlet': 'Ravid \u2014 Cuba', 'published': '2026-12-26T09:00:00+00:00', 'url': 'https://example.org/r'}])
check('the name of a saved search is no outlet', any('Ravid' in r['outlet'] for r in V.reports(CUBA, ravid)), False)
check('a saved text that a new rule bars is written again, a good one is not', [V._against_rules({'since': x, 'what': y}) for x, y in (
    ('Strikes were reported in Beirut, though the army said it conducted no strikes.', ''), ('', 'The FRN took Sange, according to SOS M\u00e9dias Burundi, which accuses Burundi.'),
    ('The United States struck Cuba on December 28.', 'China demanded an end to the threats.'))], [True, True, False])
steps = dict(UV, since='', since_ids=[], before='', what=[{'text': 'The FRN rebels took Sange in South Kivu and moved toward the city of Uvira.', 'ids': ['b1', 'b2']}])
check('two steps of one advance are one event', V.check(steps, f_uv)['explained'])
breaks('DR Congo: a reason about cobalt goes back', 'does not explain the event', f_uv, steps, why='Cobalt from this region feeds battery supply chains, and prices can rise.')
beirut = [{'title': 'Fresh Israeli strikes reported in Beirut', 'outlet': 'Hindustan Times', 'link': '', 'date': '2026-12-28T00:04:18+00:00'},
          {'title': "Israeli army says did not conduct 'any strikes overnight' in Beirut", 'outlet': 'Naharnet', 'link': '', 'date': '2026-12-28T01:09:00+00:00'}]
check('a denied report is no newer report', (V._newer(beirut), (V._newer(beirut[:1]) or {}).get('outlet')), (None, 'Hindustan Times'))
check('CNN keeps its capitals', V.outlet_words('cnn brasil'), 'CNN Brasil')

# ── the first live texts, December 28 ──
breaks('Cuba "not clear" goes back: outlets tell of US threats', 'tell of a threat or an act', f, none)
check('Niger and Somalia may stay "not clear"', (V.check(none, f_som)['explained'], len(V._heard(sheet(NIGER)[0]['reports_then']))), (False, 0))
check('the name is not doubled', V.check(dict(GOOD, since='', since_ids=[], before='', clause='Cuba: the United States threatened military action'), f)['clause'],
      'The United States threatened military action')
breaks('a text that is too long hears by how much', '"what" has 66 words in total. Write it with 40', what=[dict(GOOD['what'][0], text=' '.join(['The United States threatened Cuba and sent ships to the coast.'] * 6))])

# ── what the page gets ──
rec = {'view': view, 'article': 'Cuba', 'first_day': '2026-12-26', 'last_day': '2026-12-27', 'sources': []}
p = V.prose(CUBA, rec)
check('the newest confirmed event opens the text, then the cause of the jump, which came first', p['said'],
      'The United States struck military targets in Cuba on December 28. Readers had begun to look up Cuba two days before, after US threats of military action. ' + GOOD['why'])
check('the reader number is a sentence', p['readers'], 'On the busiest day, December 27, Cuba\u2019s Wikipedia page had about 10 times its usual readers.')
check('... and the last word stays', p['evidence'].endswith(V.CLOSING))
check('the lists open with the same event', p['clause'], 'The United States struck military targets in Cuba on December 28')
# The order must never turn around: the strike did not make people read two days before it.
for bad in ('the US strike', 'the strike on Havana', 'US strikes on December 28', 'an attack by the US', 'the news will spread'):
    v2 = V.check(dict(GOOD, before=bad), f)
    said = V.prose(CUBA, dict(rec, view=v2))['said']
    check('never "%s" as the cause' % bad, (v2['before'], 'two days before. The United States threatened Cuba' in said), ('', True))
check('a threat of an attack may be the cause', V.check(dict(GOOD, before='US threats of an attack'), f)['before'], 'US threats of an attack')
check('the date of the act is inside the jump: no claim about the order', V.prose(dict(CUBA, last_day='2026-12-28'), rec)['said'].startswith('The United States threatened Cuba'))
old = {k: x for k, x in view.items() if k != 'before'}
old['since'] = 'Later, on December 28, the United States struck military targets in Cuba.'
check('a text from the first version opens with the event too', V.prose(CUBA, dict(rec, view=old))['said'].startswith(
      'On December 28, the United States struck military targets in Cuba. Readers had begun to look up Cuba two days before. The United States threatened Cuba'))
check('a page on a group or a war', [V.readers(x) for x in (LEB, DRC, SOM)], [
      'On the busiest day, December 27, the Wikipedia page on Hizballah had about 4 times its usual readers.',
      'On the busiest day, December 21, the Wikipedia page on the M23 campaign had about 5 times its usual readers.',
      'On the busiest day, December 25, the Wikipedia page on Al-Shabaab had about 2.5 times its usual readers.'])
p = V.prose(CUBA, rec)
check('the parts for the short and the long read', (p['happened'], p['why'], p['led_up']), (rec['view']['since'], rec['view']['why'], rec['view']['what']))
p = V.prose(CUBA, dict(rec, view=dict(rec['view'], since='', before='')))
check('with no later event the first sentence is what happened, and nothing is left out', (p['happened'] in p['said'], p['happened'].endswith('.'), p['led_up']), (True, True, ''))
check('"not clear" has no parts', 'happened' in V.prose(CUBA, dict(rec, view=dict(none, what=''))), False)
check('a text for another jump is not shown', V.prose(dict(CUBA, first_day='2026-12-30'), rec), None)
check('a text whose later news now falls inside the jump is not shown',
      V.prose(dict(CUBA, last_day='2026-12-28'), dict(rec, sources=[{'date': '2026-12-28T08:09', 'since': True}])), None)

# ── a full read, with a stand-in for the model ──
G.read_days = lambda days: {}
now = datetime(2026, 12, 28, 14, tzinfo=timezone.utc)
calls = []


def run(answers, store, items, when=now):
    def ask(system, facts, schema=None, earlier=None):
        calls.append((facts.get('country', 'lead'), earlier and earlier[1]))
        if 'country' not in facts:
            return {g: 'The United States threatened Cuba, and Israel killed a Hizballah commander.' for g in facts}, {'in': 500, 'out': 40, 'usd': 0.00007}
        a = answers[facts['country']]
        return (a.pop(0) if isinstance(a, list) else a), {'in': 2500, 'out': 250, 'usd': 0.000375}
    out = {'active': [copy.deepcopy(x) for x in items]}
    return V.refresh(out, store.get, lambda k, v, t: store.__setitem__(k, v), when, ask)


# ── the writer's own words of December 28, 18:57 and 19:00 UTC, which were refused ──
ST = {'explained': True, 'why': "The strike on Hezbollah's chief of staff can raise the risk of wider fighting in Lebanon and tighten the pressure on the government.",
      'since': '', 'before': '', 'clause': 'Israel killed a Hezbollah military commander near Beirut', 'since_ids': [],
      'what': [{'text': "Israel said on December 26 that it struck Hezbollah's chief of staff south of Beirut.", 'ids': ['b3', 'b4']},
               {'text': 'i24NEWS reports that Hezbollah confirmed on December 27 that its chief of staff was killed in the strike.', 'ids': ['b4']}]}
check('a sentence may open with i24NEWS', len(V._sentences(V.check(ST, f_leb)['what'])), 2)
unnamed = dict(ST, what=[ST['what'][0], {'text': 'Hezbollah confirmed on December 27 that the chief of staff was killed in the strike.', 'ids': ['b4']}])
breaks('a second sentence on one outlet goes back once', 'must name its outlet', facts=f_leb, base=unnamed)
check('on the last try it is left out, and the first one stays', V.check(unnamed, f_leb, True)['what'], "Israel said on December 26 that it struck Hizballah's chief of staff south of Beirut.")
f_drc = sheet(DRC)[0]
CONGO = {'explained': True, 'why': 'The advance on Uvira can cut off food markets and displace more civilians.', 'since': 'Israel struck Beirut on December 28.', 'before': '', 'clause': '', 'since_ids': [],
         'what': [{'text': 'The FRN rebels took Sange in South Kivu and moved toward Uvira.', 'ids': ['b1', 'b2']}, {'text': "Uganda's military mission in Congo risks a clash with Rwanda.", 'ids': ['b3']}]}
got = V.check(CONGO, f_drc, True)
check('DR Congo: the advance stays, a stray event of another country and a lone second sentence go', (got['what'], got['since'], got['clause']),
      ('The FRN rebels took Sange in South Kivu and moved toward Uvira.', '', 'The FRN rebels took Sange in South Kivu and moved toward Uvira'))
try:
    V.check(dict(ST, what=[ST['what'][1], ST['what'][0]]), f_leb, True)
    got = 'passed'
except V.Broken:
    got = 'refused'
check('a bad first sentence is still refused', got, 'refused')

LEBANON = {'explained': True, 'what': [{'text': "Israel killed Hezbollah's chief of staff in a strike south of Beirut on December 26.", 'ids': ['b3', 'b4']}],
           'why': 'The strike raises the risk of a new war between Israel and Hezbollah.', 'since': '', 'since_ids': [],
           'clause': "Israel killed Hezbollah's chief of staff in a strike south of Beirut"}
store = {'rhetoric:%s:latest' % c: P[c] for c in P}
every = [CUBA, LEB, NIGER]
out = run({'Cuba': GOOD, 'Lebanon': LEBANON}, store, every)
check('no report from those days: no call, plain words', (out['active'][2]['prose']['said'], [c[0] for c in calls]),
      ('It is not clear yet why so many people read about Niger on December 21. The news reports that Asifah saved from those days do not explain it.', ['Cuba', 'Lebanon', 'lead']))
check('house spelling', 'Hizballah' in out['active'][1]['prose']['said'] and 'Hezbollah' not in out['active'][1]['prose']['said'])
check('an opening sentence for the world page, none for one country', sorted(out['leads']), ['all'])
second = copy.deepcopy(P['cuba'])
second['top_articles'] += [{'title': t, 'outlet': o, 'published': '2026-12-29T09:00:00+00:00', 'url': 'https://example.org/' + o}
                           for o, t in (('AP', 'US strikes Cuba a second time'), ('CNN', 'US launches new strikes on Cuba'))]
both = [V.fingerprint(CUBA, *V.split(CUBA, V.reports(CUBA, x)), x) for x in (P['cuba'], second)]
check('a new big event on a later day gets a new text', both[0] != both[1])
calls.clear()
run({}, store, every, now.replace(hour=20))
check('nothing changed: no call', calls, [])
kept = copy.deepcopy(store)
kept[V.VOICE_KEY % 'cuba']['view']['why'] = 'The support of Russia and China can harden the government in Havana.'
kept[V.VOICE_KEY % 'cuba'].pop('why_seen')
wrong = copy.deepcopy(kept)
run({'Cuba': GOOD}, kept, [CUBA])
check('a saved text with the reason of another event is written once more', (len(calls), kept[V.VOICE_KEY % 'cuba']['view']['why'] == GOOD['why']), (1, True))
calls.clear()
out = run({'Cuba': dict(GOOD, why='The threats drove the surge in readers.')}, wrong, [CUBA])
check('when that fails, the old text stays, and it is not asked for again', (len(calls), 'prose' in out['active'][0]), (2, True))
run({'Cuba': GOOD}, wrong, [CUBA])
check('(no third call)', len(calls), 2)
calls.clear()
kept = copy.deepcopy(store)
kept[V.VOICE_KEY % 'cuba']['newer'] = {'title': 'an older line'}
run({}, kept, [CUBA])
check('a text that stays gets the newer report of today, without a call', (calls, (kept[V.VOICE_KEY % 'cuba']['newer'] or {}).get('title') == 'an older line'), ([], False))
kept = copy.deepcopy(store)
kept[V.VOICE_KEY % 'cuba']['view']['since'] = 'Strikes were reported in Cuba on December 28, though the army denied them.'
out = run({'Cuba': none}, kept, [CUBA])
check('a barred text is asked for again, and is not shown when no better one comes', (len(calls), 'prose' in out['active'][0]), (2, False))
calls.clear()
later = copy.deepcopy(P['cuba'])
later['top_articles'].append({'title': 'Rusia condena el ataque de EEUU a Cuba', 'outlet': 'EFE', 'published': '2026-12-28T15:00:00+00:00', 'url': 'https://example.org/z'})
store['rhetoric:cuba:latest'] = later
run({}, store, every, now.replace(hour=21))
check('one more report on the same strike: no call', calls, [])
fresh = {'rhetoric:cuba:latest': P['cuba']}
bad = dict(GOOD, why='The threats drove the surge in readers.')
out = run({'Cuba': [bad, GOOD]}, fresh, [CUBA])
check('a broken text goes back once, with the reason', (len(calls), 'made people read' in calls[1][1], 'prose' in out['active'][0]), (2, True, True))
calls.clear()
fresh = {'rhetoric:cuba:latest': P['cuba']}
out = run({'Cuba': bad}, fresh, [CUBA])
check('broken twice: the fixed sentence stays', (len(calls), 'prose' in out['active'][0], out['active'][0]['text']), (2, False, 'fixed sentence'))
for _ in range(V.COUNTRY_CAP):
    run({'Cuba': bad}, fresh, [CUBA])
check('eight calls a day for one country, then none', len(calls), V.COUNTRY_CAP)
fresh = {'rhetoric:cuba:latest': P['cuba'], V.VOICE_KEY % 'cuba': {'view': dict(none, what=''), 'article': 'Cuba', 'first_day': '2026-12-26', 'last_day': '2026-12-27'}}
check('an old wrong "not clear" does not stay when no better text comes', 'prose' in run({'Cuba': none}, fresh, [CUBA])['active'][0], False)
calls.clear()
full = {'rhetoric:cuba:latest': P['cuba'], V.CALLS_KEY % ('all', '2026-12-28'): {'n': V.TOTAL_CAP}}
run({'Cuba': GOOD}, full, [CUBA])
check('the cap for all countries holds', calls, [])


def down(*a):
    raise RuntimeError('no key')


out = V.refresh({'active': [copy.deepcopy(CUBA)]}, store.get, lambda *a: None, now, down)
check('model down: the last valid text or the fixed sentence', out['active'][0]['text'], 'fixed sentence')
check('no flag, nothing to do', V.refresh({'active': []}, store.get, down, now, down), {'active': []})
check('the worst day stays under 3 cents', (V.TOTAL_CAP + V.LEAD_CAP) * (4000 * 0.10 + V.MAX_TOKENS * 0.50) / 1e6 < 0.03)

print('\n%d failed' % len(fails))
sys.exit(1 if fails else 0)
