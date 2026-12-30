"""
post_ads.py -- Asifah Analytics -- the same file on every server that reads Telegram
v1.0.2 -- 30 December 2026

TAKE THE ADVERT OUT OF A TELEGRAM POST

Some channels put a paid advert under each report. On Dec 30 2026 the US
stability page printed "A man dies after a shooting at a Sikh temple in
California ... Rainbet.com the #1 Non-KYC Crypto Casino & Sportsbook".

without_ads() cuts the advert and keeps the report. A post with no advert
comes back exactly as it was, so no count or score reads other words.

A lost emergency is worse than an advert that shows. So the rule is narrow:
  - A betting advert needs a word of betting AND an offer (a bonus, free bets,
    "play now", "non-KYC"), or two weaker signs together (the web address of a
    betting site, "#1", "18+" beside a handle).
  - "bet" alone is no word of betting: "Iran bets on oil".
  - A code alone is no advert: "code RED", "flight with code AVA204". It needs
    a sale beside it: "% off", a discount, a promo, a deposit.
  - A part with a word of news in it is never an advert.
  - An advert uses only advert words. With two or more other words in it, a part
    is never an advert: "Explosion en La Habana Rainbet.com the #1 casino" stays
    whole. So does a part with an accented letter or another alphabet. This keeps
    reports in every language, not only in the ones this file lists words for.
  - A post with any word of news in it never comes back empty: it stays whole.
Links to a source, hashtags and "follow @channel" lines stay.
A post that holds nothing but an advert comes back empty: the caller skips it.
"""
import re

__version__ = '1.0.2'

_SITE = re.compile(r"\b[\w-]*(?:bet|casino|slots|poker)[\w-]*\.(?:com|net|io|gg|org|co|bet|app|fun|vip)\b", re.I)
_BETTING = re.compile(r"\b(?:casinos?|sportsbooks?|sports betting|betting (?:site|app|bonus|tips|odds)|online betting|bookmakers?|bookies|(?:online|top|best|crypto) slots|slots? games?|(?:online|crypto) poker|poker room|blackjack|jackpots?|free bets?|place your bets?|first bet)\b", re.I)
_OFFER = re.compile(r"\bnon[- ]?kyc\b|\bno[- ]kyc\b|\bfree (?:spins?|bets?)\b|\b(?:play|bet|join|deposit|register|sign up) (?:now|today|here)\b|\binstant (?:withdrawals?|payouts?)\b|\bplace your bets?\b"
                    r"|\b(?:(?:deposit|welcome|sign[- ]?up|crypto|no[- ]deposit|\d+\s?%) bonus(?:es)?|bonus(?:es)? (?:code|up to)|(?:claim|get) (?:your|a|the) (?:[\w%]+ )?bonus)\b", re.I)
_WEAK = (_SITE, re.compile(r"#\s?1\b"), re.compile(r"\bcrypto (?:casino|sportsbook|betting|slots|poker)\b", re.I), re.compile(r"(?:\+\s?(?:18|21)|\b(?:18|21)\s?\+).*@\w+|@\w+.*(?:\+\s?(?:18|21)\b|\b(?:18|21)\s?\+)"))
_MARK = re.compile(r"^\W*(?:#ad\b|#sponsored\b|sponsored(?: post)?\s*[:|]|advertisement\s*(?:[:|]|$)|paid (?:ad|promotion|partnership)\s*(?:[:|]|$))", re.I)
_CODE = re.compile(r"\bcode\b", re.I)
_SALE = re.compile(r"\d\s?% (?:off|discount|cashback)|\b(?:promo|discount|coupon|referral|voucher) codes?\b|\b(?:at checkout|your (?:first )?(?:order|deposit|purchase)|free shipping)\b", re.I)
# Words of news. One of them is enough to keep a part, and to keep a post whole.
_NEWS = re.compile(
    r"\b(?:police|arrest\w*|raid\w*|courts?|judges?|trial|jail\w*|prison\w*|fined?|sued?|lawsuit|regulat\w+|bans?|banned|illegal|launder\w*|investigat\w+|prosecut\w+|charged|seiz\w+|smuggl\w+|suspects?"
    r"|kill\w*|dead|deaths?|dies|died|injur\w+|wound\w+|casualt\w+|victims?|bodies|explo\w+|blasts?|bomb\w*|fires?|burn\w*|attack\w*|strikes?|struck|airstrikes?|shoot\w*|shot|gunm[ae]n|gunfire|stabb\w+|hostages?|kidnap\w*"
    r"|missiles?|rockets?|drones?|jets?|troops|army|armies|military|navy|soldiers?|forces|tanks?|war|ceasefire|truce|sirens?|clash\w*|shell\w*|terror\w*|militants?|rebels?|coup|riots?|protest\w*|unrest"
    r"|hospitals?|patients?|outbreak|virus|vaccin\w+|emergenc\w+|evacuat\w+|lockdown|blackout|outages?|earthquake|quake|tsunami|flood\w*|storm|hurricane|cyclone|tornado|wildfire|warning|alerts?"
    r"|flights?|planes?|aircraft|airports?|airline|crash\w*|derail\w*|collision|ships?|vessels?|tankers?|ports?|border|schools?|students?|universit\w+"
    r"|minister|ministry|government|president|parliament|congress|senate|knesset|elections?|votes?|voters?|resign\w*|authorit\w+|official\w*|embass\w+|diplomat\w*|sanction\w*|treaty|talks|summit|nuclear"
    r"|workers?|unions?|unpaid|licen[cs]e\w*|tax(?:es)?|owners?|market share|oil|gas|inflation|tariffs?|hacked|hackers?|cyber\w*|breaking|reports?|reported|sources?)\b", re.I)
