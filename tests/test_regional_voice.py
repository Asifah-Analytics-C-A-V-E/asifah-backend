"""The regional text: the facts give the event, the checks hold the style, and a change is written up at any hour.
Run: python tests/test_regional_voice.py. No network, no AI call."""
import contextlib
import io
import json
import os
import re
import sys
import time
import types
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
sys.modules.setdefault('requests', types.ModuleType('requests'))
os.environ.pop('UPSTASH_REDIS_URL', None)
import gpi_voice
import regional_summaries_dec28 as F
import regional_voice as R
import voice_budget as B
import voice_levels as V

fails = 0
NOW = datetime(2026, 12, 28, 13, 40, tzinfo=timezone.utc)


def ok(what, good, more=''):
    global fails
    fails += not good
    print('[%s] %s%s' % ('PASS' if good else 'FAIL', what, '' if good else '   ' + str(more)[:600]))


def memory(region):
    then = F.levels_then(region)
    if region == 'asia':
        then['taiwan'] = 3
    return {t: {'level': F.THEATRES[region][t]['level'], 'prev': was if was != F.THEATRES[region][t]['level'] else None,
                'floor': was == F.THEATRES[region][t]['level'], 'since': (NOW - timedelta(hours=9)).isoformat()} for t, was in then.items()}


def packed(region):
    return R.pack(region, F.bluf(region), {}, memory(region), NOW)


# ── 1. the facts ────────────────────────────────────────────────────────
facts, meta = packed('wha')
cuba = facts['countries'][0]
ok('the writer gets the event behind the level', cuba['country'] == 'Cuba' and cuba['what_happened'] == ['Two or more outlets report a US strike on Cuba.'], cuba)
ok('... the move, and why it matters at three distances', 'from L3 to L4' in cuba['level_change'] and len(cuba['why_it_matters']) == 3, cuba)
ok('lines about the level rule are not news', 'rests at L4' not in str(facts) and 'does not change' not in str(facts))
eu, _ = packed('europe')
ok('a country with a subject only gets the reports behind it', eu['countries'][0]['topic'] and 'Object that hit Poland' in str(eu['countries'][0]['reports']), eu['countries'][0])
ok('Iran: the groups it backs set its level', 'Yemen, Lebanon and Iraq' in str([c for c in packed('me')[0]['countries'] if c['id'] == 'iran']))
ok('standing facts are kept apart from news', 'advanced chips' in str([c.get('background') for c in packed('asia')[0]['countries'] if c['id'] == 'taiwan']))

# ── 2. the checks: samples by the rules pass, the old texts do not ──────
SAMPLES = {
    'wha': {'headline': 'The US strikes Cuba, two or more outlets report',
            'so_what': 'Fuel and electricity were already short in Cuba, so damage is hard to repair. People who leave the island by sea usually reach Florida, Mexico or the Caribbean islands first. Cuba’s main partners are Russia and China, and each can choose between protest, aid and force.',
            'read': 'Cuba rose from L3 to L4, a coercion posture. In Haiti, gangs killed three soldiers, and violence drove thousands of people from their homes. Haiti is also at L4. In Colombia, more than one outlet reports a drone attack on the president. Colombia is at L3, a confrontation posture. Honduras rose from L2 to L3 after more than one outlet reported a mass killing. In Brazil, police stopped an armed plot against the federal government. Ten countries are at L2 or lower.',
            'watch': ['Whether more outlets report deaths or damage from the strike on Cuba', 'Whether Russia or China answers the strike with an act', 'Whether Haiti holds its vote']},
    'africa': {'headline': 'Armed men kill at least 30 civilians in Burkina Faso, and attackers kill 34 in Mozambique',
               'so_what': 'In Burkina Faso, attackers also abducted people in Ouagadougou, the capital, so the danger is not only in the east. Burkina Faso has fought such groups for years. The attacks also drive people over the borders to Togo and Benin.',
               'read': 'The war between the army of Sudan and the RSF militia goes on. The RSF pushed toward Blue Nile state this week, and Sudan is at L4, a coercion posture. In Mali, the army struck militant bases in the Ségou region, and fighting broke out in Bamako. Mali is also at L4. In Nigeria, armed men killed 24 to 25 people in Zamfara State. Fighting broke out in Uvira in DR Congo, which is also at L4. Nigeria is at L3, a confrontation posture. Somalia fell from L4 to L3. Six countries are at L2 or lower.',
               'watch': ['Whether the rebels in eastern DR Congo take Uvira', 'Whether the RSF militia enters Blue Nile state in Sudan', 'Whether attackers strike Ouagadougou again']},
    'asia': {'headline': 'China announces a sea operation near Taiwan, and Pakistan launches airstrikes in Afghanistan',
             'so_what': 'Taiwan makes most of the world’s advanced chips, so a blockade there would hit nearly every economy. It could also pull in the US and Japan. Beijing claims the island and has never ruled out force.',
             'read': 'The US opposes the Chinese operation east of Taiwan, Focus Taiwan reports. Taiwan rose from L3 to L4, a coercion posture, and China is at the same level. France 24 reports that the Pakistani airstrikes killed several people. Pakistan and Afghanistan are at L4 too. Chinese ships also used a water cannon on a Philippine ship. The Philippines rose from L2 to L3, a confrontation posture. Six countries are at L2 or lower.',
             'watch': ['Whether China sends more ships to the sea east of Taiwan', 'Whether Pakistan and the Taliban strike each other again', 'Whether the US and Japan answer the operation near Taiwan together']},
    'europe': {'headline': 'Investigators say that a likely Russian attack drone hit Poland',
               'so_what': 'Poland is the main route for aid to Ukraine, and Russian drones and sabotage aim to wear down its support. Each object that crosses into a NATO country also tests how the alliance treats its airspace.',
               'read': 'Poland is at L4, a coercion posture, and it vows a response, one news site reports. In Finland, President Stubb says that an object shot down by Finland was “highly likely” a Russian cruise missile, Yle News reports. Finland is at L3, a confrontation posture. Romania rose from L2 to L3 on news of Russian sabotage plots. The war in Ukraine goes on, and President Zelensky warns that Russia prepares an attack with about 70 missiles. Twelve countries are at L2 or lower.',
               'watch': ['Whether Poland and NATO agree on an answer to the drone', 'Whether Russia fires the missiles that Ukraine expects', 'Whether another object crosses into Finland or Romania']},
    'me': {'headline': 'Drones from Iraq and missiles from Iran target Kuwait, the fourth attack in 30 days',
           'so_what': 'Homes, the airport and oil sites in Kuwait are within reach of both. The US has troops there, and its choice is between more defenses, a strike back or a deal. Kuwait sends all of its oil through the Strait of Hormuz, so buyers of its fuel in Europe also depend on what happens next.',
           'read': 'Kuwait is at L4, a coercion posture. In Saudi Arabia, CNN and the BBC report that a Houthi missile killed two women in the Riyadh region. Saudi Arabia is also at L4. Yemen, the base of the Houthis, is at L5, an active conflict posture. In Iraq, a US strike killed three Iranians and a militia commander, NBC News reports, and Baghdad did not approve it. Qatar accuses Iran of an attack on a gas tanker, the third this month. In Lebanon, the news is about rocket fire and air strikes. Libya, Oman and the UAE are quiet.',
           'watch': ['Whether Kuwait or the US answers the attacks with force', 'Whether Houthi missiles hit Saudi cities again', 'Whether another gas tanker is hit on its way from Qatar']},
}
for region, view in SAMPLES.items():
    v, hard, soft = R.check(dict(view), packed(region)[0])
    ok('%s: a text by the rules passes every check' % region, not hard and not soft, hard + soft)

OLD = {   # what the pages showed on Dec 28 at 8:31 AM ET
    'asia': {'headline': "Taiwan's pressure level rose to high (L4) as Pakistan's Afghan border tension added a second high-pressure front.",
             'so_what': 'Asia-Pacific is carrying two separate high-pressure fronts, one around Taiwan and one on the Pakistan-Afghanistan border, and the Taiwan front just worsened. Commentators are quieter than usual on China and Taiwan, so the conversation is running behind the score.',
             'read': "Its drivers are composite pressure and inbound pressure from China's military.", 'watch': ['What the PLA does']},
    'wha': {'headline': 'Cuba and Haiti are at the highest level in the Western Hemisphere now: L4, coercion',
            'so_what': 'Cuba is now at L4 (coercion), up from L3.',
            'read': 'Current levels. L4, coercion: Cuba and Haiti. L3, confrontation: Argentina, Brazil, Colombia and Honduras.', 'watch': []},
}
for region, view in OLD.items():
    _, hard, _s = R.check(view, packed(region)[0])
    ok('%s: the text of this morning is refused (%d reasons)' % (region, len(hard)), len(hard) >= 3, hard)


def broken(change, region='wha'):
    return ' | '.join(R.check(dict(SAMPLES[region], **change), packed(region)[0])[1])


ok('refused: a wrong level', 'wrong level' in broken({'read': SAMPLES['wha']['read'].replace('Haiti is also at L4', 'Haiti is also at L5')}))
ok('refused: a number that no fact gives', 'the number 80' in broken({'so_what': 'The strike killed 80 people in Cuba. Fuel was already short there.'}))
ok('refused: a forecast', 'forecast' in broken({'so_what': 'Russia will answer with force. Fuel was already short in Cuba.'}))
ok('refused: a headline that does not name the place of the main event', 'does not name' in broken({'headline': 'Bolivia sees roadblocks this week'}))
# December 28, 11:12 AM: the first texts by these rules were refused on the server. The log kept the reason and not the text,
# so each case here is built from its reason. (From now on the log keeps the text too.)
unread = SAMPLES['asia']['read'].replace('Six countries are', 'Asifah could not read the newest reports on India. Six countries are')
ok('Asia, refused for "could not read": it says what Asifah could not read, and that is a fact', not broken({'read': unread}, 'asia'), broken({'read': unread}, 'asia'))
ok('... "could spread" and "might not hold" are still guesses', 'guesses' in broken({'read': unread + ' The fight could reach Kabul.'}, 'asia') and 'guesses' in broken({'read': unread + ' The border might not hold.'}, 'asia'))
MANY = ('Drones from Iraq hit Kuwait. Kuwait is at L4, a coercion posture. In Saudi Arabia, CNN reports that a Houthi missile killed two women in the Riyadh region. Saudi Arabia is also at L4. '
        'In Iraq, a US strike killed three Iranians. Iraq is also at L4. In Lebanon, the news is about rocket fire and air strikes. Lebanon is also at L4. Qatar accuses Iran of an attack on a gas tanker. '
        'Qatar is also at L4. In Israel, the news is about plans to strike. Israel is at L3, a confrontation posture. In Syria, the news is about Israel. Syria is also at L3. '
        'Yemen, the base of the Houthis, is at L5, an active conflict posture. Egypt is also at L3. Libya, Oman and the UAE are quiet.')
