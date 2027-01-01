"""The red line "Houthi Ballistic Missile at Israel" needs a strike on Israel, not a strike elsewhere plus the word Israel."""
import contextlib, io, os, sys, types
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
try:
    import flask                                                                  # noqa: F401
except ImportError:
    f = types.ModuleType('flask'); f.jsonify = lambda *a, **k: a; f.request = None; f.Flask = object; sys.modules['flask'] = f
with contextlib.redirect_stdout(io.StringIO()):
    import rhetoric_tracker_yemen as Y
    import yemen_signal_interpreter as I

bad = 0


def check(name, ok):
    global bad
    bad += not ok
    print('ok  ' if ok else 'FAIL', name)


def scan(israel_strike, strike=5, israel_named=3):
    """The live record of Jan 1 2027, 16:14 UTC, in short."""
    return {'direct_strike_level': strike, 'maritime_level': 4, 'theatre_score': 99,
            'vector_levels': {'strike_saudi': 5, 'strike_israel': israel_strike},
            'actors': {'houthis': {'escalation_level': 5, 'top_articles': []}, 'israel': {'escalation_level': israel_named},
                       'iran': {'escalation_level': 3}, 'usa': {'escalation_level': 0}}}


def line(s):
    return next((r['status'] for r in I.interpret_signals(s)['red_lines']['triggered'] if r['id'] == 'ballistic_at_israel'), None)


def israel_read(s):
    return next(r for r in I.interpret_signals(s)['so_what']['action_reads'] if r['question'] == 'Direct strikes on Israel')


# 1. the red line
check('Riyadh hit, Israel only named: no red line', line(scan(1)) is None)
check('strike on Israel at L4: approaching', line(scan(4)) == 'APPROACHING')
check('strike on Israel at L5: breached', line(scan(5)) == 'BREACHED')
check('no target levels in an old record: no red line', line({**scan(5), 'vector_levels': None}) is None)
saudi = [r['status'] for r in I.interpret_signals(scan(1))['red_lines']['triggered'] if r['id'] == 'saudi_city_struck']
check('the Saudi red line stays breached', saudi == ['BREACHED'])

# 2. the page's answer to "Direct strikes on Israel", and the 2024 campaign it is compared with
r = israel_read(scan(1))
check('the answer takes the level of strikes on Israel', r['level'] == 1 and r['read'].startswith('No report this cycle'))
check('a strike on Israel still shows', israel_read(scan(5))['level'] == 5)
m = {h['id']: h['similarity'] for h in I.interpret_signals(scan(1))['historical_matches']}
m5 = {h['id']: h['similarity'] for h in I.interpret_signals(scan(5))['historical_matches']}
check('the campaign against Israel is no 100%% match without one (%s), and ranks higher with one (%s)'
      % (m.get('houthi_israel_ballistic_2024'), m5.get('houthi_israel_ballistic_2024')),
      (m.get('houthi_israel_ballistic_2024') or 0) < 100 and (m5.get('houthi_israel_ballistic_2024') or 0) > (m.get('houthi_israel_ballistic_2024') or 0))

# 3. the outlet's name in a short Google News link, as the feed sends it
URL = 'https://news.google.com/rss/articles/' + 'x' * 125 + '?oc=5'
HEAD, OUT = "Houthis demand evacuation of Saudi Arabia's Red Sea ports", 'Israel National News'
ITEM = ('<rss><channel><item><title>%s - %s</title><link>%s</link><pubDate>%s</pubDate><description>'
        '&lt;a href="%s" target="_blank"&gt;%s&lt;/a&gt;&amp;nbsp;&amp;nbsp;&lt;font color="#6f6f6f"&gt;%s&lt;/font&gt;'
        '</description></item></channel></rss>')
from datetime import datetime, timezone
from email.utils import format_datetime


class Resp:
    status_code = 200
    content = (ITEM % (HEAD, OUT, URL, format_datetime(datetime.now(timezone.utc)), URL, HEAD, OUT)).encode()
    text = ''

    def json(self): return {}


