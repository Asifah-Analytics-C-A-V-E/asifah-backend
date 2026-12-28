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
    ],
    'named': [
        "Eisenkot names Dana Levi as next Bank of Israel governor",
        "Dana Levi chosen to replace Yaron as Bank of Israel governor",
        "Israel picks economist Dana Levi as central bank chief as Israel's central bank governor exits",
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
        "דנה לוי נכנסה לתפקידה כנגידת בנק ישראל",
        "נגידת בנק ישראל דנה לוי הושבעה בבית הנשיא",
    ],
}
for want, rows in CASES.items():
    for t in rows:
        check('stage %s: %s' % (want, t), C.stage_of(t) == want, '-> %s' % C.stage_of(t))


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
