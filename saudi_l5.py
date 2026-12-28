"""
saudi_l5.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 28 December 2026

WHAT TAKES SAUDI ARABIA TO L5

The site owner's rule (Dec 28 2026). L5 means that the event changes the region, not only that the war
is bad. Two or more outlets must report one of these as done:

  iran      Iran itself, and not only the Houthis, hits Saudi Arabia with deaths or damage
  exports   an attack stops a large part of the oil exports for more than a day
  town      Houthi forces take a Saudi town or city
  water     an attack cuts the water of a large city
  toll      one attack in Saudi Arabia kills 50 or more people

It counts for 7 days after the newest such report, and it stops at once when two outlets report that it
is over (the exports are back, the town is retaken). The shared level rule (level_gate.py) then asks for
one more sign, such as talk that has risen since last week or several active threads. Without it, the
level is L4.

STAYS L4: missiles and drones shot down, debris that kills a few people, or a fire at one plant with no
loss of exports.

NEVER COUNTS: a plan, a threat, a denial, a drill, an anniversary (Abqaiq, September 2019), and one
side's claim. "Saudi Arabia blames Iran" is an accusation. "Aramco says exports stopped" is Saudi
Arabia's report of its own loss, so it counts.
"""

import re

import act_watch as W

__version__ = '1.0.0'


def _rx(p):
    return re.compile(p, re.I)


_SITES = r"(?:abqaiq|ras tanura|khurais|ghawar|jubail|yanbu|dhahran|dammam|jizan|jazan|najran|abha|jeddah|riyadh|neom|tabuk|khobar|taif|mecca|medina|shaybah|safaniya|king (?:khalid|fahd|abdulaziz|faisal)|prince sultan)"
_KSA = r"(?:saudi(?:s|'s)?(?: arabia(?:n|'s)?)?|(?:the )?kingdom|aramco|" + _SITES + r")"
_DATELINE = r"saudi arabia|saudi|riyadh|jeddah|iran|yemen|middle east|gulf|breaking|houthis? attacks?|oil"
_OWN = r"\bsaudi\b|\briyadh\b|\baramco\b|\benergy ministry\b|\bcivil defen[cs]e\b|\bspa\b"      # its own loss, in its own words

# ── Iran itself ──
_IRAN = r"(?<!anti-)\b(?:iran(?:ian|'s)?|irgc|tehran|revolutionary guards?)(?![-\w]| ?(?:backed|aligned|linked|allied|made|supplied|supported|armed|sponsored|trained|funded|proxies|proxy))"
_HARM = r"(?:kill(?:s|ed|ing)?|wound(?:s|ed|ing)?|injur(?:e|es|ed|ing)|dead|deaths|damag(?:e|es|ed|ing)|destroy(?:s|ed|ing)?|ablaze|on fire|sets? fire|burn(?:s|ing)?|crater\w*)"
_ARMS = r"(?:(?:ballistic |cruise |hypersonic |attack |kamikaze |shahed )*(?:missiles?|drones?|rockets?|warplanes?|jets?|air ?strikes?|strikes?|attacks?|barrages?|salvos?|bombs?))"
_HITS = r"(?:hits?|struck|strikes?|slams? into|slammed into|pounds?|pounded|bombs?|bombed|sets? (?:ablaze|alight|fire to))"
_SITE = r"(?:(?:saudi(?: arabia(?:n|'s)?)?|aramco|the kingdom's|riyadh|" + _SITES + r")(?:'s)? (?:[\w-]+ ){0,3}?(?:refiner(?:y|ies)|plants?|facilit(?:y|ies)|terminals?|fields?|pipelines?|ports?|airports?|air ?bases?|bases?|power stations?|desalination|headquarters|city|cities|sites?|targets|hospital|buildings?|towers?)|" + _SITES + r"\b)"
_IRAN_RX = [_rx(_IRAN + r"(?:'s)? (?:[\w-]+ ){0,3}?" + _HITS + r" (?!near\b|off\b|back\b|out\b)(?:[\w'-]+ ){0,4}?" + _SITE),
            _rx(_IRAN + r"(?:'s)? (?:[\w-]+ ){0,3}?" + _ARMS + r".{0,60}?\b(?:saudi|riyadh|aramco|the kingdom|" + _SITES + r")\b.{0,70}?\b" + _HARM + r"\b"),
            _rx(_IRAN + r"(?:'s)? (?:[\w-]+ ){0,3}?" + _ARMS + r".{0,30}?\b" + _HARM + r"\b.{0,60}?\b(?:in|at|near) (?:the )?(?:[\w'-]+ ){0,3}?(?:saudi|riyadh|aramco|kingdom|" + _SITES + r")\b"),
            _rx(r"\b(?:\w+ )?" + _HARM + r"\b.{0,40}?\b(?:in|by|after|from) (?:an? |the )?" + _IRAN + r"(?:'s)? (?:[\w-]+ ){0,2}?" + _ARMS + r" (?:on|in|at|against|hits?|strikes?) (?:[\w'-]+ ){0,3}?(?:saudi|riyadh|aramco|" + _SITES + r")\b"),
            _rx(_IRAN + r" (?:[\w-]+ ){0,2}?(?:attacks?|attacked|bombs?|bombed|strikes?|struck|hits?) (?:saudi arabia|riyadh|aramco|the kingdom)\b.{0,60}?\b" + _HARM + r"\b")]
