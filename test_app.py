import unittest
from base64 import b64encode
from io import BytesIO
from docx import Document
from app import rank, skills, extract


class Tests(unittest.TestCase):
    def test_skills(self):
        self.assertEqual(skills("JavaScript C++ C# sklearn PowerBI"),
                         {"JavaScript", "C++", "C#", "scikit-learn", "Power BI"})

    def test_contact_free_ranking(self):
        rows=rank('https://example.invalid/python/sql\nBuilt Python tools', 'Python sql@example.invalid')
        row=next(r for r in rows if r['title']=='Your job description')
        self.assertEqual(row['evidence'],{'Python':2})
        self.assertEqual(row['missing'],[])

    def test_match(self):
        resume = "Python SQL Excel Power BI statistics"
        self.assertEqual(rank(resume)[0]["title"], "Data Analyst")
        self.assertEqual(rank(resume), [r for r in rank(resume, "Python Docker")
                                        if r["title"] != "Your job description"])

    def test_missing(self):
        row = next(x for x in rank("Developed projects in Python", "Python and Docker")
                   if x["title"] == "Your job description")
        self.assertEqual(row["missing"], ["Docker"])

    def test_docx(self):
        f = BytesIO()
        d = Document()
        d.add_table(1, 1).cell(0, 0).text = "Python"
        d.save(f)
        self.assertIn("Python", extract("cv.docx", b64encode(f.getvalue())))

    def test_evidence(self):
        rows = rank("Demo Person\nUsed sklearn\nPython and sklearn", "Python scikit-learn")
        row = next(r for r in rows if r["title"] == "Your job description")
        self.assertEqual(row["evidence"], {"Python": 3, "scikit-learn": 2})
        self.assertNotIn("Demo Person", str(rows))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            rank("")
        with self.assertRaises(ValueError):
            extract("x.pdf", "bad")


if __name__ == "__main__":
    unittest.main()