got = R.check(dict(SAMPLES['me'], read=MANY), packed('me')[0])
ok('Middle East, refused as "a list of levels": nine levels, and an event before nearly each one', not got[1] and any('gives 9 levels' in x for x in got[2]), got[1:])
ok('... and so is "Iran could not hold the strait"', 'guesses' in broken({'read': unread + ' Iran could not hold the strait.'}, 'asia'))
ok('... a bare list of levels is still refused', 'list of levels' in broken({'read': 'Kuwait is at L4 and Iraq is at L4. Qatar is at L4 and Yemen is at L5. Syria is at L3 and Egypt is at L3. Libya is quiet.'}, 'me'))

# A sentence that still breaks a rule after the second try goes, and the rest stays.
facts_me = packed('me')[0]
bad = dict(SAMPLES['me'], read=SAMPLES['me']['read'] + ' Iran will answer soon. The strike killed 95 people in Iraq.', watch=SAMPLES['me']['watch'][:2] + ['Whether the red line in Yemen holds'])
got = R.repair(R.check(bad, facts_me)[0], facts_me)
ok('code takes out a forecast, a number without a source and a banned word, and nothing else', got and got['read'] == SAMPLES['me']['read'] and got['watch'] == SAMPLES['me']['watch'][:2], got)
got = R.repair(R.check(dict(SAMPLES['wha'], headline='Cuba is at the highest level, L4'), packed('wha')[0])[0], packed('wha')[0])
ok('a headline without the event gets the tracker’s own sentence', got and got['headline'] == 'Two or more outlets report a US strike on Cuba', got)
ok('a text that is broken all through stays out', R.repair(R.check(OLD['asia'], packed('asia')[0])[0], packed('asia')[0]) is None or 'pressure' not in str(R.repair(R.check(OLD['asia'], packed('asia')[0])[0], packed('asia')[0])))

# December 28, 11:56 AM: the first live texts by the rules, checked against their reports. Word for word from the server log.
LIVE_ME = [
    {'headline': 'A US strike killed three Iranians and a militia commander in Iraq',
     'so_what': 'Iraq condemns the strike, because it says Baghdad did not approve it. US troops left Iraq in September 2026, but Washington still targets the Iran-backed militias there. Iran backs these militias, so Iraq now sits between the two. Kuwait has been attacked four times in 30 days, and it reserves the right to respond to drones launched from Iraq.',
     'read': 'Iraq rose from L2 to L4, a coercion posture, on December 27, after the strike. Qatar also rose to L4, from L3. Qatar accuses Iran of a hostile act after a third LNG tanker was hit this month, and Nakilat is assessing the damage. In Saudi Arabia, officials say a Houthi missile killed two women in Riyadh after an interception, and Saudi Arabia also intercepted Houthi drones after a Jeddah power station attack. Saudi Arabia is also at L4, and Yemen stays at L5, active conflict. Lebanon rose from L3 to L4 on December 26, and Hizballah says a chemical reaction, not an Israeli strike, caused a Beirut factory fire. Libya, Oman and the UAE stay quiet.',
     'watch': ["Whether Iraq's government acts against the US or the militias after the strike that killed three Iranians", 'Whether another LNG tanker is hit near Qatar after the third attack this month', 'Whether Kuwait answers the drone attacks launched from Iraq']},
    {'headline': 'A US strike killed three Iranians and a senior militia commander in Iraq, and Qatar accuses Iran of hitting an LNG tanker',
     'so_what': 'Iraq says Baghdad did not approve the US strike, which puts the Iraqi government between Washington and the Iran-backed militias. Qatar says a third LNG carrier was hit this month, and OilPrice.com reports that its gas export disruptions will drag into 2027. Kuwait, Saudi Arabia and Yemen also face attacks.',
     'read': 'Iraq rose from L2 to L4 on December 27, a coercion posture, after the US strike. Qatar also rose to L4 after Qatar accused Iran of a hostile act against an LNG tanker. Lebanon rose from L3 to L4 on December 26, and Hizballah claims a chemical reaction, not an Israeli strike, caused a Beirut factory fire. Kuwait is also at L4 after four attacks in 30 days, and Kuwait reserves the right to respond to drone attacks launched from Iraq. Saudi Arabia is also at L4. Two women died in Riyadh from an intercepted Houthi missile, Saudi Arabia says. Yemen stays at L5 as active conflict continues. Iran and Syria rose to L3, Egypt rose to L3, and Israel fell to L3. Libya, Oman and the UAE stay at L2 or lower.',
     'watch': ["Whether Iraq's government answers the US strike with action against Washington or against the militias in Iraq", 'Whether another LNG tanker is hit near Qatar after the third attack this month', 'Whether Kuwait acts on its stated right to respond to drone attacks launched from Iraq']}]


def sheet_of(region, leads, **levels):
    """The fact sheet of this morning with the country and the moves of the live hour."""
    f = json.loads(json.dumps(packed(region)[0]))
    f['countries'].sort(key=lambda c: c['id'] not in leads)
    f['live'] = ['third LNG carrier, 2027, December 26 and 27, September 2026, four attacks in 30 days, three Iranians', 'reserves right to respond']
    for c in f['countries']:
        if c['id'] in levels:
            c['was'] = levels[c['id']]
        c['reports'] = (c.get('reports') or []) + [{'outlet': 'Roya News English', 'headline': 'Kuwait reserves right to respond, and Iraq condemns U.S. strike that killed 3 Iranians'}]
    return f


me_now = sheet_of('me', ['iraq'], iraq=2, qatar=3, lebanon=3)
first, second = (R.check(x, me_now) for x in LIVE_ME)
ok('a move from L2 to L4 is one level, not two', not any('list of levels' in x for x in first[1]), first[1])
answers_, asked = [json.loads(json.dumps(x)) for x in LIVE_ME], []


def two_drafts(facts, system=None, validate=None, earlier=None, **kw):
    asked.append(earlier)
    return validate(answers_.pop(0)), {'input_tokens': 1, 'output_tokens': 1, 'est_cost_usd': 0.01}


real_call, R._gv._call_claude = R._gv._call_claude, two_drafts
with contextlib.redirect_stdout(io.StringIO()):
    got = R._ask(me_now)[0]
R._gv._call_claude = real_call
text = ' '.join([got['headline'], got['so_what'], got['read']])
ok('two drafts that both break a rule: the headline is one that the writer wrote, with who did it', got['headline'] == LIVE_ME[0]['headline'], got)
ok('... and no country at L4 or L5 is lost, nor one at L3', all(x in text for x in ('Lebanon', 'Yemen', 'Kuwait', 'Qatar', 'Saudi Arabia', 'Egypt', 'Israel', 'Iran', 'Syria')), got)
ok('... and a long sentence with the news is split, not lost', 'killed two women in Riyadh after an interception. Saudi Arabia also intercepted Houthi drones' in got['read'], got['read'])
ok('... and the only L5 says who strikes whom', 'In Yemen, the news is about Houthi strikes on Saudi Arabia.' in got['read'], got['read'])
ok('... and the finished text passes every hard rule', not R.check(got, me_now)[1], R.check(got, me_now)[1])
bare = R.complete(R.check(dict(SAMPLES['me'], read='Kuwait is at L4, a coercion posture. In Saudi Arabia, CNN reports that a Houthi missile killed two women. Libya, Oman and the UAE are quiet.'), facts_me)[0], facts_me)
ok('code adds what the writer left out, before the last sentence', 'In Lebanon, the news is about' in bare['read'] and 'Yemen is at L5, an active conflict posture.' in bare['read']
   and bare['read'].endswith('Libya, Oman and the UAE are quiet.') and not R.check(bare, facts_me)[1], (bare, R.check(bare, facts_me)[1]))
ok('... three countries in a sentence at most', bare['read'].count('L3') == 2 and 'also at L3.' in bare['read'], bare['read'])
asia_ = SAMPLES['asia']['read']
got = R.check(dict(SAMPLES['asia'], read=asia_ + ' Vietnam and India stay quiet, and all countries were read. Asifah read all countries this week.'), packed('asia')[0])
ok('how many countries Asifah read is not news: code takes it out', 'were read' not in got[0]['read'] and 'Asifah read' not in got[0]['read'], got[0]['read'])
ok('refused: "quiet" for a country at L2', any('Vietnam quiet' in x for x in got[1]) and not any('India quiet' in x for x in got[1]), got[1])
ok('refused: a cause for a level that fell', 'why a level fell' in broken({'read': asia_ + ' Japan fell from L3 to L2 after China and Japan traded protests.'}, 'asia'))
ok('refused: a level for "it"', 'to "it"' in broken({'watch': ['Whether the US makes a second strike on Cuba, which would make it L4']}))
ok('refused: "candidate" when no report says it', 'candidate' in broken({'read': SAMPLES['wha']['read'].replace('attack on the president', 'attack on a presidential candidate')}))
ok('a list with ", and" is not split', R._split_long('Russia says that talks go on with the envoys of France, Germany, Italy, Spain, Poland, Norway, Sweden, Denmark, Finland, Austria, Greece, and Canada and Mexico in one hall.').count('.') == 1)
soft_ = lambda change, region: ' | '.join(R.check(dict(SAMPLES[region], **change), packed(region)[0])[2])
ok('sent back: "so_what" that moves to another country', 'leaves the event' in soft_({'so_what': SAMPLES['africa']['so_what'] + ' In Somalia, landmine blasts killed a soldier.'}, 'africa'))
ok('... a reaction to the event may name other countries', 'leaves the event' not in soft_({'so_what': 'Brazil and Colombia condemn the strike. Fuel was already short in Cuba.'}, 'wha'))
ok('sent back: "active conflict continues" for the only L5', 'Say who attacks whom' in soft_({'read': SAMPLES['me']['read'] + ' Yemen stays at L5 as active conflict continues.'}, 'me'))
ok('no fact sheet counts outlets', V.happened('iraq', {'reason': 'A US strike hit Iraq without Baghdad\u2019s approval, and 2 outlets report it. The newest report is from December 26.'})['acts'] == ['A US strike hit Iraq without Baghdad\u2019s approval.'],
   V.happened('iraq', {'reason': 'A US strike hit Iraq without Baghdad\u2019s approval, and 2 outlets report it.'}))
ok('... but one outlet is a caution, and it stays', V.happened('haiti', {'reason': 'Gangs killed three soldiers, and one outlet reports it.'})['acts'] == ['Gangs killed three soldiers, and one outlet reports it.'])
import iraq_hold
SAY = iraq_hold.SAY['strike']
ok('Iraq: the report that the page quotes says who struck', iraq_hold.with_striker(SAY, 'Iraq condemns U.S. strike that killed 3 Iranians and senior militia commander').startswith('a US strike hit Iraq'))
ok('... and without a name it stays a foreign strike', iraq_hold.with_striker(SAY, 'Strike near Erbil kills three') == SAY and iraq_hold.with_striker(SAY, 'Turkish airstrikes hit Duhok').startswith('a Turkish strike'))

