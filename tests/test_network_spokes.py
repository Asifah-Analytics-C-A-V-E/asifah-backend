"""Tests for network_spokes.py. Run: python3 tests/test_network_spokes.py
Lines marked REAL are headlines published in 2026 (or, for the old-story trap, headlines that Google News
re-dated to Dec 2026). The others are written for the test. Dates are set by the test."""
import contextlib
import io
import os
import sys
import types
import unittest
import zlib
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import network_spokes as n
import spoke_wheel_reader as reader

NOW = datetime(2026, 12, 26, 21, 0, tzinfo=timezone.utc)


def art(title, outlet='Outlet A', days=1, url=None, desc=''):
    return {'title': '%s - %s' % (title, outlet), 'url': url or 'https://news.google.com/rss/articles/%s' % zlib.crc32((title + outlet).encode()),
            'published': (NOW - timedelta(days=days)).strftime('%a, %d %b %Y %H:%M:%S GMT') if days is not None else '',
            'description': desc, 'source': 'gnews: test'}


def b(hub, country, *arts):
    return n.build(hub, country, list(arts), now=NOW)


class Threads(unittest.TestCase):
    def check(self, hub, country, rows):
        for want, text in rows:
            got = n.threads_in(hub, country, text)
            want = None if want is None else set(want.split())
            self.assertEqual(got, want, text)

    def test_isis_syria(self):
        self.check('isis', 'syria', [
            ('attack', 'ISIS kills Syrian security force member in Deir ez-Zor suicide attack'),       # REAL, Rudaw
            ('attack', 'تنظيم "داعش" يعلن مسؤوليته عن مقتل عنصر أمن وجرح آخر بريف دير الزور'),          # REAL, Syria TV
            ('crackdown', 'سوريا تعلن تفكيك خلية لـ"داعش" نفذت سلسلة اغتيالات في دير الزور'),           # REAL, Arabi21
            ('attack', '"داعش" يتبنى هجمات في دير الزور والرقة ويتوعد بهجمات جديدة'),                   # REAL, Al Khabour
            ('attack', 'خلايا "داعش"... هجمات جديدة و"إتاوات" شرقي سوريا'),                             # REAL, Majalla
            ('', '84 هجوماً لخلايا التنظيم في سوريا منذ مطلع 2026.. مقتل 71 شخصاً'),                    # REAL, SOHR
            ('', 'Syria arrests 874 ISIS militants, thwarts 216 plots in 10 months'),                  # REAL, SANA
            ('', 'سوريا: تفكيك 38 خلية وتوقيف 874 مطلوباً من "داعش" في 2026'),                          # REAL, Al-Modon
            ('', 'بينهم 30 قياديا.. الاستخبارات السورية تكشف نتائج عملياتها ضد "داعش" خلال 2026'),       # REAL, Syria TV
            ('', 'ISIS attacks in Syria: 2026 year in review'),
            ('attack', 'ISIS attack kills five in Homs, Syria, the deadliest this year'),
            ('attack', 'First ISIS attack in Aleppo, Syria, in 10 months kills two'),
            ('attack', 'Bomb planted by ISIS kills two soldiers in Deir ez-Zor, Syria'),
            ('crackdown', 'Syria arrests ISIS cell in December 2026 raid in Homs'),
            ('crackdown', 'اعتقال عناصر من بقايا داعش في حمص'),
            ('crackdown', 'Syria arrests senior ISIS commander'),
            ('crackdown', 'ISIS militants killed in raid near Palmyra, Syria'),
            ('crackdown', 'US airstrikes kill ISIS leader in Syria'),
            ('crackdown', 'مقتل 3 من داعش في ريف حمص'),
            ('threat', "ISIS declares war on Sharaa's government in Syria"),
            ('attack', "ISIS seizes village in Syria's Badia"),
            ('presence', 'Syria fears ISIS attack on prisons'),
            (None, 'Syrian man jailed over ISIS plot in Germany'),
            (None, 'Afrin operation sees another area cleared of Daesh in Syria'),
            (None, 'Five years after ISIS lost its last village in Syria'),
        ])

    def test_isis_iraq(self):
        self.check('isis', 'iraq', [
            ('crackdown', 'Iraqi warplanes strike suspected ISIS hideouts in Kirkuk'),                 # REAL, Rudaw
            ('attack', "ISIS attack kills policeman in Iraq's Hawija"),
            ('presence', 'Iraq hands over ISIS detainees to France'),
            ('crackdown', 'Iraq dismantles alleged ISIS network in Kirkuk'),                           # REAL, Rudaw
            ('crackdown', 'Two alleged ISIS members, one civilian killed in Kirkuk operation: Official'),  # REAL, The New Region
            ('attack', 'Five members of Iraqi federal police killed in ISIS attack in Kirkuk'),        # REAL, Rudaw
            ('presence', 'Kirkuk official warns of ISIS sleeper cells after attacks'),                 # REAL, Shafaq
            ('', 'العراق يعلن ضبط 74 صاروخا من مخلفات تنظيم "داعش" شمال البلاد'),                       # REAL, Al Sharq
            ('', 'العراق يضبط 74 صاروخًا من مخلفات «داعش» في صلاح الدين'),                              # REAL, Sabq
            ('', 'العراق: ضبط مخبأ يضم 74 صاروخ غراد من مخلفات تنظيم “داعش” الإرهابي'),                 # REAL, Ahdath Alyom
            ('', 'Iraq finds rockets left behind by ISIS in Salahaddin'),
            ('', 'Landmine left by ISIS kills shepherd in Anbar, Iraq'),
            ('crackdown', 'Iraqi forces arrest ISIS remnants in Anbar'),
            ('attack', '«داعش» يعلن مسؤوليته عن هجوم أودى بحياة شرطي قرب كركوك'),                      # REAL, Asharq Al-Awsat
            (None, 'ISIS attack in Syria raises fears in Iraq'),
            (None, 'Iraq condemns ISIS attack in Syria'),
            (None, 'Iraq is ready for elections, PM says'),
            (None, 'Iraq marks anniversary of victory over ISIS'),
        ])

    def test_isis_afghanistan(self):
        self.check('isis', 'afghanistan', [
            ('presence', 'ISKP’s Rise Under Taliban Governance'),                                      # REAL, Eurasia Review
            (None, 'Islamic State Khorasan Province has been weakened, not destroyed'),                # REAL, LWJ: no country
            ('attack', 'Islamic State claims responsibility for attack on Chinese restaurant in Kabul'),
            ('crackdown', 'Taliban kill ISKP commander in Nangarhar'),
            ('attack', 'حمله داعش در کابل'),
            (None, 'Afghanistan says it struck ISIS hub in Pakistan'),
            (None, 'Pakistani Taliban and ISIS clash in Bajaur'),
            (None, 'Afghanistan hits Pakistan ISI-ISIS terror hub'),                                   # REAL, Organiser
            (None, 'Afghan Taliban Claims Strike on ISI and ISIS Camp in Pakistan'),                   # REAL, Dainik Jagran
            (None, 'Pakistan exposed by Taliban strike: ISI gave new lease of life to weakened Islamic State'),  # REAL
            ('crackdown', 'Pakistani airstrikes kill ISKP commander in Nangarhar, Afghanistan'),
        ])

    def test_al_qaeda(self):
        self.check('aq', 'yemen', [
            ('attack', 'AQAP claims attack on southern forces in Abyan'),
            ('attack', 'مقتل جنود في هجوم لتنظيم القاعدة في أبين'),
            ('threat', 'AQAP leader threatens new attacks'),
            ('presence', 'AQAP Exploits Houthi Escalation in Yemen for Recruitment'),                  # REAL, Daily Beirut
            ('presence', 'A "Pragmatic Alliance" Despite Hostility: Al-Qaeda and the Houthis Cooperate in Yemen'),  # REAL
            (None, 'Air strike hits Yemen fuel port as Houthis claim gains in Taiz'),                  # REAL, Al Jazeera
            ('crackdown', "Suspected US drone strike kills al-Qaeda members in Yemen's Marib"),
            (None, 'قصف القاعدة الأمريكية في اليمن'),                                                  # "the American base"
            (None, 'Al-Shabaab, al-Qaeda affiliate, gets Houthi weapons from Yemen'),
            (None, 'Houthis attack ship near Yemen'),
        ])
        self.check('aq', 'afghanistan', [
            ('presence', 'UN report: al-Qaeda runs training camps in Afghanistan'),
            ('presence', 'UN Report Finds Al-Qaeda and Other Militant Groups Afghanistan'),            # REAL, Khaama
            ('crackdown', 'Al-Qaeda, Taliban intel operatives, Indian agent killed in retaliatory strikes over mine attack — Pakistan army'),  # REAL, Arab News
            (None, 'Accused 9/11 plotter trained by al-Qaeda in Afghanistan'),
        ])

    def test_hizballah(self):
        self.check('hizballah', 'iraq', [
            ('backing', 'Iraqi armed factions rally in support of Lebanon’s Hezbollah'),               # REAL, New Arab
            ('backing', 'Iran-backed Iraqi militias rally in support of Hezbollah in its anti-government riots'),  # REAL, Ya Libnan
            (None, 'Iraq launches arrest campaign targeting Kataib Hezbollah leaders'),                # REAL, Iraqi News
            (None, 'Iraq Puts Nationwide Security Forces on Highest Alert After Kataib Hezbollah Threat'),  # REAL, Asharq Al-Awsat
            ('', 'Iraq arrests Hezbollah members'),                                                    # may mean Kataib Hizballah
            ('backing', 'كتائب حزب الله: ندعم حزب الله في لبنان'),
        ])
        self.check('hizballah', 'syria', [
            ('crackdown', 'Syria says it foiled Hezbollah plot on Homs refinery'),
            ('crackdown', 'Hezbollah denies any presence in Syria'),
            ('clash', 'Syrian army and Hezbollah exchange fire on Lebanon border'),
            ('supply', "Can Syria's new leadership successfully eliminate Hezbollah’s weapons corridors?"),  # REAL, JPost
            ('', 'Israel strikes Hezbollah weapons depot in Syria'),
            ('crackdown', 'Syria intercepts ‘advanced weapons’ shipment bound for Lebanon’s Hezbollah'),  # REAL, Rudaw
        ])
        self.check('hizballah', 'yemen', [
            ('backing', 'Houthi Supreme Leader Affirms Support for Hezbollah'),                        # REAL, This Is Beirut
            ('joint', 'Houthis, Hezbollah launch joint attack on Israel'),
            ('backing', 'Houthis say ready to join Hezbollah in war against Israel'),
            ('', 'Israel strikes Houthis in Yemen and Hezbollah in Lebanon'),
            (None, 'Houthis threaten Red Sea ships'),
        ])


