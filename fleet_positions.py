"""
fleet_positions.py
Asifah Analytics -- where the US Navy's aircraft carriers and big-deck amphibious ships are
v1.0.0 -- January 1, 2027

WHAT IT DOES
The US Naval Institute publishes a fleet tracker once a week, usually on a Monday. It is
free, and its full text is in the institute's public news feed, which the military scan
already reads. This module takes that text and keeps one thing from it: which ship was in
which sea or port on that date.

WHY
The Military page drew its ship map from headlines. A headline about a carrier's base in
San Diego put a mark on San Diego. The weekly list says where the ships are.

THE RULES
  * A place comes only from that week's list. A ship the list leaves out is reported as
    "not listed": never at its last known place, and never at its home port.
  * The date of the list always travels with the places. It is a weekly picture.
  * A place this module has no map point for is still listed, without a point.
  * A list older than 21 days is marked old.
Nothing here feeds a score or a level.

COPYRIGHT (c) 2025-2027 Asifah Analytics. All rights reserved.
"""

import html as _html
import json
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests

__version__ = '1.0.0'

FEED_URL = 'https://news.usni.org/feed'
SOURCE_NAME = 'US Naval Institute, Fleet and Marine Tracker'
REDIS_KEY = 'military:fleet_positions:v1'
REDIS_TTL = 60 * 24 * 3600
OLD_AFTER_DAYS = 21
_CONTENT = '{http://purl.org/rss/1.0/modules/content/}encoded'

# The US carriers in service, so that a ship the list leaves out can be named as left out.
# USS John F. Kennedy (CVN-79) joins when the Navy commissions it; the list can place it before then.
CARRIERS = {
    'CVN-68': 'Nimitz', 'CVN-69': 'Dwight D. Eisenhower', 'CVN-70': 'Carl Vinson', 'CVN-71': 'Theodore Roosevelt',
    'CVN-72': 'Abraham Lincoln', 'CVN-73': 'George Washington', 'CVN-74': 'John C. Stennis', 'CVN-75': 'Harry S. Truman',
    'CVN-76': 'Ronald Reagan', 'CVN-77': 'George H.W. Bush', 'CVN-78': 'Gerald R. Ford',
}