# December 28, 1:03 PM: the second round. The Asia-Pacific draft is from the server log.
LIVE_ASIA = {'headline': 'China announced a sea operation near Taiwan, and Pakistan struck Afghanistan with airstrikes',
             'so_what': "Taiwan makes most of the world's advanced chips, so a blockade would hit nearly every economy and could pull in the US and Japan. Beijing claims Taiwan and has never ruled out force.",
             'read': "Focus Taiwan Cross-Strait reports that the US opposes China's maritime operations east of Taiwan. Taiwan rose from L3 to L4, a coercion posture, after China announced the operation, and China is also at L4. "
                     "In Afghanistan, Pakistan launched airstrikes and the Taliban say they struck back. FDD's Long War Journal reports this is the second exchange of airstrikes this month. Afghanistan and Pakistan are also at L4. "
                     'The Philippines rose from L2 to L3 after Chinese ships used a water cannon on a Philippine ship. The Manila Standard says one Chinese ship sideswiped it.',
             'watch': ['Whether Pakistan and the Taliban trade more airstrikes inside Afghanistan']}
asia_now = packed('asia')[0]
got = R.check(LIVE_ASIA, asia_now)
ok('one move and one level in a sentence is no list', not got[1], got[1])
cut = dict(got[0], read=got[0]['read'].replace(' Taiwan rose from L3 to L4, a coercion posture, after China announced the operation, and China is also at L4.', ''))
done_ = R.complete(cut, asia_now)['read']
ok('when a sentence goes, the next country is no longer "also" at that level', 'Afghanistan and Pakistan are at L4, a coercion posture.' in done_, done_)
ok('... and a country that is named without its level gets it', re.search('(China and Taiwan|Taiwan and China) are also at L4', done_), done_)
whole = R.complete(got[0], asia_now)['read']
ok('a text with every level stays as it is', whole == got[0]['read'], whole)
ok('refused: our own checklist as news', 'checklist' in broken({'so_what': SAMPLES['wha']['so_what'] + ' The checklist for Cuba tracks the steps that came before the raid.'}))
ok('refused: "so_what" about the level', 'speaks of a level' in broken({'so_what': SAMPLES['europe']['so_what'] + " Poland's level rose because of this incident."}, 'europe'))
ok('sent back: a level that rose "after one news site reported" it', 'rose after a report' in soft_({'read': SAMPLES['europe']['read'].replace('Poland is at L4, a coercion posture', 'Poland rose from L3 to L4, a coercion posture, after one news site reported the drone')}, 'europe'))
ok('sent back: "so_what" that tells of the second event', 'leaves the event' in soft_({'so_what': SAMPLES['asia']['so_what'] + ' In Afghanistan, the Taliban say they struck back.'}, 'asia'))
own = [{'theatre': 'lebanon', 'priority': 13, 'long_text': 'Israel struck targets in Lebanon this week. Strikes and rockets L4, ground L1, cross-border L2.'}]
ok('Lebanon: the act in its own signal reaches the writer, not only the subject', R._saved_act('lebanon', own) == 'Israel struck targets in Lebanon this week.')
ok('... and a line about levels, or about another country, never does', R._saved_act('lebanon', [{'long_text': 'Strikes and rockets hit L4 in Lebanon this week.'}]) == '' and R._saved_act('lebanon', [{'long_text': 'Israel struck Gaza this week.'}]) == '')

ok('refused: a list of countries by level', 'by level' in broken({'read': 'Argentina, Brazil, Colombia and Honduras are at L3. ' + SAMPLES['wha']['read']}))

for words, region in [('The US must add air defenses or hit back.', 'me'), ('Washington should respond to Cuba now.', 'wha'), ('Baghdad has to answer for it.', 'me'),
                      ('Florida, Mexico and the Caribbean prepare for refugees.', 'wha'), ('Russia could respond and may send ships.', 'wha')]:
    got = broken({'so_what': SAMPLES[region]['so_what'] + ' ' + words}, region)
    ok('refused: "%s"' % words, any(x in got for x in ('says what someone', 'as news', 'guesses')), got)
quote = SAMPLES['wha']['read'].replace('In Brazil, police', 'In London, an MP says that the UK “should condemn” the strike. In Brazil, police')
ok('a quote that names its speaker may say it', not broken({'read': quote}), broken({'read': quote}))
ok('a guess that the facts make may stay', not broken({}, 'asia') and 'could also pull in' in SAMPLES['asia']['so_what'])
old = {'reason': 'Two or more outlets report a US strike on Cuba. In the region, Florida must take people in. In the world, Cuba has partners.'}
ok('a saved line that gives a government orders never reaches the writer', V.happened('cuba', old)['why'] == ['In the world, Cuba has partners.'], V.happened('cuba', old))

# ── 3. the text built by code never is a list of levels ─────────────────
for region in F.THEATRES:
    V._rget = lambda k, b=F.bluf(region): b if k.endswith('regional_bluf') else None
    names = ' '.join(V._name(t) for t in F.THEN[region])
    rec = {'generated_at': '2026-12-28T08:00:00+00:00', 'needs_short_read': True, 'levels_at_write': F.levels_then(region),
           'view': {'headline': names, 'so_what': 'x', 'read': 'y', 'watch': []}}
    out = V.current_region(region, rec)['view']
    text = ' '.join([out['headline'], out['so_what'], out['read']])
    ok('%s: the short read names the event first' % region, 'highest level' not in text and 'Current levels' not in text and 'scheduled update' not in text
       and 'does not change' not in text and len(V.sentences(out['read'])) >= 3, text)
V._rget = lambda k: F.bluf('wha') if k.endswith('regional_bluf') else None
ok('Western Hemisphere: "%s"' % V.current_region('wha', dict(rec, levels_at_write=F.levels_then('wha'), view={'headline': 'Cuba', 'so_what': 'x', 'read': 'y'}))['view']['headline'],
   V.current_region('wha', dict(rec, levels_at_write=F.levels_then('wha'), view={'headline': 'Cuba', 'so_what': 'x', 'read': 'y'}))['view']['headline'] == 'Two or more outlets report a US strike on Cuba')
same = dict(rec, needs_short_read=False, levels_at_write={k: x['level'] for k, x in F.THEATRES['wha'].items()}, view={'headline': 'Old story in Cuba', 'so_what': 'x', 'read': 'y'})
ok('no level moved: the stored text stays', V.current_region('wha', dict(same))['view']['headline'] == 'Old story in Cuba')
ok('... unless its rewrite had to wait: then the short read shows', 'US strike' in V.current_region('wha', dict(same, needs_short_read=True))['view']['headline'])

# ── 3b. every sentence is clear, and none reads like a form ─────────────────────────────────────
# The short read of Dec 28, 9:08 AM. Nobody could tell what the deaths came from, or what "answered" meant.
BAD = ('Cuba is at L4, a coercion posture, up from L3. In Cuba: This scan found no report of deaths on two outlets. In the region: Mexico and Brazil oppose the strike. '
       'In the world: Russia, China and Iran answered. The United States is now at L3 (confrontation), up from L1. Two or more outlets report a US strike on Cuba. '
       'Honduras is now at L3 (confrontation), up from L2. More than one outlet reports a mass killing.')
got = broken({'so_what': BAD})
ok('the AI writer may not write that text', all(x in got for x in ('puts a label', 'uses "scan"', 'not what the reaction is')), got)
got = R.check(dict(SAMPLES['wha'], so_what=BAD.split('up from L1. ')[1]), packed('wha')[0])[2]
ok('... nor tell the strike twice', any('again' in x for x in got), got)
for words in ('No deaths are confirmed.', 'Officials give no death toll.'):
    ok('refused: "%s"' % words, 'without the event' in broken({'so_what': SAMPLES['wha']['so_what'] + ' ' + words}))
for words in ('No two outlets have reported deaths from the US strike on Cuba so far.', 'An Ebola outbreak causes deaths in Cuba.'):
    ok('allowed: "%s"' % words, 'without the event' not in broken({'so_what': SAMPLES['wha']['so_what'] + ' ' + words}))

STRIKE = 'Two or more outlets report a US strike on Cuba.'
OLD_CUBA = (STRIKE + ' In Cuba: This scan found no report of deaths on two outlets. The strike adds danger to a crisis of power cuts and shortages. In the region: Mexico and Brazil oppose '
            'the strike. In the world: Russia, China and Iran answered. These are words: no military move by Russia, China or Iran is confirmed.')
EFFECTS = ['No two outlets have reported deaths from the US strike so far, but two or more report injured people.',
           'Brazil, Russia, China and Iran condemn the strike, and Mexico opposes it. ']


def short(cuba, region='wha', moved=(), **them):
    b = F.bluf(region)
    ts = b['theatre_summary']
    if cuba:
        ts['cuba'] = dict(ts['cuba'], level_reason=cuba)
        ts['us'] = {'level': 3, 'level_reason': {'reason': STRIKE + ' A second strike, or US troops on land in Cuba, would make it L4.'}}
        ts['argentina'] = {'level': 2, 'level_reason': {'reason': ''}}
    V._rget = lambda k: b if k.endswith('regional_bluf') else None
    then = dict(F.levels_then(region), **dict(moved))
    return V.current_region(region, {'generated_at': '2026-12-28T08:00:00+00:00', 'needs_short_read': True, 'levels_at_write': then,
                                     'view': {'headline': 'x', 'so_what': 'x', 'read': 'y', 'watch': []}})['view']


new = short({'reason': STRIKE + ' ' + ' '.join(EFFECTS), 'effects': [x.strip() for x in EFFECTS]}, moved=[('us', 1), ('cuba', 3), ('honduras', 2), ('argentina', 2)])
ok('the short read: what followed the strike, both levels in one sentence, the reason beside the move', new['so_what'] ==
   'No two outlets have reported deaths from the US strike so far, but two or more report injured people. Brazil, Russia, China and Iran condemn the strike, and Mexico opposes it. '
   'Cuba rose from L3 to L4, a coercion posture, and the United States rose from L1 to L3. '
   'Honduras rose from L2 to L3 (confrontation) after more than one outlet reported a mass killing.', new['so_what'])
ok('the event stands before the level', new['read'].startswith('Gangs killed three soldiers in Haiti this week. Haiti is at L4, a coercion posture.'), new['read'])
ok('two countries at one level share the sentence', 'Brazil and Colombia are at L3, a confrontation posture.' in new['read'], new['read'])
FORM = ('In Cuba, no two outlets have reported deaths from the US strike on Cuba. Mexico opposes the US strike on Cuba. Russia condemns the US strike on Cuba.')
ok('a phrase that stands three times is found', V.repeated(FORM) == 'the us strike on cuba' and not V.repeated(new['so_what']), V.repeated(FORM))
got = R.check(dict(SAMPLES['wha'], so_what=FORM), packed('wha')[0])
ok('... and the AI writer hears it once, as a small fault', any('more than twice' in x for x in got[2]) and not any('more than twice' in x for x in got[1]), got)
ok('countries with a subject only: the news first, one sentence for the level', 'In Lebanon, the news is about rocket fire and air strikes.'
   in short(None, 'me')['read'] and 'Kuwait, Lebanon, Qatar and Saudi Arabia are at L4, a coercion posture.' in short(None, 'me')['read'], short(None, 'me')['read'])