_NOT_IRAN = _rx(r"\bhouthis?\b|\bhuthis?\b|\bproxy\b|\bproxies\b|\byemen\w*\b|\biraq\w*\b|\bmilitias?\b|\bintercept\w*|\bshot down\b|\bdowned\b|\bshoots? down\b|\bno (?:damage|casualties|injuries|deaths|one)\b|\bwithout (?:damage|casualties)\b|"
                r"\b(?:strikes?|struck) (?:a |the |new )?(?:deal|balance|tone|note|chord|agreement|pact)\b|\bstrikes? on iran\b|\bin iran\b|\bsaudi (?:strikes?|jets|attacks?)\b|\bon (?:us|u\.s\.|israeli?) \b(?!.*saudi)|\bcyber\w*|\bverbal\w*|\bcondemn\w*|"
                r"\b(?:hits?|slams?|attacks?) (?:out|back|ties|deal|plan|summit|pact|proposal|crown prince|media)\b|\bhackers?\b|\bpilgrims?\b|\bprices?\b")

# ── the exports stop ──
_EXPORTS = r"(?:(?:saudi(?: arabia(?:n|'s)?)?|aramco(?:'s)?|the kingdom's|kingdom's|riyadh's)(?: [\w'-]+){0,3}? (?:exports?|shipments?|loadings?|cargoes)|(?:oil|crude) (?:exports?|shipments?|loadings?) (?:from|at|by|of|out of) (?:saudi arabia|the kingdom|aramco|ras tanura|yanbu)|exports? of saudi (?:oil|crude))"
_STOP = (r"(?:(?:halt(?:s|ed|ing)?|stop(?:s|ped|ping)?|suspend(?:s|ed|ing)?|suspension|freez(?:e|es|ing)|froze(?:n)?|cease[sd]?|shut(?:s|ting)?(?: down| in)?|paralys\w+|paralyz\w+|cripple[sd]?|knock(?:s|ed)? out|(?:at a )?standstill|cut off|offline|"
         r"(?:cut|cuts|slash(?:es|ed)?|fall|falls|fell|plunge[sd]?|drop(?:s|ped)?|down|tumble[sd]?|collapse[sd]?|reduce[sd]?|halve[sd]?) (?:\w+ ){0,3}?(?:by |to |in )?(?:(?:more than |nearly |about |almost |over |a )?(?:half|two[- ]thirds|three[- ]quarters|(?:[3-9]\d|100) ?(?:%|percent|per cent))))|halve[sd]?)")