# Where a sea or port is drawn: (longitude, latitude). Seas get a point in open water.
PLACES = {
    'arabian sea': (62.0, 17.5), 'north arabian sea': (62.5, 21.5), 'gulf of oman': (58.8, 24.6), 'persian gulf': (51.5, 27.0),
    'arabian gulf': (51.5, 27.0), 'red sea': (38.2, 20.5), 'gulf of aden': (48.0, 12.3), 'indian ocean': (75.0, -5.0),
    'mediterranean sea': (18.5, 35.3), 'eastern mediterranean': (31.5, 33.8), 'adriatic sea': (16.3, 42.7), 'ionian sea': (19.0, 38.0),
    'aegean sea': (25.2, 38.0), 'black sea': (34.0, 43.2), 'baltic sea': (19.5, 57.5), 'north sea': (3.0, 56.5),
    'norwegian sea': (3.0, 67.0), 'english channel': (-1.5, 50.1), 'atlantic ocean': (-45.0, 33.0), 'atlantic': (-45.0, 33.0),
    'north atlantic': (-35.0, 50.0), 'western atlantic': (-70.0, 34.0), 'eastern atlantic': (-18.0, 42.0), 'south atlantic': (-20.0, -25.0),
    'caribbean sea': (-71.0, 15.3), 'caribbean': (-71.0, 15.3), 'gulf of mexico': (-90.0, 25.5), 'gulf of america': (-90.0, 25.5),
    'eastern pacific': (-122.5, 30.5), 'pacific ocean': (-160.0, 25.0), 'pacific': (-160.0, 25.0), 'western pacific': (140.0, 22.0),
    'south pacific': (-150.0, -25.0), 'north pacific': (-170.0, 42.0), 'philippine sea': (131.0, 19.0), 'south china sea': (114.0, 13.5),
    'east china sea': (125.5, 29.0), 'sea of japan': (134.5, 39.5), 'yellow sea': (123.5, 36.0), 'gulf of thailand': (101.3, 9.8),
    'strait of malacca': (99.5, 4.5), 'bay of bengal': (88.0, 14.0), 'coral sea': (153.0, -17.0), 'tasman sea': (160.0, -38.0),
    'bering sea': (-178.0, 58.0), 'sulu sea': (120.0, 8.5), 'java sea': (111.0, -5.0), 'timor sea': (127.0, -11.0),
    # ports
    'yokosuka': (139.7, 35.3), 'sasebo': (129.7, 33.2), 'okinawa': (127.8, 26.3), 'busan': (129.1, 35.1), 'guam': (144.7, 13.4),
    'singapore': (103.8, 1.2), 'manila': (120.9, 14.5), 'subic bay': (120.2, 14.8), 'laem chabang': (100.9, 13.1), 'map ta phut': (101.1, 12.6),
    'da nang': (108.2, 16.1), 'port klang': (101.3, 3.0), 'darwin': (130.8, -12.4), 'sydney': (151.2, -33.9), 'perth': (115.7, -32.1),
    'pearl harbor': (-157.9, 21.3), 'san diego': (-117.2, 32.7), 'bremerton': (-122.6, 47.6), 'everett': (-122.2, 48.0),
    'norfolk': (-76.3, 36.9), 'newport news': (-76.4, 37.0), 'mayport': (-81.4, 30.4), 'rota': (-6.4, 36.6), 'souda bay': (24.1, 35.5),
    'naples': (14.3, 40.8), 'split': (16.4, 43.5), 'marseille': (5.3, 43.3), 'haifa': (35.0, 32.8), 'limassol': (33.0, 34.6),
    'athens': (23.6, 37.9), 'piraeus': (23.6, 37.9), 'duqm': (57.7, 19.7), 'manama': (50.6, 26.2), 'bahrain': (50.6, 26.2),
    'dubai': (55.0, 25.0), 'jebel ali': (55.0, 25.0), 'djibouti': (43.1, 11.6), 'diego garcia': (72.4, -7.3), 'oslo': (10.7, 59.9),
    'portsmouth': (-1.1, 50.8), 'gibraltar': (-5.4, 36.1), 'st. thomas': (-64.9, 18.3), 'ponce': (-66.6, 18.0), 'rio de janeiro': (-43.2, -22.9),
}

_SHIP = re.compile(r'USS\s+([A-Z][A-Za-z.\'’ ]{2,34}?)\s*\((CVN|LHA|LHD)[-\u2011\u2013 ]?(\d{1,2})\)')
_TITLE = re.compile(r'fleet (?:and marine )?tracker', re.I)
_IN_PORT = re.compile(r'\b(?:in port|pier[- ]?side|moored|port (?:call|visit)|anchored)\b', re.I)
_AT = re.compile(r'\b(?:in|at|to|near|off)\s+(?:the\s+)?(?:port of\s+)?$', re.I)
# a sentence that says where a ship is tied to, or was, is not where it is now
_NOT_HERE = re.compile(r'\bhome[- ]?port|\bbased (?:at|in)\b|\bdeparted\b|\bleft\b|\bwas (?:in|at)\b|\breturn(?:ed)? to\b', re.I)

_state = {'served': None, 'at': 0.0, 'tried': 0.0}
_lock = threading.Lock()


# ── reading the list ─────────────────────────────────────────────────────
def _plain(fragment):
    t = re.sub(r'(?is)<(figcaption|figure|script|style|table)\b.*?</\1>', ' ', fragment)
    t = re.sub(r'(?i)</(?:p|li|div|h\d|ul|ol)>|<br\s*/?>', '\n', t)
    t = _html.unescape(re.sub(r'<[^>]+>', '', t)).replace('\xa0', ' ')
    return '\n'.join(' '.join(x.split()) for x in t.split('\n') if x.strip())