Y.requests.get = lambda url, **k: Resp() if 'news.google.com' in url else (_ for _ in ()).throw(OSError('no network'))
feeds, Y.RHETORIC_RSS_FEEDS = Y.RHETORIC_RSS_FEEDS, Y.RHETORIC_RSS_FEEDS[:1]
with contextlib.redirect_stdout(io.StringIO()):
    got = [a for a in Y.fetch_rhetoric_articles(3) if a['title'].startswith(HEAD)]
    res, tot = Y.classify_articles(got[:1])
check('the story is read', bool(got) and tot['maritime_max_level'] == 3)
check('"Israel National News" is the outlet, not Israel', res['israel']['statement_count'] == 0 and res['ksa']['statement_count'] == 1)

# 4. a real strike on Israel is read, and nothing else is
import israel_strike as S
HEADLINES = {
    5: '''Houthi missile hits Israel
Houthi missile hits Ben Gurion airport, several injured
Houthi drone strikes Eilat hotel, 20 wounded
Houthi missile strike kills two in Tel Aviv
Houthi missile attack on Israel injures six
Missile from Yemen hits central Israel, 4 hurt
Missile fired from Yemen lands near Ben Gurion airport
Tel Aviv hit by Houthi missile, at least three dead
Israel strikes Sanaa after Houthi missile hits Tel Aviv
Yemen's Houthis strike Israel's Eilat with drones, wounding 12
Israel's Ben Gurion airport struck by missile from Yemen
Houthi drone hits Ramon airport in southern Israel
مقتل شخصين في هجوم صاروخي حوثي على تل أبيب
سقوط صاروخ أطلقه الحوثيون في تل أبيب وإصابة 3 أشخاص
Houthi missile slams into Tel Aviv suburb
Seven wounded as Houthi drone hits Eilat
One killed in Houthi drone attack on Tel Aviv
Houthi ballistic missile strikes near Tel Aviv
Israel: Houthi missile hits empty school in Ramat Gan, central Israel
Houthi missile hits Israel, first since truce
Four hurt in Israel as missile from Yemen hits Haifa
Houthi hypersonic missile hits near Israel's main airport
Missile from Yemen strikes Israel's Ben Gurion airport perimeter
Houthi drone attack wounds 20 in Israel's Eilat
Houthi missiles hit Riyadh and Israel
One killed in Tel Aviv drone attack claimed by Houthis
Two wounded in Eilat drone strike claimed by Yemen's Houthis
Houthi missile breaches Israeli defenses, hits Haifa
Houthi missile evades interceptors, hits Ben Gurion airport
Houthi missile hits Tel Aviv, Israel vows revenge
Houthi missile hits Tel Aviv as Israel strikes Sanaa
Houthi missiles hit Riyadh, Israel hit by drone
As Israel strikes Yemen, Houthi missile hits Tel Aviv
Israel vows revenge after Houthi missile hits Haifa
Houthi drones hit Eilat, Haifa
Houthi missile hits apartment block in Haifa, killing three
Houthi missile wounds dozens in Israel, medics say
Direct hit in Tel Aviv from Houthi missile
Israel: Houthi missile strikes Ashdod, 2 dead
Israel's Eilat hit by Houthi drone, six hurt
Houthi missile hits Israeli town, two hurt
Houthi drone slams into building in Tel Aviv, one dead
Houthi missile hits Tel Aviv, Saudi Arabia condemns attack
Houthi missile lands near Israel's Ben Gurion airport
Houthi missile hits near Tel Aviv
Houthi drone hits hotel in Eilat, near Jordan border
Houthi missile hits town near Haifa''',
    4: '''Houthis launch ballistic missile at Israel, sirens in Tel Aviv
IDF intercepts missile launched from Yemen
Israeli military says it intercepted ballistic missile fired from Yemen
Houthis claim attack on Israel's Eilat port
Houthis claim responsibility for missile attack on Tel Aviv
Israel shoots down two Houthi drones over Eilat
Houthis fire missile at Israel, intercepted outside its airspace
Houthis say they targeted Ben Gurion airport with hypersonic missile
Yemen's Houthis say they attacked Israeli airport with drones
Houthi missile targeting Israel intercepted, army says
Israel intercepts Houthi missile
الحوثيون يعلنون استهداف تل أبيب بصاروخ باليستي
الجيش الإسرائيلي يعلن اعتراض صاروخ أطلق من اليمن باتجاه إيلات
القوات المسلحة اليمنية تستهدف مطار بن غوريون بصاروخ فرط صوتي
Sirens sound in Jerusalem after missile launched from Yemen
Israeli air force intercepts drone launched from Yemen
IDF: Missile from Yemen intercepted before entering Israel
Houthis launch drones at Israel's Negev
Houthis announce attack on Israel with hypersonic missile
Israeli army intercepts two missiles from Yemen
Houthis launch missile attack at Israel, IDF says it was intercepted
Israel says it shot down missile fired from Yemen
Houthis claim drone strike on Israel's Haifa port
Houthi-launched missile intercepted over Israel
Flights halted at Ben Gurion airport after missile fired from Yemen
Houthis claim attacks on Riyadh and Tel Aviv
Sirens sound in Tel Aviv as Houthis fire missile
Sirens blare across central Israel after launch from Yemen
Houthi missile sends Israelis to shelters in Tel Aviv
IDF: Missile launched from Yemen shot down over Red Sea
Missile fired from Yemen intercepted, Israeli army says
Israeli military: drone launched from Yemen intercepted outside Israel
Houthis fire missiles at Israel, Saudi Arabia
Explosions in Eilat as Houthi drones hit hotel
Houthi missile triggers sirens in Jerusalem
Israel's Arrow system intercepts Houthi missile
Houthi drone downed near Eilat
Houthis fire second missile at Israel in a day
Houthis say hypersonic missile hit Tel Aviv
Yemen's Houthis claim missile attack on Haifa port
Israel downs Houthi drone near Eilat
Houthis fire missile at Tel Aviv, Israel says it was shot down
Alarms in Beersheba after missile fired from Yemen''',
    3: '''Houthis threaten to resume attacks on Israel
Houthis vow to strike Israel if Gaza war resumes
Houthi leader warns of new attacks on Tel Aviv
الحوثيون يهددون باستهداف تل أبيب
Houthis threaten Israel over strikes on Hodeidah
Houthi chief vows more strikes on Israel
Houthis warn Israel of strikes on Tel Aviv
Houthi leader threatens attacks on Haifa''',
    0: '''Israel strikes Hodeidah port after Houthi missile attack
Israel strikes Houthi targets in Yemen
Israel bombs Sanaa airport, Houthis say
Houthi missile hits Riyadh, two killed
Houthi missile hits Israeli-linked ship in Red Sea
Houthis attack Israel-bound tanker
Houthis demand evacuation of Saudi Arabia's Red Sea ports
Houthis halt attacks on Israel after Gaza truce
Houthis suspend missile strikes on Israel
Houthis deny firing missile at Israel
Houthis could attack Israel again, analysts say
Israel braces for Houthi attack
Iran's Houthi Front Is Becoming a Strategic Threat to Israel's Red Sea Future
The Houthis Are Turning Saudi Arabia's Ports Into Weapons of Economic Pressure; Israel Is Next
Israel says Houthi drones hit Saudi refinery
Houthi attack on Riyadh raises fears in Israel
Saudi Arabia intercepts Houthi missile, Israel watches closely
Israel offers help to Saudi Arabia after Houthi missile strikes
Two years since Houthi drone hit Tel Aviv
Houthi missile attack kills three in Taiz as Israel votes
Israel kills Houthi chief of staff in Sanaa strike
Iranian missile hits Tel Aviv
Hezbollah rockets hit Haifa
UN envoy in Jerusalem discusses Houthi attacks
How Israel views Houthi strikes on Saudi Arabia
Bangladesh condemns Houthi missile attack on Riyadh that killed two
Houthi spokesman: strikes on Saudi Arabia will go on, Israel not a target now
غارات إسرائيلية على الحديدة بعد هجوم حوثي على إيلات
الحوثيون: استهداف السفن المرتبطة بإسرائيل والولايات المتحدة وبريطانيا
التحالف يعلن اعتراض صاروخ باليستي أطلقه الحوثيون باتجاه الرياض
Israel vows response to Houthi attacks
Israeli minister threatens Houthis after attack
Israel attacks Houthi missile sites in Yemen
Netanyahu: Israel will strike Houthis again
Israeli strikes kill Houthi commander behind Tel Aviv attacks
Houthis claim attacks on Saudi ports as Israel strikes Lebanon
Saudi Arabia, Israel discuss Houthi missile threat
Jerusalem Post: Houthis struck Aramco
Houthis attack Saudi Arabia, not Israel, this time
Houthi missile fired at Israel hits Saudi desert, Houthis say nothing
US, Israel strike Houthi targets after attack on ship
Yemeni government says Houthi missiles target civilians, not Israel
Houthis release Israeli ship crew
Houthi attack on Israeli-owned vessel kills two
Yemen's Houthis mourn fighters killed by Israel
Houthis sentence 17 to death for spying for Israel
Houthi court: spies helped Israel target leaders
Israel opens embassy in Somaliland, Houthis call it a target
Houthi strikes on Israel: what we know about the group
إسرائيل تشن غارات على صنعاء ردا على هجوم الحوثيين
الحوثيون يعلنون وقف الهجمات على إسرائيل
Israel's Katz warns Houthis of heavy price
Trump says Houthis will stop attacks on Israel
Iran and Houthis discuss Israel, Saudi Arabia
Israel hits Houthi power station near Sanaa
Israel, Houthis trade threats
Israel condemns Houthi attack on Riyadh
Israel Katz: Houthi attack on Saudi Arabia is a warning
Houthi attack on Saudi refinery lifts oil; Israel stocks fall
Israeli analysts study Houthi missile that hit Riyadh
Houthi missile debris falls in Sinai, Israel on alert
Israel sends air defence to UAE after Houthi drone attack
Houthis hit Saudi Arabia; Israel says it is ready
Houthi missile hits Riyadh, Israel condemns attack
Houthi missile hits Riyadh as Israel vows support
Houthi missile hits Riyadh; Israel on alert
Houthi missile hits Riyadh - Israel condemns attack
Houthi drones hit oil refinery, Israel offers help
Houthi missile strikes airport, Israel says
Houthis attack power station while Israel watches
Houthi missile kills two, Israeli minister calls for action
Houthi missile attack kills five and Israel sends condolences
Houthis strike Saudi Arabia, Tel Aviv stocks fall
Houthis fire missiles at Jeddah, Jerusalem on alert
Houthi missile lands in Jordan, Israel investigates
Houthi attack on Riyadh: Israel raises alert
Houthis hit Kuwait base with drones, Israel warns
After Houthi strike on Riyadh, Israel closes its airspace
Houthi missile hits Aramco site, sirens in Dammam, Israel condemns
IDF: Missile launched from Yemen hit Riyadh
Israel says missile fired from Yemen at Saudi Arabia was intercepted
Houthi leader killed in Sanaa, rockets hit Haifa from Lebanon
Sirens sound in Haifa as Hezbollah fires rockets
Sirens test in Tel Aviv, no link to Houthis could be found
Houthi attack on Saudi airport kills three, Israel offers condolences
Houthi missile kills two in Riyadh while Israel strikes Lebanon
Houthis claim strike on Dubai, and Israel raises readiness
Houthi drone hits Jazan port — Israel's navy deploys
Houthi missile hits Riyadh after Israel bombs Hodeidah
Saudi Arabia hit by Houthi missile, says Israel
Houthi strike on Riyadh pushes Saudi Arabia closer to Israel
Why Houthi strikes on Riyadh worry Israel
Houthi missiles hit Riyadh, a warning to Israel
Saudi-Israel talks go on despite Houthi missile strike
Houthi attacks on Riyadh may draw in Israel
Houthis hit Riyadh with missile Israel's Arrow could have stopped
Houthis attack Taiz; sirens in northern Israel over Hezbollah rockets
Israel: Houthi missile hit Riyadh from Saada
Hamas praises Houthi attack on Riyadh, slams Israel
Houthis bomb hospital, rights group says; Israel silent
Houthi drones strike Saudi base, Israel shares intelligence
Houthi missile hits school in Marib, Israel not involved
Houthi attack on tanker: Israel blames Iran
Houthis fire missile at Abu Dhabi, Israel and US help intercept
Houthi strike on Riyadh, Israeli strike on Sanaa: a week of war
Houthi missile hits Riyadh but Israel stays out
Houthi missile fired at Riyadh is shot down with Israeli help
Netanyahu condemns Houthi missile attack on Riyadh
Houthis hit Saudi refinery hours after Israel struck Hodeidah
Oil jumps as Houthi missile hits Yanbu, Israel shuts gas field
Houthi missile lands in Aqaba, near Israel's Eilat
Houthi drone crashes in Sinai near Israel border
Houthi missile falls in Egypt's Taba, close to Eilat
Houthi missile hits Jordan's Aqaba across from Eilat
Houthi drone hits Aqaba hotel near Eilat''',
}
wrong = [(w, S.level(h), h) for w, t in HEADLINES.items() for h in t.split('\n') if S.level(h) != w]
for w in wrong:
    print('     want %s got %s | %s' % w)