class Quote(unittest.TestCase):
    def test_a_question_is_quoted_last(self):
        out = b('hizballah', 'syria',
                art('Does Hezbollah have chemical weapons? A NYT report says it hired Syrian experts, not that it has any', 'Nacionale', days=0.5),   # REAL
                art("Hezbollah recruited Assad's chemical weapons experts and built a covert network in Syria, report says", 'Ynetnews', days=1),     # REAL
                art('IDF strikes bus smuggling Hezbollah weapons between Syria, Lebanon near Tripoli', 'The Jerusalem Post', days=2))                 # REAL
        self.assertEqual(out['level'], 2)
        self.assertIn('covert network in Syria', out['top_signal'])
        self.assertIn('Ynetnews', out['top_signal'])
        self.assertEqual(out['signal_url'], out['evidence'][0]['url'])
        self.assertEqual(out['plain'], 'Hizballah\u2019s weapons and supply links to Syria are in the news.')

    def test_a_question_alone_is_still_quoted(self):
        q = "Can Syria's new leadership successfully eliminate Hezbollah\u2019s weapons corridors?"
        out = b('hizballah', 'syria', art(q, 'The Jerusalem Post'), art('Does Hezbollah send weapons to Syria? What we know', 'Reuters', days=2))
        self.assertEqual(out['level'], 2)
        self.assertIn(q, out['top_signal'])


