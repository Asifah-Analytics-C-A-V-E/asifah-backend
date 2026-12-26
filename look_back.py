"""
look_back.py -- Asifah Analytics -- SHARED MODULE (the same file on every backend)
v1.0.0 -- 26 December 2026

A LOOK BACK AT THE YEAR IS NOT THIS WEEK'S NEWS.

On Dec 25 2026 Vietnam went from L0 to L2 on a year-end "top 10" list. The list
was published this week, so the date rule kept it, but the events in it were
months old. Newspapers print hundreds of these from mid December to mid January.

WHAT COUNTS AS A LOOK BACK (the headline alone decides)
  "Top 10 events of 2026", "Year in review", "2026 in pictures", "The biggest
  stories of 2026", "Looking back at 2026", and the same forms in French,
  Spanish, Portuguese, Arabic, Russian, Ukrainian, Vietnamese, Chinese,
  Japanese and Korean.

WHAT DOES NOT
  * News that happens at the end of the year: a year-end party meeting in North
    Korea, a year-end press conference, "talks to finish by year-end".
  * A list of people or things in the news: "Top 10 most wanted militant killed".
  * A French "bilan" that means a death toll.
  * "Week in review": that is this week.
  * A body text that mentions the year's events. Only the headline is read.

A look back is dropped where old stories are dropped: recency_gate.filter_recent()
and evidence_gate.drop_stale(). scan_health.py still counts it, so leaving lists out
never makes a scan look thin. It starts no scan and calls no news source.
"""

import re
import threading
import time
import unicodedata

__version__ = '1.0.0'
COUNT_FOR = 900                     # seconds: one scan's count is not used for a later scan

_Y = r"(?:19|20)\d\d"
_N = (r"(?:\d{1,3}|five|six|seven|eight|nine|ten|dozen|cinq|sept|huit|neuf|dix|cinco|seis|siete|ocho|nueve|diez|"
      r"sete|oito|nove|dez)")
# The things such a list counts. People, companies and weapons are left out on purpose.
_THING = (r"(?:news |world |global |foreign |international |political |economic |diplomatic |domestic |national |"
          r"defen[cs]e |security |military |biggest |major |key |most \w+ |outstanding |notable |important |"
          r"african |asian |headline[- ]?\w* )*"
          r"(?:events?|stories|news|moments?|headlines|highlights|developments|milestones|photos|images|pictures|"
          r"takeaways|issues|trends|crises|conflicts|quotes|reads)")
_BIG = r"(?:top|biggest|major|key|most[- ](?:read|viewed|important|memorable|significant|notable|popular)|defining|outstanding|best|standout|memorable)"

