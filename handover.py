"""
handover.py -- Asifah Analytics -- all five backends (keep the copies the same)
v1.2.0 -- 1 January 2027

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
  * An attack ON a funeral: "12 killed in blast at funeral", "52 mourners killed by bandits".
The attack itself had its own headlines on the day that it happened. Those still count.

v1.1.0: confirmed_act.py and iraq_hold.py ask this file too, so the rule holds for every country.
It now reads French, Spanish and Portuguese.
v1.2.0: a headline that reports an attack and its funerals together is an attack: "18 soldiers killed in
Balochistan attack, funerals held in Quetta".
"""

import re

__version__ = '1.2.0'

_BODIES = re.compile(r"\b(?:(?:dead )?bod(?:y|ies)|remains|corpses?|coffins?|caskets?)\b|جثامين|جثمان|جثث|جثة|رفات|גופות|גופת"
                     r"|\b(?:(?:les?|des?|du|cinq|six|sept|huit|neuf|dix|\d+) corps(?! d['\u2019]armée)|dépouilles?|cercueils?|cuerpos?|cadáver(?:es)?|féretros?|restos|corpos?|caix(?:ão|ões))\b", re.I)
_MOVED = re.compile(
    r"\b(?:receiv(?:es?|ed|ing)|returns?|returned|returning|hand(?:s|ed|ing)? (?:over|back)|handed to|handover|hand-over|transfer(?:s|red|ring)?|repatriat\w*|deliver(?:s|ed|ing)?|"
    r"releas(?:es?|ed|ing)|exchang(?:es?|ed|ing)|swap(?:s|ped)?|gives? back|gave back|gets? back|(?:sent|flown|brought|taken|come|comes|came|arrives?|arrived|reach|reaches|reached) (?:back |home\b)|arriv(?:es?|ed|al)|turn(?:s|ed) over)\b"
    r"|تسل[ّ]?م|تتسل[ّ]?م|يتسل[ّ]?م|تسليم|استلام|استلمت?|تستلم|يستلم|سل[ّ]?مت?|تسل[ّ]?مت|إعادة|أعادت?|تعيد|يعيد|وصول|وصلت|استعادة|تستعيد|تبادل|החזיר\w*|הוחזר\w*|מסר\w*|נמסר\w*"
    r"|\b(?:reçoi(?:t|vent)|remis(?:es?)?|restitu\w*|rapatri\w*|rendus?|arriv(?:ent|és?|ées?)|recib\w*|entreg\w*|devuelv\w*|devuelt\w*|devolv\w*|devolu\w*|lleg(?:an?|ó|aron)|receb\w*|cheg(?:am?|ou|aram))\b", re.I)
# These words mean a return, whoever takes the bodies in.
_BACK = re.compile(r"\b(?:returns?|returned|returning|hand(?:s|ed|ing)? (?:over|back)|handover|hand-over|repatriat\w*|exchang\w*|swap\w*|gives? back|gave back|gets? back|home)\b|تسليم|إعادة|أعادت?|تعيد|يعيد|تبادل"
                   r"|\b(?:remis(?:es?)?|restitu\w*|rapatri\w*|rendus?|repatri\w*|devuelv\w*|devuelt\w*|devolv\w*|devolu\w*)\b", re.I)
_WARD = re.compile(r"\b(?:hospitals?|morgues?|mortuary|clinics?|medics?|medical (?:center|centre|sources?)|doctors?|ambulances?)\b|مستشفى|مستشفيات|المشافي|مشفى|المشرحة|\b(?:hôpita(?:l|ux)|hospita(?:les|is)|necrotério|IML)\b", re.I)
_FUNERAL = re.compile(r"\b(?:funerals?|burials?|laid to rest|bury|buries|burying|buried(?! (?:under|beneath|below|alive|in (?:the )?(?:rubble|debris)|by (?:rubble|debris))))\b|تشييع|تشيع|يشيع|يشيعون|شيعت|دفن|جنازة|جنازات|הלווי\w*|לוויי?ת"
                      r"|\b(?:obsèques|funérailles|enterre(?:ment|ments|nt)|inhum\w*|funerales|entierr\w*|sepelio|sepult\w*|enterr(?:o|am|ad[oa]s?)|velório)\b", re.I)
