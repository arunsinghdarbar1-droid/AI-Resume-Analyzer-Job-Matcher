import unittest
from unittest.mock import patch
from services import openings, service


class Services(unittest.TestCase):
    @patch('services.request_json')
    def test_board(self, get):
        get.return_value = {'jobs': [{'title': 'Data intern', 'location': {'name': 'Remote'},
                                     'absolute_url': 'https://example.org/job',
                                     'content': '&lt;p&gt;SQL&lt;/p&gt;'}]}
        self.assertEqual(openings('example')[0]['text'], 'SQL')
        with self.assertRaises(ValueError):
            openings('example/path')
        get.assert_called_once_with('https://boards-api.greenhouse.io/v1/boards/example/jobs?content=true')

    @patch('services.request_json')
    def test_coach(self, get):
        get.return_value = {'response': 'Practice SQL'}
        self.assertEqual(service('/coach', {'prompt': 'Help'}), 'Practice SQL')
        self.assertEqual(get.call_args.args[0], 'http://127.0.0.1:11434/api/generate')

    @patch('services.request_json')
    def test_unique_postings(self,get):
        link='https://example.org/jobs?id=1'
        def posting(url,title,stamp=None):
            return dict(absolute_url=url,title=title,updated_at=stamp)
        get.return_value={'jobs':[
            posting(link,'old'),posting(link+'&utm_source=test','new','2020-11-03T23:00:00Z'),
            posting(link+'#apply','duplicate'),posting('https://example.org/jobs?id=2','distinct'),
            posting('https://bad@example.org/apply','unsafe'),posting('javascript:test','bad'),
            {},None]}
        rows=openings('sample')
        self.assertEqual([r['title'] for r in rows],['new','distinct'])
        self.assertEqual(rows[0]['updated'],'2020-11-03')
        self.assertIsNone(rows[1]['updated'])
