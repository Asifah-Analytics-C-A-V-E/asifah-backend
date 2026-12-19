"""
Asifah Analytics -- TELEGRAM PUBLIC READER (no login)
v1.0.0 -- December 19 2026  |  portable, drop into any backend (same file everywhere)

WHY THIS EXISTS
═══════════════════════════════════════════════════════════════════════
The Telethon lane needs a logged-in session, a resolve budget and a
FloodWait-free account. When any of those fails, every theatre goes quiet
at once -- in September an 11-hour FloodWait silenced all of them, and in
December Asia's lane sat in FloodWait again.

Public Telegram channels also publish a web preview at t.me/s/<handle>:
the latest ~20 posts as plain HTML, readable with no account. This module
reads that page and returns messages in the SAME shape telegram_signals
emits, so callers cannot tell the difference except by the 'via' field.

It is a BACKUP, not a second lane: telegram_signals calls it only for
channels the Telethon sweep could not fetch (FloodWait, budget, session
down, a cached peer rejected). Channels that resolved as dead handles are
not retried here.

LIMITS, STATED
═══════════════════════════════════════════════════════════════════════
- ~20 most recent posts per channel. A very busy channel can post more
  than that in a day; the reader says so ('truncated': True) rather than
  pretending the window is complete.
- Only channels whose owners left the preview on. A channel with the
  preview off returns nothing and is remembered as such for a day.
- No views/forwards history beyond what the page shows (views are shown,
  forwards are not; forwards is reported as 0).
- Politeness: one request per channel per TELEGRAM_PUBLIC_TTL (default 10
  minutes, in-process cache shared by every theatre), PUBLIC_SPACING_SEC
  between requests, PUBLIC_MAX_CHANNELS per call.

Telegram does not offer an API for this page; it is the same page any
browser sees. Reading it at this volume is ordinary browsing, but it is a
web page, not a contract: if Telegram changes its markup, this returns
zero items and logs 'markup changed?' -- it never invents content.

USAGE
═══════════════════════════════════════════════════════════════════════
    from telegram_public import fetch_public_channels
    msgs = fetch_public_channels(['QudsN', 'PressTV'], hours_back=24,
                                 meta_fn=get_channel_meta)

    python3 telegram_public.py     # offline self-test

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
import time
import threading
from datetime import datetime, timezone, timedelta

try:
    import requests
except ImportError:
    requests = None

try:
    from bs4 import BeautifulSoup
    BS4_OK = True
except ImportError:
    BS4_OK = False

__version__ = '1.0.0'


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


ENABLED = os.environ.get('TELEGRAM_PUBLIC_ENABLED', '1') != '0'
CACHE_TTL = _env_int('TELEGRAM_PUBLIC_TTL', 600)
MAX_CHANNELS = _env_int('PUBLIC_MAX_CHANNELS', 60)
SPACING = float(os.environ.get('PUBLIC_SPACING_SEC', '0.5'))
TIMEOUT = 10
NO_PREVIEW_TTL = 24 * 3600
PREVIEW_URL = 'https://t.me/s/%s'
USER_AGENT = ('Mozilla/5.0 (compatible; AsifahAnalytics/1.0; '
              '+https://asifahanalytics.com)')
_HANDLE_RE = re.compile(r'^[A-Za-z0-9_]{4,64}$')

_lock = threading.Lock()
_cache = {}          # handle.lower() -> (fetched_at, posts list, info dict)
_no_preview = {}     # handle.lower() -> until timestamp
_stats = {'calls': 0, 'requested': 0, 'fetched': 0, 'cache_hits': 0,
          'no_preview': 0, 'errors': 0, 'messages': 0, 'last_call': None}


def _bump(**kw):
    with _lock:
        for k, v in kw.items():
            _stats[k] = _stats.get(k, 0) + v


def _views(text):
    """'12.3K' -> 12300, '1.2M' -> 1200000, '845' -> 845."""
    t = str(text or '').strip().upper().replace(',', '')
    if not t:
        return 0
    mult = 1
    if t.endswith('K'):
        mult, t = 1000, t[:-1]
    elif t.endswith('M'):
        mult, t = 1000000, t[:-1]
    try:
        return int(float(t) * mult)
    except ValueError:
        return 0


def parse_preview(html, handle):
    """Posts on a t.me/s/<handle> page, newest last, as plain dicts.

    Returns (posts, info). info['markup_ok'] is False when the page loaded
    but carried no recognisable message blocks (preview off, or markup
    changed) -- the caller reports that rather than treating it as calm.
    """
    info = {'markup_ok': False, 'title': handle}
    if not BS4_OK or not html:
        return [], info
    soup = BeautifulSoup(html, 'html.parser')
    tnode = soup.select_one('.tgme_channel_info_header_title')
    if tnode:
        info['title'] = tnode.get_text(' ', strip=True)[:120]
    posts = []
    for node in soup.select('div.tgme_widget_message[data-post]'):
        info['markup_ok'] = True
        data_post = node.get('data-post') or ''
        try:
            msg_id = int(data_post.rsplit('/', 1)[1])
        except (IndexError, ValueError):
            continue
        tnode = node.select_one('.tgme_widget_message_text')
        if tnode is None:
            continue                       # photo/video with no caption
        for br in tnode.find_all('br'):
            br.replace_with('\n')
        text = tnode.get_text('', strip=False).strip()
        if not text:
            continue
        tm = node.select_one('time[datetime]')
        try:
            dt = datetime.fromisoformat(tm['datetime'].replace('Z', '+00:00'))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            dt = dt.astimezone(timezone.utc)
        except Exception:
            continue                       # undated posts are not usable
        vnode = node.select_one('.tgme_widget_message_views')
        fwd = node.select_one('.tgme_widget_message_forwarded_from_name')
        posts.append({'id': msg_id, 'text': text, 'date': dt,
                      'views': _views(vnode.get_text() if vnode else ''),
                      'forwarded_from': fwd.get_text(' ', strip=True)[:80] if fwd else None})
    posts.sort(key=lambda p: p['id'])
    return posts, info


def _fetch_one(handle):
    """(posts, info) for one handle, cache first."""
    key = handle.lower()
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < CACHE_TTL:
            _stats['cache_hits'] += 1
            return hit[1], hit[2]
        if _no_preview.get(key, 0) > now:
            return [], {'markup_ok': False, 'skipped': 'no preview (remembered)'}
    if requests is None:
        return [], {'markup_ok': False, 'error': 'no requests'}
    try:
        r = requests.get(PREVIEW_URL % handle, timeout=TIMEOUT,
                         headers={'User-Agent': USER_AGENT,
                                  'Accept-Language': 'en'})
        if r.status_code != 200:
            _bump(errors=1)
            return [], {'markup_ok': False, 'error': 'HTTP %s' % r.status_code}
        posts, info = parse_preview(r.text, handle)
    except Exception as e:
        _bump(errors=1)
        return [], {'markup_ok': False, 'error': type(e).__name__}
    _bump(fetched=1)
    with _lock:
        if info['markup_ok']:
            _cache[key] = (now, posts, info)
        else:
            # A redirect to the channel's info page (preview off) or a
            # markup change. Remember for a day so we do not keep asking.
            _no_preview[key] = now + NO_PREVIEW_TTL
            _stats['no_preview'] += 1
    return posts, info


def fetch_public_channels(handles, hours_back=24, meta_fn=None, clean_fn=None,
                          label=''):
    """Messages from public previews, in telegram_signals' record shape."""
    if not ENABLED or not BS4_OK or not handles:
        return []
    _bump(calls=1)
    t0 = time.time()
    since = datetime.now(timezone.utc) - timedelta(hours=hours_back)
    seen, todo = set(), []
    for h in handles:
        h = str(h or '').strip().lstrip('@')
        if not _HANDLE_RE.match(h) or h.lower() in seen:
            continue
        seen.add(h.lower())
        todo.append(h)
    todo = todo[:MAX_CHANNELS]
    _bump(requested=len(todo))

    out, per_channel, quiet, failed = [], {}, [], []
    for i, handle in enumerate(todo):
        with _lock:
            cached = handle.lower() in _cache and \
                time.time() - _cache[handle.lower()][0] < CACHE_TTL
        if i and not cached and SPACING:
            time.sleep(SPACING)
        posts, info = _fetch_one(handle)
        if not info.get('markup_ok'):
            failed.append(handle)
            continue
        meta = meta_fn(handle) if meta_fn else {'tier': 'unverified', 'lang': ['en']}
        n = 0
        for p in posts:
            if p['date'] <= since:
                continue
            text = clean_fn(p['text']) if clean_fn else p['text']
            rec = {
                'title': text[:500],
                'body': text,
                'url': 'https://t.me/%s/%d' % (handle, p['id']),
                'published': p['date'].isoformat(),
                'query': 'telegram_%s' % handle,
                'source': 'Telegram @%s' % handle,
                'views': p['views'],
                'forwards': 0,
                'channel': handle,
                'source_tier': meta.get('tier', 'unverified'),
                'source_lang': meta.get('lang', ['en']),
                'via': 'web_preview',
            }
            if clean_fn and text != p['text']:
                rec['title_raw'] = p['text'][:500]
            if p.get('forwarded_from'):
                rec['forwarded_from'] = p['forwarded_from']
            out.append(rec)
            n += 1
        # Oldest post on the page is still inside the window: the page's
        # ~20 posts did not reach back far enough. Say so.
        if posts and posts[0]['date'] > since:
            per_channel[handle] = {'messages': n, 'truncated': True}
        else:
            per_channel[handle] = {'messages': n}
        if not n:
            quiet.append(handle)

    _bump(messages=len(out))
    with _lock:
        _stats['last_call'] = {'label': label, 'channels': len(todo), 'messages': len(out),
                               'no_preview_or_error': failed, 'quiet': len(quiet),
                               'truncated': sorted(h for h, v in per_channel.items()
                                                   if v.get('truncated')),
                               'seconds': round(time.time() - t0, 1),
                               'at': datetime.now(timezone.utc).isoformat()}
    print('[Telegram public] %s: %d messages from %d of %d channels via web preview '
          '(%d no preview/error%s), %.1fs'
          % (label or '-', len(out), len(todo) - len(failed), len(todo), len(failed),
             ' -- markup changed?' if todo and len(failed) == len(todo) and len(todo) > 3 else '',
             time.time() - t0))
    return out


