"""
central_bank_lines.py -- Asifah Analytics, SHARED MODULE (the same file on the Middle East
and Americas backends)
v1.0.0 -- 28 December 2026
v1.1.0 -- 28 December 2026 (old stories with a new date stay out)

THE CENTRAL BANK LINE ON A GOVERNANCE CARD.
Who runs the bank, what presses on that person now, why it matters at home, in the region
and in the world, and what to watch. It is information only: it sets no level and no score.

  libya          a disputed change at the top
  lebanon        a standing line on the governor
  united_states  a standing line on the chair of the Federal Reserve

(Israel's early exit has its own reader, central_bank.py on the Middle East backend.)

WHAT IS TYPED IN AND WHAT IS LIVE
  Typed in (LINES): the text, with dates and sources. 'reviewed' is the day a person last
  checked it. After REVIEW_EVERY_DAYS, or after a date in 'dates' has passed, the page says
  that a review is due.
  Live: the newest headlines on the bank from different outlets, with date and link; the days
  left in a term; the next decision date; and the CHANGES below.

CHANGES
  A change is an event that would make the typed text old: the head of the bank leaves, or the
  Fed deals with Libya's bank again. It shows only when two different outlets report it as
  done. Then it leads the line, and the page says that the text below is older. It stays until
  a person reviews the text ('reviewed' moves past it). Talk of a change ("could", "calls
  for", "tries to", "denies") moves nothing.

OLD STORIES WITH A NEW DATE
  Google News puts this week's date on some stories that are years old. On the first live read,
  "Libya central bank 'suspends all operations' after official abducted" (August 2024) and "Lebanon's
  foreign reserves reach 'red line'" (August 2021) came back as news of December 2026. The date can't
  show this. So a headline is shown, or counts for a change, only when it comes from an outlet in KNOWN
  and names no past event of that bank ('past' in LINES). It is checked again when the page is built.

  GET /api/central-bank/<country>   answers at once from the saved copy. When the copy is older
  than REFRESH_SECONDS, one background read of Google News follows.
"""

import json
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import evidence_rules as _ER

__version__ = '1.1.0'

OUTLETS_NEEDED = 2
REVIEW_EVERY_DAYS = 14
NEWS_DAYS = 7
NEWS_SHOWN = 3
REFRESH_SECONDS = 4 * 3600
KEY = 'central_bank_line:%s'

_GN_EN = 'https://news.google.com/rss/search?q=%s+when:7d&hl=en&gl=US&ceid=US:en'
_GN_AR = 'https://news.google.com/rss/search?q=%s+when:7d&hl=ar&gl=LB&ceid=LB:ar'

# ── Reading a change from a headline ────────────────────────────────────
# Talk, plans, refusals, questions and the past. A headline with one of these moves nothing.
_TALK = re.compile(
    r"\?|n't\b|\b(?:could|may|might|would|should|can|likely|unlikely|expected|reportedly|rumou?r\w*|if|whether|unless|"
    r"until|before|not|never|no|nor|without|yet|still|wants?|wanted|seeks?|seeking|sought|bid|try|tries|trying|tried|"
    r"attempts?|attempted|efforts?|plans?|planning|vows?|threat\w*|warns?|calls?|urges?|demands?|asks?|pressures?|"
    r"considers?|considering|weighs?|weighing|mulls?|eyes|hints?|hopes?|poised|set to|about to|ready to|den(?:y|ies|ied)|rejects?|"
    r"rejected|refuses?|refused|blocks?|blocked|halts?|court|judge|ruling|lawsuit|sues?|rules|former|ex|late|predecessor|"
    r"protesters?|fears?|risks?|bets?|odds|why|how|what|when|who|anniversary|opinion|analysis|explainer|report due|"
    r"recommends?|recommendation|hearing|proposes?|proposal|discuss\w*|talks|years? (?:ago|after|since)|19\d\d|200\d|201\d|202[0-5])\b"
    r"|(?<![\u0621-\u064a])(?:\u0644\u0627|\u0644\u0645|\u0644\u0646|\u0647\u0644|\u0642\u062f|\u0633\u0627\u0628\u0642|\u0627\u0644\u0633\u0627\u0628\u0642|\u0627\u0644\u0623\u0633\u0628\u0642|\u064a\u0646\u0641\u064a|\u0646\u0641\u0649|\u064a\u0637\u0627\u0644\u0628|\u062a\u0637\u0627\u0644\u0628|\u0645\u0637\u0627\u0644\u0628|\u0645\u0637\u0627\u0644\u0628\u0629|\u062f\u0639\u0648\u0627\u062a|\u0627\u062d\u062a\u0645\u0627\u0644|\u0631\u0641\u0636|\u064a\u0631\u0641\u0636|\u0634\u0627\u0626\u0639\u0627\u062a|\u0645\u0633\u062a\u0634\u0627\u0631|\u0646\u0627\u0626\u0628|\u0646\u0641\u064a|\u062a\u0646\u0641\u064a|\u064a\u0646\u0641\u0648\u0646|\u0645\u0631\u0641\u0648\u0636\u0629|\u0645\u0631\u0641\u0648\u0636|\u0631\u0641\u0636\u062a|\u062a\u0631\u0641\u0636|\u0634\u0627\u0626\u0639\u0629|\u0625\u0634\u0627\u0639\u0629|\u0625\u0634\u0627\u0639\u0627\u062a|\u063a\u064a\u0631|\u0645\u062d\u062a\u0645\u0644\u0629|\u0645\u062d\u062a\u0645\u0644|\u0642\u064a\u062f|\u0637\u0627\u0648\u0644\u0629|\u0645\u0637\u0631\u0648\u062d\u0629|\u0645\u0637\u0644\u0628|\u0630\u0643\u0631\u0649|\u062f\u0639\u0648\u0629|\u064a\u062f\u0639\u0648|\u062a\u062f\u0639\u0648)(?![\u0621-\u064a])", re.I)

