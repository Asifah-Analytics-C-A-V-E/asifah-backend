"""
group_quote.py -- Asifah Analytics -- SHARED MODULE (same file on the Africa, Americas and Middle East backends)
v1.0.0 -- 31 December 2026

THE HEADLINE BEHIND AN ARMED GROUP'S LINE.

The Islamic State, al-Qaeda and Hizballah lines on the wheels are written by many
trackers. On December 31, four of the 12 lit lines quoted no headline ("group named
in 1 report(s), kinetic L2") and three quoted one with no link.

THE RULE
  A lit line shows a real headline from the last 7 days, with its outlet and its link,
  about this group in this country. When no report passes, the line is held at L1 and
  says so. network_spokes.py keeps the same rule for the lines that it writes.

WHICH HEADLINE
  1. The report must name the group. A headline that names it comes before a headline
     whose text names it.
  2. The report must name the country or a place in it. A headline that names only
     another country is out.
  3. lead_story.fit() keeps out social posts, dates and ceremonies. A fact-check is out.
  4. Then: the tracker's own rating of the story, the group's own act before an act
     against it, an act before a threat, English before other languages, and the newest.

It reads only what a tracker already fetched. It makes no fetch and changes no
country's level: it is for spoke:<group>:<country> lines only. Every function fails
quietly, because a line must never stop a scan.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""
import re
from datetime import datetime, timezone

import lead_story as _lead

__version__ = '1.0.0'

FRESH_DAYS = 7
SHOWN = 140


def _rx(*parts):
    return re.compile(r"(?<![\w-])(?:" + '|'.join(parts) + r")(?![\w])", re.I)


_IS = (r"islamic state(?! of (?:afghanistan|iran|pakistan))", r"[ée]tat islamique", r"estado isl[aâá]mico", r"isis", r"isil", r"da[e\u2019']?ech", r"da[e\u2019']?esh")
_AR_IS = r"داعش|تنظيم الدولة"
_AQ = (r"al[- ]?qa[e\u2019']?i?da", r"al[- ]?qa[ïi]da")

# Which words name the group. A group's own name differs by country: "al-Shabaab" is
# al-Qaeda's branch in Somalia and the Islamic State's branch in Mozambique.
GROUPS = {
    'is_sahel': (_rx(r"is sahel", r"issp", r"isgs", r"eigs", r"iswap", *_IS), _AR_IS),
    'jnim': (_rx(r"jnim", r"gsim", r"nusrat al[- ]islam\w*", r"jama[a']?[at]* nusrat\w*", *_AQ), r"نصرة الإسلام|القاعدة"),
    'adf': (_rx(r"adf(?:[- ](?:rebels?|fighters?|militants?|nalu))?", r"allied democratic forces", r"forces d[ée]mocratiques alli[ée]es", r"iscap", *_IS), _AR_IS),
    'is_mozambique': (_rx(r"is[- ]mozambique", r"isis[- ]mozambique", r"al[- ]?shabaa?b", r"ansar al[- ]sunna\w*", r"insurgents?", r"insurgency", r"insurgentes?", r"insurg[eê]ncia", r"jihadists?", r"jihadistas?",
                          r"islamists?", r"islamistas?", r"militants?", r"extremists?", r"extremistas?", r"terroristas?", *_IS), _AR_IS),
    'shabaab': (_rx(r"al[- ]?shabaa?b", r"shabaa?b", *_AQ), r"حركة الشباب|الشباب المجاهدين|مسلحي الشباب|القاعدة"),
    'is_somalia': (_rx(r"is[- ]somalia", r"isis[- ]somalia", *_IS), _AR_IS),
    'hizballah': (_rx(r"he[sz]bollah(?:['\u2019]s)?", r"hi[sz]b[aou]llah(?:['\u2019]s)?", r"hezbol[aá]h?", r"hi[sz]bul[aá]h?", r"naim qass?em"), r"حزب الله(?! العراق)|נעים קאסם|חיזבאללה"),
}
_NOT_LEBANESE = re.compile(r"\bkat[a-z']*[ -]+(?:hezbollah|hizballah|hizbullah)|\biraqi (?:hezbollah|hizballah)|كتائب\s+[\"«]?حزب الله", re.I)

# The country's own names, then places that a headline can name instead.
PLACES = {
    'niger': _rx(r"niger", r"nig[ée]riens?", r"nigeriennes?", r"niamey", r"tillab[ée]ri", r"tahoua", r"diffa", r"agadez", r"dosso", r"zinder", r"t[ée]ra", r"torodi", r"ayorou", r"banibangou", r"inates"),
    'mali': _rx(r"mali", r"malians?", r"maliens?", r"maliennes?", r"bamako", r"kidal", r"gao", r"m[ée]naka", r"mopti", r"timbuktu", r"tombouctou", r"kayes", r"s[ée]gou", r"sikasso", r"ansongo", r"nioro", r"bandiagara"),
    'burkina_faso': _rx(r"burkina(?: faso)?", r"burkinab[eè]s?", r"ouagadougou", r"djibo", r"fada n['\u2019]?gourma", r"dori", r"kaya", r"diapaga", r"bobo[- ]dioulasso", r"ouahigouya", r"arbinda", r"tougan"),
    'drc': _rx(r"dr ?congo", r"d\.?r\.? congo", r"drc", r"rdc", r"congo(?:lese|lais\w*)?", r"kivu", r"ituri", r"beni", r"butembo", r"lubero", r"bunia", r"mambasa", r"kinshasa", r"goma"),
    'mozambique': _rx(r"mozambi(?:que|can\w*)", r"mo[cç]ambi(?:que|can\w*)", r"cabo delgado", r"niassa", r"nampula", r"palma", r"macomia", r"moc[ií]mboa", r"mu[ie]dumbe", r"mueda", r"ancuabe", r"montepuez", r"pemba", r"maputo"),
    'somalia': _rx(r"somalis?", r"somalia", r"somalie", r"mogadishu", r"puntland", r"jubaland", r"kismayo", r"baidoa", r"galmudug", r"hirshabelle", r"shabelle", r"hiraan", r"beledweyne", r"bosaso", r"garowe", r"cal miskaad"),
    'lebanon': _rx(r"leban\w*", r"beirut", r"liban\w*", r"tripoli", r"dahiy[ea]h?", r"litani", r"bekaa", r"beqaa", r"baalbek", r"nabatieh", r"tyre", r"sidon", r"unifil"),
    'paraguay': _rx(r"paragua\w*", r"ciudad del este", r"asunci[oó]n", r"tri[- ]border", r"triple front\w*", r"tr[ií]plice fronteira"),
    'argentina': _rx(r"argentin\w*", r"buenos aires", r"amia", r"iguaz[uú]", r"misiones", r"tri[- ]border", r"triple front\w*", r"tr[ií]plice fronteira"),
    'brazil': _rx(r"brazil\w*", r"brasil\w*", r"foz do igua[cç]u", r"s[aã]o paulo", r"curitiba", r"tri[- ]border", r"triple front\w*", r"tr[ií]plice fronteira"),
    'venezuela': _rx(r"venezuel\w*", r"caracas", r"margarita", r"nueva esparta", r"porlamar", r"maduro"),
}
_AR_PLACES = {'somalia': 'الصومال|مقديشو|بونتلاند', 'lebanon': 'لبنان|بيروت|حزب الله', 'mali': 'مالي', 'niger': 'النيجر', 'burkina_faso': 'بوركينا', 'mozambique': 'موزمبيق', 'drc': 'الكونغو'}
_OTHERS = {k: v for k, v in PLACES.items()}
_OTHERS.update({
    'nigeria': _rx(r"nigerians?", r"nigeria", r"borno", r"maiduguri", r"yobe", r"zamfara", r"niger (?:state|delta)"), 'chad': _rx(r"chad(?:ians?)?", r"tchad\w*"),
    'benin': _rx(r"b[ée]nin\w*"), 'togo': _rx(r"togo\w*"), 'kenya': _rx(r"kenyans?", r"kenya"), 'uganda': _rx(r"ugandans?", r"uganda"), 'syria': _rx(r"syrians?", r"syria"),
    'iraq': _rx(r"iraqis?", r"iraq"), 'yemen': _rx(r"yemenis?", r"yemen"), 'netherlands': _rx(r"netherlands", r"dutch"), 'germany': _rx(r"germans?", r"germany"),
    'kuwait': _rx(r"kuwait\w*"), 'uae': _rx(r"uae", r"emirat\w+", r"dubai", r"abu dhabi"), 'cyprus': _rx(r"cyprus", r"cypriots?"), 'france': _rx(r"france", r"french"),
    'uk': _rx(r"uk", r"britain", r"british", r"london"), 'colombia': _rx(r"colombia\w*"), 'peru': _rx(r"peru\w*"), 'chile': _rx(r"chile\w*"), 'bolivia': _rx(r"bolivia\w*")})

_SEARCH = re.compile(r"news\.google|https?://|[?&]q=|^\S+\+\S+$|^google ?news\b|^gdelt|^brave$|^newsapi$|^unknown$|^\?$", re.I)
_ENGLISH = re.compile(r"^[\x00-\x7f\u2010-\u203a]*$")
_ES_FR_PT = re.compile(r"\b(?:les?|des|une|dans|sur|avec|del|los|las|por|para|con|na|dos|pelo|contra|un|el|au|aux)\b", re.I)


_AGAINST = re.compile(r"(?i)\b(?:kill(?:s|ed|ing)?|hits?|str(?:ikes?|uck|iking)|air ?strikes?|raids?|bomb(?:s|ed)|target(?:s|ed|ing)?|arrest(?:s|ed)?|captur(?:es?|ed)|detain(?:s|ed)?|against|operations?|tuent?|tu[ée]s?|matam?)\s+(?:[\w-]+\s+){0,4}$")
_BACKDROP = re.compile(r"(?i)\b(?:after|following|amid|since|despite|après|tras|após)\b.*$")


def _s(v):
    return ' '.join(re.sub(r"<[^>]+>", ' ', str(v or '')).split())


def outlet(item):
    """The publisher. Never the name of a search or of a feed that carries many papers."""
    raw = item.get('outlet') or item.get('source') or ''
    name = _s(raw.get('name') or raw.get('title') if isinstance(raw, dict) else raw)
    title = _s(item.get('title'))
    tail = title.rsplit(' - ', 1)[1].strip() if ' - ' in title else ''
    if name and not _SEARCH.search(name):
        return tail if tail.lower() == name.lower() else name          # "Reuters", not a counter's "reuters"
    return tail if 2 <= len(tail) <= 60 and not _SEARCH.search(tail) else ''


def headline(item):
    """The title without the outlet that a news search adds at its end."""
    title, paper = _s(item.get('title')), outlet(item)
    for sep in (' - ', ' | ', ' \u2013 '):
        if sep in title:
            head, tail = title.rsplit(sep, 1)
            tail = tail.strip().lower()
            if len(head) >= 12 and tail and (tail == paper.lower() or len(title) >= 118 and paper.lower().startswith(tail)):
                return head.strip()
    # Some trackers save a title already cut at 120 letters: end it at a whole word.
    return title.rsplit(' ', 1)[0].rstrip(' ,;:-') + '\u2026' if len(title) in (119, 120) and title[-1:].isalnum() else title


def cut(text, n=SHOWN):
    text = _s(text)
    if len(text) <= n:
        return text
    return text[:n - 1].rsplit(' ', 1)[0].rstrip(' ,;:-') + '\u2026'


def _when(item):
    for k in ('published', 'published_at', 'publishedAt', 'date'):
        v = str(item.get(k) or '').strip()
        if not v:
            continue
        m = re.match(r"^(\d{4})(\d\d)(\d\d)T?(\d\d)(\d\d)", v)           # GDELT: 20261230T081500Z
        if m:
            try:
                return datetime(*[int(x) for x in m.groups()], tzinfo=timezone.utc)
            except ValueError:
                continue
        now = datetime.now(timezone.utc)
        age = _lead._age({'published': v}, now)
        if age is not None:
            return now - _days(age)
    return None


def _days(n):
    from datetime import timedelta
    return timedelta(days=n)


def _act(title):
    """What the headline itself reports. "Renewed concerns after attack" reports concerns."""
    return _lead._weight({'title': _BACKDROP.sub('', title)}), _lead._weight({'title': title})


def _own_act(group, title):
    """False when the headline is about an act against the group: "Army kills three al-Shabaab fighters"."""
    m = GROUPS[group][0].search(title)
    return not (m and _AGAINST.search(title[:m.start()]))


def names(group, text):
    rx, arabic = GROUPS[group]
    if group == 'hizballah':
        text = _NOT_LEBANESE.sub(' ', text)
    return bool(rx.search(text) or (arabic and re.search(arabic, text)))


def _here(country, text):
    if country == 'niger':                                  # Niger State and the Niger Delta are in Nigeria
        text = re.sub(r"(?i)\bniger[- ](?:state|delta)\b", ' ', text)
    return bool(PLACES[country].search(text) or (country in _AR_PLACES and re.search(_AR_PLACES[country], text)))


def _elsewhere(country, text):
    return any(rx.search(text) for k, rx in _OTHERS.items() if k != country)


def best(articles, group, country, now=None):
    """The report to quote: {'title', 'outlet', 'url', 'published'}, or None."""
    now = now or datetime.now(timezone.utc)
    found, seen = [], set()
    for item in articles or []:
        try:
            if not isinstance(item, dict) or str(item.get('voice') or '').startswith('voice_of'):
                continue
            url, paper, title = _s(item.get('url') or item.get('link')), outlet(item), headline(item)
            key = re.sub(r"\W+", '', title.lower())[:80]
            if not key or key in seen or not paper or not re.match(r"^https?://[^\s\"<>]+$", url):
                continue
            seen.add(key)
            if _lead._FACT_CHECK.search(title) or _lead._FACT_CHECK.search(url):
                continue                                    # a fact-check says that the thing did not happen
            body = title + '. ' + _s(item.get('description') or item.get('summary') or '')
            home = group == 'hizballah' and country == 'lebanon'      # its name places the story, unless another country is named
            if not names(group, body) or not (home or _here(country, body)):
                continue
            in_head, elsewhere = _here(country, title), _elsewhere(country, title)
            in_head = in_head or home and not elsewhere
            if not in_head and elsewhere:
                continue
            when, fit = _when(item), _lead.fit(dict(item, title=title, outlet=paper), now)
            if not fit or when is None or not -1 <= (now - when).total_seconds() / 86400 <= FRESH_DAYS:
                continue
            english = bool(_ENGLISH.match(title)) and len(_ES_FR_PT.findall(title)) < 2
            found.append(((names(group, title), fit, in_head, _lead._rating(item), (_own_act(group, title) and _act(title)[1] == 2), _act(title), english, when.timestamp()),
                          {'title': title, 'outlet': paper, 'url': url, 'published': when.isoformat()}))
        except Exception:
            continue
    found.sort(key=lambda f: f[0], reverse=True)
    return found[0][1] if found else None


def put(line, articles, group, country, label, who, now=None, plain=''):
    """Put the headline, its outlet and its link on a line. A lit line without one is held at L1.

    label  the country as a reader writes it.  who  the group, in words that start a sentence."""
    try:
        level = int(line.get('level') or 0)
        if level < 2:
            return line
        top = best(articles, group, country, now)
        if not top:
            line.update(level=1, held_from=level, signal_url='', evidence=[], plain='',
                        top_signal='%s: no headline from this week names %s with an outlet and a link, so this line stays quiet.' % (label, who))
            return line
        said = re.sub(r'^%s:\s+' % re.escape(label), '', top['title'])       # "Niger: ..." once is enough
        line.update(top_signal='%s: "%s" (%s)' % (label, cut(said), cut(top['outlet'], 50)), signal_url=top['url'],
                    plain=plain or '%s is in the news in %s this week.' % (who[:1].upper() + who[1:], label),
                    evidence=[dict(top, title=cut(top['title'], 200))])
    except Exception as e:
        print('[Group quote] %s in %s skipped: %s' % (group, country, str(e)[:100]))
    return line


def sourced(line, item):
    """For a line that already quotes `item`: add the outlet and the link. Its level stays."""
    try:
        if int(line.get('level') or 0) < 2 or not isinstance(item, dict):
            return line
        url, paper, title = _s(item.get('url') or item.get('link')), outlet(item), headline(item)
        quoted = re.search(r'-- "(.*)$', str(line.get('top_signal') or ''))
        if not quoted or not title or not title.startswith(quoted.group(1).rstrip('"').rstrip()[:40]):
            return line                                     # the line says something else than this headline
        if paper:
            line['top_signal'] = '%s: "%s" (%s)' % (str(line['top_signal']).split(':', 1)[0], cut(title), cut(paper, 50))
        if re.match(r"^https?://[^\s\"<>]+$", url):
            line['signal_url'] = url
    except Exception as e:
        print('[Group quote] source skipped: %s' % str(e)[:100])
    return line