def public_reader_status():
    with _lock:
        s = dict(_stats)
        s['cached_channels'] = len(_cache)
        s['no_preview_channels'] = sorted(k for k, v in _no_preview.items() if v > time.time())
    s.update({'version': __version__, 'enabled': ENABLED, 'bs4': BS4_OK})
    return s


# ─────────────────────────────────────────────────────────────────────
# Self-test (offline)
# ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    fails = 0

    def check(name, cond):
        global fails
        print(('PASS ' if cond else 'FAIL ') + name)
        if not cond:
            fails += 1

    now = datetime.now(timezone.utc)
    t1 = (now - timedelta(hours=2)).isoformat()
    t2 = (now - timedelta(hours=1)).isoformat()
    t_old = (now - timedelta(days=3)).isoformat()
    page = f"""
    <div class="tgme_channel_info_header_title"><span dir="auto">Test Channel</span></div>
    <div class="tgme_widget_message_wrap js-widget_message_wrap">
     <div class="tgme_widget_message js-widget_message" data-post="TestChan/100">
      <div class="tgme_widget_message_text js-message_text" dir="auto">Old post</div>
      <span class="tgme_widget_message_views">3.1K</span>
      <a class="tgme_widget_message_date" href="https://t.me/TestChan/100"><time datetime="{t_old}" class="time">x</time></a>
     </div></div>
    <div class="tgme_widget_message_wrap js-widget_message_wrap">
     <div class="tgme_widget_message js-widget_message" data-post="TestChan/101">
      <div class="tgme_widget_message_forwarded_from">Forwarded from <a class="tgme_widget_message_forwarded_from_name">Other</a></div>
      <div class="tgme_widget_message_text js-message_text" dir="auto">بيان: <b>تحذير</b><br/>second line</div>
      <span class="tgme_widget_message_views">12.3K</span>
      <a class="tgme_widget_message_date"><time datetime="{t1}" class="time">x</time></a>
     </div></div>
    <div class="tgme_widget_message_wrap js-widget_message_wrap">
     <div class="tgme_widget_message js-widget_message" data-post="TestChan/102">
      <div class="tgme_widget_message_photo_wrap"></div>
      <a class="tgme_widget_message_date"><time datetime="{t2}" class="time">x</time></a>
     </div></div>
    <div class="tgme_widget_message_wrap js-widget_message_wrap">
     <div class="tgme_widget_message js-widget_message" data-post="TestChan/103">
      <div class="tgme_widget_message_text js-message_text" dir="auto">Newest &amp; latest</div>
      <span class="tgme_widget_message_views">845</span>
      <a class="tgme_widget_message_date"><time datetime="{t2}" class="time">x</time></a>
     </div></div>"""
    posts, info = parse_preview(page, 'TestChan')
    check('1 markup recognised', info['markup_ok'] and info['title'] == 'Test Channel')
    check('2 captionless photo skipped', [p['id'] for p in posts] == [100, 101, 103])
    check('3 line breaks kept, tags dropped', posts[1]['text'] == 'بيان: تحذير\nsecond line')
    check('4 views parsed', posts[0]['views'] == 3100 and posts[1]['views'] == 12300
          and posts[2]['views'] == 845)
    check('5 entities decoded', posts[2]['text'] == 'Newest & latest')
    check('6 forwarded-from kept', posts[1]['forwarded_from'] == 'Other')
    _, info2 = parse_preview('<html><div class="tgme_page_title">Channel</div></html>', 'X')
    check('7 preview off -> markup_ok False', info2['markup_ok'] is False)

    class FakeResp:
        status_code = 200
        text = page

    class FakeRequests:
        calls = 0

        @staticmethod
        def get(url, **kw):
            FakeRequests.calls += 1
            return FakeResp()
    requests = FakeRequests
    SPACING = 0
    msgs = fetch_public_channels(['TestChan', '@TestChan', 'bad handle!'], hours_back=24,
                                 meta_fn=lambda h: {'tier': 'aligned', 'lang': ['ar']},
                                 label='selftest')
    check('8 window applied (old post dropped)', len(msgs) == 2)
    check('9 record shape matches telegram_signals',
          set(['title', 'body', 'url', 'published', 'query', 'source', 'views', 'forwards',
               'channel', 'source_tier', 'source_lang']) <= set(msgs[0]))
    check('10 via + url', msgs[0]['via'] == 'web_preview' and msgs[0]['url'] == 'https://t.me/TestChan/101')
    check('11 meta applied', msgs[0]['source_tier'] == 'aligned')
    check('12 dedupe + bad handle dropped', FakeRequests.calls == 1)
    fetch_public_channels(['TestChan'], hours_back=24)
    check('13 cache reused', FakeRequests.calls == 1)
    st = public_reader_status()
    check('14 status reports', st['cache_hits'] >= 1 and st['messages'] == 4)
    msgs48 = fetch_public_channels(['TestChan'], hours_back=1)
    check('15 truncation not flagged when page reaches back', 'TestChan' not in
          public_reader_status()['last_call']['truncated'])
    print('\n%s (%d failed)' % ('ALL PASS' if not fails else 'FAILURES', fails))
    raise SystemExit(1 if fails else 0)
