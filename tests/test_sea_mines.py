"""Sea mines off Yemen: who lays them, what is only cleared, denied or old, and a ship that hits one."""
import contextlib, io, os, sys, types
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import sea_mines as M

bad = 0


def ok(name, got, want):
    global bad
    bad += got != want
    print('ok  ' if got == want else 'FAIL (%r, not %r)' % (got, want), name)


# The headlines of December 31 2026 and January 1 2027.
REAL = [
    (4, 'Arab News', 'Coalition accuses Houthis of planting naval mines in southern Red Sea'),
    (4, 'CNBC', 'Houthis deploy mines at oil chokepoint in southern Red Sea, Saudi military says'),
    (4, 'The Defense Post', 'Houthis Have Begun Mining Southern Red Sea Shipping Lanes, Coalition Says'),
    (4, 'The Nation', 'Houthis resort to indiscriminate naval mine deployment in southern Red Sea'),
    (4, 'Middle East Eye', 'Saudi-led coalition accuses Houthis of deploying mines in Red Sea'),
    (4, 'Xinhua', 'Saudi-led coalition accuses Houthis of deploying naval mines in Red Sea'),
    (4, 'Eurasia Review', 'Coalition Accuses Houthis Of Planting Mines In Red Sea'),
    (4, 'JNS', 'Saudi-led coalition accuses Houthis of laying naval mines in Red Sea'),
    (4, 'Horseed Media', 'Saudi-led coalition says Houthis are laying mines in Red Sea'),
    (4, 'Briefs', 'Houthis Lay Drifting Mines in Southern Red Sea'),
    (4, 'Newzino', 'Saudi-led coalition says Houthis have begun laying naval mines in southern Red Sea'),
    (4, 'الشرق', 'التحالف: جماعة الحوثي بدأت بنشر ألغام بحرية عشوائيا في جنوب البحر الأحمر'),
    (4, "People's Daily", 'التحالف بقيادة السعودية يتهم الحوثيين بنشر ألغام بحرية جنوب البحر الأحمر'),
    (4, 'CNN Arabic', '"إرهاب متعمد".. "التحالف" يتهم الحوثيين بنشر ألغام عشوائيًا جنوب البحر الأحمر'),
    (4, 'القدس العربي', 'التحالف في اليمن: الحوثيون ينشرون ألغاما بحرية جنوبي البحر الأحمر'),
    (4, 'صدى البلد', 'التحالف: الحوثيون ينشرون ألغامًا بحرية جنوب البحر الأحمر.. وإزالة 26 لغمًا'),
    (4, 'عكاظ', '«التحالف»: الحوثي بدأ نشر ألغام بحرية عشوائياً في جنوب البحر الأحمر'),
    (4, 'عدن توداي', 'التحالف: مليشيا الحوثي بدأت نشر ألغام بحرية منجرفة في جنوب البحر الأحمر'),
    (3, 'The Media Line', 'Saudi-Led Coalition Clears 26 Suspected Houthi Naval Mines From Red Sea Shipping Routes'),
    (3, 'Yemen Monitor', 'Coalition Announces Removal of 26 Naval Mines Laid by Houthis in the Southern Red Sea'),
    (3, 'Particle', 'Saudi-Led Coalition Removes 26 Houthi Mines From Southern Red Sea'),
    (3, 'World Today News', 'Saudi-Led Coalition Says It Removed 26 Houthi Naval Mines in Southern Red Sea'),
    (3, 'بنكر', 'ألغام بحرية تهدد حركة السفن.. التحالف يكشف تحركات جديدة للحوثيين في البحر الأحمر'),
    (3, 'الساحل', 'التحالف يُحبط تصعيداً حوثياً بحرياً وجوياً: إزالة 26 لغماً وتدمير زورق مفخخ جنوب البحر الأحمر.. واعتراض صاروخ «كروز» ومسيّرتين'),
]
MADE = [
    # a ship hits a mine: an act
    (5, 'Oil tanker hits mine in southern Red Sea, crew safe'),
    (5, 'Cargo ship strikes naval mine off Yemen, UKMTO says'),
    (5, 'Bulk carrier damaged by sea mine near Bab el-Mandeb'),
    (5, 'Tanker sinks in Red Sea after hitting Houthi mine'),
    (5, 'Saudi warship hit by Houthi mine in Red Sea, two sailors killed'),
    (5, 'Houthi sea mine damages container ship off Hodeidah'),
    (5, 'Two sailors killed as vessel strikes drifting mine in Red Sea'),
    (5, 'Ship explodes after striking a mine in the Red Sea'),
    (5, 'Houthis deny role as tanker hits mine in Red Sea'),
    (5, 'Mine explosion damages oil tanker in Red Sea'),
    (5, 'انفجار لغم بحري بسفينة تجارية في البحر الأحمر'),
    (5, 'سفينة شحن تصطدم بلغم بحري جنوب البحر الأحمر'),
    (5, 'ناقلة نفط تتعرض لأضرار جراء لغم بحري في باب المندب'),
    (4, 'Fishing boat hits Houthi naval mine off Hodeidah, three killed'),
    (4, 'Three fishermen killed by sea mine off Yemen coast'),
    (4, 'مقتل ثلاثة صيادين بانفجار لغم بحري حوثي قبالة الحديدة'),
    # laid, in other words
    (4, 'Houthis say they have laid mines in Red Sea'),
    (4, 'Houthis claim to have mined Bab el-Mandeb strait'),
    (4, 'Yemen has deployed mines in Bab Al-Mandab, Saudi Arabia claims'),
    (4, 'US says Houthis laid sea mines near Bab el-Mandeb'),
    (4, 'Houthi boats scatter naval mines off Hodeidah'),
    (4, 'Houthis lay mines in Red Sea for first time since 2018'),
    (4, 'Naval mines laid by Houthis drift into Red Sea shipping lanes'),
    (4, 'الحوثيون يزرعون ألغاماً بحرية قبالة الحديدة'),
    (4, 'زرعت جماعة الحوثي ألغاما بحرية في باب المندب'),
    (4, 'نشر ألغام بحرية في البحر الأحمر من قبل الحوثيين'),
    (4, 'Coalition says Houthis laid mines in Red Sea, group denies it'),
    # threatened
    (3, 'Houthis threaten to mine Bab el-Mandeb'),
    (3, 'Houthis could lay mines in Red Sea, analysts say'),
    (3, 'Houthis prepare to lay sea mines, US officials say'),
    (3, 'Fears Houthis will mine Red Sea shipping lanes'),
    (3, 'الحوثيون يهددون بزرع ألغام بحرية في باب المندب'),
    # found, cleared, feared
    (3, 'Naval mine found off Hodeidah'),
    (3, 'Ships warned of drifting mines in Bab el-Mandeb'),
    (3, 'Yemeni coast guard destroys sea mine in Red Sea'),
    (3, 'Ship narrowly avoids mine in southern Red Sea'),
    (3, 'Houthi mines threaten Red Sea shipping'),
    (3, 'العثور على لغم بحري قبالة سواحل الحديدة'),
    (3, 'البحرية اليمنية تنتشل ألغاماً بحرية في البحر الأحمر وإزالة لغم'),
    # denied, or not there
    (0, 'Houthis deny laying mines in Red Sea'),
    (0, 'Houthis reject Saudi claim of mines in Red Sea'),
    (0, 'Houthis have not laid mines in Red Sea, spokesman says'),
    (0, 'Ansar Allah dismisses coalition claims about naval mines in Red Sea'),
    (0, 'Saudi mine claim in Red Sea is false, Houthis say'),
    (0, 'No mines found in southern Red Sea, UKMTO says'),
    (0, 'No evidence of Houthi mines in Red Sea, navy says'),
    (0, 'Red Sea shipping lane free of mines, coalition says'),
    (0, 'Red Sea route reopens after mines cleared'),
    (0, 'الحوثيون ينفون زرع ألغام بحرية في البحر الأحمر'),
    (0, 'أنصار الله تنفي نشر ألغام في البحر الأحمر'),
    (0, 'الحوثيون: لم نزرع ألغاماً في البحر الأحمر'),
    # on land
    (0, 'Masam removes 1,200 Houthi mines in Yemen in one week'),
    (0, 'Landmine kills three children in Hodeidah'),
    (0, 'Houthis plant mines around Taiz'),
    (0, 'Houthi land mines kill family near Red Sea coast'),
    (0, 'Saudi project clears 900 mines in Marib and Hodeidah'),
    (0, 'مسام ينزع 1200 لغم زرعها الحوثيون في اليمن'),
    (0, 'انفجار لغم حوثي يقتل مدنيين في تعز'),
    (0, 'مقتل طفل بلغم حوثي في الحديدة'),
    # old
    (0, 'Old naval mine from 2018 washes up on Yemen beach'),
    (0, 'Coalition has cleared 200 Houthi sea mines since 2015'),
    (0, 'Years after the war, old sea mines still kill Yemeni fishermen'),
    (0, 'How Houthis laid sea mines off Hodeidah in 2017'),
    (0, 'Leftover naval mines cleared off Mokha, Yemen'),
    (0, 'إزالة ألغام بحرية قديمة قبالة المخا في البحر الأحمر'),
    # somebody else
    (0, 'Houthis accuse Saudi Arabia of laying mines in Red Sea'),
    (0, 'Houthis say US planted naval mines off Hodeidah'),
    (0, 'Mines laid by Saudi coalition block Hodeidah port, Houthis say'),
    (0, 'الحوثيون يتهمون التحالف بزرع ألغام بحرية قبالة الحديدة'),
    (0, 'Seven tankers catch fire after striking mines east of Hormuz'),
    (0, 'Iran lays naval mines in Strait of Hormuz as Houthis threaten ships'),
    (0, 'Ship hits mine in Black Sea off Odesa'),
    (0, 'US Navy holds mine-clearing drill in Red Sea'),
    (0, 'US strikes Houthi naval mine storage site in Hodeidah'),
    (0, 'Coalition destroys Houthi mine-laying boats in Red Sea'),
    # not mines at all
    (0, 'Gold mine collapse kills ten near Red Sea in Sudan'),
    (0, 'Egypt opens new phosphate mine near Red Sea port'),
    (0, 'Houthis claim attacks on Saudi ports, airport and power station'),
    (0, 'Houthis use crypto mining to pay for Red Sea ships'),
    (0, 'Data mining firm maps Red Sea shipping risk'),
]
for want, _, h in REAL:
    ok(h, M.level(h), want)
