"""Loopback-only integration tests. Optional remote providers are replaced."""
import base64
from contextlib import redirect_stderr
from http.client import HTTPConnection
from io import StringIO
import json
from threading import Thread
import unittest
from unittest.mock import patch

from app import Handler
from local_server import LocalServer, URL


class LoopbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = LocalServer(('127.0.0.1', 0), Handler)
        cls.addClassCleanup(cls.server.server_close)
        thread = Thread(target=cls.server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join, 5)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path, body=None, status=200, **overrides):
        headers = {'Host': '127.0.0.1:8765', 'Origin': URL, 'Content-Type': 'application/json'}
        headers.update(overrides)
        conn = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            conn.request('GET' if body is None else 'POST', path,
                         None if body is None else json.dumps(body), headers)
            response = conn.getresponse()
            raw = response.read()
            self.assertEqual(response.status, status)
            if status in (200, 400, 503):
                self.assertEqual(response.getheader('Cache-Control'), 'no-store')
                self.assertEqual(response.getheader('Referrer-Policy'), 'no-referrer')
            return raw
        finally:
            conn.close()

    def test_callback_privacy(self):
        with redirect_stderr(StringIO()) as log:
            html = self.request('/?code=fictional-marker')
            self.assertNotIn(b'fictional-marker', html)
            self.assertIn(b'RoleLens', html)
            self.assertIn(b'draftChanges', self.request('/studio.js'))
            self.assertIn(b'draftReview', self.request('/workspace.css'))
            self.request('/unknown', status=404)
        self.assertNotIn('fictional-marker', log.getvalue())

    def test_reject_invalid_requests(self):
        self.request('/match', {}, 403, Origin='https://example.invalid')
        self.request('/review', {}, 403, **{'Content-Type':'text/plain'})
        self.request('/review', {}, 400)
        self.request('/review', {}, 400, **{'Content-Length':'0'})

    def test_resume_flow(self):
        text = 'Built reports with Python for 500 records.'
        upload = dict(name='sample.txt', file=base64.b64encode(text.encode()).decode())
        self.assertEqual(json.loads(self.request('/extract', upload))['text'].strip(), text)
        data = dict(resume=text, job='Python and SQL')
        self.assertEqual(json.loads(self.request('/review', data))['coverage'], 50)
        self.assertEqual(self.request('/match', data), self.request('/match', {**data, **upload}))

    def test_provider_failure_redaction(self):
        with patch('app.service', side_effect=RuntimeError('private-test-marker')):
            self.assertEqual(json.loads(self.request('/coach', dict(prompt='sample'), 503)),
                             {'error':'Service unavailable'})
        with patch('app.service', return_value=['','']):
            self.assertEqual(json.loads(self.request('/config', {})), ['', ''])

    def test_scan_failure_redaction(self):
        marker = b'fictional-private-scan'
        with redirect_stderr(StringIO()) as log:
            data = dict(file=base64.b64encode(marker).decode())
            self.assertEqual(json.loads(self.request('/ocr', data, 503)),
                             {'error': 'Service unavailable'})
        self.assertNotIn(marker.decode(), log.getvalue())

    def test_cloud_config_accepts_public_pair(self):
        base = 'https://demo-12.supabase.co'
        key = 'sb_publishable_synthetic-12_A'
        with patch.dict('os.environ', SUPABASE_URL=base, SUPABASE_PUBLISHABLE_KEY=key):
            self.assertEqual(json.loads(self.request('/config', {})), [base, key])

    def test_cloud_config_withholds_both_fields_on_misconfiguration(self):
        base = 'https://sample.supabase.co'
        key = 'sb_publishable_synthetic'
        for bad in ('', 'sb_secret_PRIVATE_FIXTURE', 'eyJ.synthetic.token', 'sb_publishable_',
                    key + ' PRIVATE_FIXTURE', key + '\n', key + '?secret=PRIVATE_FIXTURE'):
            with self.subTest(kind='key'), patch.dict('os.environ', SUPABASE_URL=base,
                                                     SUPABASE_PUBLISHABLE_KEY=bad):
                self.assertEqual(json.loads(self.request('/config', {})), ['', ''])
        for bad in ('', 'http://sample.supabase.co', 'https://PRIVATE_FIXTURE@sample.supabase.co',
                    base + '?token=PRIVATE_FIXTURE', base + '/path', base + '.invalid', base + '\n'):
            with self.subTest(kind='url'), patch.dict('os.environ', SUPABASE_URL=bad,
                                                     SUPABASE_PUBLISHABLE_KEY=key):
                self.assertEqual(json.loads(self.request('/config', {})), ['', ''])