old = short({'reason': OLD_CUBA}, moved=[('us', 1), ('cuba', 3), ('honduras', 2), ('argentina', 2)])
ok('until the Americas server has the new sentences, the unclear ones are left out', 'scan' not in str(old) and 'answered' not in str(old) and 'the region, Mexico and Brazil oppose the strike' in old['so_what'], old)
for region in F.THEATRES:
    v = short(None, region)
    text = v['headline'] + '. ' + v['so_what'] + ' ' + v['read']
    bad = [x for x in V.sentences(text) if V.OWN_WORDS_RX.search(x) or V.NO_CONTENT_RX.search(x) or V.LABEL_RX.match(x) or V._POINTS_BACK.match(x)]
    acts = [V.happened(t, x['level_reason'])['acts'][:1] for t, x in F.THEATRES[region].items() if x['level'] >= 3]
    twice = [a[0] for a in acts if a and text.lower().count(a[0].lower().rstrip('.')) > 1]
    ok('%s: no own words, no labels, no event and no phrase told over and over, and text under the headline' % region, not bad and not twice and v['so_what'] and not V.repeated(v['so_what']) and not V.repeated(v['read']), (bad, twice, text))
bl = F.bluf('wha')
bl['theatre_summary']['cuba'] = dict(bl['theatre_summary']['cuba'], level_reason={'reason': STRIKE + ' ' + ' '.join(EFFECTS), 'effects': EFFECTS})
row = R.pack('wha', bl, {}, memory('wha'), NOW)[0]['countries'][0]
ok('the AI writer gets the news after the strike as news, not as standing facts', len(row['since_then']) == 2 and row['what_happened'] == [STRIKE] and 'condemn' not in str(row.get('why_it_matters')), row)

# The description of a red line is not an event, in any region (Middle East page, December 28, 11:14 AM).
LINE = 'A Houthi missile or drone hits a Saudi city or energy site (not only intercepted)'
for region in F.THEATRES:
    for form in (LINE + '. Record: Pattern since Sep 2026', 'What this red line covers: ' + LINE + '. Record: Pattern since Sep 2026', LINE + '.'):
        b = F.bluf(region)
        b['signals'] = [{'theatre': t, 'level': 4, 'priority': 99, 'category': 'tripwire', 'meaning': form} for t in b['theatre_summary']] + list(b.get('signals') or [])
        V._rget = lambda k: b if k.endswith('regional_bluf') else None
        shown = V.current_region(region, {'generated_at': '2026-12-28T08:00:00+00:00', 'needs_short_read': True, 'levels_at_write': F.levels_then(region), 'view': {'headline': 'x', 'so_what': 'x', 'read': 'y', 'watch': []}})['view']
        told = str(shown) + str(R.pack(region, b, {}, memory(region), NOW)[0])
        ok('%s: a red line is not told as news' % region, 'hits a Saudi city' not in told and 'red line covers' not in told, told)

# ── 4. when a new text is written ───────────────────────────────────────
t0 = 1_800_000_000
base = {'view': SAMPLES['wha'], 'prompt_version': R.PROMPT_VERSION, 'levels_at_write': dict(meta['levels']), 'events_at_write': dict(meta['events']),
        'lead_at_write': 'cuba', 'fingerprint': R.fingerprint(meta), 'written_epoch': t0}


def move(**levels):
    return dict(meta, levels=dict(meta['levels'], **levels))


kind = lambda latest, m, hours=1.0: R.decide(latest, m, t0 + hours * 3600)[0]
ok('nothing changed: no call', kind(base, meta) == 'reuse')
ok('a move to or from L4: at once', kind(base, move(haiti=5)) == 'event' and kind(base, move(cuba=3)) == 'event' and kind(base, move(chile=4)) == 'event')
ok('a move between L2 and L3: first a second look', kind(base, move(argentina=2)) == 'wait'
   and kind(dict(base, pending={'moves': 'argentina L3 to L2', 'at': t0 + 1800}), move(argentina=2)) == 'event')
ok('a move below L3: no hurry', kind(base, move(chile=1)) == 'wait')
ok('other changes: once the text is 20 hours old', kind(base, move(chile=1), 21) == 'page')
story = dict(meta, events=dict(meta['events'], cuba='a second us strike hits cuba'))
ok('a new main event at the same level: after four hours', kind(base, story) == 'wait' and kind(base, story, 5) == 'story')
ok('new writing rules: each region is written once', kind(dict(base, prompt_version='regional-v4'), meta) == 'upgrade' and R._caps('upgrade', 'wha') == [('upgrade:' + R.PROMPT_VERSION, 8)])

# A report on an exit that the tracker took back (Middle East page, January 1 2027): the page drops the text at once
FELL = 'Two lines of news point the same way. Two or more outlets report that the government of Israel fell.'
SAID = {'israel': FELL, 'iran': 'Two or more outlets report that Iran\u2019s supreme leader, Mojtaba Khamenei, was killed. It matters because all follow.', 'syria': 'Two or more outlets report that US planes move toward the region.',
        'turkey': 'Two or more outlets report that the last UN troops left Lebanon.'}
with_exit = {'generated_at': '2027-01-02T01:44:00+00:00', 'theatre_summary': {t: {'level': 5, 'level_reason': {'reason': x}} for t, x in SAID.items()}}
clean = {'generated_at': '2027-01-02T02:05:00+00:00', 'theatre_summary': {t: {'level': 5, 'level_reason': {'reason': 'Iran fired missiles at Israel.'}} for t in SAID}}
ok('an exit is known in the saved reason, and other reports are not taken for one', R.exits(with_exit) == ['iran', 'israel'] and R.exits(clean) == [] and R.exits(None) == [], R.exits(with_exit))
mw, mc = (dict(R.pack('me', x, {}, {}, NOW)[1]) for x in (with_exit, clean))
old_text = {'view': SAMPLES['wha'], 'prompt_version': R.PROMPT_VERSION, 'levels_at_write': mw['levels'], 'events_at_write': mw['events'], 'lead_at_write': mw['lead'], 'fingerprint': R.fingerprint(mw), 'written_epoch': t0}
new_text = dict(old_text, exits_at_write=mw['exits'])
ok('the report went: a new text at the next look, also for a text from before this rule', R.decide(new_text, mc, t0 + 900) == ('event', 'a report on an exit was taken back: iran, israel')
   and R.decide(old_text, mc, t0 + 900) == ('event', 'a report on an exit was taken back: iran'), R.decide(old_text, mc, t0 + 900))
LIVE = 'Israel rose from L4 to L5 on January 2. Two or more outlets report that its government fell. One outlet reports indefinite protests.'
live_text = dict(old_text, view=dict(SAMPLES['wha'], read=LIVE), events_at_write={'israel': 'two lines of news point the same way'})
ok("tonight's live text goes too: the exit was not its main event", R.decide(live_text, mc, t0 + 900) == ('event', 'a report on an exit was taken back: the government') and R.withdrawn(dict(live_text, exits_at_write=[]), []) == [] and not R.withdrawn(live_text, ['israel']))
ok('the report stands: the text stays', R.decide(new_text, mw, t0 + 900)[0] == 'reuse' and R.decide(old_text, mw, t0 + 900)[0] == 'reuse')
ok('a text without an exit asks for nothing', R.decide(dict(new_text, exits_at_write=[], events_at_write=mc['events'], fingerprint=R.fingerprint(mc)), mc, t0 + 900)[0] == 'reuse')
import time as _t  # noqa: E402
_keep = (R._gv._rget, V._rget)
live = {'view': {'headline': 'Israel fights', 'so_what': 'x', 'read': 'Two or more outlets report that its government fell.', 'watch': []}, 'prompt_version': R.PROMPT_VERSION, 'written_epoch': _t.time(),
        'generated_at': '2027-01-02T01:47:00+00:00', 'levels_at_write': mw['levels'], 'events_at_write': {'israel': 'two lines of news point the same way'}}
R._gv._rget = lambda k: live
V._rget = lambda k: clean if k.endswith('regional_bluf') else None
shown = R.latest('me')
ok('the page shows the short read as soon as the summary is clean', shown.get('rebuilt') and 'fell' not in str(shown['view']) and 'events_at_write' not in shown, shown)
V._rget = lambda k: with_exit if k.endswith('regional_bluf') else None
ok('... and keeps the text while the report stands', 'fell' in str(R.latest('me')['view']) and not R.latest('me').get('rebuilt'))
R._gv._rget, V._rget = _keep

# ── 5. one write-up from end to end, with a stand-in for the AI model ───
store, calls, answers = {}, [], []
_was = {t: dict(rec, since=(datetime.now(timezone.utc) - timedelta(hours=9)).isoformat()) for t, rec in memory('wha').items()}
store[R.MEMORY_KEY] = {'regions': {'wha': {'began': '2026-12-01T00:00:00+00:00', 'theatres': _was, 'events': {}}}}
gpi_voice._rget = lambda k: store.get(k)
gpi_voice._rset = lambda k, v, ttl: store.__setitem__(k, v) or True
R._rget_checked = lambda k: (store.get(k), True)
real_markets = R._region_markets
R._region_markets = lambda region: ([], [])


def fake(facts, system=None, schema=None, validate=None, max_tokens=None, writer='', earlier=None):
    calls.append((writer, earlier and earlier[1]))
    return validate(answers.pop(0)), {'input_tokens': 2500, 'output_tokens': 400, 'est_cost_usd': 0.009}


gpi_voice._call_claude = fake
os.environ['ANTHROPIC_API_KEY'] = 'x'
R.MIN_GAP_SEC = 0


def look(bluf=None, **kw):
    with contextlib.redirect_stdout(io.StringIO()):
        return R.refresh_all({'wha': bluf or F.bluf('wha')}, reason='watch', only='wha', **kw)['wha']


ok('a rebuild by hand (?force) never calls', look(allow_call=False)['status'] == 'facts_changed_call_not_allowed' and not calls)
answers[:] = [OLD['wha'], SAMPLES['wha']]
got = look()
ok('a text that breaks the rules goes back once, with the reasons', got['status'] == 'written' and len(calls) == 2 and 'headline' in str(calls[1][1]), (got, calls))
ok('the page gets the good text', R.latest('wha')['view']['headline'] == SAMPLES['wha']['headline'])
ok('the same facts again: no call', look()['status'] == 'reused' and len(calls) == 2)
hot = F.bluf('wha')
hot['theatre_summary']['haiti']['level'] = 5
answers[:] = [OLD['wha'], OLD['wha']]
ok('broken twice: dropped, and not asked again for the same facts', look(hot)['status'] == 'broken_text' and look(hot)['status'] == 'broken_text' and len(calls) == 4, calls)
store[R.LATEST_KEY % 'wha'].pop('broken_by')                                # as in a record of the day before
store[R.LATEST_KEY % 'wha']['last_attempt_epoch'] -= R.MIN_GAP_SEC + 1
answers[:] = [OLD['wha'], OLD['wha']]
n_calls = len(calls)
ok('... but a corrected checker asks once more', look(hot)['status'] == 'broken_text' and len(calls) == n_calls + 2 and store[R.LATEST_KEY % 'wha']['broken_by'] == R.__version__, (len(calls), n_calls))
V._rget = lambda k: dict(hot, generated_at='2036-01-01T00:00:00+00:00') if k.endswith('regional_bluf') else None
ok('... and the page shows the short read', R.latest('wha')['label'] == V.LABEL)
real_check, R.check = R.check, lambda obj, facts: (obj, [], [])          # the text is not the subject here
store[R.CALLS_KEY % ('wha:event', R._today())] = {'n': 0}
hot['theatre_summary']['haiti']['level'] = 4
done = []
for lv in (4, 5, 4, 5, 4, 3):
    hot['theatre_summary']['cuba']['level'] = lv
    answers[:] = [SAMPLES['wha']]
    done.append(look(hot)['status'])