for want, h in MADE:
    ok(h, M.level(h), want)
ok('a denial is still a story about sea mines', M.about('Houthis deny laying mines in Red Sea'), True)
ok('land mines are not', M.about('Houthis plant mines around Taiz'), False)

# More wordings, from the review of the first draft.
for want, h in [
    (4, "Houthi rebels planting mines in Red Sea 'threaten world trade', says Riyadh"),
    (4, "Yemen's Houthis mine southern Red Sea, coalition says"),
    (4, 'Oil prices jump after coalition says Houthis planted mines in Red Sea'),
    (4, 'UK warns shipping after Houthis lay mines in Red Sea'),
    (4, 'Shipping firms reroute as Houthis accused of mining Red Sea'),
    (4, 'US strikes Houthi boats laying mines in Red Sea'),
    (4, 'الحوثيون يلغمون البحر الأحمر'),
    (4, 'الحكومة اليمنية تدين نشر الحوثيين ألغاماً بحرية'),
    (3, 'التحالف يعلن إزالة 26 لغماً بحرياً زرعها الحوثيون في البحر الأحمر'),
    (3, 'Houthis may be planting mines in Red Sea, Pentagon says'),
    (3, 'War-risk premiums jump on Red Sea mine threat'),
    (5, 'Saudi navy frigate struck by mine off Yemen'),
    (5, 'غرق سفينة بعد اصطدامها بلغم بحري قبالة الحديدة'),
    (5, 'إصابة ناقلة نفط بلغم بحري في البحر الأحمر'),
    (0, 'Tanker hit by missile as Houthis deny laying mines in Red Sea'),
    (0, 'Houthis say they did not mine the Red Sea'),
    (0, 'No ship has hit a mine in Red Sea, UKMTO says'),
    (0, 'Houthis plant mines on roads near Red Sea port of Mokha'),
    (0, 'Floods carry Houthi land mines into Hodeidah farmland'),
    (0, 'Saudi Arabia plans mining investment along Red Sea'),
    (0, 'الحوثيون يزرعون ألغاماً في الساحل الغربي'),
    (0, 'الحوثيون: التحالف زرع ألغاماً بحرية قبالة الحديدة'),
    (0, 'الحوثي ينفي اتهامات التحالف بشأن ألغام البحر الأحمر'),
]:
    ok(h, M.level(h), want)

