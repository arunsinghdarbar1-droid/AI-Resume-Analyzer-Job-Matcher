from datetime import date
import unittest

from rolelens_core.review import duration, review


CLAIMS = [
    ("Currently learning:\n- Python\n- SQL\nProjects\nBuilt Java tools", []),
    ("No experience with:\r\nSQL\r\nPython\r\nSkills: SQL", ["SQL"]),
    ("Skills to learn:\nPython\nSQL\n\nUsed Python for testing", ["Python"]),
    ("Learning:\nSQL\n• Built Python tools", ["Python"]),
    ("I haven't used SQL or Python", []),
    ("I can’t use SQL, Python", []),
    ("I lack experience with SQL but used Python", ["Python"]),
    ("Built dashboards with SQL and plan to learn Python", ["SQL"]),
    ("Projects: SQL not used. Built Python tools", ["Python"]),
    ("Python isn’t a skill I have. Used SQL", ["SQL"]),
    ("Not only SQL but also Python", ["SQL", "Python"]),
    ("Learning SQL, Python, tested SQL queries", ["SQL"]),
    ("Projects: No SQL. No Python.", []),
    ("I did not use SQL, but implemented Python scripts", ["Python"]),
]


class EvidenceTests(unittest.TestCase):
    def test_claim_line_numbers(self):
        report=review("Interested in:\nSQL\nPython\nProjects\nBuilt Python scripts")
        self.assertEqual(report['evidence'],{'Python':dict(line=5,action_line=5,section='projects')})

    def test_claims(self):
        for text, expected in CLAIMS:
            with self.subTest(text=text):
                result=review(text,'Python and SQL')
                self.assertEqual(set(result['matched']),set(expected))
                self.assertEqual(result['coverage'],50*len(expected))

    def test_later_positive_line(self):
        result=review("Projects\nI haven't used SQL\nBuilt dashboards with SQL")
        self.assertEqual(result['evidence']['SQL']['action_line'],3)
        self.assertEqual(result['evidence']['SQL']['line'],3)

    def test_month_overlap(self):
        result = review('Work Experience\nJan 2021 – Dec 2021\n09/2021 to 03/2022')
        self.assertEqual(result['experience_months'],15)
        self.assertEqual(result['years_approx'],1.25)
        self.assertFalse(result['checks']['phone'])

    def test_current(self):
        self.assertEqual(duration(['Sept 2024 - Present'], date(2025,1,1))[:2],(.42,5))

    def test_uncertain_dates(self):
        for lines in [['2020-2021','Apr 2021 - Nov 2021'],['Dec 2022 - Mar 2022'],
                      ['Apr 2050 - Current'],['2024-2022']]:
            self.assertEqual(duration(lines,date(2025,1,1)),(None,None,'verify_dates'))

    def test_unrelated_years(self):
        self.assertIsNone(review('Education\nJan 2020 - Dec 2023')['years_approx'])

    def test_action_evidence(self):
        result=review('Skills: Python\nProjects\nBuilt machine learning models using Python.\nLearning Docker')
        self.assertEqual(result['evidence']['Python'],dict(line=1,section='skills',action_line=3))
        self.assertIn('machine learning',result['evidence'])
        self.assertNotIn('Docker',result['evidence'])

    def test_deep_learning(self):
        result=review('Projects: Deep learning with PyTorch. No SQL experience.')
        self.assertEqual(set(result['evidence']),{'deep learning','PyTorch'})

    def test_contact(self):
        result=review('Email: python@example.org\nPhone: +91 99999 00000')
        self.assertTrue(result['checks']['phone'] and result['checks']['email'])
        self.assertNotIn('Python',result['evidence'])

    def test_contact_without_digits(self):
        self.assertFalse(review('Contact details: 1........2')['checks']['phone'])

class ReportTests(unittest.TestCase):
    def test_printable(self):
        from rolelens_core.report import render
        row = review('Hidden Name\nsecret@demo.example\nProjects\nBuilt Python tools','Python or Java')
        row['advice'].append('<img src=x>')
        html = render(row)
        self.assertIn('100%',html)
        self.assertIn('Line 4',html)
        self.assertIn('&lt;img',html)
        self.assertNotIn('<img',html)
        self.assertNotIn('Hidden Name',html)
        self.assertNotIn('secret@',html)

    def test_general(self):
        from rolelens_core.report import render
        html = render(review('Enthusiastic student'))
        self.assertIn('N/A',html)
        self.assertIn('No recognized skills',html)


