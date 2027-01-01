"""
shipping_story.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 31 December 2026

YEMEN'S SHIPPING LINE IS ABOUT SHIPS.

On December 31 the line read L4 on two outlets, and neither headline was about a ship:
    تحالف اليمن: تدمير ورش لتجميع مكونات الصواريخ الباليستية ومسيرات   (coalition destroys missile and drone workshops)
    بيان القوات المسلحة اليمنية ... استهدفت محطة الكهرباء رقم (8) في الرياض   (Houthi statement: a power station in Riyadh)
The Arabic words for "drones", "military operation" and "statement of the armed forces" were enough on their own.

1. names_sea(phrase, headline): a phrase that says nothing about the sea counts at L3 or higher only when the
   headline also names a ship, a port, a strait or a crew.
2. level(headline): on the same day the line missed the real news, because no phrase in its list fits it.
   L4 = the Houthis attack, or say that they attacked, a port or a ship, or a ship is hit.
   L3 = the Houthis threaten a port or ships, or tell a port to evacuate.

A port or a ship in the news for trade or aid is not read either: only an attack, a claim of one or a threat.
A strike BY the coalition, the US or Israel on a Houthi port or boat is not a Houthi act and is not read here.
Only the headline is read. The two-outlet check and the pirate rule (pirate_story.py) come after this.
"""

import re

from strike_denials import without_denied_attack

__version__ = '1.0.0'


def _rx(p):
    return re.compile(p, re.I)


_SHIP = (r"(?:(?:war|gun|flag|container ?|cargo ?)?ships?|vessels?|tankers?|boats?|speedboats?|gunboats?|dhows?|freighters?|frigates?|destroyers?|(?:bulk|aircraft|lng|gas|oil|car|container|ore) carriers?)")
_PORT = r"(?:sea ?ports?|ports?|harbou?rs?)"
_SHIP_AR = r"(?:ال|لل|بال|وال|ب|ل|و)?(?:سفين[ةه]|سفينتين|سفن|ناقل[ةه](?! جند)|ناقلتين|ناقلات(?! جند)|زوارق|زورق|قوارب|قارب|بارج[ةه]|بوارج)(?!\w)"
_PORT_AR = r"(?:ال|لل|بال|وال|ب|ل|و)?(?:ميناء|مينائي|ميناءين|موانئ|موانىء|مواني)(?!\w)"
_SEA = _rx(r"\b(?:" + _SHIP + "|" + _PORT + r"|(?<!air )(?<!news )(?<!tv )(?<!camera )(?<!film )(?<!ambulance )(?<!rescue )(?<!fire )(?<!medical )crews?|crew ?members|sailors?|seafarers?|mariners?|shipping|"
           r"straits?|bab[ -](?:el|al)[ -]manda?e?b|naval|navy|maritime)\b|"
           + _SHIP_AR + "|" + _PORT_AR + r"|مضيق|باب المندب|الملاح[ةه]|بحار[ةه]|طاقم (?:ال)?(?:سفين|ناقل)|حامل[ةه] (?:ال)?طائرات")
_SEA_NAME = _rx(r"\bred sea\b|\bgulf of aden\b|\barabian sea\b|البحر ال[أا]حمر|خليج عدن|البحر العربي")

# Phrases on the shipping list that say nothing about the sea.
OPEN_WORDS = frozenset((
    'launching attack', 'firing on', 'threaten to close', 'no safe passage', 'passage denied',
    'ارسلنا الصاروخ', 'إصابة مباشرة', 'بيان القوات المسلحة اليمنية', 'عملية عسكرية', 'عملية نوعية',
    'طائرة مسيرة', 'مسيرات', 'أم الرشراش'))
# Mines are laid on land too. Here the name of the sea is enough.
MINE_WORDS = frozenset(('mines detonated', 'we have laid mines', 'placing mines', 'mines deployed', 'will mine', 'threaten to mine'))


