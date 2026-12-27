"""
internal_pass.py -- Asifah Analytics -- the same file on the Middle East, Asia
and Western Hemisphere backends.
v1.0.0 -- 27 December 2026.

A one-time pass for calls between our own servers.

The caller puts a pass in the store that the servers share, and sends its number
with the call. The receiver takes the pass out of the store and checks that it was
made for this exact message. A pass works once, and for two minutes.

No new password to keep, and nothing to set up on Render.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import hashlib
import os
import re
import secrets

import requests

__version__ = '1.0.0'

HEADER = 'X-Asifah-Pass'
KEY = 'internal:pass:%s'
SECONDS = 120

_URL = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')


def _digest(body):
    return hashlib.sha256(body or b'').hexdigest()


def issue(body):
    """Headers for one call that sends `body` (bytes). Empty when the store cannot be reached."""
    if not (_URL and _TOKEN):
        return {}
    number = secrets.token_hex(16)
    try:
        r = requests.post('%s/set/%s' % (_URL, KEY % number), headers={'Authorization': 'Bearer %s' % _TOKEN},
                          data=_digest(body), params={'EX': SECONDS}, timeout=5)
        return {HEADER: number} if r.status_code == 200 else {}
    except Exception:
        return {}


def valid(headers, body):
    """True once for a pass made for this body. Anything else is False."""
    number = str((headers or {}).get(HEADER) or '')
    if not (_URL and _TOKEN) or not re.fullmatch(r'[0-9a-f]{32}', number):
        return False
    try:
        r = requests.get('%s/getdel/%s' % (_URL, KEY % number), headers={'Authorization': 'Bearer %s' % _TOKEN}, timeout=5)
        kept = r.json().get('result') if r.status_code == 200 else None
        return isinstance(kept, str) and secrets.compare_digest(kept, _digest(body))
    except Exception:
        return False