_GAP = r"(?:\s+(?!(?:says|said|as|after|and|while|over|who|that|but|on|in|at|for|to|of|with|about|sees|tells|hails|praises|meets)\b)[\w'.\u00c0-\u024f-]+){0,3}?"
# Said of the person: "resigns", "was fired", "ousted by", "removed from office". Not "Warsh
# dismissed concerns" or "suspends a bank": there the person is the one who acts.
_LEAVES = (r"(?:(?:(?:has|formally|abruptly|suddenly)\s+)*(?:resigns|resigned|quits|quit|steps down|stepped down|to step down|"
           r"leaves office|left office|dies|died)\b|"
           r"(?:(?:is|was|has been|gets|got|formally|abruptly|suddenly)\s+)*"
           r"(?:ousted|fired|dismissed|sacked|removed|replaced|suspended|arrested|detained)\b"
           r"(?=\s*$|\s*[,;:]|\s+(?:by|from|as|after|amid|following|over|in)\b))")
_REMOVES = r"\b(?:fires|fired|ousts|ousted|dismisses|dismissed|sacks|sacked|removes|removed|suspends|suspended|replaces|replaced|arrests|arrested|detains|detained)\b"


def _left(name, job):
    """Headlines that say that this person, or the holder of this post, has left."""
    who = r"(?:%s|%s)" % (name, job)
    both = r"(?:%s\s+%s|%s)" % (job, name, who)
    # After "fires X" the name must be the end of the thing that was fired: not "X's aide", "X critic".
    end = r"(?=\s*$|\s*[,;:.]|\s+(?:as|from|after|amid|following|over|in|on|at|by|for|and|with|to)\b)"
    return [re.compile(x, re.I) for x in (
        r"\b" + who + r"(?!'s\b|\s*-)(?:,[^,]{0,60},)?" + _GAP + r"\s+" + _LEAVES,
        _REMOVES + r"(?:\s+(?!(?:by|from|over|as|after|in|on|at|for|and|who|to|critics?|aides?|advis\w+|allies|ally|deputy|officials?|staff\w*)\b)[\w'.\u00c0-\u024f-]+){0,4}?\s+" + both + end,
        r"\baccepts?\s+(?:the\s+)?resignation of(?:\s+[\w'-]+){0,3}?\s+" + who + r"\b",
        r"\baccepts?\s+(?:[\w-]+\s+){0,2}?" + who + r"(?:'s)?\s+resignation\b",
        r"\b" + who + r"(?:'s)?\s+resignation\s+(?:is\s+|was\s+)?accepted\b",
    )]


def _left_ar(job, names):
    """The same in Arabic: only verbs that say it is done."""
    who = r"(?:%s|%s)" % (job, names)
    pre = r"(?<![\u0621-\u064a])\u0648?"
    gap = r"(?:\s+[^\s.,:\u061b\u061f]+){0,3}?\s+"
    # The noun forms, "resignation of" and "dismissal of", count only at the start of a headline or
    # after an "urgent" tag. After a demand, a call or a refusal the noun is not at the start.
    start = r"^[^\w]*(?:\u0639\u0627\u062c\u0644[^\w]*)?"
    return [re.compile(x) for x in (
        start + r"(?:[\u0627\u0625]\u0633\u062a\u0642\u0627\u0644\u0629|[\u0627\u0625]\u0642\u0627\u0644\u0629)\s+" + who + r"(?![\u0621-\u064a])",
        pre + r"(?:\u0627\u0633\u062a\u0642\u0627\u0644|\u0623\u0642\u064a\u0644|\u0623\u064f\u0642\u064a\u0644)\s+" + who,                       # resigned / was dismissed
        who + r"(?:\s+[^\s.,:\u061b\u061f]+){0,2}?\s+(?:\u064a\u0633\u062a\u0642\u064a\u0644|\u064a\u0642\u062f\u0645 \u0627\u0633\u062a\u0642\u0627\u0644\u062a\u0647|\u0642\u062f\u0645 \u0627\u0633\u062a\u0642\u0627\u0644\u062a\u0647|\u0627\u0633\u062a\u0642\u0627\u0644)(?![\u0621-\u064a])",
        pre + r"(?:\u0623\u0642\u0627\u0644|\u0623\u0642\u0627\u0644\u062a|\u064a\u0642\u064a\u0644|\u062a\u0642\u064a\u0644|\u0623\u0639\u0641\u0649|\u0623\u0639\u0641\u062a)" + gap + who,      # dismissed
        pre + r"(?:\u0642\u0628\u0644|\u0642\u0628\u0644\u062a|\u064a\u0642\u0628\u0644|\u062a\u0642\u0628\u0644)\s+\u0627\u0633\u062a\u0642\u0627\u0644\u0629\s+" + who,                      # accepted the resignation of
    )]