R.check = real_check
ok('at most four write-ups a day for changes in one region', done == ['reused', 'written', 'written', 'written', 'written', 'daily_cap_reached'], done)
ok('... and then the page shows the short read, not the old text', R.latest('wha')['label'] == V.LABEL)
hot['theatre_summary']['colombia']['level'] = 4
answers[:] = [SAMPLES['wha']]
R.check = lambda obj, facts: (obj, [], [])
ok('... but one more stays free for a country that rises to L4', look(hot)['status'] == 'written')
hot['theatre_summary']['brazil']['level'] = 4
ok('... and only one', look(hot)['status'] == 'daily_cap_reached')
R.check = real_check

# New rules on a day when the page limit is used up: the text is written all the same. A text by old rules, or from yesterday, never shows.
store[R.CALLS_KEY % ('page', R._today())] = {'n': 99}
store[R.LATEST_KEY % 'wha'] = dict(store[R.LATEST_KEY % 'wha'], prompt_version='regional-v5', broken_fingerprint='', view=dict(SAMPLES['wha'], headline='Old text on Cuba'))
hot2 = F.bluf('wha')
V._rget = lambda k: dict(hot2, generated_at='2036-01-01T00:00:00+00:00') if k.endswith('regional_bluf') else None
V._cache.clear()
ok('a text by the old rules does not show, also before the next look', R.latest('wha')['label'] == V.LABEL and 'Old text' not in str(R.latest('wha')['view']), R.latest('wha'))
st = R.latest()['status']
ok('the status says who waits', st['all_written_by_ai'] is False and 'wha' in st['short_read'], st)
STEADY = dict(SAMPLES['wha'], read=SAMPLES['wha']['read'].replace('Cuba rose from L3 to L4', 'Cuba is at L4').replace('Honduras rose from L2 to L3', 'Honduras is at L3'))      # here no level moved
answers[:] = [STEADY]
ok('the daily limit for pages does not hold back new rules', look(hot2)['status'] == 'written', store[R.LATEST_KEY % 'wha'])
st = R.latest()['status']
ok('... and the status says that it is written', 'wha' in st['written_by_ai'] and st['rules'] == R.PROMPT_VERSION, st)
store[R.LATEST_KEY % 'wha']['written_epoch'] = time.time() - 27 * 3600
ok('a text that is more than 26 hours old gives way to the short read', R.latest('wha')['label'] == V.LABEL)
store[R.LATEST_KEY % 'wha']['written_epoch'] = time.time()
hot2['theatre_summary']['haiti']['level'] = 5
wrong = dict(STEADY, read=STEADY['read'] + ' Russia will send ships.')
answers[:] = [wrong, wrong]
store[R.CALLS_KEY % ('wha:event', R._today())], store[R.CALLS_KEY % ('event', R._today())] = {'n': 0}, {'n': 0}
got = look(hot2)
now_ = store[R.LATEST_KEY % 'wha']
ok('one bad sentence, twice: it is taken out, and the text shows with a note in the record', got['status'] == 'written' and 'Russia will' not in now_['view']['read'] and any('took out' in x for x in now_['style_flags']), (got, now_))

# ── 5b. the third check of the live texts (Dec 28, 2:00 PM ET) ───────────
DENIAL = 'Lebanon: Hezbollah claims chemical reaction, not Israeli strike, led to factory fire in Beirut'
KILLED = 'Middle East conflict, latest news. IDF: Senior Hezbollah figure targeted in Lebanon'
own = [{'sources': [{'title': 'Israeli strike kills four in Tyre - Naharnet', 'source': 'GoogleNews-EN'}, {'title': 'Lebanon cabinet meets - L24', 'source': 'IDF+strikes+operation+2026'}]}]
got = R._reports('lebanon', {'headline': DENIAL, 'outlet': 'news.webindia123.com'}, own,
                 [(KILLED, 'Il Sole 24 ORE'), ('Israel Kills Hezbollah Chief and Hamas Commander in Strikes', 'IDF+strikes+operation+2026'),
                  ('Kataib Hezbollah fires drones at Kuwait', 'Roya News English'), ('Two women killed in Riyadh', 'CNN')])
ok('the report with the deaths comes first, then the act, and the denial last',
   [r['headline'] for r in got] == [x.replace('Hezbollah', 'Hizballah') for x in ('Israeli strike kills four in Tyre', KILLED, 'Lebanon cabinet meets', DENIAL)], got)
ok('a feed name or a search term is never the name of an outlet', [r['outlet'] for r in got] == ['Naharnet', 'Il Sole 24 ORE', 'L24', 'news.webindia123.com'], got)
ok('a headline from a search term under another country gives no news to Lebanon', not any('Chief' in r['headline'] for r in got))
got = R._reports('mozambique', {'headline': 'Attackers kill three people in the north, and take fifty away', 'outlet': 'First Paper'},
                 [{'sources': [{'title': 'Nineteen people killed in the attack in the north, a bishop says', 'source': 'Second Paper'}]}])
ok('the higher count of the dead comes first', got[0]['headline'].startswith('Nineteen'), got)
for text, n_ in (('Attackers kill three people in the north, and take fifty away', 3), ('Iraq condemns U.S. strike that killed 3 Iranians and senior militia commander', 3), ('Two women killed in Riyadh', 2),
                 ('50 abducted and 12 found dead in the north', 12), ('Strike kills at least 1,200', 1200), ('Dozens killed in market strike', 24), ('Israel strike kills two, army did not comment', 2), ('Bomb kills 6 in Syria, more than 200 dead this year', 6),
                 ('Strike kills four in Tyre, Israel denies it', 4), ('First strike in two months kills 5', 5),
                 ('Death toll from Niassa attack rises to 34', 34), ('Death toll in hotel strike climbs to 55', 55), ('Toll rises from three to at least nineteen after market blast', 19),
                 ('Death toll in Dec 26 strike passes 1,200', 1200), ('Death toll of 12 in Beirut blast', 12), ('Israeli strike kills commander', 0), ('Landmine kills soldier, wounds three', 0)):
    ok('the number of the dead, and not of others: ' + text[:40], R._tells(text) == (0, -n_), R._tells(text))
for text, want in (('Death toll of Sudan war passes 150,000', 2), ('Gaza war death toll hits 80,000', 2), ('Death toll since January rises to 900', 2), ('Death toll in Lebanon climbs to 4,390 since the war began', 2), ('New toll road opens to 40 villages', 2),
                   ('More than 200 dead this year in the border war', 2), ('4,390 killed in Lebanon since March', 2), ("Israeli army says did not conduct 'any strikes overnight' in Beirut", 3), ('Army says it did not carry out the attack', 3),
                   ('Israel denies strike that killed four', 3), ('Minister did not attend talks', 2), ('Drone hits power station', 1)):
    ok('what a headline tells: ' + text[:44], R._tells(text)[0] == want, R._tells(text))
for text, want in (('Israel hits Hezbollah arms depot in Syria', False), ('Israel strikes Hezbollah near Beirut, four dead', True), ('Israel strikes Syria, Lebanon condemns it', False), ('Hezbollah commander killed in Iraq', False),
                   ('Senior Hezbollah figure targeted in Lebanon', True), ('Hezbollah chief killed, Iran says', False)):
    ok('an act in Lebanon, not only a word about Hizballah: ' + text[:44], R._act_there('lebanon', text) is want)
got = R._reports('mozambique', {'headline': 'Attackers kill three people in the north', 'outlet': 'First Paper'}, [{'sources': [{'title': 'Death toll from attack in the north rises to 19', 'source': 'Second Paper'}]}])
ok('the newest toll of one attack comes before its first count', got[0]['headline'].startswith('Death toll'), got)
ok('a claim of responsibility is no denial', R._tells('Islamic State claims responsibility for attack that killed nine') == (0, -9))

ROWS = [{'id': i, 'country': n_, 'level': lv} for i, n_, lv in (('yemen', 'Yemen', 5), ('iraq', 'Iraq', 4), ('lebanon', 'Lebanon', 4), ('qatar', 'Qatar', 4), ('saudi_arabia', 'Saudi Arabia', 4),
                                                              ('kuwait', 'Kuwait', 4), ('egypt', 'Egypt', 3), ('iran', 'Iran', 3), ('israel', 'Israel', 3), ('syria', 'Syria', 3))]
at = lambda t: R._at_level(t, ROWS)
for text, want in (('Qatar rose from L3 to L4 after it accused Iran of hitting a third LNG carrier.', [('qatar', 4)]),
                   ('Israel struck targets in Lebanon, and Lebanon rose from L3 to L4.', [('lebanon', 4)]),
                   ('Iran, Egypt, Syria and Israel are at L3.', [('israel', 3), ('syria', 3), ('egypt', 3), ('iran', 3)]),
                   ('Iraq rose from L2 to L4, a coercion posture, and Kuwait is also at L4.', [('iraq', 4), ('kuwait', 4)]),
                   ('Iran struck Kuwait and is at L3.', [('iran', 3)]),
                   ('Lebanon, which Israel struck, is at L4.', [('lebanon', 4)])):
    ok('the level belongs to its own country: ' + text[:44], sorted(at(text)) == sorted(want), at(text))
LIVE = {'headline': 'A US strike in Iraq killed three Iranians and a senior militia commander',
        'so_what': 'Baghdad condemned the strike. Iran backs these militias.',
        'read': 'In Yemen, Houthi forces keep attacking Saudi Arabia. Yemen is at L5, active conflict. Saudi Arabia is at L4, a coercion posture. Qatar rose from L3 to L4 after it accused Iran '
                'of hitting a third LNG carrier this month. Israel struck targets in Lebanon, and Lebanon rose from L3 to L4. Kuwait is also at L4 after four attacks in 30 days.', 'watch': []}
