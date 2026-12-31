"""Iraq's agreed level rules (iraq_hold.py), on real headlines of Dec 21 to 27 2026 and on traps."""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import iraq_hold as H

NOW = datetime(2026, 12, 27, 18, 0, tzinfo=timezone.utc)


def art(title, outlet, days=1.0):
    return {'title': '%s - %s' % (title, outlet), 'url': 'https://example.com/%s' % outlet.replace(' ', ''), 'source': outlet,
            'published': (NOW - timedelta(days=days)).isoformat()}


class Store(dict):
    def read(self, key):
        return self.get(key)

    def write(self, key, value, ttl=None):
        self[key] = value
        return True


def level(arts, store=None, now=NOW, lanes=0):
    store = Store() if store is None else store
    got = H.state(arts, store.read, store.write, now=now, lanes=lanes)
    return H.country_level(got['level'], lanes), got['info']


REAL = {
    'threat': [
        'Kataib Hezbollah threatens to attack US embassy in Baghdad as commanders arrested',
        "Iraq's Kataib Hezbollah warns residents near US Embassy to 'move away'",
        'Iran-Backed Kataib Hezbollah Threatens Iraqi Prime Minister and US Embassy',
        'Kataib Hezbollah Threatens Attack on US Embassy in Baghdad After Arrests of Its Commanders',
        'Tensions Escalate in Baghdad; Kataib Hezbollah Threatens US Embassy',
        'Iraqi Government Deploys Forces as Kataib Hezbollah Warns Residents to Avoid US Embassy',
        'كتائب حزب الله تتوعد الزيدي وتحذر السفارة الأمريكية في بغداد، والعراق يقول إنه "سيضرب بيد من حديد"',
        'كتائب حزب الله تحذر سكان محيط السفارة الأميركية في بغداد والعراق يتوعد بالردع',
        'Kataib Hezbollah gives embassy staff ultimatum to leave Baghdad',
    ],
    'standoff': [
        'Fears of Imminent Clash Between Iraqi Security Forces and Kataib Hezbollah',
        'Iraq puts security forces on highest alert after militia threat',
        'Iraq Raises Forces to Highest Alert Over Kataib Hezbollah Threats',
        "Iraq vows 'iron fist' response to pro-Iran group threats",
        'Growing Tensions Between Baghdad and Tehran: Escalating Confrontation Between the Iraqi Government and Kataib Hezbollah',
        'العراق يعتقل أكثر من 10 عناصر بكتائب حزب الله ويرفع التأهب الأمني لأقصى مستوياته',
        'انتشار قوات مكافحة الإرهاب في جميع المحافظات العراقية وسط تصاعد التوتر مع كتائب حزب الله',
        'بغداد: استنفار أمني وتعثر الوساطة بين الحكومة وكتائب حزب الله',
        'الزيدي يحاصر «الكتائب» بالاعتقالات',
        'Iraqi forces surround Kataib Hezbollah base south of Baghdad',
        'Iraqi army clashes with Kataib Hezbollah fighters south of Baghdad',
    ],
    'abroad': [
        "Iraq's Kataib Hezbollah claims drone attack on US base in Kuwait",
        'Kataib Hezbollah Claims Drone Attack on US Base in Kuwait',
        "Iraq's Kataib Hezbollah claims responsibility for drone attack on Kuwait",
        'Iran-Backed Iraqi Militia Says It Struck U.S. Base in Kuwait',
        'An Iran-backed militia in Iraq claims it targeted a U.S. base in Kuwait, and other Mideast news',
        'Iranian Militia Kataib Hezbollah from Iraq claims attack on US base in Kuwait',
        'كتائب حزب الله العراقية تتبنى الهجوم الذي استهدف الكويت الخميس',
        'كتائب حزب الله تتبنى استهداف قاعدة أميركية في الكويت وتربط العملية بالهجوم الأخير على العراق',
        '"كتائب حزب الله" العراقية تتبنّى قصف "قاعدة أميركية" في الكويت',
        '«كتائب حزب الله» العراقية تتبنى هجومًا بالمسيرات ضد الكويت',
        'Drones launched from Iraq hit air base in Kuwait',
        'Israel intercepts drone launched from Iraq',
    ],
    'strike': [
        'US strike on vehicle kills four in southern Iraq',
        'Three Quds Force commanders killed in reported US strike in Iraq, officials say',
        'US strike kills 4 on Iraq highway, US official says',
        'US official says US struck a car in southern Iraq; four reported dead',
        'U.S. Strike in Iraq Kills Commander of Iran-Backed Terror Group That Kidnapped American Journalist',
        'Iraq Condemns U.S. Drone Strike Killing Three Iranians and Militia Commander',
        'Iran Condemns Suspected U.S. Airstrike in Iraq',
        'مقتل 3 إيرانيين في العراق بضربة أمريكية',
        'ضربة أميركية تستهدف قيادياً فصائليا وإيرانيين جنوبي العراق',
        'أكسيوس: الجيش الأمريكي نفذ الهجوم على سيارة في جنوب العراق واستهدف عناصر إيرانية',
        'Iraq condemns U.S. strike that killed 3 Iranians and senior militia commander',
        'Iraq PM warns US envoy after strike kills three IRGC commanders',
        'Iraqi PM tells US not to use country for attacks against neighbors after lethal drone strike',
        'Iraq condemns reported US drone strike as Baghdad increases pressure on Kataib Hezbollah',
        'US drone strike on vehicle in southern Iraq kills four, including three Iranians',
        'U.S. Airstrike in Southern Iraq Kills Four, Including Three Iranians',
        'العراق يدين هجوما بطائرة مسيرة جنوبى البلاد ويعده انتهاكا لسيادته',
        'حكومة بغداد تدين القصف الأميركي للإيرانيين بذي قار.. تجاوز فاضح!',
        '"الزيدي" يبلغ واشنطن رفض انتهاك سيادة العراق بعد ضربة ذي قار',
        'الحكومة العراقية: استهداف سيارة ذي قار انتهاك للسيادة.. وتوجيهات بالتحقيق',
        '"انتهاك للسيادة".. العراق يدين استهداف مركبة بمسيرة في ذي قار والزيدي يوجه بإجراء تحقيق فوري',
        'Turkish airstrike hits PKK position in Duhok, Iraq',
        'Iranian missiles strike Erbil in northern Iraq',
        "Iraq's largest parliamentary bloc condemns deadly US drone strike, calls for probe",
        "US strike in Iraq without Baghdad's approval kills three",
    ],
    'clash': [
        'Three killed as Iraqi army clashes with Kataib Hezbollah in Baghdad',
        'مقتل 5 في اشتباكات بين القوات الأمنية وكتائب حزب الله في بغداد',
        'Clashes between Iraqi army and PMF faction kill three in Baghdad',
    ],
    'fighting': [
        'Fighting between Iraqi forces and militias spreads to several cities',
    ],
    'takeover': [
        'Kataib Hezbollah fighters storm US embassy in Baghdad',
        'كتائب حزب الله تقتحم المنطقة الخضراء في بغداد',
    ],
    'militia': [
        'Kataib Hezbollah attack kills two Iraqi policemen in Baghdad',
    ],
}
TRAPS = [
    'Iraqi authorities arrest over 15 in raid on North Oil Company in Kirkuk',
    'Sadr urges Iran to refrain from attacking Iraqi oil shipments',
    'Iraq reports explosion involving 2 vehicles in Popular Mobilization Forces area',
    'Airstrike on Hashd al-Shaabi in Iraq: 2 dead, many injured',
    "PM Barzani challenges Baghdad over corruption, says Kurdistan is 'cleanest'",
    'Kataib Hezbollah orders fighters to stand down as mediation efforts under way after US embassy threat',
    'ISIS attack kills 3 soldiers in Diyala, Iraq',
    '«داعش» يعلن مسؤوليته عن هجوم أودى بحياة شرطي قرب كركوك',
    'US strike kills ISIS leader in Iraq',
    'December 2019 United States airstrikes in Iraq and Syria',
    'Syrian, Iraqi security forces carry out counterterrorism operations against ISIS cells',
    "Iran's top security official vows revenge against US over killing of IRGC members in Iraq",
    'Hezbollah threatens Israel over strikes in Lebanon',
    'Israeli strikes kill 5 in Gaza',
    'Iraq oil workers strike in Basra',
    'US could strike Iraq militias, officials warn',
    'Qais al-Khazali: Drop the Language of Threats',
    'صيادو «فيلق القدس» يضربون في العراق.. رسالة نار تُنذر الحوثيين',
    'Iraq condemns drone attack on Kuwait',
    'Iraq condemns attack on Kuwait as violation of its sovereignty',
    'Kuwait says drones hit US base, no casualties',
    'Drone attack hits US base in Kuwait, near Iraq border',
    'US strikes ISIS targets in Syria near Iraq border',
    'Israel strikes Syrian army positions in Daraa',
    '2003 US invasion of Iraq: how the strike on Baghdad began',
    'Remembering the US strike that killed Soleimani in Baghdad in 2020',
    'US charges Kataib Hezbollah commander over attack on troops in Jordan',
    'Iraqi court sentences militia member over killing of protesters',
    'Kataib Hezbollah, group behind 2024 Tower 22 attack in Jordan, vows revenge',
    'Mediation between Iraqi government and Kataib Hezbollah makes progress',
    "Iraq's Sudanese mediators meet PMF leaders in Baghdad",
    'Iraqi army and PMF deploy along Syrian border',
    'Iraqi forces, PMF kill 5 ISIS militants in clashes in Diyala',
    'PMF arrests drug dealers in Baghdad',
    'Iraq PM says militias must disarm by June 2027',
    'Kataib Hezbollah refuses to disarm, warns US',
    'كتائب حزب الله توعز لمقاتليها بالانسحاب بعد وساطة',
    'الوساطة بين الحكومة وكتائب حزب الله مستمرة',
    'US and Iraq jointly strike militants in Anbar',
    "US strike in Iraq with Baghdad's approval kills three",
    'US sanctions Iraqi militia leaders over attack on Kuwait',
    'Hezbollah strikes Israel from Lebanon',
    'Workers strike at US consulate in Erbil',
    'Iraq strikes oil deal with US company',
    'US airstrikes in Iraq, 2003 to today: a timeline',
    'Saudi Arabia strikes Houthi targets',
    'Rocket attack kills two soldiers in Kirkuk, Iraq',
    'Iraqi militia denies attack on Kuwait',
    'Iran-backed militias in Iraq could attack US embassy, officials fear',
]


