"""RoleLens: a loopback-only, stateless job matching service."""
from services import service
import base64
import json
from rolelens_core.skills import evidence, skills
from rolelens_core.review import review, without_contacts, evidence_fragments, claim_lines
from rolelens_core.parser import parse
from http.server import BaseHTTPRequestHandler
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer

ROLES = {
    "Data Analyst": "Analyze trends and build dashboards using SQL, Python, Excel, Power BI and statistics.",
    "ML Engineer": "Train and evaluate machine learning models using Python, pandas, NumPy, scikit-learn, Docker and Git.",
    "Backend Developer": "Build REST APIs using Python, FastAPI, PostgreSQL, Git and Docker.",
    "Frontend Developer": "Create responsive web interfaces with HTML, CSS, JavaScript, React, TypeScript and Git.",
    "Data Engineer": "Develop ETL pipelines with Python, SQL, Spark, Airflow and AWS.",
    "AI Research Intern": "Experiment with NLP and deep learning using PyTorch, Python, NumPy and statistics.",
}


def rank(resume, custom=""):
    if len(resume.strip()) < 15 or len(resume) > 60000 or len(custom) > 20000:
        raise ValueError("Use 15–60,000 resume characters and up to 20,000 job characters.")
    jobs = dict(ROLES)
    if custom.strip():
        jobs["Your job description"] = custom.strip()
    resume = '\n'.join(' '.join(evidence_fragments(line))
                       for line in claim_lines(without_contacts(resume).splitlines()))
    known = skills(resume)
    locations = evidence(resume, known)
    rows = []
    # Fit each pair separately so adding a custom role does not change other scores.
    for title, description in jobs.items():
        clean = without_contacts(description)
        needed = skills(clean)
        try:
            vectors = TfidfVectorizer(ngram_range=(1, 2), stop_words="english",
                                      sublinear_tf=True).fit_transform([resume, clean])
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
    return parse(name, base64.b64decode(encoded, validate=True))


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
        if (self.path not in ("/review", "/match", "/extract", "/jobs", "/ocr", "/coach", "/config") or self.headers.get("Host") != "127.0.0.1:8765"
                or self.headers.get("Origin") != "http://127.0.0.1:8765"
                or self.headers.get_content_type() != "application/json"):
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 5000000:
                raise ValueError("Request too large.")
            payload = json.loads(self.rfile.read(size))
            if self.path == "/review":
                self.reply(json.dumps(review(payload["resume"], payload.get("job"))).encode())
                return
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
    import argparse
    from local_server import run

    parser = argparse.ArgumentParser(description="Run RoleLens on loopback.")
    parser.add_argument("--open-browser", action="store_true", help="Open the local page after startup")
    raise SystemExit(run(Handler, launch=parser.parse_args().open_browser))