class Levels(unittest.TestCase):
    A = "ISIS attack kills policeman in Iraq's Hawija"

    def test_one_outlet_is_quiet(self):
        p = b('isis', 'iraq', art(self.A))
        self.assertEqual(p['level'], 1)

    def test_two_outlets_attack_is_l3(self):
        p = b('isis', 'iraq', art(self.A), art('ISIS kills Iraqi policeman near Hawija', 'Rudaw'))
        self.assertEqual((p['level'], p['lean']), (3, 'pressure'))
        self.assertIn('"', p['top_signal'])
        self.assertTrue(p['signal_url'].startswith('https://'))

    def test_l4_needs_three_outlets_and_threats(self):
        three = [art('ISIS ambush kills soldiers in Diyala, Iraq', o) for o in ('Rudaw', 'Shafaq', 'AP')]
        three = [dict(a, title=a['title'].replace('soldiers', '%d soldiers' % i)) for i, a in enumerate(three, 3)]
        self.assertEqual(b('isis', 'iraq', *three)['level'], 3)
        more = [art('ISIS threatens new war on Iraq', 'Reuters'), art('ISIS vows to return, tells Iraq to prepare', 'AFP')]
        self.assertEqual(b('isis', 'iraq', *(three + more))['level'], 4)

    def test_crackdown_tops_out_at_l2(self):
        arts = [art('Iraqi forces kill %d ISIS militants in Hamrin' % i, 'Outlet %d' % i) for i in range(2, 12)]
        p = b('isis', 'iraq', *arts)
        self.assertEqual((p['level'], p['lean']), (2, ''))
        self.assertIn('not by it', p['plain'])

    def test_same_outlet_twice_counts_once(self):
        p = b('isis', 'iraq', art(self.A, 'Rudaw'), art('ISIS kills Iraqi policeman near Hawija', 'rudaw.net'))
        self.assertEqual(p['level'], 1)

    def test_one_outlet_volume_does_not_light(self):
        arts = [art('Iraqi forces kill %d ISIS militants in Hamrin' % i, 'INA') for i in range(2, 12)]
        self.assertEqual(b('isis', 'iraq', *arts)['level'], 1)

    def test_totals_leftovers_and_reference_pages_do_not_light(self):
        # REAL: the headlines behind the two lines that were lit on Dec 26 2026.
        d = 'Security forces dismantled 38 ISIS cells in Syria. They arrested 874 members of ISIS in Syria.'
        syria = [art('Syria arrests 874 ISIS militants, thwarts 216 plots in 10 months', 'SANA', desc=d),
                 art('سوريا: تفكيك 38 خلية وتوقيف 874 مطلوباً من "داعش" في 2026', 'المدن'),
                 art('Islamic State in Iraq and Syria - Expansion, Caliphate, Terror', 'Britannica')]
        iraq = [art('العراق يعلن ضبط 74 صاروخا من مخلفات تنظيم "داعش" شمال البلاد', 'جريدة الشرق'),
                art('العراق يضبط 74 صاروخًا من مخلفات «داعش» في صلاح الدين', 'سبق')]
        self.assertEqual(b('isis', 'syria', *syria)['level'], 0)
        self.assertEqual(b('isis', 'iraq', *iraq)['level'], 0)
        # An attack from one outlet is quoted, and the line stays quiet at L1. (This headline was in
        # the feed on Dec 27 2026, but the attack looks like the one of Oct 5: Google can re-date a story.)
        kirkuk = '«داعش» يعلن مسؤوليته عن هجوم أودى بحياة شرطي قرب كركوك'
        p = b('isis', 'iraq', *(iraq + [art(kirkuk, 'الشرق الأوسط')]))
        self.assertEqual(p['level'], 1)
        self.assertIn('شرطي', p['top_signal'])
        # A second outlet makes it an L3 line, with the old rockets still in the pile.
        p = b('isis', 'iraq', *(iraq + [art(kirkuk, 'الشرق الأوسط'), art('ISIS claims attack that killed policeman near Kirkuk, Iraq', 'Rudaw')]))
        self.assertEqual((p['level'], p['plain']), (3, 'The Islamic State is attacking in Iraq again.'))
        # A real raid this week still lights the line, and the raid is what it quotes.
        raids = [art('Syria arrests ISIS cell in Homs raid', 'Reuters'), art('Syrian forces bust ISIS cell in Homs', 'Enab Baladi')]
        p = b('isis', 'syria', *(syria + raids))
        self.assertEqual(p['level'], 2)
        self.assertNotIn('874', p['top_signal'] + ' '.join(e['title'] for e in p['evidence']))

    def test_arabic_totals_in_other_words_do_not_light(self):
        # REAL: how other outlets worded the same 10-month total on Dec 26 and 27 2026.
        total = [art('سوريا... مكافحة الإرهاب توقف 874 مطلوباً وتحبط 216 عملاً لـ"داعش" في 10 أشهر', 'النهار'),
                 art('الاستخبارات السورية تحبط 216 عملية لـ«داعش» خلال عشرة أشهر', 'الحرية'),
                 art('سوريا.. توقيف 874 مطلوبا وتفكيك 38 خلية لتنظيم الدولة خلال 10 أشهر', 'الجزيرة'),
                 art('Syrian Counterterrorism Agency Foils 36 ISIS Operations and Dismantles 38 Cells in 10 Months', 'Welat TV'),
                 art('الاستخبارات السورية تعلن توقيف 874 مطلوبا من داعش', 'موقع')]      # no period: the count gives it away
        p = b('isis', 'syria', *total)
        self.assertEqual((p['level'], p['items']), (0, 0))
        # A real raid from two outlets still lights the line beside them.
        raids = [art('القبض على خلية داعشية في الحسكة والرقة بسوريا', 'النهار'), art('سوريا.. توقيف عناصر خلية لـ"داعش" في الحسكة والرقة', 'خلاصة')]
        p = b('isis', 'syria', *(total + raids))
        self.assertEqual(p['level'], 2)
        self.assertNotIn('874', p['top_signal'] + ' '.join(e['title'] for e in p['evidence']))
        # A period does not hide one event.
        first = [art('أول هجوم لداعش في سوريا في 10 أشهر يقتل جنديين', 'النهار'), art('First ISIS attack in Syria in 10 months kills two', 'Reuters')]
        self.assertEqual(b('isis', 'syria', *(total + first))['level'], 3)

    def test_soldiers_killed_in_an_attack_is_an_attack(self):
        # The joined Arabic form ("killed bi-hujum") read as a strike on the group.
        for t in ('مقتل أربعة جنود بهجوم لداعش في دير الزور', 'مقتل شرطي بعبوة لداعش في سوريا', 'مقتل عنصرين من الأمن بكمين لتنظيم داعش في البادية السورية'):
            self.assertEqual(n.threads_in('isis', 'syria', t), {'attack'}, t)
        self.assertEqual(n.threads_in('isis', 'syria', 'مقتل قيادي في داعش بغارة في سوريا'), {'crackdown'})

    def test_the_log_names_what_counted(self):
        saved, out, keep = [], io.StringIO(), n._hub.save
        now = datetime.now(timezone.utc)
        raid = dict(art('Syria arrests ISIS cell in Homs raid', 'Reuters'), published=now.strftime('%a, %d %b %Y %H:%M:%S GMT'))
        total = dict(art('Syria arrests 874 ISIS militants, thwarts 216 plots in 10 months', 'SANA'), published=raid['published'])
        n._hub.save = saved.append
        try:
            with contextlib.redirect_stdout(out):
                n.run('syria', [raid, total])
        finally:
            n._hub.save = keep
        self.assertIn('isis:syria counted (crackdown, headline): "Syria arrests ISIS cell in Homs raid" (Reuters)', out.getvalue())
        self.assertNotIn('874', out.getvalue())
        self.assertTrue(saved and all('counted' not in p for p in saved))

    def test_a_yearly_toll_does_not_hide_a_new_attack(self):
        a = 'ISIS bomb kills 6 in Syria, more than 200 dead this year'
        p = b('isis', 'syria', art(a), art('ISIS bombing kills six in Homs, Syria', 'Rudaw'))
        self.assertEqual(p['level'], 3)
        self.assertIn('kills 6', p['top_signal'])
        self.assertEqual(b('isis', 'syria', art(a))['level'], 1)          # one outlet stays quiet
        for t in ('ISIS killed 200 in Syria, carried out 90 attacks in 2026', 'ISIS attacks in Syria, 2026 in review: 90 attacks this year',
                  'Syria arrests 874 ISIS militants, thwarts 216 plots in 10 months'):
            self.assertFalse(n.threads_in('isis', 'syria', t), t)

    def test_old_and_undated_do_not_count(self):
        p = b('isis', 'iraq', art(self.A, days=9), art('ISIS kills Iraqi policeman near Hawija', 'Rudaw', days=None))
        self.assertEqual(p['level'], 0)

    def test_redated_archive_is_dropped(self):
        p = b('isis', 'syria', art('24 Daesh terrorists killed in Syria operation: Turkish military', 'Yeni Şafak English'),    # REAL, from Oct 13 2016
              art("US says ex-Daesh leader killed in Syria's Daraa in October", 'Yeni Şafak English'))                          # REAL
        self.assertEqual((p['level'], p['read']['redated']), (0, 2))

    def test_background_sentence_is_not_an_attack(self):
        d = "Talks go on. ISIS killed three Americans in Palmyra, Syria. The visit ends today."
        p = b('isis', 'syria', art('Syria hosts envoy', desc=d), art('Syria welcomes delegation', 'Rudaw', desc=d))
        self.assertLess(p['level'], 2)

    def test_backing_tops_out_at_l2(self):
        arts = [art('Houthis pledge support for Hezbollah, day %d' % i, 'Outlet %d' % i) for i in range(1, 9)]
        p = b('hizballah', 'yemen', *arts)
        self.assertEqual((p['level'], p['lean']), (2, 'support'))

    def test_partner_acting_alone_is_quiet(self):
        arts = [art('Houthis fire missile at Saudi airport, day %d' % i, 'Outlet %d' % i) for i in range(9)]
        self.assertEqual(b('hizballah', 'yemen', *arts)['level'], 0)
        arts = [art('Kataib Hezbollah threatens US embassy in Baghdad, day %d' % i, 'Outlet %d' % i) for i in range(9)]
        self.assertEqual(b('hizballah', 'iraq', *arts)['level'], 0)

    def test_quiet_line_says_when_its_search_failed(self):
        p = b('aq', 'yemen', art('Houthis threaten Red Sea ships'))
        self.assertEqual(p['trajectory']['confidence'], 'no_evidence')
        self.assertNotIn('search', p['top_signal'])
        p = n.build('aq', 'yemen', [art('Houthis threaten Red Sea ships')], now=NOW, search_failed=True)
        self.assertIn('did not answer', p['top_signal'])

    def test_telegram_post_is_quoted_by_the_sentence(self):
        post = ('Morning summary of the news from the region, with many items for our readers today. '
                "ISIS gunmen killed two soldiers in Syria's Raqqa. Weather: rain is expected in the north and on the coast.")
        p = b('isis', 'syria', {'title': post, 'url': 'https://t.me/x/1', 'source': 'Channel X', 'published': (NOW - timedelta(days=1)).isoformat()})
        self.assertIn('"ISIS gunmen killed two soldiers', p['top_signal'])

    def test_reader_agrees(self):
        lit = b('isis', 'iraq', art(self.A), art('ISIS kills Iraqi policeman near Hawija', 'Rudaw'))
        quiet = b('aq', 'yemen', art('Houthis threaten Red Sea ships'))
        for p, want in ((lit, 'lit'), (quiet, 'dark')):
            p = dict(p, ts=datetime.now(timezone.utc).isoformat())
            self.assertEqual(reader._spoke_state(p, 'spoke_key', 24, 2)['state'], want)

    def test_page_text(self):
        for key, cfg in n.LINES.items():
            self.assertEqual(reader.HUB_REGISTRY[key[0]]['node_classes'][key[1]], cfg['node_class'])
            for text in [cfg['why']] + list(cfg['plain'].values()):
                self.assertLessEqual(len(text), 240)
                self.assertNotIn('\u2014', text)
        self.assertNotIn('\u2014', __import__('pathlib').Path(n.__file__).read_text(encoding='utf-8'))