_LATIN = re.compile("|".join([
    # English
    r"\b(?:the )?years? in (?:review|pictures|photos?|images|cartoons|numbers|graphics|maps|charts|quotes|headlines|news|pics)\b",
    r"\b%s(?: year)? in (?:review|pictures|photos?|images|cartoons|numbers|graphics|maps|charts|quotes|headlines|pics|retrospect)\b" % _Y,
    r"\b(?:year|%s)[- ]?(?:in[- ])?retrospect(?:ive)?\b" % _Y,
    r"\bretrospective (?:of )?(?:the year|%s)\b" % _Y,
    r"\byear[- ]?enders?\b",
    r"\b(?:year[- ]end|end[- ]of[- ](?:the[- ])?year|annual) (?:review of (?:the (?:year|news)|%s)|round-?up|recap|wrap(?:-?up)?|list|special|retrospective|look ?back)\b" % _Y,
    r"\byear[- ]end review\b",
    r"\b(?:look(?:s|ing)?|a look|glanc\w+) back (?:at|on|over) (?:the (?:past |last )?(?:year|12 months)|%s|(?:a|an) (?:\w+ )?year)\b" % _Y,
    r"\b(?:review|recap|round-?up|wrap(?:-?up)?|rewind|timeline|flashback) (?:of )?(?:the year\b|%s(?=\s*(?:$|[:,;.|(\u2013\u2014-]|in\b)))" % _Y,
    r"\b(?:%s|year)(?:[- ](?:end))?[- :]+(?:recap|round-?up|rewind|wrapped|wrap-?up|flashback|highlights)\b" % _Y,
    r"\bthe year (?:that was|we |when |of the |in which )",
    r"\bthe year %s\b.{0,3}(?:in|was|that)\b" % _Y,
    r"\b(?:events|stories|news|moments|headlines|highlights|developments|milestones|photos|images|pictures|people|things|trends|crises|conflicts|wars|lessons|numbers|charts|maps)\b"
    r"[^.;:?!]{0,45}?\b(?:that (?:shaped|defined|marked|made|changed|shook|rocked|dominated|moved)|shaping|defining|marking) (?:the (?:year|world in)\b|%s|(?:\w+ ){0,3}in (?:the year|%s))" % (_Y, _Y),
    r"\b%s (?:%s )?(?:of|in|from) (?:the year\b|%s\b)" % (_BIG, _THING, _Y),
    r"\b(?:stories|people|events|names|issues)\b[^.;:?!]{0,25}\b(?:made|make|makes|hit|dominated|grabbed) (?:the )?headlines\b[^.;?!]{0,25}\b(?:%s|the year)\b" % _Y,
    r"\btop %s\b[- ]%s\b" % (_N, _THING),
    r"\b%s %s\b[^.;:?!]{0,30}\b(?:of|in|from) (?:the year|%s)\b" % (_N, _THING, _Y),
    r"\b%s(?:'s|s)? (?:%s) %s\b" % (_Y, _BIG, _THING),
    r"\bhow %s (?:changed|shaped|reshaped|became|went|unfolded|exposed|tested|broke|remade)\b" % _Y,
    r"\b(?:news ?stor(?:y|ies)|newsmakers?|persons?|people|photos?|words?) of the year\b", r"\beditors?'?s? picks (?:for|of|from) %s\b" % _Y,
    r"^(?:the )?\w+(?: \w+){0,2} in %s$" % _Y,                       # the whole headline: "Armenia in 2026"
    r"\bwhat (?:happened in|we learned (?:in|from)) %s\b" % _Y,
    # French (accents are removed before matching)
    r"\b(?:retrospective|retro) (?:de )?(?:l'annee|%s)\b" % _Y, r"\b%s\s*:?\s*(?:la )?retrospective\b" % _Y, r"^retrospective\b",
    r"\bbilan (?:de (?:l'annee|fin d'annee)|(?:de )?%s|annuel)\b" % _Y,
    r"\b(?:l'annee|%s) en (?:images|photos|chiffres|cartes|bref)\b" % _Y, r"\bl'annee %s (?:en|vue|a ete)\b" % _Y,
    r"\b(?:temps forts|faits marquants|moments? forts?|evenements? (?:marquants?|majeurs?)|actualites? marquantes?)\b[^.;?!]{0,30}\b(?:l'annee|%s)\b" % _Y,
    r"\b(?:evenements?|faits|images|moments|actus?|infos)\b[^.;?!]{0,30}\bqui ont (?:marque|fait|faconne|secoue)\b[^.;?!]{0,15}\b(?:l'annee|%s)\b" % _Y,
    r"\b(?:nouvelle|personnalite|evenement|photo)\b[^.;?!]{0,25}\bde l'annee(?: %s)?\b" % _Y,
    r"\bce qu'il faut retenir de (?:l'annee|%s)\b" % _Y,
    # Spanish and Portuguese
    r"\b(?:resumen|balance|recuento|repaso|retrospectiva|resumo|balanco)(?: informativo| noticioso)? (?:(?:de|del|do|da) )?(?:ano|%s)\b" % _Y,
    r"\b(?:el|o) ano (?:en|em) (?:imagenes|imagens|fotos|cifras|numeros|resumen|resumo|noticias)\b", r"\b%s (?:en|em) (?:imagenes|imagens|fotos|cifras|numeros|resumen)\b" % _Y,
    r"\b(?:lo mas (?:destacado|leido|importante|relevante)|lo mejor|lo que (?:dejo|marco)|asi fue|o que marcou)\b[^.;?!]{0,30}\b(?:ano|%s)\b" % _Y,
    r"\b(?:hechos|noticias|acontecimientos|sucesos|eventos|momentos|fatos|acontecimentos|imagenes|historias)\b[^.;?!]{0,40}\b(?:que (?:marcaron|marcaram|definieron|sacudieron|dejo)\b[^.;?!]{0,25}(?:ano|%s)|(?:mas|mais) \w+ (?:de|del|do|en|em) (?:ano|%s))\b" % (_Y, _Y),
    r"\b(?:anuario|retrospectiva) %s\b" % _Y, r"#?\blo ?mas ?(?:visto|leido|destacado) ?de ?%s\b" % _Y,
    # Vietnamese (tone marks are removed before matching)
    r"\b(?:\d{1,2}|muoi) (?:su kien|tin tuc|van de|dau an)\b", r"\b(?:su kien|dau an) (?:noi bat|tieu bieu)\b[^.;?!]{0,40}\b(?:nam|%s)\b" % _Y,
    r"\bnhin lai (?:nam|%s)\b" % _Y,
    # German and Turkish
    r"\bjahresruckblick\b", r"\bruckblick (?:auf )?(?:das jahr )?%s\b" % _Y, r"\b%s[' ]?\w{0,4} (?:one cikan|damga vuran)" % _Y,
]), re.I)

