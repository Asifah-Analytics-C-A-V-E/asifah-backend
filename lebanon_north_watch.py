"""
lebanon_north_watch.py -- an Israeli strike in north Lebanon: what was hit, who claims what, why it matters.
v1.0.0 (Dec 31 2026)

WHY
On Dec 30 2026 an Israeli drone hit a bus on the Beddawi road at Tripoli, more than 130 km from Israel.
It was the first Israeli strike reported in north Lebanon since the framework of June 26. The rhetoric
page read the headlines, but its text said only "Israel struck targets in Lebanon this week".

WHAT IT READS (headlines only, English, Arabic and Hebrew; no new search)
  strike   Israel hit something in Tripoli, Akkar or another place in north Lebanon
  claims   Israel says that it hit weapons for Hizballah. The Lebanese army found none. Hizballah denies it.
A later headline can leave the place out ("Hezbollah says it had no weapons on bus bombed by Israel").
It counts only when the thing that was hit is the same.

WHAT DOES NOT COUNT
  Tripoli in Libya. A protest or a funeral in Tripoli. A strike elsewhere while something else happens in
  Tripoli. A strike that is only possible, or that is denied. A year-end list.

WHAT THE PAGE SAYS
  Two newsrooms, one of them not on Telegram, must report the strike, and one report must have the outlet's
  own link and date (or two newsrooms their own words). Each claim names the side that makes it. A claim
  is never told as a fact.
  KNOWN holds details of one event that headlines do not give, with the source. It ends with the event.

IT SETS NO LEVEL. read(), keep() and state() use no network and no storage.
"""
import re
from datetime import datetime, timedelta, timezone

import lebanon_l5_rule as _L5
import strike_denials as _DENIALS
import strike_place as _PLACE

__version__ = '1.0.0'
DAYS = 7
STORE_KEY = 'rhetoric:lebanon:north_strike:week'
MOST_KEPT = 160


def _rx(*p):
    return re.compile('|'.join(p), re.I)


# ── Where, and what was hit ─────────────────────────────────────────────
PLACES = (      # (key, the words, how the page says it). The first that most newsrooms name is told.
    ('qlayaat', _rx(r"\b(?:qlayaat|qleia+t|qleyaat|kleiat|klayaat|rene mouawad)\b|القليعات|مطار رينيه معوض"), 'at or near Qlayaat airport, in north Lebanon'),
    ('tripoli', _rx(r"\btripoli\b|\bbed+awi\b|(?<![ء-ي])[وفب]?(?:طرابلس|البداوي)(?![ء-ي])|טריפולי|בדאווי"), 'in the Tripoli area, in north Lebanon'),
    ('akkar', _rx(r"\b(?:akkar|halba|abboudi?yeh?|arida)\b|(?<![ء-ي])[وفب]?(?:عكار|حلبا|العريضة|العبودية)(?![ء-ي])"), 'in Akkar, in north Lebanon'),
    ('minieh', _rx(r"\b(?:minieh|dann?i[yi]eh?)\b|المنية|الضنية"), 'in the Minieh area, in north Lebanon'),
    ('zgharta', _rx(r"\b(?:zgharta|koura|bsharr[ei]|batroun)\b|زغرتا|الكورة|بشري|البترون"), 'in north Lebanon'),
    ('north', _rx(r"\bnorth(?:ern)?(?: of)? lebanon\b|\blebanon['’]?s north\b|شمال(?:ي)?\s+(?:ال)?لبنان|צפון לבנון"), 'in north Lebanon'),
)
_SAY = {k: s for k, _, s in PLACES}
_LIBYA = _rx(r"\blibya\w*|\bhaftar\b|\bdbeibah\b|\bmisrata\b|\bbenghazi\b|ليبيا|الليبي|לוב")
TARGETS = (
    ('bus', _rx(r"\b(?:bus|minibus|coach)\b|(?<![ء-ي])[وفبل]?(?:ال)?(?:حافلة|باص)(?![ء-ي])|אוטובוס"), 'a bus'),
    ('truck', _rx(r"\b(?:truck|lorry)\b|شاحنة|משאית"), 'a truck'),
    ('car', _rx(r"\bcar\b|(?<![ء-ي])[وفبل]?(?:ال)?سيارة(?![ء-ي])|מכונית"), 'a car'),
    ('motorcycle', _rx(r"\bmotorcycle\b|دراجة نارية|אופנוע"), 'a motorcycle'),
    ('camp', _rx(r"\b(?:refugee )?camp\b|مخيم|מחנה"), 'a refugee camp'),
    ('depot', _rx(r"\b(?:warehouse|depot|storage site)\b|مستودع|مخزن|מחסן"), 'a warehouse'),
    ('bridge', _rx(r"\bbridge\b|(?<![ء-ي])[وفبل]?(?:ال)?جسر(?![ء-ي])|(?<![א-ת])גשר"), 'a bridge'),
    ('building', _rx(r"\b(?:building|apartment|house|home)\b|مبنى|شقة|منزل|בניין|דירה"), 'a building'),
)
_WHAT = {k: s for k, _, s in TARGETS}

