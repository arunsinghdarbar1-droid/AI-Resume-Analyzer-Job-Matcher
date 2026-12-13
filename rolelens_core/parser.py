"""Bounded local document intake. Never unpack a Word archive to disk."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

LIMIT = 3 * 1024 * 1024


def load(filename, job=False):
    path = Path(filename)
    if (path.anchor or '..' in path.parts or ':' in str(path)
            or any(p.is_symlink() for p in [path, *path.parents])
            or not path.resolve().is_relative_to(Path.cwd().resolve())):
        raise ValueError("Use a relative file without links or parent traversal.")
    if not path.is_file() or (job and path.suffix.lower() != '.txt'):
        raise ValueError("Check file and use TXT for job descriptions.")
    with path.open('rb') as stream:
        return parse(path.name, stream.read(LIMIT+1))


def parse(name, data):
    if not data or len(data) > LIMIT:
        raise ValueError("Use a nonempty file up to 3 MiB.")
    try:
        stream = BytesIO(data)
        if name.lower().endswith('.txt'):
            text = data.decode('utf-8-sig')
        elif name.lower().endswith('.pdf') and data.startswith(b'%PDF-'):
            from pypdf import PdfReader
            pdf = PdfReader(stream, strict=True)
            if pdf.is_encrypted or len(pdf.pages) > 20:
                raise ValueError()
            text = '\n'.join(p.extract_text() or '' for p in pdf.pages)
        elif name.lower().endswith('.docx'):
            from docx import Document
            from docx.table import Table
            with ZipFile(stream) as archive:
                items = archive.infolist()
                if len(items) > 256 or sum(i.file_size for i in items) > 20_000_000:
                    raise ValueError()
                if len(set(archive.namelist())) != len(items):
                    raise ValueError()
                for item in items:
                    n = item.filename
                    if ('..' in n.split('/') or n.startswith('/') or chr(92) in n or ':' in n
                            or n.lower().endswith('.bin') or item.flag_bits & 1):
                        raise ValueError()
                    if n.lower().endswith(('.xml', '.rels')):
                        xml = archive.read(item).upper()
                        if b'<!DOCTYPE' in xml or b'<!ENTITY' in xml:
                            raise ValueError()
            blocks = Document(stream).iter_inner_content()
            text = '\n'.join('\n'.join(' | '.join(c.text for c in r.cells) for r in b.rows)
                             if isinstance(b, Table) else b.text for b in blocks)
        else:
            raise ValueError()
    except Exception:
        raise ValueError("Check parser installation and use TXT, DOCX or unlocked PDF up to 20 pages.") from None
    if not text.strip() or '\x00' in text or len(text) > 60000:
        raise ValueError("Use searchable text up to 60,000 characters. For scans, paste reviewed OCR text.")
    return text
