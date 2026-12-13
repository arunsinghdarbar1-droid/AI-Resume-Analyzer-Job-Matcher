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
