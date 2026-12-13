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