# ── Who, and what they did ──────────────────────────────────────────────
_ISR = r"\b(?:israel\w*|idf)\b|(?<![ء-ي])[وفبل]?(?:إسرائيل\S*|اسرائيل\S*|الاحتلال|العدو)|ישראל\S*|צה[\"״”]?ל"
_HEZ = r"\b(?:hezbollah|hizballah|hizbullah|hezballah|hizbollah)\b|حزب\s*الله|חיזבאללה|חזבאללה"
_HIT = (r"\b(?:(?:air ?|drone )?(?:strikes?|raids?|attacks?)|airstrikes?|struck|hits?|bomb(?:s|ed|ing)|target(?:s|ed|ing)?|attacked|pounds?|kills?)\b"
        r"|غار(?:ة|ات)|قصف|(?:ي|ت)قصف|(?:ي|ت)?ستهدف|استهداف|استهدف\S*|(?:ي|ت)ضرب|ضرب(?:ة|ت)|תקיפ\S*|תקפ\S*|תקף|הפציצ\S*|הפציץ")
_ISR_RX, _HEZ_RX, _HIT_RX = _rx(_ISR), _rx(_HEZ), _rx(_HIT)
_LATER = _rx(r"\b(?:will|would|could|may|might|threatens?(?: to)?|vows? to|warns? (?:of|it)|plans? to|fears? (?:of|that)?|if)\b|(?<![ء-ي])(?:يهدد|تهدد|سوف|قد|إذا)(?![ء-ي])")
_CROWD = _rx(r"\b(?:protest\w*|rall(?:y|ies)|demonstrat\w*|funerals?|mourn\w*|clash\w*|gunm[ae]n|shootout|displaced|shelter\w*|elections?)\b|احتجاج|تظاهر|تشييع|اشتباك|نازح|انتخاب|הפגנ")
# Another place in Lebanon: "Tripoli residents condemn Israeli strike on Beirut", "Israeli strike on car in south Lebanon"
_REST = (r"(?:beirut|dahi\w+|(?:the )?be[kq]aa|south(?:ern|east\w*)? lebanon|the south|nabati\w+|tyre|sidon|saida|baalbek|hermel|aley|chouf|marjayoun|bint jbeil|khiam|naqoura|jezzine|zahle)\b"
         r"|بيروت|الضاحية|البقاع|جنوب(?:ي)? لبنان|الجنوب|النبطية|صور(?![ء-ي])|صيدا|بعلبك|الهرمل|ביירות|דאחי|בקאע|דרום לבנון|נבטי|צידון|בעלבכ")
