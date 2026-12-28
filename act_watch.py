"""
act_watch.py -- Asifah Analytics -- SHARED MODULE (the same file on every backend that has it)
v1.0.0 -- 28 December 2026

AN ACT, TOLD AS DONE, ON TWO OUTLETS.

Some levels need an act: L4 for Somaliland, and L5 for Afghanistan, Saudi Arabia and Colombia. The
country's own file says which acts count and how a headline names them. This file holds the part
that is the same for all:

  told_as_done(headline)  False for a plan, a threat, a warning, a question, a denial, a failed try,
                          a drill, a film, an opinion, an anniversary or an older year, and for one
                          side's claim. A country's rule can trust one speaker: when Saudi Arabia
                          itself says that its exports stopped, that is a report of its own loss.
  watch(...)              Two or more outlets report the act in the last 72 hours. The act then
                          counts for 7 days after the newest such report. A rule with hours needs
                          reports that far apart ("for more than a day"), or two headlines that say
                          it. When two outlets report that it ended, it stops at once.

Only the headline is read. Social posts never count. No fetch, no AI call. One small Redis record
per country: act_watch:<country>. On any error nothing counts, and the tracker's own level stands.
"""

import re
import unicodedata
from datetime import datetime, timedelta, timezone

__version__ = '1.0.0'

WINDOW_HOURS = 72
KEEP_DAYS = 7
RECORD_TTL = 60 * 86400
KEY = 'act_watch:%s'


def _c(p):
    return re.compile(p, re.I)


def flat(title):
    """One line, plain quotes, no accents. Capitals stay, because "US" is a country and "us" is not."""
    t = unicodedata.normalize('NFKD', str(title or ''))
    t = ''.join(ch for ch in t if not unicodedata.combining(ch))
    for a, b in (('\u2018', "'"), ('\u2019', "'"), ('\u201c', '"'), ('\u201d', '"'), ('\u2013', '-'), ('\u2014', '-'), ('\u2011', '-')):
        t = t.replace(a, b)
    return ' '.join(t.split())


# The whole headline is no report of an act now.
_NO_REPORT = _c(
    r"\?|^\W*(?:how|why|what|who|whose|where|could|should|would|will|can|is|are|does|do|did|inside|explain\w*|explained|analysis|opinion|editorial|column|comment|commentary|podcast|interview|watch|review|"
    r"fact[- ]?check|timeline|remembering|looking back)\b|"
    r"\b(?:explainer|op-ed|scenario\w*|hypothetical\w*|imagin\w+|fiction\w*|novel|films?|movies?|documentary|(?:tv|drama|web) series|video ?games?|museum|"
    r"drills?|exercis\w+|simulat\w+|war ?games?|rehears\w+|fake|hoax\w*|rumou?r\w*|misinformation|disinformation|false(?:ly)?|debunk\w*|ai-generated|deepfake\w*|"
    r"cricket|football|soccer|tournament|championship|cup final|olympic\w*|"
    r"anniversar\w+|commemorat\w+|look(?:s|ing)? back|flashback|history of|on this day|"
    r"(?:years?|months|decades?) (?:ago|after|since|on|later|earlier|before)|(?:a|one) year (?:of|into|from)|\d+(?:st|nd|rd|th) (?:year|anniversary)|last year|"
    r"must|need(?:s|ed)? to|ought|(?:19\d\d|20[01]\d|202[0-5]))\b")
# Someone denies it, so it is in dispute.
_DENIED = _c(r"\b(?:den(?:y|ies|ied|ying)|denials?|refut\w+|disput\w+|dismiss\w*|rul(?:e|es|ed) out|did not|does not|do not|has not|have not|had not|is not|are not|was not|were not|didn't|doesn't|"
             r"don't|hasn't|haven't|isn't|aren't|wasn't|weren't|not true|untrue|unconfirmed|unverified)\b")
