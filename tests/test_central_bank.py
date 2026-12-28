"""Run: python tests/test_central_bank.py. No network. Successor headlines are invented."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import central_bank as C

NOW = datetime(2026, 12, 28, 18, tzinfo=timezone.utc)
bad = 0


def check(name, ok, got=''):
    global bad
    bad += not ok
    if not ok:
        print('   [FAIL] %s %s' % (name, got))


CASES = {
    None: [
        # The exit itself, and the guessing about who is next.
        "Bank of Israel governor Amir Yaron resigns",
        "Bank of Israel Governor Amir Yaron Resigns After 8 Years",
        "Amir Yaron steps down as Bank of Israel governor, warns against political pressure on central bank",
        "Israel's central bank governor Amir Yaron announces his resignation",
        "Bank of Israel head steps down early, warns of economic challenges facing government",
        "Shekel weakens sharply after BoI Governor quits",
        "Who will replace Amir Yaron as Bank of Israel governor?",
        "Leading candidate for Bank of Israel governor named in report",
        "Eisenkot expected to name new Bank of Israel governor next month",
        "Eisenkot to appoint Dana Levi as Bank of Israel governor, sources say it could take weeks",
        "Economists urge Eisenkot to appoint independent Bank of Israel governor",
        "Dana Levi in the running for Bank of Israel governor",
        "Government appoints new deputy governor of the Bank of Israel",
        "Bank of Israel governor picks fight with treasury over budget? Not so fast",
        "Yaron, appointed by Netanyahu in 2018, to leave Bank of Israel governor post",
        "Bank of England governor named in lawsuit",
        "Eisenkot names new defense chief",
        "נגיד בנק ישראל פרופ' אמיר ירון התפטר",
        "נגיד בנק ישראל אמיר ירון הודיע לאיזנקוט על התפטרותו",
        "המרוץ לכיסא נגיד בנק ישראל נפתח: אלו המועמדים להחליף את אמיר ירון",
        "פרישת הנגיד: השמות שעל הפרק והמבחן החדש של איזנקוט",
        "מי יחליף את אמיר ירון? המרוץ לתפקיד נגיד בנק ישראל",
        "בני זוג, ושורה של בכירים נוספים: המועמדים לתפקיד נגיד בנק ישראל הבא",
        "רפי גוזלן מעריך כי התפטרות הנגיד היא דווקא הבעת אמון בממשלה",
        "במועד רגיש: הנגיד יעזוב ברגעי ההכרעה על התקציב",
        "ברקע התפטרות הנגיד: הבורסה יורדת ב-1%, מניות הגז, הבנייה והביטוח נופלות",
        "דנה לוי צפויה להתמנות לנגידת בנק ישראל",
        "איזנקוט עדיין לא בחר בנגיד הבא של בנק ישראל",
        "מיטל כהן מונתה למנכ\"לית בנק לאומי",
        "הממשלה אישרה את מינוי המשנה לנגיד בנק ישראל",
        # The governor acts, or something else is named: rate decisions, panels, prizes.
        "Bank of Israel governor approves rate cut",
        "Bank of Israel chief picks steady rates over cut",
        "Bank of Israel governor Yaron names inflation as top risk",
        "Finance minister names panel to find Bank of Israel governor",
        "Bank of Israel governor selected as Banker of the Year",
        "Bank of Israel governor names new head of banking supervision",
        "Bank of Israel governor appoints committee on digital shekel",
        "Bank of Israel governor chooses caution, holds rates at 3.25%",
        "Israel's central bank chief picks fight with treasury over deficit",
        "Bank of Israel governor taps reserves to steady shekel",
        "Bank of Israel governor confirmed the rate will hold",
        "Bank of Israel governor named in lawsuit over bank fees",
        "Global Finance names Bank of Israel governor among world's best central bankers",
        "Magazine names Bank of Israel governor central banker of the year",
        "Rate cut approved as Bank of Israel governor warns of deficit",
        "Eisenkot names defense chief as Bank of Israel governor warns of deficit",
        "Government approves budget as Bank of Israel governor prepares to leave",
        "Cabinet approves defense budget, Bank of Israel governor objects",
        "Government approves committee to choose Bank of Israel governor",
        "Eisenkot appoints team to search for Bank of Israel governor",
        "Economist named adviser to Bank of Israel governor",
        "Dana Levi appointed Bank of Israel governor's chief of staff",
        "Andrew Abir named acting Bank of Israel governor",
        "Dana Levi named deputy governor of the Bank of Israel",
        "Monetary committee approves rate hold, Bank of Israel governor says",
        "New government sworn in as Bank of Israel governor warns on debt",
        "Bank of Israel governor sworn in as witness in bank trial",
        "Bank of Israel governor withdraws remarks on budget",
        "Bank of Israel governor pulls out of Davos panel",
        "Bank of Israel governor turns down pay rise",
        "Former Bank of Israel governor Karnit Flug named to budget panel",
        "Eisenkot picks Liran Avishar Ben Horin to lead talks with Bank of Israel governor",
        "נגיד בנק ישראל אישר הורדת ריבית",
        "נגיד בנק ישראל בחר להשאיר את הריבית ללא שינוי",
        "נגיד בנק ישראל מינה ועדה לבחינת עמלות הבנקים",
        "נגיד בנק ישראל נבחר לבנקאי השנה",
        "נגיד בנק ישראל מונה לוועדה בינלאומית",
        "נגיד בנק ישראל בחר בזהירות: הריבית נשארת 3.25%",
        "הוועדה המוניטרית אישרה: הריבית בבנק ישראל תרד",
        "הממשלה אישרה את התקציב למרות אזהרת נגיד בנק ישראל",
        "שרת האוצר מינתה ועדה לאיתור נגיד בנק ישראל",
        "דנה לוי מונתה ליועצת לנגיד בנק ישראל",
        "דנה לוי מונתה למשנה לנגיד בנק ישראל",
        "איזנקוט בחר שלא להשיב לנגיד בנק ישראל",
        "הממשלה הושבעה, נגיד בנק ישראל מזהיר מהגירעון",
        "הנגיד הבא: האתגרים שמחכים בבנק ישראל",
        "אנדרו אביר מונה לממלא מקום נגיד בנק ישראל",
        "אורח הכבוד בכנס יהיה נגיד בנק ישראל",
    ],
    'named': [
        "Eisenkot names Dana Levi as next Bank of Israel governor",
        "Dana Levi chosen to replace Yaron as Bank of Israel governor",
        "Israel names Dana Levi as next Bank of Israel governor",
        "Eisenkot picks economist to head Bank of Israel",
        "Government approves appointment of Bank of Israel governor",
        "Government approves appointment of Dana Levi as Bank of Israel governor",
        "Deputy governor Andrew Abir named Bank of Israel governor",
        "New Bank of Israel governor named: economist Dana Levi",
        "Israel names new central bank of Israel chief",
        "Eisenkot names Dana Levi to succeed Yaron as Bank of Israel governor",
        "Dana Levi tapped to lead Israel's central bank",
        "המשנה לנגיד, אנדרו אביר, מונה לנגיד בנק ישראל",
        "איזנקוט בחר נגיד חדש לבנק ישראל",
        "דנה לוי תהיה הנגידה הבאה של בנק ישראל",
        "Government approves Dana Levi as Bank of Israel governor",
        "Dana Levi appointed Governor of the Bank of Israel",
        "Eisenkot, finance minister tap Dana Levi for Bank of Israel governor",
        "דנה לוי תמונה לנגידת בנק ישראל",
        "איזנקוט בחר בדנה לוי לתפקיד נגידת בנק ישראל",
        "הממשלה אישרה את מינוי דנה לוי לנגידת בנק ישראל",
        "הנגיד הבא: יוסי כהן מונה לנגיד בנק ישראל",
        "דנה לוי נבחרה לנגידת בנק ישראל הבאה",
    ],
    'withdrew': [
        "Dana Levi withdraws candidacy for Bank of Israel governor",
        "Bank of Israel governor pick Dana Levi pulls out",
        "דנה לוי הסירה את מועמדותה לתפקיד נגידת בנק ישראל",
    ],
    'in_office': [
        "Dana Levi takes office as Bank of Israel governor",
        "New Bank of Israel governor Dana Levi sworn in",
        "New Bank of Israel governor sworn in",
        "דנה לוי נכנסה לתפקידה כנגידת בנק ישראל",
        "נגידת בנק ישראל דנה לוי הושבעה בבית הנשיא",
    ],
}
for want, rows in CASES.items():
    for t in rows:
        check('stage %s: %s' % (want, t), C.stage_of(t) == want, '-> %s' % C.stage_of(t))


# A second and third set, written after the reader and before it was corrected.
NOTHING = [
    'Bank of Israel governor picks up warning on housing credit',
    'Bank of Israel governor approved for second term in 2023',
    "Israel's central bank governor chosen to chair BIS committee",
    'BIS names Bank of Israel governor to advisory board',
    'Bank of Israel governor chosen as keynote speaker for Davos',
    'Knesset confirms Bank of Israel governor will testify on Monday',
    'Finance minister confirms Bank of Israel governor for budget meeting',
    'Treasury picks tax plan backed by Bank of Israel governor',
    'Government picks bigger deficit over advice from Bank of Israel governor',
    'Avishar Ben Horin names treasury chief to work with Bank of Israel governor',
    'Eisenkot names treasury chief for talks with Bank of Israel governor',
    'Cabinet approves pay rise for Bank of Israel governor',
    'Government approves fiscal council proposed by Bank of Israel governor',
    'Court approves Bank of Israel governor for role in bank trial',
    'Knesset panel approves bill on appointment of Bank of Israel governor',
    'Government approves rules for appointment of Bank of Israel governor',
    'Eisenkot appoints Levi as finance chief, thanks Bank of Israel governor',
    'Bank Leumi names former Bank of Israel governor as chairman',
    'Bank Hapoalim taps ex-Bank of Israel governor as chairman',
    'Eisenkot to announce pick for Bank of Israel governor on Sunday',
    'Poll: 40% approve of Bank of Israel governor',
    'Investors back Bank of Israel governor in rate fight',
    'Fed chair named; Bank of Israel governor sends congratulations',
    'Bank of Israel governor pick to be announced Sunday',
    'Bank of Israel governor pick will test Eisenkot',
    'Dana Levi declines to comment on Bank of Israel governor job',
    'New Bank of Israel governor faces budget fight',
    "New Bank of Israel governor must be independent, says Moody's",
    'Who is Dana Levi, the new Bank of Israel governor',
    'Dana Levi appointed to Bank of Israel monetary committee',
    'Eisenkot appoints Dana Levi to head Bank of Israel supervisory council',
    'Eisenkot appoints Dana Levi to head Bank of Israel search',
    'Bank of Israel head of research named to lead OECD unit',
    'נגיד בנק ישראל אישר את הורדת הריבית לאחר דיון',
    'הממשלה אישרה את הצעת נגיד בנק ישראל להקים מועצה פיסקלית',
    'הממשלה אישרה מינוי יועצת לנגיד בנק ישראל',
    'הכנסת אישרה העלאת שכר לנגיד בנק ישראל',
    'שרת האוצר בחרה בקו הפוך לנגיד בנק ישראל',
    'איזנקוט בחר בעימות עם נגיד בנק ישראל',
    'איזנקוט בחר בליברמן במקום להקשיב לנגיד בנק ישראל',
    'בנק לאומי מינה את קרנית פלוג, נגידת בנק ישראל לשעבר, לדירקטוריון',
    'דנה לוי מונתה לראש חטיבת המחקר, כפופה לנגיד בנק ישראל',
    'מונה מנכ"ל חדש לבנק ישראל',
    'הנגיד החדש של בנק ישראל ייכנס לתפקיד באפריל',
    'ליברמן נכנס לתפקיד ותקף את נגיד בנק ישראל',
    'שר חדש הושבע, נגיד בנק ישראל בירך',
    'נגיד בנק ישראל נכנס לתפקיד בתקופה קשה',
    'נגיד בנק ישראל ויתר על התפקיד בפורום הבינלאומי',
    'נגיד בנק ישראל יהיה חבר בקבינט',
    'בנק ישראל בחר: הריבית תישאר',
    'Bank of Israel governor selects gradual path on rates',
    'Bank of Israel governor picked apart by lawmakers over rates',
    'Israel approves budget; central bank governor warns of deficit',
    'Israel names price controls plan, central bank chief objects',
    'Israel approves defense plan despite central bank governor',
    'Israel approves bank tax opposed by central bank governor',
    'Israel names delegation for central bank governor meeting',
    "Israel's cabinet approves plan by central bank governor",
    'Eisenkot names war cabinet, central bank chief urges restraint',
    'Eisenkot picks fight with central bank governor',
    'Israel picks panel for central bank chief search',
    'Bank of Israel monetary committee picks 3.25% rate, governor says more cuts possible',
    'Bank of Israel committee approves cut in rates, governor in minority',
    'Rates committee named by Bank of Israel governor',
    "Bank of Israel's governor appoints Dana Levi as research chief",
    'Dana Levi appointed by Bank of Israel governor as research head',
    'Dana Levi named head of supervision at Bank of Israel',
    'Dana Levi named chief economist of the Bank of Israel',
    'Finance ministry names Dana Levi as contact for Bank of Israel governor',
    "Bank of Israel governor's term approved for extension",
    'Eisenkot chooses words carefully on Bank of Israel governor',
    "Moody's names Bank of Israel governor exit as key risk",
    'S&P names exit of Bank of Israel governor as risk',
    'Eisenkot taps Yaron for fiscal council after Bank of Israel governor job',
    'Cabinet approves choice of rate path, says Bank of Israel governor',
    'Bank of Israel governor begins term of fiscal restraint',
    'New central bank rules approved by Bank of Israel governor',
    'President confirms meeting with Bank of Israel governor',
    'Knesset approves law on Bank of Israel governor in first reading',
    'Government approves search for Bank of Israel governor',
    'הריבית נבחרה כאזהרה: נגיד בנק ישראל מסביר',
    'הוועדה המוניטרית בחרה בהורדת ריבית, נגיד בנק ישראל הסביר',
    'נגיד בנק ישראל מינה את דנה לוי לראש חטיבת המחקר',
    'נגיד בנק ישראל מונה ליו"ר ועדת הבנקים המרכזיים',
    'הכנסת אישרה את החוק שמגביל את נגיד בנק ישראל',
    'הממשלה אישרה את מינוי שגריר חדש; נגיד בנק ישראל הזהיר',
    'ליברמן מינה את יוסי כהן למנכ"ל, ביקורת מצד נגיד בנק ישראל',
    'מנכ"ל האוצר מונה, ייפגש עם נגיד בנק ישראל',
    'איזנקוט בחר במתווה שהציע נגיד בנק ישראל',
    'הממשלה בחרה בתקציב מנוגד לעמדת נגיד בנק ישראל',
    'אושר: נגיד בנק ישראל ישתתף בקבינט',
]
SOMETHING = [
    ('named', 'Eisenkot appoints Dana Levi to head Bank of Israel'),
    ('named', 'Israel appoints Dana Levi as central bank governor'),
    ('named', 'Israeli cabinet approves Dana Levi as central bank chief'),
    ('named', 'Dana Levi is named the next governor of the Bank of Israel'),
    ('named', 'Dana Levi named to replace Yaron as Bank of Israel governor'),
    ('named', "Israel's cabinet confirms Dana Levi as Bank of Israel governor"),
    ('named', 'Eisenkot nominates Dana Levi for Bank of Israel governor'),
    ('named', 'הממשלה אישרה פה אחד את מינויה של דנה לוי לנגידת בנק ישראל'),
    ('named', 'אנדרו אביר נבחר לתפקיד נגיד בנק ישראל'),
    ('named', 'אנדרו אביר יחליף את ירון: מונה לנגיד בנק ישראל'),
    ('named', 'איזנקוט מינה את אנדרו אביר לנגיד בנק ישראל'),
    ('in_office', 'Dana Levi takes over as Bank of Israel governor'),
    ('in_office', 'New Bank of Israel governor takes office'),
    ('in_office', 'דנה לוי הושבעה כנגידת בנק ישראל'),
    ('in_office', 'הנגיד החדש אנדרו אביר נכנס לתפקיד'),
    ('withdrew', "Eisenkot's pick for Bank of Israel governor withdraws"),
    ('named', "Israel's Eisenkot picks Dana Levi as central bank chief"),
    ('named', 'Israeli government names Dana Levi as next central bank governor'),
    ('named', 'Dana Levi appointed as new Bank of Israel governor, replacing Yaron'),
    ('named', 'President Herzog appoints Dana Levi as governor of the Bank of Israel'),
    ('named', 'ירון עוזב: דנה לוי תחליף את ירון ומונתה לנגידת בנק ישראל'),
    ('in_office', 'Dana Levi sworn in as Bank of Israel governor'),
]
for t in NOTHING:
    check('nothing: ' + t, C.stage_of(t) is None, C.stage_of(t))
for want, t in SOMETHING:
    check('%s: %s' % (want, t), C.stage_of(t) == want, C.stage_of(t))

# The governor as the one who acts never counts, whatever the verb and the object.
POSTS = ['Bank of Israel governor', "Israel's central bank chief", 'Bank of Israel governor Amir Yaron', 'BoI Governor', 'Governor of the Bank of Israel']
VERBS = ['names', 'nominates', 'picks', 'chooses', 'selects', 'taps', 'appoints', 'installs', 'approves', 'confirms', 'backs', 'signs', 'named', 'picked',
         'chose', 'selected', 'appointed', 'approved', 'confirmed']
THINGS = ['rate cut', 'rate hold at 3.25%', 'panel on bank fees', 'Dana Levi as deputy', 'Dana Levi to head research', 'Dana Levi for supervision post',
          'new bank rules', 'inflation as top risk', 'appointment of research head', 'as Banker of the Year', 'to chair global committee', 'for a prize']
n = 0
for post in POSTS:
    for verb in VERBS:
        for thing in THINGS:
            for t in ('%s %s %s' % (post, verb, thing), ('%s %s %s' % (post, verb, thing)).title(), 'Shekel steady: %s %s %s' % (post, verb, thing)):
                n += 1
                check('subject: ' + t, C.stage_of(t) is None, C.stage_of(t))
for post in ('נגיד בנק ישראל', 'נגיד בנק ישראל אמיר ירון', 'השקל יציב: נגיד בנק ישראל', 'נגידת בנק ישראל'):
    for verb in ('מינה', 'בחר', 'אישר', 'מונה', 'נבחר', 'מינתה', 'בחרה', 'אישרה', 'מונתה', 'נבחרה'):
        for thing in ('הורדת ריבית', 'את הורדת הריבית', 'בריבית קבועה', 'ועדה לבחינת עמלות', 'את דנה לוי למשנה לנגיד', 'ליו"ר ועדה בינלאומית',
                      'את דנה לוי לראש חטיבת המחקר', 'לבנקאי השנה', 'להשאיר את הריבית', 'את מינוי ראש חטיבת המחקר'):
            n += 1
            t = '%s %s %s' % (post, verb, thing)
            check('subject: ' + t, C.stage_of(t) is None, C.stage_of(t))
print('%d built headlines with the governor as subject' % n)


def story(title, when):
    return {'title': title, 'url': 'https://news.google.com/x', 'source': 'Google News HE - Bank of Israel',
            'published': when.strftime('%a, %d %b %Y %H:%M:%S GMT')}


# Nothing chosen yet: the text as it reads today.
card, st = C.build('israel', [story("Bank of Israel governor Amir Yaron resigns - Reuters", NOW)], None, NOW)
check('today', card['stage'] == 'leaving' and card['days_left'] == 93 and '93 days left' in card['facts'], card)
check('today: nothing latest', card['latest'] is None and not card['review_due'])

# One outlet, or one outlet under two names, does not move it. Two do.
named_he = story("דנה לוי תמונה לנגידת בנק ישראל - כלכליסט", NOW)
named_en = story("Eisenkot names Dana Levi as next Bank of Israel governor - calcalistech.com", NOW)
other = story("Dana Levi appointed Governor of the Bank of Israel - Globes", NOW - timedelta(hours=1))
check('one outlet', C.build('israel', [named_he], None, NOW)[1]['stage'] == 'leaving')
check('one outlet, two names', C.build('israel', [named_he, named_en], None, NOW)[1]['stage'] == 'leaving')
card, st = C.build('israel', [named_he, other], None, NOW)
check('two outlets', st['stage'] == 'named' and '2 news outlets' in card['topline'], st)
check('latest prefers an English headline', card['latest']['outlet'] == 'Globes', card['latest'])
he2 = story("הממשלה אישרה את מינוי דנה לוי לנגידת בנק ישראל - TheMarker", NOW - timedelta(hours=2))
check('latest shows an English outlet name', C.build('israel', [named_he, he2], None, NOW)[0]['latest']['outlet'] == 'Calcalist')
check('no guess of a name', 'Dana' not in card['topline'] + card['facts'])
check('undated or old stories do not count', C.build('israel', [dict(named_he, published=''), dict(other, published='Mon, 01 Dec 2025 10:00:00 GMT')], None, NOW)[1]['stage'] == 'leaving')

# The stage stays when the headlines fade, and moves on when the news does.
later = NOW + timedelta(days=20)
check('stays', C.build('israel', [], st, later)[1]['stage'] == 'named')
out = [story("Bank of Israel governor pick Dana Levi pulls out - Reuters", later), story("Dana Levi withdraws candidacy for Bank of Israel governor - Haaretz", later)]
card, st2 = C.build('israel', out + [named_he, other], st, later)
check('withdrew', st2['stage'] == 'withdrew' and 'open again' in card['topline'], st2)
check('old reports do not name it again', C.build('israel', [named_he, other], st2, later)[1]['stage'] == 'withdrew')

# The date passes.
april = datetime(2027, 4, 2, 9, tzinfo=timezone.utc)
card, _ = C.build('israel', [], None, april)
check('date passed', 'has passed' in card['topline'] and 'days left' not in card['facts'] and 'can stay' not in card['facts'], card)
card, st3 = C.build('israel', [story("Dana Levi takes office as Bank of Israel governor - Reuters", april), story("New Bank of Israel governor Dana Levi sworn in - Globes", april)], st, april)
check('in office', st3['stage'] == 'in_office' and 'new governor' in card['topline'], st3)
check('in office: no gap line', not any('empty' in w for w in card['watch']))
check('leaves the page', C.build('israel', [], st3, april + timedelta(days=31))[0] is None)
check('an earlier exit is not reused', C.build('israel', [], dict(st3, announced='2018-01-01'), NOW)[1]['stage'] == 'leaving')
check('no such country', C.build('atlantis', [], None, NOW) == (None, None))
check('review nag', C.build('israel', [], None, NOW + timedelta(days=16))[0]['review_due'])

# A stored stage goes when its headline is no longer read that way.
wrong = dict(st, headline='Bank of Israel governor approves rate cut')
check('a misread record heals', C.build('israel', [], wrong, later)[1]['stage'] == 'leaving')
rate = [story('Bank of Israel governor approves rate cut - Reuters', NOW), story('Bank of Israel governor approves rate cut - Globes', NOW)]
check('two outlets on a rate cut', C.build('israel', rate, None, NOW)[1]['stage'] == 'leaving')

# Outlet names.
check('Calcalist', C.english_outlet('תקציב - כלכליסט') == 'תקציב - Calcalist')
check('other outlets stay', C.english_outlet('Strike - Al Jazeera') == 'Strike - Al Jazeera' and C.english_outlet('no outlet') == 'no outlet')

# ASD-STE100: short sentences, no dashes, no contractions.
for when, prior in ((NOW, None), (later, st), (later, st2), (april, None), (april, st3)):
    c, _ = C.build('israel', [], prior, when)
    for text in [c['topline'], c['facts'], c['why'], c['note']] + c['reported'] + c['watch']:
        for s in text.replace('? ', '. ').split('. '):
            check('25 words at most: ' + s, len(s.split()) <= 25, len(s.split()))
        check('no dash: ' + text, not any(d in text for d in ('\u2013', '\u2014', ' - ')))

print('central bank: %s' % ('all checks pass' if not bad else '%d FAILED' % bad))
sys.exit(1 if bad else 0)
