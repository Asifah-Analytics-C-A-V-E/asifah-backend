"""Jordan's two news searches (Dec 28 2026). No network: both feeds are stand-ins.
python3 tests/test_jordan_own_press.py"""
import ast, os, sys, time, types
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from headline_sources import has_no_headline

DAY = (datetime.now(timezone.utc) - timedelta(days=1)).strftime('%a, %d %b %Y %H:%M:%S GMT')


def item(title, n, outlet):
    return ('<item><title>%s</title><link>https://news.google.com/a/%d</link><pubDate>%s</pubDate>'
            '<source url="https://x.example">%s</source></item>' % (title, n, DAY, outlet))


GENERAL = [item('Untitled - Jordan Times', i, 'Jordan Times') for i in range(100, 130)] + [
    item('Jordanian forces foil drug smuggling on Syrian border - Reuters', 10, 'Reuters'),
    item('Amman hosts talks on Syria - Arab News', 11, 'Arab News')]
ROYA = [item('Jordan Armed Forces intercept drone - Roya News', 20, 'Roya News')]
asked = []


def get(url, **kw):
    asked.append(url)
    rows = ROYA if 'royanews' in url else GENERAL
    return types.SimpleNamespace(status_code=200,
                                 content=('<rss><channel>%s</channel></rss>' % ''.join(rows)).encode())


ns = {'time': time, 'ET': ET, 'datetime': datetime, 'timezone': timezone, 'has_no_headline': has_no_headline,
      'requests': types.SimpleNamespace(get=get), 'ASIFAH_USER_AGENT': 'test', '_rss_record': lambda *a, **k: None}
for node in ast.parse(open(os.path.join(ROOT, 'app.py'), encoding='utf-8').read()).body:
    if getattr(node, 'name', '') == 'fetch_jordan_news_rss':
        exec(compile(ast.Module([node], []), 'app.py', 'exec'), ns)
got = ns['fetch_jordan_news_rss']()
assert len(asked) == 2, asked                       # no extra request
assert all('when:7d' in u for u in asked), asked
assert [a['title'] for a in got] == [
    'Jordanian forces foil drug smuggling on Syrian border - Reuters', 'Amman hosts talks on Syria - Arab News',
    'Jordan Armed Forces intercept drone - Roya News'], got
assert [a['source']['name'] for a in got] == ['Reuters', 'Arab News', 'Roya News'], got
print('ok')
