"""python3 tests/test_israel_news_counts.py -- no network. What the news counts on the Israel page hold."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import israel_news_counts as C

bad = []


def t(f, want, headlines):
    for h in headlines:
        if bool(f(h)) != want:
            bad.append('%s should be %s: %s' % (f.__name__, want, h))


t(C.mentions_strike, True, [
    'Funeral held for Hezbollah commander killed in Israeli strike',
    'IDF probe finds hostage likely killed in Gaza airstrike two days after October 7',
    'Israel strikes east Lebanon after evacuation warning following death of Hezbollah commander',
    'Israel issues evacuation warning, launches fresh strikes in Lebanon',
    'Aid workers killed in Israeli strike in Gaza',
    'Doctors say Israeli strike hit Gaza hospital',
    'Israel threatens to strike Beirut again',
    'Houthi missile fired at Israel intercepted',
    'IDF targets top Hamas commander in strike on south Gaza hospital',
    'Israel bombed another hospital in Gaza. So what?',
    'القناة 12 الإسرائيلية: قصف بيروت بثلاثة قنابل',
    'غارة إسرائيلية على جنوب لبنان',
    'צה"ל תקף מטרות של חיזבאללה בדרום לבנון',
    'תקיפה בעזה: שלושה הרוגים',
    'Students among dead as strike hits school in Khan Younis',
    "'We failed spectacularly': Barnea says unsuccessful strike on Hamas leaders in Qatar was 'catastrophe'",
    'Three killed in Israeli drone strike near Tyre, Lebanon',
    'Israel kills Hezbollah military chief in major attack in Lebanon, strike hits Beirut suburb',
])
t(C.mentions_strike, False, [
    'Israeli doctors go on strike over budget cuts',
    'Histadrut calls general strike in Israel',
    'Teachers in Tel Aviv strike over pay',
    'Ben Gurion airport workers strike, flights in Israel delayed',
    'Israel, Hamas strike deal on Gaza',
    'High Court strikes down Israeli law on judges',
    'US strike on Cuba kills five',
    'Oil futures stabilise after spike from US strike on Cuba',
    'Russia strikes Kyiv with missiles',
    'Israeli drone maker hits record on Tel Aviv exchange',
    'Israel warns of flooding',
    'שביתה כללית במשק בישראל',
    'إضراب عام في إسرائيل',
    'תקיפה מינית בתל אביב: חשוד נעצר',
    'Prisoners in Israel end hunger strike',
    'Israel strikes balance between budget and defense',
    'Israeli nurses end strike after deal',
    'Man struck by car in Jerusalem',
])
t(C.mentions_fighting, False, [
    'Israel issues travel warning for Turkey',
    "Deadline for Israel's 2027 budget nears",
    'Israeli start-up award goes to Haifa team',
    'Minister had heart attack',
    'War of words between Lapid and Netanyahu',
    'Warsaw summit opens',
    'Warm winter in Israel',
    'Coalition deadlock over draft law',
    'Eisenkot fired adviser',
    'Israel launched new satellite',
    'Charm offensive in Washington',
])
t(C.mentions_fighting, True, [
    'Gaza death toll passes 75,000, Health Ministry says',
    'Two soldiers killed in Gaza',
    'War with Iran: what next',
    'Clashes in Jenin leave three wounded',
    'Attack in Jerusalem: two hurt',
    'IDF probe: Gaza hostage Tamir Nimrodi was likely killed in Israeli airstrike',
])
t(C.election_talk, True, [
    'Opposition parties submit first no-confidence motions against Eisenkot government',
    'אי האמון הראשון באיזנקוט: זה מה שבחר בנט לעשות',
    'Eisenkot government survives no-confidence vote',
    'Netanyahu calls for early elections',
    'Israel could head to early elections if budget fails',
    'Netanyahu vows to bring down Eisenkot government',
    'Poll: if elections were held today, Likud would win 30 seats',
    'UTJ threatens to quit the coalition over draft law',
    'Shas files bill to dissolve Knesset',
    'הליכוד יגיש הצעת אי אמון בממשלה',
    'הצעת חוק לפיזור הכנסת עולה להצבעה',
    'Former prime minister Netanyahu: new elections by spring',
    'الليكود يقدم مقترح حجب الثقة عن حكومة آيزنكوت',
    "Ra'am leaves coalition talks, Israel's government on the brink",
    'No-confidence vote fails in Knesset 47-58',
    "Will Israel's minority government collapse over the 2027 budget?",
])
t(C.election_talk, False, [
    'Germany heads for early elections',
    'Netanyahu comments on US midterm elections',
    "Iraq's parliament fails to form government",
    'Israel watches as Bulgaria calls snap election',
    'Netanyahu government collapses as Knesset dissolved',
    'Prime Minister Netanyahu calls early elections',
    'Lapid coalition loses majority in Knesset',
    '25th Knesset dissolved, elections set',
    'Israel election 2026: where every party stands on the judicial overhaul',
    'הכנסת ה-26: הרכב הכנסת ותוצאות בחירות 2026',
    'הכנסת אישרה: גדי איזנקוט הוא ראש הממשלה ה־15',
    'בחירות מוקדמות בבולגריה',
    'Knesset approves budget reading',
    "Netanyahu's strategy: Turn violent protests into a path back to power",
    'Eisenkot taps former IDF spokesman as national spokesperson',
    'Israel warns Lebanese government could collapse',
    'ממשלת נתניהו נפלה: פיזור הכנסת אושר',
    'Israel says Hamas government in Gaza will fall',
    'Knesset dissolved in 2022: what happened',
    'Japan calls snap election, Israeli stocks rise',
    "UK's Labour government on the brink, Israel ties at risk",
    'Hamas rejects new elections in Gaza, Israel says',
])
t(C.mentions_strike, True, [
    'Israel airstrike on Gaza hospital kills 6 people, Hamas-run health ministry says',
    'Athlete killed by Israeli strike in Gaza was Islamic Jihad commander',
    'Israel kills Hezbollah chief of staff in targeted strike, citing rearmament',
    'Three blasts rock Beirut after Israeli jets strike suburb',
    'Hezbollah says top commander killed in Israeli strike near Beirut',
    'Israel escalates military action in Lebanon with airstrikes',
    'Israeli forces strike Hodeidah port in Yemen',
    'IDF carries out warning strike in Rafah',
    'Iran strikes back at Israel',
    'Israel, on alert, strikes Syria',
    'Nurses killed as Israel bombs Gaza clinic',
    'Israeli strike on Rafah tent camp',
    'Rocket from Gaza hits Sderot home',
    'Strike in Gaza City kills journalist',
    'طائرات الاحتلال تشن غارات على غزة',
    'יורט טיל ששוגר מתימן לעבר ישראל',
])
t(C.mentions_strike, False, [
    'Israel warns of new sanctions',
    "Teachers' union strike shuts Israeli schools",
    'Israeli junior doctors begin strike',
    "Lebanon's teachers strike over salaries",
    'Beirut airport employees hold strike over wages',
    "Israel's port workers strike",
    'Israeli police arrest 100 pro-Netanyahu protesters following riots in Tel Aviv',
    'Eisenkot, Trump strike a deal on Hamas',
    'Netanyahu strikes defiant tone at Likud rally',
    'Israeli law struck down by High Court',
    'Strike by Israeli nurses enters third day',
    'Railway strike in Germany strands Israelis',
    'Lebanon civil servants on strike',
    'התקיפה ראש הממשלה את דבריו',
])
t(C.mentions_fighting, True, [
    "Israel's war in Gaza enters new phase",
    'Soldier dies of wounds in Gaza',
    'Terror attack near Hebron',
    'Knife attack in Tel Aviv leaves one dead',
    "מחבל נהרג בג'נין",
])
t(C.mentions_fighting, False, [
    'Israel forwards proposal to Hamas',
    'Toward a new budget',
    'Dead Sea hotels reopen',
    'Israel rewards tech firms',
    'Hardware firm opens Haifa office',
    'Eisenkot meets warden of prison',
    'Cyber attack on Israeli bank',
])
t(C.election_talk, True, [
    'Eisenkot wins first no-confidence test in Knesset',
    'Likud: we will topple this government within months',
    "Israel's coalition collapses over Haredi draft",
    'Shas quits coalition',
    'Eisenkot government loses majority after two MKs defect',
    "Early elections in Israel? Ra'am sets conditions",
    'Knesset rejects two no-confidence motions',
    'Israel heads to the polls again after budget fails',
    'Opposition to file bill to disperse Knesset',
    'Netanyahu: Eisenkot government will fall soon',
    'Israeli opposition leader Netanyahu pledges to bring down government',
    'ש"ס מאיימת לפרוש מהקואליציה',
    'הכנסת דחתה את הצעות אי האמון',
    'Bennett says he will not back no-confidence motion',
    'Ben Gvir calls for new election',
])
t(C.election_talk, False, [
    "Israel's Knesset votes to dissolve, triggering fifth election in 2022",
    'Knesset dissolves; Lapid to become caretaker prime minister',
    'Sources: Bennett-Lapid government on verge of collapse',
    'Netanyahu coalition on brink over draft bill',
    'French government falls in no-confidence vote, Israeli shares dip',
    'Iraqi elections: Israel watches Iran-backed parties',
    "Trump hails Israel's assassination of Hezbollah No. 2",
    "Israel's Eisenkot meets Lebanese president",
    "Who won Israel's election? Final results",
    'Eisenkot sworn in as prime minister',
    'Bank of Israel governor Yaron to leave early',
    'Syria holds new elections, Netanyahu sceptical',
    'Likud primaries set for March',
])


def story(title, source='Google News - War', url='https://news.google.com/x', **more):
    return dict(title=title, source=source, url=url, **more)


# Headlines on the page: from outlets that we know.
for title, source, url, want in [
        ('Israel confirms when Gaza ceasefire will come into effect after deal - The Irish Sun', 'Google News - Hostages', '', False),
        ('El-Sisi, Eisenkot Discuss Gaza Ceasefire And Hamas Disarmament - Arise News', 'Google News - Hostages', '', False),
        ('Israel strike - Yeni Safak English', 'Google News - War', '', False), ('A message', 'WarMonitors', 'https://t.me/x/1', False),
        ('X - Haaretz', 'Haaretz (alt path)', '', True), ('X - The Jerusalem Post', 'Google News - War', '', True), ('X - JNS.org', 'Google News - War', '', True),
        ('X - JNS', 'Google News - War', '', True), ('X - BBC', 'Google News - War', '', True), ('X - The Times of Israel', 'Times of Israel', '', True),
        ('No name at the end', 'Jerusalem Post', 'https://www.jpost.com/1', True), ('X - \u05e1\u05e8\u05d5\u05d2\u05d9\u05dd', 'Google News HE - Elections', '', True),
        ('X - AP News', 'Google News - War', '', True), ('X - NPR', 'Google News - War', '', True), ('X - DW.com', 'Google News - War', '', True), ('X - Al Jazeera', 'Google News - War', '', True)]:
    if C.shown(story(title, source, url or 'https://news.google.com/x')) != want:
        bad.append('shown should be %s: %s' % (want, title))

# The election count: this week only, also while the page's news limit is off.
NOW = datetime(2026, 12, 28, 14, tzinfo=timezone.utc)
day = lambda n: (NOW - timedelta(days=n)).strftime('%a, %d %b %Y %H:%M:%S GMT')
MOTION = 'Opposition parties submit first no-confidence motions against Eisenkot government - JNS'
for name, a, want in [('Dec 21 motion', story(MOTION, dated=day(7)), None), ('an old date', story(MOTION, dated=day(30)), 'too old'),
                      ('no date', story(MOTION, dated='', published=''), 'no date'), ('another subject', story('Rain in Haifa - JNS', dated=day(1)), ''),
                      ('a Telegram date', story('Likud submits no-confidence motion - Kan', 'Kan', 'https://t.me/kan/1', published=NOW.isoformat()), None),
                      ('an old story with a new date', story('Netanyahu government collapses as Knesset dissolved - Reuters', dated=day(1)), 'about an earlier government'),
                      ("a paper's section name", story('\u05d2\u05d3\u05d9 \u05d0\u05d9\u05d6\u05e0\u05e7\u05d5\u05d8 \u05d4\u05d5\u05d0 \u05e8\u05d0\u05e9 \u05d4\u05de\u05de\u05e9\u05dc\u05d4 - \u05d1\u05d7\u05d9\u05e8\u05d5\u05ea 2026 - Haaretz', dated=day(1)), '')]:
    got = C.why_not_election(a, 7, NOW)
    if got != want:
        bad.append('%s: %r, not %r' % (name, got, want))

# A Telegram channel can be about any country.
for title, url, want in [('Three killed in Kyiv attack', 'https://t.me/x/1', False), ('Three killed in Gaza attack', 'https://t.me/x/1', True),
                         ('Three killed in attack - Haaretz', 'https://news.google.com/x', False), ('Israel issues travel warning - War Monitor', 'https://news.google.com/x', False)]:
    if C.counts_as_fighting(story(title, url=url)) != want:
        bad.append('counts_as_fighting should be %s: %s' % (want, title))


# A news story too must name Israel, a place in or near it, or a side in its fighting.
def news(title):
    return C.counts_as_fighting(story(title + ' - The Times of Israel'))


t(news, True, [
    'IDF kills Hizballah commander in drone strike',
    'IDF: two soldiers killed, five wounded',
    'Hamas says top commander killed',
    'Hezbollah vows response after deadly blast',
    'Hizbullah fighters killed in ambush',
    'Houthis fire ballistic missile at Israel',
    'Houthi ballistic missile intercepted, sirens sound across the center',
    'Iran launches ballistic missile attack on Israel, killing four',
    'Iranian missiles hit Haifa refinery, three dead',
    'Mossad blamed for deadly explosion in Tehran',
    'Palestinian teen killed by settlers',
    'Two killed in Ashkelon rocket attack',
    'Five killed in Nuseirat overnight',
    'Shin Bet foils stabbing attack',
    'Reservist killed in training accident',
    'Hostage was killed on October 7, military finds',
    'UNIFIL peacekeeper wounded in blast',
    'Blast near Tyre leaves two dead',
    'Clashes near Naqoura',
    "Medic dies of wounds after Modi'in attack",
    'שני חיילים נהרגו בצפון',
    'חמאס: המלחמה לא נגמרה',
    'פלסטיני נהרג בחברון',
    'פיגוע דקירה באשקלון: שני פצועים',
    'טיל מתימן יורט, אזעקות במרכז: פצוע קל במנוסה למרחב מוגן',
    'חיזבאללה: שלושה מאנשינו נהרגו',
    'שב"כ סיכל פיגוע',
    'מילואימניק נהרג בתאונה מבצעית',
    'שלושה הרוגים בעזה',
    'קרבות בין צה"ל לחמאס ברפיח',
    'استشهاد فلسطيني برصاص مستوطنين',
    'شهيدان في النصيرات',
    'مقتل جندي إسرائيلي في غزة',
    'المقاومة تعلن مقتل جنود',
    'قتلى وجرحى في صيدا',
    'حزب الله: مقتل قيادي',
    'الحوثيون: هجوم بصاروخ باليستي على تل أبيب',
])
t(news, False, [
    'Trump says no more attacks on Cuba planned',
    'Trump announces US strikes on Cuba',
    'Three arrested for alleged death threats to Eisenkot, Golan, MK Yonatan Shalev',
    'ישראל וסוריה מתקרבות להסכם',
    'Cuban death toll rises after US strikes',
    'Chief rabbi blocks Argentine meat shipment after mysterious death triggers kosher doubts',
    "86% of bus drivers say they're afraid to work amid attacks during right-wing riots",
    'Three killed in Kyiv drone attack',
    'War in Ukraine enters fifth year',
    'Two dead in Sydney shooting attack',
    'Kataib Hezbollah attacks US base in Iraq',
    "Kata'ib Hizballah claims deadly attack on embassy",
    'Houthis attack ship in Red Sea, two dead',
    'Iran executes man over protest killing',
    'Iranian drone attack on Kuwait kills one',
    'Yair Golan attacks opposition over riots',
    'Russian reservists killed in Donetsk',
    'Sirens in south Korea after missile launch kills two',
    'Netanyahu attacks Eisenkot over budget',
    'Rabbi stabbed in Paris attack',
    'חיילים אמריקאים נהרגו בעיראק',
    'פיגוע בברלין: ארבעה הרוגים',
    'נתניהו: המלחמה על הדמוקרטיה',
    'רצפת המפעל קרסה, שני הרוגים בהודו',
    'מלחמת רוסיה-אוקראינה: 12 הרוגים בקייב',
    'مقتل خمسة في انفجار في كابول',
    'كتائب حزب الله: هجوم على القاعدة الأمريكية',
    'مقتل قائد في فيلق القدس في طهران',
    'المقاومة الإسلامية في العراق: هجوم على قاعدة أمريكية',
    'حرب السودان: عشرات القتلى في الفاشر',
])
# Telegram is held to the names it had before.
if C.counts_as_fighting(story('Two dead in Sydney attack', url='https://t.me/x/1')) or not C.counts_as_fighting(story('Two dead in Gaza', url='https://t.me/x/1')):
    bad.append('Telegram reads differently')
for title, want in [('Rain in Haifa', ''), ('Two dead in Sydney attack', 'no place'), ('Two dead in Gaza', None)]:
    if C.why_not_fighting(story(title)) != want:
        bad.append('why_not_fighting: %s' % title)

if bad:
    print('\n'.join(bad))
    sys.exit('%d checks failed' % len(bad))
print('Israel news counts: all checks passed')