class OwnSearch(unittest.TestCase):
    """Each al-Qaeda line has one search. Its articles reach that line only."""
    RSS = ('<?xml version="1.0"?><rss><channel>%s</channel></rss>' % ''.join(
        '<item><title>AQAP claims attack in Abyan%s - %s</title><link>https://news.google.com/rss/articles/%s</link><pubDate>%s</pubDate>'
        '<source url="https://x.y">%s</source></item>' % (x, o, o, (datetime.now(timezone.utc) - timedelta(days=1)).strftime('%a, %d %b %Y %H:%M:%S GMT'), o)
        for x, o in (('', 'Reuters'), (' province', 'AP')))).encode()

    def go(self, country, articles, status=200, store=None):
        store, calls, saved = {} if store is None else store, [], {}

        class Resp:
            status_code, content = status, self.RSS

        def get(url, **kw):
            calls.append(kw['params']['q'])
            return Resp()

        def cmd(args):
            if args[0] == 'GET':
                return store.get(args[1])
            store[args[1]] = args[2]
            return 'OK'
        fake, real = types.ModuleType('requests'), sys.modules.get('requests')
        fake.get, keep = get, (n._us._cmd, n._hub.save)
        sys.modules['requests'], n._us._cmd, n._hub.save = fake, cmd, lambda p: saved.update({p['hub']: p})
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                n.run(country, articles)
        finally:
            n._us._cmd, n._hub.save = keep
            if real is None:
                del sys.modules['requests']
            else:
                sys.modules['requests'] = real
        return calls, saved, store

    def test_one_search_and_the_tracker_never_sees_it(self):
        articles = [art('Houthis threaten Red Sea ships')]
        before = [dict(a) for a in articles]
        calls, saved, store = self.go('yemen', articles)
        self.assertEqual(calls, [n.LINES[('aq', 'yemen')]['search']])
        self.assertEqual(articles, before)                       # nothing added to what sets Yemen's level
        self.assertEqual(saved['aq']['level'], 3)
        self.assertEqual(saved['hizballah']['read']['read'], 1)  # the other line did not read them
        calls, saved, _ = self.go('yemen', articles, store=store)
        self.assertEqual((calls, saved['aq']['level']), ([], 3))  # kept, so not asked again

    def test_a_refused_search_is_not_kept(self):
        calls, saved, store = self.go('yemen', [art('Houthis threaten Red Sea ships')], status=503)
        self.assertEqual((len(calls), store), (1, {}))
        self.assertIn('did not answer', saved['aq']['top_signal'])

    def test_only_the_al_qaeda_lines_search(self):
        self.assertEqual(sorted(k for k, c in n.LINES.items() if c.get('search')), [('aq', 'afghanistan'), ('aq', 'yemen')])
        for country in ('iraq', 'syria'):
            self.assertEqual(self.go(country, [])[0], [])


