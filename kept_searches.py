"""
kept_searches.py  v1.0.0  (Dec 27 2026)

A commodity's score is a count of this week's stories. When Google refuses one
search (HTTP 429), that count drops, and the card said "normal" about a
commodity nobody had read. Now the stories from that search's last good reading
stand in for it, for at most KEEP_HOURS, and the card gets the date they were
read. After that the card gets no date, only the fact that the search failed.
No other search is made.
"""
from datetime import datetime, timezone

KEY = 'commodity:searches:kept:v1'
KEEP_HOURS = 24


def _age_hours(iso, now):
    try:
        return (now - datetime.fromisoformat(iso)).total_seconds() / 3600
    except (TypeError, ValueError):
        return None


def stand_in(read, load, save, now=None, tidy=lambda s: s):
    """read = {search: [stories], or None when it failed}, in search order.

    load() gives the stored readings (None when there are none) and raises when
    the store can't be read. Returns (stories, failed), where failed is
    {search: time its kept stories were read, or None when none are kept}.
    """
    now = now or datetime.now(timezone.utc)
    failed = {name: None for name, stories in read.items() if stories is None}
    store, readable = {}, True
    if failed:
        try:
            store = load() or {}
        except Exception as e:
            readable = False
            print(f"[Kept searches] store not read: {str(e)[:80]}")
    out, keep = [], {}
    for name, stories in read.items():
        if stories is not None:
            out.extend(stories)
            keep[name] = {'read_at': now.isoformat(),
                          'stories': [[a['title'], a['url'], a['publishedAt'], tidy(a['description'])[:200]] for a in stories]}
            continue
        old = store.get(name) or {}
        age = _age_hours(old.get('read_at'), now)
        if age is None or not 0 <= age <= KEEP_HOURS:
            print(f"[Kept searches] {name}: failed, no reading from the last {KEEP_HOURS} hours to use")
            continue
        failed[name], keep[name] = old['read_at'], old
        out.extend({'title': t, 'url': u, 'publishedAt': p, 'description': d, 'content': d,
                    'source': {'name': name}, 'feed_type': 'commodity_rss'} for t, u, p, d in old['stories'])
        print(f"[Kept searches] {name}: failed, using {len(old['stories'])} stories read {age:.1f} hours ago")
    if readable:      # an unread store must not be written over: it may hold the failed searches
        try:
            save(keep)
        except Exception as e:
            print(f"[Kept searches] not saved: {str(e)[:80]}")
    return out, failed


def notes(failed, feeds, names):
    """{commodity: {'searches', 'stories_from'}} for each commodity a failed search asks for.

    names(text) gives the commodities a text names. stories_from is the oldest
    reading in use, or None when one of the searches has no kept stories.
    """
    from urllib.parse import parse_qs, urlparse
    out = {}
    for name, read_at in failed.items():
        for cid in names(parse_qs(urlparse(feeds[name]).query).get('q', [''])[0]):
            n = out.setdefault(cid, {'searches': [], 'stories_from': read_at})
            n['searches'].append(name)
            n['stories_from'] = min(n['stories_from'], read_at) if n['stories_from'] and read_at else None
    return out
