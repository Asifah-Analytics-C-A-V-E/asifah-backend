"""
iraq_launch.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 27 December 2026

AN ATTACK FROM IRAQ ON ANOTHER COUNTRY: ITS LINES AND ITS MEANING

iraq_hold.py finds the event and sets Iraq's level. This file does the rest:

  1. LINES. Every line that the attack touches is lit: Iran to Iraq, Iran to the target
     country, and, when a US site is the target, the US to Iraq and the US to the target.
     One outlet lights a line at L2. Two outlets make it L3. Two outlets that report
     damage, injuries or deaths make it L4. A line never lifts a country's own level.
     All lines go under one key, which spoke_wheel_reader.py reads beside each country's
     own line. The stronger one shows, so no tracker overwrites another.
  2. KUWAIT. It has no tracker of its own yet, so its own two lines, from Iran and from the
     US, are written here. They also read Iran's own attacks on Kuwait. Those never touch
     Iraq's level. TO HAND OVER: when Kuwait gets a tracker, delete kuwait_lines() and its
     loop in run(), let the tracker write spoke:iran:kuwait and spoke:us:kuwait, and let it
     read launches from Iraq in iraq:launch_story.
  3. MEANING. Page text for Iraq, Iran, the US lines, Kuwait and the regional summary.
     "Reported" is what outlets report, with a source. "Means" is the site's own analysis.
     "Watch" is a list of what to watch. No statement is written for any government: an
     answer from Kuwait shows only as the headline that reports it.

Two free news searches on Kuwait feed this file and iraq_hold.py. They never reach the
tracker's own lanes. No AI call.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re
from datetime import datetime, timezone

import iraq_hold as _H

__version__ = '1.0.0'
LINES_KEY = 'wheel:event_lines'
STORY_KEY = 'iraq:launch_story'
LINE_TTL = 30 * 3600
SOURCE = 'iraq_launch ' + __version__
SEARCHES = (
    ('https://news.google.com/rss/search?q=Kuwait+(drone+OR+missile+OR+attack)+(Iraq+OR+Iran)+when:7d&hl=en&gl=US&ceid=US:en', 1.0),
    ('https://news.google.com/rss/search?q=%D8%A7%D9%84%D9%83%D9%88%D9%8A%D8%AA+(%D9%85%D8%B3%D9%8A%D8%B1%D8%A7%D8%AA+OR+%D9%87%D8%AC%D9%88%D9%85+OR+%D8%B5%D9%88%D8%A7%D8%B1%D9%8A%D8%AE)+when:7d&hl=ar&gl=KW&ceid=KW:ar', 1.0),
)
NAME = dict(_H.PLACE_NAMES, other='another country')
_WORDS = ('Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten')
GULF = ('kuwait', 'saudi_arabia', 'bahrain', 'qatar', 'uae')
_GROUPS = ((re.compile(_H._KH, re.I), 'Kataib Hizballah'), (re.compile(r"\bnujaba\b|النجباء", re.I), 'the Nujaba movement'), (re.compile(r"\basa['\u2019]?ib\b|عصائب", re.I), 'Asaib Ahl al-Haq'),
           (re.compile(r"\bislamic resistance in iraq\b|المقاومة الإسلامية في العراق", re.I), 'the Islamic Resistance in Iraq'))
_CLAIM = re.compile(r"\bclaim\w*|\bsays? it\b|تتبن\w*|تبن\w*|مسؤولي", re.I)
_WHY_IRAN = 'Iran backs militias in Iraq, and coordination is the standing assumption. An attack by one of them counts as pressure from Iran\u2019s side, not as proof of an order.'
_WHY_US = {
    'iraq': 'Militias in Iraq answer to Iran more than to Baghdad. An attack from Iraq on US forces draws both governments into the wider conflict.',
    'kuwait': 'Kuwait hosts large US bases, among them Camp Arifjan and Ali Al Salem. That makes Kuwait a target when Iran or its partners want to hit US forces.',
}


def _cap(t):
    return t[:1].upper() + t[1:]


def _where(e):
    return ('a US site in ' if e.get('us') else 'targets in ') + NAME[e['place']] if e['place'] != 'other' else 'another country'


def _who(e):
    """Who did it, as the reports have it: (name, True when the group itself claims it)."""
    titles = [i.get('title', '') for i in e.get('items') or []]
    for rx, name in _GROUPS:
        named = [t for t in titles if rx.search(t)]
        if named:
            return name, any(_CLAIM.search(t) for t in named)
    return 'a militia in Iraq', False


def _cite(item):
    return '\u201c%s\u201d (%s)' % (item.get('title', '').rstrip('.'), item.get('outlet', '')) if item else ''


def _count(n):
    return 'One outlet reports' if n == 1 else '%s outlets report' % (_WORDS[n] if n < len(_WORDS) else n)


def _did(e):
    who, claims = _who(e)
    return ('%s says that it attacked %s from Iraq' if claims else 'Reports say that %s attacked %s from Iraq') % (_cap(who) if claims else who, _where(e))


def _line(hub, country, e, plain, why, now, node_class):
    item = e['item']
    return {'ts': now.isoformat(), 'hub': hub, 'country': country, 'spoke': country, 'node_class': node_class, 'relationship': node_class, 'level': e['level'], 'items': e['outlets'],
            'lean': 'pressure', 'track': 'pressure', 'plain': plain, 'why': why, 'signal_url': item['url'], 'top_signal': '%s: "%s" (%s)' % (_cap(NAME.get(country, country.title())), item['title'], item['outlet']),
            'evidence': [{k: i.get(k, '') for k in ('title', 'outlet', 'url', 'published')} for i in e.get('items') or []], 'source': SOURCE, 'event': 'attack_from_iraq',
            'trajectory': {'direction': 'expanding', 'level': e['level'], 'confidence': 'corroborated' if e['outlets'] >= 2 else 'reported'}}


def lines(info, now=None):
    """{'iran:kuwait': payload, ...}: every line that this week's attacks from Iraq touch."""
    now, out = now or datetime.now(timezone.utc), {}

    def put(hub, country, e, plain, why, node_class):
        key = '%s:%s' % (hub, country)
        if key not in out or out[key]['level'] < e['level']:
            out[key] = _line(hub, country, e, plain, why, now, node_class)

    for e in sorted((info or {}).get('launches') or [], key=lambda x: -x['level']):
        did, place = _did(e), e['place']
        harm = ' Damage, injuries or deaths are reported.' if e.get('harm') else ''
        put('iran', 'iraq', e, 'Iran-backed militias use Iraq to attack another country. %s.%s' % (did, harm), _WHY_IRAN, 'proxy')
        if place != 'other':
            put('iran', place, e, 'Pressure on %s from Iran\u2019s side came through Iraq. %s.%s' % (NAME[place], did, harm), _WHY_IRAN, 'adversary' if place == 'israel' else 'friction')
        if e.get('us'):
            put('us', 'iraq', e, 'Iraq is a launch site against US forces. %s.%s' % (did, harm), _WHY_US['iraq'], 'contested_partner')
            if place != 'other':
                put('us', place, e, 'US forces in %s are a target. %s.%s' % (NAME[place], did, harm),
                    _WHY_US.get(place) or 'US forces in %s are within reach of militias in Iraq, so an attack there draws the US and the host country in together.' % NAME[place], 'base_host')
    return out