# In the words beside the act: a plan, a threat, a doubt or a try that failed.
_NOT_YET = _c(
    r"\b(?:could|may(?! \d)|might|would|will|shall|should|can|if|unless|until|whether|before(?! (?:dawn|sunrise|noon|midnight))|lest|"
    r"plans?|planned|planning|propos\w+|consider\w*|weigh\w*|mull\w*|eye(?:s|d|ing)|seek\w*|sought|want\w*|wish\w*|aim\w*|intend\w*|intent|hop(?:e|es|ed|ing)|"
    r"set to|ready to|about to|prepar\w+|poised|expect\w*|likely|possibl\w+|potential\w*|probable|"
    r"call(?:s|ed|ing)? (?:for|on)|urg(?:e|es|ed|ing)|demand\w*|appeal\w*|press(?:es|ed|ing)? (?:for|to)|lobb(?:y|ies|ied|ying)|bid|push(?:es|ed|ing)? (?:for|to)|offer\w*|pledg\w+|promis\w+|vow\w*|"
    r"threat\w*|warn\w*|fear\w*|risks?|danger|alarm\w*|worr(?:y|ies|ied)|brink|verge|"
    r"tr(?:y|ies|ied|ying)|attempt\w*|bids?|fail(?:s|ed|ure|ing)?|foil\w*|thwart\w*|repel\w*|repuls\w*|avert\w*|prevent\w*|stopp?(?:s|ed)? short|push(?:es|ed)? back|beat(?:s|en)? back|"
    r"near(?:s|ed|ing|ly)|near to|close to|clos(?:es|ing|ed?) in|approach\w*|advanc(?:e|es|ing|ed) (?:on|toward\w*)|toward\w*|outskirts|edge of|gates of|almost|encircl\w+|surround\w*|besieg\w+|"
    r"never|no longer|nowhere|deadline|ultimatum|(?:in )?talks? (?:on|over|to|about)|negotiat\w+|debat\w+|discuss\w*|draft\w*|bill|resolution|motion|petition)\b"
    r"|\bto (?:formally |officially |soon |also |fully )?(?:recogni[sz]e|sign|open|build|establish|set up|host|send|deploy|station|land|seize|take|capture|occupy|invade|enter|launch|strike|hit|attack|bomb|halt|stop|suspend|cut|"
    r"shut|oust|remove|overthrow|topple|fight|resume|become|be|join|hold|control)\b(?<!country to recognise)(?<!country to recognize)(?<!nation to recognise)(?<!nation to recognize)(?<!state to recognise)(?<!state to recognize)")
_SAYS = (r"(?:say|says|said|claim|claims|claimed|claiming|allege|alleges|alleged|alleging|tell|tells|told|insist|insists|insisted|assert|asserts|asserted|declare|declares|declared|boast|boasts|boasted|"
         r"announce|announces|announced|report|reports|reported|reportedly|allegedly|purported|purportedly|supposedly|accuse|accuses|accused|accusing|blame|blames|blamed|blaming|suggest|suggests|"
         r"believe|believes|think|thinks|admit|admits|admitted|confirm|confirms|confirmed|acknowledge|acknowledges|acknowledged|concede|concedes|conceded|"
         r"according to|per)")
_SPOKE = _c(r"\b" + _SAYS + r"\b")
_ALWAYS_CLAIM = _c(r"\b(?:claim(?:s|ed|ing)?|alleg\w+|reportedly|purported\w*|supposedly|accus\w+|blam\w+|suggests?|believes?|thinks?|boast\w*)\b")
# People with no side in it. What they saw is a report.
_NEUTRAL = r"(?:residents?|witness(?:es)?|eyewitness(?:es)?|locals|the un|un|u\.n\.|united nations|red cross|msf|doctors|hospitals?|medics|monitors?|observers|satellite \w+|reports?|media|agencies|reuters|ap|afp|bbc)"
# Words that look like "X says" and are not.
_NO_SPEAKER = _c(r"\bclaim(?:s|ed|ing)? (?:(?:at least|more than|over|nearly|about|some|the) )*[\w,-]+ (?:more )?lives\b|\bdeclar(?:e|es|ed|ing) (?:a |an |the )?(?:\w+ )?(?:victory|war|emergency|curfew|force majeure|mourning|martial law)\b|"
                  r"\bstate of \w+ declared\b|\btold to\b|\b(?:casualt\w+|damage|deaths?|dead|injur\w+|blasts?|explosions?|fires?|outages?|losses) (?:are |is |was |were )?reported\b|\breports? of\b|\bper (?:day|cent|barrel)\b")