_JOB_LY = r"(?:libya(?:'s|n)?\s+central bank\s+(?:governor|chief|head)|central bank of libya\s+(?:governor|chief|head)|(?:governor|head|chief) of (?:the )?(?:central bank of libya|libya's central bank)|cbl\s+governor)"
_JOB_LB = r"(?:leban(?:on's|ese|on)\s+central bank\s+(?:governor|chief|head)|(?:banque du liban|bdl)\s+(?:governor|chief|head)|(?:governor|head|chief) of (?:the )?(?:banque du liban|bdl|lebanon's central bank|central bank of lebanon))"
_JOB_US = r"(?:(?:fed(?:eral reserve)?)\s+chair(?:man|woman)?)"
_AR_LY = r"(?:\u0645\u062d\u0627\u0641\u0638\s+(?:\u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627|\u0627\u0644\u0645\u0635\u0631\u0641 \u0627\u0644\u0645\u0631\u0643\u0632\u064a|\u0627\u0644\u0645\u0631\u0643\u0632\u064a \u0627\u0644\u0644\u064a\u0628\u064a))"
_AR_LB = r"(?:\u062d\u0627\u0643\u0645\s+(?:\u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646|\u0627\u0644\u0645\u0635\u0631\u0641 \u0627\u0644\u0645\u0631\u0643\u0632\u064a|\u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646 \u0627\u0644\u0645\u0631\u0643\u0632\u064a))"

# The US deals with Libya's bank again. "Ends" and "lifts" count only when the thing that ends is
# the suspension; "resumes" and "restores" only when the thing that returns is the dealings.
# "Fed ends dollar dealings" and "Fed resumes suspension" are the opposite news.
_US = r"(?=.*\blibya)(?:.*\b)?(?:fed|federal reserve|us|u\.s\.|treasury|washington)\b[^.;:]{0,40}?\b"
_STOP = r"(?:suspensions?|freeze|ban|embargo|restrictions?|curbs?|hold)"
_DEAL = r"(?:dealings?|transfers?|transactions?|access|accounts?|shipments?|payments?|clearing|services)"
_WORDS = r"(?:\s+(?!(?:and|as|after|over|while|amid|then|but|%s)\b)[\w'$-]+){0,%d}?\s+"
_FED_BACK = [re.compile(x, re.I) for x in (
    _US + r"(?:ends|ended|lifts|lifted|removes|removed|drops|dropped|cancels|cancelled|reverses|reversed|eases|eased)" + _WORDS % (_STOP + r"|dealings?|transfers?|transactions?", 6) + _STOP + r"\b",
    _US + r"(?:resumes|resumed|restores|restored|reinstates|reinstated|unfreezes|unfroze|reopens|reopened)" + _WORDS % (_STOP, 7) + _DEAL + r"\b(?!\s+(?:%s))" % _STOP,
    r"\blibya\w*\b[^.;:]{0,60}?\b(?:regains|regained)" + _WORDS % (_STOP, 4) + r"(?:access|dealings?|transfers?|dollars?)\b(?!\s+(?:%s))" % _STOP,
)]

# Outlets that we know. Small sites and re-dated archives are where the old stories came from.
KNOWN = re.compile(
    r"(?:the\s+)?(?:reuters|ap|ap news|associated press|afp|france 24|bbc|bloomberg|bloomberg\w*|cnbc|cnn|abc news|cbs news|nbc news|npr|pbs|"
    r"new york times|nyt|washington post|wall street journal|wsj|financial times|ft|economist|guardian|politico|axios|marketwatch|barron's|fortune|"
    r"fox business|yahoo finance|usa today|time|semafor|dw|deutsche welle|euronews|le monde|al jazeera|aljazeera|al arabiya|al-monitor|national|arab news|"
    r"asharq al-awsat|new arab|arab weekly|middle east eye|times of israel|jerusalem post|haaretz|l'orient today|l'orient-le jour|naharnet|nna|"
    r"national news agency|lbci?|lbcgroup|mtv lebanon|an-nahar|annahar|al-modon|this is beirut|daily star|"
    r"libya herald|libya observer|libya update|libya review|libyan express|al-?wasat|alwasat|libya al-ahrar|agenzia nova|nova\.news|"
    r"imf|international monetary fund|world bank|federal reserve|federal reserve board|eurasia review|enterpriseam|timeslive|"
    r"\u0631\u0648\u064a\u062a\u0631\u0632|\u0627\u0644\u062c\u0632\u064a\u0631\u0629|\u0627\u0644\u0639\u0631\u0628\u064a\u0629|\u0627\u0644\u0634\u0631\u0642 \u0627\u0644\u0623\u0648\u0633\u0637|\u0627\u0644\u0634\u0631\u0642|\u0627\u0644\u0645\u062f\u0646|\u0627\u0644\u0646\u0647\u0627\u0631|\u0627\u0644\u0639\u0631\u0628\u064a \u0627\u0644\u062c\u062f\u064a\u062f|\u0646\u062f\u0627\u0621 \u0627\u0644\u0648\u0637\u0646|\u0627\u0644\u0648\u0643\u0627\u0644\u0629 \u0627\u0644\u0648\u0637\u0646\u064a\u0629|\u0628\u0648\u0627\u0628\u0629 \u0627\u0644\u0648\u0633\u0637|\u0628\u064a \u0628\u064a \u0633\u064a|\u0633\u0643\u0627\u064a \u0646\u064a\u0648\u0632 \u0639\u0631\u0628\u064a\u0629|\u0644\u064a\u0628\u064a\u0627 \u0627\u0644\u0623\u062d\u0631\u0627\u0631)"
    r"(?:\.(?:com|net|org|ly|gov|co\.uk))?(?:\s+(?:news|english|finance|singapore|uk|us|nigeria|\u0646\u062a|middle east|business|newshour|world service|online|newspaper))*\s*$", re.I)