SHEET = {'countries': [dict(c, topic='Houthi strikes on Saudi Arabia') if c['id'] == 'yemen' else c for c in ROWS]}
full = R.complete(LIVE, SHEET)['read']
ok('the live text again: Iran and Israel get their level', all((i, 3) in {x for one in V.sentences(full) for x in at(one)} for i in ('iran', 'israel', 'egypt', 'syria')), full)
ok('... and Yemen is not told twice', 'the news is about' not in full and full.count('Yemen') == 2, full)
ok('... and each country has its level once', all(sum(x[0] == c['id'] for one in V.sentences(full) for x in at(one)) == 1 for c in ROWS), full)

iraq = {'countries': [{'id': 'iraq', 'country': 'Iraq', 'level': 4, 'what_happened': ['A US strike hit Iraq.'], 'since_then': ['One outlet reports injured people.', 'More than one outlet reports power cuts.'],
                       'reports': [{'outlet': 'NBC News', 'headline': 'Iraq condemns U.S. strike that killed 3 Iranians'}]}]}
base = {'headline': 'A US strike hit Iraq', 'so_what': 'Baghdad condemned the strike. Iraq depends on US dollars for its oil sales.',
        'read': 'Iraq rose to L4, a coercion posture, after the strike.', 'watch': ['Whether a second strike hits Iraq']}
hard = lambda **kw: R.check(dict(base, **kw), iraq)[1]
ok('no text says "without Baghdad\'s approval"', any('no report does' in x for x in hard(headline='A US strike hit Iraq without Baghdad\u2019s approval')))
ok('"more than one outlet" does not stand where the facts say one outlet', any('only one does' in x for x in hard(read='More than one outlet reports injured people in Iraq after the strike.')), hard(read='More than one outlet reports injured people in Iraq after the strike.'))
two = json.loads(json.dumps(iraq)); two['countries'][0]['since_then'][0] = 'More than one outlet reports injured people.'
ok('... and with them it may stand', not any('only one does' in x for x in R.check(dict(base, read='More than one outlet reports injured people in Iraq after the strike.'), two)[1]))
ok('a sentence on what a group is not goes', 'It is not' not in R.check(dict(base, so_what=base['so_what'] + ' It is not Somalia\'s al-Shabaab.'), iraq)[0]['so_what'])
b_ = {'theatre_summary': {'iraq': {'level': 4, 'display': 'Iraq', 'level_reason': {'level': 4, 'reason': 'A US strike hit Iraq without Baghdad\u2019s approval, and 2 outlets report it.', 'headline': 'Iraq condemns U.S. strike', 'outlet': 'NBC News'}}}}
ok('... and the fact sheet does not give the phrase', R.pack('me', b_)[0]['countries'][0]['what_happened'] == ['A US strike hit Iraq.'], R.pack('me', b_)[0]['countries'][0])

# ── Dec 30 2026: faults that stood on the live pages (names and places are the live ones, the acts are invented) ──
print('-- a writer that corrects itself, wrong moves, sums told as this week\'s toll, and subjects with no event')
EU = {'countries': [{'id': 'ukraine', 'country': 'Ukraine', 'level': 4, 'topic': 'Russian attacks on Ukraine', 'reports': [{'outlet': 'Kyiv Independent', 'headline': 'Drones hit a depot in Ukraine'}]},
                    {'id': 'poland', 'country': 'Poland', 'level': 3, 'was': 4, 'level_change': 'fell from L4 to L3 on December 28', 'topic': 'Russian pressure on Poland',
                     'reports': [{'outlet': 'TVP World', 'headline': 'Poland will respond to the drone, minister says'}]},
                    {'id': 'finland', 'country': 'Finland', 'level': 3, 'topic': 'objects in Finnish airspace', 'reports': [{'outlet': 'Yle', 'headline': 'Jets shot down an object near the border'}]}],
      'at_L2_or_lower': {'at_L2': ['T\u00fcrkiye'], 'quiet': ['Cyprus']}}
good_eu = {'headline': 'Drones hit a depot in Ukraine this week', 'so_what': 'The strike on the depot cuts fuel for the front. People near the depot left their homes after the strike.',
           'read': 'Ukraine is at L4, a coercion posture. Poland fell from L4 to L3 on December 28, a confrontation posture. The minister says Poland will respond to the drone. '
                   'Finland is also at L3. Finnish jets shot down an object near the border with Russia this week, and people there heard a blast.', 'watch': ['Whether drones hit a second depot in Ukraine']}
eu_ = lambda **kw: R.check(dict(good_eu, **kw), EU)
ok('the good text passes, with a minister who says "will"', not eu_()[1], eu_()[1])
ok('... and "will" with no speaker is still a forecast', any('forecast' in x for x in eu_(read=good_eu['read'] + ' Poland will respond to the drone.')[1]))
ok('... and so is a "will" that no report has', any('forecast' in x for x in eu_(read=good_eu['read'] + ' The minister says Poland will invade.')[1]))
SLIP = 'Poland fell from L3 to L3 is wrong, so to be exact, Poland fell from L4 to L3 on December 28.'
got = eu_(read=good_eu['read'].replace('Poland fell from L4 to L3 on December 28, a confrontation posture.', SLIP))
ok('refused: the writer corrects itself', any('talks about itself' in x for x in got[1]), got[1])
ok('refused: a move from a level to the same level', any('wrong move (L3 to L3)' in x for x in got[1]), got[1])
ok('... and code takes the sentence out, if both tries have it', 'wrong' not in (R.repair(got[0], EU) or {'read': 'wrong'})['read'])
for line in ('Correction: Poland is at L3.', 'Poland is at L3, or rather at L4.', 'I mean the drone in Poland.', 'As an AI, the writer cannot say more on Poland.', "I'm not sure who sent the drone to Poland.", 'This paragraph is about Poland.'):
    ok('refused: "%s"' % line, any('talks about itself' in x for x in eu_(read=good_eu['read'] + ' ' + line)[1]))
for line in ('Kyiv says that the report on the depot is wrong.', 'The border has to be clear for the trucks.', 'Officials read the text of the deal.', 'King Rama I built the port.', 'The minister said: \u201cI am ready to talk.\u201d'):
    ok('... and "%s" may stand' % line, not any('talks about itself' in x for x in eu_(read=good_eu['read'] + ' ' + line)[1]))
ok('refused: a move the wrong way round', any('wrong move' in x for x in eu_(read=good_eu['read'].replace('fell from L4 to L3', 'rose from L3 to L4'))[1]) and any('wrong move' in x for x in eu_(read=good_eu['read'].replace('fell from', 'rose from'))[1]))
one = eu_(read=good_eu['read'] + ' T\u00fcrkiye rose from L1 to L2 on December 30 after example-news.gr reported a deal. Globalsite.com reports a vote.')[0]['read']
ok('an address gives way to "one news site", and one report is not the cause of a rise to L2', one.endswith('T\u00fcrkiye rose from L1 to L2 on December 30. One news site reports a vote.'), one)
ok('... a name with an ending keeps its name', R._site('Le Monde.fr') == 'Le Monde' and R._site('The U.S. Navy at 5 a.m. saw 6.600 ships') == 'The U.S. Navy at 5 a.m. saw 6.600 ships')
ok('"gang force" says which side it is on', 'UN-backed anti-gang force' in eu_(read=good_eu['read'] + ' Troops join the UN-backed gang force.')[0]['read'] and 'anti-anti' not in str(R._slips(dict(good_eu, read='The anti-gang force.'), True)))
ok('our own level is no event to watch', eu_(watch=['Whether drones hit a second depot after Poland fell to L3', 'Whether Mali sees new attacks, as Mali fell from L4 to L3'])[0]['watch'] == ['Whether drones hit a second depot', 'Whether Mali sees new attacks'])
ok('a rise with its causes in three countries is no list of levels', not any('by level' in x for x in R.check(
    {'headline': 'Attackers hit Yemen', 'so_what': 'The attack in Yemen cut a road.', 'read': 'Iran also rose, from L3 to L4 on December 29, because of the groups it backs in Yemen, Lebanon and Iraq.', 'watch': []},
    {'countries': [dict(id=i, country=c, level=4, was=3, what_happened=['Attackers hit Yemen.']) for i, c in (('yemen', 'Yemen'), ('iran', 'Iran'), ('lebanon', 'Lebanon'), ('iraq', 'Iraq'))]})[1]))
long_ = R.polish(eu_(headline='Drones hit a fuel depot in Ukraine this week, and Finnish jets shot down an object near the border with Russia')[0], EU)
ok('a headline that is still too long keeps its first event', long_['headline'] == 'Drones hit a fuel depot in Ukraine this week', long_['headline'])
moved_ = R.polish(eu_(so_what=good_eu['so_what'] + ' Finland closed two roads near the border.')[0], EU)
ok('a sentence on another country moves from "so_what" to "read"', 'Finland closed' not in moved_['so_what'] and 'Finland closed two roads' in moved_['read'], moved_)

W = lambda reason, headline='', outlet='': {'reason': reason, 'headline': headline, 'outlet': outlet}
acts_ = lambda *a: V.happened('mozambique', W(*a))['acts']
SUM = 'Attackers killed 6.600 people in the north this week.'
ok('a sum since the start of a war is not this week\'s toll', acts_(SUM + ' Armed men killed at least 8 people this week.', 'Norte ultrapassa 6.600 mortos e 1,3 milh\u00e3o de deslocados') == ['Armed men killed at least 8 people this week.'])
ok('... nor is a count "this year"', not acts_('Armed men killed 60 people this week.', 'Attacks have killed 60 people so far this year'))
ok('... a true toll stays: one event, a high number, a record', acts_('Attackers killed 34 people this week.', 'Death toll from the attack passes 34') and acts_('A quake killed 1,200 people this week.', 'Death toll from quake passes 1,200')
   and acts_('Armed men killed 60 people this week.', 'Attack kills 60, the deadliest in two years') and acts_('A strike killed 120 people this week.', 'Strike kills 120 as war goes on'))
line_ = lambda th, *a: V.event_line(th, 3, W(*a))
ok('a level from a subject shows its main report', line_('syria', 'The level comes from news on Israel and Syria.', 'Troops set up a checkpoint in Syria', 'Some+search+term') == 'The main report on Syria this week: \u201cTroops set up a checkpoint in Syria\u201d.')
ok('... a report on another country, in another language or with no headline does not count', all('because of news on' in line_('syria', 'The level comes from news on Israel and Syria.', x) for x in ('', 'Troops leave a base in Norway after talks', '\u0627\u0644\u062c\u064a\u0634 Syria \u0627\u0644\u0633\u0648\u0631\u064a \u064a\u062f\u062e\u0644 \u0627\u0644\u0645\u062f\u064a\u0646\u0629')))
ok('... and it is the headline of the region, with its outlet', V._headline('me', {'yemen': 5}, {'yemen': W('The level comes from news on missile strikes.', 'Missile strike wounds two in Yemen', 'The New Arab')}) == '\u201cMissile strike wounds two in Yemen,\u201d The New Arab reports')
ok('"claim four attacks" is a claim of attacks, not a denial', R._tells('Rebels claim four attacks on Saudi sites')[0] == 1 and R._tells('Rebels claim the strike did not happen')[0] == 3)
ok('a dated note goes stale and stays out', V.STALE_RX.search('Officials had not said by 23 December who launched it.') and not V.STALE_RX.search('Taiwan makes most of the world\u2019s advanced chips.'))
b_ = {'theatre_summary': {'philippines': {'level': 3, 'display': 'Philippines', 'level_reason': W('The level comes from news on ships.', 'AFP counts 13 vessels near a reef', 'example.ph')}}}
rep_ = R.pack('asia', b_)[0]['countries'][0]['reports'][0]
ok('AFP in a Philippine report is the military, and the writer sees no web address', rep_ == {'outlet': 'One news site', 'headline': 'the Philippine military counts 13 vessels near a reef'}, rep_)