_CLAUSE = re.compile(r"\s*(?:;|\||,?\s\b(?:as|while|amid|after|despite|following|although|though|but|when|since|because|and then)\b)\s*", re.I)


# "Iran hits Saudi Arabia: missiles kill 9" and "Military coup in Colombia: ..." have a topic before the colon, not a speaker.
_EVENT = _c(r"\b(?:hits?|strikes?|struck|attack(?:s|ed)?|clash(?:es)?|coup|golpe|war|guerra|fighting|infighting|combates|falls?|fallen|seiz\w+|captur\w+|offensive|invasion|recogni[sz]\w+|toll)\b")


def _speakers(t):
    """The words of whoever says it: before "says" at the start, after "according to", after a last comma
    ("..., Taliban say"), or before a colon ("Houthis: ..."). None when nobody is quoted."""
    out = []
    m = re.search(r",\s*([^,]{2,60}?)\s+" + _SAYS + r"\W*$", t, re.I) or re.search(r"\s-\s(\S+(?: \S+){0,2})$", t)
    if m:
        out.append(m.group(1))
    m = re.search(r"\b(?:according to|per)\s+(.{2,60})$", t, re.I)
    if m:
        out.append(m.group(1))
    m = re.match(r"([^:]{2,45}):\s", t)
    if m and not _EVENT.search(m.group(1)) and not re.fullmatch(r"\W*(?:breaking|urgent|update|just in|live|video|photos?|news|developing|exclusive)\W*", m.group(1), re.I):
        out.append(m.group(1))
    if not out:
        m = _SPOKE.search(t)
        if m:
            out.append(t[:m.start()])
    return out


def told_as_done(title, trust=None, dateline=None):
    """The headline tells of something that happened, as a fact.
      trust     a pattern: this speaker's own word counts, in addition to people with no side in it
      dateline  a pattern: a place before a colon ("Somalia: ...") is where the story is from, no speaker
    The caller also reads not_yet() on the words beside the act."""
    t = flat(title)
    if dateline:
        t = re.sub(r"^\W*(?:%s)\s*:\s*" % dateline, '', t, flags=re.I)
    if _NO_REPORT.search(t) or _DENIED.search(t):
        return False
    t = _NO_SPEAKER.sub(' ', t)
    who = _speakers(t)
    if not who and not _SPOKE.search(t):
        return True
    if _ALWAYS_CLAIM.search(t):
        return False
    ok = r"\b%s\b" % _NEUTRAL + (r"|(?:%s)" % trust if trust else '')
    return bool(who) and all(re.search(ok, w, re.I) for w in who)


def not_yet(words):
    """These words tell of a plan, a threat, a doubt or a try that failed."""
    return bool(_NOT_YET.search(flat(words)))


def clauses(title):
    """The parts of a headline that stand alone: "Taliban vow revenge | Pakistani troops seize Kandahar"."""
    return [c for c in _CLAUSE.split(flat(title)) if c and c.strip()]


def done(title, rx, trust=None, dateline=None, bar=None):
    """The match when one part of the headline tells the act as done, else None. rx is a compiled pattern
    or a list of them. bar is a pattern that must not stand in that part."""
    if not told_as_done(title, trust, dateline):
        return None
    for part in clauses(title) + [flat(title)]:
        for r in (rx if isinstance(rx, (list, tuple)) else [rx]):
            m = r.search(part)
            if m and not not_yet(part) and not (bar is not None and bar.search(part)):
                return m
    return None


def _headline(a):
    """The headline without the outlet's name at its end."""
    return re.sub(r"\s[-\u2013|]\s[^-\u2013|]{2,45}$", '', ' '.join(str(a.get('title') or '').split()))


def _reports(rows, now):
    """{'title', 'outlets', 'newest', 'oldest', 'lead'} when two or more outlets carry these stories, else None."""
    import banner_gate
    sup = banner_gate.support(rows, hours=WINDOW_HOURS, min_outlets=2, now=now)
    outlets = [o for o in sup.get('outlets') or [] if o and o != 'unknown']
    if len(outlets) < 2:
        return None
    times = [min(banner_gate._item_time(a), now) for a in rows if banner_gate.is_fresh(a, WINDOW_HOURS, now)]
    lead = next((a for a in rows if str(a.get('title') or '').startswith(sup.get('lead_title', '')[:80])), rows[0])
    return {'outlets': outlets, 'newest': max(times), 'oldest': min(times), 'lead': lead}