def known_outlet(name):
    """This name is one of the outlets in KNOWN."""
    return bool(KNOWN.match(' '.join(str(name or '').replace('\u2019', "'").split())))


LINES = {
    'libya': {
        'bank': 'Central Bank of Libya', 'reviewed': '2026-12-28',
        'title': 'Central Bank of Libya: a disputed new governor',
        'topline': ("The US Federal Reserve stopped its dollar dealings with Libya's central bank this autumn, after a "
                    "disputed change of governor. Libya now finds it harder to pay for imports."),
        'facts': ("Fawzi Abu Khazam replaced Naji Issa. The eastern parliament made the appointment on Nov 2, 2026. The "
                  "High Council of State in Tripoli backed it on Dec 2, but some of its members call that vote void. "
                  "The IMF now lists Abu Khazam as governor."),
        'why': [
            ('At home', "The bank collects Libya's oil income. It also supplies the dollars that pay for food, medicine and "
                        "other imports. Between October and mid-December, the dinar fell from about 9 to almost 12 per "
                        "dollar on the street market."),
            ('In the region', "The bank serves both the west and the east of a divided country. A fight over it can become a "
                              "fight between them. A poorer Libya could also push more people to cross the Mediterranean."),
            ('In the world', "In 2024, a fight over this bank cut Libya's oil output by almost half. A new shutdown would "
                             "take oil from the world market."),
        ],
        'reported': [
            "The Fed stopped the dealings within days of parliament accepting Issa's resignation. A US official linked "
            "the step to how the new governor was chosen. The Fed is reported to hold about two-thirds of the reserves "
            "that Libya can use (Reuters, Dec 18).",
            "Issa offered to resign in August, and both chambers said no. On Oct 22 the eastern parliament accepted that "
            "offer. Issa rejected this and said that there was no new resignation (Libya Observer).",
            "That day, people forced their way into the bank's Tripoli offices. The bank condemned it (Reuters).",
            "The IMF held its yearly talks with Abu Khazam in Cairo from Dec 14 to 18 (Libya Herald).",
        ],
        'watch': [
            "The Fed. Does it deal with the bank again?",
            "The dinar on the street market. A further fall raises prices.",
            "Oil fields and ports. A shutdown would show that the fight over money has spread.",
            "The two chambers. Do both still accept the same governor?",
        ],
        'dates': [],
        'sources': [
            ('Reuters (TimesLIVE), Dec 19', 'https://www.timeslive.co.za/news/2026-12-19-libya-faces-an-import-financing-squeeze-after-us-suspends-central-bank-transfers/'),
            ('Libya Herald', 'https://libyaherald.com/2026/12/imf-acknowledges-abu-khazam-as-central-bank-of-libya-governor'),
            ('Reuters (TimesLIVE), Oct 22', 'https://www.timeslive.co.za/news/africa/2026-10-22-libyas-eastern-parliament-approves-central-bank-governors-resignation/'),
            ('Libya Observer', 'https://libyaobserver.ly/news/cbl-leadership-dispute-deepens-after-parliament-accepts-governors-resignation'),
            ('Libya Herald, on the Tripoli vote', 'https://libyaherald.com/2026/12/hsc-announces-vote-of-confidence-in-cbl-governor-abu-khazam-validity-of-vote-questioned-by-some-members'),
            ('The Guardian Nigeria (2024 crisis)', 'https://guardian.ng/?p=2446027'),
        ],
        # The 2023-2024 crisis: the abducted official, Governor al-Kabir and the oil shutdown.
        'past': re.compile(r"abduct|kidnap|\bkabir\b|suspends all operations|resumes operations|shukri|reunif|\u0627\u0644\u0643\u0628\u064a\u0631|\u0627\u062e\u062a\u0637\u0627\u0641", re.I),
        'searches': [
            _GN_EN % '%22central+bank%22+Libya',
            _GN_AR % '%D9%85%D8%B5%D8%B1%D9%81+%D9%84%D9%8A%D8%A8%D9%8A%D8%A7+%D8%A7%D9%84%D9%85%D8%B1%D9%83%D8%B2%D9%8A',
        ],
        'about': re.compile(r"libya.{0,80}(?:central bank|\bcbl\b)|(?:central bank|\bcbl\b).{0,80}libya|abu ?khazz?am|\u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627|\u0627\u0644\u0645\u0635\u0631\u0641 \u0627\u0644\u0645\u0631\u0643\u0632\u064a.{0,40}\u0644\u064a\u0628", re.I),
        'changes': [
            {'id': 'head_left', 'say': "%d news outlets report that the governor of Libya's central bank has left the post.",
             'rx': _left(r"(?:fawzi\s+)?abu\s?khazz?am", _JOB_LY) + _left_ar(_AR_LY, r"(?:\u0641\u0648\u0632\u064a\s+)?(?:\u0623\u0628\u0648 \u062e\u0632\u0627\u0645|\u0628\u0648\u062e\u0632\u0627\u0645)")},
            {'id': 'fed_back', 'say': "%d news outlets report that the US has restored dollar dealings with Libya's central bank.",
             'only': re.compile(r"central bank|\bcbl\b|\bdollars?\b|\bfed\b|federal reserve", re.I), 'rx': _FED_BACK},
        ],
        'note': "Information only. This does not change Libya's level.",
    },
    'lebanon': {
        'bank': 'Banque du Liban', 'reviewed': '2026-12-28',
        'title': 'Banque du Liban: Governor Karim Souaid is under pressure from two sides',
        'topline': ("The US and the IMF want tighter control of money and a repair of the banks. Hizballah says that the "
                    "central bank works for Washington. On Dec 14, 2026, its supporters blocked the bank's doors."),
        'facts': ("The cabinet chose Karim Souaid on March 27, 2025, with 17 of 24 votes. Prime Minister Nawaf Salam had "
                  "reservations. The term is six years."),
        'why': [
            ('At home', "Savers have not had full access to their money since the financial crisis of 2019. The bank helps to "
                        "decide who carries that loss. It also keeps the pound stable."),
            ('In the region', "The bank is one of the state's main tools against Hizballah's money network. In July 2025 it "
                              "told banks not to deal with Al-Qard Al-Hassan, a lender linked to Hizballah. If the bank "
                              "backs down, or is forced to close, the state looks weaker."),
            ('In the world', "A deal with the IMF would open the way to billions of dollars in aid. Foreign banks also watch. "
                             "If sanctioned money enters Lebanon's banks, they could cut Lebanon off from the dollar system."),
        ],
        'reported': [
            "Hizballah supporters blocked the entrances for more than two hours on Dec 14. Then normal work resumed "
            "(Arab News).",
            "Hizballah MP Hassan Fadlallah said that the bank was a target because of its role in corruption and in "
            "holding back savers' money (The National).",
            "Souaid said that an attack on the bank harms all Lebanese, and that unrest could hurt the pound (Reuters, "
            "The National).",
            "On Nov 13, the IMF said that more work is needed on a plan for the banks. Parliament has not voted on the law "
            "that shares out the losses. The finance minister hopes to sign with the IMF by the end of March 2027, or later that year (AFP).",
        ],
        'watch': [
            "The loss-sharing law, also called the gap law. Does parliament vote on it?",
            "The IMF. Does Lebanon sign a deal in 2027?",
            "The street. A longer blockade could slow payments and weaken the pound.",
            "The rule on Al-Qard Al-Hassan. Does the bank keep it in force?",
        ],
        'dates': ['2027-03-31'],
        'sources': [
            ('Arab News, Dec 14', 'https://www.arabnews.pk/middle-east/hezbollah-supporters-block-beiruts-central-bank-and-turn-back-garbage-trucks-3009922'),
            ('Reuters (Al-Monitor), Dec 14', 'https://www.al-monitor.com/originals/2026/12/pro-hezbollah-protesters-block-roads-near-lebanons-central-bank-rallies-spread'),
            ('The National, Dec 14', 'https://www.thenationalnews.com/news/mena/2026/12/14/hezbollah-supporters-lay-siege-to-lebanons-central-bank-as-protests-expand/'),
            ('AFP (Arab News), Nov 13', 'https://www.arabnews.com/middle-east/imf-says-more-work-needed-on-lebanon-reforms-3011709'),
            ('Al-Modon (Arabic), Dec 15', 'https://www.almodon.com/economy/2026/12/15/%D8%AD%D8%B2%D8%A8-%D8%A7%D9%84%D9%84%D9%87-%D9%88%D9%85%D8%B5%D8%B1%D9%81-%D9%84%D8%A8%D9%86%D8%A7%D9%86-%D8%AA%D8%A7%D8%B1%D9%8A%D8%AE-%D8%B4%D8%A7%D8%A6%D9%83-%D9%88%D8%AA%D9%88%D8%AC%D8%B3-%D9%85%D8%AA%D8%A8%D8%A7%D8%AF%D9%84'),
            ('Asharq Al-Awsat, Oct 2025', 'https://english.aawsat.com/arab-world/5200529-hezbollah-slams-lebanons-justice-minister-central-bank-governor'),
            ('The National, March 2025', 'https://www.thenationalnews.com/news/mena/2025/03/27/karim-souaid-appointed-as-lebanons-central-bank-chief'),
        ],
        # The governors before Souaid, and the subsidy crisis of 2020-2021.
        'past': re.compile(r"salameh|salam\u00e9|mansouri|subsid|red line|\u0633\u0644\u0627\u0645\u0629|\u0645\u0646\u0635\u0648\u0631\u064a", re.I),
        'searches': [
            _GN_EN % 'Lebanon+%22central+bank%22+OR+Souaid',
            _GN_AR % '%D8%AD%D8%A7%D9%83%D9%85+%D9%85%D8%B5%D8%B1%D9%81+%D9%84%D8%A8%D9%86%D8%A7%D9%86',
        ],
        'about': re.compile(r"souaid|leban\w+.{0,80}central bank|central bank.{0,80}leban|banque du liban|\bbdl\b|\u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646|\u0643\u0631\u064a\u0645 \u0633\u0639\u064a\u062f", re.I),
        'changes': [
            {'id': 'head_left', 'say': "%d news outlets report that the governor of Lebanon's central bank has left the post.",
             'rx': _left(r"(?:karim\s+)?(?:a\.\s+)?souaid", _JOB_LB) + _left_ar(_AR_LB, r"\u0643\u0631\u064a\u0645 \u0633\u0639\u064a\u062f")},
            {'id': 'gap_law', 'say': "%d news outlets report that Lebanon's parliament has passed the loss-sharing law for the banks.",
             'rx': [re.compile(r"\b(?:parliament|lawmakers|mps)\b(?![^.;:]{0,20}\bcommittee)[^.;:]{0,30}?\b(?:passe?s?|passed|approves?|approved|adopts?|adopted|ratif(?:y|ies|ied))\b[^.;:]{0,50}?\b(?:gap law|financial gap|deposit(?:s|or)?s? (?:recovery )?law|loss-sharing law)", re.I)]},
        ],
        'note': "Information only. This does not change Lebanon's level.",
    },
    'united_states': {
        'bank': 'Federal Reserve', 'reviewed': '2026-12-28',
        'title': 'Federal Reserve: Chair Kevin Warsh is under pressure to cut interest rates',
        'topline': ("President Trump wants lower interest rates. The Fed has raised them twice since Kevin Warsh became "
                    "chair, to slow the rise in prices. The question is who decides: the Fed or the White House."),
        'facts': ("Warsh took office on May 22, 2026. The term as chair ends on May 21, 2030{left:2030-05-21}. On Dec 9, 2026, "
                  "the Fed voted 12-0 to raise its main rate to a range of 4% to 4.25%.{next}"),
        'why': [
            ('At home', "The Fed's rate moves the cost of home loans, car loans and company debt. High rates slow price "
                        "rises, but they also slow growth and hiring."),
            ('In the region', "Many countries in the Americas borrow in dollars. Ecuador, El Salvador and Panama use the "
                              "dollar as their money. When US rates rise, their loans cost more too."),
            ('In the world', "The dollar is the main currency for world trade and savings. That rests partly on trust that "
                             "the Fed acts on economic facts. If investors lose that trust, US debt could cost more, and "
                             "the dollar could weaken."),
        ],
        'reported': [
            "Trump said, \"I'm just disappointed so far,\" about Warsh (Reuters, Dec 17).",
            "Warsh said on Dec 9: \"Independent does not mean isolated.\" Warsh also spoke of a very good relationship "
            "with the President (press conference).",
            "The White House held a hearing on Dec 14 on whether to remove another Fed governor, Lisa Cook. It alleges "
            "false statements in home loan papers. Cook denies wrongdoing, did not attend, and has not been charged (ABC "
            "News, AP).",
            "In June, the Supreme Court said that Cook must get notice and a chance to answer before a removal (ABC News). "
            "On Dec 18, White House economic adviser Kevin Hassett said that a report for Trump was coming soon (Bloomberg).",
        ],
        'watch': [
            "Cook. A removal would test how far a president can change the Fed's board.",
            "The next rate decision. Does the vote stay united?",
            "Warsh. If the chair leaves early, who takes over, and why?",
        ],
        # The last day of each meeting, from the Fed's calendar. A passed date asks for a review.
        'dates': ['2027-01-27', '2027-03-17'], 'next_label': 'The next rate decision is due on %s.',
        'sources': [
            ('Federal Reserve, May 22', 'https://www.federalreserve.gov/newsevents/pressreleases/other20260522a.htm'),
            ('Fed meeting calendar', 'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm'),
            ('Reuters (Yahoo Finance), Dec 17', 'https://finance.yahoo.com/economy/policy/articles/trump-disappointed-far-feds-warsh-202749184.html'),
            ('Press conference transcript, Dec 9', 'https://singjupost.com/transcript-fed-chairman-warsh-speaks-after-fed-raised-interest-rates/'),
            ('ABC News, Dec 14', 'https://abcnews.com/Politics/white-house-holds-hearing-fed-governor-lisa-cook/story?id=138906359'),
            ('AP (PBS NewsHour), Dec 11', 'https://www.pbs.org/newshour/politics/federal-reserves-lisa-cook-says-white-house-hearing-is-an-ambush-that-she-wont-attend'),
            ('Bloomberg (Yahoo Finance), Dec 18', 'https://finance.yahoo.com/economy/policy/articles/trump-renews-wish-fire-fed-232507486.html'),
        ],
        # Earlier chairs, and Warsh before May 2026.
        'past': re.compile(r"yellen|bernanke|powell|nomin|confirm(?:s|ed|ation)|sworn|swears", re.I),
        'searches': [
            _GN_EN % 'Warsh+Fed+chair',
            _GN_EN % '%22Lisa+Cook%22+Fed',
        ],
        'about': re.compile(r"\bwarsh\b|lisa cook|\bfed(?:'s)? (?:independence|chair\w*|governor)|federal reserve", re.I),
        'changes': [
            {'id': 'head_left', 'say': "%d news outlets report that the chair of the Federal Reserve has left the post.",
             'rx': _left(r"(?:kevin\s+)?warsh", _JOB_US)},
            {'id': 'cook_out', 'say': "%d news outlets report that Lisa Cook was removed from the Federal Reserve's board, or has left it.",
             'rx': _left(r"(?:lisa\s+|(?<!tim )(?<!apple's ))cook", r"lisa cook"), 'only': re.compile(r"\bfed\b|\bfed's|federal reserve", re.I)},
        ],
        'note': "Information only. This does not change any US level or score.",
    },
}


