"""
strike_denials.py -- a headline that says "this was NOT a strike" does not report a strike.
v1.2.0 (Dec 30 2026)

On Dec 28 2026 blasts shook Beirut's southern suburbs. Israel, Hizballah and the first
army statement did not call them a strike. The Lebanon tracker read these headlines as
Israeli strikes at L4:
    Israeli army says did not conduct 'any strikes overnight' in Beirut
    Hezbollah claims chemical reaction, not Israeli strike, led to factory fire in Beirut
The word "strike" was there, and "not" was not read.

without_denied(text) returns the text without the parts that deny a strike. The rest stays,
so "Israel denies strike on Beirut, hits south Lebanon" still reports the strike in the south.

Only the strike itself can be denied here. "The strike did not kill him", "did not warn
before the strike", "rules out a halt to strikes" and "not only strikes" deny something
else, and they stay. "Does not rule out a strike" and "neither confirms nor denies a strike"
are never denials. The first is a threat: a strike that is only possible is not read as one,
and a real strike in the same headline still counts. English, Arabic, Hebrew and French. No network.

v1.2.0, without_denied_attack(text): the side that is blamed for an attack says that it was not its
attack. On Dec 30 2026 the Yemen tracker read three of these as Houthi strikes at L5:
    الحوثيون ينفون استهداف مدينة تعز بصاروخ باليستي   (the Houthis deny that they hit Taiz with a ballistic missile)
The weapon and the place come after the "deny", so the whole statement goes, up to the next one:
"Houthis deny Taiz strike, claim attack on Riyadh" keeps the attack on Riyadh. Only the Yemen tracker
and the choice of the headline to quote (level_reasons.py) use it.
"""
import re

__version__ = '1.2.0'

_STRIKE = r"(?:air ?|drone )?(?:strikes?|raids?|bombings?|bombardments?|attacks?)|airstrikes?|air-strikes?"
_WORDS = r"(?:[\w'’\"“”‘-]+\s+)"
_NOT_THE_STRIKE = r"(?!(?:end|ends|ending|halt|halts|halting|stop|stops|stopping|pause|pausing|suspend|suspending|truce|ceasefire|kill|killed|killing|warn|warned)\b)"

