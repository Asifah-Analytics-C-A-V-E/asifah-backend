"""
scoring_rules.py -- Asifah Analytics -- the dated list of scoring-rule changes
v1.5.0 -- 30 December 2026  |  ME backend (read by gpi_countries, gpi_delta)

WHY THIS EXISTS
When a scoring rule changes, levels move without anything happening in the
world. On Dec 23 2026 Iran read L5 at 1:42 PM ET and L3 at 2:53 PM ET with the
same score of 65: a new rule, not news. Saved history that does not say which
rule was in force will report that as a de-escalation months from now.

HOW TO USE IT
Changed how a level, score, wheel or Pressure Index is worked out? Add one line
to RULES in the same pull request: when it went live (UTC), what it touches,
and one plain sentence. Never edit or remove an old line.

  scope    'levels'   country levels and everything built from them
           'pressure' the Pressure Index
           'wheels'   Spoke & Wheel lines
           'world'    which signals the world page keeps and ranks
  countries  None means every country; otherwise the ones it touches
  moves      'down' or 'up' when the rule can only push a level that way
             (optional). A level that moved the other way was not the rule.
  sets       the levels that the rule can end on (optional), such as [5] for a rule
             that only brings L5. It can't explain a move to another level.
  rests      True for a floor (optional). It explains a rise only when the level
             shown is above the tracker's own reading.
  moved      {country: [from, to]} (optional): every move that the rule itself made,
             from the last scan before it and the first scan after it. {} means that it
             moved none. A later move in a country not listed is news. Never on a
             'rests' rule: a floor can also hold a level up weeks later.
  event      {'at': time, 'what': words} (optional): one event that the rule was
             written to read. A rise from before the event to after it is news.
  until      the end of the go-live window, when the exact time isn't known
             (optional). Without it the change is taken as live at 'at'.
             Once the real time is known, add the rule's id to _SEEN_LIVE at the
             end of this file. An open window hides real news.
"""

from datetime import datetime, timezone

__version__ = '1.5.0'

RULES = [
    {'id': '2026-12-17a', 'at': '2026-12-17T14:54:00+00:00', 'scope': ['world'], 'countries': None,
     'what': 'Humanitarian signals stopped crowding conflicts off the world list.'},
    {'id': '2026-12-21a', 'at': '2026-12-21T22:21:00+00:00', 'scope': ['wheels', 'world'], 'countries': None,
     'what': 'A wheel counts as converged only when two or more of its spoke countries are lit.'},
    {'id': '2026-12-22a', 'at': '2026-12-22T14:45:00+00:00', 'scope': ['world'], 'countries': None,
     'what': 'Old readings stopped leading the world summary and signal list.'},
    {'id': '2026-12-23a', 'at': '2026-12-23T18:32:00+00:00', 'scope': ['wheels'], 'countries': None,
     'what': 'A spoke headline must name both sides, and a link with no evidence is drawn quiet.'},
    {'id': '2026-12-23b', 'at': '2026-12-23T19:42:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': None, 'moves': 'down',
     'what': ('One level rule for every tracker: volume alone tops out at L2, L3 needs rising rhetoric or '
              'converging threads, and L4 needs two kinds of support. One Pressure Index method everywhere.')},
    {'id': '2026-12-23c', 'at': '2026-12-23T20:10:00+00:00', 'scope': ['levels', 'world'],
     'countries': ['armenia', 'dprk', 'kazakhstan', 'moldova', 'turkey', 'ukraine'],
     'what': 'Word levels became L0 to L6, and Ukraine is held at L4 or above while the war is hot.'},
    {'id': '2026-12-24a', 'at': '2026-12-24T15:40:00+00:00', 'scope': ['levels', 'world'], 'countries': ['iran'], 'moves': 'up',
     'what': 'Iran counts US and Israeli pressure on it, and a false word match was removed.'},
    {'id': '2026-12-24b', 'at': '2026-12-24T16:57:00+00:00', 'scope': ['levels', 'world'], 'countries': ['iran'], 'moves': 'up',
     'what': 'IRGC coordination of Hezbollah, the Houthis and Kataib Hezbollah became the standing assumption.'},
    {'id': '2026-12-24c', 'at': '2026-12-24T19:15:00+00:00', 'scope': ['wheels'], 'countries': None,
     'what': ('US lines are read from headlines that name both the US and the country, and say whether they show '
              'support, talks, pressure or a pullback. Many countries joined the US wheel.')},
    {'id': '2026-12-24d', 'at': '2026-12-24T19:20:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['china', 'taiwan', 'japan', 'vietnam', 'india', 'pakistan', 'philippines', 'dprk', 'afghanistan'],
     'what': ('Asia levels come only from this week\u2019s news, matched on whole words, and L3 or higher needs two outlets. '
              'China\u2019s level counts only what China does.')},
    {'id': '2026-12-24f', 'at': '2026-12-24T19:31:00+00:00',
     'until': '2026-12-25T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['iraq', 'oman', 'russia', 'belarus', 'greece', 'turkey'],
     'what': 'Iraq, Oman, Russia, Belarus, Greece and Turkey levels come only from this week\u2019s news, matched on whole words, and L3 or higher needs two outlets.'},
]

# 'until' is for a rule whose go-live time isn't known when it is written: each
# backend turns it on when its own pull request is merged. Between 'at' and
# 'until' a reading may come from either side of the change, so any comparison
# that starts before 'until' and ends after 'at' is marked as crossing it.
RULES += [
    {'id': '2026-12-24g', 'at': '2026-12-24T19:46:00+00:00',
     'until': '2026-12-25T06:00:00+00:00', 'scope': ['wheels', 'world'], 'countries': None,
     'what': ('China\u2019s and North Korea\u2019s spokes are read from headlines that name both sides. '
              'They used to borrow the other country\u2019s own level, or stay silent.')},
    {'id': '2026-12-24h', 'at': '2026-12-24T19:46:00+00:00',
     'until': '2026-12-25T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['pakistan', 'india', 'japan'], 'moves': 'down',
     'what': ('Pakistan\u2019s strikes in Afghanistan stopped counting as an India-Pakistan clash, and a break-in at '
              'an embassy in Tokyo stopped counting as a Chinese military move.')},
    {'id': '2026-12-24i', 'at': '2026-12-24T20:05:00+00:00',
     'until': '2026-12-25T06:00:00+00:00', 'scope': ['levels', 'wheels', 'world'], 'countries': ['iran'],
     'what': ('Iran\u2019s tracker reads the opening text of more articles. '
              'Sites that show no text had been taking every reading slot.')},
    {'id': '2026-12-24j', 'at': '2026-12-24T20:50:00+00:00',
     'until': '2026-12-25T06:00:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['iran', 'china', 'taiwan'],
     'what': ('The Jerusalem Post is read again for Iran, China and Taiwan. '
              'The old feed had stopped in June 2025.')},
    {'id': '2026-12-24k', 'at': '2026-12-24T21:00:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['israel', 'syria', 'libya', 'uae', 'us', 'qatar', 'saudi_arabia', 'egypt', 'yemen',
                   'ukraine', 'moldova', 'armenia', 'kazakhstan', 'hungary', 'poland', 'azerbaijan',
                   'cyprus', 'greenland'],
     'what': ('Eighteen more Middle East and Europe levels come only from this week\u2019s news about the country '
              'itself, matched on whole words, and L3 or higher needs two outlets.')},
]