class RightStory(unittest.TestCase):
    """Dec 31 2026: Syria's Islamic State line quoted an arrest in the Netherlands, because the outlet's own
    name ("| Syria TV", in Arabic) named Syria. Yemen's al-Qaeda line quoted a link page."""
    def test_what_counts(self):
        rows = [
            (0, 'isis', 'syria', 'اعتقال سوري بشبهة التخطيط لهجوم في هولندا والسجن لآخرين بتهمة الترويج لـ"داعش" | تلفزيون سوريا', 'تلفزيون سوريا'),   # REAL
            (0, 'isis', 'syria', 'Two Syrians arrested in Germany over Islamic State plot', 'DW'),
            (0, 'isis', 'syria', 'Syrian arrested over Islamic State attack plan in the Netherlands', 'NL Times'),
            (0, 'aq', 'yemen', 'Foiling Terrorist Plot in Sanaa; Exposing the Role of Al-Qaeda Elements | Raaz News', 'Howl.Link'),                       # REAL, shortened
            (1, 'isis', 'syria', 'مقتل عنصر أمن سوري خلال مداهمة وكر لـ"داعش" في حلب', 'سبق'),                                                           # REAL
            (1, 'isis', 'syria', 'Syrian forces arrest Islamic State cell in Aleppo', 'SANA'),
            (1, 'isis', 'syria', 'ISIS claims attack on Syrian army patrol in Homs', 'AFP'),
            (1, 'aq', 'yemen', 'AQAP attack kills three soldiers in Abyan, Yemen | Yemen News', 'South24'),
            (1, 'isis', 'afghanistan', 'ISKP bombing kills six in Kabul | Afghanistan International', 'Afghanistan International'),
        ]
        for want, hub, country, title, outlet in rows:
            self.assertEqual(b(hub, country, art(title, outlet))['items'], want, title)


class Precedents(unittest.TestCase):
    """The GPI's "retaliation abroad" precedent is about the Americas, not Baghdad. Middle East backend only."""

    def test_the_front_is_not_abroad(self):
        try:
            import network_patterns as np
        except ImportError:
            self.skipTest('network_patterns is on the Middle East backend')
        spoke = lambda c, cls: {'country': c, 'state': 'lit', 'node_class': cls}
        home, near = spoke('lebanon', 'home_base'), [spoke('iraq', 'sister_network'), spoke('syria', 'ruptured'), spoke('yemen', 'sister_network')]
        panel = lambda s: {'resident_wheels': [{'hub': 'hizballah', 'spokes': s}]}
        self.assertEqual(np.match_patterns(panel([home] + near)), [])
        got = np.match_patterns(panel([home, spoke('brazil', 'tri_border_finance')] + near))
        self.assertEqual([m['lit_now'] for m in got], [['brazil', 'lebanon']])


if __name__ == '__main__':
    unittest.main()
