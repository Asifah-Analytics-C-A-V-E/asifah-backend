"""
sea_mines.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 1 January 2027

SEA MINES OFF YEMEN.

On December 31 2026 the Saudi-led coalition said that the Houthis lay mines in the southern Red Sea and that it
cleared 26 of them. Twenty headlines carried it. Yemen's shipping line read none as an act: its list held
"mines deployed" and "placing mines", and the news wrote "deploy mines", "planting naval mines", "begun mining"
and the Arabic "نشر ألغام بحرية". Saudi Arabia's page put its one mine story under the Royal Court.

level(headline), on the scale that Yemen's shipping line already had:
  5 = a trade ship or a warship hits a mine.
  4 = the Houthis lay mines at sea, or are said to. Also: a fishing boat hits a mine.
  3 = mines at sea are found, cleared or feared, or the Houthis threaten to lay them.
  0 = the rest: a denial, "no mines found", mines on land, mines of earlier years, a drill, mines in another sea,
      and mines that the Houthis say somebody else laid.
about(headline): is this a story about mines at sea off Yemen? A denial is one too. Saudi Arabia's page files by it.

Clearing is L3 and not L4, because old mines are cleared off Yemen every year. Only the headline is read. The
two-outlet check comes after this, so a claim in one outlet stays at L2. English and Arabic. No network.
"""

import re

__version__ = '1.0.0'


def _rx(p):
    return re.compile(p, re.I)


_MARKS = re.compile('[\u064b-\u0652\u0640]')        # Arabic vowel marks: ألغامًا and ألغاما are one word


def _clean(headline):
    h = str(headline or '')
    for a, b in (('\u2019', "'"), ('\u2018', "'"), ('\u201c', '"'), ('\u201d', '"')):
        h = h.replace(a, b)
    return ' '.join(_MARKS.sub('', h).split())


_P = r"(?<!\w)(?:وال|بال|لل|ال|و|ب|ل|ف)?"                    # the small words that Arabic writes onto the next one
_MINING_AR = r"(?<!\w)(?:و|ب|ال)?(?:[يت]لغم\w*|تلغيم) (?:\S+ ){0,2}?(?:البحر|باب المندب|مضيق|الممر)"
_MINE = _rx(r"(?<!\bland )(?<!\bland-)\bmines?\b(?! (?:workers?|shafts?|sites?|disaster|collapse|closure))|"
            r"\bmine-?(?:laying|sweep\w*|hunt\w*|clear\w*)\b|" + _P + r"(?:[أا]لغام|لغم)\w*|" + _MINING_AR)
_MINING = r"\bmin(?:e|es|ing|ed) (?:(?:the|southern|northern|of|off|entire|whole|vital|key|international|global|major|a|and|yemen'?s?) ){0,4}(?:red sea|bab\b|straits?\b|shipping\b|sea lanes?|waters\b|ports?\b|harbou?rs?\b|waterways?|coast\b)"
_MINING_RX = _rx(_MINING)
_WATER = _rx(r"\b(?:red sea|bab[ -](?:el|al)[ -]manda?e?b|gulf of aden|arabian sea|naval|sea|marine|maritime|drifting|floating|underwater|straits?|chokepoint|waters|waterways?|"
             r"shipping|ships?|vessels?|tankers?|boats?|offshore|off (?:the )?(?:coast|yemen|hodeidah|hudaydah|mokha|midi))\b|"
             r"البحر|باب المندب|بحري\w*|خليج عدن|الملاح[ةه]|مضيق|المياه|" + _P + r"(?:سفين|سفن|ناقل[ةه]|ناقلات)")
_OURS = _rx(r"\b(?:red sea|bab[ -](?:el|al)[ -]manda?e?b|gulf of aden|yemen\w*|houthis?|hodeidah|hudaydah)\b|البحر ال[أا]حمر|باب المندب|خليج عدن|اليمن|حوثي|الحديد[ةه]|المخا")
_ELSEWHERE = _rx(r"\b(?:hormuz|gulf of oman|persian gulf|arabian gulf|black sea|baltic|caspian|south china sea|sohar|fujairah)\b|هرمز|خليج عمان|البحر ال[أا]سود|الفجير[ةه]")
_HERE = _rx(r"\b(?:red sea|bab[ -](?:el|al)[ -]manda?e?b|gulf of aden|(?:off|near) (?:the coast of )?(?:yemen|hodeidah|hudaydah))\b|البحر ال[أا]حمر|باب المندب|خليج عدن")

