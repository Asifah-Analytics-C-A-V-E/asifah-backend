"""
own_news.py -- Asifah Analytics -- Middle East backend
v1.0.0 -- 1 January 2027
v1.1.0 -- 1 January 2027 (the Israel scan reads its own list of outlets, for israel_iran_war.py)

NEWS WITH THE OUTLET'S OWN LINK AND DATE, FOR THE US-IRAN STATE.

Google News can put a new date on an old story, so us_iran_state.py starts "large operations"
(Iran at L5, the US at L4) only on two outlets' OWN links. But most stories of the Iran tracker come
through Google. On Jan 1 2027 the US and Israel struck Iran, and many outlets reported it. The tracker
held too few own links to say so.

This file reads a few free public feeds in each Iran scan. It gives the stories about Iran to
us_iran_state.py only. They change no score and no other reading. No search, no key, no cost.

It never raises. A dead feed costs its timeout and nothing else, and feed_health.py names it
("direct: <outlet>" in /health/full). To switch it off: set DIRECT_FEEDS=0 on the server.
"""

import os
import re
import time
from datetime import datetime, timedelta, timezone

__version__ = '1.1.0'

OUTLETS = [
    {'name': 'Axios',               'url': 'https://api.axios.com/feed/',                  'lang': 'en'},
    {'name': 'Middle East Eye',     'url': 'https://www.middleeasteye.net/rss',            'lang': 'en'},
    {'name': 'Iran International',  'url': 'https://www.iranintl.com/en/feed',             'lang': 'en'},
    {'name': 'Al Jazeera',          'url': 'https://www.aljazeera.com/xml/rss/all.xml',    'lang': 'en'},
    {'name': 'France 24',           'url': 'https://www.france24.com/en/rss',              'lang': 'en'},
    {'name': 'The Jerusalem Post',  'url': 'https://www.jpost.com/rss/rssfeedsfrontpage.aspx', 'lang': 'en'},
    {'name': 'The Hill',            'url': 'https://thehill.com/news/feed/',               'lang': 'en'},
]
# For Israel's scan: the outlets that the Iran scan did not reach in time on Jan 1 2027 come early here.
ISRAEL_OUTLETS = [OUTLETS[i] for i in (3, 1, 5, 0, 4, 2, 6)]
ABOUT = re.compile(r"\biran|\btehran\b|\birgc\b|\brevolutionary guards?\b|\bkhamenei\b|\bmashhad\b|\bisfahan\b|\bhormuz\b", re.I)
DAYS = 3
TOTAL_SECONDS = 40                # no new feed is opened after this


def stories(download=None, now=None, outlets=None, seconds=TOTAL_SECONDS):
    """[article] in the shape of the trackers, each with the outlet's own link and date."""
    if os.environ.get('DIRECT_FEEDS') == '0':
        return []
    out, started = [], time.time()
    now = now or datetime.now(timezone.utc)
    try:
        import direct_feeds as df
    except Exception as e:
        print('[Own News] skipped: %s' % str(e)[:80])
        return out
    for feed in outlets or OUTLETS:
        if time.time() - started > seconds:
            print('[Own News] out of time before %s' % feed['name'])
            break
        try:
            rows = [s for s in df._read(feed, download, now) if s['when'] >= now - timedelta(days=DAYS) and ABOUT.search(s['title'])]
            out += [df._article(s, feed, feed['name'], False) for s in rows]
        except Exception as e:
            print('[Own News] %s skipped: %s' % (feed['name'], str(e)[:80]))
    print('[Own News] %d stories about Iran with the outlet\'s own link' % len(out))
    return out
