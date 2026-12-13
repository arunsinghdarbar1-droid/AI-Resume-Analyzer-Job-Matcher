"""RoleLens: a loopback-only, stateless job matching service."""
from services import service
import base64
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer

ROLES = {
    "Data Analyst": "Analyze trends and build dashboards using SQL, Python, Excel, Power BI and statistics.",
    "ML Engineer": "Train and evaluate machine learning models using Python, pandas, NumPy, scikit-learn, Docker and Git.",
    "Backend Developer": "Build REST APIs using Python, FastAPI, PostgreSQL, Git and Docker.",
    "Frontend Developer": "Create responsive web interfaces with HTML, CSS, JavaScript, React, TypeScript and Git.",
    "Data Engineer": "Develop ETL pipelines with Python, SQL, Spark, Airflow and AWS.",
    "AI Research Intern": "Experiment with NLP and deep learning using PyTorch, Python, NumPy and statistics.",
}
TERMS = ("Python|SQL|Excel|Power BI|Tableau|statistics|pandas|NumPy|scikit-learn|"
         "machine learning|deep learning|NLP|PyTorch|TensorFlow|Java|C++|C#|JavaScript|"
         "TypeScript|React|Node.js|HTML|CSS|AWS|Azure|Git|Docker|Kubernetes|FastAPI|"
         "Django|Flask|PostgreSQL|MongoDB|Spark|Airflow|ETL|REST|Linux|Figma|Go|"
         "Spring Boot|MySQL|GCP|R programming|Next.js|Tailwind CSS").split("|")
ALIASES = {"scikit-learn": ["sklearn", "scikit learn"], "Power BI": ["powerbi"],
           "machine learning": ["ML"], "NLP": ["natural language processing"],
           "PostgreSQL": ["postgres"], "Node.js": ["nodejs"], "React": ["react.js"],
           "JavaScript": ["JS"], "Go": ["golang"]}

# Keep these expressions in sync with the browser matcher.
CONTEXT = {
    "Go": "golang|Go(?!-live\\b|\\s+(?:live|to\\s+(?:checkout|market|the)|through|ahead|back|into|beyond)\\b)",
    "REST": "REST(?!\\s+of\\b)",
    "React": "React(?:\\.?js)?(?!\\s+to\\s+(?:alerts|changes|feedback|events)\\b)",
    "JavaScript": "JavaScript|(?<!\\.)JS",
    "Python": "Python(?:3(?:\\.\\d+)?)?",
    "Kubernetes": "Kubernetes|K8s"
}


def skills(text):
    found = set()
    text = " ".join(text.split())
    for term in TERMS:
        names = [term] + ALIASES.get(term, [])
        pattern = CONTEXT.get(term) or "|".join(map(re.escape, names))
        if re.search(r"(?<![\w+#])(?:" + pattern + r")(?![\w+#])", text, re.I):
            found.add(term)
    return found


def evidence(resume, terms):
    """Return the first matching line number without copying personal text."""
    remaining = set(terms)
    positions = {}
    for number, line in enumerate(resume.splitlines(), 1):
        if not remaining:
            break
        hits = skills(line) & remaining
        positions.update({term: number for term in hits})
        remaining -= hits
    return positions


def rank(resume, custom=""):
    if len(resume.strip()) < 15 or len(resume) > 60000 or len(custom) > 20000:
        raise ValueError("Use 15–60,000 resume characters and up to 20,000 job characters.")
    jobs = dict(ROLES)
    if custom.strip():
        jobs["Your job description"] = custom.strip()
    known = skills(resume)
    locations = evidence(resume, known)
    rows = []
    # Fit each pair separately so adding a custom role does not change other scores.
    for title, description in jobs.items():
        needed = skills(description)
        try:
            vectors = TfidfVectorizer(ngram_range=(1, 2), stop_words="english",
                                      sublinear_tf=True).fit_transform([resume, description])
            similarity = float((vectors[0] @ vectors[1].T)[0, 0])
        except ValueError:
            similarity = 0
        overlap = len(needed & known) / len(needed) if needed else None
        score = similarity if overlap is None else .7 * overlap + .3 * similarity
        rows.append(dict(title=title, description=description, score=round(score * 100),
                         similarity=round(similarity * 100), matched=sorted(known & needed),
                         evidence={t: locations[t] for t in needed & known if t in locations},
                         missing=sorted(needed - known)))
    return sorted(rows, key=lambda row: -row["score"])


def extract(name, encoded):
    try:
        data = BytesIO(base64.b64decode(encoded, validate=True))
        if name.lower().endswith(".pdf"):
            pdf = PdfReader(data)
            if pdf.is_encrypted or len(pdf.pages) > 20:
                raise ValueError()
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        elif name.lower().endswith(".docx"):
            with ZipFile(data) as archive:
                if sum(f.file_size for f in archive.infolist()) > 20000000:
                    raise ValueError()
            doc = Document(data)
            lines = [p.text for p in doc.paragraphs]
            lines.extend(c.text for t in doc.tables for r in t.rows for c in r.cells)
            text = "\n".join(lines)
        elif name.lower().endswith(".txt"):
            text = data.read().decode("utf-8-sig")
        else:
            raise ValueError()
    except Exception:
        raise ValueError("Use a readable TXT, DOCX or unlocked PDF (up to 20 pages).") from None
    if not text.strip():
        raise ValueError("No text found. Paste the resume text or use a searchable PDF.")
    return text


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # OAuth callback query parameters must never enter request logs.
        pass

    def reply(self, content, mime="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path in ("/workspace.js", "/workspace.css", "/studio.js"):
            kind = "text/javascript" if self.path.endswith(".js") else "text/css"
            self.reply(Path(__file__).with_name(self.path[1:]).read_bytes(), kind + "; charset=utf-8")
            return
        if self.path.split("?", 1)[0] != "/":
            return self.send_error(404)
        self.reply(Path(__file__).with_name("index.html").read_bytes(), "text/html; charset=utf-8")

    def do_POST(self):
        if (self.path not in ("/match", "/extract", "/jobs", "/ocr", "/coach", "/config") or self.headers.get("Host") != "127.0.0.1:8765"
                or self.headers.get("Origin") != "http://127.0.0.1:8765"
                or self.headers.get_content_type() != "application/json"):
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 5000000:
                raise ValueError("Request too large.")
            payload = json.loads(self.rfile.read(size))
            if self.path == "/extract":
                text = extract(payload["name"], payload["file"])
                self.reply(json.dumps({"text": text}).encode())
                return
            if self.path != "/match":
                try:
                    result = service(self.path, payload)
                except Exception:
                    self.reply(b'{"error":"Service unavailable"}', status=503)
                    return
                self.reply(json.dumps(result).encode())
                return
            resume = payload["resume"]
            if payload.get("file"):
                resume = extract(payload["name"], payload["file"])
            self.reply(json.dumps(rank(resume, payload["job"])).encode())
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            message = str(exc) if type(exc) is ValueError else "Invalid input."
            self.reply(json.dumps({"error": message}).encode(), status=400)


if __name__ == "__main__":
    print("RoleLens running at http://127.0.0.1:8765", flush=True)
    HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