# Yemen has a million land mines, and many lie on its Red Sea coast.
_LAND = _rx(r"\b(?:roads?|farm\w*|villag\w*|homes?|houses?|fields?|schools?|beach(?:es)?|land ?-?mines?|(?:on|along) (?:the |yemen's )*(?:red sea|west|western) coast)\b|الطرق|طريق|مزارع|مزرع[ةه]|قرى|قري[ةه]|منازل")
_AT_SEA = _rx(r"\b(?:naval|sea|marine|maritime|drifting|floating) mines?\b|\bshipping\b|[أا]لغام\w* (?:\S+ )?بحري|لغم\w* بحري")

_LAY = r"(?:lay|lays|laid|laying|plant(?:s|ed|ing)?|deploy(?:s|ed|ing)?|plac(?:e|es|ed|ing)|sow(?:s|ed|n|ing)?|scatter(?:s|ed|ing)?|drop(?:s|ped|ping)?|releas(?:e|es|ed|ing)|seed(?:s|ed|ing)?)"
_LAY_AR = r"(?<!\w)(?:و|ب|ل|بال|ال)?(?:نشر\w*|[يت]نشر\w*|زرع\w*|[يت]زرع\w*|زراع[ةه]|[يت]بث|بث|إلقاء|ألق[ىت]\w*|[يت]لقي|تلغيم|[يت]لغم\w*|وضع\w*|[يت]ضع)(?!\w)"
_LAID = _rx(_MINING
            + r"|\b" + _LAY + r" (?:[\w'&.-]+,? ){0,6}?mines?\b"                                             # lay 26 drifting naval mines
            + r"|\bmines?\b (?:[\w'-]+ ){0,3}?(?:laid|planted|deployed|placed|sown|scattered|dropped)\b"     # mines laid by the Houthis
            + r"|\bmine[ -]?(?:laying|deployment|planting|warfare|campaign|operations?)\b"                   # naval mine deployment
            + r"|" + _MINING_AR + r"|" + _LAY_AR + r" (?:\S+ ){0,5}?(?:ب|ال|و)?(?:[أا]لغام|لغم)\w*"
            + r"|(?:[أا]لغام|لغم)\w* (?:\S+ ){0,3}?(?:نشر\w*|زرع\w*|[أا]لق\w*) ")
_CLEAR = _rx(r"\b(?:clear(?:s|ed|ing|ance)?|remov(?:e|es|ed|ing|al)|destroy(?:s|ed|ing)?|neutrali[sz]\w*|defus\w*|dismantl\w*|detonat\w*|sweep\w*|swept|retriev\w*|recover(?:s|ed|ing)?|find|finds|found|discover\w*|spot(?:s|ted)?|detect\w*|intercept\w*|seiz\w*|disarm\w*)\b|"
             r"(?<!\w)(?:و|ب|ال)?(?:إزال[ةه]|أزال\w*|[يت]زيل\w*|تدمير|دمر\w*|[يت]دمر\w*|تفكيك|نزع\w*|[يت]نزع|انتشال|العثور|عثر\w*|اكتشاف|رصد\w*|تطهير|ضبط\w*|تفجير)(?!\w)")
_DANGER = _rx(r"\b(?:threat\w*|danger\w*|risks?|fears?|warn\w*|avoid\w*|evad\w*|peril\w*|hazard\w*|near.?miss|narrowly|disrupt\w*|reroute\w*|divert\w*)\b|[يت]هدد\w*|تهديد\w*|خطر|مخاطر|تحذير\w*|[يت]حذر\w*|مخاوف")
# The mines are only possible: threatened, planned, feared.
_MAYBE = _rx(r"\b(?:threat\w*|vow\w*|could|may|might|will|would|if|plan(?:s|ned|ning)?|prepar\w*|ready|readies|poised|able|capable|capability|fears?|feared|risks?|want\w*|consider\w*|warn(?:s|ed|ing)? (?:that |it |they |of )|set to|about to|can|next|option)\b|"
             r"[يت]هدد\w* ب|[يت]هددون ب|[يت]توعد\w*|(?<!\w)قد |(?<!\w)س[يتن]\w+|[يت]عتزم\w*|مخاوف|[يت]ستعد\w*|[يت]لوح\w*")

