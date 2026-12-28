"""
israel_news_counts.py -- Asifah Analytics, Middle East backend
v1.0.0 -- 28 December 2026

WHAT THE NEWS COUNTS ON THE ISRAEL PAGE HOLD.

Before this file, "Strike Events" was every story from four searches plus every Telegram message
of the week, on any subject (3,020 on Dec 28 2026). "High-Severity Events" matched parts of words,
so "warning" was "war" and "deadline" was "dead". "Election mentions" matched whole phrases such as
"early elections Israel", so it missed the first no-confidence motions of Dec 21 2026, and it
counted a newspaper's section name ("Elections 2026").

Each function reads one headline (or the start of one Telegram message) and answers yes or no.
A count is a count of REPORTS. Ten reports about one strike are ten.

  mentions_strike(text)       a military strike, in Israel's war: Israel, Gaza, the West Bank,
                              Lebanon, or a strike elsewhere that names Israel. Not a strike by
                              workers, a struck deal or a law that is struck down.
  mentions_fighting(text)     fighting or deaths, whole words only.
  election_talk(text)         a possible early election or the fall of ISRAEL'S government. Not an
                              election in another country, and not the fall of an earlier government.
  shown(article)              the headline may stand on the page: it comes from an outlet that we
                              know. Google News gives old stories a new date, mostly small sites'.

It reads no news and stores nothing. English, Hebrew and Arabic.
"""

import re

import central_bank_lines
import evidence_rules as _ER

__version__ = '1.0.0'

_I = re.I

# -- Where ------------------------------------------------------------------
_ISRAEL = re.compile(
    r"\bisrael(?:i|is|'s)?\b|\bidf\b|\biaf\b|\btel aviv\b|\bjerusalem\b|\bhaifa\b|\beilat\b|\bnegev\b|\bgalilee\b|\bgolan\b|\bzionist\b"
    r"|ישראל|צה\"?״?ל|תל[ -]אביב|ירושלים|חיפה|אילת|חיל האוויר"
    r"|إسرائيل|اسرائيل|الاحتلال|تل أبيب|العدو الصهيوني|الصهيوني", _I)
_NEAR = re.compile(
    r"\bgaza(?:n|ns)?\b|\bwest bank\b|\bhamas\b|\bislamic jihad\b|\brafah\b|\bkhan (?:younis|yunis)\b|\bjenin\b|\btulkarm\b|\bnablus\b|\bhebron\b|\bjabalia\b"
    r"|\bleban(?:on|ese)\b|\bbeirut\b|\bdahi(?:y|ye|yeh|eh)\b|\bhi?e?zb[ou]ll?ahs?\b|\bhizballah\b|\bbekaa\b|\bnabatie?yeh\b|\bbint jbeil\b|\blitani\b"
    r"|עזה|חמאס|רפיח|ח'אן יונס|ח׳אן יונס|ג'נין|ג׳נין|לבנון|ביירות|חיזבאללה|יהודה ושומרון"
    r"|غزة|حماس|رفح|خان يونس|جنين|طولكرم|نابلس|الضفة|لبنان|بيروت|الضاحية|حزب الله|النبطية|البقاع", _I)


def _telegram(article):
    return 't.me/' in str(article.get('url') or '')


def _headline(article):
    """The headline without the paper's name. A Telegram message is read whole."""
    return str(article.get('title') or '') if _telegram(article) else _ER.headline_of(article)


def _here(text):
    return bool(_ISRAEL.search(text) or _NEAR.search(text))


# -- Strikes ----------------------------------------------------------------
# Another meaning. These words are taken out before anything is looked for.
_IDIOM = re.compile(
    r"\bstr(?:ike|ikes|iking|uck) (?:a |an |the |up |out |new |historic |major |\w+ )?(?:deals?|agreements?|accords?|bargains?|balance|chords?|tone|pose|gold|oil|note|partnerships?|compromises?|alliances?)\b"
    r"|\bstr(?:ike|ikes|iking|uck) down (?:\w+ ){0,4}(?:laws?|bill|clause|rule|ruling|legislation|appointment|decision)\b|\bstruck down by (?:the |israel's )?(?:\w+ ){0,2}(?:court|judges?)\b"
    r"|\bstruck by (?:a )?(?:car|vehicle|lightning|bus|truck|illness)\b|\blightning str(?:ikes?|uck)\b|\bstrik(?:ing|ingly) (?:similar|contrast|difference|photo|image|resemblance)\b"
    r"|\b(?:general|hunger|labou?r|wildcat|sympathy|rent|solidarity|rail(?:way)?) strikes?\b"
    r"|\b(?:drones?|missiles?|rockets?|weapons?) (?:maker|firm|company|manufacturer|start-?up|deal|sale|export|scientist|industry)s?\b", _I)