def change_of(country, title):
    """The id of the change that this headline reports as done, or None."""
    t = str(title or '')
    for old, new in (('\u2019', "'"), ('\u2018', "'"), ('\u0640', '')):
        t = t.replace(old, new)
    t = ' '.join(t.split())
    t = re.sub(r"\b(?:since|in|on|of|from|last) May\b|\bMay \d+", ' ', t)      # the month, not "may"
    # "Lifts block" is news, "court blocks" is not: read the noun as "freeze".
    t = re.sub(r"\b(lifts|lifted|ends|ended)\s+((?:[\w'-]+\s+){0,2}?)(?:block|halt)\b", r"\1 \2freeze", t, flags=re.I)
    if not t or _TALK.search(t):
        return None
    for c in LINES[country]['changes']:
        if c.get('only') and not c['only'].search(t):
            continue
        if any(rx.search(t) for rx in c['rx']):
            return c['id']
    return None


def _when(a):
    raw = str(a.get('published') or '')
    for read in (lambda: parsedate_to_datetime(raw), lambda: datetime.fromisoformat(raw.replace('Z', '+00:00'))):
        try:
            d = read()
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except Exception:
            continue
    return None


def _fmt(d):
    return '%s %d, %d' % (d.strftime('%b'), d.day, d.year)


