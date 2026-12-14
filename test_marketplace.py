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
