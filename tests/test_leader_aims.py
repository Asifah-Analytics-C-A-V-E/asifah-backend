"""Jan 1 2027: two pages said that the government of Israel fell. The headline was "Netanyahu Mobilizes Protests to Topple
Eisenkot Government". An aim, a plan, a threat or an act against somebody else is no exit, for no leader in the table.
Run: python tests/test_leader_aims.py"""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import leader_exit as L  # noqa: E402

NOW = datetime(2027, 1, 2, 1, 0, tzinfo=timezone.utc)
fails = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  -> %s' % (got,)))
    if not ok:
        fails.append(name)


# Real headlines, most from December 2026 and January 2027, and the same aim in other languages
REAL = """Netanyahu Mobilizes Protests to Topple Eisenkot Government in Israel
Unseated Israeli PM Netanyahu calls for protests against Eisenkot
Bisakah Demo Israel Lengserkan Pemerintahan PM Gadi Eisenkot?
Netanyahu-backed protests test Israel's hopes
Thousands rally against Eisenkot as Netanyahu urges protesters to topple government
2026 year in review: How ousting of Netanyahu gave way to new wave of political incitement in Israel
Netanyahu-led unrest poses early test for Israel's new government
Netanyahu Vows Street Battles to Bring Down Israeli Regime's New Government
Netanyahu vows to escalate opposition as Israel faces political turmoil, street protests
Eisenkot becomes Israel's prime minister, Knesset ousts Netanyahu
Netanyahu Vows to Bring Down Eisenkot Government as Israel Faces Fresh Wave of Violent Protests
Eisenkot walks out, Gantz leads in - and bets on compromise
Iran's next supreme leader won't 'last long' without my approval, Trump says
Mojtaba Khamenei and Vahidi Targeted in Mashhad Bunker, NYT Says - ClashReport
Mojtaba Khamenei targeted in attack: Has Iran's supreme leader survived? - Nacionale
US, Israel launch massive strikes on Iran targeting supreme leader - The Standard (HK)
US and Israel strike Iran, target Mojtaba Khamenei in escalation after 10 months of fighting - New York Post
Trump Iran strike: nuclear sites or regime leaders - Israel Hayom
Tehran says scientists assassinated: Israel's history of killings in Iran - Al Jazeera
Trump calls Iran's IRGC "cancer" that must be "eradicated" as US-Israel launch fresh strikes in Iran - ANI News
ישראל ניסתה לחסל את חמינאי
מבצע "ברית אמת": מתקפה אמריקנית וישראלית באיראן - ישראל ניסתה לחסל את חמינאי - היום
Mojtaba Khamenei wounded & disfigured after deadly Tehran strike. Will he be able to steer Iran?
Mojtaba Khamenei 'came within seconds' of death after he stepped outside 'for errand'
Did Iran Accidentally Confirm Mojtaba Khamenei Is Dead? 'Martyrs' Mural Triggers Global Buzz (WATCH)
Iran's New Supreme Leader Mojtaba Khamenei Injured But Alive, Survives Strike That Killed His Father
Mojtaba Khamenei survives US-Israel attack: Report
Mojtaba Khamenei, seen as possible next supreme leader, has survived attacks on Iran
Mojtaba Khamenei escaped with his life because he went outside
Iran is plotting to assassinate Syria's al-Sharaa, Israel warns
Syria foils two Islamic State plots to assassinate President al-Sharaa
Several Assassination Attempts Targeted Syria's al-Sharaa, Ministers: UN
Syria Reportedly Foiled ISIS Plots on Sharaa's Life
Reuters: Syria foils two ISIS plots to assassinate new leader
UN report reveals five assassination plots against Syrian president, ministers foiled
Netanyahu: We will bring down this government
Trump says Iran government has fallen apart
Trump: Iranian regime will fall
US strikes aim to topple Iranian government
المعارضة الإسرائيلية تسعى لإسقاط حكومة آيزنكوت
نتنياهو يحشد الاحتجاجات لإسقاط حكومة آيزنكوت في إسرائيل
نتنياهو يتعهد بإسقاط حكومة آيزنكوت
נתניהו: נפיל את ממשלת איזנקוט
נתניהו מגייס הפגנות כדי להפיל את ממשלת איזנקוט
נתניהו קורא להפלת הממשלה
Netanyahu convoca protestas para derrocar al gobierno de Eisenkot
Netanyahou mobilise pour renverser le gouvernement Eisenkot
Нетаньяху призывает свергнуть правительство Айзенкота
Netanyahu, Eisenkot hükümetini devirmek için protesto çağrısı yaptı""".split('\n')
read = [(s, t) for t in REAL for s in L.T if L.events(t, s)]
check('%d real headlines give no exit in any of %d countries' % (len(REAL), len(L.T)), not read, read)