def _sections(content):
    """[(place heading, text)] -- the list is one h2 per sea or country."""
    content = re.sub(r'(?is)<p[^>]*class="[^"]*wp-caption-text[^"]*".*?</p>', ' ', content or '')
    parts = re.split(r'(?is)<h2\b[^>]*>(.*?)</h2>', content)
    return [(_plain(parts[i]).replace('\n', ' ').strip(), _plain(parts[i + 1])) for i in range(1, len(parts) - 1, 2)]


def _place_of(heading):
    return re.sub(r'^(?:in|at|off|near|underway in)\s+(?:the\s+)?', '', heading.strip(), flags=re.I).strip(' .:')


def _find_place(text):
    """A named port in one sentence, longest name first."""
    low = text.lower()
    for name in sorted(PLACES, key=len, reverse=True):
        m = re.search(r'\b%s\b' % re.escape(name), low)
        if m and _AT.search(low[:m.start()]):
            return name
    return None


def _position(name, hull, heading, text):
    place = _place_of(heading)
    spot = {'place': place, 'in_port': False, 'at': PLACES.get(place.lower())}
    for sent in re.split(r'(?<=[.!?])\s+(?=[A-Z])|\n', text):
        if hull not in sent.replace('\u2011', '-').replace('\u2013', '-') and name not in sent:
            continue
        # "Saturday in port in Yokosuka": the port clause is read without the home-port clause
        bare = re.split(r',?\s*(?:home[- ]?ported|based) (?:at|in)\b', sent, flags=re.I)[0]
        m = _IN_PORT.search(bare)
        if m and not re.search(r'\b(?:departed|left|after)\b', bare[:m.start()], re.I):
            port = _find_place(bare[m.start():])
            spot['in_port'] = True
            if port:
                spot['at'] = PLACES[port]
                spot['place'] = '%s, %s' % (port.title(), place) if port.lower() not in place.lower() else place
            break
    return spot


def parse_tracker(content):
    """{hull: {...}} from one weekly list. The first section that places a ship wins."""
    out = {}
    for heading, text in _sections(content):
        if not heading or not re.match(r'(?i)(?:in|at|off|near|underway)\b', heading):
            continue
        for m in _SHIP.finditer(text):
            hull = '%s-%s' % (m.group(2), m.group(3))
            if hull in out:
                continue
            sent = text[text.rfind('\n', 0, m.start()) + 1: (text.find('\n', m.end()) + 1 or len(text) + 1) - 1]
            if re.search(r'\b(?:formerly|previously) (?:assigned|embarked)', sent, re.I):
                continue
            name = ' '.join(m.group(1).split()).strip(' .') if not m.group(1).strip().endswith('Jr.') else m.group(1).strip()
            spot = _position(name, hull, heading, text)
            out[hull] = {'hull': hull, 'name': 'USS ' + name, 'kind': 'carrier' if m.group(2) == 'CVN' else 'amphibious',
                         'place': spot['place'], 'in_port': spot['in_port'],
                         'lon': spot['at'][0] if spot['at'] else None, 'lat': spot['at'][1] if spot['at'] else None}
    return out


def _list_date(title, pub):
    m = re.search(r'([A-Z][a-z]{2,8})\.?\s+(\d{1,2}),\s+(\d{4})', title or '')
    if m:
        for fmt in ('%b %d %Y', '%B %d %Y'):
            try:
                mon = m.group(1) if fmt.startswith('%B') else m.group(1)[:3]
                return datetime.strptime('%s %s %s' % (mon, m.group(2), m.group(3)), fmt).date().isoformat()
            except ValueError:
                continue
    try:
        return parsedate_to_datetime(pub).date().isoformat()
    except Exception:
        return None