_OTHER = re.compile("|".join([
    # Russian and Ukrainian
    r"(?<!\w)(?:итоги|підсумки)\s+(?:%s|(?:уходящего\s+|прошедшего\s+|минулого\s+)?(?:года|року))" % _Y,
    r"(?:главны[ехм]+|ключевы[ехм]+|важнейши[ехм]+|головн\w+|найважливіш\w+)\s+(?:\w+\s+)?(?:событи\w+|новост\w+|поді\w+|новин\w+)\s+(?:%s|года|року)" % _Y,
    r"(?:топ|top)[- ]?\d+\s+(?:\w+\s+)?(?:событи\w+|новост\w+|поді\w+|новин\w+)",
    # Arabic: "harvest of the year / of 2026", "the top events of 2026"
    r"حصاد\s+(?:ال)?(?:عام|سنة|%s)" % _Y, r"(?:ابرز|اهم)\s+(?:ال)?(?:احداث|اخبار|محطات)\s+(?:ال)?(?:عام|سنة|%s)" % _Y, r"(?:عام|سنة)?\s*%s\s+في\s+(?:صور|ارقام)" % _Y,
    # Chinese, Japanese, Korean
    r"(?:十|10|二十|20|五|5)大(?:国际|國際|国内|國內|外交|经济|經濟|军事|軍事|科技|体育)?(?:新闻|新聞|事件|ニュース|뉴스|사건)",
    r"年(?:终|終|度)(?:盘点|盤點|总结|總結|回顾|回顧)", r"(?:回顾|回顧|盘点|盤點)%s" % _Y, r"%s\s*年?(?:回顾|回顧|盘点|盤點|を振り返る|総まとめ|重大ニュース)" % _Y,
    r"(?:今年|この1年|1年|一年)(?:を振り返|の重大ニュース|の10大)",
    r"(?:10|십)대\s*(?:\S+\s*)?뉴스", r"(?:%s년?|올해의?|연말)\s*(?:\S+\s*)?결산" % _Y, r"(?:%s년?|올해)(?:를|을)?\s*(?:돌아보|되돌아)" % _Y,
]))

# Words that make it news of the week even in a list-like headline.
_NOT = re.compile(r"\b(?:most[- ]wanted|week in (?:review|pictures|photos)|weekly (?:review|round-?up|digest|recap)|this week|fiscal|quarter|"
                  r"plenary|party (?:meeting|congress)|press conference|summit)\b", re.I)


def _plain(text):
    """Lower case, straight quotes, no accents. Arabic hamza forms become plain alif."""
    t = str(text or '').replace('\u2019', "'").replace('\u2018', "'").replace('\u0111', 'd').replace('\u0110', 'D')
    t = unicodedata.normalize('NFKD', t)
    # Japanese voicing marks and the Cyrillic short i are letters, not accents.
    t = ''.join(c for i, c in enumerate(t) if not unicodedata.combining(c) or c in '\u3099\u309a'
                or (c == '\u0306' and t[i - 1] in '\u0438\u0418'))
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFC', t)).strip().lower()


def _headline(a):
    if not isinstance(a, dict):
        return str(a or '')
    title = str(a.get('title') or '')
    if ' - ' in title:                                  # Google News puts the publisher last
        head, tail = title.rsplit(' - ', 1)
        if head.strip() and 0 < len(tail.strip()) <= 60:
            return head
    return title


def is_look_back(article):
    """True when the headline is a look back at a year. Takes an article or a headline. Never raises."""
    try:
        t = _plain(_headline(article))
        if len(t) < 6 or _NOT.search(t):
            return False
        return bool(_LATIN.search(t) or _OTHER.search(t))
    except Exception:
        return False


_left_out = threading.local()       # how many this scan left out, for scan_health.py


def drop_look_backs(articles):
    """(articles without look backs, how many were left out). Never raises."""
    try:
        kept = [a for a in articles or [] if not is_look_back(a)]
        n = len(articles or []) - len(kept)
        # A scan can clean a second, smaller pool (Cuba's scenario search). The larger number counts.
        old = getattr(_left_out, 'seen', None)
        now = time.time()
        if n and (not old or now - old[1] > COUNT_FOR or n > old[0]):
            _left_out.seen = (n, now)
        return kept, n
    except Exception:
        return articles, 0


def take_left_out():
    """How many look backs this thread's scan left out, once. scan_health.py adds them to
    the articles it counts: they came in, so the searches worked and the scan is not thin."""
    try:
        seen = getattr(_left_out, 'seen', None)
        _left_out.seen = None
        return seen[0] if seen and time.time() - seen[1] <= COUNT_FOR else 0
    except Exception:
        return 0
