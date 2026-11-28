"""Tests for staleness.py: the lag check, the deadline, and the https rule. Standard library only.

Run: python3 -m unittest scripts/test_staleness.py   (from the repository root)
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import staleness  # noqa: E402


class Files:
    def __init__(self, test, edition_age_min, local_time, url='https://example.invalid'):
        self.dir = tempfile.mkdtemp()
        test.addCleanup(shutil.rmtree, self.dir, True)
        self.png = os.path.join(self.dir, 'current.png')
        self.idx = os.path.join(self.dir, 'index.json')
        self.url = os.path.join(self.dir, 'public_url.txt')
        open(self.png, 'wb').close()
        t = time.time() - edition_age_min * 60
        os.utime(self.png, (t, t))
        with open(self.idx, 'w', encoding='utf-8') as f:
            json.dump({'time': local_time, 'format': 'f', 'inspiration': 'i'}, f)  # written "just now"
        with open(self.url, 'w', encoding='utf-8') as f:
            f.write(url)

    def check(self, fetch):
        return staleness.check(local_png=self.png, local_idx=self.idx, url_file=self.url, fetch=fetch)


class LagCheck(unittest.TestCase):
    def test_public_two_hours_behind_is_stale_even_with_fresh_index(self):
        f = Files(self, edition_age_min=30, local_time='2026-11-28T12:00:00-06:00')
        out = f.check(lambda base: {'time': '2026-11-28T10:00:00-06:00'})
        self.assertTrue(out.startswith('STALE'), out)
        self.assertIn('public page shows', out)

    def test_new_edition_inside_grace_is_ok(self):
        f = Files(self, edition_age_min=3, local_time='2026-11-28T12:00:00-06:00')
        out = f.check(lambda base: {'time': '2026-11-28T10:00:00-06:00'})
        self.assertTrue(out.startswith('OK'), out)

    def test_matching_public_is_ok(self):
        f = Files(self, edition_age_min=30, local_time='2026-11-28T12:00:00-06:00')
        out = f.check(lambda base: {'time': '2026-11-28T12:00:00-06:00'})
        self.assertTrue(out.startswith('OK'), out)

    def test_old_edition_is_stale(self):
        f = Files(self, edition_age_min=200, local_time='2026-11-28T12:00:00-06:00')
        out = f.check(lambda base: {'time': '2026-11-28T12:00:00-06:00'})
        self.assertIn('over 2 h 30 m', out)


class HttpsRule(unittest.TestCase):
    def test_http_url_refused(self):
        f = Files(self, 30, '2026-11-28T12:00:00-06:00', url='http://example.invalid')
        out = f.check(lambda base: self.fail('must not fetch'))
        self.assertIn('not an https URL', out)

    def test_file_url_refused(self):
        f = Files(self, 30, '2026-11-28T12:00:00-06:00', url='file:///etc/passwd')
        self.assertIn('not an https URL', f.check(lambda base: self.fail('must not fetch')))

    def test_empty_url_file(self):
        f = Files(self, 30, '2026-11-28T12:00:00-06:00', url='')
        self.assertIn('public_url.txt missing or empty', f.check(lambda base: self.fail('must not fetch')))

    def test_redirect_off_https_refused(self):
        h = staleness.HttpsOnlyRedirects()
        with self.assertRaises(ValueError):
            h.redirect_request(None, None, 302, 'Found', {}, 'http://example.invalid/x')


class Drip(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Length', '1000')
        self.end_headers()
        try:
            for _ in range(1000):
                self.wfile.write(b' ')
                self.wfile.flush()
                time.sleep(0.5)
        except OSError:
            pass

    def log_message(self, *a):
        pass


class Deadline(unittest.TestCase):
    def test_slow_drip_hits_deadline(self):
        srv = HTTPServer(('127.0.0.1', 0), Drip)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        port = srv.server_address[1]
        f = Files(self, 30, '2026-11-28T12:00:00-06:00')

        def slow_fetch(base):  # same reading code, aimed at the local drip server over plain http
            import urllib.request
            with urllib.request.urlopen('http://127.0.0.1:%d/eink/index.json' % port, timeout=10) as r:
                return json.loads(r.read(staleness.MAX_BYTES + 1))

        orig = staleness.check
        staleness.check = lambda: orig(local_png=f.png, local_idx=f.idx, url_file=f.url, fetch=slow_fetch)
        try:
            start = time.time()
            out = []
            real_print = __builtins__['print'] if isinstance(__builtins__, dict) else __builtins__.print
            import builtins
            builtins.print = lambda s: out.append(s)
            try:
                staleness.main(deadline_s=2)
            finally:
                builtins.print = real_print
            self.assertLess(time.time() - start, 6)
            self.assertTrue(out and out[0].startswith('STALE') and 'deadline' in out[0], out)
        finally:
            staleness.check = orig
            srv.shutdown()
            srv.server_close()


class BigOrRedirect(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/big/'):
            body = b'{"time": "' + b'x' * 5000 + b'"}'
            self.send_response(200); self.send_header('Content-Length', str(len(body))); self.end_headers()
            self.wfile.write(body)
        else:  # redirect to a plain-http URL: the opener must refuse it
            self.send_response(302); self.send_header('Location', 'http://127.0.0.1:1/eink/index.json'); self.end_headers()

    def log_message(self, *a):
        pass


class RealFetch(unittest.TestCase):
    """fetch_public_index itself (read cap and the redirect opener) against a local server."""
    def setUp(self):
        self.srv = HTTPServer(('127.0.0.1', 0), BigOrRedirect)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%d' % self.srv.server_address[1]

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def test_read_cap(self):
        with self.assertRaisesRegex(ValueError, staleness.TOO_LARGE):
            staleness.fetch_public_index(self.base + '/big')

    def test_redirect_off_https(self):
        with self.assertRaisesRegex(ValueError, staleness.OFF_HTTPS):
            staleness.fetch_public_index(self.base + '/redirect')

    def test_remote_text_never_reaches_message(self):
        f = Files(self, 30, '2026-11-28T12:00:00-06:00')
        def evil(base):
            raise RuntimeError('[click me](http://evil.invalid) **bold**')
        out = f.check(evil)
        self.assertIn('(RuntimeError)', out)
        self.assertNotIn('evil', out)


if __name__ == '__main__':
    unittest.main()
