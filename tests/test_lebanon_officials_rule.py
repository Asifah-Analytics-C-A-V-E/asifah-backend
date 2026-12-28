# Attacks on senior officials in Lebanon (lebanon_officials_rule.py): headlines, the rule, and a whole Lebanon scan.
# Run: python3 -I tests/test_lebanon_officials_rule.py
import os, sys
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
sys.dont_write_bytecode = True
import test_lebanon_l5_scan as T
import lebanon_officials_rule as O
RT, check, art, scan, NOW = T.RT, T.check, T.art, T.scan, datetime.now(timezone.utc)
NAMES = {'killed': O.KILLED, 'attempt': O.ATTEMPT, 'plot': O.PLOT, 'claim': O.PLOT_CLAIM, '-': None}

for line in open(os.path.join(HERE, 'lebanon_officials_headlines.txt'), encoding='utf-8'):
    if line.strip() and line[0] != '#':
        want, head = [x.strip() for x in line.rstrip('\n').split('|', 1)]
        got = O.read(head)
        check('%s: %s' % (want, head), (got[0][0] if got else None) == NAMES[want], got)
check('a 2006 killing with a year in it is old', O.read('Lebanese minister Pierre Gemayel killed in 2006 Beirut shooting') == [])


def google(a):
    return dict(a, url='https://news.google.com/rss/articles/' + a['url'][-8:])


KILLED = [art("Lebanon's prime minister killed in Beirut car bombing", 'Reuters', 1), art('اغتيال رئيس الحكومة نواف سلام بتفجير في بيروت', 'An-Nahar (AR)', 1)]
AMB = [art('US ambassador to Lebanon killed in attack on convoy', 'AP', 1), art('اغتيال السفير الأميركي ميشال عيسى في بيروت', 'LBCI', 1)]
SURVIVED = [art('US ambassador Michel Issa escapes bomb attack in Beirut', 'Reuters', 1), art('محاولة اغتيال السفير الأميركي ميشال عيسى في بيروت', 'LBCI', 1)]
PLOT = [art('Lebanese army says it foiled plot to assassinate Prime Minister Salam', 'Naharnet', 1), art('الجيش: إحباط مخطط لاغتيال رئيس الحكومة نواف سلام', 'LBCI', 1)]
CLAIM = [art("Plot to assassinate Lebanon's prime minister foiled, security source says", 'Al Arabiya', 1), art('مصادر: مخطط لاغتيال رئيس الحكومة نواف سلام', 'MTV Lebanon', 1)]
STORE = [art("Explosion in Beirut's southern suburbs was at Hezbollah arms depot, security source says", 'Al Arabiya', 1), art('منع فوج الهندسة من معاينة موقع انفجار مخزن أسلحة في الضاحية', 'MTV Lebanon', 1)]


QUIET = [art('Lebanese cabinet meets on the budget in Baabda', 'Naharnet', 5), art('Lebanon parliament sets date for budget vote', 'LBCI', 5)]


def level(r):
    return r['theatre_level']


quiet = scan(QUIET)
base = scan(T.STRIKES + QUIET)
check('before: the week with strikes is L4, the week without is L3', (level(base), level(quiet)) == (4, 3), (level(base), level(quiet)))
for name, news in (('the prime minister', KILLED), ('the US ambassador', AMB)):
    r = scan(QUIET + news)
    says = r['level_explainer']['sentence']
    check('%s is killed: L5, from a quiet week too' % name, level(r) == 5 and r['l5_rule']['on'] and r['l5_rule']['event'] == 'official_killed', (level(r), r['l5_rule']))
    check('... the level line says who, which outlets, and what brings it down', 'was killed' in says and 'Reuters' in says + 'Reuters' * (name != 'the prime minister') and 'seven days after' in says, says)
    check('... the score is not touched', r['rhetoric_score'] == quiet['rhetoric_score'], (r['rhetoric_score'], quiet['rhetoric_score']))