# Dec 24 2026: Africa (PR #33) and the Americas (PR #45). Each rule is live when its
# pull request is merged, so the windows run to January 2.
RULES += [
    {'id': '2026-12-24n', 'at': '2026-12-24T21:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['mali', 'burkina_faso', 'niger', 'car', 'drc', 'rwanda', 'mozambique', 'cote_d_ivoire', 'ghana', 'somalia'],
     'what': ('A count of stories stops at L2 in Africa. L3 and above need this week\u2019s event in the country, '
              'or a pattern of direct threats, in two outlets.')},
    {'id': '2026-12-24o', 'at': '2026-12-24T21:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['sudan'], 'moves': 'up',
     'what': ('Sudan\u2019s scan reads the last three days of news and counts each paper by its own name, '
              'so the drone strikes on Darfur now set the level.')},
    {'id': '2026-12-24p', 'at': '2026-12-24T21:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['us'], 'moves': 'down',
     'what': ('A count of stories stops at L2 for the United States. Higher needs the same warning sign in two outlets.')},
]

RULES += [
    {'id': '2026-12-24l', 'at': '2026-12-24T21:20:00+00:00',
     'until': '2026-12-25T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['philippines'], 'moves': 'down',
     'what': ('Politics at home stops at L2 for the Philippines. L3 needs a confrontation from outside, such as a '
              'clash at sea, in two outlets.')},
]

# Dec 24 2026: Lebanon (PR #83). The rule is live on this backend when that pull
# request is merged, so the window runs to 'until'.
RULES += [
    {'id': '2026-12-24m', 'at': '2026-12-24T21:15:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['lebanon'],
     'what': ('Lebanon\u2019s level comes only from this week\u2019s news about Lebanon, with two outlets for L3 or higher, '
              'so Golan peacekeeper stories no longer count and Israeli strikes in Lebanon do. '
              'An Israeli strike on Hizballah is L4; Israeli presence alone is L3.')},
    {'id': '2026-12-26a', 'at': '2026-12-26T18:00:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['lebanon'],
     'what': ('A threat in Hebrew or Arabic ("if Hizballah does X, Israel will destroy it") and gunshots in Beirut '
              'no longer count as a Hizballah attack on Israel.')},
]


def _when(value):
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value or '').strip().replace('Z', '+00:00')
        if not text:
            return None
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def version_at(when=None):
    """The id of the newest rule in force at `when` (default: now)."""
    at = _when(when) if when is not None else datetime.now(timezone.utc)
    if at is None:
        return None
    current, newest = 'before-2026-12-17', None
    for rule in RULES:                       # by date, not by place in the list (Dec 26 2026)
        t = _when(rule['at'])
        if t <= at and (newest is None or t >= newest):
            current, newest = rule['id'], t
    return current


# Dec 24 2026 (r to v): the shared rule on threats and neighbors (SCORING_NOTES.md) in
# Asia, Africa and the Americas. Each rule is live when its pull request is merged.
RULES += [
    {'id': '2026-12-24r', 'at': '2026-12-24T23:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['india', 'china', 'japan', 'taiwan', 'vietnam'],
     'what': ('A neighbor\u2019s level no longer lifts these countries. Each level comes from the country\u2019s own news. '
              'India\u2019s scan now looks for border news of the whole week.')},
    {'id': '2026-12-24s', 'at': '2026-12-24T23:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['afghanistan', 'australia', 'burkina_faso', 'canada', 'cote_d_ivoire', 'cuba', 'drc', 'ghana', 'honduras',
                   'india', 'japan', 'mali', 'mexico', 'mozambique', 'niger', 'pakistan', 'panama', 'philippines', 'rwanda',
                   'somalia', 'south_korea', 'sudan', 'taiwan', 'us', 'venezuela', 'vietnam'],
     'moves': 'up',
     'what': ('Threats aimed at a country are counted against the usual rate. First comes a flag. A clear pattern can lift '
              'the country to L3, never higher. It needs 7 days of history first.')},
    {'id': '2026-12-24t', 'at': '2026-12-24T23:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['niger'], 'moves': 'down',
     'what': ('A US sanctions threat and accusations against France no longer hold Niger at L3 by themselves. They must first '
              'rise above the usual rate.')},
    {'id': '2026-12-24u', 'at': '2026-12-24T23:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'], 'countries': ['cuba'],
     'what': ('Other countries\u2019 levels no longer lift Cuba. US forces moving to, or training near, Cuba now read L3 when two '
              'outlets report it. The scan had missed these reports.')},
    {'id': '2026-12-24v', 'at': '2026-12-24T23:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['ghana', 'venezuela'], 'moves': 'down',
     'what': 'World prices and an old disaster stop at L2 for these two countries. Higher needs a threat or an act.'},
]

# Dec 26 2026: two calls that Rachel made (Africa, the pull request after #34).
RULES += [
    {'id': '2026-12-26s', 'at': '2026-12-26T15:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['sudan'], 'moves': 'up',
     'what': ('Sudan stays at L4 while its war goes on, like Ukraine. It can move to L3 after several outlets report a truce '
              'and 7 quiet days follow.')},
    {'id': '2026-12-26t', 'at': '2026-12-26T15:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['ghana'], 'moves': 'down',
     'what': ('Clashes over a chieftaincy or land stop at L3 for Ghana, because they are local. An attack with no feud named '
              'can still read L4.')},
]

# Dec 26 2026: Rachel's call on Cuba (Americas, cuba_us_acts.py).
RULES += [
    {'id': '2026-12-26u', 'at': '2026-12-26T15:45:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['cuba'],
     'what': ('US ships and troops at Cuba\u2019s coast read L3 when two outlets report them. A US strike on Cuba or a landing '
              'there reads L4. Drills, plans and threats stop at L3.')},
]


def changed_between(start, end, scope=None, country=None, direction=None, to=None, raw=None):
    """Rules that went live after `start` and up to `end`, oldest first.
    Narrow with scope ('levels', ...), country ('iran') and the direction a level
    moved ('up' or 'down'). With `to`, the level it moved to, and `raw`, the
    tracker's own reading that day, rules that can't have made the move are left out."""
    a, b = _when(start), _when(end)
    if a is None or b is None:
        return []
    if a > b:
        a, b = b, a
    wanted = {scope} if isinstance(scope, str) else set(scope or ())
    out = []
    for rule in RULES:
        if not (a < _when(rule.get('until') or rule['at']) and _when(rule['at']) <= b):
            continue
        if wanted and not wanted & set(rule['scope']):
            continue
        if country and rule['countries'] is not None and country not in rule['countries']:
            continue
        if direction and rule.get('moves', direction) != direction:
            continue
        if to is not None and rule.get('sets') and to not in rule['sets']:
            continue
        if to is not None and 'moved' in rule and country not in rule['moved']:
            continue
        if rule.get('rests') and to is not None and raw is not None and raw >= to:
            continue
        out.append({k: rule[k] for k in ('id', 'at', 'scope', 'countries', 'what')})
    return out

# Dec 26 2026: site owner's calls on Haiti and El Salvador (Americas: haiti_hold.py, rhetoric_tracker_haiti.py,
# rhetoric_tracker_el_salvador.py). Both join the levels for the first time.
RULES += [
    {'id': '2026-12-26v', 'at': '2026-12-26T18:00:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['haiti', 'el_salvador'],
     'what': ('Haiti and El Salvador now have a level. Haiti rests at L4. It goes to L5 when two outlets report that the '
              'government fell, that gangs took the airport or the fuel port, or that the foreign forces left with no '
              'replacement. It goes to L3 after a held vote and 30 days with no mass killing or major battle. '
              'El Salvador stays at L2 or higher while its army fights in Haiti.')},
]

# Dec 26 2026: Colombia joins the levels (Americas: colombia_hold.py, rhetoric_tracker_colombia.py). The rule on
# US strikes is the site owner's. The resting level is a proposal until the owner merges it.
RULES += [
    {'id': '2026-12-26w', 'at': '2026-12-26T21:00:00+00:00',
     'until': '2026-12-30T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['colombia'],
     'what': ('Colombia now has a level. It rests at L3 while the army fights armed groups in many parts of the country. It goes to '
              'L4 when two outlets report that an armed group took a city, that Colombian and Venezuelan forces fought each '
              'other, or that the United States struck in Colombia without the approval of its government. A US strike that '
              'Bogot\u00e1 approves is support. Colombia goes to L2 after a ceasefire or a peace deal and 30 quiet days.')},
]

