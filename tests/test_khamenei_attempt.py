"""Jan 1 2027: the Iran page said that Mojtaba Khamenei was killed. The outlets reported an attempt, and his fate was
unclear. Headlines of that night in four languages, and made-up confirmed ones, which must still read.
Run: python tests/test_khamenei_attempt.py"""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import banner_gate as B  # noqa: E402
import leader_exit as L  # noqa: E402

NOW = datetime(2027, 1, 2, 0, 30, tzinfo=timezone.utc)
fails = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  -> %s' % (got,)))
    if not ok:
        fails.append(name)


def story(title, source='Khamenei+statement+when:7d', url='https://news.google.com/rss/articles/1'):
    return {'title': title, 'source': source, 'url': url, 'published': (NOW - timedelta(hours=1)).isoformat()}


TONIGHT = 'ترامب يعلن شن هجمات واسعة على إيران ويتوعدها بمزيد من التصعيد في حال استهدفت منشآت الطاقة في المنطقة.. وإسرائيل حاولت اغتيال مجتبى خامنئي في مدينة مشهد – رأي اليوم'
NOT_DEAD = [
    TONIGHT,
    'Mojtaba Khamenei targeted in Mashhad as US, Israeli joint strikes rock Iran',
    'Mojtaba Khamenei Targeted in Mashhad Assassination Attempt, Axios Says - ClashReport',
    'US, Israel launch fresh strikes in Iran, attempt to kill Khamenei - Daily Finland',
    'US and Israel strike Iran, target Mojtaba Khamenei in escalation after 10 months of fighting - New York Post',
    'US, Israel launch massive strikes on Iran targeting supreme leader - The Standard (HK)',
    'US and Israel Renew Strikes on Iran as Khamenei Reportedly Targeted - bsinews.id',
    'Israel tried to kill Mojtaba Khamenei, fate unclear',
    'Mojtaba Khamenei killed or alive: fate unknown after Mashhad strike',
    'Iran denies Mojtaba Khamenei was killed',
    'Iran says Mojtaba Khamenei survived assassination attempt',
    'إسرائيل حاولت اغتيال مجتبى خامنئي', 'محاولة اغتيال مجتبى خامنئي في مشهد', 'فشل اغتيال مجتبى خامنئي',
    'أكسيوس: إسرائيل استهدفت مجتبى خامنئي في مشهد ومصيره غير واضح', 'إيران تنفي مقتل مجتبى خامنئي', 'إسرائيل سعت إلى اغتيال مجتبى خامنئي',
    'أنباء عن مقتل مجتبى خامنئي ومصيره مجهول',
    'اسرائیل تلاش کرد مجتبی خامنه‌ای را ترور کند', 'ترور نافرجام مجتبی خامنه‌ای در مشهد', 'سرنوشت مجتبی خامنه‌ای نامعلوم است',
    'تکذیب کشته شدن مجتبی خامنه‌ای', 'مجتبی خامنه‌ای هدف حمله در مشهد قرار گرفت',
    'ישראל ניסתה לחסל את מוג\'תבא חמינאי במשהד', 'ניסיון חיסול של מוג\'תבא חמינאי', 'מוג\'תבא חמינאי הותקף במשהד, גורלו לא ידוע', 'איראן מכחישה: מוג\'תבא חמינאי לא חוסל',
]
DEAD = ['Mojtaba Khamenei killed in Israeli strike', 'Iran\'s supreme leader Mojtaba Khamenei killed, state TV says', 'Iran confirms death of Supreme Leader Mojtaba Khamenei',
        'مقتل مجتبى خامنئي في غارة إسرائيلية', 'اغتيال مجتبى خامنئي في مشهد', 'مقتل مجتبى خامنئي في غارة استهدفت مشهد', 'مجتبی خامنه‌ای کشته شد', 'מוג\'תבא חמינאי חוסל']

read = [t for t in NOT_DEAD if L.events(t, 'iran')]
check('%d headlines on an attempt, a target, a fate or a denial are no death' % len(NOT_DEAD), not read, read)
lost = [t for t in DEAD if not [k for k, _ in L.events(t, 'iran') if k in ('killed', 'dies')]]
check('%d confirmed deaths still read' % len(DEAD), not lost, lost)


