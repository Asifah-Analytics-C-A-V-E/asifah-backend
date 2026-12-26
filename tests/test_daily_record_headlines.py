"""Which reports the daily country record may quote. Run: python3 tests/test_daily_record_headlines.py"""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import gpi_countries as G      # noqa: E402

NOW = datetime(2026, 12, 25, 23, 36, tzinfo=timezone.utc)
GN = 'https://news.google.com/rss/articles/CBMabc?oc=5'
bad = 0


def check(kept, country, title, link, source, note=''):
    global bad
    row = {'title': title, 'url': link, 'source': source, 'published': '2026-12-25T12:00:00+00:00'}
    got = G.pick_headline(country, {'articles': [row]}, 0, NOW) is not None
    ok = got == kept
    bad += not ok
    print('%s %s %s %s' % ('PASS' if ok else 'FAIL', 'kept   ' if kept else 'dropped', source or link, note))


C = 'China opens a new port'
# News outlets whose names or addresses only look like a social site
check(True, 'china', C, 'https://www.vox.com/world/china-port', 'Vox')
check(True, 'china', C, 'https://www.vox.com/world/china-port', 'vox.com')
check(True, 'china', C, 'https://www.fedex.com/newsroom/china', 'fedex.com')
check(True, 'china', C, 'https://www.budget.media/china', 'budget.media', '(has t.me inside)')
check(True, 'china', C, 'https://example.org/china-bans-facebook-and-x.com', 'Reuters', '(names in the path)')
check(True, 'china', C, 'https://example.org/a?via=t.me', 'Reuters')
check(True, 'china', C, 'https://x.com.example.org/a', 'Example')
check(True, 'canada', 'Canada opens a new port', 'https://www.saltwire.com/a', 'The Telegram')
check(True, 'india', 'India blocks a news site', 'https://example.org/india-blocks-wikipedia', 'Reuters')
# Social posts
for link in ('https://x.com/a/status/1', 'https://mobile.x.com/a', 'https://www.x.com/a', 'https://twitter.com/a', 'https://t.me/s/chan/1',
             'https://old.reddit.com/r/a', 'https://bsky.app/profile/a', 'https://m.facebook.com/a', 'https://youtu.be/a',
             'HTTPS://X.COM/a', 'https://lemmy.world/post/1'):
    check(False, 'china', C, link, '', link)
for source in ('Facebook', 'x.com', 'X', 'X @someone', 'Telegram', 'Telegram @chan', 'Telegram: chan', 'Reddit r/china', 'reddit-worldnews', 'reddit/r/news', 'r/news', 'Lemmy c/world', 'Bluesky @a.bsky.social', 'Bluesky',
               'bsky.app', 'YouTube', 't.me/chan'):
    check(False, 'china', C, GN, source)
check(False, 'china', C, GN, {'name': 'Facebook'})
check(True, 'china', C, GN, {'name': 'Vox'})
# Reference pages, lists and namesakes
check(False, 'rwanda', 'Why were identities more fluid in precolonial Rwanda?', GN, 'Britannica')
check(False, 'rwanda', 'Rwanda', 'https://www.britannica.com/place/Rwanda', '')
check(False, 'dprk', 'North Korea arms/missiles/Russia', 'https://politicaldog101.com/tag/north-korea-arms/', 'politicaldog101.com')
check(False, 'algeria', 'Woman, boy injured in Algiers shooting', 'https://www.nola.com/news/a.html', 'nola.com')
check(True, 'algeria', 'Algiers hosts Sahel ministers', 'https://www.aps.dz/a', 'aps.dz')

print('ALL PASS' if not bad else '%d FAILED' % bad)
sys.exit(1 if bad else 0)
