"""
pirate_story.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 30 December 2026

PIRATES ARE NOT THE HOUTHIS.

Yemen's shipping line reads "vessel seized" and "crew taken" as a Houthi strike, L5. A story about Somali
pirates that also names the Houthis ("Vessel seized off Yemen by pirates, Houthis deny a role") read L5
too. Now such a story is background on that line, L2 at most.

A Houthi act on a ship counts as before, also when the same headline names pirates. So does a headline
that names a Houthi weapon, boat, strike or claim of responsibility in any way. So does a headline
that leaves open who did it ("Houthis or pirates"), one that calls the Houthis pirates, and one where a
side calls a navy pirates.

Only the headline is read, because a description often adds old Houthi attacks as background.
"""

import re

__version__ = '1.0.0'

TOP = 2


def _rx(p):
    return re.compile(p, re.I)


_PIRATES = _rx(r"\bpirates?\b|\bpirate-|\bsea bandits\b|\bsomali (?:hijackers?|gunmen|gangs?)\b|\b(?:somali|suspected) piracy\b|\bpiracy (?:attack|gang|group|incident)s?\b|قراصن[ةه]")
_HOUTHI = r"(?:houthis?|huthis?|ansar ?allah|ansarullah|yemen(?:'s|i)? rebels|الحوثي\w*)"
# The Houthis as the one who acts: "Houthis", "Houthi forces", "Houthi missile", "Houthi pirates".
_DOER = (r"(?:\b(?:houthis|huthis|ansar ?allah|ansarullah|yemen(?:'s|i)? rebels)\b|\bhouthi (?:rebels?|forces|fighters|militants?|militia|movement|group|gunmen|navy|commandos|boats?|drones?|missiles?|mines?|attacks?|strikes?|pirates?)\b|الحوثي\w*)")
_VERB = (r"(?:seiz(?:e|es|ed)|hijack(?:s|ed)?|captur(?:e|es|ed)|board(?:s|ed)?|attack(?:s|ed)?|hits?|str(?:ike|ikes|uck)|sinks?|sank|sunk|targets?|targeted|fire[sd]?|launch(?:es|ed)?|damage[sd]?|destroy(?:s|ed)?|set (?:fire|ablaze)|"
         r"kill(?:s|ed)?|takes?|took|detain(?:s|ed)?|يستول\w+|استول\w+|يهاجم\w*|هاجم\w*|يستهدف\w*|استهدف\w*|يحتجز\w*|احتجز\w*|يغرق\w*|اغرق\w*|أغرق\w*)")
# Words after which the Houthis only speak, or somebody else acts.
_STOP = (r"(?!(?:pirates?|somali|say|says|said|deny|denies|denied|condemn\w*|accus\w*|blam\w*|warn\w*|media|watch\w*|silent|as|after|while|when|that|who|free[sd]?|rescue[sd]?|release[sd]?|not|never|role|call(?:s|ed)?|"
         r"offer\w*|vow\w*|threat\w*|could|may|might|would|will)\b)")
_BY_PIRATES = r"(?! (?:off [\w ]{2,25} )?by (?:[\w-]+ ){0,3}?(?:pirates?|hijackers?))"
_ACT = [_rx(r"%s (?:%s[\w'-]+ ){0,4}?%s\b%s" % (_DOER, _STOP, _VERB, _BY_PIRATES)),
        _rx(r"\b(?:seized|hijacked|captured|boarded|attacked|hit|struck|sunk|targeted|fired (?:on|at)|taken|damaged|destroyed|detained) (?:(?!by|pirates?)[\w'-]+ ){0,4}?by (?:(?!pirates?|hijackers?|somali|as|near|in|off)[\w'-]+ ){0,3}?%s" % _HOUTHI),
        _rx(r"\b%s (?:or|and) (?:[\w-]+ ){0,2}?pirates?\b|\bpirates? (?:or|and) (?:[\w-]+ ){0,2}?%s\b" % (_HOUTHI, _HOUTHI))]
# A Houthi weapon, boat, strike or claim of responsibility anywhere in the headline: the story keeps its
# level. A Houthi attack that is missed costs more than a pirate story that is read too high.
_MARK = (r"(?:missiles?|drones?|uavs?|usvs?|rockets?|mines?|projectiles?|torpedo\w*|explosives?|gunfire|fire|weapons?|warheads?|boats?|speed ?boats?|gunboats?|skiffs?|vessels?|craft|helicopters?|naval|navy|"
         r"strikes?|attacks?|assaults?|raids?|bombardment|barrage|ambush|blast|explosion|seizures?|hijackings?|boardings?|operations?|campaign|offensive|claims?|responsibility|statement)")
_SIGN = [_rx(r"\bhouthis?'? (?:%s[\w-]+ ){0,2}?%s\b" % (_STOP, _MARK)),
         _rx(r"\bhouthi-(?:fired|launched|laid|operated|claimed|led)\b"),
         _rx(r"\b%s .{0,60}?\b(?:claim(?:s|ed|ing)?|admit(?:s|ted)?|boast(?:s|ed)?|tak(?:e|es|ing)|took|confirm(?:s|ed)?|announc(?:e|es|ed)|celebrat(?:e|es|ed)) (?:[\w-]+ ){0,3}?(?:responsibility|credit|attack|strike|seizure|hit|sinking|operation|it)\b" % _HOUTHI),
         _rx(r"\b(?:claimed|carried out|blamed on|launched|fired|laid|attributed to|work of|responsibility)\b (?:[\w-]+ ){0,2}?%s" % _HOUTHI),
         _rx(r"\b(?:strikes?|attacks?|raids?|assaults?|missiles?|drones?|seizures?|boardings?|hijackings?)\b (?:(?!pirates?|by|from)[\w'-]+ ){0,6}?(?:by|from) (?:the )?%s" % _HOUTHI),
         _rx(r"\b(?:like|as|are|were|worse than|no better than) (?:modern )?pirates\b")]
# "Houthis call the US navy pirates": the word is an insult, and the ship was seized by a state.
_INSULT = _rx(r"\b(?:call(?:s|ed)?|brand(?:s|ed)?|label(?:s|led)?|denounc\w+) (?:[\w'-]+ ){0,5}?['\"]?pirates?\b|['\"]pirates?['\"]|\bpirate state\b|\bhouthi pirates?\b|\b(?:us|american|israeli?|british) pirates\b")


def is_pirates(headline):
    """The headline tells of pirates, and of no Houthi act on a ship."""
    h = ' '.join(str(headline or '').replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"').split())
    return bool(_PIRATES.search(h)) and not _INSULT.search(h) and not any(rx.search(h) for rx in _ACT + _SIGN)


def cap(headline, level):
    """The level of a story on Yemen's shipping line."""
    return min(level, TOP) if level > TOP and is_pirates(headline) else level
