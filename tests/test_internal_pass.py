"""python tests/test_internal_pass.py  --  calls between our own servers (no network)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from flask import Flask
import absorption_detector as ad
import absorption_signatures as ab
import internal_pass as ip
import jawboning_detector as jd


class Reply:
    def __init__(self, result, code=200):
        self.status_code, self._r = code, result

    def json(self):
        return {'result': self._r}


class Store:
    """Stands in for the shared store and its web address."""
    def __init__(self):
        self.d, self.up = {}, True

    def post(self, url, headers=None, data=None, params=None, timeout=None):
        if not self.up:
            raise OSError('down')
        assert params == {'EX': 120}
        self.d[url.split('/set/')[1]] = data
        return Reply('OK')

    def get(self, url, headers=None, timeout=None):
        if not self.up:
            raise OSError('down')
        return Reply(self.d.pop(url.split('/getdel/')[1], None))


store = Store()
ip.requests, ip._URL, ip._TOKEN = store, 'https://store', 't'


def test_a_pass_works_once_for_one_message():
    h = ip.issue(b'hello')
    assert ip.valid(h, b'hello') and not ip.valid(h, b'hello')
    assert not ip.valid(ip.issue(b'hello'), b'other')
    assert not ip.valid({}, b'hello') and not ip.valid({ip.HEADER: '../x'}, b'hello') and not ip.valid({ip.HEADER: 'a' * 32}, b'hello')
    store.up = False
    assert ip.issue(b'x') == {} and not ip.valid({ip.HEADER: 'a' * 32}, b'x')
    store.up = True


def test_the_servers_store_only_with_a_pass():
    app, wrote = Flask('t'), []
    keep = jd.detect_jawboning, ad.detect_absorption, ad.detect_and_persist
    jd.detect_jawboning = lambda **k: wrote.append(k['write_fingerprints']) or {'results': {'x': True}, 'fingerprints_written': [], 'fingerprints_failed': [], 'redis_configured': True}
    ad.detect_absorption = lambda **k: wrote.append(False) or []
    ad.detect_and_persist = lambda **k: wrote.append(True) or []
    try:
        jd.register_jawboning_detector_endpoints(app)
        ab.register_absorption_endpoints(app)
        c = app.test_client()
        for path, body in (('/api/jawboning/detect', {'leader_id': 'trump', 'country_id': 'us', 'write_fingerprints': True}),
                           ('/api/absorption/detect', {'country': 'india', 'persist': True})):
            sent = json.dumps(body).encode()
            del wrote[:]
            assert c.post(path, data=sent, headers=dict(ip.issue(sent), **{'Content-Type': 'application/json'})).status_code == 200
            assert c.post(path, data=sent, headers={'Content-Type': 'application/json'}).status_code == 200
            assert wrote == [True, False], (path, wrote)
        del wrote[:]
        assert c.get('/api/jawboning/detect?leader_id=trump&country_id=us&dry_run=false&force_write=true').status_code == 200
        assert wrote == [False]
    finally:
        jd.detect_jawboning, ad.detect_absorption, ad.detect_and_persist = keep


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