_REST_RX = _rx(r"\b" + _REST)
_AT_REST = re.compile(r"(?:%s)\s+(?:\S+\s+){0,3}?(?:on|in|at|near|against|across|على|في)\s+(?:%s)" % (_HIT, _REST), re.I)
_CUT = _rx(r"\s*[;؛|:،,]\s*|\s+[–—-]\s+|\s+(?:as|while|after|amid|but|when|before|following|despite)\s+|\s+(?:فيما|بينما|بعد|وسط|عقب|إثر|رغم)\s+|\s+(?:בזמן|בעוד|לאחר|אחרי)\s+")

_ARMS = r"(?:weapons?|arms|munitions?|missiles?|rockets?|explosives)\b|أسلحة|سلاح|ذخ(?:ي|ا)ئر|صواريخ|נשק|אמל\"ח"
_NONE = r"\b(?:no|not|none|without|den(?:y|ies|ied|ying)|reject\w*|dismiss\w*|refut\w*|baseless|false)\b|(?<![ء-ي])[وف]?(?:ي|ت)?نف(?:ي|ى|ت)(?![ء-ي])|لا\s+أسلحة|لم\s+(?:ي|ت)عثر|خالي|لا\s+صحة|(?:ي|ت)رفض"
_NONE_RX = _rx(_NONE)
_ISRAEL_ARMS = re.compile(r"(?:%s)(?P<gap>.{0,110}?)(?:%s)" % (_ISR, _ARMS), re.I)
_ARMY = (r"\b(?:lebanese (?:army|military)|lebanon['’]?s (?:army|military)|laf)\b|(?<!israeli )(?<!israel['’]s )\barmy(?= (?:finds?|found|says? (?:it )?(?:finds?|found|no)))|الجيش\s+اللبناني")
_ARMY_NONE = re.compile(r"(?:%s)(?:(?!%s)[^;]){0,60}?(?:\b(?:finds?|found|sees?|reports?|reveal\w*|says?)\b[^;]{0,45}?\b(?:no|none|not)\b|(?:ي|ت)?نف(?:ي|ى)\s+(?:\S+\s+){0,2}?(?:أسلحة|سلاح)|لم\s+يعثر|لا\s+أسلحة)" % (_ARMY, _HEZ), re.I)
_HEZ_NONE = re.compile(r"(?:%s)(?:(?!lebanese army|الجيش)[^;]){0,95}?(?:\b(?:den(?:y|ies|ied|ying)|reject\w*|dismiss\w*|refut\w*|had no|no weapons|baseless|false)\b|(?:ي|ت)نف(?:ي|ى)|نفى|(?:ي|ت)رفض|لا\s+صحة|מכחיש|הכחיש)" % _HEZ, re.I)
_SUSPEND = re.compile(r"(?:%s)[^;]{0,80}?(?:\b(?:suspend\w*|freez\w*|scrap\w*|void\w*|cancel\w*|nullif\w*|annul\w*)\b|تعليق|تجميد|إلغاء)[^;]{0,50}?(?:\b(?:framework|agreement|deal)\b|اتفاق|الإطار)" % _HEZ, re.I)
_N = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10}
_DEAD = re.compile(r"\bkill(?:s|ed|ing)?\s+(?:at least\s+|about\s+)?(\d{1,3}|%s)\b|\b(\d{1,3}|%s)\s+(?:people\s+)?(?:killed|dead)\b" % ('|'.join(_N), '|'.join(_N)), re.I)


def _head(title):
    t = re.sub(r"[\u201c\u201d\u201e]", '"', str(title or '')).replace('\u2018', "'").replace('\u2019', "'")
    return re.sub(r'\s+', ' ', t).strip()


def _find(table, text):
    return [k for k, rx, _ in table if rx.search(text)]


