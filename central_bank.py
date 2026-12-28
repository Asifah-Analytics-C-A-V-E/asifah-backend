"""
central_bank.py -- Asifah Analytics, Middle East backend
v1.0.0 -- 28 December 2026

WHEN THE HEAD OF A CENTRAL BANK LEAVES EARLY: the line on the governance card.
Israel is the first country. It is information only: it sets no level and no score.

WHAT IS TYPED IN AND WHAT IS LIVE
  Typed in (EXITS): what the bank and the governor announced, with dates and sources.
  Live: the days left, and the stage of the search for a successor. The stage is read
  from headlines, and each step needs two different outlets:
      leaving    announced, nobody chosen yet
      named      a successor is reported as chosen
      withdrew   the reported choice has pulled out, so the post is open again
      in_office  the new governor has started
  When the leaving date passes and nobody has started, the text says so by itself.
  The line leaves the page SHOW_AFTER_START_DAYS after the new governor starts.

A list of candidates is not a choice. "Who will replace Yaron?", "leading candidate" and
"expected to be named" move nothing. Asifah does not type a name that it read in a
headline: it shows the headline, its outlet and its date.

No network calls here. The caller fetches SEARCHES and passes the stories in.
"""

import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import evidence_rules as _ER

__version__ = '1.0.0'

OUTLETS_NEEDED = 2
SHOW_AFTER_START_DAYS = 30
REVIEW_EVERY_DAYS = 14

# Google News prints the outlet's own-language name. One outlet, one name, so that it
# is shown in English and never counts twice.
OUTLET_NAMES = {
    'כלכליסט': 'Calcalist', 'www.calcalist.co.il': 'Calcalist', 'calcalist.co.il': 'Calcalist',
    'calcalistech.com': 'Calcalist', 'www.calcalistech.com': 'Calcalist', 'ctech': 'Calcalist',
    'calcalist': 'Calcalist', 'calcalistech': 'Calcalist',
    'ynetnews': 'Ynet', 'ynet': 'Ynet', 'ynet.co.il': 'Ynet',
    'גלובס': 'Globes', 'globes': 'Globes', 'en.globes.co.il': 'Globes',
    'הארץ': 'Haaretz', 'haaretz': 'Haaretz', 'haaretz.com': 'Haaretz',
    'ישראל היום': 'Israel Hayom', 'israel hayom': 'Israel Hayom',
    'themarker': 'TheMarker', 'דה מרקר': 'TheMarker',
}


def english_outlet(title):
    """'Headline - כלכליסט' -> 'Headline - Calcalist'. Any other title is returned as it is."""
    title = str(title or '')
    if ' - ' not in title:
        return title
    head, tail = title.rsplit(' - ', 1)
    name = OUTLET_NAMES.get(tail.strip().lower())
    return '%s - %s' % (head, name) if name and head.strip() else title


