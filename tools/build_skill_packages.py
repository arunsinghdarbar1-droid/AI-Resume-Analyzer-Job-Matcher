"""Build the public distribution or add a separately maintained private edition."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import argparse
from tempfile import TemporaryDirectory
import yaml

ROOT = Path(__file__).resolve().parents[1]
FILES = ['SKILL.md','README.md','requirements.txt','scripts/analyze.py',
         'references/job.txt','references/resume.txt']
CORE = ['rolelens_core/'+p+'.py' for p in ['__init__','parser','skills','review','report']]+['LICENSE']


def validate(path, edition):
    expected = FILES + CORE + (['scripts/career.py','PRO-LICENSE.txt'] if edition=='Pro' else [])
    with ZipFile(path) as z:
        if sorted(z.namelist()) != sorted(expected) or sum(i.file_size for i in z.infolist())>500000 or z.testzip():
            raise ValueError('Unexpected archive contents')
        start, header, body = z.read('SKILL.md').decode().replace('\r\n','\n').split('---\n', 2)
        meta = yaml.safe_load(header)
        if start or not body.strip() or meta['name']!='rolelens-'+edition.lower() or not meta['description'].strip():
            raise ValueError('Check agent metadata')
        for name in expected:
            if name.endswith('.py'):
                compile(z.read(name),name,'exec')


def build(folder, edition, dest):
    dest.mkdir(exist_ok=True,parents=True)
    path = dest/f'RoleLens-{edition}-v1.4.5.zip'
    with TemporaryDirectory(dir=dest) as temp:
        staged = Path(temp)/'candidate.zip'
        with ZipFile(staged,'w',ZIP_DEFLATED) as z:
            for name in CORE:
                z.write(ROOT/name,name)
            for name in FILES + (['scripts/career.py','PRO-LICENSE.txt'] if edition=='Pro' else []):
                z.write(folder/name,name)
        validate(staged,edition)
        staged.replace(path)
    return path


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--private',type=Path)
    cli.add_argument('--out',type=Path,default=ROOT/'dist')
    args = cli.parse_args()
    print(build(ROOT/'agent_skills/rolelens-free','Free',args.out))
    if args.private:
        print(build(args.private,'Pro',args.out))
