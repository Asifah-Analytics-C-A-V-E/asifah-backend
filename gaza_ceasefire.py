"""
gaza_ceasefire.py -- Asifah Analytics, Middle East backend
v1.0.0 -- 28 December 2026

DOES THE GAZA CEASEFIRE HOLD? THE ISRAEL PAGE'S OWN SOURCE.

Before, the page said "Gaza ceasefire active" when any hostage-deal headline, of any age, had
the word "ceasefire" or "deal". A quiet week would have turned it into "Active war operations".
Now the page prints a record (RECORD), typed in from published reports with sources and a review
date. News can change it, silence can't:

  over       three different known outlets report, in dated headlines of the last 7 days, that the Gaza
             ceasefire ended, or that Israel started its war in Gaza again
  in force   after 'over', three different known outlets report that a new Gaza ceasefire took effect

A strike, a violation, a threat, a deadline, a call or one side's claim changes nothing, and
neither does a ceasefire of another war. Google News puts this week's date on some old stories, and
"Israel resumes war in Gaza" was true in December 2023 and in March 2025. So one more outlet than
usual is needed, all three must be on the list in central_bank_lines.KNOWN, and their reports must
fall within three days. A real end is on every front page the same day. A change is stored until a person reviews the record.
It moves no level.
"""

import re
from datetime import date, datetime, timedelta, timezone

import evidence_rules as _ER
from central_bank_lines import known_outlet
from recency_gate import parse_published

__version__ = '1.0.0'

OUTLETS_NEEDED = 3
WITHIN_DAYS = 3
REVIEW_EVERY_DAYS = 14
KEY = 'israel:gaza_ceasefire'
SEARCH = 'https://news.google.com/rss/search?q=Gaza+ceasefire+when:7d&hl=en&gl=US&ceid=US:en'

RECORD = {
    'state': 'in_force',
    'reviewed': '2026-12-28',
    'text': ("The Gaza ceasefire of October 2025 is still in force, but people are still killed. Israel and Hamas "
             "each say that the other side breaks it."),
    'detail': ("Gaza's Health Ministry counts 1,850 Palestinians killed since the ceasefire began. Five Israeli soldiers "
               "were killed in the same time (AP, Dec 28). The next steps have stalled: Hamas has not given up its "
               "weapons, and Israeli troops have not left. On Dec 20, Defense Minister Avigdor Liberman gave 90 days for "
               "disarmament before Israel acts."),
    'sources': [
        ('AP (CP24), Dec 28', 'https://www.cp24.com/news/world/2026/12/28/palestinian-death-toll-from-the-israel-hamas-war-has-reached-75000-gazas-health-ministry-says/'),
        ("FDD's Long War Journal", 'https://www.longwarjournal.org/archives/2026/12/new-israeli-pm-moves-to-empower-gaza-board-of-peace-idf-reports-33-ceasefire-violations-nov-25-to-dec-22.php'),
        ('DW (Dhaka Tribune), Dec 24', 'https://www.dhakatribune.com/world/middle-east/428491/gaza%E2%80%99s-board-of-peace-ceasefire-process-stalls'),
    ],
}

# Talk, claims, plans, the past, and other wars. A headline with one of these changes nothing.
_TALK = re.compile(
    r"\?|n't\b|\b(?:could|may|might|would|should|can|if|unless|until|before|not|never|no|without|yet|near(?:s|ing|ly)?|close to|"
    r"wants?|seeks?|tries|plans?|planning|prepar\w+|ready|poised|set to|about to|vows?|threat\w*|warns?|warning|calls?|urges?|demands?|"
    r"fears?|risks?|brink|verge|edge|at stake|shaky|teeters?|strain\w*|deadline|days to|considers?|weighs?|mulls?|"
    r"den(?:y|ies|ied)|rejects?|says?|said|claims?|claimed|accus\w+|according|alleges?|tells?|opinion|analysis|explainer|why|how|what|"
    r"timeline|anniversary|years? (?:ago|after|since|of)|a year|month after|last year|first phase|phase|stage|deal talks|talks|"
    r"lebanon|lebanese|hezbollah|hizballah|iran\w*|syria\w*|yemen|houthis?|ukrain\w*|russia\w*|sudan\w*|west bank|19\d\d|20[01]\d|202[0-5])\b", re.I)
_TRUCE = r"(?:ceasefire|cease-fire|truce)"
# "Ends in deadlock" and "ends its first year" are not the end of it. "Ends in renewed fighting" is.
_NOT_END = (r"\b(?!\s+(?:in|with|on)\b(?!\s+(?:(?!(?:over|about|on|of|for)\b)[\w-]+\s+){0,2}?(?:war|fighting|collapse|offensive)\b(?!\s+(?:crimes?|of words))))"
            r"(?!\s+(?:(?:its|a|an|another|the)\s+)?(?:first|second|third|week|month|year|day)\b)")
# After "ends the Gaza ceasefire" only these may follow. "Gaza ceasefire monitoring mission" is a mission.
_WHOLE = (r"(?:\s+(?:deal|agreement))?(?=\s*$|\s*[,;:.]|\s+(?:after|as|amid|and|over|following|with|by|in|on|to|"
          r"launches|launching|sends|sending|today|unilaterally|early)\b)")
