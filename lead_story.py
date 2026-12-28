"""
lead_story.py -- Asifah Analytics -- SHARED MODULE (byte-identical on all 5 backends)
v1.0.1 -- 28 December 2026
  v1.0.1  A fact-check of a video or a photo is a last resort too. On December 28 Sudan
          quoted one (CNN Arabic) because its headline has the word "attacks".

WHICH HEADLINE EXPLAINS A LEVEL.

The level line on each country page ends with "because the strongest reporting is
<headline> (<outlet>)". level_gate.py took the first story in the busiest actor's
list. Most trackers keep that list in feed order. So on December 27 Egypt quoted a
Facebook post, Armenia a date ("Friday, 25 December 2026"), Kazakhstan 35 years of
ties, Russia a Telegram post about a Christmas tree and Sudan a Facebook video.

THE RULE
  1. Never quote a social post, a date, a tracker's own label or a ceremony. If
     nothing else is there, quote nothing: the line then says "the reporting in this
     scan". An opinion piece, a question, a fact-check or a story older than a week
     is a last resort.
  2. A story that the tracker itself names (top_signals, top_headlines, evidence)
     comes first, as before. When it names a crossed red line, the report behind that
     line is quoted, not the name of the line.
  3. Then the hottest thread. Its first story stays, unless the tracker rates each
     story: then the highest rating leads.
  4. At L2 and above, a story that names no act and no threat gives way to one that
     does: first in the threads at the same level, then (at L3 and above) in the
     others. At L4 and above, an act at the same level comes before a threat.

It reads only what the tracker saved. It makes no fetch and CHANGES NO LEVEL.
level_gate._best_headline() calls pick(). On an error, level_gate uses its old rule.
"""
import re
from datetime import datetime, timedelta, timezone

__version__ = '1.0.1'

FRESH_DAYS = 7
NAMED = ('top_signals', 'top_headlines', 'evidence')

_SOCIAL_HOST = re.compile(r"^https?://(?:[\w-]+\.)*(?:t\.me|telegram\.(?:me|org)|facebook\.com|fb\.(?:com|watch)|twitter\.com|x\.com|youtube\.com|youtu\.be|"
                          r"instagram\.com|tiktok\.com|reddit\.com|bsky\.app|threads\.net|vk\.com|weibo\.com|lemmy\.\w+)(?:/|$)", re.I)