def _ts(v):
    try:
        return datetime.fromisoformat(v) if v else None
    except (TypeError, ValueError):
        return None


def _name(a):
    """The outlet's name for a reader: "Reuters", not "reuters.com"."""
    try:
        import level_gate
        name, source = (level_gate._headline_of(a) or ('', ''))[1], a.get('source')
        source = str((source.get('name') if isinstance(source, dict) else source) or '')
        return source if source.lower() == name.lower() else name          # with its capitals
    except Exception:
        return ''


def item_of(a, when, outlet=''):
    return {'title': str(a.get('title') or '')[:240], 'url': str(a.get('url') or a.get('link') or ''), 'source': outlet, 'outlet': outlet,
            'language': str(a.get('language') or 'en')[:2], 'published': when.isoformat()}


def watch(slug, rules, articles, redis_get, redis_set, now=None):
    """The acts that count now, in the order of the rules. Each rule is a dict:
      id       a short name
      says     says(headline) -> the name of what happened (a city, a country), or ''
      hours    the reports must be this far apart (0: one report on two outlets is enough)
      longer   longer(headline) -> True when the headline itself says that it goes on
      over     over(headline) -> the name of what ended, or True for all of them, or ''
    Returns [{'id', 'name', 'on', 'item', 'outlets', 'since', 'last', 'until'}]. 'on' is False while an act
    waits for its hours. Never raises an error."""
    try:
        import banner_gate
        now = now or datetime.now(timezone.utc)
        key = KEY % slug
        record = redis_get(key)
        record = dict(record) if isinstance(record, dict) else {}
        kept = {k: dict(v) for k, v in (record.get('acts') or {}).items() if isinstance(v, dict)} if isinstance(record.get('acts'), dict) else {}
        news = [(a, _headline(a)) for a in articles or [] if isinstance(a, dict) and a.get('title') and not banner_gate.is_social(a)]
        out = []
        for rule in rules:
            found, ended, longer = {}, {}, {}
            for a, h in news:
                name = rule['says'](h)
                if name:
                    found.setdefault(str(name), []).append(a)
                    if rule.get('longer') and rule['longer'](h):
                        longer.setdefault(str(name), []).append(a)
                gone = rule['over'](h) if rule.get('over') else ''
                if gone:
                    ended.setdefault('*' if gone is True else str(gone), []).append(a)
            for name, rows in found.items():
                hit, k = _reports(rows, now), '%s|%s' % (rule['id'], name)
                if not hit:
                    continue
                old, last = kept.get(k) or {}, _ts((kept.get(k) or {}).get('last'))
                fresh = not last or hit['newest'] - last > timedelta(days=KEEP_DAYS)
                since = hit['oldest'] if fresh else min(_ts(old.get('since')) or hit['oldest'], hit['oldest'])
                lead = item_of(hit['lead'], hit['newest'], _name(hit['lead']) or hit['outlets'][0])
                kept[k] = {'since': since.isoformat(), 'last': max(t for t in (last, hit['newest']) if t).isoformat(), 'item': lead, 'outlets': hit['outlets'][:5],
                           'long': bool((not fresh and old.get('long')) or (longer.get(name) and _reports(longer[name], now)))}
            for name, rows in ended.items():
                hit = _reports(rows, now)
                for k in [k for k in kept if hit and k.startswith(rule['id'] + '|') and (name == '*' or k == '%s|%s' % (rule['id'], name))]:
                    if hit['newest'] > (_ts(kept[k].get('last')) or hit['newest']):
                        print('[Act Watch] %s: %s ended' % (slug, k))
                        kept.pop(k)
            for k in [k for k in kept if k.startswith(rule['id'] + '|')]:
                v = kept[k]
                since, last = _ts(v.get('since')), _ts(v.get('last'))
                if not since or not last or now - last > timedelta(days=KEEP_DAYS):
                    kept.pop(k)
                    continue
                on = bool(v.get('long')) or last - since >= timedelta(hours=float(rule.get('hours') or 0))
                out.append({'id': rule['id'], 'name': k.split('|', 1)[1], 'on': on, 'item': v.get('item') or {}, 'outlets': v.get('outlets') or [],
                            'since': since.isoformat(), 'last': last.isoformat(), 'until': (last + timedelta(days=KEEP_DAYS)).isoformat()})
        if kept or record:
            redis_set(key, {'acts': kept, 'checked': now.isoformat()}, RECORD_TTL)
        return out
    except Exception as e:
        print('[Act Watch] %s: nothing counts (%s)' % (slug, str(e)[:80]))
        return []


