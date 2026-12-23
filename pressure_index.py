"""
pressure_index.py -- Asifah Analytics -- SHARED MODULE (byte-identical on all 5 backends)
v1.0.0 -- 23 December 2026

ONE WAY TO MEASURE THE PRESSURE INDEX, IN EVERY REGION.

Before this file each backend did its own arithmetic:
  Middle East  only articles naming the country; points bend toward 95
               (since Dec 23) -- but the military bonus was added after, to 99
  Europe       straight sum with a hard stop at 95, boosts added on top
  Asia         article points x 1.5, no base, no relevance check, stop at 99
  WHA, Africa  a base number plus 1.5 or 2 points per worrying article, 99/100

So the same week of news gave different numbers depending on the region.
The shared method, the Middle East's Dec 23 method, is:

  1. COUNT ONLY WHAT IS ABOUT THE COUNTRY. An English-language article counts
     only if its title or summary names the country (or a term the region
     lists for it). Non-English results keep their search match, because
     their names for the country differ. Accents are ignored when matching.
  2. COUNT EACH STORY ONCE (same link, or same headline).
  3. BEND TOWARD 95, NEVER PIN THERE. Below 60 a point is a point; above 60
     each extra point adds less (70 -> 68, 80 -> 74, 100 -> 82, 140 -> 90).
  4. BOOSTS GO INSIDE THE CURVE. Rhetoric levels, military posture and other
     boosts are added to the raw points BEFORE the bend, so nothing lands on
     top of a pinned score and nothing reaches 99.
  5. A travel-advisory floor still wins when it is higher (cap 95).

What each region scores per article (its keyword lists, source weights,
decay) stays its own: that is the regional knowledge. The counting rules and
the scale are shared.

Pure functions, standard library only.

PUBLIC API
  TOP, KNEE, SCALE, MINIMUM
  soft_ceiling(points)                         -> float
  finalize(raw_points, boosts=None, floor=0)   -> int  (10..95)
  terms_regex(terms)                           -> compiled regex (accent-blind)
  relevant_articles(articles, rx, non_english=NON_ENGLISH_LANGS)
                                               -> (kept, off_topic, repeats)
"""

import math
import re
import unicodedata

__version__ = '1.0.0'

TOP = 95.0
KNEE = 60.0
SCALE = 40.0
MINIMUM = 10.0

NON_ENGLISH_LANGS = ('ar', 'he', 'fa', 'fr', 'tr', 'ru', 'ur', 'es', 'de', 'pt', 'uk', 'pl',
                     'ro', 'zh', 'ja', 'ko', 'vi', 'hi', 'bn', 'id', 'ms', 'tl', 'sw', 'am',
                     'so', 'ha', 'el', 'hu', 'hy', 'az', 'ka', 'kk', 'be', 'it', 'nl', 'sv',
                     'fi', 'da', 'no', 'lt', 'lv', 'et', 'bg', 'sr', 'hr', 'cs', 'sk')

_LANG_NAMES = {'english': 'en', 'spanish': 'es', 'arabic': 'ar', 'french': 'fr',
               'portuguese': 'pt', 'russian': 'ru', 'hebrew': 'he', 'persian': 'fa',
               'farsi': 'fa', 'turkish': 'tr', 'chinese': 'zh', 'german': 'de',
               'ukrainian': 'uk', 'polish': 'pl', 'romanian': 'ro', 'japanese': 'ja',
               'korean': 'ko', 'vietnamese': 'vi', 'hindi': 'hi', 'urdu': 'ur'}


def soft_ceiling(points, knee=KNEE, top=TOP, scale=SCALE):
    """Below the knee a point is a point. Above it each extra point adds less,
    so the index approaches 95 without pinning there."""
    points = float(points or 0)
    if points <= knee:
        return points
    return knee + (top - knee) * (1 - math.exp(-(points - knee) / scale))


def finalize(raw_points, boosts=None, floor=0, minimum=MINIMUM):
    """Raw points plus every boost, bent once, floored, capped at 95."""
    try:
        extra = sum(float(v or 0) for v in (boosts or {}).values()) if isinstance(boosts, dict) \
            else sum(float(v or 0) for v in (boosts or []))
    except Exception:
        extra = 0.0
    score = soft_ceiling(max(float(minimum), float(raw_points or 0) + extra))
    score = max(score, float(floor or 0))
    return int(min(score, TOP))


def _fold(text):
    """Lower-case and strip accents, so 'Perú' matches 'peru'."""
    text = unicodedata.normalize('NFKD', str(text or ''))
    return ''.join(c for c in text if not unicodedata.combining(c)).lower()


def terms_regex(terms):
    """One accent-blind regex for the words that mark an article as about a place."""
    clean = sorted({_fold(t).strip() for t in (terms or []) if str(t or '').strip()},
                   key=len, reverse=True)
    if not clean:
        return None
    return re.compile(r'(?<![a-z])(?:' + '|'.join(re.escape(t) for t in clean) + r')(?![a-z])')


def _lang(article):
    raw = str(article.get('language') or article.get('lang') or '').strip().lower()
    return _LANG_NAMES.get(raw, raw[:2])


def _text(article):
    parts = [article.get('title'), article.get('description'), article.get('summary')]
    if not any(parts):
        parts.append(article.get('content') or article.get('text'))
    return ' '.join(str(p or '') for p in parts)


_STOPWORD_RX = re.compile(
    r'\b(el|los|las|del|una|por|para|con|que|est[aá]|seg[uú]n|gobierno|'
    r'le|les|des|une|dans|pour|avec|selon|qui|sur|au|aux|'
    r'os|as|do|da|dos|das|em|uma|não|segundo|governo)\b', re.IGNORECASE)


def looks_non_english(text):
    """True when an undated-language text reads as Spanish, French or Portuguese
    (three or more of their common short words). Used only when an article
    carries no language field."""
    return len(_STOPWORD_RX.findall(str(text or ''))) >= 3


def relevant_articles(articles, rx, non_english=NON_ENGLISH_LANGS, keep=None):
    """Keep articles about the place, each once. Returns (kept, off_topic, repeats).

    rx is a regex from terms_regex(); with no regex nothing is dropped as
    off-topic (repeats are still dropped). keep(article) -> True marks an
    article as about the place by origin (for example the country's own
    local press feed), so it skips the name check."""
    kept, seen, off_topic, repeats = [], set(), 0, 0
    for a in articles or []:
        if not isinstance(a, dict):
            continue
        title = ' '.join(str(a.get('title') or '').split())
        key = str(a.get('url') or a.get('link') or '').strip() or title.lower()[:120]
        if key and key in seen:
            repeats += 1
            continue
        lang = _lang(a)
        by_origin = False
        if keep is not None:
            try:
                by_origin = bool(keep(a))
            except Exception:
                by_origin = False
        if (rx is not None and not by_origin and lang not in non_english
                and not (not lang and looks_non_english(_text(a)))):
            if not rx.search(_fold(_text(a))):
                off_topic += 1
                continue
        if key:
            seen.add(key)
        kept.append(a)
    return kept, off_topic, repeats