r = scan(QUIET + AMB)
check('... and the page names an ambassador, not a Lebanese official', 'A foreign ambassador in Lebanon was killed' in r['l5_rule']['reason'], r['l5_rule']['reason'])
r = scan(QUIET + KILLED[:1])
check('one outlet: no change, and the page says that it waits for a second', level(r) == 3 and any(k.startswith('ATTACKS ON OFFICIALS -- ') for k in r['interpretation']['so_what']['key_indicators']), (level(r), r['l5_rule']))
r = scan(QUIET + [KILLED[0], google(KILLED[1])])
check('two outlets, one with only Google\'s date: not L5 yet', level(r) == 3 and 'Google News gives the date' in r['l5_rule']['official_note'], r['l5_rule'])
r = scan(QUIET + SURVIVED)
says = r['level_explainer']['sentence']
check('the US ambassador survives an attack: L4 from a quiet week', level(r) == 4 and not r['l5_rule']['on'], (level(r), r['l5_rule']))
check('... and the level line says so', 'A foreign ambassador in Lebanon survived an attack' in says and 'L5 needs the death' in says, says)
r = scan(QUIET + PLOT)
check('the army confirms a plot: L4', level(r) == 4 and 'confirmed a plot to kill' in r['level_explainer']['sentence'], (level(r), r['level_explainer']['sentence']))
r = scan(QUIET + CLAIM)
check('only unnamed sources speak of a plot: L3 stays, and the page says what is missing', level(r) == 3 and 'has not confirmed it' in r['l5_rule']['official_note'], (level(r), r['l5_rule']['official_note']))
r = scan(T.STRIKES + QUIET + CLAIM)
check('... in a week with strikes: L4 stays', level(r) == 4)
r = scan(QUIET + STORE)
check('a weapons store and a blocked site alone: no change', level(r) == 3 and not r['l5_rule']['official_line'], level(r))
r = scan(T.STRIKES + QUIET + STORE)
check('... in a week with strikes, like Dec 28: L4 before and after', level(r) == 4 and r['rhetoric_score'] == base['rhetoric_score'], (level(r), r['rhetoric_score']))
r = scan(T.STRIKES + QUIET + SURVIVED)
check('strikes and a failed attempt: L4, and both are named', level(r) == 4 and 'Israel struck' in r['level_explainer']['sentence'] and 'survived an attack' in r['level_explainer']['sentence'], r['level_explainer']['sentence'])
r = scan(T.STRIKES + T.CLOSED + SURVIVED)
check('Beirut airport out and a failed attempt: L4, and both are named', level(r) == 4 and 'Beirut airport has stopped' in r['level_explainer']['sentence'] and 'survived an attack' in r['level_explainer']['sentence'], r['level_explainer']['sentence'])
r = scan(T.CLOSED + T.QLAYAAT + KILLED)
check('both airports out and a killing: L5, and both are named', level(r) == 5 and 'Both airports' in r['l5_rule']['reason'] and 'was killed' in r['l5_rule']['reason'], r['l5_rule']['reason'])