# Words that can only be military.
_ARMS = re.compile(
    r"\bair[- ]?(?:strike|raid)s?\b|\bdrone (?:strike|attack)s?\b|\bmissile (?:strike|attack|fire|barrage)s?\b"
    r"|\b(?:missiles?|rockets?|drones?)\b.{0,40}\b(?:fired|launched|hits?|struck|strikes?|kills?|killed|intercepted|land(?:s|ed)|slams?|target(?:s|ed)?)\b"
    r"|\b(?:fires?|fired|launch(?:es|ed)?|intercept(?:s|ed)?|shoots? down|shot down)\b.{0,40}\b(?:missiles?|rockets?|drones?|uavs?)\b"
    r"|\b(?:bomb(?:s|ed|ing|ings|ards?|arded|ardment)|shell(?:ed|ing))\b"
    r"|תקיפ(?:ה|ות|ת)(?! (?:מינית|של (?:שוטר|רופא|מורה|אחות|נהג)))|(?:צה\"?״?ל|חיל האוויר|ישראל|המטוסים) (?:תקף|תקפה|תקפו|הפציץ|הפציצו)|הפצצ|(?:מטח|ירי|שיגור|שיגורי) (?:רקטות|טילים)"
    r"|(?:שוגר|יורט|נורו|ירו|ירה|נפל).{0,20}(?:טיל|רקט)|(?:טיל|טילים|רקטה|רקטות) (?:שוגר|יורט|נפל|פגע)"
    r"|غار(?:ة|ات)|قصف|ضربة (?:جوية|صاروخية|إسرائيلية|اسرائيلية)|ضربات|(?:إطلاق|أطلق|سقوط|اعتراض).{0,25}(?:صاروخ|صواريخ|مسي)", _I)
_STRIKE = re.compile(r"\b(?:strikes?|striking|struck)\b", _I)
_LABOUR = re.compile(
    r"\b(?:workers?|unions?|labou?r|teachers?|doctors?|nurses?|residents|pilots|drivers?|employees?|staff|students?|lecturers?|professors?|histadrut|wages?|salar(?:y|ies)|walk[- ]?outs?)\b"
    r"|\b(?:on|end(?:s|ed)?|call(?:s|ed)?(?: a)?|cancel(?:s|led)?(?: a)?|threaten(?:s|ed)?(?: a)?) strike\b(?=\s*(?:$|over|after|until|amid|as |,))", _I)
# "Aid workers killed in Israeli strike" is not a strike by workers.
_ARMED = re.compile(
    r"\b(?:kill(?:s|ed|ing)?|wound(?:s|ed)?|injur\w+|dead|deaths?|dies|died|idf|iaf|army|military|warplanes?|jets?|hezbollah|hizballah|hizbollah|hamas|houthis?)\b"
    r"|\bisraeli strikes?\b(?! by)|\bstrikes? (?:on|near|against|targets?|hits?)\b", _I)


def mentions_strike(text):
    """A report that mentions a military strike, by Israel or on it, or in Gaza, the West Bank or Lebanon."""
    text = _IDIOM.sub(' ', str(text or '').replace('\u2019', "'"))
    if not _here(text):
        return False
    if _ARMS.search(text):
        return True
    return bool(_STRIKE.search(text) and (_ARMED.search(text) or not _LABOUR.search(text)))


# -- Fighting or deaths -----------------------------------------------------
_FIGHTING = re.compile(
    r"\bwars?\b(?! (?:of words|on (?:drugs|waste|crime|cancer)|room|games?|movie|film|museum|memorial|bride|chest))"
    r"|\b(?:explosions?|blasts?|killed|kills?|killing|dead|deaths?|deadly|casualt(?:y|ies)|wounded|(?:dies|died|succumbs?) (?:of|to|from) (?:\w+ )?(?:wounds|injuries)|invasion|invades?|offensive|ground operation|clash(?:es|ed)?|gunfire|gunmen|gunman|ambush(?:ed)?|escalation)\b"
    r"|\b(?:attacks?|attacked|attackers?)\b|\bceasefire collapses?\b|\bballistic\b|\bopen(?:s|ed) fire\b|\bstabb(?:ed|ing)\b"
    r"|נהרג|הרוג|נרצח|פצוע|פיגוע|פיצוץ|מלחמה|לחימה|קרבות|חילופי אש"
    r"|قتل|قتيل|قتلى|مقتل|شهيد|شهداء|استشه|جرحى|انفجار|حرب|اشتباك|هجوم", _I)
_WORDS_ONLY = re.compile(r"\b(?:heart|panic|verbal|personal|cyber|legal|political|media) attacks?\b|\bdead(?:lock\w*|line\w*| sea)\b|\bcharm offensive\b", _I)


