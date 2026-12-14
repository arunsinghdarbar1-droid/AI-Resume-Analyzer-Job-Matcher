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
    if not path.is_file() or path.stat().st_nlink != 1 or (job and path.suffix.lower() != '.txt'):
        raise ValueError("Check file and use TXT for job descriptions.")
    with path.open('rb') as stream:
        # UTF-8 encodes at most four bytes per character, plus an optional BOM.
        limit = 4*(20000 if job else 60000)+3 if path.suffix.lower()=='.txt' else LIMIT
        data = stream.read(limit+1)
    if len(data)>limit:
        raise ValueError("File exceeds the document limit.")
    text = parse(path.name, data)
    if job and len(text)>20000:
        raise ValueError("Use a job description up to 20,000 characters.")
    return text


def bounded_text(parts):
    size = 0
    lines = []
    for part in parts:
        size += len(part) + bool(lines)
        if size > 60000 or len(lines)>=1500:
            raise ValueError()
        lines.append(part)
    return '\n'.join(lines)


def word_lines(document, table_type):
    for block in document.iter_inner_content():
        if isinstance(block, table_type):
            if len(block.columns) > 64 or len(block.rows) > 1500:
                raise ValueError()
            for row in block.rows:
                yield ' | '.join(c.text for c in row.cells)
        else:
            yield block.text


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
            text = bounded_text(p.extract_text() or '' for p in pdf.pages)
        elif name.lower().endswith('.docx'):
            from docx import Document
            from docx.table import Table
            with ZipFile(stream) as archive:
                items = archive.infolist()
                if len(items) > 256 or sum(i.file_size for i in items) > 20_000_000:
                    raise ValueError()
                if len({n.casefold() for n in archive.namelist()}) != len(items):
                    raise ValueError()
                for item in items:
                    n = item.filename
                    if (item.compress_type not in (0,8) or item.orig_filename!=n or item.file_size > 8_000_000 or (item.external_attr >> 16) & 0o170000 == 0o120000
                            or n.lower().startswith(('word/embeddings/', 'word/activex/'))
                            or '..' in n.split('/') or n.startswith('/') or chr(92) in n or ':' in n
                            or n.lower().endswith('.bin') or item.flag_bits & 1):
                        raise ValueError()
                    if n.lower().endswith(('.xml', '.rels')):
                        xml = archive.read(item).upper()
                        if (b'\x00' in xml or b'<!DOCTYPE' in xml or b'<!ENTITY' in xml
                                or b'MACROENABLED' in xml or b'VBAPROJECT' in xml):
                            raise ValueError()
            text = bounded_text(word_lines(Document(stream), Table))
        else:
            raise ValueError()
    except Exception:
        raise ValueError("Check parser installation and use TXT, DOCX or unlocked PDF up to 20 pages.") from None
    if not text.strip() or '\x00' in text or len(text) > 60000 or len(text.splitlines())>1500:
        raise ValueError("Use searchable text up to 60,000 characters and 1,500 lines. For scans, paste reviewed OCR text.")
    return text
