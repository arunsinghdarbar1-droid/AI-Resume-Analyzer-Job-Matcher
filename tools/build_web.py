"""Build a private-testable loopback ZIP from a fixed set of runtime files."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

if __package__:
    from .build_skill_packages import CORE, ROOT, PackageInputs
else:
    from build_skill_packages import CORE, ROOT, PackageInputs

RUNTIME = (*CORE, 'app.py', 'local_server.py', 'services.py', 'index.html',
           'workspace.css', 'workspace.js', 'studio.js', 'Start.bat', 'requirements.txt')
GUIDE = """RoleLens local web app | 1.4.2 release candidate

Extract the entire ZIP into a new private folder. Use Python 3.10 to 3.13.
Windows: run Start.bat. It creates a virtual environment and uses pip to
install dependencies. Internet access is needed for installation.
Other systems: create and activate a virtual environment, then run
  python -m pip install -r requirements.txt
  python app.py
Visit http://127.0.0.1:8765/ in Chrome. Stop the server with Ctrl+C.
Use Explore demo first. Do not open index.html directly. The separate
portable edition works without this server and has different browser storage.

Use only trusted documents. Check extracted text before using results.
The matching score cannot predict hiring. A local profile uses browser
storage and a password. Keep your password and a separate copy of your
documents. Downloads are unencrypted and remain after profile deletion.
Optional board lookup sends a public board slug. OCR requires Tesseract.
Cloud access is optional and requires separate setup. Never put credentials
in this folder. Local deletion does not delete a cloud backup.
"""

def build(dest, source=ROOT):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / 'RoleLens-Local-Web-v1.4.2-rc1.zip'
    inputs = PackageInputs()
    with TemporaryDirectory(dir=dest) as tmp:
        staged = Path(tmp) / 'candidate.zip'
        with ZipFile(staged, 'w') as bundle:
            for name in (*RUNTIME, 'START-HERE.txt'):
                data = GUIDE.encode() if name == 'START-HERE.txt' else inputs.read(source, name)
                data = data.replace(b'\r\n', b'\n')
                if name == 'Start.bat':
                    data = data.replace(b'\n', b'\r\n')
                if name.endswith('.py'):
                    compile(data, name, 'exec')
                if not data.strip() and name != 'rolelens_core/__init__.py':
                    raise ValueError('Empty runtime file')
                entry = ZipInfo(name, (2026, 12, 15, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o600 << 16
                bundle.writestr(entry, data, compress_type=ZIP_DEFLATED)
        with ZipFile(staged) as bundle:
            if bundle.testzip() or bundle.namelist() != [*RUNTIME, 'START-HERE.txt']:
                raise ValueError('Invalid web archive')
            html = bundle.read('index.html')
            for asset in ('workspace.css', 'workspace.js', 'studio.js'):
                if b'"' + asset.encode() + b'"' not in html:
                    raise ValueError('Missing asset reference')
        staged.replace(target)
    return target


if __name__ == '__main__':
    print(build(ROOT / 'dist'))