_EN = (
    # did not carry out / has not launched / didn't conduct ... strikes
    r"\b(?:did|does|do|has|have|had)\s*(?:not|n['’]?t)\s+(?:conduct(?:ed)?|carr(?:y|ied) out|launch(?:ed)?|perform(?:ed)?|execut(?:e|ed)|mount(?:ed)?|ma(?:k|d)e|stag(?:e|ed))\s+"
    + _WORDS + r"{0,4}?[\"'“‘]?(?:" + _STRIKE + r")\b"
    # Israel did not strike / bomb Beirut
    r"|\b(?:israel|idf|army|military|air force|we|it)\s+(?:did|has|had)\s*(?:not|n['’]?t)\s+(?:strike|struck|bomb(?:ed)?|raid(?:ed)?)\b(?!\s+(?:a|any)\s+(?:deal|agreement|balance))"
    # not an Israeli strike / not caused by strikes / was not the result of a raid
    r"|(?:\bnot|n['’]t)\s+(?:(?:been|caused by|due to|from|by|because of|linked to|related to|(?:the|a) result of|the work of)\s+)?(?:(?:an?|any|the)\s+)?(?:[\"'“‘]\s*)?(?:new\s+)?(?:israeli\s+|idf\s+|enemy\s+)?(?:"
    + _STRIKE + r")\b"
    r"|\b(?:unrelated to|nothing to do with)\s+(?:(?:an?|any|the)\s+)?(?:israeli\s+)?(?:" + _STRIKE + r")\b"
    # no strikes / no Israeli strike
    r"|\b(?:no|without any)\s+(?:israeli\s+|idf\s+|enemy\s+|new\s+)?(?:" + _STRIKE + r")\b"
    # rules out an Israeli strike
    r"|\b(?:rul(?:es?|ed|ing) out|dismiss(?:es|ed)?|refut(?:es?|ed))\s+(?:" + _NOT_THE_STRIKE + _WORDS + r"){0,4}?(?:" + _STRIKE + r")\b"
    # Dec 31 2026: mistaken for an Israeli strike / first thought to be a strike (not "believed to be a strike": that can be one)
    r"|\b(?:mistaken for|mistook\s+(?:\w+\s+){0,2}?for|(?:initially|at first|first|wrongly|still)\s+(?:thought|believed|assumed|suspected|feared)\s+(?:(?:it|this|that|they)\s+(?:was|were)|to\s+be|to\s+have\s+been))\s+(?:(?:an?|the)\s+)?(?:israeli\s+)?(?:" + _STRIKE + r")\b"
    # denies strikes / denies carrying out a strike / denies responsibility for the raid
    r"|\bden(?:y|ies|ied|ying)\s+(?:(?:any|carrying out|conducting|launching|being behind|striking|bombing|(?:any )?responsibility for|(?:any )?involvement in|(?:any )?role in|(?:it|that it|having|there was|there were|claims? of|reports? of)|"
    r"carried out|conducted|launched|behind|new|an?|the|israeli|overnight)\s+){0,5}(?:" + _STRIKE + r"|beirut|dahiyeh)\b(?!\s+(?:that\s+)?(?:kill|hit|target|broke|violat)\w*)"
)
_AR_STRIKE = r"(?:ب|ل|بال|لل|ال|و)?(?:غار(?:ة|ات)|قصف|ضرب(?:ة|ات)|استهداف)"
_AR = (
    r"(?:ليس|ليست|لم\s+[يت]كن|لم\s+[يت]نجم|لا\s+علاقة\s+ل\S+|غير\s+ناجم(?:ة)?|غير\s+ناتج(?:ة)?|وليس|وليست)\s+(?:\S+\s+){0,3}?" + _AR_STRIKE
    + r"(?!\S*\s+(?:فقط|وحد))"
    r"|(?:ي|ت)?نف(?:ي|ى|ت)\s+(?:\S+\s+){0,2}?(?:شن|تنفيذ|أي|وجود|حصول|وقوع|حدوث|مسؤولي\S+|علاقت\S+)\s+(?:\S+\s+){0,3}?" + _AR_STRIKE
    + r"|(?:لم|لن)\s+(?:ي|ت|ن)(?:نفذ|شن|قصف|ضرب)\s+(?:\S+\s+){0,2}?(?:" + _AR_STRIKE + r"|بيروت|الضاحية)"
    r"|(?:لم|لن)\s+(?:ي|ت|ن)(?:قصف|هاجم|ضرب)\b"
    r"|(?<!\S)(?:لا|عدم)\s+(?:(?:وجود|حصول|وقوع|توجد|يوجد)\s+)?(?:أي\s+)?" + _AR_STRIKE + r"(?!\S*\s+(?:فقط|وحد))"
    r"|(?:استبعد|يستبعد|تستبعد|استبعاد)\s+(?:\S+\s+){0,3}?" + _AR_STRIKE
)
_HE = (
    r"לא\s+(?:תקפ\S*|תקף|ביצע\S*\s+(?:\S+\s+){0,2}?תקיפ\S*|מדובר\s+ב\S*תקיפ\S*|הייתה\s+תקיפ\S*|היתה\s+תקיפ\S*|תקיפ\S*)"
    r"|(?:מכחיש\S*|הכחיש\S*|שולל\S*)\s+(?:\S+\s+){0,3}?\S*תקיפ\S*"
    r"|(?:עדיין|תחילה|בתחילה|בטעות)\s+(?:חשבו|סברו|העריכו)\s+(?:\S+\s+){0,2}?\S*תקיפ\S*"
)
_FR = (
    r"n['’]a\s+pas\s+(?:mené|effectué|conduit|lancé)\s+(?:\S+\s+){0,2}?(?:frappes?|raids?)|\bpas\s+(?:d['’]|une?\s+|de\s+)?(?:frappes?|raids?)\b"
    r"|\bdément\s+(?:\S+\s+){0,4}?(?:frappes?|raids?)\b"
)
_DENIED = re.compile('|'.join((_EN, _AR, _HE, _FR)), re.I)
# Where one statement ends and the next starts.
_BREAK = re.compile(r"[,،;؛:|!?؟\n]+|\s[-–—]\s|\.(?=\s|$)|\bbut\b|\bwhile\b|\bthen\b|(?<!\S)(?:لكن|ولكن|بل|אבל|mais)(?!\S)", re.I)
# "The Israeli strike did not strike a tunnel": the strike is a fact before the "not".
_FACT_FIRST = re.compile(r"\b(?:strikes?|airstrikes?|raids?|struck|bombed|killed|wounded)\b|غارة|غارات|תקיפה", re.I)
_BY_VERB = re.compile(r"(?:did|has|had|have|does|do)\s*(?:not|n['’]?t)", re.I)