# v1.1.0: leaders by name
FORMER = [art('Former Lebanese prime minister Najib Mikati killed in Tripoli car bombing', 'Reuters', 1), art('اغتيال الرئيس نجيب ميقاتي في طرابلس', 'LBCI', 1)]
GEAGEA = [art('Geagea survives assassination attempt in Maarab', 'Naharnet', 1), art('نجاة سمير جعجع من محاولة اغتيال', 'LBCI', 1)]
QASSEM = [art('Israeli strike kills Hezbollah leader Naim Qassem', 'Reuters', 1), art('Hezbollah chief killed in Israeli strike on Beirut', 'France 24', 1)]
r = scan(QUIET + FORMER)
check('a former prime minister on the list is killed: L5, by name', level(r) == 5 and 'Former prime minister Najib Mikati was killed.' in r['l5_rule']['reason'] and not r['l5_rule']['official_watch'], r['l5_rule'])
r = scan(QUIET + GEAGEA)
check('a party leader survives: L4, by name', level(r) == 4 and 'Samir Geagea, the leader of the Lebanese Forces party, survived an attack.' in r['level_explainer']['sentence'], r['level_explainer']['sentence'])
T.store.clear()
r = scan(QUIET + QASSEM)
says = r['level_explainer']['sentence']
check("Hizballah's leader is killed: L5, by name", level(r) == 5 and 'Hizballah\u2019s leader, Naim Qassem, was killed.' in says, says)
act = r.get('level_act') or {}
check('... the regional summary gets the same sentence, at the same level', act.get('at') == 5 and act['say'].startswith('Hizballah\u2019s leader, Naim Qassem, was killed.') and 'An Israeli strike killed Hizballah\u2019s leader' not in says + act['say'], act)
check('... and the page says what to watch', 'Watch what his death sets off' in says and 'the Houthis in Yemen' in r['interpretation']['so_what']['watch_list'][0], says)
RT._write_crosstheater_signal(r)
check('... and the lines to Israel and Iran are lit, with the event', all(T.store.get('spoke:%s:lebanon' % h, {}).get('level') == 5 and 'Naim Qassem' in T.store['spoke:%s:lebanon' % h]['plain'] for h in ('israel', 'iran')), [k for k in T.store if 'spoke' in k])
r = scan(QUIET + FORMER)
RT._write_crosstheater_signal(r)
check('... and only for this event', not [k for k in T.store if k in ('spoke:israel:lebanon', 'spoke:iran:lebanon')])
r = scan(QUIET + [art('Hezbollah leader Naim Qassem survives Israeli strike', 'Reuters', 1), art('نجاة نعيم قاسم من غارة إسرائيلية', 'LBCI', 1)])
check('he survives: L4, and the page says what to watch', level(r) == 4 and r['l5_rule']['official_watch'] and 'survived an attack' in r['level_explainer']['sentence'], (level(r), r['l5_rule']['official_line']))
r = scan(QUIET + [art('Hezbollah chief killed in Israeli strike on Beirut', 'France 24', 1), art('Israel kills Hezbollah chief in Beirut strike', 'AP', 1)])
check('"Hezbollah chief" with no name, on two outlets: not L5', level(r) < 5 and not r['l5_rule']['on'], (level(r), r['l5_rule']))
r = scan(QUIET + [art('Israel says it killed Hezbollah leader Naim Qassem in Beirut strike', 'Reuters', 1), art('IDF says it killed Hezbollah leader Naim Qassem', 'AP', 1)])
check("only Israel's word, on two outlets: not L5, and the page says so", level(r) < 5 and 'No outlet reports it as a fact yet' in r['l5_rule']['official_note'], (level(r), r['l5_rule']['official_note']))
r = scan(QUIET + QASSEM[:1])
check('one outlet: it waits for a second', level(r) < 5 and r['l5_rule']['official_note'], (level(r), r['l5_rule']['official_note']))
r = scan(QUIET + [google(QASSEM[0]), art('Hezbollah confirms leader Naim Qassem killed in Israeli strike on Beirut', 'i24NEWS', 1)])
says = r['level_explainer']['sentence'] + (r.get('level_act') or {}).get('say', '')
check('two outlets, one with only Google\'s date: L4 for the strike, no sentence that he was killed, and the page says what is missing',
      level(r) == 4 and 'leader' not in says and 'Google News gives the date' in r['l5_rule']['official_note'], (level(r), says, r['l5_rule']['official_note']))
CHIEF = [art('Israeli air strike near Beirut kills Hezbollah military chief', 'Morning Star', 3), art('Hezbollah confirms chief of staff killed in Israeli strike south of Beirut', 'i24NEWS', 40),
         art('Israeli Strike Reportedly Kills Hezbollah Chief At His Mistress\u2019s Home', 'i24NEWS', 24)]
r = scan(QUIET + CHIEF)
check("the week of Dec 26, Hizballah's military chief: L4, as before", level(r) == 4 and not r['l5_rule']['on'] and not r['l5_rule']['official_line'], (level(r), r['l5_rule']))
r = scan(QUIET + [art('Israel threatens to kill Hezbollah leader Naim Qassem', 'Reuters', 1), art('Katz: Naim Qassem is a target for elimination', 'AP', 1)])
check("Israel's threats against him: this rule does nothing", level(r) <= 3 and not r['l5_rule']['official_line'], (level(r), r['l5_rule']))
r = scan(QUIET + [art('Hezbollah MP Ali Ammar killed in Beirut car bombing', 'Reuters', 1), art('اغتيال النائب علي عمار في بيروت', 'LBCI', 1)])
check('a Hizballah member of parliament counts by title, like the others', level(r) == 5 and 'A member of the Lebanese parliament was killed' in r['l5_rule']['reason'], (level(r), r['l5_rule']))