# Dec 24 2026 (q): neighbor news counts only when it is aimed at the country
# (SCORING_NOTES.md, rhetoric_pattern.py; tracker changes ride on PRs #85 and #88).
# Kept at the end of the file so it never touches the other pull requests' lines;
# version_at() and changed_between() read RULES when they run.
RULES += [
    {'id': '2026-12-24q', 'at': '2026-12-24T22:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['israel'], 'moves': 'down',
     'what': ('A neighbor\u2019s level no longer lifts Israel: Yemen at L5 is Yemen\u2019s news. Israel\u2019s level comes '
              'from its own news, and threats aimed at it can lift it to L3 at most. Saudi Arabia, Egypt and Oman '
              'follow the same rule; their levels do not move today.')},
]


# Dec 26 2026 (b): a scan whose Google News searches failed can't lower a level
# (search_health.py, scan_health.py v1.1.0, the same on all five backends).
RULES += [
    {'id': '2026-12-26b', 'at': '2026-12-26T18:00:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'world'],
     'countries': None, 'moves': 'up',
     'what': ('A scan whose Google News searches failed no longer lowers a level. The last good level stays, with '
              'its date, for 48 hours at most. A search that worked and found nothing still counts as quiet.')},
]


# Dec 26 2026 (x): a year-end list or review is not this week's news (look_back.py, on all five backends).
RULES += [
    {'id': '2026-12-26x', 'at': '2026-12-26T17:30:00+00:00',
     'until': '2026-12-30T06:00:00+00:00', 'scope': ['levels', 'world'],
     'countries': None, 'moves': 'down',
     'what': ('Year-end lists and reviews no longer count toward a level. A "top 10 events of 2026" list is '
              'published this week, but its events are older. News that happens at the end of the year still counts.')},
]

# Dec 26 2026 (y): two word matches held Vietnam at L2 (rhetoric_tracker_vietnam.py, asia_signal_matcher.py).
RULES += [
    {'id': '2026-12-26y', 'at': '2026-12-26T17:30:00+00:00',
     'until': '2026-12-30T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['vietnam'], 'moves': 'down',
     'what': ('The name of Vietnam\u2019s leader alone no longer counts as a warning, and the word "important" no longer '
              'counts as an import. Vietnam goes from L2 to L1. What the leader says about the sea still counts.')},
]

# Dec 26 2026 (z): an attack next door is not an attack here (Africa tracker_discipline.py v1.2.0).
RULES += [
    {'id': '2026-12-26z', 'at': '2026-12-26T18:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'world'],
     'countries': ['niger', 'mali', 'burkina_faso', 'drc', 'car', 'mozambique', 'rwanda', 'ghana', 'cote_d_ivoire'],
     'moves': 'down',
     'what': ('An attack in a neighboring country no longer sets a level. Boko Haram killed 56 soldiers in Chad, near '
              'the Niger border, and that put Niger at L4. Niger goes from L4 to L2. No other level moves today.')},
]


# Dec 26 2026: one rule for a confirmed attack (level_gate.py v1.3.0 and confirmed_act.py, the same on all five backends).
RULES += [
    {'id': '2026-12-26zc', 'at': '2026-12-26T22:00:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['mali', 'burkina_faso'], 'moves': 'up',
     'what': ('An attack inside a country that two outlets report this week now holds the level by itself, up to L4. '
              'Before, a level above L2 also needed a second active topic or rising rhetoric, so Mali fell to L2 with a '
              'confirmed drone strike. The rule covers every country except Syria, Poland and Belarus, '
              'which have their own. It never raises a level above what the tracker reads. On its first day only Mali moves.')},
]


# Dec 26 2026 (z1, z2): an act on Qatar holds L4 without heavy news (volume_hold.py v1.2.0);
# drone debris in Moldova stops at L3 (Europe backend, moldova_signal_interpreter.py v1.3.0).
RULES += [
    {'id': '2026-12-26z1', 'at': '2026-12-26T19:00:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['qatar', 'saudi_arabia'], 'moves': 'up',
     'what': ('An attack on Qatar or Saudi Arabia that two outlets report this week holds L4 even when the news '
              'volume drops. Before, the level fell to L3 on a quiet day with the same attack confirmed.')},
    {'id': '2026-12-26z2', 'at': '2026-12-26T19:00:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['moldova'], 'moves': 'down',
     'what': ('A Russian drone that crosses Moldova or falls there stops Moldova at L3, however many outlets report '
              'it. L4 needs two outlets that report people hurt or property damaged in Moldova, or another '
              'line breached.')},
]

# Dec 26 2026: site owner's call on Haiti (Americas: haiti_hold.py 1.1.0). Live when that pull request is merged.
RULES += [
    {'id': '2026-12-26zh', 'at': '2026-12-26T21:00:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['haiti', 'el_salvador'],
     'what': ('A foreign force that leaves Haiti no longer sets L5 by itself. It starts a 30-day watch at L4. '
              'L5 needs two outlets that report gangs taking back ground, or a key site with no force to hold it. '
              'El Salvador\u2019s own level can fall below L2 once its troops are home, also when another force replaces them.')},
]

# Dec 26 2026 (z3): eight armed-group lines that nothing wrote to (network_spokes.py v1.0.0).
RULES += [
    {'id': '2026-12-26z3', 'at': '2026-12-26T21:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['wheels'],
     'countries': ['iraq', 'syria', 'yemen', 'afghanistan'],
     'what': ('Eight lines on the Islamic State, al-Qaeda and Hizballah wheels started to report. They were silent '
              'before, so a line that lights now may show old activity, not a new event. No country level changes.')},
]

# Dec 26 2026: old stories that Google News re-dates (redated.py, recency_gate 1.2.0, Syria interpreter 1.1.0).
RULES += [
    {'id': '2026-12-26z4', 'at': '2026-12-26T22:00:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['syria'], 'moves': 'down',
     'what': ('Old stories that Google News re-dates are left out before scoring: Yeni Safak English, and '
              'headlines that name a past Turkish campaign by its operation name (Euphrates Shield, Operation Olive Branch). Syria\'s '
              'Turkish-offensive red line needs a Turkish offensive in the headline from two outlets; the word '
              '"operation" alone no longer counts.')},
]

# Dec 26 2026: Brazil joins the levels (Americas: brazil_hold.py, rhetoric_tracker_brazil.py).
RULES += [
    {'id': '2026-12-26zb', 'at': '2026-12-26T23:00:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['brazil'],
     'what': ('Brazil now has a level. It rests at L2 while the extra US tariffs of July 2026 are in force. It goes to L3 when two '
              'outlets report a new tariff or export limit with a start date, a US threat of force, an armed plot or an attack '
              'against the federal government, or gang attacks on the state in several places. It goes to L4 when the US strikes in '
              'Brazil without the approval of its government, or when the army moves against the elected government. Its landing card '
              'also reads Portuguese news now, so its pressure score can move once.')},
]

# Dec 26 2026 (zm): Colombia's military card read no news at all (military_tracker.py 3.24.0).
RULES += [
    {'id': '2026-12-26zm', 'at': '2026-12-26T23:30:00+00:00',
     'until': '2026-12-30T06:00:00+00:00', 'scope': ['pressure'],
     'countries': ['colombia'], 'moves': 'up',
     'what': ('Colombia\u2019s military card now reads this week\u2019s attacks and army operations, also in Spanish. Before, its '
              'search brought mostly older stories and its words did not match the headlines, so the card said Normal '
              'during a drone war. News of neighboring countries, headlines that name an earlier year, and civilian drones do '
              'not count. The card adds to the pressure score, so the score can rise once with no new event.')},
]

