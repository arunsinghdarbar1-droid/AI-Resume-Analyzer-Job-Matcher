from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from tools.build_web import ROOT, RUNTIME, build


class WebPackage(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix='RoleLens web ')
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.source = self.base / 'नमूना'
        for name in RUNTIME:
            dest = self.source / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((ROOT / name).read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))

    def test_repeatable_and_private(self):
        for extra in ('.env', 'resume.pdf', 'tracker.db', 'notes.csv', 'cache.pyc'):
            (self.source / extra).write_text('SYNTHETIC_PRIVATE')
        path = build(self.base, self.source)
        self.assertEqual(path.read_bytes(), build(self.base / 'clean').read_bytes())
        with ZipFile(path) as bundle:
            self.assertIn(b'\r\n', bundle.read('Start.bat'))
            self.assertIn(b'127.0.0.1:8765', bundle.read('START-HERE.txt'))
            for name in bundle.namelist():
                self.assertNotIn(b'SYNTHETIC_PRIVATE', bundle.read(name))

    def test_invalid_build_preserves_last_good_zip(self):
        path = build(self.base)
        before = path.read_bytes()
        for name, bad in [('studio.js', b''), ('index.html', b'<html></html>'), ('app.py', b'def (')]:
            file = self.source / name
            original = file.read_bytes()
            file.write_bytes(bad)
            with self.subTest(name=name), self.assertRaises((SyntaxError, ValueError)):
                build(self.base, self.source)
            self.assertEqual(before, path.read_bytes())
            file.write_bytes(original)
