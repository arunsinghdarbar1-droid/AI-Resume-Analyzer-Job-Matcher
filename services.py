"""Optional services for the loopback edition. Never send a resume to a job board."""
import base64
from contextlib import closing
import json
import os
import re
import subprocess
from html import unescape
from html.parser import HTMLParser
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.parse import urlsplit, parse_qsl, urlencode
from datetime import datetime, timezone


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError('Unexpected redirect.')


def posting_id(url):
    try:
        parts = urlsplit(url)
        if (parts.scheme != 'https' or not parts.hostname or parts.username is not None
                or parts.port not in (None, 443) or chr(92) in url or any(c.isspace() for c in url)):
            return None
        query = sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True, max_num_fields=80)
                       if not k.lower().startswith('utm_') and k.lower() not in ('gh_src','gclid'))
        # Hash routers identify the listing. Plain anchors such as #apply do not.
        route = parts.fragment if parts.fragment.startswith(('/', '!/')) else ''
        return (parts.hostname, parts.path.rstrip('/'), urlencode(query), route)
    except (ValueError, TypeError, AttributeError):
        return None


def update_time(value, as_of=None):
    try:
        if not isinstance(value, str) or not re.fullmatch(
                r'[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}'
                r'(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])', value):
            raise ValueError('Expected a timestamp with a UTC offset.')
        # Python 3.10 requires exactly three or six fractional digits.
        value = re.sub(r'\.([0-9]+)', lambda m: '.' + m[1].ljust(6, '0'), value)
        stamp = datetime.fromisoformat(value.replace('Z','+00:00'))
        if stamp.tzinfo and stamp <= (as_of or datetime.now(timezone.utc)):
            return stamp.astimezone(timezone.utc)
    except (ValueError, AttributeError, TypeError, OverflowError):
        pass
    return None


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.template_depth = 0
        self.raw_text = False

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.raw_text = True
        elif tag == 'template':
            self.template_depth += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.raw_text = False
        elif tag == 'template' and self.template_depth:
            self.template_depth -= 1

    def handle_data(self, data):
        if not self.template_depth and not self.raw_text:
            self.parts.append(data)


def request_json(url, data=None):
    request = Request(url, data=json.dumps(data).encode() if data else None,
                      headers={"Content-Type": "application/json"})
    with build_opener(NoRedirect).open(request, timeout=45) as response:
        raw=response.read(12_000_001)
        if len(raw)>12_000_000:
            raise ValueError("Provider response too large.")
        return json.loads(raw)


def openings(board):
    if not re.fullmatch("[a-zA-Z0-9_-]{1,70}", board):
        raise ValueError("Enter a board slug such as stripe.")
    data = request_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true")
    if not isinstance(data,dict) or not isinstance(data.get("jobs"),list):
        raise ValueError("Invalid board response.")
    rows, timestamps = {}, {}
    as_of = datetime.now(timezone.utc)
    retrieved = as_of.date().isoformat()
    for job in data["jobs"][:500]:
        if not isinstance(job, dict):
            continue
        url = job.get("absolute_url")
        key = posting_id(url) if isinstance(url,str) else None
        if not key or not isinstance(job.get('title'),str) or not job['title'].strip():
            continue
        location = job.get('location')
        location = location.get('name') if isinstance(location,dict) else None
        parser = PlainText()
        content = job.get("content")
        # Only decode the outer layer for escaped board HTML. HTMLParser
        # handles entities within ordinary markup, including literal tag examples.
        body = content[:100000] if isinstance(content, str) else ''
        parser.feed(body if re.search(r'<[a-zA-Z][a-zA-Z0-9:-]*(?:\s|/?>)', body) else unescape(body))
        parser.close()
        stamp=update_time(job.get("updated_at"), as_of)
        departments=job.get('departments')
        groups=[d['name'].strip()[:100] for d in departments[:12]
                if isinstance(d,dict) and isinstance(d.get('name'),str) and d['name'].strip()] if isinstance(departments,list) else []
        row = dict(title=job["title"][:200], location=location[:180] if isinstance(location,str) else '',
                   url=url, updated=stamp.date().isoformat() if stamp else None,
                   retrieved=retrieved, departments=list(dict.fromkeys(groups)), text=" ".join(parser.parts)[:10000])
        if key not in rows or (stamp and (timestamps[key] is None or stamp>timestamps[key])):
            rows[key], timestamps[key] = row, stamp
    floor=datetime.min.replace(tzinfo=timezone.utc)
    return [rows[key] for key in sorted(rows,key=lambda k: timestamps[k] or floor,reverse=True)]


def scan(encoded):
    import pypdfium2 as pdf
    from io import BytesIO
    if len(encoded) > 4_000_000:
        raise ValueError("Use a PDF up to 3 MB.")
    data = base64.b64decode(encoded, validate=True)
    if not data.startswith(b'%PDF-'):
        raise ValueError("Expected a PDF.")
    text = ""
    with pdf.PdfDocument(data) as doc:
        if not 1 <= len(doc) <= 5:
            raise ValueError("Scan 1 to 5 pages at a time.")
        # Validate every page before starting the first external OCR process.
        scales = []
        for index in range(len(doc)):
            width, height = doc.get_page_size(index)
            if not (1 <= width <= 10000 and 1 <= height <= 10000):
                raise ValueError("Unsupported page size.")
            scales.append(min(3, 2400 / max(width, height)))
        for index, scale in enumerate(scales):
            image = BytesIO()
            with closing(doc[index]) as page, closing(page.render(scale=scale)) as bitmap:
                with bitmap.to_pil() as pixels:
                    pixels.save(image, format="PNG")
            result = subprocess.run([os.getenv("TESSERACT_CMD", "tesseract"), "stdin", "stdout", "-l", "eng"],
                                    input=image.getvalue(), capture_output=True, timeout=35, check=True)
            if len(result.stdout) > 4 * 60000:
                raise ValueError("Too much OCR output.")
            text += ("\n" if index else "") + result.stdout.decode("utf8")
            if len(text) > 60000 or "\x00" in text or len(text.splitlines()) > 1500:
                raise ValueError("Use up to 60,000 characters and 1,500 lines.")
    if not text.strip():
        raise ValueError("No searchable text found.")
    return text


def service(path, data):
    if path == "/jobs":
        return openings(data["board"])
    if path == "/ocr":
        return scan(data["file"])
    if path == "/config":
        # Only the browser-facing pair may cross the loopback boundary.
        # A misplaced server credential must never be echoed to the page.
        base = os.getenv("SUPABASE_URL", "")
        key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
        if (re.fullmatch(r"https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.supabase\.co", base)
                and re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", key)):
            return [base, key]
        return ["", ""]
    if path == "/coach":
        return request_json("http://127.0.0.1:11434/api/generate", {
            "model": os.getenv("ROLELENS_MODEL", "llama3.2:1b"),
            "stream": False, "options": {"num_predict": 350},
            "system": "Give practical career advice. Never invent facts or claim to take actions.",
            "prompt": str(data["prompt"])[:5000]})["response"]
    raise ValueError("Unknown service.")