check('%d headlines read right' % sum(len(t.split('\n')) for t in HEADLINES.values()), not wrong)


# 5. from the feed to the red line. Country names in outlet names are never the target.
def story(head, outlet, n=125, body=''):
    u = 'https://news.google.com/rss/articles/' + 'x' * n + '?oc=5'
    d = body or '<a href="%s" target="_blank">%s</a>&nbsp;&nbsp;<font color="#6f6f6f">%s</font>' % (u, head, outlet)
    return {'title': '%s - %s' % (head, outlet), 'source': outlet, 'url': u, 'published': datetime.now(timezone.utc).isoformat(),
            'description': Y.re.sub(r'<[^>]+>|https?://\S+', ' ', d)[:300]}


def read(arts):
    with contextlib.redirect_stdout(io.StringIO()):
        res, tot = Y.classify_articles(arts)
        vec = Y._corroborate_and_split(arts)['vectors']
    return res, tot, vec, line({'direct_strike_level': vec['direct_strike'], 'vector_levels': vec,
                                'actors': {'israel': {'escalation_level': 3}, 'houthis': {'top_articles': []}}})


NAMES = ('Israel National News', 'Israel Hayom', 'The Times of Israel', 'The Jerusalem Post', 'Arab News', 'Iran International',
         'Saudi Gazette', 'Yemen Monitor', 'Yemen Online', 'Tehran Times', 'Emirates News Agency')