# Written after the word lists, to see how they read new headlines.
HELD_OUT = {
    'standoff': ['Iraq arrests dozens of Kataib Hezbollah members in nationwide sweep'],
    'strike': ['Israeli jets hit militia targets in Iraq, sources say', 'قصف تركي يستهدف مواقع حزب العمال في دهوك', 'مقتل قيادي في الحشد الشعبي بضربة أمريكية في بغداد',
               'Iraq summons Iranian ambassador over drone strike in Sulaymaniyah'],
    'abroad': ['Jordan shoots down drones coming from Iraq', 'الجيش الأردني يسقط مسيرات قادمة من العراق'],
    'militia': ['Militia rocket attack kills two Peshmerga in Kirkuk'],
    'threat': ['كتائب حزب الله تهدد باستهداف القواعد الأمريكية في العراق'],
    '': ['Kataib Hezbollah says it will suspend attacks on US forces', 'Iraqi PM meets PMF chief to discuss disarmament', 'Three soldiers killed in clashes with gunmen in Basra',
         'Protesters storm Swedish embassy in Baghdad', 'Tribal clashes kill five in Maysan, Iraq', 'Kuwait summons Iraqi ambassador after drone attack',
         'العراق: القبض على منفذي الهجوم على الكويت', 'كتائب حزب الله تعلن تعليق العمليات ضد القوات الأمريكية', 'Al-Sadr rebukes Iran over strikes on Iraqi vessels',
         'US official warns Baghdad to rein in Kataib Hezbollah', 'Kataib Hezbollah commander killed in 2024 US strike remembered in Baghdad'],
}