def read(title):
    """{'strike', 'place', 'target', 'claims', 'dead'} for a headline on an Israeli strike, or None.
    'strike' is True when the headline itself puts the strike in north Lebanon."""
    head = _head(title)
    if not head or not _ISR_RX.search(head) and not _HEZ_RX.search(head) and not re.search(_ARMY, head, re.I):
        return None
    try:
        import look_back
        if look_back.is_look_back({'title': head}):
            return None
    except Exception:
        pass
    told, places, target = _DENIALS.without_denied(head), [], _find(TARGETS, head)
    told = re.sub(r"\bbetween (\w+), (\w+)", r"between \1 and \2", told)
    if _PLACE.elsewhere_only(head):
        return None
    if not _LIBYA.search(head):
        for part in _CUT.split(told):
            here = _find(PLACES, part or '')
            hit = _HIT_RX.search(part or '')
            if not here or not hit or _LATER.search(part) or _AT_REST.search(part):
                continue
            if _CROWD.search(part) and not re.search(r"\b(?:strikes?|hits?|struck|bomb\w*|targets?|targeted)\s+(?:a |the )?(?:\w+\s+){0,2}(?:funeral|protest|rally)", part, re.I):
                continue
            places += here
    strike = bool(places) and bool(_ISR_RX.search(head))
    if not strike and not (target and _HIT_RX.search(told) and not _REST_RX.search(head)):
        return None
    claims = set()
    m = _ISRAEL_ARMS.search(head)
    if m and not _NONE_RX.search(m.group('gap')) and not _HEZ_RX.match(head):
        claims.add('israel_arms')
    if _ARMY_NONE.search(head):
        claims.add('army_none')
    if _HEZ_NONE.search(head) and not re.search(r"\bdisarm\w*|نزع سلاح", head, re.I):
        claims.add('hezbollah_denies')
    if _SUSPEND.search(head):
        claims.add('suspend')
    dead = next((_N.get(g.lower()) or int(g) for g in (_DEAD.search(told).groups() if _DEAD.search(told) else ()) if g), 0) if strike else 0
    return {'strike': strike, 'place': places[0] if places else '', 'target': target[0] if target else '', 'claims': sorted(claims), 'dead': dead}


# ── A week of reports ───────────────────────────────────────────────────
def report(title, url, when, outlet, outlet_name=''):
    if not when or not read(title):
        return None
    return {'title': str(title)[:220], 'url': str(url or ''), 'pub': when.isoformat(), 'outlet': str(outlet),
            'outlet_name': str(outlet_name or outlet), 'own': bool(_L5.own_date(url, when))}


def _when(item):
    try:
        dt = datetime.fromisoformat(str(item.get('pub')).replace('Z', '+00:00'))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _same(text):
    return re.sub(r'\W+', ' ', str(text or '').lower()).strip()[:90]


def keep(kept, new, now=None):
    """This scan's reports and the kept ones, one per newsroom and headline, 7 days at most. Over MOST_KEPT,
    the newest go only when they add no claim: a week of late echoes must not push out who said what."""
    now, out = now or datetime.now(timezone.utc), {}
    for i in list(kept or []) + [n for n in new if n]:
        when = _when(i) if isinstance(i, dict) else None
        if when and now - timedelta(days=DAYS) <= when <= now + timedelta(hours=6):
            key = (_L5._newsroom(i.get('outlet')), _same(i.get('title')))
            if key not in out or (i.get('own') and not out[key].get('own')):
                out[key] = i
    rows = sorted(out.values(), key=lambda i: i['pub'])
    if len(rows) > MOST_KEPT:
        rows.sort(key=lambda i: -len((read(i['title']) or {}).get('claims') or ()))      # a stable sort: the oldest first within each
        rows = sorted(rows[:MOST_KEPT], key=lambda i: i['pub'])
    return rows


