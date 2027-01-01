"""
israel_strike.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 1 January 2027

A HOUTHI STRIKE ON ISRAEL, READ FROM THE HEADLINE.

The red line "Houthi Ballistic Missile at Israel" now needs a strike on Israel. The list of strike phrases has
the Saudi campaign as the news agencies word it, and only three English phrases for Israel. So
    Houthi missile hits Israel / Houthi missile strike kills two in Tel Aviv / IDF intercepts missile launched from Yemen
were not read. level(headline) reads them on the scale that the Saudi headlines already have:
    5 = it landed or did harm, or an outlet reports an attack on a place in Israel
    4 = fired at Israel, stopped on the way, or only the Houthis say so
    3 = the Houthis threaten it
    0 = none of these: an Israeli strike on Yemen, a ship, a halt to attacks, a denial, an old attack, a mere possibility
Only the headline is read. The two-outlet check comes after this.
"""
import re

from strike_denials import without_denied_attack

__version__ = '1.0.0'


def _rx(p):
    return re.compile(p, re.I)


_HOU = r"(?:houthis?|huthis?|ansar ?allah|ansarullah|yemen(?:'s|i)? (?:rebels|armed forces))"
_FROM = r"(?:(?:launched|fired|coming|shot|sent|arriving) (?:from|by|at (?:it|israel) from) (?:the )?(?:yemen|houthis?)|from yemen|by (?:yemen'?s? )?(?:the )?houthis?)"
_PLACE = (r"(?:(?:southern |central |northern )?israel(?:'s)?(?![ -](?:linked|owned|bound|affiliated|flagged|ship|vessel|tanker|hayom|national|says|said|warns|vows|strikes|attacks|hits|bombs|kills))|israeli (?!ship|vessel|tanker|cargo|linked|owned|strike|air ?(?:strike|raid|force)|raid|attack|bomb|military says|army says)(?:cit(?:y|ies)|towns?|territory|airports?|airbases?|air bases?|bases?|soil|ports?|hotels?|homes?|targets?|sites?|power (?:plant|station)s?)"
          r"|tel aviv|eilat|haifa|jaffa|ashdod|ashkelon|beer ?sheva|beersheba|jerusalem(?! post)|dimona|ramon airport|ben[ -]gurion|negev)\b")
_WEAPON = r"(?:(?:hypersonic |ballistic |cruise |explosive |suicide )?(?:missiles?|drones?|rockets?|uavs?|projectiles?))"
_HARM = r"(?:hits?|struck|strikes?|lands?|landed|slam(?:s|med)?|crash(?:es|ed)?|impact(?:s|ed)?|explod(?:es|ed)|kill(?:s|ed)?|injur(?:es|ed|ing)|wound(?:s|ed|ing)?|damag(?:es|ed))"
_STOP = _rx(r"\b(?:intercept\w*|shot down|shoots? down|downed|downs|thwart\w*|foil\w*|repel\w*|destroyed (?:a |the )?" + _WEAPON + r"|fell short|falls short)\b")
_CLAIM = _rx(r"\b%s (?:[\w'-]+ ){0,2}?(?:claims?|claimed|say|says|said|announce[sd]?|tak(?:e|es)|took)\b" % _HOU)
_MAYBE = _rx(r"\b(?:could|may|might|would|if|whether|possible|potential|fears? of|braces?|prepar\w+ for|ready to|readies|drill|exercise|simulat\w+|unless|until|can)\b")
_OFF = _rx(r"\b(?:halt\w*|suspend\w*|stop(?:s|ped)?|paus\w*|ceas(?:e|es|ed|ing)|end(?:s|ed)?|no longer|refrain\w*) (?:[\w'-]+ ){0,4}?(?:attacks?|strikes?|fire|operations?|launches)\b|\b(?:anniversary|years? (?:ago|on|after|since)|a year|last year|in 20(?:1\d|2[0-5])|recap|history of|timeline|looks? back|lessons|what (?:we|you|to)|explain\w*|q&a)\b")
_THREAT = _rx(r"\b%s (?:[\w'-]+ ){0,3}?(?:threat(?:en|ens|ened)|vow(?:s|ed)?|warn(?:s|ed)?|pledg(?:e|es|ed)|promis(?:e|es|ed)) (?:[\w'-]+ ){0,7}?%s" % (_HOU, _PLACE))
_ACT = [
    # Houthi missile hits Israel / Houthi missile strike kills two in Tel Aviv / Houthis attack Eilat with drones
    _rx(r"\b%s (?:[\w'-]+ ){0,6}?(?:%s|attack(?:s|ed)?|target(?:s|ed|ing)?|fire[sd]?|launch(?:es|ed)?|bomb(?:s|ed)?|operations?)\b (?:(?!saudi|riyadh|ship|vessel|tanker|taiz|marib|uae|by|for|after|as|amid|while|following|over|despite)[\w'&-]+,? ){0,7}?%s" % (_HOU, _HARM, _PLACE)),
    _rx(r"\b%s[ -](?:[\w'-]+ ){0,2}?%s (?:[\w'-]+ ){0,2}?%s\b" % (_HOU, _WEAPON, _PLACE)),
    # missile from Yemen hits central Israel / missile fired from Yemen lands near Ben Gurion
    _rx(r"\b%s %s (?:(?!saudi|riyadh|taiz)[\w'&-]+,? ){0,6}?%s" % (_WEAPON, _FROM, _PLACE)),
    # Tel Aviv hit by Houthi missile / two killed in Tel Aviv by missile from Yemen
    _rx(r"\b%s (?:(?!saudi|riyadh|taiz|strikes|bombs|attacks|hits|in yemen|says?|said)[\w'&-]+,? ){0,4}?(?:hit|struck|attacked|targeted|killed|injured|wounded|hurt|damaged|under|by|in|from|after) (?:(?!saudi|riyadh|taiz|yemen|strikes|says?|said)[\w'&-]+,? ){0,3}?(?:%s (?:[\w-]+ ){0,2}?%s|%s (?:[\w-]+ ){0,2}?(?:attack|strike|barrage|missile|drone))" % (_PLACE, _WEAPON, _FROM, _HOU)),
]
# The Israeli army or Israel stops a missile from Yemen: no place is named, and the target is plain.
_ISR_STOPS = _rx(r"\b(?:israel|idf|israeli (?:military|army|air force|air defen[cs]es?|navy|defen[cs]es?)|iron dome|arrow)\b (?:[\w'-]+ ){0,5}?(?:intercept\w*|shot down|shoots? down|downs?|downed) (?:[\w'-]+ ){0,6}?(?:%s (?:[\w-]+ ){0,2}?%s|%s (?:[\w-]+ ){0,2}?%s)" % (_WEAPON, _FROM, _HOU, _WEAPON))
_SHIP = _rx(r"\b(?:ships?|vessels?|tankers?|carriers?|freighters?)\b")