def _may_show(country, headline, outlet):
    return known_outlet(outlet) and not LINES[country]['past'].search(str(headline or ''))


def _outlet_name(a):
    title = str(a.get('title') or '')
    return title.rsplit(' - ', 1)[1].strip() if ' - ' in title else ''


def read_news(country, articles, prior=None, now=None):
    """What to store after a read: {'news': [...], 'changes': {id: {...}}, 'read_at'}."""
    line, now = LINES[country], now or datetime.now(timezone.utc)
    prior = prior if isinstance(prior, dict) else {}
    dated = []
    for a in articles or []:
        when, outlet = _when(a), _ER.outlet_of(a)
        if not when or when > now + timedelta(hours=14) or when < now - timedelta(days=NEWS_DAYS + 1):
            continue
        if not outlet or outlet == 'unknown' or outlet.startswith('google news') or not _outlet_name(a):
            continue
        if not _may_show(country, _ER.headline_of(a), _outlet_name(a)):
            continue
        if re.match(r'https://[^"\'<>\s]+$', str(a.get('url') or '')):
            dated.append((when, outlet, a))
    dated.sort(key=lambda r: r[0], reverse=True)

    news, seen_outlets, seen_heads = [], set(), set()
    # English first: readers of the page read English. Other languages fill the empty places.
    for english in (True, False):
        for when, outlet, a in dated:
            head = _ER.headline_of(a).strip()
            fold = re.sub(r'\W+', ' ', head.lower())[:60]
            is_en = not re.search(r'[\u0590-\u06ff]', head)
            if len(news) >= NEWS_SHOWN or is_en != english or outlet in seen_outlets or fold in seen_heads or not line['about'].search(head):
                continue
            seen_outlets.add(outlet)
            seen_heads.add(fold)
            news.append({'headline': head[:200], 'outlet': _outlet_name(a), 'url': a['url'], 'date': when.date().isoformat(),
                         'language': 'English' if is_en else 'Arabic'})

    # A change that was reported before the last review is already in the text.
    reviewed = date.fromisoformat(line['reviewed'])
    changes = {k: v for k, v in (prior.get('changes') or {}).items()
               if any(c['id'] == k for c in line['changes']) and date.fromisoformat(v['date']) > reviewed
               and change_of(country, v.get('headline')) == k and _may_show(country, v.get('headline'), v.get('outlet'))}
    found = {}
    for when, outlet, a in dated:
        cid = change_of(country, _ER.headline_of(a)) if when.date() > reviewed else None
        if cid:
            found.setdefault(cid, {}).setdefault(outlet, (when, a))
    for cid, rows in found.items():
        if cid not in changes and len(rows) >= OUTLETS_NEEDED:
            when, a = max(rows.values(), key=lambda r: (not re.search(r'[\u0590-\u06ff]', r[1]['title']), r[0]))
            changes[cid] = {'headline': _ER.headline_of(a)[:200], 'outlet': _outlet_name(a), 'url': a['url'],
                            'date': when.date().isoformat(), 'outlets': len(rows)}
    return {'news': news, 'changes': changes, 'read_at': now.isoformat()}