def kuwait_lines(info, articles, now=None):
    """Kuwait's own two lines. They read Iran's own attacks and the ordinary US news."""
    now, out = now or datetime.now(timezone.utc), {}
    hit = ((info or {}).get('iran_hits') or {}).get('kuwait')
    if hit:
        out['iran:kuwait'] = dict(_line('iran', 'kuwait', hit, 'Iran itself attacks targets in Kuwait. %s it.' % _count(hit['outlets']), 'Kuwait hosts large US bases within reach of Iran, so Iran\u2019s fight with the US lands on Kuwaiti soil.', now, 'friction'), event='attack_from_iran')
    else:
        out['iran:kuwait'] = {'ts': now.isoformat(), 'hub': 'iran', 'country': 'kuwait', 'spoke': 'kuwait', 'node_class': 'friction', 'relationship': 'friction', 'level': 0, 'items': 0, 'lean': '', 'plain': '',
                              'why': 'Kuwait hosts large US bases within reach of Iran, so Iran\u2019s fight with the US can land on Kuwaiti soil.', 'signal_url': '', 'evidence': [], 'source': SOURCE,
                              'top_signal': 'Kuwait: no two outlets report an attack by Iran in the last seven days.', 'trajectory': {'direction': 'holding', 'level': 0, 'confidence': 'no_evidence'}}
    try:
        import us_spokes
        p = us_spokes.build('kuwait', articles, node_class='base_host', why=_WHY_US['kuwait'], source=SOURCE, now=now)
        if p['level'] > 3:                      # L4 on this line needs reported damage, and lines() gives that
            p.update(level=3, trajectory=dict(p['trajectory'], level=3))
        if hit and hit.get('us') and hit['level'] >= p['level']:
            p = dict(_line('us', 'kuwait', hit, 'US forces in Kuwait are a target of Iran. %s an attack.' % _count(hit['outlets']), _WHY_US['kuwait'], now, 'base_host'), event='attack_from_iran')
        out['us:kuwait'] = p
    except Exception as err:
        print('[Iraq Launch] US line to Kuwait skipped: %s' % str(err)[:100])
    return out