# Dec 27 2026 (ww): commodity news is counted on whole words (commodity_tracker.py, _word_hit).
# No country level and no country pressure score reads the goods that move, so neither is in scope.
RULES += [
    {'id': '2026-12-27ww', 'at': '2026-12-27T17:45:00+00:00',
     'until': '2026-12-29T06:00:00+00:00', 'scope': ['world'], 'countries': None, 'moves': 'down',
     'what': ('Commodity news now counts whole words only. Before, "rice" was found inside "price", and random letters in web links '
              'counted as news. On the stories of Dec 27, rice goes from surge to elevated, natural gas and phosphate from high to elevated, and '
              'silicon from elevated to normal. The commodity pressure of a few countries falls too. '
              'Nothing happened in these markets to cause that. No country level changes.')},
]

# Dec 26 2026 (z5): Syria's six flashpoints (syria_flashpoints.py 1.1.0, Syria interpreter 1.2.0).
# The site owner's rule for L3 and L4.
RULES += [
    {'id': '2026-12-26z5', 'at': '2026-12-26T22:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['syria'], 'moves': 'up',
     'what': ('Syria is at L3 while two or more outlets report an event at one of its six flashpoints that week, also a small '
              'one: Suwayda, Israel in the south, ISIS, Turkey, the Kurds, the Lebanon border. L4 needs two outlets on a '
              'battle, a strike on the Syrian state, ground taken, or an attack that kills five or more. The old rules missed '
              'the Israeli ground raids in the south. Loose words, and the number of times the Druze or Hizballah are named, '
              'no longer raise a signal.')},
]

# Dec 26 2026 (z6): after the first live scan of the Syria flashpoints (syria_flashpoints.py 1.2.0).
RULES += [
    {'id': '2026-12-26z6', 'at': '2026-12-26T23:30:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['pressure', 'wheels', 'world'],
     'countries': ['syria'], 'moves': 'down',
     'what': ('Turkish strikes in Syria count when two outlets report them within one day, because Google News gives old '
              'Turkish stories a new date. Turkish troops who cross the border are an incursion, but '
              'a supply convoy or a patrol is not. Monthly reviews and running counts are not events. Syria\u2019s level stays at L3.')},
]

# Dec 26 2026 (ng): Nigeria joins the levels (Africa: nigeria_hold.py, rhetoric_tracker_nigeria.py;
# this server: military_tracker.py 3.25.0). The site owner's six rules.
RULES += [
    {'id': '2026-12-26ng', 'at': '2026-12-27T01:00:00+00:00',
     'until': '2027-01-03T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['nigeria'],
     'what': ('Nigeria now has a level. It rests at L3, because the insurgency in the north-east and the kidnapping gangs in the '
              'north-west never fully stop. It goes to L4 for seven days when two outlets report one of these as fresh news: a town '
              'or an army base overrun, a major attack in Abuja, Lagos or at the oil hubs, 50 or more people killed in one event, a '
              'US strike without the consent of its government, or an army move on power. One event counts once. Strikes with '
              'consent are support. A neighbor\u2019s attack does not count, and the number of stories never moves the level.')},
    {'id': '2026-12-26nh', 'at': '2026-12-27T01:00:00+00:00',
     'until': '2027-01-03T06:00:00+00:00', 'scope': ['wheels', 'world'],
     'countries': ['nigeria'], 'moves': 'up',
     'what': ('ISWAP joins the Islamic State wheel. Only reports that name ISWAP or the Islamic State count there. Reports that name Boko '
              'Haram, or both groups, or only "jihadists", stay on Nigeria\u2019s page and count once. Nigeria also joins the US and '
              'China wheels.')},
    {'id': '2026-12-26ni', 'at': '2026-12-27T01:00:00+00:00',
     'until': '2027-01-03T06:00:00+00:00', 'scope': ['pressure'],
     'countries': ['nigeria'], 'moves': 'up',
     'what': ('Nigeria\u2019s military card now reads this week\u2019s attacks and army operations, and its landing card also searches for '
              'election news. Before, the military card\u2019s own signals never reached it. Both feed the pressure score, so the score '
              'can rise once with no new event.')},
]

# Dec 27 2026 (na): Nigeria's L2 and L5 (Africa: nigeria_hold.py 1.1.0). The site owner's rule. No level moves on the day.
RULES += [
    {'id': '2026-12-27na', 'at': '2026-12-27T16:30:00+00:00',
     'until': '2026-12-29T06:00:00+00:00', 'scope': ['levels', 'pressure', 'world'],
     'countries': ['nigeria'],
     'what': ('Nigeria can now reach L5 and L2. L5: two outlets report that the army took power, that a state capital fell to an armed '
              'group, or that election violence killed 100 or more people across several states. L5 lasts seven days from the newest '
              'report, and ends early when two outlets report the reverse. L2: the election result is final, and 30 days pass with no '
              'attack that kills 10 or more people. The rules for L3 and L4 stay. Old coups and coups in neighboring countries do not count.')},
]

# Dec 27 2026 (le to lh): a leader's exit gets the level of its ripple (leader_exit.py). No 'until': the
# levels read on Dec 27 did not move under these rules, and an open window would hide a real exit.
RULES += [
    {'id': '2026-12-27le', 'at': '2026-12-28T04:00:00+00:00', 'scope': ['levels', 'pressure', 'world'], 'moves': 'up',
     'countries': ['us', 'russia', 'china', 'iran', 'dprk', 'saudi_arabia', 'pakistan', 'israel', 'lebanon', 'syria', 'turkey', 'egypt', 'ukraine', 'belarus', 'taiwan', 'venezuela'],
     'what': ('When two outlets report that one of these leaders died, was killed, resigned or was removed, or that the army took power, the country goes to the '
              'level set for that event, L2 to L5, for seven days. Before, most of these events moved nothing.')},
    {'id': '2026-12-27lf', 'at': '2026-12-28T04:00:00+00:00', 'scope': ['levels', 'pressure', 'world'],
     'countries': ['chile', 'paraguay', 'peru', 'canada', 'uk', 'bulgaria', 'romania', 'finland', 'argentina', 'panama', 'honduras', 'bolivia', 'india', 'south_korea'], 'moves': 'down',
     'what': ('A lawful exit, a lost vote or an early election is L2, not L3 or L4. One minister who quits, or a call to resign, is L1. For 30 days after the '
              'exit, the level goes to L3 or L4 if two outlets report that the effects spread abroad.')},
    {'id': '2026-12-27lg', 'at': '2026-12-28T04:00:00+00:00', 'scope': ['levels', 'pressure', 'world'], 'countries': ['haiti'], 'moves': 'down',
     'what': 'When the government of Haiti falls, L5 lasts only until two outlets report that someone took over. Then the level is L4.'},
    {'id': '2026-12-27lh', 'at': '2026-12-28T04:00:00+00:00', 'scope': ['levels', 'pressure', 'world'], 'countries': ['south_africa'], 'moves': 'down',
     'what': 'In South Africa, a coalition that breaks or an early election stays at L2. It goes to L3 only if the effects reach other countries.'},
]