_AR_PLACE = r"(?:ب|ل|في )?(?:تل [أا]بيب|[إا]يلات|[أا]م الرشراش|حيفا|يافا|مطار بن غوريون|بن غوريون|[إا]سرائيل|النقب|عسقلان|[أا]سدود|القدس المحتلة)(?!ي)"
_AR_HOU = r"(?:الحوثي\w*|حوثي\w*|القوات المسلحة اليمنية|[أا]نصار الله|من اليمن|سريع)"
_AR_ACT = _rx(r"%s.{0,70}?(?:استهد\w+|[يت]ستهدف\w*|قصف\w*|[يت]قصف\w*|هجوم\w*|هاجم\w*|[يت]هاجم\w*|[أا]طل[قا]\w*|[يت]طلق\w*|صاروخ\w*|مسي\S?ر\w*).{0,45}?%s|(?:صاروخ\w*|هجوم|هجمات|مسي\S?ر\w*) .{0,30}?%s.{0,40}?%s" % (_AR_HOU, _AR_PLACE, _AR_HOU, _AR_PLACE))
_AR_THREAT = _rx(r"(?:يهدد\w*|تهدد|تهديد\w*|يتوعد\w*|توعد\w*|سنستهدف|يلوح\w*)")
_AR_STOP = _rx(r"(?:اعتراض|[تي]عترض|اعترض|[إا]سقاط|تصد)")
_AR_HARM = _rx(r"(?:مقتل|قتل[ىي]?|[إا]صابة \S*(?:شخص|[إا]سرائيلي|مستوطن)|جرح[ىي]|سقوط صاروخ|سقط صاروخ|[أا]ضرار)")
_AR_ISR_ACTS = _rx(r"(?:غارات|غارة|قصف|هجوم|عدوان|ضربات) [إا]سرائيلي|[إا]سرائيل (?:تقصف|تشن|تستهدف|تهاجم|تغتال)|جيش الاحتلال يقصف|سفين|سفن|ناقل|وقف|تعليق")


def level(headline):
    """5 = a Houthi strike on Israel landed. 4 = fired, stopped or only claimed. 3 = threatened. 0 = none."""
    h = ' '.join(str(headline or '').replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', ' ').replace('\u201d', ' ').split())
    h = ' '.join(without_denied_attack(h).split())
    h = re.sub(r"\b(?:riyadh|jeddah|saudi arabia|the uae|uae|abu dhabi)(?:,| and|, and) (?:on |at )?(?=%s)" % _PLACE, '', h, flags=re.I)   # "attacks on Riyadh and Tel Aviv"
    h = re.sub(r"\bnot (?:on |at |against )?%s" % _PLACE, ' ', h, flags=re.I)
    if re.search(r'[\u0600-\u06ff]', h):
        if not _AR_ACT.search(h) or _AR_ISR_ACTS.search(h):
            return 0
        if _AR_THREAT.search(h):
            return 3
        return 5 if _AR_HARM.search(h) and not _AR_STOP.search(h) else 4
    if _OFF.search(h):
        return 0
    if _THREAT.search(h):
        return 3
    if _ISR_STOPS.search(h) and not _MAYBE.search(h):
        return 4
    hit = next((m for m in (rx.search(h) for rx in _ACT) if m), None)
    if not hit or _SHIP.search(hit.group(0)) or _MAYBE.search(h[:hit.end()]):
        return 0
    if _STOP.search(h) or _CLAIM.search(h) or not re.search(r"\b(?:%s|attack(?:s|ed)?)\b" % _HARM, hit.group(0), re.I):
        return 4
    return 5