_BY = r"\b(?:attack\w*|strikes?|struck|missiles?|drones?|bomb\w*|sabotage|houthis?|blasts?|explosions?)\b"
_EXP_RX = [_rx(_EXPORTS + r".{0,40}?\b" + _STOP + r"(?!\w)"), _rx(r"\b" + _STOP + r"(?!\w) (?:[\w%'-]+ ){0,5}?" + _EXPORTS),
           _rx(r"\b(?:saudi arabia|saudis|aramco|riyadh|the kingdom)(?: (?:is |has |was |forced to |all |its |also )*)" + _STOP + r"(?!\w) (?:(?:all|its|most|half|of|the|oil|crude|and|gas|fuel) ){0,5}?(?:exports?|shipments?|loadings?)\b"),
           _rx(r"\b(?:cuts?|slash(?:es|ed)?|reduce[sd]?|halve[sd]?) (?:[\w'-]+ ){0,2}?" + _EXPORTS + r" (?:by |to )(?:(?:more than |nearly |about |almost |over )?(?:half|two[- ]thirds|(?:[3-9]\d|100) ?(?:%|percent|per cent)))")]
_NOT_EXP = _rx(r"\bnon-oil\b|\bshares?\b|\bpartial\w*|\bbriefly\b|\bbrief\b|\bhours?\b|\bone (?:terminal|port|berth|tanker|cargo)\b|\bsome (?:oil|crude|exports?|shipments?)\b|\b(?:through|via) (?:the )?(?:red sea|bab|hormuz|strait|suez)\b|\barms?\b|\bweapons?\b|\bwheat\b|\bpetrochemical\w*|\bdates\b|\blivestock\b|\bdid not\b|\bunaffected\b|"
               r"\bnormal\w*|\bno (?:impact|disruption|effect)\b|\bto (?:iran|israel|china|india|japan|egypt|lebanon|yemen|the us|europe)\b|\bopec\b|\bquota\w*|\bvoluntary\b|\bdemand\b")
_LONGER = _rx(r"\b(?:still|remains?|second|third|fourth|fifth) (?:halted|suspended|shut|offline|stopped|day|week)\b|\b(?:for|after) (?:two|three|four|five|six|seven|several|\d+) days\b|\bfor (?:a )?(?:second|third|fourth|fifth|sixth) (?:straight |consecutive )?day\b|\bfor (?:a|one|two|three|several|\d+) weeks?\b|\bfor days\b|\bday (?:two|three|four|2|3|4)\b")
_BACK = _rx(_EXPORTS + r".{0,40}?\b(?:resum(?:e|es|ed|ing)|restart(?:s|ed)?|restored|back to normal|return(?:s|ed)?|recover(?:s|ed)?)\b|\b(?:resum(?:e|es|ed|ing|ption)|restart(?:s|ed)?|restor(?:e|es|ed)) (?:[\w'-]+ ){0,4}?" + _EXPORTS)

# ── a town falls ──
_TOWN = r"(?:(?:the )?(?:saudi |border |southern |southwestern |key |strategic |main )*(?:(?:town|city)(?: of)? (?:al-?)?(?:najran|jizan|jazan|abha|sharu?rah|samtah|khawbah|khobah|\w+)|najran|jizan|jazan|abha|khamis mushait|sharu?rah|samtah|al-?khawbah|al-?khobah|dhahran al-?janub)|(?:a |an |the |two |three )?(?:\w+ ){0,2}?saudi (?:border |southern )?(?:towns?|city|cities))"
_ENDS = r"(?=(?: (?:city|province))?(?:\W*$|[,;:.!)]| - | (?:after|as|in|from|with|amid|while|despite|following|under|during|overnight|today|on|by|since|near|leaving|killing|forcing|and|for (?:the )?(?:first|second|third|\d+|days)|residents|witnesses|say|says|un)\b))"
_HOUTHI = r"\b(?:houthis?|huthis?|ansar ?allah)(?:'s)?(?: (?:forces|fighters|troops|rebels|militants|units|movement))?"
_TAKE = r"(?:(?:have |has |had |now )?(?:seiz(?:e|es|ed)(?: control of)?|captur(?:e|es|ed)|occup(?:y|ies|ied)|overr[ua]ns?|tak(?:e|es|en) (?:full )?(?:control of|over)|took (?:full )?(?:control of|over)|take|takes|took|holds?|held|controls?))"
_TOWN_RX = [_rx(_HOUTHI + " " + _TAKE + " " + _TOWN + _ENDS), _rx(r"\b" + _TOWN + r"(?: city)? (?:falls?|fell|has fallen|(?:is |was |has been )?(?:seized|captured|occupied|overrun|taken)|under (?:the )?control) (?:to|by|of) (?:the )?" + _HOUTHI)]
_NOT_TOWN = _rx(r"\b(?:airport|airbase|air base|bases?|posts?|positions?|outposts?|checkpoints?|mountain\w*|hills?|heights|tanks?|soldiers|ship|tanker|villages?|weapons|crossing|under fire|hostage\w*|responsible)\b|\byemeni (?:town|city)\b|\bmarib\b|\baden\b|\btaiz\b|\bhodeidah\b")
_TOWN_BACK = [_rx(r"\b(?:saudi\w*|coalition)\b.{0,40}\b(?:retake|retakes|retook|recapture|recaptures|recaptured|regain|regains|regained)\b.{0,40}\b(?:town|city|najran|jizan|jazan|abha|sharu?rah|samtah)\b")]