# Dec 27 2026 (za): South Africa joins the levels (Africa: south_africa_hold.py, rhetoric_tracker_south_africa.py;
# this server: military_tracker.py 3.27.0). The site owner's rules.
RULES += [
    {'id': '2026-12-27za', 'at': '2026-12-27T20:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['south_africa'],
     'what': ('South Africa now has a level. It rests at L2, because the trade dispute with the United States goes on and the coalition is '
              'strained, with no confrontation at home. L3 lasts seven days from the newest report when two outlets report one of these: '
              'the national coalition breaks, an early election is called, the US freezes the assets of named officials, parliament removes '
              'the president, a province sets an official vote on independence, or riots or attacks on migrants hit several towns. L4: unrest '
              'kills 50 or more people in a week, or attacks drive out 10,000 or more within a week. L5: the government is forced out '
              'unlawfully, or a province breaks away with armed backing. L1: the US dispute eases and 30 quiet days pass. Gang, mine and farm '
              'killings are crime and never count. Talk of independence stays at L2.')},
    {'id': '2026-12-27zb', 'at': '2026-12-27T20:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['wheels', 'world'],
     'countries': ['south_africa'], 'moves': 'up',
     'what': ('South Africa joins the US, China, Russia and Israel wheels. These lines stay at L2 at most: tariffs, visa limits, court cases and '
              'words are a dispute. Only a US freeze on the assets of named officials lifts the US line to L3.')},
    {'id': '2026-12-27zc', 'at': '2026-12-27T20:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['pressure'],
     'countries': ['south_africa'], 'moves': 'up',
     'what': ('South Africa has a military card for the first time, and its landing card now also searches for attacks on migrants and the '
              'US trade dispute. Both feed the pressure score, so the score can rise once with no new event.')},
    {'id': '2026-12-27zd', 'at': '2026-12-27T17:30:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['levels', 'pressure', 'world'],
     'countries': ['south_africa'], 'moves': 'down',
     'what': ('The ripple sets the level, not the act alone. When South Africa\'s president resigns, or when parliament or his party removes him, '
              'the level stays at L2 and the page shows an early warning. It goes to L3 only when two outlets report that the effects '
              'spread: the coalition breaks, an early election is called, riots or attacks hit several towns, or the effects reach other '
              'countries (a neighbor\'s border closed, trade or power to a neighbor cut, people who flee across a border). An unlawful '
              'removal is still L5.')},
]

# Dec 27 2026 (ia to ic): Iraq's agreed level rules (iraq_hold.py) and its ISIS lane.
RULES += [
    {'id': '2026-12-27ia', 'at': '2026-12-27T18:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['levels', 'pressure', 'world'],
     'countries': ['iraq'], 'moves': 'up',
     'what': ('Iraq now reads what the state, the militias and foreign powers do. It rests at L2. Two outlets are needed for L3 and up, and an event '
              'stays for seven days after its newest report. L3: a militia threatens a named target, the state and a militia are in a standoff, a '
              'foreign strike when the reports do not say if Baghdad approved it, or an attack launched from Iraq on another country with no confirmed damage. L4: a foreign strike without Baghdad\u2019s approval, a deadly militia '
              'attack, an attack launched from Iraq that causes damage, injuries or deaths in another country, or a clash between state and militia forces with deaths. L5: the state and the '
              'militias fight in several cities, or a militia overruns the embassy or a state building. L1: 30 quiet days. A strike that Baghdad approved '
              'is support. A small ISIS attack alone does not reach L4. The events of Dec 21 to 27 were not read before, so the rise is the new rule.')},
    {'id': '2026-12-27ib', 'at': '2026-12-27T18:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['levels', 'pressure'],
     'countries': ['iraq'], 'moves': 'down',
     'what': ('Iraq\u2019s ISIS lane counts only stories that name the group. The name of Iraq\u2019s Counter-Terrorism Service counted as ISIS before.')},
    {'id': '2026-12-27ic', 'at': '2026-12-27T18:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['wheels', 'world'],
     'countries': ['iraq', 'israel'],
     'what': ('Iran\u2019s line to Iraq reads only what the Iran-backed militias do. Before, it copied Iraq\u2019s whole level. Iraq\u2019s own crisis no longer '
              'shows as a threat to Israel, unless an attack from Iraq is aimed at Israel.')},
    {'id': '2026-12-27id', 'at': '2026-12-27T18:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['wheels', 'world'],
     'countries': ['iraq', 'kuwait', 'iran'],
     'what': ('An attack from Iraq on another country now lights every line that it touches: Iran\u2019s lines and, when a US site is the target, the US lines. '
              'Kuwait joins the Iran and US wheels, and its lines also read Iran\u2019s own attacks. These lines change no country\u2019s level.')},
]

# Dec 27 2026 (ka to kc): Kuwait joins the levels (kuwait_hold.py, rhetoric_tracker_kuwait.py). The site owner's rules.
RULES += [
    {'id': '2026-12-27ka', 'at': '2026-12-27T21:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['levels', 'pressure', 'world'],
     'countries': ['kuwait'],
     'what': ('Kuwait now has a level. It rests at L2, because it hosts US forces across the Gulf from Iran and the war has no final deal. Two outlets are '
              'needed for L3 and up, and an event stays for seven days after its newest report. L3: a launch at Kuwait that does no reported harm, a threat by '
              'Iran or a named militia against a named target, a foiled armed plot with a foreign hand, an expelled ambassador or cut ties, a US embassy that '
              'suspends work, or a naval standoff. L4: an attack that kills, injures or hits a working site, armed men who land or clash at sea, a strike abroad '
              'that Kuwait confirms, or a third attack in 30 days. L5: a foreign force holds Kuwaiti ground, attacks stop most oil exports or cut power or water '
              'to most of the country for three days, attacks kill 20 or more in a week, or open war with Iran or Iraq. L1: 30 quiet days. '
              'The attacker\u2019s own words about damage do not count. Kuwait starts at L4 because of the attacks of Nov 26 and Dec 14, 22 and 24. They happened before the page existed.')},
    {'id': '2026-12-27kb', 'at': '2026-12-27T21:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['wheels', 'world'],
     'countries': ['kuwait', 'iran', 'iraq'],
     'what': ('Kuwait\u2019s own tracker now writes its lines to Iran and to the US. They read attacks by Iran itself and by the armed groups in Iraq that it backs. '
              'Two pairs join the Middle East actor matrix: Iran and its partners on Kuwait, and Iraqi armed factions on Kuwait. These lines change no other country\u2019s level.')},
    {'id': '2026-12-27kc', 'at': '2026-12-27T21:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['pressure'],
     'countries': ['kuwait'], 'moves': 'up',
     'what': ('Kuwait\u2019s military card now reads the words that headlines use for an attack, such as "air defenses respond to drones". Before, it caught about one in '
              'six. Kuwait also joins the oil producers on the commodity page. Both feed the pressure score, so the score can rise once with no new event.')},
]

# Dec 30 2026: level rules that went live from Dec 26 to 28 with no line here. Each window was read from the Render
# logs: it starts at the merge and ends before the first scan with the new code. None of them touches the landing cards.
RULES += [
    {'id': '2026-12-26la', 'at': '2026-12-26T20:50:00+00:00',
     'until': '2026-12-26T21:05:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['lebanon'],
     'moves': 'up', 'sets': [5],
     'what': ('Lebanon goes to L5 when two outlets report that Beirut airport stopped all flights, or that armed Hizballah '
              'members fight the Lebanese army.')},
    {'id': '2026-12-27lb', 'at': '2026-12-27T20:39:00+00:00',
     'until': '2026-12-27T20:42:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['lebanon'],
     'sets': [4, 5],
     'what': ('The airport rule needs both airports. Beirut airport blocked or stopped is L4. Lebanon goes to L5 when Qlayaat '
              'airport can\'t operate either.')},
    {'id': '2026-12-27lc', 'at': '2026-12-27T22:20:00+00:00',
     'until': '2026-12-27T22:23:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['lebanon'],
     'sets': [4, 5],
     'what': ('Six more events bring Lebanon to L5 when two outlets report them: Israeli forces push into new ground, full war, '
              '100 or more people killed in one day, Iranian forces that fire from Lebanon, Hizballah takes part of Beirut by '
              'force, or the Syrian army fights inside Lebanon. L5 needs a report with the outlet\u2019s own date.')},
    {'id': '2026-12-27oi', 'at': '2026-12-27T22:19:00+00:00',
     'until': '2026-12-27T22:22:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['iran'],
     'moves': 'up', 'sets': [5],
     'what': 'Iran goes to L5 when two outlets report large US or Israeli operations on its soil.'},
    {'id': '2026-12-27ou', 'at': '2026-12-27T22:20:00+00:00',
     'until': '2026-12-27T22:22:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['us'],
     'moves': 'up', 'sets': [4],
     'what': 'The US goes to L4 while two outlets report large US or Israeli operations against Iran.'},
    {'id': '2026-12-27cu', 'at': '2026-12-27T22:42:00+00:00',
     'until': '2026-12-27T22:47:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['cuba'],
     'sets': [3, 4], 'moved': {},
     'what': ('Cuba\u2019s L4 needs an event that two outlets report: a US strike or landing, a disaster that spreads past '
              'Cuba, a Russian or Iranian military move there, or an event that other countries already act on. A US strike '
              'read L4 before this rule too.')},
]

