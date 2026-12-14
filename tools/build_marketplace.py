"""Make independently runnable text scripts for temporary-file agent hosts."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from tempfile import TemporaryDirectory
import ast
import re
import unicodedata
import yaml

if __package__:
    from .build_skill_packages import PackageInputs
else:
    from build_skill_packages import PackageInputs

ROOT = Path(__file__).resolve().parents[1]
VERSION = '1.4.5'
# Use a fixed release stamp, independent of local time and OS.
ARCHIVE_STAMP = (2026, 12, 14, 6, 30, 0)
INPUT = '''
import argparse
import json
import sys

if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('resume')
    cli.add_argument('job', nargs='?')
    args = cli.parse_args()
    try:
        print(json.dumps(review(load(args.resume),load(args.job,True) if args.job else None)))
    except (OSError,ValueError):
        cli.error('Check local paths, document limits and installed parsers.')
'''
PRINT = '''
import json
import sys

if __name__ == '__main__':
    try:
        raw=sys.stdin.buffer.read(500001)
        if len(raw)>500000:
            raise ValueError()
        data=json.loads(raw)
        # Only accept the aggregate types produced by the analyzer.
        for k in ('structure','coverage'):
            if data[k] is not None and (type(data[k]) is not int or not 0<=data[k]<=100):
                raise ValueError()
        sys.stdout.buffer.write(render(data).encode('ascii','xmlcharrefreplace'))
    except (KeyError,AttributeError,TypeError,ValueError,RecursionError):
        sys.exit('Use the original analyzer JSON on standard input.')
'''


def free_files():
    inputs = PackageInputs()

    def read_text(path):
        raw = inputs.read(ROOT, path)
        return raw.decode('utf-8').replace('\r\n', '\n').replace('\r', '\n')

    def source(name):
        return read_text(f'rolelens_core/{name}.py')

    files = {n: read_text('agent_skills/rolelens-free/' + n) for n in
             ['SKILL.md','requirements.txt','references/job.txt','references/resume.txt']}
    files['LICENSE'] = read_text('LICENSE')
    files['scripts/analyze.py'] = '\n'.join([source('skills'),source('parser'),
                source('review').replace('from .skills import skills',''),INPUT])
    # Keep the single-file analyzer within the host size limit.
    script = files['scripts/analyze.py']
    compact = '\n'.join(line for line in script.splitlines() if not line.lstrip().startswith('#'))
    if ast.dump(ast.parse(script)) != ast.dump(ast.parse(compact)):
        raise ValueError('Standalone analyzer changed during packaging')
    files['scripts/analyze.py'] = compact
    files['scripts/print_review.py'] = source('report')+PRINT
    text=files['SKILL.md'].split('Use --html')[0].strip()
    text=text[:text.index('1. If scripts')] + """1. Use the supplied standalone scripts/analyze.py exactly as received. Run Python 3.10+ with the user's authorized input folder as working directory. Pass the relative resume path and optionally one relative job TXT path as separate arguments, never via shell interpolation. Example arguments for a prepared synthetic folder are resume.txt and job.txt. Only use user-approved inputs. Do not assume reference files exist on disk. If script access or parsing is unavailable request redacted text and clearly label any manual review. Do not install dependencies without permission.
2. """ + text.split('2. ',1)[1]
    files['SKILL.md']=text+"""

For a requested printable report, pass the unchanged analyzer JSON to standalone scripts/print_review.py via standard input. Its output is HTML. Do not open or save reports without consent. Never overwrite files or render third-party JSON. Confirm action lines against the original context. Mixed date precision requires human review.
"""
    files['README.md']=f"""# RoleLens Free {VERSION} • Arun Singh Panwar
This candidate uses separate temporary Python scripts. Neither imports another package file. TXT uses Python alone. For PDF or DOCX use the listed dependencies in the buyer's approved environment. The two synthetic text examples are optional inputs. A host can supply local copies after consent.

Run analyze.py from the directory with the approved inputs, passing resume.txt and job.txt as separate arguments. Optional print_review.py accepts that JSON on stdin. Required terms weigh two, preferred terms one. Structure uses eight equal checks. The sample has four of seven weighted points. Results measure document wording only.

Use searchable PDFs up to 20 pages, DOCX without macros or embedded objects, or UTF-8 TXT. Limit files to 3 MiB, resume to 60,000 characters and 1,500 lines and job to 20,000 characters and 800 lines. Check mandatory, nice-to-have and waived terms manually when instructions are mixed. Verify complex layouts, alternative requirements and inferred dates. Check dependencies or use reviewed plain text after a parse error. The scripts do not send data or save reports. Agent prompts and results can leave your device. Avoid sending identifiers. Use only trusted documents in an isolated environment. For support provide a fictional reproduction, version and OS.
"""
    return files


def validate_member_paths(names):
    """Check the original names before ZipInfo or the host OS normalizes them."""
    files = set()
    folders = set()
    for name in names:
        parts = name.split('/')
        for part in parts:
            stem = part.partition('.')[0].rstrip().upper()
            if (not part or part.endswith((' ', '.'))
                    or any(ord(c) < 32 or c in '<>:"|?*' or c == chr(92) for c in part)
                    or re.fullmatch(r'CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³]', stem)):
                raise ValueError('Invalid package path')
        key = tuple(unicodedata.normalize('NFC', part).casefold() for part in parts)
        parents = {key[:i] for i in range(1, len(key))}
        if key in files or key in folders or parents & files:
            raise ValueError('Conflicting package paths')
        folders.update(parents)
        files.add(key)


def package(files, path, name):
    meta=yaml.safe_load(files['SKILL.md'].split('---',2)[1])
    if meta['name']!=name or not meta.get('description') or len(files)>100:
        raise ValueError('Check skill metadata and file count')
    validate_member_paths(files)
    for key,text in files.items():
        if key.endswith('.py'):
            if len(text.encode())>=20000:
                raise ValueError(f'Split {key}')
            compile(text,key,'exec')
            for node in ast.walk(ast.parse(text)):
                if isinstance(node,ast.ImportFrom) and (node.level or node.module in ('analyze','career') or (node.module or '').startswith('rolelens_core')):
                    raise ValueError('Sibling imports are unavailable in temporary scripts')
    path.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as temp:
        staged = Path(temp)/'candidate.zip'
        with ZipFile(staged,'w') as z:
            for key,text in files.items():
                entry = ZipInfo(key, ARCHIVE_STAMP)
                entry.create_system = 3
                entry.external_attr = 0o600 << 16
                z.writestr(entry, text, compress_type=ZIP_DEFLATED)
        with ZipFile(staged) as z:
            if z.testzip() or staged.stat().st_size>5000000:
                raise ValueError('Invalid package')
        staged.replace(path)
    return path


if __name__=='__main__':
    print(package(free_files(), ROOT/'dist'/f'RoleLens-Agensi-Free-v{VERSION}.zip','rolelens-free'))