_HOU_P = r"\b(?:houthis?|huthis?|ansar ?allah|ansarullah|yemen(?:i|'s)? (?:rebels|armed forces|militia)|rebels|militia)\b|\byemen(?= (?:has |have |is |begins? |began |starts? |started )?$)|حوثي\w*|[أا]نصار الله|م[ي]?ليشيا\w*"
_OTHER_P = r"\b(?:saudis?(?: arabia)?|(?:saudi|arab)?-?(?: led)?-?coalition|us|u\.s\.|united states|american|americans|israel|israeli|uk|britain|british|uae|emirati|egypt|iran)\b|(?:ال|لل|بال|وال)تحالف|السعودي[ةه]|[أا]مريكا|واشنطن|إسرائيل|الإمارات"
_ACTOR = _rx(r"(?P<hou>" + _HOU_P + r")|(?P<other>" + _OTHER_P + r")")
_BY_HOU = _rx(r"^(?:\s*[\w'-]+){0,3}?\s*(?:by|from) (?:[\w'-]+ ){0,3}?(?:houthis?|ansar ?allah|rebels|militia)\b|^(?:\s*\S+){0,4}?\s*(?:من قبل|على يد|من جانب|بواسط[ةه]) (?:\S+ ){0,2}?\S*حوثي")
_BY_OTHER = _rx(r"^(?:\s*[\w'-]+){0,3}?\s*by (?:the )?(?:" + _OTHER_P + r")")

_TRADE = r"(?:(?:war|cargo |container |merchant |commercial |oil |gas |lng )?(?:ships?|vessels?|tankers?)|freighters?|frigates?|destroyers?|(?:bulk|lng|gas|oil|car|container) carriers?|minesweepers?|dhows?)"
_FISH = r"(?:(?:fishing|small|wooden) (?:boats?|vessels?)|boats?|fishermen|trawlers?)"
_BUMP = r"(?:hit(?:s|ting)?|str(?:ike|ikes|uck|iking)|collid(?:es|ed) with|damage[sd]?|sunk|sinks|sank|crippled|blown up|explod(?:es|ed)|blast(?:ed)?|rocked|ablaze|catch(?:es)? fire|killed|injured|die|dies)"


def _ship_mine(ship):
    return _rx(r"\b" + ship + r"\b(?: [\w'-]+){0,6}? " + _BUMP + r"\b(?! by (?:a |an )?(?:missile|drone|rocket))(?: (?!as\b|near\b|amid\b|while\b)[\w'-]+){0,5}? mines?\b"
               r"|\bmines? (?:[\w'-]+ ){0,3}?" + _BUMP + r" (?:(?!as\b|near\b|amid\b|while\b)[\w'-]+ ){0,5}?" + ship + r"\b"
               r"|\bmine (?:explosion|blast)\b(?: [\w'-]+){0,4}? " + ship + r"\b")


_HIT, _HIT_SMALL = _ship_mine(_TRADE), _ship_mine(_FISH)
_SHIP_AR = r"(?:ال|ل|لل|ب)?(?:سفين[ةه]|ناقل[ةه]|بارج[ةه]|فرقاط[ةه]|سفن)(?! جند)\w*"
_HIT_AR = _rx(_SHIP_AR + r" (?:\S+ ){0,4}?(?:[يت]صطدم|اصطدم\w*|اصطدام\w*|ارتطم\w*|ارتطام\w*|بانفجار|انفجار|جراء|[أا]صاب\w*) (?:\S+ ){0,3}?(?:ب|ال)?(?:لغم|[أا]لغام)|"
              r"(?:لغم|[أا]لغام)\w* (?:\S+ ){0,3}?(?:[يت]صيب|[أا]صاب\w*|[يت]ضرب|[يت]غرق|[أا]غرق|ينفجر|انفجر) (?:\S+ ){0,2}?" + _SHIP_AR + r"|"
              + _SHIP_AR + r" (?:\S+ ){0,4}?بلغم\w*|"
              r"(?:انفجار|اصطدام|ارتطام) (?:\S+ ){0,3}?(?:لغم\w* (?:\S+ ){0,3}?" + _SHIP_AR + r"|" + _SHIP_AR + r" (?:\S+ ){0,3}?(?:ب|ال)?لغم)")
