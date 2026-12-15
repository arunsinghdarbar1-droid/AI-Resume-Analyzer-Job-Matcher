"""Synthetic regression cases shared by unittest and both Chrome builds."""
import unittest

from app import rank, skills
from test_evidence import CLAIMS

# Resume, expected first role. The browser has six additional roles.
COMMON = [
    ("Built monthly dashboards in PowerBI with SQL, Excel and statistics.", "Data Analyst"),
    ("Trained ML models with sklearn, pandas, NumPy, Python and Git.", "ML Engineer"),
    ("Implemented REST APIs in FastAPI with postgres, Docker and Git.", "Backend Developer"),
    ("Responsive components in TypeScript, ReactJS, HTML, CSS and JavaScript.", "Frontend Developer"),
    ("ETL pipelines • Apache Spark • SQL • AWS • Airflow", "Data Engineer"),
    ("PyTorch experiments in deep learning and natural language processing.", "AI Research Intern"),
]
EXTRA = [
    ("Regression testing of REST APIs using SQL, Python and Git.", "QA Engineer"),
    ("Deployed Linux containers using K8s, AWS, Git and Docker.", "Cloud Engineer"),
    ("ETL reporting with Tableau, Power BI, Excel and SQL.", "BI Developer"),
    ("Accessible prototypes built in Figma with HTML and CSS.", "UI Designer"),
    ("Spring Boot microservices with Java, MySQL and REST.", "Java Developer"),
    ("Built sites using Node.js, HTML, CSS and Git.", "Web Developer"),
]
# Exact sets catch both omissions and spurious skills.
TERMS = [
    ("Organized the go-live and supported the rest of the team.", []),
    ("Helped customers go to checkout and react to alerts.", []),
    ("Built Node.js services and Next.js pages", ["Node.js", "Next.js"]),
    ("Used React to build dashboards and Go to build services.", ["React", "Go"]),
    ("React.js and JS", ["React", "JavaScript"]),
    ("Python3 / ReactJS / K8s", ["Python", "React", "Kubernetes"]),
    ("JavaScript NoSQL GitHub C++ C#", ["JavaScript", "C++", "C#"]),
    ("Go, Golang, REST APIs", ["Go", "REST"]),
    ("Power  BI, scikit learn, ML", ["Power BI", "scikit-learn", "machine learning"]),
]
# Resume, posting, matched, missing.
CUSTOM = [
    (text,"Python and SQL",expected,sorted({"SQL","Python"}-set(expected)))
    for text,expected in CLAIMS
] + [
    ("Managed go-live support with SQL", "Go developer with SQL", ["SQL"], ["Go"]),
    ("Built Node.js services", "JS and Node.js", ["Node.js"], ["JavaScript"]),
    ("Built Python3 tools on K8s", "Python and Kubernetes", ["Python", "Kubernetes"], []),
    ("Designed packaging artwork", "Packaging artwork", [], []),
]


def evaluate(case, detect, ranking, browser=False):
    for resume, expected in COMMON + (EXTRA if browser else []):
        with case.subTest(resume=resume):
            rows = ranking(resume, "")
            case.assertEqual(rows[0]["title"], expected)
            case.assertGreater(rows[0]["score"], rows[1]["score"])
    for text, expected in TERMS:
        with case.subTest(text=text):
            case.assertEqual(set(detect(text)), set(expected))
    for resume, job, matched, missing in CUSTOM:
        with case.subTest(job=job):
            rows = ranking(resume, job)
            custom = next(r for r in rows if r["title"] == "Your job description")
            case.assertEqual(set(custom["matched"]), set(matched))
            case.assertEqual(set(custom["missing"]), set(missing))
            case.assertEqual([r for r in rows if r is not custom], ranking(resume, ""))
            if not matched and not missing:
                case.assertGreater(custom["score"], 0)
                case.assertEqual(custom["score"], custom["similarity"])


class RankingTests(unittest.TestCase):
    def test_ranking(self):
        evaluate(self, skills, rank)