# The same traps, and plain exits, with each leader's name
LEADERS = {'israel': ('Eisenkot', 'Israeli'),
           'iran': ('Mojtaba Khamenei', 'Iranian'),
           'lebanon': ('Nawaf Salam', 'Lebanese'),
           'syria': ('al-Sharaa', 'Syrian'),
           'us': ('Trump', 'US'),
           'egypt': ('Sisi', 'Egyptian'),
           'saudi_arabia': ('Mohammed bin Salman', 'Saudi'),
'turkey': ('Erdogan', 'Turkish'),
           'russia': ('Putin', 'Russian'),
           'ukraine': ('Zelenskyy', 'Ukrainian'),
           'pakistan': ('Asim Munir', 'Pakistani'),
           'venezuela': ('Delcy Rodriguez', 'Venezuelan'),
           'uk': ('Burnham', 'British'),
           'canada': ('Carney', 'Canadian'),
           'india': ('Modi', 'Indian'),
           'south_korea': ('Lee Jae-myung', 'South Korean'),
           'taiwan': ('Lai Ching-te', 'Taiwanese'),
           'china': ('Xi Jinping', 'Chinese')}
NOT = """Netanyahu mobilizes protests to topple {n} government
Rivals launch campaign to oust {n}
Opposition vows to topple {n}
Opposition vows to bring down {n} government
Opposition seeks to unseat {n}
Opposition aims to remove {n} from office
Opposition moves to oust {n}
Army chiefs met to topple {n}
Soldiers were ready to overthrow {n}
Hundreds rally to oust {n}
US and Israel launch strikes to kill {n}
US and Israel strike Iran to kill {n}
CIA hatched operation to assassinate {n}
Jets took off to kill {n}, source says
Strikes aimed at killing {n}
US and Israel strike Iran, target {n}
{n} targeted in strike, condition unknown
{n} will remove army chief
{n} removes army chief
{n} ousts defence minister
{n} kills peace talks
{n} orders army to topple rebels
{n} aide killed in strike
{n} ally resigns
{n} adviser resigned over war
{n} government toppled rebels in the south, minister says
{a} government brought down enemy missiles, army says
{a} government defeated rebels, state media say
{a} government ousted militias from the capital
{a} government to fall within weeks, says rival
{a} government will fall, rival says
{a} opposition to topple government by summer
{a} opposition says it will bring down government
{a} troops ousted militants from town
{a} army arrested opposition leader
{a} army detained leader of militia
{a} army toppled government buildings
Army to seize power in neighbor, {n} warns
We will kill {n}, says rival
Rival: {n} must go
{n} will die in office, critics say
{n} survives vote to remove him
Lawmakers file to impeach {n}
Parliament set to dismiss {n}
House to vote to impeach {n}
Protesters chant to remove {n}
Rival eyes toppling {n}
Rival dreams of toppling {n} government
Trump helps topple {n}'s rival
{n} dies laughing at joke
Fall of {n} government is near, rival says
{n}'s fall would change region
Rebels fight to overthrow {n}
Protests to remove {n} spread to ten cities
Secret talks to replace {n}
Generals conspire to depose {n}""".split('\n')
YES = """{n} killed in strike
{n} dies at 70
{n} resigns
{n} ousted
{n} removed from office
{n} was assassinated in the capital
State TV confirms {n} is dead
Parliament votes to remove {n}
Parliament voted to oust {n}""".split('\n')
read = [(s, t.format(n=n, a=a)) for s, (n, a) in LEADERS.items() for t in NOT if L.events(t.format(n=n, a=a), s)]
check('%d traps for %d leaders give no exit' % (len(NOT), len(LEADERS)), not read, read)
lost = [(s, t.format(n=n)) for s, (n, a) in LEADERS.items() for t in YES if not L.events(t.format(n=n), s)]
check('%d plain exits for %d leaders still read' % (len(YES), len(LEADERS)), not lost, lost)
PLAIN = ["Ra'am topples Eisenkot government", 'Budget revolt brings down Israeli government', 'Haredi parties topple Israeli government', 'Knesset votes to topple Eisenkot government',
         'No-confidence vote topples Eisenkot', 'Israeli government ousted in no-confidence vote', 'Israeli government brought down by budget revolt', 'Israeli government collapses']
lost = [t for t in PLAIN if not L.events(t, 'israel')]
check('%d plain falls of a government still read' % len(PLAIN), not lost, lost)


class Store(dict):
    def put(self, key, value, ttl=None):
        self[key] = value


def run(rows, st=None):
    st = Store() if st is None else st
    return L.check('israel', rows, now=NOW, redis_get=st.get, redis_set=st.put)


def story(title, source, url):
    return {'title': title, 'source': source, 'url': url, 'published': (NOW - timedelta(hours=1)).isoformat()}


FELL = 'Israeli government collapses'
GOOGLE = 'https://news.google.com/rss/articles/'
own = [story(FELL, 'Haaretz', 'https://www.haaretz.com/1'), story(FELL + ' after budget vote', 'The Times of Israel', 'https://www.timesofisrael.com/2')]
check('two outlets\' own stories count', (run(own) or {}).get('event') == 'falls', run(own))
check('one own story and one from a news search do not', run([own[0], story(FELL + ' - cwibc', 'Israel+politics+when:7d', GOOGLE + '2')]) is None)
st = Store()
AIM = REAL[0]
st[L.KEY % 'israel'] = {'events': {'falls:': {'item': {'title': AIM, 'outlet': 'cwibc'}, 'outlets': ['cwibc', 'yafa news'], 'since': '2027-01-01T14:00:00+00:00', 'last': '2027-01-01T20:00:00+00:00'}}, 'spread': {}}
check('the saved false event goes at the next scan', run([], st) is None and not st[L.KEY % 'israel']['events'], dict(st))

print('%d failed' % len(fails))
sys.exit(1 if fails else 0)