# ── Dec 31 2026: a story of March became the Europe headline, and a new year ceasefire got one weak line ──
print('-- old stories under another country, ceasefires, and a level that moves after the text')
S_ = lambda th, title, src: {'theatre': th, 'level': 3, 'priority': 5, 'sources': [{'title': title, 'source': src}]}
def sheet2(lv, outlet, ukraine='Ceasefire in Ukraine begins after strikes'):
    b = {'theatre_summary': {'russia': {'level': 4, 'display': 'Russia', 'level_reason': W('The level comes from news on Russia\u2019s ground war in Ukraine.')},
                             'ukraine': {'level': 4, 'display': 'Ukraine', 'level_reason': W('The level comes from news on Russian attacks on Ukraine.', ukraine, 'The Times')},
                             'baltics': {'level': lv, 'display': 'Baltic States', 'level_reason': W('The level comes from news on drones.', 'Drones hit a chimney in the north after an attack on Russia\u2019s port', outlet)}}, 'signals': []}
    return R.pack('europe', b)[0]['countries']
rus = lambda *a: [r['headline'] for c in sheet2(*a) if c['id'] == 'russia' for r in c['reports']]
ok('a headline of an L2 country does not become news on another country', not rus(2, 'Reuters') and not rus(3, 'Small Site'), rus(2, 'Reuters'))
ok('... from an L3 country and a known newsroom it may', len(rus(3, 'Reuters')) == 1, rus(3, 'Reuters'))
ok('of two countries at one level, the one with an event leads', sheet2(2, 'Reuters')[0]['id'] == 'ukraine', [c['id'] for c in sheet2(2, 'Reuters')])
for t in ('New year ceasefire in Ukraine follows massive Russian strikes', 'Ukraine, Russia Begin US-Brokered 48-Hour Ceasefire', 'Truce comes into effect in the north', 'Two sides agree to a truce', 'Ceasefire begins after deadly strikes, prisoner swap'):
    ok('a main event: "%s"' % t, R._tells(t) == (0, -10 ** 6), R._tells(t))
for t in ('Ceasefire talks begin in the capital', 'Minister calls for a ceasefire', 'Strikes break the ceasefire', 'Ceasefire ends after 48 hours', 'No ceasefire as fighting starts', 'Rebels reject truce',
          'Israel says truce in force as strikes kill 4 in Gaza', 'Truce signed, 12 killed hours later', 'Ukraine ceasefire holds on second day', 'Ceasefire agreed in 2025 marks anniversary',
          'Truce agreed in 2025 leaves the border closed', 'Aid enters the city since the truce began', 'Truce took effect three weeks ago', 'Ceasefire signed last month faces a test', 'Truce in force, army says'):
    ok('... and not: "%s"' % t, not R._truce(t))
ok('a deadly strike comes before a truce that is in force', [r['headline'] for r in R._reports('ukraine', W('', 'Truce in force in Ukraine, army says', 'Reuters'), [S_('ukraine', 'Strike kills 4 in Ukraine', 'BBC')])][0] == 'Strike kills 4 in Ukraine')
ok('... and a line with both ranks by its dead', R._tells('Truce signed, 12 killed hours later') == (0, -12) and R._tells('Israel says truce in force as strikes kill 4 in Gaza') == (0, -4), (R._tells('Truce signed, 12 killed hours later'), R._tells('Israel says truce in force as strikes kill 4 in Gaza')))
got = R._at_level('Mozambique is at L4, a coercion posture, as is Burkina Faso.', [{'id': 'mozambique', 'country': 'Mozambique', 'level': 4}, {'id': 'burkina_faso', 'country': 'Burkina Faso', 'level': 4}])
ok('"as is Burkina Faso" gives a level too, so code does not add it again', len(got) == 2, got)
GULF = {'countries': [{'id': 'yemen', 'country': 'Yemen', 'level': 5, 'what_happened': ['Rebels fired missiles from Yemen this week.']},
                      {'id': 'qatar', 'country': 'Qatar', 'level': 4, 'topic': 'gas exports', 'reports': [{'outlet': 'Doha News', 'headline': 'LNG carrier hit by drone near Qatar'}]},
                      {'id': 'iran', 'country': 'Iran', 'level': 4, 'what_happened': ['Iran is at L4 because of the groups that it backs in Yemen.']}]}
gulf = {'headline': 'Rebels in Yemen fired missiles this week', 'so_what': 'The missiles threaten ships near Yemen.', 'read': 'Yemen is at L5, an active conflict posture. Qatar and Iran are at L4, a coercion posture.', 'watch': ['Whether rebels in Yemen fire more missiles']}
ok('sent back: a level for Qatar and not the ship that was hit', any(x.startswith('Qatar: the text gives the level') for x in R.check(gulf, GULF)[2]), R.check(gulf, GULF)[2])
ok('... with the ship it passes', not any('gives the level and no event' in x for x in R.check(dict(gulf, read=gulf['read'] + ' A drone hit a gas ship near Qatar.'), GULF)[2]))
anon = lambda head: R.pack('africa', {'theatre_summary': {'burkina_faso': {'level': 4, 'display': 'Burkina Faso', 'level_reason': W('Armed men killed 30 civilians in the east this week.', head, 'Africanews')}}, 'signals': [],
    'convergence_panel': {'emanating': [{'country': 'burkina_faso', 'state': 'lit', 'level': 3, 'relationship_note': 'JNIM is the main insurgency in the country and pushes to the south and east.'}]}})[0]['countries'][0].get('background')
ok('nobody named the attackers: the writer gets no group to put beside them', not anon('At least 30 civilians killed by armed men in Burkina Faso') and anon('JNIM kills 30 civilians in Burkina Faso'))
v_ = dict(new_, so_what='The strike killed 80 people in Cuba. Cuba also stopped the flights from the US after the strike.') if (new_ := SAMPLES['wha']) else {}
ok('"also" goes when the sentence before it went', R.repair(v_, packed('wha')[0])['so_what'].startswith('Cuba stopped the flights'), R.repair(v_, packed('wha')[0]))

ASIA = {'japan': 3, 'philippines': 2, 'taiwan': 3, 'china': 3, 'india': 2}
READ = ('Chinese ships operated near Japan, and Japan rose from L2 to L3. The Defense Post reports that Japan tracked the ships. Chinese ships pressed the Philippines at sea. It fired water at a boat. '
        'China, Taiwan and the Philippines are at L3, a confrontation posture. India is quiet.')
am = V.amended(READ, [{'id': 'philippines', 'was': 3, 'now': 2}], True, ASIA, {})
ok('one level moved: the rest of the longer read stays, in the words of the writer', am == 'Chinese ships operated near Japan, and Japan rose from L2 to L3. The Defense Post reports that Japan tracked the ships. Chinese ships pressed the Philippines at sea. It fired water at a boat. '
   'China and Taiwan are also at L3. The Philippines fell from L3 to L2 (warning). India is quiet.', am)
ok('... and when too little would stay, code writes it anew', V.amended('Japan is at L3. The Philippines is at L3.', [{'id': 'philippines', 'was': 3, 'now': 2}], True, ASIA, {}) == '')

# ── Dec 31 2026, second round: a claim of Moscow told as a report, a bet as something to watch, and a check that misread "but" ──
print('-- who speaks in a headline, bets, and injured people')
T_ = R.title_of
ok('the speaker at the end of a headline stays', T_('President hiding failures behind claims on the north - Moscow', 'www.example.org') == 'Moscow says: President hiding failures behind claims on the north', T_('President hiding failures behind claims on the north - Moscow', 'www.example.org'))
ok('... also an office', T_('Troops crossed the river - defense ministry', 'Reuters') == 'Defense ministry says: Troops crossed the river' and T_('Two dead in blast - officials', 'BBC') == 'Officials say: Two dead in blast')
ok('... and an outlet goes, as before', T_('Turkey denies the pullout - Horseed Media', 'Horseed Media') == 'Turkey denies the pullout' and T_('Two women killed - BBC', 'GoogleNews-EN') == 'Two women killed' and T_('A deal is near - The Moscow Times', '') == 'A deal is near')
ok('... a headline with no tail is left alone', T_('Ukraine takes a first step \u2013 a long remark on what comes after it and why', 'X') == 'Ukraine takes a first step \u2013 a long remark on what comes after it and why')
ok('the writer gets it with the speaker', R._reports('moldova', W('', 'Leader of Moldova hiding failures - Moscow', 'www.example.org'), [])[0]['headline'] == 'Moscow says: Leader of Moldova hiding failures')
ok('a report with no known outlet says so', R.pack('me', {'theatre_summary': {'syria': {'level': 4, 'display': 'Syria', 'level_reason': W('The level comes from news on Syria.', 'Forces enter the south of Syria', 'Some+search+term')}}})[0]['countries'][0]['reports'][0]['outlet'] == 'one outlet')
CU = {'countries': [{'id': 'cuba', 'country': 'Cuba', 'level': 4, 'what_happened': ['A US strike hit Cuba.'], 'since_then': ['No two outlets have reported deaths from the US strike so far, but two or more report injured people.']}]}
cu = lambda t: [x for x in R.check({'headline': 'A US strike hit Cuba', 'so_what': t, 'read': 'Cuba is at L4, a coercion posture, after the strike.', 'watch': ['Whether a second strike hits Cuba']}, CU)[1] if 'only one does' in x]
ok('"no deaths, but two or more report injured people" is what the facts say', not cu('No two outlets have reported deaths from the strike so far, but two or more report injured people.') and not cu('Two or more outlets report injured people but no confirmed deaths from the strike.'), cu('No two outlets have reported deaths from the strike so far, but two or more report injured people.'))
ok('... and "more than one outlet reports deaths" is still refused', cu('More than one outlet reports deaths from the strike.'))
ok('a bet is nothing to watch', any('speaks of a bet' in x for x in eu_(watch=['Whether drones hit a second depot in Ukraine, as traders on prediction markets price it at 89%'])[1]))
ok('sent back: a headline that says a war goes on', any('a war goes on' in x for x in eu_(headline='The ground war in Ukraine continues in the east')[2]))
import types
soon = lambda h: (datetime.now(timezone.utc) + timedelta(hours=h)).isoformat()
ok('... and a place at the end is never made a speaker', T_('Blast kills three - Kabul', 'X') == 'Blast kills three', T_('Blast kills three - Kabul', 'X'))
few = R.polish(eu_(read=good_eu['read'] + ' Three countries are at L2: the Baltic states, Greece and Romania.')[0], EU)['read']
ok('a count that takes the Baltic states as one country goes', 'Three countries' not in few and few.endswith('The Baltic states, Greece and Romania are at L2.'), few)
TL = 'Several outlets report a short New Year truce this week (Outlet A, Outlet B). Outlet A reports a breach. '
TR = {'russia': {'level': 4, 'display': 'Russia', 'level_reason': W('Its war on Ukraine keeps Russia at L4 or higher. ' + TL + 'The truce does not change Russia\u2019s level.')},
      'ukraine': {'level': 4, 'display': 'Ukraine', 'level_reason': W('Russia\u2019s war on Ukraine keeps it at L4 or higher. ' + TL + 'The level comes from news on Russian attacks on Ukraine.')}}