def _clean(headline):
    return ' '.join(str(headline or '').replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"').split())


def names_sea(phrase, headline):
    """May this phrase set the shipping line at L3 or higher in this headline?"""
    if phrase not in OPEN_WORDS and phrase not in MINE_WORDS:
        return True
    h = _clean(headline)
    return bool(_SEA.search(h)) or (phrase in MINE_WORDS and bool(_SEA_NAME.search(h)))


_HOU = r"(?:houthis?|huthis?|ansar ?allah|ansarullah|saree|yemen(?:'s|i)? (?:rebels|armed forces))"
# A new statement starts here: "claim attacks on energy sites, WARN Red Sea ports" is no claim of an attack on a port.
_TURN = (r"(?!(?:warn\w*|threat\w*|demand\w*|tell|tells|told|order\w*|call|calls|called|urg\w*|evacuat\w*|after|as|amid|while|when|near|before|from|for|to|ahead|denie[sd]|deny|condemn\w*|by|off|reach\w*|clos\w*|reopen\w*|leav\w*)\b)")
_W = r"(?:" + _TURN + r"[\w'&-]+,? )"
_SEA_TARGET = r"(?:%s|%s)\b(?! (?:sudan|said|moresby|harcourt|workers?|city|authority|revenues?|fees?|dues|taxes|income|traders?|trade|staff|unions?|customs|operators?))" % (_SHIP, _PORT)
_HIT = r"(?:attack(?:s|ed)?|str(?:ike|ikes|uck)|hits?|target(?:s|ed)?|bomb(?:s|ed)?|shell(?:s|ed)?|fire[sd]? (?:on|at)|damage[sd]?|sinks?|sank|seiz(?:e|es|ed)|board(?:s|ed)?|hijack(?:s|ed)?|set (?:fire to|ablaze))"
_ATTACK = [
    # Houthis claim attacks on Saudi ports / Houthis say they struck Jeddah port
    _rx(r"\b%s (?:[\w'-]+ ){0,2}?(?:claim(?:s|ed)?|say|says|said|announce[sd]?|admit(?:s|ted)?) (?:(?!saudi|coalition|us\b|u\.s|israel|american|uk\b|british)%s){0,4}?(?:attacks?|strikes?|operations?|hits?|targeting|targeted|attacked|struck|damaged|sank|seized) %s{0,7}?%s" % (_HOU, _W, _W, _SEA_TARGET)),
    _rx(r"\b%s (?:[\w'-]+ ){0,2}?(?:claim(?:s|ed)?|tak(?:e|es)|took) responsibility for %s{0,5}?(?:on|against|at) %s{0,5}?%s" % (_HOU, _W, _W, _SEA_TARGET)),
    _rx(r"\b%s (?:[\w'-]+ ){0,1}?(?:launch(?:es|ed)?|fire[sd]?) (?:[\w-]+ ){0,4}?(?:missiles?|drones?|rockets?) (?:at|on|against|toward|towards) %s{0,5}?%s" % (_HOU, _W, _SEA_TARGET)),
    # Houthis attack ship / Houthi missile hits tanker / Houthi attack on port
    _rx(r"(?<!help )(?<!helps )(?<!helped )(?<!helping )(?<!let )(?<!lets )\b%s (?:(?:rebels?|forces|fighters|militants?|group|militia|navy|cruise|ballistic|sea|naval|explosive|missiles?|drones?|boats?|again|also) ){0,3}?%s (?:%s{0,4}?)%s" % (_HOU, _HIT, _W, _SEA_TARGET)),
    _rx(r"\b%s (?:(?:rebels?|missile|drone|naval|suspected|new|deadly|launch(?:es|ed)?|carr(?:y|ied) out|a|an|fresh) ){0,3}?(?:attacks?|strikes?|raids?|assaults?) (?:on|against) %s{0,5}?%s" % (_HOU, _W, _SEA_TARGET)),
    _rx(r"\b%s\b.{0,40}? (?:hit|struck|attacked|targeted|damaged|seized|sunk|set ablaze) (?:[\w'-]+ ){0,3}?by (?:the )?(?:yemen'?s? )?%s" % (_SEA_TARGET, _HOU)),
    # a ship is hit (the headline names Yemen or the Houthis, the tracker checks that)
    _rx(r"(?<!houthi )(?<!truck )(?<!road )(?<!water )\b%s (?:is |was |reported |reportedly )?(?:hit|struck|attacked|ablaze|set on fire|sunk)\b(?! (?:hard )?(?:by|with) (?:[\w-]+ ){0,2}?(?:delays?|costs?|fees?|taxes|tax|strikes? over|shortages?|insurance|sanctions|tariffs|inflation|crisis|war|prices?|rates?|storm|waves?|congestion)\b)(?! (?:by|in) (?:(?:a|the|an|saudi|israeli|us|american) )*(?:u\.?s\.?|american|israel\w*|saudi\w*|coalition|air ?strikes?|storm|waves?)\b)" % _SHIP),
    _rx(r"(?:الحوثي\w*|القوات المسلحة اليمنية|سريع)(?:(?!التحالف|السعودية ت|واشنطن|يهد|تهد|يتوعد|توعد|سن).){0,60}?(?:استهدفنا|استهداف|[يت]ستهدف\w*|استهدف\w*|هجوم\S*|هاجم\w*|قصف\w*|ضرب\w*|أصاب\w*|احتجاز|الاستيلاء) (?:(?!السعودي[ةه]|التحالف|إسرائيل|أمريكا|أمريكي|واشنطن|العدو|العدوان)\S+ ){0,3}?(?:%s|%s)(?! (?:المرتبط|التابع))" % (_SHIP_AR, _PORT_AR)),
    _rx(r"(?:استهداف|إصابة|تعرض|هجوم حوثي على) (?:\S+ ){0,2}?(?:سفين[ةه]|ناقل[ةه]|ميناء|موانئ)(?! جند)"),
]
_EVAC = r"evacuat(?:e|es|ed|ion|ions|ing)"
_THREAT = [
    _rx(r"\b(?:threat(?:en|ens|ened|ening)|warn(?:s|ed|ing)?|will (?:target|strike|attack|hit|sink)|vow(?:s|ed)? to (?:target|strike|attack|hit|sink|close)) (?:(?!of|as|after|that|about|over|amid)[\w'&-]+ ){0,4}?%s" % _SEA_TARGET),
    _rx(r"\b%s\b.{0,60}?\b%s\b|\b%s\b.{0,60}?\b%s\b" % (_EVAC, _SEA_TARGET, _SEA_TARGET, _EVAC)),
    _rx(r"\b%s (?:[\w'-]+ ){0,1}?(?:tell|tells|told|order|orders|ordered|urge|urges|urged) (?:[\w'-]+ ){0,4}?%s to (?:leave|avoid|stay away|keep away|turn back|stop|halt)" % (_HOU, _SHIP)),
    _rx(r"(?<!\w)(?:و|ب|ل)?(?:إخلاء|تحذ\w+|يحذ\w+|تهد\w+|يهد\w+|يطالب\w*|نطالب|سنستهدف) (?:\S+ ){0,4}?(?:%s|%s)" % (_SHIP_AR, _PORT_AR)),
]
# Hodeidah, Ras Isa and Salif are the ports the Houthis hold. An attack on them is an attack on the Houthis.
_THEIR_PORT = _rx(r"\b(?:al-?)?(?:hodeidah|hodeida|hudaydah|ras ?-?isa|salif)(?:'s)? ports?\b|\bports? (?:of|in|at) (?:al-?)?(?:hodeidah|hodeida|hudaydah|ras ?-?isa|salif)\b|(?:ال)?(?:ميناء|موانئ) (?:ال)?(?:حديد[ةه]|رأس عيسى|صليف)")
_ANY_HOU = _rx(r"\b%s\b|الحوثي|القوات المسلحة اليمنية|أنصار الله" % _HOU)
# Somebody else speaks right before the threat: "US warns ships off Yemen after Houthi attack".
_OTHER = _rx(r"(?:\b(?:us|u\.s\.|uk|ukmto|imo|un|washington|trump|centcom|pentagon|navy|israel|saudi(?: arabia)?|coalition|eu|iran|egypt|insurers?|agency|officials?|analysts?|experts?|companies|maersk|report)|التحالف|السعودية|واشنطن|هيئة|الأمم المتحدة) ?$")


def level(headline):
    """4 = a Houthi attack on a port or a ship, or a ship hit. 3 = a Houthi threat to them. 0 = neither."""
    h = _THEIR_PORT.sub('there', _clean(without_denied_attack(_clean(headline))))
    if any(rx.search(h) for rx in _ATTACK):
        return 4
    if _ANY_HOU.search(h):
        for rx in _THREAT:
            m = rx.search(h)
            if m and not _OTHER.search(h[:m.start()].rstrip()):
                return 3
    return 0
