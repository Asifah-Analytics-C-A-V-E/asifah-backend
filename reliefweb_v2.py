"""
reliefweb_v2.py -- one shared door to ReliefWeb's API v2.

Dec 21 2026. ReliefWeb switched off API v1 in 2026, and v2 only answers an
appname that ReliefWeb has approved (see the Appname section of
https://apidoc.reliefweb.int/). Every humanitarian module in this backend now
calls ReliefWeb through this file, so:

  * The appname lives in ONE Render env var, RELIEFWEB_APPNAME, and nowhere
    else. The repo and the API payloads are public, so the appname is never
    written in code or sent back to the page.
  * While RELIEFWEB_APPNAME is unset, nothing is sent: post() returns None and
    the module shows a short "paused" note instead of an error. One log line
    per process, no retries.
  * If ReliefWeb refuses the appname (HTTP 400 or 403), every module in this
    process stops asking for PAUSE_HOURS, so a wrong or unapproved name costs
    one request a day, not one per module per cycle.
  * Requests go as POST with a JSON body, which is what the v2 docs recommend,
    and the same shape wha_hazard_watch.py uses.

Old v1-style GET params (query[value], sort[], fields[include][] ...) are
translated by v1_params_to_body(), so each module's query stays as it was.
"""
import os
import re
import threading
import time

import requests

__version__ = '1.0.0'

RELIEFWEB_APPNAME = (os.environ.get('RELIEFWEB_APPNAME') or '').strip()
API_BASE = 'https://api.reliefweb.int/v2'
DEFAULT_UA = 'Mozilla/5.0 (compatible; AsifahAnalytics/1.0; +https://www.asifahanalytics.com)'

PAUSED_NOTE = 'paused until the ReliefWeb appname is set'
REFUSED_NOTE = 'paused: ReliefWeb did not accept the appname'
PAUSE_HOURS = 24

_state_lock = threading.Lock()
_said_off = False
_refused_until = 0.0
_refused_status = None


def enabled():
    """True when an appname is set and ReliefWeb hasn't just refused it."""
    if not RELIEFWEB_APPNAME:
        _say_off('ReliefWeb')
        return False
    return time.time() >= _refused_until


def status():
    """Short public status for payloads and debug routes. Never the appname."""
    if not RELIEFWEB_APPNAME:
        return 'off: needs a ReliefWeb appname (RELIEFWEB_APPNAME)'
    if time.time() < _refused_until:
        return 'paused: ReliefWeb answered HTTP %s to the appname' % _refused_status
    return 'on'


def note():
    """The quiet note a module shows when it skipped ReliefWeb this cycle."""
    return PAUSED_NOTE if not RELIEFWEB_APPNAME else REFUSED_NOTE


def _say_off(tag):
    global _said_off
    with _state_lock:
        if _said_off:
            return
        _said_off = True
    print('[%s] RELIEFWEB_APPNAME not set, so no ReliefWeb requests '
          'are sent until it is (this line prints once)' % tag)


def _mark_refused(code, tag):
    global _refused_until, _refused_status
    with _state_lock:
        _refused_until = time.time() + PAUSE_HOURS * 3600
        _refused_status = code
    print('[ReliefWeb] %s: HTTP %s for the appname; all ReliefWeb calls in this '
          'process pause for %dh' % (tag, code, PAUSE_HOURS))


# ---- v1 GET params -> v2 JSON body ------------------------------------------
_TOKEN = re.compile(r'\[([^\]]*)\]')


def _to_lists(node):
    """Turn {'0': a, '1': b} into [a, b], all the way down."""
    if isinstance(node, dict):
        node = {k: _to_lists(v) for k, v in node.items()}
        if node and all(k.isdigit() for k in node):
            return [node[k] for k in sorted(node, key=int)]
    return node


def v1_params_to_body(params):
    """Translate a v1-style GET params dict into a v2 POST body.

    Handles the bracket keys this repo uses: query[...], filter[...] including
    filter[conditions][N][...], sort[] and sort[N][field]/[direction],
    fields[include][] and fields[include][N], plus limit/offset/profile/preset.
    'appname' is dropped: it only ever goes in the URL.
    """
    body = {}
    for key, value in (params or {}).items():
        if key == 'appname':
            continue
        head = key.split('[', 1)[0]
        parts = _TOKEN.findall(key)
        as_list = bool(parts) and parts[-1] == ''
        if as_list:
            parts = parts[:-1]
            value = list(value) if isinstance(value, (list, tuple)) else [value]
        path = [head] + parts
        node = body
        for p in path[:-1]:
            node = node.setdefault(p, {})
        leaf = path[-1]
        if as_list and isinstance(node.get(leaf), list):
            node[leaf].extend(value)
        else:
            node[leaf] = value
    body = _to_lists(body)

    # sort: v2 takes ["field:dir", ...]
    sort = body.get('sort')
    if isinstance(sort, list):
        out = []
        for s in sort:
            if isinstance(s, dict) and s.get('field'):
                out.append('%s:%s' % (s['field'], s.get('direction', 'desc')))
            elif isinstance(s, str):
                out.append(s)
        body['sort'] = out
    elif isinstance(sort, str):
        body['sort'] = [sort]

    for k in ('limit', 'offset'):
        if k in body:
            try:
                body[k] = int(body[k])
            except (TypeError, ValueError):
                pass
    return body


# ---- the call ---------------------------------------------------------------
def post(resource='reports', body=None, params=None, timeout=15, headers=None,
         tag='ReliefWeb'):
    """POST one v2 query. Returns the requests.Response, or None when skipped
    (no appname yet, or ReliefWeb refused it in the last PAUSE_HOURS).

    Give either body (v2 JSON) or params (old v1 GET dict). Network errors
    raise as before, so each module's own try/except still handles them.
    """
    if not RELIEFWEB_APPNAME:
        _say_off(tag)
        return None
    if time.time() < _refused_until:
        return None
    if body is None:
        body = v1_params_to_body(params)
    else:
        body = {k: v for k, v in body.items() if k != 'appname'}
    h = {'User-Agent': DEFAULT_UA, 'Accept': 'application/json'}
    h.update(headers or {})
    resp = requests.post('%s/%s' % (API_BASE, resource.strip('/')),
                         params={'appname': RELIEFWEB_APPNAME}, json=body,
                         timeout=timeout, headers=h)
    if resp.status_code in (400, 403) and _looks_like_appname_refusal(resp):
        _mark_refused(resp.status_code, tag)
    return resp


def _looks_like_appname_refusal(resp):
    """403 is always the appname. A 400 counts only when it mentions appname,
    so a bad query in one module doesn't pause every module."""
    if resp.status_code == 403:
        return True
    try:
        return 'appname' in (resp.text or '')[:2000].lower()
    except Exception:
        return False


def report_url(fields):
    """Page link for a report, whether v2 gives url_alias as a path or a full
    URL, or only 'url'."""
    fields = fields or {}
    alias = fields.get('url_alias') or ''
    if alias.startswith('http'):
        return alias
    if alias:
        return 'https://reliefweb.int' + alias
    return fields.get('url') or ''