# ── What it means ───────────────────────────────────────────────────────
def story(info, now=None):
    """Page text for the strongest attack that two outlets report, or None."""
    now = now or datetime.now(timezone.utc)
    events = [e for e in (info or {}).get('launches') or [] if e['level'] >= 3]
    if not events:
        return None
    e = events[0]
    who, claims = _who(e)
    place, name, us, harm = e['place'], NAME[e['place']], e.get('us'), e.get('harm')
    group = who if who != 'a militia in Iraq' else 'the militia'
    day = _H._day(_H._ts(e['since']))
    damage = ('Two or more outlets report damage, injuries or deaths: %s.' % _cite(harm)) if harm else 'No two outlets report damage, injuries or deaths.'
    strike = next((x for x in (info or {}).get('events') or [] if x['id'] == 'strike'), None)
    before = ' A foreign strike in Iraq was reported first, on %s.' % _H._day(_H._ts(strike['since'])) if strike and _H._ts(strike['since']) < _H._ts(e['since']) else ''
    own = ((info or {}).get('iran_hits') or {}).get(place)
    also = ' In the same week, Iran itself is reported to have attacked %s: %s.' % (name, _cite(own['item'])) if own else ''
    doubt = ' That a US site was the target is the group\u2019s own claim.' if us and claims else ''
    lead = '%s.%s %s the attack, first on %s. %s%s%s' % (_did(e), doubt, _count(e['outlets']), day, damage, before, also)
    answer = '%s\u2019s answer, as reported: %s.' % (_cap(name), _cite(e['answer'])) if e.get('answer') else 'The scan found no headline with an answer from the government of %s.' % name

    in_iraq = 'Inside Iraq, the question is who decides on war. An armed group acted across a border, and the elected government has to answer for it. If Baghdad acts against the group, it risks a fight at home. If it does not, its neighbors will doubt that it controls its own territory.'
    iran = ('Iran backs %s, and this site assumes that Iran coordinates such groups. An attack by a partner puts pressure on the US with no launch from Iran\u2019s own soil. The US and Iran agreed a ceasefire in April 2026, and it broke down in July. '
            'A new truce would last only if the partners in Iraq keep to it too.' % (group if group != 'the militia' else 'militias in Iraq'))
    if us:
        forces = ('US forces in %s now have to watch Iraq as well as Iran. That ties down air defenses, which are also needed elsewhere. In Iraq, the US embassy and other US sites are within reach of the same groups. A US answer inside Iraq would raise the pressure on Baghdad again.' % name)
    else:
        forces = 'No report names a US site as the target. US forces in the region are still within reach of the same weapons, so a wider campaign can draw them in.'
    if place == 'kuwait':
        host = 'Kuwait has to protect its territory without a new conflict with Iraq, which invaded it in 1990. Its options run from pressure on Baghdad to tighter borders and closer air defense work with its partners.'
    elif place == 'other':
        host = 'The target country has to protect its territory and decide how hard to press Baghdad.'
    else:
        host = '%s has to protect its territory and decide how hard to press Baghdad. A military answer would open a new front.' % _cap(name)
    if place in GULF:
        gulf = 'For the Gulf states, the threat now comes from the north as well as from Iran. Iraq sends most of its oil out through the Gulf, and Kuwait sends all of it that way. Higher risk there first raises the cost of insurance and shipping, and then the price of oil.'
    else:
        gulf = 'For the Gulf states, the attack shows that groups in Iraq can reach their neighbors. Most of Iraq\u2019s oil leaves through the Gulf, so a wider fight can raise the price of oil.'
    watch = ['A second attack from Iraq, on %s or on another neighbor.' % name,
             'More reports of damage or deaths, or a higher count.' if harm else 'Reports of damage, injuries or deaths. Two outlets would make this attack an L4 event for Iraq.',
             'Baghdad: arrests, or silence, after the attack.',
             'Changes in US air defense or troop numbers in %s, or US strikes in Iraq.' % name if us else 'Moves of US forces in the region.',
             '%s: its next step with Baghdad, its borders and its air defense.' % _cap(name),
             'Iran: praise for the attack, or distance from it.']
    means = [{'who': 'In Iraq', 'text': in_iraq}, {'who': 'Iran and its partners', 'text': iran}, {'who': 'US forces', 'text': forces}, {'who': _cap(name), 'text': host + ' ' + answer}, {'who': 'The Gulf and oil', 'text': gulf}]
    top = 'An attack from Iraq on %s ties two crises together: the fight between Iran and the US, and Baghdad\u2019s struggle with its own militias.' % name
    level = 'L%d' % e['level']
    return {
        'version': __version__, 'ts': now.isoformat(), 'place': place, 'place_name': name, 'level': e['level'], 'us': bool(us), 'harm': bool(harm), 'since': e['since'], 'last': e['last'],
        'item': e['item'], 'harm_item': harm, 'answer': e.get('answer'), 'outlets': e['outlets'],
        'iraq': {'headline': top, 'reported': lead, 'means': means, 'watch': watch,
                 'level': 'By itself this attack puts Iraq at %s%s.' % (level, '' if harm else ', because no damage or deaths are confirmed')},
        'iran': {'headline': 'A partner of Iran attacked %s from Iraq.' % name, 'reported': lead, 'means': [means[1]],
                 'level': 'Iran\u2019s lines to Iraq and to %s are lit. The attack does not raise Iran\u2019s own level.' % name},
        'kuwait' if place == 'kuwait' else 'target': {
            'headline': '%s is a target in the conflict between Iran and the US.' % _cap(name), 'reported': lead, 'means': [means[3], means[2], means[4]], 'watch': [watch[0], watch[4], watch[3]],
            'level': '%s has no level of its own on this site yet. The attack counts for Iraq.' % _cap(name) if place == 'kuwait' else 'The attack counts for Iraq. It does not raise the level of %s.' % name},
        'region': '%s %s. %s For the region, it puts %s at risk from the north as well as from Iran, and it tests whether Baghdad can stop the next launch.' % (
            top, _did(e), damage, ('US bases in %s' % name) if us else name),
    }