class Store(dict):
    def put(self, key, value, ttl=None):
        self[key] = value


def run(rows, st=None):
    st = Store() if st is None else st
    return L.check('iran', rows, now=NOW, redis_get=st.get, redis_set=st.put)


# One story is one outlet, also when two searches found it
AR = 'مقتل مجتبى خامنئي في غارة إسرائيلية'
check('tonight\'s story through two searches says nothing', run([story(TONIGHT, 'خامنئي+بيان+when:7d'), story(TONIGHT, 'إيران+الحرس+الثوري+when:7d')]) is None)
for tail in (' - الجزيرة', ' – رأي اليوم', ''):
    one = run([story(AR + tail, 'خامنئي+بيان+when:7d'), story(AR + tail, 'إيران+الحرس+الثوري+when:7d')])
    check('a death in one outlet, found by two searches, is not enough (%s)' % (tail.strip(' -–') or 'no outlet named'), one is None, one)
google = [story('Mojtaba Khamenei killed in Israeli strike - Reuters'), story(AR + ' – رأي اليوم', 'خامنئي+بيان+when:7d')]
check('two outlets that only a news search shows are not enough', run(google) is None)
two = run([story('Mojtaba Khamenei killed in Israeli strike', 'Reuters', 'https://www.reuters.com/a'), story(AR, 'رأي اليوم', 'https://www.raialyoum.com/b')] + google)
check('a death in two outlets counts, and both name who did it', two and two['level'] == 5 and sorted(two['outlets']) == ['reuters', 'رأي اليوم'], two)
plain = run([story('Mojtaba Khamenei killed', 'Reuters', 'https://www.reuters.com/a'), story('مقتل مجتبى خامنئي', 'رأي اليوم', 'https://www.raialyoum.com/b')])
check('a death in two outlets, with nobody named, is L4', plain and plain['event'] == 'killed' and plain['level'] == 4, plain)
own = run([story(DEAD[0], 'RSS', 'https://www.jpost.com/a'), story(DEAD[1], 'RSS', 'https://www.al-monitor.com/b')])
check('two of a tracker\'s own feeds are two outlets', own and own['event'] == 'killed', own)
check('a search is not an outlet', B.outlet_of(story('x', 'Iran+US+war+when:7d')) == '' and B.outlet_of(story('x - Reuters', 'Iran+US+war+when:7d')) == 'reuters')
check('a real name stays', B.outlet_of(story('x', 'Canal+')) == 'canal+' and B.outlet_of(story('x', 'Al Jazeera')) == 'al jazeera')

# The wrong event that is saved already
WRONG = {'since': NOW.isoformat(), 'last': NOW.isoformat(), 'outlets': ['a', 'b'], 'item': {'title': TONIGHT[:240], 'url': '', 'outlet': 'a'}}
st = Store({'leader_exit:iran': {'events': {'killed:0': WRONG}, 'spread': {'0': dict(WRONG)}}})
back = run([], st)
check('the saved wrong event goes at the next scan, with its effect', back is None and st['leader_exit:iran']['events'] == {} and st['leader_exit:iran']['spread'] == {}, (back, st))
raw = {'leader_exit': {'event': 'killed', 'level': 4, 'say': 'Two or more outlets report that he was killed.', 'why': 'It matters.', 'item': {'title': TONIGHT}}}
check('a page does not show it before that scan', L.reason(raw, 4) is None and L.also(raw, 5) == '')
check('a page shows a right one', L.reason({'leader_exit': dict(raw['leader_exit'], item={'title': DEAD[0]})}, 4) is not None)
st = Store({'leader_exit:iran': {'events': {'killed:0': dict(WRONG, item={'title': DEAD[0]})}, 'spread': {}}})
check('a right saved event stays', (run([], st) or {}).get('event') == 'killed')

print('%d failed' % len(fails))
sys.exit(1 if fails else 0)