class Headlines(unittest.TestCase):
    def test_real_headlines(self):
        for kind, heads in list(REAL.items()) + list(HELD_OUT.items()):
            for h in heads:
                self.assertEqual(H.classify(h), kind, h)

    def test_traps(self):
        for h in TRAPS:
            self.assertEqual(H.classify(h), '', h)


    def test_invented_wordings(self):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'iraq_headlines.tsv'), encoding='utf-8') as f:
            lines = f.readlines()
        for line in lines:
            if line.strip() and not line.startswith('#'):
                kind, head = line.rstrip('\n').split('\t')
                self.assertEqual(H.classify(head) or '-', kind, head)


class Levels(unittest.TestCase):
    def test_kuwait_attack_is_l3_and_two_outlets_are_needed(self):
        a = art("Iraq's Kataib Hezbollah claims drone attack on US base in Kuwait", 'Turkiye Today')
        b = art('Kataib Hezbollah Claims Drone Attack on US Base in Kuwait', 'Defense Post')
        self.assertEqual(level([a])[0], 2)
        self.assertEqual(level([a, a])[0], 2)
        self.assertEqual(level([a, b])[0], 3)
        self.assertEqual(level([a, dict(b, title='Kataib Hezbollah Claims Drone Attack on US Base in Kuwait - Telegram', source='Telegram')])[0], 2)

    def test_strike_needs_baghdads_no(self):
        hit = [art('US strike on vehicle kills four in southern Iraq', 'BBC', 5), art('U.S. Airstrike in Southern Iraq Kills Four, Including Three Iranians', 'AP', 5)]
        no = [art('Iraq condemns U.S. strike that killed 3 Iranians and senior militia commander', 'NBC News', 5), art('حكومة بغداد تدين القصف الأميركي للإيرانيين بذي قار', '964', 5)]
        yes = [art("US strike in Iraq with Baghdad's approval kills three", 'BBC', 5), art("US airstrike in Iraq had Iraq's approval, officials say", 'AP', 5)]
        self.assertEqual(level(hit)[0], 3)
        self.assertEqual(level(hit + no[:1])[0], 3)
        self.assertEqual(level(hit + no)[0], 4)
        self.assertEqual(level(hit + yes)[0], 2)

    def say(self, arts, store=None, now=NOW):
        lv, info = level(arts, store, now)
        return lv, next(e['say'] for e in info['events'] if e['id'] == 'strike')

    def test_the_sentence_says_what_the_reports_say(self):
        """Dec 28: the page said "without Baghdad's approval", and no report did. They said that Iraq condemned it."""
        first = [art('US strike on vehicle kills four in southern Iraq', 'BBC', 6), art('U.S. Airstrike in Southern Iraq Kills Four, Including Three Iranians', 'AP', 5.9)]
        now = NOW - timedelta(days=0.5)
        hit = first[:1] + [art('US strike on vehicle kills four in southern Iraq', 'CNN', 5)]
        cases = [
            ([art('Iraq condemns U.S. strike that killed 3 Iranians and senior militia commander', 'NBC News', 4.9), art('Iraq condemns deadly Dhi Qar drone strike as breach of sovereignty', '964media', 4.8)],
             4, 'a foreign strike hit Iraq on December 21 and Baghdad condemned it'),
            ([art('US strike in Iraq was carried out without Iraqi approval', 'NBC News', 4.9), art('US airstrike hit southern Iraq without the approval of Baghdad, officials say', 'AFP', 4.8)],
             4, 'a foreign strike hit Iraq on December 21 without Baghdad\u2019s approval'),
            ([art('US strike in Iraq was carried out without Iraqi approval', 'NBC News', 4.9), art('Iraq condemns US strike in Dhi Qar', 'AFP', 4.8)],
             4, 'a foreign strike hit Iraq on December 21 and Baghdad condemned it'),
            ([], 3, 'a foreign strike hit Iraq on December 21, and the reports do not say if Baghdad approved it'),
        ]
        for more, lv, say in cases:
            self.assertEqual(self.say(hit + more, now=now), (lv, say))
        self.assertEqual(H.with_striker(cases[0][2], cases[0][0][0]['title']), 'a US strike hit Iraq on December 21 and Baghdad condemned it')
        # Dec 31: "reported US strike" in the headline, and the US did not claim it. The page says "reported" too.
        self.assertEqual(H.with_striker(cases[0][2], 'Iran claims all four killed in reported US strike in Iraq were Iranians targeted for nationality'),
                         'a reported US strike hit Iraq on December 21 and Baghdad condemned it')
        self.assertEqual(H.with_striker(cases[0][2], 'Suspected Israeli drone strike hits PMF base in Anbar'),
                         'a reported Israeli strike hit Iraq on December 21 and Baghdad condemned it')
        self.assertEqual(H.with_striker(cases[0][2], 'Iranian strike hits Erbil'), 'an Iranian strike hit Iraq on December 21 and Baghdad condemned it')
        congress = [{'title': 'US strike in Iraq without congressional approval kills three', 'outlet': o} for o in ('A', 'B')]
        self.assertNotEqual(H._no_of(congress), 'unapproved')
        self.assertEqual(H._no_of([{'title': 'US strike in Dhi Qar is a violation of Iraqi sovereignty', 'outlet': 'A'}]), 'sovereignty')
        self.assertEqual(H._no_of([{'title': 'Iraq summons US envoy after strike', 'outlet': 'A'}]), 'objected')

    def test_the_day_of_the_strike(self):
        no = lambda d: [art('Iraq condemns US strike in Dhi Qar', 'AP', d), art('Baghdad condemns US airstrike', 'BBC', d)]
        s = Store()
        self.assertIn('on December 25 and', self.say(no(2), s)[1])
        self.assertIn('on December 25 and', self.say(no(-3), s, NOW + timedelta(days=4))[1])          # a later report keeps the day
        self.assertIn('hit Iraq and', self.say(no(-9), s, NOW + timedelta(days=10))[1])               # too long ago: no day
        self.assertIn('hit Iraq and', self.say(no(6.5) + no(4))[1])                                    # older reports may be out of the week
        late = {'title': 'Iraq condemns US strike in Dhi Qar', 'url': 'https://example.com/a', 'published': '2026-12-25T22:30:00+00:00'}
        self.assertIn('on December 26 and', self.say([dict(late, source='AP'), dict(late, source='BBC')])[1])      # the day in Iraq

    def test_a_record_of_december_27_keeps_its_level(self):
        """The live record holds True and no day. The words change, and the level and its end do not."""
        old = {'since': '2026-12-21T16:43:00+00:00', 'last': '2026-12-26T11:48:03+00:00', 'outlets': 2, 'refused': True, 'harm': None, 'place': None,
               'item': {'title': 'Iraq condemns U.S. strike that killed 3 Iranians and senior militia commander', 'outlet': 'NBC News', 'url': ''}, 'items': []}
        s = Store({H.KEY: {'events': {'strike': old}, 'version': H.__version__, 'last_scan': NOW.isoformat(), 'quiet_from': NOW.isoformat()}})
        self.assertEqual(H.__version__, '1.1.0')            # a new version drops the record, and with it the reports of Dec 21
        for hours in (24, 30, 100):
            self.assertEqual(self.say([], s, NOW + timedelta(hours=hours)), (4, 'a foreign strike hit Iraq on December 21 and Baghdad condemned it'))
        more = [art('US strike on vehicle kills four in southern Iraq', 'BBC', 0), art('U.S. Airstrike in Southern Iraq Kills Four', 'AP', 0)]
        self.assertEqual(self.say(more, s, NOW + timedelta(hours=101)), (4, 'a foreign strike hit Iraq on December 21 and Baghdad condemned it'))
        self.assertEqual(level([], s, NOW + timedelta(days=9))[0], 2)

    def test_seven_days_from_the_newest_report(self):
        s = Store()
        arts = [art("Iraq's Kataib Hezbollah claims drone attack on US base in Kuwait", 'A', 0.1), art('Kataib Hezbollah Claims Drone Attack on US Base in Kuwait', 'B', 0.1)]
        self.assertEqual(level(arts, s)[0], 3)
        self.assertEqual(level([], s, NOW + timedelta(days=6.8))[0], 3)
        self.assertEqual(level([], s, NOW + timedelta(days=7))[0], 2)

    def test_l1_after_thirty_quiet_days_and_a_gap_is_not_quiet(self):
        s, lv = Store(), None
        for d in range(0, 32):
            lv = level([], s, NOW + timedelta(days=d))[0]
            self.assertEqual(lv, 1 if d >= 30 else 2, d)
        s = Store()
        level([], s)
        self.assertEqual(level([], s, NOW + timedelta(days=31))[0], 2)

    def test_lanes_stop_at_l3(self):
        self.assertEqual([level([], lanes=n)[0] for n in range(6)], [2, 2, 2, 3, 3, 3])

    def test_l5(self):
        two = lambda t: [art(t, 'A'), art(t, 'B')]
        self.assertEqual(level(two('Fighting between Iraqi forces and militias spreads to several cities'))[0], 5)
        self.assertEqual(level(two('Kataib Hezbollah fighters storm US embassy in Baghdad'))[0], 5)

    def test_any_error_rests_at_l2(self):
        def broken(_):
            raise RuntimeError('no store')
        self.assertEqual(H.state([], broken, broken, now=NOW)['level'], 2)

    def test_iran_line_reads_the_militias_and_never_a_strike(self):
        strike = [art('US strike on vehicle kills four in southern Iraq', 'BBC'), art('Iraq condemns US strike in Dhi Qar', 'AP'), art('Iraq condemns US airstrike as breach of sovereignty', 'NBC')]
        lv, info = level(strike)
        self.assertEqual((lv, H.iran_line(info)['level']), (4, 0))
        kuwait = [art("Iraq's Kataib Hezbollah claims drone attack on US base in Kuwait", 'A'), art('Kataib Hezbollah Claims Drone Attack on US Base in Kuwait', 'B')]
        line = H.iran_line(level(kuwait)[1])
        self.assertEqual(line['level'], 3)
        self.assertTrue(line['signal_url'].startswith('https://') and 'Kuwait' in line['top_signal'] and line['plain'])
        self.assertFalse(H.names_israel(level(kuwait)[1]))
        self.assertTrue(H.names_israel(level([art('Israel intercepts drone launched from Iraq', 'A'), art('Drones launched from Iraq hit Eilat in Israel', 'B')])[1]))