# ── What the page says ──────────────────────────────────────────────────
# Details that headlines leave out, for one event: from the day it happened to a week later.
KNOWN = (
    {'target': 'bus', 'place': 'tripoli', 'first': '2026-12-30T14:00:00+00:00', 'last': '2026-12-31T12:00:00+00:00',
     'first_since': 'It was the first Israeli strike reported in north Lebanon since the framework of June 26.',
     'detail': 'Lebanon\u2019s army says that nobody was hurt. It held two Syrians who left the bus just before the strike.',
     'army_none': 'The Lebanese army says that a first check found no weapons.',
     'came_from': 'Israel says that the weapons came from Syria.', 'suspend': True,
     'where': 'The bus was on the Beddawi road, more than 130 km from Israel.',
     'sources': [{'source': 'The New Arab', 'url': 'https://www.newarab.com/news/lebanese-army-finds-no-weapons-bus-struck-israel'},
                 {'source': 'The Defense Post', 'url': 'https://thedefensepost.com/2026/12/31/israel-strikes-bus-tripoli/'}]},
)
CLAIMS = (('israel_arms', 'Israel', 'Israel says that it hit weapons for Hizballah.'),
          ('army_none', 'The Lebanese army', 'The Lebanese army says that it found no weapons.'),
          ('hezbollah_denies', 'Hizballah', 'Hizballah rejects Israel\u2019s claim.'),
          ('suspend', 'Hizballah', 'Hizballah wants Lebanon to suspend the June 26 framework.'))
OFF = {'on': False, 'level_effect': 'none', 'version': __version__}


def _rooms(rows, news=True):
    return {_L5._newsroom(i['outlet']) for i in rows if not news or not _L5._telegram(i.get('outlet'), i)}


def _holds(rows):
    return len(_rooms(rows, news=False)) >= 2 and bool(_rooms(rows)) and (any(i.get('own') for i in rows) or len({_same(i['title']) for i in rows}) >= 2)


def _most(names):
    names = [n for n in names if n]
    return max(sorted(set(names)), key=names.count) if names else ''


def _day(when):
    """The day in Beirut."""
    day = when + _L5.BEIRUT_WINTER
    return '%s %d' % (day.strftime('%b'), day.day)


def _groups(rows, starts):
    """The strikes of the week. A report joins the strike of the same target, or one of the last 12 hours."""
    groups = []
    for i in rows:                     # oldest first
        r, when = i['read'], _when(i)
        for g in reversed(groups):
            same = r['target'] == g['target'] or not r['target'] or not g['target']
            if same and when - g['first'] <= timedelta(days=DAYS) or r['strike'] and when - g['first'] <= timedelta(hours=12):
                g['rows'].append(i)
                g['target'] = _most([x['read']['target'] for x in g['rows']]) or g['target']
                break
        else:
            if r['strike']:
                first = min([when] + [f for t, f in starts if t == r['target'] and timedelta(0) <= when - f <= timedelta(days=DAYS)])
                groups.append({'target': r['target'], 'first': first, 'rows': [i]})
    return groups


def _known(target, place, first):
    for k in KNOWN:
        if k['target'] == target and k['place'] in (place, 'north') and k['first'] <= first.isoformat() <= k['last']:
            return k
    return {}