def mentions_fighting(text):
    """A report of fighting or deaths. Whole words: 'warning' is not 'war'."""
    text = str(text or '').replace('’', "'")
    return mentions_strike(text) or bool(_FIGHTING.search(_WORDS_ONLY.sub(' ', text)))


def counts_as_fighting(article):
    """The same for one story. A Telegram channel can be about any country, so its message must
    also name the place."""
    text = _headline(article)
    return mentions_fighting(text) and (not _telegram(article) or _here(text))


# -- A possible early election ---------------------------------------------
# Names that belong to Israeli politics alone.
_KNESSET = re.compile(
    r"\bknesset\b|\beisenkot(?:'s)?\b|\blikud\b|\byashar\b|\byesh atid\b|\byisrael beyt?[ei]nu\b|\botzma yehudit\b|\bra'?am\b|\butj\b|\bshas\b|\bb'?yachad\b|\bsmotrich\b|\bben[- ]gvir\b|\bnetanyahu\b|\blapid\b|\bbennett\b|\bliberman\b"
    r"|כנסת|איזנקוט|נתניהו|ליכוד|לפיד|בנט|ליברמן|קואליציה|ממשל|הבחירות|בחירות"
    r"|الكنيست|آيزنكوت|أيزنكوت|ايزنكوت|نتنياهو|الليكود", _I)
_VOTE = re.compile(
    r"\bno[- ]confidence\b|\b(?:early|snap|new|another|fresh|sixth|repeat) elections?\b|\belections? (?:date|in 2027|in the spring|next (?:year|spring|month))\b"
    r"|\bif (?:an? )?elections? (?:were|was) held\b|\b(?:go|goes|going|head(?:s|ed|ing)?|back|return(?:s|ing)?) (?:back )?to (?:the polls|the ballot box|(?:early |new |snap |another )?elections?)\b"
    r"|\b(?:dissolv(?:e|es|ed|ing)|dissolution|disperse|dispersal)\b.{0,30}\b(?:knesset|parliament)\b|\b(?:knesset|parliament)\b.{0,20}\b(?:dissolv(?:e|es|ed|ing)|dissolution|dispersal|disperses?)\b"
    r"|\b(?:government|coalition)\b.{0,40}\b(?:collaps(?:e|es|ed|ing)|toppl(?:e|es|ed|ing)|falls|falling|fell|(?:will|may|could|might|about to|set to) (?:soon )?fall|crumbl(?:e|es|ing)|on the brink|loses? (?:its )?majority)\b"
    r"|\b(?:toppl(?:e|es|ing)|bring(?:s|ing)? down|brought down|oust(?:s|ing)?)\b.{0,40}\b(?:government|coalition|eisenkot)\b"
    r"|\b(?:quits?|leaves?|bolts?|exits?) (?:the )?(?:\w+ )?(?:coalition|government)\b|\bcaretaker government\b"
    r"|\bbudget\b.{0,40}\b(?:fails|elections?|fall of|falls)\b"
    r"|בחירות (?:מוקדמות|חדשות|חוזרות|בזק)|(?:ל|ה)?(?:פיזור|פזר|תפזר) (?:את )?(?:ה)?כנסת|חוק (?:ה)?פיזור|ממשלת מעבר|אי[- ]?(?:ה)?אמון|מועד (?:ה)?בחירות|(?:קריסת|נפילת|הפלת|להפיל את) (?:ה)?(?:ממשל|קואליציה)|(?:פורש|פורשת|פורשים|יפרשו|לפרוש|פרש|פרשה) מה(?:ממשלה|קואליציה)"
    r"|انتخابات (?:مبكرة|جديدة)|حل الكنيست|حجب الثقة|سحب الثقة|(?:سقوط|إسقاط|انهيار) (?:حكومة|الحكومة|الائتلاف)", _I)
# The fall of a government that is already gone. "Former prime minister" stays in.
_EARLIER = re.compile(
    r"(?<!former )(?<!ex-)\b(?:prime minister|pm) (?:benjamin |binyamin |naftali |yair )?(?:netanyahu|bennett|lapid)\b"
    r"|\b(?:netanyahu|bennett|lapid)(?:'s)?(?:[- ]led)? (?:government|coalition)\b|\bbennett[- ]lapid\b|\blapid\b.{0,30}\bcaretaker\b|\b2(?:4th|5th) knesset\b|\b20(?:1\d|2[0-5])\b"
    r"|ממשלת (?:נתניהו|בנט|לפיד)|ראש הממשלה (?:בנימין )?(?:נתניהו|בנט|לפיד)|حكومة (?:نتنياهو|بينيت|لابيد)", _I)