# The words an advert is made of. A brand name is one word outside this list; two make it a report.
_AD_WORDS = frozenset('''
a an the and or of to in on at by for from with your you our we it is are be this that all no not non up off out get
ad advert advertisement sponsored sponsor paid partner partnership promotion post
bet bets betting casino casinos sportsbook sportsbooks sports sport slots slot poker blackjack roulette jackpot jackpots game games gaming live odds tips
bookmaker bookmakers bookie bookies place first best top number one biggest largest leading trusted favorite favourite world worlds
crypto bitcoin btc eth usdt wallet exchange trading kyc vpn hosting
bonus bonuses free spin spins welcome sign signup join register play deposit deposits claim win wins winning big huge more extra new now today here instant fast
withdrawal withdrawals payout payouts cashback reward rewards vip offer offers deal deals sale apply
code codes promo discount coupon voucher referral use save order purchase checkout shipping subscribe subscription month months year years day
app site online link bio click visit try only just until using enter every match matches lucky money cash real anonymous
'''.split())
_WORD = re.compile(r"https?://\S+|@\w+|#\w+|\b[\w-]+(?:\.[a-z]\w*)+\S*|[^\W\d_]+(?:['\u2019][^\W\d_]+)?|\w+")
_CODE_NAME = re.compile(r"\bcode:?\s+\w+", re.I)
_EMOJI = '\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u2300-\u23FF'
# One part: up to a line end, up to the end of a sentence, or up to the next emoji after a space.
_PART = re.compile(r"[^\n]+?(?:(?<=[.!?\u2026\u061F])(?=\s)|(?=\s[%s])|(?=\n)|$)" % _EMOJI)
# What an advert leaves behind it: a handle, a link, an age mark. No words.
_TAIL = re.compile(r"^(?:\s|[%s\uFE0F\u200D]|[|\-\u2013\u2014\u2022.:,()]|@\w+|https?://\S+|(?:www\.)?[\w-]+\.(?:com|net|io|gg|bet)\S*|\+\s?\d\d|\d\d\s?\+)*$" % _EMOJI)


def _is_ad(part):
    if any(c.isalpha() and not c.isascii() for c in part):
        return False                            # "Взрыв в Харькове", "Explosión en La Habana"
    other = [w for w in _WORD.findall(_CODE_NAME.sub('code', part)) if w.isalpha() and w.lower() not in _AD_WORDS]
    if len(other) >= 2 and not _MARK.search(part):
        return False                            # "Explosion en La Habana", "Patlama Ankara"
    if _MARK.search(part):
        return True
    if _NEWS.search(part):
        return False
    if _CODE.search(part) and _SALE.search(part):
        return True
    offers = {m.group(0).lower() for m in _OFFER.finditer(part)}
    if len(offers) >= 2:                        # "bet now with instant withdrawals"
        return True
    if not (_BETTING.search(part) or _SITE.search(part)):
        return False
    return bool(offers) or sum(bool(w.search(part)) for w in _WEAK) >= 2


def without_ads(text):
    """The post with no advert in it. '' when it was nothing but an advert."""
    if not isinstance(text, str) or not text:
        return text
    keep, cut, after = [], False, False
    pos = 0
    for m in _PART.finditer(text):
        part = m.group(0)
        if _is_ad(part) or (after and _TAIL.match(part) and ('://' not in part or _SITE.search(part))):
            keep.append(text[pos:m.start()])
            cut = after = True              # and the advert's own handle and age mark, but no source link
        else:
            keep.append(text[pos:m.end()])
            after = after and not part.strip()
        pos = m.end()
    if not cut:
        return text                             # not one letter of it changes
    left = re.sub(r"[ \t]+\n", "\n", ''.join(keep + [text[pos:]]))
    left = re.sub(r"\n{3,}", "\n\n", left).strip()
    if _TAIL.match(left):                       # nothing is left of it
        return text if _NEWS.search(text) else ''
    return left