# Dec 28 2026: the US page reads a US strike on Cuba. The strike came first, at about 07:00 UTC that day.
RULES += [
    {'id': '2026-12-28us', 'at': '2026-12-28T13:32:00+00:00',
     'until': '2026-12-28T13:36:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['us'],
     'moves': 'up', 'sets': [3, 4],
     'event': {'at': '2026-12-28T07:00:00+00:00', 'what': 'the US struck Cuba'},
     'what': ('While two or more outlets report a US strike on Cuba, the US is at L3. A second strike, or US troops on land in '
              'Cuba, is L4. Before, only the tone of politics at home and large operations against Iran set the US level.')},
    {'id': '2026-12-28cu', 'at': '2026-12-28T13:58:00+00:00',
     'until': '2026-12-28T16:00:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['cuba'],
     'moves': 'up', 'sets': [3], 'moved': {},
     'what': ('Two newsrooms that report US strike planning, or tankers and bombers that move toward Cuba, bring Cuba to L3 at '
              'most.')},
]

# Dec 28 2026: an accident is not an attack, and dead militants are not an attack on the country.
RULES += [
    {'id': '2026-12-28aa', 'at': '2026-12-28T16:44:00+00:00',
     'until': '2026-12-28T16:47:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['mali', 'burkina_faso', 'car', 'cote_d_ivoire', 'drc', 'ghana', 'mozambique', 'niger',
                   'rwanda'],
     'moves': 'down', 'moved': {'mali': [4, 3]},
     'what': ('A fire, a mine collapse, a shipwreck or a crash is an accident, unless the headline names attackers or a weapon. '
              'Mali fell from L4 to L3 when this went live: its L4 came from a bus fire.')},
    {'id': '2026-12-28ab', 'at': '2026-12-28T16:44:00+00:00',
     'until': '2026-12-28T16:47:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['mali', 'burkina_faso', 'car', 'cote_d_ivoire', 'drc', 'ghana', 'mozambique', 'niger',
                   'rwanda'],
     'moves': 'up', 'sets': [3], 'moved': {},
     'what': 'Vehicles or homes that fighters burn count as an attack at L3 when two outlets report it.'},
    {'id': '2026-12-28ac', 'at': '2026-12-28T16:45:00+00:00',
     'until': '2026-12-28T16:47:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['syria'],
     'moves': 'down',
     'what': ('A fire, a crash or a collapse in Syria is an accident, unless the headline names gunmen, a bomb, an attack or a '
              'claim.')},
    {'id': '2026-12-28ad', 'at': '2026-12-28T16:44:00+00:00',
     'until': '2026-12-28T16:49:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['pakistan'],
     'moved': {},
     'what': ('A mine blast, a crash or a fire in Pakistan is not an attack. Gunmen who kill count as one. A claim by a Baloch '
              'armed group stops at L3.')},
    {'id': '2026-12-28ae', 'at': '2026-12-28T18:19:00+00:00',
     'until': '2026-12-28T18:21:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['burkina_faso', 'mali', 'niger', 'drc', 'mozambique', 'afghanistan', 'philippines'],
     'moves': 'down', 'moved': {},
     'what': ('Militants whom the army killed do not count as an attack on the country. An attack that kills civilians or '
              'soldiers still counts.')},
    {'id': '2026-12-28af', 'at': '2026-12-28T18:19:00+00:00',
     'until': '2026-12-28T18:21:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['pakistan'],
     'moves': 'up', 'sets': [4], 'moved': {},
     'what': 'An attack that kills ten or more people in north-west Pakistan is L4 when two outlets report it.'},
]

# Dec 28 2026: the site owner's rule for a country at war (war_floor.py). It rests at L3, and Russia follows Ukraine at L4.
RULES += [
    {'id': '2026-12-28wm', 'at': '2026-12-28T16:44:00+00:00',
     'until': '2026-12-28T16:47:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['mali'],
     'moves': 'up', 'sets': [3], 'rests': True,
     'what': 'Mali rests at L3 while its war goes on. L2 needs a lasting peace and then 30 days with no confirmed attack.'},
    {'id': '2026-12-28wa', 'at': '2026-12-28T18:09:00+00:00',
     'until': '2026-12-28T18:11:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['burkina_faso', 'niger', 'drc', 'mozambique', 'somalia', 'pakistan', 'afghanistan'],
     'moves': 'up', 'sets': [3], 'rests': True,
     'what': ('These countries rest at L3 while their wars go on. L2 needs a lasting peace and then 30 days with no confirmed '
              'attack.')},
    {'id': '2026-12-28wb', 'at': '2026-12-28T18:12:00+00:00',
     'until': '2026-12-28T18:16:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['yemen', 'saudi_arabia', 'israel', 'lebanon', 'iran'],
     'moves': 'up', 'sets': [3], 'rests': True,
     'what': ('These countries rest at L3 while their wars go on. L2 needs a lasting peace and then 30 days with no confirmed '
              'attack.')},
    {'id': '2026-12-28wr', 'at': '2026-12-28T18:08:00+00:00',
     'until': '2026-12-28T18:10:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['russia'],
     'moves': 'up', 'sets': [4], 'rests': True,
     'what': 'Russia stays at L4 while its war on Ukraine goes on. It follows Ukraine\u2019s truce rule.'},
    {'id': '2026-12-28wg', 'at': '2026-12-28T18:09:00+00:00',
     'until': '2026-12-28T18:16:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['yemen', 'pakistan', 'afghanistan'],
     'moves': 'up', 'sets': [4, 5],
     'what': ('Two outlets that report a city in Yemen changed hands, or Pakistani ground forces inside Afghanistan, hold the '
              'country at L4. L5 needs a second kind of support.')},
    {'id': '2026-12-28wt', 'at': '2026-12-28T18:09:00+00:00',
     'until': '2026-12-28T18:11:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['somalia'],
     'moves': 'down', 'moved': {},
     'what': 'An al-Shabaab attack is L4 when ten or more people are killed, and L3 below that.'},
]

# Dec 28 2026: talk is not an act, and old stories stay out.
RULES += [
    {'id': '2026-12-28so', 'at': '2026-12-28T19:44:00+00:00',
     'until': '2026-12-28T19:47:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['somalia'],
     'moves': 'down', 'moved': {'somalia': [4, 3]},
     'what': ('Talk about Somaliland stops at L3 for Somalia. L4 needs an act that two outlets report as done, such as a new '
              'recognition or a foreign base. Somalia fell from L4 to L3 when this went live.')},
    {'id': '2026-12-28ph', 'at': '2026-12-28T19:25:00+00:00',
     'until': '2026-12-28T19:27:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['philippines'],
     'moves': 'down', 'moved': {'philippines': [3, 2]},
     'what': ('Old Manila Standard stories that Google News gives a new date are left out. The Philippines fell from L3 to L2 '
              'when this went live.')},
    {'id': '2026-12-28ld', 'at': '2026-12-28T19:42:00+00:00',
     'until': '2026-12-28T19:45:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['lebanon'],
     'moves': 'down',
     'what': 'A headline that denies a strike in Lebanon no longer counts as a report of a strike.'},
    {'id': '2026-12-28co', 'at': '2026-12-28T19:48:00+00:00',
     'until': '2026-12-28T19:50:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['colombia'],
     'moves': 'down',
     'what': 'A follow-up to an old attack on Colombia\u2019s president is not a new attack.'},
]