_KILLED = re.compile(r"\b(?:kill(?:ed|ings?)|slain|dead|died|martyrs?|martyred|victims?|fallen)\b|قتل\w*|شهداء|شهيد|ضحايا|قضوا|\b(?:tué\w*|morts?|mortes?|victimes?|muert\w*|asesinad\w*|víctimas?|abatid\w*|mort[oa]s?|assassinad\w*|vítimas?)\b", re.I)
_FOUND = re.compile(r"\b(?:found|discover\w*|recover\w*|retriev\w*|pull(?:s|ed)?|dug|unearth\w*|rubble|debris)\b|انتشال|انتشلت?|العثور|عثر|أنقاض"
                    r"|\b(?:retrouv\w*|découver\w*|décombres|hall(?:an?|ad[oa]s?|aron|ó)|encontr\w*|localiz\w*|escombros|exhum\w*)\b", re.I)

# Where a headline starts to tell something else.
_NEXT = re.compile(r"\s*[;:,،؛|]\s*|\s+[-–—]\s+|\.\s+|\s+(?:as|while|and|but|amid|hours after|a day after|before|tandis que|alors que|mientras|enquanto|بينما|فيما)\s+", re.I)
# A new attack: somebody attacks now. "Killed by", "killed in a strike" and "after a strike" look back.
_LOOKS_BACK = re.compile(r"\b(?:killed|slain|shot|struck|bombed|died|dead|martyred|who|whom|that)\b[^;:,]*$|\b(?:after|following|from|over|since)\b[^;:,]*$|\b(?:strikes?|raids?|attacks?|shelling|clash(?:es)?|blasts?|bomb(?:ing)?s?|explosions?|ambush|massacre|shooting) (?:victims?|dead|martyrs?)\b"
    r"|\b(?:tué\w*|morts?|abattus?|victimes?|muert[oa]s?|asesinad\w*|abatid\w*|víctimas?|mort[oa]s?|assassinad\w*|vítimas?|après|tras|después de|após|depois de)\b[^;:,]*$|(?:قتلوا|قتلى|قضوا|استشهدوا|سقطوا|الذين|ضحايا|شهداء).*$", re.I)
_NEW = re.compile(
    r"\b(?:strikes?|struck|kills?|killed|wounds?|attacks?|attacked|shells?|shelled|shelling|bombs|bombed|bombing|raids?|raided|storms?|stormed|hits?|pounds?|targets?|targeted|launch(?:es|ed)|fires?|fired|open(?:s|ed) fire|clash(?:es|ed)?|enters?|entered|advances?|advanced|"
    r"air ?strikes?|incursions?|offensive|assault|blasts?|explo(?:sions?|des?|ded)|bomb(?:er|ers)?|gunm[ae]n|ambush\w*|massacre[ds]?|shoot(?:s|ing|out)?|"
    r"attaqu\w*|frapp\w*|bombard\w*|embuscade|tuent|ata(?:que|ca|có|can|caron|cou|cam)s?|mata[nmr]?|mat(?:ó|aron|ou|aram)|dispar\w*|tirote\w*|tiroteio|explos(?:ión|ão|ões|iones)|emboscada|masacre)\b|قصف|غارة|غارات|يقصف|تقصف|توغل|تتوغل|اشتباك\w*|هجوم", re.I)