# ── the water, or 50 dead ──
_BIG = r"(?:riyadh|jeddah|mecca|makkah|medina|dammam|khobar|taif|jubail|(?:the )?saudi capital|(?:millions|hundreds of thousands)(?: of (?:people|saudis|residents))?)"
_WATER_RX = [_rx(_BIG + r"\b.{0,40}?\b(?:without|loses?|lost|runs? out of|no) (?:\w+ ){0,2}?water\b"), _rx(r"\b(?:cuts?|cut off|knocks? out|knocked out|halts?|halted|stops?|stopped|shuts?|disrupts?|disabled?|disables) (?:off )?(?:[\w'-]+ ){0,3}?water(?: supply| supplies| service)? (?:[\w'-]+ ){0,4}?(?:to|in|for|across|of) (?:[\w'-]+ ){0,2}?" + _BIG),
             _rx(r"\b(?:leaves?|left|leaving) (?:[\w'-]+ ){0,4}?" + _BIG + r"\b.{0,25}?\bwithout (?:\w+ )?water\b"), _rx(r"\bwater (?:supply |supplies |service )?(?:to|in|for) (?:[\w'-]+ ){0,2}?" + _BIG + r"\b.{0,25}?\b(?:cut|halted|stopped|knocked out|shut)\b")]
_NOT_WATER = _rx(r"\brestor\w+|\bback on\b|\bprice\w*|\bbill\w*|\bmaintenance\b|\bflood\w*|\bleak\b|\bburst\b|\byemen\w*\b|\bsanaa\b|\bgaza\b")
_N50 = r"(?:[5-9]\d|[1-9]\d\d|[1-9],\d{3}|(?:fifty|sixty|seventy|eighty|ninety)(?:[- ]\w+)?|hundreds|scores|(?:a |one |two )?hundred)(?![\w,.%-]*\d)"
_SOME = r"(?:(?:at least|more than|over|nearly|almost|about|around|some) )?"
_IN_KSA = r"\b(?:in|on|at|near|hits?|strikes?|rocks?|inside) (?:[\w'-]+ ){0,4}?(?:saudi(?: arabia(?:'s|n)?)?|riyadh|jeddah|dammam|the kingdom|" + _SITES + r")\b"
_TOLL_RX = [_rx(r"\b(?:kill(?:s|ed|ing)?|leaves?|left) " + _SOME + _N50 + r"(?! (?:\w+ )?(?:injur\w*|wound\w*|hurt|houthis?|fighters|militants|rebels|percent|km|animals|sheep|camels))"),
            _rx(r"\b" + _SOME + _N50 + r" (?:(?!injur|wound|hurt|houthi|rebel|militant|fighter)[a-z'-]+ ){0,3}?(?:killed|dead|die|died|slain)\b"), _rx(r"\bdeath toll\b.{0,40}? (?:to|at|hits|reaches|passes|tops) " + _SOME + _N50)]