_SOCIAL_NAME = re.compile(r"^(?:facebook|fb|telegram|youtube|twitter|x|instagram|tiktok|reddit|bluesky|threads|vk|weibo)(?:\.com)?$|^telegram\b|^bluesky\b|^reddit\b|^r/\w|^@\w", re.I)
_DATE_WORDS = re.compile(r"(?i)\b(?:mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?\b|\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
                         r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b|\b(?:news|headlines?|daily|weekly|brief(?:ing)?|digest|quiz|of|the|for|week|day|and|to)\b|\d+(?:st|nd|rd|th)?")
_CEREMONY = re.compile(
    r"(?i)\banniversar|\bcommemorat|\bmemorial\b|\bmonument\b|\bmartyrdom\b|\bcongratulat|\bbirthday\b|\bchristmas (?:tree|greeting|message)|\bmarks? \d+ years|\bin pictures\b|^photos?\b|"
    r"\banniversaire|\bcommémor|\bfélicit|\baniversari|\bconmemor|\bcumplea[nñ]os|\bfelicit(?:a|ó|an|aron)\b|\bfeliz navidad|\bcomemora|\bparabeniz|"
    r"поздрав|годовщин|юбиле|памятник|річниц|вітає з|\baniversare|\bfelicită|"
    r"ذكرى|(?:^|\s)[يت]?هن[ئا]|تهنئ|يهنئ|سالگرد|سالروز|یادبود|תמונות|周年|기념")
_ACCIDENT = re.compile(r"(?i)\b(?:accidents?|earthquakes?|quakes?|floods?|flooding|landslides?|storms?|wildfires?|crash(?:es|ed)? kills?|traged(?:y|ia|ie)|sismos?|terremotos?|inundacion\w*|"
                       r"accidentes?|séisme|inondations?|vuelco)\b|زلزال|فيضان|землетрясен|наводнен")
_OPINION = re.compile(r"(?i)^(?:why|how|what)\b|[?؟]$|^¿|/(?:opinions?|editorials?|op-ed|blogs?)/|^(?:opinion|editorial|op-ed|analysis|explainer|viewpoint|commentary)\b\s*[:|–—-]|\s[:|–—-]\s*(?:opinion|analysis|op-ed|editorial|explainer|fact check)$")

_FACT_CHECK = re.compile(r"(?i)/(?:fact-?check\w*|verificat?\w*|desinformaci[oó]n|factuel)/|\bfact[- ]?check\w*|\bdebunk\w*|\b(?:old|fake|doctored|ai[- ]generated) (?:videos?|photos?|images?|footage|clips?)\b|"
                         r"\b(?:es|é) fals[oa]\b|\bfato ou fake\b|\binfox\b|(?:^|\s)(?:حقيقة|ما حقيقة|ما صحة) (?:ال)?(?:فيديو|مقطع|صور|خبر)|(?:فيديو|مقطع|صورة) (?:قديم|مفبرك|مضلل)")

_L, _R = r"(?<![\w'’-])", r"(?![\w])"
_ACT = re.compile(
    r"(?i)" + _L + r"(?:attack(?:s|ed|ing|ers?)?|air ?strikes?|strikes? (?:on|in|at|kill\w*|hits?|by|that|near)|(?:drone|missile|rocket|military|israeli|russian|us|u\.s\.) strikes?|struck|hits|bomb(?:s|ed|ing|ings)?|bombard\w*|"
    r"shell(?:ed|ing)|drones?|missiles?|rockets?|kill(?:s|ed|ing|ings)?|dead|deaths?|deadly|massacre\w*|behead\w*|wound(?:s|ed)|injur(?:es|ed)|clash(?:es|ed)?|fighting|battles?|offensives?|assaults?|ambush\w*|raid(?:s|ed)?|"
    r"invad(?:e[sd]?|ing)|invasion|incursions?|seiz(?:e[sd]?|ures?)|captur(?:e[sd]?|ing)|overr[ua]n|shoot(?:s|ing)?s?|shot|gunfire|gunmen|blasts?|explo(?:de[sd]?|sions?)|sabotage\w*|blockad\w*|hijack\w*|abduct\w*|kidnap\w*|coup|"
    r"violat(?:es?|ed|ing|ions?)|breach(?:es|ed)?|intercept\w*|cross(?:es|ed) .{0,24}?border|"
    r"attaqu\w+|frappes?|tu(?:e|ent|é|és|ées)|morts?|combats?|bombard\w+|offensive|enlev\w+|enlèvements?|affrontements?|"
    r"ataques?|atac\w+|ataca\w*|bombarde\w*|mata(?:n|ron|do|dos)?|muert[oa]s?|muertes?|heridos?|asesina\w*|homicidios?|secuestr\w+|enfrentamientos?|ofensiva|explosi(?:ó|o)n\w*|mortos?|sequestr\w+|"
    r"atacuri|dron[eăa]\w*|rachet[eă]|exploz\w+)" + _R +
    r"|атак|удар(?!ен по)|обстрел|обстріл|ракет|дрон|беспилотник|безпілотник|взрыв|вибух|убит|погиб|загин|наступлени|диверси|"
    r"هجوم|هجمات|يهاجم|قصف|غارة|غارات|ضربة|ضربات|مسيّ?رة|مسيّ?رات|صاروخ|صواريخ|مقتل|قتلى|قتل|اشتباك|معارك|تدمير|انفجار|استهداف|"
    r"حمله|حملات|موشک|پهپاد|کشته|انفجار|התקפ|תקיפ|תקף|טיל|כטב|הרוג|נהרג|פיצוץ|攻击|袭击|导弹|空袭|미사일|공격")
_THREAT = re.compile(
    r"(?i)" + _L + r"(?:threat(?:s|ens?|ened|ening)?|warns?|warned|warnings?|vow(?:s|ed)?|ultimatum|retaliat\w*|respond decisively|red lines?|sanction\w*|tariffs?|accus(?:e[sd]?|ing|ations?)|condemn\w*|denounc\w*|blames?|"
    r"escalat\w*|tensions?|standoff|dispute[sd]?|crisis|conflict|war|troops?|warships?|military buildup|build-?up|militar(?:y|ize\w*) (?:drills?|exercises?|aid|buildup)|drills?|mobili[sz]ation|deploy\w*|nuclear|nukes?|aggressi(?:on|ve)|"
    r"provocations?|coerc\w+|pressur(?:e[sd]?|ing)|protests?|unrest|riots?|crackdown|arrest(?:s|ed)?|expel(?:s|led)?|declaration of war|state of emergency|curfew|rebels?|militants?|jihadists?|cartels?|gangs?|spy|spies|espionage|smuggl\w*|"
    r"menac\w+|avert\w+|sanctions?|guerre|rebelles?|djihadistes?|troupes|accuse(?:nt)?|tensions?|"
    r"amenaz\w+|adviert\w+|advirti\w+|guerra|sanciones|sancionad\w+|aranceles?|acus\w+|rechaza\w*|narco\w*|c[aá]rtel(?:es)?|bloqueos?|protestas?|aprehensi[oó]n|tropas?|buque de guerra|crisis|tensi(?:ó|o)n(?:es)?|"
    r"ameaç\w+|tarifas?|sanç\w+|amenin\w+|război|sancțiuni|escalad\w+)" + _R +
    r"|угроз|угрож|предупре|санкци|войн|війн|обвин|звинува|эскалац|ескалац|капитуляц|погроз|заплах|блокад|"
    r"تهديد|يهدد|تهدد|تحذ[يّ]?ر|يحذر|خط أحمر|خطوط حمراء|حرب|عقوبات|تتهم|يتهم|تصعيد|توتر|تدين|يدين|إنذار|"
    r"تهدید|هشدار|جنگ|تحریم|איום|מאיים|מזהיר|מלחמה|סנקציות|קו אדום|警告|威胁|制裁|戦争|警戒|경고|위협|제재")


def _text(v):
    return ' '.join(str(v or '').split())


def _outlet(item):
    o = item.get('outlet') or item.get('source') or ''
    return _text(o.get('name') if isinstance(o, dict) else o)


def _title(item):
    return _text(item.get('title') or item.get('headline') or item.get('article_title'))


def _age(item, now):
    """Days since the story's own date, or None."""
    for k in ('published', 'published_at', 'publishedAt', 'pub', 'date'):
        v = item.get(k)
        if isinstance(v, str) and v.strip():
            try:
                d = datetime.fromisoformat(v.strip().replace('Z', '+00:00'))
            except ValueError:
                try:
                    from email.utils import parsedate_to_datetime
                    d = parsedate_to_datetime(v.strip())
                except Exception:
                    continue
            d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
            return (now - d) / timedelta(days=1)
    return None


def social(item):
    """True for a post on a social network, also one that a news search lists."""
    t, o = _title(item), _outlet(item)
    tail = t.rsplit(' - ', 1)[1] if ' - ' in t else ''
    return bool(_SOCIAL_HOST.match(_text(item.get('url') or item.get('link'))) or _SOCIAL_NAME.match(o) or _SOCIAL_NAME.match(tail)
                or t.startswith('#') or len(re.findall(r'(?:^|\s)#\w', t)) >= 2)


def fit(item, now=None):
    """2 = a news headline that can explain a level; 1 = only as a last resort; 0 = never quote it."""
    if not isinstance(item, dict):
        return 0
    title = _title(item)
    url = _text(item.get('url') or item.get('link'))
    if not title or (not url and not _outlet(item)):         # a label of the tracker, not a headline
        return 0
    head = title.rsplit(' - ', 1)[0]
    rest = re.sub(r"[\W\d_]+", '', _DATE_WORDS.sub(' ', head))
    if len(rest) + len(re.findall(r'[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]', rest)) * 2 < 8:
        return 0
    if social(item) or (_CEREMONY.search(head) and not _ACT.search(head)):
        return 0
    age = _age(item, now or datetime.now(timezone.utc))
    if _OPINION.search(url) or _OPINION.search(head) or _OPINION.search(title) or _FACT_CHECK.search(url) or _FACT_CHECK.search(title) or (age is not None and age > FRESH_DAYS):
        return 1
    return 2


def _weight(item):
    """2 = the headline names an act, 1 = a threat or a dispute, 0 = neither (or an accident)."""
    head = _title(item).rsplit(' - ', 1)[0]
    if _ACCIDENT.search(head):
        return 0
    return 2 if _ACT.search(head) else 1 if _THREAT.search(head) else 0


def _rating(item):
    """The level that the tracker gave this one story, or 0."""
    vals = [v for k, v in item.items() if (k in ('level', 'escalation_level') or str(k).endswith('_level'))
            and isinstance(v, int) and not isinstance(v, bool)]
    return max(vals) if vals else 0


def _all_threads(result, G):
    """[(level, [stories])], hottest first; threads at one level keep the tracker's order."""
    out = []
    for ck in G._THREAD_CONTAINERS:
        box = result.get(ck)
        for name, item in box.items() if isinstance(box, dict) else ():
            if not isinstance(item, dict) or G._skip_name(name, ()):
                continue
            lv = None
            for f in G._THREAD_LEVEL_FIELDS:
                lv = G._level_of(item.get(f))
                if lv is not None:
                    break
            rows = next((item[k] for k in G._HEADLINE_LISTS if isinstance(item.get(k), list) and item[k]), None)
            if rows:
                out.append((lv or 0, [r for r in rows[:12] if isinstance(r, dict)]))
    out.sort(key=lambda t: -t[0])
    return out


def _behind(result, item):
    """The stories behind a tracker's own label: a crossed red line keeps its reports under its id."""
    lines = result.get('red_lines')
    lines = (lines.get('triggered') or lines.get('lines')) if isinstance(lines, dict) else lines
    for r in lines if isinstance(lines, list) and item.get('id') else ():
        if isinstance(r, dict) and r.get('id') == item['id'] and str(r.get('status', '')).upper() == 'BREACHED':
            return [e for e in r.get('evidence') or () if isinstance(e, dict)] if isinstance(r.get('evidence'), list) else []
    return []


def pick(result, level=None, now=None):
    """The story to quote for this result, or None when no story explains the level."""
    import level_gate as G
    now = now or datetime.now(timezone.utc)
    weak = []
    for key in NAMED:
        rows = result.get(key)
        for item in rows[:5] if isinstance(rows, list) else ():
            ok = fit(item, now)
            if ok == 2:
                return item
            if ok:
                weak.append(item)
            elif isinstance(item, dict):
                hit = next((e for e in _behind(result, item) if fit(e, now) == 2), None)
                if hit:
                    return hit
    rows = []
    for lv, items in _all_threads(result, G):
        good = [i for i in items if fit(i, now) == 2]
        weak += [i for i in items if fit(i, now) == 1]
        good.sort(key=lambda i: -_rating(i))                 # stable: feed order inside one rating
        if good:
            rows.append((lv, good))
    if not rows:
        return weak[0] if weak else None
    first, hot = rows[0][1][0], rows[0][0]
    lv = hot if level is None else int(level)
    same = [i for t, g in rows if t == hot for i in g]
    lower = [i for t, g in rows if t < hot for i in g]
    if lv < 2:
        return first
    if lv >= 4:
        steps = ((same, 2), (same, 1), (lower, 2), (lower, 1))
    else:
        steps = ((same, 1), (lower, 1)) if lv == 3 else ((same, 1),)
    for pool, least in steps:
        hit = next((i for i in pool if _weight(i) >= least), None)
        if hit:
            return hit
    return first