# "Not rule out" is the opposite of a denial.
_NO = r"(?:\bnot|n['’]t|\bcannot|\bnever|\bnor|\bneither|\bwithout|\b(?:refus|declin)\w+ to)"
_OPEN = re.compile(_NO + r"\s+(?:\w+\s+)?(?:rul(?:e|es|ed|ing) out|exclud(?:e|ed|ing))\s+(?:[\w'’-]+\s+){0,5}?(?:" + _STRIKE + r")\b"
                   r"|(?<!\S)(?:لا|لم|لن)\s+(?:ي|ت|ن)ستبعد\s+(?:\S+\s+){0,3}?" + _AR_STRIKE + r"\S*|לא\s+(?:שולל\S*|פוסל\S*)\s+(?:\S+\s+){0,3}?\S*תקיפ\S*", re.I)
_NOT_DENYING = re.compile(_NO + r"\s+(?:\w+\s+)?(?:rul\w+ out|exclud\w+|dismiss\w*|refut\w+|den(?:y|ies|ied|ying))\b|(?<!\S)(?:لا|لم|لن|ولا|ولم)\s+(?:ي|ت|ن)(?:ستبعد|نفي|نف)(?!\w)|לא\s+(?:מכחיש|הכחיש|שולל|פוסל)", re.I)
_REAL = re.compile(r"\b(?:" + _STRIKE + r"|struck|hits?|kill(?:s|ed|ing)?|dead|wound(?:s|ed)|bomb(?:s|ed))\b"
                   r"|غارة|غارات|قصف|قتيل|قتلى|شهيد|شهداء|תקיפ|הרוג", re.I)


def _only_possible(text):
    """Without "won't rule out a strike". Where the headline also reports a real one, all of it stays."""
    rest = _OPEN.sub(' ', text)
    return text if rest == text or _REAL.search(rest) else rest


def _keep(part):
    """One statement without its denial. The words before it stay, because they can name who
    acts in the next statement: "Israel denies strike on Beirut, hits south Lebanon"."""
    m = _DENIED.search(part)
    if m and _NOT_DENYING.search(part) and _NOT_DENYING.search(part).start() <= m.start() + 4:
        return part
    if not m or (_BY_VERB.search(m.group(0)) and _FACT_FIRST.search(part[:m.start()])):
        return part
    return part[:m.start()] + ' '


def without_denied(text):
    """`text` without the statements that deny a strike."""
    text = _only_possible(text or '')
    if not _DENIED.search(text):
        return text
    out, at = [], 0
    for m in _BREAK.finditer(text):
        out += [_keep(text[at:m.start()]), m.group(0)]
        at = m.end()
    return ''.join(out + [_keep(text[at:])])


def denies_strike(text):
    return without_denied(text) != (text or '')


# ── The side that is blamed says that it was not its attack ─────────────
_WEAPONS = r"(?:missiles?|rockets?|drones?|uavs?|projectiles?|shells?|mortars?)"
_ATTACKS = re.compile(r"\b(?:" + _STRIKE + r"|" + _WEAPONS + r"|struck|hit|hits|hitting|striking|attacking|attacked|targeting|targeted|firing|fired|launch(?:ing|ed|es)?|shell(?:ing|ed)|bomb(?:ing|ed)|assaults?)\b"
                      r"|استهداف|(?:ت|ي|ن)?ستهدف|استهدف|قصف|هجوم|هجمات|مهاجمة|ضرب|صاروخ|صواريخ|مسي[ر]+|إطلاق|اطلاق|(?:ت|ي|ن)طلق", re.I)