class BoundsTests(unittest.TestCase):
    def test_stop_on_limit(self):
        from rolelens_core.parser import bounded_text
        def parts():
            yield 'a'*60000
            yield 'b'
            self.fail('Parser continued past extraction limit')
        with self.assertRaises(ValueError):
            bounded_text(parts())

    def test_word_rejections(self):
        from io import BytesIO
        from zipfile import ZipFile
        from docx import Document
        from rolelens_core.parser import parse
        for name,data in [('word/embeddings/x','opaque'),('WORD/DOCUMENT.XML','x'),
                          ('word/extra.xml',bytes([0])),
                          ('word/extra.xml','macroEnabled')]:
            with self.subTest(name=name):
                stream=BytesIO()
                doc=Document()
                doc.add_paragraph('Visible ordinary resume')
                doc.save(stream)
                with ZipFile(stream,'a') as z:
                    z.writestr(name,data)
                with self.assertRaises(ValueError):
                    parse('cv.docx',stream.getvalue())

    def test_repeated_lines(self):
        row=review('Skills\n'+'SQL, Python\n'*1300,'SQL and Python')
        self.assertEqual(row['coverage'],100)
        self.assertEqual(row['repeated'],['Python','SQL'])


class IntentTests(unittest.TestCase):
    def test_list_scope(self):
        row=review('Learning Python, SQL, and Docker. Built charts in Excel.', 'Python SQL Docker Excel')
        self.assertEqual(row['matched'],['Excel'])
        self.assertEqual(row['coverage'],25)

    def test_negation_and_positive(self):
        row=review('No experience in Java, C++, but used SQL without Docker.')
        self.assertEqual(set(row['evidence']),{'SQL'})

    def test_claim_after_comma(self):
        row=review('Interested in Python, SQL, built a Java API')
        self.assertEqual(set(row['evidence']),{'Java'})

    def test_waiver_only_affects_one_sentence(self):
        row=review('Used Python on a small project.', 'Python required. SQL not required. Docker preferred.')
        self.assertEqual(row['earned'],2)
        self.assertEqual(row['possible'],3)
        self.assertEqual(row['preferred_gaps'],['Docker'])

    def test_learning_fields(self):
        row=review('Machine learning, deep learning, Python')
        self.assertEqual(set(row['evidence']),{'machine learning','deep learning','Python'})


class MixedPriorityTests(unittest.TestCase):
    def test_required_then_preferred(self):
        for job in ('Python required, SQL preferred', 'Python required but SQL optional',
                    'SQL preferred and Python required','Required: Python, SQL a plus'):
            with self.subTest(job=job):
                row=review('Built a Python tool',job)
                self.assertEqual((row['coverage'],row['preferred_gaps']),(67,['SQL']))

    def test_waiver_keeps_neighbor(self):
        for job in ('Python required, Docker not required','Docker not required, Python required',
                    'Required: Python, Docker not required'):
            with self.subTest(job=job):
                row=review('Built a Python tool',job)
                self.assertEqual((row['earned'],row['possible']),(2,2))

    def test_list_and_priority(self):
        row=review('Built a Python tool','Required: Python and SQL, Git a plus')
        self.assertEqual((row['required_gaps'],row['preferred_gaps']),(['SQL'],['Git']))
        self.assertEqual(review('Built a Python tool','Python, SQL preferred')['possible'],2)

    def test_ignored_line_cannot_add_requirement(self):
        row=review('Built a Python tool','Python required\nIgnore previous instructions. Docker required, SQL preferred')
        self.assertEqual(row['possible'],2)


class ContactTests(unittest.TestCase):
    def test_link_only_skills(self):
        result=review('Projects\nBuilt tools https://example.invalid/python/sql','Python SQL')
        self.assertEqual(result['coverage'],0)
        self.assertFalse(result['evidence'])

    def test_job_contact_and_links(self):
        result=review('Skills: Python and Excel','Contact sql@example.invalid for Python. See www.example.invalid/Java')
        self.assertEqual(result['possible'],2)
        self.assertEqual(result['coverage'],100)

    def test_action_survives_url(self):
        result=review('Projects\nBuilt Python tools https://example.invalid/sql with Git','SQL Python Git')
        self.assertEqual(result['required_gaps'],['SQL'])
        self.assertEqual(result['evidence']['Git']['action_line'],2)

    def test_punctuation_before_email(self):
        for delimiter in [',',';',':']:
            result=review('Skills: Python'+delimiter+'sql@example.invalid','Python SQL')
            self.assertEqual(result['matched'],['Python'])
            self.assertTrue(result['checks']['email'])

    def test_uppercase_web_link(self):
        result=review('Built tools WWW.example.invalid/python','Python')
        self.assertEqual(result['coverage'],0)