class Approval(unittest.TestCase):
    """Whose approval a headline means. Invented headlines, except the two that say that Iraq condemned the strike."""
    NO = [
        "US strike in Iraq without Baghdad's approval kills three",
        'US airstrike in Iraq came without Baghdad’s approval, officials say',
        'US strike in Iraq was carried out without Iraqi approval',
        'US strike in Dhi Qar came without prior Iraqi approval',
        "US strike in southern Iraq lacked Baghdad's consent",
        'US strike in Iraq had no Iraqi government approval, official says',
        'US airstrike hit southern Iraq without the approval of Baghdad, officials say',
        'US airstrike in Iraq carried out without the consent of the Iraqi government',
        'US struck Iraq without informing Baghdad, officials say',
        'US did not inform Baghdad before strike in Iraq',
        'US airstrike in Iraq was not coordinated with Baghdad',
        'Iraq says it did not approve US strike',
        'Baghdad never authorized US airstrike in Dhi Qar',
        "US drone strike in Iraq without Zaidi's permission kills four",
        "US airstrike in Iraq without Iraq's prior consent",
        "Turkish airstrike hits Duhok in Iraq without Baghdad's consent",
        'US strike kills four in Iraq without approval',
        'US airstrike in Iraq without coordination with Baghdad',
        "Israeli strike hits Iraq without Iraqi government's permission",
        'ضربة أميركية في ذي قار بالعراق دون موافقة بغداد',
        'قصف أميركي في العراق من دون علم الحكومة',
        'Iraq condemns U.S. strike that killed 3 Iranians and senior militia commander',
        'Iraq condemns US strike carried out without congressional approval',
        'US strike in Iraq had no approval from Baghdad, officials say',
        'Baghdad was not informed of US strike in Dhi Qar',
        'Iraq was not consulted before US airstrike, PM says',
        'US airstrike in Iraq, not coordinated with Baghdad, kills four',
        "Turkey bombs PKK in northern Iraq without Baghdad's approval",
    ]
    UNSAID = [
        'US strike in Iraq without congressional approval kills three',
        'US strike in Iraq without Congress approval kills three',
        "US strike in Iraq without Congress' approval kills three",
        "US strike in Iraq without Congress's approval draws fire",
        'US strike in Iraq came without the approval of Congress',
        'US airstrike in Iraq without approval from Congress',
        'US airstrike in Iraq without UN approval kills four',
        'US airstrike in Iraq without U.N. approval kills four',
        'US airstrike in Iraq without the consent of the UN Security Council',
        'US strike in Iraq without Senate approval kills three',
        'US strike in Iraq without approval by the Senate',
        'Democrats say US strike in Iraq came without approval',
        'US strike in Iraq without authorization, Congress members say',
        'US airstrike in Iraq without war powers authorization, lawmakers say',
        'US airstrike in Iraq without NATO coordination',
        "US strike in Iraq came without Iran's permission to retaliate",
        "US strike in Iraq without parliament's approval, critics say",
        'ضربة أميركية في العراق دون موافقة الكونغرس',
        'ضربة أميركية في العراق بدون موافقة مجلس الأمن',
        'US strike on vehicle kills four in southern Iraq',
    ]
    YES = [
        "US strike in Iraq with Baghdad's approval kills three",
        "US airstrike in Iraq had Iraq's approval, officials say",
        'US strike in Iraq had Iraqi approval but not without congressional approval row',
        'US airstrike in Iraq with the consent of Baghdad',
        'US and Iraq jointly strike militants in Anbar',
    ]
    OTHER = [
        "Iran-backed militia strikes US base in Iraq without Baghdad's approval",
        'Kataib Hezbollah attacks US embassy in Baghdad without Iraqi government approval',
        "US jets cross Iraqi airspace to strike Iran without Baghdad's permission",
        "US will not strike Iraq without Baghdad's approval",
        "No US strike in Iraq without Baghdad's approval, Pentagon says",
        "US could strike Iraq without Baghdad's approval, official warns",
        "US strike on ISIS in Iraq came without Baghdad's approval",
        'العراق: لا ضربات دون موافقة بغداد',
    ]

    def two(self, title):
        return level([art(title, 'A', 1), art(title, 'B', 1)])

    def test_baghdads_no(self):
        for t in self.NO:
            self.assertEqual((H.classify(t), H._refused(t), self.two(t)[0]), ('strike', True, 4), t)
        self.assertEqual(level([art(self.NO[0], 'A', 1)])[0], 2)          # one outlet is not enough

    def test_the_approval_of_congress_or_the_un_is_another_matter(self):
        for t in self.UNSAID:
            self.assertEqual((H.classify(t), H._refused(t), self.two(t)[0]), ('strike', False, 3), t)

    def test_baghdads_yes(self):
        for t in self.YES:
            self.assertNotEqual(H.classify(t), 'strike', t)
            self.assertFalse(H._refused(t), t)

    def test_no_strike_on_iraq_by_a_foreign_state(self):
        for t in self.OTHER:
            self.assertFalse(H.classify(t) == 'strike' and H._refused(t), t)
            self.assertLess(self.two(t)[0], 4, t)

    NO_TARGET = [
        'US strikes militia in Iraq without informing Baghdad',
        'US strikes Kataib Hezbollah in Iraq without informing Baghdad',
        "US airstrike hits Iran-backed militia in Iraq without Baghdad's approval",
        "US drone strike kills Kataib Hezbollah commander in Iraq without Baghdad's consent",
        'US bombs PMF base in Iraq without Iraqi approval',
        "US strike on militia headquarters in Anbar came without Baghdad's approval",
        "US airstrikes target Iraqi militias without Baghdad's knowledge",
        'Israel strikes Kataib Hezbollah in Iraq without informing Baghdad',
        "Iraq condemns Israel's strike on militia in northern Iraq",
        "Kataib Hezbollah commander killed in US strike carried out without Baghdad's approval",
        'Militia fighters killed as US strikes Iraq without consent of Baghdad',
        "US strikes militia targets in Iraq without Baghdad's approval, PM says",
        "Militia base hit in US airstrike on Iraq without Baghdad's permission",
        'ضربة أميركية في العراق دون موافقة الكونغرس أو بغداد',
        'US strikes PMF in Iraq, Baghdad was not informed',
        'غارة أميركية تستهدف كتائب حزب الله في العراق دون موافقة بغداد',
        "US strike on Iraq without Senate authorization or Baghdad's consent",
        'US strike in Iraq without congressional approval or Iraqi consent',
        'US strikes militia in Iraq without approval from Congress or Baghdad',
        'US airstrike in Iraq came without the consent of Congress or the Iraqi government',
        'US strikes Iraq without telling Congress or Baghdad',
        "US airstrike in Iraq without Baghdad's or Congress's approval",
        "US airstrike in Iraq had neither Congress's approval nor Baghdad's consent",
        "US airstrike in Iraq without UN mandate and without Baghdad's approval",
    ]
    UNSAID_TARGET = [
        "Kataib Hezbollah fires at US forces after US strike, without Baghdad's approval",
        "Iraqi militia says US struck its base without Baghdad's approval",
        "Kataib Hezbollah says US airstrike in Iraq came without Baghdad's approval",
        "US struck Iraq without Baghdad's approval, militia says",
        'US strikes militia in Iraq without congressional approval',
        'US strikes Kataib Hezbollah in Iraq without Senate or UN approval',
        'US airstrike hits militia in Iraq, killing three',
    ]
    YES_LIST = [
        "US strikes militia in Iraq with Baghdad's approval",
        "US strike in Iraq without congressional approval but with Baghdad's consent",
        "US strike in Iraq had Baghdad's consent but came without Senate approval",
        "US strike in Iraq without Senate authorization had Baghdad's approval",
    ]
    MILITIA_ATTACKS = [
        "Iran-backed militia strikes US base in Iraq without Baghdad's approval",
        'Kataib Hezbollah attacks US embassy in Baghdad without Iraqi government approval',
        "Iraqi militias attacked US troops without Baghdad's approval, PM says",
        "Militia rockets hit US base in Iraq without Baghdad's knowledge",
        'Kataib Hezbollah drone strikes US consulate in Erbil without informing Baghdad',
        "PMF launches strike on US troops in Iraq without Baghdad's approval",
        'كتائب حزب الله تستهدف قاعدة أميركية في العراق دون موافقة بغداد',
    ]

    def test_a_militia_as_the_target_and_two_approvals_in_one_list(self):
        for t in self.NO_TARGET:
            self.assertEqual((H.classify(t), H._refused(t), self.two(t)[0]), ('strike', True, 4), t)
        for t in self.UNSAID_TARGET:
            self.assertEqual((H.classify(t), H._refused(t)), ('strike', False), t)
        for t in self.YES_LIST:
            self.assertNotEqual(H.classify(t), 'strike', t)
        for t in self.MILITIA_ATTACKS:
            self.assertFalse(H.classify(t) == 'strike' or H._refused(t), t)

    def test_the_sentence_uses_the_same_words(self):
        info = level([art("US strike in Iraq without Baghdad's approval kills three", 'A', 1), art('Iraq was not consulted before US airstrike, PM says', 'B', 1)])[1]
        self.assertEqual(info['events'][0]['say'], 'a foreign strike hit Iraq on December 26 without Baghdad\u2019s approval')


if __name__ == '__main__':
    unittest.main()