def _facts(line, today):
    text = line['facts']

    def left(m):
        n = (date.fromisoformat(m.group(1)) - today).days
        return ' (%s days left)' % format(n, ',') if n > 1 else ''
    text = re.sub(r'\{left:([\d-]+)\}', left, text)
    coming = [d for d in map(date.fromisoformat, line['dates']) if d >= today]
    nxt = ' ' + line['next_label'] % _fmt(coming[0]) if coming and line.get('next_label') else ''
    return text.replace('{next}', nxt)


def build(country, stored=None, now=None):
    """What the page prints."""
    line = LINES.get(country)
    if not line:
        return None
    now = now or datetime.now(timezone.utc)
    today, reviewed = now.date(), date.fromisoformat(line['reviewed'])
    stored = stored if isinstance(stored, dict) else {}
    show = lambda r: dict(r, date=_fmt(date.fromisoformat(r['date'])))
    changes = []
    for c in line['changes']:
        hit = (stored.get('changes') or {}).get(c['id'])
        if hit and date.fromisoformat(hit['date']) > reviewed:
            changes.append(dict(show(hit), id=c['id'], text=c['say'] % hit['outlets']))
    passed = any(reviewed < date.fromisoformat(d) < today for d in line['dates'])
    oldest = (today - timedelta(days=NEWS_DAYS + 1)).isoformat()
    return {
        'country': country, 'bank': line['bank'], 'title': line['title'], 'topline': line['topline'],
        'facts': _facts(line, today), 'why': [{'where': w, 'text': t} for w, t in line['why']],
        'reported': line['reported'], 'watch': line['watch'],
        'sources': [{'name': n, 'url': u} for n, u in line['sources']],
        'changes': changes, 'older_text': 'The text below is from %s, before this report.' % _fmt(reviewed) if changes else '',
        'news': [show(r) for r in stored.get('news') or [] if r['date'] >= oldest and _may_show(country, r.get('headline'), r.get('outlet'))],
        'news_read_at': stored.get('read_at'), 'reviewed': _fmt(reviewed),
        'review_due': bool(changes) or passed or (today - reviewed).days > REVIEW_EVERY_DAYS,
        'note': line['note'], 'version': __version__,
    }


