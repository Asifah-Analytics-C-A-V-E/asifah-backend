"""
handover.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 31 December 2026

A BODY THAT COMES HOME IS NOT A NEW ATTACK.

On Dec 30 2026 Israel gave back the bodies of six men that it had killed on Dec 4. Two outlets wrote
"Syria receives bodies of six men killed by Israeli forces". The reader saw "six" and "killed", and
Syria went from L3 to L4 on an event that was 26 days old.

WHAT COUNTS AS A HANDOVER (the headline alone decides)
  * Bodies, remains or coffins that are received, returned, handed over, exchanged or sent home.
  * A funeral or a burial of people who were killed.
WHAT DOES NOT
  * A hospital or a morgue that receives bodies: that is how a new attack is reported.
  * Bodies that are found or pulled from rubble, and people who are buried under it.
  * A headline that also tells of a new attack: "Syria receives six bodies as Israel strikes Daraa".
The attack itself had its own headlines on the day that it happened. Those still count.
"""

import re

__version__ = '1.0.0'

_BODIES = re.compile(r"\b(?:(?:dead )?bod(?:y|ies)|remains|corpses?|coffins?|caskets?)\b|جثامين|جثمان|جثث|جثة|رفات|גופות|גופת", re.I)
_MOVED = re.compile(
    r"\b(?:receiv(?:es?|ed|ing)|returns?|returned|returning|hand(?:s|ed|ing)? (?:over|back)|handed to|handover|hand-over|transfer(?:s|red|ring)?|repatriat\w*|deliver(?:s|ed|ing)?|"
    r"releas(?:es?|ed|ing)|exchang(?:es?|ed|ing)|swap(?:s|ped)?|gives? back|gave back|gets? back|(?:sent|flown|brought|taken|come|comes|came|arrives?|arrived) (?:back |home\b)|arriv(?:es?|ed|al)|turn(?:s|ed) over)\b"
    r"|تسل[ّ]?م|تتسل[ّ]?م|يتسل[ّ]?م|تسليم|استلام|استلمت?|تستلم|يستلم|سل[ّ]?مت?|تسل[ّ]?مت|إعادة|أعادت?|تعيد|يعيد|وصول|وصلت|استعادة|تستعيد|تبادل|החזיר\w*|הוחזר\w*|מסר\w*|נמסר\w*", re.I)
# These words mean a return, whoever takes the bodies in.
_BACK = re.compile(r"\b(?:returns?|returned|returning|hand(?:s|ed|ing)? (?:over|back)|handover|hand-over|repatriat\w*|exchang\w*|swap\w*|gives? back|gave back|gets? back|home)\b|تسليم|إعادة|أعادت?|تعيد|يعيد|تبادل", re.I)
_WARD = re.compile(r"\b(?:hospitals?|morgues?|mortuary|clinics?|medics?|medical (?:center|centre|sources?)|doctors?|ambulances?)\b|مستشفى|مستشفيات|المشافي|مشفى|المشرحة", re.I)
_FUNERAL = re.compile(r"\b(?:funerals?|burials?|laid to rest|bury|buries|burying|buried(?! (?:under|beneath|below|alive|in (?:the )?(?:rubble|debris)|by (?:rubble|debris))))\b|تشييع|تشيع|يشيع|يشيعون|شيعت|دفن|جنازة|جنازات|הלווי\w*|לוויי?ת", re.I)
_KILLED = re.compile(r"\b(?:kill(?:ed|ings?)|slain|dead|died|martyrs?|martyred|victims?|fallen)\b|قتل\w*|شهداء|شهيد|ضحايا|قضوا", re.I)
_FOUND = re.compile(r"\b(?:found|discover\w*|recover\w*|retriev\w*|pull(?:s|ed)?|dug|unearth\w*|rubble|debris)\b|انتشال|انتشلت?|العثور|عثر|أنقاض", re.I)

# Where a headline starts to tell something else.
_NEXT = re.compile(r"\s*[;:,،؛|]\s*|\s+[-–—]\s+|\.\s+|\s+(?:as|while|and|but|amid|hours after|a day after|before|بينما|فيما)\s+", re.I)
# A new attack: somebody attacks now. "Killed by", "killed in a strike" and "after a strike" look back.
_LOOKS_BACK = re.compile(r"\b(?:killed|slain|shot|struck|bombed|died|dead|who|whom|that)\b[^;:,]*$|\b(?:after|following|from|over|since)\b[^;:,]*$|\b(?:strikes?|raids?|attacks?|shelling|clash(?:es)?) (?:victims?|dead|martyrs?)\b|(?:قتلوا|قتلى|قضوا|استشهدوا|سقطوا|الذين|ضحايا|شهداء).*$", re.I)
_NEW = re.compile(
    r"\b(?:strikes?|struck|kills?|killed|wounds?|attacks?|attacked|shells?|shelled|shelling|bombs|bombed|bombing|raids?|raided|storms?|stormed|hits?|pounds?|targets?|targeted|launch(?:es|ed)|fires?|fired|open(?:s|ed) fire|clash(?:es|ed)?|enters?|entered|advances?|advanced|"
    r"air ?strikes?|incursions?|offensive|assault)\b|قصف|غارة|غارات|يقصف|تقصف|توغل|تتوغل|اشتباك\w*|هجوم", re.I)


def is_handover(headline):
    """True when the headline tells only of bodies that come back, or of a funeral. Never raises."""
    try:
        h = ' '.join(str(headline or '').split())
        back = bool(_BODIES.search(h) and _MOVED.search(h) and not (_WARD.search(h) and not _BACK.search(h)))
        buried = bool(_FUNERAL.search(h) and (_KILLED.search(h) or _BODIES.search(h)))
        if not (back or buried):
            return False
        for part in _NEXT.split(h):
            itself = _BODIES.search(part) and _MOVED.search(part) or _FUNERAL.search(part)
            if _NEW.search(_LOOKS_BACK.sub(' ', part)) or (not itself and _BODIES.search(part) and _FOUND.search(part)):
                return False                        # and something new happened
        return True
    except Exception:
        return False