_OVER = [re.compile(x, re.I) for x in (
    r"\bgaza\b[^.;:]{0,30}?\b" + _TRUCE + r"(?:\s+(?:deal|agreement))?\s+(?:is\s+|has\s+|officially\s+|formally\s+)*(?:over|ends|ended|collapses|collapsed|breaks down|broke down|falls apart|fell apart|terminated)" + _NOT_END,
    r"\b" + _TRUCE + r"\s+(?:in|for)\s+gaza\s+(?:is\s+|has\s+|officially\s+|formally\s+)*(?:over|ends|ended|collapses|collapsed|breaks down|broke down|falls apart|fell apart)" + _NOT_END,
    r"\b(?:israel|idf|eisenkot|hamas)\b[^.;:]{0,25}?\b(?:ends|ended|scraps|scrapped|abandons|abandoned|terminates|quits|withdraws from|pulls out of)\s+(?:the\s+)?(?:gaza\s+" + _TRUCE + r"|" + _TRUCE + r"\s+(?:in|with)\s+(?:gaza|hamas))" + _WHOLE,
    r"\b(?:israel|idf|israeli (?:army|military|forces))\b[^.;:]{0,25}?\b(?:resumes|resumed|restarts|restarted|relaunches|relaunched|renews|returns to|returned to|goes back to|went back to)\s+(?:the\s+|its\s+|full-scale\s+|full\s+|all-out\s+|open\s+|ground\s+)*(?:war|fighting|offensive|invasion|ground operation)\s+(?:in|on|against)\s+(?:gaza|hamas)\b(?!\s+(?:museum|memorial|coverage|debate|exhibit\w*|inquiry|probe|crimes?))",
)]
_AGAIN = [re.compile(x, re.I) for x in (
    r"\bgaza\b[^.;:]{0,20}?\b" + _TRUCE + r"(?:\s+(?:deal|agreement))?\s+(?:takes effect|took effect|begins|began|comes into (?:effect|force)|goes into effect|starts|is restored)\b",
    r"\b(?:new|renewed)\s+" + _TRUCE + r"\s+(?:in|for)\s+gaza\s+(?:takes effect|took effect|begins|began|comes into (?:effect|force)|goes into effect|starts)\b",
    r"\b" + _TRUCE + r"\s+(?:takes effect|took effect|begins|began|comes into (?:effect|force)|goes into effect)\s+in\s+gaza\b",
)]


def reads_as(title):
    """'over', 'in_force' or None: what this headline reports as done."""
    t = ' '.join(str(title or '').replace('\u2019', "'").split())
    if not t or _TALK.search(t):
        return None
    if any(rx.search(t) for rx in _OVER):
        return 'over'
    return 'in_force' if any(rx.search(t) for rx in _AGAIN) else None


def _fmt(d):
    return '%s %d, %d' % (d.strftime('%b'), d.day, d.year)


def read(articles, prior=None, now=None):
    """The change to store, or None while the record stands."""
    now = now or datetime.now(timezone.utc)
    reviewed = date.fromisoformat(RECORD['reviewed'])
    try:
        if not prior or date.fromisoformat(prior['date']) <= reviewed or prior['state'] not in ('over', 'in_force'):
            prior = None
    except Exception:
        prior = None
    state = prior['state'] if prior else RECORD['state']
    after = date.fromisoformat(prior['date']) if prior else reviewed
    found = {}
    for a in articles or []:
        when, outlet = parse_published(str(a.get('published') or ''), now), _ER.outlet_of(a)
        if not when or not (now - timedelta(days=7) <= when <= now + timedelta(hours=14)) or when.date() <= reviewed or when.date() < after:
            continue
        if outlet == 'unknown' or outlet.startswith(('google news', 'telegram')) or not re.match(r'https://[^"\'<>\s]+$', str(a.get('url') or '')):
            continue
        if re.match(r'https://(?:t\.me|bsky\.app|(?:www\.)?reddit\.com|x\.com)/', a['url']):
            continue
        if ' - ' not in str(a.get('title')) or not known_outlet(str(a['title']).rsplit(' - ', 1)[1]):
            continue
        said = reads_as(_ER.headline_of(a))
        if said and said != state:
            if outlet not in found or when > found[outlet][0]:
                found[outlet] = (when, a, said)
    newest = max((r[0] for r in found.values()), default=now)
    found = {k: r for k, r in found.items() if newest - r[0] <= timedelta(days=WITHIN_DAYS)}
    if len(found) < OUTLETS_NEEDED:
        return prior
    when, a, said = min(found.values(), key=lambda r: r[0])
    title = str(a['title'])
    return {'state': said, 'date': when.date().isoformat(), 'headline': _ER.headline_of(a)[:200], 'url': a['url'],
            'outlet': title.rsplit(' - ', 1)[1].strip() if ' - ' in title else str(a.get('source') or ''), 'outlets': len(found)}


def card(change=None, now=None):
    """What the page prints. 'active' is the old yes-or-no field."""
    today = (now or datetime.now(timezone.utc)).date()
    reviewed = date.fromisoformat(RECORD['reviewed'])
    state = change['state'] if change else RECORD['state']
    text, detail = RECORD['text'], RECORD['detail']
    if change:
        text = ('%d news outlets report that the Gaza ceasefire is over.' if state == 'over'
                else '%d news outlets report that a new Gaza ceasefire took effect.') % change['outlets']
        detail = ''
    return {'state': state, 'active': state == 'in_force', 'text': text, 'detail': detail,
            'report': dict(change, date=_fmt(date.fromisoformat(change['date']))) if change else None,
            'sources': [] if change else [{'name': n, 'url': u} for n, u in RECORD['sources']],
            'reviewed': _fmt(reviewed), 'review_due': bool(change) or (today - reviewed).days > REVIEW_EVERY_DAYS,
            'version': __version__}