# Dec 31 2026: bodies that come back are not a new attack (handover.py, syria_flashpoints.py 1.3.0).
# 'at' and 'until' are set to the real times after the merge.
RULES += [
    {'id': '2026-12-31sy', 'at': '2026-12-31T16:00:00+00:00',
     'until': '2027-01-02T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['syria'], 'moves': 'down', 'moved': {'syria': [4, 3]},
     'what': ('Syria went to L4 on Dec 30 because it received the bodies of six men. Israel killed them on Dec 4. The return of '
              'bodies, or a funeral, no longer counts as a new attack in Syria. An Israeli strike inside Lebanon no longer '
              'counts for Syria\u2019s border when Syrians are hurt in it. A strike on ISIS is not an attack by ISIS.')},
]

# Dec 31 2026: Ethiopia joins the levels (Africa: ethiopia_hold.py, ethiopia_words.py, rhetoric_tracker_ethiopia.py;
# this server: military_tracker.py 3.30.0). The site owner's rules.
RULES += [
    {'id': '2026-12-31et', 'at': '2026-12-31T20:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['ethiopia'],
     'what': ('Ethiopia now has a level. It rests at L3 while the war in Tigray or the war in Amhara goes on. L4 and L5 need two outlets and end '
              'seven days after the newest confirmed event. L4: one attack kills 10 or more civilians; an attack across a border does harm; a strike '
              'hits Addis Ababa, a main airport or the way to Djibouti; another town of note changes hands; or an event that is not on this list has a '
              'real effect outside Ethiopia. L5: its army and the army of Sudan or Eritrea fight each other; an armed group takes Addis Ababa or the '
              'capital of a region; the government is forced out; or a foreign army strikes the Nile dam or enters the war. L2: a peace in both wars '
              'and 30 days with no major attack. L1: L2 for 90 days, and embassies open again with Eritrea and Sudan. What one fighting side claims '
              'sets no level. A rise in threats can lift the level to L3 and no higher.')},
    {'id': '2026-12-31eu', 'at': '2026-12-31T20:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['wheels', 'world'],
     'countries': ['ethiopia'], 'moves': 'up',
     'what': ('Ethiopia joins the US, China, Russia and Turkey wheels. These lines stay at L3 at most: a sale, a visit or a warning is not an act of war.')},
    {'id': '2026-12-31ev', 'at': '2026-12-31T20:00:00+00:00',
     'until': '2027-01-04T06:00:00+00:00', 'scope': ['pressure'],
     'countries': ['ethiopia'], 'moves': 'up',
     'what': ('Ethiopia\u2019s landing card now counts the words that headlines about this war use, and its military card reads two news feeds for the '
              'first time. The old words matched none of 79 stories. Both feed the pressure score, so the score can rise once with no new event.')},
]

# Jan 1 2027: Nicaragua joins the levels (Americas: nicaragua_hold.py, nicaragua_watch.py, rhetoric_tracker_nicaragua.py;
# this server: military_tracker.py 3.31.0). The site owner's rules of Dec 31 2026.
RULES += [
    {'id': '2027-01-01ni', 'at': '2027-01-01T18:00:00+00:00',
     'until': '2027-01-05T06:00:00+00:00', 'scope': ['levels', 'pressure', 'wheels', 'world'],
     'countries': ['nicaragua'],
     'what': ('Nicaragua now has a level. It rests at L2 while the US emergency measures and tariffs stand and it is not settled who rules after Daniel Ortega. '
              'Each rule needs two outlets and ends seven days after the newest report. L3: a US official threatens force there by name; the army refuses or two people '
              'claim power; army commanders are arrested; protests in several towns; Russia or China sends combat forces; a court or the police tie an attack on exiles to '
              'Managua; or the US ends the trade agreement. L4: a US strike, raid or seizure on its soil; armed units shoot at each other over power; a crackdown kills 10 or '
              'more; a deadly clash with a neighbor; 10,000 people flee in a week; or an event that is not on this list has a real effect outside Nicaragua. L5: the government '
              'is forced out; US troops stay; armed units fight in several places; or violence kills 100 or more. L1: the US measures end, the prisoners are free, and 30 quiet '
              'days pass. If Ortega dies and Rosario Murillo takes over quietly, the level stays at L2. A US strike counts from its own day: L4 for 7 days, then L3 to day 30.')},
    {'id': '2027-01-01nj', 'at': '2027-01-01T18:00:00+00:00',
     'until': '2027-01-05T06:00:00+00:00', 'scope': ['wheels', 'world'],
     'countries': ['nicaragua'], 'moves': 'up',
     'what': ('Nicaragua joins the US, China and Russia wheels. Lines to Honduras and Venezuela stay dark until something real happens: busy news alone never lights them.')},
    {'id': '2027-01-01nk', 'at': '2027-01-01T18:00:00+00:00',
     'until': '2027-01-05T06:00:00+00:00', 'scope': ['pressure'],
     'countries': ['nicaragua'], 'moves': 'up',
     'what': ('Nicaragua has a landing card and a small military card for the first time. Both feed the pressure score, so the score starts from nothing.')},
]

# Jan 1 2027: a confirmed L4 stays for 48 hours in every country at war (war_floor.py 1.3.0 and l4_memory.py on three servers).
# The memory starts empty, so no level moves on the day that it goes live.
RULES += [
    {'id': '2027-01-01wm', 'at': '2027-01-01T18:00:00+00:00',
     'until': '2027-01-03T06:00:00+00:00', 'scope': ['levels', 'world'],
     'countries': ['afghanistan', 'burkina_faso', 'drc', 'iran', 'israel', 'lebanon', 'mali', 'mozambique', 'niger', 'pakistan', 'saudi_arabia', 'somalia', 'yemen'],
     'moves': 'up', 'sets': [4], 'rests': True,
     'what': ('In a country at war, L4 now stays for up to 48 hours when a scan loses the story behind it. This holds for an attack that killed 10 or more, or '
              'another act that the country\u2019s own rule counts for L4, on two outlets. It ends at once when two outlets correct the report or report a peace, '
              'and when the country\u2019s own rule for L4 changes. Before, only Mali had this.')},
]

# Dec 28 2026: events that bring L4 or L5.
RULES += [
    {'id': '2026-12-28lo', 'at': '2026-12-28T19:48:00+00:00',
     'until': '2026-12-28T20:19:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['lebanon'],
     'moves': 'up', 'sets': [4, 5],
     'what': ('Two outlets that report the killing of a senior official or a listed leader bring Lebanon to L5. A failed '
              'attempt, or a plot that the state confirms, is L4.')},
    {'id': '2026-12-28iq', 'at': '2026-12-28T19:44:00+00:00',
     'until': '2026-12-28T19:48:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['iraq'],
     'sets': [3, 4],
     'what': ('A foreign strike in Iraq is read by Baghdad\u2019s approval alone. The approval of the US Congress or the UN no '
              'longer counts as Baghdad\u2019s.')},
    {'id': '2026-12-28s5', 'at': '2026-12-28T19:43:00+00:00',
     'until': '2026-12-28T19:45:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['saudi_arabia'],
     'moves': 'up', 'sets': [5],
     'what': ('Saudi Arabia can reach L5 when two outlets report an event such as an Iranian attack with deaths or damage, most '
              'oil exports stopped for more than a day, or 50 or more people killed in one attack.')},
    {'id': '2026-12-28a5', 'at': '2026-12-28T19:25:00+00:00',
     'until': '2026-12-28T19:27:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['afghanistan'],
     'moves': 'up', 'sets': [5],
     'what': ('Afghanistan can reach L5 when two outlets report that Pakistani forces took a city or a province, that the '
              'Taliban lost Kabul, or that Taliban factions fight each other in Kabul or Kandahar.')},
    {'id': '2026-12-28c5', 'at': '2026-12-28T19:45:00+00:00',
     'until': '2026-12-28T19:47:00+00:00', 'scope': ['levels', 'wheels', 'world'],
     'countries': ['colombia'],
     'moves': 'up', 'sets': [4, 5],
     'what': ('Colombia can reach L5 when two outlets report an event such as a second US strike without Bogot\u00e1\u2019s '
              'approval, a war with Venezuela, armed groups that hold a departmental capital for three days, or a coup.')},
]