# The trackers
try:
    import flask                                                                  # noqa: F401
except ImportError:
    f = types.ModuleType('flask'); f.jsonify = lambda *a, **k: a; f.request = None; f.Flask = object; sys.modules['flask'] = f
with contextlib.redirect_stdout(io.StringIO()):
    import rhetoric_tracker_yemen as Y
    import rhetoric_tracker_saudi_arabia as S
    import yemen_signal_interpreter as I


def story(h, outlet):
    return {'title': '%s - %s' % (h, outlet), 'source': outlet, 'url': 'https://news.google.com/x', 'language': 'en',
            'description': '%s  %s' % (h, outlet), 'published': '2027-01-01T10:00:00+00:00'}


def sea(arts):
    """(the shipping line after the two-outlet check, the Saudi action line, the page's sentence on mines)"""
    with contextlib.redirect_stdout(io.StringIO()):
        c, read = Y._corroborate_and_split(arts), Y.classify_articles(arts)[1]['maritime_max_level']
    line = (c['sea_mines'] or {}).get('line', '')
    return min(c['vectors']['maritime'], read), c['vectors']['inbound_saudi'], line


news = [story(h, o) for _, o, h in REAL]
lvl, saudi, line = sea(news)
ok('the mine news alone: shipping L4', lvl, 4)
ok('the coalition that clears mines does not act against Yemen', saudi, 0)
ok('the page says whose claim it is', "This is the coalition's claim" in line and 'No headline in this scan says that a ship hit one.' in line, True)
ok('one outlet is held at L2', sea(news[:1]), (2, 0, ''))
ok('two outlets make L4', sea(news[:2])[0], 4)
ok('mines only cleared, on two outlets: L3', sea([a for a in news if M.level(a['title']) == 3][:2])[0], 3)
ok('denied on two outlets: no mines', sea([story('Houthis deny laying mines in Red Sea', o) for o in ('AP', 'BBC')])[::2], (1, ''))
ok('land mines on two outlets: nothing', sea([story('Houthis plant mines around Taiz', o) for o in ('AP', 'BBC')])[::2], (0, ''))
hit = [story('Oil tanker hits mine in southern Red Sea, crew safe', o) for o in ('AP', 'BBC')]
ok('a ship hits a mine, two outlets: L5', sea(hit)[0], 5)
ok('and the page says so', sea(hit)[2], '2 outlets report that a ship hit a sea mine.')
ok('a ship hits a mine, one outlet: held at L2', sea(hit[:1])[0], 2)
ok('a coalition strike beside the mines still counts', sea(news + [story('Saudi coalition strikes Houthi sites in Sanaa', o) for o in ('AP', 'BBC')])[1], 4)
reads = I._build_action_reads({'maritime_level': 4, 'sea_mines': {'line': line}}, [])
ok("the line is in the page's Red Sea answer", line in reads[0]['read'], True)
ok('no mines, no line', 'mine' in I._build_action_reads({'maritime_level': 4}, [])[0]['read'], False)