_FISH_AR = _rx(r"(?:انفجار|انفجر|اصطدام|مقتل|إصاب[ةه]) (?:\S+ ){0,5}?(?:لغم|[أا]لغام)\w* (?:\S+ ){0,5}?\S*(?:صياد|قارب|زورق)|(?:صياد|قارب)\w* (?:\S+ ){0,5}?(?:بانفجار|انفجار|جراء) (?:\S+ ){0,2}?(?:لغم|[أا]لغام)")
_NOT_HIT = _rx(r"\b(?:no (?:[\w-]+ )?" + _TRADE + r"|narrowly|near.?miss|avoid\w*|evad\w*|drill|almost|nearly)\b|لم [يت]\w+|(?<!\w)لا [يت]\w+")

_BREAK = r"(?:(?! (?:as|after|while|but|amid|when) )[^,،;؛:|!?؟\n.])*"
# The Houthis deny it. The denial goes, up to the next statement: "Coalition: Houthis lay mines, group denies it" still says it.
_DENIAL = _rx(r"\b(?:den(?:y|ies|ied|ying|ial of)|reject(?:s|ed|ing)?|refut(?:e|es|ed|ing)|dismiss(?:es|ed|ing)?)\b" + _BREAK
              + r"|\b(?:did|has|have|had|are|is|were|was)(?: not|n't) (?:\w+ )?(?:mined?\b|" + _LAY + r"\b)" + _BREAK
              + r"|(?<!\w)(?:و)?(?:[يت]نفي|[يت]نفون|ينفون|نف[ىت]|نفي|[يت]كذب\w*|لم [يتن](?:زرع|نشر)\w*)(?!\w)" + _BREAK)
_DENY_START = _rx(r"(?:houthis?|ansar ?allah|yemen|group|spokes\w+|حوثي\w*|[أا]نصار الله)[\w' ]{0,25}$")
_FALSE = _rx(r"\b(?:false|baseless|fabricat\w*|untrue|hoax|lies|lying|propaganda|debunk\w*|unfounded|no (?:evidence|proof|sign))\b|(?<!\w)(?:كاذب\w*|مزاعم لا|لا صح[ةه]|افتراء\w*|أكاذيب)")
_NONE = _rx(r"\bno (?:more |new |sea |naval |houthi )*mines?\b|\b(?:free|clear|cleared) of (?:all )?(?:sea |naval |houthi )*mines?\b|\b(?:safe|safely|reopen\w*|resum\w*|normal)\b.{0,40}\bmines?\b.{0,20}\bcleared\b|\bcleared\b.{0,30}\bmines?\b.{0,40}\b(?:safe|reopen\w*|resum\w*)\b|خالي[ةه]? من (?:ال)?[أا]لغام|لا (?:توجد |وجود ل)?[أا]لغام")
_OLD = _rx(r"\b(?:in|from|of|during) (?:19\d\d|20(?:1\d|2[0-5]))\b|\byears? (?:ago|old|after|later|on)\b|\b(?:decades?|old|older|leftover|left over|legacy|relics?|remnants?|unexploded|world war|history|anniversary|explained|explainer)\b(?! tanker)|قديم[ةه]?|منذ سنوات|مخلفات|قبل سنوات|الحرب العالمي[ةه]")
_OLD_CLEARED = _rx(r"\bsince (?:19\d\d|20(?:1\d|2[0-5]))\b|منذ (?:عام )?20(?:1\d|2[0-5])")
_DRILL = _rx(r"\b(?:drills?|exercises?|war ?games?|simulat\w*|training|trains?)\b|مناور\w*|تمرين|تدريب\w*")
# Stores and boats that are hit before a mine is in the water.
_STORE = _rx(r"\bmines?(?:[ -]?laying)? (?:[\w-]+ ){0,2}?(?:workshops?|stores?|storage|depots?|stockpiles?|factor(?:y|ies)|boats?|vessels?|warehouses?|facilit\w+|launchers?|shipment)\b|\b(?:workshops?|stores?|storage|depots?|stockpiles?|factor(?:y|ies)|warehouses?|shipments?) (?:of |for |with )?(?:[\w-]+ ){0,3}?mines?\b|"
             r"(?:ورش[ةه]?|مخازن|مخزن|مستودع\w*|مصنع|معمل|شحن[ةه]|زوارق) (?:\S+ ){0,3}?(?:ال|لل|ل)?[أا]لغام")


