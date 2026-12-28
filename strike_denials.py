"""
strike_denials.py -- a headline that says "this was NOT a strike" does not report a strike.
v1.0.0 (Dec 28 2026)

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
else, and they stay. English, Arabic, Hebrew and French. No network.
"""
import re

__version__ = '1.0.0'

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


def _keep(part):
    """One statement without its denial. The words before it stay, because they can name who
    acts in the next statement: "Israel denies strike on Beirut, hits south Lebanon"."""
    m = _DENIED.search(part)
    if not m or (_BY_VERB.search(m.group(0)) and _FACT_FIRST.search(part[:m.start()])):
        return part
    return part[:m.start()] + ' '


def without_denied(text):
    """`text` without the statements that deny a strike."""
    text = text or ''
    if not _DENIED.search(text):
        return text
    out, at = [], 0
    for m in _BREAK.finditer(text):
        out += [_keep(text[at:m.start()]), m.group(0)]
        at = m.end()
    return ''.join(out + [_keep(text[at:])])


def denies_strike(text):
    return without_denied(text) != (text or '')