def state(kept, now=None, starts=None):
    """What the page says on the newest strike in the north, or {'on': False}."""
    now = now or datetime.now(timezone.utc)
    rows = [dict(i, read=read(i.get('title'))) for i in kept or [] if _when(i)]
    rows = sorted((i for i in rows if i['read']), key=lambda i: i['pub'])
    then = [(s.get('target'), _when({'pub': s.get('first')})) for s in starts or [] if isinstance(s, dict)]
    live = []
    for g in _groups(rows, [(t, f) for t, f in then if f]):
        told = [i for i in g['rows'] if i['read']['strike']]
        if _holds(told) and now - g['first'] <= timedelta(days=DAYS):
            live.append((g, told))
    if not live:
        return dict(OFF)
    g, told = live[-1]
    by_room = {}
    for i in told:
        by_room.setdefault(_L5._newsroom(i['outlet']), i['read']['place'])
    named = [p for p in by_room.values() if p != 'north']
    place = _most(named) or 'north'
    known = _known(g['target'], place, g['first'])
    what = _WHAT.get(g['target'], 'a target')
    act = 'Israel struck %s %s, on %s.' % (what, _SAY[place], _day(g['first']))
    claims = []
    for key, who, say in CLAIMS:
        said = [i for i in g['rows'] if key in i['read']['claims']]
        if any(i.get('own') for i in said) or len(_rooms(said)) >= 2 or (key == 'suspend' and known.get('suspend')):
            claims.append({'claim': key, 'who': who, 'says': known.get(key) if isinstance(known.get(key), str) else say, 'label': 'claimed',
                           'reports': [{'title': i['title'], 'url': i['url'], 'source': i.get('outlet_name') or i['outlet'], 'published': i['pub']} for i in said[-4:]]})
    has = {c['claim'] for c in claims}
    dead = [i for i in told if i['read']['dead']]
    toll = _most([i['read']['dead'] for i in dead]) if len(_rooms(dead)) >= 2 else 0
    toll = 'Reports say that %s killed.' % ('one person was' if toll == 1 else '%d people were' % toll) if toll else ''
    situation = ' '.join(x for x in ['The strikes also reach the north.', act, toll, known.get('first_since')] + [c['says'] for c in claims if c['claim'] != 'suspend'] if x)

    why = ['REACH: %sA strike in the north shows that Israel can hit any part of Lebanon.' % (known['where'] + ' ' if known.get('where') else '')]
    if 'israel_arms' in has:
        why.append('SUPPLY ROUTE: %sIf Israel is right, Hizballah still moves weapons through the north.%s' % (
            known['came_from'] + ' ' if known.get('came_from') else '', ' If Lebanon\u2019s army is right, Israel hit %s with no weapons.' % what if 'army_none' in has and what != 'a target' else ''))
    why.append('AIRPORT: Qlayaat, Lebanon\u2019s second airport, is %s. More strikes in the north could stop its flights. If both airports close, Lebanon goes to L5.' % (
        'about 20 km away' if place == 'tripoli' else 'in the same part of the country') if place != 'qlayaat' else
        'AIRPORT: Qlayaat is Lebanon\u2019s second airport. If both airports close, Lebanon goes to L5.')
    why.append('FRAMEWORK: %s' % (('Hizballah asked the president to suspend the June 26 framework after this strike. ' if 'suspend' in has else '')
                                  + 'Each strike far from the south makes the June 26 framework harder to defend inside Lebanon.'))
    return {'on': True, 'level_effect': 'none', 'version': __version__, 'act': act, 'place': place, 'target': g['target'], 'first': g['first'].isoformat(),
            'situation': situation, 'detail': known.get('detail', ''), 'sources': known.get('sources', []), 'claims': claims, 'why': why,
            'line': ' '.join(why), 'watch': 'A second Israeli strike in north Lebanon, or a halt to flights at Qlayaat airport.' + (' Also what Lebanon\u2019s army finds in its full check of %s.' % what.replace('a ', 'the ', 1) if 'army_none' in has and what != 'a target' else ''),
            'outlets': len(_rooms(told, news=False)), 'strikes': len(live),
            'reports': [{'title': i['title'], 'url': i['url'], 'source': i.get('outlet_name') or i['outlet'], 'published': i['pub']} for i in told[::-1][:6]]}


def remember(starts, card, now=None):
    """The start of each strike, so that it leaves the page a week after it happened and not after its last echo."""
    now = now or datetime.now(timezone.utc)
    out = [s for s in starts or [] if isinstance(s, dict) and _when({'pub': s.get('first')}) and now - _when({'pub': s['first']}) <= timedelta(days=2 * DAYS)]
    if card.get('on') and not any(s.get('target') == card['target'] and s.get('first') == card['first'] for s in out):
        out.append({'target': card['target'], 'first': card['first']})
    return out[-12:]
