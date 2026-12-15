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

    @patch('services.request_json')
    def test_same_day_source(self,get):
        item=dict(absolute_url='https://example.invalid/jobs/1',title='Remote',updated_at='2025-02-02T10:30:00+05:30')
        get.return_value={'jobs':[item,dict(item,title='Newest',updated_at='2025-02-02T06:30:00Z',
                                         departments=[{},None,{'name':' QA '},{'name':'QA'}]),
                                  dict(item,title='Oldest',updated_at='2025-02-02T00:00:00Z')]}
        row,=openings('example')
        self.assertEqual((row['title'],row['departments']),('Newest',['QA']))
        self.assertRegex(row['retrieved'],r'^\d{4}-\d{2}-\d{2}$')

    @patch('services.request_json')
    def test_dates_and_missing_metadata(self,get):
        def item(n,date):
            return dict(absolute_url=f'https://example.invalid/jobs/{n}',title=str(n),updated_at=date)
        get.return_value={'jobs':[item(1,'2999-01-01T00:00:00Z'),item(2,'2024-02-01T00:00:00Z'),
                                  item(3,'2025-02-02T12:01:00Z'),item(4,'2025-01-01')]}
        rows=openings('example')
        self.assertEqual([r['title'] for r in rows],['3','2','1','4'])
        self.assertTrue(all(r['updated'] is None for r in rows[-2:]))

    @patch('services.request_json')
    def test_invalid_provider_shape(self,get):
        for value in (None,{},dict(jobs='unexpected')):
            get.return_value=value
            with self.assertRaises(ValueError):
                openings('example')

    @patch('services.build_opener')
    def test_oversize_response(self,opener):
        stream=opener.return_value.open.return_value.__enter__.return_value
        stream.read.return_value=b'{}'+b' '*11_999_999
        with self.assertRaises(ValueError):
            openings('example')
        stream.read.assert_called_once_with(12_000_001)


class BoardContent(unittest.TestCase):
    def rows(self, *jobs):
        with patch('services.request_json', return_value={'jobs': list(jobs)}) as request:
            result = openings('sample')
        request.assert_called_once_with('https://boards-api.greenhouse.io/v1/boards/sample/jobs?content=true')
        return result

    def posting(self, suffix='', content=''):
        return dict(absolute_url='https://example.invalid/jobs' + suffix,
                    title='Analyst', content=content)

    def test_hash_routes_preserve_distinct_openings(self):
        for prefix in ('#/', '#!/'):
            first = self.posting(prefix + '42')
            second = self.posting(prefix + '43')
            duplicate = self.posting('?utm_medium=demo' + prefix + '42')
            rows = self.rows(first, second, duplicate)
            self.assertEqual([r['url'] for r in rows], [first['absolute_url'], second['absolute_url']])

    def test_anchor_and_tracking_are_not_new_jobs(self):
        jobs = [self.posting(s) for s in ('?id=7', '?gh_src=x&id=7#apply', '?id=7#description')]
        self.assertEqual(len(self.rows(*jobs)), 1)

    def test_hidden_markup_does_not_supply_skills(self):
        from html import escape
        body = ('<STYLE>Python</STYLE><script>SQL</script>'
                '<template><b>Git</b><template>R</template>Java</template>'
                '<p>Excel</p><p>Power BI</p>')
        for content in (body, escape(body)):
            row, = self.rows(self.posting(content=content))
            self.assertEqual(row['text'], 'Excel Power BI')

    def test_truncated_script_does_not_hide_next_listing(self):
        first = self.posting('/1', '<p>Excel</p><script>Java')
        second = self.posting('/2', 'Python and SQL')
        self.assertEqual([r['text'] for r in self.rows(first, second)], ['Excel', 'Python and SQL'])

    def test_preserve_literal_entities_in_html(self):
        row, = self.rows(self.posting(content='<p>Use &lt;div&gt; in HTML and C&amp;C++</p>'))
        self.assertEqual(row['text'], 'Use <div> in HTML and C&C++')