# Go-live times read from the deploy logs (Dec 26 2026). These rules were written
# before their pull requests were merged, so their windows ran to January 2. Until
# then no level move anywhere could have counted as news. All five backends were
# running them by 16:05 UTC on Dec 26. The lines above stay as written; when a
# rule's real time is known, add its id here.
_SEEN_LIVE = {
    ('2026-12-26T15:16:00+00:00', '2026-12-26T16:10:00+00:00'): (
        '2026-12-24k 2026-12-24m 2026-12-24n 2026-12-24o 2026-12-24p 2026-12-24q 2026-12-24r 2026-12-24s '
        '2026-12-24t 2026-12-24u 2026-12-24v 2026-12-26a 2026-12-26b 2026-12-26s 2026-12-26t 2026-12-26u 2026-12-26v'),
    # Colombia: the Americas backend restarted at 17:17 UTC and its first scan ended at 17:29 UTC.
    ('2026-12-26T17:16:00+00:00', '2026-12-26T17:45:00+00:00'): '2026-12-26w',
    # Year-end lists and Vietnam: the five backends restarted between 17:36 and 17:38 UTC.
    ('2026-12-26T17:35:00+00:00', '2026-12-26T17:45:00+00:00'): '2026-12-26x 2026-12-26y',
    # A neighbor's attack does not count: the Africa backend restarted at 19:25 UTC, first scans 19:29 to 19:35 UTC.
    ('2026-12-26T19:24:00+00:00', '2026-12-26T19:45:00+00:00'): '2026-12-26z',
    # Nigeria: the Africa backend restarted at 15:33 UTC, the first scan ended at 15:45 UTC (L3), and the global read follows by 19:45 UTC.
    ('2026-12-27T15:33:00+00:00', '2026-12-27T19:45:00+00:00'): '2026-12-26ng 2026-12-26nh',
    # Nigeria's military card and landing card feed a score that is read twice a day.
    ('2026-12-27T15:33:00+00:00', '2026-12-28T06:00:00+00:00'): '2026-12-26ni',
    # South Africa: the Africa backend restarted at 16:59 UTC, the first scan ended at 17:12 UTC (L2), and the global read follows by 21:15 UTC.
    ('2026-12-27T16:58:00+00:00', '2026-12-27T21:15:00+00:00'): '2026-12-27za 2026-12-27zb',
    # Its military card and landing card feed a score that is read twice a day.
    ('2026-12-27T16:58:00+00:00', '2026-12-28T06:00:00+00:00'): '2026-12-27zc',
    # A confirmed attack holds the level: the Africa backend restarted at 21:53 UTC, Mali read L4 at 21:59 UTC.
    ('2026-12-26T21:52:00+00:00', '2026-12-26T22:10:00+00:00'): '2026-12-26zc',
    # Read on Dec 28 from the deploy logs and the scan logs. Each window runs from the restart to the first scan after it.
    # Qatar and Saudi Arabia: restart 19:23 UTC, first scans 19:32 and 19:37 UTC.
    ('2026-12-26T19:23:00+00:00', '2026-12-26T19:45:00+00:00'): '2026-12-26z1',
    # Moldova: the Europe backend restarted at 19:26 UTC, first scan 20:02 UTC.
    ('2026-12-26T19:25:00+00:00', '2026-12-26T20:05:00+00:00'): '2026-12-26z2',
    # Haiti and El Salvador: the Americas backend restarted at 20:44 UTC, first scans 20:54 and 20:55 UTC.
    ('2026-12-26T20:43:00+00:00', '2026-12-26T21:00:00+00:00'): '2026-12-26zh',
    # Syria: three changes, live at 21:01, 21:25 and 21:54 UTC, first scans 21:12, 21:45 and 22:07 UTC.
    ('2026-12-26T20:59:00+00:00', '2026-12-26T21:15:00+00:00'): '2026-12-26z4',
    ('2026-12-26T21:24:00+00:00', '2026-12-26T21:50:00+00:00'): '2026-12-26z5',
    ('2026-12-26T21:53:00+00:00', '2026-12-26T22:10:00+00:00'): '2026-12-26z6',
    # Brazil: the Americas backend restarted at 21:12 UTC, and again with fixes at 21:21 UTC, scan 21:36 UTC.
    ('2026-12-26T21:11:00+00:00', '2026-12-26T21:40:00+00:00'): '2026-12-26zb',
    # The silent armed-group lines: the Middle East and Asia backends restarted between 20:51 and 20:53 UTC.
    ('2026-12-26T20:50:00+00:00', '2026-12-26T21:15:00+00:00'): '2026-12-26z3',
    # Colombia's military card feeds a score that is read twice a day. Live at 21:49 UTC.
    ('2026-12-26T21:48:00+00:00', '2026-12-27T06:00:00+00:00'): '2026-12-26zm',
    # Nigeria's L2 and L5: the Africa backend restarted at 16:03 UTC, first scan 16:14 UTC.
    ('2026-12-27T16:02:00+00:00', '2026-12-27T16:20:00+00:00'): '2026-12-27na',
    # South Africa's ripple rule: the Africa backend restarted at 17:27 UTC, first scan 17:40 UTC.
    ('2026-12-27T17:26:00+00:00', '2026-12-27T17:45:00+00:00'): '2026-12-27zd',
    # Iraq: live at 18:27 UTC, corrected at 19:26 UTC, scan 19:43 UTC.
    ('2026-12-27T18:26:00+00:00', '2026-12-27T19:45:00+00:00'): '2026-12-27ia 2026-12-27ib 2026-12-27ic 2026-12-27id',
    # Kuwait: live at 18:34 UTC, corrected at 19:26 UTC. Its level is in the record saved at 19:38 UTC.
    ('2026-12-27T18:33:00+00:00', '2026-12-27T19:45:00+00:00'): '2026-12-27ka 2026-12-27kb',
    # Its military card feeds a score that is read twice a day.
    ('2026-12-27T18:33:00+00:00', '2026-12-28T06:00:00+00:00'): '2026-12-27kc',
    # A leader's exit: the five backends restarted between 18:29 and 18:30 UTC. The lines above say 04:00 UTC on Dec 28.
    # With that time, a rise on Dec 28 in 16 countries, Russia, China and Iran among them, could not count as news.
    ('2026-12-27T18:28:00+00:00', '2026-12-27T19:10:00+00:00'): '2026-12-27le 2026-12-27lf 2026-12-27lg 2026-12-27lh',
}
for (_start, _end), _ids in _SEEN_LIVE.items():
    for _rule in RULES:
        if _rule['id'] in _ids.split():
            _rule.update(at=_start, until=_end)


def made_by(ids, country, was, now):
    """True when one of these rules made this very move (its 'moved' field)."""
    return any(r['id'] in ids and (r.get('moved') or {}).get(country) == [was, now] for r in RULES)


def event_read(rule_id, start, end):
    """The event that the rule was written to read, when it happened after `start` and up to `end`."""
    a, b = _when(start), _when(end)
    event = next((r.get('event') for r in RULES if r['id'] == rule_id), None)
    return event if event and a and b and a < _when(event['at']) <= b else None
