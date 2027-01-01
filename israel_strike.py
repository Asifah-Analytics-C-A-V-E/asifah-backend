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


_OTHER_PLACES = (r"(?:saudi|riyadh|jeddah|jizan|jazan|najran|abha|dammam|dhahran|yanbu|aramco|taiz|marib|aden\b|sanaa|hodeidah|uae|emirates|abu dhabi|dubai|kuwait|bahrain|qatar|doha|jordan|egypt)")


def _rx(p):
    return re.compile(p.replace('OTHER_', _OTHER_PLACES), re.I)


_HOU = r"(?:houthis?|huthis?|ansar ?allah|ansarullah|yemen(?:'s|i)? (?:rebels|armed forces))"
_FROM = r"(?:(?:launched|fired|coming|shot|sent|arriving) (?:from|by|at (?:it|israel) from) (?:the )?(?:yemen|houthis?)|from yemen|by (?:yemen'?s? )?(?:the )?houthis?)"
_PLACE = (r"(?:(?:southern |central |northern )?israel(?:'s)?(?![ -](?:linked|owned|bound|affiliated|flagged|ship|vessel|tanker|hayom|national|says|said|warns|vows|strikes|attacks|hits|bombs|kills))|israeli (?!ship|vessel|tanker|cargo|linked|owned|strike|air ?(?:strike|raid|force)|raid|attack|bomb|military says|army says)(?:cit(?:y|ies)|towns?|territory|airports?|airbases?|air bases?|bases?|soil|ports?|hotels?|homes?|targets?|sites?|power (?:plant|station)s?)"
          r"|tel aviv|eilat|haifa|jaffa|ashdod|ashkelon|beer ?sheva|beersheba|jerusalem(?! post)|dimona|ramon airport|ben[ -]gurion|negev)\b")