def day(iso):
    d = _ts(iso)
    return '%s %d' % (d.strftime('%b'), d.day) if d else ''


def as_act(event, level):
    """The event in the form that level_gate.apply(act=...) reads."""
    if not event:
        return None
    i = event.get('item') or {}
    return {'level': level, 'outlets': event.get('outlets') or [], 'count': len(event.get('outlets') or []), 'title': i.get('title') or '', 'url': i.get('url') or '', 'outlet': i.get('outlet') or ''}


def source_line(item):
    """The report behind it, in one short sentence."""
    t = _headline(item or {})
    return ('The report: \u201c%s\u201d%s.' % (t.rstrip('.'), ' (%s)' % item['outlet'] if item.get('outlet') else '')) if t else ''


def explain(result, name, event, says, why, level, line=''):
    """The act is the reason for the level: say what happened and what it means, on the page and in the
    regional summary. says and why are texts by rule id, and '%s' in them is the name of what happened."""
    try:
        import level_gate
        fill = lambda t: t % event['name'] if '%s' in t else t
        said = fill(says[event['id']])
        act = {'at': level, 'say': (said[:1].upper() + said[1:] + ' ' + fill(why[event['id']])).strip(), 'item': event.get('item') or {}, 'by': 'act_watch'}
        label, gloss = level_gate.PLATFORM_LADDER[level]
        source = source_line(act['item'])
        if not line and level == 4:
            line = 'This is an event for L5. The level is L4 until there is a second sign, such as talk that has risen since last week or several active threads.'
        line = line or 'This counts until 7 days pass with no new report of it. The newest report is from %s.' % day(event.get('last'))
        result['level_act'] = act
        result['level_explainer'] = dict(result.get('level_explainer') or {}, level=level, label=label, meaning=gloss, headline=act['item'].get('title') or '', outlet=act['item'].get('outlet') or '',
                                         sentence='%s is at L%d, which means %s %s posture: %s. %s %s %s' % (name, level, 'an' if label[0] in 'AEIOU' else 'a', label.lower(), gloss, act['say'], source, line))
    except Exception as e:
        print('[Act Watch] %s: reason not written (%s)' % (name, str(e)[:80]))
    return result


def signal(slug, name, flag, event, says, why, level):
    """The event as the first top signal, so that the regional page and the world page carry it too."""
    fill = lambda t: t % event['name'] if '%s' in t else t
    i = event.get('item') or {}
    return {'priority': 14, 'category': 'theatre_high', 'type': 'act', 'theatre': slug, 'level': level, 'pressure_type': 'kinetic', 'icon': '\U0001f534', 'color': '#991b1b' if level >= 5 else '#ef4444',
            'short_text': '%s %s: L%d. %s' % (flag, name.upper(), level, fill(says[event['id']])), 'long_text': '%s %s' % (fill(says[event['id']]), fill(why[event['id']])),
            'sources': [{'title': i.get('title') or '', 'url': i.get('url') or '', 'source': i.get('outlet') or ''}]}


def on_reason(why, raw, level):
    """The regional summary's reason for a level that such an act set."""
    a = raw.get('level_act') if isinstance(raw, dict) else None
    if not isinstance(why, dict) or not isinstance(a, dict) or a.get('by') != 'act_watch' or a.get('at') != level:
        return why
    i = a.get('item') or {}
    lead = why.get('lead') or ''
    return dict(why, reason=a['say'], source='', headline=i.get('title') or '', outlet=i.get('outlet') or '', url=i.get('url') or '', thread='', topics=[], lifted_by=[], basis='act',
                text=(lead + ' ' + a['say']).strip())