EXITS = {
    'israel': {
        'bank': 'Bank of Israel',
        'governor': 'Amir Yaron',
        'told': 'Prime Minister Gadi Eisenkot',
        'announced': '2026-12-27',
        'leaves_by': '2027-03-31',
        'term_ended': 'December 2028',
        'deputy': 'Andrew Abir',
        'reviewed': '2026-12-28',
        'title': 'Bank of Israel: the governor is leaving early',
        'why': ('The governor leads the committee that sets interest rates, free from orders by politicians. That '
                'independence helps investors to trust the shekel and Israeli debt. The change comes while the '
                'government writes a budget with much higher defense spending. Yaron was a leading public voice on '
                'what that spending will cost. The effect also crosses a border. The West Bank and Gaza use the '
                'shekel, so a weaker shekel raises the price of imports there too.'),
        'reported': [
            'The letter that announced the exit gives no reason (Times of Israel, Calcalist).',
            'A few days before, Yaron warned that the 2027 defense plan needs steep tax increases, or the deficit '
            'and the debt will jump (Reuters).',
            'The finance minister says that the choice of a new governor will be professional (Ynet).',
            'On Dec 28, 2026, the shekel fell about 1.6% against the dollar in early trading. World markets also '
            'fell that day. An analyst at Israel Discount Bank said that this alone did not explain the drop (Globes).',
        ],
        'watch_open': [
            'The successor. An independent economist would calm investors. A political ally would worry them.',
            'The timing. Yaron can leave before the Knesset votes on the budget.',
        ],
        'watch_chosen': [
            'The approval. A review committee checks the candidate, the government votes, and the president makes '
            'the appointment.',
            'The first decisions. Does the new governor hold the same line on interest rates and on the budget?',
        ],
        'sources': [
            {'name': 'Bank of Israel', 'url': 'https://www.boi.org.il/en/communication-and-publications/press-releases/28-12-2026/'},
            {'name': 'Reuters (Al-Monitor)', 'url': 'https://www.al-monitor.com/originals/2026/12/israels-central-bank-governor-amir-yaron-announces-his-resignation'},
            {'name': 'Times of Israel', 'url': 'https://www.timesofisrael.com/bank-of-israel-head-steps-down-early-warns-of-economic-challenges-facing-government/'},
            {'name': 'Calcalist (Hebrew)', 'url': 'https://www.calcalist.co.il/local_news/article/hk6g00y0zme'},
            {'name': 'Globes', 'url': 'https://en.globes.co.il/en/article-shekel-weakens-sharply-after-boi-governor-quits-1001569241'},
        ],
    },
}

SEARCHES = {
    'israel': [
        ('https://news.google.com/rss/search?q=%D7%A0%D7%92%D7%99%D7%93+%D7%91%D7%A0%D7%A7+%D7%99%D7%A9%D7%A8%D7%90%D7%9C+when:7d&hl=iw&gl=IL&ceid=IL:iw',
         'Google News HE - Bank of Israel'),
        ('https://news.google.com/rss/search?q=%22Bank+of+Israel%22+governor+when:7d&hl=en&gl=US&ceid=US:en',
         'Google News - Bank of Israel'),
    ],
}

# ── Reading the stage from a headline ───────────────────────────────────
_POST = re.compile(
    r"(?:bank of israel|israel(?:i|'s)? central bank|\bboi\b)[^.;]*\b(?:governor|chief|head)\b"
    r"|\b(?:governor|chief|head)\b[^.;]*(?:bank of israel|israel(?:i|'s)? central bank|\bboi\b)"
    r"|נגיד(?:ת)? בנק ישראל|נגיד(?:ת)? ה?בנק ה?מרכזי|(?:^|[\s,:\"'(])[הלכ]נגיד(?:ה|ת)?(?![א-ת])", re.I)

# Talk about who it might be. A headline with one of these moves nothing.
_MAYBE = re.compile(
    r"\?|\b(?:could|may|might|would|should|likely|unlikely|expected|reportedly considering|candidates?|contenders?|"
    r"front-?runners?|favou?rites?|shortlist|race|in the running|considers?|considering|weighs?|weighing|mulls?|eyes|"
    r"eyeing|who will|next week|deputy governor|vice governor|acting governor|former governor|ex-governor|if|until|before|"
    r"yet to|not yet|still no|without|delays?|delayed|fails? to|search for|calls? (?:on|for)|urges?|wants?|must|to name|to appoint|"
    r"to pick|to choose|rejects?|rejected|refuses?|refused|opposes?|blocks?|blocked|denies)\b"
    r"|מועמד|מרוץ|עשוי|עשויה|צפוי|צפויה|אולי|שוקל|מי יחליף|מי יהי|מי תהי|ממלא מקום|ממלאת מקום|המשנה לנגיד|משנה לנגיד|"
    r"לשעבר|אם |טרם|עדיין|סירב|דחה|דחתה|מתנגד|קורא|קוראים|חייב|רשימת|השמות|יורש אפשרי", re.I)