# v1.2.0: former presidents, and the leader of Marada
r = scan(QUIET + [art('Former Lebanese president Michel Aoun killed in Rabieh car bombing', 'Reuters', 1), art('اغتيال الرئيس السابق ميشال عون في الرابية', 'LBCI', 1)])
check('a former president is killed: L5, by name, and not as the president of today', level(r) == 5 and 'Former president Michel Aoun was killed.' in r['l5_rule']['reason'] and "Lebanon's president" not in r['l5_rule']['reason'], r['l5_rule'])
r = scan(QUIET + [art("Gunmen open fire on Sleiman Frangieh's convoy in north Lebanon", 'Naharnet', 1), art('نجاة سليمان فرنجية من محاولة اغتيال في زغرتا', 'LBCI', 1)])
check('the leader of Marada survives: L4, by name', level(r) == 4 and 'Sleiman Frangieh, the leader of the Marada Movement, survived an attack.' in r['level_explainer']['sentence'], r['level_explainer']['sentence'])
r = scan(QUIET + [art('MP Tony Frangieh killed in Zgharta shooting', 'Naharnet', 1), art('اغتيال النائب طوني فرنجية في زغرتا', 'LBCI', 1)])
check('his son counts as a member of parliament, not as him', level(r) == 5 and 'A member of the Lebanese parliament was killed' in r['l5_rule']['reason'], r['l5_rule']['reason'])
r = scan(QUIET + [art('Former president Michel Aoun to face trial over Beirut port blast', 'Reuters', 1), art('Port blast judge charges Michel Aoun over explosion that killed 220', 'AP', 1)])
check('the port blast case against Michel Aoun: this rule does nothing', level(r) == 3 and not r['l5_rule']['official_note'], (level(r), r['l5_rule']))

# How it steps down
scan(QUIET + KILLED)
later = [art("Thousands attend funeral of Lebanon's prime minister killed in Beirut", 'Reuters', 0), art("Lebanon's prime minister killed: judge opens inquiry", 'AP', 0)]
r = scan(QUIET + later, keep=True)
check('the next scan: L5 holds', level(r) == 5)
week = T.store[RT.WEEK_EVIDENCE_KEY]['threads'][O.KILLED]
check('... a funeral and an inquiry do not renew it', all('funeral' not in i['title'] and 'inquiry' not in i['title'] for by in week.values() for i in by.values()), week)
for by in week.values():
    for i in by.values():
        i['pub'] = (NOW - timedelta(days=7, hours=1)).isoformat()
r = scan(QUIET + later, keep=True)
check('seven days after the last report of the killing: back to what the other news says, L3 while the war goes on', level(r) == 3 and not r['l5_rule']['on'], level(r))

# UNIFIL's own rules and attacks on an embassy building stay as they were
for name, news in {'an attack on ordinary peacekeepers': [art('Two UNIFIL peacekeepers killed in south Lebanon blast', 'Reuters', 1), art('UNIFIL peacekeepers killed in attack in south Lebanon', 'AP', 1)],
                   'shots at an embassy building': [art('Gunman opens fire at US embassy in Beirut', 'Reuters', 1), art('Shooting outside US embassy in Beirut', 'AP', 1)]}.items():
    keep, O.read = O.read, lambda *a, **k: []
    before = scan(QUIET + news)
    O.read = keep
    after = scan(QUIET + news)
    check('%s: this rule changes nothing (L%d before and after)' % (name, level(before)), level(before) == level(after) and before['rhetoric_score'] == after['rhetoric_score'], (level(before), level(after)))
r = scan(QUIET + [art('UN chief names new head of UN presence in Lebanon as UNIFIL leaves', 'Reuters', 1), art('Last UNIFIL troops leave south Lebanon', 'AP', 1)])
check('UNIFIL leaves: nothing breaks', level(r) == 3)

print('%d failed' % T.fails)
sys.exit(1 if T.fails else 0)