def run(info, articles, redis_get, redis_set, now=None):
    """Save the lines and the text. Never raises: a line must not stop a scan."""
    try:
        now = now or datetime.now(timezone.utc)
        event = lines(info, now)
        for key, p in kuwait_lines(info, articles, now).items():
            both = event.get(key)
            if both and p.get('event') == 'attack_from_iran':        # hit from two sides in one week
                both['plain'] = 'Kuwait is hit from two sides: by Iran itself and by a militia in Iraq. ' + both['plain'].split('. ', 1)[1]
                both['evidence'] = (both['evidence'][:2] + p['evidence'][:2])
            if both and both['level'] >= p['level']:
                p = dict(both)
            was = redis_get('spoke:' + key)
            was = was.get('level') if isinstance(was, dict) else None
            if isinstance(was, (int, float)) and isinstance(p.get('trajectory'), dict):
                p['trajectory']['direction'] = 'expanding' if p['level'] > was else 'contracting' if p['level'] < was else 'holding'
            redis_set('spoke:' + key, p, ttl=LINE_TTL)
        redis_set(LINES_KEY, event, ttl=LINE_TTL)
        text = story(info, now)
        redis_set(STORY_KEY, text or {'ts': now.isoformat(), 'none': True}, ttl=LINE_TTL)
        print('[Iraq Launch] %s. Lines: %s' % ('%s L%d, %d outlets' % (text['place'], text['level'], text['outlets']) if text else 'no attack on another country with two outlets',
                                               ', '.join('%s L%d' % (k, v['level']) for k, v in sorted(event.items())) or 'none'))
        return text
    except Exception as e:
        print('[Iraq Launch] skipped: %s' % str(e)[:140])
        return None