# An attack on the mourners is a new attack: "12 killed in blast at funeral". Not "strike victims at funeral".
_ON_FUNERAL = re.compile(r"\b(?:blasts?|explosions?|bomb(?:er|ing|ings)?|attacks?|(?:air ?)?strikes?|raids?|shooting|shelling|gunfire|massacre|ambush|explosión|ataque|tiroteo|tiroteio|attaque|attentat|attack(?:ed|s)?|shot|targeted|struck|hits?)\s+"
                         r"(?!(?:victims?|dead|martyrs?)\b)(?:[\w'-]+\s+){0,3}?(?:at|on|during|near|outside|targeting|en|durante|contre|lors|em|num|contra)\s+(?:[\w'-]+\s+){0,3}?(?:funerals?|burials?|mourners|wake|obsèques|funérailles|enterrement|entierro|sepelio|velorio|velório|enterro)\b", re.I)

# The same, told from the dead: "52 mourners killed by bandits at funeral". Not "six killed by Israeli fire mourned at funeral".
_DEAD_AT_FUNERAL = re.compile(r"\b(?:killed|dead|dies?|died|shot|wounded|injured|massacred|tués?|morts|blessés|muertos|heridos|asesinad[oa]s|mortos|mortas|feridos|baleados)\s+"
                              r"(?:(?:by|par|por)\s+(?:(?!mourn|remember|hono|buried)[\w'-]+\s+){1,3}?)?(?:at|during|lors|pendant|en|durante|em|num)\s+(?:(?:a|an|the|un|une|d['\u2019]un|d['\u2019]une|des|el|uma?)\s+)?(?:[\w'-]+\s+){0,2}?"
                              r"(?:funerals?|burials?|wake|obsèques|funérailles|enterrement|entierro|sepelio|velorio|velório|enterro)\b"
                              r"|\bmourners\s+(?:(?:were|are|among)\s+)?(?:killed|dead|shot|wounded|injured|hit|attacked)\b|\b(?:kill|wound|injur|shoot|shot|hit|attack|target|strik|struck)\w*\s+(?:[\w,]+\s+){0,2}?mourners\b", re.I)


# The attack itself, told in its own part of a headline that also names the funerals. The part starts with who died:
# "18 soldiers killed in Balochistan attack". Not "killed in an attack" alone, and not the dead who are mourned.
_ATTACK_TOLD = re.compile(r"^\W*(?:[\w'\u2019-]+\s*:\s*)?(?!(?:after|following|funerals?|victims?|families|relatives|those|people|men|the)\b)(?:(?:at least|more than|over|nearly|some|au moins|al menos|pelo menos)\s+)?"
                          r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozens?|scores|several|many|[a-z]+teen|(?:twenty|thirty|forty|fifty)(?:-\w+)?|deux|trois|quatre|cinq|sept|huit|neuf|dix|\w+zaines?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\s+"
                          r"(?:[\w'\u2019-]+\s+){0,4}?(?:killed|dead|die|died|slain|martyred|massacred|shot dead|gunned down|tués?|tuées?|morts|muertos|muertas|asesinados|mortos|mortas)\s+(?:in|by|as|when|after|during|dans|par|lors|en|por|em)\b(?!.*\b(?:mourn|remember|hono|laid|buried|pleur|lloran)\w*)", re.I)


def is_handover(headline):
    """True when the headline tells only of bodies that come back, or of a funeral. Never raises."""
    try:
        h = ' '.join(str(headline or '').split())
        back = bool(_BODIES.search(h) and _MOVED.search(h) and not (_WARD.search(h) and not _BACK.search(h)))
        buried = bool(_FUNERAL.search(h) and (_KILLED.search(h) or _BODIES.search(h)))
        if not (back or buried) or _ON_FUNERAL.search(h) or _DEAD_AT_FUNERAL.search(h):
            return False
        for part in _NEXT.split(h):
            itself = _BODIES.search(part) and _MOVED.search(part) or _FUNERAL.search(part)
            if not back and not itself and _ATTACK_TOLD.search(part) and _NEW.search(part):
                return False                        # the attack has its own part of the headline
            if _NEW.search(_LOOKS_BACK.sub(' ', part)) or (not itself and _BODIES.search(part) and _FOUND.search(part)):
                return False                        # and something new happened
        return True
    except Exception:
        return False
