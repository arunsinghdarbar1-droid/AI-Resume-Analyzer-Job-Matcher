import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from tools.build_marketplace import free_files, package


class TemporaryScripts(TestCase):
    def test_isolated_scripts(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            path = package(free_files(),root/'candidate.zip','rolelens-free')
            inputs=root/'input'
            inputs.mkdir()
            script=root/'single.py'
            with ZipFile(path) as z:
                for name in ['resume.txt','job.txt']:
                    (inputs/name).write_bytes(z.read('references/'+name))
                script.write_bytes(z.read('scripts/analyze.py'))
                cmd=[sys.executable,'-I',str(script)]
                data=subprocess.check_output(cmd+['resume.txt','job.txt'],cwd=inputs)
                self.assertEqual(json.loads(data)['coverage'],57)
                script.write_bytes(z.read('scripts/print_review.py'))
                html=subprocess.check_output(cmd,input=data,cwd=inputs)
                self.assertIn(b'57%',html)
                self.assertNotIn(b'500 records',html)
                self.assertNotEqual(subprocess.run(cmd,input=b'{}',cwd=inputs,capture_output=True).returncode,0)

    def test_reject_import(self):
        with TemporaryDirectory() as temp:
            files=free_files()
            files['scripts/extra.py']='from rolelens_core import review'
            with self.assertRaises(ValueError):
                package(files,Path(temp)/'bad.zip','rolelens-free')

    def test_oversize_json_is_not_silently_truncated(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'single.py'
            path.write_text(free_files()['scripts/print_review.py'],encoding='utf-8')
            from rolelens_core.review import review
            data=json.dumps(review('Student with Python and SQL')).encode()+b' '*500001
            result=subprocess.run([sys.executable,'-I',str(path)],input=data,capture_output=True,cwd=folder)
            self.assertNotEqual(result.returncode,0)
            self.assertFalse(result.stdout)
            self.assertNotIn(b'Traceback',result.stderr)

    def test_repeatable_archive(self):
        from unittest.mock import patch
        with TemporaryDirectory() as temp:
            root = Path(temp)
            files = free_files()
            first = package(files, root/'a.zip', 'rolelens-free')
            with patch('time.time', return_value=1893456000):
                second = package(files, root/'b.zip', 'rolelens-free')
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with ZipFile(first) as z:
                for member in z.infolist():
                    self.assertEqual(member.create_system, 3)
                    self.assertEqual(member.external_attr >> 16, 0o600)
                    self.assertEqual(member.date_time, (2026, 12, 14, 6, 30, 0))

    def test_failed_validation_preserves_previous_package(self):
        from unittest.mock import patch
        from tools.build_skill_packages import ROOT, build
        with TemporaryDirectory() as temp:
            root = Path(temp)
            target = root/'market.zip'
            target.write_bytes(b'previous')
            with patch.object(ZipFile, 'testzip', return_value='invalid'):
                with self.assertRaises(ValueError):
                    package(free_files(), target, 'rolelens-free')
            self.assertEqual(target.read_bytes(), b'previous')
            folder = ROOT/'agent_skills/rolelens-free'
            local = build(folder, 'Free', root)
            before = local.read_bytes()
            with patch.object(ZipFile, 'testzip', return_value='invalid'):
                with self.assertRaises(ValueError):
                    build(folder, 'Free', root)
            self.assertEqual(local.read_bytes(), before)
            self.assertEqual(set(root.iterdir()), {target, local})

    def test_nonportable_members_preserve_last_good_zip(self):
        files = free_files()
        with TemporaryDirectory() as temp:
            path = Path(temp)/'agent.zip'
            for key in ('Readme.md', 'scripts//notes', './notes', 'notes.', 'notes ',
                        'aux.txt', 'docs/LPT1.md', 'bad?name', 'bad\0suffix', 'docs/',
                        'SKILL.md/notes', 'Scripts', 'DOCS/../notes', 'docs/test|file'):
                with self.subTest(key=key):
                    path.write_bytes(b'previous')
                    with self.assertRaises(ValueError):
                        package({**files, key:'sample'}, path, 'rolelens-free')
                    self.assertEqual(path.read_bytes(), b'previous')

    def test_member_conflicts_are_order_independent(self):
        files = free_files()
        with TemporaryDirectory() as temp:
            path = Path(temp)/'agent.zip'
            for first, second in [('docs', 'DOCS/note'), ('café.md', 'cafe\u0301.md')]:
                for a,b in [(first,second),(second,first)]:
                    with self.subTest(a=a,b=b), self.assertRaises(ValueError):
                        package({**files,a:'one',b:'two'}, path, 'rolelens-free')
            self.assertFalse(path.exists())

    def test_portable_unicode_member(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)/'agent.zip'
            key = 'references/नमूना 01.txt'
            package({**free_files(),key:'sample'}, path, 'rolelens-free')
            with ZipFile(path) as archive:
                self.assertEqual(archive.read(key), b'sample')


class PackageSources(TestCase):
    def setUp(self):
        import shutil
        from unittest.mock import patch
        from tools.build_marketplace import ROOT
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base/'नमूना checkout'
        self.folder = self.root/'agent_skills/rolelens-free'
        shutil.copytree(ROOT/'agent_skills/rolelens-free', self.folder)
        shutil.copytree(ROOT/'rolelens_core', self.root/'rolelens_core')
        shutil.copyfile(ROOT/'LICENSE', self.root/'LICENSE')
        for module in ('tools.build_marketplace', 'tools.build_skill_packages'):
            mock_root = patch(module+'.ROOT', self.root)
            mock_root.start()
            self.addCleanup(mock_root.stop)
        self.sample = self.folder/'references/resume.txt'
        self.out = self.base/'candidate.zip'
        self.out.write_bytes(b'previous')
        self.external = self.base/'unrelated.txt'
        self.external.write_text('synthetic private marker', encoding='utf8')

    def assert_rejected(self):
        from tools.build_skill_packages import build
        with self.subTest(builder='market'):
            with self.assertRaises(ValueError):
                package(free_files(), self.out, 'rolelens-free')
            self.assertEqual(self.out.read_bytes(), b'previous')
        with self.subTest(builder='local'):
            with self.assertRaises(ValueError):
                build(self.folder, 'Free', self.base/'output')
            self.assertFalse(list((self.base/'output').glob('*.zip')))

    def test_hardlinked_example(self):
        self.sample.unlink()
        try:
            self.sample.hardlink_to(self.external)
        except OSError:
            self.skipTest('Hard links unavailable')
        self.assert_rejected()

    def test_symlinked_example(self):
        self.sample.unlink()
        try:
            self.sample.symlink_to(self.external)
        except OSError:
            self.skipTest('Symlinks unavailable')
        self.assert_rejected()

    def test_oversized_example(self):
        self.sample.write_bytes(b'x' * 500001)
        self.assert_rejected()

    def test_aggregate_budget(self):
        self.sample.write_bytes(b'x' * 260000)
        self.sample.with_name('job.txt').write_bytes(b'y' * 260000)
        self.assert_rejected()

    def test_unicode_checkout(self):
        candidate = package(free_files(), self.out, 'rolelens-free')
        with ZipFile(candidate) as z:
            self.assertEqual(z.read('references/resume.txt'), self.sample.read_text(encoding='utf8').encode())

    def test_changed_file_before_read(self):
        from unittest.mock import patch
        original = Path.open

        def redirected(path, *args, **kwargs):
            if path == self.sample:
                return original(self.external, *args, **kwargs)
            return original(path, *args, **kwargs)

        with patch.object(Path, 'open', redirected):
            self.assert_rejected()


class ParserNotices(TestCase):
    def check_fixture(self, data=b'notice', recorded=b'notice', names=('LICENSE',), normalize_crlf=False):
        from base64 import urlsafe_b64encode
        from hashlib import sha256
        from importlib.metadata import PackagePath
        from types import SimpleNamespace
        from tools.parser_notices import notices

        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'notice.txt'
            path.write_bytes(data)
            files = []
            for name in names:
                entry = PackagePath('sample.dist-info/licenses/'+name)
                entry.hash = None
                if recorded is not None:
                    value = urlsafe_b64encode(sha256(recorded).digest()).rstrip(b'=').decode()
                    entry.hash = SimpleNamespace(mode='sha256', value=value)
                files.append(entry)
            return notices(SimpleNamespace(files=files, locate_file=lambda entry: path), normalize_crlf=normalize_crlf)

    def test_installed_parser_notices(self):
        from tools.parser_notices import inventory, PARSERS
        records = inventory()
        self.assertEqual({key.split('==')[0] for key in records}, set(PARSERS))
        print('Parser notices '+json.dumps(records, sort_keys=True), flush=True)
        normalized = inventory(normalize_crlf=True)
        self.assertEqual(set(normalized), set(records))
        print('Parser LF notices '+json.dumps(normalized, sort_keys=True), flush=True)

    def test_line_endings_only_after_record_check(self):
        win, unix = b'line one\r\nline two', b'line one\nline two'
        self.assertNotEqual(self.check_fixture(win, win), self.check_fixture(unix, unix))
        self.assertEqual(self.check_fixture(win, win, normalize_crlf=True), self.check_fixture(unix, unix))
        with self.assertRaises(ValueError):
            self.check_fixture(win, unix, normalize_crlf=True)

    def test_preserve_other_whitespace(self):
        data = b'notice \r'
        self.assertEqual(self.check_fixture(data, data, normalize_crlf=True), self.check_fixture(data, data))
        self.assertNotEqual(self.check_fixture(data, data, normalize_crlf=True), self.check_fixture())

    def test_nested_notices_keep_distinct_paths(self):
        names = ('one/LICENSE', 'two/LICENSE')
        self.assertEqual(set(self.check_fixture(names=names)), set(names))

    def test_missing_record(self):
        with self.assertRaises(ValueError):
            self.check_fixture(recorded=None)

    def test_missing_notice(self):
        with self.assertRaises(ValueError):
            self.check_fixture(names=())

    def test_empty_notice(self):
        with self.assertRaises(ValueError):
            self.check_fixture(data=b' ', recorded=b' ')

    def test_modified_notice(self):
        with self.assertRaises(ValueError):
            self.check_fixture(data=b'changed')

    def test_ambiguous_notice(self):
        for names in (('../LICENSE',), ('LICENSE', 'LICENSE')):
            with self.subTest(names=names), self.assertRaises(ValueError):
                self.check_fixture(names=names)
from zipfile import ZipFile


class PackagedDocuments(TestCase):
    """Exercise both shipped entry points outside the source tree."""

    def setUp(self):
        temp = TemporaryDirectory(prefix='RoleLens smoke ')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.inputs = self.root / 'नमूना data'
        self.inputs.mkdir()
        self.scripts = self.stage()
        (self.inputs / 'job.txt').write_text('Required: Python, SQL, Power BI\nPreferred: Git', encoding='utf8')

    def stage(self):
        from tools.build_skill_packages import ROOT, build
        local = build(ROOT / 'agent_skills/rolelens-free', 'Free', self.root)
        hosted = package(free_files(), self.root / 'host.zip', 'rolelens-free')
        with ZipFile(local) as archive:
            archive.extractall(self.root / 'local')
        # A hosted script must run without adjacent package files.
        standalone = self.root / 'single script.py'
        with ZipFile(hosted) as archive:
            standalone.write_bytes(archive.read('scripts/analyze.py'))
        return [self.root / 'local/scripts/analyze.py', standalone]

    def check_document(self, path, valid=True):
        original = {p.name: p.read_bytes() for p in self.inputs.iterdir()}
        for script in self.scripts:
            with self.subTest(script=script.name, document=path.name):
                result = subprocess.run(
                    [sys.executable, '-I', '-B', str(script), path.name, 'job.txt'],
                    cwd=self.inputs, capture_output=True, timeout=20, stdin=subprocess.DEVNULL)
                self.assertEqual(result.returncode, 0 if valid else 2, result.stderr)
                for marker in (b'PRIVATE_FIXTURE', b'private-name', b'Traceback'):
                    self.assertNotIn(marker, result.stdout + result.stderr)
                if valid:
                    report = json.loads(result.stdout)
                    self.assertEqual(report['coverage'], 57)
                    self.assertEqual(set(report['evidence']), {'Python', 'SQL'})
                else:
                    self.assertFalse(result.stdout)
                    self.assertIn(b'error:', result.stderr)
                self.assertEqual({p.name: p.read_bytes() for p in self.inputs.iterdir()}, original)

    def test_packaged_pdf(self):
        from reportlab.pdfgen.canvas import Canvas
        path = self.inputs / 'private-name १.PDF'
        pdf = Canvas(str(path))
        pdf.drawString(60, 720, 'PRIVATE_FIXTURE built Python tools with SQL')
        pdf.save()
        self.check_document(path)

    def test_packaged_docx_table(self):
        from docx import Document
        path = self.inputs / 'private-name २.DOCX'
        doc = Document()
        doc.add_paragraph('PRIVATE_FIXTURE')
        table = doc.add_table(rows=1, cols=2)
        table.cell(0, 0).text = 'Python'
        table.cell(0, 1).text = 'SQL'
        doc.save(str(path))
        self.check_document(path)

    def test_packaged_encrypted_pdf(self):
        from pypdf import PdfWriter
        path = self.inputs / 'private-name.pdf'
        pdf = PdfWriter()
        pdf.add_blank_page(100, 100)
        pdf.encrypt('PRIVATE_FIXTURE')
        with path.open('wb') as stream:
            pdf.write(stream)
        self.check_document(path, valid=False)

    def test_packaged_invalid_word(self):
        path = self.inputs / 'private-name.docx'
        path.write_bytes(b'PRIVATE_FIXTURE Python SQL')
        self.check_document(path, valid=False)
