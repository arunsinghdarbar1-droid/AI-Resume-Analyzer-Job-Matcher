"""Optional services for the loopback edition. Never send a resume to a job board."""
import base64
import json
import os
import re
import subprocess
from html import unescape
from html.parser import HTMLParser
from urllib.request import Request, urlopen


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def request_json(url, data=None):
    request = Request(url, data=json.dumps(data).encode() if data else None,
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=45) as response:
        return json.loads(response.read(12_000_000))


def openings(board):
    if not re.fullmatch("[a-zA-Z0-9_-]{1,70}", board):
        raise ValueError("Enter a board slug such as stripe.")
    data = request_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true")
    rows = []
    for job in data["jobs"][:500]:
        parser = PlainText()
        parser.feed(unescape(job.get("content") or ""))
        if str(job["absolute_url"]).startswith("https://"):
            rows.append(dict(title=job["title"], location=job["location"]["name"],
                             url=job["absolute_url"], text=" ".join(parser.parts)[:10000]))
    return rows


def scan(encoded):
    import pypdfium2 as pdf
    from io import BytesIO
    data = base64.b64decode(encoded, validate=True)
    if len(data) > 3000000:
        raise ValueError("Use a PDF under 3 MB.")
    pages = []
    with pdf.PdfDocument(data) as doc:
        if not 1 <= len(doc) <= 5:
            raise ValueError("Scan 1 to 5 pages at a time.")
        for page in doc:
            size = max(page.get_size())
            if not 1 <= size <= 10000:
                raise ValueError("Unsupported page size.")
            bitmap = page.render(scale=min(3, 2400 / size))
            image = BytesIO()
            bitmap.to_pil().save(image, format="PNG")
            result = subprocess.run([os.getenv("TESSERACT_CMD", "tesseract"), "stdin", "stdout", "-l", "eng"],
                                    input=image.getvalue(), capture_output=True, timeout=35, check=True)
            pages.append(result.stdout.decode("utf8"))
    return "\n".join(pages)


def service(path, data):
    if path == "/jobs":
        return openings(data["board"])
    if path == "/ocr":
        return scan(data["file"])
    if path == "/config":
        return [os.getenv("SUPABASE_URL", ""), os.getenv("SUPABASE_PUBLISHABLE_KEY", "")]
    if path == "/coach":
        return request_json("http://127.0.0.1:11434/api/generate", {
            "model": os.getenv("ROLELENS_MODEL", "llama3.2:1b"),
            "stream": False, "options": {"num_predict": 350},
            "system": "Give practical career advice. Never invent facts or claim to take actions.",
            "prompt": str(data["prompt"])[:5000]})["response"]
    raise ValueError("Unknown service.")