tr_f, tr_m = R.pack('europe', {'theatre_summary': TR})[:2]
ok('a short truce in the tracker is the first thing that the writer reads', all(c['what_happened'][0].startswith('Several outlets report a short New Year truce') for c in tr_f['countries']), [c['what_happened'] for c in tr_f['countries']])
ok('... and it is the main event, so Europe alone is written again', 'truce' in (tr_m['events'].get(tr_m['lead']) or ''), tr_m['events'])
ok('... but not a truce that is only possible', not R._truce('Several outlets report a possible truce this week') and R._truce('Several outlets report a short New Year truce this week (Outlet A).'))
told_ = lambda t: [x for x in eu_(so_what=t)[1] if 'says what someone' in x]
ok('a speaker may say "must"', not told_("Ukraine's foreign minister says elections in Ukraine must not be part of the talks."), told_("Ukraine's foreign minister says elections in Ukraine must not be part of the talks."))
ok('... and the page itself may not', told_('Elections in Ukraine must not be part of the talks, the minister says.') and told_('Europe should prepare for more drones over Ukraine.'))
BO = {'countries': [{'id': 'burkina_faso', 'country': 'Burkina Faso', 'level': 4, 'what_happened': ['Armed men killed 30 civilians in Burkina Faso.']}, {'id': 'mozambique', 'country': 'Mozambique', 'level': 4, 'what_happened': ['Attackers killed 42 people in Mozambique.']}]}
bo = R.complete({'headline': 'Armed men killed 30 civilians in Burkina Faso', 'so_what': 'The attacks add to a long war.', 'read': 'Armed men killed 30 civilians in Burkina Faso. Attackers killed 42 people in Mozambique. Both countries are at L4, a coercion posture.', 'watch': []}, BO)['read']
ok('"Both countries are at L4" is not said a second time', bo.endswith('Both countries are at L4, a coercion posture.'), bo)
import voice_levels as VL_
ok('"In DR Congo, there was fighting"', VL_.placed('drc', 'There was fighting in Uvira this week.') == 'In DR Congo, there was fighting in Uvira this week.', VL_.placed('drc', 'There was fighting in Uvira this week.'))
L4_ = lambda i, c, lv=4: {'id': i, 'country': c, 'level': lv, 'what_happened': ['A strike hit %s.' % c]}
SEVEN = {'countries': [L4_('yemen', 'Yemen', 5), L4_('iran', 'Iran'), L4_('iraq', 'Iraq'), L4_('kuwait', 'Kuwait'), L4_('lebanon', 'Lebanon'), L4_('egypt', 'Egypt', 3)]}
lead_ = lambda h: [x for x in R.check({'headline': h, 'so_what': 'The strike tests the talks.', 'read': 'Yemen is at L5.', 'watch': []}, SEVEN)[1] if 'does not name' in x]
ok('a headline may tell the main event of any country at L4 or higher, wherever the alphabet puts it', not lead_('A strike killed a commander outside Beirut, Lebanon') and not lead_('A strike hit Yemen'), lead_('A strike killed a commander outside Beirut, Lebanon'))
ok('... and not the event of a country at L3', lead_('A strike hit a port in Egypt'))
quiet_ = lambda t: [x for x in eu_(so_what=t)[1] if 'quiet' in x]
ok('"until a truce holds for 7 quiet days" calls nobody quiet', not quiet_('Ukraine stays at L4 until a truce holds for 7 quiet days.'), quiet_('Ukraine stays at L4 until a truce holds for 7 quiet days.'))
ok('... and "Ukraine is quiet" is still refused', quiet_('Ukraine is quiet this week.'))
ok('... also when the headline gives only the city', not lead_("Israel killed a commander in a strike outside Beirut and hit a bus near Tripoli"), lead_("Israel killed a commander in a strike outside Beirut and hit a bus near Tripoli"))
ok('... but a group alone is no place', lead_('Israel killed a Hizballah commander'))
city_ = R.check({'headline': 'Israel killed a commander in a strike outside Beirut', 'so_what': "The commander led Lebanon's largest armed group, so the group is weaker. People in the south fear more strikes.", 'read': 'x', 'watch': []},
                {'countries': [L4_('israel', 'Israel', 3), L4_('lebanon', 'Lebanon')]})
ok('a headline on Beirut keeps its explanation on Lebanon', 'leaves the event' not in ' '.join(city_[2]), city_[2])
MX = {'countries': [L4_('yemen', 'Yemen', 5), L4_('iraq', 'Iraq'), L4_('kuwait', 'Kuwait'), L4_('egypt', 'Egypt', 3)]}
one_ = {'headline': 'A strike hit a port in Yemen', 'so_what': 'Ships leave the port of Aden. Food gets scarce in the south.', 'read': 'x', 'watch': ['Whether a second strike hits Yemen']}
two_ = {'headline': 'A strike hit a factory in Egypt', 'so_what': 'Workers in the city lose their jobs.', 'read': 'A strike hit Yemen, which is at L5, active conflict. A strike hit Iraq. Iraq is at L4, a coercion posture. A strike hit Kuwait. Kuwait is also at L4. Egypt is at L3.', 'watch': ['Whether a second strike hits Yemen']}
mend = R.repair(R.check(two_, MX)[0], MX, [one_])
ok('a headline from the other draft brings its own "so_what"', mend and mend['headline'] == one_['headline'] and mend['so_what'] == one_['so_what'], mend)
ok('... and the event of the old headline stays in "read"', mend and mend['read'].startswith('A strike hit a factory in Egypt. '), mend)
MM = {'levels': {'yemen': 5}, 'events': {}, 'lead': 'yemen'}
rec_ = lambda **kw: dict({'view': one_, 'prompt_version': R.PROMPT_VERSION, 'levels_at_write': {'yemen': 5}, 'fingerprint': R.fingerprint(MM), 'voice_version': '2.8.2'}, **kw)
ok('a text that code mended is written again once by newer rules', R.decide(rec_(style_flags=['code took out: x']), MM, 0)[0] == 'upgrade')
ok('... and no other text is', R.decide(rec_(style_flags=['Haiti: no event']), MM, 0)[0] == 'reuse' and R.decide(rec_(style_flags=['code took out: x'], voice_version=R.__version__), MM, 0)[0] == 'reuse')
real_pm = sys.modules.get('prediction_markets')
sys.modules['prediction_markets'] = types.SimpleNamespace(latest=lambda: {'items': [
    {'id': 'a', 'label': 'A strike', 'pages': ['region:me'], 'flags': [{'kind': 'move', 'text': 'up'}], 'headline': {'odds': 89, 'ends': soon(9), 'ends_label': 'Dec 31', 'question': 'Strike by Dec 31?'}},
    {'id': 'b', 'label': 'A capture', 'pages': ['region:me'], 'flags': [{'kind': 'move', 'text': 'up'}], 'headline': {'odds': 56, 'ends': soon(900), 'ends_label': 'Feb 7', 'question': 'Capture by Feb 7?'}}]})
bets = real_markets('me')[0]
if real_pm:
    sys.modules['prediction_markets'] = real_pm
else:
    del sys.modules['prediction_markets']
ok('odds that end within two days stay out, and the others carry their date', [(x['question'], x['until'], x['exact_question']) for x in bets] == [('A capture', 'Feb 7', 'Capture by Feb 7?')], bets)

# ── 6. the month's budget ───────────────────────────────────────────────
ledger = {}


def redis(cmd, key, *rest):
    h = ledger.setdefault(key, {})
    if cmd == 'HGET':
        return h.get(rest[0])
    if cmd == 'HINCRBYFLOAT':
        h[rest[0]] = str(float(h.get(rest[0], 0)) + float(rest[1]))
        return h[rest[0]]


B._call = redis
os.environ['UPSTASH_REDIS_URL'] = 'x'
day = lambda d, h=12: datetime(2027, 1, d, h, tzinfo=timezone.utc)
quiet = contextlib.redirect_stdout(io.StringIO())
with quiet:
    ok_first = B.allow('gpi', now=day(1))
    B.add('gpi', 0.60, now=day(1))
    a = B.allow('gpi', now=day(1)), B.allow('regional', now=day(1)), B.allow('regional', event=True, now=day(1)), B.allow('gpi', now=day(2))
ok('an empty month: everyone may write', ok_first)
ok('ahead of the line: the world page waits, a regional page and an event do not, and tomorrow it goes on', a == (False, True, True, True), a)

ok('14 news rewrites a day, 5 for one region; one and two of them stay free for a rise to L4 or higher',
   R._caps('event', 'me') == [('me:event', 4), ('event', 12)] and R._caps('event', 'me', rise=True) == [('me:event', 5), ('event', 14)], (R._caps('event', 'me'), R._caps('event', 'me', rise=True)))
# Every writer asks for all it may, every day of a 31-day month (cost a call: the highest in the logs).
ledger.clear()
ASK = [('gpi', 0.097, 5, False), ('gpi', 0.097, 1, True), ('tracker', 0.057, 4, False), ('country', 0.001, 44, False), ('shock', 0.0007, 28, False),
       ('regional', 0.013, R.PAGE_TOTAL_CAP * 2, False), ('regional', 0.013, R.UPGRADE_CAP * 2, False), ('regional', 0.013, R.EVENT_TOTAL_CAP * 2, True)]
free = sum(usd * times for _, usd, times, _e in ASK) * 31
refused_events = 0
with contextlib.redirect_stdout(io.StringIO()):
    for d in range(1, 32):
        for writer, usd, times, event in ASK:
            for _ in range(times):
                if B.allow(writer, event=event, now=day(d)):
                    B.add(writer, usd, now=day(d))
                elif event:
                    refused_events += 1
    B._said.clear()
total = float(ledger['voice:spend:2027-01']['total'])
ok('the busiest month: $%.2f with the budget, $%.2f without it' % (total, free), total < 19.8, total)
ok('... and on the 31st there is still room for an event', B.ROUTINE_USD + B.ABOVE_LINE['event'] > 19 and refused_events < 31 * 16 * 0.75, refused_events)
print('     events refused in that month: %d of %d' % (refused_events, 31 * R.EVENT_TOTAL_CAP * 2))
sys.exit(bool(fails))