# ── Store, fetch, endpoint ──────────────────────────────────────────────
def _redis(command):
    """One command to the store. (worked, result)."""
    import requests
    url = (os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL') or '').rstrip('/')
    token = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN') or ''
    if not url or not token:
        return False, None
    try:
        r = requests.post(url, headers={'Authorization': 'Bearer ' + token}, json=command, timeout=8)
        return r.status_code == 200, (r.json().get('result') if r.status_code == 200 else None)
    except Exception as e:
        print('[Central bank] store: %s' % str(e)[:100])
        return False, None


def parse_feed(xml):
    """Stories of one Google News answer. Raises when the answer is not a feed."""
    root = ET.fromstring(xml)
    if root.tag.split('}')[-1] not in ('rss', 'feed', 'RDF'):
        raise ValueError('not a news feed')
    out = []
    for item in root.iter('item'):
        get = lambda tag: (item.findtext(tag) or '').strip()
        out.append({'title': get('title'), 'url': get('link'), 'published': get('pubDate')})
    return out


def _fetch(country):
    """(stories, how many searches worked)."""
    import requests
    stories, worked = [], 0
    for url in LINES[country]['searches']:
        try:
            r = requests.get(url, timeout=(5, 15), headers={'User-Agent': 'Mozilla/5.0 (compatible; Asifah-Analytics/1.0)',
                                                          'Accept': 'application/rss+xml, application/xml'})
            if r.status_code != 200:
                raise ValueError('HTTP %s' % r.status_code)
            stories += parse_feed(r.content)
            worked += 1
        except Exception as e:
            print('[Central bank] %s: a search failed: %s' % (country, str(e)[:100]))
        time.sleep(1)
    return stories, worked


_MEMORY, _BUSY, _LOCK = {}, {}, threading.Lock()


def refresh(country):
    """Read the news and store it. A failed read keeps what was there."""
    try:
        ok, raw = _redis(['GET', KEY % country])
        prior = json.loads(raw) if raw else _MEMORY.get(country)
        stories, worked = _fetch(country)
        if not worked:
            return
        now = datetime.now(timezone.utc)
        new = read_news(country, stories, prior, now)
        if worked < len(LINES[country]['searches']) and not new['news']:
            new['news'] = (prior or {}).get('news') or []
        _MEMORY[country] = new
        # When the store can't be read, a change stored there is unknown: don't write over it.
        if ok:
            _redis(['SET', KEY % country, json.dumps(new, ensure_ascii=False), 'EX', str(400 * 24 * 3600)])
        print('[Central bank] %s: %d stories read, %d shown, changes: %s'
              % (country, len(stories), len(new['news']), ', '.join(new['changes']) or 'none'))
    except Exception as e:
        print('[Central bank] %s: refresh failed: %s' % (country, str(e)[:120]))
    finally:
        with _LOCK:
            _BUSY[country] = time.time()


def _stale(stored, now):
    try:
        return (now - datetime.fromisoformat(stored['read_at'])).total_seconds() > REFRESH_SECONDS
    except Exception:
        return True


def card(country):
    """The line for the page, at once. An old copy starts one background read."""
    now = datetime.now(timezone.utc)
    stored = _MEMORY.get(country)
    if not stored or _stale(stored, now):
        ok, raw = _redis(['GET', KEY % country])
        try:
            saved = json.loads(raw) if raw else None
        except Exception:
            saved = None
        if saved and (not stored or str(saved.get('read_at')) >= str(stored.get('read_at'))):
            stored = _MEMORY[country] = saved
    if _stale(stored or {}, now):
        with _LOCK:
            go = time.time() - _BUSY.get(country, 0) > 600      # one try in ten minutes, also after a failure
            if go:
                _BUSY[country] = time.time()
        if go:
            threading.Thread(target=refresh, args=(country,), daemon=True).start()
    return build(country, stored, now)


def register_central_bank_lines(app, countries):
    """Serve the line for these countries. Each backend serves its own."""
    from flask import jsonify
    served = [c for c in countries if c in LINES]

    def central_bank_line(country):
        if country not in served:
            return jsonify({'success': False, 'error': 'no central bank line for this country'}), 404
        return jsonify({'success': True, 'central_bank': card(country)})
    app.add_url_rule('/api/central-bank/<country>', view_func=central_bank_line, methods=['GET'])
    print('[Central bank] lines ready: %s' % ', '.join(served))
