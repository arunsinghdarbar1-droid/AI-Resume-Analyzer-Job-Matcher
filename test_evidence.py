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

    def test_iso_ranges(self):
        for sep in (' - ', '–', '—', ' TO ', '-'):
            result = review('Work Experience\n2023-01'+sep+'2024-06')
            self.assertEqual(result['experience_months'],18)
            self.assertFalse(result['checks']['phone'])
        self.assertTrue(review('Phone: 555 555 0111\nExperience\n2023-01 - 2024-06')['checks']['phone'])
        self.assertIsNone(review('Education\n2023-01 - 2024-06')['experience_months'])

    def test_iso_overlap_and_current(self):
        for end in ('Present','CURRENT'):
            self.assertEqual(duration(['2024-12 to '+end,'Nov 2024 - Dec 2024'],
                                      date(2025,1,1)),(.25,3,'inclusive_calendar_months'))
        self.assertEqual(duration(['01-2023-06-2024'])[1],18)

    def test_iso_unreliable(self):
        for span in ('2023-13 - 2024-06','2023-01 to 2024-00','2022 - 2023-05',
                     '2024-06 – 2024-01','2024-01 to 2026-01','2020-01-01 - 2024-12-31'):
            with self.subTest(span=span):
                self.assertEqual(duration(['Mar 2020 - Apr 2020',span], date(2025,1,1)),
                                 (None,None,'verify_dates'))

    def test_academic_sections_end_employment(self):
        for label in ('Academic Qualifications', 'EDUCATIONAL QUALIFICATIONS',
                      'Education History', 'Academics'):
            with self.subTest(label=label):
                report = review('Work Experience\nJan 2024 - Jun 2024\n'+label+
                                ':\nB.Tech Jan 2020 - Dec 2023\nProjects\nBuilt Python tools')
                self.assertEqual(report['experience_months'],6)
                self.assertEqual(report['sections']['education'],[[3,4]])
                self.assertEqual(report['sections']['experience'],[[1,2]])

    def test_inline_academic_section(self):
        result = review('Experience\nAcademic Qualifications: B.Tech 2020-2024')
        self.assertIsNone(result['years_approx'])
        self.assertTrue(result['checks']['education'])
        self.assertFalse(review('Summary\nReviewed academic qualifications')['checks']['education'])

    def test_separate_mentions(self):
        for sep in ('. ', '; ', ' but ', ' however ', '! '):
            result = review('Projects\nBuilt SQL reports'+sep+'Python')
            self.assertEqual(result['evidence']['SQL']['action_line'],2)
            self.assertNotIn('action_line',result['evidence']['Python'])

    def test_unconfirmed_quantities(self):
        for tail in ('. Learning Python for 30 users', '; No work with 20 users',
                     ' but planning to learn Python for 30 users', ', without 20 users'):
            result = review('Projects\nBuilt SQL reports'+tail)
            self.assertEqual(result['outcomes'],[])
            self.assertFalse(result['checks']['measurable_outcome'])

    def test_multiple_actions_on_one_line(self):
        result = review('Projects\nLearning Java. Built Python, SQL for 50 users. Tested 20 requests')
        self.assertEqual(result['actions'],[2])
        self.assertEqual(result['outcomes'],[2])
        self.assertNotIn('Java',result['evidence'])
        for skill in ('Python','SQL'):
            self.assertEqual(result['evidence'][skill]['action_line'],2)

    def test_formatted_headings(self):
        for label in ('## Education', 'EDUCATION —', '**Education**', '• Academic Details',
                      'Educational Background','Educational Details','Academic History'):
            with self.subTest(label=label):
                r=review('## Work History\nJan 2024 - Mar 2024\n'+label+
                         '\nB.Tech Jan 2020 - Dec 2023\n**Skills**: Python')
                self.assertEqual(r['experience_months'],3)
                self.assertEqual(r['sections']['education'],[[3,4]])
                self.assertEqual(r['evidence']['Python']['section'],'skills')

    def test_heading_not_substring(self):
        r=review('Employment History\nBuilt education reports\nJan 2024 - Mar 2024')
        self.assertNotIn('education',r['sections'])
        self.assertEqual(r['experience_months'],3)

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


class PostingLanguageTests(unittest.TestCase):
    def test_labelled_postings(self):
        cases = [
            ('Python must-have, SQL preferred', 67, [], ['SQL']),
            ('Python mandatory and SQL nice-to-have', 67, [], ['SQL']),
            ('Python required; SQL nice to have', 67, [], ['SQL']),
            ('Python required. SQL is a plus. Java mandatory.', 40, ['Java'], ['SQL']),
            ('Required: Python. Nice-to-haves: SQL and Java', 50, [], ['Java','SQL']),
            ('Nice-to-have: SQL. Must-haves: Python and Java', 40, ['Java'], ['SQL']),
            ('Python is essential, SQL not mandatory', 100, [], []),
            ('No prior Java experience required. Python essential.', 100, [], []),
            ('Python required. No experience with SQL required.', 100, [], []),
            ('Python required. SQL is not essential', 100, [], []),
            ('Required: Python, SQL not required', 100, [], []),
            ('Not required: Java\nRequired: Python', 100, [], []),
            ('Python, SQL preferred', 50, [], ['SQL']),
            ('Python or Java required; SQL preferred', 67, [], ['SQL']),
            ('Python required; no need for Java', 100, [], []),
            ('Python required, SQL is not a must', 100, [], []),
            ('Python required. SQL not mandatory, but preferred', 67, [], ['SQL']),
            ('SQL is mandatory, Python is a plus', 33, ['SQL'], []),
            ('Required: Python, Java or SQL preferred', 67, [], ['Java or SQL']),
            ('Not required: Java\nSQL\nRequired: Python', 100, [], []),
        ]
        for job, coverage, required, preferred in cases:
            with self.subTest(job=job):
                result = review('Built a Python tool', job)
                self.assertEqual((result['coverage'], result['required_gaps'], result['preferred_gaps']),
                                 (coverage, required, preferred))

    def test_posting_line_limit(self):
        for separator in ('\n','\r','\r\n','\u2028'):
            with self.subTest(separator=repr(separator)):
                self.assertEqual(review('Built a Python tool', ('Python'+separator)*800)['coverage'], 100)
                with self.assertRaises(ValueError):
                    review('Built a Python tool', ('Python'+separator)*800+'SQL')
