import re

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


def compile_terms():
    for term in TERMS:
        names = [term] + ALIASES.get(term, [])
        pattern = CONTEXT.get(term) or "|".join(map(re.escape, names))
        yield term, re.compile(r"(?<![\w+#])(?:" + pattern + r")(?![\w+#])", re.I)


PATTERNS = tuple(compile_terms())


def skills(text):
    text = " ".join(text.split())
    return {term for term, pattern in PATTERNS if pattern.search(text)}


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