lit = []
for name in NAMES:
    for n in range(60, 260, 5):
        res, _, vec, rl = read([story('Houthi missile attack kills three in Taiz', name, n)])
        lit += [(name, a) for a, v in res.items() if v['statement_count'] and a not in ('houthis', 'yemen_govt')]
        lit += [(name, k) for k, v in vec.items() if v and k.startswith(('strike_', 'inbound_'))]
    if read([story('Houthi missile hits Riyadh, two killed', name), story('Houthi missile hits Riyadh, two dead', 'Reuters')])[3]:
        lit.append((name, 'red line'))
check('an outlet named after a country is never the place that was hit %s' % lit[:3], not lit)

INN = story('Houthi missile hits Israel', 'Israel National News')
_, tot, vec, rl = read([INN, story('Houthi missile hits Israel, four hurt', 'The Times of Israel')])
check('"Houthi missile hits Israel" on two outlets breaches the line', (vec['strike_israel'], rl) == (5, 'BREACHED'))
check('on Israel National News alone it is read (L5) and held at L2, like every single-outlet report',
      (read([INN])[1]['direct_strike_max_level'], read([INN])[2]['strike_israel'], read([INN])[3]) == (5, 2, None))
_, _, vec, rl = read([story('Israel intercepts Houthi missile', o) for o in ('Reuters', 'Israel Hayom')])
check('intercepted on the way: approaching', (vec['strike_israel'], rl) == (4, 'APPROACHING'))
_, _, vec, rl = read([story('Houthi missile hits Riyadh, two killed', o, body='Houthi missile hits Riyadh. Israel said it is on alert.') for o in ('Reuters', 'AP')]
                     + [story('Houthi attack on Riyadh raises fears in Israel', o) for o in ('BBC', 'CNN')])
check('a strike on Riyadh in a story that names Israel: Saudi line only', (vec['strike_saudi'], vec['strike_israel'], rl) == (5, 0, None))

print('FAILED %d' % bad if bad else 'all passed')
sys.exit(1 if bad else 0)