def filed(h, o='Reuters'):
    return {a for a, _ in S._classify_article_actor(story(h, o))}


NO_SAUDI = {'Houthis resort to indiscriminate naval mine deployment in southern Red Sea', 'Houthis Lay Drifting Mines in Southern Red Sea'}
ok('Saudi Arabia: every mine story that names the kingdom or the coalition is on the Houthi line',
   {h for _, o, h in REAL if 'houthi_yemen' not in filed(h, o)}, NO_SAUDI)
post = ('Saudi Arabia claims Yemen has deployed mines in Bab Al-Mandab; they say they have cleared 26 naval mines so far\n\n'
        'This is likely false, possibly an attempt by Mohammed bin Salman to gain support.')
ok('the Dec 31 post: the Houthi line, not the Royal Court', {'houthi_yemen', 'royal_court_mbs'} & filed(post), {'houthi_yemen'})
ok('the court speaks of mines: both lines', {'houthi_yemen', 'royal_court_mbs'} <= filed('Mohammed bin Salman vows answer to Houthi mines in Red Sea'), True)
ok('land mines in Yemen stay off the Houthi line', 'houthi_yemen' in filed('Saudi project clears 900 mines in Marib and Hodeidah'), False)
ok('mines are no attack on the kingdom', [h for _, o, h in REAL if S._check_tripwires(S._ER.match_text(story(h, o)))], [])

print('FAILED %d' % bad if bad else 'all passed')
sys.exit(1 if bad else 0)