_NAMED = re.compile(
    r"\b(?:names?|named|nominates?|nominated|picks?|picked|chooses?|chose|chosen|selects?|selected|taps?|tapped|"
    r"appoints?|appointed|approves?|approved)\b"
    r"|מונה ל|מונתה ל|ימונה ל|תמונה ל|נבחר ל|נבחרה ל|ייבחר ל|בחר ב|בחרו ב|הנגיד הבא:|הנגידה הבאה:|"
    r"(?:יהיה|תהיה) (?:ה)?נגיד|אישרה? את (?:ה)?מינוי|הנגיד המיועד|הנגידה המיועדת", re.I)

_STARTED = re.compile(
    r"\b(?:takes office|took office|sworn in|takes over as|took over as|begins? (?:his |her |their )?term|"
    r"starts? (?:his |her |their )?term|assumes? office|new governor(?:'s)? first)\b"
    r"|נכנס לתפקיד|נכנסה לתפקיד|הושבע|הושבעה|השבעת הנגיד|הנגיד החדש|הנגידה החדשה", re.I)

_OUT = re.compile(
    r"\b(?:withdraws?|withdrew|withdrawn|pulls out|pulled out|drops out|dropped out|bows out|bowed out|steps aside|"
    r"turns down|turned down|declines? (?:the )?(?:post|job|role|nomination))\b"
    r"|הסיר(?:ה)? את מועמדות|מסיר(?:ה)? את מועמדות|משך את מועמדות|ויתר(?:ה)? על (?:ה)?(?:מינוי|תפקיד)|לא (?:ימונה|תמונה) לנגיד", re.I)

# The departure itself is not news of a successor: "Yaron, appointed in 2018, resigns".
_LEAVING = re.compile(
    r"\byaron\b[^.;]*\b(?:resigns?|resigned|quits?|steps? down|stepping down|to step down|leaves|leaving|announces?|warns?|says)\b"
    r"|\bappointed (?:by netanyahu|in 20\d\d)\b|ירון[^.;]*(?:התפטר|מתפטר|פורש|עוזב|הודיע|הזהיר)", re.I)


def stage_of(title):
    """'named', 'withdrew', 'in_office' or None for one headline (without its outlet)."""
    t = str(title or '').replace('\u2019', "'").replace('\u05f4', '"').replace('\u05be', '-')
    if not _POST.search(t):
        return None
    if _OUT.search(t):
        return 'withdrew' if not re.search(r'\?|\byaron\b|ירון', t, re.I) else None
    if _MAYBE.search(t) or _LEAVING.search(t):
        return None
    if _STARTED.search(t):
        return 'in_office'
    return 'named' if _NAMED.search(t) else None


def _when(a):
    raw = str(a.get('published') or '')
    for read in (lambda: parsedate_to_datetime(raw), lambda: datetime.fromisoformat(raw.replace('Z', '+00:00'))):
        try:
            d = read()
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except Exception:
            continue
    return None


def _day(iso):
    return datetime.fromisoformat(iso).date()


def _fmt(d):
    return '%s %d, %d' % (d.strftime('%b'), d.day, d.year)


def read_stage(articles, prior, now, announced):
    """The stage after this scan: {'stage', 'since', 'outlets', 'headline', 'outlet', 'url', 'date'}.
    A stage stays when the headlines fade. It changes only when two outlets report the next step."""
    prior = prior if isinstance(prior, dict) and prior.get('stage') else {'stage': 'leaving'}
    found = {}
    for a in articles or []:
        if not isinstance(a, dict):
            continue
        a = dict(a, title=english_outlet(a.get('title')))
        when = _when(a)
        if not when or when.date() < announced or when > now + timedelta(hours=14):
            continue
        stage, outlet = stage_of(_ER.headline_of(a)), _ER.outlet_of(a)
        # A search's own label is not an outlet.
        if stage and outlet and not outlet.startswith('google news') and outlet != 'unknown':
            found.setdefault(stage, {}).setdefault(outlet, (when, a))
    here = prior['stage']
    allowed = {'leaving': ('in_office', 'named'), 'withdrew': ('in_office', 'named'),
               'named': ('in_office', 'withdrew'), 'in_office': ()}.get(here, ())
    for stage in allowed:
        rows = found.get(stage) or {}
        # After a choice has fallen through, last week's reports of it do not name it again.
        if prior.get('since'):
            since = datetime.fromisoformat(prior['since'])
            rows = {o: r for o, r in rows.items() if r[0] > since}
        if len(rows) >= OUTLETS_NEEDED:
            # The newest report, and an English one when there is one: readers of the page read English.
            when, a = max(rows.values(), key=lambda r: (_ER.headline_of(r[1]).isascii(), r[0]))
            tail = str(a['title']).rsplit(' - ', 1)
            return {'stage': stage, 'since': now.isoformat(), 'outlets': len(rows),
                    'headline': _ER.headline_of(a)[:200], 'outlet': tail[1].strip() if len(tail) == 2 else '',
                    'url': str(a.get('url') or ''), 'date': when.date().isoformat()}
    return prior


