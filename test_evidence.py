from datetime import date
import unittest

from rolelens_core.review import duration, review


class EvidenceTests(unittest.TestCase):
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