def about(headline):
    """Is this headline about mines at sea off Yemen? A denial, a clearing and an old mine count too."""
    h = _clean(headline)
    if not (_MINE.search(h) or _MINING_RX.search(h)) or not _WATER.search(h) or not _OURS.search(h):
        return False
    if _LAND.search(h) and not _AT_SEA.search(h):
        return False
    return not _ELSEWHERE.search(h) or bool(_HERE.search(h))


def _houthis_lay(h):
    """4 = this headline says that the Houthis lay or laid mines. 3 = that they threaten to. 0 = neither."""
    best = 0
    for m in _LAID.finditer(h):
        before, after = h[:m.start()], h[m.end():]
        inside = _ACTOR.search(m.group(0))               # نشر الحوثيون ألغاما: the actor stands inside
        last = None
        for last in _ACTOR.finditer(before):
            pass
        if _BY_HOU.search(after) or _BY_HOU.search(' ' + m.group(0).split('mines', 1)[-1] + after if 'mines' in m.group(0).lower() else after):
            who = 'hou'
        elif _BY_OTHER.search(after):
            who = 'other'
        elif inside:
            who = inside.lastgroup
        elif _rx(r"(?:نشر|زرع|لق)\w* $").search(m.group(0)) and _ACTOR.search(after[:25]):
            who = _ACTOR.search(after[:25]).lastgroup                    # ألغام زرعها الحوثيون: the actor comes last
        else:
            who = last.lastgroup if last else None
        if who != 'hou':
            continue
        start = last.start() if last else 0
        maybe = _MAYBE.search(h[start:m.end()]) or _rx(r"\b(?:fears?|risk|warn\w*) (?:that |of )?(?:the )?$").search(h[:start])
        cleared = _CLEAR.search(h[:m.start()]) and _rx(r"(?:laid|planted|deployed|placed|sown|scattered|dropped)$|(?:نشر|زرع|لق)\w*$").search(m.group(0).strip())
        best = max(best, 3 if maybe or cleared else 4)
    return best


def level(headline):
    """5 = a ship hits a mine. 4 = the Houthis lay mines at sea, or are said to. 3 = mines found, cleared or feared. 0 = the rest."""
    h = _clean(headline)
    if not about(h) or _FALSE.search(h) or _DRILL.search(h):
        return 0
    h = ' '.join(_DENIAL.sub(' ', h).split())
    if not about(h):
        return 0
    if not _NOT_HIT.search(h) and not _MAYBE.search(h):
        if _HIT.search(h) and not _rx(r"\b(?:fishing|small|wooden) (?:boats?|vessels?)\b").search(h) or _HIT_AR.search(h):
            return 5
        if _HIT_SMALL.search(h) or _FISH_AR.search(h):
            return 4
    if _OLD.search(h):
        return 0
    h = ' '.join(_STORE.sub(' ', h).split())
    if not (_MINE.search(h) or _MINING_RX.search(h)):
        return 0
    laid = _houthis_lay(h)
    if laid:
        return laid
    if _NONE.search(h) or _LAID.search(h):    # laid, and not by the Houthis
        return 0
    if _CLEAR.search(h):
        return 0 if _OLD_CLEARED.search(h) else 3
    return 3 if _DANGER.search(h) else 0


_CLAIM = _rx(r"\bcoalition\b|\bsaudi|\briyadh\b|التحالف|السعودي[ةه]")


def summary(hits):
    """The page's line on sea mines. hits = {level: {outlet: headline}}. None unless two outlets report the same thing."""
    hit, laid = len(hits.get(5, {})), dict(hits.get(4, {}))
    said = {**hits.get(3, {}), **laid}
    if hit < 2 and len(said) < 2:
        return None
    parts = []
    if hit >= 2:
        parts.append('%d outlets report that a ship hit a sea mine.' % hit)
    if len(laid) >= 2:
        who = sum(bool(_CLAIM.search(_clean(h))) for h in laid.values())
        parts.append('The Saudi-led coalition says that the Houthis lay sea mines. This is the coalition\'s claim (%d outlets carry it).' % len(laid)
                     if who * 2 > len(laid) else '%d outlets report that the Houthis lay sea mines.' % len(laid))
    elif len(said) >= 2:
        parts.append('%d outlets report sea mines, or a threat of them, in the waters off Yemen.' % len(said))
    if hit < 2:
        parts.append('One outlet says that a ship hit a mine.' if hit else 'No headline in this scan says that a ship hit one.')
    return {'outlets': len(set(said) | set(hits.get(5, {}))), 'ship_hit': hit >= 2, 'line': ' '.join(parts)}