def build(country, articles, prior=None, now=None):
    """(what the page prints, the stage to store). The first is None when there is nothing to show."""
    e = EXITS.get(country)
    if not e:
        return None, prior
    now = now or datetime.now(timezone.utc)
    today, leaves = now.date(), _day(e['leaves_by'])
    if prior and prior.get('announced') != e['announced']:
        prior = None                                    # an earlier exit's record
    st = dict(read_stage(articles, prior, now, _day(e['announced'])), announced=e['announced'])
    stage, left = st['stage'], (leaves - today).days
    if stage == 'in_office' and now - datetime.fromisoformat(st['since']) > timedelta(days=SHOW_AFTER_START_DAYS):
        return None, st

    title = e['title']
    acting = ("By law, the deputy governor runs the bank when the governor's post is empty. %s was the deputy on %s."
              % (e['deputy'], _fmt(_day(e['reviewed']))))
    if stage == 'in_office':
        title = '%s: a new governor has started' % e['bank']
        topline = "Israel's central bank has a new governor, %d news outlets report." % st['outlets']
    elif stage == 'named':
        title = '%s: a new governor is chosen' % e['bank']
        topline = "A new head for Israel's central bank has been chosen, %d news outlets report." % st['outlets']
    elif left < 0:
        title = '%s: no new governor reported' % e['bank']
        topline = ("%s, the date that %s gave for leaving, has passed. Asifah has not seen two outlets report a "
                   "new governor." % (_fmt(leaves), e['governor']))
    elif stage == 'withdrew':
        title = '%s: the search starts again' % e['bank']
        topline = "The reported choice for Israel's central bank has pulled out. The post is open again."
    else:
        topline = ("The head of Israel's central bank is leaving almost two years early. The news does not report a "
                   "chosen successor yet.")

    if left > 1:
        stays = '%s can stay until %s (%d days left), to give the government time to choose.' % (e['governor'].split()[-1], _fmt(leaves), left)
    elif left >= 0:
        stays = '%s can stay until %s.' % (e['governor'].split()[-1], _fmt(leaves))
    else:
        stays = '%s offered to stay until %s.' % (e['governor'].split()[-1], _fmt(leaves))
    facts = '%s told %s on %s. %s The term was due to end in %s.' % (
        e['governor'], e['told'], _fmt(_day(e['announced'])), stays, e['term_ended'])

    chosen = stage in ('named', 'in_office')
    watch = list(e['watch_chosen'][1:] if stage == 'in_office' else e['watch_chosen'] if chosen else e['watch_open'])
    if stage != 'in_office':
        watch.append('A gap. ' + acting)
    age = (today - _day(e['reviewed'])).days
    return {
        'country': country, 'bank': e['bank'], 'stage': stage, 'title': title, 'topline': topline, 'facts': facts,
        'why': e['why'], 'reported': e['reported'], 'watch': watch,
        'latest': ({'headline': st['headline'], 'outlet': st['outlet'], 'url': st['url'], 'date': _fmt(_day(st['date']))}
                   if st.get('headline') else None),
        'days_left': left, 'leaves_by': e['leaves_by'], 'sources': e['sources'],
        'reviewed': e['reviewed'], 'review_due': age > REVIEW_EVERY_DAYS and stage != 'in_office',
        'note': "Information only. This does not change Israel's level.",
    }, st