_ABROAD = (r"(?:u\.?s\.?|american|britain|british|uk|germany|german|france|french|spain|spanish|italy|italian|hungary|hungarian|bulgaria\w*|romania\w*|serbia\w*|kosovo|poland|polish|"
           r"ukrain\w+|russian?|turk\w+|iraq\w*|iran\w*|leban\w+|syria\w*|jordan\w*|egypt\w*|kuwait\w*|palestinian|hamas|japan\w*|thai\w*|nepal\w*|pakistan\w*|india\w*|bangladesh\w*|canad\w+|australia\w*|"
           r"dutch|netherlands|belgi\w+|portug\w+|gree(?:k|ce)|cyprus|cypriot|armenia\w*|georgia\w*|czech|slovak\w*|austria\w*|sweden|swedish|danish|denmark|greenland\w*|brazil\w*|peru\w*|libya\w*|tunisia\w*)")
_OTHER_VOTE = re.compile(
    r"\b%s(?:'s)?\b.{0,45}\b(?:elections?|polls|no[- ]confidence|parliament|government|coalition)\b|\b(?:elections?|no[- ]confidence|government|coalition)\b.{0,20}\b(?:in|of) %s\b"
    r"|(?:בחירות|אי[- ]?אמון|ממשל|קואליציה).{0,30}(?:בולגריה|גרמניה|צרפת|בריטניה|ספרד|איטליה|עיראק|טורקיה|קוסובו|יפן|הונגריה|רומניה|סרביה|פולין|אוקראינה|לבנון|קנדה|הולנד|איראן|סוריה|ירדן|כווית|פורטוגל|יוון|קפריסין)"
    r"|(?:انتخابات|حكومة|الحكومة|الثقة).{0,30}(?:لبنان|العراق|الأردن|الكويت|تركيا|بلغاريا|ألمانيا|فرنسا|بريطانيا|ليبيا|تونس)" % (_ABROAD, _ABROAD), _I)


def strike_report(article):
    """mentions_strike() for one story."""
    return mentions_strike(_headline(article))


def election_talk(text):
    """A headline about a possible early election in Israel, or about the fall of its government."""
    text = str(text or '').replace('’', "'")
    if not _VOTE.search(text) or _EARLIER.search(text):
        return False
    if _KNESSET.search(text):
        # A name such as Netanyahu can comment on another country's vote.
        return not (_OTHER_VOTE.search(text) and not re.search(r"\bknesset\b|\beisenkot|\bisraeli? (?:\w+ )?(?:elections?|government|coalition)|כנסת|איזנקוט|الكنيست", text, _I))
    return bool(_ISRAEL.search(text) and not _OTHER_VOTE.search(text))


def why_not_election(article, days, now=None):
    """None when the story counts. Otherwise the reason, for the log. '' means it is on another subject.

    The date is read even while the page's news window is off: a story from 2022 about a
    dissolved Knesset says nothing about the next election."""
    from recency_gate import parse_published
    from datetime import datetime, timedelta, timezone
    head = _headline(article)
    head = re.sub(r"\s+-\s+(?:בחירות|elections?|election) 20\d\d\s*$", '', head, flags=_I)   # a paper's section name
    if not election_talk(head):
        return 'about an earlier government' if _VOTE.search(head) and _EARLIER.search(head) and (_KNESSET.search(head) or _ISRAEL.search(head)) else ''
    now = now or datetime.now(timezone.utc)
    when = parse_published(article.get('dated') or article.get('published') or '', now=now)
    if when is None:
        return 'no date'
    return 'too old' if when < now - timedelta(days=days + 1) else None


# -- Which headlines may stand on the page ----------------------------------
_ISRAELI_PAPERS = re.compile(
    r"^(?:the )?(?:times of israel|jerusalem post|jpost(?:\.com)?|haaretz(?: \(alt path\))?|ynet(?:news|global)?|jns|jns\.org|jewish news syndicate|jta|jewish telegraphic agency|israel hayom|i24 ?news|globes|calcalist|ctech|maariv|walla!?(?: news)?|"
    r"kan(?: news)?|n12|mako|channel 1[2-4](?: news)?|srugim|arutz sheva|israel national news|zman(?: yisrael)?|the forward|forward|sky news|new york post|newsweek|the hill|the independent|the telegraph|the times|irish times|the irish times|"
    r"הארץ|ynet|כלכליסט|מעריב|וואלה|ישראל היום|גלובס|סרוגים|זמן ישראל|כאן|ערוץ 14)$", _I)


def shown(article):
    """The headline comes from an outlet that we know."""
    name = _ER.outlet_of(article)
    source = str(article.get('source') or '') if isinstance(article.get('source'), str) else ''
    return any(central_bank_lines.known_outlet(n) or _ISRAELI_PAPERS.match(' '.join(n.split())) for n in (name, source) if n)
