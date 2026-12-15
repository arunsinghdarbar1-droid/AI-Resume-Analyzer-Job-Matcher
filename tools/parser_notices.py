"""Check installed parser notices against wheel RECORD and print portable hashes."""
from base64 import urlsafe_b64encode
from hashlib import sha256
from importlib.metadata import distribution
import json
from pathlib import PurePosixPath

PARSERS = ('lxml', 'pypdf', 'python-docx', 'typing_extensions')


def notices(dist):
    """Return relative notice names and SHA-256 digests without local paths."""
    result = {}
    for entry in dist.files or ():
        parts = PurePosixPath(str(entry)).parts
        if len(parts) < 3 or not parts[0].endswith('.dist-info') or parts[1] != 'licenses':
            continue
        name = '/'.join(parts[2:])
        if '..' in parts or name in result or ':' in name or chr(92) in name:
            raise ValueError('Unexpected notice path')
        record = entry.hash
        if record is None or record.mode != 'sha256':
            raise ValueError('Missing SHA-256 record')
        data = dist.locate_file(entry).read_bytes()
        digest = sha256(data)
        if not data.strip() or urlsafe_b64encode(digest.digest()).rstrip(b'=').decode('ascii') != record.value:
            raise ValueError('Empty or modified notice')
        result[name] = digest.hexdigest()
    if not result:
        raise ValueError('No wheel notices found')
    return result


def inventory():
    records = {}
    for package in PARSERS:
        dist = distribution(package)
        for name, digest in notices(dist).items():
            records[f'{package}=={dist.version}/{name}'] = digest
    return records


if __name__ == '__main__':
    print(json.dumps(inventory(), indent=2, sort_keys=True))