_WEAPON = r"(?:(?:hypersonic |ballistic |cruise |explosive |suicide )?(?:missiles?|drones?|rockets?|uavs?|projectiles?))"
_HARM = r"(?:hits?|struck|strikes?|lands?|landed|slam(?:s|med)?|crash(?:es|ed)?|impact(?:s|ed)?|explod(?:es|ed)|kill(?:s|ed)?|injur(?:es|ed|ing)|wound(?:s|ed|ing)?|damag(?:es|ed))"
# A new statement with Israel in it: "Houthi missile hits Riyadh, Israel condemns attack". It goes, unless it says
# that Israel was hit too.
_ASIDE = _rx(r"(?:\s*[,;:|]|\s+[-\u2013\u2014]+|\s+(?:as|while|and|but|when|with|amid|after|before))\s+(?:in )?(?:the )?(?:israel(?:is?)?|%s|idf)\b(?!\s+(?:is |was |are |were |also |too )?(?:hit|struck|attacked|targeted|under (?:fire|attack)|(?:and|or) (?:%s|OTHER_)|with|by|in|from|injur\w+|wound\w+|kill\w+|injures|kills)\b)(?=\s+\S)[^,;]*" % (_PLACE, _PLACE))
_ISR_ARMY = r"(?:israel|idf|israeli (?:military|army|air force|air defen[cs]es?|navy|defen[cs]es?))"
_SIRENS = _rx(r"\b(?:sirens?|explosions?|blasts?|alarms?|air[ -]raid alerts?|shelters?)\b.{0,40}?\b%s.{0,40}?\b(?:houthis?|yemen)\b|\b%s.{0,30}?\b(?:sirens?|explosions?|blasts?|alarms?|shelters?)\b.{0,40}?\b(?:houthis?|yemen)\b|\b(?:houthis?|yemen)\b.{0,50}?\b(?:sirens?|explosions?|blasts?|alarms?|shelters?)\b.{0,25}?\b%s" % (_PLACE, _PLACE, _PLACE))
_STOP = _rx(r"\b(?:intercept(?:s|ed|ing|ion|ions)?|shot down|shoots? down|downed|downs|thwart\w*|foil\w*|repel\w*|destroyed (?:a |the )?" + _WEAPON + r"|fell short|falls short)\b")
_OTHER_ARMS = _rx(r"\b(?:hezbollah|hizballah|hizbullah|hamas|iran(?:ian)?|lebanon|gaza)\b")
_SOMEWHERE = _rx(r"\b(?:in|at|on|hits?|strikes?|struck) (?:the )?(?:[\w'-]+ ){0,2}?(?:OTHER_|aqaba|sinai|taba|gulf|red sea|open area in (?:jordan|egypt))\b(?!.*\b%s.*\b%s)" % (_PLACE, _PLACE))
_WAS_STOPPED = _rx(r"\b(?:was|were|been) (?:intercepted|shot down|downed)\b")
_CLAIM = _rx(r"\b%s (?:[\w'-]+ ){0,2}?(?:claims?|claimed|say|says|said|announce[sd]?|tak(?:e|es)|took)\b" % _HOU)
_MAYBE = _rx(r"\b(?:could|may|might|would|if|whether|possible|potential|fears? of|braces?|prepar\w+ for|ready to|readies|drill|exercise|simulat\w+|unless|until|can)\b")
_OFF = _rx(r"\b(?:halt\w*|suspend\w*|stop(?:s|ped)?|paus\w*|ceas(?:e|es|ed|ing)|end(?:s|ed)?|no longer|refrain\w*) (?:[\w'-]+ ){0,4}?(?:attacks?|strikes?|fire|operations?|launches)\b|\b(?:anniversary|years? (?:ago|on|after|since)|a year|last year|in 20(?:1\d|2[0-5])|recap|history of|timeline|looks? back|lessons|what (?:we|you|to)|explain\w*|q&a)\b")
_THREAT = _rx(r"\b%s (?:[\w'-]+ ){0,3}?(?:threat(?:en|ens|ened)|vow(?:s|ed)?|warn(?:s|ed)?|pledg(?:e|es|ed)|promis(?:e|es|ed)) (?:[\w'-]+ ){0,7}?%s" % (_HOU, _PLACE))
_ACT = [
    # Houthi missile hits Israel / Houthi missile strike kills two in Tel Aviv / Houthis attack Eilat with drones
    _rx(r"\b%s (?:[\w'-]+ ){0,6}?(?:%s|attack(?:s|ed)?|target(?:s|ed|ing)?|fire[sd]?|launch(?:es|ed)?|bomb(?:s|ed)?|operations?)\b (?:(?!OTHER_|ship|vessel|tanker|by|for|after|as|amid|while|following|over|despite)[\w'&-]+,? ){0,7}?%s" % (_HOU, _HARM, _PLACE)),
    # Houthi missile breaches Israeli defenses, hits Haifa
    _rx(r"\b%s[ -](?:[\w'-]+ ){0,2}?%s (?:(?!OTHER_)[\w'-]+,? ){1,5}?%s (?:(?!OTHER_|ship|vessel|tanker|by|for|after|as)[\w'&-]+ ){0,3}?%s" % (_HOU, _WEAPON, _HARM, _PLACE)),
    # one killed in Tel Aviv drone attack claimed by Houthis
    _rx(r"\b%s (?:[\w-]+ ){0,2}?(?:attacks?|strikes?|blasts?|explosions?) (?:[\w'-]+ ){0,2}?(?:claimed by|blamed on|by) (?:yemen'?s? )?(?:the )?houthis?" % _PLACE),
    _rx(r"\b%s[ -](?:[\w'-]+ ){0,2}?%s (?:[\w'-]+ ){0,2}?%s\b" % (_HOU, _WEAPON, _PLACE)),
    # missile from Yemen hits central Israel / missile fired from Yemen lands near Ben Gurion
    _rx(r"\b%s %s (?:(?!OTHER_)[\w'&-]+,? ){0,6}?%s" % (_WEAPON, _FROM, _PLACE)),
    # Tel Aviv hit by Houthi missile / two killed in Tel Aviv by missile from Yemen
    _rx(r"\b%s (?:(?!OTHER_|strikes|bombs|attacks|hits|in yemen|says?|said)[\w'&-]+,? ){0,4}?(?:hit|struck|attacked|targeted|killed|injured|wounded|hurt|damaged|under|by|in|from|after) (?:(?!OTHER_|yemen|strikes|says?|said)[\w'&-]+,? ){0,3}?(?:%s (?:[\w-]+ ){0,2}?%s|%s (?:[\w-]+ ){0,2}?(?:attack|strike|barrage|missile|drone))" % (_PLACE, _WEAPON, _FROM, _HOU)),
]
# The Israeli army or Israel stops a missile from Yemen: no place is named, and the target is plain.
_ISR_STOPS = _rx(r"\b(?:israel|idf|israeli (?:military|army|air force|air defen[cs]es?|navy|defen[cs]es?)|iron dome|arrow)\b (?:[\w'-]+ ){0,5}?(?:intercept\w*|shot down|shoots? down|downs?|downed) (?:[\w'-]+ ){0,6}?(?:%s (?:[\w-]+ ){0,2}?%s|%s (?:[\w-]+ ){0,2}?%s)" % (_WEAPON, _FROM, _HOU, _WEAPON))
# IDF: Missile launched from Yemen shot down over Red Sea
_ARMY_SAYS = _rx(r"\b%s\b.{0,25}?\b%s %s\b.{0,30}?\b(?:intercept\w*|shot down|downed|fell|falls|detected|identified)\b|\b%s %s (?:[\w'-]+ ){0,3}?(?:intercepted|shot down|downed)\b.{0,30}?\b(?:israel|idf|israeli (?:army|military))\b" % (_ISR_ARMY, _WEAPON, _FROM, _WEAPON, _FROM))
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
    whole = h
    # "lands in Aqaba, near Israel's Eilat": the place that was hit is the first one
    h = re.sub(r"(?<=\w),? (?:near|close to|next to|across from|bordering|opposite|not far from|north of|south of) (?:the )?(?:border with )?%s(?: %s)?(?=\W|$)" % (_PLACE, _PLACE),
               lambda m: m.group(0) if not _SOMEWHERE.search(h[:m.start()]) else ' ', h, flags=re.I)
    h = ' '.join(_ASIDE.sub(' ', h).split())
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
    elsewhere = re.search(r"\b(?:at|on|toward|towards|to|hits?|near|over) (?:[\w'-]+ ){0,2}?" + _OTHER_PLACES, h, re.I)
    if _ISR_STOPS.search(h) and not _MAYBE.search(h) and not elsewhere:
        return 4
    hit = next((m for m in (rx.search(h) for rx in _ACT) if m), None)
    if not hit and not elsewhere and not _MAYBE.search(h) and ((_SIRENS.search(h) and not _OTHER_ARMS.search(whole)) or _ARMY_SAYS.search(whole)):
        return 4
    if not hit or _SHIP.search(hit.group(0)) or _MAYBE.search(h[:hit.end()]):
        return 0
    if _STOP.search(h) or _WAS_STOPPED.search(whole) or _CLAIM.search(h) or not re.search(r"\b(?:%s|attack(?:s|ed)?)\b" % _HARM, hit.group(0) + (' hit' if 'direct hit' in h.lower() else ''), re.I):
        return 4
    return 5
