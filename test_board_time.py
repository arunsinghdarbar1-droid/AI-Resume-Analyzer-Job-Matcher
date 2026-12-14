import unittest
from unittest.mock import patch

from services import openings, update_time


class BoardTime(unittest.TestCase):
    def test_invalid_source_times(self):
        for suffix in ('+05:60', '-00:99', '+00:00:30', 'Zjunk', '', '+24:00'):
            with self.subTest(suffix=suffix):
                self.assertIsNone(update_time('2025-02-03T12:00:00' + suffix))
        self.assertIsNone(update_time('2025-02-03X12:00:00Z'))

    def test_utc_day(self):
        for value in ('2025-02-03T01:05:01.12+05:30', '2025-02-02T19:35:01.120Z'):
            self.assertEqual(update_time(value).isoformat(), '2025-02-02T19:35:01.120000+00:00')

    @patch('services.request_json')
    def test_invalid_update_cannot_replace_valid_record(self, request):
        url = 'https://example.invalid/jobs?id=42'
        valid = dict(title='Current', absolute_url=url, updated_at='2025-02-02T12:00:00Z')
        invalid = dict(title='Invalid', absolute_url=url+'&gh_src=demo',
                       updated_at='2025-02-03T12:00:00+05:60')
        for pair in ([valid, invalid], [invalid, valid]):
            request.return_value = {'jobs': pair}
            self.assertEqual([job['title'] for job in openings('sample')], ['Current'])
