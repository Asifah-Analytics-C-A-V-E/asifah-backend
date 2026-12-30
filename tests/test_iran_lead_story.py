"""The headline that Iran's level line quotes (lead_stories), and proof that no level changes.
Run: python tests/test_iran_lead_story.py"""
import copy
import os
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
for k in ('UPSTASH_REDIS_URL', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_TOKEN', 'UPSTASH_REDIS_REST_TOKEN'):
    os.environ.pop(k, None)
import level_gate  # noqa: E402
import rhetoric_tracker_iran as T  # noqa: E402

NOW = datetime.now(timezone.utc)
fails = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  -> %s' % (got,)))
    if not ok:
        fails.append(name)


def art(title, days=0.1, url='https://en.mehrnews.com/news/250396/x', source='RSS', desc=''):
    return {'title': title, 'url': url, 'source': source, 'description': desc,
            'published': (NOW - timedelta(days=days)).isoformat()}


GOOGLE = 'https://news.google.com/rss/articles/CBMi?oc=5'
PRESS = art('Press conf. of 7th martyrdom anniversary of Qassem Soleimani', 0.01, desc='IRGC Quds Force commander')
TANKERS = art('Two violating oil tankers blast in Hormuz after hitting mines', 0.05, desc='The IRGC Navy said')
WARNS = art('IRGC warns any attack will meet a response without limits - Kurdistan24', 2, GOOGLE, 'Khamenei+statement+when:7d')
ACT = {'state': 'strikes', 'newest': {'by': 'iran', 'outlet': 'Al Jazeera', 'when': (NOW - timedelta(days=5)).isoformat(),
       'title': 'Kuwait condemns Iran attacks after IRGC says it hit US Patriot missile site',
       'url': 'https://www.aljazeera.com/news/x'}}


def leads(arts):
    actors, summary = T.classify_articles(copy.deepcopy(arts), 0)
    return actors, summary, summary['_leads']


def first(arts, state=None):
    got = T.lead_stories(leads(arts)[2], state, now=NOW)
    return got[0]['title'] if got else None


# 1. Dec 27: the press conference came first in the feed
check('the attack leads, not the press conference', first([PRESS, TANKERS, WARNS], ACT) == ACT['newest']['title'], first([PRESS, TANKERS, WARNS], ACT))
check('with no attack, the warning leads', (first([PRESS, TANKERS, WARNS]) or '').startswith('IRGC warns any'), first([PRESS, TANKERS, WARNS]))
check('a ceremony alone gives no headline', first([PRESS]) is None, first([PRESS]))
check('an attack older than a week does not lead',
      (first([WARNS], {'state': 'strikes', 'newest': dict(ACT['newest'], when=(NOW - timedelta(days=8)).isoformat())}) or '').startswith('IRGC warns'))
check('no attack is quoted while a ceasefire holds', (first([WARNS], dict(ACT, state='ceasefire')) or '').startswith('IRGC warns'))

# 2. old stories, social posts
old = art('IRGC fires ballistic missiles at US base - DD News', 1, GOOGLE)
own = art('IRGC fires ballistic missiles at US base', 0.2, 'https://www.reuters.com/world/' + NOW.strftime('%Y/%m/%d') + '/iran-strikes')
check('a big story with only a Google date does not beat the attack', first([old], ACT) == ACT['newest']['title'], first([old], ACT))
check("a big story with the outlet's own date does", first([old, own], ACT) == own['title'], first([old, own], ACT))
post = art('IRGC warns: we will strike every base', 0.01, 'https://t.me/x/1', 'Telegram @x')
check('a post never leads while an outlet has a story', first([post, TANKERS]) == TANKERS['title'], first([post, TANKERS]))
check('an old story never leads', first([art('IRGC warns of a response', 9)]) is None)
inhead, indesc = art('IRGC warns Israel over new strikes', 3), art('Enemy pressure caused better management', 0.1, desc='the irgc warns of a reply')
check('the headline must show why', first([indesc, inhead]) == inhead['title'], first([indesc, inhead]))
check('bad rows do no harm', T.lead_stories([(3, True, {}), (3, True, {'title': None, 'published': 5})], {'newest': 7, 'state': 'war'}, now=NOW) == [])

# 3. the sentence on the page, and the level under it
def result(arts, state, with_lead):
    actors, summary, rows = leads(arts)
    r = {'theatre_escalation_level': 4, 'actors': actors}
    if with_lead:
        r['top_headlines'] = T.lead_stories(rows, state, now=NOW)
    return level_gate.apply(r, 'iran', ladder=T.ESCALATION_LEVELS)


arts = [PRESS, TANKERS, WARNS, art('Khamenei calls enemy threats empty', 1), post, old]
before, after = result(arts, ACT, False), result(arts, ACT, True)
# lead_story.py (v1.0.0) keeps a ceremony out of the line on every page, also with no pick from this tracker
check('no pick from the tracker: still no press conference', 'martyrdom anniversary' not in before['level_explainer']['sentence'], before['level_explainer']['sentence'])
check('after: the attack, with its outlet',
      'the strongest reporting is "%s" (Al Jazeera).' % ACT['newest']['title'] in after['level_explainer']['sentence'], after['level_explainer']['sentence'])
for k in ('level', 'raw_level', 'threads_at_l2_plus', 'corroborated', 'basis'):
    check('the rule reads the same %s' % k, before['level_gate'][k] == after['level_gate'][k], (before['level_gate'][k], after['level_gate'][k]))
check('actors are the same', before['actors'] == after['actors'])

print('\n%d failed' % len(fails))
sys.exit(1 if fails else 0)