_AR_START = r"(?<![\u0600-\u06ff])و?ف?"
_BLAMED_DENIES = re.compile(
    r"\bden(?:y|ies|ied|ying)\b|\bdenials?\b(?=\s+(?:of|that|over)\b)"
    r"|\b(?:reject|dismiss|refut|disput|disown|disavow)(?:s|es|ed|ing)?\b(?=\s+(?:[\w'’-]+\s+){0,4}?(?:claims?|accusations?|allegations?|reports?|blame|charges?|responsibility)\b)"
    r"|\b(?:did|has|have|had)\s*(?:not|n['’]?t)\s+(?:fire|launch|target|attack|strike|shell|bomb|carry out|conduct|fired|launched|targeted|attacked|struck|shelled|bombed|carried out|conducted)\b"
    r"|\b(?:not|n['’]t)\s+(?:behind|responsible for|involved in|to blame for)\b|\bno (?:role|part|hand|involvement) in\b|\brul(?:es|ed|ing) out\b"
    r"|(?:\b(?:was|is|were|are|been)\s*not|\b(?:was|is|were|are)n['’]?t)\s+(?=(?:(?:an?|the|any|caused by|due to|result of|houthi|saudi|israeli|enemy|hostile|missile|drone|rocket)\s+){1,5}(?:" + _STRIKE + r")\b)"
    r"|" + _AR_START + r"(?:(?:ي|ت|ن)نف(?:ي|ون|وا|يان)|نفى|نفت|نفوا|نفي)(?![\u0600-\u06ff])"
    r"|" + _AR_START + r"لم\s+(?:ي|ت|ن)(?:ستهدف|طلق|قصف|هاجم|ضرب|نفذ|شن)(?:وا)?(?![\u0600-\u06ff])"
    r"|" + _AR_START + r"(?:لا علاقة|لا صلة)(?![\u0600-\u06ff])", re.I)
# Where the denial stops: the next statement, or what happened besides.
_THEN = re.compile(_BREAK.pattern + r"|\b(?:as|after|amid|despite|though|although|before|hours|days)\b|\band\b(?=\s+(?:claims?|says?|fires?|launch\w*|hits?|strikes?|vows?|threatens?|attacks?)\b)|\bblam(?:es?|ing)\b"
                   r"|(?<!\S)(?:بعد|عقب|وسط|رغم|فيما|بينما)(?!\S)|(?<!\S)و(?=(?:(?:ي|ت|ن)(?:تبن|علن|قصف|هاجم|ضرب)|يتبنون|يعلنون|يقصفون|يستهدفون|أعلن|تبن|أطلق|قصف))", re.I)
# These deny something else, and the attack stays: civilians were not the aim, nobody died, the missile
# was not stopped, somebody else (Iran, above all) had no part in it.
_ELSE_DENIED = re.compile(r"\b(?:civilians?|kill(?:s|ed|ing)?|casualt\w+|intercept\w*|shot down|shooting down|downed|downing|fail\w*|miss(?:ed|es)|damage\w*|iran\w*|tehran|irgc|suppl(?:y|ies|ied|ying)|receiv\w*|smuggl\w*|truce|cease-?fire|talks|halt\w*|stop\w*|end(?:s|ed|ing)?|paus\w*)\b"
                          r"|مدني|قتل|ضحايا|إيران|ايران|طهران|اعتراض|إسقاط|هدنة|وقف|تهريب|تزويد", re.I)


def without_denied_attack(text):
    """`text` without the statements in which somebody denies an attack of its own."""
    text = text or ''
    out, at = [], 0
    for m in _BLAMED_DENIES.finditer(text):
        if m.start() < at:
            continue
        stop = _THEN.search(text, m.end())
        end = stop.start() if stop else len(text)
        said, lead = text[m.end():end], text[:m.start()]
        begun = max([b.end() for b in _BREAK.finditer(lead)] or [0])
        if _NOT_DENYING.search(text[begun:m.end()]) or re.search(r"\b(?:nor|neither|not|never|n['’]t)\W*(?:\w+\W+)?$|(?<!\S)(?:لا|لم|لن|ولا|ولم)\s+$", lead, re.I):
            continue
        whole = m.group(0) + said
        if not _ATTACKS.search(whole) or _ELSE_DENIED.search(whole) or re.search(r"\b(?:iran|tehran|irgc)\b|إيران|ايران|طهران", text[begun:m.start()], re.I):
            continue
        out += [text[at:m.start()], ' ']
        at = end
    return ''.join(out + [text[at:]])


def denies_own_attack(text):
    return without_denied_attack(text) != (text or '')