_NOT_TOLL = _rx(r"\bsaudi(?:-led)?(?: \w+){0,2}? (?:strikes?|air ?strikes?|raids?|jets|warplanes|coalition|border guards?|forces|executes?|executed|executions?)\b(?!.*\bin saudi\b)|\bexecut\w+|\bstampede\b|\bheat\w*|\bhajj\b|\bcrash\w*|\bbus\b|\bcrush\b|\bfloods?\b|\bin yemen\b|\bsanaa\b|\bsaada\b|\bhodeidah\b|\bcondemn\w*|\bcondol\w*|\bmourn\w*|\bthis (?:year|month)\b|\bso far\b|\bsince\b|\bmigrants\b.*\bborder\b")


def iran(title):
    return 'iran' if W.done(title, _IRAN_RX, dateline=_DATELINE, bar=_NOT_IRAN) and not re.search(r"\bhouthis?\b|\bproxy\b|\bblam\w+|\baccus\w+", W.flat(title), re.I) else ''


def exports(title):
    t = W.flat(title)
    if not re.search(_BY, t, re.I) or _NOT_EXP.search(t):
        return ''
    return 'exports' if W.done(t, _EXP_RX, trust=_OWN, dateline=_DATELINE) else ''


def exports_back(title):
    return bool(W.done(title, _BACK, trust=_OWN, dateline=_DATELINE))


def town(title):
    return 'town' if W.done(title, _TOWN_RX, dateline=_DATELINE, bar=_NOT_TOWN) else ''


def town_back(title):
    return bool(W.done(title, _TOWN_BACK, trust=_OWN, dateline=_DATELINE))


def water(title):
    t = W.flat(title)
    return 'water' if re.search(_BY, t, re.I) and not _NOT_WATER.search(t) and W.done(t, _WATER_RX, trust=_OWN, dateline=_DATELINE) else ''


def toll(title):
    t = W.flat(title)
    here = re.search(_IN_KSA, t, re.I) or re.match(r"\W*saudi arabia:", t, re.I)
    return 'toll' if here and re.search(_BY, t, re.I) and not _NOT_TOLL.search(t) and W.done(t, _TOLL_RX, trust=_OWN, dateline=_DATELINE) else ''


RULES = [{'id': 'iran', 'says': iran}, {'id': 'exports', 'says': exports, 'hours': 24, 'longer': lambda t: bool(_LONGER.search(W.flat(t))), 'over': exports_back},
         {'id': 'town', 'says': town, 'over': town_back}, {'id': 'water', 'says': water}, {'id': 'toll', 'says': toll}]
SAYS = {'iran': 'Iran itself hit Saudi Arabia, with deaths or damage.', 'exports': 'An attack stopped a large part of Saudi oil exports for more than a day.', 'town': 'Houthi forces took a town in Saudi Arabia.',
        'water': 'An attack cut the water of a large Saudi city.', 'toll': 'One attack in Saudi Arabia killed 50 or more people.'}
WHY = {'iran': 'The kingdom is now in the war with Iran, and the Gulf states, the US forces there and its defense partners Pakistan and T\u00fcrkiye are next to it.',
       'exports': 'Asia loses its largest supplier, and oil costs more in every country.',
       'town': 'Yemen\u2019s war is now inside the kingdom, and its defense pact with Pakistan and T\u00fcrkiye is tested.',
       'water': 'Daily life stops in a city, and Riyadh can answer with a much larger war in Yemen.',
       'toll': 'Riyadh can answer with a much larger war in Yemen, and trade through the Red Sea is at risk again.'}
RULE = ('L5 needs one of these, reported as done by two or more outlets: Iran itself hits the kingdom with deaths or damage, an attack stops a large part of the oil exports for more than a day, Houthi forces take a Saudi town, '
        'an attack cuts the water of a large city, or one attack kills 50 or more people. It also needs a second sign, such as talk that has risen since last week. Missiles that are shot down, debris that kills a few people, '
        'or a fire at one plant with no loss of exports stay at L4.')


def read(articles, redis_get, redis_set, now=None):
    """The event that takes Saudi Arabia to L5 now, or None: act_watch.watch() with these rules."""
    return next((e for e in W.watch('saudi_arabia', RULES, articles, redis_get, redis_set, now) if e['on']), None)