def read_feed(xml_bytes):
    """The newest weekly list in the feed as a payload, or None."""
    root = ET.fromstring(xml_bytes)
    best = None
    for item in root.findall('.//item'):
        title = (item.findtext('title') or '').strip()
        if not _TITLE.search(title):
            continue
        ships = parse_tracker(item.findtext(_CONTENT) or '')
        day = _list_date(title, item.findtext('pubDate'))
        if not ships or not day or not any(s['kind'] == 'carrier' for s in ships.values()):
            continue
        if best is None or day > best['as_of']:
            best = {'as_of': day, 'url': (item.findtext('link') or '').strip(), 'title': title, 'ships': ships}
    if not best:
        return None
    ships = sorted(best.pop('ships').values(), key=lambda s: (s['kind'] != 'carrier', s['hull']))
    best.update(ships=ships, source=SOURCE_NAME, version=__version__, read_at=datetime.now(timezone.utc).isoformat(),
                not_listed=[{'hull': h, 'name': 'USS ' + n} for h, n in CARRIERS.items() if h not in {s['hull'] for s in ships}])
    return best


# ── keeping and serving it ───────────────────────────────────────────────
def _conn():
    url = (os.environ.get('UPSTASH_REDIS_REST_URL') or os.environ.get('UPSTASH_REDIS_URL') or '').rstrip('/')
    return url, os.environ.get('UPSTASH_REDIS_REST_TOKEN') or os.environ.get('UPSTASH_REDIS_TOKEN') or ''


def _load():
    url, tok = _conn()
    if not (url and tok):
        return _state['served']
    try:
        r = requests.get('%s/get/%s' % (url, REDIS_KEY), headers={'Authorization': 'Bearer ' + tok}, timeout=6)
        raw = r.json().get('result') if r.status_code == 200 else None
        return json.loads(raw) if raw else _state['served']
    except Exception:
        return _state['served']


def _save(payload):
    _state['served'] = payload
    url, tok = _conn()
    if not (url and tok):
        return
    try:
        requests.post(url, headers={'Authorization': 'Bearer ' + tok},
                      json=['SET', REDIS_KEY, json.dumps(payload), 'EX', str(REDIS_TTL)], timeout=8)
    except Exception as e:
        print('[Fleet positions] not saved: %s' % str(e)[:80])


def take_feed(xml_bytes):
    """Called by the military scan with the feed it has just read. Never raises."""
    try:
        new = read_feed(xml_bytes)
        if not new:
            return None
        old = _load() or {}
        if (old.get('as_of') or '') > new['as_of']:
            return old
        if old.get('as_of') != new['as_of'] or old.get('ships') != new['ships'] or old.get('version') != __version__:
            _save(new)
            print('[Fleet positions] list of %s: %d ships placed' % (new['as_of'], len(new['ships'])))
        return new
    except Exception as e:
        print('[Fleet positions] feed not read: %s' % str(e)[:100])
        return None


def latest(now=None):
    """The stored list with its age. Reads the feed itself only when nothing is stored yet."""
    p = _load()
    if not p and time.time() - _state['tried'] > 1800 and _lock.acquire(blocking=False):
        try:
            _state['tried'] = time.time()
            r = requests.get(FEED_URL, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}, timeout=15)
            if r.status_code == 200:
                p = take_feed(r.content)
        except Exception as e:
            print('[Fleet positions] feed not read: %s' % str(e)[:100])
        finally:
            _lock.release()
    if not p:
        return {'success': False, 'status': 'unread', 'source': SOURCE_NAME, 'ships': [], 'not_listed': []}
    age = ((now or datetime.now(timezone.utc)).date() - datetime.strptime(p['as_of'], '%Y-%m-%d').date()).days
    return dict(p, success=True, age_days=age, status='old' if age > OLD_AFTER_DAYS else 'ok')


def register_fleet_positions(app):
    from flask import jsonify

    @app.route('/api/military/fleet-positions', methods=['GET'])
    def api_fleet_positions():
        return jsonify(latest())

    print('[Fleet positions] v%s: /api/military/fleet-positions' % __version__)
